# Reauthentication retry

## 1. Objectives and context

In the **Reauthentication** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson presents how to let users perform **controlled reauthentication retries** when they enter wrong evidence, encounter technical disruptions, or can no longer use an authentication method.

The module scope covers designing account recovery when losing a password, MFA, passkey, or authentication device, combining risk evaluation, single-use tokens, identity verification, abuse prevention, and session control. Retries are a critical junction: making retries too easy facilitates account takeover; locking too broadly turns protection into a denial-of-service tool against the account owner.

Running example: a signed-in user wants to replace MFA after losing their phone. The current session allows viewing basic information, yet replacing MFA requires fresh authentication evidence from a still-valid method. The user might mistype a backup code, cancel a passkey prompt, or hit a network error after submitting evidence. Each situation needs different handling.

After this lesson, readers will be able to:

- Classify errors to decide whether to retry, wait, switch methods, or enter account recovery.
- Design server-side retry budgets, cooldowns, and challenge states.
- Handle duplicate requests, replays, and races across concurrent requests.
- Ensure retries do not self-elevate session permissions or weaken authentication requirements.

**Reauthentication** is authenticating again within an established identity or session context. **Account recovery** is the workflow for restoring access when required authentication methods can no longer be used. Clicking "I lost my device" only starts another workflow; it does not yet prove identity.

## 2. Two types of retry to distinguish

### 2.1. Trying new authentication evidence

The user re-enters a password, enters a different OTP, or performs a new passkey authentication. This is a new verification opportunity. The server must enforce request admission policy and attempt budgets before processing the evidence.

Only a trusted verification outcome from the verifier determines whether an authentication attempt succeeded or failed. Browser-sent notices such as `userCancelled=true` are insufficient for the server to classify a request containing bad evidence as "not counted".

### 2.2. Resending the same request because the outcome was not received

The client sends evidence, the server finishes processing, yet the connection drops before the response reaches the browser. The client does not know the outcome, so it resends **with the same request identifier and same payload**.

This is an idempotency problem: the system should return the recorded outcome rather than re-verifying and deducting another attempt. At the same time, it must not accept already-used evidence for a new operation.

| Situation | Nature | Handling direction |
| --- | --- | --- |
| Entering a different password after a mistake | New authentication attempt | Check budget then verify |
| Resending the same request after network timeout | Querying or resuming the same processing run | Look up outcome by identifier; do not double-count |
| Requesting a new challenge after challenge expiration | Starting a new ceremony | Preserve limits broader in scope than the challenge |
| Clicking resend code via delivery channel | Requesting code issuance or delivery | Apply separate send limits |
| Cancelling passkey dialog before sending assertion | Incomplete client-side interaction | May allow controlled reopening |
| Reusing an already-consumed OTP in a new request | Replay | Reject; do not treat as a valid duplicate request |

Do not implement an automatic loop that resends passwords or OTPs on every error. After a network error, prefer reading request status or reusing the exact idempotency key. New evidence needs a new request identifier.

## 3. Invariants that must always hold

In this lesson's illustrative design, the following invariants apply throughout:

1. **Failures grant no permissions.** Wrong codes, timeouts, cancellations, and infrastructure errors never raise session assurance.
2. **The server holds authoritative state.** Countdown timers or disabled buttons in the UI only assist UX.
3. **No extra budget is granted by changing context wrappers.** Switching tabs, sessions, challenges, IPs, or methods does not clear the corresponding account limits.
4. **Evidence is bound to the exact context.** Success must belong to the right account, purpose, and still-valid execution run.
5. **One outcome is finalized only once.** Duplicate requests do not create extra failures; successful evidence does not mint multiple execution permissions.
6. **Uncertainty does not become success.** When decision state cannot be read or it is unknown whether the verifier completed, keep the sensitive action unauthorized.
7. **When authentication options are exhausted, switch workflows.** Retries never turn into permission to skip MFA or enroll a new factor.

For example: reaching the backup-code attempt limit must not lead to a "Skip verification" button. The system can route the user to a recovery workflow with independent evidence, wait periods, and appropriate controls.

## 4. Minimal data model

Separate **operation intent**, **reauthentication attempt**, **challenge**, and **verification request**.

| Component | Typical fields | Role |
| --- | --- | --- |
| Operation intent | Account, operation type, key parameters, expiration | Defines what authority the user is requesting |
| Reauthentication attempt | Attempt ID, intent ID, session context, required assurance level, state | Manages one reauthentication run |
| Challenge | Challenge ID, method, security value or reference, version, expiration | Binds evidence to one ceremony |
| Verification request | Request ID, payload checksum, in-progress state or outcome | Supports idempotency |
| Retry budget | Scope, failure count, in-flight verifications, reopen timestamp | Controls trial opportunities |
| Reauthentication grant | Grant ID, account, session, intent, assurance level, expiration, usage state | Permits executing the exact authenticated operation |

An attempt may contain:

```text
attemptId
accountId
logicalSessionId
intentId
requiredAssurancePolicy
allowedAuthenticatorIds
state
challengeVersion
createdAt
expiresAt
nextAllowedAt
authStateVersion
riskPolicyVersion
```

`logicalSessionId` is an internal session identifier, not a copy of the secret cookie. If the cookie is rotated after success, the server can still trace the relationship between pre-rotation and post-rotation sessions.

`authStateVersion` changes whenever an event renders prior results untrustworthy, such as method revocation, account recovery, or session invalidation. Field names and implementations vary by system; what matters is rechecking in-flight results before finalizing.

For MFA replacement, intent should bind change type and required target data. If the user switches from "add device" to "remove all old methods", the server must re-evaluate requirements. An authentication result for a lighter operation does not automatically authorize a higher-impact operation.

## 5. Lifecycle and states

```mermaid
stateDiagram-v2
    [*] --> PENDING: Create valid attempt
    PENDING --> VERIFYING: Reserve slot in budget
    VERIFYING --> SUCCEEDED: Valid evidence and context still active
    VERIFYING --> COOLDOWN: Wrong evidence, attempts remaining
    VERIFYING --> EXHAUSTED: Attempt budget depleted
    VERIFYING --> PENDING: Technical error safely identified
    COOLDOWN --> PENDING: Wait elapsed and broader budgets remain
    PENDING --> EXPIRED: Expired
    COOLDOWN --> EXPIRED: Expired
    VERIFYING --> EXPIRED: Expired before finalizing result
    PENDING --> CANCELLED: User cancelled or context revoked
    COOLDOWN --> CANCELLED: User cancelled or context revoked
    VERIFYING --> CANCELLED: Session or context revoked
    SUCCEEDED --> [*]
    EXHAUSTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

The diagram depicts an attempt allowing one active verification request at a time. A system allowing concurrency must reserve budget per request and prevent multiple results from finalizing success together.

- `COOLDOWN` is only a waiting period. After it ends, other limits must still be checked.
- `EXHAUSTED` closes the current attempt. A new attempt does not clear account- or authenticator-level counters.
- `EXPIRED` is a terminal state. Never extend a challenge just because the user clicked retry.
- `CANCELLED` does not erase failure history or abuse signals.
- `SUCCEEDED` records the authentication outcome. Authority to change MFA must still be checked and consumed at the action execution endpoint.

For in-flight verification requests, any late-arriving result must be blocked if the attempt expired, was cancelled, or has a mismatched context version.

## 6. Multi-layered retry budgets

### 6.1. Why a counter on the challenge alone is not enough

Suppose each challenge allows five code entries. If creating a new challenge always grants five fresh tries, an attacker can cycle challenges continuously to bypass the limit.

Similarly, IP limits are bypassed via multiple IPs; session limits are bypassed by opening multiple sessions; per-method limits can be exploited by trying each method in turn.

A practical model must coordinate scopes:

- **Challenge or attempt:** limits the current interaction round.
- **Account and authenticator:** limits guessing the same factor across multiple challenges and sessions.
- **Account and sensitive operation group:** aggregate limits when switching methods or creating new intents.
- **Source:** IP, network range, device, or automation signals to reduce attack traffic.
- **Service:** limits verification capacity and notification delivery cost.

Proceed only when **all** relevant limits still permit it. Never sum budgets into a combined total of allowed tries.

### 6.2. Illustrative configuration

The following table is a hypothetical configuration to explain the mechanism and must be tuned to threat models and usage data. Numbers are not universal thresholds.

| Scope | Illustrative policy | When threshold reached |
| --- | --- | --- |
| Single code-entry attempt | Maximum 5 failed results | Close attempt |
| Single account and authenticator | Maximum 10 failures in a 15-minute sliding window | Temporarily pause verifying that factor |
| Single account and factor-change action group | Maximum 10 failures in a 15-minute sliding window, across methods | Block further tries for the action group |
| Single account and authenticator | Block at 30 consecutive failures | Disable authenticator and require appropriate recovery or rebinding workflow |
| Single code-delivery attempt | At least 60 seconds between sends; plus per-account quota | Do not generate new send |
| Single attempt | 5-minute absolute lifetime | Restart ceremony if still permitted |
| Single operation grant | Valid for 2 minutes and single-use | Reauthenticate if not yet executed |

Sliding windows can expire over time. A **consecutive failures** counter has different semantics: cooldown expiration or a 15-minute window expiration does not clear it automatically. Once an authenticator is disabled, creating a new attempt does not re-enable it.

Within NIST SP 800-63B-4, section 3.2.2 sets a default ceiling of 100 consecutive failed attempts per authenticator on an account when this rate-limiting mechanism applies; it may be set lower. That is an upper bound, not the number of tries to grant for every OTP. Section 3.1.3.2 also specifies that issuing a new out-of-band secret must not reset the failure count. [Source: NIST — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#rate-limiting-throttling).

Local authenticator unlock PIN limits are a separate mechanism enforced by the authenticator or platform. Do not use server-side retry counters to infer how many device PIN tries the user has left.

### 6.3. When may counters be reset?

Reset selectively after a success at sufficient assurance for **the exact proven authenticator**, per applicable policy. Never use a weaker success to clear failures on a stronger method. This is also noted by NIST in section 3.2.2. [Source: NIST — Rate Limiting](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#rate-limiting-throttling).

In this illustrative model, do not clear aggregate anti-abuse windows and attack-detection data just because of one successful authentication. Otherwise, someone who knows a weak method could repeatedly use it to "wash" attempt history on other methods.

Do not reset budgets when:

- Reloading the page, opening a new tab, clearing cookies, or changing IP.
- Creating a new attempt, challenge, or intent.
- Resending a code, changing language, or switching support channels.
- Client self-reports cancelling a dialog or self-reports a network error.

## 7. Server-side cooldown and backoff

Backoff increases waiting time between failed attempts. An illustrative formula:

```text
delay(n) = min(60 seconds, 2 seconds × 2^(n - 1))
nextAllowedAt = serverNow + delay(n)
```

With `n` as the number of failures in the attempt, the first four failures produce delays of 2, 4, 8, and 16 seconds. In a five-failure configuration, the fifth failure closes the attempt rather than promising another try after cooldown.

When multiple policies apply together, the earliest retry time is the latest of all temporary block deadlines; if already disabled, there is no automatic retry time.

The server must:

- Use trusted system time; never accept `nextAllowedAt` from the client.
- Recheck lifetimes and budgets on every request.
- Return an appropriate `Retry-After` when using HTTP 429.
- Never sleep an application thread for the duration of the cooldown.
- Never extend cooldown merely because duplicate copies of an already-processed request arrive.
- Rate-limit traffic early so blocked requests stop consuming resources.

The client displays wait times from server responses. If adding jitter to retry scheduling during infrastructure recovery, jitter only delays further; it must never cause requests to arrive before the server-permitted timestamp.

Do not automatically reopen the passkey dialog or continuously send pushes when cooldown ends. An authentication action requires explicit user intent.

## 8. Error classification by method

| Observed outcome | Authentication counter handling | Appropriate behavior |
| --- | --- | --- |
| Verifier determines password or code invalid | Record one failure | Allow retry if budget remains |
| Challenge expired or no longer current version | Do not count as a guess against a live challenge; still subject to request abuse limits | Restart ceremony |
| OTP already consumed | Do not verify successfully again; record replay per policy | Look up prior request or use fresh evidence |
| Browser returns no assertion | Do not automatically record a server-side cryptographic failure | Guide limited retry |
| Verifier or state store unavailable | Do not classify as "user entered wrong value" | Keep operation blocked, return temporary error |
| Verification request lost its response | Do not conclude a new try | Read status or resend with same identifier |
| User reports losing all compliant methods | Do not continue futile retry loop | Transition to recovery workflow |

Do not expose the entire internal classification in public messages. The server may know whether a code was wrong, stale, or already used, while the UI can show a generic message such as "Could not verify with this code".

### 8.1. Password

Distinguish request format validation from password verification. Requests missing fields or exceeding size bounds are rejected early and governed by separate traffic limits. When the server actually matches a candidate password and gets a wrong result, it must record that attempt.

Never store passwords in logs, retry queues, or idempotency records. Never retain passwords for the browser to auto-resend periodically.

### 8.2. OTP and backup codes

A successfully verified code must be marked used via an atomic operation. For TOTP, replay prevention must cover all challenges and sessions that can use the same authenticator; marking only "challenge used" is insufficient.

Do not continually widen the TOTP acceptance window to make retries succeed more easily. Clock-skew cases need separate guidance and remain subject to attempt limits.

For codes sent over a delivery channel, the illustrative configuration adopts a policy where a new code invalidates the previous code. Version updates and issuance must be consistent; duplicate send requests must not mint two new codes. A delivery provider failure does not guarantee the user failed to receive the code.

Backup codes are consumed one code at a time. Do not mark the entire set used because one code was mistyped. Whether possessing a backup code suffices for the target operation is a recovery or authentication policy decision, not a retry button's decision.

### 8.3. Passkey and WebAuthn

WebAuthn can return `NotAllowedError` along multiple paths such as finding no matching credential or receiving no user consent. Do not uniquely infer that the user entered a wrong PIN. When an assertion exists, the server must still check challenge, origin, RP ID, signature, and ceremony user verification requirements. [Source: W3C WebAuthn — Authentication Assertion Verification](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

In this design, reopening the dialog after a ceremony ends uses a new challenge and invalidates the superseded challenge. That rule does not permit resetting account budgets.

When simply resending the same request whose outcome is still unknown, the client uses the old identifier to look up the outcome; do not implicitly spawn a new ceremony. The user may pick another registered passkey if that method satisfies policy. Registering a new passkey is a separate sensitive operation.

### 8.4. Push and code delivery channels

Push send retries require separate limits to prevent harassment or approval fatigue. A "This wasn't me" response must enter risk evaluation rather than automatically sending more prompts.

An email or phone number just entered by someone requesting recovery does not automatically become a trusted channel. Ability to receive a code also does not prove the assurance level required by an MFA-replacement operation.

When the password is right yet the second factor fails, the user may have lost their device or the password may be compromised. OWASP recommends providing another suitable method and notification mechanisms; MFA recovery must avoid becoming an MFA bypass. [Source: OWASP — Failed Login Attempts and Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#failed-login-attempts).

## 9. Idempotency and replay prevention

These two mechanisms serve two different goals:

- **Idempotency:** the same valid request produces only one logical outcome.
- **Anti-replay:** previously used or out-of-context evidence grants no additional permission.

An idempotency record can be keyed by:

```text
accountId + logicalSessionId + attemptId + requestId
```

The server stores a canonicalized payload checksum. If the payload contains a password or low-entropy code, do not store an unkeyed hash as the checksum because it enables offline guessing. Use an HMAC with a server-managed private key, avoid retaining sensitive data, and use short retention lifetimes.

Processing rules:

1. Same key and same payload: return the old outcome or in-progress status.
2. Same key but different payload: reject with conflict.
3. New key: treat as a new request subject to admission control.
4. Prior outcomes are returned only to the exact context authorized to access them.
5. Revoked sessions or expired grants must not be revived via old outcome records.

After success, the status endpoint should return info like `CONFIRMED` and intent execution status. If redistributing a grant reference is needed, it may point only to **the same grant** while still valid and usable in the current context; never mint a new grant.

A dangerous bug is exempting every request sharing `requestId` from limits without checking the payload. An attacker could keep a fixed ID and swap guessed codes thousands of times.

Idempotency records also need size, count, and retention bounds. Never create unbounded persistent records for anonymous requests or attempts outside the caller's access rights.

## 10. Atomic handling and concurrency

### 10.1. The "read-then-increment" bug

An incorrect implementation:

```text
If failures < limit:
    verify evidence
    if wrong then failures = failures + 1
```

When the counter is 4 and the limit is 5, ten parallel requests can all read 4 and all undergo verification. Whether the final count is 5 or 14, the system granted many extra guesses.

Budget slots must be reserved **before** performing verification:

```text
confirmedFailures + inFlightReservations < applicableLimit
```

The expression must hold across all applicable scopes. For request rate limits and send limits, every admitted request can consume its own budget even if it does not subsequently become an authentication failure.

### 10.2. Illustrative processing flow

The snippet below is Java-style pseudocode describing contracts between components. It is not a complete implementation class.

```java
Outcome verify(ReauthRequest request, Session session) {
    requireActiveSession(session);
    validateRequestBoundsAndCsrf(request, session);

    BoundContext context = loadOwnedAttempt(request.attemptId(), session);
    RequestDigest digest = keyedDigest(request, context);

    Admission admission = admissionStore.beginAtomically(
        context, request.requestId(), digest, clock.instant()
    );

    if (admission.isExistingRequest()) {
        return admission.existingOutcomeAfterAccessCheck(session);
    }
    if (!admission.isAllowed()) {
        return admission.denial();
    }

    Reservation reservation = admission.reservation();
    VerificationResult result;
    try {
        result = verifier.verify(
            reservation.boundChallenge(),
            request.proof()
        );
    } catch (VerifierUnavailable error) {
        return admissionStore.finishUnavailableAtomically(reservation);
    }

    return admissionStore.finishAtomically(
        reservation, result, clock.instant()
    );
}
```

`beginAtomically` must consistently check ownership, state, lifetime, cooldown, all budgets, idempotency key, and create the reservation. Never create two reservations for two copies of the same request.

`finishAtomically` must:

- Finalize a reservation only once.
- Check that the reservation is still valid, matching challenge version and context.
- Recheck session, authenticator status, risk policy, and absolute expiration.
- On failure: convert one reservation into one failure, update cooldown or close attempt.
- On success: consume single-use evidence in the appropriate scope, complete the attempt, and record a single grant.
- Save the idempotency result consistently with decision mutations.

Do not hold a database transaction or distributed lock across calls to external providers. Reservations with leases and fencing tokens prevent a stale worker from finalizing results after processing ownership moved to another worker.

When a worker crashes, do not hastily refund every reservation as if verification certainly never ran. Determine the outcome via the verifier's request ID, or apply conservative handling. An expired-lease reservation must not finalize success late. When uncertain whether an attempt was spent, the system can keep it held in the budget to avoid opening unlimited guesses.

Changes across multiple data stores require a clear coordination strategy. When atomicity between code consumption and grant creation is not yet guaranteed, keep a reconcilable incomplete state; never return success before authoritative state is recorded.

## 11. API contracts and messaging

Example internal endpoints of an application:

```text
POST /security/reauthentication/attempts
POST /security/reauthentication/attempts/{attemptId}/verify
POST /security/reauthentication/attempts/{attemptId}/resend
GET  /security/reauthentication/attempts/{attemptId}/requests/{requestId}
POST /security/authenticator-changes/{intentId}/confirm
```

These are illustrative names. Every endpoint requires access control, session-appropriate CSRF protection, request-origin checks, and keeping secrets out of URLs.

A temporary throttle response:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 16
Cache-Control: no-store
Content-Type: application/json

{
  "code": "REAUTH_RETRY_LATER",
  "message": "Please wait before trying again.",
  "retryAfterSeconds": 16,
  "canUseAnotherMethod": true
}
```

`canUseAnotherMethod` should be returned only after the caller is authorized to view the context, and only when another method remains policy-permitted. Aggregate account limits may set this value to `false`.

| Outcome | Illustrative HTTP | User-facing message |
| --- | --- | --- |
| Verification finalized successfully | 200 | Verified, continue the requested operation |
| Unacceptable evidence | 400 | Could not verify with this information |
| Context superseded | 409 | This request is no longer valid, please start again |
| Currently rate-limited | 429 | Please wait before trying again |
| Session ended | 401 | Need to sign in or start an appropriate workflow |
| Unable to verify due to temporary service outage | 503 | Unable to verify right now, please try again later |

HTTP status codes do not replace security checks. Do not let status endpoints become oracles to enumerate accounts, probe registered methods, or read another user's state.

At unauthenticated recovery request steps, OWASP recommends consistent responses for existing and non-existing accounts, anti-abuse limits on sending, and expiring single-use tokens. Never lock an account just because someone submitted a password reset request. [Source: OWASP — Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

## 12. Retries and session control

During retries, the server maintains **not granting permission for the sensitive operation**. Policy may let a valid session continue viewing basic data, or demand ending the session upon takeover indicators.

Do not update `lastSuccessfulAuthenticationAt` after a failed request. Opening a challenge or clicking retry must not indefinitely extend the authentication age required for an operation.

NIST distinguishes overall timeout and inactivity timeout: a session must terminate when the corresponding timeout expires; successful reauthentication can reset both. Never treat a failed retry as a successful authentication event. [Source: NIST — Session Management, Reauthentication](https://pages.nist.gov/800-63-4/sp800-63b/session/#reauthentication).

After success in the illustrative design:

1. Record timestamp, method, and actually achieved assurance level.
2. Rotate session identifier on security-state changes or privilege elevation per session policy.
3. Issue a short-lived grant restricted to the exact intent and session.
4. When executing the operation, recheck permissions, risk, authentication state version, and grant validity.
5. Consume the grant together with recording the change in a transaction or equivalent consistency flow.
6. Apply revocation of old sessions, tokens, or factors per policy for the recovery or change event.

Operation identifiers also need idempotency: resending the MFA change confirmation after a lost response must return the same outcome without applying the change a second time.

Do not equate "reauthenticated" with "recovery finished". If the user lost required factors, the recovery workflow must establish appropriate evidence before binding a new method. Receiving an email or a support agent's reply does not automatically turn a session into a high-assurance session.

## 13. Progression example

Suppose an account has one method still satisfying policy to reauthenticate before replacing MFA. Attempts expire after five minutes, allow up to five failed results, and obey the aggregate limits described earlier.

| Step | Event | Server-side outcome |
| --- | --- | --- |
| 1 | Create MFA-change intent and attempt A | MFA-change permission not granted yet |
| 2 | Send request R1 with wrong code | One failure, two-second cooldown |
| 3 | Client loses response and resends R1 with same payload | Returns same outcome, does not increment failures |
| 4 | Send R2 during cooldown | Rejected before verification, subject to traffic rate limits |
| 5 | Cooldown ends, send R3 with wrong code | Two failures, four-second cooldown |
| 6 | Cooldown ends, send R4 with valid code | Consumes code and finalizes one grant G |
| 7 | Response lost after R4 committed | Status endpoint reports the same finalized outcome |
| 8 | Send operation O1 to confirm MFA change with G | Rechecks context, consumes G, and records change |
| 9 | Resend O1 because response was missed | Returns same operation outcome |
| 10 | Reuse consumed code in a new request or operation | Grants no additional permission |

In another branch, the user fails five times and attempt A closes. They then create attempt B. B's own counter may start at zero, yet account, authenticator, and aggregate window counters retain relevant history.

If total failures continue to hit the authenticator-disable threshold, the user needs another valid method or a recovery workflow. There is no "wait one minute and consider the device verified" rule.

If all eligible methods are lost, the UI must provide an appropriate recovery entry point. Never force users to keep entering codes from a device they no longer own.

## 14. Abuse prevention and operational observability

Retries can be exploited for code guessing, causing account lockouts, bulk SMS sending, push bombing, or exhausting password-hashing capacity.

Limit layers should have distinct goals:

- Failure counters protect authentication secrets.
- Request limits and in-flight verification caps protect resources.
- Resend limits protect communication channels and costs.
- Aggregate limits prevent switching methods, sessions, or IPs to evade policy.
- Risk evaluation decides when broader blocking, notification, or workflow escalation is needed.

Do not permanently lock an entire account from a few unauthenticated requests. Disabling an authenticator at threshold requires a clear recovery workflow, while edge anti-abuse controls reduce an attacker's ability to intentionally push the owner into that state.

Useful metrics:

| Metric | What to watch |
| --- | --- |
| Post-retry success rate by method | Detect high-friction flows or failing methods |
| Technical error rate vs wrong evidence | Avoid blaming users for infrastructure outages |
| Attempts per account | Detect limit evasion or UX causing repeated restarts |
| Resend rate and delivery cost | Detect communication channel abuse |
| Requests blocked pre-verification | Assess attack load and admission control effectiveness |
| Stuck reservations or late commits rejected | Detect synchronization incidents |
| Recovery transition and completion rate | Evaluate whether users have a viable escape path |

Do not attach high-cardinality account IDs as metric labels. Access-controlled audit logs can store internal identifiers, request IDs, event types, internal reasons, and policy versions.

Never write passwords, OTPs, backup codes, session cookies, or full assertions into ordinary logs. Security notifications need rate limits and aggregation so alerts themselves do not become harassment tools.

When the state store or distributed rate limiter fails, never silently fall back to per-instance in-memory counters to continue permitting sensitive operations. Systems may continue only if a fallback mode preserves defined invariants; otherwise, return a temporary error and preserve unauthorized state.

## 15. Common design mistakes

| Mistake | Consequence | Proper design |
| --- | --- | --- |
| Rate-limiting only in the UI | Direct API calls allow unlimited guessing | Check every request on the server |
| Clearing failure counts on new challenge | Continuously grants fresh guessing budgets | Retain limits at account and authenticator levels |
| Rate-limiting solely by IP | Bypassed via distributed sources; affects shared networks | Coordinate multiple scopes |
| Deducting extra tries for duplicate requests | Users lose tries due to poor networks | Idempotency with payload checksum |
| Exempting all requests sharing request ID | One ID used for countless guessed codes | Bind key to identical payload |
| Counting provider errors as wrong input | Causes lockouts from infrastructure issues | Separate technical errors and manage reservations |
| Re-enabling disabled authenticator after cooldown | Bypasses consecutive-failure threshold | Distinguish temporary throttling from disabling |
| Auto-lowering requirements after many failures | Retries become an MFA bypass path | Use eligible methods or independent recovery |
| Accepting all old codes after resend | Expands valid evidence surface | Clear versioning and expiration policies |
| Updating auth timestamp when starting retry | Holds sensitive rights indefinitely unverified | Update only after finalized success |
| Finalizing success after session revocation | Grants permissions from stale results | Check versions and state at commit |
| Minting a new grant when reading old outcomes | One proof yields multiple grants | Return the same outcome and same valid grant |

Well-designed reauthentication retries let users correct mistakes and overcome technical disruptions while preserving identity-proof requirements. Authority to perform an operation emerges only from a consistently finalized, still-valid, properly scoped authentication success.

## 16. References

- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): references sections 3.1.3.2 and 3.2.2 on out-of-band secrets and retry limits.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): references section 5.2 on reauthentication and timeouts.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication context for risk events and sensitive actions.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): second-factor failures and MFA reset workflows.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): non-enumerating responses and recovery request controls.
- [W3C — Web Authentication Level 3](https://www.w3.org/TR/webauthn-3/): ceremony handling and authentication assertion verification.

States, endpoints, reservations, backoff formulas, and numeric thresholds in this lesson are illustrative designs. Applying standards requires cross-checking the exact authenticator type, assurance level, and deployment context.
