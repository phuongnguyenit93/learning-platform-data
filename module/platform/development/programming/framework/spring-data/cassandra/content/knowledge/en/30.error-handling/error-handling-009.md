# Speculative Execution and the Risk of Duplicate Write Operations

In an application using **Spring Data Cassandra**, database operations typically flow through a `Repository`, `CassandraTemplate`, or the Apache Cassandra Java Driver's `CqlSession`. When a node responds slowly, the driver can send **the exact same CQL request** to another coordinator to obtain a result sooner. This mechanism is called *speculative execution*. It can improve latency for eligible queries, yet becomes dangerous if a request mutates data in ways that cannot be safely repeated.

This lesson belongs to the **Error Handling** chapter and focuses on **client/driver-side** speculative execution, how to recognize writes executed multiple times, and how to use it safely alongside query-driven table design, `Repository`, `CassandraTemplate`, and CQL on a distributed Cassandra system.

## 1. How Does Speculative Execution Work?

For a normal request, the driver chooses one Cassandra node as the **coordinator** and waits for a response. When speculative execution is enabled for an eligible request, the driver can start an additional execution via another coordinator if the first has not completed after a threshold delay. The driver accepts a qualifying success response according to its rules; previously sent requests may still be processing in the cluster.

Example with an illustrative `120 ms` delay threshold:

| Time | Event |
| --- | --- |
| `t = 0 ms` | Driver sends request `R` to coordinator A. |
| `t = 120 ms` | A has not responded; if allowed by policy and another eligible node exists, the driver sends **the same request R** to coordinator B. |
| `t = 150 ms` | B responds with success; the application can receive the result from B. |
| `t = 200 ms` | A may have already executed the operation before cancellation, or still complete late. Never treat the application receiving a single response as proof that only one execution occurred. |

```mermaid
sequenceDiagram
    participant App as Spring Application
    participant Driver as Cassandra Java Driver
    participant A as Coordinator A
    participant B as Coordinator B
    App->>Driver: Send request R
    Driver->>A: R (initial attempt)
    Note over Driver,A: A responds slowly
    Driver->>B: R (speculative attempt)
    B-->>Driver: Success result
    Driver-->>App: Single result for caller
    A-->>Driver: May complete late
```

**Key point:** speculative execution increases **how many times the same request is sent**, not how many times the Java method is called in the application. Both coordinators can proceed to write to their respective replicas even after the application already received a result.

Distinguish three concepts:

| Mechanism | When Does It Happen? | What to Watch Out For |
| --- | --- | --- |
| **Java Driver speculative execution** | A request has not finished fast enough; the driver proactively sends an extra execution while the first may still be running. | Can execute the same CQL **in parallel**. |
| **Driver/application retry** | After an error or timeout; a policy or app code decides to try again. | The prior attempt may have succeeded even without an ACK reaching the client. |
| **Cassandra server-side `speculative_retry`** | Internal coordinator mechanism when reading from replicas; a Cassandra read-path option. | Distinct from Java Driver speculative execution and not a write deduplication tool. |

Consistency levels like `ONE` or `LOCAL_QUORUM` specify acknowledgment and consistency requirements for a request; they do **not** turn a request into an *exactly-once* operation and do **not** automatically deduplicate repeated writes.

## 2. Why Can a Write Command Be Duplicated?

Suppose a system tracks inventory reservations using a counter table:

```sql
CREATE TABLE reservations_counter_by_sku (
    sku text PRIMARY KEY,
    reserved counter
);

UPDATE reservations_counter_by_sku
SET reserved = reserved + 1
WHERE sku = 'SKU-42';
```

The business goal is to increment `reserved` **once**. If this request is mistakenly marked safe for speculative execution, both A and B can execute the `UPDATE`. Each counter update execution adds `1`, so the outcome can be **an increment of `2` even though the app called `execute(...)` only once**.

The same risk arises in operations such as:

- `UPDATE ... SET counter_col = counter_col + 1`: each execution increments the counter again.
- `UPDATE ... SET events = events + ['item']`: appending to a **list** can create two identical elements.
- `INSERT` or `UPDATE` with a write-time-relative TTL: re-execution can shift the expiration timestamp.
- CQL with non-deterministic expressions such as `now()` generating a `timeuuid`: separate executions can produce different values.
- `INSERT ... IF NOT EXISTS` or `UPDATE ... IF ...`: the second attempt's condition outcome may differ from the first, misleading the app about what happened.

Two writes of the same value to a cell often seem harmless because Cassandra applies timestamp-based conflict resolution. However, that assumption holds only under specific conditions. With TTLs, differing timestamps, concurrent updates, or processing outside Cassandra, the result may no longer equal a single write. Thus, **do not infer every `INSERT`/`UPDATE` is safe simply because Cassandra uses upserts**.

### Idempotence Is the Core Requirement

An operation is *idempotent* if executing it multiple times with the same inputs produces the intended effect equivalent to executing it once. This concept is evaluated by **the application's actual semantics**, not merely the CQL command name.

| Operation | Practical Assessment |
| --- | --- |
| Plain `SELECT` with no business side effects | Usually **idempotent**, suitable for considering speculative execution. |
| Setting `status = 'CONFIRMED'` for the same key and fixed value, no TTL or side effects | **Potentially idempotent** on row state; still check concurrent updates and timestamps. |
| `INSERT` with the same primary key and fixed values | **Conditional**; verify TTL, timestamps, dynamically generated fields, and side effects. |
| Counter increments, list appends, accumulative updates | **Non-idempotent**; sending twice can mutate data twice. |
| CQL using `now()`, `uuid()`, or generating new IDs on execution | **Not idempotent by default**; results can differ per attempt. |
| `IF NOT EXISTS`, `IF <condition>` (LWT) | **Do not assume safe**; a repeated run may return `[applied] = false` after a successful first attempt. |

Example illustrating the distinction:

```sql
-- Likely safe on row state if all other conditions hold:
UPDATE orders_by_id
SET status = 'PAID'
WHERE tenant_id = 7 AND order_id = 105;

-- Unsafe to repeat when intending a single counter increment:
UPDATE reservations_counter_by_sku
SET reserved = reserved + 1
WHERE sku = 'SKU-42';
```

Even for setting `status`, check for update races: a late write with a different timestamp could affect newer state. Static sequential outcome idempotence **does not mean** absolute safety under every concurrent execution order.

## 3. What Does the Java Driver Base Speculative Execution On?

In Cassandra Java Driver 4.x, speculative execution is governed by the **speculative execution policy** and the **statement's idempotent state**. Under common defaults, speculative execution is disabled; applications enable it deliberately when justified by evidence and metrics.

- The Driver may only speculatively execute statements identified as idempotent according to driver metadata/configuration.
- `setIdempotent(true)` is a **developer declaration**, not a proof that the CQL is guaranteed safe. The Driver cannot understand the application's full business rules, callbacks, or concurrent updates.
- `setIdempotent(false)` indicates the statement is unsafe to re-execute, preventing it from speculative execution under standard driver mechanisms.
- Retry policies and speculative execution are two separate decisions; evaluate both when duplicate writes must be prevented.

This matters especially with **Spring Data Cassandra**. `Repository.save(...)` or `CassandraTemplate` can obscure how statements are constructed at the driver layer. Do not treat every `save()` as idempotent, and do not enable speculative execution globally assuming all writes are protected. Examine how the framework maps entities, assigns IDs, handles TTLs, timestamps, conditional writes, callbacks, and applies execution profiles in your active version.

## 4. Safe Configuration: Favor Read Queries

An easily controlled approach is keeping **speculative execution disabled on the default profile**, while creating a dedicated profile for read queries verified to be idempotent.

Example Java Driver 4.x HOCON config in `application.conf` on the classpath (keys and integration details may vary by driver/Spring Boot version):

```hocon
datastax-java-driver {
  profiles {
    fast_reads {
      advanced.speculative-execution-policy {
        class = ConstantSpeculativeExecutionPolicy
        delay = 120 milliseconds
        max-executions = 1
      }
    }
  }
}
```

Meaning:

- `fast_reads` is an **execution profile** name applied only when explicitly selected by the application.
- `delay` is the wait period before considering sending a speculative execution.
- `max-executions` caps the number of **extra speculative executions**, not CQL rows or Cassandra replicas.
- `120 ms` is purely illustrative. Choose it from real latency distributions, cluster load, and service requirements; setting it too low can generate substantial extra traffic when the cluster is already slow.

Example using Spring-managed `CqlSession`, an underlying driver API utilized by Spring Data Cassandra:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.UUID;

public final class OrderQueryGateway {
    private final CqlSession session;

    public OrderQueryGateway(CqlSession session) {
        this.session = session;
    }

    public String findStatus(UUID tenantId, UUID orderId) {
        SimpleStatement read = SimpleStatement.builder(
                "SELECT status FROM orders_by_id " +
                "WHERE tenant_id = ? AND order_id = ?")
            .addPositionalValues(tenantId, orderId)
            .setExecutionProfileName("fast_reads")
            .setIdempotent(true)
            .build();

        Row row = session.execute(read).one();
        return row == null ? null : row.getString("status");
    }
}
```

This example assumes `orders_by_id` is designed to be queried by `(tenant_id, order_id)` with appropriate keys. Specifying `fast_reads` scopes latency optimization to the read query; `setIdempotent(true)` indicates the application evaluated this read as safe to run multiple times.

For counter updates, explicitly declare non-idempotence:

```java
SimpleStatement increaseReserved = SimpleStatement.builder(
        "UPDATE reservations_counter_by_sku " +
        "SET reserved = reserved + ? WHERE sku = ?")
    .addPositionalValues(1L, "SKU-42")
    .setIdempotent(false)
    .build();

session.execute(increaseReserved);
```

Here, the write statement **does not select the `fast_reads` profile** and is marked `false`. For operations via `CassandraRepository`, `CassandraTemplate`, or `ReactiveCassandraTemplate`, verify how idempotence/execution profiles are applied along the actual call path; if precise per-request control is needed, place sensitive CQL in a gateway layer using `CqlSession` as shown above. Never set `true` across all write operations just to chase latency gains.

## 5. On Timeout, You Cannot Conclude a Write Never Happened

In distributed systems, a lost response does not mean a lost operation. A coordinator may have forwarded the mutation to replicas and received sufficient acknowledgments, yet the ACK back to the client was delayed or disconnected. When the driver reports a timeout, the application does not always know whether the earlier request was applied.

Consequences:

1. **Never blindly retry** counter increments, list appends, payment charges, or accumulative updates.
2. Never use one speculative execution's success to infer another execution had no data effect.
3. Never treat higher consistency levels, batches, or LWTs as an automatic *exactly-once* switch.
4. When business deduplication is needed, design a stable **idempotency key** per request, a state verification workflow, and clear write boundaries.

For example, when processing payments with a fixed `payment_id`: the system can use a request-state record and conditional writes (`IF NOT EXISTS`/`IF status = ...`) to control state transitions. However, if afterward it increments a counter in another table or calls an external payment provider, **a single LWT does not create an atomic cross-system transaction**. Design explicit mechanisms—such as unique request records, idempotent consumers, outboxes, or reconciliation—so re-execution does not trigger duplicate side effects.

### Does LWT Solve the Problem Completely?

No. Consider:

```sql
INSERT INTO processed_events (event_id, status)
VALUES (8f1a4b39-68d9-47a4-aafc-2fe11b919c15, 'DONE')
IF NOT EXISTS;
```

If the first attempt was applied yet the response was lost, the next attempt may return `[applied] = false`. Here, `false` can mean **this exact request's previous attempt already succeeded**. The application must read state by event ID and compare stored data to distinguish a retried request from a conflicting one; never mechanically interpret `false` as a business failure.

## 6. Performance, Observability, and Testing

Speculative execution is typically considered when trying to reduce **tail latency** (high-percentile latency) of idempotent read queries. It trades load for latency: a single request can consume extra CPU, network, connection pool slots, and replica work. If all coordinators are slow due to overload, sending extra requests can make things worse.

When operating in production, track:

| Metric Group | Question to Answer |
| --- | --- |
| `p95/p99` latency and timeouts by query type | Did latency improve meaningfully after enabling speculative execution? |
| Speculative execution count and percentage of requests triggering extra runs (if enabled in driver metrics) | How frequently is this mechanism firing? |
| CPU, request rate, network, queues, and errors on Cassandra nodes | Does the extra cluster load outweigh the latency benefit? |
| Business request counts by `request_id`/`event_id` and actual outcomes | Are there signs of duplicate writes or anomalous updates? |

Exact metric names depend on Java Driver version, Micrometer/metrics framework integration, and observability config. Never assume all metrics are enabled automatically.

Testing should cover coordinator A being slow, coordinator B responding fast, and **both completing**. For read profiles, verify query accuracy and latency reduction. For counters, list appends, and sensitive writes, verify the actual execution path disallows speculative execution; also test application-level timeouts/retries to validate handling of indeterminate outcomes. Delay-injection tests should run in controlled test environments.

## 7. Checklist Before Enabling Speculative Execution

- [ ] Identify the **actual CQL sent** via `Repository`, `CassandraTemplate`, or `CqlSession`.
- [ ] Classify idempotency by business effect, checking counters, lists, TTLs, timestamps, LWTs, dynamic values, and concurrent updates.
- [ ] Enable speculative execution via execution profiles for verified read queries; avoid applying it broadly to every statement.
- [ ] Set `setIdempotent(true)` only when justified; set `false` for accumulative or uncertain operations.
- [ ] Review retry policies, timeouts, and application retry logic, since all three can trigger repeated execution.
- [ ] Measure `p95/p99`, timeouts, extra executions, and Cassandra load before and after changes.
- [ ] For requests with effects outside Cassandra, design deduplication keys and recovery workflows backed by durable state.

**Takeaway:** speculative execution is a technique to **cut latency when one coordinator responds slowly**, not a feature guaranteeing once-only writes. In Spring Data Cassandra, the safe approach is explicitly managing **request type**, **idempotency**, and **execution profiles** from the CQL call layer up to business rules. Optimize only after proving that executing the same request multiple times causes no unintended consequences.
