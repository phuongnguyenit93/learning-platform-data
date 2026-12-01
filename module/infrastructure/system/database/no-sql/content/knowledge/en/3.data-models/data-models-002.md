# Key–Value: Access by Identifier and Operations on Values

## 1. What Is the Key–Value Model?

Among NoSQL data models, **key–value** organizes information into pairs consisting of a **key** and a **value**. When an application knows a key, it can ask the storage system to retrieve, write, replace, or delete the value associated with that key.

A key–value space can be pictured as a mapping:

\[
\text{Store}: \text{Key} \longrightarrow \text{Value}
\]

Examples:

| Key | Value | Meaning |
|---|---|---|
| `user:42:profile` | `{"displayName":"An","language":"vi"}` | Profile of user 42 |
| `cart:42` | `{"items":[{"sku":"BK-01","quantity":2}]}` | Shopping cart of user 42 |
| `feature:checkout-v2` | `true` | Feature toggle flag |
| `session:7f3c...` | Login session data | Look up state by session ID |
| `rate:api:tenant-17:minute-202611141530` | `18` | Request counter for a time window |

Each key represents an identifier established by application convention. Within the keyspace and scope defined by the product, a key identifies a data item for operations. Depending on the system, a value may be a string, number, binary data, serialized JSON, or a structure natively supported by the database.

**Core idea:** to retrieve information, the application usually **knows or can construct the key**. This model fits operations like “fetch by ID,” “write state by ID,” and “increment a counter by ID” very well.

### 1.1. How Does It Differ from Attribute-Based Search?

Suppose you need to retrieve the profile of the user with ID `42`:

~~~text
GET user:42:profile
~~~

The application constructs the key from the ID, giving it a direct access path.

However, if the requirement is “find all users living in Hanoi,” the application only knows an **attribute**, not the list of keys matching that condition. A pure key–value store may not be able to query on a `city` field inside the value. You may need an additional index, a different data structure, a search engine, or a product that supports richer queries.

Distinguish two questions:

- **Access by identifier:** “What is the value of key `user:42:profile`?”
- **Query by content:** “Which values have the attribute `city = 'Hanoi'`?”

These two requirements lead to different design approaches. Storing JSON inside a value **does not automatically turn** a pure key–value store into a document query system.

### 1.2. Not All Key–Value Products Are Identical

Some products treat values purely as opaque blobs interpreted by the application. Others provide data types and commands for lists, sets, hashes, counters, or complex structures. Still others offer secondary indexes, transactions, conditional expressions, or querying by composite keys.

Therefore, two layers must be kept distinct:

1. **Conceptual model:** an identifier maps to a value.
2. **Concrete guarantees and API:** which value types the product supports, which operations are atomic, how consistent reads and writes are, and how size and TTL are bounded.

This article uses `GET`, `PUT`, and `DELETE` as **conceptual notation**; they are not a universal mandatory syntax across all NoSQL databases.

## 2. Three Components to Understand Clearly: Keys, Values, and Operations

### 2.1. The Key Is the “Logical Address” of Data

A key identifies a data item. In code, a key is typically constructed from business information:

~~~text
profileKey(userId) = "user:" + userId + ":profile"
cartKey(userId)    = "cart:" + userId
orderKey(orderId)  = "order:" + orderId
~~~

If the user ID is `42`, `cartKey(42)` produces `cart:42`. To read the cart, the application does not need to search the `userId` field across all values.

A distinction to keep in mind: a key is both **a data-naming scheme at the application layer** and potentially **an input to physical partitioning** in the database. However, an identical string format does not mean every system partitions or orders keys the same way.

### 2.2. The Value Is the Content Attached to the Key

For example, the value of key `cart:42` might be:

~~~json
{
  "schemaVersion": 1,
  "ownerId": "42",
  "items": [
    { "sku": "BK-01", "quantity": 2 },
    { "sku": "PEN-09", "quantity": 1 }
  ],
  "updatedAt": "2026-11-14T08:00:00Z"
}
~~~

The application must decide what the value should contain: a small field, an entire object, a list, a snapshot, or references to data stored elsewhere. A large value can be convenient to read, but each update requires transferring and writing more data; small values are easier to update independently, but require more keys and multiple reads.

A value containing named fields does not guarantee that the database can filter, sort, or update individual fields separately. You must examine the access model of the **specific product**.

### 2.3. Common Operations

| Conceptual operation | Input → desired result | What to watch out for |
|---|---|---|
| `GET(key)` | Key → existing value or not-found status | Must define how missing keys, timeouts, and permissions are handled |
| `PUT(key, value)` | Key, value → store new or replace | May overwrite by default; check the product |
| `DELETE(key)` | Key → remove data item | Logical delete, physical deletion, and replication may differ |
| `EXISTS(key)` | Key → present or not | Does not replace an atomic conditional check before the next operation |
| `PUT_IF_ABSENT(key, value)` | Write only if the key does not yet exist | Product-dependent; often used for unique creation or idempotency |
| `COMPARE_AND_SET(key, expected, new)` | Write only when the current condition holds | Not a universal API; may be implemented via version/conditional write |
| `INCREMENT(key, delta)` | Modify a numeric value | Available only if supported; atomic scope must be checked in docs |
| `EXPIRE(key, ttl)` | Attach an expiration time | Expiration semantics, precision, and deletion behavior depend on the system |
| `BATCH(keys, operations)` | Multiple operations in one request | A batch is not by default a multi-key atomic transaction |

**“Common” does not mean “supported in every key–value system.”** Always consult the documentation when business logic depends on conditional operations, transactions, post-write durability, or TTL.

## 3. Lifecycle of a Key–Value Pair

Suppose a system manages shopping carts by user ID.

~~~mermaid
flowchart TD
    A["Build key from userId"] --> B["GET cart:42"]
    B --> C{"Does key exist?"}
    C -->|No| D["Create empty cart in application"]
    C -->|Yes| E["Read and decode value"]
    D --> F["Add or edit items"]
    E --> F
    F --> G["Write new value under key"]
    G --> H["Verify write result"]
    H --> I["Subsequent reads use the same key"]
~~~

Main steps:

1. **Determine the key.** The application decides that `cart:42` holds user `42`'s shopping cart.
2. **Read.** The store receives the key and returns the value or a non-existent status.
3. **Interpret.** If the value is JSON, the application decodes it and checks the schema version.
4. **Modify.** Add products, update quantities, or remove items in the cart.
5. **Write.** Persist the new value; under concurrent writes, use an appropriate mechanism to prevent lost updates.
6. **Delete or expire.** The cart may be deleted when the user checks out, or expire according to product policy.

The diagram describes the logical flow; it does not specify which commands the store supports or whether writes are atomic. Concurrency handling is detailed in section 6.

## 4. Designing Keys Around Access Patterns

### 4.1. Define Access Patterns First

Before naming keys, list the questions the system must answer:

| Need | Known inputs | Suggested key |
|---|---|---|
| Fetch profile by ID | `userId` | `user:{userId}:profile` |
| Fetch cart by user | `userId` | `cart:{userId}` |
| Fetch order by order ID | `orderId` | `order:{orderId}` |
| Read feature flag by name | `featureName` | `feature:{featureName}` |
| Count requests per minute by tenant | `tenantId` and time window | `rate:{tenantId}:{yyyyMMddHHmm}` |

Most of the examples above are **point lookups**: the key is known and a single item is retrieved. This is the natural access pattern of key–value stores.

Conversely, if the requirement is “list all orders of a customer from newest to oldest,” a key `order:{orderId}` cannot answer directly. You may need to add a per-customer ID list, aggregated data, an index, or choose a product that supports querying by partition key and sort criteria.

### 4.2. Key Naming Conventions

Key names should help the application identify the data type and avoid name collisions:

~~~text
{domain}:{entityId}:{purpose}
{environment}:{tenantId}:{domain}:{entityId}
~~~

Examples:

~~~text
prod:tenant17:user:42:profile
prod:tenant17:user:42:preferences
prod:tenant17:cart:42
~~~

Practical considerations:

- **Consistency:** standardize casing, delimiters, ID formatting, and delimiter escaping if IDs are free-form.
- **Uniqueness within the required scope:** in a multi-tenant application, do not let two tenants write to the same `cart:42` when isolation is required.
- **Stability:** changing a key format requires a migration plan or reading both old and new formats.
- **No secrets exposed:** do not put passwords, guessable tokens, or sensitive personal data into keys that end up in logs. Use appropriate identifiers and proper access controls.
- **Reasonable length:** long keys increase storage footprint, bandwidth, and sometimes affect performance or cost.
- **Do not assume prefix scans are supported:** naming keys with a `user:` prefix does not guarantee the product provides an efficient prefix-listing API.

**Partitioning note:** many distributed systems determine storage placement via a hash function or partition key. A very frequently accessed key can create a *hot key/hot partition*. Splitting keys to distribute load must be grounded in actual access patterns: appending random suffixes can force a single read to query multiple keys.

### 4.3. When One Entity Has Multiple Access Paths

Suppose you have:

~~~text
user:42:profile -> {"email":"a@example.test","displayName":"An"}
~~~

The application wants to look up a user by email. If the store only supports key access, you can add a mapping:

~~~text
email-to-user:<normalized-email-key> -> "42"
~~~

The read flow is “email → userId → profile”. However, changing an email requires updating **two keys**. Without an appropriate transaction, a failure between the two writes can leave an outdated or incorrect mapping. Race conditions when two requests register the same email simultaneously must also be handled.

This is the trade-off of **application-managed secondary lookups**. Some products provide secondary indexes or dedicated query capabilities; no single indexing approach applies universally to every key–value system.

## 5. Operations on Values: Whole Blob or Partial Structure?

### 5.1. Replacing the Entire Value

In a minimal key–value interface, updating means reading the value, modifying it in the application, and writing the new value:

~~~text
old = GET("user:42:profile")
profile = decode(old)
profile.language = "en"
PUT("user:42:profile", encode(profile))
~~~

This is **pseudocode**, not syntax for any specific product. If a value contains many attributes, changing a single field still requires rewriting the entire value. Thus value size and update frequency directly affect performance.

### 5.2. In-Store Updates

Some key–value databases allow operating directly on server-managed value types, for example:

- incrementing an integer counter;
- adding an element to a set;
- appending an element to a list;
- modifying a field in a hash/map structure;
- setting an expiration time or applying a write-only-if-absent condition.

In those cases, the application does not necessarily have to fetch, edit, and rewrite the whole blob. However, **atomic scope, valid data types, and error behavior** are product-specific.

Example illustrating **Redis** syntax, not generic NoSQL syntax:

~~~redis
SET feature:checkout-v2 "enabled"
GET feature:checkout-v2

SET session:7f3c "user=42" EX 1800
GET session:7f3c
TTL session:7f3c

INCR metric:login:20261114
DEL feature:checkout-v2
~~~

In this example:

- `SET` writes a string value for a key.
- `GET` reads the string value.
- `EX 1800` sets a Time-To-Live in seconds on the `SET` command.
- `TTL` reads the remaining lifetime under Redis semantics.
- `INCR` increments a numeric value managed by Redis.
- `DEL` deletes the key.

Redis also supports other data types and commands, which does not mean every key–value store must support them. Persistence, replication, eviction, and durability of these operations must be verified against configuration.

### 5.3. Structured Values Still Need a Data Contract

Suppose a value encodes JSON for a shopping cart. The engineering team must agree on:

- Which fields are required, and which can be omitted?
- Which unit is used for monetary amounts? Avoid precision loss from unsuitable floating-point numbers.
- Which `schemaVersion` is being written, and how are older versions read?
- If both a user and a background job modify the cart concurrently, how are conflicts resolved?
- Does the value exceed the product's maximum value size or request limit?
- What information should not be stored plaintext in the value, or needs protection via access control/encryption?

**“Flexible schema” does not mean “no schema.”** The application's data contract still exists even when the database does not validate every field.

## 6. Concurrent Writes and the Risk of Lost Updates

### 6.1. Why Can Read–Modify–Write Go Wrong?

Suppose the initial value is:

~~~json
{ "version": 3, "quantity": 1 }
~~~

Two requests A and B concurrently increment `quantity`:

| Time | Request A | Request B |
|---|---|---|
| T1 | Read `quantity = 1` | |
| T2 | | Read `quantity = 1` |
| T3 | Write `quantity = 2` | |
| T4 | | Write `quantity = 2` |
| Result | | Both incremented by 1, yet the result is 2 instead of 3 |

Each individual write can succeed while **the overall read–modify–write sequence remains non-atomic**. Do not mistakenly assume that “key–value has single-key operations” means “every update on that key is automatically concurrency-safe.”

### 6.2. Handling Approaches Depending on Product Capabilities

**Approach A — Atomic increment:** if the store supports `INCREMENT(key, 1)` with suitable guarantees, each request increments directly on the server. This is a natural choice for counters, though it may not solve complex object updates.

**Approach B — Conditional write / compare-and-set (CAS):** write the new value only if the previously observed version or condition still holds.

~~~text
function incrementWithVersion(key):
    repeat:
        current = GET(key)                  // value and version
        next = copy(current)
        next.quantity = current.quantity + 1
        next.version = current.version + 1

        success = COMPARE_AND_SET(
            key,
            expectedVersion = current.version,
            newValue = next
        )

        if success:
            return next
        // Another write intervened: re-read and retry
~~~

This is **pseudocode illustrating the concept**. Command names, how versions are stored, isolation levels, retry overhead, and errors vary by system. Reading the version and checking it before writing must be implemented via an **atomic mechanism provided by the store**, not two separate “check then write” statements on the client.

**Approach C — Server-side transactions or scripts:** some products provide transactions or the ability to execute multiple operations as an atomic unit. Consult the documentation to determine the supported scope: single key, multiple keys, single partition, or multiple partitions.

**Approach D — Redesigning the data structure:** instead of having every operation rewrite one large value, independently updated entities can be split into separate keys or routed through a sequential processor. This trades the simplicity of a single combined read for concurrency control.

### 6.3. Do Not Confuse Atomicity with Idempotency

- **Atomicity:** whether an operation occurs completely within its defined scope.
- **Idempotency:** whether re-executing the same request produces unintended business side effects.
- **Consistency:** which states reads are allowed to observe and how invariants must be preserved.
- **Durability:** whether acknowledged data survives various failure modes.

For example, `INCREMENT` may be atomic, yet a request times out after the server already incremented the counter. If the client retries and increments again, the counter can increase twice. You must design a **request ID/idempotency key** and appropriate conditional writes or transactions if a business operation must be counted only once.

## 7. Missing Keys, Timeouts, and Uncertain Outcomes

The following cases must be distinguished:

| Observation | Possible meaning | How the application should handle it |
|---|---|---|
| Key not found | Key was never written, was deleted, expired, or is not yet visible under the product's read semantics | Clearly define fallback, creation, or error return |
| Key exists, empty value | Valid but empty data, or a data contract bug | Distinguish from “key missing” |
| Connection error before sending | Operation likely did not reach the store | Retry with backoff if appropriate |
| Timeout after sending write | Server may or may not have written; client does not know the outcome | Check idempotency / re-read according to product guarantees |
| Write rejected due to condition | Another request modified the value or key already existed | Return conflict or re-read and recompute |
| Key expires mid-processing | Value just read may no longer exist on the next operation | Design to tolerate time-based expiration |

A `GET(key)` wrapper in code should not conflate `NOT_FOUND` with network errors, authorization errors, or value decoding errors. Whether the application can safely retry also depends on whether the operation is safe to repeat.

## 8. TTL: Values with a Lifecycle

**Time to live (TTL)** expresses how long a data item remains valid under the product's mechanism. TTL is useful for:

- login sessions with expiration;
- caches of regenerable data;
- one-time verification codes (combined with proper single-use conditional checks);
- time-windowed counters;
- tokens or transient workflow state.

Conceptual example:

~~~text
PUT("session:7f3c", sessionData, ttl = 30 minutes)
~~~

You must verify **when TTL starts counting**, whether a new write resets TTL, whether reads extend it automatically, whether expired data is physically deleted immediately, and whether TTL is preserved after restore or failover. Do not assume every database behaves like Redis.

TTL **does not replace** authorization checks, session revocation, legal data deletion policies, or guaranteed removal from backups. For critical data, the application must account for a key disappearing early or remaining observable as defined by the product.

### 8.1. Cache and System of Record Are Different Roles

An application may use a key–value store as a cache in front of its primary database:

~~~mermaid
flowchart TD
    A["Read profile of user 42"] --> B["GET cache:user:42"]
    B --> C{"Valid data present?"}
    C -->|Yes| D["Return cached data"]
    C -->|No| E["Read source-of-truth system"]
    E --> F["Write cache with appropriate TTL"]
    F --> G["Return result"]
~~~

This is the **cache-aside** pattern. It reduces reads against the source system on cache hits, while introducing several questions: how is the cache updated or invalidated on writes, how long can stale data be served, what load hits the source system if the entire cache is lost, and how do you prevent thousands of requests from simultaneously rebuilding a hot key?

Do not automatically treat every key–value store as a cache. Many key–value systems serve as **primary data stores** with dedicated persistence strategies, while caching is an **architectural role** that various technologies can fulfill.

## 9. Scaling: A Key Lookup Can Traverse Multiple Components

In distributed deployments, a key read typically involves steps beyond the logical mapping abstraction:

~~~text
Application
   |
   | GET(key)
   v
Client / router
   |
   | choose partition or node per product mechanism
   v
Node serving the key
   |
   | read data / verify replicas if needed
   v
Result or error
~~~

**Partitioning** splits the keyspace into parts so multiple nodes handle throughput and storage capacity. **Replication** creates copies for fault tolerance, recovery, or serving reads in other locations. Mechanisms vary widely: hashing, range partitioning, primary/replica, quorum, leaderless, single-region or multi-region clusters.

An operation “by key” does not automatically achieve constant latency from the user's perspective. Latency is still affected by network, disk, load, value size, retries, routing, hot keys, replication, and failover.

### 9.1. Hot Keys and Load Distribution

A key such as `feature:global-settings` may be read continuously by every request. If all reads converge on the same serving point, a node or partition can overload even when the total key count is huge.

Mitigations may include application-side caching, read replicas, altering distribution, batching requests, or splitting data; feasibility depends on the system. For a heavily updated centralized counter, some designs use multiple “sharded counters” and sum the results, accepting higher read cost and handling correctness carefully.

### 9.2. Consistency and Durability Must Be Defined

Does reading from a replica after a write immediately return the new value? When a node acknowledges a write and loses power, is the data recoverable? During a cross-region network partition, are requests accepted or rejected?

These are questions about **product guarantees, configuration, and topology**, with no universal answer across all key–value databases. Do not equate “has replication” with “never loses data,” or “has sharding” with “every query scales automatically.”

### 9.3. Do Not Use Full Key Scans as the Default Access Path

Suppose a screen needs to display “the 20 most recent orders of a customer,” while only storing `order:{orderId}`. A naive approach scans every `order:*` key, reads each order's value, filters by `customerId`, and sorts. That can be expensive, slow, hard to paginate, and poorly supported by the product.

A better design **identifies access patterns first**, then chooses keys, indexes, or data models with a matching access path. If multi-dimensional queries are needed, another database or model may be more suitable than a minimal key–value store.

## 10. Design Examples: Sessions, Counters, and Shopping Carts

### 10.1. Sessions by Random Identifier

**Requirement:** the client sends an unguessable session ID; the server must quickly retrieve session info, enforce expiration, and revoke sessions.

~~~text
Key:   session:<opaque-random-session-id>
Value: { userId, issuedAt, sessionVersion, ... }
~~~

Flow: authenticate request → read by session key → validate status/validity → process → on logout, delete or invalidate.

Decisions required: values must not store unnecessary secrets, keys need sufficient entropy, store access control, TTL and revocation mechanism, and handling store unavailability. Do not rely on TTL alone to satisfy all security requirements.

### 10.2. Windowed Request Counters

**Requirement:** rate-limit each tenant per minute.

~~~text
Key:   request-count:tenant17:202611141530
Value: 18
~~~

If the database supports atomic increments and appropriate TTL, each request can increment a value tied to the current window. However, deciding whether to “allow or reject” requires examining atomicity between incrementing, checking the threshold, and creating a new key. If keys reset or are lost during failover, the rate-limit enforcement changes.

This is an **illustration of modeling a fixed window**, not a complete rate-limiting algorithm for all needs. Sliding window, token bucket, and other strategies have different accuracy, load, and storage characteristics.

### 10.3. A User's Shopping Cart

**Requirement:** retrieve the entire cart using only `userId`, update item quantities, and retain state for a period of time.

~~~text
Key:   cart:42
Value: JSON of the entire shopping cart
~~~

**Advantages:** simple lookup; a single read retrieves the whole cart.

**Trade-offs:** a minor change may rewrite the entire value; two concurrent requests can overwrite each other; large values may exceed limits or raise costs; querying “find carts containing SKU X” is not a natural access path.

As the workload evolves, items can be split out or stored using a product-supported data structure. Each choice balances read count, independent updatability, consistency, and storage cost.

## 11. When Is the Key–Value Model a Good Fit?

| Need | Initial assessment | Questions to verify |
|---|---|---|
| Read config by known name | Very natural | How are invalidation and version sync handled? |
| Store sessions by token | Fits the access pattern | TTL, persistence, failover, security? |
| Count events by ID | Suitable if proper increment exists | Atomicity, retries, idempotency, hot keys? |
| Read a profile by ID | Suitable | How large is the value, and how frequent are updates? |
| Fetch cart by user ID | Can be suitable | How are concurrent updates and value size handled? |
| Search people across dozens of attributes | Not a strength of pure key–value | Does the product offer queries/indexes, or is a search engine needed? |
| Multi-dimensional analytics across all data | Evaluate carefully | Is a dedicated analytics/aggregation system available? |
| Update multiple objects with transactional invariants | Strongly product-dependent | Transaction/isolation scope and conflict behavior? |
| Multi-hop relationship traversal in a social graph | Unnatural for simple key lookups | Should a graph or dedicated model be used? |

This table only guides by access pattern. Whether a concrete solution meets throughput, latency, cost, and correctness targets requires reading the documentation and benchmarking on the target system.

### 11.1. Comparison with Other NoSQL Models

- **Document:** structured content is a first-class data object, and many products support querying/indexing fields inside documents. Access by ID remains common; the main difference usually lies in understanding and querying inside values.
- **Wide-column / partitioned-row:** modeled around partition keys, clustering/sort order, and access patterns; can fetch a group of rows by partition key. Key rules must not be assumed identical across products.
- **Graph:** represents vertices, edges, and relationships, supporting connectivity traversals; different from simply fetching a single value by key.

These are **pedagogical model groupings**. Products may support multiple models or offer capabilities beyond strict classification.

## 12. Self-Practice Exercises

### Exercise 1 — Constructing Keys from Requirements

An application has three operations: (A) fetch a profile by user ID; (B) fetch the 10 most recent posts by an author; (C) count views of a post by post ID.

**Question:** which operations map directly to a single key? Which operation likely needs an additional access model?

**Hint:** A uses `user:{id}:profile`; C uses `post:{id}:views` if the product provides safe increments. B requires ordering by author and time; storing only `post:{postId}` is not enough to serve B efficiently.

### Exercise 2 — Finding the Bug in an Update Sequence

Two requests run concurrently:

~~~text
count = GET("likes:post-1")
PUT("likes:post-1", count + 1)
~~~

**Question:** why can the total like count be wrong? What are the ways to fix it?

**Hint:** both can read the same old number and write back the same new number. Use an atomic increment, conditional write/CAS, or an appropriate sequential/transactional mechanism; also consider retries on timeout.

### Exercise 3 — Designing Expiration

A cart key is created with a 24-hour TTL. Each time the user adds an item, the application wants the expiration window to restart from the time of modification.

**Question:** when `PUT` is called, is the TTL guaranteed to refresh automatically?

**Hint:** this cannot be inferred from the key–value model alone. You must check whether overwriting preserves, clears, or refreshes TTL in the **specific product and command**, then choose the appropriate API.

### Exercise 4 — Switching Products

Suppose a system currently uses Redis to store sessions and wants to migrate to another key–value store.

**Question:** which parts of the design can remain unchanged, and what needs to be re-verified?

**Hint:** you can keep the “lookup by session ID” access pattern, naming conventions, session model, and TTL requirements. You must review the command language, how TTL is set, atomicity scope, read/write guarantees, persistence, replication, limits, encryption, and failover behavior. Redis's `GET`/`SET` API is not a universal interface across all products.

## 13. Key Takeaways When Designing with Key–Value

The key–value model is simple because **the key acts as a logical address, and the value is the content attached to that address**. That simplicity makes it design-efficient for access paths where the identifier is known upfront: sessions, configuration, state by ID, counters, shopping carts, and many kinds of ephemeral data.

Yet system quality depends on decisions beyond `GET(key)`: naming keys for balanced load distribution; keeping values reasonably sized with clear structure; managing TTL; controlling concurrent writes; distinguishing missing keys from errors; and verifying consistency, durability, and limits for the specific database.

When analyzing a requirement, ask in order: **What key does the application know? What operations are needed on the value? Are there concurrent writes? How long does the key live? Are reads needed by other criteria? What does the product guarantee?** Only by answering these clearly can you decide whether the key–value model fits or needs to be paired with another storage structure.
