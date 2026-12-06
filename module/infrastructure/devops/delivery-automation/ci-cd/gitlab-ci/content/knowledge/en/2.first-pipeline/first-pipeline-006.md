# Introducing Intentional Failures to Understand Success and Failure Conditions

A pipeline is only truly useful when the team understands why it succeeds or fails. An intuitive way to learn is to introduce an intentional failure in a small test job, observe the job and pipeline statuses, and then change the configuration to see which conditions alter the outcome.

In the **Hands-On GitLab CI/CD Pipeline Design with `.gitlab-ci.yml`** module, learners build pipelines from jobs, stages, rules, and runners through to building, testing, packaging, and deployment. This lesson focuses on how GitLab evaluates execution results, how command exit codes affect job status, and how an allowed failure can affect the overall pipeline status.

We will use a simple test pipeline. The failure is generated using an explicit `exit 1` command that can be toggled in a testing environment. This exercise helps distinguish configuration errors, runtime job errors, and allowed failures without breaking real source code or release environments.

## 1. Where Are Success and Failure Determined?

GitLab CI/CD has several distinct processing phases. When an event such as a push or merge request creation occurs, GitLab evaluates the pipeline configuration, determines which jobs are included in the pipeline, and schedules jobs for runners. Runners execute the script and send back statuses, logs, and results to GitLab.

A pipeline can encounter issues at the following layers:

| Layer | Examples | Typical Symptoms |
|---|---|---|
| Pipeline creation and config validation | Invalid YAML syntax, invalid job declaration, referencing non-existent configuration | GitLab reports an error creating the pipeline; jobs are not executed by runners |
| Pipeline or job selection conditions | `workflow: rules` prevents pipeline creation; `rules` excludes a job from the pipeline | Pipeline is not created or the job does not appear in that pipeline |
| Scheduling and runner | No matching runner, runner disabled or not picking up jobs | Job stays in `pending`/`stuck` state; script has not started |
| Script execution | Command returns a non-zero exit code, test suite detects an error | Job transitions to `failed`, unless the failure is allowed |
| Status aggregation | A required job fails, or a failing job is configured with `allow_failure` | Pipeline may become `failed` or still succeed with warnings |

The key point is that **a pipeline can only evaluate execution results after the pipeline is created and the relevant jobs run**. Invalid YAML configuration is an error during pipeline creation; an `exit 1` command is an error while a runner executes a job. These two errors require different investigation approaches.

### Command exit codes

In a shell, an exit code of `0` usually indicates a command completed successfully; a non-zero code indicates the command reported an error. For example:

```sh
echo "Valid check"
exit 0
```

The `exit 0` command terminates the script with a successful result. Conversely:

```sh
echo "Creating failure for testing"
exit 1
```

The `exit 1` command terminates the script with an error code. If the job does not allow failure, GitLab marks the job as `failed` and that failure can fail the pipeline.

A check command can also return a non-zero exit code on its own when a condition is not met:

```sh
test 2 -eq 2  # returns 0
test 2 -eq 3  # returns 1
```

In real pipelines, commands such as unit tests, formatting checks, static analysis, or output file verification return exit codes to report results to CI/CD.

## 2. Create a Pipeline with an Intentionally Failing Job

Before experimenting, use a separate branch, such as `lab/intentional-failure`, in a test repository. Do not put intentionally failing commands into release branches. The example below has only verification/packaging stages and no deployment jobs.

Create or update `.gitlab-ci.yml`:

```yaml
stages:
  - verify
  - package

check_passes:
  stage: verify
  script:
    - echo "Running passing check"
    - test 2 -eq 2

fail_on_purpose:
  stage: verify
  script:
    - echo "This job intentionally exits with an error code"
    - exit 1

package_demo:
  stage: package
  script:
    - echo "Packaging only runs when verify stage completes"
```

In this configuration:

- `check_passes` runs a check that is always true and finishes successfully.
- `fail_on_purpose` prints a message and exits with exit code `1`.
- `package_demo` belongs to a later stage and runs only after required jobs in the `verify` stage complete successfully.

Two jobs in the same stage can run in parallel if enough runners are available. Thus, `check_passes` can succeed while `fail_on_purpose` fails. One job's result does not erase the status of the other job.

With the default `allow_failure: false`, the failure in `fail_on_purpose` is a required failure. The pipeline will fail; the `package` stage will not proceed under the normal stage flow. Depending on timing and execution state, sibling jobs in the same stage may have already finished or may still be running.

### Observe on GitLab

After committing the file to the test branch and opening the corresponding pipeline:

1. Open **Build > Pipelines** in the project and select the newly run pipeline.
2. Observe the overall status of the pipeline.
3. Open the `check_passes` job, verify the log shows the check, and confirm the job finished successfully.
4. Open the `fail_on_purpose` job, find the message printed by the script, and observe the non-zero exit code.
5. Observe `package_demo`. Because the verification stage has a failed required job, the job in the later stage will not execute under the normal flow.

When reading the log, look for the last command or the first relevant error message. The `exit 1` line in the example is the intentionally introduced cause. In a real job, errors may originate from failed assertions, compilers, test runners, access permissions, missing dependencies, or connections to external services.

## 3. Allow a Job to Fail While Letting the Pipeline Continue

Not every error needs to halt the entire workflow. Some jobs may be informational, experimental checks, or not yet mandatory conditions. GitLab provides the `allow_failure` attribute to determine whether a failing job causes the pipeline to be considered failed.

Try replacing the `fail_on_purpose` job with the following configuration:

```yaml
fail_on_purpose:
  stage: verify
  script:
    - echo "Job still fails intentionally"
    - exit 1
  allow_failure: true
```

Now, the job is still recorded as `failed`, and the UI may display a warning for the job. However, GitLab treats that failure as allowed when aggregating pipeline status. If the remaining required jobs succeed, the pipeline can finish successfully with a warning, and the `package` stage can continue.

Compare the two configurations:

| Configuration | Job status when script returns code 1 | Impact on pipeline |
|---|---|---|
| `allow_failure: false` or attribute omitted (default for normal jobs) | Failed | A failed required job can fail the pipeline and block subsequent stages from running |
| `allow_failure: true` | Failed, marked as an allowed failure | The pipeline can continue; the failure does not fail the pipeline if there are no other required failures |

`allow_failure: true` does not turn a failing command into a succeeding one. It changes how GitLab uses the job result when deciding pipeline status. Therefore, use this attribute deliberately. If applied to mandatory quality tests or critical security checks, the pipeline may appear green even when that job detects issues.

### When should `allow_failure` be used?

Some cases to consider:

- An experimental analysis job is being rolled out gradually and the team wants to collect results before making it mandatory.
- A job produces auxiliary reports that do not affect the correctness of the main artifact.
- An optional check runs to provide additional context for reviewers.

Do not allow failures on steps needed to guarantee product quality or release safety, such as mandatory tests, high-severity dependency checks, or artifact verification prior to production deployment. Specific policies should match the product's risk profile.

## 4. Distinguish Failures, Skipped Jobs, and Waiting Jobs

A pipeline does not have only success and failure states. When investigating, inspect the status of each job and the conditions that cause a job to execute.

### Job not selected by rules

For example:

```yaml
lint_main:
  stage: verify
  script:
    - ./ci/lint.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
    - when: never
```

This job is included in the pipeline only when the `main` branch condition matches. On other branches, the final rule prevents the job from being added to the pipeline. This is a conditional decision, not an error caused by a failed script.

Similarly, `workflow: rules` controls whether a pipeline is created for an event at all. If no rule permits creating a pipeline, there may be no pipeline to run. That differs from a pipeline that ran and transitioned to `failed`.

### Pending or stuck jobs

A `pending` job usually means GitLab has not yet found a matching runner ready to pick up the job, or runners do not meet conditions such as tags, usage scope, or active status. When the script has not started yet, you cannot conclude that the source code caused an execution failure.

Check:

- Which tags the job requires and whether runners have matching tags.
- Whether a runner is online and permitted to pick up jobs for the project.
- Whether the runner restricts allowed pipeline types or branches.
- Whether the runner has sufficient capacity and a properly configured executor.

### Manual jobs

A `manual` job requires a user to actively trigger it. If the job is optional, the pipeline can proceed without running it. If the job is configured as a mandatory condition using `allow_failure: false`, the pipeline may enter a `blocked` state until the job is run or handled according to team policy.

Example of a manual review gate in a test environment:

```yaml
manual_review:
  stage: verify
  script:
    - echo "Manual review step completed"
  when: manual
  allow_failure: false
```

In this example, the job must be triggered manually and is a mandatory condition. A `blocked` status indicates the pipeline is waiting for action, not that the script failed.

## 5. Pipeline Status Decision Flow

The diagram below describes how to distinguish the main cases:

```mermaid
flowchart TD
    A[Push or pipeline trigger event] --> B[GitLab validates configuration]
    B --> C{Configuration valid?}
    C -- No --> D[Pipeline creation error]
    C -- Yes --> E{Pipeline allowed by workflow?}
    E -- No --> F[No pipeline created]
    E -- Yes --> G[GitLab selects jobs via rules]
    G --> H{Runner available to pick up job?}
    H -- Not yet --> I[Job pending or stuck]
    H -- Yes --> J[Runner executes script]
    J --> K{Exit code successful?}
    K -- Yes --> L[Job passed]
    K -- No --> M{allow_failure enabled?}
    M -- No --> N[Required job failed]
    M -- Yes --> O[Allowed job failed]
    L --> P[Aggregate pipeline result]
    N --> P
    O --> P
    P --> Q{Any required failures?}
    Q -- Yes --> R[Pipeline failed]
    Q -- No --> S[Pipeline can succeed]
```

This diagram is a conceptual model. Real pipelines may include manual jobs, canceled jobs, dependencies via `needs`, `when: on_failure` conditions, or multiple execution branches. Those mechanisms affect when jobs run and how statuses are aggregated, without changing the fundamental meaning of exit codes and `allow_failure`.

## 6. Test Failures Using Assertions Instead of Only `exit 1`

The `exit 1` command is helpful for illustrating mechanics, yet real tests normally fail when an expected condition is not met. For example, suppose a team wants to verify that an output file exists:

```yaml
verify_output:
  stage: verify
  script:
    - ./ci/build.sh
    - test -f dist/application.zip
```

The `test -f` command returns exit code `0` if the file exists and is a regular file; if the file does not exist or fails the condition, the command returns a non-zero exit code. The job then fails, helping the pipeline catch when a build did not produce the expected output.

You can write the check with clearer output messages:

```sh
if [ -f dist/application.zip ]; then
  echo "Artifact found"
else
  echo "Artifact dist/application.zip not found"
  exit 1
fi
```

In CI/CD, prioritize checking conditions meaningful to the product: tests must pass, output files must exist, checksums must match, configuration must be valid, or images must build successfully. An intentional failure is strictly a learning tool and a way to verify how the pipeline responds.

## 7. Practice Exercise: Change a Condition and Predict the Outcome

Perform this on a test branch using a pipeline without production deployment permissions.

**Step 1 — Create a required failure.**

Use the pipeline from section 2, keeping the default `allow_failure`. Run the pipeline and record the statuses of `check_passes`, `fail_on_purpose`, `package_demo`, and the overall pipeline.

**Step 2 — Allow the failure.**

Add `allow_failure: true` to `fail_on_purpose`. Commit the change and run the pipeline again. Observe whether the job still shows as failed, whether the pipeline continues to `package_demo`, and how the overall status changes.

**Step 3 — Restore success.**

Replace `exit 1` with `exit 0`, or remove the intentional failure command. Rerun the pipeline and confirm both jobs in the `verify` stage succeed. Then verify that `package_demo` executes.

**Step 4 — Create a meaningful check failure.**

Replace the `exit` command with an assertion, such as `test -f dist/application.zip`. Run a test when the file does not exist yet, then create the file in the right location and run again. Compare the logs and exit codes of both runs.

**Step 5 — Restore the configuration.**

Remove the demo failing job or revert it to a normal check before merging changes into a shared branch. Confirm that no intentional failure commands remain in the release pipeline.

Upon completion, learners should be able to explain:

1. Why does a failed job cause the pipeline to fail in the first run?
2. Why can `allow_failure: true` let the subsequent stage continue?
3. How does a job excluded by `rules` differ from a job that ran and returned an error code?
4. At which layer can a `pending` job caused by missing runners be resolved?
5. Why is testing with assertions more valuable than a hardcoded `exit 1` in a real pipeline?

## 8. Safety Principles When Creating Intentional Failures

Test failures can help a team verify detection and incident-handling capabilities, but their scope must be limited to avoid affecting software delivery workflows.

- Test on a separate branch or sandbox project; clearly state that the change intentionally introduces a failure.
- Only use test jobs that have no permissions to deploy, delete data, or modify infrastructure.
- Never put secrets, production tokens, or sensitive credentials into logs for testing.
- Do not use runners with production access for untrusted test code.
- Never set `allow_failure: true` on mandatory check steps just to make a pipeline turn green.
- Once done observing, restore the configuration and confirm the pipeline behaves normally before merging.

A green pipeline does not by itself prove that a product is safe or correct. It only indicates that the required jobs included in the pipeline satisfied the conditions declared by the team. If tests are missing or failures are inadvertently allowed, a pipeline can succeed while quality remains unmet.

## 9. Conclusion

Introducing an intentional failure is a simple way to observe the relationship between script exit codes, job status, and overall pipeline outcome. A command returning a non-zero exit code usually causes the job to fail; if the job is a mandatory condition, that error can fail the pipeline and stop subsequent stages from continuing. When `allow_failure: true` is configured, the job can still fail, but the failure is ignored when aggregating pipeline status.

When reading a pipeline, first determine whether the configuration was able to create a pipeline, whether the job was selected by `rules`, whether a runner executed the script, and whether failure was allowed. Analyzing layer by layer helps pinpoint the true cause, design reliable tests, and keep the GitLab CI/CD workflow accurately reflecting the quality conditions the team expects.
