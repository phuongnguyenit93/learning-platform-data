# TTL and Data Eviction: Additional Responsibilities Outside the Default Map Adapter

Spring Data KeyValue provides an abstraction to store, read, find, and delete entities by keyspace and ID. The default Map adapter keeps data in memory, but it does not natively provide a time-to-live (TTL) policy, an expiration cleanup scheduler, or capacity-based eviction. If an application needs data to expire automatically—such as temporary sessions, verification codes, or caches—this set of responsibilities must be added at the application layer, in a custom adapter, or by choosing a backend that supports TTL.

When designing TTL, distinguish three concepts: **logical expiration** (the entry is no longer valid), **physical deletion** (the entry is removed from the store), and **eviction** (removing entries under a memory-management policy). An entry can already be expired yet still occupy memory if it has not been physically deleted. Conversely, eviction can remove an entry before its TTL ends.

## 1. The Default Map Adapter Does Not Include TTL

`MapKeyValueAdapter` stores values by keyspace and ID in an in-memory Map structure. Basic KeyValue operations such as `put`, `get`, `contains`, and `delete` do not accept a TTL parameter. Therefore, simply saving an entity through a repository or `KeyValueTemplate` does not make the entry disappear after a period of time.

Example:

```java
repository.save(session);
```

This call stores the entity according to the current mapping. If the entity has an `expiresAt` field, that field is merely entity data; the Map adapter does not interpret it as a deletion timestamp. If the application calls `findById` after that timestamp, the entry may still be returned unless another layer checks expiration.

This is an important point when using Map for caching or temporary data: TTL must be enforced in a defined place, and every read path must follow the same policy.

## 2. Distinguishing TTL, Expiration, and Eviction

| Concept | Meaning | Example |
|---|---|---|
| TTL | The duration an entry is allowed to remain valid from a chosen starting point | A session has a 30-minute TTL after login. |
| Expiration | The point in time when an entry is no longer valid | `expiresAt` has been reached or passed. |
| Lazy expiration | Checks and removes an entry only when accessed | `get` encounters an expired entry, removes it, and returns not found. |
| Scheduled cleanup | A periodic task scans and deletes expired entries | Runs once per minute to reclaim memory. |
| Eviction | Removes entries based on another policy, usually to bound memory | Deletes least recently used entries when the cache exceeds capacity. |

TTL answers the question "how long is data still valid?". Eviction answers the question "when memory needs to be freed, which entry is removed?". A system may need both.

## 3. Defining a TTL Policy Before Implementation

Before writing code, define the rules:

- Does a default TTL apply to all entries or only certain keyspaces?
- Are per-entity TTL overrides allowed?
- Does TTL start from creation, last update, or last access?
- When updating an entity, is the expiration preserved or refreshed?
- Does a null TTL mean never expire or use the default TTL?
- Does a zero TTL mean expire immediately or unlimited?
- Is a negative TTL rejected or interpreted under another rule?
- Are expired entries deleted immediately on read or left for a cleanup task?

A simple, testable policy could be:

| Input | Example rule |
|---|---|
| Positive TTL | Expires after the specified duration. |
| Null TTL | Use the keyspace default TTL or never expire, depending on published configuration. |
| Zero TTL | Do not store the entry or treat the entry as expired immediately. |
| Negative TTL | Reject with `IllegalArgumentException`. |
| Update entry | Recompute `expiresAt` from the update timestamp if business rules require refreshing TTL. |

This is an application-chosen policy, not a built-in rule of `MapKeyValueAdapter`. Document the semantics clearly so services, tests, and other adapters share the same understanding.

## 4. Storing the Expiration Timestamp Alongside the Value

A common implementation is wrapping the value in an envelope that adds the expiration timestamp:

```java
import java.time.Instant;

final class ExpiringValue {

    private final Object value;
    private final Instant expiresAt;

    ExpiringValue(Object value, Instant expiresAt) {
        this.value = value;
        this.expiresAt = expiresAt;
    }

    Object value() {
        return value;
    }

    boolean isExpired(Instant now) {
        return expiresAt != null && !now.isBefore(expiresAt);
    }
}
```

`expiresAt == null` in the example means the entry does not expire. On write, compute the expiration timestamp from an injected `Clock`:

```java
Instant expiresAt = ttl == null
        ? null
        : clock.instant().plus(ttl);

ExpiringValue stored = new ExpiringValue(entity, expiresAt);
```

In a real implementation, validate the TTL before calling `plus`. Reject negative values if the policy forbids them; handle overflow or overly large durations according to clear rules.

The envelope is an internal detail of the custom store/adapter. If wrapping an existing `KeyValueAdapter`, the wrapper must store the envelope in the backend while returning the unwrapped entity payload for `get`, `delete`, and `getAllOf`. Never let `KeyValueTemplate` mistakenly receive `ExpiringValue` instead of the entity type expected by the mapping.

## 5. Locating Entries by Keyspace and ID

TTL metadata must be bound to the exact entry. Do not use a bare ID as the key if the same ID can appear across multiple keyspaces.

Example:

```text
(sessions, user-42)  -> value + expiresAt
(tokens, user-42)    -> value + expiresAt
```

The two entries above can have different TTLs. If a custom store manages its own Map, use a composite key containing both keyspace and ID:

```java
record StoreKey(String keyspace, Object id) {
}
```

This record is just an example for Java versions supporting records. For older Java versions, use an immutable class with corresponding `equals()` and `hashCode()`. If the ID is a custom object, ensure its equality and hash code remain stable for as long as it is used as a key.

## 6. Lazy Expiration on Read

Lazy expiration checks expiration directly in the read path. If an entry has expired, remove it and return not found:

```java
ExpiringValue entry = entries.get(key);

if (entry == null) {
    return null;
}

if (entry.isExpired(clock.instant())) {
    entries.remove(key, entry);
    return null;
}

return entry.value();
```

The key point is that `remove(key, entry)` only deletes if the current value is still the entry just checked. If another thread updated the key with a new envelope, the conditional remove will not accidentally delete the newer version.

`contains` must also obey TTL. You cannot simply call `Map.containsKey` and return `true`, because an expired entry may still physically exist. Similarly, `getAllOf`, queries, `count`, or listing operations must filter out expired entries if the application contract treats expired entries as nonexistent.

## 7. Scheduled Cleanup to Reclaim Memory

Lazy expiration only cleans up entries when they are accessed. An expired entry that is never read again can stay in the Map and continue consuming memory. A periodic cleanup task can scan and remove those entries.

Example with Spring scheduling:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class ExpiredEntryCleanup {

    private final TtlStore store;

    ExpiredEntryCleanup(TtlStore store) {
        this.store = store;
    }

    @Scheduled(fixedDelay = 60_000L)
    public void cleanup() {
        store.purgeExpired();
    }
}
```

The application must enable scheduling with `@EnableScheduling` in the appropriate configuration. `TtlStore.purgeExpired()` is an application-implemented API; Spring Data KeyValue does not provide this method on the default Map adapter.

A scan pass can use `computeIfPresent` to check and remove the current value by key:

```java
entries.forEach((key, current) ->
        entries.computeIfPresent(key, (ignored, latest) ->
                latest.isExpired(clock.instant()) ? null : latest
        )
);
```

With `ConcurrentHashMap`, `computeIfPresent` performs an atomic per-key update. If the entry is replaced before the callback runs, the callback checks the current `latest`, avoiding a deletion decision based on a stale object. For other stores, use the corresponding synchronization primitive.

Scheduled cleanup helps reclaim memory, but it should not be the sole mechanism protecting validity. A request can arrive right before the next scan pass; therefore, the read path still needs to check TTL.

## 8. Integrating TTL into a Custom KeyValueAdapter

There are two common design approaches:

**Custom adapter owning a TTL store:** implement `KeyValueAdapter` directly and store envelopes rather than raw entities. `put` calculates the expiration timestamp; `get` and `contains` exclude expired entries; `delete` returns the payload per contract; `getAllOf` returns only valid payloads; `deleteAllOf`, `clear`, and `destroy` manage the store scope properly.

**Decorator wrapping an existing adapter:** accept a delegate `KeyValueAdapter`, wrap the payload before calling the delegate, and unwrap on read. The decorator must consistently handle every method that can expose entries, including keyspace-level listing and deletion operations. Wrapping only `get` while ignoring `getAllOf` can allow queries to still return expired entities.

Flow diagram:

```mermaid
flowchart TD
    A[Repository or KeyValueTemplate] --> B[TTL-aware adapter]
    B --> C{Operation}
    C -->|put| D[Compute expiresAt and wrap payload]
    D --> E[Backing adapter/store]
    C -->|get or contains| F[Read envelope]
    F --> G{Expired?}
    G -->|Yes| H[Conditionally remove and report not found]
    G -->|No| I[Return payload or true]
    C -->|getAllOf| J[Filter expired and unwrap]
    C -->|delete| K[Remove envelope and return payload]
```

`KeyValueAdapter` method signatures and supporting methods can vary across Spring Data KeyValue versions. When writing a real adapter, check the exact interface for your project's version and implement the full contract, not just the four illustrative operations.

## 9. Per-Keyspace and Per-Entity TTL

Not every data type needs the same TTL:

| Keyspace | Example policy | Reason |
|---|---|---|
| `sessions` | 30 minutes of inactivity | Limit session lifetime. |
| `verification-codes` | 5 minutes | Verification codes are only valid briefly. |
| `cache-products` | 10 minutes | Refresh cached data periodically. |
| `reference-data` | No TTL or long TTL | Data changes infrequently and has its own update source. |

You can define a `TtlPolicy` that takes the keyspace, entity type, or metadata to determine TTL. Avoid scattering duration numbers across many services because the policy becomes hard to govern and change.

If TTL varies per entity, store `expiresAt` in the envelope or separate metadata. Avoid changing a keyspace's default TTL and inadvertently applying the new policy to old entries if that is not desired.

## 10. Fixed TTL and Sliding TTL

Two common expiration renewal patterns:

- **Fixed TTL:** expiration is calculated at creation or update. Reads do not change `expiresAt`.
- **Sliding TTL:** on each valid access, expiration is extended by an interval.

For example, a session with a 30-minute sliding TTL: each valid request updates the expiration timestamp to `now + 30 minutes`. This suits keeping sessions alive while a user is active, though it can allow a session to live very long if used continuously.

With fixed TTL, a verification token usually expires strictly from its issuance time regardless of how many times it is read. For cached data, fixed versus sliding depends on access patterns and refresh costs.

If sliding TTL is updated on read, protect the read-then-extend operation against races with cleanup. Use an atomic per-key update or equivalent backend primitive; avoid reading an old envelope and overwriting a newer envelope just extended by another thread.

## 11. Clock, Precision, and Time Testing

Injecting `java.time.Clock` decouples code from the system clock directly and makes tests deterministic:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

Instant expiresAt = clock.instant().plus(Duration.ofMinutes(5));
boolean expired = !clock.instant().isBefore(expiresAt);
```

This comparison treats an entry as expired at the exact instant `now == expiresAt`. Keep this boundary rule consistent across code and tests.

For TTLs that live strictly within a single process, measuring elapsed time with `System.nanoTime()` has the advantage of being unaffected by backward or forward system clock adjustments. However, nano time values are meaningful only within the same process and cannot be saved as timestamps for recovery after a restart.

If expiration timestamps must be stored in a durable backend or shared across multiple instances, use timestamps from a unified time source and account for clock skew across nodes. Do not compare timestamps from different machines without defining a time-synchronization policy.

## 12. Concurrency and Race Conditions on Expiration

TTL introduces races among read requests, update requests, and cleanup tasks:

1. Thread A reads an old entry and sees it is about to expire.
2. Thread B updates the same ID, creating a new envelope with a new TTL.
3. Thread A proceeds to delete the entry based on the stale check.

If Thread A calls unconditional `remove(key)`, it can delete Thread B's newly updated entry. Use a conditional remove (`remove(key, oldEntry)`) or an atomic per-key operation so only the inspected version is removed.

Other requirements to consider:

- `contains` must not return `true` for expired entries.
- `getAllOf` and queries must not expose expired entries.
- Cleanup should not hold a lock on the entire store for too long.
- Sliding TTL must renew using an atomic operation.
- Multiple instances do not share an in-heap Map; each instance may have its own TTL state.
- `ConcurrentHashMap` protects individual structural operations, not multi-step transactions or mutable fields inside values.

## 13. TTL Does Not Replace Capacity-Based Eviction

A cache with TTL can still grow memory substantially if new entry creation is high and cleanup cannot keep up. TTL only bounds lifetime by time; it sets no hard cap on entry count or byte capacity.

If memory limits are required, add an eviction policy such as:

- **Maximum size:** limits the number of entries.
- **Maximum weight:** limits total estimated weight/size.
- **LRU:** prioritizes removing the least recently accessed entries.
- **LFU:** prioritizes removing the least frequently accessed entries.

When combining TTL and eviction, an entry can be removed due to expiration or capacity pressure. The read API should represent both as "no longer in cache", while operational metrics should distinguish the cause to make tuning easier.

Avoid hand-rolling an LRU with a plain `HashMap` when concurrent access exists. Use a battle-tested cache library or backend with built-in eviction when high performance and reliability are required.

## 14. Lifecycle of Cleanup Tasks

If using `@Scheduled`, Spring manages the schedule alongside the context lifecycle. When the context closes normally, container-managed schedulers are stopped according to bean configuration. If creating a `ScheduledExecutorService` manually, the adapter or service must explicitly own that executor and shut it down in an appropriate lifecycle callback.

Do not create a new scheduler on every service invocation. A single long-lived scheduler for the store is easier to manage, but it must avoid retaining references to a closed context or continuing cleanup on an unused store.

If multiple applications or instances access an out-of-process backend, decide whether cleanup runs on one node or many nodes. For backends with native TTL, letting the backend enforce expiration is usually simpler and more consistent than having every instance scan data.

## 15. Testing TTL Without Thread.sleep

Avoid `Thread.sleep` to wait for TTL expiration in unit tests. It makes tests slow, scheduler-dependent, and flaky. Inject a controllable clock and advance time immediately in the test.

Example test idea:

```java
@Test
void expiredEntryIsNotReturned() {
    MutableClock clock = new MutableClock(
            Instant.parse("2026-01-01T10:00:00Z"),
            ZoneOffset.UTC
    );
    TtlStore store = new TtlStore(clock);

    store.put("sessions", "s-1", "payload", Duration.ofMinutes(5));
    assertEquals("payload", store.get("sessions", "s-1"));

    clock.advance(Duration.ofMinutes(6));

    assertNull(store.get("sessions", "s-1"));
    assertFalse(store.contains("sessions", "s-1"));
}
```

`MutableClock` is a project-written test fixture extending `Clock` that allows advancing the current `Instant`. `TtlStore` is also a custom component in the example, not a built-in Spring Data KeyValue class.

Cases that should be covered:

1. Entries before expiration are still readable.
2. Entries expired right at `expiresAt` are no longer returned.
3. `contains` does not report expired entries.
4. `getAllOf` and queries do not return expired entries.
5. Cleanup removes expired entries while keeping valid entries.
6. Updates set a new TTL according to the chosen policy.
7. Cleanup does not accidentally delete newly updated entries.
8. Zero, negative, and null TTLs follow the policy.
9. Closing the context stops scheduled cleanup.
10. A new adapter with a new store does not recover old entries.

## 16. Observability and Operations

TTL requires metrics to detect when cleanup falls behind data volume:

- Current entry count per keyspace.
- Number of expired entries detected on read.
- Number of entries deleted by scheduled cleanup.
- Duration of a cleanup pass.
- Number of entries evicted due to capacity limits.
- Cache miss rate due to expiration versus normal misses.

Logs should record the keyspace, operation type, and eviction/removal reason when investigation is needed; avoid logging sensitive payloads or raw tokens. For sessions or verification codes, TTL does not replace authentication, authorization, one-time use, or token revocation.

## 17. Common Misconceptions

| Misconception | Reality | How to handle |
|---|---|---|
| Having `expiresAt` makes Map auto-delete entries | The field is just data; the default adapter does not read it | Enforce TTL in a service or custom adapter. |
| TTL means immediate physical deletion | Entries may simply be considered expired until read/cleanup | Combine lazy expiration and scheduled cleanup. |
| Checking TTL only in `get` is enough | Queries, `contains`, `count`, or `getAllOf` can still expose expired entries | Apply the same policy across every read path. |
| TTL also limits cache capacity | TTL limits lifetime, not entry count | Add maximum size/weight and an eviction policy. |
| `destroy()` makes Map data durable | Destroy is lifecycle cleanup, not persistence | Use a durable backend if persistence across restarts is needed. |
| `remove(key)` is always safe during cleanup | It can accidentally delete a newly updated value | Use conditional/atomic remove. |
| `Thread.sleep` is a good way to test TTL | Tests become slow and dependent on wall-clock time | Use a controllable `Clock`. |

## 18. Exercises and Checklist

**Exercise 1 — Basic TTL:** create `ExpiringValue` and a store supporting put/get/contains/delete. Clearly define semantics for null, zero, and negative TTLs.

**Exercise 2 — Lazy expiration:** read an entry after its expiration timestamp; verify the store returns not found and deletes the exact stale envelope.

**Exercise 3 — Scheduled cleanup:** add `purgeExpired`, invoke it directly in a test, and verify non-expired entries are retained.

**Exercise 4 — Keyspaces:** store two entries with the same ID in `sessions` and `tokens` with different TTLs; verify expiration in one keyspace does not affect the other.

**Exercise 5 — Race condition:** simulate cleanup racing with an update; verify conditional remove does not delete the new entry.

**Exercise 6 — Eviction:** add a maximum size and an LRU or LFU policy; distinguish eviction metrics from expiration metrics.

**Exercise 7 — Restart:** create a new adapter with a new backing store and verify old data is lost; then compare with a persistent backend having native TTL if available.

- [ ] I understand the default Map adapter does not provide TTL on its own.
- [ ] I distinguish TTL, expiration, physical cleanup, and eviction.
- [ ] I define policies for null, zero, negative TTLs, and updates.
- [ ] I associate expiration with the exact keyspace and ID pair.
- [ ] I apply TTL consistently across get, contains, and listing/query operations.
- [ ] I use conditional remove to avoid accidentally deleting new entries.
- [ ] I have lazy expiration and an appropriate cleanup strategy.
- [ ] I understand TTL does not replace capacity limits or persistence.
- [ ] I test time using a controllable clock instead of sleep.

TTL and eviction are additional responsibilities that the application must design when using the default Map adapter. Clearly define expiration timing, where policy is enforced, and how entries are reclaimed; apply them consistently across all read paths; and protect cleanup against concurrent updates. If requirements demand native TTL, memory bounds, or data surviving process restarts, choose a dedicated backend/cache with those guarantees instead of expecting Map to provide them out of the box.

## References

- [Spring Data KeyValue — MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data KeyValue — KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Framework — Scheduling Tasks](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)