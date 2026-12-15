# Human access to keys

In a cryptographic key management system, humans need to operate, troubleshoot incidents, approve changes, and inspect audit evidence. However, an administrator's permissions over a KMS/HSM system can directly affect the confidentiality, integrity, and availability of data. Someone with permission to call a decrypt operation can read protected data; someone with permission to sign can produce valid signatures; someone with permission to modify policies can expand permissions for themselves; someone with permission to destroy keys can render data unrecoverable.

Therefore, **human access to keys** must be designed as a set of purpose-bound permissions tied to an individual identity, time limit, approval workflow, and audit evidence. The goal is to enable personnel to perform their exact duties without creating broad, persistent, or untraceable access.

## 1. What is human access to keys?

Human access is the permission granted to a user with an organizational identity to view information, administer, or request operations related to cryptographic keys. That person may be a platform engineer, security administrator, on-call operator, application owner, compliance officer, or participant in a recovery procedure.

The phrase “key access” easily misleads people into thinking a user must be able to read the raw bytes of a key. In a well-designed system, most human tasks only require managing metadata or invoking a controlled operation. Key material can remain inside the KMS/HSM and never be exported to operators.

Human access can be divided into the following categories:

| Permission category | Examples | Primary risk |
|---|---|---|
| View metadata | View key ID, alias, algorithm, state, version, creation date | Disclosure of architectural, resource, or lifecycle information |
| View operational status | View errors, call counts, usage timestamps, rotation configuration | Disclosure of activity traces or sensitive operational data |
| Invoke cryptographic operations | Request encrypt, decrypt, sign, verify, wrap, or unwrap | May read data, forge signatures, or unlock protected material |
| Configuration administration | Create keys, attach aliases, set policies, configure rotation | May alter usage scope or access permissions |
| Lifecycle management | Enable, disable, schedule deletion, cancel deletion, rotate | May disrupt services or cause loss of decryption capability |
| Import or export key material | Import key material, export keys if allowed by design | Risk of exposing key material in usable form |
| Platform administration | Manage HSM partitions, clusters, backups, or KMS administrative permissions | May affect many keys and many workloads |
| Auditing | Read audit logs, policy history, approval records | Disclosure of operational info; abusable if paired with log modification permissions |

These categories should not be automatically granted together. For example, someone who needs to view metadata does not necessarily need decrypt permission; someone operating rotation does not necessarily need permission to export key material; an auditor needs to read evidence but should not have permission to edit policies or delete logs.

### Distinguishing viewing keys, using keys, and managing keys

These three permissions have very different impacts:

- **Viewing key material**: reading key data in a directly usable form. This is especially sensitive and should generally be prohibited for operators.
- **Using a key**: requesting the KMS/HSM to perform an operation with a key. The user may never see the key bytes, yet the operation result can still disclose data or produce high-value actions.
- **Managing a key**: modifying configuration, policy, state, or lifecycle. Someone with this permission can indirectly grant key usage permissions to themselves or others.

A non-exportable key can still be abused if a policy allows an individual to call decrypt on arbitrary data. Similarly, a private signing key inside an HSM can still be used to sign an unauthorized message if the caller has overly broad sign permissions. Therefore, “non-exportable key” is an important layer of protection, but it is not sufficient by itself to prove that key usage permissions are safe.

## 2. Defining access boundaries before granting permissions

Before creating a role or policy, determine which objects the user needs to access and to perform what task.

An access request should specify:

- Individual identity and job function/team of the requester.
- Specific key or set of keys, preferably using stable resource identifiers.
- Relevant environment and tenant, such as development, staging, or production.
- Required operation: view metadata, encrypt, decrypt, sign, rotate, disable, or another administrative action.
- Business purpose or incident/change ticket ID.
- Access duration.
- Approver and monitoring conditions.
- Method of confirming completion and revoking access.

Do not grant access to “all keys in the account” merely because the user belongs to an engineering group. Scope should be narrowed by key, application, tenant, environment, operation type, and time.

### Separating access permissions by impact level

| Impact level | Examples | Control direction |
|---|---|---|
| Low | View non-sensitive metadata, view status | Dedicated read role, scoped by environment and scope |
| Medium | View audit logs, view policies, update aliases or descriptions | Read-only or dedicated metadata-modification permissions; audit logged |
| High | Decrypt data, sign, unwrap DEKs, modify policies | JIT, strong MFA, ticket, approval, and resource constraints |
| Very high | Export key material, alter trust boundaries, delete keys, administer HSM | Deny by default; dual control/quorum, privileged session, and independent controls |

The impact level depends on the type of key and the data. Permission to decrypt a key used for public data may be less sensitive than permission to decrypt a key protecting financial records or identity data. Permission to sign with a software release key or CA key can affect the entire trust chain. Classification must consider the consequences if the permission is abused.

## 3. Human identity and authentication

Every key administration action must be tied to a traceable individual identity. Do not use shared accounts like `kms-admin` or `hsm-operator` for multiple people, because logs will not show who performed the action.

### Using centralized identity and short-lived permissions

A common model integrates the KMS/HSM with the enterprise identity system:

1. Personnel sign in via an Identity Provider (IdP) using an individual account.
2. The IdP verifies identity and enforces authentication policies.
3. The user receives a short-lived session or credential according to an assigned role.
4. The KMS/HSM checks the principal, policy, key scope, and requested operation.
5. Activity is recorded in the audit log with the original identity and session information.

Identity federation enables the organization to apply centralized onboarding, role-change, and offboarding workflows. Short-lived credentials reduce the risk of static access keys being copied and used after personnel leave the organization.

### MFA and access devices

For high-impact permissions, require multi-factor authentication (MFA), preferring phishing-resistant methods such as security keys or passkeys per organizational policy. MFA does not replace authorization: strong authentication only proves who the user is, while policy still determines what that user is allowed to do.

For privileged sessions, additional requirements may include:

- Organization-managed devices meeting security posture requirements.
- Connecting through an administrative network or privileged access environment.
- Never storing credentials in shell history, scripts, notebooks, or configuration files.
- Disallowing session sharing or credential forwarding.
- Recording access source, timestamp, session ID, and linked ticket.

### Identity lifecycle must stay synchronized with key permission lifecycle

When personnel transfer teams, leave the company, or change responsibilities, key access permissions must be updated promptly. Do not rely solely on deleting an account in one system if temporary sessions or credentials remain valid in another system.

Offboarding workflows must include revoking active sessions, tokens, active JIT permissions, group memberships, PAM-mediated permissions, and direct KMS/HSM permissions. For sensitive keys, review indirect permissions via roles, groups, policy inheritance, and platform administrator accounts.

## 4. Designing roles and separation of duties

Roles should be defined by actual duties, not generic job titles. One person might hold multiple roles in a test environment, but production environments and high-impact operations require clear separation.

| Role | Duties | Permissions to grant | Permissions to separate |
|---|---|---|---|
| Key owner | Accountable at the business level for the key and dependent data | Confirm purpose, scope, lifespan, and change requests | Should not implicitly have export or destroy permissions |
| Key operator | Execute approved operations | View status, perform rotation, or operational tasks within scope | Must not self-approve their own requests |
| Security administrator | Manage policies and protection standards | Propose or apply policies per workflow | Must not simultaneously control all approvals and audits |
| Application owner | Confirm application requires key usage permissions | Propose workload permissions, verify testing | Must not arbitrarily grant decrypt permissions to individuals |
| Approver | Evaluate rationale and impact of requests | Approve or reject requests | Does not necessarily hold execution permissions |
| Auditor | Inspect activities and evidence | Read logs, policy history, and approval records | Must not modify policies or delete audits |
| HSM custodian | Manage physical or procedural HSM administration | Participate in ceremonies per procedure | Must not unilaterally control all parts of a ceremony |

### Separation of duties

Separation of duties (SoD) requires conflicting actions to be divided among different subjects. For example, the person requesting key destruction should not approve and execute the destruction themselves. Someone modifying a policy to grant decrypt access should not be the sole person confirming that change is valid.

A workflow can be separated into three roles:

- Requester states the purpose, scope, and impact.
- Approver confirms the request is valid and properly authorized.
- Executor carries out the approved operation.

In small teams, three distinct individuals may not always be available. In that case, the organization must assess risk and apply compensating controls such as independent approval from another on-call engineer, session monitoring, real-time alerts, and post-action review. For operations that destroy or export key material, control requirements should not be lowered simply due to staffing constraints.

### Do not use a “super-admin” role for daily work

Accounts with supreme administrative privileges are attractive targets. Reserve such permissions for genuinely necessary platform administration scenarios, protected by PAM, strong MFA, short lifetimes, approvals, and session recording. Daily work needs narrower roles, such as reading metadata only or performing rotation only for a specific group of keys.

## 5. RBAC, ABAC, and per-operation policies

RBAC (Role-Based Access Control) assigns permissions by role. ABAC (Attribute-Based Access Control) evaluates attributes of the principal, resource, action, and request context. Real-world systems can combine both approaches.

RBAC helps manage permissions by duty group. ABAC helps restrict further by attributes such as tenant, environment, key type, data classification level, network location, or verified ticket.

For example, a `production-key-operator` role might be permitted to perform rotation, but only when:

- The key belongs to an application the person is responsible for.
- The key has tags indicating environment is production and service owner matches.
- The action is on the allowlist.
- The request is made via an authenticated privileged session.
- A valid change ticket is attached or referenced.
- The grant expiration has not elapsed.

### Permissions should be granted per API operation

Do not use a broad permission like “access key” if the platform allows separating operations. It may be necessary to separate:

| Action | Example permissions | Notes |
|---|---|---|
| Read metadata | Describe/GetMetadata/ListVersions | Does not mean reading key material |
| View policy | GetPolicy | May reveal permission structure and principals |
| Modify policy | PutPolicy/UpdateAccess | Risk of self-granting permissions or expanding scope |
| Encrypt | Encrypt | Usually does not disclose plaintext, though still carries cost and resource abuse risks |
| Decrypt | Decrypt | Can expose sensitive data; must restrict context and purpose |
| Sign | Sign | Can generate valid signatures bearing the organization's identity |
| Verify | Verify | Usually less sensitive than signing, but still requires resource limits |
| Wrap/unwrap | WrapKey/UnwrapKey | Unwrap can expose plaintext DEKs |
| Rotation | Rotate/UpdateVersion | Requires managing legacy data dependencies and versions |
| Disable/Enable | DisableKey/EnableKey | Can affect availability or state restoration |
| Schedule deletion | ScheduleKeyDeletion | Can lead to irreversible loss of decryption capability |
| Export/import | Export/ImportKeyMaterial | Direct risk to key material |

Actual API names depend on the provider. The table above describes operation categories, not a policy configuration to copy verbatim.

### Restricting by resource and context

Policies should attach to specific keys or sets of keys with clear attributes. Conditions can be applied by:

- Key ID or key ARN/resource path.
- Application, tenant, and environment.
- Purpose or key usage: encrypt, decrypt, sign, verify, wrap.
- Encryption context or data-binding metadata.
- Principal role and individual identity.
- Network source, device, or session.
- Ticket/change ID and permission expiration.

Encryption context in systems supporting AEAD/KMS is typically additional data authenticated alongside ciphertext. It is not a secret and does not itself prove the caller is authorized. Policies can require the context to contain a matching tenant or resource, but the application must build the context according to canonical rules and authorization must still verify the principal is permitted to access that tenant/resource.

### Conceptual policy template

The example below illustrates how to express a control requirement. This is not a policy for a specific provider:

~~~json
{
  "principal": "individual:engineer-123",
  "role": "production-key-operator",
  "resource": "key:payments-data-encryption",
  "actions": [
    "DescribeKey",
    "RotateKey"
  ],
  "conditions": {
    "environment": "production",
    "application": "payments",
    "ticket_required": true,
    "mfa": "phishing-resistant",
    "session_max_minutes": 45
  },
  "approval": {
    "required": true,
    "approver_role": "payments-security-approver",
    "requester_must_differ": true
  },
  "expires_at": "end-of-approved-session"
}
~~~

An actual policy also needs to specify deny behavior, how tickets are validated, how approvals are verified, session scope, revocation conditions, and error handling for the authorization system. Do not trust a field self-submitted by the client without a trusted component verifying it.

## 6. Just-in-time access and Privileged Access Management

Just-in-time (JIT) access grants permissions when a specific need arises and automatically expires after an approved duration. Privileged Access Management (PAM) governs the use of privileged accounts and sessions, typically including credential issuance, session control, activity recording, and revocation.

JIT/PAM is well suited for operations such as decryption for investigation, policy modification, emergency rotation, or HSM administration. Personnel do not need to retain broad production permissions all day if they are only performing a short task.

### Recommended JIT workflow

1. **Create request:** the user specifies the key, operation, purpose, ticket, data scope, and required duration.
2. **Verify conditions:** the system verifies the requester still belongs to the permitted group, device meets posture standards, MFA is valid, and the ticket is active.
3. **Approve:** an independent approver reviews impact, scope, and alternatives.
4. **Grant short-lived permission:** the system creates a session or policy grant restricted by resource, action, and time.
5. **Execute:** the user operates through a controlled administrative environment; activities are recorded.
6. **Automatic revocation:** the session expires, the grant is revoked, and temporary credentials are invalidated.
7. **Reconcile:** verify outcomes, inspect audit logs, and close the ticket.

A 30–60 minute session may suit certain operational tasks, but the duration must be based on actual work and organizational policy. Sessions should not renew indefinitely on their own. If more time is needed, the user must provide justification and repeat the corresponding approval step.

### Why is JIT better than standing privileges?

Standing privileges create a long window during which an account can be hijacked or abused. JIT limits how long sensitive permissions exist, while binding the permission to a specific task and approval record.

JIT does not automatically make a request safe. If approvers rubber-stamp requests without reviewing content, if grants are overly broad, or if sessions can be shared, the system merely automates granting excessive access. Therefore, JIT must be combined with least privilege, policy checks, monitoring, and real revocation.

## 7. Dual control, quorum, and key ceremonies

For operations capable of causing severe consequences, a single person should not be able to complete the entire process alone. Dual control requires at least two independent individuals to participate in or confirm a sensitive action. Quorum requires a sufficient number of authorized individuals before an action is executed.

Cases that may require dual control or quorum:

- Importing or exporting key material.
- Initializing, modifying, or recovering an HSM security domain.
- Modifying root policies or trust boundaries.
- Destroying critical keys or destroying key recovery capabilities.
- Restoring backups containing key material.
- Executing high-impact break-glass operations.
- Changing root key management mechanisms or key-encryption hierarchies.

Quorum does not need to be applied to every metadata read or routine encrypt call. Control levels must be proportional to impact, frequency, and recoverability.

### Dual control is not sharing passwords

Two people should not share a single account or exchange passwords to simulate two-person participation. Each person must authenticate with their own individual identity; the system records who requested, who approved, and who executed.

In an HSM ceremony, split knowledge may divide an administrative secret into multiple shares or use a quorum mechanism per product design. Each share holder does not possess enough information to reconstruct the complete secret alone. Split knowledge must be distinguished from threshold cryptography: split knowledge is an administrative/secret-custody measure; threshold cryptography distributes signature generation or cryptographic computation across multiple parties according to a protocol.

### A ceremony needs evidence

A key ceremony should define in advance:

- Objective and operational scope.
- List of participants and roles.
- Specific device, HSM partition, or key.
- Authentication conditions and environment checks.
- Sequence of operations and stop points if deviations occur.
- How approvals, logs, and evidence are recorded.
- How to handle a participant disconnecting or declining.
- Post-ceremony verification results.

Do not record key material, PINs, or secret shares in ceremony minutes. Minutes should record resource identifiers, versions, timestamps, participants, approval IDs, outcomes, and hashes or references to protected evidence.

## 8. Break-glass access for emergency situations

Break-glass is a special access mechanism for handling incidents when standard workflows cannot respond in time. For example, a misconfigured KMS policy prevents the payment service from decrypting data, or the primary identity system fails when a key needs to be recovered.

Break-glass must not become a shortcut for everyday work. This mechanism must be prepared and tested before an incident occurs.

A break-glass design should have:

- Dedicated emergency identities, protected by strong MFA and controlled credential custody.
- Minimum permission scope sufficient for recovery.
- Clear activation criteria and emergency justification.
- Independent approval if time permits; if immediate action is required, mandatory post-incident review.
- Short-lived sessions, resource limits, and activity recording.
- Immediate alerts to the security team and accountable owners.
- Credential revocation or rotation after use.
- Periodic drills to verify the emergency path still works.

Break-glass must not bypass all controls. If an approval step must be reduced to meet RTO, other controls such as MFA, session recording, action restrictions, and post-review must be strengthened.

## 9. Auditing, monitoring, and access reviews

Every human access activity on keys must leave enough evidence to answer: who did what, on which key, when, from where, for what reason, under which approval, and with what outcome.

A useful audit event may include:

| Field | Purpose |
|---|---|
| Principal ID | Identify the individual or linked identity |
| Session ID and source | Trace the session and access source |
| Key ID/version | Identify the specific resource |
| Operation | Know whether the action is metadata, decrypt, sign, policy update, or lifecycle |
| Timestamp | Establish event ordering |
| Request/approval/ticket ID | Link to justification and approval |
| Policy decision | Record allow/deny and related conditions |
| Result/error code | Determine whether the operation succeeded or failed |
| Safe context | Authenticated tenant, application, environment, or resource |

Do not log key material, credentials, plaintext, plaintext DEKs, or sensitive payloads into audit logs. Logs must be shipped to an independent storage system with modification/deletion controls and an appropriate retention period.

### Signals to alert on

- An individual calling decrypt or sign at an unusual frequency.
- A principal accessing a key belonging to a sensitive system for the first time.
- Policy permissions changing immediately prior to a decrypt, export, or delete.
- A requester self-approving or attempting to bypass SoD.
- Multiple denied access attempts across multiple keys.
- Privileged sessions operating outside time windows or from unusual sources.
- JIT permissions failing to auto-expire or sessions persisting after a ticket is closed.
- A departed employee's account still appearing in logs.
- Break-glass being used without an incident record or post-review.

Alerts must be connected to an incident-handling workflow. An anomalous event does not automatically prove malicious behavior, but an assigned owner must triage it and decide on action.

### Access review and recertification

Access permissions must be reviewed periodically and whenever organizational changes occur. Reviewers need to verify existing permissions, owners, purpose, last usage, resource scope, and associated approvals.

Permissions unused for an extended period should be evaluated for revocation. Do not rely solely on “last used” because a recovery permission may rarely be used yet remain necessary. For standby permissions, document the owner, activation criteria, and drill results.

## 10. Operational workflow from request to revocation

The following diagram illustrates a typical human access flow:

~~~mermaid
flowchart TD
    A[Personnel creates request] --> B[Verify identity and MFA]
    B --> C{Request valid?}
    C -->|No| D[Deny and audit]
    C -->|Yes| E[Evaluate key, action, scope, and ticket]
    E --> F[Independent approver]
    F --> G{Approved?}
    G -->|No| D
    G -->|Yes| H[Grant JIT grant or PAM session]
    H --> I[Perform scoped operation]
    I --> J[Audit and monitor]
    J --> K[Revoke access upon expiration]
    K --> L[Reconcile outcome and close ticket]
~~~

### Example: engineer needs to decrypt a production record for investigation

Suppose the operations team needs to inspect a failed payment record. The record is encrypted with a DEK, and the DEK is wrapped by a KEK in KMS.

The workflow should proceed as follows:

1. The engineer opens an incident ticket specifying the record ID and reason for inspection.
2. The system verifies the engineer belongs to the on-call group responsible for the payment service.
3. The data owner or an independent approver confirms the investigation scope.
4. PAM grants a short-lived session. The policy permits only the required operation on the key and context tied to the authenticated record/tenant.
5. The engineer operates through a controlled administrative tool. If possible, data is displayed through a secure interface and not written to terminal history, logs, or unprotected temporary files.
6. Audits record principal, key, operation, context, ticket, approval, timestamp, and outcome.
7. The session auto-expires; temporary permissions are revoked.
8. The incident reviewer confirms data was accessed strictly within scope and the ticket is closed.

Do not grant decrypt permission for the entire payment system's keys just to investigate a single record. If the platform cannot restrict per record, apply compensating controls such as an isolated investigation environment, redacted data, session monitoring, and enhanced approvals.

## 11. Handling suspected human access abuse

When anomalous key access by a human account is detected, handle identity, sessions, policies, and affected resources simultaneously.

A response sequence may include:

1. **Verify event:** cross-check principal, session, IP/device, ticket, approval, and operation in audit logs.
2. **Containment:** revoke sessions/tokens, temporarily suspend the account, or remove JIT grants if warranted; block further sensitive operations.
3. **Preserve evidence:** retain audit logs, policy history, PAM recordings, and change traces per forensic procedures.
4. **Assess impact:** determine which keys were accessed, which operations were invoked, which ciphertexts or data may have been decrypted, and which signatures may have been created.
5. **Restore controls:** fix policies, revoke indirect permissions, rotate identity credentials, and consider key rotation/revocation if there are signs key material or protected data was compromised.
6. **Post-incident review:** determine root cause, verify blast radius, update roles/policies, and add tests.

Not every out-of-process decrypt call means key material was exposed. However, plaintext data may have been accessed and must be evaluated within the corresponding scope. If a private signing key was only invoked for signing without export, the risk may still be unauthorized signatures. If the user only viewed metadata, the impact may primarily be configuration disclosure. Properly classifying the operation helps select the appropriate response measures.

## 12. Common mistakes

**Granting long-term admin permissions to the entire engineering team.** Overly broad permissions increase the impact of a compromised account and make it hard to identify who genuinely needs access. Grant roles by duty, key, and duration.

**Assuming non-exportable means impossible to abuse.** Someone with decrypt or sign permission can still use the key through the API. Restrict operations, context, data, and purpose.

**Sharing administrative accounts.** This breaks accountability. Each person needs an individual identity and individual session.

**Requesters self-approving.** Approval loses its meaning if the same person controls both the request and the decision. Require SoD or evidenced compensating controls.

**Relying solely on MFA.** MFA verifies identity, but does not restrict which keys, operations, or data a user is allowed to access.

**Using standing privileges because JIT is inconvenient.** Persistent permissions increase exposure duration. Improve JIT workflows and automate issuance/revocation instead of removing controls.

**Leaving break-glass untested.** An emergency mechanism never rehearsed may fail precisely when needed. Conduct controlled drills and post-reviews.

**Allowing auditors to modify logs or policies.** Auditors need independent evidence. Read permissions and modification permissions must be separated.

**Failing to revoke permissions after personnel change roles.** Old memberships, old sessions, and direct policies can persist after staffing changes. Offboarding must review all permission paths.

**Logging plaintext or key material for debugging convenience.** Logs are frequently copied and shared broadly. Log only metadata and identifiers needed for traceability.

## 13. Human access to keys design checklist

When bringing a KMS/HSM system into production, review the following points:

- [ ] Every administrative user has an individual identity; no shared accounts are used.
- [ ] Workforce identities are integrated with the IdP and onboarding/offboarding processes.
- [ ] Strong MFA is required for sensitive permissions.
- [ ] Roles are designed around duties and least privilege.
- [ ] Permissions to view metadata, invoke cryptographic operations, administer policies, and access key material are separated.
- [ ] Decrypt, sign, unwrap, and export are evaluated by data impact.
- [ ] Permissions are restricted by key, tenant, application, environment, and purpose.
- [ ] Policies verify authenticated principal, resource, action, and context.
- [ ] Sensitive production permissions are granted via JIT/PAM and auto-expire.
- [ ] Requests have tickets, purpose, duration, and accountable owners.
- [ ] Requesters and approvers are separated under SoD.
- [ ] Dual control or quorum is applied to very high-impact operations.
- [ ] Break-glass has activation criteria, monitoring, revocation, and post-review.
- [ ] Audit logs record principal, session, key, operation, approval, outcome, and timestamp.
- [ ] Logs are protected independently; key operators cannot delete their own evidence.
- [ ] Alerts exist for anomalous behavior and sensitive policy changes.
- [ ] Permissions are recertified periodically and upon role changes.
- [ ] Procedures exist for handling suspected account or key permission abuse.
- [ ] Credentials, plaintext, and key material are never written to logs or tickets.
- [ ] JIT, PAM, break-glass, and permission revocation paths are rehearsed periodically.

## 14. Conclusion

Human access to keys encompasses human permissions over metadata, cryptographic operations, policies, and key lifecycle. Each permission category carries different impacts: viewing metadata can disclose operational details; decrypting can expose data; signing can create actions bearing the organization's identity; changing policies can expand permissions; destroying keys can eliminate decryption capability.

A secure model starts with individual identities, least privilege, and per-operation permission separation. Production permissions should be granted just in time, for the exact key and purpose, and auto-expire. For high-impact operations, require independent approval, dual control, or quorum. Independent auditing, access reviews, tested break-glass mechanisms, and incident response processes help organizations maintain control throughout a key's lifecycle.

Humans still need to participate in operating cryptographic systems, yet their permissions must be designed so every action has clear scope, justification, duration, and evidence. When the KMS/HSM executes operations within a protected boundary and the identity system manages short-lived task-based permissions, organizations can operate keys effectively while reducing the risks of data exposure, signature abuse, and destruction of recoverability.
