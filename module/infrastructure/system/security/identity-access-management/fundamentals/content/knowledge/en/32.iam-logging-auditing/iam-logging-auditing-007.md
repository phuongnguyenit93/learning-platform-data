# Permission change

## 1. Permission changes are events requiring dedicated tracing

A **permission change** is a change affecting the actions an identity is allowed to perform on a scope of resources. In IAM auditing, this event type helps answer:

- Who performed the change?
- Whose permissions (user, group, or workload) were affected?
- Were permissions added, removed, or adjusted?
- In which tenant, resource, and time window does it apply?
- Which approval basis or workflow permitted the change?
- Was the change merely saved or already effective at enforcement points?

For example, an administrator grants Lan the report export role for tenant A. A record saying "update user succeeded" is insufficient to investigate that permission grant. It is necessary to know which role was added, who granted it, and the scope of the assignment.

```text
Actor: admin_12
Target principal: user_lan
Action: grant role REPORT_EXPORTER
Scope: tenant A
Validity: granted time period
Result: assignment saved.
```

Permission change auditing does not replace grant authorization controls. The system must still verify the actor holds administrative authority in the right scope before making the change. Logs serve to trace decisions and outcomes, not to legitimize an inherently unauthorized operation.

## 2. Permissions can change directly or indirectly

### 2.1. Types of changes affecting permissions

| Change type | Example | What needs to be traced |
| --- | --- | --- |
| Direct grant | Grant Lan read permission on a document | Principal, resource, action, and duration |
| Role assignment | Assign project admin role in tenant A | Role, principal, and assignment scope |
| Group membership | Add Lan to a permission-holding group | Group and membership relationship changed |
| Role definition | Add delete permission to a role | Role contents and potentially affected assignments |
| Policy | Change conditions allowing export | Policy version and scope |
| Resource sharing | Share a document with a group in tenant B | Owning source, recipient, and sharing limits |
| Delegation | Allow an app to act on behalf of a user | Grant, client, subject, and target resources |
| Workload grant | Grant a service read permission to a data store | Workload identity, environment, and scope |
| Duration or conditions | Extend temporary admin privileges | Validity window and before/after conditions |
| Trust or identity mapping | Change authoritative source asserting roles | Trust configuration and affected scope |

A configuration change can affect many principals without editing individual role assignments. For instance, adding `report.delete` to the `REPORT_OPERATOR` role changes the meaning of permissions for everyone holding that role.

Do not audit only the "assign role" endpoint while ignoring group changes, role definitions, or policies.

### 2.2. Configuration state differs from effective permissions

In RBAC, permissions can arrive via multiple paths:

```text
Lan
  ├─ direct assignment: REPORT_READER
  └─ Finance group membership
       └─ group assignment: REPORT_EXPORTER
```

If the direct assignment `REPORT_READER` is removed, Lan may still be able to read reports via another permission.

Therefore, the event "removed assignment X" does not by itself prove "Lan no longer has any permission to read reports".

Audits must accurately describe the object that changed. If the system states a conclusion about effective permissions, there must be an evaluation process based on complete relationships, policies, and the corresponding point in time.

## 3. Distinguishing request, approval, application, and effectiveness

A workflow may have several milestones:

```text
Permission grant request
  → review and approval
  → write change to permission store
  → synchronize to components
  → enforcement points apply new state.
```

Those milestones are not equivalent.

| Milestone | Meaning | Not yet proven |
| --- | --- | --- |
| `REQUESTED` | Change intent received | Request approved or permission changed |
| `APPROVED` | Workflow accepted specific content | Save operation succeeded |
| `APPLIED` | Change saved at permission store per contract | All APIs are using the new state |
| `EFFECTIVE` | Grounds showing enforcement scope applied it | System-wide effectiveness if only partial observation |
| `DENIED` | Rejected by access control or policy | Any successful change |
| `FAILED` | Operation did not complete per contract | State definitely rolled back everywhere |
| `UNCHANGED` | No state change at the checked point | A new grant or revocation occurred |

These labels illustrate one schema design approach. Each system must clearly define emission conditions and observation scope.

### 3.1. Authorization decision is not change outcome

A request may be authorized successfully, yet the transaction saving the role assignment errors out. In that case, there can be an allow decision event and a failed operation event, but it must not be logged that the assignment was granted successfully.

Conversely, if the change committed but the response was lost on the network, the actor may not know the outcome while the real state changed. Audits must rely on milestones actually observed by the source, not guesses about whether the client received the response.

### 3.2. Scheduled permissions need accurate timestamps

A grant saved at 09:00 but effective from 10:00 should not be described as the user already having permissions starting at 09:00.

Distinguish:

```text
changed_at: when the permission configuration was changed.
valid_from: when the grant starts being accepted.
valid_until: end boundary.
```

If permissions expire naturally through time-checking policies, there may be no record deletion operation at the exact expiration time. Do not fabricate an "assignment deleted" event if only a time condition ceased to be satisfied.

## 4. Minimum contents of a permission change event

### 4.1. Actor and target are two distinct roles

- **Actor** is the subject initiating or performing the change.
- **Target principal** is the affected identity, group, or workload.
- **Executor** can be a service executing on behalf of the actor.
- **Approver** is the approving subject if the workflow has that step.

Do not populate actor with target principal merely because the request contains the recipient's ID.

If an automated task removes permissions based on HR data, record the executing service identity and reference the triggering event or rule. Do not invent a fake human user actor to make the record look like a manual action.

If support or impersonation privileges are involved, preserve both the real subject and the impersonation context.

### 4.2. Fields to consider

| Group | Examples | Investigative value |
| --- | --- | --- |
| Event | ID, type, schema version, emitter | Identification and reprocessing |
| Actor | ID, principal type, delegation context | Know who is responsible for execution |
| Target | Principal, group, role, or policy ID | Know the actual modified object |
| Scope | Tenant, environment, resource | Avoid misreading local permission as global |
| Operation | Grant, revoke, update | Know direction of change |
| Before/after | Relevant assignment or configuration | Know exact changed content |
| Timestamps | Occurrence, ingestion, validity | Reconstruct timeline |
| Basis | Request, approval, ticket, or rule reference | Verify grant workflow |
| Outcome | Requested, applied, denied, failed | Do not confuse intent with state |
| Version | State version, policy version | Concurrency handling and history tracing |
| Linkage | Correlation, operation, and batch IDs | Connect steps of the same process |

Not every system needs every field, yet structured details should not be replaced by a single sentence "permissions were updated".

### 4.3. Before/after must come from confirmed state

The request body expresses what the actor wants to change, not the saved after-state.

```text
Requested change
  ≠ validated change
  ≠ committed change.
```

The before value should come from state read and protected under appropriate concurrency mechanisms. The after value should reflect data actually applied, including constraints adjusted by the server per policy.

If logging deltas instead of full snapshots, clearly state that only the listed fields or assignments changed. Do not lead readers to mistake an empty array for deleting all permissions when only one assignment was removed.

For role definition or policy changes, store versions and sufficient details to understand the difference. If storing only role name while role definitions are overwritten over time, reconstructing past permissions becomes very difficult.

## 5. Example of granting a role in a tenant

```json
{
  "schema_version": 1,
  "event_id": "evt_permission_63f",
  "event_type": "iam.role_assignment.changed",
  "occurred_at": "2026-01-15T09:00:00Z",
  "source": "tenant-access-service",
  "actor": {
    "id": "admin_12",
    "type": "HUMAN"
  },
  "target": {
    "principal_id": "user_lan",
    "principal_type": "HUMAN"
  },
  "tenant_id": "tenant_a",
  "action": "GRANT",
  "outcome": "APPLIED",
  "change": {
    "assignment_id": "assignment_81",
    "before": null,
    "after": {
      "role_id": "REPORT_EXPORTER",
      "role_revision": 7,
      "scope": {
        "type": "TENANT",
        "id": "tenant_a"
      },
      "valid_from": "2026-01-15T09:00:00Z",
      "valid_until": "2026-01-15T10:00:00Z"
    }
  },
  "authorization_state_version": 42,
  "approval_ref": "approval_19",
  "operation_id": "op_82a",
  "correlation_id": "req_193"
}
```

This is an illustrative schema. The IDs carry no access rights and are not credentials.

The record indicates the new assignment was saved. It does not by itself prove:

- Lan received a new token containing this permission.
- Every API updated its cache.
- Every report in the tenant allows export regardless of resource policies.
- Export permission disappears completely when this assignment is removed.

`before=null` here means that specific assignment did not exist yet. It does not mean Lan previously had no permissions at all.

If the system cannot store a reference to a role version retrievable later, recording `role_revision=7` alone is still insufficient for reconstruction. Ensure the definition or corresponding evidence is preserved per audit design.

### 5.1. Example of revoking the same assignment

A revocation might record:

```text
event_type=iam.role_assignment.changed
action=REVOKE
assignment_id=assignment_81
outcome=APPLIED
before=active assignment per prior state
after=assignment no longer granted per storage model
authorization_state_version=43
```

The specific `after` value depends on whether the system deletes records, marks revocation, or uses another grant model. Do not force every implementation into the exact same representation.

If revocation effectiveness at APIs needs tracking, maintain separate evidence or events about applying the new permission version. Do not relabel it "system-wide revocation succeeded" from updating a single table alone.

## 6. Writing audits consistently with permission changes

### 6.1. Transactions and outbox

When permission state and events can participate in the same transaction, write the change and outbox before committing.

```mermaid
sequenceDiagram
    participant C as Actor or calling service
    participant A as Permission management service
    participant D as Permission store and outbox
    participant L as Audit store
    participant E as Policy enforcement point

    C->>A: Scoped change request
    A->>A: Authenticate, check admin authority and approval
    A->>D: Write change alongside audit event
    D-->>A: Commit succeeds
    A-->>C: Applied outcome at permission store
    D->>L: Forward audit event
    D->>E: Distribute change per sync mechanism
```

Paths to the audit store and enforcement points may differ. The audit store receiving the event does not prove enforcement points applied the change.

Pseudocode:

```java
ChangeResult grantRole(VerifiedActor actor, GrantCommand command) {
    return transactions.run(() -> {
        AuthorizedAdminContext context =
            authorization.requireGrantAuthority(actor, command);

        approvals.requireValidForExactChange(context, command);

        AssignmentSnapshot before =
            assignments.readForChange(context, command.assignmentKey());

        ValidatedGrant validated =
            grantPolicy.validate(context, command, before);

        AssignmentSnapshot after =
            assignments.applyWithExpectedVersion(
                validated, before.version()
            );

        AuditEvent event = permissionEvents.assignmentChanged(
            context,
            before,
            after,
            "APPLIED",
            validated.operationReference()
        );

        outbox.append(event);
        return ChangeResult.applied(after.reference(), after.version());
    });
}
```

This is illustrative code, not a complete program. Atomicity exists only when operations truly fall within the supported transaction scope.

If the transaction rolls back, do not emit an event asserting the change committed. A failure event can be recorded via an appropriate mechanism so the attempt remains observable.

If durable auditing is mandatory for that change type, behavior when writing fails must be designed upfront. Do not silently skip logging and return success as though the condition were satisfied.

### 6.2. Approval content must match executed change

An approval for read permission in tenant A must not be used to grant admin permission in tenant B.

If change content is altered after approval, verify whether the approval still applies. Audits should link the approval to the exact scope, permissions, and validity window applied.

Merely having a ticket ID in the request does not prove valid approval exists. Verify through a workflow or source the system trusts.

### 6.3. Concurrent changes and versioning

Two administrators may edit permissions simultaneously:

```text
Admin X reads version 10 and plans to add read permission.
Admin Y updates to version 11 to remove write permission.
Admin X submits state based on version 10.
```

If overwriting wholesale without concurrency checks, X's operation could cause write permission to reappear.

Mechanisms like optimistic locking or appropriate version control prevent updates based on stale state. Audits must reflect the actual before/after of the accepted operation, not pull the before-state from a long-open form.

On conflict, record the proper outcome such as `CONFLICT` or corresponding failure type per schema; do not report the operation was applied.

## 7. Bulk operations, retries, and automated changes

### 7.1. Bulk operations must preserve per-item outcomes

Suppose a request grants a role to 100 people:

- If the contract is all-or-nothing, the audit must match the overall commit or rollback outcome.
- If the contract allows partial success, it is necessary to know exactly which principals were granted and which were denied or errored.
- A Batch ID helps link outcomes, yet a "batch succeeded" record does not replace the required outcome list.

Summary events plus child events or a size-bounded result structure can be used. Design must ensure no information is lost at large counts.

Do not truncate target lists in logs without detailed evidence stored elsewhere retrievably.

### 7.2. Retries do not create a fake new change

After a request commits but the response is lost, the client may resend.

If the system supports idempotency, the resent result must link to the same operation per contract. Do not count an existing assignment as a new grant merely because the HTTP request was retried.

Audit delivery pipelines can also send the same event multiple times. The same event should keep the same event ID across deliveries so consumers handle duplicates without erroneously merging two genuinely distinct operations.

Do not deduplicate solely by actor and target, because an administrator can grant and then remove the same role within a short period.

### 7.3. Rule-driven or scheduled changes

An automated task might remove memberships when an HR relationship ends. The record should link:

```text
Executor: lifecycle-worker
Target: user_47
Action: remove assignment in tenant A
Cause: authoritative lifecycle event
Rule version: applied rule version
Result: actual change saved.
```

Do not accept an arbitrary message and treat it as an administrative basis. Authenticate the source and check event versions or ordering per design.

A redelivered old event must not re-grant permissions after a newer revocation. Audits alongside source versions aid investigation, yet state-update mechanisms must still prevent that bug themselves.

## 8. Tracking effectiveness of revocations and grants

Example:

```text
09:00  Grant assignment at permission store, version 42.
09:01  API A receives version 42.
09:02  Revoke assignment at permission store, version 43.
09:03  API A receives version 43.
```

Permission store audits prove two changes occurred at 09:00 and 09:02. If API A keeps a stale cache until 09:03, the lag must be understood and checked against system objectives.

Self-contained access tokens can carry a snapshot of old permissions. If an API only verifies signature and expiration without a change-checking mechanism, the token may continue being accepted until expiration.

Therefore, a revocation report should distinguish:

- State at the permission store.
- Distribution or cache state.
- Session, token, or downstream grant state.
- Evidence at enforcement points.
- Other remaining grant relationships.

Seeing no access records after revocation time does not by itself prove all APIs enforce the new permissions; there may simply have been no requests to observe.

When effectiveness needs to be proven, combine version confirmations, state checks, and controlled test access cases per design. Evidence must reflect the exact scope checked.

Similarly, a saved grant does not guarantee the user immediately gets access if resource policies, validity times, or authentication conditions remain unmet.

## 9. Protecting permission change audit data

### 9.1. Capture sufficient diffs, avoid copying secrets

Audits can contain roles, principals, tenants, grants, policies, and resource references. This is sensitive data about the system's permission structure.

Do not log raw:

- Access tokens, refresh tokens, cookies, or private keys.
- New credentials issued alongside an administrative operation.
- Full requests or user objects containing many unrelated fields.
- Secret data inside an integration config merely because before/after is being logged.

Select fields directly related to the change. If an operation both rotates a secret and adjusts scope, audits can log the credential reference and scope change without logging old or new secret values.

Actor-entered strings such as reasons or descriptions must be bounded, serialized, and rendered safely. Do not let that content forge fake records via control characters or inject content into audit viewing pages.

### 9.2. Those who change permissions cannot implicitly alter history

The audit store must control write, read, and modify or delete permissions per defined responsibilities. Append-only storage, integrity protection, or tamper-resistant storage can be used as needed.

Those mechanisms protect records after receipt, yet do not by themselves prove original content is accurate. The emitter must still accurately log actor, state, and outcome.

Viewing, exporting, or changing audit configuration are also actions requiring governance. An account authorized to grant roles in tenant A does not implicitly hold permission to read the entire permission structure of tenant B.

### 9.3. Historical reconstruction capability

To answer "What permissions did Lan have at time T?", the following may be needed:

```text
Baseline state before T
+ assignment and group membership changes
+ role or policy versions
+ tenant and resource scopes
+ validity intervals
+ sharing or delegation grants
+ applicable contextual conditions.
```

An event list missing baseline state or definition versions may be insufficient to recompute permissions.

Even when permission configuration is reconstructed, concluding about an actual request may still require API decision logs, cache versions, and that request's context. Configuration state and per-request decisions are two complementary layers of evidence.

## 10. Required test scenarios

| Scenario | Expected outcome |
| --- | --- |
| Actor has authority to grant role in tenant A | Audit accurately records actor, target, role, and scope A |
| Actor only administers A but requests grant in B | Denied; no event asserting grant was applied |
| Request declares actor differing from authenticated identity | Actor taken from server-verified context |
| Approval for read permission but request altered to admin | Mismatched approval not used to complete change |
| Transaction rolls back | No event emitted asserting change committed |
| Unable to write durable audit when contract mandates it | Executes defined failure and recovery policy |
| Two actors concurrently update stale state | Does not overwrite and lose changes; audit accurately reflects conflict |
| Client retries after lost response | Does not create fake new grant or change event |
| Pipeline redelivers same event | Deduplicated without counting extra operations |
| Bulk partially succeeds | Exact visibility into which targets changed and which did not |
| Remove a role while indirect grant remains | Does not claim total loss of permissions without full evaluation |
| Edit role definition used by many users | Version and diff exist to trace impact |
| Future-dated or self-expiring permission | Distinguishes configuration save time from validity window |
| Revoked at source while API caches old permissions | Accurately reports enforcement scope and latency |
| Automated task receives late lifecycle event | Does not use stale state to unlawfully re-grant permissions |
| Before/after passes through serializer and error branches | No credentials or out-of-scope data leaked |
| Admin of tenant A searches or exports B's audit | Blocked by history viewing permissions |

A permission change event has value when it pinpoints the exact change that occurred, the responsible subject, and the affected scope. Complete investigative capability also requires linking that record to approval workflows, permission versions, and enforcement evidence, especially when systems distribute permissions via tokens, caches, and multiple services.
