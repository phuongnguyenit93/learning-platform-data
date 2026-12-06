# Protecting Real Data When Reproducing Bugs and Load Testing

A real database copy can reproduce a bug quickly, yet also moves names, emails, transactions, tokens, or user content into environments with different access controls and retention rules. SQL logs, heap dumps, traces, and load reports can create even more copies without the development team realizing it.

This lesson belongs to the **Operations** chapter of the **MYBATIS** module. The goal is to preserve enough characteristics to reproduce binding bugs, dynamic SQL, `resultMap`s, TypeHandlers, transactions, and performance behavior while minimizing real data brought into tests. A sound test must be technically accurate and have a clear data lifecycle.

## 1. Start from What Needs Reproducing, Not a Full Copy

Before pulling data, state the hypothesis:

| Issue | Characteristics Usually Needed | Usually Not Needed |
| --- | --- | --- |
| Wrong parameter/property name | Mapper signature, object structure, SQL branches | Real user identities |
| TypeHandler failure on a value | Type, format, and triggering characteristics | Entire profile containing that value |
| Unique/foreign key violation | Relevant relationships and constraints | Entire business tables |
| N+1 | Object counts and relationship cardinality | Real personal content |
| Bad execution plan | Scale, distribution, selectivity, bind types | Original identities if replaceable with matching traits |
| Batch/transaction bug | Operation order, flush/commit boundaries, race conditions | Payloads outside the failing slice |

If `#{userName}` fails while Java only has `name`, dummy data usually suffices. If the bug depends on a particular Unicode string or JSON structure, construct a minimal equivalent value rather than copying the entire record.

Only increase data fidelity when minimal tests fail to reproduce the symptom and there is evidence of which missing trait matters.

## 2. Order of Data Selection

A practical order:

1. Small synthetic fixtures for correctness.
2. Distribution-matched synthetic data for performance.
3. Transformed/minimized samples from real data when traits are hard to simulate.
4. Real data in an appropriately designed environment only when specific unresolved needs remain.

Not every anonymization removes identifiability. Replacing names while keeping dates of birth, locations, free-form text, and transaction histories can still make an individual recognizable.

Nor should a read replica be treated as a test environment merely because it is not the primary. It still holds full real data, serves business workloads, and exposes sensitive access.

## 3. Classify Data and Where It Can Surface

Data requiring attention does not live solely in obviously named columns like `password` or `email`.

| Location | Examples to Inspect |
| --- | --- |
| Structured tables and columns | Personal details, accounts, financial data |
| JSON/free-form text | Tokens, addresses, message contents, embedded payloads |
| URLs/headers | Credentials, session IDs, query parameters |
| SQL logs/exceptions | Bind values, details of constraint-violating rows |
| Trace/metric labels | User IDs, SQL literals, payloads |
| Dumps/snapshots | Heap dumps, core dumps, disk copies, backups |
| Test artifacts | CSV files, screenshots, reports, exports |
| Caches/queues | Serialized objects, messages, or keys carrying data |

A JDBC error can embed data values into exception messages even when SQL uses placeholders. Thus, disabling parameter logging alone does not close all leakage paths.

Inventory test outputs as well, not only input data loads.

## 4. Data Transformation Must Preserve Technical Contracts Under Test

Replacing every email with the same string can cause widespread unique constraint failures. Giving every tenant the same row count can lose the data skew causing bad execution plans. Dropping child relationships renders an N+1 test unrepresentative.

Characteristics to explicitly decide whether to preserve or replace:

- Column types, length limits, and value domains.
- Uniqueness and foreign key relationships.
- Tenant and access-control boundaries.
- Null rates, empty strings, and boundary values.
- Relationship cardinality and data skew.
- Ordering, time ranges, and cross-column correlations.
- Row width, large payloads, and size distributions.
- Unicode, collation, and comparison rules relevant to the bug.

Intentional transformation means documenting which traits are preserved. Do not call a dataset "production-like" merely because it has the same row count.

## 5. Preserve Links Without Reusing Original Identities

When replacing IDs, the same entity referenced across multiple tables must map consistently.

```text
original customer.id
  -> replacement customer.id
  -> matching replacement purchase_order.customer_id
```

If IDs are unique only within a tenant, the mapping key must include tenant alongside ID. Do not merge two customers from different tenants just because they share the same numeric ID.

Approaches include generating synthetic IDs with a managed mapping table, tokenization, or keyed functions suited to the need. Which to choose depends on whether reversal is needed, which datasets require cross-linking, and who may hold secrets/mappings.

Do not assume an unkeyed hash of email or phone number is safe anonymization. Input domains can be guessable, and common values can be probed. Keyed mechanisms still require key management, usage scoping, and linkability controls; they do not automatically make all remaining attributes non-sensitive.

If using deterministic mapping for tests, limit the scope of determinism to the specific purpose. Reusing the same tokens across too many datasets increases cross-dataset linkability beyond testing needs.

## 6. Synthetic Data Must Describe the Workload

An illustrative fixture configuration:

```yaml
datasetId: order-search-synthetic-v1
seed: 20261128
tenantCount: 20
orderCount: 200000
shape:
  tenantDistribution: skewed
  statusDistribution: mixed
  lineCountPerOrder: varied
  nullableNoteRate: controlled
  largePayloadCases: included
```

This describes an application data generator, not a built-in MyBatis configuration. Define concrete values for terms like `skewed`, `varied`, or ratios per test; those words do not generate distributions on their own.

Seeds and generator versions make datasets reproducible. A manifest should also record schema/migration version, actual row counts, invariants, and which test scopes the dataset supports.

For synthetic identities, use example-reserved domains like `user-000001@example.invalid`. Do not generate random email addresses or phone numbers assuming they do not belong to real people. For messaging/payment integrations, use sandbox values and mechanisms supported by those systems.

Data needed to expose bugs can be synthesized with full complexity: Unicode names, long strings, escape characters, nested JSON, or numeric edge values. They do not need to be attached to a real profile.

## 7. Extract Samples from Real Data Only for Specific Needs

If a sample from real data is necessary, define upfront:

- Exact tables/columns and time range actually required.
- Which relationships must stay intact for sample validity.
- Which data must be transformed or dropped.
- Target environment, authorized users, and retention window.
- Manifest and verification checks confirming transformations completed.

Do not pull everything intending to "mask it later" if raw data passes through personal laptops, shared folders, or unmanaged logs.

Samples should cover triggering data without arbitrary scope creep. For a JOIN bug, extracting involved entities and relationships may suffice; for statistics/plan issues, small samples may lose representativeness, in which case synthesizing volume and distribution should be considered.

After transformation, verify constraints, relationships, and counts. Inspect free-form columns, JSON, and embedded payloads too, rather than verifying only easily recognized columns changed.

## 8. Isolate Environments and Block Real Side Effects

A test database with transformed data can still trigger live external systems if integration configs stay intact.

Verify all paths:

```text
test application
  -> test datasource
  -> email/SMS sandbox or sink
  -> payment sandbox
  -> test storage/queues
  -> test webhooks and background jobs
```

Appropriate safeguards include dedicated credentials, least-privilege permissions, network restrictions, mock endpoints, and disabling schedulers outside test scope.

Do not look only at the profile name `test`. Inspect MyBatis's actual datasources/factories, connection targets, and routing configs. With multiple datasources, a secondary mapper might still point elsewhere.

Renaming real data does not make real credentials into test credentials. Tokens, cookies, API keys, and secrets must be handled separately; normally they do not belong in fixtures at all.

## 9. Checks Before Running a Load Test

A safe, reproducible manifest should specify:

| Item | Example Information Needed |
| --- | --- |
| Goal | Endpoint/statement and hypothesis to test |
| Target | Verified database/datasource label and environment |
| Data | Dataset ID, generator/version, row counts, and traits |
| Workload | Read/write ratio, concurrency, rate, and duration |
| Limits | Resource budgets, task counts, and stop conditions |
| Outputs | Metrics, traces/logs collected, storage location, and retention |
| Cleanup | Data/tasks requiring teardown after the test |

Target configurations must be verified along the real execution path. A correctly named environment variable unbound to a custom datasource does not guarantee the application goes to the right destination.

For write tests, define atomicity and newly created/updated data. With batches, separate flush and commit; do not rely solely on an application error to conclude no changes occurred.

## 10. Read-Only and Rollback Do Not Eliminate All Risk

Even a read operation can:

- Generate CPU/I/O load or hold connections for long periods.
- Wait on or impact shared resources per database mechanics.
- Read and emit sensitive data into logs/reports.
- Invoke expressions/functions with notable side effects.

`EXPLAIN ANALYZE` actually executes the statement per database semantics. Do not treat it as a preview-only mode for arbitrary SQL. On DML, it performs writes as well.

Transaction rollback does not mean all effects revert. Sequences, triggers, or external side effects can behave differently. `@Transactional(readOnly = true)` is neither an anonymization mechanism nor a network sandbox.

Hence environment protection relies on multiple layers: minimal data, right targets, proper privileges, bounded workloads, and controlled side effects.

## 11. Collect Just-Enough Logs and Traces for MyBatis

Reproducing dynamic SQL bugs usually needs:

```text
statementId
SQL shape with placeholders
branch presence/absence
collection sizes
relevant Java/JDBC types
SQLState/vendor code if present
trace ID and failure phase
```

Full bind values are not always required. For example, "ids has 0 elements" suffices to explain an `IN` clause missing elements; the actual ID identities contribute nothing to that bug.

MyBatis DEBUG can log parameters and TRACE can log individual rows. Limit namespaces/statements and use suitable test data before enabling detail.

Mapping errors may need one special value. Prefer constructing a minimal equivalent value or capturing one sanitized field as needed; avoid printing whole objects containing unrelated data.

In metrics, do not use user data or SQL with literals as labels. Doing so both risks leaking information and creates massive cardinality.

## 12. Dumps and Profilers Also Contain Data

Heap dumps can hold parameter objects, query results, tokens, and caches. A performance diagnostic file is not automatically harmless data.

When collection is necessary:

- Prefer lower-exposure evidence if it still answers the question.
- Limit timing and scope.
- Store in locations with appropriate access control.
- Document who or which mechanisms may access it.
- Inspect before sharing outside the intended environment.
- Enforce retention limits and deletion/revocation steps per procedure.

Aggregated reports must also be reviewed separately. Dashboard screenshots, stack trace snippets, and "failing row" examples can carry real values even when raw dump files are not shared.

Do not commit dumps or data exports into repositories merely for convenient reproduction. Minimized fixtures and manifests are usually better suited for long-term team sharing.

## 13. Preserve Representativeness When Measuring Performance

Data protection and measurement accuracy must be designed together.

Common transformation mistakes:

| Transformation | How It Can Skew Measurements |
| --- | --- |
| Every string is very short | Shrinks bandwidth, memory, and conversion cost |
| Every tenant has equal data volume | Loses skew driving plan/latency differences |
| Equal ratios across all statuses | Alters predicate selectivity |
| Removing most collections | Hides N+1 or JOIN row multiplication |
| Collapsing timestamps to one value | Alters pagination, index range scans, and statistics |
| Reusing a single replacement value | Causes duplicates or unrealistic distributions |

Original values do not need to be retained to preserve these traits. Synthetic data can be generated matching aggregated distributions and correlations at an appropriate level.

After generating data, check row counts, distributions, relationships, row widths, and query plans. Only when key factors match should results be used to infer production workload behavior within stated bounds.

## 14. If Measurement Must Occur on a Serving System

Some issues surface only under real traffic and infrastructure. When measuring in a serving environment, enforce scope and bounds per the system's operational procedures.

Items to define include:

- Dedicated canary data and accounts.
- Specific read/write workloads and potential effects.
- Budgets for concurrency, connections, CPU/I/O, and duration.
- Stop conditions based on latency, errors, or user impact.
- Ways to distinguish test traffic from live traffic.
- Monitoring and cleanup/reconciliation mechanisms.

Do not assume a task with "only a few queries" is light if it scans large tables or triggers N+1. Do not let load-tool auto-retries push traffic above budgeted levels when the server slows down.

Testing against replicas or read-only accounts still needs budgets because they share resources and contain real data.

## 15. Closing a Test Is Also an Engineering Step

After obtaining results:

1. Stop test traffic, workers, and schedulers.
2. Restore temporary logging/tracing levels.
3. Revoke temporary credentials/permissions or resources per granted scope.
4. Confirm canary/test-write data is cleaned up or reconciled properly.
5. Handle exports, dumps, caches, logs, and reports according to retention schedules.
6. Save shareable synthetic fixtures, manifests, and conclusions.
7. Confirm no processes continue reading/writing after the test ends.

Deleting one CSV file does not prove all copies vanished. Account for temp storage, CI artifacts, backups, log collection systems, and every location the workflow actually touched.

Do not record "fully anonymized" or "all deleted" when evidence covers only part of the chain. Report the exact verified scope and what remains governed by retention policies.

## 16. Practical Checklist

- Reproduction hypothesis is clear and minimal data was tested first.
- Fixtures preserve required types, constraints, relationships, and distributions.
- Identities, credentials, and sensitive contents are handled per purpose.
- Datasources/factories and actual integrations point to the right environment.
- Logs/traces/dumps/reports remain within permitted data scope.
- Load tests have budgets, stop conditions, and reliable measurements.
- Written data and transaction outcomes have verification/reconciliation paths.
- Test closure covers resource cleanup and handling all data copies.

Good reproduction preserves the exact traits triggering a bug or load without requiring original identities and contents. With MyBatis, datasets designed alongside SQL, mappings, and transaction boundaries enable evidence-based investigation while reducing the need to copy real data.