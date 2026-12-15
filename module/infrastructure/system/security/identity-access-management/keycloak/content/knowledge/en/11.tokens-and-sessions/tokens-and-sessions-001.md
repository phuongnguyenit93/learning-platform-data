# Access Tokens, ID Tokens, and Refresh Tokens

An OIDC login through Keycloak can return an access token, an ID token, and a refresh token. They may appear together in a single response and sometimes look similar in format, yet they serve three distinct responsibilities.

- **Access token:** proof used to call APIs within the granted scope.
- **ID token:** information that helps the OIDC client verify the login result.
- **Refresh token:** a credential used to request new tokens subject to the conditions of the grant and session.

Distinguishing these three types accurately prevents mistakes such as sending an ID token to an API, using a refresh token as a bearer credential, or assuming that logout has invalidated every token still in circulation.

## 1. Core Comparison Table

| Aspect | Access token | ID token | Refresh token |
|---|---|---|---|
| Primary question | What access proof exists for the resource server? | What login result did the client receive? | Can new tokens be requested under this grant? |
| Primary consumer | API/resource server | OIDC client | Authorization server's token endpoint |
| Issuer | Keycloak per configuration | Keycloak in the corresponding OIDC flow | Keycloak when permitted by flow/configuration |
| Typical place sent | Authorization header when calling an API | Client receives and verifies per protocol | Request to the token endpoint |
| Audience/purpose | Permitted target API | Logging-in client | Bound and used per the refresh contract |
| Represents a user? | May be a user or machine identity | Subject's login result per OIDC | Links to grant/session; not itself proof to call an API |
| Should it be sent to every service? | Only to the appropriate recipient | No | No |
| Should the client parse it itself? | Per contract; do not assume every token is a JWT | Handle via a suitable OIDC library | Treat as an opaque credential; do not rely on internal structure |

Do not choose a token type by looking at which string is longer or which payload contains more fields. The recipient and intended purpose are the critical boundaries.

## 2. Three Token Types in a Login Flow

```mermaid
sequenceDiagram
    participant U as User
    participant C as OIDC Client
    participant K as Keycloak
    participant A as API
    U->>C: Start login
    C->>K: OIDC authorization flow
    K-->>C: Code via callback per flow
    C->>K: Exchange code at token endpoint
    K-->>C: ID token, access token, and refresh token when issued
    C->>C: Verify ID token, establish app session
    C->>A: Access token to call API
    A->>A: Verify token and authorize
    C->>K: Refresh token to request new tokens when appropriate
    K-->>C: New token response or error
```

The diagram illustrates the Authorization Code Flow. Not every grant returns all three types.

| Flow | Access token | ID token | Refresh token |
|---|---|---|---|
| Authorization Code with appropriate OIDC request | Per grant | Per OIDC flow | When issued per configuration |
| Implicit | Per response type | Per OIDC response type | Not a standard refresh mechanism for implicit |
| Client credentials | Typically present if grant is valid | Not a user login result | Do not assume refresh dependency by default; deployment options must be checked separately |

Sending a scope name or enabling a mapper does not automatically turn a machine-to-machine flow into a user login.

## 3. Access Token: Proof for Calling APIs

An access token is presented to a resource server to perform actions within the scope granted by the system. The API must verify the token and enforce its own policies.

Example request:

```http
GET /invoices/INV-2048
Authorization: Bearer <access-token>
```

Bearer means the holder of the proof can use it under the corresponding model. If the system uses sender-constrained tokens, both binding issuance and enforcement per profile are required; do not infer it solely from the client authenticating strongly when requesting the token.

### What can an access token carry?

A Keycloak JWT access token may have a condensed payload like:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "user-lan",
  "aud": "billing-api",
  "azp": "finance-web",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice.read"]
    }
  },
  "platform": {
    "tenant_ids": ["tenant-a"]
  }
}
```

This is an example with many claims omitted. The actual structure and data depend on scopes, mappers, flows, and configuration.

The Billing API needs to check:

```text
allowed issuer
signature, algorithm, or verification mechanism matching the token type
audience intended for billing-api
expiration and profile conditions
role in the correct namespace
tenant/resource scope
business conditions
```

The `invoice.read` role does not grant invoice approval. Having the right role still does not allow reading invoices belonging to an out-of-scope tenant.

### The subject is not always an interactive user

With client credentials, `sub` may be a service account. Do not infer that an end user just logged in merely because the token has a `sub` or display name.

Identity must be understood in the context of the issuer. Two realms having the same subject string do not automatically refer to the same person or workload.

## 4. ID Token: Login Result for the Client

The ID token belongs to the OpenID Connect protocol and is used by the client to verify information about the login event. It is not a second access token that can be arbitrarily sent to APIs.

Condensed payload example:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "user-lan",
  "aud": "finance-web",
  "nonce": "nonce-cua-giao-dich",
  "preferred_username": "lan"
}
```

This payload is incomplete and only illustrates the audience difference. Claims actually issued depend on the flow and mappers.

The client must verify using an appropriate library and profile:

- Issuer matches the trusted source of the transaction.
- Signature and algorithm are valid.
- Audience is intended for the right client, along with authorized party conditions when applicable.
- Expiration and time-based conditions.
- Transaction nonce when required/used by the flow.
- Requirements on hashes, authentication time, or authentication level when mandated by the profile.

Do not merely decode and extract `sub`. Do not use email or display name as proof in place of protocol identification and verification.

### An ID token does not prove the user is active at all times

An ID token is proof issued within a specific context. The fact that the client verified it and created an application session does not mean all subsequent account/session states automatically update inside that token.

A new ID token after a refresh operation, when issued, also does not prove that the user just re-entered a password or performed MFA. A token's `iat` and the user authentication time are different concepts.

If the application requires recent authentication or a specific assurance level, it must use the appropriate flow and checks, such as conditions related to `auth_time` and `acr`/`amr` per contract. Do not infer from an `admin` role that the user has completed MFA.

## 5. Why Must APIs Not Use an ID Token Instead of an Access Token?

The two types can share the same issuer, the same subject, and both be validly signed. That does not make them interchangeable.

| Aspect | ID token | Access token |
|---|---|---|
| Purpose | Client login result | Resource server access |
| Typical audience | OIDC client | API per contract |
| Data | Appropriate authentication/identity information | Permissions and data needed for the API |
| Usage | Verified by client in OIDC flow | Verified by API in access request |

If an API only verifies the realm's signature and accepts any JWT, it may accept a token that was not issued for calling APIs.

You must verify token purpose per profile, audience, and related constraints; do not identify token types merely by checking whether the header has `typ=JWT` or the payload has a role field. Mappers can place similar information into multiple token types, yet the protocol purpose remains different.

If a claim needed by the API only exists in the ID token, review the mappers/data contract. Sending the ID token to the API is not an appropriate fix.

## 6. Refresh Token: Ability to Continue Obtaining Tokens

A refresh token is sent to the token endpoint to request new tokens under the associated grant and session. It must not be used as a bearer token to call business APIs.

Because it can mint additional access tokens during its permitted lifetime, a refresh token must be protected as a high-value credential.

### Illustrative request from a confidential client

```http
POST /realms/workforce/protocol/openid-connect/token
Authorization: Basic <thong-tin-xac-thuc-client-do-thu-vien-tao>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token-da-form-encode>
```

The client must authenticate using its registered method, which may differ from Basic. Public clients lack a secure static shared secret and must use parameters/proofs appropriate to their model.

Example body for a public client per the corresponding contract:

```text
grant_type=refresh_token&client_id=portal-spa&refresh_token=<refresh-token-da-form-encode>
```

The Client ID is public identification information and does not protect a refresh token if it is leaked. Storage protection, rotation, or sender constraints must be enforced when used and supported by the design.

PKCE protects the corresponding authorization code step. Do not assume every standard refresh request must resend the code verifier as a client authentication mechanism.

### Refresh does not automatically expand scope

A refresh token is not a key to request any new role or optional scope. Scope remains subject to the granted authorization, current state, and server policy.

If the application needs a newly ungranted scope, use the appropriate authorization mechanism. Do not arbitrarily add `scope=admin` to a refresh request and expect it to create permissions.

## 7. Reading a Token Response

A response may contain:

```json
{
  "access_token": "<access-token>",
  "expires_in": 300,
  "refresh_token": "<refresh-token>",
  "refresh_expires_in": 1800,
  "id_token": "<id-token>",
  "token_type": "Bearer",
  "scope": "openid profile billing-read"
}
```

The lifetimes are examples only. Do not assume access tokens always live 5 minutes or refresh tokens always live 30 minutes.

Distinguish:

- `expires_in` is relative lifetime information per the response, not an absolute timestamp.
- `exp` in a JWT is a time value per the corresponding token convention.
- `refresh_expires_in`, when returned by the deployment, must be handled per the server's contract.
- The absence of a field may reflect a flow/configuration that does not issue that token type.

Do not parse a refresh token to build custom session logic based on internal structure. Even if a version uses a decodable format, clients should rely on the supported protocol and response contract.

## 8. Refresh Token Rotation and Reuse

Keycloak provides options related to revoking/reusing refresh tokens, including rotation configuration and reuse tolerance depending on the version. Do not assume every refresh token is single-use or that every old token remains valid.

If a refresh response returns a new refresh token, the consumer must update its state per contract. A common bug is using the new token while keeping the old one saved, or letting a late-arriving response overwrite a newer one.

### Multiple tabs and multiple replicas

Two places holding the same refresh token can refresh simultaneously. If the rotation/reuse policy does not allow such usage, one request may fail and cause an unintended logout.

Coordination must be designed:

```text
only one refresh operation for the same token state
related requests wait or use an access token that is still valid
update the new token consistently
prevent stale responses from overwriting new state
```

The implementation depends on whether the architecture is an SPA, a backend, or multi-replica. An in-memory process lock does not always protect shared state across multiple instances.

### When a response is lost

The server may have created a new refresh token, but the consumer never received the response. If the old token is no longer accepted, blind retries can keep failing.

You must classify network errors, indeterminate states, and grant errors. When a valid credential cannot be recovered, the application needs an appropriate re-authentication flow; do not skip checks or use an expired refresh token.

## 9. Tokens and Sessions Are Different Layers

A Keycloak system typically involves multiple related states:

| Layer | Purpose |
|---|---|
| SSO session at Keycloak | Records login state and SSO lifecycle |
| Client state/session at Keycloak | Links client activity per deployment model |
| Application session | Cookie/session managed by the application |
| Access token | Issued access proof |
| Refresh token | Proof to continue the grant under conditions |
| External IdP session when brokering | Login state at the upstream provider |

An expired access token does not necessarily mean the user must immediately re-enter their password. The client can refresh if still permitted or initiate a new login flow using a still-valid SSO session.

Conversely, a non-expired access token does not prove that refresh will succeed. The session, grant, client credential, or policy may no longer allow it.

An expired ID token does not automatically dictate that every application session must end at that exact moment; applications have their own session policies. However, an expired ID token must not be used as fresh proof by bypassing verification requirements.

### Idle and maximum lifespan

Session configuration can have idle limits, maximum limits, and corresponding client scopes. Refreshing may affect certain activity states but should not be understood as infinitely extending all maximum limits.

Observe actual configuration rather than treating a single refresh expiration field as the entire session model.

## 10. Offline Access Is Not an Infinite Access Token

When the system permits offline access per configuration and corresponding permissions, the grant/session lifecycle can differ from normal refresh.

Points to keep clear:

- It does not make the access token permanent.
- The credential capable of requesting future tokens still needs protection and revocation.
- Scopes, granted permissions, and corresponding offline limits must be checked.
- Normal logout and offline access revocation must not be assumed to have the same effect.

Do not request offline access for every application merely to reduce how often users log in. It is a decision about permission persistence duration and requires an explicit purpose and operational ownership.

## 11. Freshness of Roles and Attributes

An issued token is a snapshot of data at the time of issuance. Modifying roles, groups, or attributes does not automatically alter an old JWT's payload.

Example:

```text
10:00: access token A1 issued with invoice.approve
10:02: administrator revokes the source granting the approve role
afterward: token A1 still contains the old claim in its payload
```

How long the API still accepts A1 depends on its expiration and the actual revocation/verification mechanism.

A new token may reflect current permission state depending on issuance behavior and configuration, but this must be verified. Do not use a single successful refresh as proof that all authorization caches across the entire system are synchronized.

If business conditions change rapidly—such as a canceled invoice or a user no longer owning a resource—the API may need to check current resource state instead of relying solely on claims inside the token.

## 12. Logout, Credential Changes, and Revocation Are Different Actions

| Action | Impact to evaluate separately |
|---|---|
| Deleting tokens on the frontend | Can copies elsewhere still be used? |
| Ending the application session | Do Keycloak/IdP sessions and other tokens still exist? |
| Logout at Keycloak | How do clients, app sessions, and old access tokens react? |
| Revoking refresh token/grant | What is the validity of already issued access tokens? |
| Rotating client secret | Clients requesting/refreshing with the old secret are affected; old tokens do not auto-change |
| Removing roles or disabling account/client | Which new issuances and circulating proofs are impacted? |

APIs performing local JWT verification may continue accepting non-expired old tokens unless an appropriate additional revocation mechanism is in place. Introspection or state checks can be part of the design, but effectiveness and caching for the specific revocation type must be verified.

Do not claim "logout invalidates all tokens immediately" without evidence that the entire execution chain satisfies that property.

## 13. Storage and Distribution by Architecture

### Backend/BFF

The backend can hold credentials and tokens, while the browser uses an application session cookie. The token store, access permissions, cookies, and CSRF protections must be secured per design.

Do not expose refresh tokens to the browser if the architecture chose to keep them on the backend without an approved requirement.

### SPA

Tokens may reside in the JavaScript environment. XSS risks, script sources, storage persistence, and refresh mechanisms must be evaluated.

LocalStorage and sessionStorage are not defenses against JavaScript running in the same origin. Storing in memory reduces some persistence but does not stop malicious code executing on the page.

Do not embed a client secret into the bundle to protect refresh tokens. Public clients require an appropriate protection model, not an assumed static secret.

### Native and machine workloads

Use platform-appropriate credential storage mechanisms and least privilege. Machine-to-machine workloads typically have a lifecycle that requests access tokens under a machine identity; do not repurpose a user's refresh token to run long-lived processes without an appropriate delegation model.

### Tokens are not public data

A signed JWT is not an encrypted JWT. The payload may contain personal data, groups, and permissions. Only issue the data needed for each recipient and avoid passing tokens in URLs or unintended locations.

## 14. Proper Verification at Each Component

A clear division of responsibilities:

```text
OIDC Client:
  checks transaction and ID token
  manages tokens/sessions per architecture
  sends access token to the right API
  sends refresh token to the right token endpoint

API:
  verifies access tokens intended for it
  checks permissions, tenant, and resource conditions

Keycloak:
  checks grant, client, session, and policy during issuance/refresh
```

Do not let an API accept all three token types and try decoding each to see which works. Do not let a client send a refresh token to an API as a way of proving the session is still active.

If a library provides verification, configure issuer, audience, algorithms, and key sources per profile. Do not treat merely using a library as sufficient if critical checks have been disabled.

## 15. Symptom-Based Diagnosis

| Symptom | Investigation direction |
|---|---|
| API rejects even though frontend is logged in | Is the right access token, audience, and permission being sent? |
| ID token has claim but API does not see it | Where is the mapper issuing claims; do not switch to sending the ID token |
| Refresh fails after secret rotation | Is the consumer using the new credential and the right method? |
| Random refresh failures across tabs/replicas | Rotation/reuse policy and concurrent state updates |
| Role removed but API still allows access | Old token, another grant source, or API permission cache |
| Token can still call API after logout | Verification/revocation mechanism and existing token lifecycle |
| Access token expired but user does not re-enter password | Refresh or valid SSO may be active; not automatically a bug |
| New token has a new `iat` | Do not infer the user just performed MFA |
| Workload has `sub` but no ID token | Likely a machine identity; check the actual grant |

When logging, record step type, issuer/client, outcome, and necessary correlation references. Never log raw access tokens, ID tokens, refresh tokens, authorization codes, verifiers, or client credentials.

If claims need to be inspected, use test accounts and sanitized data inside an appropriate internal tool. Do not paste production tokens into public decoding websites.

## 16. Verification Matrix for the Three Token Types

| Scenario | Expected verification outcome |
|---|---|
| Client receives ID token matching transaction | OIDC verification succeeds before creating session |
| ID token has wrong issuer/audience/nonce when required | Valid session is not created |
| API receives access token with right audience and permissions | Allowed within resource scope |
| API receives ID token | Not accepted as access proof for the wrong purpose |
| API receives refresh token | Not treated as an access token |
| Refresh token used by wrong client | Rejected per binding and authentication method |
| Public client sends only Client ID | Client ID is not treated as a secret protecting the token |
| Refresh returns new credential | Consumer updates consistently without stale-response overwrites |
| Rotation/reuse policy enabled | Reuse behavior is understood and verified |
| Lost refresh response | Safe recovery handling exists without infinite retries |
| Access token issued before role removal | Validity is evaluated separately |
| Session/grant no longer allows refresh | Do not infer from a non-expired access token that refresh must succeed |
| New token issued | Do not treat `iat` as the user's re-authentication time |
| Client credentials | Do not assume an interactive user or login ID token |
| Logout and revocation | Impact on each layer is demonstrated |
| Logs/telemetry | No sensitive token type is leaked |

The three token types support three distinct duties: confirming login for the client, accessing APIs, and maintaining token-issuance capability. Managing them properly requires knowing who receives them, who verifies them, how long the proof remains valid, and what happens to issued tokens when sessions or permissions change.