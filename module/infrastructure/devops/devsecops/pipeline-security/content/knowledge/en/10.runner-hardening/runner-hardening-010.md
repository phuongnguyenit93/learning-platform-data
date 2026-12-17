# Monitoring Anomalous Changes, Outbound Connections, and Residual Processes

## Why Runners Must Be Observed Throughout the Job Lifecycle

A CI/CD runner is where source code, dependencies, build scripts, and testing tools execute. While running, a runner can read tokens, download packages, spawn child processes, open network connections, write files, launch containers, and produce artifacts. Job completion does not mean all related activity has stopped. Background processes may continue running, credentials may remain in memory or on the filesystem, host configurations may have been altered, and outbound connections may have exfiltrated data from the environment.

Within **DEVSECOPS_PIPELINE_SECURITY**, runner monitoring must detect three categories of behavior directly tied to trust boundaries:

- **Anomalous changes:** system files, agents, toolchains, security configurations, services, scheduled tasks, users, privileges, runner labels, or network policies altered outside standard procedures.
- **Outbound connections:** the runner communicating with domains, IPs, ports, protocols, or services outside job requirements; signs of DNS tunneling, payload downloads, data uploads, or metadata/private network access.
- **Residual processes:** processes, child processes, containers, daemons, listeners, or scheduled tasks surviving after job completion and potentially affecting subsequent jobs.

The goal is not logging every command to generate massive log volume. The goal is knowing which runner executed which code, under which identity, what changed, where it connected, which processes remain alive, and whether the state is safe to accept the next job. Whenever a clean runner cannot be proven, quarantine or rebuild it from a trusted image before continuing use.

After this lesson, the reader can:

- Establish baselines for runner images, agents, hosts, filesystems, processes, and networks.
- Collect telemetry linkable to repository, workflow, job, and runner identity.
- Detect out-of-policy changes to files, services, users, privileges, startup items, and configurations.
- Analyze DNS, proxy, firewall, and network flow logs to spot anomalous egress.
- Detect processes, containers, listeners, and tasks surviving after a job.
- Design context-aware alerts, handle false positives, and investigate by run ID.
- Automatically quarantine runners, revoke credentials, and rebuild upon compromise indicators.
- Test detection rules and preserve evidence for audits.

## 1. Monitoring Scope and Trust Boundaries

Runners have multiple layers requiring observation. Monitoring only processes inside containers can miss host modifications; monitoring only the host may not reveal which job owns a process; reading only CI logs can miss network connections or persistence.

| Layer | Objects to observe | Example indicators |
|---|---|---|
| CI control plane | Runner registrations, labels, groups, job assignments, permissions | New runner appears, job assigned to wrong pool |
| Runner agent | Agent binary, service config, heartbeat, version | Binary replaced, abnormal agent reconnects |
| Operating system | Users, groups, services, scheduled tasks, kernel, firewall | New user, unknown service, sudo rules modified |
| Filesystem | Workspace, home, temp, toolchains, configs, credential stores | Files outside allowlist, new startup scripts |
| Processes | Parent-child tree, command line, owner, lifetime | Shell/daemon surviving after job |
| Containers/runtime | Containers, images, volumes, sockets, pods, namespaces | Non-job container still running |
| Network | DNS, proxy, firewall, flows, TLS metadata | New domain, large upload, metadata endpoint |
| Credentials | Token issuance/usage, cloud sessions, registry access | Token used after job completion |
| Artifacts/caches | Writers, readers, digests, provenance | Untrusted job writes cache used by release |
| Teardown | Deregistration, instance deletion, cleanup result | Runner finished job yet stays online |

### Binding Telemetry to a Specific Job

Each event should contain enough fields to link back to execution context:

- Runner ID and instance/VM/pod ID.
- Runner pool, group, labels, and trust class.
- Repository/project ID.
- Workflow/pipeline ID, job ID, and run ID.
- Commit SHA, branch/ref, and event type.
- Actor or workload principal.
- Job start/end timestamps.
- Image digest, agent version, and OS baseline.
- Credential principal, audience, scope, or token ID if available.
- Process ID, parent process ID, user, and executable digest.
- DNS queries, destinations, ports, protocols, and network policy decisions.
- Teardown status and cleanup result.

Never log raw tokens, secrets, or entire environments in telemetry. Use non-sensitive token IDs/fingerprints, principals, scopes, expirations, and authorization outcomes where supported by the platform. Logs must be shipped where jobs lack permissions to modify or delete them.

### Observing Control Plane and Data Plane

The control plane shows who requested the job, which runner was selected, and which permissions were granted. The data plane shows what the host/processes/network actually did. Correlate both sides.

For example, the control plane records a completed job and agent logs show the runner offline, yet cloud audits still show the instance role being used afterward. This indicates credentials or processes may still be active. Similarly, job logs may report a build step succeeded while proxy logs reveal the runner sent large uploads to a previously unseen domain.

## 2. Runner Baselines and Defining Normal State

Detection requires baselines to distinguish normal activity from suspicious changes. Baselines must be tied to runner type, image version, trust class, and workload. A Linux build runner should not share the same baseline as a Windows deploy runner or Kubernetes worker.

Minimum baseline elements:

- OS distribution/version, kernel, or Windows build.
- Image ID/digest and image build timestamp.
- Runner agent version, binary hash, and service configuration.
- Users/groups, admin privileges, sudoers, or local security policies.
- Package/toolchain inventory and versions.
- Valid services, daemons, scheduled tasks, startup items, and listeners.
- Critical files/directories, owners, permissions, hashes, and signatures.
- Firewalls, routes, DNS, proxies, and egress policies.
- Container runtime, Kubernetes service accounts, and namespaces.
- Runner groups, labels, repository access, and autoscaler configs.
- Cache locations, artifact endpoints, and credential sources.

### A Baseline Is Not an Immutable Snapshot

Some files legitimately change per job: workspaces, temp, package caches, build outputs, and logs. Do not alert on every file write. Categorize paths into groups:

| Group | Examples | Handling |
|---|---|---|
| Immutable system | Agent binary, OS binaries, security policies | Allow changes only via approved image rollouts |
| Managed configuration | Proxies, firewalls, service configs, runner labels | Compare against approved versions/configs |
| Per-job ephemeral | Workspace, temp, processes, containers | Bind to job ID and verify cleanup |
| Shared cache | Package/compiler caches | Track writers/readers and trust domains |
| Outputs | Artifacts, reports, SBOMs | Verify digests, provenance, and storage locations |
| Sensitive state | Credentials, keys, cloud profiles | Block arbitrary job writes; detect abnormal access |

Baselines must be versioned alongside images/configs. When legitimate changes are approved, create a new baseline recording owner, ticket/change ID, effective time, and applicable runner scope. Never auto-approve a change merely because it recurs frequently; malicious persistence can recur too.

## 3. Monitoring Filesystem Integrity

File Integrity Monitoring (FIM) tracks file creation, modification, deletion, and changes to owner, permissions, or hashes. On runners, focus on files capable of maintaining persistence or altering subsequent job behavior.

### Locations to Monitor

- Runner agent binaries, configs, hooks, and service units.
- Shell profiles, startup scripts, PATH, and toolchain directories.
- System services, scheduled tasks, cron jobs, and autorun locations.
- Trusted CA stores, proxy configs, DNS resolvers, and hosts files.
- SSH configurations, credential helpers, cloud CLI profiles, and certificate stores.
- Docker/container runtime configs, socket permissions, and daemon settings.
- Sudoers, local group memberships, Windows service accounts, and local policies.
- Bootstrap scripts, image metadata, and package manager configurations.

Every file in the workspace does not require equal monitoring depth. Workspaces legitimately change heavily; instead, track file manifests, new executables, files with execute permissions, startup scripts, and modifications to sensitive paths.

### Attributes to Record

- Canonical path and file type.
- Hash/digest, size, and timestamps.
- Owner, group, and permissions/ACLs.
- File type, symlink targets, and extended attributes if relevant.
- Publisher signature or code-signing status when present.
- Process/user creating or modifying the file.
- Job/run ID and runner instance.
- Policy/baseline version at the time of change.

### Classifying Changes

| Change | Concern level | Action |
|---|---|---|
| Output files inside the job workspace | Per policy | Bind to job and clean post-job |
| Package cache updated from approved registry | Track source and digest | Log cache writer, check integrity |
| Agent binary altered outside image rollout | High | Quarantine runner and verify origin |
| New service/startup item created by job | High | Stop process, quarantine, and investigate |
| New SSH/cloud credential file | Very high | Revoke credentials, inspect creator |
| Firewall/DNS/proxy config altered outside change control | High | Block new jobs, restore baseline |
| Executable in system directory with unknown origin | High | Preserve evidence and investigate |

FIM must detect both new files and replaced files. Comparing timestamps alone is insufficient; attackers can preserve timestamps or alter metadata. Hashes, signatures, owners, and process attribution yield more accurate assessments.

## 4. Detecting Configuration Changes and Persistence

Code executed in a job may attempt to survive after the job ends. Persistence can be established via services, scheduled tasks, cron jobs, shell startups, systemd units, Windows services, launch agents, container restart policies, or tampering with the runner agent.

### Linux

Monitor areas and objects such as:

- systemd services/units and timers.
- cron, anacron, and user crontabs.
- shell profiles, shell rc files, and environment initialization.
- SSH authorized keys and sshd config.
- sudoers, group memberships, and capabilities.
- udev rules, module/kernel settings if the runner holds privileges.
- executables in system directories and shared PATHs.
- iptables/nftables, routes, resolvers, and proxy configs.
- Docker/containerd daemon configs, sockets, and runtime services.

Do not alert on every change in temp directories or workspaces. Prioritize objects capable of autostarting, elevating privileges, opening ports, or altering network paths.

### Windows

Monitor:

- Windows services and service binary paths.
- Scheduled Tasks and task triggers.
- Registry Run/RunOnce keys and startup folders.
- Local Administrators group and new user accounts.
- PowerShell profiles, execution policies, and startup scripts.
- Windows Defender exclusions and firewall rules.
- Certificate stores, proxy settings, and WinHTTP configs.
- Agent service configuration, executable, and update channels.
- RDP/WinRM settings and remote management policies.

PowerShell logging and process telemetry must be protected from jobs. If jobs are allowed to install tools, use dedicated installation areas and disallow modifying system services or security exclusions.

### Containers and Kubernetes

Monitor:

- Privileged containers, hostPath, hostNetwork, and hostPID.
- Containers running outside job scope or lacking owner labels.
- Images pulled from registries outside the allowlist.
- Service account token mounts and RBAC permissions.
- New Pods/DaemonSets/Deployments in runner namespaces.
- PVCs, host mounts, secret volumes, and ephemeral storage.
- Container restart policies and processes surviving after jobs.
- Node-level daemons, runtime sockets, and admission policies.

Pod termination does not guarantee all resources were deleted. Track pods, PVCs, volumes, service accounts, secret references, and node processes across the executor lifecycle.

## 5. Monitoring Processes and Process Trees

Process telemetry shows which processes ran, who spawned them, and how long they lived. Collect at minimum:

- PID and parent PID.
- User/SID, groups, and integrity level.
- Executable path, hash/signature, and file owner.
- Command lines scrubbed of sensitive data.
- Start/end times, exit codes, and process lifetimes.
- Working directory and scrubbed environment metadata.
- Associated network sockets or file handles where platform-supported.
- Job ID, runner ID, and step name.

### Expected Process Trees

A job can legitimately produce a process chain like agent → shell → package manager → compiler → test runner. Job-type baselines help spot anomalies such as new shells running from temp directories, binaries absent from toolchains, or child processes outside the job tree.

Do not rely solely on process names. A legitimately named binary can be swapped or launched from an alternate path. Combine executable path, hash, signer, parent process, user, and network behavior.

### Processes Surviving After a Job

When a job finishes, the system should:

1. Record the job end time and final process tree.
2. Terminate all processes within the job scope, including child processes and daemons.
3. Verify no processes remain with the job owner or corresponding cgroup/job object.
4. Check for surviving listeners, sockets, and containers.
5. Revoke credentials/sessions issued to the job.
6. Run integrity checks on persistent runners.
7. Quarantine the runner if processes cannot be stopped or origin is unclear.
8. For ephemeral runners, confirm the instance/pod is destroyed and deregistered.

Do not blindly send termination signals to system processes. Classify processes by job scope and ownership. If an unknown process may be relevant to forensic collection, follow incident response procedures to preserve telemetry before removal.

## 6. Detecting Anomalous Processes Behaviorally

A process warrants attention when its behavior diverges from the job's purpose or appears in an inappropriate context.

Signals:

- Shells or interpreters executing from workspace/temp outside expected steps.
- Processes spawning unusually deep or numerous child trees.
- Compilers/build tools launching network utilities or credential CLIs.
- Processes running under user/root/admin outside the baseline.
- New binaries executing immediately after download from unfamiliar domains.
- Processes surviving past the job or creating startup items.
- Processes opening listeners on unneeded interfaces.
- Processes reading credential stores, SSH keys, cloud profiles, or agent sockets.
- Processes calling metadata endpoints or administrative APIs.
- Processes with altered executable paths, unusual parents, or unexpected signers.
- Processes running outside job hours without a maintenance window.

Some legitimate activities look unusual—for example, browser tests opening many sockets or integration tests launching database containers. Use job type, step, image, and allowlists to curb false positives. Raise priority if a process lacks a parent job or exceeds cleanup windows.

### Behavioral Chain Analysis

A single isolated event may mean little. The following sequence is far more concerning:

1. A fork PR job runs package installation.
2. The package manager spawns a script interpreter.
3. The interpreter reads a credential directory.
4. The process opens DNS/HTTPS connections to a new domain.
5. The job completes, yet a child process keeps running.
6. A token or cloud session continues being used.

Correlating process, file, network, and identity telemetry detects this chain better than rules matching a single specific command.

## 7. Monitoring DNS and Outbound Network Connections

Network telemetry must answer where runners connect, when, via which process, and why. Data sources include DNS resolvers, egress firewalls, NAT flow logs, proxies, endpoint detection agents, cloud flow logs, and CI job context.

### Useful Data Fields

- Runner/instance ID and trust pool.
- Job/run ID and step if mappable.
- Process ID, executable, and user.
- DNS queries, responses, CNAME chains, and resolver.
- Destination IP, port, protocol, and ASN/geo metadata if permitted.
- TLS SNI/certificate metadata when available.
- Proxy request host, method, status, and bytes sent/received.
- Firewall allow/deny decisions.
- Connection duration, byte counts, and timing.
- Policy version and destination category.

TLS encrypts transmitted content, so do not assume payloads can be read. Use DNS, SNI, certificates, proxy metadata, process attribution, and flow volume to detect suspicious behavior without decrypting all traffic.

### Anomalous Egress Indicators

- Domains never previously contacted by the runner pool or job type.
- Newly registered domains, high-entropy domains, or rapidly rotating subdomains.
- High-frequency DNS queries or unusual query sizes/strings.
- Direct IP connections bypassing approved hostnames.
- Redirects from registries/proxies to hosts outside the allowlist.
- Sudden spikes in uploaded bytes relative to downloads.
- Connections to file-sharing, storage, or paste services unrelated to builds.
- Connections to cloud metadata endpoints or private management APIs.
- Connections persisting after the job has finished.
- Processes such as shells, interpreters, or package scripts opening unneeded connections.
- Egress bypassing proxies or using unmanaged DNS resolvers.

A new domain is not malicious by default. A new dependency might require a new endpoint; compare against PR diffs, registry configs, toolchains, and change approvals. Without a valid change explaining the connection, evaluate or quarantine the runner.

## 8. Detecting DNS Tunneling, Beaconing, and Exfiltration

### DNS Tunneling

DNS tunneling can encode data into subdomains or queries to exfiltrate data. Common indicators include:

- Long or high-entropy subdomains.
- Many unique queries to the same domain.
- Regular or periodic query intervals.
- Unusual TXT queries lacking legitimate need.
- Queries approaching DNS length limits.
- Domains unrelated to packages, source control, or CI services.
- Queries originating from processes that rarely use DNS.

Distinguish tunneling from service discovery, telemetry, and CDNs. Detection should account for runner pool/job type and domain reputation rather than relying on a single length threshold.

### Beaconing

Beaconing is repeated periodic connections to an endpoint. Analyze:

- Intervals between connections.
- Activity periods before/after jobs.
- Bytes transferred per connection.
- Process opening the connection.
- Domain/certificate and first-seen timestamp.
- Continuity across multiple jobs or runner instances.

A process surviving past a job and continuing to beacon is a notable persistence indicator.

### Exfiltration

Look for large uploads, many tiny connections, archiving/compression prior to upload, reading credentials before opening network connections, or processes sending data out of workspace/home directories. Do not rely on total bytes alone; a tiny token or key can carry high value. Correlate file access, process ancestry, identity usage, and destinations.

Do not capture secret values in logs to prove exfiltration. Record metadata, safe hashes/fingerprints, and event flows; preserve evidence per investigation procedures.

## 9. Controlling Access to Cloud Metadata and Internal Endpoints

Cloud runners may expose a metadata service issuing credentials for the instance role. If an untrusted job reaches this endpoint, it can steal the VM's credentials. Runners may also sit on subnets with routes to databases, control planes, or admin services.

Controls:

- Block metadata endpoints from jobs/containers that do not need them.
- If metadata is needed for agent bootstrapping, isolate network namespaces or use a policy-enforcing proxy so jobs cannot use it.
- Use dedicated roles with least privilege and short-lived sessions for runners.
- Never attach production deploy roles to pools executing PRs.
- Block private subnets, control planes, and admin APIs from untrusted runners.
- Enforce egress firewalls/network policies per trust class.
- Monitor DNS and flows targeting RFC1918/private ranges, link-local addresses, and metadata endpoints.
- Alert when runners contact services absent from the dependency map.
- Verify redirects and DNS resolution to prevent allowlist bypasses.

Do not rely solely on metadata endpoints requiring token headers or hop limits. Test directly from inside the exact container/executor and job context. A runner might have alternate paths via host networking, proxies, or agent services.

## 10. Monitoring Changes to Runner Agents and Registrations

The runner agent connects to the control plane and executes jobs. If altered, an attacker can manipulate job dispatch, logs, or data before CI records them.

Monitor:

- Agent binary hash, version, signer, and update channel.
- Service path, arguments, user, and startup behavior.
- Runner ID, labels, groups, and repository access.
- Registration/deregistration events.
- Agent token issuance, renewal, and revocation.
- Heartbeats, reconnects, offline durations, and job concurrency.
- Changes to autoscalers, image templates, or bootstrap scripts.
- Runner instances spun up outside approved controllers.
- Agent reporting job completion while processes or instances remain active.

Runner registration tokens must be short-lived and kept out of images. If an unfamiliar runner appears, revoke registration tokens, remove the runner from the control plane, and inspect autoscaler/API audits. Do not simply change labels to mask anomalous runners.

## 11. Collecting Telemetry on Linux, Windows, and Kubernetes

### Linux

Usable sources:

- Audit subsystem or endpoint agents for process execution, file access, and permission changes.
- systemd journal and service states.
- FIM for critical configs and binaries.
- cgroup/process accounting to tie processes to jobs.
- DNS resolvers, proxies, nftables/iptables, and flow logs.
- Container runtime events.
- SSH/sudo/auth logs and user/group modifications.
- Runner agent logs and autoscaler events.

Keep logs outside job write permissions. Do not grant sudo to build scripts; if tools require system package installs, do them during image builds or controlled bootstrapping.

### Windows

Data sources can include:

- Windows Event Logs and PowerShell logging.
- Sysmon or EDR for process, network, and file events.
- Service Control Manager and Scheduled Task logs.
- Windows Defender/endpoint security events.
- Firewall, DNS Client, and proxy logs.
- Local group/user modifications, registry autoruns, and certificate stores.
- Agent service logs and runner registration events.

Restrict service account privileges. Jobs should lack rights to alter Defender exclusions, install services, or edit security policies. When host administration is needed, perform it outside jobs via approved automation.

### Kubernetes

Collect:

- Kubernetes audit logs for pods, service accounts, RBAC, secret references, and workload changes.
- Pod/container lifecycles and termination reasons.
- Node-level process/network telemetry.
- NetworkPolicy decisions and flow logs.
- Image digests, registry sources, and admission outcomes.
- Volume/PVC creation/deletion and mounts.
- Runner controller/autoscaler events.
- Service account token usage and API requests.

Kubernetes audit logs do not replace node telemetry. Processes can run inside containers without generating new API events; combine runtime/EDR telemetry.

## 12. Detection Rules Require Context and Confidence Levels

A useful detection rule should define:

- Applicable assets and trust classes.
- Event/telemetry sources.
- Trigger conditions and time windows.
- Referenced baselines or allowlists.
- Severity and confidence.
- Response runbook.
- Rule owner and review schedule.
- How false positives/false negatives are tested.

### Example Detection Logic

The snippets below are pseudocode describing conditions; translate them into queries suited to the organization's SIEM/EDR.

Detecting processes surviving after a job:

```text
IF process.runner_id = job.runner_id
AND process.start_time <= job.end_time
AND process.end_time IS NULL
AND process.job_scope = job.job_scope
AFTER cleanup_grace_period
THEN alert("runner_process_residue")
```

Detecting egress from processes outside the baseline:

```text
IF network.runner_pool = "untrusted-pr"
AND network.destination NOT IN approved_destinations
AND network.decision = "allow"
THEN alert("untrusted_runner_unapproved_egress")
```

Detecting agent binary modifications:

```text
IF file.path IN protected_runner_paths
AND file.hash != approved_baseline.hash
AND change.change_id IS NULL
THEN quarantine_runner()
```

Do not deploy these expressions verbatim if log schemas lack matching fields. Verify telemetry sources, latency, clock synchronization, and job-scope correlation.

### Increasing Accuracy via Correlation

An alert has higher confidence when multiple sources point to one sequence:

- Job ends.
- Child process keeps running.
- Process reads credentials or sensitive files.
- Process connects to an unapproved domain.
- Token is used after the job end timestamp.
- Runner alters service or startup configurations.

Generate a correlation ID per run/job and runner instance. If events cannot be confidently linked, mark confidence low and require triage rather than automatically killing legitimate processes.

## 13. Triaging Alerts and Controlling Automated Actions

Not every anomaly warrants automatically shutting down a runner. Actions must reflect severity, confidence, and the impact of continuing to take jobs.

| Level | Examples | Recommended action |
|---|---|---|
| Informational | Package cache updated by known job | Record and verify origin |
| Low | New domain in test build with an existing change request | Assign owner, verify, and update allowlist if valid |
| Medium | Process survives post-job belonging to a declared test daemon | Stop process, verify cleanup, and monitor |
| High | Unknown-origin process opens connections outside allowlist | Halt new jobs, quarantine runner, investigate |
| Critical | Agent binary altered, credential used post-job, or high-privilege persistence process | Isolate instance/pool, revoke credentials, trigger incident response |

### Fail Closed

If it cannot be determined whether a runner is clean, deny it high-privilege workloads. For ephemeral runners, destroy the instance and provision a new one from a trusted image. For persistent runners, quarantine and rebuild if signs indicate host compromise. Never silently suppress alerts just to maintain throughput.

### Automated Actions Requiring Governance

- Stop accepting new jobs.
- Mark the runner unavailable/quarantined in the control plane.
- Block egress or isolate networking.
- Revoke potentially affected runner/job tokens and sessions.
- Save snapshots/logs per evidence policy.
- Terminate processes within the job scope.
- Delete runner registration and destroy the instance after preserving evidence.
- Open an incident ticket with run ID, asset ID, and owner.

Do not destroy a runner immediately on alert if doing so erases needed forensic evidence. Runbooks must specify when to snapshot first, when to isolate immediately, and who approves actions.

## 14. Operating Teardown and Post-Job Checks

Teardown is a security control, not merely resource optimization.

### Post-Job Checklist

1. Record job end time and exit status.
2. Stop all processes within job scope.
3. Confirm no child processes, daemons, or listeners remain.
4. Stop and remove temporary containers, pods, volumes, and networks.
5. Revoke tokens, cloud sessions, and credential helpers.
6. Delete workspaces/temp via verified paths.
7. Quarantine caches written by untrusted workloads.
8. Check FIM, services, users, scheduled tasks, and network configs.
9. Confirm the runner agent is in proper state.
10. For ephemeral runners, deregister and destroy the instance.
11. Record teardown outcome, cleanup duration, and errors.
12. If any mandatory check fails, mark the runner ineligible for reuse.

### Cleanup Windows

Some legitimate processes need brief time to exit or flush logs. Define cleanup grace periods by job type. Past the deadline, surviving processes must be handled. Never apply one long blanket wait across all pools; production-privileged runners require shorter cleanup windows and stricter controls.

### Never Rely Solely on Exit Codes

Job exit code 0 only indicates the primary process finished with a reported success status. It does not prove child processes stopped, tokens were revoked, the runner deregistered, or network connections closed. Teardown needs its own status and required checks before a runner re-enters the pool.

## 15. Example Runner Lifecycle Policy Rules

The example below is an illustrative policy, not a schema for a specific platform:

```yaml
runner_monitoring:
  baseline:
    version: approved-image-and-agent-baseline
    protected_paths:
      - runner_agent
      - system_service_config
      - security_policy
      - credential_store
    require_signed_agent: true

  job_context:
    record:
      - runner_id
      - instance_id
      - repository_id
      - workflow_run_id
      - job_id
      - commit_sha
      - trust_class
      - image_digest

  process:
    track_parent_child_tree: true
    cleanup_grace_period_seconds: 60
    alert_on_process_after_job: true
    alert_on_unowned_listener: true

  network:
    enforce_egress_policy: true
    record_dns_and_flow: true
    alert_on_unapproved_destination: true
    block_metadata_for_untrusted_jobs: true

  teardown:
    revoke_job_credentials: true
    verify_workspace_cleanup: true
    verify_process_cleanup: true
    quarantine_on_integrity_failure: true
    destroy_ephemeral_instance: true

  response:
    preserve_evidence_before_destroy: true
    revoke_exposed_credentials: true
    require_incident_record: true
```

Policies must be translated into agent configurations, firewall rules, CI control plane settings, and operational runbooks. Values like cleanup grace periods must be measured and tuned per workload rather than copied blindly.

## 16. Investigating an Anomalous Outbound Connection

When a runner is detected connecting to an unapproved domain:

1. Identify runner ID, instance ID, pool, and trust class.
2. Find the job/run ID, repository, commit SHA, event, and executing step.
3. Identify the process, user, and parent process opening the connection.
4. Look up DNS queries, CNAMEs, IPs, ASNs, TLS certificates/SNI, and proxy records.
5. Check whether the destination appears in manifests, lockfiles, actions, toolchains, or change requests.
6. Compare bytes sent/received, connection counts, and timing against the job baseline.
7. Check file reads/writes and credential accesses before/after the connection.
8. Inspect token/cloud audits to see whether credentials continued being used.
9. Without a valid explanation, quarantine the runner and revoke related credentials.
10. Preserve evidence and identify artifacts and other jobs using the same download source.

Do not conclude solely from domain reputation. Legitimate domains can be compromised, CDNs share IPs, and a new domain might be a legitimate registry. Combine package source, process, certificate, run context, and change approvals.

## 17. Investigating Residual Processes

When cleanup reports surviving processes:

- Determine the process tree, executable path, hash, signer, and owner.
- Identify the parent job/step and creation timestamp.
- Check whether the process holds listeners, network connections, or file handles.
- Determine whether the process belongs to a declared test daemon.
- Look for services, scheduled tasks, cron jobs, or startup items created around the same time.
- Check whether the process read credentials or altered the agent/config.
- Collect logs and memory/process metadata per evidence policy.
- Terminate processes within job scope; if signs of persistence/privilege escalation exist, quarantine the host.
- For persistent runners, rebuild if integrity cannot be proven.
- For ephemeral runners, verify the instance was destroyed and credentials were revoked.

Do not rely solely on process name or PID as proof. PIDs can be reused; combine process start time, executable identity, parent chain, and instance ID.

## 18. Reducing False Positives Without Missing Persistence

False positives often arise when runners handle diverse workloads. For instance, browser tests spawn many processes; package managers launch child processes; container builds run daemons; scanners contact many domains; autoscalers rotate runner images on schedule.

Ways to reduce noise:

- Separate baselines by job type, trust class, image, and toolchain.
- Tag change windows and image rollout IDs for legitimate changes.
- Allowlist by process identity, signer, path, and parent chain—not just by name.
- Allowlist destinations by host/service purpose and owner, not solely static IPs when CDNs are involved.
- Define cleanup grace periods per runner type.
- Use severity/confidence and multi-source correlation.
- Periodically review every allowlist with owners and expiration dates.
- Never exclude the entire workspace directory or all package manager processes.
- Test rules against both legitimate behavior and simulated persistence.
- Track suppressed alert counts and suppression reasons.

Overly broad allowlists can mask persistence. For example, permitting every PowerShell process or every HTTPS connection diminishes detection value. Restrict by context and audit allowlist edits.

## 19. Testing Detection and Response

A monitoring system must be tested to prove events are collected, correlated, and handled accurately. Use sandboxes, marker files, and dummy destinations; never connect to real malicious infrastructure.

Recommended tests:

| Test | Simulated behavior | Expected result |
|---|---|---|
| Protected file change | Modify agent/config file in sandbox | FIM alerts and runner is quarantined |
| New startup item | Create test service/task inside job | Persistence detection triggers |
| Residual child process | Leave test process running after job | Teardown fails and runner accepts no new jobs |
| Unapproved DNS | Query fixture domain outside allowlist | DNS/egress alert fires |
| Unapproved upload | Send dummy data to non-allowlisted sandbox sink | Egress control blocks and logs event |
| Metadata access | Untrusted job tries reaching test metadata endpoint | Network policy blocks |
| Runner agent drift | Swap binary with fixture of different hash | Integrity check fails |
| Container residue | Leave test container/volume alive | Cleanup detection catches it |
| Credential use after job | Use dummy credential post-job against test sink | Alert fires by timestamp and principal |
| Teardown failure | Simulate deregistration or destroy failure | Runner is quarantined, not reused |

Evaluate:

- Are events collected completely?
- Are they linked accurately to runner and job?
- Do detections alert within SLA?
- Are automated actions proportional and accurate?
- Is evidence preserved?
- Is the runner blocked from accepting subsequent jobs?
- Are credentials revoked per policy?
- Can the runner be recovered from a clean image?

## 20. Audit Trail and Reporting

A runner event should carry a traceable chain:

runner ID/instance ID → image digest/agent version → pool/trust class → repository → workflow/run/job ID → commit SHA → process/file/network events → credential principal → artifact digest → teardown status → incident/change ID

Metrics to report:

- Percentage of runners with current baselines.
- Percentage of jobs with process/network attribution.
- Count of protected-path changes outside change windows.
- Count of blocked egress connections and exception-allowed connections.
- Count of residual processes/containers post-cleanup.
- Count of quarantined runners and handling duration.
- Teardown/deregistration success rate.
- Count of credentials used post-job.
- Count of cross-trust cache/artifact events.
- Time from detection to isolation and revocation.
- Percentage of detection rules tested within the period.

Logs should be centralized in a system runners cannot alter. Apply retention matching investigative and privacy requirements; scrub secrets and personal data before storage. Never place full command lines in logs if they may hold tokens or secret parameters.

## 21. Responding When Signs of Runner Compromise Appear

When unapproved system changes, suspicious egress, or post-job surviving processes are detected, respond according to risk:

1. **Halt job intake:** transition the runner to unavailable/quarantined in the control plane.
2. **Isolate networking:** block egress/inbound per runbook while preserving approved investigative channels.
3. **Preserve evidence:** collect agent logs, process trees, FIM, DNS/proxy/flow logs, cloud audits, and CI run metadata.
4. **Revoke credentials:** revoke runner tokens, job tokens, OIDC sessions, registry credentials, or cloud sessions potentially accessed.
5. **Determine scope:** locate prior/subsequent jobs on the same host, plus accessed repositories, artifacts, caches, and environments.
6. **Assess artifacts:** quarantine outputs within the impacted window; verify digests, provenance, and signatures.
7. **Rebuild the runner:** use a verified image; never reuse suspect snapshots/disks.
8. **Re-test:** confirm baseline, network policies, process cleanup, and teardown function properly.
9. **Controlled restoration:** return the runner pool to service only after owner/security approval.
10. **Capture lessons learned:** update detection rules, allowlists, baselines, and playbooks.

If an ephemeral runner already exfiltrated data externally, destroying the instance does not undo the exposure. Trace credentials, artifacts, and target resources. If a persistent runner may have been compromised, investigate every job that ran on the same host since the earliest possible compromise time.

## 22. Implementation Roadmap

Roll out in order:

1. **Inventory runners:** runner types, owners, pools, images, agents, trust classes, repository access, and lifecycles.
2. **Standardize telemetry:** correlate CI runs/jobs with host, process, file, DNS, proxy, and cloud audits.
3. **Build baselines:** protected paths, services, processes, destinations, identities, and expected teardown.
4. **Enable FIM/agent integrity:** monitor agent, security configs, startup items, credential stores, and system binaries.
5. **Enable process/network monitoring:** capture parent-child trees, destinations, DNS, byte counts, and policy decisions.
6. **Verify post-job state:** process cleanup, credential revocation, cache isolation, deregistration, and destruction.
7. **Create detection rules:** anomalous changes, out-of-allowlist egress, metadata access, and residual processes.
8. **Automate quarantine:** fail closed when integrity or teardown fails.
9. **Drill:** simulate file changes, anomalous DNS, process persistence, and post-job credential usage.
10. **Review periodically:** false positives, allowlist expirations, coverage, retention, and response times.

Prioritize high-privilege runners, self-hosted runners, runners processing untrusted sources, and pools with paths to registries/production. Once telemetry and teardown are reliable on those flows, expand to remaining pools.

## 23. Pre-Next-Job Runner Checklist

- [ ] Runner matches baseline for image, agent version, trust class, and pool.
- [ ] Runner ID/instance ID links to repository, workflow, run, and job.
- [ ] Protected paths, agent binary, and security configuration have no unapproved changes.
- [ ] No new users, groups, services, scheduled tasks, or startup items violate policy.
- [ ] Job process tree has terminated; no unauthorized child processes or daemons remain.
- [ ] No listeners, containers, volumes, or pods remain from the previous job.
- [ ] Credentials/tokens/sessions are revoked or expired per policy.
- [ ] No leftover credential stores or cloud profiles remain.
- [ ] DNS, proxy, firewall, and network flows show no unexplained egress.
- [ ] Runner did not access metadata endpoints or unneeded private services.
- [ ] Cache writers/readers belong to the right trust domain; suspect caches are quarantined.
- [ ] Artifacts/reports are recorded by digest and linked to run ID.
- [ ] Cleanup, deregistration, and teardown succeeded.
- [ ] Integrity checks passed; on failure, runner is quarantined or rebuilt.
- [ ] Audit logs shipped outside job modification permissions.
- [ ] Detection rules and response playbooks have been tested.
- [ ] Alert owners and allowlist review deadlines are assigned.

## Conclusion

Runner monitoring must connect host modifications, process behavior, network connections, identities, and job lifecycles. Baselines reveal altered files or configs; process telemetry reveals what code kept running; DNS/proxy/flow logs reveal where the runner communicated; the control plane identifies who requested the job and what privileges were granted. Only by correlating these sources can legitimate build activity be distinguished from persistence or suspicious egress.

After every job, the runner must prove processes stopped, credentials were revoked, caches and workspaces were handled, configurations match the baseline, and instances were destroyed under ephemeral policies. When unexplained indicators arise, quarantine and rebuild from a trusted image. A runner should accept its next job only when its state is verified with a clear audit record.
