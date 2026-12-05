# Assessing Data Loss Risks on JVM Stop, Failure, or Restart

With Spring Data KeyValue using the Map adapter, data is kept in the memory of the JVM process. A successful `save()` or `insert()` call typically only confirms that the object has been placed into the running Map; it does not mean the data has been written to disk. When the JVM terminates and the Map is released, that data is lost unless the application has its own separate storage or recovery mechanism.

Therefore, before using a Map-backed repository for a feature, you need to determine whether the data can be regenerated, how much data loss is acceptable, and what the system will do after a restart. Map is suitable for caches, temporary data, demos, and single-process exercises. For business data that must survive failures, you must have a durable storage source or a clearly designed and tested persistence strategy.

## 1. Map-Backed Stores Exist Within the JVM Lifecycle

The Map adapter keeps entries inside the application's object graph. You can visualize it as follows:

~~~text
JVM process
  |
  +-- Spring ApplicationContext
        |
        +-- MapKeyValueAdapter
              |
              +-- keyspace "orders"
              |     +-- order-101 -> Order
              |     +-- order-102 -> Order
              |
              +-- keyspace "sessions"
                    +-- session-01 -> Session
~~~

While the process is alive and the adapter still holds references, entries can still be read. When the process terminates, the entire process heap is no longer a storage place for the next run to use.

Key characteristics to remember:

- The Map store does not automatically serialize entities into files.
- The Repository API does not automatically create backups or a write-ahead log.
- A successful `save()` is not a confirmation of durability on disk.
- Starting a new JVM means a new Map store, unless the application proactively loads data from another source.
- GC is not a persistence mechanism; GC only reclaims objects that are no longer reachable in the current JVM.

## 2. Scenarios That Can Cause Data Loss

| Scenario | What happens to the Map in the heap? | Result on restart |
|---|---|---|
| Normal ApplicationContext close and JVM exit | The store object is released along with the process | The new Map is empty if there is no restore step |
| Application restart after deployment | The old process stops; the new process initializes a new store | Old entries do not appear automatically |
| JVM crash or forced process kill | Shutdown callbacks may not run | Data in the heap is lost |
| Container OOM kill or node reboot | Container/process memory is gone | The in-process Map is lost |
| `OutOfMemoryError` during processing | The JVM may be in an unsafe state; the process may keep failing or exit depending on configuration | The entire Map can be lost if the process exits |
| Only one instance restarts in a multi-instance system | That instance's local Map is lost; other instances' Maps remain independent | Data is inconsistent across instances |

A normal stop may give Spring a chance to close beans and release resources. That does not automatically turn data in the Map into durable data. When forcefully killed, the system also cannot rely on callbacks to save the final state.

## 3. Graceful Shutdown Does Not Equal Persistence

Spring beans have lifecycle mechanisms such as `@PreDestroy`, `DisposableBean.destroy()`, or `SmartLifecycle.stop()`. They are useful for closing connections, stopping executors, completing in-flight work, or running an application-defined shutdown step.

Example of closing resources for an adapter connected to a backend:

~~~java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public class RemoteStoreResources {

    private final RemoteClient client;

    public RemoteStoreResources(RemoteClient client) {
        this.client = client;
    }

    @PreDestroy
    public void close() {
        client.close();
    }
}
~~~

The client-closing snippet assumes the backend has resources that need to be released. It does not persist Map data and is not a backup mechanism. If you want to take a snapshot on shutdown, the application must implement serialization, file writing, or writing to a durable store itself.

Even with a snapshot callback in place, this is still only a last-chance save during an orderly shutdown. Callbacks are not guaranteed to run when a process receives `SIGKILL`, the server loses power, a container is killed immediately, or a severe JVM crash occurs. Do not use a shutdown hook as the sole copy of your data.

## 4. Data Loss When Creating a New JVM

The following example illustrates a Map adapter in the current process:

~~~java
import org.springframework.data.map.MapKeyValueAdapter;

public class MapStoreExample {

    public void demonstrateProcessLocalData() {
        MapKeyValueAdapter firstRun = new MapKeyValueAdapter();

        firstRun.put("order-101", "PAYMENT_PENDING", "orders");

        long beforeRestart = firstRun.count("orders");
        // beforeRestart == 1

        // Simulate a new store created in a new JVM.
        MapKeyValueAdapter nextRun = new MapKeyValueAdapter();

        long afterRestart = nextRun.count("orders");
        // afterRestart == 0
    }
}
~~~

The example creates two adapters to simulate two independent store lifecycles. It does not replace a real test that starts and stops a process, but it clearly shows that a new Map adapter has no knowledge of the old adapter's data.

If the application runs multiple instances, each instance has its own Map. A write request to instance A does not automatically change instance B's Map. A load balancer may route a read request to another instance, making users see data "disappear" even though the instance that wrote it earlier is still alive.

Sticky sessions do not provide durability and do not solve instance restarts. If data must be shared across instances, you need a shared backend or a synchronization mechanism with appropriate durability.

## 5. Classifying Data Before Choosing the Map Adapter

Not all data lost after a restart is an incident. You need to evaluate based on the role of the data:

| Data type | Can Map be used as the primary holder? | How to handle on restart |
|---|---|---|
| Regenerable cache | Yes, if cache misses are acceptable | Reload from the primary data source |
| Temporary computation results | Yes, if they can be recomputed | Re-run the task or recompute when needed |
| Short-lived session | Only if losing sessions is acceptable | Users log in again or use a durable session store |
| In-progress workflow state | Not recommended if it must resume after a crash | Store checkpoints/events in a durable backend |
| Orders, payments, balances | Do not use Map as the sole data source | Write to a database or a store with durability |
| Audit and transaction history | No | Store in a durable repository with backups and retention |

A helpful question is: "If the process is terminated right after the repository returns success, can the organization accept losing this entry?" If the answer is no, Map should not be the only place storing it.

## 6. Data Protection Strategies

### Using a Durable Backend as the Primary Data Source

This is the right approach when data must survive restarts or be shared across multiple instances. The application writes data to a database or key-value server with appropriately configured and operated persistence. Map can serve as a local cache to speed up reads.

Common flow:

~~~mermaid
flowchart LR
    A[Application service] --> B[Durable store]
    A --> C[Local Map cache]
    B --> D[Backup / replication]
    B --> E[Recovery after restart]
    C --> F[Cache miss]
    F --> B
~~~

With cache-aside, the application reads from the Map first; if the entry is missing, it reads from the primary source and then populates the cache. When writing, you need to define the order of updating the primary source and the cache, as well as how to handle errors between the two steps. Do not report business success just because the cache was updated if the database write failed.

### Write-Through

Write-through requires writing to the durable source before or within the same operation contract as the cache. Confirm success only after the primary backend has acknowledged the write at the durability level required by the application.

This approach reduces the window during which data exists only in RAM. However, actual durability still depends on the backend: flush configuration, replication, acknowledgment, transactions, and backup policies.

### Write-Behind with a Durable Queue

Write-behind writes to memory first and transfers data to the backend later. This can increase throughput, but it creates a data-loss window between acknowledging the request and persisting the data.

If using write-behind, the queue needs to be durably stored or backed by an outbox/WAL to replay after a crash. An `ExecutorService` and an in-heap queue are not sufficient guarantees: they are lost with the JVM if processing has not finished.

## 7. Self-Implemented Snapshots and Checkpoints

The application can take Map snapshots itself to shorten restart time, but this must be treated as a persistence mechanism owned by the application. Snapshots need to address:

- Schema versioning and compatibility when entities change.
- Writing a consistent snapshot while requests are updating data.
- Temporary files and atomic replacement operations to avoid incomplete snapshot files.
- Flushing data to the storage device according to durability requirements.
- Checksums or metadata to detect corrupted files.
- Snapshot backups and a multi-version retention policy.
- Restore procedures and handling incompatible snapshots.

A general workflow:

~~~text
CREATE SNAPSHOT
  1. Choose a consistent point of the data
  2. Serialize data and version metadata
  3. Write to a temporary file
  4. Flush according to durability requirements
  5. Verify checksum
  6. Replace the current snapshot using an atomic operation when the filesystem supports it

RESTORE
  1. Read the latest valid snapshot
  2. Verify checksum and schema version
  3. Deserialize into the new store
  4. Verify counts/metadata
  5. Open traffic after restore completes
~~~

Periodic snapshots can still lose changes made since the most recent snapshot. If snapshots run every 5 minutes, a failure right before the next snapshot can lose the unwritten changes. To shrink this window, combine with a durable change log (write-ahead log) or write directly to the primary backend.

Do not arbitrarily serialize the entire Spring ApplicationContext, repository proxies, clients, or objects holding resources. Only snapshot the domain data needed for recovery using a versioned format with a clear contract.

## 8. RPO, RTO, and the Data Loss Window

When assessing risk, you can use two operational objectives:

- **RPO (Recovery Point Objective):** the maximum acceptable amount of data loss, usually expressed as a time window of changes.
- **RTO (Recovery Time Objective):** the maximum acceptable time to restore the service after an incident.

Examples:

| Design | Practical RPO | Impact on RTO |
|---|---|---|
| In-JVM Map only | All non-regenerable data may be lost when the process exits | Must reload or recompute data |
| Snapshot every 5 minutes | Changes after the latest snapshot may be lost | Must read and restore the snapshot |
| Snapshot + durable WAL | Can replay the log after the snapshot up to the guaranteed commit point | Restore snapshot then replay log |
| Durable backend with backup/replication | Depends on commit, replication, and backup configuration | Depends on failover/restore procedures |

Do not assign a single generic RPO/RTO to all databases or key-value servers. Read the backend configuration and test real failure scenarios. Replication does not automatically replace backups; accidental deletes or bad writes can be replicated to replicas.

## 9. Testing Restarts and Crashes

A test that only creates two Map adapters in the same JVM verifies process-local behavior, but it does not validate real operational procedures. You should have integration tests that run the application as an independent process:

1. Start the application with a dedicated test data directory or backend.
2. Write several entities through the repository.
3. Confirm the API can read the data before stopping.
4. Stop the process gracefully; start a new process.
5. Verify whether data is restored according to the design.
6. Repeat with a forced kill or container restart to test cases where shutdown callbacks do not run.
7. If snapshots/WAL are used, test starting from an old snapshot, a corrupted snapshot, and an incomplete log.
8. If running multiple instances, write on instance A, read on instance B, and restart each instance individually.

For a Map adapter with no additional persistence, the expectation after a restart is that the keyspace starts empty. Tests need to confirm this is acceptable behavior for caches/temporary data, or prove the application has a step to reload from a durable source.

Do not use a test that only calls `context.close()` to represent a crash. Closing the context is an orderly shutdown flow; process kills and node loss are different situations.

## 10. Pre-Production Checklist

- [ ] Classify data: regenerable cache or business data that must be retained.
- [ ] Confirm that `save()` to a Map only updates process memory.
- [ ] Define restart behavior: accept empty, warm-up, or restore.
- [ ] Do not use a local Map as the sole data source for payments, orders, or audit.
- [ ] If running multiple instances, define the shared data storage location.
- [ ] If using another backend, verify actual durability, replication, backup, and acknowledgment.
- [ ] Do not rely on `@PreDestroy` or shutdown hooks as a guarantee for saving data.
- [ ] If using snapshots, verify atomic writes, checksums, schema versioning, and restore.
- [ ] If using write-behind, ensure the queue/log has appropriate durability.
- [ ] Measure and publish RPO/RTO per incident scenario.
- [ ] Test graceful shutdown, crash, OOM kill, and restart.
- [ ] Verify data after recovery before opening traffic.

Map-backed Spring Data KeyValue is useful when data has a lifecycle tied to a single process and can be regenerated. Data loss risks become severe when the application treats the Map as the primary data source even though the store has no persistence. Decide durability from business requirements, choose an appropriate backend or snapshot/log mechanism, and test both normal restarts and forced failures.

## References

- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Framework — Bean Lifecycle](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html)
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)
- [Java Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/21/gctuning/)
