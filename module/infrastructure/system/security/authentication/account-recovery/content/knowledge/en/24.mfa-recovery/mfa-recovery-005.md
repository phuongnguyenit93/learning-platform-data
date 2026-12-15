# MFA bypass duration: Time-bounding Temporary MFA Recovery Authority

## 1. Objectives and Scope

In the **MFA Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson explains how to design **the duration for bypassing normal MFA requirements during a controlled recovery flow**. The focus is on reducing account takeover risk when a user loses an MFA app, passkey, or authentication device, while providing adequate opportunity to enroll a replacement authenticator.

A loose design often takes the form: "disable MFA for ten minutes, then turn it back on". That statement fails to answer when the ten minutes start, what the user may do during that window, whether a session outlives it, and what happens if a request starts before yet executes a change after the deadline.

In this lesson, a **bypass grant** is temporary recovery authority issued by the server after recovery evidence meets policy. It is bound to one account, one request, and a narrow set of operations. The preferred implementation preserves the account's normal MFA policy while opening a separately authorized path to enroll a replacement authenticator.

Objectives after this lesson:

- Distinguish code validity, evidence freshness, bypass duration, session timeouts, and post-recovery restriction periods.
- Choose durations based on operation scope, risk, and realistic time to complete enrollment.
- Enforce absolute deadlines, idle timeouts, usage counts, and early revocation.
- Ensure refreshes, retries, caches, and tokens at other services do not extend authority.
- Design expiration, completion, and cancellation states without leaving an account with indefinitely lowered MFA requirements.

Specific durations in this lesson are **illustrative design assumptions**, not universal MFA bypass durations mandated by NIST, OWASP, or the JWT protocol for all systems.

## 2. Define Temporary Authority Before Picking Minutes

### 2.1. Distinguishing Three Mechanisms Often Conflated as Bypass

| Mechanism | Actual Authority | Risk to Handle |
| --- | --- | --- |
| Authority to re-enroll MFA | Allows executing an approved enrollment flow | Used to bind an attacker's authenticator if recovery evidence is weak |
| Scoped recovery session | Allows accessing specific recovery screens and APIs | Mistakenly accepted as a normal sign-in session |
| MFA exemption at sign-in | Allows signing in without performing normal MFA | Can open broad access and spawn sessions/tokens outliving the exception |

This lesson primarily uses the first two mechanisms. If a product must support the third mechanism, the exception duration is only one condition; authority of every session created from that exception must still be controlled.

Do not share a single `mfa_bypassed = true` flag for all three cases. That flag cannot express purpose, account, end time, or the assurance level of the evidence used.

### 2.2. Narrow Scope Makes Duration Meaningful

An illustrative grant only permits:

- Viewing the status of the current recovery request.
- Starting and verifying enrollment of a policy-permitted replacement authenticator.
- Completing exactly one replacement transaction.
- Cancelling the request or ending the recovery session.

This grant does not permit changing the recovery email, creating API keys, editing administrative privileges, exporting data, or executing financial transactions. Those operations require separate authorization decisions.

A ten-minute grant with broad privileges can cause damage within the first few seconds. Shortening the duration does not fix over-privileged grants or flawed identity verification. Conversely, narrow scope does not make expiration unnecessary: a stolen MFA enrollment grant can still be used to seize control of an account.

### 2.3. Do Not Record an Assurance Level Higher Than Actual Evidence

Sessions created from recovery must store the verification source and actual assurance level. Do not mark `mfa_satisfied = true` or assign a high authentication level merely to get past middleware requiring MFA.

OWASP treats changing MFA authenticators as a sensitive action and recommends not relying solely on an open session. See [OWASP, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors). When all authenticators are lost, the system must apply a designed and approved fallback recovery process; a user's inability to perform old MFA does not automatically create bypass authority.

## 3. Clocks That Must Be Managed Separately

### 3.1. Timeout Distinction Table

| Timeout / Period | Question It Answers | Equivalent to Bypass Duration? |
| --- | --- | --- |
| Code/challenge expiration | May this code or challenge result still be submitted? | No; controls one specific piece of evidence |
| Evidence freshness | Is a prior verification result recent enough to issue authority or perform a sensitive step? | No; depends on each step's policy |
| Activation deadline | Can an issued yet unactivated grant still begin to be used? | No; also requires an end time after activation |
| Grant absolute deadline | When must recovery authority cease at the latest? | This is the hard ceiling for the authority |
| Idle timeout | How long after user abandonment must the recovery session stop? | May end earlier than the absolute ceiling |
| Access token lifetime | Is a specific token still accepted? | Must not let authority outlive the grant |
| Session lifetime | May the session continue at its current privilege level? | Depends on both authority source and session policy |
| Pre-grant waiting period | When may the user begin the recovery step? | Not time during which bypass is permitted |
| Post-recovery restriction window | How long do certain high-value actions remain restricted? | A post-recovery policy, does not extend bypass |

A support request may remain open for days while awaiting verification. That does not mean the requester holds recovery authority throughout all those days. Issue usable authority only after eligibility conditions are satisfied.

Similarly, a long-lived saved backup code set may remain valid under its own policy; successfully submitting one code does not mean bypass lasts as long as the code set's lifetime.

### 3.2. Absolute Timeout and Idle Timeout

An **absolute deadline** is an end point not pushed forward by page reloads or sending requests. An **idle timeout** may be updated upon valid activity, yet is always capped by the absolute deadline.

OWASP distinguishes these two timeout types and requires server-side enforcement. Client-side countdown timers only support UX. See [OWASP, Session Expiration](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#session-expiration).

In this lesson's model, meaningful activity such as submitting a valid enrollment request can refresh the idle timeout. Background pings, status polling, or keeping a tab open do not automatically renew it. This is an application policy choice that must be defined consistently to avoid both surprising users with premature expiration and letting a script keep a session alive indefinitely.

### 3.3. Normal Session Lifetimes Are Not Defaults for Bypass

NIST describes overall and idle session timeouts along with re-authentication conditions. Session limits depend on context and assurance level; one should not copy a session timeout number onto recovery authority. See [NIST SP 800-63B-4, Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

A token refresh only proves the client still holds the credential to refresh under the issued mechanism. It does not become a fresh identity verification to restart the bypass clock.

## 4. Setting Clear Start and End Points

### 4.1. Simple Policy: Measured from Issuance

For a grant used immediately after verification, one can set:

```text
issued_at       = timestamp when server issues the grant
not_before      = issued_at
absolute_end    = issued_at + allowed_duration

Temporally permitted when:
    not_before <= now < absolute_end
```

At exactly `absolute_end`, the grant is already expired. Do not use `now <= absolute_end` if policy defines a half-open interval as above.

Example: issued at 09:00 with a maximum of ten minutes means the end point is 09:10. Opening the page for the first time at 09:08 does not shift that end point to 09:18.

### 4.2. If Duration Is Measured from First Activation

Some products issue activation details before the user is ready to act. In that case, bound both wait time and total lifetime:

```text
activation_deadline = issued_at + maximum_wait_to_activate
total_deadline      = issued_at + maximum_total_lifetime

Upon first valid activation:
    absolute_end = min(
        activated_at + allowed_active_duration,
        total_deadline,
        approval_hard_deadline
    )
```

Activation must be a protected state transition, not an email open event or a crawler visiting a URL. Requiring mere link possession without necessary constraints can allow an unintended recipient to activate authority.

Do not overwrite `activated_at` on every recovery sign-in. First activation must be determined atomically; two concurrent requests must never produce two different end points.

### 4.3. Multiple Limits in Effect Simultaneously

For an active recovery session, the effective end point can be:

```text
effective_end = min(
    grant.absolute_end,
    recovery_session.absolute_end,
    recovery_session.idle_deadline,
    current_policy.hard_stop_at if present
)
```

This is only the time condition. Revocation status, locked account, invalidated evidence, or changed security version can still block authority before `effective_end`.

Evidence freshness is checked at the exact step required by policy. If evidence only needs to be fresh at grant issuance, do not treat it aging past freshness as revoking the grant. If policy requires evidence to still be fresh at completion, re-check it at that step. This distinction prevents two services from applying different deadlines to the same request.

## 5. Choosing Durations Based on Operation and Risk

### 5.1. Balancing Completion Time and Exposure Time

The duration must suffice for a legitimate user to finish the authorized task: preparing the new device, performing the ceremony, verifying the authenticator, and confirming completion. Measure slow networks, users relying on assistive technology, and multi-device flows.

However, do not issue a long grant merely because the user has not bought a new security key yet or support has not finished reviewing the case. The request can stay in a pending state without creating bypass authority, then a short action window can be issued when they are ready.

Risk affects whether authority should be granted at all. Insufficiently strong evidence, suspected account takeover, or anomalous recovery-channel changes may require extra checks or rejection. Do not use a trade-off like "weaker evidence gets a shorter bypass" as a security rule.

### 5.2. An Illustrative Policy

Suppose the product only allows recovery sessions to re-enroll MFA, with no business access:

| Component | Hypothetical Value | Meaning |
| --- | --- | --- |
| Grant absolute deadline | 10 minutes from issuance | Fixed ceiling for the enrollment window |
| Idle timeout | 3 minutes | Early termination upon abandonment |
| Challenge expiration | Max 2 minutes, also not exceeding grant ceiling | Challenge does not outlive parent authority |
| Recovery access token | Max 2 minutes, also not exceeding grant/session ceiling | Late-issued tokens add no extra time |
| Completion count | 1 | Success closes authority immediately |
| Automatic renewal | No | Refreshes and retries do not shift the absolute deadline |

These values only help illustrate formulas and edge cases. Before applying them, gather data on completion times, impact assessments, and consistent enforcement capabilities across services.

An admin account might not be permitted to use this grant type; policy may require stronger verification channels or a different workflow. One does not have to create a single duration row for every account group.

### 5.3. Measuring the Actual Authority Window

If the grant ends at 09:10 yet a session spawned from it can still access until 17:00, exposure time did not stop at ten minutes. Track until the final point when every privilege originating from the grant ceases or is replaced by a valid fresh authentication decision.

Persistent entitlements created during the short window must also be accounted for: refresh tokens, API keys, new authenticators, or new recovery channels. That is why grants must not arbitrarily permit creating those resources outside the approved purpose.

## 6. Grant Data Model and Lifecycle

### 6.1. Fields to Store

| Group | Illustrative Fields | Role |
| --- | --- | --- |
| Subject | `tenant_id`, `account_id`, `recovery_request_id` | Bind authority to the exact account and case |
| Authority identifier | `grant_id`, `token_digest` if using opaque token | Look up grant; avoid storing plaintext bearer token |
| Scope | `purpose`, `allowed_actions`, `audience` | Restrict operations and recipients |
| Issuance source | `proof_reference`, `approval_reference`, `issued_by` | Trace issuance basis |
| Timing | `issued_at`, `not_before`, `absolute_end`, `activated_at` if needed | Hold server-authoritative timestamps |
| State | `state`, `completed_at`, `revoked_at`, `reason_code` | Distinguish completion, revocation, and expiration |
| Consistency | `record_version`, `security_version`, `policy_version` | Detect changes between steps |
| Session binding | `recovery_session_ref` | Restrict authority to the issued session; not absolute theft protection |
| Anti-abuse | `attempt_count`, per-account/request issuance limits | Prevent brute force and chained grant creation |

Session data can store its own absolute and idle timeouts. Separating session data from the grant makes it clear what effect closing a grant has on sessions currently using it.

Example internal record with tokens and sensitive evidence data stripped:

```json
{
  "grant_id": "BG42",
  "account_ref": "U123",
  "recovery_request_ref": "RC42",
  "purpose": "MFA_REENROLLMENT",
  "allowed_actions": [
    "READ_OWN_RECOVERY_STATUS",
    "START_APPROVED_ENROLLMENT",
    "VERIFY_APPROVED_ENROLLMENT",
    "FINALIZE_ONCE",
    "CANCEL_OWN_RECOVERY"
  ],
  "audience": "recovery-service",
  "issued_at": "2026-11-23T02:00:00Z",
  "not_before": "2026-11-23T02:00:00Z",
  "absolute_end": "2026-11-23T02:10:00Z",
  "state": "ACTIVE",
  "security_version": 17,
  "policy_version": "recovery-duration-3",
  "recovery_session_ref": "RS42"
}
```

In the example, UTC 02:00 corresponds to 09:00 in Vietnam. Store timestamps in a unified time system; the UI can display the user's local timezone.

`purpose` and `allowed_actions` here are application vocabulary, not standard claims automatically understood by every library. Each API must explicitly map permitted actions and enforce them server-side.

### 6.2. State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING_PROOF
    PENDING_PROOF --> ACTIVE: Evidence meets policy, grant issued
    PENDING_PROOF --> REJECTED: Ineligible
    ACTIVE --> COMPLETED: Valid completion exactly once
    ACTIVE --> EXPIRED: Absolute or idle deadline reached
    ACTIVE --> REVOKED: Cancelled or security event
    COMPLETED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
    REJECTED --> [*]
```

This is a business state machine combining the case and grant. At the storage layer, a grant might not exist yet while the case is `PENDING_PROOF`. Do not create a usable grant upfront and hope a status field in another system blocks it.

Terminal states must not be reverted to `ACTIVE` merely by editing timestamps. If policy allows reissuance, that is a new decision with its own identifier, evidence, and audit.

### 6.3. Logical Expiration Differs from Database State Updates

A record may still read `state = ACTIVE` when the clock has passed `absolute_end` and the background job has not run yet. Authorization checkers must reject based on time, not wait for a job to flip the state to `EXPIRED`.

Similarly, a cache store's TTL primarily helps evict records on time or approximately on time. Do not treat "the key still exists" as a sufficient condition to permit an action. Records must contain an end deadline and be checked against authoritative time.

## 7. Enforcing Deadlines at Authoritative Decision Points

### 7.1. Allow Condition Consists of Multiple Components

A grant may only be used when all relevant conditions pass:

```text
allow =
    exact tenant, account, session, and request
    AND grant is active and unconsumed
    AND recovery request is not cancelled/closed
    AND not_before <= trusted_now < effective_end
    AND action is in allowed_actions
    AND evidence needed for this step is valid and sufficiently fresh
    AND current security state and policy still permit
```

Duration is a mandatory condition, not a replacement for the remaining conditions. An unexpired token also does not make a revoked grant valid.

### 7.2. Pseudocode for the Completion Step

The following example illustrates a local transaction boundary. It does not automatically provide atomic transactions with an external IdP:

```text
function finalizeEnrollment(session, grantId, enrollmentId, requestKey):
    verifyRequestProtectionAndSession(session)
    verifyEnrollmentProtocolResult(enrollmentId)

    begin transaction
        grant = loadGrantWithConcurrencyControl(grantId)
        account = loadAccountWithConcurrencyControl(grant.accountId)
        enrollment = loadPendingEnrollment(enrollmentId)
        recoverySession = loadRecoverySession(session.id)
        policy = loadPolicyForDecision(account)

        now = trustedTimeAtDecision()

        require grant.belongsTo(account, session, enrollment.recoveryRequestId)
        require enrollment.isVerifiedAndBoundTo(grant)
        require grant.state == ACTIVE
        require grant.allows(FINALIZE_ONCE)
        require recoveryRequestIsOpen(grant.recoveryRequestId)
        require securityContextStillValid(grant, account, policy)
        require proofRequirementsSatisfiedForThisStep(grant, now, policy)
        require grant.notBefore <= now
        require now < effectiveEnd(grant, recoverySession, policy)

        activateApprovedBinding(enrollment)
        markGrantCompleted(grant, requestKey)
        closeRecoverySession(recoverySession)
        applyRequiredCredentialAndSessionRevocations(account)
        advanceSecurityVersion(account)
        appendAuditAndOutboxEvents()
    commit transaction

    return completionStatusWithoutReopeningGrant()
```

Related rows and versions must be coordinated so another request cannot revoke the grant or change policy between check and mutation without being caught. Specifically, this can be locking, conditional updates, or equivalent concurrency control.

If protocol verification runs outside the transaction to avoid holding locks long, the result must be stored server-side, bound to the enrollment, and re-checked for state, purpose, expiration, and usage rights inside the transaction. Do not trust a `verified` flag sent by the client.

### 7.3. Explicitly Choosing the Timestamp Used for Expiration Checks

Suppose a request arrives at the API at 09:09:59 yet waits for a database lock until 09:10:02, while the grant expires at 09:10. If time is captured only in middleware at the start of the request, the operation could be wrongly allowed.

In this design, the authorization check timestamp is **when the sensitive decision is serialized alongside the state change**, after relevant waits. The time condition and authority consumption must be coordinated together. Do not grab a timestamp from the client or the start of the request and reuse it after a long wait.

Understand the semantics of the chosen time source. Some database systems provide a fixed timestamp from the start of the transaction; if used after a long lock wait, it might not reflect the decision point. Implementations must pick an appropriate time source and bound processing time.

A valid decision executed before the deadline may have its response reach the user after the deadline. Response arrival time does not invalidate an earlier decision. Conversely, merely receiving a request before the deadline does not reserve authority for sensitive work happening after the deadline.

### 7.4. Using Server Time Consistently

Store timestamps as unified instants, avoiding arithmetic on local time strings. Timezone changes, daylight saving transitions, or editing a phone's clock must not alter grant expiration.

Monotonic clocks are useful for measuring elapsed duration within one process, yet cannot replace durable timestamps across multiple machines and restarts. Distributed systems need reliable time sources, skew monitoring, and policies when time freshness cannot be guaranteed.

If clocks can jump backward significantly or a node drifts beyond tolerances, do not silently resurrect expired authority. Issuing or deciding recovery authority on that node can be halted and routed to an authoritative component. When the system cannot verify expiration conditions, sensitive steps must be denied rather than allowed by default.

## 8. Sessions, Tokens, and Other Services Must Not Exceed Parent Authority

### 8.1. Inheriting Time Ceilings

A child challenge or token must not have an authorization deadline exceeding the parent authority's boundary:

```text
child_end = min(
    now + configured_child_lifetime,
    parent_grant.absolute_end,
    recovery_session.absolute_end
)
```

Idle timeouts may shift upon valid activity; services still need to check the current deadline. Simply copying the absolute deadline into a token does not enforce idle timeouts or early revocation.

If a grant ends at 09:10, issuing a token at 09:09 with a two-minute configuration must not set the token's deadline to 09:11. The end point must be capped at 09:10, and the token can still be rejected earlier due to session/grant state.

### 8.2. JWTs Do Not Automatically Know a Grant Was Closed

RFC 7519 defines the meaning of `exp` and permits small leeway to account for clock skew. Leeway is not a business extension mechanism. See [RFC 7519, Section 4.1.4](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.4).

In designs with a hard stop for recovery, authoritative checkers must still evaluate `absolute_end` and grant state. Do not use a library's global leeway configuration to permit completion steps past that boundary.

A valid JWT signature only indicates the token passed the corresponding cryptographic check; issuer, audience, purpose, timing, and issuance conditions must still be verified. A business API must not accept a recovery token merely because it is signed with the same key as sign-in tokens.

Self-contained tokens verified completely offline do not immediately know a grant was cancelled or completed. If immediate termination is needed, acceptors must check authoritative state or use an equivalent revocation mechanism. Short token lifetimes alone only shrink the lag window; they do not reduce it to zero.

### 8.3. Caches and Revocation Latency

In OAuth, introspection is a mechanism for resource servers to query token status; RFC 7662 notes that caching results can create a window where revoked tokens are still accepted. See [RFC 7662, Security Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4).

If a service caches `allow` decisions, cache TTL must not exceed the grant/token deadline. For the enrollment completion step, reading current state from the authoritative source may be necessary rather than accepting a stale `allow` decision.

These are two distinct requirements:

- **Do not accept past absolute deadline:** requires evaluating time and end boundary at the decision point.
- **Do not accept past early revocation:** requires sufficiently fresh state or an appropriate synchronous invalidation mechanism.

Pub/sub or events help reduce latency, yet do not guarantee every consumer receives events on time. Define behavior when connections drop, caches fail, or the state source is unreachable.

### 8.4. Controlling Every Path Using Authority

```mermaid
flowchart LR
    G[Bounded recovery grant] --> S[Restricted recovery session]
    S --> E[MFA enrollment API]
    S --> T[Recovery token with distinct audience]
    T --> D[Permitted receiving service]
    E --> C[Re-check grant at completion step]
    D --> C
    C --> F[Complete once and close authority]
```

Checks apply beyond web screens. Mobile APIs, long-lived connections, and background jobs also need to preserve authority source information. A connection opened before the deadline must not keep sending sensitive commands indefinitely; each relevant message must be authorized under current policy.

## 9. Renewal, Reissuance, and Retries

### 9.1. Activity Does Not Recreate the Absolute Deadline

The following events must not reset `issued_at` or `absolute_end`:

- Reloading the page or switching tabs.
- Status polling, heartbeats, or read-only info API calls.
- Refreshing an access token or rotating a session ID.
- Resending the same request due to slow network.
- Issuing a new challenge after a wrong entry within allowed limits.

If a challenge must be reissued, the new challenge's deadline still cannot exceed the grant's deadline. Wrong entries must also be subject to attempt limits and anti-abuse policy, not just timeouts.

### 9.2. Reissuance Must Be a New Decision

If time runs out before a legitimate user completes, the application may allow starting over per policy. That workflow must specify which evidence must be re-verified, which evidence remains sufficiently fresh, and whether a new risk evaluation or approval is needed.

In the illustrative model, only one active grant exists for the same purpose and request. When issuing a replacement grant, close the prior grant and dependent sessions via a consistent procedure. Do not allow two authority windows to overlap unintentionally.

Rate limits must be tracked per account, case, and appropriate source; do not count solely by `grant_id`. If every expiration unconditionally spawns a new grant, the system turns multiple short windows into an unbounded exception.

### 9.3. Idempotency Does Not Mean Reissuing Authority

Two retry requests with the same idempotency key may receive the same business outcome, yet must not receive a new grant with a longer deadline. Idempotency results must bind to account, action, and appropriate payload to prevent misuse across users or transactions.

If the completion step succeeded and the response was lost, a retry after the deadline can return the completed status via a separately authorized status-check channel. It must not run enrollment a second time, restore an old bearer token, or reopen a closed grant.

"Single-use" also needs a clear definition. An enrollment session may need multiple HTTP requests; only the completion operation is consumed once. Do not consume the grant on the first page load and force the user to request a new bypass for every step.

## 10. Timeline Example

### 10.1. Assumptions

User U123 lost their phone containing a TOTP app. Workflow RC42 verified recovery evidence meeting policy. The server issues grant BG42 at 09:00 Vietnam time, with the illustrative limits from Section 5:

- Absolute end at 09:10.
- Session expires if no valid activity for three minutes.
- Only allows enrolling and completing one replacement authenticator.
- Child tokens/challenges do not exceed the grant's deadline.

Losing a phone does not make a password sufficient to issue BG42. Assuming evidence meets policy is an input precondition of the example, not a skippable step.

### 10.2. A Valid Activity Sequence

| Time | Event | Idle Deadline After Processing | Absolute Deadline |
| --- | --- | --- | --- |
| 09:00 | Grant and recovery session issued | 09:03 | 09:10 |
| 09:02 | Valid enrollment started | 09:05 | 09:10 |
| 09:04 | Valid enrollment step performed | 09:07 | 09:10 |
| 09:06 | Permitted verification step continued | 09:09 | 09:10 |
| 09:08 | Next valid activity | No later than 09:10 | 09:10 |

If a child token with a configured two-minute lifetime is issued at 09:08:30, its deadline is capped at 09:10, rather than 09:10:30. If the operation at 09:08 were merely background polling not counted as activity, the idle deadline would not shift per the table; the table assumes it is a policy-accepted activity.

### 10.3. Independent Outcomes of the Example

**Branch A — early completion:** at 09:09, the system re-checks all conditions, activates the new binding, and transitions BG42 to `COMPLETED` in a valid transaction. Bypass authority ends immediately upon completion, rather than persisting until 09:10. To access business features, the user must go through authentication and normal session issuance per post-recovery policy.

**Branch B — expiration:** the user has not completed by 09:10. A request at 09:10 is rejected even if the record has not yet been transitioned to `EXPIRED` by a background job. A cleanup job running at 09:12 does not create two extra minutes of authority.

**Branch C — request crossing the time boundary:** a request arrives at 09:09:59 yet waits on a resource until 09:10:02 before deciding changes. Completion is rejected because the time condition is checked at the authoritative decision point, not solely when receiving the request.

**Branch D — early abandonment:** in a different history, the user is only active until 09:04 and stops. The session ends at 09:07 due to inactivity. The 09:10 absolute boundary does not guarantee they can keep using authority until 09:10.

### 10.4. Completing Enrollment Is Not Normal Sign-In

Verifying a code from the new TOTP or a fresh WebAuthn output shows the operator controls that new authenticator. It does not prove the initial recovery workflow verified the right account owner; recovery authorization conditions must still hold at completion.

After valid enrollment, close the recovery session and require a fresh authentication decision meeting normal policy, with a new session ID when issuing the session. Post-recovery restrictions, if any, are still checked independently. Do not merely change `session.type` from `RECOVERY` to `NORMAL` and retain all old privileges.

## 11. Expiration, Cancellation, and Incomplete Work

### 11.1. Expiration Must Leave a Safe State

When bypass ends before enrollment completes:

- The grant can no longer be used to authorize operations.
- The recovery session and dependent tokens no longer carry recovery authority.
- Incomplete challenges or enrollment transactions cannot activate credentials later.
- Temporary data is handled per retention and cleanup policies suited to the authenticator type.
- The case may retain non-sensitive progress to guide the user to restart via a controlled step.

If a TOTP seed was generated yet enrollment did not complete, do not treat that seed as an active binding. After expiration, a new workflow must decide what data can be safely reused; by default, do not resume an invalidated cryptographic transaction just to save clicks.

Do not automatically restore an old credential revoked for suspected exposure just to keep the user from being locked out. Credential state and exception state are two separate issues: bypass expiration ends the exception, while restoring access continues under recovery policy.

### 11.2. Do Not Rely on a "Re-Enable MFA" Job

The following implementation pattern has a gap:

```text
On start: update mfa_enabled = false
After 10 minutes: cron updates mfa_enabled = true
```

If the cron job fails, the weaker state can persist longer than intended. If sign-in during that window creates a long-lived session, re-enabling MFA may not invalidate that session either.

The expiring-grant design avoids this dependency: normal MFA policy remains intact, and each recovery operation is only allowed while the grant is valid. If a legacy system forces an account-level exception, every place evaluating the exception must check the authoritative end time; a boolean plus a delayed restore job is insufficient.

### 11.3. Queues, Callbacks, and External IdPs

A job enqueued while a grant was valid does not mean it is allowed to activate MFA minutes after the grant expired. Jobs must carry transaction references and re-check authority at the security-impacting step. Depending on the workflow, verification results may be saved for the user to continue after obtaining a new recovery decision, without silently activating on old authority.

Callbacks from an IdP must also bind to the right enrollment, request, state, and usage authority. A late-arriving callback does not automatically extend BG42.

When credential changes actually occur at an IdP, an application transaction cannot guarantee atomicity with the IdP's transaction. Design where the IdP enforces bounded authority, coordination and state reconciliation mechanisms, and handling when the two sides diverge. Do not report "registration cancelled" if the credential already became active externally without being invalidated.

If a provider only supports broad MFA exemptions or cannot enforce required limits, the application must reconsider using that mechanism for this flow. A countdown timer on a web page cannot supply guarantees the actual authority issuer does not support.

### 11.4. Early Termination Events

Besides timeouts, authority may need to close when the user cancels, account takeover is detected, the recovery case is rejected, or policy requires re-evaluation after a security change. Early closure must coordinate with dependent sessions, tokens, and jobs.

Do not allow an unverified person to repeatedly cancel or reissue a victim's grants. Cancellation, fraud reporting, and restart requests must all be designed to reduce both takeover and denial of service.

## 12. User Experience and Support Workflows

### 12.1. Accurate Notices About Authority and Deadlines

The recovery UI can display:

```text
You have permission to re-enroll an authenticator for this request.
Permission ends at 09:10 today (Vietnam time) at the latest.
The session may also end early after 3 minutes of inactivity.

Please prepare your new device before continuing.
If time runs out, you will be guided to check eligibility to restart.
```

The server returns the end timestamp and necessary time metadata for the UI to compute remaining time. Client clocks do not decide authority. When the server reports expiration, the UI must stop presenting actions as usable even if a local timer shows a few seconds left.

Provide expiry warnings at helpful times, without adding an automatic "grace period" after informing the user of the end time. If policy needs a buffer for operations, factor it into the granted duration and enforce it consistently.

### 12.2. Do Not Force Users to Rush by Cutting Verification Quality

Users need to read and confirm the exact operation being performed. An overly short window can drive up support tickets and encourage staff to grant out-of-band exceptions. Improve this with preparation guidance before issuing the grant, cutting redundant steps, or fixing system latency.

Do not skip verifying the new authenticator, ask users to send seeds/QR codes to support, or turn off risk checks because expiration is near. Completion time should be measured from when authority is actually granted, separate from prior support wait times.

### 12.3. Support Staff Must Not Arbitrarily Edit Deadlines

If staff have permission to issue grants, the system must restrict grant types, account scope, duration ceilings, and approval conditions. Sensitive accounts may require additional controls per policy.

Each reissuance decision must have a reason code and verification basis. Do not provide an arbitrary "add one day" action on an active grant without re-evaluation. An open support ticket does not automatically extend granted authority.

Notifications of recovery events should travel through established channels suited to the situation. Do not place bearer tokens, bypass codes, or sensitive details in logs, support notices, or URLs at risk of unintended capture.

## 13. Mistakes and Operational Data to Observe

### 13.1. Mistakes That Invalidate Time Limits

| Mistake | Consequence | Fix in Design |
| --- | --- | --- |
| Using only a UI countdown timer | Clients can keep calling APIs after page timeout | Enforce server-side time checks on all related operations |
| Sliding timeout without absolute ceiling | Continuous requests hold authority forever | Maintain an immutable absolute deadline |
| Recalculating deadline from token refresh | New tokens extend the bypass window | All child privileges inherit the grant's ceiling |
| Checking authority only when opening the page | Late-completing requests can still change MFA | Re-check at sensitive decision points |
| Waiting for TTL or cron record deletion to block | Authority lives on when cleanup lags | Separate logical expiration from data cleanup |
| Caching `allow` decisions too long | Revocation or expiration goes unreflected | Bound cache TTL and check authoritative source when needed |
| Treating completed grants as still valid for reuse | Additional authenticators can be enrolled outside initial decision | Consume exactly once and close authority immediately |
| Unconditionally issuing new grants on each expiry | Creates an endless bypass via chained issuances | Re-verify per policy and limit issuances |
| Flipping session state to fully authenticated | Masks authority source and assurance level | Issue a new session via an appropriate authentication decision |
| Accepting jobs/callbacks merely because created before deadline | Sensitive changes happen after authority expired | Re-check authority where the change executes |

### 13.2. Auditing Timing Decisions

An audit event can contain case/grant IDs, account reference, action, actor, decision timestamp, effective deadline, policy version, outcome, and reason code. These markers help distinguish absolute expiration, idle expiration, early revocation, and version conflicts.

Do not log bearer tokens, recovery codes, TOTP seeds, or session secrets in audit trails. Investigators need reference identifiers, not secrets to replay authority.

Useful metrics include:

- Time from grant issuance to completion, by percentile and enrollment type.
- Expiration rate before completion, distinguishing idle timeout from absolute deadline.
- Reissuance counts for the same account/request within a time window.
- Requests blocked at the final step because authority expired after processing began.
- Latency to stop authority after early revocation at each session/token acceptor.
- Sensitive operations accepted out-of-bounds or after grant completion; this is a signal to investigate enforcement design.

When tuning durations, use both completion data and privilege exposure data. Raising completion rates by letting broad sessions linger can polish UX metrics while violating security goals. An explainable policy must specify who receives authority, what it can do, when it starts and ends, which events close it early, and where each condition is enforced.
