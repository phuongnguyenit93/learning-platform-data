# Retention Policies, Data Cleanup, and Capacity Growth Monitoring

Retention determines how long traces are kept; the data cleanup process turns that expiration period into actual reclaimed resources. In Jaeger v2, these two must be designed alongside the OTLP ingest path, processing pipeline, and storage backend. Configuring a retention period without monitoring deletion jobs can still allow disk usage to grow until new trace writes are impacted. Conversely, deleting data too early can destroy evidence needed to investigate incidents.

Jaeger v2 uses an OpenTelemetry Collector-based architecture. Receivers ingest spans, processors can filter or sample, exporters forward data to backends, and query components read traces from configured stores. Retention policies are typically enforced by the storage backend or the backend's lifecycle management mechanism. Therefore, you must identify clearly where policies live, how expired data is deleted, and when physical disk space is actually reclaimed. Component names, configuration options, and retention capabilities vary by backend, version, and Jaeger distribution.

## 1. Distinguish Sampling, Retention, and Data Cleanup

These three mechanisms affect data at different stages:

| Mechanism | When It Acts | Purpose | Question to Answer |
|---|---|---|---|
| Sampling | Before or during the trace processing pipeline | Decide which traces/spans are stored | Which traces must be kept for observation and investigation? |
| Retention | After data has been written | Define how long data remains stored and queryable | How long is data retained? |
| Data cleanup | When data expires or is selected for deletion | Remove old data and reclaim resources | Has expired data been deleted and space reclaimed? |

Sampling reduces the volume of data entering the store. Retention bounds the duration over which data accumulates. Data cleanup executes removal of expired data via backend mechanisms. Do not use sampling in place of retention: lowering the sampling rate does not delete old traces already stored. Nor should setting retention be treated as proof that data is deleted immediately.

A typical lifecycle:

```mermaid
flowchart LR
    A["Applications send OTLP"] --> B["Collector: receivers and processors"]
    B --> C["Exporter writes traces"]
    C --> D[("Storage backend")]
    D --> E["Active retention period"]
    E --> F["Data expires"]
    F --> G["Deletion job / TTL / lifecycle"]
    G --> H["Physical space reclaimed"]
    D --> I["Jaeger Query"]
    E --> I
```

There can be a lag between when data expires logically and when the backend frees disk space. For instance, TTL may mark records as expired while data files remain until compaction runs. An index transitioned to a pending-delete state may also remain if the lifecycle task fails or awaits its schedule.

## 2. Defining a Retention Policy

A sound policy should stem from operational objectives and trace usage requirements. Do not pick retention duration based solely on currently available disk.

### 2.1. Criteria for Choosing Retention Duration

- **Incident detection time:** traces must be kept long enough for operations teams to detect, triage, and start investigating incidents.
- **Release cadence:** systems with long release cycles or requiring before/after deployment comparisons may need longer retention.
- **Load characteristics:** high-traffic services generate data rapidly; the same retention window can consume vastly different storage across environments.
- **Query patterns:** recent traces are queried frequently; older data may only be needed for on-demand investigations.
- **Cost and backend capacity:** retention duration must fit storage capacity, write throughput, query performance, and replica costs.
- **Data governance requirements:** identify internal requirements on storage, access permissions, sensitive data, and deletion workflows when required.

Differentiate retention by environment and service criticality. Development or test environments rarely need traces kept as long as production. If the backend supports partitioning by tenant, index, or dataset, separate policies can apply, provided Jaeger queries and deletion mechanisms align with those boundaries.

### 2.2. Define Policies as Verifiable Attributes

Each policy should specify:

| Attribute | Details to Define |
|---|---|
| Scope | Applicable cluster, tenant, service, environment, index, or keyspace |
| Retention period | Number of days/hours measured from which timestamp |
| Expiration mechanism | TTL, lifecycle policy, partition/index drop, or equivalent backend mechanism |
| Execution schedule | Continuous, periodic, or scheduled |
| Reclamation time | Acceptable lag between expiration and physical space recovery |
| Exceptions | Data retained longer under an approved process |
| Verification | How to prove old data expired and storage decreased |
| Owner | Team responsible for configuring, monitoring, and troubleshooting |

Define the age reference point. Usually retention relies on when the span or index was written, though these two timestamps are not always identical. Late-arriving traces, replayed data, or clock skew can make deletion results differ from expectations. For daily indices, account for index creation time versus actual span occurrence time.

### 2.3. Example of Choosing Retention by Objective

Suppose an operations team needs to search traces to investigate incidents within two weeks of occurrence. A 14-day policy can serve as a starting point for sizing. Before applying it, check:

1. Whether incidents might be discovered after more than 14 days.
2. Whether investigations require comparing against older releases.
3. Whether daily storage growth permits retaining data for that window.
4. Whether the backend can delete on time while maintaining stable query performance.
5. Whether any datasets or environments require different retention windows.

After applying, monitor real data across multiple retention cycles. If storage does not stabilize around expected levels, examine ingestion, index overhead, replication, and deletion progress before changing the retention period.

## 3. Implementing Retention by Backend

Jaeger v2 should not be viewed as a universal retention timer across every datastore. Enforcement depends on the configured backend. Manage policies at the responsible layer and verify that the configuration applies to the exact indices, tables, or partitions Jaeger actually uses.

### 3.1. Elasticsearch and OpenSearch

With Elasticsearch or OpenSearch, Jaeger data is typically stored in indices structured by the storage implementation or deployment config. Index lifecycle management mechanisms such as Elasticsearch ILM or OpenSearch ISM can be used if supported by the backend and index layout.

A lifecycle policy typically includes phases:

- **Hot:** indices receiving writes and serving frequent queries.
- **Warm:** data written less often; resources can be reduced or structures optimized depending on backend capabilities.
- **Cold or low-cost storage tier:** used only when architecture and query requirements allow.
- **Delete:** deletes indices once expiration conditions are met.

Points to check:

1. Whether the policy is created and attached to the right index templates or managed indices.
2. Whether new indices automatically inherit the policy after rollover.
3. Whether rollover conditions are based on age, size, or document count, and fit the ingest rate.
4. Whether the delete phase uses correct timing conditions and avoids deleting active indices.
5. Whether aliases, templates, and index naming rules remain valid after rollover.
6. Whether lifecycle tasks are failing, retrying persistently, or stalled due to insufficient space.

Do not assume a policy attached to current indices automatically applies to all future indices. Check templates and newly rolled-over indices. Also verify how the backend computes index age: a daily index may contain late-arriving spans or data with timestamps differing from creation day.

Before deleting an index, identify precisely which indices belong to Jaeger, the time range contained, and their role in aliases or queries. Do not use broad wildcard manual deletes without verifying target indices. For production data, policy changes should include previewing affected indices and an appropriate recovery plan.

### 3.2. Cassandra

Cassandra typically uses TTL to determine data lifetime. On write, records can be assigned expiration per table config or write operation. Inspect the Jaeger storage implementation's config to see how TTL applies to span, dependency, and auxiliary tables.

TTL expiration does not mean disk space is immediately reclaimed. Cassandra marks expired data with tombstones; physical removal depends on compaction, tombstone grace periods, and replica state. Therefore, monitor:

- Actual TTL for each data type Jaeger writes.
- Tombstone counts, SSTables, and compaction pressure.
- Compaction backlog and processing rate.
- Per-node disk usage and data distribution.
- Repair status and consistency across replicas.
- Cluster tombstone settings and tombstone grace periods.

Do not shorten tombstone grace periods or alter compaction solely to shrink disk faster without understanding the impact on out-of-sync replicas. In Cassandra, maintain proper repair and compaction schedules to avoid unsafe data resurrection or elevated read costs.

### 3.3. Other Backends

If Jaeger runs with another backend, look up that backend's official retention mechanism. Some systems manage lifecycles by partition or table; some use per-record TTL; some require separate delete jobs. Determine whether expiration runs automatically, is observable, and reclaims physical storage.

Do not copy ILM, ISM, or TTL configurations verbatim from one backend to another. The same retention concept can differ in age calculation, scope, deletion method, and reclamation lag.

## 4. Organizing Safe Data Cleanup

Data cleanup requires clear boundaries to avoid deleting traces still within retention or disrupting active writes.

### 4.1. Identify the Expired Dataset

Before deletion, identify:

- Relevant backend, cluster, index/table/partition, and tenant.
- Expiration timestamp and timezone used for calculation.
- Whether late-arriving or replayed data falls inside the deletion set.
- Indices currently accepting writes or pointed to by aliases.
- Required copies, snapshots, and archives per system policy.

With daily indices, clarify whether retention measures from index creation date or span timestamp. With TTL, confirm actual TTL on both new and old data. Do not conclude a policy is working solely from declared config; verify backend metadata or live behavior.

### 4.2. Step-by-Step Execution

1. **Preview:** list indices, tables, or partitions scheduled for expiration; confirm scope and timestamps.
2. **Check health:** ensure the backend is healthy and replication and background tasks are not abnormal.
3. **Confirm policy:** verify the policy is attached properly and does not touch active write indices.
4. **Execute:** let lifecycle or TTL run through supported mechanisms; if manual deletion is unavoidable, use a strictly bounded procedure and verify targets first.
5. **Monitor:** observe deletion errors, retries, tombstones, compaction, shards, and storage.
6. **Verify:** check that old data is no longer queryable within the expired range and physical storage drops within expected lag.
7. **Record:** log timestamp, scope, outcome, exceptions, and owner.

For broad changes, test in staging or on a small dataset first. If the backend supports snapshots or backups, verify recoverability per policy before deleting production data.

### 4.3. Distinguish Logical Deletion from Physical Reclamation

This distinction is crucial when evaluating retention effectiveness:

- **Logical deletion:** data has expired or is no longer returned by queries.
- **Structural deletion:** indices or partitions are removed from backend metadata.
- **Physical reclamation:** blocks, segments, or data files are freed so available disk increases.

These three states can occur at different times. A query not finding traces is insufficient proof that disk space was freed. Conversely, disk usage not dropping immediately after TTL expires is not necessarily a bug if the backend needs compaction or garbage collection.

Do not rely solely on filesystem usage to conclude retention failed. Combine backend logical metrics, background task status, and actual per-node or per-volume disk usage.

## 5. Monitoring Capacity Growth

Growth monitoring tells you how fast data is growing, how long until limits are hit, and whether retention keeps usage within projections.

### 5.1. Metrics to Collect

| Group | Metrics | Usage |
|---|---|---|
| Ingestion | Received spans, sent spans, send failures | Explain input data fluctuations |
| Data | Record/span counts, index/table sizes | Measure logical data growth rate |
| Capacity | Bytes per index, node, volume, or PVC | Track physical utilization |
| Retention | Age of oldest data, overdue indices, TTL-expired records | Confirm retention period enforcement |
| Cleanup | Lifecycle actions, TTL expirations, compaction backlog, delete errors | Detect slow data cleanup |
| Backend | Disk I/O, CPU, heap, shards/partitions, tombstones | Explain write and delete overhead |
| Query | Latency and errors querying old/new traces | Confirm retention does not degrade queries |

Collect metrics per node and per index/tenant if supported by the backend. Cluster-wide total storage can hide a single full node or hot shard. On Kubernetes, monitor container filesystem usage, PersistentVolume/PVC usage, and remaining storage on hosting nodes; these three levels may have different limits.

### 5.2. Calculate Growth Rate and Time Remaining

Estimate growth rate from actual storage measurements:

\[
G = \frac{B_{t2} - B_{t1}}{t2 - t1}
\]

Where \(B_{t1}\) and \(B_{t2}\) are storage measurements at two points in time, and \(G\) is the average growth rate per unit of time. Choose an interval long enough to smooth out short bursts, rollovers, or compactions.

Given usable capacity \(C\), current usage \(B\), and positive growth rate \(G\), estimated time to threshold is:

\[
T_{remaining} = \frac{C - B}{G}
\]

For example, a cluster with 4 TB usable capacity, currently using 2.8 TB and growing an average of 60 GB/day. Linear approximate time to limit:

\[
\frac{4{,}000 - 2{,}800}{60} = 20\ \text{days}
\]

Numbers above are illustrative. In practice, storage may grow in steps due to replication, index overhead, and compaction. Use measured physical usage to forecast and factor in safe operational headroom; do not wait until the filesystem reaches 100% to act.

### 5.3. Verify Retention Using Real Data

A healthy retention policy typically exhibits:

- Oldest data age does not significantly exceed retention duration plus acceptable cleanup lag.
- Count of overdue indices or partitions does not grow continuously.
- Lifecycle actions or TTL tasks complete on schedule.
- Storage stabilizes around forecast levels under relatively steady load.
- After deletion cycles, disk drops or growth flattens according to backend characteristics.
- Queries within the retention window continue returning traces normally.

Do not expect the storage graph to drop smoothly after every deletion. Rollovers can create new indices before old ones are deleted; compaction can temporarily require extra space; new data continues arriving while old data is cleaned up.

## 6. Alerts and Dashboards for Retention

Dashboards should combine ingest, capacity, and cleanup progress. Watching only free disk percentage does not tell whether retention is working.

An operational dashboard may include:

| Section | Charts or Information |
|---|---|
| Ingestion | Span rate by service/environment, failed span exports |
| Storage growth | Bytes per node/index/PVC, daily growth rate |
| Retention age | Age of oldest data, retained time span |
| Lifecycle | Due indices/partitions, succeeded/failed actions, retries |
| Cleanup | Compaction backlog, tombstones, or pending deletions |
| Capacity forecast | Projected time to threshold, headroom |
| Query verification | Test queries inside and outside the retention window |

Create alerts for these conditions:

- Per-node or per-volume usage approaches safety thresholds.
- Storage growth rate exceeds baseline across multiple consecutive windows.
- Projected time to exhaustion is shorter than time needed to scale or remediate.
- Oldest data age exceeds retention plus acceptable lag.
- Indices/partitions are overdue while lifecycle actions fail to complete.
- Deletion errors, retries, or compaction backlogs rise persistently.
- PVCs near full or storage nodes face disk pressure.
- Verification queries find expired data still accessible, or data inside the retention window missing unexpectedly.

Alert thresholds should reflect baseline, SLOs, and team response times. Two tiers work well: early warning when growth rate or cleanup lag exceeds baseline; critical alert when remaining capacity cannot cover remediation lead time or the backend begins rejecting writes.

## 7. Operating Retention on Kubernetes

When Jaeger v2 and its backend run on Kubernetes, storage capacity can be constrained by PersistentVolumes, StorageClasses, node filesystems, or storage platform quotas. PVC expansion and online filesystem resizing depend on the provisioner and cluster setup.

Points to check:

- Requested vs. actual capacity of each PVC attached to the backend.
- Volume utilization and growth rate per pod/node.
- Whether the StorageClass supports volume expansion.
- Whether expanding a PVC requires extra actions for the filesystem to recognize added space.
- Whether Pods mount the right volumes after rollouts or rescheduling.
- Whether StatefulSets, replicas, and shard distribution cause one volume to grow faster than others.
- Whether node disk pressure and eviction warnings are monitored.

Do not treat increasing container `resources.requests` or `resources.limits` as expanding disk space. To expand storage capacity, inspect the PersistentVolumeClaim, StorageClass, and storage provider capabilities. Also never delete files directly inside backend volumes to free space; doing so can corrupt data or metadata. Use retention and data management mechanisms supported by the backend.

If the backend runs outside Kubernetes, continue tracking physical usage on nodes, filesystems, and underlying storage systems. Jaeger Query and Collector can stay up even while backend volumes approach capacity.

## 8. Diagnosing When Retention Fails to Work

When storage grows beyond projections or old traces persist, check in order to separate policy bugs, deletion task failures, and physical reclamation lag.

1. **Verify the active policy.** Read the policy from the backend and confirm it attaches to the right Jaeger indices, tables, partitions, or data.
2. **Check time references.** Determine whether age is calculated from span timestamp, write time, or index creation time. Check timezones and late-arriving data.
3. **Check new and old data.** Confirm TTL or lifecycle policies apply to new data; old data may need migration or separate handling.
4. **Check task status.** Inspect lifecycle actions, delete errors, retries, tombstones, compaction, and backlogs.
5. **Check index/partition scope.** Confirm rollover, templates, aliases, or tables are not missing new indices.
6. **Check per-node usage.** Identify which nodes or volumes are growing; avoid looking only at cluster totals.
7. **Separate logical deletion from physical reclamation.** Check if data is still queryable, then inspect compaction or file reclamation mechanisms.
8. **Verify with test traces.** Send new traces, note write and query times, and check data outside the retention window using backend-appropriate queries.

Common symptom patterns:

| Symptom | Causes to Investigate |
|---|---|
| Storage grows steadily despite retention configured | Policy not properly attached, new indices miss policy, or data lands in wrong scope |
| Overdue indices remain | Lifecycle action failed, delete condition not met, or scheduler not running |
| Expired traces unqueryable but disk stays high | Compaction, merge, or garbage collection incomplete |
| One node fills before others | Skewed shard/partition placement or one volume receives heavier load |
| PVC spikes after rollover | Multiple indices coexist during phase transition or rollover is too frequent |
| Data older than retention still appears | Age anchor, timezone, index naming, or query scope misconfigured |
| Data inside retention window missing | Over-aggressive delete policy, sampling, ingest failures, or backend errors |

If a policy is deleting valid data, prioritize halting or fixing the policy under change control. Before running manual deletions or expanding volumes, confirm impact scope and backend health. Afterward, re-verify logical data, physical space, and trace read/write operation.

## 9. Periodic Review Process

A clear operational schedule catches drift before datastores run out of space:

- **Daily:** inspect per-node/PVC usage, growth rate, write errors, lifecycle alerts, and cleanup backlogs.
- **Weekly:** compare actual growth against forecasts, check oldest data age, and confirm overdue indices/partitions were processed.
- **After every change:** re-check policies, templates, TTLs, rollover, sampling, replica counts, and dashboards.
- **Before upgrades:** verify storage configs, policy compatibility, and how the backend handles legacy data.
- **Periodically per plan:** test recovery procedures, verify trace queries inside the retention window, and drill near-full backend scenarios.

Maintain a baseline covering span rate, physical capacity, growth rate, retention period, cleanup lag, and query times. When traffic or architecture changes, update forecasts and re-evaluate appropriate retention windows.

## 10. Operational Completion Criteria

Retention and data cleanup can be considered operationally stable when:

- Retention periods are clearly defined per environment and data scope.
- The backend enforces policies for both existing data and new data after rollovers or schema changes.
- Expired data no longer appears in queries within the allowed window.
- Deletion tasks, TTLs, compactions, or lifecycles have no sustained backlogs.
- Physical capacity and growth rates stay within projections.
- Alerts fire early enough to scale or intervene before the backend exhausts disk.
- Traces inside the retention window remain writable and queryable.
- Clear owners, change procedures, and post-change verification evidence exist.

Retention is part of the tracing data lifecycle. In Jaeger v2, connect backend policies with OTLP traffic, sampling configuration, storage growth rate, and query behavior. By measuring both when data expires and when physical disk is reclaimed, operations teams can forecast capacity, retain traces long enough for investigation, and prevent storage exhaustion.
