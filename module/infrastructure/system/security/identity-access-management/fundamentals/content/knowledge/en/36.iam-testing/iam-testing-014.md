# Audit Event Test

## 1. What Does Audit Event Testing Prove?

An **audit event test** checks that the system creates, persists, forwards, and exposes audit events according to its contract. In IAM, events must explain who performed or attempted which action, on which object, in which scope, and with what outcome.

For example, an administrator grants a role to a user. Checking that the API returned success and the role appeared in the database only proves the business change. You must also verify audit evidence records the right actor, right recipient, right scope, and right committed outcome.

Conversely, a log line reading "grant role success" does not prove the role was actually granted. The transaction may have rolled back after logging, the event may cite the wrong actor, or the data may never reach the audit store.

Test suites must cover **semantic accuracy, completeness, durability, correlation, and access control**, while ensuring the audit pipeline itself neither leaks credentials nor causes unintended business side effects.

## 2. Distinguishing Audits, Diagnostic Logs, and Metrics

| Data Type | Typical Purpose | What It Cannot Replace Alone |
| --- | --- | --- |
| Audit event | Explains operations, subjects, scope, and audit-relevant outcomes | Full process-level debug details |
| Diagnostic log | Investigates technical root causes, errors, and execution state | Complete evidence for every privilege change |
| Metric | Observes rates, counts, latency, and aggregate health | Exact reconciliation of who changed whose permissions |
| Trace | Follows one execution path across components | Durability and retention guarantees of audits |

A system might share collection infrastructure across types, yet contracts and lifecycles still differ. A metric counting 10 role grants does not identify the 10 specific changes. Sampled traces also do not prove every privileged operation left evidence.

Never treat calling a logger at `INFO` level as complete auditing. Know how events are classified, whether log configs can suppress them, where they are durably stored, and who may access them.

## 3. Building an Event Catalog from IAM Behavior

Before writing assertions, identify which behaviors require events and the semantics of each event.

| Behavior | Outcomes to Consider | Critical Details in Tests |
| --- | --- | --- |
| Login | Success, failure, dependency error | Never attach verified identity to unaccepted self-declared data |
| Enroll/remove MFA | Request, completion, rejection | Right actor, target account, and outcome |
| Create/revoke credential | Completion, unauthorized, error | Never log credential values or secrets |
| Grant/revoke role | Committed change, denial, no-op | Right role and scope; never log success on rollback |
| Disable account | Request, target application, outcome | Never equate emitting an event with blocking access everywhere |
| Access decision | Allow/deny as needed, evaluation error | Distinguish policy denial from system error |
| Policy/trust change | Request, approval, publish, failure | Right version, scope, and authorized actor |
| Audit access/export | Success or denial per policy | Never leak data from other tenants |

Event names and counts depend on design. One request need not emit exactly one audit event. An asynchronous operation may emit request-received, per-target applied, and completion events, provided states are never conflated.

The catalog must be a governed input to the test suite. Never capture whatever log lines the current implementation happens to emit and treat that as the complete specification.

## 4. Defining the Contract for an Event

### 4.1. Fields to Consider

An event contract should specify required fields, optional fields, data types, size limits, and value sources.

| Field Group | Examples | What to Prove |
| --- | --- | --- |
| Event identity | `event_id`, `schema_version`, `event_type` | Classifiable, reconcilable, and deduplicatable per design |
| Timestamps | `occurred_at`, `received_at` | Distinguish action time from collector ingestion time |
| Source | Service, environment, instance, or authenticated origin | Prevent clients from spoofing the issuing system |
| Subject | `actor_ref`, actor type, delegation context | Exact verified principal without confusing actor and target |
| Target/scope | `target_ref`, tenant, resource scope | Tied to the exact processed target |
| Action/outcome | Action, outcome, reason class | Reflects real state rather than inferred from HTTP status alone |
| Correlation | Request/job/decision reference | Links related steps without carrying credentials |
| Minimal delta | Permissions added/removed or relevant version | Explains business change without dumping full profiles |

This illustrates contract structure, not a mandatory schema for every system. OWASP also recommends defining event data by purpose and testing logging mechanisms, log-system failures, and log data access controls. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

### 4.2. Illustrative Event for a Role Change

```json
{
  "event_id": "audit-test-event-41",
  "schema_version": 1,
  "event_type": "role_assignment_changed",
  "occurred_at": "2026-01-15T08:30:00Z",
  "source": "iam-role-service",
  "environment": "test",
  "actor_ref": "admin-test-7",
  "actor_type": "human",
  "target_ref": "subject-test-42",
  "tenant_ref": "tenant-test-a",
  "action": "role.grant",
  "role": "course_editor",
  "resource_scope": "course-test-12",
  "outcome": "SUCCESS",
  "request_ref": "request-test-52",
  "policy_version": "role-policy-test-v3"
}
```

In this example, `SUCCESS` means the role change committed in the source system. It does not mean every downstream app has received and applied that privilege. If downstream tracking is needed, use events/states with distinct semantics.

Test identifiers illustrate actor and target relationships. In real systems, such references can still link to individuals and require protection; using references does not automatically anonymize data.

## 5. Verifying the Provenance of Actor, Target, and Outcome

### 5.1. Never Take Actor from Self-Declared Body or Headers

A request might include `actorId` or a username in input data. Tests must prove those values do not replace the verified principal when constructing audit events.

For instance, admin A submits a role-grant request with `actorId=B` in the body. If permitted to run, the event must still reflect actor A from the authoritative security context, or the request must be rejected per contract. Never credit B as the actor merely because the client proposed it.

Proxy metadata such as source IP also requires trust classification. Never treat an arbitrary forwarded header as definitive proof of a device or user.

### 5.2. Failed Logins Have No Accepted Identity Yet

When authentication fails, the system knows only a claimed identifier. If recorded for investigation, represent its unverified status clearly and bound data per policy.

Never mark `authenticated=true` or link a privileged account solely from claims inside a rejected token. If a test alters `sub` in an invalid token, the audit must never treat that `sub` as a proven actor.

### 5.3. Distinguishing Actor, Subject, and Target

In admin operations, the actor is the administrator and the target receives the change. In services acting on a user's behalf, the actor may be a workload while the represented subject is the user per a verified relationship.

Tests must verify these roles independently. A change must never be recorded as self-executed by the recipient when actually applied by an administrator or automated workflow.

For client-requested targets not found or unverified, never turn self-declared input into authoritative metadata. Use schemas/categories separating "requested target" from "processed target" where that distinction matters.

## 6. Success, Failure, and Rollback Must Carry Accurate Semantics

### 6.1. Never Record Committed Success Before Commit

A common bug emits `role_assignment_changed: SUCCESS` right after permission checks, before the role-update transaction finishes. If the database rolls back, the audit creates false history.

A test case should intentionally fail the write step or roll back the transaction and verify:

- The role is absent from business state.
- No event claims the change committed successfully.
- An attempt/failure event exists if required by contract, with matching outcome and reason.

Attempt events may need to persist even when business transactions roll back. Attempt recording must be designed separately; placing every event inside the same rolled-back transaction can erase evidence of failed attempts.

### 6.2. Denied Differs from Error

An actor lacking permission to grant roles should yield a policy denial. A database outage after the actor was authorized is a processing error. Both fail to complete the change, yet audits must distinguish root causes appropriately.

Similarly, an accepted async job must never log as applied across all targets. Tests should verify `REQUESTED`, `ACCEPTED`, `APPLIED`, and `FAILED` milestones per contract rather than collapsing every positive API reply into end-to-end `SUCCESS`.

### 6.3. No-Op Operations

Re-granting an existing role may be designed as an idempotent success producing no new change. The contract must define whether to emit an attempt event, no-op event, or retain only the initial change event.

Do not demand every retry emit a new "role added" event when nothing changed. Nor silently drop all repeated requests if the organization needs attempt evidence. Check exact semantics and correlation keys per event type.

## 7. Testing Durability and Event Pipelines

### 7.1. Separating Milestones Instead of Saying "Logged"

```text
Operation evaluated/executed
  → event constructed per contract
  → durably persisted at chosen commit point
  → forwarded through pipeline
  → collector ingests and stores
  → event queryable via authorized access
```

A test spy seeing a `recordAudit()` call proves only that the call ran. It does not prove the event survives process crashes, reaches the collector, or queries cleanly under exact tenant filters.

Each test layer must state which milestone it proves. Claims like "end-to-end audit passes" apply only after testing the full path and contract timing requirements.

### 7.2. Transactional Outbox and Business Outcomes

If using an outbox, business changes and success-event intent can persist within the same local transaction. Tests must verify atomicity: commit saves both; rollback leaves no outbox event claiming success.

Dispatchers then retry forwarding on failure. Durable outbox storage alone does not prove collector ingestion; separate cases must test forwarding and final verification. Nor does an outbox capture all attempt types if attempts roll back with the transaction.

### 7.3. Crash Points and Lost Responses

An illustrative failure matrix:

| Failure Point | What to Verify |
| --- | --- |
| Before business/outbox commit | No committed business change or success event |
| After commit, before dispatcher sends | Event remains intact for forwarding on recovery |
| Collector stored, response lost | Redelivery does not create two distinct logical changes |
| Dispatcher restarts | Resumes from durable state without dropping events |
| Collector ingested, indexing lags | Distinguish durable storage from query lag; do not report lost data prematurely |
| Invalid payload | Defined error/alert path rather than silently dropping mandatory events |

These cases pinpoint where acknowledgments, idempotency, or reconciliation are required. Never infer crash resilience simply from repeated happy-path runs passing.

## 8. Retries, Duplicate Events, and Ordering

### 8.1. Deduplicating by the Right Logical Unit

At-least-once delivery pipelines can deliver the same event multiple times. Stable `event_id` values per logical event enable consumer deduplication. Tests should simulate redelivery and verify query/reconciliation results per contract.

Each new failed login is a new event, even with the same claimed user and reason. Never deduplicate on username and action in ways that drop genuine attempts. Likewise, repeated admin requests may create distinct attempt records alongside a single committed role change.

If the same `event_id` arrives with altered contents, never silently overwrite the earlier record. Handle as a conflict or investigable anomaly per design; tests must prove deduplication cannot become an evidence-tampering vector.

### 8.2. Do Not Force Global Ordering from Timestamps

Events from multiple services arrive out of order, clocks drift, and indexes lag. Keep occurrence time, receipt time, and causal links distinct.

If per-account ordering is required by contract, use managed versions/sequences. Tests should prove a role grant followed by a role revocation remains interpretable when transport reverses order, rather than sorting by collector ingestion time and misreading permissions as re-granted.

Never treat array order in a single-threaded unit test as proof distributed systems will always emit identical ordering.

## 9. Testing When the Audit Path Fails

### 9.1. Behavior Must Match Operation Type

There is no single response to every logging failure. For operations requiring durable proof before accepting changes, design may mandate atomic commit with audit/outbox and rejection or rollback if persistence fails.

For async forwarding of already durable records, temporary collector outages may allow continued processing within defined buffer, time, and capacity bounds. Distinguish collector lag from losing capacity to persist new evidence.

Suites must pull expectations from each operation's contract. Never assume all functionality stops on log errors, nor assume mandatory audits drop silently to keep granting privileges.

### 9.2. Failures to Simulate

| Failure | Critical Assertion |
| --- | --- |
| Required durable write fails | No un-evidenced privilege change per contract |
| Collector unresponsive | Bounded retries and queues with observable backlog |
| Capacity/pool exhausted | Explicit overload behavior without silently dropping events |
| Serializer fails on one field | Never dump raw sensitive payloads into fallback logs |
| Repeatedly failing event | Does not block all other events indefinitely; investigable state exists |
| Invalid collector cert/connection | Never fails over to untrusted endpoints or channels |

Pipeline-failure alerts sent only into the broken pipeline itself may reach nobody. Test appropriate, bounded error-observability paths that avoid infinite log-on-log-error loops.

## 10. Sensitive Data and Log Injection

### 10.1. Check by Secret Value, Not Just Field Name

Place synthetic canary values into credentials or non-loggable fields in the test environment. After operations, verify those values never appear verbatim in audits, error logs, traces, or test-scope dead-letter payloads.

Never search only for fields named `password`, because secrets can leak inside URLs, error strings, or descriptions. Conversely, event type `password_reset_requested` is legitimate despite containing the word "password"; broad keyword bans easily create false positives.

Never put real passwords, real user tokens, MFA seeds, or real private keys into suites. Canaries must be recognizable without granting access to real resources.

### 10.2. Inputs Must Not Forge Events

Test client-supplied fields like display names or request descriptions with newlines, delimiters, control characters, and oversized strings. The goal is ensuring input cannot split into multiple records, overwrite `outcome`, spoof actors, or break collector parsers.

Structured logging does not automatically eliminate every risk: serializers, transport formats, transformations, and viewers must all handle data properly. Content rendered in audit UIs must never execute as client-supplied HTML/script.

Size limits must preserve mandatory semantics. Never truncate a JSON string mid-payload and lose the whole event, nor let one oversized field obscure actor, action, or outcome in query results.

### 10.3. Purposeful Minimization

Retain only attributes needed to explain the event. References can substitute for emails or full profiles, considering linkability and access controls on mapping tables. Hashed data does not automatically become anonymous or non-sensitive.

For privilege changes, logging added/removed permissions and scope is usually far more useful than dumping the entire principal. For credential changes, log type and safe credential references rather than secret contents.

## 11. Read, Write, Export Rights, and Evidence Protection

### 11.1. Audit Access Matrix

| Subject | Behavior to Test | Result Under Illustrative Model |
| --- | --- | --- |
| Regular app user | Query admin audits | Not permitted to read by default |
| Tenant A audit viewer | Read/export tenant A events in granted scope | Receives only permitted data |
| Tenant A audit viewer | Change filter to tenant B | Leaks no B events, stats, or exports |
| Event-emitting service | Send events in managed namespace | Can emit only within allowed scope |
| Event-emitting service | Edit/delete historical events | Does not hold this permission by default |
| Retention admin | Execute approved lifecycle jobs | Per designed privileges and retention rules |

Real matrices depend on the organization. Test APIs, viewer UIs, search, aggregations, and exports; tenant filtering on a detail endpoint does not guarantee export files are filtered properly.

### 11.2. Integrity with a Threat Model

If the system uses append-only stores, signatures, MACs, hash chains, or external checkpoints, tests must specify which tampering must be detected: content edits, actor swaps, deletions, insertions, or reordering within protected scope.

A checksum stored alongside an event cannot stop someone permitted to edit both the event and checksum. A hash chain does not prove every real action emitted an event at source. Consider store edit rights, key access, and independent evidence anchoring.

Never call audits "non-repudiable" merely because they carry timestamps or signatures. Tests only prove properties within tested mechanisms and threat models; they do not prove a human intentionally acted or that a source was never compromised.

## 12. Sample Case from Privilege Change to Audit Query

```yaml
id: AUDIT_ROLE_GRANT_SUCCESS
initialState:
  actor: tenant_a_role_admin
  target: tenant_a_user_without_course_editor
  resourceScope: course_test_12
operation:
  action: role.grant
  role: course_editor
expected:
  businessChange: committed
  audit:
    eventType: role_assignment_changed
    actor: tenant_a_role_admin
    target: tenant_a_user_without_course_editor
    tenant: tenant_a
    outcome: SUCCESS
    scope: course_test_12
    rawCredentials: absent
  delivery:
    durableRecord: present
    queryableWithin: test_contract_deadline
```

This schema illustrates test case data only, not standard configuration. Deadlines must be concrete values from the test environment contract, not unbounded waits.

Conceptual execution flow:

```text
given: controlled fixture, policy, and test identities
given: test marker/namespace to isolate from other events
when:  execute action via path under test
then:  read back business state change
then:  verify event at required durable storage point
then:  wait bounded time and query with appropriate audit permissions
then:  reconcile actor, target, scope, outcome, and forbidden data
```

Add variants for unauthorized requests, transaction rollbacks, redelivering the same event, and temporary collector outages. Variants must verify distinct outcomes rather than merely renaming cases along the same happy path.

## 13. Avoiding Flaky or False-Passing Async Tests

### 13.1. Controls and Isolated Namespaces

A query checking "role-grant event exists" might accidentally read an event from an earlier test or parallel worker. Tag cases with test-managed request/job references and isolated data rather than filtering solely by generic action names.

Do not rely on a shared static log buffer without isolation. Case A's actor and case B's target appearing in the same collector do not constitute a valid matched pair.

### 13.2. Bounded Condition Waits

Where controllable clocks exist, test timing and retries via test clocks. In integration tests, wait on query conditions up to a finite deadline and report exactly which milestone missed: unpersisted, unsent, uningested, or unindexed.

A single fixed sleep does not prove pipeline convergence. Timing out also should not simply be reported as "event permanently missing"; it indicates unmet conditions within the test window and needs supporting state evidence.

### 13.3. Scoped Absence Checks

To assert no success event exists after rollback, identify the relevant event set and a settled processing point or checkpoint. Querying too early can yield empty results even while an erroneous success sits in a queue.

With redelivering pipelines, test logical uniqueness by `event_id` and deduplication contracts rather than insisting physical deliveries always equal one. Conversely, never let deduplication drop genuine attempts bearing distinct IDs.

## 14. Bugs the Suite Must Catch

- Log lines emitted without durable records or queryability at destination.
- Actor taken from request body, actor/target swapped, or tenant taken from untrusted source.
- Success recorded before commit, followed by transaction rollback.
- Whole workflow marked complete when only queued or sent downstream.
- Retries creating two logical changes or deduplication dropping real attempts.
- Relying on ingestion timestamps to misinterpret grant-then-revoke sequences.
- Collector failures silently dropping events or triggering unbounded log loops.
- Fallback logs and dead-letter queues containing raw tokens, secrets, or full profiles.
- Tenant filters working in viewer UIs but missing in search, analytics, or exports.
- Event-emitting accounts holding unnecessary rights to edit/delete historical evidence.
- Tests reading stale events, mocking away target checks, or querying too early.

Effective audit event tests link business state to semantically accurate evidence with a clear lifecycle. Testing event provenance, commits, forwarding, querying, access rights, and sensitive data hygiene enables IAM systems to build actionable investigative history rather than merely producing more log lines.
