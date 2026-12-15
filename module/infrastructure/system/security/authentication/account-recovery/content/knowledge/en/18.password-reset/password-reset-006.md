# Password Reset Session — Scoped Session for Resetting Passwords

## 1. What Problem Does a Password Reset Session Solve?

In the **Password Reset** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, a password reset session is a narrowly scoped session created after a requester has provided recovery proof accepted by the system. This session permits completing a password reset for an identified account.

For example, Mai forgot her password but still controls an established recovery channel. After Mai verifies the link or code sent through that channel, the application creates a session possessing only `RESET_PASSWORD` permission. Mai can enter a new password, yet this session cannot read profiles, change email, delete MFA, or create API keys.

This is one way to structure the flow, not a mandatory component for every implementation. A simpler system might verify the token and change the password in a single final submission. When split across multiple steps, a reset session keeps verified authority on the server side, reduces retransmission of the original token, and manages workflow progress more cleanly.

OWASP describes creating a restricted session from a PIN or URL token that allows only resetting the password. It also recommends signing in through normal mechanisms after resetting rather than signing in automatically. This lesson adopts that design direction to preserve the boundary between recovery and application access. [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

The permissions of a reset session must reflect the proof actually accepted. An email token does not itself prove the requester still controls MFA or a passkey; if the account requires another proof combination, the flow must satisfy policy before granting corresponding authority.

## 2. Distinguishing Three Types of Proof and Sessions

| Component | Purpose | What Can It Do in the Illustrative Design? | What Must Not Be Inferred |
| --- | --- | --- | --- |
| Password reset token | Carries initial recovery proof, typically via link or code | Exchanged once for reset authority if valid | Not an access token for the application |
| Password reset session | Holds temporary authority after verification | View flow status, submit new password, cancel flow | Not a full login session |
| Authentication session | Maintains post-login access per policy | Use authorized application features | Does not automatically hold recovery authority without required re-authentication |

Someone might be signed into account B in their browser while opening a password reset link for account A. The target account for reset must come from verified recovery data, never from an existing login session or a client-supplied `accountId` field.

Never share a single flag like `authenticated = true` across both a reset session and an authentication session. If middleware sees that flag and opens every API, a forgot-password flow becomes an unintended login path.

Use separate principal types or authorization checks. For instance, `PasswordResetPrincipal` is accepted only at reset endpoints; business APIs continue requiring an ordinary authenticated principal and corresponding permissions.

## 3. Lifecycle and Invariants

A lifecycle can be designed as follows:

```mermaid
flowchart TD
    A[Request recovery instructions] --> B[Issue token per policy]
    B --> C[Open instruction page; account unchanged yet]
    C --> D[Submit verification and token-exchange request]
    D --> E{Proof and state valid?}
    E -- No --> F[Reject; do not grant reset authority]
    E -- Yes --> G[Consume token; create reset session]
    G --> H[Enter new password]
    H --> I{Session still authorized and password meets policy?}
    I -- No --> J[Appropriate message or restart]
    I -- Yes --> K[Commit new password; close reset authority]
    K --> L[Enforce session policy; send notification]
    L --> M[Sign in through normal flow]
```

In this model, a reset token may have states `ISSUED`, `EXCHANGED`, `EXPIRED`, or `REVOKED`. A reset session may be `ACTIVE`, `COMPLETED`, `EXPIRED`, `REVOKED`, or `CANCELLED`. These are two distinct lifecycles: a token consumed to exchange for authority can no longer be reused, while the newly created session may still be `ACTIVE`.

Invariants to preserve:

1. Each reset session binds to exactly one account, one purpose, and one verified proof source.
2. Never create a reset session solely from a "forgot password" request without valid proof.
3. One token cannot generate multiple independent reset sessions through repeated use.
4. One reset session completes a password change at most once.
5. Check expiration, state, and security versions on the server before sensitive effects.
6. Never escalate a reset session into authority to change MFA, passkeys, or recovery channels.
7. Never treat deleting a cookie as proof that server-side authority was revoked.
8. Writing the new password and closing reset authority must share a consistent commit boundary.

In the sections below, lifetimes, cookie names, data structures, and revocation policies are illustrative application choices. They must be tailored to real-world risks and architecture.

## 4. Exchanging a Token for Reset Authority Under Control

### 4.1. Opening the Link Is Not Consuming Authority

Email systems, browsers, or security software may automatically open links before the user. Therefore, let `GET` render a landing page without changing the password, closing the token, or revoking the account's login sessions.

A design may require the user to actively send a `POST` to exchange the token for a reset session. This reduces link consumption by previews, though it does not by itself prove account ownership: validity still rests on the token, additional proofs, and system policy.

If the token sits in the query string, control URL logging at reverse proxies, servers, APM, and analytics tools. Pages containing tokens should not load third-party resources capable of harvesting data. After a successful authority exchange, redirect to a clean URL without the token.

Never construct recovery links from an arbitrary caller-supplied `Host` header. Target hosts must come from trusted configuration to avoid sending tokens to attacker-controlled domains.

### 4.2. What the Server Must Verify

Before issuing a reset session, verify the token matches the account and purpose, is unexpired, unused, and unrevoked. Also check account state, relevant password or security versions, and any accompanying proofs required by policy.

The client must never dictate target account, permission scope, lifetime, or an "MFA passed" label. Those values are derived from server-verified records.

An authority-exchange transaction can perform:

```text
Lock account recovery state
  -> re-check token and current policy
  -> transition token from ISSUED to EXCHANGED via conditional write
  -> create ACTIVE reset session with a fresh secret
  -> bind session to token and security version
  -> commit
  -> send reset cookie to browser
```

Only record the token as `EXCHANGED` when continuation authority can simultaneously be persisted durably. Conversely, never return a usable session cookie or token before the transaction commits.

If a PIN has a small value space, enforce appropriate attempt limits. Incorrect entries increment failure counters rather than verifying successfully or issuing a lower-privileged session to "keep guessing" on the password-change API.

## 5. Data of a Reset Session

In an implementation using server-side stateful sessions, you may store:

```text
PasswordResetSession
  id                         // internal identifier, not the bearer secret
  secretHash                 // verifier data for session secret
  accountId
  sourceResetTokenId
  purpose = RESET_PASSWORD
  state = ACTIVE
  createdAt
  absoluteExpiresAt
  lastActivityAt
  idleTimeout
  passwordVersionAtIssue
  securityEpochAtIssue
  policyVersion
  csrfBinding
  completedAt
  completionOperationId
```

The cookie value can be a strong random secret, such as 32 bytes generated from a CSPRNG and Base64URL-encoded. This is an illustrative choice. The server only needs to store a one-way verifier of the session secret; never put passwords, emails, or administrative roles inside cookie contents.

Distinguish the internal `id` used for correlation from the actual secret granting authority. Someone seeing a session ID in operational logs must not automatically gain the ability to change passwords. If a design uses the same value for both, that value must be protected like a credential and never logged directly.

JWTs can represent similar authority, yet signatures and `exp` do not solve single-use or early revocation. State or equivalent checking mechanisms are still needed to avoid accepting already-consumed authority.

### Absolute and Idle Limits

For instance, an application chooses a session with a maximum 10-minute absolute lifetime and a 5-minute idle timeout. In this conservative design, the absolute expiry is also bounded by the original token's expiration:

```text
absoluteExpiresAt = min(tokenExpiresAt, exchangedAt + 10 minutes)

usable = state == ACTIVE
         AND now < absoluteExpiresAt
         AND now - lastActivityAt < 5 minutes
         AND security version still matches
```

Thus, exchanging a token right before expiry does not create a longer new window than intended. This is an application choice, not a mandatory timing rule for all systems.

Calling status APIs or reloading the page must not extend the absolute limit. Automated background activity should also never keep a session alive indefinitely via idle timeouts. Browser cookie expiration never replaces server-side time checks.

IP address and User-Agent can inform risk evaluation, but should not be the sole binding evidence for the principal. IPs can change on mobile networks or be shared among many users.

## 6. Transmitting the Reset Session via Browser

An illustrative cookie:

```http
Set-Cookie: __Host-reset_ctx=<random-secret>; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age=600
Cache-Control: no-store
Referrer-Policy: no-referrer
```

In practice, `Max-Age` should match the session's remaining server lifetime; 600 seconds merely illustrates granting the full maximum duration.

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute on supporting browsers. Therefore, do not combine this prefix with `Path=/reset`. `HttpOnly` prevents JavaScript from reading the cookie; `SameSite` controls cross-site cookie transmission. [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).

Because the cookie uses `Path=/`, browsers can send it to multiple endpoints on the same host. Access restriction must reside in server-side purpose and principal checks, not cookie path matching.

`SameSite=Strict` must be tested against email link-opening journeys. A flow can open a landing page first, then perform the authority exchange in a same-site context and set the reset cookie there. Never arbitrarily weaken cookie protection to paper over a broken redirect design.

If using a separate recovery host, explicitly define which host receives the token, which host sets the cookie, and how outcomes transfer. Do not expect host-only cookies to automatically travel to another domain.

### Preventing Session Fixation

When privilege transitions from an unverified context to a reset session, issue a new server-generated session identifier. Never reuse an ID proposed via URL, form field, or arbitrary client cookie.

OWASP recommends regenerating the session ID upon privilege transitions and accepting only valid server-issued IDs. Applying this principle prevents an attacker from pre-fixing an ID and waiting for the victim to verify. [OWASP — Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

The reset cookie should have a distinct name and handler separate from login cookies. Requests using a reset cookie against profile, email-change, or admin APIs must be rejected even when that cookie is valid.

### Preventing CSRF and Account Context Confusion

Requests creating or using a cookie-backed reset session need appropriate anti-CSRF protection, such as a flow-bound CSRF token alongside policy-based request-origin checks. Using `POST`, CORS, or `SameSite` alone does not automatically replace all of these checks.

The password-change form must bind to the exact displayed transaction. Multiple tabs share cookies; if another tab starts resetting account B and replaces the cookie, account A's form must never silently apply the password to B. A transaction ID can be sent to check matching against the server session, though that ID must never decide authority or target account.

After verification, the UI may display target account details to the extent needed for context recognition. Avoid turning pre-verification public lookup pages into account enumeration surfaces.

## 7. Changing Password and Consuming Authority Within One Commit Boundary

A critical flaw is updating the password first and closing the reset session afterward. If closing fails, the same authority can keep changing the password again. The reverse order is also problematic: the session closes while the password remains unchanged, costing the user their authority without completion.

In a shared-database architecture, the following changes can share one transaction:

- Update the new password hash using the application's chosen credential storage mechanism.
- Increment required password version and security version.
- Mark the reset session `COMPLETED` with operation ID and timestamp.
- Revoke older tokens and reset sessions per account policy.
- Record session-revocation enforcement state and outbox events.

Never change the password if the session has expired, been revoked, has the wrong purpose, or was issued prior to a security change rendering that authority invalid.

### 7.1. Java Pseudocode Example

```java
// Pseudocode: ResetContext is built after server-side cookie secret verification.
// It aids precheck only; authority state is still re-read inside tx.
ResetResult completePasswordReset(ResetContext context, NewPassword input) {
    resetGuard.precheckContextAndRateLimit(context);
    csrfGuard.requireValidBinding(context);
    requireExpectedTransaction(context);
    passwordPolicy.validate(input);

    // Expensive computation after precheck and before holding long locks.
    var encodedPassword = passwordEncoder.encode(input.value());

    return tx.required(() -> {
        var account = repository.lockAccount(context.accountId());
        var reset = repository.lockResetSession(context.resetSessionId());
        requireSameAccount(account, reset);
        requirePossessionOfResetSecret(reset, context);
        requireCsrfAndTransactionBinding(reset, context);

        if (reset.isCompleted()) {
            return receiptPolicy.existingResultOnly(reset, context);
        }

        resetPolicy.requireActiveAuthority(account, reset, clock.instant());
        // Check purpose, expiry, state, versions, and policy.

        repository.updatePasswordHash(account, encodedPassword);
        repository.incrementPasswordVersion(account);
        repository.advanceAuthenticationEpoch(account);
        repository.completeReset(reset, context.operationId());
        repository.invalidateOtherOutstandingResets(account, reset.id());
        repository.recordSessionRevocationPolicy(account);
        repository.insertAuditEvent("PASSWORD_RESET_COMPLETED", reset.id());
        repository.insertOutboxEvent("PASSWORD_RESET_NOTIFICATION", reset.id());

        return ResetResult.completedWithoutLogin();
    });
}
```

The example omits HTTP details, error formatting, clearing sensitive data from memory, and password encoder implementation. It does not define a new hashing algorithm and is not copy-paste production code.

Pre-transaction checks filter out unauthorized requests and curb CPU-exhaustion attacks against hashing. However, during hashing, the session may expire or account state may change; therefore re-checking under lock or conditional writes remains mandatory.

Never keep plaintext passwords in the reset session, idempotency records, or audit logs. Store password data strictly via the application's credential storage mechanism. Input validation errors must be returned without printing password contents into logs.

The receipt branch in the pseudocode returns only an already-completed outcome for a context still permitted to view results. It does not grant reset authority, extend lifetimes, or sign in. Receipt viewing may remain open for a finite duration; never let a `COMPLETED` session become a long-lived usable credential.

### 7.2. Two Requests Completing Together

If two tabs submit new passwords for the same reset session, only one transition from `ACTIVE` to `COMPLETED` is allowed to succeed. The later request receives the completed result or an appropriate state error, never overwriting with a different password.

If two different reset sessions belong to the same account, decisions on account state must be serialized. In a design using `passwordVersionAtIssue`, the first reset increments the version; the remaining session issued for the older version is rejected.

All related password reset or change paths must obey version rules. Locking only one endpoint while an administrative endpoint ignores it still leaves data races.

## 8. Handling Login Sessions After Reset

The password reset session and pre-existing login sessions must be handled separately. Closing the reset session ends only temporary authority; it does not automatically terminate other sessions held by anyone with old cookies or tokens.

In the illustrative design, a completed forgot-password reset invalidates all prior login sessions of the account and requires signing in again. This is an application policy choice. For products choosing different revocation rules, explicitly document scenarios, impacts, and accepted risks.

| Existing Authority Type | Revocation Enforcement to Consider |
| --- | --- |
| Server-stateful sessions | Delete or mark revoked; or check authentication version on every use |
| Refresh tokens | Revoke token or related token family per system model |
| Self-contained access tokens | Check status/epoch, introspection, or revocation meeting requirements |
| Remember-me cookies | Invalidate corresponding server data and block minting new sessions from that cookie |
| Old reset tokens and reset sessions | Invalidate or reject due to changed password/security version |

Revoking a refresh token does not immediately invalidate already-issued access tokens. A JWT with a valid signature can remain accepted until `exp` if services check only signature and expiry. If immediate cutoff is required, authorization checks must support it on protected paths.

In distributed systems, asynchronous events help clean up sessions but introduce lag. Checking an epoch in a sufficiently consistent store at authorization points may be necessary rather than waiting for every service to process events. When revocation state cannot be verified for a sensitive action, do not allow by default using stale data.

### Do Not Bypass MFA and Passkeys

After changing the password, users sign in through the normal workflow, including MFA if required by the account. A reset session does not prove having passed that factor.

If the user also lost MFA or passkeys, route to the corresponding recovery flow with appropriate proof. Never attach "remove MFA" functionality onto the password-change endpoint just because the user cannot sign in after resetting.

Validly registered independent authenticators do not necessarily need to be deleted solely due to a password reset. If account compromise is suspected, review authenticators, recovery channels, and suspicious changes in a dedicated incident workflow.

### Revoke Only at Permitted Points

Unverified forgot-password email requests must never automatically invalidate all active login sessions. With such behavior, anyone knowing an email could repeatedly kick the account owner out of the system.

The boundary for applying revocation policy in this example is a successful password reset, or another separately verified and defined security event.

## 9. Network Errors, Retries, and Multiple Recovery Links

### 9.1. Lost Response During Token Exchange

The server may commit consuming the token and creating the reset session, while the new cookie never reaches the browser. Never treat a timeout as proof the transaction rolled back and re-enable the spent token.

If the system has a browser context durably bound to the transaction, a safe continuation mechanism can be designed for that exact client. That context must be verified before returning continuation authority; a request ID or spent token alone is insufficient to re-grant authority from another machine.

If no proof of continuation authority exists, the user must request a new link per policy. Never read plaintext session secrets from logs or allow unlimited token reuse to work around lost responses.

### 9.2. Lost Response After Password Changed

A final submission may commit successfully and then lose connectivity. A retry in the valid context can receive a receipt that the transaction already completed; never execute a second change.

If the user entered a different password in the retry, "already completed" means only that the earlier transaction succeeded, not that the re-entered password took effect. The UI should instruct signing in or starting a new flow if another change is genuinely needed.

Idempotency must have explicit scope, account and transaction binding, finite result retention, and handling for inconsistent requests. Never store plaintext passwords to compare submissions.

### 9.3. Multiple Emails and Multiple Reset Sessions

The product must define whether a new link immediately revokes old links, how many requests may coexist, and when old authorities close together. One option is capping active requests, binding them to the current password version, and invalidating all when one change completes.

If every unverified resend invalidates the previous link, an outsider can continuously break valid links the owner just received. Evaluate that behavior within resend and abuse policies rather than assuming "only the newest link works" is always better.

New token issuance running concurrently with password changes must also read a consistent account version. Never issue authority carrying an old version right after commit and treat it as newly valid.

## 10. Abuse Prevention and Lifecycle Observability

Token issuance, token exchange, status checks, and password completion have different costs, proofs, and risks. Rate-limit per step, combining account, transaction, and request source rather than using one IP limit for the entire flow.

Before verification, responses should not disclose whether an account exists or how many reset sessions are active. Internally, systems still need reason codes clear enough to distinguish expired, reused, version mismatch, unauthorized, and infrastructure errors.

Never log passwords, tokens from URLs, cookie secrets, `Cookie` headers, or `Set-Cookie` headers. Check proxies, APM, traces, error trackers, and session replay too; filtering logs solely in controllers is not enough.

An illustrative event set:

| Event | Operational Fields Safe to Log | What to Avoid |
| --- | --- | --- |
| `RESET_SESSION_CREATED` | Internal ID, transaction ID, timestamp, proof type, expiry | Secrets used in cookies or raw tokens |
| `RESET_SESSION_REJECTED` | Reason code, policy version, correlation ID | Reflecting invalid tokens from requests into logs |
| `RESET_SESSION_EXPIRED` | Timeout type, internal ID, timestamp | Using token-bearing URLs as metric labels |
| `PASSWORD_RESET_COMPLETED` | Internal account ID, operation ID, new version, session policy | New password or password hash values |
| `AUTH_SESSIONS_REVOKED` | Revocation scope, epoch, enforcement outcome | Still-valid tokens of revoked sessions |

Track rates of successful token exchanges that never complete a password change, expiration failures, receipt-returning retries, and revocation enforcement latency across services. These metrics surface design flaws without inspecting secrets.

Post-completion notifications should state that the password was reset, the timestamp, and how to report unrecognized activity. Never send the new password. If notification delivery fails, retry the event durably; never roll back the password or reopen reset authority just because the email provider errored.

Expired-data cleanup jobs only reduce storage. Reset sessions must be rejected by time and state even when cleanup jobs have not run. Similarly, closing the browser is not a reliable revocation mechanism.

## 11. End-to-End Example

Suppose Mai's application selected a password-reset branch via an account-policy-approved recovery channel. The reset session lacks permission to alter MFA, and all old login sessions are invalidated upon successful password change.

1. Mai requests recovery instructions. The system returns a generic response; her account and active sessions remain unchanged.
2. Mai opens the link. `GET` only displays the start page; link scanners opening it beforehand do not consume the token.
3. Mai submits the verification step. The server exchanges the token once, creates a new reset session, and moves the browser to a clean URL.
4. Mai enters the new password. The system checks the reset cookie, CSRF, transaction, password policy, and current authority state.
5. One transaction writes the new password, increments versions, completes the reset, and invalidates related old authorities. The notification event is persisted at the commit boundary.
6. The response drops. The browser retries within the valid context and receives the completed result; no second password write occurs.
7. Mai visits the sign-in page, uses the new password, and completes the required MFA. A new login session is issued through that login flow.

If Mai also lost her MFA device, step 7 is not solved by using the reset cookie to skip MFA. Mai must use another valid method or an accepted factor-recovery branch.

If an attacker holds an old access token, cutoff effectiveness depends on the designed revocation enforcement. Saving the new password successfully does not make every old token vanish automatically.

## 12. Scenarios to Test During Implementation

The table below lists design criteria for a concrete implementation, not executed test results of a specific application.

| Scenario | Expected Outcome |
| --- | --- |
| Requesting email without verification | No privileged reset session created; login sessions unrevoked |
| Email scanner invokes `GET` on link | Password unchanged; token unconsumed in illustrative design |
| Valid, unexpired token with sufficient proof | One token exchange creates one reset grant for the exact account |
| Two requests exchanging the same token | Never creates two independent reset sessions |
| Client-forged session cookie | Rejected rather than accepted merely for matching cookie name |
| Calling profile or email-change API with reset cookie | Rejected due to wrong authority type |
| Client modifies `accountId`, scope, or expiry | Authority and account still come from server-verified state |
| Account A form while cookie replaced by tab B | Transaction mismatch detected; never updates wrong account |
| Request from disallowed origin or missing CSRF | Rejected by chosen protection mechanism |
| Session expires while computing password hash | In-transaction check rejects before writing |
| Two completions on the same reset session | At most one password write; later request does not rewrite |
| Two reset sessions sharing password version | First completion invalidates remaining older authority |
| Password update fails mid-transaction | No fake completion state or reusable multi-change authority |
| Response lost after commit | Valid-context retry receives only old result, issues no login session |
| Old access token still has valid signature | Handled per published revocation policy, not assuming refresh tokens suffice |
| Password reset on account with MFA | New sign-in still enforces MFA; authenticators not auto-deleted |
| Cookie present while server record revoked | Server rejects; never trusts client cookie expiry |
| Reset session store or epoch store unreadable | Never defaults to allowing password change with unknown state |
| Post-reset notification delivery fails | Retry notification; password and closed authority state unchanged |
| Expired-session cleanup job has not run | Expired authority still rejected |
| Restoring backup containing pre-revocation tokens/sessions | Reconcile security state before serving again; never resurrect old rights |

Tests must cover multiple instances and other password-change paths, not just one controller. In systems with caches or JWTs, verify actual authorization decisions after reset rather than checking only a "revocation requested" event.

When restoring data from backups, security versions and revocation states can roll back. Operational procedures must reapply or reconcile newer decisions from authoritative sources before reopening flows; otherwise, affected authorities must be invalidated via a defined plan.

## 13. Decisions That Must Be Documented Explicitly

A password reset session design must answer practical questions: what proof allows session creation, what exact permissions the session holds, when it expires, which transaction consumes the authority, and how old sessions are handled.

It must also specify behavior when a token was exchanged yet the cookie was lost, when multiple tabs act simultaneously, when the password changed yet the response dropped, and when revocation services are slow or failing. These edge cases determine whether temporary authority stays truly bounded or becomes an unintended access path.

A password reset session fulfills its purpose when it lets the right person holding accepted proof reset the password once, and then terminates that authority. Ultimate application access must be established through login and the account's authentication policy.
