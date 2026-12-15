# Recovery Cooldown Eligibility

One person enters a valid recovery code yet the system still denies replacing MFA because the contact channel was just changed. Another person waits out the full duration only to find the verification code has expired. These two cases show that **waiting long enough** and **holding recovery authority** are two distinct conditions.

**Recovery cooldown eligibility** is determining whether a recovery operation has satisfied the waiting-time conditions applicable to it. The outcome must be evaluated alongside verification evidence, account state, risk level, and granted privilege scope.

This lesson belongs to **Eligibility Rules**, within the scope of secure recovery when users lose a password, MFA, passkey, or authentication device. The goal is designing cooldowns that genuinely reduce risk without turning mere waiting into proof of account ownership.

## 1. What Problem Do Cooldowns Solve?

In a recovery flow, a cooldown is an interval during which a specific operation cannot yet execute, even though some earlier steps may have completed.

For example, a product may require:

- A newly attached recovery channel cannot immediately replace all authentication factors.
- A sensitive change must wait after a request satisfies initial verification conditions.
- An account that just completed recovery cannot yet perform certain high-impact operations.
- A recovery route cannot be reused immediately after a prior legitimate change.

Waiting periods create an opportunity to detect unauthorized changes, receive alerts, or slow down chained takeover attempts. However, they do not by themselves establish who the requester is.

### 1.1. Cooldown Expiry Does Not Upgrade Evidence Quality

If an adversary controls a victim's email, waiting longer does not make that email trustworthy again. If a requester lacks sufficient grounds to replace MFA, the clock hitting zero does not manufacture those grounds.

Maintain this principle:

> A cooldown is an additional condition for granting or executing an operation, never a substitute for evidence.

Receiving no objection during a cooldown also does not mean the account owner consents. The owner may not have read alerts, may have lost their device, or may no longer have access to the notification channel.

## 2. Distinguishing Time-Based Mechanisms

The following mechanisms can coexist and should never share one ambiguous field like `lockedUntil`.

| Mechanism | Question It Answers | When the Timer Expires |
| --- | --- | --- |
| Recovery cooldown | Is this operation eligible to proceed on timing grounds? | Re-evaluate remaining conditions |
| Rate limit or backoff | May more sends or attempts happen in this window? | May try within remaining budget; no recovery authority yet |
| Token or OTP expiration | Is this secret still accepted? | Stop using the expired secret |
| Transaction expiration | May the transaction still continue? | Terminate or restart per policy |
| Evidence freshness | Is the prior check still recent enough for this operation? | Re-verification may be required |
| Post-recovery restriction | Which privileges remain withheld after recovering a factor? | Lift restrictions only under designed conditions |
| Incident hold | Is a special protective decision active? | Does not necessarily lift just because another cooldown expired |

For example, a "resend code after one minute" limit primarily governs send frequency. It does not carry the same semantics as "new channel cannot yet be used for MFA replacement."

A "try again later" message should match the actual blocking mechanism. If evidence is actually missing, telling users merely to wait creates false expectations.

## 3. Specify the Operation and Enforcement Point for Waits

Cooldowns should bind to specific decisions. Never impose a blanket restriction that blocks every function on an account.

| Check Point | Example Target | What Still Needs Definition |
| --- | --- | --- |
| Before selecting a recovery route | New channel not yet eligible as basis for an action | Is another independent route permitted? |
| Before issuing recovery grant | Do not mint factor-replacement grant during cooldown | Must evidence be re-checked when wait ends? |
| Before applying change | Permit execution only after specified milestone | Are grant and account state still valid? |
| After changing a factor | Block certain high-impact actions | What is the restriction scope and lift condition? |

The same account may be allowed to set a new password while not yet allowed to change recovery channels. It may also sign in with restricted scope while not yet allowed to create high-privilege API tokens.

### 3.1. Timing Eligibility Is Not Authorization

A final decision can be expressed as:

```text
MAY EXECUTE =
    transaction_is_valid
    AND evidence_satisfies_policy
    AND cooldown_conditions_satisfied
    AND grant_covers_exact_operation
    AND current_security_state_permits
    AND other_risk_conditions_accepted
```

An internal API returning `cooldownSatisfied = true` confirms only the timing aspect. Never treat that result as `recoveryAuthorized = true`.

### 3.2. Scope Must Cover Indirect Paths

If MFA replacement is blocked via a new channel yet that channel is allowed to reset the password so the caller can sign in and remove MFA right away, the waiting condition can be bypassed.

Consider combined operations:

- Resetting a password and then signing in via a weaker-factor path.
- Changing email first, then recovering using the newly changed email.
- Registering a new factor and using it to clear all restrictions.
- Asking support to apply the same change blocked on the API.
- Using an old session or token to call another endpoint.

Policy must cover real security outcomes, not merely buttons or flow names.

## 4. Selecting the Event That Starts a Cooldown

A cooldown is only as trustworthy as its anchor event. Taking a client-submitted timestamp or letting an outsider's initial request anchor every restriction makes the system easy to manipulate.

| Event | Suitable as Policy Anchor? | Notes |
| --- | --- | --- |
| Authorized completion of attaching recovery channel | Suitable for new-channel conditions | Must distinguish from merely typing an address or requesting a code |
| Valid completion of password, MFA, or passkey change | Suitable for post-change restrictions | Tied to a change actually recorded |
| Request met conditions to begin waiting period | Suitable for delaying sensitive actions | Define clearly what those conditions are |
| Outsider submits recovery request | Insufficient to impose heavy account-wide locks | Avoid turning public endpoints into disruption tools |
| Wrong code entry or code resend | Typically belongs to abuse controls | Should not reset all recovery cooldowns automatically |
| External SIM-swap or channel-risk signal | Can be an evaluation input | Examine source, timestamp, reliability, and policy interpretation |
| Browser-asserted timestamp | Not an authoritative anchor | Client can tamper with values |

An event "new channel received code" does not prove attaching that channel to the account was authorized. The anchor for a new-channel cooldown should reflect the policy-selected valid linkage step, not merely a dispatched message.

### 4.1. Store Provenance, Not Just End Timestamps

An illustrative record:

```text
cooldown_record:
  id
  account_id
  tenant_id_if_applicable
  operation_scope
  recovery_route_if_applicable
  channel_reference_if_applicable
  reason
  trigger_event_id
  trigger_effective_at
  not_before
  policy_version
  status
  cleared_by_decision_if_applicable
```

Records should explain why waiting is required, which scope is affected, and which decision may modify the outcome.

Full phone numbers or recovery tokens do not need to be stored in cooldown records when an internal reference suffices.

### 4.2. Do Not Restart the Clock on Mere Queries

Reading eligibility, reloading a page, or retrying an identical request must not create a new cooldown-starting event.

Another legitimate security change may create a new waiting period per policy. Yet record it as a new event rather than silently mutating the old timestamp so no one knows why the timer kept growing.

If the same event is delivered again due to retries, processing logic must recognize the event identifier and avoid adding time repeatedly.

## 5. Calculating Eligibility Milestones Deterministically

For a simple rule:

```text
not_before = trigger_effective_at + cooldown_duration
time_condition_met = now >= not_before
```

Specify each term clearly:

- `trigger_effective_at` comes from an authoritative event.
- `cooldown_duration` comes from the applicable policy version.
- `now` is taken by the server from the time source chosen for decisions.
- Comparisons must be consistent across authorization and change-application points.

Browser countdown timers only assist UI display. They do not mint privileges when reaching zero.

### 5.1. Multiple Concurrent Conditions

When one operation must satisfy multiple waiting periods, the earliest eligible time is the latest of those constraints:

```text
earliest_time_for_this_operation =
    max(not_before_1, not_before_2, ..., not_before_n)
```

For example, MFA replacement might simultaneously face a new-channel constraint and an initial-verification-request waiting period.

This formula holds only for constraints **jointly mandatory for the exact operation and route evaluated**. Do not sweep up every cooldown on the account and apply them to every route.

If policy permits using a still-safe passkey instead of the new channel, evaluate that route separately. It does not automatically skip an active account-wide restriction.

Nor should durations be added arbitrarily. Two rules triggered from two distinct events must be computed via explicit milestones unless policy truly defines them sequentially.

### 5.2. Waiting Completes, but Grant or Evidence Expires

Using a grant may require:

```text
now >= not_before
AND now < grant_expires_at
AND now < transaction_expires_at
AND evidence_remains_fresh
```

If the grant expires before or exactly at `not_before`, it has no valid window of use under those rules.

Do not fix this by extending OTPs, holding stale evidence indefinitely, or dropping expiration checks. A better design issues short-lived authorization near execution time after re-evaluating required conditions.

Policy may allow partial preparation during the wait. Yet at execution time, still re-check which evidence must remain fresh and which state must remain unchanged.

### 5.3. Absolute Times and Display Conventions

Store absolute milestones in UTC and display in the user's time zone. Avoid computing eligibility from local datetime strings sent by the browser.

If policy states "a duration," define it as elapsed time. If it states "after one business day" or "after operational cutoff," provide explicit calendar rules. Never assume different phrasings mean identical hour counts.

Clock skew between services must also be handled architecturally. Sensitive decisions should use consistent time sources and check points rather than trusting counters on another machine.

### 5.4. Missing Data Does Not Mean Wait Completed

If a mandatory condition cannot read an event timestamp, the system must not substitute zero and conclude eligibility passed.

Distinguish clearly:

- No cooldown applies under policy.
- A cooldown applies and has elapsed.
- A cooldown applies and waiting remains.
- Unable to evaluate because required data or dependencies are unavailable.

For sensitive operations, unable-to-evaluate cases require pending, retry, or appropriate review outcomes. They must never become a bypass around conditions.

## 6. Designing Eligibility Outcomes

A result returning only `true` or `false` is rarely sufficient for operations. The backend needs to distinguish causes and permitted next steps.

| Internal Outcome | Meaning | Actionable Step |
| --- | --- | --- |
| `TIME_ELIGIBLE` | Evaluated cooldown conditions are satisfied | Continue checking evidence, grants, and other conditions |
| `WAIT_UNTIL` | Specific milestone lies in the future | Wait until expected milestone and re-evaluate |
| `NEED_FRESH_EVIDENCE` | Evidence requires re-verification | Execute a permitted verification route |
| `REVIEW_REQUIRED` | Condition requires review under policy | Route to proper workflow and authority |
| `NOT_PERMITTED` | Route or operation not accepted | Guide to valid options if available |
| `TEMPORARILY_UNDETERMINED` | Insufficient reliable data to decide | Retry or follow dependency-handling flow |

These outcomes may reflect multiple decision layers. A request may simultaneously have an active cooldown and stale evidence. Internal logic must retain relevant conditions; UI can choose how to present the next step without leaking sensitive data.

### 6.1. Expected Milestone Is Not a Promise of Authorization

`next_eligible_at` is the earliest expected milestone given known constraints for an operation. It does not guarantee the request will be accepted at that time.

Between returning that result and the user retrying, any of the following can happen:

- Channel or factor is revoked.
- A new legitimate security change triggers another wait.
- Transaction or grant expires.
- Applicable policy changes.
- Account receives an independent restriction.
- Approval authority ceases to be valid.

Therefore, eligibility outcomes must bind to context and be re-evaluated at the point of execution.

### 6.2. Do Not Turn Eligibility APIs into Account Enumeration Tools

A public endpoint returning "this account still has 37 hours left because its phone number just changed" leaks account existence and security history.

For unverified external callers, responses should restrict private disclosure. Within valid contexts, the system can show expected milestones and next steps matching the caller's authorization.

Even an unpredictable transaction identifier should not automatically suffice to read every security reason on the account.

## 7. Enforcing Conditions in the Backend

One separation of concerns is having a timing evaluator, after which grant issuance or change application verifies remaining conditions.

### 7.1. Pseudocode for Cooldown Evaluation

```text
evaluateCooldown(accountId, tenantId, operation, route, now):
    policy = resolveApplicablePolicy(accountId, tenantId, operation, route)
    constraints = loadRelevantCooldownConstraints(policy)

    if any required constraint cannot be evaluated reliably:
        return TEMPORARILY_UNDETERMINED

    applicable = selectConstraintsForThisOperationAndRoute(constraints)

    if applicable is empty:
        return TIME_ELIGIBLE

    notBefore = maximumNotBefore(applicable)

    if now < notBefore:
        return WAIT_UNTIL(
            notBefore = notBefore,
            policyVersion = policy.version,
            constraintReferences = applicable.references
        )

    return TIME_ELIGIBLE
```

This is pseudocode for the timing layer. It does not check full identity, evidence, or credential-modification rights.

Account and route identifiers must come from controlled context. Clients must not arbitrarily swap `route` or `operation` to drop constraints while still executing the old operation.

### 7.2. Re-Checking at Change Application

```text
applyRecoveryChange(context, transactionId, grantId, requestedChange):
    require context may continue this transaction

    begin transaction or equivalent concurrency control:
        tx = lockRecoveryTransaction(transactionId)
        grant = lockRecoveryGrant(grantId)
        account = lockCurrentAccountSecurityState(tx.accountId)

        require tx and grant are active and not expired
        require grant belongs to tx and account
        require grant permits requestedChange
        require evidence remains acceptable for this change
        require security state and policy still permit the decision

        now = authoritativeCurrentTime()
        require evaluateCooldown(
            account.id, tx.tenantId, requestedChange.operation, tx.route, now
        ) == TIME_ELIGIBLE

        apply requestedChange
        consume grant
        record new security state
        record new cooldowns triggered by this legitimate change, if required
        record durable work for required notifications and session effects

    commit
```

Actual mechanisms may differ, yet consistency between cooldown checks and security mutations must hold. When data spans multiple services, detect stale decisions or newly arisen conditions; never read a cache once and trust it forever.

### 7.3. Handling Concurrency and Retries

Two requests may both read that the cooldown elapsed while still sharing the same recovery grant. Timing conditions do not replace single-use controls.

The backend must prevent both from applying changes independently via locks, versions, or appropriate transactional controls.

If a response is lost after a change commits, retries of the same operation should receive a consistent outcome. Never create a second recovery or restart cooldowns simply because the client retried an already-successful request.

A delayed notification background job must also not overwrite the change's `trigger_effective_at`. That milestone must reflect the selected effective event, not the latest retry attempt.

## 8. User Experience During the Waiting Period

A safe cooldown should tell users practical next steps rather than showing a contextless timer.

Within authorized contexts, the interface may explain:

- Which operation is waiting.
- Expected milestone to try again.
- Which other functions or routes remain permitted.
- Whether re-verification may be required upon resuming.
- How to report a change the user did not initiate.
- How to contact support through defined channels.

Avoid exposing fraud-detection details, information about other channels, or account data to callers unauthorized to view them.

### 8.1. Clear Scoped Message Patterns

| Situation | Illustrative Phrasing |
| --- | --- |
| New channel not yet usable for MFA replacement | "This method cannot yet be used to replace MFA. You can try again starting at the displayed time or use another available method." |
| Cooldown elapsed, but old evidence is no longer fresh | "You can continue verification. Re-verification is required before applying the change." |
| Sign-in works, yet one operation remains restricted | "You have regained sign-in access. This action remains restricted under security policy." |
| Unable to read data needed to decide | "Conditions cannot be verified right now. Please try again per instructions." |
| Operation completed and related effects are processing | "Change recorded. Some security updates are still completing." |

Messages must never promise "once the timer ends, recovery is guaranteed to succeed."

### 8.2. Continuation Reminders Do Not Mean Auto-Execution

A scheduled job may remind users when the expected milestone arrives. It does not by itself hold authority to change passwords, remove MFA, or add passkeys.

If a product designs a pre-scheduled change, explicit authorization grounds for that change are required along with re-checking conditions at execution time. Never treat a clock event as a substitute for an authorized transaction.

Similarly, automatically sending a new code upon maturity must go through send policies and abuse controls. Do not let scheduled jobs generate bursts of messages or extend secret lifetimes unexpectedly.

### 8.3. Notifications Must Reach Appropriate Channels

Waiting periods are typically more useful when paired with alerts sent to a previously enrolled, still-trustworthy channel or appropriate app context.

Considerations include:

- Alerts sent to the compromised channel itself may never reach the real user.
- Old channels may no longer be safe or belong to the user.
- Receiving no response is not proof of consent.
- Report or cancel buttons also require proper authority and scope.

A report can trigger an incident-review workflow. Never let any outsider enter an email and immediately wipe all factors or lock the entire account.

## 9. Preventing Cooldowns from Becoming Denial-of-Service Tools

An adversary may not need to take over an account if they can prevent legitimate users from ever reaching the eligible milestone.

An easily abused design:

```text
every time a recovery request arrives:
    account.notBefore = now + duration
```

If the endpoint is public, an adversary can submit requests periodically to extend the deadline forever.

Better designs distinguish events:

- **Unverified request:** apply rate limits and appropriate messaging; do not automatically place strong restrictions on the account.
- **Legitimate security change:** may create a cooldown with defined scope and milestone.
- **Risk signal requiring action:** go through dedicated response policy with clear source, basis, and authority.
- **Retry of the same event:** create no additional waiting period.

### 9.1. Do Not Let Callers Weaken Conditions

Besides extending timers to cause disruption, adversaries may try shortening cooldowns by:

- Submitting old timestamps from the client.
- Selecting an unconstrained route name while invoking another mutation API.
- Switching devices to drop cooldown records stored only in the browser.
- Creating a new transaction to evade account-level constraints.
- Switching tenants or using support endpoints to achieve the same result.
- Using a token issued before a new cooldown took effect.

Conditions must be stored and enforced at the proper scope. If a condition belongs to an account or channel, creating a new transaction must not clear it.

### 9.2. Alternate Options Must Preserve Global Restrictions

A still-valid passkey may allow taking a route independent of a new recovery channel, if policy permits. That is evaluating a different route, not deleting all cooldowns.

Account-wide or operation-wide restrictions must still be checked. Do not let users pick another route to bypass an independent incident-handling decision.

## 10. Exceptions and Policy Changes

Situations may arise requiring exception review, especially for organizational accounts or urgent requests. Exceptions must be scoped decisions, never direct timestamp edits to evade detection.

An exception record may need:

- Target account, tenant, operation, and transaction.
- Which timing rule is adjusted.
- Evidence and rationale for accepting risk.
- Authorized approver.
- Expiration and usage limit.
- Revocation conditions.
- Other restrictions remaining active.
- Change audit trail and corresponding notifications.

A timing exception does not waive verification evidence by default. Nor does it strip privileged-account restrictions, incident holds, or other independent approval requirements.

Never treat a caller's urgency as proof of account ownership.

### 10.1. How New Policies Affect Pending Requests

When cooldown durations or scopes change, decide:

- Which version open requests follow?
- Do new rules apply immediately to unexecuted sensitive operations?
- When must milestones be recalculated?
- Must milestones already displayed to users be updated?
- Do reductions have sufficient authority and risk review?

Do not silently recalculate every milestone from the current time, forcing users to start waiting all over again even though the anchor event never changed.

Nor keep an old grant active if new policy determined that decision is no longer acceptable. Clear transition rules and checks at change-application points are needed.

## 11. Example: New Channel, Waiting Periods, and Stale Evidence

Suppose a service has these illustrative rules:

- A new recovery channel may be used on the evaluated MFA-replacement route only after 48 hours from valid completion of channel attachment.
- That route also requires waiting 30 minutes after a specified initial verification milestone.
- Evidence must remain fresh at authorization and change-application time.
- The MFA-replacement grant is short-lived and does not substitute for a full session.

**Figures are illustrative examples only**, not universal recommendations. An aged-enough new channel remains only one element of the policy-accepted evidence set.

### 11.1. Calculating the Earliest Time

All timestamps below use UTC for easy reference:

| Event | Timestamp | Consequence |
| --- | --- | --- |
| Valid channel attachment completed | Monday, 09:00 | 48-hour condition ends Wednesday, 09:00 |
| Request reaches initial verification milestone | Tuesday, 10:00 | 30-minute condition ends Tuesday, 10:30 |
| Evaluating same MFA-replacement route | Tuesday, 10:30 | Must still wait for new-channel condition |
| Earliest time across both conditions | Wednesday, 09:00 | Timing portion satisfied if no new constraints arise |

Do not sum to 48 hours and 30 minutes from an arbitrary point. The two conditions have different start events.

### 11.2. Do Not Keep Old Codes Alive Across Two Days

If codes or grants issued on Tuesday expire before Wednesday, the system must not accept them merely because the cooldown ended.

On Wednesday, the user must complete remaining verification steps mandated by policy. Only then does the backend issue or consume valid authorization for the operation.

Flow design should avoid giving users a token that will never have a valid usage window. Short-lived authorization can be deferred until near execution time while still preserving which evidence needs re-checking.

### 11.3. New Changes During the Wait

If the channel is validly replaced with another channel on Tuesday, rules for the new channel must use the event of the channel under evaluation.

If only a page reload or code-send request occurred without creating a valid security change, do not recalculate 48 hours for the whole account.

If an independent restriction arises before Wednesday, the old expected milestone is insufficient to apply the change. The backend must re-evaluate current constraints.

### 11.4. Recovery Finished, Yet Some Actions Must Still Wait

Suppose the service also imposes a dedicated restriction on a sensitive operation after recovery. That restriction starts from the specified change-completion event, not from when the contact channel was attached.

Users may have regained sign-in methods without yet being allowed to perform that operation. UI and APIs must reflect this scope consistently rather than treating "recovery succeeded" as unlocking all rights.

## 12. Logging and Scenarios Requiring Specification

Logs should help explain eligibility decisions without recording secrets:

- Evaluated operation and route.
- Anchor event references and applied cooldowns.
- `not_before` timestamp, decision time source, and policy version.
- Relevant security-state version.
- Outcome: waiting, eligible to proceed, fresh evidence needed, or undetermined.
- Exceptions, approver, and exempted scope.
- Actual change-application timestamp and subsequent effects.

Publicly displayed data must be less detailed than internal logs. Never log OTPs, raw recovery tokens, passwords, or backup-code secrets.

| Situation | Behavior That Must Be Defined |
| --- | --- |
| Immediately before milestone by a tiny margin | Do not pass timing condition yet |
| Exactly at milestone per chosen comparison rule | Pass timing portion; still check remaining conditions |
| Client clock moved forward | Does not change server decision |
| Mandatory cooldown data unreadable | Do not assume elapsed |
| Token expires before wait milestone | Do not extend or reuse old token |
| Enough time elapsed, yet evidence no longer fresh | Require verification per policy |
| Multiple cooldowns apply to one operation | Combine constraints accurately; never sum or skip arbitrarily |
| Another independent route exists | Evaluate separately while preserving global restrictions |
| Public requests sent repeatedly | Do not extend heavy account-wide waits automatically |
| Same event processed multiple times | Do not create extra cooldowns on retries |
| New transaction created or device switched | Do not drop account-level or channel-level constraints |
| Valid security change occurs while waiting | Re-evaluate from exact event and policy |
| Two requests both apply once wait ends | Still enforce single-use grant and consistency controls |
| Exception approved for one operation | Do not waive all cooldowns or all evidence automatically |
| UI countdown finishes | Allows requesting re-evaluation only; never grants authority |
| Recovery completed with post-recovery restrictions active | Do not let another API open out-of-scope rights |

These scenarios are inputs to specification and implementation testing; they do not replace designing synchronization and authorization in a real system.

An enforceable cooldown rule must answer: **waiting for which operation, starting from which event, when timing eligibility is met, and what else must be checked upon resuming**. When those answers are clear, waiting periods reduce account-takeover risk without becoming fake evidence or a tool to lock out legitimate users.