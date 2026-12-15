# Account Privilege and Privileged Function

## 1. Lesson Objectives

In the **PAM Concepts** chapter, distinguishing *account privilege* and *privileged function* helps answer two different questions: what can an account do, and how can a specific operation impact the system? This is foundational for controlling special access rights across administrative accounts, service accounts, and sensitive infrastructure.

After this lesson, you will be able to:

- Distinguish assigned permissions, effective permissions, and privileged functions.
- Identify direct privileges, inherited privileges, and the ability to gain further privileges via intermediate resources.
- Link accounts, actions, resources, access conditions, and audit evidence.
- Choose suitable PAM controls: least privilege, JIT/JEA, vaulting, credential rotation, and session monitoring.

An overarching principle: do not merely ask "is this an admin account?". Identify **which principal can perform which action, on which resource, under what conditions, and with what consequences**.

## 2. Account Privilege: Privileges Attached to an Account

### 2.1. Account, Identity, and Permission

An **identity** represents a person, service, or workload. An **account** is how a system represents that identity for authentication and permission assignment. A person may have a regular work account and a separate administrative account; an application may use multiple service identities for different environments.

**Account privilege** is the permission or set of permissions enabling an account to perform sensitive actions beyond normal usage scope. Depending on the system, permissions may be granted directly, via roles, groups, policies, or delegation mechanisms.

Examples:

- An operations account is permitted to restart a service in production.
- An administrative account is permitted to edit the access policy of a credential vault.
- A service account is permitted to read database credentials intended for its application.
- An identity management account is permitted to add members to an administrative group.

Privilege is not limited to write or configuration-change capabilities. Permissions to read secrets, download sensitive data, view backups, or access memory holding credentials can also generate severe impact.

The term "privilege" has specific technical meanings in certain operating systems or products. In this lesson, the term is used at the PAM conceptual level: sensitive access capabilities requiring control and traceability. When implementing, this concept must be mapped to the actual permission model of the target system.

### 2.2. Assigned Permissions Are Not Necessarily Active Permissions

Distinguish three states:

| State | Meaning | Example |
| --- | --- | --- |
| Assigned permission | An authorization record exists for an account, group, or role | Account is a member of the operations group |
| Eligible permission | Can be requested for activation when conditions are met | Engineer can request the incident response role |
| Effective permission in current context | Can perform the action at evaluation time after policies and constraints apply | Role is activated, unexpired, matches the resource, and session is accepted |

**Effective permissions** may depend on direct permissions, nested groups, inherited roles, resource policies, session status, time, and access conditions. Permission combination rules and deny rules vary across platforms; never assume having one allow rule guarantees an action will succeed.

An account labeled "read-only" can still read secrets or sensitive data if its permitted scope is too broad. Conversely, an account name containing "admin" is insufficient proof that it currently holds administrative rights. Inventories must rely on actual capabilities and applicable conditions.

## 3. Privileged Function: Sensitive Functions or Operations

A **privileged function** is an operation with sensitive impact on data, operations, security configurations, or system controls. It may be executed through an admin UI, API, command, automated job, or operational workflow.

Examples:

| Function | Affected Target | Impact of Concern |
| --- | --- | --- |
| Adding members to an admin group | Identity system | Expands the set of principals holding high permissions |
| Changing vault access permissions | Credential store | Permits reading or managing secrets |
| Restarting a critical service | Production service | Disrupts or restores service availability |
| Reading application credentials | Authentication secrets | Can open access paths to other systems |
| Editing security log collection config | Monitoring system | Alters detection and investigation capabilities |
| Exporting backups containing sensitive data | Data and storage repositories | Can expose data outside authorized usage scope |
| Modifying production deployment pipelines | Deployment chain | Can alter code running under workload permissions |

A function does not need the word "admin" in its name to be privileged. A support desk's "restore access" button can be highly sensitive if it changes an administrator's authentication method. Similarly, permission to edit an automated job can be more critical than permission to run that job.

Privilege severity also depends on the resource and context. Restarting an isolated test service and restarting a production authentication service may use similar operations yet differ substantially in impact. When evaluating, explicitly identify the environment, data, blast scope, and recovery capability.

## 4. How Do the Two Concepts Relate?

### 4.1. One Is Granted Capability; the Other Is the Action to Control

An access decision can be described with this tuple:

> **Principal → executing account or identity → action → resource → conditions → outcome and evidence.**

Account privilege describes the capability an account has or can activate. Privileged function describes the sensitive action the system must protect. Authorization mechanisms decide whether that account may perform that action in the current context.

| Perspective | Key Question | Useful PAM Output |
|---|---|---|
| Account and permissions | What can this account do? | Permission catalog, owner, permission source, duration |
| Function | Which actions can cause sensitive impact? | Action catalog, scope, control requirements |
| Access relationship | Which account may perform which action on which target? | Permission matrix and enforcement conditions |
| Actual usage | Who used the permission, when, and with what outcome? | Logs, session data, and change evidence |

One account may possess multiple privileges to perform multiple functions. One function may also be exposed to multiple accounts under different conditions. Thus, an admin account list and a sensitive operation list complement each other; either list alone can miss access paths.

### 4.2. Standard Accounts Can Still Request a Privileged Function

Suppose an engineer logs into an operations portal using a personal account. The portal allows submitting a request to restart a single service after approval. The actual job runs under the operations system's service identity.

There are at least two layers requiring control here:

1. **Request permissions:** which actions, on which services, and under what conditions the engineer may request.
2. **Execution permissions:** what the service identity can do on the target system.

If the system logs only the service identity, it will be hard to hold the initiator accountable. If it controls only the engineer's permissions while letting the job accept arbitrary parameters, the user can cause the service identity to perform actions beyond the approved scope.

Link the request, initiator, approval, validated parameters, executing identity, and target resource outcome.

### 4.3. Holding Privileges Does Not Mean Every Action Is Administrative

An account with high permissions can still perform routine operations. However, its login session still carries the capability to exercise privileges. Separating daily work accounts from administrative accounts reduces unintended privilege use, though it does not replace action restrictions and usage monitoring.

PAM must manage both **latent capabilities** and **actions actually occurring**. Seeing no sensitive actions in logs does not prove an account lacks excess privileges.

## 5. Direct, Inherited Privileges, and Paths to High Access

### 5.1. Direct and Inherited Privileges

Direct privilege occurs when an account is granted specific actions on a resource. Inherited privilege occurs through groups, roles, or hierarchical relationships.

For example: an engineer belongs to the on-call group; the on-call group is assigned an operations role; the operations role is permitted to restart a set of services. Inspecting only permissions attached directly to the account will miss this capability.

To explain why an account holds a permission, preserve the linkage chain:

> Account → group or role → authorization policy → permitted actions and resources.

If the permission is active only after activation, also record activation conditions and duration.

### 5.2. Gaining Privileges Through Intermediate Resources

An account lacking direct admin rights can still control a component used by a high-privilege identity. For example, the account can edit a job that later runs with admin permissions; or it can alter a policy to grant itself extra rights.

Questions to verify include:

- Who can edit the content of jobs or pipelines running with high privileges?
- Who can modify admin group membership or authorization mechanisms?
- Who can change authentication methods or credentials of privileged accounts?
- Who can read secrets enabling login to another sensitive system?
- Who can modify evidence collection configurations or monitoring rules?

Not every ability to modify a resource leads to privilege escalation. Specific conditions must be checked: is the resource actually executed, under what identity does it run, are changes reviewed, and what constraints block the access path? The goal of inventorying is identifying substantiated paths rather than guessing from permission names.

## 6. From Concepts to a Useful Inventory Matrix

A PAM catalog should link accounts to functions and resources rather than storing only an "is_admin" column. A minimum record should explain:

| Field | Content to Record |
|---|---|
| Account and identity type | Personal account, controlled shared account, or service account |
| Owner | Person or group accountable for business need and permission lifecycle |
| Privileged function | Specific actions needing authorization |
| Resource and environment | Permitted services, servers, vaults, or data |
| Privilege source | Direct grant, group, role, policy, or delegation mechanism |
| Validity conditions | Duration, activation, approval, session limits, and other conditions |
| Access path | Operations portal, API, broker, direct access, or automation tool |
| Credential and authentication method | How credentials are issued and protected; do not write secret values into the table |
| Evidence | Where requests, permission changes, actions, and outcomes are stored |
| Revocation and review | How permissions end, handling of existing sessions, and who confirms ongoing need |

Condensed example for a hypothetical system:

| Account or Identity | Function | Scope | Granting and Control Method |
|---|---|---|---|
| On-call engineer | Request service restart | Service A in production | Step-up auth, incident request, approval, and duration limit |
| Operations job identity | Execute restart | Only service A | Action-restricted permissions, parameter validation, outcome logging |
| Application A identity | Read data connection credentials | Application A's dedicated secrets | Workload auth, narrow read policy, retrieval tracking |
| Vault administrator | Change access policies | Assigned vault partition | Time-bound activation, change control, and evidence retention |

This table helps spot overly broad permissions: if the job identity only needs to restart service A yet can modify all services, account privilege exceeds the needs of the privileged function.

## 7. Applying PAM Controls at the Right Layers

### 7.1. Least Privilege: Start from Functional Need

**Least privilege** requires granting only the permissions necessary for a defined task. Describe the actions and resources first, then determine how to grant matching permissions.

For example, the need to "recover service A during an incident" does not automatically require editing the whole server, reading all secrets, or changing admin groups. If the job involves multiple operations, determine the truly required set and constrain parameters accordingly.

Do not narrow only visible roles. Check group-based rights, access to other credentials, and components the account can modify to expand execution scope.

### 7.2. JIT Limits Time; JEA Limits Execution Capability

**Just-in-time (JIT)** reduces how long privileges remain active by activating on demand and terminating after a defined period or condition.

**Just-enough administration (JEA)** restricts administrative actions and scope to what the task requires. Specific implementation varies by platform; restriction may reside in roles, APIs, operations portals, or executors permitting only predefined operations.

Example: an engineer may request restarting service A for 20 minutes. The 20-minute duration illustrates JIT; restricting impact strictly to service A illustrates JEA. This number is a scenario choice, not a standard duration for every system.

Very broad permissions granted for a short time can still cause major impact. Narrow permissions persisting unnecessarily long still increase abuse potential. These two control directions support each other.

When the duration expires, check what the system actually revokes. Removing a role or halting new credential issuance does not inherently end all created sessions, tokens, or connections. Handling must fit the target system's authentication and authorization mechanisms.

### 7.3. Vaults and Credential Rotation Protect Access Mechanisms

Vaults help manage storage and issuance of credentials per policy. Credential rotation reduces how long an old secret value remains useful. This is an important control layer, yet the account's permission scope must still be designed separately.

If a vault issues a credential holding full access across multiple systems, securely storing that credential does not automatically narrow those account privileges. Similarly, changing a password does not remove assigned roles or groups and may not terminate already-authenticated sessions.

For service accounts, determine how applications fetch new credentials, how old credentials are handled, and continuity during cutover. Service owners remain accountable for both permission needs and credential lifecycles.

### 7.4. Session Monitoring and Action Logging Complement Each Other

Session monitoring helps observe interactive activity. However, privileged functions can also be invoked via APIs, pipelines, or non-interactive jobs.

Select evidence matching the access path:

- Interactive sessions: user identity, target, timestamps, policy-compliant session data.
- APIs or automated jobs: workload identity, action, resource, log-safe parameters, outcome, and request correlation ID.
- Permission changes: who requested, who approved, permissions before and after, start and end times.

Do not log credentials, tokens, or secret values. When secret retrieval must be logged, record the secret identifier, accessing identity, and outcome; secret contents are not evidence to copy.

## 8. End-to-End Example: Restarting a Production Service

### 8.1. Context and Problem

An operations team needs to restart service A when an incident occurs. The initial approach uses a shared account with full server administrative privileges. This account restarts the service while also being able to edit security configurations and read unrelated data.

The required function is quite narrow, yet account privileges are broad and hard to trace back to individuals. Periodic password changes address only part of the credential lifecycle; they do not resolve the mismatch between needs and granted permissions.

### 8.2. Redesigning Request and Execution Permissions

A control approach includes:

1. Engineer signs in with a personal identity and links the request to an incident ID.
2. System checks whether the engineer is within an authorized on-call scope.
3. Authorized approver approves the action on the specific service and environment.
4. Request permission is activated with a time limit; the job accepts only the allowed service.
5. Job identity executes minimum permissions on the target system.
6. System records the outcome and terminates permissions per defined conditions.

The specification below illustrates design thinking only; it is pseudocode, not directly deployable configuration:

```text
Request:
  initiator = authenticated_personal_identity
  action = restart_service
  resource = service_A
  environment = production
  reason = incident_id

Allow only when:
  initiator has request rights in this scope
  request is approved per policy
  activation window is still valid
  action and resource match approved content
  executing identity has matching permissions on target system

During execution:
  accept only parameters from allowed set
  deny arbitrary commands or out-of-scope target changes
  log initiator, approver, executing identity, and outcome
```

Blocking arbitrary commands at the gateway is insufficient if the engineer still has a direct login path with broader permissions. Residual access paths and target authorization mechanisms must be checked. If an emergency access mechanism exists, it too needs an owner, usage conditions, and dedicated evidence.

### 8.3. Evidence to Retain

A useful evidence chain for auditing and incident response includes:

- Request ID, reason, and approved resource.
- Initiator identity, approver identity, and executing identity.
- Permitted function, activation timestamp, and expiration timestamp.
- Actual action, actual target, outcome, and timestamps.
- Related permission changes, revocation errors, or post-expiration access events.

With this chain, investigators can verify whether actual actions aligned with approved permissions and purpose. A standalone "login succeeded" record cannot answer those questions.

## 9. Service Accounts: Same Principles, Different Execution

Service accounts typically run continuously without a human interacting per call. Do not mechanically apply a manual approval workflow to every application request.

Instead, identify the workload identity, owner, target resources, and pre-approved policy for routine operations. Use dedicated identities per service and environment, time-bound permissions and credentials where supported by the platform, and logs for sensitive actions.

For instance, application A needs to read its own data connection secret. This function should be restricted to that secret; it does not imply needing to list, modify, or delete the entire vault. An administrator altering the application's access policy is performing a different privileged function, requiring separate controls.

When a service is decommissioned, revocation must evaluate permissions, credentials, tokens, and related connections per platform mechanisms. Simply deleting a secret value from storage does not guarantee ending the workload's access capabilities.

## 10. Common Misconceptions

| Misconception | Understanding to Apply |
| --- | --- |
| Only accounts named admin need PAM | Identify by capability and impact, including service identities and sensitive read rights |
| Accounts labeled read-only are low risk | Check what data it reads and whether that data opens other access paths |
| Approving login equals approving all operations | Separately define allowed functions, resources, and conditions |
| Once credentials are in a vault, permissions are minimal | Credential management and permission restriction are related but distinct tasks |
| Short-lived grants can safely carry full permissions | Potential impact within minutes must still be bounded |
| When a role expires, all sessions end | Check mechanisms for tokens, sessions, and existing connections |
| Recording every session is sufficient evidence | Supplement with permission, API, workload, request, and target outcome logs |
| Permission to request a job always equals the job runner's permissions | Distinguish request permissions from execution permissions; check parameter and resource constraints |

## 11. Applied Exercise

A pipeline identity is permitted to deploy application A into production. It simultaneously holds rights to read all team secrets and modify vault access policies. Developers can edit the pipeline after a source-code approval step.

Analyze in sequence:

1. Separately list the privileged functions: deploying the app, reading secrets, and altering access policies.
2. Identify permission sources and effective scope of the pipeline identity for each function.
3. Determine who can edit the executable portion of the pipeline, conditions for changes to take effect, and the identity executing those changes.
4. Compare each permission against application A's deployment needs; flag permissions lacking clear business justification.
5. Propose resource restrictions, separation of duties, and credential issuance methods suited to the platform.
6. Identify evidence needed to link the editor, approved change, pipeline run, and target system actions.

**Answer Guidance:** permissions to read all secrets and edit vault policies are not inherently required to deploy a single application. Pipeline editability requires inspection because it can affect actions running under the service identity. However, check approval workflows, execution protection mechanisms, and target constraints before concluding a privilege escalation path exists. Permission reduction plans must ensure legitimate deployments still succeed.

## 12. Takeaways

Account privilege tells what capabilities an account holds; privileged function tells which sensitive actions need protection. The link between the two is complete only with resources, validity conditions, and executing identities.

When reviewing a permission, successively establish: business need, function, target of impact, authorized principals, permission source, duration, access path, and evidence. This perspective helps shape least privilege, JIT/JEA, and credential management into a PAM mechanism that can be explained, audited, and acted upon during incidents.