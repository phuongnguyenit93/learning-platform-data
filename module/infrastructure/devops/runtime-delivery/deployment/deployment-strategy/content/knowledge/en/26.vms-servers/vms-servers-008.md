# Handling Unreachable Machines and Inconsistent Deployment States

> **Chapter:** VMs and Servers  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk; practice traffic shifting, health checking, release observation, data compatibility, and rollback on Kubernetes or cloud.

A virtual machine (VM) may show as `Running` in the cloud console or hypervisor yet still be unreachable over SSH/RDP. A server may respond to ping while its deployment agent has lost connectivity, the application is not receiving traffic, or it is running an old version. During a multi-machine release, some machines may update successfully, some may still be in progress, some may become unreachable, and others may report unknown status. Treating orchestrator status as complete runtime proof can cause operations to accidentally return a broken machine to the load balancer or re-run destructive operations on a live host.

This lesson explains how to triage failures layer by layer, gather out-of-band evidence, determine each machine's true state, and recover a fleet split across multiple versions. The workflow prioritizes scoping the blast radius, isolating untrusted machines, protecting data, and resuming rollouts only with clear health evidence.

After this lesson, learners can:

- Distinguish power/instance state, host health, guest OS, management agent, and application health.
- Diagnose unreachable machines across network, OS, agent, and application layers.
- Use console/serial console and cloud/hypervisor admin tools when SSH/RDP fails.
- Distinguish single-machine failures from subnet, zone, region, or control-plane outages.
- Determine which machines received the release, which are running, and which are unverified.
- Pause rollouts, drain or quarantine failing machines, and protect quorum/stateful workloads.
- Choose rollback, roll-forward, or rebuild based on evidence and compatibility.
- Reconcile desired/runtime state once machines reconnect.
- Build runbooks, telemetry, and incident drills for inconsistent fleets.

## 1. Distinguishing the State Layers of a Machine

No single signal suffices to declare a machine healthy. A VM can be running at the hypervisor layer while its guest OS is hung; the guest OS may run while the management agent stops sending heartbeats; the agent may connect fine while the application crashes. Inspect layers independently.

| Layer | Question to Answer | Example Evidence | What Cannot Be Concluded Yet |
|---|---|---|---|
| Cloud/control plane | Does the VM exist with the right NICs/disks and power state? | Instance state, operation history, scheduled events | That the guest OS booted or the app is healthy |
| Host/hypervisor | Are physical infrastructure and virtual networking healthy? | Provider host checks, hypervisor events, host maintenance | That the app inside the guest receives traffic |
| Guest OS | Are kernel/Windows alive and routes configured? | Serial console, boot logs, OS event logs, processes | That deployment agents and apps are ready |
| Network access | Is the path from client/bastion to admin ports open? | DNS, routes, firewalls, flow logs, TCP probes | That an unpingable machine is necessarily powered off |
| Management/deployment agent | Does the agent send heartbeats and execute jobs? | Last check-in, agent service, job execution logs | That the artifact runs properly or the app is healthy |
| Application | Does the service accept traffic and pass business checks? | Health endpoints, load balancer backends, SLIs, synthetic tests | That all machines in the fleet run the same version |
| Release inventory | Which artifact/config revision is the machine running? | Runtime-reported version, process metadata, deployment records | That a job reporting success verified every machine |

### 1.1. Commonly Confused States

- **Running/Started:** the platform reports the VM is powered on or active.
- **Reachable:** a specific network path to a machine or port works.
- **Managed:** the management agent can receive commands or send heartbeats.
- **Ready:** the machine/application meets criteria to receive traffic per health checks.
- **Healthy:** the suite of technical and business checks is passing within thresholds.
- **Deployed:** the artifact/release was installed or loaded by the process.
- **Verified:** runtime evidence confirms the machine runs the exact expected release/config.

A VM can be `Running` yet `Unreachable`; `Reachable` yet `NotReady`; a deployment job can report `Succeeded` while some targets failed to report verification results. Reports should record exact states rather than lumping everything into "server up".

### 1.2. Never Use Ping as the Sole Health Check

ICMP may be blocked by network policies, firewalls, or providers. A failed ping only indicates ICMP echo received no reply along that probe path; the machine may still serve HTTPS or SSH. Conversely, a successful ping proves only ICMP reachability—not that application ports are listening or business requests succeed.

Probe the required protocol and port: TCP 22 for SSH, 3389 for RDP, 5985/5986 for WinRM, or application/load balancer ports. For HTTP services, verify the endpoint and response semantics; an HTTP 200 from a static page does not prove core business flows work.

## 2. Scope the Problem Before Fixing

When alerted about unreachable machines or version drift, start by scoping impact. A single failing machine points toward guest OS; multiple machines in one subnet point toward routes, firewalls, or NAT; multi-zone failures suggest control plane or shared dependency outages.

### 2.1. Initial Triage Questions

1. How many machines are affected and what fraction of the fleet is impacted?
2. Do affected machines share a subnet, security group, VLAN, zone, region, or image family?
3. Did the issue start before, during, or after a release/infrastructure change?
4. What do cloud console/hypervisor power states and health checks report?
5. Are machines still serving via the load balancer or existing connections?
6. Did only the management agent lose heartbeat, or did SSH/RDP and app ports also drop?
7. Do the machines hold local data, attached volumes, quorum membership, or stateful roles?
8. Were routes, DNS, firewalls, certificates, IAM, images, kernels, or agents changed recently?

### 2.2. Group Targets by Evidence

| Group | Symptoms | Initial Action |
|---|---|---|
| A — Healthy and verified | Manageable, app health passes, release ID matches | Keep serving if SLOs and policies allow |
| B — Reachable but unhealthy | SSH/RDP works, OS runs, yet app/probes fail | Drain traffic, investigate guest/app, preserve evidence |
| C — Agent-only failure | App/OS still operate, yet deployment agent lost heartbeat | Do not mark deployed; verify via alternate admin channel |
| D — Network unreachable | Cannot connect on expected ports | Inspect network paths and out-of-band console |
| E — OS/instance unhealthy | Boot failure, kernel panic, disk errors, or host check failure | Isolate; collect boot/serial/provider evidence; plan recovery |
| F — Unknown state | Missing telemetry, conflicting job outputs, or machine may still run | Remove from traffic/rollout targets until verified |

Never assign a group from a single signal. Log timestamps, data sources, and confidence levels for every determination.

### 2.3. Identify Correlated Changes

Correlate the deployment timeline against:

- Image/AMI/template or OS patch updates.
- Network routes, firewalls, security groups, NACLs, VLANs, or DNS changes.
- Certificate, SSH key, IAM role, service account, or secret rotations.
- Agent upgrades, policy updates, endpoint protection, or EDR changes.
- Kernel/driver updates, disk resizes, or filesystem changes.
- Autoscaling, host maintenance, zone events, or quota exhaustion.

Time correlation prioritizes hypotheses, not proof. Inspect logs/events and compare against unaffected machines with identical configurations.

## 3. Inspecting Outside-In

Move from externally observable layers without touching the guest toward internal layers. This avoids altering machine state before knowing where the fault lies.

### 3.1. Cloud or Hypervisor Control Plane

Verify:

- Instance ID, project/account, region/zone, and power state.
- NICs, private/public IPs, subnets, route tables, and attached security policies.
- Boot/data disk attachments and volume states.
- Recent operations: start, stop, resize, redeploy, snapshot, migration.
- Provider health checks, host maintenance, scheduled events, or quota errors.
- Serial/boot diagnostics and guest agent status if provided by the platform.

If the control plane has a long-running operation in flight, do not send duplicate start/stop/rebuild commands before confirming the prior operation finished. Record the operation ID and final status.

### 3.2. DNS and Routing

Verify hostnames resolve to expected IPs, check whether TTLs cause clients to hold stale IPs, confirm routes exist from client/bastion to the subnet, and verify return routes. Across VPNs, peering, or transit gateways, verify both directions.

Helpful checks:

- Did a DNS record change during the release?
- Is the private DNS zone associated with the right VPC/VNet?
- Was a subnet/peer route replaced or lost propagation?
- Are NAT gateways, VPN tunnels, or gateways failing?
- Do Network ACLs permit both ingress and egress/return paths?

### 3.3. Firewalls and Security Policies

Check rules at every applicable layer:

- Cloud security groups/firewall policies.
- Subnet ACLs or network policies.
- Host firewalls on Linux/Windows.
- Bastions, VPNs, proxies, or endpoint security agents.
- Load balancer listeners and backend health policies.

An ingress rule opening a port with a blocked egress/return path still causes timeouts. Distinguish `connection refused` (usually a host response with no listener or explicit reject) from timeouts (dropped packets, broken routes, or unresponsive host). Use these as directional clues rather than absolute conclusions.

### 3.4. TCP and Application Endpoints

Probe ports from the appropriate network vantage point. Probing from an external laptop differs from probing from a bastion or the load balancer's subnet. Compare at least one working source against a failing one.

For HTTP(S), check DNS, TCP handshake, TLS handshake, certificate validity/SANs, HTTP status, and response body/contract. If TLS fails, never disable certificate verification in production to "turn probes green"; trace the chain, hostname, expiry, or clock issue.

## 4. Diagnosing Linux Guest OS

Once SSH, serial console, or another admin channel works, collect diagnostics before restarting services or rebooting. If console access is unavailable, use out-of-band channels and provider diagnostics.

### 4.1. Boot and Kernel Status

```bash
uptime
who -b
uname -a
systemctl --failed
journalctl -b -p warning..alert --no-pager
dmesg -T | tail -n 100
```

Look for boot loops, kernel panics, OOM kills, filesystem errors, driver failures, or failed dependent services. High `uptime` does not prove health; it reports only run duration and load averages.

### 4.2. CPU, Memory, Disk, and Inodes

```bash
free -h
df -h
df -i
top -b -n 1 | head -n 30
ps -eo pid,comm,%cpu,%mem --sort=-%cpu | head
```

Full disks or exhausted inodes break SSH logins, logging, package managers, agents, and apps alike. Memory pressure triggers the OOM killer; CPU saturation causes SSH/agent timeouts despite intact networking. Align resource metrics on a timeline against incident onset.

### 4.3. Interfaces, Routes, and Listeners

```bash
ip addr
ip route
ip rule
ss -lntp
ss -s
```

Verify NIC addresses, default routes, unchanged routing policies, and services listening on expected addresses/ports. A daemon bound only to `127.0.0.1` will reject network traffic even while running.

### 4.4. SSH and Management Agents

```bash
systemctl status sshd --no-pager
journalctl -u sshd -b --no-pager | tail -n 100
systemctl --type=service --state=running | grep -Ei 'agent|guest|cloud|deploy|config'
```

Agent service names depend on image and platform. Look up exact names in inventory/image docs or installed packages. Check if the agent runs, or hits certificate/credential errors, DNS, clock skew, proxies, or blocked outbound endpoints.

Never copy private keys, tokens, or secret contents into tickets/logs. Use metadata, safe fingerprints, or secret manager workflows to verify credentials.

### 4.5. Clocks and Certificates

```bash
timedatectl status
date -u
```

Clock skew breaks TLS, Kerberos, signed requests, token expiration, and log correlation. Check NTP/time sync alongside certificate chains, expiry, and SANs. Never adjust clocks manually without understanding the platform's time sync mechanism.

### 4.6. Cloud-Init and Boot Configuration

```bash
cloud-init status --long
journalctl -u cloud-init -b --no-pager
```

If initialized via `cloud-init`, inspect user-data, package installs, network config, and boot scripts. A failed script can leave agents or services uninstalled. Never blindly re-run all user-data: non-idempotent scripts can duplicate users, disks, credentials, or data migrations.

## 5. Diagnosing Windows Guest OS

When RDP, WinRM, or console is available, gather state before restarting. If RDP fails, check WinRM/serial/console and provider diagnostics per granted permissions.

### 5.1. Network and Routes

```powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetFirewallProfile
Test-NetConnection -ComputerName <target-host> -Port 3389
Test-NetConnection -ComputerName <target-host> -Port 5986
```

Replace `<target-host>` with the actual hostname/IP. Check addresses, gateways, DNS, routes, and firewall profiles. Port 3389 is standard for RDP; 5986 for WinRM over HTTPS. `TcpTestSucceeded` confirms only TCP connectivity from the source machine.

### 5.2. Services and Event Logs

```powershell
Get-Service | Where-Object {$_.Status -ne 'Running'}
Get-WinEvent -FilterHashtable @{LogName='System'; Level=1,2,3} -MaxEvents 100
Get-WinEvent -FilterHashtable @{LogName='Application'; Level=1,2,3} -MaxEvents 100
```

Look for service startup failures, disk/NTFS errors, service control timeouts, driver failures, unexpected reboots, and application exceptions. Do not assume every stopped service is broken; some use Manual or Trigger Start.

### 5.3. Disk, Memory, and OS Details

```powershell
Get-Volume
Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,LastBootUpTime,FreePhysicalMemory
Get-Process | Sort-Object CPU -Descending | Select-Object -First 15
```

Check near-full volumes, unexpected boot times, high CPU/memory processes, and paging/OOM events. On systems with multiple volumes or mount points, verify which volume hosts logs, temp files, pagefiles, and application data.

### 5.4. RDP/WinRM and Deployment Agents

Inspect the corresponding services, listeners, certificates, and firewalls. If RDP fails while WinRM works, gather diagnostics over the approved admin channel. If both fail, use the console or out-of-band management tools.

Never open RDP/WinRM broadly to the Internet for a quick fix. Use bastions/VPNs, restricted source IPs, strong authentication, and session auditing.

## 6. When SSH/RDP Fails: Out-of-Band Recovery

Out-of-band refers to administrative channels independent of normal application access paths. Depending on the cloud/hypervisor, this includes serial consoles, boot diagnostics, VM screenshots, hypervisor consoles, rescue mode, or control-plane management services.

### 6.1. Safe Procedure

1. Confirm exact instance ID, environment, zone, and owner.
2. Record power state, NICs, disk attachments, provider health, and active operations.
3. Check for scheduled maintenance/host events or platform incidents.
4. Open console/serial logs and identify boot state.
5. Capture/record screen errors, kernel panics, bootloader issues, or Windows recovery screens.
6. If a rescue disk is needed, verify volume snapshot/backup policies and preserve the original disk.
7. Modify boot/network/disk settings only with a recovery plan and owner approval per runbook.
8. Once the guest recovers, independently verify networking, agents, application, and release ID.

### 6.2. Actions to Avoid When State Is Uncertain

- Never mass-reboot machines simply due to ping/SSH timeouts.
- Never detach data disks before confirming the old machine stopped writing.
- Never attach the same read-write filesystem to two VMs unless storage/applications are explicitly built for multi-attach and fencing.
- Never restore a snapshot to the same service address while the old instance might still write data.
- Never delete/recreate instances before checking local data, ephemeral disks, identities, and network dependencies.
- Never widen firewall/security group rules fleet-wide to fix one machine.

### 6.3. Fencing and Split-Brain

For databases, brokers, or clustered services, an unreachable VM does not mean the process stopped. If an old node keeps running while network-partitioned from the cluster, launching a replacement with the same identity can cause split-brain or concurrent writes.

Before failover:

- Determine whether the node still holds write authority.
- Use a supported fencing mechanism: lease revocation, power fencing, storage reservations, cluster membership removal, or cloud instance isolation.
- Check quorum and replication lag.
- Confirm the old node is isolated from the write path before promoting a replacement.
- Record epoch/term/leader identity per application mechanism if available.

Never treat "timed out" as proof of fencing. For stateful workloads, follow the specific database/cluster runbook.

## 7. Inspecting Deployment Agents and Release State

The deployment agent is an intermediary layer. An offline agent can prevent the orchestrator from receiving results while the application keeps running. Conversely, an online agent does not prove the artifact activated properly.

### 7.1. States to Track Separately

A target inventory should track at minimum:

| Field | Meaning |
|---|---|
| Target ID | Stable VM/server ID, not solely a mutable hostname |
| Desired release | Intended release ID/artifact digest |
| Observed release | Release ID/artifact digest confirmed by runtime |
| Config revision | Actual configuration loaded by the service |
| Agent heartbeat | Latest check-in timestamp and agent version |
| Job state | Queued/running/succeeded/failed/timed out/unknown |
| OS/instance state | Power, boot, and guest health |
| App health | Probes, load balancer state, and SLIs |
| Traffic state | In service, draining, quarantined, or disabled |
| Verification time | Last verification timestamp and evidence source |

Never record `deployed=true` simply because a job was dispatched. Separate `command accepted`, `job executed`, `process restarted`, `runtime version verified`, and `application healthy`.

### 7.2. Distinguishing Timeout from Failure

If an agent fails to respond within the timeout, the accurate state is `unknown` or `timed_out`, not automatically `failed` or `succeeded`. The agent may have dropped off the network mid-operation. Before retrying, verify idempotency and runtime state to avoid re-running migrations, rotating keys, deleting directories, or triggering unnecessary restarts.

### 7.3. Verifying Runtime Version

Prefer version metadata reported directly by the running process, such as:

- Release ID and image/package digest.
- Build/source commit.
- Config revision.
- Startup timestamp/process start time.
- Deployment campaign ID.

Compare against the orchestrator's desired state and artifact registry. Never rely solely on a text version file that could update before the process loads the new binary.

### 7.4. Agent Version and Compatibility

An agent can lose control-plane compatibility after an upgrade. Check protocol/API versions, certificates, token expiry, endpoints, proxies, and policies. Maintain out-of-band admin channels in case an agent upgrade fails.

## 8. Handling a Fleet in Inconsistent Deployment States

Suppose a release updates 20 machines: 12 verified v2, 3 reported job timeout, 2 remain on healthy v1, 2 are Pending due to networking, and 1 failed to boot. Do not declare the fleet successful or blindly re-run the same command across all 20 machines.

### 8.1. Halt Blast Radius Expansion

- Pause the rollout and block promotion to the next batch/zone.
- Snapshot the target inventory at pause time.
- Disable auto-retries for operations not proven idempotent.
- Keep verified machines serving if SLOs and compatibility allow.
- Drain/quarantine unhealthy or unknown machines from the load balancer.
- Confirm whether releases/configs/schemas can run concurrently.

### 8.2. Group by Observed State

| Group | State | Handling |
|---|---|---|
| Verified new | Running v2 and app health passes | Keep serving; monitor metrics and dependencies |
| Verified old | Running v1, still healthy | Keep or drain depending on compatibility/security and release policy |
| Partial/unknown | Job timeout, lost agent contact, unknown process version | Quarantine if health/version cannot be proven; inspect runtime before retry |
| Failed but reachable | Accessible machine, yet install/startup failed | Keep out of traffic; gather logs; fix or roll back per runbook |
| Unreachable | Unmanageable, runtime state unclear | Do not mark complete; use out-of-band; keep traffic disabled if health unconfirmed |
| Fenced/rebuild candidate | OS/hardware/disk corruption or unsafe state | Rebuild/fail over only after verifying fencing and data recovery plan |

### 8.3. Determine Whether Mixed Versions Can Coexist

Rolling deployments on VMs normally involve a phase where v1 and v2 run concurrently. This is safe only when:

- API/message contracts remain backward-compatible during the rollout.
- Database schemas support both versions.
- Session/cache formats and encryption keys are compatible.
- Shared files/configs are not destructively overwritten.
- Jobs/workers do not double-process messages or schedules unexpectedly.
- Load balancers can distinguish health and version.

If incompatible, pause the entire rollout and use a controlled maintenance/cutover or expand-contract migration. Never force fleet convergence by immediately deleting the old version once data or schemas have diverged.

### 8.4. Unreachable Machines May Still Receive Traffic

A machine may lose SSH due to blocked management ports while continuing to serve load balancer traffic. Before assuming unreachable equals out of service, inspect backend health and request telemetry. If app health cannot be verified, proactively drain/quarantine it via the load balancer control plane per policy and log the timestamp.

Never delete targets from inventory: preserve their IDs, desired releases, and unverified status so they can be reconciled accurately upon reconnection.

## 9. Draining, Quarantining, and Restoring Traffic

### 9.1. Drain Before Repairing a Machine

For stateless services, drain failing machines from the load balancer to stop new requests and let existing ones finish within limits. Check connection draining, sticky sessions, WebSockets/gRPC, and background jobs. Probes marking a backend `unhealthy` may auto-eject it, but verify actual health check policies.

### 9.2. Quarantine

Quarantine means a machine cannot participate in traffic or rollouts until verification criteria pass. This can use target group disabling, maintenance flags, network isolation, or inventory state. For stateful workloads, quarantine must coordinate with fencing and cluster membership; never sever networking arbitrarily if the cluster needs quorum to recover.

### 9.3. Criteria for Returning a Machine to Service

Rejoin only when:

- Instance/guest OS is stable with no boot/storage errors.
- Network paths and management agent are verified.
- Artifact digest/release ID and config revision match targets.
- Secrets/certificates are valid and unrevoked.
- Database/schema/message contracts are compatible.
- Application readiness, synthetic tests, and business SLIs pass.
- Control-plane fencing/quarantine flags are cleared.
- Health checks/load balancer reflect the updated target.

Never power a machine back on and allow traffic automatically. Use a controlled admission/rejoin gate.

## 10. Choosing Rollback, Roll-Forward, or Rebuild

### 10.1. Application Rollback

Roll back to the previous artifact if:

- The previous version remains compatible with current schemas/data/configs.
- Old artifacts and configs remain retained and source-verified.
- Old secrets/certificates are not revoked or compromised.
- Side effects from the new version can be handled.
- All rolled-back machines can be orchestrated and verified.

If some machines remain unreachable, do not mark fleet rollback complete. Mark them unknown/quarantined and reconcile once connectivity returns.

### 10.2. Roll-Forward

Roll-forward fits when the old version is incompatible with new schemas or data, or when shipping a fixed release carries less risk than reverting. Verify the new binary is compatible with both updated and old-version machines during the transition.

### 10.3. Rebuild VM

Rebuild when OS/images suffer corruption, severe drift, or unreliable recovery. Before replacing an instance:

- Identify ephemeral disks versus disks holding data to preserve.
- Save logs/forensic evidence if investigation is needed.
- Confirm the old instance stopped or is fenced.
- Preserve identity, DNS, IPs, IAM roles, certificates, and attached storage per policy.
- Provision from a verified image and declarative configuration.
- Restore/mount data per runbook.
- Register the new target and verify the release before accepting traffic.

Rebuilding a VM does not replace database restoration. VM snapshots are not necessarily application-consistent backups; databases require separate backup/PITR and restore testing.

### 10.4. Decision Matrix

| Evidence | Preferred Action | Conditions |
|---|---|---|
| App fails post-release; OS and agent healthy | Rollback or roll-forward | Compatibility and side effects verified |
| Agent offline, yet app healthy/version accurate | Restore agent after keeping service safe | Out-of-band access and valid agent trust exist |
| Network policy blocks admin ports | Fix appropriately scoped rules | Verify app paths and return routes; security review |
| OS boot/disk corruption | Rescue/rebuild | Data preserved, old writer fenced |
| Instance state unknown, may still write | Fence before failover | Quorum/storage policies respected |
| Secret/certificate compromise | Rotate/revoke and roll-forward if needed | Never roll back to leaked credentials |
| Schema incompatible with old version | Roll-forward/compatibility migration | Plan covers the entire mixed fleet |

## 11. Incident Runbook: Unreachable VM During Rollout

Sample runbook for on-call/release owners. Adapt to actual cloud, hypervisor, OS, and service specifics.

### 11.1. Containment

1. Record incident ID, release ID, target ID, timestamp, and incident commander.
2. Pause rollout; block promotion to subsequent batches.
3. Identify affected targets and current traffic state.
4. Drain/quarantine targets that cannot prove app health.
5. Preserve deployment jobs/logs/agent heartbeats and provider operation history.
6. If stateful, verify fencing/quorum before any stop/start/failover.

### 11.2. Layered Triage

1. Inspect instance/power/host health and scheduled events.
2. Inspect DNS, routes, security policies, firewalls, and TCP ports from the right vantage point.
3. Check load balancer backend health and application telemetry.
4. Use serial/console/rescue to inspect the guest OS if needed.
5. Inspect disk, memory, CPU, boot logs, OS services, and clocks.
6. Inspect deployment agent, heartbeats, job states, and credential expiry.
7. Read runtime release/config metadata and compare against desired state.

### 11.3. Recovery Decision

- **Network-only:** fix targeted routes/rules, verify bidirectional connectivity, ensure permissions are not over-broadened.
- **Agent-only:** restore agent via secure channel; check job/runtime state before retrying.
- **Application failure:** keep machine out of traffic; roll back/roll forward per compatibility.
- **OS failure:** use console/rescue, preserve data, and decide on rebuild.
- **Stateful unknown:** fence before promoting replacement nodes or attaching volumes.

### 11.4. Verification and Closure

1. Verify guest OS, network, and agent heartbeats.
2. Confirm runtime release ID/artifact digest/config revision.
3. Verify application readiness and synthetic transactions.
4. Check load balancer backends and traffic distribution.
5. Monitor errors/latency, queue lag, database connections, and business outcomes.
6. Rejoin targets to the fleet only after passing admission/rejoin gates.
7. Reconcile inventory: verified, failed, unknown, and quarantined targets.
8. Document root cause, timeline, actions, evidence, and follow-ups.

## 12. Example: Multi-Version Fleet After Agent Disconnect

A release `orders-api-v18` deploys to 30 VMs in batches of 5. After batch three, 10 machines verify v18, 5 run healthy v17, 5 report agent timeouts, 5 report startup failures, and 5 have not received commands yet. Meanwhile, the orchestrator dashboard simply displays `Deploying`.

Resolution workflow:

1. Pause the release to prevent more targets from entering inconsistent states.
2. Reconcile target inventory by VM ID, not merely hostname.
3. Verify app/load balancer health for the 10 v18 machines and 5 v17 machines.
4. Drain the 5 startup-failure machines; gather service logs and disk/CPU evidence.
5. For the 5 agent-timeout machines, check SSH/console and runtime version. If v18 is running and healthy, record verified once the agent recovers; if unclear, keep unknown/quarantined.
6. For the 5 uncommanded machines, retain v17 if compatible and permitted by policy.
7. Verify schema/message compatibility between v17 and v18. If compatible, recover in small batches; if not, execute a controlled migration/cutover.
8. Fix the root cause of agent/startup failures and test on one canary machine.
9. Resume batch rollout once health gates pass; or roll back v18 if release defects exist and compatibility permits.
10. Finally, reconcile all 30 targets: release, config, agent, OS, app health, and traffic state.

Never declare deployment successful simply because 10 v18 machines are healthy or the pipeline exited. Fleet state is complete only when every target resides in an accepted state with clear evidence; unknown targets must be resolved or logged as owned exceptions.

## 13. Fleet Observability and Inventory

### 13.1. Heartbeat Does Not Replace Health

Agent heartbeats should include target ID, agent version, timestamp, last job ID, and connection state. Yet heartbeats prove only that the agent can send signals; app health must be collected independently via load balancers, processes, or synthetic tests.

### 13.2. Minimum Telemetry

- Target counts by desired/observed release.
- Ratios of `verified`, `failed`, `unknown`, `quarantined`.
- Agent heartbeat age and job timeout rate.
- OS boot failures, reboot counts, disk pressure, and resource saturation.
- Backend health and traffic share by version/zone.
- Application error rates, latency, throughput, and business success.
- Deployment batch duration and target recovery time.
- Release/config revisions and change correlations.

### 13.3. Cardinality and Sensitive Data

Do not place every target ID/hostname into metric labels on large fleets, as high cardinality can overload monitoring backends. Use aggregate metrics on dashboards and drill down via authorized inventory/logs/traces. Never log private keys, tokens, passwords, full environments, or secret values in agent logs.

### 13.4. Actionable Alerts

Alerts should state scope and actions clearly:

- Stale agent heartbeat ratio exceeding threshold by zone.
- Multiple targets in one subnet losing SSH/RDP.
- Deployment batch holding `unknown` targets past deadline.
- Healthy backend count dropping below minimum capacity.
- Fleet carrying mixed versions outside the compatibility window.
- VMs failing to boot or disk pressure exceeding thresholds.

Avoid alerts saying merely "server down" without target, source, port, last-known-good state, and release correlation.

## 14. Preventing Recurrence

### 14.1. Always-Ready Out-of-Band Access

- Maintain platform serial/console or rescue paths.
- Periodically test access permissions and break-glass procedures.
- Maintain bastions/VPNs and lifecycle-managed certificates/SSH keys.
- Retain boot diagnostics and provider operation logs long enough.

### 14.2. Agent and OS Baselines

- Pin and test agent compatibility with the control plane.
- Monitor heartbeats, certificate expiry, and outbound dependencies.
- Test agent upgrades on canary targets before the fleet.
- Maintain disk/log headroom and patch windows.
- Ensure cloud-init/configuration scripts are idempotent.
- Manage image, driver, and kernel updates via staged rollouts.

### 14.3. Release Controls

- Deploy by batch/zone and cap blast radius.
- Run preflight network, disk, OS, agent, and application checks.
- Pin artifact digests and config revisions.
- Separate job accepted, job executed, runtime verified, and app healthy.
- Enforce timeout policies distinguishing transient, failed, and unknown.
- Auto-pause rollouts when unknown/failure ratios breach thresholds.
- Retain prior releases and compatibility windows long enough for rollback.

### 14.4. Data Protection

- Back up databases using appropriate application-consistent/PITR mechanisms.
- Test restores rather than checking only backup job success.
- Enforce fencing for stateful failovers.
- Separate ephemeral disks from persistent data disks.
- Never treat VM snapshots as sole proof of database recoverability.

## 15. Lab Exercise: Investigating an Inconsistent Fleet

Run in a cloud/hypervisor lab or simulated VM set. Never touch production. Prepare at least 4 VMs/targets with separate administrative access.

1. **Baseline.** Record VM IDs, IPs, zones, OS, agent version, app version, and health states.
2. **Network failure.** Controlledly block an admin port from the lab subnet; test ping, TCP probes, app ports, and load balancer backends.
3. **Agent failure.** Stop the deployment agent on one VM while keeping the app running; observe the divergence between heartbeat and app health.
4. **Application failure.** Stop the service from listening or fail readiness on one VM; keep OS/agent reachable.
5. **OS/resource failure.** Fill a test filesystem or constrain resources in the lab; inspect logs and classify the cause.
6. **Partial release.** Deploy v2 to a subset of targets; intentionally leave one target unknown and one with a startup failure.
7. **Containment.** Pause rollout, drain/quarantine unverified targets, and preserve inventory.
8. **Triage.** Collect control-plane, network, OS, agent, and application evidence per target.
9. **Recovery.** Repair network/agent/app or rebuild the lab target; verify runtime release/config.
10. **Rejoin.** Return each target to the load balancer via health/admission gates.
11. **Reconcile.** Reconcile desired release against observed release across all targets.
12. **Report.** Document timeline, root causes, evidence, rollback/roll-forward/rebuild decisions, and SLI results.

Tracking table:

| Target ID | VM/OS state | Network/port | Agent heartbeat | Observed release | App health | Traffic state | Action/evidence |
|---|---|---|---|---|---|---|---|
| vm-a | … | … | … | … | … | … | … |
| vm-b | … | … | … | … | … | … | … |
| vm-c | … | … | … | … | … | … | … |
| vm-d | … | … | … | … | … | … | … |

**Completion criteria:** learners distinguish at least four distinct failure types behind the same "unreachable" symptom; identify deployed/unknown targets using runtime evidence; prevent unhealthy targets from taking traffic; recover agent/OS/app at the proper layer; and bring the fleet to an acceptable state without data loss or split-brain.

## 16. Checklist for Unreachable VMs or Inconsistent Rollouts

- [ ] Record incident ID, target ID, release ID, scope, and timeline.
- [ ] Check power/instance state, host health, and provider operations.
- [ ] Check DNS, bidirectional routes, firewalls/security policies, and TCP ports from the right network vantage point.
- [ ] Never rely on ping as the sole health check.
- [ ] Check load balancer/backend health and application SLIs separately.
- [ ] Use serial/console/rescue when SSH/RDP fails.
- [ ] Gather boot, OS, disk, memory, CPU, and clock evidence.
- [ ] Check deployment agent heartbeat/job state and credentials/certificates.
- [ ] Verify runtime artifact digest, release ID, and config revision.
- [ ] Pause rollout when blast radius or target state is unclear.
- [ ] Drain/quarantine unhealthy/unknown targets per policy.
- [ ] Verify compatibility across versions, schemas, messages, and secrets.
- [ ] Fence old nodes before failover/attaching storage for stateful workloads.
- [ ] Choose rollback, roll-forward, or rebuild based on evidence.
- [ ] Never retry non-idempotent operations without verifying actual state.
- [ ] Rejoin only after confirming OS, agent, release, and application health.
- [ ] Reconcile inventory and archive audits/evidence before closing the incident.

**Operational principle:** `Running` status, agent heartbeats, SSH/RDP connectivity, and application health are distinct signals. When a fleet spans multiple versions or machines become unreachable, pause the rollout, classify every target, keep unverified machines out of traffic, protect stateful data with fencing, and mark completion only once runtime releases and application health are verified.
