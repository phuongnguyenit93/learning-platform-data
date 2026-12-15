# Recovery Journey Resumption: Continuing the Recovery Journey After Interruption

In the **Recovery Journey** chapter of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, **recovery journey resumption** is the capability to continue an existing recovery case after a user closes the browser, loses connectivity, switches devices, or returns after some time. The goal is to preserve valid progress without reviving expired evidence, re-issuing already-used grants, or letting someone else take over the case.

Users may be recovering passwords, MFA, passkeys, or authenticators. Therefore, resumption mechanisms must not assume they still have the old browser, hold a full sign-in session, or can still use the lost factor. At the same time, knowing a case ID or opening a progress page does not by itself prove permission to modify the account.

This lesson focuses on saving and reading back state, establishing continuation rights, re-checking policy, handling concurrent requests, and concluding changes in a controlled manner.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish case resumption from re-verification and credential-change authorization.
- Design authoritative server-side state so the UI does not independently decide the next step.
- Separate deadlines for cases, evidence, continuation tokens, and change-application grants.
- Handle returning from another browser or device without weakening verification requirements.
- Prevent a recovery operation from executing twice upon lost responses or concurrent requests.
- Design experiences for expired, cancelled, completed cases, or cases awaiting post-recovery tasks.

## 2. Continuing Progress Does Not Mean Continuing Full Trust

Suppose An submitted backup evidence to replace MFA, then closed the browser while awaiting approval. When An returns, the system may still retain the case, verification results, and approval decision. Yet the system still must determine whether the returning person is authorized to resume the case and whether prior conditions remain valid.

Three questions should be separated:

| Question | Content to determine |
|---|---|
| Which case is this? | Case identifier, account, tenant, and recovery operation |
| What may the accessing party do with the case? | View status, submit evidence, confirm changes, or apply the operation |
| Is the current change still permitted? | Latest evidence, approvals, policy, deadlines, and security state |

A `case_id` only solves finding the case. A continuation token may grant permission to view status or perform certain narrow steps. A credential-change grant is a distinct authority, issued only when corresponding policy requirements are met.

Even if a design uses the same medium to carry multiple rights, those rights must still be checked separately for purpose and conditions. Every recovery-related token should not be treated as interchangeable.

### Interruptions to Anticipate

- Browser closed or page reloaded after submitting evidence.
- Network dropped while the server already applied the change but had not yet returned a response.
- User opens the recovery email on a phone while the case was created on a computer.
- User also loses the device that originally initiated the case.
- Case must wait for manual review or a policy waiting period.
- Two tabs, two devices, or a retried request act on the case simultaneously.

Each scenario needs deterministic predefined behavior. Without a resumption mechanism, users easily spawn many duplicate cases; if the mechanism is overly permissive, adversaries can use it to skip missing steps.

## 3. Storing Authoritative State on the Server

The UI may remember display positions for convenience, but it must not send `step = verified` and have the server treat it as verified. Data governing permissions must be managed and checked on the server.

| Data group | Example | Meaning during resumption |
|---|---|---|
| Identity and scope | `case_id`, `subject_id`, `tenant_id`, `operation` | Prevents mixing cases, accounts, or purposes |
| State | `status`, `state_version` | Determines valid transitions and detects stale requests |
| Policy | Policy version, protection tier, change payload | Determines whether re-evaluation is required |
| Evidence | Type, result reference, timestamp, expiration, purpose | Preserves still-valid results; never restores consumed secrets |
| Approval | Approver, scope, content version, expiration | Prevents applying old decisions to new changes |
| Security context | Account security version and relevant conditions | Detects credential or channel changes during the interruption |
| Continuation rights | Scope, expiration, revocation state | Determines what the accessing party may do |
| Application outcome | Command ID, result, timestamp, pending tasks | Recognizes completed operations instead of re-executing |

There is no need to retain plaintext OTPs, recovery codes, or raw tokens solely to support resumption. For single-use secrets, the system can store the used state and verification outcome bound to the case. Resuming a case must not make a consumed code reusable in another case.

### Restore Only Drafts Without Granting Authority

Some partially entered input can be restored if helpful and non-sensitive. New passwords, OTPs, or recovery codes should not be stored in local storage, URLs, analytics, or support drafts. Preserving progress is no reason to retain secrets longer than necessary.

Information like recovery email, factor types, and approval details can also be sensitive. Return only what is needed after the accessing party has corresponding viewing authority; prior to that, use generic messages.

## 4. State Model and Return Events

A conceptual model can use the following states:

```text
AWAITING_EVIDENCE
  -> AWAITING_REVIEW       if policy requires
  -> READY_TO_APPLY
  -> APPLIED
  -> POST_RECOVERY_PENDING if post-change steps remain
  -> COMPLETED

Pre-apply terminations:
  CANCELLED, EXPIRED, DENIED
```

In concrete implementations, optional branches need explicit state transitions. Not every case passes through every state.

**Returning is an access event, not evidence that state should advance.** A case awaiting evidence still awaits evidence after reopening; a case awaiting review does not become approved merely because the user waited a long time.

```mermaid
flowchart TD
    A[User returns] --> B[Check continuation rights]
    B --> C{Permitted to access case?}
    C -->|Not yet| D[Re-establish rights via appropriate path]
    C -->|Yes| E[Read authoritative state]
    E --> F{Applied or terminal?}
    F -->|Yes| G[Display permitted result or post-recovery step]
    F -->|No| H[Check deadlines and latest conditions]
    H --> I[Compute set of permitted actions]
    I --> J[Display next step]
```

If credentials have already been changed successfully, expiration of the continuation session does not revert that change. The case may have post-recovery work remaining, but it must not go back to the credential-change step and apply again merely because an old UI remains open.

## 5. Distinguishing Deadline Types

| Deadline type | What expires upon reaching limit | What must not be automatically inferred |
|---|---|---|
| Case | Ability to continue unapplied steps per policy | That previously changed credentials must be undone |
| Continuation token or session | Authority of the currently accessing context | That unexpired evidence in the case is definitely deleted |
| Challenge or evidence | Validity of a specific check for a decision step | That the case must always be wiped and restarted completely |
| Approval | Authority based on a reviewed decision | That reopening can auto-extend the approval |
| Application grant | Ability to execute the granted operation | That an applied case is allowed to execute again |
| Post-recovery session | Access rights after the change | That an old continuation token can mint another full session |

Time must be checked by the server using a trusted clock. Client-side countdown timers are strictly for display. Reloading the page or calling status endpoints must not endlessly extend all deadlines.

If an activity extension mechanism exists, bound it with an absolute deadline and specify exactly what gets extended. For example, refreshing a continuation session does not automatically refresh identity verification timestamps or make an expired challenge valid.

An unexpired verification result may only be reused within policy-permitted scope, for the exact case and purpose. Freshness must be re-evaluated right before grant issuance and execution, not only when restoring the UI.

## 6. Establishing Continuation Rights Without Broadening Recovery Authority

### Browser Still Holds Valid Context

If the browser still holds an appropriately scoped recovery session, the server can use that session to determine case access rights. Recovery sessions must be kept distinct from full sign-in sessions. Cookies carrying continuation rights need protective attributes such as `Secure`, `HttpOnly`, and `SameSite` policies; cookie-based state mutations also require CSRF protection as designed.

Do not store recovery bearer tokens in local storage for progress-persistence convenience. If an untrusted script reads the token, an adversary can take over the scope of permissions the token carries.

### Continuation Tokens or Links

A continuation token must be unpredictable, with a defined purpose, scope, and expiration. For random tokens, use a cryptographic randomness source and optionally store the hash server-side. The token must bind to the exact case, account, tenant, and usage conditions; the client must not alter those attributes.

Decide whether a token is single-use to exchange for a continuation context or multi-use within a bounded window. Both approaches require replay mitigation within their designed scope, revocation capability, and clear permission limits. A single-use token does not prevent a thief from using it before the account owner does.

Links in emails may be auto-opened by security scanners or leaked via URLs, referrers, logs, and third-party resources. A `GET` request rendering a page should not automatically alter credentials, confirm approvals, or consume security-impactful grants. An appropriate confirmation step can be used before exchanging a token or executing an operation, though clicking a button does not by itself prove identity.

Once server-side context is established, avoid keeping secrets in URLs. Pages handling links should limit leakage and avoid loading unnecessary resources that could receive sensitive information. Do not log URLs containing raw tokens into analytics, logs, or support tickets.

### Do Not Inherit Evidence Merely From Finding a Case

If a token was only granted status-viewing permission, the server must not combine it with an existing "verified" entry in the case to automatically grant MFA replacement authority. The resuming context must meet the assurance level required for the current step, including conditions for maintaining or re-establishing the actor's rights.

If a design gives a token stronger authority transfer capability, that token must be treated as a secret of commensurate value and protected accordingly. One cannot label it a convenience link and ignore case-takeover risks if the link is stolen.

### Device Binding Has Limits

Binding context to a browser or device can reduce certain risks. However, a policy accepting cookies only on a lost device defeats the purpose of a recovery flow. There must be a path to re-establish rights on another device using appropriate evidence.

IP addresses, user agents, or device signals are supporting hints, not definitive identity proof. Changing networks is not automatically fraud, and sharing the same IP does not prove the same account owner.

## 7. Resuming From the Same Device vs. Another Device

| Condition upon return | Handling direction |
|---|---|
| Valid continuation context remains | Read server state and re-check conditions before permitting next step |
| Context expired while case remains valid | Re-establish continuation rights via a policy-accepted path; do not default to deleting all progress |
| Link opened on another device | Verify token purpose and scope, establish new context, and require extra evidence if the current step needs it |
| No link or cookie remains | Allow lookup via an appropriate process; do not grant rights solely from case ID, email, or personal info |
| Lost control of the channel that received the link | Switch to channel recovery or alternate verification per policy; never auto-send rights to a new address |
| Case already terminated | Display only permitted results or guidance; do not restore consumed grants |

### Do Not Re-Ask for a Consumed Code as If Unused

If a recovery code was accepted and consumed for the case, returning later should not ask to reuse that code as a fresh secret. The check outcome can remain in the case within its deadline and scope. The returning user's authority still needs to be established separately per policy.

If the user lost both continuation context and all remaining verification paths, the fact that a code once succeeded in a case does not suffice to prove the contacting person is the one who submitted the code. An appropriate handling path is needed; never make the old code valid again to solve this difficulty.

### Looking Up a Case Must Not Become Account Enumeration

Link resend or case lookup features need public responses that limit disclosing account existence and progress level. Rate limits must weigh source, account, and related behavior. A stranger requesting a resend must not automatically revoke every valid context held by the account owner.

If using a single-active-link mechanism, issuance and rotation need clear conditions to reduce disruption risks. Do not allow anyone knowing an email address to continuously break the link a real user is actively using.

## 8. Recomputing the Next Step From Latest State

Resumption reads should not simply grab `last_screen` and redirect. They need to determine currently permitted actions based on current state and rights.

```text
resume_view(context, case_reference):
    establish_or_validate_continuation_context(context)
    case = load_case_for_authorized_context(case_reference, context)
    require context may view this case

    if case has an applied result or is terminal:
        return permitted_result_or_post_recovery_view(case, context)

    current_policy = resolve_current_policy(case.subject, case.operation)
    account_state = load_relevant_security_state(case.subject)

    assessment = reassess(
        case = case,
        current_policy = current_policy,
        account_state = account_state,
        evidence_freshness = server_time,
        continuation_authority = context
    )

    return safe_view(
        status = assessment.status,
        allowed_actions = assessment.allowed_actions,
        required_checks = assessment.required_checks,
        version = case.state_version
    )
```

This is conceptual code. Reading state does not automatically issue grants or apply changes. Transitions that write data must go through appropriately authorized operations and concurrency controls.

### Events That Can Invalidate Prior Conclusions

- The account recently changed password, MFA, passkey, or recovery channel via another flow.
- The user or system cancelled the case, reported token loss, or detected takeover signals.
- The account gained higher privileges so the operation requires stronger protection.
- Evidence or approvals expired, or request contents were modified.
- A newly effective policy requires re-evaluating pending cases.
- Another case already applied changes rendering the initial state no longer applicable.

When re-checking a step is necessary, history and still-valid results can be retained instead of deleting the case. The UI should explain which conditions need supplementation without disclosing unnecessary sensitive data.

Critical security conditions must be re-checked upon application, because they may change right after the page renders. The `allowed_actions` list is data helping the UI render, not immutable permissions sent back from the client.

## 9. Lost Responses, Retries, and Idempotency

A scenario easily mishandled:

```text
Client submits credential-change request.
Server applies it successfully.
Connection drops before client receives response.
Client does not know the outcome and submits again.
```

If the resubmission is treated as a new request, the system might create extra credentials, consume extra codes, or issue multiple sessions. If it always says token already used without a way to view outcomes, users may mistakenly think the earlier operation failed.

### Separating Command Identity From Command Execution Authority

An idempotency key or `command_id` helps identify the same operational intent. It must bind to the account, tenant, case, operation type, and request content. This key is neither proof of identity nor recovery authority.

Upon receiving the same key and same payload within permitted scope, the server returns the recorded result or processing state instead of applying again. Same key with different payload must be rejected or explicitly handled as a conflict.

Access rights still need checking before returning outcomes. Knowing `command_id` must not be usable to query security details or retrieve secret tokens. Returned outcomes should be an appropriate receipt, not a duplicate of a recovery code or secret displayed only once.

### Consumed Grants Must Not Be Revived

The first application must verify the grant is valid and unused. After success, retried requests are recognized via stored command results; never reset a grant to unused so a request can run again.

If the old context no longer has permission to view results, the user needs to re-establish rights via an appropriate path. A consumed grant does not automatically permit accessing all result APIs just because the client claims a prior network loss.

### Two Tabs and Multiple Devices

`state_version` can support conditional update controls. When two tabs send commands based on the same version, one succeeding update changes the version; the other request must receive the existing outcome or an appropriate conflict.

Beyond case versions, the account's security state must be considered. Two different cases must not both rely on one stale state to apply conflicting changes. Account checks and grant consumption require appropriate server-side synchronization.

Disabling UI buttons only reduces accidental clicks; it does not prevent concurrent requests, replayed requests, or direct API calls.

## 10. Coordinating Changes and Post-Recovery Tasks

A single application often touches multiple records: credentials, one-time grants, case state, and command receipts. Updates should run in a transaction or mechanism with equivalent guarantees so we never end up with a consumed grant without the change, or changed credentials while the case still allows changing again.

Tasks like sending notifications and propagating revocations to other services may sit outside that transaction. Durable events can be written alongside the change and processed via patterns like a transactional outbox, with event IDs and deduplication logic on the receiving side.

Distinguish "credentials changed" from "all post-recovery tasks finished." If a notification failed to send, do not re-run the credential change trying to resend the notification. If a service has not executed revocation yet, do not immediately assert all sessions are invalidated.

For self-contained access tokens, changing a password or incrementing a security version achieves early revocation only if token consumers actually check that mechanism. Journey resumption needs to display outcomes matching real enforcement state while keeping access restrictions per policy.

Continuation tokens must also not automatically turn into full sign-in sessions once the case completes. If a post-recovery session issuance step exists, separately decide authentication level, permissions, lifetime, and anti-reissuance mechanisms. If ineligible, guide the user to sign in through the appropriate flow.

## 11. Return Experience Must Reflect True State

Users often cannot tell whether they lost continuation rights, the case expired, or a task is simply pending. The UI should give distinct explanations for these cases once appropriate viewing permissions are verified.

| Actual state | Appropriate guidance |
|---|---|
| Not yet verified enough | Indicate the next permitted step type and how to perform it via official channels |
| Awaiting review | Display status and how updates are received; do not ask to repeatedly create new cases |
| Continuation token expired, case remains valid | Guide to re-establish continuation rights rather than claiming all progress is lost |
| Evidence no longer fresh enough | Request re-checking only the needed part; do not blindly reuse old results |
| Case expired before apply | Explain the need to restart or re-handle per policy; do not restore old grants |
| Applied, post-recovery work remains | Confirm the change occurred and state remaining steps within permitted scope |
| Completed | Give appropriate sign-in or security-check guidance; do not re-apply change |
| Cancelled or rejected | State permitted support or alternative request paths; do not override terminal state |

Do not redisplay new passwords, OTPs, or backup codes to prove progress was preserved. If a user closed a page displaying a single-view secret, a separate permitted re-issuance or replacement process is needed; do not turn case history into a secret reloader.

### Selecting Next Pages From an Allowlist

Return addresses after a step should not be arbitrary client-submitted URLs. The server can return action names or targets belonging to an allowlist. This reduces the risk of redirecting users along with tokens or security context to an adversary-controlled site.

Back buttons, cached pages, or old tabs can show stale information. Before permitting sensitive operations, the UI should fetch current state; the server must still re-check immediately when processing commands. Never trust hidden fields storing completed steps.

### Supporting Those Without the Original Device

Flows need guidance for switching browsers, opening links on another device, and losing access to old channels. Support can use a case ID to locate the right incident within permitted scope, while never treating reciting that ID as account owner verification.

Do not ask users to read raw tokens or recovery codes to agents just to "restore progress." Agents should guide users to the official UI and view only outcomes, status, and data needed for their duties.

## 12. Practical Scenario: Closing the Browser and Losing a Response

Minh forgot his password but retains a backup authenticator accepted by service policy to verify a password reset request. The case permits only `password.reset`; other MFA methods are outside the scope of change.

### First Attempt

1. The server opens the case and verifies evidence per policy, storing the outcome with a specific purpose and expiration.
2. The browser holds a continuation context scoped appropriately to the case. Evidence is saved on the server; the new password is not saved as a draft.
3. Minh closes the browser before confirming the new password.

### Returning in the Same Browser

1. The server validates the continuation context, loads the case, and assesses evidence freshness alongside current security state.
2. If all conditions still pass, the UI lets Minh enter a new password. Not having to repeat every step is the result of still-valid context and evidence, not because the client remembered being at the final step.
3. If evidence lapsed or the account just underwent a security change, the system requests re-verification per policy.

### When the Apply Response Is Lost

1. The client sends a command with an identifier bound to the case and change content.
2. The server verifies permission, changes the password, consumes the grant, records the command result, and updates state consistently.
3. Connectivity drops before the client gets the response. Notifications and revocations in other components may still be processing.
4. Upon return or retry, the client queries the result under current authority. The server returns the applied status, does not change the password again, and issues no extra grants from the consumed evidence.
5. The UI guides the next sign-in or post-recovery handling step per policy, while not claiming system-wide revocation is complete without basis.

If Minh returns from a different browser with only the case ID, the system lacks sufficient rights to show the new password input step. Minh must establish an appropriate context via a policy-accepted path. A status-only link must not be elevated to password-reset authority merely because the case holds evidence from earlier.

## 13. Anti-Abuse, Revocation, and Operational Observability

Monitor patterns such as probing multiple tokens, looking up multiple case IDs, repeated link resends, multiple contexts contending over one case, or stale requests appearing after security changes. Those signals aid investigation without assuming every network change is an attack.

Rate limits should protect continuation, token exchange, evidence submission, and outcome viewing endpoints commensurate with sensitivity. Do not permanently lock accounts or cancel valid cases solely because an unfamiliar source keeps probing.

### Revocation Scope Must Be Defined

Policy needs to specify what gets invalidated by case cancellation, reported link loss, compromise detection, or applying another change: continuation tokens, recovery sessions, challenges, approvals, or unused grants. These objects do not implicitly share a single lifecycle.

If a change has already been applied, cancelling the remainder of the case does not automatically restore old credentials. If an erroneous change needs remediation, that is a new security action requiring appropriate authority and processes.

### What Audit Data Should Be Logged?

Log case and command identifiers, state versions, action types, actors or contexts, timestamps, decisions, and outcomes. Evidence types and reasons for needing re-verification can be logged without recording secrets or excessive data snapshots.

To investigate failures after network loss, distinguish requests received, grants consumed, changes committed, events emitted, and tasks completed. A single "recovery success" log is usually insufficient to tell which changes actually occurred.

Do not log tokens, passwords, or single-use codes. Restrict viewing access and retention periods for case data; once a case passes retention, minimal necessary receipts can be kept per policy without holding all verification data indefinitely.

## 14. Design Verification Scenarios

| Scenario | Expected outcome |
|---|---|
| Client sends case ID and claims step verified | No privilege escalation; server uses authoritative evidence and state |
| Reloading page with valid context remaining | Displays currently permitted step; does not auto-apply change |
| Continuation token expired while case remains valid | Path exists to re-establish rights per policy; does not auto-extend evidence |
| Opening status-only link then calling MFA change API | Rejected due to lacking permission for operation |
| Email scanner opens link via page-read request | Does not automatically change credentials or consume security-impactful grants |
| Backup code consumed in case A | Cannot be restored for continued use in case B |
| Policy or security state changes while user is away | Re-evaluated before issuing and applying grants |
| Two tabs submit commands on same version | Only outcomes compliant with concurrency control; never applied twice |
| Retry with same command ID but different payload | Report conflict or reject; do not treat as same operation |
| Server committed but response lost | Can retrieve receipt under appropriate rights without repeating change |
| Notification fails after changing credentials | Retry notification task separately; do not re-run credential change |
| Case completed yet old tab continues sending commands | Does not issue new grants or full sessions from old context |

These are criteria for verifying an implementation, not assertions that every system already meets them. Consider device switches, deadlines, network errors, concurrent actions, and permission scope upon return.

## 15. Applied Exercise

**Problem statement:** An application stores `case_id` and `current_step` in local storage. When the user reopens the page, the client sends these two values; if `current_step` is the final step, the server allows changing the password. The endpoint also creates a full session. If the request encounters a network error, the client creates a new request and resends all data. Continuation links automatically consume tokens as soon as they are opened.

**Analysis requirements:**

1. Identify which data is being misused across identity, state, and authority roles.
2. Design how to establish continuation context, especially when the user lost their old device.
3. State the deadlines and security changes that must be re-checked before application.
4. Propose how to record results so retries after lost responses do not cause duplicate changes or sessions.
5. Design responses when the case has applied changes while notifications or revocations are still pending.

**Hint:** Move authorization state to the server, scope continuation token permissions, verify separate grants per operation, and distrust client-claimed steps. Bind command IDs to content and scope, record outcomes atomically with changes, and provide controlled receipt viewing. Page-open requests must not automatically execute security changes; post-recovery session issuance requires a separate decision.

## 16. Key Takeaways

Journey resumption means recovering permitted progress from authoritative state, accompanied by re-verifying still-valid trust. It does not mean restoring every right the old UI previously displayed.

Good design preserves valid results, re-requests only invalidated parts, and recognizes already-applied changes. Binding cases, continuation rights, evidence, grants, and command outcomes helps users return after interruptions without creating paths for account takeover, replay, or duplicate modifications.