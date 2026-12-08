# Managing Unstable (Flaky) Tests and Retry Policies

**Chapter:** Automation  
**Module Scope:** `VALIDATION_TESTING_STRATEGY`

A reliable automated test must deliver consistent results when re-run with the same version, data, configuration, and equivalent environment conditions. Yet some tests pass sometimes and fail other times even though the team has made no intentional changes to product code or inputs. This phenomenon is commonly called a *flaky test*—an unstable test.

Flaky tests erode trust in pipelines. Developers may ignore alerts, re-run builds repeatedly until seeing green, or delay fixing real defects because they cannot tell which results to trust. If an automatic retry policy masks the first failure, the system may report success while unresolved race conditions, shared data issues, or dependency bugs remain present.

This lesson explains how to detect, classify, investigate, and reduce flaky tests; how to design bounded retry policies; and how to report outcomes so retries aid diagnosis without distorting quality decisions.

After this lesson, learners can:

- Distinguish flaky tests from reproducible product bugs, test bugs, and infrastructure failures.
- Identify instability root causes across test code, applications, data, environments, and dependencies.
- Gather evidence to reproduce and pinpoint root causes.
- Design bounded, conditional, and traceable retry policies.
- Decide when a test should be fixed, temporarily quarantined, or retired.
- Track flaky rates, investigation costs, and pipeline impacts.

## 1. What Is a Flaky Test?

A flaky test is a check capable of producing different results across runs under conditions deemed equivalent, where that difference is not explained by valid changes to the product or input data. One failure followed by one pass is insufficient to prove flakiness conclusively; rather, it is a signal requiring investigation.

For example, running the same login test on the same app version and data:

- First run: test fails unable to find the confirm button.
- Second run: test passes with no code or config changes.
- Third run: test fails again due to a timeout waiting on login state.

If outcomes shift due to uncontrolled conditions like system load, run order, or wait timings, the test may be relying on an uncontrolled factor.

### 1.1. Not Every Failing Test Is Flaky

A test failing consistently under identical inputs and conditions may be exposing a genuine product defect. Never label a test flaky merely because a bug is annoying or occurs infrequently.

Initial distinction:

| Outcome Type | Symptoms | Initial Handling |
|---|---|---|
| Reproducible product bug | Same conditions produce the same discrepancy | Open or link product defect; keep test in appropriate quality gate |
| Flaky test | Equivalent conditions yield inconsistent results; no explaining product change identified | Collect evidence, analyze root cause, and monitor across runs |
| Test bug | Wrong assertion, bad setup data, broken locator, or flawed test logic | Fix the test and re-verify |
| Infrastructure failure | Runner, network, environment service, or test resource outage | Record infrastructure state, restore conditions, and re-run per policy |
| Blocked | Missing environment, permissions, data, or dependencies to execute | Record reason; never mark as pass |

A product bug can also surface intermittently. For instance, an application race condition might occur only when two requests arrive nearly simultaneously. If a test catches that bug, varying results across timing schedules do not make it a false failure. Verify whether the test is exposing faulty product behavior or whether the test itself is unstable.

### 1.2. Flakiness Must Be Observed Across Multiple Runs

To classify flakiness, teams must inspect runs under equivalent conditions, retain initial outcomes, and look for explanatory factors. A test may run stably locally yet flicker under parallel execution in CI. Always record environment and configuration alongside reports.

No fixed run count suits every test. High-risk tests may warrant controlled repetition across multiple load conditions. Lower-risk tests may need only a few supplemental runs with thorough logs to guide investigation. Re-running supplies evidence; it does not diagnose root causes on its own.

## 2. Why Flaky Tests Cause Harm

### 2.1. Eroding Trust in Automated Results

When pipelines frequently turn red from unstable tests, developers struggle to separate real bugs from noise. Over time, teams ignore alerts or assume re-runs will turn green. Real defects risk getting buried under untrusted failures.

### 2.2. Increasing Investigation Cost and Release Delays

Every failure requires someone to inspect logs, re-run jobs, check environments, and decide whether to file a bug. When many flaky tests accumulate, teams spend cycles triaging noise instead of addressing product bugs or high-value testing.

### 2.3. Masking Timing or Concurrency Bugs

A passing retry can wipe away signs of race conditions, timeouts, data loss, or load issues. Storing only the final result destroys crucial evidence from the initial failure.

### 2.4. Distorting Quality Metrics

If systems treat passing once across multiple attempts as pure success, reported pass rates look higher than actual reliability. Reports must retain first-attempt outcomes, retry counts, root causes, and policy-defined final statuses.

### 2.5. Increasing Operational Costs

Flaky tests consume runners, CI minutes, environment capacity, log storage, and investigator time. A short test that retries frequently can cost more than a slightly longer stable test.

## 3. Common Root Causes

Flakiness can stem from test code, the product, data, environments, or external dependencies. Pinpoint the exact cause before choosing a fix.

### 3.1. Improper Synchronization and Wait Timing

A common cause is assuming an operation finishes within a fixed time window. For example, clicking a button then sleeping two seconds before checking results. If the system responds in 2.1 seconds, the test fails despite valid behavior.

Symptoms:

- Tests use fixed `sleep` calls instead of condition waits.
- Response latency fluctuates with load.
- Tests read state before asynchronous tasks finish.
- Tests rely on unguaranteed event ordering.

Improve by waiting on observable conditions with an explicit upper bound—such as order status transitioning to `CONFIRMED`, an element becoming visible and interactable, or a message being persisted. On expiration, capture state and logs for diagnosis.

### 3.2. Shared or Uncleaned Test Data

Multiple tests share accounts, discount codes, products, or records. One test mutates data, breaking another. Sequential runs may pass while parallel runs flicker.

Example:

- Test A redeems a single-use promo code.
- Test B uses the same code expecting it to remain valid.
- When running in parallel, Test B fails depending on write ordering.

Create isolated data per run using unique IDs, with controlled preparation and cleanup. If data must be shared, synchronize access or design tests not to contend outside the tested target.

### 3.3. Execution Order Dependencies

A test may pass only because an earlier test populated data or settings. When order shifts, or when run standalone or in parallel, outcomes change.

Each test must establish its own preconditions and verify initial state. Never rely on leftover state from prior tests. If a test group genuinely shares a fixture, explicitly manage its lifecycle and ownership.

### 3.4. Parallel Execution Resource Contention

Tests may contend over identical ports, files, accounts, devices, queues, or records. CPU/memory starvation on runners also alters response times.

Check:

- Does each worker have isolated data and resources?
- Do filenames, ports, or identifiers collide?
- Is there mutable global state or shared cache?
- Does parallelism exceed environment capacity?
- Do tests assume specific execution ordering or timings?

If a test is not parallel-safe, temporarily cap concurrency while finding the cause. Treat this as mitigation; document it because it lengthens pipelines without fixing the underlying issue.

### 3.5. Network or External Service Dependencies

Networks, DNS, partner APIs, payment sandboxes, email, artifact stores, or message brokers can lag or drop out. Tests hitting external services directly can fail even with unchanged product code.

Depending on objective:

- Use stubs or fakes for logic tests requiring stable responses.
- Use contract tests to verify structure and communication rules.
- Use sandboxes or integration environments to verify real boundaries at suitable frequencies.
- Log dependency failures separately; avoid blaming all timeouts on the product or tests.

Never mock every dependency and claim real integration is verified. Balance stability against real-boundary evidence.

### 3.6. Unstable Locators or UI

UI tests may rely on brittle selectors, deep DOM paths, pixel coordinates, or localized text. A small UI tweak breaks tests even while user workflows still function.

Prefer locators based on roles, labels, accessible names, or stable test attributes. Avoid pixel positions or brittle structural XPaths when better options exist. When UI behavior genuinely changes, update tests to match new requirements.

### 3.7. Clocks, Time Zones, and Randomness

Tests may depend on current date, expiry times, time zones, random numbers, or auto-generated inputs. Outcomes can shift across midnight, holidays, or different seeds.

To control:

- Inject clocks or evaluation timestamps into logic under test.
- Use fixed seeds for reproducible tests and record seeds in reports.
- Explicitly test multiple seeds or timestamps when variability is the target.
- Record time zones, timestamps, and data formats.
- Avoid real wall-clock reliance when unnecessary.

### 3.8. Background Jobs and Asynchronous State

Emails, webhooks, queues, and background workers often finish after the initiating request returns. Checking immediately makes results sensitive to environment speed.

Wait on contractually defined completion states with reasonable bounds and record intermediate states. Never stretch timeouts endlessly to hide hung jobs.

### 3.9. Bugs in Test Code Itself

Test code can harbor bugs like flawed assertions, unsafe shared variables, cleanup skipped on exceptions, nested retries, or swallowing all exceptions. Code reviews for tests must scrutinize quality and determinism just like production code.

## 4. Classifying Results Before Retrying

A sound retry policy begins with classifying outcomes. Blindly retrying every failure hides product bugs and wastes resources.

Operational statuses can be used:

| Status | Meaning | Action |
|---|---|---|
| PASS | Condition checked and outcome passed | Save evidence and finish |
| PRODUCT_FAILURE | Observed behavior violates requirements | File or link product defect; never auto-flip to pass merely because a retry passed |
| TEST_FAILURE | Test or test data is wrong, failing to check the right target | Fix test; re-evaluate affected results |
| INFRA_FAILURE | Runner, network, environment, or test service unavailable | Log infrastructure incident; re-run once restored per policy |
| BLOCKED | Missing prerequisites to execute test | Log reason and impact; never mark as pass |
| INCONCLUSIVE | Insufficient evidence to conclude | Gather more data or run a controlled diagnostic check |

"Flaky" generally classifies stability across multiple runs rather than a single run's result. A fail-then-pass case can be flagged `suspected_flaky` for investigation while keeping both outcomes.

### 4.1. Separating Intermittent Product Bugs from Flaky Tests

Suppose a payment test fails 1 in 20 times when two callbacks arrive concurrently. If the system creates a duplicate transaction on failure, the test may be catching a genuine race condition. Never label it flaky just because it is hard to reproduce.

Conversely, if the test fails only because it did not wait for a UI refresh while business state remained valid, the issue likely lies in test synchronization. Verify using logs, traces, and postcondition state.

### 4.2. Recording First-Attempt and Retry Outcomes

Each run should store:

- First-attempt outcome and subsequent retry outcomes.
- Reason triggering retry and the human or system deciding.
- Versions of the application, test, framework, and environment.
- Seeds, data, accounts, and run IDs.
- Relevant logs, traces, screenshots, videos, or artifacts.
- Error codes, timestamps, and runner resource metrics.
- Final outcome under published policy.

Never overwrite the first failed result with a retry result. That history provides the evidence for stability analysis.

## 5. Investigating Flaky Tests Systematically

When inconsistent results surface, reproduce and gather evidence before tweaking timeouts or adding retries.

### 5.1. Confirming Whether Conditions Were Equivalent

Compare runs:

- Same app version and test code?
- Same data, accounts, and initial state?
- Same seeds, time zones, and configs?
- Run in parallel or on different runners?
- Did dependent services hold identical states?
- Did system resources or load shift?

If inputs or conditions differed, diverging outcomes may be expected behavior. Standardize or document conditions before concluding flakiness.

### 5.2. Gathering Diagnostic Evidence

For each run, save fitting artifacts:

- Timestamped application and test logs.
- Cross-service traces or correlation IDs.
- Screenshots or videos on UI failures.
- Before/after data snapshots around key actions.
- Sanitized requests/responses scrubbed of secrets and sensitive data.
- Seeds, configs, versions, and worker names.
- CPU, memory, runner load, network latency, and service statuses.
- Start/end timestamps and last completed step.

Never store passwords, tokens, keys, or unnecessary personal data in logs. Evidence must obey organizational data protection and access policies.

### 5.3. Controlled Re-Runs

Instead of spamming rerun, vary one factor at a time:

1. Run the test standalone on the same runner and data to rule out cross-test effects.
2. Re-run on a clean runner to check leftover state.
3. Run at low concurrency then ramp up to uncover contention.
4. Use a fixed seed to reproduce random data.
5. Apply controlled load if resource contention is suspected.
6. Compare backend business state against UI state or messages.

Each run must serve a diagnostic purpose with recorded conditions. Unstructured repetition wastes resources without revealing root causes.

### 5.4. Timeline and Event-Sequence Analysis

For async bugs, construct an event timeline: request sent, server received, data committed, message emitted, response arrived, and assertions executed. This exposes premature checks, reordered events, or unachieved consistency.

### 5.5. Verifying Root Causes via Targeted Experiments

Once a hypothesis forms, test to confirm or refute it. For example, if shared data is suspected, assign isolated data per worker. If stability returns, check logs to confirm conflicts ceased. If a product race condition is suspected, increase contention purposefully and assert business invariants.

## 6. Reducing Flaky Tests at the Source

Retries treat only symptoms. Fix root causes for lasting reliability.

### 6.1. Condition Waits Instead of Fixed Sleeps

Poor example:

```javascript
await page.getByRole("button", { name: "Submit" }).click();
await page.waitForTimeout(2000);
await expect(page.getByText("Order confirmed")).toBeVisible();
```

The snippet sleeps a fixed interval even though the system might finish sooner or later. Use the framework's condition waits:

```javascript
await page.getByRole("button", { name: "Submit" }).click();
await expect(page.getByRole("status")).toHaveText("Order confirmed", {
  timeout: 10000
});
```

This merely illustrates waiting on an observable state. Real locators and copy must match the application. Upper bounds should reflect requirements and environment traits; never raise timeouts infinitely to hide hangs.

### 6.2. Creating Independent, Cleanable Data

- Assign unique identifiers to data created per run.
- Prepare data in explicit setup steps.
- Run cleanup inside guaranteed teardown hooks even when assertions fail.
- Avoid test order dependencies.
- Isolate accounts and resources under parallel execution.
- Use synthetic or policy-compliant processed data.

### 6.3. Controlling Time and Randomness

Inject `Clock`, timestamps, or seeds into components under test. Log seeds on failure to reproduce. When testing across many seeds is the goal, execute a controlled seed set and record per-seed results rather than untraceable randomness.

### 6.4. Clarifying Asynchronous Contracts

Define which state signals task completion, when messages are acknowledged, and what timeouts signify. Use bounded polling or explicit synchronization events. Avoid assuming background work finishes instantaneously upon API return.

### 6.5. Isolating External Dependencies

Use stubs/fakes in unit tests when controlled responses are needed; contract tests to verify schemas; sandboxes for selected integration flows. When tests rely on real networks, distinguish service timeouts from logic bugs and preserve diagnostic evidence.

### 6.6. Keeping Runners and Environments Predictable

Standardize images, runtimes, browsers, drivers, locales, time zones, and resources. Monitor load and cap concurrency. When runners saturate, lengthening timeouts merely slows pipelines without curing the cause.

### 6.7. Reviewing and Refactoring Test Code

Review tests for shared state, overly broad exception catches, nested retries, missing cleanup, weak assertions, and coupling to volatile details. Separate setup, action, and assertions cleanly so failures diagnose fast.

## 7. Designing Retry Policies

A retry/rerun policy specifies when re-runs are permitted, at what scope, maximum attempts, how results are logged, and effects on quality gates.

### 7.1. Distinguishing Retry and Rerun

Tools may use these terms differently, yet workflows can separate them:

- **Retry:** automatically re-attempting an operation or test after a failure, typically within the same job or run session.
- **Rerun:** re-launching a test, test group, or entire job as a fresh execution, potentially on a clean runner or environment.

Request-level retries can verify operational resilience. Re-running a test helps establish whether a failure reproduces. Specify scope clearly so readers understand what was repeated.

### 7.2. Retrying Only for Specific Reasons

Cases where re-runs may apply:

- Confirmed transient infrastructure signals, such as runner disconnect or test service outage.
- Need for a diagnostic run to check failure reproducibility.
- The test scenario explicitly verifies product retry behavior, making retries part of the objective.
- Valid post-failure condition changes, such as restoring an environment and logging the fresh execution separately.

Never automatically retry every assertion failure or test failure without triage. A real product bug does not vanish merely because a subsequent run passes by chance.

### 7.3. Bounding Attempt Counts

Keep maximum retries low and explicit. For instance, allow one diagnostic rerun for suspected-flaky tests while preserving the first outcome and flagging investigation. Exact counts must align with pipeline duration, risk level, and test goals.

Never loop until passing. That drives up costs, masks rare defects, and distorts final outcomes away from actual failure probabilities.

### 7.4. Using Backoff When Dependencies Are Temporarily Unavailable

For infrastructure errors or service limits, use exponential backoff and jitter so multiple workers do not retry simultaneously. Set overall deadlines and max attempts. Backoff suits recoverable transient errors; it never excuses wrong assertions or business bugs.

### 7.5. Preserving First-Attempt Outcomes in Quality Gates

Policy must state clearly: if attempt one fails and attempt two passes, what does the pipeline report? A safe practice:

- Store first attempt as failed.
- Store retry attempt as passed.
- Classify as `FLAKY_SUSPECTED` or `INFRA_RETRY_RECOVERED` based on evidence.
- Emit alerts and create investigation tasks scaled to risk.
- Never rewrite history into a clean single pass.

For critical security, data, payment, or safety checks, first-attempt failures typically require review before allowing release. For verified infrastructure outages, workflows may permit proceeding once environments recover and authorized humans or rules confirm. Decisions must follow published policy, not ad-hoc tweaks to turn pipelines green.

### 7.6. Never Retrying Unsafe Side-Effecting Failures

If tests submit payments, create orders, send emails, or mutate external data, retries can trigger duplicate side effects. Retry only idempotent actions or ones backed by safe cleanup/reconciliation. For non-idempotent operations, inspect state before re-attempting.

## 8. Example Retry Policy

A pipeline policy can be outlined as follows:

| First-Attempt Result | Action | Reported Status |
|---|---|---|
| PASS | Complete; save evidence | PASS |
| Assertion failed with business discrepancy | No auto-retry to flip status; file/link defect | PRODUCT_FAILURE |
| Confirmed runner failure or disconnect | Allow up to one rerun on clean runner once infra recovers | INFRA_RETRY_RECOVERED or BLOCKED if unrunnable |
| First failed, diagnostic passed, cause unknown | Keep both results; flag investigation | FLAKY_SUSPECTED / INCONCLUSIVE |
| Rerun fails identically | Stop retrying; escalate to triage product, test, or environment bug | FAILURE_PENDING_TRIAGE |
| Missing data or permissions | No retry until prerequisites provided | BLOCKED |

Example decision flow:

```mermaid
flowchart TD
    A[Test fails] --> B[Save logs and first result]
    B --> C{Root cause classified?}
    C -- Product bug --> D[Log defect and keep failed status]
    C -- Test bug --> E[Assign test owner to fix]
    C -- Transient infra --> F{Retry allowed by policy?}
    C -- Unknown --> G[One bounded diagnostic run]
    F -- Yes --> H[Rerun and store results separately]
    F -- No --> I[Record BLOCKED or INFRA_FAILURE]
    G --> J[Compare outcomes and investigate]
    H --> K{Rerun passed?}
    K -- Yes --> L[Flag suspected flaky or infra recovered]
    K -- No --> M[Stop retrying and escalate to triage]
```

This is a reference model. Teams must clarify who holds authority to classify infrastructure errors, which cases block releases, and how high-risk tests are handled.

### 8.1. Example Data-Driven Policy Configuration

```yaml
retry_policy:
  max_diagnostic_reruns: 1
  preserve_first_result: true
  retry_only_when:
    - confirmed_infrastructure_failure
    - explicitly_requested_diagnostic_run
  never_retry_automatically:
    - business_assertion_failure
    - authorization_failure
    - data_integrity_failure
  require_triage_when:
    - first_attempt_failed_and_rerun_passed
    - same_test_failed_repeatedly
  release_gate:
    critical_test_first_failure_requires_review: true
```

This is an illustrative example, not a tool-specific configuration. Actual tools may use different field names. What matters is bounding retries, preserving initial outcomes, and defining release-gate impacts.

## 9. Handling Suspected-Flaky Tests

When a test fails then passes or shows inconsistent outcomes, route it into a time-bound remediation workflow.

### 9.1. Tagging and Assigning Ownership

Record test ID, functional group, criticality, detection timestamp, first-attempt outcome, and accountable owner. Avoid dumping tests under generic tags where they rot forgotten in backlogs.

### 9.2. Quarantine — Controlled Isolation

Quarantine temporarily removes unstable tests from main blocking gates to keep development flowing while tracking and investigating them.

When quarantining, record:

- Rationale and evidence supporting the decision.
- Owner responsible for fixing.
- Start date and review deadline.
- Where the test continues running and how results report.
- Residual risks and compensating checks if protecting critical behavior.
- Criteria to reinstate into the main gate.

Never quarantine critical tests indefinitely or hide alerts from reports. If a quarantined test guards transactions, permissions, or data, maintain alternative controls during quarantine and obtain risk acceptance from proper authority.

### 9.3. Fix, Replace, or Retire

- **Fix:** cause is clear and removable via condition waits, isolated data, stable locators, or environment configs.
- **Replace:** current test design is inherently brittle; test the same behavior at API, contract, or a better-suited layer.
- **Retire:** test is redundant, no longer guards active requirements, or lacks a reliable oracle; document rationale and ensure critical behaviors remain covered elsewhere.

Never delete a test merely because it fails often. First establish whether it catches real bugs or suffers instability itself.

### 9.4. Reinstatement Criteria

Tests can return to main gates when:

- The instability cause is fixed or demonstrably controlled.
- The test passes across representative run counts, target environments, and parallel modes.
- Dependencies on other tests' data or state are eliminated.
- Logs and failure messages suffice for diagnostics.
- The owner confirms and closes quarantine status.

Never treat a single passing number as absolute proof. Verification counts and conditions must match the risk and root-cause pattern encountered.

## 10. Measuring Stability and Policy Effectiveness

To manage flaky tests, measure both test outcomes and the overhead instability generates.

### 10.1. Per-Run Flaky Rate

One definition is:

\[
\text{Flaky run rate} = \frac{\text{Number of runs with confirmed inconsistent results}}{\text{Total eligible runs}} \times 100\%
\]

The denominator should exclude or separately classify runs aborted before test execution if they do not reflect test stability. State formula and timeframe clearly.

### 10.2. Flaky Test Ratio

Measure the share of tests confirmed flaky at least once in a period:

\[
\text{Flaky test rate} = \frac{\text{Number of tests confirmed flaky in period}}{\text{Total tests executed in period}} \times 100\%
\]

This differs from flaky run rate. One test might run thousands of times with occasional glitches; a small group of tests often generates the bulk of retries.

### 10.3. Supplemental Metrics

- Reruns per pipeline.
- Rate of first-attempt failures passing on rerun.
- Rate of retries caused by verified infrastructure errors.
- Time from detection to fixing or exiting quarantine.
- Hours spent investigating flaky tests per sprint or month.
- Percentage of quarantined tests past review deadline.
- Percentage of tests carrying logs, traces, and data sufficient to reproduce.
- Pipeline duration added by retries.
- Product defects uncovered during reruns.

Never target zero flakiness by disabling or deleting every tricky test. Target reducing instability, preserving defect-detection power, and keeping all exceptions transparent.

### 10.4. Root-Cause Category Analysis

Grouping flaky tests by root cause steers appropriate fixes:

| Root Cause Category | Indicators | Improvement Direction |
|---|---|---|
| Synchronization/timing | Timeouts, unready states | Condition waits, explicit completion states |
| Data | Account collisions, exhausted data | Dedicated data, fixtures, and cleanup |
| Concurrency | Fails only under multi-worker runs | Resource isolation, race condition checks, concurrency tuning |
| Network/dependencies | Timeouts or external service errors | Sandboxes, contract tests, conditional retries |
| UI | Changing locators or unstable elements | Role/label locators, improved accessibility |
| Environment | Fails only on one runner or image | Standardize images, versions, and resources |
| Randomness/time | Varies by seed, date, or time zone | Fixed seeds, simulated clocks, timestamp logging |

## 11. End-to-End Investigation Example

Suppose `checkout_should_create_one_order` fails occasionally when pipelines run in parallel.

### 11.1. Symptoms

- First run: test fails receiving two orders with identical cart data.
- Rerun: test passes.
- Standalone on local machine: usually passes.
- Parallel in CI: failure rate spikes.

### 11.2. Hypotheses

The team proposes three hypotheses:

1. Two workers share the same account and cart.
2. The test submits order creation twice when the UI lags.
3. The application fails to enforce idempotency on duplicate requests.

### 11.3. Gathering Evidence

The team records worker IDs, accounts, cart IDs, request IDs, timestamps, API logs, and order statuses. Comparing runs reveals two workers sharing identical account and cart IDs. One worker modified the cart while the other was confirming checkout.

### 11.4. Verifying Root Cause and Fixing

The team provisions dedicated accounts and carts per run. Tests create their own data and clean up afterward. Following the change, the team executes the test standalone and in parallel across CI runners. Data-collision failures drop to zero observed across trial runs.

They also add dedicated API idempotency tests confirming repeated request IDs do not create duplicate orders. This guards product behavior independently of the UI test fix.

### 11.5. Outcome Policy

During investigation, the initial failure stayed preserved and flagged suspected flaky. After fixing shared data with evidence, the test returned to the main gate. Reports logged timestamps, changes, and verification results.

This example shows why test bugs, product bugs, and business controls must be separated. A flaky UI test does not mean the application lacks idempotency bugs; both problems can coexist and merit separate verification.

## 12. Team Flaky Test Management Workflow

Operational workflow can be organized as:

1. **Detect:** system flags tests showing inconsistent results or failing after previously passing under equivalent conditions.
2. **Preserve evidence:** retain first attempt, logs, traces, seeds, data, and configs.
3. **Initial triage:** product bug, test bug, infrastructure failure, blocked, or inconclusive.
4. **Targeted rerun:** rerun only within bounds and document reason.
5. **Create investigation task:** assign owner, priority, and deadline.
6. **Temporary mitigation:** adjust concurrency or time-box quarantine if needed.
7. **Fix root cause:** update test, product, data, or environment based on evidence.
8. **Verify:** re-run under representative conditions, including failure-triggering ones.
9. **Close tracking:** return test to proper gate, update docs, and track trends.

Workflows must separate responsibilities among test owners, product owners, and environment operators. Never leave a test tagged flaky without an owner.

## 13. Common Pitfalls

### 13.1. Retrying Until Passing

This masks real bugs and lengthens pipelines. Cap attempt counts, keep first outcomes, and record retry reasons.

### 13.2. Treating a Passing Rerun as Proof the Bug Vanished

One pass does not prove the cause is fixed. Analyze conditions, verify edits, and monitor runs over representative windows.

### 13.3. Raising Timeouts for Every Failure

Longer timeouts slow pipelines without curing race conditions, deadlocks, or stalled jobs. Define concrete wait conditions and bounds grounded in requirements.

### 13.4. Unbounded Quarantine

Long-quarantined tests turn into coverage blind spots. Every quarantined test needs an owner, review date, residual risk note, and reinstatement criteria.

### 13.5. Fixing Only Tests Without Checking the Product

If failures stem from product race conditions, adding waits or retries inside tests masks broken behavior. Verify business states and system invariants.

### 13.6. Dropping First Failures from Reports

Saving only final outcomes destroys stability telemetry. Record every attempt and display policy-based status.

### 13.7. Reusing Data and Accounts Across Workers

This creates contention and order dependencies. Supply isolated data or explicit synchronization.

### 13.8. Auto-Retrying Side-Effecting Operations

Retrying payments or notifications can trigger duplicate transactions or messages. Verify idempotency and state before repeating.

## 14. Flaky Test and Retry Policy Checklist

Before promoting a test into critical pipelines, verify:

- [ ] Preconditions and data are reproducible.
- [ ] Tests do not depend on execution order or other tests' state.
- [ ] Synchronization waits on observable conditions rather than fixed sleeps.
- [ ] Time, time zones, and random seeds are controlled or logged.
- [ ] Parallelism and shared resources are managed.
- [ ] External dependencies are classified and tested at appropriate layers.
- [ ] Logs, traces, and artifacts suffice to diagnose failures.
- [ ] Retry policy defines clear reasons, attempt limits, and deadlines.
- [ ] First-attempt outcomes are preserved after retries.
- [ ] Product bugs are never converted to passes merely because a retry passed.
- [ ] Quarantined tests have owners, deadlines, and compensating controls where needed.
- [ ] Verification criteria exist before reinstating tests to main gates.
- [ ] Flaky rates, investigation hours, and pipeline durations are tracked.

## 15. Conclusion

Flaky tests erode trust in automation, lengthen pipelines, and can mask product bugs. To address them effectively, teams must separate unstable results from reproducible product defects, collect thorough evidence, and pinpoint causes across test code, applications, data, environments, or dependencies.

Retry policies need explicit conditions, limits, and traceability. First-attempt outcomes must stay preserved; a passing retry never turns a prior failure into a clean pass automatically. Quarantine should serve strictly as a temporary measure with an owner and deadline. Once root causes are resolved and verified under representative conditions, tests can safely return to appropriate gates.

Managing flaky tests is an ongoing discipline: measure stability, categorize causes, eliminate uncontrolled dependencies, and refine policies from data. A trustworthy test suite is not one that stays perpetually green, but one delivering honest, explainable results supporting quality decisions.
