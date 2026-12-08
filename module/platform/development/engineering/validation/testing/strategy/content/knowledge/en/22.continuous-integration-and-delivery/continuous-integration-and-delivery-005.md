# Separating Product Defects, Test Defects, and Infrastructure Failures in Pipeline Results

When a CI/CD pipeline fails, the red status only indicates that a step did not finish under its configured conditions. It does not reveal whether the root cause lies in the product, the test code, or the testing infrastructure. If a team jumps to conclusions too early, a real product bug may be dismissed as "flaky CI", a broken test may block a release unnecessarily, or an infrastructure outage may trigger misguided changes to application code.

Accurate triage requires evidence and controlled reproducibility. The objective is to identify what failed, the blast radius, who needs to act, and whether the pipeline has enough evidence to proceed. An outcome whose cause remains unclear must stay marked as unknown or under investigation; never automatically assume it is a product defect, test defect, or infrastructure failure.

## 1. Three Main Cause Categories

### Product Defect

A product defect occurs when software or configuration owned by the product fails to meet requirements, contracts, business rules, or defined quality attributes. The fault may lie in application code, product config, migrations, schemas, algorithms, access controls, or error handling.

Examples:

- An API returns `200 OK` yet calculates the wrong amount.
- An unauthorized user can still delete a resource.
- A consumer processes the same message twice and creates two transactions.
- The application fails to recover after a dependency timeout.
- A change breaks compatibility with a supported consumer.

Product defects may appear only under rare conditions, high load, or specific event ordering. Being unable to reproduce immediately does not prove it is not a product defect.

### Test Defect

A test defect occurs when the code, data, configuration, or assumptions of the test itself are incorrect. A test might check outdated requirements, generate invalid data, assert the wrong condition, depend on execution order, or interact with a UI in an obsolete way.

Examples:

- An assertion expects `PENDING` when current requirements mandate `PROCESSING`.
- A test supplies expired data while expecting the transaction to succeed.
- A mock returns a response impossible under the real contract.
- A UI test looks up an element by a changed selector even though user behavior works.
- A test fails to clean up data, causing the next run to fail on duplicate records.

A test defect does not prove the product is bug-free. When a faulty test is found, the team must still verify whether an independent product defect is being masked underneath.

### Infrastructure Failure

An infrastructure failure occurs when the environment or supporting pipeline services fail to provide the conditions needed to build, deploy, or execute tests. Scope may include runners, networks, registries, artifact stores, test databases, brokers, container runtimes, secret managers, DNS, or environment dependencies.

Examples:

- A runner runs out of disk space or terminates mid-job.
- Dependencies fail to download due to temporary registry unavailability.
- The test database is unreachable due to DNS or an expired certificate.
- A container fails to start because a node lacks resources.
- Test environment secrets expire or are unexpectedly revoked.

Infrastructure failures can fail a test before product code even runs. However, infrastructure or deployment configs owned by the application may be considered product defects. Clarify ownership boundaries before classifying.

## 2. Distinguishing Root Causes from Symptoms

An error message is an observed symptom, not necessarily the root cause.

| Symptom | Possibilities to Investigate |
| --- | --- |
| HTTP 500 | Product logic bug, invalid data, broken dependency, bad config, or test creating invalid state |
| Timeout | Product performance issue, deadlock, overloaded runner, flaky network, or overly short test timeout |
| UI element not found | Unexpected UI change, stale selector, slow rendering, or wrong build deployed in environment |
| Build cannot download libraries | Registry/network failure, bad credentials, nonexistent dependency version, or wrong build config |
| Test fails only in parallel runs | Product race condition, shared test data, shared infrastructure resources, or order-dependent test |
| Test passes on retry | Transient product bug, unstable test, shifting data, or temporary infrastructure glitch |

Never classify based purely on an exception name or the final log line. For instance, `Connection refused` could mean the product service failed to boot, the test pointed to the wrong port, the container crashed, or internal networking blocked traffic. Examine the full event sequence before concluding.

## 3. Evidence to Collect Before Classifying

Every failed pipeline run should preserve enough information to reconstruct execution conditions. Key evidence includes:

- **Run identifiers:** pipeline ID, job ID, attempt, commit, branch, pull request, and timestamp.
- **Versions:** application build, image/container, dependencies, test package, and configuration.
- **Environment:** runner, OS, resources, network, endpoints, database, broker, and deployment region.
- **Data:** fixtures, seeds, namespaces, initial state, and relevant record IDs.
- **Test output:** test name, failing step, assertion, expected/actual values, stack trace, and duration.
- **Logs and traces:** structured logs, correlation ID, trace ID, spans, request ID, and dependency info.
- **History:** prior runs, recent changes, results on similar builds, and service health.
- **Impact:** affected tests, blocked verification layer, and pending release decisions.

Logs and artifacts must be scrubbed of credentials and sensitive data. Keep only what is needed for investigation; never dump tokens, passwords, or personal data into tickets or logs for convenience.

## 4. A Systematic Triage Process

A consistent process prevents premature blame on the product, tests, or infrastructure.

1. **Identify the failing step:** build, dependency install, environment setup, deploy, data setup, test execution, or result collection?
2. **Assess blast radius:** a single test, a job, one runner, one service, or multiple pipelines simultaneously?
3. **Verify execution conditions:** are commit, build, config, data, permissions, versions, and resources accurate?
4. **Read evidence around the failure:** inspect logs leading up to the error, stack traces, distributed traces, and dependency states—not just the last line.
5. **Compare against passing runs:** what changed across code, data, environment, runners, or services?
6. **Reproduce under control:** re-run on the exact commit and conditions; isolate the test or dependency if needed to separate causes.
7. **Assign provisional classification:** product, test, infrastructure, or unknown, with supporting evidence and confidence level.
8. **Assign an investigator:** specify owner, deadline, and concrete next steps.
9. **Verify post-fix:** re-run affected steps and confirm the issue is resolved without masking other faults.
10. **Update records:** document root cause, action taken, outcome, and lessons to prevent recurrence.

Initial classifications may change as more evidence arrives. Record "suspected infrastructure error" or "unknown" when evidence is insufficient rather than turning guesses into conclusions.

## 5. Initial Diagnostic Decision Tree

```mermaid
flowchart TD
    A[Pipeline failed] --> B{Which step failed?}
    B -->|Build / dependency / deploy| C[Check code, config, and supporting services]
    B -->|Test execution| D[Check test, product, and environment]
    B -->|Artifact / report| E[Check runner, storage, and aggregation step]
    C --> F{Evidence product violates requirement?}
    D --> F
    E --> G{Resource or platform service error?}
    F -->|Yes| H[Product defect]
    F -->|No / unclear| I{Test or test data incorrect?}
    I -->|Yes| J[Test defect]
    I -->|No / unclear| G
    G -->|Yes| K[Infrastructure failure]
    G -->|No / unclear| L[Unknown - continue investigating]
```

This diagram is an initial triage guide only. In practice, a single pipeline failure can involve multiple causes at once—for example, an overloaded runner triggers test timeouts alongside a test using fixed waits. In such cases, log separate findings and distinguish direct causes from contributing factors.

## 6. Common Signs of Product Defects

The following signs increase the likelihood of a product fault:

- Test provides valid data, state, and environment, yet actual results violate requirements.
- The exact same error reproduces consistently across multiple runners or equivalent environments.
- Logs show the application mishandling data, state, permissions, or contracts.
- The failure began immediately after a related product change.
- An independent test or manual check reproduces the same incorrect behavior.
- Observable real-world impact exists, such as corrupt writes, wrong events, bad responses, or breached quality criteria.

Example: an integration test sends the same idempotency key twice. Input data is valid and both database and broker work normally, yet the system creates two charges. If reproducible and violating the single-transaction requirement, this is strong evidence of a product defect.

### Also Inspect Product-Owned Configuration Errors

Not every product defect lives in application source code. Examples:

- Default application timeout settings conflict with the contract.
- Endpoint authorization configuration is missing from a product-managed manifest.
- A release migration alters data unexpectedly.
- A feature flag is misconfigured in release configs owned by the product team.

Boundaries should follow ownership and contracts. CI runner or node configurations usually belong to infrastructure; application configs packaged and released with the product usually belong to the product.

## 7. Common Signs of Test Defects

The following signs suggest inspecting the test or test data:

- Expected values do not match current requirements or documentation.
- The test relies on unguaranteed ordering, timing, or state.
- Selectors, locators, or API test helpers are outdated.
- Fixtures omit required fields, collide on duplicate keys, or use wrong timezones.
- Mocks/stubs no longer reflect the real contract.
- Assertions check implementation details rather than committed behavior.
- The test fails before ever invoking the product component under test.
- The test passes in isolation yet fails in parallel due to shared accounts, files, or records.

Example: a test checking an order list expects the first item to be `ORD-100`, even though the API does not guarantee ordering without a sort parameter. If the product returns the right set in a different order, the bug lies in the test's assumption. If requirements actually mandate chronological ordering and the API returns the wrong order, it may be a product defect.

### Checking Assertions and Test Oracles

A test oracle is the basis for determining correctness. When a test fails, verify:

- Which requirement, contract, or rule defines the expected result?
- Does the assertion check the right field and unit?
- Is there confusion among null, empty, missing fields, or default values?
- Does the test assume unguaranteed timing, ordering, precision, or state?
- Does generated data genuinely represent the scenario under test?

Never change expected values solely to make a test pass. When requirements or contracts change, update criteria with proper approval and link the change record.

## 8. Common Signs of Infrastructure Failures

The following signs point to environment or platform service issues:

- Multiple unrelated jobs fail simultaneously on one runner or region.
- Runners disconnect, exhaust CPU/memory/disk, or get terminated by the orchestrator.
- Registries, package repositories, artifact stores, or secret managers are unreachable.
- Containers, databases, brokers, or test services fail to boot.
- Certificates, DNS, firewalls, or network routes change unexpectedly.
- The failure disappears when switching to a healthy runner with zero code or test changes.
- Infrastructure logs show an incident matching the pipeline failure timestamp.

Example: integration tests fail with `Connection refused` while logs show the database container was OOM-killed before tests began. That points to a test-environment failure. However, if a product change caused excessive memory usage, investigate whether the root cause is product behavior or runner resource sizing.

### Infrastructure vs. Environment Configuration

Distinguish:

- **CI infrastructure:** runners, agents, container runtime, networking, caches, registries, and artifact storage.
- **Test environment:** databases, brokers, mock services, sandboxes, shared data, and endpoints.
- **Product configuration:** environment variables, feature flags, timeouts, permissions, and configs deployed with the application.

These layers can interact. Clarifying which layer belongs to which team and what changed speeds up proper assignment.

## 9. Investigating Timeouts and Non-Deterministic Failures

Timeouts are among the most frequently misclassified symptoms. Identify where the timeout occurred:

- Did the test runner wait past its limit?
- Did the HTTP client abort before the server finished?
- Did the application hang waiting on a database or external service?
- Did a broker consumer fall behind?
- Was the runner resource-starved, slowing every process?
- Is the timeout a committed product SLO or merely an arbitrary test threshold?

To investigate, record start/end timestamps, per-step durations, service states, runner utilization, request IDs, and traces. If the application exceeds its SLO in a representative environment, it may be a product performance defect. If the runner hung or starved unexpectedly, it may be an infrastructure failure. If the test set a timeout tighter than requirements or used unsuitable sleeps, it may be a test defect.

### Flaky Tests and Reruns

Flaky tests yield different outcomes across supposedly equivalent runs without an obvious change. Reruns can gather extra evidence, yet must never turn an initial failure into a clean PASS that erases history.

Practical rules:

1. Preserve the first run's outcome.
2. Document why a rerun occurred and whether any conditions changed.
3. Compare logs, traces, data, runners, and timestamps across attempts.
4. Determine whether a passing rerun resulted from environment recovery, an unstable test, or an intermittent product bug.
5. Classify root cause with confidence level and create remediation actions.

If a product race condition occurs 1 in 20 times, 19 passing reruns do not prove the test is wrong. Conversely, if a test fails due to an unsynchronized UI selector while the app works fine, it may be a test defect. Analyze the mechanism rather than voting by majority runs.

## 10. Investigating Failures by Pipeline Stage

The failure point provides the first clue:

| Stage | Inspect First | Potential Causes |
| --- | --- | --- |
| Checkout source | Repository, permissions, branch, commit, network | Credentials, permissions, network, or pipeline config |
| Install dependencies | Lockfile, versions, registry, cache, certs | Missing dependency, registry outage, wrong build config |
| Compile/build | Compiler, source, generated code, plugins | Code error, toolchain compatibility, or build config |
| Unit tests | Test cases, assertions, fixtures, newly changed code | Local product bug or test defect |
| Start service | Container, port, config, secrets, health check | Product startup failure or environment issue |
| Integration tests | Database, broker, API, data, and contracts | Boundary product defect, test setup, or infrastructure |
| Deploy/staging | Manifest, image, quota, policy, migrations | Product config, deployment bug, or infrastructure |
| E2E | Journeys, async states, browser, dependencies | Cross-service product bug, test timing, or environment |
| Publish artifact/report | Write permissions, disk space, paths, storage service | CI infrastructure or pipeline config |

This is an investigation order, not an automatic classification rule. A compile error can stem from product code or the toolchain; a deploy error can stem from a bad product manifest or an unavailable cluster.

## 11. Isolating Causes with Controlled Experiments

When the cause is unclear, changing one variable at a time separates hypotheses.

### Comparing Across Different Runners

Run the exact same commit, image, and data on an equivalent runner. If only one runner fails, inspect resources, caches, running processes, and runner-specific config. If multiple runners fail identically, look at the product, tests, or shared dependencies.

### Running Tests Standalone vs. in Parallel

Running a test standalone checks for order dependencies or shared data. Next, run in parallel under identical conditions to surface race conditions. If a test fails only in parallel, check test fixtures, shared resources, or product concurrency logic.

Never run standalone and declare the issue fixed if the real pipeline runs in parallel. Reproduction conditions must match how the system operates.

### Comparing Before and After Commits

Run the same test suite on the last known passing commit and the current commit in equivalent environments. If failures start after the change, examine changed code, dependencies, configs, and migrations. If both commits fail, check infrastructure changes or shared dependencies.

Avoid changing multiple factors simultaneously during comparisons. If runner, image, and database all differ, you cannot isolate which change caused the difference.

### Swapping Test Doubles for Real Dependencies (or Vice Versa)

When suspecting a stale mock contract, run contract or integration tests against real dependencies in a controlled environment. If the test double disagrees with the real provider, fix the test double or contract. If both show the same incorrect behavior against requirements, it may be a product defect.

Never point diagnostics at production or cause real side effects. Use sandboxes, containers, or approved test environments.

## 12. Classifying When Multiple Causes Coexist

A pipeline can fail due to interconnected causes:

- A memory-starved runner slows test service startup.
- A test sets too short a timeout without condition-based waiting.
- The application leaks memory, causing OOM crashes over longer runs.

In this situation, avoid forcing everything under one label. Record:

- Direct cause of the run: runner hit OOM.
- Contributing factor: runner memory limit configured below needed baseline.
- Suspected product issue: memory footprint grows over time; verify with a soak test.
- Test defect: timeout fails to reflect measurement targets and needs adjustment after aligning criteria.

Separating direct causes, contributing factors, and unverified risks avoids one-sided conclusions. If an independent product defect exists, file a separate defect ticket even when an infrastructure incident occurred simultaneously.

## 13. Ownership and Remediation Accountability

Triage only matters when it drives action and clear ownership.

| Team | Typical Responsibilities | Example Actions |
| --- | --- | --- |
| Product/development | Investigate and fix product behavior, app config, migrations, or contracts | Fix logic, add tests, release new build |
| Test/QA | Fix test oracles, fixtures, selectors, helpers, and wait strategies | Update assertions, isolate data, add evidence |
| Platform/CI/Infrastructure | Maintain runners, network, registries, secrets, artifact stores, shared envs | Restore services, scale capacity, fix agents or base configs |
| Service owner | Investigate dependent services or sandboxes they own | Restore endpoints, update contracts or test data |
| Incident/release owner | Coordinate when release gates or multiple teams are impacted | Assess risk, decide halt/proceed per authority |

An unassigned failure of unclear origin needs a designated coordinator. Coordinating does not mean fixing every piece personally; it means ensuring investigation progresses and relevant teams collaborate.

Never toss tickets to another team on a hunch alone. Include logs, timestamps, reproduction steps, blast radius, and rationale for suspicion.

## 14. Designing Pipelines for Easier Diagnosis

Pipelines can be structured upfront to simplify classification:

- Split build, unit, integration, E2E, deploy, and publish-artifact jobs so the failing stage is obvious.
- Record commit, image digest, dependency lock, test version, and configuration in results.
- Collect logs, reports, traces, and service status even when a job fails.
- Verify dependency health/readiness before starting tests.
- Isolate data and namespaces per job or run.
- Log timeouts, retries, and attempt counts explicitly.
- Distinguish assertion failures from setup/teardown failures.
- Provide structured error codes or triage tags while retaining an `unknown` state.
- Retain artifacts long enough for investigation per policy while scrubbing secrets.

### Do Not Automatically Retry Every Failure

Automated retries help with well-understood transient glitches, yet can mask product defects or amplify load.

Retry only when:

- Failure type is explicitly identified as transient and bounded.
- Operations are safe to re-run or idempotent.
- First-attempt results remain preserved.
- Retry count, backoff, and stop conditions are clear.
- Failures persisting after retries are still classified and reported accurately.

Never auto-retry wrong assertions, data corruption, contract violations, or security failures. Those demand investigation.

### Preserving First-Attempt Results and Artifacts

On every retry, the pipeline should preserve:

- The initial attempt and its original status.
- Retry reason and applied policy.
- Results of every individual attempt.
- Runner and environment for each attempt.
- Final classification conclusion with evidence.

This way, dashboards can reflect a pass after retry while alerting that attempt 1 failed and its underlying cause remains unresolved.

## 15. Result States and Reporting Language

Avoid reducing every outcome to PASS/FAIL. A clear status taxonomy prevents misinterpretation:

| Status | Meaning | Handling |
| --- | --- | --- |
| PASS | Test ran under valid conditions and met criteria | Store evidence and proceed per policy |
| PRODUCT_FAIL | Evidence shows the product violated requirements | File/link defect and evaluate release gates |
| TEST_FAIL | Test, oracle, fixture, or test setup is faulty | Fix test, re-verify expectations, and re-run |
| INFRA_FAIL | Infrastructure or environment services failed preconditions | Restore environment and re-run under control |
| BLOCKED | Cannot start or finish due to missing preconditions | Record blocker, owner, and impact |
| UNKNOWN | Insufficient evidence to classify | Continue investigating; never auto-treat as pass |
| SKIPPED | Test omitted by rule or explicit decision | Record rationale and evidence gap |

These labels serve as a reference model; CI tools may natively expose only success, failure, cancelled, or skipped. Teams can store granular classifications in reports, annotations, or issue trackers.

Reporting language should state verified facts:

- Good: "Integration test `PaymentRetryTest` failed on attempt 1 because the database container was OOM-killed before the request was sent; no evidence of a product defect yet. Infrastructure is investigating."
- Insufficient: "CI broken, rerunning later."
- Good: "Test verifying Viewer role calling order-delete API received `200` and data was deleted; reproduced across two runners on the same build. Classified as a high-severity product defect."
- Insufficient: "Test is red so backend is broken."

## 16. Comprehensive Example: Payment Service Pipeline

Suppose a pipeline runs jobs for compile, unit tests, database integration, API contract tests, E2E, and publish artifact.

### Scenario A: Amount Assertion Fails

A test submits an order with two items and a discount code. Expected total is 180,000 VND, but the API returns 175,000 VND. Data is valid, build matches, and the database is healthy.

Investigation:

1. Check pricing rules and expected criteria.
2. Verify the test oracle via independent calculation.
3. Reproduce on commits before and after the change.
4. Inspect pricing logs and discount application components.

If requirements and calculation confirm 180,000 VND while the app consistently returns 175,000 VND, it is a product defect. If the test's expected value miscalculated discount order, it is a test defect.

### Scenario B: API Contract Test Fails Over Mock

A consumer test expects `paymentStatus`, whereas the new contract specifies `status`. Both provider verification and the current API contract confirm `status` is correct.

Investigation:

1. Identify which contract version the pipeline uses.
2. Check whether mock servers and fixtures were updated.
3. Check if the consumer still uses the old field.
4. Distinguish an approved contract update from an unintended breaking change.

If the consumer test uses an outdated fixture while the consumer has already migrated, the fault lies in the test. If the provider unilaterally changed the field without a compatibility plan while supported consumers still rely on the old field, it may be a product defect or breaking contract change.

### Scenario C: Integration Job Cannot Connect to Database

Logs show the database container was unready, health checks failed, and the runner ran out of memory.

Investigation:

1. Inspect runner resources and container logs.
2. Verify database image and health check config.
3. Compare against another job on a healthy runner.
4. Check whether tests started before database readiness completed.

If the database failed to boot due to unexpected runner memory exhaustion, classify as infrastructure. If test setup failed to wait for readiness per environment contract, a test defect may be present. If the app specified an invalid database config in a product-owned manifest, treat as a product configuration defect.

### Scenario D: E2E Fails Once Then Passes on Rerun

Attempt 1 waits 5 seconds for an order to transition to `PAID` and times out. Attempt 2 succeeds in 2 seconds.

Investigation:

1. Preserve traces and state from attempt 1.
2. Inspect per-service latencies, broker lag, and retry counts.
3. Verify whether 5 seconds matches criteria and environment specs.
4. Check final state, duplicate events, and reconciliation records.

If the system has a 3-second completion SLO and attempt 1 took 8 seconds due to a slow consumer, this may indicate a product performance or reliability defect. If the test used unsuitable sleeps/timeouts relative to agreed conditions, it may be a test defect. If the test broker experienced a blip, it may be infrastructure. Passing on rerun alone cannot prove any of these conclusions.

## 17. Measuring Triage Quality

Teams can track their triage process to improve diagnostic effectiveness:

- Time from failure to classification.
- Percentage of failures remaining `unknown` after a given interval.
- Rate of classifications revised after new evidence emerges.
- Average retries before root cause is identified.
- Failure distribution across product defects, test issues, and infrastructure incidents.
- Resolution time per cause category.
- Recurrence rate of similar failures after remediation.

Interpret metrics with context. A rising `unknown` rate might reflect richer logs exposing complex scenarios; faster triage time might stem from better workflows or premature labeling. Avoid forcing teams to classify every failure within minutes when evidence is lacking.

## 18. Pipeline Failure Triage Report Template

```text
PIPELINE: checkout-ci / run 58214 / attempt 1
COMMIT: 9f3a2c1
JOB: payment-integration-tests
TEST: PaymentRetryTest.shouldNotChargeTwice
STATUS: UNKNOWN -> INVESTIGATING
SYMPTOM: Assertion observed two charge records after retry
EXPECTED: One logical charge for the same idempotency key
ACTUAL: Two charge records in test database
ENVIRONMENT: runner-17 / test-db-42 / broker-test-3
EVIDENCE:
  - test report and stack trace
  - request IDs and event IDs
  - database state before/after
  - broker delivery attempts
HYPOTHESES:
  - Product: idempotency not enforced across retry
  - Test: fixture reuses or mutates key unexpectedly
  - Infrastructure: duplicate delivery configuration differs
CLASSIFICATION: Pending evidence
OWNER: Payments test triage
NEXT ACTION:
  - Re-run with isolated data and inspect persisted idempotency key
RELEASE IMPACT: Payment integration gate remains unresolved
```

This template illustrates recording multiple hypotheses without premature conclusions while evidence is incomplete. Once root cause is confirmed, update classification, rationale, owner, and verification results.

## 19. Investigation Closure Criteria

A pipeline failure should only be closed when:

- Root cause—or explicit limits on what remains undetermined—is documented.
- Evidence supports the classification rather than guesswork.
- Remediation has an owner and is verified.
- Initial run results and retry history remain preserved.
- Independent product defects are not ignored simply because infrastructure or test faults also occurred.
- Fixed tests still validate the true requirement without unjustified assertion weakening.
- The environment is restored and re-runnable under required conditions.
- Impact on merge, release, or deployment is evaluated per policy.
- Lessons learned or preventive controls are recorded where appropriate.

If root cause remains unknown yet a release must proceed, that is an explicit risk-management decision. Authorized owners must acknowledge the evidence gap and approve per process; the pipeline must never auto-convert `unknown` into `pass`.

## 20. Common Pitfalls

- **Blaming the product for every failure:** wastes investigation time and creates unfounded tickets.
- **Blaming infrastructure for every timeout:** misses application performance issues, deadlocks, or slow processing.
- **Calling every rerun-to-pass a flaky test:** can hide intermittent product bugs.
- **Changing assertions to turn the pipeline green:** removes defect-detection power without re-verifying the oracle.
- **Discarding attempt 1 results:** loses vital evidence on intermittent issues.
- **Retrying every error:** masks deterministic failures and risks unsafe duplicate side effects.
- **Omitting versions and environment details:** prevents reproduction and comparison.
- **Lacking an `unknown` state:** forces teams to guess a label without sufficient evidence.
- **Handing off tickets without data:** leaves the receiving team unable to start investigating.
- **Closing incidents on temporary recovery:** leaves the root cause intact to recur.

## 21. Pipeline Failure Triage Checklist

- [ ] Identify exact failing job, step, test, and attempt.
- [ ] Record commit, build, dependencies, configuration, and environment.
- [ ] Collect logs, reports, stack traces, trace IDs, and dependency health.
- [ ] Verify data, fixtures, permissions, and initial state.
- [ ] Separate symptoms from root causes.
- [ ] Audit test oracle, assertions, selectors, mocks, and wait conditions.
- [ ] Inspect runner, resources, network, registry, database, broker, and secrets.
- [ ] Compare against passing runs and prior commits under equivalent conditions.
- [ ] Reproduce under control while varying one factor at a time.
- [ ] Record classification (`product`/`test`/`infrastructure`/`unknown`) with evidence and confidence.
- [ ] Preserve first-run results and retry history.
- [ ] Assign an owner, next action, and timeline.
- [ ] Verify post-fix and assess impact on merge/release.

## 22. Key Takeaways

- A pipeline failure is a symptom; investigate before concluding the root cause.
- A product defect is product-owned behavior or configuration violating requirements or contracts.
- A test defect lies in the test, oracle, fixture, data, or flawed test assumptions.
- An infrastructure failure lies in runners, networks, platform services, or supporting environments failing preconditions.
- Timeouts, HTTP 500s, missing selectors, and rerun-to-pass outcomes can all stem from multiple causes.
- Gather evidence on commit, build, environment, data, logs, traces, and history before classifying.
- Reproduce under control, vary one factor at a time, and preserve attempt 1 outcomes.
- Multiple causes can coexist; distinguish direct causes, contributing factors, and unverified risks.
- Assign clear owners and concrete actions; never pass tickets based purely on guesses.
- Keep `unknown` or `blocked` explicit when evidence is lacking; never auto-treat as pass.

## Self-Check Questions

1. Why is a red pipeline status insufficient to conclude the product has a defect?
2. Give an example where the exact same timeout symptom could stem from the product, tests, or infrastructure.
3. When a test fails on attempt 1 yet passes on rerun, what evidence must be preserved and compared?
4. An assertion expects an element ordering not guaranteed by the API. What defect category is this, and what must be verified before modifying the test?
5. How can you distinguish a resource-starved runner from an application memory leak?
6. A pipeline exhibits both a test-setup bug and a product defect. How should the team log and assign them?
7. Why should assertion failures or contract violations not be automatically retried?
8. Draft a pipeline failure triage report including symptom, evidence, hypotheses, status, owner, and next action.
