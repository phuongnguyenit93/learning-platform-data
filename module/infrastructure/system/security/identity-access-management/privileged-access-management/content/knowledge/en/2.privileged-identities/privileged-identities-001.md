# Human privileged identity

## 1. What is a human privileged identity?

A **human privileged identity** is the identity of a human user who has the capability to perform sensitive actions on systems, data, or access control mechanisms. In the context of PAM — Privileged Access Management, this identity must be managed so that administrative access is granted to the right person, for the right task, within the right scope, and can be traced and revoked.

A server administrator, a database administrator, an identity system manager, and a support engineer authorized to reset authentication factors can all use a privileged identity. The deciding factor is the **actual capability granted**, not the job title, account name, or whether the account contains the word `admin`.

For example:

- An account named `operator` allowed to modify access policies can carry very high privilege.
- A read-only account that can export an entire sensitive customer dataset still requires controls proportional to its impact.
- An engineer without direct production administrative access who can modify the production deployment pipeline may have an indirect impact path that needs evaluation.
- An account named `admin-training` with permissions only in an isolated lab environment has a different impact scope from an organization-wide identity system administrator.

Therefore, a list of "privileged users" should not be built solely by searching for administrative account names. It is necessary to identify people who can alter systems, access sensitive data, grant access to others, or weaken protection and recovery capabilities.

## 2. Distinguishing humans, identities, accounts, permissions, and sessions

These concepts are related but not interchangeable.

| Concept | Meaning in this lesson | Example |
|---|---|---|
| Human | The individual performing or accountable for an activity | An engineer on the operations team |
| Digital identity | Representation of that person in an identity management domain | Employee identity in the enterprise identity system |
| Account or principal | Entity used by a system to authenticate, assign permissions, or record activity | Personal account, dedicated administrative account, cloud platform principal |
| Role or group | Mechanism for bundling and assigning a set of permissions | Application operations group, database administration role |
| Effective permissions | Actual actions permitted after evaluating applicable mechanisms | Reading logs of an application, restarting a service, modifying access policies |
| Credential or token | Evidence or artifact used to authenticate and use an identity | Password, key, access token |
| Privileged session | An access context carrying sensitive permissions for a specific period | Administrative session through PAM or an API session using a temporarily activated role |

One human can have multiple accounts across multiple systems. Conversely, a shared target account in a legacy system can be used by multiple people through PAM. These two relationships mean that inventorying by account alone is insufficient to answer "who did what".

The chain that must be understood and correlated is:

```text
Specific human
    -> Authenticated personal identity
    -> Account or principal used
    -> Role / group / effective permissions
    -> Session and actions on target resource
```

This is a conceptual model, not a mandatory technical flow identical across every platform. Some systems use a separate administrative account; others allow a personal identity to assume a temporary role. The core requirement is maintaining a boundary around privilege usage and linking activities back to the initiator.

### Successful login does not answer the privilege question

**Authentication** answers which identity is accessing and whether login conditions are met. **Authorization** decides what that identity is allowed to do on which resources.

MFA increases confidence in authentication but does not automatically narrow permissions. A properly authenticated person can still be over-privileged, make mistakes, or have their session hijacked. Therefore, managing human privileged identities must combine identity protection with managing effective permissions and in-session activity.

## 3. Distinguishing human privileged identities and machine identities

PAM must manage both humans and machines. However, the usage patterns and lifecycles of the two groups differ.

| Criterion | Human privileged identity | Workload or service identity |
|---|---|---|
| Primary actor | An individual performing a task | Process, application, automated job |
| Access context | Administration, incident response, support, maintenance | Operational functions of software or infrastructure |
| Accountability linkage | Linked to person, job role, and session | Linked to workload, service owner, and execution run |
| Common grant conditions | Business need, appropriate authentication, risk-based approval, time limit | Workload identity, resource policy, runtime environment, job lifecycle |
| Key lifecycle changes | Onboarding, role transfer, contract end, offboarding | Deployment, replacement, migration, service decommissioning |
| Typical risks | Phishing, privilege abuse, privilege accumulation, lost device or session | Hardcoded secrets, shared credentials, broad permissions, compromised workload |

An administrator running a script under a personal identity is still using human privilege, even if the operation is automated. Conversely, a scheduled task running under a dedicated application identity is workload activity, even though a human is its owner.

It is necessary to distinguish the **owner of a service identity** from the **person directly using that identity**. Having a responsible person's name on record does not turn a service account into a personal account. If service credentials are used by multiple people for ad-hoc administrative logins, the organization blurs the boundary between the two identity types and makes traceability difficult.

An API token created by an administrator also needs to be classified by usage. A token serving personal operations must be managed within that person's access lifecycle; a token meant for automated tasks needs an appropriate workload identity mechanism, avoiding unclear dependence on an employee's account.

## 4. Groups of people who may use privileges

The list below helps expand inventory beyond the operating system administration group.

| Group or function | Potential sensitive capabilities | Points to inspect |
|---|---|---|
| OS, network, and platform administrators | Installing software, modifying configuration, controlling connectivity, managing servers | Host scope, environment, ability to access secrets and other systems |
| Database administrators | Reading or modifying data, managing accounts, changing backup configuration | Sensitive data, data export permissions, ability to disrupt recovery |
| Identity system administrators | Creating accounts, modifying groups, resetting authentication, assigning roles | Ability to impersonate or escalate privileges of many identities |
| Cloud and virtualization platform operators | Creating resources, assigning identities, changing policies, accessing VMs | Permissions across multiple accounts, tenants, or administrative domains |
| Development, release, and DevOps engineers | Modifying deployment code, configuring pipelines, releasing applications | Ability to execute code under production identities or retrieve secrets |
| Support staff and application administrators | Resetting accounts, changing business configuration, accessing user records | Impersonation permissions, sensitive data, actions affecting many users |
| Security personnel and PAM administrators | Modifying control policies, managing vaults, handling alerts | Ability to disable controls, retrieve credentials, modify or delete evidence |
| Backup and recovery managers | Restoring data, deleting copies, modifying retention policies | Ability to destroy both data and recovery options |
| Contractors, specialists, or vendors | Time-bound and task-bound support access | Specific individual using access, contract duration, access scope, and revocation |

Not everyone in a group needs the same level of access. Job title is an input for reviewing need; permissions must adhere to actual tasks and assigned scope.

### Indirect privileges must also be identified

Consider whether a person can:

- Add themselves or others to a privileged group.
- Reset the password or authentication factor of a stronger account.
- Read credentials, issue tokens, or use a mechanism to switch to another identity.
- Modify a script, plugin, configuration, or pipeline that will execute with high privilege.
- Alter policy enforcement points, disable monitoring, or change approval mechanisms.
- Control where sensitive system data is stored or restored.

Not every permission listed above leads to the same consequence on every system. Execution conditions and related constraints must be evaluated. However, ignoring them because "this person has no direct admin role" creates an incomplete picture of privilege.

## 5. Designing identities for daily work and administration

### 5.1. Restricting privilege usage to the right context

An administrator still performs many tasks that do not require privilege: reading documentation, internal communication, writing code, or tracking support tickets. Keeping high privilege active across all activities increases the chance of administrative credentials or sessions being exposed where unnecessary.

Two common models are:

| Model | Usage pattern | Requirements to ensure |
|---|---|---|
| Separate administrative account | A person has a standard account and a separately managed administrative account | Both accounts are linked to the same human; restrict use of the admin account outside admin tasks |
| Personal identity receiving temporary privilege | User activates or receives sensitive roles when needed | Grant conditions, duration, scope, and expiration are clearly controlled |

Both models can be combined. A uniform rule on the number of accounts should not be forced across every platform. Select a context-separation approach that the system can genuinely enforce and the organization can manage across the full lifecycle.

Having two accounts does not automatically establish a boundary if both share credentials, log in from unsuitable environments, or carry standing high privileges.

### 5.2. Least privilege: granting access by task

For human privileged identities, least privilege means clearly defining:

1. Which person needs to perform which task.
2. Which actions are necessary for that task.
3. Which resources, environments, and data those actions apply to.
4. Whether access is needed continuously or only per request.
5. Which paths could expand privileges beyond the task.

For example, an application on-call engineer may need to view status and restart a service. This need should not default to permissions to modify the identity system, read every application's secrets, or open a full-privilege shell on every server.

Read operations also require evaluation. Permission to read logs can expose personal data, tokens, or sensitive operational details if the application logs improperly. Read scope must align with need and how data is protected.

### 5.3. JIT and JEA

**JIT — just-in-time access** limits when and for how long privileges can be used. For example, an operator requests access to handle a group of resources during a specific maintenance window instead of holding that access permanently.

**JEA — just-enough administration** limits administrative actions to the exact capabilities needed. For example, an endpoint only allows checking status and restarting a designated service rather than permitting arbitrary command execution.

When both approaches are combined, a person neither retains high privileges outside actual need nor holds broader permissions than the task requires during the granted window.

The right to request privilege must also be governed. If a person can self-select any role, self-approve, and continuously renew, merely labeling the process JIT does not ensure privileges are properly constrained.

### 5.4. Risk-based separation of duties

For high-consequence operations, the requester, approver, policy changer, and evidence reviewer should not have those powers consolidated into one person without oversight.

Not every operation requires multi-level approval. Select mechanisms proportional to risk and operational capability. What must be avoided is a single individual being able to self-escalate privileges, use them, and then erase traces without independent control.

## 6. Protecting authentication and credential usage

Privileges are only properly constrained when identities and sessions are also protected. Points to consider include:

- Authentication mechanisms strong enough for the task's sensitivity; prefer phishing-resistant options when supported by the platform and deployment model.
- Tight management of registration, modification, and recovery of authentication factors.
- Device and access environment conditions suitable for administrative activity.
- Restricting storage or use of administrative credentials in notes, source code, chats, or unmanaged tools.
- Managing sessions, tokens, and credentials issued after login.
- Monitoring login events, privilege activations, and changes to relevant authentication mechanisms.

Account recovery can be a critical privileged path. If someone can bypass strong authentication via a weak support process, protecting the primary login flow alone will not suffice.

### Role of the vault in human access

When properly integrated, a vault and session broker can allow users to operate a target account without directly knowing the password. PAM controls credential issuance or usage and links the session to a personal identity.

This helps reduce password copying and supports credential rotation. However:

- Anyone with permission to read credentials can still retrieve them if policy permits.
- A valid session can still be abused within its granted scope.
- Direct login paths outside PAM can bypass part of the controls.
- Rotating a password does not mean all prior tokens or sessions have been invalidated.
- Vault administrator accounts and secret-issuance policies are themselves privileges requiring control.

Credentials must be rotated and revoked according to the target system's mechanisms, taking dependencies into account. Shared accounts should not be handled by arbitrarily changing passwords without knowing which services or users still depend on them.

## 7. Inventorying human privileged identities

A useful inventory must answer "who has what privileged capabilities, where, why, and until when". Never store actual passwords, private keys, or tokens in inventory records.

| Information group | Details to know |
|---|---|
| Human linkage | Stable personal identifier, unit or vendor, employment status |
| Accounts and identity domains | Associated principals, source systems, target admin accounts if any |
| Business need | Task, resource owner, and justification for access |
| Effective scope | Roles, groups, resources, environments, data, and notable indirect privileges |
| Access pattern | Standing, on-demand, via PAM, via API, or other path |
| Lifecycle | Start date, end date if applicable, review and revocation conditions |
| Access controls | Authentication requirements, risk-based approval, device or connection conditions |
| Credentials and sessions | Reference to managed object, issuance and revocation mechanism; no secret values |
| Accountability | User, approver, or owner accountable for the access scope |
| Evidence | References to requests, grant decisions, reviews, and related logs |

Conceptual record example for a personal identity:

```json
{
  "personRef": "person-042",
  "identityType": "human",
  "principalRef": "idp:operator-042",
  "privilegedContext": "payments-production-operations",
  "resourceScope": ["payments-production-service-group"],
  "allowedTasks": ["read-service-status", "restart-designated-service"],
  "grantMode": "time-bound",
  "requestRef": "change-208",
  "resourceOwnerRef": "team-payments",
  "accessEndsAt": "2026-12-01T10:00:00Z"
}
```

This is an illustrative data example, not a schema or configuration directly applicable to a PAM product. Task-description fields also do not enforce permissions on their own; they must be mapped to the target system's actual authorization mechanisms and constraints.

An account with a clear owner can still be over-privileged. Conversely, an account with a narrow policy whose user cannot be identified creates obstacles for investigation and revocation. Both human linkage and permission scope must be managed.

## 8. Privilege lifecycle of a human user

### 8.1. Onboarding or starting a task

Before granting access, verify the recipient, purpose, resource scope, and owner approval. For contractors or external personnel, link access to the specific task and the contract or support engagement duration.

Accounts or roles should be provisioned based on specific needs. Copying an entire group membership from a tenured colleague easily carries over privileges accumulated across many past tasks.

### 8.2. Requesting and using privilege

A reference flow:

```text
User states task and required access scope
    -> System verifies identity, conditions, and eligibility to request
    -> Approval if required by task policy
    -> Grant role or open session with appropriate constraints
    -> Record actions and link to the request
    -> End privilege / session according to defined mechanism
```

Each step may be automated or involve human participation depending on the task. What matters is that granted permissions match the request, the recipient cannot self-expand scope outside policy, and activity leaves an appropriate audit trail.

### 8.3. Team transfer or role change

Someone transferring from the database team to an application team may need new permissions while no longer needing legacy database administration rights. Only adding new permissions without reviewing old ones causes privileges to accumulate over time.

Nested groups, unexpired temporary roles, permissions on target systems, personal tokens, and previously granted exceptions must all be examined. One should not check only a group list in a central system and assume all permissions have been updated.

### 8.4. Ending an assignment or leaving the organization

Revocation must cover associated identities, ability to request privilege, active roles, personal credentials, tokens, sessions, and access paths on target systems.

Disabling a central account may block new logins without necessarily terminating existing sessions or invalidating all tokens. It is necessary to understand the actual behavior of each system and record when revocation takes effect.

If the person knew shared credentials, consider credential rotation and handle dependencies. If an automated task is running under the departing person's personal token, migrate it to an appropriate workload identity mechanism instead of keeping a personal account alive indefinitely.

### 8.5. Ongoing reviews during employment

Reviews must not merely ask "is the account still active" but confirm the business need for each permission scope. Resource owners and those who understand the task must have enough information to decide whether to retain, reduce, or revoke.

Lack of observed usage over a period is a signal to review, not automatic proof that the permission is no longer needed. Standby access for a rare task may still be valid, provided it has clear justification, scope, and activation conditions.

## 9. Shared target accounts and emergency access

### 9.1. When legacy systems force shared administrative accounts

Some systems only offer a shared target administrative account or have integration limitations. Until personal accounts at the target become feasible, PAM can help control usage.

Essential points include:

- Each person authenticates with a personal identity before being granted access.
- Record who requested, approved scope, usage timestamp, and corresponding session.
- Prevent users from knowing or copying target credentials when integration allows.
- Control concurrent access or establish mechanisms linking individuals clearly to activities.
- Restrict direct paths to use the target account outside the workflow.
- Rotate credentials and verify revocation capability according to what the system supports.

If a shared password has already been disclosed to multiple people and they can log in outside PAM, a vault checkout record alone is insufficient to prove exactly who performed each action.

### 9.2. Emergency access

Emergency access, often called **break-glass access**, serves situations requiring recovery or system intervention when normal access flows cannot meet the need. This remains a form of privilege that must be governed.

Define in advance:

- Which situations justify use and who is authorized to activate it.
- The permission scope needed for recovery.
- How credentials are stored, issued, and used when a dependent component fails.
- How the user, timestamp, and actions are recorded even when part of the infrastructure is unavailable.
- Access termination, credential handling, and post-use activity review.

Design must account for real usability during a system outage while avoiding turning emergency accounts into lightly monitored day-to-day administration paths.

## 10. Activity traceability and audit evidence

For human privileged identities, a central question is: **can a sensitive action be linked to a personal identity, a granted scope, and a work context?**

A useful evidence chain includes:

| Milestone | Evidence to correlate |
|---|---|
| Authentication | Identity, timestamp, method, and appropriate authentication outcome |
| Access request | Task, resource, role or action, duration, request ID |
| Grant decision | Policy or approver, approved scope |
| Session or token creation | Target principal, privilege context, timestamp, and correlation ID |
| Action execution | Target resource event, operation, outcome, and affected object |
| Termination or revocation | Reason, timestamp, actual state of permissions and sessions |
| Review | Decision to retain, modify, or remove access along with accountable person |

Session correlation IDs, user identifiers, and consistent timestamps help reconcile logs from the identity system, PAM, and target resources. Not every operation appears in session video recordings; APIs, background jobs, and other administrative tools may require separate log sources.

Logs must be protected from unauthorized modification or deletion. At the same time, evidence should not contain passwords, tokens, or sensitive data beyond necessary tracking purposes. If session recordings might capture sensitive content, appropriate access controls and handling mechanisms must protect the evidence itself.

Linking activity to a personal account supports accountability but does not by itself prove the individual intentionally performed every operation. When identity or session compromise is suspected, investigations must examine additional corroborating evidence.

### Signals to review

- A person requests or uses privilege outside their familiar task scope.
- Authentication factors change near the time sensitive privileges are activated.
- A session accesses multiple resources outside the assigned group.
- Bulk secret reading, self-granting additional permissions, or altering monitoring occurs.
- An account that changed roles or whose contract ended continues using privileges.
- Target logs record administrative activity without a corresponding request or session in the expected PAM flow.

These signals require contextual analysis. An unusual activity alone is not enough to conclude an attack occurred, but it can justify verification, privilege restriction, or containment per incident response procedures.

## 11. End-to-end example: production operations engineer

Lan is a new engineer on the payment application operations team. Her current task is checking the status of and restarting a production service when an appropriate incident ticket exists.

### An approach prone to issues

For convenience, the team adds Lan to the global administrator group across all servers and sends her the shared target account password. The access has no review date and remains active after her on-call rotation ends.

This design creates multiple issues:

- Privileges exceed the necessary task, application, and duration.
- A password that has been disclosed and can be copied is hard to revoke thoroughly.
- Logs showing only the shared target account are difficult to tie reliably to a specific individual.
- If Lan transfers teams or leaves, finding all undocumented permissions and dependencies becomes necessary.
- If Lan's identity or device is compromised, the blast radius can extend beyond the payment service.

### Design aligned with human privileged identity

| Component | Illustrative design |
|---|---|
| Personal linkage | Use Lan's personal identity and record associated administrative principals |
| Resource scope | Only the assigned production payment service group |
| Action scope | View status and restart the designated service via an appropriately restricted mechanism |
| Access conditions | Appropriate authentication and environment conditions; work request and approval when policy requires |
| Duration | Time-bound grant per incident ticket; do not retain broad admin roles outside need |
| Target credential | Managed by PAM when platform supports; minimize exposing password to the operator |
| Evidence | Correlate Lan's identity, request, effective role, session, and service events |
| Task completion | Revoke permissions and handle sessions per actual mechanism; re-review upon role change |

Even with narrow permissions, restarting at the wrong moment can still cause disruption. Coordination with application operating conditions, fault tolerance, and incident handling procedures is still required.

### When Lan's identity is suspected of compromise

The response team needs to identify active permissions and sessions, restrict the ability to obtain additional privileges, terminate related access per supported mechanisms, and preserve evidence.

If credentials or secrets might have been read, assess the related scope and revoke accordingly. If an attacker created new permissions, disabling the initial account alone will not necessarily remove that access path.

The example shows that managing human identities goes beyond creating a named account. It requires tracking the entire relationship between people, permissions, credentials, sessions, and resources across the work lifecycle.

## 12. Common mistakes

| Practice | Resulting issue | Direction for correction |
|---|---|---|
| Inventorying only groups with admin in the name | Misses indirect privileges, sensitive data reads, or identity reset capabilities | Inventory by effective capability and privilege grant paths |
| Treating named accounts as sufficient traceability | Fails to correlate with target accounts, tokens, or shared sessions | Maintain the correlation chain from human to resource activity |
| Using an admin account for all daily tasks | Increases exposure duration and surface of privilege | Separate contexts and grant privileges only when needed |
| Copying all permissions from a peer | Carries over excessive or accumulated privileges | Grant by task, resource, and duration |
| Protecting login while ignoring account recovery | Creates a bypass around authentication controls | Govern registration, changes, and recovery of authentication factors |
| Giving vendors a single shared identity across individuals | Difficult to identify the user and revoke individuals | Link access to specific people and engagement duration |
| Assuming role expiration ends all access | Sessions or tokens may remain valid | Identify and handle each permission, session, and credential type |
| Keeping a departed employee's account so automated jobs keep running | Blurs accountability and blocks revocation | Migrate jobs to an appropriate workload identity |
| Assuming PAM administrators need no separate controls | Concentrates ability to grant access, retrieve secrets, or alter evidence | Separate duties and protect PAM platform administration |

## 13. Identification and design exercise

Consider four scenarios:

1. A support agent can reset MFA for identity system administrators.
2. An engineer cannot log into production but can edit a pipeline running with the production deployment role.
3. A vendor uses a shared account to support multiple applications with no expiration date.
4. A database administrator transferred to another team but still holds a personal token accessing the old database.

For each scenario, answer:

- What are the user, principal, and privilege mechanism?
- Which direct or indirect permission makes this scenario sensitive?
- Which scope needs restriction: actions, resources, data, duration, or ability to grant further access?
- What evidence must be linked for traceability?
- Upon task completion or suspected compromise, which objects must be revoked?

Hint: the first scenario involves control over another identity; the second involves indirect code execution privilege; the third lacks personal linkage and lifecycle boundaries; the fourth shows a job change not fully reflected in target credentials and permissions.

## 14. Key takeaways

Human privileged identities must be managed based on the real human, effective capabilities, and usage context. Account names, job titles, or a single MFA login are insufficient to ensure privileges are properly controlled.

A complete PAM design must know who holds privilege, why they need it, what it can impact, how long it lasts, and how activity is recorded. Inventory, least privilege, JIT/JEA, credential management, session monitoring, and revocation must all serve that management chain.
