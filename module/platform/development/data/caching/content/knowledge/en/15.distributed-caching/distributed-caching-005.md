# Impact of Network Latency and Round Trips

## 1. Cache hits can still be slow: the real problem of distributed caching

In the **Distributed Caching** chapter of the **DATA_CACHING** module, the goal is to reduce latency and data-source load while still controlling **correctness, freshness, and capacity**. However, not all cache hits are equally fast. Reading Caffeine in the same JVM is fundamentally different from reading Redis over the network; an endpoint making **ten sequential Redis key reads** is also very different from reading them in one batch command.

Suppose an API needs to display a product, its price, and a promotion badge:

~~~http
GET /products/42/overview
~~~

The application calls Redis sequentially:

~~~text
GET product-summary:t17:42
GET product-price:t17:42
GET promotion-label:t17:42
~~~

If each operation requires sending a request and waiting for a response over the network, all three can be **cache hits** yet still incur **three sequential round trips**. Assuming an RTT of 1.5 ms in a test environment, network wait time alone is roughly:

~~~text
3 round trips × 1.5 ms/round trip = 4.5 ms
~~~

On top of that, add connection wait time, Redis command processing, payload transfer, deserialization, and application code. If the service sits in a network zone far from Redis, the cost can be much higher. That is why a dashboard showing a **99% cache hit rate** can still yield a disappointing API p99.

This lesson focuses on two questions:

1. How does **network latency** change the cost of a cache hit/miss and failure behavior?
2. Where do **network round trips** accumulate, and how can they be reduced safely via batching, pipelining, cache key design, or multi-tier caching?

After this lesson, you should be able to build a latency budget, spot Redis N+1s, distinguish `MGET` from pipelining, understand Redis Cluster costs, decide where to place Caffeine L1/Redis L2, and measure performance without neglecting **TTL, invalidation, cache stampedes, and consistency**.

## 2. Grasp RTT, hops, round trips, and fan-out

### 2.1. What is a round trip?

**RTT (round-trip time)** is the time for a signal/request to travel from sender to receiver and for the response to return. For a Redis command like `GET key` on an existing connection, the client sends the command and must receive the reply before knowing the result.

~~~mermaid
sequenceDiagram
    participant API as Spring Boot API
    participant Redis as Redis Server
    API->>Redis: GET product:42
    Note over API,Redis: Outbound network delay
    Redis-->>API: Cached value
    Note over API,Redis: Inbound network delay
~~~

In real measurements, **the latency of a Redis GET** normally includes more than raw network RTT: client queuing, waiting for a connection, command serialization, network transmission, Redis-side queuing, command execution, and result deserialization.

A **network hop** is an intermediate node/forwarding step, such as a load balancer, service proxy, sidecar, or routing layer. More hops can increase latency and failure risk; however, hop count **does not always equal RTT count**. A single request/response can traverse multiple hops within one round trip.

### 2.2. Serial versus parallel

If an endpoint must wait for result A to compute key B, the commands are **dependent** and must run sequentially:

~~~text
GET user:42              -> get regionId
GET region:7:settings    -> needs regionId
GET settings:feature:x   -> needs previous result
~~~

With three dependent commands, total network time can approach three RTTs. Conversely, three keys known upfront can be fetched in a batch or dispatched without waiting for each reply individually.

| Call pattern | Path | RTT waits on critical path |
| --- | --- | --- |
| Three sequential `GET`s | Send A → wait A → send B → wait B → send C → wait C | About 3 |
| Three parallel `GET`s | Send A/B/C nearly together, wait for all | Can approach 1 if connections/server allow, though not free |
| Three-key `MGET` | Send one command, receive three values | Usually 1 |
| Pipelined three `GET`s | Send three commands back-to-back without waiting per reply | Usually near 1 wait on the critical path |
| Calling three microservices | API → services A/B/C → each service's cache/DB | Depends on topology and fan-out; can stack many RTTs |

These figures are **rough wait counts**, not latency promises. Batch commands can carry large payloads, Redis still executes the work, or a cluster may need to contact multiple nodes; sometimes gains are smaller than expected.

### 2.3. Why is p99 sensitive to round trips?

Every network interaction is an opportunity to hit:

- Packet loss and retransmissions.
- Connection pool exhaustion forcing requests to wait.
- Blocked/slow Redis, overloaded CPU or event loop.
- TLS overhead, network congestion, sidecar/proxy queuing.
- Timeouts, retries, and redirects due to Redis Cluster failovers.

Stacking multiple sequential exchanges multiplies opportunities to hit tail latency. Never mechanically multiply `p99(GET) × GET count` to get "endpoint p99": percentiles of random variables **do not add linearly**. Measure full requests with traces and histograms.

## 3. Building a latency budget for a cache read path

A breakdown of latency for one Redis cache hit:

~~~text
T_cache_get =
    T_wait_for_connection
  + T_client_encoding
  + T_network_request
  + T_redis_queue_and_execution
  + T_network_response
  + T_client_decoding
~~~

When an endpoint issues multiple **sequential** commands, cache-path latency approaches the sum of command durations on the critical path plus application processing. A rough model:

~~~text
T_endpoint ≈ T_app
           + sum(T_cache_call_i on critical path)
           + T_downstream_critical_path
           + T_serialize_response
~~~

Do not use this formula as a way to add **p95/p99** values. Use it to pinpoint which segment contributes major latency and where batching or fewer hops are needed.

### 3.1. Hypothetical quantitative example

Suppose in a test benchmark:

- Application → Redis RTT: **1.5 ms**.
- Redis processing + minor encode/decode per key: **0.3 ms**.
- Three sequential GETs, all hits.
- Other components omitted to isolate the comparison.

~~~text
Three sequential GETs:
  3 × (1.5 + 0.3) ms ≈ 5.4 ms

One MGET if server and serializer take 0.7 ms total:
  1.5 + 0.7 ms ≈ 2.2 ms
~~~

These are **hypothetical numbers for learning**, not measured RTT of any cloud region or a promise that every `MGET` is 2.45x faster. With large keys, total payload or Redis work still rises; when a client uses multiple connections to issue parallel GETs, batching advantages may differ.

### 3.2. What extra segments does a cache miss add?

~~~mermaid
flowchart LR
    Client[API request] --> L1{Caffeine L1?}
    L1 -- Hit --> Return[Return response]
    L1 -- Miss --> L2{Redis L2?}
    L2 -- Hit --> Populate[Populate L1]
    Populate --> Return
    L2 -- Miss --> DB[Database]
    DB --> WriteCache[Put L2 and L1]
    WriteCache --> Return
~~~

The miss path adds Redis RTT, DB read, and potentially **cache write commands**. If Redis is written synchronously before returning the response, write RTT sits on the critical path; if written asynchronously, read latency can drop, but ordering, errors, background load, and stale fills must be managed.

| Read path | Notable extra components |
| --- | --- |
| L1 hit | JVM RAM access, value object access/decoding, version check if needed |
| L1 miss → L2 hit | Redis network RTT, deserialization, L1 population |
| L1/L2 miss → DB hit | DB RTT, query execution, serialization, L2/L1 put |
| Cache failure → fallback | Timeouts, retries, circuit breaker, DB load spike |
| Many keys missing together | DB fan-out, stampede risk without loader coalescing |

**A distributed cache pays off only if the cost of a cache hit is significantly lower than reading the origin and the hit rate is high enough**, after accounting for payload, consistency, and operational overhead. With a very fast DB query and a distant Redis, the net gain can be small or negative.

## 4. Network latency depends on deployment placement

### 4.1. Same process, same availability zone, cross-region

| Cache placement | Path | Considerations |
| --- | --- | --- |
| **Caffeine L1 in same JVM** | Local memory access | Very fast, but uses heap and is hard to sync across instances |
| **Redis in same availability zone** | Network close to app | Lower RTT than distant connections; still has queuing and network |
| **Redis in another AZ** | Cross-zone network | RTT/data transfer costs and partition risks can increase |
| **Redis in another region** | Long-haul connection | RTT can be much larger, easily eroding cache-hit benefit |
| **Redis via proxy/sidecar** | Client → proxy → Redis | Adds hops, connection limits, and error observation points |

Never assign a fixed RTT number to "same AZ" or "cross-region" without measuring in your exact environment. Networking is also affected by load, routing, TLS, failover, client config, and measurement time.

**Tip:** place chatty apps and caches close together on the network, but never sacrifice high availability, fault isolation, and failover strategy solely to shave RTT.

### 4.2. Connection setup and keep-alive

If every request opens a new Redis connection, latency can include TCP handshake, TLS handshake if TLS is enabled, authentication, and client init. Using **reusable connections** with proper client pooling/multiplexing is generally far better than opening connections repeatedly.

Also avoid oversized pools:

- Many connections increase file descriptors, memory usage, and Redis management overhead.
- Too-small pools cause **wait-for-connection latency**.
- A single connection carrying huge pipelines can cause queuing/head-of-line blocking, especially with large payloads.
- Timeouts and pool acquisition deadlines must stay below or fit within the **request SLO**.

A benchmark measuring one pre-warmed connection behaves very differently from production p99 when the connection pool drains or Redis shifts nodes.

## 5. Cutting round trips: MGET, pipelining, and data design

### 5.1. When to use MGET?

When multiple independent keys are known upfront and reside on the same Redis node (or the same hash slot per Redis Cluster rules), they can be read with `MGET`:

~~~redis
MGET product:t17:42:summary product:t17:42:price product:t17:42:promotion
~~~

Redis returns values in **input key order**; missing keys return nil in the corresponding slot. Benefit: one command/response instead of multiple RTT waits.

Caveats:

- `MGET` **does not alter TTLs** of individual entries and does not make separate keys a consistent business snapshot.
- If price and promotion update at different times, a single `MGET` can return two Redis-valid values that do not represent one consistent business version.
- A large command can return a huge payload; cap key count and returned bytes.
- In **Redis Cluster**, `MGET` across different hash slots usually returns `CROSSSLOT` (unless the client automatically splits commands per node/slot into multiple operations). Verify your client library's behavior.

### 5.2. How does Redis pipelining differ from MGET?

**Pipelining** lets a client send multiple commands back-to-back without waiting for each individual response:

~~~text
SEND GET product:t17:42:summary
SEND GET product:t17:42:price
SEND GET product:t17:42:promotion
RECEIVE response 1
RECEIVE response 2
RECEIVE response 3
~~~

It cuts **synchronous RTT waits**; the number of executed Redis commands is still three. Pipelining is usually helpful when:

- Commands do not depend on prior results.
- You need to mix `GET`, `SET`, `EXPIRE`, or commands without a multi-key equivalent.
- You have a batch of keys processed with a reasonable batch size.

**Pipelining is not an atomic transaction.** If a writer updates data between commands, responses may not reflect the same business state. Across multiple Redis Cluster nodes, the client must route pipelined commands appropriately per node/slot; a single pipeline cannot automatically bypass cross-slot constraints.

| Property | N sequential GETs | MGET | Pipelined N GETs |
| --- | --- | --- | --- |
| Redis command count | N | 1 | N |
| Sequential response waits | Near N | Usually 1 | Can approach 1 for small batches/same connection |
| Mix different command types | Yes | No | Yes |
| Return values in key order | Client aligns | Yes | Client tracks response order |
| Atomic transaction | No | Single read command on node, not DB snapshot | No |
| Multi-slot Redis Cluster | Client routes each command | Subject to cross-slot constraint | Must support cluster routing |
| Large-batch risk | Many RTTs | Huge payload | Queuing/buffering, head-of-line, memory |

### 5.3. Co-locating fields frequently read together

If an endpoint almost always needs summary + language label + price, consider designing **an aggregate/projection entry**:

~~~text
product-overview:v3:tenant=t17:id=42:lang=vi-VN
  -> { summary, localeLabel, displayedPrice }
~~~

One `GET` instead of three `GET`s saves RTTs and metadata overhead. However:

- Fields may have **different change frequencies/TTLs**: price changes every minute while description changes weekly; combining increases full-entry invalidation frequency.
- Large payloads make network transfer expensive; combine only fields genuinely read together.
- If the projection depends on permissions or tenant/locale, the cache key must carry full scope; avoid leaking personal data across requests.
- One change must invalidate all affected variants; group invalidation or generations may increase misses.

**Reducing round trips must never trade away data correctness.** Evaluate total cost: how much RTT is saved, how much invalidation frequency rises, and how much larger values become.

## 6. Java/Spring example: from N+1 GETs to batching

Suppose `GET /products?ids=42,43,44` needs three summaries. Looping over each ID and calling `redis.opsForValue().get(key)` sequentially generates N L2 round trips per request. We can batch into `multiGet` with `StringRedisTemplate`.

~~~java
@Service
public class BatchProductReader {
    private final StringRedisTemplate redis;
    private final ProductRepository repository;
    private final ProductViewCodec codec;
    private final CachePublisher publisher;

    public BatchProductReader(
            StringRedisTemplate redis,
            ProductRepository repository,
            ProductViewCodec codec,
            CachePublisher publisher) {
        this.redis = redis;
        this.repository = repository;
        this.codec = codec;
        this.publisher = publisher;
    }

    public List<ProductView> findMany(
            String trustedTenantId, List<Long> productIds) {

        if (productIds.isEmpty()) return List.of();
        if (productIds.size() > 100) {
            throw new IllegalArgumentException("Batch too large");
        }

        List<String> keys = productIds.stream()
            .map(id -> "product:v2:" + trustedTenantId + ":" + id)
            .toList();

        List<String> cached = redis.opsForValue().multiGet(keys);
        if (cached == null || cached.size() != keys.size()) {
            throw new IllegalStateException("Unexpected Redis response");
        }

        Map<Long, ProductView> results = new HashMap<>();
        List<Long> missing = new ArrayList<>();

        for (int i = 0; i < productIds.size(); i++) {
            Long id = productIds.get(i);
            String json = cached.get(i);
            if (json == null) {
                missing.add(id);
            } else {
                results.put(id, codec.decodeAndValidate(json));
            }
        }

        if (!missing.isEmpty()) {
            Map<Long, ProductView> loaded =
                repository.findMany(trustedTenantId, missing);

            for (Long id : missing) {
                ProductView value = loaded.get(id);
                if (value != null) {
                    results.put(id, value);
                    publisher.putIfVersionCurrent(
                        keys.get(productIds.indexOf(id)), value);
                }
            }
        }

        return productIds.stream()
            .map(results::get)
            .toList();
    }
}
~~~

**Purpose of the example:** one `multiGet` for cache hits; misses are **coalesced into one DB batch** if the repository supports it. Interfaces `ProductRepository`, `ProductViewCodec`, and `CachePublisher` are application-defined; imports are omitted. `putIfVersionCurrent` must enforce proper revision/generation control, not just an unconditional `SET`.

**Details that must be improved before production:**

1. **Redis Cluster cross-slot:** keys for products 42/43/44 may map to different slots; you cannot assume `multiGet` runs as a single `MGET` for all of them. The client/adapter must group by slot or use an appropriate read technique. Never force an entire tenant into **one hot slot** just for `MGET`; balance batching against load distribution.
2. **Tenant protection:** `trustedTenantId` must come from an authenticated security context. Repository and codec/DTO must enforce required permissions/projections; cache hits must not bypass authorization.
3. **Duplicate keys:** `productIds` may contain duplicate IDs; the example does not deduplicate, and `indexOf` has linear cost. Production code should normalize/deduplicate while preserving order, map ID→key upfront to cut CPU, and reconstruct the response order.
4. **Missing values:** a deleted or nonexistent product leaves `null` in the list; the API needs a clear contract for 404/partial results, never silently returning another tenant's record.
5. **Serializer and TTL:** `StringRedisTemplate` works only when data is stored as compatible strings; key prefixes, serializers, payloads, and TTLs must match normal read paths. Never assume `CacheManager` uses the same physical key format as templates.
6. **Connections/timeouts:** a Redis failure can fail the entire `multiGet`. Fallbacks must cap DB loads and use circuit breakers/rate limits.
7. **Race with invalidation:** a freshly loaded key may have been invalidated by a writer before `putIfVersionCurrent`; atomic version checks are required.

### 6.1. Why not call the cache directly from every method?

Extracting a **batch/cache gateway** ensures APIs share key, version, TTL, tenant, and observability logic. If each service fires N GETs independently without common structure, optimizing batching or spotting cross-slot calls becomes very hard.

With Spring Cache `@Cacheable`, normal method calls are processed per key; the annotation does not automatically merge ten independent calls into one `MGET`. You can add a dedicated batch method or repository/cache adapter. Also remember self-invocation within the same object bypasses proxy-based caching.

## 7. Redis Cluster: extra hops, redirects, and slot distribution

Redis Cluster distributes keys by **hash slot**, and clients are responsible for finding the node owning each slot. Situations that add network cost:

- A client with stale topology receives `MOVED` and resends to the new node.
- During resharding/migration, `ASK` can occur and require cluster-protocol redirection.
- Clients refresh topology or open connections to un-warmed nodes.
- A multi-key batch spanning multiple nodes must split into sub-batches; fan-out/join puts the slowest node on the critical path.

~~~text
API Redis Cluster client
  ├─ slot group A -> Node 1 (batch A)
  ├─ slot group B -> Node 2 (batch B)
  └─ slot group C -> Node 3 (batch C)

Complete response must wait for required groups.
~~~

A multi-node request can leverage parallelism, yet **the tail latency of the slowest node dominates the whole endpoint**. More nodes/slots also increase connections, timeout points, and merge overhead.

### 7.1. Hash tags: optimize locality without creating hotspots

Example:

~~~text
product:{t17:42}:summary
product:{t17:42}:price
product:{t17:42}:promotion
~~~

`{t17:42}` is a Redis Cluster hash tag, putting keys of **the same product** into the same hash slot. When these three components are frequently read together, this enables a cluster `MGET` and multi-key same-slot Lua scripts.

However, putting every key of an entire tenant under `{t17}` can let a large tenant cause a **hot slot** and lose distribution benefits. Hash tag design must weigh workload, batch limits, key distribution, and business coupling; never apply hash tags blindly as a blanket trick.

### 7.2. Latency from failover and routing

During failover, clients must discover the new primary, refresh connections, or handle redirects; latency can spike even when Redis commands remain fast. Measure **redirect counts, topology refresh times, connection errors**, and request latency in failover tests—not just `PING` or `GET` during steady state.

## 8. Caffeine L1: trading one RTT for local copies

An L1 hit skips the Redis RTT altogether:

~~~text
Caffeine L1 hit:
  app memory -> response

Caffeine L1 miss / Redis L2 hit:
  app -> Redis -> app -> populate L1 -> response
~~~

For hot keys, L1 can save massive network trips and Redis QPS. However, **the more local copies exist, the harder synchronous invalidation becomes**. A writer updating Redis L2 **does not automatically evict** Caffeine L1 on other JVMs.

| L1 benefit | Cost / risk |
| --- | --- |
| Cuts RTT and Redis GET QPS | Requires multi-instance L1 invalidation |
| Absorbs local hot keys | Heap/GC and cache metadata per JVM |
| Keeps serving some requests if Redis slows down | Risk of staleness or improper fail-open decisions |
| Can reduce Redis bandwidth | TTL/revision coherence must be designed and monitored |

If using multi-tier caching, you need **genuine read-through/propagation logic**. Spring's `CompositeCacheManager` does not automatically implement "check L1 first, then L2, then DB" or cross-JVM evictions.

### 8.1. An illustrative hit-rate calculation

Assuming independence for estimation:

- 80% of requests hit L1 in 0.05 ms.
- Among the 20% L1 misses, 90% hit L2 at an extra cost of 1.5 ms.
- 10% of L1 misses must read DB at an extra cost of 10 ms.
- Ignoring other overhead for a simple expected average.

~~~text
E[T] ≈ 0.8 × 0.05
     + 0.2 × (0.9 × 1.5 + 0.1 × (1.5 + 10))
     = 0.04 + 0.2 × (1.35 + 1.15)
     = 0.54 ms
~~~

Do not treat **0.54 ms** as a real-world forecast: branches have different latency distributions, events are not necessarily independent, and p95/p99 may be dominated by expensive misses. The math illustrates why **eliminating RTT on the hot path** helps when hit rates are genuinely high.

### 8.2. Do not sacrifice freshness just to drop a round trip

Checking Redis revision on **every L1 hit** can improve correctness, yet brings a network RTT right back onto the hot path. Choose revision-check frequency per your freshness contract, or combine reliable invalidation events, short bounded L1 TTLs, and coherence gates when events are lost.

If L1 misses Pub/Sub and keeps serving stale data, hit rate may look great while **failing business correctness**. Measure stale reads and lag from DB commit until L1 actually stops serving the old version.

## 9. Payload, serialization, compression, and bandwidth

Not all latency is fixed RTT. With large values, payload transfer and encoding/decoding times become substantial.

A simple model:

~~~text
T_transfer ≈ payloadBytes / effectiveBandwidth
T_cache_call ≈ RTT + T_transfer + T_codec + T_server
~~~

Suppose an app serves **5,000 cache hits/second**, each value **20 KiB**:

~~~text
5,000 × 20 KiB/s = 100,000 KiB/s
                 ≈ 97.7 MiB/s
                 ≈ 819 Mbit/s payload
~~~

This excludes headers, TLS, retransmissions, replication, and request/response traffic across other layers. On an effective ~1 Gbit/s link, bandwidth can soon become the bottleneck even when every Redis `GET` executes quickly on the server.

Countermeasures:

- **Store only needed fields** for the served projection; avoid caching huge entities/graphs when the API needs only a few fields.
- **Bound batches by both key count and estimated total bytes**; 100 keys × 1 MiB can be worse than ten small commands.
- **Benchmark serializers** (JSON, appropriate binary formats) for compatibility, CPU, size, and debuggability; never assume binary is always faster on every workload.
- **Compression** cuts network bytes at the cost of compression/decompression CPU and latency; enable only when benchmarks prove net benefit.
- **L1 for small hot projections** cuts network load, but needs heap/GC budgets and proper invalidation.

### 9.1. Do not bundle everything into one giant blob

A 200 KiB blob may save RTTs compared to ten 20 KiB GETs, yet if an endpoint only needs 2 fields, it forces over-fetching. Weigh RTT savings against **payload amplification** and invalidation amplification. Structure cache entries around field groups **commonly read/updated together**.

## 10. Network latency also increases concurrency and connection-pool pressure

When each request waits longer on Redis, in-flight operations rise even at constant QPS. An estimate via **Little's Law**:

~~~text
L ≈ λ × W
~~~

At 5,000 Redis ops/second averaging 4 ms each:

~~~text
L ≈ 5,000 × 0.004 = 20 average concurrent operations
~~~

If timeouts/retries or latency rise to 20 ms:

~~~text
L ≈ 5,000 × 0.020 = 100 average concurrent operations
~~~

This represents average in-flight tasks, **not strictly identical to required Redis connections** due to async/multiplexing, client architecture, and queuing. Still, it shows why higher RTT drives up client memory/queuing and saturation risk.

### 10.1. Backpressure and deadline-based timeouts

An endpoint with a 100 ms p99 SLO must not allow:

~~~text
Redis timeout 90 ms
  + Redis retry 90 ms
  + DB fallback 90 ms
  = 270 ms (excluding app work)
~~~

Partition the **latency budget by remaining request time**:

- Set appropriate Redis timeouts smaller than total deadline, tuned by query/cache type.
- Retry only retry-safe errors; use a **retry budget**, backoff + jitter, and capped attempts.
- When Redis is slow, you can bypass cache to DB, but enforce bulkheads/circuit breakers so you **do not shift the stampede from Redis to DB**.
- Coalesce same-key misses via single-flight, applying cluster-wide limits across JVMs.
- Cap concurrency and queues, failing cleanly if the origin cannot absorb load.

**Never serve arbitrary stale data** just to keep p99 low for revoked permissions, checkout prices, or transaction-critical inventory. Use a read/verification path matching the data's sensitivity.

## 11. Write-path cost: cache deletes and updates also take RTTs

A DB update may require:

~~~text
1. BEGIN DB transaction
2. UPDATE Product 42
3. COMMIT DB
4. Redis DEL product:42
5. Publish invalidation to other L1s
~~~

If `DEL` and `PUBLISH` run **synchronously** inside the request, their RTTs and processing add to write latency. If run **asynchronously after commit**, writes can be faster, but stale data exists between commit and invalidation completion.

Distinguish:

- **Write-through / write-behind / cache-aside** have different consistency and latency boundaries. Never pick a pattern just to save one RTT.
- `@CacheEvict(beforeInvocation = false)` **does not automatically guarantee** post-commit eviction if annotation and transaction advice ordering are unverified.
- `@TransactionalEventListener(AFTER_COMMIT)` marks the post-commit phase in Spring, yet an in-JVM callback is **not crash-durable**.
- When event replay is required, use a **transactional outbox** (writing the event in the same DB transaction) with idempotent consumers and monitored retries.
- Multi-JVM Caffeine L1s can use notification channels; Redis Pub/Sub **does not replay** to offline subscribers. Durable streams/brokers or revision checks are needed when lost events are unacceptable.

**Trade-off:** cutting write-path RTT via async invalidation must never be presented as a guarantee that "read-after-write is always fresh." Put **invalidation lag** and stale reads into SLOs.

### 11.1. Stale-fill race after eviction

~~~text
R1: Redis miss, DB.load(rev10), not yet put.
W1: DB COMMIT rev11; evict Redis, bump generation.
R1: put rev10 after W1 already evicted.
~~~

Without guards, an old loader can write back stale data. For freshness-sensitive data, use **generation/versioned keys and atomic guarded puts** or origin revision checks. Pipelining or `MGET` cuts RTT, **not this race**.

## 12. Observing network and cache: measure the right segments and percentiles

A good dashboard shows more than `cache_hit_rate`. It reveals user outcomes and latency root causes.

| Metric group | What to measure | Meaning |
| --- | --- | --- |
| API | p50/p95/p99, error rate | Real user experience |
| L1 Cache | hits/misses, load duration, evictions, heap/GC | Is L1 cutting Redis trips? |
| Redis L2 | Client-side GET/MGET latency, hits/misses, command QPS | How fast is L2 from the app's view? |
| Network | RTT, packet loss, retransmissions, bandwidth, TLS/proxy latency | Is the bottleneck outside Redis server? |
| Client | connection acquire wait, in-flight, queuing, timeouts/retries | Are pools or queues causing tail latency? |
| Redis server | command execution, CPU, memory, slowlog, evictions | Is Redis busy or slow due to network/client? |
| Cluster | `MOVED`/`ASK`, topology refreshes, cross-slot errors, node skew | Is Redis Cluster causing redirects or hotspots? |
| Batched access | Keys/command, batch bytes, pipeline length | Are waits actually decreasing? |
| Origin | DB QPS, query p95/p99, connection pool | Are misses and fallbacks crushing the origin? |
| Consistency | stale reads above SLO, commit→invalidation lag, guarded-put rejects | Are network optimizations preserving correctness? |

Redis `INFO stats` exposes counters like `keyspace_hits` and `keyspace_misses` at the **Redis instance level**, not hit rate for one cache region when Redis serves multiple apps. `INFO commandstats` and slowlog give server visibility, yet **do not replace client-side latency**.

### 12.1. Instrument traces along the critical path

An example distributed trace:

~~~text
GET /products/42/overview                    24.0 ms
  auth & context                              2.0 ms
  product summary GET Redis                   3.1 ms
  price GET Redis                             3.4 ms
  promotion GET Redis                         3.0 ms
  render/format                               1.5 ms
  downstream HTTP request                     9.0 ms
  remaining app and response                   ...
~~~

If the three Redis GETs are sequential, all three sit on the critical path. Batching can cut waits; if the three GETs were already parallel, latency savings may be smaller even though command count and overhead drop.

**Use spans and real timings**: a 3 ms Redis span may be mostly connection wait or network rather than Redis taking 3 ms to execute `GET`. Compare server-side command latency with client-side RTT to isolate the true bottleneck.

### 12.2. Never add component p99s to get API p99

If Redis A has p99 5 ms and Redis B has p99 5 ms, `p99(A+B)` **does not automatically equal 10 ms**. Correlation among tail events and how calls overlap inside requests govern the combined distribution. Benchmarks must report **actual endpoint p99**, using per-dependency p99s for explanation rather than addition.

## 13. Optimization selection matrix

| When the main problem is... | Preferred direction | Trade-offs |
| --- | --- | --- |
| N sequential GETs for known keys | `MGET`, pipelining, or batch adapter | Payload size, cross-slot, result mapping |
| Keys usually read together | Create aggregate/projection | Different TTLs/invalidations across fields |
| High Redis RTT due to network location | Place cache near app, optimize topology | Availability, cross-zone costs, placement |
| A few ultra-hot keys | Caffeine L1 or local near-cache | L1 sync, heap, staleness risk |
| Heavy Redis Cluster redirects | Cluster-aware client, topology refresh | Complexity and client config |
| High connection-pool wait p99 | Tune pool/multiplexing, cut fan-out | Memory/FD, throughput, fairness |
| Large payloads, saturated bandwidth | Smaller projections, serializer, test compression | CPU and version compatibility |
| Redis timeouts inflating API latency | Deadlines/timeouts, circuit breakers, bounded fallback | DB overload if bypasses flood |
| Cache miss spikes after broad deletes | Single-flight, bounded preload, TTL jitter | Coordination and preload cost |
| Fast cache hits serving stale data | Invalidation/revision/coherence gates | Extra RTT/metadata or lower hit rate |

Never optimize by **setting infinite TTLs** just to cut Redis/DB calls. Long TTLs keep stale data and consume RAM; freshness is a business requirement. Also never use `KEYS pattern` to find related keys on large Redis instances just because "one command is fewer round trips": complexity and server blocking matter far more than trip counts.

## 14. Controlled testing: proving lower RTT without breaking data correctness

### 14.1. Set up workload and baseline

Build a service with:

~~~http
GET /products/{id}/overview
GET /products?ids=42,43,44,45
PATCH /products/{id}/price
~~~

Configure Redis L2, DB, and optional Caffeine L1. Test at least three read paths: N sequential GETs, `MGET`/pipelining where valid, and L1 + L2. Keep the same hot/cold key distribution and payloads.

Test controls:

- Fixed keyset covering hits, partial misses, and cold starts.
- Identical TTLs during comparison; keys invalidated on updates.
- Both small and large payloads to observe bandwidth effects.
- Fixed instance count before scale-out testing.
- Known Redis network placement without mixing measurements across zones.

### 14.2. Run targeted fault injection

| Scenario | Experiment | What to verify |
| --- | --- | --- |
| Increase RTT 1→10 ms | Use a network proxy in test env | How sequential N GETs degrade vs. pipelining/`MGET` |
| Inject packet loss | Controlled link degradation | How timeouts/retries and p99 shift |
| Redis L2 unavailable | Stop Redis while keeping DB up | Circuit breaker/bulkhead protects DB |
| Redis Cluster redirects | Test monitored failover/reshard | Client handles `MOVED`/`ASK` without infinite retries |
| Cross-slot `MGET` | Keys in different slots | Fallback/slot-grouping router handles instead of assuming single `MGET` |
| Large payloads | Batch dozens of large values | Alerts on batch bytes/queuing/bandwidth |
| Caffeine L1 hits | Compare identical workload L1 on/off | Redis round trips drop while staleness stays within SLO |
| Delayed invalidation | Delay event after DB commit | Do not claim strong read-after-write under async invalidation |
| Stale fill | Loader reads rev10, writer commits rev11 and evicts, loader puts | Guard rejects stale snapshot |
| Concurrent misses on same key | Send burst of concurrent requests | Single-flight/limits keep DB load within budget |
| Simulated AZ/region shift | Move Redis placement in staging | Measure RTT, cost, and failover under new topology |

Never use random sleeps to "test" stale fills: use barriers to force the order `loader reads old → writer commits/evicts → loader attempts put`. For Spring tests using transactions, ensure a **real commit** occurs; `@Transactional` on tests normally rolls back at test end, so `AFTER_COMMIT` listeners never fire.

### 14.3. Sample report template

| Option | Measured Redis RTT | Redis waits/request | API p95 | API p99 | DB QPS | Stale over SLO |
| --- | --- | --- | --- | --- | --- | --- |
| 3 sequential GETs | Measure | Measure | Measure | Measure | Measure | Measure |
| MGET / pipeline | Measure | Measure | Measure | Measure | Measure | Measure |
| Caffeine L1 + Redis L2 | Measure | Measure | Measure | Measure | Measure | Measure |
| Aggregate entry | Measure | Measure | Measure | Measure | Measure | Measure |

Never fill in made-up numbers as real benchmark results. If p99 improves while DB QPS/Redis memory breaks budget or responses go stale, that option fails DATA_CACHING goals.

## 15. Capstone practice exercise

Design a product API with three data groups: summary, display price, and promotion badge. Start by storing three Redis keys and having the API read all three sequentially. Then:

1. **Measure baseline:** record app-to-Redis RTT, cache hit rate, round trips/request, API p50/p95/p99, DB QPS, and payload bytes.
2. **Eliminate N+1:** replace sequential GETs with `MGET` or pipelining as Redis Cluster rules permit; test nil/missing mapping.
3. **Try an aggregate key:** bundle projections commonly read together; compare byte counts, invalidations when only price changes, and miss rates.
4. **Add Caffeine L1:** measure saved network trips and build appropriate L1 invalidation events; handle subscribers missing notifications.
5. **Bound failovers:** simulate increased RTT, Redis timeouts, Cluster `MOVED`/`ASK`, retry budgets, and rate-limited fallbacks to protect DB.
6. **Ensure correctness:** when price changes after commit, dependent keys/variants must be invalidated; test that stale loaders cannot put after eviction and stale reads never violate contract.
7. **Conclude with data:** show which changes actually lowered p95/p99, their CPU/memory/bandwidth cost, and freshness impact.

### Self-check questions

- Why can three Redis GET hits still be slower than a single DB query near the application?
- Does one network hop always equal one RTT?
- How do `MGET` and pipelining differ in **command count** and **response wait count**?
- In Redis Cluster, why might an `MGET` across keys in different hash slots fail as a single command?
- Why can forcing all keys of one tenant into the same hash tag create a hotspot?
- Does a single `MGET` guarantee price and promotion badge belong to the same business revision?
- Is a 99% cache hit rate enough to prove latency and correctness meet SLOs?
- When adding Caffeine L1, what cuts RTT and what makes invalidation harder?
- Why can't you directly add the p99s of three Redis calls to get endpoint p99?
- If Redis times out and every request falls back to DB concurrently, what is the impact?
- Does pipelining solve stale-fill races or lost invalidation events?
- At 20 KiB × 5,000 requests/second, why is bandwidth still a concern even if RTT is low?

**Conclusion:** Distributed caching lowers latency only when **the benefit of reading from cache outweighs network, serialization, queuing, and coordination costs**. Network latency and sequential round trips can turn a cache-hit path into a bottleneck; batching, pipelining, key locality, and Caffeine L1 help cut these costs. Yet every optimization must preserve proper key scoping, sensible TTL/invalidation, protection against cache stampedes and stale fills, and proof via **API p95/p99, DB QPS, Redis RTT, bandwidth, RAM, and data freshness**.
