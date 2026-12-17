# Valid Certificate but Locked Account or Insufficient Permissions

A digital certificate may be unexpired, possess a valid signature chain, remain unrevoked, and prove control of the corresponding private key. Even so, the user or service holding that certificate can still be denied access. The account may be locked, the subject may have left the organization, the device may be disabled, or the authenticated identity may lack permission to perform the requested action.

This occurs because **certificate verification, identity authentication, account status checking, and authorization are distinct decisions**. A certificate provides cryptographic proof regarding a public key and CA-attested identifying attributes. It does not guarantee the account remains active, nor does it grant every permission to the subject. The system must verify current identity status and enforce authorization policies at every appropriate access boundary.

This lesson explains how to handle cases where a certificate is valid yet the account is locked or lacks sufficient permissions. The scope covers general security and certificate-based authentication applicable to users, devices, servers, services, and workloads, independent of programming language and deployment platform.

## 1. A Valid Certificate Does Not Guarantee Access

A digital certificate is a time-bounded credential. It binds a public key to a subject or identifying attributes under an issuance policy. When a verifier receives a certificate, it must check the CA chain, validity period, purpose, algorithms, revocation status, and proof that the sender controls the private key.

If those checks pass, the system has grounds to trust that the connecting party uses an acceptable certificate and can prove control of the matching key. However, this decision still does not answer:

- Is the subject's account currently active?
- Is the subject locked or suspended due to an incident?
- Does the subject still belong to the allowed organization, tenant, or group?
- Does the subject have permission to access the specific resource?
- Does that permission apply to the current action and context?

For example, an employee's certificate remains unexpired after the employee leaves the organization. If the system only verifies the certificate without checking account status, the employee can continue connecting using credentials that have not yet been revoked. Similarly, an internal service with a valid certificate may authenticate successfully yet lack permission to read another service's data.

### Four Decision Layers

| Layer | Question | Primary Evidence or Data | Outcome |
|---|---|---|---|
| Certificate verification | Is the certificate trusted under PKI policy? | CA chain, trust anchor, validity, KU/EKU, algorithms, CRL/OCSP | Accept or reject certificate |
| Subject authentication | Did the connecting party prove key usage and matching identity? | `CertificateVerify` or protocol proof, verified identity attributes | Determine authenticated principal |
| Status check | Is the principal currently permitted to operate? | Status of account, device, service, organization, and session | Active, locked, disabled, suspended, terminated, or equivalent |
| Authorization | What is the principal allowed to do with which resource? | Roles, permissions, policies, resource, action, and context | Allow, deny, or require extra conditions |

A request proceeds only when all mandatory conditions pass. Success at an earlier layer does not automatically make subsequent layers succeed.

## 2. Distinguishing Certificate Status from Account Status

Certificate status is managed by PKI, typically based on validity periods and revocation data. Account status is managed by the identity management system or authoritative business source. The two lifecycles are related yet not identical.

### Certificate Status

A certificate can exist in states such as:

- **Not yet valid:** current time is before `notBefore`.
- **Within validity period:** falls between `notBefore` and `notAfter`.
- **Expired:** current time exceeds `notAfter`.
- **Revoked:** the CA has published that the certificate is no longer accepted prior to expiration.
- **Superseded:** a new certificate was issued and the old certificate is retired per lifecycle plan.

Actual status must be determined from the certificate, issuing CA, and status-checking policy. Expired or revoked certificates must be rejected under applicable rules, even when the subject's account remains active.

### Account or Subject Status

An account or subject maintains its own status:

| Status | Typical Meaning | Common Access Behavior |
|---|---|---|
| Active / Enabled | Subject is active and eligible to authenticate | Proceed to evaluate permissions for the specific action |
| Locked | Account locked, e.g., due to failed attempts or risk events | Deny login or require an approved unlock workflow |
| Disabled | Account disabled by administrator or workflow | Deny access per policy |
| Suspended | Temporarily paused pending investigation or resolution | Deny or restrict to recovery workflows |
| Terminated | Subject relationship ended, e.g., employee departed or workload deleted | Deny and revoke related credentials |
| Expired | Subject status or contract has expired | Deny until validly renewed |
| Restricted | Subject still exists but only allowed within limited scope | Allow only actions explicitly stated in policy |
| Pending | Registration or approval incomplete | Do not grant full operational permissions |

Status names and semantics vary across systems. Organizations must clearly define which states block authentication, which block authorization, which permit recovery workflows, and which must terminate existing sessions.

### Two-Lifecycle Matrix

| Certificate | Account | General Outcome |
|---|---|---|
| Valid, unrevoked | Active | May authenticate; still must check permissions |
| Valid, unrevoked | Locked | Deny access due to account status |
| Valid, unrevoked | Disabled or Terminated | Deny; handle sessions and certificates per lifecycle policy |
| Valid, unrevoked | Restricted | Allow only actions within restricted scope |
| Revoked | Active | Reject certificate; subject needs another credential if still eligible |
| Expired | Active | Reject certificate; requires valid reissuance or renewal |
| Valid, unrevoked | Pending | Do not grant full operational permissions |

Never infer that an account is active solely because its certificate has not been revoked. Conversely, an Active account does not make an expired, broken-chain, or revoked certificate valid.

## 3. Authentication and Authorization Answer Two Different Questions

**Authentication** identifies the connecting party based on evidence. For certificate authentication, evidence consists of a verified certificate and the ability to use the matching private key within the protocol.

**Authorization** decides which actions the authenticated identity may perform on which resources. The decision may depend on roles, groups, direct permissions, subject attributes, account status, time, device, network location, or business context.

A subject can authenticate successfully yet be denied at the authorization step. This is normal behavior when the subject lacks required permissions. Never grant additional permissions merely to fix an access error without approval from the resource owner or governance workflow.

### Simple Example

A user holds a valid client certificate and an Active account. They have permission to view their team's reports, but lack permission to edit system configurations. When requesting to read a report, policy allows it. When requesting a configuration change, policy must deny it despite the exact same certificate and authenticated session.

### Do Not Use Certificates as Full Permission Lists

Certificates may carry attributes such as Subject, SAN, Key Usage, Extended Key Usage, or Certificate Policies. These attributes help describe identity, purpose, and certificate usage constraints. They must not automatically be interpreted as broad application access rights without a separate authorization policy.

For instance, an EKU permitting client authentication does not mean the certificate holder can call every API. It only indicates the certificate fits an authentication purpose at the certificate layer; business permissions must be evaluated separately.

## 4. Workflow for Handling an Access Request

A general workflow can be organized as follows:

```text
Receive certificate and connection request
              |
              v
Verify chain, validity, purpose, and revocation
              |
              v
Verify proof of private key control
              |
              v
Match identity against target and map principal
              |
              v
Check account/subject status
              |
              v
Evaluate permissions for action and resource
              |
              v
Allow / Deny / Require additional conditions
```

Implementation order may vary by protocol, yet mandatory conditions must be enforced before the protected operation occurs. Systems must keep each layer's result separate for diagnostics and auditing.

### Step 1: Verify the Certificate

Check the path to an accepted trust anchor, signatures, validity period, CA constraints, algorithms, Key Usage, Extended Key Usage, and revocation status. If invalid, reject immediately per PKI policy.

### Step 2: Verify Key Control

In TLS, verify `CertificateVerify` or the equivalent mechanism proving the connecting party can use the matching private key. Never treat sending a public certificate as sufficient authentication.

### Step 3: Resolve the Principal

Extract permitted identity attributes from Subject or SAN, verify namespace, and map to a unique internal record. Do not use certificate serial numbers or display names as long-term subject IDs unless appropriate guarantees exist.

### Step 4: Check Current Status

Query an authoritative source or bounded cache data to determine whether the account is Active, Locked, Disabled, Suspended, Terminated, or Restricted. If mandatory status cannot be verified, apply the defined failure policy; never default to assuming the subject is active.

### Step 5: Evaluate Permissions

Check action, resource, roles, permissions, tenant, and context. Outcomes should carry specific reason codes such as `ALLOW`, `ACCOUNT_LOCKED`, `ACCOUNT_DISABLED`, `INSUFFICIENT_PERMISSION`, or equivalents.

## 5. Handling Locked Accounts

A locked account is typically a state preventing the subject from logging in or using resources for a period. Causes may include repeated authentication failures, anomalous behavior, suspected account takeover, administrative action, or investigation requirements.

A certificate can remain cryptographically valid throughout the entire time an account is locked. This poses no contradiction: the certificate reflects issuance and key state; the identity system reflects current operational eligibility.

### Behavior to Enforce

- Reject new access requests per account policy.
- Do not create privileged sessions solely from a valid certificate.
- Consider terminating existing sessions and tokens if the lock status requires it.
- Record the denial reason without leaking sensitive details to unauthorized parties.
- Allow unlocking only through verified and approved procedures.
- If the account lock stems from suspected private key exposure, evaluate certificate revocation and key rotation.

### Account Lock Is Not Automatically Equivalent to Certificate Revocation

If an account is temporarily locked due to mistyped credentials or detected anomalies, the organization may keep the certificate unrevoked and block usage via the account status layer. When the cause involves a compromised private key or misissued certificate, the CA may need to revoke the certificate.

Revocation decisions must be grounded in cause and policy. Do not automatically revoke every certificate of an account just for a temporary lockout when inappropriate; yet never skip revocation when evidence shows key compromise.

## 6. Handling Disabled or Terminated Accounts

Disabled or Terminated accounts typically indicate the subject is no longer eligible to use services. For instance, an employee departed, a device was decommissioned, or a workload was deleted. Unexpired certificates may still be presented, so the system must check current status.

Termination workflows should address multiple components:

1. Disable the account or principal in the authoritative source.
2. Terminate active sessions and revoke related tokens.
3. Revoke certificates requiring revocation based on cause and policy.
4. Remove or disable permissions, roles, access keys, and delegation relationships.
5. Update device or workload registries if the subject is non-human.
6. Notify dependent services of the status change.
7. Preserve audit evidence and confirm relying verifiers applied the change.

Never rely solely on certificate expiration to terminate privileges. Once an account is terminated, waiting for certificate expiration leaves an unintended window of access.

## 7. When an Account Is Active but Lacks Sufficient Permissions

A principal can be Active and authenticate successfully yet lack permission for a specific action. This is an insufficient-permission denial, distinct from certificate errors or account status blocks.

For example:

- A user is allowed to read data but barred from deleting data.
- A workload is allowed to call service A but barred from calling service B.
- A device is allowed on the management network but barred from accessing secrets vaults.
- An employee belongs to a business group but lacks a transaction approval role.
- An account holds permissions in staging but not in production.

### Decisions Must Bind to Action and Resource

Never store a blanket flag like `certificate_authenticated=true` and allow all operations. Authorization decisions must inspect at least:

- Which principal is requesting?
- Which action is requested?
- Which resource or object is affected?
- Which tenant, namespace, or environment does the subject belong to?
- Are account status and permissions still valid?
- Are extra conditions met, such as approvals, time windows, or trusted device posture?

The outcome for one action does not automatically apply to another. A session may be allowed to read yet denied write; a workload may access one service yet not another.

## 8. Common Authorization Models

### Role-Based Access Control (RBAC)

RBAC assigns permissions to roles; principals are assigned one or more roles via governance workflows. For example, role `report-reader` holds permission to read reports, while `system-admin` holds configuration administration permissions.

Certificates help authenticate the principal. After mapping to the account, the system retrieves roles from an authoritative management source. Never infer roles solely from CA name or an unchecked Subject string.

### Attribute-Based Access Control (ABAC)

ABAC evaluates attributes of subject, resource, action, and environment. For instance, a workload may read data only when belonging to tenant A, currently Active, calling from an allowed environment, and requesting the right resource type.

ABAC suits decisions needing multiple dynamic conditions. Attributes must have trusted provenance and clear update timestamps; never use unverified client-supplied attributes.

### Access Control List (ACL)

An ACL attaches a list of permitted subjects or groups to a specific resource. For instance, a document permits access only to principals in a project group. After verifying the certificate and mapping identity, the system matches the principal against the ACL.

### Combining Models

Many systems combine RBAC, ABAC, and ACLs. Roles can provide baseline rights; context attributes bound scope; ACLs can govern specific resources. Critically, precedence order, conflict resolution, and data sources must be documented.

## 9. Least Privilege and Separation of Duties

Least privilege requires each principal to hold only the permissions needed to perform assigned duties. A valid certificate must never become a justification for broad privileges. Permissions must be assigned by role, scope, and duration.

Common practices:

- Separate read, write, delete, and admin rights.
- Constrain permissions by tenant, namespace, project, and environment.
- Use distinct roles for operations, approvals, and auditing.
- Time-bound privileged access and require approvals.
- Periodically review permissions and strip unneeded rights.
- Avoid sharing one principal or certificate across services with differing trust levels.
- Record the origin and approver of every permission.

Separation of duties prevents a single subject from both initiating and approving sensitive actions. Certificates authenticate the person or service's identity; authorization policies can still require a different principal to approve the action.

## 10. Do Not Grant Permissions Solely from Certificate Attributes

Certificate fields can aid policy decisions, yet their limits must be understood:

- **Issuer:** identifies the issuing CA; does not define the subject's business permissions.
- **Subject or SAN:** carries identifying attributes; does not prove the account remains active.
- **Key Usage / Extended Key Usage:** restricts cryptographic or authentication purposes of the certificate; does not enumerate application permissions.
- **Certificate Policies:** may describe certificate issuance policies; does not substitute for per-resource authorization policies.
- **Serial Number:** identifies a certificate within a CA; is neither a role nor an account ID.

If an organization brings certificate attributes into authorization policies, verify issuer provenance, profile, namespace, and attribute semantics. Never grant administrative roles simply because Subject contains `Admin` or the certificate came from an internal CA.

A secure design pattern maps verified certificates to stable principals, then fetches roles and permission attributes from authoritative governance sources. This allows replacing certificates or rotating keys without unintended permission changes.

## 11. Account Status Changing While a Session Is Active

Checking account status once at session start may be insufficient. An account can be locked or terminated while a TLS connection stays open. If a service checks status only initially and lacks session revocation, a subject can keep executing actions after losing eligibility.

### Ways to Reduce Propagation Lag

- Limit session lifetimes and require re-authentication when needed.
- Check status on sensitive actions rather than only at connection establishment.
- Emit account lock or permission change events to dependent services.
- Support terminating active sessions and revoking active tokens.
- Bound status and permission cache lifetimes.
- Check version numbers or update timestamps of permission data.
- Log when the system receives and enforces changes.

### Status and Permission Caching

Caching reduces load on identity sources, yet can delay enforcement of permission changes or account locks. Policies must specify risk-appropriate TTLs, emergency cache invalidation mechanisms, and behavior when data sources are unavailable.

Never refresh a cache TTL merely because a stale entry was read again. If an account is locked while a service keeps serving a stale `Active` cache entry too long, a valid certificate may continue to be accepted unintentionally.

## 12. When Account Status Cannot Be Checked

Identity sources can become temporarily unavailable due to network faults, maintenance, or outages. Systems must predefine handling rather than arbitrarily allowing access.

| Policy | Behavior | Trade-Off |
|---|---|---|
| Fail closed | Deny if mandatory status cannot be verified | Minimizes risk of permitting locked accounts, but may impact availability |
| Fail open | Proceed based on remaining checks | Preserves availability, yet risks accepting disabled subjects |
| Time-bounded cache | Use most recent verified status within limits | Balances availability and freshness; creates a risk window |
| Controlled exception | Allow narrow scope, short window, with approval | Maintains critical operations, but requires monitoring and auditing |

No single choice fits every service. Sensitive resources or admin operations generally require stricter policies. If caching is used, bound age, verify authoritative provenance, and support emergency lock events.

Never translate an identity source query failure into an `Active` state. "Status unknown" is a distinct outcome, not evidence that the account is permitted to operate.

## 13. Unlocking and Restoring Permissions

Unlocking an account should never be a bare status toggle without verifying cause. If an account was locked due to suspected compromise, re-verify the subject, audit sessions, tokens, and security events before restoring activity.

Recovery workflows may include:

1. Identify the lock reason and originating source.
2. Verify the subject or unlock requester via approved channels.
3. Check for signs of private key or certificate compromise.
4. Revoke affected sessions, tokens, or credentials.
5. Issue new certificates or rotate keys if needed.
6. Restore roles and permissions per current policy without blindly restoring all old rights.
7. Record approver, timestamp, and evidence.
8. Monitor access requests after unlocking.

If an account was locked for policy violations or termination, unlocking may be disallowed. An unexpired certificate confers no right to demand restoration.

## 14. End-to-End Example: Unexpired Employee Certificate After Account Lock

An employee holds a client certificate issued by an internal CA. The certificate is unexpired, has a valid CA chain, appropriate client authentication EKU, and unrevoked status. The employee uses the matching private key to prove possession in the TLS handshake.

Following a security event, the identity management system locks the account for investigation. The certificate is not yet revoked because the organization needs to verify whether the private key was compromised. When the employee attempts to reconnect, the server validates the chain and `CertificateVerify` successfully, maps the certificate to the exact principal, and queries account status.

The identity source returns `Locked`. The server refuses to establish a privileged session and logs reason `ACCOUNT_LOCKED`. If an old session remains active, the system emits a session termination event per policy. Incident response evaluates the lock cause; if private key exposure is indicated, the CA revokes the certificate and the employee receives new credentials only after an appropriate verification workflow.

In this example, neither the signature nor the certificate was wrong. Denial came from account status. Accurately distinguishing the cause prevents weakening certificate validation or granting unintended access.

## 15. End-to-End Example: Active Principal Lacking Permissions

A workload holds a valid certificate, maps to `billing-worker`, and has Active account status. The workload is permitted to call the invoice read API but not permitted to modify payment details.

When the workload submits a read request, RBAC permits it because its role holds `invoice:read`. When the workload submits a payment account update request, policy checks action `billing-profile:update` and denies with reason `INSUFFICIENT_PERMISSION`.

The server does not need to revoke the certificate or lock the account merely because of a single unauthorized request. The certificate remains valid and the principal remains active; only the specific action is denied. If the workload needs new permissions, the resource owner must approve a role or policy change via governance workflows.

## 16. Denial Reason Codes and Auditability

Systems should distinguish denial causes so operations can respond accurately. Internal codes may be standardized as follows:

| Illustrative Reason Code | Failure Layer | Next Action |
|---|---|---|
| `CERTIFICATE_INVALID` | Certificate verification | Check chain, validity, purpose, or signature |
| `CERTIFICATE_REVOKED` | Certificate status | Reject certificate and handle reissuance if appropriate |
| `PROOF_OF_POSSESSION_FAILED` | Private key proof | Reject handshake and investigate key or transcript |
| `IDENTITY_MISMATCH` | Identity mapping | Check SAN, namespace, and subject record |
| `ACCOUNT_LOCKED` | Account status | Follow unlock or investigation procedure |
| `ACCOUNT_DISABLED` | Account status | Deny access; check subject lifecycle |
| `ACCOUNT_TERMINATED` | Subject status | Terminate sessions and handle related credentials |
| `ACCOUNT_STATUS_UNKNOWN` | Status source unavailable | Apply fail-closed/cache/exception policy |
| `INSUFFICIENT_PERMISSION` | Authorization | Deny action; request permission approval if needed |
| `RESOURCE_SCOPE_MISMATCH` | Authorization/scope | Check tenant, namespace, and resource |

These codes are design examples, not mandatory TLS or X.509 error codes. Organizations should maintain consistent code sets across services and logs.

### Essential Log Contents

- Request or session ID.
- Internal principal after mapping.
- Certificate references such as Issuer, Serial, or fingerprint; never log private keys.
- Chain verification and key proof outcomes.
- Account status along with source and data timestamp.
- Action, resource, and evaluated authorization policy.
- Allow/deny outcome and reason code.
- Decision timestamp and policy version.

End-user error messages can be generalized to avoid revealing whether a specific account exists or is locked. Internal logs must be detailed enough for authorized investigators while protected from tampering and unauthorized access.

## 17. Common Design Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Treating a valid certificate as sufficient for access | Locked accounts can still use unexpired certificates | Check principal status separately |
| Treating unrevoked status as an Active account | Misses account locks or subject terminations | Use an authoritative identity source |
| Merging Authentication and Authorization | Valid principals receive unexpectedly broad privileges | Evaluate permissions by action and resource |
| Granting permissions solely by Issuer or Subject | CA or display names act as roles | Map principal first, then fetch permissions from policy |
| Failing to terminate sessions on account lock | Old sessions keep working after losing eligibility | Support session and token revocation |
| Unbounded status caching | Stale Active status keeps being used | Risk-based TTL and emergency cache invalidation |
| Treating status query errors as Active | Unverified subjects remain allowed | Distinct Unknown state and explicit failure policy |
| Automatically restoring all permissions upon unlock | Old or privileged rights return unintentionally | Review and approve current permissions |
| Revoking all certificates on a temporary account lock | Unnecessary disruption and lost cause distinction | Decide based on cause, severity, and policy |
| Failing to revoke certificate on key compromise | Compromised key remains usable | Revoke, rotate keys, and terminate sessions |

## 18. Status and Permission Testing Matrix

Testing must verify each layer operates independently and final decisions are correct across combinations.

| Certificate | Key Proof | Account Status | Action Permission | Expected Outcome |
|---|---|---|---|---|
| Valid | Succeeds | Active | Sufficient | Allow per policy |
| Valid | Succeeds | Locked | Sufficient | Deny because account is locked |
| Valid | Succeeds | Disabled | Sufficient | Deny because account is disabled |
| Valid | Succeeds | Terminated | Sufficient | Deny and handle subject lifecycle |
| Valid | Succeeds | Active | Insufficient | Deny specific action |
| Valid | Succeeds | Restricted | Action within restricted scope | Allow if all restriction conditions pass |
| Valid | Succeeds | Restricted | Action outside scope | Deny |
| Revoked | Succeeds | Active | Sufficient | Deny because certificate is revoked |
| Expired | Succeeds or unable to produce valid proof | Active | Sufficient | Deny because certificate is no longer valid |
| Valid | Fails | Active | Sufficient | Deny for failing to prove key control |
| Valid | Succeeds | Unknown | Sufficient | Apply Unknown status policy; never default to Active |
| Valid | Succeeds | Active | No permission on cross-tenant resource | Deny due to scope mismatch |

### Testing Mid-Session Changes

- Establish a session while the account is Active, then lock the account and verify the session is handled within policy bounds.
- Revoke a role permission while a session remains open and check the next action.
- Break connectivity to the identity source to verify cache and fail-closed/fail-open policies.
- Update account status while keeping the certificate unrevoked; confirm the system still denies access.
- Keep the account Active while revoking the certificate; confirm rejection at the PKI layer.
- Verify logs distinguish `ACCOUNT_LOCKED` from `INSUFFICIENT_PERMISSION`.

## 19. Diagnostic Workflow When Access Is Denied

When a user or service reports a valid certificate yet cannot gain access, never start by granting extra permissions or issuing new certificates. Pinpoint the exact layer causing denial:

1. Confirm which certificate is actually presented, which CA issued it, and whether it is valid.
2. Check chain, purpose, and revocation status.
3. Verify proof of key control in the session.
4. Check which principal the certificate identity maps to.
5. Read account status from the authoritative source and check data freshness.
6. Identify the denied action and resource.
7. Check roles, permissions, tenant, namespace, and policy conditions.
8. Inspect whether stale sessions or tokens still linger after status changes.
9. Check caches, sync lag, and policy versions.
10. Document findings with evidence, then route permission-change or unlock requests to the right approver.

Never disable certificate verification to resolve account errors. Nor should accounts be unlocked or granted permissions solely because the user shows an unexpired certificate. Every change requires proper procedure and authority.

## 20. Design and Operations Checklist

Before deploying certificate authentication tied to accounts and access permissions, confirm:

1. Certificate chain, validity, purpose, algorithms, and revocation status are checked.
2. Proof of private key usage is verified in the current session.
3. Identity attributes map to a unique internal principal.
4. Account status is sourced from an authoritative registry.
5. Locked, Disabled, Suspended, Terminated, Restricted, and Unknown have clear handling rules.
6. Valid certificates do not automatically bypass account status.
7. Permissions are evaluated by action, resource, tenant, and context.
8. Issuer, Subject, SAN, EKU, and Serial are not substituted for roles or permissions without explicit policy.
9. Sessions and tokens can be revoked when status or permissions change.
10. Caches have TTLs and invalidation mechanisms for urgent events.
11. Clear policies exist when identity sources are unavailable.
12. Unlocking and restoring permissions require verification, approval, and auditing.
13. Logs distinguish certificate errors, identity errors, account status, and insufficient permissions.
14. Test matrices cover locked accounts, insufficient permissions, and mid-session changes.

## 21. Key Takeaways

A valid certificate indicates only that the certificate satisfies applicable PKI conditions. After verifying the certificate and private key usage, the system still must map the exact subject and check account status. A locked, disabled, or terminated account can still possess an unexpired, unrevoked certificate; account status must be enforced independently.

Even when an account is Active and identity is authenticated, the subject may still lack permission for a specific action or resource. Authorization must rely on roles, attributes, ACLs, and context from trusted sources under the least privilege principle. Never use CA, serial number, or names inside a certificate as default access privileges.

Systems must also handle mid-session status changes, bound caches, revoke sessions, and enforce policies when identity sources are unavailable. By clearly separating certificate, identity, account status, and permissions, denials become accurate, diagnosable, and far less likely to prompt security-weakening exceptions.
