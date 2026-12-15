# Refresh Token Revocation

## 1. Opening Scenario: User Clicks "Log Out," Yet Tokens Remain Valid?

An employee signs into an order management application using **OpenID Connect (OIDC) Authorization Code + PKCE**. After authenticating, the application receives:

- **Access token (AT)** used to call the Orders API, valid for 10 minutes.
- **Refresh token (RT)** used at the authorization server (AS) to request new access tokens when the AT expires, which may live longer.

A week later, the employee realizes their laptop is lost. They open the device management page on their phone and click **"Revoke access for lost laptop."** If the system only deletes the RT from the active browser's memory **without notifying the AS**, anyone holding a copy of the RT on the lost laptop can continue requesting new ATs.

Conversely, if the AS blocks only an old RT while the client has already performed **refresh token rotation** to a newer RT, revoking a stale, inactive token may **fail** to cut off the active RT chain. And even when the RT is revoked, a previously issued JWT AT may still be accepted by APIs until `exp` if the RS only verifies signatures offline.

Therefore, "revoking a refresh token" is not as simple as deleting a database row. You must determine:

1. **Which token** is being requested for revocation?
2. **Which client/session/grant** owns the token?
3. Is the **revocation scope** a single RT, an RT family, an authorization grant, one device, or all devices?
4. Are **previously issued access tokens** invalidated immediately, and by what mechanism?
5. When a client refreshes **concurrently** with revocation, what outcome is guaranteed?
6. How do you avoid leaking RTs, token status, or account details through endpoints/logs?

> **Core Principle:** A refresh token is a sensitive credential capable of extending access. RT revocation must occur at the **authorization server**, bound to the proper **client/grant/family**, preventing issuance of successor RTs after revocation, and having an explicit contract for effects on access tokens. Deleting tokens on the client is necessary, yet **does not replace server-side revocation**.

The lesson **"Refresh Token Revocation"** belongs to the **Revocation** chapter of module `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`. Its content connects trust models and security token lifecycles, JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, claims, scopes, audiences, storage, revocation, and defense against token theft/replay.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Explain how **refresh token revocation** differs from **refresh token expiration**, **rotation**, and **token reuse detection**.
2. Construct a revocation request under **RFC 7009** using form-encoded HTTP POST, `token`, and `token_type_hint`.
3. Properly authenticate the OAuth client calling the revocation endpoint, preventing client A from revoking/probing client B's tokens.
4. Understand why both successful revocations and unknown tokens can return **HTTP 200** to prevent a token status oracle.
5. Design revocation scopes by **session/device, token family, authorization grant, and full account** without blindly wiping unrelated permissions.
6. Analyze the relationship between a **revoked RT**, already-issued ATs, offline JWT validation, introspection, and resource server caching.
7. Safely handle **races** across refresh, revocation, rotation, multiple nodes, and retries.
8. Distinguish token theft, refresh-token reuse, client authentication, sender-constrained RTs, and session termination.
9. Design secure client-side deletion, logout, remote device revocation, incident revocation, and safe retries.
10. Write a Java 17 example illustrating a revocation client and build a test matrix for the token lifecycle.

## 3. Master Four Terms Before Going Deeper

| Term | Action or Condition | Primary Consequence |
| --- | --- | --- |
| **Expiration** | RT expires naturally due to absolute lifetime/inactivity/policy | AS rejects refreshes after expiration |
| **Revocation** | An authorized party asks the AS to invalidate the RT/grant, or AS revokes per policy | RT cannot be used to obtain new tokens |
| **Refresh token rotation** | After a successful refresh, the current RT is replaced by a successor RT; the old RT is consumed | Reduces long-term usability of a leaked RT; provides a reuse signal |
| **Reuse detection** | A consumed RT is presented again under the AS rotation mechanism | May indicate token leak or race; AS responds by revoking the family per policy |

These concepts can occur sequentially or concurrently:

```text
RT0 issued
  -> client refreshes successfully: RT0 CONSUMED, RT1 ACTIVE
  -> user clicks logout: RT1 REVOKED, family REVOKED
  -> attacker tries RT0: rejected; reuse recorded per policy
  -> attacker tries RT1: rejected because family is revoked
```

**Do not say "RT0 consumed means the entire grant was revoked"**: during normal rotation, RT0 is no longer usable, yet RT1 remains active.

### 3.1. Access Tokens and Refresh Tokens Differ in Where They Are Used

| Token | Typical Recipient | Purpose | After RT Revocation |
| --- | --- | --- | --- |
| **Access token** | Resource server with matching audience | Access APIs per scope and permissions | May require a separate mechanism to invalidate issued ATs |
| **Refresh token** | AS token endpoint | Exchange for a new AT (and new RT if rotating) | Must be rejected on refresh |
| **OIDC ID token** | Relying Party/OIDC client | Confirm login event | Does not become an AT or an RT revocation mechanism |
| **Authorization code** | AS token endpoint | Exchange code + PKCE verifier for tokens | Not used as an RT |

An RT must be treated as a **credential capable of re-issuing access**, often more sensitive than a short-lived access token. **Never send RTs to resource servers** and never place RTs in URLs/query strings.

## 4. Overview Diagram: Where Revocation Fits in OAuth 2.0

```mermaid
sequenceDiagram
    actor U as User
    participant C as OAuth Client / BFF
    participant AS as Authorization Server
    participant RS as Orders API

    U->>C: Log in / authorize
    C->>AS: Authorization Code + PKCE
    AS-->>C: Access token AT0, Refresh token RT0
    C->>RS: API request with AT0
    RS-->>C: Data if AT0 valid
    Note over C,AS: Later, AT0 nears expiration
    C->>AS: POST /token with RT0
    AS->>AS: Check client, grant, RT, rotation
    AS-->>C: AT1 + RT1; RT0 consumed

    U->>C: Log out / revoke device
    C->>AS: POST /revoke with RT1 + client authentication as required
    AS->>AS: Mark token family/grant revoked per policy
    AS-->>C: HTTP 200, without disclosing token status
    C->>C: Delete local RT/AT and session

    C->>AS: POST /token with RT1 (if presented again)
    AS-->>C: OAuth error, typically invalid_grant
    Note over C,RS: Old AT1 may still be unexpired if RS does not check revocation state
```

**Boundaries:**

- **Client → AS revocation endpoint**: request to stop permission to obtain new tokens.
- **Client → AS token endpoint**: request new tokens; AS must reject revoked/consumed RTs.
- **Client → RS**: present AT; RS verifies issuer/audience/scope/expiration and status if policy requires.
- **User session at client**: clears application session; does not automatically mean the RT/grant was revoked.

## 5. When Should a Refresh Token Be Revoked?

Common triggers:

1. **User logs out of a device** and the app wants to stop that device from acquiring new ATs.
2. **User selects "log out all devices"** or an administrator performs broad session revocation.
3. **RT theft/replay is detected** via refresh-token reuse detection.
4. **Device is lost, sold, or shared without authorization**.
5. **OAuth client is no longer permitted** to access resources, suspended, or has credentials revoked.
6. **User withdraws consent or removes third-party app connection**.
7. **Security policy change**, such as employee departure, account lock, or elevated risk score.
8. **Grant/tenant disconnected**, or app permissions are reduced and AS requires re-authorization.
9. **Absolute/inactivity expiration** per policy, causing the AS to stop issuing new tokens.
10. **Detected compromise of client secret/private key or token store**.

Not every event should wipe **every RT belonging to the user**. For example, logging out a living room TV should not by default kill a work laptop's session unless the action is explicitly designed as a global logout.

### 5.1. Revocation Based on "User Intent"

A UI option layout:

```text
[Log out this device]
  -> Revoke the session/token family for the current device only.

[Disconnect partner app]
  -> Revoke the corresponding authorization grant/client integration.

[Log out all devices]
  -> Revoke all sessions/grants scoped to the user per policy.
```

The AS needs trusted **session/grant/device identifiers** to map actions to the right token families. Never trust a browser query parameter like `user_id=someone_else` to revoke an arbitrary account.

## 6. RFC 7009: Token Revocation Endpoint

**RFC 7009 — OAuth 2.0 Token Revocation** defines an endpoint allowing a client to notify the authorization server that a token is no longer needed.

### 6.1. Key Standard Rules

Under RFC 7009:

- The AS **MUST support revocation of refresh tokens**.
- The AS **SHOULD support revocation of access tokens**.
- Clients send requests via **HTTP POST** with `Content-Type: application/x-www-form-urlencoded`.
- `token` is a **required** parameter.
- `token_type_hint` is an **optional** parameter; it helps the AS optimize lookup, not determine validity.
- Clients send authentication credentials if required by the AS/profile, per registration.
- For valid requests, the AS returns **HTTP 200** even if the token is already invalid or does not exist, avoiding token status disclosure.
- The AS may invalidate related tokens/the authorization grant per policy.

**Never treat an HTTP 200 response as proof that the submitted token ever existed or that exactly one record was deleted.**

### 6.2. The Revocation Endpoint Is Not the Introspection Endpoint

| Endpoint | What Is It Used For? | Expected Response |
| --- | --- | --- |
| **`/revoke`** | Request token invalidation | Usually HTTP 200, empty body; avoids status oracle |
| **`/introspect`** | Authorized RS asks whether token is still active | JSON `{"active":true/false}` |
| **`/token`** | Client uses RT or another grant to obtain tokens | Token response or OAuth error |
| **`/authorize`** | Browser sends user to login/consent | Authorization response |

A client should not **introspect** an RT to "check if it's revoked yet" unless authorized and permitted by profile. Revocation's purpose is **requesting invalidation**, not querying status of a secret token.

### 6.3. Obtaining a Trusted Endpoint

An AS may publish `revocation_endpoint` via OAuth 2.0 Authorization Server Metadata (RFC 8414) or static configuration:

```json
{
  "issuer": "https://auth.example.com",
  "token_endpoint": "https://auth.example.com/token",
  "revocation_endpoint": "https://auth.example.com/revoke",
  "revocation_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt"
  ]
}
```

This is illustrative metadata; not every AS supports both methods. Clients must use **URLs from trusted issuer configuration/metadata**, never extracting a revocation URL from a raw token or an arbitrary caller-supplied parameter.

## 7. Protocol-Compliant Refresh Token Revocation Request

Example confidential web/BFF client with `client_id=orders-bff`:

```http
POST /revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64_of_form_encoded_client_id_colon_secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<refresh_token_value>&token_type_hint=refresh_token
```

Explanation:

- `token`: the **raw RT** the client wants the AS to revoke; required.
- `token_type_hint=refresh_token`: strictly a **token type hint**, optional.
- `Authorization: Basic ...`: the **client's credential** so the AS identifies and authenticates the caller—**distinct** from the RT in the form body.
- HTTPS/TLS: protects both the RT and the client credentials.
- Body: HTTP form-encoded; do not arbitrarily switch to JSON unless the AS explicitly documents such an extension.

### 7.1. Parameters That Have No Place in a Revocation Request

Standard RFC 7009 revocation does not ask for:

```text
grant_type=refresh_token
scope=orders:read
redirect_uri=...
code_verifier=...
client_assertion=... (unless used as client authentication per profile)
```

`grant_type=refresh_token` belongs to a **token request to refresh**, not a revocation request. `code_verifier` is for PKCE during Authorization Code exchange; it is not proof for token revocation.

### 7.2. Proper Form Encoding

If the RT contains special characters:

```text
raw RT example: a+b/c=d
encoded token parameter: a%2Bb%2Fc%3Dd
```

Use your HTTP library's form encoder. Never concatenate raw tokens with `&` or `=` manually, which causes misparsing at the AS. **Never put tokens in query strings**, as URLs are far more easily logged/cached/captured in traces.

### 7.3. Do Not Route RTs Through Resource Servers

Wrong:

```http
POST /logout HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <refresh_token>
```

Typically right architecture:

- The Client/BFF sends the RT **to the AS revocation endpoint**, protected per registration.
- Resource servers accept **access tokens only**, never accepting RTs as bearer ATs.
- An application backend may expose its own logout endpoint to clear the session cookie and **delegate** revoking the RT at the AS in a BFF design, without exposing the raw RT to the browser.

## 8. Client Authentication and Authority to Revoke Tokens

**Merely knowing a token string does not inherently grant any OAuth client permission to revoke another client's token.** The AS must authenticate the caller and verify token binding per standards/profiles.

### 8.1. Confidential Client

A backend/BFF can authenticate at `/revoke` using:

| Method | Proof | Notes |
| --- | --- | --- |
| `client_secret_basic` | Registered shared secret | Protect secret, TLS, never log Basic header |
| `private_key_jwt` | Client assertion JWT signed by registered key | Verify `iss`, `sub`, `aud`, `exp`, signature, and replay per profile |
| mTLS client authentication | Client certificate/private key | Bind properly to client registration and PKI |
| Other AS-published methods | Per AS profile | Do not try all methods arbitrarily when one fails |

RFC 6749 §2.3.1 requires **form-encoding** `client_id` and `client_secret` individually before joining with `:` and Base64-encoding for HTTP Basic. **Base64 is not secret encryption**.

### 8.2. Public Client

SPAs, native apps, and many TV apps cannot treat a client secret packaged in code/binaries as a trustworthy secret.

An AS may allow public clients to call the revocation endpoint without a fixed secret, yet must enforce **client binding, token/grant policies, and controls** per registration. A public client sending `client_id` **does not prove** the caller is the original instance.

Do not solve this by distributing a production client secret to all browsers to call `/revoke`.

### 8.3. Prevent Client A from Checking or Revoking Client B's Tokens

Example:

```text
Client A = orders-web
Client B = partner-dashboard

RT_B belongs to Client B's grant.
Client A sends RT_B to /revoke.
```

The AS must enforce permissions and **prevent A from interfering with B's grant against policy**. When a token is unknown to the caller or non-existent, responses can be designed to avoid disclosing token existence, and must never reveal `sub`, owner, client B, or grant permissions.

An endpoint returning:

```text
"Token belongs to client partner-dashboard, subject alice@example.com"
```

to Client A is a **token-oracle/privacy bug**.

### 8.4. User/Admin Revocation Differs from OAuth Client Revocation

When a user clicks **"revoke all sessions"** on an account-security page, the AS typically acts via an **authenticated end-user/admin session** and server-side permissions, without requiring the user to supply every device's raw RT.

This is a **grant/session management** function that can be implemented internally; RFC 7009 is the standard protocol for an **OAuth client presenting a token to request revocation**. Do not conflate the two interfaces into the same authorization model.

## 9. RFC 7009 Response: 200 Does Not Mean "Token Once Existed"

For a validly processed revocation request, the AS typically returns:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Length: 0
```

Even when:

- The RT was previously revoked.
- The RT has expired.
- The token does not exist or is fabricated.
- The RT was already consumed via rotation.
- `token_type_hint` did not help the AS find the token and the AS applied its search policy.

**Meaning of HTTP 200:** The revocation request was processed by the AS under its security contract—**not confirmation that an active token was found/revoked**.

### 9.1. Why Return 200 for Non-Existent Tokens?

If the AS returned:

```text
200 => token is real
404 => token does not exist
```

an attacker could send batches of token guesses and use the endpoint to **probe token status**, inferring information about accounts/tokens/grants.

Idempotent, non-disclosing behavior curbs token enumeration. Still, the AS must **authenticate/rate-limit callers**, because a uniform 200 alone does not stop DoS.

### 9.2. Valid Revocation Endpoint Errors

| Situation | Typical Response | Interpretation |
| --- | --- | --- |
| Token exists and is revoked | HTTP 200 | Does not confirm existence |
| Token non-existent/already revoked | HTTP 200 | Idempotent, avoids oracle |
| Request missing `token` or bad form | `invalid_request` per OAuth handling | Malformed client request |
| Wrong client credentials | `invalid_client` or HTTP auth failure per method/profile | Not evidence the RT is inactive |
| AS does not support revoking that token type | `unsupported_token_type` (RFC 7009) | Client/profile mismatch |
| AS temporarily unavailable | HTTP 5xx/503 or network failure | **Cannot conclude revocation occurred** |
| Rate limited | HTTP 429 if implemented by AS | Retry per policy, do not spam |

The `unsupported_token_type` error is an extension error code defined by RFC 7009. However, an AS **MUST** support revoking refresh tokens per the standard, so RTs within the AS profile should not be rejected claiming "revocation does not support RTs."

### 9.3. How Should the Client Handle Outcomes?

- **HTTP 200**: transition to local logged-out/revoked state per user intent, clearing managed RTs and token caches; do not demand the AS prove the token was ever active.
- **HTTP 401 from client auth failure**: alert on configuration/credentials; do not treat AS revocation as complete.
- **HTTP 503/timeout**: AS-side revocation status is **unknown**; do not tell users "server-side revocation succeeded" without proof.
- For retries, remember the raw RT might be deleted locally prior to retry; a BFF design can place a secure outbox/revocation job with bounded credential retention, or handle the incident per risk policy.

**When a user logs out, the app should still clear the local session/RT** even if the AS is unreachable; yet be transparent that **server-side revocation has not been confirmed**, if that affects the security goal.

## 10. Revocation Scope: One Token or the Entire Authorization Grant?

An authorization grant can involve multiple tokens:

```text
Authorization grant G1
  Client: orders-web
  User:   user-123
  Scope:  orders:read
  Device/session: laptop-7

  Refresh-token family F1:
      RT0 -> RT1 -> RT2 (RT2 active)

  Issued access tokens:
      AT0 (may be expired)
      AT1 (possibly still active)
      AT2 (possibly still active)
```

When revoking RT2, AS implementations may have different policies:

1. **Only RT2**, ensuring no successor RT is issued afterward.
2. **All of family F1**, blocking RT0/RT1/RT2 and any descendants.
3. **Authorization grant G1**, covering the family and related tokens within grant scope.
4. **Issued ATs under G1**, if AS/RS support revocation state.
5. **All user/client sessions** if this is a user/admin-requested global revocation.

**Scope must be explicitly defined in design**, not inferred solely from a "logout" button label.

### 10.1. What Does RFC 7009 Say About Related Tokens?

RFC 7009 notes that revocation may affect **other tokens and the related authorization grant** depending on AS policy.

Specifically, when an RT is revoked **and the AS supports access-token revocation**, RFC 7009 states the AS **SHOULD** invalidate access tokens from the same authorization grant. However, how that reaches RSs and offline JWT architectures requires separate handling.

If the revoked token is an **access token**, the AS **MAY** revoke the corresponding refresh token. Do not assume revoking an AT always kills the RT, or vice versa immediately across all RSs.

### 10.2. Separating "One Device" and "All Devices"

Example:

```text
User 123:
  Laptop A: grant G_A, RT family F_A
  Phone B:  grant G_B, RT family F_B
  TV C:     grant G_C, RT family F_C
```

A "Log out Laptop A" request should terminate F_A/G_A per policy, **without by default** breaking F_B/F_C. Conversely, "Log out all devices" must locate/mark **all grants** scoped to that user/account and issuer.

**One `sub` may span multiple clients/tenants/issuers**; avoid mistakenly revoking someone else's grants just because user IDs/usernames look alike.

### 10.3. Revoking a Grant Does Not Always Mean Deleting All Data

Grant revocation and **personal data deletion** are two separate tasks. Revocation stops the ability to request new tokens, whereas the application must follow retention/privacy policies for data synced earlier.

## 11. Refresh Token Families When Using Rotation

Refresh token rotation is typically modeled as a **token family** consisting of successive RTs derived from the same session/grant.

```mermaid
flowchart LR
    RT0["RT0 ACTIVE"] --> REF0["Successful refresh"]
    REF0 --> USED0["RT0 CONSUMED"]
    REF0 --> RT1["RT1 ACTIVE"]
    RT1 --> REF1["Successful refresh"]
    REF1 --> USED1["RT1 CONSUMED"]
    REF1 --> RT2["RT2 ACTIVE"]
    RT2 --> REVOKE["User logout / AS revoke"]
    REVOKE --> FAMILY["Family REVOKED"]
    FAMILY --> BLOCK["RT0, RT1, RT2 and descendants rejected"]
```

The AS must maintain these invariants:

- Each RT belongs to the **exact family/grant/client context**.
- Each active family has **at most one current RT** in the typical linear rotation model.
- Consumed RTs cannot refresh again.
- When a family is revoked, **no successor RT can be validly issued**.
- Refreshes and revocations must be **atomically serialized** per family/grant, even across multiple AS nodes.
- Requesting revocation of device A must not inadvertently affect device B's family/grant.

### 11.1. Why Revoking Only the "Current Raw Token" May Fall Short

Suppose the AS updates only the single row matching RT1's digest:

```text
t0  Client holds RT1
t1  Token refresh transaction issues RT2, RT1 consumed
t2  Logout request arrives, still carrying RT1
t3  AS marks RT1 revoked
t4  RT2 stays active because revocation was not bound to the family
```

This is a form of **revocation bypass due to race or stale token reference**.

Solution: resolve the **family/grant** via any known RT, including consumed RTs within a retention window, and execute family revocation policy. If the AS cannot trace a family from old tokens, a separate authorized session/grant management mechanism is needed.

Never allow a client to send an arbitrary `family_id` and have the AS trust it as the family to revoke. Family/owner must be resolved by the AS from trusted records.

### 11.2. A Family Does Not Necessarily Equal an Account

If a user signs into 3 devices, each device has its own family. Reuse detection on F_A can revoke **F_A** without necessarily revoking F_B/F_C; reaction scope follows risk policy.

Conversely, a client secret leak on a backend shared by multiple users may require **revocation broader than a single family**.

## 12. Reuse Detection and Revocation When a Refresh Token Is Re-Presented

When an AS uses rotation, every valid refresh consumes the current RT. When a consumed RT is presented again, that signals **reuse**.

```mermaid
sequenceDiagram
    participant L as Legitimate Client
    participant A as Authorization Server
    participant X as Attacker
    L->>A: POST /token with RT0
    A->>A: RT0 CONSUMED, RT1 ACTIVE
    A-->>L: AT1 + RT1
    X->>A: POST /token with stolen RT0
    A->>A: Detect reuse of RT0
    A->>A: Revoke family per policy
    A-->>X: invalid_grant
    L->>A: Later POST /token with RT1
    A-->>L: invalid_grant, re-authorization required
```

### 12.1. Was the RT Stolen Before or After Client Refresh?

**Attacker uses it after client:**

- Client consumes RT0 first, receiving RT1.
- Attacker presents RT0 → AS detects reuse.
- AS can revoke the entire family to block attacker/client when it cannot tell who holds the real RT.

**Attacker uses it before client:**

- Attacker consumes RT0 first, receiving RT1.
- Client later presents RT0 → also reuse.
- The AS cannot determine **which party is the attacker** from ordering alone.

Thus, for serious reuse, revoking the family is the conservative reaction. The user may need to re-authenticate and the client environment investigated.

### 12.2. Rotation Differs from Proactive Revocation

- **Rotation** is the normal flow on successful refresh.
- **Reuse detection** is a signal potentially caused by token leakage or client concurrency/bad retries.
- **Revocation** is the outcome invalidating the token/family/grant per security decision.

Do not treat every network-retry error as definitive proof of an attacker. Still, do not arbitrarily widen a "grace window" letting a consumed RT keep issuing tokens, as that weakens abuse detection.

### 12.3. OAuth Security BCP and Public Clients

RFC 9700 (OAuth 2.0 Security Best Current Practice) requires refresh tokens issued to **public clients** to be protected from replay via **refresh token rotation or sender-constraining** as appropriate. If the AS chooses rotation, detecting reuse and revoking the token chain/family is central.

This is no excuse to skip protecting confidential clients; both public and confidential clients require secret storage, grant binding, scopes, TTLs, and monitoring.

## 13. State Machines for Refresh Tokens and Families

A design can separate **token state** and **family state**:

```text
Individual RT:
  ACTIVE
  CONSUMED        (used in rotation)
  REVOKED         (revoked per policy)
  EXPIRED         (past lifetime)

Family:
  ACTIVE
  REVOKED
  EXPIRED
  COMPROMISED     (may be a revocation reason or separate status)
```

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> CONSUMED: Refresh succeeds and successor issued
    ACTIVE --> REVOKED: User/admin/security revoke
    ACTIVE --> EXPIRED: Absolute/idle expiry
    CONSUMED --> REVOKED: Family revoke
    CONSUMED --> EXPIRED: Retention/expiry policy
    REVOKED --> [*]
    EXPIRED --> [*]
```

Independent family state:

```mermaid
stateDiagram-v2
    [*] --> FAMILY_ACTIVE
    FAMILY_ACTIVE --> FAMILY_REVOKED: Logout/revoke/reuse event
    FAMILY_ACTIVE --> FAMILY_EXPIRED: Deadline
    FAMILY_REVOKED --> [*]
    FAMILY_EXPIRED --> [*]
```

### 13.1. Invariants to Maintain

1. A **REVOKED** RT must never return to ACTIVE.
2. A **REVOKED** family must never issue a successor RT.
3. The token endpoint checks **both RT state and family/grant state**.
4. Revocation events must take effect for token issuance after the commit point per the consistency contract.
5. Never use an old `exp` inside a JWT RT to bypass the family's status record.
6. Token ownership/tenant/client binding must be verified prior to revoking a family.
7. Consumed token metadata must be retained long enough to detect reuse and resolve the family throughout the risk window.

## 14. Race Conditions: Refresh and Revocation Happening Simultaneously

Distributed systems commonly run multiple AS nodes, multiple workers, and multiple tabs. Two requests can overlap:

```text
Request A: POST /token with RT5 (refresh)
Request B: POST /revoke with RT5 (logout)
```

If processed non-atomically:

```text
A reads RT5 ACTIVE, family ACTIVE
B reads RT5 ACTIVE, family ACTIVE
B marks RT5 REVOKED, returns 200
A issues RT6 ACTIVE based on stale read
=> A new token appears AFTER revocation was confirmed
```

This is a severe **revocation race**.

### 14.1. Enforcing Effectiveness with Transactions/Locks/CAS

Designs may use:

- Database transactions with row locks on the **family/grant**.
- Compare-and-swap (CAS) with versioning.
- Atomic conditional updates and unique constraints on active successors.
- Per-family serialization at the service layer paired with durable DB coordination.

Pseudocode:

```text
function refresh(rt, client, senderProof):
    begin transaction
        family = lockFamily(findFamilyByDigest(rt))
        assert family.state == ACTIVE
        token  = loadTokenForUpdate(hash(rt))
        assert token.state == ACTIVE
        assert token.client == client
        assert senderBindingMatches(token, senderProof)
        assert notExpired(token, family)
        token.state = CONSUMED
        successor = generateNewHighEntropyRT()
        save successor ACTIVE, bound to same family/client/grant
        issue/update access-token metadata per policy
    commit
    return AT + successor

function revoke(rt, client):
    begin transaction
        token = lookupKnownTokenByDigest(rt)
        if token exists and authorizedForClient(token, client):
            family = lockFamily(token.familyId)
            family.state = REVOKED
            family.revokedAt = now()
            mark current refresh token revoked
            enqueue access-token invalidation event per policy
    commit
    return HTTP 200 without token-existence disclosure
```

If the refresh transaction locks first, it may issue RT6 and then the revocation transaction blocks the **family containing RT6**. If the revocation transaction commits first, the later refresh transaction must **observe the REVOKED family and reject**.

### 14.2. Commit Before Returning Success

Never do:

```text
return 200 /revoke
  -> enqueue async DB write
  -> if worker queue fails, RT stays active indefinitely
```

When the API returns success guaranteeing revocation, **changes to new-token-issuance decisions must be persisted/synchronized reliably first**. Propagating invalidation of old ATs to RSs can follow eventual consistency and a separate SLO.

### 14.3. Concurrent Tabs and Refresh Retries

Two tabs of an SPA/BFF both use RT5:

- Tab A refreshes successfully RT5→RT6.
- Tab B still holds RT5 and refreshes → AS detects reuse.
- AS may revoke the family even though both tabs belong to the legitimate user.

The client needs **single-flight refresh**, safe cross-tab/pod token state synchronization, and handling for lost token responses after commit. Never "fix" this by letting a consumed RT arbitrarily re-exchange for ATs/RTs.

When the user logs out, the client must **cancel pending refresh jobs**, clear caches, and ensure late responses from in-flight refreshes cannot resurrect the logged-out session.

## 15. Storage: Storing RTs for Revocation Without Exposing Raw Tokens

The AS typically issues **high-entropy opaque refresh tokens**:

```text
RT = CSPRNG 256-bit random -> Base64url, no padding
```

An opaque RT is a bearer secret; anyone obtaining the raw value can attempt to use it unless strong sender binding/client authentication exists.

### 15.1. Avoid Storing Raw Plaintext RTs Unnecessarily

A lookup model:

```text
raw RT (client only)
   -> digest = HMAC-SHA-256(server-side lookup secret, raw RT)
   -> database lookup digest
   -> token metadata + family_id + grant_id + status
```

The HMAC key must be protected/rotated per policy. A **sufficiently high-entropy random token** can also be hashed with a suitable cryptographic digest; using HMAC helps curb offline token correlation if the DB leaks without the key.

**Never use RT hashes to let callers introspect/revoke arbitrary tokens not owned by the client.** Digests are solely for storage/indexing; authorization requires separate checks.

### 15.2. Conceptual Schema

```sql
-- Illustrative schema; not tied to a specific DBMS.
CREATE TABLE authorization_grants (
    grant_id         VARCHAR(128) PRIMARY KEY,
    issuer_id        VARCHAR(255) NOT NULL,
    client_id        VARCHAR(128) NOT NULL,
    subject_id       VARCHAR(128),
    tenant_id        VARCHAR(128),
    state            VARCHAR(24) NOT NULL,
    created_at       TIMESTAMP NOT NULL,
    revoked_at       TIMESTAMP
);

CREATE TABLE refresh_token_families (
    family_id        VARCHAR(128) PRIMARY KEY,
    grant_id         VARCHAR(128) NOT NULL,
    device_session   VARCHAR(128),
    state            VARCHAR(24) NOT NULL,
    current_rt_id    VARCHAR(128),
    version          BIGINT NOT NULL,
    absolute_expires TIMESTAMP NOT NULL,
    idle_expires     TIMESTAMP,
    revoked_at       TIMESTAMP
);

CREATE TABLE refresh_tokens (
    rt_id            VARCHAR(128) PRIMARY KEY,
    family_id        VARCHAR(128) NOT NULL,
    token_digest     VARBINARY(32) NOT NULL UNIQUE,
    state            VARCHAR(24) NOT NULL,
    issued_at        TIMESTAMP NOT NULL,
    expires_at       TIMESTAMP NOT NULL,
    consumed_at      TIMESTAMP,
    revoked_at       TIMESTAMP
);
```

Foreign keys/indexes/constraints/retention/partitions and transactional guarantees must be completed per your DBMS. This is **not a copy-paste production schema**.

### 15.3. Why Retain Consumed Token Metadata?

If RT0 is wiped immediately when RT1 is issued, the AS struggles to detect:

- RT0 being re-presented by an attacker.
- Which family RT0 belongs to for revocation.
- The suspected token-leak window.
- Which client/issuer/tenant a reuse event ties to.

Store **digest + state + family ID** for an appropriate retention period without storing raw RTs. Do not keep all metadata forever if unnecessary: apply privacy/retention policies, TTLs, and threat modeling.

### 15.4. What About JWT Refresh Tokens?

An AS may choose JWT/signed refresh tokens, yet **a valid signature does not prove the RT has not been revoked/consumed**. To achieve rotation/reuse detection/immediate revocation, the AS still needs server-side state or an equivalent trusted mechanism.

Never merely do:

```text
if verifyJwtSignature(rt) && rt.exp > now:
    issueNewAccessToken()
```

while skipping RT family/grant state and client binding checks.

## 16. Absolute Lifetime, Inactivity, and Revocation

The AS should establish explicit policies:

- **Absolute expiration**: A family/grant cannot live past a maximum deadline.
- **Idle expiration**: If an RT goes unused for a set period, the family expires.
- **Client credentials compromise**: A revoked client can no longer refresh.
- **User logout/account disable**: Selected families are revoked immediately at the AS.
- **Rotation**: Successor RTs must not extend the family's **absolute lifetime** indefinitely if policy fixes it from initial issuance.
- **Grace/lost-response handling**: If the AS uses a mechanism to reduce false positives, prove it does not open a replay loophole.

Example:

```text
Family created: 2026-01-01 10:00Z
Absolute lifetime: 30 days
Idle timeout: 7 days
RT rotation: every refresh issues a new RT

2026-01-31 10:00Z:
  Family reaches absolute lifetime even if the last RT was issued 5 minutes prior.
```

**These durations are illustrative only**, not mandatory OAuth TTLs. A banking app may pick shorter TTLs, and a personal TV may differ from a hotel TV.

### 16.1. Expiration Does Not Eliminate Event-Driven Revocation Needs

If an RT has 20 days left on `expires_at` and a device was just lost, waiting for expiration is far too risky. Revocation cuts off access **before expiry**.

Conversely, merely because an RT expired does not mean the AS must store every record indefinitely; metadata retention and reuse prevention have their own SLOs.

## 17. What Happens to Already-Issued Access Tokens?

This is the most critical question after "RT was revoked successfully."

### 17.1. ATs Do Not Vanish from Clients

When the AS revokes RT1:

```text
RT1:
  Cannot obtain AT2 after revocation.

AT1 already issued:
  May still be accepted until exp, unless RS consults revocation state.
```

Clients usually clear AT1 locally at logout, yet an attacker holding a copy of AT1 can continue presenting it.

### 17.2. Offline-Verified JWT Access Tokens

If Orders API only verifies:

- JWT signature.
- `iss`, `aud`.
- `exp`, `nbf`.
- `scope`, resource policy.

it **does not automatically know** the AS revoked the RT/grant. The JWT still carries a valid signature and `exp`. Needed controls:

- Short AT TTL.
- `jti` denylist or grant/session version lookup.
- Introspection or a trusted revocation-status service.
- Reliable event-driven invalidation.
- Policy lookups for disabled users/clients.
- A combination tailored to risk/SLO.

### 17.3. Opaque ATs and Introspection

The RS can query the AS per **RFC 7662**:

```http
POST /introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <trusted_resource_server_auth>
Content-Type: application/x-www-form-urlencoded

token=<access_token>&token_type_hint=access_token
```

The AS returns:

```json
{"active":false}
```

if the AT has been invalidated per AS policy. Still, an **introspection cache** at the RS may hold `active:true` for some time; revocation targets must account for cache TTL, propagation delay, and regions.

### 17.4. Access Cut-Off Time Needs an SLO

Example organizational requirement:

```text
When user "Revoke this device" is confirmed:
  - the RT family must not issue new ATs after revocation commit;
  - already issued ATs must not be accepted by APIs beyond 60 seconds;
  - no local client session cookie remains on the logged-out device.
```

**60 seconds is illustrative only.** Designs need TTLs/caches/revocation propagation meeting the SLO. Never advertise "revoking RT immediately invalidates all API access" if RSs still accept offline JWT ATs until `exp`.

## 18. OIDC Logout Is Not Equivalent to RFC 7009 Revocation

**OIDC logout**, **clearing application sessions**, and **OAuth refresh-token revocation** are three distinct activities.

| Task | Target | What Is Not Guaranteed? |
| --- | --- | --- |
| Delete application session cookie | Browser ↔ application session | RTs stolen elsewhere may not be revoked |
| RP-initiated logout at OP | User's SSO session at OP per profile | Per-client/device RTs/grants may not all be revoked |
| Back-channel/front-channel logout | End-session notice between OP/RPs per profile | Does not by default invalidate all ATs at RSs |
| RFC 7009 revoke RT | RT/grant per AS policy | Old ATs at RSs may remain valid |
| Account security "revoke all devices" | Multiple grants/session families | Requires AS/OP and RPs enforcing policy, not just one RT |

### 18.1. Logout Should Coordinate Layers

A BFF can:

1. Block new requests on the current session.
2. Cancel or lock in-flight refresh operations.
3. Request the AS to revoke the RT/family per policy.
4. Delete local AT/RT, server-side session, and cookies.
5. Optionally redirect the browser to the OP logout endpoint per profile.
6. Write audit records without raw tokens.
7. If AS revocation is unconfirmed, retain state/remediation per risk policy.

When a user clicks "logout" in a public SPA client, never assume `localStorage.removeItem("refresh_token")` blocks an RT if an attacker copied it earlier.

## 19. Calling the Revocation Endpoint in Java 17

The example below illustrates a **confidential backend/BFF client** sending an RFC 7009 revocation request via Java's `java.net.http.HttpClient`, authenticating with `client_secret_basic`.

Assumptions:

- AS publishes/configures trusted `https://auth.example.com/revoke`.
- OAuth client is registered as `orders-bff` with `client_secret_basic`.
- The RT belongs to that client/grant and is stored server-side.
- The client wants to revoke the RT during a logout flow.
- This is an **educational example**, not a replacement for production OAuth client libraries/frameworks.

### 19.1. Code Sending the Revocation Request

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;

public final class RefreshTokenRevoker {

    private static final URI REVOCATION_ENDPOINT =
            URI.create("https://auth.example.com/revoke");

    private final HttpClient httpClient;

    public RefreshTokenRevoker() {
        this.httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                // Do not forward tokens and Basic credentials to other hosts.
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    private static String form(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    private static String clientSecretBasic(
            String clientId, String clientSecret) {
        // RFC 6749 §2.3.1: form-encode each component before Base64.
        String pair = form(clientId) + ":" + form(clientSecret);
        return "Basic " + Base64.getEncoder().encodeToString(
                pair.getBytes(StandardCharsets.UTF_8));
    }

    /**
     * Returns true when AS processed RFC 7009 request successfully (HTTP 200).
     * Does not confirm the token ever existed.
     */
    public boolean revoke(
            String refreshToken,
            String clientId,
            String clientSecret) throws Exception {

        if (refreshToken == null || refreshToken.isBlank()) {
            throw new IllegalArgumentException("Missing refresh token");
        }
        if (clientId == null || clientId.isBlank()
                || clientSecret == null || clientSecret.isBlank()) {
            throw new IllegalStateException("Client credential not configured");
        }

        String body = "token=" + form(refreshToken)
                + "&token_type_hint=refresh_token";

        HttpRequest request = HttpRequest.newBuilder(REVOCATION_ENDPOINT)
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/x-www-form-urlencoded")
                .header("Accept", "application/json")
                .header("Authorization",
                        clientSecretBasic(clientId, clientSecret))
                .POST(HttpRequest.BodyPublishers.ofString(
                        body, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = httpClient.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        int status = response.statusCode();

        if (status == 200) {
            // 200 = request processed successfully even if RT did not exist.
            // Do not attempt to parse JSON {"revoked":true}; RFC7009 does not require it.
            return true;
        }

        if (status == 401 || status == 403) {
            // This is a credential/authorization error of the revocation caller,
            // not proof the refresh token was revoked.
            throw new SecurityException(
                    "Revocation client authentication/authorization failed");
        }

        if (status == 503 || status >= 500) {
            throw new IllegalStateException(
                    "Revocation AS temporarily unavailable; status=" + status);
        }

        throw new IllegalStateException(
                "Revocation request was not accepted; status=" + status);
    }
}
```

Illustrative usage:

```java
String clientId = System.getenv("OAUTH_CLIENT_ID");
String clientSecret = System.getenv("OAUTH_CLIENT_SECRET");
String currentRefreshToken = refreshTokenFromProtectedServerSession;

// Call inside a service method; do not place at top level of a Java source file.
RefreshTokenRevoker revoker = new RefreshTokenRevoker();
boolean processed = revoker.revoke(
        currentRefreshToken, clientId, clientSecret);

if (processed) {
    // Afterward complete token/session/cookie deletion per logout policy.
    // Never log the raw refresh token.
    sessionStore.invalidateCurrentSession();
}
```

### 19.2. Limitations of the Java Example

1. Supports `client_secret_basic` only. Public clients, `private_key_jwt`, or mTLS need separate implementations/profiles.
2. Static endpoint config; production can fetch from **trusted issuer metadata** and must validate the AS.
3. `Boolean true` indicates only HTTP 200, **cannot prove the token existed**.
4. The example does not parse `unsupported_token_type`/`invalid_request` JSON errors; production requires the AS error contract with **response-size limits**.
5. No RT length cap, retries/backoff, or circuit breaker applied.
6. Java `String` holds secrets in memory; immediate erasure is not guaranteed and memory may be dumped, making process/memory/telemetry governance mandatory.
7. Environment variables are convenient for illustration but not a complete secret-management strategy. Use a vault, workload identity, or KMS.
8. Does not follow HTTP redirects; if the AS returns 3xx, treat it as a configuration/deployment error requiring investigation.
9. Never disable TLS certificate/hostname verification "to make it work."
10. Example calls revocation synchronously before deleting the session; systems requiring **local logout even when the AS is down** need separate transaction/outbox and UX design.
11. If the RT was just rotated on another thread, resolve the proper **family/session context**, stop refreshing, and avoid revoking a stale RT without blocking its successor.
12. HTTP errors do not prove the AS failed to commit revocation. Network responses can be lost **after server commit**; retries must be idempotent per contract.
13. Session/CSRF protections, account-level logout, full logging, and cleanup are not integrated.
14. Do not use this example as a production OAuth library; prefer SDKs/frameworks supporting RFC 7009.

### 19.3. Do Not Use Token Responses to Probe Status

An anti-pattern:

```java
if (response.statusCode() == 200) {
    System.out.println("Refresh token was confirmed active and revoked.");
}
```

More accurate:

```text
AS processed the revocation request per RFC7009.
Prior status/identity of the RT is not disclosed.
```

If an administrative feature needs to list revoked sessions/grants, use an **authenticated account-security API** of the AS, rather than probing raw tokens via the RFC 7009 endpoint.

## 20. Designing the Server-Side Revocation Endpoint

An authorization server must guarantee both **protocol compliance** and **token state atomicity**.

### 20.1. Endpoint Pseudocode

```text
function handleRevocationRequest(httpRequest):
    require HTTPS and POST
    parsed = strictlyParseForm(httpRequest, inputLimits)
    if duplicateOrAmbiguous(parsed.token):
        return oauthError("invalid_request")
    if missing(parsed.token):
        return oauthError("invalid_request")

    caller = authenticateClientByRegisteredMethod(httpRequest)
    if caller invalid:
        return invalidClientResponse()  # Do not disclose token owner

    if unsupportedTokenTypeHintAndPolicyRejects(parsed.token_type_hint):
        # Do not reject merely for wrong hint if AS can process the token.
        # unsupported_token_type only when the token type is unsupported.
        handlePerRFC7009Policy()

    digest = HMAC(serverLookupKey, parsed.token)
    token = lookupKnownRefreshTokenOrSupportedToken(digest)

    if token not found:
        return 200 emptyBody  # No token enumeration

    if !callerCanRevoke(caller, token):
        # Do not let caller extend rights to other tokens/grants.
        # Do not disclose owner/grant metadata.
        return nonDisclosingOutcomePerASPolicy()

    begin durable transaction:
        family = lockRelatedFamily(token.familyId)
        grant = loadAndLockGrantIfPolicyRequires(token.grantId)

        if family.state != REVOKED:
            family.state = REVOKED
            family.revokedAt = trustedNow()
            family.version += 1
        revokeCurrentRTAndSuccessors(family)
        recordRevocationAuditMetadataWithoutToken()
        persistAccessTokenInvalidationMarkerOrOutboxPerPolicy()
    commit

    return 200 emptyBody
```

This pseudocode must not be used directly. Specific policies may revoke an RT-family, a grant, or only one RT, and an AS may support introspection/revocation of other tokens. **Tenant/client/grant protection** logic and token-type discrimination must be explicitly designed.

### 20.2. Never Return Detailed Errors Like "Token Does Not Belong to Your Client"

If a caller has valid client credentials yet submits another client's RT, the AS **must not grant the caller authority to revoke objects outside its registration**. Depending on policy, the server may return a protective response hiding existence and indistinguishable from a non-existent token.

Returning a response like:

```json
{
  "error": "token_belongs_to_client_b",
  "subject_email": "alice@example.com"
}
```

is a privacy/security failure. Never turn a revocation endpoint into a **token owner lookup API**.

### 20.3. Commit and Outbox

If invalidating related access tokens requires emitting events to multiple resource servers:

```text
Transaction:
  family.state := REVOKED
  grant.version := version + 1
  INSERT durable_outbox(revocation_event)
  COMMIT

Background event delivery:
  publish revocation event to RS caches/denylist

RS:
  reject AT according to version/denylist/introspection and SLO
```

**Committing the family as revoked before returning 200** stops the RT from requesting new tokens. The outbox guarantees delivery to RSs can be retried if the message broker is temporarily down.

However, this **does not make remote RS caches synchronously revoked immediately**. Specify two SLOs: **halting new RT issuance** and **invalidating already-issued ATs**.

### 20.4. Idempotency at the AS

Repeated revocation requests with the same token can receive 200. Still, the AS must guard against:

- Flooding storage with duplicate audit events.
- Token guessing floods.
- Write amplification from revocation requests.
- Excessive lock contention on token families.
- Another client abusing the endpoint to DoS a grant it does not own.

Combine no-op handling when the family is already revoked, per-caller rate limits, audit aggregation, and transaction isolation. **Idempotent responses do not waive authorization.**

## 21. Client-Side Logout and Local Token Cleanup

### 21.1. BFF / Server-Side Confidential Client

A design can manage state as follows:

```text
Browser:
  HttpOnly Secure SameSite session cookie

BFF session store:
  session ID -> encrypted/token-vault reference
  client/issuer/grant/family
  access token / refresh token securely held server-side

AS:
  token/grant family state
```

On logout:

1. Verify the request/user session and protect the logout endpoint against CSRF per threat model.
2. Mark the local session **LOGGING_OUT** or equivalent to block refreshes/new API requests.
3. Cancel in-flight refreshes or ensure late responses cannot repopulate the token cache.
4. Call RFC 7009 revocation with the owned RT, or the AS session/grant revoke API if broader scope is required.
5. Clear token caches and session store; expire cookies.
6. Update audit logs; handle AS timeouts per policy without silently reporting "global revoke succeeded."
7. Optionally invoke the OIDC logout flow if ending the SSO session at the OP is desired.

**If the AS is down**, the local session can be deleted immediately while server-side revocation remains unconfirmed. The system needs a policy holding a reference/task for safe retry (protecting the corresponding RT) or warning the user/admin to revoke via another account-security channel.

### 21.2. Browser-Based SPA

An SPA is a public client and cannot protect secrets embedded in JavaScript. For browser OAuth:

- If using a BFF, the **BFF** holds the RT and calls revoke.
- If the SPA holds the RT, apply security BCPs, storage threat modeling, and rotation or sender-constraining as appropriate.
- Calling `/revoke` cross-origin requires AS CORS support if dictated by architecture; RFC 7009 allows AS CORS support but does not mandate it.
- CORS does not authenticate OAuth clients and does not protect tokens from XSS.
- Never place RTs in URLs or front-channel redirects.
- Cancel single-flight refreshes and clear tokens across all same-origin tabs via a safe mechanism.
- Avoid placing RTs in Service Worker messages or exposed local storage without matching protection design.

**A malicious script executing inside the SPA's origin can access or abuse tokens/the app with all granted permissions.** Rotation helps detect reuse, yet cannot stop every action of an attacker executing inside the browser.

### 21.3. Native / Mobile App

Native apps can use platform keystores/secure enclaves/keychains to protect RTs or sender-constraining keys where supported.

When the user logs out:

- Clear RTs, ATs, and account-specific cached data.
- Notify the AS to revoke per the appropriate mechanism.
- Stop background refresh services.
- Never ship a fixed secret packaged in the app as a confidential client secret.
- When a device is lost, let the user **revoke from another device** via an account portal.
- Test app reinstalls, OS backup/restore, and multiple user profiles.

**Deleting a local keystore entry** does not guarantee the AS has revoked a previously copied RT.

### 21.4. Public Devices / TVs

A hotel TV may hold a long-lived RT. Provide:

- Guest mode or short session TTLs per policy.
- Easily accessible logout/clear credentials options.
- Remote per-device revocation.
- Protected storage and account-specific data isolation.
- Never expose RTs in QR/login codes/diagnostics.
- Never auto-login immediately after a session has been revoked by the user.

With Device Authorization Grant (RFC 8628), the user may approve from a phone, yet **tokens are issued to the TV**. Revoking the grant/device token upon leaving the hotel requires dedicated handling.

## 22. Sender-Constrained Refresh Tokens: DPoP and mTLS

Refresh token rotation is one defense against reuse; another option is **binding the token to the sender**.

### 22.1. DPoP-Bound RT

OAuth DPoP (RFC 9449) allows an AS to bind tokens to a key. When a client sends a token request using a sender-constrained RT, it must supply **proof of possession of the private key** per the protocol.

Checks required per profile:

- AS verifies the JWS proof and public key/binding.
- `htm` and `htu` match the token endpoint request.
- `iat`/nonce/replay policy and unique `jti` within freshness window.
- Key thumbprint matches the RT's binding.
- RT matches client/grant, is unexpired, and is not revoked.
- Server-side protection prevents issuing tokens after family/grant revocation.

**A valid DPoP proof does not override revocation.** An attacker compromising the very workload permitted to use the key can still abuse the RT while the session remains valid.

### 22.2. mTLS-Bound RT

In deployments supporting mTLS client authentication and certificate-bound tokens, the AS can bind the RT to the client's certificate/private key. Subsequent RT usage must satisfy the **certificate-binding contract**.

Note:

- Authenticating the client with mTLS at `/token` and binding the RT to a certificate are related yet **should not be blindly assumed identical**.
- Token binding must be enforced on refresh.
- Certificate rotation, key loss, and grant revocation must be handled coherently per policy.
- TLS termination at a gateway requires a strict trust boundary; never trust forged `X-Client-Cert` headers.

### 22.3. Revocation Is Still Required Even with PoP

Proof-of-possession reduces the risk of a **standalone RT copy** being used on another machine, yet does not solve:

- A compromised workload where the key can be invoked to sign.
- User-initiated logout or client permission withdrawal.
- Client or device decommissioning.
- Consent/grant withdrawal.
- Key/credential compromise.
- Legal/privacy/account-security requirements.

Thus, **sender-constrained RTs must still support revocation** per AS policy and RFC 7009.

## 23. Revocation When Client Credentials or Workload Identity Are Exposed

A confidential backend may use a client secret, `private_key_jwt`, or mTLS to authenticate to the AS. If the client credential is leaked:

1. An attacker can impersonate the client to perform token operations if other conditions allow.
2. Revoking **one RT** may not eliminate risk while the attacker still holds the client credential.
3. **Rotate/disable the client credential**, identify affected grants/families, and revoke according to incident scope.
4. Monitor token issuance, refresh/revoke calls, suspicious audiences/scopes, and API access.
5. Check issued ATs and denylist/introspection capabilities.
6. Never simply rotate keys and assume all old ATs are immediately invalidated.

For the client credentials grant, the AS normally **does not issue a refresh token** per RFC 6749 (responses `SHOULD NOT` include an RT). There, the primary incident involves **client credential compromise and access-token issuance**; do not invent an RT to revoke.

## 24. OAuth Errors After an RT Has Been Revoked

Client attempts to exchange a revoked RT:

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client_authentication>

grant_type=refresh_token&refresh_token=<revoked_rt>
```

The AS typically responds with an OAuth error:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_grant"
}
```

`invalid_grant` can cover expired RTs, revoked RTs, invalid tokens, client mismatches, or other conditions per RFC 6749/profile. **Never use it as a public API to confirm "RT was stolen."**

### 24.1. Distinguishing Errors

| Location | Error | Meaning | How to Handle |
| --- | --- | --- | --- |
| `/revoke` | HTTP 200 | Revocation request was processed | Delete local token/session; do not infer existence |
| `/revoke` | HTTP 401/`invalid_client` | Caller auth error | Alert on config/credentials |
| `/revoke` | HTTP 503/timeout | Uncertain whether AS committed | Controlled retry/backoff or incident flow |
| `/token` | `invalid_grant` | Refresh request invalid/disallowed | Delete local RT, prompt re-authorization |
| `/token` | `invalid_client` | Invalid OAuth client authentication | Fix credentials/configuration |
| Orders API | `401 invalid_token` | Access token rejected by RS | Do not assume RT is still active |
| Orders API | `403 insufficient_scope` | AT lacks route permission | Do not automatically request wider scopes |

Never translate an AS 503 error into "wrong password" and loop logins indefinitely. Never iterate through every old RT in local history looking for one that still works—doing so can trigger reuse detection and worsen the fallout.

### 24.2. Retrying After Timeout at the Revocation Endpoint

Revoke requests typically have idempotent semantics, so retrying the **same RT** may be appropriate if the response is lost:

```text
Client sends RT1 to /revoke.
AS commits family REVOKED.
Network response is lost.
Client retries RT1.
AS returns HTTP 200 even though RT1 is already revoked.
```

This is a helpful property. Still:

- Never retry infinitely.
- Never log the RT in retry tasks.
- Never forward the RT to another endpoint via redirect.
- Never delete the RT locally before having a retry plan if the contract requires remote confirmation.
- Never grant a client permission to revoke someone else's RT merely because it has the RT value.

### 24.3. Retrying Refresh Differs from Retrying Revoke

**Refresh with rotation** consumes an RT once. If the response is lost, re-presenting the old RT may be treated as reuse. A **revocation request** aims at invalidation and should be idempotent.

Never unconditionally share the same retry helper for `POST /token grant_type=refresh_token` and `POST /revoke`.

## 25. Multi-Layer Revocation and Caching

Production systems may involve:

```text
AS primary token store
  |
  +-- AS replicas / regional caches
  +-- message bus / revocation events
  +-- RS introspection response cache
  +-- JWT validation local cache
  +-- BFF access token cache
  +-- Browser session + HTTP cookies
```

### 25.1. Separate at Least Three Clocks

| Timestamp | System | Meaning |
| --- | --- | --- |
| **Revocation commit time** | AS token/grant store | RT cannot issue successors past this point |
| **AT invalidation visibility** | RS/introspection/cache | Previously issued ATs begin getting rejected by APIs |
| **Client session cleanup** | BFF/browser/native device | Device no longer retains/uses local tokens |

Measuring only the last point risks mistaking "logout UI finished" for "all permissions severed." Measuring only AS commit risks overlooking still-working offline JWTs.

### 25.2. Race Between Revoke and Access-Token Response

Two concurrent events:

```text
Client tab A: /token refresh in flight
Client tab B: /logout /revoke begins

If tab A receives response after UI logout:
  tab A must not persist the new RT and resurrect the session.
```

A client-side solution uses a session **generation/epoch**:

```text
logout:
  localSessionEpoch += 1
  markLoggedOut = true
  revoke current family
  clear tokens and cookie

refresh promise:
  capture epoch before request
  on response:
      if currentEpoch != capturedEpoch or markLoggedOut:
          discard response; do not restore session
      else:
          update token cache using compare-and-swap
```

The AS still requires server-side atomicity. The epoch is a **defense preventing the client from reviving its own session**, not a substitute for AS revocation.

### 25.3. Clock Skew and Time Drift

The AS token store uses trusted wall-clock time under a consistency policy. Clients can use a monotonic clock to schedule token refreshes. RSs check AT expiration with a small bounded tolerance.

**Never arbitrarily add/subtract clock skew to keep using a revoked RT.** Revocation is a permission state, not just an `exp` timestamp.

## 26. Monitoring, Auditing, and Protecting Token Information

### 26.1. Events to Audit

Example:

```json
{
  "event": "refresh_token_family_revoked",
  "issuer": "https://auth.example.com",
  "client_id": "orders-bff",
  "grant_ref": "grant-7f90",
  "family_ref": "family-4bc1",
  "reason": "user_logout_device",
  "scope": "one_device",
  "requested_by": "authenticated_user_action",
  "result": "committed",
  "request_id": "req-4831",
  "occurred_at": "2026-11-23T04:00:00Z"
}
```

This is **illustrative metadata**; never log:

- Raw refresh/access tokens.
- `Authorization`/Basic client credentials.
- Private-key JWT assertions, DPoP proofs/keys.
- User passwords, OTPs, cookies.
- Full request bodies/URIs containing credentials.
- Unneeded emails/phones/PII for investigation.
- Publicly exposed token digests if usable for correlating users.

### 26.2. Operational Metrics

- Revocation request counts by client/issuer and HTTP result.
- Revoked families/grants by **reason code**.
- `invalid_grant` counts after logout/rotation/reuse detection.
- Reuse detection events by client/app version/region.
- Revocation commit latency.
- **Revoke-to-deny latency** on resource servers.
- Number of RTs issued after a revocation point (must be **0** per consistency contract).
- Percentage of logouts where the AS revocation call timed out.
- Stale client refresh responses discarded.
- Complaints from concurrent tabs causing unintended family revocations.
- Key/secret rotation success rate, disabled clients.
- Anomalous grant/revocation actions by account security risk.

Metric labels should have bounded cardinality; **never use raw tokens, `user_code`, or per-token identifiers as labels**.

### 26.3. Incident Response When RT Compromise Is Suspected

A playbook:

1. Assess compromise indicators (RT reuse, IP/device anomalies, token extraction).
2. Revoke the **affected family/grant** immediately; consider global revocation when blast radius is unclear.
3. Disable/rotate client credentials or keys if suspected exposed.
4. Cut off old ATs per security SLO; check RS caches and offline JWT validation.
5. Collect restricted audit logs without putting raw credentials in tickets.
6. Require the user to sign in again from a trusted device.
7. Address the root cause: XSS, malware, insecure storage, logs, leaking crash dumps, credential sharing.
8. Monitor post-revocation retry/reuse events and notify/investigate per policy.

**Revoking a family addresses consequences, not malware/XSS actively reading new tokens.** Fix the leak vector and consider step-up/device hardening.

## 27. Threat Model: Common Mistakes

| Anti-Pattern | Consequence | Mitigation |
| --- | --- | --- |
| Only deleting RT in `localStorage` on logout | Copied token can still refresh at AS | Server-side RFC 7009 revocation |
| Only revoking consumed RT0 while RT1 stays active | Fails to sever the family | Revoke family/grant per policy |
| Revocation not bound to client/token owner | Client A affects Grant B | Registered client authentication/authorization |
| Returning 404 if token does not exist | Token status oracle | HTTP 200 for unknown/invalid tokens |
| Treating HTTP 200 as proof RT was active | Wrong semantics; status inference leak | Treat only as request processed |
| Using GET query with `token` | RT leaks in URLs/logs | Form POST body |
| Sending RT to resource server | Long-lived credential misrouted | Send RT only to AS token/revoke endpoints |
| Using `token_type_hint` as token type proof | ID/AT/RT confusion | Validate token purpose at AS |
| Returning success before committing revoke | Could issue new RT after "revoke" | Durable transaction |
| Refresh and revoke do not lock the same family | Race issues successor after revoke | Row lock/CAS/serializable family state |
| Dropping consumed RT metadata | Cannot detect reuse or find family | Digest + appropriate retention |
| Letting consumed RTs refresh without limit | Easily abused replay window | Strict rotation, idempotency risk analysis |
| No cap on RT lifetime | Credentials live too long | Absolute/idle expiry |
| JWT refresh token only checks signature/exp | Skips revocation/rotation state | AS state check |
| All user sessions share one family | Per-device revocation difficult | Per-session/grant families |
| Global logout revokes only current browser RT | Other devices stay active | AS account/grant management |
| Assuming RT revocation kills ATs immediately | Offline JWTs still pass | AT revocation/SLO/cache policy |
| Resource server accepts ID token as AT | Token-type confusion | Audience/type validation |
| Token endpoint lacks client/grant binding | Cross-client refresh | Client/grant binding |
| BFF client secret placed in browser | Public credential leak | Server-side secret management |
| DPoP binding exists, yet AS skips proof check | Token theft replay | Verify sender proof on refresh |
| Assuming mTLS client auth implies AT/RT PoP | False security assumption | Explicit token binding contract |
| Tab race causes consumed RT reuse | Self-revokes legitimate user's family | Single-flight / cross-tab coordination |
| Late refresh response after logout creates new session | Logout UX bypass | Session generation/epoch |
| Retrying `invalid_grant` with all old RTs | Reuse storms, security risk | Re-authorization flow |
| Revocation endpoint follows external redirects | RT/client credential exfiltration | Trusted endpoint, no redirects |
| On AS timeout, UI shows "revoked globally" | False claim | Separate local logout/remote outcome |
| Revocation logs contain RT or Basic header | Token/secret theft | Redact fields / HMAC correlation |
| Shared credential across all OAuth clients | Huge blast radius | Isolate clients, least privilege |
| Client disabled yet RT grants keep refreshing via cache | AS policy bypass | Grant/client status check |
| Deleting all RTs for a minor logout | UX/availability impact | Define scoped revocation |
| Admin revokes based on unauthenticated `user_id` | Unauthorized account disruption | Verify administrator/user rights |
| Caching AT until `exp` regardless of revoke SLO | Extended access after incident | Invalidation/introspection/denylist |
| Skipping policy checks after RT revocation | Old AT used beyond current rights | RS current authorization |

## 28. Refresh Token Revocation Test Matrix

System assumptions:

- Issuer `https://auth.example.com`.
- Confidential client `orders-bff`, client authentication `client_secret_basic`.
- Client uses Authorization Code + PKCE and receives AT + RT per policy.
- AS supports RFC 7009 `/revoke` and RFC 7662 `/introspect`.
- 256-bit opaque RT, rotation, per-device/session family, token digest at AS.
- Orders API verifies audience/scope/expiry and state per security SLO.

### 28.1. RFC 7009 Protocol Cases

| # | Test Case | Expected Result |
| --- | --- | --- |
| 1 | POST /revoke with active RT and valid client auth | HTTP 200; RT/family revoked per policy |
| 2 | POST again with the same already-revoked RT | HTTP 200; no existence disclosure |
| 3 | POST with non-existent RT | HTTP 200; no token status disclosure |
| 4 | POST with expired RT | HTTP 200 per RFC 7009 success semantics |
| 5 | POST with consumed RT of known family | Revoke family per policy, preventing surviving RT successors |
| 6 | Missing `token` parameter | `invalid_request`/standard error |
| 7 | Empty or malformed `token` | Reject input or handle safely as unknown per contract |
| 8 | HTTP GET with token in query | Not processed as valid RFC 7009 POST |
| 9 | JSON body not supported by AS | Rejected/wrong content-type per policy |
| 10 | Form token containing `+/%=&` properly encoded | AS receives exact RT value |
| 11 | Duplicate `token` parameters | Reject ambiguous parsing |
| 12 | `token_type_hint=refresh_token` | AS looks up RT, never treats hint as proof |
| 13 | Hint mismatches actual token type | AS handles per policy without disclosing token owner |
| 14 | Unsupported hint/revocation type | `unsupported_token_type` when RFC conditions apply |
| 15 | Success response contains body token metadata | Test fails: must not leak state |
| 16 | Revocation endpoint hits rate limit | Client backs off; does not flood |
| 17 | AS returns redirect to another host | HTTP client does not send RT/Basic to unknown host |
| 18 | Invalid TLS certificate/hostname | Client fails closed, sends no credentials |
| 19 | Valid client credentials | AS authenticates client per registration |
| 20 | Wrong client secret | AS rejects, never assumes RT revoked |

### 28.2. Client Permissions and Grant Scope

| # | Test Case | Expected Result |
| --- | --- | --- |
| 21 | Client A presents Client B's RT | Does not revoke B's grant without rights, leaks no owner |
| 22 | Client A knows B's `client_id` but lacks credentials | Cannot impersonate B |
| 23 | Public client sends secret hardcoded in SPA | Not treated as confidential proof |
| 24 | Disabled client tries to refresh previous RT | AS rejects per policy |
| 25 | User logs out device A | Family A revoked; devices B/C under scoped policy remain unaffected |
| 26 | User selects global logout | All grants/sessions within defined scope revoked |
| 27 | User A tries revoking User B's session via admin API | Authorization fails |
| 28 | Admin authorized for tenant A selects tenant B | Operation outside scope rejected |
| 29 | Third-party app consent withdrawn | Corresponding app grant cannot refresh |
| 30 | Client holds multiple scopes, one RT family revoked | No successor issued with old scopes post-commit |
| 31 | Same user's RT family at a different issuer | Does not auto-revoke other issuer without cross-issuer contract |
| 32 | RT hits inactivity expiry despite unexpired individual `exp` | AS blocks per family/grant policy |
| 33 | RT passes absolute lifetime | AS does not extend family via rotation |
| 34 | Single AT revoked when AS policy does not revoke RT | Verify scope separation; RT may stay active per contract |
| 35 | RT revoked when AS supports related AT revocation | Verify handling of same-grant ATs per RFC/policy |

### 28.3. Rotation, Reuse, and Race Conditions

| # | Test Case | Expected Result |
| --- | --- | --- |
| 36 | RT0 refreshes successfully | RT0 CONSUMED, RT1 ACTIVE, correct family |
| 37 | RT0 re-presented after refresh | Rejected; reuse event and family response per policy |
| 38 | Attacker uses RT0 before legitimate client | AS detects reuse afterward; never trusts "who arrived first" |
| 39 | RT1 active yet user revokes consumed RT0 | Family revoked if token/ownership mapping allows |
| 40 | Revoke completes before refresh transaction starts | No RT successor issued |
| 41 | Refresh commits before revoke | Revoke blocks family including just-issued successor |
| 42 | Revoke commits before refresh transaction | Later refresh must reject revoked family |
| 43 | Two AS nodes refresh same RT | At most one valid successor; atomic consume |
| 44 | Two AS nodes revoke same family | Idempotent, no reversed state |
| 45 | Refresh success response lost on network | Client handles safely; no infinite RT0 retries |
| 46 | Revocation success response lost on network | Safe retry with same RT receives HTTP 200 |
| 47 | Tab A refreshes, Tab B logs out | Late refresh response does not revive session |
| 48 | Two tabs refresh RT0 concurrently | Client single-flight or AS reuse detection per policy |
| 49 | Family revoked yet token row appears ACTIVE on stale replica | Token endpoint still rejects per authoritative family state |
| 50 | Reuse event after family revoked | No token issued, appropriate audit/rate-limit |
| 51 | RT digest collision or guessed token | Other tokens never accepted; entropy/lookup verified |
| 52 | Consumed RT0 metadata purged too soon | Test catches inability to map family/reuse |
| 53 | Rotation extends absolute expiration indefinitely | Test fails if family policy fixes deadline |
| 54 | Lock/transaction fails before commit | No false success returned; no RT successor issued out of state |
| 55 | Outbox/event broker outage after commit | Family stays revoked; event retries durably |

### 28.4. Access Tokens, RS, and OIDC Logout

| # | Test Case | Expected Result |
| --- | --- | --- |
| 56 | Revoke RT, then present RT to /token | `invalid_grant` or equivalent error |
| 57 | RT revoked yet old JWT AT still has `exp` | Explicitly test policy/SLO; never assume instant inactivity |
| 58 | AS revokes related AT, RS introspects | `active:false` once state propagates |
| 59 | RS caches `active:true` after AS revoke | Revoke-to-deny lag within SLO |
| 60 | JWT AT has valid signature yet grant is revoked | RS rejects when contract requires state check |
| 61 | AT with Payments audience sent to Orders API | RS rejects |
| 62 | AT scope valid yet user lacks permission for order 42 | RS rejects via ACL |
| 63 | OIDC ID token sent to Orders API | RS rejects token type/audience |
| 64 | RT sent to Orders API as bearer | RS rejects |
| 65 | RP cookie logout without server-side RT revocation | Test catches remaining refresh/replay path |
| 66 | RP-initiated OP logout without RT revoke | Do not treat RT as guaranteed revoked |
| 67 | User revokes one device via account-security portal | Device family terminated at AS |
| 68 | User revokes entire partner application | Correct grant/client scope; token cache invalidation |
| 69 | RS receives DPoP-bound AT missing proof | Rejected per request |
| 70 | Sender-constrained RT replayed with different key | AS rejects refresh |

### 28.5. Security, Operations, and Auditing

| # | Test Case | Expected Result |
| --- | --- | --- |
| 71 | Raw RT in /revoke form logged verbatim | Test fails |
| 72 | Client Basic Authorization written to trace | Test fails |
| 73 | Different revocation statuses for known/unknown tokens | Test catches oracle |
| 74 | Client A queries B's RT, response leaks email/owner | Test fails |
| 75 | AS revocation endpoint flooded with guesses | Rate limits/quotas/anomaly controls trigger |
| 76 | Revoke stalls on DB lock | Timeout/metrics handled with no corrupt commit |
| 77 | AS errors HTTP 503 during client local logout | Local session cleared; remote outcome left unconfirmed |
| 78 | AS HTTP 401 from wrong client secret | Alert/incident, no infinite retries |
| 79 | Revocation endpoint set by untrusted query param | No token sent; SSRF prevented |
| 80 | Outbox revoke event processed twice | Idempotent consumers; cache never revives |
| 81 | Dev/staging client presents credentials to prod AS | Rejected per issuer/registration |
| 82 | Client secret rotated mid-logout | Revocation auth uses valid key/version without leaking secret |
| 83 | Token store digest leaked without HMAC key | Raw high-entropy RT cannot be practically derived |
| 84 | HMAC lookup key rotated | System supports migration/versioning without dropping revoke state |
| 85 | RT stolen prior to logout | Family revocation blocks refresh; old AT follows AT policy |
| 86 | User logs out of hotel TV | Credentials deleted and grant revoked per policy |
| 87 | Mobile OS backup restores old RT | Expired/revoked/rotation checks still block |
| 88 | Grant revoked because user disabled | Token endpoint checks user/client state per policy |
| 89 | AS replicas hold inconsistent revoke data | No node issues new RTs post-commit per consistency contract |
| 90 | Audit event contains raw token or unnecessary email | Privacy/security test fails |

### 28.6. Timeline-Based End-to-End Test

An integration test should cover:

```text
T0: Authorization Code + PKCE login
T1: AS issues AT0/RT0
T2: Refresh RT0 -> AT1/RT1; RT0 consumed
T3: Client logout / calls POST /revoke RT1
T4: AS commits family REVOKED
T5: Attempt refresh RT1 -> invalid_grant
T6: Attempt reuse RT0 -> rejected; no successor
T7: Orders API receives AT1:
    -> result according to active AT revocation SLO/cache
T8: User re-authenticates -> new grant/family, not reuse old RT
```

Test across **multiple AS nodes, multiple client tabs/pods, and multiple RS regions**. A test observing only HTTP 200 on `/revoke` does not prove successors and related ATs were actually blocked.

## 29. Case Study A: User Loses Phone While Laptop Must Keep Working

**Context:** User has a laptop, phone, and TV. The phone is lost and shows signs the RT was extracted.

**Flawed design:** The "Revoke phone" button only deletes the RT in the management UI without updating AS family state, or revokes by shared `sub` knocking out both the laptop and TV unexpectedly.

**Proper design:**

1. Account-security page authenticates user/step-up per risk policy.
2. Lists sessions/devices from **trusted session/grant records**; never blindly trusts client-supplied device names.
3. User selects the phone device session; AS revokes the **corresponding family/grant**.
4. Token endpoint rejects all RTs in that family, including any RT successor issued prior to revocation.
5. Old ATs are blocked per revocation propagation SLO.
6. Laptop/TV keep working if policy scopes to "one device."
7. Investigate token theft and allow global revocation if compromise scope is unclear.

**Lesson:** Revocation needs **controlled scope** and **server-side binding to sessions**, not just a raw token.

## 30. Case Study B: Client Logs Out Right as Refresh Executes

**Context:** Two requests arrive close together:

```text
Request A: POST /token with RT4
Request B: POST /revoke with RT4
```

**System bug:** AS runs read-check-write across different nodes; B writes REVOKED, yet A still issues an active RT5 from earlier-read data. The client receives RT5 after logout and restores the session.

**Fix:**

1. **Lock/compare-and-swap by family**, not merely token row.
2. Inside the refresh transaction, re-verify family state prior to issuing/committing successor RT.
3. Inside the revoke transaction, durably mark the family REVOKED and affect successor RTs.
4. Client increments logout epoch, discarding late refresh responses.
5. Test both commit orders, DB replication lag, and lost responses.
6. Audit "RT successor issued after revoke commit" as a **critical invariant violation**.

**Lesson:** "Revoke returned 200" while still minting a new RT is a consistency bug, not an acceptable quirk of an asynchronous system.

## 31. Case Study C: RT Revoked, Yet JWT Access Token Still Accepted

**Context:** A bank revokes an RT after detecting anomalous account activity. Orders API validates JWT ATs locally and does not receive revocation events.

**Timeline:**

- T0: AS revokes family, stopping refreshes.
- T0 + 1 minute: Attacker still holds a JWT AT with 30 minutes left.
- API checks valid signature/`exp` and returns data.
- User misunderstands the message "Account logged out of all devices."

**Solution:**

1. Explicitly define **halting RT issuance** vs. **halting AT presentation**.
2. Shorten AT lifetime for sensitive endpoints.
3. Use introspection, a denylist, grant version/state lookup, or event invalidation.
4. Set cache TTL shorter than the security SLO.
5. Measure revoke-to-deny latency with exposed ATs across multiple RSs.
6. Never skip audience/scope/resource ACLs even when state validation is present.
7. Write clear UX regarding permission-revocation timing if a designed lag exists.

**Lesson:** RT revocation stops **getting new tokens**, whereas AT revocation at resource servers needs extra mechanisms if immediate blocking is the goal.

## 32. Self-Check Questions

### Question 1: If an RT is expired, must `/revoke` return an error?

**Answer:** For a validly processed RFC 7009 request, the AS returns HTTP 200 even when the token is invalid/unknown. This prevents a token status oracle. Never use the response to prove the RT was active.

### Question 2: Must `grant_type=refresh_token` be sent when revoking?

**Answer:** No. `grant_type=refresh_token` is for the token endpoint to obtain new tokens. A revocation request sends the required `token` and optional `token_type_hint`, plus client authentication when required.

### Question 3: When a user clicks logout, is deleting the local token alone enough?

**Answer:** Not enough if the goal is preventing a copied RT from continuing to be used. AS revocation or family/grant revocation per policy is needed; local cleanup is still necessary to clear the current device.

### Question 4: Does revoking an RT immediately invalidate already-signed JWT ATs?

**Answer:** Cannot be assumed by default. RSs require revocation state/introspection/denylist or proper AT TTL/cache policies. RFC 7009 recommends the AS invalidate related ATs when supported, yet actual RS enforcement depends on architecture.

### Question 5: If AS returns 503 after `/revoke`, can we report success?

**Answer:** No. The server may have committed and lost the response, or the request was never processed. The client may clear the local session right away for local logout, yet server-side status must be reported as unconfirmed with retry/incident handling per policy.

### Question 6: Why keep metadata for consumed RT0?

**Answer:** To detect reuse, trace back to the family, and revoke the whole family when necessary. You do not need plaintext RT0; digest + state + family mapping with proper retention suffices in many designs.

### Question 7: Why do public clients require rotation or sender-constraining?

**Answer:** Public clients lack trustworthy long-lived client secrets like confidential backends. RFC 9700 mandates protecting refresh tokens issued to public clients against replay via rotation or suitable sender-constraining.

### Question 8: Can Client A revoke Client B's token if it guesses the RT?

**Answer:** Client A must not be allowed to manipulate B's grant. The AS must authenticate/authorize callers per client/grant binding and avoid leaking token existence/ownership through the endpoint.

### Question 9: Does DPoP replace RFC 7009?

**Answer:** No. DPoP proves the sender key during token use per profile, mitigating certain replay threats; revocation is still needed upon user logout, grant withdrawal, or credential compromise.

### Question 10: Can "log out all devices" be done with a single RT revocation?

**Answer:** Cannot be assumed. One user may hold multiple grants/families/clients/issuers. Global logout requires an authorized operation over all policy-scoped sessions/grants and separate OIDC session/token lifecycle handling.

## 33. Production Readiness Checklist

1. **Endpoint:** Client uses a revocation endpoint from trusted issuer metadata/config, never arbitrary input?
2. **Transport:** HTTPS/TLS, certificate validation, and no untrusted redirects?
3. **Request:** Form-encoded HTTP POST, `token` required, `token_type_hint` optional?
4. **Client auth:** Authentication method matches registration; no secret embedded in SPA/mobile binaries?
5. **Owner binding:** AS knows which client/grant/tenant owns the token; callers cannot tamper without authority?
6. **Oracle protection:** Unknown/expired/revoked RTs follow RFC 7009 200 semantics without leaking owners?
7. **Errors:** `invalid_client`, `unsupported_token_type`, 503/timeout, and 200 distinguished?
8. **Family policy:** "Revoke this device," "disconnect app," and "global logout" have precise scopes?
9. **Token family:** Consumed RTs retain family-lookup metadata within appropriate retention?
10. **Rotation:** Each current RT succeeds in refreshing at most once by design?
11. **Reuse:** AS detects consumed-token replay and reacts appropriately?
12. **Atomicity:** Refresh/revoke use per-family transactions/locks/CAS across all AS nodes?
13. **Commit:** No successor RT issued after revocation commit?
14. **Grant status:** Token endpoint verifies RT, family, grant, client, expiry, and sender binding prior to issuance?
15. **TTL:** Absolute/idle lifetime enforced on RT families?
16. **Token storage:** AS stores RT digest/HMAC, not plaintext unless necessary?
17. **PoP:** DPoP/mTLS sender-bound RTs have proofs verified per profile?
18. **Logout race:** Client prevents late refresh responses from reviving the session?
19. **Single-flight:** SPA/BFF/tabs/pods prevent duplicate refreshes using an old RT?
20. **Local cleanup:** AT/RT/sessions/cookies cleared or invalidated properly?
21. **AS outage:** Local logout still completes while remote outcome is accurately reported/retried per policy?
22. **AT propagation:** Defined SLO from RT/grant revocation to RS rejecting issued ATs?
23. **Offline JWT:** RS uses introspection/denylist/version/state checks if immediate revocation is required?
24. **Cache:** Introspection/JWT authorization caches never exceed revocation SLO or AT `exp`?
25. **Audience:** RS rejects ATs meant for other resources as well as ID tokens/RTs?
26. **Authorization:** Current scope/tenant/ACL still checked after AT validation?
27. **Sessions:** OIDC OP logout, RP session logout, and OAuth revocation properly coordinated?
28. **Global scope:** User/admin revocations affect only grants within authorized permissions and scope?
29. **Audit:** No raw RT/AT/Basic/headers/PII logged; correlation IDs and reason codes included?
30. **Monitoring:** Alerts for RT reuse, revocation races, stale ATs, and failed revocation attempts?
31. **Rotation/incident:** Procedures exist for client secret/key rotation and grant revocation on compromise?
32. **Testing:** RFC 7009, concurrency, token family, logout, JWT/opaque, and RS propagation matrices executed in staging?

## 34. Summary

**Refresh token revocation** is how an **authorization server terminates the ability to use an RT or grant to request new tokens** before natural expiration. RFC 7009 defines **HTTP POST** to the revocation endpoint with required `token`, optional `token_type_hint`, and registered client authentication. For valid requests, the AS returns **HTTP 200** even when the token does not exist or is expired; the endpoint **is not an oracle to ask whether a token is real**.

In modern systems using **refresh token rotation**, revocation must account for **token family, grant, client, and device/session scope**. Old consumed RTs may still need metadata to resolve the family; the AS must handle **refresh-vs-revoke races atomically**, avoiding issuing successor RTs after revocation commit. For public clients, rotation or sender-constraining protects RTs against replay; upon detecting reuse, the AS can revoke the family and require user re-authorization.

**Revoking an RT does not automatically invalidate all already-issued access tokens immediately**, especially JWTs verified offline by resource servers. Achieving fast cutoff requires revocation/introspection/denylist/cache policies and realistic SLOs. Likewise, distinguish **OAuth RT revocation**, **OIDC logout**, **RP/local session logout**, and **global device management**. Only by coordinating all these layers does a "Log out / Revoke device" button deliver real security in production systems.

## Standards for Further Reading

- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation protocol, POST `token`/`token_type_hint`, HTTP 200 for invalid tokens, `unsupported_token_type` error, and related-token considerations.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, client authentication, Authorization Code Grant, refresh token grant, and `invalid_grant`.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting refresh tokens from replay, rotation, sender-constraining, grant limits, and token lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` status and metadata for RSs to evaluate revoked tokens.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer token theft/replay risks, RS errors `invalid_token`/`insufficient_scope`.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** discovering `revocation_endpoint`, token endpoint, and supported authentication methods.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** reducing permissions via resource/audience targeting.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT AT `iss`/`aud`/`exp`/`scope` and RS validation.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens, proof validation, and replay defense.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client authentication and certificate-bound tokens.
- **RFC 8725 — JSON Web Token Best Current Practices:** JWT validation, token type separation, and algorithm confusion.
- **RFC 8628 — OAuth 2.0 Device Authorization Grant:** token lifecycle and device-specific grant revocation implications.
- **OpenID Connect Core / RP-Initiated Logout / Back-Channel Logout:** distinguishing OP/RP sessions, ID tokens, and OAuth grant/token revocation.
- **OWASP OAuth2 Cheat Sheet / Session Management Cheat Sheet / Secrets Management Cheat Sheet:** revocation/lifecycle, session/token protection, and client secrets.
