# Handling cancellation and not assuming every cleanup step is guaranteed to run

CI/CD pipelines frequently create temporary resources such as Kubernetes namespaces, preview environments, containers, test databases, cloud resources, or deployment locks. When a job finishes normally, scripts can delete these resources. However, jobs can also be canceled, time out, lose Runner connectivity, or suffer abrupt host shutdowns. In those scenarios, cleanup commands may never run to completion.

Safe design treats in-job cleanup as best-effort and pairs it with an independent out-of-band reclamation mechanism. GitLab provides `after_script`, `interruptible`, timeouts, and auto-cancel modes to control job lifecycles. These features handle many cases, yet do not turn a job into a guarantee that every resource gets deleted.

This lesson focuses on understanding cancellation states, the limits of `after_script`, choosing which jobs can be interrupted, and designing cleanup that is repeatable or completed by an independent reaper.

## 1. Ways a job can stop

Not every job termination follows the same execution path:

| Scenario | What happens | Impact on cleanup |
| --- | --- | --- |
| Pending job is canceled | Job transitions to `canceled` before any script runs | Neither `script` nor `after_script` executes on the Runner |
| User cancels a running job | Job transitions through `canceling`; current command is handled per Runner stop mechanism, remaining script commands are skipped; `after_script` may run | Chance for best-effort cleanup if Runner stays healthy and not force-canceled |
| Force cancel | Job transitions to `canceled` immediately without waiting for `after_script`; job token is revoked | Cannot rely on in-job cleanup |
| Job timeout | Job is marked `failed` when exceeding time limit | `after_script` does not run by default if timeout ends the job; reserve dedicated time beforehand if it needs a chance to run |
| Pipeline auto-cancel | Some jobs are canceled on a new commit or when another job fails, depending on config | Running jobs may run best-effort cleanup; pending or unstarted jobs cannot clean up |
| Runner stopped or execution host lost | Job process may be terminated along with its execution environment | In-job cleanup may not run or finish |
| Host, network, or executor failure | Runner cannot continue orchestrating or reporting results | No guarantee the job will reach `after_script` |

Therefore, "job was canceled" does not indicate whether cleanup ran. You must distinguish job status, termination cause, whether the Runner remained operational, and the actual state of external resources.

## 2. How does GitLab handle canceling a running job?

When a user cancels a running job, GitLab marks the job as `canceling`. The currently running command is allowed to terminate according to the Runner's stop handling; remaining commands in `before_script` or `script` are skipped. If the job defines `after_script`, that section is started before the job transitions to `canceled`.

While `after_script` handles a canceled job, the predefined variable `CI_JOB_STATUS` has the value `canceled`. This allows the script to record the stop reason or pick the appropriate cleanup branch.

Example logging status and attempting cleanup:

~~~yaml
temporary-environment:
  script:
    - ./ci/create-preview.sh
    - ./ci/run-smoke-tests.sh
  after_script:
    - |
      echo "Job status in after_script: $CI_JOB_STATUS"
      ./ci/cleanup-preview-best-effort.sh || echo "Cleanup needs external follow-up."
~~~

`after_script` runs when a job is canceled while `before_script` or `script` is executing. Running `after_script` on cancel was introduced in GitLab 17.0 and became generally available in GitLab 17.3; check the versions of GitLab and Runner in your environment.

Force cancel is a different situation: GitLab does not wait for `after_script`, revokes the job token, and instructs the Runner to stop the job immediately. Thus, if an operator needs to terminate a hung job immediately, they can choose force cancel, accepting that in-job cleanup will be skipped.

## 3. `after_script` is useful but has limits

`after_script` is suited for short post-processing tasks such as collecting logs, generating reports, deleting temporary files in the working directory, or calling best-effort cleanup APIs. It is not a `finally` block guaranteed under all conditions.

Key behaviors to remember:

- `after_script` runs in a new shell, separate from `before_script` and `script`.
- The working directory is reset to the job's default working directory.
- Shell variables `export`ed in `script`, aliases, and shell state are not carried over into `after_script`.
- GitLab-provided CI/CD variables are still available in `after_script`.
- `after_script` has its own timeout, defaulting to 5 minutes; adjustable via `RUNNER_AFTER_SCRIPT_TIMEOUT`.
- Errors or timeouts in `after_script` do not alter the exit code of `script` by default.
- `after_script` also runs when a job fails with `script_failure`; do not assume it runs for every other Runner or executor failure type.
- `after_script` runs before cache and artifact uploads; files created or modified here can be included in cache/artifacts if within declared paths.
- If a job times out, `after_script` does not run by default unless a timeout budget was pre-allocated to give it room to execute.
- `after_script` runs when a job is canceled during `before_script` or `script`, except on force cancel or when the Runner can no longer continue.

A common mistake is exporting a resource ID into a shell variable and expecting `after_script` to read it:

~~~yaml
deploy-preview:
  script:
    - export PREVIEW_ID="$(./ci/create-preview.sh)"
    - ./ci/test-preview.sh "$PREVIEW_ID"
  after_script:
    - ./ci/delete-preview.sh "$PREVIEW_ID"
~~~

`PREVIEW_ID` exported in `script`'s shell does not exist in `after_script`'s fresh shell. Write the ID to a file in the working directory so the later section can read it:

~~~yaml
deploy-preview:
  script:
    - ./ci/create-preview.sh > preview-id.txt
    - ./ci/test-preview.sh "$(cat preview-id.txt)"
  after_script:
    - |
      if [ -s preview-id.txt ]; then
        ./ci/delete-preview.sh "$(cat preview-id.txt)" || echo "External cleanup required."
      fi
~~~

A file only passes data between sections of the same job while the workspace persists. It does not guarantee the file was written before cancellation, nor does it guarantee `after_script` will run. Therefore, the resource management system must still record resource ownership on the provisioning service side.

## 4. Reserving a time budget so cleanup has a chance to run

If `script` consumes the entire job timeout, GitLab Runner has no remaining time to execute `after_script`. You can set maximum durations for `script` and `after_script` shorter than the job timeout to leave time for post-processing.

Example:

~~~yaml
integration-with-cleanup:
  timeout: 20m
  variables:
    RUNNER_SCRIPT_TIMEOUT: 15m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 3m
  script:
    - ./ci/start-integration-environment.sh
    - ./ci/run-integration-tests.sh
  after_script:
    - ./ci/cleanup-integration-environment.sh
~~~

The sum of `RUNNER_SCRIPT_TIMEOUT` and `RUNNER_AFTER_SCRIPT_TIMEOUT` must not exceed the job timeout. In the example, `script` gets up to 15 minutes, `after_script` gets up to 3 minutes, leaving about 2 minutes for Runner completion steps and result uploads. Actual timing also depends on the Runner and executor.

Timeouts are no substitute for handling cancellation. When a job is force-canceled, a host is lost, or a Runner stops abruptly, a time budget cannot guarantee cleanup.

## 5. Using `interruptible` appropriately per job type

`interruptible` controls whether a job can be auto-canceled when GitLab creates a new pipeline for a new commit on the same ref. It is not a switch protecting a job from every form of cancellation.

- `interruptible: true`: the job can be canceled by the auto-cancel redundant pipelines feature if `workflow:auto_cancel:on_new_commit` is configured accordingly.
- `interruptible: false`: the job is not considered interruptible under that auto-cancel policy once started; this is the default.
- If auto-cancel is disabled, `interruptible` has no effect.
- Authorized users can still cancel the job manually; force cancel, timeouts, and Runner failures are also not prevented by `interruptible: false`.

Builds and tests can typically be marked `interruptible: true` if stopping mid-run leaves no external state needing preservation. Deployment jobs, migrations, or operations modifying shared resources must be evaluated carefully before permitting automatic interruption.

Example allowing auto-cancel only on interruptible jobs:

~~~yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - test
  - deploy

unit-tests:
  stage: test
  interruptible: true
  script:
    - ./gradlew --no-daemon test

deploy-production:
  stage: deploy
  interruptible: false
  script:
    - ./ci/deploy-production.sh
~~~

With `on_new_commit: interruptible`, only jobs with `interruptible: true` are auto-canceled on new commits. The deployment job is set to `false` so it is not dropped by this mechanism after starting. This configuration does not prevent manual cancellation or Runner shutdowns.

### `conservative` mode

`workflow:auto_cancel:on_new_commit` also supports:

| Value | Behavior |
| --- | --- |
| `conservative` | Cancels the old pipeline if no `interruptible: false` job has started; this is the default |
| `interruptible` | Only cancels jobs marked `interruptible: true` |
| `none` | Does not auto-cancel jobs on new commits |

In `conservative` mode, a job that has not started is considered interruptible. Once an `interruptible: false` job has started, the pipeline is no longer eligible for auto-cancel under this mode.

GitLab also provides `workflow:auto_cancel:on_job_failure`. If set to `all`, other running jobs may be canceled immediately when any job fails. Evaluate this setting carefully if your pipeline has jobs holding temporary resources or performing external modifications.

## 6. Do not rely on a final-stage cleanup job

A common pipeline pattern adds a `cleanup` stage with `when: always`:

~~~yaml
stages:
  - build
  - test
  - cleanup

cleanup-preview:
  stage: cleanup
  when: always
  script:
    - ./ci/cleanup-preview.sh
~~~

`when: always` allows the job to run regardless of the success/failure status of previous stages under normal pipeline conditions. Yet the cleanup job still has to be picked up and executed by a Runner. If the pipeline is canceled, a pending cleanup job can be canceled along with the pipeline; if no Runner is available or connectivity drops, cleanup cannot run.

Thus, a cleanup stage is helpful for normal completion flows and certain standard failures. It is not a guaranteed cleanup mechanism when the entire pipeline is canceled or infrastructure is lost.

## 7. Designing idempotent cleanup

Idempotent cleanup is an operation that can be called multiple times while yielding the same final outcome. If a resource has already been deleted, subsequent cleanup runs should return a "clean" status rather than raising a fatal error.

A cleanup script should:

- Accept an explicit resource ID rather than guessing from display names.
- Check whether the resource exists before deleting.
- Treat a "not found" state as already clean.
- Delete only resources owned by the current project/pipeline/job.
- Have bounded timeouts and retries for transient network errors.
- Avoid accidentally deleting resources created by other users or pipelines.
- Log the resource ID, timestamp, status, and errors so systems outside the pipeline can follow up.

Illustrative shell example:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if [ -z "$1" ]; then
  echo "resource id is required" >&2
  exit 2
fi
RESOURCE_ID="$1"

if ./ci/resource-exists.sh "$RESOURCE_ID"; then
  ./ci/delete-resource.sh "$RESOURCE_ID"
else
  echo "Resource already absent: $RESOURCE_ID"
fi
~~~

Real-world scripts must verify ownership before deleting. Never let callers pass an arbitrary ID and delete any resource accessible to the job's token.

## 8. Registering resources upon creation

If a pipeline creates a resource first and writes its ID to a file afterward, the job could be canceled between those two steps. The resource would then exist without any record for cleanup.

A better design has the provisioning service attach ownership metadata or record a lease in the resource management system at creation time. Recommended attributes include:

| Metadata | Purpose |
| --- | --- |
| Project ID/path | Identifies the owning project |
| Pipeline ID | Identifies the pipeline that created the resource |
| Job ID | Traces back to the creating job |
| Commit SHA/ref | Identifies the related source code |
| Resource ID | Unique identifier of the resource |
| Created at | Records creation timestamp |
| Expires at / TTL | Defines when the resource expires |
| Owner/team | Identifies the responsible person or team |
| State/lease | Tracks whether the resource is still in use or eligible for reclamation |

If the target system supports tags/labels, attach ownership fields right inside the creation request. This lets a cleanup controller discover the resource even if the job never managed to write the ID to its workspace.

## 9. Using TTLs, leases, and an independent reaper

For resources external to the Runner, a more reliable approach is setting a Time To Live (TTL) or lease from creation time:

1. The job requests resource creation and passes owner metadata.
2. The resource manager stores the resource ID, owner, expiration time, and lease.
3. While the job remains active, the system can renew the lease via heartbeats.
4. When the job finishes normally, `after_script` requests resource deletion or closes the lease.
5. If the job is canceled, times out, or the Runner disappears, the lease expires.
6. An independent cleanup controller or scheduled janitor finds expired resources, checks owner/state, and deletes them.
7. Deletion results are written to an audit log; transient errors are retried on the next scan.

~~~mermaid
flowchart TD
    A[Job requests resource creation] --> B[Resource manager attaches owner and TTL]
    B --> C[Job uses resource]
    C --> D{Job finishes normally?}
    D -->|Yes| E[after_script attempts cleanup]
    D -->|No| F[Lease expires]
    E --> G{Deleted successfully?}
    G -->|Yes| H[Resource is clean]
    G -->|No| F
    F --> I[Cleanup controller scans expired resources]
    I --> J[Verify ownership and state]
    J --> K[Delete and write audit log]
~~~

The TTL must be long enough for legitimate usage and renewable while the job is active. Do not set TTLs too short, causing resources to be deleted while tests or deployments are still running. For critical operations, the cleanup controller must verify lease/state before deleting to avoid reclaiming resources still actively in use.

## 10. Terminating child processes and handling signals

A job may spawn child processes such as dev servers, browsers, containers, or test workers. When the Runner stops the job, child processes may need time to close connections and flush data.

A shell script can install signal handlers to attempt an orderly shutdown of child processes:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

SERVER_PID=""

cleanup() {
  if [ -n "$SERVER_PID" ] && kill -0 "$SERVER_PID" 2>/dev/null; then
    kill -TERM "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" || true
  fi
}

trap cleanup EXIT
trap 'cleanup; exit 143' TERM

./ci/start-test-server.sh &
SERVER_PID=$!
./ci/run-tests.sh
~~~

Signal handlers are only an extra layer of protection. They depend on the shell, executor, process tree, and how the Runner delivers signals. If processes are force-killed, containers deleted, or hosts shut down, handlers may not run. Cleanup functions must also be idempotent since they can be invoked from multiple exit paths.

For GitLab Runner, `SIGQUIT` is used for graceful shutdown: the Runner stops accepting new jobs and waits for running jobs to finish. `SIGINT` or `SIGTERM` instructs the Runner to abort running builds and exit sooner. Runner administrators should use the proper signals and avoid killing individual child processes in ways that prevent the Runner from coordinating cleanup.

## 11. Protecting deployment jobs and shared resources

Not every job can be canceled safely. For jobs mutating external state, identify safe interruption points and recovery procedures:

- Builds/tests can be interrupted if all outputs are temporary and leave no shared state behind.
- Deployments can leave half-applied versions if stopped mid-update.
- Database migrations may have partially applied changes before cancellation.
- Cloud-provisioning jobs may have created resources without recording IDs.
- Lock-holding jobs must ensure locks have leases or automatic expiration.

`resource_group` serializes jobs accessing a shared logical resource, such as allowing only one production deploy job at a time. It does not clean up resources upon cancellation, nor does it replace leases/TTLs on the target system.

If a deployment must avoid auto-cancellation, set `interruptible: false` and choose an appropriate `workflow:auto_cancel` policy. At the same time, design deployments to be resumable or reversible, with clear release states and independent recovery procedures.

## 12. Pipeline example with best-effort cleanup and TTL fallback

The example below creates a preview environment, writes the resource ID to a file, and attempts deletion in `after_script`. The resource manager is assumed to track TTL/owner metadata so a cleanup controller can reclaim it if the job does not reach cleanup.

~~~yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - preview

preview-test:
  stage: preview
  interruptible: true
  timeout: 25m
  variables:
    RUNNER_SCRIPT_TIMEOUT: 20m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 3m
  script:
    - |
      set -euo pipefail
      ./ci/create-preview.sh \
        --project "$CI_PROJECT_ID" \
        --pipeline "$CI_PIPELINE_ID" \
        --job "$CI_JOB_ID" \
        --ttl 2h > preview-resource-id.txt
      RESOURCE_ID="$(cat preview-resource-id.txt)"
      ./ci/run-preview-tests.sh "$RESOURCE_ID"
  after_script:
    - |
      if [ -s preview-resource-id.txt ]; then
        RESOURCE_ID="$(cat preview-resource-id.txt)"
        ./ci/delete-preview.sh "$RESOURCE_ID" || \
          echo "Preview cleanup deferred to the resource janitor."
      else
        echo "No resource ID recorded; owner-based TTL cleanup is required."
      fi
  artifacts:
    when: always
    paths:
      - preview-resource-id.txt
    expire_in: 1 day
~~~

Assumptions to configure for a real system:

- `create-preview.sh` provisions the resource with project/pipeline/job ownership and TTL on the resource manager side.
- The resource manager returns a unique ID, not a potentially colliding name.
- `delete-preview.sh` verifies ownership and can be called repeatedly.
- An independent cleanup controller scans expired-TTL resources; it does not depend on job artifacts or workspaces.
- Setting `interruptible: true` is appropriate only because preview jobs can be safely interrupted under project policy.
- `artifacts:when: always` saves the file whenever the job can complete upload; it does not guarantee artifact upload on force cancel or Runner failures.

The example does not use `after_script` to claim the resource is guaranteed to be deleted. If the job is canceled before writing the ID, TTL/owner metadata still lets the janitor locate the resource.

## 13. Decision table for choosing cleanup mechanisms

| Mechanism | When to use | Limitations |
| --- | --- | --- |
| `after_script` | Short cleanup after script completion or normal job cancellation | Not guaranteed on force cancel, default timeout, Runner/host loss, or unstarted jobs |
| Shell `trap` | Stopping child processes and freeing resources within the same shell | Does not run if process is force-killed or executor/host disappears |
| Cleanup job with `when: always` | Cleanup inside a pipeline flow that continues orchestrating jobs | Cleanup job itself can still be canceled or fail to be picked up by a Runner |
| `interruptible` | Allowing auto-cancel of safely stoppable jobs | Only controls redundant-pipeline auto-cancel; does not prevent all cancellation types |
| `resource_group` | Preventing multiple concurrent jobs from mutating the same resource | Does not perform cleanup and does not replace leases |
| TTL/lease | Automatic resource expiration after a duration | Requires resource manager support and proper expiration sizing |
| Cleanup controller/janitor | Reclaiming resources when pipelines or Runners cannot clean up | Requires operations, auditing, permissions, and safeguards against deleting active resources |

For resources outside the Runner, combine best-effort in-job cleanup with TTLs/leases and an independent reaper. Resource criticality dictates whether additional approvals, auditing, or rollback mechanisms are needed.

## 14. Diagnosing leftover resources after job cancellation

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Job canceled but no `after_script` logs | Job had not started, force cancel used, Runner lost, or unsupported version | Check cancel timing, job status, cancel type, and Runner version |
| `after_script` ran but resource ID not found | ID was only in a `script` shell variable or was not written before cancellation | Write ID to file and register owner metadata immediately upon creation |
| Cleanup reports success yet resource still exists | API only accepted async delete request, resource is terminating, or wrong ID deleted | Verify actual state in the resource manager after requesting deletion |
| Cleanup fails due to invalid token | Job token revoked during force cancel or credentials lack permission | Do not rely on job tokens for the janitor; use a separate least-privilege identity |
| Job timed out and skipped cleanup | `script` consumed the entire job timeout | Set appropriate `RUNNER_SCRIPT_TIMEOUT` and `RUNNER_AFTER_SCRIPT_TIMEOUT` |
| Cleanup stage did not run | Pipeline/job canceled before Runner executed the cleanup job | Use TTL/leases and an independent cleanup controller |
| Resource deleted while job still running | TTL too short or lease not renewed | Increase TTL appropriately, add heartbeats, and check active state before deleting |
| Cleanup deleted a different resource | Colliding resource names or ownership not verified | Use unique resource IDs and validate project/pipeline/job ownership |
| Child processes still running after job ends | Process tree missed signals or executor failed to reap | Inspect signal propagation, PID 1, executor, and Runner configuration |

When investigating, record the pipeline ID, job ID, resource ID, owner labels, creation/cancellation timestamps, lease status, and cleanup API responses. Never write credentials or secrets into job logs.

## 15. Practice

Create a lab job that provisions a preview resource with owner metadata including project ID, pipeline ID, and job ID, while setting a TTL. Run the job to completion to observe `after_script` deleting the resource. Run again and cancel the job while `script` is active; verify the job transitions through `canceling`, `after_script` gets an opportunity to run, and the resource is deleted if the Runner remains healthy.

Next, test canceling a job while still pending and using force cancel in the lab environment. Observe the absence of cleanup logs. Do not perform force cancel on production environments or critical resources. Wait for the TTL to expire and verify the independent cleanup controller reclaims leftover resources.

Try configuring `RUNNER_SCRIPT_TIMEOUT` smaller than the job timeout to reserve time for `after_script`. Create a test script that runs longer than the allowed script duration and check whether the cleanup section runs within its allocated budget. Then intentionally cause `after_script` to fail and observe job status; do not rely on job exit code to conclude resources were cleaned up.

Finally, run two pipelines concurrently to verify owner metadata and resource IDs do not collide. Invoke cleanup twice to verify idempotency, attempt to delete an already-absent resource, and confirm the janitor does not delete resources with active leases. Document the behaviors of normal in-job cleanup, cleanup on cancel, and janitor-driven cleanup.

## References

- [GitLab Docs: after_script and job scripts](https://docs.gitlab.com/ci/yaml/#after_script)
- [GitLab Docs: Cancel jobs](https://docs.gitlab.com/ci/jobs/#cancel-a-job)
- [GitLab Docs: interruptible and auto-cancel](https://docs.gitlab.com/ci/yaml/#interruptible)
- [GitLab Docs: Configure script and after_script timeouts](https://docs.gitlab.com/ci/runners/configure_runners/#set-script-and-after_script-timeouts)
- [GitLab Runner Docs: Signals and shutdown](https://docs.gitlab.com/runner/commands/#signals)
- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
