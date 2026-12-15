# Dual control — Two-person control in break-glass access

## 1. Which decision does dual control protect?

**Dual control** is a mechanism requiring the authorized participation of at least two independent individuals at a defined control point so that no single individual can complete that sensitive action alone.

In emergency access (break-glass), the control point may be:

- Approving activation of emergency privileges.
- Unlocking the ability to use a credential.
- Authorizing a special administrative session.
- Activating a backup key or medium.
- Approving scope expansion or access extension.

It is crucial to specify **what the two people control**. Having two names on a record does not prove two people jointly controlled the privilege grant.

Example:

~~~text
An operator requests emergency access to a system.
An authorized independent person checks the scope and approves.
The system only grants access when both required participations are present.
~~~

This can serve as a two-person control model if policy clearly defines roles, independence, and the enforcement gate. If policy requires two independent approvers in addition to the operator, at least three individuals are needed in total.

The goal in PAM is to reduce unilateral use of emergency privileges, improve detection of incorrect scope, and establish clear accountability. Dual control does not eliminate collusion, replace MFA, or replace post-use privilege revocation.

## 2. Distinguishing dual control from similar mechanisms

| Mechanism | Question answered | What it does not automatically guarantee |
|---|---|---|
| MFA | Did the subject provide enough authentication factors? | That two independent people participated in the decision |
| Approval | Is there an authoritative decision for the request? | That the enforcement point actually requires enough people |
| Dual control | Is a single individual prevented from completing the sensitive action alone? | That subsequent uses need two people if design does not require it |
| Split knowledge | Each person only knows part of the needed secret or information | That the target system authenticates with multiple factors |
| Quorum m-of-n | Are at least m valid members out of n present? | That members are distinct individuals without verification |
| Post-use review | Were past activities examined? | That a second decision existed before granting privileges |

### 2.1. Two factors of one person are not two people

One person using a password and a security key is still one person. That may be MFA, but not dual control.

Conversely, two people agreeing does not mean the executing account was authenticated securely. Each person needs authentication suited to their role.

### 2.2. Two accounts are not necessarily two individuals

One person may hold two accounts, two roles, or two devices. If policy requires independent people, do not double-count the same individual merely because they signed in with two accounts.

Mapping accounts to individuals must rely on an authoritative identity governance source. Do not let users self-declare that two accounts belong to different people.

### 2.3. Splitting a password does not create MFA

Dividing a password into two parts held by two people can help control secret retrieval. Once recombined, the target system may still authenticate using a single password.

After one person learns the full password, subsequent uses might not require the other person. Therefore, disclosure, duration, revocation, and credential replacement must be managed by design.

Do not call every form of shared secret custody a cryptographic threshold mechanism. If a cryptographic mechanism is needed, use a properly designed and governed solution rather than inventing secret-splitting or combining algorithms.

## 3. Defining control gates before deployment

### 3.1. A process has multiple sensitive points

Example break-glass lifecycle:

~~~text
Request
    → approval
    → retrieve or unlock credential usage right
    → create session
    → execute actions
    → extend or expand
    → revoke
    → post-use review
~~~

Dual control can be placed at one or multiple steps, depending on risk.

If two people are only required to open a secret vault at the start of a shift, do not claim every subsequent checkout has two-person approval.

Similarly, a quorum to unlock a vault or activate a key does not constitute approval for each individual application access request.

### 3.2. Illustrative models

| Model | Controlled point | Limitations to recognize |
|---|---|---|
| Operator and one independent approver | Request activation or specific privilege | Must bind the decision to the exact scope |
| Two approvers besides the operator | High-risk privilege decision | Needs at least three individuals if role overlap is disallowed |
| Two media custodians | Retrieving or activating backup media | Does not control every action after media is opened |
| Quorum per release | Issuing a single privilege or credential | Must control retries, versions, and reuse |
| Live two-person monitoring | Observing actions for a defined period | Does not replace technical gates if operator can still act out of scope |

Models can be combined. Policy must state the actual assurance level rather than using a generic label to mask limitations.

### 3.3. Selecting control level by impact

A credential capable of administering an identity platform or changing PAM carries a different impact than a bounded restart task.

Consider:

- Resource scope.
- Ability to edit permissions or create new access paths.
- Whether the credential is disclosed.
- Duration and revocability.
- Observability at the target.
- Consequences of failing to restore the service in time.
- Likelihood the normal path was compromised rather than merely broken.

No single headcount or quorum model suits every situation.

## 4. Roles, authority, and independence

### 4.1. Clear role assignment

A model may include:

- **Operator:** needs privileges to handle the incident.
- **Decision authority:** reviews rationale and scope.
- **Media custodian:** manages retrieval of backup keys or secrets.
- **Incident coordinator:** confirms status and coordinates response.
- **Post-use reviewer:** reconciles actual use and closure conditions.

Not every role must always be a separate individual. However, prohibited combinations must be defined and enforced.

For example, if an approver independent from the operator is required, the operator also being the system owner does not permit them to approve their own request.

### 4.2. Verify authority over the target resource

Approvers need authority covering the system, privilege type, and risk level involved.

An application owner is not automatically authorized to approve changing an IdP policy. Physical key holders are not automatically authorized to decide all access merely because they can retrieve media.

Custodian roles and risk-approval roles may differ.

### 4.3. Delegation must not break independence

Delegations should have clear scope, duration, and basis. The delegate must still satisfy non-conflict rules with the operator.

One person must not be counted twice via their primary role and a delegated role when two individuals are required.

When recording evidence, store the actual decision-maker along with the delegation link. Do not record it as though the delegator participated directly.

### 4.4. System administrators can also create bypasses

If a PAM administrator can:

- Edit the required number of approvers.
- Add themselves to eligible groups.
- Read every secret directly.
- Bypass the release gate.
- Delete or alter evidence.

then they can nullify dual control.

Examine configuration privileges, storage access, encryption keys, backups, runners, and direct paths to targets. Having a “two-person approval” screen does not prove one individual cannot bypass it.

## 5. Decision scope must be specific and versioned

### 5.1. Two people must agree on the exact same content

A decision should bind to:

- Request ID and revision.
- Operator.
- Resources and environment.
- Action or role.
- Credential or privilege set released.
- Access method.
- Time window.
- Monitoring and post-use handling conditions.
- Applicable policy.

If the first person approves restarting a service while the second views a request for full cluster administrator, those two decisions cannot sum to quorum for a shared scope.

### 5.2. Request modifications must be handled

Example:

~~~text
Revision 1:
    one system, one action, 20 minutes

Revision 2:
    add system, add privileges, or extend time
~~~

A decision on revision 1 does not automatically apply to revision 2.

Request revisions and a canonical representation can be used to detect changes. A content hash can assist verification, but it does not replace approver authentication, authority checks, or record protection.

Handling for scope-narrowing changes must also be defined. Do not assume two differently named roles have a strict subset relationship.

### 5.3. Sufficient info to decide without revealing secrets

Approvers need to see privileges and impact, not passwords or private keys.

A screen showing only an “Approve emergency” button does not support sound assessment. Records should show why the normal path is unusable, which resources need recovery, and closure limits.

Do not put secrets into comments so two people can “confirm the right password.”

### 5.4. Late approval does not automatically extend the window

If the proposed window ends at 02:20 and the final approver approves at 02:05, access only remains for the valid remaining time unless a new decision changes the window.

Do not re-add the entire duration from the moment quorum is reached. If the validity interval has passed, do not activate the stale request.

## 6. Privileged access issuance flow with dual control

~~~mermaid
flowchart TD
    A[Create scoped and versioned emergency request] --> B[Authenticate operator and resolve authority route]
    B --> C[Collect required independent decisions]
    C --> D{Enough people, right roles, same revision?}
    D -- Not yet --> E[Hold pending, deny, or expire per policy]
    D -- Yes --> F[Re-evaluate status before release]
    F --> G{Still valid and within window?}
    G -- No --> E
    G -- Yes --> H[Issue bounded emergency session or privilege]
    H --> I[Monitor actions and any scope changes]
    I --> J[Revoke and verify across enforcement points]
    J --> K[Post-use review and restore readiness]
~~~

### 6.1. Distinguish approved from provisioned

A request achieving enough approvals does not prove privileges have been granted.

Distinguish states such as:

| Illustrative state | Meaning |
|---|---|
| PENDING_CONTROL | Required participation not yet met |
| READY_FOR_RELEASE | Decision conditions met; not yet claiming access granted |
| ACTIVE | Privilege or session created and valid |
| RELEASE_OUTCOME_UNKNOWN | Unknown whether release operation completed |
| REVOCATION_PENDING | Revocation requested but not yet verified complete |
| ACCESS_ENDED | Access terminated per evidence |
| REVIEW_PENDING | Post-use review or administrative cleanup remains |
| CLOSED | Record closure conditions met |

An implementation may use different state names or models. The key is not collapsing decision, provisioning, revocation, and post-use review into one success flag.

### 6.2. Re-checking before release

Between approval and use, the following may occur:

- Operator account gets locked.
- Approver or delegation no longer meets policy criteria.
- Request is canceled.
- Resource or privilege changes.
- Window expires.
- Emergency policy changes.
- New risk signals appear.

Re-verify applicability of prior decisions before granting access. Historical evidence must still be retained even if no longer valid for the current activation.

### 6.3. Concurrency handling

Two people may approve nearly simultaneously, or one may approve right as the request is canceled.

Systems need consistency mechanisms such as optimistic version checks or proper transactions to:

- Avoid double-counting the same decision.
- Avoid summing decisions across different revisions.
- Avoid granting access from a canceled request.
- Avoid creating unintended multiple releases.
- Avoid letting retries inflate participant counts.

Decisions must be evaluated server-side from authenticated identities. A client-sent `approved=true` field is not evidence.

### 6.4. Release timeouts require reconciliation

A service may have granted privileges while the response was lost. Do not assume “nothing was granted” and issue duplicate privileges.

Keep operation IDs, reconcile actual state, and use suitable idempotency controls. Do not store secrets in logs or retry records merely for replay convenience.

Uncertain outcomes must be tracked until resolved to a clear state.

## 7. Quorum and availability during incidents

### 7.1. The m-of-n model

For example, policy might allow two out of three assigned participants. This preserves operational capability when one person is absent.

Define:

- Who constitutes n and which roles they hold.
- Which decision or step m applies to.
- Whether distinct roles are required.
- Whether separation from the operator is required.
- How alternates are added or revoked.
- How denials affect the outcome.

Meeting headcount alone is not sufficient authority. Two media custodians do not replace an accountable decision owner if policy requires that role.

### 7.2. Prepare realistic alternates

Backup lists must consider shifts, contact times, and ability to use required tools.

Two people at the same site or relying on the same device may not help in certain outages. However, geographic distribution must accompany training and tool management; a name on a list does not prove ability to participate.

### 7.3. Do not rely entirely on the failing component

A break-glass path for an IdP outage fails if both participants must sign in through that failing IdP.

Similarly:

- Runbooks stored only in an inaccessible portal.
- All media retrievable only from the failing vault.
- Notification channels requiring the affected identity system.
- Alternates lacking valid devices or authenticators.

Analyze dependencies by scenario and drill them. Not every dependency must be eliminated, but know which failures each path covers.

### 7.4. Timeout does not automatically become approval

Response SLAs can trigger reminders or escalate to authorized alternates. They do not turn an incomplete vote into quorum.

If requirements cannot be met in extreme cases, use only an organizationally pre-authorized exception route. Do not silently drop m from two to one just to keep the request moving.

## 8. Dual custody and offline media

### 8.1. Media retrieval procedure

In some scenarios, backup credentials or devices are held offline.

The procedure must define:

- Who may request.
- Who holds and hands over.
- How the recipient is verified.
- Preconditions before handover.
- Which media may be retrieved.
- Timestamp, purpose, and witnesses per policy.
- Post-use return or replacement process.

A tamper seal or lockbox helps detect and control physical access. It does not prevent copying once opened.

### 8.2. After a secret is reconstructed or disclosed

Once one person knows the full credential, requiring a second person during the previous retrieval does not stop reuse.

Design one or more suitable controls:

- Single-use credentials where truly supported by the system.
- Enforced time limits.
- Rotating or revoking the secret post-use.
- Blocking out-of-scope access paths.
- Managing remaining active sessions.
- Verifying the new backup copy is updated and usable.

Do not merely ask users to confirm “I forgot the password.”

### 8.3. Unlocking control differs from per-action control

Two people may jointly unlock a device or safe, leaving the vault open for a period.

Clearly state who may do what during that window. If individual checkouts require no further quorum, do not describe every checkout as dual-controlled.

This applies to cryptographic keys too: quorum to activate a key is not per-operation content approval.

### 8.4. Offline evidence

If central tools are down, controlled temporary records can be used and reconciled after recovery.

Preserve accurate timestamps, actors, media, and scope. Post-use review must not be recorded as prior approval.

If using a shared technical account, document the accountability limit: handover records may link the user, while the target system may only authenticate the shared account.

## 9. Emergency exceptions and understaffed situations

### 9.1. Pre-plan rather than improvising

An organization may define extraordinary cases needing a route different from standard dual control. That route needs authority basis, criteria, scope, duration, and compensating measures.

For instance, an emergency policy might let a designated individual trigger a very narrow recovery task when no alternate can be reached, with mandatory alerts and post-use review.

If only one person participated at release time, record it accurately as a one-person exception under an authorized route. Do not count a later reviewer as the second person who controlled the earlier release.

### 9.2. Do not invent an unauthorized route

Urgency does not confer authority to alter quorum, disable controls, or use credentials outside policy.

If people are unavailable, escalate to coordination or designated authority. Pending states and reasons must remain visible rather than masked by a false “approved” result.

### 9.3. Exceptions must be closed out

Post-use checks must cover:

- Actual scope and duration.
- Disclosed credentials.
- Remaining sessions and privileges.
- Temporary configuration changes.
- Missing evidence.
- Readiness state of backup paths.

Repeated exception use may indicate on-call staffing gaps, overly rigid procedures, or poor dependency design. Fix root causes instead of letting exceptions become daily operations.

## 10. Revocation and readiness restoration

### 10.1. Two-person approval does not auto-expire privileges

Dual control governs the decision or usage gate. PAM must still enforce the lifecycle:

- Block new sessions on expiry.
- Handle active sessions per policy.
- Revoke entitlements.
- Handle tokens, certificates, or credentials.
- Verify on target systems.
- Track revocation failures.

An `end_at` field in a record does not close every session by itself.

### 10.2. Password changes do not replace session handling

A new credential prevents fresh sign-ins with the old secret, yet open sessions may persist.

Identify active layers and terminate them where needed. Do not close the record solely because the vault shows “rotation succeeded.”

### 10.3. Second person's role after use

Depending on policy, an independent person may confirm:

- Privileges were revoked.
- New backup credentials are under management.
- Media was returned and works.
- No out-of-scope changes occurred.
- Evidence is linked.

This is a closure or post-use control. It complements pre-use gates without replacing them.

### 10.4. Do not forget the next incident

After rotating secrets or replacing media, verify the backup path still works. Updating the target while forgetting the backup copy can cause the next emergency to fail.

Testing must stay within authorized scope and avoid exposing secrets in logs or test records.

## 11. Illustrative policy and logic

The configuration below expresses intent only, not a PAM product's syntax. This model requires two independent approvers in addition to the operator:

~~~yaml
break_glass_dual_control:
  profile: "critical-system-recovery"

  participants:
    operator_must_be_eligible: true
    required_approvers: 2
    approvers_must_be_distinct_people: true
    approvers_must_differ_from_operator: true
    authority_scope_must_match: true

  decisions:
    bind_to_request_revision: true
    bind_to_target_action_and_window: true
    revalidate_before_release: true
    repeated_submission_does_not_add_a_vote: true

  release:
    no_release_before_required_control: true
    bounded_access_required: true
    uncertain_outcome_requires_reconciliation: true

  timeout:
    action: "escalate-to-authorized-alternate"
    automatic_quorum_reduction: false

  closure:
    verify_revocation: true
    manage_disclosed_secrets: true
    restore_emergency_readiness: true
    independent_review_required: true

  evidence:
    record_actual_people_and_authority: true
    record_secrets: false
~~~

If an organization selects an operator plus one independent approver, accurately describe that model rather than copying the numbers above.

Pseudocode:

~~~text
evaluate_release(request_id, expected_revision):
    request = load_current_request(request_id)
    require(request.revision == expected_revision)
    require(request.is_active)
    require(request.operator_is_eligible)
    require(request.access_window_is_valid_now)

    decisions = load_decisions_for_same_request_revision(request)
    valid = validate_authority_scope_freshness_and_delegation(decisions)

    people = resolve_distinct_authoritative_people(valid)
    require(people.meet_required_roles)
    require(people.meet_required_count)
    require(people.satisfy_separation_from_operator)

    require(request.scope_and_control_profile_have_not_changed)
    require(current_risk_and_authentication_conditions_are_met)

    reserve_release_consistently_for_this_request()
    release_bounded_access_or_record_uncertain_outcome()
    track_access_until_revocation_is_verified()
~~~

Checking and reservation must handle concurrency properly for the architecture. Do not write a loop counting records and granting access if records can duplicate, mutate, or belong to accounts of the same individual.

## 12. Evidence and monitoring

### 12.1. Proving who participated and when

A sound record should link:

| Category | Useful data |
|---|---|
| Request | ID, revision, operator, reason, and incident |
| Scope | Resources, action or role, method, and window |
| Authority | Role, assignment source, delegation, and applicable conditions |
| Decisions | Actual participants, timestamps, content, and outcomes |
| Control | Profile, required headcount, independence check results |
| Release | Timestamp, operation ID, entitlement, lease, or related sessions |
| Usage | Log references or corresponding recordings |
| Closure | Revocation, credential handling, exceptions, and post-use review |

Do not store passwords, OTPs, PINs, private keys, or reusable tokens in records. Approvers need decision context, not secrets.

### 12.2. Do not rewrite history to match current state

If an approver changes roles, old records must still reflect who decided and their authority basis at that time.

If a decision is invalidated for a new activation per policy, keep the re-evaluation event too. Do not overwrite the original person's name with an alternate's.

### 12.3. Signals warranting investigation

- Same individual counted multiple times.
- Operator acting in a prohibited role.
- Quorum or approval group altered right before release.
- Release occurring before requirements are met.
- Multiple requests with differing content reusing an old decision.
- Sessions or credentials used outside the window.
- Direct path usage bypassing the release gate.
- Repeated one-person exceptions.
- Release occurred without usage or revocation evidence.
- Access exists at target while control plane logged failure.

Do not measure approval speed alone. Also track scope quality, invalid-authority blocks, revocation lag, and evidence gaps.

## 13. Scenario: restoring a service with emergency privileges

A critical service fails. The normal approval path cannot meet the handling timeframe, while a break-glass path has been prepared.

Policy in this situation requires an operator and one authorized independent approver.

### 13.1. Initial request

The operator creates the request:

~~~text
Incident: INC-5271
Resource: service-instance-02
Privilege: defined recovery task
Window: 02:00–02:20
Operator: engineer-17
Emergency profile: service-recovery
~~~

The approver sees why the normal path is unusable, the task scope, and closure conditions. They authenticate and decide on the exact revision.

If the approver finishes at 02:05, the request only keeps its valid window until 02:20. The system does not automatically shift expiry to 02:25.

### 13.2. Scope change

Mid-task, the operator discovers an additional host and configuration-edit privileges are needed.

This is no longer the original content. Update or create a request per policy, obtain an appropriately scoped decision, and re-verify before granting additional access.

Saying “emergency was already approved” does not cover every newly arising action.

### 13.3. Closure

Once handling finishes:

1. Temporary sessions and privileges are terminated.
2. Disclosed credentials are handled if applicable.
3. Outcomes on targets are verified.
4. Actions are reconciled against the request.
5. An independent party performs closure checks per policy.
6. The record is closed once conditions are met, not merely when the service comes back up.

If revocation fails, status must show work remains pending. The service returning to normal does not prove emergency access has ended.

## 14. Drills and verification criteria

Drills should cover both incident usability and blocking a single person from doing everything alone. Execute within authorized scope with a recovery plan.

| Test case | Expected result |
|---|---|
| Only one decision when two required | No release |
| One person using two accounts | Not counted as two individuals |
| Operator self-approving in disallowed model | Blocked |
| Approver lacking authority over target | Decision not counted |
| Expired delegation | Old delegation not used |
| Two decisions across two revisions | Cannot combine into quorum |
| Request alters privilege or resource post-approval | Old decision not reused out of scope |
| One person submits same decision repeatedly | Does not inflate votes or releases |
| Approval and cancellation happen nearly simultaneously | Does not grant access from invalidated state |
| Quorum reached after window ends | Stale request not activated |
| Timeout during release | Reconciled with no unintended duplicate grants |
| Admin edits quorum or approval group | Authority control, history, and monitoring enforced |
| Primary vault or IdP fails | Backup path works per designed scenario |
| Insufficient people within SLA | Escalates validly; does not auto-lower quorum |
| Offline secret opened | Reuse, rotation, or revocation managed per policy |
| Quorum only unlocks vault | Does not falsely report every checkout as dual-controlled |
| Expiry while session remains open | Access and session handled per documented mechanism |
| Revocation fails | Record not closed as completed |
| End of drill | Media and backup path ready for next time |
| Evidence audit | Right people, timestamps, scope, and no exposed secrets |

Dual control is effective when one individual truly cannot bypass a defined sensitive gate alone. In break-glass, that must pair with clear authority, decisions bound to identical scope, survivability during incidents, and verified revocation procedures after privileges have been used.
