# Patch Automation and Post-Maintenance Verification on Alibaba Cloud

## 1. Objectives and context

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud across VPC, ECS, OSS, databases, containers, serverless, security, monitoring, and cost control. Part of the **Operations and Change Management** chapter, this lesson focuses on **automating patching** and proving that applications remain operational after maintenance.

After this lesson, learners can:

1. Distinguish patch scanning, patch installation, rebooting, post-verification, and closing an approved change.
2. Design an ECS maintenance rollout incorporating inventory, baselines, canaries, bounded concurrency, stop-on-failure, and recovery plans.
3. Combine **CloudOps Orchestration Service (OOS)** and **ECS Cloud Assistant** to execute and track jobs.
4. Write safe inspection commands for Linux and Windows ECS to evaluate host state, kernel, services, and application connectivity.
5. Use **ALB/SLB, CloudMonitor, SLS, and ActionTrail** to verify service health and store audit evidence.
6. Distinguish ECS OS patching from ACK, RDS, and SAE maintenance; identify which infrastructure layers users are permitted to manage.
7. Execute a two-ECS canary lab and sign off using traceable results.

**Core principle:** a package update command exiting with code 0 does not prove maintenance succeeded. You must verify running versions, pending reboot status, service health, live traffic, and SLOs.

## 2. Why change management matters

Suppose the Spring Boot application `orders-api` runs on two ECS instances behind an Application Load Balancer (ALB). A kernel patch requires a reboot. If updates and reboots run simultaneously on both ECS instances, the system loses all backends. If the first host updates successfully yet traffic shifts to the second before verifying readiness, requests still fail.

A reliable maintenance run must answer:

- **What is patched?** Which packages or vulnerabilities belong to the approved baseline?
- **Where is it patched?** Which account, region, resource group, instance IDs, and environment?
- **When?** Which maintenance window, expected duration, and disruption budget?
- **Who is accountable?** Owner, approver, and incident on-call team?
- **Can we recover?** Snapshots, images, backups, failover, or rebuild plans?
- **Did it pass?** Compliance, kernel version, readiness, synthetic transactions, and service metrics.

| Concept | Meaning |
| --- | --- |
| Patch inventory | List of instances, OS, packages, versions, and application relationships |
| Patch baseline | Rules selecting which patches are approved for installation |
| Patch scan | Checks for missing patches; normally installs nothing |
| Patch install | Applies updates matching the baseline |
| Maintenance window | Approved time slot with active monitoring |
| Canary | One or a few representative hosts patched first |
| Batch / wave | Group of hosts patched in a single stage |
| Post-maintenance verification | Checks OS, application, live traffic, and business impact |
| Rollback / recovery | Restoring serving state or executing a controlled forward-fix |
| Evidence | Execution traces, package lists, metrics, approvals, and sign-off |

Kernel updates can place new packages on disk while the host still runs the old kernel until rebooted. Some patches skip reboots yet require service restarts to load updated libraries. Workflows must therefore tie reboot decisions to patch release notes and runtime checks.

## 3. Automation architecture on Alibaba Cloud

**CloudOps Orchestration Service (OOS)** orchestrates workflows and schedules; **Cloud Assistant** executes commands inside ECS via an agent without opening direct SSH. **RAM** restricts orchestration and API permissions. **CloudMonitor** provides metrics/alarms, **SLS** centralizes logs, and **ActionTrail** audits API/console actions.

~~~mermaid
flowchart TD
    A["Change ticket and approval"] --> B["OOS: ECS list, baseline, schedule"]
    B --> C["Preflight: scope, health, backup"]
    C --> D["Canary / Batch 1"]
    D --> E["Cloud Assistant: scan, patch, reboot if needed"]
    E --> F["Post-check host, app, ALB"]
    F --> G{"Health and SLO met?"}
    G -->|Yes| H["Next batch"]
    G -->|No| I["STOP: alert and recover"]
    H --> J["Reconcile compliance and finish"]
    J --> K["Evidence: OOS, SLS, CloudMonitor, ActionTrail"]
~~~

### 3.1. Role of each service

| Service | Purpose | Limits to remember |
| --- | --- | --- |
| ECS | Target hosts to patch and reboot | May hold stateful data or critical services |
| OOS | Templates, executions, schedules, and workflow gates; Patch Manager where OS/config supported | Verify template/action and OS support per version |
| Cloud Assistant | Runs Shell/PowerShell commands, returns stdout, exit code, and invocation status | Agent must be online; API submission does not mean command finished |
| ECS Snapshot / Image | Creates recovery points or golden host templates | Snapshots alone do not guarantee application consistency |
| ALB/SLB | Stops new requests, drains connections, checks health, restores traffic | Requires sufficient remaining backends to absorb load |
| CloudMonitor | CPU, disk, alarms, post-maintenance telemetry | Host metrics alone do not prove business success |
| SLS | Application, system, and error logs | Must avoid logging secrets |
| ActionTrail | Audits who called APIs to run commands, reboot, or edit configs | Does not replace Cloud Assistant stdout |
| RAM | OOS execution role and target-scoping policies | RAM permissions do not replace OS root privileges |

OOS console screens, template schemas, and Patch Manager features vary across regions, ECS types, and OS distributions. Verify the official support matrix before scheduling broad rollouts.

### 3.2. Two practical implementation patterns

**Using OOS Patch Manager/built-in capabilities:** when the OS is supported, select instance groups, baseline, scan/install mode, and schedule. Verify compliance calculation rules and reboot behavior for your chosen configuration.

**Using custom OOS orchestration:** build a workflow chaining preflight, snapshots, draining, Cloud Assistant patching, conditional reboots, waiting for host/agent recovery, post-checks, and stop-on-failure. Ideal when `orders-api` requires custom smoke tests and metric gates.

APIs like `RunCommand` or `InvokeCommand` create asynchronous invocations; poll for final status, exit codes, and per-instance timeouts. Never treat an HTTP 200 API response as patching success.

## 4. Scoping and minimizing blast radius

### 4.1. Inventory is a prerequisite

Example pre-patching host list:

| Instance | Environment | OS | Role | AZ | Check method |
| --- | --- | --- | --- | --- | --- |
| `i-lab-dev-01` | dev | Alibaba Cloud Linux 3 | orders-api | A | systemd + HTTP readiness |
| `i-lab-stg-01` | staging | Ubuntu | orders-api | B | application smoke test |
| `i-prod-app-a` | prod | Alibaba Cloud Linux | orders-api | A | ALB + SLO |
| `i-prod-app-b` | prod | Alibaba Cloud Linux | orders-api | B | ALB + SLO |
| `i-prod-db-local` | prod | Windows/Linux | Self-managed DB | A | Consistent backup + replication |

All IDs are illustrative. Never target instances using a vague tag like `Team=App`; verify account, region, IDs, tags, owners, and roles before execution. When targeting dynamic tag selectors, freeze the **resolved instance ID list at start time** so newly tagged hosts are not patched unexpectedly.

### 4.2. Concurrency limits

- **Dev:** higher automation is fine, yet stay strictly isolated from staging/prod.
- **Staging:** patch before prod and verify package/runtime compatibility.
- **Prod stateless:** canary one host, then small batches spread across AZs where possible.
- **Prod stateful or quorum clusters:** sequence dictated by service owner; requires specialized backups, failover, PDBs, and quorum checks.
- **Single ECS:** rebooting guarantees downtime unless an extra replica is provisioned and traffic shifted first.

Stateful services on ECS demand dedicated assessment—for example, self-managed PostgreSQL with replication differs from stateless APIs where hosts are interchangeable. Never derive max concurrency from host count alone; check **remaining capacity while a host is out of rotation**.

### 4.3. RAM and identity separation

Separate roles:

1. Change creators/approvers inspect scope and gates.
2. The OOS execution role runs workflows and allowed cloud calls only on permitted ECS targets.
3. Evidence viewers hold read-only access to OOS/Cloud Assistant/logs.
4. Runtime application roles call RDS/OSS/KMS solely for application functions.

Never use root/owner AccessKeys for automation, and never embed secrets inside scripts or CLI flags. Exact required IAM actions depend on templates, role assumption setup, and target services; validate policies against real deployments.

## 5. Preflight and contingency safeguards

Before installing any package:

1. Confirm **change ID**, approval, account/region, and target IDs against the locked list.
2. Verify OS/architecture/package manager, Cloud Assistant Agent health, and execution permissions.
3. Check healthy target counts, CPU, memory, disk, inodes, `/boot`, log space, and repository reachability.
4. Confirm no concurrent update process holds a package manager lock; never blindly delete lock files.
5. Scan/dry-run patches and flag packages touching the kernel, `glibc`, OpenSSL, Java runtime, or network drivers.
6. Create snapshots/images or verify recovery options and wait for backups to finish.
7. Capture application baseline health and pre-maintenance SLOs.
8. Lock timeouts, max retries, batch size, stop-on-failure rules, and on-call contacts.

Sample change record:

~~~text
Change: CHG-EXAMPLE-2026-004
Target: prod / ap-southeast-1 / orders-api ECS list
Patch baseline: security-reviewed
Window: 2026-12-01 01:00-03:00 Asia/Ho_Chi_Minh (illustrative)
Canary: i-prod-app-a
Max concurrency: 1
Expected reboot: per patch requirements
Recovery point: completed snapshot/image ID
Gates: OS, readiness, smoke, ALB healthy, SLO
Abort: reboot timeout, patch failure, rising 5xx, or business errors
Owner: Platform On-call
Approval: Release manager
Evidence: OOS execution ID, invocation IDs, logs, and metrics
~~~

Windows and IDs above are illustrative, not real schedules. Never store passwords or tokens inside tickets.

## 6. Structuring an OOS workflow with verifiable steps

Generalized workflow:

~~~yaml
# ILLUSTRATIVE PSEUDOCODE: NOT A RUNNABLE OOS TEMPLATE YAML
input:
  changeId: CHG-EXAMPLE-2026-004
  approvedInstanceIds: [i-prod-app-a, i-prod-app-b]
  region: ap-southeast-1
  maxConcurrency: 1
  stopOnFailure: true
steps:
  - verifyApprovalAndScope
  - collectBaselineAndScan
  - verifyRecoveryPoint
  - forEachInstance:
      - drainTraffic
      - installApprovedPatches
      - rebootIfRequired
      - waitForInstanceAndAgent
      - checkOSAndPackages
      - checkApplicationReadiness
      - restoreTraffic
      - verifySloGate
  - writeEvidenceReport
~~~

**This is a logical model**, not official OOS action names or syntax. In practice, select real OOS templates/actions for your version and configure inputs/outputs, RAM permissions, concurrency caps, and error handling.

Specify:

- **Per-step timeouts:** scanning, downloading, installing, rebooting, readiness waits, and metric evaluation.
- **Bounded retries:** apply to transient network glitches; never blindly retry package installs or reboots.
- **Idempotency:** re-running checks must not alter data or trigger unnecessary reboots.
- **Stop-on-failure:** halt subsequent batches if the canary fails any gate.
- **Evidence:** every step records status, timestamps, targets, and secret-free outputs.
- **Selective rollback:** never restore snapshots or downgrade OS kernels blindly before identifying the fault.

## 7. Linux ECS: scanning and evaluating patches

### 7.1. Pre-change OS and health check

Example **read-only** Shell script:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail
echo "`= identity and OS `="
hostname
date -Is
cat /etc/os-release
uname -r

echo "`= capacity `="
df -h /
df -h /boot 2>/dev/null || true
df -i /
free -h

echo "`= application service `="
systemctl is-active --quiet orders-api

echo "`= readiness `="
curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:8080/actuator/health/readiness >/dev/null

echo "PREFLIGHT=PASS"
~~~

Assumes Spring Boot Actuator readiness is enabled at that URL. Adjust service names and health endpoints to match your environment. If health endpoints require authentication, use short-lived credentials instead of hardcoded tokens.

### 7.2. Package managers and exit codes

| Operating system | Commands to inspect updates | Notes |
| --- | --- | --- |
| Alibaba Cloud Linux 3 / modern RHEL-like | `dnf check-update`; `dnf updateinfo list security` | Depends on advisory metadata in repos |
| Legacy RHEL/CentOS/Alibaba Cloud Linux | `yum check-update` | Support and advisory coverage vary by OS |
| Ubuntu/Debian | `apt list --upgradable`; `apt-get -s upgrade` | Upgrade commands may include non-security updates |

Ubuntu/Debian inspection example:

~~~bash
sudo apt-get update
sudo apt-get -s upgrade
apt list --upgradable
# Run only after approval:
# sudo apt-get upgrade
~~~

RPM-family inspection example:

~~~bash
# check-update may exit 100 when updates ARE available.
sudo dnf check-update || test "$?" -eq 100
sudo dnf updateinfo list security || true
sudo dnf upgrade --security --assumeno
# Install only if baseline/repo permits:
# sudo dnf upgrade --security -y
~~~

Never treat `apt-get upgrade` as "security-only" unless repositories and pinning are explicitly configured for that behavior. Never mask real install failures with `|| true`. Scripts must separate scan exit codes from actual package installation errors.

### 7.3. Conditional reboots

Some updated packages do not take full effect until the host reboots or services restart. Example:

~~~bash
# Ubuntu creates a marker file when a reboot is required.
if test -f /var/run/reboot-required; then
  echo "reboot-required"
fi

# Some RPM systems provide needs-restarting if helper packages are installed.
if command -v needs-restarting >/dev/null 2>&1; then
  needs-restarting -r || true
fi

echo "current kernel: $(uname -r)"
echo "boot id: $(cat /proc/sys/kernel/random/boot_id)"
~~~

Markers/commands are **advisory signals**; verify exact patch requirements. Production workflows must interpret `needs-restarting` exit codes per OS documentation instead of treating all non-zero exits identically.

Before rebooting, remove the host from the ALB server group or trigger supported traffic draining, waiting for in-flight requests to complete within policy. Afterward, wait for **instance running, agent online, target kernel active, service Ready, and ALB target healthy**.
## 8. Windows ECS: pre- and post-maintenance checks

Windows Server handles Windows Update, patch catalogs, cumulative updates, and pending-reboot flags differently from Linux. Never assume every Windows ECS includes the `Install-WindowsUpdate` PowerShell cmdlet, which typically comes from third-party modules like `PSWindowsUpdate`. Prefer Patch Manager or native Windows Update management tools and verify OS compatibility.

Example **read-only** script run via Cloud Assistant with appropriate privileges:

~~~powershell
$ErrorActionPreference = 'Stop'

Write-Output '`= OS `='
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, BuildNumber, LastBootUpTime

Write-Output '`= recent hotfixes `='
Get-HotFix | Sort-Object InstalledOn -Descending |
  Select-Object -First 15 HotFixID, Description, InstalledOn

Write-Output '`= service `='
Get-Service -Name 'OrdersApi' |
  Select-Object Name, Status, StartType

Write-Output '`= readiness `='
$response = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8080/actuator/health/readiness' -TimeoutSec 5
if ($response.StatusCode -ne 200) {
  throw 'App readiness failed'
}
Write-Output 'POSTCHECK_APP=PASS'
~~~

`OrdersApi` and the readiness URL are examples; substitute real app names. `Get-HotFix` does not always list every Windows update type, so confirm compliance using authoritative data from your OS and chosen patch tool.

Inspect system events around reboot time:

~~~powershell
$since = (Get-Date).AddHours(-3)
Get-WinEvent -FilterHashtable @{
  LogName = 'System'
  StartTime = $since
  Level = 2, 3
} -MaxEvents 40 |
  Select-Object TimeCreated, Id, ProviderName, LevelDisplayName, Message
~~~

Retain only necessary records and strip sensitive content. When Windows patching requires a reboot, confirm `LastBootUpTime` changed and verify services once the agent reconnects.

## 9. Multi-layer post-maintenance verification

Run checks **after installing patches and completing any required reboot**. Checking only whether ECS is running or `systemctl` reports active is insufficient.

### 9.1. Host layer

- ECS is in serving state, Cloud Assistant Agent is online, and update tasks completed.
- OS/kernel/build and target packages match expected versions; no unresolved pending reboot remains.
- Disk, inodes, memory, and filesystems are healthy; zero kernel panics, OOMs, or disk errors.
- DNS, routes, time sync, and connectivity to required endpoints function properly.
- No lingering package locks, half-installed updates, or disabled core services.

On Linux, compare `/proc/sys/kernel/random/boot_id` before and after to prove a reboot actually occurred. Yet a successful reboot still does not prove the application serves users.

### 9.2. Application and dependency layer

- Process is running, listening ports are bound, and logs show no new exceptions.
- Readiness endpoints pass; startup/liveness probes do not trigger restart loops.
- Connections to RDS/Redis/OSS and internal APIs succeed using valid runtime identities.
- If patches updated TLS/OpenSSL/JDK or drivers, verify TLS handshakes and DB connectivity.
- Run read-only or test-data smoke tests without causing side effects in production.

Minimal Linux post-check example:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

systemctl is-active --quiet orders-api
curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:8080/actuator/health/readiness >/dev/null
curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:8080/version >/dev/null

echo "POSTCHECK=PASS"
~~~

The `/version` endpoint must exist on the application or be replaced with an equivalent smoke check. Never print responses that could expose sensitive metadata. OOS/Cloud Assistant steps must verify the entire script's exit code rather than merely confirming command dispatch.

### 9.3. Traffic and business layer

Once the host passes readiness:

1. Re-register the target with ALB/SLB according to server group and service drain rules.
2. Wait for the load balancer to mark the backend healthy.
3. Send requests through **real user ingress paths**, covering routing, TLS, and authentication.
4. Compare 5xx, timeouts, p95 latency, error logs, and RDS connections against baseline.
5. Observe across a sufficient sample window before releasing the next batch.

| Signal | How to check | Meaning |
| --- | --- | --- |
| System/Instance health | ECS monitor, Cloud Assistant | Host and agent operational |
| App readiness | Internal HTTP probe | App ready to handle traffic |
| ALB target health | Server group + monitor | Backend receiving valid traffic |
| HTTP error rate | ALB/SLS/ARMS | User-facing impact |
| p95 latency | Monitoring with enough samples | Post-patch processing speed |
| DB connection failures | Application logs/metrics | Backend dependencies intact |
| Package/kernel version | OS inventory | Patch genuinely active |
| Compliance | Post-install patch scan | Baseline adherence |

Never require an unrealistic "strictly 0 errors" gate if normal baseline traffic has background noise. SLO gates need defined measurement windows, minimum sample floors, and owner sign-off.

## 10. Canary and batch maintenance

With two ECS hosts A/B in separate AZs behind ALB:

~~~mermaid
sequenceDiagram
    participant W as OOS workflow
    participant L as ALB
    participant A as ECS A
    participant B as ECS B
    participant M as Monitoring
    W->>M: Read baseline, verify enough healthy targets
    W->>L: Drain ECS A
    W->>A: Backup/scan/install/reboot if needed
    A-->>W: OS and readiness PASS
    W->>L: Restore ECS A to traffic
    W->>M: Observe ALB and SLO
    alt Canary passes
        M-->>W: GO
        W->>L: Drain ECS B
        W->>B: Patch + reboot + postcheck
        B-->>W: PASS
        W->>L: Restore ECS B to traffic
    else Canary fails
        M-->>W: NO-GO
        W->>W: Stop, preserve evidence, and alert
    end
~~~

Rules:

- Never drain A if B is unhealthy or lacks capacity for full load.
- Never reboot B until A genuinely returns healthy and completes its observation window.
- Never auto-retry a reboot on timeout while the host may still be booting.
- Never treat `HTTP 200` on localhost as a substitute for checks routed through ALB.
- Size batches to the architecture; quorum-based systems must preserve quorum rather than following generic percentages.
- If only one ECS exists, arrange approved downtime or add a standby replica before patching.

### 10.1. GO/NO-GO gates

| Condition | GO | NO-GO |
| --- | --- | --- |
| Packages | Target packages at expected versions | Install error or missing patches |
| Reboot | Rebooted if required, OS healthy | Boot failure or unresolved pending reboot |
| Service | Systemd/Windows Service + readiness PASS | Service failure or health timeout |
| Traffic | ALB healthy, adequate capacity | Unhealthy target or capacity shortfall |
| SLO | Errors and latency within thresholds | Metrics degraded past thresholds |
| Recovery | Valid recovery path available | No suitable recovery path |

Decisions must be backed by recorded evidence; never relax thresholds mid-maintenance merely to force a PASS.
## 11. Rollback, recovery, and critical limitations

**Rolling back an OS is not like rolling back a JAR or container image.** There is no universal undo button for every OS patch.

| Change | Possible recovery option | Risk |
| --- | --- | --- |
| App package | Redeploy prior artifact | Compatibility with updated OS and live data |
| Linux package | Downgrade to older version if repo supports it | Dependencies and post-install scripts may be irreversible |
| Linux kernel | Boot older tested kernel or restore image | Kernel modules, drivers, bootloader issues |
| Windows cumulative update | Uninstall update if Windows permits | Many updates cannot cleanly uninstall or require long reboots |
| ECS OS disk | Restore snapshot/image, replace instance | Loss of post-snapshot writes; changed IP/identity |
| Stateless ECS | Replace host from tested golden image via IaC/Auto Scaling | Capacity/quota limits, runtime config, warm-up |
| Stateful data | Rehearsed backup/restore procedure | RPO/RTO and data consistency |

**Snapshots are recovery points**, not guarantees of zero data loss. On continuously written data disks or self-managed databases, crash-consistent snapshots may lack application consistency. Define RPO/RTO, consistent backups, and concrete restore runbooks.

When a canary fails, halt remaining batches, keep the bad host out of rotation if spare capacity allows, collect logs, and diagnose first. Only then choose between restore, reimage, package rollback, or **forward-fix**. Never restore snapshots over live writes or force-downgrade kernels over a single probe timeout.

### 11.1. Conditions requiring immediate stop

- Patch script exits incomplete or with failure codes.
- New kernel/packages installed, yet host fails to reboot within timeout.
- Full disk, filesystem corruption, or prolonged agent loss.
- Service crash, failed readiness, or rising RDS connection errors.
- ALB fails to restore healthy targets or HTTP 5xx/p95 breaches gates.
- Insufficient healthy replicas remain for the next batch.
- Actual target instance or account scope mismatches the change ticket.

Well-engineered automation must **fail safe**, clearly reporting what changed, what stayed untouched, and who handles next steps.

## 12. Monitoring, auditing, and compliance reporting

### 12.1. Evidence sources

| Source | Data to retain |
| --- | --- |
| Change ticket | Rationale, scope, approvers, schedule, and recovery plan |
| OOS | Template/version, execution ID, per-step statuses |
| Cloud Assistant | Command/invocation ID, targets, exit codes, timestamps, and errors |
| ECS inventory | Before/after OS/kernel/packages, reboot status, host health |
| Snapshot/Image | Recovery point ID, completion timestamp, restore test results |
| ALB | Backend target health and traffic performance |
| CloudMonitor | Alarms, CPU, memory, disk, latency |
| SLS/ARMS | Application logs, traces, HTTP 5xx, RDS connection errors |
| ActionTrail | API/console audit trail within recorded scope |
| Patch Manager | Scan/compliance reports where supported for host/OS |

ActionTrail **does not replace** stdout/stderr, package inventories, or application logs. Enforce proper read/write controls, retention, and encryption on reports, stripping secrets from script outputs.

Sample internal post-maintenance report:

~~~json
{
  "changeId": "CHG-EXAMPLE-2026-004",
  "region": "ap-southeast-1",
  "environment": "staging",
  "instanceId": "i-lab-stg-01",
  "oosExecutionId": "example-execution-id",
  "cloudAssistantStatus": "Finished",
  "patchScan": "PASS",
  "kernelChecked": true,
  "rebootPerformed": true,
  "osHealth": "PASS",
  "applicationReadiness": "PASS",
  "albTarget": "PASS",
  "sloGate": "PASS",
  "decision": "GO"
}
~~~

This is an **illustrative team-defined schema**, not native output from OOS or Cloud Assistant APIs.

### 12.2. Long-term metrics

- **Patch coverage:** share of inventoried ECS instances scanned and baselined on schedule.
- **Compliance rate:** percentage of hosts meeting baseline by OS type and risk tier.
- **Patch lead time:** elapsed time from approved patch availability to production rollout.
- **Change failure rate:** share of maintenance runs causing service degradation or recovery actions.
- **MTTR:** time to recover from maintenance-induced incidents.
- **Postcheck coverage:** share of hosts completing full OS, app, traffic, and SLO verification.
- **Evidence completeness:** share of changes holding approvals, executions, results, and sign-offs.

Hosts with unsupported patching, active exceptions, or pending reboots must carry distinct statuses—never count them as compliant.

## 13. Maintaining ACK, RDS, and SAE: shared responsibility boundaries

### 13.1. ACK

For **Container Service for Kubernetes (ACK)**:

- To update **worker node OS**, prefer ACK-supported node pool upgrades combining cordon/drain, PodDisruptionBudgets, spare capacity, and controlled rollouts.
- To update the **Kubernetes control plane**, use ACK's managed cluster upgrade feature.
- To patch **libraries inside containers**, update the base image, rebuild/push a new image, and roll out Deployments/GitOps. Patching the host kernel never updates libraries inside container images.
- For **stateful workloads**, protect persistent volumes, quorum, leader election, and Pod drain ordering.

Never run a bulk Cloud Assistant reboot across all ACK nodes bypassing node pool controls and PDBs.

### 13.2. ApsaraDB RDS

RDS is a managed database service. Manage maintenance windows, host/engine patch notices, backup/failover plans, and application retry logic per engine/edition. Post-maintenance, verify connections, queries, latency, replication health, and error logs. Never treat ECS scripts as RDS OS-patching tools.

### 13.3. SAE/serverless

**Serverless App Engine (SAE)** manages the underlying runtime host infrastructure. Engineering teams update supported artifacts/base images/runtimes and redeploy via pipelines while watching release strategies, health checks, and application metrics. You cannot run Cloud Assistant on managed platform hosts you do not own.

Decision rule: identify **who owns the layer being patched**, then select the corresponding service mechanism.

## 14. Common troubleshooting scenarios

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| OOS targets wrong host group | Loose tag/region/account filtering | Reconcile exact target IDs pre-execution; stop workflow |
| AccessDenied | RAM role lacks permissions or wrong trust policy | Check role, action/resource scope, and service permissions |
| Agent fails to run command | Cloud Assistant Agent offline or host/network fault | Inspect agent status, instance state, and invocation status |
| API succeeds yet packages unchanged | Didn't poll final output or script masked error | Inspect exit status, stderr, and package inventory |
| RPM scan exits 100 failing pipeline | `dnf check-update` uses code 100 to signal available updates | Handle scan exit codes explicitly |
| Update hangs | Package manager lock, repo/network issue, full disk | Inspect active processes; never delete locks recklessly |
| Service fails after reboot | Runtime/JDK/TLS/driver/credential change impact | Inspect system logs, app logs, dependencies, and smoke checks |
| Host pings yet ALB reports unhealthy | Port, health path, security group, or app not ready | Inspect ALB target health, routing, and readiness |
| Compliance PASS yet old kernel active | Pending reboot or bootloader missed new kernel | Verify `uname -r`, boot ID, and release notes |
| New host patched unexpectedly | Dynamic tags overlapping schedule | Freeze target IDs upfront and audit OOS schedules |
| Rollback loses data | Crash-inconsistent or stale snapshot | Use app-consistent backups, RPO/RTO, and restore plans |
| Entire pool reboots at once | Misconfigured max concurrency or overlapping jobs | Cap batch size, enforce locking, and enable stop-on-failure |

## 15. Hands-on exercise: two-ECS canary

### 15.1. Prerequisites

In a **lab account** containing zero production data, provision two Linux ECS instances running a demo app with a health endpoint, OOS/Cloud Assistant, least-privilege RAM roles, and monitoring dashboards. Optionally place an ALB in front to practice traffic draining/restoration. Prepare recovery points and lab budget/time bounds.

### 15.2. Steps

1. Record account/region/instance IDs, OS versions, package managers, Cloud Assistant Agent status, and roles for both ECS hosts.
2. Open a lab change ticket scoping a small approved patch set, naming ECS A as canary with `concurrency=1`.
3. Run the Section 7.1 preflight on both hosts; save baseline versions, disk usage, health, and metrics.
4. Capture snapshots/images or verify lab rebuild steps; record IDs and completed backup status.
5. Scan patches via Patch Manager (if supported) or a Cloud Assistant script; inspect dry-run results.
6. On ECS A, drain ALB traffic if present; install approved patches; record invocation/execution IDs.
7. Reboot if needed; verify active kernel/packages, boot ID, agent, `systemctl`, and readiness.
8. Restore ECS A to ALB and observe health, HTTP errors, and latency over the observation window.
9. If canary passes all gates, repeat on ECS B. If not, workflow must go NO-GO and **leave ECS B untouched**.
10. Simulate a failing check or nonexistent health endpoint to verify stop-on-failure without damaging the OS.
11. Gather full evidence, compare before/after states, and tear down lab resources per policy.

### 15.3. Acceptance criteria

| Criterion | Evidence |
| --- | --- |
| Controlled scope | Change ID, region, ECS ID list, approver |
| Preflight recorded | OS, disk, package manager, pre-maintenance health |
| Recovery ready | Snapshot/image or verified rebuild runbook |
| Canary before batch 2 | Execution timeline proving A completed before B started |
| Correct patches installed | Package inventory/compliance delta matches scope |
| Conditional reboot | Post-maintenance boot ID and kernel verification |
| Multi-layer post-check | OS, agent, service, readiness, and ALB/SLOs if applicable |
| Stop-on-failure | Fault injection prevents batch 2 from executing |
| Audit and security | Logs, invocations, and change records contain zero secrets |

## 16. Self-check questions

1. Why does receiving an invocation ID from Cloud Assistant not prove patches were installed?
2. Distinguish scan, install, and baseline in Patch Manager.
3. After a kernel upgrade, `uname -r` still prints the old version. What must you check?
4. An app runs two ECS instances behind an ALB. Why drain, post-check, and watch SLOs before patching the second host?
5. Why is `apt-get upgrade` not inherently security-only?
6. When ALB reports unhealthy yet `systemd` is active, where should you investigate?
7. Why does rolling back OS packages differ from restoring an application artifact?
8. When must you use ACK node pool or RDS maintenance mechanisms instead of ECS scripts?
9. If the canary fails because it cannot reach RDS, how should an automated workflow handle the next batch?
10. What evidence must a change report contain to close the ticket cleanly?

**Hints:** (1) Must poll invocation completion and check exit codes/packages. (2) Baseline defines eligible patches; scan detects gaps; install mutates the host. (3) Reboot may be pending or bootloader didn't boot the new kernel. (4) Avoid simultaneous backend outage and ensure live user traffic stays healthy. (5) Depends on repo/pinning and may upgrade non-security packages. (6) Health path, port, config, network, ALB, and dependencies. (7) Not every package downgrades cleanly, and snapshots risk data loss. (8) Whenever Alibaba Cloud manages that platform layer. (9) Stop, preserve evidence, alert, and halt subsequent patching. (10) Scope, approval, execution IDs, before/after versions, post-checks, SLOs, and recovery record.

## 17. Production operations checklist

- [ ] Inventory is current; every target has owner, environment, OS, and role.
- [ ] Patch baseline and window are approved with RAM and instance ID scope bounds.
- [ ] Preflight verifies Agent, package repos, disk, backups, and baseline health.
- [ ] Canary and batch model enforces bounded concurrency, timeouts, and stop-on-failure.
- [ ] ALB/SLB drain and restore verified with adequate spare capacity.
- [ ] Reboots run only when required with post-reboot OS/kernel/agent verification.
- [ ] Post-checks cover OS, app readiness, smoke tests, live traffic, and metrics/SLOs.
- [ ] GO/NO-GO approvers and incident responders are clearly assigned.
- [ ] Recovery plans and RPO/RTO are realistically evaluated, especially for stateful data.
- [ ] OOS/Cloud Assistant outputs, CloudMonitor/SLS telemetry, and change records are archived securely.
- [ ] ACK, RDS, and SAE maintenance uses each service's native ownership model.

## 18. References

Check supported features, editions, OS matrices, action templates, and quotas on the official documentation pages prior to execution. The links below serve as **service lookup entry points**, not substitutes for version-exact instance docs.

1. [Alibaba Cloud CloudOps Orchestration Service (OOS)](https://www.alibabacloud.com/help/en/oos/) — templates, executions, schedules, and patch management.
2. [Elastic Compute Service](https://www.alibabacloud.com/help/en/ecs/) — ECS operations, snapshots, reboots, and VMs.
3. [ECS Cloud Assistant](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-10) — running scripts, agents, and tracking outputs.
4. [ECS RunCommand API](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runcommand) — command dispatch, statuses, and limits.
5. [CloudMonitor](https://www.alibabacloud.com/help/en/cms/) — monitoring and alerting.
6. [Simple Log Service](https://www.alibabacloud.com/help/en/sls/) — operational logs and analysis.
7. [ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/) — cloud/API audit trails.
8. [Server Load Balancer / ALB](https://www.alibabacloud.com/help/en/slb/) — backend health and traffic routing.
9. [Container Service for Kubernetes](https://www.alibabacloud.com/help/en/ack/) — node pools, upgrades, and rolling maintenance.
10. [ApsaraDB RDS](https://www.alibabacloud.com/help/en/rds/) — maintenance windows and backup/restore.
11. [Serverless App Engine](https://www.alibabacloud.com/help/en/sae/) — application lifecycle management.
12. [Resource Access Management](https://www.alibabacloud.com/help/en/ram/) — account permissions and roles.
