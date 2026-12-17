# Auditing Host Configuration Against Hardening Guides

> **Module:** DEVSECOPS_CONTAINER_SECURITY — container security across build, distribution, and runtime.  
> **Chapter:** Host Protection  
> **Topic:** Auditing Host Configuration Against Hardening Guides.
>
> **Core Question:** When a host running Docker/Kubernetes is described as "hardened," how do you prove it using **live configuration evidence**, versioned reference standards, and test results rather than trusting a checkbox list?

## 1. Learning Objectives

Containers do not own an independent kernel in the traditional Linux model. Pods/containers on the same node share the host's kernel, runtime, networking, and storage infrastructure. Therefore, **protecting containers must begin with protecting the host**: daemon settings, kernel, account management, networking, logging, disks, software updates, and privilege boundaries.

However, "hardening" is not simply flipping on every parameter with a security-sounding name. A host running a Kubernetes CNI may **require IP forwarding**; a cluster node's runtime socket differs from Docker; rootless and rootful environments carry distinct permissions. Blindly applying an out-of-scope recommendation can take down services without improving security.

After this lesson, learners can:

1. Distinguish **security benchmark/baseline**, **security requirement**, **security control**, **configuration evidence**, and **remediation**.
2. Select hardening guidance suited to the exact **OS/distribution, kernel, Docker/container runtime, Kubernetes, node role, and version**.
3. Collect configuration details using **read-only** methods without leaking private keys, credentials, or sensitive data.
4. Trace **requirement → expected config → observed config → applicability → evidence → status**.
5. Assess host control groups: patching, identity, SSH/`sudo`, daemon/sockets, firewalls, LSM/seccomp, namespaces/cgroups, auditing, storage, and backups.
6. Identify **drift**, **false positives**, **not applicable**, **compensating controls**, and approved exceptions.
7. Prioritize remediation by **exploitability, impact, exposure, dependencies, and operational effect**.
8. Plan changes with testing, rollbacks, re-measurement, and continuous monitoring via policy-as-code/IaC.
9. Complete a traceable host hardening assessment report without deploying dangerous configurations.
10. Distinguish a **"benchmark PASS"** status from broader security conclusions about workloads, images, registries, and the cluster.

**Scope:** this lesson focuses on **container-running Linux hosts/nodes** and their relationship to Docker/Kubernetes. Commands shown are for **observation in authorized labs**, never modifying production kernels, daemons, or firewalls.

## 2. Concepts to Distinguish

### 2.1. Security Baseline, Benchmark, Hardening Guide

- **Security benchmark:** a curated set of recommendations/checks published by expert bodies or vendors, typically grouped by profile and role.
- **Security baseline:** the exact rule set **chosen and tailored by an organization** for a specific asset group, with version, owner, effective date, and exceptions.
- **Hardening guide:** instructions for implementing protective settings, often including example commands and applicability notes.
- **Configuration assessment:** measuring live state, comparing against the baseline, and evaluating deviations.
- **Remediation:** changes bringing state back to expected levels, backed by testing and rollback.
- **Continuous compliance:** repeating observations/comparisons and tracking drift post-deploy/patch.

Never write "applied CIS" without specifying **which CIS benchmark, version, profile, and applicable controls**.

### 2.2. Common Reference Sources

| Source | Best Suited For | Usage Limitations |
|---|---|---|
| **CIS Benchmarks** for OS, Docker, or Kubernetes | Structured configuration checks, audit/remediation by product/version | Control IDs and wording shift across versions; never apply blindly |
| **Docker Engine security/hardening docs** | Daemon API/socket, rootless, namespaces, seccomp, storage | Does not replace OS, SSH, or Kubernetes policies |
| **Distro security guides** (RHEL, Ubuntu, Debian, etc.) | SELinux/AppArmor, packages, kernel, SSH, auditing, patching | Must match exact release and backported packages |
| **Kubernetes docs/PSS** | Pod security, RBAC, kubelet, node security, admission | Does not automatically cover every host kernel/daemon parameter |
| **NIST SP 800-190** | Full-lifecycle container threat modeling and defenses | Not a copy-paste host command script for every distro |
| **NIST SP 800-53 / 800-123** | Control catalogs, server governance, and accountability | Must be translated into concrete org-specific tests |
| **Cloud provider managed-node guidance** | Managed node pools, AMIs/images, IAM, networking, upgrades | Some items are provider-managed and inaccessible/uneditable |
| **Internal standards** | Org constraints: SOC, incident response, asset tiers, policy-as-code | Must carry owners, evidence, and review expirations |

**Note:** the examples below **do not assign specific CIS control IDs** because IDs, interpretations, and recommendations evolve across releases. In real reports, cite exact IDs and text from your organization's approved baseline.

### 2.3. One Requirement Can Have Several Statuses

| Status | When Used | Counts as PASS? |
|---|---|---|
| **PASS** | Reliable evidence confirms requirement applies and is met | Yes, counts toward baseline compliance |
| **FAIL** | Accurate evidence shows requirement applies yet is not met | No; requires remediation or exception |
| **NOT_APPLICABLE (N/A)** | Requirement does not apply, with documented scope rationale | Do not count as a passed control |
| **MANUAL_REVIEW** | Cannot verify automatically yet, or requires architectural judgment | No |
| **UNKNOWN** | Lacks read rights, data, target host, or source info | No |
| **ACCEPTED_EXCEPTION** | Temporarily approved deviation with compensating controls and review date | Do not count as technical PASS |
| **IN_PROGRESS** | Change underway, awaiting re-measurement | No |

Never turn `UNKNOWN` or `EXCEPTION` green. A PASS rate that bundles N/A into PASS creates a false sense of security.

## 3. Identifying the Exact Host Under Assessment

### 3.1. Pre-Scan Asset Inventory

Each host record needs at minimum:

- Hostname/asset ID and owner.
- Linux distribution, version, and kernel package/build.
- Host type: bare metal, VM, cloud instance, managed node, or Docker Desktop VM.
- Role: standalone Docker host, build runner, Kubernetes worker node, control-plane node, monitoring node.
- Runtime: rootful/rootless Docker Engine, `containerd`, `CRI-O`, OCI runtime; versions.
- Workload class: public, internal, production, CI, staging, multi-tenant.
- Internet exposure and management network.
- Region/data regulations; logging/retention mandates.
- Config management system: golden image, Terraform/Ansible, GitOps, cloud policies.
- Patch/reboot cadence, maintenance window, and change approver.

**If the host is Docker Desktop:** commands on Windows/macOS do not reflect the full Linux kernel/daemon inside the VM. **If Docker CLI uses a remote context:** are you inspecting the workstation or the server? Document explicitly. **If assessing a Kubernetes node:** do not assume `dockerd` or `docker.sock` exists when the node uses `containerd`/`CRI-O`.

### 3.2. Assessment Path Diagram

```mermaid
flowchart TD
    A["Asset to assess"] --> B{"Linux host running container runtime?"}
    B -->|"No / VM / managed platform"| C["Identify real kernel/host and org-managed scope"]
    B -->|"Yes"| D["Inventory OS, kernel, runtime, node role"]
    C --> D
    D --> E["Select baseline matching distro + runtime + version"]
    E --> F["Filter by applicability / architecture"]
    F --> G["Collect read-only evidence"]
    G --> H["Score PASS/FAIL/N/A/UNKNOWN"]
    H --> I["Rank risk and remediations"]
    I --> J["Re-measure and monitor drift"]
```

### 3.3. Applicability Is Mandatory

Examples:

| Host | Illustrative Control | Applicable? | Rationale |
|---|---|---|---|
| Rootful Linux Docker Engine | Restrict `/var/run/docker.sock` permissions | Usually applicable | Rootful Unix socket is a sensitive interface |
| Rootless Linux Docker | Require `/var/run/docker.sock` to exist | Usually **no** | Socket typically lives in user runtime dir |
| `containerd` Kubernetes node | Check Docker daemon TLS | Often N/A | May not run Docker Engine at all |
| CNI node needing IP forwarding | Force `net.ipv4.ip_forward=0` | Often inappropriate | Hardcoded setting breaks Pod traffic |
| Managed Kubernetes node | Manually edit kubelet/kernel files | Depends on responsibility | Cloud provider/image lifecycle may govern them |
| Ephemeral build runner | Interactive SSH access policy | Architecture-dependent | Some runners omit SSH; secure provisioning/APIs instead |

A baseline is valuable only when aligned with **actual purpose and operational ownership**.

## 4. Auditable Comparison Workflow

### 4.1. Ten Execution Steps

1. **Define scope:** host list, environments, OS/runtime versions, prod/non-prod.
2. **Select benchmark:** document, version, profile, effective date, owner.
3. **Tailor baseline:** mark applicable/N/A, record rationale and operational dependencies.
4. **Design measurements:** read-only commands, tools, read rights, log sources, limits.
5. **Collect evidence:** effective config, package/version, running process/runtime state, active policies.
6. **Compare:** expected vs. observed per control—not just naive text `grep`.
7. **Diagnose causes:** misconfiguration, drift, ill-fitting benchmark, missing evidence, or exception.
8. **Prioritize remediation:** exposure, privileges, impact, exploitability, ops constraints, dependencies.
9. **Remediate under change control:** staging, rollout, rollback, assigned owners.
10. **Re-verify and monitor:** repeat control checks, close findings, alert on drift.

### 4.2. Illustrative Assessment Pipeline

```mermaid
flowchart LR
    I["Inventory"] --> B["Versioned baseline"]
    B --> S["Scope / applicability"]
    S --> C["Read-only evidence collection"]
    C --> V["Comparison and verification"]
    V --> R["Risk register / exceptions"]
    R --> M["Remediation / IaC"]
    M --> T["Staging + rollout"]
    T --> C
    C --> D["Drift monitoring / reporting"]
```

### 4.3. Sample Control Row

| Field | Sample Content |
|---|---|
| Control ID | `HOST-DKR-API-01` — illustrative internal ID |
| Baseline source | Docker Engine security + internal policy, version/date |
| Asset | `lab-node-01`, rootful Docker Engine |
| Requirement | Docker Engine API must not expose unauthenticated TCP |
| Expected | Restricted Unix socket, or SSH/mTLS solely on management network |
| Observed | Host has Unix socket; daemon TCP listener check pending |
| Evidence | `docker context ls`, `ss -ltnp`, reviewed daemon config |
| Result | `MANUAL_REVIEW` until all listeners and firewalls are verified |
| Impact | API could control the host if exposed |
| Owner / due date | Platform owner / date per SLA |
| Remediation / test | Verify daemon configs, listeners, firewalls; re-measure |
| Exception | None or ID/temporary/approved |

**Every conclusion must state observation conditions**, e.g., "no daemon TCP listener observed on node X at time Y under privileges Z"—never "the API is definitely safe."

## 5. Control Group 1 — OS, Kernel, and Patching

### 5.1. What to Verify

- OS/distribution and version remain vendor-supported.
- **Running** kernel and installed kernel packages; whether reboot or node replacement is still pending to activate patches.
- Docker/`containerd`/CRI-O, `runc`/OCI runtime, and key networking/storage components.
- Vendor security advisories, patch SLAs, and policies for exploitable CVEs.
- Package origins and repository trust; updates via pipelines/immutable images where used.
- Patch management system and controlled restart/reboot schedules.

### 5.2. Read-Only Commands for Linux Hosts

```bash
uname -a
uname -r
cat /etc/os-release
date -u
```

Inspect runtime if present:

```bash
docker version
docker info --format 'Name={{.Name}} SecurityOptions={{json .SecurityOptions}}'
```

On `containerd`/CRI-O, use pre-installed node tools when authorized; never install packages or alter services in a lab just to make a report look complete.

### 5.3. Never Score CVEs Mechanically by `uname -r`

Distro vendors frequently **backport** CVE fixes into kernel packages keeping an older upstream major version string. Meanwhile, an updated kernel package installed on disk may still leave an unrebooted host running the older kernel.

Combine measurements:

1. `uname -r` of the live running kernel.
2. Actual installed kernel package version/build per distro.
3. Vendor advisories and backport status.
4. Evidence of applied reboots or node replacements.
5. CVE conditions: feature enabled, syscall reachable, user namespaces/capabilities/seccomp, exposure.

Likewise, image scanners scanning userspace packages **do not replace** host kernel inventories. In DevSecOps, image/SBOM security and host patch management are complementary control streams.

### 5.4. Status and Prioritization

A host missing a patch for a critical kernel CVE reachable from containers differs sharply from a host running an older version string with a confirmed vendor backport. Never rely on context-free scanner CVE counts.

| Finding | Additional Check | Remediation Path |
|---|---|---|
| Kernel package patched yet old build running | Pending reboot/drain? | Node rollout/reboot per runbook |
| Runtime version carries an advisory | Patched/backported by distro/vendor? | Upgrade runtime, test, re-measure |
| Unsupported OS | Valid upgrade path available? | Replace node/image or schedule migration |
| Missing kernel inventory | Tool lacked permissions or wrong host? | Complete asset metadata; never score PASS |

## 6. Control Group 2 — Host Identity and Administrative Privileges

### 6.1. Accounts, `sudo`, and Docker Group Access

Container hosts typically hold powerful privilege groups: `root`, `sudo`/`wheel`, and the `docker` group in rootful mode. With full Docker Engine API access, a user allowed onto the rootful Unix socket effectively wields high host admin capability.

Checks:

- Are admin accounts individual/managed identities or shared?
- Does privileged access enforce MFA/bastion, approvals, and logging?
- Does the `docker` group contain unnecessary members?
- Do CI/service accounts hold `sudo` or Docker socket rights outside their duties?
- Are provisioning, revocation, and periodic access reviews enforced?

Observation commands:

```bash
id
getent group docker
getent group sudo
getent group wheel
```

Not every distro has all three groups; empty output is **neither automatic PASS nor FAIL**. Rights can also derive from `sudoers`, policy services, or remote API credentials.

### 6.2. SSH and Administrative Ports

Inspect effective configuration rather than reading a single line in a file:

- Is direct root SSH login genuinely required?
- Does password authentication align with the threat model and MFA?
- Are host keys and user keys governed/rotated, with server identity verified?
- Are source networks, bastions, jump hosts, and time-bound access enforced?
- Are session/auth logs preserved for incident tracing?

Directives like `PermitRootLogin`, `PasswordAuthentication`, and `AllowUsers` can be overridden via `Include` or `Match` blocks. Thus, `grep` on one config file **cannot confirm effective state**. When authorized, inspect effective config matching your OpenSSH version and connection context.

**Never** alter SSH config on a remote host without a fallback channel: one typo can lock out administration.

## 7. Control Group 3 — Docker Daemon and Management API

### 7.1. Which Endpoints Are Reachable?

Docker Engine typically uses a local Unix socket, yet may also expose SSH contexts, unencrypted TCP, TCP/TLS, or TLS/mTLS. On Docker Desktop, the Linux daemon runs in a VM; on Kubernetes, Docker Engine may not exist at all.

Observe:

```bash
docker context ls
docker context show
docker version
ls -l /var/run/docker.sock
ss -ltnp
```

These commands are **read-only observations on an authorized Linux host**. If Docker CLI targets a remote daemon, `ss` on the workstation reveals nothing about the remote daemon's listeners.

### 7.2. Requirements to Assess

| Control | Expected per Many Baselines | Caveat |
|---|---|---|
| Restricted socket permissions | Only approved users/groups/agents reach API | Full rootful API is very high privilege |
| Remote TCP API | Unexposed unless needed; if needed, SSH or TLS/mTLS + network restrictions | TLS protects channel/identity; does not restrict API actions |
| No Docker socket in web apps | Removes daemon API path from business workloads | `:ro` on socket mounts does not make the API read-only |
| No default `--privileged` | Minimizes container kernel/host privileges | Agent exceptions need owners and reviews |
| Managed daemon config | IaC/versioned, strict file perms, rollback | `daemon.json` can conflict with systemd `-H` flags |
| Daemon audits and updates | Version/lifecycle evidence and event logs | `docker events` does not necessarily identify API callers |
| Rootless where fitting | Reduces daemon/process host privileges | Shared kernel; user-owned data still needs protection |

### 7.3. Rootful, Rootless, `userns-remap`

- **Rootful:** daemon runs privileged, so any socket/API access is high-privilege management.
- **Rootless:** daemon runs under an unprivileged user, reducing host impact; API still controls that daemon's data/workloads.
- **`userns-remap`:** maps container UIDs/GIDs, yet the daemon remains rootful and the Docker socket gets no built-in RBAC.

A container running `--user 10001` **does not mean** the daemon is rootless.

### 7.4. Assessment Pitfalls

If `docker context ls` shows remote SSH, do not mark FAIL because `docker.sock` is absent locally—inspect the daemon host. Conversely, seeing no TCP 2375 **is insufficient** to PASS "Docker API unexposed": the daemon could use another port, a reverse proxy, or an overly permissive socket.

## 8. Control Group 4 — Linux Kernel Controls and LSMs

### 8.1. Defense Layers to Review

| Mechanism | Role | Evidence / Test |
|---|---|---|
| PID/mount/network/user namespaces | Isolates views and resource scopes | `/proc/<pid>/ns/*`, runtime/Pod specs |
| Cgroups v1/v2 | Bounds CPU, memory, PIDs, I/O | Runtime resources / cgroup stats |
| Linux capabilities | Limits privileged kernel operations | `CapEff`, Pod capabilities, `docker inspect` |
| `no_new_privs` | Blocks privilege gain across `execve()` | `NoNewPrivs`, `allowPrivilegeEscalation` |
| Seccomp | Filters system calls | `Seccomp`, active `RuntimeDefault`/custom profiles |
| AppArmor / SELinux | Mandatory Access Control | Loaded/enforcing state, process profiles/contexts |
| Read-only rootfs | Blocks writes to container root filesystem | Docker `HostConfig`, Pod `securityContext` |
| User namespaces / rootless | Remaps identities / reduces daemon privileges | UID maps, engine config/rootless state |
| Runtime patches | Fixes OCI/runtime/kernel flaws | Versions, advisories, rollout records |

Verify controls **are enforced on target processes/workloads**, not merely installed as host packages.

### 8.2. Safe Inspection Commands

```bash
# On a suitable Linux host or lab process
grep -E '^(CapEff|CapBnd|NoNewPrivs|Seccomp):' /proc/self/status
cat /proc/self/uid_map
readlink /proc/self/ns/pid
readlink /proc/self/ns/user
```

Output describes **the shell process running the command**, not all containers. To assess workloads, inspect the target process/namespace within granted permissions.

Host SELinux/AppArmor:

```bash
getenforce
sestatus
aa-status
```

Never treat "command not found" as proof the host lacks protection: the distro may use another LSM or omit admin tools. Conversely, installed tools do not prove policies are **enforcing** or applied to workloads.

### 8.3. Kernel `sysctl` Parameters Require Use-Case Context

Parameters commonly reviewed in Linux hardening:

| Parameter | Common Purpose | What to Avoid |
|---|---|---|
| `kernel.kptr_restrict` | Reduces kernel pointer address leaks across select interfaces | Do not assume it blocks every kernel info leak |
| `kernel.dmesg_restrict` | Restricts reading kernel ring buffer by privilege | Do not break valid observability without an alternative |
| `kernel.yama.ptrace_scope` | Restricts `ptrace` per Yama LSM if present | Not every distro enables Yama |
| `kernel.unprivileged_bpf_disabled` | Controls unprivileged eBPF per kernel semantics | Valid names/values depend on kernel version |
| `net.ipv4.ip_forward` | Forwards IPv4 packets across host | **Never blindly set 0** on container bridge/CNI nodes |
| `net.ipv4.conf.all.accept_redirects` | Controls ICMP redirects per stack/config | Account for routing use cases, namespaces, and IPv4 |
| `fs.protected_symlinks` | Mitigates certain symlink attacks in sticky directories | Does not replace file permissions/LSM |

Observe **without changing**:

```bash
sysctl kernel.kptr_restrict
sysctl kernel.dmesg_restrict
sysctl kernel.yama.ptrace_scope
sysctl kernel.unprivileged_bpf_disabled
sysctl net.ipv4.ip_forward
```

Some keys return "cannot stat" on unsupported hosts/kernels/namespaces; mark `N/A` or `UNKNOWN` with exact rationale. **Never hardcode one "safe" value** when it conflicts with CNI, eBPF monitoring, or kernel/vendor guidance.

## 9. Control Group 5 — Network and Management Plane

### 9.1. Things to Separate Clearly

- **Docker API / SSH / kubelet management endpoints:** must stay restricted to management networks.
- **Container published ports:** apps exposed via `-p` or Service/Ingress; never confuse with the daemon API.
- **Host firewalls:** `iptables`/`nftables` and cloud security groups jointly govern reachability.
- **Container networking:** Docker bridges/CNIs commonly need IP forwarding, masquerading, or routing rules.
- **Egress:** evaluate image pulls, registries, DNS, telemetry, cloud APIs, and external traffic.
- **Kubernetes NetworkPolicy:** restricts Pod flows per CNI; does not protect a mounted Docker Unix socket.

### 9.2. Controlled Observation

```bash
ip -brief address
ip route show
ss -ltnp
```

Never run public port scans or probe out-of-scope hosts. For firewalls:

- Where permitted, admins inspect rulesets with `nft`/`iptables` under required privileges.
- Rulesets disclose sensitive internal topology/IPs—redact before sharing.
- Reachability conclusions must combine **network paths**, host firewalls, cloud security groups, reverse proxies, and local socket forwarding.

### 9.3. Why Some "Hardening Tweaks" Cause Outages

For example, `net.ipv4.ip_forward=0` suits a non-routing server, yet a Docker bridge or Kubernetes CNI node may **require IP forwarding**. Applying checks lacking applicability breaks Pod traffic or image registry access. When assessing:

1. Record the node's network role.
2. Verify CNI/`iptables`/`nftables` dependencies.
3. Match against a baseline built for that exact node role.
4. Plan connectivity tests and rollbacks.
5. Apply only inside change windows.

**True hardening means targeted risk reduction, not maximizing disabled flags.**

## 10. Control Group 6 — Filesystem, Volumes, and Host Data

### 10.1. Assets to Govern

- Docker data root or container runtime data directories.
- Daemon sockets, service configs, SSH host/user keys, registry pull credentials.
- Volume paths, `hostPath`, and bind mounts granted to containers.
- Secrets stores and backups.
- Filesystem mount flags, ownership, and ACLs.
- SELinux file labels where SELinux is active.

### 10.2. Illustrative Read-Only Checks

```bash
# On a Linux host with read permissions:
ls -ld /var/lib/docker
ls -l /var/run/docker.sock
stat -c '%a %U:%G %n' /var/run/docker.sock

# Inspect mount table without modifying:
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS
```

`/var/lib/docker` may not exist under rootless/remote daemons or custom data roots. If access is denied, record `UNKNOWN` and request approved inventory channels; **never run `chmod`/`chown`** just to gather evidence.

### 10.3. Volumes, Bind Mounts, and Runtime Sockets

| Configuration | Risk | Control |
|---|---|---|
| `hostPath`/bind mount of `/` or `/etc` | Exposes/alters host filesystem | Ban or strictly narrow exceptions; prefer scoped volumes |
| Writable bind mount into app | App RCE can modify permitted host data | Non-root, read-only where possible, ACLs/SELinux |
| Docker socket mount | App can invoke daemon API if permitted | Keep out of business apps; separate agent/control plane |
| Secrets in image/ENV | Credentials leak in images or process metadata | Secrets manager, build secrets, rotation |
| Unencrypted / wide-perm backups | Exposes sensitive volumes/keys | Encryption, access control, retention, restore tests |
| Unneeded writable rootfs | Allows tampering/persistence in writable layer | `readOnlyRootFilesystem` / `--read-only` where viable |

Never equate `:ro` on a Unix socket with a **read-only API**. It does not constrain HTTP methods or operations accepted by the daemon.

## 11. Control Group 7 — Logging, Auditing, Monitoring, and Response

### 11.1. More Than Just "Logs Exist"

Verify:

- Are host logins, `sudo`/SSH, and daemon startup/config edits logged?
- Are Docker events and container lifecycle audits captured appropriately?
- Are process execs, runtime socket access, network flows, and kernel anomalies observable?
- Can events correlate **host, timestamp, user identity, container ID, Pod UID, and image digest**?
- Where are logs stored, who can edit/delete them, and what is the retention?
- Are alerts and runbooks ready to act on drift or IOCs?

### 11.2. Status Observation Commands

```bash
# Depends on distro / service manager:
systemctl status docker --no-pager
systemctl status auditd --no-pager
journalctl -u docker --since "1 hour ago" --no-pager
```

Not every host runs `systemd` or `auditd`. Docker Desktop/remote contexts and agent logs follow different paths; document true observability coverage. **Never share raw logs** containing tokens, internal hostnames/IPs, registry credentials, or sensitive payloads.

### 11.3. Limits of `docker events`

```bash
docker events --since 10m --until 1s \
  --format '{{.Time}} {{.Type}} {{.Action}} {{.Actor.ID}}'
```

This provides a useful API/runtime timeline yet **does not reliably identify the principal** calling the Docker Engine API. Correlate with SSH/TLS identities, proxy logs, host audits, CI job records, change tickets, and registry audits.

### 11.4. Responding When a Baseline Control Fails

A `FAIL` finding may stem from:

- **Configuration drift** after out-of-band edits outside IaC.
- **Regression** following runtime/OS/image upgrades.
- **Undocumented or expired exception**.
- **Compromise indicator** (e.g., new Docker API listener on a public interface).
- **False positive** from a scanner reading the wrong host or ignoring backports.

Triage by urgency and risk; never fix production blindly with an unreviewed shell one-liner from a benchmark.

## 12. Building a Verifiable Host Hardening Matrix

### 12.1. Illustrative Control Set

The table below is a **sample baseline** for a rootful Linux Docker production host—not a copy of a specific versioned benchmark. Platform/security teams must tailor it to exact OS and use cases.

| Control | Expected | Evidence | Risk if Unmet |
|---|---|---|---|
| HOST-01 | Supported OS/kernel/runtime patched within SLA | Vendor advisories + package/running kernel | Exploitable kernel/runtime flaws |
| HOST-02 | Root/`sudo`/`docker` group granted only to approved users/agents | Identity inventory, groups/policies | Unauthorized full host/API access |
| HOST-03 | SSH/admin channels enforce auth and network restrictions | Effective SSH settings, auth/network logs | Unauthorized management |
| HOST-04 | Docker API exposes no unprotected TCP | Daemon config, listeners, firewalls | Host control via API |
| HOST-05 | Unix socket owner/group/mode meets internal standard | `stat`, ACLs/policy | Rogue clients invoke daemon |
| HOST-06 | No runtime sockets mounted into business apps | Deploy manifests and runtime mounts | Boundary bypass via daemon API |
| HOST-07 | SELinux/AppArmor/seccomp active and enforced | LSM state, process profiles, audits | Weakened runtime isolation |
| HOST-08 | No broad default `privileged`/host mounts | Container/Pod inspect, admission | Host filesystem/kernel exposure |
| HOST-09 | Cgroup resource limits and tracking per workload | Deploy config, cgroup metrics | Host resource exhaustion |
| HOST-10 | Management network and ingress/egress controlled | Listeners, firewalls/CNI, network tests | Lateral movement / exposure |
| HOST-11 | Tamper-resistant logs/audits with proper retention | Log pipeline, IAM, alerts, audit samples | Impaired detection and forensics |
| HOST-12 | Docker data root, secrets, registry credentials protected | Ownership/ACLs, secret store audits | Image/volume/key leaks |
| HOST-13 | Backups and recovery tested | Backup records, restore evidence | Unrecoverable post-incident |
| HOST-14 | Configuration drift monitored and exceptions time-bound | IaC commits, scanner diffs, exception log | Prolonged unplanned deviations |

### 12.2. Illustrative Status Matrix

| Control | Expected | Hypothetical Observed | Result | Notes |
|---|---|---|---|---|
| HOST-01 | Kernel within SLA | Package updated, running kernel unrebooted | **FAIL** | Schedule node rollout/reboot and re-measure |
| HOST-02 | `docker` group restricted to approved people | Legacy CI service account still listed | **FAIL** | Review privileges and related assets |
| HOST-04 | No unencrypted TCP API | No 2375 seen, daemon flags & firewall unreviewed | **MANUAL_REVIEW** | Insufficient evidence |
| HOST-05 | Restricted socket rights | Owner/group/mode match policy | **PASS** | Check ACLs too if policy requires |
| HOST-06 | No socket mount in apps | Runtime inventory finds socket in dashboard | **FAIL** | High priority due to host admin path |
| HOST-07 | SELinux enforcing or baseline LSM | Ubuntu AppArmor active, no SELinux | **N/A** for SELinux specifically | Assess AppArmor per Ubuntu baseline |
| HOST-11 | Logs shipped centrally | Lacked permission to inspect collector | **UNKNOWN** | Never default to FAIL without evidence |
| HOST-13 | Tested restores | Backups exist, no recent restore drill | **FAIL** if baseline mandates test | Execute drill per runbook |

When computing compliance scores, score PASS solely across **applicable and assessed** controls; report `UNKNOWN`, `N/A`, and exceptions separately to avoid masking coverage gaps.

### 12.3. Evidence Quality

Conclusion validity depends on:

- **Right asset:** daemon host rather than a random workstation.
- **Right timing:** post-change/rollout with UTC timestamps.
- **Right source:** effective live config and state, not just desired YAML.
- **Full scope:** all relevant listeners, mounts, containers, node pools, and identities.
- **Reproducibility:** command/collector versions, policy versions, and interpretation rules.
- **Safety:** secrets redacted, access restricted, evidence stored properly.
- **Tamper awareness:** weigh telemetry trustworthiness if host compromise is suspected.

Marking "PASS" by grepping a config file that runtime flags override is poor evidence.

## 13. Classifying Deviations and Avoiding False Conclusions

### 13.1. What Is Configuration Drift?

**Configuration drift** is divergence between running host configuration and the approved state. Examples:

- An engineer temporarily enables SSH password login during an incident and forgets to revert.
- A CI script alters Docker socket group ownership or adds a service account to `docker`.
- After a runtime upgrade, an old systemd drop-in makes the daemon open an unintended TCP listener.
- A new node launches from an image lacking updated audit agents despite updated IaC.
- An operator edits `sysctl` live; after the next reboot, values revert away from expectations.

Drift is not always malicious—it can reflect valid emergency ops not yet backported to IaC. Even so, **evidence and change approvals** are needed to tell them apart.

### 13.2. False Positives, False Negatives, and Missing Evidence

| Situation | Assessment Error | Fix |
|---|---|---|
| Scanner sees older kernel version, misses vendor backport | False positive | Cross-check distro advisories and package builds |
| Scanner sees installed kernel package, ignores running kernel | False negative | Verify active kernel and reboot status |
| Inspecting workstation `docker.sock` while context uses remote SSH | Wrong asset | Inspect the actual daemon host |
| `getenforce` absent on Ubuntu/AppArmor | `N/A`/`UNKNOWN` misscored as `FAIL` | Confirm active LSM and distro-matched baseline |
| Port 2375 absent | False negative if API uses another port | Check daemon config, all listeners, proxies/firewalls |
| `docker inspect` shows no limits, yet host policy sets elsewhere | Needs review | Inspect true runtime/cgroup/orchestrator policies |
| `daemon.json` omits `hosts`, yet systemd `-H` opens TCP | False negative | Check effective flags, units, and drop-ins |
| Logs exist locally yet agent stopped shipping centrally | False positive "auditing OK" | Test retention/collection and alerting pipelines |
| AppArmor package installed, yet workload profile is `unconfined` | False positive "LSM enforced" | Check active profiles per process |

### 13.3. Why Score Percentages Alone Cannot Drive Decisions

A host scoring 95% PASS while exposing **one unauthenticated Docker API to untrusted networks** carries higher risk than an 85% PASS host whose gaps sit in minor controls.

Compliance percentages help track trends, yet security prioritization also weighs:

- Real-world exposure.
- Assets on the host (production secrets, co-located workloads, registry credentials).
- Privileges of exploitable principals.
- Current exploitability and compensating controls.
- Fleet count and recurrence of the deviation.
- Detection, containment, and recovery readiness.

**Security conclusions must rest on attack paths and evidence, not checkbox ratios.**

## 14. Prioritizing Remediation by Risk and Operational Impact

### 14.1. Simple Qualitative Ranking Model

Teams can apply a qualitative model:

- **Exposure (E):** who can reach the endpoint or resource?
- **Privilege/impact (I):** how far can exposed rights affect hosts/clusters?
- **Likelihood (L):** how realistic are exploitation prerequisites?
- **Compensating controls (C):** are firewalls, mTLS, or other policies actively reducing risk?
- **Operational dependency (D):** could remediation break workloads or lock out admins?

An illustrative **Priority = E × I × L** (scales 1–5) can help sort backlog items alongside C/D and governance priorities. Never present this score as CVSS or an official CIS/NIST formula.

| Hypothetical Finding | E | I | L | Product | Recommendation |
|---|---:|---:|---:|---:|---|
| Unauthenticated Docker TCP API on shared management network | 5 | 5 | 4 | 100 | Top priority: close exposure and check for compromise |
| Web container mounts rootful Docker socket | 4 | 5 | 4 | 80 | High priority: redesign architecture instead of `:ro` |
| Running kernel unpatched for container-reachable CVE | 4 | 5 | 3 | 60 | Check advisory/exploitability; patch/replace node promptly |
| Non-baseline `sysctl` for unused feature | 1 | 2 | 1 | 2 | Review applicability before changing |
| Broad perms on backup file containing no sensitive data | 2 | 2 | 2 | 8 | Tighten perms and verify contents |

E/I/L numbers are **illustrative**, not live machine metrics. Severe findings may need immediate containment outside normal patch cycles.

### 14.2. Change and Testing Matrix

| Remediation Type | Dependencies | Pre-Rollout Tests | Rollback |
|---|---|---|---|
| Revoke `docker` group membership | Which users/runners rely on socket | Run jobs with narrower rights; test logins and builds | Temporarily restore approved rights only if genuinely required |
| Close Docker TCP API listener | Existing remote admin clients | Verify SSH/mTLS fallback; firewalls | Approved fallback management channel |
| Tighten SELinux/AppArmor policies | App filesystem/network/process behavior | Smoke/integration tests + audit denials | Revert signed/approved profiles/policies |
| Edit network `sysctl` | Docker bridges/CNIs/load balancers | DNS, Pod-to-Pod, ingress/egress, node routing | Revert version-controlled config |
| Upgrade kernel/runtime | Workloads, devices/CNI/storage, downtime | Canary node, drain, restart, health checks | Replace node/image per release plan |
| Migrate to rootless | Storage, networking, ports, cgroups, volume access | Functional/regression/performance tests | Controlled revert to prior runtime design |
| Reduce host mounts/`privileged` | App/agent filesystem/capability needs | Feature tests and security policy tests | Time-bound exception with owner/expiry |

Crucially, **be ready to roll back a hardening change that causes an outage** without reverting permanently to an insecure baseline. Exceptions must remain temporary and monitored.

## 15. Baseline-as-Code, IaC, and Change Control

### 15.1. From Prose Documents to Verifiable Configurations

Deploy and validate baselines via code where fitting:

- **Golden images** or immutable node images pre-hardened.
- Version-controlled Terraform/Ansible/`cloud-init` or config management.
- Policy-as-code for Docker/Kubernetes deployment specs.
- CI checks scanning IaC manifests, secrets, and daemon/socket exposures.
- On-node collectors reading state and shipping timestamped reports.
- Drift alerts, especially for high-impact controls.
- Automated tracking of exception owners and expirations where supported.

Never run automated hardening scripts that **apply every benchmark fix blindly** in production without knowing effects on kubelet, networking, storage, and admin access.

### 15.2. Machine-Readable Assessment Reports

Illustrative YAML report schema (not a mandatory standard):

```yaml
assessment:
  asset_id: lab-node-01
  environment: lab
  assessed_at_utc: "2026-12-14T00:00:00Z"
  baseline:
    name: "Organization Linux Container Host Baseline"
    version: "1.2.0"
    source_reference: "Approved CIS/vendor mappings"
  collector:
    mode: "read-only"
    scope: "host-and-docker-engine"
controls:
  - id: HOST-API-01
    applicability: applicable
    requirement: "Do not expose unauthenticated Docker Engine API"
    expected: "Only approved Unix socket/SSH/mTLS endpoint"
    observed: "Unix socket found; TCP ownership pending review"
    evidence_ref: "evidence/host-api-01-redacted"
    result: MANUAL_REVIEW
    owner: platform
    next_action: "Validate daemon flags, network policy, listeners"
  - id: HOST-PATCH-01
    applicability: applicable
    requirement: "Running kernel within approved patch SLA"
    expected: "Vendor patched kernel running"
    observed: "New kernel package installed; running kernel not yet replaced"
    evidence_ref: "evidence/kernel-status-redacted"
    result: FAIL
    owner: platform
    next_action: "Schedule node replacement and re-assessment"
```

Values, dates, and hostnames are examples. In real environments, reference evidence in secure storage and **never embed raw secrets inside YAML reports**.

### 15.3. Version Everything Relevant

An assessment is meaningful only when tracking:

- Baseline/benchmark versions and individual exceptions.
- Collector/script versions and execution flags.
- Live OS/kernel/runtime versions at observation time.
- IaC or golden image commit/digest.
- UTC timestamp, node ID, and environment.
- Identity of the collecting person/tool.
- Post-remediation verification results.

This shows whether a finding shifted because of **host drift** or a **baseline version upgrade**.

## 16. Exceptions and Compensating Controls

### 16.1. Not Every `FAIL` Fixes the Same Way

Some controls clash with legitimate technical requirements:

- Network nodes must enable IP forwarding for CNIs.
- Monitoring agents may genuinely require special capabilities or host namespaces.
- Cloud-managed node pools disallow direct edits to system service files.
- Legacy apps may need features incompatible with rootless mode.
- Logs holding sensitive data may carry distinct retention mandates.

Never abuse `N/A` to hide an applicable yet inconvenient control. Record **`ACCEPTED_EXCEPTION`** or a remediation plan with a risk owner, compensating controls, and expiration date.

### 16.2. Sample Exception Record

```text
Exception ID:     EX-HOST-2026-017
Control:          HOST-07 - SELinux/AppArmor confinement
Asset/Scope:      one approved legacy node pool
Reason:           specific driver compatibility limitation
Risk:             broader filesystem/process access than baseline
Compensating:     isolated node pool, strict ingress/egress, reduced privileges
Evidence:         driver logs, policy denials, feature tests
Owner:            platform/security approvers
Approved until:   <explicit expiry date>
Review trigger:   runtime/kernel/driver upgrade or any security incident
Exit criteria:    driver and workload pass confinement tests
```

Illustrative template. **An exception does not turn a finding into PASS.** It documents that the organization acknowledges and actively governs the risk with a time limit.

### 16.3. Compensating Controls Are Rarely Full Equivalents

Examples:

- Firewalls around a Docker TCP API shrink exposure yet **cannot replace** TLS authentication if a client inside the allowed zone is compromised.
- Rootless daemons lower host privileges yet **cannot replace** API authorization or secret protection.
- Seccomp blocks select syscalls yet **cannot guarantee** kernel bug immunity.
- Dedicated node pools shrink blast radius yet do not patch application RCE.
- Immutable images aid recovery yet cannot replace monitoring or incident response.

Document **residual risk** after compensating controls instead of claiming they "fully resolve" the gap.

## 17. Lab 1 — Profiling the Host and Selecting an Applicable Baseline

### 17.1. Safety Preconditions

Perform on a lab Linux machine or internal asset where you are **authorized to view configs**. Commands only **read**—never edit OS, daemon, service, `sysctl`, or firewall settings.

Confirm first you are on the **daemon host**, not just a workstation holding the Docker CLI. On Docker Desktop, note the Linux VM kernel and any node inspection limits.

### 17.2. Gathering Inventory

```bash
hostname
date -u
uname -r
cat /etc/os-release
id
docker context show
docker version
```

If Docker CLI/daemon is absent, mark Docker-specific checks `N/A` and inspect the actual runtime within scope; never install Docker solely to run a benchmark.

### 17.3. Exercise

Fill out the table:

| Field | Lab Value to Record |
|---|---|
| Asset ID / host role | ... |
| OS/distro release | ... |
| Running kernel | ... |
| Runtime/engine | ... |
| Rootful/rootless evidence | ... |
| Network zone | ... |
| Applicable baseline | ... |
| Baseline version/profile | ... |
| Node owner? | ... |
| Justified N/A control groups | ... |

**Question:** if Docker CLI connects to a remote daemon over SSH and the workstation kernel differs from the Docker host kernel, which kernel must be compared against the Docker host baseline? Why?

**Pass criterion:** accurately identifies the assessed host without blending client and server attributes.

## 18. Lab 2 — Auditing Daemon API and Socket Rights (Read-Only)

### 18.1. Observation

On a lab Linux host with rootful Docker, or adapted to your runtime:

```bash
docker context ls
docker context show
docker info --format 'Name={{.Name}} SecurityOptions={{json .SecurityOptions}}'

ls -l /var/run/docker.sock
stat -c '%A %U:%G %n' /var/run/docker.sock
getent group docker
ss -ltnp
```

Commands may return platform/permission errors—record exact results rather than opening sockets or changing modes. If Docker context targets a remote daemon, local `ss` and `stat` do not replace server evidence; inspect the target host within authorized scope.

### 18.2. Self-Assess Three Controls

| Control | Requirement | Evidence to Record |
|---|---|---|
| HOST-API-01 | No reachable unauthenticated Docker TCP API | Daemon host listeners/configs/firewalls |
| HOST-API-02 | Docker socket rights limited to approved principals | Mode, group, ACLs, memberships |
| HOST-API-03 | No runtime socket mounted into unneeded apps | Deploy/Compose manifests, runtime mounts |

For HOST-API-01, **absence of port 2375 is insufficient for PASS**. Cross-check daemon flags, listener ownership, network reachability, and alternate endpoints/proxies.

### 18.3. Interpretation Exercise

A host shows `root:docker` socket mode `0660`, yet the `docker` group includes an obsolete CI account. HOST-API-02 can **FAIL** despite clean file mode bits because the baseline mandates **approved membership**. The proper fix is tracing CI dependencies and revoking per workflow—never widening socket permissions.

## 19. Lab 3 — Kernel Controls, LSMs, and Resource Isolation

### 19.1. Read-Only Commands

```bash
uname -r
sysctl kernel.kptr_restrict
sysctl kernel.dmesg_restrict
sysctl kernel.yama.ptrace_scope
sysctl net.ipv4.ip_forward

grep -E '^(CapEff|NoNewPrivs|Seccomp):' /proc/self/status
cat /proc/self/uid_map
```

If SELinux/AppArmor tools exist:

```bash
getenforce
sestatus
aa-status
```

Depending on distro, certain tools or `sysctl` keys do not exist. Record that **explicitly** without converting gaps into PASS or FAIL.

### 19.2. Comparison Exercise

| Observation | Analysis Needed |
|---|---|
| `kernel.dmesg_restrict` holds a value | Does it match this kernel/distro baseline? Any monitoring agent impact? |
| `kernel.yama.ptrace_scope` missing | Does host include Yama LSM? Is the control applicable? |
| `net.ipv4.ip_forward=1` | Does host route or run CNI? Never auto-FAIL if forwarding is required |
| `NoNewPrivs: 0` in host shell | Reflects the inspecting shell, not whether containers lack NNP |
| SELinux Disabled while AppArmor active | Which LSM does the distro baseline require? Check live workload profiles |
| `uid_map` shows identity mapping | Does the process use a separate user namespace? Are you inspecting the right process? |

**Question:** why does inspecting `/proc/self/status` in a host shell fail to prove a production Pod enforces seccomp `RuntimeDefault`? Answer using **process scope and runtime context**.

## 20. Lab 4 — Reviewing Container Runtime Hardening

### 20.1. Running a Restricted Lab Container

On a **lab** Docker Engine authorized to create containers, use BusyBox to observe basic state:

```bash
docker run --rm \
  --name host-hardening-review \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --network none \
  --pids-limit 64 \
  --memory 128m \
  busybox:1.36 \
  sh -c 'id; uname -r; grep -E "^(NoNewPrivs|CapEff|Seccomp):" /proc/self/status'
```

This runs a short-lived process opening zero ports, mounting zero sockets, and holding zero privileges. Run only in labs; it modifies no host security settings.

### 20.2. Separating Host from Workload

| Check | Enforcement Layer |
|---|---|
| Docker `--user 10001` | In-container process identity |
| `--cap-drop ALL` | Container capability sets |
| `no-new-privileges` | Blocks privilege gain on `exec` |
| `--pids-limit` | PIDs cgroup resource cap |
| `--read-only` | Container rootfs writability |
| `--network none` | Network namespace / lab isolation |
| `uname -r` | Daemon host Linux kernel |
| Docker Engine version / daemon config | Host/runtime control plane |
| Host patch advisories | Kernel/runtime vulnerability management |

**Question:** if all container flags are tight yet the host exposes an unauthenticated Docker TCP API, is hardening complete? No: the API control plane sits outside those process-level flags.

## 21. Lab 5 — Writing an Assessment Report with Exceptions

### 21.1. Hypothetical Scenario

A production host running rootful Docker reports:

- Kernel package updated, node not yet rebooted.
- Docker socket owner/group/mode match standard, yet an unused account remains in `docker`.
- No TCP 2375 listener seen; systemd flags and firewall evidence missing.
- A monitoring container mounts the Docker socket to collect events.
- SELinux is enforcing and audit agent runs, yet confinement on the monitoring container is unverified.
- Backups run daily with no restore test in the past quarter.

### 21.2. Task

Assess at least six controls in table form:

| Control | Expected | Observed | Applicability | Result | Evidence Gap | Risk | Next Action |
|---|---|---|---|---|---|---|---|
| Host kernel patched | Patched kernel running | New package, kernel unrebooted | Yes | FAIL | Running version/advisory | High per CVE | Replace/reboot node per runbook |
| Docker group least privilege | Approved members only | Stale account still in group | Yes | FAIL | Account/job ownership | High | Revoke and audit logs |
| Docker API exposure | No unauthorized API path | No 2375 observed | Yes | MANUAL_REVIEW | Full listeners/config/network | High if public | Inspect all endpoints |
| Socket mount policy | No full API granted to apps | Monitoring container mounts socket | Yes | MANUAL_REVIEW/FAIL | Justification + AuthZ/architecture | High | Switch telemetry or govern agent |
| LSM effective | Policy applied to workloads | Host SELinux enforcing | Yes | MANUAL_REVIEW | Process context/profile/audits | Medium | Measure process context |
| Recovery test | Recent restore test | Untested this quarter | Yes | FAIL if required by baseline | Recovery record | High for availability | Run restore drill |

Training data only. **Never** treat example statuses as live host findings.

### 21.3. Hypothetical Deliverable

Learners write a report including:

1. Host identity and baseline version/profile.
2. Control table with expected/observed/applicability/status.
3. At least one `UNKNOWN` or `MANUAL_REVIEW` control documenting its evidence gap.
4. Top three high-priority findings with rationale.
5. Remediation owners, rollback feasibility, and test plans.
6. One sample exception where immediate change is blocked.
7. Re-measurement plan and drift metrics.

**Pass criterion:** another reviewer can audit conclusions directly from stated evidence and assumptions rather than merely reading red/green cells.

## 22. Lab 6 — Analyzing a Hardening Change Plan Without Causing an Outage

### 22.1. Anti-Pattern for Paper Review

A proposed hardening script reads:

```bash
# DO NOT RUN: anti-pattern example that can disrupt a node.
sysctl -w net.ipv4.ip_forward=0
systemctl stop docker
chmod 666 /var/run/docker.sock
```

These commands illustrate **risky actions**, never execution instructions. They can break network forwarding, stop the Docker daemon, and make the socket world-writable.

### 22.2. Questions

1. With Docker bridges or Kubernetes CNIs, what can toggling `ip_forward` break?
2. Is `systemctl stop docker` appropriate as a "default hardening" step?
3. Why does `chmod 666` contradict Docker API protection?
4. What tests are required before and after altering a networking `sysctl`?
5. What is a safer deployment method if a standard mandates tuning a kernel parameter?

### 22.3. Suggested Answers

- `ip_forward` may be essential for routing across network namespaces; never set 0 without tracing traffic paths.
- Stopping the daemon disrupts management operations or container lifecycles depending on setup; never follow context-free checklists.
- A world-writable socket opens Docker API access to many local processes; on a rootful daemon, impact is severe.
- Test DNS, Pod-to-Pod, ingress/egress, registry/image pulls, node readiness, firewall policies, and rollback.
- Use peer-reviewed IaC/golden images, canary rollouts, staging tests, rollbacks, and re-measurement—never mutate all nodes simultaneously.

## 23. Distinguishing "Compliance" from "Actual Security"

| Statement | Valid Conclusion |
|---|---|
| "Scanner reports 100% PASS." | Rules evaluated by the scanner passed at scan time; scope/evidence limits still remain. |
| "Docker socket mode is 0660." | Mode matches common baselines; still check group memberships, ACLs, and socket exposures. |
| "SELinux enforcing is enabled." | Host policy is enforcing per observed state; still check process domains/labels and exceptions. |
| "Seccomp `RuntimeDefault` is active." | One syscall-filtering layer is configured; does not block all kernel bugs or API misuse. |
| "Zero kernel CVEs in image scan." | Gives no data on host kernel; check node/advisories separately. |
| "Kernel package patched." | Still verify running patched kernel and reboot/node replacement state. |
| "Docker used only via SSH." | Management channel uses SSH, yet remote account's Docker socket rights still matter. |
| "Port 2375 is closed." | Does not prove no other listener or mounted socket exposes the API. |
| "Cloud provider manages the node pool." | Clarify shared responsibility, OS/image lifecycles, and org-controlled settings. |
| "Backups exist." | Restore viability unverified until audited tests validate actual RPO/RTO. |
| "Control is not applicable." | Record `N/A` with verifiable rationale; never fold quietly into PASS. |
| "Approved exception exists." | Time-bound risk governance in place; technical state remains a deviation. |

## 24. Continuous Monitoring and Post-Change Re-Assessment

### 24.1. When to Re-Run Assessments

A practical cadence triggers on:

- **Provisioning new hosts/nodes** or before images join node pools.
- **Kernel/runtime changes** and node reboots/replacements.
- **Edits to daemon configs, socket permissions, firewalls, or SSH**.
- **Deployment policy updates**, especially privileged containers and host mounts.
- **Changes to CI runners, registries, or secret provisioning**.
- **Scheduled organizational audit cycles** for governed controls.
- **Urgent security advisories** or suspected incidents/config drift.

No single cadence fits all systems; tune frequency to risk, infrastructure churn, and collector capacity.

### 24.2. Governance Metrics That Help

- **Coverage:** % of scoped hosts measured across applicable controls.
- **Known gaps:** counts of `FAIL`, `UNKNOWN`, `MANUAL_REVIEW`, and exceptions separately.
- **Critical exposure count:** verified high-risk daemon/API/management endpoints.
- **Patch compliance:** % of nodes running kernel/runtime versions within vendor SLA.
- **Mean time to remediate:** finding resolution times by severity.
- **Exception age:** overdue or unowned exceptions.
- **Drift recurrence:** findings reappearing post-rollout.
- **Recovery assurance:** % of scheduled backup/restore tests passing.
- **Evidence freshness:** whether latest captures still reflect production state.

Never game dashboard metrics at the expense of accuracy: a high PASS rate hiding unverified `UNKNOWN`/N/A items is untrustworthy.

### 24.3. Response Flow on Severe Drift

```mermaid
flowchart TD
    A["Collector detects drift / baseline violation"] --> B["Identify asset, timestamp, baseline version"]
    B --> C["Verify evidence and applicability"]
    C --> D{"Suspected exposure or compromise?"}
    D -->|"Unclear"| E["Check IaC/change records and re-measure"]
    D -->|"Yes / high risk"| F["Alert Security/SRE, contain exposure per IR runbook"]
    E --> G["Create finding + owner + risk rank"]
    F --> G
    G --> H["Staging/canary fix, rollback plan"]
    H --> I["Controlled rollout"]
    I --> J["Capture fresh evidence and close"]
    J --> K["Update baseline/IaC/exceptions and detection"]
```

### 24.4. What Must Follow an Incident?

If a host shows signs of Docker API abuse or kernel/node compromise, never just reapply configs and declare victory. Assess:

- Trustworthiness of logs/configs on the suspected compromised host.
- All containers/volumes and credentials sharing that daemon/node.
- Downstream changes to images, registries, CI/CD, or sibling hosts via credentials.
- Secret scope and rotation mandates.
- Need to **reimage the node from a trusted source**.
- Gaps missed by baselines/scanners needing updated detection.

An assessment is an **evidence source**, never a substitute for investigation and system recovery.

## 25. Common Misconceptions

| Misconception | Accurate Interpretation |
|---|---|
| "Applying the entire CIS benchmark makes us safe." | Must match exact version, profile, asset role, and applicability. |
| "100% compliance means unhackable." | Only proves checked controls met criteria within that assessed scope. |
| "Unable to read a control means FAIL." | May be `UNKNOWN` due to permissions, tools, or wrong host. |
| "N/A means PASS." | N/A means inapplicable with rationale; report separately. |
| "Upgrading kernel package means running kernel is patched." | Reboot or node replacement may be pending; verify active kernel. |
| "Image scanners catch all kernel CVEs." | Image scans and host kernel inventories operate at distinct layers. |
| "Rootless daemons need no API protection." | API still controls user/daemon resources potentially holding secrets. |
| "The `docker` group is an ordinary user group." | Full rootful daemon API access grants very high host privilege. |
| "`docker.sock:ro` allows only GET APIs." | Read-only filesystem mounts do not filter API calls sent through the socket. |
| "Port 2375 absent means Docker API is secure." | Alternate ports, remote proxies, or misconfigured Unix sockets may remain. |
| "Enabling AppArmor/SELinux confines all containers properly." | Verify active profiles/domains and policies per process. |
| "Every node should disable IP forwarding." | Docker networking and Kubernetes CNIs often require it. |
| "Host has systemd so every `systemctl` command applies." | Rootless, Desktop, immutable nodes, and other distros vary in service managers. |
| "One unreviewed remediation script is enough." | Kernel/network/daemon edits can cause outages; test and prepare rollbacks. |
| "Having backups equals recoverability." | Must test restores around workloads, RPO/RTO, and storage dependencies. |
| "Filing an exception closes the finding." | Exceptions have expirations, owners, and residual risks; never convert FAIL to PASS. |
| "No Docker means no runtime protection needed." | `containerd`/CRI-O/kubelet carry sensitive APIs, sockets, and policies too. |

## 26. Self-Assessment Checklist

Check off when able to **supply concrete evidence and accurate explanations**:

- [ ] I distinguish reference benchmarks from organization-adopted baselines.
- [ ] I document benchmark version/profile, OS/kernel/runtime versions, and host role.
- [ ] I verify the exact Docker host instead of confusing it with the CLI workstation.
- [ ] I distinguish `PASS`, `FAIL`, `N/A`, `UNKNOWN`, `MANUAL_REVIEW`, and `ACCEPTED_EXCEPTION`.
- [ ] I understand why kernel version checks must account for vendor backports and active running kernels.
- [ ] I treat root/`sudo`/`docker` group rights as management-plane hardening.
- [ ] I can inventory Docker sockets/listeners read-only without disrupting the daemon.
- [ ] I never treat socket mounts with `:ro` as read-only Docker APIs.
- [ ] I verify SELinux/AppArmor/seccomp/capabilities on actual running processes.
- [ ] I never force generic `sysctl` templates across nodes ignoring CNI/network roles.
- [ ] I know rootless, `userns-remap`, and non-root containers solve different problems.
- [ ] I include storage, backups, and image/registry credentials within host security.
- [ ] I can build a requirement/expected/observed/evidence/result/owner matrix.
- [ ] I evaluate scanner risks and false positives accurately.
- [ ] I can list three prerequisites before editing production kernel/daemon/network settings.
- [ ] I can explain exceptions, owners, expirations, and compensating controls.
- [ ] I completed at least two labs, capturing actual commands and outputs.
- [ ] I know how to track drift and re-verify after remediation.
- [ ] I distinguish benchmark compliance from full-lifecycle DevSecOps security.

### Short-Answer Review Questions

1. **How does a baseline differ from a benchmark?** Benchmarks are external references; baselines are control sets chosen and tailored by an organization for specific assets.
2. **Why must host role be known?** Kernel/network/daemon needs differ across standalone Docker hosts, CI runners, managed Kubernetes nodes, and workstations.
3. **If `/var/run/docker.sock` is absent, is the host safe?** Not necessarily; it may use rootless/remote daemons or another runtime.
4. **When is `N/A` valid?** When a control truly does not apply per verified architecture, backed by rationale and evidence.
5. **Why shouldn't `UNKNOWN` count as `PASS`?** Evidence is lacking to confirm the requirement is met.
6. **Does an older kernel version guarantee missing patches?** No; vendors backport fixes—check advisories and package builds.
7. **If a patched kernel package is installed, is the node patched?** Uncertain; verify the running kernel and reboot/replacement status.
8. **Is `net.ipv4.ip_forward=1` always `FAIL`?** No; CNI/bridge routing may require it; evaluate against a role-matched baseline.
9. **Is `docker.sock` mode `0660` sufficient?** No; review group memberships, ACLs, daemon rights, and socket mounts.
10. **With mTLS on the Docker API, is authorization unnecessary?** False; AuthN/transport does not restrict API operations per caller.
11. **Does rootless give containers separate kernels?** No for standard Linux containers; it lowers daemon privileges while sharing the kernel.
12. **Why is a PASS-percentage-only report inadequate?** It hides asset coverage, `UNKNOWN` gaps, exceptions, and critical exposures.
13. **Why do hardening changes need rollbacks?** `sysctl`/daemon/LSM edits can break workload connectivity or startup.
14. **Does having the `auditd` package guarantee good host auditing?** No; check running services, rules, shipping pipelines, retention, and traceability.
15. **Does a passing host stay compliant forever?** No; runtime upgrades, patches, config drift, CI edits, and incidents alter state.

## 27. References and Next Steps

For live implementation, always consult **guidance matching your exact OS/distro, Docker Engine/runtime, Kubernetes version, and assessment date**. The links below serve as authoritative sources for mappings—never assume their contents form a valid one-size-fits-all baseline for every host.

- [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks) — benchmarks by product, OS, and version; cross-check profiles and control IDs from your actual release.
- [CIS Docker Benchmark — Docker Bench Security](https://github.com/docker/docker-bench-security) — reference inspection tool; confirm engine version support and review findings manually.
- [Docker Engine security](https://docs.docker.com/engine/security/) — daemon/container security architecture and host privileges.
- [Docker daemon configuration](https://docs.docker.com/engine/daemon/) — Docker Engine configuration sources.
- [Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/) — Unix socket/SSH/TLS access controls.
- [Docker Rootless mode](https://docs.docker.com/engine/security/rootless/) — rootless daemon architecture and limitations.
- [Docker Seccomp profiles](https://docs.docker.com/engine/security/seccomp/) — syscall filtering and runtime controls.
- [Linux kernel documentation — sysctl](https://docs.kernel.org/admin-guide/sysctl/index.html) — kernel parameters and semantics.
- [Linux kernel documentation — cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) — resource limits and accounting.
- [Kubernetes — Security checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) — cluster/node/workload security areas.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — baseline Pod security configurations.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — evidence from Kubernetes API audits.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — lifecycle container threat modeling.
- [NIST SP 800-123 — Guide to General Server Security](https://csrc.nist.gov/pubs/sp/800/123/final) — general server hardening guidance.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — risk-management control catalog requiring translation into concrete checks.
- [Red Hat Enterprise Linux Security Hardening](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/security_hardening/index) — versioned distro guidance for RHEL hosts.
- [Ubuntu Security Documentation](https://documentation.ubuntu.com/security/) — host hardening and security update reference on Ubuntu.

**Conclusion:** Auditing host configurations against hardening guides is an **asset-, version-, evidence-, and risk-driven discipline**, never running a "scoring script" and taking its output at face value. For every finding, ask sequentially: **which host is this → does the control apply → which benchmark/version → what is expected → where was observed state collected → is the evidence trustworthy → how should it be prioritized and fixed → who owns it → what re-measurement proves closure**. Doing so ties host security tightly to images/SBOMs, Docker/registries, Linux privileges, secrets, Kubernetes admission, runtime monitoring, and incident response within DEVSECOPS_CONTAINER_SECURITY.
