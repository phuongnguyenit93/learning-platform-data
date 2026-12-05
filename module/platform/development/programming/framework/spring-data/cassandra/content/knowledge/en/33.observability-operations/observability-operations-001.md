# Session State, Node Status, and Application Readiness in Spring Data Cassandra

## 1. Why Can a "Running" Application Still Be Unable to Serve Traffic?

In **Spring Data Cassandra**, the application accesses Apache Cassandra through the Cassandra Java Driver's `CqlSession`. Repositories, `CassandraTemplate`, and explicit CQL statements all depend on the driver's ability to locate suitable nodes, open connections, and execute requests at the chosen consistency level.

When operating a service, the following three questions are **distinct**:

1. **Is the session still active?** Has the application created `CqlSession` successfully, and is the session still open?
2. **Which nodes does the driver see?** What does the session metadata report as `UP`, `DOWN`, or unknown; what is the current state of actual connections and coordinator selection?
3. **Is the application ready to receive traffic?** Are the essential operations capable of succeeding within acceptable latency given the current keyspace, tables, replication, and consistency?

For example, an application may have an open `CqlSession` and still see one node as `UP`. However, if a partition has a replication factor of 3 and a request requires `QUORUM`, a single available replica will not be enough to satisfy this consistency level. Similarly, the session and nodes may be healthy, yet a repository query on an unsupported column or a hot partition can still cause business operations to fail or slow down.

In the **Observability and Operations** chapter, observability signals must be separated across three layers to avoid equating "the process is alive" with "the service can execute queries".

```mermaid
flowchart TB
    P[Spring Boot Application] --> H[Actuator: liveness / readiness]
    P --> R[Repository / CassandraTemplate]
    R --> S[Shared CqlSession]
    S --> D[Java Driver: topology / pool / request]
    D --> N1[Cassandra node A]
    D --> N2[Cassandra node B]
    D --> N3[Cassandra node C]
    H -. observes serviceability .-> S
    H -. does not replace .-> Q[Query / consistency / latency checks]
    R --> Q
```

## 2. Distinguishing Session, Node, and Application State

| Scope | Signal | What does it tell you? | What does it fail to prove? |
| --- | --- | --- | --- |
| Application process | Process is running, HTTP server accepts connections | JVM and HTTP stack are functioning | Cassandra is reachable |
| `CqlSession` | Initialized, `close()` has not been called | The driver object is still within its usable lifecycle | Suitable nodes exist or queries will succeed |
| Node metadata | `NodeState.UP / DOWN / UNKNOWN` | The driver's current view of known nodes | All replicas of a partition are available |
| Connections and requests | Pool, in-flight requests, timeouts, coordinator selection errors | Ability to communicate with nodes at the time of the request | CQL is valid or data matches the schema |
| Business CQL | Representative read/write query succeeds | One real execution path works | All tables/partitions and all consistency levels are healthy |
| Readiness | Application declares it can receive traffic | Application-level routing decision | Performance always meets SLO under all loads |
| Liveness | Can the application still recover on its own? | Whether there is reason to keep running or restart | All dependent services are ready |

**Key principle:** do not use `!session.isClosed()` as the sole evidence for readiness; nor should you use a failed Cassandra test query to conclude that the JVM has lost liveness.

## 3. The `CqlSession` Lifecycle in Spring Data Cassandra

### 3.1. Creating a Shared Session

In a Spring Boot application configured with Spring Data Cassandra, the session is typically managed as a shared bean. Repositories and `CassandraTemplate` use the connection infrastructure configured by Spring rather than creating a new session per request.

Example connection configuration for a development environment (Spring Boot 3.x; set values according to your actual environment):

```yaml
spring:
  cassandra:
    contact-points:
      - cassandra-1.internal.example
      - cassandra-2.internal.example
    port: 9042
    local-datacenter: dc1
    keyspace-name: commerce
```

The hostnames in this example are illustrative. `contact-points` serve as bootstrap endpoints for the driver to discover the cluster; they are not a fixed list of every node that may be used throughout the lifecycle. `local-datacenter` must match the deployed datacenter and the driver's routing policy.

Do not manually create `CqlSession.builder().build()` on every repository call or HTTP request. The session manages topology, connection pools, prepared statements, and many background tasks; creating and closing it repeatedly increases overhead and makes monitoring difficult.

### 3.2. Distinguishing Lifecycle Phases

- **Not connected:** the application has not been able to create a session; this may be due to wrong contact points, authentication/TLS issues, an incorrect local datacenter, or an unreachable cluster.
- **Initialized:** `CqlSession` exists. The driver has completed the required bootstrap process, but this does not mean all nodes or replicas are available.
- **Serving:** the session is open, the driver can find coordinators, and eligible queries complete within required latency/consistency targets.
- **Degraded:** the session still exists, but some nodes, pools, or query paths are failing/slow; the driver may automatically refresh topology and reconnect.
- **Closing/Closed:** the application is shutting down or closing the session; it should not continue accepting new requests that require that session.

In operations, "the session exists" and "the session can execute queries successfully" are two different properties. After a temporary disconnect, the driver typically has reconnect/topology refresh mechanisms. Do not handle every timeout by manually calling `close()` and recreating the session: doing so can destroy connection pools and increase load while the cluster is unstable.

### 3.3. Closing the Session on Shutdown

Spring should manage the lifecycle of the `CqlSession` bean and close resources when the `ApplicationContext` shuts down. If configuring the session manually, ensure the bean has an appropriate destroy method or shutdown hook; avoid closing the session from one component while other repositories are still using it.

During a rolling update, the application should stop accepting new requests, allow in-flight requests to complete within a reasonable period, and then close resources. A readiness probe transitioning to a non-serving state before the process stops helps the load balancer stop sending new requests, though graceful shutdown and appropriate timeouts are still necessary.

## 4. Observing Nodes via Cassandra Java Driver Metadata

### 4.1. Reading Node States Seen by the Driver

With **Apache Cassandra Java Driver 4.x** (classes typically under `com.datastax.oss.driver.api.core`), you can inspect known nodes through the session metadata:

```java
@Component
public class CassandraTopologySnapshot {
    private final CqlSession session;

    public CassandraTopologySnapshot(CqlSession session) {
        this.session = session;
    }

    public Snapshot snapshot() {
        if (session.isClosed()) {
            return new Snapshot(false, 0, 0, 0, 0);
        }

        Collection<Node> nodes =
            session.getMetadata().getNodes().values();

        long up = nodes.stream()
            .filter(node -> node.getState() == NodeState.UP)
            .count();
        long down = nodes.stream()
            .filter(node -> node.getState() == NodeState.DOWN)
            .count();
        long unknown = nodes.size() - up - down;

        return new Snapshot(
            true, nodes.size(), up, down, unknown
        );
    }

    public record Snapshot(
        boolean sessionOpen,
        long knownNodes,
        long upNodes,
        long downNodes,
        long unknownNodes
    ) {}
}
```

Key imports include `CqlSession`, `Node`, and `NodeState` from driver 4, `java.util.Collection`, and `org.springframework.stereotype.Component`; the example uses Java 17+ for `record`. This snippet only takes a **metadata state snapshot**; it does not execute any CQL query and does not verify the consistency level of a partition.

Understand the states:

- **UP:** the driver currently considers the node available according to its tracking mechanism; it does not guarantee requests to all tables will succeed.
- **DOWN:** the driver determines the node is unavailable; this may stem from a lost connection, process failure, or driver observations.
- **UNKNOWN:** the driver does not yet have enough information or has not determined the state; it must not be assumed to be UP.

The `knownNodes` statistic depends on topology discovery, driver configuration, and when the snapshot is taken. This signal may change after nodes are added/removed or after a network incident. Do not use the UP node count as a direct quorum calculation: determining whether a request can meet consistency also requires knowing the keyspace, replication, datacenter, partition, and the number of responsive replicas.

### 4.2. Cross-Checking from the Cluster Side

Java Driver metadata reflects **one application's perspective**. For diagnosis, operators also need to compare it with information from Cassandra:

```text
nodetool status
nodetool info
```

`nodetool status` provides node states from the cluster's perspective, while `nodetool info` helps inspect local information of the queried node. These tools require appropriate access permissions and Cassandra configuration; do not invoke `nodetool` on every HTTP request or directly from an application health endpoint.

A notable case: `nodetool status` shows multiple nodes UP, yet an application pod only sees a subset due to DNS, firewall, TLS, local datacenter, or routing policies. In that case, the issue may lie along the application → cluster network path rather than the entire cluster being broken.

### 4.3. Avoid Over-Inferring from Node Count

Suppose a keyspace uses a replication factor of 3 and a write operation requires `QUORUM` consistency. With three replicas associated with the partition, a request needs two acknowledgment responses per Cassandra semantics. If only one replica can respond, the request can fail even though the session is open and the driver sees an `UP` node.

Conversely, in a multi-node cluster, one `DOWN` node does not necessarily cause all requests to fail: the driver can route to another coordinator and replication may still be sufficient to serve requests. Therefore, a "one node down" alert should be evaluated alongside replica distribution, consistency level, latency, and error rate, rather than automatically concluding the entire application is unavailable.

## 5. Readiness and Liveness in Spring Boot Actuator

Spring Boot Actuator provides health endpoints and, when availability probes are enabled, two common state groups:

- **Liveness:** is the application still in a state where it can continue running, or does it need to be restarted? A temporary Cassandra connection error **should not** by default fail liveness and trigger a restart loop.
- **Readiness:** is the application ready to receive new traffic? Essential dependencies must be considered, including Cassandra when primary execution paths cannot serve requests without it.

Spring Boot's liveness/readiness states reflect the application lifecycle; the Cassandra health contributor reflects data service reachability. These two signal sources need to be combined intentionally.

### 5.1. Enabling Health Probes

Configuration example for **Spring Boot 3.x** with `spring-boot-starter-actuator`:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: "readinessState,cassandra"
  endpoints:
    web:
      exposure:
        include: "health,info"
```

When the `cassandra` contributor is auto-configured by Spring Boot, the common endpoints are:

```text
GET /actuator/health/liveness
GET /actuator/health/readiness
```

By Actuator HTTP conventions, an `UP` health status returns a success response; `DOWN` and certain error states return an unsuccessful HTTP code, typically 503. Verify the exact status-to-HTTP mapping configuration if the system customizes it.

**Commonly overlooked point:** in many configurations, the default readiness group only reflects `readinessState`; dependencies like Cassandra are not automatically added to readiness. The line `include: "readinessState,cassandra"` represents an operational decision: Cassandra is a prerequisite for accepting new traffic. If the `cassandra` contributor is not registered due to differing versions/dependencies/configurations, inspect the actual health contributors before applying group configuration; do not assume the endpoint or contributor always has the same name across all projects.

Do not put `cassandra` into the liveness group just to "detect DB down": during a cluster-wide outage, restarting all pods will not fix Cassandra and can make the situation worse.

### 5.2. Readiness Depends on Application Type

Not every application should share the same readiness rules:

| Application | When Cassandra is unreachable | Readiness choice to consider |
| --- | --- | --- |
| Synchronous API with only Cassandra read/write operations | Primary endpoints cannot serve traffic | May report `DOWN` to stop receiving new requests |
| Multi-purpose API where some features do not use Cassandra | Some endpoints still work | Consider per-route checks, degraded design, or separate endpoints |
| Queue worker with retry mechanism | Can pause consumption without restarting | Separate readiness from message consumption state |
| Application using cache with a limited read mode | Can continue serving stale data within limits | Define a degraded mode contract; avoid over-reporting `UP` |

There is an important trade-off: if **all** pods return readiness `DOWN` because a shared dependency fails, the load balancer may have no available backends left and all traffic gets rejected. This may be appropriate if every request is guaranteed to fail; if the application still has independent features or reliable fallbacks, readiness should reflect that actual serving capability. The decision should be based on SLOs and business behavior, not solely on the state of a single node.

### 5.3. Limitations of a Cassandra Health Check

The health contributor may run a lightweight query to verify communication with Cassandra, depending on the implementation version. A successful connection check **does not guarantee**:

- The business keyspace/tables exist and the schema is correct.
- Queries by specific partition key, clustering key, and consistency level will succeed.
- A hot partition or required replica is not overloaded.
- The system meets latency and throughput SLOs.

If deeper business readiness is needed, design a **representative query with low cost, fixed key, and bounded timeout**. This query must match the workload's schema and consistency, must not perform full table scans, must not write new data on every health probe, and must not create a hotspot due to excessive probe frequency. Do not use `SELECT COUNT(*)` on large tables, `ALLOW FILTERING`, or check all nodes on every probe.

A very deep health check can become a source of load or trigger false alerts when Cassandra experiences transient noise. You can use fast readiness for routing decisions and separate, less frequent synthetic transactions/monitoring for end-to-end business checks.

## 6. When Is a Custom Health Indicator Needed?

If the application needs to expose node statistics at an appropriate level, you can create a health indicator that only summarizes session/metadata state. For example:

```java
@Component("cassandraNodes")
public class CassandraNodesHealthIndicator implements HealthIndicator {
    private final CassandraTopologySnapshot topology;

    public CassandraNodesHealthIndicator(
            CassandraTopologySnapshot topology) {
        this.topology = topology;
    }

    @Override
    public Health health() {
        CassandraTopologySnapshot.Snapshot state =
            topology.snapshot();

        if (!state.sessionOpen() || state.upNodes() == 0) {
            return Health.down()
                .withDetail("knownNodes", state.knownNodes())
                .withDetail("upNodes", state.upNodes())
                .build();
        }

        return Health.up()
            .withDetail("knownNodes", state.knownNodes())
            .withDetail("upNodes", state.upNodes())
            .build();
    }
}
```

In the example above, `Health`/`HealthIndicator` belong to `org.springframework.boot.actuate.health`; Spring registers the indicator under the name `cassandraNodes`. It can be exposed on the health endpoint for diagnostics if access policies permit.

**Do not treat this indicator as a complete readiness measurement.** The `upNodes() > 0` logic only checks that metadata has at least one node UP. It does not check consistency, keyspace auth/schema, or query completion ability. If including `cassandraNodes` in the readiness group, make a clear decision about its meaning and limitations; you can keep it as a diagnostic signal and use the `cassandra` contributor along with appropriate business checks to determine readiness.

Avoid exposing hosts, internal IPs, tokens, users, raw CQL, or product/customer data in `withDetail(...)`. Health details, metrics, and tracing should have restricted access, especially in production environments.

## 7. Configuring Probes for Kubernetes Deployment

Kubernetes can use Actuator endpoints as HTTP probes. Example configuration skeleton:

```yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  failureThreshold: 30

livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 5
  failureThreshold: 3
```

These are fields within a Pod container configuration, not a complete Kubernetes manifest. Ports, paths, timeouts, failure thresholds, and startup budgets must be tuned per service. If Actuator uses a separate management port, consider that a management port may still accept probes even when the main application port stops responding; configure probes on the port appropriate for what you want to verify.

Scenarios to distinguish:

- **Slow startup due to bootstrap/schema initialization:** `startupProbe` gives the application time to finish starting without triggering premature liveness restarts.
- **Temporary Cassandra disconnect:** readiness may drop, while liveness remains healthy; the driver and application get a chance to self-recover.
- **JVM deadlock or unresponsive application:** liveness can fail, allowing the orchestrator to restart the process.
- **Controlled shutdown:** the application stops accepting new traffic and finishes in-flight requests, avoiding cutting off ongoing write operations.

Do not configure liveness as a duplicate of readiness. A shared Cassandra outage could cause the entire pod group to restart simultaneously, increasing connection pressure when the cluster recovers.

## 8. Observability Signals to Monitor Beyond Health Endpoints

Health is a concise signal; to diagnose root causes, you also need **metrics, logs, and traces**. With Spring Data Cassandra, it is most useful to observe along the execution path: API → repository/`CassandraTemplate` → `CqlSession` → driver → Cassandra nodes.

| Observability group | Signals needed | Operational meaning |
| --- | --- | --- |
| HTTP/API | Request rate, error rate, p95/p99 latency | How clients are being affected |
| Cassandra business operations | Read/write latency by operation type, error rate, timeouts | Which execution paths are impacted |
| Session/driver | Session lifecycle, node UP/DOWN, in-flight requests, pool connections | Connectivity, routing, and client-side bottlenecks |
| Cassandra server | Read/write latency, dropped messages, pending compactions, CPU/disk/GC resources | Whether the cluster is slow or overloaded |
| Data/queries | Partition size, query patterns, paging, consistency, retries | Whether poor performance is due to data model or consistency level |
| Deployments | Schema changes, release versions, rolling restarts, node maintenance | Correlating symptoms with system changes |

### 8.1. Distinguishing Three Types of Latency

1. **HTTP latency:** time from when a request enters until the response is returned; may include validation, business logic, and serialization.
2. **Driver request latency:** time to process a CQL request on the client, including routing phases and waiting/communicating with the coordinator as measured by the driver; check the official definition of the specific metric in use.
3. **Cassandra server latency:** measurements from the node/cluster; not necessarily equal to HTTP or client request latency.

If HTTP p99 increases while driver request latency remains stable, inspect application logic and HTTP infrastructure. If both driver request latency and client timeouts increase, continue checking pools, network, coordinators, and server metrics. If only one query pattern is slow, check the partition key, partition size, paging, and data rather than just counting UP nodes.

### 8.2. Driver and Spring Boot Metrics

Cassandra Java Driver 4 can export session/node metrics via appropriate modules and backends, such as Micrometer. Ensure the right dependencies, driver version, and configuration are enabled for the desired metrics. Useful groups typically include:

- CQL request counts, latency distributions, and client-side timeout types.
- Open pool connections, in-flight or queued requests.
- Usable node counts as reported by the driver.
- Retries, throttling, and failure statuses by request type, if supported by the driver version's metrics.

Do not assume a specific metric name exists across every driver version or exporter: names, units, and `session`/`node` scopes depend on dependencies and configuration. Verify against the metrics endpoint and documentation of the **running version**.

If using Spring Boot Actuator with Micrometer and a Prometheus registry, you can enable metrics export in an authorized environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
```

This snippet is an **addition** to the Actuator configuration in section 5, not a requirement to expose the `prometheus` endpoint publicly to the Internet. Actually exporting Prometheus metrics requires the registry dependency and appropriate endpoint/collector security configuration.

### 8.3. Contextual Logs While Avoiding High Cardinality

A good diagnostic log entry should contain:

- Correlation/request ID and service instance/release version.
- Operation type, such as `ordersByCustomer.read` or `ordersByCustomer.write`.
- Keyspace/table and a controlled query-type label.
- Latency, outcome, exception name, and relevant root cause.

Do not use raw partition keys, `customerId`, individual order UUIDs, full CQL with real parameters, or detailed node addresses as **metric labels**: cardinality explosion can overload the observability system and leak data. When tracing a specific case is needed, put sanitized/masked data into tightly access-controlled logs; metrics should only use labels with a bounded number of values.

### 8.4. Tracing: Separating CQL Call Errors from Data Processing Errors

If the application uses distributed tracing, spans can show time spent in the API, service, repository, or driver. It is most helpful to compare:

- Was the query sent to Cassandra, or was it rejected immediately at the mapping/conversion layer?
- Is the request waiting for a connection/pool, has it reached the coordinator, or did it fail at a replica needed for consistency?
- Are retries increasing total latency and operation counts?

Tracing must be configured according to the instrumentation capabilities of the stack in use; do not assume every repository method automatically gets detailed spans. Keep sampling and CQL details safe to avoid generating excessive traces or leaking query parameters.

## 9. Reading Exceptions from an Operational Perspective

An HTTP 500 or health `DOWN` is only a symptom. Inspect the cause chain from Spring Data and the Cassandra Java Driver:

| Common symptom / exception | Possibilities to check | Priority action |
| --- | --- | --- |
| Cannot initialize `CqlSession` | Contact points, DNS, TLS, auth, local DC | Verify configuration and bootstrap connectivity |
| `AllNodesFailedException` | Could not complete request across nodes tried by driver | Check per-node errors, pools, and network |
| `UnavailableException` | Not enough replicas available for required consistency | Check RF, CL, DC, and status of relevant replicas |
| `ReadTimeoutException` / `WriteTimeoutException` | Insufficient responses received in time | Check latency, overload, network, hot partitions, CL |
| Invalid CQL query | Wrong column, invalid query by partition/clustering key | Check schema and CQL statement; do not restart session |
| Conversion/mapping error | Entity/codec/schema mismatch | Compare Java types, annotations, CQL types, and data |
| Session open but slow requests | Pool contention, slow coordinator, GC, heavy queries | Combine client metrics, server metrics, and traces |

Exception names and wrapping behavior can vary across Spring Data Cassandra and driver versions. At the API layer, Spring may translate driver errors into the `DataAccessException` hierarchy; therefore, always inspect the **root cause** and conditions of occurrence.

In particular, `UnavailableException` is not equivalent to "all nodes DOWN". The cluster may still have many nodes UP while lacking enough **required replicas** for a specific operation. Similarly, a timeout does not necessarily mean "no connectivity": the coordinator may have received the request but failed to respond in time, or a few replicas may be overloaded.

For write operations, a timeout **does not guarantee** that data was completely unwritten. Retries must be based on idempotency and business semantics to avoid creating duplicate side effects.

## 10. Incident Runbook: Readiness Drops While Liveness Remains UP

**Context:** An API reading orders by `customer_id` starts failing; `/actuator/health/liveness` remains `UP`, while readiness returns `DOWN` or the HTTP 5xx rate rises.

### Step 1 — Confirm Scope of Impact

Observe the error request rate, latency, and number of unready pods. Verify whether all endpoints are failing or only a subset of Cassandra queries. Correlate the error onset time with application deployments, schema changes, node maintenance, or network changes.

### Step 2 — Check Health Contributors and Session State

Check whether `readinessState`, `cassandra`, or a custom health indicator is DOWN. Verify whether `CqlSession` was created successfully, has been closed, or is still open. If the session is still open yet cannot query, move on to node metadata and driver errors; do not conclude the session works properly based solely on `isClosed() == false`.

### Step 3 — Cross-Check Nodes from Both Perspectives

Inspect the session metadata snapshot and driver metrics; compare with `nodetool status`/metrics from Cassandra. If one pod sees fewer nodes than other pods, check network policies, DNS, firewalls, TLS, or routes to the datacenter. If replicas are reduced cluster-wide, verify replication and the consistency level of the failing queries.

### Step 4 — Distinguish Connection Errors from Query Errors

- If `AllNodesFailedException` occurs across multiple pods, check coordinator reachability, pools, and node addresses.
- If `UnavailableException` occurs, check replicas satisfying CL; having other nodes UP is not sufficient to conclude health.
- If timeouts cluster around one table/partition, examine load distribution, partition size, filtering, paging, and server latency.
- If `InvalidQueryException` or conversion exceptions appear after a deploy, check migrations, entity annotations, and CQL types.

### Step 5 — Controlled Recovery

Depending on the cause, restore nodes/network or fix schema/queries/configuration; throttle load and bound retries while the cluster recovers. Do not increase timeouts, add `ALLOW FILTERING`, or restart all pods as a default remedy. Those actions can mask design flaws or overload the cluster further.

### Step 6 — Confirm Real Readiness

Once health recovers, verify representative queries by partition key and consistency used in production. Confirm that error rates and p95/p99 latency return within SLO thresholds, not just the UP node count. Ensure pods are ready to receive steady traffic and there is no retry storm after recovery.

## 11. Testing Readiness States

Health checks must be tested like an operational feature, not merely written and assumed the endpoint will always be right.

| Scenario | Suitable environment | Expectations to verify |
| --- | --- | --- |
| Startup while Cassandra is not yet ready | Testcontainers/integration | Readiness does not report serving before required dependencies are ready |
| Session exists, normal queries | Single-node Testcontainers | Configured health contributor reports UP; repository reads/writes succeed |
| Wrong keyspace, credentials, or TLS | Integration environment | Clear bootstrap/health failure; no false ready status |
| Node becomes unreachable after bootstrap | Integration/chaos test | Driver logs errors/reconnects; readiness and metrics reflect policy accurately |
| Only one replica available with CL QUORUM | Multi-node staging, suitable RF | Query capability degrades even while session remains open |
| Oversized partition, slow queries | Load testing | Latency and timeouts alert, even though node count is unchanged |
| Dependency temporarily DOWN | Integration/staging | Liveness is not coupled in a way that causes continuous pod restarts |
| Rolling shutdown | Staging/Kubernetes | Readiness drops before finishing request draining |

Single-node Testcontainers catches CQL, mapping, bootstrap, and some disconnect scenarios. It does not represent replica conditions, multi-datacenter setups, or quorums of a production cluster. Realistic consistency and failure-mode tests require a multi-node environment with appropriate topology and replication.

### 11.1. Analysis Exercise

Suppose a service shows the following metrics:

| Observation | Value |
| --- | --- |
| `CqlSession.isClosed()` | `false` |
| Driver metadata | 1 node UP, 2 nodes DOWN |
| Orders table | RF = 3, writes require `QUORUM` |
| Liveness | UP |
| Readiness | DOWN |
| Error logs | Multiple `UnavailableException` |

**Question:** should you restart the application and change the health indicator to `UP` because the session is still open?

**Analysis:** No. With three replicas and `QUORUM` consistency, at least two replicas are needed to meet the requirement; one available replica is typically insufficient for a write operation. An unclosed session does not solve missing replicas. Prioritize restoring the affected replicas/network paths and checking the keyspace, topology, consistency, and request path. Liveness UP is appropriate because the process is still functional and can recover when Cassandra returns; readiness DOWN is appropriate if the API cannot fulfill its core function. After recovery, measure write success rate and latency to confirm, rather than just flipping status manually.

If business requirements allow lowering consistency in a special situation, that is an architectural decision regarding consistency and data risk that must be explicitly evaluated; do not change CL arbitrarily just to make health turn green.

## 12. Pre-Production Operations Checklist

- [ ] Use a Spring-managed `CqlSession` container bean; do not create/close per request.
- [ ] Verify contact points, local datacenter, keyspace, TLS/auth, and driver configuration per environment.
- [ ] Distinguish session open, node UP, and ability to execute queries at the required consistency level.
- [ ] Configure health probes for liveness/readiness; include Cassandra in readiness only when aligned with the service contract.
- [ ] Configure appropriate startup budget and graceful shutdown so a Cassandra outage does not cause a restart loop.
- [ ] Collect HTTP/API metrics, CQL latency/timeouts, pool and node metrics; collect Cassandra server metrics.
- [ ] Build dashboards/alerts based on error rate, p95/p99, and cluster signals, not solely total UP node count.
- [ ] Include correlation ID and operation type in logs/traces; do not expose sensitive data or use high-cardinality metric labels.
- [ ] Maintain a runbook to cross-check driver metadata, Cassandra server state, CL/RF, and actual queries.
- [ ] Test cluster failure and recovery scenarios, especially consistency behavior and bounded retries.
- [ ] Do not execute heavy queries, full table scans, or new writes inside every health probe.
- [ ] Verify that health details and metrics access are restricted in production.

**Key takeaway:** in Spring Data Cassandra, **an open session** is a lifecycle condition, **an UP node** is a local driver observation, and **application readiness** is a commitment to serve a specific workload. A strong observability setup combines all three layers with query success, consistency level, and actual latency; this enables operations teams to find the right root cause and restore service without adding load or compromising data correctness.
