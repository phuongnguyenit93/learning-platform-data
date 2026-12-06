# Preventing Updates from Merging When Required Checks Have Not Passed

## Objectives

After this lesson, you can configure merge request pipelines so that required checks must complete successfully before changes are merged into the target branch. You will learn how to ensure a pipeline is created for merge requests, keep test errors in a failed state, distinguish required jobs from optional jobs, and enable merge checks in a GitLab project.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deploying. Merge requests are a critical checkpoint before changes enter a shared branch. A pipeline only serves as a quality gate when GitLab creates the right pipeline, required jobs actually appear, and their failures are reflected in the pipeline status.

## Pre-merge control flow

To prevent changes that fail requirements from being merged, three layers must work together:

1. **Create a merge request pipeline:** GitLab must run a pipeline attached to the merge request to check the proposed changes.
2. **Define required jobs:** Mandatory linting, unit tests, integration tests, or security scans must appear and succeed.
3. **Enable merge checks:** The project must require the pipeline associated with the merge request to succeed before allowing a merge.

```mermaid
flowchart TD
    A[Developer opens merge request] --> B[GitLab creates MR pipeline]
    B --> C[Required jobs: lint, test, security]
    C --> D{All required jobs succeeded?}
    D -->|No| E[Pipeline failed or running]
    E --> F[Cannot merge]
    D -->|Yes| G[Pipeline success]
    G --> H{Approvals and branch rules met?}
    H -->|No| F
    H -->|Yes| I[Allow merge]
```

A successful pipeline is one condition of the merge process. Approval rules, user permissions, protected branches, and other policies are still evaluated separately. A green pipeline should not be seen as a substitute for required reviews or approvals.

## Ensuring GitLab creates a merge request pipeline

Merge request pipelines have `CI_PIPELINE_SOURCE` equal to `merge_request_event`. You can use `workflow: rules` to create pipelines exclusively for merge requests:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - when: never

stages:
  - validate
  - test
  - security
```

In this configuration, a pipeline is created only when the source is a merge request event. If the project also needs branch pipelines or scheduled pipelines, add corresponding rules and ensure you do not accidentally create two duplicate pipelines for the same push.

Jobs also need rules matching merge request pipelines. For example, a job with only `if: '$CI_PIPELINE_SOURCE == "push"'` will not appear in an MR pipeline. In that case, the pipeline might turn green even though a check you considered mandatory never ran.

## Defining required checks

The following example creates three required jobs: lint, unit tests, and security scan. The commands in `script` are illustrative placeholders; replace them with your repository's actual scripts.

```yaml
lint:
  stage: validate
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  allow_failure: false
  script:
    - npm ci
    - npm run lint

unit_tests:
  stage: test
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  allow_failure: false
  script:
    - npm ci
    - npm run test:ci
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml

security_scan:
  stage: security
  image: alpine:3.21
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  allow_failure: false
  script:
    - ./ci/security-scan.sh
```

In the example:

- All three jobs have a rule for `merge_request_event`, so they appear in MR pipelines.
- `allow_failure: false` makes it explicit that a failed job causes the pipeline to fail.
- Stages run in the order `validate`, `test`, `security`; later stages wait for earlier stages to finish per pipeline rules.
- `artifacts:reports:junit` lets GitLab display test results. `when: always` helps upload the report when tests fail, provided the job reaches the artifact upload step.

Do not declare `allow_failure: true` for a check being used as a merge gate. With `allow_failure: true`, a job can fail while the pipeline is still considered successful. When that happens, merge checks no longer block changes based on that check.

## Script errors must propagate to job failure

GitLab relies on job execution results to determine whether a job succeeded or failed. Check commands must return a non-zero exit code when issues are found.

For example, if a test command fails but the script uses `|| true`, the job can return exit code 0 and be marked successful:

```yaml
unit_tests:
  script:
    - npm test || true
```

This configuration is unsuitable for a required check because it ignores the failure signal. Let the test runner return its real exit code:

```yaml
unit_tests:
  script:
    - npm ci
    - npm test
```

If you need to run a log or report collection step after tests fail, save the original exit code, run the collection step in a controlled way, and then return the test exit code. Do not turn a test failure into success just to keep the pipeline green.

## Avoiding skipped or missing required jobs

GitLab only evaluates jobs included in the pipeline. If a required job does not appear due to `rules`, `workflow:rules`, legacy `only/except`, or `changes` conditions, that job cannot act as a merge gate for the current pipeline.

For example, if a security scan only runs when `src/` changes, a merge request modifying only configuration files may lack the scan job. That is only appropriate if the quality policy explicitly defines that such changes do not require scanning. If a check is mandatory for all merge requests, use a rule that always matches MR pipelines.

Check the following cases:

- Every required job has a rule creating the job in MR pipelines.
- `workflow:rules` does not exclude the `merge_request_event` source.
- No `rules:changes` condition causes a required job to disappear unintentionally.
- `needs` does not reference a job that might be excluded from the pipeline, unless properly designed with `needs:optional`.
- The job is not configured with `when: manual` in a way that makes it optional.

A job not created, a skipped job, and a succeeded job are three different states. Inspect the pipeline graph to verify required jobs actually ran instead of merely looking at the overall green badge.

## Being careful with manual jobs and `allow_failure`

A manual job can serve as an approval step or a user-triggered action. However, a manual job is not automatically equivalent to a check that has run.

- A manual job declared outside `rules` typically defaults to optional (`allow_failure: true`). The pipeline can succeed even if the job has never been run.
- A manual job declared inside a rule has different default behavior; to avoid ambiguity, set `allow_failure` explicitly.
- If a manual action genuinely must finish before merging, configure `allow_failure: false` and check that the pipeline stays in a blocked state until the job completes.
- Do not use manual jobs as a substitute for automated tests that can run automatically.

For mandatory automated checks, the clearest choice is usually an automatically triggered job with `allow_failure: false`. Keep human approvals in approval rules or protected environments as intended.

## Enabling the `Pipelines must succeed` merge check

Configuring jobs in YAML is not enough on its own to prevent merging. The project must enable the merge check requiring pipelines to succeed.

In your GitLab project, open **Settings > Merge requests** (exact names or locations may vary by version), locate the **Merge checks** section, and enable **Pipelines must succeed**. Once enabled, GitLab requires the pipeline associated with the merge request to reach a succeeded state before allowing a merge.

After enabling it, test with a trial merge request:

1. Open a merge request from a test branch into the target branch.
2. Confirm a pipeline is created and attached to the merge request.
3. Make a required job fail; the merge button must be blocked by the merge check.
4. Fix the error and push a new commit; confirm a new pipeline runs.
5. When all required jobs succeed, verify other approvals and branch policy conditions before merging.

Do not rely on the pipeline status of an arbitrary branch. Confirm GitLab is using the appropriate pipeline for that merge request and that the merge check is enabled on the right project.

## Protecting the target branch

For the merge request workflow to be effective, protect target branches such as `main` or `release/*`:

- Set up branch rules / protected branches to restrict direct push permissions.
- Allow only appropriate groups or roles to merge into the protected branch.
- Require merge requests and approvals per project policy.
- Enable **Pipelines must succeed** so CI checks are a precondition for merging.
- If using protected variables or protected runners, ensure MR pipelines have the needed permissions without exposing production secrets to untrusted source code.

Approval rules and pipeline success are independent conditions. A merge request can have a green pipeline yet still lack approvals; conversely, with enough approvals but a failed pipeline, the merge check must still block the merge.

## MR pipelines vs. merged results pipelines

Regular MR pipelines check the contents of the source branch. When the target branch changes after the pipeline runs, the previous result may no longer accurately reflect the new merged state.

GitLab supports merged results pipelines on compatible versions and configurations. This mechanism creates a temporary merge commit between the source and target branches and runs the pipeline on the merged result. It helps catch errors that only appear when both branches are combined.

For projects needing strict pre-merge verification, consider merged results pipelines and merge trains if supported by your instance. Merge trains order merge requests and verify expected integration results before bringing changes into the target branch. These features complement required jobs and merge checks; they do not replace configuring jobs properly.

## Distinguishing a successful pipeline from actually met quality

Pipeline success only indicates that the jobs included in the pipeline completed according to configuration. It does not prove every desired check was declared.

| Configuration or situation | Possible outcome | Control measure |
| --- | --- | --- |
| Required job runs and fails, `allow_failure: false` | Pipeline failed; merge check blocks merge. | Fix the root cause and re-run the pipeline. |
| Job fails, but `allow_failure: true` | Pipeline can still succeed. | Use only for genuinely optional checks; never use for merge gates. |
| Required job is not created due to `rules` | Pipeline can succeed even though the check never ran. | Ensure the job always appears in MR pipelines if mandatory. |
| Script ignores errors via `|| true` | Job can succeed even when tests fail. | Return accurate exit codes from test runners. |
| Optional manual job was not run | Pipeline can succeed without the action occurring. | Use automated jobs or blocking manual jobs with `allow_failure: false` if truly mandatory. |
| No MR pipeline exists | Merge check has no appropriate check result to rely on. | Check `workflow:rules`, job rules, and pipeline source. |

Required check definitions should be reviewed as part of repository policy. When adding a new technology or directory, update the pipeline so checks continue covering the right scope.

## Diagnosing when merging is still allowed despite unmet checks

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| Merge button remains enabled even though a job warns of failure | Job has `allow_failure: true` or is treated as optional. | Check `allow_failure` configuration and job status. |
| Pipeline is green, but test job is missing | Rule did not match, job was skipped, or `workflow` created a pipeline from the wrong source. | Check `CI_PIPELINE_SOURCE`, `workflow:rules`, and job `rules`. |
| Push pipeline runs, but MR pipeline does not | Job only has rules for `push` or workflow excludes `merge_request_event`. | Add rules for MR and check pipeline source. |
| Merge request has no pipeline | `workflow:rules` excludes MR, config creates no jobs, or pipeline failed to trigger. | Check merged configuration and pipeline creation errors. |
| Test job is green despite test errors | Script swallowed the exit code, wrapper returned 0, or test command did not run. | Inspect logs, remove `|| true`, and verify test runner returns an error code. |
| Merge is blocked despite green pipeline | Missing approvals, another branch rule is unmet, or pipeline needs an update against target branch. | Check merge requirements, approvals, and latest pipeline status. |
| Pipeline tests source branch, yet merge commit could fail | Merged results pipelines not enabled or target branch changed. | Enable merged results pipelines / merge trains if appropriate and supported. |

When investigating, check in order: whether a pipeline was created for the MR, whether required jobs appeared, whether each job actually ran, whether failures propagated properly, and whether the project enabled merge checks.

## Hands-on exercise

1. Create a pipeline that runs only for merge requests using `workflow:rules`.
2. Add lint, unit test, and security scan jobs; ensure each job has an MR-matching rule and `allow_failure: false`.
3. Intentionally make a test fail; confirm the job and pipeline transition to failed.
4. In a test project, enable **Pipelines must succeed** under merge checks.
5. Create a merge request and confirm GitLab prevents merging when the required job fails.
6. Fix the error, push a new commit, and confirm the merge check is satisfied once the pipeline succeeds.
7. Try temporarily adding `allow_failure: true` or making a job disappear via `rules`; observe why a pipeline can turn green even when a check does not run or is no longer mandatory, then restore the safe configuration.
8. If supported by your instance, enable merged results pipelines and compare source branch results with temporary merge results.

Upon completion, you can use merge request pipelines as a verifiable quality gate: pipelines must be created, required jobs must run, and failures must propagate to pipeline failure status. Combined with `Pipelines must succeed`, protected branches, and approvals, GitLab will prevent changes from being merged when mandatory conditions are not met.
