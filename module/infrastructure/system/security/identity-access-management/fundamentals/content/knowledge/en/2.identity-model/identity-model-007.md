# External identity

## Lesson objectives

A collaboration application may allow employees, customers, and partners to sign in using different identity systems. The application needs to know which identities originate externally, to what extent that source is trusted, and what permissions the identity maps to inside the application.

In the IAM identity model, an **external identity** is an identity established or managed by a source outside the identity management boundary under consideration. To use that identity, the receiving system must verify appropriate evidence and apply its own policies.

After this lesson, you can:

- Distinguish an external identity from an external user of an organization.
- Describe the relationship between an identity source, an external identity link, and an internal principal.
- Explain why signing in via an IdP does not automatically grant tenant or resource access.
- Design provisioning, linking, revocation, and auditing for external identities.
- Recognize risks when trusting emails, groups, roles, or status from the wrong source.

## 1. "External" relative to which system?

External identity is a relative concept. For a business application, an identity managed in the company's central identity system can be external to the application, even though the user is an internal employee. For that central identity platform, employee accounts may fall directly within its management scope.

Therefore, when designing, you must clarify whether you are examining the boundary of the **application**, the **tenant**, the **organization**, or the **identity platform**. In this lesson, the primary perspective is an application receiving identities from another identity provider.

| Situation | Is the user outside the organization? | Can the authenticated identity be outside the application? |
|---|---|---|
| Employee signs in to app via company IdP | No | Yes, the app relies on the IdP rather than managing passwords itself |
| Contractor signs in via partner's IdP | Yes | Yes |
| Customer uses an account from a social login provider | Yes | Yes |
| Partner uses a local account created by the application | Yes | Not necessarily; credentials may be managed by the application itself |

**External user** describes the user's relationship with the organization. **External identity** describes the source or management boundary of the identity. The two concepts often appear together, yet are not identical.

A guest record or local account may still exist to represent an external user. That does not mean the application must manage that person's password. The local record may store only the principal, status, and permissions, while delegating authentication to an external IdP.

## 2. Components in the model

An **Identity Provider (IdP)** is the party providing identity information and authentication results under an agreed mechanism. A **Relying Party (RP)**, in the OIDC context, is the application relying on those results. Other protocols use corresponding component names, such as Service Provider in SAML.

The **internal principal** is the subject representation the application uses to manage status, permissions, and relationships with resources. An **external identity link** is the relationship between an identity verified at an external source and that principal.

```text
External identity source
  -> Verified external identity
  -> Link to internal principal
  -> Tenant membership and application permissions
  -> Resource access decision
```

All of these layers should not be collapsed into a single email field. One principal can have multiple validly linked login identities. Conversely, a login identity must not be arbitrarily repointed to another principal just because a user edited profile details.

### Which part do federation and SSO solve?

**Identity federation** establishes how systems exchange and accept identity information across a trust relationship. **SSO** is the experience enabling a single sign-in to reach multiple applications within an appropriate scope.

Federation can support SSO, yet does not automatically decide account provisioning, tenant membership, or business permissions. Someone with an active session at the IdP can still be denied by the application because they were not invited, their contract expired, or their local account is locked.

## 3. Identifying external identities accurately

Display names, emails, and group names can change or collide across systems. They are not globally unique keys for every identity.

With OIDC, applications use the verified `issuer` and `sub` pair to identify the subject per protocol:

```text
(verified_issuer, verified_sub) -> local_principal_id

(Issuer A, u-123) -> principal-801
(Issuer B, u-123) -> principal-916
```

The same value `sub=u-123` with different issuers can be two different subjects. Some OIDC configurations also generate different subjects for different applications or application groups; relationships between accounts should not be inferred merely from string matching.

If using SAML or another mechanism, you must choose an identifier matching the semantics and stability provided by the protocol, configuration, and IdP. Do not assume a transient identifier is a long-term linking key, or mechanically apply OIDC's structure to every protocol.

### Illustrative data model for OIDC

```text
Principal
  principal_id
  principal_type
  status

ExternalIdentity
  issuer
  subject
  principal_id
  status
  linked_at
  UNIQUE(issuer, subject)

TenantMembership
  principal_id
  tenant_id
  status
  valid_until

RoleAssignment
  principal_id
  role_id
  resource_scope
  valid_until
```

This is a conceptual model for an application using shared principals and OIDC links, not a mandatory schema for every product. Trusted provider configuration must be managed separately; an `issuer` record in a table does not by itself make that source trustworthy.

Constraints must ensure an issuer–subject pair is not arbitrarily bound to multiple principals simultaneously in this model. Linking, unlinking, or changing the target principal must pass through a controlled, audited process.

Separating `ExternalIdentity`, `TenantMembership`, and `RoleAssignment` clarifies that being able to sign in does not mean having access to every tenant or holding every role.

## 4. Trust relationships must have scope

An application does not simply "trust an IdP" in an all-encompassing sense. It accepts a specific source to make certain statements under specific conditions.

Configuring this relationship must answer:

- Which issuers are accepted and using which protocol?
- Which application or API were the responses or tokens created for?
- From which configuration or workflow are trusted keys and metadata obtained?
- Which attributes are accepted, and at what assurance level?
- To what extent can the external source influence internal permissions?
- Are there restrictions by organization, tenant, account type, or authentication context?

For example, an application may trust a partner's IdP to confirm a user controls a partner account. That does not by itself prove the user has a currently valid contract with the company operating the application, nor does it grant that IdP authority to designate platform-wide administrators.

| Fact | Authoritative source in an illustrative design | Usage |
|---|---|---|
| Authenticated subject | Configured and properly verified IdP | Map external identity |
| Display name | IdP or user profile, per policy | Display; do not use directly to grant permissions |
| Tenant membership | Application's authorization store or invitation workflow | Restrict access scope |
| Active contract | Contract management system or authorized sponsor | Decide whether to continue allowing access |
| Document approval role | Application authorization policy | Evaluate business actions |
| Authentication level | IdP and agreement on credential semantics | Evaluate whether step-up authentication is required |

Another design might delegate membership management to an external source, provided clear rules exist. What matters is knowing who may assert which facts and avoiding expanding trust beyond intent.

## 5. Sign-in and access flow

The diagram below describes conceptual responsibilities; it does not replace the exchange specification of a specific OAuth/OIDC or SAML flow.

```mermaid
flowchart TD
    A[User requests sign-in] --> B[Select configured identity connection]
    B --> C[IdP performs authentication]
    C --> D[Application verifies response per protocol]
    D --> E{Source and evidence valid?}
    E -->|No| F[Deny sign-in]
    E -->|Yes| G[Look up external identity link]
    G --> H[Apply provisioning policy and status]
    H --> I[Establish local principal and session]
    I --> J[Check tenant and resource permissions]
    J --> K[Allow or deny operation]
```

### Verify before mapping

The application must verify the response according to the protocol and flow in use. For signed tokens, decoding the payload to read `iss`, `sub`, or `email` does not replace verifying the signature, issuer, audience, validity, and required transaction bindings.

Applications should use an appropriate protocol library and accepted issuer configurations. Do not dynamically download keys from an arbitrary URL pointed to by an unverified token and treat them as trusted keys.

With OIDC, the ID token serves the client application processing the authentication result. Do not default to using the ID token in place of an access token to call APIs. An API receiving an access token must validate the token in its own context and then evaluate resource permissions.

### Even after mapping, status must be checked

An external identity may be valid while the local principal is disabled, the link is revoked, or membership has expired. These statuses must be enforced before allowing access according to policy.

Local sessions also need appropriate lifetimes, protection mechanisms, and re-authentication conditions. Do not assume the session at the IdP and the session at the application always share the same lifecycle.

## 6. Provisioning external identities: invite, pre-create, and JIT

There are several ways to create local representations for external identities. The choice depends on product openness and tenant governance.

| Provisioning method | How it works | What to control |
|---|---|---|
| Pre-creation | Accounts or memberships are prepared before sign-in | Bind the right external identity and handle unused accounts |
| Invitation | Authorized party invites a person into a tenant or resource | Recipient actually accepts using an allowed identity; invitation has scope and expiration |
| JIT — just-in-time | Create principal or link at the first accepted sign-in | Creation eligibility, target tenant, default permissions, and trusted facts |
| Provisioning sync | Authoritative source pushes changes, possibly via SCIM | Data mapping, error handling, status updates, and revocation |

JIT does not mean "anyone with a valid token can enter every tenant." The system must specify who is eligible to register or join. An open platform might allow creating personal accounts while still requiring a dedicated invitation to join an enterprise tenant.

Nor may an invitation turn into permanent login rights merely from knowing an email address. You must define how recipients are verified, bind invitations to the invited tenant and role, handle expired or revoked invitations, and avoid mistakenly merging into an existing principal.

In provisioning synchronization, an IdP or directory supplying account data is not necessarily the authentication source at the same time. **Provisioning**, **authentication**, and **authorization** are responsibilities that can be coordinated yet must be modeled separately.

## 7. Account linking and changing login sources

A person might want to use both a corporate IdP and another login source for the same account. Linking multiple external identities to one principal brings convenience, yet also adds access paths to all permissions held by that principal.

### Do not auto-link by email alone

Emails can change, be reassigned, or be confirmed by an external source through a process that does not match the trust level required by the application. Even the `email_verified` attribute must be interpreted in the provider's context; it does not by itself prove an employment relationship or authority to represent an organization.

If a system automatically merges a new identity into a high-privilege account merely because emails match, a mistake at the source or in the linking process can become an account takeover.

### A linking process must prove control

Typically, the system must verify control of both the current account and the external identity to be added, with appropriate authentication level and freshness. The linking flow must be bound to the exact session, principal, and transaction, preventing someone else from swapping the target identity.

If an organization uses an administrative or identity-migration workflow instead of user self-linking, that workflow must rely on authoritative facts, conflict checks, and policy-based approvals. Do not guess mappings from display names.

Unlinking must consider remaining login methods to avoid accidentally locking out the account. Account recovery or adding alternative login methods must also meet appropriate assurance levels; do not create a weak recovery path that nullifies MFA or enterprise policies.

## 8. End-to-end example: external specialist accessing documents

A collaboration platform serves two tenants:

- Hải An Company uses tenant A.
- Bình Minh Company uses tenant B.
- Linh is a specialist from partner Sao Bắc, authenticating via Sao Bắc's IdP.
- Tenant A's owner invites Linh to read project P-24 for the duration of a contract.
- Linh is not granted membership in tenant B.

After OIDC verification, the application holds these illustrative relationships:

```text
External identity:
  issuer = approved Sao Bắc IdP
  subject = partner-user-72

Mapping:
  (issuer, subject) -> principal-501

Local permissions:
  principal-501 is an active member of tenant A
  permitted to read documents belonging to project P-24
  has no tenant admin permissions
```

When Linh requests to read document D-24, the API must check:

1. Is the presented credential or session valid for this context?
2. Which principal-501 does it map to, and is that principal active?
3. Is the principal's membership in tenant A still valid?
4. Does document D-24 belong to tenant A and project P-24?
5. Does policy permit the read action, and are there any additional conditions?

Suppose Sao Bắc's IdP sends the group `manager`. The application does not automatically turn that group into tenant A administrative privileges. If group mapping is needed, only rules configured with an appropriate scope may be applied.

If Linh changes the URL path to read a tenant B document, a valid external identity is still insufficient. The API must deny because there is no corresponding access scope. When the contract expires, the related membership or permissions must be revoked as designed even if Linh's account at Sao Bắc remains active.

MFA at the IdP can satisfy the platform's authentication requirement if the information and assurance level are accepted. It does not automatically expand read permissions to other projects.

## 9. Cross-system lifecycle and revocation

External identity creates dependencies across multiple state-managing systems. You must define which party is responsible for each change:

- The external IdP manages credentials, MFA factors, and source account status within its scope.
- The application manages principals, sessions, links, and permissions it grants.
- The tenant owner or sponsor manages collaboration needs and permission durations.
- The provisioning system propagates changes across parties when deployed.

Disabling an account at the IdP does not guarantee local sessions or already issued access tokens become invalid instantaneously. Signing out of one application does not automatically sign out of the entire ecosystem either.

The design must specify session and token lifetimes, online status check capabilities, revocation events, cache updates, or federated sign-out mechanisms where supported. Actual revocation effectiveness depends on the entire processing chain, not only where an administrator toggles a status.

### Two different revocation situations

| Situation | Handling direction to consider |
|---|---|
| A person's contract ends while the IdP remains trusted | Revoke that person's memberships, permissions, and related sessions within the required scope |
| An IdP connection is misconfigured or no longer trusted | Stop accepting the connection per policy, identify affected principals and sessions, and remediate established access |

Orphaned accounts, unused invitations, expired permissions, and links lacking a business owner must be reviewed. For privileged access, scope and duration should be restricted, appropriate authentication or approval requirements enforced, and full trails recorded.

## 10. External identity for workloads

External identities can also belong to workloads. For example, a pipeline running on an external CI/CD platform needs deployment permissions into an organization's environment.

In a workload federation design, the receiving system verifies an assertion from an approved source and maps verified attributes to an internal workload identity. Constraints can include repository, environment, and execution context depending on platform and policy.

Accepting the right issuer yet allowing every workload from that issuer to receive production permissions can still be overly broad provisioning. A service name or environment self-submitted in a body does not replace verifiable evidence.

A workload needs a principal or corresponding representation, owner, permission scope, credential lifetime, and dedicated revocation mechanism. Pipeline permissions should not default to the personal permissions of the person who triggered it. If acting on behalf of a user, the delegation relationship must be checked and recorded separately.

## 11. Auditing and common mistakes

To track external access, audit records may need the internal principal, verified identity source and subject, tenant, action, resource, decision outcome, and correlation ID. Account-linking events, login-source changes, membership changes, and permission revocations also require appropriate trails.

Do not log raw tokens, passwords, OTPs, or session cookies. Identifying and activity data also require appropriate access permissions, retention periods, and integrity protection.

| Design mistake | Consequence | How to fix the model |
|---|---|---|
| Using email as the sole external identity key | Mis-merging or losing links when email changes | Use scoped stable identifiers and explicit linking workflows |
| Receiving a valid token and creating default admin rights | External source indirectly grants overly broad permissions | Apply provisioning policies and least privilege |
| Trusting every group or role sent by the IdP | Crossing authority boundaries | Restrict attribute mapping by source and scope |
| JIT auto-adding users to tenants from client data | Outsiders can join the wrong organization | Verify join conditions and target tenant |
| Locking only the source account, ignoring local sessions | Access can continue until sessions or tokens expire | Design revocation and verify cross-system latency |
| Using the same service name to receive production rights | Confusing environments or workloads | Bind evidence to approved workload and environment |
| Adding weak recovery methods for federated accounts | Bypassing the primary login mechanism's assurance | Manage recovery and fallback methods at the required assurance level |

When evaluating an external identity, trace the chain: whom the external source confirms, what evidence the application verifies, which principal the identity maps to, and what permissions that principal holds at access time. Keeping each link distinct enables using external identities while still governing tenants, lifecycle, and the principle of least privilege.
