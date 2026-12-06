# Enforcing Quality Gates Before Publishing or Deploying

A CI/CD pipeline needs a clear decision point before creating a release or deploying an application. At this point, the team verifies that mandatory checks have passed: tests succeed, coverage meets thresholds, code analysis stays within permitted error limits, and no unaddressed critical security vulnerabilities remain. These conditions are commonly called **quality gates**.

This lesson belongs to the **Testing and Quality** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module teaches how to design GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on defining, enforcing, and verifying quality conditions before publishing or deploying.

## Objectives

After this lesson, you can:

- Explain the role of quality gates and distinguish them from merely generating reports.
- Select verification criteria aligned with application risk.
- Use exit codes, `allow_failure`, `rules`, `needs`, and stages to block release flows.
- Configure coverage thresholds and automatable quality/security checks.
- Ensure mandatory jobs are not unintentionally skipped.
- Combine successful pipelines with merge checks, protected branches, and protected environments.
- Investigate cases where a pipeline is green even though quality criteria were not actually met.

## 1. What Is a Quality Gate?

A quality gate is the set of conditions that must be satisfied before a pipeline is permitted to proceed to a critical action, such as packaging a release, publishing a package, or deploying. Each condition must have an unambiguous evaluation method and a machine-checkable outcome.

For example, a project may enforce:

| Condition | Measurement | Action When Unmet |
| --- | --- | --- |
| Unit/integration tests | Test runner exits non-zero or reports failed tests | Stop pipeline |
| Coverage | Overall coverage is at least 85% | Stop pipeline |
| Static analysis | Zero new blocker/critical issues | Stop pipeline or require an approved exception |
| Security scan | Zero unaccepted critical vulnerabilities | Block publish/deploy |
| Build/package validation | Package builds cleanly with valid metadata and checksums | Do not release package |
| License/dependency policy | Dependencies comply with approved licenses and versions | Stop pipeline or require approval |

Exact thresholds should reflect the product's architecture, risk profile, and testability. Never copy a coverage percentage or severity threshold from another project without understanding its impact.

## 2. Reports Do Not Automatically Become Quality Gates

GitLab can render JUnit, coverage, Code Quality, and security reports inside pipelines or merge requests. However, **having a report does not mean quality conditions were enforced**.

For example:

- `coverage:` in `.gitlab-ci.yml` extracts a coverage percentage from job logs for display. It does not enforce a minimum threshold.
- `artifacts:reports:coverage_report` lets GitLab parse Cobertura or JaCoCo files for line-by-line coverage display. It does not fail the job if coverage is below 85%.
- `artifacts:reports:junit` displays test cases. Jobs normally fail because the test runner returns a non-zero exit code, not merely because GitLab received XML.
- `artifacts:reports:codequality` displays quality findings. You need an explicit threshold check or policy deciding which findings fail the pipeline.
- Security reports record findings. Whether findings block the pipeline depends on the analyzer, job configuration, vulnerability policies, or enforcement mechanism in use.

To establish a gate, the tool or script must emit a decisive outcome: exit code `0` when satisfied, non-zero exit code when mandatory rules are violated. Gate jobs must be configured so failures fail the pipeline.

## 3. Selecting Verifiable Quality Conditions

A strong quality gate answers four questions:

1. **What is measured?** For example, passing tests, line coverage, critical vulnerabilities, or new bugs.
2. **What is the threshold?** Use explicit numbers or rules with a defined measurement scope.
3. **What is the data source?** Test reports, coverage XML, scanner reports, or build outputs.
4. **What happens on failure?** The job fails, the pipeline halts, or an approved time-bound exception is required.

Example starter policy:

| Category | Example Condition | Applicable Scope |
| --- | --- | --- |
| Tests | All mandatory tests must pass | Merge requests and release branches |
| Coverage | Overall coverage at least 85%; no regression beyond agreed tolerance | Coverage-measurable code |
| Static analysis | Zero new blocker-level errors | Merge requests |
| Security | Zero unresolved/unexempted critical findings | Before publish or deploy |
| Package | Verifiable artifacts matching exact version and commit | Release pipelines |

Overall coverage can mask untested critical modules. For high-risk systems, add per-module rules, branch coverage, or tests covering critical business flows. Document excluded files—such as generated code—so runs stay consistent.

## 4. Using Job Status to Block the Pipeline

In GitLab, mandatory jobs must fail when quality conditions are not met. `allow_failure: false` makes explicit that job errors are not warnings to ignore.

```yaml
unit_tests:
  stage: test
  script:
    - ./ci/run-tests.sh
    - ./ci/export-coverage-report.sh coverage.xml
  artifacts:
    paths:
      - coverage.xml
    expire_in: 1 week
  allow_failure: false

security_gate:
  stage: quality
  script:
    - ./ci/check-security-policy.sh
  allow_failure: false
```

`allow_failure` normally defaults to `false` for regular jobs, yet declaring it explicitly on release-deciding jobs improves clarity. Setting `allow_failure: true` allows a job to fail while the pipeline still counts as successful, which is unsuitable for mandatory checks.

Pay special attention to `when: manual`: manual jobs declared directly at the job level typically default to `allow_failure: true`, whereas manual jobs created inside `rules` follow different defaults. If a manual approval step must block the pipeline until executed, explicitly set `allow_failure: false` and verify actual pipeline status behavior.

Never turn a mandatory gate into `when: manual` with `allow_failure: true`, or the pipeline can turn green before an operator performs the check.

## 5. Enforcing Actual Coverage Thresholds

The `coverage` keyword uses a regex to extract percentages from logs, while `coverage_report` lets GitLab render line-level coverage. To fail the pipeline on low coverage, configure the test/coverage tool or a verification script to return a non-zero exit code below the threshold.

Example with Python and `pytest-cov`:

```yaml
unit_tests:
  stage: test
  image: python:3.12
  script:
    - pip install pytest pytest-cov
    - pytest --cov=src --cov-report=term --cov-report=xml:coverage.xml
    - coverage report --fail-under=85
  coverage: '/TOTAL\s+\d+\s+\d+\s+(\d+(?:\.\d+)?%)/'
  artifacts:
    when: always
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage.xml
    paths:
      - coverage.xml
    expire_in: 1 week
  allow_failure: false
```

In this example, `coverage report --fail-under=85` fails the command if total coverage drops below 85%. The `coverage` regex only lets GitLab parse the percentage from logs. The XML file is declared so GitLab renders line coverage. If the project uses another tool, substitute its native threshold option or a script that parses the report and returns the proper exit code.

When setting thresholds, specify:

- Whether you measure line coverage, branch coverage, or another metric.
- Whether the target covers the entire repository or only new/modified code.
- Whether generated code, migrations, or adapters are excluded.
- Whether the threshold aligns with the current baseline and quality improvement plan.

Never configure only the regex and assume a coverage gate is active. Run a test below threshold to verify the job truly fails.

## 6. Gates for Code Quality and Static Analysis

Static analysis uncovers potential bugs, code smells, excessive complexity, or convention violations. Tools typically generate reports and exit codes depending on configuration. If the goal is blocking only new bugs or blocker-level errors, configure the analyzer or a wrapper script to evaluate results against agreed policy.

Example:

```yaml
code_quality_gate:
  stage: quality
  script:
    - ./ci/run-code-quality.sh
    - ./ci/enforce-code-quality-policy.sh --fail-on blocker
  artifacts:
    when: always
    reports:
      codequality: gl-code-quality-report.json
    paths:
      - gl-code-quality-report.json
    expire_in: 1 week
  allow_failure: false
```

Both scripts are repository-managed wrappers. `run-code-quality.sh` must generate a report matching the expected schema; `enforce-code-quality-policy.sh` must parse findings and exit non-zero on policy violations. The filenames and `--fail-on` flag in this example represent an internal script interface rather than universal syntax across all scanners.

For codebases with many pre-existing findings, use a baseline to avoid blocking all changes overnight. The gate should then block newly introduced findings or escalated legacy issues while driving down the baseline over time. Baselines must be governed and reviewed; auto-updating baselines without oversight can silently accept new defects.

## 7. Security and Dependency Gates

Security gates typically evaluate SAST, secret detection, dependency scanning, container scanning, or DAST. Each tool has distinct schemas, severity levels, and execution requirements.

Example policy:

| Severity | Example Decision |
| --- | --- |
| Critical | Block release until remediated or granted an approved exception |
| High | Block production; may allow test environments per policy |
| Medium | File an issue and require remediation within SLA |
| Low/Info | Track without necessarily blocking the pipeline |

Thresholds should factor in exploitability, exposure, application type, data sensitivity, and mitigations. A finding may be a false positive, but never delete or ignore it arbitrarily. Exceptions require a justification, accountable owner, narrow scope, and expiration date.

Example security gate job:

```yaml
security_scan:
  stage: quality
  script:
    - ./ci/run-security-scans.sh
    - ./ci/enforce-vulnerability-policy.sh --block-critical
  artifacts:
    when: always
    paths:
      - reports/security/
    expire_in: 1 week
  allow_failure: false
```

These commands are project wrappers. The scan script must emit required reports and the policy checker must return a non-zero exit code when blocking findings exist. When using GitLab security analyzers/templates, verify how each analyzer handles vulnerabilities and apply matching vulnerability management or policy enforcement. Declaring `artifacts:reports:sast` or storing JSON alone does not guarantee critical findings will fail the pipeline.

Do not expose production secrets to jobs scanning untrusted code unless the scanner genuinely requires them. Security job runners should also be isolated with least-privilege network access.

## 8. Building a Composite Quality Gate with `needs`

A pipeline can execute independent checks in parallel and then converge on an aggregator job that runs only after every required condition passes. `needs` defines job dependencies so pipelines run as a DAG instead of waiting for an entire preceding stage.

Example structure:

```yaml
stages:
  - test
  - quality
  - gate
  - package
  - deploy

unit_tests:
  stage: test
  script:
    - ./ci/run-tests.sh
    - ./ci/export-coverage-report.sh coverage.xml
  artifacts:
    paths:
      - coverage.xml
    expire_in: 1 week
  allow_failure: false

coverage_gate:
  stage: quality
  needs:
    - job: unit_tests
      artifacts: true
  script:
    - ./ci/check-coverage-threshold.sh coverage.xml 85
  allow_failure: false

code_quality_gate:
  stage: quality
  script:
    - ./ci/run-code-quality.sh
    - ./ci/enforce-code-quality-policy.sh
  allow_failure: false

security_gate:
  stage: quality
  script:
    - ./ci/run-security-scans.sh
    - ./ci/enforce-security-policy.sh
  allow_failure: false

quality_gate:
  stage: gate
  needs:
    - job: unit_tests
      artifacts: false
    - job: coverage_gate
      artifacts: false
    - job: code_quality_gate
      artifacts: false
    - job: security_gate
      artifacts: false
  script:
    - echo "All required quality checks passed"
  allow_failure: false

package_release:
  stage: package
  needs:
    - job: quality_gate
      artifacts: false
  script:
    - ./ci/package-release.sh
  artifacts:
    paths:
      - dist/
    expire_in: 2 weeks

deploy_production:
  stage: deploy
  needs:
    - job: package_release
      artifacts: true
  environment:
    name: production
  script:
    - ./ci/deploy-production.sh dist/
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

Execution flow:

1. `unit_tests` runs tests and emits the coverage file needed by `coverage_gate`.
2. `coverage_gate`, `code_quality_gate`, and `security_gate` run in the `quality` stage; they execute concurrently unless constrained by other dependencies.
3. `quality_gate` runs only after every job listed in `needs` completes successfully.
4. `package_release` begins only after `quality_gate` succeeds.
5. `deploy_production` receives artifacts from the package job and is created only on the default branch per the rule above; it is a blocking manual deployment.

Scripts in this example represent interfaces provided by the repository. `unit_tests` must save `coverage.xml` as an artifact; policy scripts must return non-zero exit codes on violations. If any mandatory job fails or is unintentionally skipped, dependent jobs will not complete along the success path, blocking packaging and deployment.

`needs:artifacts: false` means the job waits for the dependency without downloading its artifacts. For jobs needing files, set `artifacts: true` and verify the upstream job declares appropriate `artifacts:paths` or reports.

## 9. Caution with `rules`, Skipped Jobs, and Optional Dependencies

A quality gate only protects pipelines in which it is actually created. A job can be omitted by `rules`, legacy `only/except`, or workflow conditions. If `security_gate` runs only on branches while tag release pipelines omit it, tagged releases could ship without security checks.

Key principles:

- Define clearly whether gates must run on merge requests, default branches, release tags, schedules, or downstream pipelines.
- Align `rules` across mandatory jobs so they appear together in the appropriate pipelines.
- Avoid broad rules that skip non-push pipelines when releases are triggered via tags or APIs.
- Never use `needs:optional` for a mandatory gate if omitting the job would allow packaging/deployment to proceed.
- If a check applies only to specific file changes, specify skip conditions explicitly and verify release pipelines still run necessary validations.

For example, a security scan running only on merge requests but omitted on release tags can miss changes if the release pipeline lacks an equivalent gate. Identify every pipeline source your organization uses and test each path.

## 10. Merge Request Checks and Merge Requirements

A green pipeline is a signal, but blocking merges when pipelines fail requires enabling merge checks on the project. Depending on your GitLab edition and UI, you can require pipelines to succeed before merging, mandate approvals, or use merge trains.

Combine these controls:

- Protected branches for main/release branches.
- Role-restricted merge permissions.
- Pipelines must succeed as a merge requirement.
- Approval rules for sensitive changes such as `.gitlab-ci.yml`, dependency policies, or deployment configs.
- Merge request pipelines running on the exact commit and including all required quality gate jobs.

If the project permits merging while pipelines are pending or skipped, YAML-level quality gates alone cannot ensure every change was checked. Review project/group settings and user permissions regularly.

## 11. Protecting Publish and Deploy Steps

Quality gates must connect directly to actual release actions. If packaging or deployment jobs do not depend on the gate, a pipeline could still release even when a quality job fails.

In GitLab CI/CD, combine:

- `needs` so packaging/deployment fetches artifacts only from verified jobs and waits for the quality gate.
- Protected branches/tags to restrict releasable code sources.
- Protected environments to restrict who can deploy to production.
- Deployment approvals when workflows require sign-off from authorized reviewers.
- Protected CI/CD variables and dedicated runners to scope secrets.
- Artifacts bound to the exact commit/version that passed the gate, without rebuilding unverified content afterward.

Manual deployment jobs should explicitly set `allow_failure: false` if the pipeline must wait on an operator. If a manual job is purely optional, the pipeline status may report success before the job runs; align this with your release policy.

## 12. Managing Exceptions Without Disabling the Gate

In practice, teams encounter findings that cannot be fixed immediately, flaky tests, or scanner false positives. Maintain a controlled exception workflow:

1. Document the exempted finding/test, rationale, and supporting evidence.
2. Assign an accountable owner accepting the risk.
3. Narrow the scope to one specific finding, project, or release.
4. Set an expiration date and review trigger.
5. Track exceptions in an issue tracker or policy repository for audit history.
6. Never apply global `allow_failure: true` to ignore all scanner errors.

For flaky tests, bounded retries can help distinguish infrastructure errors from product defects. However, retries must never silently convert failed tests into passes; preserve retry history and assign an owner to fix instability.

## 13. Testing the Quality Gate Itself

An untested quality gate that has never been verified in a failure scenario may be purely decorative. Test both passing and failing cases.

| Scenario | Expected Outcome |
| --- | --- |
| All tests pass, coverage meets target, zero blocking findings | `quality_gate` passes; package/deploy eligible to proceed |
| One unit test fails | Pipeline fails; gate/package/deploy do not execute on the success path |
| Coverage drops below threshold | `coverage_gate` fails; no package/deploy |
| Scanner detects a blocking vulnerability | `security_gate` fails; reports still saved if possible |
| Script emits malformed report | Report validation fails or GitLab ignores report; do not treat mere file presence as a pass |
| Gate job omitted due to rules | Audit configuration to ensure release pipelines cannot proceed without required gates |
| Manual deployment unapproved | Pipeline waits when configured as blocking; never assumes deploy completed |

You can test on a sandbox branch by temporarily lowering coverage, introducing a deliberate failing test, or scanning a fixture with known findings. Once verified, revert the test changes and confirm normal pipelines pass. Never commit real vulnerabilities or live secrets solely to test a gate.

## 14. Monitoring and Improving Quality Gates

Gates must be strict enough to protect the product without generating so many false alarms that teams work around them.

Track these metrics:

- Pipeline block rate broken down by gate type.
- Time from opening a merge request to all gates finishing.
- Flaky test rates and retry counts.
- New findings, approved exceptions, and exception lifetimes.
- Coverage across critical modules and paths, not only an aggregate figure.
- Rollbacks or hotfixes caused by defects slipping past gates.

When gates are too slow, run independent checks in parallel via `needs`, cache dependencies properly, or trigger heavy scans under defined conditions. Never drop critical gates solely to shorten pipeline duration.

When gates generate excessive false positives, tune rules, baselines, and tools through a formal review process while upholding the principle that every exception requires an owner and expiration date.

## 15. Completion Checklist

- [ ] Distinguish display-only reports from conditions that actually fail jobs/pipelines.
- [ ] Define required test, coverage, code quality, and security thresholds.
- [ ] Use exit codes and `allow_failure: false` on mandatory jobs.
- [ ] Enforce coverage via tools or scripts with active threshold checks.
- [ ] Ensure scanner policies return failing exit codes on blocking findings.
- [ ] Use `needs` so packaging/deployment depends on the quality gate.
- [ ] Audit `rules` so gates are never skipped across MRs, branches, or release tags.
- [ ] Configure merge checks, protected branches, and protected environments appropriately.
- [ ] Govern exceptions with rationale, owner, and expiration dates.
- [ ] Verify both passing and failing scenarios before relying on gates for real releases.

When every quality requirement has an explicit measurement, threshold, and failure action, the pipeline can reliably halt before publishing or deploying a version that falls short of team standards.
