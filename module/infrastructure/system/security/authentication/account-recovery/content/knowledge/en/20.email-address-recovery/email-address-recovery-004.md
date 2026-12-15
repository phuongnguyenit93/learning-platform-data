# Email address change delay — Waiting period before changing an email address

## 1. Why does changing an email need a waiting period?

In the **Email Address Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, an email address can be a login name, a destination for security alerts, or a password reset channel. Switching the email to another mailbox can therefore transfer account recovery authority as well.

**Email address change delay** is a period during which the system keeps an email change in a pending state before granting the new address defined authorities. This window creates an opportunity to detect, dispute, and handle an unauthorized change before recovery authority is transferred.

For example, an attacker captures a session on a shared computer and proposes changing the email to their mailbox. If the system writes the new email to the account as soon as they verify that mailbox, they can use the forgot-password flow to consolidate control. Verifying the new mailbox only proves the caller receives mail at that address; it does not prove authority to change the victim's account email.

A waiting period is meaningful only when paired with appropriate authorization evidence, alerts to trusted channels, and mechanisms preventing completion when incident signals arise. Someone lacking evidence does not become the account owner simply by waiting long enough.

OWASP recommends storing the new email as a pending change, verifying the requester, and sending appropriate notices to both current and proposed emails. Recommended steps differ depending on whether the account has MFA or relies solely on a password. This lesson extends that into a design with an explicit delay; the hour thresholds below are illustrative product assumptions. [OWASP — Changing A User's Registered Email Address](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#changing-a-users-registered-email-address).

## 2. Identify which authority is actually being transferred

Before choosing the delay duration, clarify what the email is used for. Do not use a single `email` field and let every service infer the same level of trust.

| Role of the address | Impact when changed | Controls needed |
| --- | --- | --- |
| General contact | Changes destination for business notices | Profile edit authorization and address verification per policy |
| Login identifier | Changes string used to locate the account | Uniqueness, caching, and account mapping |
| Password recovery channel | Transfers destination for recovery secrets | Stronger authorization, pending state, and old authority revocation |
| Security alert address | Changes where anomalous activity is detected | Maintain independent alert path during transition |
| Attribute from external identity system | May be managed by IdP or enterprise directory | Identify authoritative data source and sync mechanism |

This lesson examines cases where the primary email has authority to receive recovery instructions. If a product only changes a newsletter email, apply a corresponding policy rather than automatically enforcing the full account-protection flow.

A minimal model separates:

- `activeEmail`: the currently effective email with specific roles.
- `pendingEmailChange`: a request to switch to a new email, with its own lifecycle.
- `notificationChannels`: alert channels established beforehand.
- `accountId`: a stable internal identifier that does not change when email changes.

Do not merge or link two accounts merely because a new email matches an attribute received from an external system. Changing an address also does not automatically grant permission to modify MFA, register passkeys, issue recovery codes, or skip device verification.

### Two scenarios requiring two authorization paths

**User still has valid authentication methods:** request the email change from an authenticated account, perform re-authentication per policy, and then enter the address-transition workflow.

**User lost both the old email and required authentication methods:** must go through the account recovery flow with accepted evidence. The new email is the proposed destination and must never be used as sole evidence to recover that same account.

For accounts still relying on password plus old email, the product may require confirmation via the current email. If the user has lost access to that email, "waited 24 hours" must not be treated as a substitute for confirmation; a separate recovery branch is needed.

## 3. Threat model of the waiting period

| Scenario | Why adding a timer alone is insufficient | Controls to combine |
| --- | --- | --- |
| Stolen session | Attacker can hold the session and wait | Re-authentication, evidence bound to exact request, and risk assessment |
| New email belongs to attacker | They can verify their own new mailbox | Independent evidence of account management authority |
| Old email is compromised | Alerts can be deleted or manipulated | Independent channels, compromise-handling branch, and recovery |
| Alert email delayed or undelivered | Account owner has no practical chance to react | Delivery monitoring, error handling, and alternative channels |
| Request modified while pending | Evidence for address A is used to switch to B | Address binding, request versioning, and evidence tracking |
| Stale worker re-runs | Job might finalize a cancelled request | Check current state inside the transaction |
| Repeated resend attack | Real user is spammed or delay gets extended | Quotas, idempotency, and authorized replacement rules |
| Support agent tricked | Support path could bypass all safeguards | Exception workflow, evidence requirements, and audit trail |

A delay creates a reaction window; it does not guarantee the user will read the alert. Under high takeover risk, the appropriate action may be holding the request for investigation or rejecting it, rather than merely lengthening the timer.

Do not treat "nobody objected" as affirmative proof that a change is legitimate. The account owner may have lost their device, lost their mailbox, or simply not visited the service.

## 4. Choosing policy and when the waiting period starts

### 4.1. Duration based on risk and ability to react

A hypothetical policy might classify as follows:

| Context | Authorization condition | Illustrative delay application |
| --- | --- | --- |
| Still has linked authenticator, freshly re-authenticated, no anomalies | Evidence meets email-change policy | Wait 24 hours after start conditions are satisfied |
| Just completed recovery or using a new device with suspicious signals | Recovery evidence or appropriate extra verification | Wait 48 hours and require final confirmation with accepted method |
| Insufficient evidence of account management authority | Change not yet authorized | Do not start a timer to auto-grant authority later |
| Compromise report or identity conflict exists | Requires incident handling | Hold the request; do not auto-complete on the old clock |

These numbers serve as examples, not universal OWASP or NIST duration requirements. Product teams must weigh account sensitivity, alert readability, support latency, and the impact of delaying a legitimate user.

Signals such as IP, location, or device cookies aid risk assessment but do not replace authentication evidence. A "familiar device" is insufficient to waive proving authority to change the email.

### 4.2. Do not count from the first click

The illustrative design starts the waiting period only after:

1. The request has been authorized with appropriate evidence.
2. The new email has been verified for that exact request.
3. Any additional approvals required for the active branch are complete.
4. The system has recorded alert issuance per policy to established channels.

This can be expressed as:

```text
eligibleAt = max(
    authorizedAt,
    newAddressVerifiedAt,
    requiredApprovalsCompletedAt,
    notificationPolicySatisfiedAt
)

notBefore = eligibleAt + delayForThisRequest
```

Timestamps are valid only after their corresponding condition genuinely completes. Do not substitute the current time for a missing value and declare the request eligible.

`notificationPolicySatisfiedAt` must be clearly defined. In the example, it is when the provider accepts at least one alert via an established channel deemed usable by policy. Simply creating an outbox record does not satisfy that condition. Provider acceptance also does not prove the user read the message; if a bounce or severe delivery failure is detected later, the request must be re-evaluated.

If no reliable alert channel remains, the system holds the request for handling via a defined recovery or support branch. Do not fake a successful notification timestamp just to keep the timer running.

### 4.3. Separate waiting periods from token expirations

Four durations commonly confused:

| Duration | Meaning |
| --- | --- |
| TTL of new-email verification token | Window during which a verification secret is accepted |
| Pre-transition waiting period | Reaction window before new email authority can take effect |
| Lifetime of the whole request | Time after which the request may no longer proceed |
| Re-authentication freshness | Window during which auth evidence satisfies the current step |

A verification token might expire in 15 minutes while the request waits 24 hours. Once the user verifies on time, the system records the verification event; there is no need to keep the token alive for 24 hours. However, if a request waits too long, policy may require re-verifying email access before switching.

Set the request's `expiresAt` far enough after `notBefore` to leave a completion window. The system must detect misconfigurations where a request expires before becoming eligible to execute.

Resending a verification email must not silently shorten `notBefore`. An unauthorized request must also not push a user's timeline out indefinitely.

## 5. States throughout the transition

A clear state machine separates "proposed," "verified," and "holds recovery authority."

```mermaid
stateDiagram-v2
    [*] --> AWAITING_PROOFS: Create authorized request
    AWAITING_PROOFS --> WAITING: Evidence and notification conditions met
    AWAITING_PROOFS --> EXPIRED: Timed out
    WAITING --> READY: Time elapsed, re-checks passed
    WAITING --> HELD: Report or risk event
    READY --> HELD: New event detected
    HELD --> CANCELLED: Cancellation determined
    HELD --> WAITING: Re-approved, wait conditions reset
    READY --> APPLIED: Email transition transaction succeeded
    AWAITING_PROOFS --> CANCELLED: Valid cancellation
    WAITING --> CANCELLED: Valid cancellation
    READY --> CANCELLED: Valid cancellation
    WAITING --> EXPIRED: Timed out
    READY --> EXPIRED: Timed out
    HELD --> EXPIRED: Timed out
    APPLIED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

`READY` means eligible to attempt completion, not that the email has been updated. The system still checks state at transaction time.

A request in `HELD` must not automatically resume merely because a hold duration elapsed. Proceeding requires an authorized decision, updated evidence, and wait milestones per policy. If the target email changes, cancel the old request and create a new one; do not keep evidence from the prior address.

The system may choose not to persist `READY` as a separate state, computing it from current time and conditions instead. Either way, a maturing job must never assume data from job creation time remains valid at execution time.

## 6. What may the new email do while waiting?

The principle of the illustrative design is: **a pending email is not yet an active recovery channel**. Labeling a mailbox "verified" must not cause every service to treat it as the primary email.

| Function | During the waiting period | After successful transition |
| --- | --- | --- |
| Receive new-address verification mail | Yes, within request scope | Do not reuse consumed tokens |
| Receive password reset tokens | Do not route to new email | Allowed if this is an approved role |
| Use new email as login identifier | Not yet activated in this design | Per updated login mapping |
| View account data via verification link | No general access granted | Still requires appropriate authentication |
| Change MFA, passkey, or recovery codes | Does not arise from email verification | Each subsequent action needs separate authorization |
| Receive request progress updates | May receive minimal content | Receives outcome per notification policy |

In a normal email-change flow, the old email may continue its existing roles until transition. However, if there are grounds that the old mailbox was compromised, do not leave recovery authority intact on that channel just to "wait out 24 hours." Disable or restrict the suspected compromised path per incident procedures and use independent evidence for recovery.

This does not mean any public caller may lock someone's old email channel simply by claiming lost access. Measures affecting an account must evaluate report authenticity, risk level, and impact scope.

### Do not leave bypasses through other services

One API may check `pendingEmail` properly, while the forgot-password service searches all addresses with `verified=true`. That voids the delay even though the UI still displays a countdown.

Every place using email for security authority must distinguish role and active status: login, sending recovery tokens, identity linking, data export, and customer support. Authorization conditions must rely on authoritative state, not on what appears on a profile screen.

Never take a new email from a request to serve as the secret-delivery destination for a different flow. Delivery destinations must be resolved from the account's currently active channel configuration.

## 7. Notifications, objections, and cancellations

### 7.1. Notifications must reach a channel with protective value

Initial alerts should state the change type, earliest scheduled effective time, how to check progress from the official app, and how to report "I did not request this." Use a partially masked address if the recipient does not need the full target email.

Alert channels should be chosen from trusted data established prior to the request. Sending alerts only to the new email gives the account owner no chance to object if that email belongs to an attacker.

NIST SP 800-63B-4 emphasizes independent notifications for events such as account recovery, along with instructions for reporting when a user repudiates the event. This provides a basis for designing alert paths; specific application rules still depend on event type and deployed system scope. [NIST — Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-notifications).

"Request received" and "email changed" notifications are two distinct events. Never send a completion notice before the transition transaction succeeds. Sending a reminder before transition time can be helpful, yet must also be quota-limited to avoid turning a protective feature into a harassment tool.

If the old address is unusable, the user needs a recovery branch using registered methods or an evidence-backed support workflow. Do not drop authorization requirements simply because mail to the old address bounced.

### 7.2. Separate reporting authority from account takeover authority

A link for reporting suspicious activity can carry very narrow authority: objecting to that exact request or placing that request on hold. It must not log the recipient in, change the email to another arbitrary address, set a new password, or remove MFA.

If allowing a bearer token to cancel a request, bind the token to:

- The specific account and request ID.
- A single action such as `REPORT_EMAIL_CHANGE` or `CANCEL_EMAIL_CHANGE`.
- Request version, expiration, and unused status.
- State conditions permitting processing prior to successful transition.

Someone holding a compromised old mailbox might use objection authority to obstruct the real owner. Therefore, reports must be separated from concluding who owns the account. Disputed cases need an independent verification branch to avoid letting an automated objection path create an endless deadlock.

Never perform state transitions directly on `GET` of an email link. Mail scanners or previewers may visit URLs without the user clicking. The link should open a confirmation page; state-changing operations execute via `POST`, verifying the token and context-appropriate CSRF protections.

### 7.3. Cancelling before transition differs from reverting afterward

Before `APPLIED`, a valid cancellation terminates the request and invalidates related tokens. It does not need to update the primary email because the primary email has not changed.

After `APPLIED`, an old cancellation link must not silently restore the prior address. The holder of the old email may no longer have valid authority, or the old address may have been reassigned to someone else. An incident-handling flow or a new change with proper authorization is required.

When cancellation and transition arrive simultaneously, transactions must serialize the decision over the same state. If cancellation is recorded first, the transition job must stop. If transition commits first, the system returns an appropriate result and directs to post-transition handling rather than pretending cancellation succeeded.

## 8. Tokens, re-authentication, and session controls

### 8.1. Evidence must bind to the exact change

Re-authentication evidence must be verified server-side, belong to the right account, and cover the email-change action. Do not trust client-supplied fields like `mfaPassed=true`, `verifiedAt`, or `delayHours=0`.

Challenges can bind to `changeId` and the target address version. If the user modifies the address after authenticating, old evidence must not apply to the new change. With passkeys, the server must verify that the ceremony and user verification level satisfy policy; having a registered credential does not mean every invocation satisfies every authentication requirement.

Do not force a user who lost their password to enter a password at all costs if the product has another linked method meeting requirements. Conversely, if no sufficiently trusted method remains, route to recovery instead of lowering standards just because a session exists.

### 8.2. Each token has a single purpose

New-mailbox verification tokens should be strong random secrets from a cryptographic random number generator, time-limited, and single-use. The server can store a hash of high-entropy tokens for validation, along with metadata binding purpose, request, and verification target. Short PINs require added attempt limits and storage suitable against offline guessing risks.

Token consumption and verification recording must be atomic. Two concurrent requests must not turn one token into two independent grants. New-email verification tokens must not work at reporting, password-reset, or final-confirmation endpoints.

Verification URLs use HTTPS and origins from trusted configuration. Avoid logging tokens, sending them to analytics, or leaking them via referrers; handling pages should apply restrictive referrer policies and avoid unnecessary third-party resources. After checking, redirect to a clean URL appropriately so secrets do not linger in navigation history longer than needed.

### 8.3. Long-lived sessions do not prove current intent

At request creation, check that the session is valid and require re-authentication per policy. If the waiting period exceeds the evidence acceptance window, the product must explicitly choose one of two models:

**Auto-complete when eligible:** the system has already accepted scoped authorization evidence for this exact request and stored validity continuation conditions. The maturing job still checks revocations, state changes, and new risks.

**Require final user confirmation:** maturing only transitions to `READY`; the user must provide fresh evidence matching the email-change or recovery branch before the transition executes.

In the second model, do not require the old email if the recovery branch already determined it is unusable; use the completion method approved in that branch. Never use a link sent to the new email as sole evidence replacing account management authority.

If compromise is detected while waiting, revoking sessions and holding the request are incident-response decisions. An unverified public request must not automatically trigger mass logouts on the victim's account.

After transition, define which sessions remain valid, which refresh tokens are revoked, and which actions require re-authentication. Recovery-impacting email changes typically require invalidating secrets tied to the old email while avoiding creating a full session solely from a new-email verification token.

## 9. Data and invariants

A request record may contain:

```text
EmailChangeRequest
  id, accountId, status, requestVersion
  sourceEmailVersion
  targetEmail, targetCanonicalKey
  authorizationEvidenceId, authorizationPolicyVersion
  newAddressVerifiedAt, requiredApprovalsCompletedAt
  notificationPolicySatisfiedAt
  eligibleAt, notBefore, expiresAt
  securityEpochAtAuthorization
  holdReason, appliedAt, cancelledAt
```

This is a conceptual model, not a mandatory schema. Detailed evidence data should be protected and referenced as needed rather than copying authentication secrets into the request record.

Key invariants:

1. Each account has at most the number of active requests allowed by policy; one in the example.
2. The new email receives no recovery authority before the `APPLIED` transaction commits.
3. The verified target address and version match the target address being switched to.
4. Before `notBefore`, after `expiresAt`, while held, or while cancelled, transition is disallowed.
5. Authorization evidence has not been revoked or invalidated by a security event.
6. The account's source email still holds a version matching the request; do not apply a stale request onto a changed configuration.
7. Email uniqueness, if required by the product, is enforced by an authoritative constraint at write time.
8. Retries do not trigger additional transitions or new completion notices for the same outcome.

`securityEpoch` is a server-managed security version. Events such as revoking evidence after compromise can increment this version so stale requests must halt. Related security-modifying paths must coordinate via concurrency controls; an integer added to a schema without consistent updates will not protect the flow.

Not every login necessarily invalidates a request. Policy must specify which event types affect evidence, avoiding cancelling legitimate requests over unrelated changes.

### Email uniqueness and reservations

If the product requires unique primary emails, checking "address available" at request creation is insufficient: another account might claim the address during the wait. Re-check and enforce via data constraints or an authoritative identity service at commit time.

Reserving the new email is an option, but it requires expiration, quotas, and authorization; if anyone can reserve addresses indefinitely, attackers can block others from registering or changing emails.

When the destination becomes unavailable, the request must reach a clear outcome or move to appropriate handling. Never overwrite the account holding the email, auto-merge accounts, or let workers fail in an infinite retry loop.

Address normalization must match the product's identity rules. Do not strip dots or `+...` suffixes for every provider and assume those addresses belong to the same person.

## 10. Completing the change via a re-checking transaction

Do not rely on an in-memory timer inside a single process as the sole decision source. Pending state must be durable; workers can scan due requests and retry processing after restarts.

The pseudocode below describes the email-transition step. It assumes the account and request can be controlled consistently within a transaction, sharing lock ordering with cancellation and security-state update paths.

```text
tryApplyEmailChange(changeId, optionalCompletionProof):
    begin transaction

    account, change = lockAccountThenChangeInConsistentOrder(changeId)
    now = authoritativeCurrentTimeAfterLocks()

    if change.status == APPLIED:
        return ALREADY_APPLIED

    if change.status in {CANCELLED, EXPIRED, HELD}:
        return NOT_APPLICABLE

    if now >= change.expiresAt:
        change.markExpired()
        invalidateUnusedChangeTokens(change.id)
        appendOutboxEventOnce(change.id, "EXPIRED")
        commit
        return EXPIRED

    if change.status not in {WAITING, READY}:
        return NOT_READY

    if now < change.notBefore:
        return TOO_EARLY

    if not evidenceAndNotificationConditionsStillHold(account, change):
        change.markHeld("REVALIDATION_REQUIRED")
        appendOutboxEventOnce(change.id, "HELD")
        commit
        return HELD

    if account.emailVersion != change.sourceEmailVersion:
        change.markHeld("SOURCE_CHANGED")
        commit
        return HELD

    if account.securityEpoch != change.securityEpochAtAuthorization:
        change.markHeld("SECURITY_CONTEXT_CHANGED")
        commit
        return HELD

    if policyRequiresFinalProof(change):
        validateAndConsumeProofForThisChange(
            optionalCompletionProof, account, change, now
        )

    assertUniqueTargetOrRollbackToHeldWorkflow(change.targetCanonicalKey)

    account.activateApprovedEmailRoles(change.targetEmail)
    account.incrementEmailVersion()
    persistRevocationsAndSessionDecision(account, change)
    invalidateUnusedChangeTokens(change.id)

    change.markApplied(now)
    appendOutboxEventOnce(change.id, "APPLIED")

    commit
    return APPLIED
```

Branches returning a result without mutating state must end the transaction and release locks per the program's transaction management. Address allocation must rely on real data constraints; on conflict, roll back the transaction and record the held outcome via a separate controlled handling path. Never continue writing to a transaction that failed due to a constraint violation.

`evidenceAndNotificationConditionsStillHold` includes verifying that evidence matches purpose, destination, and version and has not been revoked; required approvals remain valid; and no notification failure or report requiring a hold exists. Current policy must also be evaluated: storing an old version for audit does not mean continuing a workflow determined to be unsafe.

If final confirmation is needed and the user has not yet supplied proof, the worker does not skip that condition. It can record `READY`, issue a rate-limited reminder, and wait for the user to finish. Single-use proof must be consumed consistently with the transaction; do not burn the proof and then lose the whole change to a write error.

### Time must be checked server-side

Use UTC timestamps and an authoritative server clock. Local time in the UI is for human readability; changing browser timezones or clocks does not alter `notBefore`.

A worker running early must return not yet eligible. A worker running late does not grant the request extra lifetime. After waiting long for a lock, capture a fresh check timestamp rather than using a stale timestamp that no longer reflects processing time.

Jobs should carry only the request ID and minimal routing info, reading current state at runtime. Never pass the target email plus an `approved=true` flag at job creation time and reuse them verbatim days later.

### Outbox and idempotency

Persist email updates, required revocation decisions, and completion events in the same transaction when architecture permits. Send external notices post-commit via an outbox; do not hold database locks while waiting on the email provider.

Workers may receive the same event multiple times. Use stable event IDs and idempotent handling to avoid duplicating effects. If the mail provider does not support idempotency, do not claim the external flow is strictly once; use bounded retries and track indeterminate outcomes.

In distributed systems, updating an account database does not instantaneously revoke all tokens or caches across every region. Sensitive operations must check authority versions or an authoritative state source by design. If waiting on secondary systems to sync, represent intermediate states and restrict impact during that window rather than claiming all permissions synced without proof.

## 11. Timeline example

Suppose an application's policy is to wait 24 hours after start eligibility is met and require re-authentication at completion.

| Time | Event | Outcome |
| --- | --- | --- |
| 08:00 Day 1 | User re-authenticates via linked method and creates request | New email saved separately; primary email unchanged |
| 08:04 Day 1 | User completes new-email verification | Verification event recorded for exact request |
| 08:05 Day 1 | Alert issuance condition satisfied | Waiting starts; `notBefore = 08:05 Day 2` |
| 10:00 Day 1 | User resends identical request due to lost response | Returns same request via idempotency; does not shift timer |
| 08:04 Day 2 | Worker runs check | Not enough time elapsed, does not switch |
| 08:06 Day 2 | Worker re-reads state, no new incidents | Can move to `READY`; new email still lacks recovery authority |
| 08:10 Day 2 | User provides valid re-authentication proof | Transaction re-checks and switches email |
| Post-commit | Outbox emits completion notice | Notice based on persisted outcome |

If a valid objection moved the request to `HELD` at 07:59 Day 2, the 08:06 worker must stop. Passing the 24-hour mark does not override a held state.

If the user changed the target to a different address at 07:59 Day 2, they cannot reuse nearly 24 hours from the prior address. The new request must be authorized, verified, and timed per policy for the new address itself.

If Day 1's re-authentication was only fresh enough for request creation, it does not remain fresh proof at 08:10 Day 2. Separate completion proof is required per the chosen policy.

### When the user lost the old email

Suppose the user still has a registered passkey and that method meets authorization requirements. They can be routed through a branch that does not require receiving mail at the old email, with appropriate alert channels and transition conditions.

If they also lost their passkey, MFA, and valid authentication sessions, entering a new email and waiting 48 hours is still insufficient. They must complete recovery using independent evidence accepted by the system before the email switch is allowed to occur.

## 12. Anti-abuse and exception control

### Do not let request creation become a harassment tool

Apply limits across stages with distinct impacts: requests, active requests, verification emails, alerts, and token attempts. Limit by account, destination, source, and aggregate capacity as needed; IP-only limits are insufficient against distributed traffic.

Repeated requests with identical content may return the same request ID if the caller is authorized to view that request. Do not let unverified requests replace valid requests, extend `notBefore`, cancel requests, or reserve someone else's address.

Resending a verification token must not clear failed-attempt counters to allow unlimited secret guessing. Simultaneously, avoid invalidating still-valid instructions merely because an unauthorized request arrived.

Public endpoints should not reveal which account owns a proposed address, whether an account exists, or whether it is inside a sensitive recovery flow. Detailed status serves authenticated users holding permissions for that account.

### Do not expose client-side delay-bypass switches

Parameters such as `skipDelay`, `trustedDevice`, or `supportApproved` must never be decided by the client. Durations and exceptions must be determined by server-side policy from verified evidence.

If support is permitted to shorten or waive a waiting period, that is a separate security operation requiring applicability rules, rationale, evidence, staff authorization, and an audit trail. For sensitive accounts, organizational policy may require a second approver.

Do not let staff rely solely on a new email, public info, or how convincing a story sounds. Dropping a timer does not solve missing identity evidence. Support paths must preserve the boundary between verifying the requester and verifying mail receipt.

### Limit impact during incidents

Email changes may be held independently while lower-risk features continue operating, if security evaluation allows. When evidence of compromise exists, protections for sessions, authenticators, or sensitive transactions must be decided by incident procedures.

Do not automatically delete passkeys, remove MFA, or change passwords solely because a pending email-change request exists. Those actions could destroy independent evidence the real owner still relies on to protect the account.

## 13. User display and operational observability

The UI should clearly distinguish:

- Currently active email.
- Pending new email, appropriately masked.
- Missing step: verify, wait for maturity, final confirm, or contact support.
- Earliest possible completion time, with displayed timezone.
- How to cancel or report a request not created by oneself.

Example prompt:

> New email verified. Your current email has not changed yet. You can complete this starting at 08:05 tomorrow after re-authenticating. If you did not create this request, open Security settings to report it.

Do not display "email changed" when only the verification token succeeded. When due but incomplete, the UI must clearly state remaining actions; avoid counting down to 0 and leading users to believe the address is active.

When risk-control details cannot be disclosed, still provide a helpful status and next step, such as "Request requires further verification." Never promise a guaranteed completion time while the system retains the right to block upon incident detection.

### Events and metrics

Internal events can include `EMAIL_CHANGE_REQUESTED`, `NEW_ADDRESS_VERIFIED`, `DELAY_STARTED`, `CHANGE_HELD`, `CHANGE_CANCELLED`, `CHANGE_READY`, `CHANGE_APPLIED`, and `CHANGE_EXPIRED`.

Each event needs request ID, timestamp, actor, and appropriate reason. Logs omit tokens, OTPs, and auth secrets; full emails appear only where truly needed and protected. Avoid using personal addresses or per-user IDs as high-cardinality metric labels.

Meaningful metrics include time spent in each state, expired requests, worker latency, alert failure rates, cancellation rates, and valid completion rates. Distinguish `READY` from `APPLIED`; an accurate timer alone does not prove email authority switched correctly.

Operational alerts should detect requests switched early, switched after cancellation, missing evidence, excessive backlogs, or abnormal spikes in support exceptions. Access to email-change history also requires proper permissions because it can reveal identifying information.

## 14. Test scenarios for implementation

This table describes verification criteria for implementation, not test results already run against an application.

| Scenario | Outcome to guarantee |
| --- | --- |
| Has session but lacks email-change evidence | Do not start a request capable of switching authority after waiting |
| Caller verifies a new mailbox they own | Records only mailbox access, grants no account authority |
| Calls password reset with pending email | Does not send recovery secrets to an inactive address |
| Opens token from another request or address | Does not mistakenly verify the current request |
| Reuses consumed token | Produces no additional effect |
| Request arrives just before `notBefore` | Does not switch even if browser countdown hit zero |
| Worker runs after `expiresAt` | Does not auto-extend or switch an expired request |
| Job re-runs after user cancelled | Reads new state and stops |
| Cancel and switch occur concurrently | Only the outcome matching authoritative commit order takes effect |
| Source email or security evidence changes during wait | Does not blindly apply request based on stale state |
| Two workers complete the same request | One valid switch; retry receives the existing outcome |
| Two accounts claim the same unique email | Data constraints block granting the same target violating policy |
| Provider has not accepted alert | Do not assume notification condition is met |
| Severe bounce occurs after timer started | Re-evaluate per policy, do not ignore new signal |
| Old email compromised or inaccessible | Use appropriate branch, do not treat silence as consent |
| Mail scanner visits dispute URL | Does not cancel or transition state via `GET` alone |
| New email edited during wait | Old evidence and elapsed time do not transfer to another address |
| Repeated or unauthorized requests sent | Do not reset timer, spam endlessly, or replace valid requests |
| Verification token expires after timely use | Verification event processed per policy, no need to keep token alive through wait |
| Final re-auth required but evidence missing | Maturity allows only preparing completion, not switching email |
| App has admin endpoints or legacy APIs | No path updates primary email bypassing authorization and pending state |
| Email switch succeeded while cache is stale | Security decisions do not reopen revoked authority via stale data |
| Old cancel link opened after `APPLIED` | Does not auto-revert email; routes to post-transition handling |

Decisions that must be documented before implementation are: which authorities transfer, which evidence suffices to create a request, when the timer starts, when re-authentication is needed, who may cancel or hold requests, and what invalidates evidence.

A useful waiting-period design must provide a realistic opportunity to react and preserve authorization conditions throughout the lifecycle. Once sufficient time has elapsed, the system must complete only the exact authorized change, for the exact verified email, in a still-acceptable security state.
