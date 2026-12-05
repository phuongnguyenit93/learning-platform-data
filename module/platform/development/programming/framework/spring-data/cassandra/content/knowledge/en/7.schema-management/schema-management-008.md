# Schema Agreement and When an Application Can Use a New Schema

## Learning Objectives

A `CREATE TABLE` or `ALTER TABLE` statement on Apache Cassandra can return a success response while schema information is still propagating to other nodes. If a Spring Data Cassandra application starts reading, writing, or preparing statements against the new structure too early, some requests may fail depending on which node handles them and the state of the driver's metadata.

This lesson belongs to the **Schema Management** section of `SPRING_DATA_CASSANDRA`. After completing it, you will be able to:

- Explain **schema propagation**, **schema version**, and **schema agreement** in a Cassandra cluster.
- Distinguish between a DDL statement accepted by one node and all nodes agreeing on a single schema version.
- Determine **when an application can safely use a new schema** based on technical conditions and compatibility, rather than relying solely on a "DDL succeeded" message.
- Establish a safe CQL table-change rollout workflow with Spring Data Cassandra, repositories, `CassandraTemplate`, and prepared statements.
- Recognize cases where **schema agreement is insufficient**: unavailable nodes, stale driver metadata, indexes still building, unbackfilled legacy data, or incompatible old app versions.
- Diagnose common errors and design recovery steps when a migration does not complete as expected.

## 1. Why Does Cassandra Need Schema Agreement?

Cassandra is a distributed database. Nodes share knowledge about keyspaces, tables, columns, data types, and other schema objects. When one node processes a schema change, the system must **propagate** that information so other nodes update their view of the data structure.

Suppose an application already has the table:

```sql
CREATE TABLE app_data.events_by_device_day (
    device_id uuid,
    event_day date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((device_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
```

The application wants to also store the event origin:

```sql
ALTER TABLE app_data.events_by_device_day
ADD source_system text;
```

Suppose Node A processes the command first. Briefly, the nodes can be in this state:

```text
At time t0:  all nodes know schema V1

       Node A        Node B        Node C
         V1            V1            V1

At time t1:  DDL accepted on A;
             schema propagation is in progress

       Node A        Node B        Node C
         V2            V1            V1

At time t2:  nodes within the check scope
             have all recorded the new version

       Node A        Node B        Node C
         V2            V2            V2
```

This diagram illustrates **logical progression**, not a guarantee that every cluster transitions in this exact order or timeframe. Actual behavior also depends on Cassandra version, topology, inter-node connectivity, and cluster activity.

**Schema agreement** is the state where nodes within the check scope agree on the schema version. Thus, waiting for schema agreement reduces the chance that a request using the new structure hits a node that only knows the old schema.

### Three Concepts to Distinguish

| Concept | Meaning | What Is Not Yet Guaranteed |
| --- | --- | --- |
| **DDL executed** | One node processed the schema-change request, and the client received a response. | Other nodes have updated their schema. |
| **Schema propagation** | Nodes exchange and apply schema change information. | All nodes are on the same version at any given check instant. |
| **Schema agreement** | Nodes within the check scope report the same schema version. | Offline nodes are updated; data is backfilled; indexes finished building; all app versions are compatible. |

In a healthy cluster, agreement usually happens quickly. Still, release pipelines must **handle slow or unreached agreement** rather than assuming it is always instantaneous.

## 2. What Does Schema Version Represent?

Each node can report a **schema version** identifier corresponding to the schema state it knows. Administrative tools and drivers compare these versions to detect consensus.

Key points:

- Schema version describes **schema awareness**, not your Java entity version, service release version, or team-assigned migration sequence number.
- While a schema change is underway, nodes may temporarily report different versions.
- When nodes in the check scope report the same version, it is a strong signal that the schema is synchronized within that scope.
- Schema agreement **does not mean** business data across every partition is consistent or every replica has completed read repair, compaction, streaming, or backfill.

### Schema Agreement Differs from Consistency Level

Both concepts involve "consistency," yet they solve different problems.

| Criterion | Schema Agreement | Read/Write Consistency Level |
| --- | --- | --- |
| **Subject** | Metadata about keyspace, table, column, and type structures. | Data during a read or write operation. |
| **Question** | "Do the nodes share the same understanding of the schema?" | "How many replicas must respond for this operation?" |
| **Example** | Nodes A/B/C all know the `source_system` column. | Reading/writing at `LOCAL_QUORUM` matching topology and replication. |
| **Not interchangeable** | Does not guarantee business data correctness. | Does not make a node understand a column not yet propagated in the schema. |

Choosing `LOCAL_QUORUM` will not resolve an "unknown column" error caused by a node holding an outdated schema. Conversely, schema agreement does not ensure a data read meets business data-consistency requirements.

## 3. What Can Happen If an Application Uses a New Schema Too Early?

Continuing the example of adding `source_system`.

### 3.1. Writing to the New Column

```sql
INSERT INTO app_data.events_by_device_day (
    device_id, event_day, event_time, event_id,
    event_type, source_system
) VALUES (
    11111111-1111-4111-8111-111111111111,
    '2026-11-25',
    '2026-11-25T08:30:00Z',
    22222222-2222-4222-8222-222222222222,
    'PAGE_VIEW',
    'mobile-app'
);
```

If the request is handled by a node that does not yet know `source_system`, the statement can be rejected for referencing a column absent from that node's metadata.

### 3.2. Preparing Statements Before the Right Time

```sql
SELECT event_time, event_id, source_system
FROM app_data.events_by_device_day
WHERE device_id = 11111111-1111-4111-8111-111111111111
  AND event_day = '2026-11-25';
```

A prepared statement referencing a new column must be prepared against a schema that knows that column. Preparing while nodes are out of sync can yield different results depending on the coordinator node, and the application may need to re-prepare once the schema stabilizes.

### 3.3. Java Entity Changed Before the CQL Table

Suppose the new service version adds the property:

```java
@Table("events_by_device_day")
public class DeviceEvent {
    // Primary key fields and existing fields declared here.

    @Column("source_system")
    private String sourceSystem;
}
```

The `@Column` annotation helps **`CassandraMappingContext`** determine the column name and **`MappingCassandraConverter`** convert data. However, the annotation **does not guarantee the column exists on the cluster's table**. If the service deploys before the migration, saving the entity can generate CQL referencing a non-existent column.

Repositories, `CassandraTemplate`, and raw driver CQL must all respect Cassandra's actual schema; no Java API turns an unready schema into a ready one.

## 4. DDL Success and Schema Agreement Are Two Distinct Milestones

When deploying a migration, track at least two milestones:

```mermaid
flowchart TD
    A["Start schema change"] --> B["Execute DDL"]
    B --> C{"DDL returned expected result?"}
    C -- "No / unclear" --> D["Inspect actual schema and migration state"]
    C -- "Yes" --> E["Wait for and check schema agreement"]
    E --> F{"Agreement reached?"}
    F -- "Not yet" --> G["Keep new feature inactive; check nodes"]
    G --> E
    F -- "Yes" --> H["Verify structure and compatibility"]
    H --> I{"Deployment conditions met?"}
    I -- "Yes" --> J["Enable read/write path using new schema"]
    I -- "No" --> K["Keep compatible app version and address missing conditions"]
```

This diagram is a **sample release flow**, not advice to poll endlessly. In practice, set a **deadline**, retry limits, and rules to halt/mark the migration failed for operator intervention.

### Does a Successful DDL Response Mean Agreement Was Already Awaited?

Some Cassandra tools or drivers have a built-in wait for schema agreement **after a schema-changing statement**, governed by their configured timeouts. Therefore, never assume "DDL returned success" means the exact same thing across all tools and configurations.

When building automated pipelines, verify:

1. Does the migration runner wait for schema agreement?
2. On timeout, does it return **an error, a warning, or success with a status flag**?
3. Which nodes are included in the check? Are any nodes down or unreachable?
4. If the client timed out, could the DDL have been partially applied or already completed?

**A timeout is not enough to conclude that DDL definitely did not run.** Before retrying, inspect the actual schema and migration state. Using `CREATE TABLE IF NOT EXISTS` can make operations easier to retry, but does not confirm that an existing table matches **the entire desired schema**.

## 5. How Is Schema Agreement Checked?

### 5.1. Observing at the Cluster Level

In Cassandra operations, use version-appropriate administrative tools to inspect the schema versions known across nodes. For example:

```bash
nodetool describecluster
```

The output typically includes **schema versions**. If nodes are split across multiple version groups, the cluster may be mid-propagation or experiencing synchronization issues.

Cross-check node status, topology, schema-related logs, and monitoring systems. Do not draw conclusions from a single tool invocation, since observed state can change while propagation is underway.

**Note:** Output formatting and which nodes are listed depend on Cassandra version, cluster state, and observation scope. A downed node may not participate in the check at that moment.

### 5.2. Java Driver and CqlSession

In **DataStax/Apache Cassandra Java Driver 4.x** versions exposing a schema agreement API, applications or migration tools can check via `CqlSession`.

Conceptual example:

```java
import com.datastax.oss.driver.api.core.CqlSession;

public final class SchemaAgreementGate {
    public static void requireAgreement(CqlSession session) {
        if (!session.checkSchemaAgreement()) {
            throw new IllegalStateException(
                "Cassandra schema agreement has not been reached"
            );
        }
    }
}
```

In practical usage:

- Check the exact API and timeout behavior of **the driver version in use**.
- Do not invoke this check on every business request; reserve it for migrations, readiness of schema-dependent components, or targeted operations.
- Returning `true` reflects **the nodes observable by the driver**, and does not prove offline nodes have received the schema.
- Returning `false` does not diagnose the root cause. Check node health, logs, and in-flight DDL.

This is a **necessary gate in a safe workflow**, not complete proof that the entire application can use the new schema.

### 5.3. Verifying the Exact New Table and Columns

Beyond agreement, migrations should verify that the final schema actually matches what the application requires. For example, after adding `source_system`:

- Keyspace `app_data` exists.
- Table `events_by_device_day` exists.
- Column `source_system` has type `text`.
- Primary key remains `((device_id, event_day), event_time, event_id)`.

Query schema metadata or use CQL tools to verify. **Checking only that a column name exists is insufficient** if a migration could share a name with the wrong type, wrong key, or wrong table options.

Driver-side metadata also has its own refresh mechanism; ensure the application's metadata is updated appropriately. If driver metadata remains stale, the application may continue seeing the pre-migration schema even after the cluster reaches agreement.

## 6. When Is the Application Actually Allowed to Use the New Schema?

Apply a set of **readiness conditions** rather than a single "schema agreement = true" flag.

| Condition | How to Verify | If Not Yet Met |
| --- | --- | --- |
| **1. DDL applied** | Migration tool records status and verifies physical schema. | Do not activate code using the new structure. |
| **2. Agreement reached in required scope** | Check schema versions and node status. | Keep new feature off; investigate slow propagation. |
| **3. App-side metadata and queries ready** | Driver sees table/columns; required prepared statements prepare cleanly. | Refresh metadata / re-prepare per driver mechanism. |
| **4. App compatible with existing data** | Read old rows, test writing new rows, verify null/default handling in business logic. | Use compatible logic or backfill first. |
| **5. Additional dependencies complete** | Backfill, index build, permissions, and related service rollouts as needed. | Enable only the feature slices whose conditions are satisfied. |

For example, the new `source_system text` column may exist cluster-wide, yet rows written **before the column was added** will not magically carry a source value. If the application requires every event to have `source_system`, agreement **does not perform backfill** for you. You need rules for interpreting `null`, a backfill mechanism, or delaying the dependent feature.

### Conditions Vary by Type of Change

| Schema Change | When Is It Safe for New Code to Start Using It? |
| --- | --- |
| **Add optional regular column** | Once the schema is verified operationally, app/driver receives updated metadata, and code handles `null` on legacy rows. |
| **Create new table** | After agreement, verifying table and permissions exist; new code can prepare/query by the table's partition key. |
| **Add index or search mechanism** | Must also check index build/availability status and test queries; agreement alone does not prove existing data is fully indexed. |
| **Change partition key model** | Usually requires a new table, dual-write/backfill, and controlled query cutover; cannot just edit entity annotations. |
| **Drop column or table** | Only after all related apps stop using it and compatibility/migration plans are complete. |

**Principle:** When **the new schema becomes visible** and when **the new business feature is safe to enable** may be two different moments.

## 7. Expand–Migrate–Contract Workflow for Spring Data Cassandra Applications

Suppose the current service version writes to `events_by_device_day`, and the new version wants to add `source_system`.

### Phase A — Expand: Compatible Schema Change

1. Create a versioned migration with its own execution history; centralize DDL management so multiple instances do not `ALTER` the table concurrently.
2. Execute `ALTER TABLE app_data.events_by_device_day ADD source_system text;`.
3. Wait for/check schema agreement within a bounded timeout; verify the actual schema and key nodes.
4. On error or timeout, record state and investigate before proceeding—never blindly deploy new code.

Adding an optional regular column is typically compatible so **older application versions keep running**, provided old code does not rely on fixed-schema assumptions broken by the addition.

### Phase B — Deploy: Release Code Understanding the New Schema

Once the schema is ready, deploy the new version:

```java
@Table("events_by_device_day")
public class DeviceEvent {
    @PrimaryKey
    private DeviceEventKey key;

    @Column("event_type")
    private String eventType;

    @Column("source_system")
    private String sourceSystem; // May be null for legacy data.

    // Constructors and getters/setters per project conventions.
}
```

Ensure `DeviceEventKey` maps the table's exact key. `sourceSystem` is a **regular column** and does not alter the partition key.

When old and new service instances run side by side, old instances will not write `source_system`; treat its absence as valid during the transition window. Do not enforce the attribute as mandatory at the business layer while old data and old instances lack it.

### Phase C — Migrate Data: Backfill If Needed

If business logic requires historical data to carry values for the new field:

1. Identify the source for deriving `source_system` on older events.
2. Design a resumable/retryable backfill job reading by partition with proper paging.
3. Rate-limit writes to avoid overloading the cluster; write to the exact existing primary keys.
4. Count and reconcile rows still lacking values, accounting for TTL effects and concurrent updates.

Backfilling can take hours or days depending on data volume. Do not block an HTTP service startup process waiting for an entire backfill unless your architecture specifically requires it; keep data jobs decoupled from application rollouts.

### Phase D — Enable: Turn On Features Using the New Field

Once schema, app, and data satisfy all conditions, enable features depending on `source_system`. Use feature flags or controlled rollouts.

If adding only an **optional display column**, feature activation can happen earlier; if accurate reporting across **all historical data** is required, wait for backfill and reconciliation results.

### Phase E — Contract: Remove Old Structures Only When Certain

In migrations moving to a new table, drop old tables/columns only when:

- Every relevant service reads and writes using the new model.
- Data has been backfilled, reconciled, and covered by a clear recovery plan.
- No background job, report, batch pipeline, or external consumer still uses the old schema.

**Dropping columns or tables is hard to reverse at the data layer.** Schedule it as a separate step, never bundled with the first release using the new schema.

## 8. Real-World Failure Story: Startup Outruns Migration

A system deploys multiple Spring Boot replicas simultaneously:

```text
08:00  Migration pod sends ALTER TABLE ADD source_system
08:00  App pod A starts up, preparing a query with source_system
08:00  A Cassandra node is still on the old schema
08:01  Prepared statement on that access path fails
08:01  Migration detects the cluster reached agreement
08:02  Pod B retries the query and succeeds
```

These timestamps are illustrative only. Failure mechanics vary by driver, topology, and load-balancing behavior.

### Why Shouldn't This Error Be Fixed with Infinite Retries?

Short retries can help transient failures **if the operation is idempotent**, yet retries do not fix root causes:

- DDL has not been applied yet.
- The cluster has not reached consensus.
- The driver still holds stale metadata or prepared statements.
- The new schema does not match expectations.

Retrying every request aggressively can trigger a query storm, mask migration failures, and inflict erratic timeouts on users.

### Reliable Deployment Pattern

Separate responsibilities cleanly:

```mermaid
flowchart LR
    M["Single migration job"] --> S["DDL + schema verification"]
    S --> G["Schema readiness gate"]
    G --> D["Deploy new application"]
    D --> F["Enable feature via rollout/flag"]
```

A **schema gate** can be a pipeline stage or a startup precondition for applications needing the new structure. The gate passes only after DDL is verified and required compatibility checks succeed. On timeout, halt the new feature rollout and require root-cause investigation.

There is no need to make every HTTP request call `checkSchemaAgreement()`. This is a **deployment-boundary guardrail**, not part of per-request business logic.

## 9. Impact on Spring Boot, Repositories, and CassandraTemplate

### 9.1. Prevent Instances from Competing on Migrations

Spring Data Cassandra provides schema-action options depending on version, and Spring Boot integrates them automatically. For multi-instance production systems, **manage DDL via a migration job or coordinated release workflow**, rather than having every instance create/alter/drop tables at startup.

In Spring Boot setups supporting the property, disabling automatic schema actions looks like:

```yaml
spring:
  cassandra:
    contact-points: cassandra.internal.example
    local-datacenter: dc1
    keyspace-name: app_data
    schema-action: none
```

This is a **directional configuration example**. Verify property names, supported values, and actual behavior for your **Spring Boot / Spring Data Cassandra version**. Replace hostnames, datacenter, and keyspace with real cluster details; authentication/TLS settings are omitted here.

### 9.2. Entity Mappings Must Align with the Physical Schema

`CassandraMappingContext` interprets `@Table`, `@Column`, `@PrimaryKey`, and related annotations. `MappingCassandraConverter` reads and writes data based on that metadata.

If the application declares a new column before the cluster applies the schema, Spring building mapping beans successfully **does not prove** CQL queries referencing that column will succeed. In particular, default configurations and any version-specific schema validation features cannot replace waiting for schema propagation and verifying migrations.

### 9.3. Prepared Statements and Metadata After DDL

Prepared statements are created within the schema context known to the driver/node at prepare time. After schema changes, the driver tracks topology/schema events and may re-prepare under specific conditions.

For changes affecting live CQL queries:

- Schedule schema migrations **before** deploying code that references new columns or tables.
- Prepare new queries only after the required structures are ready on the cluster and metadata has updated.
- For errors right after DDL, inspect driver metadata and prepared statements instead of blaming converters by default.
- Monitor `InvalidQueryException`, prepare errors, timeouts, and abnormal retry spikes.

Depending on the change, you may need to reinitialize application access paths or cached statements built on old schema assumptions; follow your driver version's guidance rather than blindly closing and reopening `CqlSession` on every error.

### 9.4. When CassandraTemplate Runs Valid Queries Yet Remains Slow

Agreement speaks only to **schema**; it does not guarantee that partition keys, clustering columns, paging, or consistency match the workload.

After migrating a new table, check:

- Which key columns queries use to locate partitions.
- Whether `ALLOW FILTERING` is hiding an unsuited query.
- Partition sizes, load distribution, and hot-partition risk.
- Whether page size, timeouts, and consistency levels fit.
- Whether the new table holds enough data for results to be meaningful.

A schema that is "ready" while queries remain slow is a **separate data-modeling or performance problem** requiring dedicated investigation.

## 10. Checks in Multi-Datacenter Clusters or When a Node Is Down

Suppose a cluster spans two datacenters, each with multiple nodes, and one node is down during a migration.

Even if all live nodes report the same schema version, the downed node remaining outdated is an **operational risk** to record. When that node rejoins, the cluster must reconcile its schema state; applications must never treat a limited-scope agreement check as an absolute guarantee that every node is safe to serve traffic.

Deployment procedures should define clearly:

1. **Required node/DC readiness scope** before enabling new access paths.
2. **Cluster health criteria**: whether required nodes are up, decommissioning/replacing, or experiencing gossip/network issues.
3. **Wait timeouts** and fallback actions if agreement is not reached.
4. **How returning nodes rejoin** without serving stale schemas on new access paths.
5. **How app/driver instances verify** metadata refresh and that key queries prepare/execute cleanly.

A migration may succeed in the current datacenter while services in another datacenter have not yet switched to the new schema. Release plans must reflect the full rollout scope rather than inferring readiness from a single pod check.

## 11. Troubleshooting Slow or Unreached Schema Agreement

| Symptom | Likely Cause to Investigate | Action |
| --- | --- | --- |
| After `ALTER TABLE`, nodes report multiple schema versions | Schema propagation incomplete or a node is hard to reach. | Inspect topology, node health, logs, and schema version tools; wait within bounds and resolve root cause. |
| DDL hits client timeout | Statement may have succeeded while response or agreement wait timed out. | Inspect actual schema and migration state before retrying; never assume DDL did not run. |
| Driver reads old data, but querying new column errors | Node, metadata, or prepared statement not ready, or DDL was not applied properly. | Inspect cluster schema, agreement, driver metadata, and executed CQL. |
| Repository starts up cleanly, yet saving entities fails | Java mapping changed while physical schema lacks column or has incompatible type. | Compare `@Column`/`@PrimaryKey` with schema and rollout order. |
| Migration created table, yet queries return empty | New table not backfilled or write path still targets old table. | Check dual-write/backfill status and feature rollout gates. |
| New index exists, yet results/performance miss expectations | Index build not ready or query unsuitable for index. | Check version-specific index status and workload; do not use agreement as the sole metric. |
| Schema changed while a node was down | Agreement check may have excluded the downed node. | Set health gates, monitor node recovery, and verify schema before taking traffic. |

### When a Node Appears "Out of Schema Sync"

Do not immediately wipe local data, mass-restart nodes, or manually edit system tables to force schemas to match. Inspect logs, versions, network/topology state, and migration history. When operational intervention is necessary, follow procedures and tools documented for your deployed Cassandra version.

### When the Client Receives an Error, Yet DDL May Have Applied

Follow this sequence:

1. Pause rollout of new code depending on the changed schema.
2. Inspect actual keyspaces/tables/columns and recorded migration status.
3. Check agreement, node health, and logs.
4. If the schema is already correct, update/resume migration state via your migration tool without re-issuing unnecessary DDL.
5. If the schema is incomplete or in an intermediate state, determine a safe remediation step per your Cassandra version docs and migration plan.
6. Test new queries on real access paths before enabling the feature.

What matters most is **verifying current state**. A client timeout alone is never enough to know whether the system changed or not.

## 12. Quick Deployment Decision Table

Suppose a new feature requires the `source_system` column:

| State | Enable Reading/Writing the New Column? | Reason |
| --- | --- | --- |
| Migration not yet run | **No** | Column does not exist in schema yet. |
| DDL just ran, agreement unconfirmed | **No** | Some nodes may still see the old schema. |
| Agreement reached, driver still does not see column | **No** | Metadata/prepared statements not yet in ready state. |
| Schema valid, driver ready, code handles missing values | **Yes** | Technical conditions for an optional column are met; proceed per rollout plan. |
| Schema valid, but feature needs column across all historical data | **Depends on backfill** | Agreement does not populate values on legacy rows. |
| Schema valid, but required index is not ready | **Do not enable index-dependent queries** | Index readiness is an additional gate. |

In multi-service systems, "Yes" also depends on which services have deployed and whether older versions remain compatible with new reads/writes.

## 13. Self-Check Questions

**Question 1.** A migration executes `ALTER TABLE ADD source_system` and the statement returns success. Can you immediately deploy repositories using that column?

**Answer:** Not conclusively yet. Verify how the tool/workflow waited for schema agreement, inspect the actual schema and driver state, and evaluate whether the application is compatible with existing rows.

**Question 2.** Schema agreement has been reached. Why can `sourceSystem` on the entity still be `null`?

**Answer:** Cassandra does not automatically populate historical rows when adding a regular column. Rows not yet written with the new field lack a value; you need `null`-handling rules or a backfill.

**Question 3.** Does raising query consistency level to `LOCAL_QUORUM` immediately force nodes on different schema versions to agree?

**Answer:** No. Consistency level controls how many replicas respond during data reads/writes; schema propagation and agreement are a separate metadata management process.

**Question 4.** If a migration needs to change the partition key of `events_by_device_day`, is editing `@PrimaryKeyColumn` in the entity enough?

**Answer:** No. The partition key is a property of the CQL schema and data placement. You typically need to design a new table, implement compatible write/read paths, backfill, and cut over under control.

**Question 5.** One node was offline during a migration. Online nodes report the same schema version. Are all nodes guaranteed ready to serve the new query?

**Answer:** No. Agreement among observable nodes does not prove the offline node received the update. You must account for node health, traffic routing scope, and how the node rejoins.

## Summary

**Schema agreement** signals that nodes within the check scope share the same view of a Cassandra schema version. It reduces errors caused by nodes disagreeing on tables and columns after DDL, yet **does not automatically guarantee** driver metadata is refreshed, data is backfilled, indexes have finished building, or application versions are compatible.

For **Spring Data Cassandra**, when an application may use a new schema should follow an ordered workflow: **execute DDL → verify schema agreement and physical structure → verify app metadata/queries → verify compatibility and data → activate feature**. Repositories, `CassandraTemplate`, and entity mappings work reliably only when the CQL schema truly matches; controlled schema management is essential when operating distributed Cassandra.
