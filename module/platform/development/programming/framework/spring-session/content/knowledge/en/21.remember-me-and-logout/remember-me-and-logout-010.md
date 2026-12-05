# Password changes, suspected session compromise, and on-demand revocation policies

Changing a password and handling a suspected session compromise are related but distinct security operations. When a password changes, the application must decide which existing login sessions remain allowed. When a session ID may have been stolen, changing the password or deleting the cookie in the current browser alone is insufficient: an attacker's copy of the session ID could still be sent from another device.

Spring Session helps manage and revoke sessions centrally through a shared repository such as Redis or JDBC. Applications can look up sessions by principal, delete sessions by ID, and ensure every instance rejects revoked sessions. However, revoking sessions does not automatically revoke other credentials such as remember-me tokens, OAuth2 refresh tokens, API keys, or SSO sessions at an Identity Provider.

This lesson explains how to design a password change flow, assess session exposure risks, revoke a single session or all sessions for an account, handle concurrent in-flight requests, and test revocation policies in a multi-instance cluster.

## 1. Distinguishing passwords, sessions, and other credentials

### 1.1. A password is an authentication credential

Passwords are typically used at login time or when re-verifying identity for a sensitive action. Servers must never store plaintext passwords; store only password hashes produced by an appropriate `PasswordEncoder` with proper salt and cost factor configuration.

Changing a password updates the account's root credential. It does not automatically delete previously authenticated sessions, because sessions typically store `SecurityContext` or already-verified `Authentication` data. If old sessions must be forced to log in again, the application must proactively revoke related sessions and credentials.

### 1.2. A session ID is a bearer credential

Spring Session typically transmits the session ID via a cookie. Clients send the ID back so the repository can look up the session. Anyone holding a valid session ID can attempt to use it as the user's credential, so treat the session ID as a secret.

Session IDs can leak via XSS, device malware, header/cookie logging, insecure proxies, browser extensions, or shared devices. `HttpOnly` restricts JavaScript from reading the cookie, `Secure` requires HTTPS, and `SameSite` mitigates certain cross-site requests; none of these attributes revoke a copy of an ID that has already been stolen.

### 1.3. Credentials that must be managed separately

| Component | Purpose | Action on password change or suspected compromise |
|---|---|---|
| Spring Session ID | Loads local session from Redis/JDBC | Delete session by ID or by principal |
| Remember-me cookie/token | Restores `Authentication` after session expires | Clear cookie and revoke server-side token if present |
| OAuth2 access token | Calls APIs on behalf of the user | Consider revocation; self-contained tokens may stay valid until `exp` |
| OAuth2 refresh token | Obtains new access tokens | Revoke at provider and remove authorized client |
| API key/personal access token | Authenticates clients or integrations | Revoke affected keys per policy |
| IdP SSO session | Single sign-on at Identity Provider | Execute provider logout/Single Logout if required |
| Recovery codes/MFA devices | Account recovery or second-factor verification | Revoke or re-enroll if takeover is suspected |

Do not assume `HttpSession.invalidate()` handles all of the credentials above. Logout and password-change designs must explicitly list every credential type issued or stored by the application.

## 2. Risk-based revocation policies

### 2.1. Voluntary password change with no sign of compromise

When a user initiates a password change after verifying their current password and potentially completing MFA, the product can choose one of these policies:

- Keep the current session while revoking all sessions on other devices.
- Revoke all sessions, including the current one, and require logging in again.
- Keep selected trusted sessions per device policy while notifying remaining sessions.

A "keep current session" policy should rotate the session ID after re-verifying identity to reduce the risk of continuing with an ID that might have been exposed prior to the password change. Verify that subsequent requests use the new ID and the old ID can no longer be loaded.

### 2.2. Password reset by administrator or recovery flow

When an administrator resets a password or a user goes through email/SMS recovery, you generally cannot assume the current device is trusted. A safer policy is:

1. Update the password hash.
2. Increment the account's credential/session version.
3. Revoke all Spring Sessions for the principal.
4. Revoke remember-me tokens and refresh tokens to the extent supported by the system.
5. Require MFA or re-authentication on next login.
6. Send a security notification to verified contact channels.

### 2.3. Suspected session ID theft

If a session ID appears from an unusual IP/device, cookies were leaked in logs, or a user reports unrecognized activity, treat that session as compromised. Depending on confidence level:

- If the affected session ID is identified: revoke that ID immediately.
- If which ID was leaked is unknown: revoke all sessions for the principal.
- If account or device takeover is suspected: also revoke remember-me tokens, refresh tokens, and API keys, and require MFA verification.
- If IdP compromise is suspected: perform the corresponding provider logout and recovery workflow.

Never wait for a session's TTL to expire naturally when credential compromise is suspected. TTL only bounds normal lifetime; it is no substitute for emergency revocation.

### 2.4. Decision matrix

| Event | Recommended session scope | Other credentials | Additional requirements |
|---|---|---|---|
| Normal user-initiated password change | Revoke other sessions; may keep current session after re-auth and ID rotation | Clear/rotate remember-me per policy | Send password-changed notice |
| Administrator password reset | Revoke all sessions | Revoke remember-me and refresh tokens if present | Require MFA/re-auth |
| Specific session ID suspected leaked | Revoke that session ID immediately | Check tokens bound to that session | Investigate leak source |
| Unknown which session leaked | Revoke all sessions by principal | Revoke related long-lived tokens | Security alert and activity review |
| Account takeover | Revoke all app-managed sessions and credentials | Revoke refresh tokens/API keys; consider IdP logout | Recovery with strong verification |

The final policy must match the product's risk profile, user experience, and compliance obligations. Crucially, the policy should be defined upfront and testable rather than letting individual endpoints decide revocation scope ad hoc.

## 3. Re-verifying identity before changing a password

### 3.1. Requiring the current password

An active logged-in session is not strong enough proof for every sensitive operation. For password changes, require the user to enter their current password and compare it against the stored hash using `PasswordEncoder.matches`.

```java
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

@Service
public class PasswordVerificationService {

    private final PasswordEncoder passwordEncoder;
    private final UserRepository users;

    public PasswordVerificationService(
            PasswordEncoder passwordEncoder,
            UserRepository users) {
        this.passwordEncoder = passwordEncoder;
        this.users = users;
    }

    public void verifyCurrentPassword(String userId, String currentPassword) {
        String storedHash = this.users.findPasswordHashById(userId)
            .orElseThrow(UserNotFoundException::new);
        if (!this.passwordEncoder.matches(currentPassword, storedHash)) {
            throw new InvalidCurrentPasswordException();
        }
    }
}
```

The repository and exceptions in this example are application components. Never return hashes or account details in responses. Rate-limit failed verification attempts and log security events without logging passwords.

### 3.2. Step-up authentication and MFA

For high-risk operations, require recent re-authentication or MFA such as TOTP, passkeys, or security keys. The application should record the timestamp and assurance level of the latest authentication in `Authentication`/session in a way consistent with the security model.

Do not check only that the user logged in hours ago. If the session could be stolen, an attacker could also use that session to call the password-change endpoint. Step-up authentication enforces an independent piece of proof.

### 3.3. Protecting the password-change endpoint

A password-change endpoint typically must:

- Require an authenticated user and verify permission to modify that exact account.
- Use `POST`/`PUT` and retain CSRF protection when authenticating via cookies.
- Verify the current password or step-up authentication.
- Enforce password complexity policies and disallow password reuse per product rules.
- Apply rate limiting and brute-force protection.
- Never accept an arbitrary `userId` to change another account's password unless the caller holds appropriate administrative privileges.
- Record an audit event without logging passwords or password hashes.

## 4. Updating password hash and credential version

### 4.1. Saving the new password hash

After verifying the current password, generate the new hash with `PasswordEncoder.encode`. Never hash passwords yourself using SHA-256 or fast algorithms without proper salting and work factors.

```java
String newHash = passwordEncoder.encode(newPassword);
userRepository.updatePasswordHash(userId, newHash);
```

This illustrates the persistence step. Execute it inside a database transaction and ensure password policy checks pass before updating.

### 4.2. Incrementing `credentialVersion` or `sessionVersion`

Deleting only currently listed sessions can still miss concurrently created sessions or in-flight requests. One way to strengthen guarantees is storing a credential version number on the user record:

```text
USER
  id
  password_hash
  credential_version
  password_changed_at
```

When a password changes or a security incident occurs, update the password hash and increment `credential_version` in the same transaction. When a session is created after authentication, store the current version value in the session, such as `AUTH_CREDENTIAL_VERSION`.

On every protected request, compare the version in the session with the account's current version. If they do not match, reject and invalidate the session. This acts as credential-generation revocation: every session created before the version increment becomes stale even if bulk session deletion has not finished.

Example check logic (service/filter-level pseudocode):

```java
boolean isCredentialVersionCurrent(Session session, User user) {
    Integer sessionVersion = session.getAttribute("AUTH_CREDENTIAL_VERSION");
    return sessionVersion != null
        && sessionVersion.equals(user.getCredentialVersion());
}
```

Do not use internal Spring Security attribute names to hold the version unless their lifecycle and serializer behavior are clear. Use an application-managed attribute key. If the version is missing or unreadable, fail closed for endpoints requiring authentication.

### 4.3. Cost of checking the version

Reading the user row on every request can increase database load. Options include short-TTL version caching, cache invalidation via a message bus, or checks at the gateway. However, caching can delay revocation if a node has not yet received invalidation.

If near-instantaneous revocation is required, explicitly define the maximum acceptable propagation lag and choose a version source with matching consistency. Do not claim immediate revocation if a cache allows an old session to remain accepted for several minutes.

## 5. Finding and revoking sessions by principal

### 5.1. Requiring a repository with principal index support

`FindByIndexNameSessionRepository` provides the API to look up sessions by principal. `RedisIndexedSessionRepository` and `JdbcIndexedSessionRepository` support principal indexing. The basic Redis repository does not provide the same indexed lookup capability.

The principal must be recorded properly on the session, typically via `PrincipalNameIndexResolver` reading `SecurityContext` or the `FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME` attribute. If the application uses custom authentication, verify that the principal value is stored consistently across all instances.

### 5.2. Revoking all sessions for a principal

Example service revoking existing sessions:

```java
import java.util.Map;

import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
public class SessionRevocationService {

    private final FindByIndexNameSessionRepository<? extends Session> sessions;

    public SessionRevocationService(
            FindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    public int revokeAllForPrincipal(String principalName) {
        Map<String, ? extends Session> found =
            this.sessions.findByPrincipalName(principalName);

        int revoked = 0;
        for (String sessionId : found.keySet()) {
            this.sessions.deleteById(sessionId);
            revoked++;
        }
        return revoked;
    }
}
```

This example demonstrates the API and revocation scope. In production, handle individual deletion errors, track the count actually deleted, and add retry/reconciliation mechanisms. Never return session IDs to clients or write raw IDs into audit logs.

### 5.3. Revoking a specific session

Once a suspected compromised session ID is identified, you can call:

```java
sessionRepository.deleteById(compromisedSessionId);
```

Before deleting, verify that the session belongs to the target principal and the caller is authorized to revoke it. Never allow clients to pass arbitrary session IDs to delete someone else's session. For administrative actions, prefer an internal session reference over raw session IDs.

### 5.4. When the repository lacks principal lookup

If the repository does not implement `FindByIndexNameSessionRepository`, you cannot assume `findByPrincipalName` is available. Either maintain a separate principal-session mapping table or upgrade/switch to an indexed repository. Any mapping table must be kept updated on session creation, principal change, logout, timeout, and revocation.

Never scan the entire Redis keyspace or full session table on every password change. That does not scale well and can cause load spikes.

## 6. Deleting immediately vs. marking expired

### 6.1. `deleteById` and invalidation

When a suspected compromised session must be revoked, deleting it directly from the repository makes the intent unambiguous: subsequent requests cannot load the session under the old ID. For the current session, `HttpSession.invalidate()` goes through Spring Session integration to delete the session in the store.

```java
HttpSession current = request.getSession(false);
if (current != null) {
    current.invalidate();
}
```

The cookie in the current browser should be expired in the response. For remote devices, the server cannot directly delete cookies inside those browsers; deleting the server-side session renders the old cookie unusable.

### 6.2. `SessionInformation.expireNow()` differs from deleting the session

In Spring Security concurrent-session control, `SessionInformation.expireNow()` marks a session as expired. `ConcurrentSessionFilter` checks this marker on the next request, invokes logout handlers, and handles session expiration. That mechanism suits limiting concurrent sessions.

For suspected session ID compromise, do not merely mark a session expired and wait for the next request. If the session was stolen and the attacker sends no more requests yet, the marker remains in the store. Use `SessionRepository.deleteById` or invalidate the session to revoke it directly; if needed, combine with `credentialVersion` to block in-flight requests.

### 6.3. `SessionRegistry` is not always a shared data store

The default `SessionRegistryImpl` keeps state in a single instance's memory. Across multiple nodes, it may not know about sessions created on other nodes. `SpringSessionBackedSessionRegistry` relies on `FindByIndexNameSessionRepository` to share session information.

Even then, `SessionRegistry.removeSessionInformation` should not be treated as a replacement for `SessionRepository.deleteById`. When actual session data must be removed, act directly on the repository or invalidate `HttpSession`.

## 7. Handling in-flight requests concurrent with revocation

### 7.1. Why deleting the session is not enough in every race condition

Suppose request A loaded the session at the start of the request. While A is running, an administrator changes the password and deletes the session from Redis/JDBC. If request A proceeds to modify attributes and saves the session at the end of the request, depending on repository and timing, the write can race with the deletion. A request that already authenticated before revocation can also continue executing business logic.

Thus, "called `deleteById`" does not guarantee every in-flight request halted at that exact instant. Add credential version checks or account status checks at sensitive business execution points.

### 7.2. Checking version at business boundaries

For actions like money transfers, email changes, API key creation, or permission updates, check credential status close to the business commit point. If the session's version differs from the user's current version, reject the operation and require re-authentication.

For workflows needing strong guarantees, place the version check inside the same transaction or concurrency control boundary as the business data mutation. Checking only at the start of the request leaves a gap if credentials are revoked after the check.

### 7.3. Updating password and version atomically

Password hash and credential version should be updated within the same transaction:

```sql
UPDATE APP_USER
SET PASSWORD_HASH = ?,
    CREDENTIAL_VERSION = CREDENTIAL_VERSION + 1,
    PASSWORD_CHANGED_AT = CURRENT_TIMESTAMP
WHERE USER_ID = ?;
```

Once the transaction commits, new requests see the new version. Old sessions carrying the previous version are rejected immediately on check. Bulk session deletion in Redis/JDBC can run post-commit with retries on error.

If the session repository uses Redis while the user table uses JDBC, the two stores do not share a single ACID transaction. Treat `credentialVersion` as the primary security barrier; session deletion serves as cleanup and reduces lingering data. You can use a transactional outbox to emit revocation work post-commit so tasks are not lost if the process crashes midway.

### 7.4. Idempotency and retries

Deleting the same session ID multiple times should be handled safely. Revoking all sessions for a principal must also be idempotent: retries must not corrupt state. Record the number of sessions found, deleted, errors, and last reconciliation timestamp.

Do not retry indefinitely inside a synchronous request. For large session counts, schedule a background task tracking state and progress, while relying on `credentialVersion` to block old sessions even before the cleanup job finishes.

## 8. Revoking remember-me and long-lived tokens

### 8.1. Persistent remember-me

When using `PersistentTokenBasedRememberMeServices`, tokens are stored via `PersistentTokenRepository`. On password change or suspected account compromise, call `removeUserTokens(username)` to revoke the user's remember-me tokens, while clearing the cookie on the current browser via the logout handler.

When using stateless token-based remember-me, the cookie carries a signature derived from user details and the configured key. Changing the password hash may invalidate old tokens depending on the implementation, but you should still clear the current cookie and verify exact behavior on your Spring Security version.

### 8.2. OAuth2 authorized client

If the application stores authorized clients, remove credentials from `OAuth2AuthorizedClientService` by registration ID and principal when policy requires. Removing the local record stops the application from reusing tokens from its own store, but does not automatically revoke access tokens already issued to resource servers.

If the provider offers an OAuth2 Token Revocation endpoint, invoke it to revoke refresh or access tokens per provider policy. Resource servers may continue accepting self-contained JWTs until `exp` unless token introspection or a denylist is enforced.

### 8.3. API keys, personal tokens, and trusted devices

Applications should manage API keys/personal access tokens with dedicated IDs and revocation state. On suspected account compromise, revoke either all tokens or tokens issued within the affected window. Trusted devices and MFA recovery codes also need dedicated rotation workflows.

## 9. Auditing and security notifications

### 9.1. Recording audit events

Events that should be recorded:

- Password changed by user.
- Password reset by administrator or recovery flow.
- Session revoked by user, administrator, or automated risk engine.
- Account marked as compromised.
- Remember-me token revoked.
- Refresh token/API key revoked.
- Failed re-authentication or MFA challenge.

An audit record can include internal user ID, UTC timestamp, actor, request source, reason, count of revoked sessions, and correlation ID. Never log passwords, password hashes, raw session IDs, access tokens, refresh tokens, or entire cookies.

### 9.2. User notifications

After a password change or compromise-triggered revocation, notify the user over verified channels. The message should state the timestamp and action type, plus instructions if the user did not initiate it. Never include sensitive details or session identifiers in emails/SMS.

### 9.3. Preserving investigative evidence

When intrusion is suspected, you may need to preserve audit trails, normalized IP/UA, device references, and timestamps before cleaning up auxiliary data. Preserving evidence does not mean keeping active session credentials usable. Separate forensic logs from active authentication state.

## 10. Testing revocation policies

### 10.1. Testing single-session revocation

1. Log in with the same account on two clients A and B.
2. Verify the repository finds both sessions by principal.
3. Delete A's session ID with `deleteById`.
4. Verify `findById(idA)` returns `null`.
5. Send a request from A with the old cookie; verify the application prompts for re-authentication.
6. Verify B continues working if policy only revokes one session.

### 10.2. Testing principal-wide revocation

1. Create multiple sessions for the same principal across multiple instances.
2. Call `findByPrincipalName` and revoke every discovered ID.
3. Verify none of the old IDs can still be loaded by the repository.
4. Send old requests to each instance; none may authenticate with an old session.
5. Verify a new session after re-login uses the updated credential version.

### 10.3. Testing race conditions

1. Start request A and pause it after the session has been loaded.
2. From request B, change the password, increment credential version, and revoke sessions.
3. Resume request A up to the business update point.
4. Verify A is rejected if its version is stale; no sensitive mutation may commit.
5. Verify the session cannot be reused if request A tries to save stale state.
6. Repeat while restarting one instance and during a temporary Redis/JDBC error.

### 10.4. Testing remember-me and tokens

Verify remember-me cookies are cleared, persistent tokens are no longer accepted, local authorized clients are deleted, and provider revocation is invoked properly when configured. Separately test provider unavailability to ensure local sessions are still revoked.

### 10.5. Testing multiple instances

Run at least two instances sharing the repository:

- Log in on A, revoke on B.
- Send requests with the old cookie to both A and B.
- Verify both reject the session.
- Create a new session after password change and verify the credential version.
- Disconnect one instance from Redis/JDBC during revocation, restore connectivity, and run reconciliation.

Do not check only the logout response on the node that received the request. The goal is proving an old session cannot be used on any node.

## 11. Common issues and resolutions

| Symptom | Possible cause | What to do |
|---|---|---|
| Password changed yet old sessions still work | Only updated password hash without revoking sessions | Delete sessions by principal or increment credential version |
| Only current device logged out | Only invalidated current `HttpSession` | Use principal index to find and revoke other sessions |
| Attacker still uses old session ID | Cookie on attacker's device is not cleared remotely | Delete server-side session and check credential version |
| `findByPrincipalName` returns empty | Repository lacks index support or principal was not indexed | Check repository type and `IndexResolver` |
| Session marked expired yet still in store | `SessionInformation.expireNow()` only sets a marker awaiting filter | Use `deleteById` for immediate revocation |
| In-flight request still completes after revocation | Request loaded `Authentication`/session prior to revocation | Check credential version at business boundaries and commit |
| Old session reappears after deletion | Concurrent request may save previously loaded session | Use version fencing, idempotent revocation, and test save/delete races |
| Remember-me logs back in after logout | Remember-me token/cookie not revoked | Call `RememberMeServices.logout`, delete persistent tokens |
| API tokens still work after deleting session | Tokens are independent of Spring Session | Revoke tokens at store/provider and check access token TTL |
| Only one node sees revocation state | Local registry or mismatched namespace | Use shared repository, matching namespace, and version checks |
| Revocation job fails midway | No retry/reconciliation or no progress persistence | Use durable outbox/job; credential version blocks old sessions |

## 12. Incident response workflow for suspected session compromise

When receiving an alert or report of a compromised session, follow a controlled sequence:

1. Identify the affected principal and potential exposure window.
2. Gather session references, device info, IPs, and related events from audit logs; do not spread raw session IDs.
3. If the exact ID is known, revoke that session immediately; if scope is uncertain, revoke all sessions for the principal.
4. Increment credential/session version to block old sessions and new requests carrying stale versions.
5. If account takeover is possible, force a password change or MFA-verified recovery.
6. Revoke related remember-me tokens, refresh tokens, API keys, and long-lived credentials.
7. Consider provider logout if the IdP SSO session may also be at risk.
8. Verify every instance rejects old sessions and no sensitive requests are continuing with stale credentials.
9. Record audit events, notify the user, and preserve necessary evidence.
10. Reconcile any lingering sessions after the revocation job completes.

## 13. Secure password-change workflow

A standard password-change flow can include:

1. Authenticate the current user and require the old password or step-up MFA.
2. Verify CSRF, rate limits, and password policy.
3. Generate the new password hash via `PasswordEncoder`.
4. Within a transaction, update password hash, `passwordChangedAt`, and increment `credentialVersion`.
5. After commit, revoke sessions per policy: all sessions, or all sessions except the current one.
6. If keeping the current session, rotate the session ID and update `credentialVersion` in the session.
7. Revoke remember-me tokens and refresh tokens per policy.
8. Record audit events and send security notifications.
9. Test old requests, new requests, and concurrent requests across multiple instances.

If the user database and session store are separate, do not assume a distributed transaction spans both. Incrementing `credentialVersion` inside the user transaction is the primary barrier blocking old sessions; session deletion can be retried via a durable outbox or background job.

## References

- [Spring Session — Spring Security Integration](https://docs.spring.io/spring-session/reference/spring-security.html)
- [Spring Session API — FindByIndexNameSessionRepository](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/FindByIndexNameSessionRepository.html)
- [Spring Session API — SessionRepository](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/SessionRepository.html)
- [Spring Security — Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html)
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Remember-Me Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/rememberme.html)
- [Spring Security — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html)
- [OAuth 2.0 Token Revocation — RFC 7009](https://www.rfc-editor.org/rfc/rfc7009)
