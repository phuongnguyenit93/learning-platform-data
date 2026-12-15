# Key access policy

In the **Key access control** chapter of the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, this lesson explains how to build an access control policy for cryptographic keys. A key access policy defines which principal is allowed to perform which operation on which key, under what conditions, and for what purpose. A good policy restricts permissions according to the principle of least privilege, separates key usage permissions from lifecycle administration permissions, enforces controls at both the KMS/HSM and the application, and produces an audit trail sufficient for investigation.

## 1. What is a key access policy?

A **key access policy** is a set of rules that determines who or which component is allowed to use or administer a cryptographic key. Policies can be enforced by a KMS, an HSM, the operating system, the application, or multiple layers working together.

A policy typically answers five questions:

1. **Principal:** who is making the request? For example, a user, service account, workload identity, application role, or administrator.
2. **Resource:** which key or group of keys is affected?
3. **Action:** what does the principal want to do? For example, encrypt, decrypt, sign, verify, wrap, unwrap, rotate, or delete.
4. **Context:** from which environment, tenant, region, workload, time, or under what conditions does the request originate?
5. **Decision:** allow, deny, or require additional approval?

A policy must bind permissions to a specific intended usage. A service that only needs to decrypt order data should not automatically have permission to export keys, change policies, or delete keys. Similarly, a key policy administrator does not necessarily need permission to read the plaintext of application data.

Key access policy is part of key management. It complements the processes of generation, provisioning, storage, usage, rotation, revocation, and destruction by defining who is allowed to perform each operation throughout the lifecycle.

## 2. Distinguishing authentication and authorization

These two steps answer two different questions:

- **Authentication:** determines who the principal is or which workload is sending the request.
- **Authorization:** decides whether an authenticated principal is permitted to perform an action on a specific key.

For example, workload identity can prove that a request originates from the payment service. That does not mean this service is allowed to use every key in the account. Authorization needs to check the key ID, action, tenant, environment, and corresponding policy.

Do not use a self-asserted service name in a request as proof of identity. The principal must be authenticated using a trusted mechanism such as workload identity, a certificate, a short-lived token, or credentials issued by the platform.

## 3. Components of a policy

| Component | Meaning | Example |
|---|---|---|
| Principal | Requesting identity or role | order-service-prod |
| Resource | Key ID, key version, or key group | key/orders-data-prod |
| Action | Cryptographic or administrative operation | Decrypt |
| Context/condition | Additional conditions | tenant=merchant-42, environment=production |
| Effect | Rule outcome | Allow or Deny |
| Scope | Applicability scope | A single key, a project, an account, or a key family |
| Validity | Effective duration or state | Active, grant duration, emergency disable |

Policies should use stable identifiers for principals and keys. Avoid relying on mutable display names or uncontrolled aliases. Aliases are useful for operations, but authorization decisions need to be bound to the actual resource ID and the current state of the key.

## 4. Actions that need control

“Having access to a key” should not be treated as a single permission. Operations carry different risk levels:

| Category | Typical actions | Risk if granted too broadly |
|---|---|---|
| Data usage | Encrypt, decrypt, encrypt/decrypt data | May expose plaintext or encrypt data without authorization |
| Authentication and signing | Sign, verify, MAC, derive | May forge signatures/MACs or derive subkeys outside intended purpose |
| Wrapping key management | Wrap, unwrap | May recover DEKs or expose wrapped key material |
| Creation and import | Generate, import, create replica | May create non-compliant keys or introduce untrusted key material into the system |
| Retrieval | Get public key, describe key, list versions | May disclose metadata or asset structure |
| Administration | Update policy, create grant, change tags, enable/disable | May expand permissions for other principals or disrupt service |
| Lifecycle | Rotate, schedule deletion, cancel deletion, destroy | May cause loss of decryption capability or break trust |
| Key export | Export, backup, restore | May create copies of key material outside the protection domain |

Permission to verify a public signature is usually less sensitive than permission to sign, because verification uses the public key. For HMAC, verification still requires the shared secret; a principal with HMAC verification permission is often also capable of generating a MAC. Policies must reflect this difference rather than relying solely on action names.

## 5. Principle of least privilege

**Least privilege** requires each principal to have only the minimum permissions necessary for a specific task. When applied to key access:

- Grant permissions per key or group of keys sharing the same purpose; do not grant wildcards across all keys unless necessary.
- Separate encrypt and decrypt permissions if a workload only needs one direction.
- Separate signing permissions from key administration permissions.
- Do not grant export if the application can use a key handle or cryptographic API.
- Restrict permissions by tenant, environment, service identity, and context.
- Grant temporary permissions when only needed for a deployment or recovery task.
- Revoke grants when a workload, user, or integration is decommissioned.

For example, a data-writing service might only need `Encrypt` using the corresponding tenant's key; a data-reading service might need `Decrypt` without needing to modify the policy. A key administrator might manage metadata and rotation without needing permission to decrypt business data.

Least privilege must also be evaluated for permission combinations. A principal might not have permission to export a key, yet have permission to decrypt any ciphertext submitted by an attacker; in some systems, that can still act as a decryption oracle. Restrict the data, context, and number of operations as well.

## 6. Default deny and policy evaluation

A secure design generally applies **default deny**: if there is no explicit allow rule, deny the request. This ensures new permissions do not automatically appear when a key or principal is added.

The evaluation order usually needs to be clearly defined:

1. Authenticate the principal and credential source.
2. Check whether the key exists, is active, and allows the action.
3. Apply mandatory deny rules.
4. Evaluate allow rules by principal, resource, action, and condition.
5. Check grants, boundaries, organization policies, or higher-level guardrails.
6. Return the decision and record an audit event.

Many platforms use explicit deny rules that take precedence over allow rules; some systems also have permission boundaries, organization policies, or grants. Do not assume all KMS/HSM platforms evaluate policies identically. Always read the exact authorization model of the platform in use and test allow, deny, missing-context, and policy-conflict cases.

~~~mermaid
flowchart TD
    A[Request principal + key + action] --> B{Principal authenticated?}
    B -->|No| X[Deny]
    B -->|Yes| C{Key active and action valid?}
    C -->|No| X
    C -->|Yes| D{Explicit deny present?}
    D -->|Yes| X
    D -->|No| E{Allow rule matches resource and context?}
    E -->|No| X
    E -->|Yes| F{Guardrail or grant permits?}
    F -->|No| X
    F -->|Yes| G[Allow operation]
    G --> H[Audit decision and operation]
~~~

This is a general mental model. How a specific product performs policy evaluation may differ; the policy engine must be verified against documentation and practical testing.

## 7. RBAC and ABAC for key access

Two common models can be combined:

| Model | How permissions are granted | Strengths | Risks to manage |
|---|---|---|---|
| RBAC (Role-Based Access Control) | Assign permissions to a role, then assign principals to the role | Easy to standardize by function and operations team | Overly broad roles or role accumulation |
| ABAC (Attribute-Based Access Control) | Evaluate attributes of principal, resource, action, and context | Flexible permissions by tenant, environment, and purpose | Incorrect, missing, or caller-controlled attributes |
| Hybrid | Roles define action groups; conditions restrict resource/context | Scalable while maintaining granular constraints | Complex policies requiring thorough testing |

RBAC example: the `order-reader` role has decrypt permission on keys dedicated to order data. ABAC example: allow only if the principal belongs to `order-service`, the key has tags `purpose=orders` and `environment=production`, and the request context has a matching tenant.

Do not use tags or attributes arbitrarily supplied by the caller to grant permissions to itself. Attributes driving authorization decisions must come from trusted sources, be protected against unauthorized modification, and have rules for handling missing data.

## 8. Separating key usage from administrative permissions

An important principle is separating **data-plane permissions** from **control-plane permissions**:

- Data plane covers operations that use a key to encrypt, decrypt, sign, verify, wrap, or unwrap.
- Control plane covers operations to create keys, modify policies, issue grants, attach tags, enable/disable, rotate, or schedule deletion.

An application service typically only needs data-plane permissions on specific keys. A platform administration team might need control-plane permissions without needing to read plaintext. A security team might approve policies or monitor audits without needing to use keys directly.

| Role | Permissions to grant | Permissions usually not needed |
|---|---|---|
| Application workload | Minimum operations on specific keys | Update policy, create grant, delete key, export |
| Key operator | Manage key state, perform procedural rotation | Decrypt business data by default |
| Security approver | Review policies, approve sensitive changes | Use keys for workloads |
| Auditor | Read audit logs and required metadata | Sign, decrypt, export keys |
| Break-glass administrator | Controlled, time-bound emergency permissions | Routine usage or un-audited access |

Separating permissions reduces the risk that a single compromised account can modify a policy, grant permissions to itself, and use the key to extract data.

## 9. Separation of duties and dual control

**Separation of duties** divides sensitive steps across multiple roles. **Dual control** requires at least two independent people or principals to participate before a critical operation is executed.

Operations that may require dual control:

- Changing the key policy for critical production keys.
- Creating broad grants or granting access to a new principal.
- Exporting or restoring key backups.
- Changing the quorum or security domain of an HSM.
- Scheduling deletion or destroying a CA/master key.
- Approving emergency access.

For example, an operator creates a key rotation request; another approver verifies scope, dependencies, and the rollback plan. An HSM may require M-of-N custodians to perform an administrative ceremony. Each participant's identity, timestamp, and approval details must be recorded.

Not every operation requires multiple people. Apply dual control to high-risk operations capable of causing data loss or privilege escalation, so routine operational workflows are not unnecessarily slowed down.

## 10. Context-aware access and purpose constraints

Policies can restrict permissions based on context beyond principal and key:

- Environment: production, staging, or development.
- Tenant/account/project: only data belonging to the assigned domain.
- Workload identity: specific service, namespace, or workload attestation.
- Region or network boundary: only from approved deployment regions.
- Time window: temporary grants or operations within maintenance windows.
- Key purpose: encryption, signing, tokenization, or backup.
- Data context: tenant ID, record type, or application ID bound to the ciphertext.

Some KMS platforms support encryption context: a set of key-value pairs attached to encrypt/decrypt operations and authenticated as AAD. Context conditions can be used in policies to restrict decryption only when the encryption context matches.

Encryption context is not secret; it is often transmitted with the request and may appear in audit logs. Do not put passwords, access tokens, or sensitive data into the context. Context values must be canonicalized and reproduced identically during decryption; if they differ, the operation may fail.

Context only provides protection if it is derived from a trusted source. If a caller can arbitrarily choose any tenant ID and the policy only checks for the presence of that field, an attacker can claim a different tenant. Context must be bound to an authenticated identity and verified business authorization.

## 11. Key policies, IAM policies, and grants

In a KMS, access permissions may be expressed across multiple layers:

- **Key policy:** policy attached directly to a key, specifying allowed principals and actions.
- **Identity/IAM policy:** policy attached to a user, role, or workload identity.
- **Grant:** specifically scoped permissions issued to a principal or service, usually revocable.
- **Organization policy/permission boundary:** guardrails limiting maximum permissions or prohibiting certain operations.
- **Application authorization:** business-level permission checks before calling the KMS.

Not every platform has all of these layers or combines them in the same way. Some systems require the key policy to directly permit a principal; others evaluate identity policies alongside resource policies. Identify the actual model and avoid assuming an IAM allow alone is always sufficient.

Grants should have a scope, grantee, operations, expiration, or retirement mechanism if supported by the platform. Avoid wildcard grants, ownerless grants, or grants that persist after a workload is deleted.

## 12. Policies for different key types

Policies must reflect the purpose and type of the key:

| Key type | Typical principal | Actions to control |
|---|---|---|
| Data Encryption Key (DEK) | Application or crypto service | Encrypt/decrypt data, typically via envelope encryption |
| Key Encryption Key (KEK) | KMS/HSM and authorized workloads | Wrap/unwrap DEKs, rotate KEK |
| HMAC/signing key | Signing service or webhook service | MAC/sign; restrict principals allowed to generate tags |
| TLS private key | TLS endpoint or HSM-backed service | Sign handshake; restrict export and arbitrary signing |
| CA private key | PKI service and custodians | Issue/sign certificates under strict ceremony and policy |
| Backup key | Backup/restore service and custodian | Wrap/unwrap backups, restore with approval |

Do not use a single key for multiple purposes just to reduce key count. Purpose separation keeps policies clear, enables independent rotation, and limits impact if a service or key is compromised.

## 13. Export controls and non-exportable keys

Export is a high-risk operation because it creates copies of key material outside the KMS/HSM. For many workloads, the application only needs to invoke encrypt/decrypt/sign using a key handle without reading the raw key.

Options include:

- Non-exportable key: key material cannot be exported from the device or service.
- Wrapped export: export is only allowed in encrypted form using a controlled wrapping key.
- No export: policy denies export for all application principals.
- Controlled backup/restore: backups follow a dedicated process with dual control and audit.

Non-exportable does not mean impossible to abuse. If a principal has decrypt permission, an attacker who compromises that principal can ask the KMS to decrypt data. If a principal has sign permission, an attacker can ask it to forge signatures even without extracting the private key. Therefore, operations, context, rate, data scope, and calling applications must all be controlled.

## 14. Key access in envelope encryption

Envelope encryption typically uses a DEK to encrypt data and a KEK to wrap the DEK. The application does not need permission to export the KEK; it only needs permission to call wrap/unwrap or KMS decrypt on the wrapped DEK.

A secure policy can specify:

1. The workload may only use a specific KEK in the production environment.
2. The workload may only unwrap DEKs when the encryption context matches the tenant and purpose.
3. The workload cannot export the KEK, update key policies, or schedule deletion.
4. Only key operators may rotate the KEK according to procedure.
5. Only backup/restore roles may use recovery permissions upon approval.
6. Audits record principal, key ID, operation, context, and outcome.

~~~mermaid
flowchart TD
    A[Application workload] --> B[Request unwrap DEK]
    B --> C[Authorization: principal + key + action + context]
    C -->|Allow| D[KMS/HSM uses KEK]
    C -->|Deny| X[Deny and audit]
    D --> E[DEK returned or used via handle]
    E --> F[Application encrypts/decrypts data]
    F --> G[Ciphertext + wrapped DEK]
    G --> H[Storage]
~~~

If the application receives a plaintext DEK in memory, minimize its lifetime and restrict heap dumps and process access. When the provider supports performing operations inside the HSM/KMS, consider keeping key operations inside the service.

## 15. Example policy following least privilege

Suppose a system has a key protecting production order data. The order service needs to decrypt wrapped DEKs for its tenants. A logical policy can be described as:

~~~yaml
policy_name: order-data-decrypt
default_effect: deny
rules:
  - effect: allow
    principal: workload:order-service-prod
    resource: key:orders-kek-prod
    actions:
      - decrypt
    conditions:
      environment: production
      tenant_context: matches_authenticated_tenant
      purpose: orders-data
  - effect: deny
    principal: "*"
    resource: key:orders-kek-prod
    actions:
      - export
      - update_policy
      - schedule_deletion
~~~

This is a pseudo-policy to illustrate the model, not a schema directly usable on a specific KMS. In an actual implementation, map principal, resource, action, and conditions into the official syntax of the platform. Deny rules must be ensured to take effect in the active policy evaluation model.

This policy alone does not prove the tenant context is valid. The application must authenticate the caller and obtain the tenant from a trusted source before constructing the KMS request. If the tenant context is sent by the client unchecked, the condition can be exploited.

## 16. Controls at the application and at the KMS/HSM

Defense in depth should be enforced:

- **Application layer:** authenticate users, verify business permissions, tenant ownership, record access, and request purpose.
- **Workload identity layer:** authenticate services, issue short-lived credentials, and limit scope.
- **KMS/HSM layer:** verify principal, key, action, context, key state, and policy.
- **Infrastructure layer:** restrict network, host, process identity, filesystem, and administrative privileges.
- **Audit/monitoring layer:** log operations, detect anomalies, and raise alerts.

A KMS/HSM does not fully understand the application's business context. For example, a KMS might know `order-service` is allowed to decrypt with `orders-kek`, but it does not know whether the end user is permitted to view order 123. The application must still verify that permission before calling decrypt.

Conversely, checking authorization only at the application is insufficient if the application's credentials are compromised. Policies at the KMS/HSM establish an additional boundary limiting which keys and operations those credentials can use.

## 17. Auditing and monitoring key access

An audit trail needs enough information to answer who did what, to which key, when, from where, and with what outcome.

Useful fields:

- Timestamp and request/correlation ID.
- Authenticated principal or workload identity.
- Key ID, key version, and purpose.
- Requested action.
- Decision: allow or deny.
- Applied context/conditions at a non-sensitive level.
- Request source, region, or workload metadata.
- Operation result and error code.
- Reference to change ticket/approval if it is an administrative operation.

Do not log raw key material, peppers, passwords, access tokens, or sensitive plaintext into audit logs. Encryption context should also not contain secrets since it may be logged.

Signals to monitor:

- A principal accessing a key for the first time or outside normal schedules.
- Sudden spikes in decrypt, unwrap, or sign operations.
- Sharp increases in denied requests or repeated attempts across key IDs.
- Policy/grant changes outside maintenance windows.
- Keys being exported, scheduled for deletion, or restored.
- Retired workloads still using keys.
- Operations from unusual regions, networks, or identities.

Logs must be protected against unauthorized modification and deletion; audit read permissions should be separated from key usage permissions. Configure alerts by severity with assigned owners responsible for handling them.

## 18. Temporary grants and break-glass access

Some operations require elevated permissions for a short time, such as incident investigation, data restoration, or key migration. Permanent permissions should not be granted just to cover rare situations.

A temporary access process can include:

1. The requester states the reason, key, action, and duration.
2. The owner or security approver confirms the scope.
3. Short-lived credentials/grants are issued with minimum scope.
4. Require MFA or strong authentication for administrative operations if supported by the platform.
5. Monitor operations while the permission is active.
6. Automatically expire or revoke the grant.
7. Review audit logs after completion.

Break-glass accounts must be protected separately, never used for daily work, have physical access controls or strong authentication, trigger alerts when used, and undergo post-incident review. Do not allow emergency accounts to become a bypass around all policies.

## 19. Key state and access policy across the lifecycle

Access permissions must also consider the state of the key:

| Key state or policy mode | How the policy should handle it |
|---|---|
| Pending creation | Only allow approved provisioning operations |
| Enabled/active | Allow actions matching purpose and principal |
| Disabled | Deny key usage operations; allow only necessary administration |
| Rotation in progress | Allow new and old versions according to the transition plan |
| Retired-use policy (decrypt-only/verify-only) | Block creating new data; retain limited read/verify access if needed |
| Compromised | Isolate, disable, or revoke per incident response |
| Pending deletion | Block new operations per policy and check dependencies |
| Destroyed | No key material remains to use; historical audit and metadata retained per policy |

A disabled key is not necessarily destroyed; a key pending deletion is not necessarily zeroized yet. Policies and monitoring must accurately reflect the state and not assume that disabling ends the lifecycle.

## 20. Testing key access policies

Do not test only the allowed cases. Both denied scenarios and policy change scenarios must be tested:

- Correct principal, correct key, correct action, and valid context: must allow.
- Correct principal but different key: must deny.
- Correct principal but excessive action: must deny.
- Missing context, wrong tenant, or wrong environment: must deny.
- Key disabled, compromised, or destroyed: must deny usage operations.
- Revoked principal or expired credential: must deny.
- Explicit deny conflicting with allow: outcome must follow defined semantics.
- Retired old workload: no remaining grants or effective permissions.
- Key rotation: principal can only use versions in the permitted phase.
- Break-glass: has approval, expiry, audit, and post-review.

Use a policy simulator or test environment if supported by the platform. Test both direct API calls and paths through the application, because application authorization and KMS authorization can yield different results.

## 21. Common mistakes

- **Granting wildcard permissions:** principals can use more keys than needed.
- **Bundling sign/decrypt with administration:** one compromised credential can both use keys and expand permissions.
- **Using one role for all workloads:** makes it difficult to restrict tenants and blast radius.
- **Trusting caller-provided context:** attackers self-assert a tenant or purpose to satisfy conditions.
- **Lacking default deny:** new keys or principals might receive unintended permissions.
- **Controlling only at the application:** compromised credentials can call the KMS directly.
- **Relying solely on the KMS:** neglecting end-user business authorization inside the application.
- **Assuming non-exportable is enough:** attackers can still call sign/decrypt via the API if permitted.
- **Grants without owners or expiry:** permissions persist after workloads no longer need them.
- **Not auditing denied operations:** missing signals of probing and misconfiguration.
- **Not reviewing policies periodically:** permissions accumulate over time.
- **Ignoring key state:** allowing use of disabled keys or continued use of compromised keys.
- **Break-glass without post-review:** emergency permissions turn into permanent access paths.

## 22. Key access policy design checklist

- [ ] Each key has a clear owner, purpose, environment, and classification.
- [ ] Principals are authenticated using trusted workload/user identities.
- [ ] Policies clearly specify resource, action, and context.
- [ ] Default deny is enforced; explicit deny has clear semantics.
- [ ] Encrypt/decrypt/sign/verify/wrap/unwrap permissions are appropriately separated.
- [ ] Data-plane and control-plane permissions are separated.
- [ ] Least privilege is applied per key, tenant, and environment.
- [ ] RBAC/ABAC attributes originate from trusted sources.
- [ ] Export permissions are prohibited or have appropriate approval and wrapping.
- [ ] Key policies, IAM policies, grants, and guardrails are evaluated together.
- [ ] Separation of duties and dual control exist for high-risk operations.
- [ ] Both application authorization and KMS/HSM authorization are enforced.
- [ ] Key state, rotation, disable, revoke, and deletion are reflected in policies.
- [ ] Audits log principal, key ID, action, context, and decision without logging secrets.
- [ ] Alerts exist for anomalous access, policy changes, and sensitive administrative operations.
- [ ] Temporary grants have expiry; break-glass has approval and post-review.
- [ ] Tests cover allow, deny, context mismatch, revoked identity, and rotation.
- [ ] Policies are reviewed periodically and every change has an owner/evidence.

Key access policy defines the boundary between principals, keys, and cryptographic operations in each context. A secure policy requires default deny, least privilege, separation of usage permissions from administrative permissions, constraints by purpose and context, and enforcement at both the application and the KMS/HSM. When policies are tied to the key lifecycle, backed by reliable auditing, and tested for both allow and deny cases, organizations reduce the risk of key misuse, data exposure, and loss of recoverability.
