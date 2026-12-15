# Failed Deletion and Retry Mechanisms

## 1. When the "Delete" Button Works, Yet Data Still Remains

An online learning platform receives a personal data deletion request within the scope permitted by law. The profile service deletes the record in the primary database, yet the search service times out; the data warehouse temporarily fails to respond; the email provider only acknowledges receipt of the request; and a queued job stands ready to replay stale information. The application shows "Deleted successfully" because it received HTTP 200 from an internal API, while data continues to be processed across other systems.

That situation demonstrates that **issuing a deletion command**, **executing a deletion command**, and **proving the deletion outcome** are three separate steps. When networks fail, services go down, data is locked by retention duties, or a vendor returns no final result, the system must know **which errors can be retried, which errors must stop for review, how to avoid wrongful deletion, how to handle partially completed operations, and how to prove the obligation was fulfilled**.

**Failed Deletion and Retry Mechanisms** belongs to the **Data Deletion and Disposal** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. This lesson focuses on error handling across the personal data lifecycle: defining purposes, minimizing copies requiring deletion, applying Privacy by Design, coordinating data subject rights, vendor contracts, retention periods, impact assessments, and execution evidence.

> **Core Principle:** Retrying is not calling `DELETE` repeatedly until the API returns 200. A reliable system must **preserve exact deletion scope and preconditions, prevent side effects from repeated commands, detect uncertain states, check related copies, and maintain a remediation path when automated recovery fails**.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish among **requested, accepted, executing, partially completed, verified, blocked, failed, and unknown** states.
2. Identify **transient failures, permanent failures, business/legal errors, data errors, security errors, and unknown outcomes**.
3. Design **idempotent deletion commands**, bounded retries, exponential backoff, jitter, and deduplication.
4. Understand the difference between **at-least-once delivery**, business-level effectively-once processing, and the limits of "exactly once".
5. Use **outboxes, durable queues, DLQs, reconciliation, per-system adapters, and bounded workflows**.
6. Prevent **cross-tenant deletion errors, lost legal hold conditions, scope overreach, or deleting modified records** during retries.
7. Coordinate deletion across **primary DBs, replicas, caches, search, object versions, warehouses, logs, queues, AI, and processors/subprocessors**.
8. Handle **backups, restores, resurrected data, retention limits, and valid exceptions**.
9. Design **outcome verification**, monitoring, realistic SLA/SLOs aligned with actual obligations, and escalation.
10. Perform controlled fault-injection testing and incident response drills.

**Legal Scope:** GDPR and privacy principles serve as illustrative examples. Erasure rights, mandatory retention cases, processing restrictions, response deadlines, and notification duties must be determined under **applicable law, controller/processor roles, purposes, data types, and specific contracts**. This lesson does not establish universal retry counts or statutory deadlines across all activities.

## 2. Data Deletion Is a Conditional Workflow, Not Just a Database Operation

A deletion decision can originate from:

- **Retention expiry:** data reaches the approved retention period or criteria limit.
- **Data subject request:** right to erasure subject to applicable legal conditions and exceptions.
- **Account/service closure:** ending the relationship, while certain retention obligations may remain.
- **End of processing purpose:** specific data is no longer necessary for the evaluated activity.
- **Consent withdrawal** where processing relies on valid consent; exact consequences depend on applicable law.
- **Vendor offboarding:** returning or deleting data upon service termination per instructions/contract and exceptions.
- **Remediation of improperly collected/shared data:** may require restriction, deletion, or other appropriate action.
- **Architecture changes:** retiring legacy copies, staging clones, or unneeded derived datasets.

These triggers are **not uniform**. For example, closing an account may permit deleting an active profile while **not requiring immediate deletion of records lawfully bound by retention duties**. Before issuing a deletion command, determine **conditions, authority, datasets, purposes, exceptions, and involved systems**.

### 2.1. Three Questions About Correctness

1. **Should it be deleted?** Does a valid, currently active legal or business decision permit/require it?
2. **Was it deleted properly?** Was the exact data, tenant, and purpose targeted without exceeding scope?
3. **Is the obligation complete?** Have relevant copies and recipients been handled within required scope with evidence?

A technically successful `DELETE` answers only part of the second question.

## 3. Complete Lifecycle of a Deletion Task

~~~mermaid
flowchart TD
    A[Trigger: DSAR/retention/vendor exit] --> B[Verify authority and exact scope]
    B --> C[Evaluate law, purpose and holds]
    C --> D[Create versioned disposition decision]
    D --> E[Discover systems and copy lineage]
    E --> F[Create durable scoped tasks]
    F --> G[Execute via system-specific adapters]
    G --> H[Collect outcomes and evidence]
    H --> I{All applicable obligations verified?}
    I -->|No: transient failure| J[Bounded retry with revalidation]
    J --> G
    I -->|No: unknown/blocked| K[Investigate, contain or escalate]
    K --> L[Repair, valid exception or new decision]
    L --> H
    I -->|Yes| M[Close with minimal evidence]
~~~

### 3.1. Why Must "Evaluate" Precede "Retry"?

A deletion job can sit in a queue for hours; during that window, a **valid legal hold** may arise, legal conditions may shift, data may be linked to another record, or a vendor may migrate systems. Blindly replaying an old command without checking **active scope and preconditions** risks wrongful deletion.

### 3.2. Why Must "Verify" Follow Execution?

An API returning `202` may have merely queued the request; HTTP `204` may have deleted **one row**; object storage may have placed a **delete marker** while retaining prior versions. You must know **which outcome the adapter actually committed**, backed by queries, listings, tests, and vendor evidence where legitimately obtainable.

## 4. Defining "Failure" by Obligation, Not Just HTTP Status

| Level | Example | Meaning |
| --- | --- | --- |
| **Decision failure** | Ambiguous scope, missing authority | Must not auto-delete; requires review |
| **Dispatch failure** | Failed to write outbox or send command to bus | Command never reached consumer |
| **Execution failure** | DB unreachable, object storage timeout | Unknown whether command executed |
| **Partial failure** | DB deleted, search and vendor still pending | Whole workflow incomplete |
| **Verification failure** | Insufficient permissions to observe state or return proof | Cannot confirm outcome |
| **Policy conflict** | New legal hold blocks partial deletion | May require valid retention/restriction |
| **Authorization failure** | Token lacks scope or tenant claim | Must not bypass permissions to retry |
| **Data mapping failure** | Unable to locate exact vendor external ID | Risk of wrong deletion or omission |
| **Unknown outcome** | Timeout after remote service received request | May or may not have deleted |
| **Resurrection** | Restore/backfill reintroduces old data | Prior outcome operationally invalidated |
| **Evidence failure** | Vendor says "deleted" without scope/copy details | Insufficient proof |
| **Rights communication failure** | UI announces all deleted while tasks remain pending | Data subject receives inaccurate notice |

### 4.1. Not Every Waiting State Is an Incident

A backup sitting inside an assessed retention lifecycle under **controls against reuse or improper restoration** can occupy a valid state of its own. Immediate physical byte-level erasure is not necessarily required if technology, obligations, and law provide otherwise—but you must report the true state, limits, and conditions accurately.

### 4.2. API `NOT_FOUND` Is Not Always an Error—or Always Success

If a record **never existed in an adapter**, `NOT_FOUND` can be a valid outcome. However, if **ID mapping was wrong**, `NOT_FOUND` may mask the fact that the real record remains intact. Verification must bind **record/tenant/purpose mappings and source records**.

## 5. Error Categories: Auto-Retry or Stop?

| Error Type | Example | Recommended Default Action |
| --- | --- | --- |
| **Transient network** | Connection reset, 502/503, short timeout | Bounded retry + backoff/jitter |
| **Throttling** | HTTP 429, rate budget temporarily exhausted | Respect valid `Retry-After`; rate limit |
| **Temporary dependency outage** | Search cluster undergoing rolling restart | Bounded retry, circuit breaker |
| **Concurrency conflict** | Record/version concurrently updated | Re-read state, resolve conflict; no blind retry |
| **Permanent schema mismatch** | Unsupported field/contract version | Stop adapter, fix mapping/contract |
| **Unauthorized/forbidden** | 401/403, missing privileges | Check credentials/authority; never auto-escalate |
| **Invalid identifier** | Unmappable external ID | Review identity mapping; never guess by name/email |
| **Legal hold/required retention** | Valid hold just took effect | Block exact scope; never retry to break hold |
| **Unsupported deletion operation** | Vendor lacks per-record erase API | Manual/legal/vendor remediation; stop API spam |
| **Unclear state** | Request sent, response lost | Query by idempotency/case ID, reconcile |
| **Copy discovered later** | Staging export discovered post-run | Create scoped task after review; avoid fake closure |
| **Corrupted proof** | Audit missing policy version | Do not mark `VERIFIED`; repair evidence |

### 5.1. Retries Suit Only Self-Resolving Errors

If a vendor returns **400 schema invalid**, calling it 100 times changes nothing. If an API returns **403**, escalating a service account's privileges simply to "make the job pass" risks unauthorized deletion. **Classify errors, fix root causes, and review**.

### 5.2. Transient Errors Still Require Human Intervention

A multi-hour outage or persistent quota exhaustion can become an **SLO incident**, especially as rights deadlines approach. Retries never replace alerting and accountability.

## 6. Taxonomy of Deletion Failures Across System Layers

~~~text
DELETION_FAILURE
├── PRECONDITION
│   ├── POLICY_NOT_APPROVED
│   ├── SCOPE_AMBIGUOUS
│   ├── SUBJECT_NOT_VERIFIED
│   ├── LEGAL_HOLD_CONFLICT
│   └── RIGHTS_CONDITION_REQUIRES_REVIEW
├── AUTHORIZATION
│   ├── TENANT_SCOPE_MISMATCH
│   ├── SERVICE_PERMISSION_DENIED
│   └── RECIPIENT_NOT_APPROVED
├── TRANSPORT
│   ├── NETWORK_TIMEOUT
│   ├── CONNECTION_RESET
│   └── THROTTLED
├── EXECUTION
│   ├── TRANSIENT_DEPENDENCY_UNAVAILABLE
│   ├── SCHEMA_VERSION_MISMATCH
│   ├── CONCURRENT_CHANGE
│   └── UNSUPPORTED_ACTION
├── OUTCOME
│   ├── PARTIALLY_COMPLETED
│   ├── UNKNOWN_REMOTE_STATE
│   ├── VERIFICATION_NOT_AVAILABLE
│   └── RECREATED_BY_REPLAY_OR_RESTORE
└── GOVERNANCE
    ├── MISSING_COPY_INVENTORY
    ├── RETENTION_EXCEPTION_UNRESOLVED
    └── EVIDENCE_GAP
~~~

### 6.1. Error Codes Must Be Stable and Free of Personal Data

Log **`error_code`, `adapter_id`, `policy_id`, `decision_ref`, `correlation_id`, and retry count** without storing emails, health notes, or raw documents. When forensic payloads are required, protect them separately with bounded purpose and retention.

### 6.2. Unknown Is a Distinct State

A timeout **after a request leaves the system** differs from a connection timeout before dispatch. When you cannot tell whether the recipient executed the request, **UNKNOWN** requires querying/reconciliation before retrying non-idempotent actions.

## 7. At-Least-Once Delivery and the "Exactly Once" Promise

In message queues, delivery can **repeat** if a consumer crashes after execution but before sending ACK. External API callers can also resend requests when responses are lost.

### 7.1. Typical Scenario

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant W as Deletion worker
    participant V as Vendor API
    Q->>W: Deliver command C
    W->>V: Delete case C
    V->>V: Execute deletion
    V--xW: Response lost
    W--xQ: Worker crashes before ACK
    Q->>W: Redeliver command C
    W->>V: Delete case C again?
~~~

If a vendor endpoint triggers billing or closure side effects on each call, duplicate requests create unintended damage. Require an **idempotency key or operation-status lookup API**.

### 7.2. Effectively-Once Processing Is a Business-Level Goal

You can design each **decision/scope/action** so repeated delivery causes no erroneous effect. Never claim "end-to-end exactly once" purely from a queue setting, because **databases, external APIs, retries, and crash windows** remain.

### 7.3. HTTP 200 Does Not Guarantee Durable Acknowledgement

If a worker returns success without committing state, a restart can rerun the command. Coordinate **durable state, ACK timing, and idempotency**.

## 8. Idempotency: Safe Retries on Repeated Execution

**Idempotency** here means invoking the same scoped deletion operation repeatedly **causes no unintended side effects**, even when already processed earlier.

### 8.1. Start with Immutable Identifiers

An idempotency key can be derived from:

~~~text
deletion_decision_id
+ target_adapter_id
+ tenant_scope
+ data_product
+ exact_subject_or_record_scope
+ action
+ decision_version
~~~

It need not remain plaintext; normalized metadata can be hashed. Never expose raw email addresses as public keys or use a numeric learner ID without a tenant boundary.

### 8.2. Distinguish the Same Command from a New Command

- **Same `decision_id`, same scope, same action:** retry/dedupe.
- **Changed scope or updated legal decision:** separate task needing evaluation.
- **Same subject under different policy/version:** do not blindly overwrite; resolve explicitly.
- **Reused record ID assigned to someone else:** require immutable identity/generation binding to prevent wrong deletion.

### 8.3. Conditional Interpretation of `NOT_FOUND`

When a record does not exist, `DELETE` can count as satisfied if **identity mapping is verified and no related copies remain in the adapter**, with no other unresolved conditions. Never treat `NOT_FOUND` as unconditional success when a vendor queried the wrong ID.

### 8.4. Idempotency Stores Also Require Retention

A table tracking **deletion decision IDs and subject references** can link back to individuals. Give it dedicated purpose, access controls, TTL/retention, and security rather than hoarding every "deleted" marker indefinitely out of convenience.

## 9. Scoped, Versioned, Time-Bound Deletion Command Pattern

~~~json
{
  "command_id": "delcmd-synthetic-041",
  "decision_id": "disp-decision-synthetic-041",
  "operation_type": "delete_scoped_records",
  "target_adapter": "progress-search-index",
  "data_product": "learner_progress",
  "tenant_ref": "tenant-a-test",
  "subject_ref": "subject-pseudonymous-test-041",
  "data_scope_version": "source-record-generation-7",
  "policy_ref": "retention-policy-v4",
  "approved_action_ref": "approved-action-test-041",
  "legal_hold_evaluation_ref": "hold-eval-test-041",
  "idempotency_key": "scoped-hash-test-041",
  "requested_at": "2026-11-30T03:00:00Z",
  "retry_policy_ref": "delete-retry-transient-v2",
  "correlation_ref": "deletion-case-test-041"
}
~~~

These identifiers are training examples only; real implementations must assess permissions, stability, sensitivity, and storage limits.

### 9.1. What Should Stay Out of Commands?

Never attach **full learner profiles, grades, chat transcripts, government IDs, `support_note`, or access tokens** merely to help an adapter locate a record. Use minimal scoped references/mappings and properly authenticated endpoints.

### 9.2. Versioning Prevents Deleting Newly Created Data

Suppose a record ID is reused after a learner re-enrolls under an allowed flow; an old command retried days later could target new data. Bind **record generation, decision validity, and immutable subject identity**, or avoid identifier reuse altogether.

## 10. Deletion Case State Machine

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING
    VALIDATING --> BLOCKED_REVIEW: precondition/hold/identity issue
    VALIDATING --> PLANNED: authorized and scoped
    PLANNED --> DISPATCHED
    DISPATCHED --> EXECUTING
    EXECUTING --> PARTIAL: some adapters complete
    EXECUTING --> UNKNOWN: lost response or unclear state
    EXECUTING --> RETRY_SCHEDULED: transient failure
    RETRY_SCHEDULED --> VALIDATING: revalidate before retry
    UNKNOWN --> RECONCILING
    RECONCILING --> EXECUTING: verified not yet applied
    RECONCILING --> PARTIAL: some outcomes verified
    PARTIAL --> RETRY_SCHEDULED: remaining transient tasks
    PARTIAL --> BLOCKED_REVIEW: permanent or legal blocker
    PARTIAL --> VERIFYING: required adapters report outcomes
    EXECUTING --> VERIFYING
    VERIFYING --> VERIFIED_COMPLETE: all applicable conditions met
    VERIFYING --> PARTIAL: evidence gap
    BLOCKED_REVIEW --> VALIDATING: approved correction
    VERIFIED_COMPLETE --> [*]
~~~

### 10.1. Never Mark `DONE` Before Reconciliation

**DISPATCHED** proves only routing; **EXECUTING** proves only job start; **PARTIAL** leaves obligations unfinished; **VERIFIED_COMPLETE** demands meeting criteria per copy type and evaluated exceptions.

### 10.2. Case-Level vs. Adapter-Level Status

An overall case may remain open even when several adapters read `VERIFIED`. Each adapter needs **`status`, `last_attempt`, `error_class`, `next_action`, `evidence`, and `owner`**—never collapse everything into a single boolean column.

## 11. Retry Strategy: Bounded Exponential Backoff

A request failing under overload can succeed after a cooling-off interval. Retrying immediately triggers a **retry storm**, preventing downstream recovery.

### 11.1. Reference Formula

For retry attempt \(n\), compute:

\[
d_n = \min(d_{\max}, d_{\mathrm{base}}\cdot 2^{n-1})
\]

Here **base** and **max delay** must match system characteristics, obligations, and risk rather than fixed legal rules. With **full jitter**, pick uniformly between `0` and \(d_n\), or use an equivalent spreading variant.

### 11.2. Illustrative Example, Not Default Config

~~~text
baseDelay = 2 seconds
capDelay  = 60 seconds

Retry 1: backoff cap = 2 seconds
Retry 2: backoff cap = 4 seconds
Retry 3: backoff cap = 8 seconds
Retry 4: backoff cap = 16 seconds
...
Jitter picks a point within the allowed interval.
~~~

This is purely mathematical, **not a mandate that all systems use these intervals**. Vendor APIs must respect quotas, contract terms, and signals like **`Retry-After`**.

### 11.3. Attempt Caps and Overall Time Bounds

A retry policy needs an **attempt cap, overall operation deadline, or escalation threshold**, aligned with statutory/contractual obligation deadlines. Exhausting a retry budget does not close the case; escalate to **manual review, circuit recovery, or remediation**.

### 11.4. Retry Budgets Are Not Excuses to Drop Obligations

If three attempts fail, assign an **owner and remediation path**. Never drop the case from the queue as "permanently failed, no action" while the obligation remains active.

## 12. Jitter, Rate Limits, and Preventing Retry Storms

When a vendor recovers from an outage, thousands of paused jobs wake together. If all workers share the same delay, requests slam the endpoint at the exact same second.

### 12.1. Safeguards

- Full, equal, or decorrelated jitter suited to operational behavior.
- Per-vendor, per-tenant, and per-operation rate limits.
- Concurrency caps in addition to retry counts.
- Service-wide retry budgets.
- Circuit breakers during dependency outages.
- Queue prioritization by assessed impact and deadline.
- Backpressure on producers.
- Clear separation between retryable errors and review-required errors.
- Observability into backlog, failure age, and deadline risk.

### 12.2. Do Not Turn Retries into an Internal DDoS

A worker hammering an endpoint with HTTP 429s regardless of quota can stall DSARs across every tenant. Enforce **fairness and isolation** by queue/key so one partner's backlog never starves others.

### 12.3. Never Retry Destructive Actions When Scope Has Changed

Even when retry budget remains, **revalidate** whenever legal holds, data generations, or authorizations may have changed. Waiting never guarantees an old decision still stands.

## 13. `Retry-After`, Timeouts, and Error Classification

HTTP status codes are signals, not final business logic:

| Signal | Common Interpretation | What to Check |
| --- | --- | --- |
| 429 | Rate limit | Valid `Retry-After`, vendor quota |
| 502/503/504 | Gateway/service temporarily unavailable | Did the request reach the backend? |
| Network timeout | No response received | **Unknown outcome** if possibly executed |
| 401 | Authentication failure | Token lifecycle; never expand scope |
| 403 | Authorization denied | Rules/tenant/operation; never escalate blindly |
| 404 | Resource missing | Is mapping right? Actually deleted or wrong ID? |
| 409 | Conflict | Legal hold, version, concurrency, or state? |
| 410 | Gone | API semantics and scope; possibly deleted |
| 400/422 | Validation/schema error | Fix contract/mapping; do not retry verbatim |
| 202 | Accepted | Poll/callback to verify execution |
| 200/204 | Success at endpoint | Does outcome cover descendants/other stores? |

### 13.1. Network Timeouts Require Careful Handling

If a `DELETE` request reached the vendor yet the response dropped, a second call is only safe with **idempotency** or **operation-ID lookup**. Otherwise design reconciliation/evidence checks to prevent unintended side effects.

### 13.2. Do Not Copy Raw Error Bodies into Central Logs

Vendor error payloads or request contexts can echo personal data. Parse deliberately and record **`code`, `correlation`, and sanitized diagnostics** rather than raw bodies.

## 14. Durable Queues and Transactional Outboxes

### 14.1. The Dual-Write Problem

A service sets `account_closed=true` in the database and then attempts to publish `delete_downstream`. If the process crashes between the two writes, the record changes state while downstream stores stay untouched.

A **transactional outbox** solves this when DB and message broker lack a distributed transaction: write the **business change and outbox record in one local transaction**, then let a publisher relay outbox events with retries.

~~~mermaid
sequenceDiagram
    participant App as Account service
    participant DB as Transactional database
    participant Pub as Outbox publisher
    participant Bus as Queue
    participant Orch as Deletion orchestrator
    App->>DB: Commit close state + outbox record
    DB-->>App: Transaction committed
    Pub->>DB: Read unpublished outbox
    Pub->>Bus: Publish deletion event with id
    Bus-->>Pub: ACK
    Pub->>DB: Mark outbox delivered
    Bus->>Orch: Deliver event, possibly repeated
    Orch->>Orch: Validate, dedupe, authorize
~~~

### 14.2. Outboxes Reduce Loss but Do Not Eliminate Duplicates

If the publisher crashes after the broker accepts the message yet before marking `delivered`, it publishes again. Consumers must remain **idempotent** rather than assuming end-to-end exactly-once delivery.

### 14.3. Outboxes Need Retention and Security Too

Store **`event_ref`, scoped subject/tenant refs, action, policy version, state, and timestamps** instead of full user profiles. Outboxes and retry logs also require lifetimes, access controls, and monitoring so they never turn into unbounded PII archives.

## 15. Inboxes, Deduplication, and Post-Crash Worker Behavior

Consumers can maintain an **inbox / processed-operations table** keyed by idempotency key to detect already completed commands.

~~~text
receive(command C)
  validate signature/producer/scope
  check decision still applicable
  inspect durable outcome state of (C, adapter)
  if VERIFIED: ack without duplicate side effects
  if UNKNOWN: reconcile before retry
  else: execute in bounded transaction or idempotent API
  persist sanitized outcome
  ack only after durable record
~~~

### 15.1. Do Not Overload One `processed=true` Flag for Both Permission and Execution

If a worker marks `processed=true` **before calling the vendor** and crashes, the task disappears. Writing it after vendor deletion yet before ACK risks repeated delivery. Design explicit **state transitions and idempotent external effects**, not merely boolean reordering.

### 15.2. Idempotency Keys Must Bind the Action

One case might require **restricting** one data class while **deleting** another. Never share one key across actions such that the second command gets wrongly deduplicated.

## 16. Dead-Letter Queues Are Not Forget-Me Bins

A **dead-letter queue (DLQ)** holds messages failing main processing due to outages, schema errors, policy conflicts, or retry exhaustion. For personal data, a DLQ is both an **error-recovery tool** and a **copy requiring retention and access control**.

### 16.1. What a DLQ Record Should Show

- Command, decision, and correlation IDs.
- Target adapter and data product.
- Scoped reference without full user profile.
- Policy/version applied.
- Failure class, last attempt, and first failure timestamp.
- Eligibility for auto-retry vs. required manual review.
- Owner and obligation-aligned deadline/priority.
- Next action/decision.
- Status: reprocess, quarantine, or closed.
- Handling evidence to avoid unsafe replay.

### 16.2. Never Treat DLQ Placement as "Completed"

A message sitting in a DLQ represents an **unverified obligation**. Dashboards and rights responses must never treat DLQ offloading as finished work.

### 16.3. Repairing and Replaying Safely

Before replay, check **policy version, legal holds, subject mapping, data generation, target adapter, and active rules**. Never blindly replay months-old `DELETE` messages without revalidation.

### 16.4. DLQs Must Have Their Own Retention Schedules

A DLQ can trap personal data when schemas break. Minimize payloads at the source, enforce encryption/RBAC, apply sane TTLs, and ensure expiring DLQ items do not drop open obligations—**purging a DLQ message is not fulfilling deletion at the target system**.

## 17. Circuit Breakers and Dependency Outages

When a vendor API continually times out, a circuit breaker can **pause new requests** to avoid compounding load, then probe cleanly when the dependency recovers.

~~~mermaid
flowchart TD
    A[Deletion adapter request] --> B{Circuit state}
    B -->|Closed| C[Call dependency]
    C -->|Success| D[Persist outcome]
    C -->|Transient failure threshold| E[Open circuit]
    E --> F[Queue durable pending task]
    F --> G[Alert on backlog/deadline]
    G --> H[Half-open probe after recovery rule]
    H -->|Healthy| I[Resume controlled processing]
    H -->|Still failing| E
    B -->|Open| F
~~~

### 17.1. Never Close Cases Because a Circuit Is Open

Commands must stay in a **durable backlog** with owners, monitoring, and resumption controls. A circuit breaker protects **dependencies**, not privacy closure.

### 17.2. Prevent Cascading Outages

Deletion jobs may run asynchronously, yet they fulfill critical obligations; apply quotas and fairness so core traffic stays healthy while deletions still meet applicable deadlines.

### 17.3. Probes Should Not Send Real User Data Unnecessarily

Health checks should verify endpoints with non-PII or synthetic test requests—never trigger `DELETE` on real user profiles as a service "ping".

## 18. Mid-Flight Timeouts: Handling Unknown Outcomes

A database deletion succeeds, yet the worker crashes before committing the audit record. Two facts hold:

- Data may already be deleted.
- The orchestrator lacks committed proof.

The accurate state is **`UNKNOWN_PENDING_RECONCILIATION`**—assuming neither failure nor success automatically.

### 18.1. Three Reconciliation Paths

1. **Idempotency lookup:** query the API by operation key.
2. **Read-after-delete verification:** query within exact scope/permissions, accounting for replica or soft-delete semantics.
3. **Durable audit/outcome endpoint:** adapter returns committed transaction/version state.

All three are not always available; document **verification limits** and escalations.

### 18.2. Read-After-Delete Can Still Read Stale State

Search index eventual consistency or DB read-replica lag may return stale records momentarily. Account for **consistency boundaries, replication watermarks, and versions** before concluding `DELETE` failed.

### 18.3. Verify Without Creating Redundant Copies

Verification jobs must not export entire deleted records into a new audit store. Rely on **counts, scoped IDs, synthetic test markers, object-existence checks, and sanitized evidence**.

## 19. Partial Failures in Distributed Systems

One request can span many stores:

~~~text
Primary DB            VERIFIED_REMOVED
Search index          RETRY_SCHEDULED
Warehouse             VERIFIED_PURGED
Email vendor          ACKNOWLEDGED_PENDING_EXECUTION
Object storage        VERSION_CLEANUP_PENDING
Cache                 INVALIDATED
Backup snapshot       MANAGED_BY_REVIEWED_LIFECYCLE
AI feature store      UNKNOWN_MAPPING
Overall case          PARTIALLY_COMPLETED
~~~

### 19.1. Do Not "Roll Back" by Resurrecting Disposed Data

A **distributed saga** can coordinate multi-step workflows, yet the **compensating action for deletion is not restoring already-disposed data** by default. Recreating data can violate applicable laws or user rights. Sagas should focus on **stateful progress, retries, non-disclosing compensation, and escalation**.

### 19.2. System-Level Obligations Differ

Some adapters are **mandatory verified targets**, while others hold **validated backup lifecycle exemptions**. Overall status reflects **approved policy decisions**, rather than demanding every adapter report `DELETED` verbatim.

### 19.3. Partial Never Allows Blanket Closure

Showing "all your data has been deleted" in the UI while vendor copies remain unprocessed is misleading. Keep the case open and communicate truthfully under applicable law.

## 20. Revalidation and Guarding Against TOCTOU

A deletion command created on Monday might finally execute on Wednesday after an outage.

### 20.1. Changes Requiring Re-Evaluation

- A new legal hold was validly issued.
- A subset moved under an independent retention duty.
- Subject or tenant ownership changed.
- Policy, law, or processing conditions changed.
- The data product migrated.
- Record generation or external ID changed.
- Vendor API or contract version changed.
- Service account execution permissions were revoked.
- The subject opened a data-accuracy dispute.
- Original scope proved inaccurate.
- Another adapter already processed the data.
- An active incident requires evidence preservation.

### 20.2. Safety Rule

Prior to **hard-to-reverse actions**, re-verify mandatory conditions inside the designed transaction/authorization boundary. Never let a retry worker **make new legal decisions autonomously** on conflict.

### 20.3. Revalidation Must Not Become Indefinite Delay

If the policy evaluator dependency repeatedly fails, escalate, execute approved fallback procedures, and watch obligation deadlines. Never default "cannot check hold" into perpetual unowned retention.

## 21. Scope Binding and Preventing Cross-Tenant Deletion

A vendor may assign external ID **`12345`** to both Customer A and Customer B in separate namespaces.

### 21.1. Anti-Pattern

~~~javascript
// Wrong: missing tenant and data generation.
await vendor.deleteUser(request.externalUserId);
~~~

### 21.2. Tightly Scoped Pattern

~~~javascript
// Pseudocode: verify contract, mapping, and authorization.
await vendorAdapter.deleteScopedSubject({
  tenantRef: approvedDecision.tenantRef,
  externalSubjectRef: verifiedMapping.externalSubjectRef,
  recipientRef: approvedDecision.recipientRef,
  dataProduct: approvedDecision.dataProduct,
  decisionVersion: approvedDecision.version,
  idempotencyKey: command.idempotencyKey
});
~~~

### 21.3. Never Use Email for "Fuzzy Lookup"

Email addresses change and get recycled. Deleting every record matching an email without binding **identity, tenant, subject, and obligation** risks wiping someone else's data.

### 21.4. Test with Two Synthetic Tenants

Create identical numeric IDs across Tenant A and Tenant B; commands for A must never delete, hide, restrict, or emit events for B. Never test against real user profiles outside authorized bounds.

## 22. Primary DB Deletion: Transactions and Proof

A primary DB adapter executes deletes/updates within appropriate transaction boundaries.

### 22.1. Baseline Safeguards

- Verify **record owner, tenant, data class, and generation**.
- Check **policy/holds** and permissions.
- Use precise `WHERE` predicates; never delete on mutable fields.
- Across multiple tables, inspect cascades/transactions carefully so scope is never exceeded.
- Write **outcome metadata and versions** inside a reliable trust boundary.
- Inspect side effects from **triggers, cascades, audit logs, and replication**.
- Test retries when transactions commit yet responses drop.
- Never mark deletion successful merely because zero exceptions occurred if the predicate missed the right row.

### 22.2. Scoped SQL Example

~~~sql
-- Educational example: do not run directly on live data.
DELETE FROM learner_progress
WHERE learner_ref = :verified_learner_ref
  AND tenant_ref = :authorized_tenant_ref
  AND record_generation = :expected_generation
  AND retention_state = 'approved_for_disposition';
~~~

Hold and decision checks must remain consistent with the transaction, since relying solely on a `retention_state` column can race with newly activated holds.

### 22.3. Interpreting `DELETE 0 rows`

Zero affected rows may indicate prior deletion, wrong generation, wrong tenant, or changed state. The adapter must distinguish **`ALREADY_SATISFIED`, `SCOPE_MISMATCH`, `CONCURRENT_CHANGE`, and `UNKNOWN`** using trusted evidence rather than assuming 0 means success.

## 23. Read Replicas and Eventual Consistency

A `DELETE` committed on primary may not immediately appear on read replicas.

### 23.1. Check the Right Layer

- Did the primary transaction commit?
- Has replication log position/watermark passed the deletion point?
- Are query services still reading a lagging replica?
- Do connection caches or ORM identity maps retain old entities?
- Did failover promote an un-caught-up replica?
- When did a replica become primary?
- Did a downstream writer recreate the record?

### 23.2. Retrying Primary Deletes Does Not Fix Replica Lag

If primary already deleted the row while a replica lags, hammering primary with repeated `DELETE` accomplishes nothing. Fix **replication health, consistency gates, read routing, or temporary query restrictions**.

### 23.3. Avoid Claiming "No Data Remains" from a Single Query

Reading zero rows on one replica never proves backups, warehouses, or vendors are cleared. Verify across the **copy graph**.

## 24. Search Indexes and Materialized Views

A record deleted from the source may persist inside search indexes, document caches, snippets, or materialized views.

### 24.1. Failure Modes

- Index worker timeouts.
- Dropped delete events.
- Mismatched document IDs between source and index.
- Reindexes running from stale snapshots.
- Search caches holding snippets.
- Broken multi-tenant search filters.
- Index replication lag.
- Vector indexes retaining chunks/embeddings.
- Failed view refreshes.

### 24.2. Retry the Right Action

Once the source is deleted, retry **index document removal / derived index rebuilds** rather than hammering source deletion. Adapters must map **`source ID → index IDs`** and verify search queries using synthetic markers.

### 24.3. Reindexing Can Resurrect Data

A background rebuild replaying expired raw event archives can repopulate deleted index entries. Enforce **policy-aware indexing, ingestion filters, and a deletion ledger** instead of single-shot index deletes.

## 25. Caches, CDNs, and Stale Responses

Backend deletion may finish while caches continue returning old user data.

### 25.1. Failure Modes

- Dropped invalidation requests.
- TTLs exceeding permitted purpose.
- Tenant-less cache keys.
- Unpurged CDN edges.
- Service workers serving offline copies.
- Browser local storage snapshots.
- Cache repopulation from a stale replica.
- Active signed links.
- Mobile apps re-syncing cached records on reconnect.

### 25.2. Required Controls

- Invalidate by **subject/tenant/data class** or resource tags.
- Enforce proper cache-control policies on sensitive responses.
- Verify key uniqueness, authorization, and TTL bounds.
- Retry purges per API contract without spamming.
- Block repopulation from stale read paths.
- Handle client sync/offline revocation per authorization rules.
- Recognize that **files downloaded onto unmanaged endpoints cannot be recalled unconditionally**; plan distribution limits and recipient obligations.

### 25.3. Short Cache TTLs Do Not Excuse Cross-Tenant Leaks

Even a brief cache hit serving data across tenants can be severe. **Authorization + tenant isolation** operate independently of cache lifetimes.

## 26. Object Storage, File Versions, and Derived Copies

An object in object storage is rarely just one key. It can spawn **prior versions, thumbnails, previews, transcoded files, OCR text, CDN caches, replicated copies, archive tiers, and backups**.

### 26.1. Delete Markers vs. Version Removal

Versioned object storage returns `404` after placing a delete marker while **non-current versions** survive under lifecycle rules. Adapters should report granular outcomes:

~~~text
OBJECT_MARKED_DELETED
CURRENT_VERSION_UNAVAILABLE
NONCURRENT_VERSION_LIFECYCLE_PENDING
DERIVED_PREVIEW_REMOVAL_PENDING
REPLICATION_CLEANUP_PENDING
VERIFICATION_COMPLETE_FOR_DEFINED_SCOPE
~~~

Never collapse all of these into `DELETE_SUCCESS` merely because the current URL stopped resolving.

### 26.2. Lineage of an Assignment Upload

~~~mermaid
flowchart TD
    A[Assignment upload] --> B[(Original object)]
    B --> C[Thumbnail/preview]
    B --> D[OCR text]
    B --> E[CDN]
    B --> F[Object versions/replica]
    D --> G[Search index]
    D --> H[AI retrieval chunk]
    B --> I[Backup]
    J[Disposition decision] --> K[Copy graph orchestrator]
    K --> B
    K --> C
    K --> D
    K --> E
    K --> F
    K --> G
    K --> H
    K --> I
~~~

Deleting a file requires inspecting **its descendants** per policy, not just the original key.

### 26.3. Retrying Multi-Version Cleanup

Cleaning up hundreds of version IDs may partially fail mid-batch; store **checkpoints per object/version batch** and retry **only remaining items**, avoiding blind restarts or deleting newly added legitimate versions created after the prior decision.

### 26.4. Object Retention Locks and Legal Holds

If an object sits under an immutable retention lock for valid obligations, the adapter must return **`BLOCKED_BY_VALID_RETENTION`** with evidence rather than trying root/admin bypasses to force deletion. Misconfigured locks require authorized review and remediation.

### 26.5. Deleting Links Does Not Recall Downloaded Files

Revoking signed URLs/capabilities prevents future downloads. It cannot guarantee recipients have not kept local copies; rely on **recipient/contract obligations and risk assessment**.

## 27. Event Streaming, Kafka-Like Logs, and Dead Letters

Event streams can reintroduce data even after primary storage disposes of it.

### 27.1. Distinguish Three Layers

1. **Event retention:** messages remain in logs/partitions until TTL expiry or compaction per policy.
2. **Processing eligibility:** may consumers still process the record under current purposes?
3. **Derived copies:** what have warehouses, search, and analytics built from the stream?

Deleting primary storage neither clears event logs automatically nor removes consumer-built tables.

### 27.2. Consumer Retry Pattern

~~~text
Receive event E
→ verify source, schema, tenant, purpose and policy state
→ determine if event should be discarded/suppressed/restricted
→ process with dedupe and bounded retry
→ persist outcome
→ ACK only after durable decision
~~~

Never allow replay pipelines to **feed erased/restricted data back into analytics** against active constraints.

### 27.3. Poison Messages and Schema Evolution

Legacy-schema messages can fail parsers permanently, stalling partitions on infinite retries. Handle via **parser migration, bounded quarantine, evidence logging, manual review, and data contract updates** rather than silently dropping deletion obligations.

### 27.4. Caution with Tombstones

Tombstones prevent record reconstruction yet still carry **subject references and processing states**, potentially constituting personal data. Govern permissions, retention, and ledger pruning cleanly.

### 27.5. Never Promise Instant Physical Per-Message Erasure

Append-only streaming systems typically rely on segment retention or compaction rather than immediate in-place message erasure. Enforce **policy gates, access restrictions, retention, replay prevention, and documented technical limits**.

## 28. Data Warehouses, ETL, and "Unmaterialized" Deletions

Warehouse deletion jobs commonly run asynchronously, needing compaction, materialized view refreshes, or export updates.

### 28.1. Failure Modes

- Query job submitted yet still queued.
- Job updated staging tables only.
- One partition skipped in scan.
- Missing row-delete permissions.
- SQL filter omitted tenant ID.
- External tables point at uncleaned storage.
- Materialized views still cache records.
- BI/query-result caches hold old outputs.
- Warehouse snapshots/clones persist.
- ETL backfills re-ingest old data.
- Derived features retain linked IDs.
- CSV exports already left the platform.

### 28.2. Execute per Data Product

Adapters should catalog related **raw, staging, curated, views, BI exports, and derived datasets**. If raw data is purged while small-group aggregates allow re-identification, perform dedicated analysis.

### 28.3. Retry the Specific Job and Partition

When a warehouse returns a **`job_id`**, poll job status rather than resubmitting duplicates blindly; check idempotency and reconcile metadata/record scope. Retry only failed partitions per policy.

### 28.4. Never Use Unscoped `COUNT(*)` as Proof

`COUNT(*) = 0` on one view never clears raw tables, backups, or exports. Perform **source-to-copy reconciliation scoped by tenant, subject, and purpose**.

## 29. Logs, Traces, and Monitoring Systems

Deletion workflows frequently collide with **observability systems** that resist per-record surgical deletion and serve independent security functions.

### 29.1. Why Logs Are Difficult

Services can log **emails, IPs, user IDs, tokens, request URLs, and health notes** across timestamps, replicating into collectors, SIEMs, cloud buckets, and vendors. Overlong retention makes per-subject log deletion far harder than DB deletion.

### 29.2. Prefer Data Minimization at the Source

- Never log tokens or secrets.
- Disable raw request/response body logging by default.
- Enforce field allowlists in structured logs.
- Avoid putting emails in metric labels or URL paths.
- Keep sensitive free text out of spans and traces.
- Log minimal audit metadata instead of full payloads.
- Set retention per log type and purpose.
- Track log copies replicated to vendors/subprocessors.

### 29.3. Handling Historical Logs

Assess **rights/erasure preconditions and exceptions, subject searchability, sensitivity, redaction/rotation techniques, retention lifecycles, and access restrictions**. Never wipe security logs indiscriminately if valid retention or incident evidence obligations apply.

### 29.4. Log Platforms May Not Support Record-Level Retries

A logging platform may only permit **dataset/partition deletion** or retention windows rather than individual record deletes. Report **`UNSUPPORTED_GRANULARITY`** accurately and escalate to governance review rather than faking success.

## 30. AI, Embeddings, Feature Stores, and Model Providers

Learning materials deleted from source storage may linger in **RAG indexes**, embeddings, feature stores, prompt logs, or model evaluation snapshots.

### 30.1. AI Data Lineage

~~~mermaid
flowchart TD
    A[User text/document] --> B[Chunking]
    B --> C[(Vector index)]
    B --> D[Retrieval cache]
    D --> E[Prompt/context]
    E --> F[External model API]
    F --> G[Output/summaries]
    F --> H[Provider logs when applicable]
    C --> I[Search result]
    G --> J[Downstream feature store]
~~~

### 30.2. When Deleting the Source

- Identify related **chunks and index entries**.
- Check whether embeddings/metadata remain linkable to individuals.
- Assess prompts, caches, and outputs per purpose and conditions.
- Issue deletion instructions to model providers where roles/contracts permit.
- Verify removal from retrieval results, not merely chat UI history.
- Block rebuilds from stale snapshots/sources.
- Distinguish **inference data** from **training/model-improvement data**.

### 30.3. Retrying Vector Index Removal

An ID-based vector delete may succeed while index replicas still serve cached chunks. Enforce version/consistency checks and test with **synthetic markers** rather than unauthorized real-user retrieval checks.

### 30.4. Never Assume an "Untrain User" API Exists

Models typically lack direct per-subject weight erasure. Perform **legal/technical evaluation, processing records review, training/eval dataset checks, remediation assessment, and residual risk tracking** rather than promising full model unlearning without a verified method.

### 30.5. Do Not Exclude Vectors Claiming "No Names Inside"

Embeddings and metadata labels can remain linkable or allow inference in real contexts.

## 31. Vendors/Processors: Retrying Outside Your System

Vendor deletion coordinates **APIs, contracts, processing roles, and evidence**, not merely HTTP calls.

### 31.1. Before Sending Commands

1. Determine whether the vendor acts as **processor, subprocessor, or independent controller** for that activity.
2. Verify contractual/statutory instructions, conditions, and authority.
3. Map exact subject, tenant, and customer account identifiers.
4. Choose the right action and dataset: delete, restrict, return, or terminate.
5. Confirm approved endpoint, region, environment, and credentials.
6. Check whether the vendor supports operation IDs, idempotency keys, or status APIs.
7. Understand handling of **logs, backups, and sub-subprocessors**.
8. Assign an owner, escalation contact, and obligation deadline.
9. Omit full profiles/ID documents when scoped references suffice.
10. Never send real user data to live vendor APIs just to test fault paths unapproved.

### 31.2. Vendor States to Distinguish

| Vendor Status | How Your System Should Interpret It |
| --- | --- |
| `REQUEST_RECEIVED` | Request arrived |
| `QUEUED` | Not yet executed |
| `EXECUTING` | Processing in progress |
| `MAIN_STORE_DELETED` | Only primary vendor store confirmed cleared |
| `BACKUP_LIFECYCLE_PENDING` | Copies governed by assessed backup rotation schedule |
| `PROCESSOR_CHAIN_PENDING` | Subprocessors or linked subsystems still pending |
| `VERIFIED_PER_DEFINED_SCOPE` | Evidence verified for defined scope |
| `BLOCKED_LEGAL_BASIS` | Requires legal/exception review |
| `UNKNOWN` | Unable to verify |
| `FAILED_REQUIRES_REVIEW` | Do not retry blindly |

Vendors rarely expose every state explicitly. Document **clear state mappings and limitations**, never interpreting "ticket closed" as total deletion.

### 31.3. Contract-Aligned `Retry-After`

A vendor capped at 10 requests/minute must not be slammed with thousands of `DELETE` calls post-outage. Apply **rate limits, supported batching, idempotency, and escalation channels**.

### 31.4. Do Not Presume Processor Control Over Independent Controllers

If a recipient acts as an independent controller for shared data, your organization cannot automatically command system-wide deletion as with a processor. Address **legal duties, party relationships, and rights coordination channels**.

## 32. Backups, Snapshots, PITR, and Deletion Failures

Backups protect DR, integrity, and retention duties; many backup technologies **cannot delete individual records immediately** inside immutable snapshots.

### 32.1. Truthful Outcome Reporting

~~~text
PRIMARY: VERIFIED_REMOVED
ACTIVE_REPLICAS: VERIFIED_PROPAGATED
BACKUP: UNDER_APPROVED_RETENTION_POLICY
RESTORE_PROTECTION: RECONCILIATION_REQUIRED_AND_TESTED
BACKUP_EXPIRY: GOVERNED_BY_SNAPSHOT_LIFECYCLE
LEGAL_REVIEW: RECORDED_WHEN_APPLICABLE
~~~

Never report backups as `DELETED` when only the primary database cleared.

### 32.2. Restores Causing "Resurrection"

A snapshot predating disposition still holds old records. Restoring straight into production and letting consumers run resurrects erased or restricted data.

~~~mermaid
flowchart TD
    A[Restore snapshot to isolated environment] --> B[Load current decision/rights ledger]
    B --> C[Apply deletion/restriction/relevant holds]
    C --> D[Verify affected subject/data scopes]
    D --> E{All mandatory gates satisfied?}
    E -->|No| F[Keep isolated, remediate or review]
    F --> C
    E -->|Yes| G[Reopen production access]
    G --> H[Reconcile caches, indexes, queues, vendor sync]
~~~

### 32.3. Retrying Deletion Must Not Destroy Recovery

Never purge entire production backups over one DSAR **without considering disaster recovery, laws, and remaining duties**. Backup lifecycles and restore reconciliation require authorized approval and testing.

### 32.4. Failures When Expiring Backups

If an expired snapshot fails to purge due to storage policy bugs or misapplied locks, **classify the failure, maintain access restrictions, and track remediation**—never treat "backup exceptions" as indefinite hoarding permission.

## 33. Legal Holds, Retention Duties, and Legitimately Blocked Retries

Deletion requests often encounter data bound by statutory retention, litigation, or other valid obligations.

### 33.1. Distinguish Two Cases

- **Valid hold / obligation:** authorized decision with grounds not to delete a defined scope.
- **System failure evaluating hold:** registry unreachable; existence of holds unknown.

The first **must never be retried past the hold**. The second demands **pausing, recovery, and escalation** rather than blind deletion before verifying preconditions.

### 33.2. Holds Must Stay Scoped

A dispute over **one invoice** does not justify preserving all clickstreams or health notes. Hold records require **case, authority, affected data classes/records, effective timestamp, owner, review trigger, and release workflow**.

### 33.3. Never Escalate Admin Privileges to Bypass Holds on Retry

When an adapter returns `403` from a valid retention lock, using admin overrides to "force success" can breach obligations. Route to **legal/privacy review, alternative handling, and evidence tracking**.

### 33.4. Once a Hold Is Lifted

Re-evaluate **other retention duties, current policies, and subject rights** before executing queued tasks. Do not assume released records must always be deleted immediately or kept forever.

### 33.5. Restriction in Place of Deletion When Conditionally Required

If data must be kept yet secondary purposes are barred, propagate **`RESTRICTED`** across search, analytics, vendors, and access controls—never treat retention locks as permission for unrestricted continued use.

## 34. DSARs and Rights Deadlines: Deadline-Aware Retries

Subject deletion requests must be resolved under **applicable legal conditions, scope, and deadlines**. A failing job never erases statutory clocks.

### 34.1. Milestones to Track

- Request received.
- Identity/authority verified appropriately.
- Scope and exceptions assessed.
- Decision approved.
- Deletion/restriction commands dispatched.
- Per-adapter execution completed.
- Outcomes verified.
- Vendors/subprocessors fully confirmed vs. still pending.
- Subject notified per applicable law.
- Open exceptions/issues tracked for follow-up.

### 34.2. Avoid One Deadline Across All Request Types

GDPR, Vietnamese law, contracts, and other regimes impose differing **timelines, extension rules, and exceptions**. Retry schedulers must read **deadlines/priorities from authorized workflows** rather than hardcoding one universal number.

### 34.3. Escalate Before Missing Deadlines

If a vendor remains unverified as an obligation deadline approaches, alert **responsible owners, privacy/legal teams, and urgent escalation channels** based on risk—never wait until the retry budget runs dry.

### 34.4. Subject Communications Must Match Reality

If primary cleared while a vendor remains pending, never claim "all copies completely deleted" without evidence. Authorized **legal/rights workflows** define exact wording describing completed actions and valid limitations.

## 35. Retention Expiry vs. Right-to-Erasure Requests

Automated retention rules and DSARs can both trigger disposal while originating from different authorities.

| Dimension | Retention Schedule | DSAR / Rights Workflow |
| --- | --- | --- |
| Trigger | Storage limit reached per policy | Individual request & legal assessment |
| Subject scope | Defined data class/partition/record | Verified subject & rights scope |
| Exceptions | Holds/other obligations | Statutory rights exceptions & retention duties |
| Evidence | Policy evaluation, expiry, per-system outcome | Case, authority, decision, outcome, notice |
| Priority | By risk and approved schedule | By statutory/contractual obligation deadline |
| Retry behavior | Batch/reconciliation or event | Case-tracked with owner visibility |
| UI message | Not always individually notified | Response per workflow and law |

### 35.1. Never Reset Retention Clocks on Retry

The fifth retry does not restart storage duration; never base retention start on **`last_retry_at`**, keeping overdue records alive indefinitely.

### 35.2. Overlapping Triggers

When retention expiry and a DSAR hit the same record, **merge execution evidence and avoid duplicate side effects** while keeping **separate legal justifications and accountability trails**.

## 36. Monitoring Failed Deletions Without Creating Extra Personal Data

Effective observability should answer:

- How many deletion cases are open?
- How many adapters stand in **`VERIFIED`, `UNKNOWN`, `RETRY_SCHEDULED`, or `BLOCKED`**?
- What is the latency from trigger/decision to completion?
- Are any cases approaching deadlines?
- Are any records/data classes overdue without valid exceptions?
- Which error types spiked suddenly?
- Are any vendors, regions, or services experiencing outages?
- Has any disposed data resurrected?
- Are any systems uninventoried or missing adapters?
- Are retries overloading shared traffic and starving other requests?
- Is sensitive personal data leaking into retry worker error logs?

### 36.1. Metadata-Level Audit Record

~~~json
{
  "case_ref": "synthetic-deletion-041",
  "decision_ref": "synthetic-decision-041",
  "policy_version": 4,
  "tenant_ref": "synthetic-tenant-a",
  "adapter_ref": "search-index",
  "attempt_number": 3,
  "state": "RETRY_SCHEDULED",
  "error_class": "TRANSIENT_DEPENDENCY_UNAVAILABLE",
  "next_action": "bounded_retry",
  "raw_profile_logged": false
}
~~~

Even `subject_ref` metadata can link to individuals and demands RBAC and retention; never dump raw private payloads into dashboards.

### 36.2. Track Inventory Coverage

A retry job might run flawlessly across five adapters while missing a new subprocessor. Maintain **copy inventory completeness**, comparing observed stores against registered targets—zero errors across known adapters never proves zero leftover data overall.

## 37. Operational Deletion/Retry KPIs and SLOs

| Metric | Governance Value | Interpretation Limits |
| --- | --- | --- |
| `% cases VERIFIED_COMPLETE` | Cross-system completion | Depends on mandatory targets and exceptions |
| `# cases PARTIALLY_COMPLETED` | Unfinished obligations | Must not hide behind primary success |
| `# UNKNOWN outcomes` | Uncertain state risk | Needs reconciliation, not blind retries |
| `Retry backlog age` | Backlog severity | Slice by severity and data class |
| `Time to verify per adapter` | System efficiency | Vendors offer varying proof mechanisms |
| `Deadline risk cases` | Risk of missed duties | Relies on authorized deadlines |
| `Retry success after transient errors` | Recovery resilience | High pass rate does not validate policy accuracy |
| `Permanent errors by class` | Schema/IAM/mapping gaps | Should not churn retries |
| `DLQ age & pending owner` | Error-handling debt | DLQ is never closure |
| `Duplicate command side effects` | Idempotency quality | Check real outcomes, not just request counts |
| `Resurrection incidents` | Restore/replay defects | Demands rapid containment |
| `Wrong-tenant / wrong-subject attempts` | Wrongful deletion risk | Block and investigate |
| `Vendor ACK-to-VERIFY lag` | Processor chain gaps | Needs contract and evidence |
| `Backup expiry / restore tests` | Lifecycle assurance | Not a substitute for every copy type |
| `Unknown copy / adapter coverage` | Blind spots | Zero findings does not mean zero copies |
| `# PII fields in retry logs` | Operational privacy | Avoid logging content just to measure |
| `Unresolved legal hold conflicts` | Governance gaps | Verify valid holds and reviews |
| `Jobs blocked by circuit breaker` | Dependency health | Durable backlog must stay intact |

### 37.1. Never Measure Only HTTP 2xx Rates

A system scoring `99.9%` on `DELETE 204` while leaving search indexes and warehouses untouched still fails obligations. Outcomes depend on **exact scope, right action, lineage, and verification**.

### 37.2. Set Context-Driven Thresholds Without Inventing Laws

Retry delays, attempt limits, and SLOs depend on **downstream latency, vendor contracts, data classes, legal obligations, and risk**. Never treat "3 retries, 15 minutes" as a universal rule.

## 38. What Should a Retry Scheduler Prioritize?

Schedulers should not just pick FIFO messages:

- **Deadline risk:** approaching obligations.
- **Sensitivity/impact:** children's data, health records, widely exposed copies.
- **Active risk exposure:** whether data stays readable or actively processed.
- **Affected subject volume:** scale of impact.
- **Dependency health:** whether a vendor is currently down.
- **Error class:** transient vs. permanent.
- **Attempt history and next eligible retry time.**
- **Tenant fairness:** one tenant cannot starve all workers.
- **Legal hold/review state:** never act against active holds.
- **Manual escalation paths:** named accountable owners.
- **Security incident containment:** cases needing rapid access revocation.

### 38.1. Prioritization Must Protect Other Users

If thousands of enterprise deletions consume all vendor quota, ordinary DSARs stall. Enforce **fairness, per-recipient limits, and quota reservations** by policy.

### 38.2. Urgency Never Skips Preconditions

A sensitive leak may require **halting sharing, revoking tokens, and isolating snapshots** before deciding on deletion. Never set `priority=MAX` on an unvetted `DELETE` lacking authorization, legal-hold checks, and evidence.

## 39. Safe Retry Scheduler Pseudocode

~~~javascript
// Training pseudocode; many helpers are illustrative and need review for production.
async function scheduleNextAttempt(task, outcome, context) {
  if (outcome.kind === "VERIFIED_COMPLETE") {
    return { action: "CLOSE_ADAPTER_TASK", evidence: outcome.evidenceRef };
  }

  if (outcome.kind === "UNKNOWN_REMOTE_STATE") {
    return {
      action: "RECONCILE_FIRST",
      operationRef: task.remoteOperationRef,
      owner: context.adapterOwner
    };
  }

  if (outcome.kind === "LEGAL_HOLD_OR_POLICY_CONFLICT") {
    return {
      action: "PAUSE_FOR_AUTHORIZED_REVIEW",
      owner: context.privacyLegalOwner
    };
  }

  if (!isTransientFailure(outcome.errorClass)) {
    return {
      action: "MANUAL_REMEDIATION",
      owner: context.adapterOwner,
      reason: outcome.errorClass
    };
  }

  const decision = await policyEngine.revalidate(task.decisionRef);
  if (!decision.validFor(task.scope, task.action)) {
    return {
      action: "PAUSE_FOR_AUTHORIZED_REVIEW",
      reason: "STALE_OR_INVALID_DECISION"
    };
  }

  if (task.attempt >= context.retryPolicy.maxAttempts) {
    return {
      action: "ESCALATE_RETRY_EXHAUSTED",
      owner: context.adapterOwner
    };
  }

  const delay = computeCappedBackoffWithJitter(
    task.attempt,
    context.retryPolicy
  );

  const nextAt = respectProviderRetryAfterAndDeadlines(
    context.clock,
    delay,
    outcome.retryAfter,
    decision.obligationDeadline
  );

  return {
    action: "RETRY_AT",
    nextAt,
    nextAttempt: task.attempt + 1,
    idempotencyKey: task.idempotencyKey,
    policyVersion: decision.policyVersion
  };
}
~~~

### 39.1. Deadline Warning

`respectProviderRetryAfterAndDeadlines` cannot force a vendor to recover before a statutory clock expires; if deadlines and `Retry-After` collide, **escalate or apply alternative remediation** rather than violating quotas or scope.

### 39.2. Outcome Classification Matters Most

If a post-commit timeout gets misclassified as transient for a non-idempotent adapter, automatic retry causes harm. For unknown states, **reconcile first**.

### 39.3. Durable State Persistence

Retry schedulers must persist **`attemptCount`, `nextEligibleTime`, `decisionScope`, `remoteOperationId`, `errorClass`, and `outcome`**. Never rely solely on worker RAM; execution must resume cleanly across crashes/restarts.

## 40. Contract- and Idempotency-Driven Adapter Pattern

~~~javascript
// Illustrative logic, NOT a complete production implementation.
async function deleteInAdapter(task, adapter, context) {
  const scopedDecision = await context.authority.getCurrentDecision(
    task.decisionRef
  );

  if (!scopedDecision || !scopedDecision.allows(task)) {
    return { kind: "LEGAL_HOLD_OR_POLICY_CONFLICT" };
  }

  const existing = await context.outcomes.findByKey(task.idempotencyKey);

  if (existing?.kind === "VERIFIED_COMPLETE") {
    return existing;
  }

  if (existing?.kind === "UNKNOWN_REMOTE_STATE") {
    return {
      kind: "UNKNOWN_REMOTE_STATE",
      remoteOperationRef: existing.remoteOperationRef
    };
  }

  const callResult = await adapter.requestScopedDeletion({
    tenantRef: scopedDecision.tenantRef,
    subjectRef: scopedDecision.subjectRef,
    dataProduct: scopedDecision.dataProduct,
    dataGeneration: scopedDecision.dataGeneration,
    idempotencyKey: task.idempotencyKey
  });

  const normalized = adapter.normalizeResult(callResult);
  await context.outcomes.saveSanitizedOutcome(task, normalized);

  return normalized;
}
~~~

### 40.1. Do Not Copy Verbatim—Much Remains Unimplemented

Production adapters require **authentication/authorization, transaction boundaries, schema validation, input signing, rate limiting, replay defenses, backpressure, resilience, privacy-safe auditing, and per-adapter test suites**.

### 40.2. Never Use Raw Subject Data as an Idempotency Token

Idempotency tokens should be controlled references or canonical hashes rather than raw **emails, full names, or sensitive details** leaked into URLs and logs.

## 41. Failed Deletion and Retry Test Matrix

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| DEL-01 | `DELETE` succeeds, worker crashes pre-ACK | Redelivery produces zero side effects |
| DEL-02 | Timeout after vendor actually deleted | Reconcile via operation ID prior to retry |
| DEL-03 | Vendor returns `202 Accepted` | Not immediately marked `VERIFIED` |
| DEL-04 | Vendor returns `429 Retry-After` | Honors rate limits and retry policy |
| DEL-05 | Vendor returns `403` | Halts/reviews permissions; zero auto-escalation |
| DEL-06 | Unsupported schema version | Manual remediation; no blind retry |
| DEL-07 | Primary `DELETE` affects 0 rows | Separates `ALREADY_REMOVED` vs. `SCOPE_MISMATCH` |
| DEL-08 | Tenant A and B share numeric ID | Request for A leaves B untouched |
| DEL-09 | Record generation shifts post-command | Revalidates; leaves new record intact |
| DEL-10 | Valid hold activates while job queued | Refuses execution against hold |
| DEL-11 | Hold service times out | Fails safe (blocks delete); escalates |
| DEL-12 | Hold lifted | Re-evaluates against current policies |
| DEL-13 | Search index stays stale after DB delete | Retries/removes/reindexes and verifies |
| DEL-14 | Replica lag | Does not hammer primary `DELETE` uselessly |
| DEL-15 | Cache invalidation fails | Keeps pending and retries exact cache adapter |
| DEL-16 | CDN edge serves stale copy | Verifies purge/TTL and scope |
| DEL-17 | Object delete marker leaves non-current versions | Version-aware lifecycle handling |
| DEL-18 | Previews/OCR remain after original deleted | Traces and deletes derived copies |
| DEL-19 | Warehouse job queued but unfinished | Polls job rather than submitting duplicates |
| DEL-20 | Materialized view still holds stale row | Refreshes and verifies |
| DEL-21 | DLQ TTL expires while case stays pending | Obligation remains tracked |
| DEL-22 | Poison message with broken schema | Quarantines/reviews instead of infinite loops |
| DEL-23 | Retry storm post-vendor outage | Backoff/jitter/rate isolation holds |
| DEL-24 | Circuit breaker opens | Durable backlog kept and alerted |
| DEL-25 | DSAR approaches statutory deadline | Escalates against true deadline |
| DEL-26 | Vendor ACKed without execution proof | Overall case not marked verified |
| DEL-27 | Vendor subprocessor still holds copies | Follows chain/contract instructions |
| DEL-28 | Pre-deletion backup snapshot exists | Restore reconciliation enforces decision |
| DEL-29 | Restore lands in overly broad staging | Isolated access controls and cleanup |
| DEL-30 | Queue replays already-disposed record | Blocked from reintroduction |
| DEL-31 | Offline mobile app syncs old record | Blocked or purged under current policy |
| DEL-32 | AI vector index still serves chunk | Absent in retrieval verification |
| DEL-33 | AI vendor lacks per-subject delete API | Gap documented with legal remediation |
| DEL-34 | Logs capture raw token inside diagnostics | Secrets never copied to logs |
| DEL-35 | Missing data-copy inventory | Overall status cannot pass |
| DEL-36 | Adapter loses IAM permissions | Routes to owner/escalation; zero admin bypass |
| DEL-37 | Policy version shifts mid-retry | Triggers decision revalidation |
| DEL-38 | Command delivered 100 times | Single business outcome, zero extra side effects |
| DEL-39 | Retry scheduler restarts | Preserves state and `nextAt` |
| DEL-40 | Max backoff reached | Escalates; case remains open |
| DEL-41 | Invalid external subject mapping | Never deletes via guessed email |
| DEL-42 | Distinct controller/processor roles | Honors party-specific instructions and duties |
| DEL-43 | File export previously downloaded off-platform | Records limits and recipient workflow |
| DEL-44 | Overbroad legal hold applied | Triggers scope review instead of freezing all |
| DEL-45 | User told "deleted" while tasks pending | Communications corrected to match reality |
| DEL-46 | Vendor returns `404` on wrong ID mapping | Refuses automatic verification |
| DEL-47 | Active retention exemption applies | Outcome records valid exception |
| DEL-48 | Adapter returns `SUCCESS` but verification fails | Stays `VERIFY_PENDING` / `UNKNOWN` |
| DEL-49 | Warehouse cleared raw, left derived table | Marked partial, not overall complete |
| DEL-50 | Tester lacks permission to scan cloud account | Recorded as `COVERAGE_GAP`, not `PASS` |

### 41.1. Why Are Both Positive and Negative Tests Needed?

Testing only "happy-path deletion" leaves blind spots around **post-commit timeouts, cross-tenant collisions, legal holds, vendor ACKs, DLQs, and restores**. The core engineering of retries lives in **failure paths and state boundaries**.

### 41.2. Use Synthetic Data

Provision **synthetic Tenants A/B, fake identifiers, synthetic sensitivity markers, mock vendors, and test snapshots**. Never delete or deliberately expose real user records to exercise fault injection.

## 42. Given–When–Then Tests for Hard Scenarios

### 42.1. Retrying After Timeout When Vendor Already Succeeded

~~~gherkin
Feature: Retried deletion remains safe

Scenario: Vendor executes deletion but response is lost
  Given a deletion decision is valid for synthetic subject A and tenant T
  And the vendor supports operation lookup by idempotency key
  When the first request is executed but its response is lost
  And the worker receives the same command again
  Then the worker reconciles the prior operation
  And no new deletion of a different subject is requested
  And the case records a verified outcome within its scope
~~~

### 42.2. Legal Hold Activates Prior to Retry

~~~gherkin
Scenario: A valid new hold pauses a pending deletion task
  Given a deletion was authorized for synthetic data class X
  And the first attempt failed due to temporary network outage
  And a valid scoped legal hold becomes effective before retry
  When the retry worker evaluates the pending command
  Then the prohibited disposal is not executed
  And the case is marked for authorized hold review
  And unrelated data outside the hold scope is not retained merely because of it
~~~

### 42.3. One Incomplete Adapter Keeps the Case Open

~~~gherkin
Scenario: Partial deletion is not reported as full completion
  Given the primary DB outcome is verified removed
  And the search index outcome is verified removed
  And the external processor returns only accepted
  When the workflow calculates overall status
  Then the case remains partially completed or pending verification
  And the vendor task has a named owner and follow-up action
  And no response claims every relevant copy was verified deleted
~~~

### 42.4. DLQs Preserve Open Obligations

~~~gherkin
Scenario: Retry exhaustion leads to visible escalation
  Given a required adapter repeatedly returns a transient error
  And the bounded retry budget is exhausted
  When the worker moves the task to a controlled exception queue
  Then the deletion obligation remains open
  And its owner is notified with error class and case reference
  And raw personal data is not duplicated in the exception payload
~~~

### 42.5. Restores Cannot Resurrect Records

~~~gherkin
Scenario: Restoring a backup cannot resurrect a disposed subject
  Given a synthetic subject was disposed under a valid decision
  And an older snapshot still contains the record
  When the snapshot is restored to an isolated environment
  Then the current privacy decision ledger is applied before service exposure
  And prohibited data is removed or restricted according to the decision
  And search, cache and event consumers are reconciled
~~~

## 43. Responsible Fault Injection and Chaos Testing

Retry logic is usually proven only under controlled failure injection in **test/staging**.

### 43.1. Failures Worth Simulating

- Dropping responses after adapter commit.
- Duplicate queue command delivery.
- Worker crashes at multiple checkpoints.
- Vendor HTTP `429`/`503` and `Retry-After`.
- DB deadlocks and concurrency conflicts.
- Search index lag.
- Object storage version cleanup failures.
- Partial batch execution.
- Policy/hold evaluator temporary unavailability.
- Ambiguous external ID mappings.
- Open circuit breakers.
- Retry budget exhaustion.
- Feature flag changes mid-wait.
- Restoring snapshots containing disposed data.
- Replaying events from older schemas.
- Scanners lacking privileges to verify outcomes.

### 43.2. Signals to Measure During Tests

- Exact records and tenants affected?
- Was any non-target data accidentally lost?
- Did any disposed data reappear?
- Did duplicate commands trigger unintended side effects?
- Does case status stay truthful?
- Is evidence complete within scope?
- Did retries respect quotas and deadlines?
- Did logs stay free of raw PII?
- Did DLQs and owners receive tasks properly?
- Did recovery leave backups/DR uncorrupted?

### 43.3. Never Break Production to Stage Scenarios

Inject faults strictly in **authorized environments and resources**, using synthetic data, config rollbacks, and system safeguards. Never test fault paths by deleting real people's records or accessing unauthorized resources.

## 44. When Failed Deletion Becomes a Privacy Incident

Not every retry signals a **personal data breach**, yet certain failures create clear risks to individuals:

- Sensitive data stays visible after processing should have been restricted.
- Unpurged exports get shared further with unauthorized parties.
- Search indexes leak disposed records across tenants.
- Backup restores replay deleted data back to vendors.
- Workers mistakenly wipe preserved evidence or another person's records.
- Broken retention keeps PII-laden logs far past evaluated periods.
- Queues replay marketing events after processing conditions changed.
- Rights workflows falsely confirm complete deletion.

### 44.1. Distinguishing Event Classes

| Symptom | Initial Assessment | What Cannot Be Concluded Alone |
| --- | --- | --- |
| `DELETE` timeout | Reliability failure / unknown | That HTTP timeout proves data stayed or vanished |
| Slow vendor processing | Rights / contract gap | That vendor delay alone proves a data breach |
| Record past retention period | Retention/privacy compliance risk | One timestamp without exception analysis |
| Record deleted by mistake | Integrity/availability/security risk | "No disclosure, therefore harmless" |
| Record publicly exposed or wrongly accessed | Potentially a personal data breach per law | Relying purely on internal incident labels |
| Disposed record restored and re-shared | Potential out-of-scope processing incident | "Valid backup" automatically exempts review |
| ACK without proof | Evidence/verification gap | Ticket closure alone |

### 44.2. Incident Response Flow

~~~mermaid
flowchart TD
    A[Deletion failure or unexpected outcome] --> B[Preserve safe minimal evidence]
    B --> C[Classify: transient/permanent/unknown/partial/wrong deletion]
    C --> D[Determine data, subject, tenant, copies and impact]
    D --> E[Contain active exposure or prevent unsafe retry]
    E --> F[Privacy/legal/security/owners evaluate obligations]
    F --> G[Repair root cause and reconcile all related copies]
    G --> H[Retest and verify]
    H --> I[Rights/customer/regulatory communication when required]
    I --> J[Close with limitations, evidence and prevention]
~~~

### 44.3. Never Auto-Delete Incident Evidence

Logs may require scoped preservation for investigation or valid holds. Minimize copies and restrict access; **never destroy evidence** merely to "keep KPIs green".

### 44.4. Separate Containment from Deletion

Revoking access tokens, disabling webhooks, blocking indexes, isolating buckets, or pausing consumers can cut immediate exposure. They **do not prove data was deleted**, yet they protect individuals during remediation.

## 45. RACI: Who Owns What When Retries Cannot Self-Heal?

Deletion workflows span teams and legal entities. The RACI below is a **reference template**, not a replacement for statutory controller/processor accountability.

| Activity | Data/Business Owner | Privacy/Legal | Engineering/Platform | Security/SRE | Vendor Owner | Independent Reviewer |
| --- | --- | --- | --- | --- | --- | --- |
| Define deletion purpose & scope | **A/R** | C/R | C | I | C | I |
| Verify rights requests / exceptions | C | **A/R** per workflow | C | C | C | I |
| Design adapters & retry policies | A for capability | C | **R** | **R** | C | C |
| Legal hold evaluation | C | **A/R** per authority | R implements rules | C | C | I |
| Scoped command execution | A | C | **R** | R | C | I |
| Vendor requests & escalation | A | C | C | C | **R** | I |
| Backup/restore reconciliation | A | C | **R** | **R** | C | C |
| Partial/unknown outcome review | A | C | **R** | R | R | C |
| Incident classification / notice | C | **R/A** per role | R | R | C | C |
| Per-system verification | A | C | **R** | R | R | C |
| Closure decision | **A** per authority | C/R | C | C | C | C |
| Independent audit | I | C | C | C | C | **A/R** |

**A = Accountable, R = Responsible, C = Consulted, I = Informed.** Where a matter demands a controller decision, a processor cannot assume legal authority simply because it operates the retry scheduler.

### 45.1. Do Not Cast the DPO as the "Delete Button Operator"

Where a DPO is appointed by law, respect their independent advisory and oversight role. **Authorized decision-makers and technical operators** must be clearly defined by workflow.

### 45.2. Separation of Duties for High-Risk Operations

No single operator should concurrently **self-approve scope changes, run broad production deletions, and wipe their own audit trail** where independent oversight applies. Enforce **maker-checker, JIT access, bounded approvals, and post-action review** proportionate to risk.

### 45.3. Routine Retries Do Not Require Manual Per-Attempt Approval

Retries of an **approved command with unchanged scope and idempotency** may run automatically under policy. Reserve manual review for **changed authorizations, permanent errors, unknown side effects, legal/hold conflicts, and irreversible remediation**.

## 46. Governance of Retry Policies and System Changes

Retry configuration sits inside the **privacy control plane**. Switching from 3 retries to unlimited retries risks load spikes, retention backlogs, duplicate side effects, and misleading telemetry.

### 46.1. Changes Requiring Review

- Modifying `DELETE` scope or data products.
- Changing idempotency key derivation.
- Changing policy evaluation or hold precedence.
- Adding vendors, adapters, or subprocessors.
- Switching from soft delete to physical deletion.
- Adding bulk-delete capabilities.
- Changing DB sharding or tenant routing.
- Altering queue retention, retry, or DLQ rules.
- Changing backoff timing or escalation rules.
- Changing vendor or backup verification methods.
- Altering backup retention or restore workflows.
- Adding AI indexes or feature stores.
- Adding identifying fields or free text to commands/logs.
- Changing policy effective dates or legal hold triggers.
- Modifying operator or service-account permissions.
- Enabling auto-replay on stale DLQs.
- Adding storage locations or processing regions.

### 46.2. Sample CI/CD Gate

~~~text
1. detect_deletion_scope_and_contract_changes()
2. validate_policy_and_role_dependencies()
3. compare_allowed_actions_against_prior_release()
4. verify_idempotency_and_dedupe_tests()
5. run_failure_injection_for_timeout_after_commit()
6. run_wrong_tenant_and_generation_tests()
7. run_hold_change_and_stale_decision_tests()
8. test_queue_DLQ_vendor_restore_paths()
9. confirm_sanitized_logging_and_monitoring()
10. bind_approval_to_build_and_policy_version()
11. block_release_on_unresolved_mandatory_failures()
~~~

### 46.3. Never Treat CI PASS as Legal Assurance

CI tests only modeled system rules. **Decisions on purposes, grounds, exceptions, subject rights, and retention** still belong to authorized roles under applicable laws and governance.

## 47. Case Study: EduRelay Deletes an Account While Copies Remain

### 47.1. Context

**EduRelay** is a multi-tenant learning platform. One customer is **River Academy**. In learner administration flows, River Academy determines certain purposes while EduRelay acts on instructions; other activities require separate role assessment.

Data includes:

- Profiles, emails, and phone numbers.
- Learning progress, grades, and submissions.
- Accessibility support tickets containing potentially sensitive notes.
- Logs and analytics events.
- Certificates and billing receipts.
- AI recommendations and chatbot logs.
- DSAR case records.

Architecture includes a primary PostgreSQL-like DB, read replicas, Redis-like caches, a search engine, event queues/DLQs, a warehouse, versioned object storage, an email vendor, an AI model provider, and backup snapshots.

### 47.2. Test Request

A verified learner requests data deletion under assessed conditions. The workflow decides to **delete specific datasets while retaining others under valid restricted obligations**, bound accurately to tenant, subject, and data products. This case does not assume all records may or must delete immediately.

### 47.3. First-Attempt Outcomes

| Adapter | Behavior | Accurate Outcome |
| --- | --- | --- |
| Primary DB | In-scope rows deleted cleanly | `VERIFIED_REMOVED` once checked |
| Read replica | Replication lag | `PENDING_REPLICATION_VERIFY` |
| Search | HTTP `503` | `RETRY_SCHEDULED` |
| Cache | Purge accepted | `ACKNOWLEDGED_PENDING_VERIFY` |
| Object storage | Current key `404`, old versions stay | `PARTIAL_VERSION_LIFECYCLE` |
| Warehouse | SQL job ID returned, running | `EXECUTING` / `VERIFY_PENDING` |
| Email vendor | Connection timeout post-send | `UNKNOWN_REMOTE_STATE` |
| AI index | Missing source-to-vector mapping | `BLOCKED_MAPPING_REVIEW` |
| Backup | Older snapshots hold data | `MANAGED_BY_REVIEWED_LIFECYCLE` |
| Finance archive | Verified statutory retention | `RETAINED_RESTRICTED_IF_VALID` |
| Event DLQ | Old event waiting replay | `REPLAY_POLICY_CHECK_REQUIRED` |

### 47.4. Flawed Initial Design

After receiving primary DB success, `account-service` immediately told the UI **"All your data has been deleted"**. A retry worker hammered failing tasks every 100ms; the vendor throttled traffic, the DLQ ballooned, an engineer promoted a service role to admin to wipe the warehouse, and a later backup restore resurrected profiles.

Each flaw reflects a distinct failure:

- **Incorrect completion semantics.**
- **Retry storm / throttling.**
- **Authorization bypass.**
- **Missing copy lineage.**
- **Resurrection after restore.**
- **Insufficient evidence / inaccurate rights communication.**

### 47.5. Redesign: Decide Before Dispatching

~~~mermaid
flowchart TD
    A[Verified request and lawful review] --> B[Bounded disposition decision]
    B --> C[Copy graph and system obligations]
    C --> D[Durable outbox/commands]
    D --> E[Adapters with idempotent scoped operations]
    E --> F[Per-adapter outcomes]
    F --> G[Reconcile; retry transient only]
    G --> H[Legal/vendor review for blocks]
    H --> I[Verify; close or report accurate pending state]
    G --> I
~~~

### 47.6. Handling Each Failure

**Search 503:** bounded retry with jitter plus source-to-index ID checks; verify queries and rebuild paths post-recovery.

**Cache ACK:** never treat as purged; monitor propagation/TTL and prevent stale-replica repopulation.

**Object versions:** track delete markers, old versions, thumbnails, OCR/indexes, replication, and retention locks under approved lifecycles/exceptions.

**Warehouse:** poll exact `job_id` before reissuing; inspect raw, curated, views, and backfill pipelines.

**Email vendor timeout:** look up operation ID/idempotency key or reconcile with vendor; if state stays unclear, mark unknown and escalate rather than issuing unsafe double-deletes.

**Missing AI index mapping:** never delete by approximate name; build source-to-vector mappings, block retrieval where needed, and escalate technical remediation.

**Backups:** govern under approved lifecycles and tested restore reconciliation instead of wiping snapshots to force closure.

**Finance:** protect mandatorily retained receipts while restricting unrelated uses.

**DLQ:** block non-compliant event replays under assigned owners and deadlines.

### 47.7. External Status Reporting

Rights workflows should report **lawfully accurate operational outcomes**, not merely primary DB progress. Internal tasks may keep tracking asynchronously while authorized controller/governance roles determine external responses.

### 47.8. Completion Criteria

- Every **data class/subject/tenant/action** holds a valid decision.
- In-scope adapters report **verified outcomes or valid exceptions**.
- No pending vendor operations are hidden.
- Search/cache/warehouse cannot reintroduce disallowed data.
- Backups follow approved lifecycles and pass restore tests.
- Logs/audits store no excessive sensitive copies.
- Users receive truthful responses matching facts and rules.
- Unknowns/limitations track named owners if full closure is impossible.
- Regression tests cover every observed failure mode.

## 48. Mini Case: Vendor Response Lost Post-Deletion

### 48.1. Scenario

An email vendor receives a contact deletion request; its backend deletes the contact, yet the network drops before returning the response to EduRelay. The worker logs **`TIMEOUT`** and retries a command lacking an idempotency key. On the second call, the vendor deletes a newly allocated contact using the recycled external ID.

### 48.2. Analysis

- **Unknown outcome** after call one—not confirmed failure.
- **Reused external IDs** turn duplicate commands into wrong-person deletions.
- **Missing operation lookup** makes blind retries dangerous.
- **Case status** must stay unknown and trigger reconciliation.

### 48.3. Solution

1. Bind immutable scope (tenant, subject generation, purpose, recipient).
2. Require vendor idempotency tokens or operation IDs where supported.
3. On timeout, query status by token prior to retrying.
4. Where APIs lack lookup, use authorized verification/vendor reconciliation paths.
5. Never fall back to email-matching deletes or elevated admin accounts.
6. Persist outcome and proof.
7. Escalate before statutory deadlines if clarity lags.

### 48.4. Lesson

**A timeout tells you nothing about state on the far side.** Verify state before triggering new side effects.

## 49. Mini Case: Legal Hold Appears Mid-Retry

### 49.1. Scenario

A dataset becomes eligible for disposal. A worker clears the cache, yet the primary DB times out. While waiting to retry, legal issues a **valid, narrowly scoped hold** covering one record needing preservation. The retry worker proceeds under the cached decision.

### 49.2. Two Opposite Risks

- **Violating the hold** if `DELETE` runs against in-scope records.
- **Over-retaining** if all deletion halts for unrelated records.

### 49.3. Proper Design

- Re-check **decision/policy/hold versions** prior to critical retries.
- Halt **only in-scope held records** and log the basis.
- Allow unrelated items to proceed under valid decisions.
- Prevent operators from overriding holds merely because jobs ran late.
- Once released, re-evaluate and resume disposal where eligible.
- Audit adapters that deleted prior to the hold; involve legal/privacy review if needed.
- If recovery is required, never restore whole out-of-scope datasets automatically.

### 49.4. Lesson

**Retries must carry live authority and timing checks**, not merely push stale commands across the finish line.

## 50. Mini Case: Deleted Cleanly, Then Restored from Snapshot

### 50.1. Scenario

A case reaches verified deletion across primary, search, and vendor. After a DB crash, SRE restores an older snapshot to recover service without feeding it through the privacy decision ledger. Event buses emit `account.updated` into analytics, and an email vendor messages the disposed learner.

### 50.2. Failure Chain

~~~mermaid
flowchart TD
    A[Valid disposal completed] --> B[Backup predates disposal]
    B --> C[Restore directly to production]
    C --> D[Old data becomes queryable]
    D --> E[Event or CDC republished]
    E --> F[Search/analytics/vendor recreated copy]
    F --> G[Privacy incident review]
~~~

### 50.3. Remediation

- Restore into an **isolated staging environment**.
- Load active **privacy decisions/restrictions** from a protected ledger.
- Reconcile records, tenants, and data generations before opening access.
- Verify **CDC, queues, search, caches, AI, and vendor syncs**.
- Enforce gates blocking disallowed reuse.
- When re-sharing has already occurred, assess impact and duties under incident response.
- Include restore testing inside DR and retention drills.
- Share ownership across privacy, SRE, and data engineering.

### 50.4. Lesson

**Deletion lasts only as long as every recovery path respects it.** Retrying `DELETE` never replaces restore reconciliation.

## 51. Failure/Retry Risk Register

| ID | Scenario | Potential Individual Impact | Key Control |
| --- | --- | --- | --- |
| DR-01 | Post-commit timeout + non-idempotent retry | Wrong deletion or side effects | Idempotency + reconcile-first |
| DR-02 | Tight retry loop on vendor `429` | Delays rights fulfillment across users | Backoff/jitter/fairness |
| DR-03 | Legal hold bypassed | Loss of evidence or compliance breach | Versioned hold checks |
| DR-04 | Overbroad hold applied | Excess data kept past need | Scoping/minimization/review |
| DR-05 | Wrong external ID / tenant | Another person's data wiped | Identity/tenant binding |
| DR-06 | Primary wiped, search left dirty | Old data leaked in search | Copy graph / index adapter |
| DR-07 | Unowned DLQ | Forgotten erasure duty | Durable tracking / escalation |
| DR-08 | Vendor ACK marked `VERIFIED` | User misinformed | Clear outcome semantics |
| DR-09 | Backup restore resurrects rows | Unlawful reuse/sharing | Restore reconciliation |
| DR-10 | Entire snapshots wiped for one DSAR | Loss of DR / retained data | Backup policy / authorized review |
| DR-11 | Wrong warehouse partition deleted | Loss of other tenants' data | Scoped queries / generation checks |
| DR-12 | Queue replays old marketing event | Unlawful secondary processing | Consumer purpose gate |
| DR-13 | AI vector chunks outlive source | Exposure/inference via RAG | Source-linked vector deletion |
| DR-14 | Retry logs dump raw `health_note` | Extra sensitive PII copy created | Structured safe audits |
| DR-15 | Vendor shifts API/retention silently | Deletion instructions dropped | Contract version / drift checks |
| DR-16 | Partial verification scan coverage | False completion claims | Inventory & coverage tracking |
| DR-17 | Policy shifts while stale jobs run | Wrong delete or wrongful keep | Revalidation / version binding |
| DR-18 | Soft delete leaves raw storage active | Unauthorized processing persists | Physical/derived lifecycles |
| DR-19 | Over-confident completion notices | Erosion of control & transparency | Truthful rights communications |
| DR-20 | Retry automation overrides legal hold | Legal safeguards broken | SoD & legal exception flows |

### 51.1. Weigh Harm Instead of Counting Exceptions

Failing to delete **one health record** on a public endpoint outweighs dozens of anonymized aggregate cleanup retries. Weigh **affected count, sensitivity, reachability, harm, duration, and revocability**.

### 51.2. "Risk Accepted" Cannot Override Law

When deletion/restriction is mandatory, managers cannot waive duties with a "risk accepted" sign-off. Require **remediation, interim controls, and authorized decisions**, or suspend non-compliant processing.

## 52. Evidence Package: Proving Retries and Deletions Were Handled

A technical/governance evidence package may contain:

1. Case/decision reference.
2. Data product and subject group (never raw profiles).
3. Tenant and recipient scope.
4. Legal basis/conditions and exception/hold evaluation ref.
5. Policy version and approval binding.
6. Copy graph/version referenced.
7. Mandatory adapters with capabilities and limits.
8. Command ID, idempotency key ref, and attempt log.
9. Error classes and retry/exhaustion trail.
10. Per-adapter results: `ACCEPTED`, `EXECUTED`, `VERIFIED`, `BLOCKED`, `UNKNOWN`.
11. Read-after-delete, ledger, or replication proof where applicable.
12. Vendor confirmation and evidence scope.
13. Backup lifecycle / restore reconciliation outcomes.
14. Unchecked systems/copies with named owners.
15. Incident/rights communication decisions if triggered.
16. Remediation status and regression tests.
17. Timestamp, environment, and build/version.
18. Authorized reviewer/approver sign-offs.
19. Retention limit for the evidence package itself.
20. Final case state and interpretation caveats.

### 52.1. Sample PII-Free Evidence YAML

~~~yaml
deletion_case: synthetic-case-041
decision_ref: synthetic-approval-041
policy_version: 4
subject_scope_ref: protected_subject_mapping_041
tenant_ref: test_tenant_a
copy_inventory_ref: copygraph-v7
required_adapters:
  primary_db:
    state: VERIFIED_REMOVED
    evidence_ref: transaction_and_query_test_041
  search_index:
    state: VERIFIED_REMOVED
    attempts: 3
    last_error_class: TRANSIENT_DEPENDENCY_UNAVAILABLE
    evidence_ref: synthetic_index_query_041
  vendor_email:
    state: ACKNOWLEDGED_PENDING_EXECUTION
    attempts: 1
    operation_ref: protected_vendor_operation_041
  warehouse:
    state: VERIFIED_PURGED
  managed_backup:
    state: GOVERNED_BY_APPROVED_LIFECYCLE
    restore_reconciliation: TESTED_ON_SYNTHETIC_RECORDS
unknown_or_missing:
  - old_export_registry_pending_review
overall_state: PARTIALLY_COMPLETED
case_owner: privacy_operations
next_action: vendor_and_export_reconciliation
raw_personal_data_in_evidence: false
~~~

### 52.2. Synthetic `evidence_ref` Strings Are Not Real Proof

In production, references must point to **protected, inspectable logs, reports, or configs**—never empty placeholder strings.

### 52.3. Evidence Records Can Also Constitute Personal Data

Case IDs, subject refs, operators, and timestamps can identify individuals. Enforce **least privilege, minimization, retention, and audits** on evidence stores.

## 53. Checklist for Designing Retry Mechanisms in Deletion Workflows

### A. Decisions and Scope

- [ ] Valid deletion trigger exists: retention, DSAR, vendor exit, or other decision.
- [ ] Subject/authority verified where required.
- [ ] Data and purposes categorized by data class.
- [ ] Retention duties, holds, and restrictions checked.
- [ ] Exact scope defined: tenant, subject, data product, generation.
- [ ] Owner and policy/decision version bound.
- [ ] Copy inventory and adapter obligations mapped.
- [ ] Valid non-deletion exceptions explicitly documented.

### B. Retry Safety

- [ ] Errors classified: transient, permanent, legal, unknown.
- [ ] No blind retries after timeouts that could have committed.
- [ ] Scoped, stable, protected idempotency keys in place.
- [ ] Durable state and inbox/dedupe mechanism enabled.
- [ ] Backoff, jitter, attempt caps, and rate budgets configured.
- [ ] `Retry-After` and quotas respected cleanly.
- [ ] Circuit breakers keep tasks in durable backlogs.
- [ ] High-risk operations revalidate prior to execution.
- [ ] Policy version conflicts handled cleanly.
- [ ] Tenant fairness and pre-deadline escalations configured.
- [ ] Never auto-escalate privileges to force past 403s, holds, or version conflicts.

### C. Distributed Execution

- [ ] Outbox/event publishing prevents command loss on crash.
- [ ] DLQs carry owners, policies, and separate retention limits.
- [ ] Per-adapter partial outcomes tracked distinctly.
- [ ] Primary DB transactions and replica lag accounted for.
- [ ] Cache/CDN purges and auth boundaries enforced.
- [ ] Search, BI, and materialized views mapped.
- [ ] Object versions, previews, and OCR copies mapped.
- [ ] Queue replays blocked from reviving disposed data.
- [ ] AI vectors/chunks/features map back to source IDs.
- [ ] Vendor operation IDs, statuses, and limits tracked.
- [ ] Backup restores reconcile privacy decision ledgers.
- [ ] Local export / subprocessor gaps carry assigned owners.

### D. Verification and Governance

- [ ] `Accepted` stays distinct from `Executed` and `Verified`.
- [ ] `NOT_FOUND` evaluated strictly within accurate identity scope.
- [ ] Cases stay open while mandatory adapters remain pending.
- [ ] Minimal evidence omits raw user records and secrets.
- [ ] Monitoring tracks deadlines, DLQs, retry storms, and unknowns.
- [ ] Coverage gaps and unregistered stores tracked visibly.
- [ ] Incident/rights escalations and truthful notices implemented.
- [ ] Regression tests cover fail-after-commit, duplicates, holds, and restores.
- [ ] Policy reviews trigger on vendor, schema, region, or retention changes.
- [ ] Closure conditions and owners explicitly approved.

## 54. Common Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "HTTP `DELETE` returning 200 means all copies are gone." | May cover only one endpoint or store. |
| "More retries guarantee eventual success." | Permanent/legal blocks never clear; storms worsen outages. |
| "Timeout means the command never reached the target." | It may have committed while the response dropped. |
| "HTTP 202 means verified." | Typically indicates async acceptance only. |
| "HTTP 404 definitely confirms the right user was deleted." | May reflect wrong ID, tenant, or mapping. |
| "Every 409 should just be retried." | May signal a legal hold or version conflict. |
| "HTTP 403? Swap in an admin token." | Investigate permissions; never bypass checks. |
| "Idempotency just means calling `DELETE` on the same URL again." | Requires immutable scoped keys and side-effect guarantees. |
| "A message queue guarantees system-wide exactly-once execution." | DBs, vendors, and ACK gaps still duplicate calls. |
| "Dead-lettering ends the job." | The underlying obligation can still remain open. |
| "Deleting a DLQ message resolves the DSAR." | DLQs are not target data stores. |
| "One cron job clearing the DB handles all data products." | Copies, tenant/field policies, and adapters remain needed. |
| "Soft delete equals erasure." | Underlying data persists and stays accessible. |
| "Keep retrying to push past object retention locks." | Check holds, duties, and authority first. |
| "A legal hold means keeping everything forever." | Holds must remain scoped and periodically reviewed. |
| "Delete as fast as possible even if backups break." | Balance legality, safety, and recoverability. |
| "Backups have nothing to do with erasure rights." | Unsafe restores resurrect disposed records. |
| "Restore straight to production and clean up later." | Reconcile decisions prior to serving where needed. |
| "Vendor ACK proves deletion in logs and backups." | Require scoped evidence and limits. |
| "GDPR forces all systems to erase within 24 hours." | No universal 24-hour rule exists for all activities. |
| "Hashed emails are anonymous." | Often linkable and re-identifiable. |
| "Vectors aren't personal data, skip them." | Embeddings/features can relate to individuals. |
| "Deleting the original deletes thumbnails and indexes too." | Derived copies carry separate lifecycles. |
| "Just roll back DB deletes if something breaks." | Can illegally resurrect disposed data. |
| "Elevating privileges fixes adapters faster." | Risks over-deletion and broken audits. |
| "Testing the happy path suffices." | Retries require fault injection, partials, unknowns, and restores. |
| "Testing on live users is more realistic." | Use synthetic data; never endanger real people. |
| "Gone from UI means gone everywhere." | Caches, warehouses, and vendors can retain data. |
| "Not appearing in one query means no copies exist." | Verify mappings, consistency, and copy lineage. |
| "Developers decide every legal hold." | Authorized legal/business roles govern holds. |
| "Several verified adapters allow closing the whole case." | Closure must weigh all obligations and exceptions. |
| "Log full payloads for thorough audits." | Creates extra PII exposure; log minimal metadata. |
| "Every retry bug is a personal data breach." | Assess actual events and applicable law. |
| "No hacker means no privacy risk." | Broken retention, misuse, or wrongful deletes cause harm too. |
| "Tenant A's approval applies to Tenant B." | Rights, contracts, and data differ. |
| "Old commands stay valid across policy versions." | Enforce revalidation and version checks. |
| "Disabling circuit breakers speeds completion." | Overloads vendors and worsens backlogs. |
| "Exhausting retries cancels the duty." | Route to named remediation and escalation. |
| "Withdrawing consent always deletes everything." | Separate independent purposes and legal duties. |
| "A signed DPA removes any need to verify vendors." | Contracts alone do not prove live payload outcomes. |

## 55. Self-Check Questions

**Q1.** A worker calls vendor `DELETE`; the vendor may have executed it, yet the response times out. Next step?

**Hint:** Transition to `UNKNOWN`, query operation/idempotency status, or reconcile prior to retrying.

**Q2.** Why does exponential backoff need jitter when thousands of jobs fail simultaneously?

**Hint:** To spread out attempts and prevent synchronized retry storms.

**Q3.** Why avoid swapping to an admin token immediately upon HTTP 403?

**Hint:** It could bypass tenant, permission, or hold boundaries; inspect root cause and authority.

**Q4.** Primary deletion succeeded, yet search returned 503. Overall status?

**Hint:** Partial/pending until in-scope search items are cleaned and verified.

**Q5.** A DLQ holds a command past max retries. Can the DSAR close as complete?

**Hint:** No. It remains an unverified obligation needing an owner and escalation.

**Q6.** Why is an email-only idempotency key inadequate?

**Hint:** Emails change or get recycled, tenant/decision/action/generation bindings are missing, and PII leaks into keys.

**Q7.** What does HTTP 202 from a vendor API prove?

**Hint:** Usually acceptance only—not execution or verification; inspect contract semantics.

**Q8.** A legal hold activates after command creation but before retry. What is required?

**Hint:** Revalidate holds/policies and pause exact in-scope records.

**Q9.** An older backup snapshot holds deleted data. Must you destroy the entire snapshot immediately?

**Hint:** Depends on law, technology, and approved backup lifecycles; enforce restore reconciliation and access controls.

**Q10.** Why isn't `NOT_FOUND` always a success?

**Hint:** ID mapping or tenant filters may be wrong while the real record survives.

**Q11.** Why does a transactional outbox reduce lost deletion events?

**Hint:** Business state and outbox events commit in one transaction where supported, paired with retried publishing.

**Q12.** Does an outbox alone guarantee end-to-end exactly-once execution?

**Hint:** No. Publishing, broker redelivery, and remote API windows still duplicate requests; consumers need idempotency.

**Q13.** A search document was deleted, yet reindexing from raw archives brings it back. Fix?

**Hint:** Privacy state ledger, policy-aware ingestion filters, and lineage—not just retrying index deletes.

**Q14.** A vendor returned ACK without proof. What state should be recorded?

**Hint:** `Acknowledged / pending verification`, stating clear limits.

**Q15.** Should full profiles go into DLQ payloads for debugging?

**Hint:** Not by default; that multiplies PII copies—log minimal metadata and synthetic/case refs.

**Q16.** Does closing an account automatically erase legally retained financial receipts?

**Hint:** No. Evaluate per data class, obligations, and usage restrictions.

**Q17.** What must be checked when queues replay events after processing conditions change?

**Hint:** Current purpose, active rights, policies, and consumer gates.

**Q18.** Should an AI vector store lacking email strings still be considered for deletion?

**Hint:** Potentially yes, if embeddings or chunks remain linkable or allow personal inference.

**Q19.** Why test fault injection with synthetic Tenants A and B?

**Hint:** Verifies cross-tenant isolation and retry safety without risking real individuals' data.

**Q20.** What goes wrong when an adapter reads `UNKNOWN` yet the UI prints `COMPLETED`?

**Hint:** Broken completion semantics and inaccurate reporting; reconcile/escalate and communicate accurately.

**Q21.** What follows retry budget exhaustion?

**Hint:** Durable escalation/manual remediation with an open case and deadline owner.

**Q22.** Why avoid identical retry policies across every subsystem?

**Hint:** Rate limits, idempotency support, consistency, deletion mechanics, obligations, and impact vary widely.

## 56. Capstone Exercise: Designing DeleteRescue for CampusCloud

**Hypothetical Context:** **CampusCloud** serves multiple schools and enterprises; in one operational track, schools act as controllers and CampusCloud processes under instructions, while other flows require separate role assessment. Data covers emails, learner profiles, progress, grades, certificates, assignment files, potentially sensitive accessibility notes, tickets, analytics, AI recommendations, security logs, and billing records.

Platform components:

1. Profile service and primary relational DB.
2. Multi-region read replicas.
3. Redis-like caches and CDN.
4. Search engine.
5. Object storage, versioning, thumbnails, and OCR.
6. Queues/event buses, retry workers, and DLQs.
7. Analytics warehouse and BI exports.
8. Model API, vector store, and feature store.
9. Email provider and support SaaS.
10. Backups, PITR, and DR environment.
11. IAM/authorization, policy registry, and legal hold service.
12. DSAR/rights workflow and incident management.
13. Tenants/controllers subject to differing statutory and contractual terms.

### Bugs to Resolve

- Backend returns success immediately after primary DB delete.
- Vendor times out after receiving delete without an operation-lookup API.
- Retry worker resends commands lacking idempotency keys.
- Search deletes asynchronously, leaving snippets visible in UI.
- Replica lag causes cache refreshes from stale replicas.
- Object delete markers leave old versions and previews intact.
- Unowned failed delete messages accumulate in the DLQ.
- Warehouse delete jobs require compaction and materialized view refreshes.
- AI vector index lacks source-document IDs.
- Vendor only replies "request accepted" by email.
- Queue replays already-disposed records.
- New legal hold activates while deletion job sits in retry queue.
- Another tenant shares matching numeric IDs.
- Backup restore resurrects learner profiles.
- Incident logs contain raw emails, `support_note`, and mock access tokens.
- Finance records carry separate retention duties.
- Policy upgrades to v4 while queued jobs still run v3.
- Retry storm hits vendor rate limits.
- A new subprocessor stores delivery history off-inventory.
- Scanner misses one cloud account.
- DSAR approaches statutory deadline with zero escalation.

### Tasks

1. **Scope and roles:** identify deletion authorities, data categories, controller/processor roles, and permissions.
2. **Legal assessment:** list checks and exceptions without inventing one universal deadline.
3. **Copy graph:** diagram copies from primary through index, cache, queue, warehouse, AI, files, vendors, and backups.
4. **Command contract:** propose schema covering decision, action, tenant, subject, generation, policy version, and idempotency.
5. **Idempotency:** demonstrate how repeated delivery yields zero extra side effects.
6. **Unknown remote state:** design post-commit timeout handling where vendors lack operation lookup.
7. **Error taxonomy:** classify transient, permanent, legal, auth, unknown, partial, and evidence gaps.
8. **Retry strategy:** select backoff/jitter/rate caps/attempt bounds matching given constraints; explain tradeoffs.
9. **Circuit breaker:** define trip conditions and durable backlog preservation.
10. **Outbox/inbox:** design crash-safe event publication and deduplication.
11. **DLQ:** establish ownership, escalation, retention, and safe replay policies.
12. **State machine:** draw case-level and per-adapter state transitions.
13. **Primary & replicas:** handle concurrent edits, `DELETE 0 rows`, and replication lag.
14. **Search & cache:** prevent stale reads and stale-source reindexing.
15. **Object storage:** handle versions, thumbnails, OCR, CDN, and backups.
16. **Warehouse:** poll jobs, inspect partitions, views, backfills, and exports.
17. **AI:** apply source-to-vector mappings, inference log handling, and vendor obligations.
18. **Vendors:** track ACK/executed/verified and follow processor/subprocessor chains.
19. **Backups:** design restore isolation and ledger reconciliation.
20. **Legal holds:** halt exact scope on new holds without freezing unrelated records.
21. **DSARs:** separate decision, execution, proof, rights responses, and deadline escalation.
22. **Evidence:** produce PII-free reports stating unknowns and limits.
23. **Monitoring:** pick at least ten KPIs covering retry backlog, outcomes, vendor lag, resurrection, and coverage.
24. **Test plan:** write at least 25 tests covering post-commit timeout, duplicates, cross-tenant, version shifts, restores, and DLQs.
25. **Fault injection:** simulate worker crashes at three checkpoints proving zero lost cases.
26. **RACI:** assign data owners, privacy/legal, platform, security, vendor, and reviewers.
27. **Incident drill:** evaluate a disposed profile resurrected and re-sent to the email vendor.
28. **Go/no-go:** define release blockers if retry safety or rights/hold controls fail.
29. **Recovery plan:** propose evidence/contract/remediation paths where vendor APIs lack verification.
30. **Reflection:** why does avoiding excess data collection and sharing simplify deletion retries upfront?

### Suggested Deliverables

- **A sequence/failure workflow diagram** from trigger to verification.
- **A YAML/JSON deletion command contract** and idempotency key spec.
- **An error classification and retry decision table.**
- **State machines** for cases and per-adapter tracking.
- **A copy–adapter–outcome–evidence matrix.**
- **An incident/runbook** for vendor timeouts and restore resurrection.
- **A Given–When–Then suite** using synthetic tenants.
- **A KPI dashboard** limited to safe metadata.
- **A RACI and risk register.**
- **A Go/No-go decision** naming owners, reasons, and limitations.

### Passing Criteria

A solution passes when deletion commands are **validly decided, tightly bound to data and tenants, safe under repetition, retried within bounds, and halted on non-self-healing errors**; connected systems report meaningful outcomes where **ACK and UNKNOWN never pose as VERIFIED**; legal holds and retention obligations hold firm; **replays/restores cannot reintroduce disallowed records**; open tasks keep named owners and escalations; and evidence proves accountability without duplicating personal data.

## 57. Key Takeaways

**Failed deletion and retry mechanisms** go far beyond resending HTTP requests. They sit at the core of **privacy governance, data lifecycle control, and distributed systems reliability**. You must know **which data deletes under which decision, across which copies, under which preconditions, and whether scoped verification succeeded**.

The core discipline is **error classification prior to retry**: transient faults take bounded backoff and jitter; legal, permission, or schema errors demand review; timeouts with uncertain state require **reconciliation before repetition**. Every deletion command needs **scope, policy/decision version, identity binding, and idempotency**, routed through durable workflows with per-adapter states, owned DLQs, deadline tracking, and minimal evidence.

**Never equate accepted requests with deleted data; never treat `NOT_FOUND` on wrong IDs as proof; never retry past legal holds; never elevate admin tokens to hide failures; never wipe valid backups recklessly; and never let restores or replays resurrect disposed data.** Treat primary DBs, replicas, caches, search, object versions, event queues, warehouses, AI, vendors/subprocessors, and backups as one **obligation graph** needing continuous reconciliation.

The goal is not a "retry until green" button, but the **ability to execute valid deletion decisions cleanly, cause zero extra harm on failure, and furnish transparent proof that every in-scope system was handled appropriately**—even when networks, vendors, or infrastructure fail.
