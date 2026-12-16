# Choosing Automation Level Based on Risk and Observability

Not every testing activity should be automated, and not every manual test can be replaced by a script. A critical payment flow may need automated verification on every code change, whereas a user's first experience with a new workflow may require a tester to observe, ask questions, and explore unanticipated usage patterns. The right decision depends on failure risk, result observability, repeatability, environment stability, and maintenance cost.

**Test automation** uses tools or programs to perform part or all of testing operations, collect results, and evaluate expected conditions. **Manual testing** is an activity where humans directly execute or control scenarios, observe, and evaluate results. Both approaches can combine within one strategy.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types. Learners practice designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage. This lesson focuses on choosing the appropriate automation level based on risk and observability rather than maximizing automation for its own sake.

After this lesson, learners can:

- Distinguish manual testing, partial automation, and full automation.
- Evaluate automation candidates by risk, frequency, stability, observability, and lifecycle cost.
- Identify when exploratory testing, experience evaluation, or bug investigation needs direct human involvement.
- Design sufficient observability so automated tests reach reliable conclusions.
- Select appropriate test levels and execution timing within the development workflow.
- Estimate benefits and costs of automation, including build, operation, and maintenance.
- Prepare data, environments, and cleanup mechanisms so tests are repeatable.
- Recognize flaky tests, misleading automation metrics, and risks of automating the wrong target.
- Build an automation roadmap prioritized by risk and evidence.

## 1. Purpose of Test Automation

Automation helps execute tests with clear, repeatable procedures and collect consistent results. It is particularly useful when behavior must be verified frequently or run across many data sets, configurations, or environments.

A sound automation strategy can:

- Catch regressions early after code changes.
- Re-run identical scenarios with deterministic data and configurations.
- Test many input combinations and boundary values.
- Perform repetitive operations with consistent accuracy.
- Verify APIs, data, protocols, and integrations.
- Measure latency, throughput, or resources under defined conditions.
- Produce traceable reports and evidence.

However, automation does not automatically produce good test cases, valid oracles, or trustworthy data. A fast script checking the wrong condition creates false confidence. A large suite that frequently flakes erodes team trust and causes real alerts to be ignored.

### 1.1. Automation Is a Means

The ultimate goal is reducing product risk and accelerating feedback on quality. Script count, automated test percentage, or execution hours are not standalone goals.

Examples:

- Automating 100 low-risk tests while skipping the critical payment flow may fail to improve needed protection.
- Automating a very long, unstable end-to-end test can slow the pipeline and complicate diagnosis.
- A brief exploratory testing session may uncover a usability issue that an automated regression suite was never designed to catch.

Therefore, decisions must start with the question: **what risk needs reducing, and what kind of evidence reduces that risk?**

## 2. Distinguishing Manual, Automated, and Hybrid

### 2.1. Manual Testing

Testers execute actions, observe outcomes, and apply judgment to evaluate. Tools may assist with screen recording, data generation, queries, or test case management, yet humans still make the primary evaluation.

Suitable when:

- Previously undocumented behaviors need exploration.
- Perception, understandability, or convenience needs evaluation.
- Visual issues, content, or unexpected interactions must be observed.
- Scenarios change continuously and are not yet stable enough to codify.
- Failures or unknown root causes need investigation.
- Run count is low and automation build cost is unjustified.

Limitations:

- Time-consuming for repetitive actions.
- Results can vary across executors.
- Difficult to scale data volume or configurations.
- Easy to miss steps in long workflows.
- Evidence and reproducibility depend on recording discipline.

### 2.2. Automated Testing

A script, framework, or service executes steps and evaluates results against programmed conditions.

Suitable when:

- Scenarios repeat frequently.
- Results have clear oracles.
- Data and environments can be controlled.
- Fast runs after every change are needed.
- Many input variations or configurations are needed.
- Performance, protocol, or data checks are needed at large scale.

Limitations:

- Requires design and maintenance investment.
- Easily creates false confidence if assertions are weak.
- Can flake due to environment, timing, or shared data.
- Poor at evaluating subjective aspects without measurable criteria.
- Requires accountable owners when tests fail and contracts change.

### 2.3. Partial Automation

Humans decide goals, data, or exploration paths; tools assist with executing steps, collecting evidence, or checking specific conditions.

Examples:

- A tester explores a new flow and uses a recorder to draft an initial regression script.
- A tester runs a usability session while tooling captures completion times, form errors, and navigation behavior.
- A tester tests manually on a real device while a script collects logs, network traces, and version info.
- A tool generates data while the tester selects meaningful cases and evaluates anomalous results.

This is often a sensible choice while requirements or UI are still evolving.

### 2.4. Comparison Matrix

| Criterion | Manual | Automated | Hybrid |
| --- | --- | --- | --- |
| Discovering unknowns | Strong | Limited to known scenarios | Strong |
| Exact repetition | Depends on executor | Strong when stable | Strong for scripted parts |
| Large data and configs | Labor-intensive | Scalable | Selective |
| Subjective evaluation | Suitable | Limited without metrics | Suitable |
| Frequent regression | Time-consuming | Suitable | Suitable |
| Initial cost | Usually lower | Requires investment | Moderate |
| Maintenance cost | Grows with run count | Can be high if tests are brittle | Depends on automated scope |
| Scalability | Limited by human time | Depends on infrastructure | Can be balanced |

No approach is universally better. Choose according to the goal and required evidence.

## 3. Assessing Risk Before Choosing Automation

Testing risk is the likelihood that a defect causes harm in the usage context. Factors include probability of occurrence, impact, detectability, exposure, and recoverability.

### 3.1. Risk Factors

**Impact:**

- Financial loss or miscalculation.
- Data loss, corruption, or exposure.
- Users unable to complete core tasks.
- Violation of permissions, policies, or regulations.
- Service downtime or cascading effects.
- Difficulty recovering data or transactions.

**Likelihood:**

- Code changes frequently.
- Complex logic or many branches.
- History of similar defects.
- Many system dependencies.
- Volatile data or state.
- Many concurrent users or requests.

**Detectability:**

- Can errors be observed immediately via responses or state?
- Are logs, metrics, traces, or audits sufficient to identify them?
- Might failures appear hours later or in another system?
- Does the test have an independent oracle to verify correct results?

**Exposure:**

- How many users or transactions are affected?
- Is the feature used frequently?
- Does it run across many platforms, regions, or configurations?

**Recoverability:**

- Can data be rolled back or repaired?
- Can operations be safely retried?
- Is manual reconciliation or customer support needed?

### 3.2. Simple Prioritization Matrix

A 1–5 scale can be used for impact and likelihood:

\[
Risk\ Score = Impact \times Likelihood
\]

| Score | Reference priority | Handling direction |
| --- | --- | --- |
| 1–4 | Low | Basic checks; consider manual or existing automation. |
| 5–9 | Medium | Appropriate regression tests; prioritize automating if frequent. |
| 10–15 | High | Needs systematic evidence, often combining automation and manual review. |
| 16–25 | Very high | Prioritize multi-layer automated tests, recovery checks, and extra monitoring. |

This is a relative ordering, not a mandatory standard formula. Teams should adjust scales to their domain and risk policies. A severe incident with low probability may still warrant specialized testing.

### 3.3. Risk Determines Test Depth, Not Solely Execution Mode

High risk does not mean every test must be automated. For instance, a new workflow handling sensitive records might need:

- Manual review of rules and user experience.
- Automated unit tests for authorization logic.
- Automated API integration tests for authentication and persistence.
- Specialized security tests.
- E2E tests for critical journeys.

Automation delivers repetition; humans evaluate aspects not fully expressible via assertions.

## 4. Observability Determines Whether a Test Can Conclude

An automated test is trustworthy only when it can observe actual outcomes and compare them with an oracle. If critical states or side effects cannot be observed, a script may finish without knowing whether the feature succeeded or failed.

**Observability** in testing is the degree to which system state and behavior can be inferred from signals such as responses, data, events, logs, metrics, traces, or UI.

### 4.1. Observation Sources

| Source | Verifiable aspects | Common limitations |
| --- | --- | --- |
| Return values/API responses | Status, payload, error codes | Do not always prove persistence or side effects |
| Database | Records, relationships, transaction state | Do not automatically prove UI or notifications updated |
| Events/messages | Event type, payload, key, order | Publisher spy does not prove real broker delivery |
| Logs/audits | Actions, actors, timestamps, errors | Logs may be missing, delayed, or incomplete |
| Metrics | Latency, throughput, error rate, resource use | Usually aggregated, insufficient for per-request detail |
| Traces | Path across services and dependencies | Depend on instrumentation and sampling |
| UI/accessibility tree | Content, control states, navigation | Do not prove backend data committed |
| Files or artifacts | Content, format, checksum, location | Do not prove downstream consumers processed them |

### 4.2. Define Observations Based on the Claim

Example claim: "On successful payment, the order is marked PAID and an OrderPaid event is emitted after data commits."

Must observe:

- Payment result response or status.
- Order record in the database.
- Emitted event and payload.
- Ordering of commit and event emission per contract.
- No event emitted when transaction rolls back.

Checking only a 200 response does not prove this claim.

### 4.3. Oracles Must Be Independent

A test oracle is the basis for determining expected results. Oracles can derive from acceptance criteria, approved formulas, schemas, invariants, or reference models.

Do not compute expected using the very function under test and compare against actual. If the implementation is flawed, expected will be flawed too.

### 4.4. Poor Observability Is an Issue to Fix

If tests cannot verify whether an operation committed, the team may need to:

- Add correlation IDs.
- Expose queryable status.
- Record audit events.
- Provide controlled test hooks or fixtures.
- Improve structured logging.
- Expose metrics or traces at key boundaries.
- Design clearer API or event contracts.

Do not add test-only endpoints to production without security and operational evaluation. Testability must be designed deliberately.

## 5. When Should Automation Be Prioritized?

A test candidate usually fits automation when many of these factors hold:

- Runs frequently on every pull request, build, or release.
- Scenario and expected results are relatively stable.
- Input data can be generated and cleaned up automatically.
- Clear and observable oracle exists.
- Repetitive execution is slow or error-prone manually.
- Needs to run across multiple datasets, configs, or browsers.
- Failures are diagnosable from assertions, logs, and traces.
- Build and maintenance costs are lower than lifecycle benefits.

### 5.1. Strong Candidates

Examples:

- Unit tests for tax and discount rules.
- API tests for validation, permissions, and response schemas.
- Regression tests for fixed defects.
- Database migration and constraint checks.
- Contract tests for APIs or events across teams.
- Post-deployment smoke tests.
- Performance tests for critical endpoints.
- Boundary value and data combination checks.

### 5.2. Candidates Needing Consideration

- Frequently changing UI flows.
- Scenarios relying on unstable external data.
- Unclear oracles or ones needing subjective judgment.
- Tests with many manual setup steps hard to reproduce.
- One-off tests with high automation cost.
- Outcomes easily skewed by shared environments.

These tests can start as documented manual tests, then automate the most stable parts.

### 5.3. Candidates Not Ready for Immediate Automation

- Unclear requirements where the team has not agreed on right outcomes.
- Unknown target behavior to test.
- No legal, safe data or environment to run in.
- Necessary outcomes cannot be observed.
- Test covers a workflow about to be retired or redesigned.

Before writing scripts, clarify requirements, oracles, and observability. Automating a poorly understood flow only makes ambiguity run faster.

## 6. When Is Manual Testing Still Essential?

### 6.1. Exploratory Testing

Testers simultaneously learn the system, design, and execute experiments based on new observations. This helps when:

- New features lack sufficient scenarios.
- Many unexpected combinations of actions exist.
- Usability or workflow bugs need discovery.
- Hard-to-reproduce failures need investigation.

Exploration outcomes should be recorded: goal, data, actions, observations, hypotheses, and findings. Critical paths can later become automated regression tests.

### 6.2. Usability and Experience

Users may complete a task yet still feel confused, lose trust, or be unsure what to do next. These issues typically require human observation:

- Are labels and messages understandable?
- Do users notice processing states?
- Does the flow cause confusion or require extra steps?
- Do errors guide users on how to recover?
- Does content fit context and language?

Metrics like completion time, drop-off rate, or click counts can be collected automatically, yet interpreting causes generally needs human judgment.

### 6.3. Visual Assessment and Real Devices

Some checks require humans looking at real devices, browsers, or display conditions, especially when assessing:

- Layout and readability.
- Truncated or overlapping content.
- Touch interactions.
- Keyboard behavior and accessibility support.
- Audio, camera, or specialized hardware.

Automation can check layout, accessibility trees, or screenshot diffs, yet human review remains needed when criteria involve perception or design updates.

### 6.4. Failure Investigation and Focused Ad-Hoc Testing

When an automated test fails, humans may need to inspect traces, logs, data, and environments to determine:

- Real defect.
- Flaky test.
- Wrong data.
- Unavailable environment.
- Unupdated contract change.

Do not auto-retry until green and ignore the initial failure. Preserve evidence and identify root causes.

## 7. Choosing Automation Level by Test Level

Test levels differ in cost, speed, and scope. A balanced strategy typically automates heavily at small, fast, stable layers; selectively at integration and end-to-end layers; while keeping manual activities for exploration and evaluation.

### 7.1. Unit Tests

Unit tests are usually strong automation candidates:

- Fast and run frequently.
- Controllable input data.
- Oracles can be explicit.
- Failures are easy to isolate.

Examples: fee calculation, domain policy permission checks, state transitions, boundary handling.

### 7.2. Component and Service Tests

Test a component through its interface using real dependencies or test doubles. Automation fits when boundaries and contracts are stable.

Document clearly which dependencies were replaced. A test using a fake repository does not prove the real database works properly.

### 7.3. API and Contract Tests

Usually fit automation because:

- Requests/responses are structured.
- Schemas, statuses, and errors can be checked.
- Easy to generate many datasets.
- Runnable in CI.

Security, permission, idempotency, and compatibility checks can also be automated per contract.

### 7.4. Integration Tests

Automate critical boundaries:

- Service with database.
- Service with message broker.
- Adapter with provider sandbox.
- Serialization, transactions, and retries.

Tests need reproducible environments and reliable cleanup. Avoid running too many heavy integration tests at every step if they slow pipelines without proportional evidence gain.

### 7.5. End-to-End Tests

E2E can automate key journeys, such as login, order creation, sandbox payment, and viewing confirmation. However:

- Keep counts selective.
- Avoid repeating every logic branch already verified in unit/API tests.
- Keep data and environments isolated.
- Prefer role/label selectors over internal DOM structure.
- Capture traces and screenshots on failure.

Exploratory UI scenarios, user experience, and content evaluation still require humans.

### 7.6. Performance, Security, and Accessibility

These domains can combine both:

- Automation to generate load, detect bug patterns, and check policies and rules.
- Manual review to evaluate results, configs, threat models, or accessibility experience.
- Specialized checks with appropriate tools for high-risk claims.

An automated tool cannot prove complete security or accessibility. Define the scope of each check.

## 8. Observability and Testability Must Be Designed

Automation easily fails when the system lacks signals needed to distinguish success, failure, and indeterminate states.

### 8.1. Design Explicit States

If an async process has states NEW, PROCESSING, COMPLETED, and FAILED, provide a way to query status by ID. Tests can wait for target states with bounded timeouts rather than fixed sleeps.

### 8.2. Correlation IDs and Traces

Correlation IDs link requests, logs, events, and processing across services. When tests fail, the team can locate the exact flow instead of sifting through shared logs.

### 8.3. Events and Audits

Events or audit records provide evidence of side effects. Clarify:

- Is the event emitted logically once?
- Does the payload carry necessary details?
- Is the event emitted before or after commit?
- Can processing status be queried?
- Do retries create duplicates?

### 8.4. Clocks and Time

Tests involving deadlines, expirations, or retries need time control. Use clock abstractions or fixed test timestamps to avoid depending on wall-clock time and environment timezones.

### 8.5. Safe Test Hooks

Some systems provide test fixtures, seed APIs, or state-reset mechanisms. Ensure:

- Used only in appropriate environments.
- No test-data write access exposed in production.
- No exposure of sensitive data.
- Data cleanup mechanisms exist.
- Traceability exists for who created data and when.

## 9. Data and Environments Determine Automation Stability

Automated tests repeat reliably only when data and environments are well controlled.

### 9.1. Test Data

Do:

- Create fixtures with clear purposes.
- Use dedicated IDs per test or test run where appropriate.
- Prepare valid, invalid, and boundary data.
- Check preconditions before execution.
- Save seeds for random data.
- Clean up respecting dependency relationships.
- Never use real production data without approval and safeguards.

### 9.2. Environment

Record:

- Build or commit under test.
- Database, browser, runtime, and dependency versions.
- Feature flag configurations.
- Endpoints and sandbox services.
- Timezone, locale, and clock.
- Resources and load levels.
- Credentials or secrets via secure management.

Never place tokens, passwords, or sensitive personal data in logs or public fixtures.

### 9.3. Test Isolation

Parallel tests can collide if sharing accounts, orders, queues, or resources. Isolate via:

- Separate namespaces or schemas.
- Separate tenants or accounts.
- Separate queues/topics.
- Data tagged with test run IDs.
- Time-bounded locks if resources cannot be shared.

### 9.4. Cleanup and Recovery

Cleanup must be safe and repeatable. If a test fails mid-run, the environment must not be left in a state that breaks subsequent tests. For irreversible operations, use sandboxes, simulations, or test-designed fixtures.

## 10. Costs and Benefits of Automation

Automation carries upfront and maintenance costs. A test is truly worthwhile only when lifecycle costs stay below the benefits delivered over its active lifespan.

### 10.1. Costs to Account For

- Requirement analysis and test design.
- Writing scripts and frameworks.
- Preparing environments and data.
- CI/CD integration.
- Running tests and storing artifacts.
- Failure investigation.
- Fixing tests when contracts or UI change.
- Upgrading frameworks, browsers, or dependencies.
- Managing flaky tests and shared data.

### 10.2. Benefits to Account For

- Manual execution time saved.
- Regressions detected earlier.
- More configurations checked.
- Fewer manual repetition errors.
- Consistent evidence across builds.
- Lower cost of late-stage failures.

### 10.3. Estimating Break-Even

A simple model:

\[
Net\ Benefit = Manual\ Cost\ Avoided - Automation\ Lifecycle\ Cost
\]

If a manual test takes 20 minutes and runs 30 times a month, execution effort is 600 minutes/month. If automation takes 8 hours to build and 1 hour/month to maintain, time savings may offset costs after several cycles. Yet calculations must also include flaky investigation time, infrastructure, and early defect-detection value.

Break-even is not just minutes. For high-risk tests, value may lie in catching pre-release regressions or preventing high-impact incidents.

### 10.4. Do Not Automate Merely Because a Test Is Easy to Write

A low-risk, rarely run test with a volatile UI may not merit immediate automation. A stable API test running hundreds of times in CI can be a far better investment.

## 11. Building a CI/CD Execution Strategy

Not every automated test needs to run at every point. Select suites by goal and required feedback speed.

### 11.1. Pre-Merge

Typically prioritize:

- Unit tests.
- Static checks and lint.
- Fast API/component tests.
- Key contract tests.
- Basic smoke tests or security checks.

The goal is rapid feedback so developers know whether changes break core behavior.

### 11.2. Post-Merge or Integration Build

Can run:

- Database and broker integration tests.
- Broader contract verification.
- Critical regression tests.
- Migration checks.
- Config and adapter tests.

### 11.3. Scheduled or Pre-Release

Can run:

- Critical E2E journeys.
- Performance/load tests.
- Multi-browser/device compatibility.
- Specialized security tests.
- Long-running, soak, or resilience tests.

Some tests can run periodically and re-run on risk triggers. Avoid stuffing everything into pull requests if doing so slows feedback excessively.

### 11.4. Post-Deployment Smoke Tests

Smoke tests verify essential functions work after deployment. They should be short, stable, use safe data, and cause no hard-to-reverse side effects.

Examples: health check, logging into a test account, reading a sample resource, calling a core API, and verifying critical dependencies are ready.

### 11.5. Risk-Based Gating

Thresholds can be set:

- Core tests must Pass before merge.
- Integration tests must Pass before release.
- Failures in non-blocking suites must be triaged and clearly logged.
- Skipped or inconclusive tests must never count as Pass.
- Remaining risks require authorized sign-off per process.

## 12. Flaky Tests and Automation Reliability

A **flaky test** inconsistently Passes or Fails when relevant code and conditions have not changed significantly.

### 12.1. Common Causes

- Fixed sleeps or waiting on wrong conditions.
- Shared data between tests.
- Parallel test runs causing races.
- Unstable dependencies or networks.
- Differing clocks, timezones, or locales.
- UI selectors relying on DOM structure.
- Random data without saved seeds.
- Incomplete cleanup.
- Run-order dependencies.
- Unclear oracles or overly broad assertions.

### 12.2. Investigating Flaky Tests

1. Preserve logs, traces, screenshots, and seeds from the failing run.
2. Compare environments and builds between Pass/Fail runs.
3. Inspect initial data and shared state.
4. Identify timeouts, races, or external dependencies.
5. Re-run under control to reproduce—do not retry infinitely.
6. Fix root causes or isolate the test.
7. Monitor flaky rates after fixing.

### 12.3. Do Not Hide Flaky Tests With Unconditional Retries

Retries can distinguish transient glitches yet can also mask defects. If using retries:

- Cap attempt counts.
- Record the initial failure.
- Classify root causes.
- Never flip critical failures to Pass without investigation.
- Track retry rates and trends.

Unstable tests must be fixed, isolated, or explicitly marked. A suite full of flaky tests erodes trust in every alert.

## 13. Evaluating Automation Quality

Do not measure only automated test count or automation ratio. Measure evidence generation and risk reduction.

### 13.1. Useful Metrics

- Rate of tests stable across runs.
- Feedback time from commit to outcome.
- Share of failures confirmed as real defects.
- Mean time to investigate failures.
- Coverage of critical risks and requirements.
- Defects caught before release.
- Maintenance cost per suite.
- Share of skipped, quarantined, or retried tests.
- Reproducibility of test data and environments.

### 13.2. Misleading Metrics

- Number of scripts written.
- Percentage of lines of code covered by tests.
- Number of test runs without outcome classification.
- Pass rate when many tests are skipped.
- Count of E2E tests regardless of duration and stability.

Code coverage locates unexecuted lines yet does not prove assertions are strong enough. Test Pass rates mean something only when suites have valid oracles and observations.

### 13.3. Risk-Based Tracking

A helpful dashboard can group tests by:

- Business function.
- Impact severity if broken.
- Test level.
- Manual/automated/hybrid.
- Status and stability.
- Evidence gaps.
- Owner and last review date.

This reveals which high-risk areas lack evidence and which suites consume excessive maintenance effort.

## 14. Process for Deciding Automation Level

Apply this workflow to each candidate test group.

### Step 1: Define Goals and Risks

Clearly state defects to catch, impact, and likely frequency.

### Step 2: Define Claims and Oracles

What is the right outcome? What source anchors it? Can explicit assertions be written?

### Step 3: Assess Observability

Can outcomes be read from responses, databases, events, UI, or metrics? If not, improve testability first.

### Step 4: Assess Repeatability

Is the scenario stable? Can data and environments be prepared, isolated, and cleaned up?

### Step 5: Compare Lifecycle Costs

Weigh build, run, investigation, and maintenance effort against run counts and risk-reduction benefits.

### Step 6: Choose Mode

- Manual: requires exploration, subjective evaluation, or rare scenarios.
- Automated: repeats frequently, clear oracle, observable outcomes.
- Hybrid: humans explore and evaluate; tools support actions, collection, or regression.

### Step 7: Choose Test Level and Schedule

Place tests at unit, component, contract, integration, or E2E matching the claim. Choose run timing to balance feedback speed and cost.

### Step 8: Monitor and Adjust

Measure stability, defect-detection value, maintenance cost, and risk gaps. Shift a test from manual to automated once behavior stabilizes, or back to manual if scripts no longer suit the oracle.

## 15. Practical Example: Choosing Automation for a Checkout Flow

Suppose checkout involves validating the cart, applying promotions, paying, creating an order, and sending confirmation.

### 15.1. Risk Breakdown

| Area | Risk | Observability | Testing direction |
| --- | --- | --- | --- |
| Total price calculation | High | Clear formula and response | Unit/API automation |
| Promotion codes | Medium–high | Clear conditions and error codes | Decision-table automation; manual copy review |
| Payment | Very high | Needs transactions, provider response, webhooks | Unit + contract + sandbox integration |
| Order creation | High | Database and status queryable | API/database integration |
| Confirmation email | Medium | Events and delivery status observable | Template automation + sandbox; manual content review |
| Checkout experience | Medium–high | Partly quantitative, partly experiential | E2E smoke + exploratory/usability |

### 15.2. Strategy

- Automate formulas and boundary conditions at unit/API layers.
- Use decision tables for promotion rules.
- Verify contracts and sandboxes for the payment gateway.
- Verify persistence and transactions via integration tests.
- Automate one happy-path E2E journey and a few critical failure branches.
- Use manual exploratory testing for how users handle carts, notifications, and error recovery.
- Manually review email content while automating template and payload checks.

### 15.3. Evidence and Limitations

If the payment sandbox does not fully simulate production reconciliation, reports must note that limitation. A passing E2E run does not prove every payment method, card type, or callback works. Remaining claims need corresponding contract, integration, or operational checks.

## 16. Practical Example: Frequently Changing Admin Form

An admin form has many dependent fields and its UI is redesigned weekly.

### 16.1. Exploration Phase

Prioritize manual testing:

- Explore how users understand fields and rules.
- Check interaction flows and messages.
- Find unexpected data combinations.
- Document confirmed behavior.

### 16.2. Stabilization Phase

Once the data contract is clear:

- Automate API validation.
- Automate cross-field rules.
- Create valid and invalid fixtures.
- Write a few UI smoke tests using role/label selectors.

### 16.3. After UI Refactoring

Keep API regression stable; manually review layout and experience; update UI tests only if interaction contracts actually changed. Avoid tying selectors to new DOM structure if users still interact through the same roles and visible labels.

## 17. Governance and Accountability for Maintaining Automation

Automation needs owners and a lifecycle just like any product component.

### 17.1. Ownership

Each suite or test group should have an accountable person/team to:

- Update when requirements or contracts change.
- Investigate failures.
- Manage fixtures and environments.
- Review flaky tests.
- Retire obsolete tests.
- Track risk gaps.

### 17.2. Versioning

Version-control:

- Test code.
- Test data and fixtures.
- Schemas or contracts.
- Browser/runtime/container images.
- Pipeline configurations.
- Environment and dependency documentation.

When tests fail, know the exact versions used.

### 17.3. Managing Quarantined Tests

If a flaky test is quarantined:

- Record reason and owner.
- Identify impact on releases.
- Set a review deadline.
- Retain failure evidence.
- Never count quarantined tests as Passing.

Quarantine is a managed temporary measure, not an indefinite storage bin for broken tests.

## 18. Common Mistakes

- **Automating by count:** increasing scripts without reducing critical risks.
- **Automating too early:** requirements and oracles are still unclear.
- **Ignoring observability:** scripts run without knowing business outcomes.
- **Relying only on E2E:** slow suites and hard-to-localize failures.
- **Lacking manual exploration:** missing issues not captured in predefined scripts.
- **Ignoring maintenance costs:** omitting time spent updating selectors, fixtures, and environments.
- **Using retries to hide flakiness:** weakening real failure signals.
- **Using code coverage as a target:** lines execute while assertions remain weak.
- **Not isolating data:** tests depend on ordering or state from other tests.
- **Not managing secrets:** credentials exposed in logs or fixtures.
- **Not distinguishing skip from pass:** reports create an illusion of higher coverage than reality.
- **Omitting sandbox limits:** test results extrapolated as production proof.

## 19. Automation Level Selection Checklist

### Risk and Goals

- [ ] Target failures and impacts are described.
- [ ] Features are prioritized by likelihood, impact, and recoverability.
- [ ] Claims link to requirements or risks.

### Oracles and Observability

- [ ] Expected results have an independent basis.
- [ ] Appropriate observation sources exist: responses, state, database, events, logs, or UI.
- [ ] Pass, Fail, Error, and Inconclusive can be distinguished.
- [ ] Critical side effects and invariants are verifiable.

### Automatability

- [ ] Scenarios are stable and repeatable enough.
- [ ] Data and environments can be prepared, isolated, and cleaned up.
- [ ] Automation can run at the appropriate test level.
- [ ] Build, operating, and maintenance costs have been estimated.
- [ ] Suite owners and failure-handling processes exist.

### Combination and Upkeep

- [ ] Exploratory or subjective aspects retain appropriate manual activities.
- [ ] Automated tests are tiered by execution timing.
- [ ] Flaky tests are investigated rather than hidden by infinite retries.
- [ ] Skips, quarantines, and environment limits are reported.
- [ ] Coverage is evaluated by risk rather than script count.

## Conclusion

Choosing the level of automation is a decision driven by risk, oracles, observability, repeatability, and lifecycle cost. Automation fits frequent checks with clear outcomes and controllable data/environments; manual testing remains essential for exploration, user experience, subjective evaluation, and investigation. Many scenarios work best combined: humans identify and evaluate unknowns while tools run regression and gather repeated evidence. Select test levels and run schedules by goal, improve observability when conclusions cannot yet be drawn, manage flaky tests, and measure value by reduced risk. A strong strategy does not maximize script count; it produces trustworthy evidence at a sustainable cost.
