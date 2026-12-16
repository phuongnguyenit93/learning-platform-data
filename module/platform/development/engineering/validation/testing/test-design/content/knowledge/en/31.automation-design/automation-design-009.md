# Choosing What to Automate and What Requires Human Evaluation

Not every testing activity should be automated. Some checks have crisp rules, controllable inputs, and machine-verifiable outcomes; others require human observation, questioning, contextual understanding, or experience evaluation. Automating in the wrong place wastes effort maintaining brittle scripts while still missing critical bugs. Relying solely on manual checks makes repetitive checks slow, inconsistent, and too infrequent.

**Automation selection** is deciding which testing activities should be executed by tools, which require direct human evaluation, and which fit a hybrid model. This decision must weigh test objectives, rule stability, result observability, execution frequency, risk, construction and maintenance costs, and the value of human judgment.

In the **VALIDATION_TESTING_TEST_DESIGN** module, the goal is turning requirements and business rules into test cases with inputs, expected results, and traceability. Consequently, choosing between automation and manual evaluation must also be designed as a justified decision: identifying risks, evidence to collect, pass criteria, and owners.

## 1. Test Automation and Human Evaluation

Test automation uses programs, frameworks, or tools to prepare data, perform actions, collect results, and compare against an oracle. Humans design, review, interpret, and bear responsibility for scope and conclusions.

Human evaluation is when testers directly observe and interpret product behavior. They can pivot their exploration based on what they notice, spot unexpected anomalies never previously specified, and weigh multifaceted contextual factors.

Both approaches share the goal of gathering quality evidence, yet suit different kinds of questions.

| Aspect | Automation | Human evaluation |
|---|---|---|
| Repetitive execution | Fast and consistent in stable environments | Time-consuming; results may vary across testers |
| Clear rules | Suits deterministic assertions | Feasible, yet hard to scale in repetition |
| Contextual judgment | Limited unless rules are formalized | Weighs intent, context, and user experience |
| Unexpected exploration | Follows programmed paths | Adapts direction when spotting new signals |
| Case volume | Runs many cases with diverse data | Case volume bounded by human time |
| Maintenance | Requires updating scripts, fixtures, and environments | Requires skill, notes, and knowledge upkeep |
| Evidence | Logs, reports, traces, snapshots, assertion outcomes | Notes, observations, screenshots, videos, reasoning |
| Continuous execution | Integrates into pipelines | Requires schedules and human operators |

Automation does not eliminate evaluation responsibility. An automated test can pass due to a weak oracle, unrepresentative data, or scripts missing the intended behavior. Likewise, manual testing is not inherently deeper; merely repeating a scripted checklist without questioning may miss additional risks.

## 2. Start from Objectives and Risk

Do not begin by asking "Can we script this feature?" Start with:

- Which risks need reduction?
- Who or which component could be impacted?
- Which behaviors need verification?
- Can the right outcome be expressed as clear rules?
- Can outcomes be observed via reliable data or signals?
- How frequently must this be checked?
- What could humans catch that scripts have not specified?

For example, in a checkout payment feature, different risks demand different verification approaches:

- Totals and fees calculated accurately: usually suits automated tests with boundary data and exact oracles.
- Retries never create duplicate transactions: suits automated tests checking ledgers and idempotency records.
- Users understand failure messages when payment fails: requires human evaluation of UX and copy.
- Dispute handling flows are intuitive for support staff: may need usability testing, interviews, or operational simulations.

One feature often carries multiple risk layers. You do not need to pick a single method for the entire feature.

## 3. Criteria for Identifying Automation Candidates

A test is generally a strong automation candidate when it exhibits several of these traits:

1. Clear business or technical rules.
2. Repeatable inputs and initial state.
3. Expected outcomes observable and verifiable by machine.
4. Frequently executed operations.
5. High regression value across ongoing changes.
6. Large volume of combinations or data to check.
7. Manual execution is error-prone or time-consuming.
8. Environments and dependencies are controllable or replaceable by appropriate test doubles.
9. Scripts remain stable across unrelated UI changes.
10. Construction and maintenance costs are outweighed by long-term benefits.

Not every criterion needs to hold. Use these as evaluation criteria rather than rigid laws.

### 3.1. Clear and Decidable Rules

Examples:

- If quantity equals 0, disallow placing the order.
- If submitted version differs from current version, return conflict.
- If post-discount subtotal is below the free-shipping threshold, charge shipping.
- If user lacks permission to read invoices, withhold invoice data.

These rules translate into decision tables, conditions, or invariants. Machines can evaluate outcomes once inputs and oracles are defined.

Conversely, "Does this page feel trustworthy?" lacks a crisp machine oracle unless the team defines specific metrics or survey data. Testers can evaluate it using qualitative methods or user research.

### 3.2. Frequency and Reusability

A test running on every build, deployment, or day accumulates massive value. A test run once for a rare one-off decision may not justify scripting unless risk consequences are severe.

Consider:

- Expected runs per month or year.
- Number of branches and datasets to repeat.
- Number of versions or environments to verify.
- Effort required if executed manually.
- Execution time and result analysis time.

High frequency amplifies automation returns, yet never compensates for a wrong oracle or a fragile test.

### 3.3. Controllability of Inputs and State

Automated tests need reliable initial state creation. If tests depend on shared data, real wall time, flaky external services, or unresettable state, results fluctuate.

Improve controllability via:

- Fixtures and factories creating isolated data.
- Fixed seeds for random data.
- Clock abstraction to control time.
- Fakes or stubs for external dependencies.
- Dedicated sandboxes or tenants.
- Test-data preparation APIs.
- Controlled cleanup after each run.

If dependencies cannot be controlled, consider contract tests, scoped integration tests, or prepared manual evaluation rather than forcing a brittle E2E script.

### 3.4. Checkable Oracles

Automation needs to know what proves the result right. Oracles can be:

- Return values or HTTP statuses.
- Database states.
- Emitted events.
- Record counts or ledger sums.
- Access permission states.
- Cross-resource invariants.
- Completion times or resource metrics.

Checking only "the page opened" when the requirement is "the user completes checkout without double-charging" is an inadequate oracle.

## 4. Areas Usually Requiring Human Evaluation

Humans excel when criteria rely on context, perception, interpretation, or spotting unforeseen issues.

Activities typically needing human evaluation:

- Workflow usability and comprehensibility.
- Copy clarity, appropriateness, and consistency.
- Visual aesthetics and layout.
- Accessibility in situations needing observation and judgment.
- Exploring unexpected paths.
- Alignment with real user workflows.
- Perceived trust and sense of safety.
- Ambiguous or underspecified business decisions.
- Quality of explanatory guidance when errors occur.

This does not mean all UI, accessibility, or content checks must be manual. Many rules can be automated, leaving judgment calls to humans.

### 4.1. Usability and Experience

Machines can check:

- Button exists and is enabled.
- Label is bound to input.
- Flow navigates to the right page.
- Form displays errors at known selectors.
- Response time stays under a threshold.

Humans must evaluate:

- Does the user understand what to do next?
- Do error messages explain how to recover?
- Does the flow cause confusion or unnecessary stress?
- Can users achieve their goal unassisted?
- Do steps match real-world usage context?

An automated check confirming a "Pay" button is present does not prove users understand the final amount or refund terms.

### 4.2. Exploratory Testing

Exploratory testing blends learning, test design, and execution in one activity. Testers observe system responses and decide what to probe next.

It is particularly useful when:

- New features have poorly understood behaviors.
- Specifications have gaps or contradictions.
- Complex state interactions are hard to predict.
- Bugs outside scripted scenarios must be found.
- The product needs evaluation in realistic user contexts.

Once an exploratory session uncovers a stable, repeatable rule, convert that finding into an automated regression test. Do not automate every exploratory click before knowing what truly needs protection.

### 4.3. Content and Context Evaluation

Machines can check mandatory strings, placeholders, formats, lengths, or translation presence. Humans check whether wording feels natural, carries the right tone, is understandable, and fits business consequences.

For example, "Transaction unsuccessful" may pass a string check yet remain unhelpful. Users need to know whether funds were deducted and what to do next. That is a content and trust problem, not just a text check.

## 5. Areas Suited to a Hybrid Model

Many activities benefit from combining automation with human evaluation. Machines handle repetition and evidence collection; humans interpret, explore, and decide.

| Activity | Automated part | Human part |
|---|---|---|
| UI review | Screenshots, DOM checks, dimensions, states | Evaluating layout, clarity, feel |
| Accessibility | Checking structure, roles, labels, automated rules | Keyboard navigation, screen readers, experience |
| API contract | Validating schemas, statuses, headers, payloads | Evaluating if contract accurately serves business |
| Performance | Generating workload, measuring percentiles and resources | Interpreting trade-offs and acceptability |
| Reporting | Aggregating metrics and detecting threshold breaches | Analyzing root causes and impact |
| Exploratory | Preparing data, recording traces, saving sessions | Steering exploration and spotting odd behaviors |
| Content | Checking missing strings, formats, lengths | Evaluating tone, clarity, appropriateness |
| Regression | Running stable test suites | Reviewing new findings and deciding additions |

Hybrid models work best when both sides have clear roles. Machines should not draw subjective conclusions from crude signals; humans should not manually repeat calculations that have exact oracles.

## 6. Automation vs. Manual Evaluation Decision Matrix

Use this matrix as an initial screening guide.

| Test characteristic | Lean toward | Rationale |
|---|---|---|
| Clear rules, deterministic outcome | Automation | Oracle expressible as assertions |
| Frequent runs and large datasets | Automation | High repetitive return |
| Critical regression checks | Automation | Early detection of unintended changes |
| Many combinations to verify | Automation | Machines generate and run data at scale |
| Evaluating feel or context | Human | Requires judgment |
| New, poorly understood behavior | Human exploratory | Must learn before locking in rules |
| Mix of crisp assertions and UX | Hybrid | Machine checks deterministic parts; human judges interpretation |
| Unstable dependencies | Lower-layer/contract tests; manual at E2E | Avoid brittle tests and false alarms |
| Rare one-off check, high script cost | Guided manual | Scripting cost may never pay back |
| Very high risk, severe impact | Multi-layer hybrid | Demands independent evidence and review |

The matrix is not a rigid decree. One test can be partially automated while leaving the rest to human evaluators.

## 7. Cost-Benefit Evaluation

Automation carries upfront and ongoing maintenance costs. Never compare manual execution time solely against script runtime.

Costs include:

- Analyzing requirements and designing oracles.
- Building frameworks or fixtures.
- Writing and reviewing scripts.
- CI/CD integration.
- Maintaining test data.
- Updating scripts when product or selectors change.
- Investigating flaky tests and false failures.
- Upgrading environments and dependencies.
- Training operators and interpreting reports.

Benefits include:

- Less time spent on repetitive execution.
- Higher testing frequency.
- Greater data and combination coverage.
- Faster feedback.
- More consistent results.
- Repeatable logs and evidence.
- Fewer manual execution mistakes.

### 7.1. Estimating Break-Even Point

A simple model:

\[
\text{Net benefit} =
N(C_m - C_a) - C_i - C_{maint}
\]

Where:

- \(N\): expected runs over the evaluation period.
- \(C_m\): cost per manual run.
- \(C_a\): cost per automated run, including operation and analysis.
- \(C_i\): initial investment cost.
- \(C_{maint}\): maintenance cost over that period.

Example:

- One manual test takes 20 minutes.
- Automated run and result review take 3 minutes.
- Test runs 40 times in a quarter.
- Initial investment is 5 hours.
- Quarterly maintenance is 2 hours.

Execution savings:

\[
40 \times (20 - 3) = 680 \text{ minutes}
\]

That equals roughly 11 hours 20 minutes. Subtracting 7 hours of investment and maintenance leaves an estimated net time gain of about 4 hours 20 minutes.

This is only an estimation model. It excludes the value of early bug detection, risk reduction, or flaky test drag. For high-risk features, preventing incidents can outweigh pure time savings.

### 7.2. Do Not Automate Merely Because You Can

A test might be scriptable yet:

- Runs only once.
- UI changes constantly.
- Oracle is hard to formalize.
- External environment is unstable.
- Testers must watch for unforeseen factors.
- Script repair costs exceed gained value.

In such cases, structured manual testing or automating at a lower layer fits better.

## 8. Scoring Automation Candidates

Teams can use a simple rubric to compare candidates. Scores structure discussion without replacing engineering judgment.

Example 1-to-5 scale per criterion:

| Criterion | Low score | High score |
|---|---|---|
| Run frequency | Very rare | Runs every build or frequently |
| Stability | Behavior changes constantly | Stable rules and interfaces |
| Oracle clarity | Hard to define pass/fail | Clear, measurable outcomes |
| Data setup ease | Hard to create and reset | Easy, independent creation/reset |
| Regression value | Low impact | Protects critical feature or risk |
| Repetition volume | Few cases | Many datasets or combinations |
| Maintenance cost | Very high | Low and easy to fix |
| Machine suitability | Needs deep judgment | Decidable by rules |

Add points for favorable traits and subtract for cost or fragility. If summing scores, publish the weights. Avoid one universal threshold across every product team.

### 8.1. Risk-Based Weighting

A billing calculation check may warrant priority automation even at moderate run frequency because miscalculations carry severe consequences. A minor styling check might be evaluated manually periodically.

Weights can factor in:

- Impact: severity if a bug escapes.
- Likelihood: probability of the bug occurring.
- Frequency: execution cadence.
- Repeatability: ability to reproduce conditions.
- Oracle clarity: precision of expected results.
- Maintenance cost: upkeep effort.

A high-risk test with an unclear oracle may need a workshop with the product owner before automating. Never code assertions on unconfirmed assumptions.

### 8.2. Classification Outcomes

After evaluation, assign a decision:

- **Automate now:** eligible with clear returns.
- **Automate later:** valuable, yet requires stabilizing data, APIs, or oracles first.
- **Hybrid:** machine verifies deterministic parts; human judges context.
- **Manual with charter:** human executes against mission, scope, and records evidence.
- **Defer:** insufficient information or insufficient risk priority.

Every decision needs a rationale and a review trigger.

## 9. Choosing the Right Layer to Automate

A test can be automated across multiple layers. Lower layers run faster and more reliably, yet may not verify full integration.

| Layer | Suited for | Limitations |
|---|---|---|
| Unit | Pure rules, calculations, validation, state transitions | Does not prove real integration |
| Component/service | Service behavior with controlled dependencies | May miss environment configuration |
| API/contract | Schemas, authorization, statuses, data, service interactions | Does not fully verify UI experience |
| Integration | Real databases, queues, caches, dependencies | Slower; requires environments and data |
| End-to-end | Critical workflows across components | Easily slow and brittle if overly broad |
| Visual/UI | Select visual states and user flows | Snapshots can break on unrelated tweaks |

### 9.1. Automate Rules at Lower Layers When Possible

Example calculating shipping fees:

- Unit tests verify thresholds and calculation rules.
- API tests verify contract returning totals and fees.
- Integration tests verify order data and transactions.
- E2E tests verify users can complete checkout.
- Humans evaluate whether fee breakdowns are clear in context.

There is no need to push every boundary combination into E2E if unit or API tests verify them accurately.

### 9.2. Reserve E2E for High-Value Journeys

E2E suits core workflows such as login, checkout, refunds, or access provisioning. Keep counts restrained and prioritize high-risk business paths.

If one E2E test checks too many unrelated conditions, failures become hard to diagnose. Split tests by objective and keep oracles clear.

## 10. Feature Selection Example

Suppose a checkout feature has these requirements:

- Totals must calculate accurately.
- Coupons must obey validity dates and usage limits.
- Retries must not create duplicate orders.
- Users must clearly understand fees, discounts, and total before confirming.
- Checkout flow must be usable on mobile devices.

Allocation:

| Requirement | Primary method | Rationale |
|---|---|---|
| Calculate totals | Unit/API automation | Arithmetic rules and crisp oracle |
| Time-bound coupons | Automation with controlled clock | Repeatable time-boundary verification |
| Concurrent coupon limits | Integration/concurrency automation | Must verify data invariants |
| Retry creates no duplicates | API/integration automation | Can check operation ID and database |
| Clear fee explanation | Human evaluation | Requires language and context understanding |
| Mobile checkout | Hybrid | Machine checks basic layout; human tests real interactions |

### 10.1. Automated Test Case: Total Calculation

| Field | Content |
|---|---|
| Test ID | AUTO-CHECKOUT-001 |
| Requirement | REQ-CHECKOUT-TOTAL-01 |
| Input | Price 200,000, quantity 2, 10% discount, fee 15,000 |
| Action | Call total calculator or preview API |
| Expected | Subtotal 400,000; discount 40,000; total 375,000 |
| Oracle | Calculation output and response |
| Automation rationale | Deterministic rule, repeated across many datasets |

### 10.2. Manual Evaluation Charter: Total Comprehensibility

| Field | Content |
|---|---|
| Test ID | MAN-CHECKOUT-002 |
| Requirement | REQ-CHECKOUT-UX-02 |
| Objective | Evaluate whether users understand components of total payable |
| Context | New user, mobile screen |
| Task | Add item, apply coupon, inspect total before confirming |
| Observation | Can user distinguish original price, discount, fee, and final payable? |
| Evidence | Observation notes, completion time, friction points |
| Conclusion | Evaluators summarize against agreed usability criteria |

The two tests complement each other: one proves the math is right, the other evaluates whether users understand the result.

## 11. Designing Charters for Manual Testing

Manual testing still requires structure. A good charter defines goal and boundaries while giving testers flexibility to explore.

A charter can include:

- Mission: what to investigate or which risk to explore.
- Scope: features, roles, and environment.
- Setup: data, accounts, and initial state.
- Timebox: execution duration.
- Heuristics: questions or observation angles.
- Evidence: notes, screenshots, videos, logs, or traces.
- Exit criteria: completion conditions.
- Findings: defects, questions, and clarifications needed.

Example:

> Explore the password recovery flow to uncover points of confusion or moments where users cannot tell what state their account is in. Try valid emails, unregistered emails, expired links, opening links on another device, and resending requests. Record what users see, ability to recover, and any inconsistencies.

A charter is not a rigid script. Testers can follow emerging leads while logging what they tried and evidence so the team can discuss findings.

## 12. Converting Manual Findings into Automated Tests

One of the best ways to build a strong regression suite is using exploratory findings to discover rules and turning reproducible defects into automated tests.

Process:

1. Tester explores and spots anomalous behavior.
2. Record initial state, data, actions, and outcomes.
3. Confirm the defect with domain experts or requirement owners.
4. Find minimal reproduction conditions.
5. Select the right test layer.
6. Write an explicit oracle.
7. Add the regression test to the appropriate suite.
8. Retain charters or exploratory sessions if unmodeled risk areas remain.

Do not immediately automate a randomly failing defect before understanding its conditions. Gather traces, data, and execution schedules first to establish stable reproduction.

### 12.1. Conversion Example

Finding: when two users apply a coupon with one use remaining simultaneously, both orders receive the discount.

Initial facts:

- Coupon limit = 1.
- Two users with valid carts.
- Two checkout requests sent concurrently.
- Both responses report coupon applied.

Rule to confirm: total coupon applications never exceed the limit.

An automated test can place a barrier at quota check and verify that only one transaction succeeds, coupon usage does not exceed 1, and order ledgers match.

If policy for simultaneous contention over the last slot is unclear, confirm expected behavior with the product owner before locking in assertions.

## 13. Selecting Automation for Regression

Regression tests verify that new changes do not break existing behavior. They are generally high-value automation candidates because they run repeatedly across changes.

Prioritize:

- Core calculation rules.
- Authorization and data boundaries.
- Validation and boundary values.
- API contracts.
- Critical state transitions.
- Transactions and idempotency.
- Revenue-critical or data-critical workflows.
- Past bugs with stable reproduction.

Keep some manual checks for:

- Exploring new changes.
- Evaluating UX and copy.
- Rare context-heavy situations.
- Areas whose oracles cannot yet be adequately expressed by machines.

### 13.1. Do Not Equate Regression with E2E

Regression can run at unit, API, integration, contract, or E2E layers. Pick the lowest layer capable of checking the risk with sufficient confidence.

A fast unit test can guard hundreds of boundary values. An E2E smoke test verifies key integration and workflows. An exploratory session uncovers new risks absent from the suite.

## 14. Automation and Test Oracles

Weak oracles are a leading cause of false safety in automation.

Examples:

- Checking page returns 200 without checking data.
- Checking button exists without checking action.
- Checking success toast without verifying transaction commit.
- Checking one record appears without checking for duplicates.
- Pixel-perfect screenshot comparison when dynamic content has no business impact.

### 14.1. Oracles Should Verify the Right Invariants

For order creation:

- Exactly one order per operation ID.
- Line items and totals accurate.
- Valid order status.
- Correct payment reference if paid.
- Event emitted per contract.
- Retries create no second side effect.

A single test may verify only a subset of invariants if its scope is explicit. Reports, however, must not misrepresent that test as proving the entire workflow.

### 14.2. Human Evaluation Needs Criteria Too

To keep manual findings discussable and repeatable, define:

- Who the evaluators are.
- Usage context.
- Tasks to complete.
- Observation criteria.
- Severity classification guidelines.
- Required participant or session counts if conducting user research.

Humans can still disagree. Retain evidence and reasoning rather than treating subjective remarks as absolute truth.

## 15. Risks of Over-Automation

Improper automation can degrade testing quality:

- Tests coupled to unstable selectors or DOM structure.
- Assertions checking implementation details rather than contracts.
- Oversensitive snapshots breaking on unrelated tweaks.
- Tests sharing data and interfering with each other.
- Automatic retries masking flaky tests.
- Suites running so slowly teams ignore results.
- False positives eroding trust.
- False negatives from inadequate oracles.
- Tests exercising only happy paths.
- Overengineered frameworks requiring more expertise to fix tests than product code.

### 15.1. Flaky Tests

Flaky tests yield differing outcomes despite unchanged code and critical conditions. Causes include race conditions, fixed sleeps, unstable dependencies, shared data, clocks, or environments.

Never just bump retry counts to turn pipelines green. Retries help gather evidence yet never solve root causes. Classify flaky tests, log execution timelines, and fix non-determinism.

### 15.2. Maintenance Cost

A huge suite riddled with false failures slows feedback. Track:

- Execution duration.
- Flaky rate.
- Real product defects caught.
- Maintenance effort.
- Rate of skipped or disabled tests.
- Failure investigation time.

Delete or fix tests based on risk analysis and evidence, not merely because a test turned the pipeline red.

## 16. Risks of Over-Reliance on Manual Testing

Relying solely on manual checks also has limits:

- Repetitive steps are easily skipped.
- Testers may forget boundary values.
- Hard to execute large combination sets.
- Hard to repeat identically after changes.
- Outcomes vary with individual skill and available time.
- Regression may not run on every build.
- Evidence and traceability can lack consistency.

Checks with clear oracles and high frequency belong in automation, freeing human time for higher-value exploration and judgment.

## 17. Scoping Automation by Risk

You do not need to automate the entire application. Scope by risk:

| Risk level | Examples | Approach |
|---|---|---|
| Very high | Billing, authorization, transactions, critical data | Multi-layer automation, human review, release controls |
| High | Core workflows, key integrations | API/integration regression plus select E2E |
| Medium | Search, filtering, standard settings | Value-driven automation plus targeted manual evaluation |
| Low | Low-impact copy, rapidly changing areas | Manual checks or lightweight automation |

Classify by consequence and likelihood, not user volume alone. A rare operation capable of data loss may demand strict controls.

### 17.1. Balancing Coverage and Reliability

A strong test suite does not simply maximize script count. Balance:

- Rule coverage.
- Data and boundary coverage.
- Workflow coverage.
- Real defect detection power.
- Test stability.
- Feedback speed.
- Maintenance cost.

If one slow, flaky E2E test verifies 20 rules, move most rules down to unit/API tests and keep one E2E smoke test for integration.

## 18. Example-Based Decision Matrix

| Item | Clear oracle? | Runs frequently? | Judgment needed? | Suggested decision |
|---|---|---|---|---|
| Calculate VAT | Yes | Yes | Low | Automate |
| Check API roles | Yes | Yes | Low | Automate |
| Verify p95 under workload | Yes, if metric defined | Per release or capacity review | Yes for interpretation | Hybrid |
| Evaluate error copy wording | Partial | On content changes | High | Hybrid |
| Explore new workflow | Incomplete | On major changes | High | Human first, automate stable findings later |
| Test file uploads across sizes | Yes | Yes | Low to moderate | Automate at API/integration |
| Evaluate checkout trustworthiness | Hard to formalize fully | Per UX research or changes | High | Human |
| Test duplicate requests | Yes | Yes | Low | Automate |
| Check responsive layout | Partial | On UI changes | Yes | Hybrid |

## 19. Designing a Test Plan for Automated and Manual Parts

A test plan can specify:

| Field | Content |
|---|---|
| Requirement ID | Source requirement |
| Risk ID | Mitigated risk |
| Test ID | Test identifier |
| Test objective | Verification goal |
| Method | Automated, manual, or hybrid |
| Layer | Unit, API, integration, E2E, exploratory |
| Input/setup | Data and initial state |
| Expected result | Outcome to verify |
| Oracle/evidence | How to evaluate |
| Frequency | When to run or evaluate |
| Owner | Responsible person or team |
| Maintenance trigger | When to review or update |

### 19.1. Requirement Breakdown Example

Requirement: "Users can pay for orders securely and clearly understand the amount payable."

| Test ID | Objective | Method | Evidence |
|---|---|---|---|
| PAY-AUTO-01 | Calculate subtotal, tax, and fees accurately | Automated unit/API | Values and responses |
| PAY-AUTO-02 | Retries create no duplicate payments | Automated integration | Ledger and idempotency record |
| PAY-AUTO-03 | Unauthorized users cannot view other tenants' payments | Automated API/security | Status, body, and audit |
| PAY-HYB-04 | Fee details display clearly before confirmation | Hybrid | DOM/screenshots and user evaluation |
| PAY-MAN-05 | Explore flow when provider returns ambiguous result | Manual exploratory + trace | Session notes, trace, and findings |

One large requirement can be covered by multiple tests using different methods. Do not force everything into one script.

## 20. Managing Manual and Automated Tests Together

To keep both efforts aligned:

- Share common requirement IDs and risk IDs.
- Use test ID conventions distinguishing methods if helpful.
- Store or link results in the same test management system.
- Record product versions and environments.
- Link automation reports with manual sessions.
- Convert confirmed findings into regression tests.
- Periodically review duplicate or obsolete tests.

### 20.1. Avoid Double-Counting Coverage

If an automated test and a manual test verify the exact same assertion, do not count them as two distinct business rules covered. Report separately:

- Requirement coverage.
- Risk coverage.
- Method coverage.
- Execution coverage.

Each metric answers a different question.

### 20.2. Meaningful Status Reporting

An automated test can be:

- Passed.
- Failed.
- Blocked.
- Skipped.
- Flaky or inconclusive.

A manual evaluation can be:

- Meets criteria.
- Does not meet criteria.
- Finding requiring investigation.
- Insufficient evidence.
- Blocked by environment or data.

Do not force subjective evaluations into binary pass/fail without clear criteria and evidence.

## 21. Human Roles in the Automation Lifecycle

Humans participate across stages:

1. Identifying risks and priorities.
2. Clarifying requirements and expected results.
3. Selecting test layers and methods.
4. Reviewing scripts, fixtures, and oracles.
5. Interpreting failures and distinguishing product bugs from test bugs.
6. Exploring untested areas.
7. Evaluating outcomes in release context.
8. Deciding which tests to add, update, or retire.

Good automation reduces repetitive toil so humans can focus on harder questions. It does not turn quality into an uninterpreted pass/fail counter.

## 22. When to Re-Evaluate Decisions

Automation decisions are never permanent. Revisit when:

- Business rules change.
- UI or APIs churn frequently.
- Tests turn flaky.
- Maintenance cost exceeds benefit.
- Dependencies gain stable sandboxes or contracts.
- New findings reveal missing oracles.
- Execution frequency shifts.
- Business risk rises or falls.
- The product migrates architectures or platforms.

A manual test can become an automation candidate once behavior stabilizes. An automated test can shift to hybrid if judgment-heavy evaluation grows.

## 23. Common Mistakes

- **Automating everything:** inflates maintenance and overlooks necessary judgment.
- **Failing to automate stable regressions:** wastes repetitive manual effort.
- **Choosing by available tools:** methods driven by frameworks instead of risk.
- **Missing clear oracles:** tests pass without proving right behavior.
- **Cramming too many assertions into one E2E:** hard to diagnose and brittle.
- **Automating UI too deeply:** scripts couple to frequently changing layout details.
- **Using screenshots as absolute oracles:** breaks on dynamic content and environment differences.
- **Testing only happy paths:** misses risks, boundaries, and errors.
- **Masking flakiness with retries:** loses reliability signal.
- **Failing to record manual outcomes:** findings are hard to reproduce and trace.
- **Not converting reproducible bugs into regressions:** old bugs return.
- **Skipping maintenance cost reviews:** suites bloat while value drops.
- **Equating automation coverage with quality:** lots of scripts do not prove risk control.
- **Never revisiting decisions:** tests fall out of sync with the evolving product.

## 24. Automation Selection Checklist

| Group | Question |
|---|---|
| Risk | Which risk is mitigated and what are the consequences? |
| Rule | Is the right behavior clearly specified? |
| Oracle | Can machines reliably determine pass/fail? |
| Data | Can inputs be created and reset? |
| Environment | Are dependencies and environments controllable? |
| Frequency | How often must the test run? |
| Repetition | Are there many datasets or combinations to repeat? |
| Stability | Are behavior and interfaces sufficiently stable? |
| Layer | Which layer tests the risk at lowest cost? |
| Human judgment | Is judgment needed on UX, copy, or context? |
| Maintenance | Who maintains it and what is expected cost? |
| Evidence | How is evidence stored and traced? |
| Hybrid | Can machine checks and human evaluation be split? |
| Review trigger | When should this decision be revisited? |

## 25. Practical Process

When deciding what to automate and what needs human evaluation:

1. Read requirements and identify risks to control.
2. Break large requirements into testable behaviors and invariants.
3. Define inputs, initial state, and oracles per behavior.
4. Assess stability, frequency, repeatability, and data controllability.
5. Identify areas needing contextual judgment or unexpected exploration.
6. Estimate build, execution, maintenance, and analysis costs.
7. Choose automated, manual, hybrid, automate later, or defer.
8. Pick the right test layer for each risk.
9. Write test cases or charters with expected results and evidence.
10. Link tests to requirements, risks, and owners.
11. Pilot, evaluate stability, and assess defect-detection value.
12. Convert stably reproducible manual findings into regression tests.
13. Review flaky rates, maintenance costs, and risk coverage periodically.
14. Update decisions when product, data, or requirements change.

Good automation selection does not aim to maximize script count. It aims to deploy machines where rules, data, and oracles are sufficiently crisp; reserve human time for exploration, interpretation, and contextual evaluation; and combine both on critical risks. When every choice has a rationale, expected result, evidence, and owner, teams can sustain effective test suites without mistaking script volume for quality assurance.
