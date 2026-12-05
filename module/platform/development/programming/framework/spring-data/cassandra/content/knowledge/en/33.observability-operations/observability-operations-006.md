# Application Behavior When a Node Leaves the Cluster or a Datacenter Is Lost in Spring Data Cassandra

An application using **Spring Data Cassandra** can continue reading and writing when an Apache Cassandra node stops, yet that does not hold automatically in every situation. The outcome depends on the **replication factor (RF)**, **consistency level (CL)**, the datacenter chosen by the driver, reachable replicas, and the type of operation being executed. When an entire datacenter is lost, the system must also address application routing, acceptable data loss, the state of in-flight commands, and recovery procedures.

This lesson belongs to the **Observability and Operations** chapter of the `SPRING_DATA_CASSANDRA` module. It connects entity mapping, repositories, `CassandraTemplate`, CQL queries, partition keys, paging, and consistency to node-loss scenarios, datacenter outages, monitoring, and Spring application incident handling.

## 1. Classify the Event Before Assessing Impact

Do not lump every topology change together as "Cassandra is down". The impact on the application differs significantly:

| Event | What is happening | What the application needs to observe |
| --- | --- | --- |
| **Sudden node stop** | A process/host becomes unavailable; replicas on that node temporarily stop responding | Driver detects the failed host, tries other nodes; whether queries still have enough replicas for CL |
| **Planned node departure** | Executes a decommission procedure, streaming token ranges and data before leaving | Streaming, topology changes, latency, serving capability during data movement |
| **Node replacement or restart** | A node returns, or a new node takes over a data range via procedure | Schema/topology convergence, data synchronization, and node eligibility for traffic |
| **Partial network disconnect between nodes** | A network partition may cause different sides to see the cluster differently | Timeouts/unavailable, consistency, writes with indeterminate outcomes |
| **Loss of an entire datacenter** | All nodes, network links, or infrastructure in that DC become unserviceable | Where the app still runs, whether remote DCs hold replicas, how the driver routes, and whether CL remains achievable |
| **Application loses connectivity to Cassandra** | Cluster may remain healthy while the app has broken DNS, TLS, credentials, or networking | Client-side connection errors; do not prematurely assume replicas are dead |

**A node still present in metadata yet temporarily unresponsive** differs from **a node that has properly left the ring with ownership reassigned**. In the second case, outcomes depend on data movement and post-change RF configuration. Never infer fault tolerance solely from the count of running containers.

### 1.1. Distinguishing Layers of "Aliveness"

A request succeeds only when a route and valid conditions hold simultaneously across multiple layers:

```mermaid
flowchart TD
    A[Client / API] --> B[Spring App still serving?]
    B --> C[Driver sees an available coordinator?]
    C --> D[Coordinator can reach replicas?]
    D --> E{Replicas respond enough for CL?}
    E -- Yes --> F[Read or write operation produces result]
    E -- No --> G[Unavailable / timeout / other error]
    F --> H[Service checks business state]
```

`nodetool status` showing a node as `UN` (Up/Normal) is a cluster signal, but **it does not replace** verifying actual requests from the app using the exact keyspace, partition key, and consistency level. A cluster with `UN` nodes can still return timeouts due to overload, GC, or network issues; conversely, the driver may lag slightly in updating metadata even after gossip detects a change.

## 2. RF and CL Determine Whether Serving Continues

### 2.1. One Datacenter, Three Replicas

Suppose a keyspace uses `NetworkTopologyStrategy` with only `dc1` and RF=3. The partition under test has three replicas A, B, and C. Quorum within the DC requires `floor(3/2) + 1 = 2` replicas.

| Situation | `ONE` | `LOCAL_QUORUM` | `ALL` |
| --- | --- | --- | --- |
| A, B, C all healthy | Can succeed | Can succeed | Can succeed |
| One replica fails, A/B remain | Can succeed | Can succeed because 2/3 remain | Insufficient (needs 3 responses) |
| Two replicas fail, A remains | Can succeed if replica A and path are viable | Insufficient (needs 2 responses) | Insufficient (needs 3 responses) |
| No reachable replicas | Unavailable | Unavailable | Unavailable |

"Can succeed" means **replica count requirements are met**, not an absolute guarantee of success: coordinators, timeouts, load, and cluster health can still cause requests to fail. A successful read/write with RF=1 is not evidence of replica fault tolerance, because quorum at RF=1 only requires one node.

Replica count **is not** total cluster node count. With RF=3 in a 20-node cluster, Cassandra chooses three replicas per token range according to placement strategy. Verify the actual replicas for the partition under test, especially when simulating single-node failure.

### 2.2. Two Datacenters, Three Replicas Each

Suppose `dc1` and `dc2` both have RF=3 configured:

```sql
CREATE KEYSPACE booking_service
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
};

CREATE TABLE booking_service.bookings_by_id (
    tenant_id uuid,
    booking_id uuid,
    status text,
    version bigint,
    last_command_id uuid,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, booking_id))
);
```

`dc1`/`dc2` are illustrative names; they must match the actual datacenter names advertised by the snitch and cluster metadata. You cannot meaningfully achieve RF=3 in `dc2` if that DC lacks enough eligible nodes. Two keyspaces with different RFs will tolerate faults differently even on the same cluster.

Suppose **all of `dc1` is lost**, while the three replicas in `dc2` remain operational:

| CL or protocol | Expected outcome | Explanation |
| --- | --- | --- |
| `LOCAL_ONE` from an app routed to `dc2` | Can read/write | Only needs one local replica in `dc2` |
| `LOCAL_QUORUM` from an app with local DC `dc2` | Can read/write | Needs two of three replicas in `dc2` |
| Cluster-wide `QUORUM` with total RF=6 | Lacks quorum with only 3/6 | Global quorum needs 4 replicas |
| `EACH_QUORUM` for writes across two DCs | Fails when `dc1` is completely lost | Needs quorum in every declared DC |
| `ALL` | Fails | Needs all involved replicas |

Common point of confusion: **`LOCAL_QUORUM` is evaluated relative to the coordinator/driver's local datacenter**; if the entire serving path remains pinned to the dead `dc1`, the application will not automatically switch over to `dc2` merely because the keyspace holds replicas there. Application and infrastructure must implement an explicit traffic-shifting strategy.

### 2.3. "Able to Serve Again" Differs from "Zero Data Loss"

With `LOCAL_QUORUM` writes in `dc1`, a success response can return before `dc2` replicas finish updating. If `dc1` fails suddenly afterward, `dc2` **may not yet have every write acknowledged in `dc1`**. Shifting the app to `dc2` and reading at `LOCAL_QUORUM` does not automatically guarantee a Recovery Point Objective (RPO) of 0.

Stronger cross-DC CL levels improve guarantees that writes replicate across DCs, at the cost of higher latency and lower availability during outages. For instance, `EACH_QUORUM` requires quorum in every DC for writes, making continued writes difficult when one DC is down; selecting a level must stem from business requirements. Never promise "zero data loss" based solely on high RF or a single successful failover test.

## 3. How Do the Java Driver and Spring Data Cassandra React?

### 3.1. Driver Tracks Topology, Picks Coordinators, and Manages Connections

Spring Data Cassandra uses the Cassandra Java Driver beneath repositories, `CassandraTemplate`, and CQL statements. The driver maintains node metadata, connection pools, load balancing, and configured retry policies. When a node stops responding, new requests can be routed through another coordinator deemed available. However:

- In-flight requests may time out or error; the client **cannot infer** a write was not applied solely from not receiving a response.
- Topology metadata, heartbeats, and driver health take time to update. There is a brief spike in errors/latency when a node freshly leaves the cluster.
- Load-balancing policies typically prefer nodes in the **local datacenter**; having replicas in a remote DC does not mean the driver will automatically fail over there.
- A coordinator may be healthy yet unable to reach enough replicas for the requested CL.
- Driver retry policies are bounded and unaware of full business invariants; the application must manage idempotency for critical commands.

A `repository.findById(key)` call might work in one DC while another service calling `CqlSession` with its own CL fails. During incident investigation, check the **actual configuration of each query path**, not just default session settings.

### 3.2. Configuring Local Datacenter and Multiple Contact Points

Example with Spring Boot supporting `spring.cassandra.*` properties (exact keys depend on Boot version):

```yaml
spring:
  cassandra:
    contact-points: cassandra-a.internal:9042,cassandra-b.internal:9042
    local-datacenter: dc1
    keyspace-name: booking_service
    request:
      timeout: 4s
```

This is an **illustrative** configuration, not a complete multi-DC failover setup. Contact points help the driver discover the cluster, yet listing multiple hosts does not guarantee remaining replicas satisfy CL. Some parameters, endpoint syntax, and `request.timeout` keys vary across Spring Boot/Java Driver versions; check version-specific documentation and observe runtime configuration when deploying.

If all of `dc1` is lost and the architecture permits serving from `dc2`, you typically need app instances in `dc2` or a plan to rebuild sessions/routers with the matching local DC, reachable contact points, and corresponding connection/trust policies. **Simply changing `dc1` to `dc2` in a config file without verifying topology, replication, application dependencies, and data is insufficient**.

### 3.3. Specifying Consistency Directly on Queries Requiring Verification

To avoid relying on hard-to-observe defaults, you can set CL explicitly with Java Driver 4:

```java
SimpleStatement read = SimpleStatement.builder(
        "SELECT status, version FROM booking_service.bookings_by_id " +
        "WHERE tenant_id = ? AND booking_id = ?")
    .addPositionalValues(tenantId, bookingId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

Row current = cqlSession.execute(read).one();
```

This snippet sets CL on the CQL statement. Repositories or `CassandraTemplate` must be configured according to your Spring Data Cassandra version, execution profiles, or project APIs if you want the same consistency level. Running direct CQL with `LOCAL_QUORUM` **does not prove** every repository method also uses `LOCAL_QUORUM`.

## 4. Behavior of Application Operations When a Node Fails

### 4.1. Reads by Primary Key

For `bookings_by_id`, a query supplying both `tenant_id` and `booking_id` routes directly to the target partition. When a replica leaves the cluster:

1. The driver picks an available coordinator via its load-balancing policy.
2. The coordinator locates replicas serving the partition and issues reads per CL.
3. If enough responses arrive in time, the service receives the data and proceeds with authorization/business checks.
4. If CL cannot be met or the request times out, the service receives an infrastructure error; **never turn a read error into "booking does not exist"**.

`404 Not Found` has a completely different meaning from `503 Service Unavailable`. Finding no row after a successful query and being unable to query successfully are two distinct situations that must be represented separately at the API layer.

### 4.2. Standard Writes and the Risk of Indeterminate Outcomes

Cassandra may write a mutation to several replicas before the client hits a timeout. A standard `UPDATE` acts as an upsert and carries no "exactly-once" business transaction semantics. If an API performs critical actions such as issuing tickets, confirming orders, or publishing events, immediately resending after a timeout can cause duplicate side effects in external systems.

Questions to answer upon receiving a write timeout:

- Did the request reach the coordinator, and which replicas might it have reached?
- Is the command identified by a `commandId`/idempotency key?
- Does replaying the same mutation alter TTL, timestamps, counters, or external side effects?
- Can you read the source-of-truth state to **reconcile** whether the command already applied?

Some `INSERT`/`UPDATE` statements with identical keys and values can be designed to be idempotent at the data layer, yet never assume the whole workflow is idempotent by default. For example, rewriting TTL may extend expiration, incrementing counters is unsafe to repeat, and sending notifications may fire twice.

### 4.3. Repositories, Templates, and Query-Driven Tables

Spring Data Cassandra mapping and repositories do not alter distributed storage semantics: `bookings_by_id` may be written successfully while `bookings_by_customer` has not yet been updated. Even if both tables share the same RF/CL, there is no general atomic transaction across different partitions.

When a node or DC fails between two mutations, list views and detail views can become inconsistent. Sensitive operations should verify state against the **source-of-truth table**; read/projection tables need retries, reconciliation, or idempotent event-driven synchronization.

### 4.4. Paging During Topology Changes

Paging state in the Java Driver or Spring Data only describes a cursor position to resume a query; it is **not an immutable consistent snapshot** across multiple requests. When the cluster shifts, data is written/deleted during pagination, or requests switch coordinators:

- One page may time out even though earlier pages already returned.
- Results across pages may shift if data is added/deleted/updated.
- Retrying all pages from the start without a clear continuation contract can return duplicate rows to the client.
- Keep paging state bound to matching queries/parameters and protect tokens from tampering or misuse; never invent SQL-style `OFFSET` to scan large partitions.

When testing, separate **paging over a fixed dataset** from **paging during failovers and concurrent mutations**; never treat reading all pages on a single node as proof of multi-node cluster consistency.

## 5. LWT and `@Version` During Node or DC Outages

### 5.1. LWT Is a Conditional Protocol, Not a Standard Write

For a `PENDING` booking, you must guarantee only one of `CONFIRM` or `CANCEL` wins. LWT uses `IF` syntax:

```sql
UPDATE booking_service.bookings_by_id
SET status = 'CONFIRMED',
    version = 8,
    last_command_id = ?
WHERE tenant_id = ? AND booking_id = ?
IF status = 'PENDING' AND version = 7;
```

Values `7` and `8` only illustrate one update step; real applications must read the current version and increment it in a controlled manner. LWT runs a consensus phase using **serial consistency** (`SERIAL` or `LOCAL_SERIAL`) alongside regular consistency. When participating replicas are missing or a timeout occurs mid-phase, the client may **not know for sure** whether the operation was applied.

Example explicitly setting both consistency levels with Java Driver 4:

```java
SimpleStatement confirm = SimpleStatement.builder(
        "UPDATE booking_service.bookings_by_id " +
        "SET status = ?, version = ?, last_command_id = ? " +
        "WHERE tenant_id = ? AND booking_id = ? " +
        "IF status = ? AND version = ?")
    .addPositionalValues("CONFIRMED", 8L, commandId,
                         tenantId, bookingId, "PENDING", 7L)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
    .build();

Row result = cqlSession.execute(confirm).one();
if (result == null) {
    throw new IllegalStateException("LWT returned no result row");
}
boolean applied = result.getBoolean("[applied]");
```

`[applied] = false` is a **checked condition outcome where the predicate did not hold**; you can re-read to explain the business conflict. Timeouts, unavailable errors, or connection failures **are not equivalent** to `[applied] = false`. Never fall back to an unconditional write just to bypass a failing LWT.

### 5.2. `@Version` Also Faces Infrastructure Limits

`@Version` on Spring Data Cassandra entities helps detect stale updates in read-modify-save optimistic locking flows; version mismatches can throw `OptimisticLockingFailureException`. However, when the driver times out or loses quorum, the service can receive an infrastructure exception instead of a deterministic version conflict. Furthermore, manual CQL statements do not participate in `@Version` checks unless you explicitly include the matching conditional predicates.

Classifying outcomes:

| Outcome | Safe interpretation | Business action |
| --- | --- | --- |
| `[applied] = true` or versioned save succeeds | Command succeeded per mutation contract | Return success; execute side effects via idempotent flow |
| `[applied] = false` or explicit optimistic-lock conflict | Condition/version no longer holds | Re-read and return conflict or idempotent result of the same command |
| Driver timeout while sending CAS/save | Execution state is **indeterminate** | Reconcile via `commandId` and source state; bounded retry if safe |
| Not enough replicas for CL | Operation cannot currently be served | Return availability error; evaluate recovery/failover path |

### 5.3. `LOCAL_SERIAL` in Multi-DC Applications

`LOCAL_SERIAL` scopes serial consistency locally to one datacenter. Do not run a successful LWT test in `dc1` and conclude concurrent state transitions are globally serialized across both DCs under all configurations. If business rules require a cross-DC invariant, design serial consistency, writer routing policies, failover, and split-brain prevention as **one unified protocol**. Never allow two independent writer pools to claim write authority over the same key after a network partition without arbitration.

## 6. Losing a Datacenter: Failover Is Both an App and Data Procedure

### 6.1. Why Replicas in a Second DC Are Not Enough

An operational failover requires multiple conditions simultaneously:

1. Necessary data has replicas in the surviving DC, with matching schema/keyspace and RF.
2. App instances exist or can launch in the surviving DC; API gateway/DNS/load balancer shifts traffic there.
3. The relocated app's driver sees healthy coordinators and uses the **correct local datacenter**.
4. Operation CL remains satisfiable within that DC, without accidentally keeping a level requiring replicas in the lost DC.
5. Other application dependencies (authentication, event brokers, caches, secret stores) also work.
6. Business workflows tolerate potentially lagged replicas or provide reconciliation for in-flight commands.

If `dc2` has data yet every Spring API instance in `dc1` is down, users still experience an outage. If the app fails over while the primary message broker remains in `dc1`, write endpoints may have to transition to a deferred/queued mode rather than reporting full completion.

### 6.2. Failover Workflow

```mermaid
flowchart TD
    A[Monitoring alerts on dc1 failure] --> B[Cross-check app, driver, and Cassandra]
    B --> C{Is dc1 truly unavailable?}
    C -- No --> D[Isolate node / network / app issue]
    C -- Yes --> E[Verify dc2: replicas, RF, schema, app, dependencies]
    E --> F{Does dc2 satisfy data rules and CL?}
    F -- No --> G[Degrade features / continue incident response]
    F -- Yes --> H[Shift traffic and driver routing to dc2]
    H --> I[Canary reads/writes with real keys and CL]
    I --> J[Monitor errors, latency, and command reconciliation]
    J --> K[Recover dc1 via separate runbook]
```

During failover, a critical decision is **whether to allow writes in the standby DC or operate read-only**. Read-only mode reduces risk when proof of latest state or reconciliation is insufficient. Read-write mode requires clearly defined RPO, idempotency policies, and resolution rules for indeterminate commands.

### 6.3. When the Old DC Comes Back Online

Do not immediately send all traffic back to the old DC simply because nodes show `UN`. Verify schema/topology convergence, repair backlogs, new writes accepted in the standby DC, LWT/command ledger states, and per-table consistency. Depending on outage type and duration, repair procedures or node replacements following your deployed Cassandra version's guidance may be required.

TTLs and deletes deserve special attention: if a replica was down too long and missed tombstones that have already been garbage-collected per config, deleted data risks resurrecting. Never arbitrarily lower `gc_grace_seconds` to "purge tombstones quickly" or bring an old node back into service without checking repair procedures and safety windows. **Readiness to recover** is not **completed data-consistency restoration**.

## 7. Error Classification and API Response Policy

The Java Driver and Spring Data layer can throw different exception types depending on version. Instead of catching `Exception` and returning a generic error, the service must classify failures according to behaviors it can stand behind:

| Error/signal group | Interpretation | Response and action |
| --- | --- | --- |
| No rows after successful `SELECT` | Data does not exist in a valid read | `404` or appropriate domain error |
| LWT returns `[applied] = false` | Write condition not met | `409 Conflict` or idempotent result if matching prior command |
| `OptimisticLockingFailureException` | Deterministic optimistic locking conflict | Classify stale version and current state; limit blind auto-retries |
| `UnavailableException` / insufficient replicas | Request cannot meet availability per CL | `503`, investigate RF/CL/topology; retry only with sound reason |
| `ReadTimeoutException` | Insufficient read responses before deadline | Bounded read retry allowed; never convert into `404` |
| `WriteTimeoutException` or driver write timeout | Uncertain how far mutation progressed | Reconcile before re-sending critical business operations |
| No reachable coordinator | App/driver cannot reach suitable cluster nodes | `503`, check network, driver, TLS, DC, and contact points |
| Mapping/CQL/schema error | Implementation or schema mismatch | Fix root cause; unconditional retries are futile |

Specific exception types may be translated by Spring into `DataAccessException` subclasses depending on API and framework version. Inspect the **root cause** and build a tested classifier for your stack. Never expose node addresses, internal keyspaces, or stack traces in client error responses.

### 7.1. Retries Need a Budget and Clear Conditions

Auto-retry only when it is both safe under **operation semantics** and avoids worsening cluster health. A policy needs a max attempt count, overall deadline, backoff with jitter, and retry metrics. During widespread outages, circuit breakers/load shedding prevent request queues from slamming Cassandra as it recovers.

- **Idempotent reads:** bounded retries after transient failures are acceptable, but still require a budget to avoid amplifying load.
- **Standard writes:** evaluate whether repeated writes are truly safe; never assume safety with TTLs, counters, or external side effects.
- **LWT returning false:** do not loop the same condition indefinitely; re-read and make a business decision.
- **LWT timeout:** outcome may be indeterminate; use `commandId`/ledger to verify whether applied before retrying.
- **Multi-table operations:** maintain a reconciliation plan for partially succeeded and missing tables.

Do not stack retries across the driver, Spring service, API gateway, and message consumer without calculating the **total effective multiplier**. Three layers each retrying three times can amplify load sharply while the cluster is weak, triggering a request storm right as nodes recover.

## 8. Layered Observability to Locate the True Root Cause

A dashboard showing only HTTP `500` counts cannot distinguish a single-replica failure, lost quorum, an exhausted application connection pool, or a hot-partition table. Collect and correlate signals across layers:

| Layer | Key signals | Operational questions |
| --- | --- | --- |
| **Spring application** | Request rate, error rate, p95/p99 latency, timeouts, retries, circuit breakers, `UNKNOWN`-outcome commands | Which APIs are failing for users; are duplicate commands or queues growing? |
| **Java Driver** | Node state, reconnects, pools, in-flight requests, per-CL errors, coordinators, and DCs | Where can the driver still route, and at what consistency levels are requests sent? |
| **Cassandra cluster** | `UN`/`DN` nodes, dropped messages, read/write latency, pending tasks, compaction, GC, repair, network/streaming | Is the issue replicas, topology, overload, compaction, or node departure? |
| **Data/business** | LWT conflicts, read-table update lag, state drift, unreconciled commands, expired data | Is the service upholding invariants and committed recovery targets? |

With Spring Boot, Micrometer/Actuator and tracing provide request, error, and latency metrics; Driver 4 also provides built-in metrics when appropriately enabled/configured. On Cassandra, collect via JMX/Prometheus exporter and verify with read-only status commands. Never assume all metrics are enabled by default in every version.

### 8.1. What Context Should Logs/Traces Carry?

Each significant failure event should include `requestId`, `commandId` (if any), business operation name, query type, regular CL, serial CL for LWTs, serving DC, error type, retry count, and elapsed time. `tenantId` or primary keys can be hashed/anonymized per security policy. Avoid logging full CQL containing sensitive info, credentials, or personal data.

Never use raw partition keys as high-cardinality metric labels: that can spawn millions of time series. Use bounded labels like `operation=confirm`, `cluster=prod`, `dc=dc2`, `error=write_timeout`, `consistency=LOCAL_QUORUM`; use controlled traces or logs to diagnose a specific key.

### 8.2. Actionable Alert Sets

Examples of essential alert groups (thresholds measured and calibrated on your actual system):

1. **Availability:** sustained rise in API `5xx` and timeouts coinciding with Cassandra node loss or driver failing to find coordinators.
2. **Consistency:** rising `UnavailableException` and read/write timeouts by CL and DC; inspect RF and node states before considering CL changes.
3. **LWT:** rising CAS conflict rate and latency; separate business contention from Paxos/replica errors.
4. **Recovery backlog:** rising commands with indeterminate outcomes, reconciliation backlogs, and retries/dead-letters.
5. **Data health:** compaction, tombstones, pending repairs, streaming, and dropped messages exceeding baseline.

Do not page on a brief few-second disconnect of one node if the cluster still meets SLOs; conversely, do not ignore a full-DC outage alert merely because a few stale reads still succeed. Combine **user impact** and **infrastructure signals** to judge severity.

## 9. Runbook When a Node Leaves the Cluster

### 9.1. Classify: Planned Decommission vs. Unexpected Down

**Planned departure:** confirm scale-down/replacement goals, remaining resources sufficient for RF/CL, data requiring streaming, rollback/recovery plans, and notifications to dependent systems. Monitor streaming, CPU, network, latency, and compaction throughout the operation. Afterward, verify membership, token ownership, application queries, and updated fault tolerance.

**Unexpected node loss:** check whether it is a lost host, network partition, OOM/GC pause, or just one app's connectivity fault. Record timestamp, node/DC, affected token ranges, replica states, and request impact. Never arbitrarily run decommission or remove a node from the ring before confirming it is not merely temporarily unreachable.

### 9.2. Incident Handling Steps

```text
1. Record impact: which APIs are failing, since when, error rate, and latency.
2. Verify node/cluster state: membership, datacenter, RF, CL.
3. Inspect driver: coordinators, reconnects, pools, routing, and timeouts.
4. Classify requests: reads, standard writes, LWTs; flag indeterminate outcomes.
5. Shed load if needed: rate limiting, queuing, curb excessive retries.
6. Recover/replace node following approved cluster procedures.
7. Verify schema, streaming/repair, and read/write ability on representative keys.
8. Reconcile business commands, update read tables, and check side effects.
9. Close the incident only after SLOs and data correctness are verified.
```

Common read-only commands where operational access permits are `nodetool status`, `nodetool describecluster`, `nodetool netstats`, and relevant metadata tables; cross-check outputs against metrics and live queries. Commands altering topology or running repair can consume heavy resources and require Cassandra-version-specific runbooks. Never run destructive actions in production just to "test an alert".

## 10. Runbook When an Entire Datacenter Is Lost

DR (disaster recovery) drills and real outages must clearly assign who decides **failover**, who certifies **data trustworthiness**, and who owns **failback**. Operational phases:

| Phase | Action | Criteria to proceed |
| --- | --- | --- |
| Detection | Verify true DC outage, network paths, apps, and non-Cassandra dependencies | Clear evidence; avoid switching mistakenly over a local DNS glitch |
| Standby DC evaluation | Check apps, Cassandra, RF/schema, CL, networking, freshest data, and RPO | Viable serving plan preserving business correctness |
| Traffic shift | Route APIs to surviving DC apps; configure matching local DC/contact points | Critical canary endpoints succeed |
| Write control | Decide read-only vs. read-write mode, idempotency, and command reconciliation | No uncontrolled competing writers in the other DC |
| Monitoring during failover | Track error rate, p95/p99, LWT, backlogs, and consistency errors | Interim SLOs meet acceptable bounds |
| Old DC recovery | Reconcile data and repair per runbook; verify app/driver and dependencies | Never restore traffic before verification |
| Failback and review | Shift traffic back cleanly, continue monitoring, measure actual RTO/RPO | No indeterminate commands beyond allowed budget |

**RTO (Recovery Time Objective)** is the acceptable time to restore service; **RPO (Recovery Point Objective)** is the acceptable level of data loss. Tests only report RTO/RPO measured under the exercised scenario; they cannot simply be deduced from replication factor.

When the old DC returns, take special care to avoid two sides simultaneously acting as primary writer for a business invariant. Align write authority, command state, and serial consistency before reopening data-mutating endpoints.

## 11. Reproducible Failure Testing

### 11.1. Two Different Test Environments

**A single Cassandra node** (such as Testcontainers) is well suited for testing entity mapping, repositories, `CassandraTemplate`, CQL statements, basic LWT, TTL, and exception mapping. However, RF=1 has no independent replicas; stopping one container **cannot** prove service survival when one replica fails at RF=3.

To verify node and DC fault tolerance, you need a true multi-node cluster environment:

- **One DC, RF=3:** at least three nodes to measure `ONE`, `LOCAL_QUORUM`, and `ALL` when one or two nodes go down.
- **Two DCs:** per-DC replication, app routing into both, and ability to simulate losing an entire DC.
- **Multi-coordinator LWT:** spin up two clients holding the same snapshot/version and verify each hits its intended coordinator; classify success/conflict, timeout, and retry outcomes.
- **Network partition:** distinct from stopping containers; simulate one-way or inter-DC disconnects if that is an assessed risk.

Do not spin up two independent single-node Cassandra containers and claim you tested a "two-node cluster". Verify cluster membership, `nodetool status`, datacenters, and replication strategy. Use readiness polling with deadlines rather than sleeping a fixed interval and assuming schema/topology converged.

### 11.2. Minimum Test Matrix

| Case | Fault and operation | Verification expectation | Scope of evidence |
| --- | --- | --- | --- |
| A | RF=3, one node down, `LOCAL_QUORUM` read/write | Can complete using two surviving replicas | Availability upon losing one replica in test DC |
| B | RF=3, one node down, `ALL` write | Fails to collect enough responses; error classified properly | Availability trade-off of `ALL` |
| C | RF=3, two nodes down, `ONE` and `LOCAL_QUORUM` read | `ONE` can answer; quorum insufficient | Behavior under actual surviving replica count |
| D | RF=3, two CAS requests with same version via different coordinators | One wins if both outcomes are deterministic | Invariant verified under tested contention |
| E | Inject timeout after sending CAS | Does not turn timeout into conflict; `commandId` reconciles | Indeterminate outcome handling |
| F | Two DCs, RF=3 each, `dc1` lost; app shifts to `dc2` | Canary endpoints using local CL serve as planned | Serviceability of tested failover configuration |
| G | Two DCs, `dc1` lost; attempt global `QUORUM` over total RF=6 | Insufficient 4/6 replicas | Limit of global quorum when one DC is lost |
| H | Old DC recovers after writes in standby DC | Verify sync, repair, invariants, no duplicate side effects | Exercised recovery/failback procedure |

Each test case must record **topology, Cassandra/driver/Spring versions, regular CL, serial CL, partition key, coordinator, fault duration, error type, retries, final state, and scope limitations**. For infrastructure errors, never automatically mark a write timeout as "guaranteed write failure"; use `commandId` checks and reconciliation.

### 11.3. API Behavior Test Pattern

An example applicable to `POST /bookings/{id}/confirm`:

```text
GIVEN:
  booking is PENDING, version = 7
  commandId = C-123 unchanged across retries
  RF = 3 in dc1, request uses LOCAL_QUORUM + LOCAL_SERIAL

WHEN:
  one replica stops before the request

THEN:
  if enough replicas remain: LWT produces a deterministic result
  applied=true => booking CONFIRMED exactly once
  applied=false => domain conflict/idempotency result
  timeout => API/worker routes command to reconciliation branch, does not assume rollback

AFTER RECOVERY:
  read source-of-truth state, version, and commandId
  verify read table and side effects were not duplicated
```

This scenario must still record the Cassandra version, actual routing, and test conditions. If tested against only one node, never retain a conclusion about "enough replicas when one node stops" because that condition never occurred in the test environment.

## 12. Common Misconceptions

| Misconception | More accurate reality |
| --- | --- |
| "Cassandra automatically fails over the whole application" | Cassandra and the driver are only part of it; apps, traffic routing, credentials, dependencies, and data policies must also shift |
| "RF=3 survives any two failed nodes" | Depends on which nodes hold the partition's replicas, CL, network paths, and load |
| "`QUORUM` always survives losing one DC" | With RF=3 per DC, global quorum of 6 replicas needs 4; one surviving DC only has 3 |
| "`LOCAL_QUORUM` guarantees RPO=0 between two DCs" | Local writes can succeed before the remote DC receives all data |
| "Node `UN` means all requests are healthy" | Requests can still time out from load, network, compaction, and dependencies |
| "Timeout means the write definitely failed" | The mutation may have applied; outcome requires reconciliation |
| "LWT false and timeout mean the same thing" | `false` is an unmet condition; timeout may leave outcome unknown |
| "Having `@Version` prevents overwrites in all CQL" | Direct CQL does not automatically invoke Spring's optimistic-lock protocol |
| "Changing the driver's local DC is enough" | Must ensure replicas, CL, apps, routing, and data in the standby DC |
| "Once a DC returns you can immediately open writes" | Must check convergence, pending commands, repair, and prevent competing writers |

## 13. Exercise: Designing Incident Response for a Booking Service

**Context:** A Spring Data Cassandra service uses `bookings_by_id` with composite partition key `(tenant_id, booking_id)`, `status`, `version`, and `last_command_id`. There are two DCs, RF=3 in each. The detail read endpoint uses `LOCAL_QUORUM`; the booking confirmation endpoint uses LWT with `LOCAL_QUORUM` and `LOCAL_SERIAL`. A customer list table is updated after the source table.

Design a response plan across three scenarios:

1. **One node fails in `dc1`:** predict which read/write paths remain available, which metrics rise, when to return `503`, and when to treat outcomes as state conflicts. Specify replicas and CL.
2. **Entire `dc1` is lost:** design API failover to `dc2`, decide read-only vs. continued writes; explain how to measure RTO/RPO and handle confirmation commands submitted right before the outage.
3. **`dc1` recovers:** check versions, command IDs, list-table data, repairs, and the traffic restoration flow so bookings are never issued twice.

In your report, separate **direct observations** (commands actually run, node counts, results, errors, logs) from **conditional inferences** (potential data loss, failover limits, SLO compliance). Never use one healthy node's status to prove the entire business workflow has recovered.

## 14. Operational Checklist

- Verify RF of the exact keyspace, DC, partition replica count, and CL for every read/write path.
- Distinguish node down, decommission, network partition, datacenter loss, and app-only connection errors.
- Observe Spring API, Java Driver, and Cassandra together; track metrics for retries, timeouts, LWTs, and indeterminate commands.
- Never treat read timeouts as `404`, write timeouts as guaranteed rollbacks, or LWT `false` as an infrastructure error.
- Ensure all writers participate in the version/LWT protocol and enforce idempotency for critical business side effects.
- Maintain plans for app traffic failover, local DC, contact points, consistency, and non-Cassandra dependencies.
- Define RTO/RPO from business requirements and verify them through multi-DC testing.
- Maintain runbooks for repair, command reconciliation, read-table sync, and TTL/tombstone handling when nodes/DCs return.
- Use single-node tests for mapping/CQL; use multi-node tests to validate quorum, replica loss, and datacenter recovery.
- Preserve reproducible evidence: versions, topology, CL, injected faults, before/after state, metrics, and conclusion boundaries.

**Conclusion:** When a node leaves the cluster or a datacenter goes down, a Spring Data Cassandra application's behavior emerges from **RF, CL, driver routing, query shape, business state, and operational procedures**. A well-engineered application knows when to keep serving, when to reject or degrade mode, and when write outcomes are indeterminate and require reconciliation. Layered observability and testing against realistic topologies form the foundation for recovering while preserving distributed data correctness.
