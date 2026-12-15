# Role assignment

## 1. How should role assignment be audited?

A **role assignment** is the relationship assigning a role to a subject within a defined scope. The subject can be a user, group, or workload; the scope can be a tenant, project, set of resources, or the entire platform according to the system's model.

In the IAM Logging and Auditing chapter, what matters is not only knowing "who currently has which role", but also being able to explain:

- Who requested and who executed the role grant?
- Which subject was granted the role, and within what scope?
- On what basis and approval was the grant made?
- Was the change successfully persisted or only requested?
- At what time does the permission begin and end?
- When an assignment is removed, can the subject still receive similar permissions through another path?

For example, an administrator of tenant An grants the `REPORT_OPERATOR` role to Lan. A log line "role updated" is insufficient for investigation because it lacks the target subject, tenant, specific role, and outcome status.

Good auditing turns permission changes into a sequence of events with clear identifiers, sources, and semantics. It supports privilege control, incident investigation, and access reviews; logs themselves do not replace authorization checks for granting roles.

## 2. Distinguishing role, assignment, and effective permissions

Three objects need to be clearly separated:

| Object | Meaning | Example |
|---|---|---|
| Role definition | The set of permissions and conditions represented by the role | `REPORT_OPERATOR` at version 7 |
| Role assignment | The relationship assigning a role to a principal in a scope | Assigning that role to Lan in tenant An |
| Effective permissions | Actual permissions after combining all sources and conditions | Lan is allowed to regenerate reports in tenant An |

A role can be modified while assignments remain unchanged. When a sensitive permission is added to a role, existing assignments may be impacted without any new per-person grant event appearing.

Conversely, deleting an assignment does not prove the subject lost all corresponding permissions. The subject might receive the role through a group, an inherited role, or another grant.

Therefore, role assignment audits must be linked with:

- Role definition change events.
- Group membership changes.
- Mappings from external groups to internal roles.
- Scope or condition changes on grants.
- Activation and expiration of temporary privileges.
- Conditions such as account status, membership, and tenant.

Having no direct role assignment event for a user does not mean that user never had the permission.

## 3. Identifying participating parties

An event must distinguish the person or system executing the change from the recipient of the role.

| Component | Question | Example |
|---|---|---|
| Actor | Subject who performed the change at the business level | Administrator `u-009` |
| Caller workload | Software directly calling the IAM service | `svc-admin-portal` |
| Target principal | Subject gaining or losing the role | User `u-174` |
| Approver | Approving subject when the workflow requires it | `u-021` |
| Source | Source generating the change | Tenant admin, provisioning, JIT, automation |
| Scope | Boundary where the assignment applies | Tenant `tenant-an` |
| Assignment | Specific relationship being changed | `ra-508` |

If an automated worker applies an approval, the executing actor may be the workload, while the requester and approver are recorded in corresponding fields. Do not pretend the approver directly sent the final request.

Actor and caller must be obtained from the verified authentication context. Do not take `actor_id` from the request body and record it as trustworthy fact.

Target principal should have a stable identifier and explicit type. Email or display name can change and should not be the sole key for joining history.

If external sources have their own identifiers, preserve sufficient information about the identity domain or verified connection to avoid confusing two subjects with identical ID strings from two different sources.

## 4. Events in the assignment lifecycle

A workflow may include multiple stages:

```text
Role grant request
        |
        v
Approval or denial
        |
        v
Apply assignment to authoritative permission store
        |
        v
Activation and usage within validity scope
        |
        v
Revocation, expiration, or scope change
```

Not all stages should be called "role granted".

| Illustrative event | What it confirms |
|---|---|
| role_assignment.requested | A grant request exists; does not prove it was granted |
| role_assignment.approved | Request was approved per workflow |
| role_assignment.denied | Request was denied by policy or approval |
| role_assignment.created | Relationship was successfully created at the identified source |
| role_assignment.activated | Assignment transitioned to active state per model |
| role_assignment.updated | Scope, conditions, or duration changed |
| role_assignment.revoked | Assignment was revoked where described by the event |
| role_assignment.expired | Validity ended per checked expiration |
| role_assignment.apply_failed | An application attempt failed with a deterministic outcome |

Event names are internal design choices. Each name must have a clear contract regarding when it is emitted and which source state it describes.

A "created" event does not by itself prove every service invalidated stale caches or every token reflects the new role. If state propagation has latency, observe it separately rather than lumping it into a vague success state.

If a request times out and it is unknown whether the transaction committed, do not immediately record a definitive "role not granted" conclusion. Reconcile using the operation ID or state at the authoritative source.

## 5. Designing event content

An audit event for a role change typically needs these information groups:

| Group | Illustrative fields | Purpose |
|---|---|---|
| Identification | event_id, schema_version, event_type | Recognize and interpret the event |
| Timestamps | occurred_at, recorded_at | Distinguish change time from recording time |
| Source | producer, environment, source | Know which system emitted and in what environment |
| Subjects | actor, caller, target | Distinguish executor from recipient |
| Scope | tenant_id, scope_type, scope_id | Avoid confusing roles across boundaries |
| Role | role_id, role_version | Identify what the role meant at the time of change |
| Assignment | assignment_id, before, after, version | Track specific relationship and change |
| Basis | approval_id, reason_code, request_reference | Link to rationale and workflow |
| Outcome | outcome, reason_code | Know success, denial, or error |
| Correlation | operation_id, request_id, causation_event_id | Connect events of the same process |

Not every event needs every field. For example, a request denied before creating an assignment may not have an assignment ID yet. The schema should represent that accurately without fabricating an ID that makes readers think the relationship existed.

### Example of a created assignment event

The JSON below is an illustrative schema, not a mandatory standard of any product.

```json
{
  "event_id": "evt-728",
  "schema_version": 1,
  "event_type": "role_assignment.created",
  "occurred_at": "2026-07-03T09:15:00Z",
  "recorded_at": "2026-07-03T09:15:01Z",
  "producer": "iam-service",
  "environment": "production",
  "tenant_id": "tenant-an",
  "actor": {
    "kind": "USER",
    "subject_id": "u-009"
  },
  "caller": {
    "kind": "WORKLOAD",
    "subject_id": "svc-admin-portal"
  },
  "target": {
    "kind": "USER",
    "subject_id": "u-174"
  },
  "assignment_id": "ra-508",
  "role": {
    "role_id": "role-report-operator",
    "version": 7
  },
  "scope": {
    "type": "TENANT",
    "id": "tenant-an"
  },
  "before": null,
  "after": {
    "status": "ACTIVE",
    "valid_from": "2026-07-03T09:15:00Z",
    "expires_at": "2026-07-03T10:15:00Z"
  },
  "assignment_version": 1,
  "authorization_decision_id": "decision-661",
  "approval_id": "approval-302",
  "reason_code": "APPROVED_OPERATION",
  "operation_id": "operation-884",
  "request_id": "req-992",
  "outcome": "SUCCEEDED"
}
```

Timestamps and IDs are example data. `SUCCEEDED` here confirms the change at the assignment source described by the event. Actual effective permissions still depend on other conditions such as membership, tenant, and applicable policies.

The field `before: null` only means that specific relationship did not exist under the creation contract; it does not assert the target previously had no permissions whatsoever.

## 6. Record applied truth, not just intent

### 6.1. Allow decision differs from execution outcome

A request may be authorized to grant a role, yet the data write transaction fails.

Distinguish:

```text
authorization decision = ALLOW
assignment operation = FAILED
```

If logging "granted" right after ALLOW, the audit will falsely describe that the permission existed.

Similarly, a status "sent to provider" does not prove the target system applied it. A provisioning connector must distinguish request intake, application, and outcome reconciliation.

### 6.2. Linking with the permission change transaction

A common design pattern for a database-backed permission store is writing the assignment and an outbox record in the same transaction.

```text
begin transaction

    verify role grant permission and current conditions
    write assignment change
    write audit event to durable outbox

commit

publisher forwards event from outbox to audit pipeline
```

If the transaction rolls back, do not emit a success event as if the assignment had been created.

The outbox links the business change with the required evidence within that same transaction boundary. It does not automatically create an atomic transaction across external services or guarantee no duplicate events are emitted.

Role changes also require concurrency control: the actor might lose granting rights while the request runs, or the assignment might be modified by another request. Transactions, locks, or versioning mechanisms must fit the conditions being protected. Audits should record the version actually committed, not just the payload proposed by the client.

### 6.3. Audit pipeline failure

If a privileged grant operation requires mandatory durable evidence, the design may require not committing when that evidence cannot be stored. Temporary collector unavailability can be handled differently if the outbox persisted successfully and a mechanism exists to continue publishing.

Do not merely call a logger and assume the log was definitely saved.

Emergency revocation flows also need a dedicated contract. Do not accidentally retain a permission identified as dangerous merely because a log sink is failing, while the system can perform the revocation and durably store evidence via an approved fallback. Handling must be designed upfront instead of letting an arbitrary exception dictate privilege lifecycles.

## 7. Retries, duplicates, and event ordering

### 7.1. Duplicate does not mean granting the role twice

Publishers may re-emit events when uncertain whether the prior transmission was received. A logical event should retain a stable event ID across retries so the receiving system recognizes duplicates.

Operation IDs and idempotency keys serve to identify business requests; event IDs serve to identify events. They can be linked but do not necessarily play the same role.

Do not use request ID as the sole proof that two changes are identical. One request can generate multiple events, and external request IDs may be untrustworthy.

Consumers need deduplication rules so they do not double-count permission grants or generate duplicate alerts for the same change. If retaining transport metadata, distinguish replays from new business events.

### 7.2. Ordering needs scope

Two events may arrive at the log store out of order due to retries or network delays. `recorded_at` at the receiver is not necessarily the actual time of change.

Helpful fields include:

- Occurrence timestamp recorded by the business source.
- Ingestion timestamp to measure latency.
- Monotonic version on the same assignment or permission object.
- Causation event or operation ID.
- Source and scope of the event stream.

Do not infer a strict global total order solely from timestamps across multiple machines. When reconstructing state, use version contracts and consistency guarantees of the corresponding source.

### 7.3. Do not turn audit events into re-grant commands

A historical record "role granted" is not a command that can be arbitrarily replayed into the authorization system.

If another system uses events for state synchronization, it needs clear synchronization protocols and rules for checking versions, revocations, and duplicates. Do not let replaying old audit stores resurrect a previously removed assignment.

## 8. Recording temporary privileges and indirect permissions

### 8.1. Eligibility differs from active permission

A user may be eligible to request activating `ADMIN` yet not currently have active `ADMIN`. Audits must distinguish:

```text
eligible -> requested -> approved -> activated -> expired/revoked
```

Logging only eligible and concluding the user held the privilege all day will distort investigative scope. Logging only activated without duration or termination events also leaves the validity window unclear.

Durations in assignments must be honored by enforcement mechanisms. A "scheduled to expire" event does not prove permissions actually ceased at APIs if the system still trusts stale tokens or caches beyond the defined limit.

### 8.2. Group assignments

If a role is assigned to a group, a user can gain permissions when added to the group even without a direct role assignment event for that user.

To explain a user's permissions at a point in time, connect:

```text
user is a member of group
        +
group is assigned role in scope
        +
role definition and related conditions
```

If nested groups or directory mappings exist, retain history and provenance of influential relationships.

### 8.3. Role definition changes

Keeping only role ID and reading the current definition can yield wrong conclusions about the past. A role that previously only read reports might later have had data export permissions added.

Reference immutable role versions or a protected definition history store. Hashes help verify content matches, yet a single hash cannot recover the permission list if the corresponding definition is no longer stored.

It is not necessary to copy the entire role definition into every event. There must be a way to retrieve the exact version and retain it for the period required by defined audit goals.

## 9. Reconstructing and reconciling history

A common investigative question is: "Why did Lan have permission to regenerate reports at 09:40?"

Analysis steps might include:

1. Identify the stable subject and tenant.
2. Find effective direct, group-based, or delegated assignments.
3. Identify relevant role versions and policies.
4. Check account, membership, and tenant status from available data.
5. Cross-reference validity windows, activations, revocations, and enforcement latency.
6. Link to decision logs and the report regeneration action.
7. Clearly note missing evidence or inconclusive parts.

Assignment audits show the grant path, but do not by themselves prove the user exercised every granted permission. Access or action execution events are needed to answer usage questions.

Conversely, a `DENY` event after revocation may show one request was blocked, yet does not prove all other access paths were checked.

Periodic reconciliation can compare permission source state against audited changes. If an assignment exists in the permission store without corresponding audit evidence, investigate source gaps, timing, pipeline issues, or out-of-band operations. Do not automatically delete the assignment solely because current log queries do not find it.

If an erroneous event is discovered, append a correcting event linked to the original event. Do not silently edit history in a way that hides from investigators that data changed.

## 10. Detecting noteworthy permission changes

Role assignment data can support detections such as:

| Signal | Question to investigate |
|---|---|
| Actor self-grants a privileged role | Was the actor allowed to self-grant and was proper approval present? |
| Many privileged assignments in a short time | Legitimate rollout or anomalous change? |
| Platform-wide role granted via tenant flow | Did it cross administrative boundaries? |
| Temporary permission extended repeatedly | Is it turning into permanent privilege? |
| A new provisioning source grants strong roles | Were the mapping and connection source approved? |
| Role removed then quickly re-granted | Retries, conflicting sync sources, or intentional persistence of access? |
| Role granted without required approval reference | Was the workflow bypassed or is audit data missing? |
| Role definition expanded without appropriate review | Which subjects are affected? |

A signal does not prove an attack by itself. On-call rotations, migrations, and organizational changes can generate legitimate fluctuations. Alerts need context and evaluation procedures rather than merely counting one event type.

Do not use a free-text reason field as sole proof of approval. Operators can type anything; link to an authoritative approval source and appropriate state.

## 11. Protecting and minimizing audit data

Role assignment audits can reveal organizational structure, privileged accounts, and access relationships. The log store must be access-controlled like a sensitive resource.

Measures to consider:

- Restrict who can write, read, export, and manage retention periods.
- Authenticate producers and protect transport channels.
- Separate role administration permissions from the ability to modify or delete evidence.
- Store events using append-restricted mechanisms with tamper-detection capability.
- Track access and administrative actions on the audit store itself.
- Restrict viewing permissions by tenant and job need.
- Control log exports and data fed into analytics systems.

Append-only or overwrite-restricted storage does not automatically make event contents truthful. A compromised emitter can emit false data; combine source protection, reconciliation, and corroborating evidence.

Do not log passwords, access tokens, refresh tokens, session cookies, or workload secrets. To identify related credentials, use appropriate internal identifiers rather than secret values.

Reason fields and client-entered data must be size-checked, encoded, and rendered safely in log viewing tools. Do not concatenate input into log lines that could be misinterpreted as another event.

Retention periods and data scope must be based on organizationally defined purposes and policies. Do not default to keeping every profile attribute or full payload indefinitely merely because it is an audit.

## 12. End-to-end example and required tests

Suppose tenant An needs to allow Lan to regenerate a report for one hour:

1. An authorized person submits a request to grant `REPORT_OPERATOR` to Lan in tenant An.
2. The workflow logs request and approval events, if policy requires approval.
3. The IAM service re-verifies grant permissions and conditions, then commits the assignment alongside durable evidence.
4. The created or activated event accurately references the role version, scope, and duration.
5. When Lan regenerates the report, decision and execution logs link to the subject, tenant, and relevant permission.
6. Upon expiration, the system ceases accepting the permission per designed mechanisms and records the corresponding event.
7. If Lan still holds the role via another group, reports state the remaining grant path instead of claiming all permissions were removed.

Technical scenarios requiring clear outcomes:

| Scenario | Expected evidence |
|---|---|
| Actor lacks permission to grant role | Denied event with verified actor and scope; no success grant event |
| ALLOW decision but assignment transaction rolls back | No created success logged for an uncommitted assignment |
| Outbox commits, collector temporarily down | Event remains durable and is re-emitted per designed mechanism |
| Publisher sends duplicates | Consumer recognizes the same logical event |
| Request times out, commit unclear | Reconcile by operation ID, do not record false state |
| Revocation event arrives before grant event | Use versioning and source contract to interpret |
| Role definition is edited | Can retrieve the exact definition active when the assignment was used |
| Direct role removed while group still grants permission | Distinguish removed assignment from remaining effective permissions |
| Temporary permission expires while cleanup job lags | Check actual enforcement mechanism, not just job schedule |
| Audit query from another tenant | Returns no evidence outside granted scope |
| Event contains free-text data with special characters | Does not forge structure or render unsafely in log tools |
| Event gap exists | Detected and investigated, not automatically assumed no changes occurred |

Role assignment auditing is valuable when it ties actual changes to actor, target, role version, scope, and validity lifecycle. Only when combined with group history, policies, permission states, and action logs can a system reliably explain who granted what permission, to whom, in what scope, and how that permission was used.
