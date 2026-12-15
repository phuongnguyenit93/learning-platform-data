# Link replay attempt — Account recovery link replay

## 1. What is a link replay attempt?

A recovery link typically contains a token that allows the recipient to perform a sensitive action, such as resetting a password. If the server continues to accept the token after the action is complete, anyone holding a copy of the link can replay the request and modify the account again.

A **link replay attempt** is an attempt to reuse a previously sent recovery link or proof. The actor replaying it may be an attacker, but it can also be a browser resubmitting a form, a user double-clicking, or an automated component opening the link.

In the account recovery module, one must consider password reset links, recovery channel verification links, recovery case continuation links, and links granting permission to re-bind MFA or passkeys. These links do not necessarily carry the same privileges; each type must have its own purpose and state.

Example:

1. The system issues link L for a password reset request.
2. The account owner uses L and successfully sets a new password.
3. A copy of L remains in browser history or exposed logs.
4. Another person resubmits L with a password of their choosing.
5. If the server only checks signature and expiration, the second request may still be accepted.

The condition to protect is: **a recovery privilege may only be completed once within its granted scope, even when multiple requests arrive concurrently**.

## 2. Distinguishing replay, expiration, and first-use theft

| Scenario | Nature | Direct control |
| --- | --- | --- |
| Token used after completion | Replay of a consumed privilege | Single-use state and atomic check |
| Unused token past expiration | Use of expired proof | Server-side time validation |
| Token revoked or superseded | Use of an authorization no longer permitted | State check and re-issuance policy |
| Two requests using the same still-valid token | Concurrent race condition | Only one transaction is allowed to complete |
| Attacker obtains token and uses it before the owner | First-use theft | Anti-leakage, appropriate verification, and risk controls |
| Password reset token sent to MFA change endpoint | Misuse of purpose | Binding the token to the exact action |

Short lifetimes reduce the window during which a token can be exploited, but they do not guarantee single-use. If a token is valid for ten minutes and is reused after one minute, a time check will still pass.

Conversely, single-use does not guarantee the right person used it. If an attacker consumes the token first, the system may have correctly enforced the single-use limit while still recovering the account for the wrong person.

Do not interpret "replay was blocked" as "the recovery flow cannot be hijacked."

## 3. Links must represent a specific authority

A link can be modeled via a server-side challenge:

| Illustrative field | Role |
| --- | --- |
| challenge_id | Internal identifier for management and event logging |
| token_digest | Value used to match the token, not the plaintext token |
| account_id | Account to which the recovery privilege applies |
| tenant_id | Organizational scope if the system is multi-tenant |
| purpose | Purpose such as PASSWORD_RESET or RECOVERY_CONTACT_VERIFY |
| issued_at, expires_at | Issuance and expiration timestamps |
| state | ISSUED, CONSUMED, REVOKED, or SUPERSEDED |
| consumed_at | Timestamp when the privilege was consumed |
| issued_epoch | Recovery version at issuance time, if versioning is used |

Tokens should be generated using a cryptographic random source with suitable unpredictability, stored securely, bound to the user, time-limited, and invalidated after use. These are the properties OWASP specifies for recovery tokens. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#general-security-practices).

In an approach using high-entropy random tokens, the server can store a digest for comparison rather than storing the plaintext token. Do not generalize this storage approach to passwords or short codes: small-space codes also require brute-force mitigation and appropriate storage protection.

The token is a bearer secret: anyone possessing the token can attempt to exercise the privilege it represents. A challenge ID, ticket ID, or account email should never become an alternative privilege-granting secret.

Account, tenant, and purpose bindings must be checked against trusted data. Do not take `account_id` from a form and ignore the account bound to the token; do not let the caller arbitrarily choose `purpose` to escalate to a stronger action.

## 4. Why check-then-mark-used can still be bypassed

A common implementation:

~~~text
challenge = findByToken(token)

if challenge.isUnused() and challenge.isUnexpired():
    changePassword(challenge.accountId, newPassword)
    challenge.markConsumed()
~~~

Each individual request appears correct, yet two requests can pass the check together:

| Order | Request A | Request B |
| --- | --- | --- |
| 1 | Reads state = ISSUED | |
| 2 | | Reads state = ISSUED |
| 3 | Changes to password A | |
| 4 | | Changes to password B |
| 5 | Writes CONSUMED | |
| 6 | | Writes CONSUMED |

In the end the token only has one CONSUMED state, yet the account was modified twice. The `consumed_at` column does not protect actions that already happened before it was written.

The flaw lies in the gap between **checking the condition** and **executing the change**. Security requirements must be enforced at the authoritative write point, not merely in the controller or password entry screen.

A lock inside a single Java process is also insufficient when there are multiple instances. Two instances have two separate memory spaces and two separate locks. Single-use decisions must rely on shared state with appropriate concurrency guarantees.

## 5. Designing token consumption alongside the account change transaction

### 5.1. One option: consume at the completion step

For a simple password reset flow, the link can merely open the entry page, and the token is then consumed when the user submits a valid form.

~~~mermaid
sequenceDiagram
    participant U as User
    participant W as Recovery Service
    participant D as Authoritative State Store
    U->>W: GET recovery page
    W-->>U: Form, no change completed yet
    U->>W: POST token and new password
    W->>D: Begin transaction, lock related account
    W->>D: Transition ISSUED to CONSUMED if still valid
    alt Exactly one challenge consumed
        W->>D: Change password and update related state
        W->>D: Record events to publish, commit
        W-->>U: Complete, guide to normal sign-in
    else Could not consume
        W->>D: Rollback
        W-->>U: Link is no longer available
    end
~~~

This is an illustrative architectural option. If the system exchanges the link for a restricted recovery session in an earlier step, single-use enforcement must be applied at that exchange step and the new session's lifecycle must be managed separately, as discussed in section 8.

### 5.2. SQL illustrating the atomic boundary

The following describes the transaction idea, not a directly runnable script:

~~~sql
BEGIN;

-- :account_id comes from the token-matched challenge,
-- :tenant_id comes from the authenticated tenant context.
SELECT id, recovery_epoch
FROM account
WHERE id = :account_id
  AND tenant_id = :tenant_id
FOR UPDATE;

-- Read :db_now from the authoritative time source after acquiring the lock.
UPDATE recovery_challenge
SET state = 'CONSUMED',
    consumed_at = :db_now
WHERE id = :challenge_id
  AND token_digest = :presented_digest
  AND account_id = :account_id
  AND tenant_id = :tenant_id
  AND purpose = 'PASSWORD_RESET'
  AND state = 'ISSUED'
  AND expires_at > :db_now
  AND issued_epoch = :current_recovery_epoch;

-- Proceed only if updated row count equals exactly 1.
-- If 0 or anomalous: ROLLBACK, do not change password.

UPDATE account
SET password_hash = :new_password_hash,
    recovery_epoch = recovery_epoch + 1,
    session_epoch = session_epoch + 1
WHERE id = :account_id
  AND tenant_id = :tenant_id;

-- Invalidate other challenges within the scope
-- that policy requires to expire after this reset.

INSERT INTO recovery_outbox (event_id, event_type, account_id)
VALUES (:event_id, 'PASSWORD_RECOVERY_COMPLETED', :account_id);

COMMIT;
~~~

For this model to be meaningful, the implementation must also ensure:

- Looking up the token does not change the principal; constraints are re-checked at the write point.
- Lock acquisition order is consistent across issuance, revocation, and completion flows to reduce deadlocks.
- The updated row count is genuinely checked; errors are never swallowed to return success.
- Account changes belong to the same transaction as token consumption.
- If changing the password fails, the transaction rolls back the CONSUMED state as well.
- The expiration check uses server-side time with clear rules at acceptance time.
- Input password and related policies have already been validated before executing the change.

Expensive password hashing can be prepared beforehand to avoid holding locks for long; doing so must not skip state checks that must be re-executed inside the transaction.

If the database provides a time fixed to transaction start, do not assume it represents the current time after a long lock wait. Choose an appropriate time function and specify clearly at which step token expiration is evaluated.

### 5.3. Work outside the transaction

Sending emails, synchronizing sessions, and calling external services typically do not live inside the same database transaction. An outbox helps avoid losing post-commit work, but it does not make those external systems update synchronously in lockstep.

For example, incrementing `session_epoch` only enforces revocation if the session verification path actually checks that value. If a resource server still accepts old tokens without checking, incrementing a column alone is insufficient to block access.

Outcomes, controlled retries, and application propagation delays must be monitored. Never use "waiting to send email" as a reason to allow a consumed token to execute another password change.

## 6. A link opened multiple times is not necessarily an attack

### 6.1. Mail scanners, link previews, and browsers

A URL in an email may be opened by a security scanner, a preview generator, or a prefetcher. A user might also open it in two tabs.

Therefore, do not design GET as an operation that automatically changes a password, removes MFA, or completes recovery. RFC 9110 explains that safe methods allow automated retrieval and prefetching without causing harmful changes. [Source: RFC 9110, section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1).

A GET can be logged for operations, while distinguishing:

- **Access observation:** the link was requested.
- **Privilege consumption:** the system accepted an authorized action.
- **Change completion:** the business transaction committed.

Do not extend the token's lifetime each time the page is opened. Doing so would allow repeated access to extend the link's lifespan indefinitely.

### 6.2. POST alone does not solve everything

Switching from GET to POST only changes HTTP semantics; it does not create single-use state and does not inherently prevent CSRF.

If the browser uses cookies to maintain recovery context, apply appropriate server-side CSRF protections, check request origins per design, and protect cookies. SameSite is a defense-in-depth component, not a replacement for the full mechanism. [Source: OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

Clicking a "Continue" button also does not prove the person clicking is the account owner. It helps avoid unintended consumption, while identity verification levels must be determined by recovery policy.

## 7. Replay and legitimate retry must be handled differently

Suppose request A already committed a password change, but the response was lost on the network. The browser resends the same request.

The server must not perform the change a second time merely to make the UI less confusing. There are two common ways to organize this:

| Option | Behavior | Invariant to preserve |
| --- | --- | --- |
| Reject token reuse | Subsequent attempt receives a message that the link is no longer available | Guide user to try signing in or start a new request |
| Controlled idempotency support | The same completed operation can receive back a limited confirmation | Do not re-execute and do not grant additional privileges |

If supporting idempotency, do not treat a caller-chosen `Idempotency-Key` string as proof of ownership. It must be bound to the exact operation, authorized recovery context, and canonicalized request content or secure identifier.

Points to define:

- Are the two submissions truly the same operation, or did the input password change?
- Does the calling context still have permission to view that result?
- What is the result retention period and lookup scope?
- Can a minimal confirmation be returned without leaking account data?

Do not return login tokens, passwords, or new recovery privileges from a result cache. Do not store plaintext passwords to compare two submissions; if sensitive content needs binding, use a fingerprinting mechanism designed not to create an easily brute-forceable store.

**Idempotency** means repeated requests do not make the business change again. It does not mean the link is granted permission to be used multiple times.

## 8. Do not shift replay from the link to the recovery session

Some designs exchange the link token for a cookie or restricted session to clean the URL before subsequent steps. This approach requires analyzing both types of privileges.

| Stage | Existing privilege | Replay-defense condition |
| --- | --- | --- |
| Before exchange | Token in link | Only one exchange is accepted |
| After exchange | Restricted recovery session | Scope, TTL, and session state must be checked |
| Completion | Authority to perform final action | One valid change, then close or invalidate session |
| After success | Normal login session if a separate flow exists | Not inferred solely from reopening the link |

If an old token can spawn unlimited restricted sessions, even if each session only completes once, an attacker still gains multiple privileges to race with. The token consumption point must be atomically tied to creating a valid session; a session creation failure must not leave a half-baked state.

The new session should not have access to the entire application. If it only allows password reset, it must not be usable to change email, add a passkey, or remove MFA. After completion, copies of the restricted session must also lose their corresponding privileges.

Do not accidentally mix both models: a token that has already been exchanged must not simultaneously remain directly usable at the completion endpoint.

## 9. Signed JWTs can still be replayed

A JWT with a valid signature only proves the data has not been altered under the signing mechanism used and was issued by a party holding the appropriate key. It does not remember that someone else used the token earlier.

Checks such as issuer, audience, purpose, and expiration remain necessary. However:

~~~text
verifySignature(token)
verifyExpiry(token)
changePassword(token.subject, newPassword)
~~~

does not guarantee single-use.

RFC 7519 defines `jti` as the JWT identifier and notes its potential use to prevent replay. To achieve that goal in a specific flow, the system still needs a mechanism to record and enforce usage state appropriately. [Source: RFC 7519, section 4.1.7](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.7).

For example, a challenge record can be maintained by `jti` and consumed transactionally. Simply adding a random `jti` to the payload and verifying the signature on every submission does not make the token single-use.

Do not rotate system-wide signing keys every time someone resets a password. That has overly broad blast radius and does not replace managing the lifecycle of individual recovery privileges.

## 10. Link re-issuance, multiple devices, and distributed state

### 10.1. Clearly specify whether old links remain usable

When a user clicks "Resend," the system may choose to cancel the previous link or allow a bounded set of open challenges. The policy must be explicitly defined rather than leaving behavior accidentally dependent on implementation details.

If only the newest link is accepted, issuing a new one and marking the old link `SUPERSEDED` must be synchronized at the authoritative state store. Successfully sending a new email does not automatically void the old email.

Conversely, a public endpoint allowing continuous resends can be abused to invalidate the victim's links. Rate limiting, abuse controls, and careful re-issuance rules are required; do not lock accounts solely due to repeated unauthenticated requests.

After a successful password change, other challenges or recovery sessions within the scope requiring invalidation must be handled according to policy. Do not let an earlier-issued link change the password again merely because it carries a different token.

### 10.2. Do not make final decisions from stale caches

In multi-region or multi-instance systems, a read replica may still see `ISSUED` after another region has already consumed the token.

Caches can be used to offload certain reads, but the decision to accept a sensitive action must go through a coordination mechanism with suitable guarantees. Checking on a replica and then updating independently in each region can produce two successes.

If the state store needed for the single-use decision is unreachable, reject or request a controlled retry. Do not fall back to a "temporarily verify signature only" mode.

An atomic command in Redis and a password-change transaction in a different database also do not automatically form a single joint transaction. If that architecture is chosen, partial states, error recovery, and races with revocation flows must be resolved; simply naming an atomic command does not consider the problem solved.

## 11. Reducing opportunities for links to be copied

Replay defense handles privileges that have been used or invalidated. Reducing leakage also protects the period before first use.

Locations to review include access logs, tracing, browser history, analytics, screenshots, support tickets, the `Referer` header, and third-party resources on the recovery page.

An illustrative HTTP configuration for sensitive responses:

~~~http
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

The recovery page should avoid tracking scripts or unnecessary third-party resources that might receive URL information. Mask tokens at the proxy, application, and observability layers; masking only in the UI is insufficient.

Redirecting to a clean URL or scrubbing the displayed address by design may help, but that does not erase tokens already recorded in proxies, browsers, or earlier logs. The headers above also do not replace single-use state and do not protect against an already-compromised device.

Do not let support staff ask customers to paste a live recovery URL into chat. When investigation is needed, use a challenge ID or case reference that does not itself grant recovery authority.

## 12. Detecting and responding to a replay attempt

### 12.1. Record internal outcomes, limit public details

An internal event might look like:

~~~json
{
  "eventType": "RECOVERY_LINK_REJECTED",
  "challengeId": "challenge_example_42",
  "purpose": "PASSWORD_RESET",
  "reason": "ALREADY_CONSUMED",
  "observedAt": "2026-11-23T09:05:00Z",
  "requestId": "request_example_018",
  "accountMutationApplied": false
}
~~~

This is illustrative data containing no tokens or passwords. Do not log the raw URL into a request metadata field and accidentally reintroduce the secret into logs.

Internal reasons can distinguish already used, expired, revoked, wrong purpose, or non-existent. The response to the caller can group appropriate cases into:

> This link is no longer available. If you have completed recovery, please open the official sign-in page. If you still need assistance, please start a new request from an official channel.

Do not assume a single HTTP status code must be returned across every system; ensure error policies do not leak account information or allow the action to continue.

### 12.2. Evaluate signals rather than jumping to conclusions

A reopen immediately after success on the same browser may be caused by the user hitting Back or resubmitting. Multiple attempts from diverse sources after a token was used may warrant deeper investigation.

IP and User-Agent help investigation, but are not conclusive proof identifying the account owner. Mobile networks, VPNs, or browsers can change legitimately; an attacker can also mimic some of this information.

Correlate with:

- Prior successful recovery events.
- Unrecognized changes to password, MFA, or passkeys.
- Indications of the token appearing in logs or support channels.
- Number of challenges and accounts involved.
- Post-recovery access session state.

Do not automatically lock an account solely because an already-used token is resubmitted. If there are signs an unauthorized party consumed the token first, escalate to the suspected account compromise workflow and perform independent verification; blocking subsequent attempts does not address the consequences of the first use.

## 13. End-to-end example and outcomes to understand

Mai has a valid password reset link. Two requests A and B using the same token arrive at two different instances.

| Sequence | Correct outcome under transaction model |
| --- | --- |
| A wins completion first | A consumes the challenge and changes the password in the same transaction |
| B reads valid token from stale cache | Cache is insufficient to let B modify the account |
| A commits, B reaches atomic check | B fails to update an ISSUED challenge, so it does not change the password |
| A's response is lost, Mai resends | Not executed again; responds according to retry/idempotency policy |
| A fails before commit | Rolls back both password change and consumption; another request can proceed only if the token is still valid |
| Token expires while waiting for lock | Checks time at the acceptance point according to defined rules |
| Another previously issued link arrives | Checks state, version, and post-recovery invalidation policy |

In another variant, an attacker obtains the link before Mai and completes it first. Afterward Mai receives the error "link is no longer available."

The CONSUMED state proves a successful use occurred according to system data; it does not prove Mai was the one who used it. Appropriate messaging, an incident reporting path, and the ability to investigate granted access are needed. Do not instruct Mai to keep resubmitting a used token until she "gets lucky."

## 14. Common design mistakes

| Practice | Why it is insufficient | What to add |
| --- | --- | --- |
| Token only has a short lifetime | Can be used multiple times before expiration | Single-use state at the execution point |
| Marking CONSUMED after changing password outside transaction | Two requests can pass the check together | Atomic binding between consumption and change |
| Locking with `synchronized` in one JVM | Other instances do not share the same lock | Coordination mechanism at a shared state source |
| Adding `jti` without storing state | Cannot tell whether `jti` has already been used | Lifecycle enforcement by identifier |
| GET auto-completes recovery | Previews or crawlers can trigger it | Separate page viewing from intentional action |
| POST without CSRF defense when using cookies | Can be forced to submit from another context | CSRF validation suited to browser flows |
| Link creates multiple restricted sessions | Privileges are multiplied before the final step | Single-use exchange and new session management |
| Not checking purpose, tenant, or account | Token can be used outside intended scope | Server-side binding and validation |
| Skipping replay checks when state store fails | Guarantee is lost at the exact moment verification is unavailable | Controlled rejection and service recovery |
| Treating every resubmission as an attack | Wrongful lockouts or user disruption | Separate technical outcome from risk assessment |

Link replay defense is a property of the entire recovery privilege lifecycle: issue with the right scope, keep secret, accept atomically, complete once, and invalidate related privileges by policy. It must be combined with identity verification and session controls to reduce account takeover risk.

## References

- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): token properties and password reset flows.
- [RFC 9110 — Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1): safe HTTP method semantics and automated retrieval.
- [RFC 7519 — JWT ID](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.7): meaning of the `jti` identifier.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): protecting state-changing requests in browsers.
