# Simulating Failures, Cancellations, Retries, and Rollbacks to Verify the Pipeline Contract

A reliable pipeline must accurately reflect the state of the software after every run. When tests fail, the pipeline must not deploy that build. When a job is canceled, the pipeline must not report success. On retries, the system must not publish duplicates or trigger unintended side effects. When a deployment fails verification, the rollback procedure must restore the exact previously verified version.

This lab builds a staging pipeline with intentional failure injection points. Learners run the pipeline normally, trigger failures at verification steps, simulate a failed deployment, cancel a waiting job, observe runner retries, and verify rollback behavior. Examples belong to the GitLab CI/CD module, utilizing **.gitlab-ci.yml**, jobs, stages, **needs**, artifacts, **retry**, **interruptible**, **resource_group**, and environments.

## 1. Defining the Pipeline Contract

A pipeline contract is the set of input conditions, output guarantees, and mandatory behaviors of an automated workflow. It lets the team answer: which changes are allowed to run, what each stage produces, when deployments may proceed, which errors are retried, and which version must be restored if verification fails.

In this lab, the contract includes the following guarantees:

| Component | Condition to Verify |
| --- | --- |
| Inputs | Every run is bound to a specific commit SHA, pipeline ID, and target environment |
| Build/package | Produces an identified artifact with a checksum; downstream steps reuse this exact artifact |
| Testing | Allows deployment only when mandatory checks pass |
| Deployment | Deploys the current pipeline's exact artifact; deployments to the same environment are serialized |
| Verification | Confirms the application actually operates properly after deployment |
| Failures | Failing jobs must surface as failed; dependent stages must not proceed as if successful |
| Cancellation | Pipeline reports canceled; cancellation must not be treated as a rollback or proof that the environment reverted to an old version |
| Retries | Retry only likely transient errors; side-effecting actions must be idempotent |
| Rollback | Restores the previous stable release and re-verifies the environment |

Success state flow:

~~~mermaid
flowchart TD
    A[Validate inputs] --> B[Package artifact]
    B --> C[Test artifact]
    C --> D[Deploy staging]
    D --> E[Smoke test]
    E --> F[Verified]
    B -. error .-> X[Pipeline failed]
    C -. error .-> X
    D -. error after mutation .-> R[Guarded rollback]
    E -. error .-> R
    R --> G[Rolled back and verified]
~~~

**Verified** status is recorded only when post-deployment checks pass. A deploy job exiting with code 0 alone is not sufficient proof that the application is ready to serve users.

## 2. Preparing the Lab Environment

Create a dedicated lab branch in the GitLab CI/CD repository. Use a staging environment or a recoverable test namespace. Never simulate failures by breaking production or deleting live data.

The sample pipeline below uses a small release manifest file to illustrate passing artifact identifiers between jobs. In real projects, replace manifest creation with build and publish commands for packages or container images. Manifests should record the commit SHA, pipeline ID, and immutable artifact identifier, such as an image digest formatted as **registry.example.com/app@sha256:...**.

The scripts **ci/deploy.sh**, **ci/smoke-test.sh**, and **ci/rollback.sh** in this example are repository-provided scripts. They must invoke your actual deployment platform, inspect release state, and return accurate exit codes. Parameter syntax shown here serves as an illustrative contract for those scripts, not built-in GitLab commands.

## 3. Sample Pipeline with Failure Injection Points

Declare a **FAILURE_POINT** variable to select where a failure is injected. The default value **none** executes the normal path. Use this simulation variable strictly on test branches and test environments; never allow untrusted pipelines to control operations against live environments.

~~~yaml
image: alpine:3.21

stages:
  - validate
  - package
  - test
  - deploy
  - verify
  - rollback

variables:
  FAILURE_POINT: "none"

validate_contract:
  stage: validate
  interruptible: true
  script:
    - test -n "$CI_COMMIT_SHA"
    - test -n "$CI_PIPELINE_ID"
    - |
      if [ "$FAILURE_POINT" = "validate" ]; then
        echo "Simulating input contract failure" >&2
        exit 1
      fi

package_release:
  stage: package
  interruptible: true
  script:
    - mkdir -p dist
    - printf 'commit=%s\npipeline=%s\n' "$CI_COMMIT_SHA" "$CI_PIPELINE_ID" > dist/release.txt
    - sha256sum dist/release.txt > dist/release.sha256
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

test_contract:
  stage: test
  needs:
    - job: package_release
      artifacts: true
  interruptible: true
  retry:
    max: 1
    when: runner_system_failure
  script:
    - test -s dist/release.txt
    - sha256sum -c dist/release.sha256
    - |
      if [ "$FAILURE_POINT" = "test" ]; then
        echo "Simulating artifact test failure" >&2
        exit 1
      fi

cancel_probe:
  stage: test
  rules:
    - if: '$FAILURE_POINT == "cancel"'
    - when: never
  interruptible: true
  script:
    - echo "Job waiting; cancel the pipeline in the GitLab UI"
    - sleep 300

deploy_staging:
  stage: deploy
  needs:
    - job: package_release
      artifacts: true
    - job: test_contract
      artifacts: false
    - job: cancel_probe
      artifacts: false
      optional: true
  resource_group: staging
  interruptible: false
  environment:
    name: staging
  script:
    - test -s dist/release.txt
    - ./ci/deploy.sh staging dist/release.txt
    - |
      if [ "$FAILURE_POINT" = "deploy" ]; then
        echo "Simulating failure after deploy command updated staging" >&2
        exit 1
      fi

verify_staging:
  stage: verify
  needs:
    - job: deploy_staging
      artifacts: false
  interruptible: true
  script:
    - ./ci/smoke-test.sh staging
    - |
      if [ "$FAILURE_POINT" = "verify" ]; then
        echo "Simulating post-deploy verification failure" >&2
        exit 1
      fi

rollback_staging:
  stage: rollback
  when: on_failure
  resource_group: staging
  script:
    - ./ci/rollback.sh staging --only-if-pipeline "$CI_PIPELINE_ID"
    - ./ci/smoke-test.sh staging
~~~

In this pipeline:

- **package_release** generates the manifest and checksum; artifacts are saved for downstream jobs to download.
- **test_contract** verifies the artifact exists and passes integrity checks. The job retries at most once when the runner reports a system failure.
- **cancel_probe** is created only when **FAILURE_POINT=cancel**, giving learners time to cancel the pipeline while the job is running.
- **deploy_staging** receives artifacts from **package_release** while waiting for **test_contract** to succeed. The optional dependency on **cancel_probe** makes deploy wait on it when cancellation mode is enabled without failing the pipeline when that job is omitted. **resource_group: staging** prevents concurrent deployments to the same environment.
- **verify_staging** verifies the application post-deployment.
- **rollback_staging** runs when the pipeline fails. The rollback script must inspect deployment history and restore only if the current pipeline actually mutated the environment. If the failure occurred prior to deployment, the script exits successfully after logging that no changes needed reverting.

**rollback_staging** must look up the previous stable release from the deployment management system or release metadata. Never use a mutable tag like **latest** as a rollback target. Store the image digest or immutable artifact identifier of the verified release.

The rollback job in this example omits **environment** to avoid recording a spurious deployment in GitLab history when the guard determines the pipeline never touched staging and performs a no-op. The rollback script should record genuine rollback events in the target platform's deployment history.

## 4. Verifying the Happy Path

Run the pipeline with **FAILURE_POINT=none**. Watch each job in the pipeline graph and inspect job traces:

1. **validate_contract** confirms commit SHA and pipeline ID are non-empty.
2. **package_release** writes **dist/release.txt** and **dist/release.sha256**.
3. **test_contract** downloads the artifact, runs **sha256sum -c**, and completes successfully.
4. **deploy_staging** deploys the exact manifest created during packaging.
5. **verify_staging** runs smoke tests and confirms the application is ready.
6. **rollback_staging** does not run because no job failed.

Inspect the manifest and checksum contents in job traces or downloaded artifacts. Cross-check commit SHA and pipeline ID against the active pipeline. When using container images, compare the built digest, the digest stored in release metadata, and the digest actually running in staging.

The success contract is met when all mandatory jobs are green, artifacts trace back to the commit, the environment runs that exact artifact, and smoke tests pass.

## 5. Simulating Failures at Each Stage

Open **Build > Pipelines > Run pipeline** on the lab branch and set **FAILURE_POINT** per scenario. Each run launches a fresh pipeline so statuses and side effects can be compared cleanly.

| **FAILURE_POINT** Value | Injection Point | Expected Observation |
| --- | --- | --- |
| **validate** | Input check | Pipeline stops at validate; package and deploy do not run |
| **test** | Artifact check | Package succeeds, test fails; deploy is skipped |
| **deploy** | After deploy script updates staging | Deploy job fails; rollback checks release history and restores prior version |
| **verify** | After smoke test | Verify fails; rollback restores prior version and re-runs smoke tests |
| **cancel** | Waiting job in test stage | Pipeline is canceled; deploy never starts |
| **none** | No fault injected | Entire flow succeeds |

**Validate failure:** set **FAILURE_POINT=validate**. Confirm the job turns red and subsequent stages do not run. If rollback is invoked, it must determine the pipeline has not deployed anything and leave staging untouched.

**Test failure:** set **FAILURE_POINT=test**. Confirm artifacts were created, yet deploy does not run because a mandatory upstream dependency failed. This enforces a critical rule: producing a package does not authorize releasing that package.

**Deploy failure:** set **FAILURE_POINT=deploy**. The deploy script runs first, then the job exits non-zero. In a test environment, this simulates a state-mutating operation failing during a control step. Rollback must detect that the current pipeline's deployment was applied and restore the prior release.

**Verify failure:** set **FAILURE_POINT=verify**. Deployment and initial smoke tests run, then the job returns the simulated error. Rollback must execute, revert staging to the previous stable version, and re-verify. If rollback itself fails, the pipeline must remain failed and logs must pinpoint which recovery step failed.

Do not conclude from a simulated fault that real deployment scripts can roll back safely. Separately verify recovery behavior on your target platform, including data migrations, schema changes, external configs, and side effects already emitted.

## 6. Simulating Pipeline Cancellation

Set **FAILURE_POINT=cancel** and run the pipeline. **cancel_probe** appears in the test stage and sleeps for 300 seconds. While the job is running, open the pipeline page and select **Cancel pipeline**.

Verify the following:

- The pipeline transitions to `canceled`; **cancel_probe** is not marked successful.
- The deploy job in the downstream stage does not start.
- No new deployment is recorded in staging.
- Canceled jobs must never be interpreted as having completed work or cleaned up all external resources.

**interruptible: true** permits GitLab to cancel the job when auto-cancel redundant pipelines policies apply. **interruptible: false** on deploy prevents the job from being auto-canceled merely because a new commit arrives under that policy. This setting does not stop an authorized user from manually canceling a pipeline, nor does it make a deployment transactional or self-reverting.

Canceling a pipeline mid-deployment can leave partial state depending on the deployment platform and when the stop signal arrives. If cancellation occurs after the environment was mutated, inspect actual release state and run an independent rollback workflow. A `canceled` pipeline does not trigger **when: on_failure** jobs because `canceled` and `failed` are distinct statuses.

Cleanup tasks should be idempotent and enforce expirations on temporary resources. Never rely solely on **after_script** or shell traps to delete remote resources: processes can be killed abruptly, runners can disconnect, or jobs can time out. For ephemeral environments, attach owner/TTL metadata to resources and run an independent garbage-collection task.

## 7. Verifying Retries and Idempotency

A retry spawns a new execution attempt for a failed job. It does not revert external state or undo side effects from the prior attempt. If a job uploaded a package, created a release, or updated an environment before failing, a retry can repeat that action.

In this example, **test_contract** configures:

~~~yaml
retry:
  max: 1
  when: runner_system_failure
~~~

This instructs GitLab to retry at most once only when the runner encounters a system failure. A test error returned deliberately by a script, such as **FAILURE_POINT=test**, is a job logic failure and does not match this retry condition. This is intentional: you should not automatically re-run failing assertions or deterministic misconfigurations.

To verify retries:

1. Use a test runner where system errors can be observed or wait for an approved transient runner failure in a test environment.
2. Confirm the job fails with the runner error type configured in **retry**.
3. Observe GitLab scheduling a retry attempt and recording attempts in job history.
4. Confirm the retried run uses the exact same commit and pipeline artifact identifiers.
5. Verify no duplicate packages, releases, or deployments were created.

If you cannot safely trigger a runner system error on demand, verify manual retry: run a job while a test dependency is temporarily unavailable, restore the dependency, and click **Retry** on the job. Distinguish clearly between manual retries and YAML automatic **retry** policies. Never use simulated **script_failure** errors as proof that **runner_system_failure** works.

Operations with side effects must be designed to be idempotent. Common practices include:

- Use commit SHA and pipeline ID as traceability keys; for release creation, add idempotency keys supported by the application or target platform.
- Publish artifacts once and promote the exact same artifact across environments; never rebuild inside deploy or rollback jobs.
- Use image digests or checksums instead of overwritable tags.
- Before modifying an environment, compare desired state against current state.
- Serialize operations on the same environment with **resource_group**.
- Store operation outcomes and deployment history in persistent systems rather than only on a job's local filesystem.

Enable retries only for clearly transient failures, such as runner errors or recoverable network hiccups. Overly broad retries slow feedback, mask real bugs, and repeat side effects. For script or test failures, fix the root cause and launch a new pipeline, or intentionally retry after verifying inputs.

## 8. Designing and Testing Rollback

Rollback is a controlled deployment operation that restores an environment to a prior stable release. It must identify the exact target version, enforce proper authorization, serialize against other deploy operations, and verify the result afterward.

In the sample pipeline, **rollback_staging** uses **when: on_failure**. **ci/rollback.sh** should perform these steps:

1. Read the staging environment's deployment history.
2. Confirm the current pipeline created or altered the active deployment. If no changes were applied, log a no-op and exit zero.
3. Retrieve the digest or artifact reference of the stable release immediately preceding the current deployment.
4. Re-deploy that exact prior artifact; never rebuild the old source branch.
5. Wait for rollout completion, then invoke smoke tests.
6. Record the rollback outcome, before/after versions, and pipeline ID for traceability.

The **--only-if-pipeline** flag in the example illustrates a required script guard: roll back only when the active state was created by this failing pipeline. This stops a pre-deploy validation or test failure from mistakenly rolling back a valid preexisting deployment.

Putting **resource_group: staging** on both deploy and rollback prevents both operations from running concurrently on staging. If multiple pipelines are queued, consider release ordering and verify the current active release right before rolling back. Never revert to an older version if a newer pipeline subsequently deployed and passed verification.

Application rollbacks cannot always undo data changes. Database migrations may not be backward-compatible; outbound emails, payments, or external API calls cannot be recalled. For stateful changes, plan expand/contract patterns, backups, reversible migrations, or forward fixes. Rehearse on staging with representative data before adopting the workflow for production.

If a rollback fails, never mark the pipeline as recovered. Preserve logs and release metadata, report the environment as unverified, and follow your team's incident response process for manual remediation.

## 9. State and Expected Behavior Reference Table

| Scenario | Pipeline / Job Status | Does Deploy Run? | Rollback |
| --- | --- | --- | --- |
| Normal path | Mandatory jobs succeed | Yes | Does not run |
| Validate fails | Pipeline fails at validate | No | Guard confirms no changes; no-op |
| Test fails | Pipeline fails at test | No | Guard confirms no changes; no-op |
| Deploy fails after mutating environment | Pipeline fails at deploy | Started | Restores prior version if current pipeline's release is active |
| Verify fails | Pipeline fails at verify | Deploy completed | Restores prior version and re-verifies |
| Canceled in test stage | Pipeline canceled | No | Does not auto-run; inspect actual state if needed |
| Canceled mid-deploy | Pipeline or job canceled | May have partially mutated | Investigate live state; run independent rollback if needed |
| Runner system failure on job with retry | Job retried up to max once | Only if required dependencies eventually succeed | Does not auto-roll back just because of retry |
| Rollback fails | Pipeline stays failed | Not considered recovered | Requires incident response and manual verification |

## 10. Common Design Pitfalls

**Retrying all errors:** setting **retry: 2** without scoping error types repeats deterministic logic failures and slows pipelines. Target specific transient error types, monitor attempt counts, and keep traces from earlier attempts.

**Deploying from mutable tags:** using **latest** or overwritable tags makes rollbacks uncertain as to which exact artifact bytes are restored. Store immutable digests in release metadata and deploy by digest.

**Rebuilding on rollback:** rebuilding old source can produce a different artifact because dependencies, base images, or toolchains changed. Promote the previously verified artifact instead.

**Treating cancellation as rollback:** GitLab stops the job, not external changes already dispatched. Inspect live state and maintain an independent recovery process.

**Unguarded rollbacks:** a pre-deploy test failure must never revert a healthy live release. Scripts must check which pipeline created the active deployment.

**Concurrent deploys on one environment:** overlapping jobs can interleave steps, letting older builds overwrite newer ones. Use **resource_group**, enforce release ordering, and reject stale revisions where policy forbids them.

**Checking only job exit codes:** a deploy script returning 0 does not prove the app is serving the intended version. Verify endpoints, rollout status, and live versions/digests.

**Exposing fault-injection variables:** fault-control variables can be abused if left active in production or untrusted pipelines. Restrict branches, environments, and pipeline variable permissions; remove simulation hooks after completing the lab if no longer needed.

## 11. Lab Completion Criteria

Mark the lab complete once evidence is collected for every item below:

- [ ] Pipeline runs normally from validate through verify, tracing artifacts back to commit SHA and pipeline ID.
- [ ] Validate and test failures fail the pipeline and prevent deploy from running.
- [ ] A deploy failure after mutating the environment triggers a guarded rollback.
- [ ] A verify failure restores the prior stable artifact and passes re-executed smoke tests.
- [ ] Cancellation during the test stage produces `canceled` status and never starts deploy.
- [ ] Observed automatic retry for configured runner errors or manual retry after recovering a transient dependency.
- [ ] Retries do not duplicate artifacts or deployments; side-effecting steps are idempotent.
- [ ] Rollback leaves the environment untouched when failures occur before deploy.
- [ ] **resource_group** prevents deploy and rollback from running concurrently on staging.
- [ ] Logs and deployment history clearly capture commit, artifact digest, pipeline ID, and final outcome.

Save pipeline URLs, job traces for each scenario, artifact manifests, checksums, and deployment history. In your report, document the simulated scenario, observed GitLab state, final environment state, and verification evidence. Never declare a rollback successful solely because the rollback job turned green; confirm the actual version running live.

After completing this lab, teams can apply the same contract to design pipeline tests for merge requests, scheduled releases, and production deployments. Keep these invariants consistent: immutable artifacts, explicit deploy gates, selective retries, transparent cancellations, and traceable rollbacks.
