# Separating Audit Writer and Application Writer

## Learning Objectives

After this lesson, you can:

- Explain **why separating business write permissions from audit evidence write permissions** is an architectural decision about *accountability*, *least privilege*, and *separation of duties*, not merely splitting two code classes.
- Distinguish **application writer, audit event producer, outbox writer, audit relay/ingestor, audit reader, retention administrator, security investigator**, and infrastructure administration roles.
- Define **security invariants**: the application must not arbitrarily delete or alter accepted audit history; the audit writer must not mutate business data; actor and outcome must be accurately substantiated; never log raw secrets.
- Map **trust boundaries** across APIs, business databases, outboxes, queues, audit stores, query tools, and administrative roles.
- Choose among **direct audit writes, transactional outbox, database triggers/CDC, and independent evidence sources** based on atomicity, failure semantics, latency, and threat model.
- Design segregated IAM/database privileges, **append-only**, anti-spoofing, protection against unauthorized edits/deletes, and distinguish *tamper-evident* from *tamper-proof*.
- Handle **outbox relays, at-least-once delivery, duplicates, ordering, races, retries, ambiguous DB commit outcomes, sink outages, and audit backlogs** without falsely claiming "exactly once."
- Define when systems must **fail secure** without durable auditing, when policy-governed degradation is permitted, and how to accurately record **DENY**, **ALLOW**, and **COMMITTED** events.
- Build **threat models**, positive/negative tests, compromise/recovery drills, ADRs, and checklists proving privilege separation holds in real systems.

## 1. The Problem: Should Someone Who Modifies Data Also Edit Evidence About Themselves?

Suppose an API lets an administrator grant the `billing:admin` role. A valid operation produces two distinct outcomes:

1. **Business / authorization state changes:** the new membership or role grant persists.
2. **Audit evidence is recorded:** who requested, who executed, which permission was granted, on what basis, and whether the operation **committed**.

If the same process and database credential hold **UPDATE/DELETE rights over both business data and audit history**, a code bug, SQL injection, or leaked credential lets an attacker both change privileges and erase or alter the trace of that change.

```text
Weak design:
  application credential
      ├── UPDATE role_grants
      ├── INSERT audit_events
      ├── UPDATE audit_events
      └── DELETE audit_events

When the application credential is compromised:
  attacker can alter roles and delete audits in the same scope.
```

**Separating audit writer and application writer** means **never allowing a business execution identity to manipulate stored audit history** and never allowing audit-writing components to arbitrarily mutate business state.

> **Core principle:** Separate *the authority to cause changes* from *the authority to record, govern, and verify evidence about changes*, while controlling boundaries where either side could lie or drop events.

Even so, creating two separate accounts **is insufficient** if both share secrets, hold root/superuser rights, share inherited roles, or a single administrator can wipe both stores unchecked.

## 2. What Is Accountability and How Does It Relate to Secure Design?

**Accountability** is the ability to tie critical system activity to a **verifiable subject**, a **specific action and resource**, **timestamp**, **outcome**, and sufficiently trustworthy evidence for investigation, reconciliation, and attribution. It is far more than a text line stating "admin did X."

Properties to distinguish:

| Property | Question | Controls to Consider |
| --- | --- | --- |
| **Attribution** | Who requested, who executed, who approved? | Verified identity, delegation, workload ID |
| **Completeness** | Which sensitive business paths emit evidence? | Event inventory, complete mediation, reconciliation |
| **Accuracy** | Does the event reflect a decision or a real side effect? | Commit coupling, outcome model, provider receipts |
| **Integrity** | Did anyone alter or delete events after recording? | Privilege separation, append-only, tamper evidence |
| **Availability** | Will events remain readable during an investigation? | Durable storage, backlog handling, replication, restore drills |
| **Confidentiality** | Do events leak private data or secrets? | Minimal schemas, scoped readers, retention |
| **Verifiability** | Can provenance and relative ordering be verified? | Trusted producers, event IDs, signatures/anchors if needed |
| **Proportionality** | Are we recording strictly what is needed for an appropriate duration? | Purpose, retention, legal/privacy review |

**Audits do not guarantee absolute non-repudiation.** Events emitted by a compromised application may contain falsehoods; clocks skew; the real human behind a stolen credential may not be immediately known. Design documents must specify **what evidence proves and what it leaves unproven**.

### Example Separating Outcomes

```text
authorization.decision:
  actor=A, action=grant_role, resource=U, decision=ALLOW

role_grant.committed:
  actor=A, target=U, role=billing:admin,
  commit_ref=tx-opaque-81, outcome=COMMITTED

role_grant.delivery_failed:
  actor=A, target=U, reason=DOWNSTREAM_TIMEOUT,
  outcome=UNKNOWN_EXTERNAL_EFFECT
```

`ALLOW` is not `COMMITTED`. An HTTP 500 response does not prove a transaction rolled back if commit state is unknown. Audits must stamp the accurate state.

## 3. Roles That Must Be Separated

| Role | Responsibilities | Needed Privileges | Privileges to Deny |
| --- | --- | --- | --- |
| **Application writer** | Write permitted business state | CRUD on scoped business tables/resources; optional **INSERT outbox** | UPDATE/DELETE accepted audit events, edit audit retention |
| **Audit event producer** | Construct events at authoritative boundaries | Emit schema events / append outbox appropriately | Log raw secrets arbitrarily or assert unverified actors |
| **Outbox reader/relay** | Read outbox, transport events, retry | SELECT outbox; publish to designated sink | UPDATE business rows, delete audit history |
| **Audit writer/ingestor** | Authenticate sources, validate schemas, write events | INSERT/append to audit store | UPDATE/DELETE history, grant business roles |
| **Audit reader/investigator** | Query evidence within scope | Scoped SELECT by tenant, incident, time window | Insert/edit/delete events |
| **Audit integrity verifier** | Verify chains/signatures/anchors and gaps | Read evidence, read external anchors | Rewrite history to "make it match" |
| **Retention/lifecycle service** | Enforce policy-driven retention/legal holds | Authorized deletion/sealing jobs | Ad-hoc deletion lacking approval and separate audit |
| **Platform/database admin** | Maintain infrastructure and backups | Controlled elevated privileges | Unrestricted, unaudited, indefinitely shared access |
| **Security policy owner** | Define mandatory events and retention | Update policies post-review | Alter evidence for cases under their investigation |

Separation must hold across **runtime identities, database grants, cloud IAM, network egress, key policies, deployment controls, and operational procedures**; merely having two classes `AppWriter` and `AuditWriter` inside one process sharing one DB admin credential achieves nothing.

### Privilege Separation Differs From Storage Separation

Three related yet distinct concepts:

1. **Separation of roles:** app writer and audit writer hold non-overlapping rights.
2. **Separation of processes/credentials:** workloads run under separate identities; compromising one process does not yield the other's credentials.
3. **Separation of failure/admin domains:** audit store/keys/retention reside under more independent governance and recovery paths, reducing the chance one DBA or cloud account compromise erases all tracks.

Each step improves resilience while adding build, operational, and investigative complexity. Weigh tradeoffs against assets and assumed adversaries.

## 4. Security Invariants of the Audit Write System

Example invariants to codify as architectural contracts:

```text
A1 — Business least privilege:
  Application writer holds only permissions needed for authorized
  business logic; does not own the audit repository.

A2 — Audit append authority:
  Only trusted audit ingestors can append events into the audit store,
  matching defined source, schema, and scope.

A3 — No history mutation by application:
  Application writer cannot UPDATE/DELETE/TRUNCATE
  accepted audit records.

A4 — No business mutation by auditor:
  Audit ingestor and audit reader cannot grant roles, edit invoices,
  or mutate business state.

A5 — Outcome accuracy:
  Events distinguish request, decision, commit,
  failure, cancellation, and unknown states.

A6 — Delivery accountability:
  When mutations require durable evidence, commit flows carry
  provable recording/reconciliation contracts.

A7 — Verified subject:
  Actor, effective subject, tenant, resource, approver, and workload
  come from authoritative boundaries; never trust client claims.

A8 — Data minimization:
  Audits never contain raw passwords, access tokens, secrets,
  private keys, or unnecessary customer payloads.

A9 — Reader separation:
  Audit readers cannot modify business data
  or read across arbitrary tenants.

A10 — Tamper and gap detection:
  Edits/deletions/omissions within protected boundaries have
  detection and response mechanisms; never claim invulnerability.

A11 — Safe failure:
  Audit failures never bypass authorization or permit
  privileged actions lacking policy-required evidence.

A12 — Recovery:
  Backups/restores never resurrect revoked privileges,
  erase required trails, or falsify commit ordering.
```

Effective tests prove **these invariants at DB/storage/IAM layers and bypass paths**, not merely asserting the app invoked `audit.log()`.

## 5. Reference Trust Boundaries and Data Flow

Consider a multi-tenant SaaS with role-grant APIs, business metadata DB, outbox, audit ingestor, audit store, and investigation tooling.

```mermaid
flowchart TD
    U["Human / API client"] -->|"Credential + requested action"| GW["Gateway + identity verifier"]
    GW -->|"Verified identity"| APP["Application service / app writer"]
    APP -->|"Authorize action + resource"| PDP["Policy decision point"]
    PDP -->|"ALLOW / DENY / ERROR"| APP
    APP -->|"Business transaction"| DB[("Business DB: role_grants")]
    APP -->|"Append event in same DB transaction"| OB[("Outbox: append-only")]
    OB -->|"Read events"| REL["Audit relay / separate identity"]
    REL -->|"Authenticated transport"| ING["Audit ingestor / audit writer"]
    ING -->|"Validate + append"| AUD[("Protected audit store")]
    AUD -->|"Scoped read"| RD["Audit query service"]
    RD -->|"Authorized query"| INV["Investigator / auditor"]
    AUD -->|"Independent integrity read"| VER["Integrity verifier / anchor"]
    APP -.->|"Minimal operational telemetry"| MON["Monitoring"]
    ING -.->|"Backlog/verification metrics"| MON
```

**Trust boundaries to mark:**

- **Client → identity verifier:** untrusted bodies/headers; actor/tenant never taken from self-asserted `X-User-Id`.
- **Application → DB:** app writer writes business tables and **outbox**, never editing records already accepted by the ingestor.
- **Outbox → relay:** events may lag, duplicate, or come from a compromised app; validate schemas, sources, and expected state.
- **Relay → audit store:** only the audit ingestor holds append rights; prevent the app from calling audit store admin endpoints directly.
- **Audit store → reader:** query permissions do not grant access across all tenants, nor does reading audits grant raw source-data access.
- **Admin/control plane → both stores:** evaluate account owners, DB superusers, cloud admins, KMS key use, and backup deletion rights.

### Key Architectural Insight

**The application may still INSERT into the outbox** because that couples business transactions to evidence intent. However, **the outbox is not an independent tamper-resistant audit store**. Events enter the audit store's custody only once the relay/ingestor accepts them under defined guarantees. Protect the outbox via permissions, transactions, reconciliation, and independent sources where needed.

## 6. Which Permissions Belong at Which Layer?

A useful permission model goes beyond naming one `writer`. Inspect every resource and administrative path.

| Layer | Application Writer | Audit Writer | Audit Reader | Privileged Operator |
| --- | --- | --- | --- | --- |
| Business tables | Scoped write | No write | No write | Audited break-glass |
| Outbox | Transaction-bound append | Read via relay if separated | Metadata read if needed | Approved retention/repair |
| Audit records | No UPDATE/DELETE | INSERT/append | Scoped SELECT | Restricted via special workflow |
| Audit schema/indexes | No changes | No DDL | No DDL | Change control |
| IAM/KMS | Scoped business keys/roles | Evidence-submission keys/scope | Separate read keys/scope | Two-person approval for high risk |
| Backups/snapshots | Cannot delete | Cannot delete | Restricted metadata read | Incident-authorized restore |
| Retention policy | Cannot edit | Cannot edit | Cannot edit | Dedicated role + audit |
| Audit signing/anchors | Holds no private signing keys | Uses scoped signing, cannot export keys | Verifies public data where needed | Controlled key rotation |

One option places the **audit store in a separate account/project**, absent application roles, with network ingress limited to the audit ingestor and zero app service-account rights to alter IAM or delete retention policies. Still, account separation **never stops an overarching administrator** governing both; inspect real failure domains.

### Watch Out for Role Inheritance

A role configured to "INSERT audit only" yet nested inside `db_owner`, `admin`, or allowed `SET ROLE` to an owner can still rewrite history. Test **effective permissions**, role memberships, object ownership, default privileges, and elevated stored procedures—not merely surface `GRANT` lines.

## 7. Architectural Choices for Writing Audits

| Option | Coupling to Business Ops | Pros | Risks / Limitations |
| --- | --- | --- | --- |
| **App calls audit sink directly** | Two separate ops without shared transaction | Simple, near real-time | DB commits while audit send fails; compromised app skips call |
| **Transactional outbox** | Business row + outbox row in **same DB transaction** | Avoids business commit lacking outbox record in that tx | Async delivery to audit store; outbox stays in DB trust domain |
| **DB triggers writing audits inside DB** | Close to row mutations | Covers multiple SQL paths in same DB, reduces app bypasses | DBAs/owners can disable triggers; misses off-DB side effects |
| **CDC/WAL-based capture** | Reads committed DB logs | Close to DB truth, less reliant on app emission | Lag, hard actor mapping, CDC permissions, and WAL retention |
| **Message broker audit pipeline** | Async, usually at-least-once | Scales ingestion, absorbs traffic spikes | Gaps/duplicates/reordering; compromised producers can forge events |
| **Independent storage/provider audits** | Observes access/effects from another source | Cross-checks and detects bypasses | Lacks full business context; coverage depends on config |
| **Append-only external audit service** | Stronger boundary separation | Reduces app's ability to edit accepted evidence | Requires verifying delivery, source identity, admins, and backups |
| **Tamper-evident logs/anchors** | Detects post-seal history edits | Supports forensics and chain of custody | Cannot prove events were truthful or completely emitted upfront |

Many systems **combine approaches**: transactional outbox for business commits, IdP/policy events for authn/authz, storage access logs for real file reads, and external anchors for audit-store integrity.

### Choosing by Specific Requirement

- If role grants mandate durable evidence before returning success: use transaction/outbox or proven commit/evidence equivalents.
- If catching DBAs editing rows directly: app outboxes are insufficient; add DB-level capture, privileged operation audits, or segregated permissions.
- If investigating data reads: reads produce no business DB writes; capture at authz checkpoints, storage access logs, or independent audit systems.
- If preventing post-write deletion: enforce IAM append-only, retention locks, and integrity verification.
- If defending against compromised production cloud admins: establish a genuinely independent domain, not merely renamed roles.

## 8. Transactional Outbox: What Does It Guarantee?

Transactional outbox solves one specific problem: **DB updates and outbox inserts commit together or roll back together** inside a DB-backed transaction.

```mermaid
sequenceDiagram
    actor U as Verified administrator
    participant A as App writer
    participant P as Policy
    participant DB as Business DB
    participant O as Outbox (same transaction)
    participant R as Relay identity
    participant S as Audit ingestor/store
    U->>A: Grant role to user T
    A->>P: Authorize actor + action + target
    P-->>A: ALLOW / DENY / ERROR
    alt Explicit ALLOW
        A->>DB: BEGIN, validate version, update role grant
        A->>O: INSERT event role_grant.committed
        Note over DB,O: Atomic commit in same DB transaction
        DB-->>A: COMMIT success
        A-->>U: Result per contract
        R->>O: Read committed event
        R->>S: Append event with stable event_id
        S-->>R: Stored / existing-identical
        R->>R: Checkpoint progress safely
    else DENY or ERROR
        A-->>U: No unauthorized grant
    end
```

### Supported Invariants

When the application uses **a single transaction** on the same DB without bypass paths and the DB guarantees atomic commits:

- No business change **committed via this path** lacks an **outbox row written in the same transaction**.
- When the transaction rolls back, neither the role grant nor the outbox row commits.
- The relay reads committed outbox rows asynchronously even if the app restarts.
- Events carry stable IDs enabling transport retries.

### What Transactional Outbox Does **Not** Guarantee

- Does not guarantee **the audit sink persisted the event when the API returns 200**.
- Does not stop other SQL code paths from skipping the outbox.
- Does not ensure client-supplied `actor_id` is genuine.
- Does not prevent attackers holding DBA privileges from editing both business rows and outbox rows.
- Does not cover file/object storage, payment providers, or read APIs outside the transaction.
- Does not guarantee **end-to-end exactly-once delivery**; relays can duplicate on timeouts.
- Does not guarantee truthful event contents if application code is compromised.
- Does not stop consumers from deleting/tampering with the audit store if IAM is misconfigured.

**Precise terminology:** transactions give **single-resource commit coupling**, relays provide **at-least-once** delivery, and ingestors enforce **idempotent appends**; off-DB side effects require reconciliation or sagas.

## 9. Event Invariants and Audit Record Structure

Define event schemas around **business semantics** rather than letting callers compose arbitrary strings.

| Field | Example | Why Needed |
| --- | --- | --- |
| `event_id` | UUID/opaque stable ID | Deduplication and tracing |
| `schema_version` | `security.audit.v1` | Contract checking/evolution |
| `event_type` | `identity.role_grant.committed` | Distinguish operation types |
| `occurred_at` | Producer UTC timestamp | Temporal context; never absolute global order |
| `ingested_at` | Audit sink timestamp | Measure lag and receipt milestone |
| `actor_ref` | Verified human ref | Initiating subject |
| `workload_ref` | Executing service identity | Executing component |
| `on_behalf_of_ref` | Delegated principal if present | Separate initiator from effective subject |
| `approver_ref` | Human/approval ref if needed | Separate approval from execution |
| `tenant_ref` | Authoritative tenant | Partition queries |
| `action` | `role:grant` | Specific action |
| `resource_ref` | `user-opaque-17` | Target object |
| `decision` | `ALLOW` | Policy outcome |
| `outcome` | `COMMITTED` | Actual effect |
| `reason_code` | `APPROVED_GRANT` | Classification without dumping exceptions |
| `transaction_ref` | Opaque tx/commit reference | Links state and evidence |
| `correlation_id` | Request/trace ref | Correlates steps |
| `policy_revision` | `policy-42` | Identifies effective rule |
| `source_identity` | `billing-api/prod` | Verifies producer |
| `source_sequence` | If source maintains monotonic counter | Detects scoped gaps |

**Never record raw passwords, MFA codes, API keys, bearer tokens, signing keys, card numbers, file contents, or SQL parameters** in free-form `details` fields.

### Example JSON Event

```json
{
  "schema_version": "security.audit.v1",
  "event_id": "evt-opaque-1048",
  "event_type": "identity.role_grant.committed",
  "occurred_at": "2026-12-03T04:30:00Z",
  "actor_ref": "principal-opaque-A",
  "workload_ref": "identity-api/prod",
  "approver_ref": "approval-opaque-9",
  "tenant_ref": "tenant-A",
  "action": "role:grant",
  "resource_ref": "principal-opaque-B",
  "decision": "ALLOW",
  "outcome": "COMMITTED",
  "role_ref": "billing-admin",
  "transaction_ref": "tx-opaque-200",
  "policy_revision": "policy-42",
  "correlation_id": "req-server-opaque-99"
}
```

Even `role_ref` or `tenant_ref` may be sensitive; protect per audit policy. App-generated `occurred_at` is not self-authenticating; `ingested_at` records only when the sink received the event, not when the action happened.

## 10. Three Event Categories Never to Conflate

### Request / Intent

```text
role_grant.requested:
  caller requested granting a role
  neither permission nor success proven
```

### Authorization Decision

```text
role_grant.decision:
  policy returned ALLOW / DENY / INDETERMINATE
  transaction commit not yet proven
```

### Business Outcome

```text
role_grant.committed:
  role grant persisted in authoritative source
  event must link to commit or reconciliation proof
```

When a transaction rolls back, **never emit `committed`**. Emit `attempt.failed` or `authorization.denied` on a dedicated audit path to track unauthorized probes. When the sink is down, enforce dedicated durability policies for mandatory events.

### What If DB Commits Yet the Client Times Out?

The app may not know whether the commit succeeded. Never emit a new `FAILED` event solely from a timeout. **Query transaction/idempotency state**, reconcile the outbox, and return **UNKNOWN / RETRY_WITH_SAME_IDEMPOTENCY_KEY** per contract, avoiding double role grants or double charges.

## 11. Separation via Database Privileges

The PostgreSQL snippet below illustrates **permission intent**, not a complete migration. It assumes schemas/tables exist under a dedicated owner role. Production must also audit default grants, functions, sequences, role inheritance, RLS, connection pools, and migration workflows.

### Separating Workload Roles

```sql
-- PostgreSQL PSEUDOCODE; adapt schema/table names per application.
-- Only authorized administrators execute DDL in controlled workflows.

CREATE ROLE application_writer NOLOGIN;
CREATE ROLE outbox_relay_reader NOLOGIN;
CREATE ROLE audit_ingestor NOLOGIN;
CREATE ROLE audit_scoped_reader NOLOGIN;

-- Never let PUBLIC or app roles govern the audit schema.
REVOKE ALL ON SCHEMA evidence FROM PUBLIC;
REVOKE ALL ON SCHEMA evidence FROM application_writer;

GRANT USAGE ON SCHEMA business TO application_writer;
GRANT SELECT, INSERT, UPDATE ON business.role_grants
    TO application_writer;

-- Application may APPEND outbox inside business transactions.
GRANT INSERT ON business.audit_outbox TO application_writer;
REVOKE UPDATE, DELETE, TRUNCATE ON business.audit_outbox
    FROM application_writer;

-- Relay reads outbox under a separate identity; never updates business rows.
GRANT USAGE ON SCHEMA business TO outbox_relay_reader;
GRANT SELECT ON business.audit_outbox TO outbox_relay_reader;

-- Sink writer appends only; never updates/deletes history.
GRANT USAGE ON SCHEMA evidence TO audit_ingestor;
GRANT INSERT ON evidence.audit_events TO audit_ingestor;
REVOKE UPDATE, DELETE, TRUNCATE ON evidence.audit_events
    FROM audit_ingestor;

-- Readers select only; production needs scoped views/RLS/query services.
GRANT USAGE ON SCHEMA evidence TO audit_scoped_reader;
GRANT SELECT ON evidence.audit_events TO audit_scoped_reader;
REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON evidence.audit_events
    FROM audit_scoped_reader;
```

### Interpreting the Privilege Model Correctly

- `application_writer` **lacks** `UPDATE/DELETE` on accepted audit records.
- `audit_ingestor` **lacks** `UPDATE` on `business.role_grants`.
- The relay reads the outbox without holding app-writer rights.
- Neither the app nor the ingestor receives `CREATE` on the audit schema.
- Actual login accounts receive **only required roles**; never assign both `application_writer` and `audit_ingestor` to the same principal.

### Critical Limitations

1. SQL `REVOKE` revokes only matching explicit grants; it **does not clear inherited roles, ownership, or superuser status**. Audit effective privileges.
2. `application_writer` may hold broad UPDATE rights on `business.role_grants`; **object-level authorization** and row-level checks remain necessary.
3. `audit_scoped_reader` has full-table SELECT in this snippet; multi-tenant SaaS must enforce **tested scoped query services, views, or RLS**, never granting full-table SELECT to support.
4. Tables using sequences/identities need appropriate sequence grants for INSERT; never grant excessive permissions as a quick fix.
5. Outboxes need delivery/checkpoint tracking. Avoid letting the relay UPDATE/DELETE outbox rows for convenience; use a **separate checkpoint table** owned by the relay role plus a policy-driven retention janitor.
6. Migration/DBA owners can still ALTER/DROP; DB-only separation cannot stop owners/superusers.
7. Review `SECURITY DEFINER` stored procedures, triggers, views, connection pooling, and role switching for escalation paths.
8. When using an external audit store, same-DB `GRANT`s represent only **local privilege hygiene**, not maximum tamper resistance.

**Mandatory testing:** connect using each real runtime credential and attempt forbidden operations—never rely solely on reading migration scripts.

## 12. Designing Outbox and Audit Store to Avoid Overlapping Rights

Suggested schema layout:

```sql
-- Conceptual structure, not complete production DDL.
CREATE TABLE business.audit_outbox (
    event_id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    source_ref TEXT NOT NULL,
    business_ref TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE evidence.audit_events (
    event_id UUID PRIMARY KEY,
    source_ref TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    payload_digest TEXT NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Production additions:

- Composite uniqueness `(source_ref, event_id)` if IDs are unique only **per source**.
- Per-event-type schema validators bounding sizes and sensitive fields.
- Producer identity verified via mTLS/workload identity and stamped by trusted layers, **never treating payload `source_ref` as proof**.
- Separate delivery checkpoint table with retry/backoff.
- Correction events **append new events** referencing old ones; never UPDATE history.
- Memory/index/retention caps preventing event-flood DoS.
- Protected audit-store schema migrations and policies.
- Partitioning by retention/tenant/event class per policy without ad-hoc deletion.

### Why Not Let the App UPDATE Outbox Rows to Mark `delivered`?

Technically possible, yet **opens a path to hide unsent events** if the app is compromised. Separating relay checkpoints prevents the app from altering delivery state. If row updates are chosen for performance, explicitly document effective permissions, triggers/constraints, and residual risks instead of calling the outbox append-only.

### Why Not Treat the Outbox as the Final Audit Log?

Because the application and DBA share the same transaction domain and may manipulate the outbox. Stronger separation puts **audit storage under an ingestor with isolated privileges**, retention/tamper controls, and gap reconciliation against authoritative sources.

## 13. Python Illustration: App Writer Only Appends Outbox Inside Transaction

The Python-style snippet below is **architectural pseudocode**. Dependencies like `AuthorizationService`, `BusinessTransaction`, `OutboxPayload`, and DB adapters must be implemented with real IAM and constraints.

```python
from dataclasses import dataclass
from enum import Enum
from uuid import uuid4


class Decision(Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    INDETERMINATE = "INDETERMINATE"


@dataclass(frozen=True)
class VerifiedActor:
    subject_ref: str
    tenant_ref: str


@dataclass(frozen=True)
class RoleGrantRequest:
    target_ref: str
    role_ref: str
    expected_version: int


def grant_role(
    *,
    actor: VerifiedActor,
    request: RoleGrantRequest,
    policy,
    transaction_factory,
    denied_audit,
):
    # Actor must be constructed by a trusted verifier,
    # never from client-supplied JSON or headers.
    decision = policy.decide(
        actor=actor,
        action="role:grant",
        target=request.target_ref,
        role=request.role_ref,
    )

    if decision is not Decision.ALLOW:
        denied_audit.record_attempt(
            actor_ref=actor.subject_ref,
            action="role:grant",
            decision=decision.value,
            # No raw credentials or full request.
        )
        raise ForbiddenOrUnavailable()

    event_id = str(uuid4())
    with transaction_factory() as tx:
        # Lock/CAS metadata and verify permission invariants after reading
        # authoritative state; never trust client-asserted versions.
        target = tx.load_target_for_update(request.target_ref)
        tx.require_same_tenant(actor.tenant_ref, target.tenant_ref)
        tx.require_version(target, request.expected_version)
        tx.require_grant_allowed(actor, target, request.role_ref)

        tx.insert_role_grant(
            actor_ref=actor.subject_ref,
            target_ref=target.id,
            role_ref=request.role_ref,
        )
        tx.append_outbox({
            "event_id": event_id,
            "schema_version": "security.audit.v1",
            "event_type": "identity.role_grant.committed",
            "actor_ref": actor.subject_ref,
            "tenant_ref": target.tenant_ref,
            "resource_ref": target.id,
            "role_ref": request.role_ref,
            "action": "role:grant",
            "outcome": "COMMITTED",
            "source_ref": "identity-api/prod",
        })
        # Context manager must commit atomically or roll back everything.

    return {"result": "COMMITTED", "event_id": event_id}
```

### Why This Beats Direct Audit Write Followed by DB Update

- Role grant and outbox event live **inside one transaction**.
- App lacks credentials to write directly to the audit store.
- Events carry minimal references/states without raw secrets.
- On rollback, no `COMMITTED` outbox event commits.
- Action/outcome fields carry clear semantics instead of `logger.info(str(request))`.

### Limitations Not to Overlook

1. `VerifiedActor` is just a dataclass; it **does not self-verify identity**.
2. Policy checks before a transaction can go stale; `require_grant_allowed` after locking reduces races, yet production needs explicit consistency and policy-version semantics.
3. If `denied_audit` loses connectivity, define dedicated denial/attempt handling instead of silently ignoring all cases.
4. Generating a fresh `event_id` on every call requires an **idempotency key/transaction registry** to resolve timeout retries to the same logical operation without duplicate grants.
5. `COMMITTED` in the outbox reflects local transaction intent; shipping to the audit sink happens later. Never treat `event_id` as proof the audit sink already persisted it.
6. App-constructed payloads can still lie if the app is compromised; independent DB triggers/CDC or secondary sources are needed.
7. `tx.require_same_tenant` is an interface placeholder requiring authoritative metadata and DB/IAM enforcement.
8. This sample omits retention, reader isolation, cryptographic integrity, and bypass paths.

## 14. Python Illustration: Relay and Ingestor Under Separate Identities

The relay must **read committed outbox rows**, ship events with stable IDs, and advance checkpoints only after contract-compliant sink acknowledgement.

```python
# PSEUDOCODE; DO NOT USE DIRECTLY IN PRODUCTION.

def relay_outbox_batch(outbox_reader, audit_client, checkpoint_store):
    for row in outbox_reader.read_after_checkpoint(limit=100):
        # Read from committed outbox; never let messages assert new actors.
        normalized = validate_event_schema(row.payload_json)

        # Audit client must use separate relay/ingestor identity.
        # Return may indicate newly-appended or already-exists-same-content.
        result = audit_client.append_idempotently(
            source_ref=row.source_ref,
            event_id=row.event_id,
            payload=normalized,
        )

        if result in {"APPENDED", "EXISTS_SAME_DIGEST"}:
            checkpoint_store.mark_delivered(
                source_ref=row.source_ref,
                event_id=row.event_id,
            )
        elif result == "EXISTS_DIFFERENT_DIGEST":
            raise SecurityInvariantViolation("EVENT_ID_CONTENT_CONFLICT")
        else:
            raise RetryableAuditDeliveryFailure()


def append_in_audit_store(event, authenticated_source, store):
    # authenticated_source supplied by transport verifier.
    if not source_is_allowed(authenticated_source, event["event_type"]):
        raise UnauthorizedAuditSource()

    safe = validate_and_minimize(event)
    return store.insert_if_absent_or_compare_digest(
        source=authenticated_source,
        event_id=safe["event_id"],
        payload=safe,
    )
```

### Three Vital Conditions

- **Idempotent append:** identical `(source, event_id)` and content may arrive repeatedly without creating duplicate evidence; **matching ID with differing content** must alert, never silently drop.
- **Proper checkpointing:** update only after sink commit (or valid receipt); if the relay crashes between append and checkpoint, retry deduplicates safely at the ingestor.
- **Monitor backlogs:** track unsent counts, oldest event age, retries, DLQ/poison events, and authorized repair procedures.

### Ordering Problem

Never infer **global order** across multiple services from producer timestamps. If intra-stream order is needed, require **authoritative source sequences**, transaction/commit positions, or formal sequencing protocols. Global total order does not arise merely from sharing a table.

### The "Exactly Once" Myth

Never claim end-to-end exactly once across networks, DBs, brokers, and independent audit sinks. You can achieve **effectively-once observable appends** within one sink via unique constraints and deduplication, while producers and transports still retry. State exact guarantees and test failures between every step.

## 15. Reads and Denials: Not Every Audit Event Flows Through the Business Outbox

**Read operations** typically perform no business DB writes. **DENY** decisions usually create no business transaction. Relying solely on business-mutation outboxes misses:

- Failed logins and credential stuffing.
- Sensitive record reads.
- File downloads or signed URL issuances.
- Scoped search/index queries.
- Denied privilege-grant attempts.
- Direct storage accesses bypassing APIs.
- Usage of revoked credentials.
- Infrastructure config changes outside the business DB.

### Complementary Architecture

```mermaid
flowchart LR
    CL["Client"] --> AUTH["Authn/Authz boundary"]
    AUTH -->|"Decision outcome"| SEC["Protected security event producer"]
    AUTH -->|"ALLOW + resource scope"| READ["Business read path"]
    READ -->|"Storage access"| OBJ[("Private object storage")]
    OBJ -.->|"Provider access evidence"| LOG["Independent access source"]
    SEC --> ING["Audit ingestor"]
    LOG --> ING
    ING --> AUD[("Audit store")]
```

**Principle:** events emitted by PDP/PEP or storage need verified source identities, clear semantics, and **must not claim "download completed" merely from `ALLOW`**. Streaming responses can abort mid-transfer; emit only what the system genuinely observed.

### When Mandatory Audit Paths Are Unavailable

If reading sensitive records requires **durable access evidence prior to releasing bytes**, designs can write a durable record to a separate store beforehand. If impossible, reject or degrade per policy.

Never apply unconditional "fail closed" to trivial telemetry like health checks unless required; conversely, **never drop mandatory audits and still claim complete proof**.

## 16. Protecting Identity Provenance, Approvals, and Delegation

Audit events are useful only when separating who **requested**, who **executed**, who **approved**, and who is the **effective subject**.

### Example: Administrator via Automation

```text
Human operator A:
  Initiates privilege change in admin system

Approver B:
  Approves under separation-of-duties workflow

Automation workload C:
  Executes using separate workload identity

Affected subject D:
  Receives new role

Audit must record:
  actor_ref=A
  approver_ref=B
  workload_ref=C
  target_ref=D
  action=role:grant
  outcome=COMMITTED/FAILED/UNKNOWN
```

Logging only `actor=service-admin` leaves investigators blind to the responsible human. Trusting client-supplied `X-Actor-Id` lets attackers forge attribution.

### Under Delegation

Record grantor, grantee, scope, expiration, effective principal, approver where applicable, policy, and outcome. Never log raw bearer credentials or delegation tokens. **Holding a delegation** does not grant arbitrary resource rights: still verify action/resource/context.

### Break-Glass

Emergency operations require:

- Verified individual identity, avoiding shared accounts whenever possible.
- Purpose, scope, duration, and appropriate approvals.
- Auditing shipped outside channels the user can erase.
- Post-incident privilege revocation and review.
- Preventing break-glass operators from deleting evidence of their own usage.

## 17. Append-Only and Tamper-Evident Are Not the Same Concept

**Append-only** means ordinary interfaces/roles can only add events without editing or deleting accepted ones. It does not prevent admins, owners, backup operators, or infrastructure controllers from tampering.

**Tamper-evident** means post-write edits are detectable via digests, hash chains, signatures, external anchors, or equivalents.

**Tamper-proof** is an exceptionally strong claim, usually inappropriate unless the entire threat model, admin rights, physical access, key security, and retained copies are proven.

### Simple Hash Chain

```text
event_1:
  h1 = H(domain || canonical(event_1) || h0)

event_2:
  h2 = H(domain || canonical(event_2) || h1)

event_3:
  h3 = H(domain || canonical(event_3) || h2)
```

If `event_2` changes while `h3` and a trusted anchor reside outside the attacker's control, chain verification catches the discrepancy.

### Limitations Not to Overlook

- If an attacker can **rewrite events, the whole chain, and the anchor**, hash chains alone fail.
- If the producer is compromised, fabricated events still hash and sign cleanly.
- If the attacker **skips emitting events upfront**, hash chains cannot prove unobserved actions never happened.
- If signing keys leak, newly signed evidence loses designed trustworthiness.
- Canonical serialization, versioning, key rotation, ordering, and partitioning must be standardized.
- External anchoring, timestamping, or signing strengthen verifiability at operational/retention cost.
- Late/out-of-order valid events need explicit sequence rules; never hash blindly in arrival order and claim execution order.

### Independent Evidence

To detect app-level omissions or forgeries, **reconcile** against:

- DB transaction logs/CDC or privileged triggers.
- IAM/IdP change logs.
- Storage access/management events.
- KMS usage records.
- Payment provider receipts.
- Service-to-service gateway events.
- Policy decision logs from independent components.

Each source needs a separate trust boundary. **Multiple sources sharing the same credentials or admin domain** do not provide true independence.

## 18. Error Handling: When the Audit Sink Is Unavailable, What Should the Business Do?

This decision balances **confidentiality, integrity, availability, and accountability**. No single rule fits all events.

| Operation Type | When Sink Is Unavailable | Principle |
| --- | --- | --- |
| Routine metrics/diagnostics | May sample/drop per policy | Never dump raw data to fallbacks |
| Public data reads | May proceed if audit not mandatory | Avoid senseless availability outages |
| Failed logins | Maintain abuse counters/detections | Avoid losing attack signals uncontrollably |
| Granting admin roles | Require durable evidence with commit or reject | No silent privilege grants |
| Changing trust anchors/KMS policies | Require approvals and durable auditing | No admin bypass paths |
| Accessing ultra-sensitive records | Policy may mandate durable access records | Avoid releasing bytes before learning audit failed |
| External payment side effects | Idempotency and receipts/reconciliation essential | Never assume FAILED when outcome is UNKNOWN |
| Audit ingestor overload | Backpressure, retries, bounded buffers | Never flush raw sensitive data freely |
| Audit verifier alert | Isolate, investigate, halt sensitive actions if needed | Never alter history to look clean |

### Distinguish Two Failures

1. **Business DB unavailable:** neither role grants nor outbox rows can commit.
2. **Audit sink unavailable while business DB works:** transaction/outbox commits and the relay ships later.

Case 2 satisfies **local durable evidence in the outbox** under some policies, yet **cannot satisfy designs/contracts requiring independent audit store confirmation prior to action**.

### Never Fail Open

```text
Wrong:
  audit_client.append(event) throws
  -> "skip audit to avoid errors"
  -> grant admin role and return SUCCESS

Right in principle:
  Determine whether durable evidence is mandatory
  -> use approved outbox/independent buffer if sufficient
  -> otherwise stop/reject action
  -> preserve authorization checks and accurate outcome
```

Define **failure policies before incidents**, never leaving on-call staff to invent unapproved bypasses ad hoc.

## 19. Races, Transactions, Replays, and Event Consistency

### Case 1: App Writes Business First, Audit Second

```text
UPDATE role_grants COMMIT
process crashes
INSERT audit_events never ran

Result: privilege changed without audit.
```

**Solution** within one DB transaction: outbox or verified durable triggers. Across separate DBs, rely on relays and reconciliation.

### Case 2: Audit First, Business Second

```text
audit write: role_grant.committed
business transaction: ROLLBACK

Result: audit claims committed while role was never granted.
```

**Solution:** separate `requested` or `decision` from `committed`; bind outcomes to actual commits.

### Case 3: Relay Times Out After Sink Commits

```text
Relay -> audit sink: append E1
Sink commits E1
ACK lost
Relay resends E1

Desired result:
  E1 appears once as a logical event;
  duplicate recognized without dropping other events.
```

### Case 4: Same Event ID, Different Payload

Never treat differing payloads sharing one ID as a benign duplicate. **Ingestors must alert and never silently overwrite.** Enforce source namespaces and payload digests/canonical checks per policy.

### Case 5: Ordering Affecting Privileges

```text
grant G1 COMMITTED
revoke G1 COMMITTED

Revoke event reaches sink before grant via a different relay route.
```

Concluding "privilege remains active" from ingestion order is wrong. Rely on **authoritative state/transaction versions**, per-stream event sequences, and reconciliation instead of arrival time.

### Case 6: Unbounded Outbox Backlog

During prolonged sink outages, growing outboxes can fill the business DB and trigger outages. Enforce **size budgets, age alarms, retry policies, bounded admission, and capacity plans**. Never delete unsent mandatory outbox events to "free space"; throttle or pause sensitive mutations instead.

## 20. Separating Privileges Within the Same Database

Some teams place business and audit tables in the same PostgreSQL instance for transactional convenience. This can **fit certain threat models** provided its limits are documented.

### What It Typically Achieves

- SQL injection using **application credentials** cannot UPDATE/DELETE evidence tables if grants are enforced.
- Audit ingestion cannot UPDATE `role_grants`.
- Local atomicity via transaction/outbox or triggers works cleanly.
- DBAs manage backups and replication in one platform.

### What It Fails to Achieve

- Compromised DB superusers/owners can edit both business and audit data.
- Shared failure domain (DB outage or disk corruption).
- Anyone holding DDL/migration rights can drop triggers or alter schemas.
- Restoring an older backup loses recent events without an independent sink.
- If app processes pool connections under an admin role, separation exists on paper only.

### When Stronger Separation Is Needed

Use an **audit store across a more independent boundary** with dedicated backups, retention, and keys when defending against:

- Compromised application services or deployment pipelines.
- Over-privileged business DB administrators.
- Regional storage/disk corruption.
- Investigating incidents on a compromised business system.
- Requirements to reconcile against evidence independent of the suspected source.

**No single boundary eliminates every insider threat.** Document assumed attacker capabilities and who could still erase evidence.

## 21. Audit Queries and Reader Authorization

A common mistake separates write permissions while letting every developer read all audits because "it's just metadata."

Events can expose:

- User/staff identities and activity histories.
- Privileged role names or approval chains.
- Tenant/resource references linking to sensitive records.
- Locations, IP addresses, or device metadata per policy.
- Operational security details useful for attacker reconnaissance.

### Reader Authorization Principles

1. **Purpose-based access:** SOC, auditors, support, and service owners have distinct needs.
2. **Tenant/incident scoping:** tenant A support queries never return tenant B events.
3. **Field minimization:** not everyone needs actor IPs, approvers, or sensitive attributes.
4. **JIT/break-glass:** broad investigative access requires TTL, approval, and evidence.
5. **Audit the auditor:** audit queries, downloads, and exports emit records on an isolated channel.
6. **Export controls:** restrict bulk exports, laptop downloads, or external transfers.
7. **Retention:** governed by purpose, policy, and obligations—never kept forever blindly.
8. **Never return raw audit records in unauthenticated HTTP debug responses**.

If an audit API uses an all-SELECT account and **filters tenants only in the UI**, attackers bypass it via direct API calls. Enforce server-side authorization, DB roles/RLS/views where appropriate, and negative tests.

## 22. Privacy: Useful Audits Without Becoming a Hoard of Excess Data

**Accountability never means logging full requests/responses.** Logs holding passwords, OTPs, or tokens create new breach paths even when labeled "audit."

### Replacement Patterns

| Need | Avoid Logging | Minimal Record |
| --- | --- | --- |
| Failed login | Password/OTP, full body | Target principal ref if policy allows, reason code, source category |
| Role change | Access token, full user profile | Actor/approver/workload/role/target/action/outcome |
| Document download | Raw PDF, signed URL | Object ref, actor, action, access result |
| Invoice edit | Entire old/new row | Field class, resource/version, commit ref; separate details per policy |
| Payment | Card data/CVV | Payment ref, operation, provider outcome code |
| Policy failure | Exception carrying secrets | `POLICY_UNAVAILABLE`, policy version, request ID |
| KMS usage | Private key and plaintext payload | Key ref/version, operation type, decision |
| Incident/break-glass | Credentials or forensic dumps | Approval, scope, start/end, action, evidence reference |

### Can Actors Be Pseudonymized?

Yes, when compatible with purpose and reconciliation. Yet stable pseudonymous IDs still allow behavioral linking or re-identification with auxiliary metadata. Protect mapping tables, access, and retention. Never run plain SHA over emails and claim anonymity.

### Side Channels

App logs, reverse-proxy access logs, ORM slow-query logs, traces, metrics, queues, DLQs, and incident exports may retain fields excluded from audit schemas. **Review the whole pipeline**; separating audit writers alone will not seal other leaks.

## 23. Retention and Deleting Evidence: Append-Only Does Not Mean Forever

**Append-only during normal writes** and **policy-driven retention cleanup** must coexist.

- Business apps cannot delete audit events arbitrarily.
- Audit ingestors cannot alter historical events upon caller request.
- Retention services may delete, anonymize, or archive expired events under separate privileges and workflows.
- Legal holds or active investigations alter eligibility per applicable rules.
- Retention runs and retention-policy edits must themselves emit appropriate evidence.
- Backups, snapshots, and exports of the audit store need separate lifecycles and permissions.
- Events purged from search indexes may still linger in backups or archives.

### Illustrative Retention Lifecycle

```text
Event ingestion:
  append_only -> active searchable retention -> archive if required
  -> retention eligibility review
  -> approved lifecycle operation
  -> deletion/anonymization evidence under separate policy

Never permitted:
  application_writer -> DELETE audit_events WHERE actor = current_admin
```

**Never apply one arbitrary day count across every product.** Classify evidentiary needs, personal data, customer contracts, laws/regulations, and event categories upfront.

## 24. Integrity, Ordering, and Verifiability During Recovery

After DB restores or incidents, prevent **resurrecting old privileges while losing newer audits**.

### Scenario

```text
10:00 Business DB snapshot B
10:08 User A's admin role is revoked; audit event R1 recorded
10:12 Primary fails; team restores business DB to 10:00
10:20 Audit store still holds R1
```

If restoring business DB reinstates A's admin role from 10:00 while the audit store proves revocation at 10:08, the system is **unsafe** even though the restore succeeded cleanly.

### Recovery Requirements

- Reconcile policies, roles, and revocations against **current authoritative sources**; never blindly trust stale snapshots.
- Check committed outbox events near recovery point, ingested audits, and relay checkpoints.
- Prevent relays from re-emitting events with fresh IDs that look like second independent changes.
- Verify backup integrity, source provenance, and key trust.
- Check event gaps and sequence/commit refs; mark `UNKNOWN` rather than inventing timestamps.
- Never delete audits to "match" restored business state.
- Rebuild derived permission caches/views whenever staleness is possible.
- Restore traffic behind security gates and negative authz tests before opening full access.

### Recovery Domain Independence

If one compromised account can delete both business and audit backups, separation is weak. Evaluate cross-region/offline storage, snapshot/restore rights, deletion locks, and key escrow/recovery—without claiming "in another region means uneditable."

## 25. Detecting Missing or Altered Events

A healthy audit system does more than store events; it **detects gaps**.

### Gap Types

| Gap | Possible Cause | Reconciliation Direction |
| --- | --- | --- |
| Business row changed, no outbox | API/trigger bypass, admin DB edit | DB changes/CDC, privileged audits |
| Outbox exists, sink missing | Relay backlog, bad filter, permissions | Outbox-to-sink reconciliation |
| Sink has event, business row gone | Restore, compensation, data correction | Source version/transaction history |
| Duplicate IDs | Retries, collisions, replays | Unique constraints + payload digests |
| Same ID, changed payload | Tampering or producer bug | Integrity alert; never silently overwrite |
| Event sequence skips | Lost events, partition issues, sampling | Check source sequences and retention |
| Untrusted actor | Client-supplied identity or shared account | Verify source/identity chain |
| Rising ingest lag | Overloaded sink/queue | Capacity, retries, throttling |
| Signature/anchor mismatch | Tampering, key/config mismatch | Independent verification and incident |

### Periodic Reconciliation Pattern

```text
For each critical business change within review window:
  find transaction/outbox event and authoritative state
  verify event exists or is in a bounded delivery backlog
  verify source identity and stable event_id
  verify audit sink accepted identical event
  report gaps, duplicates and mismatches
  raise incident when invariant cannot be demonstrated
```

**Limitation:** if an attacker can alter DB state, outbox, and every reconciliation source simultaneously, internal reconciliation misses it. Strengthen threat models and independent sources as risk demands.

## 26. Monitoring and SLOs for the Audit Pipeline

Measure both **business availability** and **evidence availability** so audit pipelines never die silently.

| Metric | Reflects | Action When Degraded |
| --- | --- | --- |
| Outbox oldest age | Longest delay of unsent events | Inspect relay/sink/dependencies |
| Outbox pending count/bytes | Backlog and DB-full risk | Backpressure, capacity, degraded policy |
| Ingestion success/errors | How sink handles incoming events | Alert, retry, check source IAM |
| Duplicate counts | Retry/idempotency activity | Separate expected retries from anomalies |
| ID-content conflicts | Same ID, differing payloads | Security alert; preserve evidence |
| Integrity verifier failures | Hash/anchor/manifest drift | Halt trust conclusions, investigate |
| Critical event coverage | Mandatory actions have evidence? | Reconciliation and route coverage checks |
| Unauthorized audit mutations | IAM/DB permission anomalies | Incident response and isolate rights |
| Audit query/export activity | Who reads/exports evidence | Investigate privilege abuse |
| Relay decision latency | Impact on service latency? | Tune connections/timeouts |
| Storage retention progress | Expired events handled lawfully | Prevent unbounded accumulation |
| Cross-tenant query denials | Reader guards enforcing boundaries? | Alert on probing indicators |
| Signed/anchored batch freshness | Are anchors still updating? | Check outages or key issues |

### Classify Mandatory Security Events

Never put per-request IDs into **metric labels** or raw tokens into debug logs; use aggregated labels by action class, source, result, environment, and policy version. Incident logs must separate **evidence records** from **debug payloads** by sensitivity.

### Suggested SLOs

Define organization-specific targets such as:

- Privileged role changes never commit without durable evidence per contract.
- Critical events reach the audit store within an approved latency budget with breach alerts.
- Sensitive audit queries/exports have accountable principals and matching audit events.
- Direct and indirect paths for every critical event type pass coverage verification.

Never pick arbitrary minute/second targets as universal guarantees; validate against load tests, RTO/RPO, ops reality, and risk.

## 27. Threat Model: Separating Audit Writer and Application Writer

Analyze **who can change what** when any single component is compromised.

### Questions to Answer

1. Can someone holding **application credentials** UPDATE/DELETE audits?
2. Can a compromised app process **drop events by skipping audit calls**? Do DB triggers, CDC, or independent sources catch it?
3. Can someone holding **audit ingestor credentials** UPDATE `role_grants` or DELETE audits?
4. Can a **DB owner/superuser** DROP triggers, edit tables, or disable CDC? Are there separate controls/audits?
5. Who can **rotate/revoke audit signing keys**, shorten retention, or delete backups?
6. Do actor/approver/tenant fields originate from verified boundaries?
7. Can relays drop, reorder, or alter payloads undetected?
8. Can the application spoof the audit ingestor's source identity or call admin endpoints?
9. Can log events leak secrets or inject fake lines misleading investigators?
10. When the sink fails, does the app flip to **allow-all** or commit privilege edits un-evidenced?
11. Can **audit exports** be abused to pull other tenants' history?
12. Do backup restores drop events/revocations or distort outcomes?

### Threat Matrix

| ID | Asset / Path | Threat | Control / Reconciliation |
| --- | --- | --- | --- |
| T01 | App DB role → audit store | App erases events | DB grants, separate identity/store |
| T02 | App → outbox | Omitted/forged events | Commit coupling + DB-level reconciliation |
| T03 | Audit writer → business DB | Unauthorized role edits | No business writes, scoped IAM |
| T04 | Relay → audit sink | Payload edited in transit | Authenticated source, digests, schema, integrity checks |
| T05 | DB owner → triggers | Disables auditing during edits | Privileged DDL audits, independent sources, SoD |
| T06 | Admin → retention | Erases own incident evidence | Separate retention authority, approvals, audits |
| T07 | Client → actor field | Spoofs actor/approver | Verified identity/delegation boundaries |
| T08 | App commit → network fail | Business commit misses sink | Outbox + backlog + failure policies |
| T09 | Relay ACK lost | Duplicate events | Stable event IDs, digest deduplication |
| T10 | Retry same event ID, altered bytes | Silent tampering | Reject/alert ID-content conflicts |
| T11 | Cross-tenant audit read | Exposes another tenant's activity | Query API authz, field minimization |
| T12 | Raw request in event | Credential/PII exposure | Schema allowlists, canary tests |
| T13 | Audit sink outage | Silent privilege grants | Durable evidence policy, degraded modes |
| T14 | Huge outbox backlog | DB fills, availability loss | Size/age budgets, throttling |
| T15 | Event arrival mismatch | Misread revoke/grant order | Authoritative versions/sequences/reconciliation |
| T16 | Backup restore | Resurrects revoked roles | Independent revocation journal, recovery gates |
| T17 | Break-glass compromise | Mutates state and wipes logs | Separate approval, TTL, evidence boundary |
| T18 | Audit key compromise | Forges signed records | Scoped keys, rotation, external anchors |
| T19 | Storage/admin compromise | Deletes evidence copies | Separate failure/admin domains, immutable retention |
| T20 | Alternate API/worker path | Missing audit events | Complete mediation, storage/provider logs |
| T21 | Log injection | Forged audit lines | Structured schemas, escaping, safe viewers |
| T22 | CDC/triggers disabled | Coverage blind spot | DDL alerts, DB activity audits, reconciliation |

**Defense in depth** means if the app is compromised, accepted sink records resist alteration; if the app skips emission, DB/IdP/provider sources expose the gap; if the sink fails, backlogs and fail policies bound evidence loss. No single control solves all three.

## 28. Positive/Negative and Fault-Injection Test Matrix

Run tests using **real per-workload credentials in isolated test environments** with synthetic tenants/identities/secrets. Never use real customer data in tests.

| ID | Scenario | Expected Result | Evidence |
| --- | --- | --- | --- |
| A01 | App writer INSERTs valid business row | Commits per permissions | Business DB |
| A02 | App writer UPDATEs audit record | Denied | Effective DB permissions |
| A03 | App writer DELETE/TRUNCATEs audit | Denied | DB/IAM error and intact audit |
| A04 | App writer ALTERs audit schema | Denied | DDL privilege test |
| A05 | Audit writer UPDATEs `role_grants` | Denied | Business DB permissions |
| A06 | Audit reader INSERT/DELETEs event | Denied | Audit DB permissions |
| A07 | App holds unexpected role membership | No inherited admin rights | Role audit |
| A08 | Shared connection pool misconfigured as superuser | Test FAILS flagging privilege drift | Runtime credentials |
| A09 | Valid role grant + outbox in same tx | Both commit; accurate event | Business/outbox |
| A10 | Transaction rolls back mid-operation | No role grant, no `committed` outbox | DB transaction |
| A11 | Direct SQL update bypasses API | Trigger/CDC catches or logs finding | Independent DB evidence |
| A12 | App simulated skipping audit call | Coverage/reconciliation flags gap | Outbox/DB comparator |
| A13 | PDP DENYs role grant | No grant; decision event matches policy | Policy + DB + audit |
| A14 | PDP times out | No role grant per fail-secure | DB, outbox, API |
| A15 | Audit sink down after DB commit | Outbox survives, relay retries, backlog alarms | Outbox/metrics |
| A16 | Mandatory audit non-durable | Sensitive action rejected/deferred per policy | Side effects |
| A17 | Relay crashes after sink append before checkpoint | One logical event, zero lost events | Sink unique ID + checkpoint |
| A18 | Two relays send identical event | Safe deduplication per semantics | Concurrent ingestion |
| A19 | Same event ID, differing payload | Rejected/alerted, never overwritten | Conflict audit |
| A20 | Expired/poison outbox event | Routed to DLQ/review, never silently dropped | Alerts and evidence |
| A21 | Out-of-order grant/revoke arrivals | Reconciled via authoritative version | Identity state/audit |
| A22 | App spoofs `actor_ref` from client header | Verified identity applied accurately | Verifier + audit |
| A23 | Human→workload delegation | Actor/workload/approver distinguished | Event schema |
| A24 | Tenant A audit reader queries B | Zero B records returned | Query API, DB/RLS |
| A25 | Support exports full tenant audits | Requires approval, scope, and export audit | IAM/query logs |
| A26 | Raw bearer canary in request/exception | Canary absent from audit/log sinks | E2E canary test |
| A27 | CRLF/control chars in error | Cannot forge separate event | Serializer/viewer |
| A28 | DB restored to pre-revocation snapshot | Revocation remains effective | IAM/revocation/sources |
| A29 | Event tampered in test store | Integrity verifier catches | Anchor/hash report |
| A30 | Event and local hash altered, external anchor intact | Detected | Independent anchor |
| A31 | App credentials try deleting audit backup | Denied | Cloud/IAM |
| A32 | Retention admin deletes prematurely | Denied/audited | Lifecycle controls |
| A33 | DB admin disables trigger | Independent privileged DDL evidence recorded | Platform audit |
| A34 | Audit store full or slow | Backpressure, policy honored, zero raw logs | Load/fault test |
| A35 | Event burst / oversized payload | Schema/size quotas and fairness hold | Ingest metrics |
| A36 | Producer uses wrong token audience | Audit ingestor rejects | Authenticated transport |
| A37 | Revoked event signing key | Rejects unauthorized new records/signatures | Key verification |
| A38 | 100 concurrent writes to one role grant | CAS/idempotency yields accurate outcomes/evidence | DB state, audit events |
| A39 | Timeout retry of identical request | Never spawns unintended extra grants | Idempotency ledger |
| A40 | Audit query fails mid-incident | Never edits evidence to "recover" | Incident runbook |

### Given–When–Then

```text
Given: application_writer holds only business update + outbox insert rights.
When: simulated compromised workload attempts DELETE evidence.audit_events.
Then: DB/storage denies.
And: accepted audit records remain intact.

Given: role grant and outbox event share one transaction.
When: transaction rolls back on version conflict.
Then: no role grant persists.
And: no committed role_grant.committed outbox event exists.

Given: audit sink persisted event E while relay lost the ACK.
When: relay resends E with identical source and event_id.
Then: event is not logically duplicated.
And: if payload differs, integrity error triggers.

Given: DB restored from snapshot predating A's role revocation.
When: API reopens after recovery.
Then: A does not regain old privileges.
And: revocation journal/identity source reconciles independently.
```

## 29. Python pytest Illustration of Privilege Separation and Relay

Below is **test fixture pseudocode**; it will not run verbatim without real test DBs, identities, and sinks. Production verification must also test real IAM/cloud storage rather than fakes alone.

```python
import pytest


def test_application_cannot_mutate_audit_history(
    application_connection, audit_event_fixture
):
    event_id = audit_event_fixture.id

    with pytest.raises(PermissionError):
        application_connection.execute(
            "DELETE FROM evidence.audit_events WHERE event_id = :id",
            {"id": event_id},
        )

    assert audit_event_fixture.still_exists()


def test_audit_writer_cannot_grant_business_role(
    audit_writer_connection
):
    with pytest.raises(PermissionError):
        audit_writer_connection.execute(
            "UPDATE business.role_grants "
            "SET role_ref = 'billing-admin' WHERE id = :id",
            {"id": "test-role-grant"},
        )


def test_committed_role_change_has_outbox(
    app_api, business_db, outbox, verified_admin
):
    response = app_api.grant_role(
        actor=verified_admin,
        target="test-user-A",
        role="billing-reader",
        idempotency_key="test-grant-1",
    )
    assert response.ok
    assert business_db.grant_exists("test-user-A", "billing-reader")
    event = outbox.find_by_operation("test-grant-1")
    assert event["event_type"] == "identity.role_grant.committed"
    assert event["outcome"] == "COMMITTED"


def test_relay_timeout_deduplicates_by_stable_id(
    relay, audit_store, committed_outbox_event
):
    event = committed_outbox_event
    relay.send_and_simulate_lost_ack(event)
    relay.retry_same_event(event)

    records = audit_store.by_source_and_id(
        event.source_ref, event.event_id
    )
    assert len(records) == 1
    assert records[0].digest == event.expected_digest
```

### Why Mocks Alone Are Insufficient

A mock `AuditStore` may reject DELETE while **the production DB role** remains an admin, leaving gaps undetected. Run negative permission tests using **real runtime credentials in isolated sandboxes** against actual DBs, object storage, and retention policies.

Test **alternate paths** too: legacy APIs, cron jobs, migrations, DBA consoles, queue consumers, import scripts, GraphQL, direct storage, and incident tools. One bypass path undermines evidence completeness.

## 30. Incident Drill: Compromised App Writer and Sink Outage

**Simulated scenario:** an execution flaw in the identity API lets an attacker gain application-service privileges, aiming to grant admin rights to a test account and erase tracks.

### Part 1 — Verify Blast Radius

- Which business tables and outbox rights does the app credential hold?
- Can it DELETE/UPDATE the audit store?
- Can it assume the audit ingestor role, read secret vaults, or access KMS signing keys?
- Does it have direct DB/network access to the audit store or backup admin APIs?
- Can it escalate via migrations or stored procedures?
- Can it block all production events by killing the relay?
- Which independent sources record DB, IAM, IdP, and storage changes?
- Who holds permission to query and reconcile that evidence?

### Part 2 — Audit Sink Interrupted

- Do app role-grant commits still persist outbox records?
- How well are policy-required durable evidence rules met?
- How far does the backlog grow before throttling/halting sensitive writes?
- Are on-call staff alerted and equipped to reconcile?
- Upon sink recovery, do relays cause duplicates, reordering, or drops?
- Are event-ID collisions with differing payloads detected?

### Part 3 — Recovery

- Revoke compromised app credentials and rebuild clean runtimes within scope.
- Reconcile role changes and effective privileges against authoritative sources.
- Never reinstate revoked grants during business DB recovery.
- Check integrity and audit gaps across event sources and independent anchors.
- Re-run negative tests proving app cannot delete audits and audit cannot mutate business data.
- Reopen features based on verified evidence, not merely DB health checks.

**Never use real credentials or attempt deleting production data.** Test databases and synthetic events safely validate permissions, failure policies, and gaps.

## 31. Runbook for Evidence Loss or Suspected Audit Tampering

### On Suspected Tampering Alerts

1. **Declare and classify incident**, scoping affected streams and sources.
2. **Constrain privileges** of suspected compromised identities without erasing investigative trails.
3. **Preserve evidence copies** per incident/legal policy without copying out-of-scope raw sensitive data.
4. Inspect DB, cloud IAM, DDL, retention, and key control planes.
5. Reconcile outbox, business DB commits, IdP/DB access logs, storage events, and external anchors.
6. Classify events as PASS, FAIL, or UNKNOWN; never backfill missing history with fabricated events.
7. Apply failure policies: temporarily halt role grants, key rotations, or sensitive exports if mandatory evidence is untrustworthy.
8. Remediate permissions, rotate affected credentials, and verify effective roles.
9. Resume pipelines/relays with proper checkpoints and deduplication; never replay blindly.
10. Document timeline, unknowns, residual risks, owners, tests, and required notifications per policy.

### On Non-Malicious Audit Store Outages

- Distinguish outage from compromise without **assuming clean by default**.
- Track backlog age/count and DB/outbox capacity.
- Activate action-tier degraded policies while preserving authorization.
- Bound retries/backoffs to avoid worsening sink overload.
- Upon recovery, reconcile and verify integrity/retention states.
- Never declare recovery complete while critical event coverage gaps remain.

## 32. Sample ADR: Separating Audit Writer and Application Writer

```yaml
# Illustrative ADR, not a production configuration.
decision_id: ADR-ACCOUNTABILITY-007
title: separate-business-writer-from-audit-writer
status: proposed
context:
  - multi-tenant-saas-with-privileged-role-changes
  - need-independent-evidence-for-sensitive-mutations
  - application-runtime-may-be-compromised
assets:
  - business-role-and-tenant-state
  - authorization-decisions
  - append-only-audit-evidence
  - audit-integrity-and-retention-policy
trust_boundaries:
  - client-to-verified-application
  - application-to-business-db-and-outbox
  - outbox-to-separate-audit-relay
  - relay-to-protected-audit-store
  - audit-store-to-scoped-investigator
invariants:
  - app-writer-cannot-update-or-delete-audit-history
  - audit-writer-cannot-modify-business-state
  - privileged-commits-have-durable-evidence
  - deny-and-unknown-do-not-grant-privilege
  - audit-reader-is-scoped-and-accountable
  - no-raw-credential-or-sensitive-payload-in-events
decisions:
  - runtime-identities-and-db-roles-separated
  - business-transaction-includes-append-only-outbox-event
  - audit-relay-uses-independent-workload-identity
  - audit-ingestor-validates-source-schema-and-event-id
  - sink-inserts-idempotently-and-detects-payload-conflicts
  - independent-evidence-for-bypass-and-privileged-db-changes
  - integrity-verification-and-retention-owned-separately
  - fail-secure-policy-for-mandatory-audited-operations
verification:
  - runtime-role-negative-privilege-tests
  - atomic-business-outbox-transaction-tests
  - sink-failure-and-relay-ack-loss-tests
  - cross-tenant-audit-reader-tests
  - audit-tamper-and-gap-detection-tests
  - restore-revocation-and-backlog-drills
residual_risks:
  - compromised-app-can-omit-or-fabricate-source-events
  - business-dba-can-affect-local-outbox-and-triggers
  - privileged-audit-admin-or-key-compromise
  - delayed-asynchronous-audit-delivery
  - external-side-effects-not-in-the-business-db-transaction
owners:
  - identity-service-owner
  - security-platform-owner
  - database-platform-owner
  - audit-governance-owner
```

### Tradeoffs to Capture in the ADR

- **Latency:** avoid blocking every request on the sink if durable outbox suffices, while accepting eventual ingestion and backlog management.
- **Complexity:** relays, checkpoints, deduplication, source verification, retention, backups, and monitoring all require operations.
- **Fault isolation:** a separate audit store improves resilience against app compromise yet introduces network/service dependencies.
- **Forensic strength:** append-only is an access control; tamper evidence and independent sources are required against high-privilege attackers.
- **Privacy:** records explain actions without retaining raw sensitive data.
- **Retention:** who deletes lawfully at expiry without letting applications erase tracks?
- **Explicit non-goals:** never claim protection against all root/admin compromises or global exactly-once without mechanisms proving it.

## 33. Practice Exercise: Designing Audits for a Role-Change System

**Context:** A SaaS stores role grants in PostgreSQL. The application uses account `saas_admin` holding permissions on both `role_grants` and `audit_events`. Audits log via `logger.info("Grant %s to %s", request.body, user)`; when Redis/PDP fails, the system temporarily returns ALLOW. A queue ships logs to a SIEM lacking stable event IDs; on errors, workers drop messages. Support reads audits across all tenants via an unscoped dashboard. A DBA can disable triggers to alter data and delete logs.

### Tasks

1. **Draw the DFD** covering client, IdP/verifier, API, PDP, business DB, outbox, relay, audit sink, query API, DBA, and backups.
2. **Write at least 10 invariants** for write privileges, attribution, outcome accuracy, audit retention, tenant-scoped reads, and fail-secure behavior.
3. **Design runtime identities:** `app_writer`, `outbox_relay`, `audit_ingestor`, `audit_reader`, `audit_retention`, and admin/approver.
4. **Write the permission matrix** (SQL/IAM) ensuring app writer cannot alter audit history and ingestor cannot alter role grants.
5. **Replace direct logging with structured events** holding actor, workload, approver, target, role, action, decision, outcome, and transaction ID—no raw requests.
6. **Design transaction/outbox:** role grant and event commit together; explain limits for policy DENY and read operations.
7. **Build an idempotent relay:** stable `event_id`, lost ACKs, duplicate publishes, and same-ID/different-payload conflicts.
8. **Design independent sources** catching direct DB updates bypassing the app, e.g., properly scoped DB activity audits or CDC.
9. **Write failure policies:** audit sink outage, DB commit UNKNOWN, backlog full, policy timeouts, and break-glass.
10. **Design 12+ negative tests:** app DELETE audit, ingestor UPDATE role, disabled triggers, cross-tenant audit reads, token canary in events, SQL role inheritance, replays, restores, and audit backup deletion.
11. **Explain why a standalone hash chain cannot defeat an attacker** able to rewrite both events and anchors.
12. **Write an ADR and operational plan** with owners, limits, monitors, retention, and recovery drills.

### Solution Guidance

- **Never make the application credential DB owner** of the audit schema. Use workload identities and explicit grants, auditing role inheritance and stored procedures.
- Persist **business state + outbox** atomically; a separate relay reads the outbox and an ingestor appends schema-validated events to the audit store.
- Audit sinks must block UPDATE/DELETE from apps and ingestors; privileged admins need dedicated workflows.
- Sources verify **actor/approver/workload**; self-asserted app events alone do not prove execution.
- **DENY** and **read access** need dedicated evidence channels rather than relying on write outboxes.
- Audit sink outages must never allow new grants when policy mandates durable evidence.
- Distinguish **event arrived** from **action committed**; test idempotency and reconciliation.
- Assess **derived indexes, privacy, tenant queries, backups, and retention** so audits never become leak vectors.
- Test using **real test workload credentials**, inspecting DB, IAM, storage, and events rather than mocks alone.
- No new role inside the same DB stops every admin compromise; document threat models and independent evidence sources.

## 34. Common Misconceptions

**"Putting audits and business data in two separate tables is enough."** Not if the app uses one role holding UPDATE/DELETE on both.

**"Two services sharing one DB admin credential still count as separation."** No. Splitting application code does not create IAM separation.

**"The outbox is an immutable audit store."** No. The outbox provides local atomic commit coupling; it sits within the DB admin domain and can be altered if permissions are flawed.

**"If the app cannot delete audits, events cannot be missing."** No. A compromised app can omit emitting events or fake fields; independent sources and reconciliation are still needed.

**"Logging `ALLOW` proves the privilege was granted."** False. Policy decisions and transaction commits are separate states.

**"Audit events should log full requests for convenient forensics."** High risk of capturing secrets/PII; use minimal schemas and evidence references.

**"Hash chains make audits unforgeable."** False. If attackers can emit events or alter chains, anchors, or signing keys, chains cannot prove events were genuine.

**"Redis queues guarantee exactly-once delivery."** Never assume universally; specify semantics, ACK-loss tests, deduplication, and business idempotency.

**"When the SIEM goes down, disable auditing briefly to preserve uptime."** Acceptable only per risk-tiered policy for non-critical actions; un-evidenced privileged grants may be strictly forbidden.

**"Every audit event must share a transaction with the business DB."** Impractical for DENYs, reads, non-DB APIs, or external side effects; combine sources and contracts.

**"Anyone permitted to read audits can view all tenants."** False. Audits carry private and security-sensitive metadata requiring scoped readers.

**"Granting INSERT only to the audit writer makes it immutable forever."** Insufficient if owners/superusers, admins/retention, backups, or key policies permit edits or deletions.

**"Running mocked permission tests once suffices."** No. Test real effective runtime grants, role inheritance, and alternate paths.

**"Restoring the DB aligns audits automatically."** False when sinks are independent or revocations postdate backups; reconciliation is mandatory.

**"Having an `event_id` prevents all duplicates."** IDs enable deduplication only if sinks enforce unique keys and compare digests; transports still redeliver.

**"Give the audit writer retention-management rights for convenience."** No. Storage deletion and append rights are distinct duties that must stay separated.

## 35. Pre-Deployment Checklist for Separating Audit Writer and Application Writer

- [ ] Threat model covers app compromise, DB admins, audit ingestors, source identity, backups, and insiders.
- [ ] Inventory lists operations requiring accountability: login/deny/read/write/role/grant/export/credential lifecycle.
- [ ] Event types separate request, decision, commit, failure, cancellation, and outcome UNKNOWN.
- [ ] Security invariants cover attribution, completeness, integrity, confidentiality, and evidence availability.
- [ ] App writer **holds zero effective UPDATE/DELETE/TRUNCATE permissions** over accepted audit storage.
- [ ] Audit writer **holds zero effective UPDATE/DELETE permissions** over business state.
- [ ] Relay, ingestor, reader, retention admin, integrity verifier, and operators use distinct identities/scopes where required.
- [ ] No shared superusers, root credentials, mounted secrets, or role memberships bridge the boundary.
- [ ] Business DB schema owner and audit schema owner are separately governed per policy.
- [ ] DB/default grants, sequences, `SECURITY DEFINER`, triggers, role switching, and connection pools reviewed.
- [ ] App appends outbox within transactions only when contracts mandate durable commit-coupled evidence.
- [ ] App cannot UPDATE/DELETE outbox rows merely for checkpoint convenience; relay checkpoints and retention policies isolated.
- [ ] Outbox is never treated as an immutable sink or guarantee of instant delivery.
- [ ] Stable event IDs, schema versions, source identities, payload digests, and dedup semantics enforced.
- [ ] Same-ID/different-payload raises an integrity alert instead of silent deduplication.
- [ ] Relay retries/backoffs, ACK loss, crashes, backlogs, DLQs, and event ordering tested.
- [ ] Dedicated evidence sources exist for reads and DENYs, not only business writes.
- [ ] Actor, approver, effective subject, workload, and tenant derive from trusted boundaries.
- [ ] Events exclude passwords, bearer tokens, keys, raw requests/responses, and unneeded customer data.
- [ ] Audit ingestor authenticates producer identity at transport/trust boundaries rather than trusting self-asserted `source_ref`.
- [ ] Audit readers are scoped by tenant/incident/purpose; bulk exports and sensitive queries are audited.
- [ ] Retention/lifecycle is separately managed with policies/legal holds preventing apps from erasing tracks.
- [ ] Where tamper evidence is needed, anchors/signatures/key lifecycles and tamper detection tests exist.
- [ ] Reconciliation compares business DB/outbox/sink/IdP/CDC to catch missing or forged events.
- [ ] Policy `DENY/INDETERMINATE` never degrades to ALLOW on audit/IdP/PDP failures.
- [ ] Privileged operations specify durable-evidence failure policies without silent unlogged commits.
- [ ] Audit store outages do not grow unbounded backlogs without alerting or resource caps.
- [ ] Recovery/restore reconciles revocations, role grants, deliveries, and integrity without rewriting history to match.
- [ ] Tests run under real runtime test credentials: app cannot delete audits, ingestor cannot edit business data.
- [ ] Negative tests cover direct DB paths, migrations, disabled triggers, role inheritance, and shared admins.
- [ ] Tests verify real side effects and audit records, not just HTTP status codes or log strings.
- [ ] Metrics track event age/counts, coverage, integrity, unauthorized edits, queries/exports, and retained copies.
- [ ] Runbooks exist for audit outages/tampering alongside non-destructive recovery drills.
- [ ] ADR records owners, tradeoffs, bounds, residual risks, and acceptance evidence.
- [ ] Unverified assumptions marked `UNKNOWN` with owners; never claim a system is "tamper-proof."
- [ ] Changes to IAM, databases, CDC, schemas, retention, KMS, or audit vendors trigger re-review and re-testing.

## Conclusion

**Separating audit writer and application writer** is a cornerstone architectural control to **decouple the power to mutate business state from the power to alter evidence of those mutations**. Real enforcement relies on **separate identities, IAM/database grants, process boundaries, and administrative governance**, not merely two code classes or two tables under one admin role. For critical writes, **transactional outboxes** couple business commits to durable DB events while **dedicated relays and ingestors** deliver to append-restricted audit stores; independent DB/IdP/storage sources, reconciliation, and tamper evidence close blind spots caused by compromised apps or bypass paths. Designs must equally handle **event IDs, duplicates, sink outages, latency, recovery, retention, and privacy** without overstating absolute guarantees. Combined with **least privilege, separation of duties, secure defaults, fail secure, complete mediation, minimized sharing, and defense in depth**, systems gain trustworthy accountability and forensic readiness without creating fresh breach paths or single points of failure.
