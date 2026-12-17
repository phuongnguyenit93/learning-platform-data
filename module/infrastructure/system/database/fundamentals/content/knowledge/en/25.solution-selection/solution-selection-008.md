# Data Portability, Vendor Lock-In, and Migration Strategies

> **Chapter:** Solution Selection  
> **Module:** DATABASE_FUNDAMENTALS

An organization may select a database management system because it is easy to deploy, reasonably priced, fast, or integrated with an existing platform. A few years later, needs change: costs rise, service limits no longer fit, the system must run in a different environment, or the business wants to consolidate multiple data stores. At that point, the question is not just "can we export the data?", but "can we move both the applications and operations to another solution within acceptable cost, risk, and downtime?".

**Data portability** is the ability to extract, transform, and reuse data in another system with acceptable loss and effort. **Vendor lock-in** arises when data, applications, operations, or contracts depend deeply on one vendor, making replacement difficult, slow, or expensive. A **migration strategy** is the technical and business plan to transition data, applications, users, and operations from source to target.

You might be able to export data as CSV yet still be locked in by proprietary stored procedures, specialized data types, authentication services, proprietary backups, management APIs, or egress fees. Therefore, portability must be assessed across the entire stack, not just file formats.

This lesson belongs to the **DATABASE_FUNDAMENTALS** module, connecting DBMS selection, data models, SQL, transactions, security, backup/restore, application integration, and data store operations.

## Learning Objectives

After this lesson, you will be able to:

1. Explain data portability, vendor lock-in, and total transition costs.
2. Distinguish the ability to export raw data from the ability to migrate entire applications and operations.
3. Identify dependencies across data, SQL, DBMS features, APIs, infrastructure, security, and contract layers.
4. Evaluate exchange formats such as CSV, JSON, SQL dumps, Parquet, and standard protocols.
5. Formulate criteria for selecting solutions with portability aligned to organizational needs.
6. Inventory objects and dependencies before migrating a DBMS.
7. Choose among big bang, phased migration, replication/CDC, or dual-run strategies based on constraints.
8. Design transitions for schemas, data, applications, permissions, and operational procedures.
9. Verify completeness, accuracy, consistency, and performance post-migration.
10. Build cutover, rollback, communication, and vendor dependency-reduction plans.

## 1. Data Portability and Vendor Lock-In

### 1.1. What Is Data Portability?

Data portability is more than downloading a copy of data to a laptop. A system with strong portability should support:

- Extracting data via readable formats or protocols.
- Preserving data types, encodings, timezones, and relationships among records.
- Translating schemas and business rules to the target system.
- Maintaining keys, constraints, and integrity.
- Transferring access permissions and needed metadata.
- Validating data after loading.
- Continuing application operations within acceptable downtime.

For example, exporting a students table to CSV preserves rows and columns, yet usually loses foreign keys, indexes, triggers, stored procedures, transaction semantics, permissions, sequences, views, and change history. An exported file containing data does not mean the system is ready to migrate.

### 1.2. What Is Vendor Lock-In?

Vendor lock-in is the condition where leaving a vendor or product becomes difficult due to technical, economic, organizational, or contractual dependencies.

Lock-in is not always negative. A managed service can help a small team launch quickly, cut operational toil, and supply capabilities hard to build internally. What matters is whether the organization understands and accepts that dependency cost, and has an exit path if conditions change.

### 1.3. Distinguishing Lock-In from Intentional Trade-Offs

| Situation | Interpretation |
|---|---|
| Using proprietary features for measurable value, with an alternative plan | Managed dependency |
| Using many proprietary APIs without documenting or testing exportability | Rising lock-in risk |
| Data can be exported, yet no schema mapping or app replacement exists | Portability exists only at the raw-data level |
| Contract permits export, yet egress fees, delivery delays, or formats obstruct it | Economic/procedural lock-in |
| Using open standards while core business logic lives deep inside the DBMS | Technical lock-in still exists |

The goal is not eliminating all dependencies. The goal is choosing dependencies deliberately, understanding their value and exit costs.

## 2. At Which Layers Does Lock-In Appear?

To assess accurately, examine the entire stack.

| Layer | Dependency Examples | Questions to Ask |
|---|---|---|
| **Data and schema** | Proprietary types, partitioning, specialized indexes | Can they map to another system? |
| **SQL and logic** | Stored procedures, functions, extensions, query hints | Can logic move to the app or standard SQL? |
| **DBMS features** | Temporal, JSON, full-text, geospatial, CDC | Does the target have equivalent features? |
| **Drivers and APIs** | SDKs, connection protocols, transaction APIs | Are supported drivers available on the target? |
| **Infrastructure** | Proprietary backups, snapshots, networking, IAM | Can it be moved and restored outside the current platform? |
| **Security** | Proprietary IAM, KMS, auditing, secret managers | Can equivalent permissions and controls be recreated? |
| **Observability/operations** | Metrics, alerts, logs, failover, maintenance | Does the team have runbooks for the new platform? |
| **Integrations** | Queues, ETL, BI, search, CDC connectors | Can downstream consumers read the new source? |
| **Contractual/economic** | Egress fees, commitment terms, licensing, support | What are the exit costs and conditions? |
| **People/processes** | DBA skills, internal tooling, approval workflows | What training or process changes does the team need? |

A system can use fairly standard SQL yet still be locked in via backups, IAM, monitoring, or integrations. Inventory by layer instead of evaluating SQL statements alone.

## 3. Data Exchange Formats and Protocols

No single format suits every data type and purpose.

### 3.1. CSV

CSV fits tabular data, opens easily in many tools, and is convenient for simple exchanges.

Advantages:

- Easy to read, generate, and widely supported by tools.
- Suitable for flat tables, reports, and imports/exports.
- Inspectable in text editors or spreadsheets.

Limits:

- Does not describe data types completely.
- Does not express relationships, constraints, indexes, or transactions.
- NULLs, empty strings, delimiters, newlines, and encodings require clear conventions.
- Dates, decimals, and timezones can be interpreted differently.
- Nested data requires multiple files or custom conventions.

CSV works well for row/column exchange, yet usually requires an accompanying data dictionary and schema manifest.

### 3.2. JSON

JSON fits nested structures, APIs, and document-oriented payloads.

Advantages:

- Expresses objects, arrays, and nested structures.
- Widely supported across programming languages and APIs.
- Convenient for event exchange and configurations.

Limits:

- Lacks a rich DBMS-style type system.
- Date/time, decimals, binary data, and NULLs need conventions.
- Schemas can drift inconsistently without versioning.
- Relationships across documents are not automatically enforced by foreign keys.

JSON suits documents and APIs, yet does not carry every rule of the source database automatically.

### 3.3. SQL Dump

SQL dumps can contain DDL and `INSERT` or bulk-load statements. This is convenient when moving between compatible versions or products.

Advantages:

- Can preserve tables, indexes, constraints, sequences, and part of DB logic.
- Easy to recreate schemas and data in compatible DBMSs.
- Fits logical backups and controlled migrations.

Limits:

- Syntax and extensions depend on the DBMS.
- Stored procedures, types, triggers, roles, and privileges may be incompatible.
- Large dumps can restore slowly.
- Not necessarily equivalent to physical backups or point-in-time recovery.

A PostgreSQL SQL dump will not run unmodified on SQL Server, MySQL, or Oracle by default.

### 3.4. Parquet and Analytical Formats

Parquet is a columnar format widely used in data lakes and analytics. It suits large datasets needing selective column reads, high compression, and structured data types.

Parquet is not a direct replacement format for an OLTP database. It does not inherently provide transactions, foreign keys, unique constraints, or DBMS concurrency control.

### 3.5. Open Protocols and Standards

Beyond file formats, portability depends on protocols:

- SQL and common connection interfaces.
- JDBC/ODBC for application and BI integration.
- Exchange formats with explicit schemas and versions.
- APIs with clear contracts.
- Version-managed CDC connectors and message schemas.

Open standards lower integration barriers, yet do not guarantee identical behavior across products. Verify specific features, drivers, versions, and actual behavior.

### 3.6. Quick Comparison

| Format | Good For | Does Not Automatically Preserve |
|---|---|---|
| CSV | Flat tables, simple imports/exports | Types, relationships, constraints, logic |
| JSON | Documents, APIs, event payloads | Transactions, foreign keys, default schema enforcement |
| SQL dump | Logical backups/moving between compatible DBMSs | Full cross-vendor compatibility |
| Parquet | Analytics, data lakes, batch processing | OLTP semantics and transactional constraints |
| CDC stream | Continuous change synchronization | Full business semantics if source omits them |

## 4. Defining Portability Criteria When Choosing a DBMS

Portability should be evaluated right at solution selection time, rather than waiting until an exit is needed.

### 4.1. Evaluation Questions

- Can all data be exported using supported APIs or tools?
- Do exports include schemas, metadata, and data types?
- Are there limits on export size, speed, timing, or fees?
- Can the workload run on another DBMS without rewriting most of the application?
- Does business logic live in the application or rely heavily on proprietary extensions/procedures?
- Can permissions, auditing, backups, monitoring, and failover be recreated in the target system?
- Can periodic trial migrations run on synthetic data?
- Does the vendor commit to export formats, delivery timelines, and service termination support?

### 4.2. Example Scoring Matrix

Criteria can be scored 1 to 5 and weighted by need:

| Criterion | Example Weight | Score 1 | Score 5 |
|---|---:|---|---|
| Data export | 20% | Hard to extract, closed format | Complete, automated, clearly documented export |
| Schema/SQL compatibility | 15% | Heavy proprietary syntax | Uses common standards, minimal conversion |
| Feature substitutability | 15% | Relies on features with no alternatives | Equivalent alternatives exist |
| Migration tooling | 15% | Manual, hard to verify | Tooling, mapping, and verification exist |
| Backup/restore | 10% | Restores only inside current service | Copies usable outside platform |
| Infrastructure and IAM | 10% | Deeply tied to proprietary services | Permissions and ops can be recreated |
| Contracts and egress | 10% | Unpredictable fees/terms | Clear export and termination terms |
| Team skills | 5% | Lacks replacement skills | Has skills and operational docs |

Scores are discussion aids, not automatic conclusions. Weights must reflect data scale, allowed downtime, system criticality, and budget.

### 4.3. Estimating Transition Costs

Total transition cost may include:

```text
Migration Cost =
    Data Export + Data Transfer + Transformation
  + Schema Rewrite + Application Rewrite
  + Testing + Parallel Run + Downtime
  + Training + Contract Exit + Contingency
```

Beyond money, include team time, business risk, parallel-run overhead, and opportunity cost. A service cheap to start can be costly to leave; conversely, a proprietary service may lower total cost if operational gains are large enough.

## 5. Pre-Migration Inventory

Do not start a migration by running an export command. The first step is cataloging what exists and what depends on it.

### 5.1. Data and Schema Inventory

Record:

- Databases, schemas, tables, and partitions.
- Primary keys, foreign keys, unique constraints, and check constraints.
- Indexes, views, and materialized views.
- Sequences, identity columns, and generated columns.
- Triggers, functions, and stored procedures.
- Types, enums, extensions, and collations.
- Encodings, timezones, precisions, and NULL rules.
- Storage sizes, row counts, growth rates, and data distributions.

### 5.2. Application and Integration Inventory

- Services, background jobs, batches, and reports.
- Connection pools, drivers, and versions.
- Static SQL queries, dynamic SQL, and ORMs.
- APIs, ETL, CDC, queues, and consumers.
- BI dashboards, search indexes, and caches.
- Secrets, credentials, certificates, and IAM roles.
- Backups, restores, replication, and failover.
- Monitoring, alerts, runbooks, and maintenance schedules.

### 5.3. Business Requirements Inventory

- Maximum downtime window.
- Acceptable data loss (RPO).
- Target recovery time (RTO).
- Cutover consistency requirements.
- Data retention and deletion rules.
- Peak hours and maintenance windows.
- Approval workflows, communications, and user support.

### 5.4. Build a Dependency Map

A simple diagram:

```mermaid
flowchart LR
    UI["Web / Mobile"]
    API["Application services"]
    DB["Source DBMS"]
    JOB["Batch / workers"]
    BI["BI / reporting"]
    CDC["CDC / integration"]
    SEARCH["Search index"]
    OBJ["Object storage / backup"]
    UI --> API
    API --> DB
    JOB --> DB
    DB --> CDC
    CDC --> BI
    CDC --> SEARCH
    DB --> OBJ
```

Every arrow is a flow that must be migrated, tested, or maintained during parallel runs. Migrating only the database while forgetting a worker, report, or CDC consumer leaves the system missing functionality after cutover.

## 6. Analyzing Schema and Data Type Differences

Two DBMSs may share identical type names yet exhibit different behavior. Migrations require explicit mapping, not simple type-name replacement.

### 6.1. Type Mapping Examples

| Source | Possible Target | What to Check |
|---|---|---|
| PostgreSQL `BIGSERIAL` | Equivalent identity/sequence | Next value, sequence permissions |
| PostgreSQL `JSONB` | JSON or suitable document type | Operators, indexes, validation |
| PostgreSQL `TIMESTAMPTZ` | Equivalent timezone-aware timestamp | UTC, display timezone, and conversions |
| PostgreSQL `NUMERIC(p,s)` | Equivalent decimal | Precision, scale, rounding |
| PostgreSQL `UUID` | UUID or binary/text representation | Ordering, indexes, and format |
| PostgreSQL `enum` | Enum or `VARCHAR + CHECK` | New values, ordering, migrations |
| Array | JSON, child table, or equivalent array type | Queries, constraints, null semantics |
| Range type | Two boundary columns or alternative model | Inclusive/exclusive bounds, overlaps |

These are illustrative mappings, not automatic conversion rules for every product.

### 6.2. NULL, Empty Strings, and Booleans

Systems can differ in how they represent or handle:

- NULLs and empty strings.
- Booleans and numeric values.
- String comparisons, collations, and case sensitivity.
- NULL ordering in `ORDER BY`.
- Unique constraints with NULLs.
- Implicit casts and operators.

Test edge-case data to prevent query results from silently changing post-migration.

### 6.3. Dates, Times, and Timezones

A point in time may be stored as UTC, local time, or a timezone-naive timestamp. During migration, clarify:

- Does the data represent an absolute instant or wall-clock local time?
- Source and target timezones.
- Daylight saving time handling if applicable.
- Millisecond/microsecond/nanosecond precision.
- Serialization formats in APIs and export files.

Never add or strip timezone info without understanding the business meaning.

### 6.4. Collations and Strings

Collations govern comparison, sorting, uniqueness, and searching. Two DBMSs may consider two strings equal or unequal under different rules.

Before migrating, check for data that could violate unique constraints on the target due to the new collation. For example, two values differing only in letter case may be treated as duplicates on the target system.

## 7. Migrating SQL Logic and Proprietary Features

### 7.1. Stored Procedures and Functions

List every procedure/function and determine:

- Which application or job calls it.
- Whether it holds critical business logic.
- Which proprietary syntax, extensions, or system catalogs it uses.
- Whether it has side effects or transaction control.
- Whether it can move to standard SQL, an application service, or a target feature.

Never port procedures by search-and-replace syntax alone. Verify semantics, error handling, isolation, and performance.

### 7.2. Triggers and Constraints

Triggers may write audit logs, update summary columns, send notifications, or synchronize tables. If the target does not support identical behavior, migrate the logic and test execution order.

Constraints must be recreated with identical meaning. Importing data while omitting foreign keys/unique/check constraints allows the target to accept invalid states.

### 7.3. Indexes and Query Plans

Source indexes cannot simply be copied verbatim to the target. Index types, operator classes, partial indexes, expression indexes, and query optimizers differ.

After migration:

1. Create indexes suited to the target system.
2. Update optimizer statistics.
3. Run representative queries.
4. Compare execution plans and latencies.
5. Measure read/write load and storage usage.
6. Adjust indexes based on actual workloads.

### 7.4. Transactions and Isolation

Check differences in:

- Default isolation level.
- Locking and deadlock behavior.
- Transactional DDL.
- Sequence and identity semantics.
- Upsert/conflict handling.
- Retries on serialization failures.
- Transaction limits and timeouts.

An application can work properly on the old DBMS yet fail under concurrency on the target even when SQL syntax converted cleanly.

## 8. Common Migration Strategies

No single strategy fits every system. Choose based on volume, rate of data change, downtime tolerance, and synchronization capability.

### 8.1. Big Bang Migration

Stop writes on the source, export data, load into the target, verify, and point applications to the target.

Advantages:

- Simpler execution flow.
- No continuous sync to maintain.
- Easy to pinpoint a single cutover moment.

Limits:

- Downtime can be long.
- Unsuitable for systems with continuous write traffic or huge databases.
- Late error discovery makes rollback difficult and time-consuming.

Fits when data is small, maintenance windows are long enough, and service downtime is acceptable.

### 8.2. Phased Migration

Migrate piece by piece by schema, domain, tenant, or feature group.

Advantages:

- Splits risk and makes early waves easier to learn from.
- Limits blast radius.
- Avoids migrating everything at once.

Limits:

- Temporary period where data spans two places.
- Cross-database transactions and joins can become complex.
- Requires defining a clear source of truth for each slice.

### 8.3. Replication or CDC Migration

Load an initial snapshot, then stream subsequent changes from source to target via replication/CDC until lag nears zero. Briefly pause writes, sync the final delta, and cut over.

Advantages:

- Shrinks write-freeze downtime.
- Fits large databases or continuously active workloads.
- Enables parallel validation before cutover.

Limits:

- CDC may not propagate all DDL, sequences, permissions, or logic.
- Must handle ordering, duplicates, retries, and schema evolution.
- Connector lag and errors must be monitored.
- Dual writes lack automatic distributed transactions.

### 8.4. Dual Run

Applications or pipelines execute in parallel against both source and target for a period to compare outcomes.

Dual runs can uncover discrepancies before shifting full user traffic. However, if writing to both DBs, you must solve partial failures (one succeeds, one fails), event ordering, and idempotency. Never implement ad-hoc dual writes with two independent calls and assume data stays identical.

### 8.5. Strategy Comparison

| Strategy | Downtime | Complexity | Best Fit |
|---|---|---|---|
| Big bang | Usually higher | Low to moderate | Small data, long maintenance window |
| Phased | Per slice | High during parallel phases | Decoupled domains with clear boundaries |
| Snapshot + CDC | Lower if well designed | High | Large data, continuous writes |
| Dual run | Depends on cutover | High | Need to compare behavior before switching |

## 9. End-to-End Migration Process

A transition plan can be organized into the following phases.

### 9.1. Phase 1: Discovery

- Define database, schema, and service scope.
- Inventory objects, data types, queries, and integrations.
- Measure storage sizes and growth rates.
- Record RPO, RTO, and downtime requirements.
- Build the dependency map.
- Assign owners and approvers for every component.

### 9.2. Phase 2: Assessment and Mapping

- Choose target system and version.
- Build schema mappings.
- Classify features as compatible, needing replacement, or deprecated.
- Estimate capacity, throughput, and costs.
- Identify data, security, and contractual risks.
- Define test cases and acceptance criteria.

### 9.3. Phase 3: Build Target

- Provision infrastructure, database, and networking.
- Create roles, users, secrets, and permissions.
- Create schemas, indexes, constraints, views, and replacement logic.
- Configure backups, monitoring, alerts, and runbooks.
- Test restores on the target system.

### 9.4. Phase 4: Trial Migration

Run rehearsals with synthetic data or separately approved copies. Measure export, transfer, transform, load, index build, and validation durations.

Repeat trials until timings and discrepancies fall within acceptable thresholds. Never copy production data onto personal laptops merely to speed up a quick test.

### 9.5. Phase 5: Data Migration

Depending on strategy:

- Export snapshot.
- Load data respecting foreign-key dependency order.
- Transfer large objects/files if present.
- Sync deltas/CDC.
- Verify sequences/identities.
- Build indexes and validate constraints per plan.
- Log checkpoints, errors, and row counts.

### 9.6. Phase 6: Application Migration

- Update drivers and connection pools.
- Migrate SQL and ORMs.
- Replace stored procedures/triggers.
- Update transaction handling.
- Transition secrets, endpoints, and TLS.
- Test retries, timeouts, and error mapping.
- Verify workers, reports, ETL, BI, and consumers.

### 9.7. Phase 7: Validation

- Compare row counts per table/partition.
- Compare batch checksums or hashes.
- Check for nulls, duplicates, orphans, and constraints.
- Check business invariants.
- Run representative queries.
- Test permissions, auditing, and backups.
- Measure performance and concurrency.

### 9.8. Phase 8: Cutover

- Announce the transition window.
- Stop or throttle writes on the source.
- Apply final deltas.
- Confirm lag is zero or within agreed bounds.
- Run final checks.
- Switch endpoints/traffic.
- Monitor errors and metrics.
- Keep the source read-only for the approved retention/rollback window.

### 9.9. Phase 9: Stabilization and Decommission

- Monitor the target during stabilization.
- Reconcile data and resolve discrepancies.
- Finalize runbooks, backups, and alerts.
- Train the team.
- Confirm all consumers have switched.
- Decommission source resources per retention and approval procedures once the rollback window expires.

## 10. Validating Data Post-Migration

A successful migration proves data and business behavior are right—not just that an import command finished.

### 10.1. Row Count Comparisons

Per table or partition, compare:

- Total row count.
- Row counts by status.
- NULL counts in critical columns.
- Duplicate counts by business key.
- Row counts by time window.
- Skipped or errored row counts.

Equal counts are necessary but not sufficient: two datasets can have identical row counts yet differ in contents.

### 10.2. Batch Checksums/Hashes

Compute checksums over normalized fields and compare in batches. Standardize encoding, timezone, decimals, and row ordering before hashing.

Do not rely on one massive whole-table hash that cannot pinpoint where discrepancies occurred. Partition by key or range to isolate mismatched segments.

### 10.3. Verifying Relationships and Constraints

Verify:

- Orphan foreign keys.
- Duplicate or missing primary keys.
- Violated unique constraints.
- `CHECK` and `NOT NULL` compliance.
- Many-to-many relationships.
- Sequences/identities have not fallen behind maximum existing values.
- Triggers or auto-generated data logic execute properly.

If loading data before creating constraints, validate all data thoroughly before enabling constraints or shifting traffic.

### 10.4. Verifying Business Invariants

Examples:

- Line-item totals match order totals per rounding rules.
- Enrollment counts do not exceed class capacity.
- Payment statuses and order statuses align.
- Balances are never negative if prohibited by business rules.
- No learner has duplicate enrollments in the same course within the same term.

Business invariants frequently catch bugs that row counts or checksums cannot explain.

### 10.5. Comparing Queries and Performance

Run representative query suites on source and target, comparing:

- Logical results.
- p50/p95/p99 timings.
- CPU, I/O, and memory.
- Lock waits, deadlocks, and throughput.
- Query plans and index usage.

Query outputs can differ due to collations, timezones, NULL semantics, or numeric precision; evaluate by business rules, not raw display string comparison alone.

## 11. Cutover, Rollback, and Reversibility

Database migration rollback is more complex than flipping a URL back. Once the target has accepted new writes, the source is no longer the latest copy.

### 11.1. Prepare Rollback Before Cutover

Define:

- Rollback trigger conditions.
- Designated decision-maker.
- Rollback window deadline.
- Authoritative source of truth at each stage.
- How post-cutover writes are preserved or synced back.
- How endpoints/traffic route back.
- Impact of new schemas on existing data.
- RPO/RTO if recovery is triggered.

### 11.2. When Is Simple Fallback Possible?

If no writes occurred on the target after cutover and the source remains intact, traffic can safely route back to the source after verification. However, if the target already processed new transactions, switching connection strings back to the source will lose or diverge data.

You need one of these approaches:

- Block target writes and extract reverse deltas back to the source.
- Maintain pre-designed and tested bidirectional replication.
- Replay events/outbox idempotently.
- Restore from backup accepting approved RPO.
- Complete a forward-fix on the target if rolling back data is too risky.

### 11.3. Schema Rollback Does Not Equal Data Rollback

A migration may add a column, transform data, and drop the old column. Once new data is written, a down-migration may fail to restore old information completely.

Expand-and-contract patterns reduce risk:

1. Add new structures that old code still works alongside.
2. Read/write compatibly during transition.
3. Backfill and verify data.
4. Switch the application to the new structure.
5. Stop using the old structure.
6. Drop the old structure only after the rollback window closes.

### 11.4. Criteria-Driven Rollback Decisions

Examples of pre-agreed triggers:

- Data discrepancies exceed thresholds.
- Error rates breach SLOs.
- p95/p99 latencies exceed thresholds for a defined duration.
- Critical consumers miss events.
- Permission or security failures.
- Inability to recover within RTO.

Never wait until an outage spreads to decide who has authority to call a rollback.

## 12. Managing Ongoing Changes During Parallel Phases

When the source keeps accepting writes while data loads, changes occurring after the snapshot must be synced.

### 12.1. Snapshot Then Delta Sync

A typical workflow:

1. Record a snapshot/consistent point.
2. Export data as of that point.
3. Load snapshot into the target.
4. Start reading the change stream after the snapshot point.
5. Apply inserts/updates/deletes in required order.
6. Monitor lag and errors.
7. At cutover, freeze source writes and apply the final delta.

Ensure snapshot and CDC neither skip nor double-apply events at the boundary. Use log positions, LSNs, binlog positions, or checkpoints per tool/DBMS.

### 12.2. Idempotency and Event Ordering

Consumers can receive duplicate change events upon retries. Apply operations idempotently or deduplicate by event ID/position.

Handle updates arriving before inserts, repeated deletes, multi-row transactions, and schema changes. Never assume a message broker delivers strictly once by default.

### 12.3. Sequences and Generated IDs

If the target generates new IDs while the source is still generating IDs, collisions can happen. Choose a strategy:

- Preserve source IDs and advance sequences.
- Use separate ID namespaces/ranges.
- Use UUIDs if appropriate.
- Map source IDs to target IDs via a mapping table.

After loading data, confirm the next sequence/identity value exceeds all loaded IDs per DBMS rules.

## 13. Designing Against Lock-In from the Start

Early design choices can lower future transition costs.

### 13.1. Create Abstractions at Sensible Boundaries

- Place data access behind repository/DAO or service interfaces where clear benefits exist.
- Use versioned and reviewed migration scripts.
- Manage schema contracts for APIs and events.
- Separate core business rules from proprietary DB functions when execution inside the DB is unnecessary.
- Avoid coupling every module directly to proprietary catalogs or extensions.

Do not over-abstract. A custom wrapper around every SQL statement adds complexity without meaningfully reducing lock-in. Abstract where boundaries are clear and change is plausible.

### 13.2. Prefer Standards and Common Interfaces Where Suitable

- Standard SQL for relational queries.
- JDBC/ODBC for appropriate clients.
- CSV/JSON/Parquet for their matching exchange roles.
- API and schema versioning for integrations.
- Logical/physical backups with tested restore workflows.
- IaC and configuration-as-code to reproduce infrastructure.

Open standards cut integration effort, yet still require compatibility testing against real products and versions.

### 13.3. Maintain Exports and Recoverability

Periodically practice:

- Exporting data/schemas.
- Restoring to a different environment.
- Checking whether applications can read the data.
- Verifying permissions, indexes, constraints, and core logic.
- Measuring duration and costs.
- Documenting manual steps and non-portable pieces.

An untested portability plan is only an assumption.

### 13.4. Document Intentional Dependencies

Maintain a catalog of:

- Proprietary features in use.
- Rationale for choosing them.
- Value delivered.
- Alternative options.
- Estimated conversion cost and duration.
- Owner and review date.

This ensures the organization knows precisely what trade-offs it is making.

## 14. Migration Strategies by Scale and Requirements

| Context | Approaches Often Considered | Risks to Control |
|---|---|---|
| Small DB, downtime tolerable | Big bang + backups + validation | Import time and mapping bugs |
| Large DB, continuous writes | Snapshot + CDC + short cutover | Lag, ordering, duplicates, schema drift |
| Multiple independent domains | Phased migration | Distributed data phase and integration |
| Apps relying heavily on proprietary procedures | Migrate logic per module first | Semantic and performance drift |
| Analytical data | Export to Parquet/data lake and validate | Data types, partitions, lineage |
| Systems requiring very low RPO | Replication/CDC and failover runbooks | Consistency, failback, and testing |
| Providers with high egress fees | Estimate upfront, test batch exports | Cost, time, and API limits |

This table suggests analytical directions, not a substitute for detailed workload- and DBMS-specific design.

## 15. Data, Security, and Contractual Risks When Leaving a Provider

### 15.1. Protecting Data During Export

Exports can produce a complete copy of all data. Ensure:

- Encryption in transit and at rest.
- Restricting who can generate and download dumps.
- Using temporary storage with tightly scoped access.
- Never sending dump files over email or standard chat channels.
- Auditing who exported, downloaded, and deleted copies.
- Destroying temporary copies per policy after completion.
- Checking sensitive data and residency rules.

### 15.2. Encryption Keys and Secrets

If data is encrypted with provider-managed keys, determine whether it can be exported in authorized plaintext or whether keys must transition. Do not assume KMS keys can be exported verbatim to another platform.

Plan for:

- Decryption and re-encryption.
- Credential rotation.
- Certificate/TLS transition.
- IAM mapping.
- Auditing and secret management.
- Controlling copies and key material.

Never embed private keys, passwords, or tokens inside dumps or migration documentation.

### 15.3. Contracts and Termination Terms

Read and clarify:

- Data ownership and export rights.
- Export formats, APIs, and delivery SLAs.
- Egress fees, snapshot fees, or migration support charges.
- Access retention window after termination.
- Deletion policies for remaining data and backups.
- Transition assistance and security obligations.
- Licenses for tools or extensions.
- Regional storage restrictions.

Coordinate this with legal, procurement, and security; never infer contractual terms from technical documentation alone.

## 16. Practical Example: Migrating a PostgreSQL Schema to a Target System

Suppose a learning platform has three tables—`students`, `courses`, `enrollments`—and runs on PostgreSQL. The goal is moving to a new PostgreSQL instance or a more compatible DBMS.

### 16.1. Establish a Baseline on the Source

In an authorized environment, record:

```sql
SELECT 'students' AS table_name, COUNT(*) AS row_count
FROM students
UNION ALL
SELECT 'courses', COUNT(*) FROM courses
UNION ALL
SELECT 'enrollments', COUNT(*) FROM enrollments;
```

Record schemas, constraints, indexes, sequences, triggers, views, roles, and extension versions. Save baseline results alongside timestamps and snapshot identifiers.

### 16.2. Create Schemas on the Target

Use reviewed migration scripts to create tables and constraints. Do not copy all source privileges mechanically; map roles by least privilege and verify service accounts.

### 16.3. Export and Load Data

Between two compatible PostgreSQL instances, appropriate dump/restore tools can be used. Across different DBMSs, use intermediate formats or migration tools with type mapping.

Order loads to satisfy foreign keys, or load first and then validate/enable constraints in a controlled plan. Log checkpoints and errors per batch.

### 16.4. Validate

Compare:

- Per-table row counts.
- Checksums by key or batch.
- Primary/foreign keys and unique constraints.
- NULLs, decimals, timestamps, Unicode.
- Next sequence values.
- Representative JOIN queries and reports.
- Access permissions and auditing.
- Latency of critical queries.

### 16.5. Test the Application on the Target

Point a test application instance to the target using dedicated credentials. Run read/write tests on synthetic data checking transactions, rollbacks, retries, and concurrency. When comparing source/target outputs, use identical inputs and control data timestamps.

### 16.6. Rehearse Cutover

During a drill, simulate freezing writes, applying final deltas, switching endpoints, and running smoke tests. Time every step, verify success criteria, note errors to fix, and determine rollback decision thresholds.

Never execute a real cutover without organizational sign-off and runbooks.

## 17. Common Mistakes

| Mistake | Why Insufficient or Dangerous | Better Practice |
|---|---|---|
| "Exporting CSV means portability." | CSV drops schemas, logic, permissions, and transactions | Evaluate the full stack |
| "Standard SQL means no lock-in." | Extensions, procedures, IAM, backups, and contracts can still lock you in | Inventory by layer |
| "Just swap the connection string." | Schemas, SQL, drivers, permissions, and semantics may differ | Migrate and test end-to-end |
| "Matching row counts mean right data." | Contents and relationships can still be wrong | Use checksums, constraints, and business invariants |
| "CDC migrates everything." | CDC often omits DDL, permissions, and all logic | Plan separate object migrations |
| "Dual write is just calling two DBs." | One can commit while the other fails | Use idempotency, outbox, or designed replication |
| "Rollback just points back to source." | Target may have accepted new writes | Sync backward or plan forward-fix |
| "Temporal/sequences/indexes port identically." | Semantics and features depend on the DBMS | Map and test feature by feature |
| "Source backups are enough." | May not restore onto the target system | Rehearse restores and validate |
| "Staging can use real data for speed." | Can expand exposure of sensitive data | Use synthetic data or approved masking |
| "Delete the source right after cutover." | Loses rollback window and reconciliation evidence | Keep read-only for an approved duration |
| "Assess portability once and forget it." | Schemas, features, and contracts evolve | Run periodic export/restore drills |

## 18. Portability and Migration Readiness Checklist

Before selecting a solution or starting a migration:

- [ ] Inventoried data, schemas, objects, and dependencies.
- [ ] Defined portability goals and acceptable lock-in levels.
- [ ] Documented export formats and extraction procedures.
- [ ] Checked egress fees, limits, durations, and terms.
- [ ] Mapped schemas across data types, collations, timezones, NULLs, and precisions.
- [ ] Inventoried stored procedures, triggers, extensions, indexes, and proprietary features.
- [ ] Planned transition for applications, drivers, connection pools, secrets, and IAM.
- [ ] Planned transition for ETL, CDC, BI, search, workers, and consumers.
- [ ] Defined downtime, RPO, RTO, and authoritative sources of truth.
- [ ] Chosen big bang, phased, CDC, or dual-run strategy.
- [ ] Prepared trial migrations and suitable test data.
- [ ] Prepared row count, checksum, constraint, and business invariant validation.
- [ ] Prepared performance and concurrency tests.
- [ ] Prepared cutover checklist, decision-maker, and rollback criteria.
- [ ] Tested backup restores and recoverability.
- [ ] Planned protection of export files, encryption keys, and secrets.
- [ ] Approved retention window, decommissioning, and deletion of old source.
- [ ] Prepared runbooks, training, and operational owners for the target system.

## 19. Self-Check Exercises

**Question 1.** What is data portability? Why can it not be defined merely as downloading CSVs?

**Question 2.** At which layers besides raw data can vendor lock-in appear?

**Question 3.** Name three benefits that might lead an organization to accept intentional vendor lock-in.

**Question 4.** Compare CSV, JSON, SQL dump, and Parquet by intended use.

**Question 5.** Why do open standards not guarantee identical behavior across all DBMSs?

**Question 6.** List at least six object groups to inventory before migration.

**Question 7.** Why must timezones, collations, NULLs, and decimals be checked when changing DBMSs?

**Question 8.** Compare big bang migration and phased migration.

**Question 9.** How does snapshot + CDC reduce downtime? What must be controlled?

**Question 10.** Why do dual writes to two databases not automatically guarantee consistency?

**Question 11.** Distinguish RPO and RTO in a migration plan.

**Question 12.** List four ways to validate data post-migration beyond row counts.

**Question 13.** Why must sequences/identities be checked after loading data?

**Question 14.** Why is changing the connection string insufficient to move an application to a new DBMS?

**Question 15.** When can rolling back by pointing the endpoint back to the source cause data loss?

**Question 16.** How does expand-and-contract make schema migrations safer?

**Question 17.** Name dependencies that can be missed if you only migrate tables and data.

**Question 18.** Why must export files and encryption keys be protected during migration?

**Question 19.** Why should the source not be deleted immediately after cutover?

**Question 20.** Propose a short migration plan for a system with a large database that must keep accepting transactions during most of the transition.

### Suggested Answers

1. The ability to extract, transform, and use data in another system with acceptable loss/effort; CSV drops logic, constraints, permissions, transactions, and much metadata.
2. SQL/logic, DBMS features, drivers/APIs, infrastructure, IAM, backups, monitoring, integrations, contracts, skills, and processes.
3. Faster deployment, reduced operational toil, and features/performance/availability difficult to build in-house.
4. CSV for flat tables; JSON for documents/APIs; SQL dumps for schema+data in compatible DBMSs; Parquet for analytics and large-scale columnar data.
5. Standards contain optional parts, differing implementations, and extensions; versions and configurations also alter semantics.
6. Databases/schemas/tables, constraints/indexes/views, procedures/triggers/extensions, apps/drivers, workers/ETL/BI, backups/IAM/monitoring, contracts, and business requirements.
7. Because they affect comparisons, sorting, conversions, precision, and query results; data can collide or change meaning.
8. Big bang switches in one window with concentrated downtime; phased moves piece by piece yet must manage parallel data and integration flows.
9. Loads initial snapshot then applies change streams until lag is low; requires managing checkpoints, ordering, duplicates, schema evolution, and final cutover.
10. One transaction can succeed in one DB and fail in the other; requires idempotency, outbox, replication, or tested coordination.
11. RPO is maximum acceptable data loss; RTO is target time to restore the service.
12. Batch checksums/hashes, foreign key/orphan checks, NULL/duplicate checks, business invariants, representative queries, sequences, and performance.
13. So new IDs do not collide with or fall below loaded IDs, avoiding post-cutover insert errors.
14. Drivers, SQL, schemas, transactions, permissions, secrets, connection pools, and consumers can differ.
15. When the target has accepted new writes not synced back to the source; switching endpoints abandons transactions present only on the target.
16. Adds compatible new structures, backfills, switches the application, stops using old structures, and drops them only after the rollback window.
17. Triggers, procedures, sequences, extensions, roles, IAM, backups, CDC, ETL, BI, search, workers, monitoring, and contracts.
18. Export files can hold the entire dataset; keys and secrets govern decryption and access control.
19. Time is needed for reconciliation, stabilization, rollback, and retention compliance; deleting early destroys the fallback path.
20. Inventory and map; build target; trial with synthetic data; snapshot + CDC; validate; rehearse cutover; briefly freeze source writes; apply final delta; switch traffic; monitor; keep source read-only during rollback window.

## Key Takeaways

- **Data portability** is the ability to move data and continue using it in another system; **vendor lock-in** can exist across schemas, logic, APIs, infrastructure, security, integrations, contracts, and skills.
- CSV/JSON/SQL dump/Parquet serve different purposes; no format preserves full DBMS semantics automatically.
- Inventory schemas, SQL, triggers, procedures, indexes, drivers, IAM, backups, consumers, and business requirements before choosing an approach.
- Choose big bang, phased, snapshot + CDC, or dual run based on data size, write rate, downtime tolerance, and operational capability.
- Migrations must verify row counts, checksums, constraints, business invariants, sequences, queries, performance, and permissions.
- Rollback requires a plan for post-cutover data; simply flipping endpoints can lose transactions.
- Reduce lock-in via appropriate standards, targeted abstractions, documented dependencies, and periodic export/restore drills.
