# PAM vs. Standard IAM

## 1. Properly Understanding the Relationship Between IAM and PAM

Identity and Access Management (IAM) is the set of policies, processes, and technical mechanisms used to manage identities and access permissions to resources. IAM answers the questions: who is the principal, which resources may they access, what may they do, under what conditions, and how is that access revoked?

Privileged Access Management (PAM) focuses on the privileged portion of access: permissions that can administer systems, alter protective mechanisms, retrieve secrets, or significantly impact organizational data and operations. Examples include server administration, database administration, changing cloud policies, reading secret stores, or modifying identity system configurations.

**PAM is a specialized part of the IAM landscape, while often deployed as separate workflows and components.** IAM is not only for regular users; it also manages administrative identities and can provide several privileged controls. PAM adds control levels tailored to the risk of privileged access paths.

In this lesson, "standard IAM" refers to common IAM workflows such as account lifecycle management, single sign-on, multi-factor authentication, and application access provisioning. This phrase does not mean IAM only handles logins or cannot manage granular permissions.

A practical distinction:

- IAM manages an employee's permissions to access a customer service application and revokes access when they transfer departments.
- PAM controls how an administrator receives permission to modify a customer database configuration, how long they use that permission, and what evidence is left behind.
- Both layers participate if the administrator must use a corporate identity, satisfy authentication policies, and receive temporary permissions for a defined task.

The goal is not to pit two systems against each other. The goal is to manage identities, granted permissions, and how powerful permissions are used across administrative accounts, service accounts, and sensitive infrastructure.

## 2. Concepts to Separate

### 2.1. Identity, Account, and Credential

An **identity** represents a principal such as an employee, contractor, application, or workload. An **account** is the representation of an identity on a specific system. One person may have a daily work account and a separate administrative account.

A **credential** is the means or proof used to authenticate, such as a password, private key, certificate, or token. Credentials are not synonymous with permissions: effective permissions depend on the account, roles, policies, and context enforced by the target system.

An account using a credential stored in a vault can still be granted overly broad permissions. Conversely, a workload receiving a short-lived token can still cause severe damage while the token is valid if its permission scope is too broad.

### 2.2. Authentication, Authorization, and Control Enforcement

- **Authentication:** verifying whether the principal is truly the claimed identity.
- **Authorization:** deciding whether the principal is allowed to perform a specific action on a specific resource.
- **Control enforcement:** the target system or intermediary component actually allowing, restricting, or denying the action.
- **Recording and accountability:** linking granted permissions to actual activity for investigation and auditing.

SSO and MFA support authentication, but a successful sign-in does not automatically authorize administering every server. Similarly, approving a request on a PAM portal is meaningful only when permissions on the target system or access path are configured accordingly.

### 2.3. Sensitive Access vs. Privileged Access

Privileged permissions are identified by impact capability, not solely by account names like `admin` or `root`. An account can become a privileged control point if it can:

- Create new accounts or grant permissions to itself and others.
- Disable logging, modify security policies, or alter infrastructure configurations.
- Read secrets enabling access to other systems.
- Execute code, deploy releases, or control pipelines that hold privileges in production.
- Back up, restore, or export data on a scale far exceeding routine tasks.

However, not all sensitive data requires a PAM access path. HR staff reading records under a business role still require IAM and strict data controls; whether that flow enters PAM depends on impact capability, risk model, and organizational architecture.

An account with read-only access to an entire database can still carry very high risk even without configuration edit rights. Therefore, privilege evaluation must examine both the ability to modify systems and the ability to extract data at scale.

## 3. IAM and PAM Comparison Table

| Dimension | IAM in Common Access Flows | PAM in Privileged Flows |
|---|---|---|
| Focus | Managing identities and access across the organization | Controlling powerful permissions and their usage |
| Principals | Employees, partners, customers, applications, workloads | Administrators, operations contractors, privileged services and workloads |
| Typical resources | Business applications, internal portals, APIs, and data | Servers, databases, control planes, secret stores, deployment platforms |
| Lifecycle | Creating, modifying, disabling identities and permissions | Inherits that lifecycle while managing admin permissions, credentials, and access paths |
| Authorization | Roles, groups, attributes, and contextual policies | Narrows resources, actions, duration, and usage conditions for special privileges |
| Authentication | SSO, MFA, identity federation, access policies | Uses underlying identity and may require step-up authentication upon elevation |
| Duration | May be long-lived or temporary per policy | Prioritizes reducing standing privileges, granting just-enough access for the needed duration |
| Credentials | Manages authentication methods and identity federation | Can manage privileged secrets, dynamic issuance, rotation, or access brokering |
| Monitoring | Sign-in events, permission changes, app access | Adds evidence on requests, elevation, credential usage, and privileged sessions when supported |
| Revocation | Disabling identity, removing groups/roles, handling sessions and tokens | Revoking temporary permissions, handling related sessions, tokens, and credentials at enforcement points |
| Control assurance | Who has access and why | Who used strong privileges, where, when, for what task, and with what outcome |

The columns describe typical focus areas, not absolute feature boundaries. An IAM platform may support JIT, session control, or privileged role management; a PAM platform may have its own account store. Protection assessment should rely on actual access paths and enforcement effectiveness rather than product labels alone.

## 4. Why Might PAM Still Be Needed When IAM Already Exists?

### 4.1. Valid Identities Can Still Overuse Permissions

Suppose an engineer has a corporate account, signs in with MFA, and belongs to the database administrators group. These controls identify who signed in and what permissions were granted. They do not yet answer:

- Does the engineer need administrative rights continuously, or only during a maintenance window?
- Does the task require viewing metrics, creating a backup, or actually modifying the entire database?
- Can old credentials be used for direct access to bypass the workflow?
- When the window expires, do open sessions and issued tokens continue working?
- Is there sufficient evidence to correlate actions with the maintenance request?

PAM focuses on clarifying and enforcing these conditions. IAM continues providing the foundational identity, lifecycle, and overarching access policies.

### 4.2. Standing Privileges Increase the Window for Abuse

**Standing privilege** is a permission that exists continuously, even when no task requires it. If an account is compromised or an endpoint is taken over, standing privileges become immediately available capabilities for the attacker.

**JIT — Just-in-Time** aims to grant or activate permissions right when needed, with an explicit expiration. For example, an eligible user requests a maintenance role, receiving permissions valid for only 30 minutes on the designated system.

JIT is not necessarily adding someone to a group and removing them afterward. It can be implemented through temporary roles, short-lived tokens, or a brokered access path. Actual effectiveness depends on the target system's mechanisms.

### 4.3. Shared Admin Accounts Weaken Accountability

Many legacy systems have only a single local administrative account. If an entire team knows the password, logs on the target system show only the shared account name. Identifying who performed the action becomes difficult.

PAM can add personal-identity request workflows, secret checkout logging, or session brokering to link activity back to the requester. However, that linkage can be weakened if multiple people use the shared credential concurrently or if unmanaged login paths exist.

When supported by the system, use individual accounts and controlled delegation mechanisms. If a shared account must remain, address out-of-band access paths, restrict concurrent usage appropriately, and rotate credentials according to policy and technical capability.

## 5. PAM Control Layers Added on Top of an IAM Foundation

### 5.1. Privilege Inventory by Actual Capability

Inventorying is not just listing members of administrative groups. It requires identifying human accounts, service accounts, keys, tokens, roles, and delegation relationships that can lead to powerful privileges.

Each entry should have an owner, purpose, environment, affected resources, authentication method, access path, and review schedule. Indirect privileges must also be checked: someone who can edit a pipeline can affect workloads running with production permissions even without a server admin account.

IAM provides extensive data on identities and groups. PAM inventory activities cross-check that data against local permissions, target system policies, and how credentials are currently used.

### 5.2. Least Privilege and Administrative Task Restriction

**Least privilege** means granting only the permissions required to complete a task within an appropriate scope and timeframe. This is a general IAM principle; PAM applies it deeply to privileged operations.

**JEA — Just Enough Administration** emphasizes restricting administrative capabilities to essential operations. For example, a technician can only view status and restart a named service, rather than receiving an administrative shell for the entire server. Specific implementation depends on the platform and its supported delegation capabilities.

JIT answers "when, and for how long"; JEA answers "to what extent of administration". Full admin rights granted for five minutes can still be overly broad. A very narrow set of operations existing indefinitely still requires review.

Command restrictions must also evaluate parameters, child processes, and escape paths into higher-privilege contexts. Allowing a tool to run with administrative rights does not automatically mean every way of using that tool is safe.

### 5.3. Vaults and Credential Management

A vault provides mechanisms for storing, controlling retrieval of, and logging usage of secrets. Depending on architecture, users may check out a secret for a limited time or access targets through a broker without directly seeing the secret.

Two models must be distinguished:

| Model | How It Works | What to Verify |
|---|---|---|
| Long-lived credentials | Stores secrets for existing accounts, rotated periodically or upon events | Synchronize changes with target systems and consumers; avoid leaving old copies unexpectedly valid |
| Dynamic or short-lived credentials | Issues credentials for a task or workload with defined scope and duration | How target systems enforce scope, expiration, and revocation; whether existing sessions are affected |

For service accounts, changing a password without updating applications can cause outages. Rotation workflows must identify dependencies, update sequences, connectivity checks, and failure handling. When platforms support it, workload identities and short-lived credentials can reduce the need to distribute static secrets.

A vault does not replace authorization policies on the target system. Hiding a password from the user also does not prevent all abuse if the session still allows overly broad operations.

### 5.4. Session Monitoring and Audit Evidence

Depending on the protocol and product, systems may record session start time, requester, target account, resource, commands, or session screen recordings. Never assume every session has a complete recording of every operation.

For example, access via APIs, automation tools, tunnels, or interactive applications may produce different types of evidence. Logs from IAM, PAM, and target systems must be combined, using request IDs or session IDs for correlation alongside proper time synchronization.

Recordings may contain sensitive data, secrets, or business content. Viewing access must be restricted, integrity protected, and retention periods defined per organizational requirements. Session recording does not automatically prove actions are legitimate; policies, correlation, and alert handling remain necessary.

## 6. End-to-End Example: From Application Access to Database Maintenance

### 6.1. Context

A company runs an order management application and a production database. Lan is an operations engineer with daily duties and occasional database maintenance tasks.

For daily tasks, Lan signs in through the company IdP using MFA and receives a role to view application health. IAM manages Lan's identity, work groups, and permission changes when Lan switches roles.

A maintenance request requires Lan to inspect connection configurations and restart the data connection service within a scheduled window. This task does not inherently require reading all customer data or altering database schemas.

### 6.2. IAM and PAM Coordination Flow

```mermaid
sequenceDiagram
    actor Lan as Lan - Operations Engineer
    participant IAM as IAM / IdP
    participant PAM as Privileged Control
    participant Target as Target System
    participant Audit as Evidence Store
    Lan->>IAM: Authenticate with personal identity
    IAM-->>Lan: Authentication result and access context
    Lan->>PAM: Request access for specific task and resource
    PAM->>PAM: Check policy, conditions, and approval if needed
    PAM->>Target: Activate permissions or establish scoped access path
    Lan->>Target: Perform task through allowed path
    Target-->>Audit: Resource activity logs
    PAM-->>Audit: Request, grant, and session evidence if supported
    PAM->>Target: Revoke permissions upon completion or expiration
    PAM->>PAM: Verify revocation outcome and handle errors
```

The diagram illustrates the logical flow; it does not prescribe that every connection must pass through a proxy. One implementation may activate a temporary role directly on the target system, while another brokers the session. The mandatory requirement is that policy is enforced on the actual access path used.

Specific steps:

1. **Identify the requester:** Lan uses an active personal identity; the system evaluates authentication and device conditions per policy.
2. **Define the task:** the request specifies the system, environment, operations, reason, and duration. Being eligible to request does not mean permissions are active yet.
3. **Evaluate before granting:** verify task-permission alignment, separation of duties, and approval if risk level requires it. Standardized tasks meeting conditions may be auto-approved.
4. **Enforce narrow permissions:** permit only viewing required configurations and restarting the designated service. If the platform cannot enforce this granularity, re-evaluate the approach and residual risk.
5. **Record activity:** link the request with the identity, role or credential used, target resource, timestamps, and task outcome.
6. **Terminate permissions:** revoke activated permissions; separately define how issued sessions, tokens, or credentials are handled and verify the result.

### 6.3. An Auditable Access Request Sample

The example below is illustrative data, not product configuration syntax, and cannot enforce controls by itself:

```yaml
request_id: CHG-2026-042
subject: lan.ops
identity_type: human
resource: orders-prod-connection-service
environment: production
requested_actions:
  - view_connection_health
  - restart_connection_service
reason: Apply an approved connection configuration change
requested_duration_minutes: 30
conditions:
  personal_identity_required: true
  additional_authentication_required: true
  approved_change_required: true
evidence:
  - access_decision
  - privilege_activation
  - target_activity
  - revocation_result
```

This sample clarifies the principal, resource, actions, duration, and required evidence. Implementers must still map each action to real permissions on the target system. The `requested_duration_minutes` field only states the request; it does not guarantee a session closes after 30 minutes unless the platform enforces it.

### 6.4. Evidence Sufficient to Connect Events

| Stage | Useful Evidence | Purpose |
|---|---|---|
| Pre-grant | Identity, authentication conditions, request content, policy decision | Explains why this person was granted access |
| Activation | Target role or account, resource, start time, expiration | Identifies the permissions actually opened |
| Usage | Target system logs, session ID, operations or outcomes as supported | Correlates usage with the task |
| Termination | Revocation result, status of related sessions and credentials | Proves permissions no longer persist beyond expected time |

A log stating "revocation request sent" only shows the system initiated the operation. It does not prove the target system successfully revoked access.

## 7. PAM for Service Accounts and Workloads

PAM is not solely for humans opening SSH or admin consoles. Applications, deployment pipelines, and backup tools may hold the strongest permissions in an environment.

For humans, flows can often require MFA or interactive approval. For automated workloads, appropriate machine or workload identity authentication is required; human code-entry steps cannot be copied directly to every run.

Example of a pipeline needing to deploy an application to production:

- IAM manages the workload identity and trust relationships so the pipeline authenticates.
- Permission policies restrict the pipeline to its assigned application and environment; who can edit the pipeline or trust relationship must also be controlled.
- Privileged management mechanisms issue short-lived credentials or roles if supported, avoiding embedding long-lived admin keys in source code.
- Logs link the run, workload identity, issued credentials or roles, and changes at the target environment.
- When the workload is decommissioned or suspected of compromise, related trust relationships, permissions, and credentials must be revoked according to platform capabilities.

Someone permitted to edit a pipeline can indirectly exercise the pipeline's deployment privileges. Inventory and authorization must examine that entire delegation chain rather than inspecting only interactive accounts.

## 8. Revocation, Incidents, and Emergency Access

### 8.1. Disabling an Identity May Not End All Granted Access

When an employee leaves, IAM can disable the account and remove groups. If that person previously held active admin sessions, independent tokens, or private key copies, it is necessary to determine how long each mechanism remains valid and which system can revoke it.

A coordinated workflow must check these layers:

- Source identity and ability to initiate new logins.
- Roles or groups at target systems.
- Active sessions and issued tokens.
- Static credentials the principal knew or may have copied.
- Indirect privileges via service accounts, pipelines, or delegation relationships.

In incident response, locking an account, terminating sessions, revoking tokens, and rotating credentials are distinct actions. Choose actions based on evidence and technical capability; do not treat a single action on the IdP as confirmation that all revocation layers are complete.

### 8.2. Emergency Access Still Needs Identity and Evidence

A workflow wholly dependent on the IdP or PAM gateway may become unusable when those exact components fail. Organizations need an emergency access path—commonly called break-glass—for predefined scenarios.

The emergency path must have minimum scope sufficient to restore operations, credential storage methods, accountable owners, and recording or alerting mechanisms when used. Access capability should be tested under dependency-failure scenarios, followed by activity correlation and credential handling after use.

Do not turn the emergency path into a daily administrative account. Simultaneously, requiring approval through a broken service can render emergency workflows unusable. Architecture must balance recovery capability with appropriate controls and evidence.

## 9. Common Confusions

| Confusion | Accurate Understanding | Design Consequence |
|---|---|---|
| Having SSO and MFA means admin rights are fully controlled | Strong authentication must accompany proper permissions and usage controls | Check permissions on resources, duration, and access paths |
| IAM manages normal users; PAM manages all admins | IAM spans identities and access; PAM specializes in privileges | Clearly define responsibilities and integrate both layers |
| Every admin account needs full permissions | Different administrative tasks require different permission sets | Separate roles by resource and action |
| Having a vault means PAM is complete | Vaults solve part of the credential problem | Add inventory, authorization, enforcement, monitoring, and revocation |
| When permissions expire, all sessions stop | Sessions, tokens, and target permissions have different validity mechanisms | Define and test each layer of access termination |
| Session recording captures every action | Visibility depends on protocol and access path | Combine PAM evidence with target system logs |
| Having approval is secure enough | Approvals might still authorize overly broad permissions | Standardize requests and enforce limits at execution points |
| Routing all access through PAM is the end goal | Control depth must fit privilege and risk | Prioritize powerful paths and maintain usable workflows |

PAM also does not replace endpoint security, patching, network protection, or backups. A compromised admin workstation can abuse a valid session; a server vulnerability can create an escalation path bypassing the designed authorization flow.

## 10. How to Divide Responsibilities During Implementation

To coordinate effectively, agree on who owns each decision and who handles failures when controls break down. The table below is a reference division; organizational models may vary, but accountability must be explicitly assigned.

| Task | Typically Primary Responsible Role | Required Coordination |
|---|---|---|
| Confirm identity and employment status | IAM team with identity source owners | Propagate lifecycle changes to downstream permission systems |
| Define permissions needed for tasks | System owners and business owners | IAM/PAM team translates into enforceable policies |
| Inventory privileged accounts and access paths | PAM team with operations teams | Reconcile IAM permissions, local permissions, and workloads |
| Manage credentials and rotation | Service owners with secrets/PAM team | Update dependencies, test operations, and handle errors |
| Monitor and investigate privileged activity | Security team with system owners | Correlate IAM, PAM, and target system logs |
| Test revocation and emergency access | Control owners with operations teams | Test on actual mechanisms and retain outcome evidence |

A practical roadmap starts by inventorying high-impact permissions and their access paths. Then reduce shared accounts, narrow permissions, manage credentials, add temporary elevation, and verify revocation capabilities. Each step must evaluate impacts on applications and operational work.

Progress can be tracked via the percentage of privileged accounts with owners, scope of standing privileges, coverage of controlled access paths, credential rotation results, and target system revocation outcomes. Every metric needs a clear denominator from the inventory; a high percentage on an incomplete list can still miss critical privilege paths.

For example, "100% of accounts in the vault rotated successfully" says nothing about how privileged accounts outside the vault are protected. Similarly, the count of recorded sessions does not reflect direct connections bypassing monitoring paths.

## 11. Core Takeaways

IAM establishes the foundation to know who a principal is, what permissions they hold, and how access is managed throughout the lifecycle. PAM focuses on permissions capable of major impact, adding controls over scope, time, credentials, usage activity, and evidence.

A well-coordinated design must connect the chain: **identity → task → access decision → effective permissions at the resource → activity → revocation and evidence**. If this chain still leaves uncontrolled access paths, overly broad permissions, or unverified revocation outcomes, having both IAM and PAM is not enough to conclude that privileges are effectively managed.