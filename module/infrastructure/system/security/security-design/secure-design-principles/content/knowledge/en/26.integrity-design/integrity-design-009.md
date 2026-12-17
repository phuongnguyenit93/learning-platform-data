# Audit Trail for Critical Changes

## 1. Why is an audit trail part of Integrity design?

In systems handling sensitive data, money, administrative rights, or critical business decisions, a current database row answers only **"what is the state right now?"**. During a dispute or incident, the organization must also answer:

- **Which person or workload executed the operation**, under what identity and permissions?
- **What action was requested**, on which resource/tenant, and for what purpose?
- **What actually changed**, from which version to which version?
- **When** was the request received, committed, executed in external systems, and recorded?
- **Who approved it**, under which policy/approval, and did it satisfy separation of duties?
- **Can the record be deleted, altered, forged, or re-inserted** after the event?
- When a record is missing, does that mean **no action occurred** or that **the audit path failed or was bypassed**?

An **audit trail** is an evidentiary chain of critical events across the lifecycle of an asset, permission, or transaction. With an **integrity**-focused design, the audit trail must support **traceability, detection of unauthorized edits, reconciliation, and investigation**, while protecting the **integrity, provenance, ordering, and completeness** of the audit data itself.

For example: an API returns 200 for **raising the daily refund limit** from 1 million to 100 million VND. If the only log line says `"admin updated settings"` without knowing the actor, affected subject, changed field, before/after versions, approval, or transaction ID, distinguishing a valid change from **privilege escalation** becomes very difficult. If that same admin can delete logs, the record becomes even less trustworthy.

Conversely, a sound audit trail doesn't just record event names: it links **request → authorization → commit → downstream execution → outcome** using IDs and evidence generated at **proper trust boundaries**, with ways to detect **missing, out-of-order, forged, or tampered events**.

The lesson **"Audit Trail for Critical Changes"** belongs to the **Integrity design** chapter, module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Its content applies **least privilege**, **secure defaults**, **defense in depth**, and **fail-secure error handling**; practicing **trust boundary** identification, **attack surface** reduction, and architectural evaluation before deployment.

After this lesson, you can:

1. Identify actions requiring auditing by **impact severity and business invariants**, avoiding indiscriminate logging of every request.
2. Design audit schemas distinguishing **actor, effective identity, action, resource, tenant, before/after, decision, transaction, and outcome**.
3. Distinguish audit trails from **debug logs, access logs, event sourcing, business events, telemetry, and forensic evidence**.
4. Build **trustworthy, bypass-resistant** logging pipelines with proper strategies when transactions/queues/collectors fail.
5. Design **append-only, IAM/SoD, tamper evidence, hash chains, signing/sealing, WORM, retention, and read access** while understanding each mechanism's limits.
6. Verify **completeness, accuracy, non-misleading deduplication, cross-service correlation, gap detection, and side-effect reconciliation**.
7. Practice threat modeling, positive/negative testing, monitoring plans, and ADRs for audit trails.

> **Principle:** "Having logs" does not mean "having a trustworthy audit trail"; "audit written" does not mean "action committed." Every conclusion must be backed by **event semantics, write point, and authoritative evidence sources**.

## 2. Distinguishing audit trails, operational logs, event sourcing, and evidence

Mechanisms may share a pipeline, yet their **questions and guarantees** differ:

| Component | Primary purpose | Example | Must not be assumed |
| --- | --- | --- | --- |
| **Application/debug log** | Troubleshooting, performance | HTTP status, stack trace | Complete business changes or tamper resistance |
| **Access log** | Recording access/traffic | Principal, route, source, response | That the request committed or altered exact data |
| **Authorization decision log** | Recording Permit/Deny and policy | U permitted for `orders.update` | That the side effect definitely happened |
| **Audit trail** | Evidentiary chain of critical changes/authority/outcomes | Role grant v7→v8 approved by whom | Automatic cryptographic proof if storage stays editable |
| **Business/domain event** | Distributing events to other systems | `order.paid`, `refund.approved` | That every event is immutable or carries full provenance |
| **Event sourcing** | Using events as source to rebuild state | Events of an aggregate | Security completeness or independent event-store auditing |
| **Transaction journal/ledger** | Tracking entries/transitions per invariants | Debit/Credit entries | Built-in separation of duties or admin protection |
| **Forensic evidence** | Preserving docs/logs/snapshots for investigation | Disk images, evidence chain | That ordinary logs meet equivalent evidentiary standards |

An event sourcing store **can support auditing**, yet if owning code allows rewriting the event stream or omits actor/approval/tenant, it falls short. An audit log stating only "request started" does not prove "transaction committed"; a log stating only "database updated" does not explain who held authority for the update.

### Defining three states of a change

~~~text
Intent / Attempt:
  Actor requests policy edit or refund.

Authorized / Validated:
  System checks permissions and invariants; decides Permit/Deny.

Committed / Executed:
  State actually commits or provider actually accepts/completes the operation.
~~~

Other states may exist such as **rejected, rolled_back, queued, executing, partially_completed, unknown_outcome, reconciled**. Record **meaningful milestones** rather than writing a single "success" before side effects happen.

### Do not turn debug logs into audits by renaming them

Debug log example:

~~~text
INFO 2026-12-03 update request /admin/limits succeeded
~~~

More verifiable audit record example:

~~~json
{
  "event_type": "finance.refund_limit.changed",
  "event_schema_version": 2,
  "event_id": "evt-8cc2",
  "actor_ref": "user-17",
  "effective_principal_ref": "user-17",
  "resource_ref": "refund-policy-tenant-a",
  "tenant_ref": "tenant-a",
  "action": "refund_limits.update",
  "changed_fields": ["daily_limit"],
  "before_version": 41,
  "after_version": 42,
  "before": {"daily_limit": 1000000},
  "after": {"daily_limit": 100000000},
  "authorization_decision_ref": "decision-932",
  "approval_ref": "approval-223",
  "transaction_ref": "tx-811",
  "outcome": "committed",
  "recorded_at": "2026-12-03T09:15:08Z"
}
~~~

Values are **synthetic for learning**, not a mandatory format or proof of signing. The **before/after** section should store **only fields genuinely needed as proof**, with sensitive-data protection; never dump whole objects, tokens, passwords, private keys, or excess PII into audits.

## 3. Selecting critical changes: classifying by asset and consequence

Not every page view or trivial UI toggle needs long-lived durable audit records. Conversely, **changes affecting privileges, money, sensitive data, integrity, or recoverability** typically need clear evidence.

| Asset category | Example actions | Why audit? |
| --- | --- | --- |
| **Identity & access** | Create/lock user, assign role, add passkey, issue API key, edit policy | Can open unauthorized access paths |
| **Authorization control plane** | Edit RBAC/ABAC/ReBAC policies, tenant mappings, trusted issuers | Alters how the system decides Permit |
| **Business data** | Change order owner, order status, payout bank account | Impacts transactions and accountability |
| **Payments/approvals** | Refund request, approve, execute, edit thresholds | Money, SoD, fraud, and reconciliation obligations |
| **Sensitive data** | Export PII, share reports, alter retention/deletion, grant access | Expands who/where data can be read |
| **Secrets/KMS** | Change key grants, rotate/disable/destroy keys, enable decrypt | Changes asset protection/read rights |
| **Backup/recovery** | Delete snapshots, alter vault locks, restore production | Can destroy recovery or resurrect stale permissions/data |
| **Deployment/CI** | Deploy release, edit env variables, change pipeline IAM | Can alter production code/PEPs |
| **Security operations** | Enable break-glass, disable alerts, delete audit, reroute logs | Can conceal activity or weaken defenses |
| **Multi-tenant relations** | Move resources across tenants, cross-org sharing | BOLA/IDOR and data-leak risks |

### Distinguishing action criticality

Editing a **`shipping_note`** may need basic auditing (actor, resource, timestamp, version), whereas **changing a bank account or granting GlobalAdmin** requires **approvals, evidence provenance, MFA/SoD obligations, and near-real-time monitoring**.

Determine requirements based on:

1. **Asset sensitivity.**
2. **Permissions modified and number of affected subjects.**
3. **Reversibility and out-of-transaction side effects.**
4. **Internal dispute, contractual, or applicable regulatory evidentiary needs.**
5. **Risk of attackers modifying or deleting evidence.**
6. **Collection overhead, personal data impact, and appropriate retention periods.**

Never impose a universal retention period or "compliance standard" across all industries. Organizations must specify **mandatory minimum events, write latency, retention, read access, and evidence verification levels** per business and threat model.

## 4. Threat model: how are audit trails attacked?

Assume a legitimate actor's session can be hijacked, a service account with write rights can leak, or an administrator might alter observability settings. Under such assumptions, the audit trail **must not rely solely on the goodwill of the application**.

| Threat | Manifestation | Controls to consider |
| --- | --- | --- |
| **Omission** | Protected action occurs with no event recorded | PEP/domain guards, transactions/outbox, reconciliation |
| **Tampering** | Operator alters historical events before investigation | Append-only/IAM isolation, hashes/signatures/anchors, separate auditing |
| **Deletion** | Segment deletion, faulty log rotation, shortened retention | WORM/retention locks, independent copies, gap detection |
| **Fabrication** | Forging "approved by CFO" without real approval | Authenticated producers, trusted approval refs, provenance checks |
| **Replay/duplication** | Re-injecting old messages inflating recorded change counts | Event IDs, idempotency, versions, dedup semantics |
| **Reordering** | Rearranging order to alter event interpretation | Per-resource sequences, commit positions, monotonic versions |
| **Clock manipulation** | Changing host time to legitimize actions | Trusted time sources, sequences, collector receive times, skew alerts |
| **Scope confusion** | Using untrusted headers for subject/tenant | Identity/resource lookups, tenant bindings, actor chains |
| **Log injection** | Injecting newlines/JSON turning a field into a forged event | Structured schemas, encoding, validation, parser boundaries |
| **Sensitive-data leakage** | Audit holds tokens, secrets, emails, PII payloads | Field allowlists, source-side redaction, storage access controls |
| **Denial of audit service** | Flooding fills collector queues/storage | Rate/quotas, backpressure, reserved capacity, fail-secure policies |
| **Control-plane takeover** | Disabling audit or swapping signing keys via admin role | SoD, out-of-band alerts, independent trust/monitoring |
| **Partial side effects** | API logs "committed" while DB rolls back | Transactional evidence, outcome semantics, reconciliation |
| **Cross-region/account outage** | Single failure wipes both data and evidence | Separate failure domains, backup/DR, restore drills |

**Threat models must include actors privileged to edit the audit policy itself.** If the same principal can edit transactions, delete audit logs, and swap keys/alerts, a hash appended to a file managed by that same principal fails to provide independent proof.

### Three properties not to conflate

- **Integrity:** records cannot be altered outside authority without detection/control per model.
- **Authenticity/provenance:** which producer/authority emitted the record and how it was verified.
- **Completeness:** were all actions requiring auditing captured, even if a producer failed to emit?

Hash chains or signatures help detect **alteration of recorded event content**, yet **cannot self-prove a required event was never omitted**. Proving completeness requires mandatory emission at side-effect points, reconciliation, sequence/gap monitoring, and independent source checks.

## 5. Data flows and trust boundaries of audit trails

~~~mermaid
flowchart LR
    U[Human / API Caller] -->|B1 request| API[Business API / PEP]
    W[Worker / Scheduled Job] -->|B2 operation| API
    API -->|B3 guarded change| DB[(Business DB)]
    DB -->|B4 transaction/outbox| OUT[(Durable Outbox)]
    API -.->|B5 authz decision event| POLICY[Policy / Decision Record]
    OUT -->|B6 event delivery| COL[Audit Collector]
    POLICY -->|B7 decision evidence| COL
    COL -->|B8 validate/enrich| STORE[(Protected Audit Store)]
    COL -->|B9 checkpoint/digest| ANCHOR[(Independent Integrity Anchor)]
    STORE -->|B10 restricted query| REVIEW[Auditor / Investigator]
    STORE -->|B11 alert signals| MON[Security Monitoring]
    STORE -->|B12 protected copy| BACK[(Independent Recovery Copy)]
    OPS[Admin / CI] -->|B13 config changes| CTRL[Audit Control Plane]
    CTRL -->|B14 audited control actions| COL
~~~

This is a **reference architecture**, not claiming every event originates in the DB; read/export actions, KMS keys, vendors, and control-plane events need dedicated producers and authoritative evidence. B1–B14 mark **boundaries where trust, principal, or data changes**.

### Division of responsibilities

| Component | Responsibility | Never blindly trust |
| --- | --- | --- |
| Caller | Sends intent/request | Self-asserted actor ID/role/tenant in body/headers |
| Business PEP | Authenticates actor, authorizes action/resource, blocks side effects | Client `"is_admin=true"` or stale Permit for another scope |
| Transaction/data store | Confirms committed version/state | HTTP 200 could return early or timeout leaving commit unclear |
| Outbox/CDC | Delivers commit evidence to pipeline | Exactly-once delivery or self-validating integrity |
| Collector | Verifies producer, schema, format, quotas, persists to store | Producer arbitrarily setting "approved" or timestamp as absolute truth |
| Audit store | Persists durably, enforces permissions, serves queries | Whether storage admin can still delete? Verify in practice |
| Integrity anchor | Stores independent digests/commitments | Receiving incomplete data still fails to prove completeness |
| Security/auditor | Queries, reconciles, detects anomalies | Read access does not grant editing or exporting everything |

### Special boundary: changes via administrative tools

**Disabling logging, changing destinations, rotating audit signing keys, altering retention, creating admin accounts, or deleting evidence** require separate auditing via an **independent path or append-only control plane**. Emitting "audit disabled" solely through the pipeline just turned off risks **losing the most critical record of all**.

## 6. Designing audit schemas: who, did what, to what, why, and with what outcome?

A solid audit event is **stable, versioned, and reconcilable**. Distinguish metadata **verified by the system** from claims supplied by **the caller**.

### Field groups

| Group | Suggested fields | Usage |
| --- | --- | --- |
| Event identity | `event_id`, `schema_version`, `event_type` | Deduplication, strict schema parsing, version upgrades |
| Producer provenance | `service/workload identity`, `issuer`, `environment` | Know which producer may emit which event types |
| Real subject | `actor_ref`, `authenticated_principal_ref` | Human/service identity initiating action |
| Delegation | `on_behalf_of`, `delegated_actor`, `session_ref` | Distinguish impersonation/delegation |
| Asset | `resource_type`, `resource_ref`, `tenant_ref` | Bind exact object and security boundary |
| Action | `action`, `changed_fields`, `purpose_ref` | Business consequence rather than raw arbitrary URLs |
| Authority/approval | `decision_ref`, `policy_version`, `approval_ref` | Evidence of authority and SoD |
| Before/after | `before_version`, `after_version`, `minimal_before/after` | Proves real change and modified fields |
| Transaction | `transaction_ref`, `aggregate_sequence`, `commit_position` | Correlation, ordering, commit verification |
| Execution chain | `request_id`, `trace_id`, `job_id`, `causation_id` | Links API → queue → worker → provider |
| Timestamps | `occurred_at`, `committed_at`, `ingested_at` | Separates occurrence, commit, and ingestion times |
| Outcome | `attempted`, `denied`, `committed`, `failed`, `unknown` | Prevents misrecording outcomes |
| Integrity | `record_digest`, `previous_digest`, `signature_ref` | Verifies content and order within scope |
| Audit security | `classification`, `retention_policy_ref` | Bounds read rights and prevents indefinite retention |

Not every event carries every field. A failed login lacks a resource version; a DB commit lacks an external provider receipt; a policy change carries before/after rule IDs. **Event contracts must define required fields per `event_type`**, rejecting "success" records missing actor or resource merely because JSON parsed cleanly.

### Illustrative record with actor and authority provenance

~~~json
{
  "schema": "com.example.security.audit.v2",
  "event_id": "evt-8c92",
  "event_type": "identity.entitlement.granted",
  "producer": {
    "workload_ref": "identity-governance",
    "environment": "production"
  },
  "actor": {
    "authenticated_subject_ref": "user-17",
    "effective_principal_ref": "user-17",
    "acting_on_behalf_of_ref": null
  },
  "target": {
    "resource_type": "tenant-entitlement",
    "resource_ref": "grant-721",
    "tenant_ref": "tenant-a"
  },
  "action": "accounts.role.grant",
  "purpose_ref": "access-request-229",
  "approval_ref": "approval-521",
  "policy_version": "iam-policy-41",
  "change": {
    "before_version": 0,
    "after_version": 1,
    "fields": {
      "role_key": "PrivacyReviewer",
      "scope_ref": "dataset-orders-a",
      "expires_at": "2026-12-03T16:00:00Z"
    }
  },
  "transaction_ref": "tx-733",
  "outcome": "committed",
  "occurred_at": "2026-12-03T09:32:00Z"
}
~~~

**This is neither a token, signature, nor cryptographic assertion.** Role, approval, and source fields must be **read from authoritative stores**; actor fields must come from **verified request/workload contexts**, never caller-supplied values. A clean JSON object can still be forged if any producer may publish `"entitlement.granted"`.

### Event IDs and idempotency

Event IDs must come from trusted sources and stay **stable across retries of the same event**. Minting a new ID per resend causes audit stores to double-count one change. Conversely, never collapse two genuinely distinct operations solely because they share a `request_id` or business key.

Designs should include:

- **Unique `event_id`** for one logical audit event.
- **Transaction/aggregate version** proving the change occurred.
- **Business action idempotency key**, where applicable, to reconcile retries.
- **Separate attempt ID** when distinguishing repeated denied attempts.

One action can emit **multiple valid audit events**: attempted, authorized, committed, provider-confirmed. Never dedup all of them into one row merely for sharing a correlation ID; **`event_type` and phase** retain separate meanings.

## 7. Actor semantics: requester, executor, and delegation

A service may use strong credentials to mutate the database while the **business accountable party** is the initiating user. Recording only `db_user=orders-service` obscures who requested it; recording only `user_17` from JSON obscures the executing service or impersonation chain.

### Three principals to distinguish

~~~text
Human / Business Requester:
  U17 (user proposing the refund)

Authorization / Approval:
  U42 (approver, distinct from requester if SoD requires)

Executor / Workload Identity:
  refund-worker-prod (service calling the Payment Provider)
~~~

A useful `refund.executed` audit event links:

- **`requester_ref`**: requesting user, verified at the API.
- **`approver_ref`/`approval_ref`**: independent, valid approver/approval record.
- **`executor_workload_ref`**: service/workload holding credentials to call the provider.
- **`transaction_ref`** and approved **resource/tenant/amount/currency**.
- **`provider_reference`** and confirmed outcome, if available.

**Never elevate permissions by injecting user IDs into messages.** Workers must verify job origin and authority while audit records that verification chain. If an attacker injects `actor=admin` into a queue payload, that value is an **untrusted claim**, never an identity source.

### Delegation and impersonation

When Support **acts on behalf of a customer**, capture:

| Field | Meaning |
| --- | --- |
| `actor_ref` | Actual Support staff member acting |
| `represented_subject_ref` | Customer being represented |
| `delegation_ref` | Granted delegation authority by ticket/purpose/expiry |
| `effective_scope` | Tenant/resource/field/action allowed by delegation |
| `initiating_session_ref` | Related session or credential as a safe reference |
| `outcome` | What actually executed within that scope |

Never log "customer X changed own bank account" when Support made the change. Never let an actor supply an arbitrary `on_behalf_of` and record it as verified delegation.

### Machine identities and automation

For crons, CI, or background jobs lacking a direct human requester, record **workload identity, deployment/version, job owner, `run_id`, trigger source, and execution authority**. For example, `nightly-rotation` rotating secrets per policy is valid automation; audit must show owner and rationale rather than a generic `"actor=system"`.

### Personal identifiers inside audits

Stable subject references aid correlation across email/username changes. Yet IDs can still constitute **personal or sensitive data** in context; never assume they are public. Restrict access and retention, avoiding raw phone numbers/emails when unnecessary.

## 8. Separating attempt, authorization, commit, and external outcome

A major mistake is logging **"UPDATED" immediately after policy returns Permit** before the transaction commits. The inverse bug occurs when a transaction commits yet the audit event sent separately over the network is lost, leaving **a state change with no audit record**.

### Illustrative timeline

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Orders API / PEP
    participant POL as PDP
    participant DB as Transactional DB
    participant OUT as Durable Outbox
    participant COL as Audit Collector
    U->>API: PATCH /orders/101/note
    API->>POL: Authorize actor/action/resource
    POL-->>API: Permit or Deny
    alt Deny
        API->>COL: Audit denied attempt (security event)
        API-->>U: Denied without business mutation
    else Permit
        API->>DB: Begin transaction, validate state/version
        API->>DB: Update approved field
        API->>OUT: Insert audit event in same DB transaction
        API->>DB: Commit business change + outbox together
        alt Commit success
            API-->>U: Success with committed version
            OUT->>COL: Deliver event (retry/idempotent)
        else Rollback or conflict
            API-->>U: Error / conflict
        end
    end
~~~

The diagram uses one **DB transaction** for the mutation and outbox; it does not make the business commit atomic with the **external collector**. For **Deny**, audit events about attempts use a separate protected channel because no business transaction commits. On **rollback**, never retain a **committed** event inserted inside the rolled-back transaction; if auditing attempted/failed transactions, emit a distinct **outcome** over a safe channel.

### Event semantics table

| Event | Emission point | Proven | Not proven |
| --- | --- | --- | --- |
| `action.requested` | After receiving request with verified identity | Actor attempted action | Permitted or committed |
| `authorization.denied` | PDP/PEP rejects | Request disallowed by that policy | All bypass paths blocked |
| `authorization.permitted` | Policy evaluation | Conditions held at evaluation time | State stayed unchanged or transaction committed |
| `object.changed` | Post-commit or via same-tx outbox | Data store persisted edit if source trusted | Downstream side effects succeeded |
| `job.queued` | Job record/outbox commit | Work is pending | Worker executed |
| `provider.operation.accepted` | Provider accepted and returned receipt | Step accepted | Final outcome succeeded if async |
| `provider.operation.confirmed` | Verified provider final state | External side effect confirmed by provider | Zero duplicates or side impacts |
| `transaction.reconciled` | Reconciliation workflow finishes | Systems agreed at that moment | No races or new events occurred afterward |

**Audit outcomes must come from authoritative sources.** Never trust caller-supplied `committed=true` to convince collectors a transaction committed. For funds, rely on evidence from business transactions and/or authoritative providers.

## 9. Transactional outbox: avoiding dual-write evidence loss

**Dual-write without a shared transaction** happens when a service updates the DB and then publishes an audit event to a broker:

~~~python
# WRONG: DB commits, yet publishing the audit event can fail.
db.update_refund_limit(tenant_id, new_limit)
db.commit()
broker.publish("audit", {"event_type": "refund_limit.changed"})
~~~

If the broker times out after DB commit, the service may return success while losing the audit event. If **published before DB commit**, the audit claims a change happened even if the DB rolls back.

### Writing business state and outbox in one transaction

~~~sql
-- Illustrative SQL showing atomic DB transaction concept, not a full schema.
BEGIN;

UPDATE refund_policies
SET daily_limit = :new_limit,
    version = version + 1
WHERE tenant_id = :trusted_tenant
  AND policy_id = :policy_id
  AND version = :expected_version;

-- Application must verify UPDATE affected exactly 1 row before INSERT.
INSERT INTO audit_outbox (
    event_id, aggregate_ref, event_type, payload, created_at
) VALUES (
    :trusted_event_id,
    :policy_id,
    'finance.refund_limit.changed',
    :validated_minimal_audit_payload,
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

**Conditions:** row-count/constraint checks, table permissions, policy/version/approval, protected before/after data, and payload built within the **same trusted transaction context**. If the update fails, roll back without inserting a committed event.

### Relays are permitted to resend

~~~text
Business transaction commits
  -> Outbox row committed
  -> Relay polls/CDC
  -> Publishes to collector
  -> Collector validates and durably ingests
  -> Relay marks delivered or retries

Failure cases:
  ACK lost      -> relay resends -> collector dedupes event_id.
  Broker down   -> outbox accumulates -> backlog alert, retry.
  Bad event     -> quarantine / repair with owner, no silent drop.
  Relay restart -> resumes from durable offset.
~~~

Never promise **system-wide exactly-once delivery** solely from using an outbox. Practice yields **at-least-once delivery** with idempotent consumption and verification that each event stored once per **event ID**. A **committed** audit event is valid only when its business transaction actually committed, not when a relay picked up a message.

### Outboxes need protection too

- Workloads may write only **permitted event types** from valid operations; never arbitrarily write `"role granted"`.
- Relays/consumers may read/publish only assigned records without editing historical payloads.
- Outbox tables, offsets, and producer credentials require separate auditing/controls.
- Monitor backlog size, lag, gaps, and poison events; never blindly purge unsent records.
- Tie outbox retention to proof of **durable ingestion** and replay needs, not merely insertion age.

### What if the DB lacks shared transactions?

Use native change streams, database audit hooks, event sourcing, or sagas/workflows with clear **outcomes and reconciliation**. For example, KMS grant modifications do not share a DB transaction with Orders API. Define the **authoritative event source**, correlation IDs, receipt/response semantics, and ways to detect unaudited changes rather than faking cross-system atomicity.

## 10. Out-of-transaction changes: external APIs, queues, and workflows

Audits of financial actions, emails, exports, or cloud permission edits span **multiple systems lacking a shared transaction**:

~~~text
RequestRefund (User)
    -> Authorization + Approval store
    -> RefundCommand committed
    -> Job queued
    -> Worker claims command
    -> Payment Provider receives operation
    -> Provider outcome verified
    -> DB marks Completed / Unknown / ReconciliationRequired
~~~

**Never write a `"refund successful"` record merely because the worker called an HTTP endpoint.** A network timeout leaves unclear whether the provider processed it. Emit explicit phase events:

| Phase | Suggested event | Explanation |
| --- | --- | --- |
| Request accepted | `refund.requested` | Validated input intent exists |
| Approval applied | `refund.approved` | Approver, payload/version, and expiry verified |
| Execution claimed | `refund.execution.claimed` | Worker authorized to process per state machine |
| Provider request sent | `refund.provider.submitted` | Command sent; outcome uncertain |
| Result unknown | `refund.provider.unknown` | Timeout/indeterminate, needs reconciliation |
| Confirmed | `refund.provider.confirmed` | Verified outcome proof from provider |
| Reconciled | `refund.reconciled` | DB/command/provider outcomes reconciled |

### Rules against mixing semantics

- **Attempt** is not **commit**.
- **Queued** is not **executed**.
- **HTTP 200** does not prove final provider settlement if APIs respond accepted/async.
- **Provider receipt** does not self-prove internal policy authorized the action.
- **Retries** must not record "executed a second time" for the same unchanged business operation, yet should capture **actual attempts**.
- **Compensation** is a new action (reversal/remediation) needing its own audit; never delete old error events to tidy history.

### Resource changes outside service boundaries

Cloud IAM, KMS, CI/CD, database DDL, Kubernetes RBAC, vendor admin portals, and object-storage policies can change straight through consoles/CLIs. Auditing only business APIs misses them. Ingest **control-plane/native audit events** or equivalent controls, reconcile **effective state**, and store evidence in an isolated domain.

## 11. Time, ordering, and correlation in distributed systems

Audit trails must explain **event order**, yet **cross-host timestamps do not guarantee total order**. Clocks drift, NTP fails, events arrive late, and workers retry stale jobs. Record distinct timestamp types and ordering sources.

### Each clock answers a different question

| Timestamp | Source | Interpretation |
| --- | --- | --- |
| `occurred_at` | Verified producer | When producer asserts the event occurred |
| `committed_at` / DB commit position | Data store / tx system | When or where the change committed |
| `ingested_at` | Audit collector | When the collector received the event |
| `sealed_at` | Integrity anchoring service | When the event/segment was sealed |
| `provider_confirmed_at` | Authoritative external provider | When provider confirmed external action |
| `effective_at` | Policy/business lifecycle | When permission/change took effect |

**Never treat `ingested_at` as when an action actually ran**: events can queue before collection. **Never treat client-supplied `occurred_at` as trusted time proof.** For time-bound permissions, enforce checks at execution points against threat-model-approved clocks and policy states.

### Sequences beat timestamps for ordering within an asset

~~~text
Order 101:
  version 12 -> status=PAID       (event E1)
  version 13 -> status=REFUNDING  (event E2)
  version 14 -> status=REFUNDED   (event E3)

Collector arrival:
  E2, E1, E3

Do not interpret arrival order as business order.
Check aggregate version / commit position 12,13,14.
~~~

Sequences are clearest **within one aggregate, partition, or transaction log**. Never assume a **global system-wide total order** merely because records carry UUIDs and timestamps. Across multiple DBs, cloud services, and vendors, use **causation/correlation, commit positions, and partial-order relationships** rather than inventing a single strict timeline.

### Correlation fields carry distinct meanings

- **`request_id`:** one API call or specific interaction.
- **`trace_id`/`span_id`:** technical execution path; may be sampled or missing in a service.
- **`causation_id`:** which event/job triggered the next action.
- **`transaction_ref`:** specific business transaction/command.
- **`idempotency_key`:** identifies business operation against duplicate side effects.
- **`event_id`:** unique ID for one logical audit event.
- **`approval_ref`:** verified approval decision.

Never treat **`trace_id`** as sole critical business proof if tracing samples; never replace **`event_id`** with **`request_id`** when one request produces multiple changes; never let Tenant B requests reuse an ID to merge into Tenant A's records.

### Clock drift and timestamp spoofing

Monitor skew between producer timestamps and collector ingestion times alongside event versions/sequences, alerting when drift exceeds policy thresholds. Use synchronized/protected time sources, remembering **accurate NTP does not replace signatures, producer permissions, or commit evidence**.

## 12. Append-only and immutability: controlling who can alter history

Requiring "immutable audits" must be scoped to **adversary capabilities and real control boundaries**. An SQL table with a trigger banning UPDATE can still be altered if a database superuser disables the trigger or drops the tablespace; it is not an independently deletion-proof store.

### Escalating protection levels

| Storage pattern | Benefit | Limitation |
| --- | --- | --- |
| Audit table in same DB, app role INSERT-only | Blocks direct app-logic edit/delete | Broad DB owners/admins can still alter it |
| Separate audit schema/DB role | Reduces runtime rights over history | Shared root/cloud/IAM may share blast radius |
| Append-only sink with separate control plane | Limits UPDATE/DELETE; separate retention and evidence | Privileged/recovery/expiry rights still need review |
| WORM/Object lock/retention policy | Blocks edits/deletes during retention per mode | Depends on lock mode/grants; can preserve wrong data |
| Hash chain/segment sealing | Detects tampering/deletion/re-insertion post-anchor | Fails if root/anchor co-modified or event omitted pre-seal |
| Independent anchor/copy | Stops one actor altering records and commitments | Doesn't prove completeness; may share org root |

**No single feature replaces all other controls.** Against a compromised application, a separate write-only DB credential mitigates major risk; against a cloud-root insider, add separate failure domains and control-plane protection to practical limits.

### Separating permissions by operation

~~~text
AuditProducer:
  write permitted event types through authenticated ingest
  cannot read all history / delete / change retention / rotate seal keys

AuditCollector:
  validate and append; cannot rewrite sealed segments

AuditReviewer:
  read approved filters/fields; cannot append/delete

RetentionCustodian:
  manage lifecycle within policy; cannot silently rewrite history

IntegrityVerifier:
  read events, commitments, anchors; cannot alter them

EmergencyOperator:
  scoped JIT actions under audited incident workflow
~~~

In practice, root, IAM policy editors, or KMS key admins can **indirectly** grant delete or forgery rights. Review **effective permissions and assume-role chains**, not just group names.

### WORM and correcting erroneous events

A mistaken event written to WORM **cannot be "fixed" by altering bytes** under proper lock modes. Instead, **append a correction event** referencing the faulty record, actor, reason, and authority without erasing original history.

Retention locks also make **deleting sensitive data** harder. Design **minimal audit data, pseudonymous identifiers, classifications, and retention windows** upfront; never wait for an incident to discover audits retained raw PII forever.

## 13. Tamper evidence via hash chains: value and limits

A **hash chain** links each record's digest to the previous record. If a record inside the sealed range is modified afterward, verification against a **trusted, unmodifiable anchor** detects the discrepancy.

### Illustrative model

~~~text
H0 = trusted genesis commitment

H1 = H(
  domain_separator ||
  stream_id || sequence=1 ||
  canonicalize(event_1) ||
  H0
)

H2 = H(
  domain_separator ||
  stream_id || sequence=2 ||
  canonicalize(event_2) ||
  H1
)

...

Independent Anchor A_k = Sign_or_store_independently(
  stream_id, last_sequence=k, H_k, sealed_at
)
~~~

Here `H` denotes a **suitable cryptographic hash**, not a simple checksum. **`canonicalize`** must define deterministic representations covering types, encodings, required fields, Unicode normalization, or serialization rules as needed. If verifier and producer serialize JSON differently, digests mismatch despite identical logical records.

### Illustrative linking pseudocode

~~~python
import hashlib
import json

def canonical_event(event):
    # Simple example: production needs an explicitly specified
    # canonicalization standard for schema, numbers, encoding, and version.
    return json.dumps(
        event, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")

def next_hash(stream_id, sequence, event, previous_hash_bytes):
    content = (
        b"audit-chain-v1\x00"
        + stream_id.encode("utf-8")
        + b"\x00"
        + str(sequence).encode("ascii")
        + b"\x00"
        + previous_hash_bytes
        + canonical_event(event)
    )
    return hashlib.sha256(content).digest()
~~~

**Conceptual illustration only**, unsafe for production as-is: bind schemas/versions/canonicalization, uniqueness and ordering, write rights, genesis/anchor management, cryptographic agility, concurrency, crash recovery, and independent verification. The hash above **does not sign** events and **cannot ensure authenticity** if any producer can inject forged data.

### Where hash chains are commonly misunderstood

1. **Recomputing the whole chain:** attackers can recompute all digests if they can also alter the **root/anchor**, requiring independent commitments.
2. **Omitting an event pre-write:** the remaining chain stays valid; requires transactions/sequences/reconciliation.
3. **Trailing truncation:** without an independently known anchor or expected sequence, trailing deletions go unnoticed.
4. **Forging records:** fake events hash cleanly; requires authenticated producers and authorization provenance.
5. **Replaying old segments:** digests match yet data is stale; requires sequence/epoch/anchor freshness.
6. **Parallel writers:** two writers reading the same stale `previous_hash` fork the chain; serialize ordering or use per-partition chains plus reconciliation.
7. **Hashes are not confidential:** digests do not hide PII and never replace encryption/access control.

### Per-stream, per-partition, or global chain?

One global chain creates bottlenecks and depends on a single sequencer. Partition by **tenant, resource class, partition, or time window** and anchor **segment commitments/Merkle roots** separately. Protect partition keys too; if attackers can route events into unmonitored partitions, events can be "hidden" in stray streams.

Document **guaranteed ordering units, gap/fork detection, verification methods, and anchor trust roots**. Never claim total ordering across all events if the architecture delivers only partial order.

## 14. Signing events, checkpoints, and proving provenance

**Digital signatures or MACs** verify records/segments from a specific key/producer, though guarantees depend on **who holds the key, key permissions, and which anchor verifiers trust**.

### Suggested layering

| Layer | Work performed | Not yet guaranteed |
| --- | --- | --- |
| Authenticated ingest (mTLS/workload identity) | Verifies producer sending event to collector | Producer isn't lying in payload |
| Schema validation | Rejects mistyped/incomplete events, log injection | Field semantic accuracy at source |
| Per-event-type authorization | Only valid producers write sensitive event types | Producer code isn't compromised |
| Signature/MAC | Detects tampering and binds to key if managed well | No events missing, action committed |
| Hash chain/segment root | Links records/order within a scope | Anchor wasn't co-altered or stream truncated |
| Independent anchoring/witness | Supplies external checkpoints/expected roots | Self-consistency with business state |
| Reconciliation | Cross-checks events vs DB/IAM/provider state | Catching every uninventoried shadow path |

### Signing keys have lifecycles too

- Record **Key ID/version** so verifiers select the right trust key.
- Restrict **private key** use/rotation/disablement; exclude keys from events, logs, and CI artifacts.
- **Rotation** must preserve verification of older records across retention windows per policy.
- On key compromise, define a **compromise window**, flag trustworthiness of affected signatures, and audit key changes.
- Audit **`rotate-signing-key`**, **`change-trust-store`**, and **`change-anchor-destination`** over protected control-plane paths.
- Premature **key destruction** breaks verification; retain verification material appropriately rather than keeping every signing key active.

### Anchors and independent checks

Each segment may record:

~~~json
{
  "stream_id": "tenant-a-orders",
  "segment_id": "audit-20261203-09",
  "first_sequence": 5000,
  "last_sequence": 5042,
  "root_digest": "example-digest-not-valid",
  "digest_algorithm": "SHA-256",
  "seal_policy_version": "audit-seal-v3",
  "sealed_at": "2026-12-03T10:00:00Z",
  "anchor_ref": "independent-checkpoint-811"
}
~~~

This is an **educational schema**, and `root_digest` is invalid. Verifiers retrieve **independently recorded anchors**, verifying keys/trust sources, sequence coverage, hash continuity, and policy. Storing the anchor inside the **same database an admin can edit** lets attackers alter both.

### Never claim absolute non-repudiation

Service-key signatures prove a record was signed by that key while uncompromised; they **do not prove which specific employee acted** if people share a service account. Attribution requires actor/session, approvals, authenticators, operator logs, and key custody. Legal evidentiary standards must be evaluated with legal/organizational requirements.

## 15. Authorization, classification, and protecting secrets in audit data

Audit trails contain **highly sensitive activity history**: logins, role changes, data reads, PII exports, payout account updates, token minting, secret accesses. Never grant every developer or support engineer blanket audit read access merely because "they're logs."

### Purpose-based data minimization

~~~text
Should record:
  Stable actor reference
  Resource/tenant references
  Action and changed field names
  Before/after versions or safe values
  Approval/policy/transaction refs
  Commit/outcome and timestamps

Avoid recording by default:
  Passwords/passkey private data
  Raw OAuth tokens, API keys, session cookies
  KMS plaintext or encryption keys
  Full credit-card numbers, CVVs, secret recovery codes
  Entire PII/customer document payloads
  Raw request bodies containing unrelated data
~~~

**Before/after** can store non-sensitive values like limits or states. For sensitive fields, store **`changed_fields`, versions, protected digests/references, tokenized values, or separately encrypted evidence**, checking whether hashes of low-entropy domains can be guessed.

### Field-level audit access

| Role | May need to view | Does not automatically need |
| --- | --- | --- |
| Application operator | Event IDs, pipeline errors, service, lag | Full customer information |
| Tenant administrator | Own-tenant audit per business rights | Other tenants' audits, raw platform credentials |
| Security analyst | Identities, privileged actions, access anomalies | Plaintext payment/PII contents when unneeded |
| Fraud investigator | Transaction refs, approval chains, financial edits | KMS keys or password-reset secrets |
| Data/privacy reviewer | Retention/deletion/export evidence | Rights to alter/hide sealed events |
| Audit custodian | Retention/store lifecycle per policy | Rights to read every field or alter metadata |
| External auditor | Approved evidence packages | Global multi-tenant queries or admin access |

**Read-only audit access remains powerful** across multi-tenant datasets. Enforce resource/tenant/field scoping, query/export limits, protected search, query auditing, and evidence-sharing controls.

### Retention, deletion, and immutable audit

Balance:

- Sufficient evidence for late fraud detection or reconciliation.
- Retention windows and deletion duties per policy and applicable rules.
- Privacy and data minimization, avoiding indefinite raw PII storage.
- Recognizing WORM/retention locks impede early deletion; decide before enabling.
- Critical audits may involve deleted accounts; use stable/pseudonymous refs and separate retention instead of retaining sessions/tokens.

Never delete original events to "fix mistakes" when policy demands audit integrity; **append correction events** and control sensitive-field visibility properly. A legal hold **does not automatically grant read access** to held data.

### Exporting evidence for investigations

Creating an "evidence package" creates a sensitive asset requiring **scope, recipient, purpose, encryption, checksum/signature, chain-of-custody, TTL/retention, and access auditing**. Never ship full audits over unencrypted email/public tickets for convenience.

## 16. Fail secure when audit collectors, storage, or signing services fail

A hard security decision is **whether a business action may commit if audit fails to write**. No single rule covers every action, yet high-risk mutations must never default to **allow now and log later if convenient**.

### Choosing policies by impact

| Action | Risk if audit missing | Strategy to evaluate |
| --- | --- | --- |
| Reading public content | Low in many threat models | May proceed without detailed auditing |
| Editing low-sensitivity note | Low–medium | Persist durable outbox in DB and deliver later |
| Bulk PII export | High | Require durable evidence/approval before file creation or download |
| Granting GlobalAdmin role | Very high | Do not commit if mandatory audit cannot be secured |
| Changing IAM/KMS policies | Very high | Independent control-plane/native audit and approval guards |
| Executing refund | High due to non-rollbackable side effect | Durable command/state audit, idempotency, provider reconciliation |
| Break-glass/disabling audit | High and easy concealment | Independent audit, incident protocol/compensating controls |

**Fail secure does not mean every network blip to the collector halts the whole platform.** With a **transactional outbox**, the app commits business state alongside durable audit intent; relays retry once collectors recover. Yet if **even the outbox cannot persist inside a mandatory transaction**, the protected action must not take an unaudited fallback branch.

### States to distinguish

~~~text
AUDIT_RECORD_PREPARED:
  Event built from trusted data, not yet committed.

AUDIT_RECORD_COMMITTED:
  Outbox/event journal sits inside a committed transaction.

AUDIT_DELIVERY_PENDING:
  Event awaits relay; may retry and lag.

AUDIT_INGESTED:
  Collector confirmed durable storage per its contract.

AUDIT_SEALED:
  Segment/hash commitment issued and anchored per policy.

AUDIT_VERIFIED:
  Verifier matched digests, sequences, origins, and anchors.
~~~

Never collapse all of these into `audit_success=true`. If signing/anchoring happens asynchronously post-commit, acknowledge and monitor the **unsealed window** rather than promising instant tamper-proofing the architecture lacks.

### Failure scenarios and safe handling

| Failure | Dangerous anti-pattern | Safe contracted behavior |
| --- | --- | --- |
| Collector timeout | Drop event and execute high-risk action anyway | Durable outbox/retry, or Deny if mandatory evidence cannot persist |
| Outbox DB unavailable | "Temporarily" skip auditing admin grant | Never commit admin/grant action lacking mandatory proof |
| Queue full | Drop oldest unsent event batches | Backpressure/quotas, alerts, bounded retries, owners |
| Poison event/schema mismatch | Silent drop to shrink backlog | Protected quarantine/DLQ, audited repair |
| Signature service outage | Forge signed event or use hardcoded key | Mark pending seal; deny if synchronous seal mandatory |
| Integrity verification fails | Serve audit as valid | Quarantine segment, incident review, reconcile |
| Clock skew/outage | Ignore order and filter solely by time | Sequences, receive-times, skew alerts, explicit unknown state |
| Storage quota exhausted | Auto-disable logs/retention | Capacity planning, alerts, protected reserves, action policy |
| Native cloud audit disabled | Emit events only through the disabled path | Independent control-plane events and offline alarms |
| Audit readable, decrypt key missing | Export plaintext to open store | Key-policy recovery; never bypass encryption |
| Event source silent | Collector fabricates `"success"` event | Never fabricate outcomes; pending/unknown/reconcile |
| Compromised signer | Trust every record signed by that key | Rotate keys, mark compromise window, cross-source evidence |

### Network loss and uncertain transactions

If an API times out after issuing DB commit, the caller cannot assume rollback. Audit based on **commit outcomes/transaction records** and idempotency—never logging `"failed"` merely because the client lost the HTTP response. For providers, **Unknown** outcomes demand reconciliation rather than faked **Success** or **Failure**.

### Outages must be visible

A silent "fail-secure" pipeline blinds operations. Alert on **age of oldest undelivered event, sequence gaps, missing recent anchors, collector errors, signing key status**, and blocked actions awaiting audit. Ensure alert recipients aren't solely the same principals able to disable auditing easily.

## 17. Completeness: inventorying mutation paths and reconciling state with events

Often the hardest audit integrity problem is **detecting events never emitted at all**. A WORM vault holding 100% of received events can still miss every CLI or background-job edit.

### Inventory every asset-mutating path

| Path | Example | Evidence collection approach |
| --- | --- | --- |
| Public APIs | PATCH orders, exports, role requests | PEP + transactions/outbox |
| Internal service APIs | Worker/service-to-service updates | Service PEP + business events |
| Queues/crons | Async refunds, scheduled retention | Verified jobs/runs and executor audits |
| Direct database | DBA SQL, stored procedures, bulk imports | DB native audit/CDC or restricted workflows |
| Control plane | IAM/KMS/backup/network/policy edits | Cloud/platform native audit and independent collectors |
| CI/CD | Deploys, config/policy edits, migrations | Build/release provenance, commit/change refs |
| Admin consoles | Manual role grants, overrides, break-glass | Privileged action recording and approvals |
| Data pipelines | CDC, warehouses, search, object copies | Dataset/actor/source/target provenance |
| Third-party consoles | Vendor settings, exports, payments | Vendor audit APIs/receipts within support limits |
| Recovery | Snapshot restores, event replays | Restore workflows, resulting state, and reconciliation |

### Mutation-path and logging-point matrix

~~~text
Protected operation:
  Resource owner change

Paths:
  HTTP owner.transfer endpoint
  Internal API v2
  Admin CLI
  Migration script
  Raw SQL / stored procedure
  Restore from snapshot

For each path record:
  PEP/authority;
  mutation point;
  commit/source event;
  audit route;
  denial behavior;
  reconciliation source;
  test owner.
~~~

One audited endpoint does not prove **complete mediation** if direct SQL still edits the resource. Shrink the **out-of-workflow mutation surface**, separate database credentials, and route unavoidable operational paths through **independent, narrowly scoped auditing**.

### Cross-checking by source authority

Reconciliation patterns:

1. **DB versions vs audit events:** compare aggregate IDs/version ranges or CDC commit positions; spot business rows whose version jumped without committed events.
2. **Effective IAM grants vs provisioning ledger:** find new roles/permissions lacking requests/approvals and audits.
3. **KMS native key-usage logs vs app actions:** spot privileged key uses unlinked to authorized workflows.
4. **Backup/recovery points vs restore approvals:** find snapshot exports/restores missing incident/change refs.
5. **Provider receipts vs internal commands:** spot provider-executed refunds/payments absent from internal audits.
6. **Policy deployment versions vs signed release manifests:** spot policies altered outside pipelines.
7. **Event stream sequences vs anchors:** spot gaps, forks, truncations, and unsealed segments.

### Example: detecting missing events from state versions

~~~text
Orders DB:
  Order 101 version: 20 -> 21 -> 22 -> 23

Audit trail:
  E1: change to version 21
  E2: change to version 22
  (Missing version 23)

Finding:
  Audit completeness unknown / suspected gap.

Investigation:
  Check DB transaction/change feed, outbox backlog,
  direct writes, event filtering, collector, and retention.
~~~

**A gap does not automatically prove an attacker**: it might stem from batch migrations, un-audited version bumps per contract, delivery lag, or schema transforms. Yet if version 23 was a mandatory audited change, the system must **detect, investigate, and never blindly treat a valid chain as complete**.

### Change Data Capture is not always enough

CDC captures **which row changed**, yet often misses **human requester/approver/purpose**, or exposes PII across subscribers. When using CDC for auditing, bind transaction context securely, protect producers, track lag/retention, and never trust a client-editable `updated_by` column as identity proof.

## 18. Monitoring: shifting from passive logging to anomaly detection

An audit trail helps only if it can be **queried, reconciled, and acted upon**. Protect the alerting pipeline too: an attacker able to alter policies may try silencing alerts before escalating privileges.

### Priority detections

| Signal | Risk | Monitoring path |
| --- | --- | --- |
| Role/privilege grant outside change/approval | Privilege escalation | Grant events + request/approval ledger + effective IAM |
| User self-grants or self-approves rights | SoD bypass | Compare actor, requester, approver, and grant owner |
| Burst of changes from break-glass accounts | Emergency abuse | JIT grants + privileged sessions + post-review |
| Backup retention/key policy altered | Recovery sabotage | Native cloud audit + immutable backup monitoring |
| Disabling audit/routing/alerts | Concealment | Independent control-plane alarms |
| Data exported outside projection/tenant | Exfiltration | Export commands + object storage + download logs |
| KMS decrypt/sign outside workflows | Secret/data misuse | Native key-use logs + business authorization |
| Hash chain verification failures | Evidence tampering/corruption | Independent verifiers/anchors |
| Event sequence gaps or forks | Missing or reordered evidence | Per-stream sequences/reconciliation |
| Collector backlog spike | Loss of audit coverage | Oldest un-ingested event age, queue depth |
| Large clock skew | Temporal ambiguity/tampering | Producer vs collector clocks and sequences |
| Audit reader bulk extraction | Secondary data exposure | Audit query/export rights and DLP |

### Avoid turning alerts into data-leak channels

Security alerts should carry **event IDs, priority, safe actor/resource refs, sanitized context, and links to PEP-protected consoles**—never raw PII, JWTs, secrets, or full before/after payloads into broad chat/email channels. Alert destinations need dedicated **identities, retention, and IAM**.

### Operational metrics must never be "vanity-washed"

| Metric | Usefulness | Limitation |
| --- | --- | --- |
| Protected-action audit coverage | Share of inventoried paths/actions audited | Inventories can miss shadow paths |
| Commit-to-ingest latency | Lag from commit to durable collector store | Doesn't catch un-emitted source events |
| Unsealed event age | How long records sit unanchored/unverified | Fast sealing doesn't prove source veracity |
| Sequence gap count | Stream/aggregate segments needing review | No uniform sequence across entire system |
| Reconciliation mismatch rate | Business/IAM state diverging from audit | Can reflect eventual consistency; needs triage |
| Tamper verification failures | Digest/anchor mismatches | Misses events dropped before sealing |
| Missing mandatory fields | Producer schema/format bugs | Complete fields don't guarantee true content |
| Unreviewed break-glass events | Privileged actions awaiting review | False positives if workflows lag |
| Audit access anomalies | Unusual audit queries/exports | Detection itself must avoid reading excess payloads |

Never claim **100% audit coverage** by measuring only gateway traffic while ignoring admin CLIs, direct DB edits, or vendors. Metrics must state **denominators and verified scope**, assigning owners and remediation to uncovered paths.

## 19. Auditing the control plane itself: logging config changes are critical changes

An audit architecture must protect itself from changes that drop or falsify evidence.

### Control-plane events to capture

- Adding/removing producers authorized to emit an `event_type`.
- Changing schemas/field allowlists in ways dropping actor or tenant data.
- Changing audit routing, collector endpoints, sampling, or filters.
- Stopping pipelines/agents, disabling alerts, changing retention.
- Granting/revoking read, export, delete, or edit rights on audit stores.
- Rotating/changing signing/KMS keys, trust roots, or anchor destinations.
- Changing versioning/immutable locks and backup policies.
- Restoring audit storage from old snapshots.
- Updating audit libraries in services or altering deployment policies.
- Activating break-glass to bypass standard change paths.

### Dedicated control-plane guards

| Action | Illustrative condition |
| --- | --- |
| Grant AuditAdmin role | JIT, independent approver, scope, and expiration |
| Modify retention | Data/security owners and policy-compliant approval |
| Rotate signing key | Key custodian + verifier compatibility review |
| Change collector endpoint | Protected CI/release workflow, destination allowlist |
| Stop audit agent | Incident-approved emergency action, independent alarm |
| Restore audit index | Isolated target, detect replay/gaps, re-seal validation |
| Export evidence | Scoped recipient/purpose/tenant and audit of the export |

No single actor should hold authority to **alter business data, delete audit logs, swap signing keys, and disable alerts** within one trust boundary unless under audited emergency protocols with compensating controls.

### Self-auditing must avoid unsolvable feedback loops

If every audit write generated an `"audit record inserted"` event, naive setups would hit **infinite recursion**. Standard practice audits **business events and control-plane changes** through defined event classes/pipelines, protecting ingest health metrics separately. Edits to privileged audit storage itself are captured via independent **native provider/control-plane logs**.

### Schema/audit policy update workflow

~~~text
Change proposal
 -> Security/data owner review
 -> Validate schema/backward compatibility
 -> Test producers, collectors, verifiers, and consumers
 -> Protected deployment with versioned artifacts
 -> Verify new events and audit the config change
 -> Rollback solely via approved change workflow
~~~

**Rolling back audit policies can reopen known gaps.** During incident rollbacks, log risk decisions, scope, and anti-bypass controls; never default to "disable audit until fixed."

## 20. Audit design patterns by asset type

### A. User entitlement changes

~~~text
Access request ref R
  -> Verified requester + target subject and tenant
  -> Independent approval A (if required)
  -> Grant transaction commits version V
  -> IAM/IdP/SCIM connector applies entitlement
  -> Effective access verified

Audit links:
  request R, approval A, grant V,
  actor/approver, target, scope, expiry,
  connector outcome, effective-access check.
~~~

**Never mark "grant revoked" complete** merely after sending a SCIM command; reconcile app sessions/API keys if the workflow requires it. Group removal alone might leave active access tokens alive.

### B. Security policy changes

~~~text
Proposed policy change
  -> code/config artifact digest
  -> review and authorization
  -> protected deployment
  -> version effective at enforcement points
  -> comparison of expected and actual policy decisions
~~~

Audit should link **protected diffs/refs, policy versions, actors, approvers, effective times, and rollback paths**. Never log plaintext private keys/secrets embedded in policies. A repository merge **does not prove** cluster enforcement; verify at PEPs/PDPs.

### C. Refunds and financial transactions

~~~text
Refund requested: requester, order, amount, currency, tenant
Refund approved: approver, approval_version, SoD, expiry
Refund executing: worker ID, command version, idempotency key
Provider accepted/unknown/confirmed: provider reference
Reconciled: DB/provider state and actual side effect
~~~

Each record requires exact **phase and origin**. Never treat user-supplied `provider_reference` as disbursement proof. Exclude payment credentials and full customer profiles; log references and essential fields.

### D. Personal data exports

~~~text
Export requested: actor, dataset, tenant, projection, recipient/purpose
Export approved: data owner or policy version
Job created: command ID, expiry
File produced: protected object reference, row count/field contract
File downloaded: actual authorized recipient and time
File expired/deleted: storage lifecycle evidence
~~~

A user allowed to generate a report **does not automatically keep rights to share or download it after revocation**. Audit downloads and signed URL issuance under capability semantics, not creation alone.

### E. Backups/snapshots and restores

~~~text
Snapshot created: asset, tenant coverage, recovery point, producer
Snapshot copied/shared: destination account/region and approval
Retention changed: old/new policy, actor, approver
KMS grant changed: key scope, action, and principal
Restore initiated: recovery point, target, requester, and JIT authority
Restore verified/promoted: integrity, tenant, identity, deletion checks
~~~

Audit trails must prove **no one opened unintended multi-tenant backup read paths**. Exporting a snapshot to another account and restoring into staging can leak data even when production APIs saw zero read requests.

### F. Key/secret management and automation

~~~text
Secret rotated: secret_ref, key_version, workload, operator/automation
Key grant modified: principal and allowed key operations
Workload identity changed: deploy/workload ref and trust policy version
CI job deployed: artifact digest, approved ref, environment
Emergency access used: incident, operator, scope, JIT expiry
~~~

Absolutely never log **secret/key values, reset tokens, authenticator seeds, or session cookies**. For automation, record owners and deployment provenance rather than vague `"actor=system"` masking which job ran.

## 21. Architecture review process for critical-change audit trails

When reviewing API, DB schema, IAM, or audit pipeline changes, walk through:

1. **Select assets/actions:** privilege edits, monetary mutations, policy changes, exports, restores, KMS grants.
2. **State invariants:** who may act, potential impacts, state rules to hold.
3. **List mutation paths:** UI/API, internal services, workers/queues, DB/CLI, admin, CI, vendors, restores.
4. **Identify authoritative evidence:** DB commits, effective IAM grants, provider receipts, KMS/native logs.
5. **Define event types/phases:** requested, denied, committed, queued, executed, unknown, reconciled.
6. **Bind actor chains:** human requester, approver, effective principal, workload executor, tenant.
7. **Design safe schemas:** stable IDs, versions, minimal before/after, approvals/transactions/correlation.
8. **Place write points:** shared DB transaction/outbox where feasible; suitable audit sources for external actions.
9. **Define failure semantics:** when mandatory audit isn't durable, may protected actions proceed?
10. **Protect the trail:** authenticated producers, append-only grants, independent storage/anchors, key lifecycles.
11. **Restrict reads/retention:** who queries/exports audits, allowed sensitive fields, retention duration.
12. **Design verification and reconciliation:** hashes/sequences/commits, cross-checking state vs records, catching gaps and forks.
13. **Test:** Permit/Deny, concurrency, rollbacks, replays, tampering, collector outages, bypass/control plane.
14. **Produce evidence/ADRs:** owners, acceptance tests, recovery plans, residual risks, review triggers.

### General acceptance invariants

| Code | Invariant |
| --- | --- |
| I01 | Actor, effective principal, and resource/tenant in events come from trusted sources |
| I02 | Protected actions execute only with exact action/resource authorization at PEP |
| I03 | "Committed" events have commit proof, not merely attempt proof |
| I04 | When mandatory audit cannot persist durably, protected actions never fail-open |
| I05 | No uninventoried critical update paths skip auditing undetected |
| I06 | Sealed audit records cannot be silently edited/deleted under the chosen threat model |
| I07 | Event streams detect duplicates, gaps/forks, and scoped versions/ordering |
| I08 | Audits exclude unnecessary raw secrets/PII; read privileges separate from write privileges |
| I09 | Admin/control-plane edits to audit/keys/retention have independent evidence |
| I10 | External side effects and Unknown/Reconciled states are represented truthfully |
| I11 | Retention, deletion, and audit restore/verification are explicitly defined |
| I12 | Valid Permit business flows still run within acceptable latency/availability |

## 22. Audit trail testing matrix for critical changes

Use **synthetic tenants A/B, test principals/roles, and reconcilable audit events and transactions** in authorized environments. Never destroy production evidence, corrupt audit vaults, or disable production logging outside approved plans. Test KMS/WORM/forensics in dedicated sandboxes with isolated assets.

| Code | Scenario | Outcome to prove |
| --- | --- | --- |
| AT01 | Valid user edits Order A note, DB commits | Audit records actor/resource/tenant, field, version, committed outcome |
| AT02 | User A tries editing B's resource | Deny, zero side effects; attempt audited with right actor/scope |
| AT03 | Caller spoofs `actor=admin`, `approved=true` | Event ignores self-asserted actor/approval as authority |
| AT04 | Identical resource IDs across A and B | Audit binds verified resource identity/tenant |
| AT05 | Service worker executes for human requester | Separates requester/approver/executor, not just `"system"` |
| AT06 | Support impersonation with valid delegation | Real actor, represented subject, and delegation ref accurate |
| AT07 | Support asserts arbitrary `on_behalf_of` | PEP denies or refuses recording as valid delegation |
| AT08 | API receives request yet AuthZ denies | Audits attempt/denial without recording committed event |
| AT09 | PDP returns Indeterminate or times out | Protected action fails to commit; failure audited per policy |
| AT10 | API authorizes Permit yet DB optimistic lock conflicts | No committed event emitted when update rolls back |
| AT11 | DB transaction rolls back after outbox insert | Zero orphaned committed audit events |
| AT12 | DB commits then broker outage | Durable outbox holds event, relay retries, lag alerts |
| AT13 | Relay sends same event twice due to lost ACK | Collector does not double-count business changes |
| AT14 | Two real changes share one request/trace ID | Different `event_id`s aren't mistakenly deduped |
| AT15 | Producer emits required event missing actor/resource | Validation/quarantine rejects as valid record |
| AT16 | Unauthorized producer emits `identity.role.granted` | Authenticated ingest + event-type ACL blocks |
| AT17 | Payload carries newline/JSON injection | Parser/structured store creates no forged events |
| AT18 | Event JSON reorders keys during digest check | Canonicalization per schema verifies deterministically |
| AT19 | One field modified inside sealed record | Verifier detects digest/commitment mismatch |
| AT20 | Record and digest both modified in same DB | Independent anchor exposes discrepancy |
| AT21 | Middle event deleted from hash chain | Sequence/chain verification detects gap |
| AT22 | Trailing segment truncated past anchored checkpoint | Expected sequence/anchor exposes truncation |
| AT23 | Event omitted before chain insertion | Business-state reconciliation catches unaudited edit |
| AT24 | Attacker builds new valid hash chain against old anchor | Independent verifier rejects |
| AT25 | Two writers race on same sequence | Serialization/fork detection catches per design |
| AT26 | Old segment with valid digest replayed | Epoch/sequence/anchor freshness catches stale trail |
| AT27 | Bad signature or untrusted signing key | Event/segment rejected as unauthentic |
| AT28 | Signing key rotated within retention | Verifier validates old and new records with exact key/version |
| AT29 | Signing key suspected compromised | Compromise window/incident handling and external evidence checked |
| AT30 | App runtime tries UPDATE/DELETE on audit history | IAM/DB grants block |
| AT31 | Audit reviewer tries appending or editing records | Read-only role lacks write rights |
| AT32 | Backup/storage operator tries shortening retention lock | Proper lock mode/grants block or require audited approval |
| AT33 | Business-data admin tries deleting anchor | Independent domain blocks or detects |
| AT34 | Audit pipeline config edited to drop admin events | Control-plane audit/independent alarm detects |
| AT35 | Untrusted CI branch alters collector destination | Trust policy/change control blocks |
| AT36 | KMS key admin abuses event signing key to decrypt data | IAM action/key isolation verified |
| AT37 | Audit record accidentally captures raw JWT/API key/password | Field allowlist/scanning/tests prevent secret storage |
| AT38 | Full PII dumped in before/after | Data minimization/protected refs withhold out-of-contract fields |
| AT39 | Tenant A audit user queries Tenant B | Resource-level query PEP denies |
| AT40 | Authorized auditor exports scoped evidence | Package enforces scope, encryption, integrity, and export audit |
| AT41 | Collector/queue saturates under event burst | Backpressure/capacity alerts; protected action policy honored |
| AT42 | Collector unreachable during GlobalAdmin grant | Grant fails to commit if mandatory durable evidence unavailable |
| AT43 | Collector unreachable while outbox DB stays up | Business commit + durable outbox, eventual ingest per contract |
| AT44 | Outbox lag exceeds monitoring threshold | Alert fires with owner/age; never silently dropped |
| AT45 | Schema-invalid poison event stalls queue | Protected quarantine/repair preserves evidence without blocking others |
| AT46 | NTP skew makes newer event appear earlier | Commit version/order preserves interpretation; skew alerted |
| AT47 | Network delivers events out of order | Aggregate ordering/versions used rather than arrival order |
| AT48 | Trace sampling drops a span | Audit retains transaction/correlation per separate contract |
| AT49 | Approver grants access to self violating SoD | Grant blocked; audit shows attempt and actor chain |
| AT50 | SCIM disable returns accepted while access stays active | Event phase avoids `"revoked complete"` before effective check |
| AT51 | Payment provider times out after accepting refund | Outcome unknown/reconcile; no false success recorded |
| AT52 | Refund retried with same idempotency key | Audit captures one business operation plus actual attempts |
| AT53 | Restoring old DB snapshot resurrects admin grant | Audit and authoritative revocation ledger catch and block promotion |
| AT54 | Restoring audit store misses latest segments | Independent checkpoints/backups signal gap; never fakes validity |
| AT55 | DB version increments with no committed event | Reconciliation alerts on missing evidence |
| AT56 | Native cloud IAM edited outside app API | Control-plane audit ingested and linked to effective state |
| AT57 | User tries deleting/exporting evidence package via link | TTL/ACL/retention and access audit enforce policy |
| AT58 | Old timestamp from producer clock skew | Recorded/ingested/committed times kept separate; chronology truthful |
| AT59 | Policy edit drops approval field from event schema | Schema versioning/release gate and audit governance catch |
| AT60 | Valid Permit flow succeeds while collector lags with durable outbox | Availability and audit guarantees both satisfied |

### Reconciling tests, not just checking HTTP status

If an API returns **403** yet a transaction or IAM grant executed before the guard rejected—the test **fails** despite a valid-looking denial event. Conversely, writing a committed event when the business DB never changed or the payment provider didn't run also fails **semantic accuracy**.

Verify all of these per case:

1. **Protected state:** DB rows/versions, group/role/IAM grants, KMS policies, storage/objects, approvals.
2. **Business side effects:** refunds, exports, emails, downstream jobs/provider receipts.
3. **Audit records:** actor/action/resource/tenant, approval/correlation, event phase, and schema.
4. **Durability:** outbox/collector/anchor/backup hold the right state.
5. **Integrity:** checksums/chains/signatures/trust anchors actively verified, not merely non-empty fields.
6. **Access boundaries:** unauthorized parties cannot read, edit, delete, or export audit records.
7. **Failure responses:** errors/timeouts/partials/retries/statuses reflect reality.
8. **Control-plane audit:** evidence left when disabling agents or changing policies/keys/retention.

### Race tests with explicit synchronization points

~~~text
Thread A / API:
  1. Load order 101 version=41.
  2. Policy returns Permit for owner.transfer.
  3. Wait at test barrier.

Thread B / DB:
  4. Reassign owner or tenant, commit version=42.
  5. Release test barrier.

Thread A:
  6. Attempt conditional update with version=41.
  7. Expect conflict/reauthorization, zero side effects.

Audit assertions:
  - Zero "owner.transfer committed" events from A if rolled back.
  - If B committed, B's event carries matching version/actor.
  - If A's attempt is audited, its failed/conflict phase is explicit.
~~~

Specify transaction isolation and attribute sources for this test; a row lock might block Thread B before A finishes. **Test scheduling must be deterministic**, never trusting random timing runs as proof of race-freedom.

### Event mutation testing

Take a valid baseline record and mutate **one attribute at a time**:

~~~text
Baseline:
  actor U17, tenant A, action orders.owner.transfer,
  resource order101, version 41->42, approved_ref A-88.

Mutate:
  actor U17 -> U18;
  tenant A -> B;
  action owner.transfer -> refunds.execute;
  resource order101 -> order102;
  version 42 -> 43;
  approval A-88 -> untrusted string;
  signature/previous_digest -> stale;
  timestamp -> outside expected window.

Expected:
  Producer validation, PEP, verifier, or reconciliation
  catches the discrepancy per each layer's duty.
~~~

Never expect **hash chains to detect a spoofed actor field at origin** if the producer is permitted to generate and sign events. That is why **origin authority, field provenance, and state cross-checks** supplement cryptographic tamper evidence.

## 23. Comprehensive exercise: tracing privilege and transaction changes

### System context

A multi-tenant SaaS for Tenants A, B, and C runs Orders, Billing, Identity, Reports, and Cloud Operations:

- Gateway verifies OIDC/JWT; business APIs enforce some action/resource PEPs.
- Orders DB and Role Grants DB use transactions; Refund Worker runs via a queue.
- Payment Provider processes refunds outside DB transactions.
- Currently, each service logs audits into **local host log files** or sends straight to a collector post-DB commit.
- Role **SupportAdmin** can edit orders, view logs, and change the audit destination.
- Audits currently record `user_email`, `request_body`, and `success=true` on any HTTP 200.
- Finance Approver and Refund Requester can be the same person if assigned both roles.
- Collector holds append, update, and delete rights over history; audit backups sit in the same account as production.
- Clients may supply `X-User-ID` to populate `"actor"`.
- Queue retries mint a fresh event ID per attempt, causing dashboards to over-count refunds.
- IAM/KMS grants can change straight in the cloud console bypassing application audits.
- Several offboarded users still appear in grants on old snapshot restores.

Security proposes "turn on SHA-256 hashing per log line so audits become unforgeable." Ops wants all actions to keep running on collector failure and **ship logs later if remembered**. Both proposals are **insufficient** under this threat model.

### Part A — Define critical changes and invariants

Create an **event catalog** with at least 12 types:

| Domain | Suggested event | Verification point |
| --- | --- | --- |
| Identity | `identity.entitlement.granted` | IAM/DB grant commit + approval |
| Identity | `identity.entitlement.revoked` | Effective access check/connector result |
| Authorization | `authorization.policy.changed` | Version active at PDP/PEP |
| Billing | `refund.requested` | Accepted command + requester |
| Billing | `refund.approved` | Independent approver + approved payload/version |
| Billing | `refund.provider.confirmed` | Authoritative provider receipt |
| Orders | `orders.owner.transferred` | Business row/version commit |
| Reports | `reports.pii.exported` | File/projection/recipient/destination |
| KMS | `kms.grant.changed` | Native effective grant state |
| Backups | `backup.retention.changed` | Vault policy/control-plane state |
| Operations | `audit.routing.changed` | Independent control-plane event |
| Operations | `break_glass.activated` | JIT grant/incident/actor |

For each event, define **who may emit it, mandatory schema, when `committed` may be asserted, retention, and read permissions**. Separate sensitive values to omit from references needed as proof.

### Part B — Draw DFD and bypass paths

~~~text
Human/Client -> Gateway -> Business PEP -> Orders/Grants DB
                                   |        |
                                   |        -> Durable Audit Outbox
                                   -> Queue -> Refund Worker -> Payment Provider

Audit Outbox -> Relay -> Collector -> Protected Audit Store
                          |              |
                          -> Seal/Anchor  -> Restricted Review

Admin/CI -> IAM/KMS/Backup/Audit Control Plane
                        -> Native Audit -> Independent Collector
~~~

Mark every **trust boundary**, producer permissions, mutation/commit points, and **direct SQL, admin console, legacy API, queue/job replay, and restore** paths. Explain why gateway checks alone fail.

### Part C — Choose schema and sources of truth

Design an **`accounts.role.grant`** event:

1. Authenticated actor, effective principal, target subject, and tenant.
2. Role/action/grant scope, expiration, before/after, resource version.
3. Approval ref and SoD status, **never copying tokens/authenticator secrets**.
4. Transaction ID, event ID, timestamp categories, and policy version.
5. Trusted sources for every field: IdP, Role Grants DB, Approval Store, PEP.
6. Conditions distinguishing **`committed`** from **`requested`** or **`rejected`**.

Propose schema validation and event-type ACLs so Support Worker cannot forge `"GlobalAdmin granted"` even if allowed to emit other audit events.

### Part D — Design transactions, outboxes, and external outcomes

Trace the limit-increase flow:

~~~text
Verified request -> PEP/SoD -> DB transaction
  -> Conditional UPDATE policy version
  -> INSERT outbox audit event in same transaction
  -> COMMIT or ROLLBACK
  -> Relay/collector retry/dedupe
  -> Seal/anchor and verify
~~~

Then trace **Refund Worker** timing out after calling the provider: which events are submitted/unknown/confirmed/reconciled? How are idempotency keys preserved and false successes prevented?

### Part E — Audit protection model

Combine:

- Producer identities + event-type authorization.
- Append-only stores with IAM and separated write/read/admin identities.
- Segment hash chains, sequences/checkpoints, and independent anchors.
- Key rotation, verifiers, and compromise incident handling.
- WORM/retention where fitting; minimal source fields and scoped read permissions.
- Native audits + state reconciliation to catch missing events.
- Alerts for disabled audits, gaps, lag, and retention/key edits.

State **limits**: hashes don't keep payloads confidential, anchors don't prove completeness, WORM cannot fix faulty data, and service-key signatures don't prove which specific employee acted.

### Part F — Testing and measurement plan

Select at least **18 cases from AT01–AT60**, mandatory coverage:

- User A attempting to edit Resource B and spoofing actor/tenant.
- DB rollback after outbox insert, and commit while broker is down.
- Duplicate deliveries, omitted events, sequence gaps, trailing chain truncation.
- Altering both event and digest; independent anchor verification.
- Signing key rotation/compromise in mock or sandbox.
- Admin role attempting audit deletion or collector disablement.
- Schemas containing tokens/PII; cross-tenant audit exports.
- PDP timeouts, collector outages, storage quotas/backpressure.
- Provider timeouts, stale identities on restore.
- At least three valid Permits retaining accurate committed evidence.

Record **principal/action/resource/context, expected audit phase, origin evidence, actual DB/provider side effects, storage/anchor observations, outcome, and owner** per case. Never mark PASS purely from HTTP status or green dashboards.

### Part G — Trade-off review

Compare:

| Option | Protection | Weaknesses |
| --- | --- | --- |
| A — App logs + SHA-256 on same DB/host | Catches some accidental corruption | Privileged actors edit records/digests or skip logging; sensitive data leaks |
| B — Transactional evidence + append-only sink + independent verification | Detects many tampering/deletion/loss modes; aids investigations | Overhead of outbox/collector/keys/alerts/reconciliation; doesn't prove all sources emitted |
| C — B + WORM/independent domain and strong control-plane separation | Limits blast radius of privileged insiders/admins | Operational cost, retention/privacy trade-offs; root trust still requires governance |

**Passing bar:** learners prove **which changes genuinely occurred or were rejected** using authoritative evidence while demonstrating how audits **detect missing/edited/deleted/forged/replayed** records under the chosen threat model.

## 24. Sample Architecture Decision Record (ADR)

~~~text
ADR-SEC-INTEGRITY-AUDIT-009
Title: Verifiable Audit Trail for Critical Changes

Context:
  Multi-tenant SaaS spans Orders/Billing/Identity/Reports, DB transactions,
  async workers, payment providers, and native cloud IAM/KMS/backup events.
  App logs conflate attempts/commits, producers can drop events, and cloud
  admins can delete logs or alter audit configs.

Goal:
  Meaningful evidence of who/under what authority/did what,
  which resource/tenant/version changed, outcome, and timestamps.
  Prevent out-of-authority reads/edits/deletions/forgeries, detect gaps, and
  recover/verify trails per approved threat model.
  Never fail-open on actions mandating durable audits.

Assets:
  Business/identity/policy state, financial transactions, PII exports,
  KMS grants, backup/recovery settings, audit records/anchors/keys,
  approval/workflow history, and external provider receipts.

Threats:
  Caller-spoofed actor/tenant; insider self-grants admin and wipes logs;
  logger bypassed; DB commits yet audit publish drops;
  rollback leaving false committed event; duplicate/replayed events;
  signing key/control-plane compromise; audit leaks raw PII/tokens;
  queue overload, partial outcomes, and restoring stale state.

Trust boundaries:
  Caller->Business API/PEP; Service->DB commit;
  DB->Outbox/Relay; Producer->Collector; Collector->Audit Store;
  Audit Store->Independent Anchor/Backup; Auditor->Evidence API;
  CI/Admin->Audit/KMS Control Plane; Worker->External Provider.

Core invariants:
  I01-I12: verified actor/resource, sound authz, commit semantics,
  durable mandatory audit, zero silent bypasses, tamper evidence,
  sequence/gap checks, minimal secret-safe data, native admin audit,
  accurate external outcomes, bounded retention, and valid Permit flows.

Options:
  A. Debug/app logs with checksums in the same environment.
  B. Versioned audit schemas; trusted identity/provenance;
     DB transaction + outbox for transactional changes;
     direct/native evidence for other control planes;
     authenticated collector, append-only role grants;
     hash-linked sealed segments, independent anchors;
     reconciliation and alerting.
  C. B plus WORM/independent recovery domain,
     stronger administrative separation, and evidence custody.

Illustrative decision:
  Select B as baseline, weighing C for high-risk transactions.
  Never treat JWT authn, request logs, or standalone SHA-256 as auditing.
  Event names/phases separate attempted, denied, committed,
  queued, provider-unknown, provider-confirmed, and reconciled.
  Audit events bind verified subject, actor chain, tenant,
  action, resource/version, approval, outcome, and transaction ref.
  Transactional state changes log committed events only on DB commit.
  External operations use receipts/idempotency/reconciliation.
  Producers publish only allowed event types; collector validates.
  Audit storage is append-only with separated reader/admin/key roles.
  Segments are sealed; verifiers check independent anchors.
  Config/retention/key/routing audits capture native evidence too.
  Mandatory audit failures never fail-open.

Data governance:
  Never log passwords/tokens/private keys/full PII by default.
  Before/after follows minimal field contracts or protected refs.
  Field/tenant/purpose-scoped reads, exports, retention/holds.
  Corrections append as new events without rewriting history.

Operational responsibilities:
  App owners maintain event catalogs + PEPs.
  DB/platform owners maintain outboxes/reconciliation.
  Audit platform owners operate ingest, storage, seals, backups.
  Security/IAM manage trust roots, approvals, alarms, and verification.
  Data owners govern fields/retention/projections.
  Incident teams maintain evidence custody and recovery runbooks.

Trade-offs:
  Adds storage/CPU, producer schema governance,
  outbox relay/backpressure, and verifier/seal key management.
  Mandatory auditing can affect availability of protected actions.
  WORM/long retention increases cost and privacy/deletion tension.
  Eventual delivery leaves an unsealed window needing monitoring.

Residual risks:
  Compromised producers can emit forged events using permitted keys;
  omissions prior to ingest aren't caught by hash chains alone;
  control-plane/root compromise can span trust domains;
  incomplete external vendor evidence;
  weak human attribution under shared credentials;
  uninventoried shadow paths and clock skew.

Evidence:
  Data flows, event schemas/owners/versions, actor trust models,
  DB/outbox commit tests, native IAM/KMS logs, chain/anchor checks,
  signed key lifecycles, effective IAM/WORM roles,
  AT01-AT60 tests, reconciliation mismatches,
  backup/restore verification, and incident drills.

Release gate:
  Critical events carry complete fields and exact semantics.
  Durable evidence on commit; denied/failed actions cause zero side effects.
  Zero known bypass paths within inventoried scope.
  Tampering/gaps/retention edits/collector outages detected.
  Secret minimization and scoped audit access verified.
  Valid Permit flows operate within targets.
  Unresolved audit sources carry owners, deadlines, and mitigations.

Owners:
  Business/Data Owners, Application Security, Platform/SRE,
  Database/IAM/KMS, Identity, Incident Response, and Audit Governance.
~~~

**This ADR is an educational example**, not certification that a real environment meets a given standard. Real systems must fill in **event sources, concrete product configs/versions, trust roots, failure models, coverage/retention/latency targets, real evidence, legal obligations, and approved exceptions**.

## 25. Design checklist: Audit trail for critical changes

### Event contracts and business semantics

- [ ] **Critical actions** cataloged by asset, sensitivity, impact, and owner.
- [ ] Event types separate **attempt, authorization, commit, queued, external execution, unknown, and reconciled**.
- [ ] **Versioned** event schemas define mandatory fields per type and compatibility rules.
- [ ] Captures **real actor, effective identity, delegated authority, requester, approver, executor** where relevant.
- [ ] Actor/role/tenant/resource/approval come from **trusted sources**, never raw client headers/JSON.
- [ ] Events bind action, resource/tenant, minimal changed fields, before/after versions, outcome, and correlation.
- [ ] Event IDs stay stable across retries while separating multiple real events sharing a request ID.
- [ ] HTTP 200 or "PDP Permit" are never treated as proof a business transaction committed.
- [ ] For external providers, **accepted/unknown/confirmed/reconciled** carry proper evidence sources.

### Transactions and mutation paths

- [ ] Critical DB changes persist durable audit **bound to commit** (outbox/native journal or equivalent).
- [ ] Rollbacks leave zero false **committed events**; attempt/denial events use distinct outcomes.
- [ ] Queue relays enforce idempotency/retries and lag alerts without claiming global exactly-once.
- [ ] Inventoried direct APIs, internal services, workers/crons, SQL, migrations, admin CLIs, cloud consoles, CI, vendors, and restores.
- [ ] Every path to protected side effects enforces equivalent PEPs/controls and audit emission.
- [ ] Business state/transaction versions reconcile with event streams to detect **missing events**.
- [ ] Native control-plane IAM/KMS/backup/policy events are captured for out-of-app changes.
- [ ] Distinct event clocks and sources documented; never fabricate global ordering from one timestamp.

### Integrity, tamper evidence, and keys

- [ ] Producer identities authenticated; publish rights **restricted by event type/tenant** where needed.
- [ ] Audit collectors validate schemas/types/sizes, blocking log injection and malformed payloads.
- [ ] Runtime principals cannot edit/delete history; audit readers separated from writers/admins.
- [ ] Checked **effective IAM, assume-roles, DB owners, KMS grants, and control-plane admins**.
- [ ] Hash chains/segment sealing specify **canonicalization, sequences, trust anchors, and verifiers**.
- [ ] Independent anchors/copies detect tampering and truncation within designed scope.
- [ ] Never claim hashes/signatures prove **completeness**, human intent, or absolute non-repudiation.
- [ ] Runbooks exist for signing/key rotation, compromise, trust roots, and historical verification.
- [ ] WORM/retention/immutability modes tested with real privileges per threat model.
- [ ] Fixing wrong events uses **append correction** with references/authority, never rewriting sealed history.

### Confidentiality and audit lifecycle

- [ ] Never log raw passwords, API keys, OAuth tokens, session cookies, recovery secrets, or key material.
- [ ] Before/after values chosen by purpose; PII uses protected references/field masking and fitting TTLs.
- [ ] Audit queries/exports scoped by tenant, field, purpose, recipient, approval, and access-audited themselves.
- [ ] Retention/holds and deletion semantics finalized prior to enabling immutable storage.
- [ ] Evidence packages maintain integrity/custody, encryption, access controls, and lifecycles.
- [ ] Audit backup/restore rehearsals preserve chains/anchors without resurrecting invalid old grants.

### Fail-secure behavior, monitoring, and acceptance tests

- [ ] Protected actions needing durable audits **never fail-open** when mandatory paths fail.
- [ ] Collector outages, outbox failures, poison messages, KMS issues, and full-disk quotas handled explicitly.
- [ ] Monitoring tracks **commit-to-ingest lag, unsealed age, sequence gaps, signing/key health, and reconciliation mismatches**.
- [ ] Disabling logging or altering routes, retention, trust keys, IAM grants, and alerts audited via trusted control planes.
- [ ] Tests verify side effects in **business DBs, queues, IAM/KMS, object stores, and providers**, not just HTTP status.
- [ ] Tests verify duplicates/replays/reordering/truncation/tampering and prove anchors detect edits.
- [ ] Tests verify Deny/Permit and concurrent state changes, not just clean happy-path chains.
- [ ] Coverage measured against **inventoried sources/paths**, marking Unresolved where unproven.
- [ ] Documented ADRs, runbooks, owners, and incident/forensic recovery drills.

### Eight release-gate questions

1. If an admin **self-escalates privileges and wipes logs**, what independent evidence remains?
2. If the DB **commits while the broker is offline**, is the committed event durably saved?
3. With only a **valid hash chain**, what proves a critical event wasn't omitted pre-write?
4. If an event is signed by a compromised service key, what other proof identifies the real actor?
5. Under **clock skew** or queue reordering, which source reconstructs business order?
6. On **refund timeouts**, does audit avoid recording `"success"` and await reconciliation?
7. If one auditor reads across all tenants, does that satisfy **least privilege**?
8. If the audit store is **restored from an old snapshot**, do verifiers catch missing recent segments/anchors?

If any critical question lacks proof, mark **Unresolved** with an owner and remediation plan; never use log presence or green dashboards as sole proof.

## 26. Self-assessment questions and conclusion

1. How do audit trails differ from debug logs, access logs, and business events in purpose?
2. Why record actor, effective principal, approver, and executor within one workflow?
3. Does a `success=true` API log prove the DB committed?
4. For role grants, which fields trace how the permission was validly created?
5. Why are self-asserted emails/tenant IDs unsuitable as actor/resource authority?
6. When should before/after values be stored vs only field names/versions/references?
7. Does a failed login require a business transaction audit?
8. Distinguish attempted, denied, authorized, committed, and provider-confirmed audits.
9. Why do separate DB commits and broker publishes create a dual-write hazard?
10. What does a transactional outbox guarantee, and what does it not guarantee?
11. Why can relays resend events and why do collectors need idempotency?
12. On DB rollback, why must `"changed committed"` events from that transaction never persist?
13. When a payment provider times out, why must audits avoid blindly recording success or failure?
14. How do `event_id`, `request_id`, `trace_id`, `transaction_ref`, and `idempotency_key` differ?
15. Why does collector ingestion time differ from event occurrence/commit time?
16. What do per-aggregate sequences solve when events arrive out of order?
17. Why is relying solely on NTP insufficient against timestamp manipulation in audits?
18. How do hash chains detect post-seal record edits?
19. If an attacker modifies both records and digests in the same DB, how do independent anchors help?
20. Why do hash chains **not prove** every required event was emitted?
21. Does a digital signature automatically prove a specific employee performed an action?
22. When a signing key leaks, how must verifiers handle history and compromise windows?
23. How do append-only database tables and WORM storage differ in trust boundaries?
24. Why must erroneous WORM audit records be corrected with new events?
25. Who may alter audit routing/retention/signing keys, and how are those changes audited?
26. What dependency loop can `"self-auditing every insert"` create?
27. Why is read-only access to multi-tenant audits still a sensitive privilege?
28. If logs contain raw JWTs or recovery codes, which principle was violated?
29. When the audit collector fails, when can business operations still safely commit?
30. Why must mandatory audit failures never convert to default allow?
31. Which metric monitors events committed yet awaiting sealing?
32. If a sequence has a gap while the chain still verifies, which sources should you reconcile against?
33. How do you detect roles newly granted via the cloud console unknown to the app?
34. Why are **effective IAM grants** more useful than `"grant submitted"` requests?
35. What must PII exports audit beyond file creation?
36. When source data is deleted or retention shifts, how should audit trails handle personal data?
37. How can restoring an audit store from an old snapshot skew investigation conclusions?
38. Does a test where HTTP returns Deny while an IAM role was granted pass?
39. How do you test **tampering, duplication, omission, and replay** without affecting production?
40. Through which concrete decisions does an audit trail design support **least privilege, secure defaults, complete mediation, defense in depth, and fail secure**?

**Remember:** **A trustworthy audit trail needs the right event, right actor, right asset, right time, and right outcome**, not merely hashed log lines. Design **provenance-rich schemas, commit/outcome-bound emission, append-only storage, and restricted admin privileges**, paired with **anchors/verification, sequences, and state reconciliation** to catch tampering, deletions, and omissions. Avoid logging unnecessary secrets, never accept forged claims as authority proof, and never let protected actions fail-open on mandatory audit errors. That is how **Integrity design** supports forensics and protects assets across every trust boundary.
