# Comparing expiration, cleanup mechanisms, and write policies

Spring Session provides the same `SessionRepository` model for Servlet applications, yet each repository applies expiration, data cleanup, and change persistence differently. Redis can use TTL and keyspace notifications; JDBC and MongoDB typically rely on expiration timestamps plus cleanup tasks; Hazelcast can use entry TTLs in `IMap`; and `MapSessionRepository` does not supply cleanup infrastructure on its own.

Beyond expiration, the application must also choose how modified attributes are tracked (`SaveMode`) and when changes are pushed to the store (`FlushMode`). These two policies affect write counts, data visibility across requests, and overwrite risks when concurrent requests update the same session.

## 1. Three concepts to keep separate

When comparing repositories, distinguish three behavioral layers:

1. **Logical session expiration:** determines when a session is no longer accepted for new requests.
2. **Physical data cleanup:** determines when expired records or keys are deleted from the backing store.
3. **Write policy:** determines which attributes are saved and when changes are persisted to the store.

These three layers are related but not identical. A session may be logically expired while its record still lingers in the database or Redis for a while. An attribute may have been changed in request memory without yet being written to the store if the repository uses `ON_SAVE` mode.

For example, a session has a 30-minute timeout. After 30 minutes of inactivity, the next request must not restore that session. However, the cleanup task might only run once a minute, or Redis might emit the expiration notification later. That physical cleanup delay does not mean the session remains authenticated.

## 2. How is Session expiration calculated?

A `Session` typically holds these timing properties:

- `creationTime`: when the session was created.
- `lastAccessedTime`: the last time it was accessed.
- `maxInactiveInterval`: maximum inactivity interval before the session expires.

You can think of the expiration timestamp as:

```text
expirationTime = lastAccessedTime + maxInactiveInterval
```

When a request uses the session, the last accessed time is updated according to the repository's processing lifecycle. If no new request arrives before the expiration time, the session becomes invalid.

The `SessionRepository.findById(id)` API is responsible for never returning an expired session. Application code must not simply check whether a key or database row still exists in the store and conclude the session is still valid.

The default timeout is commonly 30 minutes across many Spring Session configurations, though applications should set timeouts based on business requirements and verify the default in their specific version. Sessions with negative or unlimited timeouts can produce very long-lived data depending on the repository; avoid infinite lifetimes unless a dedicated revocation and cleanup policy exists.

## 3. Logical expiration differs from data deletion time

Logical expiration answers the question: "Can this request still use the session?". Cleanup answers the question: "When does the store reclaim old records to free resources?".

| Scenario | Session still valid? | Physical data deleted? |
|---|---|---|
| Before expiration time | Yes | No |
| Expired, cleanup has not run yet | No | Possibly not yet |
| Cleanup has deleted the record | No | Yes |
| Client still sends an old cookie or ID | No if the repository determines it expired | Cookie may still exist on the client |

A lingering cookie does not revive a session. Similarly, keeping a record in the store briefly to support event processing does not mean `findById` should return an expired session.

This is a critical principle when designing logout, concurrent session limits, and security tests: authentication state must depend on the repository and timeout policy, not on whether physical data has been purged yet.

## 4. Comparing expiration management across repositories

Common repositories implement this differently:

| Repository | Expiration and cleanup mechanism | Data writes |
|---|---|---|
| `MapSessionRepository` | Checks expiration on access; provides no built-in general cleanup infrastructure | Stores objects in a Map; persistence depends on repository calls |
| `RedisSessionRepository` | Uses Redis TTL on session keys; lacks principal index and the indexed repository's cleanup cron | Supports `SaveMode` and `FlushMode` |
| `RedisIndexedSessionRepository` | TTL, expiration keys, keyspace notifications, and periodic cleanup task | Supports `SaveMode` and `FlushMode` |
| `JdbcIndexedSessionRepository` | Stores expiration timestamps in the database; cleanup task deletes expired rows | Supports `SaveMode` and `FlushMode` |
| `MongoIndexedSessionRepository` | Stores expiration timestamps and runs periodic cleanup | Uses converters and repository operations; do not assume identical `SaveMode`/`FlushMode` options to Redis/JDBC |
| `HazelcastIndexedSessionRepository` | Uses TTL on Hazelcast `IMap` entries | Supports `SaveMode` and `FlushMode` |

This table provides architectural orientation. APIs, configuration properties, and internal details vary by Spring Session, Spring Boot, and data module versions. Inspect Javadoc and configuration metadata for your actual dependencies before applying them.

## 5. MapSessionRepository: expiration does not imply automatic cleanup

`MapSessionRepository` stores sessions in an application-supplied `Map`, commonly a `ConcurrentHashMap`. It is useful for tests, simple demos, or cases where the application supplies an appropriate distributed Map.

Note that `@EnableSpringHttpSession` does not automatically create general expiration infrastructure for an arbitrary repository. With a Map repository, the application must define its own expired-session cleanup if it wants to prevent stale entries from consuming memory.

Example creating an in-memory repository:

```java
@Bean
MapSessionRepository sessionRepository() {
    return new MapSessionRepository(new ConcurrentHashMap<>());
}
```

A custom cleanup task must:
- Determine expiration time from session metadata.
- Delete the session only if it is still expired at check time.
- Avoid accidentally deleting a session just renewed by another request.
- Cap the number of entries processed per pass so it does not block requests.
- Be tested when concurrent requests update sessions.

An in-memory Map inside each JVM does not share data across instances. Using a `ConcurrentHashMap` per machine creates isolated session stores; sharing requires a distributed Map implementation with carefully verified TTL, consistency, and event behavior.

## 6. Redis: TTL and expiration notifications

Redis repositories leverage key TTL. When a session is saved, Spring Session sets an expiration based on `maxInactiveInterval`. Redis is responsible for removing the key once TTL expires.

With `RedisIndexedSessionRepository`, the expiration mechanism is more involved because the repository must retain data long enough to handle expiration events and maintain indexes. The repository uses a dedicated expiration key and may retain the session hash briefly beyond logical expiration. When the expiration key expires or is deleted, keyspace notifications allow the repository to publish session termination events.

Redis does not guarantee every expired notification fires at the exact instant TTL hits 0. Therefore, the indexed repository also tracks expiration buckets and runs a cleanup task to touch due keys. Accessing the key prompts Redis to check TTL and delete it when genuinely expired; the repository avoids deleting the session hash based on mappings that could already be stale.

With a non-indexed Redis repository, do not assume principal indexing, cleanup cron, or the same event set as the indexed repository. Choose the implementation based on needed features, not just because both store sessions in Redis.

## 7. JDBC: expiration timestamp and cleanup query

`JdbcIndexedSessionRepository` stores sessions and attributes in relational tables. Session rows carry an expiration timestamp or sufficient metadata to compute it. When looking up a session by ID, the repository does not return expired sessions.

A periodic cleanup task executes queries to delete expired sessions and related attributes. In common configurations, the default cleanup cron runs every minute; applications can customize the schedule via `cleanupCron` or the corresponding Spring Boot property.

Example Boot configuration:

```yaml
spring:
  session:
    timeout: 30m
    jdbc:
      cleanup-cron: "0 * * * * *"
      flush-mode: on-save
      save-mode: on-set-attribute
```

Cleanup queries generate read/write load on the database. If many sessions expire simultaneously, monitor query duration, indexes on the expiration column, and lock contention. Ensure proper indexes match the cleanup query to prevent full table scans as data grows.

Do not confuse cleanup cron with timeout. Increasing the cleanup interval only keeps expired rows physically longer; it does not extend session validity as long as the repository checks expiration properly.

## 8. MongoDB: expiration timestamp and cleanup task

`MongoIndexedSessionRepository` stores sessions in a MongoDB collection and supports indexing for principal lookups. The repository persists expiration metadata and is responsible for purging expired sessions; API documentation for common versions describes cleanup running every minute.

The repository's cleanup mechanism must be distinguished from an application-created TTL index. Do not add custom TTL indexes or delete documents manually without understanding the data layout and event behavior of your version. A MongoDB TTL index can delete documents independently of Spring Session's event logic, causing the application to miss session-destroyed events if the repository expects to read the document before publishing the event.

Spring Session MongoDB supports converters for session attributes, such as Java Serialization or Jackson-based converters. Converter changes must stay compatible with active sessions. Cleaning up expired documents does not fix deserialization failures on older active sessions.

When choosing MongoDB, check your `spring-session-data-mongodb` (or extension) version, cleanup policy, collection indexes, and how events are emitted in that exact release.

## 9. Hazelcast: TTL on IMap entries

`HazelcastIndexedSessionRepository` stores sessions in a distributed `IMap`. Hazelcast supports per-entry TTL; the repository updates entries with the appropriate lifetime when sessions are saved. Entries past their lifetime are evicted by Hazelcast according to the map's mechanism.

This differs from JDBC, where cleanup is a periodic database query, and from indexed Redis, where keyspace notifications plus expiration buckets support events.

If using `MapStore` for Hazelcast map persistence, check reload behavior. Reloading an entry from `MapStore` can trigger session-created listeners again; if the map's default TTL is applied on reload, sessions could lose their original TTL. Verify this behavior before using `MapStore` for session data.

The Hazelcast repository also supports `SaveMode` and `FlushMode`. Thus, beyond `IMap` TTL, select change-tracking and write modes matching your cluster's load.

## 10. SaveMode: choosing which attributes get written

`SaveMode` controls how the repository tracks session attributes that need persisting. Common modes:

| Mode | Behavior | Impact |
|---|---|---|
| `ON_SET_ATTRIBUTE` | Saves only attributes modified via `setAttribute` or mutations recognized by the repository | Fewer writes, reduces risk of overwriting unrelated attributes |
| `ON_GET_ATTRIBUTE` | Like `ON_SET_ATTRIBUTE`, plus attributes read via `getAttribute` | Useful when retrieving an object and mutating it in place, though it may rewrite read-only attributes |
| `ALWAYS` | Saves all session attributes whenever saving the session | Easy to guarantee all attributes are written, but increases I/O and overwrite risks during concurrent requests |

The common default for Redis, JDBC, and Hazelcast is `ON_SET_ATTRIBUTE`. This mode fits explicit session updates well:

```java
CartState cart = (CartState) session.getAttribute("cart");
CartState updated = cart.add(productId);
session.setAttribute("cart", updated);
```

If the application fetches a mutable object and mutates it directly without calling `setAttribute`:

```java
CartState cart = (CartState) session.getAttribute("cart");
cart.add(productId); // Does not call session.setAttribute("cart", cart)
```

then `ON_SET_ATTRIBUTE` may fail to detect that the attribute needs saving. Use immutable objects and call `setAttribute` again, or consider `ON_GET_ATTRIBUTE` if code relies on mutable objects. `ALWAYS` incurs higher write cost and should not be used as a blanket fix for serialization issues.

## 11. FlushMode: write on save or write immediately?

`FlushMode` controls when session changes are pushed to the backing store:

| Mode | Behavior | Advantages | Trade-offs |
|---|---|---|---|
| `ON_SAVE` | Writes when `SessionRepository.save(session)` is invoked; in web requests, typically near response commit | Batches changes and reduces store round-trips | Other requests may not see updates until save occurs |
| `IMMEDIATE` | Writes changes to the store as soon as possible, e.g., upon session creation or attribute set | Data becomes visible earlier across requests | Increases write count and I/O cost; may persist intermediate states |

`ON_SAVE` is the common default for Redis, JDBC, and Hazelcast. In standard requests, the repository filter saves the session at the end of the request lifecycle before committing the response.

`IMMEDIATE` can help when a flow needs changes visible early in the session store, but it does not turn multiple attribute updates into an atomic business transaction. A request could persist partial updates and then fail on a later step.

## 12. How SaveMode and FlushMode work together

The two modes answer different questions:

- `SaveMode` answers: which attributes are considered dirty and need saving?
- `FlushMode` answers: when are those changes written to the store?

For example, `ON_SET_ATTRIBUTE` combined with `ON_SAVE` means the repository tracks explicitly modified attributes and writes those changes when the session is saved.

`ALWAYS` combined with `IMMEDIATE` can generate substantially more writes: every attribute may be rewritten, and updates are pushed to the store eagerly. This configuration can spike Redis/database load and heighten the risk of parallel requests overwriting updates just written by another request.

A practical approach is starting with the defaults and changing them only for specific cases reproduced by tests and backed by measurements.

## 13. Write policies and concurrent requests

Two requests can read the same session on two different instances. Each request holds its own in-memory session copy. When both write back to the store, completion order may differ from start order.

Example:
1. Request A reads attribute `cart` with two items.
2. Request B also reads the same value.
3. A adds item X and writes the session.
4. B adds item Y based on its stale copy and writes the session.
5. If B writes later and saves all old attributes, update X can be lost.

`ON_SET_ATTRIBUTE` helps avoid overwriting attributes untouched by a request. `ALWAYS` increases the risk of overwriting with stale data. However, even when saving only deltas, two requests modifying the same attribute can still conflict.

`SaveMode` and `FlushMode` are not distributed locks, optimistic locking, or serializable transactions. For balances, inventory, payment state, or heavily contended carts, store data in a business repository using appropriate transactions/locking. Sessions should only hold transient context or reference IDs.

## 14. Configuring SaveMode, FlushMode, and cleanup

With indexed Redis, annotation configuration can specify all three:

```java
@Configuration(proxyBeanMethods = false)
@EnableRedisIndexedHttpSession(
        maxInactiveIntervalInSeconds = 1800,
        cleanupCron = "0 * * * * *",
        saveMode = SaveMode.ON_SET_ATTRIBUTE,
        flushMode = FlushMode.ON_SAVE
)
class RedisSessionConfiguration {
}
```

With JDBC:

```java
@Configuration(proxyBeanMethods = false)
@EnableJdbcHttpSession(
        maxInactiveIntervalInSeconds = 1800,
        cleanupCron = "0 * * * * *",
        saveMode = SaveMode.ON_SET_ATTRIBUTE,
        flushMode = FlushMode.ON_SAVE
)
class JdbcSessionConfiguration {
}
```

When using Spring Boot auto-configuration, properties typically take the form:

```yaml
spring:
  session:
    jdbc:
      cleanup-cron: "0 * * * * *"
      save-mode: on-set-attribute
      flush-mode: on-save
```

With Redis, prefixes and repository properties depend on the Spring Boot version; newer Boot lines may use `spring.session.data.redis.*`, whereas earlier lines used different prefixes. Check configuration metadata for your running version. `cleanup-cron` applies only to the indexed Redis repository in Boot versions that explicitly document that condition.

Not every repository exposes the same set of options. Mongo converters and cleanup have their own configuration; Map repositories require applications to manage expiration themselves; do not apply Redis/JDBC properties to them.

## 15. Cleanup scheduling in multi-instance systems

With indexed Redis, JDBC, and Mongo repositories, the cleanup task is typically registered inside the application's `ApplicationContext`. When deploying multiple replicas, each instance may run its own cleanup schedule. Never assume only a single node in the cluster performs cleanup.

Potential impacts include:
- Multiple nodes scanning expired sessions simultaneously.
- Increased queries or Redis commands when scaling out.
- Cleanup tasks competing for resources with normal request traffic.
- Events or callbacks being emitted per repository/node scope rather than automatically acting as an exactly-once cluster broadcast.

Repositories must safely handle multiple nodes observing the same expired session. Business listeners should still remain idempotent because events may arrive late or be delivered to multiple subscribers depending on the store's mechanism.

If a side effect must execute exactly once, such as issuing an invoice or sending a financial alert, never rely on session cleanup events as the guarantee. Use an outbox, message broker, unique key, or business idempotency key.

## 16. Choosing policies by application type

| Need | Initial selection direction |
|---|---|
| Small app, testing, or demo | `MapSessionRepository` with self-managed cleanup if needed |
| Multiple instances, lookup by session ID, automatic TTL desired | Basic Redis repository |
| Need principal lookups and expiration event handling | Indexed Redis with configured keyspace notifications and cleanup |
| Well-operated relational database, SQL/migrations preferred | Indexed JDBC with properly indexed cleanup queries |
| MongoDB infrastructure needing an indexed repository | Indexed Mongo with tested converters and cleanup |
| Existing Hazelcast cluster needing sessions in IMap | Indexed Hazelcast with entry TTL and clear MapStore policy |

Do not choose a repository solely because it has automatic cleanup. Also weigh:
- Session volume and attribute sizes.
- Read/write frequency.
- Principal lookup needs.
- Session event requirements.
- Cleanup load on the datastore.
- Availability, backups, and failover.
- Serializer compatibility during rolling deployments.
- How urgently session updates must appear within or across requests.

## 17. Testing expiration, cleanup, and write policies

A solid test suite separates three groups.

**Testing expiration**
1. Create a session with a short timeout.
2. Read it before expiration and confirm it remains valid.
3. Leave it idle past the timeout.
4. Call `findById` and confirm the repository does not return the expired session.
5. Confirm a lingering client cookie does not revive the session.

**Testing cleanup**
1. Create multiple sessions with different lifetimes.
2. Wait for the cleanup task or datastore TTL to run.
3. Verify expired records are purged according to the repository's mechanism.
4. Confirm non-expired sessions are not deleted.
5. For indexed Redis, test keyspace notifications and events.
6. For JDBC/Mongo, inspect cleanup queries and matching indexes.
7. For Map, confirm the application-managed cleanup task actually executes.

**Testing write policies**
1. Update an attribute via `setAttribute` and confirm it persists.
2. Read a mutable object and mutate it in place; verify the difference between `ON_SET_ATTRIBUTE` and `ON_GET_ATTRIBUTE`.
3. Compare write counts between `ON_SAVE` and `IMMEDIATE` using metrics or an appropriate spy.
4. Send two concurrent requests updating different attributes.
5. Send two concurrent requests updating the same attribute and verify the application has a clear conflict policy.
6. Run tests against a real repository or Testcontainers; mocks do not faithfully simulate datastore TTL, transactions, and cleanup.

Avoid fixed `Thread.sleep` calls right on expiration boundaries when Awaitility or bounded polling can be used. Tests should fail clearly if cleanup/events do not appear within the expected window.

## 18. Observability and troubleshooting

Metrics to track:
- Active session count and average session size.
- Session expiration count over time.
- Cleanup execution duration and deleted record counts.
- Redis command rate, key TTLs, and keyspace notification latency.
- JDBC query latency, cleaned-up row counts, lock waits, and connection pools.
- Mongo cleanup duration, query plans, and index usage.
- Hazelcast map size, eviction/expiration counts, and MapStore reloads.
- Serialization/deserialization errors when reading sessions.
- Listener errors and event processing duration.

When users are logged out early, check timeout settings, last accessed timestamps, session configurations across instances, and clock synchronization. When stale data lingers, check cleanup tasks, keyspace notifications, or cleanup queries. When attributes disappear, check `SaveMode`, `FlushMode`, and concurrent requests.

Do not increase cleanup frequency to fix timeout bugs; do not switch to `ALWAYS` just to paper over mutable object bugs without understanding overwrite risks; do not switch to `IMMEDIATE` just to make data visible earlier to other requests without evaluating I/O cost and consistency.

## 19. Safe selection workflow

Before changing repositories or write policies:

1. Identify the repository type and running Spring Session version.
2. Document business timeouts and when sessions must be rejected.
3. Define physical cleanup and event requirements; do not equate them with timeout.
4. Choose `SaveMode` matching how application code mutates attributes.
5. Choose `FlushMode` matching latency and write-cost requirements.
6. Test concurrent requests, especially when modifying the same attribute.
7. Test cleanup against a real datastore.
8. Synchronize configuration across all instances.
9. Monitor post-deployment metrics and keep a rollback path to the prior configuration.

## 20. Selection conclusion

Expiration determines when a session becomes invalid; cleanup determines when expired data is reclaimed from the store; `SaveMode` and `FlushMode` determine the scope and timing of persisted updates. Redis, JDBC, MongoDB, Hazelcast, and Map implement these layers using distinct mechanisms, so no single cron schedule or write policy fits every repository alike.

Start with the defaults—`ON_SET_ATTRIBUTE` paired with `ON_SAVE` when supported by the repository—set explicit timeouts, and rely on the store's native cleanup mechanism. Change policies only after reproducing a concrete issue in tests and verifying improvements with metrics. For business data needing strong consistency, use dedicated transactions and synchronization mechanisms; a session repository is neither a distributed lock manager nor a transactional business database.
