# Cataloging Tests by Purpose, Owner, and Cost

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, test suites typically grow alongside the product: new tests are added after each defect, business flows change, dependencies are upgraded, and pipelines expand across environments. If a team manages tests only by directory or filename, it becomes difficult to answer critical operational questions: which risk does this test protect, who is responsible when it breaks, which pipeline runs it, how many resources does it consume, and is it still worth keeping?

A test catalog (test inventory) is a structured source of information describing each test or test group in enough detail to plan, operate, optimize, and maintain it. A good catalog links **purpose**, **owner**, **execution scope**, **dependencies**, **evidence**, **reliability**, and **cost**. It helps the team select appropriate tests for pull requests, main branches, scheduled runs, and releases; assign failure investigations; and spot duplicate, overly slow, unstable, or obsolete tests.

## 1. Why Is a Test Catalog Needed?

When a suite is small, test authors can remember which tests run where and what they check. As test counts grow, information scatters across source code, CI configurations, tickets, reports, and individual memories. This causes several problems:

- Tests are abandoned after authors switch teams or leave the project.
- It is unclear which tests protect critical business flows or requirements.
- Multiple tests verify the same behavior while some risks lack tests.
- Nobody knows which tests run on pull requests, nightly suites, or release gates.
- When a test fails without a clear owner, investigation stalls.
- Slow or flaky tests make the pipeline expensive, yet there is no data to guide optimization.
- The team cannot estimate impact when changing environments, dependencies, or sharding strategies.

The catalog creates an operational map of the test suite. It does not replace test code, reports, or defect-tracking systems; it connects those sources using stable identifiers so people can find the right information.

## 2. Defining the Cataloged Unit

Not every row in a catalog has to map to a single test function. Choose the granularity that matches how the team assigns work and makes decisions.

| Unit | When suitable | Example |
|---|---|---|
| Test case | Need separate owner, cost, and history per scenario | `orders.rejects_expired_coupon` |
| Test suite/file | Tests share purpose, owner, and execution mode | `payments/refund_api.spec.ts` |
| Test group/capability | Multiple suites form one testing capability | `checkout-critical-regression` |
| Job/pipeline stage | Want to manage time, resources, and gates at CI level | `pull-request-fast-checks` |

A practical approach is to maintain the catalog at two levels: **test group** for planning, and **test case** for tests with notably distinct risk, cost, or reliability. Simple tests can be managed by suite; critical or flaky tests need individual identifiers. Avoid creating an entry for every assertion if it does not improve operational decisions.

Each item needs a stable `test_id` that does not rely purely on filename or line numbers. When a test is renamed or moved, keep the ID and update the path. If a test is split or merged, record replacement relationships so history is preserved.

## 3. Classifying Tests by Purpose

Purpose describes the risk or question a test helps verify. A test may have one primary purpose and multiple secondary purposes, though selecting a primary purpose keeps reporting consistent.

| Purpose | Question to answer | Test examples |
|---|---|---|
| Logic verification | Are rules or calculations correct? | Tax calculation, discount application, boundary checks |
| Integration verification | Do components collaborate properly? | Service writes to database and emits event |
| Contract/compatibility verification | Do producers and consumers adhere to interfaces? | API schema, event version, backward compatibility |
| Business regression | Do new changes break existing behavior? | Checkout, refund, fulfillment |
| Smoke/health | Does the system start and perform a minimal flow? | Health endpoint, login, creating a test record |
| Security | Are permissions and trust boundaries enforced properly? | Authorization, input validation, secret handling |
| Performance/load | Does the system meet latency and throughput targets? | p95 latency, throughput, concurrent load |
| Resilience | How does the system behave when dependencies fail? | Retry, timeout, circuit breaker, failover |
| Environment compatibility | Does behavior hold across supported platforms? | OS, runtime, browser, database matrix |
| Data/integrity | Is data stored, transformed, and reconciled accurately? | Migration, constraints, reconciliation |
| Operations/deployment | Can artifacts and configs be deployed safely? | Deploy smoke, rollback, config validation |

Do not use test types (unit, integration, end-to-end) as substitutes for purpose. "Integration" describes the execution layer/technique; "contract verification" or "payment protection" describes why the test exists. The two dimensions complement each other.

## 4. Classifying by Layer and Execution Method

Have a dedicated field for test level or test type:

- **Unit:** tests small units of logic with controlled dependencies.
- **Component:** tests a single component with local or mocked dependencies.
- **Contract:** tests interfaces between producers and consumers.
- **Integration:** tests coordination with databases, queues, APIs, or auxiliary services.
- **End-to-end:** tests flows spanning multiple components from a user or system perspective.
- **Non-functional:** tests performance, load, security, resilience, compatibility, or accessibility.
- **Operational:** tests deployment, health, rollback, migration, and observability.

A single test can be both an integration test and serve a data-regression purpose. The catalog should record both rather than forcing one label. This classification helps teams forecast costs and identify the right layer when defects appear.

## 5. Core Fields of a Test Catalog

The catalog needs enough information for someone else to understand a test without tracing multiple systems. Metadata can be organized into the following groups:

| Group | Suggested fields | Purpose |
|---|---|---|
| Identification | `test_id`, `name`, `suite_id`, `module_id`, `source_path` | Locate the exact test and feature owner |
| Purpose | `primary_purpose`, `secondary_purposes`, `test_level`, `risk_covered` | Understand what the test protects |
| Ownership | `primary_owner`, `owning_team`, `backup_owner`, `component_owner` | Assign investigation and maintenance |
| Execution scope | `triggers`, `required_environments`, `shard_group`, `release_gate` | Know when and where the test runs |
| Dependencies | `services`, `datasets`, `secrets_ref`, `external_dependencies` | Prepare and isolate environments |
| Cost | `duration_p50`, `duration_p95`, `frequency`, `runner_class`, `resource_profile` | Estimate time and resource usage |
| Reliability | `first_pass_rate`, `retry_rate`, `flake_history`, `last_failure` | Evaluate test signal quality |
| Evidence | `report_ref`, `dashboard_ref`, `defect_refs`, `runbook_ref` | Trace results and handling procedures |
| Lifecycle | `lifecycle_status`, `quarantine_until`, `last_reviewed` | Manage test lifecycle |
| Governance | `created_at`, `updated_at`, `review_due`, `metadata_version` | Track freshness and metadata quality |

You do not need to populate every field for every test upfront. Define a minimum required field set and additional fields required by test type. For instance, an end-to-end test depending on an external service must declare dependencies and credential provisioning; a pure unit test may not need auxiliary environment details.

## 6. Assigning Clear Ownership

The owner is the person or role responsible for keeping a test valuable and operable. The owner does not have to be the original test author. When a defect occurs or the test fails, the owner coordinates investigation, scopes impact, updates the test, and ensures evidence is saved.

Distinguish among:

- **Primary owner:** main point of contact responsible for the test or suite.
- **Owning team:** team owning the module/business domain the test protects.
- **Backup owner:** person who can step in when the primary owner is unavailable.
- **Component owner:** person/team owning the product component the test interacts with.
- **Platform owner:** contact for runners, CI, environments, or test services as needed.

A test might be written by QA while belonging to the Payments business domain. In that case, QA can manage test quality while Payments owns product requirements and behavior. Clear role separation avoids bouncing failing tests back and forth between teams.

| Activity | Test owner | Owning team | Platform/CI | QA/Test lead |
|---|---|---|---|---|
| Define purpose and scope | Executes | Confirms business behavior | Consulted | Reviews |
| Fix assertions/fixtures | Executes | Supports | When environment-related | Tracks |
| Fix product defect | Supplies evidence | Responsible | Supports if related | Coordinates verification |
| Fix runner/pipeline | Supplies run ID and symptoms | Consulted | Responsible | Tracks impact |
| Review cost and reliability | Supplies data | Prioritizes | Supplies resources | Synthesizes and recommends |
| Remove/replace test | Proposes and prepares evidence | Approves business risk | Consulted | Reviews against policy |

For critical suites, avoid letting only one individual know how to run and troubleshoot them. Provide runbook documentation and a backup owner to ensure operational continuity.

## 7. Documenting Purpose and Protected Risk

Purpose should not simply say "regression test" or "API test." Describe the specific behavior or risk.

Examples:

- Unclear: "Test payment."
- Clearer: "Verify duplicate payment webhooks do not create two recorded transactions for the same order."
- Unclear: "Database test."
- Clearer: "Verify migration adding constraint does not drop historical orders in canceled state."
- Unclear: "UI test."
- Clearer: "Verify non-admin users cannot access the account management page."

Link tests to requirements, risk IDs, user stories, API contracts, or security controls when available. One test may protect multiple requirements; record these links so that when a requirement changes, the team knows which tests to review.

## 8. Specifying Execution Schedule and Conditions

The catalog should describe triggers rather than simply stating "runs automatically":

| Trigger | Scope examples |
|---|---|
| Pull request | Fast unit, lint, critical contract, and neighboring tests |
| Merge to main | Integration, migration, and core regression |
| Nightly/scheduled | Full regression, compatibility matrix, slow or light-load tests |
| Pre-release | Mandatory, security, compatibility, and critical end-to-end tests |
| Post-deploy | Smoke, health, synthetic, and migration checks |
| On demand | Defect investigation, benchmarks, or specialized checks |

Also record skip/exclusion conditions—for example, Linux-only, runs only when schema changes, or requires a sandbox service. If a test does not run because a condition is unmet, reports must accurately reflect `not applicable` or `not run`, never silently count it as passed.

If a test runs across multiple environments, list the mandatory combinations and their criticality. Avoid a generic label like `all platforms` unless a manifest or matrix defines the actual platforms.

## 9. Measuring Execution Cost

A test's cost is more than duration. A 30-second test on a small runner can cost less than a 10-second test on a large runner, or a fast test that spins up an expensive service.

Components to consider:

- **Runner time:** CPU/runner time held, including setup and teardown if billed.
- **Concurrency cost:** number of concurrent workers and capacity occupied over that interval.
- **Service cost:** provisioned databases, containers, sandboxes, browser grids, or ephemeral environments.
- **Storage and artifacts:** volume of logs, videos, traces, reports, and retention duration.
- **Network/API usage:** requests to quota-limited or metered services.
- **Maintenance effort:** time spent authoring, updating, investigating, fixing flakiness, and tending fixtures.
- **Opportunity cost:** long pipeline times slowing down code reviews, merges, or developer feedback.

Measure p50 and p95 durations rather than relying solely on averages. p50 represents a typical run; p95 surfaces the long tail and anomalous runs. Record the measurement window and sample count.

## 10. Estimating CI Cost

For a test or test group, runner cost can be estimated by:

\[
\text{Runner cost} = \text{Runs per period} \times \text{Runner time per run} \times \text{Unit rate}
\]

If multiple runner types or jobs are involved, calculate each separately and sum them. Use consistent units for runner time, such as runner-minutes or core-minutes; obtain the unit rate from pricing tables or internal chargeback rates.

Illustrative example: a suite runs 200 times per month, occupying 8 minutes per run on a runner priced internally at 0.04 currency units/minute:

\[
200 \times 8 \times 0.04 = 64
\]

The estimated runner cost is 64 currency units per month, excluding database, artifact, network, and maintenance effort. If the suite runs across four runners in parallel for 8 minutes, wall-clock time remains 8 minutes while total runner time may be close to 32 minutes. Always use the billing model your CI platform actually applies.

For shared services, usage-based allocation may be approximate. Note clearly whether a figure is a direct measurement or a proportional estimate to avoid comparing numbers derived by different methods.

## 11. Measuring Maintenance Cost and Instability Cost

A test can be cheap to run yet expensive to maintain. Track:

- How often the test needs updates after product changes.
- Investigation time per failure.
- Number of retries and quarantine events.
- Time spent updating fixtures, mocks, test data, and environments.
- Escaped defects due to missing or unreliable tests.
- Owner time dedicated to test care per cycle.

An estimation model can be used:

\[
\text{Total cost} = \text{Execution cost} + \text{Service/storage cost} + \text{Maintenance cost}
\]

Maintenance cost can be estimated using engineering hours multiplied by an internal rate or converted to effort points according to organizational standards. Do not mix monetary costs with labor hours without stating the conversion method.

Flaky tests add costs from retries, false-alarm investigations, and eroded pipeline trust. Measure retry-pass rate, test-caused incidents, triage time, and quarantine age separately. Never use the final pass rate as the sole metric because retries can make an unstable suite appear healthier than it is.

## 12. Weighing Cost Against Protective Value

High cost does not automatically mean a test should be deleted. An expensive end-to-end test may protect a critical payment flow; a cheap unit test that duplicates another may add little value. Decisions must weigh both covered risk and detection capability.

| Protective value | Low cost | High cost |
|---|---|---|
| High | Keep and include in appropriate gate; prioritize maintenance | Optimize or adjust layer while preserving evidence for critical flows |
| Medium | Maintain if detection value is clear | Consider reducing frequency, trimming setup, or shifting test layer |
| Low/duplicate | Consolidate or remove after review | Prioritize replacing with cheaper tests or removing with justification |

Assess value based on requirements, risk coverage, defect history, test independence, and fault-detection ability. Do not rely on code coverage as the sole yardstick. A test can execute many lines of code without meaningful assertions; conversely, a brief contract test can safeguard a critical boundary.

## 13. Example of a Test Catalog Entry

An illustrative record in YAML format:

```yaml
test_id: payments.refund.idempotent_webhook
name: Duplicate refund webhook is processed once
module_id: payments
suite_id: payment-regression
source_path: tests/payments/refund-webhook.spec.ts

classification:
  primary_purpose: business_regression
  secondary_purposes: [data_integrity, resilience]
  test_level: integration
  risk_covered: duplicate webhook must not create duplicate refunds

ownership:
  primary_owner: qa-payments-owner
  owning_team: payments
  backup_owner: qa-platform-backup
  component_owner: payments-service-owner

execution:
  triggers: [pull_request_when_payments_changes, main, nightly]
  required_environments: [linux-node22-postgres16]
  dependencies: [postgres, message-broker, payment-sandbox-stub]
  parallel_safe: true
  data_strategy: isolated_order_per_run

cost:
  duration_p50_seconds: 18
  duration_p95_seconds: 31
  runs_per_month: 180
  runner_class: medium
  estimated_runner_minutes_per_month: 54
  maintenance_effort: medium

reliability:
  first_pass_rate_30d: 0.99
  retry_pass_count_30d: 1
  quarantine_status: QUARANTINED

references:
  requirement: PAY-REQ-142
  runbook: docs/testing/payments.md
  report_dashboard: internal-test-dashboard/payments
  defect_refs: [QA-1842]

lifecycle:
  status: active
  last_reviewed: 2026-12-01
  review_due: 2027-01-01
```

This is a structural example, not a mandatory schema. `estimated_runner_minutes_per_month` must be calculated from real data with consistent rules on whether setup/teardown is included. `quarantine_status` in this example shows that status must be tracked explicitly; if a test is quarantined, the quarantine management manifest must provide full owner, reason, deadline, mitigation, and exit criteria.

## 14. Building the Catalog Incrementally

You do not need to halt development to catalog an entire repository at once. Roll out in phases:

1. **Define scope:** choose modules or pipelines with high cost, high risk, or large test counts.
2. **Discover tests:** scan frameworks, test files, annotations, tags, CI jobs, and reports to generate an initial list.
3. **Standardize identifiers:** assign stable test IDs, modules, suites, and source paths.
4. **Classify purpose/layer:** document the protected risk and execution approach.
5. **Assign ownership:** identify primary owner, owning team, and backup.
6. **Collect execution data:** pull triggers, environments, dependencies, duration, frequency, retries, and failure history.
7. **Estimate costs:** use runner usage, service usage, storage, and maintenance effort.
8. **Review catalog quality:** check missing fields, inactive owners, duplicate tests, or conflicting metadata.
9. **Integrate into workflow:** require catalog updates when adding, modifying, moving, or deleting tests.
10. **Monitor and improve:** review periodically against cost, risk, reliability, and product changes.

Automated sources can extract paths, durations, statuses, and schedules; purpose, risk, owner, and protective value typically require team confirmation. Never infer the owner solely from the most recent committer, who may have made only an incidental edit.

## 15. Maintaining Metadata Quality

A catalog is useful only while its data remains accurate. Enforce validation rules for required fields and review regularly:

- `test_id` must be unique and stable.
- `primary_purpose`, `test_level`, and `module_id` must belong to the agreed taxonomy.
- Active tests must have an owner and a valid source path.
- Tests in release gates must declare triggers and required environments.
- Tests with external dependencies must describe provisioning and failure-handling behavior.
- Quarantined tests must link to a quarantine manifest with deadline and approval.
- Costs must specify units, measurement period, and data source.
- Aging metadata must carry a review date or trigger a stale warning.

When a test is renamed or moved, update the catalog in the same pull request. When an owner switches teams, hand over both runbooks and open tickets. When a test is removed, record a retired status and replacement test if any; never let an ID vanish from history without a trace.

## 16. Review Workflow for New and Modified Tests

Every new test or significant test modification should update the catalog alongside source code. Reviews can ask:

- Which requirement or risk does the test protect?
- Why was this test layer chosen over others?
- Is the test independent, deterministic, and safe for parallel execution?
- Are dependencies, data, seeds, and cleanup documented?
- Which pipelines and environments run the test?
- Who are the owner and backup owner?
- What are the expected duration and resource costs?
- Where are reports and evidence stored?
- What conditions would trigger reviewing or retiring this test?

Not every unit test needs a detailed cost analysis. Metadata depth can scale with risk: critical, slow, flaky, multi-service, or release-gate tests require fuller detail.

## 17. Using the Catalog to Optimize the Test Suite

With catalog data in hand, the team can uncover opportunities:

- **Duplicate tests:** multiple tests verifying the same behavior at the same layer without meaningfully increasing coverage.
- **Overly expensive tests:** abnormally high p95 duration, runner time, or service cost.
- **Unstable tests:** retry-passes, flaky histories, or prolonged quarantines.
- **Unowned tests:** unclear who handles failures.
- **Tests without clear purpose:** unlinked to requirements/risks or no longer matching current behavior.
- **Coverage gaps:** critical risks lacking tests or tested only at an unsuitable layer.
- **Misaligned schedules:** long tests running on every pull request when nightly suffices, or critical tests running too infrequently.

Optimizations may include merging duplicates, shifting checks down to cheaper layers, splitting suites, improving fixtures, isolating data, caching judiciously, replacing unnecessary dependencies with stubs at appropriate layers, or adjusting run cadence. Never drop a test purely for being slow before evaluating the risk it protects.

## 18. Deciding to Keep, Fix, Shift Layer, or Retire

The catalog supports evidence-based lifecycle decisions:

| Decision | When appropriate | Required documentation |
|---|---|---|
| Keep | Test is valuable, stable, and reasonably priced | Owner, purpose, triggers, and review date |
| Fix/stabilize | Test is flaky, order-dependent, or shares mutable data | Root cause, defect, exit criteria, and post-fix evidence |
| Optimize | Test has high setup, runtime, or resource usage | Before/after baselines ensuring no coverage drop |
| Shift layer | Test verifies behavior at an overly expensive or brittle layer | Rationale, replacement test, and risk scope |
| Replace | Another test is clearer or more stable | Mapping from old to new test and equivalence evidence |
| Retire | Requirement removed, feature deprecated, or test no longer valuable | Owner approval, linked requirement change, and retirement date |

Before retiring a test, verify it is no longer a mandatory gate, is not the sole evidence for a requirement or security control, and is not invoked indirectly by another job. Deleting a test alters protective scope and warrants commensurate review.

## 19. Catalog Management Metrics

Dashboards should track both metadata quality and test quality:

| Metric | Meaning | Management question |
|---|---|---|
| Catalog completeness | Proportion of entries with all required fields | Are any tests missing owners, purposes, or triggers? |
| Owner coverage | Proportion of active tests with valid primary and backup owners | Who handles failures or covers owner absences? |
| Purpose coverage | Proportion of critical risks/requirements with linked tests | Where are the testing gaps? |
| Execution cost | Runner/service/storage cost by suite or module | Which suite consumes the most resources? |
| Maintenance effort | Time spent tending and triaging tests | Which tests cost more to maintain than they are worth? |
| First-pass rate | Proportion of executions passing on first attempt | Is the suite's signal trustworthy? |
| Retry/quarantine rate | Proportion of tests needing retry or isolation | Are flaky tests accumulating? |
| p50/p95 duration | Typical duration and tail latency | Which jobs are slowing the pipeline? |
| Stale metadata | Entries overdue for review or with broken references | Does the catalog still reflect reality? |
| Retired/replaced traceability | Proportion of retired tests linked to replacements or rationale | Has requirement protection history been lost? |

Do not optimize any metric in isolation. Raising first-pass rate by dropping hard tests can hurt coverage; cutting runner cost by moving all tests to nightly can delay defect detection. Interpret numbers alongside purpose, risk, and detection quality.

## 20. Example of Maintenance Planning from a Catalog

Suppose the Payments module has 420 tests: 260 unit, 80 component/integration, 55 contract, and 25 end-to-end. The catalog shows 18 tests lack backup owners, 12 have high p95 duration, 9 had retry-passes in the last 30 days, and 4 are quarantined.

The team can prioritize in order:

1. Review the 4 quarantined tests to confirm owners, deadlines, mitigations, and release-gate impact.
2. Assign backup owners to the 18 tests, prioritizing payment and transaction-data tests.
3. Analyze the 9 retry-pass tests by run, environment, and dependency to diagnose flaky behavior.
4. Profile the 12 slow tests across setup, service waits, and execution time; optimize high-cost, low-detection items.
5. Compare coverage against the risk register to uncover critical payment flows lacking suitable tests.
6. Update the catalog and re-establish baselines after each change.

These numbers are examples only. Teams should not prioritize solely by duration or failure count; consider criticality, defect-detection capability, and the risk of removing a check.

## 21. Checklist for Building and Maintaining a Test Catalog

- [ ] Every test or test group has a stable identifier and source path.
- [ ] Primary purpose, secondary purposes, and risk/requirement are explicitly recorded.
- [ ] Test level and execution approach are classified separately from purpose.
- [ ] Valid primary owner, owning team, and backup owner are assigned.
- [ ] Triggers, pipelines, environments, and non-applicable conditions are described.
- [ ] Dependencies, data, seeds, isolation, and cleanup are documented as needed.
- [ ] p50/p95 duration, run frequency, and cost data sources are present.
- [ ] Retries, flaky history, quarantine status, and reports are linked.
- [ ] Cost units, measurement periods, and estimation methods are clearly stated.
- [ ] New tests or major changes update the catalog in the same review.
- [ ] Required metadata is validated automatically and stale items trigger warnings.
- [ ] A review cadence exists aligned with risk and cost.
- [ ] Decisions to keep, fix, optimize, shift layer, replace, or retire have supporting evidence.
- [ ] Retired tests retain history and links to changes or replacement tests.

A test catalog turns a test suite from an unwieldy collection of files into an asset with visible purpose, ownership, and cost. When every test is linked to the risk it protects, its responsible owner, its execution conditions, and operational metrics, teams can pick the right tests for each pipeline, resolve failures faster, and invest maintenance where it delivers the highest value.
