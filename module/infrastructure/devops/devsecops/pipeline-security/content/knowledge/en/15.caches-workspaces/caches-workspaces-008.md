# Cleaning Workspaces and Avoiding Execution of Leftover Files from Previous Jobs

In the `DEVSECOPS_PIPELINE_SECURITY` module, a workspace is where a runner checks out source, unpacks dependencies, runs scripts, produces outputs, and stores temporary files. On runners reused across multiple jobs, files from an earlier run can persist after a workflow finishes. If the next job inadvertently uses those files, the pipeline can run old code, read residual credentials, use poisoned caches, or release artifacts not built from the current revision.

Workspace cleanup is therefore a software supply chain security control. Ensure each job starts from a known state, reads only authorized data, executes no files outside the current revision, and finishes by deleting temporary state within a safe scope. Do not rely on a single end-of-job delete command as the sole control: a job can be cancelled abruptly, background processes can keep running, cleanup scripts can be altered, or the runner can lose power. Ephemeral runners and per-job isolated workspaces substantially reduce residual risk.

## 1. Why leftover files are a security risk

A workspace holds more than source code. During builds, tools can create executables, auto-generated scripts, configuration files, caches, credential helpers, metadata, and outputs. A subsequent job can inadvertently trust or execute them if paths and state are uncontrolled.

Common scenarios:

- An old `build.sh` script remains in the workspace and gets invoked via a relative path instead of the current commit's script.
- An executable added to `PATH` by a prior job causes a `tool` command to invoke an old binary by mistake.
- A leftover `.git` directory, Git hook, submodule, or config file alters how checkout or fetching behaves.
- `.npmrc`, `pip.conf`, `.pypirc`, `.docker/config.json`, kubeconfig, or cloud credential files persist and get used by a new job.
- Output files from an earlier pull request are mistakenly consumed as inputs to a release job.
- Caches or `node_modules` built from untrusted dependencies are reused in a release build.
- A background process from a prior job keeps writing files or listening on network ports after the agent reports job completion.
- A mid-run cancelled job leaves behind temporary files, lock files, sockets, containers, volumes, or extracted data.
- Workspaces are shared across different repositories/branches, allowing one project's data or code to affect another.

Leftover files can cause harm even without containing secrets. For instance, an old executable can alter build outputs; a registry config file can redirect dependencies; an old test script can skew security gate outcomes. If files contain credentials or tokens, impact can extend to registries, clouds, or deployment environments.

## 2. Distinguishing workspaces, temporary directories, caches, and artifacts

These data types have distinct lifecycles and trust levels. Never lump them all into one directory under shared retention rules.

| Data type | Purpose | Security rules |
|---|---|---|
| Job workspace | Check out source and run build/test | Create per job; never reuse across differing trust levels; clean after completion |
| Temporary directory | Intermediate files, sockets, temp logs, test data | Use isolated area; hold no long-lived credentials; restrict permissions and lifespan |
| Dependency cache | Speed up package downloads or builds | Explicit keys and namespaces; no secrets; control write and read origins |
| Build output cache | Reuse compilation or tool results | Bind to source/toolchain; verify integrity; never use directly as release artifacts without verification |
| Artifact | Outputs saved for testing, publishing, or deploying | Identify by digest; bind provenance; store separately and verify before consumption |
| Runner image | Base execution environment state | Immutable by version/digest; update and scan independently of workspaces |

A workspace is mutable state during a job run. A cache is reusable data that may come from another run. An artifact is an output requiring traceability and verification. A runner image is the underlying environment. Keep clear boundaries for each so workspace cleanup does not inadvertently delete artifacts that must be kept, and keeping caches does not turn caches into unverified execution sources.

## 3. Creating a clean workspace per job

Prefer creating a fresh workspace for every job or run. A workspace should have a unique path, dedicated access permissions, and association with the run ID/job ID. Never use one fixed directory for multiple concurrent jobs unless the platform provides full locking and isolation.

A safe workspace should satisfy:

- Created beneath a runner-managed root directory, never taking arbitrary paths from pull request inputs.
- Contains only source and defined inputs for the current job.
- Has ownership/ACLs matching the job execution user.
- Contains no files from other jobs or repositories.
- Holds no long-lived credentials in the root or parent directory.
- Prevents other job processes from writing into the workspace.
- Cleaned up after the job, including on failure or cancellation.
- Has metadata linking the workspace to runner, run ID, and revision.

With ephemeral runners, provision a fresh VM/container/instance per job and destroy the entire disk afterward. This is a strong way to prevent residual state. With persistent runners, create a per-job subdirectory and perform cleanup from a trusted runner orchestrator component.

Never let jobs pick workspace paths from arbitrary strings in branch names, comments, or dispatch inputs. If a path contains `..`, special characters, UNC paths, or symlinks, a cleanup script could delete the wrong region. Use CI-system-issued IDs, normalize paths, and verify they sit beneath the exact workspace root before creating or deleting.

## 4. Cleaning before checkout and before execution

End-of-job cleanup can fail or never run when an agent is killed. Therefore, the next job needs a step to inspect and normalize the workspace before executing code.

Measures:

1. Create a fresh workspace or confirm the prior job directory was deleted.
2. Delete untracked, ignored, and stale output files inside the dedicated workspace scope.
3. Check out the exact repository and defined commit SHA.
4. Verify Git state and current revision before running scripts.
5. Never execute files merely because they already sit in the workspace.
6. Use absolute paths to defined scripts/tools.
7. Verify digests or signatures of binaries/tools downloaded outside the repository.
8. Create a fresh, empty output directory separate from source/workspace.

Some CI checkout actions offer options to clean the repository before fetching, such as resetting tracked files and removing untracked files in the checkout directory. Exact behavior depends on the platform and action version. Read platform documentation and verify actual cleanup scope. Cleaning a repository does not necessarily clear runner temp, shared caches, credential helpers, background processes, containers, or files outside the checkout directory.

With Git, post-checkout state can be inspected:

```bash
set -euo pipefail

git rev-parse --show-toplevel
git status --short --ignored
git rev-parse HEAD
git diff --exit-code
git diff --cached --exit-code
```

These commands only assist checking repository state; they do not prove the entire runner is clean. `git status --ignored` lists ignored files without deleting them. If untracked/ignored cleanup is needed, perform it strictly inside a job-dedicated workspace while understanding the cleanup command's scope. Never run repository-wide delete commands on shared directories or directories holding data that must be retained.

## 5. Avoiding execution of leftover files from prior runs

The highest risk of residual files is executing them as if they belonged to current code. Control how shells and tools locate programs, scripts, or configurations.

### Controlling PATH and command paths

- Never prepend `.` or an unverified workspace to `PATH`.
- Never invoke short names like `build`, `deploy`, or `scanner` if a same-named file in the workspace could shadow them.
- Use absolute paths to binaries installed in the runner image or verified tool caches.
- Check execution targets with `command -v`, `Get-Command`, or equivalents when needed.
- Add directories to `PATH` only from trusted sources and strictly within the current job's scope.
- Never inherit a `PATH` modified by a prior job on reused runners.

Example checking commands on Linux:

```bash
set -euo pipefail

command -v git
command -v node
command -v npm
printf '%s\n' "$PATH"

# Invoke script via explicit path inside current checkout.
./ci/build.sh
```

Never dump the entire environment into logs if it may hold tokens or secrets. The example illustrates checking tools and `PATH`; when logging, filter directories and strip sensitive details.

### Never trust residual configuration files

Files such as `.env`, `.npmrc`, `.pypirc`, `.netrc`, `.git-credentials`, `NuGet.Config`, `settings.xml`, `.docker/config.json`, kubeconfig, and cloud CLI profiles can alter how tools authenticate or select sources. New jobs must receive configurations explicitly declared for that job, never automatically consuming files from old workspaces or home directories.

Do not copy the runner's entire home directory into the workspace. Use a per-job home/profile if the platform supports it; otherwise, manage permissions and clean temporary config files. Never print these files' contents for debugging.

### Controlling Git hooks, submodules, and bootstrap scripts

Never execute Git hooks or scripts from leftover directories without verifying origin. Inspect submodule URLs and commits, bootstrap scripts, task runner files, and indirectly invoked tools. For untrusted repositories, avoid global Git configs on the runner that could automatically invoke unintended credential helpers or hooks.

## 6. Safe workspace cleanup on Linux and macOS

Cleanup must stay confined within a dedicated root directory. Before deleting, verify path variables are non-empty, canonicalize paths, and confirm the target is a subdirectory inside runner temp. Never run `rm -rf "$VARIABLE"` without checking variables; if empty or malformed, the command can wipe unintended data.

Illustrative example:

```bash
set -euo pipefail

: "${RUNNER_TEMP:?RUNNER_TEMP must be set}"
BASE_DIR="$(realpath -e -- "$RUNNER_TEMP")"
JOB_DIR="$(mktemp -d "$BASE_DIR/job-workspace.XXXXXX")"

cleanup_job_dir() {
  local target
  target="$(realpath -e -- "$JOB_DIR")"
  case "$target/" in
    "$BASE_DIR/"*) rm -rf -- "$target" ;;
    *) printf '%s\n' "Refusing to remove path outside runner temp" >&2; return 1 ;;
  esac
}

trap cleanup_job_dir EXIT

mkdir -p "$JOB_DIR/source" "$JOB_DIR/output"
```

The example requires `RUNNER_TEMP` to exist and be runner-managed; parent directories must not be writable by other jobs. `realpath` and prefix checks catch unexpected paths, yet do not solve every race condition if untrusted processes can concurrently alter parent directories or symlinks. For hostile code, use ephemeral runners/VMs and let an orchestrator external to the job destroy the workspace after the process tree terminates. Never treat an `EXIT` trap as a guarantee that cleanup always runs upon power loss or forced process kills.

Never run `rm -rf` on paths supplied by pull requests, branches, or users. Never delete a parent directory housing multiple active workspaces. Each job must have its own directory, and cleanup may affect only that exact directory.

## 7. Safe workspace cleanup on Windows

On Windows, workspaces can contain files locked by processes, junctions, symbolic links, reparse points, or paths with special characters. Cleanup must use absolute paths and `-LiteralPath` to avoid unintended wildcard expansion.

Illustrative PowerShell example:

```powershell
$base = [System.IO.Path]::GetFullPath($env:RUNNER_TEMP)
$target = [System.IO.Path]::GetFullPath($env:JOB_WORKSPACE)
$prefix = $base.TrimEnd('\') + '\'

if ([string]::IsNullOrWhiteSpace($env:RUNNER_TEMP) -or
    [string]::IsNullOrWhiteSpace($env:JOB_WORKSPACE)) {
    throw 'Runner temp and job workspace must be set.'
}

if (-not $target.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw 'Refusing to remove a path outside runner temp.'
}

if (Test-Path -LiteralPath $target) {
    Remove-Item -LiteralPath $target -Recurse -Force
}
```

This is a basic example; verify `RUNNER_TEMP` and `JOB_WORKSPACE` were created by the runner, parent directories cannot be altered by other jobs, and the target is not the workspace root. On Windows, check junctions/reparse points and ACLs per actual configuration; simple path string comparisons are insufficient to handle every link or race scenario. For runners executing untrusted code, prefer destroying the VM/instance or using agent-managed cleanup mechanisms.

Never run `Remove-Item $path\*` with unchecked paths. `-LiteralPath` prevents wildcard expansion yet does not replace permission, scope, and reparse point checks. If files are locked, identify running processes and terminate the exact process tree before deleting; never escalate to force-deleting a broader directory.

## 8. Stopping lingering processes and resources after jobs

Deleting files is insufficient if processes keep running. Background processes can continue modifying workspaces, retaining credentials in memory, listening on network ports, or creating files after cleanup ran.

Runners should manage process lifecycles per job:

- Bind the process tree to the job/container/VM so everything terminates when the job ends.
- Use cgroups, process groups, Windows Job Objects, or equivalent mechanisms.
- Terminate child processes on timeout/cancellation; never kill only the parent shell.
- Revoke temporary credentials and close sessions/network tunnels post-job.
- Remove containers, volumes, network namespaces, and sockets created during the job.
- Check for lingering ports/processes before reusing persistent runners.
- Prevent test services or temporary databases from surviving into the next job.

Never use `pkill` or generic process-name termination on shared runners if it could affect other jobs. Bind resources to job IDs or cgroups/job objects so cleanup targets the exact scope. If a process's owning job cannot be identified, remove the runner from the pool until resolved.

## 9. Ephemeral runners vs. persistent runners

An ephemeral runner is provisioned for a single job or small group of identically trusted jobs and then destroyed. A persistent runner is reused across multiple runs and demands stricter residual state management.

| Criterion | Ephemeral runner | Persistent runner |
|---|---|---|
| Starting state | Fresh image provisioned per job | Can carry state from prior jobs |
| Cleanup | Destroy instance/disk post-job | Must stop processes, delete workspaces/caches, and check drift |
| Residual risk | Lower if disks/volumes are also destroyed | Higher if cleanup is incomplete |
| Cost | Potentially higher due to provisioning | Lower for frequent jobs and stable infrastructure |
| Best suited for | PRs/forks, high-privilege jobs, cross-tenant workloads | Jobs of identical trust level, heavy/stable toolchains, tightly managed |
| Key controls | Image identity, instance identity, clean destruction | Per-job workspaces, process cleanup, rotation, and periodic audits |

Prefer ephemeral runners for fork code, untrusted dependencies, jobs running external scripts, and jobs holding release/deploy permissions. When using persistent runners, never use the same host for both untrusted PRs and release jobs with secrets. Separate runner pools, OS accounts, caches, networks, and credentials by trust level.

Destroying a VM while preserving reusable disk snapshots or volumes can still leave data behind. Define lifecycles for disks, cache volumes, snapshots, and logs. For sensitive data, use wipe/crypto-erase mechanisms per storage policy and ensure snapshots cannot inadvertently attach to another job.

## 10. Caches are not clean workspaces

Caches are designed to reuse data and therefore can carry contents from a prior run. Never restore a cache and execute files inside it without verifying origin and scope.

Principles:

- Separate caches by repository, operating system, architecture, toolchain, lockfile, and trust level.
- Never allow fork jobs to write caches read by trusted release jobs.
- Never let caches hold tokens, auth files, SSH keys, kubeconfigs, cloud credentials, or signing material.
- Verify package checksums/integrity after cache restore where supported by the package manager.
- Never cache executables produced by untrusted code and execute them inside privileged jobs.
- Use explicit versions/prefixes in cache keys; never use broad fallback keys that pull caches from other trust domains.
- Invalidate caches when registry policies or toolchains change, or when cache poisoning is suspected.
- Enforce TTLs, size limits, and cache read/write auditing.

A cache hit only shows the system found data by key; it does not prove the data came from trusted source. If a cache holds build outputs, bind them to commit, toolchain, and digest; if unverifiable, rebuild from controlled sources.

## 11. Controlling outputs and artifacts leaving the workspace

Outputs should be created in an isolated, empty, well-defined directory. Before uploading, inspect the file list, file types, sizes, symlinks, and origins. Never upload the entire workspace if it could contain `.git`, config files, temporary secrets, caches, or unrelated data.

Measures:

1. Create a dedicated `OUTPUT_DIR` for the job.
2. Copy only files required for release into output after the build finishes.
3. Reject symlinks pointing outside the output root unless allowed by policy.
4. Scan for secrets and sensitive metadata before upload.
5. Generate artifact digests and bind to source revision, workflow, and runner image.
6. Upload artifacts using a job identity permitted to write only to the required destination.
7. Verify digests at the destination store post-upload.
8. Never use outputs from untrusted jobs as scripts or executables for high-privilege jobs.

A clean output directory does not mean an artifact is trustworthy. Artifacts still require provenance, scans, signatures, or security gates as appropriate. Workspace cleanup only guarantees controlled execution state; it does not prove source code or dependencies are benign.

## 12. Controlling access permissions and residual credentials

Workspaces can contain temporary credentials saved for reuse by package managers, Git, or cloud CLIs. Some tools write credentials to home directories, config files, credential helpers, or caches outside checkout.

Locations requiring attention:

- `.git/config`, credential helper stores, and askpass files.
- `.npmrc`, `.pypirc`, `pip.conf`, `.netrc`, `settings.xml`, `NuGet.Config`.
- `.docker/config.json`, kubeconfigs, and cloud CLI profiles.
- SSH agent sockets, temporary private keys, and `known_hosts`.
- Token files in runner temp, environment files, or tool caches.
- Terraform state/plans, crash dumps, test reports, and debug logs.
- Process environments and child process command lines.

Never store long-lived credentials on runners. Use short-lived, narrow-scope tokens issued strictly to the right job. After use, revoke or let credentials expire per policy; delete temporary files and close agents/sessions. Log masking does not remove credential files from disk and does not stop other processes from reading them.

If runners share a user home, create a per-job home or use separate containers/VMs. Never rely solely on deleting a file inside the workspace if a credential helper saved a copy in the home directory or system keychain.

## 13. Cleanup on job success, failure, or cancellation

Cleanup must run under every job outcome, yet external recovery mechanisms are still required because in-job cleanup can fail to execute.

| Job state | Risk | Required action |
|---|---|---|
| Success | Output files and temporary credentials remain | Save allowed artifacts; delete workspace, secret files, processes, and temp volumes |
| Test/build failure | Logs, core dumps, temp files, and processes remain running | Save filtered logs; stop process tree; delete sensitive data |
| Job cancelled/timed out | Shell may be terminated before cleanup | Agent/control plane stops process tree and runs post-job cleanup |
| Runner disconnected | Unknown if processes and workspace remain active | Mark runner offline/quarantine; assign no new jobs until verified |
| Machine rebooted/crashed | Disk may retain data from prior run | On startup, sweep temp workspaces and verify state before accepting jobs |
| Compromise detected | Workspace/cache may hold payloads or exposed credentials | Isolate runner, revoke credentials, preserve required evidence, and rebuild clean machine |

Do not delete logs/evidence needed for incident investigation in ways that erase audit trails. Separate operational data to preserve from disposable workspaces. Ship logs to a centralized store with proper permissions and retention; keep only job-needed temporary copies in workspaces.

## 14. Pipeline example creating a fresh workspace and controlled cleanup

GitHub Actions example illustrating an isolated workspace in runner temp, source checkout, and separate output generation. Action SHAs are placeholders to be replaced with reviewed full commit SHAs.

```yaml
name: clean-workspace-build

on:
  push:
    branches: [main]

permissions: {}

jobs:
  build:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Checkout current revision
        uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
          clean: true

      - name: Create isolated output directory
        shell: bash
        run: |
          set -euo pipefail
          mkdir -p "$RUNNER_TEMP/job-output"
          test -z "$(find "$RUNNER_TEMP/job-output" -mindepth 1 -print -quit)"

      - name: Build from current checkout
        shell: bash
        run: |
          set -euo pipefail
          ./ci/build.sh --output "$RUNNER_TEMP/job-output"

      - name: Inspect output before upload
        shell: bash
        run: ./ci/verify-output-tree.sh "$RUNNER_TEMP/job-output"

      - name: Upload approved output
        uses: actions/upload-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: build-output
          path: ${{ runner.temp }}/job-output/
          if-no-files-found: error
          retention-days: 3
```

This example demonstrates separating output from checkout; it does not prove runner temp is automatically purged on every platform or every termination state. Verify runner post-job cleanup and implement sweeping/quarantine at the runner management layer. `clean: true` on checkout applies only to the checkout workspace per action behavior; it does not clean every temp directory, cache, process, or credential on the machine. Replace SHA placeholders with approved commits and ensure output scripts place no non-allowlisted files into artifacts.

For self-managed runners, create a job workspace from the runner control plane before launching the workflow, bind the workspace to the run ID, and clean it from the agent after the process tree stops. Never let cleanup scripts modifiable by pull requests decide which paths are deleted.

## 15. Inspecting workspaces before letting runners accept new jobs

Persistent runners need a state-verification step between jobs. This check must be executed by a protected agent/admin component, not arbitrary scripts inside the prior job's repository.

Checks should include:

- No processes, containers, volumes, network namespaces, or temporary ports remaining from the prior job.
- No stale workspaces or unexplained files in runner temp.
- No unmanaged credential files, token caches, or SSH agent sessions.
- `PATH`, environment, Git config, and package manager configs match baseline.
- Runner agent, toolchain, and image versions were not modified out of process.
- Caches have proper namespaces and permissions; no caches from other trust levels are restored.
- No unexpected executables in auto-searched directories.
- Runner is not marked offline, compromised, or carrying unresolved cleanup failures.

If any check fails, take the runner out of service for new jobs. Temporary workspaces can be purged and re-checked; if the origin of files/processes cannot be determined, rebuilding the runner from a clean image is safer.

## 16. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sharing a fixed workspace across jobs | Old files or concurrent jobs can interfere | Separate workspace per job/run ID |
| Cleaning up only at job end | Cancellations/crashes skip cleanup | Clean before and after jobs, plus runner sweeps |
| Believing `git clean` cleans the whole runner | Temp, home, caches, processes, and credentials remain | Scope every data layer and clean separately |
| Prepending workspace to `PATH` | Stale files can shadow system commands | Use verified binary paths and clean `PATH` |
| Using config files from old home | Registries or credentials get unexpectedly overridden | Per-job home/configs; verify effective configs |
| Running scripts by relative name | May invoke leftover scripts by mistake | Invoke exact paths inside current checkout |
| Sharing caches between PR and release | Untrusted jobs can poison build data | Partition caches by trust level and verify integrity |
| Deleting workspace while leaving processes running | Background processes keep writing files or holding credentials | Stop process tree and resources by job ID |
| Taking cleanup paths from inputs | Path traversal or deleting wrong data | Build paths from runner ID, normalize, and verify root |
| Destroying VM while keeping disks/snapshots | Residual data and credentials can be re-attached | Manage volume, snapshot, and cache lifecycles |
| Uploading entire workspace | Secrets, `.git`, caches, or temp files get released | Dedicated output allowlist and pre-upload scanning |

## 17. Checklist for cleaning workspaces and preventing residual files

- [ ] Workspaces are created per job/run ID under a runner-owned root.
- [ ] Jobs never share writable workspaces across different repositories or trust levels.
- [ ] Checkout verifies exact repository and commit SHA; Git state is inspected before running.
- [ ] Pre-job cleanup understands exact scope; never deletes shared directories or retained data.
- [ ] `PATH` and tool configs are normalized; unverified workspace directories are not prioritized.
- [ ] Scripts are invoked from current checkout or verified binaries via explicit paths.
- [ ] Home/configs/credential helpers carry no credentials or registry configs from prior jobs.
- [ ] Caches are partitioned by repository, toolchain, lockfile, and trust level; contain no secrets.
- [ ] Process trees, containers, volumes, sockets, and tunnels are terminated after jobs.
- [ ] Cleanup uses normalized paths, root checks, and avoids arbitrary inputs.
- [ ] Ephemeral runners destroy both instances and disks/snapshots per policy.
- [ ] Persistent runners are swept and baseline-verified before accepting next jobs.
- [ ] Outputs are generated in dedicated directories, checked for files/symlinks, and upload only allowlisted contents.
- [ ] Artifacts carry digests/provenance; caches are never treated as trusted artifacts.
- [ ] Cancellations, timeouts, crashes, and offline runners have dedicated cleanup/quarantine procedures.
- [ ] Audits link runner ID, run ID, workspace lifecycle, commit SHA, and artifact digest.

A clean workspace is not merely a checkout directory free of old files. It is a controlled execution state with dedicated access permissions, inheriting no unexpected credentials or processes, and cleaned according to its lifecycle. When workspaces, caches, artifacts, and runner images are managed separately, pipelines reduce the risk of executing leftover code, poisoning build outputs, or leaking secrets across runs.
