# Large-Document Update Costs and Size Limits in Redis JSON

Redis can store a complete JSON document, such as a user profile, product configuration, or order status. When an application needs to modify a small attribute inside a large document, the chosen storage model and update command determine how much data travels across the network, processing cost in Redis and Java, RAM consumption, and contention risk across concurrent requests.

There are **two very different approaches** often loosely called “storing JSON in Redis”:

1. **Redis String containing JSON text**: using regular `GET`/`SET`, where the application usually must fetch the entire string, edit the JSON, and rewrite the whole string.
2. **Redis JSON (RedisJSON/JSON capability)**: using commands like `JSON.SET`, `JSON.GET`, and `JSON.NUMINCRBY` to operate on paths inside the document.

The second approach lets many operations avoid transferring the entire document between Redis and client, **but does not mean every single-field update has O(1) cost**. Redis still has to manage the JSON tree, memory, data reallocation, change tracking, and other connected clients. An oversized document can also become a **hot key**, increasing latency and making load distribution across Redis Cluster difficult.

This lesson belongs to the **JSON** chapter of the Redis module covering String, Hash, Set, Sorted Set, Streams, TTL, persistence, caching, transactions, replication, clustering, Java clients, and performance diagnostics. The focus is **large-document update costs and size limits**, not building a full JSON query engine.

> **Environment prerequisite:** Commands prefixed with `JSON.` require a Redis version/deployment **with Redis JSON capability**, such as Redis Stack or a distribution integrating compatible functionality. A Redis Server without JSON capability will return `ERR unknown command 'JSON.SET'`. Do not confuse `JSON.SET` with String `SET`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the update cost of **monolithic String JSON** from **path-based Redis JSON updates**.
2. Understand cost layers: JSON parsing, path lookup, node replacement, RAM allocation, response serialization, network transfer, persistence, and replication.
3. Use `JSON.SET` at **root** and **path**, selective `JSON.GET`, `JSON.NUMINCRBY`, and array commands in lab exercises.
4. Explain why updating a small branch does not guarantee bounded overall document size or constant-time operations.
5. Identify risks of large arrays, deeply nested documents, multi-match paths, and full-document reads.
6. Distinguish limits by **bytes**, field/element counts, nesting depth, total keys, RAM, and throughput; avoid mistakenly applying String limits to JSON.
7. Decide when to keep a single document vs. split into multiple keys/Hashes/Streams and understand the impact on Redis Cluster.
8. Design benchmarks, metrics, and operational policies to prevent large JSON updates from degrading p95/p99 latency.

## 2. Data Model and Two Ways to Store JSON

Suppose an e-commerce system stores an order:

```json
{
  "id": "order-1001",
  "userId": "user-42",
  "status": "created",
  "total": 350000,
  "shipping": {
    "city": "Da Nang",
    "priority": false
  },
  "items": [
    {"sku": "sku-1", "qty": 2, "price": 100000},
    {"sku": "sku-2", "qty": 1, "price": 150000}
  ],
  "events": []
}
```

This structure contains small fields like `status`, but also parts that can grow over time such as `items` or `events`. If an order accumulates tens of thousands of events or huge description fields, document size can far exceed what any individual API actually needs.

### 2.1. String Containing JSON

With a standard String:

```bash
redis-cli SET demo:json:string:order:1001 '{"id":"order-1001","status":"created","total":350000}'
redis-cli GET demo:json:string:order:1001
redis-cli TYPE demo:json:string:order:1001
```

`TYPE` returns `string`. Redis treats this JSON as **a sequence of bytes**; `GET` has no knowledge of the `status` field, and `SET` writes a new String value.

Common workflow to update `status`:

```text
GET key
  -> download JSON string to Java
  -> parse entire string into an object
  -> change status
  -> serialize object back to JSON string
SET key newJson
```

**Notable cost:** Even when changing only a few bytes of `status`, the client may read/write **the entire string**, parse/serialize everything, and increase the risk of overwriting concurrent changes from other requests unless concurrency control is used.

### 2.2. Redis JSON Stored as a Path-Accessible Document

When Redis has JSON capability:

```bash
redis-cli JSON.SET demo:json:order:1001 '$' '{"id":"order-1001","userId":"user-42","status":"created","total":350000,"shipping":{"city":"Da Nang","priority":false},"items":[{"sku":"sku-1","qty":2,"price":100000},{"sku":"sku-2","qty":1,"price":150000}],"events":[]}'
redis-cli JSON.GET demo:json:order:1001 '$.status'
redis-cli TYPE demo:json:order:1001
```

With Redis JSONPath `$.status`, `JSON.GET` typically returns an **array containing matched results**, e.g., `["created"]`, even when only one field is selected. `TYPE` returns the Redis JSON data type for that deployment, not `string` like the previous text-storage approach.

To change a small field:

```bash
redis-cli JSON.SET demo:json:order:1001 '$.status' '"packed"'
redis-cli JSON.GET demo:json:order:1001 '$.status'
```

`'"packed"'` is **a valid JSON string value**. Passing `packed` without JSON quotes can cause Redis to return a value parse error because it is not a valid JSON string.

**Primary benefit:** the client sends a small path and new value instead of transferring the full document over the network. However, Redis still performs work on the internal JSON data structure; do not assume CPU/RAM cost of the operation is always proportional solely to the new value's byte length.

## 3. What Does a Real Update Actually Cost?

Suppose:

- `D` is the serialized JSON document size in bytes.
- `d` is the size of the branch/value being updated.
- `P` is the cost of locating and evaluating the JSONPath.
- `M` is the number of locations matched by the JSONPath.
- `R` is the size of data returned to the client.

Multiple cost layers can add up together:

| Layer | String JSON with GET/SET | Path-based Redis JSON |
| --- | --- | --- |
| **Client → Redis** | Resends full document on `SET` | Usually sends only path and updated value |
| **Redis → client** | `GET` returns full document | `JSON.GET` can return only the queried branch |
| **Java CPU** | Parses and serializes full document | Can parse only small value/response |
| **Redis CPU** | Writes new String; handles value memory | Evaluates path, mutates JSON tree/nodes, manages internal structure |
| **Redis RAM** | String value and key overhead | JSON tree/subnodes, structural overhead, allocator overhead |
| **Persistence/replication** | Records full-replacement command/data per config | Records JSON mutation command and data/protocol impact; RDB still persists state |
| **Concurrency** | Separate GET–modify–SET can lose updates | Single path-update command is command-atomic; multi-command flows still need control |

```mermaid
flowchart LR
    Client["Java API"] --> Choice{"How is JSON stored?"}
    Choice -->|"String"| Full["GET entire doc<br/>parse + modify + serialize<br/>SET entire doc"]
    Choice -->|"Redis JSON"| Path["JSON.SET key $.status value<br/>send path + new value"]
    Full --> Redis["Redis server"]
    Path --> Redis
    Redis --> Memory["CPU / RAM / allocator"]
    Redis --> Durable["Persistence / replication"]
```

### 3.1. Traffic Estimate to See the Difference

Suppose a serialized JSON document is **1 MiB**, whereas updating `status` needs a payload under **100 bytes**.

- With String `GET + SET`, without compression or other optimizations, one update can transfer **roughly 1 MiB from Redis to Java and 1 MiB from Java to Redis**. Total payload is around 2 MiB, excluding protocol metadata.
- With `JSON.SET key '$.status' ...`, the request carries a small path and new value, and the reply is tiny. **Update-path traffic** can drop dramatically.
- If the application immediately calls `JSON.GET key '$'` to download the entire document afterwards, those traffic savings are reduced accordingly.

At 100 updates/second, **just the GET + SET payload** under the String assumption reaches about **200 MiB/second** combined bidirectional traffic, before counting other queries. This is an illustrative calculation, not a benchmark or Redis limit.

### 3.2. Do Not Equate Serialized JSON Size with Internal RAM

A 1 MiB serialized JSON **does not equal** exactly 1 MiB of Redis RAM:

- Redis JSON may use tree structures and multiple internal objects.
- Field names, nodes, numbers, arrays/objects, and the allocator carry overhead.
- Memory can fragment; `used_memory_rss` can differ from `used_memory`.
- String JSON also has overhead, though typically with a different storage layout than a Redis JSON tree.
- Replicas, buffers, AOF, and RDB snapshots further increase total system resource requirements.

Therefore, design limits must be based on **actually observed sizes**, not solely JSON file length before writing.

## 4. `JSON.SET` at Root vs. Path Updates

### 4.1. Replacing **the Entire Document** at Root

```bash
redis-cli JSON.SET demo:json:order:1001 '$' '{"id":"order-1001","status":"shipped","total":350000,"shipping":{"city":"Da Nang","priority":false,"address":"A1"},"items":[],"events":[]}'
```

The `'$'` path represents the **root document**. This command replaces the root value with the new object. Any fields omitted from the new document **no longer exist** at root.

**Risk:** If a request sends back an object missing `shipping` or `userId` due to an incomplete DTO, replacing root can **drop fields** relied upon by another service. This is a data-design bug, not a JSON parser bug.

### 4.2. Editing a Small Value at an Existing Path

```bash
redis-cli JSON.SET demo:json:order:1001 '$.status' '"delivered"'
redis-cli JSON.GET demo:json:order:1001 '$.status'
```

In this example, `status` already exists in the document. A path-based `JSON.SET` targets only the matching value. For documents with huge branches that only need small status updates, this typically avoids sending the whole document over the network.

Still, Redis may need to:

1. Locate the path in the JSON tree.
2. Identify the replaced node/branch.
3. Allocate or free memory when the new value differs in size.
4. Update required metadata so the tree remains valid.
5. Handle related persistence/replication work.

**Never claim:** “Changing one field is O(1) for every document and every path.” Cost varies by structure, node count, path, and implementation version. Measure with realistic document sizes.

### 4.3. Updating an Object Branch Instead of a Scalar

Example:

```bash
redis-cli JSON.SET demo:json:order:1001 '$.shipping' '{"city":"Hue","priority":true}'
```

This replaces **the entire `shipping` branch**, not just `city`. Given the data from Section 4.1, the `address` field inside that branch is removed because the new object omits it; if the branch also held `postalCode`, that disappears too.

When only one field needs updating, prefer a deeper path whenever the existing structure permits:

```bash
redis-cli JSON.SET demo:json:order:1001 '$.shipping.city' '"Hue"'
```

The goal is updating **the smallest business-meaningful unit of data**, without accidentally replacing an entire branch or root.

### 4.4. Nonexistent Paths and Creating New Fields

JSONPath rules for matching/writing differ from some Java object-manipulation APIs. To create a new field, **the parent must be valid according to Redis JSON capabilities**; do not assume `JSON.SET key '$.a.b.c' value` will automatically create intermediate objects if `a` or `b` does not exist.

After a conditional operation, inspect `OK`/nil or errors according to the command and version; never interpret an unmatched path as a successful update.

## 5. Complexity: Distinguishing Small Operations From Large Structures

JSON commands do not have **one single complexity figure for all cases**. The learning goal is recognizing **which portion of data must be traversed, mutated, or returned**.

| Operation | Cost to watch | Risk when document is large |
| --- | --- | --- |
| `JSON.SET key '$' bigDoc` | Parse, build/update large document, replace root | High CPU, RAM, heavy allocation/writes |
| `JSON.SET key '$.status' '"ok"'` | Locate path and update matched node | Usually cheaper than root replacement, not guaranteed global O(1) |
| `JSON.GET key '$'` | Serialize and return **entire document** | Large response, bandwidth, Java heap/GC |
| `JSON.GET key '$.status'` | Locate and return matched value | Good for small projections; complex paths still cost |
| `JSON.GET key '$..status'` | Recursive query can match multiple locations | May traverse many nodes and generate large responses |
| `JSON.ARRAPPEND` | Locate array and append element | Unbounded array growth inflates RAM and future reads |
| `JSON.ARRINSERT` | Insert at array position | May shift/adjust many trailing elements |
| `JSON.ARRTRIM` / `JSON.ARRPOP` | Remove or keep slice of elements | Operations on large arrays can carry notable cost |
| `JSON.NUMINCRBY` | Locate number and increment | Avoids client read–modify–write; still a JSON command |
| `JSON.DEL` | Delete node/branch or whole key by path | Deleting a large branch frees many objects |

**Note on Big-O:** Published complexity for each command can depend on whether the JSONPath matches **one value** or **multiple values**, as well as the size of the source/target branch. Do not apply a blanket formula like `O(log N)` or `O(1)` to all JSON commands. For a query returning `M` bytes, serializing and transmitting `M` bytes alone creates a minimum cost proportional to response size.

### 5.1. Multi-Match JSONPaths Can Cause Cost Spikes

Example:

```bash
redis-cli JSON.GET demo:json:order:1001 '$.items[*].sku'
redis-cli JSON.GET demo:json:order:1001 '$..status'
```

- `'$.items[*].sku'` iterates through elements of `items` to extract `sku`.
- `'$..status'` searches for `status` across multiple nesting levels; on documents with thousands of nodes, the search scope can be far broader than `'$.status'`.
- If an update command uses a path matching **multiple nodes**, it may mutate multiple locations in one command.

Do not mistake wildcard paths for an “index” allowing Redis to skip irrelevant nodes. Redis JSON is a document model; frequent filtering by attribute across **many keys** likely needs a dedicated index/query engine instead of arbitrary document scans.

## 6. Large Documents: Which Dimensions Must Be Bounded

Do not ask solely “how many MB max can Redis JSON hold?” and design right up to that number. Different limits can become bottlenecks much earlier.

| Limit category | How it manifests | What to verify |
| --- | --- | --- |
| **Serialized payload size** | Huge JSON strings sent/received | Request/response limits of API, client, gateway |
| **RAM for one JSON key** | JSON tree, field names, arrays, allocator overhead | `MEMORY USAGE key` and Redis JSON-appropriate metrics |
| **Total instance RAM** | Multiplied across many documents, plus buffers and other data | `maxmemory`, `INFO memory`, headroom |
| **Protocol/input limits** | Oversized JSON argument rejected | Configuration and limits of Redis release/capability |
| **Node count and depth limits** | Deeply nested or overly wide objects/arrays | Parser/implementation/stack/CPU limits, version tests |
| **Network bandwidth** | `JSON.GET '$'` returning megabytes on hot paths | Network throughput, client timeouts, ingress/egress |
| **CPU and event-loop latency** | Heavy JSON commands blocking execution | p95/p99, `SLOWLOG`, `INFO commandstats` |
| **Replication/persistence** | Snapshot, AOF rewrite, replica catch-up overhead | RDB/AOF config, fork/COW, replication backlog |
| **Redis Cluster** | One document is one key on one hash slot | Hot key/hot slot, horizontal scaling limits |
| **Java client** | Parsing large responses drives allocations and GC | Heap, allocation rate, pause times, OOM |

### 6.1. Do Not Misuse String's Limit as a “Fixed JSON Limit”

In many Redis releases, a **String value** has a familiar default limit such as **512 MiB**. However, Redis JSON has its own data model, protocol handling, and execution constraints; **never assume** every JSON document can always reach 512 MiB, or that every larger document fails via the exact same mechanism.

Actual usable limits depend on the Redis version and JSON capability, protocol argument limits, server configuration, available RAM, client, and hosting platform. This lesson **does not state an unverified universal “JSON hard limit”**. Check version-specific documentation and run bounded tests in an isolated environment.

In production, **application-enforced document caps** should usually be **far smaller** than the highest technically writable limit. A document that happens to fit in storage is not necessarily safe to read/write hundreds of times per second.

### 6.2. JSON Byte Size Does Not Reflect Key Count

Suppose a system holds **50,000 documents**, each about **500 KB serialized**:

\[
50{,}000 \times 500{,}000
= 25{,}000{,}000{,}000\text{ bytes}
\approx 25\text{ GB}
\]

This is already **25 GB of decimal JSON payload** before counting internal trees, key overhead, buffers, and replication. “Each key is only 500 KB” does not mean an instance with a few GB of RAM can hold that quantity.

### 6.3. Field and Element Count Limits Also Matter

Two 1 MiB documents can behave very differently:

- Document A has one `description` field containing a very long string.
- Document B has 30,000 sub-objects and 100,000 small key names.
- Document C has an array containing tens of thousands of continuously appended events.

Parsing CPU, structural overhead, query cost, and array operation costs can differ dramatically. Set **multiple bounds**: total serialized bytes, max array elements, document depth, child object count, and max per-field size.

## 7. Large Arrays Are an Easily Overlooked Source of Cost Growth

Suppose an application appends status history into `events` inside the order document. Initially there are only a few events, but over months the array grows to tens of thousands of elements.

### 7.1. Continuous Appends to an Array

```bash
redis-cli JSON.ARRAPPEND demo:json:order:1001 '$.events' '{"type":"packed","at":1730000000000}'
redis-cli JSON.ARRAPPEND demo:json:order:1001 '$.events' '{"type":"shipped","at":1730000010000}'
redis-cli JSON.ARRLEN demo:json:order:1001 '$.events'
```

Each `JSON.ARRAPPEND` alters the array structure at the path. Even though the Java API sends only one tiny event, **the document and RAM keep growing**; future `JSON.GET '$'` calls must return the entire accumulated history.

With very large arrays, mid-array insertion (`JSON.ARRINSERT`), trimming (`JSON.ARRTRIM`), or reading the whole array can all incur substantial cost.

### 7.2. Trimming an Array Is Not Automatically “Keep Latest N Events”

Example:

```bash
redis-cli JSON.ARRTRIM demo:json:order:1001 '$.events' 0 1
```

This keeps **positions 0 through 1** of the array—the **first** two elements if they exist. If the application **appends new elements to the end**, this retains **the oldest elements**, not **the two newest elements**.

To cap to the latest N events, the application must compute positions from current length or pick a better-suited data structure. If multiple writers append concurrently, a separate `ARRLEN → compute indexes → ARRTRIM` sequence can race. Design an atomic update when strict caps are required.

### 7.3. When History Grows Continuously: Split It Out of the Document

A cleaner design is often:

```text
order:{1001}:doc      -> Redis JSON, current order details
order:{1001}:events   -> Redis Stream (or bounded List)
```

- JSON stores current state and attributes commonly read together.
- Stream holds events with IDs, supporting `XADD`/`XRANGE`/consumer groups as needed.
- List fits **the latest N events**, e.g., `LPUSH + LTRIM`.
- Sorted Set fits timestamp-score lookups and range trimming.
- Primary database fits long-term retention, auditing, and compliance histories.

Splitting also requires defining consistency between the document and event stream, especially if the keys map to different Cluster slots.

## 8. Numeric Updates and Multi-Writer Contention

A common mistake is using multiple separate commands to increment a number:

```text
Worker A: JSON.GET '$.retryCount' -> [2]
Worker B: JSON.GET '$.retryCount' -> [2]
Worker A: JSON.SET '$.retryCount' 3
Worker B: JSON.SET '$.retryCount' 3
Final result = 3 instead of 4
```

Each single Redis command executes atomically on the node, but **a multi-command read–compute–write flow is not atomic**.

If the field is numeric and only needs an increment:

```bash
redis-cli JSON.SET demo:json:order:1001 '$.retryCount' '2'
redis-cli JSON.NUMINCRBY demo:json:order:1001 '$.retryCount' 1
redis-cli JSON.NUMINCRBY demo:json:order:1001 '$.retryCount' 1
redis-cli JSON.GET demo:json:order:1001 '$.retryCount'
```

Assuming no other updates intervene, the final value is **4**. `JSON.NUMINCRBY` performs the increment in a single Redis command, avoiding the lost update of `JSON.GET` then `JSON.SET` for simple increments.

**Do not overgeneralize:** Atomic single-field increments do not replace complex business rules like “if status is created, transition to packed and record an event together” when multiple fields must be checked and modified atomically. That may require versioning, `WATCH` transactions, scripts/Redis Functions if supported, or transactional handling in the primary database.

### 8.1. JSONPath Updates Can Match Multiple Nodes

A path with wildcards or recursive descent can match multiple positions. If an update targets **one order status**, never use broad paths like `'$..status'` when the document also contains `shipping.status` and `payment.status`.

Broad updates can modify unintended nodes, burn extra CPU, and complicate change verification. Use explicit schema-aligned paths and verify command match counts/responses when appropriate.

## 9. Not Every Query Should Fetch the Whole Document

### 9.1. Project Only Needed Fields

If a list screen only needs order status and total amount:

```bash
redis-cli JSON.GET demo:json:order:1001 '$.status' '$.total'
```

Redis JSON can return only the values matching those paths instead of `items` and `events`. The response format when specifying **multiple paths** does not necessarily match the original root JSON document, because RedisJSON must key results by path and match array.

In Java, parse responses according to the JSONPath format and client version; do not assume `JSON.GET '$.status'` always returns a bare scalar string.

### 9.2. Read the Full Document Only When Genuinely Needed

```bash
redis-cli JSON.GET demo:json:order:1001 '$'
```

This query makes sense for a detail view needing nearly all fields of a **small, size-bounded** document. With documents holding thousands of events, fetching root can drive up:

- Redis latency from serializing/packaging the response.
- Bandwidth and buffers on both Redis and client.
- Heap allocation, JSON parsing, and GC on Java.
- Overall request latency.
- Timeout risk when called repeatedly under concurrency.

A **lightweight path update** cannot save a system if **every read request still downloads the entire oversized document**.

### 9.3. JSON Does Not Automatically Index Every Field Across Keys

`JSON.GET key path` looks up data inside **one known key**. If business logic asks “find all orders with status=packed”, core RedisJSON does not automatically provide a system-wide index/scan equivalent to SQL.

You can maintain separate Set/ZSET indexes or use a compatible search/indexing capability if your platform provides it. However, indexes carry update overhead and require synchronization rules; **do not conflate index cost with JSON document cost without measuring both**.

## 10. TTL, Retention, and Deleting Large Branches

Redis normally manages TTL at the **key level**, rather than automatically assigning independent TTLs to individual JSON fields inside a document.

```bash
redis-cli EXPIRE demo:json:order:1001 3600
redis-cli TTL demo:json:order:1001
redis-cli JSON.SET demo:json:order:1001 '$.status' '"ready"'
redis-cli TTL demo:json:order:1001
```

After modifying a document, **verify actual TTL behavior** on your version and write paths; do not assume String `SET` behavior applies identically to every JSON command. If business logic requires refreshing expiration, apply an explicit `EXPIRE` policy.

### 10.1. Deleting a Branch Differs From Deleting a Key

```bash
redis-cli JSON.DEL demo:json:order:1001 '$.shipping'
redis-cli JSON.GET demo:json:order:1001 '$'
```

`JSON.DEL` by path removes the corresponding node in the document if present. Deleting at root can **delete the entire JSON key**; check paths carefully.

When deleting a very large branch:

- Redis must process the affected nodes and free/reclaim memory.
- Drops in `MEMORY USAGE` may not immediately translate to OS RSS reclamation.
- Persistence, replication, and other clients can feel the impact.
- If APIs read the deleted path, applications must handle missing paths cleanly.

For data with strict timed deletion or compliance mandates, TTL/key deletion does not replace backup, replica, retention, or deletion-verification controls.

## 11. Redis Cluster: Large Documents Do Not Auto-Split Across Shards

In Redis Cluster, **one key maps to one hash slot**. A JSON document, even with millions of nodes, still lives under **one key** stored on the node owning that slot.

```mermaid
flowchart TB
    App["Java Application"] --> Cluster["Redis Cluster"]
    Cluster --> A["Primary A"]
    Cluster --> B["Primary B"]
    Cluster --> C["Primary C"]
    A --> Hot["order:{tenant42}:big-document<br/>entire JSON tree in one key"]
    B --> Other["order:{tenant99}:doc:*"]
    C --> More["order:{tenant10}:doc:*"]
```

Consequences:

1. Adding more primaries **does not split a single JSON key** across shards.
2. A heavily read/written large document can become a **hot key**, saturating the primary owning its slot.
3. Splitting data into multiple keys by entity, tenant, module, or mutability can shrink each document and spread load.
4. If a transaction/script must operate on **multiple keys** in Cluster, those keys must satisfy **same-hash-slot** requirements for the commands used.
5. Hash tags like `{order1001}` co-locate related keys in one slot, but overusing a single `{global}` tag pins everything onto one slot and defeats horizontal scaling.

Example lifecycle split:

```text
order:{1001}:summary
order:{1001}:shipping
order:{1001}:events
```

Here, a shared hash tag makes **operations needing same-slot placement** easy to coordinate, though if a single hot order outgrows one primary, consider avoiding forcing every piece into the same slot. That is a **trade-off between simple atomicity and horizontal scalability**.

### 11.1. Avoid Mechanical Over-Splitting

Do not split a document into ten keys the moment it crosses a few kilobytes. Over-splitting forces a single request to read many keys, increases round trips, complicates TTL management, and pushes join logic onto the application.

Choose boundaries by **shared read/write frequency**, **shared lifecycle**, **consistency scope**, and **scaling requirements**. A small object frequently read whole may remain a single JSON key.

## 12. Comparing Redis JSON, Hash, and Other Structures

| Requirement | Redis JSON | Redis Hash | Other structure/store |
| --- | --- | --- | --- |
| Nested objects, arrays, familiar JSON schema | **Good fit** | Must encode nested structures manually | Document DB if deep queries/durability needed |
| Update one scalar field | `JSON.SET` by path | `HSET` by field | String JSON typically requires replacing whole string |
| Read a few known fields | `JSON.GET` by path | `HMGET` | Depends on workload |
| Frequently updated counter | `JSON.NUMINCRBY` | `HINCRBY` | Integer String and `INCR` |
| Unbounded event history | **Do not cram endlessly into an array** | Poor fit for queues | **Stream**, event store, or DB |
| Latest N records list | Possible, but array management gets awkward | Poor fit | List + `LPUSH/LTRIM` |
| Score-based leaderboard | No built-in rank queries | No built-in rank | **Sorted Set** |
| Attribute search across many objects | Requires extra index/query support | Requires extra index | Search engine/DB or dedicated index |
| Object with large binary blobs | Not ideal | Not ideal | Object storage + ID/URL in Redis |
| Independent TTL per part | Not built-in per JSON field | Key-level TTL; field expiry depends on version | Split keys by lifecycle or another model |

### 12.1. Do Not Choose JSON Just Because the HTTP Payload Is JSON

An HTTP API may return JSON, but Redis does not have to store that exact monolithic document. For example, an endpoint may need `order.status` and `order.total`, updating status hundreds of times per second, while `auditEvents` is massive.

An easily optimized architecture is:

```text
order:{1001}:summary      -> Hash or small Redis JSON
order:{1001}:items        -> Separate Redis JSON/Hash, updated rarely
order:{1001}:events       -> Stream or primary history store
order:{1001}:attachments  -> ID/URL references to object storage
```

The API can still assemble data from multiple sources into JSON for the response, **without keeping everything inside one giant JSON key**.

## 13. Java Client: Avoiding Full-Document Read–Modify–Write

In Java, many libraries offer Redis JSON APIs or allow sending commands directly when the server has JSON capability. Class names, path syntax, and return types vary across **Jedis/Lettuce/Redis Stack client** versions, so verify your actual dependencies.

### 13.1. Problem-Prone Pattern: String JSON with GET/SET

Java pseudocode:

```java
// Redis stores a String containing JSON:
String raw = redis.get("order:1001");
Order order = objectMapper.readValue(raw, Order.class);
order.setStatus("packed");
redis.set("order:1001", objectMapper.writeValueAsString(order));
```

This snippet illustrates the data flow, **not a complete program**. Issues:

- `GET` and `SET` transfer the entire document.
- `ObjectMapper` must parse and serialize the entire document.
- If another client updates `total` between `GET` and `SET`, the new `total` can be overwritten with the stale value.
- String `SET` without proper TTL handling can drop existing expiration; write paths must define TTL behavior explicitly.

### 13.2. Pattern Using Redis JSON Paths

Client-agnostic pseudocode:

```java
String key = "order:1001";

// Idea: client sends the corresponding Redis JSON command.
// JSON.SET order:1001 $.status "\"packed\""
redisJson.set(key, "$.status", "\"packed\"");

// Fetch only the needed field without downloading the whole document.
// JSON.GET order:1001 $.status
String statusJson = redisJson.get(key, "$.status");
```

Here `redisJson` is a **hypothetical application-layer adapter**, not a default Lettuce/Jedis API name. The example highlights request-size differences. When implementing, pick a library supporting RedisJSON for your version, check how JSONPath arrays are returned, and handle nulls/exceptions/timeouts.

### 13.3. Size and Concurrency Guardrails in Java

A production service should enforce guardrails:

```java
// Pseudocode - bounding check before writing a JSON document.
void validateDocument(JsonNode document) {
    if (estimateSerializedBytes(document) > MAX_DOC_BYTES) {
        throw new IllegalArgumentException("Document too large");
    }
    if (document.path("events").size() > MAX_EVENTS) {
        throw new IllegalArgumentException("Too many embedded events");
    }
    if (depth(document) > MAX_JSON_DEPTH) {
        throw new IllegalArgumentException("JSON nesting too deep");
    }
}
```

`estimateSerializedBytes`, `depth`, and the constants are **application functions/policies you implement**, not built-in Redis APIs. For strict bounds, measure UTF-8 bytes after serialization and account for concurrent modifications occurring since validation.

With multiple writers, ensure:

- Use atomic increments or path mutations when changing a single field.
- Use **versioning/optimistic locking** for multi-step read–compute–write flows.
- Configure timeouts, bounded retries, and avoid blindly retrying non-idempotent operations.
- Limit client response sizes and avoid logging full sensitive documents.
- Monitor Java heap, allocation rate, and GC pauses during JSON serialization.

## 14. Lab: Comparing Root Update vs. Path Update

**Goal:** observe differences in payload size and mutation scope, not to treat a handful of CLI commands as a rigorous benchmark.

Run against a **JSON-capable** lab Redis instance; the examples below assume Bash-style quoting (single quotes protecting JSON). Adjust quoting for PowerShell or other shells.

### Step 1. Create the sample document

```bash
redis-cli JSON.SET demo:json:lab:doc '$' '{"id":"doc-1","status":"new","price":100,"metadata":{"source":"demo","region":"north"},"items":[{"sku":"a","qty":2},{"sku":"b","qty":1}],"events":[]}'
redis-cli JSON.GET demo:json:lab:doc '$'
redis-cli JSON.TYPE demo:json:lab:doc '$'
```

`JSON.TYPE` returns the JSON type at the path; this document's root is an object. `JSON.GET '$'` returns an array containing the root object per JSONPath semantics.

### Step 2. Edit a small field

```bash
redis-cli JSON.SET demo:json:lab:doc '$.status' '"packed"'
redis-cli JSON.GET demo:json:lab:doc '$.status'
redis-cli JSON.GET demo:json:lab:doc '$.metadata'
```

`status` changes to `packed`, while `metadata` remains untouched when updating the exact path.

### Step 3. Replace the whole root with another document

```bash
redis-cli JSON.SET demo:json:lab:doc '$' '{"id":"doc-1","status":"shipped","events":[]}'
redis-cli JSON.GET demo:json:lab:doc '$'
redis-cli JSON.GET demo:json:lab:doc '$.metadata'
```

`metadata`, `items`, and `price` **are gone** because root was replaced by a new object holding only three fields. That is the hazard of root updates when a service submits a partial DTO.

### Step 4. Measure memory in a controlled way

```bash
redis-cli MEMORY USAGE demo:json:lab:doc
redis-cli JSON.DEBUG MEMORY demo:json:lab:doc
redis-cli INFO memory
redis-cli INFO commandstats
```

`MEMORY USAGE` estimates the RAM Redis assigns to the key. `JSON.DEBUG MEMORY` is a specialized command in supporting RedisJSON implementations for inspecting JSON memory; verify syntax and output format for your version. Never assume the number matches the string length of `JSON.GET`.

To test large-document impact, use **controlled synthetic data in a test environment**—never create a multi-hundred-MB document in production just to “see how much Redis can take”.

### Step 5. Verify results and clean up lab key

```bash
redis-cli JSON.GET demo:json:lab:doc '$.status'
redis-cli DEL demo:json:lab:doc
```

Delete only the lab key. Do not run `FLUSHDB`/`FLUSHALL` on a shared instance.

## 15. Designing Benchmarks and Threshold Rules

Evaluating JSON costs should compare **at least three workloads** using realistic data distributions:

1. **Monolithic String GET–parse–SET**.
2. **Small-path Redis JSON SET**, without reading the whole document.
3. **Redis JSON root GET / root update** when APIs truly must use the full document.

### 15.1. Test Matrix

| Variable | Levels to test | What to observe |
| --- | --- | --- |
| Document size | Small, medium, large matching real data | p50/p95/p99, memory, timeouts |
| Document shape | Long strings, many fields, large arrays/deep nesting | Varying CPU and structural overhead |
| Update scope | Scalar, object branch, array, root | Cost depends on modified portion |
| Frequency | Low, moderate, and peak load | Hot keys, queueing, CPU saturation |
| Concurrent writers | 1, 10, 100 clients per environment | Lost updates, response time, retries |
| Read pattern | Small projection vs. large root | Network, Java heap, and GC |
| Retention | Fixed-size documents vs. continuously growing arrays | RAM growth, fragmentation |
| Redis mode | Standalone, primary/replica, Cluster | Node load, replication, failover |
| Persistence | RDB, AOF matching operational config | Latency, disk, fork/COW, recovery |

Client counts are only example load levels; pick workloads that fit your lab capacity. Measure with a proper load-testing tool against the actual architecture rather than extrapolating from a single `redis-cli` request.

### 15.2. Key Metrics

```bash
redis-cli INFO memory
redis-cli INFO cpu
redis-cli INFO commandstats
redis-cli INFO clients
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
redis-cli MEMORY USAGE demo:json:lab:doc
```

| Metric | Meaning | Warning sign |
| --- | --- | --- |
| **Client p95/p99 latency** | Real request experience | Spikes sharply on large root GET or root SET |
| **Command time/`SLOWLOG`** | Redis command execution duration | Heavy JSON commands stall other commands |
| **`used_memory` / `used_memory_rss`** | Redis memory and process RSS | Fragmentation or growing documents |
| **`maxmemory` / evictions** | RAM pressure | Keys may be evicted per policy under memory pressure |
| **Network in/out** | JSON read/write payload traffic | Large root fetches can saturate network |
| **AOF/RDB activity** | Persistence cost, fork/IO | Large JSON writes increase background load |
| **Replica lag** | Whether replicas keep up with primary | Replica reads become stale |
| **Java GC / heap** | Client-side JSON conversion | Repeated full-document parsing |
| **Document-size distribution** | Byte/field/array percentiles across keyspace | Huge outlier documents degrade p99 |

`SLOWLOG` records server-side execution time, **excluding** network transit and Java processing. `LATENCY LATEST` only has data for configured monitored events; never rely on a single observability command to judge end-to-end latency.

### 15.3. Setting Guardrails From Measurements

Operational rules should be codified in application configuration:

- Threshold **maxSerializedBytes** per JSON document.
- Thresholds **maxArrayElements**, **maxDepth**, and field/node counts.
- Threshold **maxResponseBytes** for read APIs.
- Maximum update rate for a **hot key** or document group.
- Alerts when p95/p99 document sizes drift upward over time.
- Backpressure/timeouts for requests reading large roots.
- Budgets for RAM, disk, replication lag, and RDB/AOF headroom.

**There is no universal “standard MB limit” for every application.** Limits depend on SLAs, hardware, topology, and actual access patterns. A 2 MiB document read once a day may be fine in a given setup; the exact same document downloaded thousands of times per second is a serious problem.

## 16. Case Study: An Order with Growing History and Frequent Updates

**Context:** an e-commerce app starts with 20 KB order documents holding status, totals, shipping metadata, and line items. Every workflow state transition appends an event to `events` inside the same JSON. Months later, some documents reach 3 MB; one API only wants to update `status`, while other endpoints still fetch/return the whole document.

### 16.1. Symptoms

- Status-update requests show rising p99 latency on older orders.
- Java heap/GC spikes from deserializing 3 MB JSON repeatedly.
- Redis outbound network climbs because several endpoints call `JSON.GET '$'`.
- `MEMORY USAGE` on several keys significantly exceeds serialized payload size.
- When two workers save the root document from different reads, one worker overwrites the other's newer changes.

### 16.2. Layered Solutions

**Layer 1 — Fix read/write paths:** Use `JSON.SET '$.status'` or appropriate atomic commands, plus small `JSON.GET` projections; stop downloading root just to change one field.

**Layer 2 — Bound growth:** Stop appending endless history into `events` on the main JSON. Move history to a **Redis Stream** or durable event store, keeping a compact summary in JSON.

**Layer 3 — Split keys by lifecycle:** Shipping info updated at a different cadence than order summary can move to its own key if round trips and consistency semantics allow.

**Layer 4 — Manage concurrency:** Use event IDs/versions and avoid overwriting root from stale DTOs; for correlated multi-field updates, design conditional/transactional updates.

**Layer 5 — Observe and guard:** Track p99, network, memory, and threshold-exceeding documents; configure alerts and safe migration/rebuild workflows.

### 16.3. What Not to Do

- Simply raising `maxmemory` while allowing documents to grow without bound.
- Switching to `JSON.SET path` while still returning the full document on every read request.
- Calling `JSON.ARRTRIM` with unchecked indexes, dropping audit history.
- Arbitrarily splitting a document into many keys without defining consistency and Cluster rules.
- Deleting business documents to “free RAM” without an authoritative source or backup.

## 17. Common Errors and Resolutions

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `ERR unknown command JSON.SET` | Redis lacks JSON capability or command is disabled | Check deployment type, version, modules/features, and permissions |
| `WRONGTYPE` when calling JSON command | Key is String/Hash/another type | Check `TYPE` and resolve data-model conflict |
| `JSON.SET ... status packed` fails parsing | `packed` is not a JSON string literal | Send JSON value as `'"packed"'` |
| Root update drops fields | New document omitted existing fields | Use path updates or complete-root replacement contracts |
| `JSON.GET '$.field'` returns array instead of scalar | JSONPath returns match list | Parse per JSONPath and client version |
| Updating `$.shipping` drops `shipping.address` | Replaced entire branch with incomplete object | Update the deeper required path |
| Path missing with no changes applied | Invalid parent/path or no match | Check schema/path and command reply |
| `JSON.ARRAPPEND` drives steady RAM growth | Unbounded event array | Enforce retention policy or move to Stream/List |
| `JSON.ARRTRIM 0 N-1` drops newest events | With end-appends, keeps **first** elements | Align direction/indexes or switch data structure |
| Single-field update is still slow | Complex path, very deep document, CPU/RAM pressure, or hot key | Measure command time/paths and size distributions |
| Redis RAM exceeds JSON size | Tree overhead, allocator, key metadata | Measure `MEMORY USAGE`, fragmentation, and total memory |
| Java OOM reading large documents | `JSON.GET '$'` transfers too much data | Use projections, size caps, and splitting |
| Two concurrent workers lose one change | Read–modify–write from old document snapshot | Use atomic mutations or versioning/transactions |
| JSON key cannot spread across Cluster | One key belongs to one hash slot | Split by entity/lifecycle/access pattern if needed |
| Key has TTL yet fields live too long | Key-level TTL; inconsistent write/extend paths | Check `TTL` and expiry/invalidation policies |
| Field search across all documents is slow | Lacks appropriate multi-key index | Design indexes/queries around workload |
| Huge old keys make rewrite/snapshot expensive | Persistence must serialize full state | Evaluate AOF/RDB, headroom, migration, and background load |
| Valid update yet wrong schema | RedisJSON does not enforce all business rules | Validate schemas/fields and versions in the app |

## 18. Practice Exercises with Answers

**Q1.** A 2 MiB document only needs `status` changed from `new` to `paid`. Why is `JSON.SET key '$.status' '"paid"'` usually better than String `GET + SET`?

**Answer:** It avoids transferring, parsing, and serializing all 2 MiB in Java for a single-field edit. Redis still incurs path-evaluation and tree-management costs, so do not claim universal O(1) complexity.

**Q2.** Is `JSON.SET key '$' '{"status":"paid"}'` equivalent to `JSON.SET key '$.status' '"paid"'`?

**Answer:** No. The first replaces the entire root with an object containing only `status`, dropping all other fields. The second targets only the `status` field of the existing document.

**Q3.** Why can `JSON.GET key '$'` be slow even when small path updates are fast?

**Answer:** `JSON.GET '$'` still must serialize and return the entire document. For large documents, network, buffers, and Java parsing/GC dominate cost.

**Q4.** An `events` array is appended at the end. Does `JSON.ARRTRIM key '$.events' 0 49` keep the 50 newest or oldest events?

**Answer:** It keeps up to the **first** 50 elements (usually the oldest when appending at the end). To keep the newest events, calculate the slice from the tail or use a better-suited structure.

**Q5.** Does a JSON document that serializes to 200 KB occupy exactly 200 KB of Redis RAM?

**Answer:** No. JSON tree overhead, key metadata, and allocator overhead make actual RAM differ from string size. Use `MEMORY USAGE` and appropriate metrics to measure.

**Q6.** Is putting 50,000 documents × 500 KB into an 8 GB RAM instance safe?

**Answer:** No. Raw payload alone is roughly **25 GB** before overhead, far exceeding 8 GB. Budget keyspace, memory, replicas/persistence, and resource partitioning properly.

**Q7.** Redis Cluster has 10 primaries. Is a 50 MB JSON document automatically split as 5 MB on each primary?

**Answer:** No. One key maps to one hash slot on the single node owning that slot. You must split into multiple keys by design to distribute logical data.

**Q8.** Two workers read a JSON document concurrently and both write back root. What can happen?

**Answer:** **Lost update**: the second worker overwrites fields updated by the first because it wrote back an old snapshot. Use atomic path mutations for independent edits or optimistic locking/transactions for state-dependent edits.

**Q9.** Can you assume Redis JSON documents always have a hard limit equal to the 512 MiB String limit?

**Answer:** No. Usable limits depend on JSON capability, version, configuration, protocol, and resources. Do not treat a String limit as JSON's single limit; enforce measured business ceilings.

**Q10.** A product needs 10 million historical events for one order. Should all of them go into `events` inside a single JSON document for convenient `JSON.GET '$'`?

**Answer:** Poor fit. The document will bloat, reads/writes will become expensive, and retention becomes hard. Move history to a Stream/event store or durable database per requirements, keeping only a summary in the main document.

## 19. Deployment Checklist and Key Takeaways

Before deploying Redis JSON to production, answer:

1. **Are JSON capabilities at the right version** on both the server and Java library? Are `JSON.` commands available and permitted by ACLs?
2. **How large can documents grow?** Are byte, depth, array count, and node count caps enforced?
3. **Which fields do request paths actually need?** Can `JSON.GET` projections replace root fetches?
4. **Which write paths overwrite root?** Is there risk of dropping fields or clobbering concurrent updates?
5. **Which branches change frequently?** Should they be separated from rarely changing parts?
6. **Does history grow unbounded?** If so, move it to Streams/Lists/another store.
7. **Which updates require atomicity?** Use direct commands, atomic increments, versioning, or suitable transactions.
8. **Are TTL and retention clear?** Key TTL differs from per-node/per-field lifetimes.
9. **Is there a hot key or hot slot?** One JSON key never splits across primaries automatically.
10. **Have p95/p99, RAM, network, persistence, and Java GC been measured?** These metrics matter far more than a theoretical “MB limit”.

### Final Summary

- **Redis String containing JSON:** updating a single field usually requires **full GET–parse–serialize–SET**, consuming network/CPU and risking lost updates.
- **Path-based Redis JSON:** shrinks payloads on selective updates/reads, **but does not guarantee constant-time path mutations** or solve all concurrency issues automatically.
- **Root updates, broad path matches, and huge arrays** can drive steep cost spikes; understand what data is mutated or serialized.
- **Serialized size does not equal actual RAM.** Safe bounds depend on workload, JSON structure, RAM, network, persistence, Java heap, and SLAs.
- **Do not treat Redis String's default limit as a universal Redis JSON hard limit**; verify your exact version and set application guardrails below technical maximums.
- **A JSON document is still one Redis key in one hash slot**, so hot keys and large documents must be solved through data modeling, not merely adding shards.
- **Sustainable optimization:** read targeted paths, update targeted branches, split growing histories, benchmark workloads, and pick another Redis structure when query patterns fit better.

Redis JSON is valuable when data has nested structures and needs partial updates. Yet to preserve Redis's speed advantage, bound document sizes, keep unbounded history out of single keys, control concurrent writes, and measure the cost of both read and write paths.
