# Key–Value Model: Key-Based Access and Expressiveness Limits

When a user reopens their shopping cart, the application usually already knows the user ID and just needs to fetch the corresponding cart immediately. The **key–value** model fits this access pattern: provide a **specific key** to look up a stored **value**. However, if the question changes to "find all carts containing product X" or "join carts with payment history," the limits of the model begin to show.

This lesson belongs to the **Data Models** chapter of the **DATABASE_FUNDAMENTALS** module. Through a running shopping-cart example, it explains how data is organized, read, and written by key; the boundary between the model and DBMS features; how to choose keys, store values, handle expiration, manage concurrent access, and recognize when relational or document models are needed. This provides the foundation for further study of table structures, keys, integrity constraints, SQL, transactions, indexes, and database operations.

## 1. What Is the Key–Value Model?

In the key–value model, data is viewed as a collection of pairs:

```text
key_1 -> value_1
key_2 -> value_2
key_3 -> value_3
```

Examples:

| Key | Value | Meaning |
| --- | --- | --- |
| `user:42:name` | `"Lan"` | Name of user 42. |
| `cart:user:42` | `{"items":[{"sku":"A12","qty":2}]}` | Shopping cart of user 42. |
| `session:8f3c` | `{"userId":42,"role":"member"}` | Login session info. |
| `feature:checkout-v2` | `true` | Feature flag toggle. |

A **key** is an identifier used to locate a value within the relevant keyspace; systems typically require each existing key to have a value associated with it. A **value** can be a string, number, binary data, an encoded document, or a richer structure if the product supports it.

**Core point:** the application knows **which key to look up**, and the key–value store maps that key to a value. The model does not inherently understand that a JSON string contains fields `sku` or `qty`. Some DBMSs can parse and manipulate structures inside a value; that is an **added product capability**, not a mandatory feature of a pure key–value model.

```mermaid
flowchart LR
    A["Application knows user_id = 42"] --> B["Construct key cart:user:42"]
    B --> C["GET(cart:user:42)"]
    C --> D[("Key–value store")]
    D --> E["Value: user 42's cart"]
    E --> F["Application decodes and displays"]
```

Compared to a **primary key** in a relational database, a key–value store's key also uniquely identifies a stored entry. However, it does not automatically bring concepts like tables, rows, foreign keys, or joins (`JOIN`) as in the relational model.

## 2. How Does Key-Based Access Work?

Three common foundational operations are:

| Conceptual Operation | Meaning | Example |
| --- | --- | --- |
| **`GET(key)`** | Read the value associated with a key. | `GET("cart:user:42")` |
| **`PUT(key, value)`** or **`SET`** | Create or write a value at a key; update semantics can vary by API. | `PUT("feature:checkout-v2", true)` |
| **`DELETE(key)`** | Remove the corresponding stored entry. | `DELETE("session:8f3c")` |

This is **illustrative pseudocode**, not a universal API that runs verbatim on every DBMS:

```text
PUT("user:42:name", "Lan")
GET("user:42:name")           -> "Lan"
GET("user:999:name")          -> NOT_FOUND
PUT("user:42:name", "Lan Anh")
GET("user:42:name")           -> "Lan Anh"
DELETE("user:42:name")
GET("user:42:name")           -> NOT_FOUND
```

Three cases should be distinguished:

- **Key does not exist:** the system may return a not-found status, a special value, or an error depending on the API. Do not assume "not found" equals an empty string or `0`.
- **Key already exists:** a write command may overwrite the old value or apply an `insert-if-absent` / conditional update policy, depending on DBMS capabilities.
- **Value needs partial update:** if the store holds the entire value as a single blob, the application must typically read, modify, and rewrite the whole value; some systems support direct updates on sub-structures.

Lookups by **exact key** are usually very efficient because the system can use hash tables, trees, or other indexing structures to locate data without scanning every entry. In many implementations, hash-based lookup cost can be close to `O(1)` on average, but **that is not a guarantee for every product or scenario**: actual latency also depends on networking, memory, disk, partitioning, value size, and server load.

**Crucial limitation:** knowing a partial key, an attribute name inside the value, or an arbitrary filter condition **is not enough** to guarantee fast lookup. Prefix listing, full scans, JSON queries, or secondary indexes depend on the specific system.

## 3. Running Example: Storing and Retrieving a Shopping Cart

Suppose an e-commerce application has two users:

| User | Cart Key | Illustrative Value |
| --- | --- | --- |
| 42 | `cart:user:42` | `{"items":[{"sku":"A12","qty":2}]}` |
| 77 | `cart:user:77` | `{"items":[{"sku":"B05","qty":1}]}` |

The full value for user 42's cart might be:

```json
{
  "user_id": 42,
  "items": [
    {"sku": "A12", "qty": 2},
    {"sku": "C03", "qty": 1}
  ],
  "updated_at": "2026-12-15T02:00:00Z"
}
```

The application builds keys using a consistent rule: `"cart:user:" + user_id`. When user 42 opens the cart page:

1. The system has identified user 42 after authentication.
2. The application constructs key `cart:user:42` using the chosen convention.
3. The application calls `GET("cart:user:42")`.
4. The data store returns the value or reports not found.
5. The application decodes the value, validates the format, and displays the product list.

When the user increases the quantity of `A12` from 2 to 3, the application must update the corresponding value. If the system only supports writing the whole value, a simple flow is:

```text
cart = GET("cart:user:42")
item = FIND_BY_SKU(cart.items, "A12")
item.qty = 3
PUT("cart:user:42", ENCODE(cart))
```

Here `FIND_BY_SKU` is **application pseudocode** to scan the `items` array and find the element with `sku = "A12"`; it is not a generic DBMS command. In real code, the application must handle missing items, validate inputs, and prevent overwriting concurrent updates.

This design allows fetching **a user's entire cart** with a single key. However, if each cart holds thousands of items, rewriting the whole JSON blob on every single quantity change can waste bandwidth, memory, and cause update contention. In that case, you can consider storing individual items, using data types capable of per-field updates, or changing the modeling approach.

## 4. Key Design: Determining Accessibility

In key–value stores, **the key itself is the primary path to data**. Key design should therefore start from the question: "What information does the application already know at read time?"

### 4.1. Key Naming Conventions

A manageable naming convention:

```text
<domain>:<entity>:<stable-id>[:<subresource>]

cart:user:42
profile:user:42
session:8f3c
inventory:sku:A12
```

This is purely an **application convention**; `:` characters do not automatically carry hierarchical meaning across every DBMS.

Good keys typically share these traits:

- **Derivable from read-operation inputs.** If you want to read a cart by `user_id`, have a deterministic rule to build the key from `user_id`.
- **Stable and unique** within the appropriate namespace. Using a persistent ID is usually safer than a mutable username.
- **Prefixed by domain** to avoid name collisions across sessions, carts, and profiles.
- **Reasonably sized**: overly long keys increase storage and network transfer costs.
- **Free of secrets or personal data in the key**: keys may appear in logs, metrics, or admin tools. For example, use `user:42` instead of placing an email or password in the key name.

Note: naming keys `order:1`, `order:2`, `order:3` **does not guarantee** the DBMS allows querying "all orders in a range" efficiently. Key iteration, prefix ordering, or range lookups are implementation-specific features.

### 4.2. Multiple Lookup Paths for One Object

Suppose a profile is stored at:

```text
user:42 -> {"id":42,"email":"lan@example.test","name":"Lan"}
```

The query "get profile with ID 42" is direct. However, "find user with email `lan@example.test`" cannot derive key `user:42` from the email alone without additional information.

The application can maintain a **secondary mapping**:

```text
user:42                          -> {"id":42,"email":"lan@example.test","name":"Lan"}
user-id-by-email:lan@example.test -> 42
```

When looking up by email, first look up email → ID, then use the ID to fetch the profile. This solves a new access pattern but introduces extra responsibilities:

1. When creating a user, write **both the profile and the email mapping**.
2. When changing an email, remove the old mapping and add the new mapping.
3. When deleting a profile, update or remove the secondary mapping.
4. When two requests attempt to claim the same email, enforce **uniqueness and contention handling**.

If related operations run separately, mid-flight failures or dropped connections can leave the email mapping and profile **out of sync**. Some DBMSs provide multi-key transactions or secondary indexes, but a pure key–value model **does not automatically guarantee** this.

## 5. Expressiveness Limits: Data Can Be Stored, Yet Hard to Query or Constrain

"Expressiveness limits" **does not mean** the key–value model cannot store complex data. You can encode a nested structure into a value. The difference is that **relationships, filter predicates, and consistency rules** are typically not built-in primitives of the minimal model.

| Need | Doing It with Pure Key–Value | Risks or Costs to Weigh |
| --- | --- | --- |
| Read login session by session ID | Look up key `session:<id>`. | Must manage session expiration and security. |
| Get one user's cart | Look up key `cart:user:<id>`. | Large values and concurrent updates can be hard to manage. |
| Find all carts containing `sku = "A12"` | Cannot derive key from SKU; requires scans, secondary indexes, or extra search functionality. | Expensive queries; index can drift from primary data. |
| Get all orders of one customer | Must maintain a list of order keys per customer, or use auxiliary query features. | Adding/deleting orders must synchronize mappings. |
| Join orders with customer profiles | Application can read multiple keys and join in code. | Multiple round trips, latency, and cross-key consistency. |
| Ensure orders always point to a real customer | Requires checks and sync at another layer, or special DBMS capabilities. | No universal foreign key across key–value stores. |
| Filter and aggregate by date, status, amount | Requires separate index tables/sets, pre-computation, or a system with suitable query tools. | Higher write, sync, maintenance, and testing costs. |

For example, a SQL query on a relational database:

```sql
SELECT o.order_id, c.full_name
FROM orders AS o
JOIN customers AS c
  ON o.customer_id = c.customer_id
WHERE o.status = 'paid';
```

clearly expresses a join via foreign key and a filter condition. With a minimal key–value store, producing the same result may require knowing which order keys to read upfront, retrieving them, filtering status in application code, and then fetching customer keys. **Being able to store data does not imply being able to express and execute arbitrary queries efficiently over that data.**

### 5.1. No Unified Table Schema

Values might be encoded as:

```json
{"name":"Lan","age":25}
```

or:

```json
{"name":"Minh","phone":"0900000000"}
```

If the DBMS treats both as **opaque values**, it does not know whether `age` is required or whether `phone` has a valid format. The application must define, validate, version, and migrate value structures when needed.

This **does not mean "key–value is schemaless"**: there can be an **application-layer schema**, encoding rules, or product validation features. The point is that a collection of key–value pairs does not by itself enforce attribute sets, types, and constraints like a relational schema.

### 5.2. No Relationships or Foreign Keys at the Minimal Model Level

Two keys:

```text
order:101 -> {"customer_id":42,"total":150000}
user:42   -> {"name":"Lan"}
```

can easily coexist. However, the `customer_id` field inside `order:101`'s value **does not automatically become a foreign key** referencing `user:42`. When `user:42` is deleted, the minimal model does not block deletion, cascade-delete orders, or repair related references.

To protect cross-key integrity, you need mechanisms orchestrated by the application or provided by the DBMS, such as transactions, validation checks, or redesigning the data model.

### 5.3. Searching by Value Rather Than Key Access

Suppose you need to find every login session with `role = "admin"`. If session keys are random strings such as `session:8f3c` and `session:2b10`, you cannot immediately compute the corresponding keys from `role`.

Possible solutions include iterating over entries (if the DBMS allows), maintaining a secondary mapping from role to a set of session IDs, using an integrated search engine, or moving data needing filtering/aggregation to a suitable store. Each solution changes write, read, sync, and operational costs.

## 6. Concurrent Update Problem: Easy Data Loss Under Read–Modify–Write

Suppose a cart currently has `qty = 1`. Two nearly simultaneous requests both want to **increment the quantity by 1**:

| Step | Request A | Request B |
| --- | --- | --- |
| 1 | `GET` receives `qty = 1` | |
| 2 | | `GET` receives `qty = 1` |
| 3 | Computes `1 + 1 = 2` | |
| 4 | | Computes `1 + 1 = 2` |
| 5 | Writes `qty = 2` | |
| 6 | | Writes `qty = 2` |

The stored result is `2`, whereas two valid increments should yield `3`. This is an example of a **lost update**.

Handling approaches depend on the DBMS and value type:

- Use an **atomic increment** if the DBMS supports it on the field/data type in use.
- Use **compare-and-set (CAS)** or conditional writes with version numbers: write only if the value has not changed; on conflict, re-read and retry with bounded attempts.
- Use **transactions or locking mechanisms** where appropriate when multiple items must be updated.
- Consider changing storage layout: e.g., per-SKU quantities as separate keys if that matches access patterns, while re-evaluating operations requiring cross-SKU consistency.

**Do not extrapolate:** a `SET` on **a single key** may be atomic in some products, but the sequence `GET → compute → SET` does not automatically become a shared atomic transaction because of that. Guarantees regarding atomic writes, multi-key transactions, durability, and consistency must be checked for the specific DBMS.

## 7. Expiration, Storage, and Distribution: Features to Evaluate Separately

The key–value model is often used for sessions, caches, and fast-access values. However, **the data model does not dictate that data must live in RAM, must expire, or must be lost on restart**.

| Concept | Meaning | Questions to Ask |
| --- | --- | --- |
| **TTL (time to live)** | Desired lifetime of an entry if the DBMS supports expiration. | Do keys expire on time? On expiration, what do reads see? |
| **Eviction** | Policy for dropping entries when memory/capacity limits are reached. | When full, does the system return an error or which data gets dropped? |
| **Durability** | Ability of written data to survive failures or restarts per configuration guarantees. | Is there disk persistence, logs, snapshots, or backups? To what point can it recover? |
| **Replication** | Maintaining copies across multiple nodes. | Does read-after-write always see the latest value? What happens if a node fails? |
| **Partitioning / Sharding** | Splitting keys across multiple nodes. | Are keys evenly distributed? Are any keys accessed excessively? |

### TTL Is Not a Permanent Guarantee

For example, a login session expiring after 30 minutes:

```text
PUT("session:8f3c", {"user_id":42}, ttl=1800_seconds)
```

This is **pseudocode** for a system supporting TTL. The application must handle cases where a key is missing due to expiration, explicit deletion, cache eviction, or storage errors. For business records such as paid orders, do not rely on a cache capable of evicting entries as the sole source of truth if durable persistence is required.

### Hot Keys and Load Distribution

Key `settings:global` might receive hundreds of thousands of concurrent reads, creating a **hot key** in certain key-partitioned architectures. Keys containing monotonically increasing timestamps or poorly chosen patterns can also skew load, depending on the partitioning algorithm.

Solutions depend on operation type: application-side caching, read replication/distribution, key splitting, adjusting topology or architecture; load cannot be predicted merely from key length.

## 8. Choosing the Key–Value Model or Another Model?

Start from **access patterns**, integrity rules, query needs, concurrency conditions, and data durability.

| Primary Need | Often Worth Considering | Reason |
| --- | --- | --- |
| Look up configuration by configuration name | Key–value | Key is known; simple operation. |
| Store sessions by random token | Key–value, with suitable TTL mechanism | Direct lookup and session lifecycle control. |
| Cache results by query parameters | Key–value | Deterministic cache keys can be built from inputs; cache invalidation must be handled. |
| Records with nested documents, queried by many fields | Document, if the product has suitable filters/indexes | More convenient for expressing nested structures and attribute lookups. |
| Orders, customers, payments needing foreign keys and multi-table transactions | Relational | Schema, constraints, SQL, and multi-record transactions fit well. |
| Exploring linked networks and finding paths between entities | Graph | Links are central to both the model and queries. |
| Historical aggregate reporting across multiple dimensions | Relational / analytic warehouse | Requires complex filtering, grouping, joining, and aggregation. |

These are **needs-based guidelines**, not rigid rules. Modern systems can combine multiple capabilities: a key–value product may offer rich data types or indexes; a relational DBMS can also store JSON and provide very fast key-based lookups.

A practical architecture can use a **relational store as the primary data source** for orders and payments, while using **key–value as a cache or session store**. When combining systems, clearly define which data is the source of truth, how caches are invalidated, and how to recover when cache data is lost.

## 9. Decisions to Clarify During Design

Before choosing a key–value store, answer these questions:

1. **Where do keys come from?** Does every read request already have a session ID, user ID, or product ID?
2. **Do you need to search by value?** Do you need to filter by date, email, status, or compute sums? If so, which indexes, pre-computed views, or stores will serve that?
3. **What structure do values have and how large are they?** Are values simple numbers, strings, JSON, or collections? Are small sub-parts modified frequently?
4. **Do keys carry sensitive data?** Could naming conventions expose emails, tokens, or business data in logs?
5. **Are keys interrelated?** Must relationships, uniqueness, or all-or-nothing multi-key updates be guaranteed?
6. **Are there concurrent updates?** Are CAS, atomic operations, data versioning, or transactions needed?
7. **Is data loss or expiration acceptable?** What levels of TTL, eviction, disk persistence, backup, recovery, and durability are required?
8. **Is load concentrated on a few keys?** Measure value sizes, access distribution, latency, and hot keys.
9. **How are connections and monitoring handled?** Define timeouts, safe retries, connection limits, access permissions, and operational metrics.

These questions connect studying **data models** with subsequent database fundamentals: schema design, constraints, transactions, concurrent access, indexes, and operations.

## 10. Practice Exercises

### Exercise 1 — Choosing a Key

An application needs to display **inventory info for SKU A12**. Knowing each SKU has one inventory record, propose a key.

**Suggested answer:** `inventory:sku:A12`. The application constructs the key from the known SKU and looks it up directly. If a query "all products with fewer than 5 units left" is needed, keying only by SKU is insufficient for fast lookup without additional query/indexing mechanisms.

### Exercise 2 — Searching by an Attribute Not in the Key

An application stores:

```text
user:42 -> {"name":"Lan","city":"Hà Nội"}
user:77 -> {"name":"Minh","city":"Đà Nẵng"}
```

Question: can you retrieve **all users in Hà Nội** with a single `GET("Hà Nội")`?

**Answer:** no, because `"Hà Nội"` is a value inside records rather than the key of a designed mapping. You need a search mechanism, secondary index (e.g., mapping city → user IDs), scan, or a different model depending on scale and needs.

### Exercise 3 — Spotting an Integrity Bug

The system stores:

```text
order:101 -> {"customer_id":42,"total":150000}
```

but key `user:42` was deleted. Question: does a pure key–value model automatically reject this state?

**Answer:** no. A reference embedded inside a value is not automatically enforced like a foreign key in the relational model. The application or specific DBMS must add checks and synchronization if business rules require it.

### Exercise 4 — Evaluating Two Cart Designs

- **Design A:** one key `cart:user:42` containing the entire cart JSON.
- **Design B:** keys `cart:user:42:sku:A12`, `cart:user:42:sku:C03`, each holding the quantity of one SKU.

Question: which design makes fetching the whole cart easy in one key read? Which makes modifying a single SKU's quantity easy?

**Answer:** A is convenient for reading the whole cart via one key; B can be convenient for updating an individual SKU. However, B needs an additional way to determine the **set of SKU keys** in the cart, such as a separately maintained list or DBMS prefix scanning. If the entire cart must be written atomically, B also introduces a multi-key coordination problem.

### Exercise 5 — Choosing Where to Store Data

An application needs to store **paid orders** for multi-year reconciliation, and also needs to cache regional shipping prices for 5 minutes.

**Suggested answer:** consider a durable data source with appropriate constraints and transactions for orders; use key–value with TTL as a shipping-price cache if requirements are met. Define behavior when the cache expires or is lost; never treat an evictable cache as the sole ledger of record.

## Key Takeaways

**The key–value model excels at accessing data by a known key**: simple conceptual structure and direct lookup. In return, **searching by value contents, linking multiple entities, checking cross-key constraints, and multi-item transactions** may require auxiliary mechanisms or another model. Separating **capabilities of the model** from **features of a specific DBMS** helps accurately evaluate the strengths, limits, and operational costs of a solution.
