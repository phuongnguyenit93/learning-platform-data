# Refresh Token Revocation

A **refresh token** allows a client to request a **new access token** from the authorization server (AS) within the granted authorization scope without repeating the full user authentication flow every time an access token expires. Precisely because it can extend access duration, a refresh token is a **sensitive credential**: if stolen, an attacker can attempt to mint many new access tokens even after the old access token has expired.

**Refresh token revocation** is the act of making the authorization server **stop accepting that refresh token to issue subsequent tokens**, even before the token reaches its expiration timestamp. Depending on the model, the operation must also invalidate the **grant, login session, entire refresh token family**, and/or related access tokens. The most critical part is **invalidating it on the AS side and ensuring the token endpoint rejects future uses**; deleting a token string from a browser is merely a client-side action.

This lesson belongs to the **Refresh token** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Within the secure trust model and token lifecycle, it connects revocation with JWTs, opaque tokens, access tokens, refresh tokens, OAuth 2.0/OIDC, issuance, claim checks, scopes, audiences, storage, and preventing token theft or replay.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain refresh tokens, usage rights, and why revocation must occur on the authorization server side.
2. Distinguish **deleting a token on the client**, **revoking one refresh token**, **revoking a token family**, **revoking a grant**, and **terminating a user session**.
3. Describe the OAuth 2.0 Token Revocation Endpoint per RFC 7009, including interface-level idempotency and response information limits.
4. Distinguish the impact of refresh token revocation on the validity of already-issued **self-contained JWT access tokens** and **opaque access tokens**.
5. Design **refresh token rotation**, reuse detection, and responses when an old token is replayed.
6. Store token state and traces securely using a hash/HMAC of the token value rather than logging raw tokens.
7. Handle **concurrency, retries, timeouts, logout, password changes, client privilege removal**, and database errors by failing closed.
8. Create Java/Spring test scenarios, negative test matrices, and incident-response workflows for compromised tokens.

## 2. Reviewing the role of refresh tokens

OAuth 2.0 separates the purposes of multiple credential types:

| Type | Where it is used | Purpose | Impact if stolen |
| --- | --- | --- | --- |
| **Access token** | Resource server/API matching audience | Access resources per scope and policy | Can call APIs while the token remains accepted |
| **Refresh token** | **Token endpoint of the AS** | Request new access tokens within grant bounds | Can sustain access by refreshing |
| **OIDC ID token** | OIDC client/relying party | Present identity authentication results | Can leak claims or be misused if system suffers token confusion |
| **Authorization code** | Token endpoint, during code exchange | Exchange for tokens per client/PKCE binding | Risk of unauthorized exchange if bindings are broken |

A refresh token is **not** a credential to send to business APIs:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<ILLUSTRATIVE_REFRESH_TOKEN>
```

In practice, the token endpoint must also verify **client identity/binding** per client type and registered authentication method; the request above illustrates only the body. Never send a refresh token to `GET /api/orders` or any resource server instead of an access token.

An access token can be a **self-contained JWT** (usually verified locally by the resource server for signature and claims) or an **opaque/reference token** (usually verified via lookup/introspection). A refresh token can also take multiple formats, yet the **client must treat it as an undecodable secret**. Even if a refresh token looks like a JWT, the AS still needs a reliable mechanism to determine whether the token **has been revoked**.

### 2.1. Why do refresh tokens carry special risk?

An access token may live briefly, such as 10 minutes. A refresh token may have a longer lifecycle to sustain an application session. If an attacker obtains a valid refresh token, they can request new access tokens right after the current access token expires, **unless** AS detection/revocation or a sender-constraining mechanism blocks them.

Therefore, treat a refresh token as a **privilege to mint future credentials**, not as a convenient cache for access tokens.

### 2.2. "Logging out" and "revoking a refresh token" are not synonymous

An application can delete a refresh token from memory or storage when a user clicks Logout. That **does not** invalidate copies an attacker captured earlier. Only the AS or an AS-trusted state mechanism can stop those copies from using the token endpoint.

Depending on OIDC flows and SSO architecture, ending an identity provider login session, logging out of one client, and revoking refresh tokens also have **different impact scopes**. Business requirements must be defined explicitly rather than using one shared `logout=true` flag for every case.

## 3. Identifying the exact target to revoke

Not every system defines "revoke token" at the same granularity. A revocation command needs an explicit **scope**:

| Scope | What is invalidated | Example use case |
| --- | --- | --- |
| **One specific refresh token** | That token value can no longer exchange for tokens | Closing a single suspected exposed credential |
| **Refresh token family** | Entire chain of tokens descended from the same rotation lineage | Detecting replay of an old refresh token |
| **An authorization grant** | Client permissions granted in a specific authorization/session | User revokes access for an application |
| **One session on a device** | Credentials bound to that session/device | "Log out this device" |
| **All user sessions with one client** | Multiple grants/token families of the same client | "Log out all devices for this app" |
| **All grants of a user** | Multiple clients/devices per emergency policy | Locking an account or handling a severe incident |
| **Credentials of a client/service** | Grants associated with a revoked or disabled client | Client secret exposed, client blocked |

**Revoking an already-rotated refresh token does not necessarily invalidate the newest refresh token in the same family** if the system only marks a single record. When the goal is ending a session, trace to the active **family/grant/session** and revoke at the proper scope.

Conversely, a user clicking logout on a phone does not necessarily want to log out of their laptop as well. The system should make the revocation scope clear to users and administrators.

### 3.1. Grant and family: two related yet distinct concepts

A **Grant** is the OAuth authorization issued by the AS for a client/subject/resource/scope; a **token family** is the chain of consecutive refresh tokens originating from a grant or session under a rotation policy.

```text
Authorization grant G-42
  Client: mobile-app
  Subject: user-42
  Resource: orders-api
  Approved scope: orders:read
  Session/device: device-A

Refresh token family F-42:
  RT1 --rotate--> RT2 --rotate--> RT3 (current active)
```

If RT1 was already used to generate RT2, RT1 must **never be usable to mint additional tokens**. When RT1 reappears, it may indicate an old token was copied; reuse detection policy can revoke **all of F-42**, not just RT1. If G-42 is revoked, every family attached to that grant becomes invalid.

## 4. When must refresh tokens be revoked?

### 4.1. Common triggers

1. **User logs out:** revoke the grant or family for the logging-out session/device.
2. **"Log out all devices":** revoke grants/families scoped to the user and application; can broaden per account policy.
3. **Refresh token reported lost/suspected stolen:** revoke the token/family, typically investigating related tokens.
4. **Post-rotation reuse detected:** treat as a potential attack signal; revoke the family per policy.
5. **Password change/credential reset:** decide whether to revoke prior sessions, especially if account compromise is suspected.
6. **Account locked, deleted, or eligibility lost:** stop issuing new tokens to an invalid subject.
7. **User withdraws consent or client privileges:** revoke the related grant rather than merely deleting UI tokens.
8. **Client disabled or secret/key exposed:** prevent related refresh grants from continuing to be used.
9. **Elevated risk:** stolen device, anomalous activity, failed step-up policy.
10. **Session reaches absolute expiry or prolonged inactivity:** AS renders tokens/sessions unusable automatically.

### 4.2. Not every permission change requires locking all sessions

If a user loses `payments:refund`, the AS must ensure **new** access tokens no longer carry that permission. For permissions with immediate impact, the RS also needs a strategy for **current permission checks or revoking unexpired access tokens**. Refresh token revocation scope should match risk, rather than wiping all devices by default when policy only withdraws one scope.

### 4.3. Expiration does not replace revocation

A refresh token may have:

- **Absolute expiration**: after a timestamp, the grant/refresh token can no longer be renewed.
- **Inactivity expiration**: the refresh token is invalidated if unused for a specified period.
- **Policy expiration**: user/client locked, consent invalidated, or re-authentication required.

Reaching expiration causes tokens to be rejected; **proactive revocation**, however, handles invalidation **before expiration**. Never lower TTLs alone while skipping revocation design.

## 5. RFC 7009 — OAuth 2.0 Token Revocation

**RFC 7009** defines how a client asks the AS to revoke a token via the **revocation endpoint**. The AS processes the token on the backend, updates issuance state, and returns an appropriate response. This endpoint must be accessed over TLS, and the client must comply with AS authentication/binding requirements.

### 5.1. Example revocation request

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <ILLUSTRATIVE_CLIENT_AUTH>

token=<ILLUSTRATIVE_REFRESH_TOKEN>&token_type_hint=refresh_token
```

Values in angle brackets are **unusable placeholders**, not credentials. Using `Basic` illustrates only **one** confidential-client authentication method; real deployments may use `private_key_jwt`, mTLS, or another registered mechanism. Public clients without client secrets must be bound/handled per policy and specification rather than faking a secret.

Parameters:

| Field | Meaning |
| --- | --- |
| `token` | Token value the client wants to revoke; required parameter |
| `token_type_hint` | Lookup hint, e.g., `refresh_token`; **does not** prove token type by itself and is optional |
| Client credentials/binding | Ensures the request belongs to the right client with matching revocation rights |
| HTTPS/TLS | Reduces token exposure risk while sent to the AS |

Never call the revocation endpoint via GET with the token in the URL. Never send tokens in query strings or log this endpoint's request bodies.

### 5.2. Response on successful revocation

A typical response:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

Key point: per RFC 7009, the AS returns **HTTP 200** for a validly processed revocation request **even when the supplied token is invalid**, so it does not disclose whether a token exists/is valid.

Thus:

- **HTTP 200 does not prove the token previously existed or was valid.**
- The revocation endpoint should exhibit **idempotent** behavior from the client's perspective: resending an already-revoked token neither creates a new grant nor leaks internal state.
- Unauthenticated or malformed requests may still receive **OAuth error codes**. Do not treat "every request must always return 200" as correct.
- `token_type_hint` is only a hint; the AS must independently determine the token and revocable scope.

### 5.3. AS must verify revocation authority

The AS must not let one client guess or learn another client's token and arbitrarily revoke that party's grant without authorization. Verify:

1. Client identity or client binding per client type.
2. Whether the token is managed by the AS and belongs to a client/grant the request is authorized to affect.
3. The defined revocation scope (token, family, grant, or session).
4. That state updates **commit durably** before returning success when a valid token is revoked.
5. Responses never leak tokens or clues helping guess token values.

For unknown tokens or tokens outside authorized scope, the AS must still respond per spec/protocol without creating an **oracle distinguishing other people's tokens**.

### 5.4. Does revoking a refresh token cascade to access tokens?

RFC 7009 describes handling related tokens belonging to the same authorization grant. When revoking a refresh token and the AS supports revoking access tokens, the AS **should** invalidate related access tokens per spec recommendations; however, **how fast revocation becomes visible at resource servers depends on architecture**.

Separate three steps:

1. **Stop new issuance:** token endpoint rejects the revoked refresh token.
2. **Mark related access tokens revoked at the AS:** persist state, token list, or related session.
3. **Ensure RS enforces revocation:** resource servers can use introspection, denylists/sessions, or another mechanism rather than relying solely on JWT signatures and `exp`.

**Do not assume a 200 from the revocation endpoint immediately invalidates every issued JWT access token across all APIs.** If an RS does not consult revocation state, unexpired JWTs may still be accepted.

## 6. Token endpoint after a refresh token is revoked

A client that still tries using an old refresh token after a successful revocation:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REVOKED_TOKEN>
```

The token endpoint must check state and **issue no new access token**. A standard OAuth response for an invalid refresh token is:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

`invalid_grant` can represent an invalid, expired, revoked refresh token or one not belonging to the right grant/client; internal reasons need not be exposed to the client.

Note the distinction:

- **`invalid_grant`:** refresh token/grant is no longer valid.
- **`invalid_client`:** client authentication failed where applicable.
- **Server/state-store failure:** must not "temporarily allow through" and issue tokens; respond per appropriate technical error contract.

From a UX standpoint, clients should **delete unusable local credentials and restart the authorization/login flow** upon receiving `invalid_grant`, rather than looping refreshes infinitely.

## 7. State model for effective revocation

The AS needs a server-side source of truth for valid tokens/grants:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Refresh token issued
    ACTIVE --> ROTATED: Valid use for rotation
    ACTIVE --> REVOKED: Logout / withdrawal / incident
    ACTIVE --> EXPIRED: Expired
    ROTATED --> REUSE_DETECTED: Old token reappears
    REUSE_DETECTED --> FAMILY_REVOKED: Per response policy
    REVOKED --> [*]
    EXPIRED --> [*]
    FAMILY_REVOKED --> [*]
    ROTATED --> [*]: Only the new token in family is usable
```

This is a conceptual diagram; in implementation, `ROTATED` old token records can be **kept as traces** until the family expires to detect reuse. Never immediately delete consumed records if policy requires detecting copied tokens.

### 7.1. Grant state and token state are two layers

A consistent model:

```text
GRANT:
  ACTIVE | REVOKED | EXPIRED | SUSPENDED

REFRESH_TOKEN_RECORD:
  ACTIVE | ROTATED | REVOKED | EXPIRED

TOKEN_FAMILY:
  ACTIVE | REVOKED
```

Allow refreshing only when **all necessary conditions** hold:

```text
canRefresh =
    grant.status == ACTIVE
    AND family.status == ACTIVE
    AND refreshRecord.status == ACTIVE
    AND refreshRecord.expiresAt > now
    AND grant.absoluteExpiresAt > now
    AND clientBindingValid
    AND senderConstraintValidIfRequired
    AND subjectAndCurrentPolicyAllowRefresh
    AND requestedScopesWithinApprovedGrant
```

If the state source is unreadable, the result is **issue no new token**. Never cache `"ACTIVE"` state indefinitely or infer validity from a refresh JWT's signature while unable to check revocation status.

### 7.2. Illustrative database table design

```text
oauth_grant
  id
  subject_id
  client_id
  session_id
  resource_ids / approved_scopes
  status
  created_at
  absolute_expires_at
  revoked_at
  revoked_reason
  version

refresh_token_family
  id
  grant_id
  current_token_record_id
  status
  created_at
  expires_at
  revoked_at
  version

refresh_token_record
  id
  family_id
  token_digest (UNIQUE)
  parent_record_id (nullable)
  status
  issued_at
  expires_at
  rotated_at
  revoked_at
  client_binding_reference
  sender_key_thumbprint (nullable)
```

Column names are examples only. Never store **immediately usable raw refresh tokens** in the database solely for lookup. Store a **lookup-derived value** (hash/HMAC) and necessary metadata per data-protection/retention policies.

If using self-describing tokens like JWTs as refresh tokens, the `exp` claim or signature **is insufficient to prove it has not been revoked**. Match `jti`/grant/family or equivalent identifier against trusted server state; never rely on pure "offline" verification at the token endpoint to keep issuing tokens.

## 8. Secure refresh token storage

### 8.1. Generate random, unpredictable tokens

For opaque refresh tokens, the AS should use a **cryptographically secure random number generator** with sufficient entropy per risk model. Avoid:

- Sequential strings or user IDs as tokens.
- Predictably assembled `UUID`/timestamps without evaluating entropy.
- JWTs carrying passwords, recovery codes, private keys, or secrets in the payload.
- Reusing an access token string verbatim as a refresh token.

Clients must receive token values only over **TLS channels** and store them via mechanisms suited to the application type.

### 8.2. Store only a token digest if recovering the raw token is unnecessary

One implementation approach:

```text
rawRefreshToken = cryptographicallySecureRandomBytes()
refreshTokenToClient = BASE64URL(rawRefreshToken)
lookupDigest = HMAC-SHA256(serverLookupKey, refreshTokenToClient)

database stores:
  lookupDigest
  family_id, grant_id, client_id
  status, expires_at, rotated_at

database and logs do NOT store rawRefreshToken
```

**HMAC** with a dedicated key provides stable lookups and reduces the risk of someone with a database snapshot probing token values, provided the key is protected. For **genuinely random, high-entropy** tokens, an appropriate cryptographic hash can also be a choice; never mechanically apply slow password hashing to every token without considering entropy and lookup needs.

Never log input before computing the digest. Prevent DTO `toString()` methods or exceptions from dumping tokens to logs. The digest/HMAC output can still act as a tracking identifier, so log it only when approved by need.

### 8.3. Client-side refresh token storage

| Client type | Protection principles |
| --- | --- |
| Backend/confidential client | Keep tokens in server-side secret/session stores with restricted read access |
| BFF for web applications | Refresh tokens on server; browser holds only secure session cookie (`Secure`, `HttpOnly`, `SameSite` per architecture) |
| SPA/public browser client | Weigh XSS and token theft risks; enforce provider policies, rotation, or sender constraints where appropriate |
| Mobile native app | Use OS-supported secure storage; avoid backups/logs/crash reports |
| CLI/desktop | Use appropriate keychain/credential store, restrict access permissions, and provide logout/revoke |

**`HttpOnly` cookies do not make apps immune to CSRF** and do not completely prevent XSS from executing requests on the user's behalf. Design CSRF/SameSite/CORS, cookie scoping, and client defenses properly.

## 9. Refresh token rotation

**Rotation** is the technique where the AS issues a **new** refresh token when the client validly uses the current refresh token; the **old refresh token is marked used and can no longer refresh further**.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant DB as Refresh token store
    C->>AS: POST /token with RT-1
    AS->>DB: Lock family, check RT-1 ACTIVE and grant ACTIVE
    DB-->>AS: Allow rotation
    AS->>DB: Mark RT-1 ROTATED, store RT-2 ACTIVE
    DB-->>AS: Commit succeeded
    AS-->>C: New access token + RT-2
    C->>AS: POST /token with RT-2
    AS->>DB: RT-2 ACTIVE; rotate to RT-3
    AS-->>C: New access token + RT-3
    Note over C,AS: RT-1 and RT-2 are no longer current refresh tokens
```

A family forms the chain:

```text
RT-1 (ROTATED) -> RT-2 (ROTATED) -> RT-3 (ACTIVE)
```

If an attacker pulls RT-1 from storage or logs and reuses it, that is suspicious: **RT-1 was already consumed**. Even though the AS cannot be sure who the attacker is, the AS can detect the anomaly and **revoke the entire family** so even RT-3 cannot issue new tokens.

### 9.1. Rotation and reuse detection are distinct

| Mechanism | Job | Without it |
| --- | --- | --- |
| **Rotation** | Old token cannot be reused after successful refresh | One refresh token can be used repeatedly until expiration |
| **Reuse detection** | Recognizes when a rotated token is used again | AS might only return an error for old RT without knowing the family was copied |
| **Family revocation** | Invalidates newest token and any remaining valid branches | Attacker holding the new RT can keep using it |
| **Sender constraint** | Requires token presenter to prove possession of bound key/credential | Copying the token string alone may suffice to refresh if bearer |

Under OAuth 2.0 Security Best Current Practice (RFC 9700), public clients using refresh tokens must be protected by **sender-constraining or refresh token rotation** to detect/prevent replay per supported model. Each mechanism carries tradeoffs and **does not replace** revoking grants on logout or incidents.

### 9.2. When reuse is detected, what scope should be revoked?

A strict policy typically:

1. Looks up the token digest in server data.
2. Identifies the record in `ROTATED`/consumed state.
3. Identifies the related family/grant and ensures proper client binding.
4. **Revokes the active family** (or grant per policy) inside a safe transaction.
5. Issues no access/refresh tokens for the suspicious request.
6. Records a security event without raw tokens, notifying/requiring reauthentication where appropriate.
7. Reviews the state of access tokens issued from the family and options to block them early at RSes.

**Do not treat every invalid token request as "reuse detected."** Nonexistent random tokens, wrong-client tokens, expired tokens, and logout-revoked tokens must be classified separately to avoid false incidents or letting an attacker use an unknown token to trigger revocation of someone else's session.

### 9.3. Network retries and false-positive errors

Suppose a client sends RT-1, the AS commits rotation to RT-2, yet the response drops on the network. Unaware of RT-2, the client resends RT-1. Naive reuse detection treats this as replay and revokes the family.

This is a **tradeoff between security and availability**. Some systems design **retry/idempotency windows tightly bound to client and sender proof** to reduce false positives; such exceptions require risk analysis, race testing, and must never turn old tokens into freely reusable tokens. Without safe idempotent retries, the simpler choice is rejecting the refresh and requiring re-login.

Never allow both RT-1 and RT-2 to remain valid during a long "grace period," as that undermines rotation's goal.

## 10. Concurrency: never issue two token branches

A common error in distributed ASes:

```text
Request A reads RT-1.status = ACTIVE
Request B reads RT-1.status = ACTIVE
Request A creates RT-2 and marks RT-1 ROTATED
Request B creates RT-3 and also marks RT-1 ROTATED
Result: two refresh token branches may remain valid.
```

Merely checking `if (token.isActive())` in application memory is **insufficient** across multiple nodes. State updates must be **atomic** via transactions, row locks, optimistic concurrency/CAS, or equivalent designs.

### 10.1. Critical invariant

In a **one active refresh token per family** model:

```text
For each active token family:
  numberOfActiveRefreshTokens <= 1

And:
  an ACTIVE token can be consumed for rotation at most once
  a REVOKED grant can never issue another access/refresh token
  a ROTATED token cannot create another child grant
```

These conditions must be enforced at the database/store or a synchronization component **shared across all AS nodes**, not merely tested via single-instance API calls.

### 10.2. Example of atomic state transition

```sql
-- Illustrative protection step; actual SQL depends on database.
UPDATE refresh_token_record
SET status = 'ROTATED', rotated_at = CURRENT_TIMESTAMP
WHERE id = :record_id
  AND status = 'ACTIVE';

-- Proceed ONLY when affected_rows == 1.
-- Family locking, minting new RT, and committing must be
-- coordinated within the same transaction/consistency boundary.
```

If `affected_rows = 0`, **never** proceed to issue new tokens. Re-read state safely to determine whether it was a duplicate request, revoked token, expired token, or suspected reuse.

### 10.3. Logout racing with refresh

Two nearly simultaneous requests:

1. Client A calls `/token` to exchange a refresh token.
2. Client/user calls `/revoke` or Logout.

Requirement: once revocation commits, **no further tokens may be issued from the revoked grant**. Designs should lock/compare-and-set on the **grant/family**, not only the token record, establishing a linearizable order (*linearization point*) between refresh and revoke.

If refresh completes **before** revoke, the response may be in flight; AS and RS need policies for the newly issued access token. If revoke completes **before**, refresh must be rejected. Never rely on HTTP request arrival time as sole proof of execution order.

## 11. Java/Spring: example refresh token revocation service

The code below illustrates **AS-side gating**, not a standalone OAuth server framework. Interfaces such as `RefreshTokenStore`, `GrantStore`, `AuthenticatedClient`, and `TokenDigest` are hypothetical components requiring real implementation, transaction tests, and client binding checks.

### 11.1. An idempotent revocation service that does not log tokens

```java
@Service
public class RefreshRevocationService {
    private final RefreshTokenStore refreshTokens;
    private final GrantStore grants;
    private final TokenDigest digests;
    private final SecurityAudit audit;

    // Constructor injection omitted.

    @Transactional
    public void revokeRefreshToken(
        String rawRefreshToken,
        AuthenticatedClient caller
    ) {
        // Do not log rawRefreshToken, request body, or token digest.
        String digest = digests.hmac(rawRefreshToken);

        // Store must guarantee consistent lookup and locking.
        Optional<RefreshTokenRecord> found =
            refreshTokens.findByDigestForUpdate(digest);

        if (found.isEmpty()) {
            return; // Avoid creating an oracle revealing token existence.
        }

        RefreshTokenRecord record = found.get();
        if (!record.belongsToClient(caller.clientId())) {
            return; // Do not reveal another client's token state.
        }

        Grant grant = grants.findByIdForUpdate(record.grantId())
            .orElseThrow(IllegalStateException::new);

        if (!grant.belongsToClient(caller.clientId())) {
            return;
        }

        if (grant.isActive()) {
            grant.revoke("CLIENT_REQUEST");
            grants.save(grant);
            refreshTokens.revokeFamily(record.familyId());
            audit.record("REFRESH_GRANT_REVOKED",
                         grant.safeAuditReference(), caller.clientId());
        }
    }
}
```

**Intent of the code:** make the **grant/family unusable by the token endpoint**, rather than merely deleting a token string. In this example, revocation scope is **grant/family**, not just one record. Another implementation might choose a narrower scope if contract permits; document it clearly.

**Mandatory implementation details:**

- `caller` must be authenticated/bound per client type and policy. Never trust a body-claimed `client_id` unless verified by AS public/confidential client rules.
- `hmac` uses a dedicated lookup key from a secret manager; never use a secret that gets logged.
- Locks and updates must be consistent across multiple AS nodes; `revokeFamily` and `grant.revoke` should reside within one consistency boundary.
- The endpoint returns success only after durable updates commit. If the datastore fails, never pretend revocation succeeded.
- Revoking an old token must still be able to locate the **active family** per policy, preventing a rotated record from becoming a bypass.
- Security audits record only **safe references** and reason codes, never raw refresh tokens, access tokens, or excessive identifying data.

### 11.2. Revocation endpoint: do not invent a non-standard protocol

When using Spring Authorization Server or an equivalent OAuth server library, **configure the framework's revocation endpoint** and add required transactions/policies. There is no need to rebuild request parsing, client authentication, and response handling already provided.

Controller pseudocode to illustrate boundaries:

```text
POST /oauth2/revoke
    validate form request and client binding
    if malformed/unauthorized:
        return OAuth protocol error

    revoke on trusted server-side store
    if store update fails:
        return appropriate server error (not false success)

    return HTTP 200 without exposing token state
```

Never add a debug response like `{"was_valid": true, "user": "..." }`; doing so turns the revocation endpoint into a lookup oracle for other users' tokens.

## 12. Java/Spring: detecting reuse in the refresh flow

In a rotation-enabled application, the token endpoint must distinguish **current tokens** from **consumed tokens**. The code below illustrates only the service-layer decision; it is not a complete OAuth Server API.

```java
@Transactional
public RefreshOutcome rotate(
    String rawRefreshToken,
    AuthenticatedClient caller
) {
    String digest = digests.hmac(rawRefreshToken);
    Optional<RefreshTokenRecord> found =
        tokens.findByDigestForUpdate(digest);

    if (found.isEmpty()) {
        return RefreshOutcome.invalidGrant();
    }

    RefreshTokenRecord old = found.get();
    if (!old.belongsToClient(caller.clientId())) {
        return RefreshOutcome.invalidGrant();
    }

    Grant grant = grants.findByIdForUpdate(old.grantId())
        .orElseThrow(IllegalStateException::new);
    TokenFamily family = families.findByIdForUpdate(old.familyId())
        .orElseThrow(IllegalStateException::new);

    if (!grant.isActive() || !family.isActive()) {
        return RefreshOutcome.invalidGrant();
    }

    // Evaluate reuse only after confirming record belongs to the right client/grant.
    if (old.isRotated()) {
        family.revoke("REFRESH_REUSE_DETECTED");
        families.save(family);
        audit.record("REFRESH_REUSE_DETECTED",
                     grant.safeAuditReference(), caller.clientId());
        return RefreshOutcome.invalidGrant();
        // Return result; DO NOT throw here if throwing rolls back the revocation.
    }

    if (!old.isActive()
            || old.isExpired()
            || !senderBinding.matches(old, caller)
            || !grantPolicy.allowsRefreshNow(grant, caller)) {
        return RefreshOutcome.invalidGrant();
    }

    String nextRaw = secureTokenGenerator.generate();
    RefreshTokenRecord next = RefreshTokenRecord.active(
        family.id(), grant.id(), old.id(),
        digests.hmac(nextRaw), grant.refreshTokenExpiry()
    );

    old.markRotated();
    tokens.save(old);
    tokens.save(next);
    family.setCurrentTokenRecordId(next.id());
    families.save(family);

    return RefreshOutcome.success(nextRaw, grant.approvedScopes());
}
```

**Critical design notes:**

- The code relies on **family/grant locking** or equivalent atomic updates, and assumes at most one `ACTIVE` token per family.
- **Revoking the family on reuse must commit**; throwing an exception that causes transaction rollback leaves the "revocation" purely in memory. The snippet returns `RefreshOutcome.invalidGrant()` so the transaction can commit the state change.
- Do not rely solely on `old.status=ROTATED` if the record no longer belongs to the right client/grant or had another revocation cause; reuse policies must prevent false alarms and abuse.
- The token response containing `nextRaw` must be sent **only after commit**. If generating/signing the access token fails post-commit, retry/idempotency policy or re-login is needed—never fall back to accepting the old RT.
- `grantPolicy` must check client, subject, scope, audience, session, and current revocation status.
- `senderBinding` must verify actual proof if the token is sender-constrained (e.g., mTLS/DPoP per profile), not merely a client-supplied string.

In production, prefer a battle-tested OAuth framework over building a token endpoint from scratch, keeping state/rotation rules inside properly transacted components.

## 13. Combining revocation with JWT access tokens and opaque access tokens

A common misconception: "once the refresh token is revoked, the old access token automatically expires." This is **not always true**.

### 13.1. Self-contained JWT access tokens

JWT access tokens typically carry `iss`, `aud`, `exp`, `scope`, and a signature. An RS can verify the token **locally** with a public key:

```mermaid
sequenceDiagram
    participant User as Client
    participant AS as Authorization Server
    participant API as Resource Server
    User->>AS: Revoke refresh token / grant
    AS->>AS: Mark grant REVOKED
    AS-->>User: Revocation success
    User->>API: Send previously issued access JWT
    API->>API: Verify only signature, iss, aud, exp
    Note over API: No grant-status lookup: JWT may still pass validation
    API-->>User: Depending on RS policy, may remain unaware of revocation
```

To block access JWTs early, add one or more mechanisms:

- Short access token TTLs to bound the remaining validity window.
- Denylist by `jti` or session/grant reference inside the token.
- Session version or grant state lookup from a trusted source.
- Current policy checks at sensitive endpoints.
- Introspection/revocation-event feeds with controlled caching/invalidation.

**Do not** treat a valid signature as proof the refresh grant is still active. Conversely, do not assume every JWT must call the AS on every request; verification depth depends on revocation policy and acceptable latency.

### 13.2. Opaque/reference access tokens

With opaque access tokens, the RS typically sends the token to a trusted introspection endpoint and receives metadata such as `active`, `scope`, `aud`, and `exp`. If the AS invalidated related access tokens, introspection can reflect `active=false`.

However:

- Introspection caches have TTLs, so revocation is not necessarily visible **instantly**.
- `active=true` does not replace validating audience, scope, client/subject context, and resource permissions.
- The AS must maintain links between grants, refresh token families, and access tokens to know which tokens to block.
- The RS must **fail closed** when mandatory checks cannot be verified; never grant access on introspection timeouts.

### 13.3. Token audience and scope remain independent

Suppose an access token was issued for `orders-api` with scope `orders:read`. When the user logs out, the AS revokes the session's refresh token. If Orders API does not yet know the revocation status, the old access token might still work until expiration. However, **Payments API must still reject this token due to wrong audience**, regardless of whether the refresh token is valid.

Token revocation **does not replace** `iss`, `aud`, `exp`, token type, scope, subject, and resource policy checks. Those control layers address different risks.

## 14. Logout, consent withdrawal, and OIDC sessions

### 14.1. Single-device logout

A secure logout flow for the current device may:

1. Client sends a logout request over a protected channel authenticating the current session.
2. Backend identifies the device's exact grant/session/family (never trusting an arbitrary user ID from the body).
3. AS/authorization backend revokes the matching family/grant.
4. Client clears local credentials and session cookies per design.
5. RS handles unexpired access tokens per existing revocation policy.

If the client deletes the refresh token locally without calling the AS, stolen copies **do not automatically lose validity**.

### 14.2. All-device logout

This requirement has a broad scope: locate and revoke all families/grants belonging to the user per product contract. A consistent mechanism is needed so no session is missed across nodes/partitions, alongside strong enough authentication that an attacker cannot easily "log out someone else's entire account."

In multi-client applications, "all devices of App A" and "all sessions across the entire SSO system" **are not necessarily the same operation**.

### 14.3. OIDC logout differs from token revocation

OIDC has identity provider and client session-management/logout mechanisms (depending on profile, such as RP-Initiated Logout or Back-Channel Logout). **Revoking a refresh token** prevents the refresh grant from minting new tokens; **logging out of IdP/RP sessions** handles login state across participating parties.

An application may need to perform **both** depending on the goal. Never conclude that calling the RFC 7009 revocation endpoint automatically clears all session cookies, all ID tokens, and the entire SSO session.

### 14.4. On password change

A password change can be a legitimate account-owner action or recovery after compromise. A policy may:

- Keep the current session while requiring step-up.
- Revoke other sessions except the one that just changed the password.
- Revoke all refresh grants and require re-login.
- For post-attack recovery, revoke/assess already-issued access tokens.

Decisions must be **explicitly designed and communicated**; never assume a password change automatically expires all access JWTs if the RS lacks state checks.

## 15. Sender-constrained refresh tokens and anti-replay

A **bearer** refresh token can be used by anyone holding its value within grant boundaries. Beyond rotation, systems can enforce **sender-constraining**:

- **mTLS**: binds credentials/tokens to a client certificate per profile.
- **DPoP**: the client proves possession of a key via a signed proof tying the request to the bound key, per token endpoint/AS requirements.

This layer **mitigates replay risks from copying the token string alone**, yet is not an absolute shield: client keys can be exposed, devices can be compromised, and proofs must be validated against replay properly.

| Threat | Rotation | Sender constraint | Revocation |
| --- | --- | --- | --- |
| Old RT reused after rotation | Can detect | Can block holders lacking the key | Blocks continuation within scope |
| Active RT stolen | Can detect upon later contention/reuse | Reduces usability from other devices | Blocks token/family once detected |
| Client logs out | Does not replace logout | Does not replace logout | **Required** to revoke grant/family per policy |
| User loses business permissions | New tokens still check policy | Does not decide permissions | Revokes grant or enforces dynamic permission checks |
| Already-issued JWT access token | Does not auto-invalidate | Applies only if access token is also bound | Requires RS visibility into revocation |

Never arbitrarily use `jti`, IP address, User-Agent, or device fingerprints as sender proof. IPs/UAs can change or be spoofed; `jti` is only an identifier, **not automatic anti-replay**.

## 16. Detecting and handling stolen refresh tokens

### 16.1. Warning signs

- An already-rotated refresh token is re-presented.
- Refreshes occur from a client/device context inconsistent with sender binding.
- Unusual spikes in `invalid_grant` following a successful refresh.
- A refresh token appears in logs, crash reports, URLs, support tickets, or unauthorized stores.
- Abnormally high access token issuance rates, or requested scopes/resources deviating from behavior patterns.
- User reports a lost device or unauthorized login.

Do not conclude an attacker definitely exists merely from an IP change or one network retry. Combine signals and design responses that limit unintended disruption.

### 16.2. Incident response procedure

1. **Stop the leak source**: stop logging raw tokens, fix leaky client storage or endpoints.
2. **Isolate credentials**: identify grants/families/sessions using protected server data without copying raw tokens into tickets.
3. **Revoke appropriately**: revoke affected refresh token families or grants; if severe, log out all sessions per procedure.
4. **Handle issued access tokens**: determine early-blocking options at RSes or the remaining exposure window.
5. **Assess API activity**: query audit metadata by grant/session/request ID and inspect anomalous actions.
6. **Protect the user**: require reauthentication/step-up, notify, and restore sessions per policy.
7. **Clean up leaked data**: quarantine and purge copies in logs/backups per security/legal procedures.
8. **Remediate and regression-test**: add rotation/reuse/concurrency tests, check revocation latency, and monitor for recurrence.

**Note:** revoking a token does not mean all copies were erased. Security is achieved when the **AS rejects old credentials** and **RSes can block related access tokens** at the required assurance level.

## 17. Observability and auditing without exposing refresh tokens

An audit event should describe **what happened**, without containing credentials:

```json
{
  "event": "refresh_token_family_revoked",
  "grant_ref": "safe-grant-reference",
  "family_ref": "safe-family-reference",
  "client_id": "mobile-app",
  "reason_code": "REFRESH_REUSE_DETECTED",
  "result": "SUCCESS",
  "request_id": "request-example-42"
}
```

This is **dummy metadata**. `grant_ref`, `family_ref`, and `client_id` must also be protected with restricted read access and retention; never use raw refresh tokens or token digests as public IDs.

**Do not log**:

- `refresh_token` in `/token` or `/revoke` requests.
- `access_token` and `refresh_token` in responses.
- Raw `Authorization`, `Cookie`, `DPoP` headers, or client secrets.
- `exception.toString()`/request dumps if they could carry token bodies.
- Raw tokens for correlation, metric labels, trace baggage, or SIEM search.

Useful reason codes:

```text
REFRESH_GRANTED
REFRESH_ROTATED
REFRESH_EXPIRED
REFRESH_REVOKED
GRANT_REVOKED
REFRESH_REUSE_DETECTED
CLIENT_BINDING_MISMATCH
SENDER_BINDING_FAILED
REFRESH_POLICY_DENIED
REFRESH_STORE_UNAVAILABLE
```

Avoid exposing fine-grained distinctions among internal states to external callers if doing so enables probing other users' tokens. Log exact internal reasons securely while returning generic `invalid_grant` per contract.

## 18. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Client only deletes token from localStorage on logout | Stolen copy can still refresh | Revoke at AS and delete locally |
| Setting `status=REVOKED` on only an old rotated RT | New RT in family remains active | Identify and revoke family/grant at proper scope |
| AS checks only the signature of a refresh JWT | Revoked tokens still accepted | Look up grant/family state on server |
| Revocation endpoint reveals "token existed" | Creates token-probing oracle | Idempotent response per RFC 7009 |
| Allowing client A to revoke client B's tokens | Denial-of-service attack / tenant breach | Check client binding and permissions |
| Not bounding scope on refresh | Client uses refresh to self-escalate permissions | Issue only scopes within AS-approved grant and current policy |
| Not retaining `ROTATED` records for reuse checks | Cannot recognize replayed old tokens | Keep hash/family trace per appropriate retention |
| Two concurrent refreshes pass ACTIVE check together | Creates parallel active token branches | Consistent lock/CAS/transaction |
| Throwing exception inside transaction after marking revoke | Rollback nullifies revocation | Commit revocation decision before returning error to client |
| Allowing unlimited old-token retries "because network is slow" | Defeats rotation | Strict idempotency or require re-login |
| Revoking RT then assuming access JWT auto-expires | API still accepts token until `exp` | Denylist/session/introspection/TTL per requirements |
| Logging raw refresh tokens or `/token` responses | Credentials copied into logging pipelines | Source-level logging allowlist/redaction |
| Store fails so allowing refresh "temporarily" | Issues tokens without checking revocation | Fail closed |
| Password change without deciding session scope | Security expectations unmet | Design and test logout/revoke policy |

## 19. Testing refresh token revocation

### 19.1. Functional and security test matrix

| Test case | Context | Mandatory outcome |
| --- | --- | --- |
| Valid refresh | Active RT, right client, active grant | Issue access token; rotate per policy |
| Revoke current RT | Valid client calls revocation | Subsequent refresh is rejected |
| Revoke twice | Same token, same valid client | Creates no new grant; response leaks no state |
| Revoke nonexistent random token | Client satisfies endpoint requirements | Does not disclose whether token exists; standard response |
| Different client attempts revoke | RT belongs to client A, caller is client B | Does not disrupt grant A; leaks no token info |
| Reuse revoked RT | Token endpoint receives old RT | `invalid_grant`, no new token |
| Expired RT | Past absolute/idle expiry | No new access/refresh token |
| Reuse rotated RT | RT-1 after RT-2 is active | Reuse detection per policy; no token issued |
| Reuse triggers family revoke | RT-1 reappears | RT-2/RT-3 cannot refresh further |
| Concurrent refresh and logout | Two requests on same grant/family | Consistent outcome per commit order |
| Two concurrent refreshes | Same active RT | Must not issue two valid branches against policy |
| Retry after lost response | Old RT already consumed | Reject or safely handle designed idempotency |
| Wrong client binding | RT belongs to another client | Issue no token, leak no state |
| Wrong sender proof | RT bound to another key | Issue no token |
| Store unreachable | Cannot determine grant/RT state | Issue no token |
| User locked before refresh | AS policy denies | Issue no token |
| User withdraws consent | Grant revoked | Issue no token under old scope |
| Refresh requests broader scope | Grant has only `orders:read` | Must not self-expand scope |
| Old JWT access token after revoke | JWT has remaining `exp` | Behavior matches RS revocation policy |
| Old opaque access token after revoke | Introspection/cache | Status reflects revocation within defined latency |
| Logs/audits on revoke or refresh | Test token has sentinel | Raw token absent from any related sink |

### 19.2. Illustrative Java service tests

```java
@Test
void revokedRefreshTokenMustNotIssueNewAccessToken() {
    String raw = "FAKE_RT_SENTINEL_FOR_TEST";
    AuthenticatedClient client = testClient("mobile-app");
    testStore.activeGrantAndRefreshToken(raw, client);

    revocationService.revokeRefreshToken(raw, client);

    RefreshOutcome result = refreshService.rotate(raw, client);

    assertThat(result.isSuccess()).isFalse();
    verifyNoInteractions(accessTokenIssuer);
}

@Test
void reuseOfRotatedTokenMustRevokeFamily() {
    String rt1 = "FAKE_RT_1_TEST_ONLY";
    AuthenticatedClient client = testClient("mobile-app");
    testStore.activeGrantAndRefreshToken(rt1, client);

    RefreshOutcome first = refreshService.rotate(rt1, client);
    assertThat(first.isSuccess()).isTrue();
    String rt2 = first.newRefreshToken();

    RefreshOutcome replay = refreshService.rotate(rt1, client);
    assertThat(replay.isSuccess()).isFalse();

    RefreshOutcome afterRevoke = refreshService.rotate(rt2, client);
    assertThat(afterRevoke.isSuccess()).isFalse();
}
```

Classes/methods here are **illustrative fixtures/abstractions**, not runnable snippets without real dependencies and stores. Unit tests should be paired with database integration tests using locks/transactions and configured OAuth endpoints.

### 19.3. RFC 7009 compliance tests

With **non-production** test clients/secrets:

1. Call `POST /oauth2/revoke` with an active test refresh token, `token_type_hint=refresh_token`.
2. Observe standard success response with **no sensitive token metadata**.
3. Call again with the same token: prior state cannot be inferred from the response.
4. Call the refresh grant with the revoked token: receive `invalid_grant`, no new access token.
5. Test random tokens, tokens belonging to other clients, and requests missing mandatory client auth.
6. Test during a temporary database outage: endpoint does not report false success, and token endpoint issues nothing when unable to check state.
7. Verify access tokens issued before revocation: for JWT/opaque, outcomes must match the **committed revocation policy**.

To measure **effective revocation latency**, measure from revocation commit until resource servers reject related access tokens as required—not merely the status code returned by the AS.

### 19.4. Multi-node concurrency tests

Simulate two refresh requests using the same RT across **two different AS instances**. Verify:

- Only one execution is allowed to consume the ACTIVE RT.
- Never two active token records in the same family when design requires one.
- When one request is flagged as reuse, family revocation commits and applies to every node.
- Concurrent revoke and refresh never mint tokens after the grant transitioned to REVOKED.
- Retries after network errors do not bypass state.
- Database failover never restores ACTIVE state from stale replicas violating consistency policy.

A test passing on a single instance **does not prove** a distributed system is free of race conditions.

## 20. Scenario exercises

### Exercise A — Current device logout

A user uses an application on a phone and a laptop. The two devices have two distinct refresh token families. The user clicks **Log out** on the phone.

Determine:

1. Which family/grant must be revoked so the laptop is not unintentionally logged out?
2. Is deleting local credentials on the client sufficient?
3. How are unexpired JWT access tokens on the phone handled?
4. What audit metadata should be recorded without leaking the refresh token?

**Passing criteria:** distinguishes single-device logout from all-session logout; includes server-side action and describes access token revocation latency.

### Exercise B — Replayed refresh token

A family has the chain:

```text
RT-A --rotate--> RT-B --rotate--> RT-C (ACTIVE)
```

The system receives a request using **RT-A**. Describe how to check the record, client binding, reuse detection, and family revocation. Should RT-C still be permitted to mint RT-D?

**Passing criteria:** issues no token from RT-A; if reuse policy signals suspected compromise, RT-C cannot refresh further either. Does not disrupt other clients'/users' families.

### Exercise C — Two concurrent refresh requests

A client sends two requests using RT-X at the same time to two AS nodes. Both nodes read ACTIVE state before updating.

Propose **row locks, compare-and-set, or transactions** to prevent two token branches. Write a concurrent test and verify the active record count per family by querying the test data store.

**Passing criteria:** does not rely solely on `synchronized` on one node; enforces a shared consistency boundary.

### Exercise D — RT revoked yet API still permits

A user reports a lost phone. The AS revokes the refresh grant. An adversary still uses an access JWT with 8 minutes left before `exp` to call `orders-api` and gets 200.

Explain why this **may be an expected consequence of an RS verifying JWTs locally**, not necessarily a broken revocation endpoint. Propose early-blocking strategies and how to measure revocation latency.

**Passing criteria:** distinguishes issuing new access tokens from accepting already-issued access tokens; never claims revoking a refresh token automatically invalidates old JWTs.

### Exercise E — Revocation endpoint leaking state

An API returns:

```json
{
  "token_valid_before_revocation": true,
  "subject": "user-42",
  "client_id": "mobile-app"
}
```

Identify the **token status oracle** risk. Redesign the response per RFC 7009, check client authorization, and log only safe audit metadata at the AS.

**Passing criteria:** does not disclose token existence/validity via standard responses and prevents arbitrary revocation of other clients' tokens.

### Exercise F — Lost response after rotation

The AS commits RT-1 → RT-2, yet the client misses the response and retries RT-1. Discuss two options:

1. Reject the consumed token, potentially revoking the family and requiring re-login.
2. Design a **tightly bound idempotency/retry** mechanism if the product truly requires it, noting attacker abuse risks.

**Passing criteria:** never proposes a blanket grace period for all old bearer tokens without binding, as that undermines rotation/reuse detection.

## 21. Pre-production deployment checklist

- [ ] Refresh tokens are accepted only at the **AS token endpoint**, never at business resource servers.
- [ ] The AS maintains a trusted server-side source of truth for grants, families, tokens, and client bindings.
- [ ] Revocation endpoint follows **RFC 7009**, uses TLS, and verifies client authorization; never discloses whether a token exists.
- [ ] Revocation scopes are clearly defined: single token, family, grant, one device, or all sessions.
- [ ] Client logout performs server-side revocation when needed while clearing client-side credentials.
- [ ] Refresh tokens are generated with a CSPRNG and sufficient entropy; never use predictable values.
- [ ] Stores avoid saving raw refresh tokens unless strictly required; use digests/HMAC and protect lookup keys.
- [ ] Token endpoint validates ACTIVE state, expiry, client, sender constraints when applicable, and subject/grant policies before issuing new tokens.
- [ ] Public clients with refresh tokens apply appropriate replay protection (rotation or sender-constraining per standards/policy).
- [ ] Rotation guarantees old tokens cannot be reused, retains reuse-detection traces, and handles families properly.
- [ ] Refresh/rotation/revocation updates are **atomic** across multiple AS nodes, handling races and retries per policy.
- [ ] When reuse is detected and family revocation is chosen, changes **commit** before returning an error; never rolled back by exceptions.
- [ ] Token responses are sent only after issuance state commits; commit errors never yield valid credentials.
- [ ] Never grant extra scopes or audiences beyond the original grant; verify account/client/consent policies on every refresh as required.
- [ ] Distinguish refresh token revocation results from the validity of already-issued **access JWTs or opaque tokens**; RS has early-blocking options if required.
- [ ] Logout, password change, account lock, and consent withdrawal have clear policies covering revocation scope and SSO/OIDC sessions.
- [ ] Never log raw access/refresh/ID tokens, authorization codes, Authorization/Cookie headers, or token endpoint bodies.
- [ ] Tested `invalid_grant`, reuse, client mismatch, expiry, sender binding, datastore outages, and multi-node concurrency.
- [ ] Monitoring/audits use reason codes and safe references without turning the revocation endpoint into a token oracle.
- [ ] Incident response, revocation propagation, and **revocation latency** measurements are in place.

## 22. Self-check questions

**1. How does revoking a refresh token differ from deleting it on the client?** Revocation causes the AS to reject the credential in the future; client deletion removes only the copy on that device.

**2. Can a refresh token be sent to a resource server like an access token?** No. It is used at the AS token endpoint to request new tokens.

**3. Can a revoked refresh token still be used before its expiration date?** No. Revocation state is checked by the AS independently of expiry.

**4. Why can the revocation endpoint return HTTP 200 for a nonexistent token?** To avoid turning the endpoint into an oracle revealing whether tokens exist or are valid, per RFC 7009.

**5. Does revoking a refresh token automatically invalidate all issued access JWTs immediately?** No. The RS needs a mechanism to learn revocation status or must wait for token expiration per policy.

**6. What is refresh token rotation?** The AS issues a new RT after each valid refresh while invalidating the old RT so the old RT cannot mint more tokens.

**7. What does reuse detection detect?** A **consumed** refresh token being presented again, potentially indicating an exposed copy or unsafe retry.

**8. Why might the entire family be revoked when an old RT is reused?** Because an attacker may already hold a token in the chain; invalidating the family stops minting from the newest token.

**9. What is a token hash/HMAC stored for?** To look up and verify state without storing an immediately usable raw credential.

**10. Can a JWT refresh token be treated as valid solely because its signature and `exp` pass without checking server state?** No, if revocation/rotation guarantees are needed. A signature does not know whether the grant was revoked.

**11. When client credentials are wrong, should the AS return `invalid_grant` or `invalid_client`?** Client authentication failures normally belong to `invalid_client`; invalid refresh tokens/grants belong to `invalid_grant`.

**12. Should the revocation endpoint return JSON describing which user the token belonged to?** No. That leaks token metadata and aids probing; responses must follow standards while internal audits remain protected.

**13. If a client refreshes twice concurrently with the same token, is `synchronized` on one node enough?** No. A shared consistency boundary/transaction across all AS nodes is required.

**14. Does reuse detection prove with certainty that an attacker stole the token?** Not completely. Retries after lost responses can cause false positives; response policy must weigh security and availability.

**15. Is OIDC logout synonymous with RFC 7009 revocation?** No. Logging out IdP/RP sessions and invalidating refresh grants are distinct goals that may need coordination.

**16. Why must scope and audience be checked when issuing a new access token via a refresh token?** Because refreshing does not let a client self-escalate permissions or redirect tokens to resource servers outside what the AS approved.

## 23. Standards references for deeper study

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Refresh Token Grant, client binding, and issuance conditions.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint, `token`/`token_type_hint` parameters, response handling.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking access token status and metadata.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh token protection, rotation/sender-constraining, replay, and grant lifecycles.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** using proof of key possession for sender-constrained tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client authentication and certificate-bound tokens.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer access token risks and protection principles.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token claims and verification at resource servers.
- **OpenID Connect Core 1.0 and related OIDC Logout specifications:** distinguishing refresh grants from identity session states.

**Closing principle:** refresh token revocation must cause the **authorization server to stop issuing new tokens from revoked grants/credentials**, not merely erase token copies on a device. When using rotation, **transition state atomically and detect reuse**; when using self-contained JWT access tokens, **explicitly design how resource servers observe revocation if blocking before `exp` is required**. Revocation is safe only when its scope is clear, raw tokens stay unexposed, races are prevented, and behavior is verified end-to-end from AS to API.
