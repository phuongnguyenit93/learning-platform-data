# Operating System Patching: Managing OS Patches and Proving Risk Remediation

## Learning Objectives

After this lesson, learners can:

1. Explain **OS patching** and distinguish updates to the **kernel, system packages, libraries, OS services, drivers, firmware, security patches, and version upgrades** from temporary mitigations.
2. Accurately identify the **asset population** requiring patches: physical servers, VMs, guest OSes, Kubernetes nodes, container hosts, bastion/admin servers, workstations, offline systems, and golden images.
3. Intake security advisories, map patches to **OS version, package/build, component, and exposure level**, and prioritize by risk rather than solely by CVSS score.
4. Design a workflow covering **inventory → advisory intake → applicability → risk decision → staging/test → approval → rollout → reboot/activation → verification → evidence → follow-up**.
5. Apply distinct deployment approaches for **Linux, Windows, and macOS**, while understanding the limits of package managers, management agents, live patching, and "update installed" signals.
6. Analyze **availability, compatibility, rollback, backup, cluster quorum, workload draining, immutable replacement**, and emergency handling during active exploitation.
7. Write **testable security requirements**, design negative/failure-path tests, and verify that systems **actually run the patched build**, not just that an install command succeeded.
8. Build **assurance evidence**, distinguish PASS/FAIL/UNKNOWN/EXCEPTION statuses, measure coverage with a valid denominator, and organize continuous patch management improvement.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is to establish an **evidence-based evaluation** that a system meets security objectives, from risk analysis, requirements, and security controls to testing, auditing, and finding remediation. The **OS Patching** topic in the **Patch management** chapter asks: **For assets at risk of exploitation, what evidence proves the appropriate fix has been deployed, activated, and continues operating safely within the defined scope?**

> **Core Principle:** "Ran the update tool" differs from "patched and no longer exposed". A machine may have downloaded a patch without rebooting, a node may reboot back into an old image, a library may be updated on disk while processes hold the old version in memory, or an uninventoried machine may be completely untouched. Assurance must verify **applicability, execution state, effective version, coverage, evidence, and residual risk**.

## 1. What Is OS Patching and What Does It Protect?

**Operating system patching** is the application of changes released by a vendor or an organization-trusted distribution source to fix security vulnerabilities, functional defects, or stability issues in OS components, followed by verifying that the changes are effective and do not violate other operational or security requirements.

In a security assurance context, distinguish:

| Change Type | Example | Verification Point |
|---|---|---|
| **Security patch** | Fixing privilege escalation, packet handling, or OS service flaws | Advisory, applicability, fixed version, effective state |
| **Kernel update** | Updating the kernel package/build | Running kernel, reboot/livepatch status |
| **Userspace system package** | Updating crypto libraries, SSH daemon, systemd, or OS runtimes | Package version and processes/services using the library |
| **Windows cumulative/security update** | Windows update by product/build/KB | Update applicability, installed build/KB, pending reboot |
| **macOS system/security update** | OS updates, built-in protection mechanisms | OS build/version, policy compliance, restart state |
| **Driver update** | Network/storage drivers affecting the kernel | Compatibility, effective driver version |
| **Firmware/UEFI/microcode** | BIOS, CPU microcode, platform firmware | Platform vendor policy, effective firmware/microcode version |
| **Major/minor OS upgrade** | Changing OS branch or release | Support lifecycle, application compatibility, migration |
| **Configuration mitigation** | Disabling weak services, restricting ports, reducing privileges | Effective config and risk reduction while awaiting a patch |
| **Image replacement** | Creating a new VM/container-host image and replacing nodes | Running instance image/digest, kernel, and actual config |

**Do not lump everything into a single "system update" action.** A CVE may be fixed in a **package backport** whose upstream version number looks "old"; or a kernel patch may be installed while the currently running kernel has not changed. Rely on **vendor advisories and release metadata** of the respective distribution/OS, not just generic version string comparisons.

### 1.1. Security Objectives

OS patching can reduce:

- **Confidentiality risk:** vulnerabilities allowing unauthorized reading of memory, files, or credentials.
- **Integrity risk:** privilege escalation from standard user to root/SYSTEM, modifying data or policies.
- **Availability risk:** kernel panic, remote crash, or DoS via the network stack.
- **Isolation risk:** container/VM escape, breaking namespaces, hypervisor/guest boundaries.
- **Supply-chain risk:** updates pulled from untrusted sources, tampered packages, mirrors, or signing keys.
- **Assurance gap:** not knowing what assets are running or whether they match declared states.

Patch management **does not replace** hardening, least privilege, firewalls, EDR, backups, monitoring, and secure architecture. A newly patched OS can still suffer from weak administrative configurations or compromised credentials.

### 1.2. OS Patching Differs from Application Patching

Lines of responsibility often intersect:

- Host OS kernel, libc, SSH, and system services are managed by the **OS/platform team**.
- Application libraries inside build artifacts or container images may be managed by the **app team**.
- Node OSes in managed services may be partially managed by the **cloud provider**.
- Guest OSes inside VMs may still be managed by the **customer** even when the cloud provider operates the hypervisor.
- Embedded/OT devices follow specialized vendor firmware workflows.

Never assume "the cloud patched it" means **guest OSes, container hosts, container base images, and applications** are all updated. Maintain a layer-by-layer responsibility matrix.

### 1.3. Patching, Compensating Controls, and Risk Acceptance

A patch may not yet be available or safe to deploy immediately. In that case:

1. **Temporary mitigation:** block exploit paths, disable risky features, isolate endpoints, reduce privileges.
2. **Detection/monitoring:** detect exploitation attempts or signs of compromise.
3. **Risk decision:** approved owner and expiry timeframe.
4. **Remediation plan:** deploy the patch/replacement once conditions are met.
5. **Retest:** verify the patch and remove temporary mitigations per process.

**Mitigated ≠ patched.** An exception with compensating controls must not be reported as though the package/kernel has been patched.

## 2. Which Targets Fall Under OS Patching Scope?

### 2.1. Asset Grouping

| Asset Group | Easily Missed Items | Typical Control Owner |
|---|---|---|
| **Physical servers** | Firmware, drivers, out-of-band management | Infrastructure/platform |
| **Virtual machines** | Guest OS, snapshots, stopped VMs, templates | VM/platform owner |
| **Cloud VMs** | Auto-scaling instances, OS images, orphaned disks | Cloud/platform owner |
| **Kubernetes workers** | Node OS, kernel, container runtime, CNI, rolling replacement | Cluster/node owner |
| **Containerized workloads** | Base image/userspace is a separate artifact; host kernel is shared | App image owner + cluster owner |
| **Bastions and jump hosts** | Few assets, but high privilege | Identity/infrastructure owner |
| **Domain controllers / identity servers** | Reboot, replication, and authentication dependencies | Directory/identity owner |
| **Security infrastructure** | Vulnerability scanners, log collectors, EDR management, KMS connectors | Security operations/platform |
| **Developer laptops/workstations** | Offline devices, local privileges, device posture | Endpoint/IT owner |
| **Golden images/templates** | Newly provisioned machines reintroduce old flaws | Image factory owner |
| **Offline/isolated nodes** | Do not regularly receive advisories, update agents, or telemetry | Asset/business owner |
| **Vendor/managed devices** | No direct patching access | Vendor manager + risk owner |

### 2.2. What Must the Asset Inventory Answer?

Every asset requires at minimum:

- **Stable Asset ID**, owner, and environment: production/staging/dev.
- OS family, edition, release, architecture, build, distribution/channel.
- Business role, criticality, data sensitivity, user exposure, and network accessibility.
- Patch/update source, management group, agent health, and update permissions.
- Baseline/version policy, support/end-of-support state.
- Running kernel/OS build and relevant package versions.
- HA group, cluster, maintenance window, reboot/replacement policy.
- Image/template lineage and deployment method.
- Last scan/inventory check, last verified patch state, evidence reference.
- Reason for **excluded, unsupported, unreachable, or unknown** assets.

**Inventory is the denominator of coverage.** Without knowing the total count of VMs, endpoints, worker nodes, and stopped images, you cannot conclude "100% patched".

### 2.3. Distinguishing Asset States

| State | Meaning | Included in Population? |
|---|---|---|
| **Running and managed** | Active, agent/telemetry connected | Yes |
| **Running but unmanaged** | Active, lacking adequate update pipeline | Yes, and is a gap |
| **Stopped but retained** | VM/asset that can be powered back on | Requires patch-before-run policy |
| **Ephemeral instance** | Can disappear/recreate within short windows | Check image factory and running fleet |
| **Template/golden image** | Used to provision new assets | Manage freshness and lifecycle |
| **Unsupported/EOL OS** | No longer receives protections meeting objectives | Risk finding/migration; not N/A by default |
| **Isolated/offline** | Not connected to patch services | Still requires process, owner, and evidence |
| **Provider-managed** | Certain layers owned by vendor | Requires boundaries and provider evidence |
| **Unknown OS/build** | Applicability cannot be determined | Cannot be considered compliant |
| **Decommissioned and verified** | Retired based on trustworthy evidence | May be removed from denominator after decision |

### 2.4. Reconciling Multiple Inventory Sources

CMDB, cloud APIs, hypervisors, Kubernetes control planes, MDM, vulnerability scanners, EDR, and patch agents **do not automatically contain the same population**.

A sound process:

1. Collect assets from infrastructure/runtime sources.
2. Compare against CMDB, patch agent rosters, and vulnerability scans.
3. Identify assets lacking owners, missing agents, or with stale scans.
4. Classify deleted, stopped, ephemeral, or unreachable hosts.
5. Assign owners to clarify discrepancies; record reconciliations and timestamps.

For auto-scaling and container hosts, include **the images used to launch nodes**, because patching individual nodes while leaving an old image causes vulnerabilities to reappear on scale-out.

## 3. From Vulnerability Advisory to Determining Patch Applicability

### 3.1. Information Sources to Cross-Check

Information typically comes from:

- **OS/vendor security advisories** and official update catalogs.
- Distribution security notices and relevant package changelogs.
- Vulnerability scanners/asset detection/EDR findings.
- CVE databases and substantiated technical details.
- Real-world exploitation info, such as **CISA Known Exploited Vulnerabilities (KEV)** where applicable.
- Prioritization signals like **CVSS, EPSS**, threat intelligence, and incident reports.
- Product/asset inventory, service dependencies, and network exposure.

Note that these lists/signals **do not serve the same function**:

| Signal | Meaning | Limitation |
|---|---|---|
| **CVE** | Identifier for a published vulnerability | Does not say whether this asset is affected |
| **Vendor advisory** | Product versions, affected/fixed builds, mitigations | Must select the exact vendor/product/distribution |
| **CVSS** | Severity per scoring rubric characteristics | Does not measure exploitation probability in this environment |
| **EPSS** | Predictive signal of likelihood a CVE will be exploited within a model's forecast horizon | Is an estimate, not proof the asset is exploited |
| **KEV** | Catalog of CVEs known to be exploited in the wild | Absence from KEV does not mean safe |
| **Scanner finding** | Tool detects indicators an asset is affected | May err, lack credentials, or miss backports |
| **Asset exposure** | Which attackers can reach the service | Must verify actual network and trust boundaries |
| **Compensating controls** | Which attack paths are temporarily reduced? | Does not mean the vulnerability is patched |

**Do not automatically convert "high CVSS" into a fixed deadline** for all assets. Remediation timelines must follow approved policies, exploitation status, and business risk.

### 3.2. Applicability Has at Least Three Layers

1. **Vulnerable product/component:** is the OS/package/driver within the vendor-defined affected range?
2. **Vulnerable code present and active:** is the flawed component installed, enabled, or present in runtime? For kernels, inspect the booted version and affected conditions.
3. **Attack path/exposure:** can an attacker reach the exploit preconditions in this environment?

The first two are usually sufficient to **plan vulnerability remediation**; the third helps prioritize risk, not serve as an automatic waiver from patching. A service not currently Internet-facing can still be exploited after lateral movement or internally.

### 3.3. Distribution Backports and Version Confusion

In enterprise Linux, vendors may **backport a fix** into a package while retaining an older-looking upstream version number. Therefore:

- Do not mechanically compare `upstream-version < fixed-version` and conclude vulnerable.
- Verify the package release/build for the **exact distribution and patch channel**.
- Use vendor advisories, package metadata, and scanners supporting distro backports.
- If tools report conflicting results, mark **needs investigation** and document the mapping.

Similarly, Windows uses cumulative updates/supersedence; missing an older KB does not always mean a machine lacks **a newer cumulative update containing the fix**. Evaluate **product/build/KB applicability and supersedence**.

### 3.4. When No Patch Exists

For vulnerabilities without a fix yet:

- Inventory specific affected assets and attack surfaces.
- Apply mitigations from trusted sources when appropriate.
- Reduce exposure, disable exploitable services, and monitor IOCs/detections.
- Record risk owner, review cadence, and criteria to switch to patching immediately when available.
- Verify mitigation effectiveness via config/runtime tests.

Do not set status to **PATCHED** for assets with only temporary mitigations.

## 4. Risk-Based Patch Prioritization

### 4.1. Decision Factors

A triage record should evaluate:

- **Exploit evidence:** widespread exploitation, confirmed exploitation, or proof-of-concept only?
- **Exploit preconditions:** network access, authentication, user interaction, privileges, local/remote?
- **Asset criticality:** identity infrastructure, production data, Internet-facing gateway, admin workstation?
- **Data sensitivity and impact:** confidentiality, integrity, availability, regulatory exposure?
- **Reachability/exposure:** public endpoint, partner-facing, internal privileged network, disconnected device?
- **Prevalence:** how many machines/systems, reusable images, or shared dependencies?
- **Mitigations:** are verified controls sufficiently reducing the attack path?
- **Patch availability/reliability:** vendor fix, compatibility warnings, prerequisites, observed regressions?
- **Operational impact:** reboot duration, failover, cluster quorum, maintenance windows, testing complexity?
- **Compromise suspicion:** are there signs of exploitation requiring parallel incident response?

### 4.2. Illustrative Prioritization Model

| Case | Signal | Typically Reasonable Handling |
|---|---|---|
| Network service with active exploit, Internet-exposed | High exploitability and impact | Urgent: isolate/mitigate, patch/cutover rapidly per approval |
| Kernel local privilege escalation on multi-admin bastion | Impact on privileged access | High priority; verify reboot and actual kernel |
| Vulnerable library on offline asset with no current exploit path | Low exposure, still vulnerable | Plan per policy; verify isolation and reconsider if exposure changes |
| Patch causes regression on critical cluster | Significant availability risk | Canary/test/rolling; mitigation and time-bound exception if needed |
| End-of-support OS, no vendor fix remaining | No reliable patch path | Migration/isolation and risk decision; do not count compliant |
| Scanner misflags CVE due to distro backport | Tool lacks release mapping | Verify via vendor advisory; record false-positive disposition with evidence |

### 4.3. Do Not Equate "Critical" with "Install Immediately Without Testing"

Exploitation risk and disruption risk **must both be managed**. In emergencies:

- Shorten or adapt testing methods, but do not skip **preflight and safe rollout** if feasible.
- Isolate/prevent exploitation immediately while preparing.
- Use canary or blue/green if architecture supports it.
- Define clear rollback/fail-forward decisions and monitoring.
- Use exceptions only under proper authority.

Do not leave an actively exploited Internet-facing server exposed just because the scheduled patch window has not arrived; equally, do not chaotically crash an entire cluster via mass simultaneous reboots.

## 5. Patch Management Lifecycle and States

### 5.1. Workflow

~~~mermaid
flowchart TD
    A["Asset inventory + OS baseline"] --> B["Vendor advisories + vulnerability intel"]
    B --> C["Applicability + exposure + risk triage"]
    C --> D{"Fix available and applicable?"}
    D -- "No" --> E["Mitigation + risk decision + monitor"]
    E --> B
    D -- "Yes" --> F["Compatibility / backup / rollback plan"]
    F --> G["Approval + staged canary tests"]
    G --> H{"Safety and acceptance gates pass?"}
    H -- "No" --> I["Finding / hold / revise rollout"]
    I --> F
    H -- "Yes" --> J["Rolling deployment / image replacement"]
    J --> K["Reboot or activation as required"]
    K --> L["Verify running version + service + security state"]
    L --> M{"Expected outcomes met?"}
    M -- "No" --> N["Investigate / rollback or fail-forward / retest"]
    N --> J
    M -- "Yes" --> O["Evidence + fleet coverage + closure review"]
    O --> P["Drift monitoring / next advisory / revalidation"]
    P --> A
~~~

### 5.2. Do Not Confuse "Installed" with "Remediated"

| Asset State | Meaning | Can Be Considered Verified Patched? |
|---|---|---|
| **DISCOVERED** | Asset seen, not yet triaged | No |
| **NOT_APPLICABLE** | Vendor/asset basis shows unaffected | Not patched; excluded from affected denominator with reason |
| **AFFECTED_PENDING** | Affected, unhandled | No |
| **MITIGATED_ONLY** | Temporary controls in place, fix not installed/activated | No |
| **SCHEDULED** | Schedule and owner assigned | No |
| **DOWNLOAD/INSTALL_STARTED** | Downloading/installing | No |
| **INSTALLED_PENDING_REBOOT** | Patch installed, not yet fully active | No, unless specific proven claim |
| **REBOOTED_UNVERIFIED** | Rebooted, version/health not yet verified | No |
| **VERIFIED_PATCHED** | Fixed state active, coverage and health checked | Yes, within scope/version/time |
| **FAILED** | Installation/boot/health/test failed | No |
| **EXCEPTION_ACTIVE** | Valid exception active with mitigations | No |
| **UNREACHABLE/UNKNOWN** | Insufficient telemetry to verify | No |
| **REPLACED/DECOMMISSIONED** | Old asset inactive post-cutover with evidence | Handle per inventory policy; do not call old machine "patched" |

### 5.3. Rules for Closing a Finding

A finding "OS has vulnerability X" may be closed once:

1. Exact asset/product/version is identified.
2. Fix/mitigation is approved for the scenario.
3. Fix is **deployed and active**, or the asset is retired/no longer affected with proper evidence.
4. Scanner/vendor evidence and runtime state are reconciled; false positives explained.
5. No regressions violating security/operational requirements remain.
6. Verification result, reviewer, timestamp, and scope are recorded.

If using an exception: keep **exception tracked** and record residual risk; do not report "patch PASS". If a finding spans multiple assets, do not close the entire finding just because one machine was updated.

## 6. Preflight Before Patching

### 6.1. Readiness Conditions

Before a maintenance window, confirm:

1. **Asset identity:** not operating on the wrong machine, region, tenant, environment, or cluster.
2. **Package/update source:** update repository, package signatures, and vendor/channel are approved.
3. **Applicability:** build/OS edition, architecture, prerequisites, and dependencies verified.
4. **Change approval:** change ID, scope, owner, approver, and emergency route if applicable.
5. **Workload impact:** services, SLOs, failover capability, database/queue draining, dependencies.
6. **Capacity:** CPU/RAM/disk for download/install, backups, and swap/boot partitions.
7. **Backup/recovery:** appropriate backup/snapshot exists and **restore procedure is verified**; responsible person assigned.
8. **Rollback/fail-forward:** genuinely feasible recovery path per update type.
9. **Monitoring:** health checks, metrics, log pipelines, and on-call observers ready.
10. **Credentials:** automation uses least privilege; no passwords/keys logged or hardcoded in scripts.
11. **Communication:** downtime/risk notifications and escalations per business requirements.
12. **Security invariants:** IAM, firewalls, encryption, auditing, attestation, and policies must hold post-patch.

### 6.2. Compatibility Checks

Testing policies should examine:

- Will kernel changes affect storage/network drivers, eBPF, EDR/observability agents, kernel modules, or GPUs?
- Do crypto library patches alter TLS behavior, certificates, cipher policies, or FIPS-related constraints?
- Do OS service manager updates affect startup order, daemon sockets, or permissions?
- Do updates overwrite defaults, config files, or resource permissions?
- Are database/storage drivers compatible with the new kernel/firmware?
- Do application dependencies require restarts even if the package manager reports completed?
- Does the patch require a **multi-step upgrade** or prerequisites before receiving the fix?
- For Windows, are servicing stack/build prerequisites, edition, and servicing channel appropriate?

A patch can fix a CVE while breaking **security assurance** if the audit agent fails to start, disk encryption fails to unlock, or policies reset to defaults.

### 6.3. Backups Do Not Equal Complete Rollback

A VM snapshot has limitations:

- Application/database consistency is not guaranteed by a snapshot alone.
- OS rollback may mismatch schemas, external state, or security keys.
- Long-lived snapshots hold sensitive secrets/data or vulnerable OS versions.
- Restores can cause duplicate transactions/old permissions.
- Not every system supports easy package/kernel rollback.

Therefore, prepare **workload-specific recovery plans**: roll back the patch where supported, boot into the prior kernel per procedure, restore VM/image, recreate nodes from golden images, or **fail-forward**. Every option must weigh **state consistency, security consequences, and downtime**.

### 6.4. Special Considerations for HA Clusters

For load-balanced services:

1. Confirm sufficient capacity when removing a node.
2. Drain traffic and long-running requests per policy.
3. Patch/update the canary node.
4. Reboot/replace, verify OS version and service functionality.
5. Return the node to the pool once health/security gates PASS.
6. Proceed through remaining nodes within the approved disruption budget.

For systems with **quorum** (database clusters, consensus stores, domain controllers), rebooting too many nodes concurrently can cause unavailability or data loss. Know the **quorum threshold and replication lag**; never apply a single generic rolling script across all topologies.

## 7. Designing Rollout Waves and Maintenance Policies

### 7.1. Canary, Waves, and Blast-Radius Control

A wave-based deployment approach:

| Wave | Objective | Advancement Criteria |
|---|---|---|
| **Lab/test image** | Verify patch, dependencies, and automated tests | Build/install/boot/tests PASS |
| **Canary representative** | Validate on a small subset representative of production | Security + functional + telemetry gates |
| **Noncritical production** | Check fleet interactions and scaling | No major regressions, reconciled coverage |
| **Critical services by HA group** | Rolling patch with draining/failover | SLO/quorum/health and OS state pass |
| **Remote/offline/special assets** | Apply dedicated workflow for hard-to-reach assets | Approved plan/evidence, nothing missed |
| **Closure/reconciliation** | Reconcile all affected assets | Verified states, findings, and exceptions |

**Canary "installed cleanly" is not enough:** check reboot/activation, runtime kernel, network, storage, authentication, monitoring, encryption, and relevant business functions.

### 7.2. Admission Gates

Proceed with rollout only if:

- Patch matches approved source and target OS/package.
- Installation encountered no scope-affecting errors.
- Reboot/restart/recreation executed where required.
- **Effective** kernel/build/package matches vendor fixed state.
- Critical services and dependencies are healthy; security invariants hold.
- Monitoring shows no regression/incident.
- Canary evidence suffices to reconcile against release/config.

If a gate FAILS: **halt the wave**, analyze rollback/fail-forward, and log a finding. Do not skip tests just because the "install success rate" dashboard looks green.

### 7.3. Maintenance Windows Are Not an Excuse to Miss Deadlines

A fixed patch schedule helps manage availability, but:

- Actively exploited vulnerabilities may require out-of-band handling.
- Assets unable to reboot immediately need approved mitigations, exceptions, and clear plans.
- Reboot-dependent patches may require dedicated windows.
- Avoid "infinite defer" leaving machines perpetually in `pending reboot`.

Define **start date and deadline** from a clear anchor: vendor disclosure, vulnerability detection, policy assignment, or risk decision? Ensure metrics cannot be gamed by resetting anchors when overdue.

### 7.4. Immutable Infrastructure and Image Factories

For ephemeral fleets:

1. Build a **golden image** from an approved base.
2. Install required OS patches from verified sources.
3. Run security/functional/boot tests and record the image identifier.
4. Roll out new instances from the approved image.
5. Drain and replace instances running old images.
6. Verify the **runtime fleet** no longer runs affected images.
7. Prevent auto-scaling from reverting to old images by updating launch templates/node pools.

Key point: **a patched golden image does not prove the fleet is patched** until old nodes are replaced. Conversely, patching nodes in-place without updating the image factory causes the vulnerability to reappear on scale/recovery.

## 8. Deploying Patches on Linux

### 8.1. Identify the Exact Distribution and Package Manager

Common ecosystems:

- Debian/Ubuntu typically use **APT/dpkg**.
- Fedora/RHEL-compatible systems typically use **DNF/RPM** (release-dependent; older systems may use other tools).
- SUSE family typically uses **zypper/RPM**.
- Immutable/image-based systems may use **rpm-ostree, transactional updates, image replacement, or vendor mechanisms**.

Commands must match the **running distribution/release and governance policy**. Never copy one Linux command blindly across all OSes.

### 8.2. Illustrative Inspection Commands

**Linux – identify running OS and kernel:**

~~~bash
# Read-only inspection examples on Linux; do not run outside authorized workflows.
cat /etc/os-release
uname -r
uname -m
date -u
~~~

**APT-based systems – inspect before acting:**

~~~bash
# Run in an environment with appropriate privileges and controlled schedules.
sudo apt-get update
apt list --upgradable
apt-cache policy openssh-server

# Applying updates requires explicit scope decisions.
# sudo apt-get upgrade
# sudo apt-get dist-upgrade
~~~

`apt-get update` refreshes metadata; it **does not install security patches**. `upgrade` and `dist-upgrade/full-upgrade` differ in dependency-changing scope; review package lists, package removals, and vendor guidance before running.

**DNF-based systems – inspect metadata/updates:**

~~~bash
# Example for distributions with DNF and appropriate advisory metadata.
cat /etc/os-release
uname -r
sudo dnf check-update
sudo dnf updateinfo list security

# Some distributions support filtering security advisories:
# sudo dnf upgrade --security
~~~

`dnf check-update` may return a **nonzero exit code to indicate updates are available**, so do not treat all nonzero codes as failures. `updateinfo` / `--security` relies on repository advisory metadata; if metadata is missing, "no security advisories" does not mean the OS is patched. Cross-check vendor notices and package states.

**SUSE family – discovery example:**

~~~bash
# Specific options depend on release and repository setup.
zypper patches
zypper list-updates
~~~

These examples show **what tools can observe**, not mass-deployment commands. Production automation requires separate runbooks, rollback, and safety gates.

### 8.3. Verifying Installed Packages

For affected packages:

- Identify package name/architecture/repository.
- Inspect the **installed full package version/release**.
- Cross-check vendor fixed version/backport advisories.
- Check which services/packages actually use that component.
- If a service holds an old library in memory, schedule an appropriate restart.

To inspect:

~~~bash
# APT/dpkg-based: check installed package.
dpkg-query -W openssh-server

# RPM-based: replace package name with one present on the system.
rpm -q openssh-server

# Running kernel:
uname -r
~~~

Do not apply commands unconditionally if the package is absent. If using shell parsers/tooling, escape values properly and never execute untrusted package text as commands.

### 8.4. New Kernel Installed but Not Booted

A very common state:

1. Package manager installs the new kernel.
2. Files on disk are updated.
3. The machine still runs the old kernel.
4. Scanners may report a fixed package while the kernel retains the old attack surface.

Assurance must distinguish:

- **Installed kernel package**.
- **Bootloader/default kernel**.
- **Running kernel** from `uname -r`.
- **Reboot/activation status** and livepatch state if present.
- **Security feature health** post-boot: drivers, modules, EDR/audit, encryption, network.

Do not treat a successful reboot command return as proof the new kernel is running; **reconnect, inspect actual state, and confirm service health**.

### 8.5. Userspace Library Restarts

A process may continue using library code loaded before an update. Determine:

- Which services use the vulnerable package?
- Are service restarts or a full machine reboot required?
- Is there tooling/vendor guidance identifying processes needing restart?
- Will restarts impact sessions, queues, or data consistency?
- Is the running process actually using the new library version?

**Package installed** and **vulnerable process code no longer running** are two different claims. For critical network daemons or crypto libraries, testing must observe **process lifecycle/health** post-restart.

### 8.6. Live Patching: Useful but Limited

Kernel livepatching/hotpatching can fix **certain kernel vulnerabilities at runtime** without an immediate reboot. However:

- Not all CVEs/kernels/components are supported by livepatch.
- Livepatch coverage depends on vendor, kernel build, and subscription/channel.
- Activation conditions, conflicts, and eventual reboots still apply.
- It does not handle userspace, firmware, bootloaders, or all drivers.
- Verify **effective livepatch applied and CVE coverage**, not just that the agent is "installed".

If policy permits livepatch as a fixed state for a specific CVE, store **vendor coverage mapping + active state evidence**. Never label "kernel fully updated" solely because a livepatch client is present.

## 9. Deploying Patches on Windows

### 9.1. Windows Patch Workflow

Windows servers/endpoints are typically managed via Windows Update, enterprise policies, WSUS, or device/cloud management services depending on infrastructure. Workflows must verify:

- OS edition, build, servicing channel, and supported lifecycle.
- Update source/policy, approved deployment rings, and maintenance windows.
- Applicable security/cumulative updates and prerequisites.
- Device compliance, disk space, servicing health, and agent connectivity.
- Pending reboots, restart policies, and fix activation feasibility.
- Business applications, security agents, services, and failover.

Not every released KB applies to every Windows build. Newer cumulative updates may supersede prior fixes; assessments must rely on **vendor applicability/supersedence**.

### 9.2. Inspecting Version Info – Read-Only Examples

~~~powershell
# Observational example; does not replace enterprise patch management workflows.
Get-ComputerInfo |
    Select-Object WindowsProductName, WindowsVersion, OsBuildNumber

# List some hotfixes recorded via this interface:
Get-HotFix | Sort-Object InstalledOn -Descending
~~~

**Limitation:** `Get-HotFix` may not reflect all update types or effective state depending on Windows release and update source. To prove a CVE is remediated, cross-check **Windows build, applicable KB/update history, vendor metadata, and pending reboot**, not just "saw a KB in a list".

### 9.3. Restarts and Domain/Cluster Dependencies

Windows Servers often hold sensitive roles:

- Domain controllers/identity services.
- Certificate services or management servers.
- File servers, failover clusters, Hyper-V hosts.
- Database nodes, business-critical legacy applications.

Runbooks must account for **replication/quorum, service dependencies, authentication availability, backup integrity, and reboot sequencing**. Verify service recovery after restart, not just ICMP ping reachability.

### 9.4. Endpoint Compliance and Roaming Devices

For laptops/remote devices:

- MDM/reporting agents may report a very stale **last seen** timestamp.
- Users may defer reboots, sleep machines, or stay off-network.
- Device posture may report "update installed" before activation.
- Disk encryption and EDR must continue functioning post-update.
- Do not remove offline assets from the denominator just to hit KPIs.

Separate **managed**, **offline/unreachable**, **pending reboot**, **verified patched**, and **exception**. Returning devices should be re-evaluated before accessing sensitive resources if required by policy.

## 10. Patching macOS and Centrally Managed Devices

### 10.1. Layers to Observe

For macOS, track:

- OS version/build and hardware compatibility.
- Update availability and installation status from system tools/MDM.
- Security updates applicable to the running version.
- Restart/activation or user interaction requirements enforced by the OS.
- Policy compliance/MDM check-in freshness.
- Platform protections and security agents remaining active.
- Support lifecycle status and upgrade paths to supported OS releases.

**MDM-managed** does not prove all patches are installed or vulnerabilities resolved. MDM commands may send successfully while the machine is offline, the user defers, or installation fails.

### 10.2. Observational Command Examples

~~~bash
# macOS: current version and build.
sw_vers

# List updates visible to the system update tool.
softwareupdate --list
~~~

Installation and enforcement via MDM vary by release/hardware/policy; follow vendor guidance and verify the **actual device build** post-update. Do not force a single noninteractive command across all devices.

### 10.3. Hard-to-Handle Groups

- Devices offline for weeks.
- Devices no longer supported by the OS vendor.
- Users with permission to defer reboots.
- Machines with developer/security tools tied to kernel/system extension versions.
- Machines with policies requiring cryptographic/bootstrap escrow.

Each group needs an **owner, exception/mitigation, deadline, and evidence**. Avoid treating "user received update notification" as proof of patching.

## 11. Cloud, Kubernetes, Containers, and Firmware

### 11.1. Shared Responsibility for the OS

For cloud and managed services, distinguish:

| Layer | Patching Question | Suggested Evidence |
|---|---|---|
| **Physical host / hypervisor** | Does provider or customer own patching? | Responsibility agreement and appropriate provider assurance |
| **Guest OS in IaaS VM** | Who updates the Windows/Linux VM and reboots? | Guest OS scan, running build, patch jobs |
| **Managed node OS** | Which node image/OS channel is used, and who rotates it? | Node pool/image version, rollout, and runtime fleet |
| **Container host kernel** | Who maintains the host kernel/node runtime? | Host image/kubelet/kernel evidence |
| **Container base image** | Who rebuilds app images when OS packages change? | Base digest, image SBOM/scan, deployed digest |
| **Serverless/PaaS runtime** | Which layers does provider handle vs. app dependencies? | Service boundary and vendor/customer evidence |
| **Appliance/embedded OS** | Which firmware or OS bundle does the vendor ship? | Model/version, advisory, and maintenance evidence |

**Updating a container image does not patch the host kernel**, as containers typically share the host kernel. Conversely, patching the host does not refresh old libraries inside application images. Assign owners to both layers.

### 11.2. Kubernetes Worker Patching

Patching Kubernetes node OSes typically relies on **node/image replacement or controlled in-place patching**. Considerations:

1. Identify node pool, OS image, node role, and cluster control plane compatibility.
2. Check workload replicas, disruption budgets, node affinity/anti-affinity, and capacity.
3. Provision new nodes from approved images or cordon/drain running nodes per plan.
4. Wait for workloads to reschedule and readiness/liveness/functional gates to stabilize.
5. Verify **runtime kernel/OS image, kubelet, and security agents**.
6. Retire old nodes from the fleet; reconcile all nodes serving workloads.
7. Update launch templates/node images so auto-scaling does not spawn old nodes.

**Note:** Cordon/drain are operational actions that can disrupt workloads; do not run them directly against a cluster without authority, capacity headroom, and a rollback plan.

### 11.3. Container Base Image and Userspace

A frequent source of confusion:

- CVE in **host kernel** → patch/replace host node.
- CVE in **image userspace package** → rebuild and redeploy application image from an approved base.
- CVE in **application dependency** → application supply-chain/dependency patch, not solved by host patching alone.
- CVE in **container runtime** → update runtime per vendor, checking Kubernetes/OS compatibility.

At verification time, inspect **running image digest and node OS/kernel**, not just repository tags/manifests. A golden image or `"latest"` tag is weak evidence if deployments still run an old digest.

### 11.4. Cloud Snapshots and State-Impacting Rollbacks

VM/AMI rollback can restore an OS quickly, but may involve:

- Rotated authentication tokens, certificates, and keys.
- Application data out of sync with current databases/queues.
- Outdated policy/agent configurations.
- Security vulnerabilities that the patch had just fixed.

Runbooks should therefore include **post-rollback security verification**: kernel/build, IAM, credentials, audit, network controls, data consistency, and threat exposure. If a rollback reopens an actively exploited CVE, apply immediate compensating controls and a risk decision.

### 11.5. Firmware, Microcode, and Drivers

Some platform flaws are not fixed by the OS package manager alone:

- UEFI/BIOS or boot management.
- CPU microcode and platform mitigations.
- Storage controller/network adapter drivers/firmware.
- BMC/out-of-band management.

Select the **exact hardware, model, revision, and vendor procedure**, verifying power/recovery conditions and compatibility. Evidence can include post-reboot firmware version, effective mitigations, device health, and vendor bulletin mapping. Never flash firmware en masse like a generic OS patch command.

### 11.6. Unsupported/EOL Systems

If an OS is no longer supported by the vendor or lacks an approved fix channel:

1. Record lifecycle state and affected assets.
2. Assess CVEs/risks, data sensitivity, and exposure.
3. Analyze upgrade/migration or asset replacement.
4. Isolate/reduce privileges/restrict traffic during transition.
5. Track risk owner, deadline, and time-bound exception.
6. Verify post-migration that old assets do not return to service.

Marking `NOT_APPLICABLE` because "no patch exists" is wrong: this may be a **higher risk**, not an exemption from control.

## 12. Emergency Handling for Active Exploitation or Zero-Days

### 12.1. From Exploitation Intel to Action

When alerted to a potentially exploited OS flaw:

1. Validate the advisory/threat signal and affected scope.
2. Locate assets by exact OS, package, build, and exposure.
3. Check for signs of existing compromise; if found, coordinate incident response.
4. Execute immediate **containment**: network filtering, feature disable, service restriction, host isolation if appropriate.
5. Identify vendor patch, hotfix, or mitigations.
6. Coordinate emergency maintenance, targeted minimal testing, and staged deployment.
7. Verify runtime patch + security/functional health, plus post-check detections.
8. Review residual risks, unreachable assets, lessons learned, and baseline updates.

**Patching does not clean an already compromised host.** If an attacker stole credentials or established persistence, parallel investigation, containment, credential rotation, and trusted recovery are required.

### 12.2. When No Patch Exists

A **zero-day mitigation record** requires:

| Field | Example Content |
|---|---|
| Affected assets | Server IDs, OS builds, exposure, and business owners |
| Threat condition | Public exploit signal, required preconditions |
| Temporary controls | Disable vulnerable feature, ACL/WAF, isolation, privilege reduction |
| Verified efficacy | Network/access negative tests and runtime config |
| Detection | SIEM/EDR rules, logs, and monitoring owner |
| Business tradeoff | Reduced features, availability impact |
| Exception | Risk owner, approval, duration, review cadence |
| Final remediation | Vendor fix/replacement and test plan |
| Closure | Runtime fixed state + post-mitigation review |

A mitigation "written in a ticket" is insufficient: prove the rule is **effective on the affected attack path**.

### 12.3. Emergency Changes Must Still Be Governed

In emergencies, approval steps may be streamlined per policy, but still require:

- Clear identity and authority.
- Verified asset scope and patch source.
- Appropriate impact/rollback plan.
- Timed communication and change ID.
- Audit trail of commands/automation executed.
- Post-change review and retesting.

Never let "emergency" justify using patches from unofficial links, disabling signature verification, or granting unrestricted automation privileges without controls.

### 12.4. Assets That Cannot Be Patched Immediately

If an essential service must stay running:

- Remove from the Internet or restrict specific inbound/outbound paths.
- Restrict account/service privileges, reducing local attack surface.
- Tighten detection and access reviews.
- Prioritize node replacement in an approved short maintenance window.
- Monitor exposure and escalation triggers.

**A compensating control only addresses the verified threat path.** For instance, a WAF cannot protect against a kernel local privilege escalation flaw if an attacker already has an internal foothold.

## 13. Rollback, Fail-Forward, and Recovery After a Faulty Patch

### 13.1. Classifying Post-Patch Failures

| Failure | Example | Response |
|---|---|---|
| **Install failure** | Out of disk space, package conflict, corrupt metadata | Stop, fix prerequisites, and retry under control |
| **Boot failure** | Kernel/driver fails to boot | Out-of-band access, boot recovery, restore/fail-forward |
| **Service regression** | App incompatible with new TLS/library | Isolate canary, triage dependency, decide rollback |
| **Security regression** | Audit/EDR/firewall stops working | Do not mark healthy; restore security control |
| **Data integrity risk** | Restart mid-transaction, stale state | Quiesce/restore/consistency checks |
| **Cluster availability risk** | Simultaneous reboots lose quorum | Halt wave, restore membership, review orchestration |
| **Rollback re-exposes CVE** | Reverting to vulnerable kernel | Mitigation/exception and new patch plan |

### 13.2. Rollback Is Not Always Better Than Fail-Forward

Decisions depend on:

- Does the vendor support uninstalling/reverting the patch?
- Is the prior kernel present with safe bootloader recovery?
- Is there an **app-consistent** image/VM snapshot suitable for business continuity?
- Are post-patch data/config changes compatible with the older version?
- Is restoring the vulnerable state an acceptable risk?
- Is an alternate fix/revised image faster?

A **rollback decision record** must document the risk tradeoff and post-action checks. If reverting to a vulnerable build, do not report the system as CVE-remediated.

### 13.3. Post-Rollback Verification Criteria

- OS/kernel/build matches target recovery plan.
- Service health, replication, data, and user workflows operate properly.
- Firewall/IAM/EDR/audit/encryption match baseline.
- Credentials/tokens are not resurrected in an invalid state.
- Vulnerability posture is reassessed.
- Compensating controls and exceptions are activated where needed.
- Owner sets timeline for retry and updated test plan.

### 13.4. Avoid Infinite Retries

If installation fails, automation must not:

- Reboot repeatedly, disrupting production.
- Reinstall the same package endlessly without dependency analysis.
- Return SUCCESS merely because a command was invoked.
- Ignore disk/boot health post-update.
- Auto-rollback and resurrect risk silently without alerting.

Design retries with **limits, backoff, FAILED/BLOCKED states, escalation, and idempotency** where supported.

## 14. Security Invariants That Must Survive Reboots and Failovers

### 14.1. A Patch Can Run While Security Degrades

Post-update reviews must verify:

- **Identity:** AuthN/authorization and service principals function properly.
- **Network:** Firewalls, host policies, service bindings, and exposure have not widened.
- **Data protection:** Disk encryption, KMS access, certificates, and secrets remain functional.
- **Logging:** Audit logs/EDR/monitoring agents start and ship events.
- **Kernel/security:** SELinux/AppArmor policies, secure boot/TPM, or security modules if used.
- **Availability:** HA/quorum, service readiness, and backup schedules remain intact.
- **Integrity:** No lost state or duplicate business events on restart.
- **Configuration:** OS hardening baseline has not drifted after package upgrades.

A host with the right `uname -r` whose firewall reset or audit stopped **cannot be marked fully control-assured** when those conditions are part of acceptance criteria.

### 14.2. Post-Patch Verification Template

~~~text
Asset identity         : Verified against inventory / change scope
OS/vendor applicability: Fixed state mapped to advisory
Installed updates      : Confirmed
Activation requirement : Reboot/restart/livepatch state checked
Running kernel/build   : Fixed version or approved effective coverage
Application health     : Passed approved smoke/integration tests
Network policy         : No unauthorized port or route change
Identity and secrets   : AuthN/authorization/KMS checks passed
Audit/EDR telemetry    : Active and recent events observed
Cluster health         : Quorum/replicas/capacity verified
Vulnerability scan     : Reconciled; disputed findings documented
Residual exceptions    : Reviewed; not counted as patched
Change evidence        : IDs, time, operator/job, approval, reviewer
~~~

This is an **outcome checklist**, not an executed test log. For headless or provider-managed assets, evidence collection methods may differ, but must still prove the claim within the assigned scope.

## 15. Writing Testable Security Requirements and Structured Patch Records

### 15.1. Testable Requirements

| Requirement ID | Security Property | Acceptance Focus |
|---|---|---|
| **OS-PATCH-01** | In-scope assets must be identified and assigned owners | Cloud/CMDB/agent reconciliation, unowned assets |
| **OS-PATCH-02** | Applicable advisories must be triaged by vendor OS/build and risk | Fixed-version mapping and substantiated priority |
| **OS-PATCH-03** | Updates must originate from approved sources/channels with verified integrity | Repo/package signing/config/integrity controls |
| **OS-PATCH-04** | High-risk affected assets must be remediated/mitigated by policy deadlines | Effective patch/mitigation, risk decisions |
| **OS-PATCH-05** | Patches must pass preflight and staged rollout matching criticality | Canary, rollback, approval, and quality gates |
| **OS-PATCH-06** | Installed fixes must be activated per vendor requirements | Running kernel/build, reboot/service restart |
| **OS-PATCH-07** | Security controls and business health must pass post-patch | Audit/EDR/IAM/KMS, service smoke tests |
| **OS-PATCH-08** | Golden images and runtime fleet must stay patch-synchronized | Image versions + running instance population |
| **OS-PATCH-09** | Exceptions or unsupported OSes must have owner, scope, expiry, and remediation | No exception counted as verified patched |
| **OS-PATCH-10** | Failures/unknown/pending reboots must generate findings or escalation | Negative/fault tests + evidence |
| **OS-PATCH-11** | Patch results must trace to asset, advisory, effective state, and verification | Protected audit and test artifacts |
| **OS-PATCH-12** | Asset/image/OS build changes or new advisories must trigger reassessment | Drift and change-triggered tests |

### 15.2. Detailed Requirement Example: Kernel Update

> **OS-PATCH-06 — Kernel Patch Activation:** For Linux hosts within the affected population of an organization-approved advisory, after installing the fix, the patch management system must verify that the **running kernel** or **effective vendor-supported livepatch coverage** addresses the vulnerability within policy timeframes and conditions; hosts still running a vulnerable kernel or lacking evidence must remain pending/unknown and must not be recorded as verified patched.

**Acceptance criteria:**

1. Host with new kernel installed but not rebooted → cannot PASS via reboot path.
2. Post-reboot, `uname -r`/kernel build matches distribution fixed state → eligible to proceed to health checks.
3. Host restarts but boots into old kernel → FAIL/PENDING, do not close finding.
4. Livepatch accepted only when vendor confirms fix coverage for that kernel/CVE and active state is proven.
5. EDR/audit/network and service health must pass acceptance gates post-activation.
6. Offline host or unreachable scanner → UNKNOWN, never inferred patched.
7. Evidence includes asset ID, OS/kernel, advisory/version mapping, reboot/livepatch logs, runtime measurement, health results, owner, and reviewer.

### 15.3. Requirement Example: Cluster Rolling Patch

> **OS-PATCH-HA-01:** For production clusters requiring high availability, OS updates must execute under an approved disruption/quorum-bounded plan; each node may return to service only after the OS fix is active and health/security checks pass; rollout must halt if any gate fails or the cluster loses required quorum/capacity.

**Acceptance criteria:**

- Canary node patches/reboots and rejoins the pool cleanly.
- Cluster maintains confirmed quorum/replica capacity.
- Never remove too many nodes from service concurrently.
- Unverified nodes are never automatically marked healthy.
- When a fault-injection health check FAILS, the controller halts the wave and opens a finding.

### 15.4. Illustrative YAML for an OS Patch Campaign

The template below is only for learning how to design an **evidence-backed patch campaign**, not a runnable configuration for Ansible/SCCM/Intune or other platforms:

~~~yaml
osPatchCampaign:
  id: CAMP-OS-KERNEL-042
  version: "1.0"
  status: planned
  description: "Remediate an applicable OS kernel advisory"

  ownership:
    securityRequirementOwnerRole: Security Assurance Owner
    patchExecutionOwnerRole: Linux Platform Team
    serviceOwnerRole: Invoice API Owner
    riskOwnerRole: Infrastructure Risk Owner
    verificationOwnerRole: Security QA

  source:
    advisoryReference: VENDOR-SECURITY-ADVISORY-ID
    vulnerabilityReferences:
      - CVE-EXAMPLE-ID
    vendorReference: APPROVED-OS-DISTRIBUTION
    fixedVersionReference: VENDOR-FIXED-BUILD-MAPPING
    trustedUpdateChannelReference: APPROVED-OS-PACKAGE-SOURCE

  scope:
    assetInventoryReference: INV-PROD-LINUX-2026-11
    targetAssetGroup: PROD-INVOICE-WORKERS
    operatingSystemFamily: linux
    serviceCriticality: high
    excludeOnlyWithApprovedReason: true

  triage:
    riskAssessmentReference: RISK-OS-KERNEL-042
    exploitStatusReference: THREAT-INTEL-REVIEW-042
    patchDeadlineReference: APPROVED-RISK-TIER-PATCH-SLA
    compensatingControlReference: TEMP-NETWORK-ISOLATION-042

  preparation:
    changeReference: CHANGE-OS-042
    compatibilityTestReference: TEST-APP-KERNEL-042
    backupRestorePlanReference: DR-WORKERS-042
    rollbackPlanReference: ROLLBACK-OS-042
    approvalReference: CHANGE-APPROVAL-042

  rollout:
    strategy: rolling-canary
    stages:
      - test-lab
      - production-canary
      - production-batch
    clusterQuorumPolicyReference: APPROVED-HA-QUORUM-POLICY
    maintenanceWindowReference: SCHEDULE-042
    haltOnFailedSecurityOrHealthGate: true
    rebootOrLivepatchPolicyReference: KERNEL-ACTIVATION-POLICY

  acceptanceCriteria:
    - asset-identity-matches-approved-scope
    - installed-package-maps-to-vendor-fix
    - running-kernel-or-supported-livepatch-is-verified
    - service-and-cluster-health-are-verified
    - audit-and-endpoint-protection-are-active
    - no-unresolved-unowned-or-unknown-assets-counted-as-patched

  verification:
    inventorySnapshotReference: INV-SNAPSHOT-042
    requiredTests:
      - TEST-KERNEL-PENDING-REBOOT
      - TEST-KERNEL-WRONG-BOOT-VERSION
      - TEST-SERVICE-REGRESSION-STOPS-WAVE
      - TEST-NODE-REPLACEMENT-IMAGE-FRESHNESS
      - TEST-SCANNER-BACKPORT-RECONCILIATION
    evidenceReferences:
      - EV-PATCH-JOB-042
      - EV-ACTIVE-KERNEL-042
      - EV-POST-PATCH-SECURITY-HEALTH-042
    lastVerifiedAt: null
    result: NOT_ASSESSED
    openFindingIds: []
    exceptionReferences: []

  changeTriggers:
    - new-vendor-advisory
    - new-node-or-golden-image
    - critical-service-regression
    - new-exploitation-evidence
    - change-in-exposure-or-risk-scope
~~~

**Points to understand correctly:**

- `status: planned` and `result: NOT_ASSESSED` show the campaign **has not run or lacks evidence**, not that it is patched.
- References to SLA/baseline/backup are **required link fields**, not proof the actual sources exist.
- Example CVE IDs are placeholders and must never be used to report real incidents.
- Scope must be anchored by an **evidenced asset inventory**; a group name alone is insufficient.
- A host that PASSES post-patch still needs **change-triggered reassessment** if rebuilt from an old image or OS-rolled back.

### 15.5. Separate Verification Run Record

Do not overwrite `planned acceptance criteria` with "done" without test results. Keep a separate run record:

~~~yaml
patchVerificationRecord:
  id: VERIFY-OS-042-17
  campaignId: CAMP-OS-KERNEL-042
  assetId: VM-INVOICE-017
  advisoryReference: VENDOR-SECURITY-ADVISORY-ID
  observedAtReference: RUN-2026-11-28-042

  scope:
    environment: production
    service: invoice-api
    operatingSystemReference: OS-BUILD-LINUX-017

  findings:
    fixedPackageInstalled: true
    rebootRequired: true
    rebootCompleted: false
    runningKernelMapsToFix: false
    serviceHealth: not-retested
    endpointMonitoring: not-retested

  decision:
    result: INSTALLED_PENDING_REBOOT
    verifiedPatched: false
    evidenceReference: EV-PENDING-REBOOT-017
    ownerRole: Linux Platform Team
    followUpReference: CHANGE-REBOOT-017
~~~

**Question for reviewers:** Based on this record, is the host patched? **No**, because the running kernel is not proven to contain the fix. This is a case of **installation succeeded, but the security objective is not yet met**.

## 16. Gherkin: Testing Both Success and Failure Paths

Scenarios are written to verify **security requirements**, not executed tests. Fixtures must be synthetic or run in authorized environments.

~~~gherkin
Feature: Evidence-based operating system patch assurance

  Scenario: A fixed OS package becomes active after the approved reboot
    Given asset A1 has an applicable security advisory
    And the approved patch has been installed correctly
    And the maintenance plan includes a reboot
    When A1 reboots and post-patch checks are executed
    Then the running OS or kernel must map to the vendor fixed state
    And service health and mandatory security controls must pass
    And the verification record must identify the asset and evidence

  Scenario: An installed kernel without a reboot is not considered remediated
    Given asset A2 has a vulnerable running kernel
    And a fixed kernel package was installed on disk
    And A2 has not activated the new kernel or a supported livepatch
    When patch compliance is evaluated
    Then A2 must not be classified as VERIFIED_PATCHED
    And it must remain pending with an owner and next action

  Scenario: A reboot to the old kernel fails verification
    Given a fixed kernel has been installed on A3
    When A3 reboots into an older vulnerable kernel
    Then A3 must not pass the kernel remediation gate
    And the mismatch must open a finding or controlled retry

  Scenario: An unreachable host is not silently counted compliant
    Given asset A4 exists in the authoritative fleet inventory
    And neither the patch agent nor verification scans can contact A4
    When the fleet coverage report is generated
    Then A4 must remain UNKNOWN or UNREACHABLE
    And it must not increase the verified patched numerator

  Scenario: Canary regression blocks the next deployment wave
    Given the canary host received the approved OS patch
    And a mandatory audit or service health check failed
    When the rollout controller evaluates the advancement gate
    Then the next production wave must not start
    And a finding and remediation decision must be recorded

  Scenario: Network isolation mitigation is not reported as a patch
    Given asset A5 has an applicable CVE and no fixed package yet
    And an approved firewall rule reduces the affected exposure
    When the remediation report is evaluated
    Then A5 may be reported as mitigated according to policy
    But A5 must not be reported as VERIFIED_PATCHED

  Scenario: A replacement node from a stale image is detected
    Given an autoscaling group has an approved patched node image
    And its launch template still refers to a vulnerable image
    When a replacement node starts
    Then image and runtime patch verification must detect the stale state
    And the node must not silently join a compliant fleet

  Scenario: A signed but unapproved update source is rejected
    Given the organization allows only approved OS update repositories
    And an update is offered from a different unapproved source
    When patch automation evaluates the package
    Then update installation must follow the trusted-source policy
    And an unapproved package must not be treated as an authorized fix

  Scenario: A Linux distribution backport is assessed using vendor evidence
    Given an installed package version looks older than the upstream fixed version
    And the distribution vendor backported the relevant security fix
    When a vulnerability finding is reviewed
    Then the reviewer must use the correct distribution advisory mapping
    And the disposition must cite evidence rather than version string guessing

  Scenario: A Windows superseded security update is not misclassified
    Given a Windows host is missing a specific older KB identifier
    And a newer applicable cumulative update contains the same security fix
    When remediation evidence is evaluated
    Then installed build and vendor supersedence must be checked
    And a false missing-patch claim must not be accepted without verification

  Scenario: A cluster rollout respects the approved disruption budget
    Given a critical cluster must maintain quorum and minimum capacity
    And one node is being patched and restarted
    When the orchestrator considers patching another node
    Then it must not violate the approved availability constraints
    And the next node must wait until the earlier node passes readiness checks

  Scenario: Vendor-supported livepatch covers only its claimed fixes
    Given a host has a livepatch client installed
    And a specific kernel advisory is being assessed
    When the patch verification process runs
    Then it must inspect active coverage for the exact affected kernel and fix
    And the mere presence of the client must not result in remediation PASS

  Scenario: A rollback that reintroduces vulnerability requires risk handling
    Given a patched server fails a critical application test
    And an approved rollback restores a previously vulnerable OS image
    When the restored server returns to operation
    Then the vulnerability status must be reassessed
    And any residual exposure must be mitigated or tracked by a risk owner

  Scenario: Patch audit evidence links to the actual asset and change
    Given an OS patch campaign covered assets A1 through A10
    When the campaign is marked ready for closure
    Then each affected asset must have a verified outcome or documented exception
    And installation, activation and security health evidence must be traceable
~~~

### 16.1. Positive Tests Are Not Enough

A canary that installs and boots cleanly shows **one happy path** works. Also test scenarios such as:

- An asset outside the agent roster but present in cloud inventory.
- Kernel booting into an older version.
- Service failing post-patch.
- KMS/EDR/audit agents failing post-reboot.
- Altered OS update source or invalid package signature.
- Patched golden image while fleet still runs old images.
- Vulnerability scanner failing to recognize distro backports.
- Automation losing connection and falsely reporting SUCCESS.
- Expired exception on an unpatched host.

The objective is to prove the **right security outcome**, not count update commands run.

### 16.2. Test Oracles Must Be Independent

A common mistake:

> Agent returns `install_success=true` → test expects `install_success=true` → test PASSES → dashboard marks machine patched.

The oracle must stem from **vendor fixed state + approved security requirements**:

1. Is this an affected product/OS build?
2. What is the fixed package/build for this distribution?
3. Is the fix installed and **currently active**?
4. Have business/security health checks passed?
5. Does evidence match the exact asset/version/timestamp?

When testing "no longer affected", verify **runtime paths and exposure**, not just a single status returned by an agent.

### 16.3. Testing Automation Fail-Safes

Failures to simulate where appropriate:

| Failure Injection | Expected Behavior |
|---|---|
| Package source timeout | Do not bypass integrity checks; bounded retries |
| Invalid package signature | Reject/untrusted, alert, and do not count patched |
| Download completes but install fails | Status FAILED, do not mark verified |
| Install succeeds but reboot incomplete | Pending activation, tracked follow-up |
| Node loses connectivity post-reboot | UNKNOWN/INCIDENT until health/runtime evidence arrives |
| Canary audit agent inactive | Halt rollout per security gate |
| Quorum lower than expected | Do not reboot additional nodes until capacity recovers |
| Scanner disagrees with vendor backport | Open investigation; do not auto-delete finding |
| Patch exception overdue | Escalate/reassess; do not auto-renew indefinitely |
| Auto-scaling spawns old node | Detect image drift and block/replace per policy |

## 17. Metrics and Substantiated Patch Compliance Calculations

### 17.1. Define the Right Denominator

A "patched percentage" report is meaningful only when stating:

- **Population:** Which assets, production or all environments? Includes laptops, stopped VMs, autoscaling instances?
- **Advisory/requirement:** Patched for a specific CVE, this month's baseline, or all available patches?
- **Time window:** Snapshot timestamp, cutoff deadline?
- **Eligibility:** Which assets are truly affected, with substantiated NOT_APPLICABLE?
- **Evidence bar:** Only "installed" or **active fixed state + health gates**?
- **Missing data:** Are unknown, unreachable, pending reboot, EOL, and exceptions handled separately?
- **Refresh cadence:** Are newly created assets or post-snapshot OS build changes recalculated?

Do not use `patched / scanned hosts` if the scanner skips agentless assets. **Scanned** may be smaller than **total affected assets**, especially with offline machines and auto-scaling.

### 17.2. Calculation Example

Suppose **120 production Linux hosts are verified truly affected** by a vendor advisory:

- **86 VERIFIED_PATCHED**: fixed kernel/binary state active, health gates PASS.
- **12 INSTALLED_PENDING_REBOOT**.
- **8 FAILED** due to boot/service regressions.
- **6 EXCEPTION_ACTIVE** with temporary mitigations.
- **8 UNREACHABLE/UNKNOWN**.

Total: 86 + 12 + 8 + 6 + 8 = 120.

~~~text
Affected population = 120
Verified patched = 86
Verified patch coverage = 86 / 120 = 71.67%

Installed but not active = 12
Failed = 8
Approved exception (not patched) = 6
Unreachable or unknown (not patched) = 8

Unverified or not yet patched = 34
~~~

**Do not report (86 + 12 + 6) / 120 = 86.67% compliant.** Pending-reboot patches and exceptions do not satisfy the **effective patch active** claim. Also do not drop the 8 unknown assets from the denominator once identified as affected.

### 17.3. Distinguishing Multi-Layer Coverage

| Metric | Numerator | Denominator | Meaning |
|---|---|---|---|
| **Inventory coverage** | Assets with verified owner + OS identity | Assets in independent discovery population | Visibility into fleet |
| **Applicability assessment coverage** | Assets verified affected/N/A | Assets needing advisory review | Know whom to patch |
| **Patch installation coverage** | Assets with right fix installed on disk | Affected assets | How far disk installation reached |
| **Activation coverage** | Assets running fixed state/valid livepatch | Affected assets | How far security fix is truly effective |
| **Verified remediation coverage** | Assets with active fix + passing acceptance checks | Affected assets | Sufficient evidence per requirement |
| **On-time verified remediation** | Affected assets verified before deadline | Affected assets due per policy | Timely vs. overdue |
| **Pending reboot aging** | Assets pending beyond threshold | Pending-reboot assets or affected set per definition | Post-install debt |
| **Exception exposure** | Affected assets with valid exceptions | Affected assets | Unpatched risk with approved decisions |
| **EOL OS exposure** | Unsupported assets still operating | In-scope assets | Risk lacking reliable fix sources |
| **Golden image freshness** | Approved images meeting baseline and in use | In-scope images/templates | Prevent recreating vulnerable machines |
| **Scan/evidence freshness** | Assets with sufficiently recent evidence | Assets requiring verification | Does conclusion still reflect current state? |

"Patch installed" and "verified active fix" rates **can diverge sharply**. If an organization uses a composite metric, publish its component criteria and never merge contradictory states.

### 17.4. Time-to-Remediate and Measurement Skew

**Time-to-remediate (TTR)** has multiple milestones:

- Vendor publishes advisory.
- Organization receives notice.
- Asset detected as affected.
- Patch approved/deployed.
- Fix active and verification PASSES.

Example metric:

~~~text
Verified remediation duration =
    timestamp_of_verified_fixed_state
    - timestamp_of_initial_applicability_detection
~~~

**Milestones must be consistent** across teams and reports. Using package install date instead of active fix date makes TTR look artificially better. Resetting detection dates on every scanner run can inadvertently stretch deadlines.

Report **oldest open findings, median/percentile TTR by risk tier, overdue counts, pending reboot aging, and active exploitation exposures**. Do not rely solely on averages, which hide severely overdue assets.

### 17.5. Compliance Scores Do Not Replace Risk Decisions

Two teams both have 90% verified coverage, but vastly different risk:

- Team A's remaining 10% are isolated lab assets with no sensitive data.
- Team B's remaining 10% are Internet-facing identity gateways under active exploitation.

Assessments must also weigh:

- Risk severity and exploit evidence.
- Internet exposure, privileges, and data sensitivity.
- Asset criticality and business consequences.
- Compensating controls backed by evidence.
- Deadlines/overdue status and owners.
- Incident status if compromise is suspected.

**Never let KPIs incentivize removing hard-to-patch machines from inventory**, flipping UNKNOWN to N/A, or closing findings without evidence.

## 18. Assurance Case: From Update Command to Bounded Conclusion

### 18.1. Different Evidence Levels

**Level 1 — Planned:** Change ticket and host list exist.

**Level 2 — Command executed:** Automation returned exit code 0.

**Level 3 — Installed:** Package/update metadata shows fix on disk.

**Level 4 — Activated:** Running kernel/build, livepatch/daemon process matches.

**Level 5 — Security + business health verified:** Active fixed state, services, IAM, EDR/audit, and network controls pass.

**Level 6 — Fleet reconciled:** Every affected asset in inventory has a valid outcome or transparent gap/exception.

An **exit code 0** supports that the command succeeded, but **does not prove Level 6**. Evidence must align with the exact claim made.

### 18.2. Evidence Package

| Assurance Question | Suggested Evidence | Limitation |
|---|---|---|
| Is asset inventory complete? | Cloud/CMDB/agent reconciliations, timestamp, owner | Orphaned/unreachable may remain |
| Does CVE/patch apply? | Vendor advisory, OS/build/package map, scanner findings | Scanners may err on backports |
| Is the patch source trusted? | Package repo/source settings, signature verification/audit | Source compromise still requires threat modeling |
| Is the patch installed? | Agent/package manager/install logs, package versions | Not necessarily active |
| Is the fix active? | Running kernel/build, service restart/livepatch coverage, post-boot evidence | Other components may remain unpatched |
| Is the cluster still healthy? | Quorum/capacity, smoke tests, monitoring, and logs | One canary does not represent every topology |
| Do security controls still work? | AuthN/IAM, EDR/audit, firewall, encryption checks | Tests cover only a subset |
| Is patch closure valid? | Per-asset verification result, owner, reviewer, finding dispositions | Relies on the defined population |
| Are exceptions/risks governed? | Risk approval, expiry, mitigations, review history | Does not mean patched |
| Is the control effective over the period? | Runtime sampling, drift alerts, patch history, incidents | Sample/time-window must be disclosed |

### 18.3. Minimum Verification Record Format

Each machine or group needs:

- Asset ID, hostname/instance ID, environment, owner, and criticality.
- OS edition/distribution/release/architecture and observed build.
- Advisory/CVE IDs, affected/fixed mapping, and source version.
- Patch job ID, operator/automation identity, and change/approval ID.
- Start/install/reboot/verification timestamps.
- Installed package/KB/build and **effective running state**.
- Health/acceptance tests: expected, actual, PASS/FAIL/UNKNOWN.
- Backup/rollback decisions and evidence if executed.
- Scanner retest result or mapping explaining false positives.
- Evidence integrity/provenance, reviewer, retention, and limitations.
- Exception/finding IDs and next verification trigger.

**Never store credentials, private keys, full endpoint tokens, or real PII** in evidence just for "completeness". Logs must be protected for access and integrity.

### 18.4. Claim–Argument–Evidence–Limitations

A bounded claim:

> **Claim:** Within the scope of 86 production Linux hosts in the Invoice Workers group verified on the assessment date, the applicable kernel advisory has reached an active fixed state; mandatory post-reboot service readiness and security telemetry checks passed.
>
> **Argument:** The affected host list was established from independent inventory sources; versions were evaluated against distro advisories; post-update checks verified running kernels or effective livepatch coverage and health gates; results were reconciled per host.
>
> **Evidence:** Inventory snapshot, vendor mapping, signed/trusted package metadata, patch job/reboot records, runtime kernel checks, service/audit/EDR tests, and verified outcome records.
>
> **Limitations:** The claim covers only the **86 verified hosts** and does not assert the remaining 34 affected hosts (pending/failed/exception/unknown) are patched. Uninventoried assets or other advisories are excluded.

This illustrates assurance structure, **not actual results** of a specific organization. Real claims require evidence from the assessed environment.

### 18.5. When Scanner and OS Vendor Disagree

A scanner reports a CVE present despite an OS package backport, or vice versa.

Do not resolve by:

- Blindly trusting the scanner.
- Blindly trusting the operations team.
- Disabling the scanner rule to turn the dashboard green.

Instead:

1. Identify product, distro, and package release/build.
2. Check vendor advisory and fixed package/release mapping.
3. Inspect the **running process/kernel** if the fix requires activation.
4. Analyze scanner detection method, credential coverage, and false-positive/false-negative possibilities.
5. If uncertainty persists, record **UNKNOWN/INVESTIGATE** with an owner.
6. Retain evidence and reviewer disposition so results are reproducible.

### 18.6. Evidence Against "Disappearing Assets"

A VM is patched and later terminated by auto-scaling; reporting only currently running machines can hide:

- An image factory that is still vulnerable.
- Stopped VMs that will boot back up.
- Replacement nodes using old templates.
- Newly spawned nodes not yet in the scanner roster.

Hence, beyond per-host verification, maintain **image versions, launch templates, runtime fleet scans, and change-triggered reconciliation**. Assurance must withstand cloud fleet dynamism.

## 19. Case Study: Kernel Patching for an Invoice Service Cluster

### 19.1. System Context

Hypothetical organization **InvoiceHub** runs a critical invoice service cluster:

- 3 availability zones serving production API/Export Workers.
- Combined Linux VMs and Kubernetes workers in a cloud environment.
- Auto-scaling uses golden images built by an Image Factory.
- Some nodes handle batch jobs only; others run sensitive APIs.
- Log collectors, EDR, and KMS clients must keep operating post-reboot.
- Patch automation displays a "successfully installed" dashboard.
- Change/incident/risk management and maintenance policies exist.

The security team receives a vendor advisory for a kernel flaw affecting running builds. No real data is provided in this lesson; this is a **simulated scenario** to practice reasoning.

### 19.2. Step 1 — Identify Risk and Affected Assets

The team reviews:

1. Vendor affected/fixed kernel builds per distribution release.
2. Exploit preconditions and threat intelligence.
3. Cloud inventory, Kubernetes node list, and OS/EDR/vulnerability scanner data.
4. Business criticality, Internet exposure, workload privileges, and tenant data.
5. Golden images, stopped instances, and auto-scaling templates.
6. Maintenance and HA constraints.

Hypothetical reconciliation result: **120 production Linux hosts affected** by the advisory; additionally, the Image Factory holds an old template needing update, tracked separately as a **control artifact** to avoid double-counting against hosts.

### 19.3. Step 2 — Threat Scenarios

| Risk ID | Description | Security Implication |
|---|---|---|
| **R-KRN-01** | Kernel flaw exploited on host with privileged workloads | Local privilege escalation / isolation risk |
| **R-REBOOT-02** | Fix installed without reboot; vulnerable kernel still running | False assurance; attack path remains open |
| **R-HA-03** | Too many nodes rebooted simultaneously | Loss of quorum/capacity and availability |
| **R-AGENT-04** | EDR/audit agent incompatible with new kernel | Loss of detection/accountability |
| **R-IMAGE-05** | Auto-scaling spawns nodes from old template | Vulnerability returns after rollout |
| **R-ROLLBACK-06** | Uncontrolled rollback restores vulnerable host state | Recurring exploitation risk |
| **R-INVENTORY-07** | Offline/orphan nodes omitted from agent list | Skewed coverage and incomplete remediation |

### 19.4. Step 3 — Testing Requirements

| Requirement | Mandatory Question |
|---|---|
| **CR-01** | Is there an inventory of 120 affected hosts with owners and OS/build evidence? |
| **CR-02** | Does the patch source match the distro and fixed package state? |
| **CR-03** | Were compatibility, backup/recovery, and HA/quorum gates checked? |
| **CR-04** | Does each affected host have verified running kernel/livepatch coverage? |
| **CR-05** | Do EDR/audit/KMS/functional health checks pass post-activation? |
| **CR-06** | Were golden images and auto-scaling templates updated? |
| **CR-07** | Are pending reboot, failed, exceptions, and unreachable reported separately? |
| **CR-08** | Do post-checks, owners, risk decisions, and retests have evidence? |

### 19.5. Step 4 — Wave-Based Rollout Plan

~~~mermaid
flowchart TD
    A["Affected inventory: 120 hosts"] --> B["Vendor fix + risk/compatibility review"]
    B --> C["Test image + offline test"]
    C --> D["Canary in one availability zone"]
    D --> E{"Active fix + security/health PASS?"}
    E -- "No" --> F["Stop, triage, rollback/fail-forward"]
    E -- "Yes" --> G["Sequential rollout across HA groups"]
    G --> H["Reboot/recreate + verify each running node"]
    H --> I["Rebuild golden image + update launch templates"]
    I --> J["Fleet reconciliation + independent verification"]
    J --> K["PASS / pending reboot / failed / exception / unknown"]
    K --> L["Remediation, risk decisions, retest and continuous monitoring"]
~~~

### 19.6. Step 5 — Findings During the Hypothetical Rollout

After the waves, the initial dashboard reported most nodes "installed successfully". However, the reviewer separated:

| Group | Asset Count | Evidence |
|---|---:|---|
| Verified fixed state and health PASS | 86 | Runtime kernel/advisory match and post-patch tests |
| New kernel on disk, not yet rebooted | 12 | Patch logs clean, but old kernel running |
| Install/boot/health FAIL | 8 | Boot failure or security agent regression |
| Exception + temporary mitigation | 6 | Approved controls/risk decision, unpatched |
| Unknown/unreachable | 8 | Insufficient verification telemetry |
| **Total affected hosts** | **120** | Reconciled hypothetical inventory |

Beyond the 120 hosts, the Image Factory still referenced an image with the old kernel; if unfixed, **new nodes could recreate exposure**.

**Disallowed conclusion:** "Basically 100% patched because update jobs finished". Hypothetical actual data only supports:

~~~text
Verified patched hosts = 86
Affected production hosts = 120
Verified remediation coverage = 86 / 120 = 71.67%
Remaining nonverified = 34
Golden image finding = OPEN
~~~

### 19.7. Step 6 — Actions by Finding

**12 pending reboot:**

- Schedule maintenance windows by HA group.
- Reboot sequentially; verify active kernel and service/security health.
- Do not pre-confirm before reboot.

**8 failed:**

- Isolate affected canary/hosts if exploit and regression risk are significant.
- Analyze driver/agent/disk/boot logs.
- Fix compatibility issue, rebuild/replace, or roll back with a risk decision.
- Retest the exact version; never reuse a PASS from another build.

**6 exceptions:**

- Verify mitigations, risk owner approval, scope/expiry, and review triggers.
- Set a firm plan to patch/migrate; never convert to PASS.

**8 unknown:**

- Reconcile cloud/Kubernetes/agent inventories and investigate unreachability.
- If unverifiable, keep unknown status and escalate.
- Check for deleted/replaced assets to prevent double-counting.

**Golden image:**

- Rebuild image; test runtime kernel/agents.
- Update launch templates/node pools to the approved image.
- Reconcile newly spawned nodes from that image.

### 19.8. Step 7 — Assurance Claim Before and After Remediation

**Valid claim at initial assessment:**

> Within the scope of 120 InvoiceHub production Linux hosts verified affected by the vendor advisory, 86 hosts have the fixed state running and passed health/security gates; the remaining 34 hosts lack sufficient conditions or evidence to count as verified patched. The golden image has a separate open finding requiring remediation.

**Evidence:** Inventory, vendor mapping, update jobs, running kernels, security agent/health checks, exception approvals, and image factory configuration.

**Limitations:** Makes no claims regarding uninventoried cloud resources, other vulnerabilities, or vendor-managed assets outside scope. The claim does not mean no compromise occurred prior to patching.

Post-remediation:

- Update verification runs per host.
- Confirm golden images and fleet do not recreate vulnerable nodes.
- Close findings only with **sufficient runtime/effective-state evidence**.
- Record timestamp, release, reviewer, and any remaining exceptions.

## 20. Common Mistakes

| Mistake | Why Is It Dangerous? | Improvement |
|---|---|---|
| "Ran `apt-get update` so it's patched" | Only updates package metadata | Inspect installed packages and runtime |
| "Install success = fixed" | Kernel/daemon still runs old version | Check reboot/restart/activation |
| Relying on `uname -r` without distro advisory | Unknown fixed build/backport | Vendor-specific applicability mapping |
| Naive upstream version comparison | Distro backports may not change upstream number | Full package release and advisory evidence |
| Windows missing an old KB = vulnerable | Newer cumulative update may supersede | Build/KB applicability/supersedence |
| Skipping offline assets because scanner misses them | Missing inventory yields fake coverage | Reconcile independent sources |
| Marking stopped VMs N/A by default | May be vulnerable when powered on | Patch-before-activation policy |
| Patching running VMs without updating image | Scale-out spawns old machines | Image factory and runtime fleet checks |
| Patching container image instead of host kernel | Containers typically share the host kernel | Separate host OS vs. image dependencies |
| Patching host instead of container libraries | OS userspace inside image stays old | Rebuild/redeploy image and verify digest |
| "Cloud provider handles all OS patches" | Guest OS usually belongs to customer | Layer-by-layer responsibility mapping |
| Installing livepatch client means clean kernel | Incomplete coverage and needs activation | Verify advisory-specific livepatch |
| Running updates from unapproved repos | Package integrity/supply-chain risk | Trusted sources and signature verification |
| Rebooting whole cluster simultaneously | Quorum/capacity lost | Rolling waves + disruption gates |
| Canary judged by ping success alone | Audit/KMS/EDR/app may be broken | Security invariants and smoke/integration tests |
| No rollback plan | Patch regression prolongs outage | Preflight, backups, and recovery drills |
| Rollback to vulnerable image while keeping PASS | CVE risk returns | Reclassify affected + mitigation/exception |
| Ignoring CVE due to low score | May be exploited in specific environment | Threat/exposure/risk-based triage |
| Deferring exploited CVE to next cycle | Extended attack window | Emergency triage and interim controls |
| "Have WAF" = kernel bug patched | WAF does not block all attack paths | Scope mitigation and verify efficacy |
| Deleting scanner false positives without evidence | Hides real findings | Vendor mapping and reviewer disposition |
| Adding exceptions to verified patched | Fake compliance | Separate state + risk owner/expiry |
| Patch job success ends the workflow | Host, kernel, and security health unreconciled | End-to-end evidence |
| Checking OS runtime only, skipping firmware/drivers | Vulnerabilities exist in lower layers | Platform vendor advisory responsibility |
| Closing ticket upon creating change request | Remediation not executed | Closure after verified state/retest |
| Storing secrets inside audit logs | Evidence becomes a leak vector | Data minimization and access controls |
| Ignoring EOL OSes | Fixes may no longer exist | Migration/isolation and explicit risk treatment |
| Metrics counting only agent-installed hosts | Unmanaged/unreachable excluded | Independent population reconciliation |

## 21. Practical Exercises

### Exercise 1 — Building an Asset Inventory for OS Patch Management

An organization has Linux VMs, Windows domain controllers, Kubernetes nodes, employee laptops, 3 golden images, and 2 vendor-managed devices. The CMDB lists 150 assets, EDR sees 160, cloud API sees 165, and the patch agent sees only 142.

**Task:** Design an **inventory reconciliation** workflow; specify asset ID, OS/build, owner, criticality, environment, update channel, runtime state, last seen, and source-of-truth. Classify **unknown/unreachable/stopped/provider-managed** assets and define the coverage denominator.

**Self-check:** Do not treat the 142 agent-managed assets as the entire fleet while ignoring source discrepancies.

### Exercise 2 — Applicability and Distro Backports

A scanner reports a Linux package with an upstream version lower than the CVE fixed version. However, the distribution vendor states the package release includes a backported fix.

**Task:** List the data to collect (OS release, full package version/release, advisory, installed state, runtime state), write a verification decision record, and explain when retesting is/isn't needed. Describe how to handle a scanner that keeps reporting affected.

**Self-check:** Do not mark false positive solely because an operator says "it was backported" without vendor evidence.

### Exercise 3 — From Threat Intelligence to Patch Prioritization

Three OS vulnerabilities:

- A: Kernel privilege escalation on a production bastion used by admins.
- B: Remote service vulnerability with exploitation evidence on an Internet-facing gateway.
- C: Vulnerability with the same high severity score on an isolated offline lab host.

**Task:** Build a table of CVE/advisory, exploit preconditions, exposure, criticality, impact, mitigations, vendor fix, and decision owner. Propose priority order and emergency/normal rollout options **without inventing deadlines**.

**Self-check:** Do not use CVSS score as the sole factor, and do not equate "not Internet-facing" with "zero risk".

### Exercise 4 — Kernel Installed but Not Rebooted

A host installed a fixed kernel package on Monday; by Thursday `uname -r` still returns the old kernel. The installation dashboard reports 100% SUCCESS.

**Task:** Explain why the "patched" claim is false, write a specific activation requirement, positive/negative tests, and evidence. Build a follow-up plan to reboot by HA group.

**Self-check:** Distinguish installed, pending reboot, running kernel, livepatch coverage, and security health.

### Exercise 5 — Rolling Patch for a 5-Node Cluster

A critical service has 5 nodes whose quorum/capacity constraints are not yet provided. A kernel change requires rebooting each node.

**Task:** Propose **mandatory pre-deployment questions** on quorum, replicas, max unavailable, stateful traffic, and recovery; then design canary/rollout gates and stop conditions. Do not assume rebooting 2 nodes simultaneously is safe without cluster topology.

**Self-check:** Do not treat "5 nodes" as sufficient info to determine quorum/safe parallelism.

### Exercise 6 — Windows Cumulative Updates

A Windows Server lacks an older KB in `Get-HotFix` output, yet displays a newer build. A scanner flags the missing KB.

**Task:** Write a workflow to inspect OS edition/build, vendor advisory, supersedence, update history/pending reboot, and scanner evidence. Describe when to conclude verified, false-positive, or UNKNOWN.

**Self-check:** Do not rely solely on `Get-HotFix` or a single KB identifier.

### Exercise 7 — Cloud VMs and Golden Images

An auto-scaling group has 40 VMs; 35 were updated in-place and 5 replaced. However, the launch template still points to the old image, and a new node spawns after the patch window.

**Task:** Design remediation for **golden image → launch template → runtime fleet**. Write a negative test detecting nodes using old images, inspect runtime kernels, and explain how to compute coverage when fleet size fluctuates.

**Self-check:** Do not report completion just because the image factory built the patch or 35 VMs installed it.

### Exercise 8 — KMS/EDR After OS Patch

A canary Linux node booted the new kernel, but EDR stopped sending telemetry; the KMS client times out, preventing the application from decrypting data.

**Task:** Define security/functional acceptance gates, severity by business impact, rollout stop, rollback/fail-forward options, preserving security invariants, and retesting. Write one Gherkin scenario for canary gate failure.

**Self-check:** Do not mark the canary PASS just because the OS version is right; verify both end-to-end services and security monitoring.

### Exercise 9 — Zero-Day Without a Fix

An OS network service has an actively exploited vulnerability. The vendor has no patch yet; the service runs in production and cannot be shut down immediately.

**Task:** Write a **temporary mitigation plan** covering asset scope, network reachability, detection, change owner, exception authority, review cadence, and criteria to transition to patching. Propose tests verifying the mitigation on the exact attack path.

**Self-check:** Do not flip status to PATCHED with only a firewall mitigation; do not forget incident investigation if compromise signs exist.

### Exercise 10 — Calculating Status-Accurate Coverage

A campaign has 120 affected hosts: 86 verified, 12 pending reboot, 8 failed, 6 exceptions, and 8 unreachable. A report proposes combining verified + pending + exception as "essentially compliant".

**Task:** Calculate verified coverage, classify the remaining 34 assets, and state risks and next actions per group. Write a scoped assurance claim with limitations; explain why the proposed summation is invalid.

**Self-check:** Do not turn exceptions into PASS, and do not exclude unknown assets from the denominator once known to be affected.

### Exercise 11 — Rollback and Re-Exposure Risk

After a kernel patch, a storage controller driver fails. Operations intends to roll back all VMs to the old image.

**Task:** Compare rollback, fail-forward, image replacement, vendor workarounds, and workload migration. Define data consistency, downtime, credential/audit checks, and how to manage CVE risk if returning to a vulnerable kernel.

**Self-check:** Do not treat snapshot restore as guaranteeing consistent transaction recovery or unchanged security state.

### Exercise 12 — Designing a Continuous Patch Assurance Program

An organization wants a patch management dashboard spanning multiple OSes/distributions, cloud accounts, endpoints, and managed services. Currently the dashboard only ingests "install success" from agents.

**Task:** Design statuses, inventory sources, advisory mappings, risk tiers, activation/health evidence, metrics with denominators, and change-triggered reassessment. Propose mechanisms for **stale scans, EOL OSes, golden-image drift, exceptions, and revoked patches**.

**Self-check:** Outputs must support **evidence-based decisions**, not just installation success rates.

## 22. OS Patching Assessment Checklist

### 22.1. Scope and Risk

- **Asset inventory:** Are physical, VM, cloud, cluster nodes, laptops, templates, offline, and vendor-managed assets inventoried?
- **Owner:** Does each asset/OS layer have a business/system/patch execution owner?
- **OS lifecycle:** Are OS release/build, support status, architecture, and patch channel identified?
- **Population:** Are CMDB/cloud/EDR/patch agent/scanner reconciled to detect gaps?
- **Threat intelligence:** Are vendor advisories, CVEs, exploitation signals, and risk triage active?
- **Applicability:** Are affected/fixed builds determined per exact OS/distribution/backport/supersedence?
- **Exposure:** Are network, user privileges, data, dependencies, and isolation reviewed?
- **Deadlines:** Are SLAs/priorities derived from policy/risk owners rather than CVSS score alone?
- **No fix:** Are mitigations/monitoring and risk owners clear, without counting as patched?
- **Unsupported:** Are migration/isolation/risk decisions established for EOL OSes?

### 22.2. Pre-Deployment Controls

- **Trusted source:** Are update catalog/repo/signatures/vendor channels approved?
- **Preconditions:** Were disk space, dependencies, package conflicts, and kernel/driver/agent compatibility checked?
- **Change approval:** Are change ID, scope, owner, and emergency authority documented?
- **Backups:** Are recovery/restore plans verified per workload, not just nominal snapshots?
- **Fail-forward/rollback:** Are options and limits clear, without unmanaged re-exposure?
- **HA/quorum:** Were capacity, disruption budgets, replication, and reboot sequencing analyzed?
- **Canary:** Is a production-representative subset tested with security/functional gates?
- **Maintenance:** Are communications, incident escalation, maintenance windows, and stop conditions defined?
- **Least privilege:** Are automation credentials, logging, and secrets controlled?

### 22.3. Deployment and Effective-State Verification

- **Installed package:** Does it match vendor package/KB/build/advisory mapping?
- **Reboot:** Where required, did reboot succeed and is the running OS/kernel verified on the new version?
- **Livepatch:** Were coverage/install/activation verified for the specific CVE, not just client presence?
- **Service restart:** Have userspace processes loaded the fixed library version?
- **Functional health:** Do APIs, batch jobs, data workflows, storage, network, and cluster services pass?
- **Security health:** Are firewalls, IAM, EDR, audit, KMS, encryption, and policies intact?
- **Cloud/image:** Are golden images, launch templates, node pools, and running instances synchronized?
- **Container host:** Are host kernel and userspace base images evaluated separately?
- **Firmware:** Are advisories requiring driver, microcode, or boot/firmware updates reviewed?
- **Failures:** Are install failures/reboot issues/quorum violations prevented from being marked PASS?

### 22.4. Assurance and Reporting

- **States:** Are DISCOVERED, PENDING, INSTALLED, REBOOT, VERIFIED, FAILED, EXCEPTION, and UNKNOWN separated?
- **Evidence:** Are asset ID, vendor mapping, package state, running state, health, and reviewer complete?
- **Negative tests:** Are pending reboot, wrong kernel, stale image, trusted source, rollback, and offline host tested?
- **Population integrity:** Are missing-agent assets, stopped instances, auto-scaling, and legacy nodes checked?
- **Metrics:** Are denominators, denominator assumptions, cutoffs, coverage, and evidence freshness published?
- **On-time:** Measured against **verified fixed state** timestamp, not just install timestamp?
- **Exceptions:** Do they have risk owners, expiries, mitigation tests, and remediation schedules?
- **Findings:** Do they have root causes, owners, risk, closure criteria, and retest evidence?
- **Security incidents:** When compromise is suspected, are investigation, containment, and credential rotation coordinated?
- **Audit:** Are patch change/reboot/failure records protected and free of unnecessary secrets?
- **Continuous:** Are re-evaluations triggered when advisories, OS releases, images, clusters, vendors, or exposure change?
- **Claims:** Do conclusions cover only verified OSes/fleets/advisories/time windows?

## 23. Summary

For every advisory affecting an operating system, security assurance must answer sequentially:

1. **Who is affected?** Have asset identity, OS/build, packages/kernels, and exposure been reconciled from trusted inventories?
2. **Which fix applies?** Have vendor advisories, fixed versions/backports, dependencies, and update sources been verified?
3. **Risk and deadline?** What are the exploitation status, business impact, and deadline or exception under proper authority?
4. **Is deployment safe?** Are canary, maintenance, HA/quorum, backups, and rollback/fail-forward prepared?
5. **Is the patch effective?** Do installed packages/KBs require reboots/restarts/livepatches, and has runtime actually transitioned to the fixed state?
6. **Is the system still secure and operational?** Do service health, IAM, KMS, audit, EDR, and data integrity pass?
7. **How is the full population handled?** Are there unknown, pending, failed, EOL, exception, or still-vulnerable golden images?
8. **Evidence and follow-up?** Are test logs, policy versions, reviewers, risk owners, finding closures, and reassessment triggers in place?

**Key takeaway:** **OS patching** is not merely running an update tool. It is a verifiable process for managing **security risk and availability**, from **advisory → affected inventory → trusted fix → staged deployment → activation → runtime/security verification → evidence → remediation/retest**. In **security assurance**, "patched" may be claimed only when the **fixed state is active within a defined scope**, mandatory protections remain operational, and **the asset denominator and cases lacking sufficient evidence** are disclosed honestly.
