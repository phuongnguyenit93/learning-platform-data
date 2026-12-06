# Organizational Identity Integration and Single Sign-On

> **Chapter:** Identity and Access  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) is an internal product that helps developers self-create services, request compute/network/storage, deploy through paved roads, and find results in the service catalog. The platform must both reduce login friction and protect execution permissions on organizational resources.

## 1. The problem: sign in once, yet enforce exact permissions per action

A company has an enterprise login portal, an HR directory, multiple engineering teams, and systems such as source control, CI/CD, a service catalog, and cloud accounts. The **billing** team wants to open the developer portal, view the services they own, create a staging environment, and then use the CLI to check provisioning progress. They expect not to have to create a second password for the platform.

A seemingly simple requirement — **“Use corporate accounts to log in to the IDP”** — actually raises many questions:

- How can the portal trust that a user has been authenticated by the organization's identity system?
- If that person changes email, switches teams, or leaves the company, how do the service catalog and provisioner permissions reflect it?
- Is a user who logs in successfully allowed to create a production database or view another team's resources?
- What identity mechanism do the CLI, API, and GitOps automation use so they do not share passwords or long-lived tokens?
- When the SSO system fails, can the platform be recovered through a controlled channel?
- How do we avoid turning an employee's login account into default cloud admin privileges?

**Single Sign-On (SSO)** allows users to authenticate through an **organizational identity provider** instead of maintaining separate password stores for each application. However, SSO **does not solve authorization on its own**, does not automatically revoke issued sessions when an employee leaves, and does not prove that every API token belongs to the right audience.

In this lesson, it is important to distinguish two easily confused acronyms:

- **Internal Developer Platform (IDP):** an internal product providing developer experience, catalog, templates, self-service APIs, and provisioning.
- **Identity Provider (IdP):** a system that authenticates users and issues identities and organizational signals for applications.

The IDP integrates with an IdP; they are not the same component just because their acronyms look similar.

### Expected learning outcomes

Learners will be able to:

1. Distinguish authentication, SSO, identity lifecycle, authorization, session, and workload identity.
2. Design trust boundaries across the portal, identity provider, platform API, catalog, and provisioner.
3. Explain OIDC/OAuth 2.0 and SAML SSO at the level of flows, certificates/tokens, and verification points.
4. Choose appropriate session models for browsers, CLIs, and automation without leaking secrets.
5. Synchronize users/teams/roles and handle joiner–mover–leaver flows with SCIM/JIT or directory APIs.
6. Define least privilege, scoping by team/resource/environment, and approvals independent of login.
7. Build observability, error handling, IdP migration, break-glass access, and security/availability testing.

## 2. Concepts that must be separated

| Concept | Question it answers | Example in a developer platform |
|---|---|---|
| **Authentication (AuthN)** | Who is the user or workload really? | A user logs in with an enterprise account |
| **SSO** | Can a shared identity session be used to enter multiple applications? | The portal redirects the user to the IdP and receives the authenticated identity |
| **Federation** | By which protocol do two trust domains exchange identities? | The IDP trusts an IdP via OIDC or SAML |
| **Identity lifecycle** | Who gets created, updated, disabled, and deleted as an identity? | A departing employee is locked out and loses permissions |
| **Authorization (AuthZ)** | What can an authenticated principal do on which resource? | A team owner can view previews or request staging storage |
| **Role/group mapping** | How are organizational signals translated into product permissions? | The directory group `platform-operators` is granted limited operational permissions |
| **Session** | How does the browser maintain login state with the application? | The portal's session cookie expires or is revoked |
| **Delegation** | To what extent is an application allowed to act on behalf of a principal? | The portal calls the platform API with the appropriate permissions and audience |
| **Workload identity** | How does a process or job authenticate itself? | A CI runner receives a short-lived federated token to deploy |
| **Audit identity** | Can the person or automation making a decision be traced? | An operation ID links the requester, approver, and runner |

**Identity is not permission.** The fact that the IdP authenticates user `user-73` and states that they belong to the engineering department does not allow the IDP to conclude they may delete a database. The system must verify the **subject, action, resource, environment, and current policy**.

**A service identity in the catalog is not a credential.** `service://billing/invoice-api` is a logical product identifier; the runtime principal used to call cloud/APIs must be issued and verified through a separate workload identity mechanism.

### An example of permission boundaries

Someone on the billing team can:

- View the catalog and runbooks they are permitted to access.
- Create previews or apply staging compute changes within quota.
- Request a production database, subject to approval by an authorized reviewer.
- Not self-grant IAM admin permissions or read raw secrets/Terraform state simply because they logged in via SSO.

These rules belong to **IDP authorization**, not solely to the OIDC or SAML protocol.

## 3. Architecture for integrating identity with an IDP

A typical architecture has four layers: the **organizational IdP**, **developer-facing applications**, the **platform control plane**, and **resource provisioning backends**.

~~~mermaid
flowchart TB
    U["Employee / developer"] --> PORTAL["Developer portal / BFF"]
    U --> CLI["Platform CLI"]
    PORTAL --> AUTH["Organizational Identity Provider"]
    CLI --> AUTH
    PORTAL --> API["Platform API + session/token validation"]
    CLI --> API
    API --> DIRECTORY["Directory/group sync + owner registry"]
    AUTH --> DIRECTORY
    API --> POLICY["Policy engine: resource/action/environment"]
    API --> CATALOG["Service catalog + ownership"]
    API --> OPS["Operation store: request + approver + audit"]
    POLICY --> OPS
    OPS --> RUNNER["Privileged IaC/Cloud runner"]
    RUNNER --> CLOUD["Cloud / Kubernetes / managed service"]
    RUNNER --> INVENTORY["Resource inventory + observed state"]
    INVENTORY --> CATALOG
~~~

**Every arrow crosses a trust boundary**:

- The portal does not trust an `email` field sent directly by the browser; it only trusts an authenticated identity after validating the federation result.
- The platform API does not trust an `X-User` header coming from an unprotected client or a token with the wrong issuer/audience.
- The runner does not execute cloud admin commands just because an API request contains a valid service name; the control plane must authenticate and authorize the operation.
- The catalog may display metadata, but group membership, permissions, and ownership that affect security must be verified from authoritative systems.

### Sources of truth to distinguish

| Source | What does it own? | Should not be used instead of |
|---|---|---|
| Identity provider | Login fact, user principal, IdP session, MFA signals if supported | Deciding to delete a specific platform resource |
| Directory/HR/SCIM | Membership, employment status, groups, and organizational info | A valid access token at API call time |
| Platform identity mapping | External subject ↔ internal user ID mapping | User credentials |
| Service catalog | Services, team owners, lifecycle, resource relationships | Direct assertion that a group member has permissions without verification |
| Policy/authorization service | Principal/action/resource/context decisions | Login tool or password store |
| Operation/audit store | Who requested an action, who approved it, and the outcome | Current infrastructure state from the provider |

A good design **does not force developers to log in separately to Terraform, the cloud console, or the catalog** to perform standard operations. Instead, a product API with clear permissions operates runners using a separate automation identity.

## 4. Choosing OIDC, OAuth 2.0, or SAML for the right role

**OpenID Connect (OIDC)** is an identity authentication layer built on top of OAuth 2.0 flows, allowing applications to receive information about the signed-in user. **OAuth 2.0** is primarily an access delegation framework; an access token alone does not prove who is logged in unless the application checks its semantics and audience properly.

**SAML 2.0** is also a common choice for enterprise SSO; it passes signed assertions between an IdP and a Service Provider (SP) according to dedicated trust configuration. An organization may have to integrate SAML for legacy portals or when the IdP only offers that option.

| Criterion | OIDC | SAML 2.0 |
|---|---|---|
| Core data format | JWT/JSON and protocol endpoints | XML assertions and protocol bindings |
| Modern web apps | Common, well-supported across browsers and API ecosystems | Well-supported for SSO in enterprise environments |
| Tokens/metadata | ID token, discovery/JWKS, userinfo depending on design | Metadata and signing certificates, assertions/attributes |
| Stable identifier | Issuer + subject (`iss`, `sub`) | NameID/identifier per federation agreement; choose a durable format |
| Login flow | Authorization code with PKCE for suitable clients | SP-initiated or IdP-initiated depending on capabilities |
| Logout/session | Needs dedicated design for application/IdP sessions | Logout also has implementation-dependent limitations |
| API authentication | Requires an access token with suitable audience/scope | A SAML assertion is not a default API token |
| Provider change | Update issuer, discovery, client registration | Update metadata, trust, and certificates |

For modern portals and APIs, **OIDC is often a convenient choice**, but the decision must be based on the existing IdP, enterprise requirements, governance capability, consuming applications, and threat model. Do not claim SAML is insecure just because it uses XML; likewise, do not assume every OIDC integration is secure without verifying its parameters.

### Key OIDC terms

- **Relying Party (RP)/Client:** the application (portal/BFF) that wants to authenticate users via the IdP.
- **Authorization endpoint:** where the browser is redirected to sign in and consent according to policy.
- **Token endpoint:** where an authorization code is exchanged for tokens.
- **ID token:** authentication information about the signed-in subject intended for the client matching the audience.
- **Access token:** used to access a resource/API with the right audience and granted scopes; not treated as an ID token.
- **Refresh token:** can help obtain new tokens; a sensitive credential that must be managed with client, rotation, and policy controls.
- **JWKS/discovery:** metadata and public keys used to verify signatures and issuer per the IdP's mechanism.
- **Issuer (`iss`), audience (`aud`), subject (`sub`):** attributes that must be verified according to token type and contract.

## 5. OIDC authorization code + PKCE for the developer portal

A typical OIDC flow for a browser-based application starts when a user needs to access the portal:

~~~mermaid
sequenceDiagram
    participant User as Browser
    participant Portal as Developer Portal/BFF
    participant IdP as Organization IdP
    participant API as Platform API
    User->>Portal: Access page requiring authentication
    Portal->>Portal: Generate state, nonce, PKCE verifier/challenge
    Portal-->>User: Redirect to authorization endpoint
    User->>IdP: Sign in + MFA per policy
    IdP-->>User: Redirect to callback with code + state
    User->>Portal: Callback code + state
    Portal->>Portal: Validate state/correlation
    Portal->>IdP: Exchange code + PKCE verifier for tokens
    IdP-->>Portal: ID token and token response
    Portal->>Portal: Validate issuer, audience, signature, exp, nonce
    Portal-->>User: Set protected session cookie
    User->>Portal: Perform task in portal
    Portal->>API: Call API using appropriate identity/delegation
    API->>API: AuthN + AuthZ for resource/action
    API-->>Portal: Operation result or reasoned error
    Portal-->>User: Display result, catalog, and status
~~~

**PKCE** binds the authorization code exchange to the client that initiated the flow. **state** prevents request/callback mix-ups and CSRF during login; **nonce** binds the ID token to the authentication attempt as designed in OIDC. They serve distinct roles and do not replace each other.

### Validating the ID token at the RP

The RP should use a maintained OIDC library and verify at least the relevant properties:

1. **Issuer:** accept only the IdP/tenant issuer allowlisted for the application.
2. **Signature and algorithm:** verify the signature with a valid key and an allowed algorithm; do not unconditionally trust the algorithm declared inside the token.
3. **Audience/authorized party:** the ID token was issued for the appropriate client; if multiple audiences exist, apply the proper validation rules.
4. **Expiration/time:** the token is unexpired, and `iat`/`nbf` if used are reasonable within clock skew policy.
5. **Nonce:** matches the initiated login request when required by the protocol/flow.
6. **Session correlation:** the callback ties to the state, redirect URI, and initiated transaction.
7. **Subject:** derive internal user mapping from verified issuer + subject, not solely from name or email.

This is a conceptual checklist; exact requirements depend on client type, response mode, flow, implementation, and standard libraries. Do not hand-roll JWT verification by base64-decoding and trusting the payload.

### BFF and browser sessions

For a developer portal, a **Backend-for-Frontend (BFF)** architecture typically keeps sensitive access/refresh tokens on the server rather than exposing them to JavaScript running in the browser. The browser receives a **session cookie**; the backend performs token exchanges and calls downstream APIs appropriately.

Cookies can use attributes such as `Secure`, `HttpOnly`, and `SameSite` depending on navigation/SSO needs, along with CSRF protection for state-changing operations. An `HttpOnly` cookie **does not prevent CSRF on its own**; `SameSite` also has exceptions and limitations depending on deployment conditions. Appropriate session timeouts, session rotation, logout, and XSS protections are required.

A SPA using PKCE without a BFF can still be a valid option if designed for the right threat model, but care must be taken with token protection, storage, XSS, and never relying on client-side role checks as the final authorization gate.

## 6. OIDC configuration: environments and trust boundaries

A hypothetical portal configuration, **without real secrets or provider endpoints**, might look like:

~~~yaml
# Illustrative example: store only public values and secret references
authentication:
  protocol: oidc
  issuer: https://identity.example.org/organizations/company
  clientId: developer-portal
  redirectUris:
    - https://developer.example.org/auth/callback
  postLogoutRedirectUris:
    - https://developer.example.org/
  scopes:
    - openid
    - profile
    - email
  pkce: required
  session:
    idleTimeoutMinutes: 30
    absoluteTimeoutHours: 8
    cookie:
      secure: true
      httpOnly: true
      sameSite: Lax
  clientCredentialRef: secretref://platform/portal/oidc-client
~~~

The durations, URIs, clientId, and settings above are **illustrative values only**, not default recommendations for every organization. Depending on browser navigation, SAML/OIDC callbacks, and cross-site applications, cookie settings must be verified in the real environment. Client credentials, if required, must be stored in a secret manager with access controls and rotation; do not hardcode them in repository files or the catalog.

### Common misconfigurations

| Issue | What can happen | Control |
|---|---|---|
| Overly broad wildcard redirect URI | Codes/tokens get sent to untrusted pages | Exact, environment-specific URI allowlist |
| Trusting issuer from client parameter | Accepting tokens from fake or invalid tenants | Bind issuer/tenant to approved configuration |
| Not validating audience | API accepts tokens meant for another application | Verify `aud` and API scopes/permissions |
| Using email as primary key | Email changes, address reuse, or aliases mix up users | Stable issuer + subject |
| Client secret in Git | Credentials can be leaked, forked, or copied | Secret manager + rotation + scanning |
| Accepting ID token as API access token | API bypasses audience and token purpose distinction | Validate exact token type and resource server contract |
| Unprotected callback | Login CSRF, mix-up, replay, or open redirect | State, nonce, PKCE, issuer and redirect checks |
| Unbounded sessions | Sessions on old machines retain access too long | Session expiry, logout, revocation, and server-side permission checks |
| Trusting any group claim | A group from the wrong source becomes admin | Directory mapping, trust, versioning, and policy |

**Each environment may need its own client registration and redirect URIs.** Do not arbitrarily add staging test callbacks to production because permission/cookie/token boundaries can be widened.

## 7. SAML SSO: when the enterprise IdP uses assertions and metadata

A portal or gateway can integrate SAML 2.0 as a **Service Provider (SP)**, trusting an organizational **Identity Provider (IdP)** through configured metadata, certificates, and assertion conditions.

~~~mermaid
sequenceDiagram
    participant Browser
    participant SP as Developer Portal/SP
    participant IdP as Organization SAML IdP
    Browser->>SP: Open portal
    SP-->>Browser: AuthnRequest / redirect
    Browser->>IdP: Sign in and MFA policy
    IdP-->>Browser: SAML Response per binding
    Browser->>SP: POST assertion to ACS URL
    SP->>SP: Verify issuer, signature, audience, recipient, InResponseTo, time
    SP-->>Browser: App session cookie
~~~

This depicts a simplified **SP-initiated** flow; SAML has multiple bindings and deployment options. The key point is that the SP must properly verify trust and the assertion, rather than merely parsing XML to extract an email.

### Essential checks

- Response/assertion signatures and trusted certificates, applied in the exact element locations specified by configuration.
- Exact issuer and audience restriction matching the SP's entity ID.
- Recipient/ACS URL, destination, and `InResponseTo` verified according to the flow in use.
- Conditions such as `NotBefore`/`NotOnOrAfter` and replay detection.
- XML parsing hardened against element confusion or signature wrapping; do not write a custom security parser when vetted libraries exist.
- Stable NameID/identifier with explicit tenant/domain mapping.
- Metadata/certificate rotation procedures so certificate expiration does not lock out all employees.
- SP-initiated and IdP-initiated flows carry different assurance/correlation levels; choose and restrict them per the threat model.

If using a gateway that translates **SAML authentication into an app session/OIDC** for multiple products, protect the gateway as a critical trust boundary. Do not grant cloud admin rights to a gateway solely because it handles user authentication.

## 8. Durable identity: do not use email as the primary key

In an organization, an email can change due to name changes, domain migrations, mergers, or reassignment to another employee. Display names can also collide.

With OIDC, the **`issuer + subject`** pair can typically be used to map an external identity to a stable internal principal ID. With SAML, choose a stable identifier per the federation/IdP contract and manage it accordingly. Do not assume an email-formatted NameID is inherently durable.

Illustrative internal record example:

~~~yaml
apiVersion: platform.example.org/v1
kind: PlatformPrincipal
metadata:
  principalRef: user://internal/8b24a
spec:
  identities:
    - protocol: oidc
      issuer: https://identity.example.org/organizations/company
      subject: "00u-example-subject-73"
  profile:
    displayName: Nguyen A
    email: developer@example.org
  organization:
    status: active
    directoryRef: directory-user://employee-73
status:
  lastAuthenticatedAt: "2026-12-01T09:00:00Z"
  lastSynchronizedAt: "2026-12-01T08:45:00Z"
~~~

In practice, employee details and login timestamps are personal data: they require a defined processing purpose, visibility scope, retention, and audit controls. Do not expose full directory profiles in the service catalog when developers only need to see the owner team.

### Why is an internal principal ID needed?

- Preserves audit history when a user changes email.
- Connects requesters/approvers to approved operations.
- Manages multiple valid login methods without merging the wrong people.
- Handles ownership transfers and permission revocation.
- Prevents granting old permissions to someone assigned a recycled email address.

**Account linking** between two IdPs/tenants must never be performed solely based on matching emails. Proper verification workflows and authorization are required to prevent a user from an untrusted tenant from taking over an existing internal principal.

## 9. Group and team integration: what is the source of truth for permissions?

An enterprise may manage groups in a directory, but an **IdP group**, a **team in the service catalog**, and a **privileged role in the IDP** are three distinct entities.

Someone may belong to `engineering` yet only be allowed to apply changes to their own team's services; an SRE may be permitted to manage multiple services during an incident; a reviewer may approve budget changes without having permission to read secrets.

### Layered mapping

~~~mermaid
flowchart LR
    USER["OIDC/SAML principal"] --> DIR["Directory membership"]
    DIR --> TEAM["Verified team membership"]
    TEAM --> SERVICE["Catalog ownership edges"]
    USER --> ROLES["Platform-specific roles"]
    SERVICE --> POL["Authorization policy"]
    ROLES --> POL
    REQ["Action + resource + environment"] --> POL
    POL --> DECISION["Allow / Deny / Approval required"]
~~~

Data sources can complement one another, but an **authoritative source** must be defined for each relationship:

| Relationship | Suggested source | Risk to avoid |
|---|---|---|
| Employee active status | HR/directory authorized by the organization | Departed employees retaining valid accounts |
| Directory group membership | IdP/group directory or SCIM sync | Stale groups or claims missing members |
| Team membership in product | Controlled, synchronized team registry | Users self-declaring teams to gain permissions |
| Service owner | Verified catalog ownership | Anyone being able to edit the owner field |
| Environment role | Platform authorization policy | Staging admins getting elevated to prod admins |
| Emergency privilege | Time-bound break-glass workflow | Permanent admin privileges granted after an incident |
| Approval authority | Policy by resource, risk tier, separation of duties | Requesters self-approving destructive changes |

### RBAC and ABAC commonly work together

- **RBAC (Role-Based Access Control):** permissions attached to scoped roles, such as `service-maintainer` or `platform-operator`.
- **ABAC (Attribute-Based Access Control):** decisions also depend on team, environment, data class, resource owner, employee status, and action.
- **Ownership relationship:** a critical condition; permissions must never be inferred just because a team name matches an unverified resource label.

Conceptual pseudocode:

~~~text
authorize(principal, action, resource, context):
    require(principal.authenticated)
    require(principal.organizationStatus == "active")
    require(principal.membershipFreshEnoughFor(action))
    require(resource.ownerVerified)

    if action == "view":
        return policy.canView(principal, resource)

    if action == "provision":
        require(policy.teamOwnsService(principal, resource.serviceRef))
        require(policy.allowedEnvironment(principal, context.environment))
        return policy.evaluateQuotaAndGuardrails(resource, context)

    if action == "delete-production-data":
        require(policy.permitsRequest(principal, resource))
        return "APPROVAL_REQUIRED"  # data-owner + independent reviewer

    return "DENY"
~~~

This is an educational model, not a runnable policy engine. In a real system, decisions must output **Allow/Deny/ApprovalRequired**, reasons, policy version, attribute provenance, and access-controlled logging.

## 10. Group claims are not a complete directory

Some IdPs include group or role lists in tokens; others include only identifiers, cap the number of groups in claims, or require applications to call a directory API. You should not assume every access/ID token always contains complete membership data.

### Common pitfalls

- **Oversized tokens:** users belonging to many groups cause tokens to exceed header/cookie size limits.
- **Claim overage:** the IdP omits the full list; a token appears to be missing groups.
- **Stale membership:** a user is removed from a group, but an old session/token still carries the claim.
- **Group name changes:** mapping by display name breaks on renames or localization.
- **Role escalation:** wildcard mappings like `contains("admin")` can inadvertently match an unrelated group.
- **Cross-tenant confusion:** the same group name exists in two tenants with different permissions.

### Effective patterns

1. Map groups using **registered stable IDs and allowed issuer/tenant**.
2. Maintain a team registry or authorization service with **refresh/TTL** commensurate with risk.
3. For sensitive actions, check permissions on the backend using sufficiently fresh trusted data; do not trust UI roles.
4. Handle group overage or directory API failures explicitly; do not infer “belongs to no groups” or “belongs to all groups.”
5. Record the source and update timestamp for critical decisions.

**The absence of a claim does not automatically prove lack of permission**, yet when required data cannot be verified, the system must fail safely according to policy—typically **blocking privileged operations until verified**, while showing an actionable error message.

## 11. User provisioning: JIT, SCIM, and joiner–mover–leaver

SSO authenticates users when they sign in, whereas the **identity lifecycle** governs how profiles and permissions in the IDP are created, updated, and revoked.

### Two common approaches

- **Just-in-Time (JIT) provisioning:** creates an internal user record on first valid login; convenient for onboarding, but insufficient to immediately detect when someone leaves if they never log in again.
- **SCIM or directory sync:** organizational systems push/sync users, groups, and status to the IDP; useful for membership changes and revocations without waiting for the next login.

Both approaches can be combined. SCIM provides a user/group resource model and attribute sync, yet **SCIM itself is not a login mechanism**; using SCIM requires authenticating provisioning endpoints, controlling client permissions, enforcing replay/idempotency protections, handling paging/partial failures, and protecting PII.

### Three scenarios

| Scenario | What must happen in the IDP | Easily missed points |
|---|---|---|
| **Joiner:** new employee | Directory account active; SSO login; internal principal created/linked; valid groups mapped | Auto-granting admin roles based on email domain |
| **Mover:** team transfer | Membership/team ownership updated; old permissions evaluated/revoked; new ones granted per policy | Old sessions/tokens keeping old groups; service ownership not transferred |
| **Leaver:** offboarding | Account disabled; sessions/refresh tokens revoked where supported; API/CLI rights, approvals, and memberships handled | Issued tokens not yet expired; bots/service accounts still owned by the person |

### Deactivation status must propagate to permissions

When a user is no longer active, the IDP should:

1. Block new logins when the IdP/directory indicates the account is invalid.
2. Mark the internal principal disabled based on a trusted source.
3. Revoke platform-controlled sessions/refresh grants and prevent creating new sessions.
4. Require APIs to verify that the principal is currently active and check sensitive permissions at use time.
5. Review pending approvals, temporary access grants, and break-glass permissions.
6. Transfer ownership of resources/automation where the user was the sole owner to a valid team owner.
7. Retain audit logs per retention/policy rather than deleting traces of past actions.

**Disabling in the IdP does not necessarily invalidate every issued access token immediately** if resource servers validate offline and tokens have not expired. This is why token TTLs, revocation/introspection, or risk-appropriate principal/authorization checks are required.

### Avoiding account takeover via email reuse

If a former employee's email is assigned to a new hire, the internal principal must not automatically transfer along with the email. A stable external subject and clear account linking/termination procedures are required.

## 12. Sessions, logout, and MFA: conditions that actually need governance

Successful SSO integration does not mean the platform has secure session management. The portal may maintain its own session, the IdP maintains a shared login session, the CLI holds tokens, and APIs accept access tokens with varying lifetimes.

### Multi-session model

~~~mermaid
flowchart TB
    LOGIN["IdP SSO session"] --> PORTAL["Portal application session"]
    LOGIN --> OTHER["Other enterprise apps"]
    PORTAL --> API["Platform API authorization"]
    CLI["CLI token / device authorization"] --> API
    BOT["Workload token"] --> API
    API --> PERM["Policy evaluation + directory freshness"]
~~~

**Logging out of the portal** usually ends the application session, but does not by default log the user completely out of the IdP or all other SSO apps. Conversely, logging out at the IdP does not always destroy the portal's session cookie immediately without proper integration. Front-channel/back-channel logout, session invalidation, and token revocation must be designed according to what the IdP and clients actually support.

### At which layer does MFA apply?

An organization may configure MFA or phishing-resistant authentication at the IdP based on conditional access policies. The IDP needs to determine:

- Must the user complete MFA at sign-in?
- Do high-risk actions (deleting prod data, changing network policy, privileged approvals) require **step-up authentication** or recent re-authentication?
- Can authentication context/`acr`/`amr` signals from the IdP be trusted, and what do they mean in that specific implementation?
- How often must sessions revalidate? Which employee status or permission changes must restrict an active session?

**Seeing an `amr: mfa` claim in a token is not enough without verifying the token, issuer, session freshness, and how the IdP defines that signal.** For sensitive actions, policies must evaluate trust and recency, not merely check an arbitrary string.

### Parameters requiring reasoned decisions

| Parameter | Design question |
|---|---|
| Idle session timeout | How long can a user be inactive before needing to sign in again? |
| Absolute session lifetime | Maximum lifetime of an application session regardless of activity? |
| Token lifetime | How long should an access token live for the corresponding API risk? |
| Refresh token policy | Are rotation, reuse detection, and revocation enforced? |
| MFA freshness | How long is step-up valid for high-risk actions? |
| Device trust | Are managed devices or posture checks required? |
| Concurrent sessions | Can other sessions be listed and revoked? |
| Logout scope | Portal-only or federated logout where supported? |

**There is no single TTL suitable for every system.** Decisions must reflect sensitivity, misuse detection capability, IdP support, developer needs, and organizational policy.

## 13. Separating API authorization from portal sessions

The portal may use a session cookie; the platform API must check **identity and permissions on the server side** for every critical operation. Never rely on button visibility in the frontend as the final barrier.

### Resource-scoped authorization pattern

~~~http
POST /v1/services/invoice-api/environments/production/resources
Authorization: Bearer <access-token-for-platform-api>
Content-Type: application/json

{
  "capability": "managed-database",
  "profile": "production-standard",
  "reason": "Capacity growth"
}
~~~

The token in the example is a placeholder, **not a real token**. If the application uses a session cookie/BFF, the browser can talk only to the BFF, while the BFF uses appropriate tokens/delegation to call the API; avoid forcing the browser to handle raw bearer tokens.

The API should validate step-by-step:

1. The token/session was issued by a trusted issuer/source for the right audience/API.
2. The token is unexpired, with valid signature/type and security conditions.
3. The principal is currently active at the required freshness level.
4. Permissions on the service/environment/resource are verified; groups/roles are not spoofed.
5. Capability, quota, and policy permit the intended action.
6. For changes requiring approval, the approval for the exact plan/resource/approver remains valid.
7. The runner is invoked only after the decision has been persisted and traced.

### Do not confuse `ID token` with `access token`

An ID token proves login to the client; APIs must accept **an access token intended for that API or an app session trusted by the backend**. Using the portal's ID token as a bearer token for every backend can cause audience errors and confused deputy issues. Even with JWT access tokens, the server must verify issuer, signature, audience, expiry, and relevant claims—never just decode to read `sub`.

### Scope is not permission over every resource

A scope like `infrastructure.write` may only indicate the token is permitted to **request operations in that category**; the API must still check whether the caller has rights on `service://billing/invoice-api`, the production environment, and that specific operation. Never infer from a broad scope that the caller may delete any organizational resource.

## 14. CLI login: developers should not copy long-lived tokens

In an IDP, developers frequently run terminal commands to create previews, view logs, request environments, or update resources. The CLI must **authenticate organizational users** without asking for passwords directly in the CLI, storing enterprise client secrets on personal laptops, or copying tokens out of the developer portal.

### Integration methods by client type

| Method | When suitable | Controls needed |
|---|---|---|
| **Authorization code + PKCE** | CLI can open a browser and receive a local redirect per client design | State, PKCE, redirect/callback security, loopback handling |
| **OAuth 2.0 device authorization** | CLI cannot conveniently open a browser/callback | Display user code, domain verification, anti-phishing, polling/rate limits |
| **Token from a trusted helper/credential broker** | Enterprise already operates a CLI login broker | Scope, audience, storage, rotation, revocation |
| **Personal access token (PAT)** | Some legacy systems require manual tokens | Minimal scope, TTL, rotation, not used as default |
| **Direct username/password** | Generally unsuitable for modern IDPs | Password theft risk, bypasses MFA/conditional access |

### Device authorization flow

~~~mermaid
sequenceDiagram
    participant CLI as Platform CLI
    participant AS as Organization Authorization Server
    participant User as Developer Browser
    participant API as Platform API
    CLI->>AS: Start device authorization
    AS-->>CLI: device_code, user_code, verification_uri
    CLI-->>User: Instruct to open URI + enter code
    User->>AS: Complete SSO and confirm app/request
    AS-->>User: Authorization status
    CLI->>AS: Poll token endpoint per interval
    AS-->>CLI: Access token upon completion
    CLI->>API: Call API with correct audience/scope token
    API->>API: Verify AuthN + resource AuthZ
    API-->>CLI: Operation ID / result
~~~

Here `device_code` and `user_code` serve different purposes. **A user code is not a password** and must be confirmed on a trusted domain page to prevent attackers from tricking users into entering a code from an attacker-initiated session. The CLI should clearly display the exact application, organization, and operation being approved when supported, avoiding vague prompts.

### Protecting CLI tokens

- Store only in workstation platform-appropriate credential storage; never write plaintext into repos or public dotfiles.
- Prefer short-lived tokens and restrict refresh tokens; if refresh tokens exist, enforce rotation, revocation, and reuse detection.
- Never print bearer tokens to stdout, shell history, debug logs, or issue attachments.
- Separate dev/staging/prod profiles and avoid reusing one API's token for another backend.
- When tokens expire or a user is deactivated, the CLI should display a re-login path and actionable error.
- Support app-scoped `logout`; do not promise global IdP session revocation when the mechanism does not support it.

A CLI can display `whoami`, active organization/tenant, token expiry/scope summary, and service permissions to reduce production mistakes, without exposing raw secrets.

## 15. Automation identity differs from employee identity

SSO primarily addresses **interactive users**. CI runners, GitOps controllers, scheduled jobs, service template publishers, and IaC provisioning backends require separate **non-human identities**.

### Common cases

| Principal | Task | Suitable trust mechanism |
|---|---|---|
| Employee on portal | Choose template, browse catalog, request resources | OIDC/SAML SSO + portal session |
| Developer via CLI | Call self-service API | Interactive OIDC/device flow + audience-scoped token |
| GitOps pipeline | Submit desired revision or request apply | Workload identity federation or short-lived automation credentials |
| IaC runner | Create/modify cloud resources per approved plan | Operation-scoped provider role/identity |
| Catalog synchronizer | Update metadata from trusted sources | Service principal with write rights to the right resource namespace |
| Resource controller | Reconcile desired and actual state | Service identity with least privilege in account/namespace |

**Never use an employee's SSO account as the identity for a production pipeline.** When that person switches teams or leaves, automation will break or continue running with hard-to-audit permissions. Use a dedicated service principal with a team owner, TTL, workload attestation, and rotation procedures.

### Workload federation and short-lived credentials

A standard workflow can:

1. CI/CD issues a token attesting that the job/repository/ref was verified by a trusted system.
2. The platform authorization broker verifies issuer, audience, subject, workload claims, and deployment environment.
3. The broker issues a short-lived credential/token scoped to the platform API or provider as approved.
4. The runner fetches the resource/plan from the control plane, checks policy, and writes audit logs.
5. After the operation, the credential expires or is revoked via the appropriate mechanism.

~~~mermaid
flowchart LR
    CI["CI/GitOps trusted runner"] --> ASSERT["Job identity assertion"]
    ASSERT --> BROKER["Token exchange / trust broker"]
    BROKER --> POLICY["Check repo, ref, environment, approval"]
    POLICY --> TOKEN["Short-lived scoped identity"]
    TOKEN --> API["Platform API"]
    API --> OPS["Approved operation"]
    OPS --> RUNNER["IaC runner identity"]
    RUNNER --> CLOUD["Provision resource"]
~~~

An automation token does not automatically represent an approver. Audits should distinguish **requestedBy** (person/PR), **approvedBy** (authorized reviewer), **executedBy** (runner), and **sourceRevision**.

### When federation is not yet available

Some legacy backends may require credentials stored in a secret manager. In such cases, restrict scope, enforce rotation, audit access, set TTLs, or use ephemeral issuance if available. Never commit long-lived passwords into repositories simply because user SSO has been rolled out.

## 16. SSO and authorization for high-risk actions

Logging in successfully does not entitle someone to provision a production database, raise budget quotas arbitrarily, or alter another team's IAM policy.

### Sample permission matrix

| Action | Service developer | Service owner | Platform operator | Data/security approver |
|---|---|---|---|---|
| View permitted catalog entries | Yes | Yes | Within job scope | Within job scope |
| Create service from template | Per team/policy | Yes | Per duty | Usually not needed |
| View infrastructure preview | Within service | Within service | Within support scope | Per approval |
| Apply low-risk staging | Self-service allowed | Self-service allowed | Yes | Usually not needed |
| Create production database | Request via workflow | Allowed to request | Per policy | Approval may be required |
| Delete production data | Not automatic | Request per role | Only via workflow | Independent approval when required |
| View raw IaC state/secrets | Not by default | Not by default | Only when authorized | Specialized privilege |
| Force-unlock or break-glass | No | No | During approved incident | Oversight/audit |

This table is a **policy example**, not a mandatory rule for all organizations. Separation of duties can be applied: a requester must not self-approve a data-destructive plan they initiated when policy requires an independent reviewer.

### `ApprovalRequired` semantics

When policy requires approval, store a decision record binding:

- `ResourceRef`, `serviceRef`, environment, and tenant.
- Request revision, plan ID/digest, and expected impact.
- Identity of the requester, approver, and authorizing authority.
- MFA/step-up requirements or membership freshness if needed.
- Expiration, justification, and preconditions that must hold before apply.

If the plan changes, an old approval must not be reused for a different action just because the requester is still signed in via SSO. **Human authentication and change approval are two independent events.**

### Revalidation right before apply

Between login and backend execution, a user may lose permissions, ownership may transfer, or the plan may go stale. The control plane must revalidate authorization, approvals, state/policy versions, and actor status for critical actions—not rely solely on the decision from the start of the request.

## 17. Organizations with multiple tenants, domains, or IdPs

An enterprise may include subsidiaries, acquired companies, partners, or contractor accounts. This is where verifying issuer, subject, and tenant becomes critical.

### Federation options

- **Single primary organizational IdP:** the portal trusts one issuer/domain per policy.
- **Multiple allowlisted IdPs:** each tenant has its own trust configuration, group mapping, and policy.
- **Identity broker:** an intermediary component authenticating against upstream IdPs and issuing normalized subjects to the portal.
- **External collaborators:** partner accounts granted bounded scope and explicit expiration rather than default employee status.

### Cross-tenant risks

| Mistake | Consequence | Mitigation |
|---|---|---|
| Allowing any issuer on the Internet | External tenant users access the portal | Issuer/tenant allowlist and exact trust config |
| Mapping users by matching email | Account takeover on collision or address reuse | Issuer + subject + verified linking |
| Mapping groups by display name | Another tenant's group becomes admin | Stable group ID + tenant scope |
| Using one shared role for all cloud accounts | Contractors reach production resources | Tenant/environment isolation and policy |
| Allowing caller to override `organizationId` in request | Cross-tenant privilege escalation | Derive tenant from verified identity and relationships |
| Accepting unverified issuer aliases | Token mix-up, misrouting | Validate exact issuer per configuration |

### M&A and identity provider changes

When a company changes IdPs or merges directories, external `iss + sub` values may change. Never auto-merge two users solely because their emails match. Follow a migration procedure with an owner, verified mapping, audit trail, controlled dual-running if permitted, permission checks, and a rollback plan.

A **stable internal principal ID** preserves operation and approval history across external federation changes, provided linking a new external identity passes strict identity verification.

## 18. Protecting SCIM and directory synchronization flows

SCIM/directory sync can create and update users/teams in the platform. This is a **highly sensitive permission-changing path**: a forged record could add an account to the platform operators group.

### Provisioning endpoint permissions and protections

- Accept only organization-authorized clients authenticated via proper credentials or mechanisms.
- Scope endpoints to the tenant and the set of users/groups the client actually owns.
- Validate schemas, immutable identifiers, parent relationships, and membership changes.
- Prevent duplicates/retries: the same event must not create two internal principals or duplicate groups.
- Handle out-of-order events: a user deactivation must not be overwritten by a stale “active” event.
- Log event ID, source, operation version, connector administrator, and outcome; avoid logging unnecessary PII.
- Run periodic reconciliation to recover from dropped webhooks/events.
- Allow quarantining conflicting records for review before they affect production permissions.

### When group sync fails

Suppose a user is removed from `platform-operators` in the directory, but the SCIM connector fails for an hour. If policy relies on a stale cache without freshness requirements, that user can still perform privileged actions.

For high-risk operations, the IDP should enforce rules such as “membership must be verified fresh enough” or query the authoritative source directly rather than preserving old permissions indefinitely. However, calling the directory API on every request can add latency and hurt availability; design explicit cache TTLs, revocation paths, and risk-based checks.

### When the IdP omits full groups

A group sync failure must not cause the platform to auto-create admin accounts or fall back to an unverified “fallback owner.” Surface a state such as `IdentityDataIncomplete` or an equivalent error code, restrict actions depending on the missing attributes, and indicate how to repair the connector.

## 19. Handling IdP incidents, SSO outages, and controlled recovery

Centralized SSO delivers a unified experience, yet an IdP outage can affect the entire developer portal. To operate as an internal product, the IDP needs an **availability and recovery plan**.

### Distinguishing common failure modes

| Scenario | Symptoms | Appropriate response |
|---|---|---|
| IdP login endpoint outage | New users cannot complete login | Alert, dependency status page; do not disable security checks |
| Temporary JWKS/discovery error | Unable to fetch new metadata/keys | Safe cache/refresh policy; do not disable signature verification |
| Certificate/key rollover | New tokens/assertions fail verification | Check trust config, overlap rotation, rollback |
| SCIM sync lag | Memberships update slowly | Alert on stale identity data, tighten high-risk checks |
| Portal session store outage | Logged-in users hit session errors | Restore session store; do not issue arbitrary tokens |
| Directory API rate limit | Authorization membership lookups time out | Retry/backoff, risk-bounded cache; do not fail-open privileged rights |
| Federation tenant mismatch | User routed to wrong organization | Block login, inspect issuer/tenant routing |
| IdP/portal logout out of sync | User still has a session in one place | Display session scope, perform revocation where supported |

**Never disable MFA, skip signature verification, or accept any issuer just to get logins working again.** These actions alter critical trust boundaries.

### Emergency access (break-glass)

An organization may need an **emergency operator principal** when the corporate IdP is down, but an uncontrolled local admin account is not an acceptable shortcut.

Break-glass design may require:

1. A designated owner and bounded environment/resource scope.
2. Protected emergency credentials/authentication methods tested periodically.
3. Activation tied to an incident, justification, accountable person, and risk-appropriate approval.
4. Short-TTL sessions and least privilege; never unlimited cloud permissions.
5. Separate logging/auditing, alerts upon activation, and two-person oversight where appropriate.
6. Revoking and rotating credentials after the incident; reviewing every change made.
7. Recovery drills that do not compromise production data safety.

Not every company needs an IDP-managed IdP bypass mechanism. An organization's identity system emergency access or approved operational procedure may be used instead. What matters is that **resilience is never traded for an uncontrolled backdoor**.

## 20. IdP migration, key rotation, and trust changes

The SSO integration lifecycle covers both initial setup and ongoing operations: certificate rotation, key rollover, client secret rotation, domain changes, IdP replacement, and application upgrades.

### OIDC and SAML rotation

- OIDC: watch JWKS caching, key IDs, issuer metadata, client credentials, and accepted algorithm policies.
- SAML: metadata, signing certificates, entity IDs, ACS endpoints, and certificate overlap plans during transitions.
- Portal/session: cookie signing/encryption keys, active sessions, refresh grants, and logout behavior.
- CLI/automation: issuer/audience/client registrations and unexpired sessions.

An improper key rotation can log out every developer or cause APIs to reject valid tokens. Conversely, trusting old and new keys concurrently for too long extends the window for a compromised key. Establish a **rotation policy based on risk, validity windows, and detection capability**.

### Changing IdPs while preserving audits and permissions

~~~mermaid
flowchart TD
    A["Inventory apps, issuers, clients, groups, roles"] --> B["Design trust/mapping and policy migration"]
    B --> C["Pilot with test internal principals"]
    C --> D["Conformance tests: login, role, CLI, logout, MFA"]
    D --> E["Controlled dual trust or planned cutover"]
    E --> F["Reconcile stable principal IDs and memberships"]
    F --> G["Verify authz, deprovisioning, audit continuity"]
    G --> H["Revoke old trust/client credentials on schedule"]
    H --> I["Monitor incidents and close migration"]
~~~

Do not enable dual trust without safeguards against improper account linking. Each phase requires visibility into active users, privileged groups, API consumers, service principals, and a rollback runbook.

### Specific to developer platform SSO

A login outage may prevent creating new resources, but should not automatically cause **running production workloads** to lose runtime access if they use properly designed, separate workload identities. This is a key benefit of separating workforce SSO from workload credentials.

## 21. Audit, privacy, and observability

Authentication and authorization require observability, yet logs can contain personal data and sensitive information. The design must balance incident investigation with privacy and organizational retention policies.

### What events should be recorded?

| Event | Suggested attributes | Avoid |
|---|---|---|
| Login success/failure | Correlation ID, issuer, internal principal ref, client, reason | Raw passwords, codes, ID/access/refresh tokens |
| MFA/step-up result | Context ID, method category, time, decision | Secrets used to prove MFA |
| Session created/revoked | Session reference, client, expiry, reason | Full cookie values |
| SCIM user/group update | Source, version, principal/team refs, change type | Full unnecessary HR records |
| Authorization decision | Principal, action, resourceRef, environment, policy version, allow/deny | Request secrets or raw IAM state |
| Approval action | Requester, approver, plan digest, timestamp, evidence reference | Approver tokens |
| Automation execution | CI identity, repo/ref, operation ID, runner ID | Cloud credentials |
| Break-glass | Incident ID, who/what/when, duration, audit outcome | Authentication material |
| IdP trust rotation | Operator, configuration version, effect, rollback | Private keys |

Use a **stable internal principal ID** to link audit trails across email changes and IdP migrations; restrict employee identity visibility to authorized roles. Retention, retrieval, and deletion of personal data must comply with organizational policy and applicable law.

### Tracing from login to provisioning

~~~text
authentication_event_id
  -> principalRef + sessionRef
  -> platform_request_id
  -> serviceRef / environmentRef / resourceRef
  -> authorization_decision + policy_version
  -> plan_digest + approval_decision
  -> operation_id + execution_identity
  -> provider_result + verified_conditions
  -> catalog_inventory_update
~~~

**Never store raw tokens in traces.** Use correlation IDs, opaque references, and appropriate metadata for investigations.

### What developers see in the UI

The portal should reveal only an appropriate level of detail: who the owner team is, permission requirements, “permission required” status, and support channels. It does not need to list everyone else's directory memberships or token claims. For unauthorized requests, state the resource/action and how to request access without exposing another team's topology.

## 22. Threat model: attack vectors to control

When integrating SSO and privileged APIs, evaluate scenarios where an attacker controls a browser, session, token, or input metadata.

| Threat | Scenario | Core mitigation |
|---|---|---|
| **Phishing/cookie theft** | User signs in to a spoofed page or session is stolen | Phishing-resistant MFA where appropriate, cookie/session protection, training |
| **Authorization code interception** | Code is redirected to another client | PKCE, exact redirect URI, state/correlation |
| **Login CSRF/mix-up** | Callback binds wrong user or issuer | State, nonce, issuer validation, session binding |
| **Token substitution** | ID token used as API bearer token | Validate token purpose, audience, issuer |
| **JWT validation error** | Decoding payload and trusting role/issuer | Signature, algorithm, key validation, time checks |
| **XML signature wrapping** | SAML parser reads the wrong element | Vetted SAML library, signature/element validation |
| **Group-based escalation** | User self-declares `platform-admins` in request | Mapping from trusted source, server-side policy |
| **Confused deputy** | Broadly privileged cloud controller acts for another team | Service ownership + resource authorization before invoking runner |
| **Cross-tenant collision** | Matching email from external tenant maps to existing user | Stable issuer+subject and verified account linking |
| **Stale privilege** | Departed user still holds valid token/role | Deprovisioning, revocation, TTL, freshness checks |
| **Refresh token leakage** | Long-lived credential exposed in browser/logs/repos | Token handling, storage, rotation, auditing |
| **SCIM connector compromise** | Attacker adds member to operators group | Scope provisioning client, detection, approval, and reconciliation |
| **Break-glass misuse** | Emergency admin without expiration | TTL, dual control, audit, post-incident review |
| **API authorization bypass** | UI hides button, but API still allows delete | Backend policy per action/resource |
| **Privilege inheritance across environments** | Staging permissions accepted for production | Environment-specific policies and credentials |

### An overarching invariant

**Never treat “SSO login success” as a blank check for subsequent operations.** The platform must verify the session, authoritative organizational signals, contextual permissions, and resource state for each applicable action.

### Protecting credentials in development environments

- Never post session cookies/tokens in issue trackers, PRs, or chat.
- Never configure wildcard CORS with credentials on the portal/API.
- Never allow browser redirects to unallowlisted URLs after login.
- Never embed application secrets in frontend bundles.
- Never log full HTTP `Authorization` headers by default.
- Never grant cloud admin rights to a service merely because it shares a namespace with the portal.

These items must be tested, not merely written down in documentation.

## 23. Rollout roadmap for IDP SSO integration

A platform team can introduce SSO to the product in phases:

### Phase A — Understand identity sources and requirements

- Identify the corporate IdP and permitted domains/tenants.
- Gather MFA, conditional access, contractor, and external collaborator requirements.
- Inventory all clients: portal, API, CLI, GitOps/CI, and admin tools.
- Establish sources of truth for users, groups, teams, service owners, and approvals.
- Classify resource and environment sensitivity; write the threat model.

**Outputs:** Trust boundary matrix, identity provider registrations, and principal/action/resource map.

### Phase B — Portal login integration

- Register OIDC or SAML client/SP per the chosen protocol.
- Configure exact callback/redirect URIs, trust keys/certificates, and secret handling.
- Implement session cookie/BFF and callback validation.
- Map issuer+subject to internal principals.
- Handle login errors with clear messages that do not leak sensitive info.
- Implement session expiration, logout, and MFA policies.

**Outputs:** Working portal SSO with approved test accounts, auditing, and callback/session protection.

### Phase C — Organizational sync and policy

- Integrate SCIM/directory or JIT with authoritative membership sources.
- Map group IDs to explicit, versioned, owned teams/roles.
- Bind permissions to resource/action/environment rather than global roles alone.
- Separate service owners, approvers, and operators.
- Test joiner/mover/leaver flows, missing directory data, group overage, and tenant mismatch.

**Outputs:** Team-accurate self-service permissions with working revocation.

### Phase D — CLI, API, and automation

- Onboard the CLI to OIDC auth code + PKCE or device authorization depending on client.
- Have APIs verify access token audience, expiry, issuer, and authorization.
- Set up workload federation for GitOps/CI, runners, and catalog sync.
- Separate robot identities from human SSO and attach owners and rotation.
- Trace requester, approver, and executor for every operation.

**Outputs:** Consistent identity/permissions across portal, CLI, and API; automation without human passwords.

### Phase E — Production operations

- Monitor login/error/session metrics, group sync lag, and authorization denials.
- Build runbooks for IdP outages, key rollovers, expired SAML certificates, and SCIM drift.
- Test break-glass access per organizational policy and monitor activations.
- Periodically review least privilege and privilege creep.
- Rehearse IdP migrations or client key rotations in staging/test environments.
- Set SLOs, user support paths, and developer experience feedback loops.

**Outputs:** SSO operated as a platform capability, not just a “Login with company account” button.

## 24. Test matrix for identity and SSO integration

A solid test suite must prove both that **authorized users reach the right places** and that **unauthorized users cannot cross trust boundaries**.

| Scenario | Expected result |
|---|---|
| OIDC login with valid issuer/client | Portal session created, internal principal mapped accurately |
| Token from untrusted issuer/tenant | Login/API rejected |
| ID token missing or wrong audience | Valid session not created |
| Expired token / invalid signature | Rejected; verification not bypassed |
| Callback with wrong state/nonce | Rejected; not bound to wrong session |
| Mismatched redirect URI | Blocked |
| SAML assertion with wrong recipient/audience/time | Rejected |
| SAML signing cert expired/changed | Proper error surfaced; rotation runbook resolves it |
| User changes email with same stable subject | Internal principal/audit/ownership preserved |
| Recycled email with new subject | Does not inherit old permissions/identity |
| First-time JIT login | Principal created with minimal rights, not auto-admin |
| SCIM adds user/group | Idempotent mapping in the right tenant |
| SCIM deactivates user | Blocks new logins/actions; sessions/permissions handled per policy |
| Mover leaves privileged team | Old rights revoked within published latency |
| Missing/overage group claims | Does not auto-grant high rights; handled via trusted source |
| User views another team's resource | API denies or exposes only permitted metadata |
| Staging developer requests prod delete | Cannot bypass policy solely due to SSO success |
| User supplies `approvedBy` or `role=admin` | Not treated as authority |
| CLI device flow unapproved/expired | CLI receives no token; safe retry guidance shown |
| CLI token intended for another API | Platform API rejects wrong audience |
| Automation using personal account | Violates policy / insufficient deploy rights |
| CI token for wrong repo/ref/environment | Federation/broker rejects |
| Session cookie missing CSRF protection | Test catches exposure and protection is enforced |
| Portal logout and session reuse | App session invalidated; logout scope clearly stated |
| IdP key rollover | Valid new tokens accepted per trust policy without disabling verification |
| Directory outage | High-risk actions fail safely and explain the cause |
| Break-glass activation | Linked to incident, TTL, bounded rights, alert, audit, and revocation |
| Raw token in logs | Checks confirm filtering/absence |

### Test layers

1. **Unit tests:** issuer/subject mapping, group roles, policy decisions, session state.
2. **Contract tests:** OIDC/SAML claims, error handling, directory/SCIM schemas and versions.
3. **Integration tests:** real login against a test IdP environment, MFA/callback/logout/session, and API access.
4. **Security tests:** token substitution, audience mismatch, CSRF, SAML wrapping, spoofed groups, cross-tenant checks.
5. **Deprovisioning tests:** joiner/mover/leaver, SCIM races, dropped events, stale membership.
6. **Failure-injection:** IdP timeout, JWKS caching, key rotation, session store outage, directory rate limits.
7. **End-to-end tests:** same principal via portal and CLI creates staging resources while production is blocked or requires approval per policy.

Never test destructive actions on real production resources. Use sandboxes, test accounts, simulated resources, or non-sensitive data while verifying denials at the exact trust boundaries.

## 25. Measuring developer experience and security effectiveness

SSO is part of product experience: if login is slow, permissions are confusing, or the CLI constantly prompts for tokens, developers will fall back to out-of-band workarounds. Measure both convenience and security.

| Metric | Suggested definition | Improvement action |
|---|---|---|
| **SSO login success rate** | Rate of valid logins completing per app/client | Fix redirect, issuer, cert, and browser issues |
| **Login latency p50/p95** | Time from start until portal holds a valid session | Improve callback handling, IdP dependency, and session store |
| **CLI auth completion rate** | Rate of device/PKCE flows completing properly | Improve UX, codes, timeouts, and guidance |
| **Identity mapping errors** | Rate of logins mis-mapped or failing principal mapping | Fix account linking and directory sync |
| **Group sync freshness** | Lag from directory change to updated IDP permissions | Reduce stale privileges |
| **Deprovisioning latency** | Time from disable event until actions are blocked | Control leaver risk |
| **Authorization denial quality** | Share of denials with clear reason and access request path | Reduce support tickets |
| **Privileged role review coverage** | Share of privileged roles reviewed on schedule | Curb privilege creep |
| **SSO/IdP availability impact** | Portion of time login/API fails due to identity dependency | Improve resilience and runbooks |
| **Break-glass activation** | Frequency, cause, duration, and audit findings | Detect abuse or availability gaps |
| **Support tickets about access** | Tickets caused by login, membership, tokens, or ownership | Improve self-service support |
| **Developer satisfaction** | Ease of signing in, understanding rights, and using CLI | Measure internal product value |

### Distinguishing “cannot log in” from “not permitted”

When a user logs in successfully but lacks permission to create a prod database, that is a **policy-correct authorization denial**, not an SSO failure. Conversely, a token with the wrong issuer is an **authentication failure**, not a missing role.

If dashboards lump both together as “login error,” operators will not know whether to fix the IdP, team mapping, authorization service, or help users request access.

### SLOs must reflect real services

A target like “99% of valid logins complete within an agreed threshold” is an **example of how to frame an SLO**, not a universal standard. Segment by browser, CLI, region, IdP, tenant, and upstream health. Never optimize latency by disabling MFA or skipping signature checks.

## 26. Practical scenario: switching teams while a database approval is pending

Assume an internal IDP with:

- An organizational IdP supporting OIDC and SCIM group sync.
- Team **billing** owning `service://billing/invoice-api`.
- Team **platform-ops** holding limited IaC operation rights.
- Developer **user-73**, formerly a billing member, logged in to the portal via SSO.
- A production database request for `invoice-api` in `AwaitingApproval`.
- Before approval, `user-73` transfers to the analytics team. The directory updates group membership, yet the portal session remains valid.
- A CI workflow in the billing repository continues deploying via workload identity federation.

### Questions

1. Why does an active SSO session **not prove `user-73` still has rights** on `invoice-api`?
2. During a team transfer, which relationships and roles must be synced and revalidated?
3. If an old ID token still carries the billing group, how should the API handle it once the directory has changed?
4. Should an approval granted by an authorized reviewer prior to the transfer stay valid? What conditions govern that?
5. Should the CI workflow stop solely because the repository creator changed teams?
6. If `user-73` tries calling the API with the portal's ID token instead of an audience-correct access token, how should the API respond?
7. How do you preserve operation audits without granting old rights to a new person assigned the recycled email?
8. When SCIM sync temporarily fails, what freshness policy should govern production delete/provision operations?
9. How should the portal display explanations and the path to request access again?
10. Which tests verify that permissions are revoked before apply?

### Analysis guide

**Authentication:** SSO confirms `user-73` as a principal; it does not confirm current rights on billing services. APIs must use the stable internal principal plus sufficiently fresh membership/authorization data and the resource/action context.

**Authorization:** After transferring teams, billing permissions may be revoked. If a request is awaiting approval, the IDP must evaluate policy: a validly created request might proceed under a new owner per workflow, or be canceled/re-authorized. **There is no single universal rule** that every approval auto-expires or auto-persists; it must be explicitly defined, enforced, and audited. Sensitive changes require revalidating rights and approvals before apply.

**Automation:** CI uses its own workload identity bound to the repository/service/environment and organizational policy. Do not tie operations to personal SSO accounts. When a service owner transfers teams, repository/CI admin permissions must be reviewed, but runtime/workload identities do not automatically revert to that employee's account.

**Tokens:** The platform API rejects tokens with the wrong audience or purpose. The message should indicate “token is invalid for this API” without leaking secrets.

**Audit:** Use immutable internal principal IDs for requesters and approvals; email is a mutable display attribute. For a new user with the same email, the IDP must never link the wrong subject.

**UX:** The portal should state “You are signed in, but no longer have permission for this action on invoice-api; check your team membership or contact the service owner” rather than a generic “SSO error.”

## 27. Acceptance checklist for enterprise SSO integration

- [ ] Roles of IdP (identity provider) and IDP (developer platform) are clearly separated.
- [ ] Portal trusts one or more allowlisted issuers/tenants with explicit trust config and owners.
- [ ] OIDC auth code/PKCE or SAML SSO is implemented using vetted libraries/connectors.
- [ ] OIDC callbacks verify state/nonce, redirect URI, issuer, signature, audience, and lifetime.
- [ ] SAML SP verifies assertion signature, issuer, audience, recipient, time, and replay per flow.
- [ ] Internal principals use stable identity mapping, not email as primary key.
- [ ] Session cookies/tokens are managed securely with expiry, logout, and CSRF/XSS controls.
- [ ] MFA/step-up relies on IdP policy and verified signal semantics.
- [ ] Teams/groups/roles are mapped from trusted sources, never client-asserted claims.
- [ ] Group IDs and tenant scopes are stable; overage, stale membership, and directory outages are handled.
- [ ] JIT/SCIM or directory sync covers joiner–mover–leaver and deactivation.
- [ ] Deprovisioning affects sessions, permissions, approvals, and automation ownership per policy.
- [ ] APIs verify access token audience/scope and do not accept ID tokens arbitrarily.
- [ ] Backend authorization enforces principal, action, resource, environment, and context.
- [ ] Service/capability ownership in the catalog does not auto-grant cloud admin permissions.
- [ ] CLI uses PKCE/device authorization or a controlled broker without prompting for passwords in the CLI.
- [ ] Non-human identities for GitOps/CI/IaC runners are separated from human SSO, with scope and TTL.
- [ ] Approval decisions bind to plan digest and approver rights, with pre-apply revalidation.
- [ ] Multi-tenant/multi-IdP federation maps issuers and subjects to prevent user collisions.
- [ ] SCIM connectors and sync endpoints enforce RBAC, idempotency, audit, and late-event handling.
- [ ] IdP outages, key rotation, session store failures, and SCIM lag have monitoring and runbooks.
- [ ] Emergency access is approved, time-bounded, scoped, alerted, and audited; security checks are never disabled.
- [ ] Raw tokens, passwords, cookie values, and secrets are not leaked via catalog or logs.
- [ ] Unit, contract, integration, security, deprovisioning, and failure-injection tests exist.
- [ ] Portal, CLI, and API messages distinguish AuthN/SSO failures from AuthZ denials.
- [ ] Metrics track login latency/success, group freshness, access-denial quality, and developer satisfaction.

### Conclusion

**Organizational identity integration and single sign-on** is a foundational capability of an Internal Developer Platform. It enables developers to use corporate accounts across the portal and CLI, reduces standalone passwords, and establishes a central control point for human identities.

However, a strong platform does not stop at a **“Login with SSO”** button. It requires **trusted federation, durable identifiers, employee lifecycle synchronization, session/token protection, service/resource authorization, dedicated automation identities, auditing, and incident resilience**. When these layers operate in concert, the IDP can streamline self-service while safeguarding powerful provisioning and deployment operations across organizational infrastructure.
