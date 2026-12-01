# Key and Value Structure, Namespaces, and Basic Operations

In the **key–value model**, a data item is identified by a **key** and associated with a **value**. The idea is similar to a `Map<K, V>` structure in programming: once the key is known, the application can look up, write, or delete the corresponding data.

A simple model does not mean a simple design. How should keys be chosen to avoid collisions and scale cleanly? Should a value be a string, JSON, or a specialized data structure? Can key prefixes be used to create "folders"? Could two requests modifying the same value cause lost updates? How does temporary data expire?

This lesson progresses from representation to usage, illustrated mostly with **Redis**. Redis is a DBMS commonly categorized under the key–value family and provides many specialized data structures and commands. **The key–value model is not synonymous with Redis**: other products such as Amazon DynamoDB, Aerospike, or embedded key–value stores differ in APIs, limits, consistency guarantees, and querying capabilities. When using Redis commands, treat them as concrete implementation examples of the model.

## 1. Basic Structure of a Data Item

At a conceptual level:

~~~text
Key                               Value
------------------------------------------------------------------
shop:prod:product:P1001           {"name":"Fountain Pen","priceVnd":25000}
shop:prod:cart:C42                {"items":[{"sku":"P1001","qty":2}]}
shop:prod:stock:P1001             125
shop:prod:session:S9A3            {"userId":"U42"}
~~~

Each key points to at most one **current** value within the keyspace defined by the DBMS. Multiple keys can hold identical values. A key may not exist, and it can be created, modified, or deleted; in some systems, it can expire automatically.

Access diagram:

~~~text
        Application has identifier "cart:C42"
                         │
                         ▼
                   GET(key)
                         │
                         ▼
               Key–value data store
                         │
                    ┌────┴────┐
                    ▼         ▼
                  Found    Not found
                    │         │
                    ▼         ▼
                  Value    No value
~~~

The core strength is **reading by a known key**. However, a query like "find all shopping carts with more than 10 items" does not have a specific key; you cannot assume a key–value store will automatically support filtering on arbitrary fields inside the value.

### Key and Value Have Different Roles

| Component | Role | Decisions Required |
| --- | --- | --- |
| **Key** | Identifies the data item and serves as the primary entry point for access | Within what scope is it unique? Is it stable? How is it encoded? |
| **Value** | Holds the payload or structure to store | What type is it? Read/written as a whole or partially? Is a version/schema needed? |
| **Metadata** (if supported by the DBMS) | Time to live, version, last updated timestamp, etc. | How are TTL, guarantees, and metadata management/reading handled? |

For example, the two keys `user:42` and `user:042` may represent two different items, even though business logic might consider `42` and `042` the same ID. Consistency of the **key generation rule** therefore directly affects data correctness.

## 2. Key Design: From Identifiers to Access Patterns

A common naming convention joins components using a delimiter, such as a colon:

~~~text
<app>:<environment>:<entity-type>:<entity-id>[:<sub-resource>]

shop:prod:user:U42:profile
shop:prod:user:U42:preferences
shop:prod:order:O1008
shop:prod:stock:P1001
shop:staging:user:U42:profile
~~~

The pattern above is only an **application convention**, not a mandatory syntax of a key–value DBMS. In Redis, the `:` character does not create tables, directories, or sub-databases; the entire string remains the name of a single key.

### Choosing Key Components

| Component | Meaning | Example |
| --- | --- | --- |
| Application/service | Distinguishes components sharing the same store | `shop`, `billing` |
| Environment | Reduces collisions between test, staging, and production on a shared store | `dev`, `staging`, `prod` |
| Entity type | Makes data groupings clear | `user`, `cart`, `stock` |
| Stable identifier | Locates a specific object | `U42`, `O1008` |
| Sub-resource | Separates data with different lifecycles or access patterns | `profile`, `settings`, `counter` |
| Tenant (if needed) | Distinguishes organization/customer data | `tenant:T17` |
| Format version (if needed) | Supports storage format migrations | `v2` |

Suppose a multi-tenant system has two organizations that share the same contact ID `C102`:

~~~text
crm:prod:tenant:T17:contact:C102
crm:prod:tenant:T24:contact:C102
~~~

The two keys differ because the tenants differ. However, **putting the tenant in the key is not security**: the application and DBMS still need authentication, access control, and validation to prevent clients from selecting a tenant they are not authorized to access.

### Criteria for a Good Key

1. **Unique and stable identifier.** IDs should follow a canonical format; avoid using mutable attributes—such as display name or email—as the primary key unless there is a key migration process.
2. **Unambiguous.** Enforce consistency in letter casing, leading zeros, Unicode normalization, whitespace, and delimiter encoding. If an ID can contain `:`, apply consistent encoding or escaping rules.
3. **Easy to access for primary workloads.** If the application mainly reads carts by `cartId`, a key containing the cart ID enables direct lookup.
4. **Not overly long.** Every character in a key consumes space; millions of keys with excessively long prefixes can noticeably increase memory or storage costs.
5. **No unnecessary secrets.** Key names may appear in admin tools, observability metrics, or logs; avoid embedding tokens, passwords, or sensitive data.
6. **Clear ownership contract.** Which service is allowed to create, update, and delete this key group, and who may read it?

Example:

~~~text
Worth considering:
user:U42:profile

Hard to maintain when email changes:
user:an.nguyen@example.com
~~~

An email address can be used for a **secondary lookup**, but it does not need to be the primary identifier. Similarly, embedding frequently changing status values into the key—such as `order:PAID:O1008`—causes trouble when the order transitions to `REFUNDED`: the application has to rename the key and update all related references/indexes.

### A Composite Key Does Not Equal Multi-Attribute Querying

The name `order:customer:U42:2026-10-12:O1008` carries rich information, yet a key–value store does not necessarily support "filtering all orders by date" just because the key contains a date. Some systems expose prefix-read APIs or sort keys; others only support exact lookups, scans, or secondary structures.

Therefore, separate **readable naming**, **identifiers**, **partition keys**, and **query access paths**. These can be four distinct concerns even when expressed within a single key string.

## 3. What Is a Namespace?

A **namespace** helps organize or isolate sets of keys. In practice, namespaces exist at multiple levels:

| Level | Example | Practical Scope |
| --- | --- | --- |
| Application-level prefix | `shop:prod:*`, `billing:prod:*` | Key-naming convention; does not provide security isolation by itself |
| DBMS-supported logical space | Database, bucket, table, or data-management domain depending on the product | Structure, limits, and permissions enforced by the DBMS |
| Separate cluster/instance/deployment | Dedicated test Redis separate from production Redis | Stronger infrastructure isolation; still requires permission and configuration management |

For example, two services might accidentally collide:

~~~text
Service A: SET user:42 '{"name":"An"}'
Service B: SET user:42 '{"roles":["editor"]}'
~~~

If both services write to `user:42`, the later write overwrites the earlier one. Separating them by convention:

~~~text
profile:prod:user:42
authorization:prod:user:42
~~~

### Namespaces in Redis

Prefixes like `shop:prod:cart:*` are an application convention. Standalone Redis has logical databases selected with `SELECT`, but these are not a security boundary equivalent to separate deployments. Redis Cluster only uses database `0`; you cannot rely on logical databases the same way you would on a standalone instance.

If **fault, resource, or production isolation** is a critical requirement, prefix-based namespaces are insufficient. Consider separate infrastructure or platform-enforced permissions, quotas, and limits.

### Is Prefix Scanning Equivalent to Namespace Querying?

In Redis, `SCAN` iterates incrementally over the keyspace and can filter by pattern:

~~~redis
SCAN 0 MATCH shop:prod:cart:* COUNT 100
~~~

The result returns a cursor for the next iteration and a list of matched keys. To complete a full scan, loop with the new cursor until it returns `0`. `COUNT` is a work-effort hint, not a guaranteed number of returned items. While keys are being added, deleted, or expired, scan results may contain duplicates or differ across iterations; clients must handle this appropriately.

`SCAN` is useful for administrative tasks or incremental traversal, but it **does not replace an index designed for business queries**. The `KEYS` command scans the entire keyspace in a single call and can block Redis operations when the key count is large; avoid using it on data-heavy production systems.

## 4. Value Design: String, JSON, Bytes, or Specialized Structures?

In a pure key–value model, a value can be treated as an opaque byte sequence decoded by the application. However, a key–value DBMS may understand additional data types and allow partial operations.

Example JSON value:

~~~json
{
  "schemaVersion": 1,
  "userId": "U42",
  "displayName": "An",
  "preferences": {
    "language": "vi",
    "theme": "dark"
  }
}
~~~

If stored as a **Redis string**, `GET` returns the raw serialized string; by default, Redis does not parse that structure to allow arbitrary queries on `preferences.language`. To update a single field, the application may have to read, parse, modify, serialize, and rewrite the entire string unless an appropriate data type or extension is used.

| Value Representation | Best Suited For | Trade-offs |
| --- | --- | --- |
| String or string-encoded number | Single values, status codes, counters | Requires consistent encoding and type rules; no multi-field structure |
| Serialized JSON | Reading whole objects, nested structures | Updating one field may require rewriting the entire string |
| Binary, Protobuf, MessagePack | Optimizing size or enforcing format contracts | Requires a codec and version compatibility strategy |
| Redis Hash | Flat fields, per-field updates | Differs from nested JSON; syntax and limits defined by Redis |
| Redis List, Set, Sorted Set, Stream | Ordered lists, unique sets, rankings, logs/events | Not available in every key–value store |

### One Large Key or Many Small Keys?

Suppose a user profile consists of a name, city, and login count:

~~~text
Option A — single value:
user:U42 → {"name":"An","city":"Da Nang","loginCount":17}

Option B — three keys:
user:U42:name       → "An"
user:U42:city       → "Da Nang"
user:U42:loginCount → "17"
~~~

Option A makes reading the full profile simpler. Option B enables individual value access but creates more keys, increases round trips, and can lead to inconsistent data if multiple keys must be updated together.

In Redis, a **hash** can be used as another option:

~~~redis
HSET shop:prod:user:U42:profile name "An" city "Da Nang" loginCount 17
HGET shop:prod:user:U42:profile city
HINCRBY shop:prod:user:U42:profile loginCount 1
HGETALL shop:prod:user:U42:profile
~~~

Redis hash commands operate on individual fields within a single key. Each value-organization choice should be evaluated by **read unit, write unit, write contention, and memory footprint**.

### Value Schemas Still Matter

A key–value store does not necessarily enforce value structure, yet the application still must define:

- Which fields are required, their data types, and valid values.
- How to distinguish missing values, `null`, empty strings, and malformed data.
- Payload versioning and how older clients handle newer payloads.
- Which data is the source of truth and which can be reconstructed.
- Encoding and decoding rules; never assume raw bytes can always be decoded as UTF-8.

For example, `schemaVersion` in JSON helps the application know how to interpret the payload, but **simply adding a version field does not perform migrations automatically**. Every consumer must still understand the versions it can read.

## 5. Basic Operations: Create, Read, Update, Delete

Conceptual operations typically include:

| Operation | Meaning | Illustrative Redis Command |
| --- | --- | --- |
| `put(key, value)` | Create or write a value; depending on the API, may overwrite | `SET key value` |
| `get(key)` | Read by key | `GET key` |
| `exists(key)` | Check whether a key exists | `EXISTS key` |
| `delete(key)` | Delete a data item | `DEL key` |
| `putIfAbsent` | Create only if the key does not exist | `SET key value NX` |
| `putIfPresent` | Write only if the key already exists | `SET key value XX` |
| `expire` | Set time to live | `EXPIRE key seconds` |
| `ttl` | Read remaining time to live | `TTL key` |
| `increment` | Atomically increment a counter according to DBMS capabilities | `INCR key` |

This is a conceptual mapping to **Redis**; it does not imply that every key–value system supports TTLs, counters, conditional writes, or the same kind of transactions.

### 5.1. CRUD in Redis

~~~redis
SET demo:prod:product:P1001 "Fountain pen"
GET demo:prod:product:P1001
EXISTS demo:prod:product:P1001

SET demo:prod:product:P1001 "Ballpoint pen"
GET demo:prod:product:P1001

DEL demo:prod:product:P1001
GET demo:prod:product:P1001
~~~

In this example:

1. `SET` creates a value under the key `demo:prod:product:P1001`.
2. `GET` reads the value by key; `EXISTS` with a single key returns `1` if it exists, `0` otherwise.
3. The second `SET` command **overwrites** the previous value.
4. `DEL` deletes the key; the subsequent `GET` finds no key, typically displayed as `(nil)` in the Redis CLI.

Overwriting may suit caches, but for order records or state governed by business constraints, the application typically needs validation logic before permitting changes.

### 5.2. Conditional Create and Write

~~~redis
# Only create the cart if the key does not exist yet.
SET demo:prod:cart:C42 '{"items":[]}' NX

# Only update the cart if the key already exists.
SET demo:prod:cart:C42 '{"items":[{"sku":"P1001","qty":2}]}' XX
~~~

- **NX:** write only if the key does not exist.
- **XX:** write only if the key already exists.

These two options avoid certain "check-then-write" race conditions because the condition is evaluated at the moment the command executes. However, `XX` is **not** a version-based compare-and-set: two clients reading the same stale value and both running `SET ... XX` can still overwrite each other. To prevent lost updates, use appropriate atomic operations, versioned conditional writes, or DBMS transactions/scripts.

### 5.3. Time to Live and Expiration — TTL

Some data—such as caches, login sessions, temporary tokens, or windowed quotas—does not need to live forever. Redis supports setting a TTL:

~~~redis
# Create a session with a 30-minute lifetime.
SET demo:prod:session:S9A3 '{"userId":"U42"}' EX 1800

# Check remaining seconds.
TTL demo:prod:session:S9A3

# Reset expiration to 10 minutes from now.
EXPIRE demo:prod:session:S9A3 600
TTL demo:prod:session:S9A3

# Delete the session immediately upon logout.
DEL demo:prod:session:S9A3
~~~

For `TTL key` in Redis:

| Return Value | Interpretation |
| --- | --- |
| Non-negative integer | Seconds remaining at the time of the call |
| `-1` | The key exists but has no expiration set |
| `-2` | The key does not exist |

**Common pitfall:** in Redis, overwriting a key that has a TTL with `SET` usually **clears the existing TTL**, unless an appropriate option such as `KEEPTTL` is used. If an application refreshes a session value and forgets the expiration, the session may remain active longer than intended. For *sliding expiration*, define what counts as "activity" and extend the TTL accordingly; setting a TTL only at creation implements *expiration from creation time*.

Do not set a TTL on data that serves as the **authoritative source** for business state if automatic expiration would be invalid. TTL is a lifecycle mechanism, not a substitute for retention, backup, and recovery policies.

### 5.4. Atomic Counters and Read–Modify–Write Hazards

~~~redis
SET demo:prod:views:P1001 0
INCR demo:prod:views:P1001
INCRBY demo:prod:views:P1001 5
GET demo:prod:views:P1001
~~~

In Redis, `INCR`/`INCRBY` operate atomically on a key's integer value, preventing this scenario:

~~~text
Client A: GET counter -> 10
Client B: GET counter -> 10
Client A: SET counter 11
Client B: SET counter 11

Result: one increment is lost.
~~~

An atomic per-key increment handles simple counters cleanly. However, it **does not automatically solve multi-key transactions**, guarantee idempotency against duplicate requests, or attach a TTL by default. For financial metrics or strictly constrained resources, evaluate consistency guarantees, durability, and business logic carefully.

### 5.5. Multi-Key Reads and Writes

Redis provides `MGET` and `MSET`:

~~~redis
MGET demo:prod:stock:P1001 demo:prod:stock:P1002
MSET demo:prod:stock:P1001 125 demo:prod:stock:P1002 40
~~~

Batching operations can reduce network round trips. However, multi-key APIs are not uniform across all DBMSs. In **Redis Cluster**, many multi-key commands are restricted to keys in the same hash slot; you cannot assume arbitrary sets of keys behave the same as on a standalone Redis instance. Moreover, multi-key commands are no substitute for properly scoping write units and business preconditions.

## 6. Other Value Types and Operations in Redis

Redis supports accessing multiple data structures by key:

| Type | Example Commands | Use Cases |
| --- | --- | --- |
| **String** | `SET`, `GET`, `INCR` | Strings, bytes, counters, serialized JSON |
| **Hash** | `HSET`, `HGET`, `HGETALL` | Multi-field records/profiles |
| **List** | `LPUSH`, `LRANGE` | Position-ordered lists |
| **Set** | `SADD`, `SISMEMBER`, `SMEMBERS` | Deduplicated collections |
| **Sorted set** | `ZADD`, `ZRANGE` | Elements with scores and ordering |
| **Stream** | `XADD`, `XREAD` | ID-ordered record/event streams |

Example operations:

~~~redis
# Hash: several profile fields.
HSET demo:prod:user:U42:profile name "An" city "Da Nang"
HGET demo:prod:user:U42:profile city

# Set: unique ID list.
SADD demo:prod:members:premium U42 U77
SISMEMBER demo:prod:members:premium U42

# Sorted set: leaderboard.
ZADD demo:prod:leaderboard 120 U42 95 U77
ZRANGE demo:prod:leaderboard 0 -1 WITHSCORES

# List: ordered task IDs.
LPUSH demo:prod:tasks:pending T101 T102
LRANGE demo:prod:tasks:pending 0 -1
~~~

A key holding a hash cannot be read with `GET` as a string; Redis returns a type error when a command does not match the key's type. You can use `TYPE key` to inspect the type attached to a key. These capabilities belong to **Redis**, not as mandatory operations across all key–value stores.

## 7. Searching by Value: Additional Access Paths Needed

Suppose user profiles are stored as:

~~~text
demo:prod:user:U42 -> {"name":"An","city":"Da Nang"}
demo:prod:user:U77 -> {"name":"Binh","city":"Ha Noi"}
demo:prod:user:U81 -> {"name":"Chi","city":"Da Nang"}
~~~

Looking up `U42` is easy because the key is known. However, "find all users in Da Nang" is a **query by value attribute**, without an exact key. Common approaches include:

1. **Scan and filter:** easy to write for small datasets or admin tasks, expensive when record counts grow.
2. **Maintain an inverted lookup index:** for example, mapping a city to a set of user IDs.
3. **Choose a DBMS or search service with native secondary indexes:** depending on query patterns, scale, and system constraints.

An inverted lookup index in Redis might look like:

~~~text
demo:prod:user-by-city:da-nang -> {U42, U81}
demo:prod:user-by-city:ha-noi  -> {U77}
~~~

Commands:

~~~redis
SADD demo:prod:user-by-city:da-nang U42 U81
SMEMBERS demo:prod:user-by-city:da-nang
~~~

Using the returned IDs, the application reads the corresponding user records. However, **a secondary index is data that must be maintained**. If U42 moves from Da Nang to Ha Noi, the application must update the profile, remove U42 from the old set, and add U42 to the new set. If any step fails, the index drifts out of sync. Consistent update mechanisms, error handling, reconciliation, or rebuild strategies are required.

Likewise, deleting a user or letting a user key expire does not automatically remove that user's ID from application-managed secondary indexes. Key–value structures generally **do not perform cascading deletes across business relationships** based merely on prefixes or key deletion.

## 8. Namespaces and Lifecycles Across Shared Services

In a shared environment, each key group should have an explicit contract:

~~~text
catalog:prod:product:P1001
checkout:prod:cart:C42
identity:prod:session:S9A3
analytics:prod:views:P1001
~~~

The contract should answer:

- Which service **owns** the data and which services are permitted to write or delete it?
- What is the value type? Can it change from string to hash while older clients remain un-upgraded?
- What is the TTL for each key group, and when does it expire?
- Which data can be reconstructed from a source of truth, and which requires durability?
- Who can access the namespace? Where is authorization enforced?
- When an entity is deleted, which indexes, caches, and referencing keys must be cleaned up?

### Distinguishing Key, Partition Key, and Hash Slot

In distributed systems, the API-level key can influence where data is stored, though mechanisms vary widely:

- A DBMS may hash the entire key to select a shard.
- A DBMS may distinguish between a **partition key** and a **sort key**.
- A DBMS may offer mechanisms to colocate related keys for multi-key operations.

Redis Cluster divides the keyspace into **hash slots**. Curly-brace hash tag syntax can influence slot selection for keys that must be coordinated together. However, forcing too many keys into a single slot can create load imbalance. A neat key prefix is therefore no proof that data is evenly distributed or that multi-key operations are valid.

### Hot Keys and Oversized Keys

If all requests hit `demo:prod:views:P1001` at very high frequency, that key can become a hot spot. In some cases, counters can be sharded across multiple buckets and aggregated later; the trade-off is more complex total reads and immediate accuracy guarantees.

If a key holds a multi-megabyte JSON payload while clients only need one small field, every full read/write wastes network bandwidth, memory, and CPU. In such cases, consider splitting the structure, using a hash, defining smaller update units, or switching data models.

## 9. Complete Example: Ephemeral Shopping Cart Management

Requirements:

- Each cart has a unique `cartId`.
- Add items, change quantities, remove items.
- Read the entire cart by ID.
- After one hour of inactivity, the cart may expire.

If storing only `SKU → quantity`, a **Redis hash** can be a good fit:

~~~text
Key: demo:prod:cart:C42
Type: hash
Fields:
    P1001 -> 2
    P1002 -> 1
TTL: 3600 seconds
~~~

Operations:

~~~redis
# Create/update cart items.
HSET demo:prod:cart:C42 P1001 2 P1002 1

# Retrieve the entire cart.
HGETALL demo:prod:cart:C42

# Increase P1001 quantity by 1.
HINCRBY demo:prod:cart:C42 P1001 1

# Remove an item.
HDEL demo:prod:cart:C42 P1002

# Set or extend a one-hour TTL.
EXPIRE demo:prod:cart:C42 3600

# Check remaining TTL.
TTL demo:prod:cart:C42

# Delete the cart after checkout or cancellation.
DEL demo:prod:cart:C42
~~~

**Limitations:** `HINCRBY` only performs arithmetic on a single field; it does not automatically ensure a positive quantity, stock availability, or valid pricing. Business rules must be validated and updated via appropriate mechanisms. Furthermore, `HSET` followed by `EXPIRE` are two separate commands: if the application fails between them, the key can persist without a TTL. Systems requiring strict TTL enforcement need platform-appropriate atomic write-and-expire coordination.

If each line item also requires prices, promotions, color/size options, and nested metadata, a `SKU → quantity` hash may be insufficient. You might consider whole-cart JSON or another structure, then re-evaluate how to prevent lost updates.

### A JSON Option

~~~json
{
  "schemaVersion": 1,
  "items": [
    {"sku": "P1001", "quantity": 2, "unitPriceVnd": 25000},
    {"sku": "P1002", "quantity": 1, "unitPriceVnd": 70000}
  ],
  "currency": "VND"
}
~~~

Reading the full cart is convenient, but two concurrent requests modifying parts of the JSON are prone to **lost updates** if both read the stale value and overwrite it. Versioned conditional writes or transactions/scripts should be evaluated whenever concurrency matters.

## 10. Common Pitfalls

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Using mutable display names or emails as primary keys | Changing info requires migrating keys and references | Use stable identifiers |
| Inconsistent key-generation rules | Collisions, fragmentation, or duplicate keys for one entity | Standardize IDs, encoding, and prefixes |
| Treating tenant prefixes as access control | Cross-tenant data exposure if app skips authorization | Enforce proper authentication, authorization, and isolation |
| Putting secrets inside keys | Sensitive data leaks into tools, logs, and monitoring | Use non-sensitive IDs; manage secrets separately |
| Scanning the entire keyspace to filter by value | Latency and load grow with dataset size | Design proper indexes or choose an appropriate data store |
| Storing large JSON and overwriting from multiple clients | Lost updates and wasted data transfer | Choose appropriate value structures and update mechanisms |
| Using `GET` then `SET` for counters | Lost increments under concurrent requests | Use atomic increment operations |
| Omitting TTL for temporary data | Stale data accumulates | Define expiration policies or periodic cleanup |
| Setting TTL on data that must never be lost | Loss of business records | Separate source of truth from cache |
| Changing value type from string to hash without schema management | Old clients issue incompatible commands or misread data | Maintain versioning/migration contracts |
| Maintaining secondary indexes manually while skipping updates/deletes | Search results drift out of sync with primary data | Implement synchronization, reconciliation, and error handling |

## 11. Self-Practice Exercises

### Exercise 1 — Namespaced Key Naming

A student management application has `studentId = S102`, three environments (`dev`, `staging`, `prod`), and two data types (`profile`, `progress`). Propose four keys representing both data types across any two environments. Then explain why an environment prefix is only an organizational convention and does not guarantee security isolation.

**Hint:** `school:prod:student:S102:profile` and `school:prod:student:S102:progress` are two distinct keys for the same student; changing `prod` to `dev` produces a different key name without changing access permissions.

### Exercise 2 — JSON Value or Separate Counter?

The system frequently increments product view counts and only occasionally reads the product name/description. Is storing views inside the product JSON or in a separate counter key likely more suitable?

**Hint:** A separate counter key allows atomic increments, though you must decide whether the count is authoritative, whether loss is acceptable, and when to aggregate it into reports.

### Exercise 3 — Delimiters and Identifiers

A system allows tenant codes to contain colons. If concatenated directly as `tenant:contact:123`, the application could misparse the segments. Propose an ID encoding method or naming convention that guarantees unambiguous decoding.

**Hint:** Define a canonical escaping or component-encoding format and apply it consistently at both key creation and key parsing sites.

### Exercise 4 — Comparing NX, XX, and Lost-Update Prevention

Two requests concurrently read an existing cart, each adds a different SKU, and both use `SET ... XX` to write back. What can happen?

**Hint:** `XX` only checks that the key exists; the later write can still overwrite and lose the earlier request's change. Per-field updates or version checks are needed.

### Exercise 5 — TTL Design

A session initially has a 30-minute TTL. The application uses `SET` to rewrite the value when the user changes display preferences. Is the original TTL always preserved in Redis?

**Hint:** By default, `SET` clears the existing TTL. If you need to preserve or extend it, specify the policy and use the appropriate command/option.

## 12. Sample Key-Group Specification

In a multi-developer system, document a contract for each data group rather than just listing a few commands:

~~~yaml
logicalName: Shopping cart
keyPattern: "shop:<environment>:cart:<cartId>"
owner: Checkout Service
valueType: Redis hash
fieldRule: "SKU -> integer quantity"
primaryReads:
  - "Get cart by cartId"
primaryWrites:
  - "Set quantity of SKU"
  - "Increment quantity of SKU"
  - "Remove SKU"
ttlPolicy: "3600 seconds after the last qualifying activity"
requiredSemantics:
  - "Avoid lost updates"
  - "Reject invalid quantities"
cleanup: "Expire or delete after successful checkout"
~~~

This is an example of an **application specification document**, not an automatically enforced Redis configuration. The "after the last qualifying activity" policy holds true only if the application **actually renews the TTL** when qualifying activity occurs; calling `EXPIRE` once at creation means expiration after creation.

In addition to the fields above, production specifications should include projected key counts, value sizes, read/write frequencies, access permissions, backup/recovery, durability expectations, schema migration strategy, and hot-key observability.

## 13. Key Takeaways

When designing a key–value data group, answer these questions in order:

1. **Does the application know the key at read time?** If filtering by attributes inside the value is frequent, add indexes or choose a suitable data model.
2. **Is the key unique, stable, and normalized?** Ensure the same business identifier always produces the exact same key.
3. **How is the namespace organized and protected?** Prefixes help with naming, not as a replacement for access control.
4. **At what granularity is the value read and written?** Choose string, JSON, hash, or another structure based on common operations.
5. **Do writes require preconditions or atomicity?** Prevent lost updates when multiple clients modify data concurrently.
6. **Does the data have an expiration?** Define TTLs, lifecycles, and cleanup for secondary indexes or referencing keys.
7. **What does the specific DBMS guarantee?** Verify APIs, partitioning behavior, multi-key limitations, persistence guarantees, and querying capabilities before implementation.

The strength of key–value stores lies in **direct access, simple operations when the key is known, and straightforward efficiency for well-defined access patterns**. Design quality comes from aligning keys, values, namespaces, and operations with the application's actual requirements.
