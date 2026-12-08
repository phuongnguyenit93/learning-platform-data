# Security Center and Server Security Posture Management on Alibaba Cloud

## 1. Objectives and Operational Challenges

In the `CLOUD_PROVIDERS_ALIBABA` module, learners build and operate applications on Alibaba Cloud across accounts, RAM permissions, VPC, ECS, OSS, databases, containers, serverless, and event services. Every resource has its own security configuration. Even when an application is running smoothly, a server may contain OS vulnerabilities, weak SSH configurations, anomalous processes, or a stopped security agent.

**Alibaba Cloud Security Center** is a security management platform for cloud assets that provides risk discovery, configuration checking, threat monitoring, and incident handling support. This lesson belongs to the **Infrastructure and Application Protection** chapter, focusing on **server security posture management**: knowing which servers are protected, which have risks, what the most critical risks are, and whether remediation has truly been verified.

After this lesson, learners will be able to:

1. Distinguish **agents, protection license scope, baseline checks, vulnerability management, CSPM, and intrusion alerts**.
2. Organize inventory for ECS and related hosts, verify Security Center agent online status, and handle missing or offline agents.
3. Interpret the security score and list of at-risk hosts, and build a remediation prioritization process based on exposure, exploitability, and business impact.
4. Establish host baseline policies, detect Linux/Windows vulnerabilities, and coordinate cloud misconfiguration checks.
5. Triage security alerts, investigate with evidence, remediate under change control, rescan to verify, and avoid improper whitelisting.
6. Measure host coverage, vulnerability/alert remediation time, patch status, and protection costs.

**Running scenario:** the Java application `order-api` runs on multiple ECS instances in a VPC and several ACK nodes. ECS instances have Security Groups opening only required ports, the database resides in a private network, and OSS stores objects. The team wants to manage a **standard baseline**, detect servers without agents installed, prioritize OpenSSH/OS package patching, investigate anomalous logins, and control costs when ECS auto-scales.

> **Scope:** configuration examples, thresholds, and parameters below are for learning purposes. Actual features, permissions, pricing, console UI, and scanning capabilities depend on edition, billing model, region, operating system, and agent. Do not treat a green Security Score indicator as proof that the system has no vulnerabilities.

## 2. Security Model: Assets, Detection, Prioritization, and Verification

```mermaid
flowchart LR
    A["ECS / ACK hosts / other servers"] --> B["Asset Center: discovery & grouping"]
    A --> C["Security Center agent / agentless when supported"]
    C --> D["Vulnerability, baseline, malware, behavior"]
    B --> E["Server security posture"]
    D --> E
    F["CSPM: RAM/VPC/OSS/RDS config..."] --> E
    E --> G["Prioritize by risk & impact"]
    G --> H["Backup, change, patch, hardening"]
    H --> I["Verify / rescan / business checks"]
    I --> J["Metrics, notifications, audit"]
    J --> G
```

An auditable workflow must answer these questions:

- **Inventory:** how many servers are actually running, who owns them, and do they have Internet exposure?
- **Coverage:** how many servers have an online agent **and** the proper edition/level protection entitlement? How are stopped or out-of-scope machines classified?
- **Detection:** which findings are OS vulnerabilities, application vulnerabilities, baseline misconfigurations, or signs of compromise?
- **Risk:** is the asset critical, is it behind a Security Group/private network, has the CVE been actively exploited, and what is the impact?
- **Remediation:** who fixes it, where is the backup, what is the expected downtime, and has it been tested with a rollback plan?
- **Verification:** does Security Center rescan confirm the status, does the application pass health checks, and are there no regressions?

### 2.1. Distinguishing Key Capabilities

| Capability | What It Detects or Manages | Output | Limitations to Remember |
| --- | --- | --- | --- |
| **Asset Center / Host Assets** | Servers, groups, tags, agent status, exposed/unprotected | Asset catalog and protection status | An asset listed in the console does not mean its agent is online |
| **Host security / CWPP** | Processes, malware, anomalous logins, web shells, and host threats by edition | Alerts, process traces, response actions | Depends on agent, level, OS, connectivity, and license |
| **Vulnerability Management** | CVEs and OS/application weaknesses by supported types | Affected list, severity, fix guidance | Does not guarantee detecting every CVE or auto-patching all issues |
| **Baseline Risk Check** | Weak passwords and OS/middleware/container configurations against rules | Failed/passed checks and hardening guidance | Number of items and fix permissions vary by edition/CSPM |
| **CSPM** | Cloud resource, identity, network, data misconfigurations and attack paths when available | Configuration risks, fix recommendations | May require a service-linked role and separate charges |
| **Security Score** | Composite index from risks/alerts/detections | Security governance trend | Does not replace a risk register or penetration test |
| **Notifications** | Detected alerts matching policy conditions | Email, internal message, DingTalk, or supported channels | Does not send all alert types/severities by default |

**Key distinction:** Security Groups, RAM, WAF, Cloud Firewall, backups/snapshots, encryption, and application testing address different risk layers. Security Center helps observe, detect, and remediate many issues; it **does not replace** those security controls.

### 2.2. Agent and Agentless Scanning Capabilities

The **agent** is a lightweight component running inside the OS that collects process, network, and login telemetry and executes scanning/remediation tasks allowed by the service edition. Some advanced capabilities use plugins; on Linux, the protection process requires elevated privileges to monitor OS-level behavior.

**Agentless** scanning is a security assessment method that does not require installing an agent for certain supported asset types/tasks. While useful for covering assets where an agent cannot yet be installed, agentless scanning is **not** a 1:1 replacement for all real-time behavioral monitoring and response actions of a host agent.

With ACK, distinguish **ECS node OS**, **container runtime**, **Kubernetes cluster**, **container images**, and **Pods/workloads**. Having an agent on an ECS node does not automatically provide full **container threat detection, image scanning, or Kubernetes posture**; those capabilities have separate entitlements and prerequisites.

## 3. Scope, Editions, and Responsibility Boundaries

### 3.1. Types of Servers to Monitor

- **Public-facing ECS:** web/API hosts, bastions, or jump hosts; prioritized because they may be exposed to the Internet.
- **Internal ECS:** application, worker, self-managed cache/database hosts; still carry lateral movement risk inside the VPC.
- **ACK worker nodes running on ECS:** monitor host OS, combined with container/Kubernetes security if supported by the edition.
- **On-premises or other cloud servers:** can use supported agent installation/integration methods; verify accounts, network, and authorization separately.
- **Ephemeral / Auto Scaling Group instances:** must have a workflow to enroll into inventory and protection at scale-out rather than relying on static lists.
- **Managed services like RDS/OSS:** check configuration posture through CSPM and product-native features; **do not install host agents** onto provider-managed OSes.

### 3.2. Enabling Features and Costs by Edition

Security Center offers **subscription** by edition, **pay-as-you-go** by protection level/feature, and value-added services. Subscription editions include **Anti-virus, Advanced, Enterprise, and Ultimate** along with add-on packages. Actual capabilities, quotas, and pricing vary by billing type.

Illustrative *scope* examples (for orientation only; always check the current feature comparison table):

| Tier | Typical Needs | What to Verify |
| --- | --- | --- |
| Basic / Free | View posture and basic checks/alerts | Does not include full alert handling or vulnerability fixing by default |
| Anti-virus | Host-level anti-malware | Some baseline checks and remediations require add-ons |
| Advanced | Host protection and basic vulnerability/baseline | Baseline policies may only cover weak passwords and default rules |
| Enterprise | Advanced host security, OS/middleware baselines | Container-specific checks may not be included |
| Ultimate | Broader host + container/Kubernetes security needs | Verify quotas, asset types, and actual features |
| Agentic CSPM / feature add-ons | Cloud configuration risks, baselines, attack paths by purchased scope | May require service-linked role authorization and separate billing |

**Do not assume protection is active solely because the agent is Online.** Online status means the agent can communicate; authorization/edition/level determines which features actively protect the host. When ECS instances scale out automatically, verify sufficient capacity entitlement or the chosen burst/pay-as-you-go mechanism.

**2026 update note:** baseline items are managed under **Risk Governance → CSPM / Baseline Risk** in the newer console UI; some older docs or accounts use different menu names. Always follow the actual tenant menu.

### 3.3. Shared Responsibility

Alibaba Cloud operates the cloud infrastructure; users remain responsible for RAM accounts, VPC/Security Group configuration, self-managed OSes and packages, application code, data, secrets, and patching processes per product type. When weak baselines are found, Security Center **alerts and assists**, but the asset-owning team must still assess risk and approve changes.

## 4. Asset Inventory and Establishing a Security Baseline

### 4.1. Building a Decision-Ready Inventory

In **Security Center Console → Asset Center → Host**, select the proper asset region (often grouped as **Chinese Mainland / Outside Chinese Mainland**), view **Server** and the categories:

- **All Servers / At Risk:** total servers and servers with alerts/vulnerabilities/baseline risks.
- **Unprotected:** agent offline, paused, or host in an unprotectable state.
- **Unauthorized:** servers without protection authorization/level under the billing model.
- **Exposed:** servers reachable over the Internet as evaluated by the product.
- **Shutdown:** stopped servers; excluded from the online-agent ratio of active hosts if metrics filter them out.

Record a standardized inventory following this template:

```text
asset_id             : i-xxxxxxxx
region               : ap-southeast-1
environment          : production
application          : order-api
owner_team           : java-platform
business_criticality : high
public_exposure      : no
asset_group          : production-app
os_family            : Alibaba Cloud Linux
agent_status         : online
security_authorized  : yes
last_scan_utc        : <actual scan time>
risk_owner           : <on-call team/role>
patch_window         : Sunday maintenance window
```

This is an **input template**, not real API output. Store only management-needed metadata; avoid writing passwords or sensitive internal IPs into public reports.

### 4.2. Why Are Groups and Tags Needed?

Server groups and tags let you apply policies to the right set of assets: by `environment`, `team`, `criticality`, `public/private`, `os-family`, or maintenance window. Example:

| Group | Policy | Approver |
| --- | --- | --- |
| `prod-public` | Agent online; vulnerability/baseline scans; 24/7 alerts | Security + application owner |
| `prod-internal` | Agent online; scheduled scans; monitor lateral movement | System owner and security |
| `staging` | Test patches/hardening before prod | DevOps/SRE |
| `autoscaling-ephemeral` | Agent enrolled at boot, license and group auto-applied | Platform team |
| `legacy-exception` | Time-bound exception, compensating controls | Security risk owner |

A server in `staging` should not be exempted from security merely because it does not serve customers. Lower its priority only with evidence; test environments holding real secrets still carry high risk.

### 4.3. Security Score Is an Indicator, Not an Absolute Goal

Security Center displays a **Security Score from 0 to 100**, calculated from alerts, vulnerabilities, and configuration flaws. Deduction weights can be customized to organizational needs. A higher score generally indicates fewer tool-detected risks, but:

- It does not guarantee software is free of unknown vulnerabilities or zero-days.
- It can be skewed if the edition lacks certain checks, agents are offline, or assets are missing from inventory.
- It does not replace exposure analysis, business criticality, and control verification evidence.
- Raising the score via **Ignore/Whitelist** does not mean the risk has been eliminated.

Use the score to track trends, while basing decisions on **asset coverage, the risk register, and actual verification**.

## 5. Installing and Verifying the Security Center Agent on ECS

### 5.1. Choosing the Right Installation Method

| Scenario | Approach | Notes |
| --- | --- | --- |
| New ECS | Select **Security Hardening** at instance creation if image/region supports it | Agent may be installed automatically; still verify Online status |
| Existing ECS, VPC, and Cloud Assistant | **One-click install** from Security Center | No host login needed; requires OS/region/Cloud Assistant prerequisites |
| Other hosts or ECS ineligible for one-click | **General installation** using console-generated command | Requires admin/root privileges, network endpoints, and valid install token |
| Proxy / private / no-Internet environments | Complex-network installation per documentation | Verify domains, egress routes, proxy, and TLS |
| Multiple ECS from a custom image | Dedicated custom image / batch installation workflow | Avoid cloning a registered agent ID |

**Never take agent scripts from blogs or untrusted URLs.** Installation commands often contain registration keys/tokens with expiration; copy only from the **official console**, transmit over secure channels, and never commit them to Git, images, public user data, or CI logs.

### 5.2. One-Click Procedure on ECS

1. Sign in to the Alibaba Cloud console with a RAM role authorized to manage Security Center.
2. Go to **Security Center → System Configuration → Feature Settings → Agent**; select **Agent Not Installed** (menu names may vary).
3. Confirm the server is in the right account/region, in **Running** state, inside a **VPC**, and has **Cloud Assistant** active; check whether the region supports one-click installation.
4. Select the server and click **Install Agent**; monitor the task instead of assuming success merely by clicking.
5. Return to **Asset Center → Host → Server**; verify **Online** status, asset group, authorization, and scan time.
6. Record the result in inventory/CMDB; run an authorized security check on **staging**.

**If an ECS instance does not appear**, check the region selector, account, asset sync timing, ECS state, and whether the agent is already installed. You can use **Sync Now** for urgent checks; refreshing the page will not help if the wrong region is selected.

### 5.3. Controlled General Installation

For servers using manual installation, generate the installation command in the console specifying **OS, service provider, target group, access method, and expiration**, then run it on the host with approved privileges. Do not reuse a generic placeholder command because the payload/token/endpoint depends on the account.

**Read-only verification commands on Linux:**

```bash
# Identify OS, kernel, user privileges, and host status.
cat /etc/os-release
uname -r
id
date -u

# Inspect processes related to the Security Center agent.
# Process names may vary by version.
ps -ef | grep -E '[A]liYunDun|[A]liSecCheck|[A]liYunDunMonitor'

# Check filesystem disk usage of the agent if installed.
df -h /usr/local/aegis
```

Do not treat a running `AliYunDun` process as sufficient proof: the agent may be running locally yet appear **Offline** in the console due to DNS/TLS/egress issues or missing heartbeats at the backend. Final status must be verified in Security Center.

**Custom image note:** do not clone an image that has already booted and fully registered an agent across multiple ECS instances with the same agent ID. Follow the official **batch installation via custom image** procedure so each instance generates its own identity on boot.

### 5.4. Elevated Privileges and Conflicts

The agent may run as **root on Linux / SYSTEM on Windows** to monitor at the OS layer. Because it is a highly privileged trusted component:

- Install only from official sources and verify OS/kernel/plugin compatibility for your edition.
- Ensure other security agents do not conflict; check support documentation before changing endpoint protection.
- Restrict who can stop, uninstall, or modify agent configuration.
- Monitor agent CPU/RAM during full scans, especially on small ECS instance types.
- Do not disable the agent as a quick performance fix without assessing impact and putting compensating controls in place.

## 6. Vulnerability Management: From Detection to Verification

### 6.1. Understanding the Vulnerability List

In Security Center, navigate to **Risk Governance → Vulnerability Management** or the equivalent section; select the asset region. Vulnerability categories may include:

- **Linux Software Vulnerabilities:** OS packages and distribution-managed software.
- **Windows System Vulnerabilities:** Windows patches and supported components.
- **Application / Urgent Vulnerabilities:** products/applications requiring dedicated checks.
- **Container Image Vulnerabilities:** images/layers/containers when enabled and licensed.

Each finding should be tied to **CVE/weakness, version, affected servers, severity, exposure, scan timestamp, remediation status, and owner**. Do not conclude a CVE is exploitable solely from the package name if the distribution backported the fix while keeping an upstream-looking version string. Cross-check OS vendor advisories and verification results.

### 6.2. Prioritizing by Actual Risk

Suppose two servers share the same critical CVE:

- Server A serves a public API, exposes an outdated service to the Internet, and handles sensitive data.
- Server B is a network-isolated staging instance with no real data and is scheduled for deletion after testing.

Identical CVSS scores do not mean identical urgency. Evaluate using:

```text
priority =
  exposure (Internet / VPC / private)
  + exploitability (public exploit / exploitation observed)
  + business impact (data / availability / criticality)
  + compensating controls (SG / WAF / network isolation)
  + patch feasibility and deadline
```

This is a **mental framework**, not Security Center's official scoring algorithm. Define internal SLAs—for example, **exploitable Critical on public servers: 24–48 hours**, other High: 7 days, Medium: 30 days. These are **policy examples** only and must be adjusted to regulatory obligations, incident severity, rollback capability, and corresponding risk.

### 6.3. Controlled Patching Workflow

```mermaid
flowchart TD
    D["Vulnerability detected"] --> A["Verify asset / version / exposure"]
    A --> R["Assess risk and owner"]
    R --> T["Backup snapshot + staging test"]
    T --> P{"Patch supported and succeeded?"}
    P -->|Yes| V["Apply in maintenance window"]
    P -->|No| W["Manual fix / version upgrade / compensating control"]
    V --> H["Health check + business regression"]
    W --> H
    H --> C["Security Center Verify / rescan"]
    C --> E{"Risk remains?"}
    E -->|Yes| A
    E -->|No| L["Close ticket and archive evidence"]
```

1. **Confirm:** OS/application version, asset criticality, whether a compatible patch exists, and whether a reboot/kernel upgrade is required.
2. **Prepare:** ECS snapshot or tested backup/restore plan, note rollback points, health checks, and impact on databases/distributed workflows.
3. **Test in staging/canary:** update using the OS's standard package manager or a new application build; run smoke/integration tests.
4. **Execute:** patch in small batches during a maintenance window with an owner and rollback plan; if the app runs on multiple ECS instances behind SLB, drain traffic from each instance before rebooting if designed for it.
5. **Verify:** check Security Center **Verify/rescan** to confirm **Fixed** status, while checking service health and business metrics.
6. **Report:** record ticket, before/after versions, snapshot, timestamp, evidence the vulnerability is resolved, and any residual risk.

Security Center provides **one-click fix/auto-fix** for certain vulnerabilities and editions, but **not every CVE is supported**, and some patches require reboots that can disrupt services. Auto-patching kernels/OSes in production without testing increases outage risk. Check prerequisites and vulnerability types in the console rather than bulk-clicking fix just to lower alert counts.

**When patching is not yet possible:** reduce exposure (block unnecessary inbound traffic, WAF/Cloud Firewall/SG, disable unused services), and record a time-bound risk acceptance with **approver and expiration date**. Risk acceptance is not *Fixed* status.

## 7. Baseline Risk Check and CSPM

### 7.1. What Is a Server Security Baseline?

A **baseline** is the minimum set of configuration policies expected for an OS, database/middleware, or container, for example:

| Item | Check Question | Verifiable Remediation |
| --- | --- | --- |
| SSH/RDP | Is direct remote login widely open to the Internet? Are there weak accounts? | Restrict Security Groups, MFA/bastion as appropriate, key management |
| System accounts | Are there unused users, default accounts, or overly broad privileges? | Remove or lock via procedure, least-privilege sudo |
| Patch level | Are OS/agent runtimes receiving security updates? | Scheduled patching, OS and image lifecycle |
| Logging/audit | Are login and sensitive change logs recorded and retained? | auditd/journald/SLS or approved logging system |
| Firewall | Are unnecessary ports open on host/Security Group? | Application-based allowlisting, verify actual flows |
| File/secret permissions | Do credential files have overly broad permissions? | Least filesystem permissions, secret manager |
| Middleware | Is a database/cache publicly exposed or unauthenticated? | Private VPC, auth/TLS, allowlists, and rotation |
| Backup/recovery | Are snapshots/backups taken and restore-tested? | Backup schedule, retention, and recovery testing |

Security Center **Baseline Risk Check** can scan weak passwords, system/middleware configurations, or container rules depending on edition. In the newer console, it resides under **Risk Governance → CSPM → Baseline Risk**. Rules inapplicable to a specific OS should be classified as **not applicable** rather than forcing identical benchmarks onto every server.

**Example:** read-only commands inspecting listening services on Linux staging:

```bash
# Read-only observation; does not alter security configuration.
ss -lntup
grep -E '^PRETTY_NAME=' /etc/os-release
timedatectl status

# View effective sshd policy (requires config read permission).
# Instead of editing directly, file a change request per approved baseline.
sudo sshd -T | grep -E '^(permitrootlogin|passwordauthentication|pubkeyauthentication) '
```

`ss` does not replace external scanning of Security Groups/NAT; effective SSH configuration also depends on `Match` blocks and user/source conditions, so summary output must be reviewed alongside the full config. Only run `sshd -T` on servers running SSH where the operator is authorized; never disable `PasswordAuthentication` before verifying an alternate access path, or operations could be locked out of the host.

### 7.2. CSPM Checks at the Cloud Layer

While baselines inspect **inside the OS**, **Cloud Security Posture Management (CSPM)** can detect **cloud resource misconfigurations** such as:

- Overly permissive Security Groups on management ports.
- Over-privileged RAM users/roles, unmanaged or unrotated AccessKeys.
- Misconfigured OSS bucket public access policies or missing data controls.
- Exposed RDS instances or missing backups/audits per team standards.
- Missing cloud logs/audit/monitoring on critical resources.
- Attack paths across identity, resource exposure, and sensitive data when licensed.

To read cloud configurations, CSPM may require a **service-linked role** (such as `AliyunServiceRoleForSasCspm`) and account authorization. Verify permissions before granting authorization; any auto-remediation action must be reviewed because CSPM may propose fixes without understanding all business dependencies.

### 7.3. Baseline Lifecycle

1. Select benchmarks/standards per OS and application group, identifying check items supported by your edition.
2. Run checks in **staging** and on canary hosts.
3. Triage each finding: true risk, false positive, not applicable, or time-bound exception.
4. Apply changes via IaC, configuration management, or AMI/custom images so future ECS launches inherit the updated baseline.
5. Rescan and record **evidence of the remediated configuration**.
6. Scan periodically and track drift; if a server group repeatedly exhibits the same finding, investigate the image build/deployment pipeline.

A configuration change marked successful in the UI **does not mean** application health has been verified. Always cross-check SSH access, agent status, network reachability, Java health endpoints, and business tests.

## 8. Intrusion Detection and Alert Handling

### 8.1. An Alert Does Not Equal a Confirmed Incident

**Detection and Response → Alerts** displays host-related alerts (CWPP) and other asset types depending on edition/Agentic SOC. Examples:

| Alert | Hypothesis to Test | Initial Investigation Actions |
| --- | --- | --- |
| Login from unusual location/IP | Compromised account, or admin working from new VPN | Check change calendar, user, IP, MFA, login logs |
| Brute-force / successful login after failures | Possible password guessing | Check SSH/RDP, Security Group, account, active sessions |
| Crypto miner or malware | Hijacked CPU, anomalous process | Collect process, binary, network, and CPU evidence |
| Web shell | Suspicious file in webroot/deployment | Check file hash, release source, upload path, file permissions |
| Reverse shell / unusual command execution | Potential RCE or legitimate ops tool | Inspect process tree, parent process, connections, and audit events |
| Unexpected offline agent | Agent blocked or unable to reach backend | Check process, network, policy, and timestamp |
| Cloud credential anomaly | Unusual AccessKey/RAM usage | Query ActionTrail/API calls, credential owner, and impact |

**Do not automatically delete files or terminate processes before assessment.** Preserve investigative evidence and avoid losing critical forensic data or stopping legitimate services. For signs of active intrusion, follow your organization's incident response plan: coordinate owners, security, and SRE, restrict connectivity as necessary, protect data, and decide on host isolation based on severity.

### 8.2. Alert Triage Workflow

```mermaid
flowchart TD
    A["Security Center alert"] --> B["Verify asset and severity"]
    B --> C["Gather evidence: timestamp, process tree, IP, file, logs"]
    C --> D{"True positive?"}
    D -->|Unclear| E["Analyze further and cross-check releases/changes"]
    E --> D
    D -->|Yes| F["Approved containment"]
    F --> G["Eradication and root-cause fix"]
    G --> H["Rescan, verify monitoring, restore service"]
    H --> I["Close ticket + lessons learned"]
    D -->|Proven false positive| J["Ignore once or scoped/time-bound exception"]
    J --> K["Review suppression rule and monitor recurrence"]
```

In Security Center, **Ignore** only marks the current event and does not fix the root cause. **Add to Whitelist** can suppress future similar alerts, so keep its scope narrow, conditions exact, review expiration defined, and risk owner documented. Never whitelist an entire host or cluster just because one test process triggered an alert.

Actions such as **quarantine file, block IP, terminate process, and virus cleanup** may require specific editions/authorizations and can impact business operations. Only execute them after verifying the target and expected impact, unless pre-approved in an incident response playbook.

### 8.3. Read-Only Investigation Example on Linux ECS

Suppose an alert reports an unusual Java process spawning a shell. Operations does not need untrusted scripts to investigate:

```bash
# Timestamp and system snapshot:
date -u
uptime
ps -eo pid,ppid,user,etime,%cpu,%mem,args --sort=-%cpu | head -n 25

# List listening ports without altering firewall:
ss -lntup

# On systemd-based hosts: inspect service events over a time window.
journalctl --since "30 minutes ago" -p warning --no-pager
```

Cross-check against the process tree/command line in the alert, image digest or deployment package, audit logs, and CI/CD schedule. Do not upload raw process environments or logs containing secrets to broadly accessible tickets. When compromise is suspected, do not blindly trust data recorded on the host itself; correlate with external telemetry and snapshots/evidence per IR procedures.

## 9. Monitoring, Notifications, and Operational Integration

### 9.1. Alerting Layers

A practical policy should have two layers:

**Detection layer:** Security Center raises alerts when the agent or service detects an issue—such as Critical/High host alerts, malware, brute-force attempts, CSPM configuration drift, or new vulnerabilities.

**Operational layer:** a separate monitoring system (CloudMonitor/SLS/ARMS or internal monitoring) tracks **detection coverage and reliability**—for example, 5 running ECS instances with offline agents, missed scheduled scans, Critical ticket backlogs, or new servers lacking protection entitlement.

If an agent is offline, having zero new alerts is not a sign of safety; it may indicate **loss of visibility**.

### 9.2. Configuring Notification Settings

In Security Center, go to **System Configuration / System Settings → Notification Settings**, select the asset region, and:

1. Select event types (security alerts, vulnerabilities, baseline risks, agent issues if available).
2. Choose severity levels (**Critical/High/Medium/Low**) and notification schedule (24/7 or business hours).
3. Select supported channels: email, internal message, DingTalk robot, or CloudMonitor integration depending on features.
4. Assign an owner/on-call rotation; protect webhook URLs like secrets.
5. Verify notifications using an authorized test alert or the console Test feature; never introduce real malware into production.
6. Document the runbook, escalation deadline, accountable owner, and false-positive handling steps.

Do not apply the exact same notification policy to every event. Detecting a crypto miner or successful brute-force may require immediate on-call paging, while a weak-password baseline finding on a staging host can be tracked via SLA tickets. However, critical events involving personal data may trigger separate legal/regulatory reporting obligations.

### 9.3. Integrating with the Alibaba Cloud Ecosystem

| Component | Data It Provides | Practical Operational Use |
| --- | --- | --- |
| **Security Center** | Agent coverage, vulnerabilities, baselines, alerts, score | Detect, triage, verify |
| **ECS/SLB/Auto Scaling** | Instance lifecycle, rollouts, server availability | Identify affected hosts and drain traffic during remediation |
| **RAM/ActionTrail** | Identity, permission changes, and API activity | Investigate anomalous tokens/AccessKeys |
| **VPC/Security Group/Cloud Firewall** | Network exposure, reachability | Reduce attack surface, execute playbook containment |
| **OSS/RDS** | Storage/database configs, backups/audits | Verify CSPM findings |
| **SLS** | OS/app logs, correlation IDs | Find pre/post-incident traces and retain audit logs |
| **CloudMonitor/ARMS** | CPU, memory, availability, latency | Detect business impact and performance changes after patching |
| **ACK/ACR** | Node, image, container, and cluster posture | Inspect host/container layers per edition |

During an incident, compile a **UTC-standardized timeline**: alert timestamps, servers/accounts, logs/traces, scans, patches/reboots, agent status, and API health. Store sensitive data in access-restricted repositories.

## 10. Building Meaningful Posture Metrics

A good **security score** must be supplemented with KPIs reflecting coverage and open risk backlog, especially when Auto Scaling is active.

| KPI | How to Measure | Why It Matters |
| --- | --- | --- |
| **Agent coverage** | Running hosts with Online agent / total in-scope running hosts | Exposes visibility blind spots |
| **Authorized coverage** | Online hosts meeting standard edition/level / total in-scope hosts | Prevents mistaking Online agent for full feature protection |
| **High/Critical unpatched** | Open high-severity findings grouped by exposure/criticality | Tracks prioritized backlog |
| **Mean/median time to remediate** | Time from finding discovery to Verified Fixed | Measures remediation and verification speed |
| **SLA compliance** | Findings closed before deadline / total findings with SLA | Measures execution rather than scan frequency |
| **Baseline compliance** | Passed checks / applicable checks per asset group | Tracks hardening and drift |
| **Agent offline duration** | Total offline time on critical hosts | Protects observability continuity |
| **Alert triage latency** | Time from alert receipt to true/false positive determination | Evaluates on-call responsiveness |
| **Suppression/exception age** | Age and expiration dates of ignores/whitelists | Reduces risk of masking new alerts |
| **Post-patch regression** | Incidents or failed reboots after changes | Balances security with availability |

### 10.1. Example of Coverage Calculation with the Right Denominator

Suppose inventory shows **120 Running ECS instances** in scope: 105 have Online agents, 9 are Offline, and 6 have no agent installed. Among the 105 Online hosts, only **96** have the authorization/level meeting the internal baseline:

```text
agent_coverage = 105 / 120 * 100 = 87.5%
authorized_coverage = 96 / 120 * 100 = 80.0%

critical_visibility_gap = 120 - 105 = 15 hosts
protection_entitlement_gap = 105 - 96 = 9 hosts
```

Never report "100% protected" simply because 100% of **hosts already listed as protected** are Online. Reconcile against actual ECS inventory, other accounts, ASGs, and newly launched unsynced hosts.

### 10.2. Minimal Risk Register Schema

```text
finding_id | asset_id | environment | severity | exposure | business_owner
detected_at | remediation_owner | target_due | action_plan | exception_until
current_status | last_verify_at | evidence_link | change_ticket
```

Never store secrets in the risk register. When a single finding affects multiple hosts, track each asset and version separately because remediation status differs per host. Provide views by team/region and surface SLA expiration dates for open findings.

## 11. Cost, Performance, and Scalability

### 11.1. Budgeting Security Center Costs

Costs can arise from **edition subscriptions by asset/capability**, **pay-as-you-go**, add-ons such as CSPM, anti-ransomware, Agentic SOC, vulnerability fixing, log storage, and burst protection. Pricing varies by region/package/term, so do not hardcode a fixed USD/host price in documentation.

Build a cost estimation sheet:

| Input | Example Metric | Impact |
| --- | --- | --- |
| Number of protected hosts | Steady-state ECS + Auto Scaling peak | Authorization/instance billing |
| Host types | Linux/Windows, ECS/container node/other | Feature compatibility and coverage differences |
| Protection level | Requirements for malware/vulnerability/baseline/containers | Choosing suitable edition or PAYG |
| Scan frequency | Quick/full scans, baselines, auto schedules | Agent resources, quotas/add-ons |
| Alert/log volume and retention | Data volume and retention period | Add-on / SLS storage costs |
| Region/network | Host regions and agent endpoints | Network/proxy, residency, and operations |

With hybrid billing, scaling beyond subscription quotas may consume pay-as-you-go capacity under current policies. Set billing alerts, monitor daily usage reports, and update quotas when ASGs change.

### 11.2. Agent and Scan Performance

The agent is typically lightweight in the background, but **full scans, vulnerability discovery, and malware detection** can increase CPU, RAM, and I/O while running. Schedule carefully:

- Run heavy scans on staging first; measure CPU, disk latency, and application p95.
- Stagger batches across critical ECS hosts rather than scanning all simultaneously.
- Check compatibility with third-party antivirus/EDR before installation.
- On smaller ECS instances, reduce heavy scan frequency and schedule off-peak instead of disabling the agent entirely.
- When an agent impacts performance, use **Agent Troubleshooting** and relevant logs and file an incident/ticket; do not kill agent processes arbitrarily without guidance.

## 12. Common Issues and Troubleshooting Runbooks

| Symptom | Common Causes | How to Check |
| --- | --- | --- |
| ECS missing from Asset Center | Wrong region/asset area, not yet synced, different account | Select Chinese Mainland/Outside, sync and reconcile against ECS |
| Agent installed but **Offline** | DNS/egress/TLS issue, stopped process, host off, or proxy error | Agent Diagnostics, process, network, heartbeat; do not guess |
| **Unprotected** or **Unauthorized** | Agent paused/missing or insufficient authorization | Check Agent status and Protection level/edition separately |
| Script installation failed | Expired key, unsupported OS, missing root/admin rights, connectivity failure | Regenerate from console, check OS, outbound firewall |
| Cloned ECS image; new host does not report | Duplicate agent ID from imaging after agent registered improperly | Follow official batch-image installation workflow |
| Baseline checks missing | Edition or CSPM not enabled, policy not applied to host | Check entitlement, rule/scope, agent |
| Security Score rises but CVEs remain unpatched | Ignored/whitelisted or weighting changed | Cross-check risk register and verify on host |
| One-click fix not shown | Vulnerability/OS/edition unsupported | Read remediation guidance and perform manual fix |
| Patched but UI still shows Unfixed | Not yet Verified, not rescanned, metadata unsynced | Trigger Verify and confirm OS/app versions |
| Application breaks after SSH/firewall hardening | Blocked legitimate flow or service account | Roll back per change plan, test business flow |
| Mining alert recurs | Persistence, cron job, backdoor, or lateral movement | Inspect process tree, logins, network, and root cause |
| Repeated false positives | Only clicked Ignore on current event | If truly false positive, use a scoped/time-bound rule |
| Notifications not received | Wrong notification item, severity, schedule, recipient, region | Check Notification Settings and contacts |
| Cost spike after scale-out | Host entitlement/burst usage/add-ons | Check protected host count, billing/quotas |

### 12.1. Runbook: Offline Agent on Production ECS

1. Identify **instance ID, region, owner, last Online timestamp, Running state, and host type**.
2. Check Security Center **Agent Troubleshooting/Diagnostics** and last heartbeat time.
3. Verify host health: CPU, disk, system clock, related processes, and recent agent/OS changes.
4. Check outbound path **only to required official endpoints**, DNS, proxy, TLS, and Security Group/NACL if applicable. Never open broad inbound rules to fix an outbound issue.
5. Recover using the **version-matched** agent guidance or reinstall when instructed; do not manually clone or delete the agent folder without a procedure.
6. Confirm **Online + authorization + fresh scan/alert** and record the gap without telemetry.

### 12.2. Runbook: Critical CVE Detected on Public Host

1. Identify asset owner, affected package, version, public exposure, and advisory; verify the CVE actually applies.
2. Assign urgency and remediation deadline by risk, route alert/ticket to owner; assess whether inbound restrictions are needed first.
3. Take snapshot/backup and test on canary. With SLB/ASG, plan traffic draining or instance replacement.
4. Patch in small batches, reboot if required by the patch, and verify Java service health, traffic, and metrics.
5. Run Security Center **Verify** or rescan; close the ticket only when evidence confirms the issue is resolved, recording change ID and results.
6. If unpatchable now, apply compensating controls and a time-bound exception rather than falsely marking Fixed.

### 12.3. Runbook: Anomalous Login Alert

1. Verify username/host/timestamp/source IP and change window; cross-check IAM, VPN/bastion, and SSH/RDP logs.
2. If credential compromise is suspected, follow IR procedures: terminate sessions, rotate keys/passwords, review permissions and access traces with approval.
3. Inspect post-login activity: user creation, sudo, file changes, network connections, cron, AccessKey usage.
4. Assess lateral movement to other ECS instances in the same VPC and enforce required network/identity controls.
5. Collect evidence, fix root cause, monitor alert recurrence, and update playbooks.

## 13. Hands-On Exercise with Acceptance Criteria

**Context:** Provision a Linux ECS in a staging VPC running a simple Java API. Create a Security Group allowing only authorized management sources and required application ports. If ACK is available, compare host security on ECS nodes with container/K8s security features across editions. Never intentionally introduce malware or expose sensitive ports to the Internet in production.

### Part A — Inventory and Agent

1. Inventory ECS instances in one region, recording owner/group/OS/Internet exposure/edition.
2. Check agent status; if absent, use one-click or the official install command on authorized staging hosts.
3. Verify Online status in Asset Center and authorized state; record sync timing.
4. Produce a coverage report with **all Running hosts in scope as the denominator**.

### Part B — Vulnerability and Baseline

1. Enable scans supported by your edition; retrieve a real finding list on staging (if none exist, use sample data **explicitly labeled as simulated**).
2. For each finding, analyze CVE/rule, exposure, business risk, owner, and recommendation.
3. Choose one **safe-to-test configuration issue in staging**, such as overly broad log file permissions, an unused test account, or an outdated package.
4. Take a snapshot/backup, remediate via a change plan, test the application, and run Verify/rescan.
5. Archive before/after evidence and report results, even if auto-fix is unsupported.

### Part C — Alert Scenario

1. Inspect an **authorized real alert** or simulated anomalous login alert, documenting time/asset/user/source IP and risk level.
2. Determine true positive vs. false positive using logs and change schedules; do not invoke quarantine/kill process actions outside approved environments.
3. Write a containment/eradication/verification playbook, explaining when to use Ignore vs. Whitelist.

### Part D — Operations and Reporting

1. Calculate coverage, open Critical/High counts, baseline compliance, and scan duration.
2. Design a scan schedule tailored to ECS CPU/I/O and maintenance windows.
3. Configure Critical/High notification recipients and test via the console test feature if supported.
4. Estimate costs for current ECS count and ASG growth; identify unused add-ons.
5. Review network configuration and RAM accounts alongside Security Center to document gaps outside agent visibility.

**Acceptance criteria:** valid host inventory and coverage; proof of at least one staging ECS with an Online agent and proper authorization; clear distinction between vulnerability, baseline, and CSPM; remediation ticket with backup/test/Verify; evidence-based alert explanation; analysis of offline-agent and whitelist risks; and a plan to maintain security posture as ECS scales or replaces hosts.

If you do not have an Alibaba Cloud account or licensed features, complete the **modeling/risk register and simulated data portions**; never report having run scans or fixes in Security Center without actual console outputs.

## 14. Review Questions and Extended Scenarios

1. Why are 100 ECS instances appearing in Asset Center insufficient to conclude 100% protection?
2. If an agent is Online but the server only has Basic/Unprotected entitlement, what vulnerabilities or threats might be missed?
3. How should a Critical CVE on a private host be prioritized compared to a High CVE with a public exploit on a public API?
4. Why are snapshots, staging tests, and post-fix Verification required even when using one-click fix?
5. What is the difference between **Baseline Risk Check** (OS/middleware) and **CSPM cloud product configuration**?
6. When an alert is Ignored, has malware been removed? What are the consequences of overly broad whitelisting?
7. How can you verify that security posture actually improved when the Security Score rises?
8. How does Auto Scaling from 20 to 80 ECS instances affect agent coverage, authorization, and cost?
9. When a crypto miner is detected on a host, what evidence must be preserved before deciding to isolate?
10. How should Security Center checks be combined with RAM, VPC, CloudMonitor, SLS, and backups to eliminate blind spots?

## Official References

- [Security Center — Features](https://www.alibabacloud.com/help/en/security-center/functions-and-features) — comparing editions, agent, host/container security, baseline, and CSPM.
- [Security Center — Security posture overview](https://www.alibabacloud.com/help/en/security-center/user-guide/security-overview) — Security Score and risk trends.
- [Security Center — Manage servers](https://www.alibabacloud.com/help/en/security-center/manage-servers) — Asset Center, asset groups, agent/protection status.
- [Security Center — Install the agent](https://www.alibabacloud.com/help/en/security-center/install-the-security-center-agent) — one-click, general installation, custom images, troubleshooting.
- [Security Center — Supported systems](https://www.alibabacloud.com/help/en/security-center/overview-of-the-security-center-agent) — supported OS/kernels and plugins.
- [Security Center — Manage vulnerabilities](https://www.alibabacloud.com/help/en/security-center/user-guide/view-and-handle-vulnerabilities) — detection, fixing, verification, and exporting lists.
- [Security Center — Baseline risk check](https://www.alibabacloud.com/help/en/security-center/user-guide/baseline-check) — check items, policies, and feature tiers.
- [Security Center — CSPM overview](https://www.alibabacloud.com/help/en/security-center/user-guide/cspm) — cloud product configuration, baselines, and attack paths.
- [Security Center — Analyze and handle alerts](https://www.alibabacloud.com/help/en/security-center/user-guide/view-and-handle-alert-events) — triage, Ignore/Whitelist, and handling.
- [Security Center — Notification settings](https://www.alibabacloud.com/help/en/security-center/use-the-notification-feature) — receiving alerts by type, severity, and channel.
- [Security Center — Billing description](https://www.alibabacloud.com/help/en/security-center/billing-overview) — subscription, pay-as-you-go, and add-ons.
- [ECS — Enable host security](https://www.alibabacloud.com/help/en/ecs/user-guide/enable-host-security) — enabling ECS host protection.

*Compiled with Alibaba Cloud sources verified as of **2026-11-29**. Before practicing in production, verify current console versions, regions, editions, server types, pricing, and corresponding checks. This documentation drafting step does not replace subsequent academic/Content QA review.*
