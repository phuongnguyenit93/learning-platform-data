# Refresh Tokens Are Not Inherently JWTs

## 1. Refresh Token Is a Role; JWT Is a Format

In OAuth 2.0, a **refresh token** is a credential sent by a client to an Authorization Server to obtain a new Access Token when the current Access Token expires or is no longer valid. A refresh token represents the authorization to continue using an authorization grant under the Authorization Server's policy.

**JWT (JSON Web Token)**, on the other hand, is a format for representing claims, which can be protected with a signature, MAC, or encryption under JOSE. JWT describes how data is packaged and protected; it does not inherently dictate the role a credential plays.

The two concepts belong to different axes:

| Concept | Question Answered | Examples |
| --- | --- | --- |
| Token role | What is the token used for? | Access token, refresh token, ID token, assertion |
| Token format | How is the token represented? | Opaque/reference string, JWT/JWS, JWT/JWE |

Consequently, a refresh token can be a random opaque string looked up by the Authorization Server in a state store. It can also be represented as a JWT if the system designs a dedicated profile for that purpose. OAuth 2.0 does not require refresh tokens to be JWTs.

A system that issues JWT Access Tokens can completely validly issue opaque Refresh Tokens. In fact, this is a common design because the Authorization Server needs tight control over refresh token lifecycle, rotation, replay detection, and revocation.

This content belongs to the Security - JSON Web Token (JWT) module, Token Lifecycle chapter. Its scope is general OAuth/JWT security, independent of Java, Spring Security, or any specific framework.

## 2. What Does a Refresh Token Do?

An Access Token typically has a relatively short lifetime and is sent to a Resource Server to access protected resources. A Refresh Token is sent to the Authorization Server to exchange for a new Access Token.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Authorization Grant / Authentication
    AS-->>C: Access Token + Refresh Token
    C->>RS: Request with Access Token
    RS-->>C: Resource response
    Note over C,RS: Access Token expires or needs renewal
    C->>AS: grant_type=refresh_token
    AS->>AS: Validate refresh token and state
    AS-->>C: New Access Token + New Refresh Token if rotated
    C->>RS: Request with new Access Token
    RS-->>C: Resource response
~~~

Refresh tokens allow a client to continue an authorization session without forcing the user to go through the full authentication flow every time the Access Token expires. This does not mean a refresh token represents an indefinite login session. The Authorization Server can still enforce absolute lifetimes, idle timeouts, revocation, re-authentication, or consent checks depending on policy.

Per OAuth 2.0:

- Refresh tokens are sent to the Authorization Server.
- Refresh tokens must not be sent to Resource Servers to access APIs.
- Clients submit refresh tokens at the Token Endpoint using the `refresh_token` grant type.
- The Authorization Server can issue a new Access Token and optionally a new refresh token.
- Refresh tokens can be bound to the client to which they were issued.

Never place a refresh token in an API request's `Authorization` header as if it were an Access Token. If a Resource Server accepts a refresh token, credential role separation has failed.

## 3. Refresh Tokens Have No Mandatory JWT Format

RFC 6749 describes a refresh token as a string representing the authorization granted to the client, used to obtain new Access Tokens. This string is usually opaque to the client: the client does not need to parse its internal structure and simply stores and returns it according to the protocol.

An Authorization Server can choose among several representations:

| Model | Data Received by Client | How the Authorization Server Processes It |
| --- | --- | --- |
| Opaque/reference token | Unpredictable random string | Looks up the record and state in a datastore |
| JWT refresh token | JWT with protected claims | Verifies cryptography and also checks lifecycle/state per policy |
| Custom structured reference credential | Internally formatted string | Parsed per private contract; not inherently a JWT |

An opaque string may contain a prefix or internal formatting for routing, versioning, or key identification. That does not make it a JWT. Conversely, a three-part dot-separated string is not sufficient to conclude it is a valid JWT; you must verify the serialization and profile actually supported by the system.

### 3.1. Why Opaque Refresh Tokens Are Often Well-Suited

Opaque tokens let the Authorization Server keep all authoritative state on the server side:

- Client, subject, and authorization grant are linked to the token.
- Granted scopes and resources can be strictly controlled.
- Active/revoked status is updated immediately in the datastore.
- Rotation and reuse detection can be executed via a single state update.
- Neither the client nor the Resource Server needs to interpret internal claims.

Opaque tokens also avoid embedding subject, client, session, or internal structural metadata inside the credential held by the client. However, opaque does not mean automatically secure: the token still needs high entropy, TLS in transit, secure storage, and lifecycle controls.

### 3.2. When Might a JWT Refresh Token Be Chosen?

A JWT refresh token may fit when an architecture has a clear reason to use a self-contained credential or share JOSE tooling. For example, a distributed system might want to verify the issuer and certain attributes without fetching a full record at every step.

However, refresh tokens carry stricter state-management demands than typical Access Tokens. If the system requires rotation, replay detection, logout, or immediate revocation, a JWT refresh token still needs a state store, denylist, token family, introspection, or an equivalent mechanism.

Do not pick JWT for refresh tokens simply because Access Tokens are JWTs or to avoid having a database. Signing a refresh token does not eliminate replay or revocation challenges.

## 4. Distinguishing Access Tokens and Refresh Tokens

| Criterion | Access Token | Refresh Token |
| --- | --- | --- |
| Purpose | Access Resource Server | Request a new Access Token |
| Destination | Resource Server / API | Authorization Server / Token Endpoint |
| Lifetime | Typically shorter | Typically longer than Access Token, yet still bounded |
| Scope of use | Granted audience/resources | Bound client and authorization grant |
| Used as bearer credential? | Possible, depending on token type and profile | Typically a sensitive credential anyone possessing it might attempt to use |
| Can be a JWT? | Yes | Possible, but not required |
| Server-side state | Can be verified locally if self-contained | Usually requires state management for rotation/revocation |
| Exposure impact | Attacker can access resources within token scope and lifetime | Attacker can mint new Access Tokens, often causing longer-lived impact |

Never substitute one token type for the other. A Resource Server must reject a refresh token even if it has a valid signature or contains claims resembling an Access Token.

## 5. Opaque Refresh Tokens: The Stateful Reference Model

With an opaque refresh token, the Authorization Server generates a sufficiently strong random value and persists a corresponding record. The client sees only the token string; attributes like subject, client, grant, scope, expiry, and status reside on the server.

Example logical record:

~~~yaml
refreshTokenRecord:
  tokenId: rt-8f42
  tokenVerifier: hash-of-random-token
  clientId: web-client-01
  subjectId: user-123
  grantId: grant-92ab
  familyId: family-7d31
  scopes:
    - invoice:read
  resources:
    - https://api.example.org/invoices
  issuedAt: 1893456000
  expiresAt: 1896048000
  lastUsedAt: 1893456000
  status: active
~~~

This is an illustrative structure, not a standard OAuth schema. Systems may additionally store client binding, sender constraints, tenant, consent, rotation lineage, or revocation reasons.

### 5.1. Generating High-Entropy Opaque Values

A refresh token is a high-value credential. When generating opaque tokens:

- Use a cryptographic pseudorandom number generator (CSPRNG).
- Generate enough entropy to prevent guessing or practical brute-forcing.
- Never derive tokens from user IDs, emails, timestamps, sequence numbers, or predictable data.
- Never reuse token values across grants or token families.
- Enforce input length and format limits at the Token Endpoint.

Tokens may be Base64URL-encoded or represented using protocol-safe characters. Encoding does not substitute for random entropy.

### 5.2. Store a Verifier Instead of the Raw Token

The Authorization Server can store a hash/verifier of the refresh token rather than the raw bearer value. When the client presents the token:

1. The server receives the value over TLS.
2. It computes the verifier using the chosen storage scheme.
3. It looks up the matching record.
4. It validates client, grant, expiration, and status.
5. It proceeds with rotation or Access Token issuance if valid.

Because refresh tokens are randomly generated with high entropy, an appropriate cryptographic hash can serve as a verifier. HMAC with a server-side secret can be used to mitigate risk if only the database is leaked; that secret must be managed separately and never stored in the token table. Do not blindly substitute slow password-hashing algorithms without evaluating performance requirements and the threat model.

Never log raw refresh tokens, and never include them in analytics, URLs, crash reports, or error messages. For operational lookups, use a token record ID or a non-sensitive fingerprint designed not to expose the credential.

## 6. Refresh Token Lifecycle

A refresh token has its own lifecycle, typically tied to an authorization grant, client, subject, or session:

~~~mermaid
stateDiagram-v2
    [*] --> Issued
    Issued --> Active: Client receives token
    Active --> Rotated: Refresh succeeds and new token issued
    Rotated --> Consumed: Old token invalidated
    Active --> Revoked: Logout / admin / security event
    Active --> Expired: Absolute expiration or idle timeout
    Consumed --> ReuseDetected: Old token presented again
    ReuseDetected --> FamilyRevoked: Active tokens in family revoked
    Revoked --> [*]
    Expired --> [*]
    Consumed --> [*]
    FamilyRevoked --> [*]
~~~

These states represent a common management model. Implementations may use different names or structures, but must distinguish active, replaced, revoked, expired, and reuse-detected tokens.

Commonly tracked timestamps:

- **Absolute expiration:** the final point in time a token may be used, regardless of recent activity.
- **Idle expiration:** the point at which a token becomes invalid if unused for a specified period.
- **Issued/created time:** issuance timestamp.
- **Last used/refreshed time:** timestamp of most recent use.
- **Family lifetime:** overall upper limit for a rotated refresh-token chain.

Never extend absolute expiration indefinitely just because a client refreshes continuously. Sliding expiration can be useful, but should carry an absolute cap or risk-based re-authentication requirement.

## 7. Refresh Token Rotation

**Refresh token rotation** is a mechanism where the Authorization Server issues a new refresh token after each successful refresh and invalidates the previous refresh token.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    C->>AS: Refresh Token R1
    AS->>AS: Verify R1 and active status
    AS->>AS: Invalidate R1, create R2
    AS-->>C: New Access Token + Refresh Token R2
    C->>AS: Refresh Token R2
    AS->>AS: Invalidate R2, create R3
    AS-->>C: New Access Token + Refresh Token R3
    C->>AS: Re-send superseded R1
    AS->>AS: Detect reuse of R1
    AS->>AS: Revoke active refresh token in family
    AS-->>C: Reject request
~~~

Rotation helps detect cases where an older refresh token was stolen and replayed after the legitimate client already rotated it. When an old token reappears, the Authorization Server can infer the credential was copied or there is a race condition requiring investigation.

### 7.1. State Updates Must Be Atomic

Never implement rotation as:

1. Read token and see it is active.
2. Issue new Access Token.
3. Mark the old refresh token as used afterward.

Two concurrent requests could both read active status and both receive new tokens. Instead, checking and consuming the old token must run inside a transaction or compare-and-swap/atomic update:

~~~text
BEGIN TRANSACTION

record = load refresh token record for update
require record.status == ACTIVE
require record is not expired or revoked
require client and grant binding are valid

mark old record as CONSUMED
create replacement refresh token in the same family
issue new access token

COMMIT
~~~

If token issuance and state updates span multiple systems, design for consistency, idempotency, and error recovery. Never allow a network failure to leave the old token active after the client has received the new one.

### 7.2. Handling Concurrent Refresh Requests

A client may send two refresh requests nearly simultaneously due to multiple tabs, multiple workers, or network retries. Under strict rotation, the second request may be flagged as reuse of the just-consumed token.

Clients should coordinate so only one refresh operation runs at a time for a given token/session (single-flight). The Authorization Server also needs transactions and clear race-handling policies. An arbitrary grace period weakens stolen-token detection; if any tolerance mechanism is used, its conditions and bounds must be strictly defined.

### 7.3. Token Families and Reuse Detection

A token family is the sequence of refresh tokens generated across rotations representing a single grant/session. The Authorization Server can track the chain:

~~~text
R1 [consumed] -> R2 [consumed] -> R3 [active]
~~~

If a superseded R1 or R2 reappears, the server detects reuse. Under protective policy, the server revokes the active refresh token in the family, forces client re-authorization, and logs a security event.

Not every refresh error proves token theft. Distinguish expired tokens, invalid clients, network faults, genuine replay, and race conditions. However, never silently accept a consumed token as if it were newly active.

## 8. Refresh Token Revocation and Logout

Refresh tokens may need to be invalidated before expiration in cases such as:

- User logout.
- Administrative session termination.
- Password change or account lockout per policy.
- Client de-authorization or deletion.
- Detected refresh token reuse.
- Lost device or credential exposure.
- Consent or authorization grant withdrawal.

The Authorization Server can manage revocation per token, token family, session, grant, or client. Revocation scope must be clearly defined so revoking one token does not leave related tokens able to mint Access Tokens.

RFC 7009 defines the OAuth Token Revocation Endpoint. Clients can request token revocation via the protocol; the Authorization Server authenticates the client and updates state accordingly. A successful response from the endpoint does not by itself guarantee all caches or Resource Servers immediately reflect the updated state.

### 8.1. Logout and Previously Issued Access Tokens

Revoking a refresh token prevents using that credential to request new Access Tokens. It does not automatically invalidate previously issued Access Tokens immediately.

If Access Tokens are JWTs verified locally by Resource Servers, they can continue to be accepted until `exp` unless the system adds mechanisms such as:

- short-lived Access Tokens;
- denylists or introspection;
- session/version checks;
- signing key revocation in severe incidents.

Therefore, logout designs must clarify their exact scope: merely blocking further refreshes, ending the session, revoking the token family, or also invalidating active Access Tokens.

## 9. Binding Refresh Tokens to Clients

Refresh tokens are sensitive credentials. If possession of the token string alone were sufficient, an attacker who steals it could submit it directly to the Token Endpoint.

The Authorization Server must bind refresh tokens to the client to which they were issued and verify the client according to its type:

- **Confidential client:** authenticate the client at the Token Endpoint using its registered method.
- **Public client:** cannot rely on an embedded client secret to reliably prove application identity.
- **Sender-constrained refresh token:** bind the token to a key/certificate whose possession the client must prove.

RFC 9700 requires the Authorization Server to protect public clients' refresh tokens in one of two ways: sender-constraining refresh tokens or using refresh token rotation to detect replay.

Sender-constraint mechanisms include DPoP or mutual-TLS under suitable profiles. Merely including `client_id` in a payload does not prove the sender holds the client's credentials.

### 9.1. Client Binding Is Not Absolute Device Binding

A single client can run across multiple devices or sessions. If policy requires separating individual devices, establish distinct session/device identifiers and per-device revocation workflows. Never share a single refresh token across multiple devices if revocation and reuse detection must operate independently.

### 9.2. Scope and Resource During Refresh

When a client requests a new Access Token using a refresh token, permissions must never expand beyond the original authorization grant. Under OAuth 2.0, if a new scope is requested, it must not include scopes outside what was granted. The Authorization Server should also verify resource/audience against policy and require consent or re-authentication when necessary.

A refresh token is not a privilege-escalation path. It continues an existing grant under conditions enforced by the Authorization Server.

## 10. Client-Side Refresh Token Storage

Because refresh tokens typically outlive Access Tokens, they demand stronger protection. An attacker who steals a refresh token can mint new Access Tokens until it is revoked, expires, or is blocked by binding checks.

Storage principles:

- Store only where necessary and restrict which processes/components can read it.
- Never write tokens to logs, URLs, browser history, analytics, or crash reports.
- Protect data at rest and in transit.
- Use platform-appropriate secure storage.
- Delete credentials on logout, revocation, or when the session becomes invalid.
- Persist the new refresh token after rotation and discard the old one.
- Prevent multiple copies or processes from reusing a rotated refresh token.

In browser applications, storing long-lived refresh tokens where JavaScript can read them amplifies XSS impact. A Backend-for-Frontend (BFF) architecture can keep tokens on the server and issue protected session cookies to the browser. When using cookies, ensure proper CSRF protection, `SameSite`, `Secure`, `HttpOnly`, and cookie scoping.

Native apps should use OS secure credential storage rather than unprotected files or preferences. Regardless of platform, do not treat local encryption using an application-bundled secret as sufficient protection.

## 11. If Refresh Tokens Are Represented as JWTs

Using a JWT refresh token is an implementation choice, not an OAuth requirement. If chosen, define a dedicated **token profile** so refresh tokens cannot be confused with Access Tokens, ID Tokens, or other assertions.

### 11.1. Distinguishing Profile and Purpose

A JWT refresh token profile may specify:

- Trusted Authorization Server as issuer.
- Subject/client/grant represented by the token.
- Audience or recipient restricted to the Authorization Server / Token Endpoint per contract.
- Explicit token type, such as a mutually agreed custom `typ`; do not assume a universal standard `typ` value for all refresh tokens.
- Time claims and absolute/idle expiration bounds.
- `jti` or token identifier.
- Grant/session/token-family identifier if needed for lifecycle management.
- Client or sender binding.
- Maximum permitted scope/resource eligible for continued issuance.

Illustrative example:

~~~json
{
  "iss": "https://identity.example.org/",
  "sub": "user-123",
  "aud": "https://identity.example.org/token",
  "typ": "example-refresh-token",
  "jti": "rt-unique-9f32",
  "iat": 1893456000,
  "exp": 1896048000,
  "client_id": "web-client-01",
  "grant_id": "grant-92ab",
  "family_id": "family-7d31"
}
~~~

The claim names and values above are illustrative design choices, not mandatory claims or a universal standard profile. Do not treat this illustrative `typ` as an interoperable value without an explicit contract.

### 11.2. Verifying a JWT Refresh Token

Upon receiving a JWT refresh token, the Authorization Server should:

1. Select the refresh-token policy based on the Token Endpoint and trusted client context.
2. Parse the token with size/format limits; treat header/claims as untrusted prior to verification.
3. Enforce an algorithm allowlist and select the trusted key for the issuer.
4. Verify the signature or authenticated decryption using an appropriate JOSE library.
5. Validate issuer, audience/recipient, token type/profile, and mandatory claims.
6. Validate `exp`, `nbf`, `iat`, maximum age, and lifecycle limits.
7. Validate client/grant/session/family bindings.
8. Check active status, revocation, and reuse state.
9. Execute atomic rotation upon successful refresh.

A valid signature only proves the token was signed with the corresponding key. It does not prove the token has not been revoked, reused, or detached from an active grant.

### 11.3. JWTs Still Need State for Rotation and Revocation

If the Authorization Server needs to detect reuse, it must track which `jti`/family has been consumed or revoked. A self-contained JWT cannot remember on its own that a client already used it in an earlier request.

Server-side state may store:

- consumed or revoked `jti` values;
- token family and current active token;
- grant version or token version;
- session/client status;
- rotation timestamps and predecessor/successor links.

Without state, a JWT refresh token can be replayed repeatedly throughout its validity window, defeating a key benefit of rotation.

### 11.4. Do Not Share Validators With Access Tokens

Even when both are JWTs from the same issuer:

- Access Tokens are consumed by Resource Servers.
- Refresh Tokens are consumed by the Authorization Server.
- Audiences, token types, claims, lifetimes, and policies differ.
- Resource Servers must not accept the refresh-token profile.
- The Token Endpoint must not accept an Access Token as a refresh token.

Enforce mutually exclusive validators by purpose. Never accept a JWT merely because its signature verifies and it has an unexpired `exp`.

## 12. Opaque vs. JWT Refresh Tokens: Comparison

| Criterion | Opaque/reference refresh token | JWT refresh token |
| --- | --- | --- |
| Client-visible data | String without client-meaningful structure | Recognizable JWT serialization |
| Baseline validation | Server-side state lookup | JOSE verification and claims validation |
| Revocation | Update state record | Still requires state or equivalent to revoke before `exp` |
| Rotation/reuse detection | Naturally tied to records and token family | Must persist `jti`/family/consumption state |
| Information exposure | Minimizes exposed metadata | Claims are readable if JWS is unencrypted |
| Distributed verification | Usually requires state access | Signature verifiable distributedly, though lifecycle still often needs state |
| Complexity | Manage token store and lookups | Manage JOSE, claims, keys, and lifecycle state |
| Typical fit | Systems needing centralized rotation/revocation control | Systems with a specific profile and clear need for self-contained credentials |

Neither option is automatically secure in all scenarios. Opaque tokens can still be stolen; JWTs can still require a database and revocation infrastructure. Choose based on lifecycle needs, architecture, operability, and threat model.

## 13. Common Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Assuming all refresh tokens are JWTs | Design needlessly depends on parsing/claims | Separate token role from token format |
| Assuming JWT Access Tokens force JWT Refresh Tokens | Picking the wrong model just for serialization uniformity | Choose opaque or JWT based on lifecycle requirements |
| Sending refresh tokens to Resource Servers | Credential can be misused out of context | Send only to the Token Endpoint |
| Accepting Access Tokens in the `refresh_token` parameter | Role and grant confusion | Dedicated validators and distinct token types |
| Checking only signatures on JWT refresh tokens | Revoked or replayed tokens remain accepted | Verify state, family, and bindings |
| Low-entropy opaque tokens | Vulnerable to guessing/brute force | Use CSPRNG and high entropy |
| Storing raw refresh tokens in databases/logs | Database/log leak becomes session hijack | Store verifiers; protect logs and datastores |
| Missing rotation or reuse detection for public clients | Stolen tokens can be reused long-term | Enforce sender constraints or rotation per RFC 9700 |
| Non-atomic rotation | Two requests consume the same token | Use transactions/atomic updates |
| Failing to revoke token family on reuse | Attacker may retain valid successor tokens | Implement reuse detection and family revocation |
| Revoking only refresh token on logout while claiming all access tokens are dead | Issued Access Tokens remain valid | Define access-token revocation separately |
| Infinite sliding expiration | Credentials can live without bound | Enforce absolute lifetime and re-authentication policy |
| Sharing one refresh token across multiple devices | Hard to revoke or detect anomalies per device | Isolate sessions/families per device when needed |

## 14. Refresh Token Lifecycle Testing

| Group | Test Case | Expected Result |
| --- | --- | --- |
| Classification | Access Token sent to Token Endpoint as refresh token | Rejected |
| Classification | Refresh Token sent to Resource Server | Rejected |
| Opaque token | Valid, invalid, random, oversized, tampered tokens | Only tokens with valid records/verifiers proceed |
| JWT token | Bad signature, wrong issuer/audience/type, expired `exp` | Rejected |
| Client binding | Different client uses refresh token | Rejected |
| Rotation | Active refresh token used for the first time | Issues Access Token and replacement token per policy |
| Reuse | Previously rotated token resubmitted | Reuse detected and family handled per policy |
| Concurrency | Two requests use same token simultaneously | Only one consumption succeeds |
| Expiration | Absolute expiry and idle timeout | Rejected accurately at boundaries |
| Revocation | Logout, admin revoke, client revoke, grant revoke | Further refreshes fail |
| Failure | Database/rotation store fails mid-transaction | No inconsistent state between old and new tokens |
| Storage | Logs, analytics, crash reports | No raw refresh tokens present |
| Sender constraint | Valid and invalid DPoP/mTLS proofs | Only proofs bound to the proper client/key accepted |
| Scope | Request asks for broader scope than initial grant | Rejected or capped at grant scope |
| Token family | Old token in a rotated family reused | Current active tokens revoked per policy |

Concurrency and mid-transaction failure tests are critical. An implementation may pass sequential tests yet allow two concurrent requests to refresh the same token if state transitions are not atomic.

## 15. Design and Operations Checklist

1. [ ] Clearly distinguish the refresh token role from the JWT format.
2. [ ] Decide between opaque and JWT refresh tokens based on actual requirements.
3. [ ] Send refresh tokens only to the Authorization Server / Token Endpoint over TLS.
4. [ ] Reject refresh tokens at Resource Servers and never accept Access Tokens as refresh tokens.
5. [ ] Bind tokens to client, grant, subject, and session per policy.
6. [ ] Generate opaque tokens via CSPRNG with high entropy; avoid storing raw tokens when unnecessary.
7. [ ] Configure appropriate absolute expiration, idle expiration, and token family limits.
8. [ ] Enforce rotation and reuse detection for public clients per RFC 9700, or sender-constrain refresh tokens.
9. [ ] Perform rotation state updates atomically and handle concurrent requests.
10. [ ] Support revoking tokens, families, sessions, or grants upon logout/incidents.
11. [ ] Recognize that revoking a refresh token does not automatically invalidate already issued Access Tokens.
12. [ ] If using JWT refresh tokens, define a separate profile, audience/recipient, type, issuer, and required claims.
13. [ ] Still check JWT refresh tokens for revocation, reuse, and family state when required by policy.
14. [ ] Never share validators between Access Tokens and Refresh Tokens.
15. [ ] Store refresh tokens in secure storage on the client; never log them or expose them in URLs.
16. [ ] Test replay, rotation, concurrency, expiration, revocation, and client binding.

## 16. Relevant Standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Section 1.5 defines refresh tokens; Section 6 describes refresh token usage at the Token Endpoint and scope rules.
- **RFC 7009 — OAuth 2.0 Token Revocation:** mechanism for requesting token revocation from the Authorization Server.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh token protection, rotation, reuse detection, and sender-constrained refresh tokens for public clients.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender constraint mechanism via proof-of-possession.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client authentication and certificate-bound tokens.
- **RFC 7519 — JSON Web Token (JWT):** JWT format and registered claims; does not mandate that refresh tokens be JWTs.
- **RFC 8725 — JSON Web Token Best Current Practices:** secure JWT validation practices and token profile separation.

**Key principle to remember:** A refresh token is a credential used to obtain new Access Tokens; JWT is merely one format that may represent that credential. Opaque refresh tokens are often preferable when centralized lifecycle control is needed. If JWT is chosen, it still requires a separate profile and the state needed for rotation, replay detection, revocation, and client binding.
