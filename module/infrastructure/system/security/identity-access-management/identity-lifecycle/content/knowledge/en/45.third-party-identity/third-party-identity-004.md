# B2B Federation in Identity Lifecycle Management (IAM)

## 1. What is B2B federation?

**B2B federation (Business-to-Business identity federation)** is a mechanism enabling an organization to allow users from another organization to sign in to its applications or resources through **trust relationships between identity systems**. Rather than requiring every partner employee to create and remember a separate password at the service-providing organization, the application can rely on authentication evidence issued by a delegated **Identity Provider (IdP)**.

Example: Company A operates an ordering platform; Company B is a distributor. B's employee accesses A's portal, is redirected to B's IdP to authenticate, and returns to A's portal. A validates the received authentication information and decides whether to issue a login session. Afterward, A must still check **whether this employee is permitted to view orders, and for which tenant and project**.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, B2B federation connects directly to **Joiner–Mover–Leaver** identity lifecycle management:

- **Joiner:** verify the partner enterprise, establish IdP trust, link users, approve permissions, and create memberships.
- **Mover:** changes in users, groups, contracts, partners, roles, or the IdP itself; review and adjust permissions.
- **Leaver:** deactivate relationships or principals, revoke permissions at target applications, handle sessions, tokens, and trust configurations.

Federation reduces fragmented passwords, provides a **Single Sign-On (SSO)** experience, and allows partners to manage their own employees' authentication. However, **federated authentication does not delegate data authorization responsibility**: A remains the party deciding who can do what on A's resources.

### Core terminology

| Term | Meaning | Example |
|---|---|---|
| Identity Provider (IdP) | User authentication source issuing identity evidence | B's IdP |
| Service Provider (SP) | Application consuming SAML assertions | A's order management portal |
| Relying Party (RP) | Application using OIDC to authenticate users | A's web app |
| Authorization Server (AS) | Issues OAuth tokens per registered config | B's auth platform or an A-trusted party |
| Federation trust | Technical config and trust policy between two parties | Issuer, signing keys, audience, endpoints, policy |
| Assertion / ID token | Issued and verified identity evidence | SAML assertion or OIDC ID token |
| Local principal | Record representing the user at A | External user ID 7451 |
| Partner membership | Relationship between principal and org/tenant/project | User 7451 belongs to partner B |
| Entitlement / grant | Permissions granted over specific resources | `orders.read` in tenant B |
| Provisioning | Creating/updating/deactivating records and groups | SCIM, invitations, JIT provisioning |

**Distinguishing B2B federation from B2C social login:** both may use OIDC, yet B2B typically requires organization verification, per-partner trust management, tenant isolation, sponsors, contracts, delegated permissions, and org-level offboarding workflows. Social login for individual consumers involves different consent and customer-account problems.

## 2. Trust boundaries that must not be conflated

A B2B sign-in passes through at least three verification layers:

1. **Business trust:** which organization is partner B, is it verified, which contracts remain valid, who is the sponsor at A, and what is the collaboration scope?
2. **Identity trust:** does A accept authentication evidence from the exact IdP/issuer approved for B? Are signatures, keys, audience, timing, flow, and endpoints valid?
3. **Authorization:** has the specific principal been approved to access the requested application, tenant, project, and action? Are the role and conditions still valid?

A valid SAML assertion or OIDC ID token only serves as the basis for the **authentication** step and identity linking. They do not prove a contract remains valid or that an employee has permission to view another organization's data.

Example: Two employees of B both sign in validly via IdP B. The first has a grant to read project P42 reports; the second has not been approved by A's sponsor. A must let the first read P42 reports and deny the second. If the first tries opening C's project, A continues to deny due to wrong tenant.

### Why is email not enough?

Email is a contact attribute and can change, be recycled, or have a shared domain. In OIDC, users should be linked by the **(iss, sub) pair** after validating the ID token properly. In SAML, use a stable identifier from the right issuer, such as a persistent NameID or an immutable identifier attribute agreed upon by both sides. Mappings from identity source to **`partner_id`** and local principal must be managed rather than auto-merging two accounts solely because emails match.

An enterprise may also have multiple IdPs, or multiple enterprises may share an IdP vendor. **Partner organization identity differs from issuer**; the system needs a governed and verified mapping relationship.

## 3. Overall architecture

~~~mermaid
flowchart LR
    subgraph B["Organization B"]
      U["Employee B"]
      IDP["B's IdP"]
      PROV["Provisioning service B"]
      U --> IDP
    end
    subgraph A["Organization A"]
      APP["Application / RP / SP"]
      IAM["External identity registry"]
      TRUST["Partner & trust registry"]
      POLICY["RBAC / ABAC + tenant policy"]
      DATA["Tenant B, C... resources"]
      AUDIT["Audit / access review"]
      APP --> POLICY
      POLICY --> IAM
      POLICY --> TRUST
      POLICY --> DATA
      APP --> AUDIT
      IAM --> AUDIT
    end
    IDP <-->|"OIDC or SAML"| APP
    PROV -->|"SCIM if integrated"| IAM
    OWNER["Sponsor / resource owner A"] -->|"Approve permissions and trust"| TRUST
    OWNER --> IAM
~~~

The flows serve distinct functions:

- **SSO via OIDC or SAML:** user proves identity through the IdP; app A validates the result and creates a session under A's policy.
- **SCIM:** when deployed, syncs user/group state between provisioning source and target system.
- **RBAC/ABAC:** binds roles, tenants, contracts, projects, and access conditions at A.
- **Auditing and access reviews:** detect anomalous access, permission changes, orphan accounts, and residual permissions.

SSO, SCIM, and resource authorization are **three separate problems**. Enabling SSO does not automatically create deprovisioning; enabling SCIM does not automatically invalidate all live sessions or API keys.

### Federation hub or broker

When A has hundreds of partners, each with a different IdP, an **identity broker** can accept logins from those IdPs and issue consistent authentication results to A's applications. This reduces per-app configuration but creates a critical trust point: the broker must accurately identify the source IdP, preserve issuer/subject context, apply policy mapping, and prevent tenant mix-ups. The broker must not lose track of the identity's origin.

## 4. Choosing a protocol: OIDC or SAML?

| Aspect | OIDC | SAML 2.0 |
|---|---|---|
| Primary model | Authentication layer on top of OAuth 2.0 | Federated authentication based on XML assertions |
| Receiving party | Relying Party / OIDC Client | Service Provider |
| Login evidence | JWT-formatted ID token and OIDC flow | Validly signed SAML Response/Assertion |
| Common transport | HTTPS redirect + token endpoint | Browser redirect/POST; metadata may be used |
| Trust config | Issuer, discovery, JWKS, client registration, redirect URI | EntityID, SSO endpoint, signing certificate, ACS URL, metadata |
| Stable identity | Subject bound to issuer | Stable NameID/attribute bound to issuer |
| API access | OAuth access token is a separate mechanism, often paired | SAML is not directly an API access token |
| Typically suited for | Modern web apps, mobile, OIDC services | Many established enterprise/SaaS systems |

Both protocols can fit B2B SSO. Selection depends on partner IdP capabilities, relying applications, security policies, operations, and trust management capabilities. **Do not assume OIDC is inherently more secure than SAML or vice versa**: outcomes depend on configuration, validation, and operational processes.

In both models, the application must separate:

- Proving the human's identity;
- Creating a session in A's application;
- Authorizing according to local principal and A's policies;
- Managing record/group lifecycles in target systems;
- Revoking sessions and permissions on Leaver.

## 5. B2B OIDC flow with Authorization Code Flow

For web applications, a common deployment pattern is **OIDC Authorization Code Flow**; **PKCE** should be used according to client type and security policy, and is especially mandatory for public clients in modern configurations.

~~~mermaid
sequenceDiagram
    actor U as User B
    participant APP as App A / RP
    participant IDP as IdP B / OP
    participant IAM as IAM / policy A
    U->>APP: Request login
    APP->>APP: Generate state, nonce, PKCE verifier/challenge
    APP-->>U: Redirect authorization request
    U->>IDP: Authenticate at IdP B
    IDP-->>U: Redirect callback with authorization code + state
    U->>APP: Submit callback
    APP->>APP: Verify state and callback
    APP->>IDP: Exchange code at token endpoint + PKCE verifier
    IDP-->>APP: ID token (and applicable tokens)
    APP->>APP: Verify issuer, signature, audience, expiry, nonce...
    APP->>IAM: Lookup (issuer, subject), partner, grant, status
    IAM-->>APP: Allow or deny
    APP-->>U: Create app session or deny
~~~

Core steps:

1. **Locate the right IdP:** A identifies IdP B from an invitation, partner context, or securely designed org discovery mechanism; do not arbitrarily select an issuer from unverified request data.
2. **Initiate login request:** RP prepares anti-CSRF `state` binding response to request, `nonce` for OIDC ID token where applicable, and PKCE verifier/challenge for authorization code flow.
3. **User authenticates at IdP B:** IdP enforces MFA or applicable auth policy, then returns the authorization code via the registered redirect.
4. **A verifies callback:** `state` matches the requesting session, redirect is valid, and code belongs to the in-flight flow.
5. **A exchanges code for token:** exchange over a secure channel with the right token endpoint, using client authentication if confidential client and PKCE verifier when used.
6. **A validates ID token:** signature from trusted keys, matching issuer, audience contains registered client, validity times, `nonce` when present, `azp`/`auth_time` conditions if applicable; prevent issuer confusion and token substitution.
7. **A links identity and authorizes:** look up local principal by `(iss, sub)`, verify partner/membership is active and grants remain valid; create A's session if policy is satisfied.

### Fields in an ID token

Illustrative payload example only, **not a validly signed JWT**:

~~~json
{
  "iss": "https://login.partner.example/tenant-b",
  "sub": "external-subject-7b3",
  "aud": "rp-client-a-portal",
  "iat": 1794570000,
  "exp": 1794570300,
  "nonce": "nonce-for-this-login",
  "email": "worker@partner.example"
}
~~~

The `email` value is only an auxiliary attribute; the local principal must be linked from a verified source. A must not treat any arbitrary JWT with a `role` or `aud` field as a valid login token. **ID tokens are for user authentication at the RP**; APIs require an **access token** with appropriate issuer/audience/scope and resource-server policy checks. Do not send ID tokens as bearer tokens to access API resources.

### OIDC security notes

- Register exact redirect URIs; reject open redirects or unlisted URIs.
- Fetch JWKS from the trusted endpoint of the configured issuer; never arbitrarily follow key URLs specified by an untrusted token.
- Restrict accepted signature algorithms; reject unsigned tokens or unexpected algorithm switches.
- Use `state`, `nonce`, and PKCE as appropriate for the flow to counter callback forgery/attacks.
- With multiple authorization servers, prevent **authorization server mix-up** by binding request, callback, and selected issuer/AS.
- Protect A's session cookies with `Secure`, `HttpOnly`, and appropriate `SameSite`; defend against session fixation and CSRF per request type.
- Do not log ID tokens, access tokens, or refresh tokens; store appropriate audit references/signals.
- Application A's session lifetime may differ from IdP B's session lifetime. Logging out of IdP B does not automatically make all application A sessions disappear.

## 6. B2B SAML 2.0 flow

A common SAML integration uses **SP-initiated SSO**:

~~~mermaid
sequenceDiagram
    actor U as User B
    participant SP as App A / SP
    participant IDP as B's IdP
    participant IAM as IAM / policy A
    U->>SP: Access application
    SP->>SP: Create AuthnRequest + request ID
    SP-->>U: Redirect to IdP B
    U->>IDP: Sign in per B's policy
    IDP-->>U: SAML Response/Assertion
    U->>SP: POST to Assertion Consumer Service
    SP->>SP: Verify signature, issuer, audience, timing, destination...
    SP->>IAM: Lookup subject, partner, grants
    IAM-->>SP: Allow or deny
    SP-->>U: App session or denial
~~~

Technical components:

| Component | Role |
|---|---|
| SP EntityID | Identifier of the SP for which the assertion is intended |
| IdP EntityID | Identifier of the trusted assertion source |
| SSO Endpoint | Where the user is sent to authenticate |
| Assertion Consumer Service (ACS) URL | Endpoint receiving the SAML Response at the SP |
| Signing certificate / metadata | Basis for signature verification and federation configuration |
| NameID or subject attribute | User identifier within the issuer's scope |
| AudienceRestriction | Restricts assertion to the intended SP |
| Conditions / SubjectConfirmationData | Time window, recipient, `InResponseTo`, and related conditions |

**The SP must actually verify the signature and assertion structure** against approved config; do not merely Base64-decode and trust the contents. Validate issuer, audience, recipient/destination, time conditions with reasonable clock skew, SubjectConfirmation, `InResponseTo` for SP-initiated flows, replay protection, and source identifier. Defend against XML signature wrapping via trusted libraries and bind the exact signed object to data passed into the application.

With IdP-initiated SSO, lacking an SP request ID changes the security surface. Enable it only when risks are well understood, with binding conditions and appropriate replay/login-CSRF defenses. Whenever possible, prefer SP-initiated flows to easily bind requests to responses.

### Federation trust and key rotation

A usually imports metadata or config supplied by B through a verified channel, including issuer/entityID, endpoints, public signing certificates/JWKS, login methods, and policies. You should:

1. Confirm B's representative has authority to request configuration or key changes.
2. Record which keys/certificates are permitted, their validity, and approver.
3. Prepare a bounded overlap window accepting old/new keys for controlled key rotation.
4. Test signature, issuer, audience, and positive/negative logins before cutover.
5. Revoke old trust after transition and monitor for anomalous login failures.

An expired certificate does not mean the collaboration ended; conversely, contract termination must trigger access revocation even while the certificate remains technically valid.

## 7. Initializing a B2B federation relationship (Partner Joiner)

Onboarding should start from the **organizational relationship**, then proceed to **users and entitlements**. This prevents B's employees from gaining arbitrary permissions at A simply by signing in.

### 7.1. Verify and register the partner

Data typically required:

- Stable internal Partner ID, verified legal entity/contacts;
- Contract, resource types, data usage purpose, shared tenants/projects;
- Sponsor and resource owner at A;
- Issuer/entityID and IdP owner at B;
- Activation date, relationship expiry, MFA requirements, and review date;
- Lifecycle event source and party responsible for departure notifications;
- Incident handling, support, and IdP change procedures.

One partner may use multiple IdPs, yet each trust relationship must be explicitly registered. Do not determine `partner_id` from a user-submitted email or from an unvetted enterprise name inside a claim.

### 7.2. Configure trust on least-privilege principles

Logical configuration sample (not a mandatory format):

~~~yaml
partner:
  id: "partner-B"
  status: "active"
  sponsor: "owner-A-17"
  valid_until: "2026-12-31"
  allowed_tenants:
    - "tenant-B"
  federation:
    protocol: "oidc"
    issuer: "https://login.partner.example/tenant-b"
    client_id: "rp-client-a-portal"
    require_mfa_for_sensitive_access: true
  provisioning:
    mode: "invitation-and-scim"
    default_role: "none"
  access_review:
    next_due: "2026-12-01"
~~~

Key points to guarantee:

1. **Deny by default:** unapproved partners or principals have zero data permissions.
2. Trust applies only to the specific registered issuer/SP or RP; do not allow IdP B to arbitrarily alter redirects, audiences, or keys.
3. Role mapping is managed by A; claims from B are inputs, not admin-granting decisions.
4. Grants are constrained by tenant, contract, project, environment, and expiration.
5. Have a channel for staff change events and a reconciliation plan if sync fails.

### 7.3. Pre-production acceptance testing

Test both **allowed** and **denied** cases:

| Test case | Expected result |
|---|---|
| User B with right issuer, valid invitation, and grant | Authenticates and accesses within scope |
| User B logs in successfully but is not approved | Granted no resource permissions |
| Token from another issuer or wrong audience | Rejected immediately at authentication layer |
| Expired token, invalid signature, replayed response | Rejected |
| User belonging to B requests tenant C data | Denied at backend |
| Partner or grant expired | New access denied per policy |
| Unexpected group claim requesting admin permissions | Does not auto-elevate |
| SCIM/JIT fails or supplies unapproved user | Does not create broad default permissions |

## 8. Identity linking, JIT provisioning, and SCIM

These three processes can work together, yet they do three different jobs:

| Process | Purpose | Risk if misdesigned |
|---|---|---|
| Identity linking | Bind external subject from IdP to local principal at A | Mis-linking people, account takeover via email |
| Just-in-time (JIT) provisioning | Create or update local principal on user login | Anyone with SSO auto-receives permissions |
| SCIM provisioning | Sync user and group creation/updates/deactivation | Delayed/failed syncs, non-SCIM permissions remain |

### 8.1. Secure identity linking

With OIDC, a local user may store:

~~~json
{
  "local_principal_id": "external-7451",
  "partner_id": "partner-B",
  "federated_subject": {
    "issuer": "https://login.partner.example/tenant-b",
    "subject": "external-subject-7b3"
  },
  "status": "active",
  "membership": {
    "tenant_id": "tenant-B",
    "project_id": "P42",
    "role": "report_viewer",
    "expires_at": "2026-12-31T00:00:00Z"
  }
}
~~~

If a user changes email while `(issuer, subject)` remains stable, IAM can update the email attribute via a trusted source without creating a new account. If B changes IdP resulting in a new issuer/subject, A needs a **controlled verification and remapping workflow**, not automatic account merging by email.

### 8.2. JIT provisioning with blocked default permissions

JIT is beneficial when B has many infrequent users. However, creating a user at login **should not automatically assign sensitive resource roles**. The system can create the record in a pending or no-access state, then wait for a valid invitation, sponsor approval, and tenant policy confirmation.

If mapping B's groups to roles at A, define controlled mappings. For example, group `partner-B-auditors` can only receive role `auditor_readonly` in tenant B; never `global_admin` even if the IdP sends a similar claim.

### 8.3. SCIM and deprovisioning

SCIM transmits user/group changes between integrated systems. Example PATCH describing deactivating a local user:

~~~http
PATCH /scim/v2/Users/7451 HTTP/1.1
Authorization: Bearer <provisioning-access-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "Replace",
      "path": "active",
      "value": false
    }
  ]
}
~~~

Accounts at A must be bound to the right partner and provisioning source. Authenticate the SCIM client, scope its operations, handle errors with retries and alerts, and prevent unintended re-provisioning once a partner is offboarded.

**SCIM `active=false` does not automatically destroy A's application sessions or immediately invalidate already-issued JWTs.** In particular, direct shares in a downstream app may persist if not synced. IAM must reconcile actual permissions after deprovisioning.

## 9. Mover: role, contract, and IdP changes

An external user may switch teams, change projects, or take on new duties. At the enterprise level, B may change legal entities, merge, split tenants, migrate to another IdP, or renew contracts. All such events can alter the validity of federation and access rights.

| Mover event | What to evaluate | Appropriate action |
|---|---|---|
| Person B moves from project P42 to P51 | Is P42 grant still valid? Which tenant owns P51? | Revoke unneeded P42, evaluate P51 with new owner |
| B changes contract-responsible staff | Who can request and approve access? | Update contacts/sponsor, review grants |
| B changes email domain | Did the stable identifier change? | Update attribute with verification; do not auto-switch partner |
| B migrates to new IdP | Are new issuer/keys trusted? | Approve new trust, migrate subject mapping, remove old trust |
| B merges or splits company | Do contract relationship and tenant still match? | Verify new org, re-approve scope, migrate permissions controllably |
| Renewed with narrowed scope | Which permissions fall outside new contract? | Delete disallowed grants, update expiry on active scope |
| Role from partner changes | Does it elevate privilege at A? | Apply A-approved role mapping; require approval if elevating |

### 9.1. Individual-level Mover workflow

1. Receive change signal from B's IdP/provisioning, A's sponsor, or contract management system.
2. Compare current permissions against needs for the new role; check role, scope, tenant, data, and expiry.
3. Revoke excess permissions simultaneously with or before granting new ones; require re-approval when elevating privileges.
4. Update local memberships, entitlements, and downstream systems.
5. Verify API enforcement of the new policy; record approver and before/after permissions.

**Privilege creep** appears when only adding P51 permissions without removing P42. This easily occurs when groups from IdP B sync while A's IAM fails to check contract status and target-app grants.

### 9.2. Changing IdP and preventing identity hijacking

When B switches from IdP-Old to IdP-New:

1. **Verify request** via B's registered representative or an independent trusted channel.
2. **Register new trust** including issuer/entityID, signing keys, endpoints, client/ACS, and session policies; conduct org-level risk review.
3. **Test in isolation** with least-scoped test accounts, including wrong-source tokens and wrong-tenant mapping cases.
4. **Link old–new subjects using approved evidence**; never auto-link by email or display name.
5. **Reconcile grants and sessions**, then migrate users under a monitored plan.
6. **Deactivate old trust and obsolete keys** per approved transition window; log full audit trail.

If both IdPs run concurrently during a transition window, timebox it and track clearly which records may authenticate through each source. Matching emails in two sources **do not prove** two subjects are the same human.

## 10. Leaver: offboarding users, partners, and trust configurations

Leaver in B2B federation can originate from resignation at B, project completion, contract expiry, sponsor revoking access, account compromise, or B ending collaboration with A.

**User-level Leaver** and **partner-level Leaver** have different scopes:

| Scope | What to revoke | What to preserve |
|---|---|---|
| One B user leaves project P42 | P42 membership/grant, related sessions, direct shares | Other B users and projects where user retains valid access |
| One B user resigns completely | Local principal or all memberships under B, sessions/refresh tokens, app grants | Evidence and other B principals |
| One B integration app retires | OAuth client, API tokens, secrets/certificates, and service-account grants | Other still-permitted integrations |
| A–B contract ends | All contract-derived grants, applicable SSO/JIT/provisioning, related workloads | Logs, data, and retention obligations per policy |
| Entire B offboarded | Partner registry, IdP trust, user/workload access, and downstream permissions | Audit evidence and legally retained data |

### 10.1. Why locking IdP B is not enough

When IdP B deactivates a user, A may only learn about it **at the next authentication**. The user may currently hold:

- Application A sessions with their own cookies;
- Valid access tokens still accepted by APIs;
- Active refresh tokens or credentials at a service;
- Local roles, groups, or shares stored in a target application;
- API keys/service accounts not properly bound to the user lifecycle;
- Privileged infrastructure sessions opened before account lock.

Therefore, **denied new logins do not mean all permissions have been revoked**. Revocation depends on session architecture, token revocation capability, TTLs, resource-server status checks, and downstream integrations.

### 10.2. Reference revocation order

1. **Confirm event and scope:** resignation, expired contract, emergency suspension, or a single role removal? Who approved, effective timestamp?
2. **Block new access issuance:** mark principal, membership, or partner relationship as suspended/revoked; block JIT provisioning and status-violating new grants.
3. **Remove permissions at source and targets:** groups, roles, project memberships, data shares, ACLs, SaaS, cloud roles, and app rights.
4. **Revoke sessions/refresh tokens if supported:** end sessions on A's side, handle broker/app sessions; for issued access tokens, apply short TTLs, introspection, or appropriate status checks.
5. **Revoke workload identities:** API keys, OAuth clients, service accounts, certificates, webhooks, and remaining contract-dependent integrations.
6. **Handle federation/SCIM config:** if B's relationship completely ended, disable scoped trust and ensure old provisioning sources cannot recreate permissions.
7. **Reconcile actual permissions:** check each target system, log errors, retry or remediate, and re-verify.
8. **Preserve evidence and handle data:** audit trails, approval records, return/delete/retain requests per policy and contract.

### 10.3. Federation lifecycle diagram

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Propose invite or create relationship
    Pending --> Active: Verify + trust + grant approved
    Pending --> Rejected: Ineligible
    Active --> Active: Mover / review / role change
    Active --> Suspended: Temp expiry, risk, verification needed
    Suspended --> Active: Re-approved
    Active --> Revoked: Leaver / contract ended
    Suspended --> Revoked: Terminated or not re-approved
    Rejected --> [*]
    Revoked --> [*]
~~~

During enforcement, distinguish **local principal status**, **partner relationship status**, and **session/token status**. An active principal under an expired relationship must still be denied permissions depending on that relationship.

## 11. RBAC/ABAC authorization and tenant isolation

### 11.1. IdP authentication is not data access authorization

**Role-Based Access Control (RBAC)** maps roles to permissions. Example:

- `partner_report_viewer`: view assigned reports;
- `partner_order_operator`: read orders and update order status in approved projects;
- `partner_auditor_readonly`: view applicable audit records;
- `partner_delegated_admin`: manage B's members within B's scope delegated by A.

**Attribute-Based Access Control (ABAC)** also evaluates partner status, contract, tenant, project, sensitivity, environment, time, and authentication context. In multi-tenant SaaS, generic roles are insufficient for object-level authorization.

Example: user B holds the `report_viewer` role. If the API only checks the role and accepts a caller-supplied `resource_id`, B can try report IDs belonging to tenant C. The backend must verify **`resource.tenant_id` belongs to the exact approved grant/membership**, regardless of whether the UI hides C's resources.

### 11.2. Illustrative access policy

~~~text
authorize(identity, request, context):
    if not context.authentication_valid: DENY
    if identity.status != "active": DENY

    partner = load_partner(identity.partner_id)
    if partner.status != "active": DENY

    membership = load_membership(identity, request.tenant_id)
    if membership is missing: DENY
    if membership.status != "active": DENY
    if now >= membership.expires_at: DENY

    relationship = load_relationship(partner.id, request.project_id)
    if relationship.status != "active": DENY
    if now >= relationship.expires_at: DENY

    grant = load_grant(identity, request.resource_id)
    if grant is missing: DENY
    if request.action not in grant.allowed_actions: DENY
    if request.resource.tenant_id != membership.tenant_id: DENY
    if not satisfies_risk_and_data_policy(identity, request, context): DENY

    ALLOW
~~~

This is illustrative pseudocode, not the syntax of a specific policy engine. Applications must enforce authorization at the enforcement point (API/backend/resource server) rather than relying on displayed buttons or menus.

### 11.3. Group claims and delegated admin rights

When B sends group claims from its IdP, A needs an explicit mapping:

| B group claim | A-approved mapping | Scope |
|---|---|---|
| `B-Report-Read` | `partner_report_viewer` | Only tenant B and assigned projects |
| `B-Orders-Operate` | `partner_order_operator` | Only orders under A–B relationship |
| `B-Partner-Admins` | `partner_delegated_admin` | Administer B users within approved role ceiling |
| `B-Global-Admins` | No automatic elevation | Requires special workflow if ever needed |

A partner must not elevate its permissions over A's resources by renaming a group in its IdP. If A permits **delegated administration**, all operations must stay within the delegated scope, be audited, and cannot exceed permission ceilings set by A.

### 11.4. When one person belongs to multiple partners

One person may collaborate for both B and C or use multiple federated identities. Entitlements from separate partners should not be merged into one global permission set. The system must explicitly select the tenant/partner context in the request, check the corresponding membership, and prevent data mixing. Account-linking cases require vetting, especially when users switch partners or enterprises merge.

## 12. MFA, session, and adaptive access policies

B2B federation lets A leverage B's authentication, but session assurance is not always equal. A single-password login may not satisfy policies for financial data or production privileges.

Questions A must clarify with B:

- Does B enforce MFA for federated groups, and which methods are allowed?
- When A needs stronger authentication for sensitive actions, does B support **step-up authentication** or provide appropriate assurance claims?
- What specifically do **`acr`**, **`amr`**, or SAML `AuthnContext` claims mean in the bilateral configuration?
- Who is responsible for devices, anomaly detection, and locking users upon compromise?
- When a B employee leaves, through what channel and with what latency is A notified?

Never treat an arbitrary MFA claim as trustworthy unless issued by a verified IdP with an agreed contract/configuration defining its interpretation. Additional controls can evaluate data type, device, location, risk level, and special privileges. **Zero Trust IAM** emphasizes evaluating access by context rather than implicitly trusting a VPN connection or prior login.

### Session lifetimes and logout

The following lifetimes may differ:

| Object | Primary controller? | What to do on Leaver? |
|---|---|---|
| Session at IdP B | B | Disable user, terminate session if supported |
| Application A session | A | Invalidate session/cookie, re-evaluate principal status |
| OIDC API access token | Authorization server and relevant resource server | Appropriate TTL, introspection/revocation, or status check if implemented |
| Refresh token | Token issuer and holding client | Revoke or delete where supported |
| Grant in downstream app | Application A owner | Remove and reconcile actual entitlements |

SAML Single Logout and OIDC logout have product-specific capabilities and limits. **Do not assume single logout works across all applications** without full design and testing. A system can block new logins yet still need to close internal sessions when a user is revoked.

## 13. Auditing, access reviews, and detecting residual permissions

### 13.1. Audit trail to preserve

Logging only successful logins is insufficient. A B2B federation deployment needs audits of:

| Event group | Useful fields |
|---|---|
| Create/approve partner trust | Partner ID, issuer/entityID, resource owner, timestamp, approver |
| Change signing key/metadata | Before–after config, request source, cutover time |
| Federation login | Partner, issuer, local principal, result, correlation ID |
| JIT/SCIM provisioning | Source, created/changed/disabled record, status, errors |
| Grant/change/revoke entitlement | Tenant, project, role, reason, requester/approver |
| Access request/API call | Subject/client, resource, action, allow/deny |
| Access review | Reviewer, keep/remove decision, date, and evidence |
| Leaver/offboarding | Event source, target systems, revocation time, open errors |

Logs must have integrity protection, restricted viewers, and policy-based retention periods. **Never log passwords, private keys, access tokens, or personal data beyond audit needs.** Use correlation IDs to trace requests from IAM/SSO systems to resource servers.

### 13.2. Access review

Reviewers at A must answer:

1. Are partner B and its contract still active? Is the sponsor still valid?
2. Which users still belong to B and work on the assigned projects?
3. Are each role and tenant/project scope still job-appropriate?
4. Are there users inactive for a long time, ownerless accounts, or expired grants?
5. Are there admin or delegated admin privileges exceeding scope?
6. Do downstream applications match IAM's state?
7. Are any workloads/service accounts serving B unmanaged alongside the relationship?

Review cadence depends on resource sensitivity and risk, with no single cycle fitting every organization. Alongside periodic reviews, Movers, incidents, and contract changes must trigger checks per policy.

### 13.3. Reconciliation between desired and actual state

**Desired state** is the list of permissions that should still be valid per IAM records and contracts; **actual state** is the effective permissions in apps, APIs, ACLs, groups, and sessions. Mismatches can arise from sync errors, manually granted rights, or a system missing Leaver events.

~~~text
for partner in partner_registry:
    expected = compute_approved_access(
        partner.status,
        valid_relationships,
        approved_grants
    )
    actual = collect_access_from_relevant_systems(partner.id)
    differences = compare(expected, actual)
    if differences:
        alert_responsible_owner(differences)
        remediate_and_verify(differences)
~~~

This is operational pseudocode. For systems lacking permission-export APIs, manual checks or suitable verification methods are needed, documenting reconciliation limits.

### 13.4. Operational metrics

- Time from Leaver event to confirmed revocation on target systems;
- Number of active principals belonging to expired-contract partners;
- Number of sponsorless or expired users still holding grants;
- On-time access review completion rate and post-review revocation rate;
- Number of unresolved SCIM/JIT/provisioning errors and IAM–app drifts;
- Number of login failures due to trust/issuer/audience or key rotation;
- Number of external users with special privileges and issued JIT/PAM sessions.

Thresholds, SLAs, and review schedules must be determined by risk, contractual obligations, and practical verifiability.

## 14. Threat model and common mistakes

| Risk / mistake | Mechanism leading to failure | Mitigation |
|---|---|---|
| Trusting any issuer asserted in request | Accepts tokens issued by untrusted sources | Pin issuer/entityID per partner and application |
| Skipping audience validation | Token meant for another app is replayed | Validate audience/client binding |
| Skipping token/assertion signature verification | Identity payload can be forged | Trust keys from right source, verify signature via trusted library |
| Missing state/nonce/flow binding | Login CSRF, forged callbacks, flow mix-up | Use state, nonce, PKCE per protocol/flow |
| Replayed SAML assertion | Old assertion reused | Validate timestamps, Recipient/InResponseTo, and replay cache |
| Accepting B's admin groups unchecked | B can elevate privileges at A | A-approved mapping, permission ceiling, and scope |
| Auto-merging accounts by email | Can hijack local accounts or assign old rights to wrong person | Stable subject and controlled account linking |
| Omitting API tenant checks | Cross-partner data access | Object/tenant-level authorization on backend |
| IdP B disables user while A session persists | Residual effective access | Session revocation, TTL, and app-level status checks |
| SCIM fails silently | Desired and actual permissions diverge | Retries, alerting, and reconciliation |
| Changing issuer/keys solely by email request | Attacker hijacks trust relationship | Out-of-band verification, change approval |
| Contract expires while trust stays active | Users or JIT can keep entering A | Partner state checks, offboarding, and auditing |

The goal is not relying on a single layer. When a federation issue occurs, IAM must pinpoint whether the problem sits in **trust configuration, authentication, provisioning, authorization, or sessions**, and fix the right layer.

## 15. Practical scenario: partners B and C sharing A's portal

Suppose A provides a multi-tenant B2B operations portal. B handles Southern distribution, C handles the North. Both partners have separate IdPs, yet use the same application A. A maintains the following registry:

| Detail | Partner B | Partner C |
|---|---|---|
| Partner ID | `partner-B` | `partner-C` |
| IdP | OIDC issuer B | SAML entityID C |
| Tenant | `tenant-B` | `tenant-C` |
| Resource scope | Projects assigned to B | Projects assigned to C |
| Sponsor | B channel manager at A | C channel manager at A |
| Lifecycle | SCIM + access review | Invitation + periodic review |

### Day 1 — Onboarding B

A verifies the contract, B's contact, and B's OIDC issuer. After configuring trust, A invites user U of B, links `(issuer B, subject U)` to a local principal, grants `report_viewer` for project P42 in `tenant-B` with a valid expiry.

User U accesses the portal. A sends the user to the right IdP B, receives the authorization code, validates state/PKCE, exchanges the code for an ID token, verifies issuer/audience/signature/expiry/nonce, and links the identity. Policy allows U to read reports belonging to P42.

### Day 10 — Wrong-tenant access attempt

U modifies the URL to request a report belonging to `tenant-C`. Even with valid SSO and an active viewer role, **A's backend denies it** because the object is outside U's membership/scope. Logs record principal, partner, resource, action, and deny outcome.

### Day 30 — U changes projects

B notifies that U no longer covers P42 and moved to P51. A receives the change, the sponsor evaluates P51, and IAM removes P42. Reconciliation with the app confirms U can no longer read P42 reports.

### Day 45 — B changes IdP

B proposes migrating to a new issuer. A verifies the request via B's registered trusted contact, configures the new IdP in a test environment, links U's subject via the approved procedure, and re-checks permissions. After cutover, A removes old trust on schedule.

### Day 90 — B's contract ends

A marks B's relationship expired, blocks new sessions and JIT provisioning; revokes grants, revocable sessions, downstream permissions, and B-serving OAuth clients. A reconciles state across apps. C's contract remains active, so C's users continue SAML login and operating normally.

**Lesson:** Disabling B's trust must be scoped precisely to the relevant partner and relationships. Good design avoids accidentally blocking C when offboarding B or letting B's old tokens keep accessing resources.

## 16. Diagnosing B2B federation incidents

When a user reports "B2B login fails," pinpoint which stage failed to find the right owner and system.

| Symptom | Likely cause category | Where to check |
|---|---|---|
| Not routed to right IdP | Wrong partner discovery, invitation, issuer mapping | Check partner context and trust registry |
| Redirect loop | Cookie/session, callback, clock skew, state, or multi-IdP config | Inspect correlation ID and request/response flow |
| OIDC invalid issuer/audience | Token came from another issuer/client | Check trust config, `client_id`, token validation |
| OIDC nonce/state mismatch | Session mismatch or forged callback | Check flow binding and session storage |
| SAML signature invalid | Certificate mismatch or metadata/rotation error | Check accepted keys and signed assertion |
| SAML Recipient/InResponseTo invalid | Wrong ACS or response does not match request | Check SP config and replay protection |
| Login succeeds but "Access denied" | Not provisioned, missing membership/grant, expired contract | Check local principal, partner state, and policy decision |
| Right role yet reports missing | Wrong tenant/project scope or data moved | Check resource ownership and entitlement |
| User left B yet still has access | A's session, token, or app permissions unrevoked | Check Leaver pipeline and actual state |
| User created twice | Unstable identifier mapping, changed IdP/email | Verify issuer/subject and linking workflow |
| SCIM fails to update groups | Credential, mapping, retry, or target-app error | Check provisioning logs and reconciliation |

### Investigation principles

1. **Never disable signature/audience checks as a "quick fix"** because doing so breaks trust boundaries.
2. Check B's relationship and grant status before altering authentication configuration.
3. Compare request ID, issuer, client ID, ACS, correlation ID, and timestamps across both sides while avoiding pasting sensitive tokens/assertions into public tickets.
4. If an issuer or key changes outside workflow, treat it as an event requiring source-identity verification.
5. When compromise is suspected, temporarily suspend access per policy, revoke sessions, and coordinate with resource owners/B's contacts.

## 17. Design and deployment checklist

### Relationships and identities

- [ ] Partner is verified with `partner_id`, sponsor, contract, scope, status, and expiration date.
- [ ] Issuer/entityID maps to the right partner, never inferred from email or display name.
- [ ] Local principals bind to stable external subjects; account linking has an approval workflow.
- [ ] Joiner–Mover–Leaver event sources, accountable contacts, and review schedules exist.

### Federation and SSO

- [ ] OIDC/SAML trust is verified before opening to production.
- [ ] Signature, issuer, audience, timestamps, recipient/redirect, and flow conditions are checked.
- [ ] State/nonce/PKCE used where appropriate for OIDC; anti-replay, `InResponseTo`, and `SubjectConfirmation` for SAML.
- [ ] Processes exist for key/certificate rotation, IdP migration, metadata updates, and revoked trust handling.
- [ ] MFA, step-up, session management, and device/risk requirements align with protected data.

### Authorization and lifecycle

- [ ] Successful SSO does not auto-grant data rights; grants require sponsor/resource owner and explicit scope.
- [ ] Partner-IdP role mappings are controlled by A; self-elevation to admin is prevented.
- [ ] RBAC/ABAC enforces tenant, object, project, contract, and expiry at the backend.
- [ ] JIT/SCIM limits privileges, prevents recreating revoked users, and handles sync errors.
- [ ] Mover revokes old permissions, approves and verifies new permissions.
- [ ] Leaver handles principals, sessions, tokens, downstream grants, and related workload identities.

### Operations and verification

- [ ] Audits cover login, provisioning, trust changes, roles, reviews, and offboarding events.
- [ ] Reconciliation compares desired IAM permissions against actual permissions in target apps.
- [ ] Test cases cover cross-tenant access, invalid tokens/assertions, expired partners, and session revocation.
- [ ] Metrics track residual permissions, sync errors, and risk-based revocation latency.

## 18. Self-check

**Question 1.** Employee B signs in successfully via OIDC. Can they automatically view all of B's reports?

**Answer:** No. Application A must link the right principal and verify grants, memberships, contracts, project/tenant, action, and active conditions before allowing access.

**Question 2.** Why is the same email insufficient to merge identities from two IdPs?

**Answer:** Emails can change or be recycled and do not prove two issuers authenticated the same human. Verified linking and source-stable identifiers—such as `(iss, sub)` in OIDC—are required.

**Question 3.** SCIM set a user to inactive, yet the user can still use application A. What could be the causes?

**Answer:** Live application sessions, unexpired access tokens, resource servers not checking local state, or non-SCIM ACL rights not yet removed. Each layer must be checked and reconciled.

**Question 4.** An OIDC token has a valid signature, yet its audience is another application. What should application A do?

**Answer:** Reject the token because it was not issued for RP/application A; verifying the exact audience is a core requirement of token validation.

**Question 5.** B sends a group claim named `Global-Admin`. How should A handle it?

**Answer:** Do not auto-grant admin permissions. A applies mappings and approvals under its own control, restricts tenant/project/expiry, and grants privileges only with clear justification.

**Question 6.** After B changes IdP, should both old and new issuers remain permitted permanently to avoid disruption?

**Answer:** No. An approved transition window, controlled identity mapping, testing, monitoring, and revoking old trust when no longer needed are required.

**Question 7.** A user B has the viewer role yet requests a tenant C report. What determines the denial?

**Answer:** The backend must verify object ownership/tenant and the corresponding membership/grant. A generic viewer role is not enough to allow access to an out-of-scope object.

**Question 8.** When terminating the entire A–B relationship, why not just delete the SSO configuration?

**Answer:** Local sessions, grants, SCIM records, API clients, and direct permissions in target applications can remain. Verified offboarding is needed across partner, user, workload, and resource-server layers.

## Conclusion

**B2B federation** allows an organization to leverage a partner's **IdP and SSO** for authentication while retaining control over **local principals, RBAC/ABAC, tenant isolation, contracts, and resource authorization** on the resource owner's side. In **Joiner–Mover–Leaver** identity lifecycle management, federation must coordinate with **SCIM or provisioning, access reviews, auditing, session management, and deprovisioning** to prevent permissions from lingering after users change roles, leave companies, or end collaborations. A secure deployment always verifies the right authentication source, right person, right resource scope, and right timeframe.
