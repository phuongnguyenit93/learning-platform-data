# Unavailable, Read Timeout, Write Timeout, and Overloaded Errors in Spring Data Cassandra

When a Java application accesses Apache Cassandra through **Spring Data Cassandra** (repositories, `CassandraTemplate`, or `ReactiveCassandraTemplate`), a failed request can stem from replica availability, response deadlines, or cluster capacity. Four common scenarios are **`Unavailable`**, **`ReadTimeout`**, **`WriteTimeout`**, and **`Overloaded`**. They must be handled differently, especially when the application considers retrying a write operation.

This lesson focuses on how Cassandra defines these errors, how to identify them in Spring Data, how to make retry decisions, and how to diagnose them from a distributed data design perspective.

## 1. Foundational Mechanism: Coordinator, Replicas, and Consistency Level

For each partition key, Cassandra identifies the **replicas** storing that data. A node receiving a client request acts as the **coordinator**, forwarding the request to the appropriate replicas and collecting responses according to the **consistency level (CL)**. Spring Data calls down to the Java Driver; the driver sends CQL requests to the coordinator.

~~~mermaid
flowchart LR
    A["Repository / CassandraTemplate"] --> B["Java Driver"]
    B --> C["Coordinator"]
    C --> R1["Replica 1"]
    C --> R2["Replica 2"]
    C --> R3["Replica 3"]
    R1 --> C
    R2 --> C
    R3 --> C
    C --> B
~~~

For example, a keyspace with **replication factor (RF) = 3 in a single datacenter**:

| Consistency Level | Minimum Responding Replicas in Example | Practical Meaning |
| --- | ---: | --- |
| `LOCAL_ONE` | 1 | Accepts a response from one replica in the local datacenter. |
| `LOCAL_QUORUM` | 2 | Requires a majority of replicas in the local datacenter: `floor(3 / 2) + 1 = 2`. |
| `ALL` | 3 | Requires all replicas of the partition; availability drops easily when a node fails. |

These numbers apply only to the example of RF = 3 in **one** datacenter. In multi-datacenter clusters, `LOCAL_QUORUM` is computed against the local datacenter's RF; never use the total node count across the cluster as the required replica count.

There are two distinct questions:

- **Are enough replicas considered available by the coordinator?** If not, the request can fail immediately with `Unavailable`.
- **Do the replicas respond in time and with the required response type?** If enough replicas are considered available yet responses miss the deadline or lack required content, `ReadTimeout` or `WriteTimeout` can occur.

**CL is a read/write consistency requirement**, not a performance knob to automatically dial down on every error. Lowering from `LOCAL_QUORUM` to `LOCAL_ONE` can alter data guarantees for the business logic.

## 2. Quick Comparison of the Four Error Types

| Error | Core Condition | What the Application Knows for Sure | Initial Handling Direction |
| --- | --- | --- | --- |
| **`UnavailableException`** | The coordinator sees **fewer** live replicas than required by CL. | CL cannot be satisfied when the coordinator checks; request is rejected before proceeding. | Check nodes, RF, datacenter, CL; only do short-term retries when justified. |
| **`ReadTimeoutException`** | Read reached the coordinator, but insufficient valid responses arrived before the server timeout. | No complete read result is available to return; do not treat data as "non-existent". | Bounded retry for safe read queries; inspect latency, query, and replicas. |
| **`WriteTimeoutException`** | The coordinator did not receive enough write acknowledgments for CL before the server timeout. | **Write outcome is uncertain**: one or more replicas may have already succeeded. | Avoid blind retries; use operation keys/idempotency and reconcile results. |
| **`OverloadedException`** | Coordinator reports insufficient capacity to accept/process more requests. | Request rejected due to coordinator overload; also check if other nodes are overloaded. | Jittered backoff, concurrency limits, shed load, and fix bottlenecks. |

Java Driver 4.x class names reside in package `com.datastax.oss.driver.api.core.servererrors`. In Spring Data, the data access layer may **translate/wrap** the driver's exception into a Spring `DataAccessException`; when handling errors, inspect the entire cause chain rather than only the outermost exception class name.

### `UnavailableException`: Not Enough Replicas to Satisfy CL

Suppose RF = 3 and a `LOCAL_QUORUM` query requires two replicas. If the coordinator sees only **one** available replica, it cannot satisfy the request and returns `Unavailable`. Commonly inspected fields:

- `getRequired()`: number of replicas needed to satisfy CL.
- `getAlive()`: number of replicas the coordinator considers alive.
- `getConsistencyLevel()`: the request's CL.

Key point: `Unavailable` **does not mean every Cassandra node is dead**. Only the replica group owning that partition may be affected, one datacenter may have an outage, gossip may not have converged, or the coordinator may have a stale view of node state. Trying another coordinator sometimes helps, but repeatedly issuing the same query while replicas remain insufficient does not fix the root cause.

If the situation repeats, check `nodetool status`, replication strategy, nodes in the replica set, network/gossip issues, and the CL configured on the client. Do not change CL just "to make it pass" without explicitly accepting the consistency implications.

### `ReadTimeoutException`: Replicas May Be Alive, but Respond Slowly

The coordinator believed enough replicas were available to start the read. However, before the server's read timeout, it could not assemble sufficient required responses to return a result. For example, with RF = 3 and `LOCAL_QUORUM` needing two responses, only one valid response arrived in time.

Diagnostic fields:

- `getReceived()` and `getBlockFor()`: number of responses received vs. required.
- `wasDataPresent()`: whether a response containing **actual data** arrived or only other responses such as digests. Even when `received >= blockFor`, a timeout can still happen if a data response is missing.
- `getConsistencyLevel()`: the requested CL.

Common causes include oversized partitions, excessive tombstones, broad read queries, slow disk I/O, long compaction or GC pauses, overloaded nodes, and high network latency between replicas and coordinator.

A read error **is not equivalent to an empty result**. For instance, if looking up an order by `order_id` times out, you must not turn it into HTTP `404 Not Found` or cache that the order does not exist. When paging through results, retry only the page that failed; do not skip that page and advance with the next paging state.

### `WriteTimeoutException`: The Write May Have Already Happened

For a write, the coordinator forwards the mutation to replicas but fails to receive enough CL acknowledgments before timeout. For instance, `LOCAL_QUORUM` needs two acknowledgments, only one arrives, and the coordinator returns `WriteTimeout`. The second replica may have already written with a delayed acknowledgment, or may apply the write after the timeout was reported to the client.

Cassandra **does not roll back the entire mutation simply because the client received `WriteTimeout`**. Therefore:

~~~text
Client sends write -> replica A applies successfully -> client receives WriteTimeout
                                           \
                                            -> replica B may apply afterward
~~~

Be especially cautious with operations such as:

- Incrementing a `counter`, appending to a `list`, or updates based on current state.
- Writes with `TTL` or auto-generated timestamps, where re-execution can shift expiration time or win/lose ordering of values.
- `INSERT ... IF NOT EXISTS` / lightweight transactions (LWT): a retry may return `[applied] = false` even though the first attempt succeeded; reconcile using business identifiers.
- Calling external services after a write: an API retry can cause **duplicate side effects** outside Cassandra.

The Java Driver also provides `getWriteType()` to distinguish write types such as `SIMPLE`, `BATCH`, `BATCH_LOG`, `COUNTER`, and `CAS`. Interpretation and retry decisions should consider the write type, not just the exception name.

**Business example:** An order creation API uses a client-generated `orderId` and persists it with a unique `requestId`. If the write times out, the server returns an indeterminate status or triggers a reconciliation workflow by `requestId`. Retry requests must use **the same identifier** and be designed to prevent creating two orders. An immediate re-read may also return stale data depending on CL and replica state; treat reconciliation results as final only when business consistency conditions are met.

### `OverloadedException`: Coordinator Rejects Due to Overload

`Overloaded` is an error response from the **server/coordinator**. It differs from:

- `DriverTimeoutException`: the **client/driver-side** timeout expired; Cassandra did not necessarily return a server-side timeout error.
- `RequestThrottlingException` or `NodeUnavailableException`: the driver cannot or refuses to execute the request due to internal throttling limits or no available connections.
- `ReadFailureException`/`WriteFailureException`: server-side processing errors not belonging to timeouts.

An application that increases retry threads after `Overloaded` can worsen the overload. Combine **bounded concurrency**, limits on in-flight requests, exponential backoff with jitter, and early rejection when already overloaded. If many partitions pile onto the same replica, fixing **hot partitions** and load distribution is the root solution.

## 3. Classifying Errors in Spring Data Cassandra

The following example uses Spring Data Cassandra with Java Driver 4.x. Whether calling `CassandraRepository` or `CassandraTemplate`, code at the service boundary should inspect `DataAccessException` and trace the root cause. The driver's `AllNodesFailedException` can hold **multiple errors per coordinator** in `getAllErrors()`; walking only `getCause()` would miss those details.

~~~java
import com.datastax.oss.driver.api.core.AllNodesFailedException;
import com.datastax.oss.driver.api.core.servererrors.OverloadedException;
import com.datastax.oss.driver.api.core.servererrors.ReadTimeoutException;
import com.datastax.oss.driver.api.core.servererrors.UnavailableException;
import com.datastax.oss.driver.api.core.servererrors.WriteTimeoutException;

import java.util.ArrayDeque;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Queue;
import java.util.Set;

enum CassandraFailureKind {
    UNAVAILABLE, READ_TIMEOUT, WRITE_TIMEOUT, OVERLOADED, OTHER
}

final class CassandraFailureClassifier {
    private CassandraFailureClassifier() {}

    static CassandraFailureKind classify(Throwable root) {
        Queue<Throwable> pending = new ArrayDeque<>();
        Set<Throwable> visited =
            Collections.newSetFromMap(new IdentityHashMap<>());
        pending.add(root);

        while (!pending.isEmpty()) {
            Throwable error = pending.remove();
            if (!visited.add(error)) {
                continue;
            }
            if (error instanceof UnavailableException) {
                return CassandraFailureKind.UNAVAILABLE;
            }
            if (error instanceof ReadTimeoutException) {
                return CassandraFailureKind.READ_TIMEOUT;
            }
            if (error instanceof WriteTimeoutException) {
                return CassandraFailureKind.WRITE_TIMEOUT;
            }
            if (error instanceof OverloadedException) {
                return CassandraFailureKind.OVERLOADED;
            }

            if (error instanceof AllNodesFailedException allNodes) {
                allNodes.getAllErrors().values()
                    .forEach(errors -> errors.forEach(pending::add));
            }
            if (error.getCause() != null) {
                pending.add(error.getCause());
            }
            for (Throwable suppressed : error.getSuppressed()) {
                pending.add(suppressed);
            }
        }
        return CassandraFailureKind.OTHER;
    }
}
~~~

This classifier is **for observability and routing error handling**, not a retry policy by itself. If `AllNodesFailedException` contains multiple distinct causes, the snippet returns the first matching failure kind it encounters; in production systems, record **the set of causes per coordinator** so details are not lost.

Example entity mapping and read using `CassandraTemplate`:

~~~java
import java.util.Optional;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.stereotype.Service;

@Table("orders_by_id")
class OrderById {
    @PrimaryKey("order_id")
    UUID orderId;
    String state;
}

@Service
public class OrderReadService {
    private static final Logger log =
        LoggerFactory.getLogger(OrderReadService.class);
    private final CassandraTemplate template;

    public OrderReadService(CassandraTemplate template) {
        this.template = template;
    }

    public Optional<OrderById> find(UUID orderId) {
        try {
            return Optional.ofNullable(
                template.selectOneById(orderId, OrderById.class));
        } catch (DataAccessException ex) {
            CassandraFailureKind kind =
                CassandraFailureClassifier.classify(ex);
            log.warn("Cassandra read failed: type={}, table=orders_by_id",
                kind, ex);
            throw ex; // Let the API layer apply a unified error policy.
        }
    }
}
~~~

Assume the application connects to the keyspace containing `orders_by_id`, with `order_id` as the partition key. Fetching by primary key aligns with query-driven table design; do not use `ALLOW FILTERING` or a full table scan to find a single record.

**Note:** In some execution paths, the driver may throw exceptions directly or wrap multiple layers; the example above catches `DataAccessException` at the Spring Data boundary. If using `CqlSession` directly, handle the corresponding driver exceptions. With reactive streams, errors typically surface as `onError` signals when a subscriber actually subscribes; classify inside `onErrorMap`/`doOnError` and avoid retrying the entire pipeline unconditionally.

## 4. Deciding Retries Based on Operation Semantics

Not all transient errors are safe to re-execute. **Idempotent** means running the same operation multiple times has a business effect equivalent to running it once. For Cassandra, evaluate mutations, TTLs, timestamps, counters, and external side effects.

| Scenario | Can It Be Retried? | Conditions and Limits |
| --- | --- | --- |
| `Unavailable` on read | Yes, bounded. | Only while time remains in the deadline; trying another coordinator can help if node views differ. |
| `ReadTimeout` | Usually yes. | Reads have no side effects; bound attempts, use backoff, and monitor latency. |
| `WriteTimeout` with non-idempotent mutation | **Do not auto-retry.** | Handle indeterminate state; look up/reconcile by operation identifier. |
| `WriteTimeout` with idempotent-designed mutation | Conditionally. | Ensure keys, values, timestamps/TTLs, and side effects are stable; still bound retries. |
| `Overloaded` | Yes, after shedding pressure. | Backoff with jitter and concurrency limits; avoid cascading retry storms. |
| `ReadFailure`/`WriteFailure` or invalid CQL error | Do not treat as an ordinary timeout. | Find the specific cause; schema/syntax/permission errors must be fixed, not blindly retried. |

The Java Driver already has its own retry mechanism. Certain request types are retried by the driver only when the statement is marked **idempotent**; the driver also applies specific rules by error type and retry policy. If the application adds retries in the service or HTTP client, calculate **the total number of attempts across all layers**. For example, 3 HTTP attempts × 2 service attempts × 2 driver attempts can produce up to 12 attempts in the worst case.

Example marking only a **read** query as idempotent at the driver layer:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.time.Duration;
import java.util.UUID;

SimpleStatement readById = SimpleStatement.builder(
        "SELECT state FROM orders_by_id WHERE order_id = ?")
    .addPositionalValue(UUID.fromString("31b63cc4-d1d8-4762-81df-4db4c1571ceb"))
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setIdempotent(true)
    .setTimeout(Duration.ofSeconds(2))
    .build();
// This example is for direct CqlSession usage; entities/repositories remain managed by Spring Data.
~~~

Driver timeouts (`setTimeout` or `basic.request.timeout` config), coordinator timeouts (in `cassandra.yaml`), and HTTP deadlines are **separate layers**. Tuning them must reflect actual SLOs and latency. Simply raising timeouts usually just keeps more requests holding resources longer when the cluster is already overloaded.

When errors are detected, a practical API policy is:

1. For **reads** hitting `Unavailable`/`Overloaded`: return HTTP `503 Service Unavailable` once retry budget is exhausted; for timeouts, return `503` or `504` per API convention, along with `requestId` for tracing.
2. For **writes** hitting `WriteTimeout`: do not report write success; return an "indeterminate/reconciling" response per the API contract and provide an `operationId` or `idempotencyKey` so the client can poll/check status.
3. For business outcomes such as record not found after **a successful read**, return `404`. Never turn a Cassandra error into "not found".

Never catch every `DataAccessException` and return `200`, never swallow errors into `Optional.empty()`, and never return raw CQL or sensitive bind values in HTTP error bodies.

## 5. Diagnosing from Signals Instead of Raising Timeouts

When any of the four error categories spikes, gather **request**, **cluster**, and **data model** context simultaneously.

| Observation Source | Data to Inspect | Clue to Root Cause |
| --- | --- | --- |
| Client/Spring | Operation name, keyspace/table, CL, exception type, elapsed wait, retry count, trace/request ID. | Distinguishes one affected API from all APIs; spots retry amplification. |
| Driver | Coordinators tried, connection pool, queue/throttling, timeouts, `AllNodesFailedException.getAllErrors()` output. | Separates single-node errors from cluster-wide errors; distinguishes server vs. client timeouts. |
| Cassandra | `nodetool status`, `nodetool tpstats`, `nodetool tablestats`, `nodetool compactionstats`; latency, dropped messages, pending tasks, disk, CPU, GC. | Finds down replicas, backed-up queues, compactions, I/O or resource pressure. |
| Table/query design | Partition size, partition key distribution, tombstones, paging size, key-based queries, write patterns. | Detects hot partitions, oversized partitions, overly wide scans, and read amplification. |

Example **read-only observational** commands on a Cassandra node where the operator has permissions:

~~~bash
nodetool status
nodetool tpstats
nodetool tablestats
nodetool compactionstats
~~~

Do not look only at average CPU: just a small set of hot partitions/replicas can trigger timeouts while other nodes sit idle. For CQL queries, favor exact partition-key lookups, sensible pagination, avoiding oversized partitions, and proactively managing tombstones. In application logs, avoid writing raw partition keys, user info, or CQL containing sensitive data; use query names and controlled identifier hashes instead.

Suggested investigation workflow:

1. **Identify the error type:** `Unavailable`, server timeout, driver timeout, or `Overloaded`; check if wrapped by `AllNodesFailedException`.
2. **Identify the scope:** one table/partition key, one datacenter, one group of coordinators, or all traffic.
3. **Compare CL and RF:** for `Unavailable`, compare `alive/required`; for timeouts, compare `received/blockFor` and `dataPresent`/`writeType`.
4. **Inspect load and queries:** p95/p99 latency, queues, tombstones, compactions, GC, connections, and retry rates.
5. **Fix the root cause:** restore replicas/network, reduce concurrency, redesign hot partitions/queries, or rebalance load; then verify error rates drop.

## 6. Practice Scenario

**Context:** An order management system uses table `orders_by_id(order_id PRIMARY KEY, state, ...)`, with RF = 3 in a single datacenter. The API reads/writes at `LOCAL_QUORUM`.

| Simulated Event in Test Environment | Expected Error | Right Decision |
| --- | --- | --- |
| Two replicas holding a partition become unavailable simultaneously. | `Unavailable` (`alive=1`, `required=2`). | Report service temporarily unavailable; inspect replicas and connectivity, do not lower CL unilaterally. |
| Replicas are alive, but reading a tombstone-heavy partition is too slow. | `ReadTimeout`. | Do not return 404; measure latency and query, consider bounded read retries with a small budget. |
| One replica acknowledges a write, the second responds late. | `WriteTimeout` (`received=1`, `blockFor=2`). | Write state is indeterminate; use `operationId` to reconcile and avoid duplicate orders. |
| Traffic burst hits the same partition and coordinator rejects requests. | `Overloaded`. | Reduce concurrency, add backoff/jitter; fix partition key distribution if it is the bottleneck. |

In integration tests with fault injection, assert **observable outcomes**, not just exception names: does the client duplicate write effects, does a timeout turn into 404, do retries exceed deadlines, and after nodes recover does latency return to normal? Tests that take down nodes or generate heavy load must only be run in authorized, isolated environments.

## 7. Takeaways

- `Unavailable`: not enough **replicas considered alive** for the consistency level.
- `ReadTimeout`: read **did not receive enough useful responses in time**, so there is no result; never infer "not found".
- `WriteTimeout`: **not enough acknowledgments in time**, yet the mutation may have been applied; treat the outcome as indeterminate.
- `Overloaded`: coordinator reports **overload**; aggressive retries can worsen the incident.
- Spring Data can wrap errors in `DataAccessException`. Inspect the driver cause, CL, and per-coordinator details; design retries around **idempotency, deadlines, backoff, and bounded attempts**.

### References

- [Apache Cassandra — Native Protocol: error codes and diagnostic fields](https://cassandra.apache.org/doc/stable/cassandra/reference/native-protocol.html).
- [Apache Cassandra — Finding misbehaving nodes and timeout types](https://cassandra.apache.org/doc/latest/cassandra/troubleshooting/finding_nodes.html).
- [Java Driver 4.x — Retry policies](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/retries/).
- [Apache Cassandra Java Driver — Query idempotence](https://github.com/apache/cassandra-java-driver/blob/trunk/manual/core/idempotence/README.md).
- [Spring Data Cassandra — Reference Documentation](https://docs.spring.io/spring-data/cassandra/reference/).
