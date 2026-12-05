# Setting Up Cassandra with Docker for a Learning Environment

## 1. Goals and Scope

**Apache Cassandra** is a distributed NoSQL database that stores data by partition and replicates across multiple nodes. To practice **Spring Data Cassandra**, we need a Cassandra instance reachable from a Java application to test entity mapping, repositories, `CassandraTemplate`, CQL, paging, and consistency levels (CL).

Using **Docker** lets you create a reproducible practice environment without manually installing Java, Cassandra Server, and the `cqlsh` tool onto your operating system. This guide sets up a **single Cassandra node** for learning and verifying connections from a Spring Boot application.

After completing it, you will be able to:

1. Create a Cassandra container with Docker Compose, using a volume to persist data across restarts.
2. Verify Cassandra readiness, identify the data center, cluster, and node status.
3. Create a keyspace and table by partition key, and write and read data using CQL.
4. Configure Spring Data Cassandra to connect to the correct host, port, keyspace, and local data center.
5. Recognize common errors such as Cassandra not being ready yet, out-of-memory conditions, port conflicts, or a mismatched DC.
6. Distinguish what can be practiced on a single-node cluster from replication, quorum, and fault-tolerance behaviors that require multiple nodes.

> **Limitation of this environment:** A single Cassandra container is great for learning CQL and Spring Data, but **cannot simulate** losing a replica in an RF = 3 cluster, multi-replica quorums, cross-data-center networking, or production performance. Do not use this sample setup as a production deployment configuration.

## 2. Connection Flow and Key Components

When running Docker on a personal machine, there are three main layers:

```mermaid
flowchart LR
    A["Spring Boot App<br/>Spring Data Cassandra"] -->| "127.0.0.1:9042" | B["CQL port on host machine"]
    B --> C["Cassandra Container<br/>single node, DC dc1"]
    C --> D[("Docker named volume<br/>cassandra-data")]
    E["Docker CLI / Compose"] -->| "Lifecycle management" | C
    F["cqlsh inside container"] --> C
```

- **Cassandra container** runs the database server and listens for CQL native transport on port `9042`.
- **Port mapping** `127.0.0.1:9042:9042` lets applications running **directly on the host machine** connect to the container. The `127.0.0.1` address binds the published port to the host loopback interface.
- **Named volume** persists data under `/var/lib/cassandra` inside the container even when the container is removed and recreated by Compose.
- **`cqlsh`** is the CQL interactive shell; it comes bundled inside the Cassandra image, so we do not have to install extra tools on the host.
- **Data center (DC)** here is named `dc1`; this name must match the `local-datacenter` setting in the Java Driver/Spring Data Cassandra.
- **Keyspace** groups tables and declares the replication strategy. You can think of it similarly to a data organization tier, though it must not be treated as a relational schema allowing arbitrary joins.

## 3. Preparing Docker

You need a running **Docker Engine** and **Docker Compose v2** (Docker Desktop for Windows/macOS typically includes Compose v2). On Windows, you can use PowerShell; the Docker commands below also work in macOS/Linux terminals.

Verify the tools:

```powershell
docker version
docker compose version
```

`docker version` should display both **Client** and **Server** sections. If you only see Client or get an error saying it cannot connect to the daemon, start Docker Desktop/Engine first. `docker compose version` confirms you are using the `docker compose` syntax (with a space).

Cassandra runs on the JVM and needs time to start up; allocate sufficient resources to Docker Desktop, for example **at least around 4 GiB of RAM dedicated to Docker** to leave headroom for the database and the OS/other containers. When the machine is low on resources, you may need to reduce test workloads or tune the heap carefully. You also need several GiB of free disk space and network access to pull the image the first time.

Create an example directory such as `cassandra-lab` anywhere convenient on your machine and place a `compose.yaml` file inside it. This directory is a **sample config file created by the learner**; the lesson does not require modifying any Java project files.

## 4. Creating the Cassandra Container with Docker Compose

Contents of `compose.yaml`:

```yaml
name: cassandra-learning

services:
  cassandra:
    image: cassandra:4.1
    ports:
      - "127.0.0.1:9042:9042"
    environment:
      CASSANDRA_CLUSTER_NAME: learning-cluster
      CASSANDRA_DC: dc1
      CASSANDRA_RACK: rack1
      CASSANDRA_ENDPOINT_SNITCH: GossipingPropertyFileSnitch
      MAX_HEAP_SIZE: 1024M
      HEAP_NEWSIZE: 256M
    volumes:
      - cassandra-data:/var/lib/cassandra

volumes:
  cassandra-data:
```

Explanation of options:

| Component | Meaning | Notes |
| --- | --- | --- |
| `image: cassandra:4.1` | Uses the Cassandra 4.1 branch for a reproducible example at the major/minor level. | This tag may receive patch updates; if the team needs byte-for-byte stability, pin a specific release tag or image digest. |
| `ports` | Maps CQL 9042 from the container to the host loopback. | If port 9042 is already in use, change the **host-side** port and update the application config. |
| `CASSANDRA_CLUSTER_NAME` | Sets the display name for the learning cluster. | Unrelated to the TCP address used by clients. |
| `CASSANDRA_DC`, `CASSANDRA_RACK` | Identifies the node's data center/rack. | Must align with keyspace replication and the driver's local DC. |
| `CASSANDRA_ENDPOINT_SNITCH` | Uses a DC/rack-aware snitch, suitable for practicing topology concepts. | Real multi-DC/rack clusters need dedicated topology design. |
| `MAX_HEAP_SIZE`, `HEAP_NEWSIZE` | Limits/tunes JVM heap for the learning environment. | Appropriate values depend on the Cassandra version and machine resources; do not copy these values to production. |
| `cassandra-data` | Volume storing Cassandra data and metadata. | `docker compose down` preserves the volume; `down -v` deletes Compose-managed volumes. |

> **Why use `cassandra:4.1`?** This lesson picks an explicit version branch to make it easier for beginners to follow. When using a different image, Java Driver, or Spring Boot version, check compatibility and the official documentation of those components. Do not infer "the latest version" from this example.

In a terminal located in the directory containing `compose.yaml`, validate the configuration:

```powershell
docker compose config
```

This command outputs the resolved Compose configuration and reports errors if the YAML has syntax mistakes. Then create and start the container:

```powershell
docker compose up -d
```

To inspect startup progress:

```powershell
docker compose ps
docker compose logs --tail=100 cassandra
```

The first time, Docker has to pull the image and Cassandra initializes system data, so this can take some time. **Container status "Up" does not mean CQL is ready**. Do not guess a fixed number of seconds: use the readiness checks in the next section.

### Can You Use `docker run` Instead?

Yes, though Compose is more convenient when you want to persist config, restart, or add application services later. If you only want a temporary instance, the same idea can be expressed using `docker run` with `-p`, `-e`, and `-v` flags; avoid running **both** instances simultaneously on host port 9042. Subsequent sections use Compose as the main workflow.

## 5. Confirming Cassandra Is Ready

Check the node with `nodetool`:

```powershell
docker compose exec cassandra nodetool status
```

For a healthy node, the status table normally shows the node with code `UN`, meaning **Up/Normal**. If the command fails because Cassandra is still starting up, inspect the logs and retry once services are ready.

Check CQL and node metadata:

```powershell
docker compose exec cassandra cqlsh -e "SELECT cluster_name, data_center, release_version FROM system.local;"
```

Expected output includes `learning-cluster`, `dc1`, and the Cassandra version from the chosen image branch. The `data_center` value returned here is the basis for configuring `local-datacenter` in the Spring application; no need to guess the DC name from an IP address.

Open an interactive CQL shell:

```powershell
docker compose exec cassandra cqlsh
```

Inside `cqlsh`, try:

```sql
DESCRIBE KEYSPACES;
SELECT data_center, rack FROM system.local;
```

The `exit` command exits `cqlsh`. When using `docker compose exec ... cqlsh`, the connection happens **inside the container**; thus it can succeed even if a host application cannot yet connect via port mapping. Both connection paths must be checked independently when troubleshooting.

## 6. Creating a Test Keyspace and Table

To practice query-driven table design, suppose a feature needs to fetch **the latest orders for a customer within a month**. We use a partition key consisting of `customer_id` and `bucket_yyyymm`, then sort results by creation timestamp.

In the `cqlsh` session, run:

```sql
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 1
};

USE learning;

CREATE TABLE IF NOT EXISTS orders_by_customer_month (
    customer_id uuid,
    bucket_yyyymm int,
    created_at timestamp,
    order_id uuid,
    status text,
    total decimal,
    PRIMARY KEY ((customer_id, bucket_yyyymm), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

**Why is the replication factor 1?** The practice cluster has only one node in DC `dc1`, so `'dc1': 1` is the corresponding setting. `NetworkTopologyStrategy` is used to get familiar with DC-aware replication. It **provides no fault tolerance** with only one replica. In production clusters, RF and replica placement across nodes/racks/DCs are designed by operations based on actual requirements.

Write sample data:

```sql
INSERT INTO orders_by_customer_month (
    customer_id, bucket_yyyymm, created_at, order_id, status, total
) VALUES (
    11111111-1111-1111-1111-111111111111,
    202611,
    '2026-11-25T02:00:00Z',
    22222222-2222-2222-2222-222222222222,
    'PAID',
    125000.00
);

INSERT INTO orders_by_customer_month (
    customer_id, bucket_yyyymm, created_at, order_id, status, total
) VALUES (
    11111111-1111-1111-1111-111111111111,
    202611,
    '2026-11-24T02:00:00Z',
    33333333-3333-3333-3333-333333333333,
    'PENDING',
    99000.00
);
```

Read back by partition key:

```sql
SELECT customer_id, bucket_yyyymm, created_at, order_id, status, total
FROM orders_by_customer_month
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND bucket_yyyymm = 202611
LIMIT 10;
```

Results normally display the `2026-11-25` row before `2026-11-24` due to `created_at DESC`. Rows sharing the same partition key are laid out to serve queries by customer and bucket; `order_id` is an extra clustering key ensuring unique rows when orders share the same timestamp.

Key takeaways from this example:

- **Partition key**: the `(customer_id, bucket_yyyymm)` pair determines the partition whose replicas the coordinator locates for reads/writes.
- **Clustering columns**: `created_at` and `order_id` define row ordering *within* a partition. They do not create a global ordering across partitions.
- **Query-driven modeling**: to query by status across all customers, you should not automatically reach for `ALLOW FILTERING` on this table; revisit the query pattern and appropriate tables/indexes.
- **Bucketing**: partitioning data by month reduces the risk of one customer having an unbounded history in a single partition, though a month with extreme order volume can still produce a large partition; evaluate against the workload.
- **Paging**: `LIMIT 10` caps the maximum number of rows returned by the query. For large datasets, the Java Driver uses page size/paging state to fetch pages; do not apply relational SQL `OFFSET` to skip arbitrary rows.

### Consistency Level in a Single-Node Environment

Inside `cqlsh`, you can view and select the consistency level for the interactive session:

```sql
CONSISTENCY;
CONSISTENCY LOCAL_ONE;
```

With RF = 1 in DC `dc1`, `LOCAL_ONE` requires a response from one replica in the local DC. A quorum of one replica is still one replica; therefore, **testing `QUORUM` on a single node does not let you verify how Cassandra tolerates a downed replica**. To practice those scenarios, you need a multi-node cluster with an appropriate RF and observe the number of available replicas.

Do not use `ALL`/`QUORUM` on this example to infer multi-replica overlap guarantees. In real applications, read CL, write CL, RF, and concurrent write/timestamp conflicts must be evaluated together.

## 7. Connecting Spring Data Cassandra from the Host Machine

In a **Spring Boot 3.x** application with the `spring-boot-starter-data-cassandra` dependency, you can declare the equivalent configuration below in the **application's** `application.yml`:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: learning
    schema-action: NONE
```

If the project uses a different Spring Boot generation, check the prefix and properties for that version; for instance, some Spring Boot 2.x versions use `spring.data.cassandra.*`. Do not mix the two namespaces by guessing.

| Property | Value to Set | Why It Is Needed |
| --- | --- | --- |
| `contact-points` | `127.0.0.1` when the app runs on the host | Points to the Docker-published host port; not the container name. |
| `port` | `9042` | Must match the host-side port in `ports`. |
| `local-datacenter` | `dc1` | The Java Driver needs the local DC for routing and applying `LOCAL_`-prefixed CLs. |
| `keyspace-name` | `learning` | Keyspace created via `cqlsh` before the app accesses it. |
| `schema-action` | `NONE` | Prevents the app from auto-creating/dropping tables while learning connectivity; prepare schemas explicitly with CQL. |

With Gradle (in a Spring Boot project already configured with the appropriate plugins and dependency management), the corresponding dependency is:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
}
```

To verify connectivity without writing entities yet, you can use the Spring Boot-configured `CqlSession`. Example:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CassandraConnectionCheck {

    @Bean
    CommandLineRunner verifyCassandra(CqlSession session) {
        return args -> {
            Row row = session.execute(
                "SELECT data_center, release_version FROM system.local"
            ).one();

            if (row == null) {
                throw new IllegalStateException("Unable to read system.local");
            }

            System.out.printf("Cassandra DC=%s, version=%s%n",
                row.getString("data_center"),
                row.getString("release_version"));
        };
    }
}
```

When the application starts successfully, logs printing `DC=dc1` and the Cassandra version indicate that the CQL connection is established. This is a **smoke test**, not a substitute for mapping/repository tests or performance testing.

Next, when writing the entity for `orders_by_customer_month`, fully map the **composite partition key** `(customer_id, bucket_yyyymm)` and **clustering columns** `(created_at, order_id)`. You can use `@PrimaryKeyClass`, `@PrimaryKeyColumn`, `@PrimaryKey`, along with `CassandraRepository` or `CassandraTemplate`. Column names and Java types (e.g., UUID, Instant, BigDecimal) must be compatible with CQL types. Spring Data simplifies access code but does not choose the right partition key for you.

### If Spring Boot Also Runs in Docker

An application on the **same Docker Compose network** as the Cassandra service must use the Docker service hostname, for example:

```yaml
spring:
  cassandra:
    contact-points: cassandra
    port: 9042
    local-datacenter: dc1
    keyspace-name: learning
    schema-action: NONE
```

Inside the application container, `localhost` refers to the **application container itself**, not the Cassandra container. Therefore, the `127.0.0.1:9042` config above is only for applications running on the host. If the application belongs to a different Compose project or Docker network, connect them to the same appropriate network; setting the hostname `cassandra` alone is not enough if Docker DNS cannot resolve that service.

Do not confuse **container running** with **database ready**: even when Compose starts two services in order, the application still needs connection wait logic, readiness checks, or bounded startup retries while Cassandra is still booting.

## 8. Lifecycle, Volume Management, and Environment Cleanup

The following commands run from the directory containing `compose.yaml`:

| Command | Effect | Data State |
| --- | --- | --- |
| `docker compose ps` | View running containers and ports. | Unchanged. |
| `docker compose logs --tail=100 cassandra` | View the last 100 log lines. | Unchanged. |
| `docker compose stop cassandra` | Stop the Cassandra node. | Volume remains. |
| `docker compose start cassandra` | Start the stopped service again. | Data in volume remains. |
| `docker compose down` | Remove Compose containers/network. | Named volume remains by default. |
| `docker compose up -d` | Recreate/start from Compose config. | Reuses named volume if not deleted. |
| `docker compose down -v` | Remove containers, network, and Compose-managed volumes. | **Deletes learning data** stored in the volume. |

To verify data persistence yourself:

1. Run the `INSERT` statements from section 6.
2. Exit `cqlsh`, run `docker compose down`, then `docker compose up -d`.
3. Wait for Cassandra to be ready, then reconnect `cqlsh`.
4. Re-run the `SELECT` on the table in keyspace `learning`. Both order rows still exist because data is preserved in the named volume.

If you want to **wipe all data to redo the exercise**, only once you are certain you no longer need the old data, run:

```powershell
docker compose down -v
```

This command is destructive to the Compose environment's volume; `up -d` cannot restore deleted rows without a backup.

**Note on configuration changes:** Cluster/DC values, Cassandra metadata, and written data may persist in the volume. Changing the DC/cluster name in Compose and restarting the container **does not mean** Cassandra will automatically migrate or reconfigure existing data as a fresh environment. For exercises where you want to change topology from scratch, create a separate environment/volume or intentionally reset the data.

## 9. Common Errors and How to Isolate Them

| Symptom | Common Cause | How to Check/Fix |
| --- | --- | --- |
| `docker version` reports unable to connect to Docker daemon | Docker Desktop/Engine not running or wrong context. | Open Docker Desktop; check `docker context ls`, re-run `docker version`. |
| `docker compose up -d` reports port 9042 already in use | Another Cassandra or service holds the host port. | Find the process/container holding the port; change mapping to `127.0.0.1:19042:9042` and Spring port to `19042` if needed. |
| Container status is `Up` but `cqlsh` cannot connect | Cassandra is still starting, initializing, or recovering data. | Check `docker compose logs --tail=100 cassandra`; retry CQL once server is ready. |
| Container stops on its own / exit code 137 | Likely OOM killed due to insufficient memory. | Inspect `docker compose ps -a`, logs, and Docker resources; balance machine RAM/heap. |
| `nodetool status` does not show node `UN` as expected | Node not ready yet or startup failure. | Check Cassandra logs and `nodetool` info; do not run workload until node is normal. |
| Driver reports `AllNodesFailedException` or connection failure | Wrong host/port, CQL not ready, Docker network, or driver config. | Verify `cqlsh` query inside container, then check host port and `contact-points`. |
| Driver reports local DC error or no suitable nodes | `local-datacenter` does not match actual DC. | Run `SELECT data_center FROM system.local;` and set `dc1` accurately if that is the returned value. |
| `Keyspace learning does not exist` or `unconfigured table` | Keyspace/table creation commands were not run, or app points to another instance. | Run `DESCRIBE KEYSPACE learning;` in `cqlsh`; check host/port/keyspace. |
| CQL query requires `ALLOW FILTERING` or is rejected | Query lacks partition key or mismatches clustering/index. | Design tables around queries, pass the full partition key, do not use broad filtering to mask schema flaws. |
| Unusually slow reads/writes on a learning machine | Insufficient CPU/RAM, slow host disk, JVM warmup, or large query/tombstones/partition. | Monitor Docker resources and query sizes; never use single-node laptop benchmarks as production SLOs. |
| Restart shows "lost data" | Volume was deleted, Compose project/volume changed, or connected to wrong fresh cluster. | Check existing volumes via `docker volume ls`, inspect Compose project and keyspace; avoid accidental `down -v`. |

### Ordered Diagnostic Checklist

```text
Is the Docker daemon running?
  |
  +-- No --> Start Docker Desktop/Engine
  |
  +-- Yes --> Is the container running?  (docker compose ps)
              |
              +-- No --> Check logs and Docker resources
              |
              +-- Yes --> Can cqlsh inside the container connect?
                          |
                          +-- No --> Wait for startup; check Cassandra logs
                          |
                          +-- Yes --> Is host port 9042/19042 reachable?
                                      |
                                      +-- No --> Check port mapping/firewall
                                      |
                                      +-- Yes --> Correct DC + keyspace + table?
                                                  |
                                                  +-- No --> Check Spring config and CQL
                                                  |
                                                  +-- Yes --> Check entity, query, paging, CL
```

This diagram provides a logical order of isolation. Do not immediately tweak CL, increase timeouts, or enable `ALLOW FILTERING` when encountering a connection error; those options address different problems and can mask the root cause.

## 10. Extending the Lab and Limitations to Remember

Once connected successfully, you can move from CQL commands to several Spring Data Cassandra exercises:

- **Entity mapping:** map `orders_by_customer_month` with a composite key and test serialization/deserialization of `UUID`, `Instant`, and `BigDecimal`.
- **Repository:** build an API fetching the latest orders by `customer_id` and `bucket_yyyymm`; observe why the full partition key must be provided.
- **`CassandraTemplate`:** construct queries with appropriate key conditions, inspect returned data, and compare mapped APIs with direct `CqlSession` calls.
- **Paging:** insert additional rows and use page size/paging state when fetching multiple pages; distinguish paging from CQL `LIMIT`.
- **Consistency:** observe `LOCAL_ONE` in an RF = 1 environment; note down hypotheses that cannot be verified without multiple replicas.
- **Performance:** test moderate data volumes, observe logs and query latency; avoid extrapolating single-node laptop conclusions to multi-node clusters.

To test replication, scenarios where `LOCAL_QUORUM` genuinely matters across multiple replicas, coordinator behavior during node failures, or network partitions, you need a multi-node lab with an appropriate RF and sufficient Docker resources. You will also need to study token/replica placement, repair, and consistency strategies. **Do not raise RF to 3 in a single-node cluster and treat it as three independent replicas.**

### Self-Check After Completion

1. Why does a Spring Boot app running on the host use `127.0.0.1`, whereas an app on the same Compose network uses the hostname `cassandra`?
2. Why is `docker compose ps` reporting a running container not enough to conclude Cassandra is ready to accept CQL?
3. How are `CASSANDRA_DC`, keyspace replication, and `spring.cassandra.local-datacenter` related?
4. What happens to data after `docker compose down` compared to `docker compose down -v`?
5. With `PRIMARY KEY ((customer_id, bucket_yyyymm), created_at, order_id)`, why is querying by `customer_id` **without `bucket_yyyymm`** not an exact partition query?
6. With RF = 1, why can't this lab be used to prove the application keeps working when one replica loses connectivity?

**Expected outcome:** You can spin up Cassandra locally, use `cqlsh` to create and read data, connect Spring Data Cassandra to `learning` with DC `dc1`, and clearly distinguish environment/connectivity knowledge from distributed behaviors that require multiple nodes to evaluate properly.
