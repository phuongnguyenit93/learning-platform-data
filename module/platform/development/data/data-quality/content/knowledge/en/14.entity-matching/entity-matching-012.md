# Preserving Merge History and Supporting Splits When Errors Are Found

> **Chapter:** Entity Matching  
> **Module:** DATA_QUALITY  
> **Objective:** Design a matching system that can **safely merge and split/unmerge**, without losing original records, keeping versioned evidence and decisions, supporting historical queries, controlling concurrent updates, recovering downstream impacts, and measuring quality with PostgreSQL/Java.

## 1. Scenario: Wrongly Merging Two Suppliers

A Master Data Management (MDM) system ingests records from multiple sources:

| Source system | Source record ID | Name | Verified registration ID | Initial conclusion |
| --- | --- | --- | --- | --- |
| Procurement | `P101` | Công ty Minh An | `REG-001` | Legal entity A profile. |
| Finance | `F909` | Cong ty Minh An | `REG-001` | Likely A, different spelling. |
| Warehouse | `W550` | Minh An Logistics | None yet | Candidate needing verification. |
| Finance | `F910` | Công ty Minh An Logistics | `REG-888` | Legal entity B, similar name to A. |

Initially, after verification, `P101` and `F909` were linked to **canonical entity `E-A`**. `F910` belonged to **`E-B`**. Because the matcher over-trusted name similarity, a subsequent run **merged `E-B` into `E-A`**, making all records of B look like A.

The incident went beyond a wrong display name:

- Supplier spend reports may have summed A and B amounts together.
- Search UIs may display B's accounts/addresses under A.
- A relation table `supplier_id -> canonical_entity_id` may have been updated.
- Downstream systems may cache alias `E-B -> E-A` and keep returning stale mappings even after a fix.
- Approvals, reconciliations, or publications may already have executed on the wrongly merged data.

The steward later finds evidence that `REG-001` and `REG-888` are **two distinct legal entities** within the same registration scope. B must be **split off from A**, yet the old merge event must never be erased from history as if it never happened.

**Core problem:** the system must be able to answer **who merged, why, which version, which records were affected, at what time, who detected the error, and how the split/impact was remediated**.

## 2. Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Source record** | Original data from each system, carrying stable key and provenance. | `(tenant=T1,source=FINANCE,id=F910)`. |
| **Canonical/golden entity** | Internal identity constructed across sources per business grain. | `E-A` is legal entity A. |
| **Identity link** | Maps a source record to a canonical entity. | `F910 -> E-B`. |
| **Match candidate** | Two records sharing similarity signals, not yet confirmed same entity. | "Minh An" names look close. |
| **Verified decision** | Conclusion with evidence, owner, timestamp, and version. | Same `REG-001` after scope check. |
| **Merge** | Changes groups/links so two entities/groups become one per contract. | `E-B` folded into `E-A`. |
| **Split/unmerge** | Produces one or more more accurate entity groups from a merged group. | Restore B's records to `E-B`. |
| **Undo/correction** | Records a **compensating** decision for a prior erroneous decision. | `SPLIT` references old `MERGE` decision. |
| **Golden attributes** | Representative attributes selected from sources with provenance. | Legal name from registry, address from approved source. |
| **Lineage** | Trace from raw record, decisions, and versions to outputs/downstream. | Report version X used mapping v12. |

Never equate **merging identities** with **merging/overwriting source records**. Two legal entities with the same name, two branches of one legal entity, or two accounts of one supplier can require distinct representations.

### 2.1. Define the right grain first

A canonical entity can represent:

- **Legal entity:** same registration ID within the same registry and effective interval.
- **Branch/facility:** one legal entity may have multiple facilities, which must not merge purely via legal registration ID.
- **Supplier account:** one legal entity may have multiple valid billing/contract accounts.
- **Person/customer:** identity definitions and privacy rights require strict governance.
- **Product/SKU:** two variants differing in volume or unit are not one SKU despite similar names.

A `MERGE` is valid only after confirming **both groups describe the same entity type under the same definition**. If the contract demands one active record per legal entity, merging can fix duplicates; if the table holds accounts, multiple accounts under one legal entity are valid and need no merge.

### 2.2. Splitting is not always a blind reversal of the last operation

Two situations exist:

1. **Undo a specific merge:** restore groups to their pre-merge state when no intermediate changes occurred or changes have been fully analyzed.
2. **Split on new evidence:** a group became wrong across multiple earlier decisions; move **a subset** into a new or existing entity rather than rolling back purely to the state right before the latest merge.

If after merging B into A the system added record `W551` from warehouse to the group, simply "reversing MERGE" may **not know whether W551 belongs to A or B**. Current members and evidence must be reviewed.

## 3. Design Principles: Never Lose Raw, Persist Immutable Decisions

A repairable architecture maintains three clear layers:

1. **Raw/source records:** keep source data, source keys, timestamps, and provenance. If a source updates data, store versions or change history.
2. **Decision ledger:** an **append-only** log of `LINK`, `MERGE`, `SPLIT`, `REASSIGN`, and `CANCEL/COMPENSATE` decisions, recording evidence, actor/system approver, and order.
3. **Current/historical projection:** current entity map and effective-interval history, deterministically reconstructed by applying the ledger in order.

Conceptual diagram:

```mermaid
flowchart TD
    A["Immutable / versioned source records"] --> B["Blocking + matching candidates"]
    B --> C["Reviewer / registry evidence"]
    C --> D["Append-only decision ledger"]
    D --> E["Project current identity links"]
    D --> F["Project historical membership"]
    E --> G["Golden entity & provenance-backed attributes"]
    F --> H["As-of query / audit / replay"]
    G --> I["Downstream: reports, search, API, cache"]
    I --> J["Reconciliation & impact evidence"]
    J --> C
```

**Never delete a bad merge record from the ledger.** Write a new `SPLIT` or `REASSIGN` decision with `supersedes_decision_id`/`compensates_decision_id`. History must prove the system **once** merged wrongly, which impacts were published, and why it was corrected.

### 3.1. Invariants to enforce

| Invariant | Meaning |
| --- | --- |
| Never lose source records | Every source key is retained or carries retention/deletion justification per policy. |
| At most one **active** link per source record within a one-to-one scope | One source record cannot simultaneously belong to two legal entities if prohibited by contract. |
| Every active link points to an existing entity of matching tenant/entity type | Avoids orphans, cross-tenant leaks, and cross-grain merges. |
| Never merge pairs with a **verified cannot-link** | Blocks merges contradicting evidence of distinct entities. |
| Zero decisions lacking owner/evidence/version | Every identity change must be traceable. |
| Zero invalid overlapping history intervals | As-of lookups must resolve deterministically at the queried time. |
| Decisions apply against the expected graph version | Prevents two concurrent workers from overwriting memberships. |
| Downstream knows which mapping version it consumed | Enables isolating and correcting impacted reports. |

These are **contractual invariants**; not all of them can be enforced by a single `FOREIGN KEY` or simple `UNIQUE` constraint.

### 3.2. Provenance of golden attributes

After a merge, the golden table may have chosen:

```text
entity_id = E-A
legal_name = "Công ty Minh An"     <- PROC/P101 / registry
address    = "Hà Nội"              <- FIN/F909
email      = "billing@..."         <- FIN/F910  <-- potentially pulled wrongly from B
```

Fixing ID mappings alone on split **is not enough**: fields pulled from B onto golden A must be **recomputed from provenance**, never leaving B's email on A. Each attribute should store `source_system`, `source_record_id`, `attribute_version`, `selection_rule`, and effective timestamp. Sensitive fields need appropriate access/retention controls.

## 4. Data Model: Entities, Link History, Decision Ledger

A teaching model in PostgreSQL:

| Table | Grain | Key fields |
| --- | --- | --- |
| `source_records` | One snapshot/version of a source record | `tenant_id,source_system,source_record_id,source_version`. |
| `canonical_entities` | One identity entity | `tenant_id,entity_id,entity_kind,lifecycle_state`. |
| `identity_link_history` | One **effective interval** of record → entity | `tenant_id,source_system,source_record_id,entity_id,valid_from,valid_to,decision_id`. |
| `identity_decision_ledger` | One recorded decision, append-only | `decision_id,event_type,graph_version,decided_at,evidence_ref,actor`. |
| `identity_cannot_links` | One verified pair **not same** | `left/right key,scope,evidence,valid_from/to`. |
| `golden_attribute_lineage` | One attribute choice per entity/version | `entity_id,attribute_name,value,source_ref,decision_version`. |
| `downstream_reconciliation` | One check result per mapping version | `consumer,affected_entity,checkpoint,applied_version,status`. |

**Source keys must include source namespace.** `P101` in Procurement and `P101` in Finance must never be treated as the same record just because the strings match. If a source reuses keys across years/tenants, keys must include contract scope.

### 4.1. Avoid storing only one-way `survivor_id`

An overly simplistic design:

```text
entity_redirects: E-B -> E-A
```

Upon splitting, part or all of B may need restoring. If every service **permanently replaced** E-B with E-A without storing origins, they can no longer tell which rows originally belonged to B. Redirects need **versions, effective periods, and resolver rules**, rather than permanently overwriting IDs and forgetting.

Never silently redirect an old ID to a single entity when the old group split into multiple targets **ambiguously**. For queries supplying only an old ID without source/context, return `AMBIGUOUS_AFTER_SPLIT` or require callers to provide timestamp/source ID for accurate lookup.

### 4.2. Two time axes: valid time and transaction time

A link can carry:

- **Valid time:** when the record is considered to belong to the entity in **business reality**.
- **Recorded/transaction time:** when the system **learned and persisted** the conclusion.

Example:

```text
Dec 01: system learns F910 belongs to E-B.
Dec 03: system merges F910 into E-A (erroneous operation).
Dec 10: REG-888 evidence arrives; split decision concludes
        F910 never legally belonged to E-A.
```

Two distinct questions:

1. **"On Dec 05, what did the system *believe*?"** → mapping `F910 -> E-A` per recorded time.
2. **"Given correct knowledge after Dec 10, who was F910 on Dec 05?"** → `F910 -> E-B` per corrected valid time.

If business requires answering **both questions**, simple `valid_from/valid_to` alone is insufficient. Use a **bitemporal** model or a decision ledger detailed enough to **replay "known-as-of" states** alongside valid-time restatements.

### 4.3. Do not mix recorded time with business effective time

A decision entered at 10:30 does not necessarily take business effect at 10:30. Sometimes history is restated to reflect true identity from the start. You must:

- Store `decided_at/recorded_at` separately from `effective_at`.
- Define ownership/approvals for **backdated corrections**.
- Preserve mapping versions previously used in publications.
- Never overwrite "as-known" history with "restated" history.
- Maintain a strategy to amend reports and explain restatements.

In the SQL exercises below, to keep transactions clear, we **assume `effective_at=decided_at` and decisions arrive in chronological order**. Backdating valid time into the past requires a dedicated bitemporal design rather than reusing that simple move-group SQL as-is.

## 5. Decision Events: Store Enough to Replay and Audit

A `MERGE` or `SPLIT` record needs more than an ID pair:

```yaml
decision_id: "DEC-20261210-00042"
tenant_id: "T1"
event_type: "SPLIT"
entity_grain: "LEGAL_ENTITY"
source_entity_id: "E-A"
target_entity_id: "E-B"
moved_source_records:
  - source_system: "FINANCE"
    source_record_id: "F910"
compensates_decision_id: "DEC-20261203-00009"
expected_graph_version: 12
result_graph_version: 13
decided_at: "2026-12-10T10:30:00+07:00"
effective_at: "2026-12-10T10:30:00+07:00"
actor_type: "HUMAN_REVIEWER"
actor_ref: "supplier-data-steward"
reason_code: "VERIFIED_LEGAL_REGISTRY_CONFLICT"
evidence_refs:
  - "registry-verification-20261210-18"
normalization_version: "supplier-names-v2"
match_rule_version: "entity-resolution-v7"
approval_status: "APPROVED"
idempotency_key: "split-T1-DEC-20261210-00042"
downstream_reprocess_scope:
  - "supplier-spend-mart"
  - "supplier-search-index"
```

This is an **illustrative schema**, not a mandatory format. `actor_ref` and `evidence_refs` should reside in access-controlled storage rather than embedding sensitive personal or documentary details in public logs.

### 5.1. Fields needed for concurrency control

- `decision_id`: immutable identifier, never reused for another decision.
- `idempotency_key`: prevents retries of the same decision from merging/splitting repeatedly.
- `expected_graph_version`: the relationship graph version seen by the reviewer upon approval.
- `result_graph_version`: the new version after commit.
- `moved_source_records`: **explicit set of records** to move, avoiding ambiguity from entity names.
- `compensates_decision_id`: links back to the amended decision, though it does not guarantee all downstream effects are automatically undone.
- `evidence_refs`: corroborating sources, timestamps, and validity—never just `score=0.95`.

### 5.2. Store before/after snapshots or only events?

| Strategy | Strengths | Risks |
| --- | --- | --- |
| **Before/after snapshots only** | Easy direct queries for any version's state. | Storage heavy; loses why changes happened without a ledger. |
| **Event/decision ledger only** | Clear audit trail, replayable from scratch. | Slow replay, relies on rule versions and complete payloads; missing events break reconstruction. |
| **Ledger + checkpointed snapshots/projections** | Combines auditability, fast queries, and checkpointed replay. | Must verify checkpoint sync, hashes/versions, and idempotency. |

Designs typically keep both **immutable decisions** and **materialized projections**; projections can close intervals or update, yet the ledger is append-only. Reconstructing historical golden attributes also requires **attribute-selection rule versions** and matching source versions, not just record–entity mappings.

## 6. Safe MERGE Workflow

```mermaid
flowchart TD
    A["Candidate match pair/group"] --> B["Confirm same entity grain + scope"]
    B --> C["Verify evidence: registry / owner / source"]
    C --> D{"Cannot-link / verification conflict?"}
    D -->|Yes| E["BLOCKED: do not auto-merge"]
    D -->|Lacks evidence| F["INSUFFICIENT_DATA: review queue"]
    D -->|No| G["Review impact + approval"]
    G --> H["Check graph_version and current links"]
    H --> I{"Version matches review?"}
    I -->|No| J["REVIEW_STALE: re-evaluate"]
    I -->|Yes| K["Transaction: write decision + update projection"]
    K --> L["Outbox: emit new mapping version"]
    L --> M["Recompute golden + check downstream"]
```

**Never merge solely because a fuzzy similarity score crossed a threshold.** Name scores find candidates; decisions may require verifying legal IDs, contract status, addresses, and source history depending on grain.

### 6.1. Questions reviewers must answer

1. Do both entities share the same **entity kind** (legal entity vs. legal entity, branch vs. branch)?
2. Which **authoritative identifiers** do both sources provide and do they share a namespace?
3. Is there a confirmed **cannot-link** between any members of both groups?
4. Were new records added to either group while awaiting review?
5. Which golden attributes will the target entity keep and **which source backs them**?
6. Are invoices, contracts, credit limits, or access rights impacted?
7. Is second-level approval needed for high-risk merges?
8. If split later, do sufficient sources and lineage exist to separate each part?

### 6.2. Persisting decisions and updating projections should be one transaction

Within one database, a single transaction can combine:

- Checking graph version and locking involved records/entities.
- Inserting into the decision ledger.
- Closing old active links and opening new links.
- Incrementing `graph_version` and writing the outbox event.

When downstream consumers live in separate systems, **external APIs cannot share atomic commits** with a SQL transaction alone. Use transactional outbox/inbox, idempotency keys, and track **which version each consumer has applied**.

## 7. SPLIT/UNMERGE Workflow: A New Decision Without Erasing History

A split workflow may include:

```mermaid
flowchart TD
    A["Detect bad merge / conflicting evidence"] --> B["Freeze auto-merge on affected group"]
    B --> C["Snapshot current graph + golden lineage + downstream impact"]
    C --> D["Verify which records belong to each entity"]
    D --> E{"Sufficient evidence to split?"}
    E -->|Not yet| F["INSUFFICIENT_DATA + owner + recheck"]
    E -->|Yes| G["Approve split plan and destination IDs"]
    G --> H["Verify expected graph version, cannot-links, and invariants"]
    H --> I["Write SPLIT event + move links atomically"]
    I --> J["Recompute golden attrs / alias resolver"]
    J --> K["Publish correction via outbox"]
    K --> L["Reconcile downstream, verify impacted reports"]
    L --> M["Close incident once evidence & SLAs met"]
```

### 7.1. Minimum steps

**Step 1 — Isolate.** Identify the faulty `merge_decision_id`, before/after entities, source records, publication timestamps, and consumers that received the mapping.

**Step 2 — Confirm identities.** Use independent evidence (registry, contracts, legal history) to separate `P101,F909` to A and `F910` to B. If `W550` lacks evidence, **do not guess** whether it belongs to A or B.

**Step 3 — Choose entity IDs.** Restore `E-B` if policy allows reactivation and it was not reused; otherwise issue a new ID with versioned alias/lineage. Never reuse IDs ambiguously.

**Step 4 — Build impact plan.** List misselected golden attributes, exported mapping keys, affected reports or ML models, caches to invalidate, and impacted permissions/contracts.

**Step 5 — Lock version and transaction.** Reviewer approves `expected_graph_version`; executor re-checks prior to commit so splits never run against stale graphs. Write ledger and projection in one transaction, then emit outbox event.

**Step 6 — Reconcile post-split.** Every source record must hold the expected active link count; no links may cross tenants; golden attributes must recompute from proper sources; critical consumers must apply the right mapping version.

**Step 7 — Preserve audit trail.** Retain the bad merge decision, compensating split, affected data versions, reconciliation results, and incident closure timestamp.

### 7.2. Never automatically roll back already-executed business actions

If after merging the business **posted accounting entries, transferred funds, adjusted credit limits, sent notifications, or issued invoices**, splitting the mapping **does not undo** those side effects. List them in the impact plan and remediate via **approved compensating business workflows** under legal/internal policies, rather than deleting transactions.

Published reports may require **restatement** with accurate figures and versioned audit trails. Keep the prior report version and explain deltas. Splitting entity IDs is **one step** of remediation, not complete incident resolution by itself.

## 8. PostgreSQL SQL: Illustrative Schema Design

The following SQL illustrates **a standalone design** without assuming tables exist in the project. Create tables only in learning environments; never run directly on production.

### 8.1. Entity, source record, and link history tables

```sql
CREATE SCHEMA IF NOT EXISTS dq_identity;

CREATE TABLE dq_identity.source_records (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    source_version bigint NOT NULL,
    entity_kind text NOT NULL,
    display_name text,
    raw_payload_hash text NOT NULL,
    captured_at timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system, source_record_id, source_version
    )
);

CREATE TABLE dq_identity.canonical_entities (
    tenant_id text NOT NULL,
    entity_id text NOT NULL,
    entity_kind text NOT NULL,
    lifecycle_state text NOT NULL CHECK (
        lifecycle_state IN ('ACTIVE','MERGED','RETIRED')
    ),
    created_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, entity_id)
);

CREATE TABLE dq_identity.graph_state (
    tenant_id text PRIMARY KEY,
    graph_version bigint NOT NULL CHECK (graph_version >= 0),
    updated_at timestamptz NOT NULL
);

CREATE TABLE dq_identity.identity_decision_ledger (
    decision_id uuid PRIMARY KEY,
    tenant_id text NOT NULL,
    event_type text NOT NULL CHECK (
        event_type IN ('LINK','MERGE','SPLIT','REASSIGN')
    ),
    expected_graph_version bigint NOT NULL,
    result_graph_version bigint NOT NULL,
    decided_at timestamptz NOT NULL,
    effective_at timestamptz NOT NULL,
    actor_ref text NOT NULL,
    evidence_ref text NOT NULL,
    rule_version text NOT NULL,
    idempotency_key text NOT NULL,
    compensates_decision_id uuid NULL,
    payload jsonb NOT NULL,
    UNIQUE (tenant_id, idempotency_key),
    UNIQUE (tenant_id, result_graph_version)
);

CREATE TABLE dq_identity.identity_link_history (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    entity_id text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    decision_id uuid NOT NULL
        REFERENCES dq_identity.identity_decision_ledger(decision_id),
    PRIMARY KEY (
        tenant_id, source_system, source_record_id, valid_from
    ),
    FOREIGN KEY (tenant_id, entity_id)
        REFERENCES dq_identity.canonical_entities(tenant_id, entity_id),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

-- A source record has at most one active link under
-- a "one legal entity per source record" model.
CREATE UNIQUE INDEX uq_one_active_entity_per_source
ON dq_identity.identity_link_history (
    tenant_id, source_system, source_record_id
)
WHERE valid_to IS NULL;
```

**Limitations to understand clearly:**

- Sources have multiple `source_version`s, while the illustrative link table maps the **logical source record** rather than individual versions. Real contracts must specify whether versioned/as-of links are required.
- No direct FK points to `source_records` because the source table holds multiple versions. Production can add a unique `source_record_keys(tenant,source,id)` table or similar reference structure so FKs prove source-key existence.
- The partial unique index prevents **two currently open links** for the same record, yet **does not automatically block overlapping closed historical intervals**. Use exclusion constraints/application logic over `[valid_from,valid_to)` or a suitable bitemporal model.
- `decision_ledger` must be protected via append-only write privileges and operational controls/triggers, as the DDL above does not by itself block `UPDATE`/`DELETE`.
- `graph_state` versions **by tenant** for simplicity; at large scale, version by identity cluster/partition while locking involved keys properly to avoid race conditions.
- A group-wide `MERGE` can affect many source records; record the **affected set and before/after memberships** inside `payload` or an immutable event-detail table so replay never depends on mutated state.

### 8.2. Cannot-link and outbox tables

```sql
CREATE TABLE dq_identity.cannot_link_evidence (
    cannot_link_id uuid PRIMARY KEY,
    tenant_id text NOT NULL,
    left_source text NOT NULL,
    left_record_id text NOT NULL,
    right_source text NOT NULL,
    right_record_id text NOT NULL,
    evidence_ref text NOT NULL,
    verified_at timestamptz NOT NULL,
    valid_to timestamptz
);

CREATE TABLE dq_identity.outbox (
    event_id uuid PRIMARY KEY,
    decision_id uuid NOT NULL UNIQUE
        REFERENCES dq_identity.identity_decision_ledger(decision_id),
    tenant_id text NOT NULL,
    graph_version bigint NOT NULL,
    event_type text NOT NULL,
    event_payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    delivered_at timestamptz
);
```

In production, canonically order left/right in `cannot-link` so A–B and B–A are never treated as two distinct pairs; include scope/valid-time/version and check conflicts across **all members of both groups**. The example omits several needed unique/index constraints; never copy-paste as a complete production schema.

## 9. SQL: Querying Current Mappings and Change History

### 9.1. Current entity map

```sql
SELECT
    l.tenant_id,
    l.source_system,
    l.source_record_id,
    l.entity_id,
    l.valid_from,
    l.decision_id
FROM dq_identity.identity_link_history AS l
WHERE l.tenant_id = :tenant_id
  AND l.valid_to IS NULL
ORDER BY l.entity_id, l.source_system, l.source_record_id;
```

Under a one-source-record → at-most-one-active-entity contract, the unique index guarantees no two active rows share the same key. **However**, the index does not prove all source records that *should* exist are linked; reconcile manifests/coverage to catch missing records.

### 9.2. As-of query by *valid time*

```sql
SELECT
    l.tenant_id,
    l.source_system,
    l.source_record_id,
    l.entity_id
FROM dq_identity.identity_link_history AS l
WHERE l.tenant_id = :tenant_id
  AND :business_as_of >= l.valid_from
  AND (
      l.valid_to IS NULL
      OR :business_as_of < l.valid_to
  );
```

This reflects **one effective timeline**. If a split on Dec 10 is backdated to Dec 03, the updated valid-time projection may no longer describe **what the system knew on Dec 05**. Reconstructing knowledge history requires the **ledger by `recorded_at`/`result_graph_version`** or bitemporal tables.

### 9.3. Decision history by graph version

```sql
SELECT
    tenant_id,
    result_graph_version,
    decision_id,
    event_type,
    decided_at,
    effective_at,
    actor_ref,
    evidence_ref,
    compensates_decision_id,
    payload
FROM dq_identity.identity_decision_ledger
WHERE tenant_id = :tenant_id
ORDER BY result_graph_version;
```

This list is the **audit spine** explaining merges and splits. Without per-member change details in `payload`, replay may fail. Use versioned payload schemas and verify integrity across the event ledger, projection, and graph version.

### 9.4. Checking for overlapping effective intervals

```sql
-- Reports pairs of intervals for the same source record that overlap.
-- Uses [valid_from, valid_to) bounds with infinity if open-ended.
SELECT
    a.tenant_id,
    a.source_system,
    a.source_record_id,
    a.entity_id AS entity_a,
    b.entity_id AS entity_b,
    a.valid_from AS a_from,
    b.valid_from AS b_from
FROM dq_identity.identity_link_history AS a
JOIN dq_identity.identity_link_history AS b
  ON b.tenant_id = a.tenant_id
 AND b.source_system = a.source_system
 AND b.source_record_id = a.source_record_id
 AND b.valid_from > a.valid_from
 AND tstzrange(
         a.valid_from, a.valid_to, '[)'
     ) && tstzrange(
         b.valid_from, b.valid_to, '[)'
     )
WHERE a.tenant_id = :tenant_id;
```

In PostgreSQL, `tstzrange(start,NULL,'[)')` represents an unbounded upper interval. For equal `valid_from`, the primary key prevents two rows with the same source key and start timestamp. This query spots existing overlaps yet **does not replace exclusion constraints when direct enforcement is required**.

## 10. SQL: Transaction Splitting One Member Out of a Group

Concrete example: in tenant `T1`, FINANCE record `F910` is currently wrongly linked to `E-A`. The reviewer has evidence `F910` belongs to `E-B`; `E-B` exists, matches `entity_kind`, and is allowed to become active again. The split timestamp `:effective_at` is **after the old `valid_from`** and is not backdated.

### 10.1. Ordered illustrative transaction

```sql
BEGIN;

-- Step 1. Lock tenant version and compare expected_version.
SELECT graph_version
FROM dq_identity.graph_state
WHERE tenant_id = :tenant_id
FOR UPDATE;

-- Application must confirm graph_version = :expected_graph_version.
-- If different: ROLLBACK and require reviewer re-evaluation.

-- Step 2. Verify F910 links to E-A, E-B shares tenant/kind,
-- cannot-links and approval are verified in app/SQL layer.
-- Never skip this step in production.

-- Step 3. Write immutable decision. Payload must record before/after.
INSERT INTO dq_identity.identity_decision_ledger (
    decision_id, tenant_id, event_type,
    expected_graph_version, result_graph_version,
    decided_at, effective_at, actor_ref, evidence_ref,
    rule_version, idempotency_key, compensates_decision_id,
    payload
) VALUES (
    :decision_id, :tenant_id, 'SPLIT',
    :expected_graph_version, :expected_graph_version + 1,
    :decided_at, :effective_at, :actor_ref, :evidence_ref,
    :rule_version, :idempotency_key,
    :compensates_decision_id, :decision_payload::jsonb
);

-- Step 4. Close old link with explicit guards against wrong updates.
UPDATE dq_identity.identity_link_history
SET valid_to = :effective_at
WHERE tenant_id = :tenant_id
  AND source_system = 'FINANCE'
  AND source_record_id = 'F910'
  AND entity_id = 'E-A'
  AND valid_to IS NULL
  AND valid_from < :effective_at;

-- Application must verify UPDATE touched exactly 1 row; if 0 or >1:
-- ROLLBACK, do not proceed to INSERT new link.

-- Step 5. Insert new link. Source ID is original key, unchanged.
INSERT INTO dq_identity.identity_link_history (
    tenant_id, source_system, source_record_id,
    entity_id, valid_from, valid_to, decision_id
) VALUES (
    :tenant_id, 'FINANCE', 'F910',
    'E-B', :effective_at, NULL, :decision_id
);

-- Step 6. Increment version conditionally (defense in depth).
UPDATE dq_identity.graph_state
SET graph_version = graph_version + 1,
    updated_at = :decided_at
WHERE tenant_id = :tenant_id
  AND graph_version = :expected_graph_version;

-- Application must verify UPDATE touched exactly 1 row.

-- Step 7. Outbox within the SAME transaction as the mapping.
INSERT INTO dq_identity.outbox (
    event_id, decision_id, tenant_id,
    graph_version, event_type, event_payload
) VALUES (
    :outbox_event_id, :decision_id, :tenant_id,
    :expected_graph_version + 1, 'ENTITY_SPLIT_RECORDED',
    :outbox_payload::jsonb
);

COMMIT;
```

**Important:** this is a **transaction template**, not a self-contained safe script. The application must verify `SELECT`, `UPDATE`, evidence, permissions, `cannot-link`, entity kind, `graph_version`, and roll back immediately on precondition failure. Production may encapsulate row-count checks inside stored procedures/transaction coordinators so application code cannot overlook them.

### 10.2. Adjustments required for production use

- **Idempotency:** on retry with the same `idempotency_key`, the unique constraint blocks duplicate ledger inserts. The executor must read back the applied decision, verify matching payload, and return "already applied" rather than closing/opening links a second time. A unique error alone does not prove it applied identically.
- **Graph concurrency:** `SELECT ... FOR UPDATE` locks graph state per tenant; any other writer updating links/ledgers must follow the exact same locking protocol. A worker skipping the lock causes races; add constraints and bounded retries.
- **Current membership:** verify `(source_system,source_record_id)` belongs to `E-A` at `expected_graph_version`. If someone already moved F910, do not apply a new decision based on stale state.
- **History time:** `:effective_at` must exceed the start of the old link; forbid negative/zero-length intervals. The pattern above **does not handle backdated splits** or bitemporal axes.
- **Entity kind:** `E-A` and `E-B` must share tenant and compatible legal-entity kind; the FK guarantees entity existence, not matching kind.
- **Cannot-link:** when splitting due to conflict, confirm post-split groups **contain zero remaining cannot-link pairs**; for merges, confirm no new cannot-link forms inside the merged group.
- **Replay:** payload must store before/after membership changes and versions; recording only `E-A -> E-B` without `F910` is insufficient to replay.
- **Golden projection:** invalidate/recompute golden attributes per source lineage; may run post-commit via outbox with an explicit pending state.

### 10.3. Do not rely on picking a "winning record" to split

An unsafe anti-pattern:

```sql
-- DO NOT use to fix history:
-- DELETE FROM source_records WHERE entity_id = 'E-B';
-- UPDATE all_facts SET entity_id = 'E-A' WHERE entity_id = 'E-B';
```

This destroys provenance, erases identity, and makes identifying wrongly published data impossible. Mutate only **versioned identity links** and re-project dependent tables within approved scope; never delete source facts merely because two records were once thought duplicates.

## 11. Post-Split Data Controls: Invariants and Reconciliation

### 11.1. One source record never holds two current links

```sql
SELECT
    tenant_id,
    source_system,
    source_record_id,
    COUNT(*) AS active_link_count
FROM dq_identity.identity_link_history
WHERE valid_to IS NULL
GROUP BY tenant_id, source_system, source_record_id
HAVING COUNT(*) > 1;
```

If the unique index is enforced, this query returns 0 rows. Yet **0 violations here does not prove all source records are linked**. To spot unmapped source records, extract expected source keys from source tables/manifests and anti-join against active links. If sources are incomplete, report coverage explicitly rather than defaulting to `PASS`.

### 11.2. Source records without an active link

```sql
WITH source_keys AS (
    SELECT DISTINCT
        tenant_id, source_system, source_record_id
    FROM dq_identity.source_records
    WHERE tenant_id = :tenant_id
)
SELECT
    s.tenant_id, s.source_system, s.source_record_id
FROM source_keys AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_identity.identity_link_history AS l
    WHERE l.tenant_id = s.tenant_id
      AND l.source_system = s.source_system
      AND l.source_record_id = s.source_record_id
      AND l.valid_to IS NULL
);
```

**Not every source record must be linked**: new records may be `UNRESOLVED` or out-of-scope types. To emit `FAIL`, apply a `LINK_REQUIRED` rule with status and deadline. For records lacking evidence, emit `INSUFFICIENT_DATA` with owner and `recheck_at`.

### 11.3. Links pointing to non-existent or cross-tenant entities

FKs in Section 8 prevent many cases inside the same database. In warehouses or engines without enforced FKs, anti-join on tenant and version:

```sql
SELECT
    l.tenant_id, l.source_system, l.source_record_id, l.entity_id
FROM dq_identity.identity_link_history AS l
WHERE l.valid_to IS NULL
  AND NOT EXISTS (
      SELECT 1
      FROM dq_identity.canonical_entities AS e
      WHERE e.tenant_id = l.tenant_id
        AND e.entity_id = l.entity_id
  );
```

A missing parent in a warehouse **can stem from late-arriving entity data**. Confirm reference readiness/snapshot alignment before calling a definite `FAIL`.

### 11.4. Check cannot-links inside every entity

Suppose `cannot_link_evidence` from Section 8 lists two records verified **not the same legal entity**. If both currently map to one entity, that is a high-severity conflict candidate:

```sql
SELECT
    c.tenant_id,
    c.cannot_link_id,
    l1.entity_id AS conflicting_entity
FROM dq_identity.cannot_link_evidence AS c
JOIN dq_identity.identity_link_history AS l1
  ON l1.tenant_id = c.tenant_id
 AND l1.source_system = c.left_source
 AND l1.source_record_id = c.left_record_id
 AND l1.valid_to IS NULL
JOIN dq_identity.identity_link_history AS l2
  ON l2.tenant_id = c.tenant_id
 AND l2.source_system = c.right_source
 AND l2.source_record_id = c.right_record_id
 AND l2.entity_id = l1.entity_id
 AND l2.valid_to IS NULL
WHERE c.valid_to IS NULL;
```

Emit `FAIL` only once the cannot-link is **verified for the right grain/scope and still effective**. A conflict between two different **branches** does not prove both records cannot belong to the same **parent legal entity**.

### 11.5. Verify golden attributes against provenance

After splitting F910 back to E-B, attributes previously pulled from F910 onto golden E-A must be recomputed. An illustrative rule:

```text
FOR EACH golden attribute of E-A:
    evidence_source_record must have an active link to E-A
    OR be explicitly permitted by historical/as-of policy.
```

Do not just compare text: names, addresses, and account numbers can match across records even when provenance is invalid. Check **source keys and versions**. A golden attribute sourced outside the group may remain only under an explicit, explainable policy (such as a shared external registry).

## 12. Java 17: Planning Merges/Splits Without Overwriting State

The Java 17 snippet below illustrates **decision preflight**. It takes a graph captured at a specific version, current links, and `cannot-link` pairs. The output is a **plan** for a transaction executor to run, never mutating the database directly.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class IdentityChangePlanner {
    public enum Outcome {
        READY, BLOCKED, INSUFFICIENT_DATA
    }

    public record SourceKey(
        String tenantId,
        String sourceSystem,
        String sourceRecordId
    ) {}

    public record CannotLink(
        SourceKey left,
        SourceKey right
    ) {
        boolean conflicts(Set<SourceKey> group) {
            return group.contains(left) && group.contains(right);
        }
    }

    public record Snapshot(
        String tenantId,
        long graphVersion,
        Map<SourceKey, String> activeMembership,
        Set<CannotLink> verifiedCannotLinks,
        boolean referencesReady
    ) {}

    public record ChangePlan(
        Outcome outcome,
        String reasonCode,
        long expectedGraphVersion,
        Map<SourceKey, String> assignments,
        List<SourceKey> affectedRecords
    ) {}

    // MERGE: move all members of fromEntity into toEntity.
    public static ChangePlan planMerge(
        Snapshot snapshot,
        long expectedVersion,
        String fromEntity,
        String toEntity,
        String evidenceRef,
        boolean approved
    ) {
        Objects.requireNonNull(snapshot, "snapshot");
        if (!commonPreflight(snapshot, expectedVersion,
                fromEntity, toEntity, evidenceRef, approved)) {
            return blocked(snapshot,
                "STALE_GRAPH_OR_UNAPPROVED_CONTEXT");
        }

        Set<SourceKey> sourceGroup = membersOf(
            snapshot, fromEntity);
        Set<SourceKey> targetGroup = membersOf(
            snapshot, toEntity);
        if (sourceGroup.isEmpty() || targetGroup.isEmpty()) {
            return unresolved(snapshot,
                "MERGE_ENTITY_MEMBERSHIP_NOT_VERIFIED");
        }

        Set<SourceKey> union = new HashSet<>(sourceGroup);
        union.addAll(targetGroup);
        for (CannotLink c : snapshot.verifiedCannotLinks()) {
            if (c.conflicts(union)) {
                return blocked(snapshot,
                    "VERIFIED_CANNOT_LINK_ACROSS_MERGE");
            }
        }

        Map<SourceKey, String> moves = new HashMap<>();
        for (SourceKey key : sourceGroup) {
            moves.put(key, toEntity);
        }
        return ready(snapshot, moves);
    }

    // SPLIT: move a verified subset out to a target entity.
    public static ChangePlan planSplit(
        Snapshot snapshot,
        long expectedVersion,
        String fromEntity,
        String toEntity,
        Set<SourceKey> membersToMove,
        String evidenceRef,
        boolean approved
    ) {
        Objects.requireNonNull(snapshot, "snapshot");
        if (!commonPreflight(snapshot, expectedVersion,
                fromEntity, toEntity, evidenceRef, approved)) {
            return blocked(snapshot,
                "STALE_GRAPH_OR_UNAPPROVED_CONTEXT");
        }
        if (membersToMove == null || membersToMove.isEmpty()) {
            return unresolved(snapshot,
                "SPLIT_MEMBER_SET_NOT_VERIFIED");
        }
        Set<SourceKey> oldGroup = membersOf(
            snapshot, fromEntity);
        if (!oldGroup.containsAll(membersToMove)
                || membersToMove.size() == oldGroup.size()) {
            return blocked(snapshot,
                "INVALID_SPLIT_SUBSET");
        }

        // Target may already hold members. Never merge into target
        // if moving introduces a cannot-link in the resulting group.
        Set<SourceKey> newTargetGroup = membersOf(
            snapshot, toEntity);
        newTargetGroup.addAll(membersToMove);

        Set<SourceKey> remaining = new HashSet<>(oldGroup);
        remaining.removeAll(membersToMove);
        for (CannotLink c : snapshot.verifiedCannotLinks()) {
            if (c.conflicts(newTargetGroup)
                    || c.conflicts(remaining)) {
                return blocked(snapshot,
                    "CANNOT_LINK_REMAINS_INSIDE_RESULT_GROUP");
            }
        }

        Map<SourceKey, String> moves = new HashMap<>();
        for (SourceKey key : membersToMove) {
            moves.put(key, toEntity);
        }
        return ready(snapshot, moves);
    }

    private static boolean commonPreflight(
        Snapshot s, long version,
        String from, String to,
        String evidenceRef, boolean approved
    ) {
        return s.referencesReady()
            && s.graphVersion() == version
            && s.activeMembership() != null
            && s.verifiedCannotLinks() != null
            && from != null && !from.isBlank()
            && to != null && !to.isBlank()
            && !from.equals(to)
            && evidenceRef != null && !evidenceRef.isBlank()
            && approved;
    }

    private static Set<SourceKey> membersOf(
        Snapshot s, String entityId
    ) {
        Set<SourceKey> result = new HashSet<>();
        for (var entry : s.activeMembership().entrySet()) {
            if (entry.getKey() != null
                    && Objects.equals(
                        entry.getKey().tenantId(), s.tenantId())
                    && entityId.equals(entry.getValue())) {
                result.add(entry.getKey());
            }
        }
        return result;
    }

    private static ChangePlan ready(
        Snapshot s, Map<SourceKey, String> moves
    ) {
        return new ChangePlan(
            Outcome.READY, "PLAN_VERIFIED",
            s.graphVersion(), Map.copyOf(moves),
            List.copyOf(moves.keySet()));
    }

    private static ChangePlan blocked(
        Snapshot s, String reason
    ) {
        return new ChangePlan(
            Outcome.BLOCKED, reason, s.graphVersion(),
            Map.of(), List.of());
    }

    private static ChangePlan unresolved(
        Snapshot s, String reason
    ) {
        return new ChangePlan(
            Outcome.INSUFFICIENT_DATA, reason,
            s.graphVersion(), Map.of(), List.of());
    }
}
```

### 12.1. Properly understanding the planner's limits

- The planner checks **group structure and supplied cannot-links only**. It does not independently verify registries, legal documents, external policies, entity kind, or lifecycle. Callers must ensure the snapshot matches tenant, type, and reference sources.
- `READY` means **ready to build a transaction under modeled preconditions**, **not that the merge/split succeeded**. After planning, the executor must re-check graph version/permissions/evidence inside the transaction.
- When splitting into an existing entity, verify `toEntity` genuinely exists and matches grain. Relying on memberships alone to detect conflicts might miss an empty entity table; DB/FK layers and policies must enforce this.
- If a group already carried an invalid cannot-link beforehand, splitting must clear all conflicts across every resulting group; the planner blocks plans leaving conflicts yet **does not automatically search for an optimal partition**.
- `Set<CannotLink>` lacks TTL/effective scope in this snippet. Production needs `valid_from`, `valid_to`, registry scope, and version, ignoring expired evidence.
- `record SourceKey` never touches source attributes; this intentionally leaves raw data intact while changing only mappings.
- `List.copyOf(moves.keySet())` **does not guarantee deterministic order** when `moves` is a `HashMap`; production should sort by tenant/source/record before serializing payloads/hashes for deterministic idempotency.
- When splitting a **single-member** group or moving every member to another entity due to relabeling, the example intentionally **blocks** because that is a `REASSIGN`/rename rather than splitting one group in two. Use a dedicated event type and policy.

### 12.2. Pre-use syntax note

In production code, variable names and comments should align consistently with team coding standards (English or Vietnamese); the Java code above needs no libraries outside JDK 17. To test it, construct an immutable snapshot, add verified `CannotLink` entries, invoke `planMerge`/`planSplit`, and assert `outcome` and `reasonCode`. Never hit production DBs just to test planning functions.

### 12.3. Test-case matrix

| Case | Expected plan outcome |
| --- | --- |
| Merge A+B, no cannot-links, valid evidence/approval, matching version | `READY`, list of source records from group B moving to A. |
| Merge A+B with verified `cannot-link(P101,F910)` | `BLOCKED`. |
| Merge when graph version bumped from 12 to 13 | `BLOCKED` on stale graph. |
| Merge when registry/source readiness missing | `BLOCKED` or `INSUFFICIENT_DATA` per preflight policy; do not commit. |
| Split group A into A/B, move F910, confirm remaining vs. target conflict-free | `READY`. |
| Split choosing source record not currently in A | `BLOCKED`. |
| Split choosing all members of A leaving zero behind | `BLOCKED` under example split policy; consider REASSIGN. |
| Split leaving two cannot-link records together inside target B | `BLOCKED`. |
| Retry with already-applied decision/idempotency key | Executor returns "already applied" after verifying payload, **never re-applying**. |

## 13. Downstream and Caches: What Must a Split Fix?

You cannot simply inspect `identity_link_history` and declare the incident closed. An MDM system propagates outputs to many places:

| Consumer | Impact of false merge | Post-split action |
| --- | --- | --- |
| **Search index** | Searching A returns B's names/addresses. | Reindex affected entities and aliases; invalidate versioned caches. |
| **Spend reports** | Spend for A and B summed together. | Recompute aggregates across impacted periods/versions; reconcile before/after totals. |
| **Operations dashboard** | One entity displays unrelated accounts. | Refresh projections; never delete real accounts. |
| **Access control system** | B's data exposed under A. | Prioritize permission audit, revoke bad access, review access logs per policy. |
| **Event warehouse** | Facts stored `entity_id=E-A` despite originating from B. | Preserve `source_record_id`, re-materialize by mapping version or record adjustments. |
| **Financial system** | Balances/limits or transactions tied to merged entity. | Escalate to owner for compensating/reconciliation entries; never delete posted transactions. |
| **Model/feature store** | Features mixed A/B, skewing scoring. | Identify affected training snapshots/features, invalidate/recompute as needed. |

### 13.1. Outbox, inbox, and idempotent consumers

After the merge/split transaction commits, the outbox emits:

```json
{
  "event_id": "EV-00042",
  "tenant_id": "T1",
  "decision_id": "DEC-20261210-00042",
  "event_type": "ENTITY_SPLIT_RECORDED",
  "graph_version": 13,
  "affected_entities": ["E-A", "E-B"],
  "moved_source_records": [
    {"source_system": "FINANCE", "source_record_id": "F910"}
  ]
}
```

A consumer should:

1. Record `event_id` in a uniquely keyed **dedup inbox**.
2. Enforce non-regressing event versions; if v13 arrives before v12, follow wait/rebuild policies rather than blindly applying "last arrival wins".
3. Recompute only affected data using source keys and mapping versions.
4. Persist `applied_graph_version`, checkpoints, and reconciliation checksums/record counts.
5. On retry, never double-apply aggregate adjustments or trigger business actions twice.
6. If events go missing, support **rebuilding projections from the ledger/snapshot**.

Broker **exactly-once** delivery does not guarantee once-only side effects outside the broker. Enforce idempotency in target databases/APIs, proper transactions, and reconciliation.

### 13.2. Effective redirect/alias maps

A client may have cached the old `E-B`. Post-split requires policy for:

- Should `E-B` be restored as an active identity?
- What should a client querying the old ID **as-of version v12** receive?
- For current queries, does the old ID resolve to **one deterministic target** or multiple targets requiring extra context?
- What TTL/version do alias caches use and how do splits invalidate them?
- Does the API return `mapping_version` and `resolved_from_id` so callers know which version they received?

Never silently turn all old redirects into E-A once a split confirms E-B is a distinct entity.

## 14. Data Quality: Measuring Merge Errors and Split Readiness

### 14.1. Do not equate split counts with total quality

A low split rate may reflect few errors **or** lack of detection/review mechanisms. Conversely, rising splits after deploying better audits can reflect **uncovering historical errors**, not worse current algorithms.

Interpret metrics alongside **cohort, observation window, scope, rule version, and review coverage**:

| Metric | Unit | Notes |
| --- | --- | --- |
| `merge_decisions` | Merge decisions in cohort. | Not equal to affected record count. |
| `verified_false_merges` | Merges proven wrong against gold truth. | May be discovered many days later. |
| `false_merge_share_of_reviewed` | Verified false merges / reviewed merges. | Valid only for reviewed set; prone to bias. |
| `split_decisions` | Committed split decisions. | One split can fix multiple bad merges. |
| `source_records_reassigned` | Moved source keys. | Do not use `COUNT(*)` on history instead of source counts. |
| `affected_fact_rows` | Facts impacted by bad mapping. | Can vastly outnumber source records. |
| `unresolved_identity_links` | Links awaiting verification. | Assign owners, queue age, and SLAs. |
| `cannot_link_conflicts` | Active groups containing forbidden pairs. | Must-link/cannot-link evidence must be versioned. |
| `current_link_uniqueness_violations` | Source records with >1 current link. | Evaluated at exact entity grain and scope. |
| `lineage_coverage` | Outputs with full source evidence/version / checkable outputs. | Enables splits and audits. |
| `downstream_correction_coverage` | Critical consumers applying fix / impacted consumers. | Does not imply every business transaction was reversed. |
| `time_to_detect` | From bad merge to evidenced detection. | Do not confuse detection time with event time. |
| `time_to_recover` | From incident confirmation until remediation criteria pass. | Define explicit closure criteria. |

### 14.2. Example of denominators and coverage

Suppose a month has **200 merge decisions**, 120 independently reviewed:

- 105 confirmed correct.
- 15 confirmed false merges.
- 80 **not yet sufficiently reviewed**.

```text
review_coverage = (105 + 15) / 200 = 60%
false_merge_share_among_reviewed = 15 / 120 = 12.5%
confirmed_false_merge_lower_bound = 15 / 200 = 7.5%
possible_false_merge_upper_bound = (15 + 80) / 200 = 47.5%
```

These bounds are **logical scenarios for the 200-merge cohort**, not statistical confidence intervals. If the 80 unreviewed merges carry different risk profiles than the reviewed 120, **12.5% does not generalize** to all 200 merges. Never turn "no error reported yet" into "correct merge".

Out of the 15 bad merges, 12 split decisions were executed:

```text
resolved_incidents = 12
confirmed_false_merges = 15
split_action_coverage = 12 / 15 = 80%
```

**This is not yet recovery coverage**, because consumers may not have updated yet; one split may fix multiple merges or one merge may need multiple splits. Measure fully using **incidents requiring remediation** and per-incident downstream reconciliation criteria.

### 14.3. Precision/recall of merge decisions

Given an independently labeled pair set:

```text
TP = predicted same entity and truly same entity
FP = predicted same entity yet truly different entities
FN = missed truly same-entity pair
TN = predicted different and truly different

precision = TP / (TP + FP)
recall = TP / (TP + FN)
```

**False merges** are identity FPs, yet one **merge decision** can consolidate multiple records and many pairs, so never equate `false_merge_decisions` with `FP pair count` without aligning measurement units. Also, blocking can miss true matches before scoring; check **candidate recall** on a proper truth set.

### 14.4. P/F/U/N/A for DATA_QUALITY rules

| Rule | `PASS` | `FAIL` | `INSUFFICIENT_DATA` | `NOT_APPLICABLE` |
| --- | --- | --- | --- | --- |
| `ACTIVE_LINK_UNIQUENESS` | One current link/record per policy. | Two current links confirmed erroneous. | Scope/key/version unverified. | Record type exempt from entity linking. |
| `MERGE_EVIDENCE_REQUIRED` | Approval and evidence satisfy contract. | Committed merge lacks required evidence. | Evidence service unavailable. | Event is not a merge. |
| `NO_VERIFIED_CANNOT_LINK_IN_ENTITY` | Zero conflicts inside group with complete reference sources. | Active verified cannot-link inside same entity. | Incomplete reference data. | Group outside rule scope. |
| `GOLDEN_LINEAGE_VALID` | Attributes carry valid source provenance matching mapping version. | Attribute pulled from out-of-group record violating policy. | Missing snapshot/lineage version. | No golden attributes apply. |
| `SPLIT_DOWNSTREAM_RECONCILED` | Required consumers applied corrected version and reconciled. | Past deadline, evidence shows consumer unpatched/wrong. | Before deadline or missing checkpoint. | No consumers impacted. |

A rule timing out has **`execution_status=FAILED`**—never auto-assign quality `PASS` or `FAIL` to pairs. Quality statuses require **scope and evidence**; an unready reference catalog can make a rule `INSUFFICIENT_DATA`, while a **telemetry/heartbeat SLA** rule can still `FAIL` separately.

## 15. Monitoring, Operations, and Incident Management

### 15.1. Severity policy

| Situation | Potential severity tier | Action |
| --- | --- | --- |
| Candidate similar names, no verified ID | Review per normal SLA. | Never auto-merge or overwrite keys. |
| Merge exposes data across two tenants/legal entities | High-priority incident. | Block access/auto-merge on group, audit permissions; escalate per policy. |
| Bad merge skews spend reporting | Audited mapping fix and restatement. | Isolate periods/sources, notify report owners and reconcile. |
| Split committed yet consumer stuck on old version | Propagation incident. | Retry outbox/inbox, rebuild projection, verify checkpoints. |
| Post-merge member verification incomplete | Insufficient evaluation data. | Flag U, collect evidence, keep raw records, and recheck. |
| Graph version changed during reviewer approval | Stale decision. | Cancel old plan and re-inspect state; never apply blindly. |

### 15.2. A closable incident workflow

1. **Detect:** confirm false-merge evidence, never relying on a single similarity score.
2. **Contain:** pause auto-merging on the group, curb further blast radius, check access rights if needed.
3. **Assess:** identify affected source keys, graph versions, golden attributes, consumers, and fact cohorts.
4. **Approve:** accountable owner approves split/reassignment and compensation plan.
5. **Execute:** ledger + projection transaction; emit outbox event.
6. **Reconcile:** verify current links, cannot-links, lineage, consumer versions, fact counts, and restated reports.
7. **Prevent:** adjust rules, thresholds, blocking, evidence checks, and regression-test on truth labels.
8. **Close:** store closing evidence, timestamp, owner, report, and recovery metrics.

An incident must not close merely because the **split record committed** while dependent systems still read old mappings. Conversely, unaffected consumers should be marked **`NOT_APPLICABLE` with evidence**, rather than artificially lowering coverage rates.

### 15.3. Drill-down dashboards

Drill from **tenant → entity group → decision → source keys → downstream consumer → reconciliation**. Every level should expose `graph_version`, finalization status, timestamps, reason codes, source refs, impacted fact counts, and owners. Track:

- Merge/split counts by rule version and month.
- Decisions missing evidence, missing source keys, verified false merges.
- Current-link uniqueness and cannot-link conflicts.
- Review backlog and age of under-evidenced cases.
- Lineage completeness rate, propagation latency, consumer lag by graph version.
- Accounts/reports needing restatement and approval status.
- On-time/complete source arrival rate per manifest so matching does not conclude prematurely.

## 16. Practice Exercises with Solutions

### Exercise 1 — Tracking merge and split history

In tenant T1, initially:

```text
graph_version = 10
E-A: P101, F909
E-B: F910
```

At Dec 03, `MERGE E-B -> E-A` moves the graph to v11. At Dec 05, Warehouse adds `W551` into E-A (v12). At Dec 10, F910 is found to be legal entity B.

**Task:** can the v11 merge be undone by moving **every** record added after v10 to E-B?

**Answer:** No. `W551` arrived after the merge yet does not necessarily belong to B. Verify each source record, build a partitioning plan from current evidence and expected graph version v12. The new `SPLIT` decision must specify which records move, which fields recompute, reasons, and impacts; preserve merge event v11 in the ledger.

### Exercise 2 — Valid time and recorded time

The system recorded an erroneous merge on Dec 03 and learned of the bug on Dec 10. Reviewers conclude F910 actually **never** belonged to E-A.

**Question:** do the answers to "what did the system believe on Dec 05?" and "what do we now know was the true identity on Dec 05?" differ?

**Answer:**

- Historical known-as-of Dec 05: `F910 -> E-A`, because merge v11 was published.
- Corrected business truth for Dec 05: `F910 -> E-B`, if authoritative evidence confirms B throughout the period.

Supporting both requires a bitemporal model or a sufficiently detailed decision ledger + snapshots. A single `valid_from` column cannot preserve both views.

### Exercise 3 — Non-violable constraints

A group contains `P101`, `F909`, `F910`; the verified directory confirms `P101` and `F910` are **cannot-link**, while `P101` and `F909` are the same legal entity.

**Question:** may all three stay in E-A if their names are very similar?

**Answer:** No. Split F910 off E-A and check B's type and tenant. Rule `NO_VERIFIED_CANNOT_LINK_IN_ENTITY` evaluates to `FAIL` when references are complete and the conflict is active. Reviewers must also check new post-split pairs so group B gains no new conflicts.

### Exercise 4 — Checking current links with SQL

Write SQL to find source records with **more than one** active link and source records with zero links. Explain:

```sql
-- Groups with >1 active link
SELECT tenant_id, source_system, source_record_id, COUNT(*) AS n
FROM dq_identity.identity_link_history
WHERE valid_to IS NULL
GROUP BY tenant_id, source_system, source_record_id
HAVING COUNT(*) > 1;
```

**Additional answer:** use `NOT EXISTS` from `source_record_keys` or `SELECT DISTINCT` source keys to find unlinked records (Section 11.2). Unlinked records are not automatically errors: they may be `UNRESOLVED` or out of scope. Check contract, SLA, and expected sources before emitting `FAIL`.

### Exercise 5 — Version conflicts and idempotency

A reviewer approves a split on `graph_version=12`. Before the job executes, another worker adds a new record, bumping the graph to v13. The old split job also receives the same `idempotency_key` twice due to retry.

**Answer:** never apply a v12 plan onto v13 without re-review; read and verify versions under a transaction lock. If the decision already committed, retries sharing the idempotency key verify matching payload and return already-applied without inserting extra links or ledger rows. If uncommitted and the graph moved, require re-planning and fresh approval.

### Exercise 6 — Impact cost and reconciliation

Erroneous merge `E-B→E-A` caused:

- Search cache corruption on 3 records.
- Wrong spend reports across 12,000 fact rows.
- 5 golden attributes wrongly inheriting provenance from B.

After splitting, the identity link table is fixed, yet the search cache remains on v12 while the graph is v13.

**Question:** is the incident closed? Which metrics track recovery?

**Answer:** Not yet. Invalidate/reindex caches, recompute impacted 12,000 fact rows in scope, verify the 5 golden attributes, and record `applied_graph_version` checkpoints plus per-consumer reconciliation outcomes. Metrics: `affected_fact_rows`, `lineage_coverage`, `downstream_correction_coverage`, `consumer_version_lag`, `time_to_recover`.

### Exercise 7 — False-merge denominators

In a cohort of 200 merges, 120 are independently reviewed, with 15 bad merges. 80 are unreviewed.

```text
review_coverage = 120/200 = 60%
false_merge_share_reviewed = 15/120 = 12.5%
confirmed_lower_bound = 15/200 = 7.5%
possible_upper_bound = (15+80)/200 = 47.5%
```

**Question:** is reporting a system-wide false-merge rate of 12.5% accurate?

**Answer:** No, if the reviewed sample is unrepresentative or the full cohort was not checked. Report the rate on **reviewed**, coverage, unreviewed count, and sampling method. Assess bias across source, entity type, score/threshold, and impact severity.

### Exercise 8 — Designing a compensating event

Design a `SPLIT` for `F910 -> E-B` including:

- New `decision_id`, `compensates_decision_id` pointing to old MERGE.
- `expected_graph_version`, `result_graph_version`.
- Specific `before/after membership` for F910.
- `evidence_ref`, reviewer/approval, `effective_at`, `decided_at`.
- `idempotency_key`, affected downstream consumers, and `recheck_at`.

**Explanation:** never delete the old MERGE from the ledger because you lose decision history and cannot explain reports generated prior to the split.

### Exercise 9 — Transitive false merges

A matches B with similarity 0.95, B matches C with similarity 0.95, yet A and C carry differing verified legal registry IDs.

**Question:** may connected components over edges > 0.9 merge A, B, and C?

**Answer:** No. Similarity does not satisfy same-entity transitivity. Require verified links/cannot-links, group-wide pre-merge checks, versioned evidence, and split/undo capability.

### Exercise 10 — Distinguishing DQ outcomes from execution status

| Case | Appropriate outcome |
| --- | --- |
| Evidenced split, post-commit links valid, consumers applied version and reconciled | `PASS` per respective rule. |
| Merge verified to combine two distinct legal entities | `FAIL` on identity correctness rule. |
| Name-similar candidate lacking registry/reference | `INSUFFICIENT_DATA` on identity verification rule; no auto-merge. |
| Optional relation inapplicable to out-of-scope record types | `NOT_APPLICABLE` with justification. |
| Validation job timed out | `execution_status=FAILED`; do not automatically mark all links DQ `FAIL`. |
| Outbox published successfully yet consumer has not reported checkpoint | Insufficient propagation evidence; monitor consumer SLA. |

### Exercise 11 — Building a Java test suite

Using `IdentityChangePlanner`:

1. Build group E-A with P101/F909 and E-B with F910; test `planMerge(E-B,E-A)` without cannot-links.
2. Add cannot-link P101/F910 and verify merge returns `BLOCKED`.
3. Create a mismatched snapshot with graphVersion 13 vs. expectedVersion 12; verify plan is blocked.
4. Simulate group A holding P101/F909/F910; split `{F910}` to E-B and verify `READY`.
5. Test splitting a source key not in A and splitting all of A; both must be blocked under example policy.
6. Verify a tenant T2 source key cannot be moved by a tenant T1 plan; add a guard if requested sets contain cross-tenant keys.
7. Build deterministic payloads by **sorting source keys**, confirming retries of the same request yield identical digests.

**Note:** step (6) is vital: in production verify **every key in `membersToMove` belongs to the exact tenant**, rather than relying solely on `containsAll` when input snapshots are unvalidated.

## 17. Key Takeaways

- **Never consolidate by deleting or collapsing away original records.** Preserve source keys, source versions, and evidence sources. A golden entity is a **governed projection**, never a place to erase source history.
- Every `MERGE`/`SPLIT` needs an **append-only decision ledger**, evidence, actor/approval, `expected_graph_version`, member lists, and `idempotency_key`; fix mistakes via **compensating events**, never deleting past events.
- Distinguish **history as known then** from **history amended to business truth**. Queries may need both recorded time and valid time; backdated splits require proper bitemporal or replay models.
- Fixing links on a split **is not enough**: re-check cannot-links, current/historical uniqueness, golden attribute lineage, alias resolution, consumer checkpoints, reports, and business compensations if needed.
- Measure **false merges, review coverage, unresolved cases, graph conflicts, downstream corrections, time-to-recover, and arrival coverage** at the right grain and denominator; keep `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` separate from execution status.
- Entity matching belongs to **DATA_QUALITY**: combine PostgreSQL, Java 17, reference data, audits, and pipelines to safeguard **completeness, validity, accuracy, consistency, uniqueness, and timeliness**—not merely name similarity.
