# Cassandra and Key Characteristics to Evaluate for Jaeger

Jaeger needs a storage backend capable of continuously writing high volumes of spans, retrieving traces by ID, and searching traces by conditions such as service, operation, time, duration, or tags. Cassandra is a distributed wide-column database designed for horizontal scaling and handling write/read workloads across multiple nodes. It can be a viable choice for Jaeger systems requiring data distribution across multiple machines or data centers, but operating it requires understanding its data model, replication, consistency, compaction, and cluster maintenance.

Do not choose Cassandra solely because it can store large data volumes. Evaluate how Jaeger queries data, ingest rate, retention, span size, service count, tag cardinality, recoverability, and the operations team's capabilities. Cassandra is optimized for queries designed around partition keys; it is not an arbitrary search store like a search engine. Jaeger's storage schema must be created and upgraded for the exact version and match the queries Jaeger supports.

This article explains how Cassandra works, its role in Jaeger v2, factors to evaluate before deployment, how to manage retention and capacity, and operational procedures and diagnostics when trace writes or searches encounter issues.

## 1. Where Does Cassandra Sit in the Jaeger v2 Architecture?

Jaeger v2 receives traces through an OpenTelemetry Collector-based pipeline. Applications send OTLP to receivers; processors can normalize, filter, or sample; exporters write spans to the configured backend. With a Jaeger v2 distribution packaging a Cassandra-capable storage extension, Cassandra stores traces and auxiliary data needed by the Query service for searching.

~~~text
Applications / OpenTelemetry SDK
            |
            | OTLP
            v
       Jaeger v2
            |
            v
    Receiver / Processors
            |
            v
    Jaeger storage exporter
            |
            v
       Cassandra cluster
       /       |        \
    Node A   Node B    Node C
            |
            v
       Query service
            |
            v
         Jaeger UI
~~~

The diagram depicts logical roles. In real deployments, the query service may run in a separate Jaeger process from the collector/ingester; multiple replicas can access Cassandra concurrently. Do not assume every Jaeger v2 image bundles the same storage extensions or the same Cassandra schema. Verify the components inside the image, version-specific configuration, and matching migration documentation.

Cassandra does not replace the receiver, processors, or the Query service. It stores data for Jaeger to query. If Cassandra is healthy while the OTLP receiver receives no spans, traces still will not appear. If the exporter writes successfully while the Query service uses the wrong keyspace or schema, data may exist without appearing through the UI.

## 2. Cassandra Is a Wide-Column Database

Cassandra organizes data into keyspaces, tables, partitions, and rows. Unlike traditional relational databases, Cassandra's data model is designed around the queries to be served. Partition keys determine which replicas data is distributed to; clustering columns determine how rows are sorted within a partition.

A Cassandra cluster typically exhibits these characteristics:

- Multiple nodes participate in storing and serving requests.
- Data is distributed across token ranges based on the partition key.
- Replication factor defines the number of data copies.
- A coordinator node receives requests and coordinates reads/writes to replicas.
- Commit logs and memtables handle writes; SSTables persist immutable data on disk.
- Compaction merges SSTables and processes old versions of data.
- Repair synchronizes replicas to detect and reconcile diverging data.

Cassandra has no single master node coordinating all operations. This distributed model avoids a central control bottleneck, yet demands careful design of partitions, replication, and consistency.

## 3. Why Can Cassandra Fit Jaeger?

Tracing workloads are write-heavy: every request can generate many spans, each sent upon completion. The system must also read by trace ID and search traces over a time window. Cassandra can fit when:

- Span ingest volume is high and write load must be spread across many nodes.
- Data requires replication for node fault tolerance.
- The organization operates multi-node clusters and has Cassandra administration expertise.
- Query workloads match the Cassandra schema supported by Jaeger.
- Retention and capacity can be forecast, planned, and controlled.
- Multi-rack or multi-data-center deployment is needed for availability policies.

These benefits do not automatically guarantee low latency or low cost. As span volume grows, index data, compaction, repair, and search queries also grow. Cassandra demands CPU, RAM, disk IOPS, network bandwidth, and reserve space for compaction. Evaluate using representative workloads rather than application requests/second alone.

## 4. Jaeger's Query Model Must Align with the Schema

Jaeger generally needs two categories of operations:

1. **Read trace by trace ID:** fetch spans belonging to a specific trace to render timelines and parent-child relationships.
2. **Search traces:** filter by service, operation, time window, duration, and supported tags/attributes.

Cassandra performs well when queries map to pre-designed partition keys and clustering columns. Arbitrary querying across all attributes is not Cassandra's native strength. Accordingly, Jaeger's storage schema maintains trace data along with tables/indexes serving searches across supported dimensions.

This leads to several consequences:

- Trace ID lookups typically follow a different access path than searches by service/tags.
- Multi-dimensional searches or wide time-range scans can consume far more resources than reading a specific trace.
- Not every span attribute becomes an efficient search filter.
- High-cardinality tags can bloat indexes and increase write costs.
- Schema changes must follow the Jaeger release's migration procedure; do not add arbitrary indexes manually.

Before deploying, list the queries the operations team actually runs: service/operation, time range, duration, error/status, HTTP route, tenant, or allowed business tags. Cross-check against the search features and schema supported in the specific Jaeger version.

## 5. Replication Factor and Cluster Topology

Replication factor (RF) specifies how many replicas Cassandra maintains for each partition in a keyspace. Higher RF increases fault tolerance but increases storage footprint and write amplification.

For example, a production keyspace may use `NetworkTopologyStrategy` and specify RF per data center:

~~~sql
CREATE KEYSPACE jaeger_v1
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3,
  'dc2': 3
}
AND durable_writes = true;
~~~

This illustrates a keyspace managed by the deployer. Do not run this command if Jaeger's schema tool already creates the keyspace or if the keyspace name/replication policy differs. Follow the schema migrations and configuration of the deployed Jaeger release.

In multi-rack or multi-data-center production deployments, `NetworkTopologyStrategy` is usually preferable over `SimpleStrategy` because it enables topology-aware replica placement. `SimpleStrategy` suits only testing environments or trivial topologies; do not use it as the default for multi-rack production clusters.

When selecting RF:

- Determine the number of nodes and racks in each data center.
- Ensure replicas are spread across racks to reduce correlated domain failures.
- Calculate capacity as raw data multiplied by RF, plus overhead.
- Pick consistency levels aligned with RF and latency goals.
- Verify failover policies and availability when losing a node/rack.

RF is not the total node count needed for every availability level. A cluster with RF=3 still needs enough nodes and proper topology to place three copies across distinct failure domains.

## 6. Consistency Levels and Read/Write Trade-Offs

Cassandra allows configuring consistency levels per request. The consistency level dictates how many replicas must respond before the coordinator considers an operation successful. Common levels include `ONE`, `LOCAL_ONE`, `QUORUM`, `LOCAL_QUORUM`, and `ALL`.

With RF=3 in a single data center:

- `ONE` requires one replica response.
- `QUORUM` typically requires two replica responses.
- `ALL` requires all three replicas to respond.

If write acknowledgments are \(W\) and read acknowledgments are \(R\), the condition \(W + R > \text{RF}\) guarantees overlap between read and write replica sets under the corresponding quorum model. This is basic reasoning; multi-DC, local consistency, hinted handoff, and repair must be considered separately.

| Consistency Level | Characteristics | Trade-Offs |
|---|---|---|
| `ONE` / `LOCAL_ONE` | Fewest replicas must respond | Lower latency, may read stale data |
| `QUORUM` | Waits for majority of replicas | Balances consistency and fault tolerance |
| `LOCAL_QUORUM` | Waits for quorum in local DC | Useful for locality-first workloads; understand cross-DC data behavior |
| `ALL` | Waits for all replicas | Strictest acknowledgment but fails easily when one replica is unavailable |

Do not choose a consistency level solely to score faster benchmarks. Evaluate the consequences when newly written spans are not immediately readable, when a node disconnects, or during cross-DC failures. The consistency settings used by Jaeger's storage extension depend on version and driver; consult the official release documentation rather than guessing from CQL examples.

## 7. Partition Keys, Load Distribution, and Hot Partitions

Partition keys determine how data is distributed across Cassandra. If many writes concentrate on a few partitions, a node or token range can become a hot spot. Jaeger's schema must balance trace ID reads against searches by service/time/tag.

Factors to evaluate:

- Are trace IDs distributed evenly enough?
- Can service/operation indexes concentrate into oversized partitions?
- Do time buckets split data across appropriately sized windows?
- Does one ultra-high-traffic service create a hot partition or hot node?
- Can partition sizes grow excessively over the retention period?
- Do wide time-range queries scan too many partitions?

Do not alter partition keys in Jaeger's schema on your own just to fix a hot node. The schema is part of the storage implementation; modifying it can prevent the query service from reading old data or complicate migrations. First collect per-node metrics, partition sizes, latencies, compactions, and query workloads; then review Jaeger-supported schema/version options and mitigations.

## 8. Retention and TTL

Traces typically hold high value during an investigation window and can afterward expire under a retention policy. Cassandra supports TTL (time to live) at the data level. Upon TTL expiration, data becomes a tombstone and is physically purged later during appropriate compaction; it does not necessarily vanish from disk at the exact expiration second.

For Jaeger, distinguish among:

- Span/trace data.
- Index data serving searches.
- Dependency data or supplementary metadata if used by the schema.
- Data kept for archive or other functions.

Retention across related tables must stay synchronized. If indexes expire before spans, traces remain in storage yet cannot be found via search queries. If spans expire before indexes, indexes point to nonexistent data. Exact TTL configuration depends on the Jaeger release's schema and storage extension.

Define:

1. Desired retention per investigation needs and data policies.
2. TTL for spans and associated tables/indexes per supported schema.
3. Reserve time for compaction and tombstone eviction.
4. Average and peak ingest rates to size capacity.
5. Handling for archived traces or data requiring longer preservation.

Do not set TTL directly via CQL on Jaeger tables without understanding schema and index impact. Use the storage configuration/schema tools for the matching release, then verify search queries once TTL begins taking effect.

## 9. Capacity Estimation

Cassandra capacity depends on span count, span size, replica count, indexes, compaction, and retention. An initial estimate:

\[
\text{Raw capacity} \approx
\text{spans/second} \times
\text{bytes/span} \times
\text{retention (seconds)}
\]

Cluster capacity must multiply by the replication factor and add overhead for indexes, metadata, SSTables, tombstones, compaction, and operational headroom. This is only a rough estimate; measure actual sizes on sample data to build a capacity plan.

Illustrative example:

| Parameter | Assumed Value |
|---|---:|
| Ingest rate | 5,000 spans/second |
| Average data size per span | 1.5 KB |
| Retention | 7 days |
| Replication factor | 3 |

Spans over 7 days:

\[
5,000 \times 86,400 \times 7
= 3,024,000,000\ \text{spans}
\]

Pre-replica span data size is roughly 4.54 TB in decimal units if each span genuinely averages 1.5 KB. Multiplying by RF=3 yields about 13.6 TB before adding indexes, metadata, compaction overhead, and reserve headroom. Actual numbers can differ considerably due to compression, schema, tags, and span sizes.

Do not use this example for production sizing. Sample real data, measure SSTable growth over time, benchmark writes/reads, and keep ample free disk for compaction, repair, node replacement, and traffic growth.

## 10. Compaction, SSTables, and Tombstones

Cassandra writes new data to the commit log and memtable, then flushes memtables to immutable SSTables. As data updates or hits TTL expiration, multiple versions may exist across different SSTables. Compaction merges SSTables and purges expired data and tombstones when eligible.

Trace workloads feature continuous writes and TTL-based expiration. TimeWindowCompactionStrategy (TWCS) is often considered for TTL time-series tables because it groups data into time windows, yet the right strategy must reflect the schema, write patterns, and Cassandra/Jaeger recommendations for the running version. Do not apply the same compaction strategy to every table merely because they share a keyspace.

Tombstones mark deleted or expired data. Excessive tombstones within a partition slow down queries and increase read work. Tombstones must also be retained long enough so replicas do not resurrect stale data during repairs.

Monitor:

- SSTable count and size per table.
- Pending compactions and compaction duration.
- Tombstones scanned during queries.
- Disk utilization and disk latency.
- Read latency, write latency, and timeouts.
- Alerts related to compaction backlogs.

Do not force manual compactions or arbitrarily alter tombstone grace periods in production. Such actions can cause I/O bursts, slow down the cluster, or cause deleted data to reappear if repairs are mismanaged.

## 11. Repair, Hinted Handoff, and Replica Consistency

Replication creates multiple copies but does not eliminate maintenance. Nodes can go offline, miss writes, or hold diverging data. Cassandra provides mechanisms like hinted handoff and repair to help replicas converge.

Repair compares data across replicas and synchronizes differences. Schedule repairs per Cassandra version guidance and topology. Do not neglect repairs for long periods; at the same time, do not trigger cluster-wide simultaneous repairs without assessing resources, as repairs consume heavy network and disk I/O.

Hinted handoff can store write hints for temporarily unavailable replicas and replay them upon node recovery within configured limits and timeouts. It is not an infinite durable queue and does not replace backups or repairs.

When a node returns after an extended outage:

1. Identify the window during which the node missed data.
2. Inspect hinted handoff and repair status.
3. Assess disk space, compaction backlog, and latency.
4. Run planned repairs.
5. Monitor read/write consistency and timeout errors.

## 12. Backup, Restore, and Schema Upgrades

Cassandra requires a backup strategy matching recovery objectives. Snapshots and backups following Cassandra procedures can restore data, but restores must be tested in an equivalent environment. Snapshots alone are insufficient without preserving schema, topology, keyspace definitions, and version metadata.

For Jaeger:

- Use the schema tool or migration mechanism for the exact release to create/upgrade tables.
- Record the Jaeger version and corresponding schema version.
- Back up schemas and data on schedule.
- Test restoring trace-by-ID lookups and searches by service/time/tag.
- Plan schema upgrades ahead of upgrading Jaeger.
- Avoid incompatible query/ingester versions accessing a schema undergoing migration.

Schema migrations can add tables, indexes, or alter write formats. Do not manually run CQL files from another version simply because the keyspace name looks similar. Read the upgrade guide for the deployed Jaeger release and confirm backward/forward compatibility before rollout.

## 13. Security and Connectivity

Jaeger collector/ingester and query services must connect to Cassandra over the network. Protect connectivity and access:

- Enable TLS between Jaeger applications and Cassandra when required by the environment.
- Use a dedicated Cassandra account for Jaeger with least-privilege permissions on required keyspaces.
- Manage usernames/passwords and trust material via Secrets or a secret manager.
- Never place credentials in ConfigMaps, Git, or logs.
- Restrict network access to Cassandra ports to authorized workloads.
- Use disk and backup encryption per data protection policies.
- Control access to Query/UI since traces may contain sensitive information.

Cassandra authentication does not replace network policies or TLS. Verify client identities, keyspace/table permissions, certificate validation, and network paths across data centers.

## 14. Monitoring Cassandra Health

Monitor the cluster at both the node tier and the Jaeger application tier.

| Category | Metrics to Watch | Meaning |
|---|---|---|
| Availability | Node up/down, gossip, pending tasks | Does the cluster have enough healthy replicas? |
| Write path | Write latency, timeouts, dropped mutations | Is ingest slowing down or failing? |
| Read path | Read latency, timeouts, tombstone scans | Are trace/search queries slowing down? |
| Storage | Disk usage, SSTable count/size, growth rate | Is there enough capacity and is compaction keeping up? |
| Compaction | Pending compactions, compaction throughput | Is old data merging at an adequate rate? |
| Repair | Repair status, unrepaired data, failures | Are replicas converging? |
| Network | Inter-node traffic, dropped packets, latency | Is replica communication stable? |
| Jaeger | Export failures, storage errors, query latency | Is the tracing app using the backend successfully? |

Exact metrics and dashboard names depend on Cassandra version, drivers, and deployment method. Track trends rather than isolated snapshots. Steady disk growth may reflect higher ingest or longer retention; rising pending compactions can signal nodes falling behind the write workload.

## 15. Diagnosing When Jaeger Fails to Write Traces

If traces fail to appear, analyze layer by layer:

1. **SDK:** confirm applications generate spans and exporters send OTLP.
2. **Receiver:** check that Jaeger accepts spans and does not reject payloads.
3. **Processor:** verify whether filters or sampling drop spans.
4. **Storage exporter:** check Cassandra connectivity, auth, TLS, and write errors.
5. **Cassandra coordinator:** check write timeouts, unavailable exceptions, and consistency levels.
6. **Replicas:** check for downed nodes, hinted handoff, repairs, and disk space.
7. **Query:** look up by trace ID, then test service/time/tag searches.

If trace ID reads work while service searches return empty, the issue may lie in index/search tables, retention, or query filters rather than the trace table. If both trace ID lookups and searches fail, inspect exporter writes and the backend first.

### Common Symptoms

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Exporter write timeouts | Overloaded Cassandra, slow network, or unmet consistency level | Check coordinator latency, replica health, and network |
| Unavailable exceptions | Insufficient available replicas for consistency level | Check RF, node status, and topology |
| Writes succeed but queries are slow | Read path, indexes, compaction, or tombstones | Check search tables, read latency, and tombstone scans |
| Trace ID exists but service search is empty | Unupdated index, mismatched TTL, or wrong query filter | Inspect index data, retention, and query parameters |
| Disk full | Ingest exceeds capacity, improper TTL/retention, or compaction backlog | Check growth, SSTables, TTL, and scaling plans |
| One node runs hot | Hot partition or uneven token/workload distribution | Compare node metrics, partition sizes, and query patterns |
| Recent data missing after restart | Unacknowledged writes or unconverged replicas | Check commit logs, consistency, hints, and repairs |

Do not raise timeouts indefinitely to mask write latency. When a backend is overloaded, longer timeouts simply keep requests alive longer and increase queued operations. Find bottlenecks across CPU, disk, network, compaction, partitions, and consistency before adjusting timeouts.

## 16. Choosing Cassandra vs. Another Backend

Cassandra is one option among backends Jaeger may support depending on release and distribution. Base the choice on workload and operational capability.

| Criterion | Cassandra | Search/Document or Relational Backend |
|---|---|---|
| Write scaling | Distributed across nodes and partitions | Depends on backend shard/cluster architecture |
| Query model | Must be designed around partition keys | May support more flexible querying/filtering by product |
| Operations | Requires managing replication, repair, compaction, and topology | Has its own operational model and failure modes |
| Retention | TTL and compaction must be carefully engineered | Can use ILM/retention policies or equivalent mechanisms |
| Search | Efficient for schema-supported queries | Search engines are usually stronger for multi-dimensional queries |
| Complexity | High if team lacks Cassandra experience | Depends on skills and scale of the other backend |

No single backend fits all workloads. If the team operates Cassandra well and Jaeger queries fit its schema, Cassandra can be a sound choice. If flexible multi-tag searching is needed or the team already runs a stable OpenSearch/Elasticsearch platform, that backend may fit better. Benchmark with identical trace sets and real queries rather than relying on marketing figures.

## 17. Pre-Production Evaluation Process

A realistic evaluation should include:

1. **Describe workload:** average and peak spans/s, span sizes, service counts, tag counts, and typical queries.
2. **Select schema/release:** confirm supported Jaeger v2 storage extension and Cassandra schema version.
3. **Design topology:** nodes, racks, data centers, RF, and network paths.
4. **Choose consistency:** define read-after-write needs, latency targets, and behavior on replica loss.
5. **Estimate capacity:** span volume, TTL, RF, indexes, compaction overhead, and headroom.
6. **Test writes:** measure throughput, p95/p99 latency, timeouts, and dropped spans.
7. **Test queries:** trace ID, service/operation, time range, duration, and tag searches.
8. **Test failures:** stop nodes, throttle network, restart collectors, and observe recovery.
9. **Test retention:** verify spans/indexes expire per policy and compaction cleans tombstones.
10. **Test backup/restore:** restore cluster and verify traces/queries.
11. **Test upgrades:** run schema migrations in an equivalent staging environment.
12. **Write runbooks:** repairs, node replacement, disk pressure, compaction backlogs, and incident triage.

## 18. Operational Checklist

Before moving Jaeger with Cassandra into production, confirm:

- Jaeger v2 image contains a Cassandra-capable storage component.
- Schema and migrations match the Jaeger release.
- Keyspace uses a replication strategy matching topology.
- RF matches node, rack, and data center counts.
- Consistency levels align with read/write needs and fault tolerance.
- Trace ID lookups and service/tag searches have been benchmarked.
- Span and index TTLs are synchronized per schema.
- Compaction strategy matches tables and retention; tombstones are monitored.
- Disk has headroom for compaction, repairs, snapshots, and growth.
- Repairs are scheduled and load-controlled.
- Backup/restore has been tested.
- TLS, authentication, authorization, and network policies are configured.
- Dashboards track nodes, write/read latency, disk, compaction, repairs, and Jaeger exporters.
- Runbooks exist for node failure, unavailable/write timeouts, hot partitions, and disk full.

## 19. Conclusion

Cassandra can serve as a Jaeger backend when distributed trace storage is needed and the workload aligns with a wide-column model. Scaling and replication benefits come with requirements to design schemas around queries, choose RF/consistency carefully, and manage TTL, compaction, tombstones, repairs, and capacity. Cassandra operational quality directly affects Jaeger's ability to ingest and search traces.

Before choosing Cassandra, verify the storage extension and schema for the exact Jaeger v2 release, measure representative write/read workloads, and test node failures, retention, and backup/restore. In production, monitor both the Cassandra cluster and Jaeger exporters/queries to distinguish ingest failures, storage failures, and search failures. A cluster is only suitable when the operations team can sustain its performance, consistency, and recoverability under real requirements.
