# `allow_failure` and consequences for overall status

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, you practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. A job can fail due to a warning check, an unstable analysis tool, or a non-mandatory condition not being met. The team needs to decide whether that failure should be allowed while the pipeline continues, or whether it must block subsequent steps.

GitLab provides `allow_failure` to define how a failed job affects pipeline status. This lesson explains the allowed failure state, how to configure it at the job level and in `rules`, restricting by exit codes, effects on downstream jobs, and using manual jobs as approval gates.

After this lesson, you will be able to:

- Distinguish a mandatory job failure from an allowed failure.
- Predict job, pipeline, and commit status when `allow_failure` is enabled or disabled.
- Use `allow_failure` at the job level and rule level with the proper precedence order.
- Restrict accepted errors using `allow_failure:exit_codes`.
- Understand the impact of allowed failures on `when: on_failure`, `needs`, and subsequent stages.
- Distinguish optional manual jobs from mandatory manual jobs.
- Use pipeline status as an appropriate gate for testing, security, and releases.

## 1. What problem does `allow_failure` solve?

Not all jobs have the same level of criticality. Some jobs are mandatory prerequisites for release, such as unit tests, build checks, or migration verification. If these jobs fail, the pipeline must stop and reflect the error.

Other jobs only provide advisory information, for example:

- Code quality analysis with warning thresholds that are not yet enforced.
- Compatibility checks against a secondary runtime.
- Trialing a new tool during rollout.
- Performance or bundle size reports for the team to track trends.

If such an advisory job fails, the team may want the pipeline to keep running so it does not block the main work. `allow_failure` lets you express that decision explicitly.

`allow_failure` does not make the script succeed, nor does it fix the cause of the error. It changes how GitLab evaluates a failed job's status for the pipeline flow.

## 2. Two basic states: mandatory and allowed to fail

| Configuration | When the script fails | Impact on the pipeline |
| --- | --- | --- |
| `allow_failure: false` | The job fails normally. | The pipeline is marked failed; jobs depending on the `on_success` flow do not run. |
| `allow_failure: true` | The job is recorded as failed with warning/allowed failure. | The pipeline can still proceed and be considered a success if all other mandatory jobs succeed. |

Example of a non-mandatory quality check job:

```yaml
quality_advisory:
  stage: test
  script:
    - ./ci/quality-check.sh
  allow_failure: true
```

If `quality-check.sh` returns a non-zero exit code, GitLab displays the job with a warning status. Jobs in subsequent stages can still run. If every other mandatory job succeeds, the overall pipeline can still be green.

Conversely, a mandatory test should keep `allow_failure: false` or omit this key altogether since the default is `false` for regular jobs:

```yaml
unit_test:
  stage: test
  script:
    - ./mvnw --batch-mode test
  allow_failure: false
```

Explicitly declaring `false` can help reviewers recognize that this is a mandatory gate, even though its behavior matches the default.

## 3. Job status differs from pipeline status

When a job with `allow_failure: true` fails, the job still shows that it encountered an error. GitLab typically displays an orange warning status, while the pipeline and commit can still be marked successful. This lets viewers know there is an issue in that job without mistaking it for a release-blocking failure.

Example pipeline with three jobs:

```yaml
stages:
  - verify
  - package

unit_test:
  stage: verify
  script:
    - ./ci/unit-test.sh

quality_advisory:
  stage: verify
  script:
    - ./ci/quality-check.sh
  allow_failure: true

package_app:
  stage: package
  script:
    - ./ci/package.sh
```

Possible outcomes:

- `unit_test` succeeds, `quality_advisory` succeeds: the pipeline continues normally.
- `unit_test` succeeds, `quality_advisory` fails: the advisory job shows a warning; `package_app` still runs.
- `unit_test` fails, `quality_advisory` succeeds: the pipeline fails; `package_app` does not run in the default flow.
- Both jobs fail: the failure of `unit_test` still blocks the pipeline; the failure of `quality_advisory` remains an allowed failure.

Therefore, do not conclude that a pipeline has failed solely by seeing one orange job. Check the overall status and identify which jobs are allowed to fail.

## 4. Default values of allow_failure

GitLab applies different defaults depending on how a manual job is declared:

| Declaration style | Default value of `allow_failure` | Meaning |
| --- | --- | --- |
| Regular job, not using `when: manual` | `false` | Job failure blocks the pipeline in the default flow. |
| `when: manual` at job level | `true` | The manual job is optional; the pipeline does not have to wait for a user to run it. |
| `when: manual` inside `rules` | `false` | The manual job is mandatory; the pipeline is blocked until the job is run and completes. |

Example of a job-level optional manual job:

```yaml
deploy_preview:
  stage: deploy
  script:
    - ./ci/deploy-preview.sh
  when: manual
```

This job defaults to `allow_failure: true`. The pipeline can succeed even if the user never triggers `deploy_preview`.

Example of a mandatory manual job inside `rules`:

```yaml
approve_production:
  stage: deploy
  script:
    - ./ci/deploy-production.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
```

With `when: manual` inside `rules`, `allow_failure` defaults to `false`. The pipeline is blocked at this job until an authorized user runs it and it finishes successfully. If you want a manual job inside `rules` to be optional, you must set `allow_failure: true` in the corresponding rule.

## 5. Setting allow_failure inside rules

`allow_failure` can be set directly at the job level or inside individual rules. When a rule matches, the `rules:allow_failure` value of that rule overrides the job-level `allow_failure` value.

Example of the same job having different policies by pipeline source:

```yaml
dependency_scan:
  stage: security
  script:
    - ./ci/dependency-scan.sh
  allow_failure: false
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      allow_failure: true
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      allow_failure: false
```

In the example:

- In MR pipelines, the first rule matches and allows the scan to fail without blocking the pipeline.
- In default branch pipelines, the second rule matches and the scan is a mandatory gate.
- For other sources, if no rule matches, the job is not added to the pipeline.

`rules` are evaluated from top to bottom, and the first matching rule determines the job's configuration. Therefore, place specific rules before general rules and avoid writing two rules that can both match while carrying conflicting policies.

## 6. Allowing only specific exit codes

Sometimes only one type of outcome should be treated as a warning. Other failures must still block the pipeline. `allow_failure:exit_codes` lets you specify one or more accepted exit codes:

```yaml
compatibility_check:
  stage: test
  script:
    - ./ci/compatibility-check.sh
  allow_failure:
    exit_codes:
      - 2
```

This example assumes the project's script establishes a convention where exit code `2` indicates a non-mandatory compatibility warning. When the script returns `2`, the job is allowed to fail. When it returns any other error code, the job still fails and blocks the pipeline.

You can specify a single code:

```yaml
allow_failure:
  exit_codes: 2
```

Or a list:

```yaml
allow_failure:
  exit_codes: [2, 5]
```

Only use exit codes that are documented in the script or tool itself. Do not arbitrarily allow common codes like `137` or `255` just to keep the pipeline green; they may indicate a killed process, resource exhaustion, or a serious connection failure. If the tool changes its exit code conventions, update the policy accordingly.

## 7. Impact on jobs in later stages

A job with `allow_failure: true` is treated as successful when GitLab evaluates execution conditions for subsequent jobs. Therefore, a job in a later stage with `when: on_success` can still run after an allowed-failure job fails.

Conversely, an allowed failure is not treated as a blocking failure to trigger `when: on_failure` jobs.

Example:

```yaml
stages:
  - test
  - follow_up

optional_scan:
  stage: test
  script:
    - ./ci/optional-scan.sh
  allow_failure: true

notify_on_failure:
  stage: follow_up
  script:
    - ./ci/notify-failure.sh
  when: on_failure

continue_pipeline:
  stage: follow_up
  script:
    - ./ci/continue.sh
  when: on_success
```

If only `optional_scan` fails, GitLab treats that job as successful for the pipeline flow: `continue_pipeline` can run, while `notify_on_failure` does not run. If another mandatory job in an earlier stage fails, `notify_on_failure` can run.

This matters when designing failure notifications. If you want to notify on allowed failures as well, send the notification directly inside that job or use a separate status-collection mechanism; do not rely on `when: on_failure` to catch every job that displays an error state.

## 8. Impact when using needs and DAG

`needs` allows a job to start as soon as its declared dependencies finish, without waiting for the entire previous stage. When a dependency with `allow_failure: true` fails, that dependency is treated as having completed successfully for the pipeline flow, so downstream jobs can continue.

Example:

```yaml
stages:
  - verify
  - deploy

build_app:
  stage: verify
  script:
    - ./ci/build.sh

optional_license_report:
  stage: verify
  script:
    - ./ci/license-report.sh
  allow_failure: true

deploy_staging:
  stage: deploy
  needs:
    - build_app
    - optional_license_report
  script:
    - ./ci/deploy-staging.sh
```

If `optional_license_report` fails but is allowed to fail, `deploy_staging` can still run after its dependencies finish. This is only appropriate if the license report is genuinely not a mandatory gate. If releasing is not permitted when the license scan does not pass, remove `allow_failure: true` or set an appropriate rule so the scan is mandatory in release pipelines.

## 9. Impact on trigger jobs and downstream pipelines

A trigger job can use `strategy: mirror` or `strategy: depend` to wait for a downstream pipeline. If the downstream pipeline fails, the trigger job can also fail. However, if the trigger job has `allow_failure: true`, a downstream failure can become an allowed failure in the parent pipeline.

Example:

```yaml
optional_docs_pipeline:
  stage: verify
  allow_failure: true
  trigger:
    include:
      - local: '/ci/docs-checks.yml'
    strategy: mirror
```

In this case, the parent waits for the child pipeline to complete and the trigger job reflects the downstream result. If the child fails, the trigger job fails, yet the parent can still continue because the trigger job's failure is allowed.

If a child pipeline executes unit tests, a security gate, or a mandatory pre-deploy step, do not set `allow_failure: true` on the trigger job. Let downstream failures fail the parent pipeline and block release stages.

## 10. Using manual jobs as approval gates

A manual job can be an optional action or a mandatory gate. The difference lies in `allow_failure`:

```yaml
stages:
  - test
  - deploy

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh

approve_production:
  stage: deploy
  script:
    - ./ci/deploy-production.sh
  when: manual
  allow_failure: false
  environment:
    name: production
```

`approve_production` is a mandatory manual job. The pipeline shows a blocked status until an authorized user triggers the job. Only when the job finishes successfully does the pipeline continue and become eligible to be marked success.

If you want an optional manual job, you can use:

```yaml
optional_preview:
  stage: deploy
  script:
    - ./ci/deploy-preview.sh
  when: manual
  allow_failure: true
```

For production, combine with protected environments to restrict who is allowed to deploy. `allow_failure: false` creates the gate in the pipeline, while who has permission to run the gate must be controlled via protected environment settings and project permissions.

## 11. Impact on merge requests and commit status

If a job in an MR pipeline has `allow_failure: true` and fails, GitLab can still mark the overall pipeline as successful. If the project requires pipelines to succeed before merging, a single allowed failure will not necessarily block the merge.

Therefore, clearly define:

- Which jobs are mandatory conditions for merging.
- Which jobs only produce warnings or informational data.
- Whether security scans or license checks are required to pass.
- Which manual jobs must be approved before merging or deploying.
- Which pipeline serves as the primary check status for the MR.

Do not use `allow_failure: true` on critical tests just to avoid turning an MR red. If the team wants to trial a new tool, you can allow failures during the evaluation phase, monitor the results, and then convert it into a mandatory gate once stabilized.

## 12. Choosing allow_failure based on risk level

| Job type | Typical suitable policy | Reason |
| --- | --- | --- |
| Mandatory unit tests | `false` | Logic errors must block release. |
| Compile/package | `false` | There is no valid artifact to deploy if the build fails. |
| Policy-mandated security scan | `false` | Findings above threshold must block merge or deploy. |
| Experimental quality report | Can be `true` | Provides signal during rollout phase. |
| Optional secondary compatibility check | Can be `true` or `exit_codes` | Only warns on specific defined conditions. |
| Manual production deploy | `false` | The pipeline must wait for deliberate approval. |
| Optional preview environment | `true` | Should not block primary test results. |

The final decision depends on organizational policy. Assess the consequences if the job does not run or fails: if the consequence could be a bad release, data exposure, or a control violation, that job must be a mandatory gate.

## 13. Common errors and troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Orange job but green pipeline | Job failed with `allow_failure: true`. | Verify whether this is intentionally an optional job. |
| Deploy still runs after scan fails | Scan is allowed to fail or downstream job follows `on_success` flow. | Make the scan a mandatory gate if its result must block deployment. |
| `when: on_failure` does not run | Previous failed job has `allow_failure: true` and is treated as successful. | Use a dedicated notification for allowed failures or adjust the policy. |
| Manual job does not block pipeline | Job uses `when: manual` at job level so `allow_failure` defaults to `true`. | Set `allow_failure: false`. |
| Manual job unexpectedly blocks pipeline | `when: manual` was declared in `rules`, defaulting `allow_failure` to `false`. | Set `rules:allow_failure: true` if it should be optional. |
| Job is always allowed despite job-level false | Matching rule has `allow_failure: true` and overrides job level. | Inspect the first matching rule and its `rules:allow_failure` value. |
| All errors are ignored | Using `allow_failure: true` instead of restricting exit codes. | Use `allow_failure:exit_codes` if only certain codes are permitted. |
| Parent pipeline is green despite child pipeline error | Trigger job does not wait or trigger job is allowed to fail. | Use an appropriate waiting strategy and check `allow_failure` on the trigger job. |
| MR is merged even though a check job failed | That job was configured as allowed failure. | Review the list of mandatory gates and merge checks. |

When investigating, inspect the job status, the `allow_failure` value, the first matching rule, the actual exit code, and the overall pipeline status. Then check `when`, `needs`, or the trigger strategy of downstream jobs to understand why the pipeline continued or stopped.

## 14. Comprehensive example: optional warnings and mandatory gates

The following pipeline allows a license report on MRs to fail without blocking initial feedback, while requiring tests and release checks on the default branch to succeed:

```yaml
stages:
  - test
  - policy
  - deploy

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh

license_report:
  stage: policy
  script:
    - ./ci/license-scan.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      allow_failure: true
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      allow_failure: false

deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy-staging.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Expected outcomes:

- If unit tests fail, the pipeline fails and deploy does not run.
- If the license scan fails in an MR pipeline, the job shows a warning but the pipeline can continue.
- If the license scan fails on the default branch, the job is a mandatory gate and the pipeline fails.
- If all mandatory jobs succeed, the pipeline can proceed to deploy.

This example assumes the project wants the license scan on MRs as an advisory signal, while enforcing it as a mandatory policy on the default branch. If actual policy requires the license scan to block merges starting at the MR stage, set `allow_failure: false` on the MR rule.

## 15. Principles for using allow_failure

- Only allow failures on jobs whose results are not mandatory requirements.
- Keep `allow_failure: false` for critical build, test, security, and deploy gates.
- Remember that an allowed failure still shows a warning on the job, without failing the pipeline.
- Use `rules:allow_failure` when the policy varies by pipeline source or branch; a matching rule overrides the job level.
- Use `allow_failure:exit_codes` when only specific exit codes are allowed.
- Understand that an allowed failure is treated as a success when evaluating `on_success`/`on_failure` and subsequent job execution conditions.
- Distinguish job-level optional manual jobs from mandatory manual jobs inside `rules`.
- Check `allow_failure` on trigger jobs if a downstream pipeline acts as a gate.
- Review merge checks to ensure mandatory jobs actually block merges.
- Document the reason and owner whenever a job is configured as allowed failure; plan to promote it to a gate if needed.

`allow_failure` helps pipelines continue when a non-mandatory step fails, yet can also undermine a gate if misused. When each job is clearly classified and rules and exit codes are configured deliberately, overall pipeline status accurately reflects the level of risk the team accepts.

## References

- [GitLab Docs: CI/CD YAML syntax reference — `allow_failure`](https://docs.gitlab.com/ci/yaml/#allow_failure)
- [GitLab Docs: Control how jobs run](https://docs.gitlab.com/ci/jobs/job_control/)
- [GitLab Docs: Specify when jobs run with `rules`](https://docs.gitlab.com/ci/jobs/job_rules/)
