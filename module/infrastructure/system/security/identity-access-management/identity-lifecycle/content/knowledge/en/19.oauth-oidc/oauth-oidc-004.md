# Clients in OAuth 2.0 and OpenID Connect: Roles, Security, and IAM Lifecycle

In **OAuth 2.0**, a **Client** is an application requesting access to protected resources on behalf of a **resource owner** or in flows dedicated to the application itself. A client can be a web application, mobile app, browser-based application, backend service, or automated process. In **OpenID Connect (OIDC)**, the client is also commonly called a **Relying Party (RP)** when using an IdP/OpenID Provider to authenticate users.

A client **is not synonymous with a user**, is not the API storing data, and is not automatically an administrative account. It is **a protocol role**. The same software product can act as a client when calling another API while simultaneously acting as a resource server when receiving requests from another client. Understanding clients accurately enables designing safe SSO login, API authorization, and non-human identity management.

This lesson belongs to the **OAuth and OIDC** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. It connects client registration at the IdP, OAuth/OIDC flows, tokens, RBAC/ABAC, provisioning via SCIM, and the **Joiner–Mover–Leaver (JML)** lifecycle. The objective is to distinguish **human** permissions from **application** permissions, protect client credentials, and reduce residual access when users, application owners, or the applications themselves change lifecycle states.

After this lesson, you can identify OAuth/OIDC clients in an architecture, choose suitable client types and flows, understand how to use `client_id`, redirect URIs, PKCE, and client authentication, verify the boundary between ID tokens and access tokens, and govern clients from registration through decommissioning.

## 1. Who Is the Client in the OAuth 2.0 Model?

OAuth 2.0 is commonly explained using four roles:

| Role | Function | Example |
| --- | --- | --- |
| **Resource Owner** | Entity authorized to permit resource access; in user scenarios, typically the user themselves or a policy mechanism acting on their behalf | An employee permitted to view assigned orders |
| **Client** | Application requesting tokens to access resources within permitted scopes | Order management UI or report generation service |
| **Authorization Server (AS)** | Authenticates and evaluates authorization requests, issuing tokens per policy | IdP's OAuth service |
| **Resource Server (RS)** | API/system holding resources, validating access tokens and permissions before serving requests | Orders API, Reporting API |

Diagram illustrating an employee using a web application to view data:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client / Web App
    participant AS as Authorization Server / IdP
    participant RS as Resource Server / API
    U->>C: Open view-orders feature
    C->>AS: Initiate authorization request
    AS->>U: Authenticate and check policy/consent
    U->>AS: Complete required step
    AS-->>C: Authorization code via valid redirect
    C->>AS: Exchange code for tokens via protected flow
    AS-->>C: Tokens within granted scope
    C->>RS: Call API with access token
    RS->>RS: Validate token and resource permissions
    RS-->>C: Return authorized data
    C-->>U: Display result
```

The diagram assumes the **Authorization Code** flow; safeguards such as PKCE, `state`, `nonce`, and client authentication are covered later.

### A Client Is Not a User

If employee An opens the `orders-web` application, **An** is the human identity, while **`orders-web` is the client**. When An leaves the organization, An's login and data permissions must be blocked under JML. That **does not mean** deleting the `orders-web` client: the application may still serve other employees.

Conversely, when `orders-web` is retired, the organization must revoke or deregister the client, API permissions, redirect URIs, credentials, and application integrations, **not delete active employees' accounts**.

### OAuth 2.0 Is Not Itself a Login Protocol

OAuth solves **delegated resource access**. OIDC adds the **authentication** layer, where the client can request the `openid` scope and receive an **ID token** to verify the login outcome. Never infer user identity merely because a client received an access token for an arbitrary API. Nor should an ID token be used as an access token at a resource server.

## 2. One Application Can Play Multiple Roles

Consider the OrderHub product with three components:

1. **OrderHub Web** is an OIDC client for employees to log in via the IdP.
2. **Orders API** is a resource server receiving access tokens and checking order permissions.
3. **OrderSync Worker** is a background client calling the reporting API on a schedule without an interactive user session.

These are **three distinct security contexts**. Reusing a single client registration, secret, and API permission set across all components merely for deployment convenience can create overly broad privileges, complicate per-component revocation, and obscure audit logs.

| Component | Protocol Role | Associated Subject | Required Permissions |
| --- | --- | --- | --- |
| OrderHub Web | OIDC RP / OAuth client | Logged-in user | Required scopes and user business permissions |
| Orders API | Resource server | Principal represented by valid access token | Validate audience, scope/role, resource, and action |
| OrderSync Worker | Machine-to-machine OAuth client | Workload identity | Dedicated app-only permissions scoped to right API and environment |

A client may access multiple APIs, yet each API must know which tokens belong to it. **A token whose audience is API A is not valid at API B**, even if both share the same IdP.

## 3. Public Clients vs. Confidential Clients

OAuth classifies clients based on **their ability to protect credentials** and how they are deployed, not on how many users an app has or whether it connects to the Internet.

| Type | Characteristics | Examples | Key Points |
| --- | --- | --- | --- |
| **Public client** | Cannot protect a client secret as something known only to the legitimate app | Browser-based SPA, mobile app binaries distributed to users | Do not treat secrets embedded in JavaScript/app packages as confidential; use PKCE and protect redirects |
| **Confidential client** | Has a server component controlling credentials and able to authenticate to the AS | Web backend storing secrets in a vault, backend job running on managed infrastructure | Protect secrets/certificates/keys; client authentication must be properly configured |
| **Hybrid/combined client** | Product having a public frontend and a confidential backend | SPA with Backend-for-Frontend (BFF) | Identify **which component actually acts as the OAuth client** in each flow |

**`client_id` is not a secret.** It routinely appears in authorization request URLs, app configurations, and controlled logs. Confidentiality and authentication authority must come from properly designed mechanisms, not from trying to hide the client ID.

### Why Are Secrets in SPAs or Mobile Apps Insecure?

JavaScript delivered to a browser can be inspected by users; mobile app installation files can be extracted. A `client_secret` embedded inside cannot prove a request came from a trusted app build. Therefore, **public clients should not use a static secret distributed with the application as proof of client authentication**.

For public clients supporting Authorization Code, use **PKCE**, controlled redirect URIs, and suitable session protections. For confidential backends, **PKCE remains useful and should generally be applied**, though it **does not replace** client authentication when the AS requires confidential client authentication.

### Considering BFF for Web Applications

In the **Backend-for-Frontend (BFF)** pattern, the browser maintains a protected session with the backend, while the backend executes OAuth flows and manages tokens per policy. This reduces the need to expose access/refresh tokens directly to browser JavaScript, yet also demands **protected cookies, CSRF defenses, session storage, and backend API controls**. BFF does not automatically fix XSS, session hijacking, or broken authorization.

## 4. Client Registration: Registering an Application at the Authorization Server

Before participating in OAuth/OIDC, a client is usually **registered** with the Authorization Server or IdP. Registration describes the application's identity, endpoints, and allowed mechanisms. Some environments support manual registration, while others offer APIs or **dynamic client registration** with dedicated approval workflows.

| Configuration Field | Role | Required Controls |
| --- | --- | --- |
| `client_id` | Client identifier issued by AS | Bound to the right app/tenant; never used as a password |
| Client type | Public or confidential based on deployment capability | Never declare confidential to legitimize a secret embedded in an SPA |
| `redirect_uris` | Valid destinations for authorization responses | Validate strictly per spec, avoid wildcards and open redirects |
| Allowed grant types | Flows the client may use | Enable only needed flows; never enable all grants by default |
| `token_endpoint_auth_method` | Client authentication method at the token endpoint | Aligned with public/confidential status and IdP capabilities |
| Scopes/permissions | OAuth scopes the client may request | Follow policy, consent/approval; never grant overly broad scopes arbitrarily |
| `post_logout_redirect_uris` | Return addresses after RP-Initiated Logout if supported | Must be registered/validated; never redirect to arbitrary URLs |
| Owner and environment | Accountable person/team, dev/test/prod | Isolate permissions and credentials across environments |
| Credential metadata | Key type, expiration, version, rotation method | Never embed real secrets in public configuration docs |
| API/audience catalog | Target APIs or approved resources | Never allow a client to access every API under an issuer by default |

Conceptual record:

```yaml
applicationName: orders-web
environment: production
ownerTeam: commerce-platform
clientId: orders-web-prod
clientType: confidential
grantTypes:
  - authorization_code
redirectUris:
  - https://orders.example.org/auth/callback
postLogoutRedirectUris:
  - https://orders.example.org/signed-out
tokenEndpointAuthMethod: private_key_jwt
allowedScopes:
  - openid
  - profile
  - orders.read
credentialRef: vault://commerce/orders-web/oauth-key
```

This is an **illustrative schema**, not a mandatory template for OAuth/OIDC or any specific IdP product. The `credentialRef` value is a hypothetical reference; **real private keys or client secrets must never be inserted into documentation**.

### Redirect URI Principles

Redirect URIs must be registered and verified using standard mechanisms. A redirect to `https://orders.example.org/auth/callback` does not mean the client may arbitrarily forward authorization codes to `https://evil.example.org/collect` or to a URL containing uncontrolled navigation parameters.

**Open redirects** or improper redirect URI validation can leak authorization codes. In mobile apps, use platform-supported and protected callback mechanisms (such as claimed HTTPS redirects / OS app links when suitable); custom URI schemes risk hijacking by other apps. Never infer safety solely from a familiar-looking domain or path.

## 5. How Does a Client Participate in Authorization Code Flow?

For interactive applications needing user authentication via OIDC, **Authorization Code Flow combined with PKCE** is a common choice. The flow separates user browser redirection from exchanging the code for tokens at the token endpoint.

```mermaid
sequenceDiagram
    participant U as User
    participant C as OAuth/OIDC Client
    participant AS as Authorization Server / IdP
    participant RS as Resource Server
    U->>C: Access application
    C->>C: Generate state, nonce when needed, and PKCE verifier/challenge
    C-->>U: Redirect to authorization endpoint
    U->>AS: Request authorization_code with code_challenge
    AS->>U: Authenticate and enforce policy/consent
    U->>AS: Complete request
    AS-->>U: Redirect with code and state
    U->>C: Registered callback
    C->>C: Check state, issuer/context, and callback
    C->>AS: Exchange code with code_verifier; authenticate client if needed
    AS-->>C: Access token and ID token in OIDC flow
    C->>C: Validate ID token, establish proper session
    C->>RS: Call API with access token
    RS->>RS: Validate token and resource permissions
    RS-->>C: Return properly scoped data
```

### 5.1. `state`: Correlating Request and Callback

The client generates an unpredictable `state` and stores its association with the pending login session/attempt. When the browser returns to the callback, the client checks that value to prevent response mix-ups and certain CSRF/login CSRF attacks. Never accept an authorization code at a callback without **verifying that the initial request belongs to the pending session**, even if the code looks valid.

### 5.2. PKCE: Protecting the Authorization Code

**Proof Key for Code Exchange (PKCE)** uses a client-generated unpredictable `code_verifier` and a `code_challenge` derived from the verifier, usually via the **`S256`** method. The client sends the challenge when starting authorization, then proves possession of the verifier when exchanging the authorization code.

```text
client generates sufficiently strong random code_verifier
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256

authorization request:
    response_type=code
    client_id=orders-web-prod
    redirect_uri=https://orders.example.org/auth/callback
    scope=openid profile orders.read
    state=<RANDOM_STATE>
    nonce=<RANDOM_NONCE>
    code_challenge=<CALCULATED_CHALLENGE>
    code_challenge_method=S256

token request after callback:
    grant_type=authorization_code
    code=<RECEIVED_CODE>
    redirect_uri=https://orders.example.org/auth/callback
    code_verifier=<ORIGINAL_VERIFIER>
    ...client authentication if confidential client
```

Placeholders are **not real tokens or secrets**. The client must bind the verifier and `state` to the specific login transaction, protect storage, and discard temporary values upon completion. **PKCE is not a substitute for user login** and grants no API permissions: it helps prevent another party from exchanging an intercepted/stolen authorization code.

### 5.3. `nonce`: Binding the OIDC Authentication Outcome

In OIDC, `nonce` is a value the client can send to bind an ID token to an authentication request, particularly important in configurations requiring replay protection. When `nonce` is used, the client must compare the exact matching value in the ID token. **`state` and `nonce` serve related but distinct purposes**: `state` links the authorization response to the client session, whereas `nonce` links the ID token to the OIDC authentication request.

### 5.4. Token Endpoint and Client Authentication

A **confidential client** typically authenticates at the token endpoint using an AS-permitted method, such as a client secret in supported HTTP Basic auth, a JWT assertion signed with a private key (`private_key_jwt`), or mTLS in an appropriate configuration. A **public client** cannot prove a static client secret remained confidential; the AS must design grants, redirect URIs, and PKCE accordingly.

**Client authentication does not replace user authentication.** `orders-web` proving it is a valid client does not mean employee An has been authenticated, nor does it prove An is allowed to approve orders.

## 6. Clients Must Validate Tokens for Their Intended Purpose

OIDC adds the **ID token** for authentication results; OAuth uses the **access token** to call APIs. A **refresh token** (if issued) helps the client acquire new tokens under policy.

| Token | Typical Consumer | What to Verify |
| --- | --- | --- |
| **ID token** | OIDC client/RP | Signature or proper validation, issuer, audience (client ID), expiry, `nonce` when applicable, flow conditions |
| **Access token** | Resource server/API | Valid for the API: issuer, audience/resource, expiry, scope/role, resource conditions, and policy |
| **Refresh token** | Client at token endpoint | Protect like a credential; issue/store/use per policy, support rotation/revocation appropriately |
| **Authorization code** | Exchanged once by client at token endpoint | Short-lived, bound to client/redirect URI and PKCE; not an API token |

### 6.1. What Does an ID Token Prove?

An ID token tells the RP that the IdP performed authentication per protocol and that the claims are integrity-protected. Upon validation, the client must check at minimum **`iss`**, **`aud`**, **`exp`**, and any other claims required by OIDC depending on context. If multiple `aud` entries exist, `azp` handling must follow OIDC Core when applicable. `sub` identifies the subject **within the issuer's scope**; local user linking should rely on the `(iss, sub)` pair rather than inferring from email or display name.

For instance, an ID token with `aud=orders-web-prod` issued to OrderHub Web is **not** a token for `orders-api`. Never send that ID token to an API to prove data read access.

### 6.2. An Access Token Does Not Guarantee Every Permission

An access token may contain or reference a scope like `orders.read`, yet the API must still verify **specific resources**: whether the user may view orders from another branch, whether the subject is locked, or whether ABAC policies restrict projects. Authorizing solely because a token “has a valid signature” is insufficient.

Tokens can be JWTs or opaque strings. **Clients must not assume they can decode/interpret access tokens to extract login information**; issuance and validation formats are determined by the AS/RS. With self-contained JWTs, understand that permissions and status can change before token expiration; solutions capping lifetimes, checking state, or revoking depend on risk and infrastructure.

### 6.3. Refresh Tokens Belong to the Credential Lifecycle

The client must determine whether it truly needs a refresh token. If issued, protect it from leakage, restrict lifetime/scope, perform rotation or sender-constraining when supported by the AS, and follow current policy. **Refresh tokens for public clients** generally require special safeguards since there is no reliable static client secret.

Never store refresh tokens in URLs, logs, or source code. For browsers, evaluate XSS, session theft, and suitable storage models; for backends, store credentials in controlled, permissioned stores and verify destruction after logout/Leaver.

## 7. Client Credentials: Client Calling an API with an Application Identity

Not every OAuth client represents an interactive user. A nightly job can use the **Client Credentials Grant** to obtain an access token for calling APIs authorized to the client itself.

```mermaid
sequenceDiagram
    participant Job as ReportSync Worker / Client
    participant AS as Authorization Server
    participant API as Reporting API
    Job->>AS: Token request with grant_type=client_credentials
    Job->>AS: Authenticate client using registered method
    AS->>AS: Validate app identity and API permissions
    AS-->>Job: Access token limited in scope/audience/lifetime
    Job->>API: Call API with access token
    API->>API: Validate client principal, token, and permissions
    API-->>Job: Policy-compliant result
```

| Criterion | Authorization Code + OIDC | Client Credentials |
| --- | --- | --- |
| Interactive user present? | Usually yes | Not needed |
| Permission subject | Per user/delegation context, policy, and client | Application/workload identity |
| ID token for user login? | May be present in OIDC | Normally no user ID token |
| Does client inherit user permissions? | No; permissions bounded by AS and RS | No; only granted application-only permissions |
| Suitable applications | Web app login, mobile/SPA with proper safeguards | Backend jobs, service-to-service integrations |

**Client Credentials Grant usually does not issue refresh tokens** since the client can reauthenticate to obtain a new access token per policy. Do not grant a token with tenant-wide `admin` privileges just so a job can read a single reporting table.

### Delegated Access and Application-Only Access Are Not the Same

If an app calls an API **on behalf of employee An**, the API must enforce permissions for An and the delegated context. If `report-sync-prod` calls an API using a machine identity, the API must evaluate the permissions of that workload itself.

A dangerous design flaw is accepting a request from a low-privilege employee and then having the backend use a high-privilege application-only token to perform the action **without checking the original sender's permissions**. This can create a *confused deputy* vulnerability. Clearly establish why the backend is authorized to act on behalf of a user or run application work, and enforce checks at the enforcement point.

## 8. Client Scope, Consent, Audience, and Roles

A client can **request** scopes, which does not mean the AS must **grant** all requested scopes. Effective permissions depend on client registration, user eligibility (if any), approvals, policies, partners, target apps, and resources.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Scope** | Label describing the requested/granted authorization scope | `orders.read` |
| **Consent** | Subject or admin agreement step per platform policy | User/administrator approves permitted access |
| **Audience/resource** | Intended API or recipient of the token | `orders-api` |
| **App role / entitlement** | Application permissions assigned to a user or client | `order.viewer`, `report.writer` |
| **ABAC condition** | Attribute- and context-based rule | View orders only for assigned `branchId` |

**Consent is not a bypass ticket.** A user may consent to an app accessing data, yet if organizational policy forbids external apps from reading full HR dossiers, the AS and RS must enforce those limits. For sensitive scopes, organizations need API owners, approval workflows, and risk-based consent reviews.

A valid API call requires a token intended for the right API and permission to execute a **specific action** on a **specific object**. Target authorization cannot rely solely on a client's name or a generic scope like `access`.

## 9. Client Security: Common Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Embedding `client_secret` in JavaScript/browser | Anyone can extract the secret | Use public client + PKCE or suitable backend architecture |
| Sharing one secret across dev/test/prod | Lower-environment leak compromises production | Separate registrations/credentials per environment |
| Overbroad redirect URI or open redirect | Can leak authorization codes | Strict URI registration, standard-compliant validation |
| Missing `state` verification | Increases CSRF/login mix-up risk | Bind `state` to pending request/session |
| Missing/unchecked PKCE | Intercepted codes can be exchanged in some cases | Use PKCE S256 and valid verifiers |
| Accepting ID tokens with wrong `aud` or `iss` | Client accepts tokens not meant for it | Validate issuer, audience, signature, and claims per flow |
| Using ID tokens to call APIs | Confuses authentication with authorization | API accepts only access tokens targeting the right resource |
| Skipping audience validation at the API | Tokens for other services are misused | Resource server validates token and resource binding |
| Logging tokens/secrets | Credentials exposed via observability stack | Redact, restrict log access, use vaults, manage lifetimes |
| Overbroad scopes or app-only roles | Workload holds unnecessary privileges | Least privilege, owners, and periodic reviews |
| Uncontrolled refresh tokens | Tokens outlive identity changes | Rotation/revocation/lifetime and risk-based session governance |
| Forgotten unused clients | Secrets, tokens, and API permissions linger | Inventory, owners, decommissioning, and reconciliation |
| Sharing one client across all tenants/apps | Hard to isolate permissions, prone to session/issuer mix-up | Separate registrations or bind tenant and issuer explicitly |

### Avoid Flows Unsuited to New Applications

For new deployments, prioritize flows recommended by modern OAuth security practices. **Implicit grant** and **Resource Owner Password Credentials (password grant)** are generally inappropriate for new application designs due to token-protection weaknesses or forcing clients to handle user passwords. Never use password grant to “simplify SSO” or let a backend learn users' IdP passwords.

**PKCE and client authentication serve distinct functions**: PKCE binds a code to the flow-initiating client; confidential client authentication proves client identity to the AS. Apply each appropriately rather than arbitrarily substituting one for the other.

## 10. Managing Client Lifecycle as an IAM Object

A client registration has **its own lifecycle**, distinct from user lifecycles:

```mermaid
flowchart TD
    A[Propose app and assign owner] --> B[Assess purpose, data, and scopes]
    B --> C[Register client and configure grants/redirects]
    C --> D[Provision client credentials or auth method]
    D --> E[Test OAuth/OIDC and API permissions]
    E --> F[Operate, monitor, and review]
    F --> G{App still needed?}
    G -- Yes --> H[Rotate credentials, update scopes/owner]
    H --> F
    G -- No --> I[Revoke tokens/credentials, remove permissions and integrations]
    I --> J[Reconcile APIs, retain audit, deregister client]
```

### Registration Phase

Record **who owns the client**, application/environment, purpose, target APIs, data classification, config source, approvals, and validity period. For third-party apps, assess vendor risk, scope/consent, revocation plans, and data transfers per policy.

### Operations Phase

Monitor token issuance counts, client authentication failures, redirect URI changes, granted scopes, expiring secrets/certificates, and anomalous access activity. **Never log real access tokens, refresh tokens, or secrets.** Follow change control with testing and rollback/compensation rather than editing production directly without knowing user impact.

### Credential Rotation Phase

For confidential clients using secrets/certificates, rotation plans must ensure the app switches to the new credential and **the old credential actually becomes invalid**:

1. Verify client, owner, environment, dependent APIs, and rotation schedule.
2. Generate the new credential in an approved secrets or key management system.
3. Deliver the credential to the app via a protected channel and controlled deployment.
4. Test client authentication and API calls at least privilege.
5. Revoke/expire the old credential after the transition window; verify it is no longer used.
6. Log audit records and alert if the app continues attempting to use the old credential.

If a system does not support overlapping dual credentials, plan an appropriate maintenance window. Never treat the new secret working as proof that the old secret was destroyed.

### Decommissioning Phase

When an application is retired, review client registrations, grants, consents, client credentials, redirect URIs, service principals, API permissions, webhooks/integrations, and live tokens. Simply clicking **delete client** may not immediately destroy all issued bearer tokens across every resource server. The organization must verify revocation scope and remaining token lifetimes.

## 11. Clients in Joiner–Mover–Leaver

### 11.1. Joiner: Employees Receive App Access, Not Default Client Ownership

When HRIS verifies a new employee, IAM can create an IdP account and grant groups and entitlements so the employee logs into OIDC apps. If an app already has a stable client registration, **there is no need to create a new OAuth client per employee** just for login.

For example, a new sales employee receives `crm.viewer` on the CRM app. CRM is the OIDC client using the IdP; the employee is the authentication session subject. SCIM may provision the CRM account, while OAuth/OIDC handles authentication and tokens. **Having CRM login access does not make the employee an owner of the client or grant them the client secret.**

### 11.2. Mover: Role Changes, Evaluating Delegated Permissions and Owner Rights

When an employee transfers departments, IAM recalculates roles, groups, and data scopes. **The application client may remain unchanged**, while the user's permissions change at the IdP/API. If the app caches roles or claims in long-lived sessions/tokens, control the lag in enforcing new permissions.

If the employee previously **owned or administered** a client registration, Mover must also review permissions to edit redirect URIs, generate secrets, approve consents, deploy to production, and view logs. An employee leaving the development team should not remain owner of a production client simply because their IdP account stays active.

### 11.3. Leaver: Revoking User Access and Client Governance Along Two Tracks

When an employee leaves the organization:

1. Match the exact identity and `effectiveAt` from the authoritative HR source.
2. Lock login / revoke user sessions and permissions at IdP/apps per policy.
3. Remove groups, roles, direct permissions, consents, or active delegated grants tied to the departing person.
4. Review tokens, sessions, and local accounts; do not treat IdP disablement as proof all APIs are inaccessible.
5. If the person was a **client owner/admin**, transfer ownership and revoke client registration admin rights.
6. If the person **knew client secrets/certificates/keys**, evaluate rotating credentials, especially when departing the team that holds secrets.
7. Reconcile the application's own permissions; retire the client only if the application itself is no longer needed.

**Do not disable a shared client merely because one user of the app left.** Equally, **do not overlook** clients, service principals, and technical credentials the departing person previously managed.

### 11.4. Rehire and Contractors

For rehired employees, identity linking must rely on a stable ID and authoritative decisions, never matching emails or usernames. App permissions, special consents, and client admin rights must be re-evaluated. Contractors/partners need expiration dates and owners or sponsors, and both user permissions and technical client permissions created for that contract must be revoked upon expiration.

## 12. How SCIM, SSO, and Client Registration Differ

A common architectural error is assuming “SCIM is integrated so OAuth clients are fully managed” or “SSO login works so the app already granted the right entitlements.”

| Technology / Artifact | What Does It Serve? | What It Does Not Replace |
| --- | --- | --- |
| **OAuth client registration** | Identifies an app allowed in OAuth flows and configures client permissions/auth method | User accounts and internal SaaS roles |
| **OIDC / SSO** | Authenticates users via IdP and conveys authentication results per protocol | Fine-grained permissions on individual app records |
| **OAuth access token** | Enables a client to call APIs within granted scopes | Verifying all human business permissions |
| **SCIM** | Provisions/syncs users, groups, and certain target app attributes/roles | Registering OAuth clients or universally clearing sessions/tokens |
| **RBAC/ABAC** | Computes and enforces permissions by role, attributes, and context | Authenticating the identity of clients or users |
| **PAM / JIT** | Governs privileges, just-in-time and time-bound grants | Client secret protection or token validation |

When one app's API calls another app, also distinguish whether the **principal is a user or a workload**. Client ID is the app reference key, while machine identities and granted permissions may be represented by service principals or other models depending on the IdP vendor.

## 13. Practical Scenario: Web Client and Workload Client

Suppose an enterprise operates:

- **`orders-web-prod`**: confidential web client with a backend; employees log in via OIDC and call `orders-api` on the user's behalf.
- **`report-sync-prod`**: workload client using Client Credentials to write summary reports to `reporting-api`.
- **`orders-api`** and **`reporting-api`**: resource servers, each independently checking audience and permissions.

| Milestone | Event | Right Control | Common Mistake |
| --- | --- | --- | --- |
| Joiner | Employee An is assigned order handling | An gets account/role `orders.viewer`, uses existing `orders-web-prod` client | Creating a dedicated client secret for An or granting full API rights on login alone |
| Mover | An transfers to reporting | Remove order-edit rights, grant reporting rights per policy; inspect old sessions/tokens | Granting new role while keeping old order-edit rights |
| Owner change | Maintainer of `report-sync-prod` switches teams | Transfer ownership, revoke old owner's secret-creation rights, review credentials | Leaving old owner with admin rights on production OAuth client |
| Leaver | An leaves | Block An's access, handle sessions/tokens and app permissions | Deleting `orders-web-prod`, disrupting all employees |
| Decommission | ReportSync service shuts down | Remove app-only grants, revoke secrets/certs, stop minting tokens, reconcile APIs | Disabling only the job while leaving client and API permissions intact |

### Two Mistakes to Analyze

**Mistake A — secret exposed in frontend bundle.** The dev team puts `client_secret` in JavaScript shipped to browsers because the IdP setup asked for one. Users extract the secret. The fix is not merely rotating the secret and keeping it embedded: you must **switch to the right client model** (public + PKCE or confidential backend), revoke the old secret, and inspect for abuse.

**Mistake B — backend uses client credentials for user requests without authorization checks.** An may only read branch A orders, yet `orders-web-prod` calls the API using an app-only token with access to all orders and filters by a `branchId` supplied by An. If the backend skips verifying An's identity, allowed scope, and specific resource, the client acts as a *confused deputy*. Enforce user authorization in the backend/API or use a proper delegated flow.

## 14. Auditing and Measuring Client Governance Quality

A client governance record should trace **owner, environment, approved permissions, grant configuration, policy version, redirect URIs, credential changes, timestamps, and actors**. Activity logs must suffice for investigation while **excluding real client secrets, private keys, refresh tokens, authorization codes, or access tokens**.

| Metric | What to Watch |
| --- | --- |
| Clients without a valid owner | Risk of orphaned credentials and app permissions when maintainers leave |
| Unused clients still enabled | Risk of residual app registrations/service principals and API grants |
| Expired, unrotated credentials | Risk of outages or neglected secrets |
| Scopes/roles exceeding needs | Overbroad API privilege risk, especially application-only |
| Client auth and token endpoint errors | Wrong/expired secrets, misconfiguration, or attack indicators |
| Modified or unapproved redirect URIs | Risk of diverting authorization responses to rogue targets |
| Share of apps using properly configured Auth Code + PKCE | Protection quality across interactive flows |
| Residual client admin rights after Mover/Leaver | Risk of off-duty staff modifying production clients |
| Access tokens valid after disable/decommission | Gap between client status and actual API enforcement |
| Reconciliation rate for service principals/API grants | Non-human identity governance coverage |

Metrics should be segmented by **risk tier, production environment, client type, and API sensitivity**, not just raw client counts. A workload with write access to financial data matters far more than dozens of test clients holding no sensitive data.

### Pre-Production Client Checklist

1. Have you identified which components are client, AS, RS, and user/workload subjects?
2. Is the client classified public/confidential based on **actual ability to keep secrets confidential**?
3. Does the client registration have an approved owner, environment, redirect URIs, allowed grants, and scopes?
4. For authorization code flows, are PKCE and `state`/`nonce`/context checks implemented as needed?
5. For confidential clients, are credentials stored in a vault, using proper client authentication, with a rotation plan?
6. Are ID tokens validated for issuer, audience, signature, expiry, and OIDC claims per flow?
7. Do APIs validate access token audience, permissions, and resource scope rather than signature alone?
8. Are delegated user permissions separated from application-only permissions to prevent confused deputy?
9. Do refresh tokens, cookies, and sessions have proper lifetimes/revocation, with no tokens in URLs or logs?
10. Upon Mover/Leaver or owner change, does the system handle user permissions **and** client governance permissions separately?
11. Are stale clients, app-only grants, expired secrets, API permissions, and service accounts reconciled?

## 15. Self-Check Questions

**Question 1.** An SPA includes `client_id` and `client_secret` in JavaScript and declares itself a confidential client. Is that classification trustworthy?

**Answer:** No. JavaScript distributed to browsers cannot keep a secret known only to the legitimate application. Design it as a public client using PKCE or move the credential-holding client logic to an appropriate backend.

**Question 2.** A client holds an access token containing `orders.read`. Is the user automatically allowed to read all orders?

**Answer:** No. The API must verify audience, scope/role, user or workload principal, and permissions on individual orders, including RBAC/ABAC conditions.

**Question 3.** Why cannot `state`, `nonce`, and PKCE replace one another?

**Answer:** `state` links an authorization response to the client transaction; `nonce` binds an ID token to an OIDC authentication request when applicable; PKCE binds authorization code exchange to the initiating client. They mitigate distinct risks.

**Question 4.** When an employee who uses the CRM app leaves the company, should the CRM OAuth client be deleted?

**Answer:** No, if CRM still serves other users. Revoke the employee's permissions and sessions, while managing the client registration under the application's own lifecycle.

**Question 5.** Does Client Credentials Grant prove that a user logged in?

**Answer:** No. It is a flow for client/workload permissions, not a user authentication session. Never treat an app-only token as authorization proof from a specific employee.

**Question 6.** A client has been disabled, yet the resource server still accepts an unexpired JWT access token. Can API access revocation be considered complete?

**Answer:** Not necessarily. You must verify token revocation/blocking mechanisms at the resource server, remaining validity windows, and the state of related grants/credentials.

## Conclusion

**A Client is an application participating in OAuth 2.0 to request resource access and, in OIDC, may serve as a Relying Party using an IdP to authenticate users.** Secure design starts by distinguishing clients from users and APIs, picking public/confidential based on real secret-holding capability, strictly registering redirects/grants/scopes, using Authorization Code + PKCE for suitable interactive flows, authenticating clients when required, and validating ID tokens and access tokens for their intended roles. Client Credentials serves application identities, not default user representation. In IAM lifecycle governance, **human Joiner–Mover–Leaver and client/service principal lifecycles must be tracked separately yet linked through owners, permissions, tokens, and auditing**. Only with credential protection, API-side revocation, and result reconciliation can an organization cut residual access without disrupting legitimate applications.
