# Checking for Leftover Data and Credentials After Jobs

A CI/CD job may finish successfully while data it used remains behind on the runner, cache, artifacts, containers, volumes, logs, or external servers. This matters especially when jobs handle tokens, SSH keys, cloud configuration files, registry credentials, test datasets, or database snapshots.

GitLab Runner performs some automatic cleanup steps, yet you cannot assume every trace has vanished. Runners may retain persistent storage across jobs; scripts may copy secrets into other directories; caches and artifacts are uploaded to storage backends; logs are persisted in GitLab; and container images and build caches follow their own lifecycles. Therefore, operators must know where data flows, what gets cleaned automatically, what requires explicit configuration, and how to verify after a job finishes.

This lesson belongs to the **Runner Operations** chapter of the **Designing GitLab CI/CD Pipelines with `.gitlab-ci.yml`** module. Learners will map leftover data across executors; inspect workspaces, caches, artifacts, logs, containers, volumes, and credentials; design in-job cleanup; audit runner hosts; respond to exposed secrets; and choose data removal strategies matching each storage type.

## 1. Distinguishing Job Completion from Data Removal

When GitLab Runner marks a job complete, that indicates execution finished according to GitLab's job state. It does not prove every file, copy, or credential created by the job was purged from all storage locations.

Distinguish four separate activities:

| Activity | Objective | Example |
|---|---|---|
| Job cleanup | Delete temporary files and unneeded job data | Remove a token file written inside the workspace |
| Executor cleanup | Reclaim containers, pods, networks, or job compute resources | Delete a Docker container or Kubernetes pod |
| Retention cleanup | Purge off-runner stored data after an expiration window | Expire artifacts, delete temporary packages, prune caches |
| Secure erasure / environment destruction | Prevent data recovery after processing | Destroy single-use VMs and volume encryption keys |

File deletion commands like `rm` or `Remove-Item` typically only unlink filenames from the filesystem. They do not guarantee data blocks are wiped from SSDs, snapshots, backups, copy-on-write filesystems, or distributed storage. When stricter assurances are needed, use single-use ephemeral environments, encrypted storage, and platform-level key or volume destruction.

### Where Can Data Remain?

```mermaid
flowchart TD
    J[Running job] --> W[Workspace and temp directories]
    J --> C[Cache and artifacts]
    J --> E[Environment variables and secret files]
    J --> R[Containers, volumes, and networks]
    J --> L[Job trace and service logs]
    W --> H[Runner host or persistent storage]
    C --> G[GitLab artifact/cache storage or object storage]
    E --> H
    R --> H
    R --> K[Docker registry or image layers]
    L --> G
    G --> P[Retention, access control, and deletion policy]
    H --> X[Runner cleanup or host cleanup]
    K --> I[Image retention and registry cleanup]
```

Inspecting only the project directory cannot verify data already uploaded to GitLab, baked into Docker layers, written to volumes, or transmitted to external services.

## 2. Understanding the GitLab Job Cleanup Lifecycle

GitLab Runner processes jobs in multiple stages. Under standard configuration, the primary sequence includes:

1. Prepare source and fetch the repository.
2. Download cache if configured on the job.
3. Download artifacts from prior jobs if present.
4. Execute `before_script` and `script`.
5. Execute `after_script` if configured.
6. Upload cache.
7. Upload artifacts.
8. Upload additional report data if configured.
9. Run configured cleanup, including deleting file-type CI/CD variables from the working directory.

Crucially, `after_script` runs **before** cache and artifact uploads. If a secret file still sits inside an artifact/cache path during upload, that file can be uploaded to GitLab. Conversely, files created inside `after_script` can also end up in artifacts if placed inside declared paths.

GitLab Runner cleans up file-type variables in the final step. However, if a job copies a file variable's contents to another path, places it into cache, prints it to logs, or packages it into an image, automatic cleanup will not remove those copies.

### Limitations of after_script

`after_script` helps remove temporary files, yet it does not guarantee cleanup under all circumstances:

- Commands execute in a fresh shell separate from `script`; variables exported inside `script` are not automatically present.
- Jobs canceled while `before_script` or `script` is running can still run `after_script`.
- When a job times out, `after_script` does not run by default unless appropriate timeouts are configured.
- Force canceling may skip waiting for cleanup.
- Errors inside `after_script` do not fail the job by default; decide explicitly how cleanup failures should be handled.
- `after_script` has its own timeout, defaulting to 5 minutes.

When cleanup is mandatory, size script and cleanup timeouts so combined duration fits inside the overall job timeout. Enable reporting so cleanup failures surface in job status, while still keeping secret paths outside cache/artifact directories so a failed cleanup never accidentally uploads secrets.

## 3. Classifying Data and Credentials

Before auditing, list every category of data a job may create or consume.

| Data Type | Examples | Residual Risk |
|---|---|---|
| Source and build output | Repository checkout, binaries, bundles, generated code | Workspace, artifacts, or Docker layers |
| Dependency cache | npm, Maven, pip, Go modules | Caches may store configs or URLs embedding credentials |
| Secret files | SSH private keys, kubeconfigs, cloud credentials, certificates | Workspace, temp directories, volumes, or image layers |
| Environment secrets | Passwords, API keys, deploy tokens | Process environments, debug logs, or written files |
| Registry credentials | `.docker/config.json`, login tokens | Home directories, Docker configs, build logs |
| Package manager configs | `.npmrc`, `pip.conf`, Maven settings | Workspace, home directories, or caches |
| Service data | Database dumps, test fixtures, message queues | Service volumes, pod logs, or persistent storage |
| Container data | Writable layers, Docker volumes, build cache | Left on the Docker host after container exit |
| Kubernetes data | Pods, `emptyDir`, PVCs, Secrets | Pod cleanup, volumes, or cluster resources |
| Logs | Job traces, application logs, service logs, debug traces | GitLab, log aggregators, runner hosts |
| Runner credentials | Runner authentication token, certificates | `config.toml`, host filesystems, backups |

Not every piece of data must be deleted. Build artifacts may need retention for releases; dependency caches speed up builds; logs may require retention for auditing. The objective is knowing what must be retained, who can access it, and for how long.

## 4. Auditing Credentials

### Distinguishing Short-Lived Tokens from Long-Lived Secrets

`CI_JOB_TOKEN` is generated by GitLab per job. It remains valid only while the job runs and is revoked once the job ends. That limits reuse window if leaked, yet it does not erase copies of the token from files, caches, or logs. Even expired tokens can disclose project names, internal URLs, or other metadata if logged by a job.

Other credentials follow distinct lifecycles:

- Personal access tokens remain valid until revoked or expired.
- Deploy tokens and deploy keys can span multiple pipelines.
- SSH private keys, cloud keys, and kubeconfigs may never expire automatically.
- Vault- or cloud-identity-issued credentials carry their own leases/TTLs.
- Runner authentication tokens authenticate the runner manager to GitLab; they are not per-job tokens and live in runner configuration.

If a long-lived secret is written to an untrusted location, simply deleting the file is insufficient. Revoke or rotate the credential, audit access logs, and hunt down any copies that may have propagated.

### Masking Is Not Deletion

Masked CI/CD variables hide values printed to job logs under conditions supported by GitLab. Masking does not stop job code from reading the variable, sending it over the network, writing it to files, or transforming it so it no longer matches masking rules.

Avoid running these commands in pipelines handling secrets:

```bash
env
printenv
set -x
export
```

These commands can expose variable values into logs. In particular, `CI_DEBUG_TRACE` can expose variables and secrets accessible to the job. Enable debug tracing only during controlled investigations, restrict log access, and purge or scrub debug logs under security rules before wider sharing.

Never embed real tokens in YAML, CLI arguments, URLs, Dockerfile `ARG`/`ENV`, commits, caches, or artifacts. Prefer file-type variables, external secret integrations, or platform secret mounts. Grant only minimum permissions and lifetimes needed by the job.

### Auditing Without Printing Secret Values

When auditing a runner or job, verify filenames, permissions, modification times, and storage locations. Never use `cat`, `type`, `Get-Content`, `env`, or `printenv` to dump contents that could contain credentials.

Example listing potential credential files in the workspace:

```bash
find "$CI_PROJECT_DIR" -type f \
  \( -name ".env" -o -name ".npmrc" -o -name "config.json" \
     -o -name "id_rsa" -o -name "id_ed25519" \
     -o -name "*.pem" -o -name "*.key" \) -print
```

Filenames are merely indicators for investigation, not proof a file holds a secret. Other secrets carry different names or sit inside shared config files. Use approved secret scanners configured never to print matched values in logs.

## 5. Inspecting Workspaces, Caches, and Artifacts

### Workspaces

Workspaces typically hold checked-out code, script-generated files, artifacts downloaded from prior jobs, and temporary files. Check:

- Config files generated mid-job.
- Secret files copied from CI/CD variables.
- Database dumps or test fixtures.
- Hidden folders such as `.ssh`, `.aws`, `.kube`, `.docker`.
- Files created outside the build folder inside home or temp directories.

Never keep long-lived tools or secrets in the builds directory. Never assume job completion means arbitrary files written to the host by scripts were deleted.

### Cache

Caches are explicitly meant to persist data across runs. Consequently, anything placed in cache can be restored by subsequent jobs.

Cache configs should target only dependencies meant for reuse:

```yaml
cache:
  key:
    files:
      - package-lock.json
  paths:
    - .npm/
  policy: pull-push
```

Never cache entire home directories, cloud config directories, SSH folders, Docker credentials, or secret folders. Avoid caching the entire workspace without clear justification. Inspect files generated by `after_script`, as they can still be uploaded to cache.

### Artifacts

Artifacts are outputs stored in GitLab for downstream jobs or download. Artifacts survive after the runner cleans up containers and workspaces.

Include only intended outputs in artifacts:

```yaml
build:
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 7 days
```

Do not declare overly broad artifact paths such as the entire project or `.`, which can accidentally package hidden files and secrets. Set `expire_in` according to retention needs, and verify project/instance and object storage retention policies.

### Local Data vs. Server-Side Data

| Location | Who Manages Cleanup? | Where to Audit? |
|---|---|---|
| Local workspace | Runner, job script, or host admin | Builds directory |
| Local cache | Runner and host admin | Cache directory, Docker volumes |
| Remote cache | Cache backend/storage policy | Object storage or cache backend |
| Artifacts | GitLab retention and users with delete rights | Job artifacts, API, and storage admin |
| Job logs | GitLab job log retention/deletion policy | Job page and GitLab administration |
| Package/container registry | Registry retention/cleanup policies | Package or container registry |
| Centralized logs | Logging platform | Log aggregator and retention policy |

Deleting local files does not purge uploaded artifacts or job logs. Conversely, deleting artifacts on GitLab does not remove copies a job saved into a Docker volume or host directory.

## 6. Checking Leftovers by Executor

### Shell Executor

The Shell executor runs scripts directly on the Runner host and offers limited inter-job isolation. Sources typically live under the builds directory; caches sit inside the runner's working directory. Home folders, temp directories, toolchains, and script-created files can persist outside the workspace.

By default, source checkouts live under `<working-directory>/builds/<short-token>/<concurrent-id>/<namespace>/<project-name>`, and project caches reside under `<working-directory>/cache/<namespace>/<project-name>`. Actual paths can change with `builds_dir`, `cache_dir`, or `GIT_CLONE_PATH`.

Locations to inspect on Linux:

- Runner working directory.
- Builds and cache directories.
- Service account's home directory.
- `/tmp` and application temp directories.
- `.ssh`, `.aws`, `.kube`, `.docker`, `.config`.
- Lingering processes after jobs, sockets, open ports, or background services.
- Log files and core dumps.

On Windows, inspect the service account profile, `%TEMP%`, build/cache folders, credential stores, and lingering processes.

Avoid using a long-lived Shell runner for untrusted projects or users with differing privilege levels. If Job A can read files left on the same host by Job B, B's tokens and source code are exposed. Use separate runners per trust boundary or single-use environments for untrusted workloads.

On static runner hosts, consider enabling `FF_ENABLE_JOB_CLEANUP` to clean the build directory after each build. This supplements build directory cleanup but does not replace cleaning caches, home directories, temp folders, credential stores, logs, or external volumes. Only enable `GIT_STRATEGY: fetch` to reuse working copies when all users with access are trusted; older repository/submodule data can linger in local copies and reflogs.

### Docker Executor

The Docker executor launches build and service containers. Helper containers perform source cloning, caching, and artifact handling. While the Runner usually cleans up job containers and networks, configured persistent storage may remain.

Locations to inspect:

- Builds and cache directories.
- Docker volumes declared in `config.toml`.
- Host bind mounts.
- Volumes with `volume_keep = true`.
- Docker build cache and image layers.
- Container logs and daemon logs.
- Background containers launched manually by job scripts.
- Docker credentials and config files mounted into jobs.

Directories listed in `volumes = [...]` persist across builds. In particular, volumes kept with `volume_keep` require dedicated cleanup procedures. The Runner cannot purge data inside host directories intentionally mounted and preserved without corresponding administrative processes.

Inventory commands on a Docker host:

```bash
docker ps -a --filter "label=com.gitlab.gitlab-runner.managed=true"
docker volume ls
docker network ls
docker system df
clear-docker-cache space
```

`clear-docker-cache` deletes unused Runner-created containers and volumes. By default it operates in volume cleanup mode. It does not delete Docker images. To clean images or build caches, first verify which images other jobs still require.

Never run `docker volume prune` or `docker system prune -a` indiscriminately on a shared Docker daemon. Pruning can wipe volumes or images unreferenced by running containers yet still needed by other workflows. Inspect first, filter by Runner-managed labels, and schedule cleanup per storage policy.

On runners shared across multiple projects, the `if-not-present` pull policy can let a job reuse a private image already pulled by another job, even if the current job lacks credentials for that image. Choose pull policies matching your trust boundaries and registry policies; on multi-tenant runners, consider `always` or restricting to admin-preloaded images via `never`.

Never leave Docker credentials in `~/.docker/config.json` or `~/.dockercfg` of the Runner user on a shared host, as those credentials become available to every job running under that account. Credential helpers execute on the runner manager host; permit only trusted helpers and registries.

### Docker-in-Docker and Image Builds

When jobs run Docker-in-Docker, the Docker daemon can have a lifecycle separate from the build container. If jobs use the host's Docker socket, images, volumes, and build caches live on the shared host daemon.

Never bake credentials into Docker build contexts or image layers. Avoid:

- Copying `.npmrc`, `.docker/config.json`, or private keys into images.
- Passing secrets via Dockerfile `ARG` or `ENV`.
- Printing tokens to build logs.
- Leaving secrets inside the build folder before running `docker build .`.

Use `.dockerignore` to keep sensitive files out of build contexts:

```text
.env
.env.*
.npmrc
.docker/config.json
.ssh/
.aws/
.kube/
.ci-private/
*.pem
*.key
```

When credentials are needed during image builds, use BuildKit secret mounts or equivalent mechanisms so secrets never enter final layers. Inspect both build caches and image history before publishing.

### Kubernetes Executor

The Kubernetes executor launches one pod per job, containing a build container, a helper container, and any declared service containers. The Runner cleans up the pod after completion, though other resources may persist depending on configuration.

Inspect:

- Job pods stuck in running, failed, or terminating states.
- `emptyDir` and pod-attached data.
- PersistentVolumeClaims (PVCs) and PersistentVolumes (PVs).
- HostPath or custom volume mounts.
- Kubernetes Secrets, ConfigMaps, and external secret objects.
- Container logs, node logs, and log aggregators.
- Resources created by job scripts outside the job pod.

`emptyDir` follows the pod lifecycle; PVCs can outlive pod deletion. Deleting a pod does not guarantee backend storage, snapshots, or backups were erased.

Runner provides `cleanup_resources_timeout` to bound Kubernetes cleanup duration post-job. If the API server or cluster is degraded, pods may fail to delete on time. Operators must monitor leftover resources by namespace and labels while avoiding deleting pods or PVCs belonging to other workloads.

`cleanup_resources_timeout` defaults to 5 minutes. Raising it allows temporary cluster resources to linger longer; setting it too low may abort cleanup prematurely when the API server or nodes are slow.

On shared Kubernetes nodes, the `IfNotPresent` pull policy can likewise let jobs consume private images already cached on a node without independent pull credentials. Assess this risk when runners serve projects across trust boundaries.

Inventory commands that inspect metadata only without printing Secret contents:

```bash
kubectl get pods -n "$RUNNER_NAMESPACE" --show-labels
kubectl get pvc -n "$RUNNER_NAMESPACE"
kubectl get secrets -n "$RUNNER_NAMESPACE" \
  -o custom-columns=NAME:.metadata.name,TYPE:.type
```

Never run `kubectl get secret -o yaml` in shared logs or terminals because `data` fields contain base64-encoded values rather than encrypted data.

### SSH, Instance, and Custom Executors

With SSH or Instance executors, jobs run on remote machines. Workspaces, home directories, temp folders, and credentials depend on the remote account. Audit both the target machine and the Runner manager.

Custom executors can provision VMs, containers, directories, or resources via custom scripts. The Runner cannot track external resources managed by custom scripts. Design cleanup steps symmetrical to prepare steps, label resources with job IDs, and run a supervisor job/daemon to reap orphaned resources.

## 7. Designing In-Job Cleanup

Remove script-created secret files as soon as they are no longer needed. Place them in a dedicated restricted directory, never print them to console, and exclude that directory from artifacts and caches.

Example:

```yaml
deploy_test:
  stage: deploy
  variables:
    AFTER_SCRIPT_IGNORE_ERRORS: "false"
  script:
    - umask 077
    - mkdir -p "$CI_PROJECT_DIR/.ci-private"
    - chmod 700 "$CI_PROJECT_DIR/.ci-private"
    - printf '%s' "$DEPLOY_TOKEN" > "$CI_PROJECT_DIR/.ci-private/deploy-token"
    - ./ci/deploy-test.sh "$CI_PROJECT_DIR/.ci-private/deploy-token"
  after_script:
    - rm -f "$CI_PROJECT_DIR/.ci-private/deploy-token"
    - rmdir "$CI_PROJECT_DIR/.ci-private"
  artifacts:
    paths:
      - reports/
    expire_in: 7 days
```

This example assumes the job script writes a temporary token file inside the workspace. `after_script` runs in a fresh shell, yet can still resolve the path via `CI_PROJECT_DIR`. The secret directory sits outside artifact paths. Setting `AFTER_SCRIPT_IGNORE_ERRORS: "false"` ensures cleanup failures are surfaced instead of ignored.

For file-type variables, GitLab Runner deletes the variable file automatically during job cleanup. If scripts copy that file elsewhere, delete the copies explicitly. Never add file-type variables or copies to caches or artifacts.

### Cleaning Temporary Data with Trap

In Bash, register cleanup handlers on normal shell exit or catchable signals:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

SECRET_DIR="$CI_PROJECT_DIR/.ci-private"

cleanup() {
  rm -f "$SECRET_DIR/deploy-token"
  rmdir "$SECRET_DIR" 2>/dev/null || true
}

mkdir -p "$SECRET_DIR"
chmod 700 "$SECRET_DIR"
trap cleanup EXIT HUP INT TERM

printf '%s' "$DEPLOY_TOKEN" > "$SECRET_DIR/deploy-token"
./ci/deploy-test.sh "$SECRET_DIR/deploy-token"
```

Traps provide an extra safety layer, not a substitute for runner-host cleanup. If the process is force-killed, the host loses power, or the container runtime crashes, traps may not run. Retain `after_script` for GitLab-handled scenarios and use single-use environments whenever sensitive data mandates strict erasure.

## 8. Auditing Job Logs, Service Logs, and Debug Output

Job logs can capture far more data than scripts explicitly print, including:

- Echoed command lines during execution.
- URLs embedding usernames/passwords.
- Exception stack traces containing request headers.
- Debug traces dumping environment variables.
- Service logs printing connection strings or test payloads.
- Build tools logging registry credentials or package URLs.
- Shell execution traces printing expanded commands.

Never enable `CI_DEBUG_TRACE` or `CI_DEBUG_SERVICES` in routine pipelines. When needed for troubleshooting, restrict log visibility, keep it enabled briefly, avoid running with broad credentials, and scrub logs afterward.

When a secret appears in logs:

1. Identify which credential was exposed and when the log was produced.
2. Revoke or rotate the credential if still valid.
3. Audit who had access to the job log and log aggregator.
4. Delete or restrict logs/artifacts according to permissions and retention policy.
5. Hunt down copies in caches, package registries, container images, and backups.
6. Document the incident and verify the old credential no longer works.

Do not rely solely on seeing `[MASKED]` in logs. Masking fails when secrets are transformed, encoded, or reformatted prior to printing.

## 9. Cleaning Up Runner Hosts and Residual Resources

Host administrators must maintain periodic audits independent of in-job cleanup.

### Linux Hosts

Identify the exact builds/cache directories in `config.toml` and the runner's working directory, then inspect stale files by age, size, and permissions:

```bash
find "$RUNNER_BUILDS_DIR" -type f \
  \( -name ".env" -o -name ".npmrc" -o -name "id_rsa" \
     -o -name "*.pem" -o -name "*.key" \) -print

find "$RUNNER_TEMP_DIR" -type f -mtime +1 -print
du -sh "$RUNNER_BUILDS_DIR" "$RUNNER_CACHE_DIR"
```

`RUNNER_BUILDS_DIR`, `RUNNER_TEMP_DIR`, and `RUNNER_CACHE_DIR` are administrator-defined variables for audit scripts, not predefined CI/CD variables. Substitute verified actual paths.

Never wipe entire builds/cache directories while the runner has active jobs. Pause and drain the runner, cross-check directories against active jobs, and prune by age and ownership. Avoid broad glob patterns that could delete data belonging to other projects.

### Windows Hosts

Use PowerShell to inspect metadata without reading file contents:

```powershell
Get-ChildItem -LiteralPath $RunnerBuildsDir -Force -Recurse -File |
  Where-Object {
    $_.Name -match '(^\\.env$|\\.npmrc$|id_rsa|id_ed25519|\\.pem$|\\.key$)'
  } |
  Select-Object FullName, Length, LastWriteTime
```

Check the service account profile, TEMP directory, credential stores, and running processes. Delete files only after confirming no active jobs use them and verifying owner and path.

### Docker Hosts

Inspect storage and Runner-managed resources before pruning:

```bash
docker system df
docker ps -a --filter "label=com.gitlab.gitlab-runner.managed=true"
docker volume ls
clear-docker-cache space
```

Schedule `clear-docker-cache` to reclaim unused containers and volumes. If the runner runs rootless Podman, run commands as the user owning storage. Never run cleanup as root when Podman data belongs to a non-root user; the command will see empty storage and miss the real data.

Docker images and build caches require separate cleanup policies. Keep frequently used images to prevent repeated pulls/builds while capping total usage and retention. On shared Docker daemons, prune only resources conclusively tied to the target runner/jobs.

### Kubernetes Clusters

Monitor lingering job pods, PVCs, Secrets, and logs inside runner namespaces. Use labels or owner references to tie resources to jobs. Never delete all PVCs or Secrets in a namespace simply because one job finished; the namespace may hold shared configuration and resources.

If pods remain stuck in terminating state, inspect finalizers, node health, API permissions, and Runner logs before force-deleting. Force deletion can leave orphaned processes or unmounted volumes on nodes.

## 10. Protecting Runner Authentication and Configuration

The runner authentication token differs from `CI_JOB_TOKEN`. The runner token lives in runner manager configuration and authenticates the runner to GitLab. It outlives individual jobs and is not revoked when a job ends.

Principles:

- Allow only runner admin accounts to read `config.toml` and certificate files.
- Never mount `config.toml` or runner tokens inside build containers.
- Never expose the Docker socket or host credential stores to jobs unless required.
- Never share home directories holding credentials across jobs from different trust boundaries.
- Use dedicated or ephemeral runners for untrusted projects.
- Revoke and replace runner tokens if config files are compromised.
- Protect backups of runner configs like a secret store.

Anyone with access to a runner host can read checked-out source code and runner credentials. Restrict OS, log, and backup access accordingly.

## 11. Responding to Leftover Data or Exposed Credentials

When finding unexpected files after a job, do not delete them immediately before understanding their origin if investigation is needed. Record safe metadata and identify the job ID, project, runner, executor, and storage tier. Never copy secret contents into tickets or investigation logs.

### Response Runbook

1. **Contain.** Pause the runner or block new jobs on the suspected host while keeping healthy runners serving valid jobs.
2. **Classify the data.** Determine whether the file is source, artifact, cache, secret, log, or runner credential.
3. **Locate all copies.** Inspect workspaces, home directories, temp folders, volumes, image layers, cache backends, artifacts, registries, and log aggregators.
4. **Assess credential validity.** Distinguish short-lived tokens from long-lived secrets; assess granted permissions and potential exposure window.
5. **Revoke or rotate.** Revoke exposed PATs, deploy tokens, SSH keys, cloud keys, kubeconfigs, or runner tokens.
6. **Delete copies per policy.** Purge artifacts, caches, logs, packages, or volumes in their authoritative systems; handle snapshots and backups by retention rules.
7. **Sanitize or replace the runner.** If host integrity cannot be verified, rebuild the machine from a clean image and issue new credentials.
8. **Verify.** Run a test job without real secrets; confirm old files are gone from managed locations and revoked credentials are rejected.
9. **Document.** Record timeline, scope, root cause, actions taken, and approvers per incident procedure.

If a secret existed solely in a verified local file and was never uploaded, removing the file per host procedure may suffice. Once a secret has entered logs, artifacts, caches, or image layers, address all copies and rotate the credential. A single delete command on the runner never proves safety.

## 12. Hands-On Exercise: Auditing Residual Data After a Job

Perform this exercise in a test project with an isolated runner. Use dummy tokens—never production credentials.

**Step 1 — Create test data.**

Create a simulated secret file in a temp directory, a build output file, a cache file, and an artifact report.

**Step 2 — Inspect before cleanup.**

Record filenames, paths, permissions, and creation timestamps. Never print secret values in job logs.

**Step 3 — Add after_script.**

Configure cleanup to remove the temporary secret file. Confirm the cleanup script locates the exact path even in a fresh shell.

**Step 4 — Check artifacts and cache.**

Upload only the report/output directory. Confirm the secret file never appears in artifacts or caches restored by subsequent jobs.

**Step 5 — Test the job token.**

Use `CI_JOB_TOKEN` to query a permitted endpoint during the test job. After the job finishes, test again from a controlled environment and verify the token is rejected.

**Step 6 — Inspect the Docker executor.**

Inspect containers, volumes, networks, and images post-job. Identify which resources the Runner removed and which persisted via persistent volumes or build cache.

**Step 7 — Inspect the Kubernetes executor if available.**

Inspect pods, PVCs, and Secret metadata in the runner namespace. Verify job pods are cleaned up while persistent volumes follow independent retention.

**Step 8 — Test cleanup failure.**

Force a cleanup failure on a dummy file. Observe job status and confirm the pipeline does not unintentionally upload sensitive files.

**Step 9 — Test job cancellation.**

Cancel a job mid-script. Check whether `after_script` runs; test timeouts separately to observe when default cleanup skips.

**Step 10 — Write a runbook.**

Document data locations by executor, cleanup owners, safe audit commands, retention windows, and credential rotation procedures.

Upon completion, you should be able to explain:

1. Why does job completion not mean all data is gone?
2. How does `CI_JOB_TOKEN` differ from a runner authentication token and a PAT?
3. Why can masked variables still be leaked?
4. When does `after_script` run relative to artifact/cache uploads?
5. Why can timeouts or force cancellations prevent cleanup from completing?
6. Why must caches and artifacts be audited separately?
7. Which volumes can persist after a Docker container exits?
8. Why does deleting a Kubernetes pod not delete its PVC?
9. Why does the Shell executor risk cross-job data leakage?
10. When must credentials be rotated and runners rebuilt rather than just deleting files?

## 13. Operational Principles

Know which data is created, where it lives, who owns it, and how long it stays. Scope workspaces and temp directories per job; cache only reusable dependencies; artifact only outputs meant to be kept. Never dump environments, enable debug tracing casually, or bake secrets into image layers or build contexts.

Use `after_script` and cleanup hooks for temporary files, yet verify cleanup at the runner host and storage backend levels. Docker volumes, host mounts, Kubernetes PVCs, logs, caches, and artifacts each require dedicated retention policies. When a credential is exposed, revoke or rotate it, scrub all copies, and verify the old token fails.

For untrusted workloads or strict data-erasure rules, prefer single-use runners, encrypted storage, and tearing down environments after each job. Never treat standard file deletion commands as proof of secure erasure.

## 14. Conclusion

Residual data after a job can remain inside workspaces, caches, artifacts, logs, containers, volumes, image layers, or external servers. GitLab Runner automatically cleans up certain resources and file-type variables, yet data copied by scripts or persisted to storage backends must be managed explicitly.

Audit by executor, narrow cache/artifact paths, remove secret files prior to upload, protect runner configs, and enforce retention policies. When secrets leak, handle both the credential itself and every copy created. Solid cleanup combines job scripts, runner hosts, storage backends, and credential lifecycle controls.

## References

- [GitLab Docs: Job execution flow](https://docs.gitlab.com/ci/jobs/job_execution/)
- [GitLab Docs: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Docs: CI/CD variables and security](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Troubleshooting CI/CD variables and debug logging](https://docs.gitlab.com/ci/variables/variables_troubleshooting/)
- [GitLab Docs: CI/CD YAML syntax — after_script](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Docker executor, cache cleanup and persistent storage](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Docs: Runner advanced configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
- [GitLab Docs: Shell executor](https://docs.gitlab.com/runner/executors/shell/)
- [GitLab Docs: Kubernetes executor](https://docs.gitlab.com/runner/executors/kubernetes/)
- [GitLab Docs: Runner security considerations](https://docs.gitlab.com/runner/security/)
