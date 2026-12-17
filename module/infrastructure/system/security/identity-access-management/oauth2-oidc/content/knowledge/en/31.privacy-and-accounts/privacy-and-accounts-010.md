# Boundary of Responsibility Between Provider and Application

In OAuth 2.0 and OpenID Connect (OIDC), the Identity Provider (IdP) or OpenID Provider (OP) typically handles user authentication and issues identity assertions; the Authorization Server (AS) evaluates granted permissions and issues tokens; and the relying party (RP) application uses those results to deliver user experiences and manage accounts within the product's scope. One vendor may fulfill both OP and AS roles, yet protocol responsibilities must still be distinguished.

The critical boundary is: **the provider authenticates and issues assertions/tokens within the provider's scope; the application verifies those results and takes responsibility for its own internal accounts, business permissions, data, and sessions**. The provider does not decide which orders a user can view in the application; likewise, the application must never guess passwords, MFA, or authentication states at the provider without protocol evidence.

## 1. Identifying roles in an integration

Terms may be bundled into a single product offering, yet they represent distinct responsibilities:

| Role | Primary responsibility | Example outputs or state |
|---|---|---|
| Identity Provider (IdP) | Manages user identities and authentication methods; may support federation with external identity sources. | Authentication results, identity attributes, IdP account status. |
| OpenID Provider (OP) | IdP role in OIDC; processes Authentication Requests and issues ID tokens/UserInfo per OIDC. | ID token, UserInfo claims, OP session. |
| Authorization Server (AS) | Handles authorization grants, clients, scopes/resources, consent, and token issuance/revocation. | Authorization codes, access tokens, refresh tokens, introspection/revocation. |
| Relying Party (RP) / OAuth client | Initiates flows, verifies responses/tokens, maps identities, and manages application experience. | Local account, local session, business policies. |
| Resource Server (RS) | Protects APIs and validates access tokens per contract. | Allow/deny decisions for resource requests. |

A single platform can act as both OP and AS; a backend application can act as both RP and API client. Whether deployed together or separately, do not blur responsibilities: identity authentication, OAuth delegation, business authorization, and data management are distinct decisions.

## 2. The provider is responsible for authentication and issued identity

In an OIDC flow, the provider is typically responsible for:

- Verifying users through configured methods: passwords, passkeys, MFA, federated logins, or other factors.
- Managing provider credentials and authenticators, including enrollment, updates, recovery, and revocation.
- Enforcing login policies, risk detection, and locking/suspending provider accounts.
- Maintaining the OP SSO session and performing reauthentication upon supported requests.
- Issuing ID tokens and UserInfo claims per OIDC, client registration, consent, and claim-issuance policy.
- Publishing issuer, endpoints, JWKS, and metadata needed by RPs to verify results.

Applications must not treat redirecting to a provider as proof that a user signed in. The RP must verify the authorization response, exchange the code properly, and validate the ID token: signature, `iss`, `aud`, expiration, `nonce` if sent, and required claims per flow/profile.

A provider may verify an email address under its own process and issue `email_verified=true`. That only means the provider verified the email per its policy; it does not prove email is a durable identifier, does not guarantee email will not change, and is not sufficient to merge two local accounts.

## 3. The application is responsible for local accounts and business authorization

After verifying the external identity, the application decides how to create or link a local account. The application is responsible for:

- Mapping external identities to internal accounts using stable identifiers.
- Managing profiles, preferences, business data, and product account status.
- Assigning roles, permissions, tenants, ownership, and business authorization conditions.
- Enforcing authorization checks on every API and resource, even when an access token is valid.
- Managing local sessions, timeouts, logout, and reauthentication steps required by the product.
- Handling account linking/unlinking, local account locking, access recovery, and deleting application-owned data.

The provider confirms an authenticated subject; the provider does not automatically grant `tenant_admin` in an order management system unless both parties share an explicit claim/policy contract and the application trusts that source. Even when an access token contains `roles` or `groups`, the RS must still validate issuer, audience, token type, expiration, scopes, and business conditions like tenant or resource ownership.

Never treat `scope` as an internal role. Scopes typically express what APIs a client may invoke; roles/permissions express a subject's privileges in the application's business model. A token with `orders.write` does not automatically authorize modifying every order.

## 4. External identifiers: use the `(iss, sub)` pair

In OIDC, `sub` is the subject identifier within the issuer's scope. To identify an external account, applications should use the verified `(iss, sub)` pair, rather than relying solely on email, username, or display name.

Example linking record:

```json
{
  "local_account_id": "acct-8341",
  "identity_issuer": "https://id.example.com",
  "identity_subject": "user-2481",
  "linked_at": "2026-12-04T10:00:00Z"
}
```

Key principles:

- `sub` has meaning only within its issuer; identical `sub` strings from two different issuers represent two distinct identities.
- `email`, `preferred_username`, and display names can change or be reused; never use them as the sole linking key.
- `email_verified=true` does not turn an email into a permanent identifier key.
- Providers may use pairwise subject identifiers, giving the same person different `sub` values across different clients/sectors. Applications should not infer that two differing subjects are the same individual.
- When a provider changes issuer, migrates tenants, or alters subject strategies, follow a verified migration/linking workflow; never auto-merge by email.

If a user wants to link an additional IdP, the application must verify the current identity and new identity in separate transactions, require explicit confirmation, and verify the new identity is not linked to another account. Never auto-merge accounts merely because two tokens carry the same email.

## 5. Claims, UserInfo, and the principle of data minimization

Providers should release only claims required by clients/resources per scopes, consent, and policy. Applications should request and retain only claims genuinely needed for features.

| Data | Usually managed/issued by provider | What should the application do? |
|---|---|---|
| `iss`, `sub` | Issuer and subject identifier. | Verify and use `(iss, sub)` to map identities. |
| `email`, `email_verified` | Email and verification status per provider policy. | Store only if needed by the product; display source/status and support update workflows. |
| `name`, `given_name`, `family_name`, `picture` | Profile attributes shared by provider. | Fetch only needed fields; do not treat as always fresh or immutable. |
| `phone_number`, `address` | Potentially sensitive personal data. | Request only with clear purpose; limit access and retention duration. |
| `acr`, `amr`, `auth_time` | Authentication context/level/method/time if issued by provider. | Evaluate per agreed policy; never interpret custom values arbitrarily. |
| Custom `roles`, `groups`, `tenant_id` | Custom claims issued by provider or governance system. | Use only with clear semantic, data source, scope, and update contracts. |

ID tokens are meant for OIDC clients and contain claims for authentication purposes. The UserInfo endpoint returns claims for the corresponding subject when the client presents a valid access token. Access tokens are intended for resource servers; do not use them as user profiles or parse opaque tokens yourself.

Never store full ID tokens or UserInfo responses as unbounded profile copies. Define which fields must be stored, purpose, retention, access points, update paths, and deletion methods. If only an identifier is needed for sign-in, `(iss, sub)` and minimal attributes may suffice.

## 6. Provider consent vs. in-application agreements and choices

OAuth consent is the decision allowing a client to access resources/scopes under a grant. The AS may show a consent screen, apply previously stored consent, or enforce organizational policies. OIDC scopes like `profile` and `email` request claim groups; API scopes like `orders.read` request API access boundaries. Granted scopes must be interpreted under the contract between client, AS, and RS.

Applications may require users to agree to terms of service, privacy policies, cookies, data sharing, or marketing preferences. These are product- and legal-level choices, not automatically equivalent to OAuth consent. Conversely, a user approving scopes at the provider does not mean they consented to every data processing purpose in the application.

| Decision | Who is responsible? | Example |
|---|---|---|
| Granting OAuth scopes/resources | AS/provider per grant, consent, and policy. | Letting a client read `orders.read`. |
| Releasing OIDC claims | OP per scopes, consent, client, and policy. | Sharing `email` or `profile`. |
| Product terms and privacy notices | Application/product operator. | Disclosing purpose for storing profiles and order history. |
| Internal business permissions | Application/resource server. | Allowing staff to view orders within their tenant. |
| Revoking OAuth grants | AS/provider, per endpoints and policy. | Stopping refresh tokens from issuing new access tokens. |
| Deleting application data | Application per product workflows and obligations. | Deleting profiles, history, or account data upon valid request. |

Applications must clearly describe which data is received from the provider, which features use it, and whether it is shared externally. Never use OAuth consent for one purpose to infer consent for another purpose.

## 7. Provider sessions and application sessions have separate lifecycles

The OP may maintain an SSO session via provider cookies. The RP usually creates its own local session after verifying OIDC results. Both sessions may expire or be revoked at different times.

The application is responsible for local sessions:

- Creating a session after validating authentication results and mapping the local account.
- Regenerating session IDs after sign-in or privilege changes to mitigate session fixation.
- Configuring idle timeouts, absolute timeouts, `Secure`, `HttpOnly`, `SameSite` cookies, and appropriate host/path scopes.
- Terminating server-side sessions on logout, local account lock, or risk detection.
- Never treating a successful refresh token grant as proof the user recently interacted or reauthenticated.

The provider is responsible for OP sessions and session detection/termination mechanisms such as RP-Initiated Logout, Front-Channel Logout, or Back-Channel Logout. Applications must inspect metadata/client registration and handle logout events properly; never assume every provider supports all mechanisms.

Local logout does not necessarily end the OP SSO session. OP logout also does not automatically revoke all issued access tokens or delete local account data. When tokens/grants must be revoked, the application must call supported revocation mechanisms; when data must be deleted, a dedicated workflow is required.

## 8. Account lifecycle: creation, linking, locking, and deletion

Account lifecycles involve at least two layers: the account at the provider and the account inside the application. They may have a one-to-many or one-to-one relationship by design, but never assume both sides are always created, locked, or deleted simultaneously.

| Event | Provider typically handles | Application must handle |
|---|---|---|
| Registering new identity | Create and verify identity per provider policy. | Create local account when onboarding completes and policy allows. |
| Changing password/passkey/MFA | Manage provider credentials and authenticators. | Never store provider credentials; may require reauthentication per app policy. |
| Locking provider account | Block or restrict authentication at provider. | Detect when tokens/sessions become invalid; enforce local status per contract and risk. |
| Locking application account | Does not necessarily know or control local state. | Deny product login/authorization, terminate local sessions, and audit. |
| Linking second IdP | Authenticate external identity and issue OIDC results. | Verify `(iss, sub)`, require confirmation, and store mapping securely. |
| Unlinking IdP | May revoke related grants/consents if requested. | Verify user retains another access/recovery method before unlinking. |
| Deleting provider account | Delete/anonymize identity per provider process. | Do not assume local account and app data auto-delete; handle under separate policy. |
| Deleting application account | Does not necessarily delete identity at provider. | Delete/anonymize app-owned data, revoke related sessions/grants if needed, and confirm outcome. |

Deleting an account on one side does not automatically delete the account on the other. UIs must make clear whether the user is deleting their application account, removing a sign-in method, or requesting identity deletion at the provider. Never use the phrase "delete account" for actions with different outcomes.

## 9. Lock states, revocation, and event synchronization

Providers can lock identities, terminate OP sessions, or revoke grants. Applications can lock local accounts, remove roles, or terminate local sessions. To coordinate, both sides must define which events are sent, acceptable latency, and handling when events are missed.

Mechanisms that may be used:

- **Token introspection:** RS asks AS if a token is still active—often useful for opaque tokens or online state checks.
- **Token revocation:** Client sends a token to the revocation endpoint per RFC 7009; outcome and scope depend on the AS.
- **Back-Channel Logout:** OP sends a signed Logout Token to the RP endpoint to end associated local sessions.
- **Front-Channel Logout/Session Management:** Browser/iframe mechanisms subject to third-party cookie restrictions and browser policies.
- **Custom events/webhooks:** Provider and application may exchange account status events under a dedicated security contract; must verify signatures, origin, timestamps, replay, and idempotency.
- **Reauthentication/step-up:** Application requests fresh authentication when higher assurance or recency is required, using supported OIDC parameters/claims.

Not every password change forces termination of all OP sessions; not every logout immediately revokes access tokens. Applications must know what the provider actually guarantees. For high-risk actions, do not rely solely on a stale claim in a long-lived JWT; introspection, policy lookups, or reauthentication may be needed.

## 10. Privacy and data flows between provider and application

Provider and application see different slices of user activity:

- The provider typically knows which client requested sign-in, authentication timestamps, methods/assurance used, consent, and certain device/risk signals per provider policy.
- The application typically knows business actions, product data, usage history, local profiles, and tenant permissions.
- The provider does not inherently need to know every business action after issuing tokens.
- The application does not inherently need the provider's full profile, credentials, or authentication history.

Design principles:

1. **Data minimization:** Request only scopes and claims needed for features; omit `profile`, `email`, `phone`, or `address` without a specific purpose.
2. **Purpose limitation:** Clearly state whether data is used for login, contact, personalization, or business operations; do not repurpose outside disclosed purposes.
3. **Retention:** Define retention durations for claims/profiles, sign-in logs, and account mappings; delete or anonymize when no longer needed per policy and obligations.
4. **Access control:** Restrict staff and services able to read identity data; audit sensitive data accesses.
5. **Transparency:** Explain which fields the provider shares and which fields the app stores/processes; provide ways to update, unlink, or request deletion.
6. **Separation:** Never send provider passwords, MFA secrets, recovery codes, or refresh tokens to applications if protocols do not require it and designs forbid it.

Legal roles such as data controller, processor, or joint controller depend on purpose, processing decision-making, contracts, and applicable law; OAuth/OIDC does not determine those legal roles. Parties must agree on data responsibilities, data subject request handling, incident notifications, and retention durations.

## 11. Interaction model and end-to-end responsibility example

A sign-in and application usage flow may proceed as follows:

```mermaid
sequenceDiagram
    participant U as User
    participant RP as Application / RP
    participant OP as Identity Provider / OP / AS
    participant API as Resource Server
    U->>RP: Choose sign in
    RP->>RP: Generate state, nonce, PKCE verifier
    RP-->>U: Redirect Authorization Request
    U->>OP: Authentication Request
    OP->>OP: Authenticate, apply MFA/policy and consent
    OP-->>U: Redirect with authorization code
    U->>RP: Callback code + state
    RP->>RP: Verify state and exchange code with PKCE
    RP->>OP: Token request
    OP-->>RP: ID token and access token
    RP->>RP: Validate ID token, map (iss, sub), create local session
    RP->>API: Request with access token
    API->>API: Validate token and business policy
    API-->>RP: Resource response
    RP-->>U: Application experience
```

Division in the flow:

- RP creates `state`/`nonce`/PKCE and protects callback transactions.
- OP authenticates the user, enforces policy/consent, and issues codes/tokens.
- RP validates the ID token, maps the identity, and decides whether to create a local account/session.
- RS validates the access token by issuer/audience/scope and enforces resource policies.
- The application is responsible for storing business data, roles, permissions, and handling local data deletion requests.
- The provider is responsible for credentials, OP sessions, and events/tokens within the provider's committed scope.

## 12. Responsibility and operations agreement checklist

Before integrating a provider into a product, align on:

1. Which roles is the provider fulfilling: IdP, OP, AS, or a combination?
2. From which metadata source are issuer, client ID, redirect URIs, JWKS, token endpoint, UserInfo, revocation, and logout endpoints obtained?
3. Which authentication/MFA methods, `acr`, `amr`, `auth_time`, and account recovery does the provider guarantee? In which scenarios does the app require step-up?
4. Which claims are issued, under which scopes/consent, whether pairwise subjects exist, and how claims can change?
5. How does the app use `(iss, sub)` to map local accounts; what verification and consent does account linking require?
6. How are OAuth consent, claim-sharing consent, product terms, and marketing choices separated?
7. Which roles/permissions/tenants are managed by the app; which provider claims serve only as policy inputs?
8. How do OP sessions, RP local sessions, access tokens, refresh tokens, and grants differ in timeouts and revocation?
9. Which logout/account status events does the provider send; how are verification, retries, replay protection, and missed events handled?
10. When a provider account is locked/deleted, which local accounts and data does the app lock/delete? When an app account is deleted, must the provider be notified?
11. Who handles data access, correction, deletion, or export requests; what are the deadlines and proof of completion?
12. Which logs are shared between both parties; are tokens, secrets, credentials, and unnecessary personal data stripped?
13. Who handles incident response, revoking client credentials, rotating keys, notifying users, and auditing investigations?
14. Are tokens with wrong issuer/audience, missing claims, pairwise subjects, email changes, account linking, delayed logout, and deletion tested?

Providers and applications must coordinate, yet cannot replace each other's responsibilities. The provider authenticates and issues claims/tokens per contract; the application verifies results and manages local accounts, business permissions, sessions, and product data. When this boundary is clearly documented across architecture, client registration, consent, operations, and user support workflows, systems avoid mis-granting permissions, mis-merging accounts, or processing data beyond necessary purposes.
