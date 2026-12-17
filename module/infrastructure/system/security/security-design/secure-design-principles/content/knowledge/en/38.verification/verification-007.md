# Verifying Auditability

**Auditability** is a system's ability to generate, protect, correlate, retrieve, and explain **trustworthy evidence about security-significant actions or decisions**. A system with strong auditability enables authorized personnel to answer: **who did what, to which resource, within what scope, when, why it was permitted or denied, what the real effect was, and whether the evidence remains complete and intact when an investigation is needed?**

**Verifying auditability** is not simply checking that a log line appears after clicking a button. It is a **verification** activity: reconciling auditability requirements against the actual behavior of APIs, databases, queues, workers, evidence stores, query permissions, and recovery flows. You must test success paths, denials, errors, retries, concurrency races, disconnections, and administrative actions.

In the **Verification** chapter of the **Secure Design Principles** module, this lesson applies **least privilege, secure defaults, defense in depth, and fail-secure error handling**, together with identifying **trust boundaries**, reducing attack surface, and evaluating architecture before deployment. The ultimate goal is ensuring that modifying a component does not leave sensitive actions **uninspectable, unreconcilable, or unaccountable at the appropriate level**.

> **Rule:** an action that occurred cannot be considered "auditable" merely because a service claims it wrote a log. There must be **authoritative evidence sources, event contracts, recording guarantees, integrity protection, and independent verification processes** commensurate with risk.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **auditability**, audit trails, diagnostic logs, distributed tracing, monitoring, business events, and forensic readiness.
2. Translate business/security requirements into testable **audit assertions** covering coverage, attribution, causality, completeness, integrity, retention, and retrievability.
3. Verify **actor, workload, delegation, tenant, action, resource, decision, outcome**, and the relationship among attempt, commit, completion, and denial.
4. Build tests for auditing across APIs, databases, async workers, IAM, control planes, sensitive data, and multi-tenant systems.
5. Evaluate **transactional outbox, retries, deduplication, reconciliation, event ordering, clock skew, and fail-safe behavior** when the audit pipeline is unavailable.
6. Verify evidence protection against tampering/deletion, insider threats, data leakage, and cross-tenant queries; understand limits of hashes, signatures, and immutable storage.
7. Design a **verification matrix**, completeness measurements against independent sources, Go/No-Go criteria, and audit-gap response runbooks.

## 1. Why Are Logs Alone Not Enough for Auditability?

Suppose an access management system contains:

```typescript
// Illustrates a design with insufficient evidence.
await changeRole(userId, "admin");
logger.info("Role changed successfully");
```

That log line does not tell us:

- Who was the **initiator**? Which admin, or a worker acting on an admin's behalf?
- Which **tenant, project, and user** did the privilege change affect?
- Were **policy, MFA/step-up, approval, and resource state** checked before granting privileges?
- Was the log written **before or after DB commit**? What happens if the process crashes in between?
- Could an attacker forge a similar log line without actually granting privileges?
- Is the log protected from tampering/deletion, queryable during an incident, and retained long enough?
- Is it possible to detect when a privilege change **occurred without any log**?

Therefore, verifying auditability must examine the **evidence chain from actual action to storage and query**, not just API loggers.

### 1.1. Distinguishing Data Types

| Concept | Purpose | Limitation When Used Instead of Audit |
|---|---|---|
| **Application log** | Troubleshooting service errors and operations | May be sampled, dropped, lack actor/resource, or log before commit |
| **Distributed trace** | Tracking execution paths, latency, and span relationships | May be sampled; a green span does not prove business commit |
| **Metrics** | Counting and measuring group trends | Cannot explain individual actions or specific resources |
| **Domain event** | Announcing a business state transition | May lack authorization decision provenance or evidence retention |
| **Audit event** | Recording action/decision/outcome per audit contract | Useful only if provenance, completeness, integrity, permissions, and retention are verified |
| **Audit trail** | Evidence sequence sufficiently linked for investigation | Untrustworthy if events can be injected/altered or lack causal links |
| **Forensic readiness** | Preparedness to collect, preserve, retrieve, and analyze evidence | Requires processes, people, tools, and legal standing, not just schemas |

**No single log format guarantees auditability.** Requirements vary by asset, risk level, business domain, and compliance obligations; this lesson teaches how to **design verification tests**, rather than prescribing a single retention period or field set for all organizations.

## 2. Defining Auditability as Testable Properties

A practical verification framework can split criteria as follows:

| Property | Verification Question | Typical Evidence |
|---|---|---|
| **Coverage** | Does every action requiring audit emit the right event? | Event catalog reconciled against endpoints, jobs, and state transitions |
| **Completeness** | Are events lost on timeouts, crashes, overload, or retries? | Commit/outbox reconciliation, gap metrics |
| **Accuracy** | Do events reflect real actor/action/resource, decision, and outcome? | Identity/policy/DB sources, end-to-end assertions |
| **Attribution** | Can verified principal, workload, and delegation be identified? | Authenticated identity, workload credentials, grant references |
| **Causality** | Can attempt → decision → commit → async completion be linked? | Correlation/causation IDs, resource versions, command/job IDs |
| **Integrity** | Is unauthorized modification, deletion, or injection prevented/detected? | Access controls, append-only constraints, integrity verification |
| **Availability** | Can authorized responders query evidence during an investigation? | Read-path tests, backup/restore, query SLOs |
| **Confidentiality** | Do audits avoid leaking tokens, PII, and cross-tenant data? | Schema allowlists, RBAC, masking, negative tests |
| **Retention & disposal** | Is evidence kept and disposed of per policy? | TTL, legal hold, archive/restore/delete tests |
| **Detectability** | When evidence is missing/wrong, are alerts and responders triggered? | Audit gap alerts, reconciliation, runbooks |

Properties must be balanced by risk. For example, storing full raw payloads "for completeness" can **harm confidentiality**, while stripping all IDs can break action correlation. Aim for **sufficient to prove, without over-collecting**.

### 2.1. Requirement Statement Pattern

Avoid:

> "The system must have audit logs."

Prefer:

> "Every successful privilege change on sensitive resources must leave durable evidence bound to the authenticated actor, scope, before/after permission versions, and commit; when evidence cannot be stored per policy, the operation must not silently complete."

The second statement specifies **subject, trigger, outcome, required fields, and error behavior**, making it directly testable.

## 3. From Threat Model to Action Inventory

Auditability reviews should start from **risky actions**, not from whatever events loggers currently emit. Use threat models, asset catalogs, high privileges, data flows, trust boundaries, and internal policies to build an **audit coverage matrix**.

| Group | Actions to Examine | Risk Without Evidence |
|---|---|---|
| **Authentication/session** | Login, step-up, recovery, revocation, device/method changes | Cannot tell how an account was compromised |
| **Authorization/IAM** | Role grant/revoke, policy changes, impersonation, break-glass | Unknown who opened privileges and whether still valid |
| **Sensitive data** | View, bulk read, export, download, sharing permission changes | Cannot trace data access or exfiltration |
| **Business integrity** | Approvals, sensitive state changes, refunds, payout account edits | Cannot reconstruct fraud or financial impact |
| **Control plane** | IAM/secret changes, audit config, network, deploy, high-risk feature flags | Unknown when safeguards were altered |
| **Audit self-protection** | Disabling audit, altering retention, deleting/exporting records, editing read perms | Attackers cover their tracks |
| **Failure/recovery** | Retries, rollbacks, restores, failovers, reconciliations | Unknown which actions remain pending or committed |

**Not every simple read or network packet needs identical detail.** Prioritize investigation goals and permitted collection; **mandatory complete events** must never be silently sampled away simply because observability is overloaded.

### 3.1. Coverage Across All Entrypoints

One action may traverse many paths:

- API v1/v2, REST/GraphQL/RPC.
- Admin consoles and back-office tools.
- Batch jobs, scheduled jobs, queue consumers, workflow engines.
- Support impersonation and delegated access.
- Maintenance scripts, migrations, and emergency paths.
- Internal APIs or direct commands to resource stores.

Testing auditing only from the UI can miss **background jobs modifying permissions without passing through audit middleware**. Every event catalog entry must name its **actual emission point** and any equivalent alternate paths.

## 4. Audit Event Contract Example

An event contract must distinguish **required fields** from **optional fields** and specify each field's trusted source.

```json
{
  "schema_version": 2,
  "event_id": "evt-9207",
  "event_type": "iam.role_grant.committed",
  "occurred_at": "2026-12-03T04:00:00Z",
  "recorded_at": "2026-12-03T04:00:00.124Z",
  "producer": "access-control-service",
  "actor": {
    "subject_ref": "user:admin-17",
    "authentication_context": "recent-step-up"
  },
  "executor": {
    "workload_ref": "access-control-service"
  },
  "delegation_ref": null,
  "action": "iam.role_grant.create",
  "resource": {
    "type": "role-grant",
    "id": "grant-881",
    "tenant_ref": "tenant-alpha"
  },
  "authorization": {
    "decision": "PERMIT",
    "policy_version": "policy-v12"
  },
  "outcome": "COMMITTED",
  "resource_version": 9,
  "command_id": "cmd-374",
  "correlation_id": "flow-618",
  "causation_id": "cmd-374",
  "reason_code": "APPROVED_CHANGE"
}
```

This is **sample data**; IDs, timestamps, and policy names are illustrative only. Never assume an event containing all fields is trustworthy. Client-sent payloads could spoof `actor.subject_ref`, `tenant_ref`, and `outcome`.

### 4.1. Verifying Provenance of Each Field

| Field | Source to Verify | Common Errors |
|---|---|---|
| `event_type` | Approved event catalog and producer | Client picks `"admin granted"` event type |
| `actor` | Authenticated identity/session from trusted source | Self-asserted `X-User-Id` header |
| `executor` | Authenticated workload identity | Logging service name from unverified payload |
| `tenant_ref` | Resource ownership and principal scope | Trusting `tenant_id` in request body |
| `action/resource` | Authoritative domain command and resource | Logging only raw URL, missing resource version |
| `decision` | Real authorization outcome with policy version | Logging Permit before PDP responds |
| `outcome` | DB commit or grounded external confirmation | Logging COMPLETED right after HTTP 202 |
| `occurred_at` | Controlled source clock / event semantics | Treating timestamps as a total global ordering |
| `command_id` | Command/idempotency contract | Using request ID instead of business key |
| `correlation_id` | Tracing context or edge-generated normalized ID | Treating correlation ID as authorization proof |

### 4.2. Distinguishing Actor, Executor, Subject, and Resource

When a support agent uses valid impersonation rights to update customer info, distinguish at minimum:

```text
initiating_actor = support-agent:42
executing_workload = account-service
on_behalf_of = customer:58 (with verified delegation/grant)
affected_resource = customer-profile:58
action = profile.update
outcome = COMMITTED
```

Logging only `actor=customer:58` **misattributes accountability**. Logging only `actor=account-service` hides the human initiator. Impersonation permissions, approvals, purpose, and duration must obey policy and carry matching evidence.

## 5. Attempt, Decision, Commit, and Completion Audits Must Align

In distributed applications, a single button click can generate multiple distinct events and outcomes:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant API as Export API / PEP
    participant PDP as Authorization
    participant DB as Job DB + Audit Outbox
    participant Q as Broker
    participant W as Export Worker
    participant ST as Private Object Store
    U->>API: POST /exports
    API->>PDP: principal + action + resource
    alt Denied
        PDP-->>API: DENY
        API->>DB: Record denied attempt (per policy)
        API-->>U: 403, no job created
    else Permitted
        PDP-->>API: PERMIT
        API->>DB: Commit job + accepted audit intent
        DB-->>API: JobId committed
        API-->>U: 202 ACCEPTED
        DB->>Q: Publish outbox event
        Q->>W: Deliver job
        W->>W: Verify scope + state
        W->>ST: Write private artifact
        W->>DB: Commit completed outcome + audit
    end
```

Tests can verify:

1. **Attempt** is recorded per policy: what was requested, by which actor, with what outcome.
2. **Decision** is Permit/Deny/Indeterminate from a trusted decision point, including policy version.
3. **Commit** appears only when the business transaction committed; rollbacks never emit false "committed" events.
4. **Async completion** is recorded separately once worker and output store verify results.
5. **Download/consumption** emits its own accurate event if policy requires; issuing a signed URL does not prove the file was downloaded.

### 5.1. States That Must Not Be Conflated

| State | Verifiable Meaning | Does Not Mean |
|---|---|---|
| `ATTEMPTED` | Command was received for evaluation | Was authorized |
| `DENIED` | Policy/guard rejected it | System failed; unknown outcome |
| `INDETERMINATE` | Missing conditions to decide authorization | Definite Permit or Deny |
| `ACCEPTED` | Command/job durably recorded | Work finished |
| `COMMITTED` | Change committed at authoritative source | All downstream systems applied it |
| `PENDING_EXTERNAL` | External step lacks confirmation | Failed or never happened |
| `COMPLETED` | Sufficient evidence satisfies completion contract | Inferable from a single HTTP 200 |
| `COMPENSATED` | Verified compensating action ran | Undid all occurred consequences |

Depending on business needs, you need not emit an event for **every** state; however, every event type committed in the catalog must have **testable triggers and semantics**.

## 6. Verifying Completeness from Independent Sources

A common mistake is defining audit completeness as:

```text
count(audit_events_received) / count(audit_events_emitted) = 100%
```

That ratio can hit 100% even if the service **never emitted events for half its committed changes**. Producer self-reported counts are not an independent source for measuring coverage.

### 6.1. Defining the Right Denominator

For actions obligated to emit audit events on commit:

```text
N = count of independently grounded committed sensitive changes
M = count of changes in N having valid, linkable audit events
    with accurate actor/action/resource/outcome within latency bounds

Audit coverage within deadline = M / N
```

**Note:** this is an illustrative metric, not a mandatory threshold standard. Define the source of N (DB transitions/transaction logs/ledgers/reconciliation), late-arrival handling, deduplication, and auditable event types. If the source of truth and audit share the same table/logic, independence drops.

### 6.2. Reconciliation Example

Suppose across a window past the processing deadline:

| Signal | Hypothetical Count |
|---|---:|
| Privilege changes committed at authoritative source | 1,000 |
| Changes with valid events within deadline | 995 |
| Changes with late events arriving past deadline | 3 |
| Changes missing matching events | 2 |

On-time ratio = `995 / 1000 = 99.5%`. The five off-deadline cases still require triage: three late events affect timely investigation; two missing events may be an **audit gap**. If policy mandates **zero lost commit events**, two missing events are critical despite a high headline percentage.

### 6.3. Inspect Discrepancies, Not Only Ratios

- Event exists with **no matching commit**: forged event, prematurely emitted event, duplicate, or test data.
- Commit exists with **no matching event**: missing coverage, outbox/collector bug, migration bypass.
- One commit has **multiple committed events**: redelivery or duplicates skewing statistics.
- Event matches ID yet has **wrong tenant, actor, policy, or state**.
- Event exists at producer/outbox yet is absent from audit store past deadline.
- Event exists in hot storage yet vanishes during archive/restore.

**An aggregate metric never replaces per-object discrepancy investigation.**

## 7. Transactional Outbox for Atomicity Between Commit and Audit Intent

An anti-pattern:

```typescript
await database.changeGrant(command);
await auditClient.send({ event: "iam.role_grant.committed" });
```

If DB commits yet `auditClient.send` times out, a sensitive action happened without durable audit pipeline evidence. Swapping the two lines risks recording "committed" while DB rolls back.

### 7.1. Transactional Outbox

Write the business change and the **audit intent/event to emit** inside the same local transaction. After commit, a publisher delivers to the audit pipeline with retries, deduplicating consumers, and backlog monitoring. This pattern **does not magically create atomic transactions across external systems**, yet closes a vital gap at the source.

```sql
-- PostgreSQL-style pseudocode:
-- Principal, scope, approval, and command are verified prior to transaction.
BEGIN;

WITH changed AS (
  UPDATE access_grants
  SET role_name = :approved_new_role,
      version = version + 1
  WHERE id = :grant_id
    AND tenant_id = :verified_tenant_id
    AND version = :expected_version
  RETURNING id, tenant_id, version
)
INSERT INTO audit_outbox (
  event_id, event_type, actor_ref, resource_ref,
  tenant_ref, resource_version, outcome, command_id
)
SELECT
  :event_id, 'iam.role_grant.committed', :verified_actor_ref,
  id, tenant_id, version, 'COMMITTED', :scoped_command_id
FROM changed;

-- Must verify updated row count and matching outbox event.
-- If not exact count of one: ROLLBACK and report conflict/deny.
COMMIT;
```

**This is illustrative SQL**, not a copy-paste migration: real code needs DB permissions, unique constraints on event/command, exception handling, transaction isolation, approval verification, and race protection. The sample demonstrates that **committed events are inserted only when the update matches a row**; real code must roll back if exact row counts mismatch.

### 7.2. What Needs Testing

| Scenario | Invariant |
|---|---|
| `UPDATE` matches no resource/version | Neither commit nor false committed event |
| Outbox `INSERT` fails | Entire sensitive transaction rolls back per policy |
| Process crashes after commit before publish | Outbox persists, redelivery path works |
| Publisher sends successfully yet loses ack | Consumer deduplicates, event not double-counted |
| Broker out of capacity | Outbox backlog rises, alerts and bounding policies trigger |
| Consumer receives bad schema | Safe quarantine/failure signal, never silently drop evidence |
| DB restored from backup | Reconcile outbox, commit states, and audit store; never lose revocations |

If policy permits **operations to continue while the audit store is temporarily down**, prove that a **durable audit intent record** committed at an authoritative source with a forwarding SLA and backlog alerting. If even that mandatory record cannot be created, the sensitive action must **fail safely**.

## 8. Auditability of Denied Actions and Pre-Commit Failures

Not every event corresponds to a successful DB transaction. Failed logins, cross-tenant probes, attempts to disable auditing, or policy Denies may require recording despite **zero state mutation**.

### 8.1. Evidence Types by Step

| Action | Trigger | Trusted Source | Outcome |
|---|---|---|---|
| Failed login | Verifier concludes unauthenticated | Authentication service | `AUTHENTICATION_FAILED` |
| Authorization Deny | PEP/PDP decides denial | Policy enforcement/decision | `DENIED` |
| Role change success | DB commits new grant | Access-control DB/outbox | `COMMITTED` |
| Role change conflict | Version check fails | Domain service/DB | `CONFLICT` |
| Export job accepted | Durable job persisted | Job DB/outbox | `ACCEPTED` |
| Export job finished | File verified and published | Trusted publisher/job state | `COMPLETED` |
| API call while audit pipeline fails | Action blocked or durable intent saved | API/transaction boundary | `REJECTED`/`DEFERRED` |

**Critical condition:** Deny events may emit on request ingress, yet require rate and content bounds so logging never becomes a DoS vector or data leak channel. If an attacker sends 1 million invalid requests, retaining unbounded raw details per event could crash the system. Define **mandatory audits, summary/rate-limited diagnostics, and anomaly metrics** based on risk.

### 8.2. Never Log the Wrong Outcome

If a permission change is Denied yet code emits `iam.role_grant.committed` before calling the PDP, the audit trail lies. Similarly, an unavailable PDP must not log `DENIED_BY_POLICY` as if policy evaluated it; distinguish **unable to evaluate** from **denied by policy** per contract.

## 9. Verifying Identity and Evidence Provenance

An event has investigative value only if actor and workload come from trusted sources. Examine at least three layers:

1. **Initiator:** principal from verified session/token/IdP with assurance sufficient for the action.
2. **Executing workload:** service/process with verified identity and event-emission permissions.
3. **Delegation or impersonation:** actual actor, on-behalf-of subject, grant/scope, duration, and rationale properly linked.

### 9.1. Distinguishing Self-Asserted Headers from Verified Identities

```text
Untrusted merely from appearing in payload:
  X-User-Id: admin
  X-Tenant-Id: tenant-beta
  producer: access-control-service
  actor: root

More trustworthy when verified:
  - Principal from verifier matching issuer/audience/session.
  - Workload identity via authoritative channel/credential.
  - Resource ownership fetched from authoritative data store.
  - Delegation/approval referencing a currently valid grant.
```

**Trace ID / correlation ID are correlation keys, not authorization proof.** Attackers can send or guess correlation IDs; audits must keep them separate from identity and policy decisions.

### 9.2. Attribution Tests

- Tamper with `X-User-Id` and `X-Tenant-Id` in requests: events never record spoofed actors/tenants.
- Send message claiming `producer=admin-service` from an unprivileged workload: consumer rejects it.
- Test support impersonation: events capture both actor and affected subject without misattributing blame.
- Test delegated jobs: command origin, scope, and executor are linked; raw user tokens are not stored in queues.
- Test wrong-audience/issuer tokens: never emit false "authenticated" or "authorized" events; attempts may log per policy.

## 10. Verifying Causal Chains in Distributed Systems

Differing service clocks, retries, and queues can cause events to arrive out of emission order. Reconstructing chains solely from `occurred_at` can lead to wrong conclusions.

### 10.1. Useful Identifiers

| ID | Meaning | What to Test |
|---|---|---|
| `request_id` | One specific request | Retried requests may get new IDs |
| `correlation_id` | Full workflow | Propagated cleanly across services, never used as auth |
| `command_id` | Scoped/idempotent business intent | Retries link to same command |
| `causation_id` | Command or event that directly spawned the next event | Can reconstruct causal graph |
| `event_id` | One specific event | Consumer deduplicates redelivered events |
| `aggregate_version` | Change sequence of a resource | Older events never overwrite newer state |
| `job_id` | Async process lifecycle | Accepted/started/completed share one job |
| `provider_reference` | External transaction outcome | Reconciles without fabricating outcomes |

### 10.2. Skewed Event Arrival Example

```text
Order v10: user submitted cancellation request.
Order v11: order cancelled, file access revoked.

Old worker retries and emits "order.export.completed" from v9.

Expectations:
  - Never interpret v9 event as current state.
  - Audit still retains trail of worker's actual attempt.
  - Version/causation reveals the old job ran late.
  - If a file was wrongly published, treat as an incident to investigate.
```

**Event ordering is not always global system order.** Ordering may be trustworthy per aggregate or partition, yet across independent services prefer **causality, versions, and commit sources** over assuming an "absolute clock."

### 10.3. Clock Skew and Timestamps

Separate business occurrence time from audit collector receipt time where appropriate. Test with skewed clocks, delayed events, and region failovers. Time synchronization aids investigation yet **never replaces signatures, resource versions, or commit sequences**.

## 11. Verifying Integrity and Tamper Resistance

Audits must often withstand attackers **holding partial admin or application write privileges**. Consequently, service-emitted events cannot be trusted as immutable merely because they live in a separate database.

### 11.1. Protection Layers

| Layer | Measure | Evidence to Verify |
|---|---|---|
| **Append privilege** | Producers may only append, never edit/delete arbitrarily | IAM/RBAC and negative update/delete tests |
| **Separation of duties** | App operators lack unilateral power to delete evidence | Review principals and effective permissions |
| **Transport authenticity** | Verify producer → collector origin/channel | Reject spoofed producers and wrong endpoints |
| **Integrity checks** | Hash chains, signatures, Merkle proofs, or periodic checks | Attempt to edit, delete, insert, or reorder events |
| **Protected storage** | Retention lock / WORM / immutable backups where fitting | Test policies and lock-breaking/bypass rights |
| **Access audit** | Record who reads, exports, alters retention/permissions | Queryable audit self-protection logs |
| **Independent reconciliation** | Compare commit state with audit | Alert on missing or mismatched events |
| **Incident preservation** | Snapshots/holds and chain of custody per procedure | Verify capture pipeline and evidentiary admissibility |

### 11.2. What Do Hash Chains Detect and Miss?

A simple idea:

```text
H(0) = known_initial_value
H(n) = SHA-256(H(n-1) || canonical_event(n))
```

Modifying an event breaks subsequent hashes. However:

- If an attacker can modify both events and all hashes **without an independent checkpoint**, they can recompute the chain.
- If a producer emits false events initially, hashing does not make them true.
- If an event was never emitted, the hash chain of remaining events remains valid.
- Canonical serialization, partition/sequence numbering, and checkpoint publishing must be designed consistently.

Therefore **tamper-evident differs from tamper-proof**. Stronger verification requires **independent-domain checkpoints/anchors, key protection, separated permissions, and reconciliation with authoritative sources**.

### 11.3. Digital Signatures and Attribution Limits

An event signed with a workload key proves it was signed with that key, **not automatically** that the human named in the payload performed the action. If keys leak, attackers can sign forged events. Never claim absolute *non-repudiation* solely from signatures or logs; assurance depends on key custody, identity, approvals, source integrity, and investigative processes.

## 12. Verifying Read, Search, Export, and Delete Permissions on Audits

Audit evidence itself can hold **personal metadata, organizational relationships, sensitive data, and details about defenses**. An auditable system with overly broad query permissions can become a data-leak channel.

### 12.1. Separation of Privileges

| Role | Privileges to Evaluate | Privileges Not Granted by Default |
|---|---|---|
| Application producer | Append permitted events from workload | Search/delete all events |
| Security analyst | Query events within assigned incident/scope | Alter retention or disable auditing |
| Tenant admin | View tenant's audits within allowed scope | View other tenants' logs |
| Support agent | View minimal metadata to resolve tickets | Export full production logs |
| Storage administrator | Operate audit infrastructure per policy | Unilaterally delete trails without approval/oversight |
| Incident response | Controlled elevated access, logged | Indefinite, unreviewed access |

### 12.2. Required Tests

1. Tenant A user queries or downloads tenant B events → denied **at backend**, not merely hidden in UI.
2. Producer attempts to update/delete emitted events → blocked if append-only contract requires.
3. App admin tries disabling audit collection or shortening retention → requires elevated rights, auditing, and policy approval.
4. Analyst exports bulk events → bounded, checks classification, and leaves access trail.
5. Dashboard/saved-search links → never generate uncontrolled public URLs or long-lived tokens.
6. REST/search APIs do not leak secret/PII fields merely because underlying events store extra attributes.

### 12.3. Never Audit by Dumping Full Payloads

Investigating an export typically needs **who, report type, verified scope, record count/group, decision, outcome, and artifact reference**, not full file copies, access tokens, or confidential contents. Enforce **structured allowlists**, classification policies, and dedicated retention.

## 13. Retention, Archiving, Recovery, and Retrievability

An event present at commit time may be useless months later when an investigation occurs:

- Hot logs purged by default retention differing from audit policy.
- Archives lack indexes, decryption keys were lost, or query permissions fail.
- Backup/restore loses recent events or resurrects processed ones.
- External providers do not support searching by required IDs.
- Legal holds were never applied or were wrongly lifted.
- Schema v1/v2 is unreadable by investigation tools.

### 13.1. Lifecycle Verification Tests

| Moment | Test |
|---|---|
| At ingest | Right schema, producer source, event ID, timestamps, and outcomes |
| Past ingestion deadline | Queryable by key/correlation, zero missing events |
| Post-archive move | Events readable via approved tools with right permissions and integrity |
| Post-restore | Events/sequences/retention/holds remain accurate |
| Upon retention expiry | Deletable/anonymizable per policy without breaking active legal holds |
| Upon decryption key rotation | Data within retention window remains validly decryptable |
| Upon schema changes | Query/investigation tools understand both old and new versions |

Never arbitrarily assume "keep 90 days" for all data. Audits may carry different retention obligations than debug logs; define **allowed retention periods, access rights, deletion duties, and actual backup/vendor limits**.

### 13.2. Investigation Path Availability

A strong auditability requirement also states who may request evidence, query SLAs, how data is authenticated, and procedures when the audit store is down. Queries by **actor, resource, tenant, time window, command/job ID, event type, and outcome** may be needed; test actual indexes and queries rather than merely confirming a table has rows.

## 14. Fail-Safe Behavior When the Audit System Fails

No single "audit down" rule fits every action. Separate:

1. **Mandatory transaction-bound audits:** must guarantee durable evidence or block/defer the operation per policy.
2. **Attempt audits on denial paths:** require traffic/rate bounds resilient against DoS and data loss.
3. **Diagnostic telemetry:** may be sampled/dropped cleanly under overload, never replacing mandatory audits.
4. **External provider evidence:** may enter pending/unknown states with reconciliation workflows.

### 14.1. Audit Pipeline Failure Mode Matrix

| Failure | Wrong Handling | What to Verify |
|---|---|---|
| Audit DB cannot write | Keep granting admin without trails | Fail-safe transaction/outbox or block |
| Collector disconnected | Dump raw requests containing tokens to stdout | Bounded buffer, never relax data policies |
| Broker full | Silently drop events | Backlogs/limits/alerts and action policies |
| Consumer crashes | Events vanish post-delivery | At-least-once/retries and dedupe/sequence per contract |
| Malformed event schema | Auto-rewrite `tenant=null` to wildcard | Safe reject/quarantine and alert |
| Late-arriving event | Bucket into wrong window, misreport missing | Late-arrival handling and reconciliation |
| Signing/checkpoint failure | Skip integrity verification | Alert, quarantine unassured evidence |
| Storage permission drift | Producer can delete logs | Detect and block unintended permissions |
| Archive restore fails | Claim auditability passes because hot store had data | Recovery tests and impact assessment |
| Operator disables stream | Control action goes unrecorded | Audit self-protection across appropriate independent domain |

### 14.2. Audit Gaps Must Trigger Actionable Signals

An alert for `"audit events per second = 0"` helps yet is **insufficient**: off-hours quiet periods may legitimately emit zero events. Combine **commit-to-audit reconciliation**, publisher backlog, collector drop counts, schema rejections, freshness, integrity checks, and meaningful heartbeat events where needed.

## 15. Testing Auditability Through Failure Injection

To verify operational reality, **intentionally inject bounded faults in test environments** using synthetic accounts, tenants, and credentials. Never delete production audits or disrupt live providers without approved procedures.

### 15.1. Fault Injection Matrix

| Layer | Injected Fault | Expectation |
|---|---|---|
| API/PEP | Request lacking permission or step-up | Proper deny, no commit; event per policy |
| PDP | Timeout, 500, malformed decision | No default Permit; audit records exact error class |
| DB | Rollback, deadlock, conflict | No false committed events |
| Outbox | Insert failure, storage full | Sensitive commit rolls back/blocks per policy |
| Broker | Unavailable, duplicate, reordered delivery | Durable intent preserved; dedupe/causality intact |
| Collector | Drops/backpressure and restarts | Gaps detected, no secrets leaked |
| Worker | Crash after side effect before ack | Reconcile outcome, no double effect |
| Cache | Stale Permit after revocation | Evidence shows valid decision per freshness policy, no wrong grant |
| Clock | Clock skew across services | Never misorder causality solely from timestamps |
| IAM | Spoofed producer or unexpected delete rights | Reject/alert; no unauthorized audit edits/deletes |
| Object store | Archive loses rights or wrong decryption key | Failed recovery test raises alert |
| Region failover | Replica lacks recent revocations/audits | Security floor preserved and reconciled |

### 15.2. Testing Rules

- Inspect **DB commits, permission states, external effects**, not just HTTP status.
- Verify events both emit and reach the sink **within deadlines** with accurate fields.
- Test both **success and failure**, avoiding systems "secure" only because all requests are blocked.
- Test cross-tenant data and direct queries against audit APIs.
- Post-fault, verify **self-recovery, retries, deduplication, alerts, and zero lost trails**.
- Never use real tokens/PII as test data; use synthetic markers and scan sinks.

## 16. Automated Testing: Audit Assertions in Test Suites

### 16.1. TypeScript Pseudocode: Verifying Deny and No Side Effects

```typescript
// Pseudocode: fixtures and clients belong to the test harness.
describe("auditability of IAM role changes", () => {
  it("records a committed role grant once", async () => {
    const actor = await fixture.verifiedAdminForTenant("alpha");
    const target = await fixture.userInTenant("alpha");
    const before = await fixture.roleVersion(target.id);

    const command = await api.as(actor).grantRole({
      targetUserId: target.id,
      role: "billing-reader",
      idempotencyKey: "cmd-valid-17"
    });
    expect(command.status).toBe(200);

    const state = await fixture.roleState(target.id);
    expect(state.version).toBe(before + 1);

    const audit = await fixture.findAuditByCommand("cmd-valid-17");
    expect(audit.filter((e) =>
      e.event_type === "iam.role_grant.committed"
    )).toHaveLength(1);
    expect(audit[0].actor.subject_ref).toBe(actor.subjectRef);
    expect(audit[0].resource.tenant_ref).toBe("alpha");
    expect(audit[0].outcome).toBe("COMMITTED");
  });

  it("does not commit cross-tenant changes", async () => {
    const actor = await fixture.verifiedAdminForTenant("alpha");
    const target = await fixture.userInTenant("beta");
    const before = await fixture.roleState(target.id);

    const response = await api.as(actor).grantRole({
      targetUserId: target.id,
      role: "admin",
      idempotencyKey: "cmd-denied-22"
    });
    expect([403, 404]).toContain(response.status);
    expect(await fixture.roleState(target.id)).toEqual(before);
    expect(
      await fixture.countCommittedGrantEvents("cmd-denied-22")
    ).toBe(0);
    // If policy requires denied-attempt audit:
    // assert an authenticated denial event exists with correct scope.
  });
});
```

This is **illustrative pseudocode, not standalone runnable code**. Also verify input validation, policies, transactions, races, actual audit sinks, and eventual delivery bounds. Querying audits immediately post-commit may miss async events; tests must wait within a **bounded deadline** rather than using arbitrary sleeps or treating missing evidence as success.

### 16.2. Bounded Asynchronous Assertions

```typescript
// Hypothetical test API: waits for a matching event within a bounded timeout
// and errors if unmet.
async function expectAuditEventually(
  auditReader: AuditReader,
  commandId: string,
  predicate: (event: AuditEvent) => boolean
): Promise<void> {
  const events = await auditReader.waitForCommand({
    commandId,
    deadlineMs: 5000
  });
  const matches = events.filter(predicate);
  if (matches.length !== 1) {
    throw new Error("Missing or duplicate matching audit evidence");
  }
}
```

An audit store may hold multiple attempts or duplicate deliveries; **counting 1** here applies only when the contract defines exactly one **semantic committed event** after deduplication. If systems intentionally retain multiple delivery records, reconcile on event identity and meaning rather than deleting valid records to simplify tests.

### 16.3. Property-Based Testing Instead of Static Snapshots

```text
PROPERTY A:
  For every sensitive mutation committed within test scope:
  valid audit evidence exists for that mutation within deadline.

PROPERTY B:
  For every request denied prior to commit:
  no matching event with outcome=COMMITTED exists and no state change occurred.

PROPERTY C:
  For every event with outcome=COMMITTED:
  an authoritative source explains the commit or an incident requires investigation.

PROPERTY D:
  For every tenant B resource:
  a tenant A analyst cannot query B's private events.

PROPERTY E:
  For every retry/redelivery of the same business command:
  audits do not misrepresent actual business effect counts.
```

Property testing requires clear **scope and assumptions**. One fixture cannot prove an entire system; generate cases across principals/roles/resources/states/tenants and complement unit checks with integration tests.

## 17. SQL Reconciliation Between State and Evidence

If the business maintains a **`grant_changes`** table with transaction IDs and the audit store is queryable, reconciliation can be structured as:

```sql
-- Conceptual example: hypothetical table names and schemas;
-- adapt to actual audit infrastructure.
SELECT
  g.command_id,
  g.tenant_id,
  g.actor_ref,
  g.committed_at
FROM grant_changes AS g
LEFT JOIN audit_events AS a
  ON a.command_id = g.command_id
 AND a.event_type = 'iam.role_grant.committed'
 AND a.outcome = 'COMMITTED'
WHERE g.committed_at < :reconciliation_cutoff
  AND a.event_id IS NULL;
```

This query finds commits past the cutoff **missing matching events**, yet **does not catch wrong fields, duplicates, forged events, or tampering across both sources**. Full reconciliation requires:

1. Matching actor, tenant, resource, version, and outcome against authoritative sources.
2. Detecting duplicate semantic events for the same command/commit.
3. Detecting audit events lacking corresponding commits.
4. Handling late-arriving events, updating gap state without spamming duplicate alerts.
5. Reconciling externally when source and audit share a potentially compromisable DB.

**Never grant reconciliation tools direct edit/delete rights over evidence**; they should raise alerts and open incidents while data corrections follow separate controlled processes.

## 18. Verifying Privacy and Data Minimization in Audits

Auditability degrades if too many people can read sensitive data inside evidence. Storing full `Authorization` headers in audits "for better debugging" creates token leaks.

| Data | Usually Needed? | Verification Direction |
|---|---|---|
| Event type, action, outcome | Yes per contract | Valid enums, accurate triggers |
| Verified actor/workload | Needed for scoped accountability | Ignore self-asserted fields, enforce query permissions |
| Tenant/resource references | Usually needed for sensitive actions | No cross-tenant leaks, proper retention |
| Policy version/decision | Useful for authorization reviews | Do not expose privileged engine internals |
| Command/causation/correlation IDs | Useful to stitch workflows | Never use IDs as secrets or authorization |
| Raw access/refresh tokens | **No** | Test synthetic markers across all sinks |
| Passwords, OTPs, private keys | **No** | Neither emitted by producers nor accepted by collectors |
| Customer data contents | Only when strictly required with special controls | Data minimization, encryption/authz/retention |
| Hashed personal identifiers | Still potentially linkable data | Assess guessing and linkage risks |

**Hashing does not automatically anonymize data.** Static hashes of emails or phone numbers can still be guessed or correlated over time. Consider internal opaque references, keyed pseudonymization, purpose bounds, and read-access restrictions where needed.

### 18.1. Negative Tests for Data Leakage

Plant synthetic markers in headers, queries, bodies, exceptions, URLs, messages, and nested fields. Run requests → services → queues → audit producers → collectors → storage → alerts/dashboards. Verify:

- No token/password markers appear in out-of-scope events or logs.
- No email/session IDs appear as metric labels or trace baggage against policy.
- Audit exports/searches expose no cross-tenant details.
- Audits store sufficient **references** to reconstruct incidents without copying raw payloads.

## 19. Verifying Auditability of the Control Plane and Audit Pipeline

Audit systems can be blinded if attackers or privileged operators can:

- Disable ingestion or alter event filters.
- Shorten retention, drop indexes, alter schemas, or disable integrity checks.
- Redirect sinks to broader-access workspaces.
- Alter IAM so producers gain delete/update privileges.
- Enable sampling for mandatory event classes.
- Mute gap/outbox-lag alerts.

### 19.1. Audit Self-Protection

A secure control plane should enforce:

1. **Separation of privileges:** event emitters cannot delete emitted trails.
2. **Configuration protection:** IAM/policy changes undergo proper review, versioning, and approval.
3. **Audit-control change trails:** evidence stored outside the domain controllable by the actor changing the control.
4. **Config drift detection:** check retention, sink endpoints, audit filters, and permissions.
5. **Incident runbooks:** preserve evidence when ingestion halts or keys leak.
6. **Restore verification:** re-verify completeness and integrity after recovery.

**No single system can guarantee never losing its own trails if full administrative control is compromised.** Design appropriately independent trust domains, reduce admin privileges, and store checkpoints/backups matching the threat model.

## 20. Case Study: Verifying Auditability for Multi-Tenant Data Exports

**Context:** A records-management SaaS serves tenants A and B. A tenant A user holds permission to export A's records. Exports run asynchronously with an extra approval step for sensitive data. Temp files sit in object storage and download only via an authorized API.

The development team claims "every export is audited" because the controller logs `export.requested`. Review reveals:

- The controller logs the event before checking permissions.
- The worker logs neither `completed` nor `failed` events.
- Jobs can re-run after user permissions are revoked.
- Buckets serve files via long-lived signed URLs without meaningful usage logs.
- Support staff can query other tenants' events.
- Audit events travel over a broker without an outbox; crashes drop them.

### 20.1. Invariants and Assertions

| Subject | Invariant | Verification |
|---|---|---|
| Export API | No job created when user lacks permission or step-up | Negative API test + job DB |
| Authorization | Decision accurately reflects principal/tenant/report | Policy tests + event field comparison |
| Job creation | Every committed job has a valid `accepted` event | DB↔outbox↔audit reconciliation |
| Worker | Every job has a clear final outcome upon completion | Job state ↔ audit event |
| Download | Accurately logs link issuance/actual download per policy | Download gateway + object access logs |
| Revocation | Pending jobs follow defined rules post-revocation | Revoke-between-steps test |
| Data isolation | Tenant A cannot view tenant B files or audits | API/storage/query negative tests |
| Integrity | No unauthorized edits/deletes of committed events | IAM tests and integrity checks |
| Privacy | Audits exclude raw files, tokens, or unnecessary PII | Marker scans and schema validation |

### 20.2. Illustrative Event Flow

```mermaid
flowchart TD
    U["User submits export"] --> API["Authn + Authz + Step-up"]
    API --> CH{"Decision / input valid?"}
    CH -->|No| DEN["Deny / audited attempt if required"]
    CH -->|Yes| DB[("Durable Job + Outbox")]
    DB --> PUB["Outbox Publisher"]
    PUB --> AUD[("Protected Audit Store")]
    DB --> Q["Broker"]
    Q --> W["Worker verifies job/lease/scope"]
    W --> ST[("Private Output")]
    W --> END[("Job outcome + audit intent")]
    END --> AUD
    ST --> DL["Authorized Download"]
    DL --> DA["Download access evidence"]
    DA --> AUD
    DB --> REC["Independent Reconciliation"]
    END --> REC
    AUD --> REC
    REC --> ALERT["Gap / Integrity alert + owner"]
```

### 20.3. Matching Events to Outcomes

| Event | When Emitted | Mistake to Avoid |
|---|---|---|
| `export.request.denied` | PEP verifies Deny decision | Logging Deny on PDP timeout as if policy evaluated it |
| `export.job.accepted` | Job durably persisted | Emitting before transaction commit |
| `export.job.started` | Worker acquires valid lease | Treating started = completed |
| `export.job.completed` | Output verified/published per contract | Relying on untrusted worker exit code 0 |
| `export.job.failed` | Grounded failure conclusion | Logging failed while external state remains Unknown |
| `export.link.issued` | Download capability issued | Treating link issued = file downloaded |
| `export.file.downloaded` | Trusted component confirms file access | Inferring solely from user opening download page |

### 20.4. A Critical Failure Scenario

```text
T1  User A has export permission; API creates committed job J.
T2  Admin revokes User A's export permission.
T3  Worker picks up J after T2.
T4  Worker generates file and attempts to publish.

Expectations:
  - Policy defines clearly whether initial grant remains valid or must
    be re-checked against current state.
  - If policy requires reauthorization, do not publish once revoked.
  - Audits accurately reflect accepted, attempted, denied/failed outcomes.
  - Never conflate "authorized at T1" with "authorized forever."
```

**Choosing to continue or halt jobs post-revocation depends on business and risk policy**, yet the system must have approved rules, consistent enforcement, and sufficient evidence to verify them.

## 21. End-to-End Auditability Test Matrix

| Test Case | Scenario | Expected Audit Outcome |
|---|---|---|
| Success grant | Admin grants role in right tenant with approval | Committed event has accurate actor/target/scope/version |
| Unauthorized grant | Low-privilege user attempts admin grant | No commit; denial event per policy |
| Cross-tenant access | User A accesses object B | No data leaked; required evidence, actor/tenant unspoofed |
| Spoof actor header | Client modifies `X-User-Id` | Verified actor unchanged in audit |
| Spoof workload | Rogue producer emits privileged event | Rejected, alerted, or quarantined appropriately |
| Missing policy | PDP has no matching rule | No false Permit/committed event |
| PDP timeout | Indeterminate authorization | Outcome reflects fault, no sensitive execution |
| MFA missing | Lacks step-up for export | No job created; event states accurate reason |
| Transaction rollback | DB update fails after attempt | No false `committed` event |
| Outbox insertion fail | Cannot persist audit intent | Sensitive action rolls back/blocks |
| Crash after commit | App dies before publisher runs | Event still redelivered from outbox |
| Broker duplicate | Event E1 delivered twice | Does not inflate commit count; semantic audit stays accurate |
| Same command new event ID | Retry command with different ID | Reconciles to business idempotency and real commit |
| Out-of-order | Old job version arrives after newer version | Audit preserves context; no invalid outcome state |
| Worker crash | Temp file written yet unpublished | No false completed log; reconciles |
| Invalid output | File fails validation | Failure audited, artifact unpublished |
| External timeout | Provider may have committed yet reply lost | Pending/unknown then reconciled, never guess success |
| Audit store unavailable | Collector rejects events | Durable intent/backlog or fail-safe per policy |
| Audit schema drift | Producer sends invalid fields/enums | Rejected or quarantined with alert, never silently dropped |
| Missing mandatory field | Event omits resource/tenant | Contract test fails, never treated as valid evidence |
| Broken correlation | Queue drops causation ID | Unlinked event flagged relative to command |
| Clock skew | Producer clock offset | Causality ordering preserved; receipt time recorded |
| Tamper modify | Unauthorized principal attempts `UPDATE` on event | Blocked or detected by integrity checks |
| Tamper delete | Unauthorized principal attempts `DELETE` | Blocked or detected via missing sequence/checkpoint |
| Tamper insert | Forged event mimics producer payload | Provenance/identity check rejects or marks untrusted |
| Privileged operator | App operator tries disabling audit | Restricted, independently logged control action |
| Role separation | Producer tries querying all audits | Denied read access where unneeded |
| Tenant isolation | Tenant A queries B's audits | Backend denies, leaks no metadata |
| Access to export | Analyst exports sensitive audits | Authorized and audited export action |
| Secret marker | Request embeds dummy token in body/header/query | No raw marker in disallowed audits/logs/alerts |
| Metric labels | Unbounded user/email/order IDs | No sensitive/high-cardinality identifiers in labels |
| Retention | Events just past / within policy window | Retained/deleted on schedule, legal holds intact |
| Archive restore | Retrieve events from cold storage | Events readable, integrity and permissions intact |
| Crypto/key rotation | Old events need decrypt/verify post-rotation | Queryable without using compromised keys for new signing |
| Region failover | Standby region has diverging state/audits | Detected, reconciled, never falsely assumed complete |
| Reconciliation gap | Commit lacks timely audit | Alert identifies resource/owner and runbook |
| False audit success | Committed event exists without DB commit | Discrepancy flagged for investigation |
| Positive authorized read | In-scope analyst queries by command ID | Evidence retrieved within deadline |

### 21.1. Per-Test PASS Criteria

A test should PASS only if:

1. **Actual business state** matches expectation.
2. Audit events are present **or absent per contract**.
3. Actor/resource/tenant/decision/outcome/version fields match authoritative sources.
4. Events are queryable via expected paths and permissions within deadline.
5. No forged events, data leaks, or unintended side effects occur.
6. If a fault was injected, detection and recovery ran properly.

For example, if the API returns 403 yet the database altered permissions, it **fails**. It also fails if the database is right yet the audit records a client-controlled spoofed actor.

## 22. Operational Measurement and Alerting for Auditability

A robust system knows **when it can no longer prove its action history**.

### 22.1. Recommended Signals

| Signal | Definition / Meaning |
|---|---|
| Audit coverage by control | Sensitive commits having valid events within deadline |
| Audit freshness / ingestion lag | Latency from committed intent to queryable store |
| Outbox backlog | Durable events awaiting delivery |
| Reconciliation mismatch | Commits missing events, events lacking commits, field mismatches |
| Invalid schema count | Events failing contracts or versions |
| Duplicate semantic outcome | Unexpected multiple completed/committed events |
| Integrity verification failures | Checkpoints/signatures/hash chains failing checks |
| Access-control violations | Out-of-scope audit queries, edits, or deletions |
| Storage/retention drift | Retention, legal hold, sink, or policy diverging from design |
| Query/restore readiness | Ability to retrieve and restore evidence when needed |

### 22.2. Choosing Thresholds by Event Obligation

No single timeliness ratio or retention fits all actions. For **admin privilege changes, audit config edits, or sensitive financial transactions**, missing one event warrants higher severity than missing a routine diagnostic event. Define **SLO/alert severities per event catalog and risk**.

### 22.3. Responding to Audit Gaps

- Scope the time window, service, tenant/resource, event type, and authoritative source.
- Distinguish unemitted events, queued outbox entries, schema rejects, late arrivals, wrong fields, and truly lost events.
- Throttle or restrict new actions if mandatory controls no longer meet policy.
- Preserve existing evidence and log investigative actions through trusted channels.
- Reprocess from durable sources safely with **provenance**, clearly tagging backfilled/recovered events.
- Never fabricate events backdated as if emitted originally; distinguish occurrence time from reconstruction time.
- Perform root-cause analysis, fix producer/pipeline, retest, and close the incident with evidence.

## 23. Practical Exercise: Designing a Verification Plan

**Context:** A contract management system provides APIs to grant read access, approve contracts, and export data. Some operations run via queues. Currently, audits are sent directly to a collector and dashboards show recent logs. The security team asks for proof that **no one can grant permissions or export data without leaving proper trails**.

Tasks:

1. Write at least **five security invariants** covering authorization, commit, attribution, tenant isolation, and retention.
2. Build an **event catalog** for accepted requests, Denies, committed grants, committed approvals, and completed exports.
3. Choose independent sources to reconcile real commits against audit events; distinguish duplicates from late arrivals.
4. Design durable recording when the collector/broker fails and specify which actions must block.
5. Describe how to verify the true actor in support impersonation or worker-executed actions.
6. Test faults: PDP timeout, DB rollback, crash post-commit, queue replay, archive restore, and operator attempting log deletion.
7. Test a tenant A analyst searching tenant B audits and a producer trying to access search/delete permissions.
8. Define a **PASS/FAIL rubric** with alerts and runbooks for missing events.

**Hint:** the hard part is not emitting more logs; it is **proving consistency between real state and events**, minimizing producer/storage privileges, protecting the audit path itself, and separating attempt/decision/commit/completion states.

## 24. Review Workflow and Go/No-Go Criteria

### 24.1. Evidence-Driven Workflow

1. **Define:** select action groups and risks, retention/access policies, authoritative sources, and invariants.
2. **Map:** inventory entrypoints and data flows across PEP, DB, outbox, broker, worker, audit store, dashboards.
3. **Contract:** specify event types, triggers, schemas, actor, decision, outcome, IDs, versions, and field provenance.
4. **Exercise:** run positive, negative, mixed-version, retry, fault-injection, tenant-isolation, and permission tests.
5. **Reconcile:** compare commits/events over time, detecting gaps, duplicates, and field mismatches.
6. **Protect:** verify tamper/delete resistance, data minimization, RBAC, retention, archiving, and restore.
7. **Operate:** verify alerts, responder permissions, runbooks, config drift, and remediation plans.
8. **Decide:** record evidence, test bounds, residual risks, owners, and clear Go/No-Go.

### 24.2. Verification Document Sample

```yaml
# Illustrative report sample, not production config.
verification:
  control: "auditability"
  scope:
    - "iam role grant/revoke"
    - "sensitive data export"
  invariants:
    - "every committed privileged change has durable evidence"
    - "event actor and tenant come from verified sources"
    - "unknown authorization never becomes permit"
    - "audit producer cannot delete stored evidence"
  independent_sources:
    - "authoritative IAM state transitions"
    - "durable outbox and job state"
  tests:
    - "positive and negative authorization"
    - "crash after commit before publish"
    - "outbox failure and broker redelivery"
    - "tenant-scoped audit query"
    - "tamper and retention tests"
    - "archive/restore verification"
  measurements:
    - "reconciled audit coverage within deadline"
    - "outbox backlog and schema rejects"
    - "integrity verification status"
  decision: "no-go-if-critical-audit-gap-persists"
  owner: "security-and-platform"
```

### 24.3. When Is It Go?

- Every **critical audit invariant** has tests and concrete evidence sources.
- No sensitive commit lacks mandatory evidence outside approved handling conditions.
- Events match source-of-truth actor, resource, tenant, version, decision, and outcome.
- Mechanisms detect gaps, duplicates, tampering, and unknown states.
- Read/export/update/delete permissions on evidence are separated and verified.
- Retention, archiving, queryability, and recovery are tested.
- Audit pipeline fail-safe behavior aligns with business actions.

### 24.4. When Is It No-Go?

- API/worker can commit privilege escalations or sensitive exports while **failing to persist required durable evidence**.
- Unauthorized producers or operators can edit/delete events undetected or unblocked.
- Events pull actor, tenant, or outcome from client-asserted fields.
- Missing events go undetected because completeness only divides received by emitted.
- Rollbacks/restores drop trails or resurrect revoked permissions uncontrolled.
- Audit search/export exposes cross-tenant data or raw credentials.
- Under failure, the system records `COMMITTED` or `COMPLETED` contradicting real effects.

## 25. Pre-Deployment Auditability Checklist

- [ ] Auditability defined by risk, action, investigative purpose, and authoritative sources.
- [ ] Event catalog specifies triggers, owners, schemas, field provenance, retention, and completeness obligations.
- [ ] All critical entrypoints inventoried: old/new APIs, workers, batch, control plane, support, scripts.
- [ ] Security invariants written as concrete assertions with positive and negative tests.
- [ ] Attempt, decision, Deny, Indeterminate, Accepted, Committed, and Completed are distinguished.
- [ ] Actor, executor, delegation, tenant, action, and resource come from verified sources, not self-asserted headers.
- [ ] Correlation, causation, event, command, and aggregate version IDs suffice to reconstruct workflows.
- [ ] Global ordering does not rely solely on timestamps.
- [ ] Sensitive commits and durable audit intents use atomic/fail-safe mechanisms per policy.
- [ ] Transaction rollbacks tested and emit no false "committed" events.
- [ ] Outbox/publisher/consumer handle crashes, retries, duplicates, schema rejects, and alerted backlogs.
- [ ] Reconciliation compares independent commit states against audits; detects missing/wrong/forged events.
- [ ] Mandatory Deny/attempt events defined alongside DoS-mitigation strategies.
- [ ] Trace sampling/metrics never replace mandatory audit trails.
- [ ] Events minimize stored data; no raw tokens, cookies, OTPs, private keys, or unneeded sensitive payloads.
- [ ] Producers hold emit rights only for valid event types; lack arbitrary read/update/delete over all audits.
- [ ] Tested tampering, deletion, insertion, reordering; limits of hash chains, signatures, and immutable storage understood.
- [ ] Queries, dashboards, and exports enforce server-side tenant/role/permission checks and separate audit trails where needed.
- [ ] Retention/TTL/legal hold/backup/archive/restore verified with test data and schema versions.
- [ ] Tested pipeline outage, PDP/IdP outage, DB conflicts, worker crashes, network timeouts, and failovers.
- [ ] External/pending outcomes reconciled; success never guessed from HTTP 200/202 or worker exit codes.
- [ ] Security metrics track audit gaps, ingestion lag, outbox backlog, invalid schemas, integrity failures, and access violations.
- [ ] Runbooks cover missing events, responder permissions, evidence preservation, and transparent backfilling rules.
- [ ] Rollouts/mixed-versions/rollbacks preserve the same security floor without resurrecting revoked roles/sessions/keys.
- [ ] Owners, Go/No-Go criteria, evidence reports, and test bounds exist; Step 6 can conduct deeper specialist reviews.

## Key Takeaways

**Verifying auditability means proving the system can explain security actions with sufficient, accurate, and protected evidence**, not counting log lines. Verification requires reconciling **authoritative commits against events**, checking actor and permission provenance at trust boundaries, separating attempt/decision/commit/completion, protecting evidence from tampering and leaks, and testing faults, retries, recovery, and query permissions. A secure architecture not only **rejects unauthorized actions**, it also **detects when auditability degrades**, preserves grounded trails, and enables authorized investigations without opening another attack surface.
