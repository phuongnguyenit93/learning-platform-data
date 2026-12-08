# Refresh token rotation and reuse detection

Refresh tokens allow a client to request a new access token when the current access token expires without requiring the user to log in again each time. Because refresh tokens typically have longer lifetimes and can mint multiple access tokens, they are high-value credentials. If stolen, a refresh token can allow an attacker to maintain access beyond the lifetime of a single access token.

**Refresh token rotation** limits this risk by issuing a new refresh token after each successful use and invalidating the old token. **Reuse detection** detects cases where an old token is used again, an indicator that the token may have been copied or that two parties are using the same session. When reuse is detected, the authorization server can revoke the entire related group of tokens (*token family*) and require re-authentication.

This is part of designing API Security per authentication flow: verifying the client, checking session status, handling concurrency races, protecting tokens during storage and transmission, and monitoring anomalous refresh attempts. Merely swapping the token string after each call without managing lifecycle and relationships between tokens will not produce reliable replay detection.

## 1. Access tokens and refresh tokens have different roles

| Token type | Purpose | Common characteristics |
|---|---|---|
| Access token | Sent to resource servers to access APIs | Short-lived; carries scopes/claims or permission references; may be a JWT or opaque token |
| Refresh token | Sent to the authorization server to request a new access token | Longer-lived; not used to call resource APIs; must be protected like a long-lived credential |

Clients must send refresh tokens only to the authorization server's token endpoint over TLS. Resource servers should not accept refresh tokens in place of access tokens. Refresh tokens should also not carry business data that the client can interpret on its own as access permissions.

For example, an access token might have a 5 to 15 minute lifetime, while a refresh token has a longer session-policy lifetime. These are only configuration examples; actual lifetimes must be based on data sensitivity, fraud detection capability, user experience, and session revocation capability.

## 2. How does rotation work?

Each refresh token may only be used successfully once. When the client presents the current token, the authorization server verifies it, marks it as consumed, and issues a successor token. The new token belongs to the same token family and becomes the only valid token for continuing refreshes in that session.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant DB as Token Store
    C->>AS: Refresh token R1
    AS->>DB: Check R1 and lock record
    DB-->>AS: R1 valid, unused
    AS->>DB: Mark R1 used, create R2
    DB-->>AS: Commit transaction
    AS-->>C: New access token + refresh token R2
    Note over C,DB: R1 can no longer be used successfully
    C->>AS: Refresh token R2 on next request
    AS->>DB: Verify and rotate R2 to R3
    AS-->>C: New access token + refresh token R3
```

A chain of tokens is linked into a family:

```text
Family F
  R1 (consumed) -> R2 (consumed) -> R3 (active)
```

Each rotation must execute as an atomic transaction: invalidating the old token and creating the new token must either both succeed or both roll back. If the server invalidates the old token and fails before saving the new token, the client may lose its session. If it creates the new token without invalidating the old one, both tokens remain usable and rotation loses its purpose.

## 3. Token family and reuse detection

A token family is the set of refresh tokens issued sequentially within the same session or grant. The server must retain this relationship to know which session an old token belongs to and to revoke the entire session when replay is detected.

Suppose a user logs in on a device and receives `R1`. Then:

1. The legitimate client uses `R1`; the server marks `R1` as used and issues `R2`.
2. An attacker possesses a copy of `R1` and submits it later.
3. The server sees that `R1` has already been consumed. Because `R1` belongs to an active family, this is reuse.
4. The server revokes the family containing `R1`, `R2`, and any subsequent tokens, then rejects the refresh.
5. The client must repeat the authentication or authorization flow per policy.

```mermaid
flowchart TD
    A[Receive refresh token] --> B{Token exists and belongs to valid client?}
    B -->|No| X[Reject grant]
    B -->|Yes| C{Family still active?}
    C -->|No| X
    C -->|Yes| D{Token already used or revoked?}
    D -->|Already used| E[Mark family compromised/revoked]
    E --> F[Revoke all refresh tokens in family]
    F --> G[Record audit event and require re-authentication]
    D -->|Unused| H{Token valid in time and binding?}
    H -->|No| X
    H -->|Yes| I[Consume old token and create next token]
    I --> J[Commit then return new tokens]
```

Reuse detection is a signal of possible credential cloning or concurrent session use. It does not prove which party is the legitimate owner. If the attacker uses the stolen token before the real client does, the attacker may receive the next token; the real client's subsequent use then exposes the reuse. Therefore, rotation must be combined with device protection, client authentication, sender-constrained tokens where appropriate, reasonable session lifetimes, and monitoring.

## 4. Data design for managing token families

Family and individual token states can be stored in two tables. Simplified example:

```sql
CREATE TABLE refresh_token_family (
    family_id UUID PRIMARY KEY,
    subject_id VARCHAR(200) NOT NULL,
    client_id VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    last_used_at TIMESTAMP NOT NULL,
    idle_expires_at TIMESTAMP NOT NULL,
    absolute_expires_at TIMESTAMP NOT NULL,
    revoked_at TIMESTAMP NULL,
    revoke_reason VARCHAR(40) NULL,
    sender_key_thumbprint VARCHAR(200) NULL
);

CREATE TABLE refresh_token (
    token_id UUID PRIMARY KEY,
    family_id UUID NOT NULL REFERENCES refresh_token_family(family_id),
    token_hash VARCHAR(128) NOT NULL UNIQUE,
    issued_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    consumed_at TIMESTAMP NULL,
    revoked_at TIMESTAMP NULL,
    replaced_by UUID NULL REFERENCES refresh_token(token_id)
);
```

This is an illustrative model; timestamp types, indexes, foreign keys, and partitioning strategies must be adapted to the database. Statuses should follow clear conventions, such as family `ACTIVE`, `REVOKED`, `EXPIRED`; individual tokens are tracked via `consumed_at`, `revoked_at`, and `expires_at`.

Meaning of the fields:

- `subject_id` and `client_id` identify whom the session was issued to and for which client.
- `family_id` links all successive tokens in the same session.
- `token_hash` is the hash of the secret; the database does not store plaintext refresh tokens.
- `consumed_at` indicates the token was used for rotation.
- `replaced_by` traces the token chain and supports investigation.
- `idle_expires_at` limits inactivity duration; `absolute_expires_at` limits total session lifespan.
- `sender_key_thumbprint` can store the key thumbprint if the token is bound to a client key.

It is not strictly necessary to store all old tokens indefinitely. Minimal records can be kept for the period required to detect reuse and satisfy audit requirements, then purged according to retention policy. However, deleting old tokens too early eliminates the ability to detect reuse of consumed tokens.

## 5. Generating and storing refresh tokens securely

Refresh tokens must have high entropy, be unpredictable, and carry no inferable meaning. A common approach is generating a cryptographically random secret of at least 256 bits, Base64 URL-safe encoding it, and pairing it with a random selector or ID to look up the record.

Example format:

```text
<token-id>.<random-secret>
```

`token-id` locates the record; `random-secret` is the secret portion. The server stores only a hash of the secret, such as SHA-256 or HMAC-SHA-256 with a dedicated server-side key. Because the secret has very high random entropy, a cryptographic hash is appropriate for verification; do not use slow password hashes like BCrypt for high-entropy random tokens. If using HMAC, the pepper key must be managed and rotated securely.

When receiving a token, the server looks up the record by selector, recomputes the secret hash, and compares safely without depending on the position of the first differing byte (*constant-time comparison*) when comparing in application code. Never write raw tokens into databases, logs, traces, analytics, or error messages.

Additional principles:

- Generate tokens using a cryptographically secure random number generator; never use timestamps, sequential UUIDs, or standard `Random` as secrets.
- Transmit tokens only over TLS and send only to the exact authorization server address.
- Never place refresh tokens in URLs, query strings, or referrers.
- Restrict read permissions on the token store; encrypt disks/backups per data policy and protect encryption keys.
- Never return refresh tokens in cached responses; set appropriate cache headers such as `Cache-Control: no-store` and `Pragma: no-cache` on token responses.
- Keep tokens in memory for minimal duration and avoid including them in exception messages.

## 6. Refresh processing flow at the authorization server

A refresh request must pass multiple checks before issuing new tokens:

1. **Identify the client:** for confidential clients, authenticate the client via its registered mechanism. For public clients, verify `client_id` and client/grant binding per policy; never assume `client_id` itself is a secret.
2. **Verify the token:** parse the selector, look up the record, compare the secret hash, and verify the associated family.
3. **Check the family:** the family must still be active, not revoked, and within its absolute lifetime.
4. **Check token status:** the token must not be expired, revoked, or already consumed.
5. **Check binding:** if the token is bound to a client, device, or sender-constrained key, the request must prove the corresponding binding.
6. **Check re-issuance permissions:** scopes/resources must not expand beyond the original grant; consent and account status conditions must still be valid.
7. **Atomic rotation:** mark the current token as used, create the new token in the same family, and update activity timestamps within a single transaction.
8. **Return response:** return the next access token and refresh token only after the commit succeeds.

In OAuth 2.0, refresh tokens are sent to the token endpoint using `grant_type=refresh_token`; the server returns `invalid_grant` when the grant or token is no longer valid. Do not reveal details to an attacker about whether the token failed because it does not exist, was already used, or the family was revoked. Investigation details are recorded in internal audit logs.

## 7. Rotation must be safe under concurrent requests

A common scenario is two refresh requests submitting `R1` nearly simultaneously. If the server simply reads status and then updates without locking or an atomic condition, both requests may observe `R1` as unused and issue `R2a` and `R2b`. That results in two active token branches and ambiguous reuse detection.

The server must ensure only one request wins. This can use row-level locking (`SELECT ... FOR UPDATE`), optimistic locking, or a conditional compare-and-swap statement. Conceptual transaction example:

```sql
BEGIN;

SELECT *
FROM refresh_token
WHERE token_id = :token_id
FOR UPDATE;

-- Application verifies family, hash, expiry, consumed_at, and revoked_at.
-- If the token is still valid:

UPDATE refresh_token
SET consumed_at = CURRENT_TIMESTAMP,
    replaced_by = :new_token_id
WHERE token_id = :token_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL;

-- Proceed only if exactly one row was updated.
INSERT INTO refresh_token (...)
VALUES (... :new_token_id, :family_id, :new_token_hash, ...);

UPDATE refresh_token_family
SET last_used_at = CURRENT_TIMESTAMP,
    idle_expires_at = :new_idle_expiry
WHERE family_id = :family_id
  AND status = 'ACTIVE';

COMMIT;
```

This is SQL pseudocode: verify the updated row count, that the family remains active, and that timestamps do not exceed `absolute_expires_at` before committing. If any step fails, roll back the entire transaction. Unique constraints and foreign keys help prevent duplicate tokens or invalid relationships, but they do not replace status validation logic.

When two requests race, the first request consumes the token. The second request, after acquiring the lock, sees the token is already used and may trigger reuse detection. This can happen when two tabs or two components of the same client refresh simultaneously, not necessarily because of an attacker.

Therefore, clients should implement *single-flight refresh*: at any moment only one refresh flow runs per session, and other API requests wait for that result and then use the new access token. For multi-process or multi-tab applications, use appropriate coordination mechanisms such as shared workers, cross-process locks, or session state synchronization.

Do not add a broad grace period where every request reusing an old token is accepted. That weakens single-use semantics and can mask replay attacks. If a system genuinely must handle retries when a response is lost after server commit, design an explicitly bound retry protocol—for example using sender-constrained keys, securely managed request identifiers, and time-limited stored idempotent results. Never return the next token simply because a caller resubmits an already-used refresh token without proving it is the same legitimate operation.

## 8. Handling reuse and revoking the family

When the server receives an already-consumed token within an active family, it should:

1. Mark the family as `REVOKED` or an equivalent state with reason `REFRESH_TOKEN_REUSE`.
2. Revoke all remaining active refresh tokens in the family.
3. Record an audit event containing subject/client, family ID, token ID, timestamp, IP/device signals, and correlation ID per privacy policy.
4. Reject the request with the appropriate OAuth error, typically `invalid_grant`.
5. Require the client to clear local credentials and re-authenticate; notify the user if risk and product requirements call for it.
6. Route the event into alerting or investigation workflows when anomalous reuse occurs.

Family revocation must be committed even though the request is rejected. In code, do not throw an exception that rolls back the transaction immediately after marking the family revoked. The transaction can return a `REUSE_DETECTED` outcome, commit the revocation, and let the HTTP layer translate the result into an `invalid_grant` error.

Revoking a family does not automatically invalidate previously issued access tokens. If access tokens are self-contained JWTs, resource servers may continue accepting them until `exp` unless an additional state check exists. Options to narrow this window include:

- Short-lived access tokens.
- Introspection or session/family status checks for high-risk APIs.
- Denylist by `jti` or session identifier when immediate revocation is needed, weighing storage cost and sync latency.
- Verifying account/session status on especially sensitive operations.

Choose mechanisms based on latency requirements, availability targets, and risk level. Never claim "the entire session has been revoked" if resource servers still accept old access tokens without checking state.

## 9. Lifetimes, logout, and other revocation events

Refresh tokens should be subject to at least two time limits:

- **Idle timeout:** the session expires if there is no refresh activity within a specified period.
- **Absolute lifetime:** the session expires after a maximum total time since issuance, even when the user is continuously active.

Rotation may update `idle_expires_at`, but it must never extend `absolute_expires_at` indefinitely. A successor token must also not have an expiration exceeding the family's lifetime. Lifetimes should be shorter for sensitive data access or devices with weaker protections.

Family revocation should also be triggered in appropriate cases:

- The user logs out of the current device.
- The user chooses to log out of all devices.
- The account is locked, deleted, or suspected of compromise.
- Password or authentication factors are changed per security policy.
- Consent or grant is revoked.
- The client is revoked, or signing keys or client credentials are leaked.
- Reuse or another risk event is detected.

Single-device logout should revoke the corresponding family. All-device logout can revoke all families for the subject. Scope must be clearly defined and communicated to the user; deleting cookies or tokens on the client does not replace server-side revocation.

## 10. Binding refresh tokens to clients or devices

Rotation detects reuse after an old token is used the first time. Sender-constrained tokens add another layer of protection by requiring the client to prove possession of a key bound to the token. If the token is copied without the attacker having the corresponding key, it is much harder to use from another device.

Available mechanisms depending on client type and infrastructure include:

- **mTLS:** binds credentials to client certificates in service-to-service environments or clients capable of managing certificates.
- **DPoP:** the client signs a proof with its private key to prove possession of the key bound to the token; the server verifies the proof, timestamp, HTTP method/URI, and replay protection per specification.
- **Client authentication:** confidential clients authenticate at the token endpoint using securely managed credentials.

`client_id` in a request is not proof that the caller owns the client. Public clients cannot reliably keep a client secret. For public clients, use rotation with reuse detection or sender-constrained refresh tokens per current OAuth policy; for confidential clients, continue authenticating clients and protecting tokens.

Do not rely on device fingerprinting as a sole secret. IP addresses, user-agents, and device attributes can change or be spoofed; they are useful as risk signals, not substitutes for cryptographic binding.

## 11. Client-side refresh token storage

A server may implement rotation properly yet sessions can still be stolen if the client stores tokens insecurely. Storage approaches depend on the application type:

- **Native apps:** prefer OS secure storage such as Keychain or Keystore; restrict backing up or syncing tokens off the device unless corresponding protection is designed.
- **Web apps with a backend-for-frontend (BFF):** keep refresh tokens on the backend; the browser uses `HttpOnly`, `Secure`, `SameSite` cookies as appropriate with CSRF protection for state-changing requests.
- **Pure SPAs:** minimize how long tokens exist in JavaScript-accessible storage; consider BFF or sender-constrained tokens. Do not treat `localStorage` as a secret vault because any same-origin JavaScript can read tokens if XSS occurs.
- **Service-to-service:** store secrets in a secret manager or use workload identity mechanisms; restrict read permissions, audit access, and rotate credentials.

When using cookies automatically attached to requests, evaluate CSRF and configure `SameSite` according to login flows. `HttpOnly` prevents JavaScript from reading cookies, but it does not by itself prevent XSS from performing actions on behalf of the user. CSP, output encoding, dependency hygiene, and XSS defenses remain essential.

## 12. Example processing logic in Spring

The following code is Java pseudocode illustrating the decision order; it is not a copy-paste-ready implementation. Repository methods must use transactions and row locks or an equivalent compare-and-swap mechanism.

```java
enum RefreshOutcome {
    ROTATED,
    INVALID_GRANT,
    REUSE_DETECTED
}

@Service
@RequiredArgsConstructor
class RefreshTokenService {
    private final RefreshTokenRepository tokenRepository;
    private final RefreshTokenFamilyRepository familyRepository;
    private final SecureTokenGenerator tokenGenerator;
    private final TokenHasher tokenHasher;

    @Transactional
    RefreshResult rotate(String rawToken, String clientId) {
        ParsedRefreshToken parsed = ParsedRefreshToken.parse(rawToken);

        RefreshToken current = tokenRepository
                .findByIdForUpdate(parsed.tokenId())
                .orElse(null);
        if (current == null || !tokenHasher.matches(
                parsed.secret(), current.getTokenHash())) {
            return RefreshResult.invalid();
        }

        RefreshTokenFamily family = familyRepository
                .findByIdForUpdate(current.getFamilyId())
                .orElse(null);
        if (family == null || !family.isActive()
                || !family.getClientId().equals(clientId)) {
            return RefreshResult.invalid();
        }

        if (current.isConsumed()) {
            family.revoke("REFRESH_TOKEN_REUSE");
            tokenRepository.revokeActiveTokens(family.getId());
            return RefreshResult.reuseDetected();
        }

        if (current.isExpired() || current.isRevoked()
                || !family.isWithinLifetime()) {
            return RefreshResult.invalid();
        }

        String nextRawToken = tokenGenerator.generate();
        RefreshToken next = RefreshToken.create(
                family.getId(), tokenHasher.hash(nextRawToken),
                family.nextTokenExpiry());

        current.consumeAndReplaceWith(next.getId());
        tokenRepository.save(next);
        family.touchWithinAbsoluteExpiry();

        return RefreshResult.rotated(nextRawToken);
    }
}
```

Here `RefreshResult.reuseDetected()` is a normal transaction return value so that the revocation commits; the controller layer only returns the error after the transaction completes. Ensure `findByIdForUpdate` locks the right record, the family is also locked in a consistent order to reduce deadlocks, and status updates succeed only while conditions still hold. If multiple code paths update a family, unify lock ordering.

In a real application, the example also needs extensions to verify issuer/client authentication, sender binding, scopes/resources, account status, idle timeout, absolute expiry, rate limiting, and audit events. Never issue an access token before the rotation transaction commits successfully.

## 13. Testing rotation and reuse detection

Testing must not only check that a new token is returned. Verify token store state and session effects:

| Scenario | Expected outcome |
|---|---|
| Valid current refresh token | Issues new access token and successor refresh token; old token is marked consumed |
| Reusing an old token after rotation | Detects reuse, revokes family, and returns `invalid_grant` |
| Using a token belonging to a different client | Rejects; does not issue tokens or expand grant |
| Wrong secret or nonexistent selector | Rejects with a response that does not reveal whether the token exists |
| Expired token or family past absolute lifetime | Rejects and does not create a successor token |
| Family already logged out/revoked | Rejects every token in the family |
| Two requests refreshing the same token simultaneously | Only one request can rotate; the other observes consumed state and follows reuse policy |
| Failure between consuming and creating new token | Transaction rolls back; never leaves old token invalidated without a successor |
| Failure after commit when response is lost | Retry is handled per designed policy; never silently accepts replay |
| Token family revoked | Subsequent refresh tokens cannot be used |
| Old JWT access tokens after family revocation | Behavior explicitly matches TTL, introspection, or supplemental revocation mechanism |
| Refresh token without valid sender proof | Rejects if grant requires sender constraint |

Include parallel integration tests to verify that locks and transactions actually work on the production database engine. Mock repositories do not prove atomicity or row-locking behavior.

## 14. Monitoring and investigating reuse

The authorization server should log key events:

- Successful refreshes and rotated families/tokens.
- Rejected refreshes due to invalid, expired, or revoked tokens or invalid clients.
- Reuse detections and revoked families.
- Client/device binding failures or invalid DPoP/mTLS proofs.
- Anomalous refresh rates or multiple families revoked from the same source or subject.
- Token store errors, transaction conflicts, and rising refresh latency.

Audit events should contain reference IDs for subject/client/family/token, timestamps, correlation IDs, and relevant risk signals. Never log raw refresh tokens, secrets, authorization headers, or full proofs. Restrict log access and set appropriate retention.

When reuse is detected, operations teams need a runbook to determine impact scope, review recent login and refresh events, assess still-valid access tokens, notify the user when needed, and require re-authentication. If signs point to account-level or client-level compromise, broader family revocation or credential rotation may be required.

Do not trigger alerts solely on a single IP or user-agent change. Users switching networks, updating apps, or using multiple devices generate normal variations. Combine multiple signals and distinguish client race errors from true replay indicators.

## 15. Implementation checklist

- [ ] Refresh tokens are used only at the authorization server/token endpoint and transmitted over TLS.
- [ ] Tokens have high entropy, are unpredictable, and only hashes are stored server-side.
- [ ] Each token is single-use; rotation creates the next token in the same family.
- [ ] Consuming the old token and creating the new token occur within an atomic transaction.
- [ ] Database uses locking or compare-and-swap to handle concurrent requests.
- [ ] Already-used tokens are detected; reuse within an active family revokes the family per policy.
- [ ] Families enforce idle timeout and absolute lifetime; rotation never extends sessions indefinitely.
- [ ] Logout, account state changes, and security events revoke the appropriate session scope.
- [ ] Client authentication/binding is verified; public clients use rotation with reuse detection or sender constraints per policy.
- [ ] Clients coordinate refreshes to avoid multiple concurrent requests using the same token.
- [ ] Family revocation and validity of previously issued access tokens are handled explicitly.
- [ ] Tokens and secrets are never logged; audit events and reuse alerts exist.
- [ ] Integration tests cover rotation, reuse, concurrency, rollback, expiry, and logout.

## Conclusion

Refresh token rotation turns refresh tokens into single-use credentials: each valid refresh creates a successor token and invalidates the previous one. Token families allow the authorization server to detect reuse of old tokens and revoke the associated session. For this mechanism to be reliable, rotation must be atomic, handle concurrency safely, store tokens securely, bound session lifetimes, and have a reuse response process. Rotation helps detect certain token-cloning scenarios, but it must be combined with client authentication or sender constraints, reasonable access token TTLs, and monitoring to reduce impact when credentials are compromised.
