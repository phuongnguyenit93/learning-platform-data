# Capturing Timing, Configuration, Queries, and Data to Reproduce Bugs

A Java system using NoSQL receives a report that several bookings were confirmed, yet the search page still shows stale status. An operator finds a **"Query succeeded"** log entry and a screenshot, yet does not know exactly when the request ran, which replica served it, which consistency level applied, which app build handled it, what the full query conditions were, or what version the source record held. On a developer's laptop, the bug refuses to reproduce even though the source code looks identical.

The causes can differ completely: reading a lagging secondary replica, querying an asynchronously updated search index, serving stale cache data, concurrent updates colliding, BSON/JSON types differing from expectations, TTL expiring a record right before a read, a connection timeout after a write already committed, or a configuration change applied to only one subset of pods. **Without solid evidence, engineers easily patch the wrong component or accidentally mask the bug.**

This lesson belongs to **NoSQL Database → Observability and Diagnosis**, focusing on structured evidence collection so you can **reproduce a failure in a controlled way**. It centers on four pillars: **timing**, **configuration and environment**, **queries/operations**, and **data and state**. These must connect through request IDs, trace IDs, deployment revisions, concurrency interleavings, and trustworthy client-to-server telemetry.

> **Principle:** Saying "NoSQL is slow," "reads return wrong data," or "it sometimes times out" is not a reproduction scenario. To reproduce, record **what ran, when, under which version/configuration, with which minimal input and state, what was expected, what actually occurred, and what evidence proves the discrepancy**. Collect data safely: auth secrets, personal data, raw payloads, and internal metadata may only be retained when strictly necessary under access controls and retention limits.

> **Scope:** Examples use Java 21 and common NoSQL databases. Collection/table names, addresses, IDs, versions, and timestamps are illustrative. Exact APIs, query options, read/write consistency modes, and diagnostic tooling vary by engine and driver version; verify against your actual deployment.

## 1. What Does "Reproducible Bug" Mean?

A bug has a reproducible scenario when you can specify:

1. **Preconditions:** starting data, schema/indexes, environment, and permissions.
2. **Actions:** the sequence of requests, queries, writes, timeouts, or failovers under a concrete order or concurrency schedule.
3. **Timing:** timestamps, windows, latencies, event/commit boundaries, and before/after ordering.
4. **Observations:** responses, errors, database/cache/index states, metrics, and traces.
5. **Expected behavior:** the invariant or API contract that should hold.
6. **Actual behavior:** evidence proving the observed outcome violates expectations.
7. **Repeatability:** trial count, occurrence rate, seeds, and conditions causing the bug to appear or vanish.

Reproducing does not require 100% failure on naive re-runs. For rare races, a harness can trigger the failure reliably **under controlled fault or interleaving hooks**, verified with invariant assertions.

### 1.1. Minimum Information to Start Investigating

A useful incident record answers:

| Question | Evidence to Gather |
| --- | --- |
| **When?** | UTC timestamps with clear precision, time window, duration, clock source |
| **Where?** | Service, pod/instance, region, cluster/replica/shard |
| **Which version?** | Commit/build, JDK, driver, engine, schema/index/config revision |
| **What operation?** | API operation, query/write type, filters/sort/projection/consistency |
| **What data?** | Key/tenant scope, field types, version, safely sanitized sample payload |
| **What was expected?** | Contracted output or business invariant |
| **What actually happened?** | Error code, response, version, duration, retries |
| **Was concurrency involved?** | Interleaving, operation IDs, transaction/session, competing writes |
| **From which sources?** | Logs/traces/metrics, DB audit, CDC events, snapshots, query plans |
| **Can it re-run?** | Script/harness, seed, dataset, and pass/fail assertions |

### 1.2. Reproducing Differs from Screenshotting a Symptom

A screenshot showing `"booking still CONFIRMED"` proves only that **the UI displayed** that state. It does not tell you:
- Whether the source already committed `CANCELLED`.
- Whether the UI read from a search index, cache, or the source database directly.
- Whether the read ran before or after the source commit.
- Whether a read-your-writes contract even applies.
- Whether the cache key scoped the right tenant.
- Which request and build served the response.

Never jump to root cause from an isolated symptom alone.

## 2. End-to-End Evidence Chain

~~~~mermaid
flowchart LR
    USER["User action / API request"] --> EDGE["Gateway / LB"]
    EDGE --> JAVA["Java service"]
    JAVA --> CACHE[("Cache")]
    JAVA --> DRIVER["NoSQL driver"]
    DRIVER --> DB[("NoSQL source/replica")]
    DB --> CDC["CDC / event"]
    CDC --> INDEX[("Read model / search")]
    INDEX --> JAVA
    JAVA --> RESP["Response"]
    EVIDENCE["Evidence pack"] -.-> EDGE
    EVIDENCE -.-> JAVA
    EVIDENCE -.-> DRIVER
    EVIDENCE -.-> DB
    EVIDENCE -.-> CDC
    EVIDENCE -.-> INDEX
~~~~

You do not need every byte from every hop, yet you do need a **causal link**:
- User request `requestId`/`traceId`.
- `operationId` for writes.
- NoSQL dependency span / provider request ID.
- Source commit/version markers.
- Cache/CDC/index visibility timestamps where relevant.
- Active deployment and configuration revisions.
- Exact outcome of every step.

### 2.1. Separate Observations from Conclusions

**Observation:** "Source document held version 21 at 10:03:05 UTC; search document showed version 19 at 10:03:08 UTC."

**Hypothesis:** "CDC events for versions 20–21 have not been applied yet."

**Not yet proven:** The search query might point at an older index alias, a cache might hold a stale copy, source and target might have been read at different boundaries, or a transformer might have dropped an event.

Strong reports tag statements explicitly as:
- `FACT` / Observed.
- `HYPOTHESIS`.
- `INFERENCE`.
- `UNKNOWN`.
- `ACTION TAKEN`.
- `VERIFIED RESULT`.

Never present a hypothesis as confirmed fact.

## 3. Capturing Timing: Many Distinct Kinds of "Time"

A distributed NoSQL flow spans multiple clocks and milestones:
- **Client request arrival time:** gateway receives request.
- **Application handler start:** Java begins processing.
- **Driver send time:** command leaves client toward DB.
- **Server receive/execute time:** DB receives/runs work.
- **Commit/ACK time:** write commits vs. client receives ACK (these can diverge).
- **Replica apply time:** secondaries catch up.
- **Cache populate/invalidate time:** entry written or evicted.
- **CDC event time vs. ingest time:** source commit vs. consumer receipt.
- **Search index visibility time:** write accepted vs. document searchable.
- **User observation time:** rendered on screen.

None of these are the exact same instant.

### 3.1. Store UTC Timestamps for Event Correlation

Prefer explicit ISO 8601 / RFC 3339 timestamps with offsets:

~~~~text
2026-11-14T10:03:05.230Z
2026-11-14T17:03:05.230+07:00
~~~~

These represent the exact same instant once offsets are resolved.

Avoid ambiguous local strings like:

~~~~text
14/11/2026 17:03:05
~~~~

which drop timezone offsets and invite day/month confusion.

### 3.2. Monotonic Clocks for Durations

Within one JVM, use `System.nanoTime` to measure elapsed intervals:

~~~~java
long start = System.nanoTime();
// NoSQL operation.
long elapsedNanos = System.nanoTime() - start;
~~~~

Benefit: wall-clock jumps (NTP steps) will not skew measured durations.

**Never compare raw `System.nanoTime` values across two JVMs, hosts, or process restarts.** Monotonic epochs are strictly local.

### 3.3. UTC Wall-Clock for Cross-Service Correlation

Each process should emit:
- `Instant.now` at event time.
- Monotonic duration.
- Trace context / request ID.
- Clock sync health when sub-second ordering matters.

A 300 ms clock skew across nodes can invert log order relative to true causality. Trace parent/child spans, source versions, commit sequences, and event IDs establish order far more reliably than timestamps alone.

### 3.4. Wall Clocks Do Not Prove Commit Order

Two write logs:

~~~~text
App A logs write attempt: 10:00:00.100Z
App B logs write attempt: 10:00:00.105Z
~~~~

do not prove A committed before B. Network queuing, retries, NTP drift, and replica arbitration can flip commit order.

To establish commit order, inspect:
- Database-assigned revision/version numbers.
- Transaction/commit sequence numbers where supported.
- Conditional write outcomes.
- Cluster logical time/tokens per engine semantics.
- Authoritative post-commit reads under appropriate consistency.

### 3.5. Capture Windows Instead of Fake Precision

If a user only recalls `"around 10 AM"`:
- Record an explicit window such as `09:55–10:10` in the verified timezone.
- Query deploys, slow queries, failovers, GC pauses, and CDC lag across that window.
- Narrow down using request IDs or source versions.
- Keep uncertainty explicit—never fabricate millisecond timestamps without proof.

## 4. Sample Reproduction Timeline

~~~~text
T0 10:03:04.920Z request R-901 receives POST /booking/B-901/cancel
T1 10:03:05.011Z Java sends conditional update expectedVersion=20
T2 10:03:05.037Z Source ACK, new version=21
T3 10:03:05.050Z CDC event v21 published
T4 10:03:05.061Z API returns 200, operationId=OP-901
T5 10:03:05.200Z Request R-902 reads search index -> v19
T6 10:03:05.350Z CDC consumer processes v21
T7 10:03:06.000Z Search index refresh makes v21 searchable
~~~~

If the search API contract specifies eventual consistency within a few seconds, T5 **matches the contract**. If the API guarantees read-your-writes right after T3, investigate the mechanism meant to enforce it.

### 4.1. Cite the Source of Every Timeline Marker

Every timeline line should identify its source:
- Gateway access logs.
- Application structured logs.
- Driver spans.
- Database audit logs/metrics.
- CDC broker records.
- Search index status.
- User screenshot.

Never write `"T2 source committed"` simply because the client sent a write; confirm via ACK, transaction receipts, or state reconciliation.

### 4.2. When the Response Is Lost

A timeline may show:

~~~~text
T1 client sends WRITE operationId=OP-901
T2 source may have committed
T3 connection drops; client TIMES OUT
T4 client retries
~~~~

T3 alone leaves T2 uncertain. The status is **`UNKNOWN`**, never automatically `FAILED`. Your evidence pack needs:
- `operationId` / idempotency key.
- Request payload fingerprint.
- Source version / ledger state.
- Retry attempt IDs.
- Read-after-timeout / reconciliation results.

## 5. Four Core Evidence Categories

| Category | Minimum Capture | When to Dig Deeper |
| --- | --- | --- |
| **Timing** | UTC/offset, durations, window | Clock skew, overlaps, commit order, TTL boundaries |
| **Configuration** | App build, driver, engine versions, effective config | Pools, consistency, TLS, indexes, replication, feature flags |
| **Query** | Operation shape, filters, projections, sorts, limits, param types | Explain plans, partitioning, retries, sessions/transactions |
| **Data** | Key/tenant scope, types, versions, expected vs. actual, tombstones | Synthetic datasets, snapshots, skew/cardinality, competing writes |

Every artifact needs **provenance**: who/what captured it, under which conditions, and how reliably it can be trusted or replayed.

## 6. Configuration: Static Files Are Not Enough

An app reads `application.yml`, yet:
- Environment variables override keys.
- A secret manager injects different tokens.
- Remote feature flags toggle behaviors dynamically.
- A `ConfigMap` failed to reload on a subset of pods.
- Driver defaults changed across minor releases.
- Service discovery points to another region.
- An index build failed or never ran in one environment.
- Live database settings drifted from IaC definitions.

Therefore capture the redacted **effective configuration** actually active at runtime, complete with provenance and revision IDs.

### 6.1. Java Application Configuration Checklist

- Service name and build/commit SHA.
- Java runtime vendor, version, and relevant JVM flags.
- Dependency versions (MongoDB Java Driver, Cassandra Driver, Lettuce, AWS SDK, etc.).
- Spring Boot / framework version.
- Container image digest.
- Pod/instance alias, region, availability zone/cell.
- Feature flag snapshot/revision.
- NoSQL endpoint alias, database/keyspace/table/collection.
- Connection pool sizes and timeouts.
- Retry and backoff policies.
- Read/write concern, consistency, and session/transaction settings.
- Codec/serialization settings.
- Cache TTL and invalidation policies.
- Query batching/pagination policies.
- Request deadlines.
- Tenant routing config.
- Auth principal alias/role (never secrets).
- TLS mode and trust-bundle/certificate identifiers (never private keys).

### 6.2. Database Configuration Checklist

- Engine and exact version.
- Cluster topology: shards, partitions, replica sets, quorum rules.
- Region, zone, leader/primary/replica serving reads.
- Collection/table schemas and validation rules.
- Index definitions and build states.
- Secondary-index consistency semantics.
- TTL settings.
- Compaction, GC, and retention policies.
- Storage and memory headroom.
- Replication lag.
- Access control / role definitions.
- Autoscaling, throttling, and quota settings.
- Backup, restore, and snapshot metadata.
- Recent deploys or maintenance tasks.
- Query planner / statistics state where applicable.

### 6.3. Never Record Only a Version Name

If failures started after release `2.7.4`, capture:
- Exact artifact digest.
- How many pods rolled forward to the new build.
- Whether older pods are still serving concurrently.
- Whether config revisions shifted independently of code.
- Which tenants had feature flags toggled on.
- Whether old pooled connections survived secret/cert rotations.

Bugs isolated to **one stale pod** often disappear on redeploy without any real code fix.

## 7. Safe Configuration Manifest for Reproduction

Sample manifest:

~~~~yaml
incidentId: INC-2026-474
capturedAtUtc: "2026-11-14T10:05:00Z"
service:
  name: booking-api
  buildCommit: a1b2c3d4
  javaRuntime: "21"
  imageDigestRef: "sha256:example-redacted"
  region: ap-southeast-1
  cell: booking-cell-2
  instanceAlias: pod-17
  featureFlagRevision: config-v42
database:
  engine: document-nosql
  version: "major.minor.patch"
  endpointAlias: booking-source-primary
  database: booking
  collection: reservations
  consistency: "configured-mode"
  topologyRevision: cluster-revision-18
  indexRevision: index-spec-9
client:
  driverVersion: "record-exact-at-runtime"
  connectionPoolMax: 40
  connectTimeoutMs: 3000
  readTimeoutMs: 2000
  retryMode: "bounded"
  serializerRevision: booking-codec-v5
security:
  principalAlias: booking-writer
  tlsRequired: true
  credentialMaterial: "[NOT_COLLECTED]"
  trustBundleVersion: ca-bundle-v4
evidence:
  requestId: R-901
  traceId: trace-opaque-redacted
  timeWindowStartUtc: "2026-11-14T10:02:00Z"
  timeWindowEndUtc: "2026-11-14T10:06:00Z"
~~~~

Values above are purely illustrative. Real manifests should reference secured evidence artifacts by ID—never paste personal data into YAML files.

### 7.1. Config Drift

Diff effective configuration across:
- Failing pods vs. healthy pods.
- Pre-deploy vs. post-deploy.
- Production vs. staging.
- Region A vs. Region B.

Diffs frequently expose:
- Pool max set to 10 instead of 50.
- Retries disabled in only one cell.
- Read preference switched to secondary.
- Cache TTL bumped from 10 minutes to 1 hour.
- A new index not yet built in Region B.

### 7.2. Handling Secrets Inside Configuration

Never store:
- Passwords, API keys, or bearer tokens.
- Private keys.
- Full connection URIs embedding username/password.
- Connection strings carrying userinfo.
- `Authorization` headers.
- Unredacted environment dumps.
- Raw secret-provider responses.

Record only:
- Approved credential reference aliases.
- Secret version identifiers if policy allows.
- Principal/role aliases.
- Essential TLS/cert expiry metadata, never private keys.

## 8. Queries: "`SELECT booking`" Is Insufficient for Reproduction

One table/collection can serve dozens of distinct query paths:
- Primary-key point reads.
- Secondary-index queries.
- Range scans.
- Tenant-filtered lookups.
- Time-sorted listings.
- Cursor pagination.
- Partial field projections.
- Reads targeting replicas.
- Cache-hit vs. cache-miss flows.
- Transactional vs. non-transactional reads.

A pagination bug might surface only when **sort keys lack a total ordering** alongside concurrent inserts.

### 8.1. Capturing Query Shapes

A complete query descriptor captures:
- Operation: find/query/update/delete/aggregate/transaction.
- Namespace/table/collection.
- Filter/predicate structure.
- Parameter names and **data types**.
- Index hints or access paths.
- Projected fields.
- Sort keys and directions.
- Limit / page size.
- Cursor / page token alias (protect tokens if sensitive).
- Read/write consistency modes.
- Transaction/session scope.
- Collation and timezone.
- Retry attempt count.
- Request deadline.
- Returned/examined counts and error codes.

### 8.2. Parameter Values: Privacy vs. Precision

Many bugs fail to reproduce from field names alone. Ask:
- Is `amount` an integer or decimal?
- Does `tenantId` contain unnormalized Unicode characters?
- Is `createdAt` an ISO date object or a string?
- Does an array hold 10 or 10,000 items?
- Does the partition key suffer hot skew?

Capture **shape and data characteristics**, substituting synthetic values or controlled pseudonymization. If true raw values are legally/technically indispensable for forensics, store them strictly in access-controlled channels—never default logs.

### 8.3. Query Fingerprints

A normalized query shape groups related queries cleanly:

~~~~text
FIND reservations
WHERE tenantId = <string>
  AND status IN <array-of-string:length-3>
  AND createdAt >= <instant>
SORT createdAt DESC, bookingId ASC
LIMIT 50
READ_PREFERENCE secondary
~~~~

Stable shape fingerprints correlate slow queries without leaking PII.

### 8.4. Identical Query Fingerprints Still Exhibit Different Latencies

Due to:
- Different bind-value selectivity.
- Hot vs. cold partition keys.
- Varying cardinality / working-set sizes.
- Different cache residency.
- Newly added vs. stale indexes.
- Replica lag.
- Background compaction/I/O.

Also capture **data distribution and source state** rather than assuming shape tells the whole story.

## 9. MongoDB: Capturing Query Shape and Execution Plans

Sample query:

~~~~javascript
db.reservations.find(
  {
    tenantId: "T-42",
    status: { $in: ["PENDING", "CONFIRMED"] },
    createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
  },
  {
    bookingId: 1,
    status: 1,
    createdAt: 1
  }
)
.sort({ createdAt: -1, bookingId: 1 })
.limit(50)
~~~~

When failures occur:
- Verify the filter **actually transmitted** by the app, not merely what developers intended.
- Record BSON types for document fields and query parameters.
- Record index definitions and visibility states.
- Record sort, collation, projection, limit, and skip/page tokens.
- Record session, `readPreference`, `readConcern`, and `writeConcern` where applicable.
- Record which server/replica served the command.
- Record plan summary, keys examined, docs examined, and returned counts when safely gathered.

### 9.1. Targeted `explain` Usage

Execution plans expose:
- Collection scans (`COLLSCAN`).
- Suboptimal index scans.
- In-memory sorts.
- High keys/docs examined counts.
- Plan flips following stats/index changes.

Caveats:
- Some explain verbosity modes actually execute the query and burn real I/O/CPU.
- Never run heavy full-scan explains blindly on production without capacity budgets.
- `explain` itself may diverge from normal execution paths.
- Plans change across engine versions, index statistics, and parameter selectivity.

### 9.2. MongoDB Command Monitoring

Driver command listeners emit operation name, duration, and failure categories. Never log raw command documents carelessly: filters, pipelines, and update payloads frequently carry PII or secrets.

Safe fields to emit:
- Command name.
- Database/collection aliases.
- Request/operation IDs.
- Duration.
- Error category.
- Sanitized query shape.
- Server endpoint alias.

### 9.3. Null, Missing, and BSON Types

A bug may trigger only on:

~~~~json
{"amountMinor":"1250000"}
~~~~

rather than:

~~~~json
{"amountMinor":1250000}
~~~~

A string-typed field sorts and filters differently from numeric fields. Watch closely for:
- `null` vs. absent field.
- Array vs. scalar.
- `Date` vs. ISO string.
- `Decimal128` vs. double/long.
- `ObjectId` vs. hex string.
- Collation and Unicode rules.
- Nested field paths.

**Data types are part of the reproduction input.**

## 10. Cassandra/HBase: Partitions, Consistency, and Tombstones

In wide-column stores, bugs tie directly to data layout and distribution:
- Partition key.
- Clustering columns.
- Partition width.
- Read/write consistency levels.
- Replica placement.
- Tombstone counts.
- TTLs.
- Compaction strategy.
- Paging behavior.
- Repair/replication lag.

### 10.1. Sample CQL Query

~~~~sql
SELECT booking_id, status, updated_at
FROM booking_by_tenant
WHERE tenant_id = ?
  AND bucket_day = ?
  AND created_at >= ?;
~~~~

To reproduce, record:
- Partition key and clustering schema.
- Bind parameter types and value ranges.
- Consistency level.
- Page size.
- Partition cardinality.
- Tombstones and expired row density.
- Server and driver versions.
- Pool connections and request timeouts.
- Replica repair and compaction states.

### 10.2. Tiny Staging Datasets May Fail to Reproduce

Production partitions holding 2 million rows and dense tombstones behave totally differently from a 20-row staging partition. Preserve **relative scale and skew**, not just column names.

### 10.3. Clocks and TTLs

Records near TTL expiration across slightly skewed nodes can:
- Appear on one read.
- Disappear on the next read.
- Accumulate tombstones along scans.

Capture:
- Write timestamp / TTL policy per engine semantics.
- Read timestamps.
- Replication consistency.
- Clock sync status.
- Compaction/repair state.

Never assume TTL deletes storage bytes the instant expiration arrives when compaction runs asynchronously.

### 10.4. HBase

For HBase capture:
- Row-key encoding.
- Column families.
- Timestamp/version selection.
- Scan start/stop keys.
- Filter predicates.
- Region assignment.
- MemStore flush and compaction state.
- Tombstone/delete markers.
- RPC timeouts and retries.

Two scans with identical start/stop keys yet differing `maxVersions` or filters yield different outcomes.

## 11. DynamoDB: Key Conditions, GSIs, and Capacity

Base-table queries behave differently from GSI queries.

To reproduce failures, capture:
- Region, account, and table aliases.
- Partition/sort key schema.
- `KeyConditionExpression`.
- `FilterExpression`.
- `ProjectionExpression`.
- `ExpressionAttributeNames` / `Values` **with explicit types**.
- `Limit`, `ExclusiveStartKey`, and `LastEvaluatedKey`.
- `IndexName` and read consistency mode.
- `ConsumedCapacity` where enabled safely.
- Throttling or conditional-check exceptions.
- SDK retries, timeouts, and credential provider state.

### 11.1. GSI Freshness

Base-table writes commit before GSIs reflect them asynchronously. Document carefully:
- Whether the query targeted the base table or a GSI.
- Base item version.
- When the GSI update became visible (if measurable).
- Never mistake an eventual GSI miss for a base-table rollback.

### 11.2. `FilterExpression` Does Not Prune Key Reads

A `Query` with a broad key condition plus a restrictive filter:
- Reads many items before filtering.
- Consumes far higher RCUs and latency than narrow key conditions.
- Capturing only the filter while dropping key conditions derails diagnosis.

### 11.3. Pagination

Pagination tokens (`LastEvaluatedKey`) encode key values that can carry sensitive IDs; avoid logging them raw by default. Store tokens only in secured evidence vaults or reproduce with synthetic keys.

### 11.4. Conditional Writes

When investigating write concurrency:
- Capture expected version/condition expressions.
- Capture whether the condition passed or failed.
- Capture `operationId`.
- Capture SDK attempt counts and timeout outcomes.

Never collapse `ConditionalCheckFailed` into a retryable network error.

## 12. Redis: Caches, Evictions, TTLs, and Command Semantics

A "missing key" error can stem from:
- Normal TTL expiration.
- Eviction under memory pressure.
- Explicit `DEL`/`UNLINK`.
- Overwrite by another writer.
- Redis failover.
- Wrong key prefix or DB index.
- Cache invalidation events.
- Deserialization mismatches.
- ACL permission denials.

Capture:
- Sanitized key class, prefix, and tenant scope.
- Command shape (`GET`/`SET`/`EXPIRE`/`HGETALL`/Lua, etc.).
- TTL and expiration rules.
- Eviction policy and memory pressure.
- Replica/cluster routing.
- Connection and read timeouts.
- Serializer/compression format version.
- Cache fill/invalidation generation markers.
- Cache hits/misses alongside source versions.

### 12.1. Never Dump Production Redis Broadly Just to Debug

Dumps expose session tokens, PII, and credentials. Export only the bare minimum approved scope, encrypted with strict retention. Most reproductions work cleanly with synthetic keys matching exact types and TTLs.

### 12.2. Cache Stampedes

When a hot key expires and 10,000 concurrent requests miss:
- Capture key TTLs, miss spikes, and origin request surges.
- Capture single-flight/coalescing settings.
- Capture origin p99 and pool queues.
- Check version fences blocking stale overwrites.

Without realistic hot concurrency, staging reproduces nothing even on identical data.

### 12.3. Distributed Locks and Leases

When debugging leases:
- Log token aliases/fingerprints—never raw lock secrets.
- Record acquisition and release timestamps.
- Record TTL and clock assumptions.
- Track holder pauses/restarts.
- Track fencing tokens / source version guards.
- Track Redis failover events.

Never infer end-to-end booking serializability from `"lock acquired"` logs alone.

## 13. OpenSearch/Elasticsearch and Read Models

When source data looks right yet search returns stale/wrong hits:
- Identify the exact resolved index/alias.
- Mapping revision.
- Analyzers and normalizers.
- Query DSL shape, sorts, and `search_after`/cursor state.
- Per-item indexing responses.
- Refresh/visibility timings.
- CDC/ingestion lag.
- Embedded source versions inside indexed documents.
- Reindex/alias cutover events.
- Shard health and routing.

### 13.1. Indexed Does Not Mean Instantly Searchable

An index write ACK precedes the refresh cycle making documents visible to search queries. Timestamp separately:
- Target accepted update.
- Search query first sees document.
- Exact index/alias queried.

### 13.2. Aliases and Versions

During a deploy flipping `search-v7` → `search-v8`, lingering pods querying `v7` see stale state. Capture **resolved target index names at failure time**, not just the alias string.

### 13.3. Full Search Content Often Carries PII

Query text, analyzers, and `_source` documents contain user terms. Log normalized query shapes and field names; put real payloads only in secured evidence stores or build synthetic equivalents.

## 14. Data: Reproduce Structural Traits Without Blindly Copying Production

A synthetic repro dataset should preserve the exact failure-inducing properties:

- **Types:** integers, strings, decimals, dates, binaries, nulls/missing fields.
- **Boundary values:** empty strings, max values, negatives, Unicode edge cases, boundary timestamps.
- **Distributions:** hot keys, skew, cardinality, item byte sizes.
- **Relationships:** shared tenants, shared partitions, business references.
- **Ordering:** versions, update sequences, deletions, recreations.
- **TTLs:** record age and expiration borders.
- **Indexes:** field selectivity and query plans.
- **Load:** concurrent readers/writers and arrival rates.
- **Topology:** replica lag and shard placement.
- **Schema evolution:** records serialized under v2/v3 shapes.
- **Permissions:** user/tenant boundaries.

### 14.1. One Clean Record Passes; One Messy Record Breaks

Clean test fixture:

~~~~json
{
  "bookingId": "B-1",
  "tenantId": "T-1",
  "amountMinor": 120000,
  "createdAt": "2026-11-14T10:00:00Z"
}
~~~~

Real legacy record:

~~~~json
{
  "bookingId": "B-000001",
  "tenantId": "T-1",
  "amountMinor": "120000",
  "createdAt": null,
  "metadata": {"specialNote": ""},
  "schemaVersion": 1
}
~~~~

If code assumes `amountMinor` is `long` and `createdAt` is non-null, only the second record triggers the crash. Never normalize legacy types into clean formats before checking **whether the legacy representation itself was the trigger**.

### 14.2. Null vs. Missing

Document engines treat absent fields differently from explicit `null` fields in certain predicates and codecs. Repro fixtures should cover:
- Field absent.
- Field explicitly `null`.
- Empty string.
- Empty array/object.
- Unexpected field type.

### 14.3. Decimals and Money

Never cast `Decimal128` or integer minor units to floating-point `double` while debugging precision/rounding bugs. Preserve exact numeric types and scales—bugs often trigger right on rounding boundaries or near integer limits.

### 14.4. Boundary Timestamps

Test edge cases:
- End of month.
- Leap days.
- UTC midnight.
- `+07:00` offsets vs. `Z`.
- DST transitions where local zones apply.
- TTLs expiring near second boundaries.
- Unix milliseconds vs. seconds.
- Cross-node clock skew.

## 15. Minimal Reproduction Dataset

Suppose the bug is: "after an update invalidated cache, a slow older reader overwrote cache with `v7` on top of `v8`."

You do not need full production dumps—just three pieces:

~~~~json
{
  "sourceDocument": {
    "tenantId": "T-test",
    "bookingId": "B-repro",
    "version": 7,
    "status": "PENDING"
  },
  "cacheDocument": null,
  "invalidationGeneration": 7
}
~~~~

And two ordered operations:

~~~~text
A: read source v7 but pause before cache SET
B: update source to v8, invalidate cache/advance generation
A: resume and attempt cache SET v7
ASSERT: cache must not expose v7 as fresh
~~~~

### 15.1. Why Is This Minimal?

It needs only:
- One entity.
- One cache key.
- Two actors.
- Two versions.
- One explicit pause barrier.
- One invariant assertion.

You do not need 100,000 bookings. Once the race reproduces cleanly, stress tests can measure real-world frequency afterward.

### 15.2. Reproduction Seeds

When generating synthetic workloads:
- Record the RNG seed.
- Entity counts.
- Key distribution rules.
- Schema mix percentages.
- Time offsets.
- Concurrency schedule.

Never call unseeded `Math.random` and expect exact repeatability.

### 15.3. MRE vs. Scale/Topology Reproduction

Two distinct tiers exist:

1. **Minimal Reproducible Example (MRE):** isolates logic defects, races, and type/edge bugs.
2. **Scale/Topology Reproduction:** requires volume, shard skew, compaction pressure, pool saturation, and replica lag.

A p99 degradation triggered only at 2 million rows per partition will not appear with 2 test records; keep the triggering scale factor intact.

## 16. Collecting Data Safely: Masking, Tokenization, and Synthetic Fixtures

### 16.1. Data Minimization

Never collect:
- Passwords or API keys.
- Private keys or client-cert secrets.
- Full bearer tokens.
- Real names, addresses, phone numbers, or emails unless strictly required.
- Payment card numbers.
- Bulk multi-tenant dumps unnecessarily.
- Unfiltered HTTP headers.
- Full connection URIs with credentials.

Collect:
- Pseudonymous entity IDs.
- Data types and field shapes.
- Aggregate versions.
- Field cardinality/range stats.
- Sanitized query shapes.
- Timing and topology metadata.
- Error classifications.

### 16.2. Simple Hashing Is Not Anonymization

Plain hashes of emails, phone numbers, sequential user IDs, or low-entropy fields fall quickly to dictionary/brute-force reversal. When linking events across the same entity, use keyed HMAC/tokenization inside a controlled trust domain with key-rotation and retention policies—never emit raw IDs alongside tokens.

### 16.3. Synthetic Data Must Preserve Invariants

When swapping real tenant `T-42` for `T-test`:
- Keep related records tied consistently to the synthetic tenant.
- Keep referential structure intact.
- Preserve partition hot-key skew when reproducing performance.
- Preserve UTC offsets, field types, and lengths when reproducing parser/codec bugs.
- Preserve TTL and version lifecycles.

Do not generate squeaky-clean uniform mock data if messy legacy heterogeneity caused the failure.

### 16.4. Separate Sensitive Evidence from Repro Repositories

Split artifacts cleanly:
- **Secure evidence store:** minimal approved raw forensic data, encrypted, access-audited, short retention.
- **Repro fixture repository:** synthetic/sanitized fixtures containing zero PII or secrets.
- **Incident reports:** IDs, fingerprints, timelines, and summaries—no raw sensitive payloads.

Never commit production database dumps into Git test repos.

### 16.5. Access Control and Retention

Define clearly:
- Who may read forensic evidence.
- Explicit purpose.
- Deletion/retention deadline.
- Erasure workflow.
- Vendor/external support sharing rules.
- Compliance and legal obligations.

Share only the minimal subset required; never upload unredacted dumps freely.

## 17. Business Invariants Define Failure Objectively

"Wrong query data" is only actionable relative to an explicit expectation.

Examples:
- One booking slot permits at most one `CONFIRMED` reservation.
- One `operationId` produces at most one logical order/payment.
- Read-your-writes endpoints must observe at least the version just committed.
- Tenant A data never leaks to Tenant B.
- Cache entries never regress below a known version watermark.
- CDC projections converge within stated freshness SLOs.
- Deletions and privacy revocations propagate within mandated deadlines.

### 17.1. State the Consistency Contract Explicitly

Clarify:
- Can reads be stale?
- What is the maximum tolerable staleness?
- Are session tokens or `minVersion` hints used?
- Does the query read an eventual GSI/search/cache or authoritative primary?
- What does write ACK guarantee (queued, local memory, durable disk, majority quorum)?
- What transaction bounds exist?
- Are post-commit timeouts classified as `UNKNOWN`?

You cannot accurately reproduce a "stale read bug" until you know what freshness contract the endpoint actually promises.

### 17.2. Data Snapshots Without Timeline Boundaries Mislead

Finding `B-901 = v7` alone cannot explain why the API returned `v7` after a `v8` write:
- Was the snapshot captured before or after commit?
- Which replica served the read?
- Which session token applied?
- Had cache invalidation propagated?

Always pair state snapshots with exact boundaries and provenance.

## 18. Reproducing Concurrency Bugs: Controlling Interleaving

Race bugs often vanish when extra logging shifts CPU timing. Use explicit synchronization barriers or controlled hooks in test environments instead.

~~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant B as Writer B
    participant D as NoSQL source
    participant K as Cache
    A->>D: Read v7
    D-->>A: v7
    Note over A: Pause before cache fill
    B->>D: Conditional update v7 -> v8
    D-->>B: Commit v8
    B->>K: Invalidate / watermark v8
    Note over A: Resume
    A->>K: Attempt cache fill v7
    Note over K: Reject if watermark >= v8
~~~~

### 18.1. Latches and Barriers Beat Random Sleeps

Instead of:

~~~~java
Thread.sleep(100);
~~~~

and hoping threads overlap, use:
- `CountDownLatch`.
- `CyclicBarrier`.
- `Phaser`.
- Explicit test synchronization hooks.
- Fault injection at deterministic I/O boundaries.

Never ship arbitrary blocking test hooks into active production paths.

### 18.2. Java 21: Barrier Harness Example for Two Actors

~~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class RaceHarness {
    private final CountDownLatch readerLoaded =
            new CountDownLatch(1);
    private final CountDownLatch writerCommitted =
            new CountDownLatch(1);

    public void reader() throws Exception {
        // Simulate source read of v7.
        long observedVersion = 7L;
        readerLoaded.countDown();

        if (!writerCommitted.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("writer did not commit");
        }

        // Reproduction assertion: a version-aware cache fill
        // must reject observedVersion=7 after watermark=8.
        boolean accepted = fakeCacheCompareAndSet(observedVersion);
        if (accepted) {
            throw new AssertionError("stale fill was accepted");
        }
    }

    public void writer() throws Exception {
        if (!readerLoaded.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("reader did not load");
        }

        // Simulate an authoritative source commit to v8,
        // followed by publication of a version watermark.
        writerCommitted.countDown();
    }

    private boolean fakeCacheCompareAndSet(long version) {
        long watermark = 8L;
        return version >= watermark;
    }
}
~~~~

This is an **in-memory concurrency model** illustrating interleaving, not a real integration test wired to Redis/NoSQL. In a real integration test:
- Replace `fakeCacheCompareAndSet` with atomic conditional cache updates.
- Enforce conditional version guards on source writes.
- Capture trace IDs and versions.
- Clean up test state reliably.
- Never treat an in-memory mock alone as proof the real database integration works.

### 18.3. Avoiding the Observer Effect

Synchronous heavy logging inside contended sections can:
- Introduce hidden locks.
- Alter OS thread scheduling.
- Mask timing races.
- Throttle QPS until bugs disappear.

Keep instrumentation lightweight, use bounded trace sampling, and separate deterministic race tests from high-throughput load tests.

## 19. Java: Structured Timing and Diagnostic Evidence Capture

Minimal diagnostic instrumentation should:
- Record UTC `Instant` start/end markers for correlation.
- Measure elapsed time with a monotonic clock.
- Attach request, trace, and operation IDs.
- Log sanitized operation shapes rather than raw payloads.
- Classify outcomes cleanly.
- Distinguish retry attempts.
- Never emit secrets.

Pure Java 21 example:

~~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.TimeUnit;

public final class ObservedNoSqlCall {

    public enum Outcome {
        SUCCESS,
        TIMEOUT,
        CONDITIONAL_CONFLICT,
        PERMISSION_DENIED,
        RETRYABLE_FAILURE,
        UNKNOWN_WRITE_RESULT,
        OTHER_FAILURE
    }

    public record QueryShape(
            String operation,
            String namespaceAlias,
            String filterFingerprint,
            String consistencyMode
    ) {}

    public record CallEvidence(
            String requestId,
            String operationId,
            int attemptNumber,
            Instant startedUtc,
            Instant finishedUtc,
            long durationMicros,
            QueryShape queryShape,
            Outcome outcome,
            String sanitizedErrorCategory
    ) {}

    @FunctionalInterface
    public interface EvidenceSink {
        void record(CallEvidence evidence);
    }

    public static <T> T observe(
            String requestId,
            String operationId,
            int attemptNumber,
            QueryShape queryShape,
            Callable<T> operation,
            EvidenceSink sink
    ) throws Exception {
        Objects.requireNonNull(queryShape);
        Objects.requireNonNull(operation);
        Objects.requireNonNull(sink);

        Instant startedUtc = Instant.now();
        long startNanos = System.nanoTime();
        Outcome outcome = Outcome.SUCCESS;
        String category = null;

        try {
            return operation.call();
        } catch (Exception error) {
            // Application classifier must use driver-specific
            // exception types, labels and operation semantics.
            outcome = classifySafely(error);
            category = error.getClass().getSimpleName();
            throw error;
        } finally {
            Instant finishedUtc = Instant.now();
            long elapsedMicros = TimeUnit.NANOSECONDS.toMicros(
                    Math.max(0, System.nanoTime() - startNanos)
            );

            CallEvidence e = new CallEvidence(
                    requestId,
                    operationId,
                    attemptNumber,
                    startedUtc,
                    finishedUtc,
                    elapsedMicros,
                    queryShape,
                    outcome,
                    category
            );

            // Sink should be bounded, asynchronous and
            // non-throwing from the request's perspective.
            try {
                sink.record(e);
            } catch (RuntimeException ignored) {
                // Count metric-export failures via independent
                // channel; never replace original DB outcome.
            }
        }
    }

    private static Outcome classifySafely(Exception error) {
        // Placeholder: determine real categories via
        // driver-specific, operation-specific contracts.
        return Outcome.OTHER_FAILURE;
    }
}
~~~~

### 19.1. What This Pattern Achieves

- Preserves request and operation correlation IDs.
- Measures intra-JVM elapsed time via `nanoTime`.
- Anchors events in UTC.
- Avoids serializing raw parameters or exception messages.
- Separates semantic outcome from error class.
- Prevents telemetry sink failures from masking real NoSQL errors.

### 19.2. Production Hardening Needed

- Hook `CompletionStage`/`CompletableFuture` callbacks for async drivers instead of `Callable`.
- Plug in driver-specific exception classifiers.
- Propagate trace context and source-side correlation IDs.
- Track deadlines, timeouts, and retry budgets.
- Instrument driver pool wait separately.
- Correlate server-side execution timings where exposed.
- Write to bounded async structured queues.
- Enforce sampling and retention policies.
- Respect data privacy rules.
- Track sink failures via an independent non-recursive counter.
- Confirm exception class names carry zero sensitive tokens.

**Never log `error.getMessage()` or raw command payloads unconditionally.** Driver exception messages sometimes echo endpoints, commands, bind values, or user fields.

### 19.3. Async APIs: Measure Until Callback Completion

With `CompletionStage`:
- Capture `startNanos` right before dispatch.
- Compute duration inside the completion handler (`whenComplete`).
- Record failure categories cleanly.
- Distinguish synchronous submission exceptions from async completion faults.
- Keep server timings alongside client callbacks so JVM GC pauses slowing callbacks are not misattributed to the DB.

## 20. Trace Context: Stitching Events Instead of Staring at Isolated Logs

A single request crosses:
- API Gateway.
- Java service.
- MongoDB driver.
- Redis cache.
- Kafka producer.
- Search consumer.

Trace propagation links those spans together:

~~~~json
{
  "traceId": "opaque-trace-id",
  "spanId": "opaque-span-id",
  "parentSpanId": "opaque-parent-id",
  "service": "booking-api",
  "operation": "nosql.find",
  "db.system": "document-db",
  "db.namespace.alias": "booking.reservations",
  "db.query.shape": "shape-fingerprint-12",
  "db.consistency": "secondary-read",
  "durationMs": 43.5,
  "outcome": "SUCCESS",
  "requestId": "R-901",
  "operationId": "OP-901"
}
~~~~

Non-standard attribute names above are illustrative custom fields; align strictly with your OpenTelemetry/SDK semantic conventions rather than copying snippet keys verbatim.

### 20.1. Never Record Raw DB Statements Containing PII

Before enabling full DB statement capture in tracing:
- Check whether literals/bind values get inlined.
- Check URIs and headers for secrets.
- Check `UPDATE` payloads for PII.
- Verify sampling, retention, and export destinations.

Prefer normalized query fingerprints plus parameter types/ranges over raw bind values.

### 20.2. Trace Sampling Can Miss Rare Bugs

With 1% random head sampling, a 1-in-100,000 failure leaves zero traces. Combine:
- Tail-based sampling capturing errors and slow tails per policy.
- Exact `requestId` log lookup.
- Structured event logs with low-cardinality metadata.
- Unsampled metric counters and histograms.
- Time-bounded on-demand diagnostic toggles.

### 20.3. Never Use Spans Alone to Decide Commit Outcome

A span marked `"db.write timeout"` never proves rollback at the source. Consult authoritative operation state, version ledgers, or idempotency stores.

## 21. Query Plans and Query Statistics

When diagnosing p99 spikes, raw latency is not enough. Capture:
- Rows/items examined.
- Index keys scanned.
- Index chosen.
- In-memory sorts or disk spills.
- Partition/shard fan-out.
- Read repair or replica waits.
- Queuing delays.
- Lock/latch contention.
- Background compaction or GC.
- Throttling/capacity caps.
- Payload/network bytes.

### 21.1. Never Treat Post-Incident `explain` as Proof of Incident-Time Plans

Plans shift after:
- Emergency index additions.
- Statistics refreshes.
- Engine upgrades.
- Data distribution shifts.
- Warmed caches.

Without an incident-time plan capture, clearly mark post-hoc `explain` output as **corroborating reference only**.

### 21.2. Query `explain` and Operational Safety

Heavy explain/profile modes may execute scans and burn real capacity. Run them only:
- Within capacity budgets.
- In appropriate environments.
- Per approved runbooks.
- With result sanitization.
- Without degrading production p99 further during an outage.

### 21.3. Plan Fingerprints and Selectivity Shifts

If a plan regression hits only massive tenants:
- Compare plans across identical query shapes with small vs. giant bind values.
- Compare selectivity and key hotness.
- Inspect query stats per tenant/partition cohort.
- Never assume fast execution on tiny keys holds on hot/wide partitions.

## 22. Intermittent and Load-Dependent Failures

"Flaky" or intermittent bugs frequently stem from:
- GC pauses.
- Compaction bursts.
- Memory pressure.
- Container CPU throttling.
- Leader elections.
- Replica lag.
- Packet loss.
- Connection churn.
- Cache stampedes.
- Mass TTL expiration.
- Noisy neighbors.
- Quota throttling.
- Shifting query mixes.
- Data skew.

### 22.1. Capture System State Alongside Errors

Collect across the same window:
- App CPU, heap, and GC metrics.
- Thread pool queues.
- Driver pool active/waiting counts.
- DB CPU, I/O, disk queues, and network stats.
- Open connections.
- Partition hot spots.
- Replica/consistency lag.
- Compaction/flush activity.
- Cache miss/eviction spikes.
- CDC lag.
- Error/retry rates.
- Deploy and failover markers.

### 22.2. Never Measure Only Successful p99

When load generators slow down or drop timeouts:
- Actual RPS drops.
- Timed-out requests vanish from success histograms.
- Success p99 looks artificially pristine.

Record planned, sent, completed, rejected, and timed-out counts plus operation mixes whenever reproducing performance bugs.

### 22.3. Keep Fine-Grained Time Windows

A 5-minute rollup hides a 300 ms burst or brief outage. Retain short-window/high-resolution telemetry long enough to correlate sudden spikes.

### 22.4. Thread Dumps and Heap Dumps

Diagnostic dumps help immensely yet expose:
- Memory buffers.
- Password and token fragments.
- PII.
- Internal topology.
- Domain payloads.

Capture only with explicit approval, encrypt at rest, restrict access, and enforce short retention—never attach freely to wide tickets.

## 23. TTL and Data Lifecycle Bugs

A record "vanishing at 10:00" can involve:
- TTL written at insert time.
- Read-time expiration filtering.
- Logical tombstones.
- Asynchronous compaction/garbage collection.
- Replica repair / anti-entropy.
- Backup/snapshot pinning.
- Cache TTL diverging from DB TTL.

### 23.1. Capture Exact Lifecycle Timestamps

Example:

~~~~yaml
entityAlias: booking-test-1
createdAtUtc: "2026-11-14T09:40:00Z"
ttlSeconds: 1200
expectedLogicalExpiryUtc: "2026-11-14T10:00:00Z"
observedRead1Utc: "2026-11-14T09:59:59.800Z"
observedRead2Utc: "2026-11-14T10:00:00.250Z"
readConsistency: "record-real-value"
replicaAlias: "replica-2"
~~~~

**Never assume immediate physical deletion** merely because a post-expiry read returns `NOT_FOUND`. Logical expiration and background storage reclamation run asynchronously.

### 23.2. Clock Skew

Clock drift across storage nodes shifts TTL expiration checks. Verify NTP sync, server timestamp semantics, and client vs. server clock attribution.

### 23.3. Tombstones and Restores

Restoring an older snapshot can resurrect deleted records or keep tombstones alive depending on policy. Reproducing deletion bugs requires:
- Source version and deletion markers.
- Snapshot boundary timestamp.
- Restore completion time.
- Cache invalidation / replay events.
- Projection state.

## 24. CDC and Projection Lag in the Evidence Pack

An event-driven read model tracks seven checkpoints:
1. Source commit.
2. CDC event emitted.
3. Relay/connector published.
4. Broker persisted.
5. Consumer processed.
6. Target sink write durable.
7. Search/query visibility.

### 24.1. Never Call Every Mismatch a "Lost Event"

When `source version = 30` and `target version = 28`:
- The consumer may simply be lagging.
- Events 29–30 may still sit queued in the broker.
- Search refresh may not have executed yet.
- Target mapping/indexing may be failing and DLQ-ing updates.
- Consumer offsets may have skipped v29.
- Source and target checks may simply span different moments.

Capture:
- Source version.
- Consumer checkpoint and lag age.
- Event IDs.
- DLQ counts/samples.
- Target index version/alias.
- Unified UTC timeline.

### 24.2. CDC Cursors and Opaque Resume Tokens

Never paste/replay raw resume tokens indiscriminately across environments; tokens can be sensitive or bound to cluster identities. Keep sensitive tokens inside restricted evidence stores and use aliases in public reports.

### 24.3. Current Snapshots Cannot Reconstruct Full Event History

If transitions were missed inside a gap window, re-syncing from current source snapshots heals current search state yet cannot rebuild historical audit trails, billing events, or missed notifications. Document that limitation explicitly.

## 25. Retries, Idempotency, and `UNKNOWN` Outcomes

A write timeout can mean:
- The packet never reached the DB.
- The DB aborted before committing.
- The DB committed, yet the ACK dropped in transit.
- Internal retries or partial work occurred per engine rules.

To reproduce, capture:
- Logical `operationId`.
- Individual `attemptId`s.
- Query shape / payload fingerprint.
- Conditional expected version.
- Transaction/session IDs if present.
- Driver retry tags and error categories.
- Authoritative post-timeout source state.
- Reconciliation outcome.

### 25.1. Never Retry Non-Idempotent Writes Blindly After Socket Timeouts

Retrying an unconditional `increment +1` on socket timeout risks applying `+2`. Enforce:
- Operation/idempotency ledgers.
- Stable idempotency keys.
- Conditional version checks.
- Transactions or memoization per engine contract.
- Authoritative state verification.

### 25.2. `UNKNOWN` Outcome Timeline

~~~~text
OP-901 attempt-1 -> source
TCP connection breaks
client sees timeout
OP-901 attempt-2 with same operationId
source ledger says already committed
API returns canonical result
~~~~

Never label `"attempt-1 failed to commit"` until state reconciliation verifies it.

### 25.3. Coarse Error Codes Omit Vital Phase Details

For any generic timeout, capture:
- Exact phase: pool acquire, TCP connect, TLS, send, read, or commit ACK.
- Configured deadline/timeout.
- Attempt count.
- Server-side traces.
- Operation type.
- Final reconciled source state.

## 26. Sample Evidence Packet for an Incident

~~~~yaml
incident:
  id: INC-2026-474
  summary: "Search stale after booking update"
  status: INVESTIGATING
  expected: "Read-your-writes for booking detail endpoint"
  observed: "Response returned version 19 after source ACK v21"
  timeWindow:
    fromUtc: "2026-11-14T10:02:00Z"
    toUtc: "2026-11-14T10:06:00Z"
  uncertainty:
    clockSkewEstimateMs: 15
    exactSourceCommitTimestampKnown: false

environment:
  service: booking-api
  build: commit-a1b2c3
  java: "21"
  driver: "record-runtime-version"
  region: ap-southeast-1
  podAlias: pod-17
  configRevision: config-v42
  databaseEngine: document-db
  clusterAlias: booking-prod
  readPreference: secondaryPreferred
  indexRevision: index-v9

request:
  requestId: R-902
  traceId: opaque-trace-alias
  logicalOperationId: OP-901
  operation: GET_BOOKING_DETAIL
  tenantScope: "pseudonymous-T-42"
  queryFingerprint: shape-booking-detail-v3
  parameterTypes:
    tenantId: string
    bookingId: string
  retryAttempts: 1
  deadlineMs: 1000

state:
  sourceVersionAtVerifiedRead: 21
  projectionVersionAtObservedRead: 19
  cacheVersion: unknown
  sourceReadBoundary: "documented-verification-time"
  projectionReadBoundary: "observed-request-time"

evidenceRefs:
  - "secure://incident/INC-2026-474/trace"
  - "secure://incident/INC-2026-474/config-redacted"
  - "secure://incident/INC-2026-474/versioned-state"

reproduction:
  fixtureId: repro-booking-v3
  runSeed: 445474
  status: NOT_YET_REPRODUCED
  successCondition: "No stale result under stated contract"
  failureCondition: "Returned version < required session version"
~~~~

This schema is an educational reference, not live config or real prod telemetry. Ensure `expected` matches the real API contract—if the endpoint only promises eventual consistency, adjust expectations accordingly.

### 26.1. `evidenceRefs` Must Enforce Access Controls

The `secure://` paths above illustrate logical references to a controlled evidence vault enforcing:
- Role-based access control.
- Audit logging.
- Encryption.
- Retention expiration.
- Download review.

Never paste long-lived presigned URLs into broad-access bug tickets.

## 27. Provenance and Integrity of Captured Evidence

Every useful artifact records:
- Collection method and tool version.
- Collector identity / service account.
- UTC capture timestamp.
- Source endpoint/namespace alias.
- File size and format.
- Cryptographic digest.
- Applied redaction policy.
- Data classification.
- Chain of custody / owner.
- Retention expiration.
- Link to incident / run ID.

### 27.1. Hashing to Detect Post-Capture Tampering

Store SHA-256 digests alongside approved evidence artifacts:

~~~~text
artifact: sanitized-trace.jsonl
bytes: 123456
sha256: <computed-at-collection>
redactionPolicy: incident-safe-v2
~~~~

A hash does not guarantee data was accurate *before* collection, yet it proves **integrity after capture**.

### 27.2. Keep Secrets Out of Manifests

Filenames, paths, and raw content hashes can leak metadata too. Enforce access controls on manifests and never put secrets in filenames or query strings.

### 27.3. Reproducibility Across Engineers

Given the exact same:
- Sanitized config.
- Fixture seed.
- Query shapes and bind types.
- Versioned test runner.
- Interleaving schedule.

a teammate should be able to execute the same protocol cleanly, with logs explaining any divergence.

## 28. Systematic Reproduction: From Prod Evidence to Automated Test

Workflow:

~~~~mermaid
flowchart TD
    INCIDENT["Production symptom"] --> SCOPE["Bound time/tenant/operation"]
    SCOPE --> COLLECT["Collect sanitized evidence"]
    COLLECT --> HYP["Write hypotheses"]
    HYP --> FIXTURE["Construct minimal fixture"]
    FIXTURE --> REPLAY["Replay queries/interleavings"]
    REPLAY --> CHECK{"Reproduced?"}
    CHECK -->|No| DIFFERENCE["Compare environment/data/timing gaps"]
    DIFFERENCE --> FIXTURE
    CHECK -->|Yes| ASSERT["Add invariant-based regression test"]
    ASSERT --> CHANGE["Fix underlying cause"]
    CHANGE --> VERIFY["Run replay + stress/fault tests"]
    VERIFY --> DOCUMENT["Document outcome/remaining risk"]
~~~~

### 28.1. Start Small and Focused

Pin down:
- One failing request/`operationId`.
- One affected tenant.
- One key or partition.
- One tight time window.
- One app revision.
- One query shape.

Resist defaulting to `"dump the entire DB and poke around."`

### 28.2. Construct the Fixture

Preserve:
- Minimal representative records.
- Matching field types.
- Version relationships.
- TTL/expiry conditions.
- Exact index definitions.
- Read/write consistency modes.
- Concurrency interleaving schedules.
- Pseudonymous IDs.

### 28.3. Write Failing Invariant Assertions Before Patching

Examples:
- Never double-confirm a booking slot.
- Returned `sourceVersion >= sessionMinVersion`.
- Cursor pagination preserves stable non-overlapping order.
- Null/absent fields deserialize predictably.
- Cache rejects stale fills below current watermark.
- Conditional conflicts emit expected errors cleanly.

Patching code before asserting the failure risks masking the trigger rather than proving root cause.

### 28.4. Vary One Dimension at a Time

Compare:
- Same data, old vs. new driver.
- Same driver, old vs. new `readConcern`.
- Same query, old vs. new index.
- Same topology, differing `maxPoolSize`.
- Same interleaving, feature flag off vs. on.

Flipping five variables together hides which factor actually fixed or caused the bug.

## 29. Java: Versioned Reproduction Fixtures

Structure fixtures cleanly into:
- Environment assumptions.
- Starting state records.
- Event/operation schedule.
- Expected outcomes.
- Invariant assertions.

~~~~yaml
fixtureId: booking-cache-race-v1
dataSchemaVersion: 3
seed: 47401
startingState:
  booking:
    tenant: T-test
    bookingId: B-repro
    sourceVersion: 7
    status: PENDING
  cache:
    present: false
events:
  - actor: reader-A
    action: source-read
    expectVersion: 7
  - actor: reader-A
    action: pause-before-cache-write
  - actor: writer-B
    action: conditional-update
    expectedVersion: 7
    newVersion: 8
  - actor: writer-B
    action: invalidate-cache
    watermark: 8
  - actor: reader-A
    action: resume-cache-write
assertions:
  - cacheVersionMustNotBeBelow: 8
  - noBusinessSideEffectsFromReproduction: true
~~~~

This is a conceptual spec; real harnesses map event actions onto actual driver/cache calls and handle exceptions.

### 29.1. Limits of Determinism

Concurrent distributed engines are not strictly deterministic from RNG seeds alone. Combine:
- Explicit concurrency barriers.
- Attempt/trace ordering logs.
- Deterministic fault injection at I/O points.
- Repeated multi-trial runs.
- Clear distinction between "reproduced" and "not yet observed."

### 29.2. Fake Clocks for TTL

Never `sleep` 20 minutes in tests to check TTLs. Inject a `Clock` dependency into domain code and advance it cleanly—while remembering **server-side TTLs in Redis/NoSQL follow the engine's own clock**, not your JVM mock `Clock`. Use short controlled TTLs with bounded waits when running integration TTL tests.

## 30. Query Pagination: Duplicate or Missing Rows

Classic pitfall—sorting without a unique tie-breaker:

~~~~text
SORT createdAt DESC
LIMIT 50
~~~~

When multiple documents share identical `createdAt` values, relative order is unstable. With offset skips or concurrent writes:
- One record appears on both Page 1 and Page 2.
- Another record gets skipped entirely.
- Small 10-row dev datasets never reproduce it.

### 30.1. Dataset Needed to Reproduce

- At least ~100 records.
- Multiple records sharing identical `createdAt` timestamps.
- Distinct unique `bookingId` tie-breakers.
- Concurrent inserts/updates between fetching Page 1 and Page 2.
- Matching sort order, collation, index, and cursor token mechanics.

### 30.2. Expectations

If the API contract promises stable pagination:
- Add a unique deterministic tie-breaker to sorts (`createdAt DESC, bookingId ASC`).
- Use keyset/seek cursors or snapshot cursors where supported.
- Do not promise cross-page snapshot isolation across separate queries when the source does not provide it.

### 30.3. Evidence Needed

- Full normalized sort specification.
- Boundary sort-key values (sanitized).
- Page token/cursor handling.
- Source version/snapshot boundary.
- Query execution times.
- Pseudonymized returned key lists across pages.
- Execution/index plan.

## 31. Serialization and Schema Evolution Bugs

Bugs hitting only legacy documents:
- `amountMinor` stored as string in old docs vs. `long` in new docs.
- Timestamps stored as epoch seconds vs. milliseconds.
- Renamed Java enums.
- `null` vs. omitted JSON properties.
- UUID binary vs. string encodings.
- Decimal precision loss via floating-point `double`.

### 31.1. Capture Both Reader and Writer Versions

- Document/table `schemaVersion`.
- Serializer version.
- Java model and Jackson configuration.
- Driver codec registry settings.
- Legacy record field shapes actually on disk.
- Migration history.
- API content types.

### 31.2. Careful with Naive Redaction

Replacing every value blindly with `"REDACTED"` erases:
- Data types.
- Lengths.
- Null vs. missing distinctions.
- Encodings.
- Unicode normalization forms.

Prefer typed placeholders when documenting structure:

~~~~json
{
  "amountMinor": {"type":"string","length":7},
  "createdAt": {"type":"null"},
  "customerName": {"type":"string","length":12,"value":"[REDACTED]"}
}
~~~~

This is **structural shape metadata**, not raw input for the database; generate synthetic typed fixtures matching those exact shapes.

### 31.3. Regional Schema Drift

One region or older pod group lacking the latest decoder crashes on `v3` records while sibling regions pass. Track rollout distribution alongside record `schemaVersion`s.

## 32. Read-After-Write Stale Reads and Replica Lag

When Java executes `PUT v21` followed by `GET -> v20`:
- Did the `GET` route to a secondary?
- What `writeConcern` ACKed the `PUT`?
- What `readConcern` / consistency level governed the `GET`?
- Were session/causal tokens propagated?
- Were `minVersion` tokens enforced?
- What was replica apply lag at that instant?
- Were caches or search indexes sitting on the read path?

### 32.1. Standard Read-After-Write Probe

~~~~text
1. Create test entity version=1.
2. Write conditional update to version=2.
3. Record successful ACK and operationId.
4. Immediately issue read with known consistency/session.
5. Compare returned version with stated contract.
6. Repeat via primary/secondary/cache/search paths separately.
~~~~

### 32.2. Some Paths Do Not Guarantee Strong Consistency

Do not file `"database bug"` simply because an eventual GSI, search index, or TTL cache returned `v1` right after commit. If product requirements demand immediate visibility, the read-after-write architecture must route or fence accordingly—evidence packets clarify that contract gap.

### 32.3. Request Wall-Clock Time Is Not a Version Token

Two requests sharing the same millisecond still observe different versions. Source versions and causal session tokens verify freshness far better than timestamps.

## 33. Performance Bugs Driven by Indexes and Data Distribution

A query screaming on staging crawls in production due to:
- Much larger dataset volume.
- One giant tenant partition.
- Missing index in one environment.
- Mismatched field types bypassing indexes.
- Hot-key skew.
- Dense compaction/TTL tombstones.
- Memory cache misses.
- Wide scatter-gather fan-outs.
- Cross-region read hops.
- Rate limiting / quota throttling.

### 33.1. Build Scale-Representative Synthetic Datasets

If production holds:
- 1 million items.
- Top 5% of tenants generating 90% of writes.
- One hot partition 100x wider than median.
- 20% legacy-formatted documents.

Repro benchmarks must preserve **those ratios and skew** or run targeted stress on a wide synthetic partition—no real customer PII needed.

### 33.2. Relevant Performance Metrics

- Rows/docs examined vs. returned.
- Index hits/misses.
- Partition sizes.
- Execution plans.
- CPU and I/O.
- Disk queues.
- Compaction time.
- GC pauses.
- Pool waits.
- Retries.
- NoSQL p50/p95/p99.
- Offered vs. completed RPS.
- Cache hit/miss ratios.

### 33.3. Protect Production During Reproduction Benchmarks

Never blast load tests against live production during an incident. Use isolated performance/staging clusters with strict rate budgets and kill switches.

## 34. Separating Java Client Failures from NoSQL Server Failures

A 2-second client-visible request breakdown:

~~~~text
Caller -> 100 ms app queue
       -> 300 ms acquire pool connection
       -> 10 ms network send
       -> 40 ms database execute
       -> 50 ms network response
       -> 1500 ms callback/event-loop wait
       = 2000 ms client-visible elapsed
~~~~

Watching `DB execute = 40 ms` alone never explains why client p99 hit 2 seconds.

### 34.1. Key Spans to Separate

- API ingress queue.
- Auth and validation.
- Cache lookup.
- Driver pool checkout.
- Network transmit/receive.
- DB server execution.
- Deserialization/serialization.
- Async callback scheduling.
- HTTP response flush.

### 34.2. "Database Looks Idle" Does Not Mean the Client Is Healthy

Low DB CPU still leaves room for:
- Blocked client event loops.
- Undersized connection pools.
- DNS/TLS reconnect storms.
- Network partitions.
- Misaligned timeouts.

### 34.3. Conversely, One Slow Client Does Not Prove Server Outage

A 2-second GC pause on Pod 4 delays queries running on Pod 4 only. Cross-check server metrics and healthy peer pods as control groups.

## 35. Configuration-Specific Edge Failures

Failures triggered only during:
- TLS cert rotation.
- IAM temporary token expiry.
- Secret version flips.
- Driver default timeout bumps.
- Read preference shifts.
- Per-tenant feature flag flips.
- Concurrent background index builds.
- Redis eviction policy edits.
- JVM GC collector switches.
- Container CPU/memory limit changes.

### 35.1. Record Effective Config Over Time

If a feature flag flipped on at 10:02 and back off at 10:05:
- Capturing config at 10:10 misses what happened at 10:03.
- Keep timestamped config/flag audit trails, deploy markers, and startup/runtime effective-config snapshots.

### 35.2. Configuration Provenance

A setting can arrive from:
- Config files.
- Env vars.
- JVM system properties.
- Remote config services.
- Service discovery.
- Secret managers.
- SDK defaults.

Capture resolved values (redacted), provenance source, and revision—never secret payloads.

## 36. Targeted Fault Injection

To force rare failures reliably in controlled test environments:

| Fault | Setup | Evidence to Capture |
| --- | --- | --- |
| Network delay | Inject latency between app and DB | Timeouts, retries, durations |
| Post-write drop | Drop ACK after DB commit | `operationId`, state reconciliation |
| Replica lag | Delay secondary replication apply | Returned version vs. consistency contract |
| Primary election / failover | Force leadership handoff | Errors, topology updates, retry tags |
| Cache invalidation delay | Hold cache stale briefly | Cache vs. source versions |
| Redis eviction | Force eviction on hot keys | Miss spikes, origin QPS |
| CDC pause | Pause downstream relay/consumer | Source/target lag, event IDs |
| JVM GC pause | Pause test JVM process briefly | Callback/scheduler lag |
| Pool exhaustion | Shrink max pool size | Acquire wait, throughput drop |
| Missing index | Drop target index on test cluster | Explain plans, scanned counts |
| Tombstone-heavy partition | Run TTL/delete churn pre-test | Read p99, tombstone scan counts |
| Schema mismatch | Seed legacy-typed docs | Codec exception, field types |
| Pagination race | Concurrent insert between page fetches | Duplicate/missing IDs |
| Concurrent conditional writes | Two writers racing on same `expectedVersion` | Exactly one commit, one conflict |
| Clock skew | Offset test app clock cleanly | Expiry and session edge behavior |
| Load generator stall | Throttle tester CPU | Planned vs. achieved RPS |

### 36.1. Never Run Destructive Fault Injection Recklessly on Production

Faults disrupt availability or state unless strictly gated. Require:
- Isolated test clusters.
- Synthetic tenants.
- Formal authorization.
- Automated guardrails and rollback.
- Tight time bounds.
- Bounded blast radius.

### 36.2. Make Faults Measurable

Do not just say `"restarted Redis and saw the bug."` Record:
- Fault start/end UTC timestamps.
- Target region/node.
- Fault magnitude.
- Recovery time.
- Outcome distribution.
- Target invariants.
- Before/during/after metrics.

### 36.3. Pair Every Fault Run with a Control Run

Execute the identical workload *without* faults to compare:
- Error rates.
- p99.
- Replica lag.
- Cache/version convergence.
- Invariant violations.

Changing code or datasets simultaneously makes fault attribution murky.

## 37. Criteria Confirming Reproduction

Example reproduction summary:

~~~~yaml
reproduction:
  scenario: stale-cache-fill-race
  fixtureVersion: v3
  setup: passed
  environmentalMatch:
    driverVersion: matched
    consistencyPolicy: matched
    schemaVersion: matched
    concurrencyPreconditions: matched
  trials: 100
  observedFailureTrials: 98
  expectedInvariant: "cachedVersion >= knownWatermark"
  failureSignature: "stale version accepted"
  evidence:
    - sanitizedTraceRef
    - sourceVersionTimelineRef
    - testResultRef
~~~~

Illustrative figures only, not real test logs.

### 37.1. When a Bug Fails to Reproduce

Document clearly:
- Number of attempts run.
- Conditions replicated.
- Remaining environment/scale/timing gaps vs. production.
- Missing evidence.
- Hypotheses eliminated.
- Changes most likely to surface the trigger.

Never close valid production evidence as `"Cannot reproduce -> not a bug."`

### 37.2. Negative Reproduction Results Still Narrow the Search

Observing a bug under:
- Driver v5 but not v4.
- Secondary reads but not primary reads.
- Legacy schema v1 but not v2.
- 1-million-row partitions but not 1,000-row partitions.

gives high-signal isolation straight to the root cause.

## 38. Turning Reproductions Into Permanent Regression Tests

Once reproduced:
1. Write a failing test before patching.
2. Assert the violated invariant explicitly.
3. Lock down deterministic fixtures.
4. Implement the root-cause fix.
5. Verify the exact fixture now passes.
6. Run additional concurrency/interleaving stress trials.
7. Verify error, retry, and timeout branches.
8. Verify zero unintended side effects.
9. Document any remaining uncovered edge conditions.

### 38.1. Never Write Tests That Pass by Luck

A race tested purely with:

~~~~java
Thread.sleep(100);
~~~~

can pass 100 CI runs cleanly from lucky OS scheduling. Use explicit barriers/hooks around critical boundaries and run repeated trials with diagnostic logging.

### 38.2. Never Run Regression Tests on Shared Production Keys

Regression suites require:
- Synthetic tenants.
- Isolated namespaces.
- Deterministic operation IDs.
- Reliable cleanup.
- Zero external payment or notification side effects.
- Zero production credentials.

### 38.3. Assert Post-Failure Invariants Completely

For timeout-after-commit tests:
- At most one logical booking exists at the source.
- Retrying with the same `operationId` returns the identical canonical outcome.
- Zero duplicate charges occur.
- Operation ledgers reflect committed/`UNKNOWN`/failed accurately.

Do not merely assert HTTP 200.

## 39. Live-Incident Evidence Collection Runbook

### Step 1 — Bound the Impact

- Which services and endpoints?
- Which tenants and regions?
- Volume of failed requests, bad reads, and timeouts?
- Any privacy, security, or financial risk?
- Should a risky feature flag be turned off temporarily?

### Step 2 — Lock Down the Time Window

- Explicit UTC start/end with stated uncertainty bounds.
- Request, trace, and operation IDs.
- Clock sync status.
- Deploys, failovers, and config edits in the same window.

### Step 3 — Capture Effective Configuration

- App, driver, and JDK versions.
- Container image and config revisions.
- Region, cluster, and read/write consistency modes.
- Pools, retries, and timeout settings.
- Indexes, schemas, and TTL policies.
- Active feature flags.
- Redacted credentials/secrets.

### Step 4 — Capture Query/Operation Shapes

- Namespaces.
- Filters, key conditions, and parameter types.
- Projections, sorts, limits, and pagination.
- Read preferences and consistency.
- Transactions/sessions.
- Retry attempt counts.
- Error categories.
- Query plans when safe to collect.

### Step 5 — Capture Minimal Data State

- Pseudonymized keys and tenant scopes.
- Source versions and status fields.
- Cache and projection versions.
- Tombstone/TTL context.
- Expected vs. actual outcomes.
- Snapshot boundaries.
- Concurrent competing operations.

### Step 6 — Assemble the Causal Timeline

- Cite the evidence source for every timestamp.
- Separate facts from hypotheses.
- Mark unknown commit states as `UNKNOWN`.
- Align clocks, correlation IDs, and versions.

### Step 7 — Protect Collected Artifacts

- Encrypt the evidence store.
- Enforce tight ACLs and retention limits.
- Store hashes and integrity metadata.
- Never paste raw secrets or PII into tickets.
- Document applied redaction rules.

### Step 8 — Build the Synthetic Fixture

- Preserve types, sizes, versions, and orderings triggering the bug.
- Preserve data skew when diagnosing performance.
- Include concurrency/fault triggers.
- Pin deterministic seeds.

### Step 9 — Run the Reproduction

- Log trial IDs and outcomes.
- Compare control vs. faulted runs.
- Monitor client and source metrics.
- Keep live production data untouched.

### Step 10 — Confirm Root Cause

- Evidence matches the failure signature.
- Changing the causal variable toggles the bug cleanly.
- Regression test fails pre-fix and passes post-fix.
- Zero invariant or side-effect regressions appear.

## 40. Complete End-to-End Incident Narrative

**Scenario:** During a 15-minute peak spike for a large tenant, `GET /booking` intermittently returns `CONFIRMED` right after `POST /cancel` returned HTTP 200.

### 40.1. Initial Evidence

- UTC window: `10:00–10:15`.
- `POST /cancel` with `operationId=OP-901` succeeded.
- Source document `v21` shows `CANCELLED`.
- `GET` request `R-902` returned `v19` (`CONFIRMED`).
- Read path checks Caffeine L1, Redis L2, and search projection.
- App `v5` deployed only in `cell-2`.
- L2 cache TTL is 10 minutes.
- CDC p99 lag rose inside the window.
- A hot key was recently invalidated.

### 40.2. Candidate Hypotheses

1. Secondary read preference / replica lag.
2. Stale cache entry missed invalidation.
3. In-flight cache loader reading `v19` overwrote cache after invalidation.
4. Search projection had not yet ingested the CDC event.
5. Tenant cache-key collision/mismatch.
6. App `v5` switched to an eventual read path.

### 40.3. Evidence Needed to Disambiguate

- Did `R-902` serve from source, L1/L2 cache, or search index?
- What version did Redis hold at `R-902`?
- What invalidation watermark/`eventId` applied?
- What version did Search hold?
- What were CDC checkpoint and lag?
- Effective config and flags in `cell-2`?
- Exact query fingerprint and tenant scope?
- Did an in-flight loader start before `POST /cancel` committed?

### 40.4. Minimal Reproduction

Given:
- Source at `v19`.
- Reader starts loading `v19`.
- Barrier pauses reader right before cache fill.
- Writer commits `v20`/`v21` and bumps invalidation watermark.
- Reader resumes cache write.
- Assert cache never accepts/serves `v19` as fresh.

When old app code accepts the stale fill while patched code carrying a version fence rejects it, you have both proved root cause and locked in a strong regression test.

### 40.5. Conclusions Never to Rush Into

- `"Database rolled back"` simply because `GET` saw an older version.
- `"Cache bug"` merely because caches exist.
- `"CDC dropped events"` merely because search lagged.
- `"Fixed!"` merely because restarting pods cleared symptoms.
- `"Data corruption"` before reconciling commit boundaries and versions.

## 41. Common Pitfalls

1. **"One error screenshot suffices to reproduce."** Misses environment, timing, query, and data state.
2. **"Timestamps don't need timezones."** Causes cross-region misalignments.
3. **"Java `nanoTime` is a global clock."** Strictly intra-JVM durations only.
4. **"Log A printed before Log B proves A committed first."** Ignores clock skew and async log flushes.
5. **"Client sent the write means DB committed it."** Insufficient proof.
6. **"Socket timeout means rollback."** Leaves an `UNKNOWN` outcome.
7. **"Log says success means users see updates."** Ignores caches, indexes, and UI refresh.
8. **"The YAML in Git is runtime config."** Misses env overrides and remote flags.
9. **"Recording version string alone suffices."** Capture image digests and config revisions.
10. **"Driver defaults stay identical across versions."** Always verify explicitly.
11. **"Same query name means identical execution."** Bind types and values vary.
12. **"Same filter means identical access path."** Indexes and stats differ.
13. **"Post-incident `explain` shows incident-time plans."** Plans shift afterward.
14. **"`explain` is always zero-cost."** Execution explain modes burn real resources.
15. **"Sort order doesn't matter for pagination repros."** Missing tie-breakers are often the exact trigger.
16. **"Query `LIMIT` doesn't affect bugs."** Alters plans and paging boundaries.
17. **"Just log raw queries fast."** Leaks PII and credentials.
18. **"Replace everything with `'REDACTED'`."** Destroys types, lengths, and nulls.
19. **"Clean mock data still triggers legacy bugs."** Clean data often masks bad historical types.
20. **"`null` and missing fields behave identically."** Engines and codecs diverge.
21. **"`Decimal` and `double` are equivalent."** Loses precision and rounding semantics.
22. **"One staging row reproduces performance issues."** Skew and volume are triggers.
23. **"All replicas read identical state immediately."** Replication lag applies.
24. **"GSI miss means the base item doesn't exist."** GSIs update asynchronously.
25. **"Cache hit proves source still matches."** Stale cache entries exist.
26. **"Logical TTL expiry means storage reclaimed instantly."** Compaction lags behind expiry.
27. **"Event lag means lost events."** Often just backlog.
28. **"Current source snapshot rebuilds full event history."** Intermediate transitions vanish.
29. **"One query timeout proves the DB is slow."** Pools, GC, and network also stall.
30. **"Low DB time proves low API latency."** App queues and callbacks dominate tails.
31. **"Failed to reproduce means no bug exists."** Often missing preconditions or scale.
32. **"Adding `Thread.sleep` makes race tests deterministic."** False; use explicit barriers.
33. **"More logging always helps."** Observer effects mask timing races.
34. **"1% trace sampling catches rare failures."** Easily misses tail bugs.
35. **"Raw stack traces are always safe to archive."** Can expose internal params or payloads.
36. **"Plain SHA-256 of emails anonymizes users."** Vulnerable to dictionary reversal.
37. **"Kubernetes Secret base64 is encryption."** It is plain encoding.
38. **"Heap dumps never contain secrets."** Active credentials sit right in memory.
39. **"A SQL-like statement covers NoSQL diagnosis."** Partitioning, indexes, and consistency differ.
40. **"Copy production dumps freely for debugging."** Breaches privacy/access rules.
41. **"Passing after a quick patch proves root cause."** Needs a failing pre-fix baseline.
42. **"Restart cleared the bug, so it's fixed."** Restarts wipe transient state and hide clues.
43. **"Clean load-test p99 proves capacity."** Closed-loop testers throttle on stalls.
44. **"No need to log retry attempts."** Physical retries shift both load and state.
45. **"Stale DB read is always a DB bug."** Check the endpoint's consistency contract first.
46. **"NoSQL write success guarantees immediate search visibility."** Projections lag.
47. **"Put every credential in incident docs for quick debugging."** Severe security violation.
48. **"Hashing artifacts proves original telemetry accuracy."** Only proves post-collection integrity.
49. **"Default debugging starts with full prod scans."** Overloads clusters and exposes PII.
50. **"Just ship the code fix; skip regression fixtures."** Guarantees bugs return later.

## 42. Practice Exercises: Building an Evidence Pack and Reproducing NoSQL Failures

A Java 21 application uses:
- MongoDB as the authoritative Bookings source.
- Redis L2 + Caffeine L1 caches.
- DynamoDB for an auxiliary business table.
- OpenSearch as the search read model.
- A CDC relay syncing source → search.
- Three regions with multiple pods each.
- TTLs, `v1→v3` schema evolution, and secondary reads.
- Sporadic stale reads alongside write timeouts that may have committed.
- Multi-tenant production data containing PII.

### Part A — Capturing Time Windows

A user reports `"roughly 17:00 Vietnam time on November 14, 2026."`

1. Convert to exact UTC given `+07:00`.
2. Express the `±10 minute` uncertainty window.
3. What should `System.nanoTime` measure?
4. Why can you never subtract raw `nanoTime` across two pods?
5. What milestones must source commits and replica applies record?

**Hint:** `17:00 +07:00` equals `10:00Z` the same day.

### Part B — Capturing Effective Configuration

Design a manifest containing:
- Build commit, image digest, JDK, driver.
- Replica/region/cluster aliases.
- Read/write consistency settings.
- Pool timeouts and max sizes.
- Cache TTLs.
- Index revisions.
- Feature flags.
- Auth principal aliases.
- Zero passwords or tokens.

Explain why `application.yml` in Git alone is insufficient.

### Part C — Query Descriptor

An endpoint skips a booking on Page 2. Capture:
- Filter/predicate shape.
- Parameter types.
- Sort/collation.
- Limit/page tokens.
- Index/execution plan.
- Read preference.
- Snapshot boundary / tied `createdAt` scenarios.

Design a synthetic dataset triggering duplicate/missing rows cleanly.

### Part D — Legacy Data Types

Records exhibit:
- `amountMinor` stored as string in `v1` and `long` in `v3`.
- Nullable `createdAt`.
- Unicode characters in `bookingId`.
- Omitted optional fields.

1. Write typed metadata shapes.
2. Build PII-free fixtures.
3. Why shouldn't you normalize all records into modern JSON upfront?
4. Test serialization/deserialization round-trips.
5. Record schema policy versions.

### Part E — Cache Race

- Reader A loads `v7` and pauses.
- Writer B commits `v8` and invalidates.
- Reader A writes `v7` into cache.

Design the timeline, barrier synchronization, and version watermark assertion.

### Part F — `UNKNOWN` Commit

- `POST /booking` times out at 2 seconds.
- Same user retries.
- First attempt may already have committed at the source.

1. Which IDs must you capture?
2. Can you conclude it rolled back?
3. What role does the idempotency ledger play?
4. Design a dropped-ACK fault test.
5. Which invariant verifies zero double-bookings?

### Part G — Source vs. Search

- MongoDB holds `v21`.
- Search holds `v19`.
- CDC lag is 3 seconds.
- `GET` arrives 500 ms after write.

1. Is this definitely a bug?
2. How do read-your-writes vs. eventual consistency contracts differ?
3. Which timestamps and versions should you record?
4. When can you legitimately suspect CDC event loss?
5. How do you check search refresh cycles and index aliases?

### Part H — Performance

One tenant has a partition 100x larger than median; p99 spikes during compaction.

1. Why does a 1,000-row staging fixture fail to reproduce?
2. Which partition-cardinality and tombstone metrics are needed?
3. How do client pool waits differ from server processing time?
4. How do you test load safely without melting shared environments?
5. If load generators stall, how must you log planned/sent/completed counts?

### Part I — Security

An engineer intends to attach full MongoDB and JVM heap dumps to a public bug ticket.

1. List the risks.
2. What minimal telemetry should be collected instead?
3. How do you generate synthetic/pseudonymous fixtures?
4. Who should access raw forensic artifacts when strictly necessary?
5. Define retention, auditing, and secret-redaction controls.

### Part J — Fault Injection

Draft scenarios for:
1. Network delay.
2. Lost ACK after source commit.
3. MongoDB replica lag.
4. Redis eviction.
5. CDC pause.
6. Search index refresh delay.
7. JVM GC pause.
8. Connection pool exhaustion.
9. TTL expiry boundary.
10. Missing index.
11. Legacy schema record.
12. Clock skew.
13. Concurrent conditional writes.
14. Pagination with duplicate sort keys.
15. Region failover.

For each fault specify:
- Setup.
- Captured timestamps.
- Config version.
- Query fingerprint.
- Data fixture.
- Expected vs. actual.
- Invariant assertion.
- Recovery/reset cleanup.

### Part K — Incident Evidence Packet

Author a YAML/JSON packet containing:
- `incidentId`.
- UTC time window.
- Request/trace/operation IDs.
- Effective environment.
- Sanitized query shape.
- Source/cache/search versions.
- Evidence references.
- Known vs. `UNKNOWN` facts.
- Hypotheses.
- Repro fixture ID and seed.
- Reproduction attempts and outcomes.
- Privacy classification.

### Part L — Critical Review

A colleague says:

> "The bug only happens occasionally, so let's log the full raw query and response, dump the whole database, and retry. Taking a screenshot of the config file in Git is enough. If staging doesn't reproduce it, users probably misclicked. Restart pods and flush Redis to clear it. And a timeout means the DB wrote nothing, so retrying writes freely is safe."

Identify the flaws regarding:
- PII/secret exposure.
- Runtime config drift.
- Data shapes and skew.
- Replica/read consistency.
- Races and observer effects.
- `UNKNOWN` commit outcomes.
- Idempotency.
- Lost evidence after restarts/flushes.
- Fixture/clock/trace discipline.
- Permanent regression tests and production safety.

### Solution Guide

A complete plan covers:
- Capturing **UTC windows + monotonic durations** joined with request, operation, and trace IDs.
- Recording **effective config** and redacted deployment, driver, index, and schema revisions.
- Capturing **query shapes, bind types, consistency modes, pagination, retries**, and safe `explain` plans.
- Building **synthetic fixtures** preserving types, sizes, versions, TTLs, and concurrency triggers.
- Aligning unified timelines across source, cache, index, and CDC while separating facts from hypotheses.
- Running controlled reproductions using explicit barriers/fault injection in permitted environments.
- Writing failing invariant regression tests before patching code.
- Archiving artifacts in access-controlled, hashed, retention-bound evidence vaults free of leaked secrets.
- Documenting explicitly whenever reproduction remains incomplete alongside missing preconditions.

## 43. NoSQL Diagnosis Readiness Checklist

1. **Do failing flows attach `requestId`/`traceId`/`operationId`?**
2. **Are timestamps UTC with offsets and clear uncertainty windows?**
3. **Are intra-process durations measured with monotonic clocks?**
4. **Is clock skew/uncertainty documented when correlating nodes?**
5. **Are attempt, ACK, commit, and visibility times kept separate?**
6. **Are authoritative sources distinguished from read models and caches?**
7. **Are actual runtime build, container, JDK, and driver versions captured?**
8. **Is effective runtime config recorded rather than only Git manifests?**
9. **Are feature flags and rollout percentages captured at incident time?**
10. **Are cluster, region, shard, and replica aliases recorded?**
11. **Are consistency modes, read/write concerns, and session settings recorded?**
12. **Are pool caps, retries, deadlines, and timeouts recorded?**
13. **Are schema, serializer, and index revisions recorded?**
14. **Are TTL, cache, compaction, and repair states captured when relevant?**
15. **Do query descriptors include filter/key predicates, projections, sorts, and limits?**
16. **Are bind parameter types and boundary shapes documented?**
17. **Are pagination tokens and cursor semantics documented?**
18. **Are query plans/`explain` outputs collected safely within capacity budgets?**
19. **Are `sourceVersion`/ETag/conditional values captured?**
20. **Are expected vs. actual outcomes and invariants explicit?**
21. **Are source, cache, and index versions tracked independently?**
22. **Do minimal datasets retain `null`, missing, and legacy-typed fields?**
23. **Do performance repros preserve partition skew, scale, and cardinality?**
24. **Are TTL, timezone, and clock-boundary edges covered?**
25. **Are concurrent actors, interleavings, and transaction boundaries recorded?**
26. **Are post-commit timeouts classified accurately as `UNKNOWN`?**
27. **Are idempotency keys and per-attempt retry IDs recorded?**
28. **Are CDC lag and index visibility tracked whenever projections diverge?**
29. **Are client pool/GC/network delays separated from DB execution times?**
30. **Are p99, error, retry, and pool-wait metrics preserved over tight windows?**
31. **Is fault injection safely gated behind strict guardrails?**
32. **Are fixture seeds and deterministic barriers saved?**
33. **Are raw production secrets and PII excluded from logs and Git repos?**
34. **Do evidence stores enforce ACLs, encryption, hashes, and retention?**
35. **Are provenance metadata and redaction policies documented?**
36. **Do reports separate `FACT`, `HYPOTHESIS`, and `UNKNOWN` cleanly?**
37. **Are tested vs. untested conditions tabulated explicitly?**
38. **Is a failing invariant regression test written before patching?**
39. **Do teams avoid claiming root cause merely because a restart hid symptoms?**
40. **Are reproduction vs. non-reproduction confidence levels stated clearly?**

**Conclusion:** Hard-to-reproduce NoSQL bugs rarely stem from missing source code—they stem from missing **runtime execution context**. Reliable diagnosis captures **timezone-aware timestamps alongside monotonic durations**, **effective runtime versions and configs**, **full query shapes with parameter types, access paths, and consistency modes**, and **minimal datasets preserving schemas, versions, TTLs, distributions, and critical concurrency interleavings**. Join them via **`requestId`, `traceId`, `operationId`, and source versions** to assemble an evidence-backed timeline separating observations from hypotheses and source faults from cache/CDC/index lag. Use synthetic fixtures, gated fault injection, and invariant regression assertions to reproduce failures safely without exposing customer PII or secrets. Ultimately, a trustworthy report states clearly **what was proven, what remains unknown, how to re-run the test, and how post-fix metrics verified recovery**—rather than offering one raw error line and a restart that erased all clues.
