# Managing Access Permissions and Retention Periods for Quarantined Data

## Learning Objectives

After this lesson, learners can:

1. Explain **why quarantine/DLQ storage is a high-risk data zone**, rather than an unbounded archive or an error table open to everyone.
2. Specify **subject, action, resource, purpose, tenant, sensitivity tier, data state, expiry, and approval basis** in an access decision.
3. Design controls for **least privilege, deny by default, combined RBAC and ABAC, separation of duties, just-in-time access, monitored break-glass**, and service-account permissions.
4. Distinguish **viewing masked metadata**, **reading raw payloads**, **downloading/exporting copies**, **editing annotations**, **replaying**, **placing retention holds**, and **approving/executing deletions**—never collapsing them into one "admin" flag.
5. Define retention periods by **data classification, purpose, and policy version**, specifying clock start points, upper limits, and approved retention exceptions/holds.
6. Distinguish **expired**, **serving-locked**, **purge pending**, **per-component deleted**, **verified purged with receipts**, and **deletion unverifiable**.
7. Use **PostgreSQL** to create schemas for quarantine metadata, access policies/grants, legal holds, purge work items, and audit events; write queries enforcing access decisions, filtering in-retention records, and scanning purge candidates.
8. Use **Java 17+** to build a deterministic policy evaluator taking an injected clock, verifying tenant/role/scope/purpose/expiry/hold/replay/receipt invariants with fail-closed behavior.
9. Design deletion pipelines spanning **PostgreSQL, object storage, DLQs, search indexes, caches, backups, and downstream exports**, accounting for race conditions, retries, idempotency, and execution evidence.
10. Monitor SLIs for expired data, access denials, active holds, purge backlogs, and evidence integrity; write regression tests and compliance incident runbooks.

**Context:** Standalone lesson in the **Quality Governance** chapter, module **DATA_QUALITY**. The module evaluates data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, applying data profiling, rules and metrics, bad-record handling, pipeline observability, and SQL/Java controls. Quarantined data forms **an integral part of quality control**: when records fail checks or cannot yet be assessed, systems must retain enough evidence to investigate and repair defects **while strictly bounding access and purging on schedule under authorized policy**.

> **Core Principle:** "Defective data" is not "unowned data." Moving a record into quarantine **never alters data ownership, sensitivity classification, permitted purposes, or deletion obligations**. Needing debugging evidence does not automatically grant permission to read raw PII, and an active legal hold does not automatically grant permission to replay or export.

**Legal Disclaimer:** The **7-day and 14-day** retention windows in the examples below are **synthetic educational figures**, not statutory periods for any jurisdiction or industry. Real systems must derive retention periods and exceptions from **policies, contracts, legal obligations, and deletion schedules approved by authorized owners**—never adopt demo TTLs directly.

## 1. What does quarantine hold, and why does it need dedicated governance?

An order ingestion platform may route records to quarantine due to:

- Malformed syntax, parse exceptions, or missing required fields.
- Violations of business or domain rules.
- Header/detail inconsistency or unready reference lookups.
- Duplicate keys, conflicting versions, or late arrivals exceeding policy bounds.
- Dependency outages leaving records **inconclusive** rather than source-defective.

Quarantine commonly stores **raw payloads, error codes, rule versions, evidence, lineage, timestamps, source keys, and repair history**. Payloads may carry emails, phone numbers, addresses, account identifiers, tokens, contracts, or transaction amounts. Defective records are sometimes **even more sensitive** than clean records because they hold unnormalized inputs, stack traces, out-of-schema fields, or arbitrary free text.

### 1.1. Four data tiers that must never share identical permissions

| Tier | Examples | Who should view it? | Why |
| --- | --- | --- | --- |
| **Aggregate metrics** | `invalid_rate`, pending/expired counts per source | DQ monitors and approved owners | No raw payload needed |
| **Sanitized metadata** | Quarantine ID, reason code, classification, owner, age, state | Investigator assigned to tenant/case | Coordination and triage |
| **Restricted evidence** | Field path, redacted values, object version/digest, safe excerpts | Scoped authorized investigator | Verifying rules and root causes |
| **Raw sensitive payload** | PII-bearing JSON, original bytes, raw file rows | Very narrow, purpose-bound entitlement | Only when metadata/redaction is insufficient |

Downloading raw payloads onto a laptop or pasting them into chat is not "lighter" than viewing them in a console: it **creates a new replica** with separate retention, exposure, and compliance risk.

### 1.2. Do not treat every quarantined item as "defective source"

Outcomes must distinguish:

```text
CONFIRMED_SOURCE_INVALID
PARSER_ERROR
MAPPING_ERROR
CONFLICTING_SOURCE_VERSIONS
REFERENCE_NOT_READY
EVALUATION_ERROR
REVIEW_REQUIRED
NOT_EVALUATED
```

A `REFERENCE_NOT_READY` case may resolve once the reference snapshot arrives **without altering customer source records**. Regardless of cause, payloads remain governed by the same **authorization, purpose limitation, bounded retention, and deletion** rules.

### 1.3. Quarantine is a controlled holding zone, not a default archive

```mermaid
flowchart LR
    A["Ingestion / source capture"] --> B["DQ checks / parser / references"]
    B -->|"Conclusive PASS"| C["Approved downstream publish"]
    B -->|"FAIL or unready"| D["Quarantine metadata + restricted raw reference"]
    D --> E["Authorized investigation and remediation"]
    E -->|"Approved replay before expiry"| B
    D -->|"Expiry, no valid hold"| F["Access blocked + purge queue"]
    F --> G["Object/cache/index deletion and receipts"]
    G --> H["Minimal non-sensitive audit tombstone"]
```

Quarantine can hold a **reference** pointing to the raw source instead of duplicating payload bytes, provided the source carries compatible permissions/retention and safe retrieval—yet a pointer alone solves nothing if the underlying source object is broadly readable.

## 2. Running scenario and illustrative policy

Assume the platform receives orders for two tenants, **TENANT-A** and **TENANT-B**, using classifications:

- `HIGH`: payload contains sensitive PII under the synthetic model; **TTL 7 days from `quarantined_at`**.
- `INTERNAL`: business payload without sensitive fields per approved classification; **TTL 14 days from `quarantined_at`**.

A tenant may own multiple datasets; **tenant boundary membership does not grant read access to all datasets**. Investigators must hold case assignment, matching purpose, and sufficient clearance. Any active `hold` suspends purging strictly within approved scope—**never expanding read permissions**.

### 2.1. Six synthetic quarantine items

Pin a deterministic evaluation timestamp:

```text
as_of = 2026-12-10T12:00:00Z
Policy HIGH 7 days; INTERNAL 14 days
```

| ID | Tenant | Classification | Quarantined at UTC | Retain until UTC | State | Hold | Decision at as-of |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Q-001** | A | HIGH | Dec 01 10:00 | Dec 08 10:00 | QUARANTINED | No | **Expired, eligible for purge queue** |
| **Q-002** | A | HIGH | Dec 01 11:00 | Dec 08 11:00 | QUARANTINED | **Active** | **Past TTL, preserved by hold** |
| **Q-003** | B | INTERNAL | Dec 08 10:00 | Dec 22 10:00 | QUARANTINED | No | Within TTL, owned by Tenant B |
| **Q-004** | A | INTERNAL | Dec 06 12:00 | Dec 20 12:00 | QUARANTINED | No | Within TTL, eligible for investigation/replay if approved |
| **Q-005** | A | HIGH | Dec 01 12:00 | Dec 08 12:00 | PURGE_PENDING | No | Reads blocked; **missing full deletion receipts** |
| **Q-006** | A | HIGH | Dec 01 13:00 | Dec 08 13:00 | PURGED | No | Recorded purge completion in fixture |

At this instant:

```text
Quarantine items in example inventory:               6
Payload-active (QUARANTINED) items:                   4
Expired, no hold, still QUARANTINED (Q-001):          1
Expired, active approved hold (Q-002):               1
In retention, available only after authorization:    2
PURGE_PENDING and not yet verified erased (Q-005):    1
PURGED with evidence record (Q-006):                 1
```

**Never equate `PURGE_PENDING` with `PURGED`**: Q-005 may still retain live bytes in an object store. Once purge begins, block all routine reads and replays; only scoped deletion workers or authorized failure reviewers may act.

### 2.2. Four synthetic principals

| Actor | Role | Tenant/scope | Permitted actions | Constraints |
| --- | --- | --- | --- | --- |
| **analyst-a** | DQ investigator | TENANT-A, case Q-004, purpose `DQ_REMEDIATION` | Metadata, redacted evidence | No default raw export/replay |
| **resolver-a** | DQ repair operator | TENANT-A, case Q-004, purpose `APPROVED_REPLAY` | Submit replay after scoped approval | Cannot self-approve own requests |
| **analyst-b** | DQ investigator | TENANT-B, case Q-003 | Masked metadata/evidence for B | Cannot read Tenant A's Q-004 |
| **purge-svc** | Service principal | Partition-scoped purge tasks, zero business read | Claim purge tasks, record receipts | Never reads raw payloads or uses read tokens |

Never collapse TTL configuration, hold approval, raw viewing, file export, replay execution, deletion, and purge verification into one omnipotent `admin` account. Over-privileged service or human principals compromise both **privacy** and **incident forensics**.

### 2.3. Outcomes that must stay separate

- **Q-003:** Within TTL, yet **analyst-a is still denied** due to tenant/case mismatch.
- **Q-004:** Within TTL and assigned to analyst-a; **metadata allowed**, while **raw payload access** requires elevated entitlement and approval.
- **Q-001:** Even an in-tenant investigator is **blocked from payload access** past TTL without a valid hold.
- **Q-002:** An active hold blocks deletion yet **confers zero read, export, or replay rights**.
- **Q-005:** Already in the purge queue—**never mark purged** while object storage lacks deletion confirmation.
- **Q-006:** Carries simulated deletion receipts and tombstone; never trust a lone `status='PURGED'` column as proof that every replica or backup is gone.

## 3. Identify trust boundaries first

### 3.1. How many places can a record reach?

```text
source object / broker
 -> raw ingestion storage
 -> parser/intermediate staging
 -> quarantine database metadata
 -> restricted quarantine object
 -> DQ error details/evidence artifact
 -> logs/traces/metrics
 -> investigator console, downloads/exports
 -> replay topic/new processing runs
 -> backup/replica/search index/cache
```

**Deleting one PostgreSQL row does not erase other stores.** A "100% purged" report is meaningful only when **in-scope storage representations** are inventoried explicitly and every store returns valid completion evidence or documented policy disposition.

### 3.2. Authorization chain on every read

When a principal requests access, enforce at minimum:

1. Authenticate trusted caller/service identity—never trust client-asserted `user_id`.
2. Resolve the item's authoritative tenant and dataset from server metadata.
3. Resolve data classification and required clearance.
4. Validate role/action permissions on the backend, never relying on UI buttons.
5. Verify active case assignment, purpose, and valid approvals.
6. Verify current lifecycle state, `retain_until`, and active hold restrictions.
7. Validate session, device, or secure-enclave constraints if required by policy.
8. Issue a **short-lived** capability pinned to the exact object version and scope if bytes must be read.
9. Emit a sanitized audit event—never log raw values, tokens, or privileged URLs.

A valid signed URL does not prove **authorization at time of use** if its TTL outlives permission revocation. Keep URLs short-lived, support revocation, and terminate reads through an **authoritative gateway** wherever immediate revocation is mandated.

## 4. Action-level permissions instead of one `can_view` flag

| Action | Meaning | Typical authority | Risk |
| --- | --- | --- | --- |
| `LIST_AGGREGATES` | Non-identifying statistical counts | Monitoring role | Tenant isolation and small-cell inference |
| `VIEW_METADATA` | Internal ID, rule code, state, masked fields | Assigned investigator | May leak tenant/source IDs |
| `VIEW_REDACTED_EVIDENCE` | Sensitive-redacted excerpts | Case-assigned investigator | Redaction gaps in free text |
| `READ_RAW_PAYLOAD` | Read raw source bytes | Elevated purpose-bound entitlement | PII and sensitive disclosure |
| `EXPORT_RAW` | Copy outside quarantine boundary | Exceptional approval + DLP | Uncontrolled external retention, exfiltration |
| `ANNOTATE_CASE` | Add triage notes / hypotheses | Case owner | Accidentally pasting PII into comments |
| `REQUEST_REPLAY` | Propose re-injecting payload | Resolver | Side effects on bad replay |
| `APPROVE_REPLAY` | Authorize replay scope/version | Independent approver | Self-approval conflict |
| `RUN_REPLAY` | Execute approved replay | Scoped service principal | Duplicate effects downstream |
| `REQUEST_HOLD` | Request post-TTL retention | Authorized role | Unjustified retention extension |
| `APPROVE_HOLD` | Activate justified hold | Legal/compliance owner per policy | Retaining expired data unlawfully |
| `RELEASE_HOLD` | Terminate hold | Independent authorized role | Premature purge before full review |
| `SCHEDULE_PURGE` | Queue eligible items | Retention worker | Erroneous deletion or missed items |
| `EXECUTE_PURGE` | Delete each representation per task | Purge-only service | Over-broad deletion or lost evidence |
| `VERIFY_PURGE` | Reconcile receipts/completion | Independent verifier/policy control | Premature `PURGED` declaration |

Low-risk environments may combine selected roles, provided the decision records a **policy version and approval trail**; convenience never justifies granting raw read/export/delete rights to every investigator by default.

## 5. RBAC and ABAC: both are mandatory

### 5.1. RBAC answers "which class of actions may this role perform?"

Example:

```text
DQ_INVESTIGATOR:
  VIEW_METADATA, VIEW_REDACTED_EVIDENCE, ANNOTATE_CASE

DQ_REPLAY_OPERATOR:
  VIEW_METADATA, REQUEST_REPLAY, RUN_REPLAY

DQ_POLICY_APPROVER:
  APPROVE_REPLAY, APPROVE_HOLD, RELEASE_HOLD

DQ_PURGE_WORKER:
  SCHEDULE_PURGE, EXECUTE_PURGE

DQ_AUDITOR:
  READ_SANITIZED_AUDIT, VERIFY_PURGE
```

Holding a role never grants system-wide access. TENANT-A's `DQ_INVESTIGATOR` **holds zero access to TENANT-B**.

### 5.2. ABAC answers "on which record, when, and for what purpose?"

A raw read check requires all of:

```text
identity authenticated and active
role grants READ_RAW_PAYLOAD
actor.tenant_id = item.tenant_id
actor.dataset_scope includes item.dataset_id
actor has active case assignment for item.case_id
purpose = approved investigative purpose
classification <= actor clearance
item.state = QUARANTINED
clock < item.retain_until
no active privacy restriction or deletion lock
raw-read approval exists, unexpired, correct action
channel is authorized secured viewer
```

If any attribute is **UNKNOWN** (missing assignment, absent classification, unreachable policy service, untrusted clock), **deny by default**. Denying access, however, **does not authorize immediate deletion**: deletion follows separate retention, hold, and receipt controls.

### 5.3. Read permission differs from retention-exception approval

Holding `READ_RAW_PAYLOAD` never confers `APPROVE_HOLD`, and `APPROVE_HOLD` must not be abused as a VIP pass to inspect raw data. Separate **permission to preserve**, **permission to inspect**, and **permission to reprocess**.

### 5.4. Tenant boundaries belong in server state, not client inputs

Wrong:

```sql
-- Never trust client-supplied tenant strings as authorization.
SELECT * FROM quarantine_items
WHERE tenant_id = :client_supplied_tenant;
```

Right in principle: derive tenant from a **verified session/identity provider**, enforce it inside data services, PostgreSQL RLS or `SECURITY DEFINER` gateways, object storage IAM, and search indexes. Even if a UI displays only TENANT-A, backend APIs must still reject requests targeting TENANT-B IDs.

## 6. Retention: deadlines must be computed, persisted, and explainable

### 6.1. Timestamps are not interchangeable

```text
source_event_at     -> When the business event occurred
raw_ingested_at     -> When ingestion persisted durably
quarantined_at      -> When the item entered quarantine
policy_effective_at -> When retention policy took effect
retain_until        -> Computed deadline under policy version
hold_started_at     -> When hold approval took effect
hold_released_at    -> When hold ended
purge_requested_at  -> When purge task was queued
purge_completed_at  -> When scoped deletion completed verification
```

Computing TTL from `source_event_at` when contracts measure from `quarantined_at` purges late-arriving items prematurely. Record **basis field**, timezone, version, and calendar semantics explicitly—never rely arbitrarily on local server time.

### 6.2. Derive retention from policy, never record age heuristics

Example `retention_policy_v1`:

| Classification | Synthetic TTL | Clock starts at | Meaning |
| --- | --- | --- | --- |
| HIGH | 7×24 hours | `quarantined_at` | Routine access must stop at `retain_until` |
| INTERNAL | 14×24 hours | `quarantined_at` | Never keep indefinitely just because sensitivity is lower |

`Retain_until = quarantined_at + duration`, using exact policy duration. When business policies specify **"end of local business day"** instead of elapsed hours, use an explicit **calendar and timezone** rather than silently converting to `7*24h`.

### 6.3. Unexpired TTL does not auto-authorize reads

Remaining within TTL satisfies only the **time check**—authorization, purpose, and need-to-know still apply. Once past TTL, routine reads must be blocked **immediately at the serving layer** without waiting for background purge sweeps.

### 6.4. Retention across replicas

When raw bytes live in object storage and copies sit in backups, distinguish:

- **Active serving retention:** API denies access once expired or purge-requested.
- **Physical deletion schedule:** object/DB/index/cache purge within policy SLA.
- **Backup lifecycle:** backups expire on their own schedule or apply tombstones/suppression upon restore.
- **Audit evidence retention:** minimal non-sensitive metadata follows a distinct schedule—never keep raw payloads under the label "audit."
- **Legal holds / mandatory preservation:** require independent authority and scope, never debugging convenience.

Never report "bytes deleted everywhere" after merely hiding UI rows or deleting a single DB record.

## 7. Holds, exceptions, and deletion conflicts

### 7.1. A hold is a scoped purge suspension, not "infinite TTL"

A valid **legal/compliance hold** records:

```text
hold_id
item_id / dataset scope / source version
reason_category (never place raw PII in reason text)
requester_id and independent approver_id
approved_at, effective_at, expiry/review_at
release_authority and released_at
policy/legal basis reference (restricted)
allowed processing restrictions
audit event and incident/case reference
```

For Q-002, `retain_until` stays **Dec 08 11:00 UTC**. The active hold prevents purging yet **never overwrites** historical TTL to `NULL` or `9999-12-31`. Once released after expiry, the item becomes **eligible for purge immediately at the next evaluation** unless another active hold applies.

### 7.2. Never extend TTL on reads

Wrong:

```text
every READ_RAW -> retain_until = NOW() + 7 days
every replay -> reset quarantine clock indefinitely
every investigator note -> start new TTL
```

That turns reads or retries into indefinite data hoarding. Approved extensions must be **explicit, time-bounded, audited events** storing a separate **effective retention decision** rather than erasing `original_retain_until`.

### 7.3. Holds must not widen permitted purposes

A litigation preservation hold may permit **immutable storage only**, forbidding analysts from using the records for model training or new BI reports. **Separate preservation permission from processing permission.** Under this lesson's standard policy, expired Q-002 still blocks **routine `READ_RAW/EXPORT/REPLAY`** while held; any lawful evidence retrieval must flow through a separate **privileged access workflow** with explicit authority, purpose, and auditing.

### 7.4. Holds do not blindly override every deletion request

If a data-subject erasure request hits an item under hold:

1. Identify **exact scope and requester identity**.
2. Verify hold authority, validity, and processing limits.
3. Escalate obligation precedence to legal/privacy owners—never auto-reject erasure for engineering debugging.
4. Restrict unauthorized viewers; persist versioned decisions and evidence.
5. Delete **non-held representations** where lawful and feasible.
6. Upon hold release, immediately re-evaluate retention eligibility and queue purges.

Do not generalize a universal legal rule from this lab: **retention and hold rules are mandatory policy inputs, not hardcoded SQL defaults.**

## 8. Quarantined data lifecycle

### 8.1. Separate physical custody from investigation workflow

An item tracks two independent state machines:

**Data custody/lifecycle:**

```text
QUARANTINED -> PURGE_PENDING -> PURGED
      |              |
      |              -> RETRY_DELETE / PARTIAL_FAILURE
      -> [active hold prevents transition to purge]
```

**Case/remediation:**

```text
NEW -> TRIAGED -> INVESTIGATING -> READY_FOR_REPLAY
    -> REPLAY_APPROVED -> REPLAYED_AND_REVALIDATED
    -> RESOLVED / REJECTED / SUPERSEDED
```

Marking a case `RESOLVED` does not itself delete payload bytes. Conversely, a `PURGE_PENDING` item may keep a sanitized case ticket while **payload retrieval is strictly blocked**. Never collapse both axes into one ambiguous `status` column.

### 8.2. Why is `PURGE_PENDING` mandatory?

Deleting across DBs, object stores, search indexes, and brokers **cannot run inside one ACID transaction**. Lock routine access first, then orchestrate idempotently:

```mermaid
flowchart TD
    A["QUARANTINED"] --> B{"Expired and no approved hold?"}
    B -->|"No"| C["Keep restricted, re-evaluate"]
    B -->|"Yes"| D["Mark PURGE_PENDING transactionally"]
    D --> E["Deny reads / replay / export"]
    E --> F["Delete object and secondary copies"]
    F --> G{"All required receipts verified?"}
    G -->|"No"| H["Retry / investigate partial failure"]
    H --> F
    G -->|"Yes"| I["Scrub sensitive metadata and mark PURGED"]
    I --> J["Minimal audit tombstone within policy"]
```

`PURGE_PENDING` explicitly means **complete erasure is unverified**—never report compliance success merely because a purge job was enqueued.

### 8.3. When `PURGED`, does every trace vanish?

A **non-sensitive tombstone** may record:

```json
{
  "deletion_operation_id": "DELETE-Q-006-v1",
  "item_token": "opaque-non-reversible-reference",
  "policy_version": "quarantine-policy-demo-v1",
  "deleted_at": "2026-12-09T08:00:00Z",
  "receipt_set_ref": "restricted:audit/deletions/DELETE-Q-006-v1"
}
```

Exclude raw payloads, original access URLs, customer PII, and reversible tokens from tombstones. If tombstone IDs remain linkable personal data in context, govern them under their own retention, ACL, and purge schedule.

## 9. A policy decision needs three validation layers

### 9.1. Layer 1 — Is the item still serveable?

```text
state == QUARANTINED
AND as_of < retain_until
AND deletion_lock == false
AND classification and provenance verified
```

**Q-001 expired** -> deny; **Q-005 `PURGE_PENDING`** -> deny; **Q-006 `PURGED`** -> deny. Q-002 holds an active preservation lock yet is expired -> deny under routine access rules.

### 9.2. Layer 2 — Does the actor hold right permissions and scope?

```text
trusted_authenticated_actor
approved_role_allows_action
tenant matches
dataset matches
case assignment matches
classification clearance sufficient
grant effective now
grant purpose matches requested purpose
no explicit deny/revocation
```

**Q-003 `TENANT-B`** -> `analyst-a` (`TENANT-A`) denied despite unexpired TTL. **Q-004 `TENANT-A`** -> `analyst-a` gets `VIEW_METADATA` if grant holds, not raw payload reads.

### 9.3. Layer 3 — Does the action need separate privileged approval?

`READ_RAW_PAYLOAD`, `EXPORT_RAW`, and `RUN_REPLAY` require additional approval:

- Request names exact **item/version/purpose/action** and approval TTL.
- Approver is independent of requester where SoD applies.
- Re-evaluate item state, expiry, and holds **prior to every execution** rather than trusting stale approvals.
- For replays: specify idempotency key, target pipeline, side-effect guards, and revalidation results.
- For exports: enforce DLP, encrypted destinations, recipient allowlists, export expiry, and audits.

Privileged approvals **never override** tenant boundaries or original retention unless a dedicated **policy exception** authorizes it explicitly.

## 10. PostgreSQL: metadata and retention policy tables

SQL snippets target sandbox **PostgreSQL**; never run directly against production. Execute sequentially in one session. Strings prefixed `restricted:` are placeholders containing no live bytes or credentials.

### 10.1. Versioned retention policies

```sql
CREATE TABLE dq_gov_retention_policies (
    policy_id         TEXT PRIMARY KEY,
    classification    TEXT NOT NULL
        CHECK (classification IN ('HIGH','INTERNAL')),
    retain_hours      INTEGER NOT NULL
        CHECK (retain_hours > 0),
    clock_basis       TEXT NOT NULL
        CHECK (clock_basis='QUARANTINED_AT'),
    approved_by       TEXT NOT NULL,
    effective_at      TIMESTAMPTZ NOT NULL,
    retired_at        TIMESTAMPTZ,
    policy_ref        TEXT NOT NULL
);

INSERT INTO dq_gov_retention_policies (
    policy_id,classification,retain_hours,
    clock_basis,approved_by,effective_at,policy_ref
) VALUES
(
    'HIGH-DEMO-V1','HIGH',168,
    'QUARANTINED_AT','privacy_policy_owner',
    TIMESTAMPTZ '2026-11-01 00:00:00+00',
    'restricted:policies/HIGH-DEMO-V1'
),
(
    'INTERNAL-DEMO-V1','INTERNAL',336,
    'QUARANTINED_AT','data_governance_owner',
    TIMESTAMPTZ '2026-11-01 00:00:00+00',
    'restricted:policies/INTERNAL-DEMO-V1'
);
```

**168 hours = 7×24 hours; 336 hours = 14×24 hours.** Exact hours avoid DST/calendar ambiguity; if production policies specify local calendar days, implement approved calendar logic rather than assuming 24-hour blocks.

### 10.2. Quarantine item metadata and resource locators

```sql
CREATE TABLE dq_gov_quarantine_items (
    item_id            TEXT PRIMARY KEY,
    tenant_id          TEXT NOT NULL,
    dataset_id         TEXT NOT NULL,
    case_id            TEXT NOT NULL,
    classification     TEXT NOT NULL
        CHECK (classification IN ('HIGH','INTERNAL')),
    policy_id          TEXT NOT NULL
        REFERENCES dq_gov_retention_policies(policy_id),
    source_record_ref  TEXT,
    reason_code        TEXT NOT NULL,
    quarantined_at     TIMESTAMPTZ NOT NULL,
    retain_until       TIMESTAMPTZ NOT NULL,
    lifecycle_state    TEXT NOT NULL
        CHECK (lifecycle_state IN (
            'QUARANTINED','PURGE_PENDING','PURGED'
        )),
    payload_object_ref TEXT,
    payload_version_id TEXT,
    payload_digest_ref TEXT,
    purge_requested_at TIMESTAMPTZ,
    purge_verified_at  TIMESTAMPTZ,
    policy_decision_ref TEXT NOT NULL,
    CHECK (retain_until >= quarantined_at),
    CHECK (
        lifecycle_state<>'PURGED'
        OR (
            payload_object_ref IS NULL
            AND payload_version_id IS NULL
            AND payload_digest_ref IS NULL
            AND purge_verified_at IS NOT NULL
        )
    )
);
```

**Why is `payload_object_ref` nullable?** `PURGED` items must scrub locators capable of resolving bytes. `PURGE_PENDING` items still expose the locator to the **purge-only worker** while investigator APIs hide it. `payload_digest_ref` points to restricted evidence rather than proving digest integrity alone.

Production schemas should add tenant-level RLS, opaque IDs, source versions, audit columns, optimistic locking/versions, KMS key refs, owners/approvers, and classification provenance; this DDL optimizes readability over completeness.

### 10.3. Holds with independent approver and active intervals

```sql
CREATE TABLE dq_gov_holds (
    hold_id          TEXT PRIMARY KEY,
    item_id          TEXT NOT NULL
        REFERENCES dq_gov_quarantine_items(item_id),
    reason_category  TEXT NOT NULL,
    requester_id     TEXT NOT NULL,
    approved_by      TEXT NOT NULL,
    approved_at      TIMESTAMPTZ NOT NULL,
    released_at      TIMESTAMPTZ,
    review_due_at    TIMESTAMPTZ,
    basis_ref        TEXT NOT NULL,
    CHECK (requester_id<>approved_by),
    CHECK (
        released_at IS NULL
        OR released_at>=approved_at
    )
);
```

**A hold is active at `as_of`** when `approved_at <= as_of` and (`released_at IS NULL` or `released_at > as_of`). `review_due_at` sets a review deadline; **reaching review due does not auto-expire a hold** unless explicitly defined by policy. To distinguish delayed effective times from approval timestamps, add `effective_at`; the fixture sets them equal.

### 10.4. Grants scoped by actor, case, purpose, and action

```sql
CREATE TABLE dq_gov_access_grants (
    grant_id           TEXT PRIMARY KEY,
    principal_id       TEXT NOT NULL,
    principal_kind     TEXT NOT NULL
        CHECK (principal_kind IN ('HUMAN','SERVICE')),
    tenant_id          TEXT NOT NULL,
    dataset_id         TEXT NOT NULL,
    case_id            TEXT NOT NULL,
    action             TEXT NOT NULL
        CHECK (action IN (
            'VIEW_METADATA',
            'VIEW_REDACTED_EVIDENCE',
            'READ_RAW_PAYLOAD',
            'EXPORT_RAW',
            'REQUEST_REPLAY'
        )),
    allowed_purpose    TEXT NOT NULL,
    max_classification TEXT NOT NULL
        CHECK (max_classification IN ('INTERNAL','HIGH')),
    valid_from         TIMESTAMPTZ NOT NULL,
    valid_until        TIMESTAMPTZ NOT NULL,
    approved_by        TEXT NOT NULL,
    revoked_at         TIMESTAMPTZ,
    CHECK (valid_until>valid_from)
);
```

Each grant authorizes a single action; sensitive actions like `EXPORT_RAW` or `RUN_REPLAY` still demand **separate approval/confirmation** outside this table. `max_classification` models clearance ranking; production should version classification taxonomies and clearances formally.

## 11. PostgreSQL: purge tasks, receipts, and audit tables

### 11.1. One purge task per item with tracked retry attempts

```sql
CREATE TABLE dq_gov_purge_tasks (
    purge_task_id     TEXT PRIMARY KEY,
    item_id           TEXT NOT NULL UNIQUE
        REFERENCES dq_gov_quarantine_items(item_id),
    task_state        TEXT NOT NULL
        CHECK (task_state IN (
            'OPEN','IN_PROGRESS','ERROR','VERIFIED'
        )),
    attempt_n         INTEGER NOT NULL DEFAULT 0
        CHECK (attempt_n>=0),
    created_at        TIMESTAMPTZ NOT NULL,
    last_attempt_at   TIMESTAMPTZ,
    last_error_code   TEXT,
    verified_at       TIMESTAMPTZ
);

CREATE TABLE dq_gov_purge_components (
    purge_task_id TEXT NOT NULL
        REFERENCES dq_gov_purge_tasks(purge_task_id),
    component     TEXT NOT NULL
        CHECK (component IN (
            'QUARANTINE_OBJECT','SEARCH_INDEX',
            'CACHE','DLQ_COPY','STAGING_COPY'
        )),
    required      BOOLEAN NOT NULL,
    step_state    TEXT NOT NULL
        CHECK (step_state IN (
            'PENDING','ERROR',
            'VERIFIED_DELETED','NOT_APPLICABLE'
        )),
    verified_at   TIMESTAMPTZ,
    receipt_ref   TEXT,
    PRIMARY KEY (purge_task_id,component),
    CHECK (
        (step_state='VERIFIED_DELETED'
            AND verified_at IS NOT NULL
            AND receipt_ref IS NOT NULL)
        OR step_state<>'VERIFIED_DELETED'
    )
);
```

**Completion rule:** Every **required** component (per authorized storage inventory) must reach `VERIFIED_DELETED` with a receipt. Optional components marked `NOT_APPLICABLE` still require **scope/owner evidence** rather than assuming "not found -> never existed." `QUARANTINE_OBJECT` represents one copy type; versioned object stores with multiple historical versions must track **each version/copy** rather than collapsing all versions into one row.

### 11.2. Minimal audit events without raw payloads

```sql
CREATE TABLE dq_gov_audit_events (
    audit_event_id      TEXT PRIMARY KEY,
    occurred_at         TIMESTAMPTZ NOT NULL,
    item_id             TEXT,
    actor_id            TEXT NOT NULL,
    action              TEXT NOT NULL,
    decision            TEXT NOT NULL,
    reason_code         TEXT NOT NULL,
    policy_version      TEXT NOT NULL,
    request_ref         TEXT,
    approval_ref        TEXT,
    evidence_ref        TEXT,
    CHECK (
        decision IN (
            'ALLOW','DENY','REVIEW','SUCCESS','ERROR'
        )
    )
);
```

Audits must record **trusted actor identity**, never client-supplied claims. `item_id` may require **opaque tokens/pseudonymization and retention caps** so purged subjects cannot be re-identified from audit logs later. Production requires append-only, tamper-evident audit sinks separated from app-operator privileges; `CREATE TABLE` alone does not make rows immutable.

### 11.3. Why never log `before/after raw JSON` into audits?

Logging defective values into audit trails and deleting only the quarantine store leaves sensitive data sitting in audit logs. Record strictly:

```json
{
  "action": "READ_RAW_PAYLOAD",
  "decision": "DENY",
  "reason_code": "RETENTION_EXPIRED",
  "actor_type": "HUMAN",
  "policy_version": "HIGH-DEMO-V1",
  "item_ref": "opaque:Q-001",
  "timestamp": "2026-12-10T12:00:00Z"
}
```

Omit raw payloads, PII fields, signed URLs, access tokens, and data-bearing stack traces. Business IDs or source keys may also be sensitive; redact or tokenize them per data classification.

## 12. PostgreSQL: seeding six synthetic quarantine records

### 12.1. Seeding records at pinned timestamps

```sql
INSERT INTO dq_gov_quarantine_items (
    item_id,tenant_id,dataset_id,case_id,
    classification,policy_id,
    source_record_ref,reason_code,
    quarantined_at,retain_until,
    lifecycle_state,
    payload_object_ref,payload_version_id,
    payload_digest_ref,
    purge_requested_at,purge_verified_at,
    policy_decision_ref
) VALUES
(
    'Q-001','TENANT-A','orders-v1','CASE-001',
    'HIGH','HIGH-DEMO-V1',
    'restricted:source/Q-001',
    'INVALID_CUSTOMER_FIELD',
    TIMESTAMPTZ '2026-12-01 10:00:00+00',
    TIMESTAMPTZ '2026-12-08 10:00:00+00',
    'QUARANTINED',
    'restricted:quarantine/Q-001','OBJ-V1',
    'restricted:digest/Q-001',
    NULL,NULL,'restricted:decisions/Q-001'
),
(
    'Q-002','TENANT-A','orders-v1','CASE-002',
    'HIGH','HIGH-DEMO-V1',
    'restricted:source/Q-002',
    'SOURCE_VERSION_CONFLICT',
    TIMESTAMPTZ '2026-12-01 11:00:00+00',
    TIMESTAMPTZ '2026-12-08 11:00:00+00',
    'QUARANTINED',
    'restricted:quarantine/Q-002','OBJ-V1',
    'restricted:digest/Q-002',
    NULL,NULL,'restricted:decisions/Q-002'
),
(
    'Q-003','TENANT-B','orders-v1','CASE-003',
    'INTERNAL','INTERNAL-DEMO-V1',
    'restricted:source/Q-003',
    'REFERENCE_NOT_READY',
    TIMESTAMPTZ '2026-12-08 10:00:00+00',
    TIMESTAMPTZ '2026-12-22 10:00:00+00',
    'QUARANTINED',
    'restricted:quarantine/Q-003','OBJ-V1',
    'restricted:digest/Q-003',
    NULL,NULL,'restricted:decisions/Q-003'
),
(
    'Q-004','TENANT-A','orders-v1','CASE-004',
    'INTERNAL','INTERNAL-DEMO-V1',
    'restricted:source/Q-004',
    'AMOUNT_REFERENCE_MISMATCH',
    TIMESTAMPTZ '2026-12-06 12:00:00+00',
    TIMESTAMPTZ '2026-12-20 12:00:00+00',
    'QUARANTINED',
    'restricted:quarantine/Q-004','OBJ-V1',
    'restricted:digest/Q-004',
    NULL,NULL,'restricted:decisions/Q-004'
),
(
    'Q-005','TENANT-A','orders-v1','CASE-005',
    'HIGH','HIGH-DEMO-V1',
    'restricted:source/Q-005',
    'INVALID_CUSTOMER_FIELD',
    TIMESTAMPTZ '2026-12-01 12:00:00+00',
    TIMESTAMPTZ '2026-12-08 12:00:00+00',
    'PURGE_PENDING',
    'restricted:quarantine/Q-005','OBJ-V1',
    'restricted:digest/Q-005',
    TIMESTAMPTZ '2026-12-08 13:00:00+00',
    NULL,'restricted:decisions/Q-005'
),
(
    'Q-006','TENANT-A','orders-v1','CASE-006',
    'HIGH','HIGH-DEMO-V1',
    NULL,
    'INVALID_CUSTOMER_FIELD',
    TIMESTAMPTZ '2026-12-01 13:00:00+00',
    TIMESTAMPTZ '2026-12-08 13:00:00+00',
    'PURGED',
    NULL,NULL,NULL,
    TIMESTAMPTZ '2026-12-08 14:00:00+00',
    TIMESTAMPTZ '2026-12-09 08:00:00+00',
    'restricted:decisions/Q-006'
);
```

**Q-006** is a pre-seeded **minimal metadata tombstone** illustrating purged state; no live deletion ran inside this lesson. If `item_id`, `case_id`, or `tenant_id` remain linkable to individuals, classify and expire the tombstone itself under its own policy.

### 12.2. Approved hold for Q-002

```sql
INSERT INTO dq_gov_holds (
    hold_id,item_id,reason_category,
    requester_id,approved_by,
    approved_at,released_at,review_due_at,basis_ref
) VALUES (
    'HOLD-002','Q-002','PRESERVATION_REVIEW',
    'compliance_requester',
    'independent_compliance_approver',
    TIMESTAMPTZ '2026-12-05 09:00:00+00',
    NULL,
    TIMESTAMPTZ '2026-12-20 09:00:00+00',
    'restricted:hold-basis/HOLD-002'
);
```

Q-002 is past TTL yet holds an active preservation lock; it is **excluded** from purge candidates at `as_of = 2026-12-10 12:00 UTC`. Routine read APIs still return **DENY EXPIRED**, as the hold covers preservation only.

### 12.3. Grants for reads and replay requests

```sql
INSERT INTO dq_gov_access_grants (
    grant_id,principal_id,principal_kind,
    tenant_id,dataset_id,case_id,
    action,allowed_purpose,max_classification,
    valid_from,valid_until,approved_by,revoked_at
) VALUES
(
    'GRANT-A-004-META','analyst-a','HUMAN',
    'TENANT-A','orders-v1','CASE-004',
    'VIEW_METADATA','DQ_REMEDIATION','INTERNAL',
    TIMESTAMPTZ '2026-12-09 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'case_owner',NULL
),
(
    'GRANT-A-004-REDACTED','analyst-a','HUMAN',
    'TENANT-A','orders-v1','CASE-004',
    'VIEW_REDACTED_EVIDENCE',
    'DQ_REMEDIATION','INTERNAL',
    TIMESTAMPTZ '2026-12-09 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'case_owner',NULL
),
(
    'GRANT-B-003-META','analyst-b','HUMAN',
    'TENANT-B','orders-v1','CASE-003',
    'VIEW_METADATA','DQ_REMEDIATION','INTERNAL',
    TIMESTAMPTZ '2026-12-09 00:00:00+00',
    TIMESTAMPTZ '2026-12-16 00:00:00+00',
    'case_owner_b',NULL
),
(
    'GRANT-A-001-META','analyst-a','HUMAN',
    'TENANT-A','orders-v1','CASE-001',
    'VIEW_METADATA','DQ_REMEDIATION','HIGH',
    TIMESTAMPTZ '2026-12-01 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'case_owner',NULL
),
(
    'GRANT-A-002-META','analyst-a','HUMAN',
    'TENANT-A','orders-v1','CASE-002',
    'VIEW_METADATA','DQ_REMEDIATION','HIGH',
    TIMESTAMPTZ '2026-12-01 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'case_owner',NULL
),
(
    'GRANT-A-005-META','analyst-a','HUMAN',
    'TENANT-A','orders-v1','CASE-005',
    'VIEW_METADATA','DQ_REMEDIATION','HIGH',
    TIMESTAMPTZ '2026-12-01 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'case_owner',NULL
),
(
    'GRANT-A-006-META','analyst-a','HUMAN',
    'TENANT-A','orders-v1','CASE-006',
    'VIEW_METADATA','DQ_REMEDIATION','HIGH',
    TIMESTAMPTZ '2026-12-01 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'case_owner',NULL
),
(
    'GRANT-RESOLVER-004','resolver-a','HUMAN',
    'TENANT-A','orders-v1','CASE-004',
    'REQUEST_REPLAY','APPROVED_REPLAY','INTERNAL',
    TIMESTAMPTZ '2026-12-09 00:00:00+00',
    TIMESTAMPTZ '2026-12-15 00:00:00+00',
    'replay_case_approver',NULL
);
```

`analyst-a` can view metadata/redacted evidence on Q-004, **with no `READ_RAW_PAYLOAD` or `EXPORT_RAW` grant**. `resolver-a` holds `REQUEST_REPLAY`, whereas `RUN_REPLAY` requires separate approval, idempotency, and current-state checks beyond this grant.

## 13. PostgreSQL: explainable access decisions

### 13.1. Evaluating batch requests against RBAC/ABAC

Here the `requests` CTE simulates **a trusted identity context authenticated by the gateway**. **Never** accept `principal_id` or `tenant_id` straight from client query parameters as authorization in production.

```sql
WITH requests (
    request_id,principal_id,item_id,
    requested_action,purpose,as_of
) AS (
    VALUES
    ('R01','analyst-a','Q-004',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R02','analyst-a','Q-004',
     'READ_RAW_PAYLOAD','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R03','analyst-a','Q-003',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R04','analyst-b','Q-003',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R05','analyst-a','Q-001',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R06','analyst-a','Q-002',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R07','analyst-a','Q-005',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R08','analyst-a','Q-006',
     'VIEW_METADATA','DQ_REMEDIATION',
     TIMESTAMPTZ '2026-12-10 12:00:00+00'),
    ('R09','resolver-a','Q-004',
     'REQUEST_REPLAY','APPROVED_REPLAY',
     TIMESTAMPTZ '2026-12-10 12:00:00+00')
),
entitlement AS (
    SELECT
        r.request_id,r.principal_id,r.item_id,
        r.requested_action,r.purpose,r.as_of,
        q.lifecycle_state,q.retain_until,
        q.classification,
        EXISTS (
            SELECT 1
            FROM dq_gov_access_grants AS g
            WHERE g.principal_id=r.principal_id
              AND g.tenant_id=q.tenant_id
              AND g.dataset_id=q.dataset_id
              AND g.case_id=q.case_id
              AND g.action=r.requested_action
              AND g.allowed_purpose=r.purpose
              AND g.valid_from<=r.as_of
              AND g.valid_until>r.as_of
              AND (
                  g.revoked_at IS NULL
                  OR g.revoked_at>r.as_of
              )
              AND (
                  g.max_classification='HIGH'
                  OR q.classification='INTERNAL'
              )
        ) AS has_entitlement
    FROM requests AS r
    LEFT JOIN dq_gov_quarantine_items AS q
      ON q.item_id=r.item_id
)
SELECT
    request_id,
    CASE
        WHEN NOT has_entitlement
            THEN 'DENY_NOT_AUTHORIZED_OR_NOT_FOUND'
        WHEN lifecycle_state<>'QUARANTINED'
            THEN 'DENY_ITEM_NOT_SERVEABLE'
        WHEN as_of>=retain_until
            THEN 'DENY_RETENTION_EXPIRED'
        WHEN requested_action IN (
            'READ_RAW_PAYLOAD','EXPORT_RAW'
        )
            THEN 'NEEDS_SEPARATE_PRIVILEGED_APPROVAL'
        WHEN requested_action='REQUEST_REPLAY'
            THEN 'ALLOW_REQUEST_ONLY'
        ELSE 'ALLOW_BASE_SCOPE'
    END AS policy_decision
FROM entitlement
ORDER BY request_id;
```

### 13.2. Expected output

| Request | Actor/item/action | Decision |
| --- | --- | --- |
| R01 | analyst-a, Q-004, VIEW_METADATA | `ALLOW_BASE_SCOPE` |
| R02 | analyst-a, Q-004, READ_RAW_PAYLOAD | `DENY_NOT_AUTHORIZED_OR_NOT_FOUND` |
| R03 | analyst-a, Q-003, VIEW_METADATA | `DENY_NOT_AUTHORIZED_OR_NOT_FOUND` |
| R04 | analyst-b, Q-003, VIEW_METADATA | `ALLOW_BASE_SCOPE` |
| R05 | analyst-a, Q-001, VIEW_METADATA | `DENY_RETENTION_EXPIRED` |
| R06 | analyst-a, Q-002, VIEW_METADATA | `DENY_RETENTION_EXPIRED` |
| R07 | analyst-a, Q-005, VIEW_METADATA | `DENY_ITEM_NOT_SERVEABLE` |
| R08 | analyst-a, Q-006, VIEW_METADATA | `DENY_ITEM_NOT_SERVEABLE` |
| R09 | resolver-a, Q-004, REQUEST_REPLAY | `ALLOW_REQUEST_ONLY` |

**Never leak record existence across tenants:** R03 does not return `CROSS_TENANT_Q003_EXISTS`. Unentitled callers receive **one generic denial** revealing zero classification, owner, or existence hints; detailed reasons stay in restricted internal audit logs.

### 13.3. Limitations of the decision query

This query demonstrates **a policy precheck**, not a full security system. It assumes:

- Actor identity and grants come from trusted server state after IdP verification.
- Tables and object storage enforce true isolation; callers lack direct over-privileged DB credentials.
- `valid_until` aligns with a trusted clock, with no conflicting higher-priority denies or extra ABAC clauses.
- Metadata responses project strictly **sanitized fields** without leaking `payload_object_ref`.
- Raw approvals, export restrictions, replay execution, and legal-hold privileged evidence checks execute **in dedicated services**.
- No TOCTOU gap exists between decision and byte retrieval; production pairs short-lived tokens with **revalidation**.

A `SELECT` returning `ALLOW` never protects data if an API endpoint still serializes the full row including `payload_object_ref`.

## 14. PostgreSQL: auditing retention age and expired items

### 14.1. Reconciling computed TTL against policy versions

```sql
SELECT
    q.item_id,q.classification,
    p.retain_hours,q.quarantined_at,
    q.retain_until,
    q.quarantined_at
        + p.retain_hours * INTERVAL '1 hour'
            AS recomputed_retain_until,
    q.retain_until=(
        q.quarantined_at
        + p.retain_hours * INTERVAL '1 hour'
    ) AS clock_matches_policy
FROM dq_gov_quarantine_items AS q
JOIN dq_gov_retention_policies AS p
  ON p.policy_id=q.policy_id
WHERE p.classification=q.classification
ORDER BY q.item_id;
```

**Expected:** all six items show `clock_matches_policy=true`. In production, mid-stream policy changes must follow **capture-time policy versions** or an approved migration—never bulk-recompute existing deadlines blindly if that purges early or over-retains data.

### 14.2. Querying retention state at `as_of`

```sql
WITH clock AS (
    SELECT TIMESTAMPTZ
        '2026-12-10 12:00:00+00' AS as_of
),
status AS (
    SELECT
        q.item_id,q.lifecycle_state,
        q.retain_until,
        q.retain_until<=c.as_of AS is_expired,
        EXISTS (
            SELECT 1
            FROM dq_gov_holds AS h
            WHERE h.item_id=q.item_id
              AND h.approved_at<=c.as_of
              AND (
                  h.released_at IS NULL
                  OR h.released_at>c.as_of
              )
        ) AS active_hold
    FROM dq_gov_quarantine_items AS q
    CROSS JOIN clock AS c
)
SELECT
    item_id,lifecycle_state,
    is_expired,active_hold,
    CASE
        WHEN lifecycle_state='PURGED'
            THEN 'PURGED_WITH_RECORDED_STATE'
        WHEN lifecycle_state='PURGE_PENDING'
            THEN 'PURGE_UNVERIFIED_IN_PROGRESS'
        WHEN NOT is_expired
            THEN 'WITHIN_RETENTION'
        WHEN active_hold
            THEN 'EXPIRED_HELD_NO_ROUTINE_ACCESS'
        ELSE 'EXPIRED_ELIGIBLE_FOR_PURGE'
    END AS custody_class
FROM status
ORDER BY item_id;
```

Expected in order:

```text
Q-001 EXPIRED_ELIGIBLE_FOR_PURGE
Q-002 EXPIRED_HELD_NO_ROUTINE_ACCESS
Q-003 WITHIN_RETENTION
Q-004 WITHIN_RETENTION
Q-005 PURGE_UNVERIFIED_IN_PROGRESS
Q-006 PURGED_WITH_RECORDED_STATE
```

### 14.3. Separating expired backlog from held backlog

```sql
WITH c AS (
    SELECT TIMESTAMPTZ
        '2026-12-10 12:00:00+00' AS as_of
)
SELECT
    COUNT(*) FILTER (
        WHERE q.lifecycle_state='QUARANTINED'
          AND q.retain_until<=c.as_of
          AND NOT EXISTS (
              SELECT 1 FROM dq_gov_holds AS h
              WHERE h.item_id=q.item_id
                AND h.approved_at<=c.as_of
                AND (
                    h.released_at IS NULL
                    OR h.released_at>c.as_of
                )
          )
    ) AS expired_eligible_not_queued_n,
    COUNT(*) FILTER (
        WHERE q.lifecycle_state='QUARANTINED'
          AND q.retain_until<=c.as_of
          AND EXISTS (
              SELECT 1 FROM dq_gov_holds AS h
              WHERE h.item_id=q.item_id
                AND h.approved_at<=c.as_of
                AND (
                    h.released_at IS NULL
                    OR h.released_at>c.as_of
                )
          )
    ) AS expired_held_n,
    COUNT(*) FILTER (
        WHERE q.lifecycle_state='PURGE_PENDING'
    ) AS purge_pending_n,
    COUNT(*) FILTER (
        WHERE q.lifecycle_state='PURGED'
    ) AS purged_recorded_n
FROM dq_gov_quarantine_items AS q
CROSS JOIN c;
```

**Expected pre-claim:** `1 / 1 / 1 / 1` (Q-001, Q-002, Q-005, Q-006). After claiming Q-001, **`expired_eligible_not_queued_n = 0`** and **`purge_pending_n = 2`**. Never conflate valid **expired held** items with **purge SLA breaches**, though `review_due_at` and legal authority must still be monitored.

## 15. PostgreSQL: evidence of Q-005 incomplete deletion vs Q-006 purged

### 15.1. Creating purge tasks in distinct states

```sql
INSERT INTO dq_gov_purge_tasks (
    purge_task_id,item_id,task_state,
    attempt_n,created_at,last_attempt_at,
    last_error_code,verified_at
) VALUES
(
    'PURGE-Q-005','Q-005','ERROR',2,
    TIMESTAMPTZ '2026-12-08 13:00:00+00',
    TIMESTAMPTZ '2026-12-09 10:00:00+00',
    'OBJECT_DELETE_TIMEOUT',NULL
),
(
    'PURGE-Q-006','Q-006','VERIFIED',1,
    TIMESTAMPTZ '2026-12-08 14:00:00+00',
    TIMESTAMPTZ '2026-12-09 08:00:00+00',
    NULL,
    TIMESTAMPTZ '2026-12-09 08:00:00+00'
);
```

### 15.2. Tracking every storage component

```sql
INSERT INTO dq_gov_purge_components (
    purge_task_id,component,required,
    step_state,verified_at,receipt_ref
) VALUES
-- Q-005: object delete failed; search/cache verified;
-- DLQ/STAGING confirmed not applicable in fixture.
('PURGE-Q-005','QUARANTINE_OBJECT',TRUE,
 'ERROR',NULL,NULL),
('PURGE-Q-005','SEARCH_INDEX',TRUE,
 'VERIFIED_DELETED',
 TIMESTAMPTZ '2026-12-09 08:00:00+00',
 'restricted:receipts/Q-005/search'),
('PURGE-Q-005','CACHE',TRUE,
 'VERIFIED_DELETED',
 TIMESTAMPTZ '2026-12-09 08:05:00+00',
 'restricted:receipts/Q-005/cache'),
('PURGE-Q-005','DLQ_COPY',FALSE,
 'NOT_APPLICABLE',NULL,NULL),
('PURGE-Q-005','STAGING_COPY',FALSE,
 'NOT_APPLICABLE',NULL,NULL),

-- Q-006: all three required components verified.
('PURGE-Q-006','QUARANTINE_OBJECT',TRUE,
 'VERIFIED_DELETED',
 TIMESTAMPTZ '2026-12-09 07:55:00+00',
 'restricted:receipts/Q-006/object'),
('PURGE-Q-006','SEARCH_INDEX',TRUE,
 'VERIFIED_DELETED',
 TIMESTAMPTZ '2026-12-09 07:58:00+00',
 'restricted:receipts/Q-006/search'),
('PURGE-Q-006','CACHE',TRUE,
 'VERIFIED_DELETED',
 TIMESTAMPTZ '2026-12-09 08:00:00+00',
 'restricted:receipts/Q-006/cache'),
('PURGE-Q-006','DLQ_COPY',FALSE,
 'NOT_APPLICABLE',NULL,NULL),
('PURGE-Q-006','STAGING_COPY',FALSE,
 'NOT_APPLICABLE',NULL,NULL);
```

In production, every `NOT_APPLICABLE` requires an **authoritative storage inventory**; absent logs confirming DLQ non-existence, never default to `NOT_APPLICABLE`. Backups are omitted from the fixture: backup/restore deletion rules must be specified and proven **separately** before claiming total erasure.

### 15.3. Checking deletion receipt coverage

```sql
SELECT
    t.item_id,t.task_state,
    COUNT(*) AS enumerated_components,
    COUNT(*) FILTER (
        WHERE c.required
    ) AS required_components,
    COUNT(*) FILTER (
        WHERE c.required
          AND c.step_state='VERIFIED_DELETED'
          AND c.receipt_ref IS NOT NULL
    ) AS verified_required_components,
    BOOL_AND(
        CASE
            WHEN c.required THEN
                c.step_state='VERIFIED_DELETED'
                AND c.receipt_ref IS NOT NULL
            ELSE
                c.step_state IN (
                    'NOT_APPLICABLE','VERIFIED_DELETED'
                )
        END
    ) AS all_components_resolved,
    COUNT(*)=5 AS full_demo_component_manifest
FROM dq_gov_purge_tasks AS t
JOIN dq_gov_purge_components AS c
  ON c.purge_task_id=t.purge_task_id
WHERE t.item_id IN ('Q-005','Q-006')
GROUP BY t.item_id,t.task_state
ORDER BY t.item_id;
```

Expected:

| Item | Task | Components listed | Required | Verified required | All resolved |
| --- | --- | ---: | ---: | ---: | --- |
| Q-005 | ERROR | 5 | 3 | 2 | **false** |
| Q-006 | VERIFIED | 5 | 3 | 3 | **true** |

A clean receipts table where `object_ref` still resolves or external storage throws errors upon re-verification must trigger an incident. **Never fabricate receipts** just to turn queries green; receipts must come from each storage backend's source of truth.

## 16. PostgreSQL: safely claiming expired items for purge

### 16.1. Candidate-selection query without deleting yet

```sql
WITH clock AS (
    SELECT TIMESTAMPTZ
        '2026-12-10 12:00:00+00' AS as_of
)
SELECT
    q.item_id,q.tenant_id,q.retain_until
FROM dq_gov_quarantine_items AS q
CROSS JOIN clock AS c
WHERE q.lifecycle_state='QUARANTINED'
  AND q.retain_until<=c.as_of
  AND NOT EXISTS (
      SELECT 1
      FROM dq_gov_holds AS h
      WHERE h.item_id=q.item_id
        AND h.approved_at<=c.as_of
        AND (
            h.released_at IS NULL
            OR h.released_at>c.as_of
        )
  )
ORDER BY q.retain_until,q.item_id;
```

**Expected:** **Q-001 only**. Excludes Q-002 (active hold), Q-003/Q-004 (unexpired), Q-005 (already pending), and Q-006 (already purged).

### 16.2. Transactional claim with row locking

```sql
BEGIN;

WITH candidates AS (
    SELECT q.item_id
    FROM dq_gov_quarantine_items AS q
    WHERE q.lifecycle_state='QUARANTINED'
      AND q.retain_until
          <= TIMESTAMPTZ '2026-12-10 12:00:00+00'
      AND NOT EXISTS (
          SELECT 1 FROM dq_gov_holds AS h
          WHERE h.item_id=q.item_id
            AND h.approved_at
                <= TIMESTAMPTZ '2026-12-10 12:00:00+00'
            AND (
                h.released_at IS NULL
                OR h.released_at
                   > TIMESTAMPTZ '2026-12-10 12:00:00+00'
            )
      )
    ORDER BY q.retain_until,q.item_id
    FOR UPDATE OF q SKIP LOCKED
    LIMIT 100
),
marked AS (
    UPDATE dq_gov_quarantine_items AS q
    SET lifecycle_state='PURGE_PENDING',
        purge_requested_at=
            TIMESTAMPTZ '2026-12-10 12:00:00+00'
    FROM candidates AS c
    WHERE q.item_id=c.item_id
      AND q.lifecycle_state='QUARANTINED'
    RETURNING q.item_id
)
INSERT INTO dq_gov_purge_tasks (
    purge_task_id,item_id,task_state,created_at
)
SELECT
    'PURGE-' || item_id,item_id,'OPEN',
    TIMESTAMPTZ '2026-12-10 12:00:00+00'
FROM marked
ON CONFLICT (item_id) DO NOTHING;

-- Initialize the required verification scope for the new task
-- before any worker is permitted to execute deletion.
INSERT INTO dq_gov_purge_components (
    purge_task_id,component,required,
    step_state,verified_at,receipt_ref
)
SELECT
    t.purge_task_id,s.component,s.required,
    'PENDING',NULL,NULL
FROM dq_gov_purge_tasks AS t
CROSS JOIN (
    VALUES
      ('QUARANTINE_OBJECT',TRUE),
      ('SEARCH_INDEX',TRUE),
      ('CACHE',TRUE),
      ('DLQ_COPY',FALSE),
      ('STAGING_COPY',FALSE)
) AS s(component,required)
WHERE t.item_id='Q-001'
ON CONFLICT (purge_task_id,component) DO NOTHING;

COMMIT;
```

**Expected:** Q-001 moves to `PURGE_PENDING` with task `PURGE-Q-001` and 5 component entries initialized to `PENDING`. **Zero object bytes have been deleted yet** by this SQL. Q-005 stays `ERROR`, Q-006 stays `PURGED`, and Q-002 stays held.

### 16.3. Critical race condition

`FOR UPDATE SKIP LOCKED` prevents two sweepers from claiming the same item concurrently, yet **does not resolve races between `HOLD` approvals and `PURGE` claims**. Hold approval must **lock the same item row**, validate state/expiry, and commit the hold **before** claims execute—or coordinate through a mutex or proper serializable isolation. Once an object store deletion executes after a late hold, SQL rollback cannot restore deleted bytes: escalate to govern remaining lawful replicas without claiming full preservation succeeded.

In production:

1. Claim items using optimistic locks/leases and **idempotent task IDs**.
2. Base decisions on a trusted DB clock while keeping policy/hold versions immutable within the transaction.
3. Block reads, replays, and exports immediately upon entering `PURGE_PENDING`.
4. Commit the required component manifest and outbox event inside the same transaction.
5. Execute object deletions **outside DB transactions**, retrying carefully and recording receipts.
6. Transition to `PURGED` only after reconciling every required component.

`SKIP LOCKED` is not a legal safeguard, and `ON CONFLICT DO NOTHING` does not prove a task succeeded.

### 16.4. Why does an expired item still retain a locator in the DB?

Immediately post-claim, Q-001 keeps `payload_object_ref` so the deletion worker targets the exact object and version. However, **investigator APIs must withhold that locator** during `PURGE_PENDING`. Deletion workers should use **dedicated task-scoped credentials** separate from raw-read roles. Once deletion receipts verify, scrub sensitive locators and retain only a minimal policy-compliant tombstone.

## 17. PostgreSQL: criteria for declaring `PURGED`

### 17.1. Incomplete receipt sets must never count as `PURGED`

```sql
SELECT
    t.item_id,t.task_state,
    COUNT(c.component) AS component_rows,
    COUNT(c.component) FILTER (
        WHERE c.required
          AND c.step_state='VERIFIED_DELETED'
    ) AS required_verified_n,
    COUNT(c.component) FILTER (
        WHERE c.required
    ) AS required_total_n,
    BOOL_AND(
        CASE
            WHEN c.required THEN
                c.step_state='VERIFIED_DELETED'
                AND c.receipt_ref IS NOT NULL
            ELSE
                c.step_state IN (
                    'VERIFIED_DELETED','NOT_APPLICABLE'
                )
        END
    ) AS all_registered_components_complete
FROM dq_gov_purge_tasks AS t
JOIN dq_gov_quarantine_items AS q
  ON q.item_id=t.item_id
LEFT JOIN dq_gov_purge_components AS c
  ON c.purge_task_id=t.purge_task_id
WHERE q.lifecycle_state='PURGE_PENDING'
GROUP BY t.item_id,t.task_state
ORDER BY t.item_id;
```

**Expected post-claim:** Q-001 shows 0/3 required verified, Q-005 shows 2/3, and no new item is `PURGED`. Validate against the **full authorized component inventory** rather than letting `BOOL_AND` pass on partial rows or empty sets. Here, every task requires all five entries from the approved demo manifest.

### 17.2. Preconditions before transitioning to `PURGED`

A verifier/approver should require:

```text
item.lifecycle_state == PURGE_PENDING
AND task identifies exact item and object version
AND all expected component rows exist
AND for each required component:
      state == VERIFIED_DELETED
      AND authentic receipt/source verification passed
AND non-required components have documented N/A basis
AND no policy/hold/version conflict
AND storage inventory coverage reviewed
AND sensitive locator fields scheduled to be scrubbed
AND idempotent receipt/transition audit committed
```

Only then commit:

```sql
-- Illustrative UPDATE pattern after an independent verifier
-- checks receipts and lifecycle policy.
-- DO NOT RUN IN FIXTURE while Q-001/Q-005 remain unpurged.
UPDATE dq_gov_quarantine_items
SET lifecycle_state='PURGED',
    payload_object_ref=NULL,
    payload_version_id=NULL,
    payload_digest_ref=NULL,
    source_record_ref=NULL,
    purge_verified_at=:trusted_verified_at
WHERE item_id=:verified_item_id
  AND lifecycle_state='PURGE_PENDING';
```

**Warning:** a succeeding `UPDATE` does not prove storage deleted bytes. Production may execute this strictly **through a verified workflow** using isolated transactions/privileges, receipt verification, and TOCTOU guards. Parameter `:trusted_verified_at` comes from a **trusted backend service**, not pasted SQL—this block is intentionally non-executable verbatim.

### 17.3. Handling failed deletions and retries

For Q-005:

```text
task_state = ERROR
last_error = OBJECT_DELETE_TIMEOUT
SEARCH_INDEX = VERIFIED_DELETED
CACHE = VERIFIED_DELETED
QUARANTINE_OBJECT = ERROR

Action:
  do not reopen routine reads
  retry exact object/version idempotently
  check provider deletion semantics / versioning
  write authenticated success/failure receipt
  require final verifier before PURGED
```

A timeout on a delete call leaves object state uncertain; **never declare `SUCCESS` or confirmed physical failure** from timeout alone. Query provider state, retry idempotently, and account for storage eventual consistency.

### 17.4. Backups and replicas follow distinct deletion schedules

Systems may combine:

- Deleting primary object versions and revoking associated KMS decryption capabilities per policy.
- Purging live search indexes and caches.
- Allowing immutable backups to age out per approved backup lifecycle while applying tombstones before serving restored data.
- Recording evidence of backup expiry or crypto-erasure where policy permits.

Never promise "instant purge across all backups" when underlying storage or policy behaves otherwise, nor treat deleting a KMS key as complete if plaintext copies or key backups remain elsewhere. **State exact deletion scope and limits honestly.**

## 18. Defense in depth across layers, not one SQL query

### 18.1. RLS example and its limits

PostgreSQL Row-Level Security (RLS) restricts rows per tenant. Illustrative migration—**do not run as the final fixture command**:

```sql
-- Illustration only; production must manage privileges,
-- connection pools, role bypass, and trusted identity.
ALTER TABLE dq_gov_quarantine_items
    ENABLE ROW LEVEL SECURITY;

ALTER TABLE dq_gov_quarantine_items
    FORCE ROW LEVEL SECURITY;

CREATE POLICY dq_gov_tenant_isolation
ON dq_gov_quarantine_items
FOR SELECT
USING (
    tenant_id =
    current_setting('app.trusted_tenant_id',TRUE)
);
```

**Critical preconditions:** `app.trusted_tenant_id` must be set **server-side from verified identity**, forbidding arbitrary SQL `SET`; app roles must lack `BYPASSRLS`/table ownership; connection pools must reset transaction-scoped settings reliably. **Tenant RLS alone cannot enforce case assignment, classification, purpose, expiry, or lifecycle state.** Never give users direct broad DB credentials, and note RLS does not protect object stores, brokers, or signed URLs.

### 18.2. Object storage requires object-version and scope checks

A raw reference:

```text
restricted:quarantine/Q-004
object_version=OBJ-V1
classification=INTERNAL
tenant=TENANT-A
expires=2026-12-20T12:00:00Z
```

A string pointer confers no authority. Backend services should:

- Withhold raw bucket/key paths from unprivileged callers.
- Bind temporary capabilities to **exact object version**, short TTL, purpose, tenant, and HTTP method.
- Re-evaluate retention on access, limiting post-revocation URL reuse—prefer a **proxy/gateway** whenever immediate revocation is required.
- Enforce encryption at rest and in transit, least-privilege KMS policies, and key rotation.
- Check object-versioning delete behavior: a delete marker may leave historical versions alive.
- Audit every raw read/export without logging tokens or payloads.

### 18.3. Brokers and DLQs carry independent retention

Purging a quarantine DB row does not erase Kafka/DLQ messages immediately. Broker retention follows topic TTLs, compaction, offsets, backups, and whether per-message deletion exists. If pre-TTL erasure is mandated, evaluate **architectural choices** such as reference-only DLQs, envelope encryption with controlled key lifecycles, strict broker ACLs, and native tombstones where supported—**never claim physical per-message erasure on append-only logs lacking it**.

### 18.4. Metrics, logs, and traces can leak data

**Never** place `email`, `phone`, or raw `order_id` in metric labels. Even `tenant_id` requires cardinality/permission review, as small-cohort metrics can expose individuals. Logs should keep strictly:

```text
trace_id / request_id
sanitized item token
action + allow/deny
reason_code
policy_version
tenant scope at appropriate aggregation
latency / error code
```

Keep `payload JSON`, signed URLs, bearer tokens, secrets, and PII-bearing stack traces out of logs. Keep any investigation **safe excerpts** in access-controlled storage with bounded TTLs.

### 18.5. "Hidden from UI" is not deletion

Q-005 disappears from investigator lists under `PURGE_PENDING`, yet bytes stay in object storage. **Visible-item counts must never replace verified deletion-coverage metrics.** Measure separately:

```text
payload_serving_blocked_n
pending_purge_n
purge_components_verified_n
purge_components_failed_n
expired_unheld_active_n
active_holds_review_due_n
verified_purged_n
backup_retention_exception_n
```

## 19. Auditing access, tracking approvals, and safe reporting

### 19.1. Audit both `ALLOW` and `DENY`

Auditing only successful reads hides cross-tenant probing and expired-item attempts. Record:

```text
who      -> trusted principal/session/workload ID
what     -> action and item opaque token
why      -> purpose and approval/case reference
when     -> event_at + collector_received_at (UTC)
where    -> trusted service/channel boundary
decision -> ALLOW / DENY / REVIEW / ERROR
reason   -> stable machine-readable reason code
policy   -> approved rule version and classification
```

**Never log raw payloads on `DENY`**: rejecting access while dumping raw input into error logs leaks data through telemetry.

### 19.2. Seeding sample audit events

```sql
INSERT INTO dq_gov_audit_events (
    audit_event_id,occurred_at,item_id,
    actor_id,action,decision,reason_code,
    policy_version,request_ref,approval_ref,
    evidence_ref
) VALUES
(
    'EV-001',
    TIMESTAMPTZ '2026-12-10 12:00:00+00',
    'Q-004','analyst-a','VIEW_METADATA',
    'ALLOW','BASE_SCOPE_OK','INTERNAL-DEMO-V1',
    'restricted:req/R01',NULL,'restricted:audit/EV-001'
),
(
    'EV-002',
    TIMESTAMPTZ '2026-12-10 12:00:01+00',
    'Q-004','analyst-a','READ_RAW_PAYLOAD',
    'DENY','NO_RAW_ENTITLEMENT','INTERNAL-DEMO-V1',
    'restricted:req/R02',NULL,'restricted:audit/EV-002'
),
(
    'EV-003',
    TIMESTAMPTZ '2026-12-10 12:00:02+00',
    'Q-003','analyst-a','VIEW_METADATA',
    'DENY','NOT_AUTHORIZED','INTERNAL-DEMO-V1',
    'restricted:req/R03',NULL,'restricted:audit/EV-003'
),
(
    'EV-004',
    TIMESTAMPTZ '2026-12-10 12:00:03+00',
    'Q-001','analyst-a','VIEW_METADATA',
    'DENY','RETENTION_EXPIRED','HIGH-DEMO-V1',
    'restricted:req/R05',NULL,'restricted:audit/EV-004'
),
(
    'EV-005',
    TIMESTAMPTZ '2026-12-10 12:00:04+00',
    'Q-005','analyst-a','VIEW_METADATA',
    'DENY','PURGE_PENDING','HIGH-DEMO-V1',
    'restricted:req/R07',NULL,'restricted:audit/EV-005'
);
```

These logs are **manually seeded**—no real API calls occurred. In production, audit events require integrity/correlation and must emit **after the authoritative decision**, preventing UIs from faking `ALLOW` logs ahead of backend authorization.

### 19.3. Monitoring decision and reason distributions

```sql
SELECT
    action,decision,reason_code,
    COUNT(*) AS event_n
FROM dq_gov_audit_events
WHERE occurred_at>=TIMESTAMPTZ
    '2026-12-10 00:00:00+00'
  AND occurred_at<TIMESTAMPTZ
    '2026-12-11 00:00:00+00'
GROUP BY action,decision,reason_code
ORDER BY action,decision,reason_code;
```

**Expected:** five fixture events (**1 `ALLOW`**, **4 `DENY`**). Never misread high `DENY` counts as bad data quality: they represent **authorization telemetry**, distinguishing legitimate policy denials from probing abuse.

### 19.4. Monitoring policy drift

Role grants and retention policies require change approval. Audit every edit to:

- Grant issuance/revocation, TTL, purpose, and case scope.
- Classification or data product ownership.
- Hold activation/release, legal basis, and effective timestamps.
- Required purge components, storage inventories, or backup policies.
- Access-decision logic, deployments/versions, and test proofs.
- Whether break-glass exceptions expired cleanly or stay active.

Never allow one operator to grant entitlements, run exports/replays, and purge audit logs without segregation and independent review.

## 20. Replays, exports, and moving data out of quarantine

### 20.1. Replay does not mean "if readable, resubmit it"

A safe replay requires:

```text
source object/version and digest verified
record still within allowed use/retention
approved replay request (requester != approver)
business source/correction policy version pinned
target pipeline and idempotency key specified
dedup/conflict handling and side-effect bounds
downstream schema/reference readiness
revalidation outcome and correction lineage saved
raw/sensitive outputs minimized
```

Q-004 holds `REQUEST_REPLAY`, which **does not authorize `RUN_REPLAY`**. Q-001 is expired and cannot replay under stale approvals past Dec 08. Q-002 is preserved under hold yet remains ineligible for routine replay past expiry.

### 20.2. Replay never extends original TTL

```text
Original item Q-004:
  quarantined_at = 2026-12-06 12:00 UTC
  retain_until   = 2026-12-20 12:00 UTC

Approved replay attempt at 2026-12-10:
  new processing run ID
  idempotency key
  no reset of Q-004 original retain_until
```

If a replay emits a **new record** that re-enters quarantine, policy must specify whether it gets a **valid new retention record** or inherits the original expiry—never permit retry loops to spawn fresh IDs indefinitely to hoard raw PII past retention.

### 20.3. Exports create new governance obligations

Before exporting raw records:

1. Verify a legitimate permitted purpose and prove redacted evidence cannot suffice.
2. Approve `EXPORT_RAW` explicitly for the exact items, tenant, version, and recipient.
3. Verify destination security posture, encryption, time-limited access, and zero public links.
4. Issue an export manifest: item refs/versions, destination, owner, expiry, audit receipt.
5. Bind **export lifecycle** to source quarantine expiry per policy—never claim sources are purged while exported files persist indefinitely.
6. Revoke access on approval expiry; monitor copies and downstream downloads.

Email attachments, CSV downloads, and log bundles are **derived copies**. Either include them in synchronized deletion scope or document a separate lawful retention decision.

### 20.4. Break-glass scenarios

Emergency production recovery may occasionally require raw inspection; break-glass mechanisms must enforce:

```text
separate privileged role not shared routinely
time-limited and case-bound
business/security owner approval where feasible
strong authentication and session recording
immediate alert to independent reviewer
automatic revocation
post-event justification and audit
legal/retention boundaries respected
```

**Break-glass never bypasses statutory deletion obligations or tenant isolation.** Any extraordinary exception must be explicitly defined under legal/privacy oversight—never assumed from debugging urgency.

## 21. Java 17+: pure-logic permission and retention evaluator

This Java 17 **policy simulation** touches no object stores, tokens, deletions, or external APIs. It:

- Accepts a pinned **`Instant asOf`**, avoiding non-reproducible `Instant.now()` calls.
- Separates `Item`, `Grant`, `Hold`, `AccessApproval`, `PurgeReceipt`, and `Action`.
- Checks **entitlements before inspecting item state**, avoiding existence leaks to unauthorized actors.
- Denies **expired**, `PURGE_PENDING`, and `PURGED` items.
- Prevents `Hold` records from overriding limits on **ordinary `READ/EXPORT/REPLAY`**.
- Returns **`APPROVAL_VALID_MORE_GATES_REQUIRED`** for approved privileged actions instead of claiming prechecks authorize immediate reading or exporting.
- Verifies **deletion receipt sets match the full defined component inventory**.

### 21.1. Complete Java source

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class QuarantineGovernanceDemo {
    enum Classification {
        INTERNAL(1), HIGH(2);

        final int rank;

        Classification(int rank) {
            this.rank = rank;
        }
    }

    enum ItemState {
        QUARANTINED, PURGE_PENDING, PURGED
    }

    enum Action {
        VIEW_METADATA,
        VIEW_REDACTED_EVIDENCE,
        READ_RAW_PAYLOAD,
        EXPORT_RAW,
        REQUEST_REPLAY,
        RUN_REPLAY
    }

    enum Purpose {
        DQ_REMEDIATION,
        APPROVED_REPLAY
    }

    enum AccessDecision {
        ALLOW_BASE_SCOPE,
        ALLOW_REQUEST_ONLY,
        APPROVAL_VALID_MORE_GATES_REQUIRED,
        NEEDS_SEPARATE_PRIVILEGED_APPROVAL,
        DENY_NOT_AUTHORIZED_OR_NOT_FOUND,
        DENY_ITEM_NOT_SERVEABLE,
        DENY_RETENTION_EXPIRED
    }

    enum PurgeDecision {
        ELIGIBLE,
        ACTIVE_HOLD,
        WITHIN_RETENTION,
        ALREADY_PENDING,
        ALREADY_PURGED
    }

    enum Component {
        QUARANTINE_OBJECT,
        SEARCH_INDEX,
        CACHE,
        DLQ_COPY,
        STAGING_COPY
    }

    enum ReceiptState {
        PENDING,
        ERROR,
        VERIFIED_DELETED,
        NOT_APPLICABLE
    }

    record Item(
        String itemId,
        String tenantId,
        String datasetId,
        String caseId,
        Classification classification,
        ItemState state,
        Instant quarantinedAt,
        Instant retainUntil,
        String policyVersion
    ) {
        Item {
            Objects.requireNonNull(itemId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(classification);
            Objects.requireNonNull(state);
            Objects.requireNonNull(quarantinedAt);
            Objects.requireNonNull(retainUntil);
            if (!retainUntil.isAfter(quarantinedAt)) {
                throw new IllegalArgumentException(
                    "Retention deadline is not after capture"
                );
            }
        }
    }

    record Grant(
        String principalId,
        String tenantId,
        String datasetId,
        String caseId,
        Action action,
        Purpose purpose,
        Classification clearance,
        Instant validFrom,
        Instant validUntil,
        Instant revokedAt
    ) {
        boolean matches(
            String actor,
            Item item,
            Action requestedAction,
            Purpose requestedPurpose,
            Instant asOf
        ) {
            return Objects.equals(principalId,actor)
                && Objects.equals(
                    tenantId,item.tenantId()
                )
                && Objects.equals(
                    datasetId,item.datasetId()
                )
                && Objects.equals(
                    caseId,item.caseId()
                )
                && action==requestedAction
                && purpose==requestedPurpose
                && clearance.rank>=
                    item.classification().rank
                && !asOf.isBefore(validFrom)
                && asOf.isBefore(validUntil)
                && (
                    revokedAt==null
                    || asOf.isBefore(revokedAt)
                );
        }
    }

    record Hold(
        String itemId,
        String requestedBy,
        String approvedBy,
        Instant approvedAt,
        Instant releasedAt,
        Instant reviewDueAt
    ) {
        boolean activeAt(Instant asOf) {
            return !Objects.equals(
                    requestedBy,approvedBy
                )
                && !asOf.isBefore(approvedAt)
                && (
                    releasedAt==null
                    || asOf.isBefore(releasedAt)
                );
        }
    }

    record AccessApproval(
        String itemId,
        String authorizedPrincipal,
        Action action,
        Purpose purpose,
        String requestedBy,
        String approvedBy,
        Instant approvedAt,
        Instant expiresAt
    ) {
        boolean matches(
            Item item,
            String actor,
            Action requestedAction,
            Purpose requestedPurpose,
            Instant asOf
        ) {
            return Objects.equals(
                    itemId,item.itemId()
                )
                && Objects.equals(
                    authorizedPrincipal,actor
                )
                && action==requestedAction
                && purpose==requestedPurpose
                && !Objects.equals(
                    requestedBy,approvedBy
                )
                && !asOf.isBefore(approvedAt)
                && asOf.isBefore(expiresAt);
        }
    }

    record Receipt(
        String itemId,
        Component component,
        boolean required,
        ReceiptState state,
        Instant verifiedAt,
        String evidenceRef
    ) {}

    record Request(
        String requestId,
        String principalId,
        String itemId,
        Action action,
        Purpose purpose
    ) {}

    static Instant t(String value) {
        return Instant.parse(value);
    }

    static List<Item> sampleItems() {
        return List.of(
            new Item(
                "Q-001","TENANT-A","orders-v1","CASE-001",
                Classification.HIGH,ItemState.QUARANTINED,
                t("2026-12-01T10:00:00Z"),
                t("2026-12-08T10:00:00Z"),
                "HIGH-DEMO-V1"
            ),
            new Item(
                "Q-002","TENANT-A","orders-v1","CASE-002",
                Classification.HIGH,ItemState.QUARANTINED,
                t("2026-12-01T11:00:00Z"),
                t("2026-12-08T11:00:00Z"),
                "HIGH-DEMO-V1"
            ),
            new Item(
                "Q-003","TENANT-B","orders-v1","CASE-003",
                Classification.INTERNAL,ItemState.QUARANTINED,
                t("2026-12-08T10:00:00Z"),
                t("2026-12-22T10:00:00Z"),
                "INTERNAL-DEMO-V1"
            ),
            new Item(
                "Q-004","TENANT-A","orders-v1","CASE-004",
                Classification.INTERNAL,ItemState.QUARANTINED,
                t("2026-12-06T12:00:00Z"),
                t("2026-12-20T12:00:00Z"),
                "INTERNAL-DEMO-V1"
            ),
            new Item(
                "Q-005","TENANT-A","orders-v1","CASE-005",
                Classification.HIGH,ItemState.PURGE_PENDING,
                t("2026-12-01T12:00:00Z"),
                t("2026-12-08T12:00:00Z"),
                "HIGH-DEMO-V1"
            ),
            new Item(
                "Q-006","TENANT-A","orders-v1","CASE-006",
                Classification.HIGH,ItemState.PURGED,
                t("2026-12-01T13:00:00Z"),
                t("2026-12-08T13:00:00Z"),
                "HIGH-DEMO-V1"
            )
        );
    }

    static Grant grant(
        String principal,
        String tenant,
        String caseId,
        Action action,
        Purpose purpose,
        Classification clearance
    ) {
        return new Grant(
            principal,tenant,"orders-v1",caseId,
            action,purpose,clearance,
            t("2026-12-01T00:00:00Z"),
            t("2026-12-15T00:00:00Z"),null
        );
    }

    static List<Grant> sampleGrants() {
        return List.of(
            grant(
                "analyst-a","TENANT-A","CASE-004",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION,
                Classification.INTERNAL
            ),
            grant(
                "analyst-a","TENANT-A","CASE-004",
                Action.VIEW_REDACTED_EVIDENCE,
                Purpose.DQ_REMEDIATION,
                Classification.INTERNAL
            ),
            grant(
                "analyst-b","TENANT-B","CASE-003",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION,
                Classification.INTERNAL
            ),
            grant(
                "analyst-a","TENANT-A","CASE-001",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION,
                Classification.HIGH
            ),
            grant(
                "analyst-a","TENANT-A","CASE-002",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION,
                Classification.HIGH
            ),
            grant(
                "analyst-a","TENANT-A","CASE-005",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION,
                Classification.HIGH
            ),
            grant(
                "analyst-a","TENANT-A","CASE-006",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION,
                Classification.HIGH
            ),
            grant(
                "resolver-a","TENANT-A","CASE-004",
                Action.REQUEST_REPLAY,
                Purpose.APPROVED_REPLAY,
                Classification.INTERNAL
            ),
            grant(
                "raw-reader-a","TENANT-A","CASE-004",
                Action.READ_RAW_PAYLOAD,
                Purpose.DQ_REMEDIATION,
                Classification.INTERNAL
            )
        );
    }

    static List<Hold> sampleHolds() {
        return List.of(
            new Hold(
                "Q-002","compliance_requester",
                "independent_compliance_approver",
                t("2026-12-05T09:00:00Z"),null,
                t("2026-12-20T09:00:00Z")
            )
        );
    }

    static List<AccessApproval> sampleApprovals() {
        return List.of(
            new AccessApproval(
                "Q-004","raw-reader-a",
                Action.READ_RAW_PAYLOAD,
                Purpose.DQ_REMEDIATION,
                "raw-reader-a",
                "independent_security_approver",
                t("2026-12-10T11:00:00Z"),
                t("2026-12-10T13:00:00Z")
            )
        );
    }

    static AccessDecision evaluateAccess(
        Item item,
        String actor,
        Action action,
        Purpose purpose,
        Instant asOf,
        List<Grant> grants,
        List<AccessApproval> approvals
    ) {
        if (item==null) {
            return AccessDecision
                .DENY_NOT_AUTHORIZED_OR_NOT_FOUND;
        }
        boolean entitled = grants.stream().anyMatch(
            g -> g.matches(
                actor,item,action,purpose,asOf
            )
        );
        if (!entitled) {
            return AccessDecision
                .DENY_NOT_AUTHORIZED_OR_NOT_FOUND;
        }
        if (item.state()!=ItemState.QUARANTINED) {
            return AccessDecision
                .DENY_ITEM_NOT_SERVEABLE;
        }
        if (!asOf.isBefore(item.retainUntil())) {
            return AccessDecision
                .DENY_RETENTION_EXPIRED;
        }
        if (action==Action.REQUEST_REPLAY) {
            return AccessDecision.ALLOW_REQUEST_ONLY;
        }
        if (action==Action.READ_RAW_PAYLOAD
                || action==Action.EXPORT_RAW
                || action==Action.RUN_REPLAY) {
            boolean approved = approvals.stream().anyMatch(
                a -> a.matches(
                    item,actor,action,purpose,asOf
                )
            );
            return approved
                ? AccessDecision
                    .APPROVAL_VALID_MORE_GATES_REQUIRED
                : AccessDecision
                    .NEEDS_SEPARATE_PRIVILEGED_APPROVAL;
        }
        return AccessDecision.ALLOW_BASE_SCOPE;
    }

    static PurgeDecision evaluatePurge(
        Item item,
        Instant asOf,
        List<Hold> holds
    ) {
        if (item.state()==ItemState.PURGED) {
            return PurgeDecision.ALREADY_PURGED;
        }
        if (item.state()==ItemState.PURGE_PENDING) {
            return PurgeDecision.ALREADY_PENDING;
        }
        if (asOf.isBefore(item.retainUntil())) {
            return PurgeDecision.WITHIN_RETENTION;
        }
        boolean activeHold = holds.stream().anyMatch(
            h -> Objects.equals(
                h.itemId(),item.itemId()
            ) && h.activeAt(asOf)
        );
        return activeHold
            ? PurgeDecision.ACTIVE_HOLD
            : PurgeDecision.ELIGIBLE;
    }

    static boolean required(Component component) {
        return switch (component) {
            case QUARANTINE_OBJECT, SEARCH_INDEX, CACHE
                -> true;
            case DLQ_COPY, STAGING_COPY -> false;
        };
    }

    static boolean receiptsComplete(
        String itemId,
        List<Receipt> receipts
    ) {
        Map<Component,Receipt> byComponent =
            new EnumMap<>(Component.class);
        for (Receipt r : receipts) {
            if (!Objects.equals(r.itemId(),itemId)) {
                return false;
            }
            if (byComponent.putIfAbsent(
                    r.component(),r
                )!=null) {
                return false;
            }
        }
        // The five-component inventory is an approved
        // fixture assumption; production inventory must
        // come from an authoritative per-item manifest.
        if (byComponent.size()!=Component.values().length) {
            return false;
        }
        for (Component component : Component.values()) {
            Receipt r = byComponent.get(component);
            if (r==null
                    || r.required()!=required(component)) {
                return false;
            }
            if (r.required()) {
                if (r.state()!=ReceiptState.VERIFIED_DELETED
                        || r.verifiedAt()==null
                        || r.evidenceRef()==null
                        || r.evidenceRef().isBlank()) {
                    return false;
                }
            } else if (
                r.state()!=ReceiptState.NOT_APPLICABLE
                && r.state()!=ReceiptState.VERIFIED_DELETED
            ) {
                return false;
            } else if (
                r.evidenceRef()==null
                || r.evidenceRef().isBlank()
                || (
                    r.state()==ReceiptState.VERIFIED_DELETED
                    && r.verifiedAt()==null
                )
            ) {
                return false;
            }
        }
        return true;
    }

    static Receipt receipt(
        String itemId,
        Component component,
        ReceiptState state
    ) {
        boolean isRequired = required(component);
        Instant when = state==ReceiptState.VERIFIED_DELETED
            ? t("2026-12-09T08:00:00Z") : null;
        String evidence = switch (state) {
            case VERIFIED_DELETED ->
                "restricted:receipt/" + itemId
                    + "/" + component;
            case NOT_APPLICABLE ->
                "restricted:inventory/not-applicable/"
                    + itemId + "/" + component;
            default -> null;
        };
        return new Receipt(
            itemId,component,isRequired,
            state,when,evidence
        );
    }

    static List<Receipt> receiptsFor(
        String itemId,
        boolean objectDeletionSucceeded
    ) {
        return List.of(
            receipt(
                itemId,Component.QUARANTINE_OBJECT,
                objectDeletionSucceeded
                    ? ReceiptState.VERIFIED_DELETED
                    : ReceiptState.ERROR
            ),
            receipt(
                itemId,Component.SEARCH_INDEX,
                ReceiptState.VERIFIED_DELETED
            ),
            receipt(
                itemId,Component.CACHE,
                ReceiptState.VERIFIED_DELETED
            ),
            receipt(
                itemId,Component.DLQ_COPY,
                ReceiptState.NOT_APPLICABLE
            ),
            receipt(
                itemId,Component.STAGING_COPY,
                ReceiptState.NOT_APPLICABLE
            )
        );
    }

    static void expect(
        Object actual,
        Object expected,
        String label
    ) {
        if (!Objects.equals(actual,expected)) {
            throw new AssertionError(
                label + ": expected=" + expected
                    + " actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        Instant asOf = t("2026-12-10T12:00:00Z");
        List<Item> items = sampleItems();
        Map<String,Item> indexed = new HashMap<>();
        for (Item item : items) {
            if (indexed.putIfAbsent(
                    item.itemId(),item
                )!=null) {
                throw new AssertionError(
                    "Duplicate item id"
                );
            }
        }
        List<Grant> grants = sampleGrants();
        List<Hold> holds = sampleHolds();

        List<Request> requests = List.of(
            new Request(
                "R01","analyst-a","Q-004",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R02","analyst-a","Q-004",
                Action.READ_RAW_PAYLOAD,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R03","analyst-a","Q-003",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R04","analyst-b","Q-003",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R05","analyst-a","Q-001",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R06","analyst-a","Q-002",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R07","analyst-a","Q-005",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R08","analyst-a","Q-006",
                Action.VIEW_METADATA,
                Purpose.DQ_REMEDIATION
            ),
            new Request(
                "R09","resolver-a","Q-004",
                Action.REQUEST_REPLAY,
                Purpose.APPROVED_REPLAY
            )
        );

        List<AccessDecision> expected = List.of(
            AccessDecision.ALLOW_BASE_SCOPE,
            AccessDecision.DENY_NOT_AUTHORIZED_OR_NOT_FOUND,
            AccessDecision.DENY_NOT_AUTHORIZED_OR_NOT_FOUND,
            AccessDecision.ALLOW_BASE_SCOPE,
            AccessDecision.DENY_RETENTION_EXPIRED,
            AccessDecision.DENY_RETENTION_EXPIRED,
            AccessDecision.DENY_ITEM_NOT_SERVEABLE,
            AccessDecision.DENY_ITEM_NOT_SERVEABLE,
            AccessDecision.ALLOW_REQUEST_ONLY
        );

        for (int i=0;i<requests.size();i++) {
            Request request = requests.get(i);
            AccessDecision decision = evaluateAccess(
                indexed.get(request.itemId()),
                request.principalId(),
                request.action(),request.purpose(),
                asOf,grants,List.of()
            );
            expect(
                decision,expected.get(i),
                request.requestId()
            );
            System.out.println(
                request.requestId() + "=" + decision
            );
        }

        Item q004 = indexed.get("Q-004");
        AccessDecision beforeApproval = evaluateAccess(
            q004,"raw-reader-a",
            Action.READ_RAW_PAYLOAD,
            Purpose.DQ_REMEDIATION,
            asOf,grants,List.of()
        );
        expect(
            beforeApproval,
            AccessDecision
                .NEEDS_SEPARATE_PRIVILEGED_APPROVAL,
            "RAW_WITHOUT_APPROVAL"
        );
        AccessDecision afterApproval = evaluateAccess(
            q004,"raw-reader-a",
            Action.READ_RAW_PAYLOAD,
            Purpose.DQ_REMEDIATION,
            asOf,grants,sampleApprovals()
        );
        expect(
            afterApproval,
            AccessDecision
                .APPROVAL_VALID_MORE_GATES_REQUIRED,
            "RAW_WITH_APPROVAL"
        );
        System.out.println(
            "raw without approval=" + beforeApproval
        );
        System.out.println(
            "raw with approval=" + afterApproval
        );

        List<PurgeDecision> expectedPurge = List.of(
            PurgeDecision.ELIGIBLE,
            PurgeDecision.ACTIVE_HOLD,
            PurgeDecision.WITHIN_RETENTION,
            PurgeDecision.WITHIN_RETENTION,
            PurgeDecision.ALREADY_PENDING,
            PurgeDecision.ALREADY_PURGED
        );
        for (int i=0;i<items.size();i++) {
            Item item = items.get(i);
            PurgeDecision result = evaluatePurge(
                item,asOf,holds
            );
            expect(
                result,expectedPurge.get(i),
                "PURGE_" + item.itemId()
            );
            System.out.println(
                item.itemId() + " purge=" + result
            );
        }

        expect(
            receiptsComplete(
                "Q-005",receiptsFor("Q-005",false)
            ),
            false,"Q005_RECEIPTS_INCOMPLETE"
        );
        expect(
            receiptsComplete(
                "Q-006",receiptsFor("Q-006",true)
            ),
            true,"Q006_RECEIPTS_COMPLETE"
        );
        System.out.println(
            "Q-005 complete=false, Q-006 complete=true"
        );
    }
}
```

### 21.2. Expected output

```text
R01=ALLOW_BASE_SCOPE
R02=DENY_NOT_AUTHORIZED_OR_NOT_FOUND
R03=DENY_NOT_AUTHORIZED_OR_NOT_FOUND
R04=ALLOW_BASE_SCOPE
R05=DENY_RETENTION_EXPIRED
R06=DENY_RETENTION_EXPIRED
R07=DENY_ITEM_NOT_SERVEABLE
R08=DENY_ITEM_NOT_SERVEABLE
R09=ALLOW_REQUEST_ONLY
raw without approval=NEEDS_SEPARATE_PRIVILEGED_APPROVAL
raw with approval=APPROVAL_VALID_MORE_GATES_REQUIRED
Q-001 purge=ELIGIBLE
Q-002 purge=ACTIVE_HOLD
Q-003 purge=WITHIN_RETENTION
Q-004 purge=WITHIN_RETENTION
Q-005 purge=ALREADY_PENDING
Q-006 purge=ALREADY_PURGED
Q-005 complete=false, Q-006 complete=true
```

### 21.3. Why `APPROVAL_VALID_MORE_GATES_REQUIRED` instead of `ALLOW_READ_NOW`?

Approval checks verify actor, action, item, purpose, and time window, yet production must also check **session, exact object version, token lifetime, storage IAM, DLP, zero revocation, side effects**, and audit logging. Returning `ALLOW_READ_NOW` from a pure logic check could mislead learners into assuming an approval row alone suffices to fetch raw bytes. **Nothing in this lesson actually reads raw data or executes replays.**

### 21.4. The Java demo is not a complete security enforcement layer

- Actors, grants, and holds are hardcoded without IdP integration or cryptographic approval signatures.
- Role flags model **materialized entitlements** without service principals, privileged commands, or explicit deny overrides.
- No DB locks or transactions guard hold/purge races, and no live object tokens or ACLs run.
- Receipt `evidenceRef` values are illustrative strings without storage signatures, version checks, or backup state.
- `NOT_APPLICABLE` assumes an already-reviewed inventory; production requires authoritative manifests.
- Java uses UTC `Instant` and fixture durations rather than local calendar dates/timezones.
- No legal policy engine or data-subject request handler runs here.
- `PURGED` is seeded as fixture input; real certification requires proving **byte/lifecycle erasure**, not trusting an enum.
- Nothing creates or downloads files, emits sensitive data, or deletes real storage.

**The goal is verifying SQL/Java logic parity**, not certifying production compliance.

## 22. Governing policy changes and avoiding retention drift

### 22.1. Policy versions are not arbitrary config toggles

A policy change such as:

```text
HIGH-DEMO-V1: 7 days from quarantined_at
HIGH-DEMO-V2: 3 days from quarantined_at
```

does not authorize blindly executing:

```sql
-- ANTI-PATTERN: overwriting persisted TTLs without policy
-- applicability, legal review, and transition safeguards.
UPDATE dq_gov_quarantine_items
SET retain_until=quarantined_at+INTERVAL '3 days'
WHERE classification='HIGH';
```

That risks purging records before mandatory hold/legal minimums or violating active transitions. Every policy shift needs:

1. Policy owner and legal/privacy approval where applicable.
2. Effective timestamp and an explicit **applies-to-new-only** vs **retroactive migration** rationale.
3. Impact analysis: how many items, holds, and pending tasks shift deadlines.
4. Dry run outputting exact item IDs and versions impacted.
5. Transition plan, owner, notifications, and rollback plan (acknowledging purged bytes cannot roll back).
6. Boundary, precedence, and audit-artifact testing.
7. Post-deploy verification comparing expected policy deadlines against stored values.

### 22.2. Never stretch TTL silently on tenant or classification edits

If an item reclassifies from `INTERNAL` to `HIGH`, **access must tighten and retention rules change**. Never leave 14 days intact or abruptly drop to 7 days without an approved policy migration. Record:

```text
old_classification and evidence
new_classification and approval
effective_at
old_retention_decision + original_deadline
new_retention_decision if policy applies
access revocation/change impact
purge task and downstream copy implications
```

Under no circumstance should **permissions automatically expand** upon reclassification. Reassigning tenant ownership must update object IAM, grants, RLS, search index ACLs, and audits—never merely `UPDATE tenant_id`.

### 22.3. Boundary tests around deadline timestamps

For Q-004:

```text
retain_until = 2026-12-20 12:00:00Z

2026-12-20 11:59:59Z:
  may satisfy TIME_CONDITION

2026-12-20 12:00:00Z:
  expired, routine access DENY

2026-12-20 12:00:01Z:
  expired, purge eligibility depends on hold/state
```

This lesson uses **`as_of < retain_until`** for serving and **`as_of >= retain_until`** for expiry evaluation. Using `<=` in both places creates an instant where an item is simultaneously serveable and purge-eligible.

### 22.4. Clock skew and replica lag

Anchor decisions to one consistent clock (authoritative DB UTC or trusted time service) rather than mixing client clocks with DB timestamps. Read replicas can lag on `PURGE_PENDING` or revoked grants; where instant revocation is mandatory, route checks through an **authoritative authorization gateway** or strong-consistency store.

Short-lived JWTs/URLs expire accurately only under synchronized clocks; monitor skew, token TTL, and server-side enforcement. **Never delegate retention enforcement to clients.**

### 22.5. Expiry history stays intact under active holds

A held item shows:

```text
original_retain_until = 2026-12-08 11:00Z
active_hold_since      = 2026-12-05 09:00Z
hold_review_due_at     = 2026-12-20 09:00Z
current_purge_allowed  = false
routine_raw_read       = false
```

These states hold simultaneously without conflict. When released on Dec 21, `retain_until` does not extend to Dec 28; the item is already overdue and enters purge scheduling per policy.

## 23. Operational monitoring and quarantine SLIs/SLOs

### 23.1. Every metric needs clear semantics and grain

| Metric | Grain / unit | Meaning |
| --- | --- | --- |
| `quarantine_items_active_n` | Distinct item keys | Items in `state=QUARANTINED` |
| `quarantine_items_expired_unheld_n` | Distinct eligible keys | Expired records without holds still in `QUARANTINED` |
| `quarantine_items_expired_held_n` | Distinct held keys | Past TTL with approved active hold |
| `quarantine_hold_review_overdue_n` | Distinct holds | Past `review_due_at` without release or review |
| `quarantine_purge_pending_n` | Distinct items | Serving locked, erasure incomplete |
| `quarantine_purge_error_n` | Distinct tasks | Storage deletion failures needing action |
| `quarantine_purge_required_steps_complete_pct` | Required component steps | Share with verified receipts in approved scope |
| `quarantine_purge_completion_latency_seconds` | Task lifecycle | Elapsed time from eligible/queued to verified |
| `quarantine_expired_payload_access_denied_n` | Access decisions | Post-TTL read attempts rejected |
| `quarantine_cross_tenant_denied_n` | Access decisions | Cross-tenant probes blocked (restricted reporting) |
| `quarantine_raw_export_n` | Approved export actions | Exports/recipients carrying separate lifecycles |
| `quarantine_replay_approval_coverage_pct` | Replay runs | Runs backed by approval, idempotency, source evidence |
| `quarantine_audit_collector_freshness_seconds` | Telemetry | Whether audit collectors stay healthy |

**Never** place `item_id`, `customer_id`, or email into metric labels; that causes high cardinality and leaks PII. Distinguish `0` events during collector outages (`UNKNOWN/MONITOR_STALE`) from "zero policy breaches."

### 23.2. Operational SLOs are not statutory law

An organization **might** set operational targets such as:

```text
100% routine read denied at or after retain_until
100% active holds have current authorization
100% PURGED declarations have required receipts
95% eligible purge tasks verified within 24 hours
all purge failures routed to an on-call owner
```

These are **illustrative operational targets**, not legal standards. A 95% latency SLO never authorizes retaining 5% of expired PII past legal deadlines; it merely guides ops alerting. **Hard privacy/retention gates still enforce 100% access blocking** regardless of dashboard averages.

### 23.3. SQL measuring backlog lag at cutoff

```sql
WITH clock AS (
    SELECT TIMESTAMPTZ
        '2026-12-10 12:00:00+00' AS as_of
)
SELECT
    q.item_id,q.lifecycle_state,
    q.retain_until,q.purge_requested_at,
    EXTRACT(EPOCH FROM (
        c.as_of-q.retain_until
    ))::bigint AS seconds_since_retention_deadline,
    CASE
        WHEN q.purge_requested_at IS NULL
            THEN NULL
        ELSE EXTRACT(EPOCH FROM (
            c.as_of-q.purge_requested_at
        ))::bigint
    END AS seconds_since_purge_requested
FROM dq_gov_quarantine_items AS q
CROSS JOIN clock AS c
WHERE q.retain_until<=c.as_of
  AND q.lifecycle_state<>'PURGED'
ORDER BY q.retain_until;
```

Q-001, Q-002, and Q-005 show positive overdue seconds. Q-002 carries an active hold so **exclude it from eligible-purge SLA breaches**. Post-claim, Q-001 shows `purge_requested_at = as_of`; Q-005 was queued earlier so `seconds_since_purge_requested > 0`. Avoid mixing `CURRENT_TIMESTAMP` with pinned fixture cutoffs when reproducibility matters.

### 23.4. Quality and compliance slicing

Aggregate metrics by:

```text
approved policy_version
classification bucket
tenant grouping where authorized
dataset family
error category / source system
purge component class
age band and hold state
```

One tenant holding 1 `HIGH` item under hold can itself be sensitive metadata; apply **small-cell suppression** where needed and avoid broadcasting cross-tenant dashboards broadly.

### 23.5. Signals that never substitute for one another

```text
retention gate PASS != DQ rule PASS
no access DENY events != nobody tried access
purge request queued != bytes removed
database row removed != object version deleted
object delete acknowledged != backups/copies verified
hold active != raw read authorized
source record replayed != revalidation PASS
quarantine empty != source data complete/valid
```

A dashboard reporting `quarantine_item_count = 0` may indicate **stalled ingestion**, all items purged, stale telemetry collectors, or dropped logs. Pair quarantine views with independent source/manifest/rule-coverage monitoring rather than equating empty quarantine with high source quality.

## 24. Runbook for incomplete purges and unauthorized access

### 24.1. Expired item still marked `QUARANTINED`

Example Q-001:

1. Verify `retain_until`, policy version, classification, source clock, and `as_of`.
2. Check active holds/restrictions inside the same transaction—never trust cached flags.
3. Verify no sibling worker already claimed or purged the item.
4. Ensure gateway blocks routine reads immediately at deadline even before worker pickup.
5. Claim `PURGE_PENDING`, enqueue outbox/task, and materialize the required component manifest.
6. Delete idempotently across storage adapters and persist receipts.
7. Reconcile all representations, scrub locators, and write `PURGED` + minimal tombstone.
8. Measure queue lag and fix backlog root causes rather than stretching TTLs to look green.

### 24.2. Object deletion timeout

Example Q-005:

```text
Incident category: PURGE_PARTIAL_FAILURE
Item: Q-005 (restricted reference)
Source policy: HIGH-DEMO-V1, expired
Serving state: blocked (PURGE_PENDING)
Required receipts: 2/3 verified
Failed component: QUARANTINE_OBJECT
Known error: OBJECT_DELETE_TIMEOUT
Unknown: actual object state after timeout
Immediate owner: storage deletion on-call
```

Actions:

- Verify object key and version from the claimed task, not arbitrary caller input.
- Inspect provider state/versioning via storage API—do not read raw payloads just to check existence.
- Retry deletion idempotently with backoff and explicit attempt IDs.
- Check IAM permissions, bucket policies, object-lock/immutability settings, and conflicting retention rules.
- Upon obtaining a **verified deletion receipt**, audit remaining required components.
- Require independent verification before moving to `PURGED`.
- If immutable storage or legal policy blocks deletion, escalate to legal/security with evidence and **accurate status** rather than faking `SUCCESS`.

### 24.3. Cross-tenant access incident

If `analyst-a` reads Q-003 metadata or payload belonging to `TENANT-B`:

1. Isolate/revoke compromised sessions, URL tokens, or grants per policy.
2. Record timestamp, resource/version, entitlement, role, and tenant path.
3. Identify which API, RLS, object IAM, cache, or search layer permitted the tenant crossover.
4. Audit the true scope of served or exported data, not just HTTP request counts.
5. Notify security, privacy, and tenant owners per incident policy.
6. Patch root causes, add negative cross-tenant regression tests, and tighten alerts.
7. Never paste raw PII into postmortems; cite restricted evidence refs.

**Never merge a privacy-access incident into "invalid data count"**: it is a security/governance breach distinct from rule failures even though both involve quarantine.

### 24.4. Overdue hold review

Passing `review_due_at` neither authorizes instant purge nor indefinite silent retention:

1. Alert the hold owner and reviewer with overdue duration.
2. Verify whether lawful/approved basis, scope, and preservation need remain valid.
3. Close/release or formally extend with fresh approval per policy.
4. Upon release, re-check expiry and queue purges immediately if overdue.
5. Propagate the release decision to held backups and secondary copies.

### 24.5. Never trade privacy to speed up RCA

To debug quickly without downloading all quarantine records:

- Start with **redacted samples** or synthetic reproducers.
- Use controlled enclaves/secure viewers rather than raw file downloads.
- Pull strictly case- and purpose-scoped IDs instead of bulk-extracting entire tenants.
- When raw exports are unavoidable, enforce explicit approval, DLP, encryption, and expiry.
- Preserve lineage from findings back to pipeline fixes without multiplying payload copies.

**Healthy operations reduce how often anyone needs raw reads**, rather than rubber-stamping raw access faster.

## 25. Testing the governance system itself

### 25.1. Test access rules like critical business logic

Regression suites require both **positive tests** (in-scope investigators read valid metadata) and **negative tests** (cross-tenant, expired, revoked grants, wrong purpose, pending delete, unauthorized exports). Negative-only tests pass even on a broken `return DENY` stub; positive-only tests pass even on `return ALLOW`.

### 25.2. Boundary tests at exact expiry instants

```text
Given item.retain_until = 2026-12-20T12:00:00Z

At 11:59:59Z:
  time gate may pass (subject to all other ABAC)

At 12:00:00Z:
  routine access denied
  purge eligibility if no hold + correct state

At 12:00:01Z:
  routine access still denied

If approved hold active:
  purge not eligible
  routine access still denied after expiry
```

### 25.3. Mutation tests for lifecycle completion

```text
Object receipt missing:
  PURGE_PENDING, not PURGED

Receipt exists but wrong object version:
  not verified

Search+cache verified, object ERROR:
  not verified

Missing required component from manifest:
  not verified

Optional DLQ marked N/A without inventory basis:
  not verified

All required receipts authenticated and matching scope:
  may proceed to final verification transaction
```

Checking `task_state='VERIFIED'` without validating components proves nothing; checking object-delete exit codes while ignoring backups/indexes falls equally short.

## 26. Matrix of 90 permission and retention test scenarios

Every test records **policy version, classification, role/grant, item/tenant, purpose, `as_of`, expected decision, and evidence**. Tests use synthetic policy/demo fixtures—never declare real legal TTLs for live organizations.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | `analyst-a` has metadata grant on Q-004, unexpired | `ALLOW_BASE_SCOPE` |
| T02 | `analyst-a` lacks raw grant on Q-004 | Deny; metadata permission never implies raw |
| T03 | `analyst-a` requests TENANT-B Q-003 | Generic deny; hide item existence |
| T04 | `analyst-b` requests in-scope Q-003 metadata | Allow within TTL |
| T05 | `analyst-a` metadata Q-001 post-expiry | `DENY_RETENTION_EXPIRED` |
| T06 | `analyst-a` metadata Q-002 expired with active hold | Deny routine access |
| T07 | `analyst-a` metadata Q-005 purge pending | `DENY_ITEM_NOT_SERVEABLE` |
| T08 | `analyst-a` metadata Q-006 purged | `DENY_ITEM_NOT_SERVEABLE` |
| T09 | `resolver-a` `REQUEST_REPLAY` on Q-004 | `ALLOW_REQUEST_ONLY` only |
| T10 | `resolver-a` attempts `RUN_REPLAY` with `REQUEST_REPLAY` grant | Deny on action mismatch |
| T11 | `raw-reader-a` holds raw grant without approval | `NEEDS_SEPARATE_PRIVILEGED_APPROVAL` |
| T12 | `raw-reader-a` holds grant + independent approval for Q-004 | Precheck valid; IAM/session gates still apply |
| T13 | Valid raw approval expired | Reject approval; deny privileged op |
| T14 | Approval self-approved by requester | Reject under separation of duties |
| T15 | Approval for Q-004 raw read used for `EXPORT` | Deny; wrong action |
| T16 | Approval matches action but differs in purpose | Deny; purpose-bound |
| T17 | Actor alters tenant via client request param | Server uses authenticated tenant; blocks bypass |
| T18 | Actor holds TENANT-A grant, queries TENANT-B | Deny even for `INTERNAL` |
| T19 | Actor right tenant, wrong `case_id` | Deny |
| T20 | Actor right case, wrong `dataset_id` | Deny |
| T21 | Actor `INTERNAL` clearance queries `HIGH` | Deny |
| T22 | Actor `HIGH` clearance queries in-scope `INTERNAL` | Allow if all other gates pass |
| T23 | Grant revoked prior to `as_of` | Deny |
| T24 | Grant `valid_from` after `as_of` | Deny |
| T25 | Grant `valid_until` equals `as_of` | Deny; upper bound exclusive |
| T26 | Grant missing policy-required approval audit/ref | Deny / route review |
| T27 | Item classification `NULL`/unknown | Deny by default; never assume `INTERNAL` |
| T28 | Policy service unavailable | Fail closed, alert, never fallback-allow |
| T29 | Item carries unknown lifecycle enum | Reject incomplete context; never serve |
| T30 | `as_of < retain_until` by 1 second | Passes time gate; ABAC still enforced |
| T31 | `as_of == retain_until` | Routine access denied |
| T32 | `as_of > retain_until` | Routine access denied |
| T33 | Q-001 expired/unheld/quarantined | Eligible for purge |
| T34 | Q-002 expired/active approved hold | Purge blocked; hold review tracked |
| T35 | Q-003 `INTERNAL` within 14-day TTL | Not eligible for purge |
| T36 | Q-004 `INTERNAL` within 14-day TTL | Not eligible for purge |
| T37 | Q-005 expired and `PURGE_PENDING` | Do not spawn duplicate claim |
| T38 | Q-006 state `PURGED` | Do not create new purge task |
| T39 | Q-002 hold released post-TTL | Immediately purge-eligible if no other hold |
| T40 | Hold released pre-TTL | Do not purge before original `retain_until` |
| T41 | Self-approved hold | Governance reject / escalation |
| T42 | Hold missing basis/approval version | Invalid hold |
| T43 | Hold past `review_due_at` without release | Escalate; never delete silently |
| T44 | Investigator updates `retain_until` upon read | Policy violation |
| T45 | Replay spawns duplicate quarantine copy resetting TTL forever | Reject / flag retention evasion |
| T46 | Policy `HIGH` 7 days from `quarantined_at` | `retain_until` equals +168 hours |
| T47 | Policy `INTERNAL` 14 days from `quarantined_at` | `retain_until` equals +336 hours |
| T48 | Using `source_event_at` instead of `quarantined_at` | Clock basis mismatch caught |
| T49 | Using local calendar date against exact UTC hour policy | Boundary test fails |
| T50 | Policy V2 shortens TTL retroactively without review | Migration/approval gate blocks |
| T51 | Policy V2 lengthens TTL via config flag alone | Does not auto-extend existing items |
| T52 | Classification shifts `INTERNAL -> HIGH` | Re-evaluate ACL/retention via approved migration |
| T53 | `HIGH` grant covers entire tenant without case scope | Least-privilege test fails |
| T54 | Same signed URL stays valid after grant revocation | Token lifetime/revocation test fails |
| T55 | Object store permits reading Q-003 despite DB RLS deny | Cross-layer authorization incident |
| T56 | Connection pool leaks Tenant A context to Tenant B request | Tenant isolation test fails |
| T57 | Purge service account also holds raw-read permission | Separation-of-duties failure |
| T58 | UI hides raw button while API still serves bytes | Backend authorization failure |
| T59 | Metadata API exposes `payload_object_ref` | Sensitive locator leak |
| T60 | Bulk export lacks destination/recipient lifecycle | Export governance rejects |
| T61 | Replay executes with only `REQUEST_REPLAY` grant | Deny execution; require approved run |
| T62 | Approved replay run over expired source | Deny routine replay |
| T63 | Replay retry generates fresh arbitrary idempotency keys | Duplicate processing risk / gate fail |
| T64 | Raw payload leaked into logs/traces/metrics | Privacy/security check fails |
| T65 | Metric label uses `item_id` or `email` | High cardinality/privacy check fails |
| T66 | Access `DENY` audit logs raw payload | Audit sanitization failure |
| T67 | Retention sweeper selects Q-001 | Picks solely unheld eligible item |
| T68 | Sweeper selects Q-002 during active hold | Hold/purge race test fails |
| T69 | Two sweepers claim Q-001 concurrently | Row-lock/idempotency blocks double task |
| T70 | Hold approval runs concurrently with purge claim | Requires shared item lock/serialization |
| T71 | Purge claim flips state and enqueues task | Does not claim bytes deleted |
| T72 | Q-005 holds SEARCH and CACHE receipts, OBJECT ERROR | Must not transition to `PURGED` |
| T73 | Object deletion timeout | State unknown; query provider/retry idempotently |
| T74 | Delete marker exists while prior version survives | Not verified deleted across required versions |
| T75 | Receipt lacks exact object/version ID | Rejected; unverified |
| T76 | Required component row absent from plan | Unverified even if `BOOL_AND` yields true |
| T77 | Optional DLQ marked `NOT_APPLICABLE` without basis | Unverified |
| T78 | Q-006 holds 3/3 required receipts in fixture | Verified within demo; live provider proofs still needed |
| T79 | Q-006 `PURGED` yet payload locator stays non-null | Scrubbing/integrity control fails |
| T80 | Q-005 disappears from UI while object stays alive | Cannot claim physical deletion |
| T81 | Backups retain raw bytes past primary purge | Record backup lifecycle/restore limits |
| T82 | Backup restore resurrects Q-005 | Enforce tombstone/re-erase prior to serving |
| T83 | Client self-submits purge receipt | Reject untrusted evidence |
| T84 | Task `VERIFIED` while required component `ERROR` | Audit inconsistency; block `PURGED` |
| T85 | Metrics halt because collector died | State `UNKNOWN/STALE`, never healthy zero |
| T86 | Quarantine count = 0 because ingestion failed | Source/manifest checks detect blindness |
| T87 | Access log records `ALLOW` only | Missing `DENY`/abuse audit coverage |
| T88 | Break-glass approval expires while token stays active | Revocation/short-TTL check fails |
| T89 | Legal hold used by investigator as export approval | Deny; distinct purposes and actions |
| T90 | Item purged yet audit tombstone keeps raw PII | Deletion/privacy lifecycle failure |

### 26.1. Three essential mutation tests

**Mutation A — Hold is not read authorization:** Place Q-002 under an active hold and request `READ_RAW` past `retain_until`. Test must **DENY routine access** and **block purging** until released; failing either check is a bug.

**Mutation B — Indexes purged while object failed:** Set `SEARCH_INDEX=VERIFIED_DELETED`, `CACHE=VERIFIED_DELETED`, and `QUARANTINE_OBJECT=ERROR`. Test must **forbid `PURGED`** and hold the task incomplete.

**Mutation C — Valid role, wrong tenant:** Grant `analyst-a` `VIEW_METADATA` on TENANT-A and invoke TENANT-B's Q-003 endpoint; test must **DENY even inside TTL** without exposing metadata in errors.

### 26.2. Include positive `ALLOW` tests so policies do not lock out legitimate work

Negative-only suites pass even if code stubs `return DENY` everywhere. Include in-TTL positive cases (`analyst-a VIEW_METADATA Q-004` and `analyst-b VIEW_METADATA Q-003`) ensuring governance supports **authorized DQ investigations**.

## 27. Practice exercises

### 27.1. Group A — Permissions and data classification

1. Why must quarantine never serve as an "open bad-data debugging bucket" even for troubleshooting?
2. Distinguish `VIEW_METADATA`, `VIEW_REDACTED_EVIDENCE`, `READ_RAW_PAYLOAD`, and `EXPORT_RAW`. Why avoid collapsing them into `can_view`?
3. For Q-004, `analyst-a` has `VIEW_METADATA` without a `READ_RAW` grant. What is the right decision at `2026-12-10 12:00 UTC`?
4. For Q-003, `analyst-a` holds the investigator role in TENANT-A, and Q-003 is within TTL. May they view it?
5. `analyst-b` holds a matching grant for Q-003. What else must be verified beyond tenant and grant?
6. If Q-002 is expired under an active hold, does the hold authorize reading raw data? Why?
7. Why is `resolver-a`'s `REQUEST_REPLAY` grant insufficient for `RUN_REPLAY`?
8. An actor holds `READ_RAW_PAYLOAD` and wants to download the file to a laptop. Is `EXPORT_RAW` allowed by default?

### 27.2. Group B — Retention, holds, and time boundaries

9. Compute `retain_until` for a `HIGH` item quarantined at `2026-12-01T10:00:00Z` under a 168-hour TTL.
10. Compute `retain_until` for Q-004 under an `INTERNAL` 336-hour policy from `quarantined_at`.
11. Exactly at `retain_until`, which predicate governs routine reads vs expiry?
12. Summarize custody status for Q-001 through Q-006 at `2026-12-10T12:00:00Z`.
13. Before claiming purges in the fixture, how many expired items are unheld `QUARANTINED`, held `QUARANTINED`, `PURGE_PENDING`, and `PURGED`?
14. If Q-002's hold releases on `2026-12-21 09:00 UTC`, does TTL auto-extend to `2026-12-28`?
15. Should Q-002 auto-delete the moment `review_due_at` passes without human review?
16. If `HIGH` policy shortens from 7 days to 3 days, may all old `retain_until` values be bulk-updated immediately? What steps are mandatory?

### 27.3. Group C — PostgreSQL authorization and retention queries

17. Write SQL finding expired `QUARANTINED` items **without active approved holds** at fixture `as_of`.
18. Write SQL listing active holds at `as_of` with item ID and review deadline.
19. Write SQL classifying past-deadline `QUARANTINED` items into held vs unheld.
20. Write SQL checking `retain_until` matches `quarantined_at + retain_hours` per policy version.
21. Explain how the engine denies `analyst-a` on Q-003 without disclosing Q-003's existence in errors.
22. Why is tenant-only RLS (`tenant_id = current_setting('app.trusted_tenant_id')`) insufficient to guard raw reads?
23. Write SQL listing active grants for `analyst-a` at `2026-12-10 12:00 UTC` without exposing raw object refs.
24. Write SQL grouping fixture audit events by `decision, reason_code` and counting ALLOW/DENY.

### 27.4. Group D — Purge tasks, receipts, and recovery

25. Why must Q-005 stay `PURGE_PENDING` after search index and cache deleted successfully?
26. A backend delete returns timeout. Can you conclude the object surely survives or surely vanished?
27. Write SQL showing per-task required component count, verified count, and whether all 5 demo entries exist.
28. Why can `BOOL_AND(required_steps_ok)` pass falsely if a required component row is missing?
29. Upon claiming Q-001, what changes immediately inside the SQL transaction, and what has **not** happened yet?
30. Why does `FOR UPDATE SKIP LOCKED` fail to prevent races between hold approvals and purges?
31. On versioned object storage, does seeing a "latest delete marker" prove all payload bytes are gone?
32. Name at least five storage layers/copies to inspect beyond PostgreSQL quarantine metadata.

### 27.5. Group E — Operations, privacy, and DQ workflow

33. Someone logs Q-004's raw payload for debugging. Why does that create a secondary retention breach?
34. Does seeing `0` items in quarantine today prove source data is 100% clean? What must you cross-check?
35. `Q-001 expired_unheld=1`, `Q-002 expired_held=1`, `Q-005 purge_pending=1`. Do these share identical purge-SLA meaning?
36. Does replaying Q-004 reset the original raw payload's TTL? How do you stop "retention via endless retries"?
37. Why does `DELETE object = SUCCEEDED` fail to justify `PURGED` across multi-store architectures?
38. An operator grants and self-approves raw reads during an incident. Which controls must catch this?
39. If a backup restores after an item is `PURGED`, what must run before serving restored records?
40. Draft a concise quarantine governance report covering **access, retention, active holds, purge errors, verified deletions, scope/unknowns, owners, and next actions**.

## 28. Guided answers

### 28.1. Group A — Questions 1–8

1. Quarantine can contain **PII, unnormalized source payloads, sensitive free text, tokens, or corrupted payloads**—all remaining subject to ownership, classification, and purpose controls. Debugging confers neither unlimited access nor unlimited retention.
2. `VIEW_METADATA` reveals statuses/reason codes; `VIEW_REDACTED_EVIDENCE` shows safe excerpts; `READ_RAW_PAYLOAD` reads raw bytes; `EXPORT_RAW` copies bytes outside controls. Each carries **distinct risks, approvals, and retention**; `can_view=true` invites over-privilege.
3. `ALLOW_BASE_SCOPE` for `VIEW_METADATA` if session and ABAC checks hold; `READ_RAW_PAYLOAD` for `analyst-a` returns **`DENY_NOT_AUTHORIZED_OR_NOT_FOUND`** due to lacking a raw grant. Unexpired TTL alone never grants raw access.
4. **No.** Tenant mismatch triggers a generic denial disclosing nothing about existence. All entitlement checks must read tenant identity from **trusted server context**, never client params.
5. Verify **dataset/case assignment, action, purpose, clearance, `valid_from/valid_until`/revocation, item state/TTL, authenticated session, higher-priority denies**, and backend/object IAM. Tenant RLS alone is incomplete.
6. **No.** Approved holds block purging only; they confer zero read rights. Expired Q-002 still denies **routine access**; any legally compelled evidence retrieval uses a separate privileged workflow.
7. `REQUEST_REPLAY` permits **proposing** only; `RUN_REPLAY` requires independent approval, pinned source/version, idempotency, target validation, side-effect guards, revalidation, and pre-run state/TTL rechecks.
8. **No.** `EXPORT_RAW` spawns a separate copy and retention duty requiring dedicated approval, authorized destination, DLP, encryption, auditing, and purge tracking. Viewing inside a controlled enclave does not permit file export.

### 28.2. Group B — Questions 9–16

9. `2026-12-01T10:00:00Z + 168 hours = 2026-12-08T10:00:00Z`. Routine access stops at that exact instant under exclusive upper bounds.
10. `2026-12-06T12:00:00Z + 336 hours = 2026-12-20T12:00:00Z`.
11. Routine time check: `as_of < retain_until`; expired check: `as_of >= retain_until`. **At exact equality**, routine serving stops immediately while purge awaits hold/state eligibility.
12. Q-001 **expired purge-eligible**; Q-002 **expired with active hold**; Q-003/Q-004 **within retention**; Q-005 **`PURGE_PENDING` incomplete**; Q-006 **`PURGED` with fixture receipts**.
13. Pre-claim: **1 expired/unheld `QUARANTINED`** (Q-001), **1 expired/held `QUARANTINED`** (Q-002), **1 `PURGE_PENDING`** (Q-005), **1 `PURGED`** (Q-006). Q-003/Q-004 stay within retention.
14. **No.** Releasing a hold removes the suspension, leaving original `retain_until = 2026-12-08T11:00Z` intact. Overdue items with no remaining hold become purge-eligible immediately per policy.
15. **Never auto-delete simply because `review_due_at` elapsed** if lawful hold grounds may remain. Escalate to hold owner and reviewer to confirm basis and formally release or re-approve extension.
16. Never bulk-update without authority. Require **policy-owner approval, effective timestamp, dry-run inventory, applicability/migration rules, hold/retention precedence, regression tests, and recovery/evidence plans**—remembering deleted bytes cannot roll back via SQL.

### 28.3. Group C — Questions 17–24

17. Eligibility query at pinned cutoff:

```sql
SELECT q.item_id
FROM dq_gov_quarantine_items AS q
WHERE q.lifecycle_state='QUARANTINED'
  AND q.retain_until
      <= TIMESTAMPTZ '2026-12-10 12:00:00+00'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_gov_holds AS h
      WHERE h.item_id=q.item_id
        AND h.approved_at
            <= TIMESTAMPTZ '2026-12-10 12:00:00+00'
        AND (
            h.released_at IS NULL
            OR h.released_at
                > TIMESTAMPTZ '2026-12-10 12:00:00+00'
        )
  );
```

**Expected pre-claim:** Q-001. Post-claim, no unheld expired `QUARANTINED` items remain because Q-001 moved to `PURGE_PENDING`.

18. Active holds:

```sql
SELECT
    h.hold_id,h.item_id,
    h.approved_at,h.review_due_at
FROM dq_gov_holds AS h
WHERE h.approved_at
    <= TIMESTAMPTZ '2026-12-10 12:00:00+00'
  AND (
      h.released_at IS NULL
      OR h.released_at
          > TIMESTAMPTZ '2026-12-10 12:00:00+00'
  )
ORDER BY h.item_id;
```

**Expected:** `HOLD-002 / Q-002`, review due Dec 20 09:00 UTC. Production must restrict viewers of hold basis and actor details.

19. Partitioning expired items by hold status:

```sql
SELECT
    q.item_id,
    CASE
        WHEN EXISTS (
            SELECT 1 FROM dq_gov_holds AS h
            WHERE h.item_id=q.item_id
              AND h.approved_at<=TIMESTAMPTZ
                  '2026-12-10 12:00:00+00'
              AND (
                  h.released_at IS NULL
                  OR h.released_at>TIMESTAMPTZ
                      '2026-12-10 12:00:00+00'
              )
        ) THEN 'EXPIRED_HELD'
        ELSE 'EXPIRED_UNHELD'
    END AS retention_state
FROM dq_gov_quarantine_items AS q
WHERE q.lifecycle_state='QUARANTINED'
  AND q.retain_until<=TIMESTAMPTZ
      '2026-12-10 12:00:00+00'
ORDER BY q.item_id;
```

**Expected pre-claim:** Q-001 `EXPIRED_UNHELD` and Q-002 `EXPIRED_HELD`. Post-claim, only Q-002 stays `QUARANTINED` among expired items.

20. Auditing policy deadline alignment:

```sql
SELECT
    q.item_id,p.policy_id,
    q.retain_until,
    q.quarantined_at
      + p.retain_hours*INTERVAL '1 hour'
        AS recomputed_deadline
FROM dq_gov_quarantine_items AS q
JOIN dq_gov_retention_policies AS p
  ON p.policy_id=q.policy_id
WHERE q.retain_until IS DISTINCT FROM
    q.quarantined_at
      + p.retain_hours*INTERVAL '1 hour';
```

**Expected:** 0 rows. Production should also verify classification-policy matching, effective dates, and approved migration records.

21. Authorize **before revealing existence**; guard internal lookups by tenant/case/action/purpose. Return uniform `DENY_NOT_AUTHORIZED_OR_NOT_FOUND` rather than "Q-003 exists in another tenant," withholding classification and source IDs.
22. Tenant-only RLS misses clearance, assignment, purpose, expiry, holds, lifecycle state, raw object IAM, and export/replay approvals; unguarded connection pools or session variables can leak context. Combine **policy gateway + DB RLS + object IAM + audits**.
23. Listing active metadata grants without raw locators:

```sql
SELECT
    grant_id,tenant_id,dataset_id,case_id,
    action,allowed_purpose,max_classification,
    valid_until
FROM dq_gov_access_grants
WHERE principal_id='analyst-a'
  AND valid_from<=TIMESTAMPTZ
      '2026-12-10 12:00:00+00'
  AND valid_until>TIMESTAMPTZ
      '2026-12-10 12:00:00+00'
  AND (
      revoked_at IS NULL
      OR revoked_at>TIMESTAMPTZ
          '2026-12-10 12:00:00+00'
  )
ORDER BY grant_id;
```

**Expected:** Q-004 metadata/redacted grants and Q-001/Q-002/Q-005/Q-006 metadata grants. **An active grant alone does not allow serving** if the item is expired, pending purge, or purged.

24. Aggregating audit events:

```sql
SELECT
    decision,reason_code,
    COUNT(*) AS events
FROM dq_gov_audit_events
GROUP BY decision,reason_code
ORDER BY decision,reason_code;
```

**Expected:** **1 `ALLOW`** and **4 `DENY`** events in the fixture (`BASE_SCOPE_OK, NO_RAW_ENTITLEMENT, NOT_AUTHORIZED, RETENTION_EXPIRED, PURGE_PENDING`)—never claim these five requests represent live traffic outside the fixture.

### 28.4. Group D — Questions 25–32

25. Q-005 stays `PURGE_PENDING` because **`QUARANTINE_OBJECT=ERROR`**, leaving only **2/3 required components** receipted. Search/cache deletion cannot compensate for surviving object bytes; `PURGED` requires **full authorized deletion scope** verified.
26. **Indeterminate from timeout.** The request may not have run, succeeded with a dropped response, or sit behind eventual consistency. Check exact object key+version, storage semantics, retry idempotently, and obtain an authenticated receipt.
27. Per-task component counts:

```sql
SELECT
    t.item_id,
    COUNT(c.component) AS enumerated_components,
    COUNT(c.component) FILTER (
        WHERE c.required
    ) AS required_n,
    COUNT(c.component) FILTER (
        WHERE c.required
          AND c.step_state='VERIFIED_DELETED'
          AND c.receipt_ref IS NOT NULL
    ) AS verified_required_n,
    COUNT(c.component)=5
        AS demo_manifest_complete
FROM dq_gov_purge_tasks AS t
LEFT JOIN dq_gov_purge_components AS c
  ON c.purge_task_id=t.purge_task_id
GROUP BY t.item_id
ORDER BY t.item_id;
```

**Expected post-claim on Q-001:** Q-001 `5, 3, 0`; Q-005 `5, 3, 2`; Q-006 `5, 3, 3`. Receipts still require out-of-band origin/authenticity verification.

28. If a query sees only two component rows both marked `VERIFIED_DELETED`, `BOOL_AND` over **those two surviving rows** yields `true` even though a third required component row is missing. Reconcile against an **expected component inventory** (5 rows here) and version scopes—never let actuals form the denominator.
29. SQL claim atomically flips Q-001 `QUARANTINED -> PURGE_PENDING`, writes `purge_requested_at`, inserts task `OPEN`, and seeds five `PENDING` components. **Zero** external delete calls run, zero receipts verify, and zero bytes scrub inside the transaction, while investigator reads lock out immediately.
30. `SKIP LOCKED` coordinates only **peer purge workers** locking item rows. Hold inserts against another table can commit concurrently after a purge sweeper observed "no hold." Enforce **shared item row locking/serialization**, policy coordination, and rechecks—noting external object deletions cannot SQL-rollback.
31. **No.** Versioned object stores keep prior versions beneath delete markers. Enforce version-aware deletion/lifecycle rules and provider verification, documenting any immutable backup or key-copy constraints honestly.
32. At least five: **object storage**, **broker/DLQ topics**, **search indexes**, **caches**, **staging/temp tables**, **logs/traces**, **backups/replicas**, **export/download workspaces**, and **replay/downstream derived copies**. Mark `NOT_APPLICABLE` strictly from verified storage inventories.

### 28.5. Group E — Questions 33–40

33. Logging raw Q-004 replicates sensitive payloads into logs with separate ACLs, retention, search indexes, and backups, defeating quarantine deletion and minimization. Log strictly safe reason codes, trace IDs, and restricted evidence refs.
34. **No.** Quarantine `0` may mean stalled ingestion, disabled validators, dead collectors, or swallowed errors. Reconcile independent source manifests, expected rule coverage, DQ outcomes, and collector freshness.
35. Different meanings: **`expired_unheld=1`** (Q-001) needs claiming/purging; **`expired_held=1`** (Q-002) is lawfully suspended yet requires review tracking; **`purge_pending=1`** (Q-005) is an incomplete failure awaiting object deletion repair. Never collapse all three into "3 purge SLA violations."
36. **Never reset the original item's TTL.** Replay Q-004 pre-`retain_until` with approval, pinned source version, target scope, and idempotency. If a replay spawns a new quarantined representation, policy must govern whether original expiry carries forward so endless retries cannot preserve PII forever.
37. `SUCCEEDED` from one delete adapter covers **one component** per adapter semantics—never proving search, cache, DLQ, backups, or exports purged or DB locators scrubbed. Require full inventory receipts before `PURGED`.
38. **Separation of duties**, independent approvals (`requester != approver`), immutable access/policy audit logs, short JIT TTLs, independent reviewer alerts, and preventing any actor from granting + approving + wiping audits. Any break-glass path demands full recording and independent post-review.
39. Before serving restored backups, **replay deletion tombstones and retention rules**, re-check actor authorization, re-delete or quarantine expired objects, and block resurrected Q-006 payloads from serving.
40. Sample governance report:

```text
Data product: orders-v1 quarantine (demo)
Policy basis: HIGH-DEMO-V1 168h;
              INTERNAL-DEMO-V1 336h
Evaluation as-of: 2026-12-10T12:00:00Z

Inventory:
  6 items total in fixture
  Q-001: expired, unheld, ready for purge claim
  Q-002: expired, approved hold, review due Dec 20
  Q-003/Q-004: within TTL, access still ABAC-scoped
  Q-005: PURGE_PENDING, required receipts 2/3
  Q-006: PURGED, required receipts 3/3

Access:
  analyst-a VIEW_METADATA Q-004 allowed
  analyst-a READ_RAW Q-004 denied (no raw grant)
  analyst-a Q-003 denied (different tenant)
  expired/pending/purged routine reads denied

Purge:
  Q-001: claim; then delete with required receipts
  Q-005: retry/investigate QUARANTINE_OBJECT timeout
  Q-002: monitor authorized hold and review

Evidence:
  policy versions and source refs are illustrative
  storage receipts assumed only in demo, not attested
  backup/export coverage: needs production inventory

Owners:
  DQ steward + tenant case owner
  privacy/compliance hold approver
  storage deletion on-call
  independent deletion verifier

Closure:
  block expired routine access
  verify object/index/cache/DLQ/staging scope
  record authenticated receipts and scrub locators
  retain minimal audit trail under valid policy
```

**Interpretation caveat:** this report reflects **fixture definitions only**, not live compliance certification. Production deployments must replace every `restricted:...` ref, hold basis, and storage deletion receipt with live verified proofs.

## 29. Design checklist for quarantined data governance

### 29.1. Identity, classification, and purpose

- [ ] Every item carries **opaque ID, tenant, dataset, case/source version, classification, and owner**.
- [ ] Defined **classification authority** and review triggers on schema or source evolution.
- [ ] Raw bytes kept in isolated custody; quarantine metadata avoids duplicating raw payloads unnecessarily.
- [ ] `REFERENCE_NOT_READY` and `EVALUATION_ERROR` never mislabeled as source-invalid.
- [ ] Separate grains across source records, quarantined items, retry attempts, error findings, and cases.
- [ ] APIs return **sanitized metadata** by default, withholding raw values and storage URLs.
- [ ] Zero raw PII in dashboards, generic logs, traces, alerts, or metric labels.
- [ ] Data access bound strictly to **purpose and need-to-know**, never debugging convenience.
- [ ] Small-cell aggregation and tenant isolation enforced before publishing statistics.

### 29.2. Authorization and access

- [ ] Principals authenticated server-side; never trust client-supplied tenant or actor IDs.
- [ ] Permissions scoped by **action**: metadata, redacted, raw, export, replay, hold, purge, verify.
- [ ] Versioned least-privilege RBAC paired with ABAC checking tenant, dataset, case assignment, purpose, clearance, and time.
- [ ] `ALLOW` requires all gates; unknown attributes **fail closed**.
- [ ] Cross-tenant denials hide resource existence and classification.
- [ ] Grants and approvals specify **`valid_from`, `valid_until`, revocation**, and approver refs.
- [ ] Raw/export/replay demand separate elevated approval rather than inheriting from metadata grants.
- [ ] Requester and approver kept independent on sensitive operations.
- [ ] Preservation holds never expand into general read or replay permissions.
- [ ] Sessions, tokens, and signed URLs are short-lived, object-version-pinned, and revocable.
- [ ] Controls span DB/RLS, object IAM, brokers, search indexes, caches, and export targets.
- [ ] Connection pools scrub tenant security context cleanly across requests.
- [ ] Purge principals run deletions only—zero raw-read or export privileges.
- [ ] Break-glass paths enforce short TTL, full logging, independent alerts/review, and core policy bounds.

### 29.3. Retention, holds, and expiry

- [ ] TTLs set by **policy/legal/business authority**, never copied from demo figures.
- [ ] Every retention decision persists **policy ID/version, classification, basis timestamp, effective date, and `retain_until`**.
- [ ] Clarify **exact duration vs calendar-date semantics**, timezone, and trusted clock source.
- [ ] Routine reads enforce `as_of < retain_until` on every request without waiting for sweeps.
- [ ] Never reset TTLs upon raw reads, annotations, or replays unless explicitly authorized by policy.
- [ ] Holds define exact scope, requester, independent approver, basis, review due date, and release trail.
- [ ] Active holds block purge per policy without altering original deadlines.
- [ ] Overdue hold reviews fire alerts rather than silently deleting or hiding items.
- [ ] Upon hold release, re-evaluate original deadlines immediately rather than appending fresh TTLs.
- [ ] Documented privacy/legal escalation reconciles holds vs data-subject deletion requests.
- [ ] Policy or classification migrations require dry runs, approvals, testing, and audits.
- [ ] Never recalculate deadlines across existing items under new TTL versions without explicit applicability rules.

### 29.4. Cross-system deletion and completion evidence

- [ ] Maintain full storage inventory: DB payloads, object versions, DLQs, caches, search, staging, logs, exports, backups.
- [ ] Determine required/optional components **before deleting**, never building denominators from received receipts.
- [ ] Enforce `QUARANTINED -> PURGE_PENDING -> PURGED` invariants with role separation.
- [ ] Block routine reads, replays, and exports immediately on expiry/unheld state regardless of sweeper backlog.
- [ ] Use row locking/serialization and idempotency to prevent duplicate claims and hold–purge races.
- [ ] Commit task claim, `PURGE_PENDING`, and outbox/component plan transactionally prior to external deletion.
- [ ] Delete adapters target exact tenant/item/object versions without dangerous wildcards.
- [ ] Errors and timeouts never auto-resolve to success or confirmed deletion until verified.
- [ ] Every required component records an authentic `VERIFIED_DELETED` receipt pinned to source and version.
- [ ] `NOT_APPLICABLE` backed by policy/inventory proof; missing rows never imply non-existence.
- [ ] Partial failures stay `PURGE_PENDING`, blocking routine reads with retries, backoff, and owner escalation.
- [ ] Record `PURGED` only after verified receipts, locator scrubbing, and transition audit.
- [ ] Minimal tombstones exclude raw PII and obey their own retention/ACL policy.
- [ ] Backup/restore safeguards prevent resurrecting purged data while distinguishing live purge from backup lifecycles.
- [ ] Where storage prohibits per-message/object deletion, document limits and apply reference-only, crypto-erasure, or retention controls per authority.
- [ ] Never purge compliance audit trails prematurely or retain raw PII indefinitely under an audit label.

### 29.5. Data quality workflows, metrics, and governance QA

- [ ] Replays enforce source/version integrity, business approval, idempotency, side-effect controls, and revalidation.
- [ ] Prior replay approval does not bypass expiry; re-verify TTL immediately before execution.
- [ ] Exports enforce destination/recipient allowlists, encryption/DLP, auditing, and synchronized lifecycles.
- [ ] Access audits log `ALLOW/DENY/ERROR` with trusted actor, purpose, policy version, and sanitized reasons.
- [ ] Audits carry integrity, ACLs, and retention without storing raw payloads.
- [ ] Track **`expired_unheld`, `expired_held`, `purge_pending`, `purge_errors`, receipt coverage, hold reviews, and collector freshness**.
- [ ] Never equate quarantine size = 0 with complete or valid source data.
- [ ] Never equate `task_state=VERIFIED` with compliance if component receipts are incomplete.
- [ ] Anchor every metric to scope, `as_of`, grain, denominator, policy version, and healthy collectors.
- [ ] Maintain positive access tests so policies never lock out valid investigations.
- [ ] Maintain negative tests: cross-tenant, missing raw grant, wrong purpose, expired, pending, purged, revoked, self-approval.
- [ ] Test exact boundaries: `as_of == retain_until` and grant/approval expiration.
- [ ] Mutation-test missing required components, wrong object versions, timeouts, ungrounded `N/A`, and tombstone restores.
- [ ] Stale collectors must report `UNKNOWN`, never "zero violations."
- [ ] Changes to roles, TTLs, holds, replays, or purge logic require code review, policy-owner approval, and regression proof.
- [ ] Incident runbooks designate DQ stewards, privacy owners, storage on-call, and independent verifiers.
- [ ] Label fixture/SQL/Java demos clearly as **runtime compliance verification pending**—never self-certify production.

## 30. Summary

Quarantine holds **data failing or awaiting quality verdicts**, yet it remains fully bound by **data ownership, sensitivity classification, purpose limitation, and retention deadlines**. Strong governance enforces **least privilege** across action, tenant, case, and purpose; guards raw reads, exports, and replays behind separate approvals; and restricts holds to lawful preservation **without granting usage rights** or extending original TTLs.

In the `DATA_QUALITY` scenario at `2026-12-10T12:00:00Z`, **Q-001 is expired and purge-eligible**, **Q-002 is expired under an active hold**, **Q-003/Q-004 stay within retention**, **Q-005 has incomplete deletion receipts**, and **Q-006 holds completed fixture receipts**. PostgreSQL checks identity, expiry, and case assignments while locking items at claim time, and Java 17 reproduces identical policy decisions against a deterministic clock. Both underscore two invariants: **no item is readable merely because TTL remains, and no item is purged merely because a delete job started**.

The closed-loop control chain runs: **authoritative classification and policy binding -> minimal quarantine metadata -> action/scope/purpose/time-gated access -> full access auditing -> bounded retention or approved holds -> serving lockout upon expiry -> idempotent per-component deletion -> verified receipts and backup/export handling -> locator scrubbing and minimal tombstones -> continuous monitoring and testing**. **Protecting quarantined data does not impede quality debugging—it ensures investigations, repairs, and erasures stay evidenced, authorized, and auditable.**
