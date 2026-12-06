# Testing at Production-Representative Data Scale

A schema change may run fine on a few hundred records yet fail on hundreds of millions of records. A query may be fast in a test environment yet become severely slow when a table has skewed distributions, large tenants, or hot keys. A backfill process may finish on a small dataset yet lock tables, spike replication lag, or exhaust connections in production.

Therefore, testing data changes requires datasets whose scale and characteristics resemble production. **Representative data** does not mean merely matching row count. It must reflect traits that influence system behavior: value distribution, cardinality, table relationships, null ratios, rare anomalies, large tenants, legacy records, payload sizes, update rates, and growth speed.

**Testing at production-representative data scale** is the process of verifying data changes, queries, migrations, imports/exports, backfills, cleanups, or batch operations on a dataset whose traits and scale are close enough to production workloads that results have predictive value. Testing must simultaneously evaluate correctness, performance, scalability, data safety, and impact on active services.

In the DevOps Reliability Operations module, this activity supports pre-release operational readiness assessment. Results must show that the change preserves invariants, stays within latency and capacity budgets, avoids unbounded locks or backlogs, pauses/resumes safely, and has an adequate recovery plan. This is key evidence in an Operational Readiness Review (ORR).

## 1. Why Data Scale and Shape Change Test Outcomes

Production data can differ from development data in both volume and shape. Small datasets typically miss cases that emerge only after years of accumulation or high user scale.

Common discrepancies include:

- Production tables have hundreds of millions of rows, while test tables have only a few thousand.
- Most requests concentrate on a handful of tenants or popular keys.
- Certain records carry abnormally large payloads or many nested child elements.
- Legacy records carry older schema versions, missing fields, or values that no longer follow current conventions.
- Table relationships have deep hierarchies, high fan-out of child records, or many cross-links.
- Significant proportions of records are soft-deleted, archived, expired, or in transitional states.
- Data is skewed: some customers have millions of transactions while most have only a few.
- Production queries execute concurrently alongside backups, reports, CDC, replication, or background jobs.

### Example: Order Lookup Query

A query filtering orders by tenant and timestamp may run fast on a balanced test dataset where each tenant has roughly 100 orders. In production, a large tenant holds 40 million orders, many sharing the same creation date and dominant status. The database planner may choose a different execution plan, scan far more pages, or hit index contention.

Testing only with small data can falsely conclude that existing indexes suffice. Representative data must model tenant distribution, temporal concentration, status ratios, and per-tenant volume.

### Small-Data Testing Still Has Value, for Different Questions

Small datasets work well for basic logic, schema validation, API contracts, and functional cases. They cannot establish large-scale performance, lock contention, memory pressure, query plans, backfill throughput, or restore times.

Identify the specific questions each test level answers. Never use unit tests or small-dataset integration tests as capacity proof for bulk production operations.

## 2. Identifying Traits That Make Data Representative

Before building a dataset, understand how the system uses data. Not every table requires the exact same sampling ratio; prioritize traits influencing the flow under test.

### Dimensions to Consider

| Data Dimension | What to Model | Potential Impact |
|---|---|---|
| Volume | Total rows, table size, index size, and file sizes | Scan duration, storage, backup, and restore |
| Cardinality | Number of distinct values in a column | Selectivity, index usage, and query plans |
| Distribution | Frequency distribution of values | Filter selectivity and workload skew |
| Skew / hot keys | Certain keys or tenants dominating activity | Contention, partition imbalance, and hotspots |
| Null / missing | Proportion of null, missing, or defaulted fields | Fallback logic, validation, and index behavior |
| Data shape | Size, depth, and count of nested elements | Serialization, memory, CPU, and network |
| Relationships | Child record counts, foreign key depth, and associations | Join cost, cascades, and integrity |
| Temporal distribution | Data age, clustering by day/month/season | Partition pruning, retention, and time-range queries |
| State distribution | Proportions of pending, active, archived, deleted states | Filter selectivity and branching logic |
| Write pattern | Ratios of insert/update/delete and batch sizes | Locks, log volume, replication, and index maintenance |
| Tenant distribution | Number of tenants and disparity in size | Isolation, fairness, and noisy neighbors |
| Growth | Rate of row, storage, and index expansion | Capacity forecasting and limit-crossing timing |

### Volume Is More Than Row Count

Two 10-million-row tables can differ several-fold in physical size depending on payloads, text, JSON, blobs, or index count. Measure:

- Row counts and total data size.
- Index size and index-to-table ratio.
- Median and tail record sizes.
- Partition counts and per-partition distribution.
- Generated transaction log, WAL, or binlog volume.
- Backup/snapshot sizes and bytes transferred during restore.

For file or object stores, account for object count, size distribution, prefixes, metadata, and small-object ratios. One million 1 KB files create very different overhead than one thousand 1 GB files.

### Cardinality and Selectivity

Cardinality is the count of distinct values for an attribute. Selectivity describes how much a filter narrows the dataset. Both drive whether the database chooses an index, scan, or join strategy.

For example, a `status` column with five values has low cardinality, whereas `customer_id` may have millions of distinct values. An index on `status` may or may not help depending on real distribution, counts per status, and combined predicates.

Test sets must reflect cardinality and correlations across columns. If `status` and `created_at` correlate strongly in production yet are generated independently at random in test, the query planner may pick different plans.

### Skew and Hot Keys

Data is rarely uniformly distributed. A giant tenant, top-selling item, or heavily written partition can create hotspots.

Model:

- The largest tenant and the tier of large tenants.
- Top keys generating a disproportionate share of requests or writes.
- Partitions with uneven row counts and update rates.
- Entities with unusually high child record fan-out.
- Traffic bursts concentrated on specific keys rather than uniform load increases.

Splitting data evenly across tenants can hide contention and noisy-neighbor issues in production.

## 3. Building a Production Data Profile

A **data profile** describes data shape and distribution without necessarily containing sensitive values. It serves as the blueprint for generating synthetic data or selecting safe samples.

Profiles should be built within approved access boundaries using aggregate statistics, metadata, or read-only queries. Copying raw personal data is unnecessary simply to learn counts, distributions, or field lengths.

### Information to Collect

- Row counts by table, partition, tenant, and time window.
- Total table, index, object, and log sizes.
- Min, max, median, and percentiles for numeric fields and sizes.
- Rates of null, empty, missing, and default values.
- Cardinality and frequencies of common values.
- Proportions by business status.
- Child record counts per parent.
- Relationship depth or aggregate size distribution.
- Insert, update, delete rates and growth trends.
- Query frequencies by route or operation group.
- Top tenants/keys by data volume and activity.
- Legacy data, archived data, and lingering schema versions.

### Example Data Profile

| Attribute | Illustrative Production Profile | What Test Dataset Must Reflect |
|---|---|---|
| Orders | 120 million rows | Close to scale, or documented rationale if scaled down |
| Tenants | 18,000 tenants | Small, medium, and a tier of very large tenants |
| Orders per tenant | Median 900, p99 1.2 million | Preserve skew rather than uniform split |
| Status | 70% completed, 18% pending, 8% cancelled, 4% other | Match realistic status mix |
| Created date | 24 months, weekend peaks | Model temporal clustering |
| Order items | Median 2, p99 35 | Include single-line and multi-line orders |
| Optional fields | 12% null note field | Keep similar null ratio |
| Payload size | p95 8 KB, with larger outliers | Include large-payload tail |

These numbers are purely illustrative. Real profiles require source, collection timestamp, scope, and validator sign-off. When using synthetic data, confirm that correlations among critical attributes are preserved.

### Profiles Must Match the Target Workload

Not every column needs full modeling if a test targets a specific operation. However, preserve every attribute affecting queries, serialization, locks, indexes, memory, or business outcomes for that operation.

Examples:

- Testing an order lookup index needs cardinality, skew, temporal distribution, and query predicates.
- Testing a data-type migration needs boundary values, nulls, legacy formats, and malformed records.
- Testing expired-data deletion needs age distribution, partitions, and batch row counts.
- Testing export jobs needs payload size, row count, encoding, and file write speeds.
- Testing backfills needs concurrent update rates, replication, and transaction logs.

## 4. Choosing Safe Dataset Generation Methods

There are multiple ways to build representative datasets. Selection depends on data sensitivity, test goals, relationship fidelity, and security requirements.

### Synthetic Data

Synthetic data is generated from defined schemas, rules, and distributions without directly copying production personal records.

Advantages:

- Generates large, repeatable datasets at scale.
- Explicitly injects edge cases, errors, and rare anomalies.
- Keeps real personal data out of test environments when generators are properly designed.
- Can synthesize large tenants, hot keys, oversized payloads, and rare states on demand.

Limitations:

- Easily loses correlations across fields.
- Simple generators produce uniform distributions missing skew.
- May miss historical bugs or legacy format quirks.
- Complex relationships and constraints require careful modeling.

Generators must record seeds, versions, and configurations for reproducibility. Compare the output profile against the reference profile—not just total row counts.

### Anonymized or Transformed Production Data

When synthetic generation fails to capture complex shapes and correlations, organizations may use masked or tokenized copies under an approved security process.

Ensure:

- Sensitive fields are identified and data classified before copying.
- Masking or tokenization is applied consistently across tables.
- Sensitive values cannot be reversed from the test copy without approved mechanisms and authority.
- Inferred attributes, quasi-identifiers, and re-identifiable combinations are protected.
- Credentials, tokens, keys, emails, phones, and production endpoints are removed or replaced.
- Access permissions, retention periods, and export capabilities are restricted.
- Post-masking verification and audits are executed.
- Data, legal, and contractual policies are respected.

Simply replacing names or emails does not guarantee safety. Birthdates, addresses, transaction histories, or attribute combinations can re-identify individuals. Apply suitable masking techniques and assess re-identification risk.

### Sampling from Production

Sampling reduces storage size but easily breaks distributions and relationships. Randomly sampling 1% of rows can miss giant tenants, rare events, or deep parent-child chains.

A sampling method must specify:

- Sampling unit: row, tenant, account, aggregate, time window, or partition.
- How parent/child relationships and foreign keys are preserved.
- How rare value groups or boundary records are retained.
- How skew and hot keys are preserved.
- How sensitive data is transformed.
- How the sampled profile is verified afterward.
- Which conclusions cannot be drawn from the sample.

For large-scale tests, synthetic expansion can scale up a masked sample while preserving meaningful logic and distributions.

### Combining Multiple Sources

An effective dataset often combines:

- Synthetic data for volume and edge cases.
- Masked samples for distributions, correlations, and historical data.
- Hand-crafted small fixtures for critical business scenarios.
- Specialized datasets for errors, nulls, duplicates, out-of-order records, or legacy schema versions.

Each source needs documented provenance, an owner, and a retention policy.

## 5. Protecting Data When Creating and Using Datasets

Testing with representative data does not mean copying full production data everywhere. Moving data introduces security and compliance risk.

### Safety Principles

- Collect only attributes needed for testing objectives.
- Prefer aggregate statistics or synthetic data.
- Mask sensitive data before it enters test environments.
- Never copy secrets, credentials, access tokens, private keys, or active sessions.
- Isolate test networks and identities from production.
- Use sandbox accounts and mocked endpoints for external providers.
- Encrypt data in transit and at rest.
- Restrict read permissions, export rights, and dataset lifetimes.
- Audit dataset creation, copying, access, and deletion.
- Follow an explicit cleanup process once testing ends.

### Preventing Accidental Connections to Production

Performance test environments can generate massive load or run updates over millions of rows. Verify:

- Connection strings and DNS point strictly to test environments.
- IAM roles hold no write permissions in production.
- Payment, email, SMS, and webhook integrations target sandboxes or mocks.
- Buckets, queues, topics, and databases use isolated namespaces.
- Secrets and certificates belong solely to test environments.
- Egress policies block unauthorized connections.
- Pipelines display the target environment clearly before execution.

For destructive operations, use test accounts, reproducible datasets, and explicit stop conditions. Never run tests against a production copy that remains connected to live external providers without safeguards.

## 6. Preserving Relationships and Dataset Integrity

A dataset with matching row counts but broken relationships does not represent production. For example, sampling orders randomly without their matching customers leaves dangling foreign keys and alters join results.

Preserve:

- Primary keys and foreign keys.
- One-to-many, many-to-many, and business sequence ordering.
- Aggregate boundaries.
- Unique constraints and natural keys.
- Valid state machine transitions.
- Timestamps and event ordering.
- Tenant isolation and tenant-owned data links.
- Partition keys and shard placement.
- Related tables referencing the same entity.

### Generating Data in Dependency Order

A common order generates parents before children:

1. Tenants, accounts, or customers.
2. Products, catalogs, or reference data.
3. Orders or root aggregates.
4. Order items, payments, and reservations.
5. Events, audit records, and projections.
6. Search indexes, caches, or analytics fixtures.

Exact order depends on schema and tooling. Circular dependencies or event-sourced data may require staging tables, deferred constraints, or specialized import pipelines.

### Integrity Checks

After generating the dataset, verify:

- Row counts per table and partition.
- Orphan record count.
- Duplicates on keys expected to be unique.
- Values outside valid domains.
- Invalid state machine transitions.
- Implausible or out-of-order timestamps.
- Cross-tenant data leaks.
- Mismatched quantity or monetary sums.
- Null rates and distribution skew relative to the target profile.

Illustrative verification queries:

~~~sql
-- Find orders without matching customers
SELECT COUNT(*) AS orphan_orders
FROM orders o
LEFT JOIN customers c ON c.id = o.customer_id
WHERE c.id IS NULL;

-- Check duplicate business keys
SELECT tenant_id, external_reference, COUNT(*) AS duplicate_count
FROM orders
GROUP BY tenant_id, external_reference
HAVING COUNT(*) > 1;

-- Count records by status
SELECT status, COUNT(*) AS row_count
FROM orders
GROUP BY status;
~~~

These queries are illustrative examples. Adapt table names, columns, and constraints to the actual schema. Never run heavy profiling queries against production without impact assessment and approval.

## 7. Simulating Production-Like Workloads

The dataset is only half the test. Systems also need workloads reflecting how users and jobs actually read, write, and process data.

### Workload Profile Components

- Read/write/delete mix.
- Distribution across endpoints or query types.
- Arrival rates and concurrency.
- Bursts and peak windows.
- Request share targeting hot tenants or hot keys.
- Request and response payload sizes.
- Cache hit/miss ratios.
- Joins, sorts, aggregations, and pagination patterns.
- Batch sizes and worker counts.
- Retry, timeout, and duplicate event rates.
- Concurrent background tasks: backups, CDC, reporting, compaction, and vacuum.
- Test hold duration and repetition cycles.

An 80% read / 20% write workload behaves very differently from an 80% write workload at identical total RPS. Likewise, a 100,000-row batch creates very different locking and log pressure than single-row requests.

### Load Shapes

Do not send constant-rate requests if production experiences bursts, peak hours, or tenant skew. Model:

- Constant arrival rates to measure sustainable throughput.
- Step ramp-ups to locate saturation points.
- Short bursts to verify queues and autoscaling.
- Diurnal patterns modeling daily cycles.
- Hot-key workloads to test contention.
- Long-running soaks to uncover leaks or growing backlogs.
- Concurrent background jobs to test resource contention.

### Open-Loop vs. Closed-Loop Load

In closed-loop testing, clients send the next request only after the previous finishes. As the system slows down, send rates drop automatically, masking overload.

In open-loop testing, arrival rates are scheduled independently and do not throttle just because responses slow down. This mirrors external demand better in many systems, though bounds are needed to avoid uncontrolled overload.

Reports must state the load model used and measure offered load, accepted load, completed throughput, and dropped/rejected requests. Reporting only completed throughput can make a system dropping heavy traffic appear stable.

## 8. Testing Data Changes and Migrations at Realistic Scale

Data changes can involve adding columns, altering types, building indexes, backfilling, normalizing, shifting partitions, evolving event schemas, or purging legacy data. Behavior shifts as scale grows.

### Expand-and-Contract Migration

A risk-reducing approach splits schema changes into compatible steps:

1. **Expand:** add new structures while old apps continue functioning.
2. **Dual compatibility:** update apps to read/write compatibly during transition.
3. **Backfill:** populate new data in bounded batches.
4. **Validate:** reconcile counts, values, and invariants.
5. **Switch reads:** shift reads to the new structure once ready.
6. **Stop old writes:** cease legacy writes once all consumers are ready.
7. **Contract:** remove old structures after confirming zero dependent consumers remain.

Each step requires completion criteria, metrics, an owner, and a stop path. Do not drop old columns just because one app version deployed if workers, reports, or consumers are not yet upgraded.

### Backfill Testing

Test backfills against realistic volumes and distributions. Monitor:

- Rows/s or entities/s processed.
- Duration per batch.
- CPU, memory, I/O, and transaction logs.
- Lock waits, deadlocks, and primary workload query latency.
- Replication lag and CDC lag.
- Queue depth and oldest event age.
- Error rates, retries, and reprocessed record counts.
- Pause/resume behavior and checkpoint resumption.
- Total projected runtime across the full dataset.

Oversized batches hold long transactions, bloat logs, and lock rows. Undersized batches create coordination, query, and commit overhead. Benchmark to select appropriate batch sizes and concurrency.

### Idempotency and Resumability

A backfill job can stop mid-run due to deployments, worker crashes, or overload. When restarted, it must neither duplicate writes nor corrupt data.

Define:

- Checkpointing by primary key, partition, or version.
- Predicates selecting unprocessed records.
- Idempotency of transformation logic.
- Handling for concurrently updated records.
- Detection of bad records and routing to retry/dead-letter queues.
- Verification that the entire target range finished.
- Rollback or compensation procedures if needed.

Never rely solely on a positional offset without handling concurrent mutations. If a record changes after the checkpoint passes, backfill may miss it or overwrite newer data.

## 9. Measuring Performance and Service Impact

An operation may finish quickly in isolation yet slow down production-like workloads when running concurrently. Measure both the change's own performance and its collateral impact.

### Metric Groups to Collect

| Group | Metrics |
|---|---|
| Workload | Offered rate, accepted rate, completed throughput, concurrency |
| Latency | Contextual p50, p95, p99, max; query and transaction durations |
| Correctness | Success rate, validation failures, duplicates, missing rows, and mismatches |
| Database | CPU, memory, IOPS, buffer/cache hit ratio, locks, deadlocks, connections |
| Storage | Table/index size, read/write bytes, free space, I/O latency |
| Replication | Replication lag, WAL/binlog generation, replica apply rate |
| Queue/CDC | Depth, consumer lag, oldest event age, retries, and dead-letter counts |
| Application | Heap, GC, thread/worker pools, connection pools, and in-flight requests |
| Network | Throughput, retransmits, packet drops, and egress |
| Migration job | Rows/s, batch duration, checkpoints, retries, and progress |
| Cost | Compute hours, storage growth, I/O, network egress, and service cost |

### Measuring Concurrent Impact

During migration tests, run a representative primary traffic workload concurrently. Compare baseline vs. migration runs across:

- Critical flow p95/p99 latency.
- Error rates and business success rates.
- Completed throughput.
- Lock waits and connection acquisition waits.
- Replication lag and queue age.
- Database CPU/I/O and response times.
- Rejected or timed-out requests.

If a migration finishes quickly yet causes order placement to breach its SLO, it fails operational criteria.

### Before-and-After Performance Assessment

For index or schema changes, compare identical workloads and configurations across:

- Query plans and rows scanned.
- Logical/physical reads.
- CPU and I/O per request.
- Latency percentiles.
- Write amplification and index maintenance overhead.
- Storage growth.
- Locks or contention.
- Backup and restore impact.

Do not inspect only a single faster read query. Adding an index can accelerate reads while slowing writes, expanding storage, and lengthening backups.

## 10. Post-Change Correctness Validation

Strong performance means nothing if the change corrupts data. Every data-change test requires pre- and post-validation.

### Validation Layers

**Structural validation**

- Schema matches target version.
- Constraints, indexes, partitions, and foreign keys exist.
- Data types and nullability match specifications.
- No unexpected consumers still depend on legacy structures.

**Row-level validation**

- Record counts match expectations.
- Values transformed properly.
- No lost or duplicated records.
- Null/default rules applied correctly.
- Timestamps and versions are valid.

**Aggregate validation**

- Total orders, balances, quantities, or business totals match.
- Counts by tenant, status, date, and partition make sense.
- Pre/post differences are explained when business rules change.
- Invariants hold.

**Referential validation**

- No unauthorized orphan records exist.
- Parent-child links are complete.
- Tenant boundaries remain intact.
- Events and projections reference valid entities.

**Behavioral validation**

- APIs and jobs read/write new data cleanly.
- State transitions succeed.
- Reports and downstream consumers reflect accurate data.
- Retries and replays produce no duplicate side effects.
- Rollback or compensation behaves as designed.

### Checksum and Hash Comparisons

Checksums or hashes detect byte-level or content differences between datasets, though they do not automatically prove business validity. When data undergoes legitimate transformation, byte representations differ. Define a canonical representation and compare by keys, versions, aggregates, or business rules.

For instance, comparing order counts and revenue totals by tenant/day catches aggregate drift, while still requiring record-level inspection when mismatches arise.

## 11. Defining Pass Criteria and Stop Thresholds

Define pass criteria before executing tests to avoid subjective interpretation once results arrive.

A criteria set can include:

- Dataset meets target profile for volume, cardinality, skew, relationships, and size.
- Data is synthetic or masked per policy.
- Migration/backfill finishes within the permitted time window.
- No business invariants or constraints are violated.
- Duplicates/missing rows stay within approved bounds.
- Primary workload p95/p99 stays within SLO or degradation budget.
- Locks, replication lag, and queue age remain within bounds.
- Jobs pause/resume safely.
- Checkpoints, logs, and progress evidence exist.
- Cost and storage growth match forecasts.
- Tested rollback/restore or compensation paths exist.

### Stop Thresholds

Abort or pause testing if:

- Isolation of the test target is uncertain.
- Any sign points to unapproved production connectivity.
- Data validation finds severe divergence.
- Primary workload error rate or latency breaches thresholds.
- Locks, replication lag, or queue age grow out of control.
- Storage or transaction logs near exhaustion.
- Backfill creates duplicates or drops records.
- Safe pause/resume fails.
- Dataset contains unmasked sensitive data violating policy.

Exact thresholds must derive from SLOs, RPO/RTO, capacity budgets, and criticality. Document stop authorities and communication channels in the test plan.

## 12. Process for Testing on Representative Data

A practical workflow proceeds as follows:

1. **Define the change and test questions.** State what the migration, query, backfill, import, or cleanup must verify.
2. **Identify business flows and invariants.** Select data, consumers, and outcomes that must not break.
3. **Build the data profile.** Gather volume, distribution, cardinality, skew, nulls, relationships, temporal shape, and growth.
4. **Select dataset method.** Synthetic, masked sample, or hybrid; document provenance and policy.
5. **Validate the dataset.** Check relationships, constraints, profile alignment, and safety.
6. **Prepare a production-like environment.** Match database, storage, network, instances, indexes, and dependencies.
7. **Design the workload.** Request mix, concurrency, arrival rate, batch size, bursts, and background jobs.
8. **Run baseline.** Measure performance and correctness before changes.
9. **Execute the change at representative scale.** Collect progress, resources, locks, lag, errors, and cost.
10. **Run post-change validation.** Check row-level, aggregate, invariants, and downstream states.
11. **Test stop, resume, and recovery.** Exercise pause/resume, retries, rollback, or compensation within scope.
12. **Compare and report.** Contrast baseline with results, noting conditions, limits, and residual risks.
13. **Submit evidence to ORR.** Record owners, decisions, triggers, and production monitoring plans.

~~~mermaid
flowchart TD
    A["Define change and test objectives"] --> B["Build production data profile"]
    B --> C["Create synthetic / masked dataset"]
    C --> D["Verify safety and integrity"]
    D --> E["Prepare production-like environment"]
    E --> F["Run baseline workload"]
    F --> G["Run migration / data change"]
    G --> H["Measure performance and impact"]
    H --> I["Validate data and invariants"]
    I --> J["Test pause / resume / recovery"]
    J --> K["Compare and record ORR evidence"]
~~~

### Sample Test Plan

~~~yaml
data_scale_test:
  change:
    name: order-schema-migration
    owner: commerce-data-team
    release_reference: "change-or-release-id"

  dataset:
    source: synthetic-plus-masked-sample
    target_rows: 120000000
    tenant_count: 18000
    preserve_skew: true
    preserve_relationships: true
    include_legacy_records: true
    privacy_review: approved

  workload:
    read_write_mix:
      read_percent: 80
      write_percent: 20
    arrival_profile: peak-with-bursts
    background_jobs:
      - backup
      - cdc
      - reporting

  acceptance:
    business_invariants: pass
    missing_or_duplicate_records: within-approved-threshold
    primary_workload_slo: pass
    replication_lag: within-budget
    migration_window: within-approved-window
    pause_resume: verified

  safety:
    environment: isolated-performance
    production_write_access: denied
    external_providers: sandbox-or-mocked
    stop_conditions: documented

  evidence:
    baseline_report: "link-to-baseline"
    test_report: "link-to-results"
    validation_report: "link-to-data-checks"
    runbook: "link-to-runbook"
~~~

This template illustrates document structure only. Row counts, workload mixes, mismatch thresholds, and SLO criteria must come from real profiles and requirements; never treat sample values as production commitments.

## 13. Maintaining Reproducibility and Dataset Management

A successful test is useful only if it can be explained and reproduced under equivalent conditions. Manage datasets and generators as versioned test artifacts.

Store:

- Dataset ID and version.
- Generator version, seed, and parameters.
- Target and actual data profiles.
- Data sources, masking methods, and approval references.
- Creation, refresh, and expiration timestamps.
- Schema versions and migration history.
- Workload script versions and test configs.
- Environment specs, resource sizing, and dependency versions.
- Checksums or manifests identifying the dataset.
- Pre-test validation results.
- Cleanup procedures and responsible owners.

### Refreshing Data

Stale datasets lose representativeness as production grows and behavior evolves. Set refresh cadences aligned with change velocity and test goals. Re-run profile comparisons and privacy checks after every refresh.

Never refresh by copying raw production directly into test without masking and approval. A safe refresh pipeline masks data before it leaves protected boundaries, or regenerates synthetic data from aggregate profiles.

### Cleanup and Retention

After testing:

- Delete sensitive datasets or expired test sets per policy.
- Revoke temporary credentials.
- Remove unneeded test snapshots and volumes.
- Purge logs or artifacts containing sensitive payloads per retention policy.
- Retain approved summary results and reports.
- Audit cleanup completion.

## 14. Integrating Results into the Operational Readiness Review

ORR must confirm that data changes were tested at sufficiently representative scale and shape, and that evidence demonstrates the service meets requirements during execution.

Questions to answer:

- Does the dataset reflect volume, cardinality, skew, nulls, relationships, and temporal distribution?
- Is the test data source synthetic or masked per policy?
- Is the test environment isolated from production and live external providers?
- Does the workload reflect read/write mix, concurrency, bursts, and background jobs?
- Are baseline and post-change metrics directly comparable?
- Does the migration/backfill support checkpoints, idempotency, pause/resume, and bad-record handling?
- Are business invariants, row counts, aggregates, and referential integrity verified?
- Do p95/p99, error rates, locks, replication lag, and queue age stay within budget?
- Are storage, transaction log, backup, and restore impacts checked?
- Is a tested rollback, compensation, or recovery plan in place?
- Are datasets, scripts, and results versioned, owned, and retention-bounded?
- Are test assumptions and limitations clearly documented?

Three ORR states can be used:

| Status | Criteria Related to Data Scale Testing |
|---|---|
| **Ready** | Dataset is sufficiently representative; correctness and performance tests pass; operation pauses/resumes safely; evidence and owners are clear |
| **Ready with actions** | Minor scale gaps or untested scenarios exist, covered by mitigations, owners, deadlines, and explicit risk acceptance |
| **Not ready** | Tested only on small unrepresentative data, data mismatches exist, SLO/capacity limits are breached, or controls/recovery are lacking |

If building a full production-scale dataset is impossible, you may use a scale factor or forecast model calibrated by benchmarks. Explicitly mark what was directly measured versus extrapolated, along with the risks of assumptions. Never present a 1% data test as complete proof for 100% scale without justification.

## 15. Example: Testing a Backfill on an Order System

A system holds 120 million orders across 18,000 tenants, and a migration must populate a normalized field to support shipping-status queries. The team plans to run the backfill in production after deploying a compatible version.

### Data Profile and Dataset

The test dataset combines synthetic data with masked samples, preserving:

- Skewed tenant distribution, including a tier of very large tenants.
- Order status ratios and temporal clustering.
- Order-item, payment, and shipment relationships.
- Legacy records on older schema versions.
- Null fields, boundary values, and large payloads.
- Tenants experiencing high concurrent updates.

Before testing, the team checks foreign keys, duplicate keys, row counts, status distributions, and order totals by tenant/day. The dataset contains no raw credentials or personal data.

### Workload and Migration

The team runs a concurrent workload combining order history reads, new order creation, shipping-status updates, and reporting jobs. The backfill iterates in batches by ascending primary key, with checkpoints and concurrency limits. In each batch, the script updates only records lacking the new version and records progress.

Monitored metrics include:

- Rows/s and batch durations.
- p95/p99 latency for read and write APIs.
- Database CPU, I/O, connections, and lock waits.
- Replication lag and transaction log growth.
- Shipping event queue age.
- Retried records and validation errors.

### Outcomes and Decisions

Suppose testing reveals that the largest batch size elevates lock waits and pushes API p99 over budget. The team lowers batch size and concurrency, then re-runs to confirm backfill throughput still finishes inside the allowed window without breaching SLOs.

After migration, the team compares updated rows against eligible rows, inspects the new value distribution, reconciles per-tenant totals, and verifies query plans for the new lookups. Testing also stops a worker mid-run and resumes from checkpoint to verify no skipped or duplicated updates.

ORR reviews the baseline, migration run, validation, pause/resume tests, stop thresholds, owners, and runbook. If tests fail on the largest tenant or fail to prove safe resumption, rollout must be scoped down or deferred until further evidence is provided.

## 16. Common Pitfalls

**Copying only row counts.** Two datasets with identical row counts can differ completely in cardinality, skew, and payloads. Compare data profiles across multiple dimensions.

**Splitting data evenly across tenants.** This hides giant tenants and hotspots. Preserve real skew or design targeted tail scenarios.

**Breaking relationships through random sampling.** Child rows lose parents, events lose order, or foreign keys break. Sample by aggregate or preserve dependencies.

**Concluding performance from small data.** Query plans, indexes, locks, and memory behavior shift with scale. Test at appropriate scale or explicitly document extrapolation limits.

**Using unmasked production data.** This risks exposing sensitive data and credentials. Use synthetic data or approved masking pipelines.

**Measuring only migration duration.** A fast migration that breaks primary API SLOs is still a failure. Run concurrent workloads and measure impact.

**Omitting legacy data.** Legacy records, nulls, old schema versions, and rare states are where migrations most often fail. Include them in the profile.

**Skipping pause/resume tests.** Jobs may succeed in uninterrupted runs yet corrupt state when interrupted. Require checkpoints, idempotency, and resume testing.

**Skipping post-change data validation.** A completed script does not prove zero lost or duplicated records. Run row-level, aggregate, and invariant checks.

**Ignoring background workloads.** Backups, CDC, reporting, and replication compete for shared resources. Model relevant background activity.

**Not versioning datasets and generators.** Results cannot be reproduced or explained when production evolves. Track provenance and versions.

**Skipping test data cleanup.** Datasets and temporary credentials can linger longer than needed. Assign retention policies and cleanup owners.

## Conclusion

Testing at production-representative data scale requires modeling both data size and shape: distributions, cardinality, skew, relationships, states, legacy records, and mutation rates. Datasets must be generated or masked safely, verified for integrity, and paired with realistic workloads covering read/write mixes, concurrency, bursts, and background activity.

A data change is ready only after proving correctness, performance, primary-workload impact, pause/resume capability, and recovery under production-like conditions. Data profiles, test plans, baselines, telemetry, validation, and runbooks must be stored alongside owners and test boundaries. Together, this evidence lets ORR evaluate whether the change can operate safely at production scale.
