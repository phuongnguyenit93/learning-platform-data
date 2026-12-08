# Allocating Checks Across Commit, Pull Request, Integration, and Release Stages

An effective CI/CD pipeline must answer two questions: is a change safe enough to move forward, and what evidence does the team need at each point to make that decision? If every test runs after every commit, feedback can be too slow and consume excessive resources. If only a few quick checks run and deep verification waits until right before release, defects may have already spread and become difficult to isolate.

Therefore, testing activities must be allocated across the checkpoints of a change's lifecycle: commit, pull request, integration, release build creation, and deployment. Each stage has a different goal, scope, feedback time, and risk level. Fast checks detect defects close to the moment code is written; broader checks verify component interactions and end-to-end system behavior; pre-release and post-release checks provide evidence for deployment and operational decisions.

## 1. Principles of Check Allocation in CI/CD

CI (Continuous Integration) frequently merges code changes into a shared branch, automatically building and checking them to detect conflicts or regressions early. CD can refer to Continuous Delivery or Continuous Deployment, depending on the organization's process. Regardless of the model, testing must be tied to the decision to promote a change through each stage.

Key principles:

- **Early feedback:** run fast checks immediately after a change is created so the author can fix issues while context is still fresh.
- **Risk-scaled scope:** the closer a change gets to integration and release, the more evidence is needed regarding interactions, journeys, and quality attributes.
- **Right check at the right time:** not every check needs to run on every commit; choose based on cost, speed, and the impact if a defect slips through.
- **Automate repeatable decisions:** builds, tests, scans, packaging, and deployments must produce traceable results.
- **Transparent quality gates:** define pass, fail, warning, and exception conditions before the pipeline runs.
- **Diagnosable results:** store logs, reports, artifacts, and version metadata so responders know where a failure occurred.
- **Protect environments and data:** testing must not cause unintended side effects on real services, accounts, or data.
- **Metrics-driven improvement:** track feedback time, stability, escaped defects, and cost to refine allocation.

There is no single pipeline blueprint that fits every product. Backend services, mobile apps, data systems, and integration-heavy platforms require different sets of checks. The allocation framework must be derived from architecture, risk, and release goals.

## 2. Four Primary Checkpoints

| Checkpoint | Primary Goal | Typical Checks | Decision |
|---|---|---|---|
| Commit | Fast feedback on small changes | Format/lint, static analysis, unit tests, basic config and secret checks | Is the change eligible to proceed to review? |
| Pull request (PR) | Evaluate the change in the context of integrating into the shared branch | Extended unit/component tests, contract tests, API tests, security checks, and review | Can the change be merged? |
| Integration | Verify components and builds work together | Integration tests, system tests, migrations, message/event checks, selected E2E, and appropriate non-functional checks | Is the integrated build reliable enough to produce a release candidate? |
| Release | Verify the release candidate and deployment readiness | Selective regression, critical E2E, security/performance checks, configuration, post-deploy smoke tests | Can it be deployed or continue expanding the rollout? |

These stages can map to multiple pipelines or a single multi-stage pipeline. A small team may combine PR and integration; large systems may split them into multiple workflows. What matters is that the goal and criteria for each checkpoint are clear.

## 3. Checks at Commit Time

Commit time is suitable for running checks with short feedback times, minimal environment dependencies, and immediate fixability for the author.

### 3.1. Goals

- Prevent basic syntax, formatting, and configuration errors from progressing further.
- Verify newly changed small-scope logic.
- Detect compilation, type, or dependency errors.
- Catch obvious security issues such as secrets accidentally committed to source code.
- Keep code quality and project conventions consistent.

### 3.2. Suitable Checks

- Formatting, linting, and code convention checks.
- Compilation or building of affected modules.
- Unit tests for changed logic and related components.
- Static analysis and type checking.
- Fast-level dependency or secret checks.
- Validity checks for configuration files, schemas, or migrations.

Avoid putting a long, multi-service-dependent E2E suite on every commit if its runtime disrupts the development loop. However, for high-risk code such as authentication, cryptography, billing, or access control, specialized checks may be needed right at this step.

### 3.3. How to Organize

Checks can be run before pushing via local hooks, but the decisive result must be re-verified on CI because personal machine environments differ. CI should run a fast check suite on commits or branch updates, using caching and incremental builds where appropriate.

If a test fails, the report should pinpoint the test name, failing line, logs, and related commit. The author needs to know whether the failure lies in source code, configuration, environment, or an unstable test.

### 3.4. Quality Gate at Commit

Minimum conditions typically include:

- Build/compile succeeds for the scope under check.
- Mandatory lint or convention rules pass.
- Critical unit tests pass.
- No secrets or severe static analysis violations detected per policy.
- Artifacts and results are linked to the specific commit.

Non-blocking warnings may be permitted for certain low-confidence rules, but they require an owner and a resolution deadline. Warnings must not become a permanent green state without review.

## 4. Checks at Pull Request Time

The PR is a critical checkpoint before merging changes into the shared branch. Here, the team must evaluate not only the new code, but also its impact on contracts and the behavior of related components.

### 4.1. Goals

- Verify the change meets requirements and acceptance criteria.
- Detect defects caused by interactions with other components.
- Check API, schema, and event compatibility.
- Review security risks, code quality, and data impact.
- Ensure the change does not break existing behavior.

### 4.2. Suitable Checks

- All unit tests for affected modules.
- Component tests and API tests.
- Contract tests between consumers and providers.
- Integration tests with lightweight dependencies or ephemeral environments.
- Migration, schema, and backward-compatibility checks.
- Static analysis, SAST, dependency scans, and license checks per policy.
- Selective regression testing based on code area and risk.
- Scoped coverage or mutation testing where appropriate.

Do not run only tests modified in the PR. Changing an interface can affect multiple consumers; changing a schema can affect legacy data; changing configuration can affect the entire application. Dependency scope must be identified to select relevant tests.

### 4.3. Review and Evidence

Automation does not replace human review. A PR should include:

- Description of the goal and scope of the change.
- Links to requirements, issues, or acceptance criteria.
- Automated test results and artifacts.
- Explanation of migrations or contract changes, if any.
- Remaining risks and mitigation controls.
- Approvals from responsible reviewers per branch policy.

Mandatory checks can be configured as required status checks. A PR is only merged when all required conditions pass and reviews are complete. Exceptions require an approver, rationale, and audit trail.

### 4.4. Change-Scoped Testing

File lists, dependency graphs, modules, or tags can be used to run relevant tests. However, selecting tests purely by diff risks missing indirect impacts. A broader baseline suite should run on a schedule or post-merge to catch unidentified dependencies.

## 5. Checks at Integration Time

Once changes are merged or a set of components is assembled into a build, their behavior must be verified when working together.

### 5.1. Goals

- Verify communication across services, databases, brokers, and external systems.
- Detect configuration, startup order, and dependency errors.
- Check migrations and data compatibility.
- Verify state and events across boundaries.
- Test error paths, retries, timeouts, and recovery.
- Evaluate relevant system and non-functional requirements in a representative environment.

### 5.2. Suitable Checks

- Integration tests with real databases, brokers, or internal services in a controlled environment.
- Contract verification on both provider and consumer sides.
- System tests for critical requirements.
- E2E tests for high-value business journeys.
- Migration tests from previous data versions.
- Tests for asynchronous processing, callbacks, retries, and idempotency.
- Smoke tests on the integrated build.
- Performance or load tests at appropriate scale if the build requires capacity evaluation.

### 5.3. Integration Environment

The environment must have managed versioning and configuration. If service virtualization or stubs are used for external dependencies, document their limitations and supplement with sandbox or production-like environment tests when risk warrants it.

Use reproducible data, test accounts, and isolated namespaces. Each run should have a run ID to trace logs, metrics, traces, and data state. Integration jobs must not overwrite each other's data.

### 5.4. Continuous Integration and Build Quality

When a new commit lands on the integration branch, CI should produce an immutable build, tag it with a version or commit SHA, and run the appropriate check suite. The tested artifact should be the exact artifact promoted to the release step; avoid rebuilding from another source state without verifying equivalence.

If an integration test fails, distinguish product defects from environment, data, or dependent-service failures. Do not automatically skip tests to keep the pipeline green without recording the decision.

## 6. Checks at Release Time

Before deployment, the team must evaluate the release candidate against a defined set of evidence. The level of checking depends on change risk, blast radius, and rollback capability.

### 6.1. Goals

- Verify the final artifact matches the exact version and has passed all prior gates.
- Regression-test critical journeys.
- Verify configuration, secrets, migrations, and deployment compatibility.
- Assess security, performance, resilience, and operational risks.
- Ensure a rollback or roll-forward plan and post-deployment monitoring are in place.

### 6.2. Pre-Release Checks

- High-priority regression suite.
- E2E tests for high-impact journeys such as login, payment, order creation, or data updates.
- API and contract checks against expected dependency versions.
- Migration, backward compatibility, and data recovery checks.
- Security scans and in-depth testing scaled to risk.
- Performance/load tests when changes may affect capacity.
- Configuration, feature flag, secret, and permission checks.
- Runbook, dashboard, alert, and operational readiness checks.

It is not necessary to run every long-running test on every release if the corresponding risk is absent. However, checks mandated by policy, regulation, or severity must not be skipped merely for time.

### 6.3. Post-Deployment Checks

Testing does not end when deployment finishes. Verify that the application is ready in the target environment:

- Health checks and readiness pass.
- Smoke tests for critical endpoints and journeys.
- Verify configuration, connectivity, and migrations.
- Monitor error rate, latency, saturation, and logs.
- Run a safe synthetic transaction if appropriate.
- Verify no new errors occur in core business flows.

With canary or progressive delivery, expand traffic incrementally as metrics and smoke tests pass. If thresholds are breached, halt the rollout or roll back according to defined policy.

## 7. Check Allocation Matrix Across Checkpoints

The matrix below serves as a reference framework. Teams should adapt it based on architecture, pipeline speed, and risk.

| Check Type | Commit | Pull Request | Integration | Release |
|---|---|---|---|---|
| Format/lint | Default | Can re-verify | Per configuration | No need to repeat if artifact verified |
| Compile/build | Scope of change | Full build as needed | Integrated artifact build | Verify immutable artifact |
| Unit test | Fast/relevant tests | Module suite or full as appropriate | Can re-run against build | Not necessarily re-run in full |
| Component test | Selective | Yes | Yes | Risk-based |
| API test | Selected fast tests | Relevant suite | Integration suite | Selective smoke/regression |
| Contract test | Can run on contract changes | Priority | Provider verification | Version compatibility verification |
| Integration test | Selective if fast | Partial | Primary focus | Smoke or high-risk subset |
| System test | Rarely run in full | Selective if needed | Primary focus | Release confirmation subset |
| E2E | Very fast smoke only if needed | Selected critical flows | Representative business journeys | High-priority journey regression |
| Security scan | Fast secret/static check | SAST/dependency scan | DAST or appropriate env check | Policy- and risk-based checks |
| Performance/load | Selective microbenchmarks | Benchmark if change relevant | Load test in suitable env | Capacity verification when needed |
| Migration/data | Schema or script check | Compatibility check | Run on representative data | Rehearsal, backup/rollback verification |
| Smoke/readiness | Not primary goal | Can run on preview | After deploy to integration env | After deploy in target env |

A check type can appear at multiple stages with different purposes. For example, API tests at PR verify module behavior; API tests at integration verify multiple collaborating services; post-deploy smoke API checks verify the target environment is serving requests.

## 8. Building Quality Gates

A quality gate is the set of conditions that must be met for a change to advance to the next stage. A gate needs thresholds, evidence sources, owners, and an exception-handling process.

### 8.1. Commit Gate

Example conditions:

- Build or compile succeeds.
- Critical unit tests pass.
- No prohibited lint or static analysis errors.
- No secrets detected per policy.
- Reports are stored and linked to the commit.

### 8.2. Pull Request Gate

- Mandatory checks have completed and passed.
- Relevant contract/API tests have no unresolved failures.
- No security vulnerabilities exceeding accepted thresholds.
- Reviews and approvals per branch rules are complete.
- Migrations and schema changes have a compatibility plan.
- Remaining risks are documented and accepted if needed.

### 8.3. Integration Gate

- Artifact is built successfully and has an immutable identifier.
- High-priority integration/system tests pass.
- Dependencies and environments are in a ready state.
- No severe unresolved defects in core journeys.
- Logs, metrics, and traces are sufficient for investigation.
- Evidence exists for migrations and error handling.

### 8.4. Release Gate

- Release candidate has passed mandatory checks.
- Artifact and configuration match the verified versions.
- No unresolved or unaccepted critical defects remain.
- Deployment, rollback/roll-forward, and monitoring plans are ready.
- Post-deployment smoke tests pass before expanding rollout.
- Authorized owner makes the release decision per policy.

### 8.5. Exception Management

Not every warning can block a pipeline, but exceptions must be transparent. An exception record should include:

- Check or rule being waived.
- Rationale and blast radius.
- Risk and compensating controls.
- Approver.
- Expiration date.
- Remediation ticket or action item.

Exceptions should not exist indefinitely. The pipeline should clearly report which checks were skipped, why, and who approved them.

## 9. Organizing Feedback Time and Pipeline Resources

Check allocation must balance coverage against feedback time.

### 9.1. Tiering by Speed

- **Fast:** lint, compile, small unit tests, secret checks.
- **Medium:** component, API, contract, and selective integration tests.
- **Broad/slow:** system, E2E, large regression, performance, and deep security checks.

Independent checks can run in parallel, but resources must be bounded and jobs must avoid contending over data or environments. An overly parallelized pipeline can actually run slower due to saturated CPUs, databases, browsers, or quotas.

### 9.2. Change-Triggered vs. Scheduled Runs

Some checks can run based on diffs or dependency graphs for fast feedback. Broader suites should run post-merge, on a schedule, nightly, or before release. The choice must be grounded in impact traceability and the consequences of a miss.

Do not run tests solely by changed files when indirect relationships exist. Changes to shared libraries, schemas, or configurations can affect many modules outside the direct diff.

### 9.3. Managing Flaky Tests

Unstable tests erode confidence in quality gates. Teams must:

- Track flakiness rates per test and environment.
- Preserve logs, traces, screenshots, or reproduction data.
- Classify failures into product, test, data, or infrastructure issues.
- Assign an owner and deadline to fix flaky tests.
- Quarantine only with a documented reason, expiration, and compensating check.
- Never turn retries into a way to mask real defects.

If a mandatory test is quarantined, the quality gate must explicitly display the gap and associated risk.

## 10. Example Pipeline for a Java Service

Suppose a team develops an order service in Java using a build tool, unit tests, a relational database, a message broker, and a payment provider. Checks can be allocated as follows:

### 10.1. Commit

- Format/lint and compile changed modules.
- Unit tests for pricing, permissions, and order state logic.
- Fast static analysis and secret scan.
- Store results against the commit SHA.

### 10.2. Pull Request

- Run all relevant unit/component tests.
- Verify Order Service APIs and contracts.
- Check schema migrations and data compatibility.
- Run integration tests against test database/broker instances.
- SAST and dependency scans.
- Require reviews and all mandatory status checks to pass.

### 10.3. Integration

- Build the artifact from the merged commit.
- Deploy to an integration environment with pinned versions and configuration.
- Run integration/system tests for order creation, status updates, and events.
- Run E2E sandbox payment, callback, and retry/duplicate handling tests.
- Verify smoke checks, logs, traces, and selected performance targets.

### 10.4. Release

- Promote the verified artifact as a release candidate.
- Run regression for login, order creation, payment, and history viewing.
- Verify configuration, secrets, migrations, and rollback readiness.
- Deploy via canary or small cohort.
- Run readiness and safe smoke tests.
- Monitor error rate, latency, failed transactions, and backlog before expanding the rollout.

~~~mermaid
flowchart TD
    A["Commit<br/>Lint, compile, unit, secret check"]
    B["Pull request<br/>Component, API, contract, SAST, review"]
    C["Merge / integration<br/>Build artifact and deploy integration env"]
    D["Integration / system<br/>Database, broker, system tests"]
    E["E2E and selective regression<br/>Critical business journeys"]
    F["Release candidate<br/>Security, performance, migration, config"]
    G["Deploy canary / progressive"]
    H["Readiness, smoke, and observability"]
    I{"Operational thresholds met?"}
    J["Expand rollout"]
    K["Halt rollout / rollback / investigate"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -->|Yes| J
    I -->|No| K
~~~

This is an example for a transactional, integration-heavy service. For shared libraries, mobile apps, or data systems, the check suite and ordering may differ.

## 11. Artifacts, Traceability, and Reproducibility

Every CI/CD run must tie results to a specific version. Store:

- Commit SHA, branch, pull request, and build ID.
- Compiler/runtime, dependency, and container image versions.
- Pipeline configuration, test tags, and executed check set.
- Environment, data, or fixture versions.
- Test reports, logs, screenshots, videos, and traces as appropriate.
- Scan results, coverage, and quality gate metadata.
- Built artifact and checksum or immutable identifier.
- Approvers and accepted exceptions.

If a release uses an artifact rebuilt from the same branch rather than the tested artifact, there must be a mechanism to guarantee equivalence or re-verify it. It is better to promote the exact same artifact across environments, changing only managed and verified configuration.

## 12. Measuring Check Allocation Effectiveness

Track the following metrics to tune the pipeline:

- Time from commit to first feedback.
- Time PRs wait for all required checks.
- Runtime per stage and per test type.
- Pipeline failure rate attributed to product, test, data, or infrastructure.
- Flaky test rate and retry count.
- Number of defects caught at commit/PR versus post-merge or production.
- Escaped defect rate and severity.
- Rate of skipped or waived checks.
- Utilization of runners, databases, browsers, and environments.
- Time from defect detection to resolution.

Do not optimize duration metrics by dropping critical tests. The goal is to cut non-value-adding wait time while preserving sufficient evidence for the risks being controlled.

## 13. Common Pitfalls

- **Running the full suite on every commit:** slows feedback and wastes resources; tier by speed and risk.
- **Running only unit tests before merge:** misses contract, integration, migration, and cross-service interaction bugs.
- **Running tests only at the end of the pipeline:** defects are detected late and hard to root-cause.
- **Relying exclusively on diff-based test selection:** misses indirect impacts via shared libraries, schemas, or configurations.
- **Treating a green pipeline as a release guarantee:** still need to evaluate artifacts, configuration, risk, and target environment.
- **Ignoring flaky tests with retries:** masks signals and erodes trust.
- **Failing to separate product bugs from infrastructure failures:** leads to flawed quality decisions.
- **Not storing artifacts and versions:** impossible to reproduce or prove which build was tested.
- **Skipping post-deployment checks:** deployment success does not prove the application is ready.
- **Indefinite exceptions:** skipped checks can become permanent blind spots.
- **Not scaling checks to risk:** every change goes through the exact same pipeline regardless of blast radius.

## 14. Checklist for Check Allocation in CI/CD

- [ ] Goals and risks for each checkpoint are clear.
- [ ] Commits run fast checks with actionable feedback.
- [ ] PRs run checks covering changes and dependencies.
- [ ] Contract/API/integration tests exist for critical boundaries.
- [ ] Shared branch has an integration pipeline and identifiable builds.
- [ ] System/E2E tests are selected by journey and risk.
- [ ] Release candidates include regression, security, performance, or migration checks as needed.
- [ ] Post-deployment smoke/readiness checks and operational monitoring are in place.
- [ ] Quality gates have thresholds, owners, and an exception process.
- [ ] Flaky tests are tracked, time-boxed in quarantine, and assigned an owner.
- [ ] Runners, data, and environments are isolated to prevent unintended contention.
- [ ] Tested artifacts are traced and consistently promoted.
- [ ] Reports, logs, traces, and scan results are stored per build.
- [ ] Metrics on time, stability, escaped defects, and cost are tracked.

## 15. Risk- and Feedback-Based Adjustment Process

~~~mermaid
flowchart TD
    A["Classify change and risk"]
    B["Select fast checks for commit"]
    C["Add PR checks by dependency"]
    D["Run integration checks across boundaries"]
    E["Select regression and release checks"]
    F["Evaluate quality gates and evidence"]
    G{"Stage promotion criteria met?"}
    H["Promote or deploy"]
    I["Investigate, fix, or grant time-boxed exception"]
    J["Monitor production and update strategy"]
    A --> B --> C --> D --> E --> F --> G
    G -->|Yes| H --> J
    G -->|No| I --> B
    J -. "Escaped defects and risk shifts" .-> A
~~~

Allocating checks across commit, pull request, integration, and release gives teams feedback with depth proportional to risk. Fast checks protect the inner development loop; PR checks protect the shared branch; integration checks verify collaborating components; release and post-deployment checks supply evidence for rollout decisions. When each stage has clear goals, quality gates, artifacts, and ownership, CI/CD becomes a continuous quality-control mechanism rather than merely an automated runner for build and test commands.
