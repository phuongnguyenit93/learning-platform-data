# Privilege change — Logging and auditing specification for permission changes

## 1. Purpose and scope

A privilege change alters an identity's ability to perform which actions, on which resources, within which scope, and under which conditions. A single "role updated" line is usually insufficient to tell who did what, whether the change was authorized, and where the privileges actually took effect.

In the **Logging and Auditing** chapter of the `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS` module, this lesson translates information security goals and threat models into recording, traceability, and verification requirements for privilege changes.

Content focuses on:

- Scope of direct, inherited, time-bound, and emergency privilege changes.
- Distinguishing requests, approvals, data writes, and actual enforcement effectiveness.
- Models for subjects, targets, scopes, and before/after evidence.
- Durability, integrity, audit access authorization, and reconciliation.
- Testing concurrent changes, revocations, propagation failures, and recovery.

Events, schemas, thresholds, and durations in this lesson are **illustrative designs**, requiring adjustment for risk and architecture. Audits support proof and detection; an audit record does not grant permission for an operation.

## 2. Running scenario and threat model

A learning platform serves multiple organizations, where each organization is a `tenant`. The system has organization admins, support staff, and report-export services.

A business request grants a support staff member read permission on Tenant A's reports for two hours. The workflow involves a requester, an approver, and an executing service. Permissions are stored in an authorization store, then propagate to caches and enforcement checkpoints.

The team needs to answer:

- Who requested and who executed the change?
- Does the granted permission match the approved content?
- Is the recipient a human or which service?
- Which tenant, resources, and duration does the privilege apply to?
- When did data commit, and when did checkpoints begin enforcing it?
- After revocation, do old tokens or stale caches still allow access?

| Risk ID | Situation | Consequence |
| --- | --- | --- |
| R-01 | Unauthorized grant/edit, self-approval, or scope breach | Privilege escalation |
| R-02 | Logging only role names without preserving definitions or versions | Cannot explain actual permissions |
| R-03 | Logging requests or approvals as if permissions already took effect | False conclusions about security state |
| R-04 | Revocation committed while tokens, sessions, or caches hold old permissions | Access persists after privilege should have ended |
| R-05 | Altering or bypassing audits via admin paths, scripts, or direct DB access | Loss of evidence and concealment of behavior |
| R-06 | Logs contain secrets, personal data, or leak other tenants' configurations | Data leakage via the audit system |
| R-07 | Concurrent changes or replays re-grant revoked privileges | Incorrect permission state |
| R-08 | Emergency or time-bound privileges fail to terminate on schedule | Privileges persist beyond need |
| R-09 | Audit or permission store fails; recovery breaks historical links | Unable to reconcile or reopens old privileges |

## 3. Which changes fall within privilege change scope?

### 3.1. More than adding or removing roles

| Change type | Example | What must be recorded |
| --- | --- | --- |
| Direct permission grant | Letting a service read exports | Receiving subject, action, resource, conditions |
| Role or group membership | Adding a person to the support group | Group, relevant versions, scope, and inheritance paths |
| Role definition | Adding data-export capability to an existing role | Before/after versions and affected scope |
| Conditional policy | Removing tenant or access-time restrictions | Modified conditions, approval decision |
| ACL or resource permission | Letting a group download a file | Resource, recipient, effective period |
| Controlled delegation or impersonation | Service acting on behalf of a user | Initiator, executor, delegation chain |
| Time-bound privilege | Granting support access for two hours | Start time, expiration, usage controls |
| Emergency privilege | Activating incident-response capabilities | Emergency flow, scope, duration, and dedicated evidence |
| Revocation or suspension | Removing a user's or service's permissions | New revision, propagation state, and verification |

Creating, rotating, or revoking authentication credentials requires separate auditing under the identity model. It falls under privilege changes when altering access capabilities or scope; avoid collapsing every key change into one "role updated" type.

### 3.2. Effective privileges can come from multiple paths

Someone may still hold read permission through another group even after one assignment is deleted. Therefore:

> "Assignment X was revoked" does not mean "principal can no longer read resource Y."

Specifications must distinguish specific configuration changes from conclusions about effective privileges. If the goal is removing all access capability, evaluate all relevant grant paths, conditions, and enforcement points.

Changing a role definition can affect many people without any membership-addition events. Event catalogs must cover policy changes and inheritance relationships too.

### 3.3. Change paths outside the admin UI

List APIs, internal tools, deployment scripts, data imports, identity sync, and direct administrative access. A flow bypassing the application can still alter actual permissions.

If using database audits or independent signals to detect direct changes, specify ability to link to humans or services. A DB connection account proves only the observed connection identity; it does not prove who stood behind it without delegation evidence.

## 4. Distinguishing request, commit, and effectiveness

### 4.1. Three state layers

| Layer | Illustrative states | Meaning |
| --- | --- | --- |
| Request workflow | REQUESTED, APPROVED, REJECTED, CANCELLED | Administrative intent and decisions |
| Permission source change | COMMITTED, NO_CHANGE, FAILED, UNKNOWN | Outcome of updating the authoritative data source |
| Enforcement at checkpoints | PENDING, VERIFIED, PARTIAL, UNKNOWN | Evidence permissions are enforced within tested scope |

Do not use a single "success" field to merge all three layers.

For example: a request is approved, yet the transaction fails. There is no proof permissions were granted. Conversely, a transaction may commit before the response drops; the caller seeing a timeout is insufficient to conclude the change failed.

### 4.2. Commit does not prove everywhere applied it

```mermaid
sequenceDiagram
    participant R as Requester
    participant A as Approver
    participant S as Permission service
    participant D as Permission store and outbox
    participant E as Enforcement point
    R->>S: Request change with scope and duration
    A->>S: Approve defined content
    S->>S: Verify execution authority and revision
    S->>D: Write change and event in same transaction
    D-->>S: Commit confirmed
    D->>E: Distribute new revision
    E->>E: Apply and verify within scope
    E-->>S: Observation evidence of revision or decision
```

A notice saying "invalidation received" is not always equivalent to "every subsequent request used the new permissions." Evidence must bind to how checkpoints actually decide permissions.

If testing only a representative subset of points, conclusions must reflect that exact scope. Never log "revoked system-wide" while part of the services remains unverified.

### 4.3. Revocation needs clear behavioral milestones

For the example, policy requires checkpoints in scope not to keep using an old permission revision beyond **60 seconds**. When freshness requirements cannot be met, sensitive operations are held or denied per policy.

To make that verifiable, design must specify:

- How caches learn revisions or bound staleness.
- How tokens or sessions carrying stale permission claims are handled.
- Behavior when a checkpoint loses connectivity to the permission source.
- How permissions are rechecked before operations and before releasing sensitive data when applicable.
- Limits regarding already-accepted operations or data already transferred prior to revocation.

The 60-second figure is an example choice, not a guarantee arising automatically from deleting a DB row. Deleting an assignment does not automatically invalidate every issued token.

## 5. Modeling who changes whose privileges

### 5.1. Subjects to separate

| Component | Question | Example |
| --- | --- | --- |
| Initiator | Who proposed the action? | Operations staff |
| Approver | Who authorized the change content per workflow? | Tenant owner or delegate |
| Executing principal | Which identity invoked the write operation? | Permission management service |
| Target subject | Whose permissions were changed? | Support staff or export service |
| Delegating party | Whom is the service acting for, via what link? | Referenced delegation chain |
| System source | Which component generated an automated change? | Expiration mechanism or identity sync |

A service executing on behalf of a user must not log itself alone as responsible and lose the initiator. Conversely, never trust a client-sent `requested_by` field without verification.

### 5.2. Identity and trust levels

Actors in audits must come from authenticated contexts or trusted administrative sources. Display names, emails, and unverified claims do not replace `principal_ref`.

If an action requires step-up authentication, record the satisfied context reference and level used—never log auth codes, tokens, or secrets.

Separation of duties must not be checked superficially by two differing account strings if policy requires two independent humans. Design must define identity linking and verifiable bounds.

### 5.3. Approvals must bind to exact executed content

A generic `approval_ref` is insufficient if the caller can alter tenant, role, or duration after approval.

Approval content must bind to scope, target, permissions, conditions, and relevant policy or role versions. When a role definition changes in a way that expands privileges before execution, re-evaluate per defined rules; never assume the same `role_id` always keeps the same meaning.

## 6. Recording before/after at the right granularity

### 6.1. Configuration changes vs. effective privileges

An assignment record must specify before/after of **that assignment**, without pretending to represent the principal's entire permission set.

New grant example:

```json
{
  "assignment_ref": "asg_68c1",
  "before": null,
  "after": {
    "subject_ref": "principal_support_17",
    "role_ref": "REPORT_SUPPORT_READER",
    "role_version": "3",
    "tenant_ref": "ten_opaque_a",
    "resource_scope_ref": "scope_reports_weekly",
    "valid_from": "2026-11-27T09:00:00Z",
    "valid_until": "2026-11-27T11:00:00Z"
  }
}
```

`before: null` here means the assignment did not previously exist in the checked permission source. It does not mean the principal held no other permissions beforehand.

### 6.2. Versioned roles, policies, and manifests

To explain history, role definitions, policies, and conditions used at the time of change must remain retrievable. Retain immutable versions or references to protected manifests.

Fingerprints help verify content matches a known version, yet do not by themselves show which permissions sit inside that version. Retaining only hashes while deleting all definitions leaves many investigative questions unanswerable.

When changes affect a large number of principals, record versions and scope manifests rather than stuffing a giant list into one event. Distinguish the computed affected set, the verified set, and unknown portions.

### 6.3. Sensitive data in diffs

Permission policies can also reveal resource structures or organizational info. Diffs need appropriate access permissions and retention schedules.

Never log private keys, admin tokens, cookies, auth payloads, or connection strings. Free-form reasons and approval notes must be bounded, sanitized, or stored in separately permissioned records; never dump all contents directly into logs.

## 7. Illustrative commit event schema

```json
{
  "event_id": "evt_c493",
  "event_type": "PRIVILEGE_ASSIGNMENT_COMMITTED",
  "schema_version": "1",
  "change_ref": "chg_8e21",
  "command_ref": "cmd_902b",
  "request_ref": "req_0f67",
  "occurred_at": "2026-11-27T09:00:00Z",
  "actor": {
    "initiator_ref": "principal_ops_12",
    "executor_ref": "service_access_manager",
    "delegation_ref": "delegation_84c"
  },
  "subject": {
    "type": "HUMAN",
    "principal_ref": "principal_support_17"
  },
  "scope": {
    "tenant_ref": "ten_opaque_a",
    "resource_scope_ref": "scope_reports_weekly"
  },
  "assignment_ref": "asg_68c1",
  "change_kind": "GRANT",
  "diff_ref": "diff_772a",
  "approval_ref": "approval_26b",
  "authorization_decision_ref": "decision_8d3",
  "policy_version": "policy_19",
  "source_revision": "847",
  "mutation_outcome": "COMMITTED",
  "enforcement_state": "PENDING"
}
```

### 7.1. Meaning of the references

| Field | Function | What must not be inferred |
| --- | --- | --- |
| `event_id` | Deduplicates the same event on retransmission | Every event sharing `change_ref` is a duplicate |
| `change_ref` | Links the entire logical change | Already committed or effective |
| `command_ref` | Links command and anti-re-execution mechanism | Anyone possessing this ID is granted access |
| `approval_ref` | Points to approved decision and content | Any operation with same `role_id` is accepted |
| `authorization_decision_ref` | Proof of actor's execution permission at request point | Target subject's privileges already applied |
| `source_revision` | State version at authoritative source | All caches already saw that revision |
| `diff_ref` | Before/after within defined scope | Principal's full effective privileges |
| `enforcement_state` | Verification status at event milestone | Old event may be overwritten retroactively to `VERIFIED` |

### 7.2. Related events must not overwrite history

Rejected requests emit dedicated events with permitted outcomes and reasons. Commands making no state change may record `NO_CHANGE`; do not call them "granted extra permissions."

When propagation verification completes, emit a new event linking `change_ref`, revision, checkpoints, and observed evidence. Never edit the old commit event to hide the `PENDING` interval.

If initially unknown whether a transaction committed, record that observed status and reconcile. Once concluded, append an event with clear provenance; never fabricate a history pretending outcomes were known upfront.

## 8. Recording changes and evidence consistently

### 8.1. Transactional outbox for the permission source

If the permission store and outbox sit within a suitable transaction boundary, design can write the privilege change and event record in the same transaction.

```text
begin transaction
    require authorized executor and approved change content
    require expected source and policy revisions
    apply assignment mutation
    append outbox record with stable event_id and change_ref
commit
```

Outbox entries are forwarded only after commit. If writing mandatory outbox records fails inside the transaction, the normal flow must not commit the change while pretending sufficient audit exists.

This mechanism closes the gap between writing the permission source and recording delivery intent. It does not prove the collector received it, checkpoints applied it, or no bypass change paths exist.

### 8.2. Separating audits from privilege distribution channels

Systems may have both an audit channel and a data-update channel for checkpoints. Both channels need dedicated authority and contracts.

An audit event read from an investigation store must never become a permission-grant command. Privilege distribution messages must verify source, version, scope, and applicability per defined ordering or dependencies.

Even if sharing messaging infrastructure, separate emit permissions, message types, consumers, and replay modes. Someone permitted to read audits does not inherently hold permission to issue admin commands.

### 8.3. Indeterminate outcomes and idempotency

Change commands carry deduplication keys within defined scopes bound to content. Concurrent requests for the same command do not create multiple logical changes.

After timeouts, the system reconciles `command_ref` and the permission source rather than unconditionally sending a new grant command. Same key with differing content is rejected per contract.

Specifically, if an initial grant completed and privileges were later revoked at a higher revision, replaying the old grant command must not re-grant privileges. The system may return permitted historical info or results per contract, while distinguishing old commits from current permissions.

### 8.4. Concurrent changes and ordering

For example, two admins edit the same assignment simultaneously: one revokes, the other extends expiration. If both write from stale snapshots without controls, the final outcome might resurrect privileges.

Enforce expected revisions, atomic constraints, or equivalents. Audits record exact before/after states of committed changes rather than treating stale client-sent data as truth.

Consumers must not blindly apply messages by arrival time. Revisions need clear scope, such as assignment or policy aggregates; never assume distributed sources share one global counter. When revisions or dependencies are missing, reconcile rather than overwriting newer state with old events.

## 9. Revocation, expiration, and emergency privileges

### 9.1. Revocation must be checked where privileges are used

Permission sources, caches, tokens, and decision points may have differing lifecycles. Revocation events must link:

- Modified target and grant path.
- Source revision and observation time.
- In-scope checkpoints.
- Application evidence or unverified portions.
- Behavior when freshness fails.
- In-flight operations and recheck points when needed.

Tests must use tokens or sessions issued prior to revocation. Testing only newly created sessions after the change fails to verify risk from old sessions.

If the principal retains permissions via another path, results must state the assignment was removed while access capability may remain. When requiring full access removal, supply mechanisms and evidence matching that goal.

### 9.2. Expiration cannot rely solely on cleanup jobs

Temporary privileges need `valid_from` and `valid_until` with defined time semantics. Checkpoints must evaluate time conditions by design rather than merely waiting for a scheduler to delete the assignment.

Expiration jobs may update states or emit evidence, yet job delays must not implicitly extend privileges. Audits should distinguish condition-based expiration time from when cleanup jobs ran.

Clock shifts or poor time quality require policies. Never use client-sent timestamps as authoritative sources to extend privileges.

### 9.3. Emergency privileges require a dedicated flow

Emergency access flows need scope, duration, identity, referenced reason, and dedicated audit requirements. Policy must specify when prior approval is required vs. post-hoc review.

Never auto-activate emergency privileges in a `catch` block when normal granting fails. Activation, usage, extension, and termination events for emergency privileges must all be observable.

Do not record only "emergency mode enabled" and ignore privileged usage. Sensitive activities within that window must link to emergency context when required.

### 9.4. When auditing fails during emergency revocation

A collector outage need not block changes if the source still durably writes permissions and outbox records per contract. Separate forwarding failures from inability to write source evidence.

If the permission source or mandatory evidence cannot write, teams need policies for granting more privileges vs. revoking. Never let an arbitrary audit-skipping branch become a grant path.

When emergency access blocking is needed, use a pre-designed dedicated control flow with authority, scope, independent evidence, and reconciliation. For instance, suspending an identity at another checkpoint must be recorded and verified at that point. Do not say "revoked everywhere" when only one channel was blocked.

## 10. Audit pipeline, data protection, and coverage

### 10.1. Emitters and collectors

Emitters generate only approved fields from trusted contexts. Actors, tenants, and decisions are not taken verbatim from client bodies.

Collectors authenticate sources, validate schemas, enforce size limits, and scope. Invalid messages follow data policy; never push raw secret-bearing payloads into dead-letter queues.

Each tier requires bounded buffers, retries, and resource limits. Audit-committed privilege change events are unsampled; traces or diagnostic logs may use separate policies.

### 10.2. Integrity and its limits

Least-privilege writes, transport protection, modification/deletion controls, checkpoints, and tamper detection help protect evidence.

Hashes or signatures need trust roots and protected keys. They do not prove the source recorded every change, no bypasses exist, or source-emitted content is always truthful.

Reconciliation compares permission-source changes against received events, approvals, and applied states. Signals from admin paths or DBs can supplement detection of out-of-band changes.

### 10.3. Audit read permissions

Permission structure info can be sensitive. Audit viewing rights must not be inferred from routine resource admin permissions.

In the example:

| Audit access role | Appropriate scope |
| --- | --- |
| Tenant support | Change info belonging to assigned tenant at permitted detail level |
| Security investigation | Data needed for duties, with access auditing |
| Pipeline operations | Delivery status and health; not granted reading all diffs by default |
| Retention admin | Lifecycle execution per policy, with dedicated controls |
| Privilege distribution consumers | Receive only authoritative messages for applying permissions; never use audit store as command API |

Do not allow reading diffs, approvals, or delegation chains simply because callers know `change_ref` or `request_ref`.

### 10.4. Retention and historical definitions

Plans must specify durations for events, diffs, role/policy definitions, approvals, copies, indexes, and exports.

Version definitions must remain retrievable as long as related events are needed for investigation. If reference data has expired or is unavailable, tools must display that limit rather than interpreting historical `role_id`s using current definitions and assuming accuracy.

"Do not modify business events" does not mean infinite storage. Expiration, deletion, and retention exceptions require authorized processes, not history-editing to conceal behavior.

## 11. Reconciliation and detecting suspicious changes

### 11.1. Multi-layer reconciliation

| Comparison | Gaps detectable |
| --- | --- |
| Permission source vs. outbox and audit store | Changes missing events or undelivered |
| Commit content vs. approved content | Altered scope, permissions, or duration |
| Source revision vs. enforcement checkpoints | Slow propagation, stale caches, or invalidly active tokens |
| Role definitions vs. approved set | Indirect privilege escalation via roles or policies |
| Time-bound privileges vs. active conditions | Overdue privileges or failed expiration jobs |
| Direct admin changes vs. standard commands | Bypass paths or missing actor correlation |

In the example, permission-source and audit reconciliation runs at least once every **5 minutes** during normal operation. Freshness checks for revocations at checkpoints must still meet the dedicated **60-second** limit; a 5-minute reconciliation job does not replace that requirement.

### 11.2. Signals warranting review

Signals may include self-grants, cross-tenant scope breaches, adding export rights to common roles, repeated temporary-privilege extensions, rapid revoke-then-regrant cycles, or changes outside approved schedules.

Each rule needs data sources, windows, exception conditions, and interpretation guidelines. Off-hours changes or bursts in a short span do not automatically prove an attack.

Teams may require alerts on high-privilege changes lacking valid approvals or audit gaps within **5 minutes of detection**. Measure detection latency and alert delivery latency separately; never conflate the two quantities.

### 11.3. Responses must not worsen the situation

Automatically reverting every suspicious change could re-grant just-revoked privileges or block incident responders. If automated actions exist, specify safe states, execution authority, idempotency, and recovery impact.

Audit records are input evidence for decisions. They do not replace approvals or response policies.

## 12. Sample security requirements set

The requirements below apply to privilege changes on the illustrative platform.

| Code | Requirement and measurement criteria | Risks | Enforcement point, owner |
| --- | --- | --- | --- |
| PC-01 | Event catalog covers grants, revocations, scope/duration edits, memberships, role/policy definitions, and emergency flows across all identified change paths | R-01, R-02, R-05 | Change map and producers; access management team |
| PC-02 | Audits separate initiator, approver, executor, and subject from trusted context; self-declared actors or tenants never populate authoritative fields | R-01, R-06 | Admin APIs, delegation, schema; identity team |
| PC-03 | Executed content matches approved subject, scope, permissions, conditions, and versions; actor permission checked at commit by design | R-01, R-02 | Permission checkers, transactions; authorization team |
| PC-04 | Events distinguish request, approval, mutation, and enforcement; never mark VERIFIED solely due to commit or sent invalidation | R-03, R-04 | Workflows, permission sources, checkpoints; workflow team |
| PC-05 | Permission source changes and mandatory outbox share transactions in standard flows; never commit changes when mandatory evidence fails within transaction | R-05, R-09 | Permission source transactions; data team |
| PC-06 | Diffs reflect exact before/after of change scope, revisions, and retrievable version definitions; broad changes use protected manifests | R-02, R-06 | Permission sources, history stores; data team |
| PC-07 | Resending same command causes no duplicate execution; duplicate events never inflate change counts; stale commands never re-grant permissions revoked in later revisions | R-07 | Idempotency, dedup, revision controls; workflow team |
| PC-08 | Concurrent changes verify revisions or equivalents; consumers never overwrite newer state with older messages | R-07 | Permission sources, consumers; authorization team |
| PC-09 | Checkpoints never use stale permission revisions past 60 seconds within committed scope; when freshness fails, sensitive operations cannot proceed under stale permissions | R-04 | Caches, token/session policy, decision points; platform team |
| PC-10 | Time-bound privileges have expiration checked at usage points by design; emergency privileges have dedicated scope, duration, usage, and termination events | R-08 | Policy engine, emergency flows; authorization team |
| PC-11 | Events contain no tokens, cookies, private keys, or auth payloads; diff and audit reads/exports authorized by duty, tenant, and detail level | R-06 | Producers, collectors, audit APIs; data and security teams |
| PC-12 | Audit-scoped privilege change events are unsampled; source-audit reconciliation runs at least every 5 minutes; gap or invalid high-privilege alerts fire within 5 minutes of detection | R-05, R-09 | Pipeline, reconciler, detector; operations team |
| PC-13 | Audit replays never issue grant commands; recovery preserves IDs, history, and revisions, verifying current permissions before reopening sensitive flows | R-07, R-09 | Replay, runbooks, supervisors; operations team |
| PC-14 | Events, approvals, diffs, and referenced definitions have consistent retention schedules; lifecycle covers copies, backups, indexes, and exports | R-02, R-06, R-09 | Audit and history stores; data team |

PC-01 must mark controlled paths, supplemental-monitoring-only paths, and uncovered gaps. Never claim 100% coverage simply because application producers always emit logs.

PC-09 must be tested with disconnections, old tokens, and in-flight requests. If any point misses the threshold, document the scope and redesign—never relabel events to claim revocation succeeded.

PC-12 must monitor health of the reconciler and detector themselves. "No alerts" does not prove pipelines or privilege changes are normal.

## 13. Acceptance and evidence matrix

Use synthetic principals, tenants, permissions, and resources in controlled environments. Observe source data, events, and decisions at permission-usage points.

| Case | Conditions and actions | Expected outcome | Requirement |
| --- | --- | --- | --- |
| AT-01 | Grant, revoke, edit duration, modify role, and memberships across listed paths | Events have accurate type, scope, and source; uncovered paths explicitly noted | PC-01 |
| AT-02 | Service executes for user with separate approver | Initiator, approver, executor, subject, and delegation traceable; self-declared fields ignored | PC-02 |
| AT-03 | Alter scope or role version after approval | Blocked or requires re-evaluation per contract; altered content never executes | PC-03 |
| AT-04 | Approval succeeds while transaction fails; another case commits then drops response | Approval never confused with commit; indeterminate outcomes reconciled | PC-04 |
| AT-05 | Mandatory outbox write fails inside transaction | Standard flow does not commit privileges lacking mandatory audit | PC-05 |
| AT-06 | Collector stops while source and outbox remain durable | Backlog tracked, bounded retries; not treated as source loss or skipped audit | PC-05, PC-12 |
| AT-07 | Edit role definition affecting many principals | Versions and scope manifests recorded; not logged solely as individual memberships pretending role unchanged | PC-06 |
| AT-08 | Send identical commands concurrently; retransmit same event multiple times | One logical change, no inflated counts; attempts traceable | PC-07 |
| AT-09 | Grant permission, revoke, then resend old grant command | Does not re-grant; distinguishes command history from current state | PC-07 |
| AT-10 | Two admins simultaneously revoke and extend same assignment from stale revision | Conflict detected or handled consistently; revocation not lost to blind overwrite | PC-08 |
| AT-11 | Consumer receives old message after newer message | State does not regress; gaps or missing dependencies reconciled | PC-08 |
| AT-12 | Revoke while old caches, tokens, and sessions remain; add partition scenarios | Old permissions unused past threshold; stale points halt sensitive actions | PC-09 |
| AT-13 | Pass `valid_until` while expiration job is stopped | Expiration still enforced by design; permissions never auto-extended | PC-10 |
| AT-14 | Activate, use, and terminate emergency privileges | Scoped and time-bound; dedicated events, never mixed with normal fallbacks | PC-10 |
| AT-15 | Submit reason with fake secret; Tenant A user reads Tenant B diff or uses only `change_ref` | No secret leakage; unauthorized access denied | PC-11 |
| AT-16 | Intentionally create source change missing audit and high-privilege change mismatching approval | Reconciliation detects within design scope; alerts within measured window | PC-12 |
| AT-17 | Restore snapshot predating revocation, replay audits, and old commands | Audits create no grants; privileges stay unrevived; reopened post-reconciliation | PC-13 |
| AT-18 | Read old events after role change, then test expiration lifecycle on test data | Explained by historical definitions or limits reported; copies handled per policy | PC-06, PC-14 |

An admin error response does not prove permissions remained unchanged. A `REVOKE_COMMITTED` event also does not prove every checkpoint denied access. Evidence must verify corresponding milestones.

For AT-12, measure across the defined checkpoint set and timing conditions. Test before, during, and after the 60-second threshold, plus behavior when freshness cannot be verified. Do not check merely whether invalidation events arrived.

Evidence packages may include source state and revisions, sanitized events, approval/diff references, authorization decision results, and pipeline metrics. Never use real admin keys or tokens as test markers.

## 14. Operations and incident recovery

### 14.1. Metrics reflecting real progress

Track request counts, committed changes, remaining PENDING/PARTIAL/UNKNOWN counts, enforcement latency, backlog age, and audit gaps.

Never use emitted event counts as effective change counts. Never use deleted assignment counts as principals losing all permissions.

Principal IDs, `change_ref`, or diff contents should not be unbounded metric labels. Aggregate metrics along approved dimensions; detailed data belongs in authorized stores.

### 14.2. Investigating a suspicious change

1. Verify actor, delegation chain, and authentication level used.
2. Compare requested, approved, and committed content.
3. Inspect role/policy versions and alternate grant paths.
4. Identify applied scope, unknown portions, and privilege usage activity.
5. Select responses per policy, avoiding blind reverts that re-grant permissions.
6. Preserve needed evidence and reconcile post-handling.

Never attribute blame solely from display names in notes. Never conclude zero escalation because "no logs seen" if change paths or pipelines have gaps.

### 14.3. Reopening after restore or rollback

Old snapshots may hold pre-revocation assignments, stale role definitions, and stale checkpoints. Token stores, caches, external services, and audits may sit at different points.

Keep sensitive flows controlled until current permission sources and enforcement states are established. Historical events aid reconciliation, never acting as re-grant commands.

When reconstructing events, state provenance, supplementation time, and conclusion limits. Never fabricate a `VERIFIED` chain to make dashboards match. Investigative copies, exported diffs, and quarantined messages require appropriate permissions and retention.

## 15. Common design mistakes

| Mistake | Why non-compliant | Fix |
| --- | --- | --- |
| Logging only "role updated" | Missing actor, subject, scope, version, and before/after | Events by change type with full references |
| Treating approval as active permission | Skips transactions and propagation | Separate workflow, mutation, and enforcement |
| Keeping `role_id` without definition | History interpreted using current permissions | Immutable versions or retrievable manifests |
| Deleting one assignment means zero access | Access may remain via other inheritance paths | Evaluate target of effective privileges accurately |
| Testing revocation only with new sessions | Old tokens or caches may retain access | Test old sessions, freshness, and partitions |
| Re-running old commands after restore | Can re-grant revoked privileges | Idempotency and revisions against current state |
| Audit replay shares command consumers | Historical data executes admin actions | Separate authority and replay modes |
| Skipping audit when logger fails to grant | Creates bypass path | Mandatory audit transactions and dedicated emergency flow |
| Assuming log hashes suffice against tampering | Misses omissions or dishonest sources | Reconciliation, independent sources, clear trust assumptions |
| Logging full diffs with secrets | Creates new leakage vectors | Field allowlists, references, and least privilege |
| Zero alerts means zero wrong changes | Detector or pipeline may have stopped | Separate health signals, freshness, and gaps |

## 16. Applied exercise

A system logs `actor`, `target`, and `role=admin` when an admin clicks Save. Events lack role versions and fail to distinguish approval from commit. Revocation deletes the assignment yet old tokens still carry permissions. After a restore, the replay tool resends all grant events to the admin consumer.

Develop:

1. A map of privilege change paths, including memberships, role/policy definitions, and resource permissions.
2. A schema separating initiator, approver, executor, subject, scope, and before/after evidence.
3. Three state layers for requests, permission sources, and checkpoint effectiveness.
4. Six measurable requirements covering approval, durable recording, revocation, deduplication, privacy, and recovery.
5. Tests for concurrent changes, old tokens, role edits post-approval, and stale commands post-revocation.
6. A reconciliation and replay plan preventing unintended privilege re-grants.

When self-evaluating, check whether the system proves **who changed whose privileges, in which scope, under which decision, with what status and certainty**. Each effectiveness conclusion requires matching observation sources and verification scope.
