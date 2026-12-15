# Step-Up Challenge Timeout

## 1. Timeout Determines When a Response Is Still Accepted

In the **Step Up Verification** chapter of the account recovery module, a challenge is a specific verification request issued by the backend for the user to prove control over an authenticator or supply appropriate evidence. A challenge may require entering a code sent to a registered channel, authenticating with a still-usable passkey, or completing a step in a recovery option.

**Challenge timeout** is the time limit within which the backend allows that challenge to be completed. After this limit, responses must be rejected even if the code or signature is still mathematically valid.

For example, Lan loses her TOTP phone but still has a backup security key. The application issues a challenge for the backup key at 09:00, expiring at 09:03. Lan opens the prompt and gets distracted by something else. At 09:08, the browser finally submits the assertion. A valid signature is not enough to turn an expired challenge into an active challenge.

Timeout design aims to limit the exploitation window of an exposed challenge, reduce reuse of stale responses, and force authorization decisions to rest on still-relevant evidence. Timeout must accompany checks for the right account, right transaction, right operation, and single-use enforcement; a short lifetime does not replace those checks.

After this lesson, learners can design lifetimes at each layer, handle resends and late responses, define the acceptance timestamp on the backend, and maintain restricted permissions while recovery remains incomplete.

## 2. Separating Types of Lifetimes

Do not use a single shared timeout variable for everything in the recovery flow.

| Lifetime Type | Bounded Object | When Expired |
| --- | --- | --- |
| Challenge lifetime | A single issued verification request | Accept no further responses for that challenge |
| Code validity window | Out-of-band code, TOTP time-step, or specific token | Accept no code outside that mechanism's conditions |
| Evidence freshness | Window during which a verified result may be used | Must re-verify if an operation requires fresher evidence |
| Step-up grant lifetime | Short-lived permission for an operation post-verification | Do not execute the operation using that grant |
| Recovery session lifetime | Access rights of the active restricted session | Must recover the session via a designed mechanism |
| Recovery transaction lifetime | Entire processing record of one request | Close the request or move to a controlled continuation process |
| Resend cooldown | Frequency of issuing or sending challenges | Governs only when a resend may be requested |
| Protection waiting period | Delay before a sensitive change | Still requires satisfying evidence and authorization conditions |

A session can expire before the transaction; an existing transaction does not permit any arbitrary browser to reconnect automatically. Continuation requires a mechanism proving access to the transaction.

A result already accepted by the backend on time can be used after the original challenge expires if evidence freshness and the grant still satisfy policy. Conversely, keeping a browser tab open does not extend the validity of an incomplete challenge.

OWASP requires enforcing session expiration on the server side; client-side timers cannot govern security validity. See [OWASP: Session Expiration](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#session-expiration).

## 3. Defining Timestamps Before Picking Numbers

A timeout policy must answer at least four questions:

1. When does the clock start ticking?
2. What conditions form the effective deadline?
3. What moment counts as accepting the response?
4. After acceptance, until when and for what may the evidence be used?

### 3.1. Starting Point

In this lesson's model, a challenge becomes active when the backend successfully persists the issuance record. Never use the moment the user views the UI, the moment an SMS is opened, or a client-reported timestamp as the starting point.

If a challenge sits in an SMS sending queue, queue time still consumes the granted lifetime. A delivery receipt does not shift expiresAt forward. If too little lifetime remains, the system may skip sending the old code and prompt the user to create a new challenge within existing limits.

A system may choose to create the challenge later, closer to actual sending, but must define pre-issuance state clearly and compute lifetime from a backend-controllable anchor. Never accidentally create an infinitely valid code merely because a delivery notification has not arrived.

### 3.2. Effective Deadline

For an incomplete challenge, the effective deadline can be computed as:

~~~text
effectiveDeadline = min(
    challenge.expiresAt,
    recoveryTransaction.expiresAt,
    mandatoryMethodDeadline
)

valid = decisionTime < effectiveDeadline
expired = decisionTime >= effectiveDeadline
~~~

If a method has no separate deadline, omit that term. Whether the recovery session remains permitted is checked simultaneously, including any idle timeout.

Precision must be consistent: if the backend compares down to milliseconds, storage layers and APIs must not silently round in ways that grant extra time. Exact equality with the deadline must have a deterministic outcome; this lesson chooses rejection at equality.

### 3.3. Acceptance Timestamp

This lesson's model chooses **the moment of atomically updating the challenge from ISSUED to CONSUMED after verifying the response** as the acceptance timestamp. At that point, the backend re-checks the lifetime and active bindings.

The following moments are insufficient substitutes:

- User clicks the button before the deadline.
- Browser records a timestamp before the deadline.
- API gateway receives the request before the deadline.
- A worker begins checking the signature before the deadline.
- A request already read ISSUED state before waiting for a data lock.

For example, the API receives a request at 09:02:59, but finishes verification and can consume the challenge (which expired at 09:03:00) only at 09:03:02. Under this policy, the outcome is expired.

This is an illustrative policy choice to establish a clear boundary. If a product uses a different acceptance-time rule, that rule must be specified and bounded for subsequent processing; never trust client timestamps alone.

### 3.4. Acceptance Timestamp vs. Commit Timestamp

A transaction may consume the challenge right before the deadline and commit immediately afterward. By the definition above, the time condition is evaluated at the atomic state transition, and takes effect only if the transaction commits successfully.

Do not describe that rule as "every commit occurs before the deadline." If subsequent sensitive operations must be constrained, verify the grant and operation conditions at the subsequent step. Transactions must also be short and bounded in processing time to avoid holding an uncommitted decision open too long.

## 4. Choosing Lifetimes by Verification Mechanism

The numbers in the table below are **hypothetical configurations for illustration**, not defaults or universal recommendations for every product.

| Component in Hypothetical App | Illustrative Value | Interpretation |
| --- | --- | --- |
| Passkey challenge | 3 minutes | Backend accepts no assertion after the deadline |
| Out-of-band code challenge | 5 minutes | Must satisfy both method limits and applicable policy |
| Grant to replace an authenticator | 2 minutes | Used solely for the approved operation |
| Freshness of evidence used for grant | 5 minutes | Measured from actual verification timestamp |
| Self-service recovery transaction | 30 minutes | Resending does not automatically restart this window |
| Resend cooldown | 30 seconds | Does not make the current code live longer |

Choices must reflect operation impact, delivery channel traits, real user interaction time, accessibility needs, and applicable technical standards. Never pick long lifetimes merely to mask abnormal provider latency.

### 4.1. Out-of-Band Authentication Codes

For out-of-band authentication within the scope of NIST SP 800-63B-4, authentication must complete within ten minutes; a secret may be accepted only once. Generating a new secret must not reset the failed authentication counter. See [NIST: Out-of-Band Devices](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#ooba).

Ten minutes here is the ceiling for the stated mechanism, not a reason for every challenge to live ten minutes. Policy may pick shorter lifetimes and still needs code-guessing limits.

### 4.2. TOTP

TOTP has a verification window based on the authenticator's time-step. The lifetime of the step-up transaction is a separate layer. In this lesson's model, the backend accepts only when **both the code window and the step-up challenge are valid**.

Do not widen the TOTP window to several minutes just because the recovery flow gives the user several minutes to act. If the user misses entering the current code in time, they use the appropriate code at the next interval while the challenge remains valid; the backend still enforces the method's replay-protection rules.

### 4.3. Passkeys and WebAuthn

WebAuthn's timeout property is a wait hint for the client and can be adjusted by the client. It does not replace the backend deadline. The Relying Party must verify that the challenge in the response matches the issued challenge. See [W3C WebAuthn Level 3: Request Options](https://www.w3.org/TR/webauthn-3/#dictionary-assertion-options) and [Cryptographic Challenges](https://www.w3.org/TR/webauthn-3/#sctn-cryptographic-challenges).

Therefore, an open authentication prompt does not mean the backend challenge is still alive. A prompt cancellation or timeout error also does not prove the backend transitioned the challenge to EXPIRED; the client must fetch status or recreate per permitted flow.

### 4.4. Recovery Codes and Email Links

Do not lump every code sent over email or SMS into one "step-up OTP" bucket. NIST specifies separately for issued recovery codes: maximum ten minutes if sent by SMS or voice and maximum twenty-four hours if sent to email, within the scope of the corresponding section. See [NIST: Issued Recovery Codes](https://pages.nist.gov/800-63-4/sp800-63b/events/#issued-recovery-codes).

That is a maximum bound for the described code type, not a lifetime every email link should use. Previously saved recovery codes also do not automatically have a multi-minute lifetime like a freshly issued challenge. When a user presents such a code in a step-up transaction, the transaction and issued grants still have their own lifetimes.

OWASP requires password reset tokens to have an appropriate lifetime and single-use enforcement. See [OWASP: Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

An unexpired link does not mean the user is allowed to change every security factor: recovery policy must still decide whether that evidence suffices for the requested operation.

## 5. Challenge Lifecycle: Expiration Independent of Cleanup Jobs

A simple state model:

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED: Backend issues
    ISSUED --> ISSUED: Wrong response, attempt budget remains
    ISSUED --> CONSUMED: Valid response accepted on time
    ISSUED --> EXPIRED: Deadline reached
    ISSUED --> SUPERSEDED: Replaced by new challenge
    ISSUED --> CANCELLED: Cancelled by user or policy
    ISSUED --> ATTEMPT_LIMIT_REACHED: Attempt budget exhausted
    CONSUMED --> [*]
    EXPIRED --> [*]
    SUPERSEDED --> [*]
    CANCELLED --> [*]
    ATTEMPT_LIMIT_REACHED --> [*]
~~~

Terminal states must not transition back to ISSUED. If retrying is needed, create a new challenge per policy.

The backend must derive expiration from the deadline directly on the verification path. A record still marked ISSUED in the database past its deadline is **already invalid**, even if a background job has not yet updated its label to EXPIRED.

Similarly, cache TTLs or record deletion schedules serve storage management only. Never let deletion job delays become extra acceptance time.

### 5.1. Minimal Data

Example backend record:

~~~json
{
  "challengeId": "ch-204",
  "tenantId": "tenant-a",
  "accountId": "account-42",
  "recoveryTransactionId": "rec-18",
  "recoverySessionBinding": "binding-7",
  "purpose": "AUTHORIZE_MFA_REPLACEMENT",
  "method": "EXISTING_PASSKEY",
  "generation": 2,
  "state": "ISSUED",
  "issuedAt": "2026-11-23T02:00:00Z",
  "expiresAt": "2026-11-23T02:03:00Z",
  "consumedAt": null,
  "policyVersion": "timeout-v1",
  "accountSecurityVersion": 12
}
~~~

The record needs additional method-specific data, such as a WebAuthn nonce or a secret verifier. Never store short OTPs using a fast hash and assume offline guessing is prevented; storage choices must account for low entropy and data exposure models. Never log plaintext secrets or authentication responses.

generation helps identify which challenge is active in a resend flow. When creating a new challenge with a new nonce, verification results based on an old generation cannot automatically transfer to the new generation.

accountSecurityVersion is one way to represent relevant security state. If a change renders the challenge untrustworthy, policy can invalidate it even before its deadline.

### 5.2. Absolute Expiration and Attempt Limits

In this model, expiresAt is fixed at issuance. Wrong entries, page reloads, and status API calls do not push the deadline later.

Attempt limits are an independent condition:

~~~text
acceptable =
    state == ISSUED
    AND right_scope
    AND right_generation
    AND verified_response
    AND attempt_budget_remains
    AND decisionTime < effectiveDeadline
    AND account_and_recovery_state_still_permit
~~~

Setting a short timeout without attempt limits still permits rapid bulk guessing within a short window. Setting attempt limits per challenge while allowing unlimited challenge creation shifts the attack to the issuance step.

## 6. Resend and New Challenge Creation Must Have Clear Rules

"Resend" can carry two different meanings.

| Handling | What Happens? | Expiration Rule |
| --- | --- | --- |
| Resend same challenge, same secret | Only a new message delivery attempt occurs | Preserves original deadline and attempt budget |
| Issue new challenge | Creates new nonce or secret, with new generation | New deadline bounded by transaction and issuance policy |
| Switch verification method | Creates challenge for another policy-accepted method | Never auto-downgrades evidence requirement; preserves aggregate limits |

This lesson chooses the policy **at most one active challenge per verification scope**. When issuing a replacement challenge, the prior challenge is marked SUPERSEDED in the same transaction as creating the new challenge.

Scope here includes account, recovery transaction, and purpose. If an application intentionally allows multiple concurrent challenges, it needs a dedicated acceptance model while still preventing unintended repeated grant issuance.

### 6.1. Do Not Reset All Clocks

Suppose the transaction expires at 09:30. The user requests a new challenge at 09:29 and the normal lifetime is five minutes. The effective deadline of the new challenge must not exceed 09:30.

If the remaining time is insufficient for reasonable action, the system may guide restarting or continuing the transaction through a designed mechanism. Never automatically add thirty minutes just because a code was sent.

Failed-attempt counters per account or authenticator, issuance limits, resend cooldowns, and transaction budgets must be managed beyond the lifecycle of a single challenge. Creating a new challenge does not mean the user receives an unlimited attempt budget again.

### 6.2. SMS or Email Arriving Out of Order

Challenge A is issued first and challenge B is issued second, yet message A arrives later. The backend still relies on state and generation, not display order in the inbox.

The UI should explain that requesting a new code may invalidate the previous code. Messages can include an issuance timestamp or a non-secret request label so users can easily distinguish them.

With short codes, merely marking A as SUPERSEDED does not guarantee the old code cannot coincidentally match B. Designs can avoid reusing values across recent relevant challenges and check codes only against the active challenge. Never try an entered code against every old challenge to "find whichever one is still right."

### 6.3. Resending Must Not Become a Way to Hijack Transactions

Permission to request a resend must be bound to the recovery session or a verified continuation mechanism. Outsiders who merely know accountId must not replace the challenge of a transaction already tied to an active verifying subject.

At public recovery intake, generic responses and send rate limits can help avoid account enumeration. Do not use those public requests to automatically cancel active challenges of the legitimate user.

## 7. Backend Must Check Expiration Only When It Can Truly Decide

The snippet below is Java-style pseudocode illustrating the processing contract. It is not a complete application and does not replace method-specific verifiers.

~~~java
public VerificationResult verify(
        RecoveryPrincipal principal,
        VerifyChallengeCommand command) {

    // Shared store manages budget; do not use an in-JVM counter alone.
    attemptBudget.requireAndReserve(principal, command.challengeId());

    var snapshot = challenges.requireBoundSnapshot(
            principal, command.challengeId());

    // Cryptographic verification outside lock-holding transaction.
    var checkedProof = verifier.verify(snapshot, command.response());

    return transaction.required(() -> {
        // Consistent locking order across verify, resend, and cancel.
        var flow = recoveries.lock(principal.recoveryTransactionId());
        var challenge = challenges.lock(snapshot.id());

        requirePrincipalStillActive(principal);
        requireSameAccountTenantSessionAndPurpose(principal, flow, challenge);
        requireFlowOpen(flow);
        requireUnchangedChallengeIdentity(snapshot, challenge);
        requireState(challenge, State.ISSUED);

        requireAttemptBudgetStillUsable(principal, challenge);
        requireSecurityAndPolicyStillApplicable(flow, challenge);

        var deadline = earliest(
                challenge.expiresAt(),
                flow.expiresAt(),
                methodDeadline(challenge, checkedProof));

        // Current time from the decision clock source,
        // read right at state transition, after acquiring locks.
        var decisionTime = decisionClock.instant();

        if (!decisionTime.isBefore(deadline)) {
            challenge.markExpired();
            return VerificationResult.expired();
        }

        if (!checkedProof.validFor(challenge, decisionTime)) {
            attemptBudget.recordFailure(principal, challenge);
            return VerificationResult.invalid();
        }

        challenge.consume(decisionTime);

        var evidence = evidenceStore.appendAccepted(
                principal, challenge, checkedProof, decisionTime);

        // Not yet permission to replace authenticator or a full login session.
        return VerificationResult.accepted(evidence.id());
    });
}
~~~

Important contracts in the example:

- requireUnchangedChallengeIdentity checks both nonce or generation and immutable data used by the verifier; not merely comparing challengeId.
- checkedProof is created by a trusted verifier, not a boolean sent by the client. The result must match the current challenge and protocol requirements. For TOTP, methodDeadline or validFor must evaluate the code window at decisionTime, not only at verification start. earliest omits components not applicable to the method.
- decisionClock represents the time source used for serialized decisions. If using database time, understand whether the time function returns current wall time or a fixed timestamp from transaction start.
- The interval from decisionTime to consume must be short, with no network calls or slow work. With conditional updates, state and deadline can be evaluated right inside the atomic update.
- Calling markExpired and returning normally lets the transaction persist the expired state. If throwing an exception triggers rollback, the EXPIRED label may not persist; nevertheless, deadline checks must still ensure subsequent rejection.
- The invalid-code branch updates budgets that must persist past commit. Avoid accidentally rolling back the failed-attempt counter when mapping the result to an HTTP error.
- Return ACCEPTED only after commit succeeds. Rollback must not leave valid evidence behind in another store.

requirePrincipalStillActive includes checking recovery session validity and appropriate limits. If idle timeout is extended by polling, determine whether polling reflects genuine user activity; do not let a background tab keep a sensitive session alive forever.

The pseudocode creates evidence, without directly granting all permissions. A separate policy must evaluate the evidence combination to grant the exact operation. Timely evidence that still falls short of recovery requirements must not be used to replace MFA or add a new passkey.

## 8. Concurrency, Queues, and Clock Skew

### 8.1. Two Valid Responses Arrive Together

Two requests may both pass cryptographic verification. Only one request may transition the challenge from ISSUED to CONSUMED. The other request must not create extra independent evidence or a new grant.

A mutex inside one JVM does not protect other instances. Use row-locking transactions or compare-and-set in a shared datastore, with update conditions covering both state and expiration.

If retrying due to a lost network response, the system may return the committed result reference to the right subject for the same idempotent request. This is re-reading the result, not re-accepting the challenge and not refreshing verifiedAt.

### 8.2. Resend Racing with Verify

Verify and resend must use the same serialization rules:

- Verify accepted first: challenge is already consumed; resend handles per completed state.
- Resend supersedes first: response for the old generation is rejected.
- Transaction cancelled first: neither verify nor resend may grant new authority.

Never let a request read challenge A, finish verification, and then consume challenge B simply because B shares the same purpose.

### 8.3. Time Across Nodes

If an issuing node runs ahead of the decision clock or a verifying node runs behind, actual lifetimes can skew. Designs must pick an explicit time source, synchronize relevant systems, and monitor drift.

In a centralized model, the decision store uses one shared time source for issuance and consumption. If issuing across multiple nodes, manage bounded skew rather than silently adding "buffer" time at every layer.

Monotonic clocks suit measuring latency within one process; those values cannot be transferred as-is to another process as absolute deadlines. Stored deadlines must be represented uniformly, such as UTC, independent of display timezones.

If severe clock skew is detected, the system needs a way to halt or restrict new permission issuance per incident policy. Do not keep accepting old challenges merely because the time synchronization service is failing.

### 8.4. Slow Workers Must Not Pre-Hold Acceptance Authority

If requests must queue before verification, queue wait time still counts. A queue "received" timestamp does not guarantee the response was verified while valid.

When backlog grows, reject early requests that clearly lack remaining processing time, shed load, or scale processing capacity. Never alter expiresAt of already issued challenges to cope with backlog.

## 9. UI Countdown Assists the User; Backend Decides Validity

A challenge issuance API can return:

~~~json
{
  "challengeId": "ch-204",
  "generation": 2,
  "serverTime": "2026-11-23T02:00:05Z",
  "expiresAt": "2026-11-23T02:03:00Z",
  "resendAvailableAt": "2026-11-23T02:00:30Z",
  "state": "ISSUED"
}
~~~

The client uses this information to display remaining time and when a resend may be requested. If the device clock is skewed, estimate offset using serverTime and run an elapsed timer while the page is active. This calculation supports display only; the backend still checks using its own clock.

When a tab wakes from sleep, recovers from network loss, or returns from long backgrounding, fetch fresh status. Stop trusting a setInterval that the browser paused.

Clear phrasing:

> Verification request has about 2 minutes remaining. If it expires, you can create a new request. Creating a new request may invalidate the previous code.

Screen readers do not need every single second announced. Announce at meaningful milestones, support convenient typing and pasting of codes, keep instructions clear, and support alternative methods when policy allows.

Accessibility needs should be considered when designing lifetimes and restart flows. When more time is needed, one option is issuing a new challenge with a new nonce within existing limits. Never let the client extend an old nonce via a "more time" button uncontrolled by the backend.

### 9.1. Business Error Codes

For a recovery session with verified access, the backend can distinguish:

| Outcome | Meaning | UI Action |
| --- | --- | --- |
| CHALLENGE_EXPIRED | Deadline reached | Guide creating a new challenge if still allowed |
| CHALLENGE_SUPERSEDED | Replaced by another challenge | Sync to the active request |
| CHALLENGE_ALREADY_CONSUMED | Already completed | Fetch stored result if right subject |
| INVALID_RESPONSE | Incorrect response | Allow retry if budget remains |
| ATTEMPT_LIMIT_REACHED | No further attempts allowed per policy | Display appropriate next guidance |
| RECOVERY_SESSION_EXPIRED | Restricted session no longer valid | Perform continuation mechanism or start over |
| RECOVERY_TRANSACTION_EXPIRED | Request record closed due to time limit | Start a new transaction or follow designed support branch |

On public endpoints without verified access, do not disclose which accounts have active challenges or are throttled. Error detail depends on what the context is permitted to know; not everyone submitting a challengeId may inspect internal state.

If the client counts down to 0 while the server just accepted the response, the UI must show the server-confirmed outcome. If the server rejects even though the screen showed one second left, guide the user to recreate rather than telling them they entered the wrong password or their account was hijacked.

## 10. Timeout Must Keep Recovery in a Safe State

Challenge expiration means only that no further responses are accepted for that challenge. It does not by itself prove fraud and does not automatically authorize other changes.

In an account recovery flow:

- Never remove old MFA merely because the user opened the MFA-change form and let it time out.
- Never bind a new passkey if the operation grant expired before use.
- Never issue a full login session from a recovery session when an authorization decision is missing.
- Never change recovery email or phone number as a way to "help the user get past a timeout."
- Never permanently lock an entire account solely because one challenge expired.
- Never automatically resurrect an old grant when creating a new challenge.

When preparing a replacement authenticator, temporary data such as a TOTP secret needs its own lifecycle and access controls. When a transaction is cancelled or closed, unlinked data must be invalidated and purged per retention policy. Slow cleanup jobs must never allow temporary data to become an active authenticator.

When the system loses connectivity to the decision store, do not rely on stale cached state to grant new permissions. The UI can report inability to verify and allow retrying; retries must still obey deadlines and avoid consuming unintended extra authority.

If a response was accepted and committed but the HTTP response was lost, recover transaction state via a valid session. Do not ask the backend to accept the challenge a second time to fix a UX glitch.

## 11. Evidence and Grants After Challenge Completion

Suppose a passkey challenge expires at 09:03:00 and the backend accepted the response at 09:02:50. Hypothetical policy allows using evidence for five minutes and an MFA-replacement grant for two minutes.

Grant expiration can be computed as:

~~~text
evidenceFreshUntil = verifiedAt + evidenceFreshness

grantExpiresAt = min(
    grantIssuedAt + grantLifetime,
    evidenceFreshUntil,
    recoveryTransaction.expiresAt,
    other_mandatory_deadlines
)
~~~

If the grant is issued at 09:02:55 and no shorter limit applies, the grant expires at 09:04:55. The challenge expiring at 09:03:00 does not invalidate a result already accepted earlier; the grant is governed by its own conditions and deadlines.

Conversely, if the user only holds an assertion not yet accepted by the backend at 09:03:00, a two-minute grant lifetime cannot be used to justify accepting a late assertion.

| Timestamp | Event | Result Under Hypothetical Policy |
| --- | --- | --- |
| 09:00:00 | Issue challenge, expires 09:03:00 | No accepted evidence yet |
| 09:02:50 | Backend verifies and consumes challenge | Records evidence with actual verifiedAt |
| 09:02:55 | Policy issues grant, expires 09:04:55 | Authorizes only the exact approved operation |
| 09:03:10 | Resubmit assertion of consumed challenge | Creates no new evidence |
| 09:04:54 | Use grant, other conditions still pass | Operation may be accepted within defined boundaries |
| 09:04:55 | Attempt to use grant right at deadline | Rejected as expired |

An unexpired grant is still insufficient if the account was just flagged for compromise, the source authenticator was revoked, or recovery state changed. The deadline is one necessary condition within a complete authorization decision.

Never use access token refreshes to alter verifiedAt. Never use polling to repeatedly mint fresh grants from stale evidence. Creating a new uncompleted challenge also does not refresh earlier evidence.

For saved recovery codes, distinguish "code consumed" state from the evidence the backend created from that consumption. Recreating a challenge does not return a used code to unused. If that evidence may be reused within the same transaction, that permission needs explicit scope and expiration.

## 12. Operational Observability to Tune the Right Bottleneck

Good timeouts cannot be picked with a single number for all users. Observe timing at each stage, broken down by verification method and recovery flow type.

| Metric | Issue It Can Reveal |
| --- | --- |
| Time from issuance to provider dispatch | Backlog or slow delivery workers |
| Time from issuance to user response | Whether the interaction window is suitable |
| Verification duration and lock wait time | Backend turning valid responses into expired ones |
| EXPIRED rate by method | Specific channel is slow or UX is hard to complete |
| SUPERSEDED and resend rates | Out-of-order codes or users struggling to distinguish them |
| Attempts and challenges per transaction | Signs of code guessing or budget resetting |
| Clock skew between components | Deadlines may not be enforced consistently |
| ACCEPTED but client missed result | Dropped responses or poorly handled retries |

Store issuedAt, expiresAt, decisionTime, and reason codes to explain a decision. Logs use appropriate internal references to correlate events, omitting OTPs, session-continuation tokens, recovery codes, raw assertions, or TOTP secrets.

If most timeouts stem from message delivery queues, improving queues and providers may fit better than extending code lifetimes. If users struggle due to cross-device steps, improving guidance and restartability can reduce errors.

When changing timeout policies, store policyVersion and the issued deadline on records. Never extend all existing challenges by changing a global config variable. If early invalidation is needed due to an incident, use an explicit, traceable cancellation or revocation decision.

## 13. Boundaries to Understand Clearly

| Scenario | Handling in the Lesson Model |
| --- | --- |
| Response verified exactly at deadline | Reject per rule decisionTime < deadline |
| Request reached gateway before deadline but waited until after | Do not accept based solely on gateway arrival time |
| Datastore has not purged expired record yet | Still reject via deadline check |
| Browser clock was altered | Does not alter backend decision |
| Challenge unexpired but recovery transaction expired | Reject because effective deadline has arrived |
| New challenge created after many wrong attempts | Retain overall budgets and limits per policy |
| Two valid requests simultaneously | One consumption; never create two authorizations |
| Old challenge superseded during verification | Old result cannot apply to the new generation |
| Challenge completed before deadline arrives | Evidence and grant continue under their own conditions |
| Response of successful attempt lost | Re-read committed result within exact scope |
| Device or channel reported lost before using grant | Check current state, not just expiration |
| User cannot complete remaining challenge | Choose an eligible recovery branch; never drop factors automatically |

Timeouts are effective when the system can state clearly **which challenge**, **for which transaction**, **when it was accepted**, and **which permissions remain valid afterward**. In account recovery, this clarity lets users restart safely without turning late responses, resends, or session glitches into an account takeover vector.
