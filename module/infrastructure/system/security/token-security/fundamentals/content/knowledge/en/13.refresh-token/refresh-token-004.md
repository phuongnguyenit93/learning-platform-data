# Refresh Token Expiry: Refresh Token Validity Lifetime

An application's access token may live for only 5–15 minutes, yet users still expect to continue using the app for days without logging in again every time the access token expires. A **refresh token** meets this need: the client sends the refresh token to the **authorization server (AS)** to request a new access token within the permitted authorization scope. Because refresh tokens generally outlive access tokens, bounding **when a refresh token expires** is a critical security decision.

Suppose a refresh token is stolen on the first day a user logs in. If the token has no time limit, is not revoked, and is not bound to the client, an attacker can keep requesting new access tokens for a very long time. Conversely, if refresh token lifetimes are too short or expiration policies are inconsistent, users may repeatedly be forced to log in even during normal usage.

This lesson belongs to the **Refresh token** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its focus is how to design and enforce **refresh token expiry**, distinguishing it from access token, JWT, and opaque token lifecycles; handling absolute expiry, inactivity expiry, refresh token rotation, revocation, scope/audience limits, OAuth 2.0/OpenID Connect (OIDC), and preventing token theft or replay.

**Core principle:** a refresh token is not permanent access. The AS must verify refresh token validity policies **on every refresh**, even if the token has not been reused, has a valid signature, or the client still holds an application session.

## 1. What is refresh token expiry?

**Refresh token expiry** is the point in time or condition after which the AS **no longer accepts** the refresh token to exchange for a new access token. Conditions may include:

- **Absolute expiry:** the final permitted deadline for refreshing has passed.
- **Inactivity/idle expiry:** no valid refresh token usage has occurred within a specified time window.
- **Grant or policy expiration:** the user withdraws consent, the session/device is revoked, the client is disabled, permissions no longer exist, or the organization requires re-authentication.
- **Token replaced:** under **refresh token rotation**, the old refresh token can no longer be used after a successful exchange.
- **Invalid client evidence:** the token was issued to one client but presented by another, or lacks required sender proof.

Key point: **expiry, revocation, and rotation are distinct mechanisms**. A token may be revoked or already consumed even before reaching its `expires_at` timestamp.

### 1.1. Distinguishing access tokens and refresh tokens

| Aspect | Access token | Refresh token |
| --- | --- | --- |
| Role | Proves permission to access a resource server (RS) per audience/scope | A credential for the client to request new tokens from the AS |
| Recipient | Resource server/API with matching audience | Authorization server, typically at the token endpoint |
| Lifetime | Usually relatively short | Can be longer, determined and bounded by the AS |
| Repeat use | Bearer access tokens are normally used across many API requests until expiration | Depends on design; with rotation, each refresh token exchanges successfully only once |
| Format | JWT or opaque | Typically opaque; may also have another AS-defined structure |
| Revocation | Offline JWTs may need additional mechanisms; opaque tokens can be introspected | AS usually holds grant/state to reject further refreshes |
| Exposure risk | API access using permissions inside the token | Continuous ability to request more access tokens while the refresh window remains valid |

**Do not send refresh tokens to resource servers**, and do not put refresh tokens into the `Authorization: Bearer` header when calling business APIs. Refresh tokens have their own purpose and recipient. Having a valid JWT signature or containing `sub`/`scope` does not make it a different kind of token.

### 1.2. Does OAuth 2.0 require issuing refresh tokens?

**No.** Under OAuth 2.0, whether the AS issues a refresh token depends on the grant, client type, and policy. The AS also has authority to determine the lifecycle and acceptance conditions of refresh tokens. There is no universal OAuth 2.0 TTL such as "every refresh token lives for 30 days."

In particular, **`expires_in` in a token response normally describes the access token's lifetime**, and must not be assumed to be the refresh token's lifetime. If an AS exposes refresh token lifetime via an extra field, the field name, units, and semantics must be defined in the **specific contract** with that AS.

## 2. Three expiration models to distinguish

### 2.1. Absolute expiry: fixed final deadline

When an authorization grant or token family is created at `T0` with a maximum lifetime of `30 days`:

```text
absolute_expires_at = family_created_at + max_absolute_lifetime
```

Example:

```text
T0:                     2026-11-23 08:00 UTC
Absolute lifetime:      30 days
Absolute expires_at:    2026-12-23 08:00 UTC
```

Even though the client may refresh many times, **the December 23 deadline does not shift** if policy chooses a fixed absolute lifetime. At `now >= absolute_expires_at`, all refreshes belonging to that family/grant must be rejected or require a new authorization/authentication flow per policy.

Advantage: caps the **maximum duration** a grant/refresh token chain can exist without re-authentication or re-authorization. Disadvantage: users may have to log in again even when active regularly.

### 2.2. Inactivity/idle expiry: expires if not refreshed for too long

The AS records the last **successful refresh**, e.g., `last_successful_refresh_at`. With an inactivity limit of `7 days`:

```text
idle_expires_at = last_successful_refresh_at + idle_timeout
```

If the user does not refresh the token within seven days, the AS rejects the next refresh. If a valid refresh occurs before the deadline, **the idle deadline may be pushed forward** per policy.

To prevent forged activity from extending a grant, count only **valid events** accepted by the AS; do not advance `last_successful_refresh_at` when:

- The refresh token is wrong, expired, or revoked.
- The request has invalid client authentication or sender proof.
- The caller presents an already-rotated old token.
- The AS rejects due to grant or policy failure.

Systems may define "activity" differently (e.g., per user session), but must explicitly specify **which event extends the idle timer** and ensure that event is trustworthy. Merely opening the app, sending heartbeats, or calling APIs with an access token **does not automatically** extend the refresh token's idle expiry.

### 2.3. Sliding expiry: extending on valid activity

**Sliding expiration** is how a deadline shifts forward after each permitted activity. For refresh tokens, it typically applies to **idle expiry**, not necessarily to the absolute expiry deadline.

Two models:

| Model | Conceptual formula | Characteristics |
| --- | --- | --- |
| **Sliding without an absolute cap** | `expires_at = last_use + idle_timeout` | An active client can keep a refresh session alive indefinitely; high risk if the token is compromised |
| **Sliding with an absolute cap** | `effective_expiry = min(absolute_deadline, last_use + idle_timeout)` | Cuts off idle sessions while enforcing a mandatory final limit |

**Design recommendation:** consider **idle timeout + absolute cap** for flows with long-lived refresh tokens. Never adopt unbounded sliding purely for UX convenience; evaluate client type, risk, and system session requirements.

### 2.4. Is the expiration timestamp inclusive?

A clear rule is:

```text
token_active =
    now < absolute_expires_at
    AND now < idle_expires_at
    AND grant_not_revoked
    AND token_not_consumed_or_revoked
    AND client_and_sender_binding_valid
```

At **`now == expires_at`**, the token **is expired**. Using the half-open interval `[issued_at, expires_at)` makes boundary testing exact. The clock must be a trusted AS-side clock; never accept `now` submitted by the client.

## 3. Lifecycle of an expiring refresh token

```mermaid
stateDiagram-v2
    [*] --> Issued: AS issues refresh token
    Issued --> Presented: Client sends refresh
    Presented --> Rejected: Wrong client / wrong token / grant revoked
    Presented --> Expired: now >= deadline
    Presented --> Rotated: Refresh succeeds with rotation enabled
    Presented --> Issued: Refresh succeeds, token retained under non-rotation policy
    Issued --> Revoked: Revocation / security event
    Issued --> Expired: Idle or absolute TTL reached
    Rotated --> [*]: Old token no longer usable
    Rejected --> [*]
    Revoked --> [*]
    Expired --> [*]
```

With rotation, the AS **issues a new child token** after a successful refresh. The old token transitions to a consumed state, while the **family can continue to exist** until reaching the idle deadline, absolute deadline, or revocation.

Do not confuse:

- **A specific token becoming invalid due to rotation:** token `R1` can no longer be used after `R2` is issued.
- **A token family expiring:** the entire chain `R0 → R1 → R2` can no longer be renewed past the absolute/idle expiry.
- **A revoked grant:** regardless of how far away timestamps are, the AS stops issuing new tokens under that grant.

## 4. Example combining absolute and idle expiry

Suppose the AS defines:

```yaml
# Illustrative configuration, not a standard OAuth config.
refresh_token_policy:
  max_absolute_lifetime: 30d
  inactivity_timeout: 7d
  rotation_enabled: true
  invalidate_family_on_confirmed_reuse: true
  expire_at_boundary: "now >= deadline"
```

Event sequence:

| Event | UTC timestamp | Absolute deadline | Idle deadline after event |
| --- | --- | --- | --- |
| Login, issue `R0` | 2026-11-23 08:00 | 2026-12-23 08:00 | 2026-11-30 08:00 |
| Valid use of `R0`, receive `R1` | 2026-11-25 08:00 | **Unchanged** | 2026-12-02 08:00 |
| Valid use of `R1`, receive `R2` | 2026-12-01 08:00 | **Unchanged** | 2026-12-08 08:00 |
| `R2` unused until 2026-12-09 | 2026-12-09 08:00 | Before 2026-12-23 | **Idle expired** |

Conclusion: on December 9, the AS must reject `R2` even though the absolute deadline has not arrived. If the client validly refreshed `R2` on December 7, the idle deadline could be shifted further, yet still must not exceed December 23 under the **absolute cap policy** above.

Another example: a user stays active daily until December 23, yet a refresh attempt at exactly 08:00 UTC on December 23 is still rejected because **absolute expiry has been reached**. At that point, the client must restart an appropriate authorization/authentication flow rather than looping calls to the token endpoint.

## 5. How does rotation affect expiry?

**Refresh token rotation** is a mechanism where the AS issues a new refresh token when a valid refresh token is used, while invalidating the just-used token. This helps detect cases where **an old refresh token is re-presented**.

```mermaid
sequenceDiagram
    participant C as Legitimate Client
    participant AS as Authorization Server
    participant DB as Refresh Grant Store
    actor A as Holder of old token

    C->>AS: POST /token using R1
    AS->>DB: Check R1, client, expiry, family then rotate atomically
    DB-->>AS: R1 consumed; R2 active
    AS-->>C: New access token + refresh token R2
    A->>AS: POST /token reusing R1
    AS->>DB: Detect R1 already consumed
    DB-->>AS: Reuse in family
    AS-->>A: Reject (invalid_grant)
    Note over AS,DB: Policy may revoke active family and require re-login
```

### 5.1. Do not extend absolute deadlines indefinitely just because of rotation

A design flaw:

```text
Login at T0 -> refresh R0 expires T0 + 30 days
Day 29 use R0 -> issue R1 expiring Day 29 + 30 days
Day 58 use R1 -> issue R2 expiring Day 58 + 30 days
...
```

If the original intent was a **grant with a 30-day maximum lifetime**, issuing child tokens this way eliminates the absolute cap. Distinguish:

```text
family.absolute_expires_at = fixed_at_initial_grant
R_next.effective_expires_at =
    min(family.absolute_expires_at,
        family.last_successful_refresh_at + idle_timeout)
```

Even if child refresh tokens carry self-contained timestamps, the AS must still ensure **no child token exceeds the family deadline** when policy mandates a fixed family lifetime.

Another product might intentionally allow indefinitely renewable grants under strong conditions, but that is a **different policy** that must be explicitly stated and risk-assessed—not accidentally achieved by resetting `expires_at` on every token.

### 5.2. How does reuse detection relate to expiry?

If `R1` was already used to obtain `R2`, an attacker holding `R1` might still submit it. The AS detects a **consumed** token, not merely an "expired" one.

Three outcomes must be distinguished:

| Presented state | Meaning | Handling |
| --- | --- | --- |
| **Active but reached deadline** | Time-expired | Reject refresh, require a new grant when needed |
| **Consumed due to rotation** | Old refresh token re-presented | Reject; consider revoking family per reuse policy |
| **Revoked due to security event** | Grant/token invalidated by admin or attack detection | Reject; issue no new access tokens |

A token that **expired without ever being used** does not by itself prove a replay attack. Conversely, a **consumed** token reappearing must be handled carefully, as it could indicate theft or client retry/concurrency; the system must enforce a valid policy and never let old tokens grant additional access.

### 5.3. Two concurrent refresh requests

If a client issues two parallel refresh requests with the same `R1`:

1. Request A reaches AS instance 1.
2. Request B reaches AS instance 2 before A finishes.
3. If both see `R1 active` and both issue child tokens, rotation **is no longer single-use**.

The AS-side solution is an **atomic transaction/conditional update** or equivalent consistent primitive in the store, ensuring **at most one request** can consume `R1`. Clients should also perform **single-flight refresh**: only one token-refresh task per session at a time.

If the request succeeds but the response containing `R2` is lost, the client may retry using `R1` and trigger reuse detection. Handling policies must balance security with recoverability. Some systems consider a narrow grace window or protected request idempotency, but **never allow the same old token to spawn multiple independent child tokens**; grace must not become a replay hole. In many high-risk systems, requiring re-login is safer than automatically accepting old tokens.

## 6. Expiry is not the same as revocation, logout, or session timeout

| Mechanism | Trigger | What becomes invalid? | Must wait for `expires_at`? |
| --- | --- | --- | --- |
| **Absolute expiry** | Fixed deadline reached | Token/family per policy | No; the deadline itself governs |
| **Idle expiry** | No valid refresh within window | Token/family per policy | No; deadline set by last activity |
| **Refresh token rotation** | A token is exchanged successfully | The old token just used | No |
| **Revocation** | User, AS, admin, or security event revokes | Token or entire grant/family per policy | No |
| **Client disable** | Client is disabled | Refresh capability for that client/grant | No |
| **OIDC session logout** | Session logout at OP/RP | Related session, depending on implementation and policy | Does not automatically guarantee refresh tokens are revoked |
| **Access token expiry** | Access token reaches `exp` | Ability to call RS using that token | Does not automatically expire the refresh token |

When a user changes their password, locks their account, withdraws consent, or reports a lost device, the AS may need to revoke refresh tokens immediately per policy. **Simply waiting for idle/absolute expiry can leave a long risk window.**

Conversely, revoking a refresh token **does not automatically cause all already-issued JWT access tokens to be rejected immediately by the RS**, if the RS verifies offline without a denylist/introspection/state check. Logout and revocation designs must consider **both access tokens and refresh tokens**.

### 6.1. OAuth token revocation and introspection

**RFC 7009** defines the token revocation endpoint. When supported, clients can ask the AS to revoke refresh tokens or access tokens per rules and policies. The AS determines the scope of impact, such as other tokens belonging to the same grant.

**RFC 7662** specifies token introspection: an RS can query the AS about an access token's state, particularly for opaque tokens. An `active=false` result is normally used to reject the token. **Refresh tokens remain usable only at the AS** and do not become API bearer credentials merely because an introspection endpoint exists.

If the AS or RS caches state, appropriate TTL/invalidation is needed so revocation requests take effect within the agreed-upon guarantee window.

## 7. Designing tokens and expiry state on the AS side

### 7.1. Opaque refresh tokens are often simpler

A common choice is issuing a **random, unpredictable opaque refresh token**, e.g., 32 bytes from a CSPRNG, Base64URL-encoded for transport. The AS stores a **digest** of the token along with metadata, without needing to expose grant contents to the client.

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class RefreshSecrets {
    private static final SecureRandom RNG = new SecureRandom();

    public static String newRefreshToken() {
        byte[] random = new byte[32]; // 256 bits of entropy
        RNG.nextBytes(random);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(random);
    }
}
```

In the state store, a SHA-256 digest can be used for **genuinely random, high-entropy tokens**, or an HMAC with a server-side key depending on the protection architecture. Do not apply "SHA-256 is enough" reasoning to short/guessable OTPs. **Do not record raw refresh tokens in logs, cache keys, traces, or databases unless strictly necessary.**

### 7.2. Are JWT-formatted refresh tokens safer?

**Not by default.** A JWT with a signature and `exp` proves the token has not been tampered with, yet **does not by itself prove** the grant has not been revoked, the token has not been rotated, or the client is still permitted to refresh. To achieve rotation, reuse detection, per-device revocation, and idle expiry, the AS still generally must maintain **server-side state**, even when the refresh token is a JWT.

Do not confuse a **JWT access token** (e.g., RFC 9068 profile) with a custom AS-designed JWT-structured refresh token. Resource servers must reject refresh tokens regardless of a valid `iss` or signature.

### 7.3. Minimum metadata to store

A reference design:

```text
RefreshGrantFamily {
  family_id,
  subject_id_or_service_principal,
  client_id,
  granted_scope,
  allowed_resources,
  created_at,
  absolute_expires_at,
  last_successful_refresh_at,
  idle_timeout,
  revoked_at,
  revocation_reason,
  active_generation
}

RefreshTokenRecord {
  token_digest,
  family_id,
  generation,
  issued_at,
  consumed_at,
  revoked_at,
  sender_binding_reference
}
```

These fields do not have to use these exact names; this is a **state model** to ease controlling token families, absolute expiry, and idle expiry. Consent state, client state, device/session info, audit logs, and key/certificate bindings (if using sender-constrained tokens) are also needed.

The `granted_scope` and `allowed_resources` metadata **constrain** access tokens issued in later refreshes. An unexpired refresh token **must not be used to arbitrarily escalate scope/audience**.

## 8. Refresh protocol: requests, responses, and expiration errors

Clients use the `refresh_token` grant type at the token endpoint:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<secret>&scope=orders%3Aread
```

The request above is a simplified example. In practice, **HTTPS**, confidential client authentication where applicable, or sender binding per profile are required; never use placeholders as real credentials and never put tokens in URLs.

The AS verifies:

1. The token exists, belongs to the AS, and has not been altered/forged.
2. **Client binding**: the token was issued to the client making the request; client authentication or equivalent proof is valid.
3. **Grant/family** is active; not invalidated by revocation or reuse policy.
4. `now < absolute_expires_at` and `now < idle_expires_at`; if rotation is enabled, the presented token matches the **active generation**.
5. Requested scope **does not exceed the original grant**; resource/audience is permitted.
6. Risk policies, subject status, device status, or re-authentication requirements are applied.
7. If accepted, issue an access token and, when rotation is enabled, a new refresh token; update state **atomically**.

Reference successful response:

```json
{
  "access_token": "<new-access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "<rotated-refresh-token>"
}
```

**`expires_in: 600` here is the access token's lifetime: 600 seconds**, not the refresh token's. If the AS returns an extra field like `refresh_token_expires_in`, that must be a **profile/provider-defined** property; do not assume every OAuth server returns it or calculates it the same way.

If the refresh token is expired, revoked, belongs to another client, or is invalid, the token endpoint typically returns the OAuth **`invalid_grant`** error in corresponding cases, such as:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
```

There is no need to disclose to the caller which user the token belonged to or why it was invalidated; the AS can audit the specific reason internally. If the error is incorrect confidential client authentication, use the appropriate mechanism/error such as **`invalid_client`**, rather than lumping all security errors into `invalid_grant`.

### 8.1. What should a client do when a refresh token is expired?

- **Do not retry indefinitely** with the same refresh token; that does not extend expiry and can trigger reuse detection/rate limits.
- If the AS returns `invalid_grant`, the client should treat the current refresh credential as **no longer usable**, clear/avoid reusing the stored value per policy, and start a new authorization/login flow when needed.
- For network errors or `5xx`, do not assume the token has expired. Perform bounded retries, manage races/lost responses, and consider that rotation may have succeeded at the AS even though the client did not receive the response.
- With multiple tabs or workers in the same app, use **single-flight refresh** and update new tokens consistently.
- Ensure the re-login screen does not cause redirect loops or auto-loop token refreshes.

## 9. Storing expiry and rotation safely in a database

Illustrative PostgreSQL schema example:

```sql
CREATE TABLE refresh_families (
    family_id            UUID PRIMARY KEY,
    client_id            VARCHAR(128) NOT NULL,
    subject_id           VARCHAR(128) NOT NULL,
    created_at           TIMESTAMPTZ NOT NULL,
    absolute_expires_at  TIMESTAMPTZ NOT NULL,
    last_refresh_at      TIMESTAMPTZ NOT NULL,
    idle_timeout_secs    BIGINT NOT NULL,
    active_generation    BIGINT NOT NULL,
    revoked_at           TIMESTAMPTZ NULL
);

CREATE TABLE refresh_tokens (
    token_digest         BYTEA PRIMARY KEY,
    family_id            UUID NOT NULL REFERENCES refresh_families(family_id),
    generation           BIGINT NOT NULL,
    issued_at            TIMESTAMPTZ NOT NULL,
    consumed_at          TIMESTAMPTZ NULL,
    revoked_at           TIMESTAMPTZ NULL,
    UNIQUE (family_id, generation)
);
```

The schema is simplified to focus on **expiry and rotation**: real systems must manage grants/scopes, resources, sender binding, consent, auditing, and lifecycle/retention. Raw refresh tokens should not be stored. Store timestamps as **UTC instants** with timezone-aware types; absolute and idle lifetimes must be calculated by the AS or a trusted database, never relying on the client's clock.

### 9.1. Atomic transaction workflow

A straightforward approach using the same database:

```sql
BEGIN;

-- Fetch family and lock the row, ensuring refreshes for the same family serialize.
SELECT *
FROM refresh_families
WHERE family_id = :family_id
FOR UPDATE;

-- Read token by digest and compare generation/consumed/revoked.
-- Check client binding, grant, now < absolute_expires_at,
-- now < last_refresh_at + idle_timeout_secs,
-- and absence of reuse signs.

UPDATE refresh_tokens
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_digest = :current_digest
  AND family_id = :family_id
  AND generation = :active_generation
  AND consumed_at IS NULL
  AND revoked_at IS NULL
RETURNING token_digest;

-- ONLY if exactly 1 row: INSERT child token with new digest.
-- UPDATE family active_generation and last_refresh_at.
-- If any step fails: ROLLBACK.

COMMIT;
```

**This is step-by-step SQL/pseudocode, not a directly runnable production script.** Before the `UPDATE`, conditions must be evaluated inside the transaction on locked data, and all steps must be coordinated by actual application code. If `UPDATE` returns **0 rows**, do not proceed to issue tokens.

If implemented across separate databases/services, a single SQL transaction will not cover every step; a dedicated state/atomicity design is required, such as a consistent state store or state machine guaranteeing **no two active branches**.

### 9.2. Strict but necessary rules

At processing time, the AS must compare the **current time** against both:

```text
absoluteDeadline = family.absolute_expires_at
idleDeadline = family.last_refresh_at + family.idle_timeout

accept_only_if now < min(absoluteDeadline, idleDeadline)
```

When updating, `last_refresh_at` changes **only after a successful refresh**. Do not extend deadlines if validation fails. If requests A and B arrive concurrently, family locking or atomic compare-and-swap must prevent both from receiving new tokens.

### 9.3. Token expired yet the record still exists in the database?

Completely normal. An expired record **does not have to be deleted immediately**. The AS must reject based on timestamps first, while cleanup is a separate task:

- Purge old data according to retention policy.
- Retain minimal metadata for reuse detection and auditing for a reasonable window.
- Never allow an expired record to be accepted simply because the cleanup job has not run yet.
- Do not purge traces of rotated families too early if deletion removes the ability to recognize replay or investigate incidents.

If using Redis TTLs, records disappearing automatically after TTL do not replace checking **absolute/idle deadlines and family state**; instances/regions must have sufficiently strong consistency for rotation.

## 10. Java example checking expiry and rotation

The following is **Java-like pseudocode**, illustrating how to separate expiry checking, revocation, client binding, and atomic updates. Interfaces such as `RefreshStore`, `RefreshFamily`, `RefreshRecord`, and `TokenIssuer` are not built-in framework APIs.

```java
RefreshResponse refresh(
    String rawRefreshToken,
    AuthenticatedClient caller
) {
    // Do not store or log rawRefreshToken.
    byte[] digest = refreshDigester.digest(rawRefreshToken);
    Instant now = clock.instant();

    return refreshStore.inTransaction(() -> {
        // family row is locked per the store's protocol.
        RefreshRecord old = refreshStore.findAndLockByDigest(digest);
        if (old == null) {
            throw invalidGrant();
        }

        RefreshFamily family = refreshStore.lockFamily(old.familyId());
        if (family.revokedAt() != null) {
            throw invalidGrant();
        }
        if (!family.clientId().equals(caller.id())
                || !senderBinding.matches(old, caller)) {
            throw invalidGrant();
        }

        Instant absoluteDeadline = family.absoluteExpiresAt();
        Instant idleDeadline = family.lastSuccessfulRefreshAt()
                .plus(family.inactivityTimeout());

        // "now == deadline" means expired.
        if (!now.isBefore(absoluteDeadline)
                || !now.isBefore(idleDeadline)) {
            throw invalidGrant();
        }

        if (old.consumedAt() != null
                || old.revokedAt() != null
                || old.generation() != family.activeGeneration()) {
            // May need to evaluate reuse and revoke family per policy.
            refreshStore.recordSuspectedReuse(family.id(), old.id());
            throw invalidGrant();
        }

        // Check grant, client, scope, audience, account status, risk policy.
        AuthorizationGrant grant = grantPolicy.checkCurrentGrant(
                family, caller
        );

        // Must ensure the consume operation wins only once.
        boolean consumed = refreshStore.markConsumedIfActive(
                old.id(), now, family.activeGeneration()
        );
        if (!consumed) {
            throw invalidGrant();
        }

        String nextSecret = secureRandomTokens.newOpaqueToken();
        refreshStore.insertNewToken(
                family.id(),
                family.activeGeneration() + 1,
                refreshDigester.digest(nextSecret),
                now
        );
        refreshStore.advanceGenerationAndLastRefresh(
                family.id(), family.activeGeneration() + 1, now
        );

        // New token does not extend the family's absolute deadline.
        AccessToken access = tokenIssuer.issueAccessToken(
                grant.allowedScope(), grant.audience(), now
        );
        return new RefreshResponse(access, nextSecret);
    });
}
```

**Important integration conditions:**

1. If issuing or signing a token succeeds yet the **transaction rolls back**, the access token must not be delivered to the client and the system must avoid leaking/continuing to use that output. Commit and response boundaries must be safely designed.
2. Calling **recordSuspectedReuse** inside a rolled-back transaction can lose the audit if written only inside that transaction; real implementations must persist events reliably while preventing attackers from arbitrarily invalidating many families.
3. Time limits are computed against a **consistent database/server clock**. If processing takes noticeable time, re-reading the clock right before commit and applying clear deadline rules may be necessary.
4. Do not issue new scopes/audiences wider than the grant; `grantPolicy.checkCurrentGrant` must evaluate current permissions, client, and resources.
5. **Rejecting tokens past expiry** is a security decision; public error messages do not need to distinguish in detail between expired, wrong, or someone else's token.

This example illustrates a rotation-enabled AS and is not intended to replace a battle-tested OAuth framework.

## 11. Expiry policies depend on client type

No single lifetime fits all applications. Factors to consider include credential protection capability, business risk, device holding the token, offline use, scope breadth, and ability to detect token compromise.

| Client type | Context | Policies to consider |
| --- | --- | --- |
| **Confidential backend/web BFF** | Holds credentials server-side under control, uses secure session cookies to browser | Risk-based absolute/idle TTL; client binding, encryption at rest, rotation/revocation |
| **SPA/public browser client** | Cannot safely keep `client_secret` in JavaScript; XSS can expose tokens | Issue refresh tokens only if AS policy permits and appropriate protections exist (rotation or sender constraint per OAuth BCP); bounded TTL and XSS defenses |
| **Native mobile client** | Has OS secure storage, though vulnerable to malware/rooted devices | Rotation/sender binding if supported, store in Keychain/Keystore, per-device limits and per-device revocation |
| **CLI/desktop client** | May be used infrequently and needs device login | Reasonable idle TTL, OS storage, ability to log out/revoke tokens on old machines |
| **Machine-to-machine** | Typically uses `client_credentials` with no logged-in user | Does not normally need refresh tokens; many ASes simply issue access tokens on client re-authentication |
| **Financial/admin apps** | Sensitive permissions, high impact if credentials are taken over | Shorter TTLs, strict absolute caps, transaction step-up, rapid revocation, verified device and assurance |

These are selection principles, **not standard TTL numbers**. One system might choose 7-day idle/30-day absolute while another chooses differently, as long as it fits the threat model and tested policies.

### 11.1. OAuth security BCP and public clients

Modern OAuth security guidance (RFC 9700) emphasizes preventing the use of stolen refresh tokens. For **public clients**, the AS must use **refresh token rotation** or **sender-constrained refresh tokens** to detect/limit replay per applicable profile/policy requirements.

Inactivity expiration of refresh tokens is also an important measure to limit stale credentials. However, **expiry does not prove a token belongs to the right client**, and **rotation does not stop an attacker from using a stolen token before the client**. Client/device binding, grant boundaries, risk detection, and revocation must be combined.

### 11.2. Where should refresh tokens be stored?

- **Server-side/BFF:** use a server-side secret store with access control, encryption, and rotation workflows; the browser should hold a session cookie with appropriate `HttpOnly`, `Secure`, and `SameSite` rather than exposing refresh tokens to JavaScript.
- **Mobile:** prefer OS protection mechanisms such as Keychain/Keystore; never put raw tokens in logs, clipboards, or unprotected config files.
- **SPA:** avoid imagining that `localStorage` is a secure vault against XSS. If tokens must be kept in the browser, perform threat modeling, hardening, scope restriction, and protections according to AS capabilities.
- **All clients:** protect tokens in transit (HTTPS), avoid placing refresh tokens in query strings, URL history, analytics, or crash reporting tools.

No storage eliminates all risks. **Expiry** is a damage-limiting layer when a token leaks, not a substitute for leak prevention.

## 12. OIDC, `offline_access`, and SSO sessions differ from refresh expiry

In OIDC, a client may request the `offline_access` scope to request token usability while the user is not present, subject to consent, grant, and OP/AS policy conditions. **`offline_access` does not guarantee that the AS will issue a refresh token**, nor does it set a default TTL.

Separate these lifetimes:

| Lifetime | Managed by | Meaning |
| --- | --- | --- |
| **AS/OP login session** | Identity provider | Whether the user still has an SSO session to perform authorization flows |
| **RP/application session** | Client application | Whether the app's cookie/session still accepts requests |
| **Access token lifetime** | AS; verified by RS | Whether the current access token is still usable at the API |
| **Refresh token lifetime** | AS | Whether the client may still exchange the refresh token for new tokens |
| **Authentication freshness** (`auth_time`) | OP per OIDC | How long ago the user actually authenticated; used for `max_age`/step-up |

A refresh token may still be valid when the SSO session has ended, depending on AS policy. An SSO session may still be valid when a refresh token has expired or been revoked. A new access token issued from a refresh token **does not necessarily prove the user just re-authenticated**: the new access token's `iat` and the login event's `auth_time` are two different timestamps.

For sensitive actions, the AS/RP may require step-up authentication, `max_age`, or an appropriate ACR, **never treating a successful refresh as equivalent to a fresh MFA**.

## 13. Common mistakes when designing refresh expiry

| Anti-pattern | Risk | Mitigation |
| --- | --- | --- |
| Refresh token with no TTL and no idle policy | Exposed token can be used for prolonged periods | Enforce clear lifetimes, revocation, and client binding |
| Resetting absolute `expires_at=now+30d` on every rotation | Grant lives forever despite intended maximum cap | Store deadline on family/grant and keep it fixed |
| Checking only `exp` of a JWT refresh token | Unaware of rotation/revocation or grant changes | Check AS state, family, client, and policy |
| Checking only access token `exp` to decide refresh token validity | Confuses two lifecycles | AS checks refresh credential expiry separately |
| Interpreting `expires_in` in token response as refresh TTL | Client mispredicts expiry, abnormal logout/refresh behavior | Distinguish access TTL from AS-defined refresh metadata |
| Extending idle deadline on failed refresh requests | Attackers can keep credentials alive with bogus requests | Advance idle only after an accepted refresh |
| Accepting two concurrent refreshes of the same token | Token family branches, breaking replay detection | Atomic consume/rotation, locking, or consistent CAS |
| Auto-retrying old token after rotation | Triggers reuse, revokes family, causes user errors | Client single-flight, timeout classification, and lost-response handling |
| Treating an expired token as proof of attacker replay | False positives and unnecessary session lockouts | Separate expired, consumed, revoked, and audit states |
| Allowing an overly wide reuse grace window | Stolen token can still mint additional privileges | Tightly bound or zero grace; design dedicated recovery |
| Not binding tokens to clients | Client A's token used at client B | Verify client authentication/ID and sender binding |
| Forwarding refresh tokens to RS | Exposes long-lived credential to many services | Send refresh tokens only to AS token endpoint |
| Assuming access token JWT expiry means refresh also expired | Client can still request more tokens | Dedicated policy for refresh grants |
| Logging out of RP while refresh grant remains valid and exposed | Session can be restored unexpectedly | Define logout revocation clearly and ensure AS revocation capability |
| Client logging raw refresh tokens | Log readers gain long-lived credentials | Redaction, digest/HMAC state storage, log access controls |
| AS caching `grant_active=true` for too long | Revoked or past-deadline tokens remain usable | Check fresh timestamps/revocations, appropriate TTLs and invalidation |

## 14. Testing time boundaries and race conditions

For expiry, use a mockable/injectable clock and explicitly define the boundary `now == expires_at`. For rotation, test concurrent requests across multiple AS nodes; sequential unit tests do not prove atomicity.

| Case | Data/condition | Expected result |
| --- | --- | --- |
| Before absolute deadline | `now=deadline-1s`, idle still valid | Can refresh if other conditions pass |
| Exactly at absolute deadline | `now=deadline` | Reject |
| After absolute deadline | `now=deadline+1s` | Reject |
| Idle deadline reached before absolute | `now>=last_refresh+idle_timeout` | Reject even though absolute is far away |
| Refresh before idle deadline | Token active, client valid | Succeed; advance idle per policy |
| Already-rotated token | Present `R1` after receiving `R2` | Reject old token; handle reuse per policy |
| Two concurrent refreshes | Same `R1` across two AS instances | At most one request rotates successfully |
| Rotation near absolute deadline | `R1` used right before deadline | New token does not exceed absolute cap |
| Refresh right at idle boundary | `now=idle_expires_at` | Reject, do not extend late |
| Different client uses token | Mismatched `client_id`/client authentication | Reject |
| Sender-bound token wrong device/key | Mismatched certificate or proof | Reject |
| Grant revoked | Token still within time validity | Reject |
| Refresh scope exceeds grant | Requests `orders:refund` from `orders:read`-only grant | Grant no new permissions |
| Different resource | Requests token for API outside grant/policy | Reject or restrict per contract |
| User locked | Refresh unexpired but user policy inactive | Reject per policy |
| Response lost after commit | Client did not receive `R2`, retries `R1` | Do not create a second branch; recover per policy |
| Token expired but cleanup hasn't run | Record still exists | Reject based on timestamp |
| AS clock skew | Two nodes have different times | Consistent clock/transaction policy, never issue past deadline |
| OIDC SSO valid while refresh expired | User has valid OP cookie | Refresh fails; can run new authorization flow |
| Access token expired while refresh valid | Access `exp` passed, refresh valid | AS may issue new access token |
| `expires_in` returns 600 | Access TTL is 600 seconds | Do not infer refresh token TTL equals 600 seconds |
| Refresh token leaked and used before client | Attacker holds active token | Policy has defense layers; single-use rotation does not guarantee stopping first use |
| Logout/password change | Revocation required per policy | Related family/token invalidated within committed window |

In addition to unit tests, include AS–database integration tests for **atomic refresh**, restart/rolling deployment tests, database failover, revocation events, and multi-tab clients; verify no raw tokens are logged. Across geographic regions, deadlines should use **UTC instants**, not local timezones or DST-sensitive timestamps.

## 15. Pre-production deployment checklist

1. **Clearly define lifetimes:** Does the AS have absolute TTL, idle timeout, both, or another policy? Document `now >= deadline` explicitly.
2. **Grant/family:** Is the absolute deadline stored and preserved across rotation; do child tokens avoid unintentionally exceeding the absolute cap?
3. **Idle activity:** Does only an accepted refresh advance the idle deadline? Are long-inactive clients handled?
4. **Validation:** Are token, client binding, grant status, expiry, sender proof, scope, and audience all checked at the **AS**?
5. **Rotation/replay:** Are atomic consume, reuse detection, and family revocation on old-token replay implemented? Is branching prevented under concurrent requests?
6. **Client reliability:** Are single-flight refresh, safe child-token storage, timeout/lost-response handling, and non-infinite-retry `invalid_grant` handling in place?
7. **Format:** Are opaque/JWT refresh tokens distinguished from access tokens/ID tokens; do RSes never accept refresh credentials?
8. **OAuth/OIDC:** Is `expires_in` properly understood as access TTL; is `offline_access` not assumed to guarantee refresh; is authentication freshness not confused with token issuance?
9. **Revocation:** Do logout, password reset, client disable, consent withdrawal, and lost-device events have appropriate token/family invalidation policies?
10. **Storage:** Are tokens sufficiently random, digests secure, and raw tokens kept out of logs/caches/URLs; do clients use appropriate storage?
11. **Clock/data:** Are UTC instants and reliable clocks used, boundaries tested, and token expiration independent of cleanup jobs?
12. **Threat model:** Are lifetimes chosen according to API sensitivity, client type, and theft risk; are sender constraints, monitoring, and incident response in place when needed?
13. **Observability:** Are metrics tracked for refresh success, expired, `invalid_grant`, suspected reuse, family revoke, rotation conflict, and revocation latency without logging secrets?
14. **Testing:** Have absolute/idle limits, concurrency, rotation near deadline, wrong-client refresh, revoked grants, and unexpired access tokens after refresh revocation been tested?

## Summary

**Refresh token expiry** determines **when a client is no longer permitted to use a refresh token to request new access tokens**. A system typically needs to distinguish **absolute expiry** (final deadline of a grant/token family), **idle expiry** (too long without valid refresh activity), **rotation** (invalidating used tokens), and **revocation** (event/policy-driven invalidation). When combining an absolute cap and an idle timeout, the effective deadline is the earlier limit; rotated child tokens must not accidentally extend the family past its final cap.

A successful refresh **does not prove the user just re-authenticated**, an unexpired refresh token **does not permit expanding scope or audience**, and a refresh token **must not be used to call resource servers**. To prevent token theft or replay, the AS must verify client/grant on every refresh, protect storage, apply atomic rotation or sender constraints where appropriate, monitor reuse, and support revocation. TTL is an important limit, yet only **one layer** in a secure trust model and token lifecycle.

**References:** RFC 6749 (OAuth 2.0 Authorization Framework, Refreshing an Access Token); RFC 9700 (Best Current Practice for OAuth 2.0 Security); RFC 7009 (OAuth 2.0 Token Revocation); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7636 (Proof Key for Code Exchange); RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 9449 (DPoP); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); OpenID Connect Core 1.0 (offline access and authentication context).
