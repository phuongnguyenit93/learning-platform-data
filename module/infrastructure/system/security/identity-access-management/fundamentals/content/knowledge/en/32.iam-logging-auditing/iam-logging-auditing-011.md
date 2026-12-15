# Account disable

## 1. Why audit account disabling?

**Account disable** is a state change ensuring an account can no longer be used under the policy of the system managing that account. This operation may stem from incident response, personnel changes, contract termination, or an approved administrative decision.

In IAM Logging and Auditing, it is necessary to answer more than "is the account currently DISABLED":

- Who requested and who executed the disabling?
- Which account, belonging to which identity domain or application, was affected?
- What basis and authority backed the decision?
- Was the state successfully persisted or only requested?
- How far along is the handling of sessions, tokens, credentials, and dependent applications?
- Does any access path continue accepting the account past the required revocation deadline?
- Was the account re-enabled, by whom, and based on which decision?

A line saying "user disabled" is insufficient to answer these questions. Audits must accurately describe the target, scope, outcome, and limits of evidence.

## 2. Distinguishing disable from related changes

| Change | Scope and meaning |
|---|---|
| Disable account at identity source | Changes the account's status in that source; impact depends on where status is enforced |
| Temporary lock from failed logins | Restriction via anti-abuse mechanism; not necessarily an administrative disable decision |
| Suspend membership | Stops using the subject's relationship with a tenant |
| Remove role | Revokes a specific permission grant path |
| Revoke session or token | Invalidates a session or credential per capabilities of the corresponding mechanism |
| Delete account | Handles account deletion per data lifecycle; differs from keeping the account inactive |
| Re-enable account | A decision transitioning the account back to an allowed state per policy |

For example, Lan belongs to tenant An and tenant Binh. Suspending Lan's membership in tenant An does not implicitly permit locking Lan's global account. Conversely, if an account is confirmed compromised, a disable decision at the shared identity domain may require broader impact than removing a single membership.

An account at an external identity provider also differs from local application accounts or sessions. Disabling at an external source does not by itself prove all application sessions have stopped operating.

Audits must clearly record where the disable occurred. Do not use a local event to assert the state of all systems outside the observation scope.

## 3. Identifying the account and executing parties

An account disable event must distinguish actor from target.

| Component | Question | Example |
|---|---|---|
| Actor | Who executed the current decision or operation? | Administrator `u-009` |
| Caller workload | Software directly sending the request | `svc-identity-operations` |
| Target account | Account being disabled | `account-174` |
| Related subject | Internal identity to which the account maps | `u-174` |
| Identity domain | Identifier domain of the account | `workforce-main` |
| Requester | Who initiated the business request? | An authorized requester |
| Approver | Who approved when the workflow requires it? | Authorized subject |
| Source | Source generating the change | Admin, provisioning, incident response |

Account IDs should be stable and interpreted within the corresponding source scope. Do not use email or display username as the sole key for joining history because they can change or be reused.

If the system links multiple external accounts to the same subject, identify precisely which account was disabled and whether the decision applies at the subject level. Do not infer scope solely from a username.

Actor and caller must come from verified authentication context. A target proposed by the request must still be resolved by the server and checked for modification authority; do not record a self-declared `actor_id` as trustworthy fact.

If the change is performed by automation, record the executing workload along with references to the source request or decision. Do not turn the approver into the final caller if they did not directly send that request.

## 4. Separating intent, state change, and access effectiveness

A workflow may include:

```text
Disable request
        |
        v
Verify authority and conditions
        |
        v
Commit DISABLED account state
        |
        v
Revoke sessions/credentials and propagate state
        |
        v
Reconcile relevant enforcement points
```

These are distinct milestones.

| Illustrative event | Evidence it provides |
|---|---|
| account.disable_requested | Request exists; does not prove the account was locked |
| account.disable_denied | Request denied per rules or approval |
| account.disabled | Account management store committed the disabled state |
| session.revocation_requested | Session revocation requested; does not prove completion |
| session.revoked | Described session revoked per corresponding mechanism |
| account.disable_propagation_completed | Defined target set met state propagation criteria |
| account.disable_apply_failed | An application attempt failed with deterministic outcome |
| account.reenabled | Account re-enabled via a new change |

Event names and counts depend on design. Each type needs a clear contract regarding source, scope, and success conditions.

Do not log "all access revoked" merely because a status column in one table changed. Nor log "disable failed" merely because a request timed out when the transaction at the source may have committed. When outcome is unclear, use an undetermined state and a reconciliation step by operation ID.

A success event regarding account status is not proof that all account data or resources were deleted. Disabling and data disposal are two lifecycle parts that must be distinguished.

## 5. Contents of an audit event

Commonly needed field groups:

| Group | Illustrative fields | Purpose |
|---|---|---|
| Event identification | event_id, event_type, schema_version | Distinguish and interpret event |
| Source | producer, environment, identity_domain | Identify system and affected domain |
| Timestamps | occurred_at, recorded_at | Distinguish change time from recording time |
| Subjects | actor, caller, target_account_id, target_subject_id | Know who did what to which account |
| Change | before, after, account_version | Describe applied state |
| Basis | reason_code, approval_id, case_reference | Link to business decision |
| Outcome | outcome, failure_code | Distinguish success, denial, and error |
| Correlation | operation_id, request_id, causation_event_id | Connect steps of the same process |
| Follow-up work | revocation_workflow_id or corresponding reference | Track incomplete revocation work |

It is unnecessary to put all investigative data or HR files into the event. Protected reason codes and references usually suffice to look up authoritative sources when needed.

### Example

The JSON below is an illustrative schema for a state change at an internal account store.

```json
{
  "event_id": "evt-728",
  "schema_version": 1,
  "event_type": "account.disabled",
  "occurred_at": "2026-08-14T09:10:00Z",
  "recorded_at": "2026-08-14T09:10:01Z",
  "producer": "identity-service",
  "environment": "production",
  "identity_domain": "workforce-main",
  "actor": {
    "kind": "USER",
    "subject_id": "u-009"
  },
  "caller": {
    "kind": "WORKLOAD",
    "subject_id": "svc-identity-operations"
  },
  "target_account_id": "account-174",
  "target_subject_id": "u-174",
  "before": {
    "status": "ACTIVE"
  },
  "after": {
    "status": "DISABLED"
  },
  "account_version": 19,
  "reason_code": "APPROVED_SECURITY_ACTION",
  "case_reference": "case-302",
  "approval_id": "approval-661",
  "operation_id": "operation-884",
  "request_id": "req-992",
  "revocation_workflow_id": "revoke-508",
  "outcome": "SUCCEEDED"
}
```

IDs and timestamps are example data. The event confirms version 19 of the account at the indicated store now has state `DISABLED`. Reference `revoke-508` allows finding the related revocation work; it does not assert that workflow is finished.

If a request asks to disable an already `DISABLED` account, the system can record a no-change outcome per the idempotency contract. Do not fabricate an `ACTIVE` to `DISABLED` transition just to make logs look uniform.

## 6. State evidence must match the actual transaction

### 6.1. ALLOW does not mean disabled

A request authorized to disable an account may fail when writing data. Distinguish:

```text
authorization decision: ALLOW
state change operation: FAILED or undetermined
```

Success logs must only be emitted under defined success conditions. The client-requested payload is not the final state.

### 6.2. Writing in the same transaction via outbox

If account state resides in a transactional database, state and outbox event can be written in the same transaction:

```text
begin transaction

    verify authority and current state
    update account to DISABLED
    increment appropriate state version
    write account.disabled event to outbox

commit

publisher forwards event to audit pipeline
workflow continues scheduled revocation
```

When the transaction rolls back, there must be no success event asserting the change committed.

The outbox links evidence to the change within the same transaction boundary. It does not turn revocations across all external systems into a single transaction, nor does it automatically prevent duplicate event emission.

### 6.3. When logging or dependent components fail

Design must specify which evidence must be durably stored before confirming the operation.

Temporary collector outages can be handled via a durable outbox and resumption mechanism. If writing only to memory and the process crashes, a "logged" message is not a guarantee evidence was saved.

For emergency disables, avoid letting a failing log sink cause inability to block dangerous unintended access. Fallback plans must be designed upfront, with appropriate durable evidence and reconciliation; do not silently skip auditing or let arbitrary exceptions decide account lockouts.

## 7. Sessions, tokens, and credentials after disabling

Disabling an account usually needs to connect with other tasks:

| Component | What needs clarification | Evidence to have |
|---|---|---|
| New logins | Which source will reject authenticating the account? | State change at source and corresponding check outcomes |
| Application sessions | Which sessions fall in scope for revocation? | Internal session ID and revocation outcomes |
| Access tokens | By what mechanism do APIs detect disabled state? | Version or revocation mechanism, related decision logs |
| Refresh tokens | Does it block issuing new tokens? | Revocation or denial outcomes per policy |
| Personal API keys | Which keys depend on the account? | Key identifiers, scope, and handling outcomes |
| Long-lived connections | When do streams or subscriptions stop? | Closure or re-evaluation outcomes per design |
| User-delegated jobs | Do execution rights remain valid? | Grant status and task handling |
| Organizational workloads | Do they truly belong to the account lifecycle? | Separate decisions per owner and grants |

A self-contained access token may still pass signature and expiration checks after the account is disabled. To prevent its use per revocation requirements, APIs need suitable mechanisms such as status checks, versions, or revocation lists per design. Invalidating refresh tokens alone does not prove existing tokens stopped working.

Audits must describe acceptable latency and observed results. If the system accepts a state propagation window, it cannot simultaneously claim every access point blocked instantly.

Do not automatically delete or revoke every workload a user ever created. An organization's service account may have its own lifecycle. Identify operational owners, grants, and handover needs; the original creator is not necessarily the sole basis for decision.

Credentials shared among multiple subjects must also be handled according to actual impact. Do not use a user disable event as grounds to declare a shared secret safely revoked without evaluating dependent parties.

## 8. Propagating state across multiple systems

An organization may have an identity store, internal apps, external apps, and provisioning connectors. Each component has its own state and latency.

Distinguish:

```text
source committed DISABLED
        |
        v
connector receives change
        |
        v
target application acknowledges receipt
        |
        v
target application applies state
        |
        v
reconcile access conditions at target
```

HTTP success may only mean the request was accepted into a queue. A propagation-completed event must reference the specific target set and criteria it confirms.

Each target can be tracked using:

- Target system ID.
- Operation ID.
- Source version or milestone processed.
- Status `PENDING`, `SUCCEEDED`, `FAILED`, or undetermined per schema.
- Attempt count.
- Application time or reconciliation time.
- Secret-free error codes.

Do not use the absence of logs as definitive proof the target application no longer allows access. The log source might not be enabled, might be lagging, or might not cover an access path.

### Preventing stale updates from flipping state

After a disable event, an old sync payload might send an `ACTIVE` state. Connectors need rules on versions, authoritative sources, and allowed transitions, rather than blindly applying whichever payload arrives last.

Audits must capture updates ignored as stale or rejected by policy. A valid re-enable event must reflect a new decision, not merely the result of replaying old data.

## 9. Retries, concurrency, and re-enabling

### 9.1. Idempotency

Two submissions of the same disable request should not create two fake state transitions or two uncontrolled workflows.

Operation IDs can reconcile a request, event IDs identify logical events, and account versions identify state changes. Do not use them interchangeably when meanings differ.

A publisher re-emitting the same event should not cause alerting systems to think the account was disabled multiple independent times. If retaining transport details, separate emission attempts from business changes.

### 9.2. Concurrent disable and re-enable

Two actors may submit opposing changes nearly simultaneously. Consistent mechanisms such as version checks, transactions, or appropriate decision workflows are needed.

Audits should record the actual committed before and after states. If a request fails due to a version conflict, do not record it as a successful change.

Timestamps across multiple machines do not establish total order by themselves. When reconstructing lifecycles, examine account versions, sources, and causal relationships, and note clock skew when present.

### 9.3. Re-enabling is a separate decision

Re-enabling an account requires new basis and authority. Do not delete the disable event or edit the old event to `ACTIVE`.

Re-enabling an account also does not implicitly restore all revoked roles, credentials, sessions, and delegations. Separate workflows are needed for components requiring restoration, along with audits of their outcomes.

If a username or email is reassigned to a new person, history must not be conflated with the old account. Stable identifiers and lifecycle rules avoid concluding the new person performed actions of the prior account.

## 10. Using audits to verify effectiveness and investigate

A common question: "The account was disabled at 09:10, why was there still a successful request at 09:12?"

Check:

1. Which source's state did the 09:10 event confirm?
2. Which credential type, session, and access path did the 09:12 request use?
3. Which account version or snapshot did the access decision use?
4. Had the disabled state propagated to the enforcement point yet?
5. Was that latency within defined limits?
6. Before which milestone was the request started or accepted?
7. Are logs using occurrence time or ingestion time?

A request that entered execution before the block milestone may require different handling than a new request after the block milestone. Policies for in-flight work must be defined upfront; do not conclude solely from two timestamps being close.

Decision logs can record reason `ACCOUNT_DISABLED`, subject, account ID, tenant if any, state version, and correlation ID. Full tokens are not needed to link events.

A denied request proves that path denied that request. It does not prove all APIs, long-lived connections, and jobs applied the same result.

When reconstructing history, preserve separate `DISABLED` and `ACTIVE` intervals instead of reading only current state. An account being `ACTIVE` today does not negate that it was disabled during an earlier period.

## 11. Detecting anomalies and protecting evidence

Signals that may need investigation:

| Signal | Question to clarify |
|---|---|
| Privileged account quickly re-enabled after disable | Who approved it and was the purpose legitimate? |
| Many accounts disabled unexpectedly | Legitimate bulk change, automation bug, or anomalous behavior? |
| Actor disables self or alters sensitive account | Did the actor have corresponding authority and workflow? |
| Target still accepts credentials past revocation deadline | Is there a propagation or enforcement gap? |
| Disable requests repeatedly denied | Permission misconfiguration or attempts to act out of scope? |
| Account becomes `ACTIVE` by itself after sync | Stale data or conflicting permission provisioning sources? |
| State event missing outcome evidence | Pipeline failure or out-of-band modification path? |
| IAM changes concurrent with disabling logs | Risk of evidence loss needing response? |

Signals do not prove an attack by themselves. Context on operational schedules, approved changes, and source data quality is required.

Audit stores must restrict write, read, export, and delete permissions. Account administrators should not implicitly be able to edit evidence of their own operations.

Overwrite-restricted storage and tamper-detection mechanisms can be used, yet those do not automatically make producer-emitted contents truthful. Source authentication, pipeline protection, and reconciliation remain necessary.

### Data to restrict

Do not log:

- Passwords or recovery answers.
- Access tokens, refresh tokens, or cookies.
- API key or workload secrets.
- Full HR or investigative file contents if unnecessary for audit purposes.
- Uncontrolled payloads that may contain credentials.

Use reason codes and references to link to separately access-controlled details. Free-text fields must be size-bounded and rendered safely to avoid breaking log structure.

Login events denied due to account disabled must also protect information in external responses. Internal logs for investigation can be more detailed than messages to callers; do not disclose account status to everyone merely for auditing.

## 12. End-to-end example and required tests

Suppose Lan's account must be disabled per an approved decision:

1. The system verifies the actor has authority to affect the account in the right domain.
2. The account store commits `DISABLED` state alongside a durable event.
3. The revocation workflow identifies in-scope sessions, credentials, and target applications.
4. Each step records clear outcomes and controlled retries when needed.
5. Enforcement points deny requests per designed state mechanisms and revocation limits.
6. The system reconciles completed, errored, and undetermined portions.
7. If re-enabled later, a new decision and event are created; old permissions are not auto-restored outside workflows.

Scenarios to verify:

| Scenario | Expected evidence |
|---|---|
| Unauthorized actor | Request denied; no disable success event |
| Update transaction rolls back | No `DISABLED` success logged for uncommitted change |
| Request times out while commit occurred | Reconcilable by operation ID |
| Collector temporarily down after outbox commit | Event remains durable and forwards upon recovery |
| Same request resent | Does not create duplicate state transitions or out-of-design workflows |
| One provisioning target fails to apply | Partial or error status reflected; does not claim all complete |
| Unexpired token called after disable | Outcome reflects defined revocation mechanism and latency |
| Long-lived connection remains active | Handled per re-evaluation or connection-closure policy |
| Old `ACTIVE` sync payload arrives late | Does not overwrite new state against source and version rules |
| Valid re-enable | New event records actor, basis, and before/after states |
| Old account's email reused | History still distinguishes identifiers accurately |
| Log gap or unreconciled target exists | Reports evidence limits rather than asserting no access remains |

Reliable account disable auditing separates the disable decision, state change, and enforcement effectiveness across access paths. When these events are connected via stable identifiers, versions, operation IDs, and reconciliation outcomes, the system can clearly explain who locked which account, where, when, and to what extent access capability was revoked.
