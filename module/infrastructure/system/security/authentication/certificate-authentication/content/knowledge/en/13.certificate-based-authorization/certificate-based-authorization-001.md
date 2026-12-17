# Binding Access Permissions to Identity Under the Least Privilege Principle

Digital certificates help systems verify the identity of an individual, device, or service. After successful certificate authentication, the system must decide which resources that subject is allowed to access and what actions it may perform. This is the **authorization** step. A valid certificate does not automatically grant all permissions; it provides proof of identity so the system can map it to a security principal and then apply access policies.

The least privilege principle requires that each principal receive only the permissions necessary to complete its assigned tasks, within an appropriate resource scope and time window. Permissions should be explicitly granted, denied by default when no allowing policy exists, and capable of being reviewed and revoked when needs change.

This content presents certificate-based authentication and authorization within a general security scope, independent of programming language and deployment platform.

## 1. Identity Authentication and Authorization Are Two Distinct Decisions

In a system using certificates, the fundamental flow consists of two decisions:

- **Authentication:** verifying the certificate, trust chain, validity period, revocation status, identity, and proof that the subject controls the private key. The result is an identity verified according to policy.
- **Authorization:** using that identity along with the resource, action, and context to decide whether to allow or deny the request.

For example, a reporting service connects to a payment management service using mTLS. The client certificate is successfully verified and mapped to the principal `payment-reporting-service`. The authentication result only establishes that the caller is the recognized reporting service. The authorization policy may allow this principal to read transaction statuses, while denying refunds, modifying recipient details, or changing payment configurations.

If the certificate is valid but the principal lacks permission to perform the action, the request must be denied at the authorization layer. If the certificate is invalid, the system must reject it at the authentication layer before creating an authenticated principal. The outcome of one layer should never be used as a substitute for the other.

## 2. From X.509 Certificate to Principal

An X.509 certificate contains a public key and identifying attributes, such as Subject, Subject Alternative Name (SAN), Issuer, validity period, and extensions. After verifying the certificate, the system needs to map those trusted attributes to a stable internal identifier.

A principal may represent:

- A user or employee.
- A service calling another service.
- A managed device.
- An automated agent or a workload in the infrastructure.
- An organization or unit verified according to policy.

Mapping must rely on verified attributes and explicit rules. Some common options include:

| Attribute | Potentially Suitable Usage | Points Requiring Caution |
| --- | --- | --- |
| SAN DNS | Identifying a service or host by verified DNS name | Must verify the exact target name and allowed domain; do not accept a name merely because it appears in the certificate |
| SAN URI | Identifying a workload or service by URI identifier | Must specify namespace, issuer, and URI normalization rules |
| SAN email | Identifying an email address under an appropriate certificate profile | Addresses can change or be reassigned; requires an authoritative source and lifecycle policy |
| Subject Distinguished Name | Mapping by subject name or organizational attributes | Subject may not be unique; should not rely solely on Common Name without additional rules |
| Issuer combined with serial number | Identifying a specific certificate | Reissuance or certificate rotation creates a new serial number, requiring mapping updates |
| Certificate fingerprint | Identifying an exact approved certificate | Replacing a certificate changes the fingerprint; requires a transition process and revocation of old fingerprints |

No single attribute fits every type of principal. The system needs to determine identity based on the issuance profile, trusted CA, and intended purpose. If multiple CAs can issue the same name, mapping based solely on the name may allow certificates from unintended sources to resolve to the same principal.

An internal identifier should remain stable across certificate renewals when the business identity does not change. For example, a service's principal can remain the same even if the serial number and fingerprint change after key rotation. If policy binds permissions directly to a fingerprint, a process is needed to update permissions and allowlists for every certificate replacement.

## 3. A Certificate Is Not an Access Control List

A standard certificate attests to the binding between an identity and a public key according to the CA's policy. Fields such as Subject, SAN, Key Usage, Extended Key Usage, or Certificate Policies can provide information for verification and classification, but they are not automatically application resource permissions.

For example:

- EKU `clientAuth` indicates the certificate is intended for TLS client authentication; it does not grant permission to read a database.
- A SAN URI identifies the calling service; it does not inherently grant permission to call every API.
- A certificate policy OID may indicate an issuance profile or assurance level; an application should only use it as a policy input when explicit trust rules exist.
- An organization or organizational unit field should not be interpreted as an administrative role if the CA and issuance process do not guarantee that attribute.

If an organization needs to carry attributes or delegated privileges in a certificate, it must have a dedicated profile, issuing authority, and verification rules. An attribute certificate is a separate model for carrying attributes about a subject; it also requires verification of issuer, scope, validity period, and policy. Permissions should not be inferred from an arbitrary text field in an X.509 certificate.

Design is generally easier to govern when the certificate provides identity while a centralized access management system holds roles, groups, and resource permissions. When permissions change, the organization can update policies without needing to reissue certificates solely to alter application privileges.

## 4. Applying the Least Privilege Principle

Least privilege means granting only the exact permissions needed, to the right subject, on the right resource, and for the required duration. This principle limits damage if a private key is compromised, a certificate is misused, or a service is breached.

A least-privilege policy must answer:

1. **Who?** Which principal has been authenticated?
2. **On which resource?** Which specific resource, data scope, or group of objects is being accessed?
3. **Performing what action?** Reading, creating, updating, deleting, approving, signing, or administering?
4. **Under what conditions?** Which environment, time window, sensitivity level, device posture, or request context is permitted?
5. **For how long?** Does the permission have an expiration, require re-approval, or need periodic review?

Fundamental rules:

- Deny by default if no explicit allowing policy exists.
- Do not grant administrative privileges merely because a principal authenticated with a certificate.
- Separate read permissions from write, delete, approval, and configuration management permissions.
- Restrict resource scope rather than granting system-wide permissions.
- Use temporary permissions for special tasks and expire them automatically upon completion.
- Review and remove permissions that are no longer needed.
- Log access decisions so they can be audited.

Least privilege must also be applied to internal services. A service trusted by an internal CA should not automatically be allowed to access every service or dataset on the network.

## 5. RBAC and ABAC Models

Two commonly used models for binding permissions to principals are RBAC and ABAC. They can be combined.

### Role-Based Access Control (RBAC)

RBAC assigns permissions to roles; principals are assigned one or more roles according to their responsibilities. For example, the principal `payment-reporting-service` is assigned the role `transaction-reader`, which only has permission to read transaction statuses.

The advantage of RBAC is ease of management when an organization has stable task groups. However, overly broad roles or accumulating too many roles can result in permissions exceeding actual needs. Roles should be defined by specific responsibilities and membership reviewed periodically.

### Attribute-Based Access Control (ABAC)

ABAC makes decisions based on attributes of the subject, resource, action, and environment. Subject attributes may include principal, group, workload type, or unit; resource attributes may include sensitivity level, owner, or data region; environment attributes may include time, source network, or device state.

For example, a service may read reporting data if the principal belongs to the reporting group, the resource lies within its assigned scope, and the request originates from an approved production environment. If any condition fails, the policy denies access.

### Combining RBAC and ABAC

RBAC can define baseline permissions by function, while ABAC restricts permissions by resource and context. Regardless of the model used, identity attributes extracted from the certificate must be verified before being used in a decision. Never trust an attribute merely because it was sent in the request payload.

| Criterion | RBAC | ABAC |
| --- | --- | --- |
| Decision basis | Roles assigned to the principal | Attributes of subject, resource, action, and environment |
| Suitable when | Responsibilities and permission groups are relatively stable | Fine-grained restrictions by resource and context are needed |
| Common risks | Overly broad roles or permission accumulation | Complex policies, inaccurate or inconsistent attributes |
| Controls | Reviewing roles and memberships | Governing attribute sources, rules, and evaluation order |

## 6. Flow from Certificate to Access Decision

A reference flow for a service using mTLS:

1. The client connects and presents its client certificate.
2. The TLS termination endpoint verifies the chain, validity period, revocation status, identity, EKU/KU, and proof of private key possession.
3. The system maps the verified certificate attributes to a stable internal principal.
4. The authorization component retrieves trusted roles or attributes for the principal.
5. The policy evaluates the principal, resource, action, and context.
6. The request is executed only when the decision is allow.
7. The system logs the principal, resource, action, outcome, and reason according to audit policy.

```text
Client certificate
        |
        v
TLS / PKI verification
(chain, validity, revocation, EKU/KU, proof of possession)
        |
        v
Map verified identity
        |
        v
Internal principal
        |
        +------ Trusted roles / attributes
        |
        v
Access policy
(principal + resource + action + context)
        |
        v
     Allow / Deny
        |
        v
Execute or block request + write audit log
```

If TLS terminates at a proxy or API gateway, backend services must only trust the identity verified by the TLS termination point and forwarded over a protected internal channel. An identity header sent directly by an external client must never be trusted. The proxy must strip or overwrite client-supplied headers, authenticate its connection to backend services, and protect the integrity of the principal information.

## 7. Example of Least-Privilege Service Design

Suppose an organization operates three services:

- `report-service`: aggregates and reads reporting data.
- `payment-service`: processes transactions and refunds.
- `audit-service`: reads audit events and archives evidence.

Each service holds a client certificate issued by an internal CA. After verifying the certificates, the system maps them to their respective principals. The permission policy might look like this:

| Principal | Resource | Allowed Actions | Denied Actions |
| --- | --- | --- | --- |
| `report-service` | Transaction data authorized for reporting | Read | Create transactions, issue refunds, delete |
| `payment-service` | Transactions within processing scope | Create and update state per workflow | Administer CA, modify audit logs |
| `audit-service` | Audit logs | Read and archive per policy | Modify transactions, issue refunds |

If `report-service` sends a refund request, its certificate remains valid, but policy does not permit that action. The system denies the request and records `authorization denied`. If `report-service`'s certificate is expired or revoked, the connection is rejected at the authentication step before evaluating permissions.

This example shows how principal-based authorization limits blast radius when a service is compromised. An attacker who gains control of `report-service` does not automatically gain permission to issue refunds or alter payment data.

## 8. Access Permissions Must Follow Certificate and Identity Lifecycles

Identities and permissions can change while a certificate is still within its validity period. For instance, an employee transfers departments, a service is decommissioned, a device is lost, or a workload is no longer permitted to call a system. Therefore, authorization policies need their own lifecycle linked with certificate management.

Events that must be handled:

- **Certificate issuance:** verify identity, authorization to request, and principal scope before granting initial permissions.
- **Renewal or key rotation:** preserve the business principal if the identity has not changed, but re-verify the certificate and update serial/fingerprint if policies reference them.
- **Role change:** update permissions in the authorization system; do not assume a valid certificate means old roles still apply.
- **Certificate revocation:** reject authentication with revoked certificates per policy and invalidate related sessions or credentials when necessary.
- **Identity termination:** remove permissions and block new issuance; revoke active certificates if the subject is no longer eligible.
- **Private key incident:** rotate keys, revoke affected certificates, review prior activity, and audit permissions of the impacted principal.

Systems may cache authentication or authorization results to improve performance. Caches must have an appropriate TTL and an invalidation mechanism when a certificate is revoked, a principal is locked, or permissions change. Caching permissions for too long can allow a subject to retain access after losing authority.

## 9. Safeguards for Authorization Policies

**Governing identity sources:** use only attributes from verified certificates and trusted identity management sources. Do not allow requesters to choose an arbitrary principal or role in an access request.

**Default deny:** if no policy is found for the principal, resource, or action, deny access. Do not use broad default permissions merely to avoid operational errors.

**Separation of duties:** the person or service authorized to request a certificate should not necessarily be authorized to approve access permissions. Privileged access should have independent approval and change control.

**Time bounding:** privileged permissions should have an expiration, purpose, and owner. Temporary permissions must expire automatically or be reviewed prior to renewal.

**Protecting identity propagation:** if a proxy forwards the principal to backend services, accept information only from trusted proxies over protected channels; prevent clients from spoofing headers or identity fields.

**Auditing:** record the principal, necessary certificate or issuer/serial details, resource, action, outcome, and applied policy. Do not log private keys, session secrets, or sensitive authentication data.

**Permission reviews:** periodically verify which permissions each principal still needs, who the business owner is, and which permissions should be removed.

## 10. Common Pitfalls

| Pitfall | Consequence | Control |
| --- | --- | --- |
| Treating a valid certificate as permission to access all resources | Authenticated identities hold overly broad privileges | Separate authentication from authorization and enforce per-resource/action policies |
| Mapping solely by non-unique Common Name | Multiple certificates may resolve to the same principal | Use verified attributes with appropriate namespace and issuer |
| Treating EKU `clientAuth` as API invocation permission | Confuses TLS authentication purpose with application privileges | Use EKU to validate certificate role, then evaluate permissions separately |
| Trusting client-submitted roles | Clients can escalate their own privileges | Retrieve roles from trusted sources and managed policies |
| Granting administrative permissions to all internal services | One compromised service can impact the entire system | Grant least privilege by task and resource |
| Using fingerprint as the sole identifier without a rotation process | Valid new certificates are rejected or old permissions are not removed | Manage mappings during certificate replacement and revoke old fingerprints |
| Caching permissions for too long | Revoked permissions remain usable | Set appropriate TTLs and cache invalidation mechanisms |
| Trusting client identity headers through a proxy | Principals can be spoofed | Strip external headers at the proxy, set verified identity, and secure internal connections |
| Failing to review permissions after a subject changes roles | Stale permissions persist longer than needed | Tie identity lifecycle to permission reviews and revocation |

## 11. Essential Test Cases

| Test Case | Expected Outcome to Verify |
| --- | --- |
| Valid certificate mapping to a known principal | Principal is identified accurately; proceed to policy evaluation |
| Valid certificate with no identity mapping | Deny per policy, do not create an arbitrary principal |
| Two different issuers issuing the same Subject | Do not merge into one principal if the trust domain is not permitted |
| Principal has read permission but requests delete | Deny the delete action |
| Principal has no matching policy | Deny by default |
| Principal has the right role but resource is out of scope | Deny access to that resource |
| Certificate has EKU `clientAuth` but principal lacks API permission | Authentication may succeed; authorization denies |
| Expired or revoked certificate | Reject at the authentication step; do not use cached permissions to bypass |
| Renewed certificate with changed serial but unchanged identity | Principal mapping continues accurately per policy; new certificate is still verified |
| Locked principal or revoked role | New requests are denied and permission caches are invalidated per policy |
| Proxy receives spoofed identity header from client | Header is stripped/overwritten; backend receives only the proxy-verified principal |
| Temporary permission expires | Deny action after expiration time |
| Two services share the same CA but have different permissions | Each principal has only its assigned permissions; do not generalize permissions from a shared CA |

Testing should cover both allow and deny cases. For each request, verify that the identity is mapped accurately, the right policy is selected, the actual operation does not exceed granted permissions, and logs record the correct reason. Do not check response codes alone; verify resource state afterward to confirm denied operations produced no side effects.

## 12. Design Checklist for Certificate-Based Authorization

- [ ] Identified the principal types and certificate attributes used for identity mapping.
- [ ] Mapping attributes are verified against the proper CA, trust domain, and issuance profile.
- [ ] Non-unique name fields are not used as sole identifiers without additional constraints.
- [ ] Separated certificate authentication results from authorization decisions.
- [ ] Defined permissions by principal, resource, action, and context.
- [ ] Default deny applies when no allowing policy exists.
- [ ] Applied least privilege, scope restrictions, and expiration for privileged access.
- [ ] Roles and permissions come from trusted sources, never accepted arbitrarily from clients.
- [ ] Process exists to update permissions when identities or roles change.
- [ ] Handled certificate revocation, principal disablement, and authentication/authorization caches.
- [ ] Protected identity information when proxies forward requests to backend services.
- [ ] Decision logging and periodic permission review processes are in place.
- [ ] Tested allowed access, denied access, and certificate rotation scenarios.

## Key Takeaways

- Certificates authenticate identity; the authorization system decides what a principal can do on which resources.
- Mapping certificates to principals must rely on verified attributes, accounting for issuer and trust domain.
- KU/EKU describe key/certificate usage purposes and do not inherently grant application access permissions.
- Least privilege requires narrow scope, default deny, appropriate durations, and periodic review.
- RBAC assigns permissions by role; ABAC evaluates attributes of subject, resource, action, and environment; both can be combined.
- Permissions must be updated when identity, role, certificate, or revocation status changes.
- Every allow or deny decision must be explainable and auditable without exposing authentication secrets.
