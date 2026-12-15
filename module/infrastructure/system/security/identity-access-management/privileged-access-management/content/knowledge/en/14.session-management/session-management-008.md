# Session approval state

## 1. What does session approval state mean?

Session approval state describes the status of a request to use a privileged session in a Privileged Access Management (PAM) system. Status indicates whether the request is awaiting a decision, has satisfied approval conditions, was denied, canceled, expired, or revoked under a defined model.

An "Approved" label alone is insufficient to allow opening a session in every circumstance. The beneficiary may have been disabled, the activation window may have expired, the grant may have been consumed, or recording requirements may be unmet. Current conditions must still be verified at the enforcement point.

For example, an engineer is approved for a 20-minute production database diagnostic session. That decision does not permit switching to a write-capable account, opening more sessions than allowed, or continuing past the actual entitlement expiry. State must bind to specific request content and enforceable bounds.

This lesson belongs to the Session management chapter, focusing on administrative accounts, service identities, and sensitive infrastructure. The goal is managing approval state to support least privilege, JIT/JEA, vault-mediated credential usage, session monitoring, and evidence for auditing and incident response.

State names, diagrams, and payloads in this lesson are reference models, not APIs or default rules of any specific PAM product.

## 2. Separating three related lifecycles

Never use a single status column to represent both approval and live session activity.

| Lifecycle | Primary question | Illustrative states |
|---|---|---|
| Approval request | How was this content decided? | `PENDING`, `APPROVED`, `DENIED`, `CANCELLED`, `EXPIRED`, `REVOKED` |
| Grant or activation right | Can a session still start, and under what scope? | `AVAILABLE`, `RESERVED`, `CONSUMED`, `EXPIRED`, `REVOKED` |
| Actual session | Has the access path actually opened and stopped? | `STARTING`, `ACTIVE`, `START_FAILED`, `STOP_REQUESTED`, `CLOSED`, `UNKNOWN` |

A request may be approved with no session yet. A grant may be reserved while the broker connects to the target. A session may await termination confirmation even though revocation was already stored.

Decision history also differs from current state. "Approved by two approvers at 09:03" remains a true historical event even after privileges are revoked at 09:09. Never delete or edit old records to pretend approval never happened; append a revocation event and update impacted state portions.

In this lesson, `EXPIRED` on an approved request can signify expiration of the window to start a new session. Ending an already-open session is governed separately in its lease or enforcement entitlement. Therefore, define each expiration type's semantics to avoid misleading generic labels.

## 3. Request state model

### 3.1. Base states

| State | Meaning in reference model | Can it open a session on its own? |
|---|---|---|
| `DRAFT` | Content not yet submitted to decision flow | No |
| `PENDING` | Awaiting sufficient decisions and policy conditions | No |
| `APPROVED` | Approval conditions met for exact content version | Must still check grant, time, and context |
| `DENIED` | Denial rule took effect | No |
| `CANCELLED` | Request canceled per authorized rights | No |
| `EXPIRED` | Wait limit or activation validity expired per defined limit type | Cannot start new sessions from expired request |
| `REVOKED` | Active approval revoked per procedure | No; linked sessions need separate handling |

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING: Submit valid request
    DRAFT --> CANCELLED: Cancel draft
    PENDING --> APPROVED: Decisions and conditions met
    PENDING --> DENIED: Denial rule takes effect
    PENDING --> CANCELLED: Authorized cancellation
    PENDING --> EXPIRED: Wait limit expired
    APPROVED --> REVOKED: Revoked while still valid
    APPROVED --> EXPIRED: Activation window expired
```

The diagram describes the lifecycle of one request version. It excludes `ACTIVE` because `ACTIVE` belongs to the actual session. Products may use different names, but must preserve clear meanings and transition conditions.

### 3.2. Transitions require authority and conditions

| Transition | Authorized party per policy | Key conditions |
|---|---|---|
| `DRAFT -> PENDING` | Requester or delegated agent | Valid content, submission rights, normalized scope |
| `PENDING -> APPROVED` | Decision aggregation service | Sufficient valid votes, matching rules, not expired |
| `PENDING -> DENIED` | Service per valid denial decision | Valid authority and policy denial semantics |
| `PENDING -> CANCELLED` | Requester or authorized role | No terminal state finalized yet, conflict protection |
| `PENDING -> EXPIRED` | System timing mechanism | Server-side expiration, never based on client clock |
| `APPROVED -> REVOKED` | Subject with revocation rights | Valid request, reason, and impact scope |
| `APPROVED -> EXPIRED` | Timing mechanism or validity check | Defined new-start window elapsed |

Terminal states of a version do not revert to `PENDING` or `APPROVED` when stale notifications arrive. To request again, create a new request or version and evaluate current permissions.

If the activation window expired while a valid running session remains, a revocation command must still affect that session's grant or lease. Do not resurrect an expired request state to execute revocation, and never skip a running session simply because the original request can no longer open new sessions.

## 4. Approved content must be bound

Approval state is meaningful only when the exact approved content is known.

| Attribute group | Content to bind |
|---|---|
| Identity | Initiator, beneficiary, subject type, and tenant |
| Target | Resource ID, environment, account, or target role template |
| Task | Protocol, privilege limits, permitted commands or action groups |
| Time | Wait limit, activation window, duration, and absolute cutoff if any |
| Usage count | Activation count and created session scope |
| Evidence | Recording requirements, policy reference, and mandatory obligations |
| Business context | Justification, incident, or change reference checked per policy |

Once submitted for approval, authorization-defining parts should be immutable per version. Changing resource, beneficiary, role, time window, or task scope requires re-evaluation via a new version or request. Votes for an older version must not carry over to a broader scope.

Resource IDs, ownership relationships, and security attributes must be verified server-side. Never let callers swap a production tag for test to qualify for lighter rules. Digests of canonicalized content can support binding, but do not replace authoritative data sources and permission checks.

## 5. Approval votes and finalization rules

### 5.1. Counting distinct humans and groups accurately

A request may require both a resource owner and an on-call security approver, or a quorum within designated groups. Policy must specify counts, roles, independence conditions, and the effect of a denial vote.

Do not count button clicks as distinct approvers. One person holding two accounts or belonging to two groups does not automatically satisfy an independent two-person requirement. Proper identity mapping and conflict checks against both initiator and beneficiary are required.

Each decision binds to actor, tenant, request reference, content version, timestamp, and authority basis. Where delegation exists, record both the acting person and delegation scope. Never check only a generic `approver` tag while ignoring resource, environment, and task type.

### 5.2. Rules to define upfront

| Rule | Question to answer |
|---|---|
| Quorum | How many valid identities and which groups are needed? |
| Self-approval | Who is disqualified as requester, beneficiary, or conflicted party? |
| Denial | Does a single vote veto, or is a different aggregation rule needed? |
| Finalization | Finalize immediately upon quorum, or wait for a window or mandatory group? |
| Changing or withdrawing votes | Allowed while `PENDING`, and how recorded as events? |
| Authority changes | How do prior votes count if an approver changes roles or policy changes? |
| Policy auto-approval | Which tasks need no human votes and what basis must be logged? |

If vote changes are allowed while pending, keep history via new events and recompute the active vote set; never delete trails. Once finalized, safe intervention typically requires a separate revocation command with its own rights, rather than editing an old vote to silently flip results.

Automated decisions must explicitly be recorded as policy-driven with policy version and evaluation context. Never invent a fake actor pretending a human approved it. Where human approval is required, timeouts or lack of response never turn into approval.

## 6. From `APPROVED` to session-start rights

### 6.1. Checks at activation time

When the beneficiary starts a session, the broker or enforcement point must verify:

1. Caller identity, beneficiary, and tenant are authenticated and properly bound to the grant.
2. Request version, resource scope, account or role, and task match approved content.
3. Active status still permits use, unrevoked, and within the activation window.
4. Usage count, device posture, authentication assurance, and current policy meet requirements.
5. Mandatory conditions such as recording, connectors, and session bounds can be enforced.

An approval usually binds an account or role and privilege scope, not a promise to reuse a stale password copy. If credentials rotated while account and scope remained unchanged, the broker must use the currently permitted version per vault design and record the version actually used. Where designs pin credential versions, target validity and rights must still be checked.

Signed grant tokens protect payload integrity under a key model, yet do not solve instant revocation or usage-count enforcement on their own. State checks or equivalent enforcement mechanisms are required; a previously signed message does not guarantee rights remain current.

### 6.2. Distinguishing time limits

| Limit | What does it govern? |
|---|---|
| Decision wait limit | Until when can the request still finalize approval? |
| Earliest activation time | From when can a session start? |
| Activation deadline | After when can no new session start? |
| Maximum session duration | How long can each activation run from its defined start milestone? |
| Absolute entitlement cutoff | After when must active usage also stop? |

Define duration start milestones server-side. For example, if activation acceptance is chosen as the start milestone, connection setup time counts inside that budget. Never let reconnects or heartbeats reset the clock.

An illustrative formula is:

```text
session_deadline = min(
    activation_accepted_at + session_max_duration,
    absolute_access_deadline,
    other applicable enforceable entitlement limits
)
```

Activation deadlines do not automatically belong in this formula if they only bound start times. If an organization wants all activity to stop at that timestamp too, bind it as an actual entitlement cutoff rather than just a request label.

Time must be evaluated using a suitably trusted server-side source. A periodic worker lagging behind in updating an `EXPIRED` label must never allow bypassing expiry checks in decision or session-start APIs.

### 6.3. Single-use grants and retries

For grants allowing only one activation, a flow can follow:

```text
AVAILABLE -> RESERVED -> CONSUMED
    |           |
    +-> EXPIRED +-> handle coordinated activation outcome
```

Reserving the grant and recording the activation ID must be atomic. If two tabs or two brokers open simultaneously, only one activation may receive usage rights. Valid retries under the same key must attach to that operation, never spawn an extra session.

If it is unknown whether the target created a session, hold an unknown state and reconcile by activation or session reference. Never flip the grant back to `AVAILABLE` just because the client timed out. Where targets lack idempotent creation and reconciliation, record that limitation and provide handling procedures before claiming duplicate sessions cannot occur.

If a startup fails unambiguously, policy must specify whether usage count was consumed or retries remain within the same activation. A fresh activation needs current authorization, never auto-reissued simply because the request still reads `APPROVED`.

## 7. Atomic state transitions and concurrency handling

### 7.1. Conditions at the commit point

Receiving decisions, evaluating quorum, and updating state must be coordinated so two conflicting results never become active simultaneously. Row locks or revision-conditioned updates with suitable store constraints can be used.

The pseudocode below illustrates controlling a new command:

```text
apply_decision(principal, request_ref, version, command, expected_revision):
    verify_caller_and_tenant(principal)

    transaction:
        request = lock_authorized_request(request_ref, version)
        require request.revision == expected_revision
        require command_is_allowed_in_current_state(request, command)
        require server_time_is_within_decision_window(request)
        require approver_authority_and_separation_rules_hold(principal, request)
        append_validated_decision_event(command)
        next_state = reduce_using_current_policy_and_effective_decisions(request)
        persist_state_and_advance_revision(next_state)
        append_audit_and_outbox_without_secret()
    commit
```

Time limits and state conditions must hold at commit time under system semantics. A decision submitted by a client before expiration that reaches processing afterward must not count as valid solely from client timestamps.

Retries need idempotency keys bound to actor, tenant, request version, and command content. Same key with same command can return the stored outcome under appropriate read rights; never add another vote. Same key with different content must be handled as a conflict, never altering a recorded decision's meaning.

### 7.2. Races requiring explicit handling

| Race | Required rule |
|---|---|
| Two approvers act simultaneously | Recompute from persisted valid votes rather than adding client counters |
| Approval and expiration | Check time at commit point; never let delayed jobs reopen requests |
| Cancellation and approval | Only one valid transition from current state; other receives clear outcome |
| Quorum met concurrently with denial | Apply defined finalization, veto, and ordering rules |
| Revocation and session start | Atomic grant control; handle sessions already created or in flight |
| Policy changes while request pending | Specify conditions requiring re-evaluation; never silently keep broader old scope |

If designing immediate finalization upon quorum, a denial arriving afterward cannot count as a vote inside `PENDING`. Return current state and, if authorized, use a separate revocation command. If an organization requires any veto within a window to take effect, design a commit phase or corresponding revocation mechanism rather than relying on network ordering.

### 7.3. Stale events must never resurrect privileges

Queues and notifications can duplicate or reorder messages. Attaching event IDs, request versions, and state revisions helps detect stale data. Receivers must still check authoritative source and state upon execution.

An old `APPROVED` event arriving after `REVOKED` must never issue new grants or open sessions. Never treat receiving an email, webhook, or caller-asserted version number as authority to bypass live checks.

## 8. Revocation, active sessions, and renewal

### 8.1. Revocation is a decision; session closure is an enforcement outcome

Upon a valid revocation command, block new activations and locate linked grants, activations, leases, or sessions. Scope must follow authoritative references, not just a target account name potentially shared by multiple people.

If revocation persists before the grant receives usage rights, activation attempts must be denied. If activation was already accepted beforehand, a connection may be initializing or active; handle that branch via state checks and appropriate termination commands.

```text
Revocation decision recorded
    -> block new activations
    -> mark impacted grant or lease
    -> send and verify stop request at enforcement point
    -> confirm per-session outcomes
    -> reconcile related privileges and credentials per policy
```

An asynchronous event alone does not guarantee instant revocation. Designs must specify detection latency, state or lease checking, disconnected behavior, and where termination executes. Brokers must never treat old grants as indefinitely valid when mandatory conditions cannot be verified.

Once stop is requested but unconfirmed, states like `STOP_REQUESTED` or `UNKNOWN` are required. Never mark `CLOSED` simply because an API acknowledged the command or the user's browser disappeared.

### 8.2. Real privileges can outlive one connection

Closing transport does not end all background processes, scheduled tasks, or previously issued tokens. Execution models must match session and task types, with authorized privilege cleanup or termination scope. Never use a shared account name to kill batches of unrelated work.

Similarly, revoking a PAM grant does not invalidate a password the user already retrieved. Where credential exposure is possible or policy dictates, perform rotation, target-side revocation, and bypass-path control. Never assume deleting a grant erased all secret copies.

Least privilege and JEA shrink what privileges can arise inside a session. Recording and auditing assist traceability, but do not replace enforcing task and time limits at the broker, agent, or target system.

### 8.3. Renewal does not inherit infinite approval

An active session needs extension via a decision with explicit scope and duration. Designs may use a session-linked renewal request or a new request while preserving prior entitlement history.

While renewal is pending, existing rights extend only to the current deadline. Never switch an `ACTIVE` session to `PENDING` and let it run unbounded, nor push deadlines forward on every heartbeat or reconnect.

If a renewal request is denied, prior rights can run until the original deadline unless policy issues a separate revocation decision. Denying future rights and revoking current rights are two distinct effects that must be represented clearly.

Changing resources, beneficiaries, accounts, or privilege scopes must not hide under "time extension". Re-evaluate content; if enforcement points cannot apply changes safely within the same session, require a newly authorized session. Never silently expand privileges merely because the initial session was approved.

## 9. Infrastructure failures and state presentation

### 9.1. Do not misclassify operational errors as policy denials

| Failure or condition | State to reflect |
|---|---|
| Notification delivery fails | Request keeps true decision state; notification failure tracked separately |
| User loses response after clicking approve | Re-read authoritative result by request and idempotency key |
| Approved, but mandatory recording unavailable | Approval keeps history; activation blocked or queued per policy |
| Vault fails to issue credential | Activation fails or waits; never flips approval votes to `DENIED` |
| Unclear if target created session | Activation requires reconciliation; never auto-reissues single-use grant |
| Projection or UI shows stale data | Show freshness, refresh state; action APIs still verify live state |
| Expiration worker has not run yet | Privileges still expire in real time at enforcement points |
| Policy cannot be verified | Do not execute actions needing that condition per policy; never auto-approve |

`DENIED` should represent a business or policy denial outcome in the model, not a catch-all label for every network error. This distinction tells responders whether to reapply, fix infrastructure, or reconcile a potentially created session.

Where break-glass exists, it requires a separate privilege path with identity, reason, duration, scope, and evidence. Never alter a denied or expired request to `APPROVED` to disguise exception usage. Timeouts never auto-create emergency privileges.

### 9.2. UI must accurately show what users can do

A screen may display concurrently:

- Request decision: which group is pending, approved, or why it ended within permitted viewing scope.
- Activation validity: start window, remaining usage count, and verifiable conditions.
- Session state: unstarted, starting, active, stopping, or confirmed closed.
- Effective entitlement cutoff and renewal request status if present.

For example, "Privileges revoked, awaiting session closure confirmation" communicates reality more accurately than a green `APPROVED` badge next to an active session. Nor show only "Expired" if it misleads users into assuming an already-open valid session definitely closed when that cutoff only governed new starts.

Approve, cancel, start, revoke, and renew buttons appear per UI knowledge, yet servers must re-verify. Notification links must never execute decisions merely by being opened or prefetched; users must authenticate and act through protected flows.

Justifications, approver identities, and metadata can be sensitive. Read permission for one tenant's status must not allow probing another tenant's request IDs or reading out-of-scope decision data.

## 10. Example: two approvers for a diagnostic session

Suppose an engineer requests a production diagnostic session. Policy requires a service owner and an on-call security approver as two independent identities, neither being the initiator nor beneficiary. The request allows one activation, diagnostic role, and mandatory recording.

Defined milestones:

| Milestone | Illustrative value |
|---|---|
| Request submitted | 09:00 |
| Service owner approves | 09:02 |
| Security on-call approves | 09:03 |
| Activation window | From 09:03, before 09:10 |
| Maximum duration | 20 minutes from activation acceptance |
| Absolute entitlement cutoff | 09:25 |

After the 09:02 vote, status remains `PENDING` because a mandatory group is missing. After the 09:03 vote, the service finalizes `APPROVED` and creates activation capability per policy. Resending the same approval command neither adds a third vote nor increases allowed session starts.

### 10.1. Branch without revocation

The engineer activates at 09:08. If all checks pass, the deadline is the earlier of 09:28 and 09:25, namely 09:25. At 09:10, the request no longer permits new starts, yet the already-accepted session holds a lease with deadline 09:25 in this model.

A fresh start attempt at 09:10 or later must be rejected under the "before 09:10" rule. Never rely on whether the UI updated to `EXPIRED`. Reconnects neither grant another 20 minutes nor open an independent activation past the single-use limit.

### 10.2. Branch with revocation at 09:09

In another branch, an authorized actor revokes at 09:09. The service stores the decision, blocks new starts, marks the grant or lease, and instructs the broker to end the session. Illustrative state while awaiting confirmation may be:

```json
{
  "tenant_ref": "tenant-payments",
  "request_ref": "request-diag-241",
  "request_version": 1,
  "request_state": "REVOKED",
  "state_revision": 8,
  "grant_ref": "grant-diag-241",
  "grant_state": "REVOKED",
  "activation_ref": "activation-diag-241",
  "session_ref": "session-diag-241",
  "session_state": "STOP_REQUESTED",
  "lease_revoked": true,
  "last_transition_reason": "AUTHORIZED_REVOCATION"
}
```

This is synthetic metadata, not a product API, and contains no usable grant tokens or credentials. It expresses that privileges were revoked while closure confirmation remains unverified. Only once termination evidence matches enforcement scope does the session move to `CLOSED`.

The two earlier approval votes remain preserved in history. Revocation neither turns them into denial votes, erases approvers, nor guarantees tasks outside connection scope stopped on their own.

### 10.3. Scope change while pending

If before finalization the engineer changes the role from diagnostic to write-capable admin, the new content must be re-evaluated and re-approved. Votes on the prior version must not combine into the new version toward quorum. If changed after a grant existed, the old grant must not open the new scope.

## 11. Evidence and state observability

An audit trail must link request reference, content version, policy, each vote, before/after states, grant, activation, and actual session. Never save only a final `approved_by` field and discard prior decisions and changes.

Useful fields include:

- System-managed event ID, tenant, request reference, request version, and state revision.
- Acting actor, identity type, authority or delegation basis, server-side timestamp.
- Command or decision, prior and new state, reason code, and command acceptance or rejection result.
- Policy version, bound content, and related timing conditions.
- Grant, activation, session, and recording references where relevant.
- Revocation enforcement outcomes, stop requests, closure confirmations, or unknown states.

Protect history from unauthorized edits or deletion per chosen storage and admin-privilege models. UI projections need reconciliation against authoritative state or history. An audit log editable by broadly privileged users does not become immutable evidence merely by being named audit.

Do not log credentials, vault secrets, usable grant tokens, or supplemental authentication material. Request justifications and session contents can also be sensitive; read permissions for status, decisions, and recordings need exact scoping.

Monitor wait times by group, requests nearing expiry, conflict-rejected commands, failed activations, delayed events, and sessions awaiting closure post-revocation. Separate approval-denial rates from session-start failure rates to distinguish authorization issues from operational issues.

"Revocation recorded" differs from "session confirmed closed". When reporting handling times, state which milestone is measured. Metrics stopping at command dispatch cannot prove real privilege-cessation latency.

## 12. State verification matrix

Run using lab identities, resources, and credentials within authorized scope. Inspect both persisted state and enforcement-point outcomes, not just UI labels.

| Scenario | Required behavior | Evidence to inspect |
|---|---|---|
| One vote present, mandatory group missing | Stays `PENDING`; no activation rights issued | Valid vote set and evaluation rules |
| One person using two accounts or two roles | Does not satisfy two-independent-person rule | Identity mapping and conflict checks |
| Requester or beneficiary self-approves | Handled per separation-of-duties rules | Server decision and actual actor |
| Client resends identical approval command | Does not add vote or alter recorded content | Idempotency key and persisted events |
| Same key with different command payload | Detects conflict; never rewrites decision meaning | Bound payload and outcome |
| Two approvers vote concurrently | One consistent aggregated state | Revision, votes, and commit-point rules |
| Competing approval and denial | Applies defined finalization or veto rule | Valid ordering, command outcome, and history |
| Decision processed after deadline | Does not approve solely from client send time | Server time and transaction conditions |
| Canceled/denied finalized; stale approve event arrives | Does not reopen terminal state | State revision and validity checks |
| Content changed after receiving votes | Old votes not reused for new scope | Request version and decision binding |
| Two tabs redeem single-use grant | Does not create two new activations past limit | Reservation record, idempotency key, and target session |
| Response lost during session creation | Does not automatically return grant to available | Pending operation and target reconciliation outcome |
| Mandatory recording unready | Blocks activation per policy; no fake business decision | Separate approval and activation states |
| Vault or target network fails post-approval | Preserves decision history; logs operational error at activation | Request, grant, and session-open outcome |
| Revoked before redeeming grant | Does not open new session | Ordering at authoritative source and broker decision |
| Revoked after activation accepted | Blocks new opens; handles creating or active sessions | Lease, stop request, and enforcement outcome |
| Close command unconfirmed by target | Does not assert `CLOSED` | Pending/unknown state and target evidence |
| Start window expired while old session holds valid lease | No new starts; old session follows actual cutoff | Both deadlines and session state |
| Renewal pending when old deadline hits | Does not auto-extend via heartbeat or pending request | Old deadline, new decision, and enforcement |
| Tenant A user accesses B's request or grant | Cannot read or execute outside rights | Tenant/object checks and non-leaking responses |

For races between revocation and activation, test both commit orders plus cases where the target created a session before the broker got a response. For timing, use simulatable clocks in lab to test exact boundaries; never alter production clocks to test.

An API test pass does not prove target sessions stopped or credentials cannot be used directly. Inspect enforcement points, bypass paths, and out-of-session rights per design scope. Unobserved portions must be documented as limits rather than turned into speculative passes.

## 13. Acceptance criteria

Use the following checklist for session approval state design:

- [ ] Each state has clear meaning, authorized actors, transition conditions, and terminal states.
- [ ] Request, grant, activation, and actual session are separated; decision history is never altered to mask revocations or operational errors.
- [ ] Authorization-defining content is version-bound; scope changes require re-evaluation.
- [ ] Quorum, separation of duties, delegation, veto rights, and finalization timing are defined.
- [ ] Valid votes are verified by identity and authority, not counting clicks or accounts as independent humans.
- [ ] Concurrency controls and idempotency prevent duplicate decisions, silent overwrites, or reopening terminal states.
- [ ] Wait limits, activation windows, session durations, and absolute privilege cutoffs have distinct semantics enforced server-side.
- [ ] Activation points recheck scope, grant, usage count, policy, and mandatory conditions.
- [ ] Activation handles unknown outcomes and reconciliation; never assumes exactly-once across multiple systems via local transactions alone.
- [ ] Revocation has an execution and confirmation path; latency, disconnects, and out-of-session tasks are stated explicitly.
- [ ] Renewals neither auto-extend current rights nor disguise role/resource changes under a time request.
- [ ] Events, projections, UIs, and notifications cannot bypass authoritative state sources.
- [ ] Audits, recording references, and enforcement outcomes are linked without storing secrets or usable grant tokens.
- [ ] Break-glass and all exceptions have separate records and scopes, never rewriting history as normal approvals.

When only the decision is confirmed without confirming session closure, report both milestones accurately. "Grant revoked, session awaiting closure confirmation" is an open item requiring reconciliation, not completion of real privilege removal.

## 14. Design exercise

Design a production diagnostic request with two independent approval groups, one activation, and mandatory recording. Use synthetic data; never use real credentials.

1. Draw the state machine for a request version, then separately draw grant and session lifecycles. Indicate actors and conditions for key transitions.
2. Build an immutable content table: beneficiary, tenant, resource, role, protocol, timing, and evidence obligations.
3. Define quorum, denial rights, and behavior when a denial arrives post-finalization. Specify which commands require separate revocation rights.
4. Compute deadlines for activation at 09:08, max duration 20 minutes, and entitlement cutoff 09:25; explain why the start window ending at 09:10 does not carry the same meaning.
5. Describe two brokers redeeming a single-use grant concurrently, including idempotency keys and lost response after the target created a session.
6. Describe revocation before and after activation; specify required evidence before concluding the session closed.
7. Design a renewal still pending when the old deadline arrives, plus behavior if the new request switches from diagnostic to write privileges.
8. Define audit events sufficient to reconstruct decisions, grant validity, and enforcement outcomes without logging secrets.

Output must show at any instant who may still do what, based on which content and decision, and which component enforces that limit. Once those questions have clear answers, approval state can consistently support privileged session management.
