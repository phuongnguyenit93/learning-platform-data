# Integrating Tests into Feedback When Source Code Changes

> **Learning Objectives:** After this lesson, learners can (1) describe the testing feedback loop from editing code locally to accepting a change for release; (2) select appropriate checks for the local edit loop, pre-commit, pull requests, integration CI, staging, and release; (3) distinguish smoke tests from unit, integration, and end-to-end tests; (4) design dependency- and mapping-based affected-test selection with safe fallbacks; (5) use caching and parallelism to shorten pipelines without skewing results; (6) handle flaky tests without hiding the first failure; (7) measure feedback latency and locate bottlenecks; (8) build release gates grounded in risk, evidence quality, and mandatory check statuses; and (9) read, design, and improve a real-world pipeline.

This lesson belongs to the **Tools and Integration** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing *error – defect – failure*, *verification – validation*, and test levels and types through test case design, data and environment preparation, choosing manual vs. automated testing, defect reporting, and risk-based coverage evaluation. This lesson focuses on placing tests at the right moments when source code changes so the team receives fast, trustworthy, actionable evidence before defects travel further.

## 1. Test Feedback as Part of the Development Loop

When a developer edits a single line of code, that change can affect the function or module being modified, dependent packages, API or event contracts, database schemas, integrated services, user workflows, build configs, and deployments.

If testing happens only at the end of a cycle, defects can accumulate across many commits. Investigating which change broke things becomes harder and costlier.

**Fast feedback** means organizing checks to deliver early results after a change, with suitable scope and clear enough information for the author to know the next step. Fast feedback does not mean every test must run instantaneously or that slow checks are skipped. It means ordering evidence usefully: catch cheap, easy-to-localize failures first, then expand toward costlier boundaries and workflows.

### 1.1. A Typical Feedback Loop

~~~text
Edit code
  |
  v
Run relevant tests locally
  |
  v
Pre-commit checks
  |
  v
Push branch / open pull request
  |
  v
CI: static checks + build + unit + affected tests
  |
  v
Integration CI: contract + integration
  |
  v
Deploy to test environment
  |
  v
Smoke + selected E2E
  |
  v
Release gate / approval
~~~

Independent steps can run in parallel. Some tests may run in separate pipelines or on schedules. This diagram is a reference model; each team must position checks according to its architecture, risks, and target response times.

### 1.2. Why Early Detection Matters

A bug in a discount calculation function can be caught by a unit test seconds after editing. If caught only after deploying to staging, the team might have to wait for build and deployment, set up accounts and data, inspect logs across multiple services, isolate the offending commit, re-run long workflows, fix the bug, and wait for the pipeline again.

Early detection keeps the change context fresh in the author's mind, narrows the search space, and shortens remediation time.

However, not every bug is catchable at the unit level. Transaction bugs, schema compatibility breaks, or deployment wiring issues require checking at the right boundaries. Fast feedback needs multiple layers, not just one suite of fast unit tests.

## 2. Distinguishing When Tests Run from Test Types

A common misconception treats smoke, unit, integration, and E2E as four levels of the same kind. In reality, those two groups describe different dimensions.

- **Unit / integration / E2E** describe the scope or boundary being checked.
- **Smoke / regression / acceptance / performance** describe the objective or nature of a test collection.

For example:
- A smoke test might call a health endpoint via an API.
- A smoke test might be a short E2E journey verifying users can log in.
- An integration regression suite might test repositories and brokers.
- An E2E test can also be a regression test if it guards an existing workflow.

### 2.1. Unit Tests

Unit tests check logic in a small scope, usually without starting external systems. They suit frequent execution in the local loop and fast CI.

Examples:
- free-shipping eligibility rules;
- access permissions;
- state transitions;
- validation;
- boundary input handling;
- arithmetic and rounding.

Unit tests generally run fast, localize failures easily, and operate on controlled data. However, they do not prove a real database executes queries properly, a message broker delivers messages reliably, HTTP serialization matches contracts, or deployment configs are valid. Test doubles can diverge from real dependency behavior, and tests tightly coupled to private implementation details can hinder refactoring.

### 2.2. Integration Tests

Integration tests check collaboration between components or the semantics of real dependencies at boundaries.

Examples:
- repository with a database;
- transactions and rollbacks;
- serialization with a broker;
- HTTP adapters;
- cache invalidation;
- schema migrations;
- authentication middleware with a test identity provider.

Teams can run these in post-build CI using containers or managed integration environments. Integration tests catch boundary errors, yet are typically slower, require setup/cleanup, and can be affected by environment issues.

### 2.3. End-to-End Tests (E2E)

E2E tests verify workflows spanning multiple boundaries close to how the system is actually used. For instance: logging in, placing an order, paying via sandbox, receiving confirmation, and checking final state.

E2E provides evidence of end-to-end journeys, wiring, and deployment config. However, many dependencies and states make failures harder to pinpoint; data and accounts require management; tests easily flake due to timing, UI, or network issues; and maintenance costs are usually high. E2E tests should therefore be selective. Never repeat every business-rule combination through the UI.

### 2.4. Smoke Tests

A smoke test is a short suite verifying whether a system or deployment works at a basic level well enough to proceed with further testing.

Examples:
- the service starts;
- health/readiness endpoints report ready;
- test account login succeeds;
- the API reads a sample resource;
- a key workflow can start and complete.

Smoke tests do not prove full functional correctness. They act as an early filter catching severely broken builds or environments.

### 2.5. Choosing Tests by Objective and Timing

| Evidence type | Typically suitable timing | Objective |
|---|---|---|
| Format, lint, type check | Local, pre-commit, CI | Catch structural and style errors |
| Unit/component | Local, pre-commit, PR CI | Fast logic verification |
| Affected tests | PR CI | Focus on areas likely impacted |
| Contract | PR/CI boundary | Check interface compatibility |
| Integration | Integration CI/nightly | Check real dependencies and semantics |
| Smoke | Post-deploy or when environment ready | Confirm basic system operation |
| Selected E2E | Staging/pre-release | Verify critical workflows |
| Full regression | Nightly/pre-release or suitable schedule | Re-verify broad scope |
| Performance/resilience | Dedicated environment, pre-release or periodic | Check load and recovery |

Not every project needs every row. Select based on failure modes, risk, and operational capacity.

## 3. Local Edit Loop: Immediate Feedback While Editing Code

The local edit loop is the short cycle of editing, running checks, and reading results on a developer's machine.

A solid loop usually includes:
1. making a small-scoped change;
2. running relevant formatters or linters;
3. running targeted tests;
4. inspecting assertions and failures;
5. fixing the cause;
6. re-running targeted tests;
7. running a broader test group before committing.

### 3.1. Run Tests Close to the Edited Code

Suppose a developer modifies `calculateShippingFee`. A sensible order:
- run unit tests for that function;
- run all tests in the `pricing` package;
- run type checks/lint on the package;
- if a contract changed, run consumer/provider contract tests;
- before pushing, run the repository's fast verification set.

Avoid running the entire E2E suite after every edit to a pure function. That stretches the loop and discourages frequent checking.

### 3.2. Scoped Test Commands

Illustrative commands:

~~~bash
# Run a single test file or test case
npm test -- pricing/shipping-fee.test.ts

# Run the entire related package
npm test -- pricing/

# Run type check and lint
npm run typecheck
npm run lint
~~~

Exact syntax depends on the package manager and test runner. Standardize scripts in the repository so developers do not have to memorize disparate commands.

### 3.3. Local Test Selection Must Not Drop Mandatory Tests

Running a targeted test is great for speed, yet before committing you still need to run the team's minimal required set. When a change touches multiple packages or dependencies, running only the nearest test file can miss integration bugs.

### 3.4. Feedback Must Be Actionable

A local test runner should show:
- which test failed;
- expected and actual values;
- file/line or stack trace;
- relevant data or seed;
- execution duration;
- how to re-run that individual test.

A bare “suite failed” message does not tighten the loop. If tests need an environment or secrets, setup instructions must be clear and include dependency-readiness checks.

## 4. Pre-Commit: Fast Checks Before Creating a Commit

Pre-commit hooks run checks when a developer creates a commit. Their goal is to catch common errors before entering Git history and deliver fast local feedback.

### 4.1. What Belongs in Pre-Commit?

Usually suitable:
- formatters;
- linting on changed files;
- whitespace or conflict-marker checks;
- small type checks if fast enough;
- very fast unit tests or directly related tests;
- generated-file or schema-format checks;
- local secret scanning if configured.

Do not run full integration/E2E suites in pre-commit by default if they take minutes, need heavy environments, or rely on flaky networks.

### 4.2. Pre-Commit Does Not Replace CI

Hooks can be bypassed via Git flags, skipped on a new machine, run with tool versions different from CI, or lack CI credentials and dependencies. Therefore, CI must still run mandatory checks in a controlled environment. Pre-commit is an additional early-feedback layer.

### 4.3. Keep Hooks Short and Reliable

If pre-commit takes too long or breaks due to environment issues, developers tend to skip hooks. Do:
- run only on relevant files;
- cache dependencies sensibly;
- surface clear failure reasons;
- allow easy re-runs;
- manage tool versions;
- leave heavy checks to CI.

Never let hooks silently modify unrelated files or create unintended commits.

## 5. CI Stages: Expanding Evidence Across Stages

Continuous Integration (CI) automatically verifies changes when code is pushed or a pull request updates. A good pipeline splits into stages with clear objectives and run conditions.

### 5.1. Stage 1 – Source and Static Checks

May include:
- checking out the exact commit;
- format/lint checks;
- type checking;
- static analysis;
- dependency/license/security scans per policy;
- verifying generated code or schemas.

These checks generally do not require deploying the app. They catch bugs early and can run in parallel when independent.

### 5.2. Stage 2 – Build

Building confirms sources compile, packages resolve, artifacts build cleanly, generated assets/schemas are valid, and build configs are sound.

Build once per commit and reuse the same artifact across downstream stages whenever possible. Rebuilding with different configs in every stage can yield binaries that do not match what was tested.

### 5.3. Stage 3 – Unit and Component Tests

Run fast, stable, parallelizable tests:
- domain logic;
- validation;
- state transitions;
- component behavior;
- pure error mapping;
- boundary cases.

If the unit suite is large, split by package or shard. Ensure aggregated reporting remains intact and all mandatory shards complete.

### 5.4. Stage 4 – Affected Tests and Contract Tests

Affected-test selection picks tests likely impacted by the change. Contract tests verify compatibility between consumers and providers or schemas/events.

For example, changing an `OrderCreated` DTO can affect:
- producer serializers;
- consumer parsers;
- schema compatibility;
- event contract tests;
- some workflow integration tests.

Affected selection saves time, yet needs fallback mechanisms when dependency graphs are incomplete or changes are broad.

### 5.5. Stage 5 – Integration Tests

Start required dependencies:
- databases;
- brokers;
- caches;
- object storage emulators;
- service containers;
- provider stubs or sandboxes.

Run tests covering transactions, serialization, protocols, adapters, migrations, and side effects. Each test needs safe fixtures, namespaces, and cleanup.

### 5.6. Stage 6 – Test Environment Deploy and Smoke

After deploying the artifact:
- wait for readiness;
- verify config/version;
- run health/readiness checks;
- execute a few short API or UI journeys;
- inspect basic logs and metrics.

If smoke fails, halt downstream long suites depending on that environment and report diagnostic failures. Do not run hundreds of E2E tests against an unready deployment.

### 5.7. Stage 7 – Selected E2E and Broader Regression

Choose high-risk workflows:
- login and permissions;
- checkout/payment;
- booking;
- critical data operations;
- key migrations or integration flows.

Full regression or heavy suites can run nightly, pre-release, or when changes touch high-risk areas. Ensure results are reviewed before the corresponding release decision.

### 5.8. Stage 8 – Release Gate

The release gate aggregates mandatory check statuses:
- artifact built from the reviewed commit;
- required checks passed;
- critical tests not skipped;
- required security/policy checks met;
- smoke passed on the deployed artifact;
- critical defects resolved or explicitly risk-accepted;
- evidence and approvals recorded.

A green pipeline does not automatically mean a release is safe if critical tests never ran, were quarantined, or ran in an unrepresentative environment. Gates must distinguish “ran and passed,” “skipped,” “not applicable,” and “no result yet.”

## 6. Affected-Test Selection: Selecting Tests by Change Impact

In large repositories, running every suite on every change can be slow. Affected-test selection uses relationships across files, packages, modules, APIs, and tests to run the relevant subset.

### 6.1. Information Sources for Selection

Selection can rely on:
- changed files in the diff;
- package dependency graphs;
- import/call graphs;
- ownership or component mappings;
- API/schema/event contracts;
- test tags;
- historical test correlations;
- build graphs;
- service boundaries and deployment topologies.

Examples:
- modifying `calculateTax` → tax/pricing unit tests;
- modifying a repository query → repository integration tests;
- modifying an event schema → producer/consumer contract tests;
- modifying auth middleware → unit and API authorization tests, plus login smoke/E2E;
- modifying a shared library → tests across all dependent packages/services.

### 6.2. Selecting via Dependency Graph

At a high level:
1. collect changed files;
2. map files to modules/packages;
3. traverse direct and transitive dependents;
4. locate tests tied to affected modules and behaviors;
5. add contract/integration tests at affected boundaries;
6. execute the selected test set;
7. record selection rationale so reviewers understand coverage scope.

If the dependency graph is incomplete, affected selection can miss tests. When changes touch shared cores, build configs, common schemas, or unresolved graph edges, run a broader suite.

### 6.3. Unclear-Scope Changes Need Safe Fallbacks

Certain changes have wide blast radii:
- build scripts;
- dependency lockfiles;
- runtimes/toolchains;
- base images;
- global configuration;
- shared types;
- database migrations;
- authentication/authorization cores;
- test frameworks;
- generated schemas.

In these cases, narrow affected-test runs are insufficient. Fall back to the full relevant suite or an expanded pipeline per policy.

### 6.4. Affected Selection Does Not Permanently Drop Other Tests

Affected selection is a feedback optimization for a single change. Full regression, nightly suites, and release validation remain necessary to catch unmodeled dependencies.

Never let an unverified selection system become the sole excuse for skipping critical tests.

## 7. Caching: Cutting Redundant Work While Preserving Correctness

Caching stores reusable results or artifacts to shorten pipeline times. Caching helps for package dependencies, compiler/build outputs where supported by the build system, generated artifacts, immutable test fixtures, and container layers.

### 7.1. Cache Keys Must Reflect Inputs Affecting Outcomes

A cache key typically considers:
- OS/architecture;
- runtime/compiler version;
- package manager and lockfile;
- build configuration;
- source or dependency inputs;
- schema/tool versions when relevant.

If a key omits critical changes, pipelines can serve stale caches and produce wrong or irreproducible results.

Conceptual example:

~~~text
cache-key =
  OS
  + runtime-version
  + package-lock-hash
  + build-config-hash
~~~

This is an illustrative model, not syntax for a specific CI provider.

### 7.2. Distinguish Dependency Caches from Test Result Caches

- **Dependency cache:** stores downloaded packages to avoid re-downloading.
- **Build cache:** reuses build outputs when matching inputs remain unchanged.
- **Test result cache:** skips running tests if the system proves inputs and environment are equivalent.

Test result caching requires greater caution. If a test depends on clocks, networks, database state, environment variables, or external providers omitted from the cache key, skipping the test can hide failures.

### 7.3. Do Not Cache Mutable Shared State

Avoid sharing mutable databases across runs lacking distinct namespaces, queue state, session/tokens, output files writable by other tests, or time-dependent test results. Caches need explicit bounds, access controls, and invalidation strategies.

### 7.4. Cache Misses Must Be Safe

Caching is purely an optimization. On a cache miss, pipelines must still build and test cleanly from scratch. Never rely on caches as the sole source of an artifact without a recovery path.

## 8. Parallelism: Speeding Up Without Introducing Noise

Parallelism distributes independent tests or build tasks across multiple workers. It can slash runtimes, yet shared state or resources will make results unstable.

### 8.1. Prerequisites for Safe Parallel Execution

- data-independent tests;
- isolated fixture namespaces;
- owner-scoped cleanup;
- no shared file writes;
- no global config mutations;
- database/schema capacity for concurrency;
- bounded external quotas;
- order-independent tests;
- logs/artifacts tagged with worker and test IDs.

### 8.2. Parallelism Is Not Always Faster

Adding workers can saturate CPU, exhaust memory, deplete database connection pools, hit provider sandbox rate limits, increase startup overhead, and raise triage/artifact costs.

Measure runtime across worker counts, monitor p50/p95, resource utilization, and failure rates. Tune concurrency to your environment rather than maxing out worker counts.

### 8.3. Sharding

Sharding splits a suite into groups running across different workers. Dividing evenly by test count is simple, yet uneven test durations cause imbalanced shards.

You can use:
- historical durations;
- package groupings;
- duration-based bin packing;
- test tags;
- separating heavy tests from fast tests.

Avoid letting one slow shard stall the entire pipeline after every other shard finishes.

### 8.4. Data Isolation Under Parallelism

Namespace strategies:
- run ID / worker ID / test ID;
- isolated tenants;
- unique emails per run;
- freshly created resource IDs;
- namespace-scoped cleanup.

Never share one account or booking slot across workers if tests mutate its state.

## 9. Handling Flaky Tests in the Pipeline

Flaky tests erode trust in CI and create pressure to bypass gates. Manage them with evidence, not just retries.

### 9.1. Classify Failures Before Deciding

A failure can be:
- a product defect;
- a test defect;
- a data/setup issue;
- an environment/dependency issue;
- a timing/async issue;
- a requirement/oracle gap;
- unresolved.

Never automatically label every failure that vanishes on retry as a flaky test. A product race condition might simply trigger intermittently.

### 9.2. Bounded Retries Preserving the First Attempt

If a pipeline retries to gather extra evidence:
- preserve the first attempt's result;
- record the attempt count;
- save logs/traces from each attempt;
- never turn “passed on retry” into “first attempt passed”;
- never retry endlessly;
- distinguish test-runner retries from application retry logic.

For tests verifying idempotency, payments, or data integrity, the first failure may have left side effects. Reconcile state before retrying the scenario.

### 9.3. Quarantine with Owners and Deadlines

When a test causes severe noise:
- document the quarantine reason;
- classify the hypothesis;
- assign an owner;
- open a tracking issue;
- set a review deadline;
- note coverage risk introduced;
- keep an alternative check if possible.

Never let quarantine become permanent. Release gates must know which critical tests are quarantined.

### 9.4. Measure Flaky Rates with Clear Definitions

Track the rate of confirmed flaky tests across comparable runs. Do not lump intermittent product defects into the flake rate.

Also track:
- first-attempt failure rate;
- retry recovery rate;
- quarantine age;
- triage time;
- failures by runner/worker/region;
- disabled tests;
- escaped defects.

## 10. Feedback Latency: Measuring Time from Change to Actionable Result

**Feedback latency** is the time from submitting a change to the verification process until the developer receives sufficiently reliable, actionable results. Both start and end boundaries must be defined.

One measurement for pull requests:

\[
FeedbackLatency = T_{actionable\ result} - T_{change\ submitted}
\]

This breaks down into:
- queue/wait time;
- checkout/setup time;
- dependency restore;
- build time;
- test execution time;
- artifact upload;
- result aggregation;
- triage/notification time.

### 10.1. Track Both p50 and p95

Averages can hide abnormally slow runs. Track:
- p50: typical experience;
- p95: slow-tail experience;
- max or outliers for investigation;
- duration per stage.

For instance, an 8-minute p50 alongside a 35-minute p95 can indicate runner queues, cache misses, or unstable shards.

### 10.2. Do Not Optimize Latency by Dropping Critical Evidence

Good ways to cut time:
- run lint/type checks in parallel;
- accurate test selection;
- cache dependencies with accurate keys;
- balance shards;
- reduce redundant setup;
- push logic down to the appropriate test level;
- improve fixtures and cleanup;
- prune duplicate tests after review.

Dangerous ways to cut time:
- dropping critical integration tests;
- ignoring failures;
- increasing retries until runs eventually pass;
- quarantining indefinitely;
- running only “easy green” tests;
- caching test results without accounting for inputs/environment.

### 10.3. Feedback Timing Must Match the Decision

- Local feedback needs to be fast so developers keep moving.
- PR feedback needs to be fast enough that reviews and merges do not stall.
- Release validation can take longer yet must finish before release decisions.
- Performance/resilience checks can run in dedicated environments, provided results carry clear validity windows and scope.

## 11. Release Gates: Decisions Based on Evidence Status

A release gate is the set of mandatory conditions before an artifact is released or promoted between environments. Gates should reflect product risk and organizational requirements.

### 11.1. Common Gate Conditions

- artifact built from the reviewed commit;
- mandatory static/security checks pass;
- mandatory unit and affected tests pass;
- contract/integration tests for key boundaries pass;
- smoke tests on the deployment candidate pass;
- critical E2E journeys pass;
- migrations and rollback/forward strategies verified where applicable;
- no unresolved or unaccepted blocker defects;
- critical tests not skipped/quarantined without an approved decision;
- evidence, versions, and approvals recorded.

### 11.2. Distinguish Statuses

Gates must differentiate:
- **Passed:** ran and met criteria.
- **Failed:** ran and failed criteria.
- **Skipped:** did not run due to condition or policy.
- **Not applicable:** explicitly inapplicable, with rationale.
- **Blocked:** unable to run due to dependency or environment.
- **Quarantined:** temporarily excluded from the gate, with owner and expiry.

Never treat Skipped, Blocked, or Quarantined as Passed.

### 11.3. Risk-Based Exceptions

Exceptions may apply when tests do not apply to a change, external environments are disrupted, compensating controls exist, or an authorized owner accepts the risk. Exceptions must log scope, rationale, risk, compensating checks, approver, deadline, and recovery plan.

Never let pipelines automatically flip a critical failure to pass merely because a release is urgent.

## 12. Pipeline Example: Changing Checkout Rules

Suppose a developer modifies discount logic in a system comprising a Checkout API, Pricing module, PostgreSQL, Payment adapter, event broker, and web frontend.

### 12.1. Organizing Tests by Layer

| Suite | Contents | Timing |
|---|---|---|
| Local focused | Pricing unit and boundary tests | While editing |
| Pre-commit | Formatter, lint on changed files, fast package units | Before commit |
| PR fast CI | Static checks, build, unit suite | Every push |
| Affected | Pricing tests, Checkout API tests, consumer contracts | PR modifying pricing |
| Integration | PostgreSQL transactions, payment stub/sandbox, broker | Integration CI |
| Smoke | Health, Checkout API read, short test-account flow | After staging deploy |
| Selected E2E | Place order, apply coupon, sandbox payment, confirmation | Staging/pre-release |
| Full regression | Broad workflows, migrations, compatibility | Nightly/pre-release |

### 12.2. Illustrative Pipeline

~~~yaml
stages:
  - validate
  - build
  - fast-tests
  - affected-tests
  - integration
  - deploy-test
  - smoke
  - e2e
  - release-gate

validate:
  parallel:
    - format
    - lint
    - typecheck
    - static-analysis

build:
  needs: [validate]
  outputs:
    - checkout-artifact

fast-tests:
  needs: [build]
  parallel:
    - unit-pricing
    - unit-checkout
    - component-tests

affected-tests:
  needs: [build]
  inputs:
    - changed-files
    - dependency-graph
  fallback:
    - full-relevant-suite

integration:
  needs: [build, affected-tests]
  services:
    - postgres
    - broker
  tests:
    - repository
    - transaction
    - payment-adapter
    - event-contract

deploy-test:
  needs: [integration]
  artifact: checkout-artifact

smoke:
  needs: [deploy-test]
  tests:
    - readiness
    - checkout-api
    - short-critical-flow

e2e:
  needs: [smoke]
  tests:
    - checkout-with-coupon
    - payment-confirmation

release-gate:
  needs: [smoke, e2e]
  require:
    - required-checks-passed
    - no-unapproved-blocker
    - artifact-identity-matches
~~~

This is pseudoconfiguration illustrating stage ordering and dependencies, not runnable syntax for a specific CI provider. Real pipelines must also specify timeouts, runners, artifact retention, secrets, retry policies, and trigger rules for each stage.

### 12.3. Flow When a Test Fails

Example: a pricing unit test fails:
1. PR fast CI fails immediately.
2. Developer inspects expected/actual values and fixes the logic.
3. Re-runs focused tests locally.
4. Pushes a new commit.
5. CI re-runs required checks on the new commit.
6. If passing, integration and staging proceed.

Example: post-deploy smoke fails:
1. Preserve the artifact, deployment version, and health/logs/traces.
2. Halt E2E suites depending on the broken environment.
3. Classify as deployment/config/environment vs. product defect.
4. Fix and redeploy the candidate.
5. Re-run smoke tests.
6. Proceed to the release gate only with valid results.

### 12.4. Release Conditions

A release candidate can be accepted when:
- the artifact matches the commit;
- required static/build/unit and affected checks pass;
- critical integration boundaries pass;
- smoke passes on the candidate;
- critical E2E tests pass;
- remaining failures are classified and decided;
- no critical test is skipped without an approved exception.

A pipeline passing on a different commit or different artifact does not prove the current candidate was verified.

## 13. Common Mistakes When Integrating Tests into CI

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Running the full suite after every tiny edit | Slow feedback | Focused/affected tests, expanding by risk |
| Running tests only locally | Other environments can still break | CI re-runs required checks in a standard environment |
| Treating pre-commit as sufficient | Hooks can be bypassed | CI serves as the mandatory enforcement check |
| Overly narrow affected selection | Misses indirect dependencies | Dependency graphs, fallbacks, and periodic full suites |
| Cache keys missing inputs | Serves stale/wrong artifacts or results | Key by toolchain, lockfile, and build inputs |
| Parallel runs with shared state | Races and flaky tests | Namespaces, isolated fixtures, owner cleanup |
| Retrying and keeping only the pass | Masks first failures | Keep attempt history and classify |
| Overly broad smoke tests | Smoke turns into a slow regression suite | Keep smoke short; check readiness and critical paths |
| Overly weak smoke tests | Unready systems still pass | Verify genuinely meaningful behavior |
| Gates treating skipped as passed | Evidence gaps | Distinct statuses and owner-backed exceptions |
| Measuring only execution time | Misses queue and triage delays | Measure end-to-end feedback latency |
| Indefinite quarantines | Silent coverage erosion | Owners, deadlines, and reviews |
| Rebuilding differently per stage | Tested artifact differs from released artifact | Promote the exact verified artifact |
| Failing tests with no owner | Failures get ignored | Route by component/test ownership |

## 14. Practice Exercise: Shortening Feedback for a Pull Request

### Context

A team has a pipeline:
- lint and typecheck: 2 minutes;
- unit suite: 4 minutes;
- integration suite: 18 minutes;
- E2E suite: 32 minutes;
- staging deploy and smoke: 8 minutes.

Stages currently run sequentially. A PR touching only a fee-calculation function takes over an hour for final feedback due to runner queues, setup, and retries. The team also has:
- an integration test sharing a database record;
- a flaky E2E test retried until it passes;
- affected-test mapping that does not cover a shared library;
- caching keyed solely on branch name.

### 14.1. Tasks

1. Identify factors adding to feedback latency beyond test execution time.
2. Propose a local edit loop for modifying the fee function.
3. Choose suitable pre-commit checks.
4. Design CI stages that can run in parallel.
5. Identify which tests belong to the affected set for a pricing change.
6. Propose a fallback when editing the shared library or when mappings are incomplete.
7. Fix the cache key strategy.
8. Fix the integration test sharing data.
9. Propose a policy for the flaky E2E test.
10. Specify release gate conditions that must not be bypassed.

### 14.2. Suggested Answers

**Local loop:** run focused pricing unit tests, then the package suite and related type checks. No need to run staging E2E after every function edit.

**Pre-commit:** formatter, lint on changed files, and very fast unit tests. CI must still run required checks independently.

**PR CI:** static checks can run in parallel; build one artifact; shard unit tests; affected tests select pricing, Checkout API, and related contracts.

**Fallback:** changes to shared libraries, build configs, common schemas, or uncertain dependency graphs trigger the full relevant suite or expanded suites.

**Cache:** keys must include OS/architecture, runtime/compiler, lockfiles, and build config hashes—never just branch names.

**Integration data:** give each run/worker its own namespace, create independent fixtures, and restrict cleanup to resources owned by that worker.

**Flaky E2E:** preserve the first failure, traces, and retry history; classify root causes; quarantine only with an owner, ticket, and deadline. Never accept “passed once is good enough.”

**Release gate:** required static/build/unit/affected/contract/integration checks, smoke on the exact artifact, and critical E2E must have valid results; skipped/blocked/quarantined tests must be handled explicitly.

### Self-Check Questions

1. How does fast feedback differ from simply running fast tests?
2. Why is smoke testing not a test level parallel to unit/integration/E2E?
3. Why might pre-commit hooks be bypassed?
4. What must CI verify that local tests cannot guarantee?
5. What information sources drive affected-test selection?
6. When should pipelines fall back to the full relevant suite?
7. Which inputs must cache keys reflect?
8. Why does test-result caching need more caution than dependency caching?
9. What conditions make parallel testing safe?
10. Why must retries never erase the first attempt?
11. Which components make up feedback latency?
12. How must gates distinguish Passed, Skipped, Blocked, and Quarantined?
13. Why promote the exact verified artifact?
14. When should smoke tests halt downstream long pipelines?
15. How do you reduce pipeline duration without dropping key risk evidence?

**Answer Key Outline:** (1) Fast feedback orders evidence and scope so authors can act early, rather than just chasing speed. (2) Smoke describes a sanity/readiness objective that can be implemented across multiple test levels. (3) Hooks may be uninstalled, skipped, or run in environments differing from CI. (4) Verification in a standardized environment, on an exact commit/artifact, and enforcing mandatory policies. (5) Diffs, dependency graphs, test mappings, contracts, tags, and ownership. (6) When shared cores/configs/schemas change or graphs lack reliability. (7) OS, architecture, toolchains, lockfiles, build configs, and relevant inputs. (8) Tests relying on state, time, networks, and environments can be wrongly skipped. (9) Independent tests, namespaced data, owner-scoped cleanup, and adequate resources. (10) Because the first failure may reflect a product defect or have left side effects. (11) Queue, setup, restore, build, execution, aggregation, and triage. (12) Only Passed counts as meeting the gate; other states need reasons/exceptions and never auto-pass. (13) To guarantee the released artifact is the exact one backed by testing evidence. (14) When readiness or critical smoke checks fail, rendering dependent suites meaningless. (15) Affected tests with fallbacks, sound caching, balanced sharding, safe parallelism, and risk-based selection.

## 15. Checklist for Integrating Testing into Source Code Changes

**Local and pre-commit**
- [ ] Are focused test commands easy for developers to find?
- [ ] Do related tests run quickly with diagnostic output?
- [ ] Does pre-commit contain only lightweight, reliable checks?
- [ ] Does CI still run mandatory checks even if hooks are skipped?
- [ ] Are local and CI toolchains aligned?

**CI and test selection**
- [ ] Does the pipeline define clear stages and dependencies?
- [ ] Are build artifacts produced and identified by commit?
- [ ] Do unit/component tests run early?
- [ ] Does affected selection have a dependency graph and fallback?
- [ ] Do contract/integration tests guard key boundaries?
- [ ] Does smoke run after deployment readiness is met?
- [ ] Are E2E and full regression selected by risk?
- [ ] Are test reports and artifacts aggregated?

**Caching and parallelism**
- [ ] Do cache keys reflect OS/toolchain/lockfile/build inputs?
- [ ] Is test result caching used only when inputs/environments are deterministic?
- [ ] Do workers have isolated data namespaces?
- [ ] Is cleanup scoped by owner?
- [ ] Are shards balanced by duration?
- [ ] Are runners, databases, and provider quotas protected from overload?

**Stability and feedback**
- [ ] Are first-attempt failures preserved?
- [ ] Are retries bounded with preserved history?
- [ ] Do flaky tests have owners and resolution deadlines?
- [ ] Is feedback latency tracked with p50/p95 and stage breakdowns?
- [ ] Are queue, setup, and triage times measured?
- [ ] Are critical tests protected from silent skipping?

**Release gate**
- [ ] Did mandatory checks pass on the right commit?
- [ ] Did smoke and critical E2E run on the exact artifact?
- [ ] Do skipped/blocked/quarantined states have explicit statuses and decisions?
- [ ] Are blocker defects fixed or audited as accepted risks?
- [ ] Is the verified artifact promoted across environments?
- [ ] Are evidence and approvals traceable?

---

**Key Takeaway:** Integrating tests into source code changes means designing a feedback chain from the local edit loop to the release gate. Run fast, narrow checks first, then expand to affected tests, contracts, integration, smoke, and E2E according to failure modes and risk. Affected-test selection requires dependency mappings and fallbacks; caches must reflect true inputs; parallelism demands isolated data; and retries must never erase the first failure. Measure full feedback latency across queue, setup, build, execution, and triage. Release gates accept only evidence executed and passed on the exact commit/artifact, handling skipped, blocked, and quarantined tests transparently. **A sound pipeline tells developers early what broke, at which boundary, and with enough evidence to decide the next step without trading trustworthiness for a false green.**
