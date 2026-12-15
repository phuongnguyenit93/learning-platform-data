# Resource Owner

In OAuth 2.0, the **resource owner** is the entity capable of granting access to a protected resource. In user-facing applications, the resource owner is typically the **end user** who owns the protected data or resource. The user can allow an application (client) to access a specific scope of data without sharing their password with that application.

Resource owner is a role in the OAuth authorization model. It is not strictly synonymous with username, email, account record, legal asset owner, or the subject in every token type. The authorization server is responsible for authenticating the principal when needed, collecting or applying the authorization decision, and issuing tokens per policy. The client receives the token to call the resource server; the resource server validates the token and decides whether to permit resource access.

This lesson belongs to the **OAuth** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Learners must distinguish the resource owner from the client, authorization server, and resource server; understand how users grant bounded delegation; distinguish delegated access from app-only access; and protect sign-in flows, consent, account mapping, tokens, and per-resource permissions against phishing, replay, confused deputy, and privilege abuse.

## 1. Who Is the Resource Owner?

OAuth 2.0 defines a resource owner as an entity capable of granting access to a protected resource. In many web/mobile applications, that entity is a logged-in user who has the authority to decide which third-party applications may access which data.

Example: a user with an account on a learning platform wants to connect a personal calendar app. The calendar app needs to read the study schedule to create events. The user is the resource owner for their study schedule; the calendar app is the client; the learning platform acts as the authorization server and resource server (which may be two separate deployed components). The user grants read access to the study schedule without giving their platform password to the calendar app.

### 1.1. Roles in OAuth

| Role | Responsibility | Example in Learning Platform |
| --- | --- | --- |
| **Resource owner** | Capable of granting access to a protected resource. | A student decides to let a calendar app read their study schedule. |
| **Client** | Application requesting resource access on behalf of the resource owner or under the client's own permissions. | External calendar app. |
| **Authorization server (AS)** | Authenticates the resource owner when needed, receives the authorization decision, and issues tokens. | Learning platform's OAuth service. |
| **Resource server (RS)** | Hosts/exposes the protected resource and validates access tokens before serving requests. | Study schedule API. |

These logical roles may reside within one product or be deployed across multiple services. What matters is keeping responsibility boundaries clear: the client does not self-assert the resource owner's permissions; the resource server does not trust arbitrary claims from the client.

### 1.2. The Resource Owner Is Not Necessarily One Person

In common applications, the resource owner is usually a human. However, the OAuth definition uses the concept of an entity. An organization or resource-management system may have its own authorization process, where an administrator or organizational policy grants permissions to a client.

It is necessary to clearly identify who has authority to grant permissions in the business domain:

- An individual user can grant read access to their own private data.
- A tenant administrator can approve an integration accessing organizational data.
- An automated process can be granted permissions by policy without interactive consent each time.
- A workload can access resources using application permissions (app-only), without representing an end user.

Do not infer that "the logged-in person" always has authority to grant every type of permission. That person can only delegate within the scope of permissions they actually own or have been assigned.

## 2. Resource Owner in the OAuth Model

A typical OAuth flow has four roles:

```mermaid
flowchart LR
    RO["Resource owner<br/>User"] -->|"Delegates within permitted scope"| AS["Authorization server"]
    C["Client<br/>Application"] -->|"Requests authorization"| AS
    AS -->|"Access token"| C
    C -->|"Token + API request"| RS["Resource server"]
    RS -->|"Protected resource if policy allows"| C
```

The resource owner does not necessarily send a password directly to the client. In the Authorization Code Flow, the user is redirected to the authorization server to sign in and approve permissions. The client only receives an authorization code via the redirect URI, then exchanges the code for a token using appropriate protection mechanisms.

### 2.1. Distinguishing Authentication and Authorization

- **Authentication:** determines whether the person signing in controls a valid authenticator. The authorization server or an identity system may perform this step.
- **Authorization:** decides what the client is allowed to do on which resources, within what scope and lifetime.
- **Consent:** one way of collecting the resource owner's decision; not every OAuth flow requires an interactive consent screen.
- **Access token:** evidence issued for the client to present to the resource server; the token is not the consent UI itself.

OAuth 2.0 is an authorization framework. If an application needs to authenticate users and receive standardized identity claims, **OpenID Connect (OIDC)** built on OAuth 2.0 is typically used. Do not use an access token as if it were always proof of user sign-in.

## 3. Resource Owner and Client: Delegated Permissions

When a resource owner grants permissions, they allow the client to perform certain actions within a specific scope. They do not hand over their password or full control of their account to the client.

Examples:

| Client Request | Decision Resource Owner Can Grant |
| --- | --- |
| Read study schedule | Allow reading schedule, disallow editing profile. |
| View course progress | Allow reading progress, disallow deleting courses. |
| Sync certificates | May allow reading certificates; issuing/revoking requires a separate policy. |
| Manage tenant members | Usually requires organization admin authority and additional approval, not inferred from personal consent. |

An authorization grant should have boundaries:

- **Scope/action:** which groups of actions the client is allowed to perform.
- **Resource/audience:** which API or resource the token is intended for.
- **Subject/resource owner:** which person or organization the granted permissions relate to.
- **Tenant/project:** the data scope the client may access.
- **Lifetime and status:** how long the permission remains valid and whether it has been revoked.
- **Client identity:** which application receives the permission; do not arbitrarily share grants with other clients.

Scope is one way to express permission boundaries, but the resource server must still check permissions on each object and business condition.

## 4. Authorization Code Flow: Resource Owner Granting Access

This is the standard flow for modern web and mobile applications. The client redirects the user to the authorization server; after the user authenticates and decides to grant permissions, the authorization server returns an authorization code to the registered redirect URI. The client exchanges the code for an access token.

```mermaid
sequenceDiagram
    participant RO as Resource owner
    participant C as Client
    participant AS as Authorization server
    participant RS as Resource server
    RO->>C: Choose to connect account
    C->>C: Generate state, PKCE verifier/challenge
    C->>AS: Authorization request + client_id + redirect_uri + scope + state + challenge
    AS->>RO: Authenticate user if needed
    AS->>RO: Display/apply permission decision
    RO->>AS: Allow or deny
    AS-->>C: Redirect to URI with authorization code + state
    C->>C: Verify state
    C->>AS: Exchange code + PKCE verifier (and client auth if confidential)
    AS-->>C: Access token (and refresh token if issued)
    C->>RS: Call API with access token
    RS->>RS: Validate token, audience, scope, and resource permissions
    RS-->>C: Permitted data
```

### 4.1. Resource Owner Authenticates at the Authorization Server

The user enters a password, uses a passkey, or completes MFA at the authorization server (or its trusted IdP). The client should not receive the user's password. This reduces the risk of clients spoofing login pages to harvest credentials and enables the authorization server to apply centralized MFA, risk assessment, account recovery, and session management policies.

An active sign-in session at the authorization server may mean the user does not have to re-enter their password on every permission grant. However, the AS still needs to identify the exact transaction, client, scope, and consent policy; an SSO session does not mean every client is automatically granted access.

### 4.2. State and PKCE Protect the Transaction

- **state:** the client generates an unpredictable value and binds it to the pending transaction; upon receiving the redirect, the client checks that the value matches to prevent CSRF/login mix-up per flow design.
- **PKCE:** the client generates `code_verifier` and sends `code_challenge` in the authorization request; when exchanging the code, the client presents `code_verifier`. The authorization server verifies the relationship between the two values.
- **redirect_uri:** must match the registered URI according to the authorization server's rules; avoid wildcards or uncontrolled open redirects.
- **nonce:** in OIDC, nonce binds the ID token to the corresponding authentication request; do not confuse the role of nonce with state or PKCE.

Public clients (such as native apps or SPAs) cannot reliably keep a client secret the way a backend does. PKCE is an essential measure for Authorization Code Flow with public clients and is widely recommended for confidential clients as well.

## 5. Consent: What Permissions Is the User Actually Granting?

A consent screen must help the resource owner understand which application is requesting access and what those permissions allow. A screen that merely says "Allow application to continue" without describing the scope can cause users to grant overly broad permissions.

A good consent screen should indicate:

- Client name and identity registered/verified per policy.
- Responsible developer or organization, when such information is available and trustworthy.
- Resources or data the client wants to access.
- Specific actions: read, create, update, delete, manage, or share.
- Which permissions are optional and which are required for the feature to work.
- Duration and background/offline access capability if a refresh token is issued.
- How to review and revoke the grant later.

### 5.1. Consent Is Not Always a Button Click

OAuth authorization can be based on user consent, established relationships, organizational policy, or permissions pre-approved by an administrator. For example, an organization-managed internal app might receive admin consent to access employee data per policy. In that case, the resource owner in the business sense may be the organization or an entity authorized to grant permissions on the organization's behalf.

Never display fake consent to legitimize a permission that the person clicking has no authority to grant. The system must record who granted permissions, on what basis, for which client, and for what scope.

### 5.2. Denying Consent

If the resource owner denies consent, the authorization server does not issue the corresponding grant. The client must handle the denial without repeatedly prompting in a pressuring manner, without pretending permissions were granted, and without attempting to call the resource server using an old out-of-scope token.

If the client needs new scopes later, it must explicitly request them per policy. Never silently escalate an existing grant without proper authorization.

## 6. Resource Owner and OAuth Grants

Different grants reflect who grants permission and on whose behalf the client acts.

| Grant/flow | How Does the Resource Owner Participate? | Purpose |
| --- | --- | --- |
| **Authorization Code** | User is redirected to the AS, authenticates, and grants permissions per policy. | Delegated access for web/mobile/public clients. |
| **Client Credentials** | No end-user resource owner in the grant; the client acts under its own application permissions. | Machine-to-machine/app-only access. |
| **Device Authorization Grant** | User completes authentication/authorization on another device with a browser; the input client awaits the result. | Input-constrained devices such as TVs, CLIs, or devices unsuitable for opening a browser. |
| **Refresh Token** | Not a new interactive resource owner grant; the client uses an issued refresh token to obtain a new access token. | Maintain delegated authorization within limits and policy. |
| **Resource Owner Password Credentials (ROPC)** | Client directly receives the resource owner's username/password. | Legacy flow; should not be used in new designs and is strongly discouraged in modern practice. |

### 6.1. Client Credentials Does Not Represent a Resource Owner

With the Client Credentials Grant, the client authenticates with its own credentials and receives an access token for application permissions. No end user participates in granting access per transaction.

Example: a scheduled course-catalog sync job calls an API to read shared data. The token may represent `course-sync-service`, not a specific student.

The resource server must distinguish app-only tokens from delegated tokens. Never assign a fake user principal to a client credentials token just because an API expects a `user_id` field.

### 6.2. Device Authorization Grant

In the device flow, the device displays a user code and a verification URI. The resource owner opens a browser on another device, authenticates at the AS, and confirms the request. The initial device periodically polls the token endpoint to learn whether authorization has completed.

A notable risk is **device code phishing**: an attacker can trick a user into entering the code of an attacker-initiated session. The AS interface must display the requesting client and purpose; the user must verify the device/application being linked before accepting. The client must enforce time limits, handle pending/denied/expired states, and avoid spamming polls.

### 6.3. ROPC and Password Sharing

ROPC causes the client to collect the resource owner's password and exchange it directly for a token. This breaks the boundary between client and authorization server, and struggles to support MFA, passkeys, federation, passwordless authentication, and interactive authentication policies. Do not use ROPC in new designs; migrate to Authorization Code Flow with PKCE or another appropriate flow.

## 7. Delegated Access and App-Only Access

Distinguishing the two token types is crucial so the resource server does not confuse application permissions with user permissions.

| Attribute | Delegated Access | App-Only Access |
| --- | --- | --- |
| Acting entity | Client acting within permissions delegated by a user/authority. | Client/workload acting under application permissions. |
| Resource owner | A user or authority grants permissions per policy. | Not necessarily an end user in the grant. |
| Token may represent | User subject and client/actor, delegated scopes. | Client/application identity and application permissions. |
| API-side checks | Permissions of client, user, tenant, resource, and context. | Permissions of workload, tenant/resource, and application policy. |
| Example | Calendar app reading student An's schedule. | Background job syncing tenant-wide course catalog per admin approval. |

Do not infer whether a token is delegated or app-only solely from the fact that it is a JWT. Follow the issuer's token contract, claims/introspection, and resource server configuration. In some profiles, claims like `sub`, `client_id`, `azp`, `scope`, `roles`, or others carry specific meanings; there is no single universal interpretation across all providers.

## 8. Resource Owner, Subject, and Account Mapping

A real-world resource owner may have multiple accounts, multiple tenants, or multiple linked identities. Conversely, an account may represent an organization or workload. Therefore, servers should not map permissions solely by email or display name.

When receiving federation/OIDC results, mapping typically relies on issuer and subject identifiers per policy, such as the `(iss, sub)` pair. When receiving an OAuth token, the resource server must interpret subject/actor according to the issuer's token profile. Never automatically assume `sub` is always the resource owner or always an end user.

### 8.1. Which Resources Does the Resource Owner Have Permissions On?

For example, An is a student in tenant `org-7`. An can grant a calendar app permission to read An's study schedule. An does not automatically have authority to let the calendar app read schedules of all students in `org-7`, nor does An have tenant admin permissions simply because An signed in successfully.

The authorization server needs to verify grant-issuing authority per resource/tenant. The resource server continues checking object-level authorization to prevent a client from swapping `user_id` in a request and reading someone else's data.

### 8.2. Email Is Not a Durable Linking Key

Emails can change, be recycled, or be compromised. If a client or RP automatically merges accounts merely because emails from two IdPs match, an attacker can take over the old account's data. Identity linking requires proving control over the target account, checking issuer/subject, and applying a dedicated account linking policy.

## 9. Protecting the Resource Owner During Authorization

The resource owner makes the permission decision, but UIs and technical flows can be exploited to deceive them.

### 9.1. Consent Phishing

An attacker can create an application with a name very similar to a legitimate service and request broad scopes. The user sees a familiar screen and agrees without realizing what data the app will access.

Measures:

- Display client name, publisher, and redirect domain clearly.
- Describe scopes in action-oriented language, not just technical strings.
- Warn on sensitive permissions, offline access, or tenant admin permissions.
- Restrict dynamic client registration and require review for high-impact permissions.
- Let users view granted grants and revoke individual grants.
- Monitor anomalous consent, new apps requesting many permissions, or sudden spikes in users granting access.

### 9.2. CSRF and Login/Consent Mix-Up

The client must bind the authorization response to the initiated transaction. Without verifying `state`, an attacker can attempt to attach a session's response to another browser/account or cause login flow confusion.

OIDC also uses `nonce` to bind the ID token to the authentication request. PKCE protects the authorization code from unauthorized exchange by another client. These controls complement rather than replace one another.

### 9.3. Redirect URI and Open Redirect

The authorization server should only forward responses to registered redirect URIs matched by strict rules. Wildcards, arbitrary client-supplied URLs, or open redirects within a valid domain can route authorization codes/tokens to an attacker.

Never use a redirect URI to carry access tokens in a URL. Authorization Code Flow returns a code via redirect; the client exchanges the code at the token endpoint and must verify state/PKCE.

### 9.4. Overly Broad Scopes and Consent Fatigue

If a client always asks for all permissions on first use, users may click agree out of habit. Only request permissions needed for the feature being used; sensitive permissions should be separated, explained, and requested at the right moment. Do not repeatedly prompt pointlessly or pressure users when they decline.

## 10. Resource Owner and Grant Lifecycle

A permission grant has a lifecycle, not a one-time event.

- **Grant creation:** record client, resource owner/subject, tenant, scope, resource, and grant timestamp.
- **Token issuance:** issue access tokens per grant and policy; issue refresh tokens only when needed and protect them.
- **Use:** resource server validates token, scope, audience, and object permissions.
- **Scope change:** client requests additional permissions via the appropriate mechanism; never silently expand a grant.
- **Revocation:** resource owner or authorized admin revokes the grant; the authorization server handles refresh tokens and state per policy.
- **Account lifecycle:** when an account is suspended, offboarded, or loses tenant permissions, related grants must be re-evaluated.

Revoking a grant does not necessarily invalidate all self-contained access tokens immediately. If the resource server only verifies signatures and expiry, old tokens may still be accepted until expiration. For sensitive permissions, introspection, denylists, token versions, session checks, or suitably short access token lifetimes are needed.

### 10.1. Illustrative Grant Table

An authorized grant record might store conceptual fields:

```json
{
  "grant_id": "grant-82a",
  "client_id": "calendar-integration",
  "resource_owner_id": "usr-57",
  "tenant_id": "org-7",
  "resource": "learning-calendar-api",
  "scopes": ["calendar.read"],
  "created_at": "2026-11-22T05:00:00Z",
  "status": "active"
}
```

This is a data model example, not an OAuth standard structure. Do not put the entire grant record or personal data inside the access token unnecessarily. Grants must link to a stable internal identifier and be revocable.

## 11. Threat Model for Resource Owner Authorization

| Threat | How It Occurs | Impact | Control |
| --- | --- | --- | --- |
| **Consent phishing** | Spoofed app requests broad permissions. | User grants data access to a malicious client. | Clear client identity, scope descriptions, app review, grant management. |
| **Authorization response CSRF** | Response attached to a browser/session that did not initiate the transaction. | Wrong account or wrong client logged in/consented. | State, PKCE, nonce per flow, and transaction binding. |
| **Open redirect** | Authorization code forwarded to an attacker-controlled URL. | Code exposure and potential token exchange if PKCE/client binding is missing. | Exact redirect URI, eliminate open redirects, PKCE. |
| **Scope escalation** | Client requests or is granted broader permissions than needed. | Data/action access beyond intended purpose. | Least privilege, clear consent, admin policy, and resource server enforcement. |
| **Account linking takeover** | Merging accounts by email or unstable attributes. | Assigning grants and data to the wrong person. | Issuer/subject mapping, proof of account control, dedicated linking process. |
| **Confused deputy** | Client/service with broad permissions exploited to access another user's resources. | Privilege escalation via an intermediary service. | Bind subject, actor, tenant, resource, and object-level authorization. |
| **Device code phishing** | User enters an attacker-initiated code without checking the client. | Token issued to the attacker's device. | Display client/purpose, user awareness, code expiry, rate limit. |
| **Token replay/theft** | Access/refresh token stolen and reused. | Unauthorized resource access. | TLS, token protection, audience/scope, sender-constraining when suitable, rotation/revocation. |
| **Admin consent abuse** | Admin grants tenant-wide permissions to an untrusted client. | Impacts many accounts and organizational data. | Approval, app verification, least privilege, audit, and review. |
| **Stale grant** | Grant persists after user leaves or changes tenant. | Client continues accessing no-longer-permitted data. | Lifecycle events, revocation, account/tenant policy checks, and review. |

## 12. Practical Scenario: Calendar App Requesting Overly Broad Read Permissions

**Context:** Student An wants to connect a calendar app. The app requests `calendar.read`, `profile.read`, `courses.read`, and `certificates.issue`. The consent screen simply states "Application wants to access your account." An clicks agree.

**Analysis:**

1. An is the resource owner within the scope of personal data An is authorized to grant.
2. The client is requesting permission to issue certificates, an action unnecessary for calendar syncing.
3. Consent does not explain specific actions and resources, making it hard for An to evaluate.
4. If the API only checks token validity without checking scopes/objects, the client can exercise permissions beyond need.
5. If An is a tenant member, personal consent does not automatically grant read access to other students' data.

**Redesign:**

- Client only requests `calendar.read` for the calendar sync feature.
- Consent clearly describes the schedule data to be read, which client receives permission, and where permissions can be revoked.
- Authorization server stores the grant bound to the proper client, subject, and tenant.
- Access token has an audience matching the calendar API and minimal scope.
- Resource server checks subject, tenant, resource ownership, and grant status per policy.
- When An disconnects, the authorization server revokes the grant/refresh token; the resource server has a mechanism limiting how long old tokens continue to be accepted.

**Open question:** If the organization wants the calendar app to sync schedules for all employees, is An's consent sufficient? No. This is an organization/tenant-level permission and requires admin consent or an authorized approval policy; An can only grant permissions within the scope An is authorized to represent.

## 13. Resource Owner Flow Design Checklist

- [ ] Identify who the resource owner is in each data domain and who has authority to grant permissions.
- [ ] Distinguish resource owner, client, authorization server, and resource server.
- [ ] Separate authentication from authorization; use OIDC when an identity authentication result is needed.
- [ ] Use Authorization Code Flow with PKCE for appropriate user applications; avoid ROPC.
- [ ] Bind transactions with state, PKCE, and nonce per protocol.
- [ ] Register exact redirect URIs; eliminate open redirects.
- [ ] Display understandable client identity, resources, actions, and scopes on consent.
- [ ] Request minimal permissions only; separate sensitive permissions and admin consent.
- [ ] Distinguish delegated access from client credentials/app-only tokens.
- [ ] Map subject/issuer/account stably; never auto-link solely by email.
- [ ] Resource server verifies issuer, audience, scope, tenant, object, and business conditions.
- [ ] Provide UI/processes to view and revoke grants; handle tokens/refreshes/sessions per policy.
- [ ] Handle account disablement, tenant membership changes, and user lifecycle.
- [ ] Audit grant issuance, exchange, use, and revocation; never log access/refresh tokens.
- [ ] Test consent phishing, response CSRF, device code phishing, cross-tenant access, and token replay.

## 14. Self-Check Questions

**1. Who is the resource owner in OAuth?**  
The entity capable of granting access to a protected resource; in user-facing applications, typically the end user with rights over that data.

**2. Does the resource owner send their password to the client?**  
They should not. In Authorization Code Flow, the user authenticates at the authorization server; the client receives an authorization code and exchanges it for tokens per protocol.

**3. Is the resource owner identical to the subject in every access token?**  
No. Subject meaning depends on the grant and token profile. Client Credentials may represent a client/workload rather than an end user.

**4. How do consent and authentication differ?**  
Authentication verifies the principal; consent is a way of recording the permission grant decision. That a user is signed in does not mean they agreed to every scope.

**5. Does Client Credentials Grant have an end-user resource owner?**  
Not necessarily. The client acts under its own application permissions; the resource server must recognize an app-only principal.

**6. Why should email not be used to automatically merge accounts?**  
Email can change or be reassigned and is not a stable federation identifier. Mapping must use issuer/subject and a process proving control of the target account.

**7. If the resource owner revokes a grant, do all access tokens become invalid immediately?**  
Not necessarily. It depends on whether the resource server uses introspection, a denylist, version/session checks, or only validates JWTs until expiry.

**8. Does one student's consent grant read access to data across the entire tenant?**  
No. A user can only grant permissions within their own authority. Organizational permissions require admin consent or an authorized policy.

**9. Why doesn't scope replace object-level authorization?**  
Scope only limits groups of actions; the API must also verify that the specific resource belongs to the subject/tenant and the caller is authorized to access it.

**10. How can a resource owner revoke permissions?**  
Via grant management mechanisms provided by the authorization server or organization; the system must handle refresh tokens, sessions, and how long current tokens remain accepted.

**Key Takeaway:** The resource owner is the entity authorized to grant access to a protected resource. OAuth lets a client receive bounded permissions without obtaining the user's password; however, the authorization server must bind the exact client, subject, scope, and transaction, while the resource server must verify tokens, tenants, objects, and policy. Protecting the resource owner's decision requires transparent consent, CSRF/phishing-resistant flows, proper account mapping, and revocation capabilities throughout the lifecycle.
