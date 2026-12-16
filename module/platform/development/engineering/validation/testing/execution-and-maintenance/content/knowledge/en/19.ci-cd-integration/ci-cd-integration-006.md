# Setting Conditions to Continue or Stop When a Stage Fails

A CI/CD pipeline typically consists of multiple stages such as build, unit tests, integration tests, security scans, packaging, deployment, and smoke tests. When a stage fails, the pipeline must decide which jobs are allowed to continue, which jobs need to stop, and which jobs must still run to collect evidence or clean up resources. If every error halts the entire pipeline, the team may lose needed test reports and logs. If every error is ignored, the pipeline may deploy a substandard artifact.

**Setting conditions to continue or stop when a stage fails** means designing pipeline orchestration rules based on stage outcomes, dependencies, severity, and each job's objective. Rules must distinguish release-blocking failures from advisory failures, post-run tasks that must always execute, and steps that may execute only when safety conditions are satisfied.

This lesson explains how to model stage outcomes, build a dependency graph, apply fail-fast and continue-on-error, preserve failure status while running cleanup/reporting, handle retries/cancellations/timeouts, and design pre-deployment gates. Examples using GitHub Actions, GitLab CI, and Jenkins show how to translate policy into concrete configuration.

After this lesson, learners can:

- Distinguish `success`, `failure`, `skipped`, `canceled`, `timed out`, `unstable`, and `allowed failure` statuses.
- Design dependency graphs and execution conditions for each stage/job.
- Choose when to fail-fast versus when to continue to collect evidence.
- Use `always`/`finally`/`post` conditions to run cleanup, reporting, and artifact uploads.
- Use `continue-on-error` or `allow_failure` in a controlled way without masking errors.
- Distinguish retrying a step, retrying a job, and rerunning an entire pipeline.
- Configure quality gates, security gates, and deployment gates.
- Handle cancelled pipelines, timeouts, or lost runners.
- Design pipelines for pull requests, the main branch, and releases.
- Test conditional branches to ensure the pipeline responds correctly to each failure mode.

## 1. Why Are Continue-or-Stop Rules Needed?

A failed stage can impact multiple downstream tasks. For instance, if compilation fails, packaging cannot produce a valid artifact; yet the test report of an already-completed independent job still needs to be uploaded. If linting fails, you may still want unit tests to run so the pull request receives complete feedback. If integration tests fail, production deployment must be blocked even though artifact packaging succeeded.

Without clear rules, two categories of risk emerge:

- **Stopping too early:** losing logs, test reports, coverage, screenshots, or traces needed to investigate the root cause.
- **Continuing too broadly:** running tests or deploying an invalid artifact, wasting resources or creating release risk.

Decisions must be based on the stage's role, not merely on stage names or YAML file order.

### 1.1. Example Multi-Goal Pipeline

A pipeline might include:

1. Source checkout.
2. Compile/build.
3. Lint and static analysis.
4. Unit tests.
5. Integration tests.
6. Security scan.
7. Package artifact.
8. Upload test reports and logs.
9. Deploy to staging.
10. Smoke tests.
11. Promote to production.
12. Send notifications and clean up.

If lint and unit tests are independent, both can run even if one fails so developers get comprehensive feedback. If the build fails, integration tests requiring the compiled artifact must be skipped. Report upload should still run if any reports already exist. Deployment must be blocked if quality gates fail.

### 1.2. Execution Conditions Are Part of Pipeline Quality

A reliable pipeline specifies not only which commands to run, but also:

- Start conditions for each stage.
- Continuation conditions after a failure.
- Pipeline termination conditions.
- Tasks to run on failure or cancellation.
- Final status to report to branch protection or release systems.

A pipeline may execute every job to completion and still have to conclude `FAILED`. Completing orchestration does not equate to meeting quality standards.

## 2. Stage and Job Status Model

Before writing conditions, align on status semantics.

| Status | Meaning | Typical Impact |
|---|---|---|
| SUCCESS/PASSED | Task completed and met criteria | Can unblock downstream dependencies |
| FAILED | Task ran but failed criteria or command returned an error | Blocks dependent downstream tasks |
| SKIPPED | Did not run because condition or dependency was unmet | Must distinguish intentional skips from abnormal skips |
| CANCELED/ABORTED | Stopped by a user or the system | Must never count as pass |
| TIMED_OUT | Exceeded allowed duration | Usually treated as failure or a distinct error state |
| UNSTABLE/WARN | Issues found, but policy permits continuing | Must preserve warnings and severity |
| ALLOWED_FAILURE | Failure marked non-blocking for the pipeline | Must still observe actual outcome |
| BLOCKED/WAITING | Waiting for approval or resources | Pipeline has not finished |

Status names vary across CI platforms. For example, Jenkins has `UNSTABLE`, GitLab has `allow_failure`, and GitHub Actions tracks step `outcome` and `conclusion`. Never assume platforms share identical semantics.

### 2.1. Failure vs. Skipped

A job skipped because an `if` condition evaluated false does not mean the job passed. For example, integration tests may require a database service; if the database setup job is skipped, integration tests may be skipped by dependency.

In reports, distinguish:

- Intentional skips, e.g., production deployment runs only on release tags.
- Skips caused by upstream failure.
- Skips caused by misconfigured rules or expressions.
- Skips caused by user-selected workflow options.

### 2.2. Failure vs. Allowed Failure

Allowed failure lets the pipeline continue or avoids marking the entire pipeline failed under platform policy. However, the technical outcome of that step is still failure.

For example, an advisory security scan might not block a pull request, yet the report must still display the findings. Never relabel a result as success merely to keep the pipeline green.

### 2.3. Outcome vs. Conclusion

Some platforms record both a step's actual execution result and its conclusion after applying `continue-on-error`. When writing conditions, inspect the right field:

- `Outcome` reflects whether the executed command actually succeeded.
- `Conclusion` may reflect the status after applying a failure-allowing policy.

If you inspect `conclusion` to check for an allowed failure, the pipeline can miss actual failures.

## 3. Building a Dependency Graph

A dependency graph defines which stage requires results from which prior stage. This is the foundation for deciding whether to continue or stop.

### 3.1. Data and Artifact Dependencies

A stage requiring output from an earlier stage must declare an explicit dependency.

For example:

- Unit tests need compiled binaries.
- Integration tests need the application package and database.
- Container scans need the built image.
- Deployment needs a signed or registry-stored artifact.
- Smoke tests need deployment to finish.

If the build fails, downstream jobs needing the artifact cannot run validly. Independent jobs like linting or configuration checks can still run if source checkout succeeded.

### 3.2. Policy Dependencies

Some stages depend on policy even without depending on file outputs. For example:

- Production deployment depends on the security gate.
- Release promotion depends on approval.
- Package publishing depends on version/tag policy.
- Migrations depend on backup/pre-deploy checks.

Represent these conditions as explicit dependencies or gates rather than relying solely on declaration order.

### 3.3. Example Dependency Graph

~~~mermaid
flowchart TD
    A[Checkout] --> B[Build]
    A --> C[Lint]
    B --> D[Unit tests]
    B --> E[Integration tests]
    B --> F[Package]
    D --> G[Quality gate]
    E --> G
    C --> G
    F --> H[Upload artifact]
    G --> I{Gate passed?}
    H --> I
    I -->|Yes| J[Deploy staging]
    I -->|No| K[Stop release path]
    J --> L[Smoke tests]
    L --> M{Smoke passed?}
    M -->|Yes| N[Promote]
    M -->|No| O[Rollback or hold]
    D --> P[Publish reports]
    E --> P
    C --> P
~~~

This diagram illustrates dependency branches. In actual configuration, report collection must be designed to still run when test jobs fail or are skipped, within the bounds of generated artifacts.

### 3.4. Avoiding Overly Broad Dependencies

If every job depends directly on a single aggregate job, the pipeline becomes unnecessarily serialized. Add dependencies only where data or policy requires them. Independent tasks should run in parallel to shorten feedback loops.

## 4. Fail-Fast vs. Continue-to-Collect

The two primary strategies serve different goals.

### 4.1. Fail-Fast

Fail-fast stops early upon encountering an error that renders subsequent steps meaningless or unsafe.

Appropriate when:

- Source checkout fails.
- Dependencies fail to install.
- Compilation fails and there is no artifact to test.
- Migration prerequisites fail.
- A critical security gate is violated.
- Deployment preconditions are unmet.

Its advantage is saving resources and preventing invalid states. Its disadvantage is potentially losing feedback from independent checks if dependencies are modeled too broadly.

### 4.2. Continue-to-Collect

Continue-to-collect lets independent jobs keep running to gather more results even when one job fails.

Appropriate when:

- Lint and unit tests are independent.
- Multiple test suites can run against the same source artifact.
- Security scans and license scans do not depend on test outcomes.
- Reports, logs, screenshots, and traces must be uploaded after failure.
- Cleanup or notifications must run after the pipeline finishes.

Continuing to collect evidence does not mean permitting release. The pipeline must still conclude failure if mandatory gates do not pass.

### 4.3. Choosing a Strategy by Stage

| Stage | When Upstream Fails | Rationale |
|---|---|---|
| Checkout | Stop branches needing source | No input available |
| Build/compile | Stop tests needing binaries | No valid artifact |
| Lint | Can continue independent tests | Need comprehensive feedback |
| Unit tests | Can continue integration/security if inputs are valid | Gather additional results |
| Integration tests | Block release gate | Verifies integrated behavior |
| Security scan | Depends on severity and policy | May be advisory or blocking |
| Report upload | Attempt to run always | Preserve evidence |
| Cleanup | Run when safe and runner is available | Reclaim resources |
| Deploy | Stop if gates fail | Avoid releasing defective artifacts |
| Rollback | Run only when deploy already changed state needing reversal | Restore state |
| Notification | Run after final result is known | Report accurate status |

## 5. Classifying Failures by Severity

Not all errors should be treated alike. A useful policy classifies failures by impact.

### 5.1. Blocking Failures

Failures that must block downstream steps or release:

- Build fails to produce an artifact.
- Mandatory unit/integration tests fail.
- Security findings exceed blocking thresholds.
- Artifact signature or provenance is invalid.
- Deployment preconditions fail.
- Post-deploy smoke tests fail.

### 5.2. Advisory Failures

Failures permitted to continue under policy, yet must remain visible:

- Lint warnings below the blocking threshold.
- Slight coverage drop below a warning threshold.
- Minor performance regression not exceeding the release-blocking threshold.
- Temporary failure in a dependency update check.
- Non-blocking security scan during policy rollout trials.

Advisories must have an owner, expiration date, and remediation plan. Otherwise, `continue-on-error` becomes a mechanism for permanently ignoring errors.

### 5.3. Infrastructure Failures

Failures caused by runners, networking, registries, databases, or CI services:

- Runner loses connectivity.
- Artifact registry is temporarily unavailable.
- Database service container fails to start.
- Dependency registry rate limiting.
- Out of disk space.
- Timeout caused by runner resource contention.

Do not automatically classify infrastructure failures as flaky tests. Use logs and metrics to identify the root cause. Retries are appropriate only when operations can be repeated safely.

### 5.4. Policy Matrix

| Failure | Continue Collecting? | Block Deploy? | Action |
|---|---|---|---|
| Build fails | Can run independent diagnostics | Yes | Stop jobs needing the artifact |
| Unit test fails | Yes | Yes | Upload reports, block gate |
| Lint warning | Yes | Per threshold | Record advisory |
| Critical security finding | Can run reports | Yes | Block release, create finding |
| Optional scan timeout | Yes | Per policy | Bounded retry or advisory |
| Artifact upload fails | Attempt mirror/report | Yes if artifact is required for release | Report evidence incomplete |
| Staging deploy fails | Run diagnostics | Yes | Hold or clean up deployment |
| Smoke test fails | Collect evidence and roll back if needed | Yes | Do not promote |
| Notification fails | Pipeline already has outcome | Does not alter quality result if notification is configured non-blocking | Retry notification separately and log delivery error |

## 6. Stage Execution Conditions Based on Dependencies

Conditions should clearly express what a job requires.

### 6.1. Run When All Dependencies Succeed

This is the default behavior on many CI platforms: a downstream job runs only if required dependencies succeeded and other conditions hold.

Examples:

- Deploy runs only when build, tests, scans, and packaging all pass.
- Promote runs only when staging deploy and smoke tests succeed.

### 6.2. Run When a Dependency Fails

A diagnostics job may need to run after failure:

- Collect container logs.
- Capture service status.
- Upload test reports.
- Generate summaries.
- Collect browser traces.

This job needs a condition to run regardless of dependency outcome, while still verifying inputs exist before using them.

### 6.3. Run When at Least One Condition Is Met

Some pipelines have multiple artifact sources or multiple suites. An aggregation step may run if at least one report exists. However, explicitly note which reports are missing due to upstream failures and which are not applicable.

### 6.4. Use Explicit Conditions for Releases

Never base deployment on a vague condition like "the pipeline was not canceled." A release gate should explicitly verify:

- The build artifact exists.
- Required test suites succeeded.
- Security gates passed.
- The artifact is signed/identified.
- Branch/tag matches policy.
- Approvals are granted if required.
- The target environment is in a deployable state.

## 7. Cleanup, Reporting, and Artifacts Must Run After Failure

A common mistake is placing report upload right after a test job using the default `success` condition. When tests fail, the upload gets skipped and the evidence disappears.

### 7.1. Distinguishing Cleanup from Release Work

| Task | Can Run After Failure? | Condition |
|---|---|---|
| Upload JUnit/XML reports | Yes | Report files exist |
| Upload screenshots/traces | Yes | Artifacts were generated and permitted for storage |
| Collect container logs | Yes | Runner/service is still reachable |
| Stop test containers | Yes | Safe cleanup |
| Delete test namespace | Yes | Ownership verified |
| Send notifications | Yes | Final pipeline result available |
| Deploy to production | Never via a bare `always` condition | All required gates passed |
| Promote release | Never | Valid approvals and gates |

### 7.2. Cleanup Must Be Safe and Idempotent

Cleanup may be invoked multiple times due to retries, reruns, or job termination. Design it to:

- Delete strictly by run ID or test namespace.
- Never delete resources outside its ownership.
- Be repeatable without secondary errors.
- Enforce timeouts and logging.
- Log orphan resources if cleanup does not complete.

### 7.3. Always Preserve the Original Failure

If tests fail and cleanup also fails, the primary result must still reflect the test failure. Record the cleanup failure separately so the root cause is not obscured.

A good report surfaces both:

- Primary failure: integration test failed.
- Secondary failure: cleanup could not delete test namespace.

## 8. Retries and Continuation Conditions

Retries can recover from transient errors, but they can also hide defects or duplicate side effects.

### 8.1. When Is Retrying Appropriate?

- Dependency downloads encounter transient network errors.
- Runners or services hit recoverable startup failures.
- APIs return 429/503 and contracts permit retries.
- Test infrastructure experiences recognized transient errors.

Do not retry indefinitely or retry deterministic errors such as wrong assertions, compile errors, schema mismatches, or security policy violations.

### 8.2. Retries Must Be Bounded

A retry policy should define:

- Maximum attempt count.
- Which error classes are retryable.
- Backoff and jitter.
- Per-attempt timeout.
- Total retry budget/duration.
- Stopping criteria.
- How per-attempt reports are retained.

Example:

~~~text
Attempt 1 -> transient network error
Wait with backoff
Attempt 2 -> transient network error
Wait with backoff
Attempt 3 -> success
Final status -> recovered, retry observed
~~~

The final status may pass under policy, yet the retry count must be recorded to track stability.

### 8.3. Retrying a Job Can Repeat Side Effects

If a deploy job partially modifies an environment and then fails, retrying the whole job may redeploy or duplicate migrations. Verify each operation's idempotency and current state before retrying.

### 8.4. Never Use Retries to Paint the Pipeline Green

If a test passes on retry, reports must still show the initial failure. Flaky tests can be marked `flaky`/`recovered` per policy, without erasing failure history.

## 9. Timeouts and Cancellations

Failures due to timeouts and pipeline cancellations require dedicated handling.

### 9.1. Step/Job-Level Timeouts

Timeouts can occur during:

- Build/test commands.
- Jobs waiting for a runner.
- Jobs waiting for an environment.
- Deploys waiting for health checks.
- Approvals waiting for humans.
- Artifact uploads.

Set timeouts aligned with SLAs and distinguish per-operation timeouts from overall pipeline timeouts.

### 9.2. Cancellation

When a user cancels a pipeline or a job is canceled by an upstream event, not every task should keep running. Short cleanup may be warranted, but heavy tasks or new releases must not start.

On some platforms, `always` conditions can still be evaluated after cancellation. For cleanup, choose appropriate conditions so resource reclamation is not skipped, while avoiding jobs that hang indefinitely.

### 9.3. Cleanup When a Runner Is Lost

If a runner process is killed or loses connectivity, `finally`/`post` hooks may not execute. Add TTLs, leases, or scheduled janitors to clean up orphaned test resources. Never depend solely on in-process cleanup.

## 10. Configuring Quality Gates

A quality gate is the set of conditions determining whether the pipeline can advance to higher-risk steps.

### 10.1. Example Test Gates

Requirements may include:

- Build succeeds.
- Required unit tests pass.
- Required integration tests pass.
- No unapproved test failures exist.
- Coverage meets thresholds.
- Test reports are generated and parsed cleanly.
- No flaky tests exceed policy thresholds if enforced by the organization.

### 10.2. Security and Dependency Gates

Gates may evaluate:

- Critical/high vulnerabilities.
- License policies.
- Secret scans.
- Container image scans.
- Artifact signatures/provenance.
- Dependency policies.

Distinguish a scan that did not run, a scan that ran with zero findings, and a scan that failed due to infrastructure. Never interpret "no report" as "no vulnerabilities."

### 10.3. Performance Gates

Performance gates may rely on:

- p95/p99 latency.
- Error rate.
- Throughput.
- Resource utilization.
- Regression relative to baseline.
- Per-endpoint or per-workload thresholds.

Do not rely on a single measurement if the test environment is noisy. Record baselines, workloads, runner sizes, and measurement confidence.

### 10.4. Separating Warning and Blocking Thresholds

| Outcome | Threshold | Action |
|---|---|---|
| Coverage | Meets minimum threshold | Pass |
| Coverage | Below warning threshold | Warning, monitor |
| Coverage | Below mandatory threshold | Fail gate |
| Security | Critical finding | Block |
| Security | Validly waived finding | Pass with exception |
| Performance | Minor regression | Advisory |
| Performance | Exceeds release threshold | Block |

Exceptions require rationale, an owner, and an expiration date; never let waivers exist indefinitely.

## 11. Deployment, Promotion, and Rollback Conditions

Deployment modifies live environments and therefore requires strict conditions.

### 11.1. Deploying to Staging

Staging deployment can run when:

- The build artifact exists and matches the commit.
- Required test gates passed.
- The artifact is stored in a deterministic location.
- Environment locks or deployment concurrency allow it.
- Required configurations/secrets are ready.
- Migration preconditions pass.

If build or test gates fail, staging deployment should run only for an approved diagnostic purpose in an isolated environment.

### 11.2. Promoting to Production

Production promotion typically requires:

- Staging deployment succeeded.
- Smoke/acceptance tests passed.
- Security gates passed.
- Artifact identity did not change between staging and production.
- Required approvals are granted if mandated by policy.
- Change window/environment lock is valid.

Do not rebuild the artifact at promotion time if the goal is to release the exact tested artifact. Promoting the same artifact digest minimizes cross-environment drift.

### 11.3. Rollback

Rollback should run only when a deployment already modified state needing recovery. Conditions must determine:

- How far deployment started or completed.
- Whether the previous version is available.
- Whether migrations are rollback-compatible.
- Whether data migrations require a forward-fix instead.
- Which health checks trigger rollback.
- How rollback success is verified.

Never place rollback inside a generic `always` block if deployment never ran; instead, key off explicit deployment states or outcomes.

### 11.4. Post-Deploy Smoke Test Failure

If smoke tests fail:

1. Retain logs and deployment metadata.
2. Block promotion.
3. Inspect health and blast radius.
4. Roll back or hold staging per policy.
5. Verify the running version after rollback.
6. Report outcomes with artifact and trace links.

Never treat a successful rollback as a passing smoke test. The pipeline must still record that the release candidate failed.

## 12. GitHub Actions: Continue and Stop Conditions

GitHub Actions provides `if` expressions, status check functions, `needs` job dependencies, and `continue-on-error`. Each serves a distinct purpose.

### 12.1. Default Dependency Behavior

A job with `needs` typically runs only when its dependencies succeed, unless an `if` condition overrides that behavior.

~~~yaml
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./mvnw -B package

  unit-tests:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - run: ./mvnw -B test
~~~

If `build` fails, `unit-tests` is skipped because there is no valid binary to run. This is dependency-driven fail-fast.

### 12.2. Running Report Collection Regardless of Test Failure

~~~yaml
  unit-tests:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - run: ./mvnw -B test
      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: unit-test-reports
          path: target/surefire-reports/
          if-no-files-found: ignore
~~~

`always()` ensures the upload step is evaluated even if the preceding test step failed or was skipped. However, verify paths and record missing reports; an upload step passing does not turn the test job green if the test command failed.

### 12.3. Continuing Independent Jobs After Failure

~~~yaml
  lint:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - run: npm run lint

  integration-tests:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - run: ./mvnw -B verify -Pintegration
~~~

`lint` and `integration-tests` both depend on `build` but not on each other. If `lint` fails, `integration-tests` can still run. An aggregate gate downstream will then decide the final result.

### 12.4. Aggregate Gate

~~~yaml
  quality-gate:
    needs: [lint, unit-tests, integration-tests]
    if: needs.lint.result == 'success' && needs.unit-tests.result == 'success' && needs.integration-tests.result == 'success'
    runs-on: ubuntu-latest
    steps:
      - name: Confirm required jobs passed
        run: echo "All required jobs succeeded"

  deploy-staging:
    needs: quality-gate
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/deploy-staging.sh
~~~

The gate job runs only when all required jobs return `success`. If any dependency fails or is skipped, both the gate and `deploy-staging` are skipped, while the workflow preserves the original failure of the required job. Report collection should be a separate job with `always()` so it does not depend on this gate. Explicitly define how intentionally skipped jobs are handled; never assume every skip counts as a pass.

### 12.5. Step-Level `continue-on-error`

~~~yaml
      - name: Optional dependency audit
        id: audit
        continue-on-error: true
        run: ./scripts/optional-audit.sh
      - name: Report audit warning
        if: steps.audit.outcome == 'failure'
        run: echo "Optional audit failed; see logs"
~~~

`continue-on-error` lets the workflow keep running even if the step fails. Check `outcome` to detect whether the command actually failed; `conclusion` may have been rewritten to `success` by `continue-on-error`.

Use this only for advisory checks. If the audit is a mandatory gate, do not set `continue-on-error`.

### 12.6. Failure, Success, and Cancellation Conditions

GitHub Actions offers status check functions such as `success()`, `failure()`, `cancelled()`, and `always()`. Use them to branch logic:

~~~yaml
      - name: Collect diagnostics after failure
        if: failure()
        run: ./scripts/collect-diagnostics.sh

      - name: Cleanup after non-canceled run
        if: ${{ !cancelled() }}
        run: ./scripts/cleanup-test-resources.sh
~~~

Test behavior when jobs are canceled and measure cleanup duration. Never use `always()` for deployments or tasks that could hang when dependencies fail or cancel.

## 13. GitLab CI: `when`, `allow_failure`, and `needs`

GitLab CI uses `stages`, `needs`, `when`, and `allow_failure` to control pipeline flow.

### 13.1. Default Stage-Based Stopping

By default, when a job in a stage fails without `allow_failure`, subsequent stages are blocked. This suits mandatory build/test gates.

~~~yaml
stages:
  - build
  - test
  - package
  - deploy

build:
  stage: build
  script:
    - ./mvnw -B package

unit_tests:
  stage: test
  script:
    - ./mvnw -B test
~~~

### 13.2. `allow_failure` for Advisory Jobs

~~~yaml
lint_advisory:
  stage: test
  script:
    - npm run lint
  allow_failure: true
~~~

The job is permitted to fail without blocking the pipeline under GitLab semantics. Still, the job shows a warning/allowed-failure state. Use only for advisories with an owner and remediation plan.

### 13.3. Running Jobs When the Pipeline Has Failures

~~~yaml
collect_reports:
  stage: package
  when: always
  script:
    - ./scripts/collect-reports.sh
  artifacts:
    when: always
    paths:
      - reports/
      - logs/
~~~

`when: always` allows the job to be scheduled regardless of earlier job statuses, subject to GitLab cancellation and pipeline rules. `artifacts: when: always` instructs GitLab to upload artifacts even when the job script fails. The two settings operate at different layers: running the job versus uploading artifacts.

### 13.4. DAG Dependencies with `needs`

~~~yaml
unit_tests:
  stage: test
  needs: [build]
  script:
    - ./mvnw -B test

security_scan:
  stage: test
  needs: [build]
  script:
    - ./scripts/security-scan.sh

quality_gate:
  stage: package
  when: always
  needs:
    - unit_tests
    - security_scan
  script:
    - ./scripts/evaluate-quality-gate.sh
~~~

With `needs`, pipelines run jobs as a DAG instead of waiting for entire prior stages. Verify behavior when dependencies fail or use `allow_failure`, and ensure `quality_gate` reads actual job outcomes.

### 13.5. Manual Jobs and Approvals

Manual jobs can serve as approval or deployment steps. Distinguish optional manual jobs from blocking manual jobs. Set `allow_failure` and `when: manual` according to policy so required approvals are never accidentally treated as optional.

## 14. Jenkins Declarative Pipeline: `post`, `catchError`, and Stage Result

Jenkins controls continuation and results via `post`, `catchError`, `warnError`, `when`, and stage results.

### 14.1. Always-Run `post` for Evidence Collection

~~~groovy
pipeline {
  agent any
  stages {
    stage('Test') {
      steps {
        sh './mvnw -B verify'
      }
    }
  }
  post {
    always {
      junit testResults: 'target/surefire-reports/*.xml', allowEmptyResults: true
      archiveArtifacts artifacts: 'logs/**,screenshots/**',
                       allowEmptyArchive: true
    }
    failure {
      echo 'Pipeline failed; diagnostics were archived.'
    }
    cleanup {
      sh './scripts/cleanup-test-resources.sh'
    }
  }
}
~~~

`post` executes blocks based on pipeline status. `always` collects reports; `failure` handles failed pipelines; `cleanup` is the appropriate place for teardown in Declarative Pipelines. If the runner is lost or the agent is killed, `post` actions may still fail to finish.

### 14.2. Continuing After an Advisory Stage

~~~groovy
stage('Optional analysis') {
  steps {
    catchError(buildResult: 'UNSTABLE', stageResult: 'UNSTABLE') {
      sh './scripts/optional-analysis.sh'
    }
  }
}
~~~

`catchError` lets the pipeline keep running while marking the stage `UNSTABLE`. Choose `buildResult` and `stageResult` per policy. Never set `buildResult` to `SUCCESS` if the failure should block release.

If an advisory failure turns the build `UNSTABLE`, the deploy stage must explicitly verify that the build result is still `SUCCESS`. Never assume pipeline continuation implies release permission.

### 14.3. Warn Instead of Fail for Advisory Checks

~~~groovy
stage('Style advisory') {
  steps {
    warnError('Style check reported warnings') {
      sh 'npm run lint'
    }
  }
}
~~~

`warnError` lets the pipeline continue while surfacing a warning state. If lint is a mandatory quality gate, run the command directly so the stage fails and blocks downstream steps.

### 14.4. Stage Conditions

Use `when` to restrict stages by branch, tag, parameter, or status. Deployment conditions must verify branch/tag and validated gates; never rely solely on whether an earlier stage was skipped.

## 15. Designing Pipelines for Pull Requests, Main, and Releases

Not every pipeline type needs the same policy.

### 15.1. Pull Requests

Goal is fast, sufficient feedback:

- Build and unit tests are blocking.
- Lint/static analysis can be blocking or advisory depending on policy.
- Critical integration tests run if infrastructure is ready.
- Security scans run and display findings.
- Report uploads are always attempted.
- No production deployment.

Run independent tests in parallel so they do not stop early after a lint failure, then use an aggregate gate to block merging.

### 15.2. Main Branch

Goal is verifying integration and producing releasable artifacts:

- Required test suites must pass.
- Security and license gates follow policy.
- Artifacts are versioned and stored in a registry.
- Staging deployment runs only after quality gates pass.
- Smoke tests verify the deployment.
- Reports and notifications are stored.

### 15.3. Release Pipeline

Releases require strict gates:

- Immutable artifact identity.
- Valid signature/provenance.
- Required tests and security scans pass.
- Mandatory approvals.
- Deployment concurrency/locks.
- Health checks and smoke tests.
- Rollback/hold when health gates fail.
- Final outcomes and evidence are archived.

Never let an advisory failure silently become a blocking exception—or vice versa—without explicit policy.

## 16. Managing Final Pipeline Status

The pipeline needs an aggregate outcome easily understood by humans and downstream systems.

### 16.1. Aggregate Outcome

Reference rule set:

| Condition | Pipeline Result |
|---|---|
| All required stages pass | SUCCESS |
| Any required stage fails | FAILURE |
| Only approved advisory failures occurred | SUCCESS or UNSTABLE per policy |
| Required stage unexpectedly skipped | FAILURE or BLOCKED |
| Pipeline canceled | CANCELED |
| Waiting for approval | WAITING/BLOCKED |
| Evidence upload fails while tests pass | Per evidence policy; warn prominently |
| Deploy fails after gates pass | FAILURE |

### 16.2. Do Not Let the Report Stage Overwrite Primary Status

An aggregation or notification stage may succeed after tests fail. The pipeline result must remain failure.

Keep separate records for:

- Individual stage outcomes.
- Quality gate outcomes.
- Artifact upload outcomes.
- Deploy/rollback outcomes.
- Overall pipeline outcome.

### 16.3. Human-Readable Summary

The summary should show:

- Which stages passed/failed/skipped/canceled.
- Which failures are blocking vs. advisory.
- Which gates failed.
- Whether deployment ran.
- Where artifacts/reports are stored.
- Which retries occurred.
- What next action is required.

Never print just "Pipeline failed"; provide the cause and links to evidence.

## 17. Testing the Pipeline Conditional Rules

Pipeline conditions themselves must be tested. A wrong expression can allow deployment after failure or skip needed reports.

### 17.1. Building a Scenario Matrix

| Scenario | Build | Unit | Security | Report | Expected Deploy |
|---|---|---|---|---|---|
| All pass | Pass | Pass | Pass | Runs | Permitted |
| Build fails | Fail | Skip | Skip or diagnostics | Runs if logs exist | Blocked |
| Unit fails | Pass | Fail | May continue | Runs | Blocked |
| Advisory scan fails | Pass | Pass | Allowed failure | Runs | Per policy |
| Critical scan fails | Pass | Pass | Fail | Runs | Blocked |
| Report upload fails | Pass | Pass | Pass | Fail | Per evidence policy |
| Pipeline canceled | Running | Canceled | Canceled | Bounded cleanup | No deploy |
| Smoke test fails | Pass | Pass | Pass | Runs | Rollback/hold |

### 17.2. Testing Each Branch

Create a test pipeline or sandbox workflow with commands simulating exit codes:

~~~bash
# Simulate an intentional stage failure
exit 1
~~~

Never inject simulated failures into real release pipelines. Use test branches, test workflows, or sandbox environments to verify conditional paths.

### 17.3. Testing Skipped Dependencies

Create a scenario where a job is skipped due to a branch condition and verify that the gate handles it properly. A skipped required job must not count as passing if policy mandates it run.

### 17.4. Testing Cancellations and Timeouts

Verify:

- Canceling while tests are running.
- Canceling during deployment.
- Timing out while waiting for an environment.
- Agent disconnection.
- Whether cleanup executes.
- Whether orphan resources are reclaimed by TTL janitors.

## 18. Observability, Logs, and Evidence for Pipeline Failures

A pipeline can continue after failure to collect evidence, provided the evidence is structured.

### 18.1. Metadata to Retain

| Field | Purpose |
|---|---|
| `run_id` | Identifies the pipeline execution |
| `commit`/`branch`/`tag` | Source revision |
| `stage`/`job`/`step` | Failure location |
| `attempt` | Execution/retry attempt |
| `runner` | OS, image, CPU/RAM quota |
| `start`/`end` | Timestamps and timezone |
| `exit_code` | Command return code |
| `outcome`/`conclusion` | Actual outcome vs. post-policy outcome |
| `dependency_results` | Upstream statuses |
| `artifact_refs` | Logs, reports, traces, packages |
| `gate_decision` | Pass/block/advisory and rationale |
| `deployment_id` | Associated deployment if applicable |

### 18.2. Example Failure Manifest

~~~yaml
run_id: CI-1842
commit: 7f3a2c1
branch: feature/checkout
pipeline_result: FAILURE
stages:
  build:
    status: SUCCESS
  unit_tests:
    status: FAILURE
    exit_code: 1
    attempt: 1
  security_scan:
    status: SUCCESS
  report_upload:
    status: SUCCESS
  deploy_staging:
    status: SKIPPED
quality_gate:
  result: BLOCKED
  reasons:
    - required_unit_tests_failed
evidence:
  junit_report: reports/junit.xml
  test_log: logs/unit-tests.log
  security_report: reports/security.json
~~~

This is an illustrative structure. Values must come from the actual run. Never record `pipeline_result: SUCCESS` merely because `report_upload` or notifications passed.

### 18.3. Linking to Defects

Defects should record:

- Pipeline run URL/ID.
- Commit and branch.
- Stage/job/step.
- Exit code and attempt.
- Expected/actual behavior.
- Logs/test reports.
- Artifact or deployment ID.
- Correlation ID if available.
- Whether the policy gate blocked or allowed continuation.

## 19. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using `always` for deploy | Deploy runs despite upstream failure | Use explicit required gates |
| Using `continue-on-error` on required tests | Pipeline turns green even when tests fail | Apply only to advisory checks |
| Uploading reports on default `success` | Reports lost when tests fail | Use `always` / `artifacts: when: always` |
| Confusing allowed failure with true pass | Masks poor quality | Store actual outcome and policy status separately |
| Overly broad downstream dependencies | Independent tests get skipped | Design DAG around true dependencies |
| Not checking skipped required jobs | Gate passes with missing tests | Verify statuses and expected execution |
| Retrying all error types | Repeats side effects and bloats runtime | Retry by error class and idempotency |
| Cleanup failure overwriting primary failure | Misleads triage | Record primary and secondary failures separately |
| Ignoring cancellations | Orphaned resources | TTLs, janitors, and bounded cleanup |
| Gate checking only job summary | Misses allowed failures | Inspect actual outcomes |
| Promoting rebuilt artifacts | Differs from tested artifact | Promote the exact digest |
| Not testing pipeline expressions | Release path may misfire | Test all failure scenarios |

## 20. Continue-or-Stop Condition Review Checklist

### Dependencies and Gates

- [ ] Every stage has explicit dependencies.
- [ ] Independent tests can continue collecting feedback when appropriate.
- [ ] Downstream jobs requiring artifacts are blocked when upstream builds fail.
- [ ] Required test/security gates are defined.
- [ ] Deploy runs only when all mandatory conditions pass.
- [ ] Skipped required jobs are never counted as passing.

### Failure Handling

- [ ] Blocking and advisory failures are distinguished.
- [ ] `continue-on-error`/`allow_failure` is used only intentionally.
- [ ] Actual outcomes are preserved.
- [ ] Retries have limits, backoff, and eligibility conditions.
- [ ] Timeouts and cancellations have defined policies.
- [ ] Cleanup/reporting runs after failure whenever possible.
- [ ] Cleanup failures never mask the primary failure.

### Artifacts and Releases

- [ ] Report uploads run even when tests fail.
- [ ] Missing artifacts are clearly surfaced.
- [ ] Releases use verified artifact identities.
- [ ] Approvals and environment locks are verified.
- [ ] Smoke test failures block promotion and trigger rollback/hold per policy.
- [ ] Rollback outcomes are verified independently.

### Observability and Reproducibility

- [ ] Run ID, commit, stage, attempt, and exit code are recorded.
- [ ] Dependency results and gate decisions include reasons.
- [ ] Logs/reports/artifacts are linked.
- [ ] Fail/skip/cancel/timeout branches have been tested.
- [ ] Summaries distinguish primary and secondary failures.

## 21. Pipeline Gating Operational Metrics

| Metric | Meaning | Usage |
|---|---|---|
| Pipeline failure rate | Percentage of failed pipelines | Track overall stability |
| Stage failure rate | Failure rate per stage | Spot bottlenecks and error clusters |
| Failure detection latency | Time from commit to detecting failure | Evaluate feedback speed |
| Time to evidence | Time until reports/logs are available after failure | Improve artifact collection |
| Allowed failure count | Number of failures allowed to continue | Detect accumulating advisories |
| Required stage skip rate | Percentage of required stages skipped | Catch broken expressions/dependencies |
| Retry recovery rate | Percentage of retries recovering cleanly | Evaluate transient issues |
| Retry amplification | Increased failures or load due to retries | Detect retry storms |
| Artifact completeness | Percentage of failures with full reports/logs | Assess evidence paths |
| Deploy blocked rate | Percentage of releases blocked by gates | Monitor pre-deploy quality |
| Rollback success rate | Percentage of rollbacks completed and verified | Assess recovery capability |
| Gate override/waiver count | Number of gate bypasses via exceptions | Control risk and quality debt |

Do not optimize a pipeline solely by pass rate. If the pass rate rises because jobs were converted to allowed failures, quality may actually be degrading. Read metrics alongside gate decisions, retries, and waivers.

## 22. Key Operational Principles to Remember

- Design the dependency graph around real data and policy requirements.
- Fail fast when downstream jobs lack valid inputs or cannot run safely.
- Let independent jobs continue when feedback collection is valuable.
- Always attempt to retain reports, logs, and artifacts after failures.
- Distinguish `failure`, `skipped`, `canceled`, `timeout`, and `allowed failure`.
- Never let `always` replace release gate conditions.
- Bound retries and apply them only to safely recoverable errors.
- Preserve the original failure even when cleanup or upload also fails.
- Deploy/promote only when required gates and approvals succeed.
- Test the workflow's fail, skip, cancel, and timeout branches.
- Record stage results, attempts, gate reasons, and artifact references.
- Monitor allowed failures and waivers so they never become quality bypasses.

A well-designed pipeline continues long enough to gather evidence, yet advances to release only when every mandatory condition is met. When dependencies, failure policies, cleanup, and deployment gates are explicitly modeled, the pipeline delivers comprehensive feedback while safeguarding released artifact quality.
