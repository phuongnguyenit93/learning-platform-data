# Host Security: Evidence-Based Host Security Assessment in Platform Assurance

## 1. The Problem: Is a Hardened Host Truly Secure?

An Invoice SaaS operations team declares a secure configuration across all hosts: administrative login only via bastion, kernels patched, internal firewalls restricted to necessary ports, monitoring agents running, data encrypted, and workloads without root privileges. Compliance reports show most hosts meet the baseline. However, during an investigation, the team discovers an older VM still accepting SSH from the Internet; a Kubernetes worker node not rebooted after a kernel update; an EDR agent that stopped sending events even though the service still reports running; and a backup snapshot still containing a revoked secret.

The issue is not only **missing security controls**, but also **missing evidence proving those controls are operating on the right set of hosts at the right time**.

**Host security** comprises the measures protecting the operating system, firmware, hardware/virtualization resources, system services, local identities, network interfaces, processes, files, storage, auditing, and runtime state of a host against unauthorized access, modification, or abuse.

**Host security assurance** is the structured evaluation demonstrating that those measures are **appropriately designed, properly implemented, operating effectively, and continuously monitored**, using evidence with provenance, freshness, scope, and repeatability.

In the **SECURITY_SECURITY_ASSURANCE** module, this content supports the objective of establishing an evidence-based assessment showing how well a system meets security goals through risk analysis, security requirements, controls, testing, auditing, and remediation. This lesson goes beyond a list of “settings to enable”; it explains **how to prove host posture and residual risk on a real system**.

Core reasoning chain:

**Business service → host/asset identity → threat & security requirement → approved host baseline → effective host state → adversarial/negative verification → evidence → finding/remediation → retest → continuous assurance.**

### Cross-Cutting Scenario

The examples use a hypothetical Invoice SaaS featuring Java/Spring APIs, export workers, PostgreSQL, Kubernetes nodes, a bastion VM, cloud IAM, object storage, and monitoring. Device names, hostnames, command outputs, versions, and finding IDs are illustrative and do not reflect a real environment.

## 2. Distinguishing Host Security, Host Hardening, and Platform Assurance

| Concept | Focus | Evidence Needed |
| --- | --- | --- |
| **Host security** | Controls protecting a host and its workloads/identities. | Effective permissions, services, kernel state, network, and audit. |
| **Host hardening** | Reducing attack surface and establishing secure defaults. | Versioned baseline, applied settings, readback. |
| **Configuration assurance** | Reconciling expected, deployed, and effective settings. | Config state, process/load behavior, drift detection. |
| **Vulnerability management** | Finding, triaging, and treating vulnerabilities on hosts/packages. | Advisory applicability, affected assets, verified fixed state. |
| **Patch management** | Planning, applying, and activating updates. | Package/firmware version, reboot, regression tests. |
| **Platform assurance** | Assessing the platform/OS/virtualization trust chain and shared infrastructure. | Cross-layer control effectiveness, trusted evidence, and risk. |
| **Security assurance** | Overall argument for how well security objectives are met. | Claim–Argument–Evidence, limitations, accepted risk. |

### A Correct Configuration File Is Not Enough

A baseline file may specify that SSH allows only public-key authentication; yet the `sshd` process may be reading a different file, a port-forwarding proxy may bypass the bastion, or local root credentials may be accessible via a hypervisor console. **Approved configuration** does not by itself prove **effective attack surface**.

### A Green Scanner Is Not Enough Either

A “0 high findings” result may happen because hosts are missing from inventory, the scanner lacks permissions, an agent is offline, or the vendor backported a fix that does not match a naive version matcher. One must know the **denominator, scope, measurement source health, and actual verification method**.

## 3. What Is a “Host” Across Different Deployment Models?

Not every system grants an organization the same level of host control.

| Model | Host Under Consideration | Responsibilities Potentially Held by the Organization | Typically Provider-Managed Portion |
| --- | --- | --- | --- |
| **Bare metal/on-prem** | Firmware, hardware, hypervisor if present, OS. | Nearly all boot, OS, network, access, storage, physical processes. | Possibly vendor hardware/software support. |
| **IaaS VM** | Guest OS/instance and workload. | Guest patching, local identities, configuration, disk encryption controls, virtual network, workload credentials. | Physical host, hypervisor infrastructure, parts of cloud fabric. |
| **Managed Kubernetes** | Worker nodes/node pools, containers; control plane largely provider-managed. | Node image/version per service, workloads, service accounts, CNI/policies depending on platform, pod security. | Managed control plane/underlying hardware per contract. |
| **Self-managed Kubernetes** | Control plane, worker nodes, guest OS, etcd. | Cluster OS/hardening/patching/identities/network, workloads, and recovery. | Physical fabric if running on IaaS. |
| **PaaS/serverless** | Provider-operated runtime boundary. | Application config, package/runtime selection (if selectable), IAM, data access, function permissions, and logs. | OS/hypervisor patching, host isolation, physical infrastructure. |
| **Managed database** | Underlying provider host/OS/engine. | DB roles/config/client security/engine options within permissions, data protection, backup contracts. | Host OS/physical security, managed engine maintenance per SLA. |

### Shared Responsibility Rule

Do not conclude “the host is protected” solely because a cloud provider publishes hardening claims. With IaaS, the guest OS is the tenant's responsibility; with managed services, require evidence matching **the service contract and provider assurance reports** for provider-managed layers while verifying customer-owned controls.

### Scope Without Host-Level Access

With serverless, boot measurements or kernel audits from the physical host may not be obtainable. The status must be **provider-managed/covered by supplier assurance** with corresponding evidence and limitations, never fabricating a PASS with a command that cannot run.

## 4. Threat Model at the Host Boundary

A host has many more access paths than its public HTTP port:

- Network exposure: SSH/RDP/WinRM, service ports, out-of-band management.
- Local access: OS users, sudo/admin groups, remote sessions, debug shells.
- Workload compromise: exploited application gaining process control.
- Kernel/driver/firmware vulnerability: privilege escalation or persistence.
- Host-to-host lateral movement: shared credentials, unrestricted egress, weak segmentation.
- Hypervisor/VM/container escape or co-residency risks depending on platform.
- Storage/backup compromise: disks, swap, crash dumps, snapshots, images.
- Supply-chain/configuration tampering: packages, boot artifacts, agents, scripts, IaC.
- Telemetry evasion: agent disabled, audit policy modified, collector offline.
- Administrative misuse: break-glass abuse, unmanaged accounts, direct console access.

### A Host-Level DFD

~~~mermaid
flowchart LR
    U["External user / partner"] --> G["Approved gateway"]
    G --> H["Invoice API host / workload"]
    A["Admin with privileged access"] --> B["Bastion / JIT access"]
    B --> H
    H --> D["Database / export storage"]
    H --> S["Secret and identity services"]
    H --> L["Host audit / EDR / log shipper"]
    L --> C["Security monitoring"]
    P["Cloud / hypervisor control plane"] --> H
    O["Backup / snapshot service"] --> H
    X["Untrusted workload input"] --> H
~~~

Every arrow asks: **who can initiate the connection, under which identity, through which control, what data is handled, and who can tamper with evidence?** A host with a proper firewall can still be abused if its service identity or cloud control-plane permissions are overly broad.

### Attacker Capabilities

Distinguish **remote anonymous**, **authenticated tenant**, **compromised application process**, **malicious local user**, **privileged administrator**, and **provider/control-plane compromise**. A test passing against a remote anonymous attacker does not imply a local root or compromised process is also blocked.

## 5. Security Objectives and Testable Host Requirements

| Objective | Example Requirement | What Must Be Proven |
| --- | --- | --- |
| **Confidentiality** | Only authorized identities can read data/secrets on the host. | File/ACL/IAM, encryption, negative access tests. |
| **Integrity** | Boot, system binaries, configuration, and packages are protected from unauthorized modification. | Trusted boot/config provenance, integrity monitoring, change audit. |
| **Availability** | Critical services remain hardened while meeting recovery/SLO targets. | Health, backups, failover, controlled maintenance tests. |
| **Least privilege** | Admins/workloads have only the permissions needed for their purpose. | OS groups/sudo/capabilities/cloud roles and denied-use results. |
| **Attack-surface reduction** | Disable or isolate unnecessary services/ports. | Listening services, actual firewall/network reachability. |
| **Patch effectiveness** | Hosts run fixed kernel/packages within advisory scope. | OS build, running kernel, reboot/live-patch evidence. |
| **Detection/accountability** | Security-relevant events are collected completely, securely, and with accurate timestamps. | Audit source health, canary event, SIEM correlation. |
| **Resilience/recoverability** | Clean recovery and data/identity verification paths exist. | Tested restore/rebuild, backup encryption, and access controls. |

### Writing Testable Requirements

Avoid writing only “hosts must be hardened.” Better examples:

**REQ-HOST-SSH-01:** “Production Linux hosts in the application tier disallow SSH password authentication from the public Internet; administrative access must traverse an approved access path, verified by effective daemon config, network reachability, and period logs.”

**REQ-HOST-KERNEL-02:** “All production nodes affected by advisory A must run a vendor-fixed kernel/firmware state, not merely have the package installed awaiting reboot.”

**REQ-HOST-AUDIT-03:** “Every host in inventory must generate and transmit a canary security event through an operational monitoring source; inactive collectors are marked UNKNOWN/FAIL per policy.”

### Traceability

Each requirement must map to an asset class, severity/risk, baseline, evaluation method, evidence source, owner, and retest condition. Without asset/owner mapping, measurements lack a denominator.

## 6. Asset Inventory and Host Identity

Host security analysis begins with establishing **which hosts exist and what data/privileges they hold**.

### Useful Identifiers

- Cloud instance ID/resource URI/subscription/account/region.
- Bare-metal serial/asset tag, hardware model, ownership.
- VM ID/hypervisor cluster, image lineage.
- Hostname/FQDN/DNS/IP **as mutable attributes**, not the sole identity.
- OS distribution/build/kernel, architecture, and patch channel.
- Kubernetes node UID/pool/cluster, machine image, node labels/taints.
- Business service/team owner, data classification, and criticality.
- Environment: production, staging, DR, ephemeral/build hosts.
- IAM/service accounts, local admin groups, management interfaces.
- Decommission status, backup/snapshot relationships, and recent observations.

### Why Hostname Is Not Enough

Hostnames can be reused after rebuilds; IPs can change during autoscaling. If a finding is tied to an IP whose instance was replaced, **historical mapping over time** is required to know whether the vulnerability was fixed, which instance still exists, and whether backups/logs of the old host still need controls.

### Independent Inventory Sources

Reconcile **cloud compute APIs, hypervisor inventory, Kubernetes node APIs, endpoint management/EDR, scoped DHCP/DNS/network discovery, CMDB, and IaC**. Do not take the asset list solely from the scanner whose coverage you are trying to measure.

### A Dashboard Pitfall

EDR reports 150/150 registered hosts healthy while cloud inventory shows 164 active instances; the 14 instances lacking an agent must be recorded as a **coverage gap**, not dropped from the denominator.

## 7. Classifying and Prioritizing Hosts by Risk

| Host Tier | Examples | Key Risks | Assurance Depth |
| --- | --- | --- | --- |
| **Tier 0 / privileged control** | Identity infrastructure, domain controllers, bastions, signing/build servers. | Controls many identities/systems, lateral movement. | Strong admin controls, integrity, independent audit, recovery. |
| **Tier 1 / sensitive data path** | Invoice API nodes, DB hosts, export processing. | Confidential data/transaction integrity/tenant boundaries. | Host + workload IAM, encryption, access tests, patching/EDR. |
| **Tier 2 / supporting** | Batch workers, metrics collectors, integration proxies. | Lateral movement, telemetry gaps, and data leakage. | Risk-based baseline, egress, source health. |
| **Temporary/ephemeral** | CI runners, autoscaled workers, test environments. | Transient secrets, unmanaged images, short-lived blind spots. | Image attestation, bootstrap checks, lifecycle events. |

These tiers are **illustrative** and do not replace an organization's formal risk classification. A “supporting” telemetry host authorized to collect sensitive logs can become a **high-value target**. Business impact and privilege must determine actual depth.

### Principle

Do not count every host as an equal unit of risk. A compromised signing host can impact many production workloads even though it is a single asset.

## 8. Chain of Trust: Firmware, UEFI, and Secure Boot

Host security begins before the OS runs. Layers typically include:

1. Firmware/UEFI and boot configuration.
2. Firmware trust anchors, bootloader, and boot artifacts.
3. Kernel/hypervisor and early boot policies.
4. OS services, local authentication, and process startup.
5. Application workloads and management agents.

**Secure Boot** typically verifies signatures of supported boot components against a trust policy; **measured boot** can record measurements into TPM PCRs for attestation. The two concepts are related but not equivalent: a machine with “Secure Boot enabled” does not automatically have a complete remote attestation system.

### Verification Requirements

- Do hardware/VM support and the threat model require Secure Boot/TPM?
- Is the firmware/bootloader/kernel signature trust chain properly configured for the platform?
- How are boot key databases, policies, recovery paths, and updates governed?
- Are measured boot/TPM and baseline/reference measurements supported?
- Can a host boot from removable/alternate media or an uncontrolled recovery path?
- Do firmware/microcode versions have known vulnerabilities or support gaps?
- If attestation is used, does the verifier validate device identity, nonce/freshness, and reference policy?

### Do Not Conclude from a Single Flag

“SecureBoot=true” is an observation that requires provenance checking. It does not prove all kernel modules are authenticated, memory integrity is intact, or operators cannot change firmware settings. Evidence **appropriate to the platform, boot history, and policy** is required.

### Assurance Limitations

TPM attestation can support assessing **measured state**, but does not itself prove software is free of vulnerabilities or post-boot runtime compromise. The assurance argument must state the exact **PCRs/policies, device/VM type, verifier, freshness, and trust assumptions**.

## 9. OS/Kernel Runtime: Installed Package vs. Active Fix

A kernel update may install cleanly while the **running kernel** remains the old version until reboot. With live-patch technologies, hotfix scope can also be limited, and applied/covered patch status must be verified per vendor guidance.

| Stage | Evidence | Cannot Yet Conclude |
| --- | --- | --- |
| **Candidate selected** | Vendor advisory, affected/fixed versions. | Host received the fix. |
| **Downloaded** | Package cache/repository record. | Package installed. |
| **Installed** | OS/package transaction and installed build. | Kernel/driver/process loaded the fix. |
| **Activation pending** | Reboot/restart scheduled, process uses old library. | Vulnerability is remediated. |
| **Effective fix** | Running kernel/build/package/vendor backport evidence, process reload. | All dependent services remain functional and regression-free. |
| **Verified** | Readback + targeted security checks + service health. | Entire organization fixed if only one host tested. |

### Version Semantics

Do not compare version strings naively like “2.10 is greater than 2.9” or use upstream versions to judge backported distro packages. Use **vendor/distribution advisories, exact package builds/revisions, supported kernels, and effective state**.

### Correct Conclusion

“Kernel patch installed on host H” differs from “host H is running a fixed kernel compliant with advisory A.” For agents/plugins/daemons that already loaded old libraries, a **process restart or workload replacement** may be necessary.

## 10. Host Security Lifecycle

~~~mermaid
flowchart TD
    A["Approved platform baseline and image"] --> B["Provision / enroll host identity"]
    B --> C["Boot trust and first configuration"]
    C --> D["Apply OS security policies and accounts"]
    D --> E["Patch, agents, network and storage controls"]
    E --> F["Verify effective host runtime state"]
    F --> G["Serve authorized workloads"]
    G --> H["Monitor drift, events, vulnerabilities"]
    H --> I{"Compliant and evidence current?"}
    I -- "No / unknown" --> J["Incident, finding, isolation or remediation"]
    J --> E
    I -- "Yes" --> K["Versioned assurance evidence"]
    K --> L["Rebuild / rotate / decommission when needed"]
    L --> B
~~~

### Four Distinct Phases

**Provisioning:** identity enrollment, bootstrap secret delivery, and golden image trust.

**Steady state:** patching, access controls, telemetry, configuration drift, incident monitoring.

**Recovery/rebuild:** clean artifacts, credential rotation, restore/attestation, and reintegration.

**Decommission:** revoking identities, detaching storage, removing DNS/network permissions, handling residual disks/snapshots/logs, and retention.

### Deleting a Host Does Not End All Risks

Volumes, snapshots, AMI/image templates, backups, or secrets can persist after termination. Decommission evidence must cover **associated data and credentials**, not merely cloud instance state = terminated.

## 11. Local Identity, Groups, and the Principle of Least Privilege

A host may have local users, service accounts, OS groups, sudoers/admin privileges, machine accounts, and identities from directory/identity providers. Proper assessment requires more than counting accounts.

### Controls Needed Per Threat Model

- Every local/remote account has a clear purpose, owner, and lifecycle.
- Administrative privileges are granted only to necessary actors and durations.
- Default, shared, or orphan accounts are disabled/removed when unneeded following change procedures.
- Service identities do not allow interactive login unless legitimately required.
- Authentication uses approved mechanisms; plaintext passwords/keys are not stored in scripts.
- OS group permissions, sudoers, Windows local administrators, and service logon rights are verified for effective privilege.
- Credentials/keys of decommissioned accounts are revoked/rotated.
- Break-glass accounts have emergency workflows, monitoring, time-bounded use, and periodic tests.
- Privilege elevation events are audited and alerted as needed.

### Account Existence Is Not Inherently Risky; Unmanaged Privilege Is

A system account for a daemon may be necessary; the question is **whether it has a login shell, SSH access, write privileges, tokens, or group grants beyond its purpose**. Conversely, someone with no local account may still hold admin privileges via the cloud control plane or SSO mapping.

### Effective Privilege

“The app runs non-root” is insufficient if it holds powerful Linux capabilities, host filesystem mounts, a privileged cloud role, or access to a container runtime socket. Evaluate **combined privileges across host, workload, and cloud**.

## 12. Remote Administration: SSH, RDP, WinRM, Bastion, and JIT

Remote administration is one of the highest-value attack paths to a host.

| Control Domain | Question | Appropriate Evidence |
| --- | --- | --- |
| **Entry** | From which networks can the host be administered? | Effective firewall/cloud security group + bounded reachability. |
| **Identity** | Who logs in and with what authentication? | Effective daemon/policy, access logs, SSO integration. |
| **Privilege** | After login, what privileges can the actor elevate to? | OS groups/sudo/JEA/JIT policy and denied tests. |
| **Session** | Are session timeouts/recording/auditing per policy? | Session metadata/events; redact secrets. |
| **Break glass** | Is there an independent, monitored emergency path? | Approved runbook, controlled drill, audit. |
| **Credential** | How are keys/certs/passwords issued, rotated, and revoked? | Inventory, lifecycle events, and old-key rejection test. |
| **Path bypass** | Are there direct consoles, VPNs, cloud session managers, out-of-band management? | Route list, privileged action map, provider APIs. |

### Linux SSH

A baseline may disallow password login or direct root login. However, one cannot read a single line from `sshd_config` and stop there: the daemon may use **Include, Match blocks, command-line overrides, or a different configuration file**. For OpenSSH, inspection must examine **effective daemon configuration in the proper connection context**, service process/state, and network exposure.

### Windows RDP/WinRM

Inspect Network Level Authentication, encryption/profiles, local group permissions, firewall scope, privileged logon rights, remote management policy, and auditing. A registry/GPO setting may be overridden or unapplied; effective policy and test views are required.

### “Port 22 Closed” Does Not Prove Administration Is Controlled

A host may expose cloud console/session manager, privileged APIs, Kubernetes exec, or hypervisor access. A **host access map** must include all legitimate paths as well as unapproved ones.

## 13. JIT/PAM, Break-Glass, and Administrative Evidence

**Just-in-time (JIT) privileged access** and **Privileged Access Management (PAM)** can constrain administrative duration and privileges, yet still require runtime verification:

1. Request includes identity and business justification.
2. Approval matches the appropriate role or approved emergency mechanism.
3. Grant is actually scoped by host/action/time window.
4. Actions are executed under an attributable identity, not an anonymous shared account.
5. Grant is revoked per expiration/revocation policy.
6. Audit trail links request → approval → session → commands/category → revocation.
7. Evidence does not contain raw passwords/session tokens.

### Break-Glass Does Not Mean Bypassing Everything

An emergency account may need to exist to recover systems when the IdP is down, but it should have **custody controls, alerting, session accountability, recovery rehearsal, and post-use credential rotation**. If the recovery path has never been tested, do not conclude “break-glass is effective.”

### Without a PAM Product

Policy can still be enforced via OS groups, SSH certificates, short-lived cloud sessions, and access logs. Assurance level depends on threat/risk; buying a PAM product does not automatically make the control effective.

## 14. Linux Hardening: Services, Permissions, and Kernel Policy

A Linux host needs a baseline tailored to its distribution, version, and workload. Key control areas:

| Area | Check | Common Pitfall |
| --- | --- | --- |
| **OS support** | Vendor-supported distribution/release, patch channel. | Running an EOL image simply because the scanner shows few findings. |
| **Running services** | Only required daemons run and listen. | Disabling one package while another service still listens on a port. |
| **Package provenance** | Signed trusted repositories/packages, version pinning. | Scripts downloading binaries without provenance verification. |
| **Filesystem perms** | Owner, group, mode, ACLs, service home/temp access. | World-readable secrets or writable binary directories. |
| **Sudo/polkit** | Least-privilege elevation. | Unrestricted/wildcard admin rules for application users. |
| **Kernel settings** | Network/memory/process controls per security baseline. | Copying sysctl settings from another benchmark and causing an outage. |
| **Linux capabilities** | Processes retain minimal capabilities. | Non-root user with CAP_SYS_ADMIN or broad ambient capabilities. |
| **MAC** | SELinux/AppArmor profiles appropriately enforced. | Profiles exist in complain/permissive mode or workloads run unconfined. |
| **Audit** | Auditd/journald and shipper have integrity/coverage. | Service healthy but events never reach SIEM. |
| **Temporary files** | Mounts/permissions, race protection, cleanup. | Secrets stored unprotected in `/tmp/shared`. |
| **Core dumps/swap** | Data sensitivity, encryption, retention/access. | Crash dumps holding uncontrolled memory secrets. |
| **Time** | NTP/time sync and event consistency. | Clock drift breaks audit correlation. |

### Compatibility Matters

For example, setting a container root filesystem read-only can break apps writing temporary files; disabling a key service can break telemetry; changing networking sysctls can disrupt cluster networking. Security hardening requires **functional/resilience tests**, rollback plans, and exception governance.

### Do Not Apply Ad-Hoc Fixes Blindly

For production, prefer **golden images/immutable rebuilds, configuration management, and approved changes** over manual edits across servers followed by post-hoc compliance scanning. Any in-place emergency fix must have an owner, log, evidence, and reconciliation back to the desired baseline.

## 15. Windows Host Security: Policy, Local Admins, and Endpoint Controls

For Windows Server, policy and control sources may include domain Group Policy, local policy, security baselines, Microsoft Defender/EDR, firewall, BitLocker (where appropriate), event logs, and management agents.

### Questions to Assess

- Are the OS build/support status and cumulative updates actually effective?
- Does Local Administrators membership contain only approved users/groups, including nested domain groups?
- Is RDP/WinRM access restricted by identity, network, and logon rights?
- Do remote management auth/protocols and delegated privileges align with policy?
- Are Defender/EDR protection/tamper settings and agent telemetry genuinely healthy?
- Are Windows Firewall active profiles/rules appropriate for the network context?
- Are account lockout/session policies and security event auditing effectively enforced?
- Do service accounts, scheduled tasks, and privileged services use managed credentials?
- Do SMB/file shares/NTFS ACLs and backup/storage access match data classification?
- Are device encryption/BitLocker recovery/key escrow aligned with the threat model?
- Is there local policy/GPO precedence or conflicting policy skewing expected state?

### GPOs May Be Unapplied or Overridden

A linked GPO does not mean a host has received and properly enforced it. **Resultant/effective policy**, policy refresh status, local overrides, group memberships, and behavioral tests are required. Cloud-joined or hybrid endpoints add multiple management channels as well.

### Do Not Measure EDR by a Desktop Icon

A running service status does not guarantee definitions/sensors, policy, cloud connectivity, tamper detection, and the event pipeline are working. A controlled security event with SIEM/EDR readback is worth more than an “agent installed” screenshot.

## 16. Mandatory Access Control: SELinux, AppArmor, and Sandbox Profiles

**Discretionary Access Control (DAC)** relies on owner/group/file permissions; **Mandatory Access Control (MAC)** such as SELinux/AppArmor constrains processes even when accounts hold broader permissions. Assurance must understand **policy enforcement mode and coverage**.

| Attribute | Check |
| --- | --- |
| **Availability** | Kernel/OS support, module/profile installed. |
| **Mode** | Enforcing, permissive/complain, or disabled depending on platform. |
| **Coverage** | Which services/processes belong to a domain/profile; are any paths unconfined? |
| **Policy** | File/network/capability permissions scoped to purpose. |
| **Exceptions** | Do additional allow rules have scope/approval/expiry? |
| **Telemetry** | Do denials/audit events reach the collector? |
| **Compatibility** | Does the app work in enforcing mode without causing a permanent emergency disable? |

### Do Not Compare by a Single Label

A host reporting SELinux enforcing while the main workload runs unconfined may fail the control objective. AppArmor has multiple profiles; having the module loaded does not prove protected processes are bound to the proper profile.

### Keep Negative Tests Scoped

In a sandbox, use a synthetic process with disallowed permissions to verify deny/audit behavior. Do not attempt to read production data or escalate privileges outside RoE; do not disable MAC on a live host “to see if the app runs” without an approved change.

## 17. Host Firewall, Segmentation, and Egress Control

Host firewalls complement cloud firewalls/network policies and application authorization. A rule at one layer may not apply along another path.

### Security Invariants

- Public-facing hosts listen only on service-required ports in permitted network segments.
- Management ports are not broadly exposed outside approved management paths.
- East–west connections are restricted by source workload/identity/port where appropriate.
- Outbound egress for critical workloads is restricted to approved destinations/purposes.
- Firewall configurations have owners, approvals, auditing, and no unreviewed broad exceptions.
- IPv4/IPv6, multiple interfaces, namespaces, overlay networking, and provider security groups are all evaluated.

### Multi-Layer Readback

**Listening port ≠ remotely reachable port.** A service listening on `0.0.0.0` may be blocked by a firewall; a port absent during a scan may open on a schedule or via a sidecar. **Host listening inventory + effective firewall + bounded testing from an approved viewpoint** are needed.

### Egress Risks

A compromised process often needs to reach internal control planes, secret stores, or outbound services. Egress restrictions can reduce blast radius, but **do not replace code/identity controls** and must account for DNS/proxies/cloud metadata access per environment.

### Avoid Unbounded Port Scans

Production scanning must follow RoE and traffic limits. Use **effective firewall APIs, host inspection, and limited canary connectivity tests** rather than sweeping entire IP ranges or generating connection floods.

## 18. Host Storage Encryption and Data at Rest

Hosts can hold data across disks, volumes, swap, temp files, crash dumps, logs, snapshots, and caches.

### Targets to Distinguish

| Target | Threat | Control/Evidence |
| --- | --- | --- |
| **Primary disk/volume** | Theft/snapshot/unauthorized disk access. | Encryption status, key identity/policy, attachment/snapshot scope. |
| **Swap/pagefile** | Memory secrets written to disk. | Encryption/config, lifecycle and access. |
| **Core/crash dump** | Process memory containing credentials/PII. | Dump policy, protected storage, redaction/retention. |
| **Temporary files** | Batch exports/sensitive content persisting after requests. | Permissions, lifecycle cleanup, encryption. |
| **Backup/snapshot** | Historical sensitive data still accessible. | Backup encryption, storage policy, restore control, retention. |
| **Golden images/templates** | Embedded secrets or outdated packages replicated. | Image scanning, provenance, secret absence, revocation. |

### Disk Encryption Is Insufficient Against Privileged Runtime

Full-disk encryption primarily addresses certain **offline/data-at-rest** scenarios. While a host is running and the volume is unlocked, an actor with sufficient OS/root/cloud permissions can read plaintext. Identity controls, permissions, process isolation, auditing, and key management are still required.

### Keys and Recovery

Verify key custody/rotation/recovery and access controls per threat model. An encrypted volume fails availability if keys are lost with no recovery, and fails confidentiality if key grants are overly broad.

## 19. Secrets on the Host, Process Memory, and Metadata Services

Secrets can appear in environment variables, process arguments, unit files, local configs, mounted files, credential providers, systemd credentials, Windows credential stores, container mounts, and cloud instance metadata.

### Reviewer Questions

1. Where do secrets originate, and what are their access/rotation controls?
2. Are they written to logs, crash dumps, diagnostics, or process args?
3. Do files holding secrets have proper ownership/mode/ACLs?
4. Does the workload identity have permission to read **only the secrets it needs**?
5. Can a compromised host retrieve secrets belonging to other hosts/tenants?
6. Do tokens obtained via metadata services have appropriate scopes and trust boundaries?
7. After rotation/revocation, how long are old credentials still accepted?
8. Does host/snapshot decommissioning handle residual secrets?

### Do Not Copy the Entire Environment as Evidence

Avoid commands and scripts that dump full environments or process memory into tickets. Use **metadata**, select allowlisted config states, secret version IDs, and **controlled negative authentication tests**; never export raw credentials.

### A Common Mistake

“Using a secret manager” does not automatically guarantee least privilege. If a VM role can read every secret in an account, an RCE flaw in Invoice API expands impact broadly. Effective IAM grants, resource policies, scopes, and audits are essential.

## 20. Patch Management, Update Dependencies, and Reboots

Host patching must be coordinated with **service availability, kernel/driver compatibility, maintenance windows, host identity, workload scheduling, and rollback**.

### Technical Dependencies

- Vendor-specified firmware/UEFI or hypervisor prerequisites.
- Kernel updates, modules, drivers, and runtime version/ABI.
- OS package managers, repositories, signatures, and servicing stacks.
- Container runtime/Kubernetes node version skew and CNI/CSI.
- EDR/backup/logging agent compatibility with new kernels.
- High-availability quorum, replica placement, and workload drain.
- Disk/storage encryption and boot recovery key availability.
- Required reboot/restart so activated state matches installed state.

### Typical Execution Sequence to Analyze

**Advisory applicability → select supported fix → validate prerequisites → test image/host → canary node → controlled drain/reboot/replace → verify running state → confirm services/EDR/audit → progressive rollout → close finding with evidence.**

No single upgrade sequence fits every vendor/platform; follow **the supported upgrade path of the specific product**.

### Prioritization Differs from Execution Order

A critical kernel vulnerability may be urgent yet require rebooting critical nodes; temporary containment may be needed while preparing capacity/maintenance. Severity drives urgency, while prerequisites/quorum govern execution order. Do not let deployment complexity become an excuse for indefinite delay without a risk-owner decision.

### Rollback and Residual Risk

Rolling back a host image/kernel may restore service while reintroducing the vulnerability. A ticket marked **availability restored** does not mean **security remediated**; reclassify status, apply interim controls, and retest after a proper fix.

## 21. Vulnerability Assessment and Applicability on Hosts

A vulnerability scanner can identify package versions, kernel builds, services, and configuration weaknesses. However, **a finding is an input**, not standalone proof that a host is vulnerable or fixed.

### Inputs to Reconcile

| Input | Meaning | Pitfall |
| --- | --- | --- |
| **Vendor advisory** | Affected/fixed versions, prerequisites, supported branches. | Using upstream versions instead of distro-specific backports. |
| **SBOM/package inventory** | Packages and dependency components on host/image. | Not knowing which libraries a process actively loads. |
| **Kernel/driver/firmware inventory** | Effective low-level code. | Relying on installed packages while a reboot is pending. |
| **Reachability/exposure** | Can the service/path/identity actually be impacted? | Assuming internal hosts face zero attackers. |
| **Exploit signals** | Known exploitation, incident intelligence, asset exposure. | Treating a severity score alone as business risk. |
| **Compensating control** | Isolation, restricted access, or reduced features. | Calling something “mitigated” using untested settings. |
| **Owner/release** | Which exact assets received the change? | Scanning a source repo and marking live hosts fixed. |

### CVE, CVSS, and Known-Exploited Signals

CVEs identify vulnerabilities; CVSS describes severity characteristics under a version/rubric; known-exploited vulnerability catalogs or exploit-probability models can aid prioritization when appropriate. They **do not replace asset-specific impact, exposure, effective versions, and required evidence**.

### Finding Lifecycle

**DETECTED → APPLICABILITY_PENDING → CONFIRMED/NOT_AFFECTED → APPROVED_FIX/EXCEPTION → DEPLOYED → EFFECTIVE_STATE_VERIFIED → RETESTED/CLOSED.** A scanner no longer seeing a host because the host lost connectivity must be treated as a **coverage gap**, never automatically as remediation.

## 22. Attack-Surface Inventory: Services, Processes, Ports, and Management Planes

A host may not be directly Internet-exposed yet still serve as a stepping stone from workloads, internal networks, or the control plane.

### What a Surface Register Should Contain

- Host/instance ID, interface, IP family, hostname, and environment.
- Listening service/process, process owner, binary path, and provenance.
- Bind address, protocol/port, exposed zones, allowed source identities.
- Business purpose, associated workload/asset owner.
- Authentication/authorization boundary in front of the service.
- TLS/certificate/mTLS identity if present.
- Network paths from approved viewpoints, cloud firewall/host firewall.
- Debug/admin endpoints, kernel sockets, container runtime APIs.
- Planned removal or risk-approved exception.

### Do Not Assign Risk Solely by Port Count

A host exposing only port 443 may still run a highly vulnerable application; a host with many internal system services is not necessarily riskier if they are properly isolated and authorized. **The goal is that every reachable service has a purpose, owner, and effective control.**

### Hidden Management Planes

Cloud session APIs, hypervisor consoles, serial ports, IPMI/BMC, Kubernetes exec, container sockets, and backup agents can be real administrative paths even when SSH/RDP are closed. Inspect these paths within authorized scope, not just via port scans.

## 23. Host Auditing and Security Logging

A host can emit events from multiple layers: kernel/audit subsystem, authentication, sudo/UAC, service management, process execution, package updates, file integrity, firewall, and EDR. Security assurance must measure **sufficient and accurate observability**.

| Event Class | Purpose | Evidence |
| --- | --- | --- |
| **Authentication** | Who logged in successfully/failed, and from where. | Auth logs/events, principal, source, time. |
| **Privilege escalation** | Sudo, UAC, group membership, JIT/break-glass usage. | Policy decision and privileged session audit. |
| **Process/service lifecycle** | Services stopped, anomalous processes, or binary changes. | Service manager, process events, EDR. |
| **Security config change** | Firewall/MAC/audit/SSH policy modified. | Change event + versioned config readback. |
| **Package/boot change** | Kernel/firmware reboot/update, Secure Boot status. | Package history, boot/attestation source. |
| **Sensitive file access** | Key/secret/config artifacts read/modified unlawfully. | Scoped audit rules, not blanket data capture. |
| **Network** | Policy denies or anomalous egress. | Firewall/flow events with privacy controls. |
| **Collector health** | Log shipper/sensor lost or delayed. | Source heartbeat, canary, ingestion lag. |

### Audit Config Does Not Equal Audit Results

Loading Linux audit rules or enabling Windows event policy is only one step. Generate a **security-relevant test event** in a sandbox and verify it arrives at the centralized collector/SIEM with host ID, event type, identity, timestamp, and without exposing secrets.

### When a Source Dies

An agent/collector service may be “running” while the pipeline has broken routes, permissions, or parsers, creating a telemetry gap. Never report “no incidents” when you do not know whether events are arriving. Mark **UNKNOWN evidence/operating effectiveness** per policy and restore the source.

## 24. Time Synchronization and Event Trustworthiness

Time strongly affects auditing, incident analysis, token expiry, certificate validation, cross-host correlation, and forensic evidence.

### Aspects to Examine

- Hosts use a platform-managed time sync source.
- Clock offset and drift stay within approved tolerances.
- Consistent timezone/UTC event formatting for correlation.
- Boot/reboot or VM pause/resume does not create misleading sequences.
- Audit records include timestamps, source/host ID, and event sequences or correlation where available.
- Changes to NTP/time sync configurations are audited and alerted appropriately.
- Log collectors handle out-of-order/delayed events and timezone conversion accurately.

### A Timestamped Piece of Evidence Is Not Automatically Fresh

If a host clock is off by 40 minutes, a record appearing “after patch” may actually precede reboot. Evaluating evidence freshness may require **clock confidence, collector receive time, and host event time**.

### Do Not Just Enable NTP and Mark PASS

Time sync configuration may be enabled while the host is offline or pointed at a bad source and continues drifting. Use readback of **actual synchronization state** and cross-source correlation on critical assets.

## 25. Endpoint Detection/Response and Anti-Tamper

EDR/host intrusion detection can monitor processes, files, networks, and behavior. However, “agent installed” does not mean **the sensor protects the host and the evidence pipeline** meets requirements.

### Controls to Check

1. Host coverage: which eligible hosts have the agent per baseline?
2. Are agent/runtime versions and signatures/rules supported and not EOL?
3. Is the sensor active, with the right policy for its group/asset class?
4. Are agent tamper protection and privilege boundaries enabled and tested?
5. Does the agent have cloud connectivity, heartbeat, and deliver expected event types?
6. Do alert routing/detection rules have a SOC owner and SLA?
7. Under what permissions can a user/admin disable or uninstall the agent?
8. Do agent errors or resource consumption affect critical availability?
9. Is there fallback/threat detection if the agent is temporarily lost?
10. Are retention, data minimization, and privacy controls appropriate?

### Canary Test

Use a **vendor-approved benign test event** or synthetic event approved by the security team in a sandbox to verify detection and delivery to the SIEM/EDR console. There is no need to run real malware, disable agents in production, or simulate destructive attacks to prove this.

### Layered Evidence

**Agent registration → active sensor → policy loaded → expected canary observed → alert delivered → SOC response.** Each milestone can fail independently; record clear limitations wherever any milestone is missing.

### When a Host Does Not Support Agents

Appliances, minimal images, or managed serverless may not support traditional agents. Document applicability, provider telemetry/controls, and compensating assurance. Do not assign FAIL mechanically if the control objective is met by another evaluated model.

## 26. File Integrity, Binary Provenance, and Host Supply Chain

Configuration alone cannot protect a host if executables, configs, or boot artifacts are altered without authorization.

### Control Chain

**Trusted package/image source → signature/provenance verification → approved build/release → installed files → running process/binary → integrity observations → monitored changes.**

| Layer | Evidence | Limitations |
| --- | --- | --- |
| **Package repository** | Signed metadata, vendor/channel, approved versions. | A trusted repo does not make every package bug-free. |
| **Golden image** | Versioned image ID, build provenance, baseline tests. | VMs can drift after deployment. |
| **Binary file integrity** | Approved hashes, code-signing validation, file change events. | A hash at T does not prove no tampering at T+1. |
| **Running process** | Executable path, mapped modules, running version/process identity. | Processes may hold deleted/old libraries or injected memory. |
| **Kernel/boot** | Secure Boot/measured boot/TPM policy evidence. | Does not cover all runtime integrity alone. |
| **Configuration** | Approved hashes and effective daemon config. | Config hash match does not prove control behavior. |

### Do Not Misuse Checksum Scope

A SHA-256 of an image or file proves **byte identity against a reference**, not that the bytes lack vulnerabilities or that the host is running those exact bytes. Verify reference trust, artifact-to-runtime mapping, and security tests.

### Host-Based Integrity Monitoring

Monitor changes to security-critical files (authentication policy, sudoers, system binaries, audit configuration, startup services) with an expected-change workflow, trusted event sources, and reasonable suppression. Do not collect all customer data or over-monitor beyond privacy requirements.

## 27. Hypervisor, Virtual Machines, and Cloud Control Plane

The hypervisor/VM boundary affects isolation, snapshots, virtual devices, admin consoles, and host identity. Evidence readability depends on the shared-responsibility model.

### Surfaces to Examine

- Hypervisor platform/updates/support and segmentation between management and workload planes.
- Golden VM image management and template provenance.
- VM escape/guest-to-host risks from unsupported drivers/tools.
- Cloud control-plane identities allowed to create snapshots, attach volumes, modify instance profiles, or invoke consoles.
- Network security groups/subnets and provider metadata/service endpoints.
- Disk/volume encryption, KMS grants, and snapshot sharing.
- VM migration/live migration and host placement expectations.
- Guest agents, hypervisor tools, and patch compatibility.
- Decommissioning, disk remanence, and long-lived snapshots.

### An Example Not to Overlook

A VM has only non-admin OS users, yet an operator's cloud IAM role allows **snapshotting the volume and attaching it to another VM**. Under the relevant threat model, this is a data-read path requiring no guest OS login. Host assurance must look at **control-plane privilege** alongside local file ACLs.

### Provider-Managed Boundaries

Do not guess that a provider meets a specific standard from the service name alone. Use published responsibility models, provider audits/supplier assurance, and customer-side verification of customer-owned controls. State **inherited controls, gaps, and applicable periods**.

## 28. Container Hosts and the Shared Kernel Boundary

Containers commonly share the host kernel (in the standard Linux container model), so a compromise inside a container can threaten the node if isolation/configuration is weak or a kernel vulnerability exists.

### Specific Host Risks

- Privileged containers, `hostPID`/`hostNetwork`, and host namespaces.
- Mounting the host filesystem or container runtime socket into workloads.
- Excessive Linux capabilities, device access, and unconfined seccomp.
- Incompatible or unenforced kernel/LSM profiles.
- Container runtime, shim, and node agent vulnerabilities.
- Image provenance/outdated binaries, supply-chain tampering.
- Cloud instance roles/node identities broader than pod identities.
- Shared ephemeral storage, logs, secrets, and metadata service exposure.

### Do Not Conflate “Pod Hardening” with “Node Hardening”

A Pod running non-root can still be an attack vector if **the node kernel is outdated, the container runtime socket is exposed, or node IAM is overly broad**. Conversely, a secure node does not guarantee code inside the Pod resists BOLA or injection.

### Multi-Layer Assessment Approach

**Image digest → Pod security context → admission policy → actual node/kernel/runtime → network/IAM → controlled behavior.** No single layer replaces the others.

## 29. Kubernetes Worker Nodes and Host Assurance

Managed Kubernetes worker nodes have their own update/drain/replacement lifecycles. Inspect **cluster version, node OS image, kubelet/container runtime, networking/storage agents, and workloads**.

| Item | What the Assessor Should Ask |
| --- | --- |
| **Node pool** | Which node image/build and OS/kernel version are approved? |
| **Version skew** | Are control plane/kubelet/CNI/CSI add-ons compatible per vendor/platform? |
| **Bootstrap** | How are node identities/credentials provisioned? |
| **Node IAM** | What permissions does the node role hold; is pod identity properly separated? |
| **Network** | Are CNI/host firewall/metadata access enforced? |
| **Host hardening** | Are SELinux/AppArmor/seccomp, OS services, and auditing managed? |
| **Kubelet/API** | Are endpoints/control-plane connections protected; authN/authZ accurate? |
| **Runtime** | Container runtime/shim versions, sandbox capabilities/privilege exposure. |
| **Patch** | Has reboot/drain/replacement activated the effective fixed version? |
| **Workload placement** | Critical pods/replicas/quorum/PDBs and capacity during node replacement. |
| **Telemetry** | Are EDR/audit/log agents DaemonSets or host agents; per-node source health? |
| **Recovery** | Can nodes be rebuilt from approved images and old credentials revoked? |

### Rolling Updates and Mixed Nodes

A cluster may contain an updated node pool A and an unpatched node pool B. If a critical workload is still scheduled on node B, seeing “new node image available” is insufficient. **Per-node actual version, pod placement, and criticality** are required.

### Node Access Surface

Cloud session manager, SSH, Kubernetes node authorizer, kubelet credentials, and the container runtime socket are all potential management paths. Never assume SSH disabled = node cannot be managed or has no privileged paths.

## 30. CI/CD Build Hosts, Ephemeral Runners, and Artifact Trust

Build servers/runners are specially privileged hosts because they produce binaries, container images, signed artifacts, and hold deploy credentials. A compromised runner can impact production without passing through application authorization.

### Security Questions

- Are runners **ephemeral/immutable rebuilds** or long-lived across multiple jobs?
- Do lower-trust jobs (untrusted PRs) share hosts/secrets/caches with production builds?
- Are deploy/signing credentials **scoped and short-lived**?
- Is toolchain/image/package provenance verified?
- Could an attacker alter an artifact after security scanning but before signing/deploy?
- Do caches/artifact storage have isolation, integrity, and retention controls?
- Are host services, user privileges, Docker sockets, or host mounts overly broad?
- Do logs/artifacts leak env vars, tokens, and private keys?
- Is the build job/run identity linked to commit, provenance, artifact digest, and deployed runtime?
- Is there an audit trail when runners are reprovisioned, compromised, or destroyed?

### Rule of Thumb

For builds from untrusted inputs, enforce **isolation and do not directly expose production secrets** per policy. Artifact signing/deployment identities should be separated from high-risk jobs where the architecture requires it.

### Evidence Chain

**Source commit → approved build environment/runner image → dependency resolution → generated artifact → attestation/signature → registry → production image digest.** A compliant snapshot of a build host does not prove an artifact came from the right source or escaped tampering in later stages.

## 31. Backup, Disaster Recovery, and Clean Rebuild

Host compromise or ransomware scenarios may require **rebuilding from a trusted image**, not merely restarting. Backups are also assets containing sensitive data/credentials.

### Controls

1. Defined **RPO/RTO** and restore targets per business requirements.
2. Backup/snapshot coverage across host volumes, configuration, and key dependencies.
3. Backup encryption, access separation, retention, and immutability/WORM where appropriate.
4. Restore testing in an isolated environment; not just “backup job succeeded.”
5. Golden image/boot trust and patch baseline so rebuilds do not reintroduce vulnerabilities.
6. Credential/key rotation/revocation after an incident.
7. Forensic retention/legal hold if required, balanced with privacy minimization.
8. Network/IAM re-enrollment and removal of compromised machine identities.
9. Service/data-integrity checks post-restore.
10. Audit/recovery evidence and owner sign-off.

### A Typical Recovery Mistake

Restoring a VM from an old snapshot can **bring back stale vulnerabilities, SSH keys, local admin accounts, and compromised credentials**. Thus, a recovered service may be available yet fail security assurance; retest host integrity/patching/identity/telemetry prior to reintegration.

### Do Not Assume Every State Can Be Rolled Back

Firmware/OS updates, database schema/data writes, encryption keys, and cloud policy changes may not revert cleanly. Plans must distinguish **rebuild, rollback, roll-forward, and restore** with realistic prerequisites.

## 32. Desired, Deployed, Loaded, Effective, and Observed Host State

A host assessment goes wrong easily if all evidence is treated as the same kind.

| State | Example | What Is Still Missing |
| --- | --- | --- |
| **Approved baseline** | “SSH password login disabled; agent audit mandatory.” | Which hosts received it? |
| **Configured on disk** | `sshd` configuration file has the baseline setting. | Did the daemon load that file and any overrides? |
| **Control plane applied** | Firewall resource/security group saved. | Effective rules, which interfaces/routes? |
| **Loaded runtime** | `sshd` effective config, running kernel, EDR policy loaded. | Are there bypass paths? |
| **Observed behavior** | Approved negative login/network test yields DENY. | Does the test cover other paths/actors? |
| **Monitored state** | Agent/collector has canary, status, and timestamps. | Are there missed events or missing hosts? |

### Configuration and Behavior Can Contradict

A daemon may report “password authentication disabled” while an alternate management path still allows remote access with weak credentials. A **host access map** is required for the claim. Or a host firewall reports deny while a load balancer/proxy forwards traffic across another network boundary.

### Honest Conclusions

**“Control configured”** supports only a configuration claim. **“Behavior validated”** supports control effectiveness under tested conditions. **“All eligible hosts compliant”** requires clear population/cadence/source health; never generalize from one demo host.

## 33. Inspecting Linux Hosts with Safe Read-Only Checks

The illustrative commands below are **read-only/diagnostic** on an authorized Linux system. They do not produce a complete assurance report on their own, and each depends on distribution, permissions, and version. Do not run directly on out-of-scope assets or collect raw secrets.

~~~bash
# OS/kernel and boot state identifiers.
uname -a
cat /etc/os-release
cat /proc/sys/kernel/osrelease

# Local account and process context for the current operator.
id
ps -eo user,pid,comm --sort=user

# Listening TCP services; may not resolve every process without privileges.
ss -lnt

# Services and relevant service manager metadata.
systemctl list-units --type=service --state=running
systemctl status sshd --no-pager

# Display a selected unit's effective security-related properties.
systemctl show invoice-api.service \
  -p User -p Group -p NoNewPrivileges \
  -p ProtectSystem -p ProtectHome -p PrivateTmp

# Read current kernel boot identifier (if exposed by the OS).
cat /proc/sys/kernel/random/boot_id

# Audit subsystem status if audit tooling/permissions permit.
auditctl -s
~~~

### Important: These Commands Do Not Self-Prove PASS

- **uname -a:** identifies the running kernel, but requires vendor advisory/package revision to evaluate fixes.
- **Kernel release readback:** correlate against vendor advisories/package builds; avoid collecting boot arguments or process arguments unnecessarily as they may contain sensitive data.
- **ps:** process names do not prove absence of malicious processes; arguments can contain secrets, so the example prints only `comm`.
- **ss -lnt:** listener status is not network-path reachability; UDP, IPv6, and namespaces must be considered.
- **systemctl status:** systemd service names vary across distros; daemons may not be managed via systemd.
- **systemctl show:** unit property snapshot; does not guarantee all requests/processes/capabilities satisfy the control.
- **auditctl:** may require privileges and be absent on some images; source health must still confirm central ingestion.

### Effective SSH Settings Require Connection Context

With OpenSSH, authorized operators can use the daemon's **effective-configuration query mode** appropriate to the version and context to check `Include`/`Match` overrides. Do not publish full output since it can expose internal network/authentication details. Record **allowlisted results** such as password auth enabled/disabled, root login allowance, and source/version, then perform an authorized negative login test in a sandbox if RoE permits.

### Firewall Observations

On Linux, reading effective firewall state depends on nftables/iptables/firewalld/ufw/cloud platform. Do not mix tools by assumption; identify the **enforcing framework**, rule precedence, and actual network context, then run read-only inspection and safe controlled connectivity checks.

## 34. Windows Host: Least-Privilege PowerShell Readback

The illustrative commands below use Windows PowerShell/PowerShell with corresponding modules; they are **not intended to change configuration**. Permissions, Windows edition, and installed security agents determine which commands are available.

~~~powershell
# Version and last boot: support patch activation assessment.
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, BuildNumber, LastBootUpTime

# Local groups: the example avoids dumping credentials.
Get-LocalGroupMember -Group "Administrators" |
  Select-Object Name, ObjectClass, PrincipalSource

# Windows firewall profiles' current reported configuration.
Get-NetFirewallProfile |
  Select-Object Name, Enabled, DefaultInboundAction, DefaultOutboundAction

# Windows Defender status where the corresponding module is present.
Get-MpComputerStatus |
  Select-Object AMServiceEnabled, AntivirusEnabled,
                RealTimeProtectionEnabled, AntivirusSignatureVersion

# Recent system event metadata; narrow by provider/event type in production.
Get-WinEvent -ListLog Security |
  Select-Object LogName, IsEnabled, RecordCount, LastWriteTime
~~~

### Interpreting Results

**Get-LocalGroupMember** does not replace checking nested directory group memberships, JIT, remote management, or effective privileges. **Get-MpComputerStatus** does not prove full EDR telemetry; a host may use a third-party provider. **Get-NetFirewallProfile** does not show every cloud/security appliance rule; effective reachability requires examining the full network path.

### Safety Notes

Security event logs can contain usernames, IPs, and sensitive references; collect only permitted metadata/test events and protect evidence. Do not export security hives, password hashes, token stores, or full registries for host assurance exercises.

## 35. Systemd Service Sandbox: Illustrative Configuration and Verification

A Linux service running a Java export worker can be hardened with systemd restrictions. The example below is **not a universal configuration**; it must be tested on a systemd-capable system with an application whose write paths are compatible.

~~~ini
# /etc/systemd/system/invoice-export-worker.service
# Illustrative only; approved deployment/identity required.
[Unit]
Description=Invoice Export Worker
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=invoice-exporter
Group=invoice-exporter
WorkingDirectory=/opt/invoice-export
ExecStart=/usr/bin/java -jar /opt/invoice-export/worker.jar
Restart=on-failure
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
RestrictSUIDSGID=yes
LockPersonality=yes
CapabilityBoundingSet=
AmbientCapabilities=
StateDirectory=invoice-exporter
ReadWritePaths=/var/lib/invoice-exporter

# Environment/credentials should be provided through an approved
# secret and workload identity mechanism, not a plaintext unit file.

[Install]
WantedBy=multi-user.target
~~~

### What Must Be Verified

1. User/group exist and have no login/admin grants outside purpose.
2. Java runtime, libraries, mount paths, and file writes are compatible.
3. The service does not need removed capabilities; the workload may still need network/socket access.
4. No plaintext secrets appear in unit files, environment logs, or process args.
5. The unit was loaded by systemd and restarted/reloaded after changes per procedure.
6. Effective unit properties and actual process identity are accurate.
7. System security still includes **host firewall, service authorization, IAM, patching, and auditing**.
8. Negative tests confirm the worker cannot read unauthorized data/secrets in the sandbox.

### Systemd “Security Score”

Some systemd releases include a tool to analyze a unit's security exposure. Its output can help spot opportunities but **does not replace a threat model or prove absence of bugs**. A high score does not cover application code, container hosts, cloud IAM, or data access.

### File Paths Are Control Targets

Even when the root filesystem is protected, a service needs a writable state directory. Ownership and data stored there must be inspected; if export files contain PII and persist too long, a sandbox setting does not resolve retention/privacy requirements.

## 36. Sample YAML Host Security Control Register

The record below describes **how to evaluate** a control; it does not run a scanner or generate real evidence on its own.

~~~yaml
schema_version: "1.0"
record_type: "host_security_control"
control_id: "HOST-PRIV-001"
service_name: "SECURITY_SECURITY_ASSURANCE"
domain: "Platform assurance / Host security"
description: >
  Production Invoice API and export worker hosts
  use approved least-privilege execution identities.
security_objectives:
  - "Confidentiality"
  - "Integrity"
  - "Least privilege"
threats:
  - "T-HOST-LATERAL-MOVEMENT"
  - "T-HOST-PRIVILEGE-ESCALATION"
scope:
  environments:
    - "production"
  host_classes:
    - "kubernetes-worker-node"
    - "invoice-api-vm"
    - "export-worker-vm"
  exclude_if:
    - "provider-managed-physical-host-with-inherited-evidence"
requirements:
  - id: "REQ-HOST-PRIV-01"
    expected: "service-process-not-administrative"
  - id: "REQ-HOST-PRIV-02"
    expected: "no-unauthorized-capabilities-or-host-mounts"
  - id: "REQ-HOST-PRIV-03"
    expected: "workload-cloud-role-scoped-to-purpose"
evidence_sources:
  - "independent-cloud-and-cluster-inventory"
  - "actual-host-or-pod-process-identity-readback"
  - "effective-iam-and-resource-policy-observation"
  - "approved-synthetic-denied-action-tests"
validation:
  require_source_health: true
  require_release_and_host_identity: true
  require_observation_freshness: true
  stale_or_missing_evidence: "UNKNOWN"
  status: "NOT_TESTED"
  evidence_refs: []
exception_policy:
  require_risk_owner: true
  require_expiry: true
  require_compensating_control_evidence: true
owners:
  application: "Invoice Application Team"
  platform: "Platform Operations"
  assessor: "Security Assurance"
  risk: "Invoice Security Risk Owner"
retest_triggers:
  - "instance-rebuild"
  - "iam-policy-change"
  - "container-runtime-upgrade"
  - "security-incident"
  - "new-host-or-service-identity"
~~~

### Evaluating This Control

If the application process is non-root yet the cloud role allows deleting all database backups, the **least-privilege control fails**. Without readback from production hosts, the status must be **UNKNOWN**, never PASS based on a valid YAML design.

## 37. JSON Host Evidence Envelope: Provenance, Freshness, and Limits

An observation should describe **state** and **evidence provenance**, without copying secrets.

~~~json
{
  "schemaVersion": "1.0",
  "eventType": "host_security_assurance_observation",
  "observationId": "host-obs-example-001",
  "assessmentTime": "2026-11-28T03:00:00Z",
  "host": {
    "assetId": "cloud-instance-example",
    "hostClass": "linux-vm",
    "environment": "production",
    "region": "region-example",
    "service": "invoice-api",
    "lifecycleState": "ACTIVE"
  },
  "controlId": "REQ-HOST-KERNEL-02",
  "expectedState": "VENDOR_FIXED_RUNNING_KERNEL",
  "observed": {
    "installedPatchState": "PATCH_INSTALLED",
    "runningKernelFixedState": "UNKNOWN",
    "activation": "REBOOT_NOT_CONFIRMED"
  },
  "source": {
    "name": "authorized-host-readback",
    "version": "illustrative",
    "health": "OBSERVED",
    "collectorIdentity": "read-only-evidence-agent"
  },
  "result": "UNKNOWN",
  "reason": "Installed package evidence does not establish effective boot state",
  "evidenceRef": "restricted://evidence/host-obs-example-001",
  "containsSecretValues": false
}
~~~

### Why Is UNKNOWN the Right Result?

There is an installed patch without running-kernel/activation readback; an assessor cannot assert the vulnerability is fixed. Even if a log source is healthy, uncertain asset identity still leaves evidence insufficient. `region-example` and the IDs are placeholders, not real assets.

### What a Good Schema Needs

`asset_id`, `control_id`, `requirement`, `expected`, `observed`, `method`, `source`, `source_version`, `observed_at`, `asset_release`, `scope`, `source_health`, `test_result`, `status`, `evidence_ref`, and `limitations`. If storing secret metadata, never store secret values.

## 38. Claim–Argument–Evidence for Host Security

### Sample Claim

> “Across the production hosts and Kubernetes worker nodes in Invoice SaaS inventory P during period T, critical controls for boot/patch activation, remote management, least privilege, network restrictions, and security telemetry were implemented and verified effective against the approved baseline; exceptions and evidence gaps are disclosed separately.”

### Argument

1. Host population, roles, and service relationships are independently reconciled.
2. Controls specify requirements, versions, target classes, and expected behavior.
3. Active firmware/OS/runtime versions and host identities are verified.
4. Remote access, privileges, and network paths are verified for effective state.
5. Detection/audit/EDR sources demonstrate health and expected canary outcomes.
6. Patches have evidence of activated/fixed state per vendor, not merely installed.
7. Negative/compatibility/recovery tests cover critical threat paths.
8. Findings/unknowns/risk exceptions have owners, expiries, and retests.
9. Evidence carries provenance/timestamps and remains applicable post-rollout.

### Evidence Matrix

| Claim Element | Stronger Evidence | Limited Evidence |
| --- | --- | --- |
| All relevant hosts inventoried. | Independent cloud/hypervisor/node inventory reconciliation. | Scanner says all registered devices healthy. |
| Boot trust valid. | Platform-specific effective boot/attestation with policy and freshness. | Firmware checkbox without identity/context. |
| Kernel vulnerability remediated. | Running fixed build + vendor applicability + tests. | Patch installed/package cache. |
| Remote access controlled. | Effective SSH/RDP policy + management path + denied test. | SSH config file only. |
| Privilege scoped. | Effective OS/IAM grants + denied-use test. | Process UID or role name only. |
| Host networking restricted. | Host/cloud firewall + verified reachability. | One firewall rule screenshot. |
| Security telemetry operational. | Canary event to collector + source health + audit integrity. | EDR installed/heartbeat only. |
| Recovery secure. | Clean rebuild/restore drill + identity rotation and tests. | “Backup successful” log. |

### Claims Must Be Scoped

Checking one node pool does not prove a DR region or provider-owned physical hypervisor satisfies the same control. If a control is inherited, provide corresponding supplier assurance and limitations; do not assume “provider secure” is sufficient evidence.

### Do Not Call PASS When Two Sources Conflict

If image scanning reports a kernel fixed while runtime readback on a host shows the old kernel, do not pick the green CI result to close the item. Record an **evidence conflict** and investigate build/version/host mapping or reboot state.

## 39. Host Security Test Suite: Positive, Negative, Failure-Mode

This matrix is **study material**, not an instruction to run directly on production. Tests must be selected according to host type, RoE, asset/data classification, criticality, and service availability. Use synthetic identities, dedicated test hosts, benign canaries, and approved security procedures.

| Test ID | Scenario | Expected Evidence/Outcome |
| --- | --- | --- |
| **HS-T01** | VM inventory omits a running host in the cloud account. | Independent reconciliation detects coverage gap. |
| **HS-T02** | A host is assigned a reused hostname/IP after rebuild. | Stable instance/asset identity prevents misattribution. |
| **HS-T03** | EOL/unsupported OS server appears in production. | Asset risk finding, supported replacement/exception. |
| **HS-T04** | Secure Boot flag enabled but measured-boot attestation invalid. | Distinguish flag from verified trust chain; no false PASS. |
| **HS-T05** | Firmware/UEFI version fails vendor prerequisite. | Patch/applicability blocker recorded. |
| **HS-T06** | OS update installed but running kernel remains on old version. | Activation gap and remediation tracking. |
| **HS-T07** | Live patch claimed but does not cover affected function/advisory. | Vendor coverage review; effective state unverified. |
| **HS-T08** | A production host enables SSH password authentication outside policy. | Effective config + limited denied auth test detects it. |
| **HS-T09** | Main SSH config file compliant but `Match`/`Include` override is wrong. | Effective daemon/context check detects it. |
| **HS-T10** | Remote admin bypasses bastion via cloud console path. | Host access map/permissions review records alternate path. |
| **HS-T11** | Orphan local admin account remains after employee leaves team. | Joiner/mover/leaver reconciliation and revocation. |
| **HS-T12** | Non-root service account holds dangerous capabilities. | Effective privilege assessment FAIL. |
| **HS-T13** | Windows local Administrators group contains broad nested domain group. | Effective membership review detects gap. |
| **HS-T14** | RDP/WinRM accessible outside approved network. | Firewall/remote management policy + bounded test. |
| **HS-T15** | SELinux/AppArmor profile exists but process runs unconfined. | Enforcement/coverage audit does not PASS. |
| **HS-T16** | Host firewall has rules but IPv6/secondary interface bypasses them. | Effective network paths test detects it. |
| **HS-T17** | Cloud firewall private yet host exposes management port via another route. | Cross-layer reachability/asset mapping. |
| **HS-T18** | Egress from test workload to forbidden canary. | Denied per approved network control. |
| **HS-T19** | Host secret file world-readable per ACL in test fixture. | Permission/control FAIL; do not copy secret value. |
| **HS-T20** | Secret manager rotates yet stale credential still accepted. | Revocation/use test reveals rotation not yet effective. |
| **HS-T21** | Disk encryption enabled but snapshot shared broadly. | Effective snapshot/IAM policy finding. |
| **HS-T22** | Crash dumps contain canary sensitive marker outside retention policy. | Dump privacy/access test FAIL. |
| **HS-T23** | Audit service running yet canary event never reaches SIEM. | Source/collector health FAIL/UNKNOWN. |
| **HS-T24** | EDR agent service healthy yet security test event unrecorded. | Operating effectiveness gap; no false PASS. |
| **HS-T25** | Host clock skew exceeds accepted tolerance. | Audit/time sync finding; freshness recalculated. |
| **HS-T26** | File integrity tool detects change to approved config outside change window. | Traceable alert, owner, and root-cause investigation. |
| **HS-T27** | Container workload uses `hostPath`/docker socket outside baseline permissions. | Pod/node runtime control finding. |
| **HS-T28** | Node pool image fixed yet one old node still runs workloads. | Per-node runtime/placement gap PARTIAL. |
| **HS-T29** | Kubernetes patch drain breaks quorum in sandbox. | Controlled stop; recovery/availability gate. |
| **HS-T30** | EDR agent lacks support for new kernel version. | Compatibility gate/telemetry readiness FAIL. |
| **HS-T31** | CI runner for untrusted job receives deploy credential. | Isolation/secret access negative test FAIL. |
| **HS-T32** | Artifact scan green yet build host provenance is invalid. | Supply-chain assertion pending/inconclusive. |
| **HS-T33** | Restored VM brings back revoked old local key. | Identity cleanup and old-key denial test. |
| **HS-T34** | Backup job succeeded yet test restore cannot decrypt. | Recovery assurance FAIL. |
| **HS-T35** | Host terminated yet disk/snapshot remains accessible out of scope. | Decommission lifecycle finding. |
| **HS-T36** | Source collector loses permissions in one production region. | UNKNOWN coverage; independent population reconciliation. |
| **HS-T37** | Golden image policy compliant yet emergency instance uses unapproved image. | Image provenance/exception finding. |
| **HS-T38** | Host receives policy after rollout yet process did not reload. | Effective loaded/running configuration drift. |
| **HS-T39** | Kernel/image rollback reintroduces old vulnerability. | Finding reopened and residual risk assessed. |
| **HS-T40** | Security canary PASS yet unauthorized admin path remains active. | Coverage limitation/alternate-path test detects it. |

### A Complete Test Record

Example **HS-T06**:

- **Requirement:** production nodes affected by advisory A must use a fixed effective kernel.
- **Host identity:** immutable instance/node ID, environment, region, service, release.
- **Preconditions:** package update applied, reboot may be pending.
- **Expected:** running kernel/build matches vendor fixed state.
- **Observed:** actual kernel version, package build, boot identifier, reboot time.
- **Decision:** PASS if applicability/readback passes; PARTIAL/FAIL if fix not yet active; UNKNOWN if source failed.
- **Evidence:** vendor advisory, host readback time, collector/source, change ticket, service health.
- **Owner:** platform team, reviewer/retest authority per policy.

Never treat “host has new package on disk” as PASS if the requirement calls for the running kernel; likewise, do not use upstream versions to claim a vendor backport is wrong.

### Purpose of Negative Tests

Negative tests do not mean trying to break the system. They can be **denied login with a test account, denied secret access with a test service role, forbidden canary egress, or policy rejection of a synthetic privileged container**. Results are safer and more repeatable than attempting real exploitation in production.

## 40. Case Study: Invoice SaaS and Host Security Assurance

### 40.1. Hypothetical Architecture

Invoice SaaS has two Kubernetes regions, a bastion host, a pool of Windows build runners, Linux VMs for specialized export workers, a managed database, and object storage. Data flow:

~~~mermaid
flowchart LR
    U["Customer / API client"] --> IN["Gateway / ingress"]
    IN --> API["Invoice API pods on worker nodes"]
    API --> DB["Managed database"]
    API --> Q["Export job queue"]
    Q --> WK["Linux export worker VM"]
    WK --> ST["Private export storage"]
    OPS["Ops identities"] --> PAM["Bastion / JIT management"]
    PAM --> API
    PAM --> WK
    CI["Windows/ephemeral build runners"] --> ART["Artifact registry"]
    ART --> API
    ART --> WK
    API --> SOC["Audit + EDR / SIEM"]
    WK --> SOC
    CI --> SOC
~~~

### 40.2. Security Objectives

| Requirement | Target | Method |
| --- | --- | --- |
| **HOST-REQ-01** | All production guest OS/kernel versions supported and fixed for applicable advisories. | Per-host vendor mapping, effective kernel/reboot readback. |
| **HOST-REQ-02** | Remote admin only via approved identities/routes. | Effective access map, PAM/OS/network checks. |
| **HOST-REQ-03** | Workload host privileges least required. | Process UID/capabilities, IAM, and host mount review. |
| **HOST-REQ-04** | Sensitive data protected on disks/snapshots/temporary files. | Effective encryption, permissions, and retention. |
| **HOST-REQ-05** | Host EDR/audit events delivered with trusted timestamps. | Canary events, source health, coverage reconciled. |
| **HOST-REQ-06** | Builds originate from approved runners and produce attested artifacts. | Build runner identity, provenance, and digest mapping. |
| **HOST-REQ-07** | Recovery/rebuild returns hosts to trusted, patched state. | Restore/rebuild drill + rotation and functional tests. |

### 40.3. Ten Hypothetical Findings

| ID | Observation | Initial Assessment |
| --- | --- | --- |
| **F-HS-01** | A Linux export VM still runs an old kernel after an installed update. | Confirmed activation gap; risk per advisory/exposure. |
| **F-HS-02** | Bastion policy requires keys yet one VM allows SSH password from a broad management subnet. | Remote access deviation; needs actual authorization test. |
| **F-HS-03** | Worker process is non-root yet can read all export buckets via its VM cloud role. | Least-privilege gap; possible increased blast radius. |
| **F-HS-04** | EDR registration reports healthy yet this host generates no events in SIEM. | Telemetry operating-effectiveness gap. |
| **F-HS-05** | A worker node pool uses an old OS image while workloads remain scheduled there. | Partial patch rollout; affected node inventory needed. |
| **F-HS-06** | Break-glass local admin account was not rotated after an incident drill. | Credential lifecycle finding; current validity needs verification. |
| **F-HS-07** | Build runner still caches credentials from a privileged deployment stage. | Potential CI host isolation/secret exposure. |
| **F-HS-08** | Daily backup job succeeds yet restore drill fails with key unavailable. | Recovery assurance FAIL. |
| **F-HS-09** | Former export VM was terminated yet attached snapshot is shared out of scope. | Data-at-rest/IAM remanence risk. |
| **F-HS-10** | EDR inventory omits 12 ephemeral nodes in region B. | Incomplete denominator; cannot claim 100% coverage. |

### 40.4. Do Not Turn Deviations into Exploit Stories

`F-HS-03` does not itself prove an attacker exfiltrated customer exports; it shows **overly broad effective privilege** that can expand blast radius. `F-HS-04` does not prove EDR was bypassed by malware; the log source could have a network/parser error. `F-HS-08` proves the **recovery test failed for that scenario**, not that all backups are unusable.

### 40.5. Triage by Risk and Dependencies

**Immediate containment** may include restricting SSH exposure, temporarily narrowing the VM role, checking access anomalies, and securing snapshots with owner approval. **Permanent remediation** includes fixed kernel activation, node pool replacement, EDR pipeline repair, clean build-runner isolation, tested key/restore procedures, and stable inventory.

**Patch priority** differs from **execution sequence**: an urgent kernel fix requiring reboots of critical nodes must respect quorum/capacity constraints. IAM changes can deprive export workers of needed permissions; both functional and denied actions must be tested. Never sacrifice data-integrity verification just to turn a dashboard green quickly.

### 40.6. Illustrative Remediation Plan

1. Reconcile the full host population from cloud/cluster/VM inventory against EDR registrations.
2. Assign owners and classify risk by protected data, identity privilege, and external exposure.
3. Verify vendor advisories, actual running kernel/firmware, and patch prerequisites.
4. Apply controlled OS/node updates with canary, drain/quorum, and reboot verification.
5. Tighten SSH/bastion/JIT access and revoke stale break-glass credentials per policy.
6. Review VM/service cloud IAM and test allowed/denied actions in a synthetic environment.
7. Restore audit/EDR source health and verify a benign canary event reaches SIEM.
8. Restrict old snapshots/backups and validate encrypted restore and key availability.
9. Isolate trusted production build runners from untrusted code jobs and trace artifact provenance.
10. Verify actual host state, workloads, CI artifacts, and security/availability regression tests.
11. Reassess remaining residual risk/exceptions and close only verified findings.

### 40.7. Retest Matrix

| Finding | Closure Evidence | Example Status |
| --- | --- | --- |
| F-HS-01 | Running fixed kernel, effective advisory applicability, service health. | PENDING |
| F-HS-02 | Effective SSH policies, bounded denied access from unauthorized viewpoint. | PENDING |
| F-HS-03 | Role/resource grants and synthetic denied-use + permitted functionality. | PENDING |
| F-HS-04 | Canary security event arrives at SIEM with correlation/timestamps; source healthy. | PENDING |
| F-HS-05 | Per-node fixed image/kernel and workload placement reconciled. | PENDING |
| F-HS-06 | Credentials rotated/revoked, emergency workflow tested, audit. | PENDING |
| F-HS-07 | Isolated runners, secrets unexposed, build provenance verified. | PENDING |
| F-HS-08 | Verified restore, valid keys, integrity and RPO/RTO observations. | PENDING |
| F-HS-09 | Snapshot access reviewed/restricted, retention/deletion per policy. | PENDING |
| F-HS-10 | Independent host inventory complete with EDR/collector mapping. | PENDING |

**PENDING** is the proper status because the case study uses hypothetical data; no live runtime testing occurred.

### 40.8. Scoped Assurance Conclusion

> “Host security baselines are defined, but independent inventory and observations reveal coverage and operating-effectiveness gaps across patch activation, remote access, IAM, EDR, recovery, and supply-chain hosts. Evidence is insufficient to declare all production hosts compliant. Remediation and retesting must be completed on each affected asset and residual risk evaluated under appropriate authority.”

Such a conclusion is useful because it states **scope, evidence types, gaps, and next actions** without turning root-cause hypotheses into verified facts.

## 41. Measurement: KPIs/KRIs for Host Security Assurance

Metrics should separate **coverage, control effectiveness, data confidence, and risk exposure**, rather than offering only a single “Host compliance score.”

| Metric ID | Definition | Limitations/Warnings |
| --- | --- | --- |
| **HS-M01 Asset discovery coverage** | Independently known eligible hosts with active identity/inventory mapping / eligible population. | Missing denominator causes false 100%. |
| **HS-M02 Approved baseline coverage** | Required host classes with an applicable approved baseline / required classes. | Baseline existence does not mean applied. |
| **HS-M03 Effective patch coverage** | Affected hosts running a verified vendor-fixed state / in-scope affected hosts. | Installed package does not count as fixed. |
| **HS-M04 Unsupported OS exposure** | Count/criticality/age of EOL hosts in active population. | Do not just count; weigh Internet/privileged exposure. |
| **HS-M05 Secure boot/attestation coverage** | Applicable hosts with valid boot evidence / applicable hosts. | A flag does not equal remote attestation. |
| **HS-M06 Remote admin policy conformance** | Effective and approved management paths / in-scope paths. | SSH alone misses cloud console paths. |
| **HS-M07 Privilege review coverage** | Critical host identities/roles with effective grants reviewed / required identities. | Membership alone does not prove access denial. |
| **HS-M08 Excessive privilege findings** | Confirmed risky broad grants by asset/risk tier. | Do not infer exploitation already occurred. |
| **HS-M09 Network exposure coverage** | Required routes/ports verified against policy / route population. | Point-in-time host scans miss ephemeral paths. |
| **HS-M10 EDR/sensor operating coverage** | Eligible hosts with valid sensor policy and delivered canary/source health / all eligible hosts. | Agent installed does not automatically PASS. |
| **HS-M11 Security audit completeness** | Expected event sources/canary types collected within window / required sources. | Separate clock/collector gaps. |
| **HS-M12 Evidence freshness** | Material host observations within approved SLA / required observations. | Critical dynamic controls need appropriate cadence. |
| **HS-M13 Host drift detection latency** | Time from unauthorized change to confirmed detection, by criticality. | Requires reliable source lag and timestamps. |
| **HS-M14 Host drift remediation latency** | Time from confirmed drift to verified effective fix. | Ticket closure differs from runtime retest. |
| **HS-M15 Patch activation gap** | Hosts with patch installed but not yet booted/loaded fixed state / hosts requiring activation. | Live-patch cases require vendor-specific criteria. |
| **HS-M16 Host recovery test effectiveness** | Required recovery scenarios passing restore/rebuild/security checks / due scenarios. | Backup success is not restore success. |
| **HS-M17 Build host trust coverage** | In-scope CI runners with approved image/identity/provenance / independently identified runners. | Separate untrusted jobs from privileged signing. |
| **HS-M18 Exceptions overdue** | Open expired exceptions, by impact/owner. | An exception is not a security PASS. |
| **HS-M19 Host decommission completeness** | Terminated assets with revoked identities and handled disks/snapshots/records / due assets. | Terminated instances can retain residual data. |
| **HS-M20 Effective negative-test coverage** | Threat-driven host control scenarios with valid observed results / required scenarios. | Test PASS holds only under scope/preconditions. |

### Coverage Example

Suppose cloud/cluster inventory identifies **200 eligible hosts**; 180 have agents reporting healthy, 10 have unhealthy agents, and 10 are unmanaged by agents. Do not report “100% EDR” using 180/180. At minimum, disclose **registration coverage of 190/200** if the 10 unhealthy agents remain registered, and **operating sensor coverage verified only for hosts with complete policy/canary evidence**.

### Do Not Use One Percentage to Replace Risk

A compromised signing host can cause far greater harm than many ordinary workers. Metrics must be stratified by business criticality, privilege, data sensitivity, and effective exposure. **A critical gate failure must never be averaged away.**

### Precision/Uncertainty

A scanner covering 100 hosts where 25 have stale observations cannot be counted as 100 valid observations. Report **PASS, FAIL, PARTIAL, UNKNOWN, N/A, accepted exceptions**, and source health separately.

## 42. Evidence Quality, Data Security, and Measurement Source Trust

A host security report may contain OS versions, usernames, internal network topology, file paths, privileged service identities, and vulnerability details. Evidence must suffice to verify controls without creating **a new unprotected repository of sensitive information**.

| Quality | Assessment Question |
| --- | --- |
| **Relevance** | Does the evidence support the exact control, host, version, and requirement? |
| **Completeness** | Does it cover the full asset population, regions, rings, and host classes? |
| **Accuracy** | Do observed kernel/user/capabilities/policies reflect effective state? |
| **Freshness** | Collected after the latest relevant config/patch/role change? |
| **Provenance** | Are tool/source/collector identity, version, host ID, and timestamp clear? |
| **Integrity** | Is there an audit trail or mechanism to detect report modification/deletion? |
| **Repeatability** | Is there a safe method/expected outcome for an authorized assessor to re-run? |
| **Independence** | Do other sources cross-check critical claims? |
| **Confidentiality** | Have raw secrets/customer data been avoided or redacted? |
| **Limitations** | Are unknown hosts, inaccessible controls, and provider-inherited assumptions explicit? |

### Source Trust Is an Assumption to Test

A compromised host can report “healthy” to a collector; therefore critical claims may require **independent cloud control-plane evidence, boot attestation, immutable remote logs, or behavioral tests** rather than trusting only an in-host agent.

### Separate Collector Health from Policy Health

A collector may receive heartbeats yet miss required event types due to misconfiguration, schema drift, or misrouting. **Source alive** does not mean **security sensor effective**. Use end-to-end canaries and reconciliation.

### Protecting the Evidence Store

Store only allowlisted metadata and redacted test artifacts; restrict access by project/incident; audit reads/writes; and enforce retention, deletion, and legal hold per policy. Never upload full host environments, SSH private keys, credential stores, or memory dumps into an issue tracker to prove posture.

### A Hash Does Not Prove the Conclusion Correct

A checksum confirms an evidence file did not change after collection; it does not prove the host ID is right, the collector was uncompromised, the baseline fits the threat, or the source has full coverage. Assurance must assess **collection method, source, and security argument**.

## 43. Ownership, RACI, and Separation of Duties

Host security spans OS, platform, networking, IAM, EDR, CI/CD, business services, and cloud providers. Never leave a finding ownerless because it “belongs to no team.”

| Role | Responsibility |
| --- | --- |
| **Business/service owner** | Assets/criticality/SLOs and risk objectives; accepts impact of changes. |
| **Host/OS operations** | OS baseline, accounts, services, patch activation, repair/rebuild. |
| **Cloud/virtualization owner** | VM/control-plane privileges, snapshots, cloud images, virtual networks. |
| **Kubernetes/platform owner** | Node pools, kubelet/runtime, workload scheduling, admission, capacity. |
| **Identity/PAM owner** | Admin paths, JIT, break-glass, credential lifecycle. |
| **Security architecture/AppSec** | Host threat model, control design, accepted hardening patterns. |
| **EDR/SOC owner** | Agent coverage, detection sources, response escalation, and telemetry integrity. |
| **Backup/DR/data owner** | Recovery, key availability, snapshot/backup protection, test restores. |
| **CI/CD/supply-chain owner** | Runner isolation, build host trust, signatures/provenance. |
| **Security assurance assessor** | Evidence completeness, qualified PASS/FAIL, independent challenge/retest. |
| **Risk owner** | Residual risk acceptance, exceptions under authority. |

### Illustrative RACI

**R:** Responsible — executes. **A:** Accountable — ultimately accountable. **C:** Consulted — consulted. **I:** Informed — informed.

| Activity | OS/Platform | Security | SOC | Assurance | Risk Owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Host baseline and patch compatibility | **A/R** | C | I | C | I |
| Threat/requirement mapping | C | **A/R** | C | C | I |
| Inventory/privilege/net readback | **A/R** | C | R | C | I |
| EDR canary and source health | C | C | **A/R** | C | I |
| Host remediation/rebuild | **A/R** | C | C | I | I |
| Independent evidence/retest review | C | C | C | **A/R** | I |
| Business risk/exception acceptance | C | C | C | C | **A/R** |

### Authority Must Be Clear

The person patching hosts cannot grant themselves authority to **accept all residual risk**. Someone holding break-glass credentials should not solely audit their own usage without oversight. For high-impact controls, apply separation of duties or compensating independent review per governance.

### Shared Responsibility

For provider-managed infrastructure, assign role owners per contract. Internal teams still need an **owner to track inherited evidence and assurance gaps**, rather than leaving them blank just because the provider runs the hardware.

## 44. Exceptions and Residual Risk When a Host Cannot Meet the Baseline

A legacy host may not support Secure Boot, an appliance may not support EDR, or a driver may depend on an older kernel. Such cases should not be “fixed” by marking them compliant.

### What an Exception Record Needs

1. Exact asset(s), host class, environment, account/region, service/data classification.
2. Unmet security requirement/baseline control and technical evidence.
3. Vulnerability/threat, attack preconditions, impact, and exposure.
4. Reason the baseline cannot be applied immediately: vendor compatibility, business availability, or design constraint.
5. Existing effective controls and evidence.
6. Interim mitigations: segmentation, restricted admin, compensating telemetry, isolation, or replacement strategy.
7. Tests proving interim controls are effective against the threat.
8. Implementation owner, risk owner/approval authority, due date/expiry.
9. Remediation/replacement plan, milestones, and validation criteria.
10. Reassessment triggers: known exploitation, incident, Internet exposure, new version, role change.
11. Regulatory/contractual implications with appropriate specialists.
12. Closure criteria for the exception upon successful fix/retest.

### Do Not Use “Accepted” to Mean “Secure”

**ACCEPTED_RISK** states only that risk is accepted within a scope/timeframe; the technical requirement may still be unmet. If a benchmark tool reports a host noncompliant while a valid exception exists, present **technical status + exception status** separately.

### Compensating Controls Must Be Measured Too

A VM unable to upgrade its kernel is placed in an isolated subnet; verify **routes/egress, identity, and lateral-movement restrictions**, rather than writing “isolated network” in a ticket. If a new bypass appears, re-evaluate the exception immediately.

### Avoid Indefinite Waivers

An exception lacking expiry/owner/monitoring can become a permanent configuration violating risk appetite. Review on a cadence matching criticality and threat landscape, not waiting for an annual audit if incident/exploit signals shift.

## 45. Host Compromise, Incident Response, and Trusted Recovery

Some security incidents mean we **cannot fully trust evidence from a host suspected of compromise**. At that point, assurance must integrate incident response, forensic preservation, and clean rebuilds.

### Conceptual Sequence

~~~mermaid
flowchart TD
    A["Suspicious host telemetry / confirmed indicator"] --> B["Incident triage and authorization"]
    B --> C["Contain host/network/identities safely"]
    C --> D["Preserve minimal forensic evidence under policy"]
    D --> E["Assess compromise scope and trust of observations"]
    E --> F["Revoke/rotate credentials and tokens"]
    F --> G["Rebuild from approved image or trusted recovery"]
    G --> H["Verify boot, OS, patches, IAM, services and EDR"]
    H --> I["Restore and reconcile approved data/workloads"]
    I --> J["Reintegrate with monitoring and positive/negative tests"]
    J --> K["Update risk, findings and assurance claims"]
~~~

### Why Not Simply “Clean Malware and Return”?

An attacker with sufficient privileges can modify configs, accounts, binaries, kernel modules, scheduled tasks, or audit sources. When integrity cannot be verified, **rebuilding from a trusted source** can provide higher assurance than patching individual files, depending on the incident plan/platform.

### Safe Containment

Do not abruptly power off a host holding database quorum or critical services without following incident authority, SLO constraints, and recovery plans. Coordinate SOC, platform, data owners, and business stakeholders. Preserve evidence needed for investigation while avoiding excessive collection of customer data.

### Recovery Does Not Equal Security Restored

After restore, verify **host identity/re-enrollment, effective patch version, secure boot/integrity where applicable, admin/session credentials, cloud/IAM grants, network controls, EDR audit canary, and data integrity**. Never use “VM booted successfully” as closure.

## 46. Continuous Host Assurance and Update Triggers

The host landscape changes continuously: cloud autoscaling, VM replacement, Kubernetes node rotation, vendor patches, IAM grants, emergency access, agent health, CI runner lifecycles, and vulnerability advisories.

### Key Triggers

- Host/VM/node created, replaced, migrated, or decommissioned.
- Golden image, kernel, firmware, hypervisor/guest agent, or driver upgraded.
- Host process/service/capability or SSH/RDP/PAM policy modified.
- Cloud IAM role/metadata settings or snapshot/backup permissions changed.
- Host/network firewall, CNI/ingress, or out-of-band management exposure changed.
- New endpoint/EDR agent version, source health loss, alert rule update.
- Build runner/image/signing identity and CI secrets scope modified.
- Known exploited vulnerability, pentest finding, incident/forensic alert.
- Backup/restore/recovery test failure, key rotation, or recovery role update.
- Exception expiration or threat-model change due to new asset/data classification.

### Control Loop

~~~mermaid
flowchart TD
    A["Approved host baseline and independent inventory"] --> B["Event-driven / scheduled host assessment"]
    B --> C["Collect boot, OS, privilege, net, storage and audit states"]
    C --> D["Reconcile asset ID, source health and evidence freshness"]
    D --> E{"Required controls verified effective?"}
    E -- "PASS within scope" --> F["Versioned assurance record"]
    E -- "FAIL or PARTIAL" --> G["Finding, risk treatment, owner, fix"]
    E -- "UNKNOWN" --> H["Source repair / additional test / escalation"]
    G --> I["Approved patch/rebuild/policy change"]
    H --> C
    I --> C
    F --> J["Monitor drift, new assets, incident and exception expiry"]
    J --> B
~~~

### Two Complementary Collection Modes

**Event-driven:** detects host creation/deletion, kernel updates, policy changes, agent disconnects, and identity grants near real time. Risks include missed/out-of-order events, collector permissions, and queue lag.

**Periodic independent reconciliation:** periodically reconciles active host population from another source to catch missed assets/events. The risk is blind intervals between snapshots. Combining both improves confidence.

### Avoid Blind Automated Remediation

Auto-isolation/reboot can break availability/quorum or destroy forensic evidence. Policies require **risk-tiered automation, safe stop criteria, exception handling, incident authority, and rollback**, rather than killing VMs on every deviation by default.

### Host Assurance Is a Time-Bounded Claim

On day T, host H may satisfy policy; on day T+1, a new node autoscales from an old image or an IAM permission changes. Evidence must carry **as-of timestamps, applicability, release/host identity, and triggers** so readers never treat PASS as permanent.

## 47. Using Standards and Baselines Correctly

Documents such as **CIS Benchmarks**, vendor security baselines, **NIST SP 800-53** (control families related to configuration, access control, auditing, system integrity, recovery), and provider hardening guides can inform host requirements. However, **selecting a benchmark/version must match host class, workload, compliance obligations, and operational constraints**.

### Three Layers Not to Confuse

1. **External guidance:** recommended security settings, control objectives, or measurement patterns.
2. **Organization-approved baseline:** guidance mapped to threats/risks/requirements and valid exceptions.
3. **Operating evidence:** hosts enforcing controls and passing behavioral tests within scope/time.

### Example

A benchmark recommends disabling a kernel feature to reduce attack surface. The application relies on that feature for container networking. Operations should not toggle it blindly; perform a **compatibility review, threat-impact evaluation, supported mitigation, exception/risk-owner sign-off**, and version/platform-specific testing.

### Do Not Self-Declare Compliance

“CIS scan scored 90%” does not mean an organization meets all requirements of a certification or regulatory regime. Disclose **benchmark edition/version/profile, applicability, assessed population, control failures, inherited controls, exceptions, evidence quality, and audit authority**.

### Managed Systems

When a provider operates the host OS and grants no kernel access, evaluate **supplier assurance/inherited controls** within scope along with customer-managed controls. Do not fabricate root-level host hardening reports using an agent running inside an application container.

## 48. Anti-Patterns and Host Security Misconceptions

| Anti-Pattern | Problem | Improvement |
| --- | --- | --- |
| **Host scanner green = hosts secure** | Scope/permissions/rules may be missing. | Independent inventory and source-health tests. |
| **Installed patch = running fix** | Kernel/process not rebooted/reloaded. | Running version/vendor evidence and retest. |
| **Newest upstream version is sole measure** | Vendor backports/revision semantics differ. | Distribution-specific advisory mapping. |
| **SSH port closed = no remote admin** | Cloud console, bastion bypass, Kubernetes exec. | Multi-plane host access map. |
| **Password disabled in file = effective** | `Include`/`Match`/service config overrides. | Effective daemon config + bounded negative test. |
| **Few local users = least privilege** | Cloud IAM/role assumption and service capabilities. | Effective OS + cloud resource grants. |
| **Non-root = host isolated** | Runtime socket/host mounts/capabilities still strong. | Cross-layer host/pod/IAM analysis. |
| **One firewall rule means segmentation** | IPv6, CNI, routes, peer settings missed. | Effective policy + controlled reachability. |
| **Encrypted disk = privileged actor cannot read** | Volume unlocked at runtime. | Identity, memory/secrets controls, and audit. |
| **Kubernetes Secret = full encryption** | Encoding/permissions/etcd/API scope insufficient. | Platform-aligned encryption/access/rotation. |
| **TPM installed = trustworthy host** | Attestation, reference measurements, freshness missing. | Full platform-specific trust argument. |
| **Secure Boot enabled = no malware** | Runtime compromise still possible. | Defense in depth, integrity, EDR. |
| **EDR service running = detection works** | Telemetry may never reach SIEM. | Benign canary and source-health correlation. |
| **No alerts = no incidents** | Sensor gaps or missing detections. | Coverage/telemetry evidence and threat analysis. |
| **Backup success = recoverable** | Key/restore fails or image infected. | Restore/rebuild drills and security tests. |
| **Snapshot detached from VM = deleted** | Historical data may persist/be shared. | Inventory/retention/decommission controls. |
| **Golden image compliant forever** | Runtime drift and old autoscale pools. | Per-instance re-evaluation/events. |
| **Cloud provider manages everything** | Guest OS/IAM/config still belong to customer. | Shared responsibility mapping. |
| **One host PASS = all nodes PASS** | Mixed node pools/regions/DR. | Per-population runtime readback. |
| **Exception approved = technically fixed** | Control gap still exists. | Separate technical status and risk decision. |
| **CI runner only builds, not security critical** | Supply-chain/signing/deploy credentials high risk. | Runner isolation/provenance/identity. |
| **Hardening by killing every service** | Can break availability/auditing. | Risk-based baseline and compatibility tests. |
| **Copy full environment into ticket** | Exposes production secrets. | Allowlisted metadata and protected evidence. |
| **One global host score** | High-value privileged hosts get masked. | Criticality stratification/gates. |
| **Rollback recovers security** | Old vulnerable image/account may return. | Reopen finding, rotate credentials, retest. |

### Five Questions to Ask When Hearing “Hosts Are Hardened”

**Which hosts and versions?** **Which controls were approved?** **What is the effective process/kernel/identity/network state?** **Who collected the evidence, when, and from a healthy source?** **Are there negative tests, exceptions, or unassessed hosts?**

If these cannot be answered, the appropriate status may be **PENDING/UNKNOWN**, rather than issuing a “certified secure” report.

## 49. Evidence-Based Host Security Assessment Checklist

The checklist below supports risk-based assessment; each row needs **PASS, FAIL, PARTIAL, UNKNOWN, or NOT APPLICABLE with rationale**, evidence ref, owner, and recheck trigger.

1. **Authorization/scope:** assessment authorization, RoE, targets, and test methods clear?
2. **Business service:** which capabilities/data does the host support, and what is its risk tier?
3. **Inventory:** cloud/hypervisor/Kubernetes/CMDB independently reconciled?
4. **Host identity:** stable instance/node ID, lifecycle, owner, region, release?
5. **OS support:** distribution/build/channel within vendor supported lifecycle?
6. **Firmware/boot:** UEFI/Secure Boot/TPM requirements appropriately applied to hardware/VM?
7. **Attestation:** if used, freshness/reference/verifier/host binding valid?
8. **Kernel activation:** running fixed version, not merely installed patch?
9. **Driver/firmware dependencies:** prerequisites and activated states considered?
10. **Local identities:** orphan/default/shared accounts and service account purposes checked?
11. **Admin privileges:** OS groups/sudo/UAC and cloud privileged grants accurate?
12. **Remote management:** SSH/RDP/WinRM/bastion/console paths inventoried?
13. **Credential methods:** public-key/certs/MFA/JIT/session controls per policy?
14. **Break-glass:** custody, alert, approved test, post-use rotation?
15. **Services/ports:** only services with purpose/owner and approved exposure?
16. **Host firewall:** IPv4/IPv6/interfaces/host cloud overlay rules effective?
17. **Egress:** critical destinations/metadata services constrained per threat?
18. **Linux hardening:** file perms/capabilities/sudo/kernel settings compatible?
19. **Windows hardening:** resultant policy, local admins, endpoint/firewall effective?
20. **MAC controls:** SELinux/AppArmor mode, profiles, unconfined exceptions?
21. **VM/hypervisor:** cloud console/instance profile/snapshot control-plane rights?
2. **Container host:** kernel/runtime/socket/host mounts/capabilities isolation?
23. **Kubernetes nodes:** node pool images/version skew/placement/patching/agents?
24. **CI/CD hosts:** runner isolation, untrusted inputs, secrets, and provenance?
25. **Encryption at rest:** disks/swap/dumps/snapshots and key policy accurate?
26. **Secrets:** store/access/rotation/revoke, no raw dumps in diagnostics/logs?
27. **Build & file integrity:** trusted packages/binaries/images and change monitoring?
28. **EDR:** agent and policy coverage, approved canary, source-health verified?
29. **Audit:** auth, privilege, package, config, incident events delivered properly?
30. **Time:** host sync/clock quality and correlation adequate per SLA?
31. **Monitoring gaps:** stale sensors, missed hosts, source permissions reported UNKNOWN?
32. **Patch treatment:** risk priority, upgrade dependencies, canary, reboot/restart?
33. **Recovery:** backup encryption/key/restore/rebuild, RPO/RTO tested?
34. **Decommission:** revoke identities, disks/snapshots, and residual data handling?
35. **Evidence provenance:** source/tool/version/asset/time/collector identity clear?
36. **Evidence security:** reports access-restricted, redacted, properly retained?
37. **Requirements:** controls map to threats, security objectives, and ownership?
38. **Negative tests:** forbidden access/network/actions denied in valid fixtures?
39. **Config drift:** actual runtime compared against approved baseline, owner, and change ID?
40. **Exceptions:** risk owner/scope/expiry/mitigation and retest criteria clear?
41. **Deployment:** fixed image/runtime effective across all in-scope hosts/rings?
42. **Incident readiness:** containment, forensic preservation, clean recovery?
43. **Continuous assessment:** new host/config/patch/role/incident triggers?
44. **Claim conclusion:** PASS only within actual asset population/time/evidence?

### Examples That Should Not Be Marked PASS

If 3 of 40 critical nodes lack EDR telemetry because they were omitted from inventory, do not mark **100% EDR** on the remaining 37 nodes. If a host patch is installed but not rebooted, record **activation pending**. If the cloud provider owns the host OS and supplier assurance evidence is unavailable, record **provider-inherited evidence pending**, rather than simulating a local root test.

## 50. Scenario Exercises and Suggested Solutions

### Exercise A — Installed Update Yet Old Running Kernel

A VM installed a security update; CMDB and the patch tool report “Patched,” yet the runtime kernel remains on a version affected by the advisory.

**Hint:** Distinguish installed vs. activated; check vendor fix/build and reboot/live-patch semantics, inspect the effective kernel, build a maintenance/availability plan, and retest after activation. Current status is not yet VERIFIED_FIXED.

### Exercise B — SSH Config Compliant Yet Remote Login Violates Policy

The main config file disables password login, yet a `Match` block in an include file allows passwords from a broad network.

**Hint:** Check effective daemon config under connection context, actual process/routes, and authorized negative authentication on a test host. Do not just grep a single file.

### Exercise C — Non-Root Service with Overly Broad Permissions

An invoice worker runs as UID 10001 without sudo, yet its container mounts the runtime socket and its cloud role reads all tenant exports.

**Hint:** Least privilege spans multiple layers: process capabilities/mounts, socket access, IAM resource policies, and data/tenant authorization. Non-root UID alone is insufficient.

### Exercise D — EDR Has Heartbeat Yet Misses Canary

A dashboard reports healthy agents across 100 VMs; the security team triggers a benign test event per procedure, yet SIEM receives nothing from 12 hosts.

**Hint:** Separate agent registration, active sensor, policy, event generation, ingestion, and alerting. Check source health, routing, parser/clock; the 12 hosts do not meet the operating-evidence claim.

### Exercise E — Host Missing from Inventory

Cloud APIs show 61 production instances while endpoint management lists 60 registered hosts.

**Hint:** Reconcile using stable instance IDs, verify lifecycle/owner, locate the unmanaged host, and open a coverage finding. Do not use 60/60 as full coverage.

### Exercise F — Secure Boot Enabled Yet Host Still at Risk

A VM has Secure Boot enabled yet runs an unsupported OS with an outdated privileged service.

**Hint:** Boot trust does not prove runtime packages are secure. Apply OS lifecycle, patching, privilege, network, and detection controls per threat model.

### Exercise G — Cloud Snapshots Shared Out of Scope

A VM is decommissioned, yet its snapshot remains in the cloud account with a resource policy allowing unauthorized principals to read it.

**Hint:** The host data lifecycle has not ended. Verify permissions, ownership, retention, encryption/key grants, revoke sharing or delete per approved policy; assess incident exposure and evidence.

### Exercise H — Half-Updated Node Pool

Kubernetes has 20 worker nodes; 10 rebooted with the fixed image while 10 stay on the old kernel because workloads are hard to drain.

**Hint:** Report effective coverage per node and critical workloads, not by approved image rollout. Assess risk, availability/quorum, rollout plan, temporary controls, and verify node/pod placement afterward.

### Exercise I — Windows RDP Restricted to Admins Yet Local Group Is Wrong

A GPO restricts RDP; the local Administrators group contains a nested directory group with many accounts that should not have access.

**Hint:** Review effective/nested membership, logon rights, and access paths; separate identity/approval, apply least privilege, and test denied access with a synthetic account.

### Exercise J — Secret Rotated Yet Old Token Still Works

Secret manager records a new version, while the host still has a daemon holding the old credential in memory and the backend still accepts the old key.

**Hint:** Rotation has phases: store → load → accept new → revoke old; verify effective process state, token rejection, session behavior, logs, and data scope; never print raw keys into tickets.

### Exercise K — Docker Socket Mounted into Workload

A Pod runs non-root yet has permission to call the container runtime socket on the node.

**Hint:** Depending on runtime/socket permissions, this can be a severe privilege-escalation surface. Evaluate actual mount, socket ACL, Pod IAM, and node trust boundary; remove the mount or design an alternative API where possible, then retest.

### Exercise L — Backup Job Succeeded Yet Restore Failed

The backup dashboard is green; a test VM restore in an isolated environment fails because the encryption key is no longer available.

**Hint:** Backup existence differs from recoverability. Verify key custody, restore dependencies, RPO/RTO, and clean images; report FAIL for the recovery objective until the drill succeeds.

### Exercise M — Shared Build Runner for Untrusted Pull Requests

A runner executes community PR jobs and production signing jobs, with a persistent cache and shared credentials.

**Hint:** Design isolation by trust level, short-lived/scoped tokens, protected signing identities, immutable runner images, and provenance; inspect logs/caches/artifacts and test that secrets are inaccessible from untrusted contexts.

### Exercise N — Looking Only at TCP Ports for Access/Egress

A scanner finds no public management ports, and the team declares the host cannot be administered without authorization.

**Hint:** Cloud APIs, session managers, hypervisor consoles, Kubernetes exec, service roles, and host runtime sockets are also management paths. Build a cross-plane access map, check effective role policies, and run scope-limited tests.

### Exercise O — SELinux Enforcing Yet App Unconfined

A host reports SELinux enabled/enforcing, while a sensitive process runs in the unconfined domain.

**Hint:** Enforcing mode is one observation; the control objective requires **process coverage and the correct policy domain**. Evaluate application profiles, file access, audit denials, and compatibility against the baseline.

### Exercise P — Time Drift Skewing Patch Conclusions

A host clock is off by 35 minutes; audit logs show the reboot “before” the package update even though the operator states otherwise.

**Hint:** Compare host clock, collector receive timestamps, package history, and boot ID; adjust evidence confidence. Time sync is a prerequisite for trustworthy audit/provenance.

### Exercise Q — Compromised Host “Cleaned” and Returned to Production

Operations deletes malicious files and restarts the service without verifying root trust, unauthorized accounts, credential exposure, or EDR integrity.

**Hint:** Do not assume security is restored. Coordinate with incident authority, evaluate compromise scope/forensic evidence, rotate/revoke, rebuild from a trusted image if needed, and retest boot/OS/IAM/network/EDR and data integrity.

### Exercise R — Multi-Year Exception

A legacy server lacks a critical host control; an exception was signed two years ago with no expiry or compensating control tests.

**Hint:** Do not mark compliant automatically. Reassess the asset/exposure, current threats, and business constraints; implement tested containment, create a replacement/upgrade roadmap, and obtain risk-owner re-approval with expiry and retest triggers.

### Exercise S — “Golden Image Compliant” Yet New Autoscale VM Is Wrong

The image pipeline checks the baseline, yet the cloud launch template points to an older version for an auto scaling group.

**Hint:** Trace approved image → launch template → actual instance image/OS version → services, closing the loop with IaC/drift monitoring. Count all active instances and inspect deployed/running state.

### Exercise T — Cloud Provider Manages Physical Hosts

A managed database exposes neither kernel nor firmware of the physical hosts; an auditor demands a host-agent screenshot.

**Hint:** Define shared responsibility, provider-managed/inherited controls, and supplier assurance; on the customer side, verify DB engine/settings, IAM, data access, encryption, and backup contracts. Do not fabricate host-level evidence you have no authority to collect.

## 51. Conclusion

**Host Security** in **Platform Assurance** is not a static checklist of “hardening toggles on/off,” but the protection and **evidence-based proof of effectiveness** of boundaries spanning firmware/boot, OS/kernel, local/remote identities, privileges, services, networking, files/secrets, storage, auditing, and endpoint detection through hypervisors, Kubernetes nodes, and CI/CD hosts.

For **SECURITY_SECURITY_ASSURANCE**, a trustworthy report connects **business assets → host population → threats/security requirements → approved baseline → actual/effective runtime state → controlled tests → versioned evidence → findings/remediation/retest**. Claims such as “kernel fixed,” “admin access restricted,” “least privilege,” or “EDR healthy” must be substantiated using the **right sources and methods**, not merely config screenshots, installed packages, or scanner scores.

The most frequent causes of false conclusions are **incomplete host inventory, unactivated installed patches, treating a Secure Boot flag as full integrity proof, broad cloud IAM despite non-root processes, port scans ignoring management planes, EDR heartbeats without events, snapshots/backups retaining residual secrets, build runners with broad signing rights, and configuration drift during progressive rollouts**.

Because hosts and privileges evolve continuously, assurance requires **provenance, freshness, population completeness, source health, test limitations, risk-tiered exceptions, and reassessment triggers**. Any unassessed host must be marked UNKNOWN; any unmet yet risk-accepted control must be marked EXCEPTION; PASS may be concluded only within the asset scope, version, method, and period backed by sufficient evidence.

**The ultimate goal is to turn hardening on paper into demonstrable proof that hosts protect identities, data, and workloads per approved security objectives — while continuously detecting, remediating, and re-verifying as hosts, platforms, and attack paths evolve.**
