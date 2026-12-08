# MSET, MGET, and Multi-Key Access in Redis

> **Chapter:** Strings and Counters  
> **Scope:** Open Source Redis; `MSET`, `MGET`, and related options when an application needs to read or write multiple String keys. Topics connect to TTL, pipelining, Redis Cluster, Java clients, caching, and performance.

Redis stores data as **keys** pointing to values of various types such as String, Hash, Set, Sorted Set, and Streams. Within a single HTTP request, a Java application might need to read multiple String keys: display name, avatar URL, feature flags, cached values, or counters. Calling `GET` sequentially for each key is easy to write, but multiple network round-trips can increase latency. Redis provides `MGET` to **fetch multiple String values in one command** and `MSET` to **write multiple String key–value pairs in one command**.

The key takeaway is not only reducing the number of calls. You must distinguish **the atomicity of a single Redis command**, **the amount of data transferred over the network**, **how missing or wrong-type keys are handled**, **TTL behavior on overwrite**, and **multi-key constraints in Redis Cluster**. A larger batch is not automatically better than an appropriately sized batch; an operation spanning multiple keys also does not turn an entire application workflow into a transaction.

After this lesson, learners will be able to:

- Explain the syntax, output, and cost of `MGET`, `MSET`, and `MSETNX`.
- Map `MGET` results back to the right input keys, even when values are missing.
- Distinguish `MGET` from `HMGET`, pipelining, and sequential `GET` calls.
- Describe the impact of `MSET` on existing keys' TTLs and choose safe ways to apply TTLs.
- Organize multi-key access in Redis Cluster using properly scoped hash tags.
- Design bounded batches and implement examples using Java Jedis.

## 1. Foundation: Redis Strings and Units of Operation

A Redis String is a value that can hold text, serialized JSON, string-encoded integers, or binary data. `GET key` returns the value of one String key; `SET key value` creates or replaces the value of one key.

Example:

```redis
SET user:17:name "An"
SET user:17:city "Hue"
GET user:17:name
GET user:17:city
```

These are **two separate keys**. Redis can manage separate TTLs on each key. Compared to a single Hash `user:17` holding fields `name` and `city`, splitting into two String keys allows per-key writes and expirations, but creates additional metadata and increases the number of keys to track.

| Goal | Common Command | Scope |
| --- | --- | --- |
| Read one String key | `GET key` | One key |
| Write one String key | `SET key value` | One key, supports TTL and conditional options |
| Read multiple String keys | `MGET key1 key2 ...` | Multiple independent keys |
| Write multiple String keys | `MSET key1 val1 key2 val2 ...` | Multiple independent key–value pairs |
| Write multiple String keys only if none exist | `MSETNX key1 val1 ...` | Condition applies to the entire group |
| Read multiple fields of *one Hash* | `HMGET hash field1 field2 ...` | Multiple fields inside one Hash key |

The command names `MGET`/`MSET` begin with **M (multiple)**: the number of passed keys increases, while the direct value type handled by both commands remains String. `MGET` does not iterate over members of a Set and does not read individual fields of a Hash.

## 2. MGET: One Command Returning Values in Key Order

Syntax:

```redis
MGET key [key ...]
```

Example on standalone Redis or keys residing in the same hash slot:

```redis
MSET lab:multi:name "An" lab:multi:city "Hue" lab:multi:plan "pro"
MGET lab:multi:city lab:multi:name lab:multi:missing lab:multi:plan
```

Illustrative output:

```text
1) "Hue"
2) "An"
3) (nil)
4) "pro"
```

Redis preserves **positional correspondence between each reply element and each input key**. The first value belongs to `lab:multi:city`, the second to `lab:multi:name`, and so on. Never sort the results and pair them with the original key list in a different order.

### 2.1. Missing Keys and Wrong-Type Keys Both Return `nil`

According to Redis documentation, `MGET` returns `nil` for:

1. A key that does not exist.
2. A key that exists but **does not hold a String value**, such as a Hash or Set.

Example:

```redis
HSET lab:multi:profile name "An"
MGET lab:multi:profile lab:multi:missing
TYPE lab:multi:profile
```

`MGET` returns two `nil` entries, while `TYPE lab:multi:profile` shows the first key is a `hash`.

Contrast:

```redis
GET lab:multi:profile
```

Calling `GET` directly on a Hash key normally returns a `WRONGTYPE` error. Therefore, if an application needs to distinguish between a **cache miss** and a **data-modeling mismatch**, it must not assume every `nil` element from `MGET` means the key does not exist at all. Namespace conventions and data types must remain consistent; for diagnostics, `TYPE` or targeted checks can be used.

### 2.2. Edge Cases

- Passing a single key is valid: `MGET k1` returns a single-element list reply.
- Passing the same key multiple times produces that key's value at multiple positions in the result; this wastes bandwidth unless intentional.
- A multi-key command returns a list with **the exact number of positions matching the requested keys** within valid execution scope; any entry may be `nil`.
- Redis does not guarantee responses will always be small: one key might hold a large String, making the entire `MGET` response heavy.
- In Java code, the client library typically converts `nil` to `null`; always verify the return-type behavior in your client version's documentation.

## 3. MSET: Writing Multiple String Key–Value Pairs in One Command

Syntax:

```redis
MSET key value [key value ...]
```

Example:

```redis
MSET lab:multi:feature:17 "on" lab:multi:counter:17 "100" lab:multi:theme:17 "dark"
GET lab:multi:feature:17
MGET lab:multi:counter:17 lab:multi:theme:17
```

`MSET` returns `OK` on success. It creates nonexistent keys or **overwrites the entire value of existing keys**, just like `SET`. If an existing key held another type, replacing it turns that key into a String.

| Aspect | `SET` | `MSET` |
| --- | --- | --- |
| Number of keys written in one command | One | One or more |
| Direct value type | String | String |
| Overwrites existing keys | Yes by default | Yes |
| Attach TTL in the same command | Supports `EX`, `PX`, `EXAT`, `PXAT` | No per-pair TTL parameter |
| Keep old TTL when overwriting | Supports `KEEPTTL` option | No group-wide `KEEPTTL` |
| Write only if key does not exist | `SET ... NX` | Use a separate command: `MSETNX` |
| Typical return value | `OK` or option-dependent | `OK` |

For small String keys, `MSET` reduces round-trips compared to consecutive `SET` commands. However, it does not attach TTLs automatically, does not validate JSON value schemas, and does not prevent another client from updating the keys after the command finishes.

### 3.1. Atomicity: One Command Completes as a Single Unit on a Redis Node

Redis documentation describes `MSET` as **atomic**: during execution on a single Redis node, another client cannot observe an intermediate state where some keys in the group have been replaced while others have not. `MGET` likewise reads the keys within **a single command execution**, without allowing another client's command to interleave between internal reads on that node.

Example:

```text
Before MSET: config:version = "v1", config:enabled = "off"
MSET:        config:version "v2" config:enabled "on"
After MSET:  config:version = "v2", config:enabled = "on"
```

An `MGET config:version config:enabled` running **before or after** that `MSET` will never see only one key updated from `v1` to `v2` mid-`MSET`. However, the atomicity of **one command** does not span two separate calls: `MGET` could read the pre-`MSET` state, and a subsequent `GET` could read the new state.

**Do not conflate:**

- *Atomic command*: a single `MSET` or `MGET` call on one Redis node executes as a standalone command.
- *Atomic workflow*: a sequence such as `MSET → EXPIRE → GET` or `MGET → compute → MSET` does not automatically become a transaction.
- *Durability*: an `OK` reply does not by itself guarantee data has been durably synced to disk or replicas. Evaluate AOF/RDB policies, replication, and failover semantics separately.

## 4. MSETNX: Write Only If All Keys Do Not Exist

Sometimes an application wants to initialize a group of keys for the first time and abort all writes if any key already exists. Redis provides:

```redis
MSETNX key value [key value ...]
```

Example:

```redis
MSETNX lab:multi:once:a "A" lab:multi:once:b "B"
MSETNX lab:multi:once:b "changed" lab:multi:once:c "C"
MGET lab:multi:once:a lab:multi:once:b lab:multi:once:c
```

In a test environment where the keys initially do not exist:

- The first `MSETNX` returns `1` and creates both `a` and `b`.
- The second returns `0` because `b` already exists; it **does not** write `changed` to `b` and **does not** create `c`.
- The final `MGET` returns `A`, `B`, `nil`.

`MSETNX` is atomic with respect to the condition that **all keys are absent**. It is not a version-based conditional update and does not behave like a multi-command transaction with TTLs.

Comparing `SET k v NX` and `MSETNX k1 v1 k2 v2`: the former applies a condition to one key; the latter applies one shared condition to the entire group. If the business rule is "update only when version is 7," you must design an appropriate atomic check-and-write mechanism such as a Lua script, Redis Function, or a specialized conditional command if supported by your version.

## 5. Command Cost, Round-Trips, and Response Size

Per Redis command documentation:

| Command | Time Complexity | Key Variables |
| --- | --- | --- |
| `GET key` | `O(1)` for key lookup | Size of returned value |
| `SET key value` | `O(1)` per command spec | Input bytes, allocation/overwrite |
| `MGET k1 ... kN` | `O(N)` | **N is the number of keys** and total response bytes |
| `MSET k1 v1 ... kN vN` | `O(N)` | **N is the number of pairs** and total bytes written |
| `MSETNX k1 v1 ... kN vN` | `O(N)` | Number of keys to check and/or write |

Big-O does not translate directly into milliseconds. For instance, `MGET` of 100 Strings of 50 bytes each has a vastly different response size than `MGET` of 100 Strings of 2 MB each. Network cost, client memory, and decoding time scale with byte volume even when the key count is identical.

### 5.1. Comparing Network Wait Time

Consider an illustrative scenario of 40 small keys, where each sequential network call takes roughly 3 ms per round-trip:

```text
40 sequential GETs: ~40 round-trips × 3 ms = 120 ms in RTT alone
1 MGET of 40 keys:   ~1 round-trip  × 3 ms =   3 ms in RTT alone
```

This calculation intentionally **omits** processing time, payload size, queuing, and transmission time, so it is neither a benchmark nor a performance SLA. Actual total latency depends on key count, payload sizes, RTT, contention, socket handling, GC, Redis configuration, and how the client reads replies.

`MGET` reduces round-trip waits and dispatch overhead compared to sequential `GET` calls; it still must look up and serialize every value. When a single command contains too many keys, the cost of that large command itself can degrade latency for other requests on the Redis node.

### 5.2. A Huge Batch Is Not Always Better

Define batch limits based on:

1. **Number of keys per batch**, e.g., start testing around 50–200 keys and measure against your workload.
2. **Estimated total response bytes**, especially if values include JSON or large Strings.
3. **API latency targets** and concurrent request volume.
4. **Memory limits** and response-handling capacity of the Java client.
5. **Slots/nodes** in Redis Cluster and whether keys can be validly grouped.

These numbers are only starting points for experimentation; optimal batch sizes must be determined by measuring p95/p99 latency, CPU, network, and heap usage. Never shove hundreds of thousands of keys into a single `MGET` on an HTTP request path just to lower the command count.

## 6. How MGET/MSET, Pipelining, and Hash Access Differ

| Approach | When Suitable | Notable Characteristics |
| --- | --- | --- |
| Sequential `GET` / `SET` calls | Only a few keys, or later steps depend on earlier results | Simple to understand, incurs multiple network round-trips |
| `MGET` | Need String values of multiple keys | Single command, positional output, non-String keys return `nil` |
| `MSET` | Need to write a group of String keys together on one node | Single atomic command, overwrites values and clears old TTLs |
| `MSETNX` | Create a group only if none of the keys exist | All succeed or none are written |
| `HMGET` | Need several fields within *one Hash* | Single Hash key only; does not replace multi-key `MGET` |
| Pipelining multiple `GET`/`SET` | Independent commands, possibly mixed types, reducing round-trips | Still multiple separate commands; **pipelining does not provide atomicity** |
| `MULTI`/`EXEC` or scripts | A group of operations needing complex atomic rules | Requires same connection and adherence to slot/command rules |

Example user profile:

**Multi-String-key model:**

```redis
MSET user:17:name "An" user:17:city "Hue" user:17:tier "gold"
MGET user:17:name user:17:tier
```

**Single-Hash model:**

```redis
HSET user:17 name "An" city "Hue" tier "gold"
HMGET user:17 name tier
```

Both models can return the same data for an endpoint, but they differ in TTL granularity, key count, metadata memory, Redis Cluster routing, and field extensibility. You do not have to split an object into multiple String keys merely because `MGET` exists. If all fields share one lifecycle and always belong to a single logical record, a Hash can be easier to manage; if independent cache pieces require separate TTLs, separate keys may make sense.

### 6.1. Is Pipelining Equivalent to MGET?

Suppose a client sends `GET k1`, `GET k2`, `GET k3` without waiting between commands. Pipelining reduces network round-trips, yet Redis still executes **three separate `GET` commands**. Commands from other clients can interleave between pipelined commands, so the three results lack the atomic single-command read guarantee of **one `MGET`** on a node.

Conversely, if `MGET` cannot run natively because keys reside in different slots, a cluster-aware client may offer a *scatter–gather* method (dispatching separate commands to multiple nodes and assembling the results). That consists of **multiple operations**, not one cluster-wide atomic `MGET`; consistency depends on how the driver implements it.

## 7. TTL: The Easily Overlooked Side Effect of MSET

TTL is the expiration lifetime of a key; `TTL` returns remaining seconds, `-1` if the key exists without expiration, and `-2` if the key does not exist. Successful `SET` overwrites normally clear any prior TTL unless an option such as `KEEPTTL` is specified. **Because `MSET` replaces values with `SET` semantics, it also clears the TTL of any overwritten key.**

Test on a lab Redis instance:

```redis
SET lab:multi:ttl "old" EX 120
TTL lab:multi:ttl
MSET lab:multi:ttl "new" lab:multi:other "x"
TTL lab:multi:ttl
```

The final `TTL` is expected to return `-1` because `MSET` overwrote the key and stripped the old expiration. If the key was meant to be a self-expiring cache entry, this can cause data to linger indefinitely.

**`MGET` is read-only and does not extend TTL.** Frequent reads via `MGET` do not create sliding expiration. If access should refresh expiration, the application must issue a separate TTL-updating operation, such as `EXPIRE` after reading or an appropriate atomic construct when business conditions apply.

### 7.1. Need to Write Multiple Keys and Apply TTL to All?

Redis does not have a per-pair `EX seconds` argument inside `MSET`. Options include:

- For a single key, use `SET key value EX 300`, or `SET key value KEEPTTL` to preserve an existing TTL.
- For multiple keys needing the same expiration, use `MULTI`, `MSET`, individual `EXPIRE` commands, and `EXEC` on the same Redis node/slot.
- For APIs requiring complex conditions, consider a Lua script or Redis Function and verify slot constraints.
- If atomicity between values and expirations is unnecessary, batch/pipeline individual `SET ... EX` commands and accept the failure model of independent commands.

Simple transaction example on standalone Redis:

```redis
MULTI
MSET lab:multi:exp:a "A" lab:multi:exp:b "B"
EXPIRE lab:multi:exp:a 300
EXPIRE lab:multi:exp:b 300
EXEC
```

At `EXEC`, Redis executes the queued commands consecutively without interleaving commands from other clients. However, Redis transactions **do not provide general rollback on runtime errors**; you must understand input preconditions and error handling. In Redis Cluster, all keys accessed by the group must obey hash slot rules.

If using `SET ... KEEPTTL`, verify your Redis version; that option applies to individual `SET` commands and does not turn `MSET` into a bulk TTL-preserving operation.

## 8. Key Naming Design and Group Access

Key names should clearly express namespace, data type, and business identifier. Example:

```text
cache:product:17:price
cache:product:17:currency
cache:product:17:stock
cache:product:18:price
```

To fetch display info for two products, the application can call `MGET` for the needed keys. However, each independent field adds another key. If price/currency/stock are always updated together, evaluate whether a single Hash or a JSON String representing the full record is cleaner.

Establish clear conventions for:

- **Data type:** which namespaces hold Strings so `MGET` does not return `nil` due to an unexpected Hash.
- **TTL:** whether keys expire independently or together, and whether refreshes accidentally strip TTLs.
- **Schema versioning:** when cache layouts change, consider `cache:v2:...` to avoid reading stale formats.
- **Key ownership:** which service reads/writes each key and whether overwrites are allowed.
- **Data size:** small String values keep `MGET` replies compact; large payloads should be paginated or split appropriately.

A frequently read key is not automatically slow just for being "hot." However, if high concurrency repeatedly calls `MGET` on the same key group or a large String, network bandwidth, cache misses, or load on a Redis node can become a bottleneck. Measure actual access patterns before re-sharding your model.

## 9. Redis Cluster: Multi-Key Operations Must Respect Hash Slots

Redis Cluster partitions keys across **16,384 hash slots**. In standard Open Source Redis Cluster mode, a multi-key command such as `MSET`/`MGET` requires all keys to belong to the **same slot**. Passing keys from different slots causes the server to return:

```text
CROSSSLOT Keys in request don't hash to the same slot
```

Keys sharing a common prefix **do not automatically map to the same slot**:

```text
user:17:name
user:17:city
```

To force related keys into the same slot, use a **hash tag**, which is the substring enclosed in curly braces:

```text
user:{17}:name
user:{17}:city
user:{17}:tier
```

Redis computes the hash slot from the substring `17` inside the braces, placing these keys in the same slot in standard Redis Cluster. You can verify this in a Cluster environment:

```redis
CLUSTER KEYSLOT user:{17}:name
CLUSTER KEYSLOT user:{17}:city
```

Both commands return the same slot number. Then `MGET user:{17}:name user:{17}:city` and `MSET` over that group satisfy the slot constraint.

### 9.1. Overly Broad Hash Tags Can Create Hot Slots

Do not put **all** application data under `{all}` or a single shared hash tag merely so every `MGET` works. Doing so forces huge numbers of keys into one slot, defeating load and memory distribution across nodes. Scope tags to the **business aggregate that genuinely requires atomic multi-key operations**, such as one user, one order, or a bounded aggregate.

Example:

```text
order:{1001}:header
order:{1001}:status
order:{1002}:header
order:{1002}:status
```

Grouping by order allows reading/writing an order's keys in one slot without pinning every order in the system onto one node. Still, if a single order generates huge numbers of keys or absorbs disproportionate traffic, that individual order can still create a hotspot.

### 9.2. Cluster Drivers May Provide Additional Helpers

Some cluster-aware clients support splitting commands by node/slot and aggregating results. Distinguish clearly between:

- **Native single-slot `MGET`/`MSET`:** a single command with guarantees scoped to that Redis node.
- **Library splitting across multiple nodes:** convenient API ergonomics, but does not offer cross-node atomicity.
- **Multi-node pipelining:** reduces network wait overhead, yet does not turn multiple commands into a cluster-wide transaction.

Exact behavior of `JedisCluster`, Lettuce, or Redis Cloud depends on client/server versions and deployment mode. When multi-key operations are needed, consult both Redis Cluster documentation and your driver's docs.

## 10. Java Jedis: Reading and Writing Multiple String Keys

Minimal example with Jedis against a **standalone test Redis** at `127.0.0.1:6379`. Configure the Jedis dependency matching your project version; the example focuses on passing keys and handling results.

```java
import redis.clients.jedis.Jedis;
import java.util.List;

public class MultiKeyDemo {
    public static void main(String[] args) {
        String nameKey = "lab:multi:{17}:name";
        String cityKey = "lab:multi:{17}:city";
        String missingKey = "lab:multi:{17}:unknown";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            // Single command writing two String keys.
            String status = jedis.mset(
                    nameKey, "An",
                    cityKey, "Hue");
            System.out.println("MSET = " + status);

            // Single command reading three keys, results preserve key order.
            List<String> values = jedis.mget(nameKey, missingKey, cityKey);
            String[] keys = {nameKey, missingKey, cityKey};

            for (int i = 0; i < keys.length; i++) {
                String value = values.get(i);
                System.out.printf("%s = %s%n",
                        keys[i],
                        value == null ? "<missing or non-string>" : value);
            }

            // Clean up only the keys created by this example.
            jedis.unlink(nameKey, cityKey);
        }
    }
}
```

Illustrative output:

```text
MSET = OK
lab:multi:{17}:name = An
lab:multi:{17}:unknown = <missing or non-string>
lab:multi:{17}:city = Hue
```

The example uses consistent hash tags so the keys would still share a slot if moved to Cluster; **`new Jedis(...)` itself connects to standalone Redis** and does not handle Cluster topology automatically. In real applications, configure ACL/TLS, connect/command timeouts, connection pooling, or a lifecycle-managed client. Never open a new TCP connection per HTTP request.

### 10.1. Mapping Results Back to Keys and Bounding Batches

APIs often prefer a map rather than a positional list of values. The helper below fetches at most 100 keys per call, preserves order, and does not accidentally drop keys whose value is `null`.

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import redis.clients.jedis.Jedis;

public class BatchReader {
    public static Map<String, String> getMany(
            Jedis jedis, List<String> keys) {

        if (keys.isEmpty()) {
            return Map.of();
        }
        if (keys.size() > 100) {
            throw new IllegalArgumentException("Too many keys in one batch");
        }

        List<String> values = jedis.mget(keys.toArray(new String[0]));
        Map<String, String> result = new LinkedHashMap<>();

        for (int i = 0; i < keys.size(); i++) {
            result.put(keys.get(i), values.get(i));
        }
        return result;
    }
}
```

Note: `Map.of` forbids `null` values, though it is only used here for an empty map; `LinkedHashMap` permits `null` values. Duplicate keys in the input overwrite the same map entry; if **every request position** must be preserved, return a list of key–value entries or reject duplicate keys. For large key sets, split into multiple batches and bound total request size. On Cluster, this method assumes all keys in the batch share a slot and the client API supports the operation.

## 11. Practical Scenario: Fetching Multiple Cache Entries for a Product Listing Page

A listing page displays 24 products, each with a summary JSON stored under a key:

```text
cache:product:101:summary
cache:product:102:summary
...
cache:product:124:summary
```

Assuming standalone Redis, the application can:

1. Build the list of 24 keys in the exact display order of the products.
2. Call `MGET` on all 24 keys in one request.
3. Pair values by index; mark any `nil` entry as a cache miss.
4. Query the backing database only for the products missing from the cache.
5. Populate the cache with an appropriate TTL and return the assembled results in the original order.

Example processing flow:

```mermaid
flowchart TD
    A[List of 24 product IDs] --> B[Build ordered key list]
    B --> C[MGET 24 keys]
    C --> D[Pair by position]
    D --> E{Value present?}
    E -->|Yes| F[Read cached JSON]
    E -->|No| G[Fetch data from backing DB]
    G --> H[Cache back with TTL]
    F --> I[Assemble response]
    H --> I
```

**Cluster challenge:** keys for 24 distinct products will normally map to different slots. You cannot rely on a native cross-slot `MGET` in standard Redis Cluster. Options include splitting batches by slot/node via a cluster-aware client or adjusting the data model to read valid groups. Do not put all product IDs under the same hash tag solely to issue a single `MGET` if that defeats load distribution.

**TTL challenge:** if the cache expires after 5 minutes, use `SET ... EX 300` per key or an explicitly designed multi-key write-with-TTL workflow. Using `MSET` to refresh 24 keys while forgetting TTL leaves them living indefinitely until deleted or evicted.

**Stampede challenge:** when many concurrent requests observe `nil` across a group of keys, they may hit the database simultaneously. Mitigations include TTL jitter, bounding concurrent rebuilds, or coordinating cache misses. `MGET` reduces round-trips, but it does not by itself prevent cache stampedes.

## 12. Ensuring Correctness Under Concurrent Updates

### 12.1. An Atomic MGET Does Not Guarantee the System Data Is Always Latest

In standalone Redis, `MGET` reads the keys within a single command, preventing another client from modifying keys between internal reads. However, the returned data can become stale the instant Java receives the reply: another writer may execute `MSET` or `SET` right after the read completes. This is normal behavior in concurrent systems.

If business steps require a **consistent version** across multiple operations, consider storing the data as a single aggregate, embedding a version field in the value, or using transactions/scripts with conditional checks. Never read with `MGET`, compute from old values, and write back with `MSET` assuming lost updates cannot occur.

### 12.2. A Timeout After MSET Does Not Mean the Command Failed to Run

Suppose Java sends:

```redis
MSET payment:123:state "approved" payment:123:version "2"
```

Then the connection drops before the client receives `OK`. Redis may have executed the entire command, or the command may never have reached the server. From a timeout error alone, the client cannot determine the exact state.

Retrying `MSET` with **identical immutable values** can yield the same final state if no other writer interleaved. However, retrying a stale write after another transaction has already updated the keys can **overwrite newer data**. For critical data, use idempotency keys, version numbers, workflow states, and appropriate conditional updates.

### 12.3. Do Not Treat Redis MSET as a Distributed Transaction

An `MSET` command only applies within one Redis node/slot and the Redis keys it touches. It **does not** form an atomic transaction across PostgreSQL, Kafka, external HTTP services, or a filesystem. Writing to a database and then calling `MSET` on a cache can still leave inconsistencies if failure strikes in between. Common patterns include cache invalidation, versioned keys, event/outbox pipelines, or eventual consistency workflows aligned with business requirements.

## 13. Observing Performance and Resources

| Question | Useful Metric / Tool | Interpretation |
| --- | --- | --- |
| How often do MGET/MSET commands run? | `INFO commandstats` | Call counts and Redis server execution time stats; compare deltas between samples |
| Are unusually slow MGET calls occurring? | `SLOWLOG GET` | Measures server-side command execution time only, excluding network I/O |
| Is the client slow reading replies? | `CLIENT LIST` | Inspect output buffers and connection state per version |
| Are there Redis latency spikes? | `LATENCY DOCTOR` | Depends on latency monitoring being enabled and event types |
| Total bytes/sec and connections? | `INFO stats`, `INFO clients` | Correlate with JVM and network metrics |
| Heavy load on a single key? | Analyze key patterns and app metrics | Redis may not report per-key read counts; avoid reckless production scans |
| Java slow even though Redis is fast? | p95/p99 timers, queues, pool wait, GC, RTT | Bottleneck may be client/network rather than Big-O |

Note on `SLOWLOG`: an `MGET` returning a huge payload can make Java slow to read and decode without appearing in Redis's slowlog, because slowlog excludes network transfer time. Always measure total response bytes and application peak memory as well.

Every benchmark should record **N keys**, individual value sizes, total payload, RTT, concurrent connections, update frequency, Redis configuration, Java client version, and p50/p95/p99 latencies. Never compare an `MGET` of 10 tiny keys against a `GET` of a 50 MB String and generalize which command is "better."

## 14. Lab Exercises: MSET, MGET, MSETNX, and TTL on Test Redis

Run against a Redis instance **dedicated to learning** or a database authorized for testing; all keys below use the `lab:multi:` prefix.

### 14.1. Writing and Reading Multiple Keys

```redis
MSET lab:multi:lesson:name "An" lab:multi:lesson:city "Hue" lab:multi:lesson:count "5"
MGET lab:multi:lesson:city lab:multi:lesson:name lab:multi:lesson:missing
```

Record the output list and explain why `nil` appears in the third position even though the first and second keys exist.

### 14.2. Checking Wrong-Type Keys

```redis
HSET lab:multi:lesson:profile name "An"
MGET lab:multi:lesson:profile lab:multi:lesson:name
TYPE lab:multi:lesson:profile
```

Explain why the first element of `MGET` returns `nil` while `TYPE` returns `hash`.

### 14.3. Testing MSETNX

```redis
MSETNX lab:multi:lesson:new:a "A" lab:multi:lesson:new:b "B"
MSETNX lab:multi:lesson:new:b "B2" lab:multi:lesson:new:c "C"
MGET lab:multi:lesson:new:a lab:multi:lesson:new:b lab:multi:lesson:new:c
```

Expect the two `MSETNX` calls to return `1` and `0` respectively when the `new:*` keys do not initially exist. If re-running over leftover keys, results will differ; clean up only the test keys before retrying.

### 14.4. Observing TTL When MSET Overwrites

```redis
SET lab:multi:lesson:ttl "old" EX 120
TTL lab:multi:lesson:ttl
MSET lab:multi:lesson:ttl "new" lab:multi:lesson:extra "value"
TTL lab:multi:lesson:ttl
```

Explain why the initial TTL is positive while the final TTL becomes `-1`. If more than 120 seconds pass before running `MSET`, the intermediate result could already be `-2`; run the commands sequentially in quick succession to observe the exact behavior.

### 14.5. Cleaning Up Only the Lab Keys

```redis
UNLINK lab:multi:lesson:name lab:multi:lesson:city lab:multi:lesson:count lab:multi:lesson:profile
UNLINK lab:multi:lesson:new:a lab:multi:lesson:new:b lab:multi:lesson:new:c
UNLINK lab:multi:lesson:ttl lab:multi:lesson:extra
```

Never run `FLUSHDB`, `FLUSHALL`, or `KEYS *` to clean up an exercise in a shared environment. If you ran the Java example in Section 10, the `lab:multi:{17}:*` keys were already deleted in code upon completion; if the program exited early, delete only the keys you created.

## 15. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Pairing `MGET` values in the wrong order | Assigns one entity's data to another key | Map strictly by index or use an API returning proper key–value pairs |
| Treating every `nil` as a nonexistent key | Masks data-type mismatches | Enforce namespace conventions and inspect `TYPE` during diagnostics |
| Overwriting a TTL-bearing cache key with `MSET` without reapplying TTL | Cache persists indefinitely unintentionally | Use `SET ... EX`, a transaction/script, or an explicit TTL strategy |
| Assuming separate `MSET` + `EXPIRE` calls form a transaction | Leaves a window without TTL | Wrap in `MULTI`/`EXEC` when atomicity is needed on the same slot |
| Assuming pipelined `SET` commands equal atomic `MSET` | Partial state can be observed | Use atomic commands or transactions when required |
| Sending tens of thousands of keys or oversized MBs in one command | High buffer/heap usage, p99 spikes | Cap key count and byte size per batch and measure |
| Calling `MGET` on Hash keys | Values return `nil` despite keys existing | Use `HMGET` for fields of a single Hash |
| Using keys across slots in Redis Cluster | `CROSSSLOT` client errors | Apply aggregate-scoped hash tags or split batches by slot |
| Putting all keys under one global hash tag | Hot slot, poor load distribution | Scope tags to the business aggregate that needs multi-key operations |
| Retrying stale `MSET` writes after a timeout | Can overwrite newer updates | Use idempotency, versioning, and conditional updates |

## 16. Self-Check Questions

**Question 1.** `MGET a b c` returns `["A", nil, "C"]`. Can you conclude `b` does not exist? What should you do to determine why `nil` was returned?

**Question 2.** Why can 20 sequential `GET` calls be slower than one `MGET` even though each `GET` key lookup is roughly `O(1)`? Is `MGET` `O(1)`?

**Question 3.** Does `MSET a 1 b 2` guarantee another client cannot see only the new `a` with the old `b` while the command executes? After `MSET` returns, is the data guaranteed to be persisted on disk?

**Question 4.** Redis returns `0` for `MSETNX a 1 b 2`. What does that tell you about whether any keys were written?

**Question 5.** A key has `TTL = 100` before `MSET` overwrites it. After `MSET`, what can happen to its TTL? If you want to write two keys with a 300-second TTL and no intermediate un-expired state, how should you design it?

**Question 6.** `MGET user:17:name user:17:city` returns `CROSSSLOT` on Redis Cluster. Why is sharing a key prefix insufficient, and what hash tag can be used?

**Question 7.** Both a pipeline of 5 `GET`s and a 5-key `MGET` reduce network round-trips compared to 5 sequential commands. Do they offer the same atomicity guarantee and failure model?

**Question 8.** When Java encounters a timeout on `MSET`, should it unconditionally resend the old data if another service might be updating the same keys?

**Suggested answers:** (1) No; a non-String key also returns `nil`, so verify namespace/`TYPE`. (2) Because of network round-trips and per-call overhead; `MGET` is `O(N)` in the number of keys. (3) Yes for command-level atomicity on one node, but it does not by itself guarantee durability. (4) At least one key already existed and **none** of the keys in the group were written. (5) Overwriting can drop the TTL; use a transaction combining `MSET` and `EXPIRE` or another appropriate atomic mechanism. (6) Slot assignment hashes the key; use `user:{17}:name` and `user:{17}:city`. (7) No; a pipeline remains multiple separate commands, whereas `MGET` is a single command. (8) No; evaluate staleness, idempotency, and version conditions first.

## References

- [Redis MGET — syntax, output, `O(N)`, and wrong-type keys](https://redis.io/docs/latest/commands/mget/)
- [Redis MSET — writing multiple String keys, atomicity, and overwrites](https://redis.io/docs/latest/commands/mset/)
- [Redis MSETNX — all-keys-absent condition](https://redis.io/docs/latest/commands/msetnx/)
- [Redis SET — TTL, NX/XX, and KEEPTTL](https://redis.io/docs/latest/commands/set/)
- [Redis TTL — `-1` and `-2` results](https://redis.io/docs/latest/commands/ttl/)
- [Redis pipelining — saving round-trips and batch limits](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis Cluster specification — hash slots and hash tags](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis multi-key operations — deployment-mode constraints](https://redis.io/docs/latest/develop/using-commands/multi-key-operations/)
- [Jedis — official Java client in Redis documentation](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis INFO and SLOWLOG — performance observability](https://redis.io/docs/latest/commands/info/) · [SLOWLOG](https://redis.io/docs/latest/commands/slowlog/)

These principles apply to standard Open Source Redis mechanics. When using Redis Cluster, Redis Software/Cloud, or clients with custom command-batching features, verify exact behavior against your **Redis version, deployment topology, and Java library version**, particularly regarding atomicity guarantees and multi-slot access.
