# Initializing Keyspaces and Running CQL Scripts

## 1. Lesson Objectives

In **Spring Data Cassandra**, entities, repositories, and `CassandraTemplate` operate on tables managed by **Apache Cassandra**. Before the application accesses data, the cluster must have a **keyspace** with an appropriate replication policy and **CQL tables** whose partition keys and clustering keys satisfy business queries.

This lesson belongs to the **Schema Management** chapter and walks through setting up schemas using CQL scripts that can be stored in version control. After this lesson, you will know how to:

1. Understand what a keyspace holds, how it differs from a table, and why replication must be declared per data center (DC).
2. Create a keyspace, table, and sample data using CQL tailored to a specific query.
3. Execute `.cql` files with `cqlsh -f`, directly or inside a Docker container.
4. Inspect data and keyspace/table metadata, and detect when a schema differs from expectations.
5. Distinguish **initial bootstrap**, **re-running scripts**, and **schema migration** once the application already holds data.
6. Keep Spring Data Cassandra's role clear: mapping and querying data via repositories or templates, without silently mutating production schemas.

> Examples use a **single-node** Cassandra instance in data center `dc1` with replication factor (RF) `1` for learning. When moving to a real cluster, the operations team must design RF, nodes, racks, and DCs for fault-tolerance targets; never copy lab settings verbatim into production.

## 2. What Is a Keyspace and How Does It Relate to the Data Model?

A **keyspace** is a logical namespace containing tables and related schema structures. A keyspace also defines how data is **replicated** across nodes via its `replication` property. Choosing the **partition key** happens at the **table** level, not in the keyspace declaration.

```mermaid
flowchart TD
    A["Cassandra Cluster"] --> B["Keyspace app_training"]
    B --> C["Replication strategy<br/>NetworkTopologyStrategy / RF"]
    B --> D["Table events_by_tenant_month"]
    D --> E["Partition key<br/>(tenant_id, bucket_yyyymm)"]
    D --> F["Clustering columns<br/>created_at, event_id"]
    E --> G["Token and replica set"]
    C --> G
```

Terms to distinguish:

| Term | What Does It Determine? | Example |
| --- | --- | --- |
| **Keyspace** | Collection of tables and data replication policy. | `app_training` |
| **Data center** | Group of nodes in Cassandra topology; affects replication and DC-aware routing. | `dc1` |
| **Replication strategy** | How Cassandra chooses replicas. | `NetworkTopologyStrategy` |
| **Replication factor (RF)** | Desired number of copies of each partition within the configured scope, typically per DC. | `'dc1': 1` in lab |
| **Partition key** | Determines the partition and token used to locate the replica set. | `(tenant_id, bucket_yyyymm)` |
| **Clustering columns** | Sort and identify rows **within the same partition**. | `created_at DESC, event_id ASC` |
| **Consistency level (CL)** | Number of replica acknowledgments required before a data operation succeeds. | `LOCAL_ONE`, `LOCAL_QUORUM` |

**RF differs from CL:** `CREATE KEYSPACE` defines replica count and placement; the application, driver, or CQL statement at runtime determines read/write consistency levels. For example, in a DC with RF = 3, `LOCAL_QUORUM` requires two responses; in a lab with RF = 1, quorum is still just one replica. You cannot test three-replica cluster fault tolerance by setting RF = 3 on a single node.

### Why Use NetworkTopologyStrategy?

With `NetworkTopologyStrategy`, you specify how many replicas each DC needs. This expresses replication meaningfully when scaling to multiple DCs. Theoretical example for a cluster with **enough nodes in each DC**:

```sql
-- Multi-DC topology illustration; DO NOT run in a single-node lab.
CREATE KEYSPACE example_multi_dc
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3,
  'dc2': 3
};
```

Examples in this lab will use `'dc1': 1`. The name `dc1` must match the data center name actually reported by the Cassandra node. Changing the DC name in a script without changing the cluster topology **does not create** a new DC.

## 3. Preparing the Lab Environment

You will need:

- An Apache Cassandra instance reachable via CQL, e.g., through Docker Compose or an existing lab cluster.
- The `cqlsh` tool compatible with your Cassandra version. With the official Docker image, you can invoke `cqlsh` **inside the container**.
- Privileges to create keyspaces and tables in the lab environment.
- A text editor to create `.cql` files in **UTF-8**.

To make this lesson reproducible locally, the example uses the minimal Compose configuration below. Create a `cassandra-schema-lab` directory containing a `compose.yaml` file and a `cql` directory.

```text
cassandra-schema-lab/
├── compose.yaml
└── cql/
    ├── 001-create-keyspace.cql
    ├── 002-create-tables.cql
    ├── 003-seed-dev.cql
    └── 004-verify.cql
```

Contents of `compose.yaml`:

```yaml
name: cassandra-schema-lab

services:
  cassandra:
    image: cassandra:4.1
    ports:
      - "127.0.0.1:9042:9042"
    environment:
      CASSANDRA_CLUSTER_NAME: schema-lab
      CASSANDRA_DC: dc1
      CASSANDRA_RACK: rack1
      CASSANDRA_ENDPOINT_SNITCH: GossipingPropertyFileSnitch
      MAX_HEAP_SIZE: 1024M
      HEAP_NEWSIZE: 256M
    volumes:
      - cassandra-data:/var/lib/cassandra
      - ./cql:/cql:ro

volumes:
  cassandra-data:
```

Key details:

- `127.0.0.1:9042:9042` exposes the CQL port **on the host machine**; when `cqlsh` runs inside the container, it uses the internal port.
- `./cql:/cql:ro` mounts the script directory into the container in **read-only** mode. Thus `cqlsh -f /cql/...` can open files by their in-container paths.
- `cassandra-data` is a named volume retaining data and keyspace metadata across container recreations.
- The heap values are merely a starting point for a learning machine. Cassandra needs adequate RAM, CPU, and disk; production sizing must be evaluated separately.

From the directory containing `compose.yaml`, run:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=80 cassandra
```

**Container Up does not mean CQL is ready.** Verify:

```bash
docker compose exec cassandra nodetool status
docker compose exec cassandra cqlsh -e "SELECT cluster_name, data_center FROM system.local;"
```

Once ready, the node typically shows status `UN` (**Up/Normal**), and the query returns `schema-lab` and `dc1`. If `cqlsh` reports a connection failure, check logs and Docker resources, and retry after startup finishes.

If you already have another Cassandra instance, you can **skip the Compose part** and point `cqlsh` at that instance; just adjust the DC name, RF, endpoint, and account permissions. The CQL files below illustrate the exact same workflow.

## 4. Writing the Keyspace Creation Script

File `cql/001-create-keyspace.cql`:

```sql
-- Create keyspace for a single-node learning environment in DC dc1.
CREATE KEYSPACE IF NOT EXISTS app_training
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
}
AND durable_writes = true;
```

Part-by-part explanation:

| Syntax | Meaning |
| --- | --- |
| `CREATE KEYSPACE` | Creates the logical namespace and replication policy. |
| `IF NOT EXISTS` | If the keyspace **already exists**, Cassandra does not raise an "already exists" error for this statement. |
| `app_training` | Keyspace name; unquoted identifiers are typically normalized to lowercase. |
| `'class': 'NetworkTopologyStrategy'` | Uses DC/rack topology-aware replication. |
| `'dc1': 1` | Each partition has one replica in DC `dc1` in a single-node lab. |
| `durable_writes = true` | Enables standard durable commit-log writes for the keyspace; this is the default in common configurations. |

**Critical point:** `IF NOT EXISTS` only suppresses errors when the object already exists; it **does not compare and fix** replication strategy, RF, or other attributes to match the script. If `app_training` was previously created with `'dc1': 2`, re-running this statement will not automatically change RF to `1`. Deployment workflows must include a step to **verify the actual schema**.

Open `cqlsh` interactively to test statements while exploring:

```bash
docker compose exec cassandra cqlsh
```

Inside `cqlsh`, after creating the keyspace you can inspect:

```sql
DESCRIBE KEYSPACE app_training;

SELECT keyspace_name, replication, durable_writes
FROM system_schema.keyspaces
WHERE keyspace_name = 'app_training';
```

`DESCRIBE` is a **`cqlsh` meta-command**, not a standard CQL `SELECT` syntax executable by every Java Driver call. With Spring Data or the Java Driver, use driver metadata or query system tables where appropriate.

## 5. Writing the Query-Driven Table Creation Script

Suppose the requirement is **fetching the most recent events for a tenant within a given month**. An initial design is a table with composite partition key `(tenant_id, bucket_yyyymm)` and clustering columns `created_at`, `event_id`.

File `cql/002-create-tables.cql`:

```sql
-- Table serving event queries for a single tenant in a single month.
CREATE TABLE IF NOT EXISTS app_training.events_by_tenant_month (
    tenant_id uuid,
    bucket_yyyymm int,
    created_at timestamp,
    event_id uuid,
    event_type text,
    summary text,
    PRIMARY KEY ((tenant_id, bucket_yyyymm), created_at, event_id)
) WITH CLUSTERING ORDER BY (created_at DESC, event_id ASC);
```

Primary read path for the table:

```sql
SELECT tenant_id, bucket_yyyymm, created_at, event_id,
       event_type, summary
FROM app_training.events_by_tenant_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND bucket_yyyymm = 202611
LIMIT 20;
```

What to understand:

1. `tenant_id` and `bucket_yyyymm` **together** form the partition key. Both values must be supplied to route directly to a logical partition.
2. `created_at DESC` places newer events first inside the partition; `event_id` distinguishes rows sharing the same timestamp.
3. Monthly bucketing reduces the risk of unbounded partition growth, though a tenant with huge monthly event volume can still cause a **hot/large partition**. When needed, bucket design must be based on actual data volume.
4. The table is designed for queries by tenant and month, **not** arbitrary cluster-wide searches by `event_type`. Do not treat `ALLOW FILTERING` as a general solution for an undesigned query pattern.
5. `IF NOT EXISTS` on `CREATE TABLE` also **does not upgrade an existing table** if columns or keys differ from the desired CQL. Schema drift must be detected and handled via explicit migrations.

Why not create one table with every business attribute and let repositories search any field? Because Cassandra selects replicas by partition key, orders by clustering columns, and lacks general joins like relational databases. Table decisions are **performance and correctness decisions**, not merely shapes for Java object serialization.

## 6. Sample Data and Verification Script

File `cql/003-seed-dev.cql` contains test data with deterministic UUIDs for easy repeatability in a lab environment:

```sql
INSERT INTO app_training.events_by_tenant_month (
    tenant_id, bucket_yyyymm, created_at,
    event_id, event_type, summary
) VALUES (
    11111111-1111-1111-1111-111111111111,
    202611,
    '2026-11-25T08:00:00Z',
    22222222-2222-2222-2222-222222222222,
    'ORDER_CREATED',
    'Order created'
);

INSERT INTO app_training.events_by_tenant_month (
    tenant_id, bucket_yyyymm, created_at,
    event_id, event_type, summary
) VALUES (
    11111111-1111-1111-1111-111111111111,
    202611,
    '2026-11-24T08:00:00Z',
    33333333-3333-3333-3333-333333333333,
    'ORDER_PAID',
    'Order paid'
);
```

File `cql/004-verify.cql`:

```sql
-- 1. Check keyspace details.
SELECT keyspace_name, replication
FROM system_schema.keyspaces
WHERE keyspace_name = 'app_training';

-- 2. Check registered tables in the schema.
SELECT table_name
FROM system_schema.tables
WHERE keyspace_name = 'app_training';

-- 3. Check query results by partition key.
SELECT tenant_id, bucket_yyyymm, created_at,
       event_id, event_type, summary
FROM app_training.events_by_tenant_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND bucket_yyyymm = 202611
LIMIT 20;
```

The final query should return two events, with `2026-11-25` appearing before `2026-11-24` due to the clustering order configuration. Use sample seed data **only for dev/lab**; never automatically seed dummy data into production.

Note on re-running seed scripts: `INSERT` in Cassandra is an upsert by primary key. The two `INSERT` statements above use fixed keys so they do not multiply rows on repeated runs, yet they **are still new writes** and can overwrite updated timestamps, TTLs, or modified data. Never assume a seed script is always safe to re-run repeatedly against real data.

## 7. Executing CQL Scripts with cqlsh

### 7.1. Running Files Inside the Container

Since `./cql` is mounted at `/cql`, the commands below can be executed sequentially from the Compose directory:

```bash
docker compose exec -T cassandra cqlsh -f /cql/001-create-keyspace.cql
docker compose exec -T cassandra cqlsh -f /cql/002-create-tables.cql
docker compose exec -T cassandra cqlsh -f /cql/003-seed-dev.cql
docker compose exec -T cassandra cqlsh -f /cql/004-verify.cql
```

`-f` accepts a **file path as seen from the environment running `cqlsh`**, which is `/cql/...` inside the container here. `-T` disables pseudo-TTY allocation in `docker compose exec`, making it suitable for non-interactive pipeline execution.

To run a quick verification command without creating a new script file:

```bash
docker compose exec -T cassandra cqlsh -e "DESCRIBE KEYSPACE app_training;"
```

`-e` executes a command string passed on the command line. For lengthy DDL or seed operations, `.cql` files are much easier to review and reproduce than multiline `-e` commands.

### 7.2. If cqlsh Is Installed on the Host Machine

You can run directly from the host against the port-mapped endpoint:

```bash
cqlsh 127.0.0.1 9042 -f cql/001-create-keyspace.cql
cqlsh 127.0.0.1 9042 -f cql/002-create-tables.cql
cqlsh 127.0.0.1 9042 -f cql/004-verify.cql
```

Ensure a compatible `cqlsh` version is installed and TCP access is permitted. The fact that `cqlsh` works inside the container **does not prove** the host can connect if port mappings or firewall rules are misconfigured.

### 7.3. When Running via PowerShell or CI

The `docker compose exec -T ... cqlsh -f ...` commands above work in PowerShell as well because the file paths are **inside the container**. Avoid relying on complex shell redirection or variable interpolation when you can mount the script directory directly.

In automation, always execute **scripts in exact order**, check exit codes and stderr/stdout, and finally **verify the schema**. Never treat `IF NOT EXISTS` as proof that every object matches the expected structure.

To separate schema setup from test data, production pipelines **must not run** `003-seed-dev.cql`, and should ideally use a migration mechanism with version tracking and dedicated privileges.

### 7.4. Understanding Multi-Script Execution

`cqlsh -f` submits **multiple CQL statements sequentially**, but the DDL list itself **is not an atomic transaction**. For example, if creating the keyspace succeeds and creating the second table fails, the system still retains the earlier changes.

Therefore, a reliable workflow should:

1. **Validate inputs:** Cassandra version, DC, DDL privileges, replication config, and files to deploy.
2. **Execute in dependency order:** keyspace → tables → incremental migrations → verification.
3. **Fail fast:** halt application release if a script fails or the schema differs from expectations.
4. **Verify post-deployment:** inspect keyspaces, tables, columns, primary keys, required indexes, and metadata/schema agreement in multi-node clusters.
5. **Only open traffic to new code** once the required schema is ready on the cluster.

## 8. Verifying the Actual Schema and Schema Agreement

After running the scripts, open `cqlsh` and run:

```sql
DESCRIBE KEYSPACE app_training;
DESCRIBE TABLE app_training.events_by_tenant_month;
```

This shows the DDL as rendered by `cqlsh`. To check via CQL in tools that do not support `DESCRIBE`:

```sql
SELECT keyspace_name, replication, durable_writes
FROM system_schema.keyspaces
WHERE keyspace_name = 'app_training';

SELECT table_name
FROM system_schema.tables
WHERE keyspace_name = 'app_training';

SELECT column_name, kind, position, type
FROM system_schema.columns
WHERE keyspace_name = 'app_training'
  AND table_name = 'events_by_tenant_month';
```

On a multi-node cluster, schema changes must propagate and converge. Confirm **schema agreement** using driver tools/metadata or appropriate administrative commands before rolling out applications that depend on the new schema. A single-node cluster cannot simulate propagation delays across nodes.

### Why Is SELECTing Two Sample Rows Not Enough?

A query succeeding proves **one** read path works. It does not prove:

- RF/DC match production expectations.
- Primary keys and clustering order match **all** application queries.
- All other tables and indexes have been created completely.
- Every node agrees on the schema version.
- The application handles pagination, timeouts, and consistency per business requirements.

Therefore, verify **schema structure** alongside **query behavior**.

## 9. Connecting the Created Schema to Spring Data Cassandra

Once the schema exists, a **Spring Boot 3.x** application can use the `spring-boot-starter-data-cassandra` dependency and configure:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: app_training
    schema-action: NONE
```

Explanation:

- `contact-points` and `port` point to the CQL endpoint. When the app runs in the **same Docker Compose network**, the service name `cassandra` typically replaces `127.0.0.1`; inside a container, `localhost` refers to that container itself.
- `local-datacenter` must match the DC reported by Cassandra, i.e., `dc1` in this example. This is essential for Java Driver routing.
- `keyspace-name` must point to an **already created** keyspace; this property **does not create the keyspace automatically**.
- `schema-action: NONE` prevents the application from creating, altering, or dropping tables at startup. When schemas are managed via scripts, this is the safe, controllable choice.

If using another Spring Boot version, check the Cassandra property namespace for that exact version. Spring Boot 2.x snippets may use `spring.data.cassandra.*` instead of `spring.cassandra.*`.

### Entity Mapping Must Match the CQL Table

In `events_by_tenant_month`, the key consists of **two partition key columns** and **two clustering columns**. A Spring Data entity uses `@PrimaryKeyClass` and `@PrimaryKeyColumn` to describe the composite key:

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class EventKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "bucket_yyyymm", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private Integer bucketYyyymm;

    @PrimaryKeyColumn(name = "created_at", ordinal = 0,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 1,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private UUID eventId;

    // Add constructors, getters/setters, and equals/hashCode
    // as required by your project's Java and Spring Data version.
}
```

The class above **illustrates the key structure**, and is not yet a complete entity. In a real project, you need `@Table("events_by_tenant_month")`, a `@PrimaryKey` field of type `EventKey`, the remaining fields, constructors, and accessors. The repository uses the exact key type, e.g., `CassandraRepository<EventByTenantMonth, EventKey>`.

Do not expect Spring Data to modify the table to match Java keys when `schema-action: NONE`. When mappings mismatch the schema, the application will fail on reads/writes; that is a signal to **reconcile DDL and code**.

### Using CassandraTemplate or CqlSession for Queries

`CassandraTemplate` supports data operations via the Spring Data abstraction; repositories are convenient for clear queries. When you want to write raw CQL or inspect metadata, you can use `CqlSession` (Java Driver 4.x):

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public class EventQueryService {

    private final CqlSession session;
    private final PreparedStatement findRecent;

    public EventQueryService(CqlSession session) {
        this.session = session;
        this.findRecent = session.prepare(
            "SELECT tenant_id, bucket_yyyymm, created_at, " +
            "event_id, event_type, summary " +
            "FROM app_training.events_by_tenant_month " +
            "WHERE tenant_id = ? AND bucket_yyyymm = ? LIMIT 20"
        );
    }

    public ResultSet findRecent(UUID tenantId, int bucketYyyymm) {
        return session.execute(
            findRecent.bind(tenantId, bucketYyyymm)
        );
    }
}
```

Using a prepared statement with the full partition key gives the driver token-routing information while avoiding string concatenation of values into CQL. For larger results, use the driver's page size/paging state and revisit your bucketing strategy; `LIMIT 20` here only caps the maximum rows returned by the query.

**Note:** `CqlSession`, repositories, and templates are used by the application after the schema exists; they do not replace migration tooling. Each application instance should not re-run all DDL at startup when multiple instances deploy concurrently.

## 10. How Does Initialization Differ from Migration?

A project with only `CREATE KEYSPACE IF NOT EXISTS` and `CREATE TABLE IF NOT EXISTS` scripts is not enough for the full schema lifecycle. Once real data and traffic exist, you need versioned changes, reviews, compatibility checks, and recovery plans.

| Task | Example | Principle |
| --- | --- | --- |
| **Bootstrap** | Create keyspaces/tables in a fresh environment. | Run once in order; verify structure. |
| **Seed dev** | Insert a few sample rows for testing. | Only use in learning/dev environments; never touch real data. |
| **Additive migration** | Add a regular column, create a new table for a new query. | Evaluate compatibility with old/new code; release in multiple steps when needed. |
| **Access-path / key-changing migration** | Split partitions differently, change primary keys, add query-specific tables. | Typically requires creating a new table, backfilling data, dual-writing/reconciling, then cutting over traffic. |
| **RF/topology change** | Add a DC or change replica counts. | Led by operations; do not treat as a harmless `ALTER KEYSPACE`. |
| **Destructive operation** | Drop tables, drop columns/data, change retention. | Requires verified backups/restores and explicit approval workflows. |

### Example of an Additive Column Migration

Suppose the next version needs to record the event source. You can create a new migration, e.g., `005-add-source.cql`:

```sql
ALTER TABLE app_training.events_by_tenant_month
ADD source text;
```

Unlike `CREATE ... IF NOT EXISTS`, **never assume** this `ALTER TABLE ... ADD` statement can be re-run arbitrarily against an already updated schema. Your migration tool should track applied versions and refuse invalid re-runs; if running manually, verify whether the column already exists first.

With multi-instance applications, a safe rollout strategy is:

1. Create a migration **backward-compatible** with the currently running application version; verify the schema is fully applied.
2. Deploy new code that handles historical rows lacking `source`.
3. Backfill or update write paths if business logic requires it.
4. Remove old structures only after old code no longer depends on them and a recovery plan exists.

**You cannot change a Cassandra table's primary key with a simple `ALTER TABLE`** to switch from an old partition key to a new one. The standard practice is to create a new table for the new query pattern, migrate/sync data, and update code. Do not use `BEGIN BATCH` as a "DDL transaction" expecting an entire migration to auto-rollback if one statement fails.

### Version Tracking and Drift Detection

A practical workflow typically needs:

- Immutable, numbered migration files stored in version control.
- Execution via a **single** pipeline/deploy job holding DDL privileges, rather than every Spring Boot instance running it.
- Recording applied versions/checksums, timestamps, and executor identity using a Cassandra-aware migration tool or convention.
- Comparing the actual schema against expected DDL; failing if `IF NOT EXISTS` masks an incompatible definition.
- Taking snapshots/backups before risky migrations and **testing restores**, rather than assuming every change can be rolled back cleanly via reverse DDL.

Cassandra **does not have automatic schema/data rollback** like transactional DDL in some other DBMSs. Break changes into small steps with verification and explicit recovery plans.

## 11. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `cqlsh` reports `Connection refused` or timeout | Cassandra not ready yet, wrong host/port, or Docker network issue. | Check `docker compose ps` and logs; run `SELECT data_center FROM system.local;` once reachable. |
| `CREATE KEYSPACE` fails with unauthorized | Account lacks DDL privileges. | Use a provisioned deploy account/role; do not grant broad DDL rights to the runtime app. |
| Keyspace created, but RF doesn't match script | Keyspace already existed, so `IF NOT EXISTS` ignored the new definition; or wrong DC. | Query `system_schema.keyspaces`, check topology, and plan a controlled RF change. |
| DC/replication error | DC name in `replication` map mismatches cluster or topology is invalid. | Check `system.local` and cluster state; align with actual topology. |
| `CREATE TABLE IF NOT EXISTS` "succeeds" but entity fails | Old table already had a different schema from expected DDL. | Run `DESCRIBE TABLE` and inspect `system_schema.columns`; create a migration instead of relying on `IF NOT EXISTS`. |
| `Unconfigured table`, `InvalidQueryException` | Table creation script not run, wrong keyspace targeted, or query violates primary key rules. | Check script order, keyspace/column metadata, and actual query. |
| Second script runs before keyspace creation script | Wrong migration order. | Run `001` then `002`, and only seed after tables exist. |
| `cqlsh -f` cannot find file | File is on host while `cqlsh` runs **in container** without the path mounted. | Mount `./cql:/cql:ro` or run `cqlsh` from the host. |
| Query by `tenant_id` without `bucket_yyyymm` | Incomplete composite partition key. | Provide the full partition key or design an additional table for the other query. |
| Spring Boot fails on startup with keyspace or DC error | `keyspace-name` doesn't exist yet, local DC mismatches, or wrong endpoint. | Check `system.local`, `DESCRIBE KEYSPACE`, and driver configuration. |
| Nodes disagree on schema after migration | DDL not fully propagated, unreachable node, or cluster issue. | Wait for/check schema agreement; coordinate with Cassandra operations. |
| Re-running script alters test data | Seed uses upsert and overwrites rows sharing the same primary key. | Seed only in dev; version and control data operations. |

### Avoid Three Bad "Quick Fixes"

- **Do not enable `ALLOW FILTERING` to bypass data-model errors** when missing a partition key; it can cause wide scans as data grows.
- **Do not increase RF/CL arbitrarily to fix DDL errors**; RF requires enough matching nodes, and CL controls read/write acknowledgments—neither replaces schema verification.
- **Do not let every application instance run DDL on startup** during rollouts, especially when old and new application versions run side by side.

## 12. Hands-On Exercises and Checklist

### Exercises

1. Create the `app_training` keyspace using `001-create-keyspace.cql`, and verify `replication` from `system_schema.keyspaces`.
2. Run `002-create-tables.cql`, then inspect `DESCRIBE TABLE` and the rows in `system_schema.columns`. Identify the **two partition-key columns** and clustering order accurately.
3. Seed two events and run `004-verify.cql`. Explain why the event with the newer `created_at` appears first.
4. Re-run scripts `001` and `002` in the lab environment. Verify the schema stays unchanged; explain why this **does not prove** these scripts can upgrade an older schema.
5. Create a **separate lab** with an existing table of a different structure, then run `CREATE TABLE IF NOT EXISTS`. Observe how the script does not automatically convert the table to your desired definition.
6. Configure Spring Data Cassandra with `schema-action: NONE`, and test a repository or `CqlSession` reading by `tenant_id` and `bucket_yyyymm`. Observe the error if the keyspace or table has not been created yet.
7. Design a plan for changing the partition key: propose the new table, backfill strategy, read/write behavior during transition, and verification criteria before decommissioning the old table.

### Project Adoption Checklist

- [ ] CQL environment and DC names verified directly from the cluster, not guessed.
- [ ] Keyspace uses a replication strategy and RF matching real topology and fault-tolerance needs.
- [ ] Tables have primary key/clustering columns designed around **the queries to serve**.
- [ ] Bootstrap scripts are stored and reviewed in version control and executed in order.
- [ ] Bootstrap, dev seeding, and production migrations are clearly separated.
- [ ] `IF NOT EXISTS` is never treated as a schema-drift check or migration tool.
- [ ] Schema metadata and schema agreement are verified before allowing new code to use the schema.
- [ ] Spring Data Cassandra uses the right keyspace, local DC, entity mappings, and `schema-action: NONE` when scripts manage schemas.
- [ ] Paging, consistency levels, partition sizes, and query performance have been tested.
- [ ] Migrations have version history, tested backups/restores, and data migration plans when primary keys change.

**Conclusion:** Creating a keyspace **defines replication matching the Cassandra topology**; running CQL scripts **deploys schemas reproducibly and verifiably**. Spring Data Cassandra lets you build entities, repositories, and templates on top of that schema, but correctness and performance still begin with partition keys, query patterns, CL, and controlled migration workflows.
