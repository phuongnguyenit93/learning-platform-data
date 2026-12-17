# Separate Policies for Guest Users and Organizational Accounts

In multi-tenant OAuth 2.0 and OpenID Connect (OIDC) systems, an application can serve multiple organizations, individual users, and external collaborators. These groups have different trust relationships, account lifecycles, and access rights. **Guest users** typically belong to another organization yet are invited into a resource tenant; **organizational accounts (member/workforce accounts)** belong to the organization managing the tenant; and **personal accounts (consumer accounts)** may sign in without representing an organization. Service/workload identities are a separate type of principal, not human users.

Permissions cannot be inferred merely from a successful user login or a valid access token. The resource server must determine the issuer, subject, active tenant, membership type, client, audience, scopes, and object-level permissions. A guest may be allowed to read a shared workspace or project while being barred from HR records, administrative settings, or other tenants' data. Likewise, a member does not implicitly hold administrative rights over every resource in the organization.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, multi-tenant policies must combine OIDC authentication, OAuth authorization, membership management, and data boundaries. OAuth/OIDC does not define one universal tenant model for every product; claims such as `tenant_id`, `tid`, `roles`, or `groups` depend on the issuer/profile. This lesson applies to web, mobile, and services, independent of Java, Spring, or Spring Security.

## 1. Distinguishing Principal Types

Before designing policies, classify principals accurately. Labels such as "guest", "member", and "consumer" describe relationships to an organization or tenant; they are not an assurance level guaranteed by OAuth/OIDC.

| Principal Type | Relationship to Tenant | Example | Default Principle |
| --- | --- | --- | --- |
| Member / workforce account | Account managed directly by the organization within the tenant. | Employees, internal administrators. | Permissions based on membership, roles, groups, employment status, and organizational policy. |
| Guest / external collaborator | Identity originating externally but invited or granted membership into the resource tenant. | Contractors, partners, customers in shared workspaces. | Permissions bounded by invitation, purpose, expiration, and shared resources. |
| Consumer / personal account | Individual user, not necessarily belonging to an organization. | Customers signing in with personal accounts. | Access only personal data and explicitly granted resources; never inherit workforce permissions implicitly. |
| Workload / service identity | Identity of an application or service, not a human. | Background workers, API services, automation. | Use least-privilege application permissions and service-to-service policies; never impersonate guests/members. |

One person can be a member of tenant A, a guest of tenant B, and simultaneously own a separate consumer account. The system must model these relationships per tenant rather than attaching a global label to an email or username.

### Guest Accounts Are Not Necessarily Weaker at Authentication

A guest may authenticate via their home organization's identity provider (IdP), a personal account, or a federated method accepted by the tenant. Authentication strength may be strong or weak depending on the IdP and policy. Guests must have permissions constrained by their relationship to the resource tenant, yet you should not assume every guest has weaker authentication than a member.

Conversely, a guest using an enterprise IdP or MFA does not automatically receive member permissions. Authentication proves an identity under an issuer; membership and authorization determine what that identity may do within the tenant.

## 2. Home Tenant vs. Resource Tenant

In B2B models, distinguish between:

- **Home tenant:** the organization or identity domain managing the user's root identity.
- **Resource tenant:** the organization owning the application, API, or data the user wants to access.

For example, an employee of partner `partner.example` is invited into a workspace of `company.example`. The root identity is managed by the partner's home tenant, while workspace read permissions are granted within the company's resource tenant.

```mermaid
flowchart LR
    U[Partner user] --> H[Partner home tenant / IdP]
    H -->|Authentication and federation| R[Company resource tenant]
    R --> M[Guest membership and policy]
    M --> A[Application / Resource Server]
    A --> D[Shared workspace]
```

The resource tenant must verify that the issuer and subject are accepted, that the user has been invited or holds valid membership, and that granted permissions apply strictly within the resource tenant. Never treat the fact that a home tenant authenticated the user as proof that they may access all data in the resource tenant.

Some platforms create an internal guest principal/object inside the resource tenant to map to the external identity. In that case, explicitly store the link between the root identity `(iss, sub)` and the guest principal in the target tenant. Never use email as the sole linking key.

## 3. Issuer and Subject Must Be Properly Bound

In OIDC, `sub` is a subject identifier scoped to the issuer. Two different issuers can emit the same `sub` value for two different people. Therefore, the identity key should be based on the `(iss, sub)` pair per trusted issuer, not solely on `sub`, email, display name, or username.

Example:

```json
{
  "iss": "https://idp.partner.example",
  "sub": "00u-18492",
  "aud": "collaboration-client",
  "exp": 1796385600
}
```

This is an identity asserted by issuer `https://idp.partner.example`. The resource tenant must maintain a dedicated membership record, for example:

```text
resource_tenant: company-01
external_identity:
  issuer: https://idp.partner.example
  subject: 00u-18492
membership_type: guest
status: active
```

If the same email is authenticated by another issuer, do not automatically merge the two identity records. Emails can change, be reused, or be unverified; even verified emails do not replace an account linking workflow with proper evidence and consent.

### Pairwise Subjects and Account Linking

OIDC can use pairwise subject identifiers so an RP receives different `sub` values per sector/client. Therefore, never assume a person shares the same `sub` across all applications. If you need to link the same person across multiple clients or tenants, use an issuer-supported identity linking mechanism or a separate verification workflow with auditing and account takeover controls.

Never infer that two accounts belong to the same person solely because they share an email, name, or phone number. When linking accounts, verify control over both accounts per policy, handle conflicts, and allow unlinking when needed.

## 4. Tenant Discovery and Selecting the Right Authentication Destination

An application serving multiple organizations may need to determine the IdP or tenant before redirecting users to an authorization endpoint. Common approaches include asking the user for an email/organization name, choosing a workspace, or using a domain hint to suggest a home realm.

These values are purely routing signals. They are not authentication proof and must not be used to self-grant permissions. For example, domain `partner.example` may suggest the partner's IdP, yet the server must still verify that the returned issuer is in the trusted list and permitted for that client/tenant.

Safe practices:

- Use an onboarded, governed list of issuers/tenants.
- Bind the authorization transaction to the expected issuer, client ID, redirect URI, `state`, and PKCE verifier.
- Verify `iss` in the response/token against the transaction's issuer; never select the issuer from an unverified token.
- Fetch discovery metadata/JWKS only from trusted or administrator-approved endpoints.
- Never allow query parameters such as `tenant`, `domain_hint`, or `idp` to alter trust configurations.
- When tenant/issuer cannot be determined, prompt the user to re-select or deny; never fall back to an arbitrary issuer.

If a client supports multiple issuers, prevent authorization server mix-up: each transaction stores the expected issuer and exchanges the authorization code only at that issuer's token endpoint.

## 5. Distinct Policies for Members and Guests

Policies should differentiate permissions by membership type, access purpose, and resource. A baseline matrix:

| Action/Resource | Member | Guest | Notes |
| --- | --- | --- | --- |
| Own personal profile | Allowed per account policy. | Allowed within guest profile scope. | Do not allow editing organization-managed attributes unless delegated. |
| Shared workspaces | Per role and membership. | Only within invited workspaces/groups. | Guests do not gain read access to the entire tenant merely by signing in. |
| Internal directory | Per organizational policy. | Restricted by default or limited to necessary info. | Avoid exposing emails, org charts, and HR details. |
| Financial/HR reports | Per role and object policy. | Denied by default unless explicitly granted. | Sensitive data requires separate approval. |
| Member/role management | Only granted admin roles. | Denied by default. | Guests cannot invite or escalate privileges for others. |
| Tenant & security settings | Appropriate admin role. | Denied by default. | Administrative privileges are never inferred from an external IdP. |
| Service-to-service APIs | Use workload identity and application permissions. | Not applicable. | Never use a guest user as a service identity. |

This is a baseline, not a rigid rule for every product. A partner might intentionally be granted administrative permissions over a specific workspace, but that privilege must be explicitly assigned and scoped to the exact object/tenant.

### Avoid Using One Generic "External" Role for All Guests

Guests may be IT contractors, auditors, customers, vendors, or project collaborators. These roles have distinct purposes and access levels. Use task-specific roles/relationships, such as `project-reviewer`, `support-contact`, or `workspace-editor`, combined with resource-level policies. Avoid granting a broad `external-user` role to every outsider.

## 6. Membership and Invitation Lifecycle

Guest access typically starts with an invitation or an approved onboarding workflow. Invitations must bind to the resource tenant, inviter, invitee, purpose, group/resources, expiration, and status.

A typical lifecycle:

1. A tenant member requests inviting a collaborator and specifies the access purpose.
2. Policy verifies that the inviter has permission to invite guests and that the resource permits external sharing.
3. The system sends an invitation to the specified address/identity using a random, single-use, time-limited invitation token.
4. The recipient authenticates at an accepted IdP and proves control over the invited identity.
5. The resource tenant binds the verified identity to the guest membership; if identities mismatch, do not auto-redeem the invitation.
6. An authorized approver signs off on the role/resources if required by policy.
7. Membership activates with specific permissions and expiration.
8. Upon expiration or end of purpose, membership is revoked; related sessions, grants, and tokens are handled per policy.

Never treat receiving an email or knowing an invitation URL as sufficient proof that the user is the intended invitee. Invitation links must have high entropy, short lifetimes, single-use enforcement, and carry no long-lived privileges. If an email is forwarded, another person must not gain permissions merely by opening the link.

## 7. Consent and Tenant-Scoped Application Permissions

OAuth distinguishes delegated permissions (acting on behalf of a user) from application permissions (used by an app under its own identity). In enterprise environments, a tenant administrator may need to approve application permissions affecting multiple users or organizational data.

| Permission Type | Authorizing Party | Example | Control |
| --- | --- | --- | --- |
| Delegated permission | User, sometimes requiring admin consent per policy. | App reads the signed-in user's calendar. | Scopes and consent bound to user/client/tenant; resource server still enforces object permissions. |
| Application permission | Administrator or tenant governance workflow grants to the app. | Service reads data on a background schedule. | Broad permissions require approval, an owner, resource limits, and auditing. |
| Guest delegated access | Guest consents or granted per organizational policy. | Read a shared workspace. | Guest may access only invited and policy-permitted resources. |

Admin consent does not mean the application can access all data without limits. The resource server must enforce scopes, roles, tenant, object-level authorization, and business rules. Mechanisms to review, revoke consent, and assess impact when apps change scopes are also needed.

Never use `prompt=consent` to coerce users into approving unnecessary permissions. Consent screens must clearly display the application, publisher, resources, and permissions. Sensitive permissions should explain their purpose and be requested only when the feature genuinely needs them.

## 8. Claims in Tokens and Tenant Context

Access tokens may contain claims enabling the resource server to identify the subject, client, audience, scopes, tenant, or roles. However, OAuth/OIDC core does not standardize a universal tenant claim across all issuers. Some platforms use `tid`, while others use `tenant_id`, `org_id`, group/role claims, or custom mechanisms.

Illustrative example:

```json
{
  "iss": "https://identity.example.com/tenant/company-01",
  "sub": "guest-7391",
  "aud": "https://workspace.api.example",
  "scope": "workspace.read",
  "tenant_id": "company-01",
  "membership_type": "guest",
  "exp": 1796385600
}
```

The `tenant_id` and `membership_type` claims in this example are custom to the illustrative profile, not mandatory OAuth/OIDC claims. The resource server may trust them only if the issuer is verified, the claims are defined, and the issuing source is authoritative.

### Distinguishing Home Tenant and Resource Tenant in Tokens

A token may need to express both the root identity's tenant and the tenant being accessed. Never use a single ambiguous field for both meanings. If an implementation profile requires both, explicitly define:

- The tenant managing the identity/home organization.
- The tenant owning the resource the request is accessing.
- The subject's membership/role in the resource tenant.
- The issuer emitting the claims and how the resource server verifies them.

Never infer the resource tenant from an email domain or home tenant. A guest may belong to home tenant A while holding granted permissions in resource tenant B.

## 9. Authorization Must Check Both Tenant and Object

A valid token with the `workspace.read` scope does not mean a guest can read every workspace. Each request must verify:

1. The token was issued by a trusted issuer and targets the current API (`aud`).
2. The subject maps to the right identity record via `(iss, sub)`.
3. Membership in the resource tenant is active and unexpired.
4. The principal type (member/guest/consumer/workload) is established from a trusted record.
5. The principal holds a role or relationship suitable for the action.
6. The object belongs to the active tenant and lies within the shared scope.
7. Object state and business rules allow the action.

For example, a workspace read query should include tenant and sharing relationships in its conditions:

```sql
SELECT w.workspace_id, w.name
FROM workspaces w
JOIN workspace_memberships m
  ON m.tenant_id = w.tenant_id
 AND m.workspace_id = w.workspace_id
WHERE w.tenant_id = :verified_resource_tenant
  AND w.workspace_id = :requested_workspace
  AND m.subject_key = :verified_issuer_subject
  AND m.status = 'active'
  AND m.expires_at > CURRENT_TIMESTAMP;
```

This is a conceptual example. Real policies may rely on an internal guest principal instead of `(issuer, subject)` directly. The key principle is that tenant context and membership must originate from verified sources, never granting access based on client-sent `tenant_id`.

## 10. Policies by Data Type and Sensitivity

Guest access should be defined by data type and purpose, not solely by role names. For example:

| Data Classification | Member | Guest | Additional Conditions |
| --- | --- | --- | --- |
| Shared project documents | Per project role. | Only documents in invited projects. | May restrict download/export. |
| General internal documents | Per groups and org policy. | Denied by default. | Explicit sharing required if needed. |
| Customer data | Per job duties and business rights. | Only data needed for assigned contracts/cases. | Tenant, object, and purpose binding. |
| HR, payroll, security | Specialized roles. | Denied by default. | Separate approval, step-up auth, and auditing. |
| Tenant configuration | Tenant administrator. | Denied by default. | Never allow guests to modify trust/federation settings. |

Additional controls may include read-only access, watermarking, download restrictions, short session timeouts, MFA/step-up requirements, compliant devices, trusted networks, or approvals for sensitive actions. These conditions should be enforced at the policy layer and resource server, not merely by hiding buttons in the UI.

## 11. Authentication Conditions and Assurance Levels

Organizations can require different authentication levels depending on principal type or action sensitivity. For instance, accessing project docs might accept MFA from a trusted home IdP, whereas tenant administrative operations might require step-up authentication per resource tenant policy.

OIDC claims such as `acr`, `amr`, or `auth_time` can help the RP assess authentication context if supported by the issuer with agreed-upon semantics. Never interpret an arbitrary `amr` value as "strong MFA" without a clear mapping and trust agreement.

The resource tenant must define:

- Which IdPs are accepted for specific guest/member categories.
- Minimum assurance level for sensitive data/actions.
- Whether re-authentication or step-up is required when privileges change.
- Maximum elapsed time since last authentication (`auth_time`) if required by policy.
- How to handle cases where the home IdP cannot provide required assurance claims.

Never silently downgrade MFA requirements simply because a guest resides outside internal identity infrastructure. If an external IdP does not meet requirements, require an additional authentication factor or deny access to sensitive data.

## 12. Federation and Managing Trusted Issuers

When allowing multiple organizations to sign in, the resource tenant must manage its list of trusted issuers/IdPs and onboarding criteria. Never enable trust with every issuer merely because they expose valid OIDC endpoints.

An IdP onboarding workflow may include:

1. Verify the organization and domain via an independent process.
2. Collect issuer and metadata through a trusted administrative channel.
3. Verify issuer, authorization endpoint, token endpoint, JWKS URI, and TLS.
4. Register the client/redirect URIs and appropriate client authentication method.
5. Align on claim mappings, subject identifiers, assurance, and logout behavior.
6. Test key rotation, issuer mismatches, audience mismatches, and discovery errors.
7. Approve, assign an owner, and set a trust review schedule.

Domain hints or email suffixes can only help select an IdP; they are insufficient to verify an organization or grant guest permissions. If an issuer changes or metadata fails verification, halt the flow and require administrative intervention.

## 13. Managing Changes and Revoking Guest Membership

Guest access usually has a defined purpose and duration. The resource tenant must manage the lifecycle from invitation to revocation:

- Assign an internal sponsor/owner accountable for each guest.
- Record purpose, resources, roles, start date, and expiration date.
- Require owner renewal if collaboration continues.
- Review inactive guests or guests whose contracts have ended.
- Revoke membership when the project ends, the sponsor leaves, or risk indicators appear.
- Revoke associated sessions/grants/tokens per AS and resource server capabilities.
- Delete or anonymize data per retention policy; retain audits required for investigations.

SCIM or provisioning APIs can synchronize user/group lifecycles across systems when supported. However, deprovisioning at the home tenant does not automatically guarantee the resource tenant has revoked all sessions/tokens. Define which events propagate, synchronization SLAs, and how connector failures are handled.

If access tokens are locally verified JWTs, tokens may stay valid until `exp` even after membership is revoked. For sensitive resources, consider short access token TTLs, introspection, denylists/session versioning, or live membership checks.

## 14. Workload Identities and Tenant Application Permissions

Background applications or service-to-service integrations should use dedicated workload identities/client registrations. Never create a shared "guest service account" to run automation.

Principles:

- Each workload has its own identity, owner, and explicit environment.
- Application permissions are granted per specific tenant and resource.
- Admin consent requires approval, minimal scopes, and periodic review.
- Credentials are protected via KMS/HSM, workload federation, or a secret manager.
- Tokens have narrow audiences and appropriate TTLs.
- Resource servers distinguish app-only tokens from delegated user tokens via defined profiles/claims.
- Never assume app-only permissions are equivalent to member or guest rights.

A workload may be permitted to process multi-tenant data, but that is a specialized service-level privilege requiring separate policies, isolation, and auditing. Never infer cross-tenant rights merely because a workload runs in the same cluster or uses the same client ID.

## 15. Threat Scenario: Tenant Spoofing via Request Parameters

An API receives:

```http
GET /api/workspaces/finance
X-Tenant-ID: tenant-victim
Authorization: Bearer <access-token>
```

If the server trusts `X-Tenant-ID` directly, a guest in tenant A can change the header to tenant B. Even though the access token is valid, the API may mistakenly query tenant B's data.

Defenses:

- Verify the token and identify the principal.
- Derive tenant context from trusted membership/claim sources.
- If the client selects a tenant, verify the subject's membership in that tenant.
- Include the tenant predicate in data queries.
- Check object-level permissions and log the decision.

Headers/queries/bodies are inputs; they are not proof of membership.

## 16. Threat Scenario: Faulty Account Linking Due to Duplicate Email

A guest is invited to `person@example.com`. An attacker controls another IdP that also emits that email or leaves email unverified. If the system auto-merges accounts by email, the attacker could obtain the guest membership or data shared with the intended user.

Defenses:

- Bind based on verified `(iss, sub)` and the invitation record.
- Verify the exact invited identity; do not compare emails alone.
- Require confirmation/step-up when modifying identity bindings.
- Never auto-merge when issuers differ or pairwise subjects differ.
- Audit link/unlink actions and support rollback when errors are detected.

## 17. Threat Scenario: Guest Retaining Access After Contract Ends

A guest is invited into a project for 90 days. The project ends, yet the membership has no expiration or the sponsor fails to review it. The guest can still access documents via old sessions or unexpired access tokens.

Defenses:

- Enforce sponsor, purpose, and expiration on guest access.
- Automatically remind owners to review before expiration.
- Revoke memberships and sessions when the purpose concludes.
- Revoke refresh tokens/grants per AS capabilities.
- Shorten access token TTLs or check live membership for sensitive data.
- Audit caches, signed URLs, background jobs, and exported data.

## 18. Threat Scenario: Guest Triggering Overly Broad Application Permissions

A guest holds a collaborator role, yet the application uses a client credential holding an application permission to read all tenant data. If the backend fails to bind operations to the guest subject and resource policy, the guest can trigger the service to act with broader application privileges than their own.

Defenses:

- Separate delegated user flows from app-only workload flows.
- Never allow user-callable endpoints to arbitrarily invoke broad application permissions.
- Verify subject/tenant/object before the workload executes operations.
- Scope down application permissions and resources/audiences.
- Audit both the user principal and the workload actor.

## 19. Testing Policies for Guests and Organizational Accounts

Testing must cover both allowed and denied flows:

| Principal | Tenant Context | Resource/Action | Expected Result |
| --- | --- | --- | --- |
| Active member | Tenant A | Read document in granted group | Allowed if role/relationship matches. |
| Active guest | Tenant A | Read invited workspace | Allowed within invitation scope. |
| Active guest | Tenant A | Read unshared workspace | Denied. |
| Expired guest | Tenant A | Read old document | Denied; sessions/tokens handled per policy. |
| Guest from home tenant B | Resource tenant A | Access tenant B data | Denied without corresponding membership/policy. |
| Consumer account | Tenant A | Access workforce admin API | Denied by default. |
| Tenant A member | Tenant B | Access tenant B object | Denied without membership in B. |
| Guest with matching email from different issuer | Tenant A | Redeem invitation sent to another identity | Denied or requires link verification. |
| Workload identity | Tenant A | Call API using granted application permission | Allowed for exact resource/scope; audited by workload. |
| Guest | Tenant A | Request application permission/admin consent | Denied; guests cannot self-grant tenant-wide permissions. |

Additional test cases:

- Tamper with `tenant_id` across headers, queries, paths, and bodies.
- Use a token with a valid signature yet wrong issuer or audience.
- Use tokens sharing the same `sub` across two issuers.
- Change domain hints or IdP selections to test issuer mix-up.
- Replay invitations; redeem invitations with a different email/identity.
- Attempt account linking when emails match, change, or are unverified.
- Revoke membership while an access token is still unexpired.
- Change groups/roles and inspect stale caches/claims.
- Test delegated consent and application permissions separately.
- Test guest access against nested objects, exports, downloads, search, and background jobs.

## 20. Multi-Tenant Policy Design Checklist

- [ ] Classify members, guests, consumers, and workload identities separately.
- [ ] Distinguish home tenants from resource tenants.
- [ ] Verify trusted issuers and bind identities by `(iss, sub)`.
- [ ] Never auto-link accounts solely by email, username, or display name.
- [ ] Use domain hints/tenant selection for routing, never as authorization proof.
- [ ] Store guest membership, sponsor, purpose, roles/resources, and expiration.
- [ ] Verify invitations bind to the exact invited identity, with expiration and single-use enforcement.
- [ ] Set a narrow guest baseline; grant access by specific workspace/project/object.
- [ ] Separate delegated permissions from application permissions.
- [ ] Require controlled admin consent for tenant-wide application permissions.
- [ ] Trust tenant/role/group claims only from verified issuers and profiles.
- [ ] Resource servers verify audience, membership, tenant boundary, and object-level authorization.
- [ ] Never trust client-supplied tenant IDs without cross-checking membership.
- [ ] Apply assurance/step-up based on data and action sensitivity.
- [ ] Maintain deprovisioning, session/grant/token revocation, and unexpired-token handling workflows.
- [ ] Use dedicated workload identities for service-to-service calls; do not impersonate users.
- [ ] Audit invitations, account linking, consent, tenant switching, and cross-tenant permissions.
- [ ] Test guests/members/consumers/workloads and mismatched issuer, tenant, and object scenarios.

Secure multi-tenant policies start by accurately identifying the principal and its relationship to the resource-owning tenant. Guests are authenticated by their home IdP, yet hold permissions in a resource tenant only when that tenant's membership and policies allow it. Members likewise have rights strictly within their specific roles and objects. By separating issuers, subjects, tenants, consent, delegated/app permissions, and membership lifecycles, systems reduce the risks of tenant spoofing, faulty account linking, and over-retained guest access.
