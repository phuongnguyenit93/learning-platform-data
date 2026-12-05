# Attribute Size, Serializer Overhead, and Data Transfer Traffic

Spring Session stores session state outside an individual instance's memory, typically in Redis or JDBC. Every attribute placed into `HttpSession` or `WebSession` can increase storage footprint, serialization/deserialization cost, bytes transferred between the application and the data store, and request processing time. A session holding a few IDs and status flags has very different performance characteristics from one holding a large object graph, a list of thousands of items, or Base64-encoded images.

Performance optimization therefore starts by measuring actual data sizes and read/write frequencies. Distinguish between session data transferred between the application and Redis/JDBC versus the session ID cookie sent between the browser and the application: normally the browser sends only the session ID, not all attributes. Reducing attribute size mainly reduces server and session-store overhead; it does not automatically shrink HTTP requests from the browser beyond the cookie/metadata portion.

## 1. Types of overhead caused by session attributes

An attribute can incur several costs across a request lifecycle:

1. **Heap memory:** objects and referenced objects resident in the JVM while the session is loaded.
2. **Serialization:** converting the object graph into bytes or the repository's storage representation.
3. **Deserialization:** reconstructing objects when the session is loaded on the next request or another instance.
4. **Storage:** Redis holds keys/hashes and metadata; JDBC stores session rows along with attribute rows.
5. **Network I/O:** the application sends serialized data over the network to Redis/database and receives it back on reads.
6. **CPU and GC:** large objects increase allocations, buffer copying, processing time, and garbage collector pressure.
7. **Replication/backup:** large payloads increase replica traffic, snapshots, backups, and recovery time.

Size is not the only factor. A small attribute re-serialized on every request can cost more than a large attribute that rarely changes. A small average session with a very large p99 can also cause latency spikes and memory pressure.

## 2. The browser typically sends only the session ID

In a server-side session model, the cookie typically holds an opaque session ID. When a request reaches the application, `SessionRepositoryFilter` uses that ID to load the session from the repository. Attributes live in Redis/JDBC and are not embedded in full inside the cookie.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Spring application
    participant R as Redis/JDBC
    B->>A: Cookie: APP_SESSION=opaque-id
    A->>R: Load session by id
    R-->>A: Session metadata + serialized attributes
    A->>A: Deserialize and process request
    A->>R: Save changed attributes
    R-->>A: Save completed
    A-->>B: HTTP response + session cookie
```

Thus, a session with 200 KB of attributes does not necessarily make every browser request send an extra 200 KB. However, if every request must load and deserialize the entire session, large payloads still drive up server-side cost and internal network traffic. Cookies also have their own size limits; do not move session data into cookies as a repository replacement without re-evaluating the entire security model and header size limits.

## 3. Approximate cost model

You can use a simple model to identify what needs to be measured:

```text
Session store capacity
  ≈ active sessions
    × (serialized attribute bytes + metadata + index overhead)

Session store bandwidth per second
  ≈ requests/second
    × (average bytes read/request + average bytes written/request)

Serialization CPU per second
  ≈ serializations/deserializations per second
    × average CPU time per operation
```

This is an estimation model, not an exact sizing formula. Redis encoding, key/hash metadata, JDBC row/page overhead, indexes, replication, and batching add extra cost. A request may also skip reading the session, read only partially depending on the implementation, or save multiple times depending on `FlushMode` and how code accesses the session.

To compare two versions, measure the same workload, same repository, same session count, and same size distribution. Do not conclude a new serializer is faster solely from the size of a sample JSON file.

## 4. Oversized attributes often come from unnecessary object graphs

Common sources of session bloat include:

- Storing full JPA entities instead of IDs or small DTOs.
- Storing search result lists or thousands of data rows.
- Storing images, files, PDFs, or Base64 strings.
- Storing the entire shopping cart instead of `cartId`.
- Storing a principal containing full user profile, permissions, and unnecessary nested relationships.
- Storing objects with circular references, internal caches, or large collections.
- Storing multiple copies of the same data under different attributes.

For example, instead of:

```java
session.setAttribute("customer", customerEntity);
session.setAttribute("cart", fullCartWithProductDetails);
session.setAttribute("searchResults", allSearchResults);
```

store small references:

```java
session.setAttribute("customerId", customerId);
session.setAttribute("cartId", cartId);
session.setAttribute("searchContextId", searchContextId);
```

When data is needed, load it from the business service or database with authorization checks. This may add a business query, but avoids repeatedly serializing and transferring a large object graph on every session save. Measure total cost; do not turn every attribute into a separate query if doing so creates N+1 queries or slows down requests.

## 5. Choosing appropriate data to store in the session

Sessions should contain small state needed to coordinate the next request:

| Data | Recommendation | Reason |
|---|---|---|
| `userId` or subject | Usually suitable | Small, used to look up source data |
| `SecurityContext` | Per authentication model | Needed for session-based auth, but principal should stay lean |
| `cartId`/`checkoutId` | Usually suitable | Reference to business data |
| Locale/theme | Suitable if needed | Small data that changes infrequently |
| List of thousands of products | Avoid | Increases heap, serialization, and network traffic |
| ORM entities with relationships | Avoid | Proxies, lazy loading, and schema coupling |
| Images/files/Base64 | Unsuitable | Large payloads; store in object storage and keep ID |
| Large API result cache | Usually no | Use a dedicated cache with TTL and size bounds |
| Passwords/OTPs/raw tokens | Avoid | Increases security risk, not a performance optimization |

An attribute may look small as a single object yet pull in a large object graph through references. Measure serialized bytes and inspect referenced contents rather than just counting fields on a class.

## 6. Object size does not equal serialized size

An `Object` on the heap has its own overhead: header, alignment, references, collection capacity, and referenced objects. Serialized size depends on the serializer and data representation. For example:

- An `ArrayList` may hold a capacity larger than its actual element count.
- An object with many references can pull along an entire large graph.
- JSON may repeat field names and represent numbers/strings as text.
- Java serialization includes class metadata and object handles.
- A serializer may compress or encode data, changing byte size.

Therefore, do not use `Instrumentation.getObjectSize()` on the root object as the byte count sent over Redis/JDBC. That measurement excludes the full object graph and does not reflect the actual serializer. Measure using the exact serializer or conversion mechanism configured for the repository.

## 7. Measuring size with the actual serializer

With Spring Session Redis, you can use the `RedisSerializer<Object>` bean configured for Spring Session to measure bytes per attribute. Illustrative example:

```java
@Component
class SessionAttributeSizer {

    private final RedisSerializer<Object> serializer;

    SessionAttributeSizer(
            @Qualifier("springSessionDefaultRedisSerializer")
            RedisSerializer<Object> serializer) {
        this.serializer = serializer;
    }

    int serializedSize(Object value) {
        byte[] bytes = this.serializer.serialize(value);
        return bytes == null ? 0 : bytes.length;
    }
}
```

The bean name and serializer configuration must match the Spring Session Redis version in use. Do not create a separate serializer just for benchmarking if the repository uses a different one; results will not reflect real byte counts.

You can measure each attribute in tests or a profiling environment:

```java
for (Map.Entry<String, Object> entry : session.getAttributeNames().stream()
        .collect(Collectors.toMap(
                Function.identity(), session::getAttribute))
        .entrySet()) {
    int size = sizer.serializedSize(entry.getValue());
    System.out.printf("attribute=%s bytes=%d%n", entry.getKey(), size);
}
```

This snippet is for test illustration; reading all attributes can mark them as accessed depending on `SaveMode` and the implementation. Do not log sensitive attribute names or values in production logs. In production, prefer aggregated metrics by approved attribute group, or perform controlled sampling.

The sum of individual attribute sizes does not necessarily equal total stored payload: the repository also stores metadata, session ID, timestamps, expiry, indexes, and Redis/JDBC encoding overhead. Measure total bytes per key/session or row as well when the test environment allows.

## 8. Serializer impact on CPU, size, and compatibility

The serializer determines how objects are converted into stored data. Common choices have different characteristics:

| Option | Pros | Trade-offs |
|---|---|---|
| Java native serialization | Can serialize Java `Serializable` objects; minimal initial setup | Class/version coupling, opaque payloads, risk when deserializing untrusted data |
| JSON serializer | Easy to inspect and cross-language; explicit schema possible | Can be more verbose, requires type/schema management and safe polymorphism config |
| Schema-based binary serializer | Compact payloads and controllable schemas | Requires schema/version management and debugging tooling |
| Compressing serializer | Reduces stored/transferred bytes on compressible data | Costs CPU, adds latency, and complicates compatibility |

There is no fastest serializer for all data. JSON may be larger yet reduce coupling; binary formats may be smaller yet require schemas; compression helps repetitive text but offers little gain on already compressed data like JPEG/ZIP.

When changing serializers, every instance reading/writing the repository must remain compatible during a rolling deployment. Do not deploy a node writing a new format while another node can only read the old format if both share a namespace. You may need dual-read migration or a new versioned namespace.

## 9. Configuring a serializer for Redis Session

Spring Session Redis lets the application provide the default serializer via a bean named per the version's contract, typically `springSessionDefaultRedisSerializer`. Illustrative example using a JSON serializer:

```java
@Configuration
class SessionSerializationConfiguration {

    @Bean("springSessionDefaultRedisSerializer")
    RedisSerializer<Object> springSessionDefaultRedisSerializer() {
        return new GenericJackson2JsonRedisSerializer();
    }
}
```

This is a starting example. In a real application, configure Jackson modules, type metadata, and type allowlists according to the attributes being stored. Do not enable broad default typing for data retrieved from Redis without safe type controls. Test `serialize` followed by `deserialize` for your principal, `SecurityContext`, and application DTOs.

For JDBC, how attributes are converted into storage columns depends on `JdbcIndexedSessionRepository`, `ConversionService`, and the Spring Session version. Do not assume the Redis serializer bean is also used by the JDBC repository. Check the serialization contract of the JDBC implementation and configure it separately using supported APIs.

## 10. SaveMode and the number of attributes written

`SaveMode` affects which attributes are saved when the session is persisted. Common modes:

- `ON_SET_ATTRIBUTE`: writes attributes set via the session API during the request.
- `ON_GET_ATTRIBUTE`: may also write attributes that were accessed, depending on implementation semantics.
- `ALWAYS`: writes all attributes.

Exact names and behavioral details must be verified against your Spring Session version. Importantly, `ON_SET_ATTRIBUTE` can reduce serialization/writes when a session holds many attributes and a request modifies only a small subset. However, if code mutates a mutable object retrieved from the session directly without calling `setAttribute` again, the repository may not detect the change.

For example:

```java
CartState cart = (CartState) session.getAttribute("cart");
cart.add(item);
// Not necessarily detected as a modified attribute.

session.setAttribute("cart", cart);
// Explicitly marks the attribute via the session API.
```

If `cart` is large, re-setting it each time can serialize the entire object graph. It is better to store `cartId` in the session and update cart contents in a dedicated service/database if business logic requires large data or frequent updates.

## 11. FlushMode and when data is transferred

`FlushMode` controls when session changes are flushed to the repository. Depending on the repository and version, `ON_SAVE` generally batches changes until save at request end; `IMMEDIATE` may push changes as they occur.

| Mode | General behavior | Performance impact |
|---|---|---|
| `ON_SAVE` | Writes when session is saved at lifecycle point | Opportunity to batch changes and reduce round trips |
| `IMMEDIATE` | Writes immediately as changes are made | Can increase command/round-trip count if request mutates multiple times |

`ON_SAVE` can reduce write count, though data is only persisted when the request reaches the lifecycle save point. `IMMEDIATE` may suit cases needing early flush, but does not make the overall business flow atomically transactional. Measure Redis command or SQL statement counts, response times, and behavior when requests fail mid-way.

Do not change `FlushMode` solely to lower latency without checking semantics. If a request updates an attribute multiple times, batching at request end may write only the final state; immediate flush may send multiple intermediate versions.

## 12. Redis: payloads, hash fields, and round trips

A Redis repository typically stores sessions as key/hash structures along with auxiliary keys/indexes. Attributes are serialized into values; metadata such as creation time, last access time, and max inactive interval are also stored to manage expiration.

Actual costs include:

- Serialized value size of each attribute.
- Number of attributes and mutation frequency.
- Number of Redis commands/round trips per request.
- TTL and auxiliary metadata/index keys.
- Replication traffic and persistence/AOF/RDB overhead.
- Network latency between the application and Redis.

A 100 KB attribute written on every request can generate more traffic than a 500 KB attribute written once at session creation. Measure bytes/request and write frequency, not just session size at a single point in time.

Do not manipulate Spring Session's internal key structure directly with Redis commands in business code. Key formats, hash fields, expiration markers, and indexes can change across repository implementations and versions. Use `SessionRepository` and supported APIs.

## 13. JDBC: attributes table and query cost

Spring Session JDBC typically separates session metadata and attributes into tables. One session can correspond to one metadata row and multiple attribute rows. Attribute sizes affect BLOB/serialized column storage, I/O, buffers, transaction logs, and backups.

Factors to measure:

- Average number of attribute rows per session.
- Total serialized bytes in attribute columns.
- Metadata row and index sizes.
- Number of load/save/delete queries per request.
- Lock duration, transaction time, and connection pool wait.
- Cost of cleaning up expired rows and related indexes.

If a session has many attributes, the repository may have to read many rows to reconstruct the session. If a request changes only one attribute yet the save policy causes all attributes to be rewritten, I/O can grow. Inspect actual SQL and execution plans rather than assuming only a single small update runs.

Do not optimize by modifying session tables directly outside the repository unless you fully understand attribute, expiry, and index relationships. Manual SQL operations can leave inconsistent data or bypass events.

## 14. Calculating total bandwidth by request rate

Suppose a session has 40 KB of serialized attributes. If 100 requests/second all load the entire session, theoretical read throughput is roughly 4 MB/s before overhead. If each request also writes back all 40 KB, write throughput can be similar. Real numbers depend on the implementation, compression, caching, `SaveMode`, `FlushMode`, and how many attributes are actually loaded/written.

This is why you should measure:

- Bytes read per request.
- Bytes written per request.
- Share of requests with a session and share of requests mutating the session.
- Number of serializations/deserializations.
- Number of commands/SQL statements and round trips.
- p50/p95/p99 size distribution.

A large session does not always cause problems if very few requests access it. A moderate session read/written on every API request can create substantial load.

## 15. Measuring serialization size and duration

Benchmarks should isolate at least three operations:

1. Serializing an object/attribute to bytes.
2. Deserializing bytes back to an object.
3. Saving and loading a session via the real repository.

Measurement example in tests/profiling:

```java
long start = System.nanoTime();
byte[] payload = serializer.serialize(attributeValue);
long serializeNanos = System.nanoTime() - start;

start = System.nanoTime();
Object restored = serializer.deserialize(payload);
long deserializeNanos = System.nanoTime() - start;

System.out.printf("bytes=%d serializeNs=%d deserializeNs=%d%n",
        payload.length, serializeNanos, deserializeNanos);
```

This is a simple micro-measurement for illustration. Do not treat a single run as a conclusive benchmark. Use warmups, multiple iterations, identical JVM/config, varied payload sizes, percentile reporting, and JMH if benchmarking the serializer in isolation. Afterward, still measure end-to-end with Redis/JDBC because network, connection pools, and repository lifecycle can dominate total time.

## 16. Compression: when does it help?

Compression can reduce bytes if attributes contain repetitive text or verbose JSON. However, compression consumes CPU and can increase latency, especially when requests must decompress before using the session. Images, ZIPs, or already-compressed payloads usually do not shrink meaningfully.

If considering compression:

- Measure compression ratio on production-like data, not synthetic strings.
- Measure serialize/compress and decompress CPU.
- Pick a size threshold to compress only large payloads if the implementation allows.
- Attach a version/format marker to read old data during rolling deployments.
- Watch for memory spikes from compression/decompression buffers.
- Evaluate replication/backup gains versus CPU cost on Redis/JDBC clients.

Do not compress first and then store a Base64 string of the compressed data; Base64 inflates size by roughly one-third over raw bytes. If the serializer supports byte arrays directly, avoid unnecessary Base64 round-trips.

## 17. Do not use the session as a large data cache

A session has a lifecycle and semantics tied to a user/browser. Large data caches usually need eviction, TTL, keying, invalidation, and sharing across users. Putting a cache in the session can duplicate the same payload per user and force every request to load unnecessary data.

For example, instead of storing 500 search result products in the session, store:

```java
session.setAttribute("searchResultId", resultSetId);
```

The actual results live in a cache/service with TTL and capacity bounds. Verify ownership of `resultSetId` before returning data so users cannot read another user's results.

For shopping carts, store `cartId` in the session and keep contents in a business store. This also allows multiple devices or services to update the cart under proper transactions.

## 18. Principal and SecurityContext size

Spring Security can store `SecurityContext` in the session. If the principal is a large object containing a full profile, granular permissions, tenant lists, or entity relationships, every session serialization may drag along a heavy payload.

Design the principal to keep only what is needed for authentication and authorization:

- Stable subject/user ID.
- Required authorities/scopes with bounded size.
- Minimal tenant or security context if needed.
- Never store passwords, secret tokens, or full profiles.
- Never hold ORM entities, lazy collections, or service-dependent objects.

If permissions change frequently, consider loading authorization from a short-TTL service/cache or using a version marker to detect stale contexts. Shrinking the principal must not drop data required for proper authentication; test both authorization and serialization.

## 19. Mutable session attributes and dirty tracking

A performance and correctness bug can appear when an attribute is a mutable object:

```java
List<String> filters = (List<String>) session.getAttribute("filters");
filters.add("active");
```

The repository may not know the attribute changed if the application does not call `setAttribute` again, depending on `SaveMode` and how the implementation tracks reads/writes. If using `ON_SET_ATTRIBUTE`, re-set the attribute after mutating it:

```java
session.setAttribute("filters", filters);
```

However, re-setting a large collection can serialize the entire collection. If filters can be represented as a few small parameters, store a smaller structure. If a large collection must be updated frequently, consider a separate business store.

Do not assume that changing one element causes the serializer to send only that element. Many serializers serialize the attribute's entire object graph.

## 20. Reducing writes by saving only on actual change

A request may read the session without modifying attributes. If code unconditionally calls `setAttribute` with the same value, the repository may mark the attribute for writing even though the value did not change.

Before re-setting an attribute, you can compare the new value with the current value:

```java
Object current = session.getAttribute("locale");
if (!Objects.equals(current, requestedLocale)) {
    session.setAttribute("locale", requestedLocale);
}
```

Do not add deep equality checks for large object graphs if `equals()` costs more than writing. Better yet, store small, immutable data and mutate only when truly necessary. Measure write frequency and bytes written to confirm whether it helps.

## 21. Session size limits and guarding against abnormal payloads

Spring Session does not always enforce a global byte limit across all attributes. Applications should enforce limits at the business layer:

- Cap element counts of collections placed in the session.
- Limit string lengths and DTO sizes.
- Never accept arbitrary objects from clients and serialize them straight into the session.
- Reject files, images, or large payloads; store them in object storage.
- Set alert thresholds for p95/p99 session size.
- Check session size before saving if the application requires a hard limit.

If building a custom `SessionRepository` wrapper to enforce limits, handle both create and save without breaking expiration/index semantics. When exceeding the limit, return a clear business error or drop non-essential data; never silently truncate serialized bytes, as that renders the payload unreadable.

## 22. Monitoring performance metrics

Do not log full attributes to measure size. Collect aggregated metrics instead:

| Metric | Meaning |
|---|---|
| Session size bytes p50/p95/p99 | Session payload distribution |
| Attribute size by approved group | Pinpoints sources of session bloat |
| Serialize/deserialize duration | CPU cost of the serializer |
| Repository load/save latency | Redis/JDBC read/write time |
| Bytes read/write | Session store network traffic |
| Commands/SQL per request | Round trips and operation counts |
| Active sessions | Scale of live data |
| Session attributes count | Number of objects managed |
| Serialize/deserialize error rate | Schema compatibility and corrupt data |
| Connection pool wait/Redis latency | Infrastructure pressure |

Track p95/p99 and distributions, not just averages. Tag metrics with application/instance/repository type; avoid tagging with username, email, session ID, or cart ID because they create high cardinality and can contain personal data.

## 23. Controlled performance testing

A useful benchmark needs multiple session groups:

| Group | Sample data | Goal |
|---|---|---|
| Small | A few IDs and status flags | Baseline |
| Medium | Lean principal, preferences, workflow DTO | Typical workload |
| Large | Collection with hundreds of items | Identify where latency starts climbing |
| Very large | Payload near the application limit | Test memory, timeouts, and guards |
| Mutable | Collection with one item modified | Test dirty tracking and serialization |
| Unchanged | Request reads session without modifying | Measure write amplification |

Run the same workload on both Redis and JDBC if the application supports both. Measure throughput, p50/p95/p99 latency, CPU, heap, GC, network bytes, repository commands/SQL, and session size. Warm up properly and run long enough for TTL/cleanup/replication to show real behavior.

Do not benchmark solely with an in-memory serializer and extrapolate end-to-end performance. Also do not run stress tests against a production store holding real sessions without load planning and isolation.

## 24. Diagnosing size and traffic issues

| Symptom | Possible cause | What to inspect |
|---|---|---|
| Request latency spikes on login | Large Principal/SecurityContext or expensive serialization | Measure serialized bytes and serialization time |
| Redis network throughput increases | Large session or repeated re-writes | Measure bytes/request, SaveMode, and FlushMode |
| JDBC write amplification | Many attributes rewritten or many attribute rows | Inspect SQL and row counts |
| Heap/GC spikes on session load | Large object graphs, collection capacities, or heavy deserialization | Heap profile and attribute inventory |
| High p99 with stable average | A few sessions have very large payloads | Check p95/p99 distribution and top sizes in tests |
| Session save slow after minor edit | Large mutable attribute serialized in full | Measure per-attribute sizes and consider ID references |
| Backup/replication storage grows | Large session payloads and long TTLs | Check active session count, bytes, and retention |
| Deserialization errors after rolling deploy | Incompatible serializer/class/schema | Check version markers and compatibility tests |

Do not dump payloads into logs to find large attributes. Use tests/profiling with synthetic data, aggregated metrics, or instrumentation that logs only byte sizes and approved attribute group names.

## 25. Prioritized optimization workflow

1. Measure session size p50/p95/p99 and bytes read/written against the real repository.
2. Identify the largest attributes and how often they are read/written.
3. Remove redundant data, large entities, files, and caches from the session.
4. Replace object graphs with IDs or minimal DTOs.
5. Keep principal and SecurityContext lean while still sufficient for authorization.
6. Audit mutable attributes and ensure dirty tracking works correctly.
7. Choose SaveMode/FlushMode according to real read/write patterns.
8. Benchmark serializers with production-like data and test cross-instance compatibility.
9. Add compression only if byte savings outweigh CPU/latency cost.
10. Monitor Redis/JDBC network, query/command counts, heap, GC, and p99 after deployment.

## 26. Pre-release checklist

| Check | Passing condition |
|---|---|
| Attribute inventory | Every attribute has a clear purpose and owner |
| Session size | p50/p95/p99 measured, not just average |
| Object graph | Free of unnecessary entities/proxies/files/large caches |
| Serializer | Measured with the repository's actual serializer |
| Compatibility | Running instances can read data written by one another |
| SaveMode | Writes only necessary attributes per tested semantics |
| FlushMode | Round-trip count and save timing meet requirements |
| Network | Bytes read/write and repository latency measured |
| Security | No payloads, cookies, or tokens logged |
| Limits | Bounds enforced on abnormal collections/strings/payloads |
| Regression | Tests cover small, large, mutable, and unchanged sessions |

## 27. Official documentation references

Property names, serializer beans, and repository behavior depend on version. When implementing, verify against the documentation for your exact Spring Session/Spring Boot line:

- [Spring Session — Redis configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Session — API reference](https://docs.spring.io/spring-session/reference/api.html)
- [Spring Data Redis — Serialization](https://docs.spring.io/spring-data/redis/reference/redis/template.html)

Session attribute size directly affects heap usage, serialization, Redis/JDBC capacity, and traffic between the application and data store. Measure with the real serializer, analyze each attribute and write frequency, and replace large object graphs with IDs or small DTOs. `SaveMode` and `FlushMode` can reduce write amplification but do not replace lean data design. Optimizations must preserve cross-instance compatibility and be measured end-to-end, including p95/p99, CPU, GC, network, and repository latency.
