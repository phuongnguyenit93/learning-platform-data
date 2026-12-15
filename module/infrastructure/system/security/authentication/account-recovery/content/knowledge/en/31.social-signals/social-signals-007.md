# Social proof expiration

## 1. A valid confirmation does not have indefinite validity

In account recovery, **social proof** can be a confirmation from a recovery contact or a party holding an appropriate role relative to the requester. **Social proof expiration** is limiting the time window during which that confirmation can serve as the basis for a specific action.

For example, a contact confirms at 09:10 that they are assisting an account owner who lost a phone containing MFA. By afternoon, the request has been cancelled, the contact discovers their own account was compromised, or the requester switches to asking to change the email. The morning's confirmation cannot be used as still-intact approval for every subsequent situation.

Expiration limits the window in which evidence can be stolen, replayed, or used after context changes. However, not yet expired does not mean still trustworthy: the contact's authority can be revoked earlier.

OWASP recommends that authorization credentials remain valid only for a limited time period and be checked at the point of action execution. This principle is useful when designing the transition from confirmation to recovery authority. [OWASP — Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html#29-authorization-credentials-should-only-be-valid-during-a-limited-time-period)

This lesson focuses on expiration, freshness, and reuse of social evidence when a user loses a password, MFA, passkey, or authentication device. Illustrative timeframes are not default configurations for production systems.

## 2. Separate related lifecycles

In a recovery flow, multiple objects may carry an `expiresAt` field without sharing the same meaning.

| Object | Question the expiration answers | What must not be inferred |
| --- | --- | --- |
| Recovery contact relationship | Does the assistance role still exist and remain active? | A long-standing relationship is not approval for every request |
| Request confirmation invitation | Can the contact still respond to this challenge? | An unexpired invitation does not prove a confirmation exists |
| Confirmation | Until when may the verified assessment be used? | Confirming once does not mean usable forever |
| Social proof plan | Are the contact set and conditions for this collection round still valid? | Do not mix responses across plans to meet count |
| Recovery case | Is the overall request still open for processing? | An open case does not keep all evidence valid |
| Recovery continuation grant | May the requester still perform the granted action? | A recovery grant is not automatically a full sign-in session |
| Historical record | How long is data retained to explain decisions? | Still retained does not mean still usable to grant authority |

A contact can assist an account for years, yet each request still requires appropriately scoped and bounded evidence. Conversely, expiration of a confirmation does not automatically delete the established contact relationship.

NIST SP 800-63B-4 specifies expiration periods for issued recovery codes and includes specific adjustments for codes sent via recovery contacts. Those rules apply to the code mechanism in that document; they are not a universal TTL for every social confirmation model. [NIST — Recovery Contacts](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery-contacts)

When designing another method, clearly specify which object expires, which event starts the clock, and which operations must complete before the deadline.

## 3. Determine freshness and time sources

### 3.1. A piece of evidence needs multiple meaningful timestamps

An illustrative data model:

```text
caseCreatedAt          timestamp when the recovery case opened
challengeIssuedAt      timestamp when the server issued the challenge to the contact
challengeExpiresAt     deadline for accepting a challenge response
contactAuthenticatedAt timestamp when contact authentication was verified by the system
endorsedAt             timestamp when the confirmation was reliably recorded
proofExpiresAt         usage expiration of the confirmation
receivedAt             timestamp when the system received the response
consumedAt             timestamp when the evidence was used to grant authority
```

Not every system must store these exact field names. What must be preserved is the distinction between issuing a challenge, authenticating the confirmer, receiving the response, and using the result.

A contact signing in many hours earlier and confirming a request right now are two different events. Policy must decide whether that authentication is fresh enough for the confirmation action or requires re-authentication.

### 3.2. Do not trust browser-reported time

Submitters can alter their device clock or send an arbitrary `endorsedAt`. These values must not be allowed to decide evidence validity on their own.

The server must use an authoritative time source for decisions. If receiving attestations from another service, use timestamps provided by that party only after verifying source, integrity, and clock-skew rules.

Participating machines must have consistent timezone and precision conventions. An absolute timestamp can be stored and converted to local timezone for display; do not compare two local time strings lacking timezone info.

### 3.3. Clear convention at the exact expiration instant

An easy-to-understand rule is a half-open validity interval:

```text
validFrom <= decisionTime < expiresAt
```

Under this rule, at exact `expiresAt`, the evidence has already expired. Do not use `<= expiresAt` in one service and `< expiresAt` in another.

If clock skew tolerance is needed between issuers, the tolerance must have clear bounds and meaning. Do not turn it into an arbitrary grace period or accumulate it repeatedly across processing layers.

If sufficiently reliable time cannot be determined for a sensitive decision, the system must hold the request or route to an appropriate workflow. Do not treat an inability to verify time as evidence still being valid.

## 4. Validity is the intersection of time and context

A confirmation used for recovery must satisfy multiple conditions simultaneously:

```text
Right source and verified
+ right contact and role still active
+ right account
+ right case and collection plan
+ right action
+ within permitted time window
+ not revoked, superseded, or consumed
+ current risk conditions still satisfied
→ may be considered for the decision
```

A valid signature, if present, only resolves part of origin and integrity. It does not automatically prove the role has not been revoked or the confirmation has not been used.

With a design requiring all related evidence to be unexpired at the grant-issuance point, the effective deadline can be calculated:

```text
effectiveExpiresAt = min(
    proofExpiresAt,
    challengeContextDeadline,
    selectionPlanExpiresAt,
    recoveryCaseExpiresAt,
    role expiration if the role has a pre-defined deadline
)
```

Here, `challengeContextDeadline` only participates if policy requires the challenge's context to remain valid until the point of use. Some systems use `challengeExpiresAt` solely as the deadline to receive a response; such systems must separately define the usage lifetime of the confirmation after valid receipt.

Crucially, do not silently derive one object's TTL from another object's TTL.

Role revocation or detection of account compromise risk is a dynamic condition, not merely a pre-set expiration date to plug into `min`. The system must check those states at the decision point.

## 5. Multiple confirmations must be concurrently valid at point of use

Suppose an illustrative policy requires two confirmations from eligible contacts satisfying independence constraints. The following timestamps are on the same day, UTC+07:00:

| Object or event | Start | End or timestamp |
| --- | --- | --- |
| Recovery case | 09:00 | Expires 10:00 |
| Collection plan | 09:05 | Expires 09:45 |
| A confirms | Recorded at 09:10 | Evidence expires 09:30 |
| B confirms | Recorded at 09:20 | Evidence expires 09:40 |

If remaining conditions are met, the window in which both confirmations can be used together is:

```text
09:20 <= decisionTime < 09:30
```

Consequences:

- At 09:15, B's confirmation does not exist yet.
- At 09:25, A and B can both still be valid.
- At 09:30, A has expired under the half-open rule.
- At 09:35, the case and B's confirmation still being valid do not make A valid again.
- At 09:46, the plan has expired even though the overall case has not expired.

Do not merely check that "two confirmations were collected at some point". Select an evidence set currently meeting conditions at the authoritative time of use.

If A must re-confirm, the new outcome is a new piece of evidence with its own origin and expiration. Do not overwrite `proofExpiresAt` on the old record and treat it as fresh consent.

Thresholds and durations in the example are solely for explanation. Obtaining two confirmations also satisfies only part of the designed recovery method's conditions, without automatically granting permission to change MFA or sign in.

## 6. Distinguish expired, revoked, superseded, and consumed

| Status | Cause | Usage authority handling |
| --- | --- | --- |
| `EXPIRED` | Time deadline reached | Do not continue using to grant new privileges |
| `REVOKED` | Role or confirmation revoked | Stop using per revocation effect, even before deadline |
| `SUPERSEDED` | Record or context replaced | Do not silently use alongside the new version |
| `CONSUMED` | Already used for a permitted grant decision | Do not replay to create additional privileges |
| `CANCELLED` | Case or event cancelled | Do not accept more confirmations to revive that event |
| `PENDING` | No satisfactory response yet | Do not treat silence as approval |

In storage, a confirmation may still carry a historical `APPROVED` result while already past expiration. In that case, usability must be computed from both the result and the relevant time and state.

Do not rely solely on a background job transitioning every record from `APPROVED` to `EXPIRED`. A delayed job must not create a window where expired evidence remains usable.

Two scenarios must be distinguished:

1. **Contact revoked before grant issuance:** unused confirmations must be evaluated against the current role; do not retain validity merely because it was created when the role was active.
2. **Evidence expires after a validly completed recovery:** does not automatically restore old passwords or undo new factors. That is an executed result; if fraud is discovered, handle via a separate incident process.

Evidence expiration limits using evidence for decisions, not an order to reverse every change that already happened.

## 7. Resending and re-confirming must not revive old evidence

### 7.1. Resending notifications

Resending the same invitation to improve notification delivery should not automatically extend the deadline or clear failed-attempt history.

If the system decides to issue a new challenge, clearly define:

- Whether the old challenge stays valid or loses validity.
- Which case and plan version the new issuance belongs to.
- Which overall deadlines cap the new expiration.
- Whether a new confirmation and contact authentication under current policy are required.
- How sending and anti-abuse budgets are counted.

Do not use a "resend" operation to extend a case indefinitely.

### 7.2. Re-confirming

Extending evidence validity should be a newly substantiated event, such as the contact actively re-confirming the exact request via a verified flow.

It is insufficient if merely:

- The requester reopens the page or reloads the app.
- A queue worker re-receives the same message.
- Support staff edit the timestamp in the record.
- An old callback is resent after network recovery.
- The system opens a new case and copies the `APPROVED` flag from the old case.

Contacts may no longer agree, no longer have authority, or be unable to participate safely. Re-confirmation flows must allow declining and reporting uncertainty, rather than assuming the prior decision holds.

### 7.3. Changing action or contact

A confirmation for a password reset request does not automatically apply to changing email or registering a new passkey. Changing the action may require a new plan and new evidence even if the old deadline has not ended.

When replacing a contact, manage the plan version and which responses remain permitted for use. Do not combine one confirmation from an old plan with one confirmation from a new plan just to meet the threshold.

## 8. Handling late responses and queues

### 8.1. User click time is not acceptance time

Suppose the invitation expires at 09:20:

```text
09:18  Browser shows the user clicked confirm
09:22  Server receives and verifies the response
```

If policy requires the server to receive and verify before 09:20, this response misses the deadline. A browser-sent `clickedAt=09:18` value does not change the conclusion.

For integrations with timestamp attestations from a trusted party, policy can separately describe how to evaluate issuance time and receipt deadlines. Do not accept such a mechanism merely by trusting every timestamp in a callback.

### 8.2. Response received before deadline but processed after deadline

A queue might receive a message at 09:19 and process it at 09:25. Distinguish:

- Deadline to receive a response.
- Deadline to verify and record a confirmation.
- Deadline to use evidence in a decision.

If a confirmation has already expired at the grant-issuance point, having sat in a queue before the deadline does not make it valid again.

Retries and reprocessing must preserve the original event identifier and trustworthy original timestamp. Do not generate a new `endorsedAt` every time a message is re-read.

### 8.3. Idempotency keys do not replace expiration checks

An idempotency key ensures the same repeated operation does not produce extra results. It does not mean every submission with the same key is permitted to execute the action.

If the previous call issued a recovery grant and that grant expired, resending the same operation should not receive a new grant with a restarted deadline. The system may return the current status of the old result or require a new workflow per policy.

## 9. Checking at grant issuance and preventing concurrency races

### 9.1. Precomputed confirmation counters can become stale

An `approvedCount = 2` field saved at 09:25 can be wrong for a decision at 09:35 if one piece of evidence expired at 09:30.

Caches and aggregated data can support UI rendering, but the decision step must inspect the current evidence set. If the system uses derived data, it must ensure time limits and revocation events are applied strictly enough for that action.

Clearing a cache after an interval does not replace revocation checks at sensitive points.

### 9.2. Pseudocode example for a strictly time-bounded policy

In this example, an unused recovery grant cannot outlive the evidence used to issue it. This is a specific design choice.

```text
function createScopedGrant(caseId, requestedAction):
    beginShortTransaction()

    case = lockCase(caseId)
    plan = lockCurrentPlan(case)
    proofs = lockCandidateProofs(plan)
    roles = loadAuthoritativeRolesForUpdate(proofs)
    policy = loadApplicablePolicy(case, requestedAction)

    if not case.isActive or not plan.matches(case, requestedAction):
        rollbackAndReturn("CONTEXT_NOT_ACTIVE")

    candidates = proofs.filter(proof =>
        proof.result == APPROVED
        and proof.sourceWasVerified
        and proof.matches(case, plan, requestedAction)
        and proof.isUnused
        and proof.isNotRevoked
        and roles.currentRoleAccepts(proof)
    )

    # Authoritative clock at the decision step,
    # not a timestamp captured when the request first started.
    decisionTime = authoritativeDecisionTime()

    usable = candidates.filter(proof =>
        proof.validFrom <= decisionTime
        and decisionTime < effectiveDeadline(proof, case, plan)
    )

    selected = chooseSetMeetingPolicy(usable, policy)

    if selected.isEmpty:
        rollbackAndReturn("FRESH_PROOF_REQUIRED")

    deadline = minimumEffectiveDeadline(selected, case, plan)
    grantDeadline = min(deadline, decisionTime + policy.grantLifetime)

    guardedInsertGrantAndConsumeProofs(
        selected,
        expectedCaseAndPlanVersions,
        expectedRoleAndProofVersions,
        requestedAction,
        grantDeadline,
        requireAuthoritativeTimeBefore = deadline
    )

    commitOrReturnConflict()
```

Locking operations, version checks, and conditional writes are contracts that must be implemented appropriately for the datastore. Pseudocode function names do not by themselves provide atomicity.

Conflicts, time, and versions must be checked during the decision-update step; do not rely solely on the initial read. Transactions should be short, avoiding holding locks while waiting on users or calling external services.

Some databases have time functions that return the transaction start time. If a transaction runs long, that value may be unsuitable for checks at the grant-issuance step. The semantics of the time source used must be clearly understood.

If a grant record only becomes visible after the deadline has passed due to processing delays, it must be unusable at the consumption step. UI success messages or commit results must not bypass the grant's deadline.

## 10. Transitioning from evidence to recovery grant requires separate rules

Two points must be clearly defined:

1. Evidence is consumed at the decision permitting grant issuance.
2. The issued grant is used when performing the security change.

In the strict policy in the previous section:

```text
grantExpiresAt <= earliest effective deadline
                  of the evidence set used
```

As a result, issuing a token right before evidence expires does not create an extra long window to perform the change.

Another system may design a one-time handoff point: evidence is verified and consumed before the deadline, and then a grant with its own lifecycle is issued per policy. If choosing this approach, clearly evaluate and document the new expiration, revocation conditions, and action limits. Do not let it arise as an accidental side effect of always issuing tokens with a fixed TTL.

OWASP requires reset tokens to be single-use and expire after an appropriate period. Those conditions must be applied to the token actually issued, not merely to the confirmation preceding it. [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

In both models:

- The grant must bind to the exact account, request, and action.
- Every use must check current expiration and state.
- Two concurrent requests must not both consume a single-use grant.
- Cancelling a case, revoking a contact, or detecting an incident must have rules affecting unused grants.
- Do not automatically create a full sign-in merely because enough confirmations were gathered.

A password reset grant does not automatically include permission to change email or remove all MFA. When performing the change, handle sessions, refresh tokens, and lost factors per that action's policy.

## 11. Expiration UX must not become a backdoor

### 11.1. Clear notifications without leaking relationships

A message for the requester might be:

> Some confirmations for this request are no longer valid. You can start a new confirmation step or choose an available recovery method.

It is unnecessary to disclose who revoked, who reported suspected fraud, or the entire contact list to an unverified person.

Contacts can be notified:

> This request has ended. Old responses will not be used to authorize a new request.

UI countdown timers only help users understand remaining time. The server remains the authority deciding validity.

### 11.2. Choose deadlines based on risk and usability

Too short a deadline can make it hard for contacts in other timezones or users needing accessibility support to complete. Too long a deadline extends the window for reusing evidence that no longer reflects the situation.

Factors to consider include:

- Sensitivity of resetting a password, changing MFA, or registering a passkey.
- Contact reachability and realistic response times.
- Trustworthiness of the contact account and revocation capability.
- Message transport latency and processing time.
- Ability to reopen the workflow in a controlled way upon expiration.

Do not solve frequent expirations by silently disabling time checks. If a special support mechanism exists, it requires separate evidence and authority, not an arbitrary button to edit `expiresAt`.

### 11.3. Limit flooding and denial of service

Resending must have budgets and rate limits. Opening a new case should not automatically erase the trail of a series of related requests.

On the other hand, an expired request or non-responding contact should not automatically revoke the account owner's valid sessions. Outsiders could deliberately create and let many requests expire to harass or cause loss of access.

Lacking fresh evidence only means the request has not met conditions. It does not by itself prove user fraud.

## 12. Retaining audit trails without keeping privileges alive

A historical record may need:

```text
proofRef
caseRef
contactRef
action
planVersion
roleVersion
policyVersion
endorsedAt
expiresAt
receivedAt
consumedAt
revokedAt
decisionReason
```

Stored fields depend on the actual model; not every value is always present. Records must help explain under what conditions evidence was received and used.

Do not put tokens, OTPs, or unnecessary private content into logs. Contact references and social relationships remain data requiring access controls and retention periods.

An expired record may be kept to explain decisions, without bringing it back into the active evidence set. Deleting old data per policy is also not the primary mechanism to prevent expired usage.

The validity flow can be visualized as follows:

```mermaid
flowchart TD
    A[Verified confirmation] --> B{Right context and role still active?}
    B -->|No| C[Do not use for new decision]
    B -->|Yes| D{Unexpired at point of use?}
    D -->|No| E[Require fresh evidence or another method]
    D -->|Yes| F{Evidence set satisfies policy?}
    F -->|Not yet| E
    F -->|Yes| G[Controlled consumption and limited grant issuance]
    G --> H[Check grant when executing change]
```

A confirmation has value when it is fresh, properly scoped, from the right person, and not invalidated by another event. Expiration must be enforced in the actual decision path; retries, resends, cached data, and approval history must not automatically extend usage privileges.