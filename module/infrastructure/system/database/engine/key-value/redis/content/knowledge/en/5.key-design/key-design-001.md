# Key Naming Conventions and Namespace Partitioning in Redis

## 1. Why Does Key Naming Design Matter?

Redis stores data as **key–value** pairs. A key can point to a String, Hash, List, Set, Sorted Set, Stream, or other data types; for each key, Redis stores **only one value of one type at a time**. As an application grows, millions of keys can coexist. If names are chosen arbitrarily, two features can easily overwrite each other's data, troubleshooting becomes difficult, and cleanup operations can affect keys outside the intended scope.

For example, an e-commerce application has product caches, shopping carts, login sessions, and login rate limits. Keys like `123`, `user42`, or `data` do not show who owns them or what purpose the data serves. A structured naming convention makes clear:

- **Ownership scope:** environment, service, tenant (if any), and feature.
- **Entity:** the product, user, order, or session being referenced.
- **Purpose:** product details, cart items, counter, synchronization lock, or event stream.
- **Lifecycle:** whether the data is persisted long-term, has an expiration (TTL), or requires migration when its structure changes.

The goal of this lesson is to design consistent key names, separate namespaces by business scope, avoid collisions, and understand how naming affects Redis operations, including Redis Cluster and Java applications.

## 2. Namespaces in Redis Are a Logical Convention

Redis has a **flat keyspace** within each database. The colon (`:`) does not create directories, tables, or physical namespaces; it is simply a character in the key name. For example:

```text
prod:shop:catalog:product:p104:detail
prod:shop:catalog:product:p105:detail
prod:shop:cart:t_t7:u42:items
prod:shop:auth:session:s_a83f
```

Every line above is still an independent key. Thanks to the prefix convention, a reader can recognize that the `prod:shop:catalog:*` group is catalog data for the `shop` service in the `prod` environment. Redis does not inherently understand `catalog`, does not automatically enforce access control, and does not automatically apply a TTL to all keys sharing a prefix.

**Distinguishing three easily confused mechanisms:**

| Mechanism | Meaning | Limits to Remember |
| --- | --- | --- |
| Prefix in key name | Logical grouping; supports conventions, searching, and policy enforcement on the application side | Does not automatically create memory isolation or access control |
| Redis logical database (`SELECT 0`, `SELECT 1`, …) | Separate keyspaces within a standalone Redis instance if configuration allows | Not a security boundary or independent resource pool; Redis Cluster only supports database 0 |
| Separate instance/cluster | Separates resources, configuration, operability, and enables infrastructure-level access control | Higher operational cost; suitable when strong isolation is required |

For critical production data, namespaces should be accompanied by access control at the application/Redis ACL layer and appropriate infrastructure isolation. Simply adding the `prod:` prefix does not protect production data from a client with write permissions across all of Redis.

## 3. Building a Common Key Naming Grammar

A reference pattern:

```text
<environment>:<service>:<domain>:<resource>:<id>[:<purpose>][:vN]
```

Parts in angle brackets are **placeholders**, not literal characters to type into key names. Not every feature needs every part: a shopping cart might include a tenant and user ID; a rate-limit counter might include an action type and actor identifier; a Stream might only need a stream name. What matters is that every key group has **an agreed-upon pattern** and uses it consistently.

| Component | Question Answered | Examples |
| --- | --- | --- |
| `environment` | Which environment does the key belong to? | `dev`, `staging`, `prod` |
| `service` | Which service owns and is responsible for it? | `shop`, `payment` |
| `domain` | Which domain/feature does the key serve? | `catalog`, `cart`, `auth` |
| `resource` | Which entity type does the key describe? | `product`, `session`, `order` |
| `id` | Which specific record? | `p104`, `o983`, `s_a83f` |
| `purpose` | Which data variant of the entity? | `detail`, `items`, `meta`, `count` |
| `vN` (optional) | Which data format version? | `v1`, `v2` |

### Character and Length Conventions

1. Use **lowercase ASCII** for fixed segments such as `prod`, `shop`, `cart`, `items`. Pick one consistent style for multi-word names, such as `rate-limit`, and apply it uniformly.
2. Use `:` as the delimiter between segments. For dynamic IDs, disallow direct `:` input or encode it using a reversible rule to avoid breaking key parsing.
3. Keep names **expressive enough without being needlessly long**. Key names consume memory in every entry; adding 20 bytes to one million keys equals at least 20 MB for the extra key string data alone, excluding Redis and allocator overhead.
4. Define ID normalization rules from the start. Redis distinguishes `User42` from `user42`. Do not arbitrarily change casing on identifiers that the source system treats as case-sensitive.
5. Avoid placing emails, phone numbers, auth tokens, passwords, or raw user data in key names. Key names may appear in logs, admin tools, backups, and scan outputs. Use non-sensitive internal IDs or appropriately processed identifiers; for low-entropy data such as IP addresses, plain SHA-256 hashing does not by itself guarantee anonymization.
6. For user-supplied IDs, validate or encode the segment before assembling the key. Characters `*`, `?`, `[`, `]` have special meaning in scan patterns; `{` and `}` also relate to Redis Cluster hash tags.

Redis allows binary-safe keys, but structured, human-readable names are generally better for business applications. Do not encode long payloads or JSON contents into key names.

## 4. Partitioning Namespaces by Responsibility

Suppose the `shop` system has the following data groups:

| Key Group and Pattern | Typical Redis Type | Meaning and Lifecycle |
| --- | --- | --- |
| `prod:shop:catalog:product:p104:detail` | String storing JSON/text | Product info cache; can have a TTL of a few minutes |
| `prod:shop:cart:t_t7:u42:items` | Hash | Cart items for user `u42` in tenant `t7` |
| `prod:shop:auth:session:s_a83f` | String or Hash | Session state by random ID, without secret tokens in the key name |
| `prod:shop:rate-limit:login:actor:a91c` | String (counter) | Login attempt count within a time window |
| `prod:shop:ranking:weekly:2026w48` | Sorted Set | Weekly leaderboard |
| `prod:shop:events:order-created` | Stream | Order event stream; needs a retention/trim policy |
| `prod:shop:lock:order:o983:confirm` | String | Synchronization lock key with TTL and proper ownership/release workflow |

The TTLs in the table are **suggestions by data category**, not defaults that Redis infers from the key name. Whether data persists indefinitely or expires must be decided based on business requirements, correctness, and the authoritative data source.

### Service Level and Domain Level

Assign **one primary owning service** to each prefix. For example, `prod:shop:*` belongs to the Shop service; `prod:payment:*` belongs to Payment. If two services share a Redis instance, neither should arbitrarily write into the other's namespace. Sharing keys requires an explicit data contract and appropriate access permissions.

Within a service, group by **business concept** (`catalog`, `cart`, `auth`) or a standardized caching convention. Avoid creating ad-hoc names like `temp1`, `user-data`, or `mycache` just to get the application working in the short term. When changing the Redis type of a value, it is not strictly necessary to rename `:hash` to `:string`; the name should express function, while the storage type is part of the data contract.

### Tenant Level in Multi-Tenant Systems

If multiple tenants share Redis, insert the tenant ID into every key group containing tenant-specific data:

```text
prod:shop:cart:t_t7:u42:items
prod:shop:cart:t_t9:u42:items
prod:shop:catalog:t_t7:product:p104:detail
prod:shop:catalog:t_t9:product:p104:detail
```

Two tenants can both use user ID `u42` or product `p104`, yet the keys remain distinct. The tenant ID must come from a verified authentication/authorization context, rather than trusting a parameter passed from the client. Tenant prefixes help prevent data mix-ups; they **do not replace** application-layer authorization checks or Redis isolation when security requirements are high.

Some data genuinely shared system-wide, such as public configuration catalogs, can have a dedicated namespace like `prod:shop:shared:...`, provided the shared scope is clearly defined.

## 5. Avoiding Collisions and Naming Multiple Values of the Same Entity

A single Redis key cannot simultaneously serve as a Hash holding order details and a String holding the order total. An unclear example:

```text
prod:shop:order:o983
```

If Team A uses this key with `HSET` and Team B calls `SET` on the same name, it replaces the value, breaking Team A's assumptions about type and content. Subsequent read commands may receive `WRONGTYPE` errors or corrupted data.

Separate roles instead:

```text
prod:shop:order:o983:detail
prod:shop:order:o983:total
prod:shop:order:o983:status
```

If all fields are always read/written as a single unit, one Hash `...:detail` with multiple fields may be more suitable than many small keys. Do not split keys solely because an entity has many attributes: key count, atomic read/write capability, data size, and TTL policy must all be weighed together.

### Naming by Entity or by Query?

Naming `...:product:p104:detail` allows direct access when the product ID is known. Redis has no mechanism for arbitrary querying across individual segments of a key name. When you need to find all products in a category on the main request path, consider maintaining a Set/Sorted Set or an appropriate index structure instead of repeatedly scanning the entire `...:product:*` prefix.

For caches keyed by multiple parameters, use only canonicalized components. For example, `prod:shop:catalog:search:q_6d3e:v2` can represent a cache for a set of query parameters that are canonicalized and digested; document how the digest is generated and avoid treating a digest as an anonymization mechanism by default.

## 6. Namespaces, TTLs, and Lifecycle Policies

Redis assigns TTLs **per key**; there is no command to assign a TTL in bulk to an entire prefix like a directory. The same namespace can contain keys with different lifetimes; the application must set the TTL upon creation/update according to the data's policy.

| Data | Policy Example | What Needs Control |
| --- | --- | --- |
| Product cache | Expires after a few minutes; e.g., `EX 300` | Source database is the source of truth; invalidation must be handled |
| Session | Expires according to session duration; e.g., 30 minutes | Session renewal and revocation must follow authentication design |
| Rate limit | Window-based TTL, e.g., 60 seconds | Atomicity when incrementing the counter and initializing expiration |
| Synchronization lock | Short TTL based on actual operation duration | Requires an ownership token and safe release; TTL is only part of the mechanism |
| Event stream | Limit length/retention via trim policies | Key-level TTL differs from deleting old entries |
| Index or long-lived data | May have no TTL | Must have a business-driven update/deletion strategy |

Example operations in Redis CLI:

```redis
SET prod:shop:catalog:product:p104:detail '{"id":"p104","name":"Áo thun"}' EX 300
TYPE prod:shop:catalog:product:p104:detail
TTL prod:shop:catalog:product:p104:detail
```

`TTL` returns the remaining seconds; `-1` means the key exists with no expiration, and `-2` means the key does not exist. A regular `SET` command can clear an existing TTL if it overwrites the key without specifying the appropriate TTL-preservation option, so update logic must be verified case by case.

**Do not embed expiration timestamps directly into key names** without a business reason. For example, `cache:product:p104:expires_at_...` makes looking up the key difficult and does not replace TTL. Conversely, `ranking:weekly:2026w48` makes sense because the week is part of the leaderboard's identity.

## 7. Redis Cluster: Hash Tags and Intentional Slot Selection

Redis Cluster distributes keys by **hash slot**, not by colon-delimited prefixes. Two keys sharing the prefix `prod:shop:cart:` can still reside in different slots. Certain multi-key commands or transactions require the involved keys to be in the same hash slot; otherwise, a `CROSSSLOT` error may occur.

Redis Cluster supports **hash tags**: when a key contains a valid pair of curly braces with non-empty content, the substring inside `{...}` is used to compute the slot. For example, these two keys:

```text
prod:shop:cart:t_t7:{t7|u42}:items
prod:shop:cart:t_t7:{t7|u42}:meta
```

both share the hash tag `t7|u42`, and therefore map to the same slot. Even though `items` and `meta` are separate Hashes, same-slot multi-key operations such as:

```redis
EXISTS prod:shop:cart:t_t7:{t7|u42}:items prod:shop:cart:t_t7:{t7|u42}:meta
```

can execute in accordance with Cluster's same-slot requirement. For String data, two keys sharing a hash tag can also be used in commands like `MGET`. A hash tag **does not merge keys into one object, does not automatically make a sequence of separate operations atomic**, and does not replace transaction/script design when atomicity is required.

**Principles for choosing hash tags:**

- Group only keys that genuinely require multi-key operations on the same slot, such as keys belonging to a specific shopping cart.
- Include enough identifiers to avoid grouping too many entities: `{t7|u42}` is better than `{t7}` if each cart is independent. Using `{t7}` alone pushes every key for tenant `t7` into a single slot, risking uneven distribution and hot spots.
- Never put `{prod}` or `{shop}` on all application keys; doing so effectively disables Cluster horizontal distribution.
- Sanitize curly braces in dynamic IDs. A key with multiple brace pairs or empty braces can lead to unexpected tag selection.
- Do not optimize slot placement just because keys share a prefix. Many commands operate on a single key; letting Cluster distribute them by default is appropriate.

Hash tags are a tool for optimizing **data placement and validity of multi-key operations**; prefix policies for organizing namespaces still need to be designed separately.

## 8. Applying Conventions in a Java Application

Do not assemble keys via scattered string concatenation across controllers, services, and jobs. A shared key-builder class catches malformed IDs early and guarantees that the same entity always gets the same naming.

The example below uses standard Java. Input IDs must be lowercase alphanumeric, underscore, or hyphen tokens from 1 to 64 characters long; if source IDs have another format, normalize/encode them using a consistent rule before calling:

```java
import java.util.regex.Pattern;

public final class RedisKeys {
    private static final Pattern SEGMENT =
            Pattern.compile("[a-z0-9_-]{1,64}");

    private final String prefix;

    public RedisKeys(String environment, String service) {
        this.prefix = segment(environment) + ":" + segment(service);
    }

    public String cartItems(String tenantId, String userId) {
        return cartKey(tenantId, userId, "items");
    }

    public String cartMeta(String tenantId, String userId) {
        return cartKey(tenantId, userId, "meta");
    }

    public String productDetail(String productId) {
        return prefix + ":catalog:product:" + segment(productId) + ":detail";
    }

    private String cartKey(String tenantId, String userId, String purpose) {
        String tenant = segment(tenantId);
        String user = segment(userId);
        String hashTag = tenant + "|" + user;
        return prefix + ":cart:t_" + tenant + ":{" + hashTag + "}:" + purpose;
    }

    private static String segment(String value) {
        if (value == null || !SEGMENT.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid Redis key segment");
        }
        return value;
    }
}
```

Usage:

```java
RedisKeys keys = new RedisKeys("prod", "shop");
String itemsKey = keys.cartItems("t7", "u42");
String metaKey  = keys.cartMeta("t7", "u42");

// prod:shop:cart:t_t7:{t7|u42}:items
// prod:shop:cart:t_t7:{t7|u42}:meta
```

Both cart keys share the same hash tag and the same convention. The `|` character used to separate the two IDs inside the hash tag cannot appear in `tenantId` or `userId` due to the input validation rule, preventing ambiguity between ID pairs. In a real system, obtain `environment` and `service` from deployment configuration, select the authenticated tenant ID, and add key-builder methods for each domain.

**Key contracts should be documented alongside the code:** naming pattern, owner, Redis type, ID sources, TTL, read/write behavior, access policy, and deletion/migration strategy. Whether using Lettuce, Jedis, or Spring Data Redis, the key-builder class can still be shared because it does not depend on a specific client.

## 9. Observing, Searching, and Cleaning Up by Namespace

Consistent prefixes help operators locate related keys, but **scan commands should not be used for routine business queries**. To inspect cart keys, you can run:

```bash
redis-cli --scan --pattern 'prod:shop:cart:*'
```

Depending on client version and configuration, connection, authentication, and TLS flags will need to be added accordingly. Scanning via `redis-cli` uses cursor-based `SCAN` rather than a `KEYS` command that synchronously scans the entire keyspace. When working directly with `SCAN`:

- Iterate until the cursor returns to `0`. The `COUNT` parameter is only a **work hint**, with no guarantee of returning that exact number of keys per iteration.
- A key may appear multiple times; keys added or removed during the scan mean the output is not a consistent snapshot. Processing logic must tolerate duplicates.
- `MATCH` only filters key names; it does not partition data by prefix. In Redis Cluster, a `SCAN` command on one node only traverses data on that node; each primary must be scanned when inspecting the entire cluster.
- Avoid `KEYS prod:shop:*` on systems with large key counts because the command can block execution and degrade latency.

To inspect a known key, the following commands are generally safer and easier to interpret:

```redis
TYPE prod:shop:catalog:product:p104:detail
TTL prod:shop:catalog:product:p104:detail
MEMORY USAGE prod:shop:catalog:product:p104:detail
```

Key names also support pattern configuration for Redis ACLs—for example, `prod:shop:*` can be used in key-pattern rules if properly designed. However, access permissions also depend on granted commands/categories and system configuration; ACLs must be tested. Never treat naming conventions as a standalone security mechanism.

When deleting caches by prefix, you need scope verification, rate limiting, and Cluster-safe handling. Do not combine `KEYS` with bulk deletion directly in production. If cleanup is required per product or tenant, a dedicated index or invalidation plan may be needed rather than relying entirely on key-name scanning.

## 10. Renaming, Schema Changes, and Versioning

Changing namespaces in a running application is a **data contract change**: older code, background jobs, and un-upgraded deployments may still read/write keys under the old pattern. It is best to plan ahead:

1. Identify the current naming pattern, data to retain, TTLs, and all read/write sites.
2. Define a unique new naming rule. When value formats change incompatibly, use an explicit suffix such as `:v2` if both versions must coexist.
3. Roll out compatibility in a controlled manner: read the new key first and fall back to the old key if needed; write/update or rebuild the cache under a consistent policy.
4. Monitor old-key hit rates, wrong-type errors, and key sizes for both versions; retire old-key support only after all relevant clients have migrated.
5. Clean up legacy data via TTL or a safe migration workflow. For non-reconstructible business state, establish a clear data migration plan before dropping old keys.

Example:

```text
prod:shop:catalog:product:p104:detail:v1
prod:shop:catalog:product:p104:detail:v2
```

There is no need to add `v1` to every key from day one. Only version where contracts need to be distinguished; standardize the placement of the version segment so inspection and migration tools can predict it.

## 11. Common Mistakes

| Error-Prone Practice | Why It Is Problematic | How to Fix |
| --- | --- | --- |
| Multiple services using `user:1` | Name collisions; unclear ownership | Add service/domain prefixes and purpose |
| Using `cart:42` in some places and `Cart:42` in others | Redis treats them as two distinct keys; data splits unintentionally | Standardize and centralize key construction |
| Embedding email/token directly in key names | May expose sensitive data in logs, monitors, or key queries | Use safe IDs; control access and logging |
| Letting clients supply arbitrary tenant IDs | Risk of cross-tenant data reads/writes | Derive tenant from authenticated/authorized context |
| Putting `{shop}` on every key in Cluster | Concentrates keys into one slot, creating hot spots | Apply hash tags only to key groups that truly require the same slot |
| Using `KEYS` to find keys by prefix inside requests | Scanning large keyspaces can spike latency | Access directly by ID or maintain an index; use `SCAN` for operations |
| Assuming `cache:*` expires automatically | Namespaces do not carry TTL policies | Set and verify TTLs on individual keys |
| Switching `:v1` to `:v2` in a single deploy | Older clients may lose data or read the wrong schema | Include a compatibility and migration phase |

## 12. Design Exercise

**Scenario:** The `shop` service runs in `prod`. Tenant `t7` has user `u42`. The system needs two keys for the shopping cart (items and metadata), a cache for product `p104` with schema version `v2`, and a rate-limit counter keyed by a safely identified actor. The two cart keys must be able to participate in multi-key commands on Redis Cluster.

**Proposed names:**

```text
prod:shop:cart:t_t7:{t7|u42}:items
prod:shop:cart:t_t7:{t7|u42}:meta
prod:shop:catalog:product:p104:detail:v2
prod:shop:rate-limit:login:actor:a91c
```

**Explanation:** The two keys `items` and `meta` share the hash tag `t7|u42`, while the tenant also appears in the namespace to prevent collisions with other tenants. The product cache has the `v2` suffix because the schema must be distinguished. The rate-limit counter resides in its own domain; the ID `a91c` here is merely an illustrative example of an appropriately processed identifier. Both cache and counter require policy-driven TTLs; the cart requires a clear expiration policy and authoritative data source. If the cart is the sole data source, you cannot simply assume Redis protects it from eviction or data loss.

Self-check your design with these questions: Does each key have an owner? Could keys collide across two tenants? Do multi-key operations requiring the same slot have proper hash tags? Are data types and TTLs documented in the contract? Do any segments leak secrets or require full-namespace scans for queries?

## 13. Team Governance Rules

To ensure conventions do not remain merely on paper, every new key group should be reviewed using a short declaration template:

```yaml
name: cart-items
owner: shop
key_pattern: "prod:shop:cart:t_<tenant>:{<tenant>|<user>}:items"
redis_type: hash
id_sources: "authenticated, normalized tenant and user"
ttl_policy: "per product-defined cart lifecycle"
cluster_hash_tag: "<tenant>|<user>"
```

This is an example of **contract documentation**, not a self-enforcing Redis configuration. In code, use a shared key factory, review new keys like API reviews, and verify TTL/Cluster behavior during deployment. That way, key names stay readable in operations while remaining stable enough for multiple components to evolve and upgrade independently.
