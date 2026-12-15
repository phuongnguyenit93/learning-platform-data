# Not Revoking on Refresh Token Reuse

## 1. What Is This Error and Why Is It Dangerous?

A refresh token is a credential sent to the Authorization Server (AS) to obtain new access tokens. Because refresh tokens typically live longer than access tokens and can sustain access across multiple token issuances, they are high-value targets if stolen.

With **refresh token rotation**, on every successful refresh, the AS issues a new refresh token and invalidates the old one. If the old token reappears after having been replaced, that is a sign of **reuse**. This situation can occur when an attacker copies the refresh token, though it can also result from two legitimate concurrent requests, retries after timeouts, or a client failing to persist the new token.

The error of **not revoking on refresh token reuse** occurs when the AS or session management system detects that an old token has been reused yet leaves the currently active refresh token accepted. An attacker can continue exchanging tokens, maintain access, or race the legitimate user to obtain new access tokens.

Example:

- The client receives `RT-1` and uses it to request tokens.
- The AS returns `AT-2` along with `RT-2`, while marking `RT-1` invalid.
- An attacker previously copied `RT-1` and sends it to the token endpoint.
- The AS recognizes that `RT-1` was already used, yet only returns an error without invalidating the active refresh token `RT-2`.
- The attacker can keep using `RT-2` if they obtained it or exploit another path within the same session.

In a rotation model, the AS cannot always tell which party is legitimate: the second request might come from an attacker or from the real client retrying. Therefore, when reuse is detected, **the AS must revoke the currently active refresh token under rotation protection policy**. RFC 9700 describes revoking active refresh tokens when reuse is detected; many providers manage related tokens within a token family and revoke the entire family.

The goal of this lesson is to recognize this error, understand reuse detection mechanisms, distinguish genuine replay from concurrent refreshes, design revocation at the right scope, and write tests proving replayed tokens cannot sustain access.

## 2. Distinguishing Rotation, Reuse Detection, and Revocation

| Concept | Meaning | Required Outcome |
| --- | --- | --- |
| **Refresh token rotation** | Each successful refresh issues a new token and invalidates the previous token | Only the latest token in the chain may continue to be used |
| **Refresh token reuse** | An already-replaced refresh token reappears at the token endpoint | Detects a replay event or race requiring investigation |
| **Reuse detection** | AS identifies that an already-used/revoked token was resubmitted | Emits a security event and triggers remediation policy |
| **Token family** | Group of refresh tokens linked across rotations of a single grant/session | Active tokens belonging to the same family can be revoked |
| **Refresh token revocation** | Renders a refresh token no longer acceptable | Cannot use that token to obtain new access tokens |
| **Grant/session revocation** | Revokes the underlying authorization grant or associated session | Stops issuing new tokens based on that grant/session |
| **Access token revocation** | Renders access tokens no longer accepted by resource servers per implementation mechanism | Prevents continued use of already-issued access tokens where supported |

Rotation and reuse detection are two coupled parts. Simply issuing a new refresh token without tracking replaced old tokens leaves the AS unable to detect reuse. Detecting reuse without revoking the active token fails to prevent session hijacking.

**Not every OAuth client has a refresh token.** The Client Credentials Grant typically requests new access tokens via client authentication; RFC 6749 recommends that ASs not issue refresh tokens for this grant. This lesson focuses on flows where the AS actually issues refresh tokens, usually user sessions or applications with persistent grants.

## 3. How Rotation and Reuse Detection Work

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization Server
    participant API as Resource server

    C->>AS: Refresh request with RT-1
    AS->>AS: Verify RT-1 is active
    AS->>AS: Mark RT-1 used/revoked
    AS->>AS: Generate RT-2 and AT-2
    AS-->>C: Return AT-2 + RT-2
    C->>API: Call API with AT-2

    Note over C,AS: RT-1 has been replaced
    C->>AS: Another request reusing RT-1
    AS->>AS: Detect RT-1 was already used
    AS->>AS: Revoke active refresh tokens in family
    AS-->>C: invalid_grant
```

An implementation must maintain the relationship between old and new tokens. When `RT-1` is exchanged for `RT-2`, the AS must record:

- `RT-1` has been used and is no longer active.
- `RT-2` is the next active token.
- Both belong to the same grant/session/token family.
- Rotation timestamp and associated client/principal.
- Family/grant status and update version to handle race conditions.

When receiving `RT-1` again, the AS looks up that this token was once valid but has been replaced. This signal differs from a random string that never existed or a token with a bad signature/format.

**Returning `invalid_grant` alone is not enough.** The system must take revocation action against the related active refresh token, emit a security event, and prevent minting new tokens from the family marked compromised. Exact token family management semantics vary by AS; verify your provider's semantics rather than assuming identical behavior across products.

## 4. Error Scenario: Detecting Reuse Without Revoking the Active Token

Suppose the AS holds a refresh token state table:

| Token | Family | Status |
| --- | --- | --- |
| `RT-1` | `family-77` | `ROTATED` |
| `RT-2` | `family-77` | `ACTIVE` |

An attacker resubmits `RT-1`. The AS sees `ROTATED`, returns `invalid_grant`, yet does not update `RT-2` or the family. As a result:

1. The attacker learns `RT-1` is no longer usable.
2. The legitimate user/client can still refresh using `RT-2`.
3. If the attacker also obtained `RT-2` via another channel or retains access to the device/session, the attacker maintains access.
4. The AS fails to force re-authentication on the suspected session and fails to emit a strong enough revocation signal for resource servers.

An even more dangerous variant: the AS detects reuse but only marks `RT-1` revoked again—even though it was already non-active from the first rotation. This action leaves the active token `RT-2` untouched, failing to contain the token family.

When reuse detection flags an old token being presented, the AS cannot rely on request ordering to assume the first caller was legitimate and the second was the attacker. Both could be the same client retrying, or two parties holding the same secret. Safe policy revokes active refresh tokens and requires the user to re-authenticate/re-authorize.

## 5. Why Does Refresh Token Reuse Happen?

Not every reuse event proves an attacker is present. Investigate the root cause, yet never skip containment merely because a race is possible.

### 5.1. Token Theft

- Token was written to logs, traces, crash dumps, or support bundles.
- Token stored in browser storage or on a device was read by malware.
- Refresh token was extracted from an unencrypted database/backup.
- Token was sent through URLs, analytics, telemetry, or message queues.
- An attacker gained read access to a secret store or session database.

This is true compromise: an attacker may probe with an old token to see if it still works, or race the user to exchange it first.

### 5.2. Concurrent Refresh Requests

An application has multiple tabs, workers, or replicas sharing one refresh token. Both read `RT-1` from storage nearly simultaneously:

- Request A sends `RT-1` and receives `RT-2`.
- Request B also sends `RT-1` before knowing A's outcome.
- The AS processes A successfully, then receives B as reuse.
- The AS revokes the family per policy, logging out the legitimate session as well.

This is a client-side race condition. Apply single-flight/locking scoped properly to the session/client/token family so multiple workers never refresh the same token concurrently.

### 5.3. Retries After Timeouts or Lost Responses

The AS processed `RT-1` and issued `RT-2`, yet the response was lost in transit. Unaware that `RT-1` was consumed, the client retries. The AS sees the old token and flags reuse.

Clients must distinguish pre-send timeouts, response-wait timeouts, and post-response errors. Never assume a request timeout means the AS did not process it. Use token state synchronization, idempotency/recovery if supported by the AS, or require re-authentication when state cannot be safely recovered.

### 5.4. Non-Atomic Persistence of New Tokens

The client receives `RT-2` but the process crashes before writing to secure storage. On restart, the client holds only `RT-1` and retries it. Because the AS completed rotation, the old token triggers reuse detection.

Persisting the new `access_token`, `refresh_token`, and version/session state must be consistent. Never overwrite a newer token with a delayed old response.

### 5.5. Cache or Replication Lag

Some systems store token state across multiple nodes. If node B has not yet seen that `RT-1` was replaced on node A, B might accept the old token or handle it inconsistently. This is a consistency bug that defeats reuse detection.

Use transactions/conditional updates or sufficiently strong synchronization for single-use consumption. Never let eventual consistency allow two nodes to accept the same refresh token.

## 6. Token Family Data Model

A conceptual data model might include two tables:

```sql
CREATE TABLE refresh_token_family (
    family_id          VARCHAR(100) PRIMARY KEY,
    grant_id           VARCHAR(100) NOT NULL,
    subject_id         VARCHAR(200),
    client_id          VARCHAR(200) NOT NULL,
    tenant_id          VARCHAR(100),
    status             VARCHAR(30) NOT NULL,
    version            BIGINT NOT NULL,
    created_at         TIMESTAMP NOT NULL,
    revoked_at         TIMESTAMP
);

CREATE TABLE refresh_token_state (
    token_id           VARCHAR(100) PRIMARY KEY,
    family_id          VARCHAR(100) NOT NULL,
    token_hash         VARCHAR(256) NOT NULL UNIQUE,
    status             VARCHAR(30) NOT NULL,
    issued_at          TIMESTAMP NOT NULL,
    used_at            TIMESTAMP,
    replaced_by        VARCHAR(100),
    expires_at         TIMESTAMP NOT NULL,
    FOREIGN KEY (family_id)
        REFERENCES refresh_token_family(family_id)
);
```

This is an illustrative schema, not a drop-in migration. Key principles:

- Store a **hash/HMAC of the refresh token** rather than the raw token if the AS manages opaque tokens directly.
- Token ID/family ID are internal identifiers; never use secret tokens as primary keys observable in logs.
- `status` distinguishes `ACTIVE`, `ROTATED`, `REVOKED`, `EXPIRED`, or equivalent states.
- `replaced_by` tracks the rotation chain.
- `version` supports optimistic locking and detects competing updates.
- Families have their own status to revoke all active tokens when needed.
- Index by family, grant, client, and expiry for controlled lookups/cleanup.

If using JWT refresh tokens, verifying a valid signature or checking `jti` alone is insufficient for rotation/revocation. The AS still needs server-side state or an equivalent mechanism to know whether a token was used, replaced, or revoked.

## 7. Single-Use Refresh Handling and Race Prevention

### 7.1. Atomic Consume-and-Rotate

The AS should ensure that "check token active, mark old token used, issue new token" executes as a consistent atomic operation. A conceptual transaction:

```sql
BEGIN;

SELECT family_id, status
FROM refresh_token_state
WHERE token_hash = :presented_hash
FOR UPDATE;

-- Proceed only if the token is ACTIVE and the family is ACTIVE.

UPDATE refresh_token_state
SET status = 'ROTATED',
    used_at = CURRENT_TIMESTAMP,
    replaced_by = :new_token_id
WHERE token_hash = :presented_hash
  AND status = 'ACTIVE';

-- Only when exactly one row was updated:
-- create the new token state and return the new tokens after commit.

COMMIT;
```

If the update does not modify exactly one row, the token was no longer active or another request won the race. The AS must determine whether this is reuse of a rotated token or another state. Never issue new tokens solely because signature/format checks pass.

This transaction is a conceptual model. In distributed systems, ensure locks/conditional updates enforce guarantees on shared datastores; in-process locks inside one JVM do not protect other replicas.

### 7.2. Single-Flight in the OAuth Client

On the client side, all requests needing an access token for the same session/family should share one in-flight refresh operation:

```text
function getAccessToken(sessionKey):
    tokenState = secureStore.read(sessionKey)

    if tokenState.accessTokenIsUsable():
        return tokenState.accessToken

    return singleFlight(sessionKey, function:
        latest = secureStore.read(sessionKey)

        if latest.accessTokenIsUsable():
            return latest.accessToken

        response = refreshAtAuthorizationServer(
            latest.refreshToken
        )

        validateRefreshResponse(response)

        secureStore.compareAndSet(
            sessionKey,
            expectedVersion = latest.version,
            newAccessToken = response.access_token,
            newRefreshToken = response.refresh_token,
            newVersion = latest.version + 1
        )

        return response.access_token
    )
```

This is pseudocode. `singleFlight` must coordinate across the true scope sharing state. Across multiple instances, use a distributed lock/lease or a shared token broker; `synchronized` in one JVM protects only threads inside that JVM.

If `compareAndSet` fails because the version changed, the client must not overwrite the newer token with a stale response. Re-read the updated state and act accordingly; never automatically resend the old refresh token.

### 7.3. Multi-Tab and Multi-Device Clients

In browser apps, two tabs can trigger refreshes concurrently. Use a backend/BFF token broker, Web Locks, or safe coordination so a single coordinator manages the refresh token. Avoid broadcasting raw refresh tokens via `localStorage` or broad channels.

Multiple devices can have separate refresh token families or share grants depending on AS design. Do not merge all devices into one family if requirements call for per-device revocation. When one family is compromised, revoke the exact affected family/grant per policy.

## 8. Responding When Reuse Is Detected

When the AS determines a rotated refresh token was resubmitted to the token endpoint:

1. Identify which family/grant the old token belongs to.
2. Check whether the family is still active or already revoked.
3. Mark the family/grant compromised or revoked per policy.
4. Revoke the **active refresh token** belonging to that family; if supported, revoke the entire token family.
5. Block any subsequent refreshes based on that family.
6. Emit a security event with issuer, client, subject, tenant, family ID, token ID/fingerprint, and timestamp; never log raw tokens.
7. Propagate events to session stores/resource servers if they must update state.
8. Notify the client that re-authentication/re-authorization is required.
9. Investigate the token exposure source or client race condition.
10. Inspect access tokens issued from that family and apply appropriate revocation mechanisms.

Do not revoke only the reused old token: it was already inactive. **The target that must be blocked is the new active token or the grant/family containing it.**

If the AS does not track families explicitly, map the refresh token back to its grant/session and revoke all remaining valid credentials in that scope. Do not revoke the entire user or client if only one family was affected, unless compromise scope or policy demands it.

## 9. Do Issued Access Tokens Automatically Become Invalid?

No. Revoking a refresh token or token family prevents requesting new access tokens, but **does not guarantee already-issued access tokens are immediately rejected by resource servers**.

| Access Token Type | After Refresh Family Revocation |
| --- | --- |
| **Opaque token + introspection** | Can be rejected when AS returns `active=false`; check introspection caching and propagation |
| **Offline-validated JWT** | May still be accepted until `exp` if APIs check only signature/issuer/audience/time |
| **JWT + denylist/session version** | Can be rejected early if resource servers check revocation state |
| **Sender-constrained token** | Reduces replay if attacker lacks the private key/certificate; key compromise must still be handled |

If revoking active access tokens is required, the AS/resource servers need a dedicated mechanism such as RFC 7009, introspection, `jti`/fingerprint denylists, session/grant versions, or revocation events. Never treat `refresh_token_reuse_detected` as proof that access tokens have been blocked.

During investigations, determine which access tokens were issued from the compromised family, within which timeframe, with which audiences and scopes, which resource servers accepted them, and whether any requests performed sensitive actions.

## 10. Security Events and Auditing When Reuse Occurs

An event might record:

```json
{
  "event_id": "evt-refresh-reuse-1042",
  "event_type": "refresh_token.reuse_detected",
  "issuer": "https://auth.example.test",
  "tenant_id": "tenant-01",
  "subject_id": "user-123",
  "client_id": "web-portal",
  "grant_id": "grant-82",
  "family_id": "family-77",
  "presented_token_id": "rt-1",
  "family_version": 8,
  "detected_at": "2026-11-23T10:05:00Z",
  "action": "active_family_revoked",
  "reason": "rotated_token_reused"
}
```

Never include raw tokens, reversible refresh token hashes, client secrets, or Authorization headers in events. If using HMAC fingerprints, protect the HMAC key and restrict lookup permissions.

Audits must distinguish:

- An old token was re-presented.
- Whether reuse detection triggered.
- Whether the active refresh token/family was revoked.
- Which client received the signal to re-authenticate.
- Which consumers applied the revocation event.
- Propagation time to resource servers.
- Whether any access tokens were still accepted after revocation.

Events must carry a unique `event_id` and version/sequence so consumers process idempotently without older events overwriting newer family states.

## 11. Handling False Positives and Grace Periods

Refresh reuse can stem from an attacker or a client synchronization bug. Systems must handle it safely without turning every race into a vulnerability.

### 11.1. Do Not Ignore Reuse to Reduce Login Errors

A common flawed fix is allowing old refresh tokens to be reused multiple times within a wide grace period. This reduces retry errors but also opens a window for attackers to use stolen tokens.

If a provider offers a grace period or retry tolerance, understand its exact semantics: it may permit replaying a completed request via an idempotency key without minting extra tokens, but should never issue multiple active refresh tokens from one old token. Assess risk and review exact AS documentation.

### 11.2. Prioritize Fixing Client-Side Races

- One refresh coordinator per session/family.
- Distributed lock/lease if multiple replicas share refresh tokens.
- Persist new token responses atomically via transactions/CAS.
- Never retry an old refresh token after an ambiguous timeout.
- Cap wait times and retry counts.
- Provide a clean re-authentication flow when state cannot be recovered.
- Emit telemetry distinguishing reuse from concurrency, timeouts, or anomalous IP/device origins.

### 11.3. When Is Re-Authentication Required?

Once the AS revokes an active refresh token/family, the client normally cannot keep refreshing. Depending on the flow, the user must log in and grant consent/authorization again. For machine-to-machine apps with dedicated grants/credentials, issue new credentials or establish a new grant per policy.

Never automatically restore an old family merely because a client sends a successful login request; ensure the compromised device/workload and leak source have been addressed.

## 12. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Detecting old token yet only returning `invalid_grant` | Active token in the family remains usable | Revoke active refresh token/family and log security event |
| Revoking only the already-rotated old token | Old token was already inactive; attacker may keep the new token | Revoke the associated active token or grant/family |
| Not tracking token family lineage | Cannot tell which new token needs revocation | Store family/grant lineage or equivalent state |
| Locking only within one JVM | Other replicas still refresh concurrently | Use atomic datastore/shared locks or a token broker |
| Two browser tabs refresh concurrently | Legitimate race gets flagged as replay | Per-session single-flight/coordination |
| Retrying with old token after timeout | Can trigger reuse or cause session loss | Reconcile state; use idempotency if supported by AS |
| Non-atomic persistence of new tokens | Crash/restart causes client to reuse old token | CAS/transactions and versioning |
| Unsynchronized cache nodes | One node still accepts the old token | Strong consistency for consume/rotate or single-writer design |
| Not emitting audit/security events | SOC lacks visibility into replay or revocation | Event taxonomy, alerts, and retention |
| Ignoring already-issued access tokens | APIs keep accepting old tokens | Introspection/denylist/version/events or appropriate TTL |
| Overly wide grace period | Stolen tokens can be reused | Tighten tolerance; never mint multiple active tokens |
| Revoking entire user/client on every reuse | Causes overly broad outage | Revoke exact family/grant; widen only when evidence requires |

## 13. Authorization Server Pseudocode Example

The snippet below illustrates decision logic when a token is presented:

```text
function handleRefresh(presentedToken):
    tokenRecord = tokenStore.findBySecureHash(hash(presentedToken))

    if tokenRecord == null:
        audit("refresh.invalid", reason="unknown_token")
        return invalid_grant

    family = familyStore.lock(tokenRecord.familyId)

    if family.status != ACTIVE:
        audit("refresh.rejected", familyId=family.id)
        return invalid_grant

    if tokenRecord.status == ACTIVE:
        // Atomic consume-and-rotate; only one request may win.
        newPair = issueNextTokenPair(family, tokenRecord)
        tokenStore.markRotated(tokenRecord, newPair.refreshTokenId)
        tokenStore.insertActive(newPair.refreshTokenRecord)
        familyStore.incrementVersion(family.id)
        audit("refresh.rotated", familyId=family.id)
        return newPair

    if tokenRecord.status == ROTATED:
        familyStore.revokeActiveTokens(family.id)
        familyStore.markCompromised(family.id)
        audit("refresh.reuse_detected",
              familyId=family.id,
              action="active_tokens_revoked")
        publishRevocationEvent(family.id)
        return invalid_grant

    audit("refresh.rejected", familyId=family.id)
    return invalid_grant
```

This is pseudocode, not a complete implementation. In a real system:

- Locking the family and updating token state must be atomic across shared datastores.
- Never hold locks across network calls or long-running operations.
- Minting token pairs and persisting state must avoid leaking uncommitted tokens.
- Events should be recorded via an outbox in the same transaction when guaranteed delivery is required.
- Storage errors must never fail open into accepting tokens.
- Responses must not disclose internal token family details to callers.
- Define policies for already-revoked families, unknown tokens, expired tokens, and client authentication failures.

A production implementation can use opaque random refresh tokens, hash/HMAC storage, transactions, and outbox events. If a third-party AS manages tokens, use its official settings/APIs to enable rotation/reuse detection and verify actual runtime behavior.

## 14. Reuse Detection Test Checklist

| Test | Condition | Expected Result |
| --- | --- | --- |
| T1 — Normal rotation | Use `RT-1` for the first time | AS issues new access token and `RT-2`; `RT-1` is no longer active |
| T2 — Old token reuse | Resubmit `RT-1` after rotation | AS detects reuse and revokes active refresh token/family per policy |
| T3 — Token family | Family spans multiple generations | Revokes exact active token in family; old tokens cannot refresh |
| T4 — Unexpired access token | Revoke refresh family while access token has not expired | Resource server behaves per revocation design/SLA; never assume automatic invalidation |
| T5 — Concurrent refresh | Two requests submit `RT-1` simultaneously | Only one rotation succeeds; race recorded and handled safely |
| T6 — Timeout after AS commit | AS issued `RT-2` but response was lost | Client does not blindly retry `RT-1`; recovers/re-authenticates per policy |
| T7 — Client crash before persist | Response contained `RT-2` before store committed | Does not overwrite state; requires safe recovery |
| T8 — CAS conflict | Stale response arrives after newer token state | Does not overwrite newer refresh token |
| T9 — Multi-replica | Two nodes refresh the same family | Datastore/shared coordinator prevents double consumption |
| T10 — Unknown token | Token never issued | Rejected safely without revoking any unrelated family |
| T11 — Expired token | Expired token resubmitted | Rejected; audited per policy |
| T12 — Already-revoked family | Submit previously active token of revoked family | No new token issued |
| T13 — Duplicate security event | Consumer receives reuse event twice | Idempotent; state does not corrupt |
| T14 — Out-of-order event | Older version arrives after newer version | Does not roll back family state |
| T15 — Tenant boundary | Reuse in tenant A | Does not revoke families in tenant B |
| T16 — Client boundary | Two clients with distinct tokens | Families not conflated across clients |
| T17 — Audit secrecy | Debug/logging enabled during tests | No raw refresh tokens/secrets in logs |
| T18 — Recovery | User re-authenticates after family revocation | New family/grant created per policy with re-evaluated scopes |
| T19 — Sender-constrained token | Refresh token bound to DPoP/mTLS presented with wrong binding | Rejected and appropriate signal emitted |
| T20 — AS outage | Storage or event broker unavailable during revocation | Fail-safe, no tokens minted from suspected family; events retried/reconciled |

Beyond functional tests, measure:

- Ratio of refresh token reuse to total refresh requests.
- Count of families revoked due to reuse.
- Rate of reuse caused by concurrent requests/timeouts by client version.
- Time from reuse detection to active token revocation.
- Propagation time to resource servers.
- Number of access tokens from revoked families still accepted.
- Number of sessions forced to re-authenticate and recovery success rate.
- Rate of retried, dead-lettered, or unacknowledged events.

## 15. Takeaways and References

Failing to **revoke on refresh token reuse** reduces reuse detection to passive logging while the active credential can still mint access tokens. With rotation, an old refresh token is single-use; when a replaced token reappears, the AS cannot always tell an attacker apart from a retrying legitimate client. The safe action is revoking the active refresh token or token family/grant per policy, recording audits, and requiring re-authentication/re-authorization.

At the same time, fix legitimate causes of reuse such as concurrent refreshes, timeouts, and non-atomic token persistence. Revoking a refresh token does not automatically invalidate already-issued access tokens; resource servers need introspection, denylists, versioning, or event propagation if revocation before expiry is required.

Recommended references:

- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token protection, rotation, sender-constrained tokens, and reuse detection.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant, token endpoint, and client authentication.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying token status at resource servers.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens to keys and mitigating replay.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and certificate-bound tokens.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): secure practices for implementing OAuth 2.0.
