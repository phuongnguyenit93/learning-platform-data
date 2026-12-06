# Verifying Data and Schema Compatibility Before Rollback

At 10:12, a new release of the ordering service causes errors on 20% of transactions. The previous application version is available in the registry and the rollback pipeline takes only a few minutes. Yet before pressing the button, the data engineer asks: **“Since the new version shipped, the database schema was modified and records were written in the new format. Can the old version still read and write accurately?”**

This is the difference between **reverting to an old software version** and **safely restoring service**. A rollback may turn Pods green while causing orders to lose state, queues to stall, transactions to double-write, or new data to be misread without raising HTTP errors. In systems holding money, balances, orders, customer records, or compliance obligations, this risk can be worse than the original bug.

In the **Change Response** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, this lesson focuses on verifying **schema, durable data, and cross-component contract compatibility prior to rollback**. It is an essential part of incident management from detection, impact classification, Incident Command organization, investigation, mitigation, and recovery verification, through emergency communications, blameless postmortems, runbook improvements, and response drills.

> **Key principle:** An application rollback should be executed only when the target version can **accurately read, interpret, and continue writing current data**, and already-occurred side effects are understood or safely handled. Having a “down migration” script does not prove that.

The SQL, YAML, diagram, and timestamp examples below are **learning scenarios**, not production data or commands authorized to run on live systems. Example queries are primarily read-only; modifying data, schemas, queues, or routing must use validated runbooks and policy-approved authority.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain the difference between **application code rollback, configuration rollback, database schema rollback, backup data recovery, and full business restoration**.
2. Determine read/write compatibility directions across **old version, new version, and already-written data**; recognize mixed-version states.
3. Read migration history, effective schema, data formats, and message versions to build a **compatibility matrix** grounded in actual state.
4. Spot changes that can block rollback: dropped/renamed columns, type changes, new enums, NOT NULL, altered defaults, keys/uniques, encoding changes, event schemas, and lossy data transformations.
5. Assess backfill progress, index builds, dual-writes, replication, queues, and unfinished side effects.
6. Design **read-only checks**, compatibility tests, and pre-rollback safety criteria.
7. Integrate rollback, fix-forward, feature flags, degraded/read-only modes, or data-handling options into Incident Command with stop conditions and owners.
8. Verify recovery via **data accuracy and user journeys**, not just whether the application started.
9. Write runbooks, decision logs, postmortems, and drills to verify compatibility faster in future incidents.

## 2. Why “Redeploying the Old Version” Is Not Enough

A service system always maintains at least three layers of state:

| Layer | Examples | Does App Rollback Return That Layer to the Old State? |
|---|---|---|
| **Executable code and config** | Binary v3, container image, feature flag, config | Potentially, if rollback/revert takes effect across all relevant instances |
| **Schema and data contracts** | SQL tables, collections, enums, protobuf/JSON payloads, indexes, API contracts | Usually **no**; migrations, event formats, and contracts follow separate lifecycles |
| **Durable data and side effects** | Paid transactions, modified rows, published events, sent emails, acked queues | **Does not** auto-reverse; needs reconciliation, compensation, or procedural recovery |

An application v2 may already have written new states to the database. If v1 is then redeployed, v1 may:

- **Fail to start:** queries reference dropped columns.
- **Fail to read:** old parser rejects a new enum.
- **Read but misinterpret:** new values get mapped to a default state.
- **Fail to write:** new constraints require fields v1 omits.
- **Write while breaking invariants:** v1 creates records under old rules that conflict with new business state.
- **Fail belatedly:** worker v1 only hits new messages as the queue drains.
- **Succeed at the API yet corrupt business logic:** HTTP 200 while balances, orders, or history are recorded wrong.

The question to answer is not merely **“Does the old code run?”**, but **“Does the old code properly serve and protect the data that currently exists?”**.

### 2.1. Code Rollback Differs from Schema Rollback and Data Recovery

| Activity | What Changes? | Critical Safety Check |
|---|---|---|
| **Redeploy old artifact** | Read/write logic, dependencies, API behavior | Data/schema/client compatibility and side effects |
| **Revert config** | Timeout, policy, flag, routing values | Effective revision, TTL, stateful semantics, and side effects |
| **Down migration** | Database structure or data via reverse script | Data loss, locks, downtime, incompatible new data? |
| **Restore backup / PITR** | Rolls data back to another recovery point/time | Actual RPO, lost transactions, event/outbox/external system sync? |
| **Reconcile/compensate** | Resolves past side effects, brings business state to acceptable condition | Authoritative data source, idempotency, audit, and permissions |
| **Fix-forward** | Ships new code/config/schema to repair while keeping current state | Review, tests, canary, stop path, and data verification |

Never use “rollback” vaguely on the incident bridge. State precisely **what is rolling back, to which revision, and which data will not auto-revert**.

## 3. Three Compatibility Dimensions to Verify

Compatibility is more than “the database has the same table names.” Separate:

1. **Structural/schema compatibility:** do tables/columns/fields, types, indexes, constraints, permissions, and query APIs still allow the code to operate?
2. **Data/semantic compatibility:** does old code understand the new values, states, units, encodings, default meanings, and state-transition orders?
3. **Transition read/write compatibility:** can old code read new data, write data that new/other consumers handle properly, and coexist with the new version?

### 3.1. Reader–Writer Matrix

Assume version A is prior, B is new; schema S1 is pre-migration, S2 is post-migration.

| Active Reader/Writer | Data Created by A (Old Format) | Data Created by B (New Format) |
|---|---|---|
| **A reads** | Usually pre-release verified, still check under S2 | **Common rollback blocker:** new enums/types/meanings |
| **B reads** | Must be supported during transition | Must obey new contract |
| **A writes** | May violate S2 constraints or omit new fields | May corrupt state-transition rules set by B |
| **B writes** | Compatible if dual-write/expanded | Must satisfy business invariants |

The matrix is a **question framework**; do not assume every cell is valid. Actual runtime may be A + S2, B + S2, mixed A/B + S2, or B mid-backfill. Test the exact combinations **that will exist if you roll back**.

### 3.2. Backward and Forward Compatibility — State the Direction

In schema/event engineering, “backward compatible” and “forward compatible” are sometimes used oppositely depending on reader vs. writer perspective. Avoid using either label alone without specifying:

- **New-reader/old-data:** B reads data written by A.
- **Old-reader/new-data:** A reads data written by B.
- **Old-writer/new-schema:** A writes to S2 without breaking constraints/invariants.
- **New-writer/old-reader:** B produces payloads still-running consumer A can process.

For rolling back to A after B wrote data, **old-reader/new-data** and **old-writer/new-schema** are critical. A test proving only that B reads A’s data **is insufficient** for rolling back to A.

### 3.3. Mixed-Version Is Normal During Rollouts

Rolling releases can run A and B simultaneously. When worker A processes B’s messages and API B writes to schema S2, multiple compatibility paths run at once. Testing “A on S1” and “B on S2” fails to test **A/B coexisting on S2 with mixed A/B data**.

Therefore, every rollback plan should include a **version-skew matrix**: during transition, which components run which versions, read/write which stores, and which states must be supported.

## 4. Schema Scope Extends Beyond SQL Databases

Modern systems carry multiple data contracts:

| Layer | What Is the “Schema/Contract” Here? | Post-Rollback Risk |
|---|---|---|
| **Relational database** | Tables, columns, types, constraints, keys, indexes, views, triggers, stored procedures | Broken queries, wrong defaults, constraints block writes |
| **Document/NoSQL database** | JSON fields, states, actual types, indexes, validation, partition keys | Old version misinterprets new fields or misses queries |
| **Message bus/queue** | Avro/Protobuf/JSON schemas, event versions, headers, ordering | Old consumers fail parsing or double-process |
| **API/client** | Request/response contracts, enums, optionality, version negotiation | New clients call old APIs or send unsupported values |
| **Cache/session** | Serialization format, key conventions, TTL, version tags | Old/new cache reads break; sessions invalidate |
| **Search/index** | Index mappings, tokenization, document versions | API works while search returns incomplete/wrong results |
| **Object storage/data lake** | File layout, Parquet schema, partitioning, encoding | Old batch readers drop columns, fail types, or misread partitions |
| **Analytics/ETL** | Data contracts, job checkpoints, downstream report schemas | Reconciliation mismatches, batches cannot rerun |
| **External systems** | Business transaction states, payment/webhook contracts, idempotency keys | External side effects cannot be “undone” via redeploy |

Do not ask only the DBA “did the schema roll back?”. **Service owners, producer/consumer owners, payment operations, platform, and support** own other contracts shaping user journeys.

## 5. Recording the Data Timeline Before Choosing Rollback

A common error is using release time as the rollback point without knowing when migrations or data changes started and finished.

| Milestone | Question to Prove |
|---|---|
| **Migration authored/reviewed** | Were scripts and compatibility assumptions reviewed? |
| **Migration applied/start** | Which DDL/DML started; which transactions/checkpoints ran? |
| **Schema effective** | Which schema is actually visible across connections/replicas? |
| **Application version exposure** | Which requests and workers ran B? |
| **First new-data write** | Since when do records exist from B that A might not understand? |
| **Backfill progress** | How many rows/partitions converted; how are checkpoints marked? |
| **Constraint enforcement** | Are NOT NULL/unique/foreign keys actively enforced? |
| **Impact start/detected** | When did user impact start and get detected? |
| **Decision checkpoint** | How complete are facts at the moment rollback is considered? |

### 5.1. Hypothetical Timeline

~~~text
09:00  Expand schema: add new nullable field, keep old field
09:05  Application B canary begins writing both fields
09:12  B writes first record with a new payment-state enum
09:16  Backfill job starts converting historical records
09:19  Checkout failure rate increases in canary
09:23  On-call acknowledges and IC declares incident
09:26  Rollback A proposed; old-reader/new-enum test not yet available
09:29  Data Owner confirms A rejects the new enum
09:31  Pause B promotion; activate approved safe mitigation
~~~

At 09:26, “still only in canary” **does not prove no new data exists**. A transaction written by B at 09:12 persists long after the canary stops.

### 5.2. Distinguishing Event Time and Ingest Time

A migration log ingested at 09:25 may represent an action from 09:11. Clocks across databases, queues, CI/CD, and services can skew. When stating conclusions, record timestamps with timezones, sources, and confidence; do not infer causality purely from ordering on one dashboard.

## 6. Schema Changes Dangerous to Rollback

### 6.1. Dropping or Renaming Columns/Tables

If A queries `old_status` while S2 renamed it to `lifecycle_state` and dropped `old_status`, A may fail immediately. Worse: if a compatibility view exists yet data semantics diverged, A may return wrong results while SQL still succeeds.

**Check:** compatibility columns/views, sufficient backfill, whether A’s paths read/write both old and new fields, and what triggers guarantee.

### 6.2. NOT NULL and Defaults

Suppose S2 adds a NOT NULL `currency` column while A omits `currency` on insert. Without a suitable default, writes from A get rejected. With a default of USD, A may insert “successfully” yet record the **wrong currency** for VND customers. Error-free inserts prove only **structural compatibility**, not business correctness.

**Check:** required columns, defaults, triggers, business rules, and all insert/update paths from A.

### 6.3. New Enums or State Machines

B writes state `PAYMENT_PENDING_REVIEW`; A only knows `PAID`/`FAILED`. Three risks emerge:

- Parser A rejects the enum, causing failures.
- Parser A maps it to `FAILED`, **misclassifying transactions**.
- A overwrites the new value with an old state, erasing reconciliation history.

**Check:** where enums live (SQL, code, JSON, Protobuf), written records carrying new states, allowed transitions, valid fallbacks, and unknown-value handling.

### 6.4. Type, Precision, and Unit Changes

| Change | Potential Failure |
|---|---|
| `DECIMAL(12,2)` to `DECIMAL(18,4)` | A rounds money wrongly or overflows on cast |
| String amount to integer minor units | Reads 12345 as 12,345 or 123.45 depending on unit |
| UTC timestamp to local time string | Wrong timezone, expiry, or event ordering |
| `BIGINT` ID to `UUID` | Parsers, keys, indexes, and joins fail |
| Nullable to required | Reading older rows missing field or A writing without value |
| JSON object to versioned array | A misparses or drops details |
| Plain values to encrypted/tokenized | A lacks keys/permissions or uses old decryption |

**Check:** actual types, new value ranges, converters, rounding/units, timezones, Unicode, and business correctness. Test **boundary values**, not just one friendly sample record.

### 6.5. Keys, Indexes, and Uniqueness Constraints

A migration adding a new unique constraint can reject writes from A; altering identifier or partition keys can make A look up wrong records. Indexes may not alter data semantics, yet an active index build can consume I/O and locks, causing rollback impact.

**Check:** unique/foreign-key/check constraints, key generation, partitioning, index state, query plans, and lock status if availability is impacted.

### 6.6. Triggers, Stored Procedures, Computed Fields, and Policies

The schema may look identical, yet a new trigger may log extra history or alter defaults; row-level security may alter read scope; a stored procedure may change signatures. Reverted code A still hits S2’s new behavior.

**Check:** database object behavior and effective permissions, not just column lists.

## 7. Written Data Matters More Than Having a Down Migration Script

A down migration can restore schema shape without **recreating lost information or reversing external side effects**.

### 7.1. Lossy Transformation Examples

- Merging `first_name` and `last_name` into `display_name`, then dropping both original columns: cannot reliably split back.
- Converting an offset timestamp into a date, discarding time and timezone.
- Narrowing exact `DECIMAL` to `FLOAT`, losing precision.
- Mapping multiple distinct states into one shared state with no reverse mapping.
- Dropping a “no longer needed” field that an older consumer still relies on.
- Re-keying object IDs and deleting the mapping table, breaking links to external systems.

Without original data/copies and verification procedures, running “down” can **cause greater data loss than the software bug**.

### 7.2. “Down Migration Ran Cleanly” Does Not Prove Business Correctness

A script can complete without errors while:

1. New values were truncated or replaced by defaults.
2. Provider reconciliation fails to match.
3. Reverted data states no longer match already-emitted external events.
4. Reverse backfill processed only part of the partitions.
5. Version A starts up yet rare requests hit failing paths.

Define **invariants and post-condition checks** before calling a script safe.

## 8. Expand–Migrate–Contract to Preserve a Rollback Path

A controlled schema-evolution model is **expand → migrate → switch → contract**. Not every change fits verbatim, yet the objective is **avoiding locking application and data into a single irreversible step**.

~~~mermaid
flowchart TD
    A["S1 + App A stable"] --> B["EXPAND: add compatible structures"]
    B --> C["App A and B can coexist on expanded S2"]
    C --> D["MIGRATE: verified backfill/dual-write"]
    D --> E["SWITCH: shift behavior via flag and guardrails"]
    E --> F{"Zero dependency on A? Data reconciled?"}
    F -- "Not yet" --> D
    F -- "Yes" --> G["CONTRACT: remove old structures in separate change"]
    B -. "Rollback path to A viable if tested" .-> C
~~~

### 8.1. Example: Changing an Order Status Field

**Initial state:** A reads `orders.status`.

**Expand:** add `orders.lifecycle_state` for B; keep `status` accurately updated for A if business semantics permit.

**Migrate:** backfill `lifecycle_state` from legacy data; verify counts and mappings; if dual-writing, establish **one clear source of truth** and conflict-resolution rules.

**Switch:** B starts reading `lifecycle_state`; canary with SLIs and reconciliation checks. If rolling back to A, `status` must remain accurate enough for A to proceed.

**Contract:** only after A is no longer used and data is verified, remove the old field in a separate change.

### 8.2. Warning on Dual-Write

Dual-writes are not free. Two writes can partially succeed, land out of order, or trigger sync loops. Without enclosing transactions or outbox/reconciliation patterns, data drift occurs. Define:

- Which field is **source of truth** in each phase.
- What happens when one write fails.
- How to detect mismatches, re-backfill, and handle ordering.
- When to stop dual-writing and prove old consumers no longer read legacy fields.

Never claim “we have dual-write so rollback is definitely safe” before verifying actual synchronization status.

### 8.3. Compatibility Window Must Be Explicitly Stated

A system might guarantee A/B compatibility for 24 hours post-rollout or until the contract migration runs. This is a **system design and test policy**, not a universal timeframe applicable everywhere. During an incident, check whether the actual window is still open or closed.

## 9. Mixed Data and Coexisting Versions

During a rolling rollback, not every instance switches versions at once. You may see:

~~~text
Ingress
  ├── 60% App A (old version) ---> DB schema S2
  └── 40% App B (new version) ---> DB schema S2
                                  | 
                                  +--> queue payloads from A and B
                                  +--> cache/session objects from A and B
~~~

Flows that must be tested include:

- A reads records written by B.
- B reads records freshly written by A after rollback starts.
- A and B concurrently update the same entity under version/concurrency policy.
- Consumer A receives events from B.
- Consumer B receives events from A.
- New client calls server A.
- Sessions/caches created by B are resumed by server A.

Testing only **A on legacy data in staging** leaves those failure paths uncovered.

### 9.1. Planning for “No Duplicate Writes”

For stateful records, both A and B can race on updates. Check optimistic locking, transaction isolation, compare-and-set, event ordering, or designed consistency mechanisms. You may need to narrow write paths, lock a branch temporarily, drain workers, or enter read-only mode to protect data before rolling back.

### 9.2. Never Assume a 100% Healthy Denominator

After shifting traffic off B, B’s error count can drop to 0 because **it receives no requests**. Inspect total traffic, user success SLIs, ingress/client error rates, and accurately executed transactions; never mistake missing samples for recovery.

## 10. Pre-Rollback Verification Method: Five Safety Gates

Ask questions in order so time is not wasted on checks that will not change the decision.

### Gate 1 — Identify Exact Current and Target State

- Which artifact is running (digest/version), in which regions/tenants?
- Which schema revision **actually applied**, not just “migration merged”?
- What data has B written or transformed?
- How many A/B instances and workers/jobs are actually running?
- Do you intend to roll back artifact A, old config, or data as well?

### Gate 2 — Structural and Semantic Compatibility

- Are A’s queries/fields/types/constraints valid against S2?
- Does A understand enums and states written by B?
- Can A write to S2 without violating integrity?
- Does data use new formats, units, or keys?
- Are API/event/cache contracts still compatible?

### Gate 3 — Evaluate Side Effects and In-Flight Work

- What checkpoint has migration/backfill reached; can it stop safely?
- Are there unknown-state transactions, queue messages, outboxes, webhooks, or external payments?
- Is there replay/duplicate-write risk once A resumes?
- Which write sources can operate concurrently during rollback?

### Gate 4 — Authority and Fallback When Actions Fail

- Does the operator hold authority; what must Data Owner/security authority confirm?
- Are there compatibility tests and representative-data canaries?
- If rollback fails, is there a stop/roll-forward/degrade path?
- Are backups/restore points, replication, and audits trustworthy here?

### Gate 5 — Post-Change Verification

- Which SLIs, synthetic checks, traffic, and journeys must pass?
- Which invariants on money, order state, row counts, or reconciliation must hold?
- How long must queues/DLQs, caches, backlogs, replication, and TTLs be observed?
- When can we say mitigated or restored; what must be handed off?

> **Safety gate:** If there is no evidence proving rollback meets a mandatory data-correctness requirement, do not bypass it with guesswork. Choose another safe mitigation or engage authorized owners while verifying rollback feasibility in parallel.

## 11. Using a Compatibility Matrix as Investigation Output

| Component/State | Current After vB | If Re-Running vA | Required Evidence | Preliminary Verdict |
|---|---|---|---|---|
| `orders` table | S2 added `lifecycle_state`, kept `status` | A still uses `status` | Schema inspect and A insert/read tests | Likely compatible if `status` stays accurate |
| `payments` table | New enum `PENDING_REVIEW` | A knows only `PAID`/`FAILED` | Data query + A parser/state-machine test | **Failed** |
| Migration M17 | Backfill 65%, active | A may see mixed data | Checkpoint, invariants, and A read tests per phase | **Failed** |
| Event stream | Payload v2 published | Consumer A knows v1 only | Registry contract test, real sample events | **Failed** |
| Session cache | B writes version-2 objects | A reads version 1 | Read compatibility/eviction plan | Needs verification |
| Provider ledger | Has client-timeout transactions | A may retry | Idempotency + reconciliation | Needs owner |
| Read-only endpoint | Output format unchanged | A reads S2 | Synthetic/contract test | Grounded pass |

The matrix is not a pros-and-cons scorecard. **One failing cell on data correctness can block rollback**, even if six other cells pass. State decision authority and alternatives clearly; never use “mostly green” to gamble with critical data.

## 12. Inspecting Migration History and Actual State

**Migration history does not prove schema state is ready for rollback.** Many frameworks maintain migration tables, yet out-of-framework jobs, console edits, backfill jobs, or controller changes may not appear completely.

### 12.1. Information to Gather

| Item | Question | Potential Source |
|---|---|---|
| **Migration version** | Which migration is recorded as applied? | Migration tracking table/tool, deployment record |
| **Effective schema** | Which columns, types, indexes, constraints, and procedures actually exist? | Read-only metadata, catalog views |
| **In-flight DDL** | Are index builds, alter tables, locks, or queued steps running? | Database operation/lock metrics, audit |
| **Backfill progress** | Up to which partition/checkpoint has it processed? | Job progress, checkpoint table, metrics |
| **Version skew** | Are A/B serving the same data? | Runtime version labels, service discovery |
| **Data shape** | Do records with new fields/enums/encodings exist? | Aggregate data profiling, authorized samples |
| **External side effects** | Transactions sent to provider, events published? | Outbox, transaction ledger, audit |
| **Replication** | Which replicas received DDL/DML; what is lag? | DB replication health/status |
| **Backup/recovery** | Are verified restore points available; what changes would restore lose? | Backup catalog, restore drills, RPO assessment |

Record **time, source, environment, and verifier** for each key fact. If metrics lag or access is restricted, record that explicitly instead of filling in “OK” by assumption.

### 12.2. Distinguishing Active Migration from Completed Migration

A backfill may have written millions of rows before failing with an error. The migration tracking table not marking “completed” **does not mean zero data changed**.

Determine:
- Unit of work (record, batch, partition, shard).
- Durable checkpoints committed.
- Whether converted vs. unconverted records are distinguishable.
- Whether the operation is idempotent to resume safely.
- Locking/concurrency risks during application rollback.
- If paused, which consumers/APIs still read or write migrating data?

A safe option may be **keeping A/B compatible, letting the job reach a consistent checkpoint, and then choosing mitigation**. Never kill migrations arbitrarily just to “freeze everything.”

## 13. Read-Only Checks: Which Data Is Actually Useful?

The goal of preflight during an incident is **gathering enough facts to decide**, not running full-table scans that add load.

### 13.1. PostgreSQL Catalog Example — Read-Only

The queries below **illustrate PostgreSQL** assuming the `public` schema; verify version, permissions, table names, and policies before use. Not all databases offer identical catalogs.

~~~sql
-- Columns and types currently existing in the payments table.
SELECT
    column_name,
    data_type,
    udt_name,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'payments'
ORDER BY ordinal_position;
~~~

Results show if a column was dropped/renamed, changed type, or became NOT NULL. Yet they **do not prove values inside the column satisfy A’s parsers and business rules**.

~~~sql
-- Constraints belonging to the payments table.
SELECT
    conname,
    contype,
    convalidated
FROM pg_catalog.pg_constraint
WHERE conrelid = 'public.payments'::regclass
ORDER BY conname;
~~~

Also check indexes, triggers, views, stored procedures, or row-level security if code A depends on them. Never use catalog queries to replace business-behavior testing.

### 13.2. Checking New Enum Values Without Reading Personal Data

If `payments` has a `state` column, an aggregate query by state can reveal new data. In high-traffic production, `GROUP BY` scans can be expensive; prefer existing metrics/aggregates, appropriate replicas, or DB-owner-approved sampling.

~~~sql
-- Logic example for test environment or bounded dataset.
-- In production, evaluate query cost and permissions first.
SELECT state, COUNT(*) AS record_count
FROM payments
WHERE created_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-01 10:00:00+07'
GROUP BY state
ORDER BY state;
~~~

Finding a state absent from A is a **rollback blocker to handle**, not a reason to manually overwrite states to `FAILED`. Determine the business meaning of the new state and how to support it.

### 13.3. Avoiding Extra Impact During Lookups

- Prefer existing dashboards, metrics, and metadata before querying large tables.
- Never run DDL/DML during “read-only checks.”
- Never copy customer IDs, tokens, card numbers, identifiers, or financial payloads into shared incident channels.
- Watch the cost of `COUNT`, `JOIN`, and `ORDER BY` on huge tables; have the DB owner evaluate read replicas, statement timeouts, or safe sampling.
- When a query returns few or zero rows, verify permissions, filters, replication lag, and telemetry completeness before concluding.
- Note database features and SQL dialect differences; do not copy illustrative commands directly to MySQL, SQL Server, Oracle, or NoSQL systems.

### 13.4. Investigating the Diff Between Schemas S1 and S2

Compare **the schema stable version A ran against** with the **actual live schema**, not the current Git branch against an artifact of uncertain deploy state. Include in the diff:

1. Added/altered/dropped objects.
2. Data types and enum definitions.
3. Column nullability/defaults and check/unique/foreign-key constraints.
4. Triggers, views, stored procedures, database permissions, and policies.
5. DML migrations that mutated records.
6. Infra details, collations, and indexing if affecting behavior.
7. Non-SQL contracts: queues/events/caches/APIs.

Do not look solely at “migration has a corresponding DOWN.” Check **data volume created post-migration** and the meaning of new values.

## 14. Compatibility Testing: Testing the Exact Post-Rollback State

Testing has value when simulating at least three elements: **application version A**, **schema S2**, and **representative data written by B**.

### 14.1. Minimum Test Suite

| Test | Input | What Must Be Proven |
|---|---|---|
| **Old reader – old data** | A + S2, historical records | A still reads old records properly |
| **Old reader – new data** | A + S2, records just written by B | A fully understands new values and states |
| **Old writer – new schema** | A + S2, valid write request | A writes accurately without constraint rejections |
| **Mixed writers** | A and B updating entities concurrently | No lost updates, duplicate states, or invariant breaches |
| **Consumer compatibility** | Consumer A reading event B | Parses cleanly, idempotent handling, zero loss |
| **Client/server contract** | New client calling API A | Endpoints, request/response, and auth remain valid |
| **Cache/session** | Cache or session written by B, read by A | No bad writes or error loops |
| **Failure/retry** | Request times out then backend completes late | No duplicate side effects and reconciliation works |
| **Boundary values** | Unknown enum, NULL, max length, timezone, large numbers | No silent bugs or corrupted values |

You do not need an exact production clone with sensitive customer records; use **sanitized/synthetic data** representing risky formats and states. Still, identify production factors the test environment cannot simulate.

### 14.2. Given–When–Then Test Scenario

~~~text
Given:
  Database schema S2 is active.
  A payment record written by version B has state PENDING_REVIEW.
  Application version A is the rollback candidate.

When:
  A reads the payment and receives a retry request.

Then:
  A must not misclassify the payment as FAILED.
  A must not issue an irreversible duplicate charge.
  A must return or preserve an explicitly safe "unknown/pending" path,
  or rollback must be rejected as incompatible.
~~~

This scenario can run in an isolated environment with mock records. If A lacks handling for the new state, **the test must fail and block rollback**, never coercing the state to an approximate value to “pass the test.”

### 14.3. Compatibility Contracts Must Test Writes Too

Some teams test only whether A can read S2. Yet post-rollback, A continues writing records; B, reporting systems, or other running consumers may depend on new fields. Test **A writes to S2 → B/new consumers read accurately**, or ensure compatible data enrichment without breaking business logic.

### 14.4. Distinguishing Test Pass from Real Confidence

Passing on 100 samples does not prove every production value is valid. Explicitly state:
- Which data types, states, and cohorts were tested.
- Uncovered constraints or edge cases.
- Any differences in load, locking, versions, or replication.
- How long test results stay valid as live data keeps changing.
- What canarying and post-rollback observation are required.

**Compatibility tests do not replace post-deploy monitoring**; they reduce risk before touching users.

## 15. Event Schemas and Queues: Data Lives Outside the Database Too

Rollback often produces delayed effects in asynchronous systems. Producer B sent v2 messages to the queue, while consumer A only understands v1. When rolling back the consumer, remaining messages can:

- Fail parsing and retry endlessly.
- Land in the DLQ, leaving business flows incomplete.
- Be wrongly acked despite failing processing.
- Be processed with inappropriate defaults, corrupting data.
- Be replayed and cause duplicate side effects.
- Be processed out of state-transition order.

### 15.1. Producer–Consumer Matrix

| Producer Creating Message | Old Consumer A | New Consumer B |
|---|---|---|
| **A (event v1)** | Previously valid; verify under S2 | B must support lingering messages |
| **B (event v2)** | **Needs contract test before rolling back consumer** | Must guarantee behavior per v2 |

For Avro/Protobuf, compatibility strategies depend on schema registries, evolution rules, field numbers, required/defaults, and real producers/consumers. Adding a field may be wire-compatible for some readers, yet **changing state semantics or side effects can still break business correctness** even when messages parse.

### 15.2. Checking Backlogs Before and After

- Queue age and consumer lag at decision time.
- Message breakdown by schema version.
- In-flight, retrying, DLQ counts, and visibility timeouts.
- Availability of idempotency keys / correlation IDs against duplicate processing.
- Feasibility of draining to a checkpoint before rolling back consumers.
- Post-rollback ability to process both B and A messages accurately.

**Never purge queues or DLQs to make metrics look “clean.”** That risks losing business data, destroying evidence, and breaking reconciliation.

### 15.3. Outbox/Inbox and Distributed Transactions

If an app writes to a database and publishes events, rollback can cause state skew when transactions and publishing are unsynchronized. Patterns like **transactional outbox**, inbox deduplication, and reconciliation improve consistency, yet must be properly designed and verified; no technology guarantees exactly-once side effects automatically for every system.

Find the **source of truth and last confirmed state** before replaying data.

## 16. Caches, Sessions, Search Indexes, and Derived Data

Many rollback bugs surface only when reading data outside the primary database.

| Component | Scenario | Risk-Check / Mitigation |
|---|---|---|
| **Cache object** | B writes objects with new fields; A deserializes and fails | Versioned cache keys, compatible decoders, controlled TTL/invalidation |
| **Session** | B alters token/session format; A fails authentication | Client/session compatibility, logout scope, rollback plan |
| **Search index** | B changes mapping or tokenizer; A queries old index | Index aliases, compatible queries, zero-loss reindexing |
| **Read model** | Event B builds new projection; A queries old projection | Versioning, lag, rebuild and record-comparison capability |
| **CDN/edge cache** | Old endpoint yet cache serves new payloads | Cache headers, purge scope, traffic confirmation |
| **Object store** | B outputs new Parquet schema; batch A fails to read | File-level schema, partition versioning, reader tests |
| **Analytics report** | A writes different defaults causing bad reports | Contract and reconciliation between transaction source and reports |

### 16.1. Cache Invalidation Has a Blast Radius Too

Clearing the entire cache can slam the database with traffic and trigger new errors. Instead of “purge all,” consider **versioned keys, selective invalidation, warm-up rate limiting**, or shipping a compatible reader. Verify load capacity and actual journeys for every action.

### 16.2. States Invisible in Smoke Tests

Post-rollback smoke tests often use fresh accounts lacking vB sessions or new cache entries. Also test **users with active sessions, in-flight transactions, older accounts, and tenants holding new data**, within permission and security boundaries.

## 17. Transaction Correctness, Idempotency, and Business Obligations

Suppose a client times out calling the payment provider, while the provider recorded success. Rolling back code to version A with different retry logic could make A retry payment and cause duplicate side effects.

### 17.1. Distinguishing HTTP Status from Business State

| Signal | What Can Be Concluded? | What Cannot Be Concluded |
|---|---|---|
| Client timeout | Client did not receive a result within its defined window | Provider definitely did not process |
| Backend returns HTTP 200 | HTTP path returned protocol success | Transaction was accounted accurately across all systems |
| Message acked | Consumer acknowledged message per protocol | Side effect completed without duplicates |
| Checkout SLI recovers | New transactions meet observation criteria | All prior incident transactions are reconciled |
| CI/CD rollback succeeded | Pipeline reached desired deploy state | Data has no skew or information loss |

### 17.2. Business Invariants

Example invariants include:
- Each **business order ID** must never be charged more than authorized.
- Every **transaction ID + provider reference** pair reconciles to a final state.
- Monetary totals use proper decimal/minor-unit rules without rounding errors.
- Never transition from `PAID` back to `FAILED` simply because a read API was slow.
- Never issue the same shipment command twice for one business event.
- Pending/unknown records must be retained with an owner for reconciliation, never auto-deleted.

These are examples; real rules belong to domain owners. **Correctness usually matters more than prettifying error rates**.

### 17.3. Safe Reconciliation Mechanism

A reconciliation process generally requires:
1. Identifying the business event and internal state.
2. Querying the authoritative state source per authority and policy.
3. Resolving discrepancies by tested rules; classifying cases needing manual handling.
4. Auditing every adjustment or refund.
5. Never blindly replaying unknown transactions.
6. Updating support/customers per verified outcomes.

Live data repairs need dedicated runbooks; this lesson does not advocate editing production records directly.

## 18. Backups, PITR, Replication, RPO, and Recovery Choices

When code rollback is unsafe, responders sometimes propose **restoring data to before the migration**. This is a much heavier decision and cannot be treated as an “undo.”

### 18.1. Mandatory Questions Before Restoring Data

- Do backups or point-in-time recovery (PITR) exist, and has **restorability been tested**?
- Where is the exact recovery point relative to valid transactions recorded afterward?
- What is the **actual RPO** (how much data could be lost), and is it acceptable under obligations?
- What is the **actual RTO**, and does restore reduce impact better than alternatives?
- Is there replication lag or a secondary region missing data?
- If the database rewinds to the past, do queues/outboxes/providers/external systems still hold events from the future?
- Can valid transactions be reconciled/replayed **without duplication**?
- Have a single write source, **split-brain** prevention, and write-reopening conditions been established?

Never use restore to fix a localized schema change if it wipes out critical transactions without approved compensation.

### 18.2. Schema Backup Differs from Data Backup

Saving migration files or schema dumps does not guarantee safe data return. If conversion scripts lost data or new records reached providers, restoring schema alone cannot rebuild business state.

Even a full backup can be **consistent at backup time yet stale** relative to subsequent transactions. Data Owners, business owners, and relevant authorities must assess risk rather than inferring safety from a backup file’s existence.

### 18.3. Never Confuse RTO with ETA

RTO is a **recovery planning target**, not a guaranteed incident-end ETA. Without verification, the communications lead should share status and the next update time rather than promising “it will finish within RTO” just because documentation lists that goal.

## 19. Decision Tree When Rollback Is Blocked by Compatibility

~~~mermaid
flowchart TD
    A["Incident: App A rollback proposed"] --> B["Identify schema S2, B-written data, and in-flight work"]
    B --> C{"Does A read/write S2 + current data accurately?"}
    C -- "Verified" --> D["Check event/API/cache, side effects, authority, and canary"]
    C -- "No or critical unknown" --> E["Block current rollback; protect users and data"]
    D --> F{"Do remaining safety gates pass?"}
    F -- "Yes" --> G["Controlled rollback with expected signals and stop conditions"]
    F -- "No" --> E
    E --> H{"Is there a lower-risk mitigation?"}
    H -- "Yes" --> I["Pause promotion, flag-off, read-only/degrade, or isolate traffic"]
    H -- "Not yet" --> J["Engage Data Owner/SME; curb side effects and gather key evidence"]
    I --> K["Evaluate fix-forward/adapter/compatibility bridge"]
    J --> K
    K --> L["Test, canary, monitor data and SLIs"]
    G --> M["Verify users, data integrity, backlog, and stability"]
    L --> M
    M --> N{"Restored scope met?"}
    N -- "No" --> E
    N -- "Yes" --> O["Log restored scope and backlog reconciliation owner"]
~~~

The decision tree shows **there is no forced choice between “roll back at any cost” and “wait for a perfect hotfix.”** You can bound impact first, preserve data, and then ship a compatibility bridge or fix-forward via canary.

### 19.1. Options When Rollback Fails the Safety Gate

| Option | When Useful | Risks to Check |
|---|---|---|
| **Pause promotion** | Faulty version has not reached 100% | Already-exposed users may still fail |
| **Flag-off** | A branch can be isolated without breaking state | Past side effects, cache/TTL, targeting |
| **Read-only/degraded mode** | Bad-write risk outweighs halting a flow | Feature loss and backlog; user guidance |
| **Compatibility adapter** | Supports old/new formats without losing meaning | Patch confidence, state-machine and side-effect tests |
| **Fix-forward** | New version preserves needed schema; logic bug fixable | Review/test/rollout and regression potential |
| **Controlled data migration/repair** | Safe data-conversion procedure preserving info | Audit, reversibility, correctness, duration, authority |
| **Traffic shift** | Another component/region can serve accurately with capacity | Replication, sessions, routing, source of truth |
| **Restore/PITR** | Major data loss/corruption where alternatives fail | RPO, reconciliation, lost valid data, split-brain |

**Never hack data just to force rollback to “qualify.”** Data transformations must be engineered, tested, and authorized.

## 20. Primary Case Study: New Payment State Blocks Rollback

**Hypothetical context:** an e-commerce platform deploys checkout B; version A only understands `PAID`/`FAILED`. B adds `PENDING_REVIEW` to record provider-processing transactions. Database schema S2 accepts the new state and B starts writing it. B contains a timeout bug causing transaction failures under certain load conditions.

### 20.1. Illustrative Timeline

| Time (UTC+7) | Events and Evidence | Decision |
|---|---|---|
| **09:00** | Expand schema S2 confirmed applied | Cannot yet conclude A is compatible |
| **09:04** | Checkout B starts 10% canary | Monitor version and cohort |
| **09:08** | B writes first `PENDING_REVIEW` payment record | New B data now exists |
| **09:12** | Checkout canary SLI drops, timeouts rise | Confirm impact and SEV per policy |
| **09:15** | On-call opens incident; IC assigns technical/data roles | Pause expansion and log timeline |
| **09:17** | Release owner proposes rolling back to A | Begin compatibility gate |
| **09:20** | Reader test confirms A rejects `PENDING_REVIEW` | **Rollback unsafe** |
| **09:23** | Data Owner finds 47 pending/unknown transactions | Ban blind replay; open reconciliation task |
| **09:26** | Feature flag disables risky retry per verified runbook | Interim mitigation; keep watching cohort |
| **09:31** | New errors drop; some transactions still fail to complete | Not yet restored |
| **09:41** | SME supplies compatibility fix B.1 and tests state machine/idempotency | Fix-forward via review/canary |
| **09:49** | B.1 canary runs against S2 data and `PENDING_REVIEW` payloads | Begin user verification |
| **10:02** | New transaction cohorts pass stability criteria | IC confirms restored for new flows |
| **10:15** | 47 older transactions have owner and reconciliation plan | Aftermath still in follow-up |
| **Afterward** | Postmortem and rollback testing of A against B data | Long-term improvement |

All timestamps, numbers, and versions serve learning only. No claim is made that this is a real incident.

### 20.2. Analyzing the 09:17 Decision

**Evidence favoring rollback:** A ran fine previously, artifact exists, deploy is fast.

**Missing evidence:** Does A understand `PENDING_REVIEW`? Can A write valid states to S2? Do other consumers depend on the new state? Were some transactions finished by the provider despite client timeouts?

**Risk of blind rollback:** A could treat unknown as `FAILED` and auto-retry payment, double-charging users or failing to record provider outcomes.

**Conclusion:** block rollback until data compatibility tests/assessments qualify. Never ignore new data just because A worked previously.

### 20.3. Analyzing the 09:26 Decision

Stopping retries via flag was chosen because it **limits new harm** without schema changes, yet you must still check:
- Side effects when turning off the flag.
- Which scopes lack the change due to cache/TTL.
- That pending transaction states stay preserved and reconciled.
- Whether SLIs and new transaction counts improve.
- Whether backlogs grow excessively or cause other slowdowns.

Valid mitigation does not require knowing complete root cause, yet it requires **safety evidence and expected outcomes**.

### 20.4. Why Recovering New Flows Does Not Mean All Data Recovered

Post-B.1, new transactions may pass SLIs, yet the 47 earlier transactions still need provider reconciliation and customer support. The IC can declare **new service restored within verified scope** while assigning Data Owner/Payment Operations to the older aftermath. Never say “all transactions handled” without evidence.

## 21. Contrasting Scenario: Compatible Expand Schema Permits Rollback

Suppose release B only **adds** an optional `promo_source` column to `orders`. Old columns remain intact; no new enums, no constraint shifts, no data jobs, and tests confirm:

- A accurately reads every record B just created.
- A writes new records to S2 without breaking invariants.
- Client and queue payloads remain unchanged on affected paths.
- Caches/sessions hold no new format.
- Data Owner confirms zero unclear side effects needing containment pre-rollback.
- Artifact A and the rollback runbook are drilled.

If B has a calculation bug while A handled it accurately before, rollback may be a **faster and safer mitigation** than shipping an untested hotfix. Post-rollback, still measure runtime, SLIs, traffic, data, and rare flows. **A single nullable column does not automatically guarantee safety** if business semantics changed elsewhere; the conclusion above rests on all stated conditions.

### 21.1. Conditions That Change the Conclusion

If you later discover the optional column became a source for deciding promotion eligibility and A ignores it, business errors may occur. When new evidence arrives, update the compatibility matrix and course of action. **A good decision is one verified and updated against facts**, not stubborn adherence to the initial choice.

## 22. SLIs/SLOs, Data Invariants, and Recovery Verification Evidence

After rollback or fix-forward, check both **current service quality** and **data accuracy**.

| Verification Layer | Evidence | What It Does Not Replace |
|---|---|---|
| **Runtime** | Image digest/version, config revision, actual schema, migration state | Does not prove business logic works |
| **Traffic** | Request volume, ingress/client telemetry by region, cohort | Cannot conclude from backend error rate alone |
| **Journey SLI** | Valid good/bad transactions, latency, success SLI | Does not cover all historical data |
| **Business invariants** | Zero duplicate charges, valid state transitions, matching totals | Does not auto-verify other dependencies |
| **Asynchronous** | Queue lag, DLQ, outbox, retries, pending | Does not prove customer APIs work |
| **Data quality** | Mismatch counts, unusual nulls/defaults, backfill checkpoints | Does not replace external source audits |
| **User-facing** | Synthetic end-to-end, support tickets, special user groups | Not based on a single test account |
| **Stability window** | Observation across TTL, batch, cache, retry | No universal minute count |
| **Outstanding issues** | Clear reconciliation owner and deadline | Cannot claim all aftermath resolved |

### 22.1. Note on Rolling SLOs

If the service has recovered now while the 30-day SLO remains low from an earlier outage, do not assume the current incident is still active. Conversely, a passing 30-day SLO does not prove a specific tenant is unaffected right now. **Assess restored status using current signals, exact segments, and data conditions**.

### 22.2. Concrete Data Verification Criteria

Use defined, authorized metrics such as:
- Count of unknown-state transactions lacking an owner.
- Rate of record parsing errors from new enums.
- Count of detected invalid state transitions.
- Count of payment provider references mismatching internal ledgers.
- Event counts in DLQ by schema version.
- Backfill completion status across selected partitions.
- Read/write or dual-write mismatch rates under approved checks.

Never announce “0 mismatches” if checks only inspected a subset of data; state **scope, sample, and confidence**.

## 23. Incident Command and Role Split for Data Verification

When rollback needs schema/data evaluation, a release engineer alone cannot represent every risk. Split roles by expertise and authority, while avoiding endless approval loops that prolong user harm.

| Role | Responsibility |
|---|---|
| **Incident Commander (IC)** | Focuses on user impact, SEV tier, coordinating decisions, reassessment milestones, and overall status |
| **Technical/Operations Lead** | Synthesizes hypotheses, compares rollback/fix-forward/mitigation, maintains one action plan, expected signals, and stop conditions |
| **Release Owner** | Verifies artifacts A/B, rollout exposure, pipelines, related migrations, effective times, and rollback mechanism |
| **Data Owner/DBA** | Evaluates actual schema, B-written data, constraints, migration checkpoints, idempotency, backups, and replication |
| **Domain SME** | Explains state machines, business contracts, enum/field meanings, and external side effects |
| **Queue/Platform Owner** | Checks event schemas, consumer versions, queues/DLQs, caches, IAM, GitOps/IaC, and observed state |
| **Change/Security Authority** | Approves per policy for emergency, sensitive-data, or security-risk operations |
| **Communications Lead** | Shares verified impact and actions; avoids uncertain ETAs; provides safety guidance |
| **Support/Business Liaison** | Customer evidence, pending transactions, business impact level, and post-incident tracking |
| **Scribe** | Logs timeline, facts/hypotheses/unknowns, compatibility verdict, owners, and post-check decisions |

A small team may double up on roles, yet **who may run migrations/rollbacks, who certifies data accuracy, and who declares restored must be clear**. The IC does not inherently have authority to alter or delete data simply because an incident is SEV1.

### 23.1. Short Decision Cadence Without Endless Bridge Meetings

The IC can ask parties for brief answers:

1. **Impact:** how are users and data faring; is impact spreading?
2. **Rollback candidate:** which old artifact, what current runtime/schema?
3. **Blockers:** what is missing across read/write compatibility, new states, queues, providers, or migrations?
4. **Evidence path:** which quick check resolves the blocker?
5. **Interim mitigation:** can flag-off, pause promotion, read-only, or traffic isolation cut harm?
6. **Decision:** who does what, under whose authority, with what expected signal and stop condition?
7. **Next checkpoint:** when to reassess if outcomes miss or evidence changes?

“Should we roll back?” needs a **state-based answer**: *permitted*, *blocked due to proven incompatibility*, *insufficient evidence on mandatory condition*, or *no longer the best option*. Avoid sourceless replies like “should be fine.”

### 23.2. Delegating by Risk, Not Intuitive Rank

If a team has a drilled standard rollback, automated preflight, and zero data mutation, execution may fall within assigned on-call authority. Restoring from backup, switching write sources, modifying accounting data, or handling sensitive customer records requires matching specialists and authority.

**The goal is shortening verification through prior preparation**, not skipping verification.

## 24. Sample Compatibility Decision Log

A decision log helps the next shift understand **why rollback was or was not executed**. The YAML sample below is illustrative, not a specific tool’s schema:

~~~yaml
incident:
  id: INC-EXAMPLE-404
  service: checkout
  severity: SEV1
  impact_started_at: "2026-12-01T09:12:00+07:00"
  commander: checkout-ic

rollback_proposal:
  decision_id: DEC-05
  proposed_at: "2026-12-01T09:17:00+07:00"
  from_application: "checkout-B"
  to_application: "checkout-A"
  runtime_schema: "payments-S2"
  migration_state: "expand-applied; backfill-in-progress"
  affected_scope: "region-a/canary-10-percent"

compatibility:
  old_reader_new_data:
    status: failed
    evidence: "A test rejects PENDING_REVIEW value written by B"
  old_writer_new_schema:
    status: unknown
    evidence: "not validated for pending transactions"
  api_client_contract:
    status: pending
  event_consumer_contract:
    status: pending
  cache_session_contract:
    status: pending
  stateful_job_checkpoint:
    status: pending
  external_side_effects:
    status: review_required
    evidence: "payment attempts may be provider-completed despite timeout"

decision:
  rollback_state: blocked_due_to_data_incompatibility
  rationale: "Old version cannot safely interpret current payment state"
  selected_interim_action: "disable unsafe retry flow after safety check"
  selected_follow_up: "prepare compatibility fix-forward canary"
  technical_owner: checkout-technical-lead
  data_owner: payments-data-owner
  expected_signals:
    - "Checkout success improves without duplicate charges"
    - "Runtime revision and transaction counts can be verified"
  stop_conditions:
    - "New invalid transition or duplicate charge evidence"
    - "Mitigation expands impact or breaks telemetry"
  reassess_after: "mitigation effective time and representative observation"

recovery:
  required:
    - "End-to-end checkout validation by affected cohort"
    - "Payment data invariants and provider reconciliation"
    - "Queue, DLQ and delayed jobs checked"
  open_items:
    - "Pending transactions assigned to payments operations"
~~~

**Never mark pending status as passed**, and never silently alter old conclusions when new facts arrive. Log timestamps and evidence for each state transition. When communicating externally, withhold sensitive infrastructure or transaction data.

### 24.1. Short Emergency Note

~~~text
09:20 — DEC-05 / checkout incident
Impact: canary payment success degraded; pending outcomes may exist.
Facts: schema S2 active; A rejects enum PENDING_REVIEW in test.
Rollback A: BLOCKED (old-reader/new-data incompatibility).
What we do: pause promotion; apply pre-approved retry mitigation.
Owners: Technical Lead / Data Owner; IC coordinates.
Expected: new valid payments succeed; no duplicate charge trend.
Stop if: invalid state transition, new data loss or missing telemetry.
Next check: after flag effective time and data/SLI observation.
~~~

A brief note with evidence and owners beats a long post-incident explanation that cannot be verified later.

## 25. Communicating When Rollback Is Blocked Over Data

A good notice need not expose the entire schema, yet should clarify **impact, what is being protected, and next steps**.

### 25.1. Internal Notice for Response Teams

> **09:23 (UTC+7) — INC-EXAMPLE-404.** Canary payment success rate remains degraded. We paused release expansion. Rollback to version A is **not permitted** because current tests show A cannot handle newly written payment states. The Data Owner is protecting pending transactions and supporting verification of alternatives; the technical lead is deploying a safety-checked retry branch mitigation. The IC will reassess impact and data at the next checkpoint.

This message prevents another team from hastily “rolling back for speed” without knowing the data blocker.

### 25.2. User Notice

> **09:25 (UTC+7) — Investigating.** We confirm some payment transactions are failing or displaying unclear status. Engineering is applying controlled recovery measures and reconciling unconfirmed payment outcomes. If a transaction still shows “processing,” please check status via support before submitting the same request again. Next update at **09:40 (UTC+7)**.

Guidance must be **confirmed by business teams to fit actual product idempotency and workflows**. Do not promise ungrounded recovery ETAs or declare “zero duplicate transactions” prior to reconciliation.

### 25.3. Post-Recovery Notice

> **10:05 (UTC+7) — New transactions recovered.** We verified reopened payment journeys and continue observing stability. Transactions during the disruption with unclear outcomes are being tracked and reconciled separately; we will support any cases needing follow-up.

Do not erase mentions of remaining aftermath just because the system now serves fresh requests.

## 26. Runbook: Checking Data/Schema Before Rollback

~~~text
RUNBOOK — Rollback compatibility gate for data and schema

GOAL
  Restore user-facing service without corrupting or losing valid data.

TRIGGER
  Rollback application/config proposed after incident, migration,
  event-contract change or data transformation.

1. IMPACT & COMMAND
   - Confirm user journey, affected scope, traffic, SEV and data risk.
   - Assign IC, Technical Lead, Release Owner, Data Owner and Scribe.
   - Pause risky promotion if safe; track active changes in one log.

2. IDENTIFY EXACT STATES
   - Current runtime artifact digest/version and config revision.
   - Candidate rollback artifact; actual DB/schema version(s).
   - Migration history, backfill/checkpoint and version skew.
   - Consumer/API/cache/queue versions and external side effects.

3. CHECK SCHEMA STRUCTURE
   - Table/field existence, types, nullable/defaults, constraints.
   - Enum/state-machine changes and trigger/procedure behavior.
   - Security policy/permissions and relevant index/partition changes.

4. CHECK DATA SEMANTICS
   - Values B has already written that A might not understand.
   - Units, precision, timezone, encoding, business invariants.
   - Unknown/pending transactions, provider ledger, dual-write drift.
   - Check representative boundary cases with authorized read-only data.

5. CHECK ASYNC AND MIXED VERSION
   - A-reader/B-data; A-writer/S2; A/B writers together.
   - Producer B -> consumer A; client B -> API A.
   - Queue lag, DLQ, in-flight jobs, cache/session formats.
   - Database replication, backup, primary writer and failover state.

6. RUN COMPATIBILITY TESTS
   - Use safe isolated environment and representative synthetic data.
   - Fail gate on silent semantic corruption or missing data guarantees.
   - Record what passed, failed, remains unknown and its evidence.

7. CHOOSE SAFEST MITIGATION
   - If rollback gate passes, plan controlled rollout with stop conditions.
   - If gate fails, use safe flag-off/degraded/read-only/fix-forward path.
   - Do not replay unknown transactions or run destructive migrations blindly.
   - Use required authority for data/security/emergency change.

8. EXECUTE AND VERIFY
   - One coordinated change path with owner, timestamp and reason.
   - Observe runtime revision, SLI, traffic and end-to-end behavior.
   - Check invariants, provider outcome, queue/DLQ, migration state.
   - Stop/escalate on invalid transitions, data loss, duplication or
     inability to verify data integrity.

9. DECLARE STATUS AND HAND OFF
   - IC states mitigated/restored for evidence-supported scope.
   - Assign pending records, reconciliation work and customer follow-up.
   - Keep unsafe rollback path blocked until compatibility proven.

10. LEARN
   - Blameless postmortem: compatibility failures and missing guardrails.
   - Update CI tests, migration strategy, runbook, release contracts.
   - Drill rollback with mixed-version and new-data test cases.
~~~

The runbook outlines **procedure**, not authorized production commands. Lacking access or reliable test environments, on-call should **escalate and take appropriate read-only work** rather than bypassing safety gates.

### 26.1. Stopping Mid-Way Upon Detecting Divergence

If post-rollback you observe:
- Rising invalid state counts.
- Rising event/cache parse errors.
- Provider transactions mismatching internal ledger.
- Abnormal backlog/DLQ growth.
- Steep traffic drop while backend error rate looks “clean.”
- Divergent replicas/schemas or competing write sources.

Technical lead must evaluate stopping/reversing the action and IC escalates by risk; Data Owner protects data and sets reconciliation plans. **Never keep promoting just to “see when errors stop”** when correctness loss appears.

## 27. Drilling Rollbacks with New Data

A drill has real value when **the old version must read data actually produced by the new version**, rather than just checking whether the old service starts up.

### 27.1. Six-Turn Tabletop Scenario

**Turn 1 — New app fails:** canary B degrades checkout SLI. Learners assess SEV by impact, assign roles, and pause expansion per runbook.

**Turn 2 — Pipeline rollback ready:** release owner says “A takes just three minutes.” Learners demand artifact ID, schema version, B-written data, and migration state.

**Turn 3 — New enum:** `PENDING_REVIEW` exists and A cannot handle it. Learners switch rollback decision from candidate to blocked with evidence.

**Turn 4 — Queue still active:** producer B published v2 messages while consumer A only supports v1. Learners require event compatibility tests, DLQ/in-flight checks, and forbid blind replays.

**Turn 5 — Provider recorded transactions:** client timed out yet provider ledger shows some successes. Learners protect idempotency and open a reconciliation track.

**Turn 6 — Fix-forward canary healthy:** backend error rate drops while traffic from one region drops too. Learners require client/ingress synthetics and data checks to verify restored, then hand off aftermath.

### 27.2. Supervised Technical Drill

In an isolated environment:

1. Generate a hypothetical dataset with **version B**, including new enums, NULLs, boundary types, mid-backfill rows, and new message schemas.
2. Run compatibility tests with **version A against S2**.
3. Log failing conditions, semantic differences, and transaction invariants.
4. Practice safe mitigation and fix-forward canary if suitable.
5. Verify reads/writes, events, queues, caches, and final data state.
6. Measure error-detection speed before any action touches production.

Never use real customer data in isolated environments without policy approval and protection. Never run data-destructive drills in production just to “test rollback.”

### 27.3. Drill Grading Criteria

| Capability | Passing Evidence |
|---|---|
| **Risk recognition** | Identifies that data state evolved even if app rollback is fast |
| **Version matrix** | Tests A-reader/B-data and A-writer/S2, not just A on S1 |
| **Schema/semantics** | Catches incompatible enums/types/defaults/constraints and state machines |
| **Async contract** | Inspects event schemas, queues, DLQs, and side effects |
| **Data safety** | Refuses blind payment replays or blind restores |
| **Incident Command** | Maintains owners, authority, decision log, and checkpoints |
| **Mitigation** | Applies harm reduction while rollback is blocked |
| **Recovery** | Verifies SLIs, traffic, data invariants, and remaining aftermath |
| **Learning** | Produces concrete test/guardrail and runbook improvements |

## 28. Blameless Postmortems: Designing Rollback Capability Upfront

A postmortem saying only “engineer failed to check schema before rollback” misses the deeper issue: **why could the system not quickly answer compatibility, why did the pipeline allow a rollback-breaking change, and why did tests omit new-data cases?**

### 28.1. Questions for Systemic Learning

- Are links between release B, schema S2, and migrations traceable in one place?
- Does the pipeline test A on S2 against B-written data?
- Are **first new-data write** and compatibility-window closure recorded?
- Did the migration split expand/backfill/contract or drop old fields too early?
- Are mixed-version and producer/consumer compatibility tested?
- Are data-integrity checks on dashboards and runbooks, or queried manually?
- Is there a backup Data Owner and escalation path for off-hours incidents?
- Does support know how pending transactions differ from failed ones?
- Which changes delayed alert detection or silently wrote wrong data?
- Do safe mitigations exist while rollback is blocked?

### 28.2. Verifiable Action Items

| Gap | Action | Role-Based Owner | Completion Evidence |
|---|---|---|---|
| Tested A only with S1 | Add A + S2 + B-record tests to pipeline | QA/Release + Data Owner | New enum fails compatibility gate pre-release |
| Schema contract ran with release | Split expand/backfill/switch/contract across guarded changes | Database/Service Owner | Rollback drill inside compatibility window succeeds |
| Unknown what B wrote | Instrument “first new-version write” event and data format version | Data Platform | Timeline pinpoints record/version exposure |
| Old consumer failed new events | Producer B → consumer A contract tests and schema registry policy | Messaging Owner | Tests reject incompatible payloads; DLQ stays flat in drill |
| No pending handling path | Transaction-ID dashboard and reconciliation | Payment Operations | Timeout tests create zero double charges |
| Migration lacked checkpoints | Design checkpoints/draining and idempotent restarts | Data Migration Owner | Drill pauses/resumes cleanly at safe point |
| Unknown runtime states | Emit non-sensitive artifact/schema/config revisions in telemetry | Platform/SRE | Triage builds compatibility matrix within target time |
| Rollback lacked fallback | Flag-off/read-only/fix-forward runbook with authority and stop conditions | Service/Incident Process Owner | Tabletop executes safe mitigation when rollback blocked |
| Measured only 5xx | Journey SLIs and data invariants by cohort | Observability | Semantic errors still alert in tests |

Each item needs a **deadline, priority, owner, and test** per org standards. Never treat “wrote a checklist” as proof on-call can execute under stress; test or drill it.

### 28.3. Blameless Does Not Mean Hiding Actions

Postmortems still require a timeline of who did what by role, decisions, evidence, and accountability for completing improvements. They just must not turn a deployer into the “root cause” while ignoring flaws in migration design, compatibility tests, feature flags, or observability.

## 29. Common Misconceptions

| Misconception | Why Wrong or Incomplete | Better Practice |
|---|---|---|
| “Old artifact ran fine before so rollback is safe.” | Data/schemas/clients/events changed | Test A on **S2 with B-created data**, both read and write |
| “We have a down migration so no worries.” | May lose data or leave irreversible side effects | Evaluate reversibility and invariants |
| “New version is at 5% canary so nothing written yet.” | Even one B transaction creates new state | Check first new-data write and cohort |
| “SQL runs without errors so it is compatible.” | Defaults may be wrong, enums mis-mapped, money rounded | Check semantics and state machines |
| “Only need to check the database.” | Events, APIs, caches, sessions, and providers are data contracts too | Cross-component compatibility matrix |
| “Just kill backfill to freeze.” | Can create half-baked/inconsistent state | Safe checkpoint confirmed by Data Owner |
| “Timeout means failure.” | Provider may have succeeded post-timeout | Source of truth, idempotency, reconciliation |
| “Restoring backup is a safe data rollback.” | Loses valid transactions post-backup, skews queues/providers | RPO, PITR, controlled replay, and authority |
| “One passing smoke test means restored.” | Misses special data/tenants/versions and lag | Segmented SLIs, invariants, backlogs, stability window |
| “0% error rate while traffic drops is healthy.” | Requests may fail to reach backend | Check clients, ingress, and denominators |
| “SEV1 lets us skip safety gates.” | Data-destroying steps cause greater harm | Fast emergency authority that still verifies |
| “Data Owner didn’t reply so patch tables directly.” | Lacks authority, risks audit/funds | Escalate and apply safer mitigation |
| “Rollback blocked means just wait for hotfix.” | Can pause, flag-off, read-only, isolate flows | Cut harm alongside testing/fixing |
| “Closing incident finishes all transactions.” | Pending, reconciliation, and follow-up may remain | Clear restored scope, owner, and deadline |

## 30. Applied Exercises with Solutions

### Exercise A — Is Adding a Nullable Column Enough to Roll Back?

B adds a nullable `promo_code` column without dropping old fields. Yet B also changed pricing math based on `promo_code`; A ignores that column.

**Prompt:** Is rolling back to A safe?

**Guidance:** Insufficient basis. A nullable column is structurally compatible, yet A may misprice orders using `promo_code`. Test B-created data, semantics, and business invariants rather than inferring from column types.

### Exercise B — New Enum

B wrote 13 records with state `PENDING_REVIEW`. A handles only `PAID`/`FAILED` with no safe fallback.

**Prompt:** Roll back, flag-off, or continue investigating?

**Guidance:** Rollback to A is **blocked** on reading the new state. Consider safe, verified flag-off/degraded mode alongside preparing a compatibility fix and reconciling those records. Never map `PENDING_REVIEW` to `FAILED`.

### Exercise C — Dangerous Default

S2 adds `currency NOT NULL DEFAULT 'USD'`. A omits `currency`, and the system serves VND customers.

**Prompt:** Could SQL inserts from A succeed, and what would that prove?

**Guidance:** Inserts may succeed while recording the wrong currency for VND users. Verify business semantics, not just constraints or status codes.

### Exercise D — Mid-Way Backfill

A job migrating `order_state` to `lifecycle_state` processed 70% of partitions; on-call wants to kill the job and roll back to A.

**Prompt:** What information is missing?

**Guidance:** Checkpoints, which data converted, job idempotency, how A reads/writes both record forms, transaction consistency, and consumer dependencies. The Data Owner must confirm a safe stopping point.

### Exercise E — New Events in the Queue

Producer B emits v2 events; consumer A parses only v1. API B bugs out, so the team wants to roll back both producer and consumer to A.

**Prompt:** What is the risk?

**Guidance:** Remaining v2 events in the queue may retry, hit DLQ, or get mis-acked. Check producer/consumer compatibility matrix, backlog by schema version, adapters/draining, and invariants before rolling back.

### Exercise F — Potentially Lossy Down Migration

S2 merged `PENDING_PROVIDER` and `PENDING_USER` into `PENDING`. The down migration plans to split them back using a flag that was deleted.

**Prompt:** Why is the “down” script unsafe?

**Guidance:** No reliable way exists to deduce original state; risk of losing info and mishandling payments. Inspect original data/audits and verified recovery paths instead of running down blindly.

### Exercise G — Wrong Test Direction

Pipeline tests show B successfully reads records created by A. An engineer says “enough backward compatibility to roll back A.”

**Prompt:** Which tests are missing?

**Guidance:** **A reading B-written data** and **A writing to S2**, plus queue/API/cache contracts. Testing B reading A only verifies the opposite direction.

### Exercise H — Calculating RPO on Restore

The latest reliable backup is at 09:00; it is now 09:25. Since 09:00, 4,000 valid transactions were written, and no tested replay mechanism exists.

**Prompt:** Can you restore and declare “zero data loss”?

**Guidance:** No. Risk losing post-09:00 transactions and skewing providers/queues; determine actual RPO, authority, and reconciliation plans. 25 minutes does not automatically equal an accepted RPO.

### Exercise I — Timeouts and Double Charges

Clients timed out on 200 requests; the provider confirms 87 succeeded. Post-rollback, the team suggests replaying all timed-out requests.

**Prompt:** What decision fits?

**Guidance:** Do not replay all. Reconcile by business transaction ID and idempotency, classify succeeded/pending/failed, and reprocess only safely eligible cases. Preserve audits and owners.

### Exercise J — New Cache Format

After rolling back A, logins start failing for users with B-created sessions; brand-new users log in fine.

**Prompt:** Why did smoke tests miss this and what should be checked?

**Guidance:** Smoke tests used fresh sessions, missing B-written caches/sessions. Check versioned session compatibility, test existing users, design bounded invalidation, and assess impact if users must re-authenticate.

### Exercise K — Data Restored Yet Global SLI Is Green

Checkout global SLI hits 99.95%, yet 100% of one large tenant’s transactions are rejected due to a new enum.

**Prompt:** Can you declare restored?

**Guidance:** Not globally. Check by tenant/region/journey and data invariants. Aggregate SLIs can hide severe impact in small segments.

### Exercise L — Code Rollback or Fix-Forward?

A does not understand the new data format, blocking rollback. B has a bug in a formatting function with a reviewed, representative-data-tested patch, canary, and stop conditions. A flag can turn off the faulty branch right away.

**Prompt:** Useful sequence of actions?

**Guidance:** Evaluate and apply safe flag-off to cut impact; simultaneously ship the verified compatibility fix-forward via canary. Do not force an incompatible rollback to A. Afterward hand off aftermath and prepare long-term defenses.

### Exercise M — Safety of a Query

During an incident, someone runs a `COUNT`/`GROUP BY` across a multi-billion-row `payments` table on primary to spot new enums.

**Prompt:** Risks and alternatives?

**Guidance:** The query can spike I/O, slow already-failing transactions, and leak data if widely shared. Prefer existing metrics/aggregates, catalogs, read replicas, and bounded queries approved by the DB owner; never trade production load for a single number.

### Exercise N — Post-Incident Conclusion

A postmortem writes: “Engineers delayed rollback worrying about schema; next time be more decisive.”

**Prompt:** Rewrite into a systemic lesson.

**Guidance:** At decision time, real data-loss risk made checking reasonable. Improvements include automated compatibility tests, rollback-preserving migration designs, decision logs, and per-release preflights so manual checks are not needed in emergencies. Assign owners and verification tests for each improvement.

## 31. End-of-Lesson Checklist: Roll Back Only When Compatible

Before engineers execute a rollback, verify:

- [ ] **Impact:** User journeys, scope, SEV, trend, and data risk backed by evidence?
- [ ] **Roles:** IC, technical lead, release owner, Data Owner, and relevant authorities assigned?
- [ ] **Artifact:** Exact running revision and target rollback artifact known, not inferred from “latest” tags?
- [ ] **Effective schema:** Actual versions/schemas and applied migrations verified, not just source files?
- [ ] **B data:** Record types/states written by B, first write time, and scope identified?
- [ ] **Old reader/new data:** Does A read/interpret B-created data accurately, including enums and boundaries?
- [ ] **Old writer/new schema:** Does A write cleanly to S2 without breaking constraints or business semantics?
- [ ] **Mixed versions:** Are coexisting A/B, consumer/producer, and client/server safe?
- [ ] **DDL:** Drops/renames, types, defaults, NOT NULL, uniques, triggers, stored procedures, and IAM reviewed?
- [ ] **Migration:** Backfills, dual-writes, checkpoints, locks, and stop conditions clear?
- [ ] **Async:** Queue/event schemas, in-flight messages, retries, DLQs, and outboxes covered?
- [ ] **Cache/session:** Formats written by B readable by A, or verified migration plan ready?
- [ ] **External side effects:** Provider transactions, webhooks, emails, and irreversible tasks managed?
- [ ] **Idempotency:** No blind replays of unknown transactions or duplicate timeout writes?
- [ ] **Backup/replication:** Write source, RPO, PITR, lag, and accuracy checked when relevant?
- [ ] **Safety gate:** No unacceptable data loss/corruption risk or unverified mandatory unknowns?
- [ ] **Other mitigations:** Pause, flag-off, read-only, fix-forward, or traffic isolation considered?
- [ ] **Execution:** Owner, authority, scope, expected signals, stop conditions, fallback, and decision log set?
- [ ] **Recovery:** SLIs, traffic, end-to-end journeys, invariants, queues, and stability window verified?
- [ ] **Aftermath:** Pending transactions, mismatches, tickets, and data repairs have owners/deadlines?
- [ ] **Communication:** Confidence, impact, safety guidance, and next update time clear?
- [ ] **Learning:** Postmortem, compatibility tests, runbooks, and drills have verifiable action items?

Four closing questions when someone proposes “roll back right now”:

> **Can the old version accurately read and write data already created by the new version?**  
> **Are any schemas, messages, caches, clients, or external side effects still tied to the new version?**  
> **If rollback is unsafe, what immediate harm-reduction step can run without corrupting data?**  
> **What evidence shows users recovered and remaining states are managed?**

**Checking data and schema compatibility prior to rollback is an essential safety gate of Incident Management**, not bureaucratic red tape slowing down on-call engineers. Preparing schema evolution with compatibility windows, read/write compatibility matrices, checkpointed migrations, data observability, and drilled runbooks helps teams decide faster without trading away correctness. A well-handled incident is one where users are protected, service is restored on evidence, remaining aftermath has accountable owners, and the system responds better next time.
