# Key–Value Model and Key-Based Access

In many Java applications, the most common read question is: "Given this identifier, where is the corresponding record?" For instance, an e-commerce system needs to fetch a shopping cart by cart ID; an auth service needs to look up a session by session ID; an event processor needs to know whether a message ID has already been processed. When the primary access path is clearly defined by **a single key**, the **key–value** storage model is often a simple and effective choice.

This lesson belongs to the **Storage Models** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**. The focus is on representing data as key–value pairs, designing key-based access paths, and implementing persistence boundaries in Java. Decisions around transactions, consistency, security, schema evolution, backups, and performance will be examined from the perspective of this model.

## 1. Concepts and Applicability

A key–value store maintains a mapping:

~~~text
key  ->  value
"cart:v1:t42:c901"  ->  {"schemaVersion":1,"version":4,"items":[...]}
"session:v1:s80"    ->  {"userId":"u17","expiresAt":"..."}
~~~

- **Key** is a unique identifier within the keyspace. Two writes to the same key generally target the same data entry according to the store's write policy.
- **Value** is the payload associated with the key. It may be a string, number, JSON, byte array, or a structure supported by the store. In a pure key–value store, the storage engine may treat the value as an opaque blob without understanding its internal structure.
- **Namespace** is an application-level key grouping convention, such as prefixes **cart:** or **session:**. It aids organization but does not automatically create a security boundary.
- **Key-based access (point lookup)** supplies the full key to retrieve a single value: looking up **cart:v1:t42:c901** rather than asking "all carts with a total over one million".

A critical characteristic is that **the application knows the key before reading**. If business requirements frequently demand searching by multiple attributes, filtering, or joining multiple datasets, a pure key–value mapping is inconvenient; you will need secondary indexes, a different data model, or a combination of stores.

**Key–value is a data model, not synonymous with cache.** A key–value database can store data durably; a key–value cache may tolerate data loss. The difference lies in configuration, storage engine, and system guarantees.

## 2. Basic Operations and Access Paths

| Logical Operation | Meaning | Design Decisions Required |
|---|---|---|
| **GET(key)** | Read the key's value | How a missing key is represented; which replica serves reads |
| **PUT(key, value)** | Create or replace value | Conditional or unconditional overwrite; whether write is durable |
| **DELETE(key)** | Delete key | Immediate deletion or tombstone/marker; effect on replicas |
| **PUT_IF_ABSENT(key, value)** | Create only if key does not exist | Must be atomic if used for deduplication |
| **COMPARE_AND_SET(key, old, new)** | Update only if current value/version still matches | Whether the store supports it atomically |
| **EXPIRE(key, ttl)** | Set time-to-live if supported | Expiration is an access rule, not a physical reclamation guarantee |
| **BATCH/MULTI_GET** | Read/write multiple keys | Reduces network round trips; whether group atomicity is guaranteed |

A typical read path can be visualized as follows:

~~~mermaid
flowchart LR
    A["Java application"] --> B["Construct exact key"]
    B --> C["Client / connection pool"]
    C --> D["Node or partition holding key"]
    D --> E["Look up index and read value"]
    E --> F["Decode into object"]
~~~

This diagram is a **conceptual flow**, not a mandatory architecture for every product. An embedded store may involve no network; a distributed system may route keys to partitions and read from replicas. The underlying index might use a hash table, B-tree, LSM-tree, or another structure. Therefore, do not claim every GET has O(1) complexity: actual latency also depends on I/O, caches, value size, system load, partitioning, and networking.

### Why Is Key-Based Access Usually Fast?

When the key is already known, the system does not scan every value to check business predicates. It locates the target entry directly via an index structure. With an in-memory hash table, average lookup can be near O(1); with an on-disk index, the number of disk accesses and data layout determine the cost. In networked services, a single network round trip sometimes costs more than the key lookup itself, so measure end-to-end latency rather than quoting algorithmic complexity alone.

## 3. Designing Keys for Long-Term Use

Consider a shopping cart for tenant **t42** with cart ID **c901**. A naming convention could be:

~~~text
cart:v1:t42:c901
│    │  │   └── cart ID
│    │  └────── tenant ID
│    └───────── key convention version
└────────────── entity type
~~~

Good keys typically satisfy these criteria:

1. **Unique and stable:** the same entity always yields the same key. Avoid mutable attributes, such as display names, as primary identifiers.
2. **Clearly scoped:** include tenant ID in multi-tenant systems; prevent collisions across environments, data types, and versions.
3. **Encoding rules:** restrict to an allowed character set or escape delimiter characters; prevent two different component tuples from producing the same key string.
4. **Reasonable size:** long keys consume memory, network bandwidth, and index space; oversized values also increase transfer time and update cost.
5. **No sensitive data exposure:** avoid putting passwords, secret tokens, national IDs, or personal data directly in key names; keys often appear in logs and admin tools.
6. **Watch load distribution:** a hot key—where all requests hit one key or partition—can become a bottleneck even when total storage is small.

The **v1** prefix helps evolve the key naming scheme later, but does not replace a **schemaVersion** field inside the value. The two versions solve different problems: finding the right address vs. interpreting the data correctly.

**Anti-pattern:** using an email address as the user profile key, then changing the email breaks lookup of the old profile. **Better approach:** key profiles by an immutable user ID; if lookup by email is needed, maintain an email → user ID lookup or index with explicit synchronization rules.

## 4. Value Representation and Schema Evolution

For complex values, the application must define encoding and decoding rules. JSON is easy to inspect manually; binary formats like Protocol Buffers can reduce size or add compatibility rules. No format automatically handles every schema evolution problem.

Example cart value:

~~~json
{
  "schemaVersion": 2,
  "version": 4,
  "currency": "VND",
  "items": [
    {"sku": "BOOK-17", "quantity": 2},
    {"sku": "PEN-03", "quantity": 1}
  ]
}
~~~

Here **schemaVersion** lets the decoder choose how to parse the format, while **version** is the mutation version of the cart itself, usable for concurrency control. When upgrading schemas, readers need a strategy for older values and new fields: supply valid defaults, transform on read, or run controlled migrations. Adding required fields without handling legacy values easily breaks deployments of new application versions.

Make explicit decisions on:

- **Null vs. missing:** key not found differs from a valid empty value; do not treat corrupted data as "not found".
- **Version compatibility:** can new application code read old values; do old instances need to read new values during rolling deployments?
- **Corruption handling:** log enough to diagnose without dumping entire sensitive values; distinguish decode errors from connection errors.
- **Size bounds:** do not stuff unbounded growing lists into a single value; a small update can force rewriting the entire payload.

## 5. Building the Persistence Boundary in Java

Do not scatter storage-product-specific commands across controllers or business logic. A small access port lets business code express **read by key**, **write by key**, and **TTL rules**. The Java 17 example below illustrates the interfaces and a repository; concrete **KeyValueStore** and **Codec** implementations depend on the chosen technology.

~~~java
import java.time.Duration;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

interface KeyValueStore {
    Optional<String> get(String key);
    void put(String key, String value, Duration ttl);
    boolean putIfAbsent(String key, String value, Duration ttl);
    boolean delete(String key);
}

interface Codec<T> {
    String encode(T value);
    T decode(String encoded);
}

record Cart(long version, Map<String, Integer> quantityBySku) {}

final class CartRepository {
    private final KeyValueStore store;
    private final Codec<Cart> codec;
    private static final Duration CART_TTL = Duration.ofMinutes(30);

    CartRepository(KeyValueStore store, Codec<Cart> codec) {
        this.store = store;
        this.codec = codec;
    }

    Optional<Cart> find(String tenantId, UUID cartId) {
        return store.get(key(tenantId, cartId)).map(codec::decode);
    }

    void save(String tenantId, UUID cartId, Cart cart) {
        store.put(key(tenantId, cartId), codec.encode(cart), CART_TTL);
    }

    boolean remove(String tenantId, UUID cartId) {
        return store.delete(key(tenantId, cartId));
    }

    private static String key(String tenantId, UUID cartId) {
        if (tenantId == null || !tenantId.matches("[a-z0-9-]{1,40}")) {
            throw new IllegalArgumentException("Invalid tenantId");
        }
        return "cart:v1:" + tenantId + ":" + cartId;
    }
}
~~~

This snippet demonstrates consistent key generation, reading via **Optional**, and isolating storage logic in one place. It is an **application contract**, not a standalone runnable program: it requires an adapter for the actual store and a schema-compatible codec. In the adapter, setting the value and TTL should be a single atomic operation if the backend supports it. Define write deadlines and map connection errors, timeouts, permission failures, or undecodable values to appropriate application-layer errors.

**Concurrency note:** **save** above is an unconditional overwrite. If two requests update the same cart, the later write can overwrite the earlier change. A production repository with concurrent updates needs versioning and conditional writes; simply having a **version** field inside the JSON is not enough.

### Illustration with Redis

Redis supports key-based access and multiple data structures. The following commands illustrate a **key → value** lifecycle for experimentation in a test environment:

~~~redis
SET cart:v1:t42:c901 '{"schemaVersion":2,"version":4,"items":[]}' EX 1800
GET cart:v1:t42:c901
TTL cart:v1:t42:c901
DEL cart:v1:t42:c901
~~~

- **SET ... EX 1800** writes the string and a 1,800-second TTL in one command.
- **GET** returns the string or a "nil/absent" value when missing.
- **TTL** checks remaining lifetime according to Redis rules.
- **DEL** deletes the key; deleting a nonexistent key returns a different result from deleting an existing one.

You can place a reservation marker to prevent two concurrent processes from claiming the same request using a conditional create:

~~~redis
SET request:v1:t42:r501 processing NX EX 120
~~~

**NX** means set only if the key does not exist. This is an atomic claim step, **not a complete idempotency solution**: the application must still persist completion status, processing results, crash-recovery retry rules, and handle the case where the TTL expires before business processing finishes. Never use a TTL-bound key as absolute proof that an external side effect executed only once.

The syntax above is Redis-specific; not all key–value stores share the same commands or the same TTL, replication, and durability guarantees.

## 6. TTL, Caching, and Durable Storage

**TTL (time to live)** defines how long an entry is considered valid. It suits temporary sessions, abandoned carts, caches, and time-bounded deduplication markers. However, TTL **does not make data safe to lose**.

Distinguish three policies:

| Policy | Meaning | Questions to Verify |
|---|---|---|
| **Expiration / TTL** | Expired values are no longer served per store rules | Do expired keys still occupy space until reclaimed? |
| **Eviction** | System actively drops data under resource pressure per config | Can losing a key before TTL be tolerated? |
| **Durability** | Written values survive process or machine failures | At what step is data synced to durable storage? |

An application can use key–value storage in two roles:

- **Cache:** a primary database holds the authoritative source; the cache holds a TTL-bounded copy. On cache miss, the application reads the primary source and repopulates. Guard against cache stampedes when many requests miss simultaneously.
- **Primary data source:** the key–value backend is responsible for long-term persistence. Here you must choose write acknowledgements, replicas, backups, recovery, and test node-failure scenarios per product capabilities.

For example, Redis offers persistence mechanisms like RDB snapshots and append-only files (AOF), yet power-loss durability depends on configuration and sync intervals; replication alone does not mean a write is completely safe. An embedded disk-backed store may use a write-ahead log or LSM-tree. Read the **acknowledgement → durability** contract of your specific backend rather than inferring guarantees from the word "database".

If the data represents paid orders, letting keys expire after 30 minutes or permitting eviction is inappropriate. If the data represents auth sessions, TTL and early revocation are required business behaviors.

## 7. Consistency and Concurrent Updates

Consider two requests both incrementing a product quantity from 1:

~~~text
Time         Request A                 Request B
t1           GET cart -> quantity 1
t2                                     GET cart -> quantity 1
t3           PUT cart -> quantity 2
t4                                     PUT cart -> quantity 2

Expected: quantity 3. Actual may be 2 (lost update).
~~~

Separate **atomic GET** and **atomic PUT** operations do not automatically make **GET → modify → PUT** a transaction. Under concurrent updates, choose an appropriate mechanism:

1. **Atomic per-key operations:** use increments, structure operations, or server-guaranteed scripts/transactions when the change can be expressed as a single server-side update.
2. **Optimistic concurrency / compare-and-set:** read with a version, write only if the current version still matches; on failure, re-read and decide whether to retry. The check and write must be atomic at the store.
3. **Transactions or appropriate locking:** if multiple keys must be updated together, verify whether the backend guarantees atomicity across that scope; keys in different partitions may alter guarantees.

In distributed systems, there is also the question of **which replica serves reads**. An asynchronously replicated backend can return stale data from a replica even after a writer received an acknowledgement. If business logic requires "read-your-writes", select read paths and consistency levels that satisfy it.

### Multiple Keys and Secondary Indexes

Suppose orders are stored as:

~~~text
order:v1:t42:o101   -> {"customerId":"u7","total":...}
order:v1:t42:o102   -> {"customerId":"u7","total":...}
~~~

Reading by order ID is straightforward. But "list all orders for customer u7 this month" **cannot be solved efficiently with GET(orderId) alone**, because the application does not yet know the list of order IDs to fetch.

You can maintain a secondary index, e.g., mapping **orders-by-user:t42:u7 → set of order IDs**, and then GET each order. This trades query cost for update cost: order creation, deletion, refunds, and status changes may have to update multiple keys. If one step succeeds and another fails, the index drifts from the source data. Depending on consistency requirements, you need supported transactions, recoverable event processing, or periodic reconciliation. Scenarios needing rich filtering, pagination, sorting, and joins may fit a relational database or an indexed document store better.

**Distinction:** some key–value engines keep keys ordered, enabling range scans or prefix scans; others focus on hash lookups. Do not assume every backend either supports or lacks prefix iteration.

## 8. Connection Failures, Retries, and Operations

In Java, calling GET/PUT over a network has more outcomes than just "success" and "not found". Distinguish:

- **Missing key:** normal business outcome of GET, typically represented as `Optional.empty()`.
- **Timeout or connection loss:** unknown whether the request reached the server. For PUT, the value may have been written even though the client received no response.
- **Conflict:** conditional write failed because the version changed; this is contention, not backend failure.
- **Decode error:** key exists, but payload format is invalid; classify and handle rather than treating as a cache miss.
- **Unavailable / resource limit:** store out of memory, too many connections, partition failure, or temporary unavailability.

Retry only when the operation and business policy permit it. GET is generally safer to retry; PUT of the same value to the same key can be idempotent under certain conditions; increments or order creation with external side effects are not automatically retry-safe. Use bounded backoff, deadlines, and consistent request IDs. Applications should close or reuse connections properly via clients/pools, sizing timeouts and connection pools to actual traffic.

For critical data, test scenarios including: node restarts, mid-write network failures, replica loss, backup restoration, and post-recovery value integrity checks. **Backups** differ from **replicas**: logic bugs or accidental deletions replicate to replicas, whereas point-in-time backups enable restoring prior states.

## 9. Security and Tenant Isolation

A key containing a tenant ID is only an **addressing convention**. A user in tenant t42 must never be allowed to supply tenant t43 and read its keys. The application layer must derive tenant identity from a trusted auth context, enforce record-level permissions, and restrict read/write operations. When supported by the backend, add scoped access controls and separate production from test environments.

Use TLS for network connections, authenticate clients, and manage secrets outside source code. Encrypt data at rest per organizational policy; avoid logging full sensitive keys or values. For data subject to legal retention limits, TTL in a single store may not satisfy deletion obligations across backups, replicas, or downstream systems.

## 10. Performance, Partitioning, and Observability

Metrics worth tracking include **p50/p95/p99 latency** for GET and PUT, requests/second, hit/miss ratios, timeouts, conflicts, value sizes, memory/disk usage, replication lag, and eviction counts. Looking only at averages can hide a tail of abnormally slow requests.

Optimizations should stem from real access paths:

| Symptom | Causes to Investigate | Conditional Improvements |
|---|---|---|
| Many small GETs are slow | Excessive round trips or pool exhaustion | Multi-get, batching, or pipelining if supported; re-measure latency |
| One key bears extreme load | Hot key, write contention, overloaded partition | Distribute read load, adjust data model, or aggregate updates |
| Values keep growing | Stuffing many entities into one blob | Split keys by access and update unit |
| Sudden spike in cache misses | Synchronized TTL expiration, eviction, backend errors | Staggered TTLs, stampede/reload throttling, capacity check |
| Attribute-based queries too slow | Scanning many key/value entries | Add appropriate index or choose a query-capable store |
| Uneven write load | Skewed key distribution or hot partition | Inspect partitioning strategy and high-traffic keys |

**Sharding / partitioning** usually maps keys to storage shards via a function. Key design therefore impacts load balancing and multi-key access. Spreading keys across shards can improve throughput, but makes multi-key operations more complex. Do not redesign keys merely to make them "random" without checking the backend's partitioning policy.

## 11. When to Choose the Key–Value Model?

| Problem | Fit | Rationale and Conditions |
|---|---|---|
| Session by session ID | **High** | Direct lookup, clear TTL; needs revocation policy and token protection |
| Cart by cart ID | **High to moderate** | Convenient key read/write; must solve lost updates and choose durability |
| Idempotency state by request ID | **High when well designed** | Needs atomic conditional operations and complete state lifecycle |
| User profile looked up only by user ID | **High** | Fixed access path, value typically fetched as a whole |
| Order list with multi-criteria filtering | **Low with GET(key) only** | Needs secondary indexes, sorting, pagination, and update consistency |
| Accounting, multi-account transfers | **Backend-dependent; often needs stronger transactions** | Multiple records must preserve invariants together with audit requirements |

Choose the model based on **the questions the application actually needs to answer** and **the data invariants that must hold**. A blazing-fast GET API cannot compensate for missing query capabilities or unprotected concurrent updates.

## 12. Practice Exercise: Designing Cart Persistence

A Java service serves multiple stores. Each cart is identified by **tenantId + cartId**, holds a list of SKUs and quantities, and expires after 30 minutes of inactivity. Two devices of the same user may update the cart concurrently. Customers must not read carts of other tenants.

**Design tasks:**

1. Propose a key pattern that can be deterministically reconstructed and explain how each component is validated.
2. Propose a payload containing **schemaVersion** and **version**, explaining when each field increments.
3. Describe GET and PUT with TTL; state what happens if the backend no longer has the key, hits a connection error, or fails to decode the value.
4. Select a mechanism to prevent lost updates when two devices edit the cart simultaneously. Walk through a conflict retry scenario.
5. Decide whether the cart is primary data or rebuildable cache; from that, define durability, eviction, backup, and recovery.
6. Specify how to measure performance under load, including at least p95 GET/PUT latency and timeout/conflict error metrics.

**One solution approach:** use key **cart:v1:{tenantId}:{cartId}** with validated components, a value containing **schemaVersion**, **version**, and items, renewing TTL on successful save. Write using server-side compare-and-set on version; on failure, re-read and merge changes per business rules before bounded retry. Derive tenant from the authenticated session. If the cart is a primary data source, select a backend and durability configuration accordingly and disallow arbitrary eviction. This solution still requires testing race conditions, post-write timeouts, TTL behavior, and data recovery.

### Self-Check Questions

- Why is knowing **customerId** insufficient to directly GET an order if order keys use **orderId**?
- Why can two individually successful GET and PUT operations still cause a lost update?
- How do TTL, eviction, and durability differ?
- If a client times out during PUT, why can you not assume the server did not write the value?
- When adding a new field to a JSON value, what must be done so the application can still read old data?

After this lesson, learners should be able to design stable keys, describe direct access paths, implement a persistence port in Java, and identify when the key–value model suffices versus when another model or index is required.
