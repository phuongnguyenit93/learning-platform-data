# Lifecycle state transition

## 1. Why is a state transition model needed?

An was onboarded into the organization and has an account awaiting activation. After completing enrollment conditions, the account opens. When An takes leave, the organization temporarily pauses access. An may return to work, change roles, or end the relationship with the organization.

If every change is an arbitrary edit to an `active` field, the system struggles to answer:

- Why was the account opened or blocked?
- Who is permitted to perform that change?
- Which conditions must hold true at change time?
- How must groups, roles, sessions, and application accounts be handled?
- If a stale event arrives late, what prevents it from reopening a disabled account?

**A lifecycle state transition is a controlled change from one lifecycle state to another when a valid event or request is accepted, required guard conditions are satisfied, and related actions are recorded or executed.**

In IAM, this model turns operations like activation, suspension, restoration, or account closure into decisions with clear semantics. A state transition does not merely mutate data; it defines which access capabilities must be created, retained, restricted, or revoked.

## 2. Components of a state transition

A basic model can be represented as:

```text
Current state
    + valid event or request
    + guard conditions satisfied
    → next state
    + decision record
    + actions requiring execution
```

Each component plays a distinct role:

| Component | Meaning | Example in IAM |
| --- | --- | --- |
| State | Current condition of managed object | Account awaiting activation |
| Event | Information that something occurred | HR source confirms relationship ended |
| Command | Request asking system to perform an action | Authorized party requests pausing an account |
| Guard | Condition that must hold true to accept transition | No active blocking holds remain before reopening |
| Transition | Rule defining which state can move to which state | From `pending` to `active` via activation action |
| Action | Change or job triggered by the decision | Block login, recompute permissions, dispatch requests to targets |
| Evidence | Information needed to reconcile why change was accepted | Source, version, approvals, and policy used |

The event "HR reports active employment" does not mean "clear all blocks and open all accounts." The system must still check which attributes that source is authoritative for, current state, and other conditions.

Similarly, a requester may ask to open an account without holding approval authority or sufficient evidence. Distinguish receiving a request from accepting a state transition.

## 3. First determine whose state is being modeled

### 3.1. Identities, relationships, and accounts can have different lifecycles

One person can have a stable internal identifier, an ended employee relationship, an active partner relationship, and multiple accounts serving distinct purposes.

With only a `person.active` field, the system could accidentally keep employee permissions because the person still holds a partner relationship. Conversely, ending one relationship should not erase subject history or corrupt other valid independent relationships.

Layers to distinguish include:

- Subject or internal identity profile.
- Relationships with each organization and participation scope.
- Accounts in IAM domains or specific applications.
- Authentication methods and recovery capabilities.
- Groups, roles, direct grants, and time-bound approvals.
- Sessions, tokens, and issued access capabilities.
- Processing requests and enforcement status at each target system.

Each layer needs an appropriate model. Never use a workflow status like `waiting_for_approval` to replace all account or relationship states.

### 3.2. Avoid creating a state for every condition combination

Combining account state with MFA status, proofing result, employment status, and provisioning progress explodes combinations rapidly. Labels like "active but lacking MFA and app A pending" are hard to manage and obscure accountability.

A clearer design stores dimensions separately and defines usage conditions:

```text
Permitted to perform action
    = lifecycle state permits
      and matching relationship is effective
      and no applicable blocking hold exists
      and authentication requirements are satisfied
      and authorization policy permits
```

This expression is a mental model, not a rigid formula for every system. It highlights that `active` does not automatically equal "allowed to do anything."

## 4. An illustrative account state machine

This section selects an employee account as the managed object. Names and meanings below are a learning model, not a mandatory convention across all IAM products.

| State | Meaning in model | Usability |
| --- | --- | --- |
| `pending` | Account exists yet activation conditions are incomplete | May access only limited onboarding functions if policy permits |
| `active` | Account is permitted to participate in access per policy | Still requires authentication and authorization per action |
| `suspended` | Account temporarily blocked, reviewable for resumed use | Disallows business access blocked by this state |
| `deactivated` | Account disabled per lifecycle decision | Cannot be used for access; reopening requires an accepted workflow |
| `archived` | Account kept for historical purposes in this model | No direct activation path in this illustrative state machine |

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Active: activate
    Pending --> Deactivated: cancel_or_end_eligibility
    Active --> Suspended: suspend
    Suspended --> Active: resume
    Active --> Deactivated: deactivate
    Suspended --> Deactivated: deactivate
    Deactivated --> Pending: request_reactivation
    Deactivated --> Archived: archive
    Archived --> [*]
```

Arrows depict paths eligible for consideration. Each arrow still requires guard conditions; the diagram never permits bypassing verification, timing, or authority.

In this model, reactivation from `deactivated` returns to `pending` for re-evaluation prior to activation. An organization may pick another workflow, yet must specify how current conditions are ensured. For `archived`, if policy permits returning workers, creating an account or re-establishing relationships requires a dedicated workflow rather than silently jumping defined transitions.

Retaining history and erasing data are two distinct issues. Being `archived` does not mean retaining all data forever, nor does it mean the record was physically purged.

## 5. State transition table and guard conditions

Diagrams are easy to read, while transition tables express exact conditions and effects of each path.

| From | Request or event | To | Primary guard conditions | Effects to consider |
| --- | --- | --- | --- | --- |
| `pending` | Activate | `active` | Eligible, enrollment conditions and auth factors meet policy, no applicable holds | Allow usage within scope, provision current permissions |
| `active` | Pause | `suspended` | Event from proper source or authorized request | Block relevant usage, handle sessions, notify targets |
| `suspended` | Resume use | `active` | Pause reason resolved, no other holds remain, current conditions still pass | Recompute permissions and allow new access per policy |
| `active` or `suspended` | Disable | `deactivated` | Valid lifecycle decision per source or authorized party | Revoke access capabilities, handle groups, roles, and targets |
| `deactivated` | Start reopen | `pending` | Permitted to start workflow per current relationship and policy | Re-evaluate identity, authentication, and permission plan; do not open business access yet |
| `deactivated` | Archive | `archived` | Closure conditions met, resources and applicable retention policy handled | Keep needed history, maintain no-access state |

### 5.1. Conditions must be verified at application time

An approval created yesterday may no longer suffice to open an account today. While waiting, the organizational relationship may end or a new security hold may appear.

Therefore, re-check relevant conditions when actually transitioning state. Approvals should bind to the reviewed account, organization, action, scope, and context—never acting as an unlimited pass to repeat the same action in the future.

### 5.2. Multiple blocking conditions require complete evaluation

HR may confirm An returned to work while security maintains a separate blocking hold. A new HR event must not automatically clear that hold.

An appropriate model stores each reason, accountable source, and resolution status separately. Reopening evaluates the aggregate of applicable conditions. Never let the last writer win simply by writing to a shared flag.

### 5.3. Transition rejection is not a technical error

A `resume` request when the account is already `deactivated` may simply be invalid for the current state. A failing source may leave insufficient data to evaluate. An unauthorized sender is a separate case.

Distinguishing causes chooses the right handling: initiate reopening workflow, wait for data, request approval, or reject. Never retry policy-rejected requests endlessly as though they were transient network errors.

## 6. Not every event changes lifecycle state

An transfers from Phoenix to Atlas while continuing normal work. The account can stay `active` while project permissions must change. This is a critical IAM event even though lifecycle state does not change.

It can be modeled as a state-preserving update operation or an explicitly defined self-transition. What matters is still verifying the source, applying policy, updating permissions, and recording history.

Similarly:

- Registering another MFA method does not necessarily change account state.
- Expiration of an administrative permission does not necessarily disable the work account.
- One failed authentication attempt does not automatically terminate employment.
- Changing email should not create a new subject or automatically alter permissions.

Events, attribute changes, permission changes, and lifecycle state transitions are related yet distinct. Good models change state only when the object's lifecycle meaning actually changes per defined rules.

## 7. Actions accompanying state transitions

### 7.1. Separate internal recording from external execution

Upon accepting deactivation, IAM can write the new state, reason, and decision in its store. Afterward, execute tasks such as:

- Blocking new logins or access capability issuance.
- Revoking or bounding sessions, tokens, and recovery paths per policy.
- Removing or ending related groups, roles, and permissions.
- Disabling accounts in target applications.
- Transferring resource ownership when needed.
- Logging notifications or action requests to accountable parties.

Tasks do not always finish in one atomic operation. If an application is down, the deactivation decision remains valid while enforcement progress at that target is marked incomplete.

### 7.2. Desired state differs from observed state

A reconciliation model may store:

```json
{
  "accountId": "acct_demo_018",
  "lifecycleState": "deactivated",
  "stateVersion": 24,
  "targetId": "project_portal_demo",
  "desiredAccessState": "blocked",
  "observedAccessState": "enabled",
  "operationStatus": "retry_pending"
}
```

This example is not a standard format. It shows an account has a new lifecycle decision while one target system has not reached desired state. Discrepancies must be visible and handled rather than hidden behind a generic "success" status.

An API response may confirm only receipt of the request. Depending on target capabilities, execution outcomes or appropriate reconciliation steps are needed to know true state. Moreover, every observation has a timestamp; a one-time check does not replace tracking subsequent changes.

### 7.3. Do not reverse safe decisions merely because effects failed

If disabling an account at one target fails, never flip the IAM account back to `active` to "roll back" for consistency. Keep the protective decision, apply suitable restriction measures, and keep resolving the discrepancy.

Similarly, when activation succeeds only partially, do not enable targets where old permissions remain uncleaned. Remediation must move toward current policy-compliant state rather than simply reverting everything to an earlier snapshot.

## 8. Timing, event ordering, and authoritative sources

### 8.1. Different timestamps carry distinct meanings

| Timestamp | Meaning |
| --- | --- |
| Event occurrence time | When the business event happened |
| Effective time | When the condition or change begins applying |
| Source emission time | When the source sent the info |
| IAM receipt time | When IAM received the info |
| Decision time | When IAM evaluated and accepted the transition |
| Enforcement confirmation time | When connected systems met requirements |

A late-arriving event may describe a change effective earlier. A pre-approved decision may apply only on a future date. Express time unambiguously with timezones or consistent conventions.

For scheduled changes, re-verify current conditions when execution time arrives. A scheduled job must never override a cancellation, termination event, or new blocking hold.

### 8.2. Receipt order is not business order

Suppose a source emits "An returned" and then emits a newer event "An's relationship ended." If network delivery causes the return event to arrive second, processing by receipt order can wrongly reopen the account.

Mechanisms such as source-record versioning, current source state lookups, or architecture-defined ordering rules are needed. Never use a self-reported timestamp from an untrusted party to overwrite newer decisions.

Version numbers hold meaning within their own scope. An HR record version cannot be compared directly against a security hold version from another source as if both shared one number sequence.

### 8.3. Distinguish identifier and version types

| Data | What it is used for | What it does not replace |
| --- | --- | --- |
| `eventId` | Identify an event for duplicate delivery handling | Does not indicate whether the event remains valid for current state |
| `sourceVersion` | Track change ordering within that source's scope | Not a global ordering across all sources |
| `stateVersion` | Detect concurrent changes to an internal object | Does not prove source data is accurate |
| `policyVersion` | Show which rules were used for the decision | Does not replace source evidence and authority |

Keeping these meanings distinct avoids mistakes like using an event with a new ID to apply an outdated business decision, or letting a high version number from an unauthoritative source erase a blocking hold.

## 9. Idempotency and concurrent changes

### 9.1. Receiving the same request again must be safe

Network errors can cause a request to be sent multiple times. The same decision must not create extra accounts, duplicate permissions, or execute unnecessary side effects on every retry.

The system can record request IDs and outcomes within the proper scope. If the same ID is resent with different content, reject as a conflict rather than silently reusing the old result for a new action.

Safe idempotent handling does not mean always re-applying target state. If an old activation request finished and the account was later deactivated, resending the old request must never reopen the account. It may only return or note the prior outcome as permitted by view rights.

### 9.2. Two requests must not arbitrarily overwrite each other

Someone is approving reopening an account while another system just added a blocking hold. If both read old state and write new state, the later write can wipe out the earlier one.

Mechanisms like version checks or appropriate locking within internal data are needed, alongside re-evaluation when state changes. Blocking reasons should be managed individually by source and authority rather than overwritten by a generic `enabled` flag.

### 9.3. Illustrative local processing flow

The pseudocode below focuses on a single decision and local records. `require` denotes a mandatory guard; if unmet, the transaction must abort without writing decision changes.

```text
handleLifecycleCommand(command, trustedActorContext):
    require actor may address this account and organization
    validate command identity, purpose and input

    begin local database transaction

    if this authorized command was already processed:
        finish transaction without applying it again
        return recordedResultWithCurrentStateInformation

    account = load account with concurrency protection
    require expected state version matches

    context = load current local relationship, holds and approval context
    transition = resolve transition(account.state, command.action)

    require transition exists
    require actor may perform this transition in this scope
    require transition guards pass for context and effective time

    update account state and increment stateVersion
    append transition decision and necessary audit references
    append required target operations to local outbox
    record command processing result

    commit local database transaction
    return decisionAcceptedWithTargetProgressPending
```

Writing the decision and outbound jobs in the same local transaction prevents changing state while losing track of enforcement work. Dispatchers and receivers must still handle retries and failures.

The pseudocode does not guarantee a shared transaction with HR sources or target applications. External data must be ingested and reconciled via suitable mechanisms; new changes must continue affecting decisions and access. That is the difference between protecting local updates and ensuring system-wide consistency.

## 10. Example: from suspension to deactivation

### 10.1. Context

An has an `active` account. The organization has an HR source managing employment relationships and a security source managing separate blocking holds. Versions below merely illustrate recorded changes on the internal object.

| Step | Event or request | State and handling |
| --- | --- | --- |
| 1 | An starts leave per valid source | Transition `active` to `suspended`, record decision, and emit blocking jobs |
| 2 | New security hold added | Stay `suspended`, record additional hold; lifecycle state name need not change |
| 3 | HR confirms An returned | Update relationship, yet do not accept `resume` while hold remains |
| 4 | Authorized party lifts security hold | Re-evaluate request against current conditions and permissions; do not just flip a flag |
| 5 | Before reopening finishes, An's relationship ends | Accept deactivation per source and policy, transition to `deactivated` |
| 6 | Old `resume` request is resent | Do not open account; stale request must not bypass newer state and decision |

### 10.2. Permissions and sessions must follow the decision

On suspension, the system does not merely swap state; it handles access capabilities within defined scope. On planned reopening, permissions compute from current duties rather than automatically restoring pre-leave privileges.

On deactivation, target jobs must reflect the latest decision. If an old reopen job sits in a queue, executors need a mechanism to detect it is no longer valid before applying, such as comparing versions or current desired state.

### 10.3. Discrepancy in one application must stay visible

Suppose the doc portal blocked access while the code repo failed due to a connection error. Lifecycle state in IAM remains `deactivated`; revocation progress must clearly note the code repo remains unconfirmed.

Continue restricting and remediating per system capabilities. Never cite the doc portal's success as proof all access ended, nor reopen IAM to mask the discrepancy.

## 11. Connection to authentication, authorization, and identity linking

### 11.1. Authentication and MFA do not override lifecycle

Someone may prove control of a password and MFA while the account stays blocked by lifecycle state. Successful authentication is never an authorization to bypass `suspended` or `deactivated`.

Upon activation or reopening, authentication methods must also meet policy. Revoked methods, used recovery codes, or potentially exposed secrets do not automatically become trusted again when the account moves to `active`.

### 11.2. RBAC, ABAC, and privileges

RBAC needs role updates aligned with relationships and duties. ABAC needs attributes with suitable provenance and freshness. Both can yield wrong results if stale lifecycle info remains in caches or un-updated replicas.

An `active` account is merely one input condition. Admin rights may require separate approvals, time limits, appropriate MFA, and auditing. State transitions must not violate least privilege or bundle all privileges into basic login rights.

### 11.3. SSO, OAuth/OIDC, and target applications

Blocking an account at the identity provider does not prove all applications destroyed local sessions or stopped accepting old tokens. Understand update mechanisms, status checks, and time bounds at each component.

Validated tokens or login responses do not replace an application's lifecycle policies. A first-login SSO provisioning flow must also never accidentally recreate access capabilities for a blocked subject.

Identifiers from issuers must map within exact scope. Never pick an account to transition solely from an email asserted by a sender, because emails can change, be shared, or be reassigned.

### 11.4. Workloads have their own state machines

Service accounts, automated jobs, and execution environments may also need states such as staged, active, blocked, or closed. Event sources are typically deployment systems, orchestrators, or workload managers rather than HR relationships.

Distinguish the accountable owner's lifecycle from the software's lifecycle. A resignation can trigger ownership transfer and checks on workload credentials and permissions, without dictating that every managed service share the person's state.

Core principles still apply: right object, right source, clear guards, safe retries, and impact verification at resources.

## 12. Auditing and operational accountability

A transition record should help answer:

- Which object and organization changed?
- What were the before and after states?
- Which event or request triggered the decision?
- Which person or service submitted, approved, and executed it?
- Which source, version, effective time, and policy were used?
- Which guard conditions were verified or caused rejection?
- Which actions completed, remain pending, or failed?

Raw sensitive evidence need not be copied into logs. Keep controlled references while protecting source data and restricting viewers by role. Never log passwords, OTPs, tokens, or authentication factor secrets in decision records.

Accountability must indicate who fixes bad source data, who resolves approvals, who owns connectors, and who handles targets failing to reach desired state. Technical permission to edit databases directly must never replace controlled decision workflows.

## 13. Monitoring transition quality

Useful indicators include:

- Latency from source to IAM receiving the event.
- Processing time and wait time caused by missing evidence or approvals.
- Latency until mandatory targets confirm desired state.
- Duplicate events, ignored stale events, and version conflicts.
- Requests rejected as invalid by state or authority.
- Drift between IAM decisions and observed state at targets.
- Confirmed cases of unintended reopenings or leftover old permissions.

Measure from business-meaningful timestamps. An event effective long ago that reached IAM late should not be counted as fast revocation merely because internal processing ran quickly.

API success rates alone cannot prove the entire lifecycle was enforced properly. Execution evidence, drift visibility, and the ability to explain past transitions are all required.

## 14. Common pitfalls

| Pitfall | Consequence | Appropriate design approach |
| --- | --- | --- |
| Assigning state directly from caller input | Bypasses transition paths, guards, and authority | Accept semantic actions, enforce rules server-side |
| Treating `active` as granting all permissions | Overly broad privilege grants | Evaluate relationship, authentication, and authorization per action |
| Using one flag for all blocking reasons | One source erases another source's block | Manage holds per scope of accountability |
| Checking only at approval time | Applying stale decision after newer changes | Re-evaluate relevant guards at execution time |
| Processing purely by receipt order | Stale events overwrite newer state | Use ordering, versioning, and reconciliation fit for the source |
| Retrying request re-executes action | Reactivates an account disabled afterward | Record processed requests and protect current state |
| Flipping state without tracking effects | Target permissions or accounts remain usable | Persist enforcement tasks and reconcile outcomes |
| Reverting state when one target fails | Drops protective decision to hide sync failure | Keep appropriate restriction and resolve drift coordinately |
| Equating archival with deletion | Retaining data too long or losing needed history | Govern data policies separately from access capability |

## 15. Questions to self-verify the model

1. Does the state describe a subject, relationship, account, or processing request?
2. Does every arrow in the diagram carry an explicit event, authority, and guard condition?
3. Are there cases like project transfers or permission expirations where lifecycle state stays unchanged?
4. Can two sources overwrite each other's blocking holds?
5. What happens if a reopen approval and a relationship-end event arrive close together?
6. Can an old request resent after a newer disablement reopen the account?
7. How does the server distinguish accepting a decision from enforcing it across all targets?
8. If only one target fails, which access paths persist and who handles them?
9. Where in the transition plan are stale sessions, tokens, and permissions handled?
10. Is there enough data to explain the current state and the decision chain behind it?

These questions test the semantics and enforceability of a state machine rather than merely checking whether the UI displays the right label.

## 16. Key takeaways

A lifecycle state transition is a conditional decision about lifecycle changes of the right object. Clarify states, events, authority, guard conditions, and resulting actions; never treat flipping a data flag as the whole workflow.

In IAM, decisions must coordinate with organizational relationships, authentication, MFA, sessions, permissions, and target systems. Properly handling ordering, duplicate events, concurrent changes, and enforcement drift prevents stale state from reviving revoked access while maintaining auditability across the entire identity lifecycle.
