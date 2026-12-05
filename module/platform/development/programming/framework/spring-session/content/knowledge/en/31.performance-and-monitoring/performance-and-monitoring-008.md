# Oversized Sessions, Frequent Writes, and Resource Limits

Spring Session allows multiple instances to share session state via Redis, JDBC, or another repository. When a session holds too much data or is updated on nearly every request, the cost goes beyond a single write. The application must read, deserialize, mutate, serialize, and transmit data across the network or database; the repository must also maintain TTLs, indexes, and metadata. As session counts grow, these costs compound into pressure on memory, CPU, connection pools, I/O, and request latency.

Good design starts by keeping sessions small and storing the right kind of state in the right system. A session usually only needs the principal/security context, a few UI preferences, and IDs referencing business data. Large shopping carts, long form contents, result lists, uploaded files, high-frequency counters, or critical workflow state should live in an appropriate store. This lesson explains how to identify write amplification, choose Spring Session save modes, enforce size limits, and load-test at realistic scale.

## 1. Why do oversized sessions slow down the system?

A session accessed across many requests can incur costs across multiple layers:

1. A cookie or header carries the session ID to the application.
2. The repository looks up the session record in Redis/JDBC.
3. The serializer converts stored data into JVM objects.
4. Controllers/filters read and mutate attributes.
5. The repository detects changes and serializes data to be saved.
6. Redis/JDBC receives write commands, updating expiration and indexes.
7. The response may emit cookies or update session metadata.

As payloads grow, deserialization/serialization and data transfer consume CPU, heap, and bandwidth. With JDBC, attribute columns may hold large binary payloads, increasing I/O, table size, backups, and transaction duration. With Redis, each session consumes RAM along with key, object, index, and replication overhead.

A 10 KB session written once per minute has a very different cost profile from a 500 KB session written on every request. Measure both payload size and write frequency, not just session count.

## 2. The session is not the place for all application state

A session has a client-bound lifecycle and is typically loaded on many requests. It suits small data needed to continue the user experience:

- Principal or authentication details managed by Spring Security.
- Locale, theme, or small UI preferences.
- ID of a cart, draft, or workflow.
- Short-lived UI flow flags.
- A few navigation values needed across requests.

Do not store full:

- Hibernate/JPA entity graphs with lazy relationships, proxies, or circular references.
- Unbounded product lists, search results, or transaction histories.
- File contents, images, large byte arrays, or upload data.
- Request/response objects, InputStreams, connections, or objects tied to open resources.
- Application caches, large reference datasets, or copies of business tables.
- High-frequency counters requiring concurrent accuracy.

Instead of storing a full Order, store `orderId` and load the latest state from the business service. Instead of storing an entire Cart, store `cartId` and let `CartService` read/write rows in the database. This avoids serializing a massive object on every request and keeps the authoritative data source in one place.

## 3. Estimating a session size budget

Set a payload budget per application and measure against serialized data. In-heap object size does not equal stored byte size: serializers can add metadata, class names, map structures, encoding, and overhead.

One way to estimate storage load:

~~~text
Approximate session data capacity
  = active sessions
    x average serialized size
    + key/index/metadata overhead
    + replication and operational headroom
~~~

Illustrative example: 200,000 sessions with a 20 KB average payload already amounts to roughly 4 GB of payload data before counting overhead, indexes, fragmentation, replication, and backups. If payload grows to 200 KB, raw payload alone becomes roughly 40 GB.

This is only an initial estimate. Real capacity must be measured on Redis/JDBC with the exact serializer and schema in use. Track size distributions such as p50, p95, p99, and max; a handful of huge sessions can cause trouble even when the average is low.

### 3.1. Enforcing thresholds at the application layer

Spring Session does not replace an application's size policy. Define:

- Maximum allowed total session payload.
- Maximum size per attribute category.
- Maximum element count in collections.
- Maximum length for user-supplied strings.
- Maximum session updates per business flow if needed.

Validate data before placing it into the session. If it exceeds thresholds, store the data in a business store and keep only a reference ID. Do not wait until the serializer or database throws an error to discover a session is too large.

Do not log attribute contents or session IDs when reporting threshold violations. You may log normalized attribute category names, byte sizes, routes, and correlation IDs.

## 4. Measuring the serialized payload

The size that matters is the data the repository actually stores. With Redis, you can observe key/value sizes using appropriate diagnostic tools within bounded scope. With JDBC, measure attribute payload sizes and database table/index size statistics.

Do not run queries loading all attributes in production just to measure size. Use:

- Batch aggregated statistics.
- Bounded sampling.
- Database catalog or table-size statistics.
- Redis `MEMORY USAGE` on safely selected sample keys, never scanning every key per request.
- Metrics from the serialization layer if the application can count bytes before writing.

If adding instrumentation around the serializer, avoid serializing an object a second time just to measure it, because measuring itself consumes CPU and memory. You can count bytes in a serializer wrapper if compatible with your configuration and without altering the data format.

## 5. Write amplification when requests frequently mutate the session

Write amplification is generating more write operations than the actual business change warrants. A request may:

- Update last accessed time.
- Re-set an attribute even when its value has not changed.
- Re-serialize many unrelated attributes.
- Update expiration or TTL.
- Update principal/expiration indexes.
- Save the session multiple times within the same request depending on flush mode and integration.

If a page polls every few seconds and each poll re-sets an attribute with the same old value, the application can generate thousands of writes delivering no business value.

Ways to reduce writes:

- Call `setAttribute` only when the value actually changes.
- Do not store data that can be recomputed from the database or cache.
- Batch multiple updates within a single request.
- Avoid updating the session on read-only endpoints when unnecessary.
- Move counters and continuously changing state to a dedicated store.
- Choose save/flush modes per repository and version semantics.

Do not assume a read-only request is completely free. The repository may update last access time or expiration metadata when the session is used. Measure your actual repository's behavior.

## 6. FlushMode: write immediately or on save?

Spring Session Redis provides `FlushMode` to control when changes are pushed to Redis:

| Mode | Behavior | Trade-offs |
|---|---|---|
| ON_SAVE | Batches changes and flushes when repository saves the session | Reduces round trips within a request; modified data may not be written until the save point |
| IMMEDIATE | Pushes changes to the store as soon as session operations occur | Changes are sent earlier, but may increase command count, network round trips, and write load |

For typical Servlet applications, `ON_SAVE` is usually the right choice to batch changes within a request and save on completion. `IMMEDIATE` may be needed in flows where changes must be visible before the request finishes, though write counts and error behavior must be evaluated.

Example Redis Servlet configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FlushMode;
import org.springframework.session.SaveMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_SET_ATTRIBUTE
)
public class SessionConfiguration {
}
~~~

This example is for Spring Session Redis Servlet. When using Spring Boot auto-configuration, configure via the corresponding `spring.session.redis` properties for your Boot version. For WebFlux, use the corresponding reactive configuration. Do not apply Servlet configuration directly to `WebSession`.

`FlushMode` does not turn multiple operations across systems into a distributed transaction. If a request writes to Redis and then to a business database, `ON_SAVE` does not guarantee both stores commit or roll back together.

## 7. SaveMode: choosing which attributes to save?

`SaveMode` determines how the repository tracks or persists attributes. Common modes:

| Mode | Meaning | When to consider |
|---|---|---|
| ON_SET_ATTRIBUTE | Saves attributes set or removed via the session API | Good when the application replaces attributes explicitly |
| ON_GET_ATTRIBUTE | Marks accessed attributes as needing save | Helpful for mutable objects modified after reading, though can increase writes |
| ALWAYS | Saves all attributes whenever the session is saved | Easy way to ensure in-place changes are saved, though increases serialization and write load |

`ON_SET_ATTRIBUTE` generally fits when the application follows the pattern of replacing attributes after modification. `ALWAYS` can cause large payloads to be re-serialized on every request. `ON_GET_ATTRIBUTE` should only be enabled after understanding exactly how code reads and modifies attributes, because every accessed attribute may be marked to persist.

Available modes and defaults can vary by repository or Spring Session version. Check Javadoc and configuration for the module in use; do not assume every repository supports every `FlushMode`/`SaveMode` combination identically to Redis.

### 7.1. Mutable object pitfalls

Suppose the session holds a list:

~~~java
List<String> recentItems =
    (List<String>) session.getAttribute("recentItems");

recentItems.add(itemId);
~~~

If the repository uses `ON_SET_ATTRIBUTE`, `add()` mutates the object in memory without calling `session.setAttribute()`. The repository may not detect that the attribute changed and may fail to save the updated list.

A clearer pattern:

~~~java
List<String> updated = new ArrayList<>(recentItems);
updated.add(itemId);
session.setAttribute("recentItems", updated);
~~~

Replacing the object lets the repository recognize that the attribute was re-set. Another option is using immutable objects and always creating a new instance on updates. Do not switch to `ALWAYS` just to mask a mutation bug when you can fix how data is updated.

If in-place mutation is unavoidable, test against your configured `SaveMode` and confirm data remains intact on the next request, another node, or after a restart.

## 8. Batch changes and avoid unnecessary writes

Within a request, group session updates together:

~~~java
session.setAttribute("locale", locale);
session.setAttribute("cartId", cartId);
session.setAttribute("lastWorkflowId", workflowId);
~~~

Set only when the value actually changed:

~~~java
Object previous = session.getAttribute("locale");
if (!locale.equals(previous)) {
    session.setAttribute("locale", locale);
}
~~~

Do not re-set all attributes from an old snapshot object after every request. That can cause extra writes and overwrite concurrent request updates.

If multiple requests modify the same session concurrently, reducing write amplification does not solve race conditions. Data requiring consistency still needs versioning, atomic operations, or transactions in an appropriate store. Never use the session as a shared counter when multiple requests can update concurrently.

## 9. Redis: RAM, TTL, and eviction policies

Redis stores sessions in memory, so session capacity directly impacts RAM. Total cost includes payloads, keys, hash/list/set indexes, allocator overhead, replication buffers, and other data sharing the same instance.

Principles:

- Separate the session store from non-critical caches if eviction policies differ.
- Leave sufficient headroom for growth, replication, failover, and memory fragmentation.
- Monitor `used_memory`, `used_memory_rss`, fragmentation ratio, key count, and data growth rate.
- Set alerts before hitting the `maxmemory` threshold.
- Review eviction policies that could delete valid sessions and look like a mass logout incident.

If sessions hold critical authentication state, avoid broad eviction policies that silently drop still-valid session keys. A `noeviction` policy prevents Redis from choosing keys to evict, though writes fail when memory fills; the application must have alerts, spare capacity, and proper error handling. Pick the policy by architecture rather than copying a `maxmemory-policy` without evaluation.

TTLs help Redis expire session data automatically, yet do not replace the repository's expiration index management and cleanup. When a session is accessed, the repository may extend expiration per max inactive interval. Measure TTL update counts and avoid storing non-expiring sessions unless business requirements demand it.

## 10. JDBC: payloads, transactions, and connection pools

With JDBC, session metadata typically resides in `SPRING_SESSION` and attributes are stored in `SPRING_SESSION_ATTRIBUTES`. Large attribute bytes increase:

- Row sizes or LOB/BLOB payloads.
- Read and write I/O.
- Serialization/deserialization duration.
- Transaction duration and lock-holding potential.
- Index, backup, and replication log sizes.

Frequent writes can increase attribute `UPDATE`, `INSERT`/`DELETE` operations and connection pool contention. Monitor:

- Repository query latency p50/p95/p99.
- Connection pool active, idle, pending, and timeouts.
- Lock waits, deadlocks, and transaction duration.
- Session/attribute row counts and growth rate.
- Cleanup job duration and deleted row counts.

Ensure indexes on session ID, principal, and expiration match your schema/version. Never drop tables or alter indexes without checking repository query plans. For oversized sessions, query tuning cannot compensate for serializing huge payloads; shrinking payloads usually yields bigger gains.

## 11. TTL and lifetime limits

Spring Session typically uses max inactive interval to define the inactivity period before a session expires. When a session is accessed, last access time and expiration may be updated depending on the repository.

Choose timeouts based on risk and user experience:

- Administrative areas or sensitive data may need shorter idle timeouts.
- Long workflows may need business state stored outside the session with safe resumption.
- Never use non-expiring sessions solely to keep users from having to log in again.
- If an absolute session lifetime is required, enforce an absolute cap separately; a simple idle timeout can be extended on every request.

An example 30-minute configuration appears in the Redis annotation above. For JDBC, use `@EnableJdbcHttpSession` and the appropriate `maxInactiveIntervalInSeconds` parameter. For WebFlux, use `@EnableRedisWebSession` or the corresponding reactive repository configuration.

TTL is also a resource bound: sessions lingering idle longer than necessary continue consuming RAM/database space and indexes. Conversely, overly short timeouts can cause users to lose in-progress work. Measure real behavior and tailor timeouts by application type.

## 12. Limiting sessions per principal

An account can create multiple sessions across multiple devices or browsers. Without a policy, a compromised account can spawn massive numbers of sessions and exhaust resources.

Spring Security supports limiting concurrent sessions via `maximumSessions` and `SessionRegistry`. When running Spring Session across multiple nodes, use `SpringSessionBackedSessionRegistry` backed by a principal-indexed repository to share session info across nodes.

Example:

~~~java
http.sessionManagement(session -> session
    .maximumSessions(5)
    .sessionRegistry(sessionRegistry)
);
~~~

This limit controls session count per principal; it does not limit individual session sizes or attribute bytes. Pair it with size quotas at the application layer.

## 13. Never use the session for rate limits or hot counters

A counter incremented on every request is a bad fit for the session:

1. Two parallel requests read the same value.
2. Both increment and save.
3. One update can overwrite the other.
4. Large sessions or frequent saves increase store load.

Rate limits, consumption counts, quotas, and counters should use Redis atomic commands, Lua scripts, database conditional updates, or dedicated systems. The session may hold a reference to a bucket or UI state, but should not be the authoritative counter store.

## 14. Serialization and object structure

Serialization is a major part of session cost. To reduce overhead:

- Use small DTOs; do not store entity graphs.
- Avoid objects with circular references or deep nesting.
- Never keep ORM lazy proxies in the session.
- Avoid classes with many unnecessary fields.
- Keep serialization schemas/versions compatible across nodes during rolling deployments.
- Enable compression only after measuring CPU/bandwidth trade-offs and testing latency.

Compression can shrink stored bytes yet consumes CPU and does not eliminate large object graph overhead. Do not compress an oversized payload and treat that as a fix for poor session design.

When changing classes or serializers, test old sessions being read by new versions and vice versa during rolling deployments. If older nodes cannot deserialize newer payloads, users can be logged out or hit request errors.

## 15. Multi-layered resource limits

No single threshold protects the entire system. Coordinate across layers:

| Layer | Limit or control | Goal |
|---|---|---|
| API/application | Input sizes, element counts, session payload | Prevent large data from entering the session |
| Session policy | Idle timeout, absolute lifetime, sessions/principal | Bound session count and retention duration |
| JVM | Heap, allocation rate, GC pauses, thread pools | Prevent large deserializations from exhausting heap |
| Redis | `maxmemory`, headroom, key count, eviction policy | Protect RAM and valid sessions |
| JDBC | Pool size, query timeout, indexes, transactions | Keep the database stable |
| Network | Connection pools, bandwidth, timeouts | Prevent large serialized payloads from saturating links |
| Observability | Sampling, metric cardinality, log retention | Prevent monitoring tools from creating load |

Limits must produce clear responses. If a payload exceeds thresholds, reject it or move it to external storage; never arbitrarily truncate serialized bytes, which corrupts serialization.

## 16. Monitoring session performance

Useful metrics:

- Current session count and creation/deletion rates.
- Session payload size p50/p95/p99 and max.
- Saves/flushes per request.
- Share of requests modifying the session.
- Serialization/deserialization duration.
- Redis command latency, memory, key count, and error rate.
- JDBC query latency, pool saturation, lock waits, and deadlocks.
- Expiration backlog and cleanup duration.
- Serialization/deserialization error counts.

Never use session IDs, usernames, emails, or principals as metric labels. They create high cardinality and can leak information. Use low-variance labels like repository type, operation, environment, application version, and error class.

Dashboards should distinguish:

- Session count: number of sessions.
- Payload size: size of session data.
- Write rate: write frequency.
- Active requests: concurrent requests in flight.
- Store pressure: RAM, connection pools, and I/O.

A stable session count can still create high load if every request serializes and writes large payloads. Conversely, many small, infrequently modified sessions can run comfortably.

## 17. Load testing and limit testing

Performance tests should use distributions close to production:

| Scenario | What to measure | Goal |
|---|---|---|
| Small, rarely modified sessions | Request latency, read/write rates | Baseline |
| Large p95 sessions | Serialize time, heap, bandwidth | Identify payload thresholds |
| Extreme-size sessions | Error rate, GC, timeouts | Verify limits and error handling |
| Attributes modified every request | Writes/request, store latency | Measure write amplification |
| ON_SAVE vs. IMMEDIATE | Command count and p95 latency | Choose flush mode |
| ON_SET_ATTRIBUTE vs. ALWAYS | Bytes written and data correctness | Choose save mode |
| High concurrent session counts | Redis RAM or JDBC pool | Verify capacity |
| Expiration burst | Cleanup duration and DB/Redis load | Verify data reclamation |
| Redis/JDBC near limits | Write errors, timeouts, and recovery | Verify graceful failure |
| Rolling deployment | Serialization compatibility | Ensure nodes read both old and new sessions |

Run tests across multiple nodes if production runs multiple instances. Do not benchmark a serializer in a unit test alone and extrapolate system performance; measure the entire request path and repository.

### 17.1. Testing save modes with mutable objects

Create a session with a collection attribute, read and mutate the collection in place, then send a follow-up request to inspect the persisted value. Run the same test with `ON_SET_ATTRIBUTE`, `ON_GET_ATTRIBUTE`, and `ALWAYS` if supported by the repository.

Tests should also include replacing the object with a new collection via `setAttribute`. Compare data correctness and bytes written. Results help pick a save mode based on actual code behavior rather than assumptions.

## 18. Handling stores hitting limits or becoming unavailable

When Redis runs out of memory under `noeviction`, writes can fail. When the JDBC pool exhausts, requests can wait or time out. The application must:

- Set timeouts for store operations.
- Limit concurrent requests allowed to create new sessions.
- Return appropriate errors rather than pretending a session saved successfully.
- Never grant default access when an auth session cannot be read.
- Emit early alerts on RAM/pool/latency thresholds.
- Have plans to scale capacity or shrink payloads.
- Never retry infinitely and overload the store further.

If saving the session fails, the next request may not recover recent changes. For critical business actions, commit business data in an authoritative store and do not depend on a session attribute saving successfully.

## 19. Common issues

| Symptom | Possible cause | Remediation |
|---|---|---|
| Redis RAM grows rapidly | Large session payloads, long TTLs, or many indexes | Shrink payloads, set timeouts, monitor overhead |
| JDBC slows under rising load | Frequent attribute writes, long transactions, exhausted pool | Lower write rate, optimize indexes/queries and pools |
| Mutable attribute not saved | SaveMode tracks set/remove only while code mutates in place | Re-set attribute or pick an appropriate mode |
| Many Redis commands in one request | `FlushMode.IMMEDIATE` or multiple mutations | Batch changes and evaluate `ON_SAVE` |
| Payload rewritten despite no change | Unnecessary `setAttribute` calls or `SaveMode.ALWAYS` | Set only when value changes |
| GC pauses increase | Deserializing large object graphs, high allocations | Reduce object size and depth |
| Sessions disappear randomly | Redis eviction dropping valid keys or broken cleanup | Review eviction policy and repository cleanup |
| Valid cookie causes request errors | Serialization incompatibility across nodes | Align serializers and rolling compatibility |
| Polling requests overload the store | Every request updates session/last access | Separate read-only endpoints and cut unneeded mutations |
| Sessions expire too early | Misconfigured idle timeout | Adjust timeout to business needs and test |

## 20. Optimization workflow

1. Measure serialized payload sizes and write frequency by route.
2. Identify large, mutable, or unnecessarily re-set attributes.
3. Move large business data to a database/object store; keep IDs in the session.
4. Set session size budgets and timeouts.
5. Choose `SaveMode` to track changes accurately without needlessly writing every attribute.
6. Choose `FlushMode` based on visibility needs and round-trip costs.
7. Inspect Redis memory/eviction or JDBC pool/queries/locks.
8. Limit sessions per principal where appropriate.
9. Run load tests with production-like payloads and concurrency.
10. Monitor latency, write amplification, payload distribution, and store pressure post-deploy.

## 21. Implementation principles

- Keep sessions small; store reference IDs instead of large business objects.
- Measure serialized bytes, not just in-heap object size.
- Enforce total payload, per-attribute, and collection bounds at the application layer.
- Update attributes only when values change.
- For Redis, understand `ON_SAVE` and `IMMEDIATE` before picking `FlushMode`.
- Choose an appropriate `SaveMode`; audit mutable objects when using `ON_SET_ATTRIBUTE`.
- Never use `ALWAYS` to mask dirty tracking bugs without measuring write costs.
- Use business stores or atomic primitives for counters, quotas, and frequently changing data.
- Configure idle timeouts and absolute lifetimes per policy.
- Monitor Redis RAM/evictions or JDBC connection pool/query latencies.
- Never write session IDs or sensitive payloads into metrics/logs.
- Test large payloads, high session counts, concurrent requests, expirations, and store failures.

Oversized sessions and frequent writes drive up serialization, network, memory, and I/O costs on every node. Keeping session data lean, choosing `SaveMode`/`FlushMode` to match actual behavior, enforcing quotas, and moving business state to dedicated stores keep Spring Session stable as session counts and traffic grow. Performance should be verified with production-like payloads, concurrency, and backends—not just a single test request.
