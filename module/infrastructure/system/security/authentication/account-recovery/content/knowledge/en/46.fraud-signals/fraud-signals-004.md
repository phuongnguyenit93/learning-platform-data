# Recent credential change signal

## 1. Why is a recent change noteworthy?

In account recovery, a requester may be trying to regain access after losing a password, MFA, passkey, or device. However, an attacker who has gained partial access can also exploit this flow to consolidate control: changing the password, replacing the recovery channel, deleting MFA, and registering their own authentication method.

**Recent credential change signal** is a signal indicating that factors affecting authentication or account recovery have recently changed within a policy-defined time window.

For example:

> An account just changed its recovery email, then requested MFA removal from an unseen device. That the requester can open a link sent to the new email is not enough to conclude they are the legitimate account owner.

This signal helps the system ask: is the evidence being used for recovery still independent and trustworthy, or was that very evidence just created during a takeover sequence?

However, a recent change **does not equal fraud**. Real users also change passwords after breach alerts, switch phones, or add passkeys. The system must evaluate the type of change, origin, sequence of events, and the requested operation.

## 2. Which events belong to this signal?

### 2.1. Successful and effective changes

The primary source of the signal should be server-confirmed events emitted after a change actually takes effect.

| Event group | Examples | Significance for recovery |
| --- | --- | --- |
| Password | Password change, completed password reset | Someone just reset the sign-in secret |
| MFA | Adding a method, removing a method, rotating TOTP key | Additional protection configuration changed |
| Passkey | Registering or deleting a passkey | The set of accepted credentials changed |
| Recovery codes | Generating a new code set, invalidating old set | Backup evidence and its lifecycle changed |
| Recovery channel | Changing recovery email or phone number | Destination for receiving recovery evidence may have changed hands |
| Administrative action | Support staff replacing factors or resetting config | Change occurred via privileged flow requiring provenance |

An email or phone number is not always a sign-in credential. They still must be examined if they can receive tokens, recovery codes, or approve credential changes.

Registering an additional passkey on an account is a recordable event. A provider syncing a passkey to another device does not automatically produce a new registration event observable by the application. Signals should rely only on data actually available, avoiding inferring every device variation as a confirmed credential change.

### 2.2. Distinguishing requests, failed attempts, and completed changes

The following events carry different weight:

- Someone clicks "forgot password".
- The system issues a recovery token.
- A password reset attempt is rejected.
- A new password is written successfully.
- Old MFA is disabled and a new factor is activated.

If merely requesting a password reset triggered a "password recently changed" label, an attacker could manufacture false signals on a victim's account without controlling the account.

Keep event groups separate:

- **Requests or attempts:** for abuse detection and rate limiting.
- **Effective changes:** for the recent credential change signal.
- **Pending changes:** represent incomplete state and may need separate controls.
- **Revoked or reverted changes:** preserve history to understand the sequence while reflecting current state.

A reverted change does not erase the original event from security history. Conversely, having an event in history does not mean that factor is still active.

## 3. Minimal data for a meaningful signal

A single timestamp like `credentialsUpdatedAt` can be a starting point, but is usually insufficient to explain a recovery sequence.

Example describing an internal event:

```text
eventId: event-123
accountRef: internal account ID
changeType: RECOVERY_EMAIL_REPLACED
state: APPLIED
effectiveAt: time the change took effect on the server
observedAt: time the analytics system received the event
credentialVersion: 42
sourceFlow: AUTHENTICATED_SETTINGS
recoveryTransactionRef: NONE
actorClass: ACCOUNT_SESSION
authenticationContextRef: auth-context-456
```

These fields are illustrative. Note the following points:

1. **Change type:** adding a method and deleting the last method do not carry the same meaning.
2. **Effective time:** used to determine whether the event falls within the recent window.
3. **Observed time:** helps detect delayed data, does not replace effective time.
4. **Change origin:** account settings, recovery flow, administration, or system process.
5. **Authentication context:** which factor authorized the operation, and whether that result remains traceable.
6. **State version:** helps detect that credentials changed after a previous evaluation.
7. **Transaction link:** distinguishes changes belonging to the current transaction from changes in another transaction.

The server must determine authoritative fields. Do not trust a request self-asserting that a change was "performed by the account owner" or "protected by strong MFA".

An authenticated session can still be hijacked. Strong authentication context changes how an event is evaluated, but does not by itself prove every subsequent action is legitimate.

Do not put passwords, TOTP seeds, recovery codes, recovery tokens, or passkey secret material into signal records. Identifiers used to link events should be internal references with proper access control and retention limits.

## 4. Defining "recent" with time windows

### 4.1. Choosing the right reference timestamp

Assume:

- `t` is the time the server is evaluating the request.
- `w` is the window length chosen by policy.
- `event.effectiveAt` is when the change took effect.

An illustrative convention:

```text
recent(event, t, w) =
    event.state == APPLIED
    and t - w <= event.effectiveAt
    and event.effectiveAt <= t
```

Whether events exactly on the boundary count must be clearly specified. The example above includes both endpoints.

Do not use browser-submitted timestamps to determine recency. If an event carries a timestamp in the future relative to evaluation time, the system must handle clock or data anomalies rather than turning it into "no recent change".

Event freshness and assessment result freshness are two different issues. A freshly computed result may rely on an event source delayed by many minutes.

### 4.2. One window does not fit every change

Different windows may be needed for:

- Changing a password.
- Adding an authentication method.
- Removing MFA.
- Changing a recovery channel.
- A rapid sequence of multiple changes affecting the same account.

For example, a hypothetical policy might inspect 30 minutes for a rapid burst of changes and 24 hours for a recovery channel change. These numbers only illustrate design choices, not standard thresholds to copy into production.

Choosing windows requires balancing takeover-sequence detection against friction for real users. Signals can also carry the age of the event instead of just a true/false value.

### 4.3. Window expiration does not mean the account is safe

An attacker can still control the email or authentication method after the "recent" window ends.

Therefore, keep separate:

- **Time-based signal:** how recently a change occurred.
- **Effective state:** which methods are currently accepted.
- **Incident status:** whether a compromise alert or hold is active.
- **Verification requirement:** what evidence is needed for the next operation.

Do not use timeout expiration to automatically restore trust in a method already determined to be compromised.

## 5. Reading change sequences instead of merely counting events

### 5.1. Sequences that warrant heightened caution

A sequence may look like:

```text
t0: change recovery email
t1: complete password reset via new email
t2: request MFA removal
t3: register a new passkey
```

What stands out is that the newly changed email is immediately used to pave the way for subsequent changes. If each step checks only the "currently registered" method, the system can miss that the method was just established inside the same suspicious sequence.

To understand this sequence, examine ordering, spacing between events, and evidence dependencies. Three events delivered to analytics at the same time did not necessarily occur at the same time.

### 5.2. Sequences that can be completely legitimate

A user switching to a new phone might:

1. Sign in using an already usable passkey on a computer.
2. Add MFA for the new phone.
3. Verify the new method.
4. Delete MFA for the old phone.

This is also multiple changes in a short span. However, the order of adding and verifying before removing the old factor, along with the authentication context, differs from losing all evidence and repeatedly altering recovery channels.

The system still needs to assess risk; it should not label fraud merely because event count exceeds a simple number.

### 5.3. Avoid double-counting the same event or same source

One password change may emit records in the auth service, security log, and analytics event store. Counting all three as three password changes distorts the signal.

Event identifiers are needed to recognize duplicates. Furthermore, signals like "credential recently changed," "password recently changed," and "password reset just completed" may stem from a single change.

If an evaluator uses all three, it must model their dependency rather than treating them as three independent pieces of evidence.

## 6. Example: a new email does not prove authority to remove MFA

Suppose Minh's account has a recovery email and MFA. At 09:00, a logged-in session changes the recovery email. At 09:08, a request from a new device seeks to reset the password and remove MFA.

### 6.1. What the system actually knows

- The new recovery email is now active.
- The requester can receive a token sent to the new email if they complete the corresponding step.
- The old MFA still exists or is in a defined state in the system.
- It is uncertain whether the 09:00 session that changed the email belonged to the owner or was hijacked.

The system must not infer "able to open the current email" as "independently proved authority to remove MFA".

### 6.2. Using the signal in the decision

Policy can route the request to additional verification using a method registered prior to the change and still eligible for use, or to a justified review flow if no suitable evidence remains.

Method selection must consider actual state. If the old email was replaced because it had been compromised, automatically sending a full-privilege approval link to the old email can introduce extra risk. "Pre-existing" is a historical property; it does not guarantee the method is still safe.

Sending notifications to appropriate channels can help the owner spot changes. Yet lack of response to a notification is not proof of consent; clicking a report link must also have proper scope and verification to prevent arbitrary reversals.

### 6.3. Avoid wrongly locking the entire account just for requests

If a stranger can only initiate a recovery request, they should not be able to easily lock Minh's account permanently. Decisions to hold or reject a transaction, rate limits, and account status must be designed separately.

Effective-change signals and high-volume unverified-request signals can both assist abuse detection, but they are not the same event.

## 7. Distinguishing no signal from insufficient data

A query returning no events can mean several things:

- The account genuinely had no changes within the inspected window.
- The event service is failing.
- Recent data has not yet reached the analytics store.
- History retention is shorter than the policy window.
- An administrative flow changed a credential without emitting an event.
- Reads are hitting an out-of-sync replica.

Therefore, the output should not just be `recentChange = false`.

| Status | Interpretation condition | Usage |
| --- | --- | --- |
| `PRESENT` | Eligible confirmed change exists within the window | Supply change type, age, and origin to the decision engine |
| `ABSENT` | Source is complete and fresh enough for scope; no matching events | Only conclude no recent change was seen within that scope |
| `UNKNOWN` | Insufficient basis to conclude presence or absence | Apply the missing-data policy branch |

A `PRESENT` result can still carry an incomplete-history flag. Knowing for certain that one change occurred does not mean knowing every change.

To interpret `ABSENT`, the system needs to know the data coverage span, source latency, and whether all change flows are wired into event recording. If only 2 hours of history exist, it cannot conclude no changes occurred in 24 hours.

When the current credential version has incremented while the event source does not reflect the corresponding change, treat that as a gap to handle. Do not take silence from the analytics store as proof that the account has not changed.

## 8. Turning the signal into scoped action

The signal describes the situation; policy decides the action. An event collector should never directly grant authority or delete MFA.

Some context-based handling directions:

| Situation | Handling direction policy may select |
| --- | --- |
| Password recently changed via flow with proper evidence; requesting a less sensitive operation | Continue evaluating alongside other signals |
| Recovery channel recently changed, then that same channel is used to request MFA removal | Require sufficiently independent extra evidence or hold the transaction |
| Old method deleted and new method added from a suspicious context | Heighten caution; perform no further sensitive changes yet |
| Cannot determine change history within required window | Route to unknown branch; do not allow by default |
| Active compromise incident exists | Follow blocking conditions or incident flow regardless of event age |

Specific actions must match designed recovery capabilities. If the user has no remaining additional verification method, do not replace it with an easily guessable question just to lower abandonment.

### 8.1. Do not treat waiting long enough as verification

A delay can create time to detect or handle suspicious changes. It does not prove who controls the account.

If a waiting period is used, define conditions for the transaction to resume afterward: which evidence remains valid, which alerts were resolved, and whether re-evaluation is required. Do not auto-allow merely because the "recent" signal aged out of its window.

### 8.2. Do not ignore all changes belonging to the current transaction

A legitimate recovery flow may produce the very event the detector observes, such as registering a replacement factor after being verified.

If every change in the same transaction caused that transaction to block itself, the system could deadlock itself. Yet ignoring every event sharing the same `transactionId` is unsafe too.

Distinguish expected changes from out-of-scope changes using server-side bindings:

- The transaction and its purpose are created, stored, and controlled on the server.
- The change falls within the scope approved at the exact flow step.
- Required evidence existed before allowing that step.
- Events are linked via trusted data, not client-sent labels.
- Changes from other sessions or transactions are still evaluated normally.

Do not delete expected events from history. The decision engine can interpret them in context; subsequent recovery transactions still need to see accurate history.

## 9. Example signal-generation logic

The pseudocode below illustrates distinguishing signal present, absent, and unknown. This is not a complete service:

```text
evaluateRecentCredentialChange(account, evaluationTime, policy):
    snapshot = readCredentialSnapshot(account)
    history = readChangeHistory(account, policy.requiredWindow)

    matchingEvents = history.availableEvents
        .deduplicateBy(eventId)
        .filter(eventIsTrustedAndRelevant)
        .filter(eventHasAppliedChange)
        .filter(eventFallsInsideConfiguredWindow)

    gaps = detectCoverageFreshnessAndVersionGaps(snapshot, history)

    if matchingEvents is not empty:
        return signal(
            state = PRESENT,
            changes = summarizeWithoutSecrets(matchingEvents),
            dataGaps = gaps,
            credentialVersion = snapshot.version,
            evaluatedAt = evaluationTime
        )

    if gaps is not empty:
        return signal(
            state = UNKNOWN,
            dataGaps = gaps,
            credentialVersion = snapshot.version,
            evaluatedAt = evaluationTime
        )

    return signal(
        state = ABSENT,
        credentialVersion = snapshot.version,
        evaluatedAt = evaluationTime
    )
```

Key points in the logic:

- Deduplicate by trusted identifier, not just by proximate timestamps.
- Apply the right window for each change type.
- Invalid records or anomalous timestamps must go into data-quality handling rather than silently counting as no change.
- Output retains state version so the decision maker can detect subsequent changes.
- An `ABSENT` signal is not identity proof and does not authorize recovery by itself.

If mandatory evidence is invalid, the system must still reject or hold the operation per policy even if the recency signal is `ABSENT`.

## 10. Maintaining consistency through recovery completion

A common risk is evaluating correctly but applying the result too late.

Example:

```text
10:00:00  Evaluate transaction A at credentialVersion = 42
10:00:02  Transaction B changes recovery channel, version increments to 43
10:00:04  Transaction A uses the stale result to allow removing MFA
```

Without comparing against current state, transaction A can miss a critical change that occurred after evaluation.

Designs need appropriate consistency mechanisms:

1. Bind evaluation results to the version or state checkpoint they read.
2. Before performing a sensitive operation, check for changes that invalidate the decision.
3. If state changed in a relevant way, re-evaluate or halt the transaction per policy.
4. Apply the change and consume single-use recovery authority using a transaction, version condition, or equivalent consistency mechanism.
5. Handle retried requests without repeating changes or minting extra authority.

Not every profile update has to increment credential version. Versioning semantics must be clear: which changes affecting authentication and recovery invalidate prior decisions.

In multi-service systems, versions across different stores might not form a consistent snapshot. Define the source of truth and checking protocol rather than comparing two numbers with unrelated meanings.

Credential or session revocation is a separate control. A "password recently changed" signal does not replace enforcing revocation policy; conversely, a revoked token or session must not be accepted just because overall risk is low.

## 11. Abuse prevention and data protection for the signal

### 11.1. Avoid turning the signal into an account-lockout tool

An unverified person can often submit forgot-password requests for another account. If each request creates a "credential recently changed" state and extends a hold period, an attacker can continually block the victim.

Design measures include:

- Separating request events from effective changes.
- Managing attempt budgets and request rates across appropriate scopes.
- Distinguishing decisions for a single attempt, a transaction, and the whole account.
- Avoiding infinite hold extensions driven purely by unverified traffic.
- Providing a path for owners who still hold sufficiently trusted evidence per policy.

Cases with real incident evidence may still require holding the account or transaction. What must be preserved is that such decisions rest on proper grounds rather than merely external click volume.

### 11.2. Do not expose sensitive history through public responses

Before proper verification, messages such as "account just changed email at 09:00" can disclose account existence and activity.

Public responses should guide the next step without revealing history, risk scores, or blocking condition details. Content for the verified owner and content for support operators must be separately authorized.

Internal records can store information needed to explain decisions, such as:

- Transaction ID and credential version.
- Change types considered and event ages.
- Signal state and data gaps.
- Policy version and final decision.

Full old email addresses, full phone numbers, or authentication secrets need not be included in every evaluation record. Storage scope, read permissions, and retention periods must match processing purposes.

### 11.3. Monitor source quality before drawing conclusions about users

A rising `UNKNOWN` rate can come from event lag or a new credential-change flow not yet wired into logging, rather than rising fraud.

Operational metrics that help understand the signal include lag from change to observation, missing-version rate, duplicate event count, rate of transactions requiring extra verification, and confirmed post-recovery incidents.

Clearly define denominators, time windows, and outcome delays. Lack of complaints does not mean a request has been proven legitimate.

## 12. Common design mistakes

| Mistake | Why it causes problems | Remedy |
| --- | --- | --- |
| Treating token issuance as successful password change | Outsiders can manufacture fake signals | Rely on effective-change events |
| Storing only a single generic update timestamp | Unknown change type and origin | Retain event type and necessary context |
| Defaulting to no signal when event store fails | Confuses missing data with no changes | Have a dedicated unknown state |
| Using newly changed email to verify the rest of the change chain | Evidence depends on the very change under suspicion | Examine dependency and require appropriate evidence |
| Counting duplicate copies of one event | Exaggerates number of changes | Identify and deduplicate events |
| Treating every recent change as fraud | Blocks legitimate users switching devices | Examine sequence, origin, and operation |
| Auto-approving recovery once window expires | Time does not prove ownership | Re-evaluate evidence and incident state |
| Ignoring all events with same transaction ID | Can hide out-of-scope changes | Interpret expected changes via server state only |
| Not rechecking before writing | Uses decision from stale credential state | Bind versions and completion step |

## 13. Key takeaways

The recent credential change signal helps detect times when sign-in or recovery evidence may have just been altered during a takeover sequence. Its value lies in the change type, origin, event age, ordering, and relationship to the evidence being used.

A reliable design must distinguish requests from successful changes, absent events from missing data, and historical events from currently active state. Results should support a scoped decision that is re-evaluated whenever relevant state changes, while preserving an appropriate recovery path for genuine account owners.
