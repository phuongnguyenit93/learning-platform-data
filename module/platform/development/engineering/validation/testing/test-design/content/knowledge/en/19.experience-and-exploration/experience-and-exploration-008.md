# Turning Valuable Findings into Appropriate Regression Tests

Exploratory testing, user feedback, production incidents, and defect investigations often generate findings that the existing test suite does not cover. A finding may point to a misunderstood business rule, an overlooked processing branch, data changing in an unexpected order, or an interaction across components causing a failure. If the team only fixes the defect without preserving the discovered scenario, the defect may reappear in a later change.

However, not every observation should be converted verbatim into a regression test. You must confirm the finding has value, understand the behavior to protect, reproduce the scenario, find the appropriate test level, and write a sufficiently clear oracle. Good regression tests protect a confirmed rule or behavior, run repeatably, and catch regressions at a reasonable maintenance cost.

This lesson presents how to turn valuable findings into regression tests in the test design workflow. The focus is on collecting evidence, classifying and prioritizing findings, minimizing reproduction scenarios, choosing test levels, defining expected results, automating appropriately, and maintaining traceability.

## 1. What is a valuable finding?

A valuable finding is an observation that changes the team's understanding of risks, requirements, or actual system behavior. It may confirm a defect, expose a gap in specifications, or show that a rarely considered scenario can actually happen.

Examples:

- An order is charged a shipping fee based on the old address after the customer changes the address.
- An unauthorized user can still call an API even though the action button was hidden in the UI.
- Two concurrent booking requests both receive the same last seat.
- A payment callback is sent twice and causes the transaction to be recorded twice.
- A date that is valid in format yet does not exist on the calendar, such as February 30.
- An import operation accepts data missing a required field and creates an incomplete record.
- A defect appears only on a specific browser version or with a specific configuration.

A finding can be valuable even before determining whether it is a defect. For example, users expect behavior different from how the team understood the requirement. This signals a need to clarify rules and risks. Do not rush to turn an unconfirmed expectation into a test's expected result.

### 1.1. Classifying sources of findings

| Source | Example | Value it can bring |
|---|---|---|
| Exploratory testing | Tester tries action sequences outside scripted scenarios | Uncovers uncovered branches or interactions |
| Defect report | User reports wrong amount or status | Evidence of observed defect |
| Production incident | Service processes duplicate transactions | Uncovers operational and integrity risks |
| Logs, metrics, traces | Timeout rate increases after a change | Suggests scenarios needing investigation |
| Customer support | Multiple users cannot complete a flow | Uncovers recurring or wide-impact issues |
| Code review | A new branch does not fully handle an enum | Catches risk before failure occurs |
| Security review | API skips scope-based authorization checks | Uncovers security risks |
| Requirement changes | A new rule invalidates an old assumption | Identifies tests needing update or removal |

Not every source provides enough evidence to conclude. An anomalous metric can be a signal, yet needs further investigation to identify concrete conditions and behavior.

### 1.2. Distinguishing finding, symptom, and root cause

- **Finding:** what the tester or user observed.
- **Symptom:** direct manifestation of the problem, such as the wrong total on screen.
- **Root cause:** technical or business reason the symptom occurred, such as shipping fee not recalculated after address change.
- **Rule to protect:** confirmed behavior that the regression test must verify, such as shipping fee matching the selected address at order confirmation.

Tests checking only symptoms may miss the root cause. Conversely, tests tightly coupled to an implementation detail may break during code refactoring even while behavior remains correct. Design tests around rules and observable outcomes.

## 2. Confirming a finding before writing a regression test

Before adding a test, determine what happened and what the right behavior must be. Without confirming the rule, a test may lock in faulty behavior or an unagreed assumption.

A basic triage workflow:

1. Read the finding description and gather original evidence.
2. Identify the related feature, actor, data, and environment.
3. Try reproducing with repeatable steps.
4. Compare actual results against approved requirements, business rules, or contracts.
5. Assess impact scope and risk level.
6. Classify the finding and decide next actions.

### 2.1. Common triage outcomes

| Outcome | Meaning | Appropriate action |
|---|---|---|
| Confirmed defect | Actual behavior violates requirement or contract | Fix defect and design regression test |
| Unclear specification | No basis to determine expected result | Clarify with business owner before locking oracle |
| Working as designed | Reporter expectation differs from current rule | Explain, update docs, or consider requirement change |
| Duplicate finding | Another defect or test already recorded the same issue | Link evidence; add new conditions if valuable |
| Not yet reproducible | Conditions producing the defect not found yet | Preserve evidence, investigate further, or monitor |
| Environment or test data issue | Problem does not belong to product behavior | Fix setup; add test only if protecting environment mechanisms |
| Latent risk | No failure observed yet, yet path to significant defect exists | Assess risk and design preventive test if appropriate |

"Not yet reproducible" does not equal "no defect." Data, event order, configuration, or timing conditions may be missing. Record what was tried and what evidence is lacking to avoid closing findings prematurely.

### 2.2. Determining correct behavior from authoritative sources

Expected results should rest on a confirmed source:

- Requirements or acceptance criteria.
- Business rules approved by business owners.
- API contracts or schemas.
- State models or decision tables.
- Security and authorization policies.
- Published operational rules or SLAs.

If sources conflict, record the discrepancy and request a decision from an authorized stakeholder. Do not use the system's current output as proof that the system is right.

## 3. Recording findings with enough detail to reproduce

A description like "sometimes payment is wrong" is insufficient to write a test. Record conditions likely to affect outcomes.

Information to collect:

- Finding ID or defect ID.
- Occurrence timestamp and timezone.
- Application version, build, or release.
- Relevant environment and configuration.
- Actor, role, and permissions.
- Initial state of data.
- Specific inputs, units, and data sources.
- Steps in exact sequence.
- Actual result and expected result per confirmed source.
- Reproduction frequency or occurrence rate if known.
- Request ID, correlation ID, logs, traces, or screenshots sanitized of sensitive data.
- Impact on users, data, money, or operations.

### 3.1. Finding record template

| Field | Content |
|---|---|
| Finding ID | Unique finding identifier |
| Summary | One-sentence description of observed behavior |
| Source | Exploratory, support, production, review, or other source |
| Build / environment | Version, environment, configuration |
| Actor | Role, permissions, and resource scope |
| Preconditions | State and data prior to action |
| Input | Concrete values, units, timestamps, or payload |
| Steps | Ordered steps |
| Actual | What was observed |
| Expected basis | Related requirement, rule, or contract |
| Evidence | Request ID, trace, logs, screenshots, or sanitized data |
| Impact | Consequences and affected scope |
| Reproducibility | Always, intermittent, or not yet reproduced |

Do not put passwords, tokens, real payment details, or unnecessary personal data into test cases. Replace them with synthetic fixtures and safe references to evidence managed under organizational policy.

### 3.2. Separating observed facts from hypotheses

Example:

| Type | Content |
|---|---|
| Observation | Two orders booking the same last seat both received Confirmed status |
| Evidence | Two requests with overlapping timestamps; both returned success; remaining seats became -1 |
| Hypothesis | Capacity check and reservation write are not inside the same atomic operation |
| To verify | Reproducible with two concurrent sessions; data and logs determine read/write order |
| Rule to protect | Do not confirm booking counts exceeding available capacity |

Hypotheses guide investigation yet should not be recorded as confirmed root causes without evidence.

## 4. Assessing finding value and priority

Not every finding requires a new regression test or the same urgency. Consider consequences, likelihood of recurrence, exposure, and detection cost.

Commonly used factors:

- **Impact:** severity of consequences if the defect occurs.
- **Likelihood:** probability the defect recurs or appears under similar conditions.
- **Exposure:** number of users, transactions, data, or components potentially affected.
- **Detectability:** ability to detect the defect before causing consequences.
- **Recurrence:** how many times the defect appeared or whether it recurred after fixes.
- **Change proximity:** whether the area recently changed or has changing dependencies.

A simple scoring method is Impact × Likelihood on a 1–5 scale. Scores rank relative order; they are not statistical probabilities. If the organization has an official risk matrix, use it and note the rationale.

| Level | Example | Suggested action |
|---|---|---|
| Critical | Financial loss, data exposure, severe authorization bypass, unrecoverable data loss | Prioritize fix and add protective tests before release |
| High | Wrong transaction state, overbooking capacity, bug affecting many users | Add regression test at level able to catch cause; include in critical suite |
| Medium | Rarely used branch wrong yet has a workaround | Add appropriate test and include in scoped regression |
| Low | Minor discrepancy, narrow impact, easy to spot and recover | Consider automated test, manual check, or monitoring |

Do not rank solely by frequency. A rare defect with severe security or financial consequences may still require high priority.

## 5. Finding the minimal reproduction scenario

A finding often contains unnecessary steps and data. Reduce the scenario to the smallest condition that still makes the defect appear. This is crucial for creating fast, stable, easily diagnosed tests.

### 5.1. How to minimize a scenario

1. Retain the actor, state, and data directly tied to the defect.
2. Remove actions that do not affect the outcome.
3. Reduce the number of records or events.
4. Simplify input values while preserving the failing class or boundary.
5. Keep event order if the defect depends on sequence.
6. Keep configuration or environment version if they are trigger conditions.
7. Re-run after each reduction step to confirm the defect still appears.

Do not delete a condition merely because it looks unimportant. If the defect depends on timing, concurrency, or prior state, shortening the scenario may accidentally eliminate the cause.

### 5.2. Example minimizing a fee-calculation defect

The initial finding had many steps: log in, add multiple items, change quantities, pick address, switch payment method, return to cart, and place order. Upon investigation, the defect occurred only when the fee used the old address.

The minimal scenario can be:

1. Create a valid cart with one item.
2. Prepare address A with fee 20,000 VND and address B with fee 35,000 VND.
3. Select A so the system calculates the fee.
4. Switch to B.
5. Submit order placement request.
6. Check fee in payload and saved order.

Expected result: the order must use the 35,000 VND fee per fee rules at confirmation time. The scenario need not keep steps unrelated to changing the address.

### 5.3. When a defect does not reproduce reliably

If the defect appears only intermittently:

- Record frequency and attempt counts.
- Use deterministic data and seeds if randomness exists.
- Control timing, timezone, and event ordering.
- Use deterministic barriers or hooks for concurrency.
- Collect correlation IDs and versions.
- Separate environment latency from product behavior.

Do not turn an uncontrolled random test into a mandatory gate regression test without a reliable oracle and reproduction mechanism. A separate exploratory or stress test can be kept to continue hunting conditions.

## 6. From root cause to the rule to protect

Before writing a test, express what needs protection as a verifiable rule. The rule should be independent of implementation details unless the technical contract itself is the target.

Examples:

| Finding | Rule to protect |
|---|---|
| Address changed yet fee stayed unchanged | Shipping fee must be calculated from the selected address at order confirmation |
| API lets unauthorized user confirm | Only an actor with proper permission and scope may transition to confirmed |
| Duplicate callback credits money twice | A payment transaction applies at most once per idempotency key |
| Two requests both take the last seat | Total confirmed seats must not exceed available capacity |
| Nonexistent date accepted | Date field must represent a valid calendar date |
| Old response overwrites new search results | Only results belonging to the active query are displayed |

A good rule can be tested via observable inputs, states, and outcomes. If a rule merely says "function X must be called" or "variable Y must be reset," examine whether external behavior can be stated first.

## 7. Choosing the test level matching the root cause

Regression tests should sit at the lowest level capable of catching the root cause reliably. Lower levels run fast and diagnose easily; higher levels are necessary when defects depend on integrations, UI, or infrastructure.

| Level | Suitable when finding relates to | Example |
|---|---|---|
| Unit | Pure rules, calculations, branches, local validation | Discount rounded wrongly at boundary |
| Component | Interaction among layers within a component | State not reset when switching records |
| API / service | Request/response contracts, permissions, state, or idempotency | API rejects actor lacking permission |
| Integration | Communication across services, database, cache, queue, or payment sandbox | Duplicate callback updates transaction twice |
| End-to-end | User journey across multiple components and UI | Changing address in UI then confirming order |
| Performance / concurrency | Load, resource contention, or processing order | Two requests concurrently reserve last seat |
| Security | Permissions, data, trust boundaries, and unauthorized access | Accessing records outside tenant |

### 7.1. Placing tests where the cause can be caught

If the defect comes from a fee calculation function using the wrong address, a unit test for the fee rule catches it fast. Yet if the cause is the UI failing to send the updated address, a component or API test is needed. If the defect occurs only when requests pass through the gateway and order service, an integration test is needed.

A sensible strategy might keep:

- A low-level test protecting the fee calculation rule.
- An API or integration test protecting the address update flow.
- A selective E2E test if UI behavior carries its own risk.

Do not duplicate every data combination across all levels. Distribute tests by cause-detection capability and execution cost.

### 7.2. Do not blindly force the lowest level

A unit test can prove the fee function is right yet miss a wrong cache key or data not passed between services. If the finding lies at an integration boundary, keep a test at that boundary.

Practical guidelines:

- Unit for isolatable rules.
- Integration for cross-component contracts and state.
- E2E for high-value user behavior or bugs visible only across the full flow.
- Performance/concurrency for load- and contention-dependent defects.

## 8. Designing oracles for regression tests

The oracle determines pass or fail. A regression test should not merely check that a request returns success or the UI displays no error.

A strong oracle may include:

- Exact returned values.
- Before and after states.
- Data persisted in the authoritative source.
- Counts of created records or emitted events.
- Error codes and messages per contract.
- Side effects such as deducting inventory, sending notifications, or writing audits.
- Business invariants that must always hold.

### 8.1. Checking outcomes and side effects

Example of API rejecting an unauthorized user:

- Response is the rejection code per contract.
- Record state remains unchanged.
- No success audit event is created.
- No confirmation notification is sent.
- No out-of-scope data is leaked.

Asserting only HTTP 403 may miss that the system updated data before returning the error.

### 8.2. Using invariants as oracles

An invariant is a condition that must hold across all valid states. Examples:

~~~text
confirmed_seats <= total_capacity
applied_payment_count(transaction_id) <= 1
final_balance = initial_balance + credits - debits
~~~

Use invariants only when data scope and event sets are controlled. If external adjustments exist outside the scenario, include them in the calculation or isolate fixtures so the oracle is not skewed.

### 8.3. Avoid overfitting to unstable messages or details

If message wording can change with language or design, assert error codes, states, or core content per contract. When UX copy itself is the target, checking displayed text can be part of the oracle.

Do not assert a random ID, exact timestamp, or JSON field order unless the contract guarantees those values. Check meaningful properties rather than accidental run artifacts.

## 9. Complete example: payment callback processed repeatedly

Suppose a production finding shows the same payment callback was resent after a timeout. The order was marked paid twice in processing history, skewing reports.

### 9.1. Recording and triage

| Component | Content |
|---|---|
| Finding ID | FIND-PAY-014 |
| Source | Production incident |
| Actor | Payment gateway sandbox in test environment |
| Preconditions | Order in Pending state; transaction has unique ID |
| Input | Two callbacks with same transaction ID and same success outcome |
| Actual | Two business applications or duplicate payment records |
| Expected basis | Callback idempotency rule |
| Risk | Inaccurate financial figures and order status |
| Hypothesis | Duplicate callbacks are not deduplicated by transaction ID |

After confirming the contract specifies callbacks with the same transaction ID apply only once, the finding becomes a confirmed defect.

### 9.2. Rule to protect

A successfully processed transaction ID must not create additional payment records or business effects when an equivalent callback is resent. The system may return the processed result or an idempotent response per contract.

### 9.3. Choosing test levels

- Unit test for the already-processed check function if logic is isolated.
- Integration test for transactions, unique constraints, or idempotency store.
- API test for duplicate callbacks with the same transaction ID.
- No need for E2E for every callback if integration tests cover the boundary properly and UI is uninvolved in the defect.

### 9.4. Regression test case

| Attribute | Value |
|---|---|
| Test ID | TC-PAY-IDEMP-001 |
| Requirement | REQ-PAY-CALLBACK-02 |
| Finding | FIND-PAY-014 |
| Objective | Repeated success callback does not apply payment a second time |
| Preconditions | Order Pending; transaction ID unprocessed; valid amount and currency data |
| Input | Two valid callbacks sharing transaction ID, amount, currency, and outcome |
| Step 1 | Send first callback |
| Expected 1 | Transaction recorded as succeeded; order transitions per workflow |
| Step 2 | Resend callback with identical content |
| Expected 2 | System returns idempotent outcome per contract; no second payment transaction created |
| Final expected | Payment application count equals 1; balance and order state accurate; no duplicate success notifications emitted |
| Evidence | Request ID, transaction ID, payment record, order state, events, and audit log |
| Cleanup | Delete fixtures or revert test-created sandbox data |

### 9.5. Targeted expansion

Once the base test is stable, you can add:

- Same transaction ID with a different amount in payload.
- Duplicate callbacks arriving concurrently.
- Success callback arriving after a failure callback.
- Callback arriving after order cancellation.
- Timeout after committing success yet before returning response.
- Retry from queue after worker restart.

Each case needs its own expected result from the contract. Do not bundle them all into one test, making it hard to identify which rule failed.

## 10. Complete example: access control bug found during exploration

A tester notices the "Confirm" button is hidden for employees without permission, yet calling the API directly still updates the booking status.

### Rule to protect

Only an actor with confirmation permission and within the permitted resource scope may transition a request to confirmed status.

### Regression test

| Attribute | Value |
|---|---|
| Test ID | TC-BOOK-AUTH-004 |
| Finding | FIND-AUTH-009 |
| Level | API / service |
| Actor | Employee with view-only permission |
| Resource | Booking in the right branch currently awaiting confirmation |
| Action | Call confirmation API directly |
| Expected | API rejects per contract; status stays Pending; no confirmation or success notification |
| Evidence | Response, effective permissions, before/after state, and audit |

An API test is chosen because the defect lies in server-side permission enforcement. A UI test can be kept to protect hiding the button, yet a UI test does not replace an API test.

## 11. Deciding whether to automate a regression test

Not every regression test needs immediate automation. Weigh:

- Run frequency and how often the feature changes.
- Risk severity if the defect recurs.
- Stability of reproduction.
- Clarity of the oracle.
- Cost of data setup and cleanup.
- Ability to run in CI or test environments.
- Maintenance cost of tests and fixtures.

### 11.1. Signs automation is worthwhile

- Critical or recurrence-prone defect.
- Flow executed frequently in every release.
- Data and conditions can be recreated deterministically.
- Clear oracle verifiable programmatically.
- Test catches the defect at unit, API, or integration level at reasonable cost.
- Many configurations need repetition.

### 11.2. When to keep manual or exploratory checks

- Subjective evaluation, usability, or visual layout needing human judgment.
- Defect conditions not yet understood or not stably reproducible.
- External environment lacks sandboxes or deterministic data.
- Scenario has value only for a one-off investigation.
- Automation and maintenance cost exceeds expected benefit.

You can automate stable data or API checks while keeping UX evaluation manual. You do not have to choose a single mode for an entire finding.

## 12. Placing tests into the right regression suite

A new test should be placed in the right execution group to detect defects early while keeping feedback times reasonable.

| Suite group | Objective | Example |
|---|---|---|
| Smoke | Verify core system and flows work post-deploy | Basic order creation, login |
| Critical regression | Protect high-risk behavior | Access permissions, payments, inventory |
| Feature regression | Protect specific feature or module | Upload, import, search |
| Full regression | Broad coverage before release milestones | Major business flows and integrations |
| Extended / scheduled | Long, load, concurrency, or multi-config checks | Booking contention, stress, browser matrix |

Grouping depends on project pipelines and conventions. A critical test may run in smoke if time and setup allow; long concurrency tests usually belong in extended suites.

### 12.1. Using meaningful tags

Tags can describe:

- Module or capability.
- Risk level.
- Regression tier.
- Test level.
- Platform or browser.
- Data type or boundary.
- Related finding or requirement.

Avoid redundant tags or personal-name tags. Tagging conventions must be stable so pipelines select tests reliably.

### 12.2. Defining when to run

- After fixing a defect: run the direct regression test and related tests.
- When changing a component: run component tests and key dependencies.
- Before release: run critical and full regression per release criteria.
- On schedule: run concurrency, performance, or extended configurations.
- Upon a new incident: update tests and suite selection according to risk.

Do not run only the new test and conclude a fix is safe. One change can affect related behaviors.

## 13. Making regression tests stable and independent

Regression tests must run repeatably under the same conditions and yield consistent results. If a test depends on data created by a prior test or uncontrolled environments, real defects can be masked by flaky tests.

Principles:

- Each test prepares its own required state or uses fixtures with clear contracts.
- Test data uses unique identifiers and avoids collisions in parallel runs.
- Do not depend on test order unless the suite is explicitly designed as an end-to-end journey.
- Control clocks, timezones, random seeds, and external data.
- Use mocks or sandboxes where appropriate, while keeping integration tests for real service contracts.
- Cleanup deletes only data created by the test.
- Assert state after errors and after cleanup if side effects exist.

### 13.1. Avoiding fixed sleeps

For asynchronous processing, do not blindly wait a fixed duration before checking. Poll for the condition with a timeout or wait for a synchronization event supported by the harness.

Example:

~~~text
until deadline:
    result = read_order_status(order_id)
    if result == CONFIRMED:
        pass
fail("Order did not reach CONFIRMED within the contract timeout")
~~~

Timeouts should follow contracts or environment characteristics. Polling must not cause excessive load and must have a clear stop condition.

### 13.2. Do not use retries to mask flaky tests

Re-running automated tests until they pass can hide real defects. If retries are needed for transient environment issues, record the initial failure, retry reason, and final outcome. Flaky tests must be investigated, fixed, or quarantined under control with an owner and resolution deadline.

Do not move an important test into indefinite quarantine. During quarantine, maintain alternative measures to control the risk.

## 14. Avoiding duplicate or overly granular regression tests

A finding may already be covered by an existing test. Before adding a test, search related tests by requirement, behavior, data, level, and oracle.

You can:

- Extend an existing test if it already tests the right rule and adding a condition keeps it readable.
- Add a separate test if there is a distinct branch, state, or oracle.
- Create a test at another level if the defect sits at a boundary current tests do not cross.
- Link the finding to an existing test if coverage already exists and only evidence or traceability was missing.

Avoid:

- Copying a test and merely renaming its ID.
- Packing many independent rules into one giant test.
- Asserting internal details outside the contract.
- Creating tests with random data lacking saved seeds or reproducibility.
- Keeping tests for removed behaviors with no remaining risk or users.

### 14.1. When to update an old test?

If requirements change, older tests may need updated expected results. Before editing, determine whether the change is:

- An intentional requirement change.
- Fixing a bug in the test or fixture.
- A new regression breaking valid old behavior.
- An out-of-scope environment or contract change.

Do not change expected results just to turn a pipeline green without business justification. Record the decision and link it to the new requirement version.

## 15. Ensuring traceability from finding to test

A traceability chain can look like:

~~~text
Finding / Incident
   -> Reproduction steps and evidence
      -> Confirmed requirement / business rule
         -> Root cause and risk
            -> Regression test case
               -> Test suite and automation job
                  -> Test run / result / defect
~~~

Example traceability table:

| Finding ID | Requirement / Rule | Root cause area | Test ID | Suite |
|---|---|---|---|---|
| FIND-PAY-014 | REQ-PAY-CALLBACK-02 | Idempotency handling | TC-PAY-IDEMP-001 | Critical regression |
| FIND-AUTH-009 | REQ-BOOK-AUTH-01 | Server-side authorization | TC-BOOK-AUTH-004 | Critical regression |
| FIND-CHECKOUT-006 | REQ-CHECKOUT-SHIPPING-02 | Fee recalculation | TC-SHIP-FEE-003 | Feature regression |

Traceability must work in both directions:

- From a finding, see which test prevents recurrence.
- From a test, see which requirement, risk, or incident explains why the test exists.

If requirements change or a test is deleted, links help identify impact and rationale.

## 16. Measuring regression test effectiveness

Do not judge regression suite quality solely by test count. Examine:

- Pre-release regression defect detection rate.
- Number of known defects recurring.
- Rate of stable tests across multiple runs.
- Execution time and feedback latency.
- Percentage of tests linked to requirements, risks, and findings.
- Number of duplicate or low-value tests.
- Number of quarantined tests and quarantine age.
- High-risk behavior areas remaining unprotected.

Line-code coverage adds context yet does not prove tests check the right behavior. A test can execute lines of code without asserting meaningful outcomes.

### 16.1. Using recurring defects to improve the suite

When a fixed defect returns:

1. Check whether a corresponding regression test exists.
2. If yes, determine why the test missed it: wrong level, missing data, weak oracle, test skipped/not run, or flaky test.
3. If no, create a test from the reproduction scenario.
4. If the test passed yet production failed, examine differences in environment, config, load, or data.
5. Update risk ratings and suite selection.

This feedback loop ensures the regression suite reflects real risks rather than merely growing in test count over time.

## 17. Common mistakes

- **Turning every observation into a test immediately:** without confirming rules or actual results.
- **Recording only symptoms:** missing which conditions produced the failure.
- **Ignoring environment and data:** unable to reproduce or unstable outcomes.
- **Locking in unapproved assumptions:** tests turn current accidental behavior into rules.
- **Picking the wrong test level:** unit tests miss API or integration defects.
- **Asserting only the response:** missing data changes or side effects.
- **Overly large tests:** multiple goals in one scenario make diagnosis hard.
- **Overly small tests losing context:** omitting sequence or state required for failure to occur.
- **Automating too early:** test is not stably reproducible or lacks an oracle.
- **Using retries to hide defects:** pipeline stays green while defects persist.
- **Leaving tests quarantined indefinitely:** reduces protection without a recovery plan.
- **Not linking findings and requirements:** hard to know why tests exist or when to update as rules change.
- **Judging suites by count:** many tests do not equal good risk coverage.

## 18. Checklist for turning findings into regression tests

| Category | Review question |
|---|---|
| Evidence | Does the finding have clear steps, data, environment, and actual results? |
| Triage | Is it confirmed as a defect or still a hypothesis/unclear specification? |
| Authoritative source | Is the expected result backed by requirements or contracts? |
| Reproduction | Can it repeat with deterministic data and ordering? |
| Minimization | Have unrelated steps been stripped while preserving trigger conditions? |
| Root cause | Is the defect area or mechanism understood to the necessary level? |
| Risk | Have impact, likelihood, exposure, and detectability been considered? |
| Rule | Is the behavior to protect expressed independently of implementation details? |
| Level | Which of unit, component, API, integration, E2E, or concurrency fits best? |
| Oracle | Are outcomes, states, and necessary side effects checked? |
| Automation | Is the test stable, repeatable, and clearly beneficial to maintain? |
| Suite | Is the test placed in the proper group and run schedule? |
| Independence | Are fixtures, data, clocks, and cleanup controlled? |
| Flakiness | No fixed sleeps or retries hiding bugs; is there a plan to investigate unstable tests? |
| Traceability | Are finding, requirement, risk, test ID, and test run linked? |
| Maintenance | Have duplicate tests, obsolete tests, and open risks been checked? |

## 19. Practical workflow

When turning a valuable finding into a regression test, follow this sequence:

1. Record finding source, environment, actor, data, steps, and evidence.
2. Separate observations, symptoms, hypotheses, and confirmed causes.
3. Triage to identify defect, unclear spec, working-as-designed, duplicate, or environment issue.
4. Confirm expected behavior from authoritative requirements, business rules, or contracts.
5. Assess impact, likelihood, exposure, and recurrence to set priority.
6. Minimize the scenario into the smallest reproducible case preserving trigger conditions.
7. Express the rule to protect in terms of observable behavior.
8. Choose the test level that catches the cause; add another level if boundary risks exist.
9. Write oracles for outcomes, states, and side effects.
10. Decide on automation based on stability, frequency, risk, and maintenance cost.
11. Place the test into the appropriate suite and run schedule.
12. Ensure clear fixtures, data, synchronization, cleanup, and flaky-test handling.
13. Link finding, requirement, risk, test case, and test run.
14. Review again when defects recur, requirements change, or tests lose value.

A finding becomes a useful regression test only when the team understands what happened, which source defines right behavior, and which condition needs protection. Minimal reproduction scenarios, appropriate test levels, clear oracles, and complete traceability help tests detect recurring defects without creating unnecessary maintenance burdens. The regression suite should evolve based on real risks and evidence, not merely on finding counts or added test counts.
