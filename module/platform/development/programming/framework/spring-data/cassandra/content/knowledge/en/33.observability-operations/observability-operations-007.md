# Connection Recovery, Topology Changes, and Metadata Refresh in Spring Data Cassandra

In a **Spring Data Cassandra** application, `CassandraRepository`, `CassandraTemplate`, and CQL queries all pass through the **Cassandra Java Driver**. The driver is responsible for establishing connections, discovering cluster nodes, picking suitable coordinators, and maintaining metadata for routing. When Cassandra restarts a node, scales the cluster, or alters schema, the application must continue operating without recreating connections on every request.

This lesson belongs to the **Observability and Operations** chapter of the `SPRING_DATA_CASSANDRA` module. We will learn how to recognize disconnected states, understand driver recovery mechanisms, track topology changes, perform controlled node/schema metadata refreshes, and build incident runbooks. These principles are especially critical in Cassandra because **partition keys**, replication, local datacenter, consistency levels, and replica availability directly determine whether a request can be served.

> **Version scope:** The Java API descriptions illustrate Java Driver 4.x with corresponding Spring Boot 3.x / Spring Data Cassandra versions. Configuration keys, methods, and dependency modules may vary by version. Verify against the pinned APIs in your project before bringing examples to production. Cluster administrative commands require appropriate permissions and operational procedures.

## 1. One `CqlSession` Manages Multiple Connections and Multiple Nodes

A Spring Boot application typically uses **a single Spring-managed `CqlSession`** to serve its repositories and templates. `CqlSession` is the application-level object, while internally the driver maintains connections to nodes, topology discovery mechanisms, and request distribution policies.

~~~mermaid
flowchart TD
    HTTP["API / service"] --> REPO["Repository / CassandraTemplate"]
    REPO --> SESSION["Spring-managed CqlSession"]
    SESSION --> META["Topology + schema metadata"]
    SESSION --> LB["Load balancing + token-aware routing"]
    SESSION --> CONTROL["Control connection / topology events"]
    LB --> A["Node A / replica"]
    LB --> B["Node B / replica"]
    LB --> C["Node C / replica"]
    CONTROL --> META
    META --> LB
~~~

Distinguish the following concepts:

| Concept | Meaning | What must not be inferred |
| --- | --- | --- |
| **Contact points** | Initial endpoints for the driver to contact the cluster | Not the sole fixed list of nodes the driver will ever use |
| **Control connection** | Channel the driver uses to receive event notifications and inspect cluster metadata | Does not represent all connections serving CQL queries |
| **Data connections / pools** | Connections the driver uses to send CQL queries to nodes | One failed connection does not necessarily mean the whole session is broken |
| **Topology metadata** | Node, endpoint, datacenter, rack, state info known by the driver | Not an instantaneously accurate snapshot of the entire cluster |
| **Schema metadata** | Keyspaces, tables, columns, types, etc., when enabled | Does not replace migration procedures or schema agreement |
| **Node UP/DOWN per driver** | **This driver's** perspective on node usability | Not synonymous with the state of every replica on every machine |

The driver can select one node as the **coordinator** for a query, while Cassandra itself communicates with replicas according to tokens and consistency level. Therefore, **the node receiving CQL is not necessarily the only node holding the partition's data**.

## 2. When Connectivity Drops: How Does the Driver Recover?

A node may be restarted, rotate certificates, lose network routes, or refuse connections. The driver typically detects failures via connections, heartbeats, request timeouts, or status events; it then updates node state, attempts reconnections according to its reconnection policy, and chooses other nodes if requests can still be served.

~~~mermaid
stateDiagram-v2
    [*] --> Discovered: Node discovered
    Discovered --> Connecting: Establish connection
    Connecting --> Up: Connection and usability checks valid
    Connecting --> Down: Cannot connect
    Up --> Down: Connection error / node unavailable
    Down --> Reconnecting: Reconnect schedule
    Reconnecting --> Up: Reconnection succeeded
    Reconnecting --> Down: Still failing
    Up --> [*]: Node removed from topology
~~~

This diagram is conceptual: internal states and exact callback names vary across driver versions. **Automatic reconnection** does not guarantee an in-flight request will be re-executed successfully. A request may fail while a node is transitioning to DOWN, or because there are not enough replicas for the consistency level even though other nodes remain in the cluster.

For example: a keyspace has replication factor 3 in one datacenter, and a request uses `LOCAL_QUORUM`. With RF=3, quorum requires **2 eligible replicas**. If only one replica is available, the driver's ability to connect to another coordinator is still insufficient to execute the query at that consistency level.

### Distinguishing Reconnect from Retry

- **Reconnect:** the driver tries to restore a connection channel to a lost or failed node.
- **Retry:** a failed CQL request is re-attempted according to a retry policy, potentially on a different coordinator or the same node depending on the case.
- **Speculative execution:** issuing an additional execution attempt when slowness is detected, per configured policy and conditions.
- **Business-level recovery:** deciding whether to continue, compensate, or reject an operation after an error.

These four concepts serve independent purposes. Never try to fix a persistent DNS/TLS misconfiguration by increasing CQL retry counts. Nor should you assume a read/write timeout means Cassandra **definitely did not** execute a write command.

For write tasks with potential side effects, evaluate **idempotency** before allowing retries or speculative execution. For example, setting the same value by primary key is usually easier to make idempotent than a `COUNTER` increment or business logic with side effects outside Cassandra.

### Should You Recreate `CqlSession` After Every Error?

Usually **no**. The Java Driver is designed to keep long-lived sessions, reuse connection pools, track nodes, and reconnect. Opening a new `CqlSession` after each query or restarting the entire application whenever one node fails will:

1. Increase handshake, authentication, topology discovery, and statement preparation overhead.
2. Put CPU, socket, and memory pressure on both the application and Cassandra.
3. Discard the benefits of pooling and metadata tracking.
4. Potentially trigger restart loops when a dependency is only temporarily unavailable.

If no eligible nodes exist, requests can fail until connectivity or replicas recover. Add bounded retries/backoff at the **right layer**, paired with timeouts and circuit breakers where appropriate for the application; avoid stacking multiple unbounded retry layers on top of one another.

## 3. Why Does Connection Recovery Fail?

| Symptom | Priority layer to inspect | Example causes |
| --- | --- | --- |
| `UnknownHostException` | DNS and node addresses | Wrong contact point; new node advertises a hostname unresolvable from pods |
| Connection refused / connect timeout | TCP and routing | Node native transport disabled; wrong port; firewall/network policy |
| `SSLHandshakeException` | TLS | Expired certificate, untrusted CA, SAN mismatch with node address |
| Authentication failed | Cassandra login | Rotated secret not yet picked up by app; role lost `LOGIN` privilege |
| Unauthorized on query | Authorization | Role can log in but lacks privileges on table/keyspace |
| `AllNodesFailedException` | Multiple nodes | Aggregates per-node errors; read child causes rather than assuming the whole cluster is dead |
| Read/write timeout or unavailable | Replicas/consistency and load | Insufficient replicas, overloaded coordinator, hot partition, slow network |
| `InvalidQueryException` after schema change | Schema or CQL | Column/table altered; CQL statement, entity mapping, or migration is incompatible |

To pinpoint root causes, always record **timestamp**, **endpoint**, **datacenter**, **exception cause chain**, and **logical query/operation**. Never log passwords, tokens, TLS key material, sensitive CQL bind values, or personal data.

A sound diagnosis typically follows this order:

1. Are the application JVM and container still running?
2. Which Cassandra endpoints can the application resolve and reach?
3. Do TCP/TLS and authentication succeed?
4. Which nodes does the driver see, and which are DOWN?
5. Are enough replicas available for the partition's read/write consistency level?
6. Are topology/schema metadata and CQL queries still aligned?

## 4. Topology Changes: Adding, Removing, or Replacing Nodes

**Topology** describes the set of nodes, datacenters, racks, token/partition ownership, and endpoints the driver needs for routing. During operations, a cluster may undergo:

- **Scale out:** bootstrapping additional nodes to take over token ranges and store data.
- **Node replacement:** replacing a failed node with a new node via Cassandra procedures.
- **Decommission:** cleanly removing a node and streaming its ownership and data.
- **Rolling restart / upgrade:** nodes going down and back up sequentially, temporarily resetting connection pools.
- **Endpoint or DNS change:** e.g., IP changes, network migration, or updating a node's advertised hostname.

The Java Driver uses cluster information and topology/status notifications to update its node list. Alongside events, the driver may perform refreshes and rediscovery depending on configuration/version. **Event notifications can be delayed or lost** during disconnects; thus, having event handling does not guarantee every client's view updates instantaneously.

### Contact Points Do Not Equal Complete Topology

Example Spring Boot configuration:

~~~yaml
spring:
  cassandra:
    contact-points:
      - cassandra-seed-a.internal.example:9042
      - cassandra-seed-b.internal.example:9042
    local-datacenter: dc1
    keyspace-name: app_data
~~~

The two contact points only serve **session bootstrap**. Afterward, the driver discovers additional nodes through metadata. If a newly added node advertises an address unreachable from the application runtime, merely changing the contact points list may not resolve the error.

Points that must remain consistent:

- Native transport CQL endpoints advertised by nodes must be resolvable/reachable from clients.
- The datacenter name in `spring.cassandra.local-datacenter` must match the DC name recognized by Cassandra.
- DNS, network policies, firewalls, and security groups must permit connections to **all nodes the driver may use**, not just seeds.
- When Cassandra runs in Kubernetes or across private/public networks, resolve advertised addresses and cross-namespace routing; DNS working on a developer laptop does not prove DNS works inside an application container.
- When replacing nodes or changing addresses, verify cluster status and data/ownership streaming via Cassandra operational tools, not solely from one Java client's logs.

Configuring `broadcast_rpc_address` and related advertised CQL address settings depends on the Cassandra deployment model. Never change them arbitrarily just to get one client connected, as other clients or cluster topology may be affected.

### Relationship to Token-Aware Routing

Cassandra partitions data by **partition key**. A token/topology-aware load balancing policy can prefer coordinators close to eligible replicas, depending on the driver, configuration, and ability to fetch token metadata. When a cluster adds nodes or moves tokens, stale metadata can make coordinator selection suboptimal.

However, **metadata refresh does not alter the application's partition keys or cure hot partitions**. If a query omits the partition key or traffic piles onto one huge partition, the performance root cause still resides in query-driven table design. Routing optimization and access-pattern optimization must work together.

## 5. Distinguishing Node Metadata and Schema Metadata

In the Java Driver, "metadata" covers several kinds of information. Separating them clarifies which part needs refreshing.

| Type | What it contains | When worth inspecting? |
| --- | --- | --- |
| **Node/topology metadata** | Node UUIDs, endpoints, DC/rack, states, token info... | Scale out, node replacement, rolling restarts, disconnects |
| **Schema metadata** | Keyspaces, tables, columns, UDTs, indexes, and supported CQL constructs | DDL migrations, repositories reporting missing columns/tables |
| **Prepared statement metadata** | Bind variable types, result columns, and server-side prepared queries | Incompatible query changes, `UNPREPARED` after restarts |
| **Metrics/tracing** | Request duration, connection errors, retries, coordinators, server warnings... | Diagnostics and long-term operations |

The Java Driver may manage **topology metadata** and **schema metadata** via different mechanisms/options. If schema metadata is disabled to reduce overhead, not seeing a table in `session.getMetadata()` does not prove that table is absent in Cassandra. Conversely, having schema metadata on the client does not mean all nodes have reached **schema agreement**.

A DDL change can take time to propagate across nodes. During the transition window:

- Client A may already see the new table/column while Client B still has stale metadata.
- Old prepared queries or mappings may be incompatible with the new schema.
- A query via one coordinator may succeed while another coordinator errors until schema converges, depending on the change.

Therefore, **refreshing metadata does not substitute for ordered schema migrations, schema agreement checks, and backward-compatible application deployments**.

## 6. Inspecting Node Metadata from a Spring Boot Service

The following example reads the **snapshot currently known by the Java Driver**. It suits a controlled internal diagnostics endpoint or incident tooling; never expose cluster endpoint lists to external users.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.metadata.Node;
import java.util.Comparator;
import java.util.List;
import org.springframework.stereotype.Component;

@Component
public class CassandraTopologyInspector {

    private final CqlSession session;

    public CassandraTopologyInspector(CqlSession session) {
        this.session = session;
    }

    public List<NodeView> snapshot() {
        return session.getMetadata().getNodes().values().stream()
            .map(this::toView)
            .sorted(Comparator.comparing(NodeView::endpoint))
            .toList();
    }

    private NodeView toView(Node node) {
        return new NodeView(
            node.getEndPoint().toString(),
            node.getDatacenter(),
            node.getState().name());
    }

    public record NodeView(String endpoint, String datacenter,
                           String state) {
    }
}
~~~

Meaning of the snapshot:

- `getMetadata().getNodes()` returns the set of nodes **from the session's current perspective**.
- `node.getState()` reflects the driver's assessment of node usability, not the authoritative output of `nodetool status`.
- Metadata can change moments later; one snapshot does not guarantee stability when the next request runs.
- An `UP` node can still time out due to load, CQL errors, missing permissions, or insufficient replicas for the consistency level.
- If all nodes in the snapshot are UP yet the application still gets `UnavailableException`, inspect **replication**, live replicas for the partition, local datacenter, and consistency level.

Rate-limit snapshot/log generation and avoid using high-cardinality values as metric tags. UP/DOWN node counts per datacenter, connection states, error rates, and p95 latency are typically far more useful than dumping full topology to logs every second.

## 7. When to Refresh Topology and Schema Metadata?

Under normal operations, **let the driver receive events and synchronize metadata automatically**. Manual refresh operations should be controlled tools used after a topology/schema change or when there is evidence metadata has drifted.

Two actions serve distinct purposes:

- **Refresh node list/topology:** asks the driver to update its known node list; useful right after bootstrapping/replacing nodes or if topology events were suspected lost.
- **Refresh schema:** asks the driver to update keyspace/table/type metadata; useful after migrations when the application needs to confirm the schema is recognized.

With Java Driver 4.x, asynchronous refreshes can be invoked as follows:

~~~java
// Operational action; do not place on the per-request hot path.
// Verify the exact API for your pinned Java Driver version.
session.refreshNodeListAsync()
    .toCompletableFuture()
    .join();

session.refreshSchemaAsync()
    .toCompletableFuture()
    .join();
~~~

These methods can complete exceptionally; in real use, catch errors, apply timeouts via an appropriate operational mechanism, and observe post-refresh state. `join()` blocks the calling thread, so this snippet only illustrates manual administrative/diagnostic tasks—**never run it directly inside normal HTTP requests**.

Limitations:

1. Refreshing metadata **does not fix** broken DNS, network policies, TLS, credentials, or a wrong local datacenter.
2. Refreshing metadata **does not force** a DOWN node to UP if new connections still fail.
3. Refreshing schema **does not execute DDL**, grant CQL permissions, or fix entity mappings.
4. If previously prepared queries are incompatible with the new schema, handle prepared statement lifecycle and deployment ordering.
5. Refreshing too frequently across many instances adds unnecessary metadata load to the cluster; never run unbounded refresh loops.

If errors persist after refreshing, do not invoke it repeatedly. Investigate actual topology, connectivity, and schema agreement instead.

### Metadata Refresh vs. Application Restart

Restarting a service forces new sessions/connections and cluster rediscovery, yet incurs startup time, traffic disruption, and potentially cascading errors if all app replicas restart together. Restart only when reloading config/secrets that do not support hot reload or after a clear diagnosis.

For example, a newly rotated certificate not yet loaded into the application's SSL context may require recreating the session or rolling the service by design; merely refreshing schema will not reload the active truststore.

## 8. Schema Migration and Schema Agreement

An example schema change:

~~~sql
ALTER TABLE app_data.orders_by_customer
ADD fulfillment_status text;
~~~

After DDL runs, Cassandra nodes must converge on a consistent schema definition. Before the application runs queries referencing `fulfillment_status`, deployment workflows should:

1. Run DDL through controlled migrations/provisioning.
2. Verify no failed or network-partitioned nodes are delaying schema agreement.
3. Check schema agreement via supported tooling/driver APIs and confirm the expected structure.
4. Ensure both old and new application versions remain compatible during rollout.
5. Monitor `InvalidQueryException`, prepared statement mismatches, and mapping errors.
6. Finally, verify repository/template CQL queries against the real cluster.

If a migration modifies or drops columns, use an **expand → migrate → contract** strategy whenever possible:

~~~mermaid
flowchart LR
    A["Add compatible new structure"] --> B["Deploy compatible read/write code"]
    B --> C["Backfill/migrate data if needed"]
    C --> D["Verify all running app versions"]
    D --> E["Remove old structure once safe"]
~~~

A schema agreement check may report **disagreement** even if a query happens to succeed on one node. Conversely, achieving schema agreement does not guarantee application entity mapping or CQL is correct, because all nodes can agree on a schema that **differs from what code expects**.

Certain table/primary-key changes cannot be performed with a simple `ALTER TABLE`. Cassandra strictly binds partition keys and clustering keys; when access patterns change, you typically must create a new table, write/migrate data accordingly, and switch the application to the new queries. Refreshing metadata will not fix an unsuitable table design.

## 9. Health, Readiness, and Liveness During Cassandra Incidents

Spring Boot Actuator can provide a Cassandra health indicator when compatible dependencies/auto-configuration are present. However, **one successful health check at a moment in time does not prove every node, partition, and consistency level can be served**.

Distinguish three states:

- **Liveness:** whether the JVM process is still running and viable. A temporary Cassandra node DOWN should generally not fail liveness across all app instances and trigger a restart storm.
- **Readiness:** whether the instance should currently receive business traffic depending on Cassandra. If Cassandra access is mandatory, readiness should reflect ability to handle a representative operation.
- **Business/diagnostic health:** may verify a lightweight query using the app's role, read/write operations, or suitable consistency level; check cost must stay bounded.

Example configuration following Spring Boot 3.x conventions (confirm the indicator name exists in your project/version):

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include:
            - readinessState
            - cassandra
~~~

This example **explicitly includes the Cassandra health indicator in the readiness group**. Do not assume every Spring Boot version includes Cassandra in readiness by default. If the indicator is absent or the context overrides health contributors, reconfigure based on your actual application. Also weigh the impact during Cassandra outages: false readiness can pull traffic from all app replicas; when no alternative serving path exists, evaluate fallbacks/queues/brownouts rather than relying solely on restarts.

A query to `system.local` can prove basic CQL connectivity to one coordinator, yet **does not prove** permissions or access to business tables. If health checks touch real tables, prefer bounded queries by partition key and avoid reading large volumes of data. Never run `SELECT COUNT(*)` on large tables as a periodic health check.

## 10. Metrics, Logs, and Alerts to Monitor

Effective observability combines **application/driver** and **Cassandra cluster** views. A single metric rarely tells whether reconnects, topology, or schema caused an issue.

| Source | Metrics/signals | How to interpret |
| --- | --- | --- |
| Java Driver | Request success/error, timeouts, retries, in-flight requests | Distinguish request errors from node connection failures |
| Driver connections | Connection opens/closes, connection errors, node UP/DOWN per DC | Spot reconnect storms or isolated nodes |
| Driver latency | p50/p95/p99 latency by operation/statement class | Detect tail latency during topology shifts |
| Spring Boot | HTTP/gRPC error rate, latency, readiness, GC, thread/connection pool pressure | Understand API user experience impact |
| Cassandra cluster | Node states, native transport, dropped messages, tombstone warnings, compaction/CPU/disk | Separate storage/replica issues from client issues |
| Schema/migration | Migration version, DDL timestamps, schema agreement | Correlate query errors with rollouts |

**Metric names and ways to enable them vary by Java Driver, Micrometer, and Spring Boot version.** Do not assume all metrics above are enabled by default. If instrumenting with `node_id`, `endpoint`, or `query_name` tags, bound cardinality; never attach user UUIDs, partition keys, or full raw CQL with sensitive values as tags.

Useful alerts tied to service symptoms:

- Cassandra request failure rate spikes simultaneously with a group of nodes going DOWN.
- p95/p99 latency spikes after adding nodes, changing routing, or shifting token ownership.
- Consecutive reconnect failures occur within a datacenter.
- A schema migration is recorded and queries begin reporting missing tables/columns.
- Retries or speculative executions climb even before HTTP error rates rise.
- Health/readiness flaps due to dependency checks being overly sensitive to one node.

If logs only show `AllNodesFailedException`, expand **per-node errors** and the cause chain. This is a driver container exception; it does not distinguish DNS, TLS, authentication, or topology on its own.

### Sample Log Event for Investigation

~~~text
time=2026-11-25T08:12:10Z
service=order-api
environment=staging
operation=orders_by_customer.read
local_dc=dc1
cassandra_error=AllNodesFailedException
affected_nodes=2
request_id=trace-...
cause_family=CONNECTIVITY
~~~

The data above is purely illustrative. Never write raw bind values, passwords, or personal information to logs. For queries partitioned by customer key, prefer controlled correlation IDs over printing customer UUIDs in every log line.

## 11. Operational Procedure When a Node Goes Down and Returns

Suppose a 3-node Cassandra cluster sits in one datacenter and one node undergoes a rolling restart for maintenance. The Spring Data Cassandra application logs a few connection errors yet continues serving most requests.

**Step 1 — Confirm the incident and impact.** Check onset time, failing operations, local DC, consistency level, request errors/latency, and readiness percentages. Do not blame every timeout on the restarting node if the cluster also shows overload, disk, or compaction signs.

**Step 2 — Compare both perspectives.** From the app, capture the driver's node metadata snapshot. From Cassandra, run administrative tools:

~~~bash
nodetool status
nodetool describecluster
~~~

These commands require an environment with `nodetool`, proper permissions, and matching JMX/management configuration. `nodetool status` reports cluster state from the queried Cassandra node's view; it does not prove external applications can reach native transport CQL. Compare both sources to spot discrepancies.

**Step 3 — Check the endpoints the driver actually uses.** Verify DNS, routing, CQL port, TLS, and credentials from the **application runtime**. If the app runs in Kubernetes, never rely on ping/DNS tests from a laptop as final proof.

**Step 4 — Let the driver reconnect.** Observe whether the node transitions back to UP and error rates fall. If the node is still bootstrapping or not yet serving steady CQL traffic, do not force clients to repeatedly recreate sessions.

**Step 5 — Verify representative CQL.** Using the application's actual role, keyspace, local DC, and consistency level, test queries by partition key. Test both a repository query and a `CassandraTemplate` query if those paths use different mappings/queries.

**Step 6 — If topology looks stale, consider a controlled metadata refresh.** Perform this only after endpoints and cluster state are verified healthy. If the node stays DOWN after refreshing, return to checking connectivity rather than refreshing endlessly.

**Step 7 — Post-incident verification.** Review p95/p99 latency, retry rates, failover behavior, remaining replica counts, and schema logs during recovery. One instance reporting "connected" does not prove workload serving capacity has fully recovered.

## 12. Specific Runbooks for Each Change Type

### A. Adding a New Node

1. Prepare the new node via Cassandra's bootstrap procedure; verify datacenter/rack, token ownership, and data streaming.
2. Confirm the cluster recognizes the node and its state via Cassandra tooling.
3. From application pods, confirm the new node's CQL endpoint has valid DNS/routing/TLS.
4. Observe driver discovery, node metadata, connections, and latency post-bootstrap.
5. Re-measure latency, coordinator distribution, and error rates for partition-key queries.

If the driver still knows only the old node set, inspect topology notifications/control connection and metadata query capability before attempting a node list refresh. **Never add contact points as a substitute for proper cluster bootstrap steps.**

### B. Replacing a Failed Node or Changing IPs

1. Execute replace/decommission following Cassandra's exact procedure; avoid two nodes unintentionally claiming overlapping ownership.
2. Confirm DNS and node-advertised addresses match client expectations.
3. If using TLS, the new endpoint's certificate must include SANs matching the address used by the driver.
4. Watch the old node leave and the new node appear in metadata.
5. Monitor reconnects, failed requests, and replica sufficiency for consistency levels.

An **IP change** is not just updating a DNS record if the driver still receives old endpoints via gossip/topology metadata or holds stale connection pools.

### C. Rolling Restart / Rolling Upgrade

1. Verify health, replica state, and consistency-level headroom **before** taking a node down.
2. Restart sequentially; wait for the previous node to recover and cluster stability before moving to the next.
3. Monitor application connections/reconnects and request error rates.
4. Verify Cassandra/driver/protocol version compatibility, certificates, and authentication.
5. Re-verify schema, migration state, and business queries after each batch.

Never take multiple nodes down simultaneously just because the driver auto-reconnects. The driver cannot compensate for a cluster left with too few replicas to meet consistency levels.

### D. Schema Changes

1. Release compatible migrations with a realistic rollback/roll-forward plan.
2. Verify schema agreement and the updated keyspace/table structure.
3. Deploy compatible read/write code and watch for mapping errors.
4. Manually refresh schema metadata only if there is evidence clients lagged and automatic mechanisms did not resolve it.
5. Remove deprecated columns or behaviors only after all instances safely use the new schema.

## 13. Operational Design Mistakes to Avoid

| Practice | Risk | Replace with |
| --- | --- | --- |
| Opening a `CqlSession` per HTTP request | Excessive connections/handshakes, heavy load, loses pooling benefits | One Spring-managed, reused session |
| Restarting all pods because one Cassandra node is DOWN | Restart storm, reduced availability | Proper readiness/liveness; let driver reconnect and repair cluster |
| Infinite retries on auth/TLS errors | Cannot fix misconfig, floods logs/load | Fix credentials, CA/SAN, and rotate cleanly |
| Calling metadata refresh on every query | Unnecessary metadata load, masks root issues | Rely on driver; refresh only with clear cause |
| Treating contact points as a fixed node list | Ignores discovered nodes; breaks during scale/replace | Verify all advertised endpoints |
| Relying solely on `nodetool status` | Misses DNS/TLS failures from the client JVM | Cross-check cluster with driver snapshot and real queries |
| Treating schema refresh as a migration | App/schema may remain incompatible | Ordered migrations, schema agreement, compatible rollout |
| Raising consistency level while replicas are missing | Easily spikes unavailable/timeouts | Pick CL from data requirements and RF; restore replicas |
| Retrying non-idempotent writes | Duplicate writes or unintended side effects | Evaluate idempotency/semantics before retrying |
| Putting endpoints/user partition keys in metric tags | High cardinality, data leak risk | Bounded labels by DC, operation, and status |

## 14. Self-Check Exercises

**Question 1.** Spring Boot configures only two contact points, while the cluster has six nodes. Will the driver only send CQL to the initial two nodes?

**Suggested answer:** Not necessarily. Contact points handle bootstrap; the driver can discover remaining nodes via metadata and route to them. This requires accurate topology metadata and node endpoints reachable from the application.

**Question 2.** One Cassandra node restarts. The application's health check reports DOWN on one check, then returns to UP. Should you restart all Spring Boot pods to recreate sessions?

**Suggested answer:** Usually no. The driver maintains the session and automatically restores connections. Assess readiness impact and request failures, verify reconnection behavior, and restart only for a specific configuration/lifecycle reason.

**Question 3.** A migration adding a new column has run, yet some queries report "unknown column". Will calling `refreshSchemaAsync()` definitely solve it?

**Suggested answer:** No. Verify the migration targeted the right keyspace/table, check schema agreement, node states, and query/entity mapping. Refreshing only updates client-side metadata; it does not execute DDL or fix missing schema in the cluster.

**Question 4.** The driver reports nodes UP, yet a `LOCAL_QUORUM` query still returns unavailable. Is that contradictory?

**Suggested answer:** No. A coordinator may be reachable while the partition lacks enough available replicas to meet the consistency level. Check RF, DC, replica states, token ownership, and local DC.

**Question 5.** You updated DNS for a contact point and restarted the app, yet some requests still try connecting to an unroutable private IP. What should you check?

**Suggested answer:** Check the endpoints advertised by each node in topology, not just contact point DNS. Compare the node metadata snapshot, `broadcast_rpc_address` or matching address config, DNS, and pod network policies.

**Question 6.** Why can increasing retries on write timeouts be dangerous?

**Suggested answer:** The client cannot be sure whether the prior write applied. Safe retries depend on idempotency, written data, consistency, and related side effects. Policies need bounded retries and understanding of operation semantics.

## 15. Pre- and Post-Change Topology/Schema Checklist

- [ ] Capture baseline latency, error rate, timeouts, retries, and node states from both client and cluster.
- [ ] Confirm exact keyspace, replication strategy/factor, local datacenter, and consistency levels.
- [ ] Verify every endpoint the driver may discover is reachable from the app runtime via DNS, TCP, TLS, and authentication.
- [ ] Maintain one stable Spring-managed `CqlSession`; never create sessions per request.
- [ ] Configure retries, reconnects, timeouts, and speculative execution according to operation semantics and load bounds.
- [ ] Configure readiness/liveness to separate transient dependency faults from process failures.
- [ ] Enforce migrations, schema agreement, and compatible rollout plans when modifying tables/CQL.
- [ ] Monitor metadata and manually refresh only when evidence requires it.
- [ ] Never use a single UP node or a single successful query to conclude all partitions/replicas have recovered.
- [ ] Test representative queries via `CassandraRepository` and/or `CassandraTemplate` using the application's role.
- [ ] Ensure logs/metrics correlate cleanly with bootstrap, decommission, replacement, restart, and DDL timestamps.
- [ ] Post-incident, document root cause, recovery actions, and useful alert refinements for next time.

**Key takeaway:** In Spring Data Cassandra, **connection recovery** is a joint responsibility of the Java Driver and infrastructure, **topology** determines which nodes can serve requests, and **metadata** is the client's view used for routing and schema understanding. Successful recovery requires verifying both sides: the cluster is genuinely stable, and the application executes representative CQL with its exact configuration, permissions, and consistency level.
