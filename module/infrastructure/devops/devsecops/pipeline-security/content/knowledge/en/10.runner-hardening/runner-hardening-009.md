# Data Cleanup and Identity Revocation After Every Run

CI/CD runners handle source code, dependencies, artifacts, tokens, and temporary data during every execution. When a job finishes, this data may remain on disk, in caches, background processes, containers, credential stores, or external service sessions. If a runner is reused without thorough cleaning, a subsequent job can read the previous job's data, reuse old credentials, or inherit a tampered workspace. Simply marking a job complete does not prove the runner has returned to a clean state.

Within **DEVSECOPS_PIPELINE_SECURITY**, runner lifecycles must be managed per run: identify created or consumed data and identities; stop child processes and workloads; remove temporary data within permitted scope; revoke or invalidate revocable credentials/sessions; verify clean state; and record audit evidence. Prefer ephemeral runners destroyed after each job. For long-lived runners, enforce reset or recreation procedures from standard images with checks prior to accepting the next job.

## 1. Why Post-Job Cleanup Is a Security Control

During a single run, a runner may ingest:

- Source code, configuration files, test fixtures, and pull-request-supplied data.
- Dependency archives, extracted packages, binaries, and build caches.
- Secrets passed via environment variables, temp files, credential helpers, or secret volumes.
- Git tokens, OIDC tokens, post-exchange credentials, and cloud sessions.
- Container images, layers, volumes, sockets, and background processes.
- Artifacts, logs, crash dumps, diagnostic bundles, and temporary files.
- Connection info, proxy configs, certificates, and runner metadata.

If a runner persists across multiple jobs, leftover data becomes an inter-run channel. An untrusted job can write scripts to shared directories, alter caches, or leave background processes waiting for the next job. The subsequent job may run under a different principal yet inherit altered system state.

Cleanup has three objectives:

1. **Data protection:** eliminate unneeded copies of source, secrets, credentials, temp files, and sensitive data.
2. **Run isolation:** prevent processes, workspaces, caches, volumes, or configs from an earlier job from affecting a later job.
3. **Privilege revocation:** reduce the chance of tokens, sessions, or identities remaining usable once work completes.

Cleanup does not replace isolating the runner while the job executes. If malicious code already read secrets or exfiltrated tokens externally, deleting local files does not revoke those copies. Credentials must be revoked at the issuing/receiving system and related activity investigated.

## 2. Prefer Ephemeral Runners

An ephemeral runner is created for a single job or run and then destroyed. This model reduces reliance on per-file cleanup and lowers the risk of residual state across jobs.

A typical lifecycle:

1. Provision the runner from an updated, verified standard image.
2. Bind the runner to the appropriate repository, project, runner group, or trust tier.
3. Accept a single job per policy and create a dedicated workspace.
4. Execute the job with least-privilege permissions, networking, and credentials.
5. Collect required logs/audit evidence in external systems.
6. Stop the job, child processes, and associated workloads.
7. Destroy the VM, microVM, or runner instance; remove temporary volumes and disks per policy.
8. Confirm the runner is no longer registered or accepting new jobs.

With ephemeral runners, do not simply delete the workspace and keep the same OS for reuse. The goal is destroying the execution environment and any state the job could have modified. If the runner platform provisions fresh machines from images after each job, verify the destruction of instances, disks, volumes, and bootstrap credentials.

Ephemeral does not solve every risk on its own. Secrets can still be exfiltrated while a job runs; caches or artifacts can still pass to other jobs; exchanged cloud tokens can outlive the job; external logs can hold sensitive data. Those flows require dedicated policies.

## 3. When Long-Lived Runners Are Necessary, Enforce Verified Resets

Some organizations use long-lived self-hosted runners due to hardware, internal network, or cost requirements. In those cases, cleanup must become a mandatory stage of the job lifecycle, and runners must be quarantined from the queue if cleanup fails.

Minimum conditions:

- Every job gets a dedicated workspace; never use shared build directories with cross-write access.
- Job-created process trees and services must be stopped or verified terminated.
- Job containers, pods, volumes, and network namespaces must be deleted per policy.
- Temporary credentials, Git credential helpers, cloud CLI caches, and agent sockets must be cleared or revoked.
- Shared caches must be partitioned by repository and trust level; prevent untrusted jobs from writing release caches.
- Runners must pass integrity checks before accepting the next job.
- Cleanup failures must move the runner offline/into quarantine for investigation or recreation.

For runners with internal network access, never immediately reuse them after an untrusted job unless a reset state can be proven. Replace the runner with a clean image rather than attempting to scrub every OS change.

## 4. Inventorying What Must Be Cleaned After Every Run

Effective cleanup starts with an inventory of data and resources created or used by jobs. Do not indiscriminately wipe arbitrary directories on the runner; distinguish temporary data, reproducible caches, artifacts to retain, logs to preserve, and data belonging to other systems.

| Category | Examples | Post-job handling |
|---|---|---|
| Workspace | Source checkout, build files, test outputs | Delete dedicated workspace after saving approved artifacts |
| Temp files | Credential files, extracted archives, socket files | Delete by verified path; ensure restricted access |
| Processes | Compilers, test servers, background processes, child shells | Terminate process tree; verify no job processes remain |
| Containers/workloads | Containers, pods, volumes, network namespaces | Delete job-created resources; check volumes and image layers |
| Local credentials | Git credentials, cloud CLI caches, SSH agents, token files | Remove local copies and revoke/expire at source when needed |
| Caches | Package caches, build caches, tool caches | Retain only if policy allows; partition and verify origin |
| Artifacts | Packages, images, build outputs, SBOMs, provenance | Upload to controlled store and apply retention; do not leave in workspace |
| Logs/diagnostics | Console logs, crash dumps, traces | Ship to central store per retention; scrub secrets and sensitive data |
| Runner state | Temp users, services, PATH, configs, registry, mounts | Reset or rebuild image; verify baseline configuration |
| Network state | Proxy settings, tunnels, firewall rules, routes | Close connections/tunnels and restore baseline policy |

Every category requires an owner and verification method. For instance, deleting a token file in the workspace does not equal revoking the token; deleting a container does not necessarily delete volumes; removing an image tag may not clear layers in every cache; deleting logs off the runner does not purge copies shipped centrally.

## 5. Terminating Child Processes and Workloads

A job can spawn child processes, background processes, test servers, daemons, containers, or pods. If the runner kills only the main shell, child processes can keep running and hold open files, sockets, or credentials.

Controls:

- Run each job in its own process group, cgroup, container, pod, or VM whenever possible.
- Upon job completion, terminate the entire process tree belonging to the job via the runner's mechanism.
- Set timeouts and handle cancellations so cleanup runs even when jobs are canceled or time out.
- Delete containers, pods, volumes, and network namespaces created for the job.
- Check for surviving processes by job ID or cgroup instead of matching process names alone.
- Deny jobs permissions to create persistent services or register scheduled tasks on the runner.

Avoid broad kill commands by generic process name, which risk stopping runner services or unrelated jobs. Use per-job resource boundaries to target exact processes for termination.

## 6. Safely Cleaning Workspaces and Temporary Files

Workspaces commonly hold source, dependencies, intermediate artifacts, and sometimes credential files. Isolate workspaces in run-specific directories and clean only directories created by the runner.

PowerShell example illustrating workspace path validation before deletion:

~~~powershell
$workspaceRoot = [System.IO.Path]::GetFullPath($env:RUNNER_TEMP)
$jobWorkspace = [System.IO.Path]::GetFullPath($env:JOB_WORKSPACE)

if (-not $jobWorkspace.StartsWith(
    $workspaceRoot + [System.IO.Path]::DirectorySeparatorChar,
    [System.StringComparison]::OrdinalIgnoreCase
)) {
    throw "Workspace path is outside the approved temporary root."
}

if (Test-Path -LiteralPath $jobWorkspace) {
    Remove-Item -LiteralPath $jobWorkspace -Recurse -Force
}
~~~

This is an illustrative principle requiring adaptation to how the runner creates workspaces and handles cases where the workspace itself is the root. Never accept arbitrary paths from pull request inputs as deletion arguments. Before recursive deletion, verify the normalized path resides under an approved temp root and belongs to the current run.

Linux shell example:

~~~bash
set -eu

temp_root="$(realpath -m "$RUNNER_TEMP")"
job_workspace="$(realpath -m "$JOB_WORKSPACE")"

case "$job_workspace" in
  "$temp_root"/*)
    rm -rf -- "$job_workspace"
    ;;
  *)
    printf '%s\n' "Workspace is outside the approved temporary root" >&2
    exit 1
    ;;
esac
~~~

This example assumes `JOB_WORKSPACE` is a runner-created subdirectory and not a symlink alterable by untrusted code during cleanup. In sensitive environments, use the runner's native cleanup API or delete the workspace from an external administrative process after stopping all job processes. Do not trust job-modifiable environment variables unless the runner re-validates the value's origin.

Deleting a file does not guarantee data disappears from physical SSD blocks, snapshots, or cloud volumes. Where secure erasure is required, use ephemeral encrypted volumes and destroy keys or instances via platform mechanisms while adhering to infrastructure retention and data disposal policies.

## 7. Revoking Identities and Credentials After Jobs

Pipeline identities take multiple forms with varying lifecycles. Distinguish ephemeral tokens, federated credentials, static keys, and authenticated sessions.

| Identity/credential type | Post-job handling | Notes |
|---|---|---|
| OIDC ID token | Do not store; let short TTL expire; block trust bindings if preventing new issuance | Self-contained JWTs generally cannot be revoked individually on the spot unless services support denylists/introspection |
| Exchanged cloud credentials | Revoke session/credentials if supported by provider; restrict or block principal during incidents | Revoking trust policies only stops new exchanges; issued credentials may remain active |
| Git access token/PAT | Revoke if minted specifically for the run; delete local copies | Avoid shared long-lived PATs across runners |
| Service account key | Prefer short-lived credentials; disable temporary keys or rotate upon risk | Do not delete local copies before revoking at the issuing system |
| SSH key/agent | Stop agent, remove temp sockets/files, and revoke temp keys if applicable | Never share agent sockets across jobs |
| Certificate | Remove temp private keys; revoke certificate if exposed; check trust store/CRL/OCSP | Consumers may cache status or hold open sessions |
| Session/API connection | Close job-owned sessions and connection pools when possible | Rotating credentials does not necessarily terminate active authenticated sessions |

### 7.1. OIDC and Short-Lived Credentials

Per-job OIDC tokens avoid long-lived static keys. Still, a bearer token remains usable by any process that reads it while valid. Never write tokens to logs, artifacts, or caches. Post-job, remove local copies and ensure exchanged credentials carry appropriate TTLs.

If token abuse is detected, narrow or disable the trust policy to stop new tokens, and revoke exchanged sessions/credentials at target services where supported. Waiting for an OIDC token to expire may be insufficient if issued cloud credentials carry longer TTLs.

### 7.2. Service Accounts and Static Keys

Avoid supplying a long-lived service account key to a runner and merely deleting the file after each job. If the key was read or copied, deleting the file does not stop copied keys from working. Prefer workload identity; if static keys are mandatory, restrict secret scopes, pull per job from a secret manager, assign owners and rotation schedules, and revoke at the issuing system when the job or workload is no longer authorized.

Do not abruptly revoke a shared credential if valid consumers depend on it without a transition plan. When a shared credential leaks, prioritize containment and coordinated rotation, mapping all consumers to avoid unexpected outages.

## 8. Cleanup Must Run Even When Jobs Fail or Are Canceled

Cleanup placed at the end of a regular script may never run if the process is killed, the runner disconnects, or the job is canceled abruptly. Leverage lifecycle hooks from the CI provider and runner:

- Cleanup/finally steps always execute when a job fails or prior steps error, within platform limits.
- Runner services use watchdogs to kill processes and mark runners unclean when jobs abort.
- Infrastructure controllers destroy VMs/instances after timeouts even if the agent stops responding.
- Failed cleanups transition the runner offline/into quarantine instead of back to the queue.
- External credentials use short TTLs and out-of-band API revocation independent of the cleanup process.
- Cleanup statuses and failure reasons are logged to external audit systems.

Example workflow with an always-running cleanup step:

~~~yaml
steps:
  - name: Run build
    run: ./ci/build.sh

  - name: Cleanup job workspace
    if: always()
    run: ./ci/cleanup-job.sh
~~~

This example only requests that the cleanup step run per platform semantics; it cannot guarantee cleanup succeeds if the runner died or was compromised. Inspect exit codes, logs, and runner status. For ephemeral runners, destroying the instance at the orchestration layer is a more reliable backstop than a cleanup script inside the workspace just used by the job.

## 9. Separating Data to Delete from Evidence to Retain

Not all post-job data should be deleted. Certain evidence must be preserved for auditing, build reproduction, or incident investigation. Classify upfront:

| Data | Recommended policy |
|---|---|
| Secrets, tokens, private keys, and credential files | Do not store after use; delete temp copies and revoke/expire per policy |
| Source checkouts and intermediate build files | Remove from runner after artifacts transfer to appropriate store |
| Dependency caches | Retain conditionally by trust tier, source, and retention; purge if poisoning suspected |
| Release artifacts | Store in artifact/package registries per retention and immutability policies |
| SBOMs, provenance, attestations | Store alongside artifacts or in evidence systems to verify origin |
| Build/test logs | Store centrally, scrubbing secrets and personal data; retain per policy |
| Identity/deploy audit logs | Store separately with edit/delete rights segregated from runners |
| Crash dumps/diagnostic bundles | Retain only when needed for investigation; inspect and redact sensitive data first |
| Runner images and configurations | Manage versions, integrity, and change history; never store job state in standard images |

Centralized logs must scrub secrets prior to storage. If jobs can write arbitrary log lines, do not treat log text alone as verified evidence; combine metadata recorded by the CI provider, identity provider, and target services. Audit trails should record run ID, attempt, job ID, runner identity, workflow revision, source SHA, principal, resources, artifact digest, and cleanup outcome.

## 10. Caches, Volumes, and Images Need Separate Lifecycles

Cleaning the workspace does not automatically clear all job-created artifacts:

- **Package caches:** can hold archives, metadata, and binaries; partition by trust tier and purge when provenance cannot be verified.
- **Build caches:** can hold object files, generated code, or scripts; never share caches written by untrusted jobs with release jobs.
- **Container layers:** deleting a container does not necessarily remove image layers, volumes, or build caches.
- **Persistent volumes:** must be detached and deleted per policy; check for snapshots or clones.
- **Docker/build daemons:** reset the daemon or destroy the VM if jobs can alter daemon configs.
- **Tool caches:** audit binaries and versions; prevent jobs from writing to shared tool paths.

Each resource requires tags or metadata tying it to the run ID so controllers can locate and reclaim the exact resource. Do not trust tags chosen by untrusted code as sole proof; combine owner identity, namespace, and controller-assigned metadata.

## 11. Verifying a Clean Runner Before the Next Run

A runner should return to the queue only after mandatory cleanup conditions pass. For long-lived runners, run health checks independent of the job that just finished.

Recommended checks:

1. No job-created processes, containers, pods, or services remain.
2. Run workspaces and temp files have been handled.
3. No job credential files, Git helpers, SSH agents, or cloud CLI caches remain.
4. No temporary mounts, tunnels, proxies, or firewall rules remain.
5. No unexpected changes occurred to runner binaries, services, PATH, users, scheduled tasks, or OS configs.
6. Caches and volumes are partitioned or purged per trust tier.
7. Tokens/sessions have expired or been revoked per policy.
8. Cleanup logs and runner status are recorded in the orchestration system.

If any check fails, quarantine the runner. Never let a subsequent job run "just to see if it works," as that job could inherit leftover state or credentials. Rebuild from standard images whenever changes cannot be fully determined.

## 12. Detecting Incomplete Cleanup

Watch for these indicators:

- A runner picks up a new job while retaining workspaces, processes, or containers from a prior run.
- Old credentials continue being used after a job completes.
- Secret files, tokens, SSH sockets, or cloud CLI caches linger in temporary directories.
- Caches written by pull request jobs are restored in release jobs.
- Runners exhibit configuration or binary modifications outside standard images.
- Volumes, snapshots, or container layers outlive retention limits.
- A job is canceled yet cleanup status is missing or the runner stays online.
- Audit logs cannot link cleanup to a run ID and runner identity.

Alert when cleanup steps fail, runners fail to confirm resets on time, old credentials show post-job activity, or temporary resources exceed TTLs. Never log raw secret values in alerts; reference only credential IDs, principals, resource IDs, and run references.

## 13. Responding to Leftover Data or Identities

When residual state or unrevoked credentials are discovered on a runner:

1. Take the runner offline/quarantine it and block new job intake.
2. Identify related run IDs, job IDs, runner identities, workspaces, processes, volumes, and credentials.
3. Stop active processes/containers/sessions; preserve metadata needed for investigation.
4. Revoke or rotate potentially read credentials, including credentials from token exchanges.
5. Inspect audit logs across CI, identity providers, cloud, registries, and deployment targets.
6. Identify caches/artifacts potentially written or read by other jobs; quarantine and verify digests/provenance.
7. Rebuild the runner from a standard image if integrity cannot be proven.
8. Re-run cleanup verification and return the runner to the pool only when policy-compliant.
9. Document root cause, containment time, revoked credentials, and preventative measures.

If a secret may have been read, assume it may have been copied even after the file is deleted. If the runner had production access, review all actions across the principal's full scope from job start until credential/session invalidation.

## 14. Data Cleanup and Identity Revocation Checklist

- [ ] Every job has isolated workspace and process boundaries.
- [ ] Ephemeral runners are preferred; long-lived runners have independent resets and integrity checks.
- [ ] Job process trees, containers, pods, volumes, and tunnels are stopped/deleted.
- [ ] Workspaces and temp files are deleted via verified paths, never accepting arbitrary deletion paths.
- [ ] Secrets and credential files do not remain in workspaces, environment dumps, or caches.
- [ ] OIDC tokens are not stored; exchanged credentials and sessions are expired/revoked where possible.
- [ ] Temporary PATs, service account keys, and certificates are revoked/rotated when unneeded or at risk.
- [ ] Caches, image layers, and volumes carry owner/run metadata, trust tiers, and dedicated retention.
- [ ] Artifacts, SBOMs, provenance, and audit evidence to retain are transferred to central stores.
- [ ] Cleanup executes on success, failure, cancellation, and timeout within platform limits.
- [ ] Cleanup failures put runners offline/into quarantine rather than accepting the next job.
- [ ] Clean-runner verification logs exist and link to run ID, job ID, and principal.
- [ ] Revocation and runner rebuild procedures are drilled.

## Conclusion

Post-run data cleanup and identity revocation are part of the runner's trust boundary. Ephemeral runners minimize residual state; long-lived runners require independent resets and checks before accepting new jobs. Workspaces, processes, containers, caches, volumes, credential files, and sessions each require dedicated handling. OIDC tokens and federated credentials must be evaluated against real TTLs and revocation mechanisms; deleting local files does not revoke stolen copies. When cleanup failures isolate runners, audit evidence is preserved centrally, and artifacts follow retention policies, teams contain cross-run contamination while maintaining build and deployment traceability.
