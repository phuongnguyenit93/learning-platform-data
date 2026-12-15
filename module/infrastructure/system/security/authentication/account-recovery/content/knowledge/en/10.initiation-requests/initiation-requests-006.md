# Recovery request cancellation — Cancelling an account recovery request

## 1. Cancelling a request is a security operation

Users may initiate recovery and then remember their password, find the device containing their passkey, or realize they selected the wrong account. They might also receive a notification about a request they did not create. In these situations, the system needs an explicit, server-enforced way to terminate the request.

**Recovery request cancellation** is transitioning an active recovery transaction to a cancelled state so that the transaction and any privileges derived from it can no longer grant recovery authority. Closing the browser, clearing cookies, or ignoring an email does not perform this change.

In a secure account recovery module, a request may serve password resets, MFA loss handling, passkey re-registration, or authentication device replacement. Cancellation must stop the exact selected transaction while avoiding turning a cancel button into a tool to lock accounts or revoke someone else's sessions.

After this lesson, learners can determine who is authorized to cancel, what gets cancelled, how to model the transaction lifecycle, and how to handle races between cancellation and recovery completion.

## 2. Scoping the cancellation operation accurately

Actions that may appear on the same interface must be distinguished:

| Action | Primary effect | Does it invalidate the current request? |
| --- | --- | --- |
| Close page or click back | Ends interaction on the device | No, unless a server-accepted cancellation command is sent |
| Cancel request | Terminates an active recovery transaction | Yes |
| Let expire | Terminates validity via transaction timeout | Yes, per expiration rules |
| Resend code | Creates or replaces a challenge per policy | Does not mean cancelling the entire transaction |
| Report “this wasn't me” | Creates a suspicion signal or incident record | Policy-dependent; may accompany cancelling the specific transaction |
| Revoke sessions or security-lock account | Changes account security state | Separate business operation requiring separate authority and policy |

For example, Lan finds her phone with the MFA app and cancels the request to re-register MFA. The expected result is that the request can no longer be used to change MFA. Lan's valid sign-in session on her computer is not automatically signed out simply because the request was cancelled.

If the password was already changed or a new passkey was successfully registered, the request is already completed. A late cancellation operation cannot be described as having reversed that outcome. When account takeover is suspected, transition to a controlled incident-response workflow, such as re-authentication, reviewing changes, and revoking credentials or sessions under proper authority.

## 3. State model and invariants

An illustrative model for a recovery transaction:

```mermaid
stateDiagram-v2
    [*] --> AWAITING_PROOF
    AWAITING_PROOF --> PROOF_VERIFIED: Sufficient evidence
    PROOF_VERIFIED --> READY_TO_COMPLETE: Policy conditions met
    READY_TO_COMPLETE --> COMPLETED: Credentials updated
    AWAITING_PROOF --> CANCELLED: Cancellation accepted
    PROOF_VERIFIED --> CANCELLED: Cancellation accepted
    READY_TO_COMPLETE --> CANCELLED: Cancellation accepted
    AWAITING_PROOF --> EXPIRED: Expired
    PROOF_VERIFIED --> EXPIRED: Expired
    READY_TO_COMPLETE --> EXPIRED: Expired
    CANCELLED --> [*]
    EXPIRED --> [*]
    COMPLETED --> [*]
```

State names may vary by product. The critical invariants are:

1. A transaction has only one valid terminal outcome: completed, cancelled, or expired.
2. A cancelled transaction must not be reopened by old codes, resend actions, or a delayed callback.
3. Every step capable of granting authority must check the transaction's current state, not just token signatures or expiration timestamps.
4. Cancellation and completion must have a single deterministic ordering when executing concurrently.
5. Cancelling one transaction does not implicitly cancel all transactions or all sessions of the same account.

Evidence verified prior to cancellation may still be retained in history per retention policy, yet must never continue serving as execution authority for the cancelled transaction. If the user wants to start over, the system creates a new transaction and re-evaluates evidence per policy; never reactivate the old transaction.

## 4. Who is authorized to cancel?

A request's public identifier only helps locate the record. Knowing an email, username, or `requestId` is not proof of authority to cancel.

| Principal or evidence | Scope of authority that may be granted | Conditions to enforce |
| --- | --- | --- |
| Signed-in user of the target account | Cancel transactions belonging to that account | Server-side authorization check; re-authenticate when risk warrants |
| Initiator holding a transaction secret | Cancel the exact created transaction | Unpredictable secret, proper lifetime, bound to the exact transaction, and limited to cancellation only |
| Recipient of notification via registered channel | Cancel the notified transaction if policy permits | Dedicated cancellation token; infer no password-reset or MFA-change authority |
| Support agent | Cancel within assigned permission scope | Documented reason, audit trail, and appropriate record checks |
| Caller knowing only an account identifier | No arbitrary cancellation authority | Prevent enumerating or disrupting another person's transactions |

Someone who lost all authentication factors may not be able to sign in yet. Allowing only signed-in accounts to cancel might prevent them from cancelling their own in-progress request. One option is issuing a transaction-management secret at initiation, stored safely in the browser context and scoped strictly to that request. This is a narrowly scoped capability, not an account sign-in session.

Cancellation authority via email must be evaluated against denial-of-service risks. Someone controlling the mailbox could continuously cancel the account owner's recovery attempts. If the email channel itself is suspected compromised, the system needs alternative verification or support paths rather than granting that channel an infinite veto. No single cancellation evidence threshold fits every account model.

When the user is authenticated, the server derives the principal from the trusted authentication context and matches it against the account stored in the transaction. Never trust a browser-sent `accountId` field to determine ownership.

## 5. Cancellation tokens must be separate from recovery tokens

A link in an email may carry a token permitting cancellation of that exact request. That token must be designed as a bearer secret: whoever holds it can execute the exact granted privilege during its validity period.

Properties that must be defined include:

- Bound to the transaction, account or tenant scope, and the `CANCEL_RECOVERY` purpose.
- Unpredictable, time-bounded, and revocable server-side.
- Rejected at endpoints for OTP verification, password reset, MFA removal, or passkey registration.
- Once cancellation authority is consumed, calling it again creates no further security effects; the token must not be reused for new requests.
- If random tokens are stored server-side, store an appropriate hash rather than plaintext; never log tokens.

Example server-side data, not required URL contents:

```text
cancellationCapability:
    tokenDigest
    recoveryRequestId
    purpose = CANCEL_RECOVERY
    expiresAt
    consumedAt
    allowedAction = CANCEL_THIS_REQUEST
```

A valid recovery token does not automatically become a cancellation token. If a product wants a multi-privilege transaction-management context, each privilege must be explicitly granted and checked; never share a single validator that only checks whether a token has a valid signature.

### Email links must not auto-cancel on page open

Mail scanners, anti-malware software, or link-preview features can fetch links before the user does. Therefore, a `GET` to the confirmation page should only display appropriate content; the cancellation itself requires a state-changing confirmation action, such as `POST`.

For cookie-based flows, CSRF protection is required for state-changing requests. When using a cancellation token as a dedicated capability, bind it to the exact purpose, control token exposure, and design an appropriate confirmation step; switching the method to `POST` alone does not guarantee CSRF protection. Do not use pages with third-party analytics scripts that leak tokens via URLs, referrers, or logs. Pages carrying secrets require appropriate cache and referrer policies.

The confirmation step reduces accidental cancellations from link scanners, yet does not replace server-side authorization checks.

## 6. Cancellation must invalidate all transaction privileges

Setting `status = CANCELLED` in one table is insufficient if other endpoints still accept tokens without reading that status. Cancellation must cover all components capable of advancing the transaction:

| Component | Behavior after cancellation |
| --- | --- |
| Request's OTP or verification link | Must not elevate evidence state or grant new privileges |
| Password reset token | Must not change the password |
| Temporary grant to re-register MFA or passkey | Must not add, remove, or replace authentication methods |
| Recovery-dedicated restricted session | No longer has authority to continue the cancelled transaction |
| Pending code-dispatch tasks | Attempt to abort dispatch; if the message is still delivered, secrets in it grant no privileges |
| Callbacks from verification providers | Must not move a cancelled request back to active state |
| Related support cases | Reflect that the request is cancelled; do not continue approving with stale status data |

Individual challenges can be marked revoked, or parent state plus version can be used to invalidate child grants. What is mandatory is that every privilege-consumption path enforces the same invariant. An unexpired, validly signed self-contained token must still be rejected if the parent transaction is cancelled; signature verification alone does not provide immediate revocation.

If an account has multiple requests, cancelling targets only the specified request by default. A separate feature such as cancelling all requests needs an explicit permission scope and policy regarding concurrently created requests. Never silently expand the blast radius of a single cancellation token to the entire account.

## 7. Atomic transactions: handling concurrent cancellation and completion

Suppose two HTTP requests arrive almost simultaneously:

```text
Flow A: cancel transaction r-418
Flow B: use r-418's token to register a new passkey
```

If A merely flips status while B already read the active status earlier and proceeds to write the passkey, the system could both report cancellation succeeded and allow completion. This is a check-then-use race bug on mutated data.

A serialized decision point is needed for every operation terminating a transaction. Record locking, conditional updates with version numbers, or an equivalent mechanism suited to the data store can be used.

The following pseudocode assumes request status, child grants, and credential changes coordinate within the same storage transaction scope:

```text
cancel(requestId, cancellationAuthority):
    begin transaction
    request = lockRecoveryRequest(requestId)
    verifyAuthorityForThisRequest(cancellationAuthority, request)

    if request.state == CANCELLED:
        commit
        return ALREADY_CANCELLED

    if request.state in [COMPLETED, EXPIRED]:
        commit
        return NO_CANCELLATION_APPLIED

    if request.expiresAt <= trustedServerTime():
        markExpired(request)
        commit
        return NO_CANCELLATION_APPLIED

    request.state = CANCELLED
    request.version = request.version + 1
    request.cancelledAt = trustedServerTime()
    invalidateRecoveryGrants(request)
    recordCancellationAuthorityUse(cancellationAuthority, request)
    appendAuditAndOutboxEvents(request)
    commit
    return CANCELLED
```

The authorization check must handle repeated calls properly: allow returning an idempotent outcome only when it can be confirmed the caller is using the exact authority applied to that transaction. Do not accept a token already used for another transaction or revoked for a different reason.

The completion path must also lock or conditionally update the same record, verify current state, expiration, evidence, and execution authority, and coordinate grant consumption with credential mutation. Putting only the status update inside the transaction while leaving the password change outside can still leave a race window.

Outcomes must be clearly defined:

- If cancellation commits first, the completion path reads the cancelled state and rejects the credential change.
- If completion commits first, the cancellation command does not overwrite the outcome to cancelled and does not claim to have blocked an already-occurred change.
- If the storage transaction rolls back, the system does not report cancellation succeeded based on uncommitted changes.

When credentials live in an external service or separate data store, a local database lock does not by itself guarantee cross-system atomicity. A coordination protocol with version control or execution-grant blocking at the mutating store is needed, along with handling indeterminate outcomes and reconciliation. If awaiting validity confirmation, the UI must accurately depict the pending state; do not promise full cancellation merely because an event was written to a queue.

## 8. Queues, callbacks, and resend operations

Cancellation often happens while an email or SMS is in transit. The server cannot recall an email that already left the system, so two guarantees must be separated:

1. **Stop message emission while still under control:** background tasks re-check the transaction before generating or sending challenges, drop jobs belonging to cancelled requests, and never spawn new jobs from them.
2. **Grant no authority via late-arriving messages:** every use of a code or link verifies current transaction validity.

A race window still exists between the dispatch worker's final check and the message actually leaving the system. Therefore, the core guarantee is that late links cannot complete recovery; never promise that no email will ever appear after cancellation.

Cancellation events and notification jobs can be written via an outbox in the same transaction as status. Duplicate-processing consumers must be idempotent and prevent stale events from overwriting newer states. An outbox prevents losing events if a process stops, yet does not replace state checks at privilege-granting endpoints.

Identity verification callbacks, support approval outcomes, and responses from other devices can also arrive late. They must carry the transaction identifier and appropriate version data; handlers only update if the transaction remains in a permitted state. After cancellation, results may be logged for history per policy, yet must never recreate recovery privileges.

The resend button must not generate challenges for a cancelled request. If the user chooses to start over, the system creates a new request through the initiation flow with rate limits and risk evaluation. Calling the initiation API again with the old request's idempotency key must not silently resurrect a cancelled request; the UI needs to distinguish retrying an operation from a new initiation intent.

## 9. Responses, anti-enumeration, and anti-abuse

### Responses must match the caller's evidence

At public entry points, do not return information that lets someone knowing only an email determine whether an account exists, has an active request, or uses which MFA type. A message might be: “If the request exists and you have authority to act on it, its status will be updated per policy.” Inspect HTTP codes, bodies, and timing differences together rather than only making wording identical.

Within a context already authorized to manage the exact transaction, responses should be accurate enough for the user to know the outcome:

| Actual state | Illustrative wording |
| --- | --- |
| Cancellation took effect | This request has been cancelled. Its codes and links can no longer be used. |
| Already cancelled previously | This request was already cancelled earlier. |
| Expired | The request has expired and cannot continue. |
| Already completed | The request completed before cancellation. If you did not make this change, use the account protection workflow. |
| Outcome indeterminate due to connection error | Outcome could not be confirmed. Check status again or safely retry the operation. |

A retry after connection loss must have an idempotent effect. Idempotent means creating no additional changes per call; it does not mean every state is reported as a successful cancellation.

### Rate limits must not become a victim-lockout tool

Limit token-guessing attempts, queries, and cancellation requests along appropriate dimensions such as access source, transaction, and authenticated principal. Do not let outsiders sending invalid requests permanently lock the account owner's ability to cancel.

Cancellation also does not clear anti-abuse budgets consumed during initiation or code dispatch. If every cancellation reset quotas, an attacker could loop creating requests, sending emails, and cancelling to cause spam. Conversely, cancelling a request should not automatically lock sign-in or force the account owner through recovery again.

Outcome notifications can be sent via registered channels when appropriate, with controlled content and frequency. Never send to an arbitrary address added by the caller to the cancellation API, and never include active recovery tokens in notifications.

## 10. Running example: an MFA replacement request is cancelled

Lan loses her phone and creates request `r-418` to re-register MFA. The server issues restricted management authority to the initiating browser and sends a challenge via the registered recovery channel. An email dispatch task is waiting in the queue.

Later, Lan finds her phone:

1. Lan opens the request management page and chooses cancel. The server verifies authority scoped strictly to `r-418`.
2. The cancellation transaction locks state, confirms the request is still cancellable, transitions to `CANCELLED`, and invalidates associated recovery privileges.
3. The server commits before reporting that cancellation has taken effect.
4. The email task skips sending if still possible. If the email arrives anyway, the link in the email grants no authority to change MFA.
5. A late-arriving verification callback cannot move `r-418` back to verified or completed state.
6. Lan continues using her existing MFA factor. Cancellation neither deletes that factor nor automatically revokes all valid sign-in sessions.

If an attacker only knows `r-418`, the endpoint still denies cancellation authority. If Lan never created the request, reporting “this wasn't me” can generate an additional investigation signal and present account-protection guidance. That signal does not automatically grant the sender permission to change passwords, alter emails, or disable MFA.

If a new passkey or MFA was already added by an attacker before the cancel command won the race, the notification must reflect that the request completed. In that case an incident-response workflow is needed; slapping a cancelled label onto the record does not make the newly added credential vanish.

## 11. Logs and implementation verification scenarios

Cancellation events should log the transaction ID, internal account when permitted, acting principal type, granting evidence type, prior and new state, version, timestamp, and outcome. Do not log OTPs, bearer tokens, secret-bearing links, or unnecessary identity verification data. Log read access and retention periods must follow system policy.

Retaining event records helps distinguish user-initiated stops from malicious interference. Deleting history to represent cancellation destroys evidence needed for investigation, reconciliation, and handling late callbacks; cancellation is also not synonymous with a personal-data deletion request.

| Verification scenario | Invariant to preserve |
| --- | --- |
| Knowing only email or request ID | No authority to cancel or enumerate account details |
| Valid principal cancelling another account's or tenant's request | Rejected for out-of-scope access |
| Opening link via GET or email scanner | Does not automatically mutate state |
| Cancelling twice or retrying after connection loss | Creates no new effects; returns result matching current authority |
| Using cancellation token at password reset endpoint | Rejected due to wrong purpose |
| Using code or recovery session after cancellation | Cannot change password, MFA, or passkey |
| Cancellation running concurrently with completion | Only one terminal outcome takes effect; response matches committed order |
| Cancelling while queue is dispatching code | Late code grants no privileges |
| Callbacks and resend button run after cancellation | Do not reopen transaction or create new privileges from that transaction |
| Two requests for the same account | Cancelling one does not accidentally cancel the other |
| Creating, sending, cancelling, and re-initiating repeatedly | Does not reset rate limits to bypass anti-abuse |
| Storage error or lost connection to external service | Do not report full cancellation when outcome is unconfirmed |

A proper cancellation flow must be enforced where recovery privileges are decided. The UI can only confirm safely when server-side state, child grants, concurrency handling, and late-arriving tasks all respect the termination decision of that exact transaction.