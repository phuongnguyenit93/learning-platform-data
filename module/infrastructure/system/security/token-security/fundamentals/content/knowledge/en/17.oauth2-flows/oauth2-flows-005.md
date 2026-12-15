# Refresh Token Grant

In an e-commerce application, a user signs in using OAuth 2.0/OpenID Connect (OIDC) to view orders. The Authorization Server issues an **access token** valid for only 10 minutes and a **refresh token** according to client policy. After 10 minutes, the browser/BFF may still have a valid application session, yet the old access token has expired. The application does not necessarily have to send the user through the login screen again: the **OAuth 2.0 Refresh Token Grant** allows an OAuth client to present a valid refresh token at the **Authorization Server's token endpoint** to request a new access token within the authorized scope.

Crucially, a refresh token **is not a long-lived access token**. It is a high-value credential presented **to the Authorization Server**, never to a Resource Server. The Authorization Server must verify the client, grant, permissions, status, and security bindings before issuing new tokens. In many designs, refresh tokens are also **rotated** to detect stolen copies and replay attempts.

A poorly implemented flow can turn a leaked refresh token into continuous acquisition of new access tokens, unauthorized expansion of `scope`/`aud`, or mass logouts when concurrent requests use a refresh token that has already been rotated.

This lesson belongs to the **OAuth2 flows** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on the Refresh Token Grant within the secure token lifecycle, connecting JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC authentication and authorization, claims/scope/audience validation, storage, revocation, and preventing token theft or replay.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain what the **Refresh Token Grant** is for and distinguish it from the Authorization Code Grant, Client Credentials, and re-authentication.
2. Fully describe the `grant_type=refresh_token` request, client authentication requirements, and token responses.
3. Distinguish **access tokens**, **refresh tokens**, **ID tokens**, and **browser/server sessions** within a user session.
4. State the limits on scope, audience, resource, client binding, and grant when issuing a new access token.
5. Design **refresh token rotation**, **reuse detection**, token families, revocation, and idle/absolute lifetimes.
6. Handle concurrent refresh requests in a BFF, multi-instance deployments, and network failures.
7. Protect tokens on both the client and Authorization Server, covering confidential/public clients, DPoP, or mTLS where applicable.
8. Analyze `invalid_grant` errors, stolen refresh tokens, token substitution, stale claims, and test scenarios.

## 2. What problem does the Refresh Token Grant solve?

### 2.1. Access tokens should have a limited lifetime

An access token is typically a bearer credential accepted by a Resource Server when issuer, audience, scope, validity timestamps, and resource permissions match. If a token leaks via logs, a device, or compromised JavaScript, anyone holding a copy can try using it until it expires or is invalidated.

Limiting `exp` shrinks the abuse window, but forces the client to have a way to obtain fresh tokens to maintain user experience or running tasks.

The **Refresh Token Grant** separates two responsibilities:

- **Access token:** authorizes calling a Resource Server for the right `aud` and `scope` over a relatively short period.
- **Refresh token:** a credential issued by the Authorization Server to the client to request new access tokens **within the granted authorization and policy**, without necessarily requiring Resource Owner interaction every time.

### 2.2. A concrete example

~~~text
Issuer:              https://login.example.com
OAuth client:        shop-bff
Principal:           user-742
Resource Server:     orders-api
Authorized scopes:   orders:read
Access token TTL:    10 minutes (illustrative)
Refresh token:       R1 managed by AS

09:00  Login/authorization; AS issues A1 and R1.
09:08  BFF still calls orders-api with unexpired A1.
09:11  A1 expires; BFF requests a new access token using R1.
09:11  AS verifies R1/client/grant; may issue A2 and R2.
09:12  BFF uses A2 to call orders-api; R2 remains in server-side store.
~~~

**No step sends `R1` or `R2` to the Orders API.** A Resource Server accepts only access tokens meant for it; refresh tokens go solely to the AS token endpoint.

### 2.3. What the Refresh Token Grant does NOT do

- It does not re-authenticate the Resource Owner or prove the user just completed MFA or consented.
- It does not automatically upgrade scope, audience, tenant, or role.
- It does not keep the application's or Identity Provider's browser session alive forever.
- It does not guarantee old access tokens are immediately revoked.
- It does not replace the Resource Server verifying access tokens and per-object permissions.
- Not every grant receives a refresh token; **the AS decides whether to issue one** based on client type and policy.
- It does not guarantee a refresh token lasts forever or remains valid for every renewal attempt.

## 3. Four roles and two token paths

| OAuth 2.0 role | Action performed |
|---|---|
| **Resource Owner (RO)** | Principal authorized to grant resource access. In user-facing flows, this is typically the end user or an authorized delegate. |
| **OAuth Client** | Registered application that receives and protects the refresh token and executes the Refresh Token Grant as configured. |
| **Authorization Server (AS)** | Verifies client/grant/refresh token, enforces policy, issues a new access token, and optionally rotates the refresh token. |
| **Resource Server (RS)** | Receives the access token, verifies `iss`, `aud`, `exp`, `scope`/permissions, status if needed, and resource access rights. |

Boundary diagram:

~~~mermaid
flowchart LR
    RO[Resource Owner / End User]
    C[OAuth Client / BFF]
    AS[Authorization Server]
    RS[Resource Server]

    RO -->|Grants permission / logs in during initial flow| AS
    C -->|Refresh token R1 to token endpoint| AS
    AS -->|Access token A2, optionally Refresh R2| C
    C -->|Access token A2 to API| RS
    RS -. Never receives refresh token .-> AS
~~~

The **OAuth client** may be a backend `shop-bff`, a mobile app, or an SPA; refresh token protection strategies vary by client type. **The AS** decides what new tokens to issue. **The RS** never uses the refresh grant to extend an expired JWT access token on its own.

### 3.1. A refresh token is bound to a client/grant, not a "blank check"

Under OAuth 2.0, a refresh token is issued to a specific client and bound to an authorization grant. When the client presents the refresh token, the AS must verify bindings against the grant's conditions, such as:

~~~text
token family / grant       grant-81f
client_id                  shop-bff
principal/sub              user-742
authorized resource        orders-api
authorized scope           orders:read
issuer                     https://login.example.com
refresh status             active
client status              active
rotation version           3
grant permissions          currently permitted by policy
~~~

These fields form an **illustrative logical model**, not a mandatory refresh token payload. If another client steals R1 and claims `client_id=partner-web`, the AS must never issue a new access token to that client merely because R1 looks valid.

## 4. Lifecycle of a Refresh Token Grant

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Resource Owner
    participant C as OAuth Client / BFF
    participant AS as Authorization Server
    participant DB as Refresh Token / Grant Store
    participant API as Resource Server

    U->>C: Uses application
    C->>AS: Authorization Code + PKCE (initial flow)
    AS->>DB: Create grant, persist token state
    AS-->>C: Access A1 + Refresh R1 (if issued)
    C->>API: Bearer A1, matching aud
    API-->>C: Response while A1 is valid
    Note over C: A1 near expiry or expired
    C->>AS: POST /token, grant_type=refresh_token, R1
    AS->>DB: Check R1, client, grant, revocation, expiry, policy
    DB-->>AS: Active, authorized
    AS->>DB: Atomic rotate R1 -> R2 if applicable
    AS-->>C: Access A2, optionally Refresh R2
    C->>C: Store new tokens securely
    C->>API: Bearer A2
    API->>API: Verify A2 and current permissions
    API-->>C: Result / denial
~~~

The diagram depicts a common case; **not every AS rotates refresh tokens on every use**. In many environments, rotating refresh tokens or binding them to a client key is a critical security-profile requirement; policy differences and client types are distinguished in later sections.

### 4.1. How does it differ from the Authorization Code Grant?

The **Authorization Code Grant** is typically used to establish the initial grant and tokens after the user authenticates and authorizes access. The client receives an authorization code and exchanges it using PKCE and, where applicable, client authentication.

The **Refresh Token Grant** uses an **already-issued refresh token** from a valid grant to obtain a new access token, usually without re-opening the authorization UI. It does not carry an authorization code or the prior login's `code_verifier`. PKCE protects the **authorization code**, not proof of holding a refresh token.

### 4.2. How does it differ from the Client Credentials Grant?

In Client Credentials, a client obtains tokens using its **service** identity/permissions, and typically just repeats the grant at the AS when the access token expires. **Normally, there is no need to issue a refresh token for Client Credentials**, and RFC 6749 states a refresh token **SHOULD NOT** be included in that grant's response.

If a vendor profile defines different behavior, verify the exact contract; never assume an end-user-bound refresh token exists when there is no end user.

## 5. The `grant_type=refresh_token` request

The client sends an **HTTP POST** to the **token endpoint** over TLS, typically with an `application/x-www-form-urlencoded` payload.

### 5.1. Confidential client: authenticating the client at the token endpoint

Illustrative example using HTTP Basic for a client with credentials:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <illustrative-client-authentication>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&
refresh_token=R1_EXAMPLE_ONLY
~~~

In practice, the form body must be properly URL-encoded; line breaks above are purely for readability. Confidential clients **must be authenticated by the AS** using their registered method where applicable—such as client secret Basic, `private_key_jwt`, or mTLS; Basic is not the only method, and real secrets **must never be written into docs/logs**.

`refresh_token` is **required** in the Refresh Token Grant; `grant_type` must be exactly `refresh_token`.

### 5.2. Public client: no trustworthy secret on the device

Public clients like mobile apps or SPAs cannot protect a client secret embedded in user-distributed code the way a confidential client can. Illustrative request when the AS has a registered public client:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&
refresh_token=R1_PUBLIC_EXAMPLE&
client_id=shop-mobile
~~~

When a public client does not perform confidential client authentication, the AS requires `client_id` to identify the client/grant per OAuth 2.0. **`client_id` is not a password**, and simply sending the right client ID string does not prove the device holds a valid token. The AS must also verify that the refresh token was issued **to that client**, its status, and rotation/sender-binding protections.

Many modern public clients require **refresh token rotation or sender-constrained refresh tokens** per the OAuth 2.0 Security BCP; never treat this bare HTTP example as a complete security configuration.

### 5.3. Optional `scope` parameter

A request may ask only for **the granted scope or a narrower subset**:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=R1_EXAMPLE_ONLY&
scope=orders%3Aread
~~~

Per RFC 6749, `scope` during refresh is **optional**; if present, the requested scope **must not include any scope beyond the original grant**. If omitted, it is treated as the originally granted scope, still subject to current policy. The AS may narrow or deny it if permissions have changed.

**There is no need** to resend `scope` on every refresh; follow the AS contract and keep track of actually granted scopes.

### 5.4. Can resource/audience be requested?

**RFC 8707** defines the `resource` parameter for token requests when applicable and supported by the AS. Illustrative example:

~~~text
grant_type=refresh_token
refresh_token=R1_EXAMPLE_ONLY
resource=https://api.example.com/orders
scope=orders:read
~~~

The AS **must not** issue an access token for arbitrary APIs simply upon seeing a new `resource`. The target resource must align with the **grant, client registration, AS policy, and authorized scope**. Depending on the provider, changing `resource` on refresh may be forbidden, allowed within an already-authorized set, or require a new token/authorization flow.

`aud` in the access token is **an issuance decision made by the AS**. `resource` does not necessarily match the literal `aud` string. Switching authority to another API or changing actor/delegation may require another grant or AS-controlled token exchange; never expand a grant merely by changing a `resource` string.

## 6. Response on successful refresh

### 6.1. With refresh token rotation

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "A2_EXAMPLE_ONLY",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "R2_EXAMPLE_ONLY",
  "scope": "orders:read"
}
~~~

Under OAuth 2.0, a successful response **must contain `access_token` and `token_type`**; `expires_in` is recommended, `refresh_token` may appear, and `scope` is returned when the granted scope differs from what was requested per rules. `Cache-Control: no-store` and `Pragma: no-cache` headers protect responses carrying tokens/credentials.

If the AS issues `R2` replacing `R1`, the client must:

1. Treat `R2` as the new refresh token for that grant/family.
2. Update its token store safely and **never reuse `R1`**.
3. Handle persistence errors per policy, because reusing `R1` can trigger reuse detection at the AS.
4. Keep `A2` on the appropriate client/server side without exposing tokens in logs or crash reports.

### 6.2. When no new refresh token is returned

The AS may return a response omitting `refresh_token`:

~~~json
{
  "access_token": "A2_EXAMPLE_ONLY",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

In a non-rotating profile, the client may continue using its current refresh token **if the AS still permits it**. However, never conclude "no `refresh_token` field means R1 is valid forever": the grant may still be revoked, expire, or follow a different AS policy. The client must follow the agreed issuance/rotation rules.

### 6.3. `scope` in the response is not decorative

If the AS reduces scopes after a user's privileges are downgraded, the new access token might carry only `orders:read` instead of `orders:read orders:create`. The client must never use an older cached scope/role in its session to assume the new token still allows creating orders.

For JWTs, `scope` may appear in token claims; for opaque tokens, the RS gets metadata via introspection. Both must reflect the **scopes the AS actually granted** per profile.

### 6.4. Can OIDC return an ID token in a refresh response?

In OIDC, when refreshing a user-authentication grant, the OP **may** return a new `id_token` per OpenID Connect Core rules. Never assume every refresh response contains an ID token, and a new `id_token` **does not prove the user just re-authenticated**.

If an ID token is returned, the OIDC Client must verify it per refresh/OIDC profile rules: matching `iss`, `aud`, `sub`, and related constraints. Never send an ID token to a Resource Server in place of an access token. If the app needs fresh MFA or a recent `auth_time`, invoke proper **re-authentication/step-up** rather than relying on the new token's `iat`.

## 7. What must the Authorization Server check before issuing A2?

This is the security decision point. The AS cannot simply check whether `R1` "exists in the database."

| Condition | Verification example | Risk if skipped |
|---|---|---|
| **Token endpoint and TLS** | Accept only over HTTPS at trusted AS | Refresh token leaked in transit. |
| **Client identity** | Exact registered client; confidential client auth when required | Another client uses a token outside its grant. |
| **Grant binding** | R1 bound to `client_id=shop-bff` and `grant-81f` | Token swapped across apps/sessions. |
| **Refresh token validity** | High-entropy lookup/cryptographic proof valid, unrevoked, unexpired | Forged or dead token accepted. |
| **Rotation/reuse policy** | R1 active, unspent; check family/sequence | Stolen token slips through or copies mishandled. |
| **Sender binding if applicable** | DPoP proof/mTLS key/cert matches confirmation/binding | Copied token usable outside device/client. |
| **Client/grant status** | Client active; grant/consent not revoked | Continues issuing tokens for disabled app. |
| **Principal/tenant policy** | User still active; membership/rights valid per policy | Retains revoked scopes/tenants. |
| **Scope** | Requested scope does not exceed original grant/current policy | Privilege escalation. |
| **Audience/resource** | Resource belongs to grant and client allowed resources | Issues access token for a different API. |
| **TTL and security policy** | Access token expiry bounded by risk/client/resource limits | Overly long-lived token or stale state. |
| **Rate limits/anomalies** | Excessive refreshes, token reuse, unusual location/risk | Credential stuffing, brute force, or replay. |

### 7.1. Authorization Server pseudocode

~~~text
function refreshGrant(request, authenticatedClient):
    assert request.grant_type == "refresh_token"
    assert request.refresh_token present
    assert tls_and_token_endpoint_policy_valid

    client = resolveAndAuthenticateClient(authenticatedClient, request)
    if client invalid or disabled:
        reject according to OAuth client error policy

    token = findAndVerifyRefreshCredential(request.refresh_token)
    if token invalid, expired or revoked:
        reject invalid_grant

    if token.client_id != client.id:
        reject invalid_grant
    if senderBindingRequired(token) and !verifyProofOfPossession(token, request):
        reject

    with atomicFamilyTransaction(token.family_id):
        latest = readCurrentFamilyAndGrantState(token.family_id)

        if token is spent or not latest.current:
            handleReuseSignalAndRevokeFamilyPerPolicy()
            reject invalid_grant

        if grant revoked or principal/client policy disallows refresh:
            reject invalid_grant

        authorizedScopes = policy.allowedScopes(client, grant, resource)
        requestedScopes = request.scope or grant.originallyGrantedScopes
        if requestedScopes exceed grant or policy:
            reject invalid_scope or invalid_grant per context

        target = resolveResourceWithinOriginalGrant(request.resource)
        if target not permitted:
            reject invalid_target per supported profile

        newAccess = issueAccessToken(
            issuer = configuredIssuer,
            client = client,
            subject = grant.principal,
            audience = target.canonicalAudience,
            scopes = approvedScopes,
            ttl = policy.accessTokenTtl
        )

        if rotationPolicyEnabled:
            newRefresh = generateNewSecureRefreshToken()
            atomicallyMarkOldSpentAndPersistNew(newRefresh, token.family_id)
        else:
            newRefresh = none

        commit()
    return oauthTokenResponse(newAccess, newRefresh, approvedScopes)
~~~

**Illustrative pseudocode:** not exhaustive for all error types, locking/transaction mechanisms, or standard sender-binding. In practice, client authentication occurs prior to/alongside grant checks per OAuth; returning `invalid_scope`, `invalid_target`, or `invalid_grant` depends on context and profile. **Never log raw R1** for debugging.

### 7.2. Boundaries that must not be exceeded during refresh

~~~text
newIssuedScopes ⊆ originallyGrantedScopes
newIssuedScopes ⊆ currentlyAllowedScopesByPolicy
newIssuedAudience ∈ originallyAuthorizedResourcesAndClientPolicy
newAccessToken.exp <= AS_currentPolicyLimit
clientOfRefreshRequest == clientBoundToRefreshGrant
~~~

If the AS permits **downscoping** on refresh, the new token may hold fewer permissions than the prior one. Never allow "privilege escalation via refresh" simply by appending `scope=admin`, switching `resource=payments-api`, or altering `tenant_id` in the form.

### 7.3. The new access token's claims must be re-evaluated

Example JWT access token A1:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "client_id": "shop-bff",
  "scope": "orders:read orders:create",
  "iat": 1893452400,
  "exp": 1893453000
}
~~~

If the user's permissions are subsequently reduced, A2 may become:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "client_id": "shop-bff",
  "scope": "orders:read",
  "iat": 1893453000,
  "exp": 1893453600
}
~~~

Timestamps are illustrative, not signed JWTs. The new `iat` reflects **when the token was issued**, **not when the user last logged in**. AS/RS designs need strategies for stale permissions if rights can change during a JWT's lifetime.

## 8. Refresh token rotation and token families

**Refresh token rotation** is a mechanism where on each successful refresh, the AS issues a new refresh token, marks the old token spent/invalid, and links them within the same **token family/grant**.

Example:

~~~text
Initial issuance:
    R1 (active)      -> access A1

First refresh:
    R1 (spent)
    R2 (active)      -> access A2

Second refresh:
    R2 (spent)
    R3 (active)      -> access A3

Suspicious reuse:
    R1 presented again
    AS detects spent token and responds per reuse policy
~~~

### 8.1. How does reuse detection work?

If an already-rotated refresh token is presented again, the AS cannot inherently tell which caller is the legitimate owner and which is an attacker. Therefore, rotation implementations can **revoke the active token family** and force client/user re-authentication to stop a thief from continuing to mint new tokens.

**Subtle point:** the legitimate application itself can accidentally reuse R1 due to two concurrent requests or a crash. A reuse signal does not always prove an attack, but it is a security event that must be handled safely. Never disable reuse detection just to prevent logouts.

### 8.2. Atomic state transitions are required at the AS

Suppose two requests concurrently submit R1. If the AS simply executes:

~~~text
1. SELECT token WHERE status=active
2. issue new token
3. UPDATE old token status=spent
~~~

without race protection, both requests can read `active` before the `UPDATE` and both receive new refresh tokens. The family forks, breaking replay detection and corrupting token state.

A safe design must guarantee **only one valid transition** from R1 active to spent + R2 active per family, using sufficiently strong transactions/locks/CAS.

~~~text
BEGIN ATOMIC TRANSACTION
  assert R1.version == expected AND R1.status == ACTIVE
  mark R1 as SPENT
  create R2 as ACTIVE in same family
  record family.current = R2
COMMIT
~~~

This syntax is pseudocode; database isolation, unique constraints, token family versions, and failover must be engineered for the specific infrastructure.

### 8.3. Should there be a grace window?

Some providers support a brief "overlap/grace" window to avoid false positives from lost responses or concurrent valid requests. However, **an overly wide grace window** widens the interval during which an attacker holding a copy of R1 can still use it.

If a grace window is needed, you must:

- Document the exact conditions and duration.
- Never spawn multiple parallel token families arbitrarily.
- Define how legitimate retries are distinguished from anomalous reuse based on binding/risk.
- Rate-limit, monitor, and test lost-response scenarios.
- Avoid assuming a grace window is universally required by OAuth.

In a BFF architecture, **client-side single-flight refresh** dramatically reduces duplicate requests; do not rely solely on relaxing AS reuse detection.

## 9. Protecting public clients and confidential clients

### 9.1. Confidential clients

Backends/BFFs can protect a client secret, private key, or mTLS certificate, and normally authenticate to the AS at the token endpoint. **Client authentication is a binding layer:** the refresh token is exercised within the right client context.

However, a confidential client can still be compromised; if both the refresh token and client credentials are stolen, an attacker can attempt refreshes. Protect secrets securely, restrict access, audit, rotate, and harden the token store.

### 9.2. Public clients

SPAs/native apps lack a long-lived client secret that can be kept confidential from the user/device itself. Relying on `client_id` alone is therefore insufficient to protect a copied refresh token.

**RFC 9700 (OAuth 2.0 Security BCP)** requires refresh tokens for public clients to be **sender-constrained or use refresh token rotation**, enabling replay detection/mitigation. The AS must also decide whether to issue refresh tokens to a public client at all based on risk assessment.

Additional controls:

- Use Authorization Code + PKCE for the authorization flow; **PKCE does not protect refresh tokens after issuance**.
- Store tokens per platform guidance, minimizing XSS/malware access.
- Enforce rotation, token families, absolute/idle expiry, and reuse detection.
- Use sender binding such as DPoP when properly supported by client and AS/RS.
- Consider a **BFF** to keep refresh tokens on the server instead of storing them directly in the browser.

### 9.3. Sender-constrained refresh tokens

A refresh token can be **bound to a client key/certificate**, such as DPoP or mTLS under a supported profile. When presenting the token, the client must supply the corresponding proof of possession. The AS must **actually verify the binding**, not merely inspect claims or headers.

Sender binding reduces the usability of a copied refresh token if the attacker **lacks the private key/certificate**. It does not replace device/server hardening, as a deep compromise can steal both the key or abuse a live session.

For **sender-constrained access tokens**, the Resource Server must also verify proof and binding. Having the AS bind the refresh token **does not automatically** make every newly issued access token sender-constrained unless issued and enforced under the corresponding policy.

## 10. Lifetimes across the refresh token lifecycle

No single TTL number fits every system. Distinguish:

| Lifetime/status | Meaning |
|---|---|
| **Access token expiry** | Access token `exp`; API rejects afterward per validator and clock skew policy. |
| **Refresh token absolute lifetime** | Hard maximum lifetime of the refresh token/grant family; rotation does not necessarily extend forever. |
| **Refresh token idle expiration** | Expires if unused for a policy-defined inactivity window. |
| **Grant/consent expiration** | Resource Owner or organization authorization is no longer active. |
| **Client status** | Client disabled/revoked, causing refreshes to be rejected per policy. |
| **User/account status** | User locked, tenant membership removed, or policy demands re-authentication. |
| **Application browser session** | App's own cookie/session; does not automatically imply the refresh grant is still valid. |
| **OP/SSO session** | Authentication session at the Identity Provider; may differ from BFF session and token lifetimes. |

### 10.1. Rotation does not mean living forever

A system may issue R2, R3, R4 within the same family yet still **cut off at the original absolute expiration**. Or it may apply a sliding lifetime with a separate absolute cap. This policy is chosen by the AS; never assume "every refresh adds another 30 days forever."

### 10.2. Refresh token expires before the browser session

If the browser still holds a BFF session while the refresh token is revoked/expired, the BFF **cannot mint an access token on its own**. It must restart an authorization/re-authentication flow per policy or return an appropriate error. Never copy an old JWT and edit `exp`—that breaks the signature and violates issuance boundaries.

### 10.3. Browser logout does not automatically revoke every JWT

When a user logs out of a BFF, the session cookie should be invalidated server-side. The AS refresh grant may need separate revocation; unexpired access JWTs at an RS may still be accepted if the RS validates locally without state/denylists. Design **logout, revocation, and access-token TTLs** as complementary mechanisms without confusing them.

## 11. Storing refresh tokens at the client and Authorization Server

A refresh token is a credential capable of maintaining access without Resource Owner interaction each time; therefore **never treat it like ordinary configuration data**.

### 11.1. The AS can store a hash/HMAC of an opaque token

Many ASes issue refresh tokens as high-entropy random strings from a CSPRNG. The issuer can store an **HMAC/digest for lookup** instead of the raw token:

~~~text
Refresh token R2 sent to client over TLS

Authorization Server store:
  token_lookup_key      = HMAC-SHA256(secretLookupKey, R2)
  family_id             = fam-81f
  sequence              = 2
  client_id             = shop-bff
  grant_id              = grant-81f
  subject               = user-742
  allowed_resources     = [orders-api]
  granted_scopes        = [orders:read]
  status                = ACTIVE
  issued_at             = ...
  last_used_at          = ...
  absolute_expires_at   = ...
  sender_key_binding    = ... (if present)
  version               = 7
~~~

This is an **illustrative schema**. When R2 is presented, the AS uses its internal lookup key to locate the record and check client/binding, family, lifetimes, and status before deciding whether to rotate. Spent records can be retained long enough per policy to detect reuse.

- Tokens must be unpredictable, generated via CSPRNG with high entropy—never timestamps/user IDs.
- Use a dedicated HMAC key for lookup, separate from JWT signing keys or client secrets, with a protection/rotation plan.
- Persist family state, token versions, revocations, and expiries using sufficiently consistent database transactions.
- Never write raw R1/R2 into logs, traces, query strings, metric labels, or error messages.
- Backups/snapshots and database access controls are also part of the attack surface; enforce TLS, encryption/ACLs, and retention limits.
- Slow password-hashing algorithms are not required by default for high-entropy random refresh tokens if keyed lookup is properly designed.

OAuth does not mandate whether refresh tokens are JWTs or opaque. If a provider uses a structured format, **the client still must not decide validity/grants by decoding it**; the AS is the authority validating refresh tokens.

### 11.2. How does the client store the latest token?

For a confidential backend/BFF, use a **server-side authorized-client/token store** with read-access controls and encryption appropriate to the threat model. A record might contain:

~~~text
key:
  (issuer, client_id, principal_ref, grant_ref)

value:
  access_token_secret
  access_token_expiry
  refresh_token_secret
  refresh_family_version
  authorized_scopes
  authorized_audience
  last_successful_refresh_at
~~~

Keep refresh tokens out of the browser, restrict where raw secrets can be read, update atomically via CAS/transactions, and never serialize this record into DTO responses/logs. A browser **server-side session store** can hold a `grant_ref` pointer without embedding raw tokens, though frameworks may co-locate them safely if isolated.

### 11.3. Token storage is distinct from the browser session

- **Browser session cookie:** secret used by the BFF to look up application state, with its own idle/absolute expiry.
- **Access token:** credential used at the RS, with `exp` and `aud`/`scope`.
- **Refresh token:** credential presented at the AS to obtain new access tokens under grant/client binding.
- **OP session:** login session at the Identity Provider, distinct from the BFF session.

Browser logout does not automatically mean the AS revoked the refresh grant, and an expired access token does not automatically end the browser session. Manage these **distinct lifecycles** explicitly.

## 12. BFF and concurrent refresh requests

A dashboard fires three API requests simultaneously. All three hit different BFF instances and see A1 is about to expire. If all three send R1, one succeeds and rotates to R2 while the others may trigger reuse detection.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as BFF instance A
    participant B as BFF instance B
    participant S as Authorized Client Store
    participant AS as Authorization Server

    A->>S: Read refresh R1, version 5
    B->>S: Read refresh R1, version 5
    A->>AS: Refresh R1
    AS-->>A: Access A2, Refresh R2
    B->>AS: Refresh R1
    AS-->>B: invalid_grant / reuse event
    A->>S: Save R2, version 6
    B->>S: Old state may trigger unwanted logout or overwrite
~~~

### 12.1. Single-flight or distributed lock per grant

The BFF can coordinate so **only one refresh executes per grant** at a time:

~~~text
function getUsableAccessToken(grantRef):
    current = tokenStore.read(grantRef)
    if current.access.remainingLifetime > safetyWindow:
        return current.access

    with distributedSingleFlightLock(grantRef):
        latest = tokenStore.read(grantRef)

        if latest.access.remainingLifetime > safetyWindow:
            return latest.access

        result = callTokenEndpoint(latest.refresh)

        if result is unambiguously invalid_grant:
            invalidateGrantAndSessionAsPolicyRequires()
            requireReauthorization()

        if result succeeded:
            tokenStore.compareAndSwap(
                grantRef,
                expectedVersion = latest.version,
                nextAccess = result.access_token,
                nextRefresh = result.refresh_token
                              if returned else latest.refresh,
                nextVersion = latest.version + 1
            )
            return result.access_token
~~~

This is **pseudocode**, not a complete production distributed lock. Real locks need fencing tokens, timeouts, crash recovery, lost-update protection, transaction semantics, and error handling. After acquiring the lock, **re-read the token** because another request may have already refreshed it. Token updates must be atomic so newer state is never overwritten by stale state.

### 12.2. When the AS rotates but the response is lost

~~~text
BFF -> AS: Uses R1 to refresh
AS: Marks R1 SPENT, issues R2
AS -> BFF: Response containing R2 is lost to timeout
BFF: Still holds only R1, unaware whether AS committed
~~~

Retrying R1 can trigger reuse detection and revoke the family. You cannot deduce "timeout means the AS hasn't used R1."

The solution depends on the **AS's retry/idempotency semantics**: follow documented AS safe-retry mechanisms if any; some ASes offer controlled overlap/grace windows; when unrecoverable, invalidate the grant and prompt re-authorization. **Never retry infinitely** or artificially extend token lifetimes client-side to mask errors.

### 12.3. Choosing when to refresh

Do not refresh on every request. Use a bounded **safety window** before access token expiry based on TTL, latency, and clock skew—without making the window so wide it causes refresh storms or constant rotation. Refreshing when a valid request receives `401` due to token expiry is acceptable, provided the cause is checked and infinite retry loops are prevented.

## 13. Browser, mobile, and BFF: choosing where to store tokens

| Architecture | Where the refresh token lives | Specific risks |
|---|---|---|
| **BFF/confidential backend** | Server-side token store | Minimal exposure to browser JavaScript; must protect Redis/JDBC, CSRF/session cookies, concurrency, and logout. |
| **SPA public client** | If issued by AS, browser environment per policy | Same-origin XSS/scripts can steal tokens; rotation or sender binding, consider BFF. |
| **Native mobile public client** | OS secure storage/keychain where available, optionally key binding | Compromised device can still expose tokens/keys. |
| **CLI/desktop client** | OS credential vault or suitable secret store | Public clients typically lack trustworthy client secrets. |
| **Server-to-server** | Backend credential manager if actually issued | Client Credentials normally requests a fresh access token directly; refresh tokens usually unnecessary. |

### 13.1. Why is `localStorage` a concern?

JavaScript in the same origin can read `localStorage`; XSS or a compromised third-party script can exfiltrate tokens. `sessionStorage` has a different lifetime but does not block same-origin scripts from reading data. `HttpOnly` cookies prevent direct JS reads, yet the browser attaches them automatically, requiring **CSRF protection**; XSS can still issue authenticated requests.

With a BFF, the browser holds an appropriate `Secure`/`HttpOnly`/`SameSite` session cookie while the backend holds OAuth tokens. This reduces raw refresh token theft by browser scripts, though it does not replace CSRF defense, CSP/output encoding, session fixation protection, idle/absolute expiry, and server-side invalidation.

### 13.2. OIDC `offline_access` does not guarantee a refresh token

`offline_access` is a scope requesting offline access in OIDC subject to OP conditions, consent, and policy. Having `openid` does not guarantee a refresh token; requesting `offline_access` also **does not force the AS to issue one**. OIDC defines consent rules, including handling `prompt=consent` per context and profile.

The AS must weigh risk, client type, grant, and policy. If no refresh token is issued, the client must use another valid authorization flow to obtain new tokens—never trying to "forge" a refresh token or use an ID token in its place.

### 13.3. Lost device or mobile logout

Applications should support revoking the refresh grant/device session at the AS on device loss, logout, or suspected compromise, and wipe local credentials whenever possible. Token rotation/reuse detection can detect parallel copies in use, though it cannot prove which party is the legitimate owner.

## 14. OAuth token endpoint errors and retry policy

### 14.1. `invalid_grant`

Example when a refresh token is revoked/expired, belongs to another client, or was already rotated:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

Never return overly verbose reasons like "token R1 belongs to user X" or "secret expires in Y minutes," which leak metadata. The client must stop using the rejected credential, clean up token store/session state, and initiate fresh authorization when appropriate.

### 14.2. `invalid_client`, `invalid_scope`, `invalid_target`

- **`invalid_client`:** missing or wrong client authentication; a confidential client must never silently fall back to public-client mode. When authenticating via an `Authorization` header, OAuth requires an appropriate HTTP challenge, typically `401`.
- **`invalid_scope`:** requested scope is invalid or out of bounds; never covertly escalate privileges.
- **`invalid_target`:** may be returned per RFC 8707 when the target resource is unacceptable in a supported flow/profile.

### 14.3. Timeouts and `5xx` errors may not be safely retryable

| Situation | Safe handling |
|---|---|
| `400 invalid_grant` | Stop using that refresh token; trigger revocation/re-login per policy. |
| `401 invalid_client` | Investigate client auth/secret rotation; never downgrade authentication. |
| `invalid_scope` / `invalid_target` | Fix policy/request or obtain a new grant; never expand rights automatically. |
| `429 Too Many Requests` | Back off per AS guidance; prevent refresh storms, never log tokens. |
| `5xx` after request reached AS | Outcome may be ambiguous; retry only if AS defines safe semantics. |
| Network timeout after sending R1 | R1 may already be spent; never retry infinitely. |
| Token store outage | Fail closed; never accept unverifiable grants/states. |
| Clock skew | Sync clocks and apply bounded skew tolerance; never ignore expiry. |

**A Refresh Token Grant with rotation is not idempotent by default.** Retry logic must follow the AS contract rather than generic HTTP retry middleware.

## 15. How does the Resource Server verify the new access token?

A successful refresh does not alter the Resource Server's role. The Resource Server **never needs to receive R1/R2**; it receives only access token A2 issued by the AS for that API.

### 15.1. New JWT access token

Example JWT payload (unsigned, for explanation only):

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "client_id": "shop-bff",
  "scope": "orders:read",
  "iat": 1893453000,
  "nbf": 1893453000,
  "exp": 1893453600,
  "jti": "a2-8f31"
}
~~~

The Resource Server must verify:

1. JWT matches the **expected token type/profile**, such as an RFC 9068 JWT access token if chosen; reject ID tokens or refresh tokens presented as access tokens.
2. Signature and algorithm using trusted keys bound to the issuer; never merely Base64URL-decode the payload and trust it.
3. `iss` matches the trusted AS; `aud` genuinely identifies this Resource Server.
4. `exp`, `nbf`, and timing constraints.
5. `scope` suffices for the endpoint, plus **per-object/tenant permissions** and business rules.
6. DPoP/mTLS proof/binding if sender-constrained, along with status/revocation if required by policy.

If A1 had `orders:read orders:cancel` while A2 after refresh has only `orders:read`, the order-cancellation endpoint **must deny access**. An old app session flag `canCancel=true` does not grant A2 missing scopes.

### 15.2. Opaque access tokens

A Resource Server can use **OAuth 2.0 Token Introspection (RFC 7662)** to verify A2:

~~~json
{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "client_id": "shop-bff",
  "scope": "orders:read",
  "exp": 1893453600
}
~~~

Beyond `active`, fields vary by AS and contract. `active=true` **does not authorize every API**: audience/scope/permissions and required state must still be verified. The introspection endpoint must be trusted, accessed over TLS, and authenticate the Resource Server if required by the AS; introspection caches can delay revocation visibility.

### 15.3. A newer `iat` does not mean the user just signed in

A2 carries a fresh `iat`, yet may have been issued **without user interaction**. If payments, password changes, or sensitive operations require recent MFA, verify `auth_time`, `acr`/`amr` per profile, session assurance, or trigger **re-authentication/step-up**. Never treat "`iat` within the last five minutes" as proof of recent user authentication.

### 15.4. Subject and tenant permissions may have changed

A refresh token usually ties back to a subject's original grant, yet the user might since have been demoted in a tenant. The AS may narrow scopes or deny refresh; the RS should also verify current membership/ownership **at request time** based on risk. Never treat claims from an older JWT as a permanent contract.

## 16. Grant revocation, logout, and detecting token compromise

### 16.1. Distinct states and actions

| Action | Primary effect | Limitation |
|---|---|---|
| **Revoke refresh token/grant at AS** | Blocks obtaining new access tokens under that grant. | Does not automatically invalidate already-issued JWT access tokens at offline RSes. |
| **Revoke opaque access token** | AS/RS lookup/introspection can report `inactive`. | Introspection caches may introduce lag. |
| **JWT denylist or token version** | RS can reject unexpired JWTs via state checks. | Requires state coordination and cache/revocation policy. |
| **Wait for access token expiry** | Bounds maximum residual window of use. | No immediate protection while the access token remains valid. |
| **Browser/BFF logout** | Ends application session, clears browser cookie. | Does not automatically revoke the AS refresh grant or OP session. |
| **OIDC/SSO logout** | Terminates sessions covered by the logout profile. | Does not mean every previously issued access token is instantly invalid. |

**RFC 7009** defines the token revocation endpoint. The AS can revoke refresh/access tokens or linked tokens in the grant per spec and policy; never assume a revocation call instantly alerts every RS validating JWTs locally offline.

### 16.2. When an already-spent R1 is re-presented

A safe response playbook:

1. Reject R1 and inspect the token family state.
2. Apply reuse policy: typically revoke the active refresh token in the same family to block both attacker and client until re-authorization.
3. Never accept R1 again or issue R3 simply to preserve UX unless the provider explicitly defines safe retry semantics.
4. Record permitted audit metadata such as issuer/client/grant reference, error code, timestamp, and trace ID; **never log raw tokens**.
5. Investigate both possibilities: token theft **or** client concurrency/lost-response bug. A reuse signal alone does not immediately identify the culprit.
6. Assess unexpired access tokens and sensitive access, deciding whether denylists/state checks or forced re-authentication are warranted.

### 16.3. Consent withdrawal or loss of tenant access

The Resource Owner can revoke client consent; an organization can remove a user from a tenant. The AS must block issuing new tokens under unauthorized grants; the RS may need to verify current rights when immediate access cut-off is required.

**The Refresh Token Grant does not "freeze" permissions forever.** A design that caches initial login scopes/roles indefinitely without revalidation creates stale authorization, especially with long-lived JWT access tokens.

### 16.4. When only an access token leaks

If access token A2 leaks into logs, revoking the refresh token stops A3 from being minted but **does not guarantee A2 is immediately rejected**. Respond using RS/AS revocation/state capabilities; do not automatically rotate the AS's JWT signing key solely because one bearer token leaked while the private key remains secure.

## 17. Java/Spring Security: managing authorized clients

In Java/Spring applications, use **`OAuth2AuthorizedClientManager`** and an appropriate authorized-client store instead of manually posting to the token endpoint per request and hand-handling every OAuth error.

Example **Spring Security OAuth2 Client** configuration for a service running outside an `HttpServletRequest` context, assuming a client registration and `OAuth2AuthorizedClientService` exist:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;

@Configuration
public class OAuthClientRefreshConfiguration {

    @Bean
    OAuth2AuthorizedClientManager authorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClients) {

        var manager = new AuthorizedClientServiceOAuth2AuthorizedClientManager(
            registrations, authorizedClients
        );

        OAuth2AuthorizedClientProvider provider =
            OAuth2AuthorizedClientProviderBuilder.builder()
                .refreshToken()
                .build();

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
~~~

This is a **sample configuration**, not a complete application. `.refreshToken()` only refreshes an existing authorized client that already holds a matching refresh token; it **does not create an initial user grant**, log in users, or guarantee a refresh token was issued. Web apps handling `HttpServletRequest` normally require a request-context manager/repository.

**Critically:** using a library does not mean refresh token rotation is automatically synchronized **across multiple processes/instances**. Audit the `OAuth2AuthorizedClientService` implementation, persistence mechanism, concurrency/lost-update handling, failure handler, token endpoint authentication, timeouts/retries, and atomic storage of R2. Never assume this single bean solves reuse detection.

### 17.1. Scope policy checks at the AS in Java

Example of narrowing or rejecting scope expansion. This is only a **pure policy function**, not a full AS replacement:

~~~java
import java.util.Set;

public final class RefreshScopePolicy {
    private RefreshScopePolicy() {}

    public static Set<String> chooseScopes(
            Set<String> originalGrantScopes,
            Set<String> currentlyAllowedScopes,
            Set<String> requestedScopesOrNull) {

        Set<String> requested = requestedScopesOrNull == null
            ? originalGrantScopes
            : requestedScopesOrNull;

        if (!originalGrantScopes.containsAll(requested)) {
            throw new IllegalArgumentException("invalid_scope");
        }
        if (!currentlyAllowedScopes.containsAll(requested)) {
            throw new IllegalArgumentException("scope_not_permitted");
        }
        return Set.copyOf(requested);
    }
}
~~~

This function illustrates a **reject-rather-than-silently-reduce policy**. In real OAuth, exact error codes, timing, and scope handling depend on the grant/profile; `scope_not_permitted` here is an internal code, **not a standard OAuth error code**. The AS must independently validate client, resource/audience, grant, principal, sender binding, rotation, and TTL.

If **downscoping** is desired, design how effective `scope` is returned, enforce non-escalation, and follow OIDC/AS policy—never blindly intersecting arbitrary user and client sets.

### 17.2. Client-cached tokens cannot override AS decisions

Even if a BFF stored `grantedScopes` and `audience`, on refresh it must use the actual AS response to update the access token and effective permissions. Never alter A1's claims, extend `exp`, or sign a new bearer token with an unauthorized key.

## 18. Observability and protecting secrets in telemetry

Refresh tokens can leak via HTTP client wire logging, `exception.message`, `/token` request/response bodies, OpenTelemetry spans, or APM tools. If R1 leaks, an attacker can present it before the user receives R2.

### 18.1. Log event codes, not credentials

Example safe audit record:

~~~json
{
  "event": "oauth_refresh_failed",
  "issuer": "https://login.example.com",
  "client_id": "shop-bff",
  "grant_ref": "grant-81f",
  "result": "invalid_grant",
  "reason_category": "credential_rejected",
  "route": "POST /oauth2/token",
  "trace_id": "b7d9f1225a6e4c7ab30d2189444b5f60"
}
~~~

Log `grant_ref` only if it is an internal reference **approved for audit logs**, not a raw token or session ID; it can still correlate users and requires RBAC/retention controls. **Never** log `refresh_token`, `access_token`, client secrets, raw `Authorization` headers, token endpoint bodies, DPoP proofs, or sensitive JWT payloads.

### 18.2. Metrics and alerting

~~~text
oauth_refresh_total{result=success|invalid_grant|invalid_client|error}
oauth_refresh_duration_seconds
oauth_refresh_rotation_total
oauth_refresh_reuse_detected_total
oauth_refresh_family_revoked_total
oauth_refresh_store_conflict_total
oauth_refresh_timeout_total
oauth_refresh_client_retry_total
~~~

These are illustrative metric names. Never use `refresh_token`, `access_token`, session cookies, emails, raw subjects, or token family IDs as labels due to data leakage and high cardinality.

Monitor spikes in reuse events, duplicate refresh requests after deployments, `invalid_grant` concentrated on one instance, CAS conflicts, and mass re-logins. Signals need operational context without exposing tokens in traces.

### 18.3. Protect every copy

Audit stores/Redis/JDBC, gateways, HTTP client loggers, trace collectors, SaaS APMs, alerting systems, and backups all require least-privilege access, encryption/TLS, bounded retention, and secret scrubbing. If a real refresh token appears in any sink, treat it as **credential exposure**: stop further leakage, revoke affected grants/families, investigate access, purge copies, and add canary tests.

## 19. Common design flaws

| Flaw | Impact | Remediation |
|---|---|---|
| Treating refresh tokens as long-lived access tokens | API receives wrong credential, wider exposure | Send refresh tokens only to the AS token endpoint. |
| Extending `exp` of an old JWT client-side | Invalid signature / unauthorized issuance | AS issues new tokens; RS verifies independently. |
| AS only checks if R1 exists in DB | Tokens issued to wrong client/grant/sender | Enforce client binding, grant status, sender proof if used. |
| Copying `scope`/`resource` straight from request | Scope or audience escalation | Check original grant and current policy. |
| Public client holds refresh token without rotation/sender constraint | Theft is hard to detect or limit | Follow OAuth Security BCP: rotation or sender binding. |
| Client fails to persist R2 after rotation | Reuses R1, triggering reuse/revocation | Atomic persistence and proper failure handling. |
| Multiple BFF instances refresh the same R1 | `invalid_grant` and spurious logouts | Single-flight/CAS per grant. |
| Non-atomic AS rotation | Family branches under race conditions | Transactions/locks/versions and reuse policy. |
| Infinite retries after timeout | Resubmits an already-spent token | Provider-defined retry semantics or re-authorization. |
| Equating refresh with re-authentication | Skips MFA freshness checks | Check `auth_time`/step-up; never substitute `iat`. |
| Reading JWT claims without verifying | Attacker can forge subject/audience/scope | Verify signature, issuer, token type, `aud`, and expiry. |
| Old JWT access token stays valid after revocation | Resource Server permits stale access | Short TTLs or state/denylist/introspection per risk. |
| Logging raw tokens in logs/traces | Credential replay from telemetry | Never collect tokens; redact at the source. |
| Assuming browser session implies active grant | Operates on expired authorization state | Separate session, refresh grant, and OP session. |
| Accepting ID token as access token after refresh | Token confusion | Separate OIDC Client vs. Resource Server validation. |

## 20. Practice exercises and testing

### 20.1. Three-token scenario

~~~text
Initial state:
  client = shop-bff
  subject = user-742
  audience = orders-api
  granted scopes = orders:read
  access A1 expires in 10 minutes
  refresh R1 active

Refresh #1:
  shop-bff sends R1
  AS issues A2 and R2
  R1 is marked SPENT

Refresh #2:
  shop-bff must use R2
  AS may issue A3 and R3
~~~

Questions and suggested answers:

1. **When A1 expires, must the user log in again?** No, provided the grant/refresh/session and policy permit refreshing.
2. **May the BFF send R2 to the Orders API?** No; only access tokens issued for the Orders API may be sent there.
3. **A request still sends R1 after R2 was issued?** The AS may treat this as reuse; handle the family/re-login per policy.
4. **Can R2 request `payments:refund`?** No, if that scope/resource is outside the grant and policy.
5. **A2 has a fresh `iat`; does that mean the user just completed MFA?** No; refreshing does not prove fresh authentication.
6. **If R2 is revoked, can A2 still work?** Possibly until `exp` if the RS verifies JWTs purely locally without extra state/revocation checks.

### 20.2. Negative test matrix

| Scenario | Expected outcome |
|---|---|
| Missing `grant_type` or not `refresh_token` | AS rejects per OAuth request validation. |
| Missing `refresh_token` | AS rejects with `invalid_request` or appropriate error. |
| Non-existent random refresh token string | No access token issued; `invalid_grant`. |
| Expired or revoked R1 | `invalid_grant`, no token issued. |
| Confidential client wrong client authentication | `invalid_client` or matching error; no auth downgrade. |
| Client B presents Client A's R1 | AS rejects, issues nothing to B. |
| Public client alters the grant's `client_id` | AS checks binding and rejects. |
| Sender-bound R1 missing DPoP proof/mTLS binding | AS rejects without skipping proof check. |
| R1 rotated to R2, then R1 reappears | Reuse detection/family policy triggers. |
| Two concurrent refresh requests use R1 | Only one valid transition at AS; client uses single-flight. |
| AS response contains R2, but token store write fails | Do not infinitely retry R1; handle re-authorization/failure. |
| Request `scope=orders:read payments:refund` outside grant | Do not grant new scope; reject or apply policy. |
| Request `resource=payments-api` outside grant | Do not issue Payments token; `invalid_target`/profile error. |
| Consent/grant withdrawn | AS issues no new access token. |
| Client disabled | AS halts refresh per policy. |
| User removed from tenant membership | AS/RS enforce updated rights per policy; never retain admin rights. |
| Access JWT A2 validly signed but wrong `aud` | Resource Server rejects. |
| Opaque A2 `active=true` but lacks scope | Resource Server rejects scope-protected endpoint. |
| OIDC refresh response has ID token with different `sub` from grant | OIDC Client rejects per OIDC validation. |
| Browser logout while AS grant remains active | Verify designed revoke/cleanup behavior; never assume automatic. |
| Canary refresh token injected into exception message | Log/trace tests fail if token appears. |
| Token endpoint times out after rotation | Never replay credential blindly; handle per provider semantics. |

### 20.3. Concurrency test for token families

~~~text
test "one token per rotation":
    createFamily(R1 active)
    runRefreshInParallel(R1, R1)

    assert one transition is committed from R1 to successor
    assert no two independent active successors exist
    assert second request follows defined reuse/error policy

test "BFF refresh single-flight":
    createGrantedSessionWithExpiringAccess(R1)
    invokeBffFromTwoNodesConcurrently()

    assert at most one refresh attempt consumes R1
    assert both callers eventually use saved access A2 if successful
    assert saved refresh state references R2, not R1

test "scope and audience cannot expand":
    issueGrant(client=shop-bff, scopes={orders:read},
               resources={orders-api})
    refresh(scope={payments:refund}, resource=payments-api)

    assert no token with payments audience or refund scope was issued
~~~

This is test pseudocode. Use mock ASes/stores or integration tests with a controllable clock; never use production refresh tokens and never rely solely on `Thread.sleep` to prove expiry behavior.

### 20.4. Incident analysis exercise

A new deployment causes 40% of BFF users to be logged out whenever the dashboard fires six parallel requests; logs show a spike in `invalid_grant` with no other signs of compromise.

Analyze:

- How many BFF instances read the same refresh token before locking?
- Does the AS have rotation and family revocation on reuse enabled?
- Does the token store use versioning/CAS, or is it vulnerable to last-write-wins?
- Is request timeout/retry middleware automatically resending R1?
- Do all instances share a common token store?
- Can single-flight/atomic writes eliminate false positives without disabling reuse detection?
- If an AS response is lost after rotation, is the failure/re-login policy clear?

**Never "fix" the incident by disabling refresh token reuse detection or setting infinite refresh token lifetimes.** Fix the race and retry semantics at the root.

## 21. Implementation checklist

- [ ] Understand that the Refresh Token Grant only issues **new access tokens at the AS**, without re-authenticating the user.
- [ ] Refresh tokens are sent solely to the token endpoint over HTTPS, never to Resource Servers.
- [ ] Clients accurately distinguish public vs. confidential types and enforce client authentication/binding.
- [ ] AS validates refresh credential, client/grant binding, revocation/expiry, scope, resource, and policy before issuance.
- [ ] Scopes on refresh never expand beyond the original grant; audience/resource obeys grant and client policy.
- [ ] Public clients enforce rotation or sender-constrained refresh tokens per the OAuth Security BCP.
- [ ] With rotation, the AS allows only a single atomic family transition and enforces reuse detection/response policy.
- [ ] Clients persist the new refresh token after rotation and never reuse the old one.
- [ ] Multi-instance BFFs implement single-flight/locks/CAS and handle lost responses/timeouts gracefully.
- [ ] Never infinitely retry `invalid_grant` or ambiguous-outcome timeouts.
- [ ] New access tokens are verified for `iss`, `aud`, `exp`, token purpose, `scope`, and record permissions at the RS.
- [ ] A fresh token's `iat` is never treated as `auth_time` or recent MFA.
- [ ] Absolute/idle expiration policies exist for refresh grants alongside account/client/consent status checks.
- [ ] Browser/BFF logout, OP sessions, and AS grant/access token revocation are handled separately.
- [ ] Refresh tokens/client secrets never appear in logs, traces, exceptions, URLs, or BFF browser JSON responses.
- [ ] Token stores enforce TLS, encryption/ACLs, backup protection, versioning, and secret management.
- [ ] OIDC ID tokens (if returned on refresh) are verified by the client per OIDC and never forwarded to APIs.
- [ ] Negative tests cover wrong client, replay, races, scope escalation, audience substitution, lost responses, revocation, and token theft.
- [ ] When grant verification cannot be completed, the system **fails closed**.

**Key takeaways:** The **Refresh Token Grant** lets a client obtain fresh access tokens without forcing the user to sign in every time an access token expires. A refresh token is a **high-value credential**, bound to a **client/grant**, used solely at the **Authorization Server token endpoint**, and must be protected and typically **rotated or sender-bound** per policy. New tokens must never expand scopes/audiences illegitimately; Resource Servers still verify access tokens and per-resource permissions. Handling concurrency, revocation, timeouts, and replay is an integral part of security design, not an optional implementation detail.

### Standard references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Section 6 Refreshing an Access Token, client authentication, scope, token response, and `invalid_grant`.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting refresh tokens, public clients, rotation/sender binding, grants, and replay prevention.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sending access tokens to Resource Servers and risks of token theft.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens at the Authorization Server.
- **RFC 7662 — OAuth 2.0 Token Introspection:** RS verification of opaque access tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** requesting specific resources and restricting audiences.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access tokens, `client_id`, `aud`, `scope`, and Resource Server validation.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `exp`, `iat`, `jti`.
- **RFC 8725 — JSON Web Token Best Current Practices:** audience/issuer validation, token confusion, and algorithms.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting authorization codes, distinct from refresh token proof.
- **RFC 8693 — OAuth 2.0 Token Exchange:** issuing tokens for different audiences/actors when authorized by the AS.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession and token binding.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client authentication and sender constraints.
- **OpenID Connect Core 1.0:** offline access, ID token validation, and refresh token flows.
- **OWASP OAuth 2.0 Cheat Sheet / Session Management Cheat Sheet:** protecting client credentials, browser sessions, token storage, and revocation.
- **Spring Security Reference — OAuth2 Client:** `OAuth2AuthorizedClientManager`, refresh-token providers, and authorized-client storage.
