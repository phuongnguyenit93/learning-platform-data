# Assessing the Impact of Object Deletion, Merging, and Rekeying

## Lesson Objectives

In the **DATA_QUALITY** module, **referential integrity** goes beyond checking whether a foreign key finds a primary key. When systems **delete**, **merge**, or **rekey** customers, suppliers, products, or accounts, relationships across multiple tables and data sources can shift simultaneously. A successful SQL statement can still wipe out historical transactions, attach orders to the wrong person, multiply rows after JOINs, or cause reports across two systems to contradict each other.

This lesson belongs to the **Referential Integrity** chapter on **"Assessing the Impact of Object Deletion, Merging, and Rekeying"**, guiding learners to evaluate the **blast radius** before modifying data and re-verify all relationships afterward. The content ties into all six quality dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—with hands-on **PostgreSQL, Java 17**, data profiling, quality gates, monitoring, and pipeline error handling.

After this lesson, learners will be able to:

1. Distinguish **hard delete**, **soft delete/retire**, **identity merge**, and **rekey** both technically and in business terms.
2. Identify direct dependents, indirect dependents, downstream reports, and primary/foreign key constraints.
3. Perform a **dry-run impact assessment**: counting keys, fact rows, payments, support cases, monetary totals, and affected reference statuses.
4. Design merges that preserve **original identities and lineage**, avoiding wrong-person merges or overwriting history.
5. Execute rekeying while managing **aliases, effective intervals, and namespaces**, even when historical events arrive late.
6. Use SQL and Java to issue **PASS / HOLD / BLOCK** decisions, reconcile before–after states, and perform auditable rollbacks or replays.

## 1. Three Operations That Are Not Equivalent

| Operation | Business Goal | Referential Integrity Risks |
| --- | --- | --- |
| **Hard delete** | Permanently remove an entity from storage | Foreign keys lose parents; `CASCADE` can wipe out orders, invoices, payments; historical reports change. |
| **Soft delete / retire** | Stop using an entity while preserving history | Keys still exist, yet applications filtering to inactive records may break "business" JOINs. |
| **Merge** | Confirm two IDs refer to the same entity and consolidate views onto one canonical ID | Double counting, duplicate business keys, merge cycles, merging two different people, wrong effective time. |
| **Rekey** | Change an entity's business code or reference key | Old facts lose parents, codes get reused for different entities, original document codes get lost. |

Examples:

- **Delete:** customer `P30` has no new transactions yet still has **paid orders and an open support case**. Hard-deleting simply because the customer is inactive is dangerous.
- **Merge:** the identity system verifies `P20` and `P10` are the same customer, allowing consolidated reporting from an approved timestamp. Orders originating under `P20` must still retain their original history.
- **Rekey:** `P40` switches from `C400` to `C401`. Both codes belong to **one entity**, yet across two effective intervals.
- **Not a merge:** two customers sharing a full name, phone number, or email is not sufficient proof they are one person. Those attributes can change or be shared/reused.

### 1.1. Ask the Right Questions Before Modifying Data

Every change request requires a **change contract**:

| Question Group | Details to Clarify |
| --- | --- |
| **Scope** | Which source, tenant, entity, business key, identity ID, partition, environment, and snapshot? |
| **Authority** | Who approves deletion/merge/rekey? What evidence proves two IDs belong to one entity? |
| **Timing** | `effective_at`, `approved_at`, `as_of`, watermark, replay schedule, publish deadline? |
| **Dependencies** | Which child tables, grandchild tables, bridges, SCD2, APIs, indexes, and consumers reference it? |
| **Cardinality** | Must each child have one parent, or many via bridges? Could JOINs multiply rows? |
| **Post-change expectations** | Must row counts/monetary totals be conserved, or does the business actually permit deltas? |
| **Recovery** | Is rollback possible? If not, what are the compensating mechanisms and audit trail? |
| **Gates** | Which rules must pass before publish, and which can wait or warn? |

A request to "change code P40" is not authorization to `UPDATE` every table. Distinguish **stable entity IDs** from **mutable business codes** and **technical storage row keys**.

## 2. Dependency Mapping: Do Not Look Only at One Table's FKs

An entity change can propagate across multiple tiers:

~~~mermaid
flowchart TD
    C["Customer identity / alias history"] --> O["Orders / subscriptions"]
    O --> P["Payments / invoices"]
    C --> K["Support cases / consents"]
    C --> D["Dimension SCD2"]
    D --> F["Fact snapshots / BI aggregates"]
    O --> R["Revenue reports"]
    P --> R
    K --> Q["Operational workflow"]
    C -.-> A["External API / cache / search index"]
    A -.-> X["Downstream consumers"]
~~~

If `customer_id` is the parent key of orders, and `order_id` is the parent key of payments, deleting a customer can impact **payments too even though payments has no direct FK to customers**. Streaming systems, API caches, materialized views, or search indexes may not appear in `pg_constraint` yet remain real business dependencies.

### 2.1. Measure Blast Radius Across at Least Four Layers

1. **Direct:** aliases, orders, support cases, and FKs directly referencing the identity.
2. **Indirect:** payments, invoices, shipments, and fact aggregates reached via orders or bridge tables.
3. **Semantic:** who owns revenue/records before and after a merge? Does an old key remain valid at historical timestamps?
4. **Operational:** must CDC producers/consumers, caches, indexes, SLOs, and audit workflows update together?

A query counting rows in the customers table alone does not measure **blast radius**. Conversely, joining all child tables together at once can **multiply rows**: 2 orders × 3 cases produce 6 combinations, not 6 orders/cases.

### 2.2. Confirm Invariants Up Front

Suppose a merge `P20 → P10` only changes the **reporting view**:

- Total **`order_id` count** equals before.
- **Tenant-wide** monetary total is unchanged when no orders are edited/cancelled.
- No order is duplicated after resolution.
- Old orders remain traceable to `original_identity_id`, `original_external_key`, and source documents.
- At an `as_of` before merge time, historical reports still reproduce the old grouping.
- At an `as_of` after merge time, P20 can roll up into P10 in a **current-consolidated view**.

If the business intends to transfer revenue due to correcting an order's legal owner, that requires a **separate documented business adjustment**, not an automatic side effect of an ID merge.

## 3. Designing Stable Keys and Business Code History

### 3.1. Three-Layer Model

| Layer | Data | Purpose |
| --- | --- | --- |
| **Stable identity** | `identity_id=P40`, tenant, lifecycle | Governed entity across time. |
| **Business alias history** | `(tenant, external_key, valid_from, valid_to) → identity_id` | Identifies which entity held a source code at a given time. |
| **Fact / operational record** | `order_id, original_external_key, subject_identity_id, occurred_at` | Preserves keys and evidence at transaction time; reports resolve per policy. |

Suppose:

| Identity | Source Code | Effective UTC | Conclusion |
| --- | --- | --- | --- |
| P40 | `C400` | Nov 01 to **before Dec 10 00:00** | Old code. |
| P40 | `C401` | **Dec 10 00:00** onward | New code. |

Effective intervals use **half-open** form `[valid_from, valid_to)`:

\[
valid\_from \leq occurred\_at
\quad\land\quad
(valid\_to \text{ is null or } occurred\_at<valid\_to).
\]

This ensures a Dec 09 event using C400 still links to P40, while a Dec 10 event must use C401. If an old event arrives in the pipeline after the code changed, **never** replace `occurred_at` with `ingested_at` to pick an alias.

### 3.2. Do Not Equate "Rekeying" with "Changing Entity"

Changing `C400 → C401` is **rekeying P40**. Merging `P20 → P10` is **changing the identity mapping between two identities**. Deleting `P30` is a **lifecycle change**. These three actions have different PK/FK consequences and approval requirements.

Some systems attach FKs directly to business keys; on key changes they may use `ON UPDATE CASCADE`. While sometimes suitable for fixing technical codes, for codes printed on historical invoices/documents, cascade can **erase original values**. Separating stable identities from alias history is generally safer.

## 4. PostgreSQL Hands-On: Building a Multi-Dependency Domain

The SQL uses **PostgreSQL** and runs sequentially in **the same session** because it uses temporary tables. Data and timestamps are purely synthetic for this lesson. The exercise **performs no hard deletes** on the fixture; instead we assess impact and simulate a merge in an approved decision table.

### 4.1. Creating the Registry, Alias History, and Dependent Tables

~~~sql
CREATE TEMP TABLE customer_registry (
    tenant_id text NOT NULL,
    identity_id text NOT NULL,
    lifecycle_status text NOT NULL
        CHECK (lifecycle_status IN ('ACTIVE', 'RETIRED', 'MERGED')),
    PRIMARY KEY (tenant_id, identity_id)
);

INSERT INTO customer_registry VALUES
    ('A', 'P10', 'ACTIVE'),
    ('A', 'P20', 'ACTIVE'),
    ('A', 'P30', 'ACTIVE'),
    ('A', 'P40', 'ACTIVE'),
    ('B', 'P50', 'ACTIVE');

CREATE TEMP TABLE customer_alias_history (
    assignment_id bigint PRIMARY KEY,
    tenant_id text NOT NULL,
    external_key text NOT NULL,
    identity_id text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    FOREIGN KEY (tenant_id, identity_id)
        REFERENCES customer_registry(tenant_id, identity_id)
        ON DELETE RESTRICT
);

INSERT INTO customer_alias_history VALUES
    (1, 'A', 'C100', 'P10',
     '2026-11-01 00:00+00', NULL),
    (2, 'A', 'C200', 'P20',
     '2026-11-01 00:00+00', NULL),
    (3, 'A', 'C300', 'P30',
     '2026-11-01 00:00+00', NULL),
    (4, 'A', 'C400', 'P40',
     '2026-11-01 00:00+00', '2026-12-10 00:00+00'),
    (5, 'A', 'C401', 'P40',
     '2026-12-10 00:00+00', NULL),
    (6, 'B', 'C100', 'P50',
     '2026-11-01 00:00+00', NULL);

CREATE TEMP TABLE order_facts (
    order_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    subject_identity_id text NOT NULL,
    original_external_key text NOT NULL,
    occurred_at timestamptz NOT NULL,
    amount_vnd numeric(14, 0) NOT NULL CHECK (amount_vnd > 0),
    FOREIGN KEY (tenant_id, subject_identity_id)
        REFERENCES customer_registry(tenant_id, identity_id)
        ON DELETE RESTRICT
);

INSERT INTO order_facts VALUES
    ('O001','A','P10','C100','2026-12-09 08:00+00',100000),
    ('O002','A','P20','C200','2026-12-09 09:00+00',200000),
    ('O003','A','P20','C200','2026-12-10 10:00+00',300000),
    ('O004','A','P30','C300','2026-12-09 11:00+00',400000),
    ('O005','A','P40','C400','2026-12-09 23:00+00',500000),
    ('O006','A','P40','C401','2026-12-10 01:00+00',600000),
    ('O007','B','P50','C100','2026-12-09 07:00+00',700000),
    ('O008','A','P10','C100','2026-12-10 02:00+00',800000);

CREATE TEMP TABLE payments (
    payment_id text PRIMARY KEY,
    order_id text NOT NULL
        REFERENCES order_facts(order_id) ON DELETE RESTRICT,
    paid_amount_vnd numeric(14, 0) NOT NULL
);

INSERT INTO payments VALUES
    ('T001','O002',200000),
    ('T002','O003',300000),
    ('T003','O004',400000),
    ('T004','O005',500000);

CREATE TEMP TABLE support_cases (
    case_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    identity_id text NOT NULL,
    case_status text NOT NULL
        CHECK (case_status IN ('OPEN', 'CLOSED')),
    FOREIGN KEY (tenant_id, identity_id)
        REFERENCES customer_registry(tenant_id, identity_id)
        ON DELETE RESTRICT
);

INSERT INTO support_cases VALUES
    ('K001','A','P20','OPEN'),
    ('K002','A','P30','OPEN'),
    ('K003','A','P40','CLOSED'),
    ('K004','A','P10','CLOSED');
~~~

The fixture has **5 identities**, **6 alias assignments**, **8 orders**, **4 payments**, and **4 support cases**. The 8 orders total **3,600,000 VND**. This baseline dataset has **zero duplicate keys** at each proper grain; we will assess *what would be impacted* if changes are requested.

In production systems, many more dependents exist such as invoices, shipments, consents, subscriptions, and ledgers. Locate all those tables/streams rather than relying solely on the sample set.

### 4.2. Checking Integrity Before Changes

~~~sql
SELECT COUNT(*) AS orders_before,
       SUM(amount_vnd) AS total_amount_before
FROM order_facts;

SELECT o.order_id
FROM order_facts o
LEFT JOIN customer_registry c
  ON c.tenant_id = o.tenant_id
 AND c.identity_id = o.subject_identity_id
WHERE c.identity_id IS NULL;

SELECT p.payment_id
FROM payments p
LEFT JOIN order_facts o ON o.order_id = p.order_id
WHERE o.order_id IS NULL;

SELECT s.case_id
FROM support_cases s
LEFT JOIN customer_registry c
  ON c.tenant_id = s.tenant_id
 AND c.identity_id = s.identity_id
WHERE c.identity_id IS NULL;
~~~

The three anti-join queries return **0 rows** because FKs are properly defined and the fixture is clean. Still, that only checks **current key existence**; it does not yet verify source aliases by `occurred_at` or payment amounts against documents.

**Never use `INNER JOIN` to check whether orphans exist.** Rows lacking parents get dropped from output, potentially causing the system to report a 100% link rate over an accidentally narrowed subset.

## 5. Dry-Run Impact: Measuring Impact Before Acting

An assessment should use **the same snapshot** and **never modify real tables**. Three proposed changes in the example:

- **HARD_DELETE P30**: request to delete a customer that already has orders, payments, and a case.
- **MERGE_SOURCE P20 → P10**: merge evidence exists; we must know how many rows are impacted.
- **REKEY P40 C400 → C401**: change the alias of the same entity while keeping old fact links.

### 5.1. Counting Dependencies via Independent Counts

~~~sql
WITH targets(action, tenant_id, identity_id) AS (
    VALUES
        ('HARD_DELETE',  'A', 'P30'),
        ('MERGE_SOURCE', 'A', 'P20'),
        ('REKEY',        'A', 'P40')
)
SELECT
    t.action,
    t.identity_id,
    (
        SELECT COUNT(*)
        FROM customer_alias_history a
        WHERE a.tenant_id = t.tenant_id
          AND a.identity_id = t.identity_id
    ) AS alias_assignments,
    (
        SELECT COUNT(*)
        FROM order_facts o
        WHERE o.tenant_id = t.tenant_id
          AND o.subject_identity_id = t.identity_id
    ) AS affected_orders,
    (
        SELECT COUNT(*)
        FROM payments p
        JOIN order_facts o
          ON o.order_id = p.order_id
        WHERE o.tenant_id = t.tenant_id
          AND o.subject_identity_id = t.identity_id
    ) AS affected_payments,
    (
        SELECT COUNT(*)
        FROM support_cases s
        WHERE s.tenant_id = t.tenant_id
          AND s.identity_id = t.identity_id
    ) AS affected_cases,
    (
        SELECT COUNT(*)
        FROM support_cases s
        WHERE s.tenant_id = t.tenant_id
          AND s.identity_id = t.identity_id
          AND s.case_status = 'OPEN'
    ) AS open_cases,
    (
        SELECT COALESCE(SUM(o.amount_vnd), 0)
        FROM order_facts o
        WHERE o.tenant_id = t.tenant_id
          AND o.subject_identity_id = t.identity_id
    ) AS affected_order_amount_vnd
FROM targets t
ORDER BY t.action;
~~~

Results:

| Proposal | Aliases | Orders | Payments | Cases | OPEN Cases | Order Amount Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HARD_DELETE P30 | 1 | **1** | **1** | **1** | **1** | **400,000 VND** |
| MERGE_SOURCE P20 | 1 | **2** | **2** | **1** | **1** | **500,000 VND** |
| REKEY P40 | 2 | **2** | **1** | **1** | **0** | **1,100,000 VND** |

This is the **impact scope to check**, not the number of rows to delete or edit. For instance, P30 has one order and one payment tied to that order; if cascading deletes apply, **payments are an indirect dependency**. Never run a single JOIN across orders × cases × aliases to count rows, because the JOIN multiplies combinations.

### 5.2. Measure Across Multiple Dimensions

Before approval, save a report with at least these metrics:

| Metric | Meaning |
| --- | --- |
| `direct_child_rows` | Rows holding a direct FK to the identity. |
| `indirect_descendant_rows` | Rows linked via orders/subscriptions/bridges to the identity. |
| `open_obligations` | Open cases, unreconciled payments, active contracts. |
| `affected_amount_vnd` | Fact monetary total in scope; **not an amount authorized for deletion**. |
| `alias_history_rows` | Old/new codes needing continued historical lookup. |
| `unresolved_references` | Unverified keys or missing parents in snapshot. |
| `expected_cardinality_violations` | Duplicate composite keys, 1:N JOINs outside contract. |
| `downstream_consumers` | Products/streams needing notification or backfill. |
| `change_evidence_status` | Whether change evidence has been approved. |
| `as_of / snapshot / rule_version` | Enables reproducing dry-run results. |

Some impacts cannot be measured in row counts: changes to access permissions/data processing consents, contract states, retention obligations, audits, and whether past reports must remain immutable. Legal obligations and personal-data erasure requests must follow organizational policy and relevant authorities—never infer them from technical rules alone.

## 6. Deletion: Protecting History and Open Obligations

### 6.1. Why Can `DELETE FROM customer` Be Blocked?

In the fixture, `P30` has direct references from aliases, orders, and cases. PostgreSQL FK `ON DELETE RESTRICT` **rejects** deleting a parent while dependent rows remain.

~~~sql
-- DO NOT run the command below in this lesson; if executed,
-- FK RESTRICT will reject it while dependent data remains.
--
-- DELETE FROM customer_registry
-- WHERE tenant_id = 'A' AND identity_id = 'P30';
~~~

This is a **protective guardrail**, not an error to disable. Replacing `RESTRICT` with `CASCADE` just to "make deletion succeed" can cause:

- Order O004 to be deleted if the customer→order FK is configured to cascade.
- Payment T003 to be affected next if the order→payment FK also cascades.
- Case K002 and alias C300 to be lost along with history, depending on constraints.
- Total revenue or invoice counts in historical reports to drop erroneously.

**In the code used here, all FKs are `RESTRICT`, so zero real cascades are executed.** The loss chain above is a hypothetical scenario if a designer carelessly changes cascade policies.

### 6.2. Soft Delete Does Not Mean Permitting All New Transactions

When a customer stops being active, many systems set **`lifecycle_status='RETIRED'`** instead of hard deleting:

- Preserves `identity_id` and reference keys for old transactions.
- Prevents creating new orders via business rules if the customer is no longer eligible.
- Avoids `INNER JOIN`s dropping the parent from historical data just because a default filter specifies `status='ACTIVE'`.
- Handles anonymization/erasure of personal data separately if required; soft delete alone does not satisfy all data-protection requirements.

Before retiring P30 in the example, **open case K002** must be resolved or given an approved exception/handoff workflow. A simple policy check:

~~~sql
SELECT
    c.tenant_id,
    c.identity_id,
    COUNT(s.case_id) FILTER (
        WHERE s.case_status = 'OPEN'
    ) AS open_cases,
    CASE
        WHEN COUNT(s.case_id) FILTER (
            WHERE s.case_status = 'OPEN'
        ) > 0
            THEN 'BLOCK_RETIRE_PENDING_OBLIGATIONS'
        ELSE 'REVIEW_OTHER_OBLIGATIONS'
    END AS retirement_precheck
FROM customer_registry c
LEFT JOIN support_cases s
  ON s.tenant_id = c.tenant_id
 AND s.identity_id = c.identity_id
WHERE c.tenant_id = 'A' AND c.identity_id = 'P30'
GROUP BY c.tenant_id, c.identity_id;
~~~

Result: P30 has **1 OPEN case**, so precheck returns `BLOCK_RETIRE_PENDING_OBLIGATIONS`. Even if cases are closed, the final decision must still check contracts, payments, retention, and owner approval before retiring; this query alone **is insufficient to authorize deletion**.

### 6.3. When Physical Deletion Is Legally Required

For authoritative deletion requests, the technical process must:

1. Classify data that **must be deleted**, data that must be **retained with justification**, and data requiring **anonymization** per applicable policy.
2. List direct/indirect dependencies, cache impacts, replicas, backups, and downstream feeds.
3. Choose **tombstones, pseudonymization, selective cascades**, or physical deletion per data category.
4. Ensure zero dangling FKs remain and prevent old event replays from recreating deleted data against policy.
5. Record execution evidence, approval authority, timestamp, version, and post-change verification.

Data quality lessons do not establish a single legal rule for all deletions. **Never delete financial transactions just to make orphan references disappear** without explicit authority and policy.

## 7. Merging: Preserving History and Consolidating Approved Views

### 7.1. Merging Identities Does Not Mean Mutating All Facts

Suppose the identity system verified that P20 and P10 are the same entity, authorizing merge **P20 → P10** effective **12:00 UTC on Dec 10, 2026**. Two views remain valid:

- **Historical view (as-was):** orders O002/O003 still list original subject P20 as emitted by the source; reports at checkpoints prior to approval are not rewritten.
- **Current consolidated view (as-is consolidated):** after approval time, original P20 orders can be rolled up under P10 via a **versioned merge decision table**, without altering raw orders.

Doing this keeps **P20 in the registry** so historical FKs do not break. You may transition P20's lifecycle to MERGED after controls complete, yet never delete P20 or its related aliases.

### 7.2. Recording Evidenced Merge Decisions

~~~sql
CREATE TEMP TABLE identity_merge_decisions (
    decision_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    source_identity_id text NOT NULL,
    target_identity_id text NOT NULL,
    approved_at timestamptz NOT NULL,
    approved boolean NOT NULL,
    evidence_ref text NOT NULL,
    CHECK (source_identity_id <> target_identity_id),
    UNIQUE (tenant_id, source_identity_id),
    FOREIGN KEY (tenant_id, source_identity_id)
        REFERENCES customer_registry(tenant_id, identity_id),
    FOREIGN KEY (tenant_id, target_identity_id)
        REFERENCES customer_registry(tenant_id, identity_id)
);

INSERT INTO identity_merge_decisions VALUES
    ('MERGE-2026-001', 'A', 'P20', 'P10',
     '2026-12-10 12:00:00+00', TRUE, 'identity-review-001');
~~~

A merge row with `approved=true` in this lesson **assumes approved evidence exists**. Real systems must link trusted verification records, effective dates, owners, and reversal/unmerge rules. Never merge solely on matching name, email, or address.

This table handles **single-hop merges** in the fixture. For chained merges like P20→P10 then P10→P05, resolve **canonical ID chains**, detect **cycles**, prevent cross-tenant merges, and ensure each source has one valid target per version. `UNIQUE(tenant_id, source_identity_id)` and `CHECK(source<>target)` **are not enough to prevent cycles or temporal contradictions**.

### 7.3. Reproducing Reports Before and After Merge

~~~sql
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-10 11:00:00+00'),
        (TIMESTAMPTZ '2026-12-10 13:00:00+00')
),
resolved AS (
    SELECT
        p.as_of,
        o.order_id,
        o.tenant_id,
        o.subject_identity_id AS original_identity_id,
        COALESCE(m.target_identity_id, o.subject_identity_id)
            AS reporting_identity_id,
        o.amount_vnd
    FROM checkpoints p
    CROSS JOIN order_facts o
    LEFT JOIN identity_merge_decisions m
      ON m.tenant_id = o.tenant_id
     AND m.source_identity_id = o.subject_identity_id
     AND m.approved
     AND m.approved_at <= p.as_of
    WHERE o.occurred_at <= p.as_of
)
SELECT
    as_of,
    tenant_id,
    reporting_identity_id,
    COUNT(*) AS orders,
    SUM(amount_vnd) AS amount_vnd
FROM resolved
GROUP BY as_of, tenant_id, reporting_identity_id
ORDER BY as_of, tenant_id, reporting_identity_id;
~~~

For tenant A:

| As-Of Snapshot UTC | Reporting Group Identity | Orders | Total Amount |
| --- | --- | ---: | ---: |
| 11:00 | P10 | 2 | 900,000 VND |
| 11:00 | P20 | 2 | 500,000 VND |
| 13:00 | **P10** | **4** | **1,400,000 VND** |
| 13:00 | P20 | 0 | 0 (no longer a separate group) |

At 13:00, the SELECT query will **not emit a P20 row with 0 orders**; the 0 row in the table above merely illustrates that P20 rolled up into P10. **P30, P40, and tenant B/P50** keep their groupings unchanged. Batch totals at both checkpoints remain **8 orders, 3,600,000 VND**.

**Conservation metrics:**

\[
\text{order\_count}_{\text{before}} = \text{order\_count}_{\text{after}} = 8
\]

\[
\sum\text{amount}_{\text{before}} =
\sum\text{amount}_{\text{after}} = 3,600,000\ \text{VND}.
\]

If post-merge orders rise to 9 or monetary totals increase, look for **JOIN fanout** or double counting. If totals drop, check for dropped orders, mis-filtered identities, or missing aliases.

### 7.4. Merge Risks to Check

- **False positive merge:** two distinct entities merged; can corrupt invoices, access rights, or personal data.
- **Merge fanout:** multiple merge decisions concurrently effective for one source match a fact to multiple targets.
- **Merge cycle:** P10→P20 and P20→P10, leaving no deterministic canonical root.
- **Cross-tenant merge:** source/target in different tenants when queries omit tenant.
- **Conflicting attributes:** two profiles differ on legal details, status, consent, or currency; never arbitrarily pick via `MAX()`.
- **Open obligations:** P20's case K001 is OPEN; post-merge UIs must display and route the case to the right owner without losing it.
- **Late events:** events originating under P20 arriving post-merge must still resolve per rules while retaining original IDs.
- **Rollback:** if a merge decision is revoked, the prior view must be reproducible from raw data.

Never overwrite `subject_identity_id` in raw facts to P10 just to simplify a GROUP BY query. If a system requires rewiring physical FKs, perform a **transactional migration with bidirectional mapping, audit logs, and count reconciliation** per policy.

## 8. Rekeying: Checking Aliases by Effective Time

A rekey may change only a **business code**, leaving `identity_id` and stable FKs untouched. In the fixture:

- `C400` was effective until **before Dec 10 00:00 UTC**.
- `C401` began **Dec 10 00:00 UTC**.
- Both point to `P40`, yet they are not freely interchangeable at every timestamp.

### 8.1. Verifying All Facts Before Transitioning

~~~sql
WITH referenced AS (
    SELECT
        o.order_id,
        o.tenant_id,
        o.original_external_key,
        o.subject_identity_id,
        o.occurred_at,
        COUNT(a.assignment_id) AS active_aliases,
        COUNT(a.assignment_id) FILTER (
            WHERE a.identity_id = o.subject_identity_id
        ) AS identity_matching_aliases
    FROM order_facts o
    LEFT JOIN customer_alias_history a
      ON a.tenant_id = o.tenant_id
     AND a.external_key = o.original_external_key
     AND o.occurred_at >= a.valid_from
     AND (a.valid_to IS NULL OR o.occurred_at < a.valid_to)
    GROUP BY
        o.order_id, o.tenant_id, o.original_external_key,
        o.subject_identity_id, o.occurred_at
)
SELECT
    order_id,
    original_external_key,
    subject_identity_id,
    active_aliases,
    identity_matching_aliases,
    CASE
        WHEN active_aliases = 0 THEN 'NO_ACTIVE_ALIAS'
        WHEN active_aliases > 1 THEN 'AMBIGUOUS_ALIAS'
        WHEN identity_matching_aliases <> 1
            THEN 'IDENTITY_MISMATCH'
        ELSE 'VALID_TEMPORAL_REFERENCE'
    END AS temporal_reference_status
FROM referenced
ORDER BY order_id;
~~~

All eight orders return `VALID_TEMPORAL_REFERENCE`. Specifically:

| Order | Original Key | Event Time UTC | Identity | Outcome |
| --- | --- | --- | --- | --- |
| O005 | C400 | Dec 09 23:00 | P40 | Valid since before Dec 10 00:00. |
| O006 | C401 | Dec 10 01:00 | P40 | Valid since after Dec 10 00:00. |

A record carrying `C400` with `occurred_at=2026-12-10 03:00+00` must be classified as **NO_ACTIVE_ALIAS** under the sample contract, unless the producer has an approved compatibility/retroactive-effectiveness mechanism. Never rewrite it to C401 and treat that as accurate raw data.

### 8.2. Checking Non-Overlapping Assignments

~~~sql
SELECT
    a.tenant_id,
    a.external_key,
    a.assignment_id AS first_assignment,
    b.assignment_id AS second_assignment
FROM customer_alias_history a
JOIN customer_alias_history b
  ON a.assignment_id < b.assignment_id
 AND a.tenant_id = b.tenant_id
 AND a.external_key = b.external_key
 AND a.valid_from <
        COALESCE(b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from <
        COALESCE(a.valid_to, 'infinity'::timestamptz);
~~~

Sample result: **0 overlapping pairs**. Note that this check only prevents **the same business key from being concurrently assigned multiple times within a tenant**. If the business also requires one identity to hold only one primary alias at a time, add a rule on `(tenant, identity, alias_type, effective_interval)`; never infer that from non-overlapping alias pairs alone.

### 8.3. Rekeying Options and Trade-Offs

| Handling Approach | When Suitable | Primary Risks |
| --- | --- | --- |
| **Effective-dated alias bridge** | Business keys can change while facts must preserve source history | Requires managing intervals, versions, late events, and a trusted registry. |
| **`ON UPDATE CASCADE`** | Controlled technical-key fixes inside one DB where children should update synchronously | Can rewrite original codes on historical documents, losing historical meaning. |
| **Dual-key/dual-read transition** | Multiple services need time to migrate codes | Duplicate records or mis-merges if old/new codes are treated as two entities. |
| **Idempotent backfill** | Downstream tables stored old codes and need a stable ID column | Must verify row counts, right snapshot/owner, and overwrite protection. |

**Changing a key does not mean changing the identity's `PRIMARY KEY`.** When a product uses a stable surrogate ID for all FKs, typically only the alias registry and consumer mappings update; when FKs bind directly to business keys, migration becomes complex and requires transactional consistency.

## 9. Quality Assessment Across DATA_QUALITY Dimensions

### 9.1. Rules to Run Before and After Every Change

| Quality Dimension | Pre-Change Check | Post-Change Check |
| --- | --- | --- |
| **Completeness** | Are orders, payments, cases, and aliases complete per manifest? | Were any facts, sources, or partitions dropped outside change scope? |
| **Validity** | Are IDs, tenants, effective times, and lifecycle statuses valid? | Zero blank IDs, inverted intervals, or malformed sources/targets. |
| **Accuracy** | Is delete/merge/rekey evidence authoritative? | Does identity resolution match documents, registry, and approved decisions? |
| **Consistency** | Are systems at compatible snapshots/CDC offsets? | Do reports, APIs, caches, and child tables share the same canonical rules? |
| **Uniqueness** | Are parents/aliases unique per scope and time? | Did merge/rekey introduce duplicates, cycles, or JOIN fanouts? |
| **Timeliness** | Before which consumer deadline must the change complete? | Were backfill, replay, and publish on time, with late-arrival history kept? |

If a parent snapshot is not finalized yet while children have loaded, reference errors may be **PENDING_REFERENCE**. Never conclude permanent orphans without sufficient evidence; conversely, **never let PENDING persist indefinitely** past SLA.

### 9.2. Before–After Reconciliation Invariants

For view-only merges:

\[
\Delta_{\mathrm{orders}}=0,\quad
\Delta_{\mathrm{amount}}=0,\quad
\Delta_{\mathrm{orphan}}=0,\quad
\Delta_{\mathrm{fanout}}=0.
\]

For approved hard deletes intentionally removing data, you cannot enforce `delta=0` on every table. The contract must then specify **expected deltas** per table and event; compare outcomes against the **approved delta**, never blindly against 0. For instance, deleting a profile does not authorize deleting a settled payment.

### 9.3. SQL Checking Identity Resolution Invariants

~~~sql
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-10 11:00:00+00'),
        (TIMESTAMPTZ '2026-12-10 13:00:00+00')
),
resolution AS (
    SELECT
        p.as_of,
        o.order_id,
        o.amount_vnd,
        COALESCE(m.target_identity_id, o.subject_identity_id)
            AS reporting_identity_id
    FROM checkpoints p
    CROSS JOIN order_facts o
    LEFT JOIN identity_merge_decisions m
      ON m.tenant_id = o.tenant_id
     AND m.source_identity_id = o.subject_identity_id
     AND m.approved
     AND m.approved_at <= p.as_of
    WHERE o.occurred_at <= p.as_of
)
SELECT
    as_of,
    COUNT(*) AS report_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    COUNT(*) - COUNT(DISTINCT order_id) AS fanout_excess_rows,
    SUM(amount_vnd) AS total_amount_vnd
FROM resolution
GROUP BY as_of
ORDER BY as_of;
~~~

Results at both **11:00** and **13:00** are **8 report rows**, **8 distinct orders**, **0 fanout**, and **3,600,000 VND**. If two merge decisions are concurrently effective for one source, `LEFT JOIN` increases row counts and this check must **BLOCK** before publication.

Important: checking via `COUNT(DISTINCT order_id)` **is only for detecting fanout**; never use `SELECT DISTINCT` to "fix" multiplied data. The root cause lies in the mapping/relationship and must be resolved with evidence.

## 10. Quality Gates for Data Changes

A **change gate** differs from post-ETL table checks. It evaluates **proposed change + evidence + impact + rollback readiness**.

| Proposal | Prerequisites | Illustrative Decision |
| --- | --- | --- |
| Hard delete P30 while orders/payments/cases remain | Valid deletion policy and full dependency handling required | **BLOCK** in fixture. |
| Retire P30 while case remains OPEN | Open obligations must be handled or granted approved exception | **BLOCK** until a plan exists. |
| Merge P20 → P10 with approved evidence, 1:1 mapping, raw preserved | Must conserve order counts/amounts, handle OPEN case, migrate consumers | **PASS for plan** if all gates pass; does not mean change has executed. |
| Rekey P40 C400 → C401 with non-overlapping aliases | Must verify intervals, downstream compatibility, replay, and owner | **HOLD** if consumers are not ready; can PASS afterward. |
| Change missing snapshot, authority, or impact report | Consequences cannot be verified | **HOLD**; if overdue, open incident/block per policy. |

Persist **all findings** rather than only one status. A request can simultaneously lack a snapshot (**UNKNOWN**), violate an FK (**BLOCK**), and near an SLA breach (**WARN**). Whenever a hard failure exists, the gate must **BLOCK** rather than letting UNKNOWN mask the violation.

### 10.1. Distinguishing Three Types of PASS

- **PASS_PREFLIGHT:** evaluation prerequisites and plan are approved; **data not yet modified**.
- **PASS_EXECUTION:** transaction/migration finished with execution evidence.
- **PASS_POSTCHECK:** all post-change invariants, lineage, reference coverage, and consumer checks pass.

Only **PASS_POSTCHECK** may signal publication of a new snapshot when consumers require end-to-end control. Never treat "SQL returned 0" or "job succeeded" as sufficient to release data.

## 11. Java 17+: Pre-Change Impact Evaluator

Below is a **Java 17+** example using the standard library to evaluate counts produced by SQL profiling. It illustrates blocking hard deletes with dependencies and handling insufficient evidence; it **does not** run mutating SQL.

~~~java
import java.util.ArrayList;
import java.util.List;

public class EntityChangeImpactGate {
    enum Action { HARD_DELETE, RETIRE, MERGE, REKEY }
    enum Gate { PASS, HOLD, BLOCK }

    record Impact(
        Action action,
        String tenant,
        String identity,
        long affectedOrders,
        long affectedPayments,
        long openCases,
        long aliasAssignments,
        boolean snapshotVerified,
        boolean approvalVerified,
        boolean mappingValidated,
        boolean consumersReady
    ) {}

    record Decision(Gate gate, List<String> findings) {}

    static Decision evaluate(Impact x) {
        if (x == null || x.action() == null
                || x.tenant() == null || x.identity() == null
                || x.tenant().isBlank() || x.identity().isBlank()) {
            return new Decision(
                Gate.HOLD, List.of("CHANGE_CONTEXT_INCOMPLETE"));
        }

        if (x.affectedOrders() < 0 || x.affectedPayments() < 0
                || x.openCases() < 0 || x.aliasAssignments() < 0) {
            return new Decision(
                Gate.HOLD, List.of("INVALID_IMPACT_EVIDENCE"));
        }

        List<String> findings = new ArrayList<>();
        boolean block = false;
        boolean hold = false;

        if (!x.snapshotVerified()) {
            findings.add("SNAPSHOT_UNVERIFIED");
            hold = true;
        }
        if (!x.approvalVerified()) {
            findings.add("APPROVAL_MISSING");
            hold = true;
        }

        switch (x.action()) {
            case HARD_DELETE -> {
                if (x.affectedOrders() > 0
                        || x.affectedPayments() > 0
                        || x.openCases() > 0
                        || x.aliasAssignments() > 0) {
                    findings.add("DEPENDENT_HISTORY_MUST_BE_HANDLED");
                    block = true;
                }
            }
            case RETIRE -> {
                if (x.openCases() > 0) {
                    findings.add("OPEN_OBLIGATIONS");
                    block = true;
                }
            }
            case MERGE, REKEY -> {
                if (!x.mappingValidated()) {
                    findings.add("MAPPING_NOT_VERIFIED");
                    hold = true;
                }
                if (!x.consumersReady()) {
                    findings.add("CONSUMER_MIGRATION_PENDING");
                    hold = true;
                }
            }
        }

        if (findings.isEmpty()) findings.add("PREFLIGHT_CONDITIONS_MET");
        Gate gate = block ? Gate.BLOCK : hold ? Gate.HOLD : Gate.PASS;
        return new Decision(gate, List.copyOf(findings));
    }

    public static void main(String[] args) {
        Impact deleteP30 = new Impact(
            Action.HARD_DELETE, "A", "P30",
            1, 1, 1, 1,
            true, true, false, true
        );
        Impact mergeP20 = new Impact(
            Action.MERGE, "A", "P20",
            2, 2, 1, 1,
            true, true, true, true
        );
        Impact rekeyP40 = new Impact(
            Action.REKEY, "A", "P40",
            2, 1, 0, 2,
            true, true, true, false
        );

        System.out.println(evaluate(deleteP30).gate()); // BLOCK
        System.out.println(evaluate(mergeP20).gate());  // PASS
        System.out.println(evaluate(rekeyP40).gate());  // HOLD
    }
}
~~~

**Intentional limitations:** Java consumes counts and flags computed during dry-run. `snapshotVerified=true`, `mappingValidated=true`, or `consumersReady=true` **must never be set arbitrarily**; they must derive from actual checks carrying `run_id`, `evidence_ref`, version, and owner. `PASS` here is **only `PASS_PREFLIGHT`** for the plan, never bypassing migration tests and postchecks.

For merges involving OPEN cases, the product must confirm **the case remains linked to the right identity and workflow owner**. The sample Java code does not verify this automatically; `consumersReady` should be true only once UI/support workflows are verified updated or approved.

## 12. Deploying Changes Safely with Transactions and Rollbacks

A production rollout typically progresses through these stages:

~~~mermaid
flowchart TD
    A["Change request + approval evidence"] --> B["Lock scope / snapshot / consumer contract"]
    B --> C["Dry-run: graph + counts + amounts + FKs"]
    C --> D{"Preflight gate"}
    D -->|BLOCK / HOLD| E["Investigate / gather evidence"]
    D -->|PASS| F["Versioned migration + transaction"]
    F --> G["Postcheck: orphans / fanout / lineage / sums"]
    G --> H{"Postcheck gate"}
    H -->|PASS| P["Publish snapshot / notify consumers"]
    H -->|FAIL| Q["Rollback or compensating action"]
    Q --> R["Reconcile + idempotent replay"]
    E --> C
    R --> G
~~~

### 12.1. When Transactions Help

Within a single database, related updates can be wrapped in a transaction to avoid intermediate states. Pseudo-flow example:

~~~sql
-- Illustrative WORKFLOW, does not execute mutations on fixture:
--
-- BEGIN;
-- SET CONSTRAINTS ALL DEFERRED; -- applies only to DEFERRABLE constraints
-- 1. Verify locks/snapshot and approved decision.
-- 2. Write versioned merge/rekey event and audit trail.
-- 3. Update required projections, DO NOT mutate raw history.
-- 4. Verify FKs, cardinality, row counts, and monetary totals.
-- COMMIT; -- only if all in-transaction gates pass
--
-- ROLLBACK; -- if any check fails
~~~

`SET CONSTRAINTS ALL DEFERRED` **does not make all FKs deferred**: only constraints declared `DEFERRABLE` can be deferred. Even when a transaction commits cleanly, external systems (caches, Kafka, CRM) **are not automatically atomic with that transaction**.

For cross-service changes, design **outbox/event idempotency**, versioning, retries, acknowledgments, reconciliation, and compensating actions (sagas) where appropriate; never assume one PostgreSQL transaction coordinates every consumer.

### 12.2. Rollback Differs from Undoing a Business Decision

If merge P20→P10 has already been published to multiple consumers, deleting one mapping row does not guarantee all systems revert cleanly. You need:

- A **reversal event** or revoked decision version with audit trails.
- Recomputing affected materialized views and reports.
- Ensuring original facts/aliases remain intact for restoration.
- Checking access rights, case statuses, caches, and downstream exports.
- Preserving before/after outcomes without overwriting previously published evidence.

For legally mandated data deletions, **never** assume a rollback may restore deleted data. Retention/deletion/recovery policies must be evaluated independently.

### 12.3. Idempotent Replay

After fixing registries or resolving late-arriving parents, reprocess by **`event_id` + source version** or an approved idempotency key. During replay:

- One event must never create two orders.
- Never let an old event overwrite newer alias/merge decisions.
- Use `occurred_at` and source version to pick the right mapping.
- If a source key was reused, never apply current mappings to past transactions.
- If identity evidence is insufficient, record `UNKNOWN/PENDING` rather than arbitrarily picking a parent.
- Reconcile counts, sums, orphans, and fanouts before and after.

## 13. Post-Change Quality Monitoring

A change rollout needs monitoring **before, during, and after** its effective timestamp:

| Metric | Grain / Calculation | Why It Matters |
| --- | --- | --- |
| `affected_entity_count` | Entities modified per `change_id` | Bounds blast radius. |
| `direct_fk_rows` | Per child table and source/tenant | Counts direct links. |
| `indirect_reference_rows` | Grandchild tables like payments/invoices | Catches cascading effects. |
| `open_obligations` | Open cases/contracts per entity | Prevents uncontrolled deletes/retirements. |
| `orphan_after_change` | Children lacking valid parents in scope | Measures referential integrity. |
| `ambiguous_parent_rows` | Children with multiple effective parents/mappings | Detects merge/rekey fanout. |
| `merge_cycle_count` | Cycles in the merge graph | Ensures deterministic canonical IDs. |
| `alias_overlap_pairs` | Overlapping interval pairs per namespace/key | Blocks codes assigned concurrently to multiple identities. |
| `fact_count_delta` | Count after − count before at grain | Detects dropped/multiplied facts outside contract. |
| `amount_delta_vnd` | Sum after − before by snapshot | Reconciles amounts; never mix currencies. |
| `unresolved_identity_count` | Facts unresolved due to missing evidence | Tracks HOLDs and backfills. |
| `consumer_migration_lag` | Time until consumers adopt the new version | Manages change SLAs. |
| `late_or_replayed_events` | Late/replayed events post-change | Catches broken historical mappings. |
| `change_gate_status` | PASS/HOLD/BLOCK per change/run | Publication precondition. |

**Do not collapse all groups into one overall percentage if denominators/grains differ.** `orphan_after_change` counts children, `alias_overlap_pairs` counts assignment pairs, and `merge_cycle_count` counts cycles; you cannot add the three numbers and call them "bad rows." When customer-level rates are needed, use `COUNT(DISTINCT canonical_identity)` within verified scope and account for merges shifting the denominator.

### 13.1. Gate-Aware Alerts

An incident message should contain:

~~~text
DATA_QUALITY / ENTITY_CHANGE
change_id=MERGE-2026-001
action=MERGE
tenant=A
source_identity=P20
target_identity=P10
effective_at=2026-12-10T12:00:00Z
reference_snapshot=snap-customer-20261210-v1
preflight_order_count=8
postcheck_order_count=8
preflight_amount_vnd=3600000
postcheck_amount_vnd=3600000
fanout_excess_rows=0
unresolved_cases=0
result=PASS_POSTCHECK
~~~

This is an **illustrative expected message assuming postcheck passes**, not the output of a migration actually executed in this lesson. Personal IDs, names, addresses, or sensitive data must not become public time-series labels; detailed evidence stays in an access-controlled incident store.

If `fanout_excess_rows>0` or `amount_delta_vnd<>0` violates the merge contract, trigger incident/rollback per policy even if `customer_registry` and FKs remain technically intact.

## 14. Diagnosing Common Mistakes

| Mistake | Harm | Right Approach |
| --- | --- | --- |
| Changing FK to `ON DELETE CASCADE` for quick deletion | Unwanted loss of orders, payments, cases, and history | Dependency dry-run, tiered deletion policy, protect mandatory data. |
| Hard-deleting retired customers | Breaks historical FKs or wipes out documents | Separate business lifecycle from physical erasure requests. |
| Merging on matching names/emails | Merges wrong people, breaches privacy and accuracy | Use authoritative identity evidence, reversible and auditable. |
| `UPDATE`-ing all P20 facts to P10 | Loses provenance, cannot reproduce pre-merge reports | Preserve original identity and resolve via versioned bridge. |
| Joining non-unique merge mappings | Doubles orders/monetary totals | Verify cardinality, cycles, and fanout before publish. |
| Merging P20 and P10 while ignoring OPEN cases | Support workflows route to wrong owners or drop cases | Measure open obligations, verify consumer migration. |
| Rewriting C400 to C401 across all history | Loses original code on pre-rekey transactions | Store alias history and JOIN by event time. |
| Selecting aliases by `ingested_at` | Late old events get bound to wrong identities | Use evidenced effective/occurred time, versions/CDC. |
| Trusting database FKs alone | Misses inconsistencies across APIs, caches, warehouses, SCD2 | Reconcile snapshots, versions, CDC, and downstream. |
| Treating migration success as publish success | Consumers keep serving stale caches/mappings | Require postchecks and consumer acknowledgments. |
| Counting only accepted rows after replay | Undercounts quarantined or duplicated records | Reconcile full scope: source manifest, accepted, quarantined, retries. |

## 15. Hands-On Exercises

Run the SQL statements creating `customer_registry`, `customer_alias_history`, `order_facts`, `payments`, `support_cases`, and `identity_merge_decisions` in sequence:

1. **Action distinctions:** define hard delete, soft delete, merge, and rekey; state one distinct referential integrity consequence of each.
2. **Blast radius:** run the Section 5 query for P30, P20, and P40. Why must `affected_payments` be calculated through orders rather than looking only for direct FKs on customers?
3. **Preventing accidental cascades:** plan a hard delete of P30 without deleting source history. Why does FK `RESTRICT` block the operation? Identify the specific order/payment/case affected.
4. **Soft delete:** while case K002 is still OPEN, should P30 be retired immediately? State conditions and required owner approvals.
5. **Valid merge:** before 12:00, how many orders and total amount do P10 and P20 have? After merge time, how many orders and total amount does P10 have?
6. **Conservation:** verify 8 orders and 3,600,000 VND remain unchanged moving from as-was to as-is consolidated. If counts increase, what bug should you look for?
7. **Cycles:** propose a P10→P20 decision reversing P20→P10. Why is `CHECK(source<>target)` insufficient to prevent this error?
8. **Namespace:** if a request proposes merging tenant B's P50 into tenant A's P10, what evidence and policy are required? How must queries block cross-tenant merges?
9. **Rekeying:** compare `O005 C400` and `O006 C401`. Why do both point to P40 yet cannot be swapped interchangeably at every point in time?
10. **Late events:** suppose an order occurred Dec 09 under C400 yet was ingested Dec 11. Which timestamp determines the alias? Why?
11. **Out-of-effect record:** insert an order with `occurred_at=2026-12-10 03:00+00` and `original_external_key=C400`; what does the temporal reference check return?
12. **Java gate:** run the three cases for hard-deleting P30, merging P20, and rekeying P40; explain the difference between `PASS_PREFLIGHT` and `PASS_POSTCHECK`.
13. **Governance:** list mandatory metadata to revert a merge decision already pushed to consumers.
14. **Six-dimensional quality:** for each dimension, name one relevant check during an identity merge or rekey.
15. **Incident response:** suppose post-merge monetary total rises by 500,000 VND while order count stays 8. Describe how to find JOIN fanout, double counts, or erroneous amount edits.
16. **Partial publish:** a dashboard wants to report merged P10/P20 while the customer service has not adopted the new mapping yet. Should it publish? Propose gates and consumer warnings.
17. **Production readiness:** build a pre-execution checklist for multi-service changes: snapshot, owners, approvals, tests, rollback, outbox, CDC offsets, and postchecks.

### Quick-Check Answers

- The fixture has **5 identities**, **6 alias assignments**, **8 orders**, **4 payments**, **4 support cases**, and total order amount **3,600,000 VND**.
- Hard-deleting P30 impacts **1 alias, 1 order O004 (400,000 VND), 1 payment T003, and 1 OPEN case K002**; gate **BLOCK**.
- P20 has **2 orders** totaling **500,000 VND**, P10 has **2 orders** totaling **900,000 VND**. After approved merge, the P10 group has **4 orders / 1,400,000 VND**; raw orders are untouched.
- Rekeying P40 involves **2 historical aliases**, **2 orders O005/O006** totaling **1,100,000 VND**, **1 payment**, and **1 CLOSED case**; both orders still resolve to P40 at their respective timestamps.
- Consolidated reports at both checkpoints show **8 orders, 0 fanout, 3,600,000 VND**. A post-change check must preserve these invariants unless an **approved expected delta** exists.
- `ON DELETE RESTRICT` prevents deleting a parent with dependent FKs. `ON DELETE CASCADE` must never be enabled just to bypass FK errors.
- `C400` expired starting **Dec 10 00:00 UTC**; a Dec 10 03:00 event using C400 has no active alias under the sample contract. For late historical events, pick aliases by **trusted business time**, not ingest time.
- Java illustrates `HARD_DELETE P30 → BLOCK`, `MERGE P20 → PASS_PREFLIGHT` when all evidence is complete, and `REKEY P40 → HOLD` when consumers are unready. This is **not** proof that a migration has already executed.

## Key Takeaways

**Deleting, merging, and rekeying objects modify data relationships, not just a single column's value.** Before acting, confirm **grain, namespace, authoritative sources, effective history, direct/indirect dependencies, and invariants to conserve**. Measure blast radius with SQL, preserve **historical identities and aliases**, avoid un-evidenced cascades/merges/rekeys, distinguish **`PASS_PREFLIGHT` from `PASS_POSTCHECK`**, and publish only once referential integrity and DATA_QUALITY gates are verified.
