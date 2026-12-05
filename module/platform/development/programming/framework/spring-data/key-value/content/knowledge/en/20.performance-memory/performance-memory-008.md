# Managing Data Size, Object Lifecycles, and GC Pressure

With Map-backed Spring Data KeyValue, the adapter retains entities via references on the JVM heap. Data does not disappear automatically just because a request finished or a user left a screen. An entry continues occupying memory as long as the store, a cache, a collection, a listener, or another object holds a reference path to it.

Memory management therefore requires two parallel efforts: bounding the retention time and volume of data held in the store, and controlling external references so objects become unreachable when their lifecycle ends. The Garbage Collector only reclaims objects no longer reachable from GC roots; it does not understand which entities have expired according to business rules.

## 1. Distinguishing Live Data from Temporary Allocations

When monitoring memory, distinguish two concepts:

- **Retained/live data:** objects that remain reachable and must be kept, such as entities residing in the Map or a cache.
- **Allocation churn:** newly allocated objects that quickly become unreachable, such as DTOs, query results, iterator wrappers, or temporary collections.

These two scenarios create different pressures. A store holding too many entities inflates the live set and leaves little heap headroom. Queries allocating many temporary collections drive up the allocation rate, triggering frequent Young GC cycles even when retained data is not growing.

A read flow can allocate temporary objects as follows:

~~~text
Map store
   |
   +--> Product objects (long-lived)
   |
   +--> findAll / query
           |
           +--> result List
           +--> DTO objects
           +--> response serialization buffers
                    |
                    +--> become unreachable after the request
~~~

If a request stores the result collection in a cache or static variable, supposedly temporary objects become long-lived data. Therefore, look for both retention sources and allocation sources.

## 2. Lifecycle of an Entity in a Map Store

An entity typically passes through these stages:

1. Created from a request, message, or background task.
2. Saved to a repository or `KeyValueTemplate`.
3. Read and used across one or more use cases.
4. Expires under business rules or is deleted.
5. No references remain from the store or other components.
6. Eligible for GC reclamation during an appropriate JVM cycle.

Deleting an entity from the repository only removes one reference path. For example, if a cache still holds the same object, it cannot be reclaimed yet:

~~~java
Product product = products.findById("p-100").orElseThrow();

products.deleteById("p-100");

// Cache still holds Product, so the object remains reachable.
recentlyViewed.put(product.getId(), product);
~~~

If the cache needs to keep data after repository deletion, that is a separate retention policy and must be bounded. If it is no longer needed, evict the entry from the cache or cache only compact IDs/DTOs instead of holding the full entity graph.

## 3. Finding Unexpected Reference Holders

GC roots are the starting points the JVM uses to determine which objects remain reachable. In Spring applications, common retention sources include:

| Retention Source | Example | How to Control |
|---|---|---|
| Static field | `static Map<String, Product>` | Avoid unbounded static caches; provide deletion policies |
| Singleton bean | Collection inside a singleton service | Bound size and retention duration |
| Cache | Cache lacking maximum size or expiry | Use size/time eviction and track hit/miss rates |
| ThreadLocal | Holding request context or entity after thread finishes | Call `remove()` in `finally` |
| Listener/callback | Long-lived listener capturing a closure with entities | Unregister at end of lifecycle; avoid capturing large objects |
| Future/task queue | Queued tasks holding payloads in closures | Bound queue length and wait time; cancel expired tasks |
| Iterator/result | Query results or iterators kept referenced | Drop references after consuming; close `CloseableIterator` |

For `ThreadLocal`, always clear values across every execution path:

~~~java
private static final ThreadLocal<String> CURRENT_TENANT =
    new ThreadLocal<>();

public void process(String tenantId) {
    CURRENT_TENANT.set(tenantId);
    try {
        // Process tenant work.
    } finally {
        CURRENT_TENANT.remove();
    }
}
~~~

Never store entities or large object graphs in a `ThreadLocal`. Thread pools typically reuse threads after a request completes; failing to call `remove()` can keep old request data alive longer than expected or leak wrong context into subsequent tasks.

## 4. Setting Limits on Caches and Auxiliary Data

An unbounded cache becomes a second store lacking clear lifecycle policies. Every cache should define:

- **Maximum size/weight:** cap on entry count or estimated total weight.
- **Expiry:** expiration after time elapsed since write or access.
- **Eviction policy:** how entries are chosen for removal when limits are exceeded.
- **Invalidation:** removing cached entries when entities are updated or deleted.
- **Ownership:** whether the cache holds entities, DTOs, or only IDs.
- **Metrics:** tracking size, hits/misses, evictions, and expired entries.

Do not use `SoftReference` as a default production cache mechanism. When the JVM clears soft references depends on memory pressure and cannot replace explicit maximum sizes, expiry, or invalidation. `WeakReference` is likewise unsuitable for representing data that must live for a business retention period.

If a cache only serves a single request, keeping data in request scope is easier to manage. If shared across requests, use a bounded cache with explicit removal rules.

## 5. Building TTL and Retention Policies for Entities

The basic Map adapter does not provide built-in TTL like some key-value servers. If entities must expire, the application must model expiration timestamps and implement cleanup.

Example `Product` with an expiration timestamp:

~~~java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private Instant expiresAt;

    protected Product() {
    }

    public Product(String id, String name, Instant expiresAt) {
        this.id = id;
        this.name = name;
        this.expiresAt = expiresAt;
    }

    public String getId() {
        return id;
    }

    public Instant getExpiresAt() {
        return expiresAt;
    }
}
~~~

The repository can declare a query to find expired entities:

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    List<Product> findByExpiresAtBefore(
        Instant cutoff,
        Pageable pageable
    );
}
~~~

A scheduled job cleans up in batches:

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.data.domain.PageRequest;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ProductRetentionJob {

    private static final int BATCH_SIZE = 500;
    private static final int MAX_BATCHES_PER_RUN = 20;

    private final ProductRepository products;

    public ProductRetentionJob(ProductRepository products) {
        this.products = products;
    }

    @Scheduled(fixedDelayString = "${app.retention.cleanup-delay:60000}")
    public void removeExpiredProducts() {
        Instant cutoff = Instant.now();
        PageRequest firstBatch = PageRequest.of(0, BATCH_SIZE);

        for (int batch = 0; batch < MAX_BATCHES_PER_RUN; batch++) {
            List<Product> expired =
                products.findByExpiresAtBefore(cutoff, firstBatch);

            if (expired.isEmpty()) {
                return;
            }

            expired.forEach(product ->
                products.deleteById(product.getId())
            );
        }
    }
}
~~~

Enable scheduling in the application configuration with `@EnableScheduling`. The example uses `Pageable` to bound how many entities are held in each batch. Before using this, verify that the query method, `Before` operator, and `Pageable` are supported by your actual adapter/version.

Each run is capped at 20 batches (10,000 entities in this example). If more expired data remains, the next scheduled run continues cleanup; this cap prevents one job from tying up the scheduler thread too long when there is a large backlog or expired items are added continuously.

With the Map adapter, limiting batch size does not necessarily mean scanning only 500 entries. Property queries may still scan the entire keyspace before limiting results. For large datasets, consider a secondary index on expiration time or an adapter/backend with native TTL and range queries.

## 6. Choosing Retention Policies by Data Semantics

Not every entity should expire by the same rule:

| Data Type | Common Policy | Notes |
|---|---|---|
| Session/ephemeral | Short TTL, renewed on activity | Delete on expiration; do not retain sessions indefinitely |
| Cache projection | TTL or size-based eviction | Can be rebuilt from the primary source |
| Task state | Keep until completion plus a retention grace window | Retain enough info for retries/auditing |
| Audit/history | Retain per business or legal requirements | Do not delete just to save heap; consider a durable store |
| Reference data | Long-lived or versioned updates | Can use a bounded cache |
| Temporary computation results | TTL and maximum size | Prevent unbounded entries per key |

Retention must be driven by data requirements. If data must be preserved for auditing or recovery, move it to a durable backend with suitable storage policies; do not use the Map heap as the sole store merely for fast access.

## 7. Batch Cleanup Without Adding GC Pressure

A single `findAll()` call on a large keyspace can allocate a collection holding many entities simultaneously. If DTOs, sorting, or response buffers are allocated afterward, peak heap can be significantly higher than the store's live set.

To reduce pressure during cleanup jobs:

- Process in batches sized to fit your heap budget.
- Delete each ID after confirming expiration.
- Do not retain all deleted results in a temporary audit collection.
- If the backend supports cursors, use iterators and close resources after processing.
- Avoid running multiple concurrent cleanup jobs against the same keyspace.
- Record metrics for processed count, duration, and errors to tune batch sizes.

Example using an iterator that must be closed properly:

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.util.CloseableIterator;
import org.springframework.stereotype.Component;

@Component
public class ExpiredProductScanner {

    private static final int BATCH_SIZE = 500;
    private static final int MAX_BATCHES_PER_RUN = 20;

    private final KeyValueTemplate template;

    public ExpiredProductScanner(KeyValueTemplate template) {
        this.template = template;
    }

    public void scanExpired() {
        Instant now = Instant.now();

        template.execute(adapter -> {
            for (int batch = 0; batch < MAX_BATCHES_PER_RUN; batch++) {
                List<Object> expiredIds = new ArrayList<>(BATCH_SIZE);

                try (CloseableIterator<Map.Entry<Object, Product>> iterator =
                         adapter.entries("products", Product.class)) {

                    while (iterator.hasNext()) {
                        Map.Entry<Object, Product> entry = iterator.next();
                        Product product = entry.getValue();

                        if (product.getExpiresAt().isBefore(now)
                                && expiredIds.size() < BATCH_SIZE) {
                            expiredIds.add(entry.getKey());
                        }
                    }
                }

                if (expiredIds.isEmpty()) {
                    return null;
                }

                expiredIds.forEach(id -> adapter.delete(id, "products"));
            }

            return null;
        });
    }
}
~~~

This code collects up to 500 IDs and deletes them only after closing the iterator, avoiding modifying the Map while iterating. Each loop iteration re-scans to fetch the next batch; this can incur multiple scans on a large Map. Use the exact `entries` overload provided by your project's API version. If the adapter returns an already materialized collection, try-with-resources does not turn it into streaming.

## 8. Understanding GC Pressure as the Live Set Grows

In the iterator example, `entries` is a `KeyValueAdapter` API accessed via `KeyValueTemplate.execute(adapter -> ...)`; the `entries(keyspace, type)` overload was introduced in Spring Data KeyValue 2.5. On older versions, use `entries(keyspace)` and handle value types according to the adapter contract. Collecting IDs and deleting after closing the iterator avoids mutating the Map structure mid-traversal. The scanner also caps work at 20 batches per invocation; if more expired data remains, the scheduler or caller invokes it again on the next run.

The JVM typically reclaims short-lived objects in the young generation. Objects surviving multiple cycles may be promoted to the old generation. When a Map retains entities for long periods, most of those objects become long-lived data; GC must maintain and scan this set.

Common symptoms include:

- Frequent Young GC caused by queries or mapping allocating many temporary objects.
- Old generation climbing steadily because entities/caches are not deleted.
- Longer pause times as heap nears capacity or live set grows large.
- After cleanup, used heap may fall post-GC while committed heap stays high for JVM reuse.
- If the live set approaches max heap, the application risks hitting `OutOfMemoryError`.

Do not look solely at GC counts. Distinguish GC coping with high temporary allocation churn from long-lived objects being retained unexpectedly. These two root causes require different fixes: reducing allocation churn versus shrinking the retained live set.

## 9. Never Use System.gc() as a Substitute for Lifecycle Management

Calling `System.gc()` does not guarantee the JVM will immediately run a full GC, nor does it guarantee memory will be returned to the OS. It is merely a hint; the JVM may ignore it or handle it according to collector policy.

Do not call `System.gc()` after every repository deletion. Doing so can cause major pauses without addressing the root cause if caches, static fields, or Maps still hold references to the objects.

Also never rely on finalizers for resource cleanup. Finalization has no reliable execution timing and is deprecated in modern JDKs. Resources such as connections, files, or iterators must be closed via try-with-resources or explicit lifecycle hooks; entity data must be deleted according to retention policies.

## 10. Bean Lifecycles and Application Shutdown

When the Spring context stops, singleton beans are released from the context, but resource closing must be explicit. If an adapter uses a remote client, connection pool, or executor, close them via `@PreDestroy`, `DisposableBean`, or lifecycle mechanisms supported by the client library.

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

`RemoteClient` here is an application-level abstraction. Closing the client frees associated connections and threads; it does not mean wiping backend data. For a Map store scoped to a single context, once no references remain to the adapter/store, heap data becomes eligible for reclamation. If the store is shared or intentionally persisted, do not call `clear()` just to "clean GC" on shutdown.

## 11. Diagnosing Retained Objects

When heap grows and fails to drop after a workload finishes, trace reference paths instead of immediately increasing heap:

1. Capture a heap dump in a representative state.
2. Open it with Eclipse MAT or an equivalent tool.
3. Inspect the dominator tree to find objects or collections holding large retained heaps.
4. Use Path to GC Roots to locate static fields, singletons, threads, `ThreadLocal`s, listeners, or caches holding references.
5. Check whether the Map adapter still holds entries; verify cleanup ran and keyspaces were deleted properly.
6. Compare heap dumps before and after cleanup to verify retained objects actually disappeared.

JFR is useful for finding allocation hotspots and GC timing. Heap dumps are useful for finding live objects and reference retention paths. The two tools answer different questions and do not replace each other.

If the dominator tree shows a cache dominating heap, fix the cache policy. If many entities remain held by the Map, inspect TTL/cleanup. If a `ThreadLocal` or task queue retains data, fix thread and task lifecycles. Only increase `-Xmx` after understanding the live set and confirming the new capacity meets legitimate demand.

## 12. Testing Lifecycles and Cleanup

Test expiration behavior at the service/repository level and verify both store data and related caches:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.time.temporal.ChronoUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductRetentionTest {

    @Autowired
    private ProductRepository products;

    @Autowired
    private ProductRetentionJob retentionJob;

    @Test
    void cleanupRemovesExpiredProductsAndKeepsActiveOnes() {
        Instant now = Instant.now();

        products.save(new Product(
            "expired-1",
            "Temporary",
            now.minus(1, ChronoUnit.HOURS)
        ));

        products.save(new Product(
            "active-1",
            "Current",
            now.plus(1, ChronoUnit.DAYS)
        ));

        retentionJob.removeExpiredProducts();

        assertThat(products.findById("expired-1")).isEmpty();
        assertThat(products.findById("active-1")).isPresent();
    }
}
~~~

In real tests, inject `ProductRepository` and `ProductRetentionJob` via constructor or Spring test context; you can inject a `Clock` instead of calling `Instant.now()` for deterministic time-based testing. Also verify:

- Running cleanup multiple times is idempotent and does not accidentally delete unexpired entities.
- A failing batch does not mark all data as cleaned.
- Caches and listeners do not retain objects after deletion.
- Jobs do not overlap unexpectedly.
- Iterators and remote resources are closed when exceptions occur.

## 13. Lifecycle and GC Management Checklist

- [ ] Valid retention duration is defined for each entity type.
- [ ] TTL, retention, or eviction policies exist for temporary data.
- [ ] Cache and queue sizes are bounded.
- [ ] `ThreadLocal` values are cleared in `finally`.
- [ ] Listeners/callbacks are unregistered at end of lifecycle.
- [ ] Large entity graphs are not held in static fields or singleton collections.
- [ ] Query results and iterators are released once done; `CloseableIterator` is closed.
- [ ] Cleanup runs in batches and avoids concurrent overlapping cleanup jobs.
- [ ] Allocation churn is distinguished from retained live set when investigating GC.
- [ ] Heap dumps / Path to GC Roots are used when objects are not reclaimed.
- [ ] Clients, pools, and executors are closed according to Spring bean lifecycles.
- [ ] `System.gc()`, finalizers, or soft references are not used as memory management policies.
- [ ] Audit-required data is not deleted merely to shrink heap; move it to a store with appropriate durability.

Effective memory management starts with data lifecycles and reference ownership. When every entity has a clear retention lifetime, caches and task queues are bounded, cleanup runs in batches, and resources close along proper lifecycles, GC operates over a controlled live set instead of wrestling with data retained indefinitely.

## References

- [Java Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/21/gctuning/)
- [Java Troubleshooting Guide — Memory Leaks](https://docs.oracle.com/en/java/javase/21/troubleshoot/troubleshooting-memory-leaks.html)
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/)
- [Spring Framework — Bean Lifecycle](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html)
- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
