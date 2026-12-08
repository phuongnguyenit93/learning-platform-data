# Bastionhost and Administrative Session Access Control on Alibaba Cloud

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the role of **Alibaba Cloud Bastionhost** in protecting infrastructure and applications, and distinguish Bastionhost from a self-managed jump host.
2. Design an administrative access path to Elastic Compute Service (ECS) through a centralized control point combining VPC, security groups, named identities, and multi-factor authentication.
3. Configure in the proper sequence: add assets and asset accounts, create or import users, grant asset/account permissions, attach control policies, and test access sessions.
4. Apply access approvals, command and protocol restrictions, real-time session monitoring, anomalous session termination, and audit evidence retrieval.
5. Recognize the limits of session auditing, access paths that can bypass Bastionhost, and how to verify the effectiveness of the architecture.

## 1. Why Is Bastionhost Needed?

In an Alibaba Cloud environment, operations teams often need to log into dozens or hundreds of ECS instances to update applications, troubleshoot errors, adjust configurations, and handle incidents. The simple initial approach—opening SSH (typically port 22) or RDP (typically port 3389) to individual engineers' IP addresses—creates several problems:

- **Large attack surface:** many servers directly accept administrative connections; if credentials leak, attackers gain direct entry points.
- **Hard-to-revoke access:** shared passwords or SSH keys often persist after personnel change roles.
- **Lack of accountability:** OS logs record accounts like `root` or `Administrator`, without necessarily proving which engineer executed a command.
- **Lack of per-session control:** hard to require approval before accessing production hosts, review session activity, or terminate a dangerous session immediately.
- **Fragmented auditing:** logs from every host must be collected, normalized, and protected separately.

**Alibaba Cloud Bastionhost** is a SaaS operations management and security auditing service purchased, activated, and managed separately. It centralizes operator identification, asset-level authorization, operation policy enforcement, and session recording. It does not automatically replace security groups or OS-level protections.

Consider three control questions Bastionhost helps answer:

| Control Question | Corresponding Mechanism |
| --- | --- |
| Who is requesting access? | Bastionhost user, linked identity source, multi-factor authentication |
| Where can they connect, with which account, and what can they do? | Asset/asset-account authorization, per-user and per-asset policies, approvals |
| What did they do during a specific session? | Access logs, command logs, session video for supported protocols, real-time monitoring |

> Bastionhost only audits activity that **passes through** it. If an engineer can still SSH/RDP directly to ECS over another network path, that activity bypasses Bastionhost controls. Therefore, network design and access workflows are inseparable.

## 2. Architecture Model and Trust Boundaries

~~~mermaid
flowchart LR
    U["Operations engineer<br/>or contractor"] --> N["Allowed source network<br/>VPN / corporate net / static IP"]
    N --> B["Alibaba Cloud Bastionhost<br/>Auth · AuthZ · Policies<br/>Proxy · Auditing"]
    I["RAM / Local / AD-LDAP / IDaaS<br/>and appropriate MFA"] -. "Identity verification" .-> B
    B -->|SSH / RDP / supported protocols| E["ECS in VPC<br/>OS accounts"]
    B -->|If supported by edition| D["Databases / other assets"]
    B --> A["Session and operation data"]
    A --> L["Simple Log Service<br/>Configured storage/query"]
    A --> O["OSS<br/>Configured session recording export"]
    C["ActionTrail"] -. "API/console audit logs<br/>on Alibaba Cloud resources" .-> L
~~~

Key boundaries:

1. **Network layer:** engineers reach the Bastionhost O&M portal only via permitted networks. ECS accepts SSH/RDP only from the Bastionhost source address defined in network policies.
2. **Identity layer:** each person signs into Bastionhost with an individual identity and does not necessarily need to know the ECS OS password.
3. **Authorization layer:** Bastionhost evaluates whether the user has permission for a *specific asset* and a *specific asset account*; additional policies may require approval or restrict actions.
4. **Session and audit layer:** connections traverse Bastionhost to generate access evidence, live visibility, and response capability.

**Do not conflate three distinct permission types:**

- **RAM (Resource Access Management):** governs who can act on Alibaba Cloud resources and APIs, including console access to manage Bastionhost.
- **Operational permissions inside Bastionhost:** govern which ECS instances, databases, or applications a user may open a session to, and using which asset account.
- **Permissions inside the asset:** Linux/Windows/database privileges after connecting—such as Linux `sudo` or DBA privileges. Bastionhost does not turn a high-privilege OS account into a low-privilege account.

For example, an employee with RAM permissions to view Bastionhost metadata cannot automatically SSH into every ECS; someone granted Bastionhost access to a `linux-readonly` account does not gain permission to edit system files.

### How Does Bastionhost Differ from a Self-Managed Jump Host?

| Criterion | Self-Managed Jump Host on ECS | Alibaba Cloud Bastionhost |
| --- | --- | --- |
| Primary role | Bastion VM for SSH/RDP | Centralized O&M access management and auditing service |
| Platform operations | Internal team patches, backs up, and monitors the jump VM | Vendor manages the SaaS platform; customer still manages config, permissions, and connectivity |
| User/asset/account authorization | Must manually integrate IAM, SSH/PAM, or other tools | Built-in model for users, assets, asset accounts, and policies |
| Recording, live monitoring, approvals | Requires deploying additional tooling | Built-in depending on protocol and Bastionhost edition |
| Risks to manage | Jump host compromise, ops burden, logs, availability | Misconfigured permissions/policies/network, bypass paths, audit retention, service dependency |

Choose Bastionhost based on actual asset counts, concurrent sessions, protocols, storage needs, audit requirements, and service edition. Features such as web O&M, database auditing, or hybrid-cloud management may differ across **Basic**, **Enterprise Dual-Engine**, and other editions. Check the edition feature matrix at deployment time rather than assuming every plan includes every feature.

## 3. Designing Administrative Access Control

### 3.1. Network: Leave No Bypass Paths

Suppose two ECS instances share a VPC:

- **ecs-web-prod** running Linux, managed via SSH.
- **ecs-admin-win** running Windows, managed via RDP.

Sample configuration principles:

| Component | Allowed Connections | Connections to Eliminate |
| --- | --- | --- |
| Engineer workstation | To Bastionhost over private network or IP-restricted public O&M portal | Direct SSH/RDP to ECS public IPs |
| Bastionhost | To ECS private IP and management port per required rules | To out-of-scope assets |
| Security group of ecs-web-prod | TCP/22 from verified Bastionhost source address | TCP/22 from `0.0.0.0/0` or entire office network for convenience |
| Security group of ecs-admin-win | TCP/3389 from verified Bastionhost source address | TCP/3389 from the Internet |
| Bastionhost access portal | Approved O&M sources and protocols only | Unrestricted exposure to the Internet |

Some **Bastionhost connection ports** differ from **ECS service ports**. For example, Alibaba Cloud documentation notes default Bastionhost O&M ports of 60022 for SSH and 63389 for RDP in relevant configurations. Do not substitute those ports for TCP/22 or TCP/3389 when writing target server rules. Verify the actual instance ports, login mode, and **egress IP** in the console before altering security groups.

In multi-VPC, cross-account, or hybrid on-premises environments, verify connectivity paths, routing, ACLs, network links, and edition support. Placing Bastionhost in the same region as ECS is standard for private access, but does not automatically guarantee connectivity across all VPCs or accounts.

**Deployment note:** right after instance creation, O&M portal access via Internet or private network may be disabled; enable the required access path and configure IP allowlists. Permit traffic at both ends: operator to Bastionhost and Bastionhost to ECS. Block direct access only after testing the Bastionhost path and establishing an approved emergency break-glass plan.

### 3.2. Identity: One Traceable Account per Person

Alibaba Cloud Bastionhost supports local users or connecting supported identity sources such as RAM, AD/LDAP, or IDaaS depending on environment and edition.

- Create or import **individual identities**; avoid shared operator accounts.
- Enforce **MFA/2FA**: configure MFA in RAM for RAM users; local and AD/LDAP users use Bastionhost-supported two-factor methods such as OTP, email, SMS, or integrated authentication.
- Separate **configuration administrator**, **operator**, and **auditor** roles. Auditors need to read evidence, monitor sessions, and potentially terminate sessions per assigned permissions, without necessarily modifying all authorizations.
- Establish offboarding procedures for role changes or departures: revoke Bastionhost permissions, disable the identity at source, and rotate asset credentials as needed.

MFA protects portal login; it does not replace restricting high-privilege OS accounts or closing direct network paths.

### 3.3. Assets and Asset Accounts Are Two Distinct Objects

An **asset** is a host, database, or application registered in Bastionhost. An **asset account** is the credential used to sign into that asset: Linux, Windows, or database accounts. Both must be authorized together.

Example:

| Asset | Asset Account | Who Can Use It | Purpose |
| --- | --- | --- | --- |
| ecs-web-prod | deploy | Release team | Controlled release deployment |
| ecs-web-prod | ops-readonly | On-call team | Inspect logs and host status |
| ecs-web-prod | root / privileged sudo account | Senior admins with approval | Exceptional incident handling |
| ecs-admin-win | win-support | Windows support team | RDP operations |

Asset groups and user groups simplify scale management, while preserving **least privilege per role**. Check password/key management and rotation support by edition; do not assume every account or OS supports automatic password rotation.

### 3.4. Permission Matrix and Grant Timing

An initial permission matrix:

| Role | Asset | Asset Account | Protocol | Conditions |
| --- | --- | --- | --- | --- |
| On-call | ecs-web-prod | ops-readonly | SSH | MFA; approved source access |
| Release engineer | ecs-web-prod | deploy | SSH/SFTP when needed | Restricted to release and file-transfer window |
| Windows support | ecs-admin-win | win-support | RDP | Authorized on both asset and account |
| Incident commander | ecs-web-prod | privileged account | SSH | Requires approval, reason, and session recording |
| Auditor | No remediation session permissions | — | — | View reports, logs, and live monitoring per role |

This matrix is the target design; each row must be translated into **asset/account authorizations** and **control policies** in the console. When a shift or contract ends, revoke permissions in tooling rather than only updating paper procedures.

## 4. Deploying Bastionhost on Alibaba Cloud

The workflow below uses Linux/Windows ECS instances in a VPC as an example. Navigation labels may vary across console versions.

### Step 1: Scope and Select Instance Configuration

Determine region, VPC, vSwitch, asset count, concurrent sessions, protocols, operators, and evidence retention duration. Check the feature matrix to decide between Basic and higher editions if capabilities like database O&M or web O&M are needed. Budget for instance cost, recording storage, bandwidth, and related log storage services.

Purchase and activate Bastionhost, and complete initialization per prompts. When requested, grant necessary service-linked roles following least privilege. Ensure administrators hold appropriate RAM permissions to manage Bastionhost.

### Step 2: Open Valid Access to the O&M Portal

In the instance's network settings:

1. Prefer private-network O&M access when engineers have private connectivity; if using the Internet, restrict the allowlist to fixed public source IPv4 addresses.
2. Enable required O&M access methods and configure allowlists. Confirm the exact O&M address from **Overview / Instance Information** instead of guessing domains or IPs.
3. Identify Bastionhost's egress IP toward ECS and configure relevant security groups / VPC ACLs to allow management traffic.
4. Test from an engineer's machine that O&M portal access succeeds, while access from an unlisted source fails.

**Critical check:** Bastionhost has both a service management console and an asset O&M portal. Do not confuse Alibaba Cloud console sign-in permissions with O&M session permissions.

### Step 3: Add Assets and Connection Accounts

In asset management:

1. Sync or import target ECS instances; for other asset types, use the edition-supported import method.
2. Register the accounts used to SSH/RDP into each ECS, selecting supported credential types.
3. Verify Bastionhost reaches each ECS private IP/port; if not, troubleshoot VPC, routes, IP, security groups, `sshd`/RDP service, and credentials.
4. Group assets by **dev / staging / prod** or by application to streamline authorization and reviews.

Never put real credentials into lesson examples, scripts, or tickets.

### Step 4: Import Users and Configure Authentication

Create Bastionhost users or import from RAM / supported identity sources. Enable MFA appropriately per identity type; test login at least once with a test account, including entering an invalid code or missing the second factor.

Note: Alibaba Cloud documentation specifies that **RAM user** MFA is configured on the RAM side, while global two-factor authentication settings in Bastionhost apply to other user types via their respective mechanisms.

### Step 5: Grant Exact Asset and Account Permissions

Go to the authorization section and assign users/groups to specific assets and permitted asset accounts—for instance, granting on-call access only to `ops-readonly` on `ecs-web-prod`.

Test two cases:

- On-call user opens a session to an authorized asset/account: succeeds when network and MFA requirements are met.
- On-call user attempts to use an unauthorized privileged account: option is hidden or rejected per UI/access flow.

Avoid granting permissions across all assets when duties only require a subset of servers.

### Step 6: Create and **Attach** Control Policies

Go to **Control Policies** and create policies matching requirements:

- Restrict source IP addresses permitted to operate.
- Restrict protocols, upload/download, clipboard, or drive mapping per protocol and edition capabilities.
- For Linux SSH, configure command allowlists/denylists or require approval for sensitive commands.
- Enable pre-login O&M approval and require justification if required by operations.
- Configure session/token duration limits when appropriate.

**Creating a policy does not activate it.** You must attach it to both target **users** and target **assets/accounts** in scope. After updating a policy, operators may need to start a fresh session to the asset for changes to take effect. Check policy priority order when multiple policies overlap; never assume multiple policies simply stack additively.

### Step 7: Run an O&M Session and Inspect Audits

The operator connects via the O&M portal, client, or edition-supported interface, selects an authorized asset, and opens a session.

Administrators or auditors can use **O&M Audit** to:

- Review completed sessions: user, asset, start/end times, protocol, and supported evidence.
- Monitor active sessions; live viewing and session termination capabilities vary by protocol.
- Inspect captured operation/command logs, approvals, and operational reports.
- Export or archive evidence according to organizational retention policies.

### Step 8: Block Bypass Paths and Sign Off

Once the Bastionhost path is verified, update security groups so only Bastionhost sources can reach ECS management ports. Re-test from an engineer's machine: **access via Bastionhost succeeds; direct SSH/RDP fails**.

This is a critical acceptance criterion. If operators can still connect straight to ECS, the design does not guarantee all sessions are audited by Bastionhost.

## 5. Real-Time Session Control

A typical operational session lifecycle:

~~~mermaid
sequenceDiagram
    actor U as Operator
    participant B as Bastionhost
    participant A as Approval mechanism
    participant E as Target ECS
    participant L as Audit system
    U->>B: Sign in + additional verification
    B->>B: Check asset/account permissions and control policies
    alt Approval required
        B->>A: Submit request with reason
        A-->>B: Approve or reject
    end
    alt Permitted
        B->>E: Establish admin session over permitted protocol
        U->>B: Perform actions in session
        B->>B: Enforce command/channel policies
        B->>L: Write supported monitoring/audit data
        opt Risky behavior detected
            A->>B: Request session termination
            B-->>E: Terminate supported session
        end
        B-->>L: Finalize record when session ends
    else Denied
        B-->>U: Deny session start
    end
~~~

### 5.1. Pre-Connection Controls

O&M access approval validates requester, asset, reason, and necessity. Where supported, organizations can pair O&M token or session time limits with on-call shift grants.

A sound approval ticket should record: requester, target asset, target account, purpose, expected duration, and accountable approver. Never rubber-stamp production access requests.

### 5.2. Command Control in SSH Sessions

Command policies for Linux hosts can include:

| Approach | When to Use | Risks to Verify |
| --- | --- | --- |
| Denylist (blacklist) | Many legitimate commands; block specific high-risk commands | Equivalent syntax, scripts, or alternate channels may require extra rules |
| Allowlist (whitelist) | Account only performs a narrow set of tasks | Can disrupt legitimate work if too restrictive |
| Command approval | Sensitive commands needing contextual review | Requires on-call approvers and emergency procedures |

Example policy for an on-call team: permit controlled read-only commands; require approval for service restarts or changes; restrict high-privilege shells at the OS level.

**Security boundary:** command filtering cannot replace Unix/Windows permissions. Users with unrestricted `sudo`, scripts, compilers, or alternate execution channels can construct actions difficult to match with command patterns. Combine OS permissions, account separation, session policies, monitoring, and practical testing.

### 5.3. Protocol and File Transfer Controls

For SSH/SFTP/RDP, organizations may restrict uploads/downloads, clipboard, or drive redirection. Support depends on protocol and edition. Do not assume enabling session video recording captures the exact **contents** of every transferred file.

For database O&M, check edition support and SQL auditing mechanisms. Do not assume database sessions produce video recordings like SSH/RDP.

### 5.4. Terminating Sessions

When an auditor detects suspicious activity, **Real-Time Monitoring** lets them observe active sessions and block/terminate supported protocols. Bastionhost documentation states live monitoring for SSH/RDP and session blocking for SSH/RDP/SFTP within respective feature scopes.

Terminating a session provides fast containment, but follow-up incident response is still required: investigate logs, revoke permissions or credentials, review host changes, and check for activity over alternate access paths.

## 6. Auditing, Storage, and Traceability

An effective audit design answers: **who** connected, **where**, **when**, **over which protocol**, **what actions were taken**, and **where the evidence is stored**.

| Evidence Source | Answers | Limits / Notes |
| --- | --- | --- |
| Bastionhost session audit | Asset O&M sessions: user, target, timestamps, session data | Covers only sessions traversing Bastionhost and supported protocols |
| Bastionhost command/operation logs | Operations captured by Bastionhost | Depends on shell, protocol, configuration, and capture mechanism |
| Bastionhost real-time monitoring | Who is currently active; should session be terminated? | Live viewing/blocking depends on protocol |
| ActionTrail | Console/API/SDK actions on Alibaba Cloud resources | Does not replace command logs inside SSH sessions |
| ECS/Linux/Windows logs | OS logins, service changes, host activity | Must be protected, time-synced, and collected separately |
| Simple Log Service (SLS) / OSS | Querying, storing, or exporting certain logs/recordings as configured | Requires retention policies, access control, budgeting, and data protection |

Per Alibaba Cloud documentation updated mid-2026:

- **Text command logs** and certain **operation logs** have a default retention of **180 days**.
- **SSH/RDP session videos** depend on Bastionhost storage rules and can be exported to OSS per product capability.
- Certain audit logs can be configured to store in **Simple Log Service** for long-term querying and analysis.
- Session auditing has protocol limits; **video is not available by default for every session**, especially database access.

These figures describe documented product behavior, not a guarantee that all records persist unconditionally for 180 days. Verify edition, available storage capacity, retention settings, export permissions, and internal compliance requirements at deployment time.

To strengthen evidence integrity:

1. Synchronize clocks across servers, Bastionhost, and log analysis systems via supported mechanisms.
2. Restrict who can delete or export audit logs, and log audit-administration activities.
3. Set retention per data classification; consider SLS/OSS with read controls, encryption, lifecycle rules, and tamper protection per policy.
4. Establish cross-referencing across Bastionhost user ID, session ID, asset address, change ticket, and ActionTrail events.
5. Periodically drill retrieving a sample session end-to-end from approval through session close to verify evidence completeness.

## 7. Hands-On Exercise: Restricting SSH to a Simulated Production ECS

**Environment:** a lab VPC, a test Linux ECS, a Bastionhost supporting SSH O&M, and two separate users: **operator-lab** and **auditor-lab**. All addresses, account names, and IPs below are illustrative; operate only in authorized environments.

### Business Requirements

- `operator-lab` accesses ECS using a low-privilege account.
- `operator-lab` authenticates with an appropriate MFA mechanism.
- `operator-lab` cannot SSH directly from a personal workstation.
- `auditor-lab` views audit data but cannot open SSH sessions to modify servers.
- A harmless command used to test a deny policy must be blocked, with the operator seeing the denial.

### Steps

1. Activate Bastionhost in the lab's region/VPC; verify the O&M portal address and IP allowlist work.
2. Add the lab ECS to assets; register a least-privilege host account; test connectivity from Bastionhost to ECS.
3. Create the two users, separating operator and auditor roles; configure second-factor authentication.
4. Grant `operator-lab` permission only to the target ECS and host account. Do not grant asset session permission to `auditor-lab`.
5. Create a lab-specific control policy: restrict source IP, limit protocol to SSH, and add `uname -a` to the denylist for verification. Attach the policy to **both the target user and asset**.
6. Sign in as `operator-lab`, open an SSH session through Bastionhost, and run read-only commands:

~~~bash
whoami
hostname
date -Is
id
~~~

7. Attempt the blocked command and record the control outcome:

~~~bash
uname -a
~~~

8. Sign in as `auditor-lab` to inspect session logs and (if supported) command records. Close the session and re-check the finalized record.
9. Update the security group to remove direct SSH from the tester's IP; verify Bastionhost access still works.
10. Clean up the test policy, lab users, and lab assets or restore approved configuration; verify no temporary permissions remain.

**Expected results:** `operator-lab` reaches only the authorized ECS through Bastionhost; read-only commands succeed, the blocked test command is denied, `auditor-lab` retrieves session evidence, and direct SSH is blocked by the security group.

**Troubleshooting unexpected results:** verify policy priority order, whether the policy is attached to both user and asset, whether a fresh session is needed to pick up changes, whether the host shell supports command auditing, and finally network and account layers.

## 8. Real-World Operational Patterns

### Scenario A: Contractor Needs to Fix a Production Bug

A contractor needs SSH access to one ECS for two hours. Administrators provision an individual identity, restrict IP and enforce MFA, grant permission to the exact asset/account, require pre-session approval, link a ticket, and retain session evidence. Afterward, permissions are revoked, the identity is disabled if the contract ended, and checks confirm no stray SSH keys or alternate accounts exist outside Bastionhost.

### Scenario B: Account Shows Signs of Risky Commands

An operator is working on Linux production via Bastionhost; disruptive commands require approval. Approvers reject requests lacking a valid change ticket. If the session continues showing anomalous behavior, an auditor observes live via real-time monitoring and terminates the session using supported controls; then preserves evidence, temporarily revokes permissions, and investigates across ECS/SLS/ActionTrail.

### Scenario C: Emergency Recovery When Bastionhost Is Unavailable

Organizations should maintain a pre-approved **break-glass** procedure specifying authorized personnel, activation criteria, controlled emergency path opening, independent host/network logging, and closure timing. This procedure must be rehearsed. Never leave a broad emergency exception open permanently as a routine Bastionhost bypass.

## 9. Common Issues and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Cannot open O&M portal | Access method disabled; IP outside allowlist; missing route | Public/private setting, source list, actual portal address, and network path |
| Logged into Bastionhost but ECS missing | Asset not imported or missing asset/account permissions | Assets, groups, user-to-asset/account bindings |
| ECS visible but SSH/RDP fails | Security group, route, target service, or host credentials | Bastionhost egress IP, target ports 22/3389, VPC, `sshd`/RDP, credentials |
| Policy enabled yet command still runs | Policy attached on only one side, policy priority, stale session, matching rule | User/asset attachment, priority, re-login, command matching syntax |
| Expected video or command data missing | Unsupported protocol/edition; retention; incompatible shell | Session type, storage rules, SSH/RDP recording support, bash/zsh/ksh/dash shell, and log data |
| Direct SSH activity missing from audit | User bypassed via another path | Audit security groups, public IPs, VPN, NAT, lateral paths, OS accounts, and host logs |
| Risk of lockout while tightening policies | Blocked all SSH/SFTP channels or altered network before testing | Test in lab group, roll out in batches, ensure approved recovery path |

One technical limitation to remember: Bastionhost documentation notes SSH session auditing support for shells such as `bash`, `zsh`, `ksh`, and `dash`; other shells may not be fully compatible. Furthermore, command monitoring does not mean actions inside every sub-program, script, or encrypted tunnel are completely decoded.

## 10. Acceptance Criteria and Sustainable Operations

For critical ECS groups, use this checklist during periodic reviews:

- [ ] Inventory exists of managed assets, owners, protocols, and target accounts.
- [ ] Every engineer/contractor uses an individual identity; MFA is configured per identity source.
- [ ] Asset and account permissions match roles, with approval and revocation workflows.
- [ ] Control policies are attached to both users and assets and tested with allow and deny cases.
- [ ] Security groups and networks block direct SSH/RDP outside approved paths.
- [ ] Sessions, operators, assets, timestamps, and supporting evidence can be queried.
- [ ] Live monitoring / session termination has been tested for active protocols, with clear authorization.
- [ ] Log/video storage, backup/export meet retention requirements and have been restore-tested.
- [ ] Bastionhost outage handling exists, with emergency exceptions controlled, logged, and revoked.
- [ ] Periodically reconcile users/assets/sessions against tickets, IAM/RAM, and OS logs to detect bypasses.

### Self-Check Questions

1. Why is importing an ECS into Bastionhost insufficient to guarantee all SSH sessions to that ECS are audited?
2. An engineer signs into the O&M portal successfully but sees no production servers. Which permission layers must be checked?
3. What is the difference between RAM permissions managing Alibaba Cloud resources and Bastionhost permissions opening a session to a Linux account?
4. Why should you not assume all database sessions have video recordings or all Linux commands are completely audited?
5. If a control policy is created yet a test command still runs, what must be checked before concluding the feature is broken?

**Answer hints:** (1) Network traffic must be forced through Bastionhost and direct paths closed. (2) Asset imported, asset account defined, user permission on asset/account, control policies, and network. (3) RAM governs cloud resources/APIs; Bastionhost grants operational access to assets/accounts; the host also enforces OS permissions. (4) Audit capabilities depend on protocol, edition, shell, and data type. (5) Check two-sided policy attachment, priority, matching rules, and starting a new session.

## References

The resources below belong to the **Alibaba Cloud Documentation Center** and are used to verify product behavior. UI, editions, features, and limits may change; always verify documentation matching your deployed instance.

1. [What is Bastionhost?](https://www.alibabacloud.com/help/en/bh/bastionhost/product-overview/product-introduction) — concepts and purpose.
2. [Administrator Quick Start](https://www.alibabacloud.com/help/en/bh/bastionhost/getting-started/administrator-quick-start) — importing assets, users, permissions, accessing the O&M portal, and auditing.
3. [O&M overview](https://www.alibabacloud.com/help/en/bh/bastionhost/user-guide/o-and-m-overview) — access methods and protocol support.
4. [Feature comparison by edition](https://www.alibabacloud.com/help/en/bh/bastionhost/product-overview/functions-and-features) — feature differences across editions.
5. [Bastionhost network configuration](https://www.alibabacloud.com/help/en/bh/bastionhost/user-guide/configure-a-bastion-host) — allowlists, security groups, ports, egress IPs.
6. [Enable two-factor authentication](https://www.alibabacloud.com/help/en/bh/bastionhost/user-guide/enable-two-factor-authentication) — MFA and RAM distinction.
7. [Configure a control policy](https://www.alibabacloud.com/help/en/bh/bastionhost/user-guide/create-a-control-policy) — command rules, protocols, source access, and approvals.
8. [O&M auditing](https://www.alibabacloud.com/help/en/bh/bastionhost/user-guide/o-and-m-auditing/) — auditing, session monitoring, and retention.
9. [Limits](https://www.alibabacloud.com/help/en/bh/bastionhost/product-overview/before-you-begin) — limits and auditing caveats.
10. [Services that work with Bastionhost](https://www.alibabacloud.com/help/en/bh/bastionhost/product-overview/services-that-work-with-bastionhost) — integration with SLS, ActionTrail, and RAM.
