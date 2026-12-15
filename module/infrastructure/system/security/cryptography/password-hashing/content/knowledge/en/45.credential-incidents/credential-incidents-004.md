# Session revocation during a credential incident

When user passwords or credentials are exposed, operations teams need to terminate active login sessions that an attacker might be using. This is called session revocation. If users are only asked to change their passwords while old sessions remain valid, someone holding a stolen session cookie or refresh token can continue accessing the account.

Session revocation is part of the credential incident response workflow. It must be coordinated with verifying the exposure scope, resetting passwords when needed, protecting account recovery methods, auditing MFA, and recording suspicious activity. Password hashing protects stored passwords against offline guessing; session revocation addresses access already granted after authentication. These two layers address different stages of the credential lifecycle.

## 1. Understanding what needs to be revoked

An account may have multiple types of credentials that allow continued access. Revoking a cookie in one browser does not necessarily revoke tokens on other devices or tokens copied externally.

| Component | Role | Common revocation method |
|---|---|---|
| Session cookie and server-side session | Represents a browser login session | Delete or mark the session ID invalid in the session store; send an expired cookie to the current browser |
| Opaque access token | Random token looked up by the server | Mark token revoked or delete the token record |
| JWT access token | Self-contained credential token, typically verified by signature | Use a revocation list, token/account version, or centralized state check; without such checks, tokens typically remain valid until `exp` |
| Refresh token | Used to issue new access tokens | Revoke the refresh token and its entire token family when theft is indicated |
| Remember-me token | Maintains long-lived login on a device | Revoke the token and corresponding device record |
| API key or personal access token | Grants access to applications or integrations | Revoke the affected key; review all keys if exposure scope is unclear |
| Recovery code or recovery factor | Permits account recovery or bypassing a verification step | Invalidate used or potentially exposed codes; regenerate code sets and require account owner verification |

Sessions, access tokens, and refresh tokens have different lifecycles. A system might revoke a session cookie while leaving refresh tokens active; in that case, an old device can still obtain new access tokens. Therefore, before taking action, inventory every mechanism the application uses to issue and maintain access.

## 2. Distinguishing password incidents from session incidents

Not all credential incidents have the same cause. Handling must be grounded in evidence and impact scope:

- **Exposed password or stolen hash:** attackers may try passwords online or guess hashes offline. Evaluate password weakness and KDF configuration, require password resets when necessary, revoke sessions and refresh tokens, and check accounts that may have reused passwords.
- **Stolen session cookie or access token:** attackers may already have access without knowing the password. Revoke affected tokens/sessions immediately, investigate how the token leaked, and consider forcing re-authentication. Changing the password alone does not guarantee stolen tokens are invalidated.
- **Stolen refresh token:** attackers can continue minting new access tokens. Revoke the refresh token and child tokens in the same family, audit token rotation, and check for reuse detection of old tokens.
- **Account takeover:** verify password, recovery email/phone, MFA, trusted devices, API keys, and administrative permissions. Attackers may have altered recovery methods to retain access after a password change.
- **Only multiple failed logins:** this is a signal to investigate, not proof by itself that an account was compromised. Apply rate limiting and additional verification per policy, avoiding mass lockout of legitimate accounts without assessment.

When a database containing password hashes is exposed, do not assume every password has been cracked. Still, evaluate the algorithm, parameters, salts, pepper, and prevalence of weak passwords to determine urgency. Session revocation does not replace the hash breach response process.

## 3. Preparing revocation mechanisms before an incident

Session revocation is only reliable when the application can recognize an invalidated session across all instances. This mechanism must be designed prior to an incident.

### Server-side sessions

With server-side sessions, cookies typically carry a random, unpredictable session ID. The server looks up the session ID in a data store to retrieve authentication state. Upon revocation, the system deletes the record or sets its state to `revoked`, ensuring all instances observe the change.

Key design principles:

- Generate session IDs with a cryptographic random number generator and sufficient entropy.
- Store session IDs in cookies with `Secure`, `HttpOnly`, and appropriate `SameSite` attributes; scope `Path` and `Domain` minimally as required.
- Enforce both absolute expiration and idle timeout.
- Rotate session IDs after login, privilege elevation, or authentication state changes to reduce session fixation risk.
- Maintain an index or query mechanism to revoke all sessions for an account without knowing individual cookies on each device.
- When storing tokens in a lookupable form, consider storing only the token digest in the data store; never log raw bearer token values.

Deleting a cookie in the current browser only stops that browser from sending the cookie. If the server-side session record remains valid, a cookie copied to another device can still be used. Consequently, revocation must invalidate server-side state; sending an expired `Set-Cookie` header is merely client-side cleanup.

### JWTs and self-contained tokens

JWT access tokens are typically verified via signature and the `exp` expiration claim. If every request checks only signature and expiration, servers lack fresh information indicating the token was just revoked. That token can continue to be used until expiration.

Common implementation patterns:

- **Short-lived access tokens:** shrink the window during which a stolen token remains usable. Must balance risk level, user experience, and token issuance load.
- **Denylist by `jti`:** store revoked token identifiers until token expiration. Every request must look up state or use a synchronized cache; do not put intact tokens into the denylist.
- **Token version or session version:** store a current version on the account. Tokens carry the issued version; when revoking all sessions, increment the version. Middleware compares the token version against the current value.
- **Centralized state check:** an API gateway or auth service looks up token/session status. This yields fast revocation effect but adds a dependency and latency per request.

Incrementing `token_version` is only effective if all verification paths check the latest version or a cache with a bounded propagation delay. If any service still accepts JWTs based solely on signature, old tokens can still pass through that service.

### Refresh token rotation

Refresh tokens should be rotated upon every use. The server tracks token family state, marks old tokens as used, and issues a new token. If an old token is reused after rotation, this can indicate token duplication. Upon detecting reuse, revoke the corresponding family and require the user to re-authenticate.

The refresh token store must support revocation by account, device, and family. Revocation must synchronize with token-issuing services so attackers cannot use an old refresh token to mint new access tokens after an incident is handled.

## 4. Revocation workflow when an incident is detected

The following workflow applies to incidents with credible grounds that credentials or sessions may be exposed. Specific steps must be tailored to the system and impact level.

1. **Confirm signal and scope:** identify accounts, token types, start time, detection source, and related systems. Preserve necessary logs per investigation procedures without copying secret tokens into tickets or communication channels.
2. **Stop ongoing access:** revoke affected sessions, revocable access tokens, refresh token families, and remember-me tokens. If scope cannot be determined, revoke all sessions for the account.
3. **Protect recovery capabilities:** verify the account owner via a trusted channel. If passwords are exposed or at risk of guessing, require a password reset; invalidate suspected exposed recovery codes and review MFA and recovery email/phone.
4. **Audit additional access:** review API keys, personal access tokens, trusted devices, third-party app grants, and account detail changes. Revoke related added permissions.
5. **Verify revocation effectiveness:** test access with old sessions and old refresh tokens in a controlled manner. Check across multiple instances, gateways, and deployment regions to ensure no verification path still accepts the tokens.
6. **Monitor for reuse:** watch for requests continuing to submit revoked tokens, new logins from anomalous sources, and recovery attempts. Tag events with the incident ID for investigation.
7. **Recover safely:** guide users to sign in again through proper verification flows, create new sessions, and monitor the account during a heightened observation period.
8. **Close incident and improve:** document root cause, scope, time from detection to revocation, count of invalidated sessions/tokens, and areas for improvement.

Order may need adjustment when administrative accounts or token-issuing systems are compromised. For example, if a JWT signing key is exposed, per-account session revocation may not suffice; coordinate rotating the signing key, removing the old key from all verifiers, and assessing impact on all tokens signed with that key. This is a broad operation requiring a key rollover plan and dependent service verification.

## 5. Executing per-account revocation

For server-side sessions, revoking all sessions for an account can be described as follows:

```text
function revokeAllSessions(accountId, incidentId):
    begin transaction
        increment account.sessionVersion
        mark all active sessions for accountId as revoked
        revoke all active refresh-token families for accountId
        record security event(accountId, incidentId, "sessions_revoked")
    commit transaction

    publish account-session-revoked event(accountId, sessionVersion)
    invalidate related caches on every application instance
```

This is pseudocode illustrating the sequence and data updates required. Actual implementations must ensure writes are atomic or have consistent recovery mechanisms. If the database and message broker cannot participate in a single transaction, a transactional outbox can ensure the revocation event is published after the transaction commits.

With multiple instances, do not only clear sessions from a single host's memory. Instances must use a shared session store or receive highly reliable invalidation events. Caches must have bounded TTLs; if an invalidation event is lost, caches must not continue accepting old sessions indefinitely. For critical security operations, implement retries, synchronization failure observability, and handling for when revocation status cannot be confirmed.

### Handling in-flight concurrent requests

A request may have already verified a session before the revocation command completes and continue executing afterward. For sensitive actions such as changing email, changing password, adding MFA, or transferring funds, the application may need to re-check the session version right before committing the change. For normal requests, define clear effective revocation timing and maximum acceptable synchronization lag.

If using token versions, version updates must be durably persisted before broadcasting the revocation notification. If middleware reads versions from a cache, clarify how cache invalidation works and behavior when state cannot be queried. A fail-safe design may reject sensitive operations when session state cannot be verified; this decision must weigh system availability.

## 6. Testing revocation effectiveness

Do not treat an API success response for a revoke call as proof that all tokens are invalidated. Test from the perspective of a client still holding an old token.

| Test scenario | Expected result |
|---|---|
| Revoke a specific session | That cookie/session can no longer access; other sessions remain active if policy permits |
| Revoke all sessions of an account | All server-side sessions of the account are rejected across all instances |
| Reuse revoked access token | Gateway/API rejects the token per the chosen revocation mechanism |
| Use old refresh token after revocation | Cannot issue new access tokens |
| Use old token from a revoked refresh-token family | Entire family continues to be rejected |
| Instance cache missed event | Cache expires within designed bounds; must not accept session indefinitely |
| Sensitive request concurrent with revoke | Re-checks state per policy before writing critical changes |
| User signs in again after revoke | Issues new session only after verifying credentials and required extra steps |
| Old cookie still present in browser | Server still rejects that cookie even if client did not delete it |
| Token signed with old key after rotation | Rejected at all verifiers past the announced cutover time |

Measure the time from when the revocation request is accepted until a request with an old token is rejected on the last instance. This is **revocation propagation latency**. Set clear targets for this latency, track p95/p99, and alert if state synchronization degrades or fails.

## 7. Monitoring and preserving evidence

Operational metrics may include:

| Metric | Meaning |
|---|---|
| `session_revocations_total` | Count of revocation operations by scope and outcome |
| `active_sessions` | Count of active sessions, optionally grouped by application or environment |
| `refresh_token_revocations_total` | Count of revoked refresh tokens or token families |
| `revocation_propagation_seconds` | Time for all instances to receive revocation state |
| `revoked_token_reuse_total` | Count of times revoked tokens continue to be submitted |
| `session_store_errors_total` | Errors reading, writing, or deleting session state |
| `session_cache_invalidation_errors_total` | Cache synchronization or invalidation errors |

Metrics should only use low-cardinality labels such as `result`, `scope`, `application`, or `environment`. Never attach session IDs, tokens, emails, or account IDs as labels. Event logs may contain internal account IDs when needed for investigation and properly protected, but must never record bearer tokens, cookies, refresh tokens, or secrets. Record who or which system initiated the revoke command, reason, scope, timestamp, incident ID, and verification outcome.

An alert should fire when a revocation command fails, revocation state fails to propagate within target SLA, the session store is unavailable, or revoked tokens are still accepted. If continued use of old tokens is detected, investigate whether clients still hold tokens, caches are unsynchronized, verifiers bypass state checks, or another API path uses different middleware.

## 8. Common mistakes

- **Deleting browser cookies only:** tokens copied to other devices remain valid if the server-side session is not revoked.
- **Changing password only:** active access tokens or refresh tokens may still grant access.
- **Revoking access tokens only:** valid refresh tokens can mint new tokens.
- **Revoking on one instance only:** other servers or caches may still accept old sessions.
- **Using long-lived JWTs without revocation mechanisms:** stolen tokens can be used until expiration.
- **Assuming incrementing token version automatically invalidates JWTs:** every verifier must actually check the current version.
- **Failing to check recovery methods:** attackers may regain access using modified emails, recovery codes, or MFA.
- **Logging tokens for investigation:** logs become a new source of exposed credentials.
- **Not testing revocation latency:** state may propagate slowly, creating a window where old tokens remain accepted.

## 9. Completion criteria

A session revocation incident should only be marked resolved when the responsible team has evidence that:

- Credential types and scope of affected sessions/tokens have been identified.
- Sessions, revocable access tokens, refresh token families, and persistent login tokens within scope have been invalidated.
- Revocation state has propagated to all relevant instances, gateways, and verifiers within target SLA.
- Requests using old tokens are rejected; users can only create new sessions after appropriate verification procedures.
- Passwords, MFA, recovery methods, API keys, and application permissions have been reviewed per incident scope.
- Logs and evidence are preserved without storing raw authentication secrets.
- Users and on-call support received necessary guidance; post-recovery anomalous activity monitoring is active.
- Root cause, impact scope, revocation timing, and follow-up improvements are documented.

Effective session revocation must be designed as a foundational capability of the authentication system and exercised regularly. When incidents occur, teams can rapidly cut off granted access, verify all components reject old tokens, and help users recover their accounts safely.
