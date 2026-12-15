# Privileged account

## 1. What is a privileged account?

A **privileged account** is an account capable of performing actions that significantly impact the confidentiality, integrity, or availability of a system. Privileges may permit modifying access policies, managing identities, bulk-reading data, changing security configurations, or disabling monitoring mechanisms.

The determining factor is the **actual capability of the account**, not the account name or the user's job title. An account without the word `admin` can still be privileged if it can assign roles, edit deployment pipelines, or read a secret store containing administrative credentials.

Examples in a learning platform:

- An identity administrator can reset authentication methods or assign roles to others.
- A support engineer can access a user-impersonation feature to troubleshoot incidents.
- A database operations account can export all learner information.
- A pipeline identity can deploy new versions and read application secrets.
- A cloud manager can create access keys or alter IAM policies.

These accounts do not necessarily hold the same privilege level, but all require controls commensurate with their blast radius. The goal of specifying requirements is to clarify **who may receive which privilege, on which resource, for how long, with what control evidence**.

## 2. Distinguishing identity, account, and privilege

Three concepts must be separated when writing requirements:

| Concept | Meaning | Example |
|---|---|---|
| Identity | Entity recognized by the system | An employee, a deployment workload |
| Account | Representation of an identity within a system | Admin account on the operations portal |
| Privilege | Capability to perform a protected action | Assign roles, change config, read secrets |
| Privileged session | Working session actively exercising privileges | Session accessing the production database |

One person may have a daily work account and a separate admin account. An account may also become privileged only during the window a role is activated. Therefore, inventorying solely by membership in an `Administrators` group misses many paths to privilege.

**Direct privilege** is permission assigned directly to the account. **Indirect privilege** is the ability to reach stronger permissions through another action. For example, permission to edit pipeline code can lead to using the deployment identity; permission to edit group memberships can lead to application admin rights.

When scoping, examine both forms and answer: "Can this account cause the system to perform a privileged action on its behalf?"

## 3. Account groups to identify

### 3.1. Human-operated administrative accounts

This group includes identity admins, OS admins, data admins, cloud operators, and application admins. Each category needs its own scope; an application admin does not inherently need identity admin rights or sensitive data read access.

Admin accounts should tie to a traceable individual. If a target tool supports only a shared account, an intermediary system must preserve the link between requester, privilege grant, and usage session. Logs recording only `root` or `administrator` are insufficient to identify who performed an action.

### 3.2. Machine identities and service accounts

Service accounts, workload identities, and automation identities can also carry privileges. They do not sign in interactively like humans, so requirements like "every privileged account must enter MFA on every run" cannot be applied mechanically.

Appropriate controls include verified workload identities, short-lived credentials, audience restrictions, environment boundaries, and restrictions on allowed usage locations. If the system must use long-lived secrets, specify storage, read access, rotation schedules, leak handling, and how new credentials roll out without unintended outages.

### 3.3. Emergency accounts

**Break-glass** accounts serve scenarios where normal administrative access paths are unusable, such as an identity service outage. This is a conditional exception with monitoring and an explicit termination workflow.

The design must balance two needs: the account must actually work during an incident, while usage stays bounded and detected. An emergency account that depends entirely on the very service being rescued will fail its recovery purpose.

## 4. From risk to security requirements

Do not start with "we need to deploy PAM" and treat that as a complete requirement. **Privileged Access Management (PAM)** is a category of controls and tools for managing privileged access. A solution name does not describe the behavior the system must guarantee.

First identify dangerous actions, access paths, and consequences:

| Risk | Behavior that can lead to risk | Requirement to clarify |
|---|---|---|
| Admin account compromise | Using credentials leaked from user devices | Strong auth, source access restrictions, session controls |
| Abuse of legitimate privilege | Exporting data outside duties | Resource scope, usage purpose, approval, and detection |
| Lingering privileges | Employee transfers jobs yet retains production roles | HR event sources, revocation deadlines, access reviews |
| Privilege escalation | Operator self-grants stronger roles | Separate request, approval, and policy management rights |
| Erasing tracks | Admin edits or deletes their own logs | Separate log-management privilege and store independent evidence |
| Loss of recovery capability | No entry path when identity provider fails | Tested and controlled emergency access path |

Each requirement should include an ID, subject, resource, conditions, mandatory behavior, time bounds, evidence, and verification method. Time values in the text below are **design examples** for a hypothetical system; owners must decide fitting values based on the real system's risks and operational capabilities.

## 5. Inventorying and classifying privileges

### 5.1. Minimum information for a privileged account

A useful inventory record should capture:

- Stable identity and account ID; display names may change.
- Subject type: human, workload, or emergency account.
- Accountable person and system-owning unit.
- Managed environment and resource scope.
- Direct permissions, indirect privilege paths, and ability to grant permissions to others.
- Credential type, authentication source, and allowed access paths.
- Effective expiration, last review date, and justification for maintaining access.

Do not store password values, private keys, or tokens in the inventory. The inventory describes credential management methods and protected reference locations, rather than becoming a second secret store.

### 5.2. Sample inventory requirement

> **PA-INV-01:** Every account capable of granting or revoking production admin roles must have an inventory record with owner, identity type, resource scope, and grant basis before activation. Accounts lacking an identified owner must not receive new permissions and must enter a handling workflow with an accountable party.

This requirement can be verified by creating a new admin account missing an owner, attempting to activate permissions, and checking the denial alongside logged events. Discovering legacy ownerless accounts needs a separate handling workflow to avoid arbitrarily disabling an account serving a critical recovery function.

## 6. Account separation and limiting standing privileges

### 6.1. Separating regular work from administration

Administrative accounts should not be used for email, general web browsing, or daily non-privileged activities. Separation limits the chance that a compromised general session is directly used for production administration.

Account separation alone does not solve all risks. If both accounts share a password or admin credentials reside on an already compromised device, risk remains. Requirements must pair with appropriate credential, device, and access-path controls.

> **PA-SEP-01:** Production administrators must use an admin account tied to a personal identity separate from their standard work account. Standard work accounts must not directly receive production admin roles. Any role-activation mechanism via an intermediary system must verify the admin identity and record the actor.

### 6.2. Standing privilege, JIT, and JEA

**Standing privilege** is continuously available privilege. It is convenient but creates a long window for misuse or attacker exploitation.

**Just-in-time access (JIT)** grants privileges for the needed time window. **Just-enough administration (JEA)** restricts privileges to the exact actions and resources required for the task. JIT reduces privilege duration; JEA reduces privilege scope. The two goals complement each other.

For example, instead of granting full database access all month, an operator is permitted to run a restore task on one database within a 30-minute window. A short-lived role is still too broad if it reads every database; a narrow role still poses risk if it exists indefinitely.

> **PA-JIT-01:** Production operational roles under JIT must bind to a resource, action set, reason, and expiration time. For standard operational flows in this example, maximum activation duration is 30 minutes. Any extension request must be evaluated as a new request and must not auto-extend merely by keeping an active session open.

When defining exceptions for longer tasks, specify who may approve, the new limit, and monitoring methods. Do not use a blanket "per business need" exception to turn JIT into standing privilege.

## 7. Permission requests and approvals

A permission-granting flow may include these states:

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Denied: Conditions not met
    Requested --> Approved: Conditions met and approved
    Approved --> Active: Activation succeeded
    Approved --> Expired: Activation window expired
    Active --> Expired: Privilege duration ended
    Active --> Revoked: Early revocation
    Denied --> [*]
    Expired --> [*]
    Revoked --> [*]
```

Approval does not mean permissions have been successfully granted. Records must distinguish approval time, activation time, and change outcome on the target system. If the management tool reports success yet the target lacks the permission, operators must see the actual state so they do not repeat operations and grant unintended permissions.

> **PA-APR-01:** A requester must not approve their own privileged request. For roles capable of altering production IAM policies, approvers must belong to a designated group and request content must not change post-approval. Changing resources, action sets, or durations must create a request version requiring re-approval.

Not every operation requires manual approval. A clearly risk-bounded task may be approved by an automated policy. In that case, specify automated conditions, policy owner, how policies change, and decision logs. "Allowed by the system" does not replace an explainable and verifiable policy.

## 8. Authentication and credentials

### 8.1. Authentication for humans

For privileged users, define accepted authentication methods, re-authentication conditions, and handling when methods are lost or revoked. Account recovery operations also need matching assurance levels, as they can become a bypass path to seize privileges.

For example, the hypothetical system requires phishing-resistant MFA for standard production admin access. This condition must be enforced at the admin access path while restricting legacy protocols that could bypass it. Strong auth at the front door is insufficient if the account can still sign in directly via a weaker path.

> **PA-AUTH-01:** Before activating a production admin role, the system must verify an active account, an MFA method from the accepted list, and a strong-auth timestamp within the configured validity window. If required re-authentication fails to complete, the system does not activate the role and logs the denial reason without logging credentials.

### 8.2. Workload credentials

For workloads, requirements should restrict source identity, execution environment, token audience, credential lifetime, and allowed actions. Build pipelines from untrusted branches or repositories should not automatically receive production deployment credentials.

> **PA-WID-01:** Production deployment identities receive short-lived credentials only when source identity claims match configured repository, environment, and deployment approval conditions. Tokens issued for test environments must not be used to access production resources.

If the platform needs long-lived keys, specify rotation and incident-handling mechanisms. Replacing a key in a vault does not guarantee the old key lost effect at target systems. Completion evidence must include both invalidation of the old credential and confirmation that the workload uses the new one.

## 9. Controlling access paths and privileged sessions

Access paths to inventory include web admin UIs, APIs, SSH, database connections, cloud consoles, and automation tools. If policy requires access through a gateway, equivalent direct connection paths must also be restricted; otherwise users can bypass the gateway and its controls.

A session control design must specify:

- Which accounts may open sessions on which resources.
- Device, network, or risk-state conditions before opening a session.
- Absolute session lifetime and idle timeout.
- Events that terminate a session early.
- Events or actions to record, along with limits on recorded data.

Application session lifetime, token lifetime, and role lifetime may differ. The system must specify how they coordinate. For example, if a role lasts only 30 minutes yet the admin token stays accepted for another hour, JIT privilege has not actually ended on time.

### 9.1. Revocation must include permissions remaining in sessions

Changing a password typically does not invalidate all issued sessions or access tokens. Likewise, removing a user from a group may not immediately affect tokens or authorization caches.

> **PA-REV-01:** Upon receiving a revocation event for a production admin account at time `t0`, the system must not grant privileges or open new privileged sessions for that account. Within at most 5 minutes from `t0` in the example system, all subsequent privileged requests from remaining sessions and credentials must be denied at enforcement points within management scope. Technical exceptions must be listed alongside mitigating controls and verification methods.

The marker `t0` must be clear: it is when the control system receives the valid event. If commitments are needed from when HR decisions take effect, add requirements for event delivery latency to the control system.

Revocation cannot always undo a task previously accepted by the system. For example, a running backup may need a separate cancellation process. For long-running or high-impact async tasks, specify permission rechecks, cancellation capability, and output handling instead of assuming closing the session cancels all tasks.

## 10. Logging and accountability

A privileged usage event should link the acting person or workload to the privilege used and the outcome on the target resource.

Example event structure:

```json
{
  "eventType": "PRIVILEGED_ACTION",
  "eventTime": "2026-01-15T08:30:00Z",
  "actorIdentityId": "person-1042",
  "privilegedAccountId": "account-772",
  "accessRequestId": "request-20260115-019",
  "sessionId": "session-61c9",
  "targetResourceId": "prod-learning-db",
  "action": "RESTORE_BACKUP",
  "outcome": "DENIED",
  "reasonCode": "GRANT_EXPIRED"
}
```

This is an illustrative event, not a mandatory schema for every system. Identifiers must be stable enough to trace across account renames. Do not include passwords, access tokens, secrets, or full sensitive business data in logs.

> **PA-AUD-01:** Every request, approval decision, activation, mandatory-catalog admin action, and revocation event must carry correlating identifiers. Users exercising privileges on a target resource must not be able to modify or delete audit logs of their own actions via that same privilege set.

Session recording can be useful but does not replace structured application events. Video captures may contain personal data or secrets; control who can view them, retention windows, appropriate masking mechanisms, and access tracing for recordings. Do not capture all contents of all sessions by default without defining purpose and scope.

Requirements must also specify behavior when the logging channel fails. Some high-risk actions may be denied if mandatory evidence cannot be saved. For emergency recovery paths, a protected local logging mechanism with delayed sync may be needed. Both choices require explicit decisions, bounds, and operational alerts.

## 11. Break-glass accounts and exception management

Emergency accounts must be designed from specific incident scenarios, not merely exist as an admin account "just in case." Define which outage types it fixes, which dependencies remain, and who can activate it.

A requirement may stipulate:

> **PA-EMG-01:** Using a break-glass account must generate an emergency event and notify an independent monitoring channel when that channel is available. If notification cannot be sent, the system must store evidence in a designated backup mechanism. After recovery, every usage must be reconciled against the incident, activator, actions performed, and credential handling outcomes.

The closure process must include closing sessions, revoking temporary permissions, and invalidating or rotating credentials potentially exposed during use. Not every credential needs the exact same action; base it on credential type and target system capabilities.

Drills should verify the emergency path works in target failure scenarios. If auth, approvals, secret stores, and alerts all sit behind the very service currently experiencing an outage, the backup account may be unusable when needed most.

Exceptions must have an owner, justification, scope, expiration timestamp, and compensating controls. Indefinite or ownerless exceptions easily become privileged paths less controlled than the primary flow.

## 12. Example specification for a learning platform operations portal

Suppose the operations team needs to restore a course database when a deployment corrupts configuration data. Operators have no standing data-admin privileges and may request access only for databases within their assigned duty.

The business flow is designed as follows:

1. Operator logs into their admin account and completes an accepted authentication method.
2. They request the `BackupRestorer` role on `prod-course-db`, including incident ID and needed duration.
3. Policy checks whether the requester is eligible, the request fits duty scope, and the approver is independent.
4. Once approved, the system grants time-bound privileges and opens only managed access paths.
5. Target system checks permissions before accepting the restore operation and logs events bound to the request.
6. Upon expiration or revocation, the system blocks new privileged actions and handles active sessions per published policy.

The `BackupRestorer` role must not include assigning roles, editing monitoring configs, or reading all user data merely for admin convenience. If the actual restore operation requires broader privileges due to product limits, document the limitation and design matching restrictions; never describe a role as narrow when effective privilege remains broad.

Conceptual requirement record example:

```yaml
requirementId: PA-RESTORE-01
subject: operator-with-production-recovery-duty
action: restore-approved-backup
resource: prod-course-db
preconditions:
  - active-admin-identity
  - accepted-strong-authentication
  - approved-incident-linked-request
constraints:
  maximumGrantMinutes: 30
  selfApprovalAllowed: false
  directUnmanagedAccessAllowed: false
evidence:
  - access-request-and-approval-events
  - grant-activation-and-expiry-events
  - target-system-restore-result
```

This is a requirements description document, not ready-to-deploy config. Implementers must map each constraint to concrete enforcement points while verifying no equivalent path bypasses them.

## 13. Defining acceptance criteria

Acceptance criteria must cover allowed, denied, expired, and dependency-failure cases. The examples below are ways to verify specified requirements, not evidence a real system meets them.

| Scenario | Verification action | Expected outcome |
|---|---|---|
| Right person, right resource, within time | Perform restore via managed path | Allowed; logs accurately link person, request, and resource |
| Beyond approved resource | Use same grant on another database | Denied at target system or designated enforcement point |
| Self-approval | Requester uses own approval privilege | Not approved; reason and matching log recorded |
| Post-approval edit | Change resource or extend duration | Old version cannot grant access for new content |
| Privilege expiration | Send new action from still-open session | Denied within committed timeframe |
| Emergency revocation | Revoke account then retry with old tokens and sessions | Cannot execute new actions within revocation bound |
| Direct access | Bypass gateway using credentials to target system | Restricted per access-path requirements |
| Wrong-environment workload credential | Use test credentials to access production | Denied; production deploy role not granted |
| Loss of mandatory log channel | Perform action under policy requiring logs | Applies specified failure behavior with operational signal |
| Identity provider outage | Activate break-glass path during drill | Meets defined recovery target and preserves evidence |

For deadlines, measure from the start marker until real enforcement takes effect across all enforcement points in scope. Seeing a role vanish in an admin UI does not prove old tokens, old connections, and authorization caches lost privilege.

## 14. Lifecycle tracking and access reviews

A privileged account's lifecycle begins with business need, proceeds through provisioning, usage, responsibility changes, and ends in revocation. Periodic reviews help detect stale privileges but do not replace event-driven revocation when someone leaves or changes roles.

A lifecycle requirement must distinguish:

- **Identity changes:** user is no longer authorized to administer or workload has been decommissioned.
- **Duty changes:** identity stays valid yet no longer needs a privilege group.
- **Resource changes:** system moves environments, splits tenants, or changes governance mechanisms.
- **Credential changes:** credentials expire, are suspected leaked, or need rotation.

Useful metrics include percentage of accounts with owners, percentage of standing privileges, count of expired grants still active, actual revocation times, and count of expired exceptions. Metrics need clear scopes and measurement sources; reducing account count does not guarantee reduced risk if privileges consolidate into one hard-to-trace shared account.

## 15. Common requirement phrasings prone to misinterpretation

| Insufficient phrasing | Problem | How to clarify |
|---|---|---|
| "Admins must be secure" | Defines no verifiable behavior | State auth methods, access paths, and denial conditions |
| "Grant least privilege" | Lacks action and resource catalog | List roles, effective privileges, scopes, and grant conditions |
| "Use PAM for everything" | Names a tool while leaving outcomes blank | Describe grant flows, session controls, and evidence |
| "Expiration ends access" | Ignores tokens, caches, and old connections | Define time bounds and points that must lose effect |
| "Full logging exists" | Unclear what is logged and who can edit | Specify events, correlating IDs, access privileges, and log protection |
| "Emergency account exists" | Unknown whether it works during an outage | Specify failure scenarios, dependencies, activation, and drills |

An implementable privileged account specification bridges administrative needs to risks, enforcement points, and evidence. Eligible users receive the right privileges for the right duty; when conditions no longer hold, the system terminates privileged capability within committed deadlines and leaves a trail sufficient to explain decisions.
