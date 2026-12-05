# SASI and Version-Specific Support Scope

> **Chapter:** Indexes and Extensions  
> **Technologies:** Apache Cassandra, CQL, Spring Data Cassandra, `CassandraRepository`, `CassandraTemplate`, and the Java driver.  
> **Focus:** understanding what **SASI** is, the query capabilities it used to provide, **support limits and configuration flags across Cassandra versions**, how to distinguish SASI from 2i/SAI, and how to choose safe alternatives for real systems.

## 1. Real-World Problem: Searching Alerts by Content

An IoT system has an events table partitioned by tenant, device, and UTC day bucket. The existing timeline API works well because callers know the full partition key:

~~~sql
SELECT event_time, event_id, event_type, message
FROM telemetry.device_events
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

Product wants to add a search bar:

- Find events whose `message` starts with `"Battery"`.
- Find events whose `message` contains the substring `"voltage"`.
- Filter events across all devices with `event_type = 'BATTERY_LOW'`.
- View the 50 newest results within a site, with pagination.

When reading older Cassandra documentation, developers may encounter **SASI** with its prefix/substring search via `LIKE` and think a single `CREATE INDEX` solves everything.

Here is what must be checked carefully: **SASI is an older, experimental index implementation, not recommended for production, with differing status across Cassandra versions**. Newer Cassandra systems may support **SAI**, yet SAI must not be treated as a feature-for-feature drop-in replacement, especially for `LIKE '%text%'` queries.

The goal of this lesson is not to encourage enabling SASI on real clusters, but to help you **read and understand legacy schemas, evaluate supportability, and choose the right query strategy**.

## 2. Learning Outcomes

After this lesson, you should be able to answer:

1. What does SASI stand for, and how does it store indexes relative to SSTables?
2. How does SASI differ from traditional secondary indexes (2i) and Storage-Attached Indexing (SAI)?
3. How do Cassandra 3.11, 4.0, 4.1, and 5.0 differ in **configuration flag names and default values**?
4. Why does a doc showing `CREATE CUSTOM INDEX` still not prove the feature is enabled or supported on your cluster?
5. What do `PREFIX`, `CONTAINS`, `SPARSE`, and illustrative SASI `LIKE` queries mean?
6. When can an index not solve global `ORDER BY`, JOINs, site-wide pagination, or broad aggregations?
7. How do you use `@Query`/`CqlTemplate` to test CQL on the corresponding server version without accidentally opening a dangerous read path?
8. How do you inspect existing indexes, rebuild indexes, test correctness, and migrate to read models/SAI/search engines before upgrading?

**Principle:** index decisions must rest on **server version, distribution, actually enabled features, access patterns, load, and data verification**, not merely Java API names.

## 3. What Is SASI?

SASI stands for **SSTable-Attached Secondary Index** (also known as `SASIIndex`), an implementation of Cassandra's `Index` interface. SASI builds index structures attached to SSTables rather than relying solely on the hidden table of the traditional secondary index mechanism.

Architectural concept:

~~~text
Cassandra table
  ├── Memtable
  │    └── corresponding in-memory index
  ├── SSTable A
  │    └── SASI index file for the indexed column
  ├── SSTable B
  │    └── SASI index file for the indexed column
  └── SSTable C
       └── SASI index file for the indexed column
~~~

When flush/compaction creates SSTables, building or maintaining index structures can incur CPU, memory, and I/O work. On reads, the server uses index entries to locate candidates and then accesses the corresponding data according to the running version's mechanism.

SASI was originally created to improve certain **data filtering and string search** cases, particularly prefix or substring `LIKE` queries. However, it is **not a complete full-text search engine**, not a relational query planner, and does not create a globally sorted table on arbitrary fields.

Do not confuse the acronyms:

- **SASI:** *SSTable-Attached Secondary Index* — a legacy, experimental index.
- **SAI:** *Storage-Attached Indexing* — a newer indexing mechanism integrated into Apache Cassandra 5.0.
- **2i:** Cassandra's traditional secondary indexing, with its own behavior and costs.

SASI and SAI both attach structures to storage, yet they are **not equivalent in API, operators, reliability, support, or upgrade strategy**.

## 4. Why Should SASI Not Be Treated as a Default Production Feature?

Apache Cassandra configuration documentation classifies SASI under **experimental features** and explicitly notes it is not recommended for production use. Cassandra 5.0 ecosystem documentation also marks SASI **deprecated** and highlights result-quality risks in the legacy implementation.

Technical consequences:

- A `CREATE CUSTOM INDEX` statement that once ran on an old cluster does not prove it is safe on a newer cluster.
- The index may be **disabled by default** and require server privileges/configuration changes to allow creation.
- Version upgrades can change configuration flag names or recommended indexing strategies.
- Index build/compaction overhead can grow with data volume and write rates.
- An index can exist in the schema yet not be ready to serve queries on every node.
- With an experimental/deprecated mechanism, **avoid building new business dependencies** when better-supported alternatives exist.

Seeing SASI documented in a version's CQL reference **does not mean** operations teams should enable it. Distinguish **present in source/docs**, **enabled**, **operationally supported**, and **recommended**.

## 5. Version Matrix: Cassandra 3.11, 4.0, 4.1, and 5.0

This comparison table comes from Apache Cassandra version-specific configuration pages. Values are the **defaults stated in configuration documentation**, not the state of your specific cluster.

| Apache Cassandra | SASI-Related Flag in `cassandra.yaml` | Documented Default | Assessment |
| --- | --- | --- | --- |
| **3.11** | `enable_sasi_indexes` | `true` | Experimental, not recommended for production |
| **4.0** | `enable_sasi_indexes` | `false` | Experimental, disabled by default |
| **4.1** | `sasi_indexes_enabled` | `false` | Experimental, disabled by default |
| **5.0** | `sasi_indexes_enabled` | `false` | Experimental/deprecated, do not use for new development |

**Common pitfall:** the flag name `enable_sasi_indexes` in 3.11/4.0 **differs from** `sasi_indexes_enabled` in 4.1/5.0. Do not copy a `cassandra.yaml` snippet from an old blog post to a new version without checking the exact server's configuration schema.

SAI design documentation (CEP-7) proposed **deprecating SASI in 5.0 and removing it in a later generation**. That is an architectural plan/direction; for versions outside the table above, check release notes and actual runtime capabilities rather than **assuming removal solely from a roadmap**.

Apache Cassandra 5.0 documentation includes a SASI page describing syntax and examples, while 5.0 configuration docs still classify SASI as experimental and off by default. These two facts **do not contradict each other**: legacy technical documentation can remain published even when a feature is no longer recommended.

### Version-Specific Configuration References

- Cassandra 3.11: [`enable_sasi_indexes`](https://cassandra.apache.org/doc/3.11/cassandra/configuration/cass_yaml_file.html).
- Cassandra 4.0: [`enable_sasi_indexes`](https://cassandra.apache.org/doc/4.0/cassandra/configuration/cass_yaml_file.html).
- Cassandra 4.1: [`sasi_indexes_enabled`](https://cassandra.apache.org/doc/4.1/cassandra/configuration/cass_yaml_file.html).
- Cassandra 5.0: [`sasi_indexes_enabled`](https://cassandra.apache.org/doc/stable/cassandra/managing/configuration/cass_yaml_file.html).

**Note on "stable" URLs:** `stable` links can point to a different release in the future. When auditing a project, prefer version-pinned documentation URLs when available. Never infer your running binary version from a documentation branch name.

## 6. Distinguishing Server, Driver, and Spring Boot Versions

An application might use Spring Boot 3.x and Java driver 4.x to connect to a Cassandra 4.1 or 5.0 server. Those three layers have **separate version lifecycles**:

| Component | What It Controls | Does It Enable SASI Automatically? |
| --- | --- | --- |
| **Apache Cassandra server** | Engine, CQL, index implementations, and feature flags | **Controls actual server feature availability** |
| **Distribution / managed provider** | Index types permitted and supported by the provider | May restrict features; do not infer from Apache version |
| **Java driver** | Connections, bind parameters, statement execution, metadata | No |
| **Spring Data Cassandra** | Entity mapping, repositories, `@Query`, templates | No |
| **Spring Boot** | Dependency management, auto-configuration of Cassandra client | No |

Therefore, upgrading the `spring-boot-starter-data-cassandra` dependency **does not** add SASI or SAI to a Cassandra server. Conversely, if SASI is disabled on the server, no Java annotation will flip the flag on a node.

For **Amazon Keyspaces, Astra DB, ScyllaDB, or provider-customized Cassandra distributions**, do not infer SASI support from "compatible with CQL" or a Cassandra-like version string. Check your specific provider's documentation, DDL permissions, feature matrix, and test queries in the environment they provide.

## 7. Inspecting the Server Before Any SASI Experiment

In an environment with CQL access, you can start with:

~~~sql
SELECT release_version, cluster_name, data_center
FROM system.local;
~~~

Fields in `system.local` help identify some properties of the node the session connected to. In multi-node clusters or managed services, cross-check **the version running on each node** and infrastructure documentation; do not assume one `system.local` row proves the entire cluster is uniform.

Administrative tools can be used when permitted:

~~~bash
nodetool version
nodetool status
~~~

`cqlsh` can help inspect the schema:

~~~text
DESCRIBE TABLE telemetry.device_events;
DESCRIBE INDEX telemetry.device_message_sasi_idx;
~~~

`DESCRIBE` is a **cqlsh-specific command**, not a standard CQL query sent via `CqlSession.execute(...)`.

Pre-index creation checklist:

1. Confirm whether the server is Apache Cassandra or another distribution.
2. Record exact major/minor/patch versions **across the relevant nodes**.
3. Check the SASI flag name and value in `cassandra.yaml` for that exact version.
4. Verify `CREATE INDEX` and configuration-change permissions.
5. Review experimental/deprecated status and organizational operational policies.
6. Test in an isolated environment with synthetic data; **never enable SASI in production just to run an example**.
7. Decide up front whether to move to read tables, SAI, or a search engine.

On managed services, users may not be able to read `cassandra.yaml`. Do not try to "guess" flags from the driver; rely on evidence from provider-published docs and configuration.

## 8. SASI Configuration: Illustrative Only for Legacy Sandboxes

To study a legacy application, you may encounter two forms:

~~~yaml
# Only for Cassandra 3.11/4.0 test environments,
# depending on exact version and infrastructure conditions:
enable_sasi_indexes: true
~~~

~~~yaml
# Only for Cassandra 4.1/5.0 test environments,
# when infrastructure permits researching legacy SASI:
sasi_indexes_enabled: true
~~~

**Do not treat the snippets above as instructions to enable SASI in production.** If legacy support is required, operations must evaluate risk, backups, upgrade compatibility, removal/disabling procedures, and node impact.

SASI typically requires the feature to be permitted on the relevant nodes before creating indexes. In multi-node clusters, inconsistent configuration across nodes can break migrations or cause erratic queries. Any server configuration change must go through administrative change control, not Spring Boot's `application.yml`.

There is no default `spring.cassandra.sasi.enabled` property that turns on SASI indexing on the Cassandra server. Spring Boot only configures the **client** connection.

## 9. Example Schema for Reading Legacy SASI

Create an events table keyed by tenant, device, and day to illustrate the difference between query-driven reads and regular-column searches:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.device_events (
    tenant_id  uuid,
    device_id  uuid,
    event_day  date,
    event_time timestamp,
    event_id   uuid,
    event_type text,
    message    text,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        event_time, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC, event_id ASC
);
~~~

Reading a normal partition **does not require SASI**:

~~~sql
SELECT event_time, event_id, event_type, message
FROM telemetry.device_events
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

In this table:

- `tenant_id, device_id, event_day` form the **composite partition key**.
- `event_time` and `event_id` are clustering columns.
- `event_type` and `message` are merely **regular columns**.
- Queries `WHERE message LIKE ...` or `WHERE event_type = ...` are **not** access patterns optimized by the primary key.

The SASI examples that follow are strictly for understanding and testing legacy systems, not recommended production solutions.

## 10. SASI CREATE CUSTOM INDEX Syntax

On legacy Cassandra clusters where SASI is enabled, the reference declaration looks like:

~~~sql
-- Run only on a sandbox verified to support SASI.
CREATE CUSTOM INDEX IF NOT EXISTS device_message_sasi_idx
ON telemetry.device_events (message)
USING 'org.apache.cassandra.index.sasi.SASIIndex'
WITH OPTIONS = {'mode': 'CONTAINS'};
~~~

The index class `org.apache.cassandra.index.sasi.SASIIndex` identifies SASI. It **differs from** creating SAI in Cassandra 5.0, which typically uses `USING 'sai'`.

A prefix index on another column can be illustrated as:

~~~sql
-- Legacy example, do not create in production.
CREATE CUSTOM INDEX IF NOT EXISTS device_type_sasi_idx
ON telemetry.device_events (event_type)
USING 'org.apache.cassandra.index.sasi.SASIIndex'
WITH OPTIONS = {'mode': 'PREFIX'};
~~~

No index is needed for queries that already use the full partition key and clustering columns. Adding an index never makes key-based queries faster; it adds **extra costs for writes, flushes, compaction, streaming, and storage**.

After creating an index, Cassandra may take time to build the index over existing data. Seeing the DDL statement return success is not enough to conclude the index is ready or search results are complete across all replicas.

**Reminder:** if SASI is disabled, this DDL may be rejected. Never try to bypass feature flags on real infrastructure.

## 11. SASI Modes: PREFIX, CONTAINS, and SPARSE

SASI documentation describes three main modes:

| Mode | Original Purpose | Example to Verify |
| --- | --- | --- |
| `PREFIX` | Optimizes prefix matching on indexed terms | `LIKE 'Battery%'` |
| `CONTAINS` | Enables substring/suffix matching on text data | `LIKE '%voltage%'` |
| `SPARSE` | Targets certain range-query cases on dense numeric/timestamp data | Ranges on timestamp/numeric under matching workloads |

In legacy docs, `PREFIX` is the default mode when no option is specified. `CONTAINS` adds extra structures for suffix/substring lookups, which can increase **index size, write work, and compaction** compared to simple prefix indexing.

`SPARSE` is not a "turn on to make indexes small/cheap" setting. It targets specific data distributions and range queries and must be tested against real value distributions, density, query selectivity, and server versions.

Beyond modes, there are also **analyzer** and normalization options. The same `LIKE` query can return different results depending on whether the index preserves case, tokenizes text, or stems words. Do not confuse "a text index" with "guaranteed full-text search across every language."

## 12. LIKE on SASI: Prefix and Contains

If a legacy sandbox has SASI `CONTAINS` on `message`, illustrative CQL queries include:

~~~sql
-- Find messages starting with the word Battery:
SELECT tenant_id, device_id, event_day, event_time, event_id
FROM telemetry.device_events
WHERE message LIKE 'Battery%';
~~~

~~~sql
-- Find messages containing the string voltage at an appropriate position:
SELECT tenant_id, device_id, event_day, event_time, event_id
FROM telemetry.device_events
WHERE message LIKE '%voltage%';
~~~

**These only run when the server version, index mode, analyzer, and query permissions actually support that pattern.** Without a matching SASI index, these statements may be rejected. Certain `LIKE` forms have specific language/syntax constraints; do not assume full SQL `LIKE` or Unicode full-text search support.

Example test data:

~~~sql
INSERT INTO telemetry.device_events (
    tenant_id, device_id, event_day, event_time,
    event_id, event_type, message
) VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    '2026-11-25',
    '2026-11-25T08:30:00Z',
    33333333-3333-4333-8333-333333333333,
    'BATTERY_LOW',
    'Battery voltage below threshold'
);
~~~

Compare the results of `LIKE 'Battery%'` and `LIKE '%voltage%'` against the seeded row. Seed additional strings with near matches, mixed case, Vietnamese characters, symbols, and whitespace to test normalization and tokenization.

### Do Not Assume SAI Supports LIKE

SAI in Apache Cassandra 5.0 is documented separately as an indexing/filtering engine with data-type-specific supported operators. Reference/FAQ pages explicitly note that `LIKE` is **not a supported SAI operator in the way SASI used to handle it**. Therefore, replacing `USING 'org.apache.cassandra.index.sasi.SASIIndex'` with `USING 'sai'` can cause `LIKE '%voltage%'` to stop being valid.

If you need **substrings, stemming, ranking, or full-text search**, evaluate an appropriate search engine rather than assuming SAI replaces SASI 1:1. Always verify against the actual server and operator docs for your exact version, as capabilities and documentation can evolve.

## 13. Analyzers and Search Semantics

SASI provides analyzers/text-processing options in legacy systems. An example demonstrating **non-tokenizing, case-insensitive matching**:

~~~sql
-- SASI sandbox example; verify options/version before using.
CREATE CUSTOM INDEX IF NOT EXISTS device_type_ci_sasi_idx
ON telemetry.device_events (event_type)
USING 'org.apache.cassandra.index.sasi.SASIIndex'
WITH OPTIONS = {
    'mode': 'PREFIX',
    'analyzer_class':
        'org.apache.cassandra.index.sasi.analyzer.NonTokenizingAnalyzer',
    'case_sensitive': 'false'
};
~~~

This is a **legacy** configuration example, not a portable API that runs on every Cassandra-compatible service. Specifically, before copying from docs:

- Verify whether the analyzer class name still exists in your server version.
- Check whether `analyzed`, `case_sensitive`, normalization, and mode are compatible.
- Test strings with mixed case, diacritics, and multi-byte characters.
- Distinguish **prefix search on whole strings** from **token search**; the two yield different results.
- Do not assume stemming/normalization from English examples is appropriate by default for Vietnamese text.
- Do not rely on "`LIKE` matched on 3 sample rows" to conclude search is production-ready.

If the product needs serious full-text search, explicitly specify keywords, tokenizers, languages, accent handling, substring/prefix/ranking rules, and index freshness, then pick a technology built to satisfy those requirements.

## 14. Multi-Predicate Queries and ALLOW FILTERING

Legacy SASI documentation contains queries combining multiple predicates on indexed columns, for example:

~~~sql
-- Strictly for legacy sandboxes with matching indexes.
SELECT *
FROM telemetry.device_events
WHERE message LIKE 'Battery%'
  AND event_type = 'BATTERY_LOW'
ALLOW FILTERING;
~~~

Some CQL/SASI versions syntactically require `ALLOW FILTERING` to permit combining conditions, even when SASI can process predicates via indexes. That **does not** mean the query is always cheap or always valid across versions.

Distinguish two crucial points:

1. `ALLOW FILTERING` may permit a query that Cassandra would otherwise reject because it does not route by primary key.
2. Whether the query uses appropriate indexes, how many rows/partitions are inspected, how predicates combine, and the actual cost **must be measured**.

Never take a single example from SASI docs and assume every combination of `AND`, `OR`, prefix/contains, and range is optimized on every cluster. There are cases where an unindexed column or incompatible operator forces Cassandra to filter substantial amounts of data.

**LIMIT does not cure fan-out:** `LIMIT 50` only caps returned rows; it does not guarantee an index lookup processes only 50 candidate rows, nor does it create a global chronological order.

## 15. SASI Does Not Provide JOINs, Global ORDER BY, or OLAP

SASI is solely an **indexing mechanism**. It does not alter Cassandra's fundamental constraints:

| Desired Capability | Does SASI Provide It? | Recommended Approach |
| --- | --- | --- |
| JOIN across events, devices, and sites | **No** | Denormalization or bounded lookups |
| 50 newest events site-wide, globally sorted by timestamp | **Not guaranteed** | Alerts table keyed by site/time bucket |
| Lookup by known `device_id + day` | SASI not needed | Primary key + clustering |
| Cluster-wide COUNT/GROUP BY by event type | Does not make aggregations cheap | Rollups, stream/batch processing, or OLAP |
| Substring search via `LIKE` | Legacy SASI has illustrative examples under specific conditions | Verify mode/version; consider a search engine |
| SQL offset pagination | No | Driver paging state; partition-aligned queries |
| Ad-hoc filters on any regular column | Not guaranteed | Supported SAI/indexes or read models |

Example of a mismatched expectation:

~~~sql
-- No global ORDER BY thanks to SASI:
SELECT *
FROM telemetry.device_events
WHERE message LIKE '%voltage%'
ORDER BY event_time DESC
LIMIT 50;
~~~

Cassandra will not turn rows scattered across thousands of partitions into a global timeline merely because an index exists. If the product needs strict-SLA sorting/top-N, design **a read table aligned with the access pattern** or use a search/analytics system capable of the required sorting.

## 16. Comparing SASI, 2i, SAI, and Query-Driven Tables

| Criterion | SASI | Traditional 2i | SAI on Cassandra 5.0 | Read Model Table |
| --- | --- | --- | --- | --- |
| Status | Experimental/deprecated, avoid new development | Legacy secondary index, with limits | Recommended index for many Cassandra 5.0 use cases | Proactive query-driven modeling |
| Data organization | Index attached per SSTable | Local index per 2i mechanism | Newer storage-attached index | Dedicated rows/partitions per query |
| Substring `LIKE` text search | Present in some legacy SASI modes | Should not be assumed supported | Does not replace SASI `LIKE` 1:1 | Must design manually; full-text usually uses search |
| Equality/range predicates | Conditional on type/mode | Specific limits/index design | Supported operators per documentation | Strong when keys/clustering are well designed |
| Global ORDER BY/JOIN | No | No | No | No auto-JOIN; new queries can route efficiently |
| Write/storage cost | Extra index and maintenance | Extra index | Extra index with its own optimizations | Extra data and cross-table sync |
| Version portability | High risk | Server/provider dependent | Apache Cassandra 5.0 per documentation | CQL tables are more portable across versions |
| Change cost | Config, rebuild/migration, strict testing | Index management | Creating SAI/load testing and migrating queries | Backfill, dual-write, reconciliation |

**There is no single best choice for every workload.** Query-driven read tables generally fit best when APIs know the partition key and need stable sorting/paging. SAI can help with certain multi-dimensional filters in Cassandra 5.0; search engines are a better fit for complex full-text, substring, and ranking requirements.

## 17. SAI Starting in Cassandra 5.0: Do Not Convert Mechanically

SAI (Storage-Attached Indexing) appears in Apache Cassandra **5.0** and has dedicated official documentation covering index creation, query operators, performance, and operations.

An **SAI** example, not SASI:

~~~sql
-- Create only when the server actually supports SAI.
CREATE INDEX IF NOT EXISTS device_type_sai_idx
ON telemetry.device_events (event_type)
USING 'sai';
~~~

Equality query:

~~~sql
SELECT tenant_id, device_id, event_day, event_time, event_id
FROM telemetry.device_events
WHERE event_type = 'BATTERY_LOW'
LIMIT 50;
~~~

That SAI supports a predicate does not mean the **overall query** is cheap at every cardinality/QPS, or that it creates cluster-wide newest-first ordering. You must still measure selectivity, candidate rows, latency, fan-out, and index load on real data.

### No 1:1 Syntax Equivalence

Legacy SASI:

~~~sql
-- Illustrates SASI CONTAINS only:
WHERE message LIKE '%voltage%'
~~~

SAI:

~~~sql
-- Do not assume SAI supports LIKE the way SASI did.
-- Rewrite the use case and check the SAI operator matrix.
~~~

Cassandra 5.0's official SAI reference/FAQ states that the `LIKE` operator is not part of the supported operator set described for that model. Certain `CONTAINS` features in SAI apply to **collection values/keys**, which does not mean "arbitrary substring search inside a text column."

If you must preserve legacy `LIKE '%...%'` queries when upgrading from 4.x to 5.0, prepare an explicit plan: a search service, a revised UI contract, or a provider-supported indexing approach. Never just swap the index class and expect the application to need zero changes.

## 18. Inspecting Actual Indexes in the Schema

You can view metadata via CQL:

~~~sql
SELECT keyspace_name, table_name, index_name, kind, options
FROM system_schema.indexes
WHERE keyspace_name = 'telemetry'
  AND table_name = 'device_events';
~~~

For a legacy SASI index, `kind`/`options` fields help identify the custom index class and mode options. Interpret schemas according to the **actual Cassandra version** rather than parsing `SELECT *` by assumed column positions.

In `cqlsh`, you can run:

~~~text
DESCRIBE TABLE telemetry.device_events;
DESCRIBE INDEX telemetry.device_message_sasi_idx;
~~~

Compare:

- Index name and indexed table/column names.
- Class `org.apache.cassandra.index.sasi.SASIIndex` vs. `USING 'sai'`.
- Mode/analyzer and required options.
- Version/configuration prerequisites for index creation to succeed.
- Build/rebuild status and warnings in server logs/metrics.
- Schema agreement across nodes after DDL.

**Do not treat "the index appears in the catalog" as proof that it returns complete/accurate results.** With legacy SASI, maintain integration tests comparing query results against the source of truth and verifying behavior across flushes, compactions, and restarts.

## 19. Operations: Creating, Rebuilding, and Dropping Indexes

In Cassandra, creating a secondary index can trigger an **index build** over existing data. While an index builds, the cluster can incur extra CPU, memory, and I/O load. All DDL changes must flow through migrations/change management, never triggered ad hoc by multiple Spring Boot instances at startup.

When operating legacy indexes, SRE/DBA teams may use tools such as:

~~~bash
# Reference admin commands; do not run in production without approval.
nodetool status
nodetool describecluster
nodetool rebuild_index telemetry device_events device_message_sasi_idx
~~~

Syntax and availability of `rebuild_index` depend on the exact version, distribution, and index name. Check documentation for your specific server. Rebuilding an index can be resource-intensive; do not run it as a catch-all fix for query timeouts.

Dropping an index (after shifting read paths and confirming zero remaining consumers):

~~~sql
DROP INDEX IF EXISTS telemetry.device_message_sasi_idx;
~~~

**`DROP INDEX` does not delete table data**, but it can cause queries that relied on the index to be rejected or become far more expensive. Always audit repository methods, handwritten CQL, and dashboards before dropping.

When creating, dropping, or rebuilding, wait for the cluster to reach **schema agreement** and verify index status afterward. Schema agreement alone does not prove search results are complete; perform data verification as well.

## 20. SASI in Spring Data Cassandra Applications

Spring Data Cassandra is a **client abstraction**. It does not "know" to create SASI automatically just because a field has `@Column` or a repository has `@Query`.

Example entity:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("device_events")
public class DeviceEvent {
    @PrimaryKey
    private DeviceEventKey key;

    @Column("event_type")
    private String eventType;

    @Column("message")
    private String message;

    public DeviceEvent() { }

    public DeviceEventKey getKey() { return key; }
    public void setKey(DeviceEventKey v) { key = v; }

    public String getEventType() { return eventType; }
    public void setEventType(String v) { eventType = v; }

    public String getMessage() { return message; }
    public void setMessage(String v) { message = v; }
}
~~~

`DeviceEventKey` here is the composite key mapping `tenant_id, device_id, event_day, event_time, event_id` matching the DDL in Section 9; define `@PrimaryKeyClass` and `@PrimaryKeyColumn` to match the real schema precisely.

A repository with a legacy CQL query:

~~~java
import java.util.List;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {

    // Legacy query example only when SASI is permitted and index exists.
    // Not recommended as a public API on very large tables.
    @Query("SELECT * FROM device_events WHERE message LIKE ?0 LIMIT 50")
    List<DeviceEvent> legacySearchMessage(String pattern);
}
~~~

When calling `legacySearchMessage("%voltage%")`, the Java method neither creates an index nor enables any flag. Cassandra decides whether the statement is valid. If the backend only supports SAI, SASI is disabled, or the index is not ready, the query may fail.

In multi-tenant applications, querying **solely by pattern** without a partition key can create a wide read path and make data-boundary enforcement difficult. Never expose it as an endpoint accepting arbitrary text from users without designing authorization, rate limits, and tenant scoping.

## 21. CqlTemplate and CqlSession Cannot Bypass Server Limits Either

You can use `CqlTemplate` for handwritten CQL:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.CqlTemplate;

public class LegacySasiSearchDao {
    private final CqlTemplate template;

    public LegacySasiSearchDao(CqlTemplate template) {
        this.template = template;
    }

    public record Match(UUID deviceId, String message) { }

    public List<Match> findByTextPattern(String pattern) {
        String cql =
            "SELECT device_id, message "
          + "FROM telemetry.device_events "
          + "WHERE message LIKE ? LIMIT 50";

        return template.query(
            cql,
            (row, rowNum) -> new Match(
                row.getUuid("device_id"),
                row.getString("message")),
            pattern
        );
    }
}
~~~

This code illustrates passing a pattern via a bind marker instead of concatenating user input into CQL. **It does not prove SASI is supported or safe.** Run it only in a legacy sandbox with a matching index; otherwise, let tests record the failure and move to an alternative approach.

Similarly, `CqlSession.prepare(...)` and `BoundStatement` only control how queries are sent, consistency, timeouts, and paging. They do not grant `LIKE` new capabilities beyond what the server supports.

If you need history for a specific device and day, prefer repositories/`CassandraTemplate` using the **full partition key**. Never introduce SASI into a read path that already works well.

## 22. Testing Features by Version Matrix, Not Guesswork

A test suite evaluating legacy SASI must specify **server version and feature flag state**. Recommended matrix:

| Environment | SASI Config | Expected Test Outcome |
| --- | --- | --- |
| Cassandra 3.11 sandbox | Version-dependent config, may be on by default | When allowed, DDL and LIKE must be verified |
| Cassandra 4.0 default sandbox | `enable_sasi_indexes=false` | SASI DDL may be blocked; verify error message |
| Cassandra 4.1 default sandbox | `sasi_indexes_enabled=false` | SASI DDL may be blocked; never bypass in production |
| Cassandra 5.0 default sandbox | `sasi_indexes_enabled=false` | Do not build new designs depending on SASI |
| Cassandra 5.0 with SAI | SAI supported | Test SAI equality/ranges; do **not** assume LIKE substring |
| Managed Cassandra | Per provider contract | Check provider availability docs, do not guess |

Do not enable SASI across every environment just to turn a test green. If a test's goal is to **prove the application no longer depends on SASI**, a test verifying index rejection/non-support is a useful signal.

When maintaining a real legacy cluster, tests should compare:

1. Direct full-primary-key queries to establish the exact source event set.
2. Corresponding SASI `LIKE` or equality queries.
3. Expected result ID sets, covering lowercase/uppercase, Vietnamese diacritics, empty strings, long text, spaces, and special characters.
4. Behavior when data is updated, deleted, or expired via TTL.
5. Results after flush, compaction, and restart in a sandbox.
6. Index rebuild capability and post-build stabilization time.
7. p95/p99 and I/O/CPU usage on sufficiently large data.

If index results show signs of missing or extra rows, never accept it just because "there is an index." An unreliable search path causes business defects even if latency is low.

## 23. Java-Layer Integration Test Pattern

Suppose a legacy test cluster is configured to permit SASI and the schema/index are ready. You can sketch a test using `CqlSession`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalDate;
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import org.junit.jupiter.api.Test;

class LegacySasiQueryIT {

    private final CqlSession session;

    LegacySasiQueryIT(CqlSession session) {
        this.session = session;
    }

    @Test
    void containsIndexFindsInsertedMessage() {
        UUID tenant = UUID.randomUUID();
        UUID device = UUID.randomUUID();
        UUID event = UUID.randomUUID();

        var insert = session.prepare(
            "INSERT INTO telemetry.device_events "
          + "(tenant_id, device_id, event_day, event_time, "
          + "event_id, event_type, message) "
          + "VALUES (?, ?, ?, ?, ?, ?, ?)");

        session.execute(insert.bind(
            tenant, device, LocalDate.of(2026, 11, 25),
            Instant.parse("2026-11-25T09:30:00Z"),
            event, "BATTERY_LOW",
            "Battery voltage below threshold"
        ));

        var search = session.prepare(
            "SELECT event_id FROM telemetry.device_events "
          + "WHERE message LIKE ?");

        var result = session.execute(search.bind("%voltage%"));

        assertThat(result.all().stream()
            .map(row -> row.getUuid("event_id")))
            .contains(event);
    }
}
~~~

This example illustrates only the query and a basic assertion; in a real project, initialize `CqlSession` via your test framework or Testcontainers, apply schemas/indexes via test migrations, wait for index build completion, and clean up isolated test data. Having a constructor like the above does not automatically enable JUnit dependency injection; adapt it to your test harness.

More importantly, **a 1-row test does not prove index quality over millions of rows**. Test negative cases, multiple partitions, updates/deletes, concurrency, and server versions. Never enable SASI in production just to run tests.

## 24. Measuring Index Cost: Both Reads and Writes

Evaluate SASI or alternatives on a representative workload:

| Category | Metric | Question |
| --- | --- | --- |
| Query | p50/p95/p99, timeouts, QPS | Does the index improve latency or create spikes? |
| Query | Partitions/candidate rows, bytes returned | Is there high fan-out despite returning few results? |
| Selectivity | Row match ratio per pattern | Do common and rare patterns behave differently? |
| Storage | Index bytes, SSTable/partition size | How fast does index storage grow under CONTAINS? |
| Write | Write latency, flush time, CPU, I/O | How much does index maintenance slow ingestion? |
| Compaction | Queue/backlog, CPU/I/O, duration | Does index build/merge slow down compaction? |
| Availability | Node restart/streaming, error rate | Does bootstrap/rebuild leave the index unavailable? |
| Data integrity | Reconcile event ID sets against source | Does the index miss or return stale rows after updates/deletes? |
| Operational | Time-to-build, rebuild duration | Are migration/rollback windows safe? |

Test with:

- Multiple tenants, devices, and heavily skewed event type distributions.
- Messages ranging from a few bytes to multiple kilobytes, including accented UTF-8 characters.
- Short prefix patterns, long prefixes, common substrings, and rare substrings.
- Heavy writes/updates/deletes, TTLs, and tombstones.
- Nodes holding larger-than-average data, traffic bursts, and active compaction.

Do not claim "SASI is faster than SAI" or "SASI is always cheaper than 2i" based on old promotional articles. You need measurements on the same dataset, query semantics, and infrastructure conditions.

## 25. Alternative 1: Read Table by Site/Type/Day

If product genuinely wants "the 50 newest `BATTERY_LOW` events for a site", that is a stable access pattern and does not necessarily require a text index.

Read model design:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.alerts_by_site_type_day (
    tenant_id   uuid,
    site_id     uuid,
    event_type  text,
    event_day   date,
    event_time  timestamp,
    device_id   uuid,
    event_id    uuid,
    message     text,
    PRIMARY KEY (
        (tenant_id, site_id, event_type, event_day),
        event_time, device_id, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC, device_id ASC, event_id ASC
);
~~~

Query:

~~~sql
SELECT event_time, device_id, event_id, message
FROM telemetry.alerts_by_site_type_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND site_id = 44444444-4444-4444-8444-444444444444
  AND event_type = 'BATTERY_LOW'
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

This table provides the full partition key for the query, chronological clustering, and deterministic tie-breakers. No `LIKE` or `ALLOW FILTERING` is needed. Within a single partition, Cassandra can return the newest events first.

In exchange, you must build a pipeline to populate and maintain the projection table:

~~~mermaid
flowchart LR
    A["Event ingest"] --> B["Durable event source"]
    B --> C["events_by_device_day"]
    B --> D["alerts_by_site_type_day"]
    D --> E["Site alerts API"]
    C --> F["Device timeline"]
~~~

Writes to two tables/partitions are not automatically a multi-table ACID transaction. You need stable event IDs, idempotent retries, backfills, reconciliation, and projection lag monitoring. If a daily bucket accumulates too many alerts, measure partition size and consider hourly buckets or sharding.

## 26. Alternative 2: Search Engine for Substring/Full-Text

If users need to **search all messages containing arbitrary keywords**, across multiple languages, with fuzzy matching, ranking, highlighting, or text analysis, evaluate a search engine aligned with business requirements.

A general architecture:

~~~mermaid
flowchart LR
    A["Event stream"] --> B["Cassandra event tables"]
    A --> C["Search index pipeline"]
    C --> D["Search engine"]
    D --> E["Query results: event IDs"]
    E --> F["Fetch details from Cassandra when needed"]
~~~

Aspects to design:

- Tenant/site authorization during both indexing and querying.
- Syncing creates/updates/deletes, late-arriving events, and TTL/retention.
- Stable event IDs, index replay, and deduplication.
- Indexing lag between Cassandra and the search engine.
- Rebuild time and rollback capabilities.
- Mapping search results back to the **full Cassandra primary key**.
- Data privacy boundaries and security policies of the search engine.
- Paging/cursors and shifting results while new data continues ingesting.

Do not trade away correctness or freshness merely for the convenience of `LIKE`. If the search engine returns an event ID that no longer exists in Cassandra, handle the empty lookup gracefully per contract rather than treating it as a Cassandra "JOIN" error.

## 27. Legacy SASI Migration Plan Before Upgrading

Suppose a legacy application runs Cassandra 3.11/4.0 with multiple SASI indexes. When upgrading to Cassandra 5.0 or a platform without SASI support, never "bump the version and see what happens."

Recommended process:

1. **Inventory:** extract DDL from `DESCRIBE KEYSPACE` or `system_schema.indexes`; identify every SASI index class and its options.
2. **Find consumers:** audit repository `@Query` methods, `CqlTemplate` calls, handwritten CQL, and jobs relying on `LIKE`/ranges.
3. **Classify access patterns:** simple equality/ranges, alerts by site/time, substring/full-text, or aggregate reports.
4. **Choose replacements:** query-driven tables, supported SAI, or search/analytics engines.
5. **Author new schemas:** create new indexes/tables via versioned migrations and review in staging.
6. **Deploy sync flows:** dual-writes or an idempotent projector from a replayable event source.
7. **Backfill:** migrate historical data with checkpoints, bounded concurrency, and controlled cluster pressure.
8. **Reconcile:** compare event IDs, row counts per bucket, updated/deleted records, and Unicode edge cases.
9. **Canary:** route a slice of queries through the new path, measuring p95/p99, completeness, and projection lag.
10. **Switch traffic:** disable SASI query paths in the application and block creating new SASI indexes.
11. **Drop SASI indexes:** only after confirming zero consumers remain and a proper rollback path exists.
12. **Upgrade servers:** follow version-specific upgrade docs, verifying schemas and features on the new release.

**Never conclude that because dropping SASI "does not touch table data" it will not affect the application.** Table data remains intact, yet CQL queries that previously depended on SASI may fail. Code rollback also cannot restore missing projection data if the sync pipeline dropped writes.

During rolling upgrades with mixed-version nodes, follow Cassandra's compatibility rules; do not test new indexes or toggle flags arbitrarily while the cluster is mid-upgrade.

## 28. Troubleshooting When SASI Does Not Work

| Symptom | Likely Cause | Inspection Steps |
| --- | --- | --- |
| `CREATE CUSTOM INDEX` rejected | SASI disabled, missing privileges, unsupported class | Server version, provider docs, `cassandra.yaml`, logs |
| Old config has no effect after upgrade | Flag name changed | `enable_sasi_indexes` vs `sasi_indexes_enabled` per version table |
| `LIKE` reports invalid query | SASI absent/disabled, incompatible mode, only SAI present | Index class, mode, supported operators |
| `LIKE 'Bat%'` returns results, yet `LIKE '%vol%'` fails | Prefix index is not equivalent to contains | Check `PREFIX`/`CONTAINS` mode |
| Search results differ after updates/deletes | Index not ready, replication/legacy correctness issue | Compare against full-key source, logs, rebuild/repair policy |
| p99 spikes after adding SASI | Index build, write amplification, compaction, or fan-out | Measure CPU/I/O, index size, query selectivity |
| One node errors while another returns data | Inconsistent config/version or index state | Check node versions, schema agreement, index status |
| Adding `LIMIT 50` is still slow | Candidate scan/fan-out remains large | Redesign access pattern |
| Switched SASI -> SAI and `LIKE` stopped working | Operators are not equivalent | Move substring use cases to search |
| Cassandra 5.0 has SASI docs yet index creation fails | Legacy docs remain, feature is off/deprecated by default | Check 5.0 config and replacement path |

When debugging, avoid cranking up timeouts and adding unbounded retries. A wide query that times out and gets retried can overload the cluster further. Limit query rate and concurrency, and test reads/writes in an isolated environment before changing configuration.

## 29. Practice Exercises

### Exercise A — Reading the Version Matrix

A team upgrades from Cassandra 3.11 to 4.1 while keeping `enable_sasi_indexes: true`. Explain why they must not assume indexes can still be newly created, which flag name to check, and SASI's experimental status in 4.1.

**Hint:** 3.11/4.0 use `enable_sasi_indexes`, whereas 4.1 uses `sasi_indexes_enabled`, defaulting to false per docs. Do not enable in production just to bypass errors.

### Exercise B — Distinguishing SASI and SAI

A PR replaces `USING 'org.apache.cassandra.index.sasi.SASIIndex'` with `USING 'sai'` while keeping `WHERE message LIKE '%voltage%'`. Why can this PR not yet be considered compatible?

**Hint:** Cassandra 5.0 SAI has its own operator set and is not a direct drop-in replacement for legacy SASI substring `LIKE`.

### Exercise C — Reading Indexes from the Catalog

Write CQL to read `system_schema.indexes` for `telemetry.device_events`; identify the fields to record in a migration report: name, kind, class, column, options, and mode. Why does merely seeing the index name not prove it is fully built?

### Exercise D — Cost Evaluation

A `CONTAINS` index must handle 50 million messages, many long and continuously updated. List at least eight metrics you would measure and conditions that would make the team halt the experiment.

**Hint:** p95/p99, QPS, CPU, disk I/O, index size, flush/compaction, candidate rows, timeouts, correctness after deletes/TTLs.

### Exercise E — Designing a Read Model

Product wants the 50 newest `BATTERY_LOW` events by tenant/site/day. Design `alerts_by_site_type_day` with a composite partition key and descending timestamp clustering; explain why SASI is unnecessary for this query.

### Exercise F — Substring Search

Product wants to search messages containing accent-insensitive Vietnamese keywords, ranked by relevance. Explain why legacy SASI or SAI equality does not naturally meet this requirement; sketch a search engine + Cassandra full-key lookup architecture.

### Exercise G — @Query Behavior

A repository has:

~~~java
@Query("SELECT * FROM device_events WHERE message LIKE ?0 LIMIT 50")
List<DeviceEvent> legacySearchMessage(String pattern);
~~~

If the server disables SASI and has no matching index, how might the Java method respond? Why does switching to `CqlTemplate` not fix the error?

**Hint:** the client sends CQL and the server decides support; it may throw an exception. Switching templates does not change server index implementations.

### Exercise H — Upgrade and Rollback

A project has three SASI indexes. Plan how to inventory consumers, pick replacements, backfill, dual-write, canary, drop indexes, and upgrade Cassandra. Name at least three failure modes to monitor during the cutover.

### Exercise I — Investigating Missing Rows from an Index

A SASI query returns 95 events, whereas checking the source by full keys finds 100 matching events. Describe how to gather evidence, distinguish misses caused by analyzers/indexes/builds vs. deleted/TTL-expired data, and explain why missing results must never be accepted just because latency is good.

**Passing criteria:** learners accurately identify SASI as experimental/deprecated, match flags by version, distinguish SASI from SAI, understand modes and `LIKE`, avoid masking flawed query models with indexes, and build test/migration plans covering both correctness and performance.

## 30. Checklist Before Using or Removing SASI

- [ ] Verified the **actual** Cassandra version and distribution/managed provider?
- [ ] Checked whether SASI is enabled, supported, and recommended, or merely documented as legacy?
- [ ] Checked `enable_sasi_indexes`/`sasi_indexes_enabled` for the exact version?
- [ ] Inspected the actual schema/index class, options, mode, and analyzer?
- [ ] Does the query need full-text/substring search, or just equality/range?
- [ ] Can this be solved with partition keys, clustering, and read models instead of an index?
- [ ] Distinguished SASI `LIKE` operators from operators SAI actually supports?
- [ ] Avoided confusing `LIMIT` and paging with a guarantee that few partitions/rows are scanned?
- [ ] Measured write amplification, index builds, compaction, CPU/I/O, and p99?
- [ ] Reconciled results against full-key sources after inserts, updates, deletes, and TTLs?
- [ ] Written version-specific integration tests as well as tests without SASI?
- [ ] Prepared a migration plan to SAI, read models, or search when upgrading?
- [ ] Handled backfill, replay, idempotency, consistency, and reconciliation?
- [ ] Avoided enabling experimental indexes or running rebuilds in production without controlled procedures?
- [ ] Set up logs, metrics, owners, alert thresholds, and rollback when a new query path fails?

## References

- [Apache Cassandra — SASI Index, legacy documentation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/SASI.html): custom index creation, `PREFIX`, `CONTAINS`, `SPARSE`, and `LIKE` examples.
- [Apache Cassandra 3.11 — cassandra.yaml](https://cassandra.apache.org/doc/3.11/cassandra/configuration/cass_yaml_file.html): `enable_sasi_indexes` flag and default.
- [Apache Cassandra 4.0 — cassandra.yaml](https://cassandra.apache.org/doc/4.0/cassandra/configuration/cass_yaml_file.html): `enable_sasi_indexes` flag and default.
- [Apache Cassandra 4.1 — cassandra.yaml](https://cassandra.apache.org/doc/4.1/cassandra/configuration/cass_yaml_file.html): `sasi_indexes_enabled` flag and default.
- [Apache Cassandra 5.0 — cassandra.yaml](https://cassandra.apache.org/doc/stable/cassandra/managing/configuration/cass_yaml_file.html): SASI experimental status and disabled-by-default setting.
- [Apache Cassandra — SAI Overview](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/sai/sai-overview.html): SAI concepts.
- [Apache Cassandra — SAI FAQ](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/sai/sai-faq.html): support scope and operators, including `LIKE` limits.
- [Apache Cassandra — Indexing concepts](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/indexing-concepts.html): comparing primary indexing, 2i, and SAI.
- [Apache Cassandra — CEP-7 Storage Attached Index](https://cwiki.apache.org/confluence/spaces/CASSANDRA/pages/158873324/CEP-7%2BStorage%2BAttached%2BIndex): SAI roadmap and SASI lifecycle.
- [Spring Data Cassandra — Cassandra Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): `@Query` and CQL binding.
- [Spring Data Cassandra — CqlTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html): CQL execution and row mapping.
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): entity and composite primary key mapping.
