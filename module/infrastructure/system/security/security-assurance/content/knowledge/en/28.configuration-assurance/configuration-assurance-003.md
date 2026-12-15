# Operating System Configuration in Security Assurance

## 1. Why must operating system configuration be assured?

The operating system (OS) controls accounts, processes, files, devices, networking, and activity logs on a machine. An application may be securely written yet still be placed at risk if the host allows administrative login over an improper channel, exposes unnecessary ports, lacks patches, or fails to record critical events.

Within **Configuration assurance** of the **SECURITY_SECURITY_ASSURANCE** program, the goal does not stop at "the machine has been hardened." We must **provide verifiable evidence** that OS configurations across each asset group meet approved security objectives, requirements, and security controls; detect drift; assess risk; remediate; and re-verify throughout development and operations.

Three concepts must be distinguished:

- **Secure configuration:** the set of choices regarding accounts, permissions, services, protocols, logging, data protection, etc., suited to the machine's role and risk.
- **Hardening:** the actions taken to bring an OS to the defined configuration, such as disabling redundant services or requiring stronger authentication.
- **Configuration assurance:** defining what *must be true*, collecting evidence of what *is true*, concluding compliance status, and maintaining that state over time.

For example, setting `PermitRootLogin no` in one SSH config file is not enough to prove remote root login is disabled. You must inspect the **effective** SSH configuration (which may be affected by `Include` or `Match`), verify that the running service uses that configuration, and, for critical controls, test login behavior within authorized scope.

### Learning outcomes

After this lesson, learners can:

1. Build configuration baselines tailored to the role and risk level of Linux/Windows operating systems.
2. Verify declared configuration, effective configuration, and actual behavior of a security control.
3. Link check results to evidence, baseline versions, assets, and accountable owners.
4. Design change workflows, configuration drift detection, and time-bound exception handling.

## 2. Defining scope before setting a baseline

A single baseline applied to every machine often causes discrepancies: bastion hosts, database servers, user workstations, and domain controllers do not share the same services, network flows, or administrative requirements. Asset inventory must be established before testing.

| Required information | Example | Impact on assessment |
|---|---|---|
| Identity and owner | `asset_id`, operations team, environment | Who is responsible for remediating findings |
| Platform and lifecycle | Linux distribution/Windows edition, release version, CPU architecture | Which controls are supported; whether the OS is still maintained |
| Machine role | Bastion, web server, database, workstation | Which ports, accounts, services, and exceptions are legitimate |
| Sensitivity level | Personal data, secrets, production vs. lab | Control priority and remediation timelines |
| Configuration management source | Golden image, Ansible, Group Policy, MDM, cloud-init | Where edits must be made for persistent changes |
| Service constraints | Application dependencies, maintenance windows, emergency access | Testing approach and rollback plans |

**Responsibility boundaries** must be clear. For self-managed VMs, operations typically owns the OS, accounts, service configurations, and agents. For managed services, some OS layers are controlled by the provider: test only settings and evidence that the customer is authorized to manage. For containers, distinguish **host/kernel**, container runtime, and image/container configurations; checking inside a container does not replace assessing the host.

Baselines should be **versioned**, approved, and mapped back to requirements/risks: e.g., `baseline/linux-bastion/v3`, `baseline/windows-member-server/v2`. Documents such as CIS Benchmarks, vendor guides, and internal standards can serve as starting points, but appropriate versions must be selected and adapted to system functionality. A security recommendation does not automatically become a mandatory requirement for every machine.

## 3. Configuration domains to assess

A "compliant/non-compliant" dashboard is meaningful only when each item has pass criteria and concrete evidence sources.

| Control domain | Sample check objective / criteria | Appropriate evidence |
|---|---|---|
| **Lifecycle and patching** | OS remains supported; required patches deployed per risk and maintenance windows | Version/build, patch inventory, deployment history, vulnerability status |
| **Identity and authentication** | Accounts used for intended purposes, appropriate remote login policies, unused accounts disabled | Effective auth configuration, account list, login logs, test results |
| **Privileges** | Administrative rights granted only to approved groups/identities; service accounts least-privileged | Admin/sudo group membership, authorization policies, access review records |
| **Services and ports** | Only services/ports needed for the machine's role are enabled with valid access paths | Process list, listening ports, OS firewall, and network tests |
| **Network protection** | Inbound/outbound flows match architecture; host firewall policy is active | Effective rules, profile status, connectivity test results from specific network zones |
| **Kernel / process protection** | Appropriate exploit mitigations and mandatory access control are enabled | SELinux/AppArmor status, exploit protection config, supported agents |
| **Data and filesystem** | Encryption at rest if required; access permissions on sensitive files restricted | Encryption status, key provisioning policy, ACLs/permissions, and access tests |
| **Logging and monitoring** | Auth events, privilege escalations, critical changes logged and forwarded for monitoring | Audit policy, actual logs, SIEM ingestion latency, test alerts |
| **Endpoint protection** | Required protection tools running, updated, and reporting status to management | EDR/antimalware status, agent heartbeat, management policies |
| **Recovery and availability** | Appropriate backup/recovery, synchronized time, rollback capability for changes | Backup logs, restore test results, time synchronization status |

To avoid superficial checks, each baseline entry should include at minimum: `control_id`, objective, applicability target, expected value, measurement method, evidence source, priority, owner, and assessment cadence.

### Checking across three layers

1. **Declared:** what do configuration files, registry keys, templates, GPOs, or IaC policies specify?
2. **Effective:** what values does the service/OS actually enforce after accounting for inheritance, overrides, policy precedence, and runtime state?
3. **Behavioral:** does the control actually block or log the defined scenario? For instance, is an unauthorized access flow denied and logged?

Not every control requires behavioral testing in production. Prioritize by risk, and use test environments or canaries when checks could disrupt services. Configuration-only readouts should be explicitly labeled "configuration check" rather than interpreted as comprehensive proof of control effectiveness.

## 4. Linux: verifying operating system configuration

The commands below are **read-only check examples** on a Linux host using systemd/OpenSSH. Availability depends on distribution, machine role, and installed packages. Run with an authorized account; commands requiring `sudo` need appropriate privileges.

```bash
# OS release, kernel, and enabled services/network ports
cat /etc/os-release
uname -r
systemctl list-unit-files --type=service --state=enabled
sudo ss -lntup

# Effective SSH policy after OpenSSH evaluates configs and Match blocks
sudo sshd -T -C user=root,host=bastion.example.internal,addr=192.0.2.10 \
  | grep -E '^(permitrootlogin|passwordauthentication|pubkeyauthentication) '

# Example for hosts using nftables: active loaded firewall configuration
sudo nft list ruleset

# Auditd status, if the host uses auditd
systemctl is-enabled auditd
systemctl is-active auditd

# Mandatory Access Control checks if supported by the platform
getenforce      # SELinux
sudo aa-status  # AppArmor
```

**Interpret carefully:**

- `systemctl list-unit-files` shows only whether a unit is enabled at boot, not whether a process is running or a port is listening. Cross-check `systemctl is-active`, `ss`, and the service inventory.
- `sshd -T -C ...` reports OpenSSH settings after evaluating `Match` conditions for the chosen test context. Use appropriate user/source connection contexts; this output alone does not prove network blocking or proper authentication behavior.
- `nft list ruleset` is useful when nftables is in use; hosts managing firewalls via UFW, firewalld, or other tools require collecting their respective status and checking the actually loaded policy.
- SELinux and AppArmor do not coexist on every Linux distribution. An unavailable command indicates the need to identify the applicable technology, not automatically a misconfiguration.
- For `sudo`, PAM, files under `/etc/ssh/sshd_config.d/`, identity provider policies, and image/cloud-init configs, inspect configuration sources and precedence order. Never read a single file and draw a conclusion.

**Example control criterion:** OS-SSH-01 requires bastion hosts to forbid direct root login over SSH. The expected value is `permitrootlogin no`, measured via `sshd -T` with appropriate context, then confirmed by an authorized connection test. If the result is `prohibit-password`, root can still log in via other methods and thus **fails** the "completely forbidden" criterion. Emergency account policies must be addressed through a separate controlled mechanism.

### Linux configurations often needing deeper review

- **Authentication and authorization:** `sudo` group privileges, service account restrictions, SSH key management, PAM configuration, account expiration and revocation.
- **Kernel and filesystem:** role-appropriate `sysctl` policies, sensitive file permissions, mount options, SELinux/AppArmor, Secure Boot if required and supported.
- **Background services:** daemons not serving the host's role, systemd sandboxing where appropriate, protecting secrets in runtime environments.
- **Monitoring and auditing:** audit rules, journal/syslog, log forwarding, time synchronization, detecting dropped logs or disk exhaustion.
- **Patching:** package state and running kernel; note that installing a new kernel does not prove the host has rebooted into it.

Do not blindly push a `sysctl` value, mount option, or firewall rule across an entire fleet: a single change can break routing, container runtimes, filesystems, or operational connectivity.

## 5. Windows: checking effective policy

On Windows Server and Windows workstations, settings can come from Local Security Policy, Group Policy, MDM, the registry, security baselines, endpoint management tools, and third-party software. Reading local settings alone may not reflect what the OS enforces.

The following built-in PowerShell commands/tools are for **observation**, not modifying policy:

```powershell
# OS version and build
Get-ComputerInfo -Property WindowsProductName,WindowsVersion,OsBuildNumber

# Firewall profiles and default actions under active policy
Get-NetFirewallProfile -PolicyStore ActiveStore |
  Select-Object Name, Enabled, DefaultInboundAction, DefaultOutboundAction

# Listening TCP ports
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Built-in Administrators group members (SID avoids OS language dependency)
Get-LocalGroupMember -SID 'S-1-5-32-544'

# Effective audit policy; output depends on OS language
auditpol /get /category:*

# Computer-scope Group Policy application info
gpresult /scope computer /r

# Use only when Microsoft Defender Antivirus is present
Get-MpComputerStatus |
  Select-Object AMServiceEnabled, AntivirusEnabled, RealTimeProtectionEnabled
```

**Evidence significance:**

- An "Enabled" firewall profile does not prove individual network flows are blocked; inspect effective rules, exceptions, and test from relevant network segments.
- The local administrators list must be reconciled against domain group identities, authorized groups, and temporary administrative access. Member group names alone do not reveal who can exercise the privilege.
- `gpresult` identifies applied GPOs, but you must separately check effective control values such as audit policy or host firewall; Group Policy may be overridden by other management layers depending on the feature.
- If the environment uses an EDR other than Microsoft Defender, verify the **deployed agent** via that product's management mechanism. Do not infer missing protection merely because Defender cmdlets return no data.
- Settings for BitLocker, Credential Guard, AppLocker/WDAC, RDP, WinRM, SMB, TLS, and Windows Update must be evaluated by OS version, edition, hardware, and machine role; not every feature is available on all targets.

A host with a properly configured firewall today can still be altered by a GPO or administrative task at the next sync cycle. Therefore, configuration sources must be centrally managed, applied policies verified, and re-observed after change events.

## 6. Configuration Assurance process from design to operations

```mermaid
flowchart LR
    A["Asset inventory<br/>and risks"] --> B["Versioned role-based<br/>baseline"]
    B --> C["Deploy configs<br/>and approved changes"]
    C --> D["Collect evidence<br/>declared / effective / behavior"]
    D --> E{"Meets criteria?"}
    E -- "Yes" --> F["Store evidence<br/>and monitor drift"]
    E -- "No" --> G["Finding / prioritize<br/>and remediate"]
    G --> D
    F --> H["OS, policy, image,<br/>or risk changes"]
    H --> B
```

**Step 1 — Select objectives and scope.** For example, "only approved administrative ports may access servers from the management network." Bind the control to assets, network flows, corresponding threats/risks, and approvers.

**Step 2 — Define a measurable baseline.** Write observable conditions: "for `linux-bastion`, direct root SSH is disabled," rather than merely "SSH must be secure." Specify mandatory controls, non-applicability conditions, and valid exceptions.

**Step 3 — Deploy and manage changes.** Use standard images, Ansible, GPO/MDM, or equivalent tools. For controls affecting login capability or network paths, test on canaries, validate syntax/policies, and maintain verified access and recovery paths.

**Step 4 — Evaluate and collect evidence.** Automated scanners verify many hosts; operators sample-check high-risk controls. Compare actual state against the **exact baseline version and asset group**. Assign `PASS`, `FAIL`, `NOT_APPLICABLE`, or `INCONCLUSIVE` with rationale; never coerce scanner access errors into `PASS`.

**Step 5 — Remediate findings.** Each discrepancy gets a risk level, assignee, deadline, retest condition, and link to a change ticket. Where compliance is impossible, use an approved exception with justification, compensating controls, and expiration date.

**Step 6 — Monitor continuously.** Re-evaluate after provisioning, image changes, OS patching, policy updates, admin group changes, or on schedule. Configuration drift is the difference between expected state and actual state at a point in time; drift can stem from manual actions, GPO/MDM, startup tasks, or applications.

## 7. Designing traceable evidence

A screenshot unlinked to an asset and timestamp is difficult to re-verify. Each result should contain these fields:

| Data group | Typical fields |
|---|---|
| Identity | `asset_id`, environment, role, OS/version, hostname or cloud resource ID |
| Control | `control_id`, baseline version, priority, expected value |
| Collection | Scanner/version, method/command, UTC timestamp, executing user or service identity |
| Result | Observed value, status, check error, sample scope, raw evidence reference |
| Traceability | Finding/ticket, owner, exception decision, retest timestamp, change history |

**Illustrative** example record, not actual measurements from a live system:

```yaml
asset_id: vm-bastion-01
os_family: linux
asset_role: bastion
control_id: OS-SSH-01
baseline_version: linux-bastion-v3
expected: "permitrootlogin no"
observed: "permitrootlogin prohibit-password"
check_method: "sshd -T -C user=root,host=bastion.example.internal,addr=192.0.2.10"
checked_at_utc: "2026-11-28T03:00:00Z"
result: FAIL
finding_id: SEC-204
owner: platform-ops
evidence_ref: "evidence/SEC-204/ssh-effective-config.txt"
```

Retain enough output for others to independently verify conclusions, while restricting access to evidence. Logs, policies, account names, or port lists can disclose sensitive information; redact secrets/tokens, store under access control with retention policies, and protect integrity (such as hashes or audit-trailed storage). A single `PASS` line in a dashboard does not replace raw records and evaluation logic.

**Questions when reviewing evidence:** Does the measured host match the inventory? Was measurement taken before or after the last change? Did the method have sufficient privileges and support that OS? Did the scanner read effective policy? Is a check failing due to lack of access permissions being ignored?

## 8. Drift control and automation

Automation can operate at two complementary stages:

- **Pre-deployment:** check golden images, templates, policies, or pipelines to reduce misconfigurations entering the environment; block builds if mandatory controls fail.
- **Post-deployment:** inspect actual hosts periodically and on change events; measure divergence between desired state and effective state; track until remediation completes.

Conceptual evaluation rule example:

```text
Apply OS-SSH-01 when:
  asset.role == "bastion" AND asset.os_family == "linux"

PASS when:
  scan.error == null
  AND scan.ssh.effective.permitrootlogin == "no"

FAIL when:
  collection succeeded but value differs from "no"

INCONCLUSIVE when:
  unable to read effective configuration or OS/role unknown

NOT_APPLICABLE when:
  asset is outside control scope and rationale is recorded
```

Do not automatically "fix all drift" without assessing impact: resetting a firewall can drop administrative access, changing PAM/SSH can lock out accounts, and changing audit settings can impact storage or performance. For high-risk changes, prefer canaries, maintenance windows, emergency connectivity checks, rollback plans, and post-deployment observation.

Useful **assurance metrics** include:

- **Assessment coverage:** in-scope assets successfully checked / total in-scope assets.
- **Pass rate:** applicable and successfully checked controls with `PASS` / total applicable and successfully checked controls. Disclose `INCONCLUSIVE` and exceptions separately; do not hide them from the overall denominator.
- **Evidence age:** time since last measurement; stale evidence must be flagged.
- **Finding remediation time:** from detection to verified passing retest; can be grouped by severity.
- **Recurring drift rate:** controls or assets drifting back after remediation.

A system with 100% passing checks across only 20% of scanned servers provides insufficient basis to conclude the entire fleet is compliant.

## 9. Practical scenario: verifying SSH on a bastion host

**Context:** A Linux bastion host serves administrative access from the internal network. The team approved requirement OS-SSH-01: no direct root login via SSH; administrators use named accounts and escalate privileges per policy. The system must preserve a controlled console recovery path.

**Observation:** The scanner reads effective configuration for the administrative connection context and receives `permitrootlogin prohibit-password`. A generic config file may contain `PermitRootLogin no` while being overridden elsewhere. By the defined criteria, the status is `FAIL` because public keys could still permit root login.

**Remediation:** Record the output, OS/OpenSSH version, effective config, timestamp, and control ID; create a finding with an owner. Operations locates the override in include files, `Match` blocks, or deployment tooling; fixes the **configuration management source** via change control. Before reloading SSH, validate syntax (e.g., `sshd -t`), test on a canary, and ensure a verified management/rollback path exists.

**Re-verification:** Re-run `sshd -T -C ...` with the same context; for critical controls, test from an authorized network to confirm direct root login is denied while valid admin accounts still succeed. Store before/after evidence, ticket, approver, and behavioral results. Close the finding only when criteria pass and the system operates normally.

If an application depends on a special login method, the team must not default to "PASS" for business reasons: assess the risk, seek alternatives, or approve a **time-bound, narrowly scoped exception with compensating controls**.

## 10. Mistakes that weaken assurance conclusions

| Mistake | Consequence | Fix |
|---|---|---|
| Comparing only base config files | Misses overrides from `Include`, `Match`, GPO, MDM, or runtime | Collect effective configuration and test behavior where needed |
| Applying one baseline to all roles | False positives, breaks availability, or misses role-specific risks | Segment by OS, function, environment, and risk level |
| Treating unscannable hosts as passing | Hides blind spots in visibility | Record `INCONCLUSIVE`, investigate scanner permissions and connectivity |
| Checking once after provisioning | Fails to detect drift, missing patches, or new policies | Scan on events and schedules; track evidence age |
| Counting only pass rate | High percentage can mask critical findings or low scan coverage | Report coverage, risk levels, exceptions, and overdue findings separately |
| Auto-fixing sensitive configs directly in production | Risk of lockout or service outage | Canaries, pre-checks, phased rollouts, and rollback |
| Closing findings upon editing a file | Unknown whether the change took effect | Re-read effective config and verify behavior |

## 11. Completion criteria for an assessment cycle

An assurance cycle is considered adequately documented when it has an approved baseline, asset inventory and applicable controls, measurement results with timestamps/methods, traceable evidence, findings with owners, explicit exceptions, and post-remediation retest evidence. The final report must show both **what has been proven** and **limitations of the checks**.

**Self-check questions:**

1. Why is a value in an SSH file or registry insufficient to confirm a control is active?
2. A Linux host has an active firewall but still opens an admin port to all networks. What additional evidence do you need to evaluate?
3. A scanner cannot reach 30 of 200 machines, while 170 machines report `PASS`. Can you conclude 100% compliance across all 200 machines? Why?
4. When a GPO alters firewall policy after operations hardened the host locally, which source should you fix and at which layers should you re-verify?

Operating system configuration becomes a **trustworthy security assurance conclusion** only when backed by measurable objectives, effective-state checks, evidence tied to exact assets and timestamps, discrepancy handling processes, and continuous monitoring capability.
