# What Is Privileged Access Management

## Lesson Objectives

In the **PAM Concepts** chapter, this lesson explains Privileged Access Management (PAM) and how it applies to administrative accounts, service accounts, and sensitive infrastructure. The content falls within the scope of `SECURITY_IDENTITY_ACCESS_MANAGEMENT_PRIVILEGED_ACCESS_MANAGEMENT`.

After this lesson, you will be able to:

- Identify an access permission as privileged based on its actual impact.
- Distinguish the responsibilities of IAM, PAM, and related components.
- Describe the control lifecycle from inventory, approval, and provisioning to revocation and evidence retention.
- Explain the roles of least privilege, JIT, JEA, vaults, credential rotation, and session monitoring.
- Outline a controlled administrative flow for humans and an access flow for workloads.

## 1. Privilege Is Defined by the Ability to Cause Impact

**Privileged access** is a permission that allows a principal to make changes or access data with significant impact on the confidentiality, integrity, or availability of a system. A principal may be a person, an application, a service, or an automated process.

Common examples include:

- Creating users, assigning roles, or changing authentication mechanisms.
- Reading secret stores, decrypting data, or retrieving sensitive production data.
- Installing software, modifying server configurations, stopping services, or deleting backups.
- Changing network policies, audit configurations, or disabling protective mechanisms.
- Creating new identities and granting additional permissions to those identities.

You cannot rely solely on account names like `admin` or `root` to decide. An account named `report-reader` that can read all customer data still carries a high sensitivity level. An identity without an administrative role that has permission to modify policies to escalate its own privileges also creates a privileged path.

A **privileged account** is an identity that holds those permissions. A **credential** is information used to prove identity or access rights, such as a password, SSH key, API key, certificate, or token. Credentials and permissions are two different concepts: storing a password securely does not automatically reduce the permissions of the account using that password.

## 2. PAM Is an Access Control Program

**Privileged Access Management is the set of policies, processes, and technical mechanisms used to control which user or workload may use privileges, on which resources, to perform which tasks, for how long, and with what evidence.**

PAM must continuously answer a series of questions:

1. Which privileged accounts, credentials, and access paths currently exist?
2. Who is accountable for each account and resource?
3. Who may request access, who is authorized to approve it, and what conditions must be met?
4. How are permissions constrained by action, resource scope, and duration?
5. How does the system issue or broker credentials to limit exposure?
6. When privileges are used, can activity be monitored, intervened in, and traced back to the originating principal?
7. When the task ends or an incident is detected, how are permissions and active sessions revoked?

A technology solution can support many of the questions above, but deploying a product does not complete a PAM program by itself. Without resource owners, approval policies, and revocation mechanisms, an organization may still end up operating a centralized credential vault with standing administrative privileges everywhere.

### Problems PAM Addresses

When accounts with strong permissions and long-lived credentials are compromised, a small mistake can escalate into an incident across multiple systems. Common root causes include sharing administrative accounts, keeping secrets in scripts, granting broad permissions for operational convenience, and losing track of who still needs access after changing roles.

PAM reduces risk by reducing the number of principals holding strong permissions, narrowing granted permissions, shortening the duration permissions remain active, and improving detection and accountability. PAM does not eliminate all risk: an approved action can still be erroneous, and a valid session can still be abused if other protective controls are insufficient.

## 3. Scope: Humans, Services, and Infrastructure Layers

| Group | Examples | Primary Risks | Controls to Consider |
|---|---|---|---|
| Administrators | Operating system, database, and network operations accounts | Erroneous actions, account compromise, overly broad standing privileges | Personal identities, appropriate MFA, JIT/JEA, activity tracking |
| Vendors and partners | Maintenance engineers accessing internal systems | Access persisting beyond contract end, difficulty identifying the actual operator | Internal sponsor, access schedule, approval, automatic expiration |
| Service accounts | Backup and data synchronization services | Long-lived credentials, shared use across multiple systems | Designated owner, vaulting, narrow scope, coordinated rotation |
| Automated workloads | Deployment pipelines, scheduled jobs | Secrets copied into logs, overly broad production permissions | Workload identities, short-lived tokens, environment constraints |
| Emergency identities | Break-glass accounts | Becoming everyday access paths or being forgotten | Appropriate independent storage, usage alerts, post-incident review |
| Privileged control systems | Vaults, PAM platforms, cloud/IAM administration | Compromise of one control point can widen impact | Administrative role separation, key protection, auditing, and recovery |

The scope must cover servers, databases, cloud platforms, network devices, backup systems, and security tools. For each system, direct access paths, emergency consoles, APIs, and automation paths must all be evaluated. A server routed through a PAM gateway for SSH may still have another administrative path through a cloud console or API.

## 4. Distinguishing PAM from IAM and Related Mechanisms

| Concept | Core Question | Relationship to PAM |
|---|---|---|
| IAM — Identity and Access Management | Which identities may access which resources across the entire system? | Provides the foundation for identity, authentication, and authorization; PAM focuses on controlling privileged use |
| MFA — Multi-Factor Authentication | Has the principal proven enough factors to sign in? | Increases authentication assurance; does not determine all actions permitted after sign-in |
| RBAC — Role-Based Access Control | Which roles may perform which actions? | Can be used to define privileged permissions and who is eligible to request them |
| Vault or secrets manager | How are credentials stored, issued, and managed? | A critical component; a vault alone does not cover all approvals and privilege usage controls |
| PIM — Privileged Identity or Role Management | Which identities are eligible for a role and when is the role activated? | Overlaps with PAM; naming and feature boundaries vary by solution |
| Privileged session monitoring | During an access session, what actions did the principal perform? | Supports traceability, detection, and intervention; coverage depends on protocol and architecture |

In practice, a single platform may combine multiple capabilities. When evaluating solutions, ask which control requirements the mechanism solves rather than relying solely on product labels.

## 5. Foundational Principles

### 5.1. Inventory and Ownership Assignment

You cannot revoke or protect an account that is unknown. A minimum inventory should link the identity, target resource, effective permissions, accountable owner, intended purpose, and credential lifecycle.

Illustrative example of an inventory entry:

```text
Identity: svc-backup-prod
Type: service account
Resource: production database cluster A
Owner: data operations team
Purpose: perform scheduled backups
Required permissions: backup operations defined for the tool in use
Credential source: centralized secrets vault
Dependencies: backup jobs on two execution hosts
Rotation: per policy and immediately upon signs of exposure
Next review: per the owning team's schedule
```

This is a documentation model, not a configuration that can be applied directly. Specific backup permissions must be determined by the actual technology and operational practices. Even a backup function can permit reading a very large volume of data.

### 5.2. Least Privilege

Least privilege requires granting only the permissions necessary to complete a defined task. Consider simultaneously:

- **Actions:** read status, restart a service, or modify configuration?
- **Resources:** one service, a host group, or the entire environment?
- **Data:** which datasets may be accessed, and at what sensitivity level?
- **Time and conditions:** when are permissions active, and from which access sources?

For example, the task of restarting a service does not inherently require a full-host administrative shell. However, a seemingly restricted command can still open an escalation path if the user can modify configurations, parameters, or executables used by that command. Restrictions must account for indirect paths as well.

### 5.3. Personal Identities and Administrative Account Separation

Operators should have personal identities to record who made each request. When architecture requires a shared target account, PAM must preserve the link between the personal identity, the access request, and the session using the target account.

Separating daily work accounts from administrative accounts reduces the use of privileges during routine activities. Administrative accounts still need protection and monitoring; creating an extra account does not solve risk on its own if both accounts share credentials or both sign in from unmanaged devices.

### 5.4. JIT and JEA Address Two Different Dimensions

**Just-in-Time (JIT)** limits how long permissions remain active. An eligible principal requests activation for a task; when conditions are met, permissions are granted for a defined duration and must be revoked upon expiration or task completion.

**Just Enough Administration (JEA)** limits administrative capabilities to only the operations actually needed. At the principle level, it means providing just enough administrative capability for the task. The name JEA is also used for a specific mechanism in the PowerShell ecosystem; this lesson focuses on the access control meaning.

| Mechanism | Control Dimension | Illustrative Example | Points of Attention |
|---|---|---|---|
| JIT | When and for how long? | Activate incident response privileges for 30 minutes | Issued tokens or active sessions may require separate revocation mechanisms |
| JEA | What actions are allowed? | Only view status and restart service A | Action restrictions must block indirect privilege escalation paths |
| JIT combined with JEA | Duration and action scope | Allow restarting service A within an approved window | Must verify both permission expiration and actual enforcement at the target |

Thirty minutes is only an example, not a universal default for every organization. Duration must match the risk level and the time required to perform the task.

### 5.5. Separation of Duties and Risk-Based Approval

For high-impact activities, the requester, approver, and administrator of the control mechanism should not be able to unilaterally legitimize the entire chain of actions. The goal is to prevent a single principal from both granting themselves permissions and hiding their use of those permissions.

Not every request requires manual human approval. Low-risk tasks may be permitted under pre-approved policies, while production data access or security policy changes may require separate approval. Control levels must be explicit, explainable, and backed by evidence.

## 6. Common Technical Components

### 6.1. Vaulting and Credential Issuance

A vault protects credentials and controls which users or workloads can retrieve or use them. Commonly evaluated capabilities include encryption at rest, access control, logging, version management, and rotation integration.

There are two common usage models:

- **Issuing credentials to the principal:** the principal retrieves a credential according to policy. Copying, expiration, and post-use rotation must be controlled where appropriate.
- **Brokered credential usage:** the system establishes a connection to the target resource without exposing the credential to the user. This reduces the need for users to know secrets, though permissions and actions inside the session must still be controlled.

Moving secrets into a vault improves security only if copies outside the vault are also addressed. A password remaining in scripts, configuration backups, or command histories continues to be an exposure path.

### 6.2. Credential Rotation and Short-Lived Credentials

**Credential rotation** is replacing an old credential with a new one according to policy or an event, while ensuring consumers switch to the new value and the old credential can no longer be used as designed.

A typical cycle includes identifying dependencies, generating the new value, updating consumers, verifying functionality, and invalidating the old value. The exact sequence, ability for dual validity, and rollback plan depend on the target technology. Some systems accept only one credential at a time, requiring coordinated cutover timing to avoid disruption.

Short-lived credentials reduce the time window during which an exposed credential can be abused. However, a short-lived token can still be stolen while valid; it must be combined with narrow scope, issuance controls, and execution environment protection.

Do not record real secrets in documentation, approval requests, or logs. Audit evidence must identify credentials using safe reference IDs or version identifiers rather than storing secret values.

### 6.3. Session Control and Monitoring

An access gateway or session broker can authenticate users, enforce policies, connect to targets, and collect in-session activity. Depending on the solution and protocol, evidence may include connection timestamps, target resources, commands, operation events, or session video recordings.

Do not assume screen recording captures all impact. Background operations, out-of-band API calls, or encrypted content may require logs from the target system and additional sources. Nor do all solutions block commands or terminate sessions in the same way.

Session recordings may contain sensitive data, including manually entered credentials. Viewing access must be restricted, storage protected, exports controlled, and retention periods applied based on actual requirements. Monitoring is useful only if people or processes exist to act on anomalous signals.

## 7. Lifecycle of a Privileged Access Request

```mermaid
flowchart TD
    A[Inventory identities and resources] --> B[Define permissions and conditions]
    B --> C[Request access for a specific task]
    C --> D[Authenticate and evaluate policy]
    D --> E{Approval conditions met?}
    E -- No --> F[Deny and record reason]
    E -- Yes --> G[Grant scoped and time-bound access]
    G --> H[Execute and monitor activity]
    H --> I[Revoke permissions and handle active sessions]
    I --> J[Rotate or invalidate credentials if needed]
    J --> K[Retain evidence and review]
    K --> B
```

The flow above describes the control logic. A specific solution may combine or reorder steps, but it must preserve traceability from the initial request to the revocation outcome.

Distinguish between **revoking permissions on an identity** and **terminating existing access**. Removing a role does not necessarily invalidate all issued tokens, database connections, or open shells immediately. A PAM design must determine how target systems handle each case and what evidence confirms access has ended.

## 8. End-to-End Example: Resolving a Production Service Fault

Suppose engineer Lan needs to restart payment service A on a production server. The task has an incident ticket and does not require modifying data or changing operating system configurations.

### 8.1. Determining Required Permissions

The service owner determines that Lan needs to view status and restart only service A. The task role does not have permissions to create accounts, modify security policies, or restart other services. The operations team reviews dependencies to confirm this permission does not allow modifying executables or configurations in a way that escalates privileges.

### 8.2. Requesting and Granting Access

Lan signs in with a personal identity, completes MFA per policy, and submits a request linked to the incident ID. The request specifies the target resource, action, and expected duration. An authorized approver or appropriate policy mechanism evaluates the request.

Once approved, Lan's access is activated for 30 minutes. If a shared target administrative account is used, the system establishes a brokered connection and ties the session to Lan's identity. If the target system supports direct personal-identity permissions, the model may grant a temporary role at the target.

### 8.3. Execution and Termination

While Lan operates, the system collects appropriate evidence from the access gateway and the target service. When the task finishes, access is revoked early; upon expiration, automated mechanisms handle termination per policy. The operations team verifies that related sessions and tokens no longer allow privileged actions outside the granted window.

If static credentials were exposed or policy requires rotation after use, the system performs rotation and verifies that access using the old credential is disabled. If temporary tokens are used, expiration or revocation behavior must be verified according to the platform's mechanism.

### 8.4. Evidence to Correlate

| Audit Question | Illustrative Evidence |
|---|---|
| Who performed it? | Lan's identity, authentication result, and session ID |
| Why was access granted? | Incident ID, request details, decision, and approver or policy |
| What was permitted? | Role, target resource, time window, and policy version |
| What was done? | Session events, activity at the target service, and operation outcome |
| Has access ended? | Revocation event, session/token handling result, and post-termination permission check |
| Is the credential still valid? | Expiration, invalidation, or rotation event, where applicable |

It is not necessary to store the exact same evidence type for every technology. The goal is to be able to reconstruct the chain of actions and explain any observed gaps.

## 9. Service Accounts and Workloads Need a Distinct Approach

Service accounts often run continuously without a human waiting to enter MFA or request approval on every execution. Therefore, human governance flows cannot be copied verbatim to all workloads.

For example, a pipeline that only needs to deploy service A into staging:

1. The pipeline is identified using its workload identity and trust conditions of the execution platform.
2. Policy allows obtaining deployment permissions strictly for the staging environment of service A.
3. The system issues scoped, time-bound credentials or tokens if supported by the infrastructure.
4. The pipeline uses the permissions during the job; secrets do not appear in logs, artifacts, or long-lived configurations.
5. Permissions expire after the job or upon timeout; the next run triggers a fresh issuance.
6. Logs correlate the workload identity, run ID, deployed version, resource, and outcome.

If legacy systems require static passwords, they still need vaulting, purpose-specific accounts, designated owners, and dependency-tested rotation. Do not merge all jobs into a single shared administrative account merely to simplify integration.

Failed rotation can cause service outages. Therefore, implementation quality is evaluated both by access risk reduction and by operational stability, fault detection, and controlled recovery.

## 10. Emergency Access and Availability

PAM can become a critical component in the administrative path. When the identity provider, network connectivity, or the PAM platform itself fails, the organization still needs the ability to recover infrastructure using a prepared emergency process.

A break-glass design should define:

- Activation conditions and authorized users.
- How access information is stored, avoiding total dependency on the component being rescued.
- Minimum permissions sufficient for recovery alongside feasible controls for that scenario.
- Usage alerts and how events are recorded if some log sources are temporarily unavailable.
- Revocation, credential rotation if needed, and post-incident review.
- Drill schedules to verify the account still works and responsible staff understand the process.

Emergency paths must be known, controlled, and periodically tested. Otherwise, they can become privileged access paths operating outside all routine policies.

## 11. Audit Evidence and Incident Response

PAM evidence must support both governance inquiries and incident investigations. Useful data includes source identity, access target, policy decision, grant/revocation timestamps, actual activity, and rotation results where applicable.

To correlate across systems, maintain an end-to-end request ID, session ID, or run ID. Time synchronization and explicit time zones reduce confusion when reconstructing timelines. Logs must be protected against unauthorized modification or deletion, with restricted access and appropriate retention periods. A monitored account should not be able to easily erase traces of its own activity.

When privileged account compromise is suspected, the response process may include:

1. Identifying related identities, resources, sessions, and credentials.
2. Restricting access or terminating sessions according to system capabilities and response plans.
3. Invalidating or rotating credentials while checking active tokens and sessions.
4. Preserving logs, session recordings, and related data per investigation procedures.
5. Checking changes made, new accounts created, added permissions, and persistence paths.
6. Restoring valid permissions, remediating root causes, and reviewing the scope of impact.

Merely changing a password does not prove the incident is over. An attacker may have created another identity, altered policies, or obtained credentials for another system before detection.

## 12. Misconceptions to Avoid

| Misconception | More Accurate Understanding |
|---|---|
| Having MFA means having PAM | MFA protects an authentication step; permission limits, duration, monitoring, and revocation are still needed |
| Putting passwords in a vault completes PAM | Excess permissions, secret copies, alternate access paths, and usage workflows must still be addressed |
| JIT always removes all access immediately upon expiration | Must verify how target systems handle existing sessions and tokens |
| Session recording means dangerous behavior is blocked | Recording, detecting, and blocking are distinct capabilities |
| Only human accounts need PAM | Services, pipelines, and automation tools can also hold massive privileges |
| Read-only accounts are always low risk | Permissions to read secrets, keys, or sensitive data still carry high impact |
| Routing one access path through PAM is enough | Console, API, direct access, and emergency paths must also be evaluated |
| Revoking permissions after an incident is sufficient | Must investigate changes already made and additional access paths created |

## 13. Outline for Initial Rollout

A practical starting point is selecting a small scope with clear risk—such as the administration group for a production server cluster—and completing the access lifecycle for that scope.

A sequence could be:

1. Inventory privileged identities and actual connection paths to resources.
2. Assign owners, intended purposes, and sensitivity levels.
3. Remove unnecessary permissions; define task-based roles.
4. Design authentication, approval, and temporary credential or permission issuance.
5. Connect monitoring, evidence storage, and anomaly handling mechanisms.
6. Test expiration, revocation, rotation, and emergency paths.
7. Review results, then expand to service accounts and related systems.

Several metrics help track progress:

| Metric | Meaning | Must Be Read Alongside |
|---|---|---|
| Percentage of privileged accounts with assigned owners | Clarity of accountability | Completeness and freshness of the inventory |
| Percentage of access within controlled flows | PAM coverage | Administrative paths not yet brought into scope |
| Number of standing privileged permissions | Persistence of strong permissions outside task windows | Operational needs and approved exceptions |
| Time from task completion to actual revocation | Revocation effectiveness | Active sessions and tokens, not just role removal events |
| Rotation success rate | Operational capability of credential management | Service impact and un-updated dependencies |
| Percentage of requests with a complete evidence chain | Traceability | Log quality and data gaps |

Do not set a goal solely to increase the number of accounts in the vault. An account placed in a vault that still holds excessive permissions and can be accessed out-of-band does not demonstrate a sound control outcome.

## 14. Self-Check Exercise

### Scenario

An operations team has three engineers sharing the `db-admin` password to troubleshoot production database issues. The password sits in internal notes, has no expiration, and the database server logs only the name `db-admin`. A backup job also uses this account.

Answer the following:

1. What issues exist regarding identity, permission scope, duration, and evidence?
2. Why is moving the password into a vault insufficient on its own?
3. How should the human flow and the backup job be separated?
4. What must be verified before claiming that access has been revoked?

### Analysis Hints

- Three people sharing a target identity breaks the direct link to the actor; personal identities and the ability to correlate sessions or grant per-person permissions are needed.
- Passwords in notes are easily copied and persist after personnel change roles. Vaulting must be paired with removing copies and policy-based rotation.
- Standing administrative permissions are broader than many tasks require. Task-based permissions, JIT, and operation limits should be evaluated.
- The backup job needs a separate identity, separate owner, and permissions matching the actual backup tool; rotation must update the job's dependencies.
- Target permissions, old credentials, tokens, and open connections must be checked. A revocation event in an admin UI is insufficient to prove all access paths are blocked.
- Evidence must connect the request, approval decision, personal identity, session, and actions at the database.

## 15. Key Takeaways

PAM controls the entire privilege usage lifecycle for humans and machine identities. Its foundation is knowing where privileges reside, who is accountable, and which permissions are truly needed for each task.

Least privilege narrows scope, JIT limits time, JEA restricts operations, vaults protect credentials, and monitoring and logs provide detection and traceability. These mechanisms must work together with effective revocation, appropriate rotation, and controlled emergency access processes.

A PAM design should clearly explain: **which principal was granted which privileges, on which resources, for what reason, for how long, what they did, and how permission termination was confirmed**.
