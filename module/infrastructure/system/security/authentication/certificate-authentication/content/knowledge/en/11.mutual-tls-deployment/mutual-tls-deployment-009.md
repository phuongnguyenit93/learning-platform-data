# Distinguishing Authentication in the mTLS Handshake from Resource Access Authorization

Mutual TLS (mTLS) enables both ends of a connection to verify each other's certificates while establishing a TLS channel. This step identifies the peer and proves the peer controls the private key corresponding to the presented certificate. However, **a peer that has authenticated successfully is not inherently permitted to access all resources or perform all actions**.

Authentication and authorization address two different questions:

- **Authentication:** Who is the peer, is the certificate trusted for this purpose, and did the peer prove control of the private key?
- **Authorization:** Is the authenticated principal permitted to perform a specific action on a specific resource in the current context?

Conflating these two decisions can cause a system to grant overly broad permissions to every certificate issued by a trusted CA, or continue allowing access merely because the TLS connection remains open after the peer's permissions have changed. This lesson explains the boundary between handshake authentication and resource access decisions, how to map certificates to principals, how to enforce policies, and testing scenarios. The content falls within general security, independent of programming language and deployment platform.

## 1. Two Distinct Security Questions

In an mTLS connection, both sides can present certificates and verify the peer's certificate. Once the handshake completes, each side can have proof that the peer satisfied the configured authentication conditions.

That alone does not answer business questions such as:

- Is the peer allowed to call this API?
- Is the peer allowed to read this tenant's records?
- Is the peer allowed to write or delete data?
- Is the peer allowed to approve transactions or only submit requests?
- Is the peer allowed to access resources in the production environment?
- Are the peer's permissions still valid after a role or account status changes?

For example, a service receives connections from a partner's workload. The client certificate was issued by a partner CA already accepted by the organization, the signature is valid, and the workload proves control of the private key. This authenticates the workload under the certified identity. Yet that workload may only be permitted to submit reconciliation data to a designated endpoint; it is not allowed to read customer data, modify configurations, or call administrative APIs.

| Concept | Question | Outcome |
|---|---|---|
| Peer authentication | Which peer is connecting and is the proof valid? | Verified identity or handshake rejected |
| Identity mapping | Which principal in the administrative domain corresponds to the certificate identity? | Normalized principal |
| Authorization | Is the principal permitted to perform the action on the resource? | Allow, deny, or require additional conditions |
| Enforcement | Which component enforces that decision? | Request processed or blocked |

Authentication is the input foundation for authorization. It does not replace authorization.

## 2. What Does mTLS Verify During the Handshake?

In mTLS, each party can present a certificate according to its TLS role. The receiving party checks the certificate and proof of key control per configuration.

Verification typically includes:

1. Checking certificate structure and required attributes.
2. Building a certificate path to an accepted trust anchor.
3. Verifying signatures on certificates in the path.
4. Checking validity period, Basic Constraints, Key Usage, EKU, Name Constraints, and applicable policies.
5. Checking revocation status per configured mechanism and policy.
6. Matching the expected identity against the SAN or profile-defined identifier.
7. Verifying the peer controls the corresponding private key during the handshake.

In TLS, proof of key control is generated via handshake messages and cryptographic verification according to the protocol version. Holding only a copy of the public certificate is insufficient to prove control of the private key.

When mandatory checks succeed, the verifier can conclude that the peer is authenticated under the active trust store and TLS policy.

### A Valid Certificate Does Not Mean All Attributes Are Trusted

A certificate may be signed by a trusted CA yet still fail to match the intended purpose. For example:

- A certificate issued solely for server authentication is used as a client identity.
- SAN does not belong to an allowed namespace.
- A certificate represents a testing workload yet connects to production resources.
- The certificate is unexpired, yet the principal was disabled in the identity management system.
- The CA is trusted for one service, yet not authorized to issue identities with administrative privileges.

The verifier must apply profiles and policies by purpose, not merely verify that the CA signature is valid.

### mTLS Configuration Must Require Certificates When Needed

Some listeners may be configured to require client certificates; others request them optionally or allow connections to continue without a certificate. If an application requires mandatory mTLS, it must confirm that client certificates are actually requested, verified, and bound to the session before permitting operations needing that identity.

Do not infer mTLS is enforced merely because a server configures a trust store or is capable of accepting certificates. Test actual behavior when a client presents no certificate, presents a wrong certificate, or fails to prove control of the private key.

## 3. Client and Server Roles in Mutual Authentication

In a TLS connection, the server typically presents a server certificate for the client to verify. With mTLS, the server requires the client to also present a client certificate and verifies it.

| Role in Handshake | Proof Presented | Verifier | Outcome |
|---|---|---|---|
| TLS server | Server certificate and proof of key control | TLS client | Client verifies server endpoint |
| TLS client in mTLS | Client certificate and proof of key control | TLS server | Server verifies client peer |
| Application behind TLS terminator | Identity info forwarded over trusted channel | Backend | Backend verifies forwarding source and authorized context |

The two authentication directions are two separate decisions. The client trusting the server's CA does not mean the server trusts the CA issuing client certificates. In mTLS, the server needs a trust store and profile for client identity; the client needs a trust store and identity rules for server identity.

It is also necessary to determine which subject type the certificate represents:

- Individual user.
- Device.
- Service or workload.
- Organization or partner.
- Infrastructure component.

A workload's client certificate usually authenticates the workload, not the end user using that application.

## 4. From Certificate to Verified Principal

After the handshake, the application or enforcement component needs a stable identifier to use in policy. That identifier is commonly represented as a **principal**.

A principal is the entity the system uses to make access decisions. It may represent a user, workload, service, device, or another entity.

The mapping process must be controlled:

1. Identify the verified certificate and path.
2. Identify the accepted issuer or issuing domain.
3. Read the appropriate identifier from SAN or profile-defined attributes.
4. Check that the identifier belongs to an allowed namespace and subject type.
5. Map the identifier to a principal record in the identity management system or workload catalog.
6. Check that the principal is active and the relationship with the partner domain remains valid.
7. Bind the verified principal to the connection's or request's security context.

For example, a certificate has URI SAN:

```text
spiffe://partner.example/workload/reconciliation-agent
```

The receiver can map this identifier to an internal principal such as:

```text
principal_id: partner-b/reconciliation-agent
principal_type: workload
issuer_domain: partner.example
status: active
```

This is a conceptual illustration of a principal record, not mandatory syntax for a specific platform.

### Do Not Map Every Certificate of a CA to the Same Principal

A CA can issue thousands of certificates for many different services and subjects. If a system checks only the issuer and assigns all of them to the principal "trusted-partner," it loses distinction between workloads.

Map using an appropriate combination of attributes, such as approved issuer, SAN, profile, certificate type, and principal status. Do not rely on CN or display names if they are not verified and governed under stable rules.

### Do Not Turn Self-Asserted Attributes into Trusted Identities

HTTP headers, RPC metadata, or data fields sent by the client may contain usernames or roles. Those values do not become verified identities simply because they appear over an mTLS connection.

If a gateway forwards a verified identity to a backend, the backend must authenticate the gateway, protect the forwarding channel, and ensure external clients cannot set or overwrite identity fields themselves.

## 5. Authorization Must Evaluate Principal, Action, and Resource

Once the principal is identified, the system must evaluate the specific request. An authorization decision typically considers at least:

- **Subject / principal:** who or which workload is requesting?
- **Action:** what operation does it want to perform?
- **Resource:** which resource is affected?
- **Context:** under what conditions, at what time, and over which channel?
- **Policy:** which rules allow or deny that action?

Examples:

| Principal | Action | Resource | Illustrative Decision |
|---|---|---|---|
| Partner B reconciliation workload | Submit data | Reconciliation ingestion endpoint | Allow |
| Partner B reconciliation workload | Read customer records | Customer record store | Deny |
| Partner B reporting workload | Read summary reports | Granted reporting API | Allow |
| Partner B reporting workload | Modify trusted CAs | PKI configuration | Deny |
| Partner B test workload | Submit data | Production endpoint | Deny |

A valid certificate can only help the system identify the principal. The principal's permissions are determined by resource policy, not merely by the certificate having been signed by a trusted CA.

### Authorization Models

- **RBAC (Role-Based Access Control):** permissions attach to roles; principals are assigned roles via governance workflows.
- **ABAC (Attribute-Based Access Control):** decisions depend on attributes of principal, resource, action, and context.
- **ReBAC (Relationship-Based Access Control):** permissions depend on relationships between principal and resource, such as owner, member, or managing unit.

Models can be combined. For example, a workload must hold the "reconciliation-writer" role, belong to an approved partner domain, and only write to resources belonging to registered tenants.

Do not embed full business permissions inside certificates. Certificates have their own lifecycles and validity periods; access permissions can change much faster. Keep identity authentication and permission management in their appropriate layers.

## 6. One Handshake Can Serve Many Requests

The handshake authenticates the peer when the connection is established. Once the connection is open, multiple application requests may run over that same connection.

This is especially important for protocols supporting multiplexing, where multiple streams or requests share one TLS connection. Authenticating the connection does not mean every request has the same permissions or may access the same data.

For example:

- A workload may submit data to one endpoint but not read data from another endpoint.
- A service may be allowed to call a lookup method but not a delete method.
- A principal may access tenant A but not tenant B.
- An authenticated connection may persist after the principal's permissions have changed.

Therefore, authorization must be enforced at the request-processing boundary or an equivalent enforcement layer. Do not check permissions once when opening a socket and assume all subsequent operations are permitted.

### Per-Request Decision

A secure processing flow can include:

```mermaid
flowchart TD
    A[Establish mTLS] --> B[Verify certificate and proof of possession]
    B --> C{Peer valid?}
    C -- No --> X[Reject handshake]
    C -- Yes --> D[Map certificate to principal]
    D --> E[Receive request]
    E --> F[Determine action and resource]
    F --> G[Evaluate policy and context]
    G --> H{Permitted?}
    H -- Yes --> I[Execute action]
    H -- No --> J[Deny request and log]
```

A connection may be authenticated once, yet every request must still evaluate the corresponding principal, action, resource, and policy conditions.

## 7. Permissions Should Not Be Granted Solely from a CA or Certificate Group

Trusting a CA means accepting a scope of certificates issued by that CA under configured policy. It does not mean every subject issued by that CA has the same permissions.

Incorrect examples:

- "Certificates from a valid partner CA may call all partner APIs."
- "Any client certificate with EKU clientAuth may access production data."
- "A peer whose Subject contains an administrator name gets administrative privileges."
- "Certificates issued within the same organization get read access across all tenants."

A better design restricts trust anchors and profiles, then maps each verified identifier to a principal and grants least-privilege permissions.

Certificate attributes can participate in policy decisions, provided they are issued and verified under authoritative rules. Do not use self-asserted fields or fields uncontrolled by the CA to grant permissions.

## 8. Restricting Permissions by Tenant, Environment, and Action

An authenticated principal may need different permissions depending on tenant, environment, or action type. Authorization must prevent a valid identity from crossing data boundaries.

Example of a partner with three workloads:

| Workload | Environment | Granted Permissions |
|---|---|---|
| reconciliation-agent | Production | Submit reconciliation data to registered tenants |
| reporting-agent | Production | Read approved summary reports |
| test-agent | Test | Submit test data, no production access |

Required controls:

- Distinguish principals between test and production environments.
- Restrict resources by tenant or owning unit.
- Separate read, write, delete, approve, and admin permissions.
- Do not let a principal self-select a tenant and assume permission.
- Verify permissions on each resource, not just at a shared endpoint.
- Review permissions when a workload changes purpose or owner.

If a system uses one shared certificate across multiple workloads, fine-grained authorization becomes difficult and blast radius increases when a key is exposed. Consider per-workload identities and keys or appropriate trust boundaries.

## 9. Certificate Revocation and Permission Revocation Are Two Different Operations

A certificate can be revoked because a key is exposed or the identity is no longer valid. Yet access permissions may need to change even while the certificate remains valid.

| Event | Certificate Status | Permission Status | Required Action |
|---|---|---|---|
| Private key compromised | Need to revoke affected certificate | Block principal immediately | Revoke, rotate key, investigate, and invalidate sessions |
| Workload changes duty | May remain cryptographically valid | Old permissions no longer appropriate | Update policy and review principal |
| Partner ends cooperation | Certificate may still be unexpired | No longer permitted access | Block principal, revoke or disable credentials, and remove trust per plan |
| Employee changes role | Certificate may still be valid | Role and permissions change | Update identity and policy |
| Certificate expires | No longer valid by time | Should not continue accessing via that credential | Reject authentication and reissue per workflow |
| Resource changes owner | Certificate unchanged | Permissions on resource change | Update resource policy |

CRLs or OCSP provide certificate status. They do not automatically update roles or business permissions inside an application. Conversely, deleting permissions in an application does not automatically revoke the certificate at the CA.

During an incident, both actions may be needed: block the principal immediately at the authorization layer and request the CA to revoke the certificate. This reduces dependence on CRL/OCSP update cycles.

## 10. Long-Lived Connections, Session Resumption, and Permission Changes

An mTLS connection can outlive the period during which a principal's permission policy remains valid. A certificate may be verified when the connection opens, after which the account is locked or the workload's permissions are revoked.

Systems must decide:

- Is authorization checked on every request or cached?
- How long is the authorization cache TTL?
- When a principal is disabled, how do active connections learn about it?
- Should connections be closed or sessions invalidated?
- How long can session resumption continue relying on a previously verified identity?
- When a certificate is revoked, how does the system update status and invalidate sessions?

For sensitive resources, have mechanisms to refresh or evaluate sufficiently fresh permissions. Do not preserve an "allowed" decision indefinitely merely because the initial handshake succeeded.

### Authorization Caching

Caching can improve performance, but must be keyed by the right principal, action, resource, and policy version. Caching solely by principal can cause the system to inadvertently apply a decision for one resource to another resource.

Required elements:

- Short cache TTL or TTL commensurate with risk.
- Invalidation mechanisms when permissions or principal status change.
- Policy versions or update timestamps.
- Deterministic behavior when permission data cannot be refreshed.
- Decision logs for critical operations.

## 11. Proxies and TLS Termination: Who Is Actually Authenticated?

In architectures with reverse proxies, API gateways, load balancers, or service meshes, determine which component actually terminates TLS.

If a client connects via mTLS to a gateway, the gateway is the party directly verifying the client certificate. The backend does not automatically see the original handshake proof if the gateway terminates TLS and opens a new connection.

Two common patterns exist:

### Gateway Enforces Authorization

The gateway verifies the certificate, maps the principal, evaluates policy, and forwards only permitted requests to the backend. The backend may still perform supplementary checks for sensitive resources or operations.

### Gateway Forwards Verified Identity

The gateway verifies the peer and passes the principal or assertion to the backend over a protected channel. The backend trusts that information only if:

- The backend connection authenticates the gateway.
- Headers or metadata sent by external clients have been stripped or overwritten.
- The gateway forwards the principal only after full verification.
- Forwarded information has integrity protection and bounded scope.
- The backend clearly knows the assurance level and context the gateway verified.

If a backend accepts a header like `X-Client-Identity` from any source without authenticating the gateway, an attacker can spoof an identity. Headers do not replace mTLS proof.

### Hop-by-Hop mTLS

A gateway may establish separate mTLS with the backend. On that connection, the backend authenticates the gateway as the direct peer. This protects the channel and authenticates the gateway, yet does not automatically prove the original client's identity. If preserving original client identity is needed, an authenticated and explicitly authorized identity-forwarding mechanism is required.

## 12. Delegation and End-User Identity

A workload may call a service on behalf of a user. In that case, distinguish:

- **Workload identity:** which service or process is opening the connection.
- **End-user identity:** which end user initiated the action.
- **Delegation context:** within what scope the workload is permitted to act on behalf of the user.

mTLS generally authenticates the workload peer. It does not automatically prove the end user. If the business logic needs user identity, the system must use a separate authentication mechanism or token/assertion with verified issuer, audience, expiration, signature, and permissions.

For example, an API gateway authenticates workload A via mTLS while receiving user U's token. The backend service must verify the token or trust an assertion issued by the gateway under a security contract. Decisions can evaluate workload A, user U, action, and resource. Workload A's certificate must never be treated as proof that user U authenticated.

Delegation must bound:

- Who is permitted to act on behalf of whom?
- Which actions are delegated?
- Which resources or tenants are in scope?
- What is the delegation lifetime?
- Is onward delegation allowed?
- How is delegation revoked or restricted when a user or workload is disabled?

## 13. Policy Enforcement Point and Policy Decision Point Model

In authorization architectures, one can separate:

- **Policy Enforcement Point (PEP):** component that blocks or allows a request to proceed based on the decision.
- **Policy Decision Point (PDP):** component that evaluates policy and returns the outcome.
- **Policy Information Point (PIP):** supplies attributes or contextual data.
- **Policy Administration Point (PAP):** where policies are administered and modified.

These components may live inside one application or be separated into distinct services. Regardless of layout, clearly define who authenticates peers, who constructs principals, who makes decisions, and who enforces them.

Reference flow:

```text
mTLS handshake
     |
     v
Verify peer certificate
     |
     v
Verified principal
     |
     v
Request: action + resource + context
     |
     v
PEP ----> PDP ----> PIP / policy data
 |             |
 |             v
 |       Allow / Deny
 v
Enforce or reject
```

Do not let a component lacking sufficient information or authority guess decisions. If the PDP is unavailable, the PEP must have an explicit fallback policy. For sensitive operations, the safe default is generally deny when permissions cannot be determined; availability exceptions must be approved and bounded.

## 14. Logging and Traceability

For investigation and auditing, log authentication outcomes and authorization outcomes separately.

A useful event may include:

- Timestamp and request/trace ID.
- Verified peer or principal identity.
- Issuer or trust domain used.
- Necessary certificate identifier or public fingerprint.
- Authentication outcome and failure reason if any.
- Requested action and resource.
- Relevant tenant or data scope.
- Authorization decision and policy version.
- PEP/PDP or enforcing component.
- Final processing outcome.

Never log private keys, passwords, secret tokens, or sensitive authentication data. If events must link to certificates, use public identifiers or reference IDs compliant with policy.

Logs should help distinguish these cases:

- Handshake failed due to invalid certificate.
- Handshake succeeded, but principal failed to map.
- Valid principal, but denied by policy.
- Permitted by policy, but operation failed due to business or system error.

Logging only "mTLS failed" or "access denied" makes investigations difficult to tell whether the error lay in trust, identity mapping, or authorization.

## 15. End-to-End Example: Partner Workload Calling an API

Suppose Domain A provides an API receiving reconciliation data. Domain B has two workloads: one submitting data and one reading reports.

**Step 1 — Connection Authentication**

B's data-submission workload opens mTLS to A and presents a client certificate. A verifies the path, status, client authentication purpose, SAN, and proof of key control. If valid, A determines the principal:

```text
partner-b/reconciliation-writer
```

**Step 2 — Request Identification**

The request asks for:

```text
action: reconciliation.submit
resource: tenant-42/reconciliation-batch
environment: production
```

**Step 3 — Policy Evaluation**

A checks whether the principal is permitted to submit data for tenant 42 in production. If the principal is only permitted to submit for tenant 17, the request is denied even though the handshake is completely valid.

**Step 4 — Logging**

A logs the principal, action, resource, policy version, and decision. Logs contain no workload private keys or secrets.

**Step 5 — Permission Change**

If the partner ends the contract, A can disable the principal immediately in the authorization store, block new requests, and ask B to revoke the certificate. Blocking permissions need not wait for certificate expiration or the next CRL fetch.

This example illustrates that mTLS verifies the workload; policy decides what the workload is allowed to do.

## 16. Common Design Mistakes

| Mistake | Risk | Control |
|---|---|---|
| Treating a successful handshake as granted authorization | Peer can access any resource | Evaluate authorization by action and resource |
| Granting the same permissions to all certificates from a CA | Overly broad permissions and hard to revoke per subject | Map SAN/profile to separate principals |
| Using workload certificates to infer end users | Misattribution and bypassing user authentication | Verify user identity or delegation separately |
| Checking permissions only at connection open | Old permissions remain active on long-lived connections | Check per request or use time-bounded cache |
| Using CN or self-asserted headers as principal | Identity spoofing possible | Use verified identifiers and trusted forwarding channels |
| Trusting a CA without restricting namespace/profile | Accepting out-of-purpose certificates | Restrict CA, EKU, SAN, and policy |
| Ignoring tenant/resource in policy | Cross-tenant data leakage | Check permissions on every resource |
| Allowing proxies to forward identity headers uncontrolled | Clients can impersonate others | Strip external headers, authenticate proxy, and protect assertions |
| Not disabling principals when partners offboard | Unexpired certificates continue working | Offboard, block permissions, and revoke credentials |
| Not logging authn and authz separately | Hard to diagnose denial causes | Log each stage with correlation IDs |
| Allowing by default when PDP fails | Policy bypass during system outages | Define fail-safe defaults and bound exceptions |

## 17. Authentication and Authorization Testing Matrix

Testing must demonstrate that authentication and authorization are two independent steps while verifying the boundary between them.

| Scenario | Handshake Result | Expected Authorization Outcome |
|---|---|---|
| Valid certificate, authorized principal | Succeeds | Allow action within scope |
| Untrusted certificate | Fails | Never create a request with a verified principal |
| No client certificate presented when mTLS is mandatory | Fails | Disallow access to mTLS-requiring functions |
| Valid certificate, out-of-namespace SAN | Identity verification fails | Never create a trusted principal |
| Valid certificate, non-existent or disabled principal | TLS may verify cryptographically, mapping/policy denies | Deny |
| Valid principal, lacks permission for action | Succeeds | Deny action |
| Principal has read permission, requests delete | Succeeds | Deny due to unauthorized action |
| Principal has permission on tenant A, requests tenant B | Succeeds | Deny due to wrong resource scope |
| Test-environment principal calls production | Succeeds if certificate is trusted for connection | Deny by environment |
| Revoked certificate | Fails per status policy | Disallow access |
| Unexpired certificate, offboarded partner | Handshake may remain valid if trust not yet removed | Block principal and remediate trust/credentials |
| Permissions change while connection is open | Initial handshake succeeded | Requests after change must follow new policy |
| PDP unavailable | Handshake may succeed | PEP enforces fail-safe policy, never auto-allows |
| Proxy forwards verified principal | Backend authenticates gateway and metadata | Accept principals only from trusted sources |
| Client sends header spoofing principal | Client handshake does not prove that header | Header stripped or ignored |
| Session resumed | May rely on prior auth state per TLS | Still enforce session policy and current permissions |

### Negative Testing Is Mandatory

Do not test only cases with valid certificates and permitted requests. Include cases with valid certificates where requests are denied. This proves the system does not confuse authentication with authorization.

Also test handshake-failure cases to ensure the application never continues processing requests using a default identity or a peer-asserted header.

## 18. Design and Operations Checklist

Before deploying mTLS to production, confirm:

1. mTLS is genuinely mandatory on listeners and peers are required to present certificates when needed.
2. Trust anchors, path validation, certificate purpose, and peer identity are fully checked.
3. Proof of private key control is verified during the handshake.
4. Certificate identity maps to a stable principal with clear provenance and namespace.
5. A single issuer is never used to grant identical permissions to all certificates.
6. Authorization evaluates principal, action, resource, and context.
7. Permissions are bounded by tenant, environment, and purpose.
8. Long-lived connections and session resumption do not retain authorization decisions indefinitely.
9. Certificate revocation and permission disabling are handled as related but separate operations.
10. Proxies or TLS terminators have clear verification and identity-forwarding responsibilities.
11. End-user identity and delegation are verified separately when business logic requires.
12. PEP/PDP have deterministic behavior when the policy service is unavailable.
13. Logs distinguish authentication, principal mapping, and authorization decisions.
14. Tests include cases where handshake succeeds but authorization fails.
15. Processes exist for permission changes, offboarding, revocation, and periodic reviews.

## Conclusion

mTLS verifies the peer during the handshake using certificates, trust paths, and proof of private key control. The outcome is a peer identity verified within trust policy scope. It does not automatically grant access to resources.

Post-handshake, the system must map the certificate to a stable principal, then evaluate each action on each resource according to policy and context. Permissions can change while a connection remains open; therefore, authorization must be checked or refreshed at an appropriate interval. Separating authentication, identity mapping, authorization, and enforcement makes mTLS a trustworthy foundation for peer authentication without turning a valid certificate into unrestricted access.
