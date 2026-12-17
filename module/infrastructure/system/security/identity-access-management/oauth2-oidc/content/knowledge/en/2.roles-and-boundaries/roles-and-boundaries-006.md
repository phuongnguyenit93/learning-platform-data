# Users, applications, and service accounts

In an OAuth 2.0 and OpenID Connect (OIDC) system, users, applications, and service accounts are distinct principals. A user is a human who can log in and approve permissions; an application is software that requests permissions and calls APIs; a service account or workload identity represents an automated software component. Conflating these identities into a single concept makes a system prone to granting wrong permissions, misattributing who performed an action, and exposing overly broad credentials.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module focuses on distinguishing OAuth 2.0 for authorization from OIDC for authentication, while exploring authorization codes, PKCE, scopes, access tokens, ID tokens, token validation, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications. The content here applies at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## 1. Why distinguish users, applications, and service accounts?

Consider a task management application. An employee logs into the app with a corporate account, connects their personal calendar so the app can read busy times, while a background job periodically sends notifications to a messaging system.

In this scenario there are at least three identities:

- **User** is the employee using the application. The user's identity indicates who logged in and who can approve access permissions to their data.
- **Application** is the task management software registered with the Authorization Server. `client_id` identifies the application in the OAuth protocol.
- **Service account or workload identity** represents the background process sending notifications. This identity allows the system to recognize and limit the permissions of an automated component.

These identities may appear together in a single request, yet they answer different questions: who is using the product, which software is requesting permissions, and which server component is performing automated work. When an API receives an access token, it needs to know whether the token represents the user's permissions, the application's permissions, or a combined context per the system's contract.

A foundational principle is that **each identity has its own lifecycle, credentials, and permissions**. A user's password is not a client secret; `client_id` is not a user ID; a workload key is not an employee's login credential. Separating identities enables revoking or replacing one identity without forcing the invalidation of others.

## 2. Identity concepts and OAuth roles

### Users and user accounts

A **user** is the human or end principal interacting with an application. A **user account** is the record a system uses to manage that person: login credentials, status, profile attributes, organization, roles, and security settings.

One person may have multiple accounts across different systems. An HR system account, an identity provider account, and a profile inside an application may be linked to the same person while having different IDs and lifecycle rules. Therefore, email, display name, or an internal ID in one system should not be assumed to be a global identifier for that person.

In OAuth, the user typically acts as the **Resource Owner** when they have authority to grant a client access to their data. Resource Owner is a role in the protocol, not necessarily always an individual; a resource may belong to an organization or another principal depending on the system model.

### Client application

A **client** is software that initiates authorization requests and uses tokens to call protected resources. A client is registered with the Authorization Server and has a `client_id` so the server identifies the application's configuration, such as redirect URIs, client type, and grant policies.

`client_id` identifies the application, not the user opening the application. If a thousand employees use the same SaaS app, they typically go through one client registration, even though each person has their own account and data permissions. Conversely, the same person can use multiple different clients to access the same service.

OAuth classifies clients by their ability to keep client credentials secret:

- **Public clients** cannot keep a static secret confidential from the user or anyone able to inspect the program. Browser-based apps and native apps on user devices generally fall into this category. Do not embed a `client_secret` and treat it as a protected secret.
- **Confidential clients** have an environment capable of protecting credentials, usually an operator-managed backend. The client can authenticate with the Authorization Server using a supported method, such as a securely stored client secret, a certificate, or a stronger client authentication mechanism.

This classification refers to the application's ability to protect credentials, not whether the application is trustworthy or what permissions the user has. A confidential client can still request overly broad scopes; a public client can still implement Authorization Code with PKCE securely if it follows protocol requirements.

### Service accounts and workload identities

A **service account** is an identity not directly representing a human, issued to a backend application, daemon, scheduled job, or workload that needs to access resources. Some platforms call this identity a service principal, machine identity, or workload identity. Naming and storage depend on the platform, but the shared goal is identifying an automated component and limiting its permissions.

For example, a report-aggregation job may need to read data from a reporting store every night. The process should have its own identity with read permission strictly for the required dataset. An administrator's personal account should never be used to run background jobs, because when the employee changes roles or leaves, automated operations may break or continue running with inappropriate permissions.

Service accounts and OAuth clients are related, though not always the same object. `client_id` identifies a client registration in the Authorization Server; a service account is the workload identity or subject to which the system attaches permissions. A provider may map them directly, or require the client to authenticate and then issue a token with a subject representing the service account. Read the provider's contract to know which principal a token represents.

### Authorization Server, Resource Server, and Identity Provider

The **Authorization Server (AS)** accepts authorization requests, enforces policies, authenticates clients, and issues tokens. When an interactive user is involved, this system typically coordinates with login and consent mechanisms.

The **Resource Server (RS)** is the API or service protecting resources. It receives access tokens, validates them according to the trust contract, and decides whether to allow the requested operation.

The **Identity Provider (IdP)** is the system that authenticates and provides identity information. In many deployments, the IdP and Authorization Server are integrated or operated by the same vendor. Even so, these are two distinct logical responsibilities: the IdP authenticates the principal, while the Authorization Server decides whether to issue a token and with what permissions to the client. OIDC standardizes the user authentication layer on top of OAuth 2.0.

## 3. Role map: who is who in a request?

| Component | Question to answer | Common identifiers | Primary responsibility |
|---|---|---|---|
| User | Who is interacting? | Account ID; in OIDC, `sub` within issuer scope | Logging in, approving or denying permissions when requested. |
| Client application | Which software is requesting permission? | `client_id` | Initiating the OAuth flow, protecting client credentials, and using tokens for their intended purpose. |
| Service account/workload | Which automated component is running? | Service principal, workload, or subject ID per platform | Authenticating the workload and executing tasks with limited permissions. |
| Authorization Server | Who decides to issue tokens? | Issuer (`iss`) and client configuration | Verifying requests, enforcing policies, issuing or revoking tokens. |
| Resource Server | Who protects the API/resource? | Audience or resource identifier | Validating access tokens and checking permissions on the specific resource. |

Not every token contains all of the identifiers above. An access token may be an opaque string, or structured with claims according to the provider's profile. Rely on the token specification and trust configuration rather than guessing identities from field names or seemingly readable content.

## 4. Two authorization models: delegated and app-only

One of the most important boundaries is distinguishing permissions granted on behalf of a user from permissions belonging to the application/service itself.

### User-delegated permissions (delegated access)

In the delegated model, the user logs in and allows the client to access resources within the approved scope. The client is the application making the call, and the user is the principal on whose behalf access is delegated. The Authorization Server may grant scopes corresponding to permissions allowed by the user and policy.

Example: an employee connects their calendar to a task management app. The app needs to read busy times to suggest meeting slots. The employee approves a read-only scope; the app calls the calendar API with the issued access token. The API must check both the permissions expressed in the token and the employee's permissions on the specific calendar.

Authorization Code is commonly used for this interactive flow. The client generates `state` and a PKCE verifier/challenge, sends the user to the authorization endpoint, receives an authorization code at the redirect URI, and exchanges the code at the token endpoint. For public clients, PKCE is especially important because the app cannot securely keep a static client secret.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client application
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Chooses to connect data
    C->>AS: Requests permission with scope and PKCE
    AS->>U: Login and consent if needed
    AS-->>C: Authorization code via redirect
    C->>AS: Exchanges code with code_verifier
    AS-->>C: Issued access token
    C->>RS: Calls API with access token
    RS->>RS: Validates token and user permissions
    RS-->>C: Returns permitted data
```

In this model, one should not simply describe the action as "the user calls the API" if in reality the client sends the HTTP request. More accurately: the client calls the API with a token issued in the user's authorization context. Logs should record sufficient information to distinguish the calling application, the represented user, and the affected resource, within what token data permits.

### Permissions of the application or service itself (app-only access)

In the app-only model, no end user participates in the authorization request. A service authenticates with the Authorization Server using its own identity and receives an access token representing the client or workload per the provider's contract. OAuth defines the **Client Credentials Grant** for cases where the client acts on its own behalf or based on an agreement established with the Authorization Server.

Example: a report-aggregation job needs to read aggregated data nightly. It uses a registered workload identity to obtain a token, then calls the reporting API with permission to read the designated dataset. There is no need to simulate a logged-in employee, nor should this action be tied to an operator's personal account.

```mermaid
sequenceDiagram
    participant W as Workload / service
    participant AS as Authorization Server
    participant RS as Resource Server
    W->>AS: Client authentication and token request
    AS->>AS: Validates identity and application permissions
    AS-->>W: App-only access token
    W->>RS: Calls API with access token
    RS->>RS: Validates token and workload permissions
    RS-->>W: Returns permitted result
```

Client Credentials is suitable for machine-to-machine communication when permissions belong to the application/service. This flow is not a way to log in a user. If a task needs to act on behalf of an employee, a delegated model or an appropriate provider-supported authorization mechanism must be used, rather than manually attaching a username to an app-only request.

### Comparing the two models

| Criterion | Delegated access | App-only access |
|---|---|---|
| Principal granting permission context | User together with Authorization Server policy | Client/workload per configuration and agreement with Authorization Server |
| Is an end user present in the grant flow? | Usually yes; may use an existing login session | No |
| Identity making the HTTP call | Client application | Workload/client application |
| Represented permissions | Permissions delegated on behalf of the user, combined with client/API policies | Permissions of the application or workload itself |
| Common OAuth flow | Authorization Code + PKCE | Client Credentials |
| Example | App reading an employee's consented calendar | Background job reading the reporting store |
| Critical checks at API | Valid token, scope, and user permissions on the resource | Valid token, application/workload permissions, and resource scope |

One should not infer solely from the grant name that every token from a provider has the same structure. Some platforms represent delegated permissions and application permissions with different claims; others use opaque tokens or custom profiles. The Resource Server must follow the configured contract.

## 5. Reading the true meaning of ID tokens and access tokens

OIDC adds identity authentication to OAuth 2.0. When a client requests the `openid` scope, the Authorization Server may issue an **ID token** so the client knows the user authentication result. The ID token is issued for the OIDC client (Relying Party), not as a general token for any API to accept.

An ID token is typically a JWT with several key claims:

| Claim | Meaning | Safe interpretation |
|---|---|---|
| `iss` | Issuer that issued the token | Must match the issuer trusted by the client. |
| `sub` | Subject identifier within the issuer scope | Use in combination with `iss`; do not assume it is a global ID or email. |
| `aud` | Intended audience of the token | Must include the OIDC client expected to receive the ID token. |
| `azp` | Authorized party in OIDC-specified cases | Check when required, especially when audience has multiple values. |
| `iat`, `exp` | Issuance and expiration timestamps | Validate time validity according to policy. |
| `nonce` | Value binding the response to the initial authentication request | Match against the nonce the client sent when the flow requires a nonce. |

The `sub` value is generally stable within the issuer scope and may be designed as public or pairwise to limit correlation of the same user's activity across clients. Thus, two clients may receive different subjects for the same person depending on the provider's policy. Applications should store the `(iss, sub)` pair as the OIDC identity link key within the appropriate scope, and not use email as the default primary key.

An **access token** is sent by the client to the Resource Server to access APIs. It may contain or represent user permissions, application permissions, or a context defined by the provider's profile. Access tokens can be JWTs or opaque. The Resource Server must validate signature or token status, issuer, audience/resource, expiration, and required permissions before processing the request.

Do not treat an ID token as an access token, or take any arbitrary access token to log a user in. The ID token proves authentication info in the OIDC client context; the access token is authorization info for APIs. A token with a `sub` claim does not automatically indicate whether it is a user or a service account without examining the grant type and token issuance contract.

## 6. Distinguishing session types and permission states

In an OAuth/OIDC system, the word "session" is often used for multiple distinct states. Separate at least three layers:

1. **Login session at the Identity Provider/Authorization Server:** indicates whether the user has authenticated with the identity provider. The provider's cookie or session state may save the user from re-entering a password upon returning.
2. **Application session:** indicates whether the browser or app is recognized by your application as an active valid session. Your application may create its own session cookie after completing OIDC.
3. **API access rights:** represented through access tokens and Resource Server policies. Access tokens have their own lifetimes; a surviving IdP login session does not mean every access token remains valid.

Similarly, a workload identity may have its own authentication state, such as a valid credential or certificate. A workload's state is not a user login session. When a user logs out of an application, the system must handle the application session and tokens according to policy; that operation does not necessarily log the user out of the IdP or terminate background jobs carrying separate service identities.

Some systems use refresh tokens to maintain API access after an access token expires. A refresh token is bound to the client and granted authorization; it is not synonymous with a login cookie at the IdP. Revoking refresh tokens, deleting the application session, and terminating the IdP session are distinct operations that can be coordinated under a global logout policy, but should not be treated as the same state.

## 7. Trust boundaries to maintain

### Boundary between user and client

Users authenticate via the identity provider's mechanism. Clients are identified by `client_id` and, if confidential, by a client authentication method. Client authentication does not replace user authentication; user authentication likewise does not prove every request from a client is valid.

Clients must accept only registered redirect URIs, use `state` to bind responses, and use PKCE for Authorization Code. These measures protect the authorization transaction and guard against certain forms of forgery or authorization code theft; they do not replace token verification when calling APIs.

### Boundary between client and Resource Server

A client does not unilaterally decide what permissions its token has. The Resource Server validates the token against trusted issuers and audiences, checks scopes or application permissions, and applies business policy. Do not accept a token just because it is structured as a JWT or signed by an arbitrary key.

Tokens must be transmitted over TLS and never placed in URLs, logs, or locations where they can be unintentionally captured. An API should only accept tokens issued for that API itself; a token's audience intended for another client or API is not automatically valid.

### Boundary between user and workload

Service accounts should have a clear operational owner, purpose, least privilege, and a revocation process. Never use employee accounts for cron jobs, workers, pipelines, or continuously running services. When an employee leaves the organization, their personal account can be locked without breaking workload identities.

Workload credentials must be stored in a secret management system or appropriate workload identity mechanism; prefer short-lived credentials or environment-based identity attestation when supported by the platform. If long-lived keys or secrets are used, there must be a rotation process, restricted access controls, and usage monitoring.

### Boundary between calling service and target service

A service receiving a request from a client and then calling another service must clearly determine whether it is acting on behalf of the user or under its own identity. Do not forward an access token to another API if the token's audience and permissions were not designed for that API. If user context needs to be preserved across multiple services, use a system-supported delegation or token exchange mechanism, while scoping audience and scopes for each hop.

## 8. Permission decisions at the Resource Server

A valid access token only indicates that the request carries a credential accepted under the contract. The API still needs to check specific permissions. An access decision typically evaluates:

- **Caller identity:** client, represented user, or workload, depending on token type and grant.
- **Target resource:** API, tenant, profile, file, calendar, or record being accessed.
- **Action:** read, create, update, delete, approve, or perform administrative tasks.
- **Granted permissions:** scopes or application permissions in the token, along with additional policies.
- **Context:** account status, ownership/sharing relationships, environment, risk, and business rules.

For example, a token with scope `calendar.events.read` may permit reading events generally, but does not mean the user can read every employee's calendar. The API must verify that the calendar belongs to the user or is validly shared. With app-only tokens, the API needs to check whether the application was granted permission to read that exact tenant or dataset.

This is why audit records must separately log **who the user is**, **which application called**, and **which resource was affected**. Good audit logs help trace actions without exposing tokens or sensitive data. Never log access tokens, refresh tokens, client secrets, or authentication codes.

## 9. Examples applied by platform

| Context | Identities to distinguish | Typically suitable model |
|---|---|---|
| Web app with backend | User, web client, backend, and target API | OIDC for user authentication; Authorization Code for delegated access. Backend can be a confidential client if credentials can be protected. |
| Mobile app | User, public client installed on device, and API | Authorization Code + PKCE; do not embed static client secrets in the app. |
| Browser-based app | User and public client; browser environment cannot hold client secrets | Use an appropriate flow for public clients, PKCE, and design token/session storage per the app's threat model. |
| Background service or worker | Workload identity and target API; may have no user | Client Credentials or provider-supported workload identity mechanism. |
| Service acting on behalf of a user | Client identity and delegated user context | Delegated token or appropriate token exchange/delegation mechanism; limit audience and scopes. |

The patterns above are architectural guidance. A specific platform may have its own rules regarding client types, credentials, audiences, claims, and token storage. Always check the protocol documentation and token contracts of the Authorization Server and Resource Server in use.

## 10. Common design mistakes

- **Using one shared admin account for all automated tasks.** When credentials leak, the blast radius is huge and it is hard to tell which process used the account. Each workload should have its own identity and least privilege.
- **Treating `client_id` as a user ID.** `client_id` identifies software. Many users can use the same client and one user can use multiple clients.
- **Treating a client secret as a user password.** Client secrets authenticate confidential clients with the Authorization Server; they do not authenticate end users.
- **Using Client Credentials to simulate user login.** This grant represents client/workload permissions. If permissions on behalf of a user are needed, an appropriate delegated flow must be used.
- **Using an ID token to call APIs.** ID tokens are for OIDC clients; APIs require access tokens with appropriate audiences and permissions.
- **Assuming every `sub` is a user ID.** `sub` carries meaning per issuer and token/profile type. Check the grant, issuer, and issuance contract before interpreting it.
- **Checking only scopes while ignoring resource-level permissions.** Scopes do not replace tenant, ownership, sharing, and business-rule checks.
- **Forwarding tokens to every downstream service.** Tokens may have the wrong audience or overly broad permissions for the next service. Each hop needs tokens and permissions suited to its purpose.
- **Assuming application logout automatically revokes all permissions.** Application sessions, IdP sessions, access tokens, refresh tokens, and workload credentials have separate lifecycles; coordinate them under clear policies.

## 11. Design and verification workflow

When designing an OAuth/OIDC integration, answer the following questions before implementation:

1. Which principal needs access: a user, an application, or a workload?
2. Does the request need to represent a specific user, or does the service only need its own permissions?
3. Is the client public or confidential? How can it protect credentials?
4. What token types does the Authorization Server issue, for which audience, and which claims are defined in the contract?
5. How does the Resource Server verify signature/status, issuer, audience, expiration, scope, and permissions on each resource?
6. How do consent, refresh, revocation, logout, and account locking affect each session or identity?
7. Who provisions, stores, rotates, monitors, and revokes workload credentials?
8. Do logs distinguish client, represented user, and workload without leaking tokens or secrets?

For every flow, test both success and denial cases: user declines consent, invalid client, expired token, wrong audience token, missing scope, user loses access to resource, locked workload, or revoked refresh token. This testing confirms that permission boundaries are enforced in the right places.

## 12. Takeaways

Users, applications, and service accounts are three identities with different purposes and lifecycles. A user is typically the Resource Owner and can grant permissions under a delegated model; a client is software identified by `client_id`; a service account or workload identity represents an automated component and usually uses app-only permissions. Authorization Code + PKCE typically serves user-involved flows, whereas Client Credentials serves permissions of the application/service itself. An OIDC ID token confirms identity for the client; an access token grants API access and must be verified by the Resource Server. When designing systems, always distinguish who is using it, which software is calling, which principal the token represents, and which resources the API is allowed to access.

## Reference standards

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, especially roles and Client Credentials Grant.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Core 1.0 — specification for ID tokens, subject identifiers, and user authentication on top of OAuth 2.0.
- RFC 8693 — *OAuth 2.0 Token Exchange*, reference when authorization context needs to be passed across services.
