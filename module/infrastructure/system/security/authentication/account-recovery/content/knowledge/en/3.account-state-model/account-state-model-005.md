# Compromised Account State

In the **Account State Model** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, the **compromised account state** is a state indicating that the system has sufficient grounds under policy to treat an account as compromised. This state must have concrete meaning for access permissions, credentials, login sessions, and recovery workflows; a warning label in the UI does not create that protection.

When a user loses a password, MFA, passkey, or authentication device, it may simply be a loss of sign-in capability. Yet someone else could also be holding a session, have changed contact channels, or have enrolled a new factor. The state model must distinguish these situations to help the account owner return while preventing the recovery flow from reinforcing an adversary's access.

## 1. Learning Objectives

After this lesson, you can:

- Explain the meaning of the `COMPROMISED` state and distinguish it from suspicion, login lockouts, suspension, and active recovery.
- Separate security posture from account lifecycle, containment progress, and individual recovery transaction states.
- Identify changes to permissions, sessions, and credentials when an account is marked compromised.
- Describe state transition conditions, duplicate event handling, and how to prevent stale recovery decisions from remaining valid.
- Define criteria for closing an incident and returning the account to an appropriate operating mode.

## 2. Compromised Means More Than Just a Leaked Password

An account is compromised when an unauthorized party has gained the ability to use or modify part of the account's control. The scope may lie in passwords, authenticators, recovery channels, login sessions, or permissions granted to integrated applications.

Examples include:

- A password was stolen and used for unauthorized access.
- A session cookie or refresh token was stolen, while the password and MFA remain unchanged.
- An attacker used an existing session to register their own passkey.
- A recovery email channel was changed without authorization, creating a path back into the account.
- Administrative permissions or integration credentials were created during the takeover window.

In design, `COMPROMISED` is a **security operations decision** based on recorded grounds, not an assertion that the system knows every action the adversary took. Known scope, remaining unknowns, and the decision rationale must be stored separately.

For example, if only one stolen session has been confirmed, do not record it as though every authentication key were proven leaked. However, that session's potential impact may require the service to contain more broadly than just the secrets confirmed lost.

### Losing a Factor and Account Takeover Are Two Different Issues

A user forgetting a password or losing a device does not automatically mean someone else took over the account. Conversely, a user still signing in normally does not prove the account is uncompromised: an adversary may hold another session.

Therefore, state must be based on appropriate events and grounds rather than inferred from whether the user can currently sign in.

## 3. Distinguishing Closely Related States

| Concept | Meaning | What must not be assumed |
| --- | --- | --- |
| `NORMAL` | No open security posture requiring special handling mode in the model | No undetected attack exists |
| `SUSPECTED` | Indicators exist that require investigation or additional checks | Takeover is confirmed or full lock must trigger automatically |
| `COMPROMISED` | Sufficient grounds under policy exist to treat as compromised | Full scope is known, containment is complete, or recovery is finished |
| Temporary login lockout | Mechanism restricting login attempts or access for a given duration or condition | Password was leaked or the account is safe after lock expiration |
| Account suspension | Restriction under lifecycle or service policy | Suspension can be lifted automatically just because the user completed recovery |
| Recovering | An access-recovery workflow is underway | Account is definitely compromised or requester is fully verified |
| Contained | Restriction measures have been applied covering the required scope | Root cause is resolved and full permissions can be re-issued |

An account can simultaneously exist in the `ACTIVE` lifecycle, have security posture `COMPROMISED`, face restricted permissions, and have an open recovery case. This is not a contradiction; the fields describe different dimensions.

If only a single `status` field is used, teams easily write flawed rules like "once recovery completes, set `ACTIVE`," accidentally clearing both security restrictions and business suspensions.

## 4. Separating State Model Dimensions

An illustrative model can separate the following components:

| State dimension | Question answered | Example values |
| --- | --- | --- |
| Account lifecycle | Is the account still allowed to exist and operate service-wise? | `ACTIVE`, `SUSPENDED`, `DELETED` |
| Security posture | At what level is the system assessing the account? | `NORMAL`, `SUSPECTED`, `COMPROMISED` |
| Incident progress | Is it investigating, containing, recovering, or closed? | `TRIAGE`, `CONTAINING`, `CONTAINED`, `RECOVERING`, `RESOLVED` |
| Access mode | Which groups of actions are currently accepted? | `STANDARD`, `RESTRICTED`, `RECOVERY_ONLY` |
| Recovery transaction | How far has a specific request progressed? | `REQUESTED`, `PROVING`, `AUTHORIZED`, `COMPLETED`, `CANCELLED` |
| Credential or session state | Is a specific method or access right still valid? | `VALID`, `SUSPECTED`, `REVOKED`, `REPLACED` |

Names are lesson design choices, not a mandatory enum set. Dimensions are also not wholly independent: rules are needed to forbid invalid combinations. For example, a deleted account must not become active again merely because a recovery transaction reports completion.

A state snapshot might look like:

```text
AccountSecuritySnapshot
  account_id: account_example_05
  lifecycle: ACTIVE
  security_posture: COMPROMISED
  incident_ref: incident_example_09
  incident_phase: CONTAINING
  access_mode: RECOVERY_ONLY
  security_version: 51
  session_epoch: 9
  detected_at: server_recorded_time
  compromise_scope: SESSION_AND_UNRECOGNIZED_AUTHENTICATOR
```

In the example, the account still exists yet is being contained and may only use controlled incident-handling and recovery paths. `detected_at` is when the system detected or recorded it; it is not necessarily when the compromise began. If an estimated start time exists, store it separately alongside the estimate's confidence.

`security_version` helps detect decisions based on stale security context. `session_epoch` can be used to invalidate sessions from previous generations if session-accepting points enforce this check. The two fields serve different purposes and do not necessarily increment together on every event.

## 5. What Permits Transitioning to COMPROMISED?

### 5.1. Distinguishing Signals, Grounds, and Decisions

A new IP, unfamiliar device, or authentication failure is a signal. Depending on context, it may lead to additional checks or investigation. Such a signal alone usually does not fully establish account takeover.

Stronger grounds may include investigation results confirming a stolen session, unauthorized factor changes corroborated through an appropriate workflow, or a security event whose origin and content suffice to apply compromised-account handling policy.

There is no universal threshold for every service. Policy must specify:

- Which event types and sources are used for evaluation.
- Which conditions create only suspicion, and which permit immediate containment.
- Account impact and corresponding restriction scope.
- Who or which component makes the decision, along with the rationale to record.

### 5.2. User Reports Need a Separate Handling Path

Users must be able to report incidents even when unable to sign in. However, a public request containing only an email should not implicitly carry authority to revoke all sessions or lock the target account.

Reports can be accepted, channel trust assessed, and further signals cross-checked to choose actions per policy. For situations requiring urgent intervention, restriction mechanisms must still consider the risk of adversaries using false reports to disrupt victims.

Someone still holding a valid session can provide useful grounds, yet that session itself may lie within the compromised scope. Permission to report, permission to request recovery, and permission to lift restrictions must be kept distinct.

### 5.3. Record Known Scope and Unknown Scope Explicitly

Incident records should describe affected objects: which sessions, factors, channels, security changes, and time ranges are under review. "Unknown" is a useful information state that should not be hidden behind a generic label.

If it is unknown whether the adversary added another passkey, incident closure criteria must address that gap. Changing only the password and assuming everything else is intact can leave a persistent backdoor.

## 6. Lifecycle of Handling a Compromised Account

The following diagram is a projection of security posture and incident progress, not a recommendation to collapse all dimensions into one enum:

```mermaid
stateDiagram-v2
    state "NORMAL / no open incident" as N
    state "SUSPECTED / under evaluation" as S
    state "COMPROMISED / CONTAINING" as C1
    state "COMPROMISED / CONTAINED" as C2
    state "COMPROMISED / RECOVERING" as R
    state "NORMAL / incident RESOLVED" as D

    [*] --> N
    N --> S: Signals needing evaluation
    S --> N: Insufficient grounds, close evaluation
    N --> C1: Sufficient grounds per policy
    S --> C1: Confirmed need to treat as compromised
    C1 --> C2: Required containment scope completed
    C2 --> R: Controlled recovery started
    R --> C1: New unauthorized access path detected
    R --> D: Incident closure conditions met
    D --> S: New signals arise
    D --> C1: New incident with sufficient grounds arises
```

Steps may execute quickly or take longer depending on the system. Crucially, state must reflect what has been executed, not merely the intent to execute.

- **`CONTAINING`:** applying restriction and revocation measures; there may still be unconfirmed enforcement points.
- **`CONTAINED`:** required containment scope achieved, yet insufficient conditions to restore full permissions.
- **`RECOVERING`:** verifying recovery rights and fixing affected components.
- **`RESOLVED`:** closure conditions met and outcomes recorded; incident history remains retained per policy.

If incident scope expands after containment, the system must loop back to handle the new parts. Do not leave `CONTAINED` fixed while an unrevoked independent credential was just discovered.

### State Transitions Must Have Conditions

| State transition | Required condition | Impacts to consider |
| --- | --- | --- |
| `NORMAL` to `SUSPECTED` | Appropriate signals and evaluation decision | Additional checks, monitoring, or risk-based restrictions |
| `NORMAL` or `SUSPECTED` to `COMPROMISED` | Grounds and authorized actor per policy | Create or attach incident, restrict permissions, revoke related access |
| `CONTAINING` to `CONTAINED` | Measures applied across required scope | Record what was invalidated and what still depends on external systems |
| `CONTAINED` to `RECOVERING` | Appropriate recovery path opened under control | Issue limited recovery permissions; do not default to full-privilege sessions |
| `RECOVERING` to incident closure | Criteria met for actor, credentials, sessions, and remaining paths | Re-evaluate access rights based on current lifecycle and policy |
| In-progress to re-evaluation | New grounds or changed security constraints | Cancel stale related decisions, contain further, or require new evidence |

One completed password reset transaction does not mean the entire incident transitions to `RESOLVED`. The transaction and the incident have different goals, scopes, and lifecycles.

## 7. COMPROMISED State Must Alter Effective Permissions

When an account is compromised, technically valid credentials may belong to the adversary. Thus, checking a token signature or a matching password is insufficient to allow an action.

Permission criteria can be described as:

```text
Allow action =
  valid credential or recovery grant
  AND account lifecycle permits
  AND security mode permits this action
  AND permission scope meets requirement
  AND corresponding verification or review conditions remain valid
```

The table below illustrates a policy choosing `RECOVERY_ONLY` mode during an incident. This is an example to clarify state semantics; each service must define specific policies for its model.

| Action group | When account is COMPROMISED under the example policy |
| --- | --- |
| Submit incident report or help request | Controlled intake path with anti-abuse and data-disclosure protection |
| Normal sign-in | Do not automatically grant full-privilege session merely because credential matches |
| Use old session to read private data | Rejected if session is revoked or current mode forbids access |
| Provide evidence in recovery flow | Permitted within transaction scope, with server-side checks |
| Change email or add authenticator via normal settings API | Blocked; if change is needed, must go through separately reviewed recovery action |
| Create API keys, grant admin permissions, change payout recipient | Blocked until corresponding policy criteria are met |
| View detailed investigation findings | Provided only to actors with appropriate permissions and verification level |
| Complete factor replacement in a valid recovery transaction | Permitted for the exact action, exact account, and exact security context |

Not only the web UI needs to enforce policy. APIs, mobile apps, legacy endpoints, background jobs acting with user privileges, and token-accepting services also need appropriate checkpoints.

A hidden settings page whose endpoint still accepts email-change requests is an enforcement gap, even if the UI correctly displays the compromised state.

## 8. Containing Sessions and Credentials Within Incident Scope

### 8.1. Avoid Treating Password Change as Revoking All Access

Changing a password can block future sign-ins using the old password. It does not automatically destroy session cookies, refresh tokens, self-contained access tokens, API keys, or passkeys the adversary added earlier.

Catalog the relevant access paths:

- Active login sessions and devices holding sessions.
- Refresh tokens and ongoing ability to mint access tokens.
- Enrolled authenticators, including recently added or replaced factors.
- Still-valid recovery tokens and decisions.
- Integration credentials or app permissions linked to the compromise window.
- Admin privileges or permission changes potentially created without authorization.

Not every item is always revoked identically. Policy must weigh evidence, impact, and the adversary's ability to maintain persistence. For integration credentials, business impact and safe rotation mechanisms must also be considered.

### 8.2. Clarifying Session Epoch Validity

If a session carries `session_epoch = 8` while the account has moved to generation `9`, the system can reject the old session. This works only if session-accepting points actually compare against sufficiently fresh account state.

For self-contained access tokens, checking signatures and expirations does not detect that the session epoch has changed. You need state checks, revocation mechanisms, or lifetimes with defined exposure windows. Caching can introduce revocation latency; that latency must be understood and controlled.

After closing the incident, never decrement the session epoch to revive old sessions. Both the account owner and the adversary may hold credentials from that generation. New access must be granted under a new decision.

### 8.3. Distinguishing Local Restrictions from External System Revocation

If an application uses an external identity provider or multiple token-accepting services, updating one local database row does not guarantee old permissions are blocked everywhere.

While external revocation is underway, the state may remain `CONTAINING`. The system needs to record execution outcomes, retry safely, and reconcile. For sensitive actions, local enforcement points may need to deny based on incident state before remote revocation finishes.

Do not report "signed out everywhere" merely because a job was enqueued. Enqueuing expresses execution intent; confirming effectiveness requires mechanisms suited to the architecture.

## 9. Recording State and Effects Consistently

The pseudocode below illustrates the initial transition to `COMPROMISED`, with a policy revoking all existing sessions. Local changes can be written in one transaction; external system operations require separate durable execution mechanisms.

```text
handle_first_compromise_event(trusted_event):
    verify_event_source_and_actor_permissions(trusted_event)
    determine_target_account_and_policy(trusted_event)

    begin database transaction
        lock account row

        if trusted_event.id was already applied:
            return recorded result without new effects

        assert account.security_posture in [NORMAL, SUSPECTED]
        assert event_has_required_basis_for_policy(trusted_event)

        create incident with reason and known scope
        account.security_posture = COMPROMISED
        account.incident_phase = CONTAINING
        account.access_mode = RECOVERY_ONLY
        account.security_version += 1
        account.session_epoch += 1

        revoke locally managed refresh credentials under policy
        invalidate affected preexisting recovery permissions
        record audit event without secrets
        enqueue remote revocation and notification in outbox
        record trusted_event.id as applied
    commit database transaction
```

The snippet highlights these points:

- Event source and actor permissions must be verified. Do not let clients self-submit `security_posture = NORMAL` or call a generic state-change API unconditionally.
- Restriction state, security milestones, and execution info must be written consistently. Do not return a success response before committing required data.
- Duplicate events must not keep incrementing session epochs or recreating incidents. Deduplicate using durable data and appropriate concurrency handling.
- If the account is already `COMPROMISED`, new grounds go through an incident-update path. That path assesses newly uncovered scope needing containment rather than ignoring all post-initial events or mechanically restarting everything.
- Outbox prevents losing revocation or notification intent when post-commit failures occur. Consumers must tolerate event redelivery and record execution outcomes.

Paths writing to the same account need consistent locking or versioning rules. If factor changes and compromise marking can race, the final state must never leave an old decision able to bypass new restrictions.

## 10. Preventing Stale Recovery Grants from Overriding New State

Suppose a recovery transaction was approved while the account was at `security_version = 50`. Before the requester completes it, the system confirms an incident and increments the version to `51`. The old transaction must not proceed merely because the token is still valid and unexpired.

At completion time, verify:

1. Whether the transaction is still in a completable state.
2. Whether the granted permission matches the target account and exact action.
3. Whether expiration and revocation status are still valid.
4. Whether current security context still matches the earlier decision.
5. Whether additional conditions for compromised accounts have been satisfied.

If relevant context changed, the decision must be cancelled or re-evaluated per policy. That does not necessarily mean all old evidence is worthless; it means completion permission must be re-evaluated with the new information.

Similarly, a sensitive API might read the account in a normal state and then slowly write a change after an incident has already opened. The write point needs version checks or appropriate serialization, not merely reliance on a check at the start of the request.

There is no need to increment security version solely for an operational note that does not affect permission criteria. Clearly define which changes to credentials, channels, permissions, and incidents invalidate existing decisions.

## 11. Criteria for Closing the Compromised State

Do not define closure criteria with a sentence like "user changed password successfully." Identify which control paths were affected and what proves they no longer allow the adversary to maintain access within the handled scope.

| Condition group | Questions to answer before closing |
| --- | --- |
| Recoverer's authority | Has the party being re-granted access satisfied a verification path suited to the account and action? |
| Affected credentials | Have passwords, authenticators, or secrets identified as involved been replaced, removed, or revoked per policy? |
| Sessions and token-issuing capability | Has old access been handled across the required scope; do enforcement points reflect effective state? |
| Recovery channels | Do future-use channels have trustworthy bindings; have unauthorized changes been addressed? |
| Other persistence mechanisms | Have unfamiliar passkeys, API credentials, app permissions, or role changes been reviewed? |
| Incident status | Are there new detections, incomplete containments, or other incidents preventing restoration? |
| Outcome and monitoring | Are decision records, required notifications, and handling mechanisms in place if unauthorized access persists? |

### 11.1. Remediating Root Cause Within Verifiable Scope

If a mailbox was the compromised vector, simply sending another email and receiving a reply does not prove the mailbox is no longer compromised. If a device is malware-infected, creating a new secret on that exact device may result in the new secret being stolen too.

Services cannot always observe the security state of external devices or mailboxes. State limitations clearly and choose appropriate handling: other evidence, a grounded re-established channel, support steps, or temporary policy restrictions. Never record "root cause eliminated" from a step whose conclusion the system cannot verify.

### 11.2. Restoring Permissions Under Current Lifecycle and Assurance Level

Closing a security incident does not automatically lift a business suspension, change organization roles, or restore deleted accounts. Final access permissions must be recomputed from current conditions.

New sessions are created only when an appropriate authorization decision exists. Do not turn a limited recovery session into a full-privilege session merely because incident progress was set to `RESOLVED`.

If policy restricts certain sensitive actions post-recovery, clearly document the scope, removal conditions, and re-evaluation time. Do not use a vague state that leaves users restricted indefinitely with no path to resolution.

### 11.3. Timeouts Do Not Mean the Incident Is Over

An expired recovery token can turn a transaction `EXPIRED`; it does not automatically transition an account from `COMPROMISED` to `NORMAL`. Likewise, seeing no new alerts for a few days does not prove the adversary lost all access paths.

Timers can trigger reminders, re-evaluations, or end a scoped restriction that was explicitly defined. Closing the incident still requires grounded criteria, not just a scheduled state-reset job.

### 11.4. If the Initial Conclusion Was a False Positive

After investigation, initial grounds may turn out to be wrong or no longer support a compromise conclusion. In that case, an authorized actor can adjust state per workflow, record the reason, and retain decision history.

Do not restore validity to revoked tokens or decrement security versions to revert to an old snapshot. Instead, issue new permissions when conditions are met. Correcting a conclusion and reviving old secrets are two different things.

## 12. End-to-End Example: Adversary Adds Passkey from Stolen Session

Suppose Huong's account has a password, TOTP, and several active sessions. An adversary steals one session; via an inadequately controlled settings path, they register an additional passkey. Subsequent internal review confirms this change was unauthorized and tied to the stolen session.

This is a confirmed premise in the example. Merely seeing a new passkey in a real system does not by itself prove it belongs to an adversary.

| Time | Event | Implications for state and permissions |
| --- | --- | --- |
| T0 | Account has `security_version = 50`, `session_epoch = 8` | An older recovery request was approved in this context |
| T1 | System confirms incident per policy | Moves to `COMPROMISED / CONTAINING`, restricts rights, increments version to `51` and epoch to `9` |
| T2 | Adversary reuses an epoch `8` session | Enforcement point denies per revocation policy, even if session credential is not naturally expired |
| T3 | Old recovery request sends completion command | Decision at version `50` must not bypass new context; must be cancelled or re-evaluated |
| T4 | Huong goes through recovery path suited to the incident | Granted limited rights for specific action, not full account permissions by default |
| T5 | Password changed, yet unfamiliar passkey unhandled | Incident has not met closure criteria; adversary may still retain an access path |
| T6 | Related access paths handled and closure criteria met | Close incident, recompute permissions, and issue new sessions per current policy |

At T5, a UI message saying "password reset successful" may be completely accurate, yet the account is still ineligible to return to normal mode. A sound state model accurately represents both facts.

Permission changes during the compromise window must also be examined. If the adversary created an API key or granted a role to another account, deleting the unfamiliar passkey may not eliminate all persistence mechanisms. Investigating and reverting such changes must rest on evidence to avoid blindly undoing legitimate user changes.

## 13. Operational Situations Prone to State Corruption

### 13.1. Late-Arriving Revocation Jobs

A revocation job might be redelivered after the user has completed recovery. The job must carry the incident reference, target credential scope or session epoch, and information needed to act on the exact context.

If only a generic "revoke all sessions whenever run" command is stored, a delayed job can revoke newly and legitimately issued sessions. If an external service supports only blanket revocation, the workflow must sequence execution and confirmation before returning access, or handle that impact explicitly.

An old response must also not automatically mark `CONTAINED` or `RESOLVED` for a new incident. State transitions must check incident ID, version, and current conditions rather than assuming every success result remains applicable.

### 13.2. Some Services Have Not Received the New State

If service A rejects old sessions while service B still uses an un-updated cache, an adversary can go through B. The model must identify which points must enforce restrictions, propagation delays, and how to handle inability to read sufficiently fresh state.

For sensitive operations, lacking mandatory decision info should not default to allow. Operations can be deferred or routed through another designed check while keeping appropriate help features available.

### 13.3. Support Staff Removing Restrictions Directly

An "unlock" button that modifies only `access_mode` can restore full rights while security posture remains `COMPROMISED`. Conversely, changing only a status label while forgetting to handle sessions also yields inconsistent state.

Support operations should be conditional business actions: recording grounds, verifying handler authority, checking scope, and logging. For privileged cases, services may require dual-control review per policy.

Never treat an employee answering a call or requester urgency as grounds to drop all controls automatically. Also never ask users to paste passwords, OTPs, or recovery codes into chat for staff to enter on their behalf.

### 13.4. Fixing Only the First Incident When Others Exist

If the system allows multiple investigation cases or incidents linked to one account, closing one case is insufficient to return state to normal. Remaining conditions blocking restoration must be evaluated.

A design using one active incident reference needs rules to merge or link new detections. A multi-case design needs rules to aggregate security posture and effective restrictions. Both must prevent an old decision from accidentally closing a new incident.

## 14. Logs, Notifications, and State Tracking

Every significant state transition should record:

- Related account and incident via internal references.
- Before state, after state, and server-recorded timestamp.
- Event source, deciding actor, reason code, and applied policy.
- Security version, revocation scope, and related execution outcomes.
- Conditions still missing before containment or recovery is considered complete.

Do not log tokens, cookies, OTPs, passwords, or secret-bearing recovery URLs. Investigation details and personal data require access limits and appropriate retention periods.

User notifications should distinguish "report received," "access currently restricted," "factor replacement completed," and "incident closed." Report only actual results, especially when revocations across multiple systems are still pending.

Alert channels must be selected based on pre-change context and current trust levels. If a channel may have been compromised, sending a notice to it is insufficient as the sole verification mechanism to close an incident.

Useful metrics include time from detection to effective restriction, pending revocation points, time to complete recovery, false-positive rate, and cases where unauthorized access persists post-recovery. They help spot when the model records a state yet actual enforcement lags behind.

## 15. Invariants to Preserve in the Model

1. Unproven recovery requests or reports do not automatically grant arbitrary authority to lock other accounts.
2. A `COMPROMISED` account must not retain normal rights solely because a credential or token has a valid signature.
3. Changing a password does not automatically close an incident whose scope exceeds the password.
4. A completion decision must match the security version and state at the point the change takes effect.
5. Duplicate events and late-arriving outcomes do not mint extra rights, revive old sessions, or accidentally close new incidents.
6. `CONTAINED` reflects achieved containment scope; `RESOLVED` reflects met closure criteria.
7. Closing an incident does not lift independent account lifecycle restrictions and does not restore revoked credentials.
8. Recovery flows still provide a controlled continuation path for the account owner, along with clear information on missing steps.

The compromised account state has value when it links detection grounds to real restrictions, remediation progress, and restoration criteria. When state dimensions are clearly separated and transitions are controlled, the system can both isolate adversaries and help account owners regain access on a grounded basis.
