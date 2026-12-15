# Detecting Refresh Token Replay

## 1. The Problem to Solve

In OAuth 2.0 and OpenID Connect (OIDC), an **access token** is sent to a resource server to access resources, whereas a **refresh token** is sent to an authorization server to obtain a new access token without forcing the user to sign in again. Refresh tokens typically have a longer lifetime than access tokens, so their exposure can allow an attacker to maintain a session for an extended period.

**Refresh token replay** is when a refresh token that has already been used or replaced appears again in another refresh request. For example, after an application exchanges **RT0** for **RT1**, a party continues to send **RT0** to the token endpoint. If the system uses **refresh token rotation**, that event can be detected using server-side usage state.

A clear distinction must be made:

- Seeing the same **access token** in multiple API requests is usually normal because an access token can be used repeatedly within its validity period.
- Seeing a **single-use refresh token** reappear after a successful exchange is an anomalous signal, but **not sufficient on its own to confirm an attacker**: retries caused by lost responses or two concurrent requests produce the same symptom.
- Checking only a JWT's signature, expiration, and claims does not reveal whether the token has been used before. To detect replay with rotation, the authorization server must maintain state, even when the refresh token is a JWT.

This lesson focuses on **detecting and handling refresh token reuse** in the broader context of token lifecycle, client authentication, session binding, and protection against token theft.

## 2. Threat Model and Lifecycle Example

A **bearer** refresh token can be used by any party that obtains the token value and satisfies the other requirements of the token endpoint. It can leak from insecure storage, logs, backups, malware, XSS vulnerabilities, or a compromised device.

Suppose an application receives an **AT0 + RT0** pair. The authorization server applies rotation: each successful refresh invalidates the refresh token just used and issues a new refresh token.

~~~mermaid
sequenceDiagram
    participant C as Legitimate Application
    participant AS as Authorization Server
    participant X as Party Holding Old RT0
    C->>AS: Exchange RT0 at token endpoint
    AS->>AS: RT0: ACTIVE → USED
    AS-->>C: Access token AT1 + refresh token RT1
    X->>AS: Resend RT0
    AS->>AS: Detects RT0 is already USED; revokes token family
    AS-->>X: invalid_grant
~~~

In this example, the **second submission of RT0** is a replay signal. When a used refresh token is replayed, the server cannot know for certain who the legitimate party is, so the safe measure is usually to **revoke the entire associated refresh token family** and require re-authentication.

If an attacker exchanges **RT0 first**, they may receive **RT1**. When the legitimate application later sends **RT0**, the application's own request triggers reuse detection. Therefore, the system detects a **usage conflict**, rather than being able to identify the legitimate owner solely from the presented token.

## 3. Detection Mechanism: Rotation Combined with Server State

### 3.1. Refresh Token Rotation

On every successful refresh:

1. Validate the refresh token, the associated client/session, and the security conditions.
2. Mark the current refresh token as **USED** (it can no longer be exchanged again).
3. Issue the next refresh token using a cryptographic random generator.
4. Update the pointer to the session's current active refresh token.
5. Persist all changes **atomically** in a single transaction.

A chain can be represented as follows:

~~~text
RT0 (USED) ──> RT1 (USED) ──> RT2 (ACTIVE)
     │              │               │
     └──────────────┴───────────────┘
                  family F
~~~

Within an active family, only one refresh token is the current token. When **RT0** or **RT1** is submitted again after having already been successfully exchanged, the authorization server can identify that the token belongs to **family F** and handle the reuse event.

Do not immediately delete all records of used tokens. If history is deleted too early, the server may only see a nonexistent token, losing the ability to link the replay attempt to the affected family. State and token digests must be retained for a detection window appropriate to the family lifecycle and retention policy.

### 3.2. Token Family and Revocation Scope

A **token family** represents the chain of successive refresh tokens for a client session or authorization grant. A family should be bound to the **user (subject), client_id, session, or device**, along with the granted scope of permissions. Sessions on different devices typically have separate families to avoid revoking more broadly than necessary.

Example minimal data model:

| Entity | Typical Fields | Purpose |
|---|---|---|
| Token family | family_id, subject_id, client_id, session_id, status, current_token_id, expires_at | Identify the current token and revocation scope |
| Refresh token record | token_id, family_id, token_digest, generation, status, issued_at, consumed_at, expires_at | Recognize a token that is reused |
| Binding data (if applicable) | sender_key_thumbprint or certificate/client binding | Verify the token is being used by the rightful holder |
| Audit event | event_type, family_id, client_id, request_id, occurred_at | Investigate and monitor anomalies |

Minimal states should be defined consistently:

- **ACTIVE**: the current refresh token that still meets the conditions for use.
- **USED**: the refresh token has already been successfully exchanged; resubmission may indicate reuse.
- **REVOKED**: the token/family has been revoked.
- **EXPIRED**: no longer valid by time; can be represented by checking `expires_at` rather than storing a separate state.

**Do not store plaintext refresh token values** in the database or logs. For opaque tokens generated from a cryptographic random number generator, lookups can use a digest of the token; HMAC-SHA-256 with a server-side secret key is a practical choice. Tokens need sufficient entropy (e.g., 256 bits). For JWT-formatted refresh tokens, you still must record the **jti** (or equivalent identifier) and family state to detect reuse; a JWT signature does not replace state checking.

### 3.3. Why Are Atomic Transactions Necessary?

Suppose two concurrent requests both submit **RT3**. If both read the `ACTIVE` state before either updates it, the server could issue both **RT4a** and **RT4b**. The token chain then branches, breaking the assumption that "one family has one current token."

The sequence **check → mark USED → create next token → update family** must be guaranteed as a single synchronized unit. You can use:

- Locking the family record in the database (e.g., `SELECT ... FOR UPDATE`), then re-reading the token state inside the transaction.
- Or compare-and-swap / optimistic locking using a version column and checking the exact number of updated rows.
- Appropriate unique constraints so that two `ACTIVE` tokens cannot exist for the same family.

In a multi-instance system, an eventually consistent cache is **not sufficient** to decide whether a refresh token has already been used. The source of state used for rotation must have appropriate consistency, and competing operations must be resolved deterministically.

## 4. Verification Flow for a Refresh Request

The token endpoint should verify all conditions before issuing new tokens:

1. **Authenticate the client and verify bindings** according to the client type and OAuth configuration: `client_id`, client authentication if applicable, session, and sender-constraining if applied.
2. **Validate the token**: look up the value / valid format, verify JWT signature if it is a JWT, issuer, audience intended for the authorization server, expiration, token type, and related conditions. Do not accept a refresh token as an access token at a resource server.
3. **Load the family and state under synchronization** to ensure only one request can exchange the current token.
4. **Classify the result**: token is `ACTIVE` and is the current token, token is already `USED`, token is revoked/expired, or unknown.
5. **Decide**: rotate successfully, return a normal error, or revoke the family when substantiated reuse is detected.

~~~mermaid
flowchart TD
    A[Receive refresh token] --> B{Token, client, and binding valid?}
    B -- No --> X[Return invalid_grant or appropriate client error]
    B -- Yes --> C[Lock and load family/token state]
    C --> D{Family still ACTIVE?}
    D -- No --> X
    D -- Yes --> E{Token already USED?}
    E -- Yes --> F[Flag reuse and revoke family]
    F --> G[Commit, log event, return invalid_grant]
    E -- No --> H{Token is current ACTIVE and unexpired?}
    H -- No --> X
    H -- Yes --> I[Mark old token USED, create new token, update family]
    I --> J[Commit and return access token + new refresh token]
~~~

If a token cannot be looked up, do not arbitrarily revoke a family based solely on IP, User-Agent, or `client_id`. Those fields do not prove which family the token belongs to.

### Authorization Server Pseudocode

The snippet below illustrates a processing flow close to a Java application; function names are conceptual, not a runnable program:

~~~text
refresh(presentedToken, clientContext):
    outcome = database.transaction(() -> {
        record = findByDigest(HMAC(serverSecret, presentedToken))
        if record == null:
            return INVALID_GRANT

        family = lockFamilyForUpdate(record.familyId)
        record = reloadToken(record.id)

        if !clientAndSenderMatch(record, family, clientContext):
            audit("refresh_binding_mismatch", family.id)
            return INVALID_GRANT

        if family.status != ACTIVE:
            return INVALID_GRANT

        if record.status == USED:
            revokeFamily(family.id, reason = "REFRESH_REUSE")
            revokeActiveRefreshTokens(family.id)
            audit("refresh_reuse_detected", family.id)
            return REUSE_DETECTED

        if record.status != ACTIVE
           or record.id != family.currentTokenId
           or record.isExpired():
            return INVALID_GRANT

        nextRawToken = secureRandomToken(256_bits)
        markUsed(record.id)
        nextRecord = insertActiveToken(
            family.id, digest(nextRawToken), record.generation + 1
        )
        setCurrentToken(family.id, nextRecord.id)
        accessToken = issueAccessTokenForAuthorizedScope(family)
        return ISSUED(accessToken, nextRawToken)
    })

    if outcome == ISSUED:
        return tokenResponse(outcome)
    return oauthError("invalid_grant")
~~~

**Important point when implementing with Spring/JPA or a transactional framework:** the reuse case must **commit the revocation** before returning the error to the client. If an exception is thrown directly inside the transaction and the framework automatically rolls back, the family revocation can be lost. Therefore, the pseudocode returns the outcome from the transaction first and only then constructs the OAuth error response.

Failed client authentication may require an **`invalid_client`** error per OAuth rules, rather than always using `invalid_grant` as in the simplified pseudocode. Do not return details about a stolen token or internal family state to the caller.

Example error response for an invalidated refresh token:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
~~~

## 5. Distinguishing Real Replay from Operational Scenarios

| Scenario | System Observation | Interpretation and Handling |
|---|---|---|
| App uses RT5 for the first time | RT5 is the current ACTIVE token | Rotate RT5 → RT6, return new tokens |
| Attacker sends RT5 after RT6 was issued | RT5 is already USED | Reuse detected; revoke family and require re-authentication |
| Attacker uses RT5 first, user uses RT5 later | Second attempt still sees RT5 is USED | Conflict detected, but cannot determine who used it first legitimately |
| Client retries RT5 because response containing RT6 was lost | RT5 is already USED | May be a benign false replay; design retry/idempotency carefully |
| Two tabs refresh simultaneously using RT5 | Two requests compete to exchange one token | Serialize on the client; server still needs atomic transactions |
| Nonexistent or forged token | No trusted record found | Reject, record telemetry; do not guess a family to revoke |
| Current token expired per policy | Expired, not necessarily USED | Return `invalid_grant`, require a new session per policy |
| Key-bound refresh token sent from another device | Cannot prove key possession | Reject and record risk signal; consider revoking per policy |

Pure rotation treats **reusing a USED token** as a significant signal, but this signal can also stem from legitimate retry behavior. If a "grace period" is allowed for the old token, understand that during that window anyone holding an exposed token also gets an extra window to use it. Avoid designs that allow two requests using the same old token to **produce two new refresh tokens**.

Some systems use an idempotency mechanism tightly bound to the request, session, or proof of key possession to handle retries, but you must carefully analyze whether an attacker could replay the retry metadata. Returning a new refresh token to anyone simply because they hold the old token within a time window is not a safe default.

On the client side, **coalesce multiple refresh calls into a single operation** (single-flight), persist the new token safely before performing the next refresh, and handle connection loss according to a well-defined policy.

## 6. Supporting Measures to Reduce Replay Risk

### Sender-Constrained Refresh Tokens

A refresh token can be **bound to the sender**, for example via mutual TLS (mTLS) or Demonstration of Proof-of-Possession (DPoP). In that case, obtaining the token string alone is not enough; the refresh request must also prove possession of the corresponding key.

According to the OAuth 2.0 Security Best Current Practice (RFC 9700), refresh tokens issued to **public clients** must use **rotation or sender-constraining** to detect or prevent use of exposed tokens. The two approaches can be combined when appropriate for the architecture and risk level.

Note: if the sender's private key is also stolen, sender-constraining can lose its effectiveness. With DPoP, proof verification also requires specific checks such as signature, target method/URI, timestamp, and proof replay protection; do not confuse **DPoP proof** replay with **refresh token** reuse.

### Limiting Scope and Lifetime

- Bind the refresh token to the right **client**, user, granted permissions, and appropriate resources/scopes; do not allow it to escalate privileges beyond the original authorization.
- Enforce an absolute lifetime and/or inactivity timeout per policy; rotation does not mean a session can be extended indefinitely.
- Use HTTPS on all relevant hops; do not pass tokens via URLs, logs, or analytics systems.
- Protect storage: server-side apps can use appropriate secret/session stores; mobile apps use OS-protected storage; web apps should consider a BFF or `Secure`, `HttpOnly`, `SameSite` cookies along with appropriate CSRF defenses. `HttpOnly` cookies alone do not eliminate all XSS or session abuse risks.
- Use short-lived access tokens to limit impact after a family is revoked. Self-contained JWT access tokens can typically still be accepted by a resource server until expiration unless revocation/denylist or server-side state checks are in place.

### Revocation and Incident Response

When reuse is confirmed per policy:

1. Revoke the affected family and all still-valid child refresh tokens.
2. Prevent issuing any further refresh or access tokens from that family.
3. Log a security event; optionally notify the user and require re-authentication.
4. Consider revoking or blocking already-issued access tokens if the architecture supports it; otherwise account for their remaining lifetime.
5. Do not automatically revoke all sessions across all devices if only one family is affected, unless the risk level or security policy requires it.

## 7. Observability, Testing, and Operations

Events worth monitoring include **refresh_rotated**, **refresh_reuse_detected**, **refresh_family_revoked**, **refresh_binding_mismatch**, and **refresh_failed**. Useful audit fields are `family_id`, `token_id` or an appropriately processed digest, `client_id`, `request_id`, timestamp, reason, and device/IP indicators at the necessary level. **Never write raw refresh tokens, access tokens, private keys, or secrets** into logs or error responses.

Essential test scenarios:

- Exchanging valid RT0 returns RT1; RT0 can no longer be exchanged again.
- Resubmitting RT0 after rotation revokes the family; RT1 can no longer be exchanged either.
- Two concurrent requests using RT0 create at most **one** valid successor; state remains consistent.
- If the response of the first exchange is lost, a retry is handled according to the chosen policy and does not accidentally fork the token chain.
- Nonexistent tokens, wrong client, wrong sender binding, expired tokens, or revoked families are all rejected.
- After revocation, already-issued access tokens are handled accurately with the introspection/denylist mechanism or actual lifetime.
- The system still recognizes `USED` tokens that existed within the state retention window; data cleanup does not break the detection capability required by policy.

Monitor reuse rates by client, application version, device, and deployment time. If this rate spikes right after a client refresh code change, the cause may be a concurrency or retry bug; you must still handle it per security policy while fixing the source of the bug. Multi-instance systems must test race conditions against a real database or an environment with equivalent synchronization characteristics.

## 8. Common Misconceptions

**"A JWT with a valid signature cannot be replayed."** False. A signature ensures the authenticity and integrity of claims, not that a JWT has never been used before. Rotation still requires server-side state.

**"Having refresh token rotation stops every attack."** False. Rotation helps **detect reuse**, usually after at least one successful token exchange has occurred. If a stolen token is used first or the attacker obtains the new refresh token, impact can still occur.

**"Detecting RT0 reuse proves the party sending RT0 the second time is the attacker."** False. The legitimate user may also be the second caller after an attacker exchanged the token first, or the app may have retried due to a network error.

**"Once a refresh token is revoked, current access tokens become invalid immediately."** Not automatically true. That depends on whether resource servers check state, use a denylist/introspection mechanism, or validate JWTs independently.

**"Locking the refresh endpoint on a single instance is enough."** Insufficient in a multi-instance system. Rotation operations must use synchronized state that is consistent across instances.

## 9. Knowledge Check

1. Why must information about **USED** tokens be retained after issuing a new token?
2. If both the user and an attacker hold RT0, can the system reliably determine who the legitimate owner is from request ordering alone?
3. What happens when two requests both read RT0 as `ACTIVE` and both issue new tokens without locking or CAS?
4. Why should you avoid throwing an exception that rolls back the transaction right after recording a family revocation decision?
5. How does a sender-constrained refresh token change the conditions required to use a stolen token, and what risks remain?
6. When a family is revoked, why can an already-issued JWT access token continue working for a short time?

**Takeaway:** Refresh token replay detection relies on **rotation + reliable usage state + atomic updates**. A signal that an old token was reused helps the system block further refreshes in a potentially compromised session, while still requiring proper handling of retries, concurrency, sender binding, and already-issued access tokens.

## References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** refresh token grant and token endpoint errors (especially Sections 6 and 5.2).
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** recommendations for refresh token protection, rotation, and sender-constraining.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** mechanism for binding tokens to keys and verifying proofs.
