# Managing Schema Agreement in Multi-Instance Deployments

A **Spring Data Cassandra** system typically runs multiple application instances in front of an Apache Cassandra cluster spanning multiple nodes, or even multiple datacenters. When deploying a new release, the application may need to add a column, create a new query table, or update entity mappings. If every instance independently runs schema-modifying CQL on startup, commands can overlap, some nodes may not yet have received the new schema, and some app instances may already issue queries against the newly added column. The result is intermittent errors: instance A works while instance B throws "unknown column" or fails to prepare queries.

In the **Observability and Operations** chapter, the task is controlling **schema agreement**—the state where Cassandra nodes share the same schema version—before shifting traffic to an application version that depends on the new schema. This lesson ties into how Spring Data Cassandra maps entities, runs `CassandraRepository`/`CassandraTemplate` and CQL queries, and clarifies the boundary between schema, distributed data, and rolling deployments.

## 1. What Does Schema Agreement Actually Mean?

In Cassandra, schema comprises definitions such as keyspaces, tables, columns, data types, indexes, and related objects. Upon receiving CQL DDL such as `CREATE TABLE` or `ALTER TABLE`, the coordinator applies the metadata change and other nodes update their schemas via the metadata distribution mechanism of the running Cassandra version. Convergence **does not necessarily occur instantaneously** across all nodes.

**Schema agreement** is typically understood as observable, relevant nodes reporting the same `schema_version`. This is an important technical check after DDL, yet its scope is bounded:

| State | What you can conclude | What you CANNOT yet conclude |
| --- | --- | --- |
| Live nodes share the same schema version | Observed nodes have converged on one schema version | That schema matches the release requirements |
| Migration finished; CQL DDL returned success | Coordinator processed the request at its acknowledged level | All nodes, all datacenters, and all drivers are ready |
| Driver can prepare the new query on one node | The contacted node understands the CQL and related schema | All traffic paths through the load balancer will succeed |
| Data reads back at `LOCAL_QUORUM` | A data-read guarantee for the chosen replicas and topology | Schema agreement exists or cross-partition transactions exist |
| All app instances use the new schema | Deployed instances can access the same table definition | Every instance is compatible with the new structure or data is backfilled |

**Three concepts that must not be conflated:**

- **Schema agreement:** Cassandra nodes converge on schema metadata.
- **Schema migration completed:** the intended sequence of changes has been applied and verified per release/version.
- **Application compatibility:** both old and new application versions can operate against the schema during each deployment phase.

A cluster can still reach "agreement" on the **wrong schema**—for example, a migration missing a column—or on a new schema with which the old application version is no longer compatible. Therefore, deployment gates must verify both *agreement* and the *expected schema* plus critical queries.

## 2. Why Do Multiple Instances Make Failures Likely?

Suppose three Spring Boot instances share Cassandra access: `app-1`, `app-2`, and `app-3`. A new release adds a `source_system` column to an events table.

```mermaid
sequenceDiagram
    participant CI as Pipeline
    participant A as app-1
    participant B as app-2
    participant C as Cassandra cluster
    CI->>A: Start new version
    A->>C: ALTER TABLE ... ADD source_system
    Note over C: Metadata has not yet converged across all nodes
    CI->>B: Start new version
    B->>C: ALTER TABLE ... ADD source_system again
    Note over C: Duplicate DDL or reading stale schema
    A->>C: SELECT source_system ...
    C-->>A: May fail depending on which node receives the query
```

This situation commonly arises when:

1. Multiple replicas run an auto-create/auto-update schema config at startup.
2. Migration pipelines and application rollouts run in parallel.
3. Two release pipelines modify the same keyspace concurrently.
4. DDL was accepted, yet agreement checking timed out or the network partitioned.
5. The new rollout runs CQL referencing the new column before all query-serving nodes are ready.

Cassandra does not provide a general DDL transaction wrapping an **entire sequence** of schema changes. Running multiple `ALTER TABLE` statements and failing midway can leave partially applied state; never treat a multi-statement script as an automatically rollbackable transaction.

## 3. Deployment Architecture: One Schema Manager, Many Consumers

The single most important control point is **having only one authoritative executor run migrations for a given cluster/keyspace at a time**. Application instances simply consume the pre-prepared schema.

```mermaid
flowchart TD
    P[CI/CD or Release controller] --> J[Single migration job]
    J --> D[(Cassandra cluster)]
    D --> V[Check schema agreement with timeout]
    V --> X[Verify expected schema and canary CQL]
    X -->|PASS| R[Rolling deploy across Spring instances]
    X -->|FAIL| S[Halt rollout and investigate]
    R --> M[Monitor CQL errors, latency, old/new apps]
    M -->|Stable| K[Complete release]
    M -->|Compatibility error| B[Roll back app; keep schema safe]
```

For a Spring Boot 3.x application where migrations are managed independently, example config:

```yaml
spring:
  cassandra:
    keyspace-name: application_data
    schema-action: none
```

The value `none` means Spring Data Cassandra initialization **does not create, update, or drop schema**. Exact property names may vary across Spring Boot/Spring Data branches; verify the actual configuration of your running version. `keyspace-name` here is purely illustrative.

Operationally, you can use a pipeline migration job, a Kubernetes Job, or your organization's chosen schema management tool. **A Kubernetes Job does not automatically guarantee "exactly once"**: retries or multiple pipelines can still trigger multiple executions. Enforce per-environment serialization, release locks, or a dedicated coordinator, plus post-failure reconciliation.

| Component | Responsibility |
| --- | --- |
| Migration job | Apply reviewed CQL changes in controlled order |
| Release controller | Block rollout if migration or schema checks fail |
| Spring instance | Consume existing schema, prepare queries, and serve business logic |
| Health/readiness | Assess instance ability to handle requests; never run DDL itself |
| Observability | Track deployed versions, schema state, CQL errors, and latency |

Do not rely on "every pod runs `CREATE TABLE IF NOT EXISTS` on startup" as your primary migration strategy. A single idempotent statement does not resolve multi-step ordering, races across app versions, or validation of existing table structure.

## 4. Practical Example: Adding a Column While Supporting Rolling Deployment

An application stores events by tenant and month; the primary key is chosen for queries, not arbitrarily derived from Java entities.

Schema prior to upgrade:

```sql
CREATE TABLE activity_by_tenant_month (
    tenant_id text,
    month_bucket text,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((tenant_id, month_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

New requirement: store the originating system name in a `source_system` column. An **expand–migrate–contract** strategy applies compatible changes first:

**Phase 1 — Expand schema (migration M1):**

```sql
ALTER TABLE activity_by_tenant_month
ADD source_system text;
```

Next, wait for schema agreement, verify the column definition in metadata, and run a canary query with the exact partition key. If the column already exists from an earlier run, the job must **verify its actual type and definition** before skipping; never blindly repeat `ADD`.

**Phase 2 — Deploy compatible application:**

- The older version continues querying old columns; the new column does not alter the partition key.
- The new version maps `source_system`, writes it when present, and tolerates `null`/missing values on rows written prior to migration.
- Ensure queries by `tenant_id` and `month_bucket` remain intact; never add `ALLOW FILTERING` merely because of the new field.

Example mapping snippet in a Spring Data Cassandra entity:

```java
import org.springframework.data.cassandra.core.mapping.Column;

// Field of @Table("activity_by_tenant_month") that already defines @PrimaryKey.
@Column("source_system")
private String sourceSystem;
```

This snippet illustrates **one field** inside an entity, not a complete standalone compilable class. Application code must handle `sourceSystem == null` when reading older history; Cassandra does not automatically backfill new columns for existing records.

**Phase 3 — Controlled backfill (if business requires):** process data by partition/bucket using pagination and bounded concurrency while monitoring timeouts and remaining missing data. A full-cluster scan or row-by-row updates lacking partition keys can severely impact performance.

**Phase 4 — Contract in a later release:** drop old columns/read paths only after confirming no running application version needs them. In Cassandra, changing column types or dropping columns can affect data and compatibility; never assume an instantaneous, lossless, symmetric DDL rollback exists.

### Why Not Change Schema and Deploy Simultaneously?

Examine the timeline:

| Step | Cassandra state | Running applications | Action |
| --- | --- | --- | --- |
| T0 | Old schema stable | 100% V1 | Prepare migration and rollback plan |
| T1 | M1 just executed, converging | V1 | Do not deploy code requiring new column yet |
| T2 | M1 agreed, schema valid, canary PASS | V1 | Begin rolling deploy of V2 |
| T3 | New schema stable | V1 + V2 | Monitor queries from both versions |
| T4 | New schema stable | 100% V2 | Complete rollout |
| T5 | After a safe compatibility window | New version | Consider independent backfill/cleanup |

This model reduces simultaneous moving parts, establishes clear stop points when incidents arise, and permits rolling back the application without hastily reversing the new schema.

## 5. Checking Schema Agreement with Cassandra Tools

### 5.1 Cluster-Wide Observation

When granted cluster operational access, two commonly used commands are:

```text
nodetool status
nodetool describecluster
```

- `nodetool status` shows membership, datacenters, and up/down nodes. It helps identify whether a node is disconnected.
- `nodetool describecluster` displays cluster info and **schema versions across the nodes it can observe**. Seeing multiple schema versions listed indicates the cluster has not converged or has an issue requiring investigation.

A condensed illustration (conceptual, not exact output across every version):

```text
Cluster: production
Schema versions:
  6b... : [node-a, node-b]
  8d... : [node-c]
```

The case above **has not achieved schema agreement** across listed nodes. If `node-c` is down or unreachable, assess impact and deployment policy; merely looking at healthy nodes and labeling the cluster `AGREED` does not prove the entire cluster is synchronized.

### 5.2 Cross-Checking via System Tables

Cassandra 4.x can allow querying schema version info known by a node:

```sql
SELECT schema_version FROM system.local;

SELECT peer, peer_port, schema_version
FROM system.peers_v2;
```

In some older versions, peer metadata resides in `system.peers` rather than `system.peers_v2`. Querying system tables on **one coordinator** reflects only its perspective at read time; peer info may lag or omit unreachable nodes. Never rely on a single `SELECT DISTINCT schema_version FROM system.peers_v2` from one node as your sole deployment gate.

For real verification, combine: node status, expected node list, schema versions from reliable observation sources, and confirmation that the expected schema exists. If using a driver API for schema agreement detection, understand which nodes it checks, its timeout behavior, and how it behaves when a node is down.

### 5.3 Verifying Expected Schema and Canary CQL

Even when nodes share a single schema version, a migration might still lack a column, use the wrong type, or define the wrong primary key. Cross-check key metadata details—`keyspace`, columns, types, and keys—against the approved migration manifest.

After verification, run a bounded **canary read** by primary key:

```sql
SELECT occurred_at, event_id, event_type, source_system
FROM activity_by_tenant_month
WHERE tenant_id = ?
  AND month_bucket = ?
LIMIT 1;
```

A canary catches new queries not yet supported by the schema, yet one successful query on one coordinator **does not replace** a cluster-wide agreement check. For higher confidence, scope checks across critical paths and datacenters. Avoid write canaries if they risk inserting unintended business records; write tests belong on controlled test data or clusters.

## 6. Putting Time-Bounded Gates in CI/CD

A deployment pipeline should enforce explicit ordering dependencies and stop conditions:

```text
preflight:
  - check node/datacenter health and concurrent changes
  - confirm snapshot/backup/recoverability for risky migrations
  - confirm no other migration job is active on the same keyspace

run-migration:
  - acquire environment-exclusive execution lock
  - apply reviewed CQL, record migration ID/checksum

wait-and-verify:                         # Pseudocode
  deadline = monotonic_now + 120 seconds  # Illustrative example; size to your cluster
  loop while monotonic_now < deadline:
      if expected_nodes_healthy
         and schema_versions_converged
         and expected_schema_matches
         and canary_queries_pass:
          PASS
      backoff_with_limit()
  FAIL_AND_STOP_ROLLOUT

rolling-deploy:
  - deploy new application version in batches
  - monitor CQL errors, HTTP error rates, latency, and node health
  - pause/intervene if alert thresholds are breached
```

This is a **pseudo-workflow**, not directly runnable commands. `expected_nodes_healthy`, `schema_versions_converged`, and `expected_schema_matches` must be implemented using trustworthy observability tools in your specific environment.

Timeouts must be bounded with clear conditions. Never replace agreement checking with `sleep 30`: a cluster may converge in a few seconds or remain unconverged after 30 seconds. On timeout, **block the rollout**, save node/version diagnostics, and open an investigation instead of letting new instances start blindly.

### Migration Ledger and Post-DDL Timeout Scenarios

If using a migration history table tracking ID, checksum, actor, timestamp, and status, remember that **writing the ledger and applying DDL do not share a Cassandra transaction**. The following can occur:

1. DDL actually applied.
2. The migration runner's connection timed out before receiving the response.
3. The runner failed to mark the migration successful in the ledger.

On rerun, **read the live schema and compare against the expected definition** before deciding to retry. Relying solely on `IF NOT EXISTS` to swallow errors can mask an existing table with the same name yet wrong partition key or column types. Nor does a ledger prevent two concurrent releases from running migrations simultaneously.

## 7. Risks in Multi-Datacenter Deployments

In multi-datacenter Cassandra, systems often have differing topologies and availability targets. A write at `LOCAL_QUORUM` or `LOCAL_ONE` governs **data consistency for reads/writes**, not cluster-wide schema agreement.

Situations requiring dedicated checks:

- **Remote datacenter disconnect:** the local datacenter may update schema first while the remote datacenter has not received it. If the system intends to serve traffic in both places, one DC finishing is not enough.
- **Node down during migration:** the node may need schema updates upon returning. Depending on release policy, block or require explicit risk review; never casually ignore the node simply because apps can temporarily serve off other nodes.
- **Instance drivers refresh metadata at different times:** some instances may refresh/prepare statements earlier than others. Verify cluster state and app readiness post-migration, especially for prepared statements.
- **Cassandra version compatibility:** DDL syntax, system tables, and schema propagation behaviors can vary across Cassandra 3.x/4.x/5.x; test migrations on a version matching production.

Schema agreement verifies only one aspect of deployment; it does not guarantee the keyspace has the right replication factor, partitions are balanced, reads/writes achieve quorum, or new data is backfilled.

## 8. Which Signals Tell You a Deployment Is Safe?

Not every Cassandra distribution emits a built-in `schema_agreement_status` metric under the same name. When building deployment dashboards, you can **build a custom checker** that periodically reads schema state and emits metrics to your observability platform. Clearly distinguish custom metrics from built-in Cassandra/driver metrics.

| Signal group | Example data collected | Operational meaning |
| --- | --- | --- |
| Schema | Distinct schema versions across expected nodes; agreement state | Determines whether cluster has converged |
| Migration | Migration ID, checksum, start/end timestamps, retry counts, status | Shows which release step is pending |
| Cassandra nodes | Nodes up/down, connection errors, system warnings | Spots nodes missing from check coverage |
| Driver/CQL | `InvalidQueryException`, prepare errors, timeouts, unavailable, retries | Detects apps reading mismatched schema or cluster issues |
| Application | Running version per instance, readiness, API errors, and p95/p99 latency | Shows whether errors affect only new releases or both old and new |
| Performance | Query latency, retries, anomalous tombstones/partitions post-migration | Detects new schema/queries causing unexpected load |

Example **custom metric** naming for a dashboard:

```text
deployment_schema_agreement{cluster="main"} = 1
deployment_schema_mismatch_nodes{cluster="main"} = 0
deployment_migration_in_progress{cluster="main"} = 0
deployment_migration_last_success_timestamp_seconds{cluster="main"} = ...
```

The names and values above **must not be assumed to be default Cassandra/Spring Boot metrics**. Checkers must clearly distinguish `0 = no agreement` from `unknown = insufficient data`. If the checker cannot reach the cluster, it must never emit `agreement = 1` merely because it saw no mismatch.

Correlate CQL error logs/traces with `deployment_id`, `application_version`, keyspace, and logical operation name; avoid stuffing partition keys containing user data, paging state, or sensitive values into logs. Log migration IDs to tie incidents back to applied changes.

### Grading Alerts Appropriately

- **Migration running and not yet agreed:** may be a normal transitional state, though duration must be tracked.
- **Deadline exceeded without agreement:** block deployment; alert with nodes/versions and connectivity states.
- **Agreement reached yet canary query fails:** check expected schema, permissions, driver metadata, and CQL statement; do not declare migration complete.
- **Spike in unknown column errors after rollout:** prioritize investigating deployment order, schema metadata, and instances running old/new queries.
- **Multiple app versions active with incompatible schema:** halt rollout and consider rolling back the app before attempting destructive DDL interventions.

## 9. Runbook When Schema Fails to Converge

When a rollout stalls at the schema agreement step, operators should follow a verifiable sequence:

1. **Freeze new rollouts** on the affected keyspace; ensure only the designated migration runner remains active.
2. **Capture current state:** migration ID, timestamp, submitted DDL, Cassandra version, topology, up/down nodes, schema versions, and driver error logs.
3. **Compare live schema** against the expected manifest; check columns, data types, partition keys, and indexes as specified, not just schema version UUIDs.
4. **Inspect divergent nodes** via admin tools and Cassandra logs; distinguish unreachable nodes from live nodes that have not updated metadata.
5. **Address root cause:** restore connectivity/fix node errors, verify partially applied migrations, or fix faulty DDL via a reviewed change.
6. **Re-run bounded checks** across expected nodes and canary queries after resolving the cause; never use infinite retry loops.
7. **Resume rollout only** once schema is accurate, required agreement is met, and critical queries execute cleanly.

Never try to resolve divergence by deleting schema version records, forcing nodes to overwrite metadata, or repeatedly running `DROP/CREATE TABLE`. Those actions risk data loss or worsening the outage. For clusters with long-offline nodes or abnormal topology, follow proper Cassandra operational procedures and evaluate impact across all datacenters before making changes.

### Common Scenarios

| Symptom | Hypothesis to check | First action |
| --- | --- | --- |
| `describecluster` shows multiple schema versions | Node has not updated or lost contact | Check `nodetool status`, network, and node logs |
| Agreement reports true yet `SELECT new_column` fails | Wrong expected schema, skipped migration, or driver/query hitting wrong keyspace | Check column metadata, keyspace, and canary on actual access path |
| Migration runner timed out | DDL applied yet response was lost | Inspect live schema and ledger before retrying |
| New pods crash while old pods stay healthy | New code expects unready schema or incompatible mapping | Pause rolling deploy; inspect CQL/annotations |
| Schema stable yet new queries spike timeouts | Changed access pattern, large partition, fan-out, or unsuitable index | Compare latency/traces/queries by partition key |
| Pipelines A and B both ran migrations | Missing per-release/keyspace serialization | Stop competing pipeline and reconcile which steps executed |

## 10. Testing Migration Strategies Before Production

You cannot verify **cross-node schema convergence** solely with unit tests or a single-node Cassandra container. Separate test layers:

**Unit tests for the release checker:** mock expected node lists, schema versions, disconnected nodes, timeouts, and differing expected schemas. Test that "insufficient evidence" never returns PASS. Real Cassandra is unnecessary to test timers, retry policies, or rollout-blocking logic.

**Integration tests against real Cassandra:** initialize keyspace/tables, apply column-addition migrations, run `CassandraRepository`/`CassandraTemplate` or canary CQL to confirm mapping and queries work. Single-node Testcontainers suits DDL syntax, data types, and reading older records where the new column is `null`; it does not prove multi-node convergence.

**Multi-node staging, when business-critical:** simulate lagging or unreachable nodes, test retry counts, deadlines, and how the controller halts rollout. Also test V1/V2 instances running concurrently against old/new tables.

**Bidirectional compatibility contract tests:** after migration M1, V1 still reads/writes cleanly; V2 reads V1 records including rows missing `source_system`; only V2 uses the new column once schema conditions are satisfied. These tests are far more valuable than testing only the new release against a brand-new schema.

For large migrations with backfills, add bounded load, paging, and consistency tests to avoid saturating the cluster. Migration duration depends on node count, network state, and load; therefore SLOs/timeouts should be calibrated against measurements in matching environments.

## 11. Operational Checklist for Multi-Instance Rollouts

1. Enforce a single migration owner per keyspace and prevent concurrent release pipelines.
2. Configure production Spring instances so startup does not auto-create/drop schema, matching your Spring Boot version.
3. Assign every migration a clear ID, order, checksum, and expected schema; post-timeout reruns must inspect live state.
4. Review DDL for V1/V2 compatibility, change type, primary keys, CQL, and backfill/cleanup plans if applicable.
5. Before rollout, verify expected node/datacenter lists and cluster health metrics.
6. Implement agreement gates with bounded deadlines checking relevant nodes, never relying on a fixed sleep.
7. After agreement, verify expected schema and execute real canary queries checking keyspace and partition paths.
8. Perform batched rolling deploys while watching CQL errors, readiness, latency, and V1/V2 instance ratios.
9. Maintain an application rollback strategy that does not require immediate destructive DDL.
10. Maintain a runbook documenting nodes/versions, migration errors, and how to halt or recover rollouts when convergence fails.

**Key rule to remember:** in Spring Data Cassandra, **schema agreement is a gate verifying Cassandra cluster metadata state**, not a blanket certificate that the entire migration or application is safe. Reliable operations require a single DDL workflow, backward-compatible schema evolutions, time-bounded checks across relevant nodes, real CQL verification, and continuous observability throughout multi-instance rollouts.
