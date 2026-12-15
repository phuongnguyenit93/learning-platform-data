# Refresh Tokens for Confidential Clients

A web application with a backend uses OpenID Connect over the OAuth 2.0 Authorization Code flow to authenticate users and request permission to read orders. The access token for the Orders API might live for only 10 minutes, while the application session is permitted to stay active longer. To avoid forcing users to log in again every time the access token expires, the authorization server **may** additionally issue a **refresh token** to the backend. The backend presents the refresh token at the **token endpoint** and authenticates itself using its registered client authentication mechanism to request a new access token.

Crucially, a **refresh token is not an access token**, and a **confidential client is not a "type of token."** A confidential client is an OAuth client type capable of keeping its credentials secret and securely authenticating its identity to the authorization server in a protected operational environment. A refresh token is a relatively longer-lived credential issued by the authorization server per policy, bound to the grant, client, and approved permission limits.

This lesson belongs to the **Refresh token** chapter in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on the lifecycle of issuance, storage, validation, rotation, reuse detection, scope/audience limits, revocation, and preventing token theft. Examples are placed in the context of JWT/opaque **access tokens**, OAuth 2.0, and OIDC; refresh tokens are not assumed to be JWTs or decodable by resource servers.

After this lesson, you will be able to:

- Accurately distinguish **confidential clients** from public clients such as SPAs and native mobile apps.
- Explain why refresh tokens are used at the **authorization server**, whereas access tokens are used at **resource servers**.
- Execute the refresh token grant with **client authentication** and validate token-to-client binding.
- Design secure backend storage, rotation, atomic updates, reuse detection, and token-family revocation.
- Contrast refreshes in the Authorization Code flow with the Client Credentials flow, which normally **does not need a refresh token**.
- Address narrowed scopes/audiences, expired tokens, concurrent requests, retries, and lost-response failures.
- Build testing and auditing checklists without leaking refresh tokens or client credentials.

## 1. What is a confidential client?

In OAuth 2.0, a **client** is an application requesting access to resources. Per RFC 6749, a **confidential client** is a client capable of maintaining the confidentiality of its credentials or authenticating securely through another method. It typically runs on a **backend/server** where end users cannot access the runtime source code and operational secrets.

| Client type | Examples | Secret-keeping capability | Implication for refresh tokens |
| --- | --- | --- | --- |
| **Confidential client** | Server-rendered web app, BFF, backend web service | Can store client secret/private key on servers or in a secret manager | Can receive refresh tokens per grant/policy; must authenticate the client per rules when using them |
| **Public client** | Browser SPA, mobile/native app on user devices | Cannot guarantee secrecy of credentials embedded in the app | If AS issues refresh tokens, requires public-client protections like rotation or sender constraints per security BCP |
| **Workload/service client** | Batch jobs, backend service-to-service | Usually authenticates with workload credentials, mTLS, or private keys | With `client_credentials`, usually requests new access tokens via client authentication rather than refresh tokens |

**Merely having a backend does not automatically make it secure.** A confidential client only protects credentials if deployment strictly restricts access to servers, logs, runtime, secret managers, backups, CI/CD environments, and observability systems. An app that leaks its client secret into HTML/JavaScript, a mobile binary, or a public Git repository does not become confidential just because that type was chosen at registration.

### 1.1. Two distinct kinds of credentials

A confidential client may hold **two different secrets** for distinct purposes:

1. **Client credential**: proves the **identity of the application** to the authorization server, e.g., client secret, private key for client assertions, or an mTLS certificate.
2. **Refresh token**: proves permission to continue using a **previously granted authorization**, bound to the client and usually to a user/session. It is not the client's password.

The AS must verify **both** in a confidential-client refresh flow: the client authenticates successfully **and** the refresh token is valid, was issued to **that exact client**, is not revoked, and complies with policy.

## 2. Access tokens and refresh tokens serve two different recipients

| Property | Access token | Refresh token |
| --- | --- | --- |
| Primary recipient | Resource server/API matching audience | Authorization server/token endpoint |
| Purpose | Access APIs per scope, audience, and business rules | Request new access tokens within grant bounds |
| Format | JWT/JWS, JWE, or opaque per AS | Typically opaque; may use another AS-defined format |
| Lifetime | Usually relatively short | Can be longer; subject to absolute/idle expiry and policy |
| Verification | API validates JWT or runs introspection/trust lookup for opaque tokens | AS validates state, client/grant binding, permissions, and policy |
| Storage in BFF example | Held by backend and sent to APIs | Held solely by backend, presented to token endpoint |
| Usable as Bearer at API? | Yes if matching profile/scheme and audience | **No** |
| Can grant extra permissions? | Cannot exceed granted scopes/policy | **Cannot** be used to escalate beyond the grant |

Never send a refresh token in `Authorization: Bearer` to the Orders API. Resource servers need only the appropriate access token, while refresh tokens should stay away from the attack surface and be sent only over secure connections to the token endpoint.

Some systems use **JWT refresh tokens**, yet that does not automatically guarantee single-use, revocation, client binding, or grant control. Those properties must be enforced by the AS via policy and state when required. Never infer refresh token validity merely by decoding its payload yourself.

## 3. When is a confidential client issued a refresh token?

Issuing a refresh token is an **authorization server decision**, not a default right of every confidential client. The AS weighs grant type, offline/long-lived access needs, user policy, client registration, authentication assurance, device risk, and consent.

A typical sequence:

1. The user logs in through the OP/AS in an **Authorization Code flow**.
2. The backend confidential client exchanges the authorization code at the token endpoint and authenticates itself.
3. The AS may issue an **access token** and **refresh token** if client/grant/policy qualify.
4. The backend stores the refresh token; the frontend uses an application session cookie.
5. When calling an API whose access token has expired or is nearly expired, the backend uses the refresh token to obtain a new token.

```mermaid
sequenceDiagram
    participant USER as User
    participant BROWSER as Browser
    participant BFF as Backend / Confidential client
    participant AS as Authorization server
    participant API as Orders API
    USER->>BROWSER: Log in
    BROWSER->>BFF: Start OAuth session
    BFF-->>BROWSER: Redirect authorization request + state/PKCE
    BROWSER->>AS: User authenticates and consents per policy
    AS-->>BROWSER: Redirect authorization code
    BROWSER->>BFF: Callback code + state
    BFF->>AS: Exchange code + authenticate client
    AS-->>BFF: Access token + refresh token (if issued)
    BFF-->>BROWSER: HttpOnly/Secure session cookie
    BROWSER->>BFF: Request to view orders
    BFF->>API: Bearer access token with right audience
    API-->>BFF: Authorized order data
    Note over BFF,AS: When access token nears expiry
    BFF->>AS: Refresh token grant + client authentication
    AS-->>BFF: New access token (+ new refresh token if rotated)
    BFF->>API: New Bearer access token
    API-->>BFF: Data per current scope/policy
```

**This does not mean** each refresh re-authenticates the user. The refresh token grant continues using the grant's permissions within policy limits; a new `iat` on the access token does not mean OIDC `auth_time` or MFA just occurred.

### 3.1. `offline_access` in OIDC

OIDC defines the `offline_access` scope to request access capability when the user is absent. However, requesting `offline_access` **does not guarantee** a refresh token will be issued: the AS still enforces its own consent, grant, client type, and policies. Some systems use other refresh-token issuance mechanisms and do not require `offline_access` across all OAuth flows.

Do not treat `offline_access` as an API read/write permission. That scope relates to obtaining tokens while the user is away, whereas API permissions require dedicated scopes and matching audiences.

## 4. Crucial distinction: Client Credentials normally do not need refresh tokens

This is the most memorable distinction when studying refresh tokens for confidential clients.

**A confidential client may use multiple OAuth grant types.** A user-facing backend app may use **Authorization Code** and receive refresh tokens; a service using **Client Credentials** can normally re-authenticate directly with the AS to fetch a new access token.

RFC 6749 section 4.4.3 states that a Client Credentials response **SHOULD NOT** include a refresh token. The practical reason: the client already possesses its own credentials, so it can request a new access token without adding another long-lived renewal secret.

| Scenario | Grant | Is a refresh token appropriate? |
| --- | --- | --- |
| Web backend acting for a logged-in user | Authorization Code | May be appropriate if AS issues it and policy allows |
| Backend job reading data under service identity | Client Credentials | Usually **no**; request a new token using client authentication |
| Mobile app with user login | Authorization Code + PKCE (public client) | May be issued, though defenses differ from confidential clients |
| Server performing token exchange/delegation | RFC 8693 and related profiles | Depends on policy and AS-issued token type; not assumed to include a refresh token |

**Bad example:** a scheduled service has `client_id=reporting-job` and a secure private key, yet builds an "infinite refresh token" thinking every confidential client must have a refresh token. **Better example:** the service uses client authentication to obtain a new access token when needed and caches tokens by audience/scope/expiry.

## 5. Refresh token grant under OAuth 2.0

RFC 6749 section 6 defines the request to the **token endpoint**:

```http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <base64-encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<opaque-refresh-token>
```

This is illustrative HTTP; placeholders are **not** real credentials. `client_secret_basic` is one client authentication example; systems can also use `private_key_jwt`, mTLS, or another registered method.

Key parameters:

| Element | Meaning | Notes |
| --- | --- | --- |
| `POST /oauth2/token` | Endpoint where AS processes refreshes | HTTPS is mandatory in operations |
| `grant_type=refresh_token` | Indicates use of the refresh token grant | Standard OAuth value |
| `refresh_token=...` | Credential previously issued by the AS | Never place in URL/query string |
| Client authentication | Proves which confidential client is calling the token endpoint | AS must verify the client was issued that token |
| `scope` (optional) | Requests a scope narrowed relative to the original grant | Must not request scope outside the granted authorization |

Example requesting a **downscope**:

```http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <base64-encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token>&scope=orders.read
```

RFC 6749 section 6 allows the client to include `scope` in the refresh request, provided it **does not exceed the scope originally granted by the resource owner**. If `scope` is omitted, per standard semantics the scope is the originally granted scope; the AS must still enforce current policies/revocations. Specific downscoping support depends on the AS/profile.

### 5.1. Mandatory checks at the token endpoint

When a refresh token is presented by a confidential client, the AS must:

1. Authenticate the confidential client (or client with issued credentials) via its registered method.
2. Verify the refresh token exists/is valid, not expired, not revoked, and not improperly consumed.
3. Verify the refresh token **was issued to the exact authenticating client**.
4. Check that the grant, user/session, and permissions remain active per policy.
5. Restrict the new access token's scope/audience/resource to granted permissions and current policy.
6. If rotation is enabled, mark the old token unusable and issue the new token atomically.

A token stolen from client A **must not** be exchanged for an access token by client B simply because client B also holds valid credentials. Authenticating "some valid client" is insufficient; **matching client identity against token binding** is mandatory.

### 5.2. Example token response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<new-orders-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read",
  "refresh_token": "<new-refresh-token-if-rotated>"
}
```

A new `refresh_token` is **optional** in the response depending on the AS's rotation policy; if no new refresh token is issued, the client keeps using the existing token per contract. **If the AS issues a new refresh token, the client must discard the old token and replace it with the new one**, never retaining both "as a backup."

`expires_in` normally describes the **access token's** lifetime, **not** the remaining lifetime of the refresh token. The refresh token may be subject to absolute expiry, idle timeout, session limits, or AS-specific policies.

## 6. Suitable client authentication mechanisms

Confidential clients need a method to prove their identity to the AS. Choice depends on infrastructure, risk level, and key management capabilities.

| Mechanism | Credential | Advantages | Considerations |
| --- | --- | --- | --- |
| `client_secret_basic` | Client ID + client secret via HTTP Basic over TLS | Broad compatibility, easy integration | Manage shared secret, rotate periodically, do not log headers |
| `client_secret_post` | Client ID/secret in token request form body | Supported in some places | Easier to leak via body logging; generally less preferred if Basic is available |
| `private_key_jwt` / JWT client assertion | Client signs assertion with private key | AS holds public key; avoids sharing symmetric secrets | Keep private key secure; verify `aud`, `iss`, `sub`, `exp`, `jti`/replay per profile |
| **mTLS client authentication** | Client certificate / private key | Authenticates at TLS layer, can support sender-constrained tokens | Certificate management, TLS proxies, rotation, verifying exact client |
| **Workload/federated identity** | Operational platform credentials per trust contract | Reduces static long-lived credentials | Must implement AS-supported federation/protocols and bound trust |

No single mechanism is universally mandatory across all ASes. For services with well-managed secret managers/HSMs and key lifecycles, `private_key_jwt` or mTLS can reduce the need to share password-like client secrets. However, if verification and rotation are implemented incorrectly, these mechanisms can still be abused.

### 6.1. Basic client authentication is NOT Bearer authentication

`Authorization: Basic ...` in the refresh request example is used to **authenticate the confidential client to the token endpoint**. It is **not** an access token sent to a resource server. After receiving the new access token, the backend sends **`Authorization: Bearer <access-token>`** to the Orders API.

The two headers belong to two separate HTTP exchanges:

```text
Backend -> Authorization server /token
    Authorization: Basic <client-credentials>
    Body: grant_type=refresh_token&refresh_token=<refresh-secret>

Backend -> Orders API /orders
    Authorization: Bearer <access-token>
```

If using mTLS or client assertions, the token endpoint authenticates the client via the corresponding method, without necessarily needing an `Authorization: Basic` header.

### 6.2. Client authentication alone does not make refresh tokens safe against all risks

Requiring client authentication at the AS makes it harder for someone who stole **only the refresh token** without client credentials to exchange it. However:

- If an attacker compromises the **backend process** and obtains both the refresh token and client secret/private key, they can still refresh.
- If a client secret is shared across environments or logged in traces, the defensive boundary weakens.
- An exposed refresh token, even if not yet usable, remains an **incident requiring action**; never treat it as harmless.
- Client authentication does not automatically bind **issued access tokens** to individual API requests. If an access token is a pure bearer token and leaks, an attacker can use the copy until expiration/revocation.

Therefore, combine **client authentication + token binding + storage protection + grant limits + revocation + anomaly monitoring**.

## 7. Binding refresh tokens to client, grant, user, and scope

A secure refresh token is more than a secret string. The AS must know **whom** it belongs to and **what it permits**.

Illustrative state schema:

```sql
CREATE TABLE oauth_refresh_tokens (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    token_digest BYTEA NOT NULL UNIQUE,
    client_id VARCHAR(200) NOT NULL,
    grant_id VARCHAR(200) NOT NULL,
    subject_id VARCHAR(200),
    family_id VARCHAR(200) NOT NULL,
    generation INTEGER NOT NULL,
    bound_scopes TEXT NOT NULL,
    bound_resources TEXT,
    issued_at TIMESTAMP WITH TIME ZONE NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    idle_expires_at TIMESTAMP WITH TIME ZONE,
    consumed_at TIMESTAMP WITH TIME ZONE,
    revoked_at TIMESTAMP WITH TIME ZONE,
    successor_id BIGINT
);
```

This is a **simplified model** to explain token rotation; real implementations need foreign keys, indexes, session/consent fields, proper scope/resource storage (e.g., relational tables instead of strings), retention policies, and transaction locking. Not every AS needs this exact schema.

Bindings:

- **`client_id`**: the refresh token can only be redeemed by the client it was issued to; other clients are rejected.
- **`grant_id`**: the token belongs to a specific authorization grant and can be revoked independently of other grants.
- **`subject_id`**: when the grant represents a user, binds user/session identity per issuer model; never accept arbitrarily from requests.
- **`bound_scopes`**: new tokens must not gain scopes beyond grant/policy.
- **`bound_resources`**: the token must not mint access tokens for APIs outside policy-permitted resources.
- **`family_id`/`generation`**: supports rotation and detecting reuse of old tokens.
- **`expires_at`/`idle_expires_at`**: bounds lifetime so tokens do not persist forever solely through repeated refreshes.

### 7.1. Use unpredictable random secrets

Opaque refresh tokens can be random strings generated via a **CSPRNG**, e.g., 32 random bytes yielding 256 bits of entropy if the random source is cryptographically strong. Never use timestamps, emails, client IDs, counters, or `Math.random()` as refresh tokens.

On the AS side, consider storing only a **digest/HMAC fingerprint** of sufficiently high-entropy tokens rather than plaintext. This differs from storing client credentials and differs from **user password hashing**: passwords need dedicated password hashing functions like Argon2id, whereas high-entropy random secrets can be matched via SHA-256/HMAC depending on the threat model.

On the confidential client side, the client normally **must store the refresh token itself secretly yet retrievably** so it can send it to the AS; it cannot hold only a non-reversible digest and expect to redeem it.

## 8. Storing refresh tokens securely in a confidential client

This area can make or break the security of the entire flow.

| Location/design | Assessment | Rationale |
| --- | --- | --- |
| Server-side credential store, encrypted at rest with strict access control | **Preferred** | Keeps refresh tokens out of browsers, supports auditing/rotation |
| Secret manager or per-session/per-grant secret store if supported | **Suitable** | Restricts access by service identity and manages key lifecycles |
| DB encrypting token column with a KMS/HSM-protected key | **Suitable when tightly controlled** | Must separate DB read rights from decryption rights, plus audit logging |
| Backend RAM cache | Usable with limitations | Risks state loss on restart, memory dumps, and multi-instance races |
| HTML, JavaScript, `localStorage`, or JS-readable cookies | **Unsuitable for the BFF confidential client model** | Exposes tokens to browser/XSS and weakens the confidential boundary |
| Source code, public configs, logs, URLs/queries, analytics | **Strictly avoid** | Tokens get copied and replayed |

Implementation rules:

1. **Never return refresh tokens to the browser** when the backend acts as a confidential client managing grants server-side.
2. Use a **session cookie** (appropriate `Secure`, `HttpOnly`, `SameSite`) for the browser to call the BFF; the backend maps the session to its own token record.
3. Encrypt tokens at rest, separating record read permissions from decryption permissions; encryption keys reside in KMS/secret manager or an equivalent key management system.
4. Never store tokens in source repositories, app logs, APM, exceptions, support tickets, HTTP traces, or URLs.
5. **Restrict access** by user/service, tenant, environment, and purpose; isolate production tokens from staging/test.
6. Maintain policies for **backups, retention, deletion, and incident response**: backups containing encrypted tokens are also sensitive assets and must not be retained indefinitely.
7. Use TLS for all communication with the AS; verify hostnames/certificates and never disable certificate validation to work around errors.

### 8.1. Does putting a refresh token in a cookie keep the client confidential?

No. If the backend pushes the **refresh token** to the browser, the protection model relies on browser/cookie security and how the token is presented, no longer matching a server-side-only BFF. `HttpOnly` stops JS from reading the cookie directly, yet the browser still transmits it automatically, requiring analysis of **CSRF, XSS, cookie theft, same-site behavior, and session fixation**.

Once you choose a confidential BFF, the cleaner design is **the browser holds only a session cookie**, while refresh/access tokens stay on the backend. Never push refresh tokens out to the browser merely to "save a database table."

## 9. Rotation: why replace the refresh token after each use?

**Refresh token rotation** is a mechanism where the AS issues a **new refresh token** upon successful redemption and invalidates the **old refresh token**. The client stores the new token in place of the old one. If an old token reappears later, it may signal **reuse** from token theft or a race/retry requiring investigation.

```mermaid
stateDiagram-v2
    [*] --> RT0: AS issues RT0 to client A
    RT0 --> RT1: Refresh succeeds, RT0 consumed, RT1 issued
    RT1 --> RT2: Refresh succeeds, RT1 consumed, RT2 issued
    RT0 --> REUSE: RT0 reappears
    RT1 --> REUSE: RT1 reappears after consumed
    REUSE --> FAMILY_REVOKED: Policy detects reuse and revokes family
    RT2 --> EXPIRED: Expired / idle timeout
    RT2 --> REVOKED: Logout or grant revocation
    EXPIRED --> [*]
    REVOKED --> [*]
    FAMILY_REVOKED --> [*]
```

Benefits:

- Reduces the chance that a copied old token can keep exchanging for access tokens after the legitimate client used it.
- Surfaces suspected **token theft/replay** signals when a consumed token is re-presented.
- Helps manage each grant/session's lifecycle via a **token family**.

**However, rotation does not automatically prevent every attack.** If an attacker uses the refresh token **before** the legitimate client, the attacker may receive the new token; only when the client sends the old token does the AS detect reuse and revoke the family. Rotation helps **detect and halt continuation per policy**, without proving the legitimate user always "wins" the race.

### 9.1. Is rotation mandatory for confidential clients?

Do not assert that **every confidential client is required to rotate refresh tokens on every request**. OAuth Security BCP (RFC 9700) specifies requirements for **public clients**: refresh tokens for public clients must be sender-constrained or use rotation to detect replay. For already-authenticated confidential clients, the AS may select rotation, token binding, and other controls based on risk/policy. **Rotation remains a valuable option**, especially for long-lived grants, yet does not replace client authentication.

### 9.2. Renewal does not mean infinite extension

If the AS replaces refresh tokens after each use, define:

- **Absolute lifetime**: final cap for the entire grant/token family, never extended indefinitely unless explicitly permitted by policy.
- **Idle timeout**: expires if consecutively unused beyond a limit.
- **Session/consent lifetime**: user logout, withdrawn consent, account lock, or policy changes can invalidate the grant.
- **Rotation policy**: a new refresh token can have its own `expires_at`, yet still must not exceed the grant's absolute expiration if policy caps it.

A refresh request every few minutes **does not prove the user is still actively interacting**; never use refresh as sufficient freshness proof of login/MFA.

## 10. Rotation must be atomic and guard against parallel requests

Suppose a BFF runs 10 instances. The access token nears expiry; two requests from the same user arrive at two instances and both use **RT0** concurrently. Without coordination, the first may exchange into **RT1**, while the second uses already-consumed RT0, leading to:

- The AS treating the second request as **reuse**, revoking the entire family and forcing the user to log in again despite no attacker.
- The client writing new tokens out of order, re-saving RT0 or losing RT1.
- Two requests obtaining different access tokens or one failing with `invalid_grant`.

The solution requires **client-side coordination** and **AS-side atomic rotation**:

1. The client locks/coordinates refreshes **per session or grant** (single-flight), e.g., distributed lock or compare-and-swap on token version across multiple instances.
2. The AS processes a single refresh token inside an atomic transaction/row lock so **at most one redemption** succeeds.
3. The client updates **new token replacing old token** via versioned transaction/conditional write, never overwriting a newer token with an older one.
4. Never blindly retry a refresh request on timeout. The response may have already committed at the AS and dropped on the wire; retrying the same token can trigger reuse.
5. Design clear failure recovery, potentially prompting re-login when the new token is unknown or cannot be recovered safely.

```mermaid
sequenceDiagram
    participant R1 as Request A (BFF)
    participant R2 as Request B (BFF)
    participant STORE as Shared token store
    participant AS as Authorization server
    R1->>STORE: Lock refresh for grant G
    STORE-->>R1: Lock acquired, RT0
    R2->>STORE: Lock refresh for grant G
    STORE-->>R2: Wait / use updated result
    R1->>AS: Refresh RT0 + client authentication
    AS->>AS: Atomic consume RT0 -> issue RT1
    AS-->>R1: AT1 + RT1
    R1->>STORE: Atomically replace RT0 with RT1
    STORE-->>R1: Commit and release lock
    R2->>STORE: Read RT1 / AT1 after refresh
    STORE-->>R2: Use AT1, do not re-present RT0
```

### 10.1. Pseudocode for a confidential client

```text
function accessTokenFor(grantId, resource, requiredScope):
    tokenState = credentialStore.read(grantId)

    if tokenState.accessTokenIsUsableFor(resource, requiredScope):
        return tokenState.accessToken

    with distributedSingleFlightLock(grantId):
        current = credentialStore.read(grantId) // re-read after locking
        if current.accessTokenIsUsableFor(resource, requiredScope):
            return current.accessToken

        response = authServer.refresh(
            endpoint = configuredTokenEndpoint,
            confidentialClientAuth = configuredSecureClientAuth,
            refreshToken = current.refreshToken,
            scope = downscopeOnlyWhenSupportedAndNeeded
        )

        validateResponseTokenTypeAndPolicy(response)
        nextRefreshToken =
            response.refreshTokenIfPresentElse(current.refreshToken)

        credentialStore.compareAndSwap(
            grantId,
            expectedGeneration = current.generation,
            newAccessToken = response.accessToken,
            newRefreshToken = nextRefreshToken,
            newGeneration = current.generation + 1
        )
        return response.accessToken
```

This is **conceptual pseudocode**, not a complete solution for every distributed failure. In particular, if the AS rotated RT0 to RT1 yet the client dies before saving RT1, **the client may be unable to recover the grant**. Both AS and client need a clear recovery policy; never enable an unrestricted "grace period" accepting old tokens indefinitely just to dodge errors.

### 10.2. Atomic updates at the authorization server

```text
BEGIN TRANSACTION
  row = SELECT refresh_token WHERE digest = hash(rawToken) FOR UPDATE

  REQUIRE row exists
  REQUIRE row.client_id == authenticatedClient.id
  REQUIRE row.revoked_at IS NULL AND row.consumed_at IS NULL
  REQUIRE row.expires_at > databaseNow()
  REQUIRE row.grant still active, scope/resource permitted

  newRawToken = secureRandomRefreshToken()
  newDigest = secureDigest(newRawToken)

  UPDATE row SET consumed_at = databaseNow()
  INSERT successor token (
      digest = newDigest,
      client_id = row.client_id,
      grant_id = row.grant_id,
      family_id = row.family_id,
      generation = row.generation + 1,
      bounds = narrowedOrSameApprovedGrant
  )
  ISSUE new access token under current grant policy
COMMIT

RETURN access_token + new_refresh_token
```

In real code, access token generation, grant state recording, and token issuance must be ordered so **uncommitted credentials are never returned** and two requests cannot both succeed. If the system separates the token service and DB, appropriate transaction/idempotency mechanisms are required. Never write raw tokens into logs or audit tables.

## 11. Reuse detection: handling an old refresh token reappearing

When a consumed token is presented again, the AS cannot know by default whether it is an **attacker** or a legitimate request retried over the network. Because it cannot safely tell them apart, conservative policy typically:

1. Rejects the refresh request using the old token.
2. Flags or **revokes the suspected token family/grant** to invalidate living descendants per threat model.
3. Records a security event **without raw refresh tokens**: client ID, grant/family, timestamp, source, version, outcome.
4. Notifies/forces re-login when needed, evaluates unexpired issued access tokens, and applies appropriate revocation mechanisms.
5. Investigates concurrency or client token-persistence bugs before concluding a confirmed breach.

### 11.1. Should a "grace window" be allowed for retries?

Some ASes use a short window to reduce false positives when refresh requests repeat due to network issues. However, **grace** simultaneously opens a window where an old token can be re-presented, requiring careful replay risk evaluation.

If used, there must be a strict contract: very short duration, client binding, idempotency, no branching of the refresh family, concurrency control, and auditing. **Never treat retrying a consumed token as safe simply because the client authenticated.**

For backend confidential clients, prefer **single-flight refresh, atomic state persistence, and explicit recovery** over arbitrarily widening acceptance of old tokens.

### 11.2. An `invalid_grant` error alone does not prove theft

`invalid_grant` can occur when a refresh token is expired, revoked, wrong client, already used, or disallowed by policy. For clients, typical handling is to **stop retrying the old token**, mark the grant as needing a new authorization flow, or execute AS-designed recovery. Never resend the same token infinitely; it increases AS load and can trigger reuse policies.

## 12. Constraining scope, audience, and permissions on refresh

A refresh token is not a "ticket to request arbitrary new permissions." Minting new access tokens must still obey:

- **Original grant**: scopes/resources approved by user/AS, consent conditions, and policy.
- **Client binding**: refresh token belongs strictly to the properly authenticated client.
- **Current policy**: locked user, removed role, changed membership/tenant, withdrawn consent.
- **Audience/resource restriction**: never turn an Orders API token into Billing API access just because the client sends `resource=billing-api`.
- **Token lifetime and profile**: new access token has valid `iss`/`aud`/`exp`, without silently expanding TTL/permissions.

Example:

| Grant/refresh request | How AS can handle | What client must not assume |
| --- | --- | --- |
| Grant has `orders.read orders.create`, refresh requests `orders.read` | Issue narrower scope if AS/policy permits | Must not assume `orders.create` is still included |
| Grant has only `orders.read`, refresh requests `orders.refund` | Reject/restrict per policy | Cannot self-add permissions outside grant |
| Client A's refresh authenticated and presented by Client B | Reject | Client B cannot "borrow" grant A |
| User removed from tenant A | Revoke/narrow per current policy | New JWT must not carry stale out-of-policy rights |
| Revoked refresh token | `invalid_grant` or appropriate error | Cannot continue merely because old access token is cached |

**Access tokens** can be JWT or opaque; resource servers still validate issuer, audience, timestamps, scope, and owner/tenant policy. The AS accepting a refresh token **does not allow APIs to skip object-level authorization**.

### 12.1. Refresh tokens and OIDC `auth_time`

OIDC ID tokens may include `auth_time`, `amr`, and `acr` per profile. Refreshing an access token or receiving a new ID token **does not by itself prove the user just re-logged in or passed MFA**. If an operation requires high or recent authentication assurance, the client/backend must enforce step-up/re-authentication per policy rather than relying solely on the new token issuance time `iat`.

## 13. Revocation, logout, and session lifecycle

A refresh token's lifecycle does not end only at expiry. Events that may require the AS to invalidate grants/tokens:

| Event | Behavior to design |
| --- | --- |
| User logs out from one device | Terminate session and revoke that device's token/grant when policy requires |
| User chooses "logout everywhere" | Revoke related sessions/grants and address unexpired access tokens |
| Password reset, suspected account compromise | Revoke grants/refresh tokens per security policy, require re-authentication |
| User withdraws consent | Stop issuing withdrawn permissions; invalidate matching refresh/grant |
| Client secret/private key compromised | Rotate credentials, invalidate affected grants/tokens, and investigate |
| Refresh token reuse detected | Reject old token, consider revoking token family and session |
| Grant idle/absolute timeout | Issue no new access tokens even if client still holds refresh token |
| User loses tenant access | Evaluate policy at AS and APIs; narrow/revoke related permissions |

OAuth 2.0 Token Revocation (RFC 7009) defines an endpoint for clients to ask the AS to revoke tokens per applicable rules. Upon revoking a refresh token, the AS can invalidate the grant and related tokens per policy, yet **must not promise that all already-issued self-contained JWT access tokens become invalid immediately** if resource servers only verify signatures offline until `exp`.

**Refresh token rotation and revocation are two separate concerns.** Rotation consumes an old token when exchanging for a new one; revocation can happen at any time due to logout, incidents, policy, or grant termination.

### 13.1. Note on session cookies

In a BFF, the browser usually holds a session cookie while the server holds OAuth tokens. **Terminating the session cookie** and **revoking the OAuth grant** must coordinate, yet are not automatically the same operation. If only the browser cookie is deleted while the refresh token stays alive on the backend, the ability to obtain access tokens may persist depending on design. Define explicit logout procedures, including when a user terminates sessions from another device.

## 14. Token endpoint error handling and disciplined retries

| Response / issue | Typical meaning | Client handling |
| --- | --- | --- |
| `200 OK` + access token, no new refresh token | AS issued a new access token without rotating in this response | Retain existing refresh token per contract; update access token and expiry |
| `200 OK` + new access/refresh token | AS issued a new refresh token | **Atomically replace** old token with new token |
| `invalid_client` or HTTP 401 client authentication failure | Client credentials invalid or rejected | Do not fall back to less secure methods; check config/credential rotation |
| `invalid_grant` | Refresh token/grant not accepted | Stop retrying old token; transition to re-authorization/recovery |
| `invalid_scope` | Requested scope invalid/disallowed | Fix request per grant/policy; never self-grant extra scope |
| Timeout/network disconnect | Unknown whether AS processed the request | Do not blindly retry a refresh token that may already be consumed; apply single-flight/recovery |
| AS returns 5xx | AS infrastructure failure | Backoff/circuit breaker, keep state consistent, never let APIs use unverified credentials |
| Response missing `access_token` or unexpected `token_type` | Contract violation in response | Reject result, alert, and do not overwrite valid state |

### 14.1. Do not treat resource server `401` as a reason for infinite refreshes

An API may return 401 because the access token expired, has the **wrong audience**, wrong issuer, or wrong profile. If the client keeps refreshing a token that still yields access tokens with the wrong audience, retrying fixes nothing. Instead:

1. Align token request and resource/audience with the contract.
2. Refresh **up to a bounded policy limit** when the cause matches expiration.
3. If still receiving 401/`invalid_token`, stop, log safe metadata, and trigger investigation/re-authorization per policy.
4. On 403 due to **`insufficient_scope`**, do not silently refresh to "try your luck"; request additional permissions via a consent/policy flow if supported.

## 15. Backend integration pseudocode

A **confidential BFF** must keep refresh tokens and client credentials on the server, never accepting browser-supplied values to "refresh permissions" for another user.

```text
function handleBrowserRequest(sessionCookie, requestedOrder):
    session = validateOwnServerSideSession(sessionCookie)
    if session invalid:
        return redirectToLogin()

    grantId = session.boundGrantId
    credential = trustedCredentialStore.loadForSession(grantId, session.userId)
    if credential missing or grant revoked:
        endSession(session)
        return redirectToLogin()

    accessToken = accessTokenFor(
        grantId,
        resource = "https://api.example.com/orders",
        requiredScope = "orders.read"
    )

    return ordersApi.getOrder(
        Authorization = "Bearer " + accessToken,
        orderId = requestedOrder
    )
```

**Defensive layers outside the pseudocode:**

- Session cookies require protection against session fixation, CSRF, XSS, and policy-based expiry/rotation.
- `grantId` must come from the verified **server-side session**; never trust a browser-submitted `grantId` to access another user's refresh token.
- The token store must prevent cross-tenant/cross-user reads, avoiding turning token storage keys into an IDOR.
- Client authentication credentials must come from a secret manager/KMS or secure config, never from user requests.
- All requests to AS/API use TLS; tokens never appear in URLs/logs.
- If refresh fails, **never allow API calls to proceed using a token known to be invalid**.

## 16. Multi-server deployment and disaster recovery

In production, backends run across multiple instances and restart frequently. Refresh token design must account for:

### 16.1. Distributed credential store

If each node keeps refresh tokens only in RAM, rotation can happen on node A while node B remains unaware and keeps sending the old token. Use a **shared protected token store**, version synchronization, single-flight refresh, and access token expiry checks on every request.

### 16.2. State committed at AS yet response lost

The AS consumed RT0 and issued RT1, yet the connection to the client dropped before the client received RT1. The client does not know RT1. Under strict rotation, RT0 can no longer be redeemed. This is not merely a retry bug—it is a **delivery semantics** problem. Design recovery beforehand:

- Restart the user's authorization flow when the grant cannot be recovered safely.
- If the AS supports dedicated idempotency/recovery, follow the protected contract without creating branched token families.
- Never turn on a wide grace window or retain old tokens indefinitely just to "avoid session loss."

### 16.3. Secret/key rotation

Client secrets or keys for client assertions may need rotation while grants remain active. AS and client must agree on transition periods, old key usage permissions, registering new keys, and incident revocation. **Do not change `client_id`** of an old grant and assume its refresh token works under the new client; tokens must remain bound to the original client per AS rules.

### 16.4. Metrics and alerts

Track **successful refreshes**, `invalid_grant`, client authentication failures, reuse events, timeout rates, token family revocations, and multi-instance refresh races. Never collect raw tokens or client secrets in metrics. A sudden spike in refresh errors may point to a rotation/concurrency bug, AS outage, or credential incident.

## 17. Threat model: what if an attacker compromises different assets?

| What attacker obtains | Risk | Mitigations |
| --- | --- | --- |
| **Access bearer token only** | Call APIs matching audience/scope during TTL if no sender constraint | Short TTL, narrow scope/audience, object authorization, DPoP/mTLS where appropriate |
| **Confidential client's refresh token only** | Can try redeeming, yet blocked without valid client authentication | Bind refresh token to client, require client authentication, secure storage |
| **Client secret/private key only** | Can impersonate client; with Client Credentials can request new tokens | KMS/HSM/secret rotation, scope/grant policies, workload isolation |
| **Both refresh token and client credential** | Can request new access tokens, take over grant | Revoke grant/family, rotate credentials, reuse detection, investigate leak source |
| **Read access to plaintext token DB** | Can copy many refresh tokens | Encryption at rest, access controls, avoid plaintext storage at AS when unnecessary |
| **An old consumed RT** | Attempt replay to exchange tokens | Rotation and reuse detection, family revocation per policy |
| **Code execution on BFF** | Can use in-process sessions/tokens and read secrets | Runtime hardening, least privilege, egress limits, logs/audits, session lockdown after incident |
| **Browser session cookie** | Can use BFF as the user even without the refresh token | Session protection, CSRF/XSS defenses, session expiry, and anomaly detection |

**Client authentication is no silver bullet.** It mitigates the risk of a **standalone stolen refresh token**, yet cannot stop an adversary who controls both the server and authentication secrets. Defense in depth, API authorization checks, and revocation upon exposure detection remain essential.

## 18. Common design mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Pushing refresh tokens to the browser despite using a confidential BFF | Expands token exposure surface, complicates XSS/CSRF | Keep tokens server-side; browser holds only session |
| Sending refresh tokens to resource APIs as Bearer | Misuse, risks leaking long-lived credentials | Redeem only at the AS token endpoint |
| Authenticating the client without checking the token belongs to that client | Client B can borrow Client A's grant | Bind RT to client ID and verify match at AS |
| Storing plaintext refresh tokens in DB/logs | Mass token exposure | Encrypt in client store; AS stores digest/HMAC where feasible; redact logs |
| Using `client_credentials` yet still trying to request refresh tokens | Adds unnecessary long-lived secrets | Request new access tokens via client auth |
| Assuming `offline_access` always yields an RT | Integration breaks when AS declines | Handle responses and consent/policy gracefully |
| Keeping old token in use after new refresh token is issued | Triggers reuse detection and kills the grant | Replace token atomically; never keep old token as fallback |
| Two backend instances refresh the same token | Race, false-positive reuse, family revocation | Single-flight/distributed coordination and state versioning |
| Infinite retries of old RT on timeout | Easily reuses a token the AS already consumed | AS-supported recovery/idempotency policy; bounded retries |
| Letting refresh tokens live forever whenever actively used | Increases long-term hijack risk | Absolute/idle expiry and session/consent policies |
| Refreshing grants arbitrary extra scopes/audiences | Privilege escalation | Bound grants, scopes, resources, current policy |
| Assuming logout immediately blocks unexpired access JWTs | Old tokens stay usable offline | TTLs, introspection/session version/denylist if required |
| Treating new `iat` as recent user MFA | Bypasses step-up and reauthentication | Check `auth_time`/`acr` and appropriate policies |
| Returning internal data despite failed refresh | Fail-open | Reject request or redirect to login/recovery |

## 19. Case study: BFF with two instances and token rotation

A company operates web app `inventory-portal` across two backend instances, using Authorization Code with confidential client `inventory-bff`. The user granted `inventory.read inventory.adjust` for the Inventory API. The AS issued:

```text
access_token = AT0 (aud=inventory-api; scope=inventory.read inventory.adjust; TTL=10m)
refresh_token = RT0 (bound to client inventory-bff + grant G17)
```

When AT0 nears expiration:

1. **Instance A** receives an inventory view request and acquires the refresh lock for `G17`.
2. **Instance B** receives a similar request and awaits the lock.
3. A authenticates `inventory-bff` to the AS and sends RT0 to the token endpoint.
4. The AS verifies RT0 belongs to `G17` and the right client, grant is active, atomically consumes RT0, and issues AT1/RT1.
5. A writes AT1/RT1 and increments the version in the credential store; B reads the new state and uses AT1.
6. The Inventory API receives AT1, verifies audience and scope, and checks specific warehouse permissions per tenant.

### 19.1. Scenario: old token reused

A mysterious request sends RT0 after A/B already moved to RT1. The AS knows RT0 is consumed; it could be an attacker or a buggy request. The AS rejects it and applies the reuse policy to family `G17`. If policy revokes the family, the backend must **not retry RT1** once it knows the family is revoked; instead, it triggers re-authorization and investigates the incident.

### 19.2. Scenario: user loses `adjust` permission

The user has `inventory.adjust` removed. The AS must not keep issuing out-of-policy permissions just because RT1 remains valid. If AT2 is issued with only `inventory.read`, the frontend may hide the adjust button, yet the **Inventory API must still reject** `POST /adjust` due to missing scope or lost user permissions. An older unexpired JWT access token AT1 might still carry `inventory.adjust` until `exp`, so the API needs policy lookup/TTL/revocation per security goals.

### 19.3. Scenario: Client Credentials

A server-side job `stock-sync` uses only a service identity to import inventory. It has its own client authentication, uses `grant_type=client_credentials`, and fetches new access tokens when AT expires. **No refresh token family needs to be built for the job** when the AS does not issue one and business logic does not require it.

## 20. Test matrix

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | Confidential client presents valid RT and authenticates properly | AS issues access token if grant/policy remain valid |
| 2 | Valid RT yet client authentication fails | Reject; issue no access token |
| 3 | Authenticated Client B uses RT issued to Client A | Reject client binding |
| 4 | RT expired, revoked, or grant gone | `invalid_grant`/appropriate error; issue no token |
| 5 | Refresh request asks for scope outside grant | Reject or restrict per policy/profile |
| 6 | Refresh request asks for audience/resource outside grant | Reject per resource restriction |
| 7 | AS returns new refresh token after rotation | Client atomically persists new RT replacing old RT |
| 8 | Consumed RT is reused | Reject, trigger reuse policy/audit |
| 9 | Two instances refresh the same grant concurrently | Single-flight; no false-positive reuse |
| 10 | AS commits rotation yet response is lost | Client has clear recovery, no infinite retries of old RT |
| 11 | AS returns 200 missing access token or invalid token type | Client rejects response and keeps state consistent |
| 12 | AS network failure or 5xx | No fail-open; backoff/recovery per policy |
| 13 | AS returns access token with reduced scope | Backend/API does not treat old scope as still present |
| 14 | Browser tries sending another user's token/grant ID to BFF | Cannot retrieve another refresh token or session |
| 15 | Refresh token appears in URL/log/trace | Redaction/monitoring detects and blocks |
| 16 | User logs out or withdraws consent | AS/client revoke matching grant |
| 17 | Password reset or account lock | Refresh revoked per security policy |
| 18 | Unexpired old access JWT after refresh revocation | Behavior matches committed TTL/denylist/session lookup |
| 19 | `client_credentials` response lacks RT | Client still obtains new AT via client authentication |
| 20 | Client secret/private key rotation | Grant handled per policy without exposing secrets |
| 21 | Client requests `offline_access` yet AS issues no RT | Client handles gracefully without crashing or fabricating tokens |
| 22 | Refresh lacks fresh MFA yet action requires step-up | Require re-authentication/assurance instead of trusting new `iat` |

**Do not test only "refresh returns 200."** Include token endpoint integration tests, rotation/reuse state tests, multi-instance races, lost-response fault injection, and negative tests on client binding and scope/audience.

## 21. Confidential-client refresh token implementation checklist

1. **Grant purpose:** Is a refresh token truly needed for an Authorization Code user session? For Client Credentials, was fetching a new AT instead of an RT chosen?
2. **Client classification:** Is the client registered as confidential and are credentials genuinely confined to the backend, never placed in browsers/mobile?
3. **Client authentication:** Does the token endpoint authenticate the client via its registered method; are client credentials securely stored, rotated, and access-restricted?
4. **Token binding:** Is the RT bound to the right `client_id`, grant/subject, scope/resource, and policy; does the AS verify the match after authenticating the client?
5. **Storage:** Does the backend encrypt stored RTs, restrict permissions, avoid logging, and never send them to the frontend?
6. **Lifetimes:** Are absolute/idle expiry, session/consent lifetimes, and inactive-user policies enforced?
7. **Rotation:** If used, are atomic consume+issue, token families, reuse detection, audit records, and revocation implemented?
8. **Concurrency:** Are single-flight/distributed locks, compare-and-swap, and lost-response recovery in place?
9. **Scope/audience:** Do new ATs avoid escalating privileges beyond the grant; do APIs still verify `iss`, `aud`, `exp`, scope, and owner/tenant?
10. **Logout/revocation:** How are tokens/grants/sessions handled on logout, consent withdrawal, password reset, client credential compromise, or reuse?
11. **Replay:** Have risks of losing only the RT, losing only client credentials, and losing both been evaluated; are sender constraints and anomaly detection considered appropriately?
12. **Monitoring:** Are metrics for `invalid_client`, `invalid_grant`, reuse/rotation, and timeouts captured without leaking secrets?
13. **Testing:** Are there negative tests for wrong client, wrong grant, excessive scope, old tokens, concurrent requests, AS outages, key rotation, and locked accounts?

**Key takeaway:** Refresh tokens for confidential clients are only secure when the **authorization server properly authenticates the client, verifies the refresh token belongs to that grant/client, bounds scope/audience, and manages the entire lifecycle**. Backends must protect tokens as sensitive credentials; rotation and reuse detection help restrict/detect replay, yet require transactions, multi-instance coordination, and appropriate recovery. A refresh token **does not replace client authentication**, turn into an access token, or permit expanding permissions beyond the initial grant.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): public/confidential client classification, section 4.4 Client Credentials, section 5 token response, and section 6 Refreshing an Access Token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token protection, client binding, rotation, and replay detection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking OAuth tokens/grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): access tokens at resource servers and bearer token risks.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): binding authorization codes to clients.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and token binding.
- [RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT client assertions.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens by actor/resource and delegation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource scoping for tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens and claims.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking opaque token state.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `offline_access`, ID token, `auth_time`, and client authentication in OIDC.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): secret storage, token handling, CSRF, and OAuth risk mitigation.
