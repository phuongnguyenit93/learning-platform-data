# Monitoring Queue Depth, Concurrency, and Resource Usage of Bitbucket Pipelines Runners

## Learning Objectives

After this lesson, the learner will be able to:

1. Describe the lifecycle of a Bitbucket Pipelines **step** from creation, resource waiting, runner assignment, and execution through completion or failure.
2. Distinguish **queue wait time**, **execution time**, **manual step approval wait time**, and **blocking wait on dependent steps**.
3. Understand concurrency across three layers: **workspace/service limits**, **eligible runner instances**, and **host CPU/RAM/disk/network**.
4. Read the **Pipelines** page, step details, runner details, and logs to diagnose `Pending`, `In progress`, `Failed`, or overly slow jobs.
5. Collect metrics from the Bitbucket REST API and host monitoring tools in **read-only** mode, computing queue wait, execution time, throughput, and failure rate.
6. Build monitoring tables and alerts distinguishing **offline runners**, **mismatched `runs-on` labels**, **slot exhaustion**, **resource bottlenecks**, and **script/test failures**.
7. Plan capacity when combining parallel steps, manual/scheduled/custom pipelines, self-hosted runners, and differing secrets/permissions.
8. Practice investigating a queue spike with evidence, proposing fixes, and re-measuring afterward without altering permissions or adding production runners unilaterally.

This lesson belongs to the **Runner** chapter of the **COLLABORATION_BITBUCKET** module. Learners have already organized workspaces and Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, and webhooks. Runners are where **CI/CD steps actually execute**. Without observing queues and resources, the whole team may endure slow CI waits, misdiagnose merge checks as broken, or rush to edit YAML while the root cause is simply an offline runner.

> **Scope:** Targeted at **Bitbucket Cloud Pipelines**, especially organization-managed **self-hosted runners**. Labels, menus, limits, states, and metrics can vary by runner type, workspace plan, network configuration, and Bitbucket version. Repositories, timestamps, statistics, hostnames, and SHAs in this lesson are **illustrative examples**. No command in this lesson creates/deletes runners, stops builds, or modifies production systems.

## 1. From Commit to Runner: Which Step Is Actually Waiting?

### 1.1. Standard Flow

Suppose a developer opens pull request `PAY-142` in repository `acme-lab/checkout-api`. Bitbucket Pipelines is configured to run lint and unit tests for merge checks. The system must:

1. Validate YAML at the commit/trigger condition.
2. Create a **pipeline run** from branch, PR, tag, custom trigger, or schedule.
3. Place **eligible steps** into the resource allocation stream.
4. Select the execution environment: **Bitbucket-hosted** or **self-hosted runner** based on config.
5. For self-hosted steps, find an **available runner** with matching labels and workspace eligibility.
6. Launch the script inside the step environment; track exit status, artifacts, logs, and subsequent steps.
7. Update pipeline/commit status for reviewers and operators to inspect.

Not all elapsed time from opening a PR to seeing green CI is **queue time**. A pipeline also spends time running scripts, waiting for human manual-step clicks, waiting on prior steps, and calling external services.

```mermaid
flowchart TD
    A["Push/PR/custom/schedule"] --> B["Bitbucket creates pipeline run"]
    B --> C{"Is step eligible to run?"}
    C -- "No: dependency/manual" --> D["Wait for prior step or approver"]
    D --> C
    C -- "Yes" --> E["Runner allocation queue"]
    E --> F{"Matching, online runner<br/>with free slot?"}
    F -- "No" --> E
    F -- "Yes" --> G["Runner starts step"]
    G --> H["CPU/RAM/disk/network<br/>scripts, tests, caches"]
    H --> I["Result + logs + artifacts"]
    I --> J["Next step / run status"]
```

### 1.2. Distinct Timing Intervals

| Concept | Start | End | Question answered |
| --- | --- | --- | --- |
| **Pipeline elapsed time** | Run created | Run finished | How long did the entire workflow take? |
| **Eligible step queue wait** | Step ready for dispatch | Step actually starts | Are matching runners/slots lacking? |
| **Step execution time** | Step starts running | Step finishes | Are builds/tests slow or resources congested? |
| **Manual wait** | Manual step waiting | Authorized user resumes | Waiting for approval rather than a runner? |
| **Dependency wait** | Step blocked by prior steps | Prior conditions complete | Is this pipeline order / parallel grouping? |

**Do not treat `pipeline.created_on` to `pipeline.completed_on` as queue wait.** That span can include multiple steps, manual pauses, dependency downloads, and retries. Accurate queue wait requires timestamps for when a step becomes **eligible** and **starts running**; if the API omits these, mark the value as **estimated** and document the method.

### 1.3. What Makes a Step Wait?

A `Pending` state can occur because:

- No **online** runner carries all requested `runs-on` labels.
- Matching runners are **busy** running other steps.
- The workspace or service hit its current **concurrency limit** or quota.
- The host has a runner process, yet the Docker daemon, disk, network, or execution environment is unresponsive.
- The runtime is still provisioning by the service or facing transient scheduling errors.
- The pipeline/step is waiting on dependencies, or is a **manual step** awaiting continuation.

Do not resolve every case by “adding RAM.” If a runner is **offline**, adding RAM without bringing the runner online will not drain the queue. If labels mismatch, spinning up another runner without the required labels accomplishes nothing.

## 2. Capacity Model: Workspace, Runner Instances, and Host

### 2.1. What Is a Runner Instance?

A **self-hosted runner** is a registered instance/agent in a workspace or repository per Bitbucket Cloud mechanics. It receives steps routed to it and executes them in the matching runtime.

Supported Atlassian runner types across platforms include **Linux Docker**, **Linux Shell**, **Windows**, and **macOS**. Isolation, resources, setup, and labels differ. Never apply Linux Docker configuration verbatim to Shell, Windows, or macOS.

For capacity planning, **one runner instance normally processes one pipeline step at a time**; executing more steps concurrently requires **additional eligible runner instances**, subject to workspace limits. When multiple runners share one host, they **share physical resources**; adding instances does not multiply the machine's CPU/RAM.

### 2.2. Three Concurrency Limit Layers

| Layer | Example limit | Symptom when hitting limit |
| --- | --- | --- |
| **Service/Workspace** | Concurrent steps/pipelines allowed by account/plan and Bitbucket limits | Many steps pending even with idle machines; inspect actual policy. |
| **Eligible runner instances** | Only 2 online runners hold `self.hosted` + `linux` + `qa` | At most ~2 steps needing those labels run concurrently, even if other pools sit idle. |
| **Host capacity** | 8 vCPU, 16 GiB RAM, finite disk IOPS and network | Runners busy, slow tests, OOM, disk full, Docker errors, or timeouts. |

Maximum capacity **cannot be determined merely by counting registered runners**. For example, with 8 runners—3 offline, 3 carrying wrong labels, and 2 busy—a step requiring a specific label will still sit pending.

### 2.3. Counting Matching Capacity by Label

Suppose:

```text
runner-a  labels: self.hosted, linux, qa          status: ONLINE / IDLE
runner-b  labels: self.hosted, linux, qa          status: ONLINE / BUSY
runner-c  labels: self.hosted, linux, release     status: ONLINE / IDLE
runner-d  labels: self.hosted, linux, qa          status: OFFLINE
```

Step:

```yaml
pipelines:
  custom:
    qa-check:
      - step:
          name: QA on self-hosted Linux Docker runner
          runs-on:
            - self.hosted
            - linux
            - qa
          script:
            - echo "Demonstration only"
```

The step requires **all labels** `self.hosted`, `linux`, `qa`. In this data, `runner-a` can pick it up immediately; `runner-b` is busy; `runner-c` lacks `qa`; `runner-d` is offline. Never count 4 runners as “4 QA slots.”

**Runtime note:** Default labels depend on runner type. Linux Docker typically uses `self.hosted` and `linux`; Linux Shell uses `linux.shell`. Operators must check actual labels in runner management and never alter labels just to run code incompatible with the environment.

### 2.4. Preliminary Capacity Formula

For a group of independent steps sharing label requirements:

\[
C_{\mathrm{eligible}} = \min(C_{\mathrm{workspace}},\; R_{\mathrm{idle+busy,\ online,\ matching}},\; C_{\mathrm{host\ safe}})
\]

Where:

- `C_workspace`: maximum remaining concurrency allowed at the corresponding scope; do not assume one fixed number across all plans.
- `R_online_matching`: number of **online runner instances with matching labels able to run that step type**.
- `C_host_safe`: concurrency level hosts can sustain without OOM, disk pressure, timeouts, or resource thrashing.

This is a **planning model**, not Atlassian's published internal scheduler algorithm. **Busy runners represent occupied slots**, while idle runners represent available capacity in the matching pool.

### 2.5. Parallel Steps Shift Demand

```yaml
pipelines:
  custom:
    parallel-checks:
      - parallel:
          - step:
              name: Lint
              runs-on: [self.hosted, linux, qa]
              script:
                - echo "lint demo"
          - step:
              name: Unit tests
              runs-on: [self.hosted, linux, qa]
              script:
                - echo "test demo"
          - step:
              name: Dependency check
              runs-on: [self.hosted, linux, qa]
              script:
                - echo "scan demo"
```

All three steps **become eligible together**, yet if only two matching runners are free, the third step may wait. `parallel` in YAML **does not create new runners and does not guarantee simultaneous execution** under capacity constraints.

The `echo` commands above **do not perform real linting, testing, or scanning**; they only illustrate 3-slot demand. In merge checks, replace them with real verification commands yielding exit statuses and reports.

## 3. Distinguishing Bitbucket Queues from Team Application Queues

### 3.1. “Pending” Does Not Mean the Runner Already Started

When viewing pipelines, learners often confuse states:

| Common UI status/label | Operational meaning | What to verify |
| --- | --- | --- |
| **Pending / Queued** | Step execution not yet started or awaiting allocation/conditions | Is the step eligible? Is a matching runner online/idle? |
| **In progress / Running** | Step/run currently executing | Run logs, CPU/RAM/disk, actual duration. |
| **Successful** | Executed commands/steps reported success | Is test scope real; does revision match? |
| **Failed / Error** | Script/runtime failed | Error logs and host/runner health. |
| **Stopped / Canceled** | Run halted, no longer running normally | Who stopped it; were cleanup steps skipped? |
| **Paused / Waiting for manual step** | Waiting on authorized human action | This is not a queue caused by CPU scarcity. |

Exact status names vary by UI/API/step type and may appear in `state.name`, `state.stage.name`, or `state.result.name`; inspect real JSON responses rather than hardcoding one field.

### 3.2. One Pipeline Can Have Multiple Logical “Queues”

Example:

```text
09:00  PR creates pipeline run
09:01  Step "build" starts
09:06  Step "build" finishes
09:06  Group of 3 parallel steps becomes eligible, 1 step waits for runner
09:12  Final step in group starts
09:19  Parallel group completes
09:19  Manual approval waits for human action
10:05  Authorized user resumes step
10:08  Pipeline finishes
```

The span **09:19–10:05** is **manual approval wait**, not runner scarcity. Only 09:06–09:12 on the final parallel step represents allocation queue wait. Taking total 68-minute pipeline duration and concluding “CI queue is 68 minutes slow” is incorrect.

### 3.3. When Red Status Is Not Resource Exhaustion

A step running `npm test` fails on an assertion even while the host uses 25% CPU and has spare RAM. That is a **test failure**, not **resource starvation**. When scripts fail:

- Read exit status and the first failing log lines.
- Check code/commit SHA and test data.
- Only dive deep into resources if `Out of memory`, `No space left on device`, Docker daemon errors, or process kills appear.
- Never try “fixing” failing tests by bumping RAM or adding runners.

Conversely, intermittent failures from OOM, inode exhaustion, Docker daemon crashes, or network overload can be **infrastructure**, even when code is unchanged. Correlate both evidence sources.

## 4. Four Metrics to Track First

### 4.1. Queue Wait and Execution Duration

Where suitable timestamps exist:

\[
T_{\mathrm{queue}} = t_{\mathrm{step\ started}} - t_{\mathrm{step\ eligible}}
\]

\[
T_{\mathrm{run}} = t_{\mathrm{step\ finished}} - t_{\mathrm{step\ started}}
\]

When the API exposes only **pipeline `created_on`** and **pipeline `started`/`finished`**, you can report pipeline-level metrics without mislabeling them as step-level queue wait. Exclude **human wait on manual steps** from queue figures.

Standardize timestamps in **UTC**, normalize milliseconds/seconds, and note the source: Bitbucket API, scheduler logs, runner agent, or system monitoring.

### 4.2. Pending Count and Throughput

- **Pending count**: number of eligible steps or pipelines waiting to start at an observation point.
- **Throughput**: number of steps or pipelines completed over an interval, e.g., 30 runs/hour. Define a clear **counting unit**.
- **Running count**: number of steps actively running in the matching pool at observation time.
- **Oldest queued age**: how long the oldest eligible step has waited unallocated.

Do not conflate pending pipeline count with pending step count as a single quantity. One pipeline with 4 parallel steps creates multiple concurrent step demands.

### 4.3. Utilization and Saturation

Suppose the QA pool has 4 matching online runners. At 10:00, 3 are busy and 1 is idle:

\[
U_{\mathrm{runner}} = \frac{R_{\mathrm{busy}}}{R_{\mathrm{matching,\ online}}}
                     = \frac{3}{4} = 75\%
\]

**Runner utilization** only shows instance occupancy—**it does not mean 75% host CPU**. All 3 runners might sit waiting on network I/O, or 2 runners could OOM the host due to memory-heavy tests.

To assess saturation, combine:

- Busy/online runner counts.
- Pending step count and oldest queued age.
- Average and peak CPU utilization/load.
- Available RAM, swap, OOM kills.
- Free disk, disk I/O latency, inodes, and Docker storage pressure.
- Network bandwidth, DNS, and dependency download errors/speeds.

### 4.4. Failure Rate, Wait, and Stability

| Metric | How to measure | Value |
| --- | --- | --- |
| `p50/p95 queue wait` | Percentiles of step eligible → start | Spots peak-hour bottlenecks. |
| `p50/p95 execution time` | Percentiles of step start → finish | Spots abnormally slowing builds. |
| `pending count` | Snapshot of eligible waiting steps | Instant backlog indicator. |
| `oldest queued age` | Age of longest-waiting step | Detects job starvation. |
| `busy runner ratio` | Busy / online matching | Load on runner pool. |
| `success/failure rate` | Passed/failed completed runs over total completed | Assesses quality; splits app vs. infra failures. |
| `runner availability` | Time online / allowed to accept steps | Tracks disconnects and maintenance. |
| `OOM/disk errors` | Events from host/runtime | Alerts on real resource exhaustion. |

Alert thresholds must come from **real baselines**, rather than picking a universal 80% CPU cutoff across every runtime and calling it an incident.

## 5. Observing Pipelines History and Runners in the Bitbucket UI

### 5.1. Reading a Waiting Pipeline

Suppose PR `PAY-142` shows merge checks waiting for 15 minutes. Steps:

1. Open the right **workspace/repository** on Bitbucket Cloud.
2. Open **Pipelines** to view runs; filter by branch/status if UI supports it.
3. Select the run matching the PR/commit SHA; do not pick a `main` run instead of the PR run.
4. Record **build number**, **pipeline UUID/link**, trigger type, creation time, and commit.
5. Inspect **steps** to see which executed, are queued, failed, or await manual action.
6. For steps with `runs-on`, record **all required labels** and runner type.
7. Check logs: did container/script startup begin? Are there Docker, disk, network, image pull, or no-runner errors?
8. Cross-check against the **Runners** management page and active steps on that pool.
9. If it already ran, inspect app/test logs; if not yet started, prioritize runners/labels/concurrency.

**A pending pipeline can have multiple causes.** Distinguish an eligible step waiting on a runner from a pipeline awaiting a manual step or prior step dependency. Never immediately blame Bitbucket's scheduler.

### 5.2. Inspecting the Runner Management Page

Depending on whether registered at **repository** or **workspace** scope, management usually lives under **Repository settings → Pipelines → Runners** or **Workspace settings**. Menu names may change.

Where authorized to view, record:

| Attribute | What to check |
| --- | --- |
| Runner name/UUID | Which runner instance is actually registered? |
| Scope | Dedicated to one repository or shared across workspace? |
| Type/runtime | Linux Docker, Linux Shell, Windows, macOS—matches `runs-on`? |
| Labels | Are every step's required labels present on the runner? |
| Online/Offline | Is the agent still connected to Bitbucket? |
| Busy/Idle (if shown in UI) | Is the instance running another step? |
| Enabled/Disabled (if supported) | Is the runner allowed to accept steps? |
| Version (if shown) | Is it running a supported runner version? |
| Scope/owner | Which team owns edits or operations for the runner? |

Not every UI view displays all states identically; cross-check agent logs/host monitoring when needed.

### 5.3. Pinpointing Bottlenecked Steps by Label

Suppose two pools exist:

```text
Pool general:  self.hosted, linux          4 runners online
Pool secure:   self.hosted, linux, secure  1 runner online
```

YAML step:

```yaml
- step:
    name: Internal dependency scan
    runs-on:
      - self.hosted
      - linux
      - secure
    script:
      - echo "Demo only: replace with an approved scan command"
```

Even with 4 idle runners in the general pool, this step is only eligible for the **secure pool** holding `secure`. If the secure runner is busy/offline, the step remains pending. Never strip the `secure` label to run it on general runners: doing so can leak data/secrets onto unqualified hosts.

### 5.4. Pre-Change Observation Log Template

```text
UTC observed:         2026-12-15T02:20:00Z (example)
Workspace/repository: acme-lab/checkout-api
Pipeline/run:         #426 / <run-url>
Commit SHA:           <FULL_SHA>
Step name:            Integration tests
Step state:           Pending
runs-on:              self.hosted, linux, qa
Matching online:      2
Matching busy:        2
Matching idle:        0
Oldest queue age:     <OBSERVED_OR_ESTIMATED>
Host CPU/RAM/disk:    <MEASUREMENTS_WITH_TIME>
Likely cause:         Runner pool busy; gather more evidence
Action owner:         QA CI / Platform
```

This is a **template**, not real measurement data. If the UI does not show exact queue age directly, note `not directly observed` and describe the estimation method.

## 6. Reading State via the Bitbucket Cloud REST API (Read-Only)

### 6.1. When to Use the API?

The UI works well for investigating one run. When tracking:

- Many repositories across a workspace.
- Backlog growth rates during peak hours.
- p50/p95 step durations.
- Breakdown of runs triggered by push, PR, schedule, or manual action.
- Pending/failed pipeline counts over the last 15 minutes.

...structured, aggregatable data is needed. The Bitbucket Cloud REST API provides **pipeline runs and steps**, whereas host CPU/RAM/disk metrics must usually be gathered via **host monitoring**, not Pipelines REST alone.

### 6.2. Core Read Endpoints

| Task | Method | Endpoint (relative to `/2.0`) |
| --- | --- | --- |
| List pipeline runs | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines` |
| Get single run | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}` |
| List steps of a run | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/steps` |
| Get single step details | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/steps/{step_uuid}` |
| Get step logs | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/steps/{step_uuid}/log` |

Resources may be paginated and include fields varying by runtime type. Consult **Bitbucket Cloud REST API — Pipelines** docs for current schemas/fields; never assume from one JSON sample that `started_on` always exists in every state.

**Permissions:** An Atlassian API token reading Pipelines typically uses scope `read:pipeline:bitbucket` and must belong to an identity authorized to view the repository. OAuth uses `pipeline` for related reads. **Scopes alone do not grant access to private repos.** Basic-style Atlassian API tokens must use the matching authentication format rather than forcing Bearer.

### 6.3. Listing Runs with `curl`

Assuming a **valid Bearer token** is loaded securely into the environment:

```bash
export BB_WORKSPACE="acme-lab"
export BB_REPO="checkout-api"
export BB_API="https://api.bitbucket.org/2.0"
export BB_PIPELINES="${BB_API}/repositories/${BB_WORKSPACE}/${BB_REPO}/pipelines"

# BB_ACCESS_TOKEN supplied by secret manager; never hardcode.
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  "${BB_PIPELINES}?pagelen=20"
```

Responses normally return JSON containing `values[]` and `next` when more pages exist. Never process only the first page and report that as the repo's total runs.

With `jq`, inspect structure:

```bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  "${BB_PIPELINES}?pagelen=20" |
  jq '.values[] | {uuid, build_number, created_on, completed_on, state, target}'
```

This sample is **read-only** and triggers no pipelines. JSON fields can vary by schema or be null; inspect real responses to build resilient parsers.

### 6.4. Reading Steps of a Run

IDs may appear as curly-brace-wrapped UUIDs. With `curl`, use `--globoff` so curl does not interpret `{`/`}` as URL globs.

```bash
# Use only real UUIDs retrieved from GET; assumes variables are valid.
curl --globoff --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  "${BB_PIPELINES}/${PIPELINE_UUID}/steps"
```

Record and correlate `step UUID`, step name, `state`, available timestamps, pipeline UUID, and runner labels/type when present. To compute **accurate queue wait**, determine when the step became eligible; never blindly equate pipeline `created_on` with step eligibility.

### 6.5. A Controlled Read-Only Python Collector

This snippet **does not create, delete, rerun, or stop pipelines**. It pages through run lists and prints minimal metadata. Requires an appropriate Bearer access token and Python with `requests`.

```python
import os
from urllib.parse import urlparse
import requests

workspace = "acme-lab"
repo = "checkout-api"
url = (
    "https://api.bitbucket.org/2.0"
    f"/repositories/{workspace}/{repo}/pipelines"
)
token = os.environ["BB_ACCESS_TOKEN"]
session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {token}",
    "Accept": "application/json",
})

def allowed_url(value: str) -> bool:
    u = urlparse(value)
    prefix = f"/2.0/repositories/{workspace}/{repo}/pipelines"
    return (
        u.scheme == "https" and
        u.netloc == "api.bitbucket.org" and
        u.path.startswith(prefix)
    )

page_count = 0
while url and page_count < 10:
    if not allowed_url(url):
        raise RuntimeError("Unexpected next URL")
    response = session.get(url, timeout=20, allow_redirects=False)
    response.raise_for_status()
    data = response.json()

    for run in data.get("values", []):
        print({
            "uuid": run.get("uuid"),
            "build_number": run.get("build_number"),
            "created_on": run.get("created_on"),
            "state_name": (run.get("state") or {}).get("name"),
        })

    url = data.get("next")
    page_count += 1

if url:
    print("Pagination cap reached; data is incomplete")
```

**Limitations:** This sample lacks `429` retry/backoff, does not fetch step-level data, does not calculate queue time, and does not correlate host metrics. Production collectors should use least-privilege tokens, rotate secrets, avoid logging sensitive responses, validate pagination URLs, and bound transient error retries.

### 6.6. Polling the API Without Hitting Rate Limits

Monitoring should not query the API every second across hundreds of repos. Instead:

1. Pick an appropriate collection cadence, e.g., a few minutes or per SLO needs.
2. Bound pagination and filter to relevant ranges/timestamps.
3. Respect `429`, `Retry-After`, and rate-limit headers where returned.
4. Apply exponential backoff with jitter on transient errors; **never retry infinitely**.
5. Cache/correlate to avoid refetching full logs repeatedly.
6. Never use tokens holding `write:pipeline:bitbucket` when only status reads are needed.
7. Flag incomplete data caused by pagination caps or rate limits; never display falsely green dashboards.

## 7. Observing Real Resources on Runner Hosts

### 7.1. Two Surfaces to Observe

| Data source | Answers well | Cannot answer completely |
| --- | --- | --- |
| **Bitbucket UI/API** | Which steps are queued/running/failed, repo/SHA/runner matching, build logs | Exact physical machine CPU/RAM/disk over time. |
| **Host/VM/Container monitoring** | CPU load, available RAM, disk I/O, network, OOMs, Docker/runtime state | Whether PR passed code review, merge checks, or built the right SHA. |

**Correlate** both sources via UTC timestamps, host IDs, and runner UUIDs/labels. A CPU spike graph detached from which run executed is hard to troubleshoot.

### 7.2. Linux: Quick Read-Only Measurements

On an authorized **Linux runner host**:

```bash
# System load info
uptime

# Memory and swap
free -h

# Disk space and inodes
df -h
df -i

# Process snapshot (filter sensitive info before reporting)
top -b -n 1 | head -n 25

# Single Docker container stats snapshot, if host uses Docker
docker stats --no-stream

# Docker disk usage (non-destructive)
docker system df
```

These commands are **read-only**. Never turn them into `docker system prune -a` or service modifications without assessing impact on runners and sibling workloads.

If `top -b` is unsupported on a specific distro, use its equivalent monitor; basic inspections do not require root privileges.

### 7.3. Windows Runner: PowerShell

On an administered Windows host:

```powershell
# OS memory
Get-CimInstance Win32_OperatingSystem |
    Select-Object TotalVisibleMemorySize, FreePhysicalMemory

# Total CPU at sample instant
Get-Counter '\Processor(_Total)\% Processor Time'

# Disk capacities
Get-CimInstance Win32_LogicalDisk |
    Select-Object DeviceID, Size, FreeSpace

# Process resources (CPU here is cumulative CPU time)
Get-Process |
    Sort-Object CPU -Descending |
    Select-Object -First 10 ProcessName, CPU, WorkingSet64
```

In PowerShell, `Get-Process.CPU` is **cumulative CPU time**, **not instantaneous CPU %**. For per-process CPU utilization over time, use performance counters or a monitoring agent.

### 7.4. macOS/Linux Shell Runners

Some runners execute shells directly on the host (without per-step Docker isolation like Linux Docker runners). This introduces resource/process contention and differing security risks.

On macOS, inspect:

```bash
uptime
vm_stat
df -h
top -l 1 | head -n 25
```

On Linux Shell, use matching Linux commands; watch runner process permissions and files accessible directly to steps. Never assume shell runners support Docker services or `image` like Linux Docker runners.

### 7.5. CPU, RAM, Disk, and Network: Which Cause Fits?

| Resource | Symptom | Impact on step | How to investigate |
| --- | --- | --- | --- |
| **CPU** | Sustained high load, CPU near saturation | Slow tests/builds, timeouts | Correlate concurrent runners, per-process/cgroup CPU. |
| **RAM** | Low available, rising swap, OOM kills | Processes killed, containers fail | Inspect host/container memory limits, peak RSS, and logs. |
| **Disk space** | `No space left on device` | Clone, npm install, build/container fails | `df -h`, `df -i`, Docker disk usage; approved cleanup. |
| **Disk I/O** | High I/O wait/latency, disk throughput saturated | Slow Git checkouts, dependency unpacking, test data | iostat/storage metrics over time. |
| **Network** | DNS errors, slow image/package pulls | Startup delays, integration test timeouts | Check DNS/proxy/registries, latency, and limits. |
| **Docker daemon** | Runner online yet containers fail to start | Pending/runtime errors | Check Docker service and authorized runner logs. |
| **Runner agent** | Offline/disconnected/restarts | Picks up no new steps | Check agent health, host uptime, connectivity/TLS. |

**Do not infer from one `free -h` snapshot that the host always has enough RAM.** Many OOM kills strike only when concurrent runners/tests peak simultaneously; use time-series metrics correlated with pipeline runs.

## 8. Distinguishing Runner Capacity from Container Resource Limits

### 8.1. Enough Host RAM Does Not Guarantee Enough Step RAM

A host might have 32 GiB RAM, yet a job's container/step has a lower configured limit. The step can OOM even with free host RAM. Conversely, raising each step's limit does not create physical RAM; multiple containers can contend for host memory together.

Distinguish:

- **Host memory available**: OS RAM still allocatable.
- **Runner process memory**: agent/runtime and helper process RAM.
- **Step/container memory limit**: per-workload runtime cap for CI.
- **Services memory**: database/cache/Docker service sidecars if used.
- **Peak working set/RSS**: peak demand—usually more critical than averages.

Using `size`, service memory, or resource YAML options depends on **runner type** and supported features. Never copy `size` increases from Bitbucket-hosted to Linux Shell/Windows runners without checking schema support.

### 8.2. Multiple Runners on One Host Are Not Free

Suppose a host has 8 vCPU, 16 GiB RAM, and two runners of the same type:

```text
Runner A -> Node.js integration tests: peak 5 GiB
Runner B -> Java integration tests:  peak 7 GiB
Docker/OS/agent overhead:          ~3 GiB
Total estimated peak:              ~15 GiB
```

Numbers are **illustrative**. Scaling from two to four runners on the same host without adding RAM or measuring concurrency can trigger OOMs, disk I/O contention, and CPU saturation. **Adding runner instances only helps when real host resources or additional hosts exist.**

### 8.3. Rough Memory Budgeting

If a job has measured peak RAM `M_step`, host/runtime overhead is `M_overhead`, and safety margin `M_reserve` is needed:

\[
C_{\mathrm{RAM}} \leq
\left\lfloor \frac{M_{\mathrm{host}}-M_{\mathrm{overhead}}-M_{\mathrm{reserve}}}
{M_{\mathrm{step}}} \right\rfloor
\]

Example: 32 GiB host, 8 GiB overhead + reserve, 6 GiB peak per step → by **RAM alone**, roughly 4 steps. In practice, take the **min** across CPU, disk, runner instances, service limits, and sidecars.

### 8.4. Container Isolation and Shared Failure Domains

On Linux Docker runners, containers isolate at the runtime layer yet still share:

- Host Docker daemon/storage.
- Network bandwidth and DNS/proxies.
- CPU scheduler and memory pressure.
- Configured caches, registry mirrors, or volumes.

On shell runners, scripts can execute directly under the runner service account, increasing whole-host blast radius. Monitoring must tie into **security boundaries**, not solely throughput. Never let untrusted fork PRs run on runners with production network access.

## 9. Designing a Dashboard for Queues and Resources

### 9.1. What Questions Should a Good Dashboard Answer?

Operators want more than a single “runners online” counter. They need:

1. **Is there a backlog?** How many steps are waiting, and how old is the oldest?
2. **Where is the backlog concentrated?** `qa` pool, `release` pool, Windows, macOS, or one repository?
3. **Are eligible slots available?** Which online matching runners are busy vs. idle?
4. **Can hosts absorb more load?** Are CPU, RAM, disk I/O, or networks near limits?
5. **Are started runs healthy?** Duration, throughput, and failure rates?
6. **Are PRs/merge checks impacted?** How many PRs await CI on current revisions?
7. **Do manual/scheduled jobs cause load spikes?** Which hours show backlog growth?
8. **Are there security or stability anomalies?** Offline runners, script crashes, OOMs, or sudden trigger surges?

A pretty dashboard that cannot link a run to its **repository, step, labels, runner, and host** usually falls short during incidents.

### 9.2. Minimum Data Schema

| Group | Fields to collect | Source |
| --- | --- | --- |
| **Run** | workspace, repo, pipeline UUID/build number, trigger type, commit SHA, created/finished UTC | Bitbucket UI/API |
| **Step** | step UUID/name, state, start/end if available, `runs-on`, duration | Authorized Bitbucket API/logs/configs |
| **Runner** | runner UUID/name, scope, type, labels, online/busy, version | Bitbucket runner management/agent |
| **Host** | host ID, OS, CPU, load, available RAM, swap, disk, inodes, I/O, network | Host metrics |
| **Events** | OOM, Docker daemon errors, disconnects, restarts, rate limits | Host/runtime/runner logs |
| **Business context** | PR ID, branch, pending merge checks, release environment if relevant | Bitbucket PR/Pipelines and release systems |

**Never put tokens or raw secrets onto dashboards.** Instead of storing full stdout, retain monitored fields and link to access-controlled logs.

### 9.3. Metric Labels and Cardinality Risk

In Prometheus or similar monitoring systems, never attach **full commit SHAs, arbitrary branch names, PR titles, or pipeline UUIDs** as labels on every time series: high-churn values explode cardinality and overload monitoring backends.

Suggestions:

- Low-cardinality labels: `workspace`, `runner_pool`, `runner_type`, `environment`.
- Repo/step family: grouped carefully if cardinality stays bounded.
- Run UUID/SHA: store in **logs, traces, or event tables** for drill-downs rather than attaching to every metric.
- For private repositories, restrict who views monitoring data that could leak project names.

### 9.4. Illustrative Dashboard Panels

| Panel | Illustrative data | How to read |
| --- | --- | --- |
| Pending eligible steps (5m) | QA = 6, Release = 0 | QA has an active backlog. |
| Oldest queue age | QA = 14 minutes | Steps waiting long; check labels/runners. |
| Matching runners online | QA = 3/4 | One runner is offline. |
| Runners busy | QA = 3/3 online | Pool is out of free slots. |
| Host memory available | Host A = 1.2 GiB | OOM risk if load rises. |
| p95 step execution | Rose from 6m to 11m | Not only waiting—jobs themselves run slower. |
| Infrastructure failures | 4 OOM/hour | Inspect container/host memory limits. |
| PR checks waiting | 9 current PRs | Impacting code review lead time. |

All figures in this table are **illustrative**. Where real measurements are absent, mark “not yet collected” rather than inventing precise-looking numbers.

### 9.5. Choosing Time Windows

- **1–5 minutes:** catch runner disconnects or rapid backlog spikes.
- **15–60 minutes:** identify load peaks from push/parallel/scheduled workflows.
- **Daily/weekly:** review p95 queue trends, build durations, peak hours, and pool expansion needs.
- **Per release:** compare PR-to-merge lead time and CI reruns caused by capacity limits.

Metrics computed across different windows must not be compared directly without labels. “This morning's 5m p95 queue” and “7-day p95” measure different things.

## 10. Alerting and Operational Thresholds

### 10.1. Alerts Must Reflect Impact

A runner host hitting 95% CPU for 10 seconds during compilation is rarely an error. Conversely, an offline `release` pool for 10 minutes—even at 5% host CPU—can block the entire team's releases.

Prioritize signals:

- **Zero matching online runners** for a critical pool over a meaningful window.
- **Oldest eligible queue wait** exceeding team SLO threshold.
- **Pending count rising steadily** while busy ratio stays near 100%.
- **OOM/disk full** causing multiple step failures or runner disconnects.
- **Manual step/approval** waiting past business SLA (via a **separate** alert, never lumped into queue capacity).
- **Schedules failing to trigger runs** on time, or missing expected test results.

### 10.2. Starter Illustrative Thresholds

| Condition | Reference trigger | Action |
| --- | --- | --- |
| Entire runner pool down | `online_matching = 0` for 5 minutes with real queue | Alert Platform, inspect agent/network. |
| Prolonged backlog | `oldest queue age > 10 minutes` and `pending > 0` | Classify slot shortage, labels, or quota. |
| Pool saturation | Busy/online matching near 100% for 15 minutes **and rising backlog** | Adjust schedules, test durations, consider capacity. |
| Host disk low | Free space below team threshold with rapid drop trend | Inspect caches/images/build outputs, schedule approved cleanup. |
| Repeated OOMs | 2+ evidenced OOMs within observation window | Inspect peak memory/limits and concurrent jobs. |
| CI blocking reviews | Multiple PRs awaiting required build status past SLO | Notify dev/QA, prioritize pool recovery. |

**These are educational thresholds, not Bitbucket SLAs or Atlassian defaults.** Teams must tune them against baselines, workload types, working hours, normal build durations, and risk tolerance.

### 10.3. Avoiding Alert Fatigue

- Alert per **pool with waiting work**, rather than isolated high CPU spikes.
- Separate **impacting alerts** (PRs blocked) from **predictive alerts** (disk getting low).
- Group multiple steps sharing one root cause into one incident when sensible.
- Assign an owner, runbook link, and auto-resolve condition to every alert.
- Prevent notifications from triggering infinite webhook/CI loops.
- Suppress alerts during registered maintenance windows while still logging critical security events.

### 10.4. Applicable SLO Example

Example internal target:

> During business hours, **95% of eligible steps** in the QA pool start within **5 minutes**; excluding **manual approval waits** and explicitly flagging missing telemetry.

To measure this target, you need:

1. A clear definition of “step eligible.”
2. UTC timestamps from trustworthy sources.
3. Classification of runs by push, PR, custom, and schedule to avoid skew.
4. Ability to separate manual-step and dependency wait times.
5. Breakdown per pool/label instead of mixing workspace-wide averages.
6. When eligibility data is missing, **never claim SLO compliance** using pipeline creation times alone.

SLOs guide prioritization of improvements—never excuses to skip security tests to shorten queues.

## 11. Optimizing Concurrency and Capacity by Root Cause

### 11.1. Prioritized Adjustment Order

1. **Fix routing errors**: offline runners, wrong labels, runner scope, wrong runtime.
2. **Eliminate wasted duplicate jobs**: double triggers, webhook retries, overlapping schedules.
3. **Reduce execution time properly**: safe dependency caches, selective tests, balanced test splitting, lean container images.
4. **Smooth peak loads**: off-peak schedules, staggered custom runs.
5. **Measure host capacity**: CPU/RAM/disk/network, OOMs, peak concurrency.
6. **Add runner instances or hosts** when slot scarcity is proven and resource budget exists.
7. **Review workspace/plan limits** if pools stay idle while steps remain unallocated by the scheduler.
8. **Re-measure** p95 queue, execution time, errors, and cost after changes.

Never start by adding endless runners or stripping security labels.

### 11.2. Balancing Parallelism

Suppose a pipeline has:

```text
Build:            3 minutes (must finish before tests)
Unit tests A:     5 minutes
Unit tests B:     5 minutes
Integration:      8 minutes
```

If all three test groups run in parallel with **adequate resources**, the ideal post-build critical path is ~8 minutes; total ~11 minutes (ignoring overhead). With only **1 runner**, steps execute sequentially; total duration grows, and `parallel` provides little speedup.

Worse, on an underpowered host, running 3 heavy steps at once can slow each down, trigger swapping, and cause failures. Measure throughput and execution p95 after tuning parallelism.

### 11.3. Add a Runner Instance or a New Host?

| Observation | What to consider |
| --- | --- |
| Matching runners all busy, host CPU/RAM has headroom | Add a runner instance on the host per compatibility docs and policy; test limits. |
| Matching runners busy, host CPU/RAM also strained | Add **host capacity** or optimize workloads rather than merely adding instances. |
| Many runners idle yet jobs stay pending | Inspect **labels, scope, quotas, and scheduler**—do not add runners blindly. |
| Runner online yet Docker daemon errors | Fix runtime/host; do not alter runner labels to hide errors. |
| One schedule creates spikes | Shift time/frequency or cap concurrency. |
| Fork PRs blocked by trust policy | Design secret-free CI or trust checks; do not drop policy. |

Depending on runner type, running multiple instances on one host carries differing requirements. Never spin up two agents sharing one runner's config/identity to “double” capacity; register each instance per Atlassian guides.

### 11.4. Optimizing Tests Without Weakening Merge Checks

To safely shorten duration:

- Use lockfiles and safely keyed caches for dependencies, guarding against cache poisoning.
- Split unit, integration, and smoke tests appropriately, skipping ultra-heavy suites on unrelated changes **when policy permits**.
- Run independent tests in parallel across adequately sized pools.
- Pre-bake toolchains into container images instead of reinstalling on every run.
- Control external network calls in unit tests using mocks/fixtures.
- Trim bloated logs or redundant artifacts while **preserving audit-required evidence**.
- Fix flaky tests instead of endlessly rerunning until green.

**Never** replace `npm test` with `echo "pass"` or disable security scans to make CI dashboards look greener. Merge checks must reflect real verification.

### 11.5. Schedules and Custom Pipelines Are Major Load Sources

An hourly schedule consumes 24 runs/day even with zero new commits. If those jobs run long or occupy scarce `secure` runners, they can delay PR reviews.

Recommendations:

1. Assign a clear owner to every schedule.
2. Pick time windows outside peak PR testing where unnecessary.
3. Lower frequency for low-value tasks or split workloads.
4. Ensure idempotency for jobs with side effects.
5. Track **Scheduled** runs separately from **PR/Push** runs in load analyses.
6. Pause/delete unused schedules with approval—never delete production schedules unapproved.

## 12. Security: Monitoring Runners Without Leaking Data

### 12.1. Potentially Sensitive Data

- `Authorization` headers, API tokens, SSH private keys, and webhook secrets.
- Private repository URLs, internal branch names, PR descriptions, and logs holding customer data.
- Shell output exposing environment variables, command-line arguments, or secret paths.
- Artifacts containing test fixtures/dumps/production logs.
- Runner hostnames, internal IPs, network routes, and system process lists.

Dashboards open to all developers should not automatically broadcast **full logs and environment variables** across all runners.

### 12.2. Access Control Principles

| Role | Required permissions |
| --- | --- |
| Developer | View build/PR outcomes on authorized repos; not runner editing by default. |
| QA/Release | View run statuses, test reports, and request reruns per policy. |
| Platform/SRE | View runner pool/host metrics, investigate capacity, administer agents per rights. |
| Security | Audit runner trust boundaries, secrets, incidents, and logs. |
| CI service identity | Read-only Pipelines token for collectors; write rights only when starting/stopping jobs is truly needed. |

Never use one shared administrator token across all dashboards. Scope access by repository, workspace, and host monitoring with rotation, expiry, auditing, and revocation.

### 12.3. Runner Hosts Are Trust Boundaries

On self-hosted runners, repository code can run commands edited by developers. When a runner holds network routes to production or stores secrets:

- Fork/untrusted PRs **never** auto-run on sensitive pools.
- Repositories/branches enforce code reviews and branch restrictions.
- Tokens/credentials are segregated by environment and supplied only to authorized steps.
- Containers/runners stay security-patched with runtime-appropriate filesystem/network isolation.
- Never embed secrets into logs/dashboards to debug pending jobs.
- When runner compromise is suspected, run **incident response** rather than just restarting the agent and declaring recovery.

### 12.4. Collecting Metrics and Logs Safely

- **Read-only collectors** are the default for status and host metrics.
- Protect transport with HTTPS/TLS and authenticate dashboard readers.
- Redact secrets/PII before storing shared logs.
- Enforce sensible retention and cardinality caps.
- Audit runner stop/restart/delete actions and label changes.
- Never expose metrics endpoints on the public Internet if they reveal internal infrastructure details.
- For API collectors, allowlist `api.bitbucket.org` and disable/control redirects so Bearer tokens are never sent to untrusted hosts.

## 13. Case Study: Eight Test Steps Waiting for Two QA Runners

### 13.1. Scenario

The Commerce team runs workspace `acme-lab` with repositories `checkout-api` and `catalog-api`. PRs across both repos run unit tests on a pool labeled:

```yaml
runs-on:
  - self.hosted
  - linux
  - qa
```

The pool has **two online runners**: `qa-runner-1` and `qa-runner-2`. At 09:00, eight independent test steps become eligible almost simultaneously. Each step takes roughly **6 minutes execution time** in this illustrative setup.

**Explicit calculation assumptions:** No lower workspace concurrency cap, negligible startup lag, one step per runner at a time, zero script failures, and no competing workloads besides these eight steps. This model is purely pedagogical and does not depict an exact production account's scheduler.

### 13.2. Calculating Queue Wait

If the scheduler dispatches in batches of two steps:

| Step | Eligible at | Started | Finished | Queue wait | Execution |
| --- | --- | --- | --- | --- | --- |
| A | 09:00 | 09:00 | 09:06 | 0 min | 6 min |
| B | 09:00 | 09:00 | 09:06 | 0 min | 6 min |
| C | 09:00 | 09:06 | 09:12 | 6 min | 6 min |
| D | 09:00 | 09:06 | 09:12 | 6 min | 6 min |
| E | 09:00 | 09:12 | 09:18 | 12 min | 6 min |
| F | 09:00 | 09:12 | 09:18 | 12 min | 6 min |
| G | 09:00 | 09:18 | 09:24 | 18 min | 6 min |
| H | 09:00 | 09:18 | 09:24 | 18 min | 6 min |

Queue wait values in minutes:

```text
[0, 0, 6, 6, 12, 12, 18, 18]
```

Using **nearest-rank percentile**, the p95 across these eight samples is **18 minutes**. Eight samples are far too few for a weekly SLO, yet they show why individual test runs stay 6 minutes long while the last submitter waits **24 minutes from eligibility to result**.

### 13.3. Evidence-Based Analysis

The operator verifies:

1. In Pipelines history, all eight steps share the `qa` label set.
2. Both matching runners are online; during the backlog, **busy ratio is ~100%**.
3. Host metrics show 45% average CPU, 8 GiB free RAM, steady disk I/O (**illustrative figures**).
4. Step logs show no OOM/disk errors and execution duration remains ~6 minutes.
5. Backlog stems from **eligible runner slot** count, with no evidence of CPU saturation.

**Plausible hypothesis:** Insufficient matching runner instances during peak bursts. Verify **workspace concurrency limits** before adding a runner.

### 13.4. Controlled Improvement Trial

Suppose Platform trials a **third runner instance** on a host with ample resources and within service limits:

```text
At 09:00: A, B, C start
At 09:06: D, E, F start
At 09:12: G, H start
At 09:18: All finish
```

Queue waits become:

```text
[0, 0, 0, 6, 6, 6, 12, 12]
```

Under nearest-rank, p95 across the eight samples **drops from 18 to 12 minutes**, and total completion time drops from 24 to 18 minutes, holding all other assumptions constant.

**Never deploy solely on math**: three runners might exhaust host RAM, inflate execution time, or hit workspace limits. Run a canary, measure peak CPU/RAM/disk, and compare before/after throughput and failure rates.

### 13.5. Alternative Scenario: Cause Is Not Runner Count

If investigation reveals:

```text
Runner A: ONLINE / IDLE / labels: self.hosted, linux
Runner B: ONLINE / IDLE / labels: self.hosted, linux
Step requires: self.hosted, linux, qa
```

...then neither runner **matches the `qa` label**. The issue is not “2 busy runners.” Fix configuration/routing **per policy**: verify whether runners were registered in the right pool or the step requests the wrong label—never simply strip `qa` when it enforces a trust boundary.

If matching runners are online and idle yet steps stay pending, check workspace concurrency, scheduler status, scope, type/runtime, and orchestration errors. **Never blame CPU or RAM for every pending step.**

### 13.6. Impact on Code Review

A PR can be blocked by merge checks because a required pipeline remains pending. Waiting 20 minutes often tempts developers into clicking rerun repeatedly, compounding backlog. Instead of:

- Bypassing or allowing merges improperly.
- Removing required checks.
- Relying on green results from an old SHA.
- Running a different pipeline lacking full test scope and claiming equivalence.

...administrators should **communicate the incident and real wait times**, investigate the runner pool, cut duplicate triggers, balance load, and verify required checks **on the current PR revision**.

## 14. Runbook for Abnormal Queuing

### 14.1. Step 1 — Scope the Impact

Record **non-sensitive** details:

```text
Observed UTC time: <TIMESTAMP>
Workspace/repository: <NAME_OR_INTERNAL_ID>
Affected PR/branch: <ID_AND_SAFE_NAME>
Pipeline UUID/build: <RUN_ID>
Commit SHA: <REVISION>
Step: <STEP_NAME_AND_ID>
Requested labels: <RUNS_ON>
Status and duration: <OBSERVED>
Affected users: <NUMBER_OR_TEAM>
```

Ask:

- Is only one step pending or every PR in that pool?
- Since when? Does it overlap a scheduled run or release window?
- Which **merge checks** or production releases need priority recovery?
- Did the run start and run slowly, or has no step started yet?

### 14.2. Step 2 — Quick Triage via Decision Tree

```mermaid
flowchart TD
    A["Slow step/pipeline"] --> B{"Has it started running?"}
    B -- "No" --> C{"Waiting on manual step<br/>or prior step?"}
    C -- "Yes" --> D["Identify approval/dependency<br/>not queue capacity"]
    C -- "No" --> E{"Matching runner<br/>online?"}
    E -- "No" --> F["Agent offline/label/scope<br/>wrong runtime"]
    E -- "Yes" --> G{"Idle runner<br/>and quota left?"}
    G -- "No" --> H["Slot/quota shortage<br/>measure backlog and concurrency"]
    G -- "Yes" --> I["Inspect scheduler/runtime,<br/>logs, and support"]
    B -- "Yes" --> J{"OOM/disk/network<br/>or high CPU?"}
    J -- "Yes" --> K["Host/container bottleneck<br/>correlate by run timestamp"]
    J -- "No" --> L["Tests/script/external service<br/>check logs and code revision"]
```

This prioritizes **which questions to ask first**, not an automated diagnosis covering every possible cause.

### 14.3. Step 3 — Check Offline Runners

If `matching_online = 0`:

1. Confirm the runner is registered in the right workspace/repo.
2. Confirm the runner service/agent is alive and connected to Bitbucket.
3. Verify network, DNS, TLS, proxy, and firewalls per runner docs.
4. Inspect host disk/RAM and Docker daemon if Docker-dependent.
5. Verify agent version is supported and free of auth/config errors.
6. Only authorized owners restart/update runners per runbook and maintenance windows.
7. Once online again, confirm a **sandbox step** gets picked up and finishes.

Never rotate runner credentials blindly or open firewalls wide to the Internet just to “make it run.”

### 14.4. Step 4 — Check Labels and Scope

If the step requires `runs-on: [self.hosted, linux, secure]`:

- Does a runner hold **all three labels** accurately?
- Is the runner type compatible (Linux Docker vs. Linux Shell)?
- Is the runner registered in a repository/workspace the pipeline can actually use?
- Is the runner Disabled or in maintenance?
- Does security policy separate `secure` from `general`?

If misconfigured, fix **via PR/approved admin change**, preserving trust boundaries; never strip `secure` to dump sensitive workloads onto public pools.

### 14.5. Step 5 — Check Slots and Quotas

If properly labeled runners are online yet busy:

1. Count online eligible runner instances.
2. Count busy vs. idle at the same timestamp.
3. Count pending steps and oldest waiting step age.
4. Inspect which runs are holding slots unusually long; read logs instead of killing jobs blindly.
5. Check whether scheduled/custom/manual jobs collide with peak hours.
6. Check workspace/plan concurrent step limits and host capacity.
7. Consider staggering schedules, eliminating duplicate runs, optimizing durations, or adding authorized capacity.

If runners sit idle while steps stay pending, recheck scope/labels/limits/scheduler—do not assume “runners are busy.”

### 14.6. Step 6 — Check Execution and Host Failures

If the step started yet runs slowly or fails:

- Inspect the first failing command.
- Check `OOMKilled`/SIGKILL, memory pressure, swap.
- Check free disk, inodes, and Docker image/cache buildup.
- Check CPU/load/IOWait and overlapping spikes from sibling runners.
- Check network timeouts/registry unavailability/DNS.
- Check test environment: sandbox databases, test fixtures, dependency lockfiles.
- Separate **application logic failures** from **infrastructure**; record evidence.

### 14.7. Step 7 — Controlled Recovery

Choose by root cause:

| Root cause | Controlled remediation | What NOT to do |
| --- | --- | --- |
| Agent offline | Restore service/host/network, verify in sandbox | Reuse someone else's token or weaken security policy. |
| Label mismatch | Fix routing/runner registration per permissions | Remove security labels arbitrarily. |
| Pool saturation | Optimize steps/stagger schedules/add measured capacity | Kill all runs or add instances without enough RAM. |
| Disk full | Investigate and clean per approved runbook | Run `docker system prune -a --volumes` recklessly on shared hosts. |
| OOM | Measure peak RAM, tune concurrency/limits | Hide failures behind infinite retries. |
| Test failure | Fix code, test data, dependencies | Disable required tests/merge checks. |
| External service error | Isolate downtime/timeouts and apply bounded retries | Add runners when the bottleneck is an external API. |

### 14.8. Step 8 — Post-Incident Review

Document:

1. Incident start/end times in UTC.
2. Affected repositories/PRs/runner pools.
3. Evidence-backed root cause (not guesswork).
4. Actions taken, approvers, and config/host changes.
5. Before/after metrics: p95 queue, step duration, oldest age, OOM count.
6. Proof that PRs rebuilt cleanly on the current SHA and merge checks passed.
7. Preventive actions with owners and review dates.

Never declare an incident resolved merely because **one runner came online** while required jobs remain pending.

## 15. Lab Exercise: Read-Only Monitoring of a Sandbox Runner

**Lab prerequisites:** A Bitbucket Cloud sandbox repository `devops-lab/runner-practice` with Pipelines enabled. You may use two simulated runners or observe instructor-provided runners. Learners are **not required** to register new runners, run admin commands, edit firewalls, or generate heavy stress loads on shared hosts.

### Part A — Reading YAML and Labels

Instructor provides:

```yaml
image: alpine:3.20

pipelines:
  custom:
    runner-observation:
      - step:
          name: Sandbox observation
          runs-on:
            - self.hosted
            - linux
            - training
          script:
            - echo "Sandbox runner exercise"
            - echo "Commit is $BITBUCKET_COMMIT"
```

1. Identify the custom pipeline name.
2. Record the step's exact labels.
3. Find in the runner inventory which runners hold **all three labels**.
4. Count online, busy, and idle runners (if shown).
5. If no matching runner exists, explain why the step cannot start immediately.
6. Only with instructor permission, run the custom pipeline and view logs; run no stress tests.

### Part B — Observing a Run

1. Open the sandbox's Pipelines history.
2. Pick a run and record build number, UUID, branch, and SHA.
3. Record trigger type and steps inside the run.
4. Record each step's status and start/end times if available.
5. Identify which steps are running, failed, pending, or awaiting manual action.
6. When only run creation/completion timestamps exist, **do not treat that span as step-level queue wait**.
7. Open authorized logs, record runtime signals (script exit, image pull, OOM...), **redacting secrets**.

### Part C — Collecting Read-Only Host Metrics

On the lab-designated Linux host, run:

```bash
date -u
uptime
free -h
df -h
df -i
docker stats --no-stream
docker system df
```

Without SSH/host access, use **instructor-provided metric snapshots** and label data as simulated. Never guess host RAM from a `Successful` build status.

### Part D — Manual Calculation of Queue and Throughput

Instructor provides the eight-step table from the **Section 13 case study**. Learners:

1. Compute queue wait = start − eligible for each step.
2. Compute duration = finish − start.
3. Compute p50/p95 using a consistent percentile rule.
4. Explain why pending steps grew even with spare host CPU.
5. Recompute with three adequately provisioned runner instances.
6. State the risks of adding instances without adding host RAM.

### Part E — Diagnosing a Simulated Incident

Given:

```text
09:00 - 4 QA steps eligible, labels: self.hosted, linux, qa
09:05 - 4 steps still pending
Pool QA: 2 registered runners, both OFFLINE
Pool General: 6 runners ONLINE/IDLE, labels: self.hosted, linux
QA Host: CPU 8%, 11 GiB RAM free, agent disconnected
```

Learners answer:

- Is this **CPU saturation**?
- Why did the 6 idle general runners not pick up the QA steps?
- What evidence shows the immediate cause is **offline/label mismatch**?
- Who is authorized to recover the runner?
- After the agent returns online, which step/run verifies recovery?
- Why should you not strip the `qa` label as a bypass?

### Part F — Writing an Improvement Proposal

Draft a one-page-max plan covering:

- Symptoms and impact on pull requests/merge checks.
- Metrics and data sources used.
- Root cause breakdown and unverified items.
- One minimal-change preferred fix.
- Security risks, costs, and required approvers.
- Before/after measurement plan.
- Rollback/recovery plan if improvement fails.

### Acceptance Criteria

| Criterion | Passing evidence |
| --- | --- |
| **States** | Distinguishes eligible queue, running, manual wait, and dependency wait. |
| **Labels** | Accurately counts matching/online/busy runners per `runs-on`. |
| **Concurrency** | Understands workspace, runner instance, and host resource limits. |
| **Metrics** | Computes queue wait, duration, p50/p95, and flags estimated data. |
| **Observation** | Records run ID/SHA, step status, logs, and timestamped host metrics. |
| **Failure classification** | Never confuses OOM/CPU with wrong labels, offline runners, or test failures. |
| **Security** | Shares no secrets; never bypasses security labels or admin controls. |
| **Improvement** | Evidence-based proposal with owner and re-measurement plan. |
| **Integrity** | Clearly marks simulated or unobserved data instead of fabricating real results. |

## 16. Checklist for Runner Operators

### 16.1. Before Scaling Capacity

- [ ] Identified exact repository, PR, commit SHA, and waiting step?
- [ ] Is the step truly **eligible** or awaiting manual approval/dependency?
- [ ] Inventory of runners by **scope, type, labels** available?
- [ ] How many matching runners are online/busy/idle at observation time?
- [ ] Which runners are offline, disconnected, or disabled?
- [ ] Does workspace still have entitlement/quota/concurrency under current plan?
- [ ] Do host metrics show **peak** CPU/RAM/disk/network for the same window?
- [ ] Are there Docker/agent errors, OOMs, disk full, or external service outages?
- [ ] Are duplicate runs happening from push + schedule, webhook retries, or repeated manual reruns?
- [ ] Checked whether adding parallel steps actually cuts wall-clock time?
- [ ] If adding a runner instance, do real host capacity and quotas exist?
- [ ] Are owner, approval, and rollback plan ready for the capacity change?

### 16.2. Monitoring Schedules and Peak Hours

- [ ] Baseline p50/p95 eligible queue wait established per pool/workload type?
- [ ] Dashboards separate pipeline runs from **steps**?
- [ ] Metrics `pending count` and `oldest queued age` tracked?
- [ ] **Scheduled/manual/PR/push triggers** tracked separately in load analysis?
- [ ] UTC, timestamp sources, and queue eligibility methodology documented?
- [ ] Missing or estimated data clearly flagged?
- [ ] Alerts configured when matching pool goes offline or queue breaches SLO?
- [ ] Alerts carry owners and runbooks without noisy spam?
- [ ] Plan in place for multi-hour overlapping schedules?
- [ ] Test flakiness and external network faults separated from runner errors?

### 16.3. Handling an Incident

- [ ] Never bypass branch restrictions, reviewers, or merge checks to skip CI?
- [ ] Never allow untrusted fork code onto secure runners?
- [ ] Never broaden token/SSH/firewall rights just to clear one pending job?
- [ ] Never delete Docker images/volumes or artifacts on shared hosts without approval?
- [ ] Never paste secrets/PII/raw runtime envs into tickets or dashboards?
- [ ] Captured snapshot of run/runner/host metrics before changing anything?
- [ ] Remediation targets exact root cause (labels, offline, quota, OOM, script)?
- [ ] Observed an **actual step completing** after recovery?
- [ ] Post-fix PR/build status tied to **current SHA**, not a stale run?
- [ ] Documented root cause, before/after metrics, and prevention owner?

## 17. Self-Check Questions

**1. How do a runner and a pipeline step differ?**  
A step is the CI unit of work to execute; a runner is the eligible agent/runtime that receives and runs steps—not a one-to-one fixed assignment per repository.

**2. Can one runner instance execute infinite steps simultaneously?**  
No. For planning purposes, one instance processes one step at a time; concurrent steps require additional matching instances and sufficient host resources.

**3. Why does the count of registered runners not equal available slots?**  
Because some runners may be offline, disabled, busy, in the wrong scope/type/labels, or limited by host/workspace capacity.

**4. Does `runs-on` match any one label or all labels?**  
A step requires a runner carrying **all** requested labels for the matching runtime type.

**5. If general runners sit idle while a `qa`-labeled step stays pending, what should you check?**  
Check whether general runners hold `qa`, and verify scope/type—never strip sensitive labels.

**6. Does `Pending` always mean insufficient CPU/RAM?**  
No. Runners may be offline, labels mismatched, slots/quotas exhausted, runtime provisioning, or the pipeline in another wait state.

**7. Is pipeline `created` to `completed` duration equal to queue wait?**  
No. It includes execution time, manual waits, and dependencies; true queue wait measures **step eligible → step started**.

**8. Does a 40-minute manual step wait reflect poor queue capacity?**  
No; exclude those 40 minutes from runner allocation wait, as it represents human/process wait time.

**9. Does 100% runner utilization prove 100% CPU?**  
No. Busy runners could be waiting on network or I/O while host CPU remains low.

**10. How can a step hit OOM while the host still has free RAM?**  
Steps/containers have **their own memory limits**, or peak usage and cgroup/runtime caps differ from total host RAM.

**11. Does putting three steps inside `parallel` guarantee they run simultaneously?**  
No. Sufficient runner slots, workspace capacity, and CPU/RAM/disk/network are required.

**12. How do you measure p95 queue wait?**  
Collect eligible → started durations for matching steps, apply a consistent percentile method, exclude manual waits, and record sources/timestamps.

**13. Why not count `commits` or PR IDs instead of pending steps?**  
One commit/PR can trigger multiple runs and parallel steps; Git objects do not map 1:1 to runner step demand.

**14. When a matching pool has 0 online runners, what should you check first?**  
Registration/scope, agent status, host/network/TLS/Docker, and labels—not increasing YAML parallelism.

**15. When matching runners are busy yet host CPU/RAM has headroom, what is worth testing?**  
After verifying workspace quotas, trial adding a runner instance per guide and re-measure; never assume success prior to canary testing.

**16. Why can adding four instances on a 16 GiB host slow CI down?**  
Workloads share RAM/CPU/disk, causing swapping, OOMs, or I/O saturation despite extra slots.

**17. Which API lists pipeline runs and steps?**  
Cloud REST `GET /2.0/repositories/{workspace}/{repo_slug}/pipelines` and each `pipeline_uuid`'s steps endpoint, under appropriate read rights.

**18. Does the Pipelines API provide runner host CPU/RAM automatically?**  
Do not assume so; host/container metrics normally come from OS monitoring correlated with run metadata.

**19. Why must a read-only collector validate `next` URLs?**  
To avoid sending Bearer tokens during pagination/redirects to untrusted hosts; restrict strictly to the expected API host/path.

**20. When a step fails on a unit test assertion, is raising RAM the default fix?**  
No. Read logs and fix test/code/data; investigate RAM only when evidence points there.

**21. Why can an hourly schedule inflate PR backlogs even with no new pushes?**  
Schedules keep creating runs over time and contend for slots/CPU with PR jobs; review peak timing and load.

**22. Why avoid running `docker system prune -a --volumes` to fix disk full immediately?**  
It can destroy images, caches, and volumes needed by sibling workloads; follow runbooks, backups/impact checks, and approvals.

**23. If a pipeline reports Successful, are merge checks and reviewer approvals guaranteed met?**  
No. Inspect the **current PR revision**, required checks, review statuses, and branch restrictions.

**24. Does a runner returning Online mean the incident is over?**  
Not yet. Observe a matching step get scheduled, run, produce valid results, and watch the backlog drop.

**25. Why not use a shared admin token to monitor every runner?**  
Collectors only need read scope; admin tokens enlarge blast radius and secret exposure, violating least privilege.

**26. When must you consider adding hosts rather than just runner instances?**  
When host CPU/RAM/disk/network are saturated, peaks are high, or concurrent tests trigger OOMs—adding instances on the same host can backfire.

**27. In the eight-step case study table, what is the nearest-rank p95 queue wait?**  
**18 minutes** with two assumed runners; **12 minutes** in the three-runner trial under the same assumptions.

**28. When data is insufficient to separate queue wait from dependency wait, what should you report?**  
Report **cannot measure accurately** or provide an explicit estimate and method—never claim queue SLO compliance from improper intervals.

## References

1. [Runners — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/runners/) — Overview of self-hosted runners, runtime types, registration/scopes, and operation.
2. [Runners troubleshooting — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/) — Diagnosing offline runners, connection errors, labels, Docker, and queuing.
3. [Bitbucket Pipelines configuration reference — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/) — `runs-on`, `parallel`, `step`, runtimes, services, and config limits.
4. [Step options — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — Step execution conditions, manual triggers, artifacts, timeouts, and resource options.
5. [View your pipeline — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/) — Pipelines history, statuses, logs, test results, and run details.
6. [Bitbucket Cloud REST API — Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/) — APIs for reading pipeline runs/steps/logs and related actions.
7. [Pipeline start conditions — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/) — `default`, `branches`, `pull-requests`, `custom`, and trigger rules.
8. [Scheduled and manually triggered pipelines — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/) — Manual, custom, and scheduled runs; time-based load scenarios.
9. [Variables and secrets — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — Variable management, secret scopes, and CI data risk control.
10. [Suggest or require checks before a merge — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Merge checks when builds are pending/failed and ties to code review.

## Summary

Monitoring Bitbucket Pipelines Runners means looking at the **exact layer causing issues**. A `Pending` step may be waiting for **a runner with matching labels and a free slot**, constrained at the **workspace** level, starved for **host capacity**, or simply awaiting a **prior step/manual approval**. Separate **queue wait** from **execution time**, track **matching/online/busy runners**, backlogs, p95s, CPU/RAM/disk/network, and agent health. Bitbucket UI/API exposes pipeline/step/run data; host monitoring reveals physical resource health. When backlogs rise, **verify scope/labels and online status first**, measure quotas and resources, and only then adjust schedules, parallelism, or runners/hosts. Every optimization must preserve **code reviews, merge checks, secrets, runner trust boundaries, and commit SHAs**—never drop mandatory checks just to shorten queues. Evidence-driven measurement, alerting, and post-incident review help DevOps teams collaborating on Bitbucket **cut CI wait times while staying secure and auditable**.
