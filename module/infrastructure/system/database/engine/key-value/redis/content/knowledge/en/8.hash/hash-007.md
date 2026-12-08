# Choosing Between a Hash, Multiple String Keys, or a JSON Document in Redis

## 1. The Problem: Same Entity, Multiple Ways to Store It

Redis supports multiple data structures, and choosing among them should not rest solely on the initial Java data type. The exact same user profile can be stored using **one Hash**, **multiple String keys**, **one String holding JSON**, or **a RedisJSON document** if the server provides that capability. Each option affects per-field reads, updates, TTL management, concurrency handling, memory footprint, and network round trips.

Suppose the profile has this logical payload:

~~~json
{
  "userId": "u42",
  "displayName": "Lan",
  "countryCode": "VN",
  "loyaltyPoints": 120,
  "preferences": {
    "theme": "dark",
    "language": "vi"
  }
}
~~~

The application has three usage patterns: every request displays name and country; on purchase, loyalty points are incremented; when opening settings, the entire `preferences` block is read or updated. A good storage structure optimizes for the **frequency and nature of these operations**, not merely for serializing an object into bytes.

After this lesson in the **Hash** chapter, you will be able to:

1. Describe the differences between a Redis Hash, multiple String keys, JSON inside a String, and RedisJSON.
2. Select a structure based on read/write patterns, TTL, atomicity, data size, and deployment capabilities.
3. Use `HSET`, `HGET`, `HMGET`, `HINCRBY`, `GET`, `MGET`, and JSON commands where appropriate.
4. Explain common failures: `WRONGTYPE`, lost TTL, overwrite races, `CROSSSLOT`, and big keys.
5. Build a consistent measurement process, schema migration plan, and Java client usage.

## 2. Four Options to Distinguish

| Option | Storage form | Key strengths | Main costs / limits |
|---|---|---|---|
| **One Redis Hash** | One key; multiple field → value pairs | Individual field read/update; fewer commands; `HINCRBY` | Primarily flat field–value structure; TTL usually key-wide; oversized Hashes carry costs |
| **Multiple String keys** | One key per attribute | Independent TTL, access policy, or lifecycle per attribute | More keys and metadata; must coordinate multiple keys for consistency |
| **One String containing JSON** | One key; value is encoded JSON text | Simple, portable across services; read whole object with `GET` | Updating one field usually requires read–parse–rewrite of full JSON |
| **RedisJSON** | One key with JSON document data type provided by module/capability | JSONPath access, subtree updates; nested modeling | Requires RedisJSON availability; distinct memory, CPU, and operational cost |

**Crucial distinction:** `SET profile '{"name":"Lan"}'` only stores a **Redis String containing JSON text**. It does not create a RedisJSON document, does not allow `JSON.GET` on that String key, and does not automatically provide field search indexes.

RedisJSON provides commands like `JSON.SET`, `JSON.GET`, and `JSON.NUMINCRBY` when supported by the Redis environment. Before choosing it, verify server version, deployment tier, command permissions, and client compatibility. Core Redis OSS commands alone do not include RedisJSON by default.

## 3. Option A — One Hash per Entity

### 3.1. Structure and Operations Example

A Hash with top-level fields:

~~~text
Key: app:profile:{u42}:hash
Type: hash
Fields:
  display_name     -> "Lan"
  country_code     -> "VN"
  loyalty_points   -> "120"
  preferences_json -> "{\"theme\":\"dark\",\"language\":\"vi\"}"
~~~

In this example, `preferences_json` is **JSON text inside a Hash field**, not a nested object understood natively by Redis. Hash fields store byte data; the application is responsible for interpreting formats.

Practice on a learning Redis instance:

~~~redis
HSET app:lab:profile:{u42}:hash display_name "Lan" country_code "VN" loyalty_points 120 preferences_json "{\"theme\":\"dark\",\"language\":\"vi\"}"
HGET app:lab:profile:{u42}:hash display_name
HMGET app:lab:profile:{u42}:hash display_name country_code
HINCRBY app:lab:profile:{u42}:hash loyalty_points 10
HGET app:lab:profile:{u42}:hash loyalty_points
HLEN app:lab:profile:{u42}:hash
~~~

Key outcomes: `HGET` returns one field value, `HMGET` returns field values in requested order, `HINCRBY` increments `loyalty_points` to `130`, and `HLEN` returns the field count.

`HSET` can set **multiple field/value pairs in a single call** and is executed by Redis as one atomic command. If the application updates `display_name` and `country_code` in the same `HSET`, other clients cannot observe an intermediate state between those two updates within that command.

### 3.2. Advantage When Mostly Reading and Editing a Subset of Fields

Suppose an API is called 10,000 times/minute to display name and country. With a Hash, a single `HMGET` suffices:

~~~redis
HMGET app:lab:profile:{u42}:hash display_name country_code
~~~

There is no need to transfer `preferences_json` or other fields just to show two short strings. Integer increments can run atomically via `HINCRBY`; modifying a single field with `HSET` avoids rewriting the entire JSON object.

This is typically advantageous for profiles, per-entity feature flags, attribute counters, flat cache records, or state with independently read fields.

### 3.3. A Hash Is Not an "Automatic Java Object"

Fields and values in a Hash are fundamentally byte strings. Redis does not enforce that `country_code` is always two characters or `loyalty_points` is always positive. `HINCRBY` errors if the current value is not a valid integer. The application still owns schema, validation, units, codec rules, and versioning.

Read operations:

~~~redis
HEXISTS app:lab:profile:{u42}:hash display_name
HGET app:lab:profile:{u42}:hash missing_field
HGETALL app:lab:profile:{u42}:hash
HSTRLEN app:lab:profile:{u42}:hash display_name
~~~

`HGET` returns nil/null when a field does not exist; a field containing an empty string still **exists**. `HEXISTS` distinguishes the two cases. `HSTRLEN` measures bytes of the field value, not Unicode character count.

**Avoid `HGETALL` on huge Hashes** just to read one or two fields. `HGETALL` cost scales with field count and response size. When iterating a large Hash is necessary, consider cursor-based `HSCAN`, handle duplicates, and keep in mind that scanning does not yield a consistent snapshot.

## 4. Option B — Multiple String Keys per Attribute

### 4.1. Splitting Key Examples

~~~text
app:profile:{u42}:display_name  -> "Lan"
app:profile:{u42}:country_code  -> "VN"
app:profile:{u42}:points        -> "120"
app:profile:{u42}:prefs         -> JSON or bytes per convention
~~~

Common commands:

~~~redis
SET app:lab:profile:{u42}:display_name "Lan" EX 3600
SET app:lab:profile:{u42}:country_code "VN" EX 3600
SET app:lab:profile:{u42}:points 120 EX 3600
MGET app:lab:profile:{u42}:display_name app:lab:profile:{u42}:country_code
INCRBY app:lab:profile:{u42}:points 10
TTL app:lab:profile:{u42}:display_name
TTL app:lab:profile:{u42}:points
~~~

Each attribute is an independent Redis key. This model fits when some attributes have **separate TTLs**, distinct access rules, very different write rates, or require commands of different data types. For instance, a short-lived token has a brief TTL while user settings stay cached longer.

Another advantage: if `points` is a String counter, the application can call `INCRBY` without touching other fields. However, if attributes are always read together and share the same lifecycle, multiple keys may simply add key count, memory metadata overhead, and management complexity.

### 4.2. MGET/MSET and Atomicity Boundaries

`MGET` reads multiple String keys in one round trip, and `MSET` writes multiple String keys in one command. In standalone Redis, such multi-key commands are executed atomically on the server within the scope of that single command.

Important caveats:

- `MGET` is only suitable for String-typed keys; keys existing with other types can return nil at their positions, so track schemas carefully.
- `MSET` overwrites target key values and can **clear TTLs attached to overwritten keys**. Do not run `MSET` assuming old TTLs are preserved.
- Multiple separate `SET` commands, even when sent via a pipeline, **do not become one atomic operation** merely because the client sent them in one batch.
- `MGET`/`MSET` do not automatically maintain consistency with an external database.

In **Redis Cluster**, standard multi-key commands such as `MGET`/`MSET` require all involved keys to belong to the same hash slot. If operations span multiple attributes of the same user, embedding `{u42}` in the key names places them in the same slot. Never use one shared tag like `{profiles}` for all users, which would concentrate all load onto a single slot.

### 4.3. Design Costs to Weigh

Every Redis key carries metadata, expiration info (if set), and allocator overhead. If every user has 20 attributes, turning one Hash into 20 String keys adds many extra keyspace entries at scale. Deleting an entire profile, renewing TTLs in lockstep, or counting profiles also gets harder.

That said, **multiple String keys are not always slower than a Hash**. If one particular attribute has extremely high read traffic and a distinct caching policy, a separate key can fit well. Decisions should rest on key count, size distribution, real operations, and measurements.

## 5. Option C — One Redis String Containing a JSON Document

### 5.1. Storing the Object as a Blob Example

~~~redis
SET app:lab:profile:{u42}:json "{\"userId\":\"u42\",\"displayName\":\"Lan\",\"countryCode\":\"VN\",\"loyaltyPoints\":120,\"preferences\":{\"theme\":\"dark\",\"language\":\"vi\"}}" EX 3600
GET app:lab:profile:{u42}:json
TYPE app:lab:profile:{u42}:json
STRLEN app:lab:profile:{u42}:json
~~~

`TYPE` returns `string`, even when the content looks like valid JSON. Core Redis does not validate JSON schemas, understand `preferences.theme`, or support `HGET` on that key.

This approach excels when the application usually reads/writes **the entire document**; there is one key and one TTL, cache-aside logic is simple, and UTF-8 JSON is portable across languages. JSON in a String works well for caching HTTP API responses, small configurations, or snapshots.

### 5.2. Updating One Field: The Read–Modify–Write Problem

Suppose two requests read the document at revision 5. Request A changes `displayName`, while Request B increments `loyaltyPoints`. Both parse the JSON, mutate the object, and call `SET`:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: GET JSON (revision 5)
    R-->>A: profile rev 5
    B->>R: GET JSON (revision 5)
    R-->>B: profile rev 5
    A->>R: SET JSON (change displayName)
    R-->>A: OK
    B->>R: SET JSON (change loyaltyPoints)
    R-->>B: OK
    Note over R: A's displayName change may be lost
~~~

This is a lost update. `SET` is atomic **when writing the entire value**, but the sequence `GET → parse → mutate → SET` is not atomic.

Options for handling this:

- If the data is a reconstructible cache, update the source of truth and **delete the cache** so the next read rebuilds it.
- If conditional read–modify–write is required, use `WATCH` + `MULTI`/`EXEC` or an appropriate compare-and-set mechanism to detect concurrent changes and retry.
- If single-field updates happen frequently and clean atomicity is needed, consider moving to a Hash with `HSET`/`HINCRBY` or RedisJSON where available.
- If objects are large, avoid downloading, parsing, and re-uploading the entire value just to alter one attribute.

When using `SET` to write updated JSON, watch **TTL**: plain `SET` replaces the value and drops existing expiration; use `EX`/`PX` to set a new TTL or `KEEPTTL` when supported and you want to preserve the prior expiration time.

## 6. Option D — RedisJSON Documents

### 6.1. JSON as a Native Data Type Provided by RedisJSON

**RedisJSON** provides commands to store, read, and modify documents by JSONPath. Example in an environment **with RedisJSON enabled**:

~~~redis
JSON.SET app:lab:profile:{u42}:doc $ '{"userId":"u42","displayName":"Lan","countryCode":"VN","loyaltyPoints":120,"preferences":{"theme":"dark","language":"vi"}}'
JSON.GET app:lab:profile:{u42}:doc $
JSON.GET app:lab:profile:{u42}:doc $.preferences.theme
JSON.SET app:lab:profile:{u42}:doc $.preferences.theme '"light"'
JSON.NUMINCRBY app:lab:profile:{u42}:doc $.loyaltyPoints 10
~~~

`$` in the example is the root path in RedisJSON's JSONPath syntax; `$.preferences.theme` targets a nested field. When assigning a JSON string, the value must be formatted as a **valid JSON string** (e.g., `'"light"'` with inner double quotes in the payload).

RedisJSON allows subtree operations without forcing the client to `GET` and `SET` the entire document like JSON-in-String. However, these commands still consume CPU and memory; modifying large arrays or running complex JSONPath queries can be costly. `JSON.GET` response formatting can also depend on path syntax and version.

RedisJSON **does not automatically include search indexing**. To query documents by multiple conditions, you typically must configure Redis Search / Query Engine and appropriate indexes if your platform supports them; storing JSON alone does not create indexes.

### 6.2. When Is RedisJSON Worth Considering?

RedisJSON fits when:

- Data has **nested structures**, arrays, or objects where the application frequently edits a single branch.
- Multiple services need to access specific paths inside the document.
- Your ecosystem and Redis deployment support JSON features, client APIs, backup/restore, and observability properly.
- Memory overhead, latency, and complexity have been measured against real data.

RedisJSON may **not** be a good fit if payloads are very simple (a few flat field/value pairs), the entire document is always read at once, or your target Redis deployment only supports core commands. In those cases, a Hash or JSON String can be simpler to operate.

**Do not assume RedisJSON has the same resource limits or memory layout as a Redis String.** Documents may be stored in internal tree structures, with performance varying by structure and version. Benchmark `JSON.GET`/`JSON.SET` on your target environment before choosing it for production.

## 7. Comparison by Real-World Access Patterns

| Need | Hash | Multiple Strings | JSON String | RedisJSON |
|---|---|---|---|---|
| Read 1–3 fields of one entity | Very convenient with `HGET`, `HMGET` | Convenient with `GET`, `MGET` but more keys | Usually must `GET` all and parse | `JSON.GET` by path |
| Read entire small record | `HGETALL` if few fields | `MGET` if same slot in Cluster | Single `GET`, parse JSON | `JSON.GET` whole document |
| Increment an integer field | `HINCRBY` | `INCRBY` on separate key | Read–modify–write; needs concurrency control | `JSON.NUMINCRBY` if JSON type/path fits |
| Edit a simple attribute | `HSET` | `SET` | Usually requires rewriting whole JSON | `JSON.SET` by path |
| Nested data, arrays | Serialize nested part inside a field | Split keys or serialize | Natural for JSON but must parse whole object | Native JSON path support |
| TTL for the whole profile | `EXPIRE` on Hash key | Set and sync TTL per key | `SET EX`/`EXPIRE` on one key | `EXPIRE` on JSON key |
| Per-attribute TTL | Depends on hash-field TTL support in Redis version; verify | Each key has its own TTL | No per-field TTL inside a JSON string | Key TTL; subpath TTL not supported by default |
| Memory with many small fields | Can be compact via packed internal encoding | Many keys increase metadata | Repeats field names in JSON text | Depends on document structure; measure |
| Runs on core-command-only Redis | Yes | Yes | Yes | Requires RedisJSON support |
| Primary concerns | Big Hash, shared TTL, flat schema | Key count/TTL/multi-key ops | Whole-document rewrite, lost updates | Module dependency, CPU/RAM, JSONPath cost |

This table is a **decision guide**, not an absolute performance ranking. For instance, Hashes can be very memory-efficient for small fields, yet a Hash with millions of fields becomes a big key, making `HGETALL`, deletion, or full scans expensive.

## 8. TTL: Differences That Can Drive the Design

TTL answers the question: "**what expires together?**"

### 8.1. Key-Level TTL

Standard Redis applies TTL at the **key** level:

~~~redis
HSET app:lab:session:{s42}:hash user_id u42 last_seen 1700000000
EXPIRE app:lab:session:{s42}:hash 1800
TTL app:lab:session:{s42}:hash
~~~

When the Hash key expires, all fields of that Hash vanish. `HSET` on an existing Hash **generally preserves the key's TTL**; when `HSET` creates a brand-new Hash, that key has no TTL unless explicitly set.

Because these are two separate commands, `HSET` followed by `EXPIRE` leaves a **gap** if the client disconnects in between. When "atomic create and set TTL" is required, use a short Lua script or an appropriate transaction mechanism. Do not rely on pipelining two commands as sufficient for atomicity.

With a JSON String, one command can write and set TTL together:

~~~redis
SET app:lab:session:{s42}:json '{"userId":"u42","active":true}' EX 1800
~~~

With multiple String keys, each key has its own TTL, so you must decide whether expirations must stay strictly synchronized or may diverge.

### 8.2. Hash Field Expiration in Newer Versions

Starting in **Redis 7.4**, Redis introduced per-field Hash expiration (`HEXPIRE`, `HPEXPIRE`, and related commands, depending on version/deployment). Where available and suitable, choosing a Hash no longer strictly forces all fields to share one TTL.

Still, verify **server version, how field updates affect expiration, encoding policies, command ACLs, and client support**. The Hash key's own TTL still applies to the entire Hash: once the key expires, no fields remain even if a field's individual TTL was longer.

Example on Redis supporting `HEXPIRE`:

~~~redis
HSET app:lab:profile:{u42}:hash verification_code "123456"
HEXPIRE app:lab:profile:{u42}:hash 300 FIELDS 1 verification_code
~~~

This example only illustrates field-expiry configuration syntax; never place real verification codes in shared examples, and do not assume every Redis server accepts `HEXPIRE`.

### 8.3. Avoid Extending or Dropping TTL Unintentionally

When modifying a String with `SET`, old expiration is usually cleared unless an explicit option is given. When updating multiple keys with `MSET`, do not assume individual key TTLs remain intact. When reading/updating RedisJSON, verify expiration behavior of JSON commands on your target version.

For caches or sessions, explicitly choose **fixed expiration** vs. **sliding expiration**. Letting part of a session outlive the login session itself can cause business or security bugs.

## 9. Atomicity: How Far Does a Single Command Go?

### 9.1. What a Single Redis Command Guarantees

Redis executes individual commands atomically relative to other commands on the same instance, for example:

- A single `HSET key fieldA valueA fieldB valueB` updates two fields without another client interleaving commands in between.
- An `HINCRBY` increments an integer field without a client-side read–write gap.
- A `SET key json EX 600` writes both value and TTL in one command.
- An `MSET` writes multiple String keys within one command where multi-key commands are allowed.
- A `JSON.SET` replaces a path value atomically within one command per RedisJSON behavior.

This **does not guarantee** that multiple consecutive commands from a Java application form a business transaction. For example, `HSET` then `EXPIRE` is not atomic, and `HGET` then `HSET` can still lose updates under concurrent writers.

### 9.2. WATCH/MULTI/EXEC, Lua, and Conditional Updates

When revision control is required:

1. Read the data along with its version/revision.
2. Ensure no other writer modified the key while preparing the update.
3. Write the new version or retry upon detecting a conflict.

You can use `WATCH` + `MULTI`/`EXEC` for optimistic concurrency, or a short Lua script to check conditions and update together. Multi-key operations in Redis Cluster must respect hash slots; scripts must also declare keys properly via `KEYS`. If transactions must span systems outside Redis, design explicit cross-system consistency boundaries.

### 9.3. Idempotency and Retries

When a Java client times out, you cannot always tell whether Redis processed the command. Retrying `HINCRBY` or `INCRBY` can increment **twice**; this is an idempotency problem, not a difference between Hash and String.

For operations that must apply exactly once, use event IDs/idempotency keys and atomic check-and-write logic. If the data is a cache reconstructible from a primary store, invalidating and refreshing is sometimes cleaner.

## 10. Redis Cluster, Namespaces, and Key Layout

### 10.1. Naming Keys So One Entity Can Share a Slot

Compare:

~~~text
One Hash:
  app:profile:{u42}:hash

Multiple Strings:
  app:profile:{u42}:display_name
  app:profile:{u42}:country_code
  app:profile:{u42}:points

JSON String:
  app:profile:{u42}:json

RedisJSON:
  app:profile:{u42}:doc
~~~

The `{u42}` segment is a **hash tag**. In Redis Cluster, keys sharing the same substring inside the first valid curly braces map to the same hash slot. Thus, when `MGET`/`MSET` or multi-key transactions/scripts operate across attributes of **the same user**, they satisfy the same-slot rule.

**Do not put all users under a single `{profile}` tag**; that would funnel all profiles onto one hash slot. Scope hash tags to the entity unit that business operations process together.

### 10.2. When One Hash or Document Key Suffices

One Hash or JSON document uses **a single Redis key** for the entire entity. Single-key operations never hit `CROSSSLOT` errors across attributes. However, packing too much hot data under one key can cause load imbalance: in Redis Cluster, a single key is not automatically split across multiple shards for parallel processing.

If one massive user or tenant accumulates millions of fields and heavy traffic on a single key, reconsider partitioning by subgroup, time window, or sub-entity.

## 11. Memory, Size, and Practical Performance

### 11.1. Memory Differences Are Not Just Payload Size

Small Redis Hashes with short fields and values can use a compact internal encoding, whereas multiple String keys incur per-key metadata. However, once a Hash crosses thresholds or data shapes change, internal representation changes too. RedisJSON also carries tree-management overhead, while JSON text repeats field names in the payload.

You cannot state a blanket rule like "Hashes always save 50% RAM." Measure on **the exact Redis version and data distribution** your system uses.

Controlled inspection commands:

~~~redis
MEMORY USAGE app:lab:profile:{u42}:hash
MEMORY USAGE app:lab:profile:{u42}:json
HLEN app:lab:profile:{u42}:hash
HSTRLEN app:lab:profile:{u42}:hash display_name
STRLEN app:lab:profile:{u42}:json
INFO memory
~~~

`MEMORY USAGE` estimates memory allocated by Redis for a key/value, including overhead; `STRLEN`/`HSTRLEN` measures **byte length of the String/field content**. They are not equivalent metrics. When measuring RedisJSON, use observability tools suited to your JSON-enabled environment.

### 11.2. Big Keys and Large Responses

- With large Hashes, `HGETALL` can return too many fields. Use `HMGET` for known fields, or `HSCAN` when traversal is truly needed.
- With many String keys, `MGET` over a huge list can produce oversized replies; batch if needed.
- With JSON Strings, `GET` transfers the entire blob over the network even if the client only cares about one field.
- With RedisJSON, path queries and document/array sizes still consume memory and CPU; `JSON.GET key $` on a large document produces a large response.

Optimization is not merely about **fewest stored bytes**, but total cost across reads, writes, network, CPU, client memory, p95/p99 latency, replication, and persistence.

### 11.3. Designing a Meaningful Benchmark

To decide on real data, test with the same entity count and field set in an equivalent environment:

| Metric | How to evaluate |
|---|---|
| Total RAM | `INFO memory` before/after loading the same dataset; cross-check sample `MEMORY USAGE` |
| Field reads | Latency and bytes returned for `HMGET`, `MGET`, JSON `GET`, `JSON.GET` path |
| Whole-document reads | Latency and reply size when loading the full object |
| Field updates | Throughput and p95/p99 when updating one attribute under contention |
| TTL/eviction | Expired key counts, cache misses, reclaimed memory, low-RAM behavior |
| Consistency | Lost updates, stale revisions, duplicate retries, rolling-deploy conflicts |
| Operations | Backup/restore behavior, client support, malformed schema handling, command ACLs |

Do not benchmark a single command on a handful of keys and extrapolate to production. Use realistic size distributions, actual read/write ratios, and monitor both server and client resources.

## 12. Java Example with Jedis: Reading and Updating Hash and JSON String

The snippet below illustrates Java with core Redis; it assumes a compatible Jedis dependency and a learning Redis instance at `127.0.0.1:6379` with no authentication. In production, use pooling, timeouts, ACL/TLS, and codecs per application configuration.

~~~java
import java.util.List;
import java.util.Map;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.params.SetParams;

public class ProfileStorageExamples {
    public static void main(String[] args) {
        String hashKey = "app:lab:profile:{u42}:hash";
        String jsonKey = "app:lab:profile:{u42}:json";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            // A: Flat Hash, operating per field.
            jedis.hset(hashKey, Map.of(
                "display_name", "Lan",
                "country_code", "VN",
                "loyalty_points", "120"
            ));
            jedis.expire(hashKey, 600);

            List<String> smallView =
                jedis.hmget(hashKey, "display_name", "country_code");
            long newPoints = jedis.hincrBy(hashKey, "loyalty_points", 10);
            System.out.println(smallView + ", points=" + newPoints);

            // C: JSON is just a Redis String; Jedis does not auto-parse objects.
            String json = "{\"userId\":\"u42\",\"displayName\":\"Lan\","
                + "\"countryCode\":\"VN\",\"loyaltyPoints\":120}";
            jedis.set(jsonKey, json, SetParams.setParams().ex(600));

            String storedJson = jedis.get(jsonKey);
            System.out.println(storedJson);

            // Delete only lab keys, never production keys.
            jedis.del(hashKey, jsonKey);
        }
    }
}
~~~

**Key takeaways:**

- Hash allows `hmget` for two fields and atomic `hincrBy` for points.
- JSON String is written with TTL in **one** `SET EX` command.
- Modifying `loyaltyPoints` in `storedJson` requires a JSON parser, object transformation, and writing back the whole JSON while handling concurrent updates, schema, and TTL.
- In Redis Cluster, the standalone Jedis connection shown here does not replace a Redis Cluster client. If RedisJSON is not installed on the server, `JSON.*` commands will not run merely because Jedis is used.

Never serialize a Java object using default Java native serialization and treat it as JSON. Use a serializer with an explicit schema/encoding contract. When data is shared across multiple systems, UTF-8 and versioning reduce compatibility issues.

## 13. Business Scenario Selection

### 13.1. User Profile with 15 Flat Fields

Requirement: most requests read only name, avatar URL, and language; a few fields update independently, and all share one TTL. **Hash** is a strong candidate: `HMGET` reads exact fields, `HSET` edits fields, fewer keys per profile. Monitor total Hash size and expiration timing.

### 13.2. Feature Flags with Different TTLs

Requirement: each flag has its own lifetime, update source, and read frequency; flag A expires in 30 seconds, flag B in one day. **Multiple String keys** can be easier to manage when each flag is independent. Hash with field-level expiration in newer Redis versions is also worth evaluating if infrastructure supports it, weighing complexity and update behavior.

### 13.3. HTTP API Response Cache

Requirement: most requests fetch the entire 3 KiB JSON payload, rarely edit individual fields, and can rebuild from the database. **JSON String** with `SET EX` is simple. Version tags can be embedded in the key when schemas change. Invalidating the key when source data updates is often easier than synchronizing multiple cached fields.

### 13.4. Nested Configuration Frequently Editing One Branch

Requirement: a JSON document has nested objects and arrays; an API often edits `preferences.notification.channels` while rarely needing the full document. If the environment provides RedisJSON, test `JSON.SET` by path and measure latency/memory. Otherwise, consider splitting hot branches into Hashes/keys, or keeping a JSON String with revision-based updates.

### 13.5. Loyalty Points and Financial Data

Integer loyalty points can use `HINCRBY` in a Hash or `INCRBY` on a String, depending on TTL and access patterns. For currency, use the **smallest integer unit** or a transactional store with exact decimal precision; choosing Hash vs. JSON alone does not satisfy arithmetic and auditing requirements.

### 13.6. Shopping Cart with Rapidly Changing Items

A Hash mapping `productId → quantity` fits well for incrementing/decrementing item quantities when prices and other attributes are managed separately. If cart items contain deep nested objects, JSON String or RedisJSON may suit depending on queries. Define cart-wide TTL rules and coordinate deletion when orders are finalized.

## 14. Data Model Selection Workflow

~~~mermaid
flowchart TD
    A["Start: an entity with multiple attributes"] --> B{"Usually read/write the whole object?"}
    B -- "Yes" --> C{"Need frequent edits to JSON subpaths?"}
    C -- "No" --> D["String holding JSON + TTL/schema"]
    C -- "Yes" --> E{"RedisJSON available & cost fits?"}
    E -- "Yes" --> F["RedisJSON; check paths/concurrency"]
    E -- "No" --> G["Revisit structure or JSON String + CAS"]
    B -- "No" --> H{"Flat fields with similar lifecycles?"}
    H -- "Yes" --> I["Hash + HGET/HMGET/HSET/HINCRBY"]
    H -- "No" --> J{"Attributes need separate TTL/ACL/type?"}
    J -- "Yes" --> K["Multiple String keys or hybrid model"]
    J -- "No" --> L["Benchmark Hash/RedisJSON with real workload"]
    D --> M["Measure RAM, p95/p99, concurrency, TTL, failure"]
    F --> M
    G --> M
    I --> M
    K --> M
    L --> M
~~~

The workflow does not force **one type across the entire domain**. For instance, a profile might use a Hash for flat attributes, separate String keys for short-lived tokens, a Redis Stream for change events, and a primary database as the source of truth. Boundaries depend on which pieces of data are read and written together.

## 15. Schema Evolution and Compatibility

When migrating from v1 JSON String to v2 Hash, **do not change the type of a key currently accessed by legacy readers**. If a legacy reader calls `GET` on a key that a new writer switched to a Hash, `WRONGTYPE` errors will occur.

A safe rollout approach:

1. Define separate v1 keys (`app:profile:{u42}:json:v1`) and v2 keys (`app:profile:{u42}:hash:v2`), along with field and codec contracts.
2. Deploy new readers capable of reading v2, falling back to v1 or rebuilding from the primary database.
3. Establish an authoritative write path; if dual-writing, handle revisions, retries, and single-side write failures.
4. Backfill in batches using `SCAN` (never `KEYS *` on large keyspaces), writing v2 idempotently while preserving TTL and avoiding overwriting newer revisions.
5. Monitor fallback rates, v2 missing-field cases, latency, RAM, evictions, and legacy writer activity before cutting reads over completely.
6. Delete v1 only after no legacy clients depend on it, after the rollback window passes, and after verifying deletion/invalidation logic.

**Note on TTL:** when migrating a JSON String with a TTL to a new Hash, `HSET` does not copy the TTL automatically. Use `PTTL` to fetch remaining lifetime and apply it carefully to v2, or rebuild from the source of truth per cache policy. Never allow v2 cached entries to outlive sensitive data or login sessions.

## 16. Common Errors and Diagnostics

| Symptom | Possible cause | How to inspect |
|---|---|---|
| `WRONGTYPE Operation against a key holding the wrong kind of value` | Calling `GET` on a Hash or `HGET` on a String | `TYPE key`, verify schema/version |
| `HGET` returns nil | Field absent or key expired | `HEXISTS`, `EXISTS`, `TTL`; do not confuse with empty string |
| `GET` JSON returns stale data after update | Lost update from GET–SET or buggy cache invalidation | Check revision, write source, write timestamp, retries |
| `MGET` returns nil at one slot | Key missing or wrong Redis type | `TYPE` of key, verify key name and TTL |
| `CROSSSLOT` in Cluster | Keys in multi-key command are in different slots | Check hash tags and `CLUSTER KEYSLOT` |
| Keys live too long | New Hash created by `HSET` without TTL; TTL dropped by `SET`/`MSET` | `TTL`/`PTTL`, expiration rules |
| High Redis RAM after splitting fields | Sharp increase in String keys and metadata | `DBSIZE`, `INFO memory`, `MEMORY USAGE` |
| `HGETALL` spikes p99 latency | Huge Hash; large multi-field response | `HLEN`, measure size, switch to `HMGET`/`HSCAN` |
| `JSON.GET` returns unknown command | RedisJSON not installed or missing module/ACL | Check deployment, capabilities, command ACLs |
| Counter increments twice | Retrying `INCRBY`/`HINCRBY` after timeout | Event IDs, idempotency, operation logs |

During investigations, prefer test keys and narrow read commands. `KEYS *`, `HGETALL` on big keys, or continuous `MONITOR` can add heavy load to production traffic.

## 17. Practice Exercises

### Exercise 1 — Same Data, Three Storage Models

On a learning Redis instance, create:

~~~redis
HSET app:lab:exercise:{u7}:hash name "Mai" city "Da Nang" points 10
SET app:lab:exercise:{u7}:name "Mai" EX 300
SET app:lab:exercise:{u7}:city "Da Nang" EX 300
SET app:lab:exercise:{u7}:points 10 EX 300
SET app:lab:exercise:{u7}:json '{"name":"Mai","city":"Da Nang","points":10}' EX 300
~~~

Run `HGET`, `HMGET`, `MGET`, and `GET` to retrieve only `name` or the entire object. Compare key count, command count, reply shape, and TTL behavior. Then try incrementing points with `HINCRBY` and `INCRBY`, and explain why JSON String requires a different update mechanism.

### Exercise 2 — Detecting Wrong-Type Errors

~~~redis
SET app:lab:exercise:{u7}:wrong '{"name":"Mai"}'
HGET app:lab:exercise:{u7}:wrong name
TYPE app:lab:exercise:{u7}:wrong
~~~

Explain the error message. Propose key/schema version naming so old and new Java clients can coexist during migration.

### Exercise 3 — Observing TTL Behavior

Create a Hash with `HSET`, set `EXPIRE ... 30`, then update a field with `HSET` and check `TTL`. Create a String with `SET ... EX 30`, then run `SET key new-value` without TTL options and compare `TTL` before and after.

**Question:** which case risks creating a non-expiring key? If this represents a session, how would you fix the write logic?

### Exercise 4 — Designing for Redis Cluster

Design names for three String keys storing `name`, `country`, and `points` for the same user so `MGET` does not hit `CROSSSLOT`. Explain why you must not assign one single tag across all users. Suggest when a Hash should replace three String keys.

### Exercise 5 — JSON Update Contention

Simulate two clients reading JSON concurrently and editing two different fields. Describe the sequence causing a lost update; present fixes using `WATCH`/`MULTI`/`EXEC`, invalidation, or changing the data model. Point out the advantage of **updating different fields in separate `HSET` commands**.

### Exercise 6 — Data-Driven Decisions

Suppose there are 2 million users, each profile has 12 short fields; 80% of requests read only two fields, 15% read everything, and 5% update one field. Draft a benchmark plan comparing Hash, multiple Strings, and JSON String: measure memory, p95/p99, network bytes, and key count. Describe one nested-data case large enough to evaluate RedisJSON and one constraint that would rule it out.

## 18. Self-Check Questions

1. Is a key holding JSON text written via `SET` a RedisJSON document? Why or why not?
2. When mostly reading two fields of a flat profile, what advantage does `HMGET` have over `GET` of a JSON String?
3. When are multiple String keys more appropriate than one Hash despite extra metadata?
4. Why does `MSET` not guarantee preserving TTLs on overwritten String keys?
5. How does Redis 7.4 expand TTL capabilities for Hash fields, and why must you still verify your server/client?
6. What kind of concurrency does `HINCRBY` solve? Does it automatically guarantee once-only retries?
7. How does path-based `JSON.SET` differ from `GET` followed by `SET` of the full JSON?
8. Why can Redis Cluster report `CROSSSLOT` when calling `MGET` across String keys of the same user?
9. When migrating from JSON String to Hash, why can reusing a single key name break older applications?
10. How do you validate your choice with metrics rather than claiming Hash, String, or RedisJSON is always best?

**Takeaway:** Choose a Redis Hash when you have relatively flat fields and frequently read/update individual fields; choose multiple String keys when attributes genuinely need independent lifecycles or policies; choose JSON Strings when reading whole documents for simplicity; consider RedisJSON when nested structures and subpath updates justify the operational cost. Final decisions should be grounded in **access patterns, TTL, atomicity, Redis Cluster, data size, and real benchmarks**.
