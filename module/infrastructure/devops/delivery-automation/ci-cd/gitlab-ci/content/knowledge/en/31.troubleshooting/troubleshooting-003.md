# Job Pending Due to Mismatched Runner Tags, Status, or Scope

When a GitLab CI/CD job is in the `pending` state, GitLab is waiting for an eligible GitLab Runner to pick up the job. At this stage, none of the commands in `script` have been executed yet. A runner must simultaneously satisfy requirements for tags, active status, permitted project scope, ref protection policy, and processing capacity. If even one condition is not met, the job may keep waiting; the UI sometimes displays an additional notice that the job is "stuck".

This lesson guides you through tracing each condition to locate an eligible runner, fix configuration in the right place, and confirm the job is picked up.

## How does GitLab select a runner?

The scheduler looks for a single runner capable of taking the job based on the pipeline configuration and runner policies. Conditions are evaluated against the same runner: multiple separate runners cannot combine their tags or access permissions to jointly satisfy one job.

```mermaid
flowchart TD
    A[Job ready to be scheduled] --> B{Runner within project scope?}
    B -- No --> X[No eligible runner]
    B -- Yes --> C{Runner online and not paused?}
    C -- No --> X
    C -- Yes --> D{Runner has all job tags?}
    D -- No --> X
    D -- Yes --> E{Runner allowed to run this ref?}
    E -- No --> X
    E -- Yes --> F{Processing slot available?}
    F -- No --> G[Job waits for free slot]
    F -- Yes --> H[Runner picks up job]
```

Therefore, seeing a runner online in the admin page is not enough to conclude it can run a pending job. You must cross-check all conditions below.

## 1. Matching Job and Runner Tags

GitLab uses `tags` to select a runner capable of executing a job. Every tag declared on the job must be present on the runner that picks up the job. A runner may carry additional tags; extra tags do not prevent it from running the job.

Example of a job requiring both `linux` and `docker`:

```yaml
package:
  stage: build
  tags:
    - linux
    - docker
  script:
    - ./build.sh
```

A runner with tags `linux`, `docker`, and `cache` satisfies this requirement. A runner with only `linux`, or with `docker` and `shell`, does not qualify because it lacks at least one required tag. Tags must match the values configured in GitLab.

Inspect the effective job configuration, including tags set via `default: tags`, configuration inherited via `extends`, or `include`d YAML files. A job may receive default tags even if its own definition has no `tags` line. Use CI Lint or Pipeline Editor to inspect the configuration merged by GitLab if the project has multiple configuration files.

### Jobs without declared tags

If a job has no tags, it requires a runner configured to allow running untagged jobs (usually shown as **Run untagged jobs**). If this option is disabled on all runners eligible to serve the project, untagged jobs will not be picked up.

Conversely, enabling **Run untagged jobs** does not enable a runner to pick up a job that declared tags the runner lacks. For tagged jobs, the runner must still have all of those tags.

### How to fix

- If the job requires a specific environment, add the missing tags to a dedicated runner with the right executor and tools.
- If the job can run on existing runners, adjust the job's `tags` to match runner capabilities.
- If the job is untagged, enable **Run untagged jobs** on an appropriate runner or assign explicit tags to both the job and runner.
- After fixing, re-verify that all job tags appear together on at least one runner permitted to take the job.

Do not remove tags just to make a job run if those tags represent real requirements, such as a Linux runner, Docker, or a production deployment environment.

## 2. Checking Runner Operational Status

The runner must be able to reach GitLab and must not be paused. On the project's **Settings > CI/CD > Runners** page (exact names or locations may vary by GitLab version), check whether the runner is online or offline and whether it is paused. If the runner belongs to a group or instance, open the corresponding management page to view its status and permissions.

- **Online:** the runner contacted GitLab recently. You still need to check tags, scope, refs, and processing slots.
- **Offline:** the runner has not contacted GitLab within the interval GitLab uses to evaluate status. Check the host machine, runner service, network, DNS, proxy, TLS, and GitLab reachability.
- **Paused:** the runner has been paused and will not pick up new jobs. Resume it only when the pause is no longer needed and the runner is permitted to serve the project.

On a Linux machine running GitLab Runner as a system service, an administrator can check with these commands:

```bash
sudo gitlab-runner status
sudo gitlab-runner verify
sudo journalctl -u gitlab-runner -n 100 --no-pager
```

`status` reports the runner service state on the host; `verify` checks whether configured runners can authenticate with GitLab; logs help find connectivity or configuration errors. If the runner runs in Docker, inspect the container and its logs:

```bash
docker ps --filter name=gitlab-runner
docker logs --tail 100 gitlab-runner
```

Service or container names may vary depending on installation method. Do not include runner authentication tokens, registration tokens, or secrets in shared logs or public issue reports.

An online runner with a job still pending usually points to tags, scope, protected refs, or capacity. Executor errors that appear after the runner picks up the job typically cause the job to transition to running and then fail; that is a different investigation branch from a job never being picked up.

## 3. Confirming the Runner Is Within Project Scope

A runner must be shared with or assigned to the right project. GitLab has three common runner scopes:

| Runner type | Usage scope | What to confirm |
| --- | --- | --- |
| Project runner | Explicitly assigned projects | Runner is assigned to the right project and enabled |
| Group runner | Projects in the group and supported subgroups | Group runners are enabled for the project; project belongs to the right group |
| Instance runner | Projects permitted by administrators | Instance runners are enabled at the instance level and not disabled on the project |

On the project's runners page, verify whether the runner actually appears in the list of available runners or exists only in another project, group, or instance. If the project recently moved groups or changed group/instance runner settings, re-confirm scope after the change.

A runner can be online with completely matching tags and still never be considered a candidate by the scheduler if it is not permitted to serve that project.

## 4. Checking Protected Runner and Ref Policies

A runner marked **Protected** only picks up jobs running on protected branches or protected tags per GitLab policy. For example, a runner dedicated to production deployments is protected, while the current pipeline runs on an unprotected feature branch. In that case, the runner is ineligible even if tags match and it is online.

Cross-check three pieces of information:

1. Which branch or tag is the pipeline's ref?
2. Is that ref marked protected in **Settings > Repository > Protected branches/tags**?
3. Does the runner have the **Protected** option enabled?

If the job needs to deploy to production, keep the production runner protected and run the job on a protected ref according to the project's release workflow. If the job only needs testing on a feature branch, use a testing runner compliant with that policy. Do not unprotect a production runner just to resolve a pending job.

## 5. Checking Capacity and Concurrency Limits

A runner can be online, have the right tags, and be in scope, yet have all slots busy. When all job execution slots are occupied, new jobs keep waiting until a slot frees up.

For self-managed GitLab Runners, inspect the limits in runner configuration:

- `concurrent` limits the total number of jobs the GitLab Runner process can run concurrently.
- `limit` limits the number of concurrent jobs for a single runner entry defined in the configuration.
- Check the list of running jobs, host resources, and autoscaling configuration if the runner provisions execution machines on demand.

For example, if `concurrent` is set lower than the number of arriving jobs, jobs exceeding the slot count will wait even while the runner is online. Increase limits only when the host, executor, and infrastructure have enough CPU, memory, disk space, and network capacity. Setting limits too high can slow jobs down or overload the runner host.

If the runner has no free slots, wait for current jobs to finish or adjust capacity to actual load. If the runner appears idle yet the job remains pending, continue checking tags, scope, and protected refs rather than merely increasing `concurrent`.

## Step-by-Step Diagnostic Workflow

Follow these steps on the specific pending job:

1. Open the job and read the status message. Record the project, pipeline, branch/tag, and job name.
2. Inspect the merged CI/CD configuration to determine the exact list of `tags` the job requires.
3. In the project's available runner list, look for a single runner that has every required tag.
4. For that runner, check online/offline status, pause state, and permission to run untagged jobs if the job declares no tags.
5. Confirm the runner is within project scope and not restricted by group or instance settings.
6. Match the runner's protected setting against the pipeline's branch/tag.
7. Check concurrency slots and runner logs if all prior conditions pass.
8. Fix the mismatched condition in the corresponding management location, then rerun the pipeline to confirm.

The table below helps narrow down from symptoms quickly:

| Symptom | Common cause | Where to check |
| --- | --- | --- |
| No runners online | Runner service stopped, host disconnected, or runner paused | Service status, GitLab connectivity, and pause flag |
| Runner online yet job stays pending | Missing one or more tags, wrong scope, or protected ref mismatch | Compare all tags; confirm project/group/instance and ref |
| Job without `tags` stays pending | No eligible runner allows untagged jobs | **Run untagged jobs** option |
| Job only stays pending during peak hours | All runner slots busy or concurrency limit too low | Running jobs, `concurrent`, `limit`, and machine resources |
| Runner visible in group yet project cannot use it | Group runners disabled for the project or project outside that scope | Runner settings at group and project levels |
| Feature branch job not picked up by production runner | Production runner only accepts protected branches/tags | Runner protected setting and pipeline ref |

## Troubleshooting Examples

### Case A: Job requires a tag the runner lacks

Job declares:

```yaml
deploy_staging:
  stage: deploy
  tags:
    - linux
    - docker
    - staging
  script:
    - ./deploy-staging.sh
```

An online runner has tags `linux` and `docker`, but lacks `staging`. The job will not be picked up by this runner. If that runner is genuinely permitted to deploy to staging, add the `staging` tag in runner configuration. If the runner lacks permissions or staging deployment tools, keep the job's requirement and choose an appropriate staging runner.

### Case B: Untagged job and runner rejects untagged jobs

The job has only `script` and declares no `tags`. A runner is assigned to the project, but the **Run untagged jobs** option is off. Enable the option on an appropriate runner, or assign explicit tags to the job and configure matching tags on the runner. Choose the approach matching the project's workload isolation policy.

### Case C: Runner has matching tags yet rejects a feature branch

The runner has all tags and is online, yet it is marked **Protected**. The pipeline runs on an unprotected branch, so the runner is ineligible. Use a test runner allowed to run feature branches; keep the production runner protected to restrict deployment permissions.

## Verification After Fixing

After updating YAML or runner settings:

- Confirm at least one runner simultaneously satisfies the job's tags, status, scope, and ref policy.
- Rerun the pipeline on the right branch or tag to verify.
- Open the job and confirm the status transitions from `pending` to `running`, while checking the name of the runner that picked up the job.
- Monitor the log to confirm the job runs with the expected executor and environment.
- If the job remains pending, re-read the latest status message and check the merged CI/CD configuration; avoid changing multiple conditions at once as that makes isolating the cause harder.

Do not share runner tokens or secrets in diagnostic reports. For production runners, maintain tags, project scope, and protected policies according to the principle of least privilege.

## Key Takeaway

A job stays pending because runner selection has not succeeded. Look for a single runner that has every tag of the job, is active, is permitted to serve the current project and ref, and has an available processing slot. Checking in that order pinpoints the bottleneck and fixes configuration in the right place.
