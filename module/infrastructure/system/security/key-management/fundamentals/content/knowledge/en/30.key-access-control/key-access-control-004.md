# Role-based key access

Role-based key access is an approach to controlling access to cryptographic keys based on the role of an identity in the system. Instead of granting permissions individually to each person or each workload on each key, an organization defines roles such as Key Administrator, Crypto Operator, Auditor, and Application Workload, assigns a specific set of permissions to each role, and then grants roles to appropriate identities within a defined scope.

In cryptographic key management, access control determines who is allowed to create, configure, use, rotate, disable, recover, or destroy keys. A mistake in authorization can allow keys to be exported outside, data to be decrypted without authorization, signatures to be forged, or data protection operations to be disrupted. Therefore, RBAC must be tied to the key lifecycle, intended usage, environment, sensitivity level, and responsibilities of each subject.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain the Role-Based Access Control (RBAC) model and how to apply it to a KMS/HSM.
- Distinguish identities, roles, permissions, resources, and grant scopes.
- Design roles that separate key administration, key usage, auditing, and application operations.
- Apply the principles of least privilege, default deny, and separation of duties.
- Recognize sensitive permissions such as exporting key material, decrypt, sign, rotate, disable, and delete.
- Design processes for granting, reviewing, revoking, and auditing key access permissions.
- Combine RBAC with attribute-based conditions, workload identities, dual approval, and KMS/HSM protection mechanisms.

## 2. Why is key access control needed?

Cryptographic keys are typically high-value assets. A person or workload with permission to use a key can decrypt data, generate signatures trusted by the system, or authenticate messages. Someone with permission to administer a key can alter policies, grant permissions to others, rotate, or disable the key. If a single identity holds too many permissions, one compromised account can cause widespread impact across many systems.

For example, a reporting service only needs to decrypt aggregated data. If this workload is granted permission to administer the entire key ring or export key material, a vulnerability in the service could become a path to extract keys and access data outside its scope of work.

Key access control must resolve three questions:

1. **Who or which workload?** The identity must be clearly authenticated, such as a user via SSO or a workload via service identity.
2. **What is allowed?** Permissions must specify concrete operations such as viewing metadata, encrypting, decrypting, signing, rotating, or modifying policies.
3. **On which resources and under what conditions?** Scope may be a key, a group of keys, a project, an environment, or a tenant; conditions may include device posture, network, time, approval level, and intended usage.

A secure access decision must simultaneously evaluate the identity, permission, resource, and context of the request.

## 3. What is RBAC?

Role-Based Access Control (RBAC) is an authorization model in which permissions are grouped into roles. Users, groups, or workloads are assigned one or more roles. When an identity performs an operation, the system determines its active roles and checks whether they contain the required permission on the target resource.

Basic components:

| Component | Meaning | Example in key management |
|---|---|---|
| Subject / Principal | Identity requesting an operation | Operations staff, service account, workload identity |
| Role | Responsibility group with a defined set of permissions | Key Administrator, Crypto Operator, Auditor |
| Permission | Authorization to perform an operation on a resource type | key.decrypt, key.rotate, key.getMetadata |
| Resource | Protected asset | Key, key version, key ring, HSM partition |
| Role assignment / Binding | Association between a principal and a role within a scope | Operations team assigned Key Administrator on staging project |
| Scope | Boundary within which a role assignment takes effect | Organization, project, key ring, key, or environment |

RBAC helps manage permissions consistently as the number of people, workloads, and keys grows. When an employee changes teams, administrators can change their role instead of reviewing scattered individual permissions. When a workload is decommissioned, its role binding can be revoked.

RBAC does not verify identity itself. It relies on an authentication system such as SSO, IAM, or workload identity to establish the principal. RBAC also does not solve every contextual condition on its own; requirements such as allowing decryption only from production workloads in a trusted network zone may require combining ABAC or policy conditions.

## 4. Access decision model

An RBAC decision can be described as follows:

~~~text
principal = authenticatedIdentity
roles = activeRoles(principal, requestContext)
permissions = permissionsOf(roles)

if permissionFor(request.action, request.resource) is granted
   and allPolicyConditionsAreSatisfied:
    allow
else:
    deny
~~~

For example, the workload `billing-api-prod` sends a request to decrypt a wrapped data encryption key:

- Principal: `billing-api-prod`.
- Role: `BillingDecryptor`.
- Permission: `key.decrypt`.
- Resource: key `billing-data-kek-prod`.
- Scope: billing production project.
- Conditions: valid workload identity, key is active for decryption, request belongs to an authorized tenant, and no deny rules exist in the policy.

If the workload requests `key.setPolicy` or `key.export`, the `BillingDecryptor` role does not hold those permissions, so the request must be denied.

> Note: This is a conceptual model. Permission names, scope inheritance behavior, and policy evaluation order vary across KMS/IAM platforms.

## 5. Designing roles for the key lifecycle

Do not create a single role holding all key management and key usage permissions. Separate roles according to actual responsibilities and operations.

| Reference role | Responsibilities | Typically needed permissions | Permissions to restrict |
|---|---|---|---|
| Key Administrator | Create keys, configure metadata, policies, rotation schedules, and state | Create keys, update configuration, manage versions, assign policies within approved scope | Should not implicitly decrypt, sign, or export key material |
| Crypto Operator | Perform cryptographic operations per business logic | Encrypt, decrypt, sign, or unwrap according to assigned purpose | Must not change policies, grant roles, or delete keys |
| Key Custodian | Manage custody, backup, and recovery workflows under controls | Perform approved steps in backup/recovery workflows | Must not arbitrarily use keys for business data or alter permissions |
| Security Approver | Approve sensitive changes | View proposals, approve or reject operations per workflow | Must not self-approve changes they initiated |
| Auditor | Inspect configurations, permissions, and logs | Read metadata, policies, role bindings, and audit logs | Must not use keys, edit policies, or read key material |
| Application Workload | Use keys to serve a specific application function | Only necessary operations such as encrypt or decrypt on specific keys | Must not administer key rings, grant permissions, export, or delete |
| Incident Responder | Handle key incidents per emergency procedures | Disable, revoke, or perform approved response operations | Emergency permissions must be time-bound, scoped, and audited |

Role names are examples only. An organization may combine or split roles depending on scale, but must preserve the boundary between policy administrators, workloads using keys, and auditors.

### 5.1. Key Administrator

The Key Administrator manages key configuration and lifecycle. Tasks may include creating keys, choosing algorithms and usage purposes, setting labels and metadata, configuring rotation, managing versions, updating policies, or scheduling disabling.

This role should not automatically have permission to use keys to decrypt data or sign messages. Separating administrative permissions from usage permissions reduces the risk that a compromised account can grant permissions to itself and exploit the key.

### 5.2. Crypto Operator

The Crypto Operator or a workload granted an equivalent role performs only the assigned cryptographic operations. A data-encrypting workload may only need `encrypt`; a data-reading service may need `decrypt`; a token-issuing service may need `sign`.

Do not grant `decrypt` simply because a workload already has `encrypt`. The two operations can carry different risk levels. Do not grant `sign` to every service that has access to a signing key's metadata. Each operation must be evaluated against its business purpose.

### 5.3. Auditor

The Auditor needs visibility to verify who has which permissions, which policies are active, and which operations occurred. An Auditor typically needs to read metadata, role assignments, key version configurations, and audit logs. An Auditor does not need to read plaintext key material or perform decryption to fulfill auditing duties.

Read-only permissions are not always harmless. Metadata can reveal system names, tenant relationships, environments, or data protection structures. Therefore, read permissions should also be restricted to the scope required for auditing.

### 5.4. Application Workload

A workload needs its own identity, such as a service account or workload identity bound to that service. Do not use a single shared machine account across multiple applications if identities can be separated.

A workload's role should be restricted to:

- The exact key or key group used by the service.
- The exact cryptographic operations required for its function.
- The exact environment and tenant.
- The exact call path and authenticated workload identity.

Do not embed KMS administrative credentials into images, source code, or configuration files. Prefer workload identity mechanisms so the KMS recognizes the workload without needing a shared long-lived secret.

## 6. Distinguishing administrative permissions and key usage permissions

Key permissions must be described in terms of specific operations. Some representative permissions:

| Permission group | Example operations | Security impact |
|---|---|---|
| Discover / Read metadata | List keys, read metadata, view state and versions | Discloses configuration details and system structure |
| Create / Import | Create keys or import key material | Introduces new cryptographic material into the trust domain |
| Configure | Set algorithm, purpose, rotation, protection level | Changes how the key is used and protected |
| Encrypt / Wrap | Encrypt data or wrap DEKs | Allows creating ciphertext or protecting data keys |
| Decrypt / Unwrap | Decrypt data or unwrap DEKs | Can expose plaintext data |
| Sign | Generate digital signatures or MACs | Can produce evidence trusted by other systems |
| Verify | Verify signatures or MACs | Usually less sensitive than signing, though still requires resource limits |
| Rotate / Create version | Create a new key version | Changes the version used for future operations |
| Disable / Enable | Disable or enable a key | Can disrupt or restore service availability |
| Set policy / Grant access | Modify policies or grant permissions | Can expand permissions of other principals |
| Export / Get key material | Export key material | Risk of taking keys outside the protection boundary |
| Destroy / Schedule deletion | Destroy or schedule key deletion | Can render data undecryptable or signatures impossible to generate |

A broad permission like `key.admin` often hides multiple permissions with very different impacts. If a platform only provides predefined roles, read the exact permissions inside that role carefully and check whether it includes usage, export, or policy modification permissions.

In particular, the `set policy` permission can indirectly grant key usage permissions. A principal without `decrypt` that can edit a policy to grant `decrypt` to itself still has the capability to gain decryption access. Therefore, policy modification permissions must be treated as sensitive and controlled separately.

## 7. Principle of least privilege

Least privilege requires each principal to hold the smallest set of permissions needed to complete its task. Apply this principle across every dimension:

- **Principal:** each person and workload has an individual identity; avoid shared accounts.
- **Operation:** grant only necessary operations, e.g., `encrypt` rather than all usage permissions.
- **Resource:** restrict to specific keys or key rings.
- **Scope:** separate organizations, projects, environments, and tenants.
- **Time:** grant temporary permissions when work only spans a bounded period.
- **Context:** require appropriate device, network, ticket, or approval for sensitive operations.

For example, the `invoice-writer` workload only needs to wrap DEKs for invoice data. An appropriate role may permit `key.wrap` on a single production KEK in the billing project. The workload does not need `key.decrypt`, `key.setPolicy`, `key.export`, or `key.destroy`.

Do not grant broad permissions just to avoid permission errors during deployment. When a request is denied, identify the exact operation and resource actually needed, then update the role or policy under controlled review.

## 8. Default deny and inherited permissions

A key management system should enforce the default deny principle: if there is no explicit and valid allow rule, the request is denied. Do not treat the absence of a principal from a deny list as evidence that the principal is permitted.

When permissions can be inherited from organization down to project, key ring, and key, understand the inheritance scope clearly. A role assigned at the project level may apply to all keys in the project, including keys created later. This is convenient, but increases blast radius if a role is misassigned.

Prefer assigning roles at the smallest scope that satisfies the job. Use project- or organization-level roles only with clear justification, an accountable owner, and an appropriate review process.

If the platform supports deny policies, explicit deny behavior must be understood and tested according to the exact platform evaluation rules. Do not assume every KMS handles allow, deny, inheritance, or policy boundaries identically.

## 9. Separation of Duties

Separation of duties prevents one person or one identity from performing an entire chain of sensitive actions alone. In key management, one person can propose a policy change, another approves it, while a dedicated workload performs cryptographic operations.

Example workflow for changing decryption permissions on a production key:

1. The service owner submits a request specifying principal, key, operation, justification, and duration.
2. The Key Administrator prepares the role or policy change.
3. The Security Approver reviews scope, purpose, and risk.
4. An authorized implementer applies the change.
5. An Auditor or monitoring system inspects audit events after the change.

The initiator should not self-approve their own request. Emergency accounts must have additional controls and be reviewed after use.

### 9.1. Dual control and M-of-N

Dual control requires at least two independent people to participate in a sensitive action. M-of-N requires a minimum number of authorized individuals within a designated group to participate or provide the required control shares.

These mechanisms are typically appropriate for:

- Changing policies for root keys or critical keys.
- Exporting, importing, or recovering key material under special procedures.
- Destroying high-impact keys.
- Opening emergency access to production key domains.

RBAC determines who can participate in each step; dual control adds the condition requiring multiple independent individuals. The two mechanisms complement each other but do not replace each other. A role named `Approver` does not guarantee process independence if the same person can assign that role to themselves.

## 10. Combining RBAC with ABAC and policy conditions

RBAC assigns permissions based on roles. Attribute-Based Access Control (ABAC) additionally evaluates attributes of the principal, resource, action, and environment. Combining both models keeps permissions both manageable and sufficiently granular.

Example:

- RBAC: principal holds role `ProductionDecryptor`.
- Principal attribute: workload identity is `billing-api-prod`.
- Resource attributes: key has tags `environment=production` and `data-domain=billing`.
- Request attributes: action is `decrypt`, request carries a valid tenant.
- Environment attribute: request comes from a trusted workload runtime.

Allow only when the role matches and all required conditions are satisfied. Tags or attributes used in policies must be protected; if a workload can modify tags itself to expand permissions, ABAC conditions can be neutralized.

The example policy below only illustrates the concept:

~~~yaml
role: ProductionDecryptor
permissions:
  - action: key.decrypt
    resource: key/billing-data-kek-prod
conditions:
  principal:
    workload_identity: billing-api-prod
  resource:
    environment: production
    data_domain: billing
  request:
    tenant_must_match: true
    approved_purpose: invoice-read
effect: allow
default: deny
~~~

In actual implementations, use the platform's policy syntax and condition mechanisms. Do not copy this example as a policy directly applicable to a specific provider.

## 11. Scope of role assignments

Roles can be assigned at multiple levels:

| Scope | Example | Considerations |
|---|---|---|
| Organization | Organization-wide security administration team | Broad impact; keep the number of principals very small |
| Project / Account | KMS operations team for a project | Suitable for managing resources by team or system |
| Key ring / Collection | Group of keys for an application or data domain | Scopes much better than project level |
| Individual key | A single key used for a specific business function | Precise control, though requires managing more bindings |
| Key version | Specific key version | Useful when operations must be restricted by version, if supported by platform |

Not every platform supports role assignments at all levels. Check how the platform applies inheritance, policy boundaries, and resource hierarchies.

Name roles and bindings according to responsibility and scope, such as `billing-prod-decryptor` or `security-key-auditor`. Names should help operators identify the owner, environment, and purpose without revealing secrets.

## 12. Key access provisioning workflow

A sound provisioning workflow starts from a business need and ends with verification evidence:

1. **Identify subject:** which user, group, or workload needs access? Which authentication system manages its identity?
2. **Identify resource:** which key, key ring, project, and environment?
3. **Identify operations:** reading metadata, encrypt, decrypt, sign, rotate, or policy administration?
4. **Identify justification and duration:** which task requires this permission, who is the owner, and when does it expire?
5. **Select appropriate role:** use an existing role if its permissions are sufficient; if creating a new role, document permissions and owner.
6. **Check for duty conflicts:** do requester, approver, and implementer meet independence rules?
7. **Assign role at smallest scope:** avoid bindings at higher levels than required.
8. **Test with real identity:** verify allowed operations succeed and out-of-scope operations are denied.
9. **Record audit:** log who requested, who approved, who executed, which role, which resource, and what duration.
10. **Schedule review:** temporary permissions must be revoked; long-term permissions must be reviewed periodically.

Do not send key material through tickets or approval channels to justify a need. Use only key IDs, resource paths, and non-secret metadata.

## 13. Example: RBAC for KMS in a payment system

Suppose a payment system has three workloads: `payment-api`, `settlement-worker`, and `reporting-service`. The services use a KEK to protect DEKs under the envelope encryption model.

Reference role design:

| Principal | Role | Key permissions | Purpose |
|---|---|---|---|
| `payment-api-prod` | `PaymentEncryptor` | `encrypt` or `wrap` | Wrap DEKs when writing payment data |
| `settlement-worker-prod` | `SettlementDecryptor` | `decrypt` or `unwrap` | Unwrap DEKs for reconciliation workflows |
| `reporting-service-prod` | `ReportingDecryptor` | `decrypt` on dedicated key and reporting data scope | Read approved data |
| `kms-admin-team` | `Key Administrator` | Create keys, configure rotation, manage metadata and policies per workflow | Operate key lifecycle |
| `security-audit-team` | `Key Auditor` | Read policies, metadata, and audit logs | Audit permissions and activities |

Do not grant full decryption permissions to `payment-api` just because it has permission to wrap DEKs. Reporting should also not share an identity with settlement. Separating principals allows revoking or adjusting one workload without affecting all services.

Processing flow:

1. `payment-api-prod` authenticates via workload identity.
2. The KMS evaluates the role binding and KEK policy.
3. The KMS permits the `wrap`/`encrypt` operation within the granted scope.
4. Ciphertext and encrypted DEK are stored per data design.
5. When settlement needs to read data, `settlement-worker-prod` authenticates separately and requests `unwrap`/`decrypt`.
6. The KMS evaluates permissions and logs an audit event for the operation.
7. The Auditor reviews role assignments, activities, and anomalous permissions.

> Note: This example does not prescribe a specific KMS product. Some platforms use `wrap`/`unwrap` names, while others represent equivalent operations with `encrypt`/`decrypt`.

## 14. Access permissions in HSM environments

HSMs typically have distinct administrative and cryptographic usage domains. Depending on the product, an HSM may distinguish security officer, crypto officer, user, partition administrator, or client application. These roles do not necessarily map one-to-one with IAM roles.

When designing RBAC for an HSM:

- Separate device, partition, and policy administration permissions from permissions to execute cryptographic operations.
- Use partitions or security domains to isolate key groups and applications when appropriate.
- Restrict export/import operations via special protection mechanisms and approvals.
- Protect HSM credentials and administrative tokens as high-sensitivity credentials.
- Apply dual control or quorum for high-impact operations if supported by the HSM.
- Record and monitor both administrative activities and cryptographic activities.

Do not assume storing keys inside an HSM automatically makes every operation safe. A workload with permission to call decrypt can still ask the HSM to decrypt unauthorized data if policies and applications do not enforce proper purpose constraints.

## 15. Role management and personnel changes

Role assignments have a lifecycle. When employees change teams, leave the organization, or change responsibilities, key access permissions must be updated alongside offboarding or role-transition workflows. For workloads, when a service is replaced or decommissioned, its corresponding identity and bindings must be revoked.

Role management workflows must include:

- **Joiner:** create identity, identify group, and grant roles per approved duties.
- **Mover:** review old permissions, revoke no-longer-needed permissions, and grant new roles.
- **Leaver:** disable identity, revoke role bindings, tokens, and related access permissions.
- **Workload lifecycle:** create dedicated identity on deployment, update bindings when services change, revoke when workload is decommissioned.
- **Temporary access:** auto-expire or assign a ticket and owner responsible for revocation.

Do not merely remove a user from one group and assume all permissions have disappeared. Check direct role bindings, nested groups, inherited permissions, service account keys, tokens, and exception access mechanisms.

## 16. Periodic access reviews

Access reviews verify that each role assignment remains necessary, has the right owner, and has the right scope. Review frequency depends on risk level; administrative permissions, export permissions, broad decrypt permissions, and policy-modification permissions must be reviewed more frequently than narrowly scoped metadata read permissions.

In each review cycle, check:

1. Does the principal still exist and still belong to the right team or workload?
2. Does the role contain permissions exceeding current needs?
3. Is the binding assigned at an overly broad scope?
4. Do direct permissions and inherited permissions combine into greater effective permissions than intended?
5. Are there roles or bindings without an owner, justification, or duration?
6. Are there shared accounts or unmanaged long-lived credentials?
7. Are there sensitive permissions granted temporarily that were never revoked?
8. Can any principal simultaneously modify policies, grant permissions to itself, and use keys?

Review results must document the decision to retain, reduce, modify, or revoke permissions, the confirming reviewer, and the completion timestamp.

## 17. Auditing and monitoring access activities

Audit logs should record at a minimum:

- Authenticated principal and relevant role or policy context.
- Requested action, resource, and scope.
- Timestamp, request ID, and allow/deny outcome.
- Denial reason or unsatisfied policy condition if provided by the platform.
- Who requested, approved, and implemented role or policy changes.
- Changes to key state, versions, rotation schedules, and policies.

Do not write plaintext key material, authentication secrets, or decrypted data into audit logs. Logs must be protected from modification and readable only by appropriate teams.

Notable signals:

- A workload suddenly calling `decrypt` or `sign` at an elevated frequency.
- A principal accessing keys after hours or from an unexpected environment.
- Role bindings expanded at the project or organization level.
- A principal granting additional permissions to itself.
- Consecutive denied access attempts or actions on keys outside intended purpose.
- Disable, delete, export, or policy-change operations without a corresponding change request.
- An old identity continuing to use keys after handover or decommissioning.

Monitoring must connect alerts to owners and response workflows so permissions or keys can be revoked promptly.

## 18. Handling emergency access

Some incidents require temporary permissions beyond normal roles, such as disabling a suspected compromised key or recovering a service after a KMS error. A break-glass mechanism can address this need, but must be tightly designed.

A break-glass workflow should include:

- A dedicated emergency identity, protected and not used in daily work.
- Restricted permission scope and operation types.
- Independent approval when conditions allow; if the situation demands immediate action, require post-incident review within a clear deadline.
- Short validity duration and automatic permission revocation.
- Immediate alerts when the emergency identity is used.
- Immutable or independently protected audit logs.
- Post-incident review of root cause, operations, and permissions used.

Do not use break-glass accounts as backup administrative accounts for daily operations. Emergency permissions must be tested periodically to ensure they work when needed without becoming a permanent access path.

## 19. Common mistakes

- Assigning a full-privilege administrative role to all engineers for operational convenience.
- Sharing a single service account across multiple workloads, making per-workload restriction and attribution impossible.
- Allowing a workload to decrypt simply because it already has encrypt.
- Assigning roles at the organization level when the need involves only a single key ring.
- Failing to review inherited permissions from groups or projects.
- Allowing Key Administrators to simultaneously self-grant, approve, and use sensitive keys.
- Giving Auditors permission to invoke decryption to inspect data when audit metadata is sufficient.
- Allowing principals to modify policies and grant sensitive permissions to themselves without independent controls.
- Forgetting role bindings of employees who switched teams or decommissioned workloads.
- Using emergency permissions long-term without monitoring usage.
- Testing only allow cases without verifying that out-of-scope operations are denied.

These mistakes typically stem from designing roles around generic job titles rather than actual operations, resources, and responsibilities.

## 20. Checklist for designing and operating RBAC for keys

- [ ] Each user and workload has an individual identity, reliably authenticated.
- [ ] Roles reflect specific responsibilities in the key lifecycle.
- [ ] Permissions are separated by operation: metadata, encrypt, decrypt, sign, rotate, policy, export, and destroy.
- [ ] Administrative permissions are separated from key usage permissions.
- [ ] Each role holds only the minimum required permissions.
- [ ] Role assignments are restricted to the smallest appropriate scope.
- [ ] Default deny applies when no explicit allow permission exists.
- [ ] Inherited permissions and nested group permissions are inspected.
- [ ] Separation of duties and independent approval exist for sensitive operations.
- [ ] Workload identity is preferred over shared administrative credentials.
- [ ] Temporary roles have expiration and automatic or clear revocation procedures.
- [ ] Periodic access reviews and joiner/mover/leaver processes are in place.
- [ ] Audit logs record allow, deny, policy changes, and key lifecycle operations.
- [ ] Alerts exist for anomalous permissions and sensitive operations.
- [ ] Break-glass has limits, monitoring, post-review, and revocation.
- [ ] Both allowed operations and operations that must be denied have been tested.

## Conclusion

Role-based key access helps organizations govern key permissions by responsibility rather than granting fragmented permissions to individual identities. A secure design separates administrative, cryptographic usage, auditing, and application roles; while limiting permissions by operation, resource, scope, and time. RBAC must be paired with default deny, least privilege, separation of duties, periodic reviews, and audit logs. For sensitive operations, ABAC, dual approval, and controlled emergency access can be added. When applying this to a KMS or HSM, understand the platform's exact role, policy, and inheritance mechanisms to ensure each principal can perform only the key operations necessary for its job.
