# Designing Prefixes, Namespaces, and Tenant IDs in NoSQL Keys

## 1. Why design key structure?

In NoSQL databases, keys are often the starting point for reading, writing, and locating data. In a small system, a key might just be a code like `123`. But once an application has multiple resource types, environments, services, and customers sharing infrastructure, a short code is not enough to express **where data belongs and what it means**.

Suppose two different stores both generate order `ord_123`. If data shares one store and the key name is simply:

```text
order:ord_123
```

then the two orders can collide or overwrite each other. A convention with clearer context:

```text
prod:commerce:tnt_7J2:order:ord_123
prod:commerce:tnt_9Q4:order:ord_123
```

The two keys differ by tenant ID, even with the same resource type and local ID.

The example above illustrates **string-based logical keys**. Not every NoSQL database uses a single key string: Redis works directly with string keys; DynamoDB typically uses partition keys and sort keys; Cassandra declares partition keys via columns; MongoDB has `_id` and indexes. The principles of organizing identifiers carry over, while physical storage and query mechanics must be designed for each engine.

## 2. Prefix, namespace, and tenant ID: three distinct roles

| Component | Meaning | Example | Problem solved |
|---|---|---|---|
| **Prefix** | Leading segment of a key per naming convention | `prod:commerce:` | Easy identification and grouping of keys |
| **Namespace** | Logical scope where names and IDs are isolated from other scopes | `commerce:tnt_7J2` | Prevents collisions across apps, business domains, or tenants |
| **Tenant ID** | Stable identifier of a customer/organization in multi-tenant apps | `tnt_7J2` | Defines data ownership and query scope |
| **Resource type** | Data entity label | `order`, `cart`, `invoice` | Distinguishes entities sharing the same local code |
| **Resource ID** | Specific record ID | `ord_123` | Identifies the target object to read or write |

A **prefix** is a way to encode part of a namespace into a key string. A **namespace** is broader than a prefix: it can be implemented via separate databases, separate collections, a `tenantId` column, or a composite partition key. **Tenant** is not synonymous with **user**: one tenant can contain many users, and one user can be granted access to multiple tenants.

Example multi-tenant structure:

```text
Sales management platform
  |
  +-- Tenant tnt_7J2
  |     +-- Order ord_123
  |     +-- User usr_456
  |
  +-- Tenant tnt_9Q4
        +-- Order ord_123
        +-- User usr_890
```

Here `ord_123` does not have to be globally unique across the entire system; it can be unique **within each tenant**, as long as the full identifier always includes the exact tenant scope.

## 3. Proposing a key naming convention

A common pattern when a system uses string keys:

```text
<environment>:<application>:<tenant-id>:<resource-type>:<resource-id>
```

Examples:

```text
prod:commerce:tnt_7J2:order:ord_123
prod:commerce:tnt_7J2:order:ord_124
prod:commerce:tnt_7J2:cart:usr_456
prod:commerce:tnt_9Q4:order:ord_123
```

Meaning of each segment:

1. `environment`: `dev`, `staging`, `prod` to identify the environment, especially when sharing infrastructure.
2. `application`: `commerce`, `identity`, `billing` to distinguish the business owner.
3. `tenant-id`: organization/customer ID, e.g., `tnt_7J2`.
4. `resource-type`: `order`, `invoice`, `profile`, preventing ID collisions across entity types.
5. `resource-id`: stable identifier of the target record.

This ordering is a **convention**, not a universal optimal formula. Some systems put tenant before application; in engines with composite PK/SK, field order also dictates access paths and partitioning. The goal is a rule that is **consistent, unambiguous, and aligned with primary query patterns**.

### Namespaces by service and environment

If two services share one Redis instance:

```text
prod:commerce:tnt_7J2:cart:usr_456
prod:identity:tnt_7J2:session:sess_789
```

application labels reduce collisions. However, adding `prod` does not isolate production from staging in terms of access control or operational safety. Critical environments should still be separated at the infrastructure, credential, and policy layers.

### Adding sub-namespaces when needed

If a resource has parts with distinct lifecycles:

```text
prod:commerce:tnt_7J2:order:ord_123:status
prod:commerce:tnt_7J2:order:ord_123:timeline
```

However, do not split every field into its own key simply because you can add prefixes. When a document needs to be read or updated as a unit, storing it together is usually simpler. Key naming and value structure are related but distinct decisions.

## 4. Delimiters and normalization rules

The `:` delimiter is popular for readability; Redis does not automatically parse colon-separated segments as separate columns. Applications must standardize key generation and interpretation rules.

Decide upfront:

- Fixed labels use lowercase, e.g., `order` consistently rather than mixing `Order` and `orders`.
- IDs use an explicit allowed character set, e.g., `A–Z`, `a–z`, `0–9`, `_`, `-`.
- Each segment has a maximum length limit.
- Data containing `:` must be encoded reversibly and unambiguously, or replaced with an internal ID.
- Do not arbitrarily lowercase case-sensitive IDs.
- All services share the exact same convention for versions, resource type names, and segment ordering.

For example, if you concatenate raw input directly:

```text
tenantId = "north:west"
orderId  = "ord:123"

tenant:north:west:order:ord:123
```

The resulting string cannot be safely split back via a naive `split(":")` call. Proper remedies are **issuing stable internal IDs** or **encoding segments** before concatenation. Arbitrarily swapping `:` for another character can still collide if that replacement character already exists in the source data.

Avoid placing raw emails, company names, phone numbers, or government IDs directly into keys: they can change, bloat key length, and leak personal data into logs, metrics, or observability tools.

## 5. Designing tenant IDs

In multi-tenant apps, a tenant typically represents a company, organization, or store. A tenant can change its display name, domain name, and subscription tier, yet data must remain tied to the same organization.

```text
Tenant ID:     tnt_7J2
Display name:  Hoa Mai Store
Domain:        hoamai.example
```

If the display name changes to "Hoa Mai Store", `tnt_7J2` should stay unchanged. Therefore, a tenant ID should be:

- **Immutable** throughout the tenant's lifecycle, even if name or domain changes.
- **Unique** within its allocation and reconciliation scope.
- **Canonical in format** so one tenant never has multiple spellings.
- **Free of sensitive information** in the ID value itself.
- **Reasonably compact** because it repeats across millions of keys and indexes.
- **Generated with collision protection**, such as opaque IDs or UUIDs where appropriate.

A Tenant ID is an **identifier**, not an **access right**. Knowing the string `tnt_7J2` does not mean a caller is authorized to read that tenant's data.

### Distinguishing tenant, user, and resource IDs

Example:

```text
prod:commerce:tnt_7J2:user:usr_456
prod:commerce:tnt_7J2:cart:usr_456
prod:commerce:tnt_7J2:order:ord_123
```

`tnt_7J2` is the tenant; `usr_456` is a user; `ord_123` is an order. If users can hold permissions across multiple tenants, some user data may live in a global namespace while organization-specific data requires tenant scope. Model memberships and permissions explicitly; never assume a user always belongs to a single tenant.

## 6. Redis: prefixes help organize string keys

In Redis, orders can be stored under hash keys:

```redis
HSET prod:commerce:tnt_7J2:order:ord_123 status PAID total 550000
HSET prod:commerce:tnt_9Q4:order:ord_123 status PENDING total 120000

HGETALL prod:commerce:tnt_7J2:order:ord_123
```

Both tenants have `ord_123`, yet their keys are completely distinct. Redis treats them as **separate key strings** and does not enforce permissions based on the `tnt_7J2` substring.

### Prefixes aid observability, not indexing

To inventory keys within a namespace:

```redis
SCAN 0 MATCH prod:commerce:tnt_7J2:order:* COUNT 100
```

`SCAN` returns the next cursor alongside a batch of keys. To traverse everything, repeat with the returned cursor until cursor `0`. `COUNT` is a hint, not a guaranteed batch size. Under concurrent mutations, a scan does not provide a consistent snapshot and may return duplicates.

**Do not use `KEYS` on API read paths against large Redis instances**: blocking to scan every key can stall the server. If the business needs "a tenant's 20 newest orders," design an ordered access path—such as a sorted set holding order IDs scored by timestamp, then fetching order details from hashes. A prefix in the key name alone does not give you efficient pagination or sorting.

### TTL and cache keys

Example tenant-scoped product cache:

```redis
SET prod:commerce:tnt_7J2:cache:product:prd_88 "{\"name\":\"Book A\"}" EX 300
```

TTL expires stale cache entries after a duration; it does not replace explicit cache refresh or invalidation when underlying data changes and high consistency is required.

If a dashboard result varies by tenant, user, or locale, the cache key must distinguish every dimension that actually changes the output:

```text
prod:commerce:tnt_7J2:cache:user:usr_456:locale:vi:dashboard
prod:commerce:tnt_7J2:cache:user:usr_456:locale:en:dashboard
```

Omitting `tenantId` or `locale` when output depends on them causes the application to serve wrong cached responses even when the underlying database query is correct.

### Redis Cluster and hash tags

In Redis Cluster, `:` **does not place all keys sharing a prefix into the same slot**. Redis provides hash tags using the substring inside `{...}` to compute the slot:

```text
prod:commerce:{tnt_7J2:order:ord_123}:meta
prod:commerce:{tnt_7J2:order:ord_123}:items
```

Two keys with the same hash tag land in the same slot, which helps multi-key operations requiring single-slot co-location. However, tagging all data of a large tenant with just the tenant ID can funnel that tenant's entire load onto a single hot slot. **Logical grouping by tenant** and **physical slot co-location** are two different choices.

## 7. DynamoDB: PK/SK models driven by access patterns

In DynamoDB, partition keys (PK) and sort keys (SK) participate directly in query execution. Consider a shared table `CommerceData`:

| PK | SK | Data |
|---|---|---|
| `TENANT#tnt_7J2#CUSTOMER#cus_42` | `PROFILE` | Customer profile |
| `TENANT#tnt_7J2#CUSTOMER#cus_42` | `ORDER#2026-11-11T08:30:00Z#ord_123` | First order |
| `TENANT#tnt_7J2#CUSTOMER#cus_42` | `ORDER#2026-11-12T10:15:00Z#ord_124` | Next order |
| `TENANT#tnt_9Q4#CUSTOMER#cus_42` | `PROFILE` | Customer in another tenant |

Querying "fetch orders for customer `cus_42` in tenant `tnt_7J2`" uses one PK and an SK prefix condition:

```javascript
import { QueryCommand } from "@aws-sdk/lib-dynamodb";

// Assumes documentClient is already initialized and tenantId
// access permissions have been verified server-side.
const tenantId = "tnt_7J2";
const customerId = "cus_42";

const result = await documentClient.send(new QueryCommand({
  TableName: "CommerceData",
  KeyConditionExpression: "#pk = :pk AND begins_with(#sk, :prefix)",
  ExpressionAttributeNames: { "#pk": "PK", "#sk": "SK" },
  ExpressionAttributeValues: {
    ":pk": "TENANT#" + tenantId + "#CUSTOMER#" + customerId,
    ":prefix": "ORDER#"
  },
  ScanIndexForward: false,
  Limit: 20
}));
```

Starting the sort key with `ORDER#` isolates order items within the selected customer group. Use a lexicographically chronological timestamp format to sort by date. `Limit` caps items evaluated in one Query request; handle `LastEvaluatedKey` when additional pages exist.

This model is built to **list orders by customer**. If an API only knows `tenantId + orderId` without the customer ID, it may need a separate lookup item or a GSI whose keys match that access path. One PK/SK design does not answer every question automatically.

### Do not place all data of a large tenant under the same PK

```text
PK = TENANT#tnt_BIG
SK = ORDER#...
```

This is convenient for tenant-wide reads, yet can create load concentration or oversized item collections. Adding customer ID, day/month, or sharding dimensions helps when queries allow it. Every option changes pagination and cross-group querying, so base it on real access patterns and traffic volume.

## 8. Cassandra: tenant in a composite partition key

Apache Cassandra uses partition keys to determine which partition holds data, and clustering columns to order rows within a partition.

Example table for listing orders by customer:

```sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id text,
    status text,
    total decimal,
    PRIMARY KEY ((tenant_id, customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

The pair `(tenant_id, customer_id)` is a **composite partition key**; `created_at` and `order_id` are clustering columns. You can query:

```sql
SELECT order_id, created_at, status, total
FROM orders_by_customer
WHERE tenant_id = 'tnt_7J2'
  AND customer_id = 'cus_42'
LIMIT 20;
```

In this design, querying solely by `tenant_id` is not a full partition key query; Cassandra does not turn arbitrary filters into efficient reads. If you need to list tenant-wide orders by month, you generally design a dedicated table/access path for that query.

This example also illustrates that tenant ID can live as a **dedicated key column** without colon concatenation. What matters is using the `(tenant, customer)` pair consistently on both writes and reads.

## 9. MongoDB: tenant as a field and index component

With MongoDB, you can keep `tenantId` as its own field and use a unique `_id`:

```javascript
db.orders.insertMany([
  {
    _id: "tnt_7J2:ord_123",
    tenantId: "tnt_7J2",
    orderId: "ord_123",
    customerId: "cus_42",
    status: "PAID",
    createdAt: ISODate("2026-11-11T08:30:00Z")
  },
  {
    _id: "tnt_9Q4:ord_123",
    tenantId: "tnt_9Q4",
    orderId: "ord_123",
    customerId: "cus_42",
    status: "PENDING",
    createdAt: ISODate("2026-11-12T10:15:00Z")
  }
]);
```

Both documents share `orderId` yet have distinct `_id`s thanks to the tenant code. To query by key fields:

```javascript
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true }
);

db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1
});

// Order details, scoped within tenant:
db.orders.findOne({ tenantId: "tnt_7J2", orderId: "ord_123" });

// Customer's order list within tenant:
db.orders.find({
  tenantId: "tnt_7J2",
  customerId: "cus_42"
}).sort({ createdAt: -1 }).limit(20);
```

The compound unique index guarantees no two documents share the same `(tenantId, orderId)` pair in the collection when values are valid. Under sharding, also verify shard-key and unique-index constraints for your MongoDB deployment.

**Do not assume putting tenant inside a string `_id` makes every tenant query fast.** Listing, filtering by customer, or sorting by time requires indexes matching those query predicates. Key names, indexes, and shard keys are three related decisions that do not substitute for one another.

## 10. Key component ordering depends on access patterns

| Business requirement | Suggested key/index | Trade-offs to weigh |
|---|---|---|
| Look up an order by tenant and order ID | `tenant + orderId` | Does not directly support listing by customer |
| List a customer's orders within a tenant | `tenant + customerId`, ordered by date | Direct order ID lookup needs another read path |
| Fetch events within a month | `tenant + yyyyMM + eventId` | Reading across multiple months requires querying multiple buckets |
| Read current shopping cart | `tenant + userId + cart` | Must handle cart lifecycle and TTL if cached |
| Read tenant configuration | `tenant + configName` | Requires invalidation rules when config updates |
| Find customer by email within tenant | Per-tenant email index or separate mapping | Emails can change; personal data must be protected |

For example, `tenant + yyyyMM` works well when queries target a single month, yet complicates multi-month queries. `tenant + customerId` distributes finer per customer, yet if a tenant has one massive customer, concentrated load risk remains.

Before locking in a structure, list the questions the system must answer: **Are tenant and direct ID known upfront? Are chronological lists needed? How does record volume grow per tenant?** A tidy naming convention is no substitute for access-path analysis.

## 11. Overly long keys, hot spots, and partitioning

Tenant identifiers cut two ways: they provide clean logical isolation, yet can skew physical distribution if used as the sole partition key.

### Hot partitions

If one tenant drives outsized volume, placing all of its orders under one PK:

```text
PK = TENANT#tnt_BIG
SK = ORDER#...
```

can create a hot spot. Depending on engine and read patterns, you can add `customerId`, time buckets, or controlled sharding. However:

- Time buckets make single-period queries convenient, yet reading full history must merge multiple buckets.
- Sharding improves write distribution, yet queries must know the shard or fan out.
- Putting customer ID in the partition key optimizes per-customer reads, without automatically solving tenant-wide aggregations.

### Key length

A verbose prefix repeated across millions of records increases storage footprint, bandwidth, and index size. Use stable, concise IDs and sensible domain labels—without over-abbreviating to the point of losing clarity or operability.

### Noisy neighbor

Two tenants may share infrastructure while differing wildly in volume. Prefixes enforce logical identity separation, **not fair resource allocation**. Monitor per-tenant load, partition balance, cache hit rates, rate limits, and isolation strategies for oversized tenants when business demands it.

## 12. Security: namespaces do not replace authorization

Key point: **embedding a tenant ID in a key does not protect it from other tenants.**

Illustrative insecure design:

```java
// Wrong if the header has not been verified to belong to the user's authorized scope.
String key = "prod:commerce:"
        + request.getHeader("X-Tenant-Id")
        + ":order:"
        + orderId;
```

Users can tamper with headers or URL parameters. If the server trusts that value directly for reads, the application opens a cross-tenant data leak vulnerability.

Proper flow:

```text
Request
   |
   v
Authenticate caller identity
   |
   v
Resolve active tenant, verify membership and permissions
   |
   v
Pass verified tenant context into service
   |
   v
Construct key / query filter with tenant
   |
   v
Check resource-level permission and execute data operation
```

If a user belongs to multiple tenants, the server may allow choosing an active tenant, but must verify permissions on every call rather than trusting client-supplied IDs.

Beyond API checks, apply appropriate safeguards at repository layers, database credentials, IAM/ACLs, or physical database isolation when strict isolation is required. Across caches, queues, background jobs, and exports, tenant context must likewise be preserved accurately; a single code path omitting the tenant filter can leak data even when all other paths behave properly.

In particular, if cached data varies by tenant or user permissions, ensure the cache key covers every distinguishing dimension or use equivalent isolation.

## 13. Centralized key generation in Java

To prevent every controller from concatenating keys ad hoc, centralize logic in a **key factory**. Simple example:

```java
import java.util.Objects;
import java.util.regex.Pattern;

public final class KeyFactory {
    private static final Pattern SAFE_SEGMENT =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private final String environment;
    private final String application;

    public KeyFactory(String environment, String application) {
        this.environment = checked(environment);
        this.application = checked(application);
    }

    public String orderKey(String tenantId, String orderId) {
        return String.join(
                ":",
                environment,
                application,
                checked(tenantId),
                "order",
                checked(orderId)
        );
    }

    public String cartKey(String tenantId, String userId) {
        return String.join(
                ":",
                environment,
                application,
                checked(tenantId),
                "cart",
                checked(userId)
        );
    }

    private static String checked(String segment) {
        Objects.requireNonNull(segment, "key segment must not be null");
        if (!SAFE_SEGMENT.matcher(segment).matches()) {
            throw new IllegalArgumentException("Invalid key segment");
        }
        return segment;
    }
}
```

Usage:

```java
KeyFactory keys = new KeyFactory("prod", "commerce");

String orderKey = keys.orderKey("tnt_7J2", "ord_123");
// prod:commerce:tnt_7J2:order:ord_123

String cartKey = keys.cartKey("tnt_7J2", "usr_456");
// prod:commerce:tnt_7J2:cart:usr_456
```

This class only **validates syntax** and constructs strings. It does not verify that the caller has access to `tnt_7J2`. The application must supply a tenant ID obtained from a verified security context. This example assumes IDs follow an allowlist; if your system allows other formats, design a suitable segment encoder.

Centralizing key builders enforces consistent naming, reduces accidental omission of tenant scope, simplifies instrumentation, and prepares for future convention changes.

## 14. Evolving key formats as the system grows

Suppose an application originally served a single customer:

```text
order:ord_123
```

When moving to multi-tenant, you want:

```text
prod:commerce:tnt_7J2:order:ord_123
```

Changing the key builder function does not migrate existing persisted data. A migration plan requires:

1. **Inventory** every place keys are read, written, or deleted, including event consumers and background jobs.
2. **Determine ownership of legacy records** from authoritative sources. Never guess a tenant from a resource code if legacy codes lacked tenant distinction.
3. **Backfill** or run a dual-write phase covering old/new keys with safeguards against lost updates.
4. **Shift read paths** to the new keys; if keeping a legacy fallback, ensure the fallback cannot accidentally read another tenant's data.
5. **Reconcile** counts, payloads, versions, and invalidation status.
6. **Stop reading/writing old keys** and then clean up legacy data in a controlled manner.

You can embed a version into the structure:

```text
v1:prod:commerce:tnt_7J2:order:ord_123
v2:prod:commerce:tnt_7J2:order:ord_123
```

Version prefixes distinguish formats; they do not perform migration automatically. For short-TTL cache keys, letting old keys expire naturally may be acceptable if business allows. For primary source data, ensure complete migration without data loss.

## 15. Operating by tenant

### Observability

Namespaces help analyze keys by application or resource type. However, avoid stuffing every `tenantId`, `userId`, and `orderId` into unbounded-cardinality metric labels: massive label explosions can overwhelm observability pipelines. Prefer aggregate metrics by operation type plus controlled drill-down mechanisms when investigating a specific tenant.

When logs contain full key names, watch out for personal data or sensitive identifiers leaking through logs, debug tools, or third-party platforms. Avoid logging full keys unnecessarily, and protect log access permissions and retention windows.

### Deleting and exporting tenant data

Having a tenant ID in keys helps locate scope, yet does not mean scanning one prefix suffices to delete or export all of a tenant's data. Data may span multiple collections, index tables, caches, event logs, object storage, and backups. Tenant data governance requires a complete storage inventory plus explicit retention, export, and deletion workflows.

### Moving a tenant to dedicated infrastructure

When a tenant grows massive or requires strict isolation, stable IDs and tenant-scoped queries aid inventorying and migration. Still, feasibility depends on the storage model, relationship identifiers, and consistency mechanisms during cutover—not merely the prefix name.

## 16. Case study exercise

An appointment scheduling application serves multiple clinics; each clinic is a tenant. A user may work at multiple clinics. Requirements:

1. Fetch an appointment by tenant and appointment ID.
2. List a doctor's appointments for a single day.
3. Cache the dashboard by tenant, user, and language.
4. Allow a clinic to rename itself without breaking links to historical appointments.

A reference logical key convention:

```text
prod:clinic:tnt_A1:appointment:apt_1001
prod:clinic:tnt_A1:doctor:doc_17:day:2026-11-14:appointments
prod:clinic:tnt_A1:cache:user:usr_09:locale:vi:dashboard
prod:clinic:tnt_A1:cache:user:usr_09:locale:en:dashboard
```

The second key only describes a list access path. To query efficiently, you must choose the corresponding physical structure: sorted set, secondary index, or PK/SK depending on the database and update needs.

Answer for yourself:

- If two tenants both have appointment `apt_1001`, do the keys collide?
- Why do Vietnamese and English caches require two keys when displayed content differs?
- If a user tampers with the tenant ID in a request, what must the backend verify?
- If a doctor has years of appointments, what does grouping by day help with and what limitation does it introduce?
- When a clinic renames itself, why should `tnt_A1` remain unchanged?

Explanation: tenant ID isolates identifier scopes; locale is a dimension affecting output; tenant permissions must be verified server-side; grouping by day optimizes single-day queries while requiring multi-group reads for wider ranges; display names are not immutable technical identifiers.

## 17. Key takeaways

A **prefix** helps identify key groups, a **namespace** establishes naming scope, and a **tenant ID** identifies which customer/organization owns the data. A durable key avoids collisions, stays stable when display attributes change, is easy to construct consistently, and aligns with dominant query patterns.

In Redis, this structure typically appears in string keys; in DynamoDB and Cassandra, equivalent components participate in partition keys and query ordering; in MongoDB, tenant is usually a filtered and indexed field. Regardless of the database, putting a tenant in a key **never replaces authorization checks**, nor does it automatically guarantee balanced load distribution.

When designing a new key type, ask: **Which environment, application, and tenant does this data belong to? Is the ID immutable? Which fields do queries start from? Could this structure create hot spots or complicate tenant-level operations?** Answering these questions forms the foundation for consistent, scalable NoSQL key design.
