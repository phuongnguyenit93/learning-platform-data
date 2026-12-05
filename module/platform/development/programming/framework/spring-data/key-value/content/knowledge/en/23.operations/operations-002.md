# Bounding Data, Monitoring Memory, and Avoiding Unbounded Object Retention

Spring Data KeyValue provides an abstraction to store and query entities by keyspace and ID. When using the Map adapter, entities are held in the memory of the JVM process. If the application continuously adds data without a bounding policy or deletion of old data, the heap will grow steadily until the garbage collector has to work harder or the application hits an OutOfMemoryError.

To operate safely, you need to manage both **the data stored inside the adapter** and **the references retained by application code**. Clearing a local variable, closing a request, or waiting for a logical TTL to expire does not guarantee the object is freed if live references remain.

This article focuses on how to bound data volume, monitor heap and GC, design retention durations, clean up data in batches, and recognize when the Map adapter is no longer suitable.

## 1. Where Does Data in the Map Adapter Live?

MapKeyValueAdapter stores data in Map structures belonging to the JVM process. Keyspaces group entities; IDs locate an entity within a keyspace. When an entity is saved, the adapter holds a reference to the object or mapped data depending on the specific implementation.

Example Session entity:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String userId;
    private Instant expiresAt;

    protected Session() {
    }

    public Session(String id, String userId, Instant expiresAt) {
        this.id = id;
        this.userId = userId;
        this.expiresAt = expiresAt;
    }

    public String getId() {
        return id;
    }

    public String getUserId() {
        return userId;
    }

    public Instant getExpiresAt() {
        return expiresAt;
    }
}
```

When a Session is saved via a repository or KeyValueTemplate, the record is held in the adapter's sessions keyspace. Without deleting it, the reference from the Map remains and the object stays reachable from GC roots through the adapter bean.

Simple diagram:

```mermaid
flowchart TD
    A["GC Roots: Spring ApplicationContext"]
    B["MapKeyValueAdapter bean"]
    C["Map keyspace: sessions"]
    D["Entry: session ID"]
    E["Session object"]
    F["Objects referenced by Session"]

    A --> B --> C --> D --> E --> F
```

The garbage collector only reclaims objects when they are no longer reachable from GC roots. Because the adapter still holds the entry, Session cannot be reclaimed even long after the request has finished.

## 2. Understanding the Object Graph and Retained Memory

An entity does not occupy only the memory of the fields visible in source code. It may reference:

- Strings and character/byte arrays.
- Nested collections.
- Child objects or value objects.
- Maps, Sets, and secondary index structures.
- Metadata, wrappers, or objects created during mapping.
- Other objects held by listeners or services.

Therefore, the shallow size of an object does not reflect the total memory that the object forces the JVM to retain. When analyzing the heap, focus on retained size: the amount of memory that can be freed if a reference or a group of objects is no longer held.

For example, a Session might reference a UserProfile, a permission list, and metadata. If the Map holds the Session, the entire object graph can remain alive.

Do not estimate heap usage merely by multiplying entity count by the byte size of a few fields. Measure with realistic data using a profiler or heap dump.

## 3. Why Does Data Grow Without Bound?

Common causes:

1. The application creates new entities with no deletion or expiration flow.
2. Sessions, tokens, cache entries, or job results are stored forever even though they are only needed briefly.
3. Test data or request-generated data is not cleaned up after completion.
4. Secondary indexes retain old IDs after an entity is deleted.
5. Another collection retains entities outside the adapter.
6. Listeners, callbacks, or queues hold references to large payloads.
7. Cleanup jobs do not run, run too slowly, or fail without alerts.
8. Retries create new records with new IDs instead of updating the same entity.
9. Each tenant or request creates its own keyspace/data group without a quota.
10. The application loads all data into a collection and keeps that collection longer than intended.

The Map adapter does not know on its own which records are business-obsolete. If the application needs retention periods, capacity limits, or eviction, you must design that policy at the application layer or choose a backend with suitable features.

## 4. Distinguishing TTL, Eviction, and Delete

These three concepts are related but not identical:

| Mechanism | Meaning | Effect on memory |
|---|---|---|
| TTL (time to live) | A record is considered expired after a point in time | Does not necessarily free heap if not physically deleted |
| Eviction | Removes entries from storage based on a policy such as LRU or size limits | Can release references if nothing else holds the object |
| Delete | Removes the record from the keyspace | Adapter drops the reference; GC reclaims it once no other references remain |

Setting expiresAt on an entity only records the expiration timestamp. It does not automatically make MapKeyValueAdapter delete the entry at that time.

Similarly, checking expiresAt < now on read can prevent returning expired records but does not remove entries from the Map. If you only mark data as expired without cleanup, the heap still grows.

For backends with native TTL, verify that TTL is applied to the right keys and has the appropriate semantics. For the Map adapter, you must implement a deletion mechanism yourself or use a cache with eviction if the problem is truly caching.

## 5. Defining a Retention Policy Before Storing

Each data type should have a clear lifecycle policy:

| Data type | Suggested retention | Management approach |
|---|---|---|
| Login session | Based on session duration and renewal | expiresAt, periodic cleanup |
| OTP or temporary token | Short duration, limited usage count | Logical TTL and delete after use |
| Job results | Based on lookup and investigation needs | Retain for a defined period |
| Response cache | Based on freshness and memory budget | TTL, size limit, eviction |
| Primary business data | Based on business and storage requirements | Durable backend, policy-based retention |
| Audit record | Based on audit requirements | Store in a durable system, do not use Map as the sole store |

Retention must be grounded in product, legal, and operational needs. Avoid applying a single TTL to every entity in a module because sessions, business data, and audit records have different lifecycles.

## 6. Storing Expiration Time on the Entity

A simple approach is to store expiresAt:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String userId;
    private Instant expiresAt;

    // Constructors and accessors omitted.
}
```

You can add a repository query to find expired sessions:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface SessionRepository
        extends KeyValueRepository<Session, String> {

    List<Session> findByExpiresAtBefore(Instant cutoff);
}
```

The query method above illustrates a property-based derived query. Verify that the keyword and return type are supported by the Spring Data KeyValue version in use. With the Map adapter, this query may need to scan entities if there is no index on expiresAt; it does not automatically create a TTL index.

When reading a session, the service should also check the expiration timestamp before returning it:

```java
import java.time.Instant;

public Session getActiveSession(String id) {
    Session session = repository.findById(id)
            .orElseThrow(() -> new SessionNotFoundException(id));

    if (!session.getExpiresAt().isAfter(Instant.now())) {
        repository.deleteById(id);
        throw new SessionExpiredException(id);
    }

    return session;
}
```

This is a read-path check to prevent using expired sessions. Periodic cleanup is still necessary because sessions that are never read again would remain in the Map.

## 7. Scheduled Cleanup of Expired Data

You can use Spring Scheduling to run periodic cleanup:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class SessionCleanupJob {

    private final SessionRepository repository;

    public SessionCleanupJob(SessionRepository repository) {
        this.repository = repository;
    }

    @Scheduled(fixedDelay = 60_000L)
    public void removeExpiredSessions() {
        Instant cutoff = Instant.now();

        List<Session> expired =
                repository.findByExpiresAtBefore(cutoff);

        for (Session session : expired) {
            repository.deleteById(session.getId());
        }
    }
}
```

Enable scheduling with `@EnableScheduling` in the application configuration. The example above is suitable for illustrating small datasets. If a keyspace is large, findByExpiresAtBefore may scan and materialize all results into a List, increasing temporary memory right when the application is under pressure.

In production, clean up by batch or cursor if the adapter/backend supports it. If no batch/cursor API exists, bound keyspace size, shard the workload, or move cleanup to a backend with suitable capabilities.

## 8. Avoiding Accidental Deletion of Newly Renewed Records

Cleanup can run concurrently with session renewal requests:

1. The job reads the session and sees an old expiresAt.
2. Another request renews the session and writes a new expiresAt.
3. The job uses the stale snapshot to delete the session.
4. The newly renewed session is mistakenly deleted.

Therefore, finding expired records and then deleting by ID is not always safe under concurrent updates.

A basic safeguard is to re-read and check the condition before deleting:

```java
Session current = repository.findById(candidate.getId()).orElse(null);

if (current != null
        && !current.getExpiresAt().isAfter(cutoff)) {
    repository.deleteById(current.getId());
}
```

This snippet reduces the risk of deleting based on a stale snapshot, but a race window still exists between the re-read and the delete. If strong guarantees are needed, the backend must provide compare-and-delete, conditional updates, or appropriate optimistic locking/transactions. Not every KeyValueAdapter supports those primitives.

## 9. Capacity Limits and Per-Keyspace Quotas

TTL is not the only policy. A system can also limit:

- Total number of entities in a keyspace.
- Number of entities per tenant.
- Number of active sessions for a user.
- Maximum payload size.
- Number of job results retained concurrently.
- Total memory budget for each data group.

For example, before creating a new session, the application can check the user's current session count and enforce a limit. Implementation must account for concurrency: two requests that simultaneously read remaining quota and both create records can exceed the limit.

If the quota is a hard constraint, you need atomic operations at the backend or a reliable coordination mechanism. A count-then-save sequence does not enforce quotas on its own when multiple requests run concurrently.

For disposable temporary data, you can use a size-bounded cache with an eviction policy. For business data that must be retained accurately, never silently evict solely to protect the heap; reject new load, switch to a durable backend, or apply a business-approved retention policy.

## 10. Avoiding Object References Held Outside the Adapter

Even after an entity is deleted from the repository, the object can remain alive if another component holds a reference.

Common sources of retained references:

- Static Maps or static Lists in the application.
- Unbounded caches.
- Queues holding large messages or payloads.
- Listeners storing received events in collections.
- ThreadLocals not removed in a thread pool.
- CompletableFutures or callbacks capturing closures and object graphs.
- Scheduled tasks retaining entity lists long-term.
- Log buffers or diagnostic collections holding payloads.

Example of an unbounded cache:

```java
import java.util.HashMap;
import java.util.Map;

public class CustomerLookupCache {

    private final Map<String, Customer> cache = new HashMap<>();

    public void remember(Customer customer) {
        cache.put(customer.getId(), customer);
    }
}
```

Without a size limit or removal mechanism, this cache retains Customer even after the repository has deleted the record. The application cache and the Map adapter are two independent reference holders.

With ThreadLocal in a thread pool, call remove in a finally block:

```java
try {
    requestContext.set(context);
    processRequest();
} finally {
    requestContext.remove();
}
```

Do not retain the full entity if only an ID or a small projection is needed. Event queues and asynchronous tasks should pass the minimum required data.

## 11. Avoiding Materializing an Entire Keyspace

Operations that return large collections can create heap pressure:

```java
List<Session> sessions = repository.findAll();
```

The List holds references to every returned Session. If code goes on to create another List via filter/map, the heap can hold multiple collections referencing the same entities or many transformed objects.

For large datasets:

- Avoid calling findAll() just to process a subset of data.
- Use conditional queries to narrow the dataset.
- Process by batch/cursor if the adapter supports it.
- Release references to a batch before loading the next batch.
- Do not aggregate all results into a final collection if unnecessary.
- Limit the concurrency of scanning jobs.

Pagination only reduces memory if the implementation actually reads and returns chunks incrementally. A query implementation may still scan the entire keyspace or materialize results before slicing a page. Measure adapter behavior rather than inferring it from the Page or Pageable types.

## 12. Monitoring Heap, Non-Heap, and GC

The JVM has multiple memory regions. With the Map adapter, entity objects mainly reside in the heap, but total process memory also includes metaspace, thread stacks, direct buffers, code cache, and native allocations.

Signals to monitor:

| Metric | What to observe |
|---|---|
| jvm.memory.used | Heap/non-heap usage by pool |
| jvm.memory.max | Memory region limit if reported by the JVM |
| jvm.gc.pause | Pause duration caused by GC |
| jvm.gc.live.data.size | Live data after GC if the metric is available |
| jvm.threads.live | Number of live threads |
| Process RSS | Resident memory of the entire process |
| Entity count per keyspace | Data growth rate and cleanup effectiveness |
| Expired entity count | Retention backlog needing cleanup |
| Cleanup duration/failures | Whether jobs keep pace with data creation |

Metric names and availability depend on the Spring Boot, Micrometer, JVM, and registry versions. With Spring Boot Actuator/Micrometer, you need to enable endpoints and configure the appropriate export registry before dashboards can read those metrics.

Do not observe only the percentage of heap used. Watch the post-GC trend: if live heap after consecutive GC cycles keeps climbing, data may be retained long-term. A single heap spike while processing a large request is not enough to conclude a memory leak.

## 13. Reading Heap Information via JMX

You can read heap usage through MemoryMXBean:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public class HeapSnapshot {

    public static void printHeapUsage() {
        MemoryMXBean memoryBean =
                ManagementFactory.getMemoryMXBean();

        MemoryUsage heap = memoryBean.getHeapMemoryUsage();

        System.out.printf(
                "heap used=%d MB, committed=%d MB, max=%d MB%n",
                toMb(heap.getUsed()),
                toMb(heap.getCommitted()),
                toMb(heap.getMax())
        );
    }

    private static long toMb(long bytes) {
        return bytes < 0 ? -1 : bytes / (1024 * 1024);
    }
}
```

used is the amount of heap currently in use at sampling time; committed is the amount of heap the JVM has obtained from the operating system; max is the maximum limit reported by the JVM or a negative value if undefined.

This is an instantaneous snapshot, not a substitute for time-series metrics. Sample periodically via your monitoring system and compare against entity counts, request rates, cleanup rates, and GC pauses.

Do not call System.gc() as a periodic cleanup method. It is only a hint to the JVM and can cause pauses; it also will not free objects still reachable from the Map or collections.

## 14. Using Heap Dumps and Java Flight Recorder to Find Retained Objects

When the heap grows abnormally, you need to identify which objects consume the most retained memory and who is holding them.

Investigation workflow:

1. Record heap usage, GC behavior, and entity count growth rate.
2. Capture a heap dump at a representative moment when it can be done safely.
3. Use Eclipse MAT or an equivalent tool to inspect the dominator tree.
4. Locate MapKeyValueAdapter, keyspace Maps, and large collections.
5. Inspect paths to GC roots to see which references keep the objects alive.
6. Check application caches, listeners, queues, ThreadLocals, and collections.
7. Compare two heap dumps taken at different times to identify object groups growing continuously.

Java Flight Recorder helps observe allocations, GC pauses, object allocation hotspots, and thread activity. It is useful for identifying code paths allocating many objects; heap dumps are more useful when you need to know which objects are retained and by which references.

Heap dumps may contain business data present in the heap. Store and share dump files according to your environment's data protection policy.

## 15. Measuring Entity Counts and Data Growth Rate

In addition to JVM metrics, track entity counts in each keyspace. If the application lacks a suitable count API for each adapter, you can maintain business metrics at write/delete points, though you must handle drift when operations fail or retry.

Useful metrics:

- keyvalue.entities{keyspace="sessions"}: current entity count.
- keyvalue.entities.created: number of entities created in the interval.
- keyvalue.entities.deleted: number of entities deleted.
- keyvalue.cleanup.deleted: number of records deleted by cleanup.
- keyvalue.cleanup.duration: cleanup job duration.
- keyvalue.cleanup.failures: number of cleanup failures.
- keyvalue.expired.pending: number of expired records awaiting deletion.

These are suggested application-defined metric names, not default Spring Data KeyValue metric names. If using Micrometer, avoid attaching ID or userId as tags because of very high cardinality. Use only tags with bounded value sets such as keyspace, operation, or outcome.

## 16. Designing Alerts and Thresholds

A useful alert should be based on trends and sustained duration, not a single sample.

Example alert signals:

- Live heap after GC increases continuously across multiple windows.
- Heap usage stays near the limit over a period of time.
- GC pauses or GC frequency exceed budget.
- Entity count in a keyspace exceeds quota.
- Entity creation rate exceeds cleanup rate over a sustained period.
- Cleanup job fails or runtime exceeds its schedule interval.
- Number of expired records awaiting deletion grows continuously.
- RSS increases even while heap is stable, suggesting investigation of native memory or threads.

Specific thresholds must be based on heap sizing, latency SLOs, the GC collector, and actual load. Avoid setting a single percentage threshold for every application. Alerts should come with a runbook: identify the growing keyspace, inspect the cleanup job, check GC logs, and decide whether to throttle writes or move workloads.

## 17. Operational Limitations of the Map Adapter

The Map adapter is suitable for learning, testing, prototyping, or small regenerable datasets. It has important limitations:

- Data resides in the process heap.
- Data is lost when the JVM exits or the application restarts.
- Multiple instances do not automatically share the same Map.
- There is no automatic replication or backup.
- There is no universal TTL/eviction policy guaranteed by KeyValueRepository.
- There is no automatic per-keyspace capacity limit.
- Scanning and holding large collections can create heap/GC pressure.
- One instance can OOM even while other instances have plenty of memory.

KeyValueTemplate and repositories provide a unified access API, but they do not turn the Map adapter into a distributed cache or a durable database. If you need persistence, native TTL, eviction, memory bounds, and multi-instance sharing, choose a backend designed for those requirements and use the corresponding Spring Data module/adapter.

## 18. Data Bounding and Memory Checklist

1. Classify entities by lifecycle: temporary, cache, business, or audit.
2. Set clear retention/TTL for temporary data.
3. Physically delete expired records; do not merely set expiresAt.
4. Bound entity counts, payloads, and quotas per keyspace/tenant.
5. Do not use count-then-save as an atomic quota under concurrent writers.
6. Clean up data in batches/cursors if the backend supports it.
7. Avoid findAll() and overly large result collections.
8. Audit caches, queues, listeners, and ThreadLocals holding references outside the adapter.
9. Monitor heap used/max, GC pauses, RSS, and entity counts per keyspace.
10. Use heap dumps/JFR to find retained objects when trends look abnormal.
11. Verify that cleanup jobs run fast enough and do not accidentally delete newly renewed data.
12. Set alerts on live heap trends and data growth rates.
13. Migrate to a suitable backend when durability, native TTL, quotas, or multi-instance support is required.

Because the Map adapter keeps data in memory, the application must proactively bound entity counts and retention durations. Monitoring the heap alongside GC helps detect abnormal growth, while cleanup and retention policies eliminate unnecessary references. When data must persist long-term, be shared across multiple instances, or be managed with guaranteed TTL/eviction, choose a backend with corresponding storage and operational capabilities rather than relying on an unbounded Map.
