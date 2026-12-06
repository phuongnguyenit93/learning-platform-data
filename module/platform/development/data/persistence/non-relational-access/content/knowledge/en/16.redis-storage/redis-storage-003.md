# Designing Key Names, Namespaces, and Organization Identifiers

A Java service stores order state in Redis using the key **order:42**. The system later serves multiple organizations: organizations A and B both have order number 42. If the service keeps using **order:42**, data from the two organizations can overwrite each other. Even after adding an organization ID, other bugs emerge: using a mutable organization name as the key, concatenating strings without rules so two parameter pairs produce the same key, accidentally deleting production environment data, or setting a Redis Cluster hash tag that forces all data of one tenant onto a single shard.

**A Redis key name is part of data design and access boundaries, not just a string for calling GET/SET.** A good convention must let the service clearly identify which environment, system, organization, resource type, and schema version the data belongs to, while governing Redis type, TTL, queries, partitioning, and data migration capability.

This lesson belongs to the **Redis Storage** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. Within the scope of learning how Java applications access NoSQL document, key-value, wide-column, and graph data with MongoDB, Redis, Cassandra, and Neo4j, this lesson focuses on the Redis key-value model and how to choose appropriate keys for caches, sessions, business state, application indexes, and safe read/write operations.

After this lesson, you will be able to:

- Define a **versioned key-naming convention** and apply it consistently in Java.
- Distinguish **organization/tenant ID** from display name, user ID, and resource ID.
- Encode individual key components to prevent collisions, delimiter conflicts, and pattern injection.
- Explain the limits of prefixes for **tenant isolation** and Redis ACL mechanisms.
- Understand **hash tags, key slots, and CROSSSLOT** in Redis Cluster without creating hot shards.
- Design TTLs, secondary indexes, scans, migrations, metrics, and tests by namespace.

## 1. Redis Does Not Automatically Understand Colons in Key Names

Redis stores keys as byte strings and supports value types such as String, Hash, List, Set, Sorted Set, and Stream. Names like **customer:42** and **session:abc** are purely application conventions. Redis does not infer that **:** represents a directory tree or prevent a client from reading another tenant's key.

Examples:

~~~text
order:42
user:42
session:42
~~~

These three keys are distinct; however, **order:42** does not indicate which organization, environment, or schema that order belongs to. As an application grows to multiple services, the same Redis deployment may have consumers writing overlapping names. When that happens, several failures can arise:

| Failure | Scenario | Consequence |
| --- | --- | --- |
| **Tenant collision** | Organizations A and B both write order:42 | Data can be overwritten or leaked across tenants |
| **Service collision** | Payments and orders services both use status:42 | Two systems modify a key they do not exclusively own |
| **Environment collision** | dev and prod share Redis, key is only order:42 | Tests can alter production data |
| **Redis type collision** | Service A uses SET, B uses HSET on the same key | WRONGTYPE errors or corrupted data structures |
| **Version collision** | v1 stores JSON, v2 expects a Hash | Deserialization fails or old code overwrites new data |
| **Entity confusion** | Organization name used in prefix, then renamed | Old data becomes hard to find; a new namespace is spawned |

**Delimiters only aid human readability and prefix-based scan tools.** They do not grant permissions, create real collections, or create transactions.

## 2. Proposed Key Structure and the Meaning of Each Segment

A starting template for a multi-organization system:

~~~text
<application>:<environment>:<service>:<schema-version>:tenant:<tenant-id>:<resource-type>:<resource-id>[:<purpose>]
~~~

The **<** and **>** markers in the template indicate value placeholders, not literal characters in the key. This lesson uses **lp** for learning platform; real names should be short, fixed, and controlled.

Illustrative examples with IDs verified as safe tokens:

~~~text
lp:prod:orders:v1:tenant:org-42:order:order-100
lp:prod:orders:v1:tenant:org-42:order:order-100:status
lp:prod:orders:v1:tenant:org-42:idempotency:op-999
lp:prod:identity:v1:tenant:org-42:session:sess-7
lp:staging:orders:v1:tenant:org-42:order:order-100
~~~

In production code, **dynamic IDs are encoded into safe tokens** instead of concatenated raw as shown for illustration. Static segments like **lp/prod/orders/v1/tenant/order** should never be taken freely from HTTP requests.

| Segment | Meaning | Rule |
| --- | --- | --- |
| **application** | Application space owning the key | Short, organizational name; avoid colliding with other apps |
| **environment** | Deployment environment | Configured value like dev, staging, prod; still prefer dedicated Redis deployments for prod |
| **service** | Owning scope or team | Fixed name, not tied to refactor-prone Java class names |
| **schema-version** | Key/value representation version | v1, v2; increment on incompatible changes |
| **tenant-id** | Stable organization/tenant identifier | Obtained from authenticated and authorized context |
| **resource-type** | Object kind or storage purpose | order, cart, session, idempotency, quota, index |
| **resource-id** | Record identifier within the defined scope | Canonical ID; do not substitute display name for ID |
| **purpose** | Optional suffix when one object has multiple keys | status, lock, metadata, attempts; add only when needed |

This template is **a team-chosen contract**, not mandatory Redis syntax. Segment order can vary, as long as it is consistent and tested. If there is a requirement to scan all data of a tenant, keep tenant-id at a fixed position and plan an enumeration approach rather than placing prefixes arbitrarily.

### Do We Always Need All Eight Segments?

No. A small system using Redis strictly as a cache might choose **app:env:tenant:type:id**. Still, retain enough segments to avoid name collisions in real deployments. Some keys are system-wide, such as shared feature flag configurations; these can live in a separate **global** namespace instead of faking a tenantId such as **all**.

**Principle:** every key must have one **owner**, one data type, one TTL policy, and a verifiable way to create, find, and delete it.

## 3. Organization Identifiers: Tenant ID Is Not the Organization Name

In a multi-tenant system, at least four types of IDs can appear together:

| Type | Example | Should it be the tenant namespace? |
| --- | --- | --- |
| **Organization ID / tenant ID** | org-42, issued UUID | Yes, if immutable and unique by contract |
| **Organization display name** | Công ty A, Company A | No: can collide, be renamed, contain PII, or special characters |
| **User ID** | user-900 | Identifies a user only, **does not** replace tenant ID |
| **Resource ID** | order-100 | Must be scoped under the tenant, unless truly globally unique |

A user may belong to multiple organizations. When a user switches workspaces from **org-A** to **org-B**, the service must take the **active tenant** from a server-authenticated/authorized context rather than accepting an arbitrary tenantId from a query parameter.

~~~mermaid
flowchart TD
    U["Authenticated HTTP request"] --> A["Check membership and active organization"]
    A --> T["TenantContext: authorized orgId"]
    T --> K["RedisKeyFactory"]
    I["Business Resource ID"] --> K
    K --> R["Tenant-namespaced Redis key"]
    X["Client-supplied organization name"] -.->|"Do not use as tenant identity"| K
~~~

### Why Are Stable IDs Needed?

If a display name changes from **Acme Ltd** to **Acme Vietnam**, every key built from the new name differs from the old key. The system can suffer cache misses, create duplicate state, or leave data unreachable under the new logic. With an immutable tenantId, renaming the company does not alter the namespace.

Even when resourceId is a UUID, the tenant prefix still provides value for **governance, per-organization data deletion, observability, and permission scoping**. A globally unique UUID alone does not automatically supply every property of multi-tenancy.

### Tenant ID Must Have One Source of Truth

Put the same ID issued by the organization management system into MongoDB, Redis, Cassandra, or Neo4j when those systems need to reference the tenant; yet verify the **purpose and storage format** per engine. Never derive tenantId from a substring of displayName or an email domain, as those values are not durable business keys.

## 4. Component Encoding to Prevent Key Collisions and Pattern Injection

Direct string concatenation can cause two parameter pairs to produce the same key:

~~~text
tenant = "a:b", orderId = "c"
tenant = "a",   orderId = "b:c"

If key = "tenant:" + tenant + ":" + orderId
both can become "tenant:a:b:c".
~~~

Characters such as **:**, **{**, **}**, **\***, **?**, whitespace, Unicode, and control characters also pose risks when keys are used with Redis Cluster hash tags, SCAN MATCH, or logs. Do not try to fix this simply by replacing every **:** with an underscore: that substitution can likewise create collisions between distinct original inputs.

A straightforward approach is to **encode each dynamic component individually using unpadded URL-safe Base64** over UTF-8 bytes:

~~~text
Tenant ID --UTF-8--> bytes --Base64 URL-safe--> tenant token
Order ID  --UTF-8--> bytes --Base64 URL-safe--> order token

static prefix + tenant token + type prefix + order token
~~~

This preserves byte-level distinguishability of the IDs while eliminating delimiters or glob wildcards from user input. It is **not security encryption**: Base64 is reversible and does not hide PII.

### Normalize Inputs Before Encoding

Lock down rules for each ID type:

- Tenant ID uses a canonical UUID or an immutable ID with controlled syntax.
- Are IDs case-sensitive? Are **"Abc"** and **"abc"** the same entity?
- Should leading/trailing whitespace be trimmed, Unicode normalized, or lowercased? Only do so when the **domain contract** specifies it; never silently alter legitimately issued IDs.
- Is there a byte-length limit to prevent overly long keys or memory abuse?
- Empty, null, control-character, or malformed IDs must be rejected immediately at the boundary.

**Key encoding does not automatically normalize identity.** If one system uses lowercase tenant IDs while another preserves uppercase strings, they will still produce two distinct namespaces despite both using Base64.

## 5. Java: Building a Centralized RedisKeyFactory

Do not scatter key concatenation across controllers, services, repositories, and jobs. Put the rules into one tested component; business code should never write **"tenant:" + tenantId** differently in different places.

Java 17+ example:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Objects;

public final class RedisKeyFactory {
    private static final int MAX_DYNAMIC_BYTES = 128;
    private final String prefix;

    public RedisKeyFactory(
            String application,
            String environment,
            String service,
            int schemaVersion) {

        if (schemaVersion < 1 || schemaVersion > 99) {
            throw new IllegalArgumentException("invalid schemaVersion");
        }
        this.prefix = fixed(application)
            + ":" + fixed(environment)
            + ":" + fixed(service)
            + ":v" + schemaVersion;
    }

    public String order(String tenantId, String orderId) {
        return orderPrefix(tenantId) + segment(orderId);
    }

    public String orderPrefix(String tenantId) {
        return prefix + ":tenant:" + segment(tenantId) + ":order:";
    }

    public String idempotency(String tenantId, String operationId) {
        return prefix + ":tenant:" + segment(tenantId)
            + ":idempotency:" + segment(operationId);
    }

    public String session(String tenantId, String sessionId) {
        return prefix + ":tenant:" + segment(tenantId)
            + ":session:" + segment(sessionId);
    }

    private static String fixed(String value) {
        Objects.requireNonNull(value, "fixed segment");
        if (!value.matches("[a-z][a-z0-9-]{0,31}")) {
            throw new IllegalArgumentException(
                "Static prefix allows only lowercase letters, digits, and -");
        }
        return value;
    }

    private static String segment(String value) {
        Objects.requireNonNull(value, "dynamic segment");
        if (value.isBlank()) {
            throw new IllegalArgumentException("ID must not be blank");
        }

        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        if (bytes.length > MAX_DYNAMIC_BYTES) {
            throw new IllegalArgumentException("ID is too long");
        }
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(bytes);
    }
}
~~~

**Design notes:**

- Static prefixes accept only system-managed deployment configuration, never arbitrary values from requests.
- Every dynamic ID is encoded identically; characters like **:**, **{**, **}**, and **\*** from user data cannot intrude into the key structure.
- **orderPrefix(tenantId)** is centralized so scan/index tasks follow the exact same convention.
- **MAX_DYNAMIC_BYTES** prevents excessively long keys; this example threshold should be tuned to real ID formats rather than treated as a mandatory Redis limit.
- This code assumes input IDs are already in **canonical form**. If the domain allows equivalent identifier variants, validate/normalize at a clearly contracted boundary before calling the factory.
- Version refers to the **key/value representation version**, not the Redis server binary version.

Usage example:

~~~java
RedisKeyFactory keys =
    new RedisKeyFactory("lp", "prod", "orders", 1);

String orderKey = keys.order("org-42", "order-100");
String idemKey = keys.idempotency("org-42", "op-999");

System.out.println(orderKey);
System.out.println(idemKey);
// Dynamic tokens are URL-safe Base64, containing no ':' from supplied data.
~~~

Do not treat **orderKey** as an access secret. Key shapes can be observed by operators or authorized Redis clients. Security must live in authentication/authorization, network policy, and Redis configuration, not in "hard-to-guess key names."

## 6. Using StringRedisTemplate with Constructed Keys

Suppose the service stores temporary state in Redis while MongoDB is the primary data source for orders. A Java service can use Spring-managed **StringRedisTemplate**:

~~~java
import java.time.Duration;
import java.util.Optional;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class OrderStatusCache {
    private final StringRedisTemplate redis;
    private final RedisKeyFactory keys;

    public OrderStatusCache(
            StringRedisTemplate redis, RedisKeyFactory keys) {
        this.redis = redis;
        this.keys = keys;
    }

    public void put(
            String tenantId, String orderId, String status) {
        redis.opsForValue().set(
            keys.order(tenantId, orderId),
            status,
            Duration.ofMinutes(15)
        );
    }

    public Optional<String> find(
            String tenantId, String orderId) {
        return Optional.ofNullable(
            redis.opsForValue().get(keys.order(tenantId, orderId))
        );
    }

    public boolean invalidate(
            String tenantId, String orderId) {
        return Boolean.TRUE.equals(
            redis.delete(keys.order(tenantId, orderId))
        );
    }
}
~~~

This is a TTL-backed cache. **Never use a tenant-prefixed Redis key as a substitute for organization access checks.** Callers must obtain tenantId from a verified context before the adapter builds the key. If the application accepts an unauthorized tenantId from the client, an attacker can still read another tenant's key through the service.

Also, when cache deletion returns **false**, it may simply mean the key did not exist. Do not treat this by default as a critical business failure if cache misses are permitted.

### 6.1. Create-If-Absent for Idempotency Keys

Example using **SET NX with TTL** via Spring Data Redis:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class IdempotencyMarker {
    private final StringRedisTemplate redis;
    private final RedisKeyFactory keys;

    public IdempotencyMarker(
            StringRedisTemplate redis, RedisKeyFactory keys) {
        this.redis = redis;
        this.keys = keys;
    }

    public boolean firstSeen(
            String tenantId, String operationId) {
        Boolean created = redis.opsForValue().setIfAbsent(
            keys.idempotency(tenantId, operationId),
            "IN_PROGRESS",
            Duration.ofMinutes(10)
        );
        return Boolean.TRUE.equals(created);
    }
}
~~~

**setIfAbsent(key, value, Duration)** sets both marker and TTL via an appropriate Redis operation, avoiding a gap between **SETNX** and **EXPIRE**. However, this marker **is not yet** a complete exactly-once mechanism:

- If business processing has not finished before the marker TTL expires, a duplicate request can run again.
- If the marker is written but the service crashes before writing the order, the client may be blocked despite no result existing.
- If Redis loses data or evicts the key, the marker disappears; the primary data source must still enforce proper idempotency/uniqueness.
- Results/operationIds must be persisted in a data store with an appropriate transaction if the business requires strict deduplication.

Thus, proper namespacing is only a **necessary condition**. The guarantee level still depends on how values are written, transactions, TTL, and recovery.

## 7. One Key Should Have One Data Type and One Owner

Redis returns **WRONGTYPE** when a command does not match the stored value type, such as **HGETALL** on a String.

~~~text
lp:prod:orders:v1:tenant:<t>:order:<id>           -> String holding status
lp:prod:orders:v1:tenant:<t>:order-hash:<id>      -> Hash holding fields
lp:prod:orders:v1:tenant:<t>:order-index         -> Sorted Set
~~~

**<t>** and **<id>** in the example are placeholders for encoded tokens. Resource-type segments like **order**, **order-hash**, and **order-index** should be fixed. Never reuse the same key for both String and Hash merely because two application versions use different serializers.

| Data Type | Common Redis Commands | Resource Name Should Reflect |
| --- | --- | --- |
| String | GET, SET, SET NX | status, token, cache-value |
| Hash | HGET, HSET, HGETALL | profile, metadata |
| Set | SADD, SMEMBERS, SSCAN | index-members, membership |
| Sorted Set | ZADD, ZRANGE, ZRANGEBYSCORE | timeline, leaderboard, index-time |
| List | LPUSH, LPOP, LRANGE | queue-like list when appropriate |
| Stream | XADD, XREADGROUP | event-stream, consumer-group scope |

**Redis type names do not guarantee compatible serializers.** If one service writes JSON while another reads with a different Jackson class, both still use String yet deserialization can fail. Value schema versions, ownership, and handling contracts must be specified.

### Choosing One vs. Multiple Keys for an Entity

You can store order status/metadata in **one Hash** so fields share a lifecycle, or split them into purpose-specific String keys. Redis TTL applies to the **key**, not by default to individual Hash fields like a database row. If fields require different TTLs, a multi-key design may fit better—though you must consider atomicity across multi-key updates.

**Do not optimize by splitting every field into its own key**: key names carry memory overhead and increase operation counts. Measure payload size, key count, access paths, TTLs, and update costs under real workloads.

## 8. Redis Cluster: Prefixes Do Not Automatically Determine Hash Slots

In Redis Cluster, keys are assigned to **hash slots** via CRC16 across **16,384 slots**. A neat prefix does not mean keys for the same tenant live on the same node. Redis supports **hash tags**: when a key name contains a valid **{...}** pair, the substring inside the braces is used to compute the slot per hash-tag rules.

For example, two keys:

~~~text
lp:prod:orders:v1:{tenant:org42:order:100}:status
lp:prod:orders:v1:{tenant:org42:order:100}:metadata
~~~

share the same hash tag content and therefore map to the same slot. This helps when you need a multi-key operation requiring same-slot placement (such as transactions/scripts in Redis Cluster).

Conversely:

~~~text
lp:prod:orders:v1:tenant:org42:order:100:status
lp:prod:orders:v1:tenant:org42:order:100:metadata
~~~

have no guarantee of landing in the same slot simply because they share a prefix; a multi-key script or command may fail with **CROSSSLOT**.

### 8.1. Choosing the Right Hash Tag Granularity

| Hash Tag | Effect | Downside |
| --- | --- | --- |
| **{tenant:<t>}** | All tenant keys are pushed into one slot | Large tenants can create a **hot slot/hot shard** and limit scaling |
| **{tenant:<t>:order:<id>}** | Keys of the same order share a slot | Hard to perform atomic operations across different orders |
| **{session:<id>}** | Keys of the same session share a slot | If ID omits tenant, collisions/tenant scope must be controlled in the full name and tag meaning |
| No hash tag | Redis distributes across slots based on the full key name | Multi-key operations are not guaranteed to land on the same slot |

**Do not default to {tenantId} for every key.** For a tenant with millions of orders, funneling everything into one slot can overload one shard while others sit idle. Choose granularity small enough to serve the operations that truly require atomicity, such as per **aggregate/order**.

### 8.2. Java Creating Two Same-Slot Keys per Aggregate

You can add a dedicated builder for key groups that require co-location:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class RedisOrderClusterKeys {
    private static String enc(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Blank ID");
        }
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }

    private static String base(String tenantId, String orderId) {
        String t = enc(tenantId);
        String o = enc(orderId);
        String tag = "{tenant:" + t + ":order:" + o + "}";
        return "lp:prod:orders:v2:tenant:" + t + ":" + tag;
    }

    public static String status(String tenantId, String orderId) {
        return base(tenantId, orderId) + ":status";
    }

    public static String metadata(String tenantId, String orderId) {
        return base(tenantId, orderId) + ":metadata";
    }
}
~~~

This illustrates **co-location**; application code should draw the static prefix from shared configuration/factories rather than hard-coding **prod**. Two keys for the same order share a tag and thus share a slot, while different orders generally distribute across other slots.

**Note:** hash tag content in Redis is merely the substring hashed by the slot algorithm, not a permission mechanism. Multi-key commands still require data and authorization checks. Cross-slot operations may not be possible in a single Redis Cluster script/transaction; when business logic demands transactions across orders in different slots, revisit the data model or workflow.

## 9. Namespaces Are Not a Security Wall Between Organizations

A Redis client authorized to call GET on tenant B's key can still read that key if the Redis policy allows it. The prefix **tenant:A** does not cause Redis to check "does this user belong to A?"

Layered design:

1. **Application authorization:** the service authenticates the user and membership, selecting the right tenantId on the server.
2. **Key factory:** requires a verified tenantId and never accepts an arbitrary key directly from HTTP.
3. **Redis access policy:** grant least-privilege credentials/permissions per service, restricting commands and key patterns where appropriate.
4. **Network/deployment isolation:** environments or organizations with strict requirements may need dedicated Redis instances/clusters.
5. **Audit and observability:** detect anomalous access, tenant mismatch errors, and out-of-scope deletions/scans.

Redis ACLs can restrict commands and key patterns per credential in supported versions; for instance, a **key pattern** can scope credentials to a specific service prefix. However, Redis ACLs **do not automatically map an HTTP user's access token to a tenantId**, unless the application and credential architecture are explicitly built to do so.

If **one shared Redis credential serves the entire service** and the pattern permits all tenants, Redis cannot distinguish tenant A's requests from tenant B's at the Redis layer. Tenant protection then rests primarily at the application boundary. For sensitive data or regulatory isolation requirements, evaluate dedicated deployments, encryption, key management, and auditing instead of relying on prefixes.

### Never Put Secrets/PII Into Key Names

Redis keys can appear in logs, admin tools, memory diagnostics, backups, or telemetry. Never use raw email addresses, phone numbers, access tokens, OTPs, or passwords as a key segment. **Base64 does not hide content.**

Prefer randomly generated opaque IDs that are uniquely meaningful. If deriving keys from sensitive inputs is unavoidable, consider **HMAC with a system-managed key** instead of simple guessable hashes; mind HMAC secret rotation and key migration. Never treat key-name hashing as a substitute for data encryption or authorization.

## 10. TTL and Lifecycles Tied to Each Namespace

Key naming must come with **expiration policies**, rather than letting every key live forever by default:

| Key Group | Example | Reference Policy |
| --- | --- | --- |
| Order status cache | order:<id> | Finite TTL, invalidated when source changes |
| Login session | session:<id> | Idle TTL + hard expiry/revocation per security policy |
| Idempotency marker | idempotency:<op> | Purpose-built TTL; primary source still enforces dedup |
| Distributed lock | lock:<id> | Lease/TTL, owner token, and safe release rule |
| Application secondary index | order-index | Lifecycle aligned with member data, reconciliation process |
| System configuration | config:<id> | May not expire if owner and cleanup are defined |

Two principles:

- **SET** overwriting a Redis value normally drops the existing TTL unless a TTL option or **KEEPTTL** is specified. A task updating a value can accidentally turn a temporary key into a non-expiring one.
- **Eviction** due to memory pressure can delete cache entries early; TTL is not a guarantee that data survives until its deadline. Durability also depends on AOF/RDB, replication, and failover.

For sessions/tokens, read paths must check deadlines/revocations per policy, not rely solely on key presence. For caches, accept cache misses and be able to rebuild from the primary source.

### Separate Namespaces During Migration and Cleanup

**v1** and **v2** may coexist for a period. If new keys have improper TTLs, old keys can linger too long. A cleanup plan for an old namespace should specify retention windows, criteria confirming no readers/writers remain, deletion volume, and post-rollout monitoring.

## 11. Listing Keys: SCAN Is Not a Complete Secondary Query

A naming convention helps operational tasks iterate by prefix:

~~~text
SCAN 0 MATCH lp:prod:orders:v1:tenant:<encoded-tenant>:order:* COUNT 100
~~~

Here **<encoded-tenant>** is the URL-safe Base64 token produced by the same key factory, not raw client input interpolated into the SCAN pattern.

However:

- **COUNT 100** is only a work-per-call hint, not an exact limit of 100 keys or a maximum per batch.
- SCAN may return an empty batch with a **non-zero cursor**; you must iterate until the cursor completes or stop based on an application budget.
- SCAN can return duplicate elements and does not provide a fixed snapshot when the keyspace changes.
- **MATCH** is a glob pattern, not an access control; an unencoded tenant string containing **\*** can widen the scan scope.
- In Redis Cluster, scanning across primary nodes depends on the client/API; never assume scanning one node covers every key in the cluster.
- **KEYS pattern** on a large keyspace can impose severe load and is unsuitable for production HTTP paths.

### 11.1. Java Spring Data Redis: Scanning a Prefix Within a Budget

~~~java
import java.util.ArrayList;
import java.util.List;
import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisOrderKeyInspector {
    private final StringRedisTemplate redis;
    private final RedisKeyFactory keys;

    public RedisOrderKeyInspector(
            StringRedisTemplate redis, RedisKeyFactory keys) {
        this.redis = redis;
        this.keys = keys;
    }

    public List<String> sample(
            String tenantId, int maxKeys) {
        if (maxKeys < 1 || maxKeys > 500) {
            throw new IllegalArgumentException("maxKeys out of bounds");
        }

        ScanOptions options = ScanOptions.scanOptions()
            .match(keys.orderPrefix(tenantId) + "*")
            .count(100)
            .build();

        List<String> found = new ArrayList<>();
        try (Cursor<String> cursor = redis.scan(options)) {
            while (cursor.hasNext() && found.size() < maxKeys) {
                found.add(cursor.next());
            }
        }
        return found;
    }
}
~~~

This example only serves **inspection within the deployment scope that redis.scan(...) actually supports**. It does not prove every key across a cluster was enumerated; it does not deduplicate, and keys should not be returned to end users. To scan an entire cluster accurately, use an API/connection capable of iterating all primary nodes or an application-managed key catalog.

**The maxKeys cap in Java** does not bound the total cost of the SCAN command or runtime; the application also needs deadlines, concurrency limits, and rate limiting. For bulk deletions, prefer background jobs with checkpoints, auditing, and controlled batching over an unbounded HTTP scan-and-delete request.

## 12. Tenant Secondary Indexes: Proper Naming Alone Is Not Enough

Redis does not automatically index attributes like MongoDB. If a service needs to "list all orders of org-42 by time," simply naming keys **tenant:org-42:order:<id>** does not provide an ordered, efficient query.

One design maintains a **Sorted Set**:

~~~text
Primary order key:
  lp:prod:orders:v1:tenant:<t>:order:<id>

Index key:
  lp:prod:orders:v1:tenant:<t>:order-index-by-time

ZADD order-index-by-time <createdAtEpochMillis> <order-id>
ZRANGE order-index-by-time 0 49
~~~

Placing the index key inside the same tenant namespace prevents cross-organization reads. However, **SET of the order value** and **ZADD to the index** are two separate operations; if the server or Java fails between them, the index can miss or retain stale members.

Ways to handle this:

- If consistency requirements are relaxed and the index can be rebuilt: accept eventual updates and add a reconciliation job.
- If multi-key atomicity is needed: use Lua/transactions within the proper Redis scope, and in Redis Cluster ensure keys share a hash slot.
- If a single tenant-wide index key holds huge numbers of orders, evaluate **hot-slot** effects and large-ZSET maintenance costs.
- When an order expires by TTL or is deleted, clean up its member; order key TTL does not automatically remove elements from the Sorted Set.
- For critical business data, consider keeping MongoDB/Cassandra/Neo4j as the primary query source, with Redis as a recoverable cache/projection.

**Partitioning warning:** you cannot simultaneously demand a single ZSET holding every key/order of a tenant and expect updates to that ZSET to distribute evenly across shards. One Redis key is one object on one slot. Distributing it requires changing to bucketed or segmented indexes and accepting result-merging overhead.

## 13. Changing Namespaces and Migrating Schemas Without Data Loss

Suppose v1 is:

~~~text
lp:prod:orders:v1:tenant:<t>:order:<id> -> String "PAID"
~~~

and v2 needs a Hash:

~~~text
lp:prod:orders:v2:tenant:<t>:order:<id> -> Hash
  status = PAID
  updatedAt = 2026-11-29T10:00:00Z
~~~

**Never change deserialization on the same key while ignoring old data.** A migration roadmap can include:

1. **Define the v2 contract:** key pattern, Redis type, serializer, TTL, tenant verification, and field schema.
2. **Deploy v2 writers:** with versioned metrics and stable IDs; decide how to handle old writers still running.
3. **Bounded compatibility reads:** prefer v2, intentionally fall back to v1, with a plan to retire fallback.
4. **Batch/tenant backfill:** migrate old keys to new keys using appropriate operations, checkpoints, throttling, and type checks.
5. **Preserve TTL semantics:** do not accidentally extend sessions/OTPs or make v2 caches immortal. Read remaining TTL and apply the proper policy; handle keys that expire during migration.
6. **Observe correctness:** track cache hit/miss, key counts and sizes by version, error logs, WRONGTYPE, and fallback rates.
7. **Stop v1 readers/writers:** only after confirming all relevant instances, jobs, and clients use v2.
8. **Clean up v1 safely:** use background scan/checkpoint jobs, considering Redis Cluster, backups, and audits.

Commands like **RENAME** do not resolve serializer/type changes and have slot restrictions in Redis Cluster when keys reside in different hash slots. **DUMP/RESTORE** likewise does not create a consistent migration plan under concurrent writes; TTL and overwrite semantics must be understood.

If Redis is strictly a cache, it is often safer and cheaper to **switch prefixes and let v1 expire naturally by TTL** instead of backfilling everything. For non-reconstructible data, never equate cache migration with durable data migration.

### Deleting All Data of a Tenant

When an organization closes or requests data deletion, the tenant prefix helps locate operation scope, yet **is not enough to prove complete deletion**:

- Keys may exist in v1, v2, or other service prefixes.
- SCAN under concurrent writes is not an immutable snapshot.
- Replicas/backups and logs follow their own retention schedules.
- Secondary indexes may still hold orphaned members.
- The tenant may continue generating new keys if writers are not disabled first.

You need mechanisms to **disable/revoke the tenant**, inventory keyspaces, delete in batches, reconcile, and follow retention procedures. Never expose a public API that takes a pattern and runs bulk **DEL/UNLINK** without authorization checks and limits.

## 14. Performance and Observability by Namespace

Longer keys consume more bytes for names and increase storage/network overhead. Yet over-shortening increases collision risks and reduces operability. Measure key counts, key/value sizes, latency, and partition load to find the balance.

| Metric / Signal | Question |
| --- | --- |
| **Key count by service/version/tenant bucket** | Is a namespace growing abnormally or failing to clean up? |
| **Memory usage by key type/sample** | Are there millions of tiny keys or overly large values? |
| **TTL distribution** | Are keys that should expire returning TTL = -1? |
| **Expired/evicted keys** | Is data expiring normally or evicted early from memory pressure? |
| **Cache hit/miss by logical operation** | Did changing namespaces increase misses or hammer the primary store? |
| **WRONGTYPE rate** | Are two writers using the same key with different types? |
| **CROSSSLOT errors** | Are hash tags or multi-key transactions misdesigned? |
| **Hot keys/slot imbalance** | Is a large tenant concentrated on a single slot/shard? |
| **Scan duration / cursor progress** | Are key-scanning jobs degrading primary workloads? |
| **Migration fallback and error counts** | Is it safe to retire v1 yet? |
| **Authorization mismatch** | Are requests attempting to access unauthorized tenants? |

Avoid placing raw tenantId, orderId, or full key strings into high-cardinality **metric labels**. Categorize by service, environment, key type, version, or size bucket; for per-tenant diagnostics, use controlled logs/audits with sensitive data masked.

### A Key Ownership Policy Should Be Documented

| Attribute | Example for Order Status Cache |
| --- | --- |
| Owner | Orders service |
| Pattern | lp:prod:orders:v1:tenant:<t>:order:<id> |
| Value | Status string from a controlled set of values |
| Serializer | UTF-8 String |
| TTL | 15 minutes |
| Read | GET by order ID and authenticated tenant |
| Write | SET with TTL after primary source commits |
| Invalidate | DEL by exact key or event with operationId |
| Backup/restore | Reconstructible cache, not primary source |
| Migration | Bump version and let v1 expire or plan backfill |
| Security | Authorized services only, no PII in key |

This contract prevents newcomers from inventing an incompatible key version in a second consumer.

## 15. Testing the Key Factory and Tenant Access

Testing goes beyond verifying **SET/GET** succeeds. You must prove invariants of the **key strings**:

| Test | Expectation |
| --- | --- |
| Same canonical parameters, same version | Always produces the same key (deterministic) |
| Tenant A and tenant B with same order ID | Produces different keys |
| Two different services using the same ID | Produces different keys |
| prod and staging with same tenant/order | Produces different keys, though separate production deployments remain best |
| v1 and v2 with same ID | Produces different keys |
| IDs containing :, *, {, } | Do not alter prefix/hash-tag structure or SCAN glob |
| One ID with delimiter and another without | Does not produce identical keys via concatenation |
| Null/blank or overly long ID | Rejected |
| Changing tenant displayName | Key stays unchanged if tenantId stays unchanged |
| User of tenant A requests reading tenant B | Rejected at authorization boundary before Redis |
| Key currently holding String receives HSET | Handles WRONGTYPE and fixes schema without infinite retries |
| Redis Cluster multi-key | Co-operated keys share a slot without creating extreme hot slots |
| SCAN by prefix | Does not leak other tenants' keys; does not assume COUNT is a hard limit |
| v1/v2 migration | Proper fallback, proper TTL, does not resurrect expired sessions |

### 15.1. Pure Java Unit Tests

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RedisKeyFactoryTest {
    private final RedisKeyFactory keys =
        new RedisKeyFactory("lp", "test", "orders", 1);

    @Test
    void keysAreStableAndTenantScoped() {
        String a = keys.order("org-A", "order-42");
        String again = keys.order("org-A", "order-42");
        String b = keys.order("org-B", "order-42");

        assertEquals(a, again);
        assertNotEquals(a, b);
        assertTrue(a.startsWith(keys.orderPrefix("org-A")));
    }

    @Test
    void hostileSeparatorCharactersStayWithinOneSegment() {
        String value = keys.order("org:*:{one}", "a:b:*{two}");
        String prefix = keys.orderPrefix("org:*:{one}");

        assertTrue(value.startsWith(prefix));
        assertEquals(prefix.length(),
            value.lastIndexOf(':') + 1);
        assertFalse(value.contains("{one}"));
        assertFalse(value.contains("{two}"));
        assertFalse(value.contains("*"));
    }

    @Test
    void versionsDoNotOverlap() {
        RedisKeyFactory v2 =
            new RedisKeyFactory("lp", "test", "orders", 2);
        assertNotEquals(
            keys.order("org-A", "order-42"),
            v2.order("org-A", "order-42"));
    }

    @Test
    void invalidIdsAreRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> keys.order(" ", "order-42"));
        assertThrows(
            NullPointerException.class,
            () -> keys.order(null, "order-42"));
    }
}
~~~

These tests verify **key construction rules**, not tenant authorization or Redis Cluster configuration. Add integration tests against real Redis/Testcontainers for serializers, TTL, WRONGTYPE, SCAN, retries, concurrent updates, and (if using Cluster) hash slots/CROSSSLOT.

### 15.2. Tenant Integration Tests

A scenario:

1. Create two tenants **org-A** and **org-B**, same orderId **order-42**, but different statuses.
2. Write via **OrderStatusCache.put**, read back with the matching tenant, and verify no collision.
3. Delete tenant A's key; tenant B's key must remain.
4. Verify TTLs of both keys are not lost after update operations.
5. Call an authenticated API as a user of org-A passing org-B: must be blocked before constructing keys.
6. With Redis Cluster, verify the **status/metadata** keys of the same order share a slot if designed for multi-key ops, while different orders distribute appropriately.
7. Run a load test with a data-heavy tenant, measuring slot distribution, memory, and p95/p99 latency.

Never use a **production Redis instance** for test key creation/deletion. Isolate environments and bound test resources.

## 16. Case Exercises

**Question 1 — Tenant collision.** Two organizations both have orderId **42**, and the service stores **order:42**. Redesign the key name by organization and explain where permission checks are still needed.

**Question 2 — Organization rename.** The namespace uses **tenant:Acme Ltd**; the organization renames to **Acme Vietnam**. What happens on reads and how do you avoid it?

**Question 3 — Delimiter characters.** Tenant ID can contain **:** and resourceId can also contain **:**. Why does direct concatenation risk collisions? Propose a suitable encoding.

**Question 4 — Security.** A service uses the proper tenant prefix but takes tenantId directly from an HTTP query parameter without checking membership. Is this safe?

**Question 5 — Redis Cluster.** A team uses **{tenantId}** on every key of a very large customer. Even though data is tenant-separated, what problem can occur on the shard?

**Question 6 — CROSSSLOT.** A Lua script wants to read two keys of the same order that sit in different slots in Redis Cluster. What must change in key design, and what is the trade-off?

**Question 7 — Wrong type.** The old version used SET for status, while the new version uses HSET on the same key without bumping the version. What situations can arise?

**Question 8 — TTL.** A service calls SET again on a session key without passing TTL/KEEPTTL. TTL becomes **-1**. What is the consequence and how do you prevent it?

**Question 9 — SCAN.** A call to SCAN MATCH tenant-prefix:* COUNT 100 returns 0 keys while the cursor is not yet 0. Can you conclude the tenant has no remaining data?

**Question 10 — Index.** Redis holds order keys with a tenant prefix, yet the UI needs the top 50 newest orders of the organization. Can they be fetched efficiently in order using only prefix SCAN?

**Question 11 — Migration.** V1 stores String with a 15-minute TTL; v2 stores Hash. The team only updates the v2 reader without changing the key or backfilling. What errors can happen?

**Question 12 — Data deletion.** An admin requests deleting all organization data upon contract termination. Are SCAN and DEL by the current prefix enough to confirm every copy is gone?

### Suggested Answers

1. Use a namespace with a **stable tenantId** and encoded orderId, such as **app:env:service:v1:tenant:<t>:order:<id>**; check user membership and access rights in the application before Redis.
2. Reads under the new name fail to find old keys, potentially creating parallel state and leaving orphaned keys. Use immutable organization IDs, not displayNames.
3. Two input pairs can concatenate into the exact same key string. Encode **each component separately**, such as URL-safe Base64 of UTF-8, or another unambiguous encoding.
4. No. Prefixes do not enforce authorization. You must verify active tenant/membership on the server and use proper credentials/ACLs/network controls.
5. Every key sharing the tenant hash tag maps to a single hash slot, causing one shard overload/hotspot. Consider per-aggregate hash tags or avoid co-locating the entire tenant.
6. The keys need a shared hash tag scoped to the order including tenantId, such as **{tenant:<t>:order:<id>}**; in exchange, only keys of that aggregate share a slot, without solving cross-order transactions.
7. You may encounter **WRONGTYPE**, old data failing deserialization under the new schema, or mixed-version writers corrupting state. Version namespaces and plan migrations.
8. SET can drop the existing TTL, keeping sessions from expiring as intended. Use operations with TTL or KEEPTTL appropriately, monitor TTL=-1, and enforce a hard-expiry policy.
9. No. SCAN can return empty batches before finishing the cursor; track completion state and consider cluster/concurrency effects.
10. Do not rely on SCAN to return ordered lists frequently. Use a Sorted Set/application index with reconciliation, or query from an appropriate primary datastore.
11. Readers may hit WRONGTYPE or mapping errors; old data will not convert automatically. Use versioned keys, dual-read/backfill if needed, preserve TTLs, and clean up v1 only when safe.
12. No. Account for active writers, other namespaces/versions, orphaned indexes, replicas, logs, and backups along with retention/reconciliation policies.

## Remember

**A Redis key should tell you who owns it, which organization it belongs to, what resource type it is, and which data version it follows.** Use immutable tenantIds, encode each dynamic ID, centralize rules in a Java KeyFactory, and bound key length. Prefixes aid governance yet **do not replace authorization**; Redis Cluster hash tags control slot co-location rather than security boundaries. Tie namespaces to Redis types, TTLs, indexes, migration plans, and deletion workflows; use SCAN according to its real semantics and avoid pushing all keys of a large tenant into one hot slot. Only when key naming, access control, and data lifecycle are designed together can Redis serve multi-tenant systems without collisions, data leaks, or scaling bottlenecks.
