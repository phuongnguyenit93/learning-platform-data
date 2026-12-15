# Add Refresh Token Rotation

## 1. Project Objectives

A refresh token allows an OAuth client to obtain a new access token when the current access token expires without forcing the user to log in every time. Because refresh tokens are typically long-lived and sent only to the authorization server, they are high-value credentials. If a refresh token is stolen, an attacker can keep obtaining new access tokens within the granted session and permissions.

**Refresh token rotation** is a mechanism where, on each successful refresh, the authorization server issues a new refresh token and invalidates the refresh token that was just used. If an old refresh token is presented again after rotation, the server can treat that as a sign of token duplication and revoke the entire associated token family.

This project builds rotation for a hypothetical OAuth authorization server and tests the flow from the token endpoint down to the data store. Learners will design token families, store only hashes of refresh tokens, handle atomic rotation, detect reuse, revoke families, and test race conditions under concurrent refresh requests.

Expected outcomes:

- Refresh tokens are high-entropy random strings, not self-verifiable JWTs validated at resource servers.
- The server stores only the hash of the refresh token.
- A refresh token can be successfully consumed only once.
- Each successful refresh creates a new token within the same family.
- Reusing a consumed token triggers reuse detection and family revocation per policy.
- Clients are bound to tokens; another client's token cannot be used.
- Idle and absolute lifetimes are enforced; rotation does not extend sessions indefinitely.
- State updates and new token issuance are performed atomically.
- Logs, traces, and audits contain no raw refresh tokens.

This project focuses on refresh tokens in OAuth 2.0. ID tokens and access tokens still serve their distinct roles: access tokens call resource servers, ID tokens serve OIDC clients, and refresh tokens are sent only to the token endpoint under the refresh grant.

## 2. Scenario and Architecture

Suppose a web/mobile application has completed the Authorization Code Flow with PKCE. After the user logs in, the authorization server issues:

- A short-lived access token, e.g., 5 minutes.
- A longer-lived refresh token, e.g., 14-day idle TTL and 30-day absolute TTL per illustrative policy.
- A Client ID identifying the application that received the token.
- Subject and grant/session identifying the user, consent, and granted permissions.

When the access token expires, the client sends the refresh token to the token endpoint. The authorization server authenticates the client or verifies sender binding depending on client type, validates the refresh token, consumes the old token, and issues a new token.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token Store
    C->>AS: POST /token (grant_type=refresh_token, RT-1)
    AS->>AS: Authenticate client / verify sender binding
    AS->>DB: Hash lookup RT-1
    DB-->>AS: Active token, family F-1
    AS->>DB: Consume RT-1 + insert RT-2 (atomic)
    DB-->>AS: Commit success
    AS-->>C: New access token + RT-2
    Note over C,DB: RT-1 is no longer usable
    C->>AS: Later refresh with RT-1
    AS->>DB: Detect consumed token reuse
    AS->>DB: Revoke active tokens in family F-1
    DB-->>AS: Family revoked
    AS-->>C: invalid_grant
```

A token family is the group of refresh tokens descending from the same authorization grant/session. Tokens in a family chain together across rotations. When reuse is detected, the server revokes remaining active refresh tokens in the family so the holder of a stolen copy can no longer continue refreshing.

## 3. Token and Data Design

### 3.1. Generating Refresh Tokens

A refresh token should be an opaque random value generated using a cryptographically secure random number generator. For example, use 32 random bytes encoded as unpadded URL-safe Base64. 32 bytes provide 256 bits of entropy; never generate tokens using plain UUIDs, timestamps, usernames, `Math.random()`, or predictable data.

Java example:

```java
SecureRandom secureRandom = new SecureRandom();

byte[] randomBytes = new byte[32];
secureRandom.nextBytes(randomBytes);

String refreshToken = Base64.getUrlEncoder()
    .withoutPadding()
    .encodeToString(randomBytes);
```

The raw token value is returned only to the client in the TLS response. The server computes a hash for lookup and stores the hash, never the raw token. For high-entropy random tokens, SHA-256 is appropriate for creating lookup digests; slow password hashing like bcrypt is unnecessary because tokens are not human-chosen passwords. You can use HMAC-SHA-256 with a dedicated secret pepper if the architecture requires extra protection against database dumps, provided pepper versioning and rotation are managed.

Example:

```java
byte[] digest = MessageDigest.getInstance("SHA-256")
    .digest(refreshToken.getBytes(StandardCharsets.US_ASCII));

String tokenHash = Base64.getUrlEncoder()
    .withoutPadding()
    .encodeToString(digest);
```

Use the exact same normalization and encoding function at creation time and lookup time. Never log raw tokens, full hashes, request bodies, or Authorization headers.

### 3.2. Token Family Model

Families and tokens can be split into two tables to manage session state and the rotation chain.

```sql
CREATE TABLE refresh_token_family (
    family_id           UUID PRIMARY KEY,
    subject_id          VARCHAR(200) NOT NULL,
    client_id           VARCHAR(200) NOT NULL,
    grant_id             VARCHAR(200) NOT NULL,
    created_at           TIMESTAMP WITH TIME ZONE NOT NULL,
    absolute_expires_at  TIMESTAMP WITH TIME ZONE NOT NULL,
    revoked_at           TIMESTAMP WITH TIME ZONE NULL,
    revoke_reason        VARCHAR(50) NULL
);

CREATE TABLE refresh_token (
    token_id          UUID PRIMARY KEY,
    family_id         UUID NOT NULL REFERENCES refresh_token_family(family_id),
    token_hash        VARCHAR(128) NOT NULL UNIQUE,
    parent_token_id   UUID NULL REFERENCES refresh_token(token_id),
    replaced_by_id    UUID NULL REFERENCES refresh_token(token_id),
    issued_at         TIMESTAMP WITH TIME ZONE NOT NULL,
    expires_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    consumed_at       TIMESTAMP WITH TIME ZONE NULL,
    revoked_at        TIMESTAMP WITH TIME ZONE NULL
);

CREATE INDEX idx_refresh_token_family
    ON refresh_token(family_id);
```

The schema above is an illustrative model; UUID types, timestamps, and indexes should be adapted to your database. You may add sender key thumbprint, device session ID, tenant ID, last used time, or version per policy. You do not need to store raw tokens or all issued access tokens in the refresh token table.

Invariants to maintain:

1. `token_hash` is unique.
2. Each token belongs to exactly one family.
3. Each family is bound to the granted subject, client, and grant/session.
4. A token with `consumed_at` set cannot be consumed again.
5. A token with `revoked_at` set or belonging to a revoked family cannot be refreshed.
6. `expires_at` never exceeds the family's `absolute_expires_at`.
7. Only one current token may be refreshed in a normal rotation chain.
8. Every update to the old token and insertion of the new token must commit in the same transaction.

### 3.3. Idle Expiry and Absolute Expiry

Two time limits address two different goals:

- **Idle expiry:** the session expires if the refresh token goes unused for a period of time.
- **Absolute expiry:** caps the maximum total lifetime of the authorization grant/family, even if the client keeps refreshing regularly.

On rotation, the new token can receive a fresh idle expiry calculated from the current time, but must never exceed the family's absolute expiry. If each refresh simply added 30 days with no absolute cap, a session could survive indefinitely.

Illustrative policy example:

```yaml
refresh_token_policy:
  idle_ttl: 14d
  absolute_ttl: 30d
  rotate_on_use: true
  revoke_family_on_reuse: true
  bind_to_client: true
  require_sender_constraint_for_public_clients: true
```

Numbers must be chosen based on risk level, UX, and business requirements. Do not treat sample policy values as a universal standard for every application.

## 4. Refresh and Rotation Flow

### 4.1. Request to the Token Endpoint

The client sends a refresh grant per OAuth 2.0:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=refresh_token
&refresh_token=<RAW_REFRESH_TOKEN>
```

For confidential clients, authenticate the client via its registered method, such as a protected client secret, private-key JWT, or mTLS. For public clients, there is no trustworthy client secret to authenticate; apply refresh token rotation or sender-constrained refresh tokens per your threat model and current best practices.

Never send refresh tokens to resource servers. Never place tokens in URL query strings. Transmit only over TLS and never log request bodies.

### 4.2. Successful Processing Steps

The authorization server performs:

1. Authenticate the client or verify sender constraint.
2. Verify `grant_type=refresh_token`.
3. Compute the hash of the received refresh token and look up the token record.
4. Verify the token exists, is unexpired, unconsumed, and unrevoked.
5. Verify the family is active and has not passed absolute expiry.
6. Verify the token belongs to the matching client, subject, grant, tenant, and sender binding.
7. Check consent, account status, and current policy.
8. Preserve or narrow scopes/resources per OAuth rules; never escalate privileges.
9. Generate a new refresh token and its hash.
10. Within a single transaction, consume the old token, insert the new token, link parent/replacement relationships, and update idle expiry.
11. Commit the transaction.
12. Only after the commit succeeds, return the new raw refresh token along with the new access token to the client.

If inserting the new token fails, the transaction must roll back so the old token is not left marked consumed on its own. If the commit succeeds but the response is lost on the network, the client may retry the old token and trigger reuse detection. This is a security characteristic that must be accounted for in UX and protocol error handling.

### 4.3. Successful Response

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<NEW_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "<NEW_REFRESH_TOKEN>",
  "scope": "orders.read"
}
```

Responses should include `Cache-Control: no-store` and `Pragma: no-cache` per OAuth token response recommendations. The client must replace the old refresh token with the new token immediately upon receiving the response. Never record response bodies in logs or analytics.

## 5. Handling Reuse and Revoking the Token Family

### 5.1. What Is Reuse?

Reuse occurs when the server receives a refresh token that was already consumed in a previous rotation. For example:

- Client sends RT-1.
- Server marks RT-1 consumed and issues RT-2.
- Another request sends RT-1 again.
- Server detects that RT-1 was already consumed.

The server cannot always tell who is legitimate: the original client may have retried due to a lost response, or an attacker may be using a stolen copy. With rotation, reusing an old token is a signal of suspected compromise. Policy typically revokes the entire family to invalidate any newer refresh token held by the attacker or the legitimate client.

```mermaid
flowchart TD
    A["RT-1 active"] -->|"Successful refresh"| B["RT-1 consumed"]
    B --> C["RT-2 active"]
    C -->|"Next refresh"| D["RT-2 consumed"]
    D --> E["RT-3 active"]
    B -->|"RT-1 sent again"| F{"Reuse detected"}
    F --> G["Revoke family"]
    G --> H["RT-2 and RT-3 no longer usable"]
    G --> I["Require re-authentication"]
```

### 5.2. Revoking the Family

When reuse is confirmed per policy:

- Set `revoked_at` on the family.
- Record `revoke_reason=REFRESH_TOKEN_REUSE`.
- Mark all active refresh tokens in the family as revoked.
- Reject all subsequent refresh attempts for the family.
- Emit an audit/security event with correlation ID, client alias, pseudonymized family reference, and reason code.
- Optionally require user re-authentication and notify via a secure channel if risk level warrants it.

Never log raw tokens or token hashes for investigation. Never return detailed messages to the caller revealing whether the token record exists, was consumed, or whether the family was revoked; those details can help an attacker probe credential state. To the client, typically return OAuth `invalid_grant` with a generic error message.

### 5.3. Revocation Scope and Already-Issued Access Tokens

Revoking a refresh token family stops the client from requesting new access tokens. It **does not automatically invalidate already-issued JWT access tokens immediately** if resource servers verify signatures locally only.

To limit this window:

- Keep access token TTL short.
- For sensitive APIs, consider introspection or policy/session checks.
- Use a denylist, session version, or suitable revocation propagation mechanism.
- Revoke access tokens as supported by the AS and resource server architecture.
- Explicitly define logout/reuse responses and access token revocation SLAs.

## 6. Handling Race Conditions and Concurrent Requests

This is the most critical part of the implementation. If two requests send RT-1 nearly simultaneously, both must not succeed and create separate RT-2 and RT-3 tokens.

### 6.1. Consume Using Conditional Update

Do not implement a read-active-then-update-consumed flow across separate statements without atomic conditions. Two transactions could both read the active state before either updates it.

Use a conditional update:

```sql
UPDATE refresh_token
SET consumed_at = :now,
    replaced_by_id = :new_token_id
WHERE token_hash = :token_hash
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > :now;
```

Only when the updated row count equals 1 may the request proceed to insert the new token. If the row count is 0, distinguish between a nonexistent/invalid token and an already consumed/revoked token in a way that does not leak information to the client.

You can use row locks (`SELECT FOR UPDATE`), optimistic versioning, or atomic compare-and-set depending on the database. Whichever approach is chosen, the invariant must hold under concurrent load.

### 6.2. Transactions and Reuse Handling

A typical rotation transaction:

```text
BEGIN;

1. Lock token/family record by token hash.
2. Verify family, client, expiry, sender binding, and grant.
3. If token is still active:
   a. Conditionally consume old token.
   b. Insert new token with new hash.
   c. Record replaced_by/parent relationship.
   d. Commit.
4. If token is already consumed:
   a. Mark family revoked.
   b. Revoke active tokens in the family.
   c. Commit the revocation decision.
5. Return response after commit.

COMMIT;
```

Subtle detail: if reuse is detected and you throw an exception that rolls back the transaction, the family revocation will also be rolled back. Design it so **the revocation decision is committed before returning the error**. You can return a domain result `REUSE_DETECTED` from the transaction and have the controller map it to OAuth `invalid_grant` after commit, or use a dedicated controlled transaction. Never let an exception handler accidentally roll back security state.

### 6.3. Two Concurrent Requests

Suppose requests A and B both present RT-1:

- A locks or consumes RT-1 successfully.
- B must wait or its conditional update returns 0 rows.
- A inserts RT-2 and commits.
- B re-reads RT-1's state, determines the token was already consumed, and applies the reuse policy.
- If the policy revokes the family immediately on reuse, RT-2 is also revoked; the client must log in again.

The system must never return two new refresh tokens for two requests presenting the same old token. If using optimistic locking, check version conflicts and never automatically retry token issuance as a fresh refresh.

### 6.4. Retries After Lost Responses

A tricky case: the server commits RT-2, but the response is lost; the client does not know RT-1 was used and retries RT-1. The server sees reuse and may revoke the family.

This is a tradeoff between replay protection and network resilience. Do not arbitrarily allow reusing old tokens during a grace period without a mechanism to distinguish a legitimate retry from an attacker. If retries must be supported, design an idempotency protocol with client binding, request keys, short windows, and protected storage of the new response; storing raw refresh tokens or freely allowing old tokens to be reused weakens rotation. For a foundational project, choosing strict rotation and requiring re-authentication when a refresh outcome is ambiguous is easier to verify securely.

## 7. Java Service Pseudocode

This is pseudocode illustrating step order and transaction boundaries; repository names, exceptions, and transaction APIs must be adapted to your project's framework.

```java
RefreshResult rotate(AuthenticatedClient client, String rawRefreshToken) {
    String tokenHash = tokenHasher.sha256(rawRefreshToken);

    return transaction.execute(status -> {
        RefreshToken token = repository.findByHashForUpdate(tokenHash)
            .orElse(null);

        if (token == null) {
            return RefreshResult.invalidGrant();
        }

        RefreshTokenFamily family =
            familyRepository.findByIdForUpdate(token.familyId());

        if (!client.id().equals(family.clientId())) {
            return RefreshResult.invalidGrant();
        }

        Instant now = clock.instant();

        if (family.revokedAt() != null
                || !now.isBefore(family.absoluteExpiresAt())
                || !now.isBefore(token.expiresAt())
                || token.revokedAt() != null) {
            return RefreshResult.invalidGrant();
        }

        if (token.consumedAt() != null) {
            familyRepository.revoke(family.id(), now,
                                    "REFRESH_TOKEN_REUSE");
            tokenRepository.revokeActiveFamilyTokens(family.id(), now);
            return RefreshResult.reuseDetected();
        }

        policy.assertAccountAndGrantActive(family);
        policy.assertSenderBinding(client, token, family);

        String newRawToken = tokenGenerator.generate();
        String newHash = tokenHasher.sha256(newRawToken);
        Instant newExpiry = min(
            now.plus(policy.idleTtl()),
            family.absoluteExpiresAt()
        );

        UUID newTokenId = UUID.randomUUID();

        int consumed = tokenRepository.consumeIfActive(
            token.id(), now, newTokenId
        );

        if (consumed != 1) {
            // Concurrent request may have consumed the same token.
            return handleConcurrentReuseAndRevoke(family, now);
        }

        tokenRepository.insert(
            newTokenId, family.id(), newHash, token.id(),
            now, newExpiry
        );

        return RefreshResult.rotated(newRawToken, newExpiry);
    });
}
```

The `transaction.execute` function here assumes a `reuseDetected` result commits normally. Do not throw an exception that triggers a rollback after marking revocation. When returning `rotated`, the controller only sends the response after the transaction commits successfully. If a transaction manager returns results before commit or the framework uses different transaction boundaries, verify actual runtime behavior.

In production code, never return raw refresh tokens from the repository layer. Only the service generates the new token and holds it in memory until the response is sent. Never store raw tokens in entities or debug strings.

## 8. Clients Must Update Refresh Tokens Safely

After a successful response, the client must replace the old token with the new token atomically in client storage:

1. Receive HTTPS response.
2. Confirm the response is valid and contains a new refresh token if required by rotation policy.
3. Write the new token to secure storage.
4. Only after writing succeeds, treat the refresh flow as complete and remove the old copy.
5. Never write tokens to application logs, crash reports, or analytics.

On mobile, use appropriate secure platform storage such as Keychain/Keystore-backed storage. On web, consider a BFF so refresh tokens never reside in JavaScript-accessible storage. If a browser client holds refresh tokens, design against XSS and protect according to platform capabilities; `HttpOnly` cookies can reduce JavaScript access to tokens, but require proper CSRF protection and cookie policies.

If a client has multiple tabs or multiple workers refreshing simultaneously, a single-flight/lock mechanism is required so only one refresh request is sent per session at a time. If multiple tabs share RT-1, the second tab can trigger reuse detection and revoke the family.

## 9. Scope, Resource, and Client Binding

Refreshing is not an opportunity to request additional permissions. The authorization server must bind the refresh token to the original grant:

- Client ID must match the client that received the token.
- Subject and grant/session must still be valid.
- New scopes must not exceed originally granted permissions; if the client requests narrower scopes, the AS may issue narrower scopes per policy.
- Resources/audiences must remain within the original grant scope or be explicitly permitted by the AS.
- Tenant and authorization context must still be valid.
- Consent, account state, and risk policies must be re-evaluated if needed.

For public clients, rotation helps detect reuse, and can be combined with sender-constrained refresh tokens such as DPoP or mTLS depending on platform support and threat model. Sender constraints bind tokens to a client's key/certificate; rotation and sender constraints address different aspects and complement one another.

## 10. Error Handling and Observability

Token endpoint scenarios requiring safe responses:

| Scenario | Typical OAuth Error | Behavior |
| --- | --- | --- |
| Nonexistent, expired, revoked, or reused refresh token | `invalid_grant` | Reject, issue no new token |
| Client authentication failure | `invalid_client` | Reject client authentication |
| Client not permitted to use grant | `unauthorized_client` | Do not perform rotation |
| Requested scope invalid/exceeds grant | `invalid_scope` | Do not escalate permissions |
| Storage/DB error or transaction failed to commit | `server_error` or system error per contract | Return no new token; old state must remain consistent |

Never disclose to the client whether the token hash exists, was consumed, or was revoked, as doing so enables state enumeration. On reuse, the server can return the same generic `invalid_grant` error while recording an internal audit event.

Audit events should include:

- Event: `refresh_token_rotation`.
- Outcome: `success`, `denied`, `reuse_detected`, `system_error`.
- Bounded reason code.
- Client alias, pseudonymized family reference, timestamp, and correlation ID.
- Service/region, transaction result, and policy version.

Never log raw refresh tokens, token hashes, new access tokens, request bodies, or client secrets. Never put tokens into trace baggage or metric labels. Useful metrics include successful rotation counts, reuse detected counts, invalid grant counts, transaction conflicts, refresh latency, and family revocation counts.

## 11. Step-by-Step Implementation Plan

### Step 1: Data Modeling

- Create family and token tables.
- Add a unique constraint on token hash.
- Add parent/replaced-by relationships.
- Add consumed/revoked states and absolute expiry.
- Design indexes for hash lookups and family-wide revocation.
- Define transaction isolation and locking strategy.

### Step 2: Build Token Generator and Hasher

- Use a CSPRNG to generate 32 bytes or entropy per policy.
- Encode as unpadded Base64URL.
- Hash with SHA-256 or key-managed HMAC.
- Write tests verifying new tokens differ and hashes are deterministic for identical inputs.
- Never log raw tokens/hashes.

### Step 3: Implement Initial Refresh Grant

- Authenticate client.
- Validate refresh token and family.
- Validate account, consent, scope, resource, and expiry.
- Issue initial access token and refresh token.
- Create family and token records.
- Return response with `no-store`.

### Step 4: Implement Atomic Rotation

- Conditionally consume old token.
- Generate new token and insert in the same transaction.
- Link parent/replacement.
- Cap expiry by idle and absolute TTLs.
- Return response only after commit.

### Step 5: Implement Reuse Detection

- Detect already-consumed tokens.
- Revoke the family and all active tokens in the family.
- Commit revocation state before returning `invalid_grant`.
- Write an audit event without credentials.
- Require user re-authentication.

### Step 6: Protect the Client

- Store new tokens securely and replace old tokens.
- Implement single-flight refresh across multiple tabs/workers.
- Handle post-commit network timeouts per policy.
- Never retry old refresh tokens infinitely.
- Never send refresh tokens to resource APIs.

### Step 7: Testing and Operations

- Run functional, concurrency, and failure-injection tests.
- Measure reuse rates and false positives caused by client retries.
- Set up alerts for abnormal reuse spikes.
- Write runbooks for revoking families and related sessions.
- Verify how long already-issued access tokens remain valid after family revocation.

## 12. Mandatory Test Suite

| Test Case | Setup | Expected Result |
| --- | --- | --- |
| First refresh | Active token, matching client | Issues new access token and new refresh token |
| Old token after rotation | RT-1 already consumed | `invalid_grant`, reuse detected and family revoked per policy |
| Random refresh token | Hash does not exist | `invalid_grant`, no token created |
| Idle TTL expired | Token/family idle expired | Rejected |
| Absolute TTL expired | Family reached absolute expiry | Rejected even if token was recently used |
| Family revoked | Prior logout or revocation | Rejected |
| Different client uses token | Client ID mismatch | Rejected |
| Wrong sender binding | DPoP key/certificate mismatch | Rejected |
| Scope expansion | Requests permissions outside grant | Rejected or restricted to allowed subset per policy |
| DB insert new token fails | Consume and insert in same transaction | Rollback, old RT stays consistent per transaction |
| Two concurrent requests | Same RT-1 sent in parallel | No two successful rotations; reuse policy enforced |
| Response lost after commit | Server committed RT-2, client retries RT-1 | Reuse detected per strict policy |
| Reuse RT-1 after RT-2 issued | RT-1 consumed, RT-2 active | Family revoked and RT-2 cannot refresh |
| Log check | Token with test canary marker | Raw token and hash do not appear in logs/traces |
| Logout | Revoke family | All refresh tokens in the family are rejected |

### 12.1. Concurrency Testing

Create a barrier so two threads submit the same refresh token simultaneously. Verify:

- Two new tokens are never successfully issued from RT-1.
- The database never holds two active child tokens for the same parent in a rotation chain.
- Family state is consistent after the second request detects reuse.
- Revocation is not rolled back when the controller returns an OAuth error.
- No raw token appears in logs.

Run tests against a database engine matching production if possible. H2 or mock repositories may not accurately reproduce the locking and isolation semantics of PostgreSQL/MySQL. For concurrency, include at least one integration test using a real database or equivalent container.

### 12.2. Transaction Rollback Testing

Simulate an insert failure for RT-2 after consuming RT-1. The outcome must be a transaction rollback: RT-1 remains active and no new token is issued. Then execute a valid refresh again and verify rotation succeeds.

Another test must simulate reuse, mark the family revoked, and return `invalid_grant`; confirm the revoked state committed and was not rolled back by controller exception mapping.

## 13. Project Acceptance Criteria

- [ ] Refresh tokens are generated with a CSPRNG, high-entropy, and opaque.
- [ ] Database stores only hashes, never raw refresh tokens.
- [ ] Family is bound to the exact subject, client, and grant/session.
- [ ] Old refresh token is consumed atomically during rotation.
- [ ] New token is inserted in the same transaction as consuming the old token.
- [ ] Each parent has at most one valid replacement.
- [ ] Reuse of a consumed token is detected and the family is revoked per policy.
- [ ] Family revocation is committed before returning errors; never rolled back by exceptions.
- [ ] Both idle TTL and absolute TTL are enforced.
- [ ] Rotation does not expand scopes/resources beyond the grant.
- [ ] Client binding and sender constraints are verified per client type.
- [ ] Client stores new tokens safely, implements single-flight refresh, and handles retries clearly.
- [ ] Tests cover race conditions, transaction failures, lost responses, logout, and reuse.
- [ ] Issued access tokens have an explicit TTL/revocation policy.
- [ ] Logs, traces, metrics, and error responses never leak raw tokens/hashes.

## 14. Self-Check Questions

**1. Why should the server store only hashes of refresh tokens?**

If the database is read without authorization, an attacker cannot extract raw credentials to use directly for refreshing. Refresh tokens have high entropy so a fast hash like SHA-256 is suitable for lookups; unlike human passwords, tokens do not need slow password hashing.

**2. Why must consuming the old token and inserting the new token happen in the same transaction?**

To avoid a state where the old token is invalidated without creating a new token, or two concurrent requests both use the old token and issue two new tokens.

**3. What does reusing an old token indicate?**

It could be a retry from a lost response or a sign of a copied token. With strict rotation, reuse is a compromise signal; servers typically revoke the entire family to block further refreshes.

**4. Does revoking a refresh token family immediately invalidate already-issued JWT access tokens?**

Not if resource servers validate JWTs locally only. Access tokens can remain valid until `exp`; short TTLs, introspection, denylists, or session/policy checks are required if rapid revocation is needed.

**5. Why does rotation need an absolute expiry?**

If only idle TTL is reset on each refresh, a session could continue indefinitely. Absolute expiry caps the total lifetime of the grant/family.

**6. How should two concurrent refresh requests be handled?**

Use row locks or conditional updates/optimistic locking so only one request can consume the old token. The remaining request must observe the already-consumed state and apply the reuse policy.

**7. Should a grace period be allowed for clients to retry an old refresh token?**

Only when there is a secure idempotency protocol with client binding, short windows, and protected response storage. Freely allowing old tokens to be reused weakens replay detection. This project uses strict rotation and requires re-authentication when outcomes are ambiguous.

## Reference Standards

- [RFC 6749 – The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant, token endpoint, and `invalid_grant` error.
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token rotation, sender-constrained refresh tokens, and reuse detection.
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens to client keys.
- [RFC 8705 – OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication and certificate-bound tokens.
- [RFC 7009 – OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth security practices.
