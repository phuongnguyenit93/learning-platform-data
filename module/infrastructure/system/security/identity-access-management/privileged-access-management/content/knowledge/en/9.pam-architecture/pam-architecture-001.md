# PAM vault

## Lesson objectives

In the **PAM Architecture** chapter, the PAM vault is the component that stores and controls the use of privileged credentials. A credential may be an administrative account password, an access key, or authentication data for a service account. It is part of a **Privileged Access Management (PAM)** system used to control privileged access to administrative accounts, service accounts, and sensitive infrastructure.

A vault is valuable when the organization knows who owns a credential, where it is used, who can use it, how to change it, and how to prove what happened. Storing secrets in an encrypted repository only solves part of the problem.

After this lesson, you can:

- Explain the role and responsibility boundaries of a PAM vault.
- Identify the components, data flows, and trust boundaries around the vault.
- Distinguish between secret retrieval, checkout, time-bound credential issuance, and brokered connections.
- Design the credential lifecycle of onboarding, usage, rotation, revocation, and offboarding from management.
- Analyze synchronization failures with target systems, availability requirements, and recovery.
- Identify the evidence that must be retained for auditing and incident response.

## 1. What problem does a PAM vault solve?

Suppose an operations team shares the administrative password for a production database. The password is copied onto personal laptops, deployment tools, and internal documents. When someone leaves or changes roles, the organization does not know which copies remain, who logged in, or which services will break if the password is changed.

A PAM vault brings credentials into a control loop with clear ownership and policy:

1. Identify the account, target system, and responsible party.
2. Store the credential under appropriate protection mechanisms.
3. Allow only eligible identities to retrieve or use it.
4. Tie usage to a specific request, session, or workload.
5. Change the credential according to policy and risk events.
6. Track the outcome on the target system and retain evidence.

**What needs protection is not just the secret value, but also the ability to use the privileged account.**

Someone who cannot read a password but can ask a broker to execute arbitrary administrative commands still holds significant privilege. Therefore, the architecture must consider both the path to retrieve a secret and the path to use a secret on behalf of a requester.

### General secrets store vs. PAM vault

A general-purpose secrets store and a PAM vault may have overlapping functions. The difference to evaluate lies in the practical capabilities of the solution:

| Capability | Question to answer |
| --- | --- |
| Secret storage | How are the data and backups protected? |
| Target account management | Does it know which account and system the credential belongs to? |
| Usage control | Does it restrict the requester, resource, purpose, and time? |
| Rotation | Does it change the credential on the target and verify the result? |
| Session brokering | Can it establish connections without giving the credential to the user? |
| Traceability | Does it link the originating identity to usage on the target? |
| Recovery | Can it handle cases where the vault and target system are out of sync? |

You should not infer all capabilities from a product name. A session broker, rotation engine, or approval system may be separate components integrated with the vault.

## 2. What objects does a vault manage?

A managed credential record usually requires more than a name and a password.

| Information group | Example | Meaning |
| --- | --- | --- |
| Target account | Administrative account on database A | Identifies the principal that actually holds privileges |
| Target usage | Production database cluster A | Prevents using the credential against the wrong resource |
| Secret or reference | Protected password, key reference | Provides the required authentication capability |
| Owner | Data operations team | Responsible for business need and changes |
| Access policy | Eligible request groups, approval conditions | Controls who is allowed to use it |
| Lifecycle | Version, last rotated time, verification status | Tracks which credential is currently valid |
| Dependencies | Jobs, applications, or brokers using it | Assesses the impact of rotation |
| Evidence | Request ID, events, target outcome | Supports auditing and investigation |

Metadata can also be sensitive. A list of administrative accounts, target addresses, and relationships between systems helps an attacker understand infrastructure structure even before reading any secrets.

Not all authentication material needs to be stored in an exportable form. With an appropriate design, a private key can reside inside a key-protection component and only allow signing operations. The vault then manages the corresponding policy, reference, or lifecycle, depending on platform capabilities.

## 3. Architectural overview

A conceptual model may consist of the following components:

~~~mermaid
flowchart TD
    Human[Operator] --> Access[PAM access portal]
    Workload[Application or pipeline] --> API[Secret access API]
    IdP[Identity provider] --> Access
    Identity[Workload attestation source] --> API
    Access --> Policy[Policy and approval]
    API --> Policy
    Policy --> Vault[PAM vault]
    Keys[Key management component] --- Vault
    Vault --> Broker[Session broker]
    Vault --> Rotation[Rotation orchestrator]
    Broker --> Target[Target system]
    Rotation --> Target
    Vault --> Audit[Protected audit sink]
    Broker --> Audit
    Rotation --> Audit
~~~

The diagram illustrates logical responsibilities; each block does not have to be a separate server or product.

### 3.1. Access portal and API

These are the entry points receiving requests from users or workloads. They must authenticate identities, validate requests, constrain scope, and create an audit trail.

Human and machine access authenticate differently. Operators may require multi-factor authentication and device conditions. Workloads need an identity bound to their runtime environment and task, rather than sharing an employee's account.

### 3.2. Policy and approval engine

This component decides which requests are accepted based on identity, resource, action, time, and other conditions.

Approval is one condition of an access decision. It does not replace checking the requester's permissions or protecting the credential after issuance.

### 3.3. Secret storage core

The vault core protects credential data and manages versioning, access permissions, state, and required operations. Administrative permissions over the vault itself must be evaluated separately from permissions to read or use individual secrets.

### 3.4. Connector and rotation engine

Connectors perform operations against target systems: checking accounts, changing passwords, or verifying a new credential. Because they can reach powerful accounts on targets, connectors are sensitive components requiring least privilege and appropriate network scoping.

### 3.5. Session broker

The broker uses the credential to establish a session on behalf of an authorized user. Depending on the solution, it may support session recording, connection restrictions, or specific action controls.

You must verify broker capabilities per protocol. Do not assume every session is fully recorded or every command is granularly controlled.

### 3.6. Key management and audit sink

Keys protecting the vault and activity evidence have their own lifecycles. If someone who controls the vault can also easily obtain all keys and delete all trails, the separation drawn on the diagram has not yet created a useful security boundary.

## 4. Separating planes of responsibility

The architecture can be split into three groups for analysis:

| Group | Functions | Risks to consider |
| --- | --- | --- |
| Control | Edit policies, add accounts, approve requests, configure connectors | Someone could grant themselves access or redirect targets |
| Credential usage | Return secrets, issue credentials, establish sessions, change passwords | Secret theft or out-of-scope usage |
| Evidence | Record requests, changes, outcomes, and sessions | Trail deletion or exposure of sensitive data |

This is a way to analyze responsibilities; it does not mean the three groups are always physically deployed separately.

Several indirect permissions must also be treated as privileged:

- Editing a policy to grant oneself read access.
- Pointing a connector to an attacker-controlled address.
- Modifying the code or configuration of the rotation engine.
- Restoring a backup into an environment where data can be extracted.
- Modifying the broker to harvest credentials during use.
- Disabling audit feeds before performing an operation.

Least privilege must cover these capabilities, rather than restricting only the "view password" button.

## 5. Protecting secrets and encryption keys

### 5.1. Data encryption and key protection

The vault must protect data at rest and over the relevant transit paths. However, encryption alone does not protect data when a component already authorized to decrypt is compromised.

An envelope encryption model is commonly used to explain key separation:

~~~text
Credential
    |
    | encrypted with data key
    v
Encrypted data

Data key
    |
    | protected by wrapping key
    v
Protected data key
~~~

The exact key hierarchy depends on the solution. A KMS or HSM can help protect keys and restrict key export, but you must verify how the system actually uses them.

Important architectural questions:

- Which components are authorized to request decryption?
- Who can modify policies of the key management component?
- When the key source is unavailable, which functions still work?
- Which keys and state are required to restore a backup?
- How are old keys handled while data or backups still depend on them?

**Rotating the vault's encryption keys and rotating passwords on target systems are two different things.** Changing the key protecting stored data does not invalidate a password that has already been copied out.

### 5.2. Secrets can still appear during use

Credentials can appear in memory, environment variables, temporary files, process arguments, or logs if integration is done improperly. The architecture must minimize plaintext exposure scope and lifetime, while controlling places where copies can be created.

Do not log password values, tokens, private keys, or response bodies containing secrets to audit logs "for easier investigation." Log reference identifiers, versions, and operation outcomes instead.

If a secret is sent down to a user's machine, the vault can no longer be considered the only place holding that secret.

## 6. Ways of using credentials

### 6.1. Direct retrieval

A user or application receives the credential value and connects directly to the target.

This approach may be necessary for some systems, but it creates additional copies outside the vault. You must identify who received it, which version they received, where it is used, and when the credential truly expires.

Read permission should be distinct. Someone allowed to initiate a session does not necessarily need to view the password.

### 6.2. Controlled checkout

Checkout records that a person received or used a credential for a period of time. Some implementations may limit concurrent users or rotate the password upon check-in.

Distinguish between:

- Checkout timeout in PAM.
- The credential on the target system having been changed or revoked.
- Sessions opened with that credential having ended.

These three events do not happen simultaneously by default. A user clicking "check in" does not render the copy they already know useless if the target still accepts the old credential.

### 6.3. On-demand and time-bound credentials

If the platform supports it, the system can create a dedicated account or credential for a request and revoke it on a defined lifecycle.

Check where the expiration is enforced. An expired lease record in the vault is insufficient proof that privileges on the target have ended, especially if the revocation operation failed or a previously established session remains open.

### 6.4. Brokered connections

The user requests a session; the broker retrieves the credential and connects to the target system without actively displaying the secret to the user.

The benefit is reducing the need to distribute credentials to workstations. However:

- The broker becomes a critical point requiring strict protection.
- Sessions still need to be scoped to the task and resource.
- Users with administrative capabilities inside the session can create new access paths.
- Credentials can still leak through protocols, applications, or misconfigurations.

Do not equate "not displaying the password" with "unable to abuse privileges."

## 7. Example access flow for an operator

An engineer needs to troubleshoot an issue on production database A.

~~~mermaid
sequenceDiagram
    participant U as Engineer
    participant P as PAM Portal
    participant V as Vault
    participant B as Broker
    participant D as Database A
    participant A as Audit
    U->>P: Request task-scoped access
    P->>P: Authenticate and evaluate policy
    P->>A: Log request and decision
    P->>B: Authorize scoped session launch
    B->>V: Request credential for target A
    V->>V: Verify broker permissions and context
    V-->>B: Provide credential via protected mechanism
    B->>D: Establish session
    B->>A: Log correlation of user, request, and session
    D-->>B: Connection result
    B-->>U: Authorized work channel
~~~

This flow must preserve the link between the engineer's identity and the target account. If the database only sees a shared account, PAM must maintain corresponding evidence to distinguish sessions.

Even when using a broker, the database account still needs appropriate permissions. Using a full-privilege administrative account for every task only centralizes the credential; it does not enforce least privilege at the target.

When the task ends, responsibilities must be defined for closing the session, revoking temporary privileges, and handling the credential per policy. Do not assume closing the user interface terminates all connections.

## 8. Access permissions and separation of duties

A conceptual matrix helps clarify required permissions:

| Role | Typically required capabilities | Capabilities to separate or control independently |
| --- | --- | --- |
| Session requester | Request access to the right account and target | View secrets, edit policies, modify connectors |
| Approver | View context and decide within authority | Approve own requests if prohibited by policy |
| Account owner | Confirm business need, dependencies, and rotation schedule | Read all secrets in the vault |
| Broker | Retrieve or use credentials for authorized sessions | Browse the vault or access all accounts |
| Rotation engine | Change and verify credentials within managed scope | Open interactive sessions outside its task |
| Auditor | View required evidence | Read credential values or modify events |
| Platform administrator | Operate assigned components | Escalate self to user of all target accounts |

This matrix is a design starting point, not a guarantee that every product supports those exact roles.

Separation of duties must account for permissions on the operating system, backing database, deployment platform, backups, and key management system. An infrastructure administrator may have indirect paths to stored data or decryption processes.

For high-impact credentials, independent controls may be needed for policy changes and emergency access. Implementation must align with real operational needs.

## 9. Lifecycle of a managed credential

### 9.1. Inventory and onboarding

Before onboarding an account into the vault, determine:

- Is the account still needed, and what privileges does it currently hold?
- Who is the owner and who uses it?
- Where is the credential currently stored or distributed?
- Which applications, jobs, and workflows depend on it?
- How does the target system allow changing and verifying the credential?
- Are any emergency or recovery procedures tied to it?

Importing a widely used password into the vault does not eliminate old copies. The onboarding plan must address migrating users and applications to the new path, then rotating or revoking the old credential once dependencies are under control.

### 9.2. Storage and policy assignment

The record needs an owner, scope, permitted usage patterns, verification mechanism, and rotation requirements. Do not assume every account in the same folder has the same sensitivity level.

### 9.3. Usage

Every usage path needs permission checks, appropriate context, and an audit trail. Avoid retrieving the entire vault just to perform a narrow task.

### 9.4. Rotation and verification

Rotation must update the credential on the target, protect the new value, verify state, and handle dependent consumers. An operation returning success in the vault does not prove services have switched to the new version.

### 9.5. Revocation and offboarding

When an account is no longer needed, cleanup must occur on the target system, access paths, active sessions, and related credentials.

**Deleting a record in the vault does not delete the account or revoke privileges on the target.** Conversely, deleting a record too early can lose information needed for revocation and investigation.

Evidence must be retained per applicable policy even after the credential has been decommissioned.

## 10. Rotation is a synchronization problem with target systems

The vault and the target system are usually not inside the same atomic transaction. A password change can succeed on the target, yet connectivity drops before the vault records the result.

Therefore, do not design state with only "success" or "failure."

An illustrative state model:

~~~text
Current version verified
              |
              v
Preparing change
              |
              v
Applying on target system
              |
              +--> Uncertain outcome --> Controlled reconciliation
              |
              v
Verifying new credential and dependencies
              |
              v
New version verified
~~~

The new value must be protected throughout orchestration. Retaining old or new credentials for reconciliation must have explicit access controls and time limits, avoiding an unmanaged shadow store.

| Scenario | Risk | Architectural handling |
| --- | --- | --- |
| Target rotated successfully, vault failed to record | Vault may retain old value | Persist operation state, verify, and reconcile |
| Vault holds new value, target did not change | Users receive unusable credential | Do not publish verified status prematurely |
| Application not yet updated | Connection errors or service outage | Have a transition workflow and dependency checks |
| Two rotation engines rotate the same account concurrently | Final value does not match expected state | Exclusive per-account coordination and retry control |
| Target system locks account after multiple attempts | Loss of access and operational incident | Limit retries, classify errors, and stop on defined conditions |
| Rotation finished but old sessions remain alive | Old privileges may continue to be used | Handle session lifecycle per target mechanisms |

### Retries must be state-aware

Blindly retrying a password change can make state diverge further. The orchestrator must recognize in-flight operations, ambiguous outcomes, and cases requiring intervention.

A design may use operation IDs, versions, and appropriate locking to prevent two workers from concurrently writing different credentials. The specific mechanism depends on the system; what matters is preventing retries from causing unintended changes.

### Recovery should not resurrect a compromised credential

If rotation occurs due to suspected credential compromise, the recovery plan must evaluate the risk of continuing to use the old secret. Do not automatically roll back to a suspected compromised credential just to make a connectivity check succeed.

Reconciliation or resetting using a stronger account is also a privileged operation and must be controlled and logged.

## 11. Service accounts and the dependency problem

Service accounts typically do not have a human waiting to type in a new password. A single credential may be used by multiple processes with different execution schedules.

Clarify:

- Does the application fetch the secret at startup or during runtime?
- Does it hold persistent connections or cache credentials long-term?
- Does it support reloading without restarting?
- Is a multi-credential transition period supported?
- Who is responsible for confirming each dependent consumer has switched over?
- How will rare or long-interval scheduled runs be verified?

If the target system supports only one active password, design a transition workflow within that constraint. Do not assume both old and new versions can always remain valid simultaneously.

### Workload authentication to the vault

Applications must also authenticate before retrieving secrets. Placing a long-lived vault administrative token directly in source code merely relocates the root secret.

Where supported by the platform, use a workload identity bound to the environment and task, with short-lived attestation and narrow permissions. You still must verify the trust relationship: which workloads can obtain that identity and who can modify the workload.

In systems forced to use a bootstrap credential, manage its distribution, access permissions, and lifecycle as a privileged secret.

## 12. Vault, least privilege, JIT, and JEA

These mechanisms address different parts of the problem:

| Mechanism | Controlled aspect |
| --- | --- |
| Vault | Storage, distribution, usage, and lifecycle of credentials |
| Least privilege | Actions, resources, and conditions a principal is actually permitted |
| JIT | When and for how long privileges or access eligibility are active |
| JEA | Required operations permitted within a task scope |

For example, a vault holds the password of an account with full production administrative rights. Allowing password retrieval for only one hour time-bounds the secret-retrieval path; it does not prove that all administrative privileges end after one hour.

To achieve the goal, evaluate further:

- What permissions does the target account hold?
- Can the user create another credential or principal during access?
- How is the credential revoked or changed on the target?
- Are already-opened sessions bounded accordingly?
- Can a narrower account or task-specific tool be used instead?

A vault supports enforcing least privilege, but it does not replace authorization design on the target system.

## 13. Availability and failure behavior

The vault centralizes critical capabilities. A secure design without an operational plan for connectivity loss can drive users back to storing passwords in uncontrolled places.

### 13.1. Identify affected functions

Do not simply ask "is the vault up?" Evaluate individually:

- Can new requests be accepted?
- Can secrets be retrieved?
- Can new sessions be opened?
- Can active sessions continue?
- Can rotation or revocation run?
- Can evidence be recorded?
- Can administrative access to the PAM infrastructure itself be recovered?

Each function has its own dependencies on identity providers, networks, keys, data stores, brokers, connectors, and audit sinks.

### 13.2. Replication and consistency

Data replication alone does not guarantee every node can safely rotate credentials concurrently. The design must prevent two parties from orchestrating a change with inconsistent state.

Depending on the solution, this may rely on consensus, coordinator roles, locks, or equivalent mechanisms. Verify actual behavior during node-to-node network partitions, role failovers, or retries.

### 13.3. Caching introduces another security boundary

Caching can support some operational needs, but it also creates another place holding secrets. Define:

- Which secrets are cached and on which components?
- How are they protected and for how long do they persist?
- How are changed or revoked credentials handled?
- Is there an audit trail when operating in degraded mode?
- After connectivity recovers, how is state reconciled?

You cannot cache indefinitely and still assume vault revocations take effect immediately everywhere.

### 13.4. When audit is unavailable

Explicitly decide which operations must stop, which may continue conditionally, and where evidence is retained.

If certain critical operations are allowed to continue, there must be protected local buffering, alerting, resynchronization, and gap marking. Do not silently drop logs by default or declare everything must halt without considering recovery requirements.

## 14. Backup, recovery, and emergency access

### 14.1. Backups must restore usability

A copy of the data is insufficient without decryption keys, policy configuration, trust relationships, or required operational state.

Define:

- **RPO:** acceptable data loss, considering both credential and policy changes.
- **RTO:** target duration to restore required functions.
- Components and keys needed to decrypt data.
- Who is authorized to restore and which environment may receive the copy.
- How backups are protected against unauthorized reading, modification, or deletion.
- How restored secrets are checked to confirm they still match target systems.

An old backup may contain expired passwords. After restoration, do not treat records as verified merely because the data decrypts.

### 14.2. Avoid circular dependencies

For example: administrative credentials for the platform running the vault reside only inside the vault, while restarting the vault requires administering that platform. During an outage, both paths become unusable.

Map dependencies and prepare an appropriate emergency path. That path must be protected, restricted to specific users, clearly owned, and tested periodically.

If the emergency path still requires the very identity provider or component assumed to be down, it does not solve that scenario.

### 14.3. Break-glass is a lifecycle-managed process

Emergency access procedures must define:

1. Trigger conditions and accountable owners.
2. How users are verified when certain dependencies are down.
3. Permission scope and how access material is obtained.
4. How actions are recorded under degraded conditions.
5. Post-use review, revocation, or rotation.
6. How the system is returned to normal managed state.

Do not publish emergency credentials in runbooks. Documentation should reference the procedure and the protected storage location.

## 15. Audit and incident response evidence

A credential usage event should link the following objects where appropriate:

~~~text
Originating identity
      |
      v
Access request and decision
      |
      v
Credential record / version
      |
      v
Broker or credential recipient
      |
      v
Target account and target session / actions
~~~

Event groups to consider:

| Group | Evidence examples |
| --- | --- |
| Authentication | Identity, method, outcome, request source |
| Policy | Applied policy, evaluation result, approver |
| Retrieval or usage | Credential identifier, recipient, purpose, outcome |
| Administrative changes | Who modified permissions, connectors, targets, or configuration |
| Rotation | Operation ID, state, verification result, errors |
| Session | Originating identity, target account, timestamps, and session ID |
| Recovery | Operator, data used, reconciliation outcome |

Records must be protected and have sufficiently consistent timestamps for correlation. Correlation IDs tying requests and sessions avoid relying solely on temporal proximity when attributing actions.

Session recordings or transcripts may contain sensitive data. Control viewers, data exports, and retention lifecycles per applicable policy.

During incident response, determine which credentials were accessed, which identities used them, and which sessions remain open. Blocking vault read permissions cuts only one path; you still must address copied credentials, active sessions, and derived privileges created on targets.

Do not set a single fixed evidence retention period for all organizations in a conceptual design. Retention must satisfy operational, investigative, and applicable practical requirements.

## 16. Design example for a production service

An application A uses a dedicated database account. The operations team has rare maintenance needs. The initial design used the same administrative password for both the application and operators.

### 16.1. Purpose separation

Proposed design:

- The application account has only permissions serving A's functionality.
- The maintenance account is scoped appropriately for approved tasks.
- Workload A retrieves its credential via its own identity, restricted to A's record.
- Operators request sessions through PAM; secret viewing permission is not granted by default.
- The rotation engine may manage only designated accounts.
- Audit links the request, credential, and using session or workload.

If the system supports task-scoped credentials, evaluate that option. If it only supports static passwords, design transitions and rotation within practical limits.

### 16.2. Illustrative policy profile

This is a **design description, not a configuration directly applicable to a specific product**. The profile contains no secret values.

~~~yaml
managed_account:
  reference: production-app-a-database
  owner: application-a-operations
  target: database-a
  purpose: application-runtime

access:
  requester: application-a-workload
  allowed_use: retrieve-own-database-credential
  scope: one-managed-account
  human_secret_read: not-granted-by-this-policy

rotation:
  method: supported-target-connector
  dependencies:
    - application-a-runtime
  success_requires:
    - target-credential-verified
    - application-connectivity-verified
  uncertain_result: stop-and-reconcile

evidence:
  correlate:
    - requester
    - request-id
    - credential-version
    - rotation-operation-id
  record_secret_value: false
~~~

The "not-granted" statement in this profile only expresses policy intent. You must still check other policies and effective permissions to ensure no additional access paths exist.

### 16.3. Verification criteria

The design must demonstrate:

- Workload A can retrieve its own correct credential.
- Other workloads cannot obtain A's credential through paths within the test scope.
- The application continues performing valid functions after rotation.
- The old credential is handled per target mechanisms and transition plan.
- Operators can perform authorized tasks with traceable evidence.
- Password change errors do not cause the system to silently publish an incorrect state.
- Backup restoration includes verification and target reconciliation steps.

Verification should use appropriate environments or evaluation methods to avoid running unnecessary impactful operations on production.

## 17. Common design mistakes

| Mistake | Why it is problematic | Remediation |
| --- | --- | --- |
| Putting all passwords in a vault while keeping broad permissions | Secrets are centralized, yet privileges still exceed need | Review target permissions and separate usage purposes |
| Granting an admin vault token to a pipeline | One workload can impact the entire vault | Use narrow workload identities and policies |
| Sharing one account between applications and operators | Rotation, attribution, and revocation become entangled | Separate principals by purpose |
| Treating checkout expiration as credential invalidation | Copies may still work on the target | Tie to actual revocation or rotation mechanisms |
| Rotating without knowing dependent consumers | Can cause unexpected service outages | Inventory, verify, and coordinate transitions |
| Blindly retrying password changes during connectivity loss | Can cause state drift or account lockout | Detect ambiguous outcomes and reconcile |
| Backups without a key management plan | Data exists but cannot be restored | Test restoration of all required dependencies |
| Emergency path depending on the failing service itself | Unusable when needed | Design per dependency-failure scenario |
| Assuming a broker prevents all abuse | Users can still perform powerful actions | Control target permissions, sessions, and tasks |
| Logging secrets to aid investigation | Creates new credential exposure paths | Use references and secret-free evidence |

## 18. Self-assessment exercise

A team put a database administrative password into a vault and allowed checkout only for a limited window. Applications still use that same account. The password is rotated on schedule, but there is no complete list of dependent applications. Vault backups can be restored, while decryption keys are managed by the same identity provider the vault uses for authentication.

Answer the following:

1. Which privileges remain uncontrolled by checkout alone?
2. Why might rotation cause a service outage?
3. What must be verified to confirm backups are usable if the identity provider is lost?
4. When password compromise is suspected, is blocking vault access sufficient?
5. Which evidence helps determine who used the shared account?

### Analysis hints

**Regarding privileges:** the administrative account still has broad scope. Checkout expiration does not automatically revoke credentials or terminate sessions on the target. Also consider permissions to create accounts, keys, or alternate access paths.

**Regarding dependencies:** applications may hold the old credential, read it only at startup, or run on long schedules. Without knowing all consumers, rotation impact cannot be assessed.

**Regarding recovery:** verify how keys, recovery identities, and component access work when the normal identity provider is unavailable. Decrypting a backup must also be accompanied by reconciling credentials with targets.

**Regarding incidents:** handle the credential and sessions on the target system, and inspect actions already taken. Blocking new vault requests does not address copies already retrieved.

**Regarding evidence:** correlate the requester identity, grant decision, retrieval or broker session, credential version, and target logs. Logging only the shared account name limits user attribution.

## 19. Key takeaways

- A PAM vault manages both credential protection and credential usage paths within a PAM system.
- Secret read permissions, brokered usage permissions, and policy administration permissions are distinct capabilities.
- Data encryption must be paired with protection of keys, decryption components, backups, and data during use.
- Rotation is a coordinated process across the vault, target systems, and dependencies; ambiguous outcomes must be handled.
- Lease expiration, checkout expiration, or loss of vault access does not automatically prove target credentials and sessions have been revoked.
- Least privilege, JIT, and JEA must be enforced on actual capabilities, not merely on the secret-retrieval interface.
- A complete architecture requires availability, recovery, emergency access, and correlatable evidence.
