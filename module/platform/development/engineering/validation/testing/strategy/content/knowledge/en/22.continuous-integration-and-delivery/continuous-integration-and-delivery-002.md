# Placing Fast-Feedback Checks in Early Stages

In CI/CD, the moment a check returns a result directly affects development velocity. If a formatting issue, syntax error, or simple logic bug is only caught after the entire pipeline finishes, the team has wasted unnecessary wait time and compute resources. When fast-feedback checks are placed in early stages, the author gets a signal while context is still fresh and can fix the defect before it spreads to the integration branch or release build.

Placing checks early does not mean dumping every test type at the start of the pipeline. Teams must select checks with short execution times, clear results, low cost, and high detection power for the change under consideration. Checks requiring complex environments, large datasets, or multiple services still have their proper place later on. A strong strategy layers checks by feedback value, reliability, and dependencies while ensuring critical risks are still verified before release.

## 1. Why Is Early Feedback Needed?

The later a defect is discovered, the more expensive it typically is to investigate. Once a change has gone through multiple commits, been integrated with other components, or been deployed to a shared environment, the root cause can be much harder to isolate. Early feedback helps:

- Developers fix defects while they still remember the intent and scope of the change.
- Prevent basic errors from entering the integration branch and disrupting others.
- Reduce pipeline wait times by filtering out easily caught defects upfront.
- Save runners, environments, and test services from running against changes that fail basic criteria.
- Build a habit of quality ownership right while writing code.
- Shorten the loop between change, check, fix, and verification.
- Provide consistent signals so reviewers can focus on design and logic instead of basic mistakes.

Early feedback also cuts context-switching costs. If a lint error is caught right in the IDE or pre-commit, the author can fix it in minutes. If that error only surfaces after a long pipeline run, the author may have moved on to another task and have to rebuild context.

However, speed is not the sole goal. A check that is very fast yet frequently produces false positives, misses critical bugs, or yields unstable results will undermine trust in the pipeline. Both feedback time and signal quality must be optimized.

## 2. Understanding Check Layers Suited for Early Stages

Checks should be positioned according to their characteristics: runtime, stability, scope, and the classes of defects they can detect.

| Check Type | Examples | Typically Suitable Stage | Characteristics |
|---|---|---|---|
| Formatting checks | Formatter, whitespace and style checks | Local, pre-commit, first CI step | Very fast, clear result |
| Basic static checks | Lint, syntax checks, type checking | Local, pre-commit, pull request | Fast, no full system needed |
| Unit checks | Unit tests for pure logic and small components | Local, pull request | Fast when dependencies are isolated |
| Lightweight component checks | Component tests with fakes or small service tests | Pull request | Verifies interactions within narrow boundaries |
| Contract checks | Schema validation, consumer/provider contracts | Pull request, pre-integration | Detects interface drift between services |
| Secret and dependency scans | Secret scan, policy-based dependency and license checks | Pre-commit, pull request | Fast when scoped to changes |
| Migration/schema checks | Migration validity and basic compatibility checks | Pull request | Catches structural errors before deployment |
| Smoke tests | Minimal flow checks after deployment | Post-deploy to environment | Requires a running environment |
| Broad integration tests | Multiple services, databases, queues, real dependencies | After passing early checks | Longer runtime, needs environment |
| End-to-end, load, resilience | Full flows, workloads, fault injection | Later stage or dedicated schedule | High cost, broad scope |

There is no fixed ordering for every project. A unit test suite with slow-starting dependencies may take longer than a contract test. A security scan may need to run early despite taking longer than lint because its associated risk is high. Measure actual execution time and value for each step rather than relying solely on test-type names.

## 3. Placing Checks at the Right Point in the Development Loop

Early feedback can appear at several points, from the developer's machine to the pull request.

### 3.1. In the IDE and During Local Development

Instant checks such as formatters, linters, type checkers, and targeted unit tests catch errors before a commit is created. Tooling should be easy to run and configured consistently with CI to avoid local-pass, pipeline-fail mismatches caused by differing rules.

Do not require every test to run on every file save. Running too much on every action can slow down the IDE and tempt developers to disable checks. Pick a small subset scoped to the edited file or module, while offering a command to run the full set when needed.

### 3.2. Before Creating a Commit

Pre-commit hooks can check formatting, fast lint rules, secret scans, and small tests. Hooks should have reasonable execution times, clear error messages, and instructions for manual re-runs.

Local hooks reinforce good habits but are not the sole quality boundary. Users can bypass hooks, machines have differing setups, or hooks may not execute in certain workflows. CI must re-execute mandatory checks in a managed environment.

### 3.3. When Opening or Updating a Pull Request

The pull request is a vital checkpoint because the change is about to integrate with the shared branch. The pipeline should run fast, stable checks relevant to the change. Results must tie to the specific commit and update whenever commits change.

Suitable checks typically include basic build, lint, type checking, unit tests, relevant contract tests, secret scanning, and policy-based dependency checks.

### 3.4. After Integration and Environment Deployment

After merge, teams can run broader integration suites, smoke tests on the deployed environment, and checks requiring real services. This stage verifies the combined effect of integrated changes.

Do not treat early checks as a substitute for post-integration testing. Each stage answers different questions.

## 4. Ordering the Pipeline by Time, Value, and Dependencies

A fast-feedback pipeline must balance three factors:

- **Execution time:** which checks complete quickly?
- **Detection value:** which checks are likely to find common or high-risk bugs?
- **Dependencies:** which checks require artifacts, environments, or outputs from earlier steps?

A commonly used ordering:

1. Check change structure, formatting, and linting.
2. Check syntax, types, and build necessary modules.
3. Run fast, independent unit tests.
4. Run appropriate contract and component tests.
5. Scan dependencies, secrets, and policies as required.
6. Build artifacts and deploy to a test environment.
7. Run smoke tests and integration tests.
8. Run end-to-end, performance, deep security, or long-running checks on an appropriate schedule.

Exact ordering should be data-driven. If a dependency scan takes 20 seconds and catches critical risks, it can be placed earlier than a component test suite taking several minutes. If a build is a prerequisite for running tests, dependent steps must wait for a valid artifact.

Independent steps can run in parallel, but avoid overloading runners or shared services to the point of contention. Parallelism only speeds things up when resources and data are properly isolated.

## 5. Applying Controlled Fail-Fast Principles

Fail fast means stopping early once there is sufficient evidence that a change violates mandatory criteria, avoiding costly downstream steps that add no value to the current decision.

For example, if the build fails to compile, there is no point running integration tests that depend on that artifact. If a secret scan detects a committed secret key and policy requires blocking, the pipeline can halt before deploying an environment.

However, fail fast must be applied thoughtfully:

- Do not stop solely over an unverified non-critical warning if policy permits independent checks to continue.
- Do not hide results of independent, low-cost checks that offer diagnostic value.
- Do not allow environment errors to be reported as product bugs.
- When stopping, clearly display the cause, failing step, and remediation path.
- For recoverable errors such as transient runner disconnections, use bounded retries and log the retry attempt.
- Never use retries to mask flaky tests or genuine defects.

Steps can be classified as blocking or informational. Blocking steps are mandatory conditions to proceed with integration; informational steps provide signals for review without automatically blocking. Classifications must be published and managed by risk.

## 6. Selecting Fast Checks Based on Change Scope

Running the entire suite on every commit can be slow, yet running only tests for modified files can miss indirect effects. A test-selection strategy grounded in dependencies and risk is needed.

Information sources that can be used:

- Modified modules or packages.
- Dependency graphs between components.
- Owning services and related APIs.
- Labels or change types on the pull request.
- Defect history and high-risk areas.
- Contracts provided or consumed by the component.
- Affected migrations, configurations, or shared libraries.

For example, changing a tax calculation function might only require running unit tests for the pricing module and order-related tests; changing a shared authentication library may require running tests across all critical consumers.

Change-scoped test selection must have a fallback mechanism. If impact cannot be determined or the dependency graph is incomplete, run a broader suite. Never drop coverage purely based on filenames or an unverified selection rule.

## 7. Keeping Early Checks Fast and Stable

A check is only useful when its results are trustworthy. Several techniques improve speed and stability.

### 7.1. Reducing Initialization Time

- Cache dependencies keyed by version and lockfile.
- Reuse verified artifacts when appropriate.
- Avoid reinstalling tools or dependencies unnecessarily in every step.
- Run tests by module or small groups before running the whole suite.
- Use runners sized appropriately for actual load.
- Avoid booting heavy services for tests that do not need them.

Caches must be managed for integrity. Stale caches or caches shared under incorrect keys can produce false results. Mechanisms must exist to invalidate and rebuild caches when dependencies or environments change.

### 7.2. Improving Test Independence

- Each test prepares its own required data.
- Do not depend on execution order.
- Isolate databases, queues, files, and caches to the appropriate scope.
- Use fakes or stubs for dependencies that do not need verification at the current layer.
- Wait on state conditions rather than fixed sleeps.
- Clean up resources after runs and preserve failure data per investigation policy.

### 7.3. Reducing Flaky Tests

A flaky test is one that can pass or fail when the source code and target conditions remain unchanged. Common causes include race conditions, timeouts, shared data, network dependencies, unstable environments, or brittle assertions.

When a flaky test is detected:

1. Record the test, commit, environment, and run history.
2. Determine whether it reproduces when run standalone, repeatedly, or in parallel.
3. Find the root cause instead of arbitrarily increasing timeouts or retries.
4. Fix synchronization, data, wait conditions, or dependency boundaries.
5. Re-run enough times to verify stability.
6. If temporary quarantine is needed, record the owner, reason, expiration, and blast radius.

Do not let quarantine become a graveyard for forgotten critical tests. Quarantined tests must have a fix plan and a risk assessment if they are no longer blocking.

## 8. Building Quality Gates for Early Stages

A quality gate is a set of conditions used to decide whether a change can advance. Gates must reflect risk and the reliability of the checks.

Conditions that can be placed at the pull request stage include:

- Mandatory build or type check succeeds.
- Critical unit tests have no unresolved failures.
- Contract tests for modified interfaces meet criteria.
- No exposed secrets per policy.
- No dependencies or vulnerabilities exceeding agreed blocking thresholds.
- Mandatory lint or static analysis rules are satisfied.
- Coverage or test result reports are present if required by the project.

Do not enforce a blanket coverage threshold without examining its meaning. High coverage does not prove assertions are valuable; low coverage in a high-risk area warrants more attention than low coverage in simple boilerplate code. Gates must measure meaningful things and avoid incentivizing metric gaming over quality.

Every gate should have:

- Purpose and controlled risk.
- Check scope.
- Thresholds and pass/fail rules.
- Policy owner.
- Handling procedure when failing or unable to run.
- Exception mechanism with approver and expiration.
- Threshold change history.

If a step fails to run due to an infrastructure incident, the outcome should be marked inconclusive or infrastructure failure per the pipeline's state model, never automatically treated as a pass.

## 9. Surfacing Actionable Results to Developers

Fast feedback only has value when recipients understand what went wrong and what to do next.

A good result should provide:

- Clear status: passed, failed, skipped, inconclusive, or infrastructure error.
- Name of the failing step and test group.
- Relevant commit, build, and environment.
- Concise error message pointing to the location or test case.
- Logs or artifacts needed for investigation.
- Instructions to re-run locally or on CI.
- Links to remediation guides or owners when needed.
- Distinction between product errors, test errors, and environment errors.

Avoid merely displaying "pipeline failed". If a type check fails, specify the file and location. If a contract test fails, identify the incompatible operation or field. If a secret scan fails, point to the location with the sensitive value masked and provide remediation steps such as revoking the secret—never print secrets into logs.

Reports must bind to the specific commit. When a new commit arrives, old results must not be mistaken as having verified the new change.

## 10. Integrating Fast Checks into Pull Requests and CI

An example pipeline can be organized into independent groups:

~~~yaml
stages:
  - validate
  - unit
  - contract
  - build
  - integration

validate:
  script:
    - formatter-check
    - lint
    - type-check
    - secret-scan

unit:
  needs: [validate]
  script:
    - run-fast-unit-tests

contract:
  needs: [validate]
  script:
    - validate-api-schemas
    - run-contract-tests

build:
  needs: [unit, contract]
  script:
    - build-artifact

integration:
  needs: [build]
  script:
    - deploy-test-environment
    - run-smoke-and-integration-tests
~~~

This is an illustrative structure only; exact syntax and dependency definitions depend on the CI platform used. Validate, unit, and contract can run in parallel if independent. Build can run earlier if downstream steps need an artifact, but environments should not be deployed when mandatory gates have already failed.

On pull requests, display the status of each check group alongside a gate summary. When multiple teams own checks, reports should distinguish which checks are mandatory and which are informational.

## 11. Protecting the Pipeline Against Risk and Misconfiguration

Early-feedback pipelines may execute code from pull requests, access dependencies, and interact with test resources. Permissions and safety boundaries must therefore be designed carefully.

Principles:

- Runners for pull requests from untrusted sources must not receive production secrets.
- Use short-lived tokens and least privilege.
- Never run destructive tests against shared or production environments.
- Separate accounts and data per environment.
- Control which scripts and dependencies execute in the pipeline.
- Protect caches from untrusted writes being reused in higher-privilege contexts.
- Mask secrets in logs, artifacts, and reports.
- Log the trigger actor, commit, runner, and environment.
- Enforce resource limits and timeouts so jobs cannot occupy runners indefinitely.

Basic security checks should appear early, but their execution model must fit the pipeline's privilege level. Do not grant broad permissions to a scan step merely to get results sooner.

## 12. Measuring Early-Feedback Quality

Do not measure total pipeline duration alone. Measure how quickly developers receive actionable signals and the quality of those signals.

| Metric | Meaning | How to Use |
|---|---|---|
| Time to first feedback | From change submission to the first useful check result | Evaluate inner-loop responsiveness |
| Time to early-gate completion | Time until a pass/fail decision is reached on initial mandatory steps | Identify bottleneck steps |
| Early defect detection rate | Share of defects caught prior to integration or release | Assess the value of early check layers |
| Flaky rate | Share of runs producing inconsistent results under unchanged conditions | Assess trust in the pipeline |
| Infrastructure failure rate | Runs failing due to runners, network, or dependent services | Separate environment issues |
| Investigation time | From failure occurrence to root-cause identification | Evaluate report and log quality |
| Gate override rate | Frequency of waiving mandatory conditions via exceptions | Spot ill-fitting rules or process pressure |
| Runner cost per change | Compute resources consumed per commit or pull request | Balance speed and cost |

Definitions and scope must be agreed upon. For example, "first feedback" might mean linting finished, which is not yet enough to decide whether to merge. Track time to first signal and time to gate decision separately.

Do not use metrics to pressure teams into dropping necessary checks. If a pipeline is slow, investigate tests, runners, caching, data, dependencies, and job structure before removing critical gates.

## 13. Example: Placing Early Checks for an Order Service

Suppose a team updates discount code rules in an order service. Previously, the pipeline only ran the full test suite post-merge, taking a long time and often catching calculation bugs at the integration stage.

The team redesigns the feedback loop:

1. While coding, formatters and linters run in the IDE.
2. Pre-commit runs unit tests for the pricing engine and secret checks.
3. On pull request open, CI runs lint, type checks, unit tests, and Order API contract tests.
4. If early gates pass, the pipeline builds the artifact and runs integration tests against a database and payment sandbox.
5. After staging deployment, smoke tests verify order creation, discount application, and totals.
6. Broad end-to-end, load, and deep security tests run on schedule or prior to release candidate promotion.

A unit test verifies cases: valid code, expired code, usage limit exceeded, excluded products, and maximum discount cap. Contract tests verify response schemas do not change unexpectedly. Integration tests verify consistent total updates and order persistence.

If a unit test catches an incorrect total, the pipeline stops before building artifacts or deploying environments. The author immediately sees the failing test name, input data, and expected output on the pull request. If a contract test fails due to a changed response field, the team must review consumers before integrating.

Over time, the team compares time to first feedback, pricing bugs caught pre-merge, flaky rate, and runner cost against the baseline. If early gates prove reliable and catch defects within their target scope, the team can roll out a similar model to other services.

## 14. Managing Exceptions and Changes in Early Check Suites

Sometimes a gate cannot run due to tool outages, flaky tests, or architectural changes rendering an old check obsolete. Gates must never be silently bypassed.

An exception needs:

- Affected gate or test.
- Commit, pull request, and scope of applicability.
- Reason the condition cannot be satisfied.
- Remaining risk and compensating checks.
- Authorized approver.
- Expiration time or condition.
- Remediation owner and closing evidence.

If a gate protects a severe risk, exceptions must be reviewed at the corresponding level of authority. A transient runner failure can be handled by switching runners or re-running; it must not be turned into a fake pass. A flaky test can be quarantined with an expiration date while maintaining other risk controls and tracking its fix.

When requirements or architecture change, update test sets, thresholds, and dependencies. Deleting a check because it frequently fails can remove defect-detection capability; before removing it, identify the issue it protected against and the replacement control.

## 15. Process for Designing a Fast-Feedback Loop

The following process can be applied when organizing CI/CD:

1. **Catalog risks and common defects:** determine which issues must be caught prior to integration.
2. **Select suitable checks:** prioritize fast, clear, and stable checks for early stages.
3. **Map dependencies:** separate steps that can run in parallel from those waiting on artifacts or environments.
4. **Define gates:** specify blocking vs. informational rules, thresholds, and exceptions.
5. **Integrate at the right points:** local, pre-commit, pull request, post-merge, or post-deploy.
6. **Optimize reliability:** isolate data, cut initialization overhead, and address flaky tests.
7. **Design actionable outputs:** surface errors, logs, commit links, and remediation guidance.
8. **Secure the pipeline:** restrict secrets, permissions, resources, and test blast radius.
9. **Measure:** monitor feedback time, detection value, stability, and cost.
10. **Iterate on data:** adjust ordering, scope, and gates as evidence accumulates.

~~~mermaid
flowchart TD
    A["Change created"] --> B["Local / pre-commit checks"]
    B --> C["Pull request: validate, lint, type"]
    C --> D{"Basic gate passed?"}
    D -->|No| E["Report error and fix immediately"]
    E --> B
    D -->|Yes| F["Unit, contract, and component tests"]
    F --> G{"Early gate passed?"}
    G -->|No| E
    G -->|Yes| H["Build artifact"]
    H --> I["Deploy test environment"]
    I --> J["Smoke and integration tests"]
    J --> K["End-to-end, performance, deep security"]
    K --> L["Aggregate evidence and release decision"]
~~~

## 16. Checklist for Placing Fast-Feedback Checks in Early Stages

Before adopting or tuning a pipeline, check:

- Have common defects and risks requiring early detection been identified?
- Does each check have a clear purpose, scope, and expected outcome?
- Are fast, stable checks placed appropriately at local, pre-commit, or pull request stages?
- Are dependent steps ordered properly?
- Can independent steps run in parallel without data or resource contention?
- Are blocking and informational gates distinguished, published, and governed?
- When a gate fails, do developers know the root cause and how to act?
- Are results linked to specific commits, builds, and environments?
- Are flaky tests, environment errors, and product bugs classified separately?
- Are caches, runners, and dependencies managed safely and consistently?
- Does the pipeline restrict secrets, access permissions, and test impact?
- Do exceptions have approvers, rationales, and expiration dates?
- Do long or deep checks still hold an appropriate place before release?
- Does the team measure feedback time, detection value, stability, and cost?

Placing fast-feedback checks in early stages ensures defects are caught while fix costs are low and authors can act immediately. To be effective, teams must select checks based on risk, order them by time and dependencies, keep results stable, surface useful diagnostics, and preserve deeper verification layers for the right stages. A good pipeline does not merely run fast; it delivers reliable signals to decide which changes can move forward.
