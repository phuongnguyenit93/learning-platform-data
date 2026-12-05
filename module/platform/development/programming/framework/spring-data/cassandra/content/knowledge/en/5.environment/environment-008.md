# Checking Node Readiness Before Application Startup

When a **Spring Data Cassandra** application starts up, having Cassandra's IP address and port does not mean the database is already able to serve queries. A node may have an open port yet still be bootstrapping, rejoining the cluster, syncing schemas, lacking permissions for the application, or lacking enough replicas to satisfy the required consistency level.

Within the **Environment** chapter, this guide shows how to confirm Cassandra readiness before allowing the application to accept traffic: from node status, CQL connectivity, keyspace and schema, to real read/write capability at the chosen consistency level. We connect these checks to **Spring Data Cassandra**, repositories, `CassandraTemplate`, the Cassandra Java Driver, Spring Boot Actuator, and Kubernetes.

> **Practical goal:** Only allow the application to accept requests once the Cassandra access paths required by the business are sufficiently ready, while distinguishing **node is running**, **cluster can serve queries**, and **application is allowed to receive traffic**.

## 1. "Node Readiness" Has Multiple Layers of Meaning

Cassandra is a distributed database. No single signal guarantees that all tables, partitions, replicas, and consistency levels are healthy.

| Check Layer | Question | Example Evidence | What Is Still Unproven |
| --- | --- | --- | --- |
| **Process** | Is Cassandra running? | Process/service is active | CQL is ready |
| **Network** | Can the app reach the native transport port? | TCP 9042 connects | TLS, auth, or queries succeed |
| **Cluster membership** | What is the node's state in the ring? | `nodetool status` reports `UN` | Every replica of application data is healthy |
| **CQL** | Can driver/cqlsh open a session and execute CQL? | `SELECT ... FROM system.local` succeeds | Business tables exist or app has permissions |
| **Schema & privileges** | Are keyspace, table, columns, and app account right? | Query `system_schema` and query the real table | Enough replicas for desired consistency level |
| **Business read/write path** | Do app queries meet CL, latency, and data requirements? | Probe query by partition key/CL succeeds | Every partition in the cluster is healthy |
| **Application readiness** | Has the app finished initializing and can it take requests? | Readiness health check returns success | It will stay healthy at all future times |

Check from the lowest layer up. If port 9042 is unreachable, there is no point measuring query latency. If the port is open yet the account lacks `SELECT` privilege, fix permissions before tuning connection pools.

### A `UN` Node Is Insufficient to Claim the Application Is Ready

When running `nodetool status`, `UN` normally indicates **Up/Normal** from the cluster's perspective: the node is alive and in normal ring state. However:

- CQL native transport might still be unreachable from the app container/pod due to networking, bind address, firewall, or TLS.
- The node could be overloaded, nearly out of disk, or backed up with pending tasks without yet being marked Down.
- Queries using `LOCAL_QUORUM` can still fail when too few local replicas are available for the target partition.
- Migrations/schema updates might be incomplete, or the app account lacks privileges.
- One healthy node does not prove all replicas, racks, or datacenters are healthy.

Therefore, **`nodetool status` is a topology observation step, not a complete readiness check**.

## 2. Understanding the Flow from Application to Replicas

A query through Spring Data Cassandra typically follows this chain:

```mermaid
flowchart LR
    A["Application Service"]
    B["Repository / CassandraTemplate"]
    C["Cassandra Java Driver"]
    D["Coordinator in local DC"]
    E["Partition replicas"]
    A --> B --> C --> D --> E
    C -.->|discovery, routing, retry| D
```

**Contact points** help the driver discover the cluster; they do not mean every query runs on a single contact point node. Once the session is ready, the driver picks a coordinator according to its routing policy, local datacenter, and node states. The coordinator contacts replicas based on partition key, replication strategy, and consistency level.

A successful TCP check to a contact point only proves network reachability to **that address**. A successful CQL query checks deeper, yet remains a point-in-time test on one specific access path.

Three types of readiness must be separated:

1. **Node readiness:** a specific node can participate and serve CQL.
2. **Cluster/query readiness:** for the chosen keyspace, partition, and CL, enough eligible replicas can respond.
3. **Application readiness:** the application meets business-contract conditions to receive traffic.

In deployments with multiple replicas and multiple app instances, **application readiness** is usually the right signal for a load balancer or Kubernetes to decide whether to route requests to an instance.

## 3. Gathering Information Before Running Checks

Before operating checks, confirm:

| Information | Why Needed |
| --- | --- |
| Configured Cassandra endpoints | Know contact points, DNS, and native transport port, typically 9042 |
| **Local datacenter name** | Driver needs the DC the app prefers; name must match Cassandra topology |
| Cassandra and driver versions | `nodetool` commands, `cqlsh` flags, and properties may differ |
| Application keyspace and table names | Inspect the exact schema repositories or `CassandraTemplate` actually query |
| Application account/role | Verify authentication, authorization, and CQL grants |
| TLS/certificates if enabled | Must complete handshake, verify certificate chain and hostname |
| RF/replication strategy | Know expected replica counts per DC |
| Request consistency level | Determines how many replicas must respond |
| Sample query with partition key | Test a real read path without scanning data |
| Business policy when Cassandra is slow or unreachable | Decide fail-fast, wait/retry, or pause accepting traffic |

**Run checks from the application's actual network environment.** A `cqlsh` command succeeding from an operator laptop does not guarantee an application pod shares the same routing, certificates, or permissions.

### Keep Connection Secrets Out of Examples and Logs

Secrets such as passwords, tokens, and private keys must come from a secret store or the environment's secret management system. Never write passwords directly into command lines, URLs, committed YAML files, or error logs. Examples below use illustrative internal hosts and contain no real credentials.

## 4. Step 1 — Verifying Nodes in the Cluster

On a machine authorized for cluster operations, run:

```bash
nodetool status
```

Abbreviated example output:

```text
Datacenter: dc_hcm
Status=Up/Down
|/ State=Normal/Leaving/Joining/Moving
--  Address          Load       Tokens  Owns  Host ID ...
UN  10.10.1.11       ...        16      ...   ...
UN  10.10.1.12       ...        16      ...   ...
DN  10.10.1.13       ...        16      ...   ...
```

This is illustrative output for reading the two status characters. `UN` is Up/Normal; `DN` is Down/Normal. In practice, token counts, addresses, and node counts vary by setup.

Watch for:

- **How many `UN` nodes are in the local DC?** This count is only an indicator; consider exact partition replicas when reasoning about CL.
- **Are any nodes `UJ`/`UL`/`UM`?** Joining/Leaving/Moving means topology is transitioning; inspect cluster change workflows before assuming stability.
- **Do DCs/racks match replication configuration?** Wrong DC names can lead to unexpected routing or replica placement.
- **Were there recent topology changes?** Adding nodes/DCs, changing RF, or decommissioning may require streaming and repairs per operational plans.

You can also inspect:

```bash
nodetool info
nodetool netstats
nodetool describecluster
```

- `info` shows details for a specific node.
- `netstats` helps inspect streaming/network activity in certain versions.
- `describecluster` provides cluster/topology/schema context as supported by the running version.

Not every metric is a strict binary pass/fail. If bootstrapping/streaming is underway, evaluate application availability requirements and expected consistency.

## 5. Step 2 — Checking TCP, DNS, TLS, and CQL Authentication

From the same network namespace/container or equivalent network path as the application, test DNS and reachability to native transport:

```bash
# Example using a tool available in Linux environments
nc -vz cassandra-hcm-1.example.internal 9042
```

A successful TCP connection does **not** prove CQL is ready. If TCP fails, check in order: hostname/DNS, routing, firewall/security group/network policy, port, service binding, and native transport.

Next, establish a CQL client connection with proper TLS and authentication configuration, for example:

```bash
# Example: enable TLS if required by cluster; supply secrets securely
cqlsh cassandra-hcm-1.example.internal 9042 --ssl -u app_reader
```

Depending on version/setup, `cqlsh` may need extra CA/TLS config in a dedicated config file. The `app_reader` account is only an illustrative name. Never skip TLS just to "make it connect" when the cluster mandates encrypted transport.

In a successful `cqlsh` session:

```sql
SELECT release_version, data_center, rack
FROM system.local;
```

This metadata query confirms a CQL session formed and the node is responding. It **does not fully verify privileges on business tables or quorum for application data queries**.

### Same Port 9042, Yet Connections Can Still Fail

| Symptom | Possibilities to Check |
| --- | --- |
| Cannot resolve hostname | DNS / service discovery |
| Connection refused | Cassandra not listening on port, wrong port, native transport config |
| Connection timeout | Firewall, network policy, routing, network partition |
| TLS handshake/certificate error | CA trust, certificate, hostname, TLS version |
| Authentication failed | Role, password/auth mechanism, driver config |
| Unauthorized on table | Keyspace/table privileges for the application account |
| Connects to one node, but driver finds no eligible hosts | `local-datacenter`, contact point, topology/discovery, host filtering |

**Prioritize diagnosing the right layer.** Increasing driver timeouts will not fix missing permissions or a non-existent DC name.

## 6. Step 3 — Checking Schema and Keyspace Expected by the Application

An environment with healthy Cassandra where application tables have not been created yet is still unready for repositories.

Inspect keyspace replication:

```sql
SELECT keyspace_name, replication
FROM system_schema.keyspaces
WHERE keyspace_name = 'orders_ks';
```

Check the list of tables in the keyspace:

```sql
SELECT keyspace_name, table_name
FROM system_schema.tables
WHERE keyspace_name = 'orders_ks';
```

Inspect key columns and table metadata with `DESCRIBE TABLE` in `cqlsh` if the account has sufficient privileges:

```text
DESCRIBE TABLE orders_ks.orders_by_id;
```

`DESCRIBE` is a `cqlsh` helper command; it is not a standard `SELECT` statement to send directly through the driver.

Cross-check against entity configuration:

- Does `@Table` match the exact table name?
- Do `@PrimaryKey`, `@PrimaryKeyClass`, or `@PrimaryKeyColumn` match the partition/clustering keys?
- Are column names and data types compatible with entity mapping?
- Do repositories and `CassandraTemplate` target the right keyspace?
- Does the application role have `SELECT`, `INSERT`/`UPDATE` privileges as needed?
- If a migration just ran, have all nodes reached schema agreement and has a business query succeeded?

Do not default to running DDL like `CREATE TABLE` or `ALTER KEYSPACE` on every pod startup. In production, schema changes should go through a separate migration/deployment pipeline and be verified before letting traffic reach the application.

### Schema Agreement Is Worth Checking After Migrations

Cassandra propagates schema changes across nodes using cluster mechanisms. Right after migrations or topology changes, nodes might not see the exact same schema version simultaneously. Drivers and admin tools have ways to track/wait for schema agreement; exact checks vary by version.

Good practice is to **wait for migrations to finish, verify the schema, and execute a real query**, instead of opening traffic the moment a DDL statement returns success.

## 7. Step 4 — Testing Queries by Keyspace, Partition Key, and Consistency Level

This step is closest to "the application can genuinely use Cassandra."

Suppose the application has a pre-deployed table:

```sql
CREATE TABLE orders_ks.orders_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
```

This DDL only describes the sample table to understand the query; do not run table creation during startup checks if the table already exists.

Select the same consistency level as the read path the application intends to use:

```text
CONSISTENCY LOCAL_QUORUM;
```

The line above is a **`cqlsh`** command, not a CQL statement to embed inside `@Query`. Then run a query supplying the full partition key:

```sql
SELECT tenant_id, order_id, status
FROM orders_ks.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

Returning **0 rows** can still count as success: we are testing session creation, schema, read privileges, routing, and request execution at the chosen CL. If you want to verify data integrity, maintain a dedicated probe dataset with clear expectations.

A query like `SELECT * FROM orders_by_id LIMIT 1` without a partition key may fail to test the application's critical read path. In Cassandra, **testing reachability of a specific partition is usually more valuable than an arbitrary metadata query**.

### RF and CL Determine How Many Replicas Must Respond

Suppose `orders_ks` uses `NetworkTopologyStrategy` with `dc_hcm: 3`:

- `LOCAL_ONE` typically needs one replica in the coordinator's DC.
- `LOCAL_QUORUM` needs at least `floor(3 / 2) + 1 = 2` replicas in that DC.
- `ALL` with a single DC at RF = 3 requires all three replicas to acknowledge.
- If another DC is added, `QUORUM` is calculated over the **total RF**, whereas `LOCAL_QUORUM` is calculated over the local DC's RF.

Hence, **one `UN` node does not mean `LOCAL_QUORUM` is ready**. Conversely, you do not have to require *every node in the cluster* to be `UN` if the application's queries and CL can still be served within your availability goals.

### One Probe Query Does Not Represent Every Partition

Cassandra picks replicas using the **partition key** token. A successful query to one partition does not prove every partition has enough replicas or lacks hotspots. Combine:

1. Topology and node states from operations.
2. Checks on representative read paths by keyspace/CL.
3. Live request metrics: timeouts, unavailable, latency, application errors.
4. Per-DC checks when the application operates across multiple regions.

If the system must verify **write** capability, never assume a read-only query has verified write permissions, disk capacity, or write acknowledgments. You can build a write/delete or TTL-write check on a **dedicated authorized probe table**, while strictly controlling frequency, load, idempotency, and cleanup. Never write or delete real business records just for health checks.

## 8. Configuring Spring Boot to Connect to the Right Local Datacenter

Example Spring Boot 3.x application using Spring Data Cassandra:

```yaml
spring:
  cassandra:
    contact-points:
      - cassandra-hcm-1.example.internal
      - cassandra-hcm-2.example.internal
    port: 9042
    local-datacenter: dc_hcm
    keyspace-name: orders_ks
    request:
      consistency: LOCAL_QUORUM
      timeout: 5s
```

This configuration is illustrative; verify property names and supported features against your **Spring Boot, Spring Data Cassandra, and Cassandra Java Driver versions**. Authentication/TLS configuration is managed separately via environment secrets.

Key points to verify:

- `contact-points` must contain names/IPs the application pod can actually reach. Prepare multiple valid endpoints per operational policy to aid cluster discovery.
- `local-datacenter` must match the **exact** DC name in Cassandra topology. This is a critical routing parameter for the Cassandra Java Driver.
- `keyspace-name` must exist and the application account must have appropriate permissions.
- `request.consistency` should align with RF, fault tolerance, and business consistency requirements.
- `timeout` should match SLOs—neither so short that it breaks when the cluster stabilizes after startup, nor so long that requests hang indefinitely.

**Contact points are where discovery starts, not a fixed list of all coordinators.** The driver can discover and route to other nodes based on metadata and routing policies. A config pointing only to unreachable addresses hampers initialization even when other nodes in the cluster are healthy.

### Avoid Equating Successful Connection with Business Readiness

Failures during Spring Data Cassandra initialization can stem from:

- Wrong contact points, port, or TLS.
- Driver unable to determine a matching local DC.
- Invalid credentials.
- Configured keyspace does not exist.
- Entity mapping or CQL mismatching the schema.
- Insufficient replicas to satisfy CL on actual queries.

A health check that merely opens a `CqlSession` can miss errors on business tables; therefore add schema and query checks suited to your deployment needs.

## 9. Checking Before Opening Traffic: Three Options

### Option A — Pre-Deploy Preflight

CI/CD or an ops runbook checks Cassandra from a network close to the deployment target before rollout:

1. Run `nodetool status` and evaluate key DCs/nodes.
2. Connect via CQL from the application network zone.
3. Verify schema and privileges.
4. Run a representative query at the required consistency level.
5. Record results before proceeding with rollout.

Pros: catches environment issues before fleet deployment. Limitation: system state can change right after preflight, so dynamic readiness is still necessary.

### Option B — Fail-Fast Using `ApplicationRunner`

If the product **mandates** verifying Cassandra before marking an instance ready, an `ApplicationRunner` can validate a known read query. The example below assumes `orders_by_id` above already exists and the two UUIDs simply identify a test partition, without requiring an actual row.

```java
import java.time.Duration;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    prefix = "app.cassandra",
    name = "startup-preflight-enabled",
    havingValue = "true")
public class CassandraStartupPreflight implements ApplicationRunner {

    private final CqlSession session;

    public CassandraStartupPreflight(CqlSession session) {
        this.session = session;
    }

    @Override
    public void run(ApplicationArguments args) {
        UUID tenantId = UUID.fromString(
            "11111111-1111-1111-1111-111111111111");
        UUID orderId = UUID.fromString(
            "22222222-2222-2222-2222-222222222222");

        SimpleStatement statement = SimpleStatement.newInstance(
                "SELECT tenant_id, order_id FROM orders_ks.orders_by_id " +
                "WHERE tenant_id = ? AND order_id = ?",
                tenantId, orderId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setTimeout(Duration.ofSeconds(5));

        // If this fails, the exception fails application startup.
        // 0 rows is valid: this check verifies query execution capability.
        session.execute(statement);
    }
}
```

Enable only when fail-fast is genuinely desired:

```yaml
app:
  cassandra:
    startup-preflight-enabled: true
```

In Spring Boot, `ApplicationRunner` executes during startup; Boot's readiness state normally transitions to accepting traffic only after runners finish. However, the runner still executes **after the application context is created** and cannot replace orchestrator readiness probes.

**Important limitations:**

- This is a **one-time startup check**; it does not detect Cassandra losing connectivity later.
- The query uses an illustrative UUID pair, testing only that partition's access path. Production should define appropriate probe data/policies without using sensitive data.
- If the session cannot be created initially, Spring may fail before the runner executes.
- Exceptions fail instance startup; if the whole cluster is recovering slowly, this can trigger repeated restarts. Account for platform deadlines/backoff and rollout policies to avoid crash loops.

If the goal is merely **holding off traffic while Cassandra is temporarily unready**, readiness probes usually behave much more gracefully than a strict fail-fast step.

### Option C — Continuous Readiness via Spring Boot Actuator

Spring Boot Actuator supports **health indicators** and health groups for readiness/liveness. When an application includes compatible Cassandra and Actuator dependencies, a health contributor named `cassandra` can perform basic connectivity checks.

Illustrative configuration example:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,cassandra
```

With appropriate configuration and versions, `/actuator/health/readiness` combines **application readiness state** with the Cassandra health contributor. Verify that the `cassandra` health contributor is actually registered in the application; if absent, inspect dependencies/auto-configuration or build an appropriate health contributor.

A basic Cassandra health endpoint still might not test the exact business table, CL, partition key, and realistic load. For services with stricter requirements, consider a **custom health indicator** running a lightweight query with bounded timeout and rate control.

**Do not put Cassandra into liveness just because readiness needs Cassandra.** Liveness answers whether the app itself is broken enough to warrant a restart; Cassandra being unreachable for a few minutes does not mean restarting every application instance will fix the database.

## 10. Kubernetes: Startup, Readiness, and Liveness Differ

A deployment using Spring Boot Actuator can declare probes like this:

```yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 5
  failureThreshold: 30

readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Timing thresholds are illustrative; tune them according to SLOs, actual startup duration, and load tolerance.

| Probe | What Does It Ask? | If It Fails |
| --- | --- | --- |
| **startupProbe** | Has the app passed initial startup? | Grants startup window; exceeding limit may trigger restart |
| **readinessProbe** | Should this instance accept requests right now? | Removes pod from ready endpoints; pod normally keeps running |
| **livenessProbe** | Is the process still operating normally? | May cause kubelet to restart the container |

When readiness includes Cassandra health, losing connectivity can make **every instance of the service unready simultaneously**. That fits services completely unable to serve any request without Cassandra. However, if the service also serves cached endpoints, static content, or degraded fallback modes, discuss readiness policy against actual capabilities to avoid pulling the whole deployment off the load balancer for one degradable dependency.

### What Does "Application Started" Mean in Kubernetes?

A container can be running yet **not ready**. That is normal behavior:

```mermaid
flowchart TD
    A["Container/process starts"] --> B["Spring context and driver initialize"]
    B --> C{"Readiness succeeds?"}
    C -->|Not yet| D["Keep pod out of ready endpoints"]
    D --> C
    C -->|Yes| E["Pod receives traffic"]
    E --> F{"Readiness degrades?"}
    F -->|Yes| D
    F -->|No| E
```

Therefore, the operational goal is usually not "prevent the JVM from starting while Cassandra is down"; rather, it is "do not route business traffic to an instance unable to serve yet." This avoids fragile strict startup ordering across distributed services.

## 11. Handling Transient Failures Without Making Things Worse

Cassandra can drop connectivity for a few seconds during node restarts, failovers, topology updates, or network blips. Applications need bounded recovery mechanisms.

### Principles for Driver and Startup

- Configure **multiple valid contact points** to support discovery, while recognizing the driver cannot connect if the entire network path fails to reach any node.
- Use **bounded timeouts** for session creation and requests; never hang startup indefinitely.
- Let the driver handle **reconnection** via its built-in mechanism; avoid creating a new `CqlSession` per query.
- When application-level retries are needed, use capped attempts, backoff, and jitter. Never retry endlessly on auth, permission, schema, or invalid CQL errors.
- Do not automatically retry every write: timeouts can occur after some replicas already succeeded. Evaluate **idempotency** and how to prevent duplicate data or invalid state transitions.
- Use readiness to reflect serving ability over time, avoiding turning every brief outage into a liveness restart storm.

### Heavy Checks Also Cause Unavailability

A readiness probe should never:

- Scan whole tables or read large partitions.
- Create tables, alter schemas, or trigger repairs.
- Continuously write real business records.
- Create and close a fresh session on every health request.
- Run too frequently with long timeouts, piling up concurrent queries.
- Expose internal topology details, passwords, or verbose CQL errors publicly.

Prefer a lightweight, stable query using the existing session, respecting security policies and reasonable frequency.

## 12. Quick Diagnosis by Symptom

| Symptom | First Check | How to Resolve |
| --- | --- | --- |
| `nodetool status` shows node `DN` | Node/process, network/gossip, resources, Cassandra logs | Recover node or resolve network outage per runbook |
| Node `UN`, yet app connection times out | Connectivity **from pod**, DNS, port 9042, network policy | Fix networking / contact points / native transport |
| `NoNodeAvailable` or driver finds no host | Discovery, local DC, reachable hosts, driver logs | Match local DC name and network routing |
| TLS handshake error | CA, certificates, hostname, TLS config between app/server | Align trust and security configuration |
| Authentication/authorization error | Role, secrets, keyspace/table grants | Grant minimal required privileges |
| `InvalidQuery`, missing table/column | Schema and migrations, default keyspace, entity mapping | Fix migration/mapping or query |
| `Unavailable` at `LOCAL_QUORUM` | Local DC RF, partition replicas, responding nodes | Restore enough replicas or review CL per business needs |
| `ReadTimeout`/`WriteTimeout` | Overloaded node, network, CL, latency, GC, disk | Analyze metrics, query profiles, and load limits |
| `cassandra` health UP, yet business endpoints fail | Real table schema, privileges, CL, partition-key queries | Add checks for business read/write paths |
| Startup crash-loops while Cassandra is still booting | Fail-fast runner, session init, retry policy, probe timeout | Adjust startup and readiness strategy |
| Slow or unstable queries after adding a DC | Replication strategy, RF, streaming, local DC, WAN | Complete expansion workflow and verify per DC |

Timeout and unavailable errors do not share the same cause: **unavailable** typically means insufficient replicas are available for CL when the coordinator evaluates the request; **timeout** occurs when replicas fail to respond fully within the deadline. Inspect exact exception details and live metrics.

### Scenario 1 — Node `UN` Yet `LOCAL_QUORUM` Fails

A cluster has RF = 3 in `dc_hcm`, and the app uses `LOCAL_QUORUM`. Two replicas for a partition are unavailable; the remaining node is still `UN`.

- `LOCAL_QUORUM` for RF = 3 needs two replicas to respond.
- One healthy node passing TCP checks is not enough to satisfy that query.
- Restore replicas/networking or follow an approved degraded-mode policy; do not blindly switch the whole system to `ONE` on errors.

### Scenario 2 — Actuator UP Yet Repository Hits `Unauthorized`

The health check only queries `system.local`, while the application role lacks read privileges on `orders_ks.orders_by_id`.

- Basic health proves a CQL session exists, not all privileges.
- Verify grants and run a real query using the **actual application role**.
- Add pre-deploy schema/permission checks, or a specialized health check if that table's availability is a readiness condition.

### Scenario 3 — Whole Service Loses Traffic During Rolling Restart

If readiness requires every Cassandra node to be `UN` or liveness also calls Cassandra, a brief blip can render pods unready or trigger mass restarts.

- Re-evaluate readiness criteria around **application serving capacity** rather than rigidly requiring every node to be 100% healthy.
- Reserve liveness strictly for failures that restarting the app can cure.
- Tune startup/readiness thresholds to observed recovery times and avoid overly aggressive probe intervals.

## 13. Checking by Environment: Development, Staging, and Production

| Environment | Check Goal | Appropriate Depth |
| --- | --- | --- |
| **Local development** | Developer can reach Cassandra and sample schema | Docker/service up, cqlsh, sample query |
| **CI / integration test** | App initializes and runs repositories against test keyspace | Wait for CQL service, init schema via test setup, run integration queries |
| **Staging** | Production-like config, valid CL and mappings | Multi-node/DC checks if applicable, app permissions, migrations, latency, representative load |
| **Production pre-deploy** | Cluster stable, schema/role/routing verified before rollout | Runbook, schema agreement, CQL with app role, dashboards and alerts |
| **Production runtime** | Instance can continue accepting requests | Clear readiness/liveness, continuous metrics and monitoring |

Each environment differs in topology, RF, and fault tolerance. A test passing on a single-node local Cassandra **does not verify** `LOCAL_QUORUM` behavior on a three-node production cluster or multi-DC routing.

## 14. Practice Exercises

### Exercise 1 — Distinguishing Readiness Signals

A node is `UN`, TCP 9042 connects, and `SELECT release_version FROM system.local` succeeds. However, `SELECT` on the orders table throws `Unauthorized`.

**Question:** Is the Cassandra node running? Is the application ready to serve order requests?

<details>
<summary>Suggested Answer</summary>

The node shows signs of being active and able to serve CQL metadata, yet **the application is not ready to serve the order read path** because table permissions are incorrect. Check the app role, grants, keyspace, and query the real table before opening traffic.

</details>

### Exercise 2 — Computing Quorum Conditions

A keyspace uses `NetworkTopologyStrategy` with `dc_hcm: 3`, `dc_hn: 3`. The app sets `local-datacenter: dc_hcm` and reads with `LOCAL_QUORUM`.

**Question:** When HCM only has one available replica for a partition while HN remains healthy, does the query satisfy CL?

<details>
<summary>Suggested Answer</summary>

No. `LOCAL_QUORUM` in HCM requires at least **two of the three local replicas** for the partition. Replicas in HN do not count toward HCM's local quorum. If the business must survive losing an entire DC, design client failover routing and consistency policies beforehand.

</details>

### Exercise 3 — Choosing the Right Probes

You have three proposals:

1. Liveness runs a Cassandra `SELECT` every two seconds; restart the pod whenever the DB fails.
2. Readiness uses the Cassandra health contributor, liveness only checks process state, and real queries have metrics.
3. Every readiness check calls `SELECT * FROM orders_ks.orders_by_id` without a partition key to "verify plenty of data."

**Question:** Which proposal is the best starting point, and what should be added?

<details>
<summary>Suggested Answer</summary>

**Proposal 2** is the best starting point. Verify that the health contributor works and readiness accurately reflects business requirements. For services needing specific table/CL checks, add a lightweight partition-key query executed under the application role. Avoid making liveness depend directly on Cassandra or running full-scan queries as health checks.

</details>

### Exercise 4 — Designing a Deploy Checklist

Scenario: a new app uses Spring Data Cassandra, queries order lists via repository with paging, and uses `LOCAL_QUORUM`. After deployment, some pods stay unready.

List the diagnostic order.

<details>
<summary>Suggested Answer</summary>

1. Check readiness/Actuator output and session/driver initialization error logs.
2. Verify pods can reach DNS/port/TLS for contact points.
3. Check `local-datacenter`, node/replica status in local DC, and RF.
4. Test `cqlsh` using the application role over an equivalent network path.
5. Verify keyspace, table, partition keys, and privileges.
6. Run a representative query at `LOCAL_QUORUM`; check timeouts/unavailable errors.
7. Check paging configuration and actual repository queries; avoid schema-incompatible filtering/sorting.
8. Adjust readiness or rollout based on findings; avoid blindly raising timeouts or lowering CL without business sign-off.

</details>

## 15. Pre-Traffic Checklist

- [ ] Verified exact address, DNS, native transport port, and network path from the app.
- [ ] Checked node/DC/rack status and understood the limits of `UN` status.
- [ ] TLS and authentication work with the application account.
- [ ] `spring.cassandra.local-datacenter` matches the real DC name; contact points are reachable.
- [ ] Keyspace, replication strategy, and RF align with topology.
- [ ] Tables/columns/keys verified post-migration with no pending schema changes.
- [ ] Entity mapping, repositories, and `CassandraTemplate` target the right keyspace/table/CQL.
- [ ] Tested a real partition-key query at the business-required CL.
- [ ] If writes are needed, a safe write-permission check exists; real records are never used as health probes.
- [ ] Paging strategy, timeouts, and load limits are in place for large queries.
- [ ] Startup preflight, readiness, and liveness have distinct roles.
- [ ] Readiness reflects true serving capacity without placing heavy load on Cassandra.
- [ ] Metrics, alerts, and runbooks cover connection failures, `Unavailable`, `ReadTimeout`, and `WriteTimeout`.
- [ ] Tested single-node failure, slow Cassandra startup, and post-startup disconnects within environment scope.

**Remember:** A Cassandra node can be **Up/Normal** while the application still cannot run its queries. Check progressively from networking and CQL to schema, permissions, partition keys, replication/consistency, and business queries. Finally, use readiness to control when an instance accepts traffic, while preserving graceful recovery when Cassandra temporarily degrades or restarts.
