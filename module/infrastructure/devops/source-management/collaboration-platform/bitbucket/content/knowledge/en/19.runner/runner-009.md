# Diagnosing Offline, Resource-Exhausted, or Label-Mismatched Runners in Bitbucket Cloud

A step in **Bitbucket Pipelines** may queue for a long time even when source code and YAML contain zero errors. Another run might fail immediately with `Currently no online runner available that matches the required labels`. In other cases, a step starts but gets killed due to running out of RAM or disk space. All three scenarios involve a **self-hosted runner**, yet each has different root causes and fixes.

This lesson belongs to the **Runner** chapter of the **COLLABORATION_BITBUCKET** module. Within workflows spanning workspaces, Git repositories, branches, pull requests (PRs), code reviews, merge checks, Bitbucket Pipelines, webhooks, and release security, runners execute portions of testing or packaging on organizational infrastructure. Knowing how to diagnose runners helps teams separate **orchestration issues**, **host issues**, and **real code bugs** so nobody tweaks the wrong settings or skips quality gates.

> **Scope:** Applies to **Bitbucket Cloud self-hosted runners**. Linux Docker, Linux Docker ARM, Linux Shell, Windows PowerShell, and macOS Shell have distinct behaviors. Names, UUIDs, logs, and metrics in examples are illustrative. Only run inspection commands on hosts you are authorized to administer; never stop/delete containers or alter production system permissions without approval.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Unregistered, Online, Offline, Disabled** states, and recognize a runner that is **Online yet busy**.
2. Inspect runners at the **repository level** or **workspace level** and determine whether a runner lies within the pipeline's usage scope.
3. Read `runs-on`, cross-check default platform labels and custom labels under **match-all-conditions** semantics.
4. Explain the difference between a step **waiting for a busy matching runner** and a step **finding no online runner matching labels**.
5. Diagnose stopped hosts, crashed runner processes/containers, Docker daemon errors, DNS, proxies, firewalls, and TLS.
6. Recognize **CPU, RAM, disk space** exhaustion, service/container memory overflows, and resource contention on shell runners.
7. Locate the exact **`runner.log`**, **Build Setup logs**, and **step logs** to isolate faults.
8. Build a remediation checklist, post-change verification, and preventive monitoring.
9. Protect runner registration tokens, environment variables, log details, and deployment privileges.

## 2. Three Layers of a Self-Hosted Runner Execution

When a pipeline defines `runs-on`, Bitbucket must locate a runner within the eligible scope carrying **all required labels** and ready for work; only then does the runner execute the job on the host machine.

```mermaid
flowchart TD
    A["Pipeline commit/PR needs step execution"] --> B["Bitbucket Pipelines scheduler"]
    B --> C{"Right scope + all runs-on labels?"}
    C -->|"No matching runner"| D["No matching runner available"]
    C -->|"Yes"| E{"Runner online with free slot?"}
    E -->|"Offline/Disabled"| F["Cannot dispatch step"]
    E -->|"Online yet busy"| G["Waits in step queue"]
    E -->|"Ready"| H["Runner picks up step"]
    H --> I{"Host, Docker/OS, CPU/RAM/disk & network healthy?"}
    I -->|"No"| J["Build Setup or step error"]
    I -->|"Yes"| K["Run tests/build"]
    K --> L["Build logs, test results, artifacts"]
    L --> M["PR review and merge checks"]
```

| Layer | Diagnostic question | Evidence source |
| --- | --- | --- |
| **Orchestration / scheduling** | Which workspace/repo owns the runner? Does `runs-on` match every label? Are slots free? | YAML of exact commit, Runners page, workspace queue. |
| **Runner/host** | Is the runner process or container running and connected to Bitbucket? Are Docker/Java/OS ready? | Runner status, `runner.log`, Docker/host logs, network, proxy. |
| **Step execution** | Did tests, builds, or service containers fail due to logic, RAM, disk, or dependencies? | Build Setup, step logs, service logs, metrics, test reports. |

**Do not treat every failure as “runner offline.”** A runner can be Online and properly selected while a job dies after 2 minutes from `npm test`; conversely, wrong YAML labels prevent the job from ever reaching the runner.

## 3. Checking Runner Status in the Bitbucket UI

Per Atlassian, runner lists and states are viewed at:

- **Workspace runner:** select workspace → **Workspace settings → Pipelines → Workspace runners**.
- **Repository runner:** open repository → **Repository settings → Pipelines → Runners**.

Inspectors usually need **corresponding workspace/repository admin rights** to view and edit runners. If you only hold developer permissions, record the pipeline error, commit, and labels, then ask an administrator to check status—never ask for runner registration tokens to be shared.

| Status | Meaning | First thing to check |
| --- | --- | --- |
| **Unregistered** | Runner created on Bitbucket, but process has not registered/started successfully. | Check bootstrap command, host machine, registration token, and startup logs. |
| **Online** | Runner is connected and eligible for scheduler consideration. | Check labels, scope, and whether runner is busy/resource-starved. |
| **Offline** | Runner is currently unavailable; process may have stopped or disconnected. | Check host, process/container, network, and `runner.log`. |
| **Disabled** | Runner temporarily disabled; Bitbucket will not dispatch new steps. | Confirm whether an admin intentionally disabled it; re-enable only per procedure. |

**Online does not guarantee idle.** A runner still shows Online while executing another build; new steps wait until a compatible runner frees up. Conversely, a **Disabled** state cannot be fixed by increasing the step's `max-time`.

### Collect Minimum Facts

```text
Workspace / repository:
Pipeline URL and build number:
Commit SHA, branch / PR / tag:
Failure timestamp and timezone:
Runner name, runner UUID, runner scope:
Runner status in UI:
Runner platform (linux, linux.shell, linux.arm64, windows, macos):
Assigned labels:
Step runs-on:
Step status (queued / failed / running):
Relevant Runner/Build Setup logs (secrets redacted):
```

**Runner UUID** differs from repository/pipeline UUIDs. Never rely on matching runner display names alone to assume you are inspecting the right physical host.

## 4. Reading `runs-on` and Label-Matching Rules

In `bitbucket-pipelines.yml`, `runs-on` declares a **list of labels** that a runner must carry. The scheduler picks an Online runner within the eligible scope holding **every** requested label, rather than matching just one.

### Default Platform Labels

| Runner type | Labels required for selection | Characteristics |
| --- | --- | --- |
| Linux Docker x86_64 | `self.hosted`, `linux` | Step runs inside a Docker container on a Linux host. |
| Linux Docker ARM64 | `self.hosted`, `linux.arm64` | Requires ARM-compatible images and tools. |
| Linux Shell | `self.hosted`, `linux.shell` | Scripts run via host shell, not a Linux Docker step. |
| Windows PowerShell | `self.hosted`, `windows` | Scripts run on a Windows host using PowerShell. |
| macOS Shell | `self.hosted`, `macos` | Scripts run on a macOS machine. |

Atlassian may infer `linux` on self-hosted steps missing a platform label, yet **never rely on inference**: explicitly specify `self.hosted` and the OS/runner type label. Omitting `linux.shell` on a Linux Shell step makes the scheduler look for Linux Docker and report no matching runner. OS labels are not interchangeable simply because both use Linux.

### Linux Docker Example

```yaml
pipelines:
  custom:
    check-linux-docker:
      - step:
          name: Linux Docker diagnostic
          runs-on:
            - self.hosted
            - linux
            - ci.backend
          script:
            - uname -a
            - echo "Check that the runner matches all requested labels"
```

A runner is selected only if it sits in the valid scope and holds `self.hosted`, `linux`, and `ci.backend`. `ci.backend` is an **illustrative custom label** that must be added on the runner in admin settings; YAML does not attach labels to machines.

### Linux Shell Example

```yaml
pipelines:
  custom:
    check-linux-shell:
      - step:
          name: Linux Shell diagnostic
          runs-on:
            - self.hosted
            - linux.shell
            - ci.backend
          script:
            - uname -a
            - echo "Runs on a Linux shell host"
```

Specify `linux.shell` instead of `linux`. For Windows, use `windows` and PowerShell commands; for macOS, use `macos`. Never copy multi-line Bash scripts onto a Windows runner without reviewing syntax and host-installed tools.

### Custom Label Conventions

Per Atlassian's registration UI, custom labels use **lowercase letters, digits, and dots**, with a maximum of **10 custom labels** per runner. Pick names reflecting actual capabilities, such as `ci.backend`, `tool.android`, `zone.lab`. Avoid invalid styles like `CI-Backend` where the UI rejects uppercase or hyphens.

**Labels are scheduling criteria, not complete security barriers.** Do not slap `env.prod` onto a runner and assume all code dispatched there holds production privileges; also enforce deployment permissions, secret controls, and PR source policies.

## 5. Diagnosing `Currently no online runner available that matches the required labels`

This error stems from two main cause groups:

1. **No Online runner in usage scope:** not started, offline, disabled, unfinished registration, or runner belongs to another repository/workspace.
2. **Online runner exists yet lacks required labels:** `linux`/`linux.shell` mismatch, wrong custom label, typo, or registered in an incompatible scope.

### Quick Comparison Table

| Runner | Status | Labels | Step requires | Can it run the step? |
| --- | --- | --- | --- | --- |
| `runner-a` | Online, idle | `self.hosted`, `linux`, `ci.backend` | `self.hosted`, `linux`, `ci.backend` | **Yes**. |
| `runner-b` | Offline | `self.hosted`, `linux`, `ci.backend` | Same three labels | **No**, because Offline. |
| `runner-c` | Online | `self.hosted`, `linux.shell`, `ci.backend` | `self.hosted`, `linux`, `ci.backend` | **No**, wrong platform label. |
| `runner-d` | Online | `self.hosted`, `linux` | `self.hosted`, `linux`, `ci.backend` | **No**, missing custom label. |
| `runner-e` | Online, busy | `self.hosted`, `linux`, `ci.backend` | Same three labels | **Matches yet must wait** for a slot. |

### Safe Remediation Workflow

1. Open the pipeline of the **exact commit SHA** and find the failing step's exact `runs-on`.
2. Inspect **Workspace runners** or **Repository runners**, recording status, type, scope, and labels of each runner.
3. Compare **label by label**. If `linux` was written for a Linux Shell host, update YAML to `linux.shell` after verifying actual type.
4. If a custom label is missing, ask an admin to attach the right label or fix `runs-on` to match real capabilities; never spoof labels to trick the scheduler.
5. If the runner lives in another workspace or an unauthorized repo, redesign scope or register a new runner per authorized permissions.
6. If the runner is Offline, continue host checks in Section 7; never edit labels to dodge an Offline host.
7. Push YAML edits via branch/PR and verify with **a fresh run**. Never claim a fix based solely on eyeballing YAML.

**There is no automatic fallback to Bitbucket cloud-hosted** when a step has `runs-on` targeting self-hosted runners and none match. To switch execution environments, teams must design dedicated steps/pipelines with fitting permissions, tools, and data.

## 6. Distinguishing Busy Runners, Queued Steps, and Mismatched Runners

A step whose labels match while all compatible runners are **busy** can keep waiting. However, when **no Online runner matches**, Bitbucket can fail immediately rather than waiting forever. Do not diagnose solely from the word `Pending`; inspect runner statuses/labels and the queue.

Per Atlassian, workspaces maintain a **global step queue** for self-hosted runners with metrics for step counts, wait times, and concurrency. Documentation notes a **limit of up to 1,000 steps in the queue**; concurrent execution is further governed by workspace concurrency limits and physical runner count.

### How to Inspect the Queue

1. Open **Workspace settings → Pipelines → Workspace runners**.
2. If the UI shows **Queue analytics** and **Steps in queue**, inspect waiting step count, running builds, average/max wait times, and associated repositories.
3. Compare against **Online** runner count, matching labels, and running work.
4. If all matching runners are busy, classify as **queuing due to capacity shortage**.
5. If runners sit idle yet steps remain unallocated, recheck labels, scope, statuses, and orchestration errors.

### Concurrency Is Not a Cure-All Button

Raising concurrency limits may require a workspace on **Standard/Premium**, Atlassian organization linkage, and **Premium Runners** per current documentation. Even with higher limits, extra logical slots **do not create extra host CPU/RAM**. On a weak host, running too many concurrent steps triggers OOMs and disk failures.

**Never clear queues by arbitrarily canceling other teams' builds.** Discuss priorities, schedule critical builds, cap concurrent steps, or add properly resourced runners per policy.

## 7. Runner Offline: Check Host and Processes Before Editing YAML

An Offline runner can stem from powered-off hosts, stopped processes/containers, Docker daemon faults, lost Internet, misconfigured proxies, or incompatible runner versions. Investigate **least invasively first**.

### 7.1. Host Checks

- Is the host/VM powered on and reported healthy by monitoring?
- Did it recently reboot, upgrade the OS, or change firewalls, proxies, or certificates?
- Did disk, RAM, or CPU exhaustion kill the runner process?
- If managed by a service manager, is the service running or crash-looping?
- Were there network/DNS/TLS outages when the runner went Offline?

### 7.2. Linux Docker Runner: **Read-Only** Commands

Run on the **exact runner host** with appropriate admin privileges:

```bash
# Check if Docker is available and daemon responds.
docker version
docker info

# Inspect containers with matching names; DO NOT delete/restart here.
docker container ls --all --filter "name=runner"

# Replace <runner-container> with the verified real container.
docker container inspect <runner-container>
docker container logs --tail 100 <runner-container>

# Read host health and Docker disk usage.
uptime
free -h
df -h
docker system df
```

These commands can emit verbose logs—trim before sharing and **redact tokens/credential-bearing URLs**. `docker container inspect` can contain sensitive environment variables: **never paste full output into PRs/tickets**. Inspect state, restart timestamps, and errors selectively.

**Common findings:**

- `docker version` cannot reach daemon → fix Docker service/permissions first.
- Runner container shows `Exited` or `Restarting` → check logs, exit code, and root cause.
- Runner container is running yet Bitbucket reports Offline → check `runner.log`, outbound connectivity, DNS/TLS/proxy, and registration details.
- Host disk full → Docker may fail to create containers, write logs, or pull images; free space systematically.

**Never run** `docker system prune -a --volumes`, `docker rm -f`, or wipe `/var/lib/docker` as a “quick cleanup” on shared machines. Those commands can erase another application's images/volumes. Identify resource ownership and recovery plans first.

### 7.3. Shell Runners on Linux/macOS and Windows

**Linux/macOS Shell:**

```bash
# Read-only: processes, RAM, disk space, and system load.
ps aux | grep -i '[r]unner'
uptime
df -h

# Typically available on Linux:
free -h
```

`free -h` is unavailable on some OSes (such as macOS); use that platform's native monitor instead. If managed by `systemd`, run `systemctl status <actual-service-name>` and `journalctl -u <actual-service-name>` after confirming the exact unit name; never assume the service is always named `bitbucket-runner`.

**Windows PowerShell:**

```powershell
# Run by authorized personnel on the Windows runner host itself.
Get-Process | Where-Object { $_.ProcessName -match 'java|runner' }
Get-PSDrive -PSProvider FileSystem
Get-CimInstance Win32_OperatingSystem |
  Select-Object TotalVisibleMemorySize, FreePhysicalMemory
```

These commands aid observation, yet do not prove which Java process is the runner if multiple run on the machine. Cross-check PID, install path, log timestamps, and startup configuration. On Windows/macOS/Linux Shell, scripts run on the **host** rather than an isolated default container; installing packages or altering the system can affect subsequent steps.

## 8. Finding the Right Logs: `runner.log` vs. `Build logs`

This is the crucial step when the status page alone reveals no root cause:

| Source | What it reflects | When to use |
| --- | --- | --- |
| **Runner system log** (`runner.log`) | Agent startup, connection, registration, step pickup, runner/host errors. | Offline, failing to pick up jobs, disconnects, startup errors. |
| **Build Setup** of pipeline step | Image/container prep, repo clone, service config, and runner metadata. | Step assigned yet never reaches `script` commands. |
| **Step Build log** | stdout/stderr from `script`, test/build exit codes. | Test failures, dependency errors, missing commands, timeouts. |
| **Service logs** | PostgreSQL, Docker service, or sidecar containers if supported. | Database fails to start, service OOM, port conflict. |
| **Host/OS/Docker logs** | Kernel OOMs, disk errors, daemon restarts, network events. | Runner dies unexpectedly, exit 137, Docker fails to start containers. |

### Identifying Runner UUID

In **Pipelines → select run → step**, runner metadata/logs may display **Runner name**, **Runner UUID**, **Runner labels**, and **Runner version**. Match the UUID to the host before opening files. Never confuse runner UUID with pipeline UUID or repository UUID.

### `runner.log` Locations per Atlassian

| Runner type | Typical location |
| --- | --- |
| **Linux Docker** | `<runner_working_directory>/<runnerUuid>/runner.log` (default working dir is typically `/tmp`). |
| **Linux/macOS Shell** | `<runner_installation>/temp/<runnerUuid>/runner.log`, depending on startup working dir. |
| **Windows PowerShell** | `<runner_installation>\temp\<runnerUuid>\runner.log`, depending on install/run path. |

Paths may be customized; never assume “no log exists” without verifying the runner's real working directory. For advanced logging, Atlassian documents `LOGBACK_CONFIGURATION_FILE` and `BITBUCKET_PIPELINES_RUNNER_BUILD_LOG_ENABLED`, noting explicitly that custom logging setups are **outside standard support scope** and should only be deployed when ops teams understand operational/security impacts.

### Tail Logs by Timestamp Rather Than Sending Everything

```bash
# Linux/macOS example: replace with verified runner.log path.
tail -n 100 /path/to/runner.log
```

```powershell
# Windows: replace with real path and redact sensitive data before sharing.
Get-Content -LiteralPath 'C:\path\to\runner.log' -Tail 100
```

Preserve **timezone-qualified timestamps**, runner UUID, step/build ID, and relevant log excerpts; never publish registration tokens, environment variables, credential-bearing URLs, or full unrelated system logs.

## 9. Network Connectivity, Proxies, and Auth Errors

Runners must talk to Bitbucket Cloud and build services (Git, registries, APIs, artifact storage). Internet reachability on the host **does not guarantee** the runner container or Docker daemon shares the same proxy/DNS/TLS setup.

### Layer-by-Layer Diagnosis

| Layer | Symptom | How to verify |
| --- | --- | --- |
| **DNS** | Cannot resolve Atlassian/registry hostnames. | Check host DNS, container DNS, corporate network config. |
| **Outbound HTTPS** | Timeouts / connection refused. | Check firewalls/proxies and port 443 egress per policy. |
| **Proxy** | Host connects yet runner cannot, or image pulls fail. | Compare proxies on host, Docker runner, and Docker daemon. |
| **TLS / certificates** | `certificate verify failed`, handshake errors. | Check certificate chain/internal CA, system clock, TLS-inspecting proxy. |
| **Runner credentials** | Runner registration rejected or invalid token. | Check messages in `runner.log`; admin verifies registration flow. |
| **Container registry** | Cannot pull images from corporate/Atlassian registry. | Check DNS/proxy, credentials/permissions, and image architecture. |

Basic check from a Linux host (no tokens included):

```bash
# HTTP 401/403 on a non-public endpoint still proves DNS/TLS succeeded;
# the key is distinguishing network errors from permission errors.
curl --head --silent --show-error --max-time 10 https://api.bitbucket.org/

# If an official proxy exists, verify settings via system administration.
date -u
```

Never print `HTTPS_PROXY` if the proxy URL contains a password. Per Atlassian docs, on **Linux Docker runners** `HTTP_PROXY`/`HTTPS_PROXY` may need configuration at runner startup; on **shell runners**, proxies are typically configured on the host. A runner's proxy does not automatically propagate into build/service containers.

**Never fix TLS errors by disabling certificate verification**, pointing to untrusted proxies, or opening firewalls to the whole Internet. Instead, coordinate with networking/security teams to allow proper connections and trusted CAs.

## 10. Runner Online Yet Step Fails from Resource Exhaustion

A machine marked Online can still lack enough RAM, CPU, or disk space for the workload. Inspect the **exact resource consumer**:

| Component | Resource exhaustion symptom | What to check |
| --- | --- | --- |
| **Runner agent** | Container/process killed or restarted. | Runner logs, OS OOMs, container state, host memory. |
| **Build container** | Node/Java/Python exits 137 or reports OOM. | Cgroup/container limits, heap, step size, and host capacity. |
| **Service container** | Database/Docker service stops, `exceeded memory limit`. | Service memory, dedicated logs, total RAM allotted to step. |
| **Host CPU** | Prolonged builds, high load, growing queue/backlog. | CPU utilization/load, concurrent jobs, I/O, and contention. |
| **Host disk** | `No space left on device`, pull/log/cache failures. | `df -h`, `docker system df`, inodes, and workspace location. |
| **Host I/O** | Clones/builds abnormally slow despite idle CPU. | Disk/storage network, I/O wait, registry/cache status. |

### Non-Destructive Linux/Docker Resource Checks

```bash
# Read-only high-level metrics; avoid dumping secret-bearing configs.
free -h
df -h
df -i
uptime
docker stats --no-stream
docker system df
```

For example, `exit code 137` suggests the process received **SIGKILL**, which may indicate OOM but **is not conclusive proof alone**. Check container `OOMKilled`, kernel/host logs, free memory, and runner metrics. If the container vanished because an admin stopped it intentionally, adding RAM will not fix it.

### Allocating RAM Between Builds and Services

In a **Linux Docker runner**, a step has a build container and may attach service containers. Build and service memory obey configuration limits and host resources; increasing `size`/memory where supported must account for service memory too. If logs state:

```text
Container 'docker' exceeded memory limit
```

...inspect the **Docker service** RAM allocation, not only the build program's heap. On a **shell runner**, YAML `size` does not add physical RAM/CPU to the host; on an 8 GB host, writing `size: 4x` does not turn it into a 16 GB machine.

### Minimum Prerequisites and Storage Traps

Atlassian's Linux Docker runner docs specify a 64-bit Linux host with **at least 8 GB RAM** and **at least 512 MB** allocated to the runner container; heavy builds, multiple services, or concurrent runners require more. Never treat 8 GB as sufficient for every build.

Disks can fill with **Docker images/layers, caches, logs, leftover workspaces, and temporary artifacts**. Before cleaning, identify what belongs to the runner vs. other apps; enforce retention, log rotation, and maintenance plans. **Never wipe host-wide Docker volumes or caches** just to clear one transient failure.

## 11. Key Differences Between Docker Runners and Shell Runners

| Aspect | Linux Docker / ARM Docker | Linux/Windows/macOS Shell |
| --- | --- | --- |
| Where scripts run | Usually inside a step container. | Directly on host via Bash/PowerShell. |
| `runs-on` | `self.hosted + linux` or `linux.arm64`. | `self.hosted + linux.shell/windows/macos`. |
| Image runtime | Docker image and architecture matter. | Tools must be installed on host; `image` does not create a container like Linux Docker. |
| Resources | Container limits, services, and host capacity. | Shared host CPU/RAM/disk, processes, and jobs. |
| Environment cleanup | Container isolation exists, though host accumulates images/caches/logs. | OS/path changes outside build directory can persist across runs. |
| Common failures | Docker daemon, image pulls, cgroup OOMs, service memory. | Missing Java/Git/PowerShell/Bash, PATH vars, host permissions, conflicting processes. |

On **Linux Shell/Windows/macOS Shell**, Docker-container-based Pipelines features like **service containers** or **pipes** are restricted/unsupported per each runner's documentation. Never work around this by adding `linux` onto a Windows or Linux Shell runner: fake labels never alter the real platform.

**ARM Docker:** check image and tool architecture. An `amd64`-only image may fail on `linux.arm64`; choose multi-arch or ARM-tagged images. Diagnose via Build Setup logs and image docs before replacing runners.

## 12. Safe Diagnostic Pipeline Example

The example below targets a sandbox repository with an existing self-hosted runner carrying custom label `ci.backend`. It is a **manually triggered custom pipeline** that performs no deployments:

```yaml
image: atlassian/default-image:4

pipelines:
  custom:
    diagnose-linux-docker-runner:
      - step:
          name: Inspect Linux Docker runner context
          runs-on:
            - self.hosted
            - linux
            - ci.backend
          script:
            - echo "Runner selection and basic environment checks"
            - uname -a
            - df -h
            - echo "Commit: $BITBUCKET_COMMIT"

    diagnose-linux-shell-runner:
      - step:
          name: Inspect Linux Shell runner context
          runs-on:
            - self.hosted
            - linux.shell
            - ci.backend
          script:
            - uname -a
            - df -h
            - echo "Shell runner diagnostic step"
```

### Using the Template Properly

1. **Do not run both** if the organization only has one runner type; trigger the custom pipeline matching the registered platform.
2. Confirm `ci.backend` exists; otherwise update to the real label via a sandbox PR.
3. Keep commands read-only; never print `env`, tokens, sensitive network configs, or unshareable system contents.
4. If the scheduler cannot assign the step because **no Online runner matches labels**, `script` will **never execute**; do not wait for `df -h` in Build logs to confirm that cause.
5. If the step ran and failed, inspect Build Setup/step logs and host resources.

A custom diagnostic pipeline gathers evidence **once a runner is selected and executable**. It **cannot replace** checking an Offline runner via host logs or admin UI.

## 13. Symptom-Based Triage Workflow

| Observed symptom | First diagnostic branch | Next step |
| --- | --- | --- |
| `Currently no online runner available...` | Wrong label, wrong scope, Offline/Disabled. | Cross-check `runs-on` with status, runner type, and labels. |
| Runner shows `Unregistered`. | Bootstrap/registration incomplete. | Check UI-provided startup command and `runner.log`, guarding tokens. |
| Runner shows `Offline`. | Host/process/network. | Inspect machine, Docker/service, logs, and HTTPS/proxy. |
| Runner `Disabled`. | Set by administrator. | Confirm reason; re-enable only when approved. |
| Runner `Online`, step waits in queue. | Matching runners busy or workspace concurrency limit. | Check Queue analytics, active steps, and capacity. |
| Step assigned runner, fails in Build Setup. | Clone, image, Docker/registry, disk/network. | Read Build Setup logs and host resources. |
| Step enters `script` then test fails. | Likely test/code/dependency bug, not scheduling. | Check stdout/stderr, test reports, and commit SHA. |
| `exit 137` / container killed. | OOM or other SIGKILL. | Check `OOMKilled`, build/service RAM, and host logs. |
| `No space left on device`. | Host/container storage full. | `df -h`, inodes, Docker usage; controlled cleanup. |
| Fails only on ARM runner. | Incompatible image architecture. | Check image manifest, runner platform, Build Setup logs. |
| Windows step reports Bash command missing. | YAML/script incompatible with shell. | Rewrite in PowerShell or select proper runner platform. |
| Runner flaps Online and Offline. | Reboots, crashes, CPU/RAM pressure, flaky proxy or network. | Correlate `runner.log` timestamps with host metrics/network events. |

### Prioritized “First 15 Minutes” Sequence

1. **Identify the event:** repository, commit SHA, step, runner UUID, and timestamp.
2. **Read the error:** was no runner picked, or did the step run and fail?
3. **Check status** in the exact workspace/repository scope.
4. **Compare labels one by one** against `runs-on`, including platform labels.
5. **Inspect queues:** are matching runners busy and any slots free?
6. **If Offline:** inspect host process/container and `runner.log`.
7. **If already ran:** inspect Build Setup/step/service logs and CPU/RAM/disk.
8. **Fix the smallest exact cause**, documenting the change and verifying via a new run.

This is a priority sequence, **not a guarantee every incident resolves in 15 minutes**. Organizational network or permission errors may require cross-team coordination.

## 14. Practical Scenario: Runner Online Yet PR Has No Build

**Illustrative scenario:** Team `acme-dev/orders-api` has 3 runners:

```text
R-A:  Online, Linux Docker x86_64
      labels = [self.hosted, linux, ci.backend]

R-B:  Online, Linux Shell
      labels = [self.hosted, linux.shell, ci.backend]

R-C:  Offline, Linux Docker x86_64
      labels = [self.hosted, linux, ci.security]
```

PR `#184` has step:

```yaml
- step:
    name: Security scan
    runs-on:
      - self.hosted
      - linux
      - ci.security
    script:
      - echo "Run scanner here"
```

Result: Bitbucket reports **no Online runner matches required labels**.

### Analysis

- `R-A` is Online and Linux Docker, yet **lacks `ci.security`**.
- `R-B` is Online with `ci.backend`, yet is **Linux Shell**, lacking both `linux` and `ci.security`.
- `R-C` holds all required labels yet is **Offline**.

Thus the initial root cause is **no available runner satisfying both state and labels simultaneously**, not that `Security scan` ran and failed. Rerunning `npm test` locally on a laptop will not fix scheduling conditions.

### Appropriate Resolution

1. Admin investigates why `R-C` is Offline: host, Docker agent, logs, network, and resources.
2. If `R-C` can recover safely, bring it back Online and verify with a fresh step.
3. If the organization wants to move scanning to `R-A`, verify **`R-A` truly has the tools, permissions, and security boundary required** before adding `ci.security` or redesigning the pipeline.
4. Never edit `runs-on` to an arbitrary label just to make builds green, especially when scanners touch protected environments or data.
5. Once the build runs, still inspect **scan results**, commit SHA, and related merge checks before merging the PR.

## 15. Recovery and Preventing Repeat Incidents

### When a Runner Goes Offline

- Restore host/service per approved runbook; **diagnose root cause** before restarting.
- If upgrading runner versions, follow **Updating a runner version**, recording old/new versions and rollback plans. Never accidentally launch two agents sharing one identity/resources.
- For proxies/firewalls, coordinate with network admins to open exact outbound endpoints and CAs—never disable TLS verification.
- Once Online again, run a **test pipeline with no production permissions** confirming it accepts steps, runs scripts, and reports results.

### When Runners Are Overloaded

- Track **queue age**, running steps, host RAM/CPU/disk, OOM kills, and step duration.
- Cap real concurrency to match host counts and resources; avoid packing too many runners/processes onto one machine.
- Consider adding runners or autoscaling when load is cyclical and plan-supported.
- Separate fast and heavy steps via labels/infrastructure so long scans do not block every PR.
- Choose lean images and safe caches to cut redundant clones/downloads without weakening tests.
- Set retention policies for logs, images, caches, and artifacts; clean up systematically and re-measure space.

### When Labels Become Unwieldy

- Maintain a label catalog aligned to real capabilities, e.g., `ci.backend`, `ci.security`, `tool.android`.
- Document which labels require Docker, OS, toolchains, internal networks, or hardware.
- When creating/editing `runs-on`, reviewers check all labels, runner scope, and access risks.
- Audit forgotten/long-Disabled runners, stale tokens, and unowned runners.

### Security Is Mandatory During Recovery

Runner registration commands may embed tokens; never paste them into tickets, wikis, or public PRs. If exposed, revoke/re-register per admin procedures. Shell runners can retain host traces, so govern execution users, filesystems, secrets, and fork/untrusted PRs. **A runner executing again** does not prove the system is safe to run unreviewed code on machines holding internal access.

## 16. Diagnostic Checklist

- [ ] Identified **exact workspace, repository, build, step, and commit SHA**.
- [ ] Determined whether the step was **never dispatched** or **ran and failed**.
- [ ] Opened the right **Workspace runners** or **Repository runners** view and checked scope.
- [ ] Recorded **Unregistered / Online / Offline / Disabled** status.
- [ ] Distinguished a busy Online runner from an Offline runner.
- [ ] Verified `runs-on` has `self.hosted` and exact platform label `linux`, `linux.shell`, `linux.arm64`, `windows`, or `macos`.
- [ ] Confirmed **all** custom labels actually exist on the target runner.
- [ ] Inspected queues/concurrency when matching runners are busy.
- [ ] If Offline, checked process/container, `runner.log`, and outbound/proxy/TLS connectivity.
- [ ] If step executed, inspected Build Setup, step logs, and related service logs.
- [ ] Correlated CPU, RAM, disk, Docker daemon, and service/container limits.
- [ ] Refrained from declaring `exit 137` definitely OOM without corroborating evidence.
- [ ] Avoided destructive Docker/host cleanup commands without knowing impact.
- [ ] Refrained from falsifying labels or dropping scans/deploy guards just to turn pipelines green.
- [ ] Redacted tokens, secrets, and sensitive data before sharing logs.
- [ ] Verified fix via **a fresh run on the exact branch/commit**.
- [ ] Re-checked build status, PR reviews, and merge checks before merging.

## 17. Lab Exercise

**Scenario:** A team uses sandbox repository `acme-dev/orders-api-sandbox` with runners modeled after Section 14. If lacking admin permissions, practice by reading status tables/YAML and writing a paper report; **no need to register real runners or touch production machines**.

### Part A — Classifying Faults

Given symptoms:

1. Runner `R-1` is **Offline**; host logs report Docker daemon unresponsive.
2. Runner `R-2` is Online with `self.hosted`, `linux.shell`; YAML requests `linux`.
3. Runner `R-3` is Online with all required labels, yet is running a long step; new job sits in queue.
4. Runner `R-4` is Online; build runs 90 seconds then reports `No space left on device`.
5. Runner `R-5` is Online; step exits 137; host logs report container OOMKilled.

For each case, record: **fault layer (scheduling/host/execution)**, evidence to inspect, **lowest-risk verification action**, and how to confirm resolution.

### Part B — Fixing Label Configuration

Assume a Linux Shell runner has labels `self.hosted`, `linux.shell`, `ci.backend`. Fix the broken YAML below:

```yaml
pipelines:
  custom:
    quick-diagnostics:
      - step:
          runs-on:
            - self.hosted
            - linux
            - ci.backend
          script:
            - echo "diagnostic"
```

**Hint:** Replace `linux` with `linux.shell` after verifying runner type; do not rewrite the entire script to install Docker just to match the label.

### Part C — Evidence Table

| Item | Learner records |
| --- | --- |
| Repository / PR / commit | ... |
| Step and status | ... |
| Runner UUID / name / scope | ... |
| Requested `runs-on` | ... |
| Actual labels | ... |
| Runner status / slots / queue | ... |
| Primary error log and timestamp | ... |
| Host CPU/RAM/disk/network | ... |
| Testable hypothesis | ... |
| Action taken | ... |
| Retry pipeline result | ... |

### Self-Check Questions

1. Does an Online runner always mean it is free to accept a step?
2. Does `runs-on` match **all labels** or just any single label?
3. Why does `linux` not substitute for `linux.shell`?
4. Does a runner in `Workspace A` automatically serve every repository in `Workspace B`?
5. Does Bitbucket continue dispatching new steps to a `Disabled` runner?
6. What is the difference between `runner.log` and Pipeline UI `Build logs`?
7. When a step waits because all matching runners are busy, what should you check besides host CPU?
8. Does increasing concurrency automatically add RAM to a host?
9. Why does `exit 137` require checking OOM/SIGKILL logs?
10. Why should `docker system prune -a --volumes` not be run immediately on shared hosts?
11. Does the `ci.security` label automatically create a security boundary for production credentials?
12. Once a runner returns Online, why must test results and merge checks still be inspected?

**Hints:** (1) no; (2) all; (3) one uses Docker, the other runs host shell; (4) no, scope matters greatly; (5) no; (6) runner state/orchestration vs. step output; (7) queue and concurrency; (8) no; (9) SIGKILL has multiple causes; (10) can delete images/volumes of other applications; (11) no, permissions/secrets/host isolation are still needed; (12) an active runner does not mean code was verified.

## 18. Official Atlassian References

- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/): runner types, platforms, and minimum host requirements.
- [Atlassian — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/): `runs-on`, labels, and how the scheduler selects runners.
- [Atlassian — Troubleshoot Bitbucket Cloud runners](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/): runner states, `runner.log` paths, and startup/runtime errors.
- [Atlassian — No online runner matches required labels](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-currently-no-online-runner-available-that-matches/): default labels and diagnosing label mismatches.
- [Atlassian — Add a runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/): repository/workspace scopes, custom labels, and runner registration.
- [Atlassian — Configure runner concurrency and inspect step queue](https://support.atlassian.com/bitbucket-cloud/docs/configure-runner-concurrency-and-inspect-step-queue/): queue analytics, concurrency, and related limits.
- [Atlassian — Set up and use runners for Linux Docker](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/): Docker daemon, host RAM requirements, and runner setup.
- [Atlassian — Set up runners for Linux Shell](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/): shell system, execution model, and feature limits.
- [Atlassian — Configure a runner to use a proxy](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-runner-to-use-a-proxy/): proxy layers for Linux Docker runners.
- [Atlassian — Updating a runner version](https://support.atlassian.com/bitbucket-cloud/kb/updating-a-runner-version/): upgrading runner versions systematically.
- [Atlassian — Configure logging in self-hosted runners](https://support.atlassian.com/bitbucket-cloud/docs/configure-logging-in-self-hosted-runners/): advanced logging settings and support limits.

## Summary

When a self-hosted Bitbucket runner encounters trouble, distinguish **scheduling**, **runner/host status**, and **step execution errors**. Start from **the exact repository, commit, `runs-on`, and runner scope**, verify the runner is **Online** and holds **all labels**, then check the queue if busy. If **Offline**, inspect host processes/containers, `runner.log`, networking, and Docker; if the step ran and failed, analyze **CPU, RAM, disk, Build Setup, service logs, and test logs**. Fix only the real cause, guard tokens/secrets, verify with a fresh run, and never skip PR reviews or merge checks just to turn a Pipeline green.
