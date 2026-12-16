# Running neighboring tests to detect side effects

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, after fixing a defect or modifying a component, the team needs to verify both direct behavior and areas that may be indirectly affected. A unit test for the modified function might pass while the change still breaks callers, API consumers, shared data, business flows, or deployment configurations. Therefore, beyond tests targeting the exact change, it is necessary to run **neighboring tests** to detect side effects before completing verification and regression.

Neighboring tests are a set of tests selected based on dependency relationships with the modified component. "Neighboring" does not simply mean files sitting next to each other in a directory or tests with similar names. A test in a different module can still be very close behaviorally if it calls the same API, shares a schema, consumes the same event, or relies on the same business rule.

The goal is to expand verification scope with justification: broad enough to catch propagating impacts, focused enough for fast feedback, and transparent enough that others understand why each test was chosen.

## 1. Why aren't direct tests enough?

A change often traverses multiple layers. For example, changing tax rounding in a shared function can affect checkout, invoicing, refunds, revenue reports, and partner APIs. Unit tests on the tax calculation function only verify output within a narrow scope; they do not prove every caller handles the new result properly.

Side effects can appear in several forms:

- **Caller impact:** changes to data types, return values, exceptions, or call order cause failures in calling components.
- **Contract impact:** API, event, schema, or file format changes make consumers incompatible.
- **Data impact:** migrations, constraints, defaults, or write logic break queries, reports, or legacy data.
- **State impact:** caches, sessions, transactions, fixtures, or global state mutate unexpectedly.
- **Business flow impact:** a shared step alters conditions or ordering of another workflow.
- **Environment impact:** configurations, permissions, feature flags, runtimes, or dependencies behave differently on a platform.
- **Operational impact:** load, connection counts, response times, or concurrency capability change.

A passing direct test only shows that the scenario covered by that test succeeds. To evaluate impact, you must find relationships that can propagate the change elsewhere and select tests verifying those relationships.

## 2. What does "neighboring" mean in testing?

Neighbors can be identified through multiple relationship types. One test can belong to multiple categories simultaneously.

| Neighbor relationship | Example | Tests to consider |
|---|---|---|
| Call relationship | `calculateTax()` is called by checkout and invoice | Caller unit tests, component tests, and invoice creation flows |
| Data relationship | Two modules read/write the same `orders` table | Repository tests, migration tests, related queries and reports |
| Contract relationship | Service emits `OrderPaid` event consumed by multiple listeners | Contract tests, consumer tests, and event integration tests |
| Business relationship | Order state change affects refunds and fulfillment | State transition tests, permissions, and downstream business flows |
| Configuration relationship | Two jobs share a feature flag or environment variable | Config validation and tests across relevant flag values |
| Resource relationship | Multiple tests share a queue, cache, account, or connection pool | Data isolation, concurrency, and cleanup tests |
| Platform relationship | A library depends on filesystem or runtime | Tests across supported OS/runtime/browser targets |
| Deployment relationship | Migration or artifact used by multiple services | Deployment smoke tests, backward compatibility, and rollback tests |

Scope should not be restricted by folder structure. Repositories may organize code by technical layer while business relationships cut across modules. Dependency diagrams, API catalogs, schema ownership, event catalogs, test coverage, and defect history all help locate neighboring areas.

## 3. Start from the change and identify the impact zone

Before selecting tests, write a brief change summary:

1. Which components, files, APIs, schemas, or configs changed?
2. How do before and after behaviors differ?
3. Which components call, read, write, emit, or consume the changed output?
4. Which business rules, permissions, states, or data are involved?
5. Which environments and configurations could make behavior differ?
6. Under what conditions did the prior bug occur and which test reproduced it?

Git tools help produce an initial candidate list:

```bash
# View changed files and change types in commits
git diff --name-status <base>...HEAD

# View overview of change scope
git diff --stat <base>...HEAD

# Find related files in history
git log --oneline --follow -- path/to/changed-file

# View diff content for a specific component
git diff <base>...HEAD -- src/module-a/
```

Then trace execution paths: from tests to APIs, services, repositories, databases, or external dependencies. Search both downstream calls and upstream impact. A schema change can impact every consumer reading that schema, even if the consumer never directly calls the modified code.

### 3.1. Distinguishing direct scope and neighboring scope

- **Direct tests:** verify the newly modified logic or component, typically the closest unit/component tests.
- **Tier-1 neighboring tests:** verify direct callers, callees, consumers, or dependent data.
- **Tier-2 neighboring tests:** verify related business flows and modules through one or more intermediate components.
- **Broader regression tests:** verify critical product flows and catch unexpected impacts.

This hierarchy is a way to organize scope, not a rigid rule. For broad-impact contract or migration changes, many consumers may be considered Tier 1. For purely internal changes, only a few direct callers may need to run first.

## 4. Mapping changes to related tests

An impact matrix helps explain why tests were selected. Example for changing a shared tax calculation function:

| Changed component | Dependency relationship | Direct/neighboring tests to run |
|---|---|---|
| `calculateTax()` | Modified calculation function | Unit tests for tax brackets, rounding, exemptions, and currency |
| Checkout service | Calls tax function | Tests for totals, discounts, shipping, and order confirmation |
| Invoice service | Uses tax result to generate invoices | Tests for tax lines, totals, formatting, and invoice persistence |
| Refund service | Uses collected tax amount to calculate refunds | Tests for partial refunds, full refunds, and multi-tax-rate orders |
| Reporting job | Aggregates revenue and taxes | Tests for daily/periodic reconciliation and report queries |
| API consumer | Receives tax field in response | Contract tests and consumer compatibility tests |

The matrix should also note reasons for omitting a test group if there is risk of missing something. For example, if revenue reports do not invoke the new tax function but read persisted records, the team might only run tests confirming format and data consistency instead of the full reporting suite. That decision must rest on actual dependencies.

This map can be saved in the pull request or test plan so reviewers see the verified scope. When the dependency graph changes, update the mapping rather than keeping a stale static test list.

## 5. Selecting tests by risk and detection capability

Not all neighboring tests carry the same cost and value. Prioritize based on:

- Proximity to the modified component.
- Criticality of the functionality and data.
- Dependency complexity and consumer count.
- Defect history in that area.
- Bug detection capability of existing tests.
- Execution cost and test stability.
- Committed supported environment scope.

A typically useful execution order:

1. Defect reproduction tests and direct tests for the changed part.
2. Unit/component tests of closest callers and dependencies.
3. Related contract, repository, migration, or integration tests.
4. Neighboring tests along business flows and shared data.
5. Tests on risky environments or configurations.
6. Broader regression sets per branch and release policy.

This ordering surfaces failures early, though it does not mandate waiting for each group to finish if independent groups can run in parallel. The condition is that the pipeline aggregates all results and does not skip a mandatory group when another fails.

## 6. Layers of neighboring checks

### 6.1. Unit and component tests

Unit tests verify local rules of the modified function or class. Expand to component tests when you need to verify how the component collaborates with controlled dependencies.

Checks should cover:

- Normal, boundary, empty, null, and invalid data.
- Exceptions, error codes, and how callers handle errors.
- Default values, operation ordering, and side effects.
- Data types, numeric precision, timezone, or encoding if relevant.
- Internal contracts between classes or modules.

Unit tests run fast and pinpoint bugs well. However, excessive mocking can prevent tests from catching changed real contracts. For dependencies meaningful to the impact, add component or integration tests.

### 6.2. Contract and API consumer tests

When changing requests/responses, schemas, events, or error codes, run producer and consumer contract tests. Also test backward compatibility if consumers can deploy slower than producers.

Commonly missed cases:

- Renamed fields, changed types, or fields switched from required to optional.
- New enum values that old consumers do not handle.
- Changed error codes or event ordering.
- Altered pagination, sorting, or filtering rules.
- Consumers relying on default fields or data ordering.

A passing API provider test does not prove all consumers handle the new response properly. Pick critical consumers and run corresponding contract/integration tests.

### 6.3. Data, repository, and migration tests

Changes to schemas, indexes, constraints, defaults, migrations, or repositories require checking:

- Reading/writing new records and legacy data.
- Nullability, unique constraints, foreign keys, and cascades.
- Transactions, rollbacks, and integrity on mid-operation failures.
- Queries used by other modules.
- Migrations on already-populated databases, not just empty databases.
- Compatibility between old application versions and new schemas during rollouts if architecture requires it.

For risky migrations, test against representative synthetic data snapshots and verify both the upgrade path and rollback or forward-fix capability per system policy.

### 6.4. Workflow and end-to-end tests

A small change in a shared component can affect long workflows. Select workflows passing through the changed part plus adjacent workflows that may share state.

For example, changing order state transitions requires checking not only transitions to `PAID`, but also fulfillment, invoicing, notifications, refunds, and reporting flows. Prioritize critical business flows and boundary branches like cancellations, payment failures, or webhook retries.

There is no need to run the entire end-to-end suite for every small change. Select flows with clear links to the change and add broader regression per risk level.

### 6.5. Environment and configuration tests

If the change involves runtime, filesystem, permissions, browsers, feature flags, or container images, run neighboring tests on affected environments. Record actual versions rather than relying solely on job names.

A path change may require Linux/Windows; a UI change may require relevant browser engines; a runtime change requires the supported version matrix. Select tests based on change characteristics rather than mechanically multiplying every test across every environment.

## 7. Considering side effects from shared data and state

Side effects are often invisible in isolated tests but surface when run with a suite. Before executing, identify resources shared by neighboring tests:

- Database rows, schemas, tenants, and ID sequences.
- Cache keys, sessions, accounts, and feature flags.
- Temp files, output directories, and network ports.
- Queues, topics, buckets, and message consumers.
- Clocks, random seeds, and global state.
- Mock servers, test accounts, and sandbox services.

Each test should create and clean up state within its own owned scope. When multiple tests share resources, assign isolated namespaces per run/shard or use explicit synchronization. Cleanup must run even if assertions fail, time out, or jobs are cancelled.

Run neighboring tests in two ways when appropriate: individually to verify local behavior, and in groups to catch ordering dependencies and contention. If a test passes alone but fails in a group, inspect shared data, mutable fixtures, test ordering, and concurrency before increasing timeouts.

## 8. Designing a staged execution strategy

An effective workflow can be split into three rounds:

| Round | Scope | Goal | Typical execution time |
|---|---|---|---|
| Round 1: direct | Defect reproduction tests, unit/component tests of changed part | Confirm change meets goal and old bug is fixed | During development and every pull request |
| Round 2: neighboring | Callers/consumers, contracts, data, integrations, and related workflows | Detect side effects in near dependencies | Pre-merge or after Round 1 passes |
| Round 3: broad regression | Critical flows, mandatory environments, full regression per policy | Check distant impacts and protect releases | Main branch, scheduled, or pre-release |

```mermaid
flowchart TD
    A[Change or fix] --> B[Identify dependencies and impact zone]
    B --> C[Select direct tests]
    C --> D{Direct round passed?}
    D -->|No| E[Investigate and revise change]
    E --> C
    D -->|Yes| F[Select neighboring tests by risk]
    F --> G[Run callers, contracts, data, and workflows]
    G --> H{Side effects found?}
    H -->|Yes| I[Isolate relationship and log defect/regression]
    I --> E
    H -->|No| J[Run broad regression per policy]
    J --> K[Evaluate quality gates and save evidence]
```

Round 3 can trigger concurrently with some Round 2 tests if infrastructure allows. The diagram illustrates decision order and quality conditions, not a mandate that pipelines run every job sequentially.

## 9. Example: fixing order state logic

Suppose a defect allows already-paid orders to transition to `CANCELLED` when a delayed webhook arrives. The team fixes the transition guard in `OrderStateService`.

Verification scope should include:

| Scope | Neighboring scenario | Reason |
|---|---|---|
| Direct | `PAID` order cannot transition to `CANCELLED` on request | Reproduces exact defect |
| Direct | Other valid state transitions still work | Avoids over-restricting state transitions |
| Caller | Checkout completes payment | Verifies caller still produces the right state |
| Consumer | Duplicate or out-of-order webhooks | Verifies idempotency and late event handling |
| Workflow | Post-payment refund and fulfillment | Verifies business flows using order state |
| Data | State history records and transactions | Ensures audit/history is not corrupted |
| Concurrency | Two concurrent webhooks updating the same order | Detects race conditions |
| Regression | Cancelling unpaid orders and failed payments | Ensures other business branches are unaffected |

Running only the "paid orders cannot be cancelled" test is insufficient. If fixed by rejecting all cancel requests, the defect test passes while unpaid order cancellation breaks. Neighboring tests verify valid branches alongside the modified guard.

## 10. Example: changing a field in an API response

Suppose the `/orders/{id}` API changes the `total` field from an integer in minor units to an object containing `amount` and `currency`. Beyond API provider tests, identify consumers:

- Web frontend displaying the total.
- Mobile app using the response to confirm orders.
- Notification service generating email content.
- Reporting job reading data for reconciliation.
- Partner consumers calling the API through supported versions.

Verify provider schemas, contracts of key consumers, varying currencies, null/zero values, formatting, and compatibility during rollout. If the producer deploys before consumers, verify versioning strategy or a dual-format transition phase.

## 11. Using dependency graphs and coverage data to auto-select tests

In large repositories, manual test selection per change is slow and error-prone. A graph can be maintained containing:

- Nodes: source files, packages, services, APIs, schemas, events, and tests.
- Edges: calls, imports, data read/write, event publish/consume, co-deployed artifacts, or shared resources.
- Metadata: owner, criticality, duration, environment, failure history, and last run.

When a change arrives, the system can query related tests using the dependency graph and actual coverage. Coverage data shows which tests executed changed code; the dependency graph supplements contract and data relationships that line coverage may miss.

An automated test selection strategy requires these principles:

1. Include direct tests and known related consumers/callers.
2. Expand by depth or risk, not merely file count.
3. Retain mandatory tests for critical flows even if absent from recent coverage.
4. If metadata is missing or the dependency graph is incomplete, expand scope or run the full suite per policy.
5. Record why each test was selected or excluded from scope.
6. Periodically audit selection accuracy by comparing against full regression.

Do not treat impact analysis output as proof that every unselected test is unaffected. It is a controlled scope-reduction tool that must be calibrated with defect history and full-suite results.

## 12. Measuring neighboring test quality

Evaluate the strategy by more than runtime. Useful metrics include:

| Metric | Meaning | Usage |
|---|---|---|
| Impacted test coverage | Proportion of related tests executed within planned scope | Spot dependent areas lacking tests |
| Defect detection rate | Defects caught by neighboring tests over time | Assess detection value of the test group |
| Escaped defects | Defects slipping past neighboring rounds and found later | Locate gaps in impact mapping or test data |
| False selection | Tests selected that were unrelated per verified dependencies | Optimize runtime and mapping quality |
| Missed impact | Impacted components omitted by test selection | Update dependency graph and selection rules |
| Execution duration | Per-round runtime and total feedback latency | Balance speed against coverage |
| Flaky rate | Rate of unstable neighboring tests | Prevent noise from eroding gate trust |

Metrics must be interpreted together. A low selection rate is not good if defects escape; fast execution has no value if critical consumers are skipped. When defects appear in full regression or production, trace back which neighboring test could have caught it and why it did not run or failed to detect it.

## 13. Managing results and evidence

Each test round must generate a report traceable to the same change:

- Commit SHA, pull request, build/artifact ID, and run ID.
- List of changed files/components and identified impact zone.
- Selected tests, selection reasons, unexecuted tests, and exclusion reasons.
- Environment, shard, worker, seed, data, and configuration.
- Per-test outcomes, expected/actual, retries, and duration.
- Logs, traces, screenshots, reports, and linked defects.
- Quality gates per round and overall status.

Preserve first-attempt results and all retries. If a test passes on retry, flag it separately so reviewers know it failed on the first attempt. A skipped or quarantined test must not count as a pass. If a mandatory shard or environment lacks a report, overall status must reflect incomplete.

## 14. Handling neighboring test failures

When direct tests pass but a neighboring test fails, do not immediately revert the change. First determine:

1. Did the neighboring test pass on the baseline?
2. Does the failure reproduce on the commit before the change?
3. Do tests share data, fixtures, resources, or services?
4. Did the change alter a contract or consumer assumption?
5. Does the failure only occur in one environment or during parallel runs?
6. Were there concurrent changes in dependencies or configurations?

Classify failures into product defects, test bugs, data/environment issues, infrastructure issues, or flaky tests based on evidence. If the neighboring test already failed on the baseline, record it as a pre-existing failure and evaluate separately; do not automatically blame the new change. If a new failure appeared, file a defect and add a reproduction test at the appropriate layer.

Do not lower quality gates just because the neighboring test sits outside the modified module. If the dependency relationship is verified, that failure may be a genuine side effect requiring resolution before accepting the change.

## 15. Common mistakes

- Running only tests for the modified file without finding callers or consumers.
- Selecting tests by folder structure instead of dependencies and data flows.
- Testing only happy paths while ignoring errors, boundary states, permissions, and legacy data.
- Using mocks that prevent real contracts between two components from being checked.
- Running tests individually without running them as a group, missing shared-state or ordering bugs.
- Relying on line coverage as the sole source for test selection.
- Ignoring platform-specific environments because local runs passed.
- Counting retry-passes or skipped tests as clean passes.
- Failing to record why tests were selected or excluded from scope.
- Failing to compare neighboring test results against full regression to uncover selection gaps.

## 16. Neighboring test checklist

- [ ] Exact change and before/after behavior identified.
- [ ] Related callers, consumers, dependencies, data, and contracts listed.
- [ ] Direct, Tier-1/Tier-2 neighboring, and broad regression tests distinguished.
- [ ] Tests selected by risk, criticality, and detection capability.
- [ ] Unit/component, contract, data/integration, or workflow tests included as appropriate.
- [ ] Related boundary branches, errors, states, and permissions checked.
- [ ] Data, fixtures, caches, queues, accounts, and resources isolated or synchronized.
- [ ] Tests run both individually and in groups when needed to detect order/concurrency dependencies.
- [ ] Required environments and related configurations verified.
- [ ] Reports preserve commit, run ID, test list, selection reasons, outcomes, and artifacts.
- [ ] Retries, skips, quarantines, and infra errors classified separately.
- [ ] Neighboring failures compared against baseline and properly classified.
- [ ] Quality gates evaluate direct tests, neighboring tests, and mandatory scope.
- [ ] Plans exist for full regression or supplemental checks based on release risk.
- [ ] Results used to update dependency maps and regression suites.

Running neighboring tests catches side effects that direct tests do not cover. When scope is derived from dependency relationships, tests are chosen by risk, data and state are isolated, and results are traceable across rounds, teams can verify changes with higher confidence while keeping execution time under control.