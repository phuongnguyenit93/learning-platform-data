# Assessing Bad-Write Scope and Protecting Unaffected Data

A new release miscalculating order prices, an `UPDATE` missing a tenant predicate, or a consumer reprocessing old events can overwrite data that was previously intact. In the first minutes of an incident, the danger lies not only in **how many records were written incorrectly** but also in **whether the write path is still active**, **how far the bad data has spread**, and **how to avoid damaging unaffected records during remediation**. A premature "fix everything" command can turn a localized fault into widespread data corruption.

This lesson belongs to the **Data Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It connects anomaly detection, severity classification, Incident Command organization, investigation and mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvements, and response drills. The focus is on the workflow for **measuring bad-write scope, establishing safe boundaries, preserving evidence, and executing controlled recovery**.

> **Principle:** Before fixing bad data, determine the **faulty write path, potentially touched sets, source of truth for recovery, and sets that must be protected from any modification**. "No errors seen yet" does not equal "verified clean"; "writer stopped" does not equal "data is right"; "code rolled back" does not undo already committed writes.

Technical examples, SQL, pseudocode, timestamps, and `SEV1–SEV4` labels in this lesson are **training illustrations**. Do not execute data-modification commands, restores, replays, or permission changes in production solely from these examples; follow your organization's approved authority, data contracts, security, backups, and runbooks.

## 1. Defining What Counts as a "Bad Write"

### 1.1. Bad Writes vs. Data Loss, Unavailability, and Stale Data

| Consequence Type | Symptom | Distinguishing Questions |
|---|---|---|
| **Bad write (incorrect write / corruption)** | Record exists, but value, relationship, tenant, state, or version is wrong | Which writes violate invariants? Where can the right value be verified? |
| **Data loss** | Data that should have been durably stored is gone or cannot be fully recovered | Was the write ACKed/committed? Are good copies, WAL, backups, or replay logs available? |
| **Unavailability** | Cannot read/write within the required deadline | Is the data intact while the access path is broken? |
| **Stale/delayed data** | Consumers do not see new changes on time | Is the source still right while replicas, caches, indexes, or pipelines lag? |

A single bad write can simultaneously **overwrite a valid version**, erase historical information, and continue propagating downstream. Therefore, assess multiple dimensions rather than forcing the incident into a single label.

### 1.2. Common Forms of Bad Writes

- **Wrong values:** amounts, units, prices, quantities, business states, or access permissions written incorrectly.
- **Wrong target/tenant:** a `WHERE` clause missing a tenant filter or mis-mapped ID alters another customer's records.
- **Overwriting with an older version:** late-arriving events revert recent state back to the past.
- **Duplicate writes:** retries/replays without idempotency create two charges, two invoices, or two records for one action.
- **Partial component writes:** the header updates while child lines or outbox events become inconsistent.
- **Wrong schema/unit:** a migration converts cents to currency units without proper scaling.
- **Bad writes to copies/projections:** the source remains right, while the search index or analytics store is wrong.
- **Wrong permissions or sensitive data:** an object owned by tenant B is assigned `tenant_id` A, constituting both corruption and a security incident.

Do not simply count `UPDATE` statements: one statement can alter many rows, one transaction spans multiple tables, one event fans out to multiple systems, and one row can be written incorrectly multiple times.

### 1.3. Business Invariants Are the Evaluation Standard

To identify bad records, you need **correctness rules confirmed by the business or data owner**. Examples:

- `order_total_cents` equals the line-item sum **after properly applying** taxes, fees, coupons, and rounding rules.
- A `payment_intent_id` has a final charge count matching the idempotency mechanism.
- Every record has a `tenant_id` matching the owning organization and permitted access rights.
- An entity transitions only along valid state paths, including compensating events.
- `source_version` or `event_sequence` obeys the ordering defined for that entity.
- Balances and ledger entries reconcile under the system's actual accounting model.

Do not assume an "unusual" value is wrong if the business permits exceptions. For instance, negative balances or refunds may be valid; checks must account for the version of business rules active at write time.

## 2. Modeling the Write Path to Find Impact Boundaries

### 2.1. From Command to Where Data Is Consumed

```mermaid
flowchart LR
    U["User / batch / API client"] --> G["Gateway / Command"]
    G --> W["Writer / Service"]
    W --> DB["Transaction DB - system of record"]
    DB --> OUT["Outbox / CDC"]
    OUT --> BUS["Queue / Stream"]
    BUS --> CON["Consumer / ETL"]
    CON --> IDX["Search / Warehouse"]
    DB --> REPL["Read replica / Cache"]
    IDX --> USE["Dashboard / downstream"]
    REPL --> USE
    W --> EXT["Partner systems"]
```

A bad write can reside at different layers:

1. **Pre-commit:** the command miscalculated, but the transaction has not committed; the source data cannot yet be called corrupted.
2. **Committed at source:** primary data was modified and may need repair by transaction ID and business rules.
3. **Outbox/event created:** the bad payload may sit in a stream, DLQ, retry queue, or unprocessed queue.
4. **Replicated/projected:** read replicas, caches, indexes, and reports may contain discrepancies.
5. **External side effects triggered:** emails sent, payments captured, partner files delivered; a database rollback will not reverse these actions.

Distinguish the **write path**, **data propagation path**, and **business side effects**. Fixing values in the primary while ignoring downstream stores and partners allows users to keep seeing wrong results.

### 2.2. Identifying Inspection Units

| Unit | Role in Scoping | Common Pitfalls |
|---|---|---|
| `entity_id`, `order_id`, `document_id` | Counts distinct business entities written incorrectly | An entity modified multiple times gets double-counted |
| `transaction_id` / commit identifier | Links committed writes and changed row sets | One transaction spans multiple rows/tables |
| `tenant_id` / customer ID | Checks organizational boundaries, permissions, and notifications | A tenant spans multiple regions; one customer has multiple tenants |
| `writer_version` / deploy ID / feature flag | Ties bad writes to a code version or configuration | Multiple writers run concurrently; old jobs stay active |
| `event_id` / partition / offset | Traces fan-out, replays, and duplicates | Offsets are not comparable across partitions |
| `commit_time` / LSN / SCN | Bounds durable changes | App clocks can skew; timestamps do not equal commit order |
| `region` / shard / partition | Scopes infrastructure and ownership | One tenant's data may span multiple shards |
| `request_id` / `trace_id` | Links initial request to writer and side effects | Retries spawn multiple requests for one intent |

**Necessary condition:** have a way to map incorrect business outcomes back to the writer, transaction, and consuming systems. Without that mapping, report an **estimated range, confidence level, and unobserved areas**, rather than publishing a single number with false precision.

## 3. Distinguishing Affected Sets from Data Requiring Protection

### 3.1. Four Operational Sets

| Set | Definition | Action |
|---|---|---|
| **Confirmed corrupted** | Evidence of invariant violation or discrepancy against good source on a defined ID set | Isolate, reconcile, prepare repair plan with approval |
| **Potentially affected** | Passed through the risky writer/version/partition/window but not yet checked record by record | Prevent spread, prioritize inspection; do not bulk-fix on assumption |
| **Verified unaffected** | Checked with sufficient confidence for the stated scope, version, and invariants | Protect from broad restores/replays; keep monitoring new writes |
| **Unknown** | Missing reliable audits, commit logs, mappings, or telemetry | Explicitly document uncertainty, assign owner and narrowing milestone |

The `verified unaffected` set must state **its inspection scope and conditions**. For example, "tenant B records were not touched by writer version v17 during 09:00–09:15, per complete commit audit" is a bounded, substantiated conclusion; it **does not** equal "tenant B is always safe across all systems."

### 3.2. Do Not Treat the Complement of Known Bad Records as Clean

Suppose there are 100,000 orders and 200 bad orders have been found. You cannot conclude the remaining 99,800 orders are "safe" if you only checked customer-reported orders. Examine:

- How large is the total set that **could have passed through the risky write path**?
- Do untouched orders have **exclusion evidence via transaction logs or routing**?
- Is coverage continuous across audits, CDC, replicas, shards, and timestamps?
- Could **another writer or batch job share the faulty logic** without being identified yet?
- Are there **secondary effects** from one bad record impacting other orders?

The proven-clean set is usually smaller than the "no errors observed yet" set. Use `verified unaffected` as a conditional assertion, never as the default bucket for every ID outside the corrupted list.

### 3.3. Holding Two Goals Simultaneously

**Narrowing the suspect scope quickly** minimizes unnecessary disruption; **protecting unaffected data** prevents accidental overwrites or wrong fixes. Achieve the second goal only by:

- Freezing **risky write streams** conditionally instead of deleting or locking the whole system unless necessary.
- Avoiding restoring the entire database when only a subset of IDs needs recovery and safe selective repair exists.
- Avoiding replaying an event range into healthy consumers without verifying idempotency and ordering.
- Never using data from a **corrupted copy as the "source of truth"** for clean records.
- Protecting snapshots, backups, and logs before backfills or remediation; never modifying evidence copies directly.

## 4. Determining Start Time, End Time, and the "Bad-Write Window"

### 4.1. Four Timestamps to Distinguish

- `fault_introduced_at`: when the risky configuration, code, or job was introduced.
- `first_bad_commit_at`: first verified bad commit.
- `last_bad_commit_at`: last verified bad commit.
- `containment_verified_at`: when evidence shows the faulty path no longer produces new writes.

Do not default to deployment time as the first bad commit: a feature flag might only be enabled for a tenant later, or a scheduled job might first run 30 minutes afterward. Do not assume rollback time is the last bad commit while in-flight requests, old workers, batches, or retries remain active.

### 4.2. Corroborating Milestones Across Sources

| Source | Useful for Determining | Limitations |
|---|---|---|
| Deploy logs, feature flag audits | Which version/config was active, which tenants were enabled | Does not prove records committed |
| Transaction / DB audit / CDC | Which transactions and IDs actually changed, commit order, before/after rows if logged | Retention, log permissions, schema, and coverage |
| Application traces | Endpoints, requests, writer version, tenant, correlation | May be sampled or lost on errors |
| Job scheduler / queue | Which batches ran, offsets/checkpoints, retries, queued work | Offsets across partitions lack a total order |
| Business reconciliation | Which invariants failed and which entities suffered consequences | Can surface late and take time |
| Backups / snapshots / WAL | Pre-fault good candidates and recovery paths | Backups might already contain bad writes or miss newer updates |

Rely on commit ordering or trustworthy transaction identities when application clocks skew. A log marker's timestamp does not prove the row committed at that exact moment; document assumptions and window error margins.

### 4.3. The Risk Window Is Often Wider Than the Confirmed Window

Example:

| Milestone | Assumed Time | Meaning |
|---|---|---|
| Enabled v17 for a cohort | 09:00 | Risk begins when the new writer version starts accepting writes |
| First bad transaction observed | 09:07 | Minimum evidence of impact |
| Invariant alert fired | 09:13 | Team begins investigation |
| Rollout halted | 09:15 | Insufficient to prove old workers stopped |
| Verified no more v17 commits | 09:21 | Verified containment milestone |

The **suspect window is 09:00–09:21**, whereas the **confirmed window** in logs starts at 09:07. Do not round this down to "the incident only lasted 6 minutes from 09:07 to 09:13." If in-flight requests or background jobs cannot be checked, mark the end bound as **uncertain** and keep monitoring.

## 5. Measuring Blast Radius Across Data Space and Write Paths

### 5.1. Measure All Six Dimensions

| Dimension | Breakdown | Questions |
|---|---|---|
| **Writer and version** | Service, deployment, feature flag, job name, config hash | Which writer has the bug? How many versions remain active? |
| **Time** | Commit intervals, batch runs, event offsets | From when to when, and could late-arriving data exist? |
| **Data** | Table, entity type, key range, object prefix, schema | Which records actually changed and which fields are wrong? |
| **Location/partition** | Shard, region, replica, partition, queue | Is any group unlogged or running a different version? |
| **Customer/business** | Tenant, customer, product line, workflow | How many organizations and journeys suffer consequences; what business deadlines apply? |
| **Downstream/side effects** | Indexes, caches, warehouses, notifications, ledgers, third parties | How far did bad copies spread, and are there irreversible effects? |

The scope of **affected users** can differ from **corrupted records**. One bad price record might calculate thousands of invoices; conversely, 10,000 bad records in an unused staging projection might affect zero users. Report both scopes separately.

### 5.2. Counting Unique Keys vs. Write Operations

Distinguish:

- `bad_write_operations`: count of suspected or confirmed bad write operations.
- `affected_entities_unique`: count of distinct entities written incorrectly within the window.
- `affected_fields`: which fields are wrong, not just which rows.
- `confirmed_business_outcomes`: transactions, notifications, or business results impacted.
- `potential_entities`: entity set the faulty writer **could** have touched.
- `downstream_exposures`: count of consumers or dependent paths that received bad copies.

Suppose 300 bad operations touched 120 distinct orders, where 20 orders were written twice and others had varying write counts. **Do not treat 300 as 300 customers or 300 distinct orders.** Deduplicate by the proper identifier and avoid summing distinct counts across shards or tenants if entities can migrate.

### 5.3. "Only One Tenant Affected" Can Still Be High Severity

A single tenant might have its pricing table miswritten for an entire day's transactions while all other tenants appear untouched. Severity must reflect consequence and reversibility, not just tenant count. If mis-assigned permissions or cross-tenant writes are suspected, coordinate with security/privacy and separate **misplaced data** from **evidence of external reads**.

### 5.4. Assigning Confidence Levels to Estimates

- **High:** commit audit has full coverage, source IDs exist, and invariants reconcile independently.
- **Medium:** writer/tenant/time lists exist, but logs are sampled or some dependent paths remain unverified.
- **Low:** relying only on reports, aggregate metrics, missing logs, or unknown executing jobs.

Never report "0 bad records" when verification sources are unreachable or only cover one region. Report "**not yet verified**" and choose containment suited to the potential consequence.

## 6. Establishing Boundaries to Protect Uncorrupted Data

### 6.1. Logical and Physical Boundaries

Illustrative protection layers:

- **By tenant:** block the faulty writer for tenants in the risk set; keep normal operations for tenants verified not to use the risky path, provided routing and isolation are trustworthy.
- **By entity/key:** pause writes only for endangered keys/object sets; avoid breaking transactional dependencies.
- **By table or schema:** use restricted write permissions or feature flags to isolate the faulty path; watch out for triggers, stored procedures, and other batch jobs.
- **By partition/shard:** separate writers/consumers or hold checkpoints by region, avoiding replays into clean partitions.
- **By writer version:** halt rollouts, disable feature flags, or revoke write permissions for the faulty code where permitted without removing rights from safe writers.
- **By outbound flow:** stop publishing bad records to search, reports, or partners; account for backlogs and update obligations.

A **good boundary** is one where you can **prove** the risky writer cannot cross it while healthy flows stay up. If isolation cannot be proven, pausing writes more broadly for a short period may be safer, provided an authorized owner evaluates the availability and business trade-offs.

### 6.2. Example: Locking the Danger Zone While Allowing Clean Writes

Suppose a bug runs only inside batch worker `price-recalc-v17` for tenants with feature flag `new_pricing=true`. A viable approach, if supported by infrastructure, could be:

1. Stop dispatching new work to worker v17 and confirm **no v17 sessions are still writing**, including in-flight and retries.
2. Disable the feature flag or route at-risk tenants back to the verified calculation path, **without re-enabling writes until invariants are verified**.
3. Keep healthy writer versions serving tenants **proven outside the risk set**.
4. Block bad price events from reaching downstream if distinguishable by version and event ID.
5. Quarantine orders or price records under investigation without deleting them from the source.
6. Monitor commit logs for new writes to confirm the faulty path does not reappear.

This is a **decision pattern**, not a ready-made command. If shared data lacks tenant isolation, "blocking tenant A only" may fail if events or source tables still affect tenant B.

### 6.3. Actions That Seem Safe but Can Cause Further Corruption

| Hasty Action | Risk to Clean Data | Required Control |
|---|---|---|
| Restore entire DB to a pre-incident snapshot | Overwrites valid writes from other tenants/keys after the snapshot | Isolated PITR/restore, selective merge, reconcile changed IDs |
| Replay all events since 00:00 | Duplicates or overwrites newer versions, corrupting clean partitions | Idempotency, ordering, scoping, and dry-run |
| Run `UPDATE` without locking down an ID list | Modifies clean rows or updates the wrong tenant | Exact identifiers, preconditions/versions, review, and backups |
| Rebuild all indexes from a corrupted source | Spreads bad copies to more consumers | Verify good source and clean sets before rebuilding |
| Use the data warehouse as default recovery source | Warehouse may be stale, transformed, or contain errors | Data contracts, lineage, and independent reconciliation |
| Clear DLQ/backlog to turn metrics "green" | Loses evidence and required work, masking corruption | Preserve messages/offsets, plan scoped replay |
| Revoke all write permissions system-wide | Destroys availability for clean operations and causes timeouts/queues | Weigh scoped containment, fallbacks, and approval authority |

### 6.4. Do Not Confuse "Untouched" with "Needs No Monitoring"

Verified-clean subsets remain at risk if **writers stay alive**, downstream consumers receive delayed bad records, or remediation uses a bad source. Monitor critical invariants and writer versions, keeping **re-escalation** ready if containment boundaries fail.

## 7. Preserving Evidence and Creating Reliable Recovery Points

### 7.1. What to Preserve Before Fixing

Capture and protect, within authority:

- Deployment, feature flag, job, and rollout timelines—who acted and when.
- Transaction IDs, commit markers, audits, WAL/CDC, event IDs, offsets, and watermarks.
- **Before/after** data where the system has valid evidentiary logs.
- Candidate snapshots/backups; timestamps, retention, and integrity checks.
- Lists of confirmed-bad entities, at-risk sets, and verified-clean sets.
- Lineage maps and consumers that received or hold bad events.
- Writer/permission configs and containment decisions.
- Reconciliation query results, methodology, and sampling limits.

Anything containing user data, financial values, or secrets must be stored in an **access-controlled repository**—never paste dumps into public incident chat channels.

### 7.2. A Pre-Fix Snapshot Does Not Prove Cleanliness

A snapshot taken at 09:20 when a faulty writer started at 09:00 may already contain corrupted data. It remains valuable to:

- Preserve current state for investigation and rolling back a failed repair attempt;
- Compare post-remediation to detect accidental changes to clean data;
- Retain evidence of records within the incident window;
- Restore state to just before the **repair operation** if the repair itself goes wrong.

To find the **right values**, inspect snapshots/states **prior to the first bad commit**, though early snapshots will lack subsequent valid writes. Thus, **selective recovery** and replaying valid writes are usually required instead of rolling back all of production.

### 7.3. Choosing the Right Source by Order of Trust

No single order fits every system. Generally evaluate:

1. **Business source of truth** confirmed by the business owner and untouched by the bug.
2. **Transaction/event logs** with appropriate commit semantics, ordering, and retention.
3. **Backups/PITR** proven restorable, with a timestamp before the fault.
4. **Independent copies** or verified reference sources without the same failure path.
5. **Partner data / receipts** when contracts permit and reconciliation is done.
6. **Projections/warehouses/caches** only after verifying transformations and freshness.

If sources conflict, document the **conflict and verification check**; never default to the record with the newest timestamp. The newest version may be the exact one overwritten by the faulty writer.

### 7.4. Controlling Overwrites via Versioning

Where supported, use **optimistic concurrency / version preconditions**, transaction boundaries, business locks, or equivalent mechanisms to avoid overwriting valid updates made after the repair candidate was generated. A repair candidate created at 10:00 becomes stale if the entity was validly updated at 10:05.

Never run repair tools assuming "ID exists is enough." Verify **the current version matches the version intended for repair** and define valid business conflict resolution.

## 8. Read-Only Queries to Measure Skew and Bound Scope

The queries below are **PostgreSQL illustrative templates**, not verified commands for any live system. Run only against appropriate snapshots/replicas or authorized read-only sources; restrict windows, tenants, load, and permissions. Avoid heavy scans on the primary while an incident is unstable.

### 8.1. Listing Keys Modified by the Risky Writer

Assuming an audit table **that is reliable and complete** for the target scope, with columns `entity_id, tenant_id, writer_version, committed_at, operation_id`:

```sql
WITH candidate_writes AS (
    SELECT
        entity_id,
        tenant_id,
        operation_id,
        committed_at
    FROM order_write_audit
    WHERE committed_at >= :suspect_start
      AND committed_at < :suspect_end
      AND writer_version = :suspect_writer_version
      AND tenant_id = :tenant_id
)
SELECT
    COUNT(*) AS write_operations,
    COUNT(DISTINCT operation_id) AS unique_operations,
    COUNT(DISTINCT entity_id) AS unique_entities,
    MIN(committed_at) AS first_observed_commit,
    MAX(committed_at) AS last_observed_commit
FROM candidate_writes;
```

The output is the **candidate affected set**, not the count of confirmed bad entities. A writer can perform both valid and invalid writes. If the audit is sampled or some writers lack version tags, these counts may be incomplete; do not call them a guaranteed upper bound.

### 8.2. Finding Records Violating an Invariant Within the Candidate Scope

Assuming `orders` has `subtotal_cents` and `line_items` holds per-line totals, with no fees/taxes/discounts inside subtotal. The window illustrates scoping:

```sql
WITH candidate_orders AS (
    SELECT DISTINCT entity_id AS order_id
    FROM order_write_audit
    WHERE committed_at >= :suspect_start
      AND committed_at < :suspect_end
      AND writer_version = :suspect_writer_version
      AND tenant_id = :tenant_id
),
line_totals AS (
    SELECT li.order_id,
           SUM(li.line_total_cents) AS computed_subtotal_cents
    FROM order_line_items AS li
    JOIN candidate_orders AS c ON c.order_id = li.order_id
    GROUP BY li.order_id
)
SELECT o.order_id,
       o.subtotal_cents,
       l.computed_subtotal_cents
FROM candidate_orders AS c
JOIN orders AS o ON o.order_id = c.order_id
LEFT JOIN line_totals AS l ON l.order_id = o.order_id
WHERE o.tenant_id = :tenant_id
  AND (
      l.order_id IS NULL
      OR o.subtotal_cents IS DISTINCT FROM l.computed_subtotal_cents
  )
ORDER BY o.order_id
LIMIT 100;
```

**Limitations:** Checks only one assumed invariant. If valid zero-amount items, temporarily empty orders, fees, discounts, or concurrent edits exist, business owners must adjust the check. `LIMIT 100` caps returned rows only; **it does not measure total bad entities**. Do not use this query to auto-update data.

### 8.3. Verifying Data Untouched by the Risky Writer

Assuming a predefined ID list provided by the data owner in `review_scope`; do not infer clean IDs from "no bugs reported":

```sql
SELECT
    s.entity_id,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM order_write_audit AS a
            WHERE a.entity_id = s.entity_id
              AND a.writer_version = :suspect_writer_version
              AND a.committed_at >= :suspect_start
              AND a.committed_at < :suspect_end
        ) THEN 'POTENTIALLY_AFFECTED'
        ELSE 'NO_MATCH_IN_AUDIT_WINDOW'
    END AS audit_classification
FROM review_scope AS s
WHERE s.tenant_id = :tenant_id
ORDER BY s.entity_id
LIMIT 100;
```

`NO_MATCH_IN_AUDIT_WINDOW` **does not equal `VERIFIED_UNAFFECTED`**. To earn a verified-clean label, prove the audit covers all writers, regions, times, entity mappings, and secondary effects, then validate the corresponding invariants. A bug can arise from another writer or a write outside the initial window.

### 8.4. Before/After Diffing to Catch Accidental Edits to Clean Data

After generating a repair candidate in an isolated environment, compare IDs, versions, and values against the pre-repair snapshot. Any change outside the **approved ID/field allowlist** is a stop-or-review trigger. Diffs must account for valid concurrent changes; do not flag every diff as a bug if the source kept serving valid writes.

A reconciliation table can record:

| Metric | Interpretation |
|---|---|
| Candidate entities | At-risk set per audit/routing |
| Confirmed corrupted | Verified invariant violations |
| Verified unaffected | Clean per stated checks and defined scope |
| Unknown | Set that cannot yet be determined |
| Planned repair entities | Exact approved list |
| Actually modified during repair | Must match planned scope or be explained |
| Changes outside allowlist | Must be investigated; do not report 0 without adequate observability |
| Downstream corrections applied | Verify per consumer/partition, not just publish success |

## 9. Protecting Clean Data During Recovery and Replay

### 9.1. Why Full Restores Are Often Dangerous for Localized Corruption

Suppose bug v17 miswrote 400 orders for tenant A during 09:00–09:20. Meanwhile, tenants B and C had 15,000 valid transactions. Restoring the entire DB to 08:59:

- Might revert the 400 bad orders, though subsequent valid edits to them could also be lost.
- Risks erasing the 15,000 valid transactions made after the snapshot.
- Downstream consumers may have already processed events from those valid transactions.
- Partner integrations may have triggered external side effects irreversible via restore.

Hence, **snapshots/PITR are best suited for building a reference candidate**; bringing data back to production requires designing a **selective repair/merge** with exact preconditions. If damage is pervasive and the data contract permits global recovery, a full restore plan may be justified, provided RPO, lost valid writes, external side effects, and approvals are weighed.

### 9.2. Safe Repair Workflow by Gates

| Gate | Criteria to Prove | Stakeholders |
|---|---|---|
| **G0 — Containment** | No risky writer producing new bad writes; retries/batches controlled | Technical Lead / service owner |
| **G1 — Evidence preservation** | Snapshots, commit logs, candidate lists, and check criteria safely stored | Data owner / DBA |
| **G2 — Source validation** | Good source values or reconstruction method verified by business | Data owner / business owner |
| **G3 — Scope freeze** | Approved list of IDs/fields/versions to repair; untouched set protected | IC / data owner |
| **G4 — Dry-run and diff** | Tested on isolated copy; out-of-allowlist diffs inspected | DBA / data engineer |
| **G5 — Controlled execution** | Authorized action, stop/rollback capability, monitoring, and right batch size | Authorized operator |
| **G6 — Post-repair verification** | Invariants pass, business transactions right, downstream consistent, clean data intact | Impact lead / business owner |
| **G7 — Stability/handoff** | New writer, replay, TTL, and backlog stable; remaining work owned | IC / responders |

Never let `UNKNOWN` pass as `PASS`. In dangerous incidents, early containment may precede passing every gate; however, **irreversible data modification** requires proper authorization and an approved plan.

### 9.3. Replay, Idempotency, and Version Ordering

If the fault entered a stream, a repair strategy must distinguish:

- **Replaying right events** from a verified source—never re-emitting bad events as valid.
- **Correction events** or **compensating events** with business meaning, rather than pretending the initial transaction never happened.
- **Idempotency keys** so consumers do not double-charge or double-notify.
- **Per-entity ordering** or version guards so old events never overwrite newer state.
- **Consumers requiring correction**, including search, warehouse, caches, and partner downstream systems.
- **Replay boundaries** and start/end partitions; preserve old checkpoints and evidence.

A stream reporting lag=0 after skipping bad messages does not prove data is right. Likewise, publishing a correction successfully does not prove every consumer applied it; verify via **appropriate downstream acknowledgements/reconciliation**.

### 9.4. Protecting Clean Boundaries via Pre/Post Checks

To reduce the risk of modifying clean data:

1. Build an **allowlist of entity IDs, fields, and versions** permitted for change; verify tenants.
2. Capture **baseline snapshots/checksums/invariants** of verified-clean cohorts, within measurable bounds without overloading systems.
3. Run a dry-run, recording the **expected diff** and business rationale for each change type.
4. During execution, enforce version preconditions or equivalents; never overwrite valid newer updates.
5. Compare the **actual diff** against the allowlist; if unexpected out-of-scope edits appear, halt per runbook and investigate.
6. Verify beyond the entity scope: views, caches, indexes, events, and external side effects.
7. Continue monitoring clean zones to ensure writers/consumers do not re-introduce corruption.

Do not declare "all data unaffected" if checks only sampled a few hundred rows. Conclusions must state **confidence intervals, observation limits, and protected sets**.

## 10. Assessing Propagation Risk, Sensitive Data, and Severity

### 10.1. Bad Writes Can Impact Users Before Detection

A wrong price in the source can generate:

- Orders or financial invoices;
- Wrong price/promotion notifications sent to customers;
- Scoring or business control outcomes;
- Accounting/reconciliation reports;
- Data exports sent to partners;
- Incorrect tenant access rights.

Measure the **corrupted entity set** and **business outcomes that consumed bad data** separately. One corrupted entity can be read by many consumers; affected-user metrics must derive from actual outcomes, not updated row counts.

### 10.2. A Single Corrupted Record Can Have Major Consequences

Do not set SEV purely by row count. Consider:

| Criterion | Questions |
|---|---|
| **Actual breadth** | How many entities, tenants, users, and workflows have confirmed impact? |
| **Potential risk** | Is the writer still active? Are fan-out paths or scheduled batches about to run? |
| **Correctness impact** | Is money, permissions, state, critical data, or secondary info wrong? |
| **Reversibility** | Are trustworthy copies, transaction audits, and authorized compensation paths available? |
| **Deadlines** | Are accounting close, reporting, or settlement cutoffs approaching? |
| **Security** | Did data cross tenant/permission boundaries, creating an exposure risk? |
| **Certainty** | Is audit coverage complete, or are telemetry sources missing/lagging? |

A single tenant receiving a miswritten pricing config across all financial reporting can warrant higher escalation than a large batch of unused staging records. Conversely, do not automatically declare SEV1 just because "data corruption" appears without evaluating actual impact.

### 10.3. Severity Differs from Action Priority

- **Severity** describes incident impact per policy.
- **Priority** dictates which action runs first to stop harm: halt writer, protect logs, isolate publishing, check failover.
- A bug causing limited harm right now whose batch job will re-run in 3 minutes may require a **P0 stop-job action** even if current severity reflects small impact.
- Once the bad-write source is blocked while corrupted data remains, priority shifts to reconciliation and controlled repair; historical severity does not vanish automatically.

`SEV` and `P` codes are examples; authorized roles apply policy and record rationale alongside timestamps.

## 11. Incident Command and Safe Coordination

### 11.1. Role Assignment

| Role | Duties in a Bad-Write Incident |
|---|---|
| **Incident Commander** | Classify impact, prioritize containment, mobilize specialists, make authorized decisions, maintain timeline and cadence |
| **Technical Lead / Service Owner** | Prove which writer/config caused the error, isolate write paths, inspect in-flight work, deploy safe technical mitigation |
| **Data Owner / DBA** | Identify system of record, audit/commit semantics, backups, transaction scope, repair/restore design, and verification |
| **Impact Lead** | Measure candidate/confirmed/unknown sets, slice by tenant/time/version, assess user and downstream impact |
| **Business Owner / Finance (as needed)** | Define business invariants, cutoffs, right values, and approval authority for transaction compensation |
| **Security / Privacy (as needed)** | Assess cross-tenant/permission writes, preserve sensitive logs, lead specialized investigation and notification |
| **Communications / Scribe** | Log milestones, decisions, verified updates, recipients, and next review times |

For multi-system incidents, separate **containment**, **scope/reconciliation**, **repair**, and **communications** workstreams. Avoid multiple teams editing production independently, making it unclear which change took effect.

### 11.2. Decision Flow

```mermaid
flowchart TD
    A["Signal of bad writes or invariant violation"] --> B["Confirm source, IDs, tenant, and window"]
    B --> C["Record confirmed / potential / unknown"]
    C --> D{"Can risky writer still write?"}
    D -->|"Yes or unknown"| E["IC requests safe containment and evidence preservation"]
    D -->|"Verified stopped"| F["Establish boundaries and substantiated clean set"]
    E --> F
    F --> G{"Valid source and repair scope approved?"}
    G -->|"Not yet"| H["Gather reference sources, snapshots, audits, and owners"]
    H --> G
    G -->|"Yes"| I["Dry-run selective repair and diff outside allowlist"]
    I --> J{"Safety criteria met?"}
    J -->|"No"| H
    J -->|"Yes"| K["Controlled execution, monitoring, and rollback plan"]
    K --> L["Verify bad data fixed and clean data untouched"]
    L --> M["Reconcile downstream, user journeys, stability, and comms"]
    M --> N{"Any new bad writes, data risk, or residual impact?"}
    N -->|"Yes"| B
    N -->|"No / managed per policy"| O["IC decides monitoring/resolved, postmortem"]
```

When immediate harm prevention is needed, containment can run **in parallel** with scope gathering, provided authorization and safety checks are met. Never wait for full root cause analysis before stopping an active destructive write path.

### 11.3. Concise IC Decision Log Template

> **09:23 ICT — Data incident: maintaining mitigating state**
>
> **Confirmed:** 172 order IDs in tenant A have wrong subtotals per verified invariant in commit audits from 09:07–09:18. These orders had 290 write operations from writer v17.
>
> **At-risk set:** 1,100 order IDs passed through v17 during 09:00–09:21; not fully reconciled yet. Other tenants show no evidence of modification, though writer audit coverage is under review.
>
> **Containment:** Halted rollout and verified no remaining v17 commits. Snapshots/audits protected; partner system being checked for received bad events.
>
> **Actions:** Data owner verifying good values and building allowlist; DBA dry-running isolated repair; Impact Lead checking tenants and downstream; IC reviewing severity upon results.
>
> **Unknowns:** Whether orders outside the 172 are wrong in ways not covered by current invariants; whether payment/partner impacts occurred.

Numbers are illustrative. Do not label the 1,100 orders "corrupted" if they merely passed through the risky writer, and do not label all orders outside the 1,100 "verified clean" if audit coverage is incomplete.

## 12. Communicating When Bad-Write Scope Is Unclear

### 12.1. Notification Structure

Stakeholder updates should cover:

1. **Journeys/datasets** affected or at risk.
2. **Confirmed corrupted subset**, with source, window, and measurement unit.
3. **Suspect/uninspected scope**, avoiding confusion with confirmed corrupted counts.
4. **Whether the bad-write source is contained**, and since when.
5. **How clean data is protected**, and within what verified scope.
6. **Recovery plan and approval authority**.
7. **Customer/partner impact and next update time**.

Internal update example:

> "Since 09:07, a subset of orders may have had order totals miswritten by worker v17. 172 order IDs are confirmed wrong per invariant; 1,100 order IDs are in the inspection set. Writer v17 has been stopped and no new commits from this version are observed within current audit scope. We are protecting snapshots, reconciling valid values, and inspecting downstream systems prior to selective repair. Full scope and payment impacts are not yet concluded; next update following upcoming verification."

Never say "other customers' data is completely safe" merely because they haven't filed tickets; nor should you post tenant lists, sensitive records, or specific monetary amounts in broad unprivileged channels.

### 12.2. Communication Rules for Security or Financial Risk

- If bad writes allow tenant A to read tenant B's data, trigger security/privacy procedures per policy.
- If bad writes caused double billing or wrong invoices, align finance and business owners before issuing compensations.
- Do not infer **legal obligations or notification deadlines** from assumptions; authorized roles must confirm.
- External notices use **verified user impact** and a dedicated approval flow; never force external recipients to decode internal SEV codes.
- When details remain unclear, communicate "scoping in progress" with an update time rather than waiting too long for a perfect conclusion.

## 13. Seven Common Scenarios

### Scenario A — `UPDATE` Missing Tenant Predicate

**Signal:** After an administrative operation, rows across different tenants share identical `discount_rate` values. Audits show a committed statement on a shared table.

**Scope:** Identify the transaction, before/after row sets, timestamp, and touched tenants. Do not assume every row with that discount is wrong; many may legitimately share it.

**Protecting clean data:** Stop further script runs, preserve snapshots/audits, and build an allowlist of `(tenant_id, entity_id, version)` to repair. Do not restore the entire table because unrelated tenants have subsequent valid writes.

**Recovery:** Reconstruct right values from policy/historical sources, dry-run diffs checking for out-of-allowlist edits, then reconcile invoices computed using the wrong rate.

### Scenario B — Deployment Faulty Only in Canary

**Signal:** Writer v17 applies a wrong tax formula on 2% of traffic. The rollout is scheduled to advance to 100%.

**Scope:** Slice by writer version, feature flag, region, tenant, and window; verify which canary instances committed and whether old workers still run.

**Protecting clean data:** Halt rollout and safely stop writer v17; do not roll back data for the other 98% of traffic because they continue receiving valid writes.

**Recovery:** Reconcile transactions processed by v17 and selectively repair with the business owner. **Priority to stop the rollout** can be ultra-high even if current corrupted entity count is small.

### Scenario C — Replayed Old Event Overwrites Newer State

**Signal:** Queue lag drops to 0 after replay, yet several orders revert from `PAID` to `CREATED`.

**Scope:** Trace event IDs, partitions, offsets, per-entity versions, consumer groups, and reprocessing windows. `lag=0` does not prove correctness.

**Protecting clean data:** Pause the faulty consumer or enforce verified version guards; avoid replaying all partitions, which could corrupt untouched entities.

**Recovery:** Restore right states with evidence, reconcile against ledgers/transactions, and emit idempotent correction events.

### Scenario D — Full Database Restore Risks Deleting Valid Writes

**Signal:** A batch mistakenly deleted 400 product records; a pre-batch backup contains them. Meanwhile, thousands of new orders committed.

**Scope:** Identify the exact deleted product IDs and valid changes made after the backup.

**Protecting clean data:** Do not overwrite the primary without a plan. Stand up a candidate from an isolated backup, select target IDs, merge with preconditions, and verify permissions.

**Recovery:** Check products and dependent orders, pricing/inventory, and downstream indexes; verify new transactions were not lost.

### Scenario E — Corrupted Record Propagated to Partner

**Signal:** Order totals were miscalculated at source and sent via outbox to a payment partner.

**Scope:** Separate wrong source orders from sent messages, third-party acknowledgements, and actual settled funds. Do not claim "wrongly charged" knowing only that a message was sent.

**Protecting clean data:** Stop emitting further bad records; do not re-emit all clean transactions or issue unsubstantiated refunds.

**Recovery:** Reconcile `payment_intent_id` across both systems, execute business-approved compensation, and check consistency post-correction.

### Scenario F — Mis-Assigned Tenant Poses Exposure Risk

**Signal:** A tenant B document was tagged `tenant_id=A`; tenant A users can view the document link.

**Scope:** Identify records, copies/cached URLs, audits, misconfiguration duration, and unauthorized read paths. Distinguish accessibility from evidence of actual downloads.

**Protecting clean data:** Narrow broken access paths per policy and secure logs; do not mass-rewrite `tenant_id` without a verified list.

**Recovery:** Fix ownership with approval, verify access controls, assess exposure scope, and notify via security/privacy if required.

### Scenario G — Partial Fix Accidentally Overwrites Newer Entity Updates

**Signal:** An engineer generates a repair file at 10:00. At 10:05, a user validly updates an order. A script at 10:10 uses stale values from the file to "fix" the order.

**Scope:** Beyond the original bug set, there is now **lost update** risk from remediation.

**Protecting clean data:** Compare current vs. expected versions, using optimistic concurrency / write preconditions where supported; on mismatch, halt and route to a conflict queue for business resolution.

**Recovery:** Apply fixes only to approved versions, inspect post-repair diffs, and verify valid updates were not overwritten.

Lesson across all seven scenarios: **the repair scope must be the proven-bad dataset, not everything the tool can access**.

## 14. Runbook Template and Bad-Write Scope Record

### 14.1. Illustrative Incident YAML Record

This structure teaches documentation practices—**not a production configuration or active severity policy**:

```yaml
incident_id: INC-BAD-WRITES-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: mitigating
severity:
  current: "Per policy"
  provisional: true
  confidence: medium

data_scope:
  system_of_record: orders-db
  suspicious_writer: price-recalc-v17
  suspect_start: "09:00 ICT"
  first_confirmed_bad_commit: "09:07 ICT"
  containment_verified_at: "09:21 ICT"
  candidate_entities_unique: 1100
  confirmed_bad_entities_unique: 172
  verified_unaffected:
    status: partial
    evidence: "Some tenants outside feature flag verified via audit"
  unknowns:
    - "Do all writers tag versions accurately?"
    - "Are bad events sitting in retry queues?"
    - "Which partners consumed bad outputs?"
  affected_dimensions:
    tenants: "Reconciling"
    regions: "Reconciling"
    downstream: [search-index, analytics, payment-partner]

containment:
  writer_fenced: true
  in_flight_checked: true
  evidence_preserved: true
  clean_data_write_path: "Maintained within verified-safe scope"

repair:
  authorized_owner: data-owner
  approved_ids: pending
  good_source_validated: false
  dry_run_complete: false
  expected_diff_reviewed: false
  write_preconditions_defined: false
  production_execution: not_started

verification:
  no_new_bad_commits: pending
  corrected_invariants: pending
  clean_records_unchanged: pending
  downstream_reconciled: pending
  customer_outcomes_restored: pending

incident_command:
  decision_owner: incident-commander
  next_review: "After reconciliation results and dry-run"
```

The distinct fields are intentional: `confirmed_bad_entities_unique` is evidence-backed, `candidate_entities_unique` is the risk set, and `verified_unaffected` must not be derived by simple subtraction. In real records, store timezone-aware absolute timestamps, evidence IDs, and proper access controls.

### 14.2. Pseudocode to Prevent Out-of-Scope Fixes

```text
suspect_scope = derive_from_writer_and_commit_evidence()
confirmed_bad = validate_business_invariants(suspect_scope)
known_good = verify_unaffected_scope_with_coverage()
unknown_scope = record_missing_audit_and_lineage()

if writer_still_active_or_in_flight_unknown:
    execute_authorized_safe_containment()
    verify_no_new_bad_commits()

preserve_immutable_evidence_and_recovery_candidates()

repair_plan = build_repair_plan(
    only_confirmed_bad_entities=confirmed_bad,
    approved_business_source=True,
    allowed_columns_and_versions=True
)
dry_run = simulate_on_isolated_candidate(repair_plan)

if not dry_run.diff_within_approved_allowlist:
    stop_and_escalate()
else:
    request_authorized_execution_review()
    execute_in_controlled_batches_with_version_preconditions()
    verify_corrected_entities_and_unchanged_clean_scope()

reconcile_downstream_and_business_side_effects()
keep_incident_open_or_monitor_per_policy_until_gates_pass()
```

This is **procedural pseudocode** and cannot replace business reviews, approval authority, or transaction semantics checks. Appropriate fixes may be **correction events, transaction compensation, or projection rebuilds**, rather than updating data rows directly.

## 15. Recovery Verification: Fixing the Bad Without Breaking the Clean

### 15.1. Criteria Sufficient to Declare Recovery

| Dimension | Required Evidence |
|---|---|
| **No new bad writes** | Risky writers, retries, and batches contained; commit audits show no error recurrence |
| **Scope accounted for** | Candidate, confirmed, unknown, and verified-unaffected sets distinguished; unknowns resolved or managed per policy |
| **Bad data fixed properly** | All confirmed-bad entities reconciled against invariants and business sources |
| **Clean data unharmed by repair** | Out-of-allowlist diffs checked, version conflicts resolved, no unexplained out-of-scope changes |
| **Downstream consistent** | Search, caches, warehouses, consumers, and third parties verified across affected scope |
| **Users truly recovered** | Journeys accurate and fresh; financial/partner transactions handled properly, beyond API 200 |
| **Stable monitoring** | Across the relevant window, no new drift, backlogs/TTLs and workers healthy |
| **Residual impact owned** | Unclosed transactions, obligations, or investigations have decisions, owners, and due dates |

Never automatically downgrade severity just because code was rolled back or a few rows were fixed. If a table holds right values while downstream still serves stale/bad copies, the incident has not achieved full verified recovery.

### 15.2. Uncertainties to Retain During Handoff

- Insufficient audit coverage to exclude certain tenants.
- A replica or consumer remains disconnected and unreconciled.
- Concurrent valid writes not yet merged into the recovered state.
- External transactions awaiting receipts/reconciliation.
- Users who may have acted on bad values before containment.
- Late-arriving data requiring a subsequent repair pass.

These do not necessarily require keeping emergency Incident Command active indefinitely. Per policy, the IC may transition to monitoring or controlled remediation, provided **status, scope, owners, and re-escalation triggers are explicitly stated**—never hidden under "recovered."

## 16. Blameless Postmortems and Drills

### 16.1. Postmortem Questions

- Why was the writer permitted to modify records outside its intended tenant, partition, or entity boundary?
- Were **data contract/invariant tests** run prior to rollout, migration, or batch execution?
- Why did audits fail to show committed ID sets, writer versions, and change order?
- Did writer shutdown checks verify **in-flight work, retries, and background jobs**?
- Had **selective restore** on backups/PITR ever been rehearsed, or only backup file existence?
- Could tighter isolation boundaries maintain availability for clean data?
- Why could remediation touch records outside the allowlist or overwrite valid newer versions?
- Do downstream consumers support idempotency, version ordering, and correction events?
- How did the incident report bad-record counts while measurement data was incomplete?
- Were IC, data owner, security, and business roles engaged early enough with clear decision authority?

Postmortems focus on **system mechanisms and coordination conditions**, not blaming individuals. Outputs need owners, deadlines, and acceptance criteria: versioned write audits, dry-run tooling, query guards, tenant isolation, restore rehearsals, lineage, invariants, correction events, and bad-data alerting.

### 16.2. Four Tabletop Exercises

**Exercise A — Statement Missing Tenant Filter.** A batch touches 3,000 rows, though only 200 violate invariants. The team must state candidate/confirmed/unknown sets, how to determine which tenants were touched, and how to protect intact records.

**Exercise B — Writer Rolled Back, Retries Persist.** The old deployment is off, yet queues still hold jobs from the faulty version. Determine the real containment time, how to verify no new bad commits occur, and which SMEs to engage.

**Exercise C — Restore Risks Losing Clean Data.** A pre-incident snapshot holds good versions of 50 bad entities but lacks 500 new valid transactions. Design an isolated restore, selective merge, preconditions, and reconciliation.

**Exercise D — Correction Reaches Partner.** The source is clean post-repair, yet bad invoices/notifications were sent downstream. Inspect side effects, engage proper authorities for notifications, and avoid treating a clean source as complete closure.

Grade on **boundary evidence, harm-containment speed, clean-data protection, reversibility, authorized decision-making, and business outcome verification**, not simply reciting SQL command names.

## 17. Checklist for Bad-Write Response and Clean-Data Protection

- [ ] Described the **violated invariants**, journeys, and potentially affected business outcomes.
- [ ] Distinguished **committed bad writes** from failed requests, unprocessed events, missing projections, and unproven hypotheses.
- [ ] Located the **system of record**, commit semantics, writer versions, feature flags, jobs, and active write paths.
- [ ] Identified the **suspect window, first/last bad commit, and verified containment timestamp**.
- [ ] Measured **unique entity/transaction sets**, tenants, regions, partitions, and downstream consumers.
- [ ] Classified **confirmed corrupted / potentially affected / verified unaffected / unknown**, noting check coverage.
- [ ] Preserved **audits, WAL/CDC, snapshots, IDs, timelines, and before/after records** per authority.
- [ ] Safely stopped/isolated the **risky writer** and checked in-flight work, retries, batches, and old deployments.
- [ ] Evaluated **preserving healthy write paths** for proven low-risk cohorts; avoided unsubstantiated re-enabling.
- [ ] **No full DB restores, full stream replays, or bulk UPDATEs** without clean-data impact assessment and approval.
- [ ] Independently verified the good data source; did not default to the newest copy.
- [ ] Repair plans include **ID/field/version allowlists, preconditions, dry-runs, and out-of-scope diff checks**.
- [ ] Accounted for **idempotency, event ordering, downstream stores, caches, and third-party side effects**.
- [ ] Verified **bad entities returned to right values** and **clean entities were not accidentally modified** post-remediation.
- [ ] Verified **user journeys, data, and backlogs** rather than health checks alone.
- [ ] Logged **severity/priority, approvers, unknowns, and next review times**.
- [ ] Communications clearly separate **confirmed corrupted, at-risk, and verified-clean sets**.
- [ ] Completed a blameless postmortem and drills to strengthen isolation, investigation, and safe recovery.

**Remember:** The hardest part of a bad-write incident is not just finding and fixing broken values—it is **defining reliable boundaries so intact values are not harmed**. Block risky write paths, preserve evidence, separate confirmed/potential/unknown/verified unaffected sets, reconcile against the system of record, apply selective repairs with preconditions, and verify both the repaired data and the data that must remain untouched.
