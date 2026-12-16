# Why Automation Cannot Turn a Flawed Test Design into a Valuable Test

> **Chapter: Manual and Automated** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> Automation makes test execution fast, repeatable, and pipeline-integrable. Yet tools only execute the steps and assertions humans designed. If a test rests on wrong requirements, ungrounded expected results, data that does not trigger risk, or overly weak assertions, running it thousands of times still produces no useful evidence. Automating a flawed test case can accelerate generating wrong results and mislead the team into trusting a green status. This lesson explains why test design quality must precede automation, how to evaluate a test case's value, and the workflow for selecting suitable tests to automate.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why automation only executes an existing design rather than validating that the design is correct.
2. Identify the elements making a test case valuable: goal, risk, test basis, data, conditions, oracle, and assertions.
3. Recognize automated cases that appear to pass without producing trustworthy evidence.
4. Analyze common design flaws: wrong/outdated requirements, self-referential oracles, weak assertions, unrepresentative data, and wrong scope.
5. Distinguish exploratory manual testing from repeated automation under stable conditions.
6. Evaluate tests by defect-detection power, reliability, maintenance cost, and protected risk level.
7. Apply a pre-automation review gate and criteria to fix, keep, or retire tests.
8. Communicate test evidence scope accurately and avoid using automation/coverage as the sole quality metric.

## 2. Core Principle: Automation Executes, Test Design Determines Value

An automation system can:

- Initialize environments and data.
- Send requests, interact with UIs, or invoke components.
- Execute scripted steps.
- Collect actual results.
- Compare actual against expected results.
- Save logs, screenshots, traces, and reports.
- Re-run on a schedule or in CI/CD.

Automation does not inherently know:

- Which requirements are accurate and currently in effect.
- Whether expected results are business-approved.
- Whether data represents actual risk.
- Whether assertions check the right postconditions.
- Whether a detail belongs to the contract or is merely an implementation detail.
- Whether the test actually detects the targeted defect.

If the test design is wrong, automation still executes exactly what was programmed. The tool may report a stable pass, yet that pass does not prove the requirement was met.

### 2.1. Mental Formula

You can picture a test case's value as depending on multiple factors simultaneously:

\[
\text{Test Value} \approx
\text{Relevant Risk}
\times
\text{Oracle Quality}
\times
\text{Detection Power}
\times
\text{Execution Reliability}
\]

This is a mental model, not a standard measurement formula. If any core factor is near zero, automation cannot compensate:

- Test detached from critical risk: runs often with little meaning.
- Wrong oracle: compares very fast yet reaches wrong conclusions.
- Insensitive assertions: defects exist while the test passes.
- Unstable test: hard to tell product bugs from environment noise.

### 2.2. Pass Means Only Within Assertion Scope

A passing test indicates that executed assertions passed under observed conditions. It does not prove:

- All requirements are satisfied.
- Unexecuted branches are correct.
- Real dependencies work properly if mocks are used.
- Production data will behave identically.
- No defects remain in the product.

Test reports must state what the test verified, on which build/environment, and what limitations remain.

## 3. What Makes a Test Case Valuable?

Before thinking about tools, inspect the test case design.

| Element | Question to answer | Example |
| --- | --- | --- |
| Goal | What do we want to prove? | Eligible orders receive free shipping |
| Risk/claim | What could go wrong and with what consequence? | Wrong threshold overcharges customers |
| Test basis | Where does the rule come from? | Approved shipping policy version |
| Preconditions | What initial state is needed? | Domestic order, standard shipping method |
| Test data | What values trigger the condition? | Post-discount total equal to threshold |
| Action | What is performed? | Calculate shipping fee for the order |
| Oracle | How is right/wrong decided? | Free-shipping rule at or above threshold |
| Expected result | What specific result is expected? | Shipping fee equals 0 |
| Observation point | Where is actual read from? | Quote result or saved order record |
| Assertion | What condition is checked? | Actual fee equals 0 VND |
| Scope | What does the test prove and not prove? | Tests fee logic; does not test shipping carrier |

Missing a key element can leave a test vague, non-reproducible, or unable to catch the intended defect.

### 3.1. Goals Must Tie to Behavior or Risk

Test names like "test checkout," "test API," or "verify button" do not tell what the test protects. Describe condition and outcome:

- "Orders with post-discount total equal to threshold receive free shipping."
- "Locked accounts cannot create login sessions."
- "Duplicate payment callbacks do not create extra logical transactions."

Specific goals make reviewing oracles, data, and assertions easier.

### 3.2. Expected Results Need an Independent Basis

Never treat current actual behavior as expected merely because the app currently behaves that way. If the implementation has a defect, the test will encode the same wrong assumption.

Expected results should come from:

- Approved requirements/acceptance criteria.
- API/event contracts.
- Versioned business rules.
- Applicable standards or policies.
- Independently reviewed reference models.

If a requirement is unclear, log a clarification question instead of guessing expected results.

## 4. Example: A Green Automated Test With Zero Value

Suppose the approved requirement states:

> Domestic standard-shipping orders receive free shipping when the post-discount total is greater than or equal to 500,000 VND.

The implementation has a defect: using greater than 500,000 instead of greater than or equal to.

```python
def shipping_fee(total_after_discount: int) -> int:
    # Defect: misses the exact threshold case
    if total_after_discount > 500_000:
        return 0
    return 30_000
```

### 4.1. Weak Test Gets Automated

```python
def test_shipping_fee():
    fee = shipping_fee(700_000)
    assert fee >= 0
```

The test passes stably yet has almost zero chance of catching the defect:

- Data `700_000` VND does not test the boundary point.
- Assertion only requires a non-negative fee.
- Test does not verify the free-shipping rule.
- Test can pass across many wrong implementations.

Running this test on every commit adds no evidence for threshold risk. Automation merely runs a weak test faster and more often.

### 4.2. Higher-Value Test Design

```python
import pytest


@pytest.mark.parametrize(
    ("total_after_discount", "expected_fee"),
    [
        (499_999, 30_000),
        (500_000, 0),
        (500_001, 0),
    ],
)
def test_standard_domestic_shipping_fee_obeys_threshold(
    total_after_discount,
    expected_fee,
):
    assert shipping_fee(total_after_discount) == expected_fee
```

The new test:

- Rests on the active policy.
- Covers values below, at, and above the threshold.
- Has specific expected results.
- Directly asserts the rule.
- Can detect defects using the wrong operator.

The test still needs accurate preconditions if the system varies by order type, region, or shipping method. If the policy has exceptions, corresponding conditions must be added.

## 5. Design Flaws That Automation Cannot Fix

### 5.1. Wrong or Outdated Test Basis

**Symptoms:**

- Test uses an old policy.
- Acceptance criteria were never updated.
- Test author invented extra rules.
- Both test and implementation rely on an obsolete document.

**Consequence:** a product matching new requirements can be reported as failing, or a product violating current requirements still passes.

**Remedy:**

1. Identify requirement ID and version.
2. Confirm authoritative owner and effective date.
3. Clarify exceptions, units, boundaries, and precedence.
4. Independently review expected results.
5. Update affected tests and traceability.

### 5.2. Oracle Self-Referencing the Implementation

For instance, the test calls the same production function to compute expected and compares against that function's output:

```python
def test_total_is_correct(order, pricing_service):
    actual = pricing_service.calculate(order)
    expected = pricing_service.calculate(order)
    assert actual == expected
```

The test always passes when both calls match, even if the logic is wrong.

**Remedy:** expected results must come from reference data or an independent model. For small calculations, use manually calculated and reviewed examples; for complex rules, use decision tables or sourced reference datasets.

### 5.3. Overly Weak Assertions

Example:

```python
assert response is not None
assert response.status_code < 500
assert len(results) >= 0
```

These assertions can pass even when business behavior fails:

- API returns a response yet saves wrong data.
- API returns 400 for a valid request.
- List is empty when the user should see results.

**Remedy:** verify the contract, data, state, invariants, and postconditions tied to the claim.

### 5.4. Data Failing to Trigger Risk

A test using only one ordinary happy-path input can miss:

- Boundary values.
- Empty/null/wrong-type data.
- Locked/expired states.
- Missing permissions or different tenants.
- Duplicate requests and concurrency.
- Timeouts, dependency failures, and delayed callbacks.

**Remedy:** apply equivalence partitioning, boundary value analysis, negative testing, state transitions, and risk-based test design.

### 5.5. Test Never Exercises the Target Behavior

A test may place mocks where real code never runs. For example, mocking the very function containing pricing logic and asserting the mock was called. The test never checks the algorithm.

**Remedy:** identify which boundary to isolate and which logic must run for real. Test doubles replace only out-of-scope dependencies—never the exact behavior you aim to verify.

### 5.6. Wrong Level or Wrong Scope

- Unit tests with mocks do not prove database integration.
- UI tests are ill-suited to checking every pure-logic combination.
- API tests do not prove complete user experience.
- A test checking one component yet reported as end-to-end verification.

**Remedy:** select test levels according to where risks can materialize and accurately describe evidence scope.

### 5.7. Nondeterministic or Overly Environment-Dependent Tests

- Using wall-clock time, unseeded randomness, or shared data.
- Waiting with fixed sleeps.
- Relying on uncontrolled external services.
- Relying on implicit test ordering.

**Consequence:** unstable outcomes, rising false alarms, and eroded team trust.

**Remedy:** isolate data, inject clocks, save seeds, use appropriate sandboxes/fakes, and verify environment conditions.

### 5.8. Duplicate or Low-Risk Tests

A suite can contain hundreds of tests checking the same condition without covering additional risk. Automating all of them inflates runtime and maintenance costs.

**Remedy:** examine whether a test adds new evidence, whether duplicates can be merged or removed, and which risks genuinely need protection at each level.

## 6. Automation Amplifies Both Value and Flaws

### 6.1. When Test Design Is Strong

Automation helps:

- Run regression after every change.
- Catch recurring defects early.
- Execute boundary values and large combinations.
- Reduce repetitive human work.
- Produce consistent per-build evidence.
- Run in CI/CD to inform release decisions.

### 6.2. When Test Design Is Poor

Automation can:

- Create false confidence from green pipelines.
- Generate false alarms from wrong oracles or flaky tests.
- Push teams to alter implementations to satisfy wrong tests.
- Slow down pipelines with redundant tests.
- Inflate script repair costs when UI or implementation changes.
- Hide untested risks behind flattering coverage numbers.

### 6.3. Run Frequency Does Not Equal Detection Power

A weak test run every minute stays weak. A well-designed test run too late may catch defects after repair costs have risen. Balance:

- Protected risk value.
- Feedback speed.
- Stability.
- Execution and maintenance cost.
- Pipeline placement.

## 7. Manual Testing and Automated Testing Complement Each Other

Manual and automated testing are not two tiers of quality. They suit different goals.

| Aspect | Manual testing | Automated testing |
| --- | --- | --- |
| Execution | Human acts and evaluates | Scripts/tools execute |
| Exploration | Flexible, adapts to surprises | Usually follows predefined scenarios |
| Repetition | Labor-intensive at high repetition | Fast and consistent when stable |
| UX evaluation | Observes feelings, clarity, and usage flows | Useful for technical/accessibility checks; cannot fully replace humans |
| Large data/combinations | Hard to perform manually | Can generate and run many cases |
| Maintenance | Requires updating guides and skills | Requires maintaining code, fixtures, frameworks, and environments |
| Risk | Human execution slips or inconsistent logging | Repeats wrong assertions/oracles at high speed |

### 7.1. Manual Testing Is Useful When

- Previously unknown behaviors need exploration.
- Requirements are ambiguous and need discussion.
- New UI or workflows need usability evaluation.
- Unexpected reactions, wording, perception, and context must be observed.
- Tests run once or very rarely.
- Scenarios change continuously and lack stability.

### 7.2. Automated Testing Is Useful When

- Rules and oracles are stable and clear.
- Tests must repeat frequently.
- Outcomes can be observed and evaluated automatically.
- Data/preconditions are reproducible.
- Tests have regression value or protect critical risks.
- Automation and maintenance costs are reasonable relative to benefits.

### 7.3. Use Manual to Explore, Automation to Preserve Repeatable Evidence

A practical approach:

1. Tester explores the feature manually.
2. Record behaviors, data, and discovery conditions.
3. Confirm oracles with requirements/owners.
4. Create reproducible test cases.
5. Assess the appropriate test level.
6. Automate stable parts with regression value.
7. Keep exploratory testing for new questions and unknown risks.

Not every manual test needs conversion to automation. A discovery might trigger a requirement, UX, or architectural change rather than a fixed script.

## 8. Pre-Automation Review Gate

Before writing scripts, review these conditions:

### 8.1. Requirements and Oracle Gate

- Does the test goal link to a requirement/risk?
- Is the requirement active and approved?
- Can expected results be clearly defined?
- Are exceptions, units, boundaries, and conditions defined?
- Is there an oracle source independent of implementation?

If not met, clarify requirements or test basis first.

### 8.2. Design Gate

- Are preconditions and initial states clear?
- Does data trigger the target risk?
- Are required positive and negative cases included?
- Are assertions sensitive enough to catch important deviations?
- Are observation points trustworthy?
- Does the test check at the right level and scope?

### 8.3. Execution and Maintenance Gate

- Can the test run repeatedly with stable results?
- Can data and dependencies be isolated?
- Are cleanup and failure handling defined?
- Is test runtime reasonable?
- On failure, does evidence aid diagnosis?
- Is there an owner to maintain it when requirements or UI/APIs change?

### 8.4. Decisions

| Condition | Decision |
| --- | --- |
| Unclear requirement/oracle | Do not automate yet; clarify test basis |
| Sound design but unstable data/environment | Prepare fixtures and environment first |
| Stable test, frequent repetition, clear assertions | Eligible for automation |
| Exploratory or open-ended UX test | Prioritize manual/exploratory; automate stable supporting checks |
| Duplicate, low-risk, high-cost test | Consider not automating or removing |
| Flaky test with unknown cause | Fix determinism before adding to release gates |

## 9. Example Workflow from Manual Test to Automation

Suppose a tester discovers orders with a post-discount total of exactly 500,000 VND are charged shipping.

### Step 1 — Manual Exploration

The tester creates a domestic order, selects standard shipping, applies a discount so the total is exactly 500,000 VND, and observes the shipping fee.

### Step 2 — Confirm Test Basis

Check approved policy: 500,000 VND and above gets free shipping. Confirm the calculation basis is post-discount total, eligible region, and shipping method.

### Step 3 — Write Test Case

| Component | Value |
| --- | --- |
| ID | TC-SHIP-BOUNDARY-01 |
| Goal | Verify exact free-shipping threshold |
| Preconditions | Domestic order, standard shipping, active policy |
| Data | Post-discount total = 500,000 VND |
| Action | Request shipping fee calculation |
| Expected | Shipping fee = 0 VND |
| Oracle | Approved shipping policy |
| Observation | Quote response or fee stored on the order |

### Step 4 — Manual Verification and Reproduction

Re-run with controlled data; record build, environment, actual result, and evidence. Add values just below and above the threshold to verify boundaries.

### Step 5 — Choose Level and Automate

If the rule resides in a domain service, write unit/component tests for boundary values. If fees depend on multiple services or configurations, add suitable integration/system tests.

### Step 6 — Monitor After Automation

Place the test in the appropriate pipeline; track flaky rate, failure signals, runtime, and regression detection. When policy changes, review related oracles and data.

## 10. Evaluating Test Quality After Automation

Do not measure only script count or pass rate. Examine these dimensions:

### 10.1. Detection Power

Ask:

- Does the test fail when an appropriate simulated defect is injected?
- Do assertions distinguish right from wrong behavior?
- Are boundaries and negative paths tested per risk?
- Does the test catch previously encountered defects?

Mutation testing can help gauge sensitivity by injecting small intentional code changes to see if tests catch them. Mutation score is a signal, not proof that every defect will be caught.

### 10.2. Reliability

Track:

- Flaky rate.
- Non-reproducible failure count.
- Environment-blocked rate.
- Runtime and variance.
- Cleanup failure rate.

An automated test is useful only when outcomes are stable enough for the team to trust and investigate.

### 10.3. Maintenance Cost

Assess:

- How often must the test be fixed due to non-contract changes?
- Are fixtures and test data hard to manage?
- Does the test over-depend on locators, schemas, or internal details?
- Are there duplicate tests that can be removed?
- Is maintenance effort proportional to protected risk?

### 10.4. Risk Coverage

Coverage should map to requirements/risks:

- Which risks have tests?
- At which levels are those tests?
- What oracles and evidence exist?
- Do tests run in the required pipelines?
- Which risks remain untested or tested only with mocks?

Line coverage or branch coverage does not show whether expected results are right, assertions are strong enough, or business risks are protected.

### 10.5. Signal-to-Noise

A noisy suite makes real failures hard to spot. Track:

- Proportion of alerts confirmed as real defects.
- Proportion of failures due to tests/environments.
- Mean time to triage.
- Count of quarantined/skipped tests.
- Escaped defects despite passing suites.

The goal is raising useful signal, not keeping every pipeline artificially green.

## 11. When to Fix, Keep, or Remove an Automated Test?

| Status | Recommended action | Reason |
| --- | --- | --- |
| Wrong or outdated oracle | Fix test basis after confirmation | Expected result is no longer right |
| Weak assertions | Strengthen assertions per claim/risk | Test passes despite defects |
| Data fails to trigger branch | Redesign data/conditions | Test misses the risk |
| Flaky test | Investigate and fix instability source | Untrustworthy results |
| Duplicate test adding no new evidence | Merge or remove with review | Cuts cost without losing meaningful coverage |
| Test checks only implementation details | Shift to contract/state assertions | Reduces brittle tests |
| Valuable test that is too slow | Pick suitable layer or optimize setup | Preserves value with faster feedback |
| Stable test protecting high risk | Keep and place in appropriate gate | Provides critical evidence |

Never delete a test merely because it failed. First determine whether the failure is a product defect, flawed test design, automation bug, or unavailable environment.

## 12. Organizing Automation by Level

A balanced strategy typically distributes tests by scope and cost:

```mermaid
flowchart TD
    A["Acceptance / UI: fewer, critical user flows"] --> B["System / API integration: boundaries and workflows"]
    B --> C["Component / integration: contracts, persistence, services"]
    C --> D["Unit: many fast, focused logic checks"]
```

This diagram illustrates a common distribution direction, not a mandatory ratio:

- Unit tests are typically fast and isolated, suited to logic and boundaries.
- Component/integration tests verify contracts, persistence, and coordination.
- API/system tests verify cross-component flows.
- UI/acceptance tests verify key user tasks yet are typically slower and sensitive to UI changes.

Do not push every test to the UI simply because it mimics user clicks. Nor rely solely on unit tests when risk resides in integration and workflows.

## 13. Managing Automated Tests in CI/CD

### 13.1. Grouping by Goal and Feedback Time

Example:

- **Commit/pull request:** unit tests, static checks, and fast, stable integration tests.
- **Build pipeline:** regression/component/integration per change scope.
- **Pre-release:** system, acceptance, security, and performance per risk.
- **Scheduled:** broad checks, compatibility, endurance, or long-running suites.

Schedules must fit project capacity and risk. Critical tests must run before release decisions, not solely because a suite is scheduled later.

### 13.2. Failing Tests Need Evidence

When automation fails, preserve:

- Build/commit and environment ID.
- Test ID, test data, and seed.
- Expected/actual results.
- Appropriate screenshots, requests/responses, logs, or traces.
- Whether real dependencies, sandboxes, fakes, or mocks were used.
- Initial run and retry attempts.

Do not report only "red pipeline." Evidence distinguishes defects, test bugs, environment issues, and flaky behavior.

### 13.3. Retries Do Not Solve Flawed Test Design

Retries can expose transient failures, yet cannot fix:

- Wrong oracles.
- Weak assertions.
- Unsuitable data.
- Shared state.
- Race conditions in the product.
- Timeouts misaligned with SLA.

If retries are used, record every failed attempt and verify business side effects did not duplicate. Never save only the final passing outcome.

## 14. Standard Workflow: From Test Idea to Valuable Automation

```mermaid
flowchart TD
    A["Identify requirement and risk"] --> B["Clarify test basis and oracle"]
    B --> C["Design conditions, data, actions, expected"]
    C --> D["Review assertions and observation points"]
    D --> E{"Is test valuable and stable?"}
    E -->|Not yet| F["Clarify/fix design or keep manual exploration"]
    F --> C
    E -->|Yes| G["Choose level and tools"]
    G --> H["Automate valuable repetitive parts"]
    H --> I["Review code, fixtures, and isolation"]
    I --> J["Run in appropriate pipeline"]
    J --> K["Monitor detection, reliability, maintenance"]
    K --> B
```

This workflow keeps automation a continuation of test design rather than a scripting step disconnected from quality goals.

## 15. Common Mistakes

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Automating as soon as a test case exists | Carries over unclear oracles or conditions | Review test basis first |
| Only caring about a green pipeline | Creates false confidence | Inspect assertions and tested risks |
| Assertions only checking response exists | Business defects still pass | Verify expected results and postconditions |
| Expected derived from implementation | Test repeats the same defect | Use an independent oracle |
| Using only happy-path data | Misses boundaries, permissions, exceptions | Design data by risk |
| Mocking the entire target behavior | Test never runs real logic | Replace only out-of-scope dependencies |
| Automating every manual action | Large, slow, hard-to-maintain suite | Select repetitive, stable, valuable tests |
| Measuring quality by test count | Encourages duplicate and weak tests | Measure detection, risk coverage, reliability |
| Using retries to turn green | Masks flakiness or defects | Investigate causes, preserve all failures |
| Not updating tests when requirements change | Obsolete tests | Manage versions and traceability |
| Deleting failing tests without triage | Loses defect signals | Classify failures before deciding |

## 16. Practice Exercises and Reference Answers

### Exercise 1 — Green Yet Wrong Test

Requirement: locked accounts must not log in. The automated test only asserts the API does not return HTTP 500. The API returns HTTP 200 and creates a session for a locked account; the test still passes.

**Question:** Where is the flaw? What needs fixing?

**Suggested answer:** The assertion does not check the contract; expected result must be login denial per policy. Add checks for the proper response, no session created, and no successful-login side effects. Confirm the oracle before re-automating.

### Exercise 2 — Self-Referential Oracle

A pricing test calls the same production function to compute the expected result.

**Question:** Why might the test miss defects? Propose another oracle.

**Suggested answer:** The same buggy implementation produces both actual and expected. Use reviewed hand-calculated examples, standard pricing tables, independent rules, or approved reference datasets.

### Exercise 3 — Choosing Manual or Automated

A new onboarding flow changes weekly, with many questions around wording and clarity. A stable fee calculation rule runs on every commit.

**Question:** Which testing approach should be chosen?

**Suggested answer:** Onboarding should prioritize exploratory/manual testing and user evaluation, alongside automating stable technical checks. The fee calculation rule suits automation once its oracle and boundary data are clear.

### Exercise 4 — Weak Assertions

A file upload test only checks HTTP 200.

**Question:** What claims remain unverified?

**Suggested answer:** Whether the file was stored, content/metadata are accurate, access permissions are right, existing files were not overwritten, checksum/size match, and required notifications or events were emitted. Choose assertions per contract and risk.

### Exercise 5 — Choosing Level

A defect appears only when two requests simultaneously reserve the last item. Sequential unit tests all pass.

**Question:** What automation can be added?

**Suggested answer:** Integration/system concurrency tests with a real database and matching topology, controlled synchronization, deterministic inventory data, and the invariant that total reserved quantity never exceeds stock. Unit tests remain useful for isolated rules yet do not prove concurrency safety.

### Exercise 6 — Duplicate Tests

A suite has 40 UI tests differing only in one input value while verifying the same domain rule. They take 30 minutes to run.

**Question:** What should be reviewed before continuing to automate?

**Suggested answer:** Move data variants into parameterized unit/component tests if suitable; retain a few UI smoke tests for critical user flows; check whether the tests produce distinct evidence. Do not delete tests without analyzing risk and scope.

### Exercise 7 — Flaky Test

An email test passes intermittently because the email arrives after a fixed sleep duration.

**Question:** Why is retrying not a root fix?

**Suggested answer:** Retries can hide processing times exceeding SLA or race conditions. Verify the SLA, use bounded polling aligned with contract timeouts, preserve traces, and distinguish test runner retries from system retries.

### Exercise 8 — Automation Gate

A test case has a clear goal, yet expected results are unconfirmed by business owners and test data is shared.

**Question:** Should it be automated immediately?

**Suggested answer:** Not yet. Clarify the oracle/expected results and design isolated data with reproducible setup/cleanup first. Then review assertions, stability, and test level.

## 17. Pre-Automation Evaluation Checklist

### Value and Basis

- [ ] Test protects a specific requirement or risk.
- [ ] Test basis has clear version and source.
- [ ] Expected result is determined independently of implementation.
- [ ] Goal is meaningful to users, business, or technical quality.

### Design

- [ ] Preconditions, data, and actions are clear.
- [ ] Boundary/negative data cases exist per risk.
- [ ] Assertions are strong enough and check the right observation points.
- [ ] Important side effects and interactions are verified.
- [ ] Test does not depend on execution order or unintended shared state.

### Automation

- [ ] Can execute repeatedly with stable results.
- [ ] Dependencies are isolated at the right boundary.
- [ ] Setup/teardown and cleanup are safe.
- [ ] Test runs at the appropriate level.
- [ ] Failures provide evidence for diagnosis.
- [ ] Run and maintenance costs are reasonable.

### Governance

- [ ] Test has a maintenance owner.
- [ ] Traceability exists to requirements/risks/defects.
- [ ] Appropriate placement exists in CI/CD.
- [ ] Processes exist for triage, handling flakiness, and updating on requirement changes.
- [ ] Test reports state scope and evidence limitations clearly.

---

## Key Takeaways

Automation cannot fix a poorly designed test case. It merely executes and repeats the steps, data, oracles, and assertions defined by humans. A valuable test must link to risk, rest on an active test basis, use suitable data, an independent expected result, trustworthy observation points, and sensitive assertions. Manual/exploratory testing helps discover unknowns; automation fits stable, repetitive, machine-evaluable checks. Before automating, review goal, oracle, data, scope, determinism, and maintenance cost. After automating, evaluate detection power, reliability, and risk coverage rather than watching script count or green pipelines alone. **Automation increases execution speed; test design decides whether that evidence is trustworthy.**
