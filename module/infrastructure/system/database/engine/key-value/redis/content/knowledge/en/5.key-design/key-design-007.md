# Logical Databases, `SELECT`, and Limitations in Redis Cluster

## 1. Design Question: Can One Redis Instance Hold Multiple Keyspaces?

Redis is an in-memory key–value data store supporting Strings, Hashes, Sets, Sorted Sets, and Streams, along with features such as TTL, persistence, replication, and transactions. When organizing caches or session state, we must decide **which keys belong to the same namespace**, which operations are allowed to touch them, and whether that layout still works if the system moves to Redis Cluster.

In **standalone** Redis mode, a single Redis server can provide multiple *logical databases*, numbered from `0`. Each database holds its own keyset. The `SELECT` command chooses which database a **connection** operates on. For instance, two keys named `user:42` in database 0 and database 1 are independent keys.

However, these are not separate Redis servers: logical databases live inside the same process, sharing resources and many operational settings. In particular, **Redis Cluster only supports database 0**. Therefore, when designing keys for a system that may scale to Cluster, treat logical database separation as a limited option rather than a mandatory architectural foundation.

**Learning Objectives**

- Understand what logical databases are, the default database, and how `SELECT` changes command scope.
- Verify database isolation via `SET`, `GET`, `DBSIZE`, `SCAN`, and `INFO keyspace`.
- Understand logical database limitations regarding resources, security, connections, backups, and operations.
- Explain why Redis Cluster does not use `SELECT` for data partitioning.
- Design key namespaces compatible with standalone, Sentinel, and Cluster; recognize risks when migrating from multiple logical databases to Cluster.

## 2. How Logical Databases Work in Standalone Redis

A standalone Redis server is commonly configured with `databases 16`: providing databases indexed **0 through 15**. This is a common default, **not an immutable limit**: the exact database count depends on server configuration. New connections start in **database 0**, unless the client configures another database or sends `SELECT` after connecting.

Conceptual layout:

```text
Redis standalone (one process, one shared resource pool)
│
├── DB 0
│   ├── user:42             -> "An"
│   └── cart:42             -> {...}
│
├── DB 1
│   ├── user:42             -> "Bình"
│   └── session:42          -> "..."
│
└── DB 2 ... DB N-1

All still share: maxmemory, CPU resources,
server configuration, persistence policy, and eviction mechanism.
```

Note that the key name `user:42` **does not carry a database index**. Only the pair *(database index, key name)* uniquely identifies a key's logical location in standalone Redis. Regular key-access commands operate solely on the database currently selected by that connection; instance-wide administrative commands like `FLUSHALL` are exceptions.

| Property | Logical Databases in Standalone Redis |
| --- | --- |
| Key namespace | Separate per database: DB 0 and DB 1 can both hold `user:42`. |
| Values, data types, TTL | Each key in each database has its own value, type, and expiration. |
| Key count and scanning | `DBSIZE`, `SCAN`, and `KEYS` operate on the currently selected database. |
| Memory and eviction | Share the Redis instance's memory limit and eviction policy. |
| CPU, event loop, config | Share the same server process and serving capacity. |
| Persistence, replication, recovery | Scoped to the Redis instance, not independent backup/replica units per DB. |
| Access isolation | Not a security boundary for untrusted tenants or environments. |

Having multiple logical databases is convenient for small applications or development environments needing simple keyset separation. It does not automatically provide extra memory, CPU, horizontal scaling, or fault isolation.

## 3. The `SELECT` Command: Choosing a Database Per Connection

Syntax:

```redis
SELECT index
```

`index` is a non-negative integer that must fall within the server's configured database range. `SELECT` changes the active database of **that TCP connection**, not the server's default database, and not the active database on other connections.

Practice on a **test standalone Redis** with DB 0 and DB 1. The commands below run within a single `redis-cli` session:

```redis
SELECT 0
SET demo:user:42 "An"
GET demo:user:42
SELECT 1
GET demo:user:42
SET demo:user:42 "Binh"
GET demo:user:42
SELECT 0
GET demo:user:42
```

Expected observations:

| Command at That Step | Selected Database | Expected Result |
| --- | --- | --- |
| `SET demo:user:42 "An"` | 0 | `OK` |
| `GET demo:user:42` | 0 | `"An"` |
| `GET demo:user:42` right after `SELECT 1` | 1 | Empty (`nil`) if the key does not exist in DB 1 yet. |
| `SET demo:user:42 "Binh"` | 1 | `OK` |
| `GET demo:user:42` | 1 | `"Binh"` |
| `GET demo:user:42` right after `SELECT 0` | 0 | `"An"` |

In `redis-cli`, the interactive prompt typically displays the current database index, e.g., `127.0.0.1:6379[1]>`. When running `redis-cli` in single-command mode, specify the database using `-n`:

```bash
redis-cli -n 0 GET demo:user:42
redis-cli -n 1 GET demo:user:42
```

**A new connection does not inherit `SELECT 1` from an earlier session.** When an application uses a connection pool, each pooled connection retains its own database state. Sending arbitrary `SELECT` commands on a reused connection can cause subsequent requests to read from the wrong database. Configure the database at client or pool initialization—fixed per application—rather than switching databases inside request handlers.

If `SELECT` receives an out-of-range index, the server returns an error and the connection's database selection does not switch to an invalid index. Never assume every server has DB 1: some setups configure only DB 0, and Redis Cluster also rejects switching to other DBs.

### Database Is a Connection Property, Not a Property of `GET` or the Key Name

Scenario diagram:

```text
Connection A ── SELECT 0 ── GET user:42 ──> DB 0
Connection B ── SELECT 1 ── GET user:42 ──> DB 1
Connection C ── new conn ── GET user:42 ──> DB 0 (default)
```

Two connections running the exact same `GET user:42` command can receive two different values without conflict because they have selected different databases.

## 4. Inspecting Databases, Key Counts, and Command Scope

### Checking Configuration and Database Info

In an authorized administrative environment:

```redis
CONFIG GET databases
INFO keyspace
```

`CONFIG GET databases` typically shows the configured database count on the server; managed Redis services may restrict `CONFIG`. `INFO keyspace` provides summary stats for populated databases, for example:

```text
# Keyspace
db0:keys=1200,expires=980,avg_ttl=45000
db1:keys=75,expires=60,avg_ttl=250000
```

These numbers are illustrative. `INFO keyspace` is not a list of key names, nor is every empty database guaranteed to appear. `expires` is the count of keys with a TTL at sampling time; `avg_ttl` is the server-reported average TTL statistic.

### Counting and Scanning Keys in the Selected Database

```redis
SELECT 1
DBSIZE
SCAN 0 MATCH demo:* COUNT 100
```

- `DBSIZE` returns the key count in the currently selected database, not the sum across all DBs.
- `SCAN` returns a **next cursor** and a list of keys. Keep calling `SCAN <cursor>` until the cursor returns to `0` to complete a full pass. `COUNT 100` is only a work hint, not a guarantee of returning exactly 100 keys.
- `SCAN` is an incremental scanner, generally preferable to `KEYS demo:*` on large servers. While data changes, scan results may repeat keys or reflect concurrent mutations; callers must handle this.
- `TTL demo:user:42` also inspects only the selected database. The same key name in DB 0 and DB 1 can have different TTLs.

Commands vary in scope and impact:

| Command | Scope in Standalone | Key Points |
| --- | --- | --- |
| `GET`, `SET`, `DEL`, `EXPIRE`, `TTL` | Keys in selected DB. | Regular commands do not take an extra DB argument. |
| `DBSIZE`, `SCAN`, `KEYS` | Selected DB. | `SCAN` requires a full cursor loop. |
| `FLUSHDB` | Deletes keys in selected DB. | Destructive command; run only with approved procedure and exact target. |
| `FLUSHALL` | Deletes keys across all DBs on the Redis instance. | Broader scope than `FLUSHDB`; separating DBs does not protect against it. |
| `INFO keyspace` | Summary across populated DBs on the server. | Not restricted to the connection's DB like `DBSIZE`. |
| `SELECT` | Switches the connection's current DB. | Does not move, copy, or rename keys. |

If Redis uses replication/Sentinel, database contents and configurations belong to the same Redis instance/replica set. Sentinel monitors and coordinates failover; it does not turn logical databases into independent shards.

## 5. Why Logical Databases Are Not a System Isolation Mechanism

Putting caches in DB 0 and sessions in DB 1 may sound like two independent services, yet they remain tightly coupled operationally:

1. **Shared memory:** DB 1 data can push `maxmemory`, triggering evictions or write errors across the entire system under the configured policy. TTL is per-key, whereas eviction policy and memory limits are instance-wide.
2. **Shared compute:** heavy operations in one DB can degrade latency in other DBs because they share server CPU and networking.
3. **Shared persistence and failure domain:** RDB, AOF, replication, and instance crashes affect all logical databases; individual DBs cannot be treated as fully independent recovery units.
4. **No strict permission boundaries:** `SELECT` switches access context; database indexes do not create accounts, roles, or tenant security boundaries. Redis ACLs control commands, key patterns, and certain resources; design real permissions instead of assuming each DB is an isolated tenant.
5. **Broad administrative commands:** an administrative command like `FLUSHALL` still affects every DB on the instance.

If your application requires separating production from staging, isolating untrusted tenants, enforcing different SLAs, or dedicating resources, consider **separate Redis instances/clusters** with proper connection, ACL, and infrastructure policies. Logical databases do not replace those mechanisms.

## 6. Redis Cluster: Database 0 Only

Redis Cluster distributes keys across the cluster into **16,384 hash slots**. Primary nodes own sets of slots; replicas copy data from their respective primaries. Keys are routed by the hash slot of **the key name**, not by an optional logical database index.

```text
Redis Cluster — a single logical keyspace (DB 0)

Key: cart:42             ─┐
Key: session:42          ─┼── compute hash slot from key name
Key: inventory:SKU-99    ─┘
                               │
               ┌───────────────┼───────────────┐
               v               v               v
         Primary A        Primary B        Primary C
         slot range       slot range       slot range

No SELECT 1 to create a second keyspace.
```

Core points:

- **Redis Cluster supports DB 0 and does not support selecting multiple logical DBs with `SELECT`.** Never call `SELECT 1` in applications connecting to Cluster; the server rejects it because Cluster has no DB 1.
- Keys stored on different nodes still belong to **the same cluster-wide DB 0 keyspace**. Slots are a distribution and routing mechanism, not equivalent to DB indexes.
- For multi-key operations, certain commands require all involved keys to map to **the same hash slot**; e.g., `MGET a b` fails with `CROSSSLOT` if `a` and `b` reside in different slots.
- A Cluster client typically discovers slot ownership automatically and handles `MOVED` redirections and `ASK` cases during slot migration. Never use `SELECT` to pick a node or partition.

Contrast test on a **test Redis Cluster**:

```redis
SELECT 1
```

Switching to DB 1 is invalid in Cluster. The exact error message depends on Redis/client, typically stating that `SELECT` is not allowed in cluster mode. Any application connecting to Cluster must operate on DB 0 using appropriate client support.

### Hash Tags Solve Same-Slot Multi-Key Needs, Not Separate DBs

Redis Cluster has a *hash tag* rule: if a key name contains a valid pair of curly braces, the substring inside `{...}` determines the hash slot. For example:

```text
shop:{customer:42}:cart
shop:{customer:42}:profile
shop:{customer:42}:points
```

All three keys share the hash tag `{customer:42}` and therefore map to the same slot despite different suffixes. You can verify slot placement via:

```redis
CLUSTER KEYSLOT shop:{customer:42}:cart
CLUSTER KEYSLOT shop:{customer:42}:profile
```

Both calls return the same slot number under the same Cluster hashing rules. However, **never** put every key in the system under one shared hash tag: doing so concentrates all load into one slot and defeats data distribution. Co-locate only keys that genuinely must share a slot, such as keys of a single order or customer when business logic requires it.

## 7. Designing Key Names That Work in Both Standalone and Cluster

Instead of relying on DB 1 or DB 2 to separate data types, encode structured namespaces directly in **key names**, for example:

```text
<application>:<environment>:<domain>:<entity-id>[:<attribute>]
```

Illustration:

```text
checkout:prod:cart:42
checkout:prod:session:42
checkout:staging:cart:42
catalog:prod:product:SKU-99
```

Naming conventions should stay consistent across Java code, TTLs, ACL key patterns, cache cleanup jobs, and diagnostic tools.

| Rule | Rationale | Example |
| --- | --- | --- |
| Use stable application or domain prefixes. | Clarifies ownership and prevents name collisions. | `checkout:cart:42` |
| Include environment in prefix when operationally justified. | Aids identification; environments needing strong isolation still need separate instances. | `checkout:dev:cart:42` |
| Choose unique identifiers; escape/encode special chars if needed. | Prevents ambiguity across key segments. | `catalog:product:SKU-99` |
| Define data types and TTLs clearly per key group. | Reduces `WRONGTYPE` errors and accidental infinite retention. | `session:42` with session-based TTL. |
| Use hash tags deliberately when multi-key same-slot access is needed. | Satisfies Cluster multi-key command rules. | `shop:{order:901}:items` |
| Do not use `SCAN` order as a business query mechanism. | `SCAN` does not guarantee ordering and is not an attribute index. | Use Sets/Sorted Sets or suitable structures for queries. |

**Design selection examples:**

- A lightweight cache on standalone Redis with no plans for Cluster may use DB 1, provided connection configuration is uniform and instance-sharing limits are understood.
- A Java system expected to run on Redis Cluster should start on DB 0 with prefixes like `order:prod:...`, adding hash tags only where truly required.
- Two service groups with strict resource isolation or data security needs should run on separate Redis deployments; prefixes organize key names only.

## 8. Migrating from Multiple Logical Databases to Redis Cluster

**Scenario:** a system currently runs on standalone Redis:

```text
DB 0: user:42       -> "An"       (user profile)
DB 1: user:42       -> "session"  (login session value)
```

If you import both datasets into **Redis Cluster DB 0** with unchanged key names, they will **collide**. A single logical database in Cluster cannot hold two distinct `user:42` keys simultaneously.

Create an explicit mapping before migrating:

| Source | Old Key | Target Key on Cluster |
| --- | --- | --- |
| Standalone DB 0 | `user:42` | `app:account:user:42` |
| Standalone DB 1 | `user:42` | `app:session:user:42` |
| Standalone DB 1 | `login-token:99` | `app:session:login-token:99` |

Design-level migration process:

1. **Inventory:** run `INFO keyspace` to see which DBs hold data; catalog key groups per DB and inspect samples via `SCAN`, rate-limited to avoid excessive load.
2. **Classify:** identify namespaces, data types, TTLs, inter-key relationships, security policies, and existing multi-key queries.
3. **Define target names:** ensure zero name collisions after merging into DB 0, and plan hash tags for operations requiring the same slot.
4. **Plan data transfer:** migrate **value, type, and remaining TTL** as needed. Do not reset every TTL to a single default if business rules require preserving original lifetimes.
5. **Update Java clients:** drop non-zero DB indexes; configure Cluster topology, slot routing, and library-specific redirection error handling.
6. **Test:** validate in staging for `CROSSSLOT` errors, colliding names, keys expiring mid-copy, and operations requiring atomicity.
7. **Cut over traffic carefully:** plan change synchronization during transition, verify counts and contents per data group, and prepare an appropriate rollback.

Reading legacy DBs requires selecting the right DB on the standalone connection. Read-only examples:

```bash
redis-cli -n 0 --scan --pattern "user:*"
redis-cli -n 1 --scan --pattern "user:*"
```

In Cluster, listing **all** keys requires scanning across all primaries/nodes holding slots; running `SCAN` on one node does not cover the entire cluster. Never run `KEYS *` in production as a substitute for migration planning.

Do not treat `MOVE key 1` on standalone as a Cluster migration tool: `MOVE` shifts keys between logical databases of the same Redis instance, not to another cluster.

## 9. Configuring Databases in Java Clients and Connection Pools

Java clients such as Lettuce or Jedis typically allow selecting a database when creating a **standalone connection**. For instance, with Lettuce, the URI can specify a DB index:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public class StandaloneDbExample {
    public static void main(String[] args) {
        // Example for standalone Redis in a learning environment only.
        RedisClient client = RedisClient.create("redis://localhost:6379/2");
        try {
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                String key = "demo:course:redis";
                connection.sync().set(key, "standalone-db-2");
                System.out.println(connection.sync().get(key));
            }
        } finally {
            client.shutdown();
        }
    }
}
```

The `/2` in the URI connects to DB 2 on standalone. Run this example only if the server has DB 2 configured and the account has required permissions. On Redis Cluster, use the corresponding Cluster client configuration, operate on **DB 0**, and design key prefixes; do not attempt to append `/2` for partitioning.

In real applications:

- Configure the DB index in one place (deployment/connection factory config). Never send ad-hoc `SELECT` calls on pooled connections shared across requests.
- Ensure readers and writers target the same environment, Redis deployment, and DB index. Persistent cache misses sometimes stem from one client writing to DB 1 while another reads from DB 0.
- Verify the client uses dedicated Redis Cluster mode, handles `MOVED`/`ASK`, and respects multi-key semantics; do not carry standalone assumptions over to Cluster.
- When changing DB config, handle existing data: changing the DB index does not migrate keys or preserve caches in the previous database.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check/Fix |
| --- | --- | --- |
| `SELECT 1` fails on Redis Cluster. | Cluster supports DB 0 only. | Remove `SELECT` dependency, redesign namespaces, and use a Cluster-capable client. |
| `SELECT 2` fails on standalone. | Server configured with fewer than 3 DBs, or account lacks permission. | Check `CONFIG GET databases` if permitted and distinguish index errors from `NOPERM`. |
| `GET key` returns `nil` despite known write. | Two connections use different DBs; differing key names/prefixes; TTL expired; wrong deployment. | Check client DB index, key name, `TTL`, endpoint, and config logs. |
| `DBSIZE` and `INFO keyspace` numbers differ. | `DBSIZE` counts current DB only; `INFO keyspace` spans populated DBs; data may also be changing. | Compare the right DB at closely aligned times. |
| DB 0 cache degrades when DB 1 load spikes. | Shared memory/CPU and eviction policy. | Measure `INFO memory`, latency, evictions; split deployments if isolation is needed. |
| Standalone-to-Cluster migration loses/overwrites data. | Identical key names across DBs collided when merged into DB 0. | Normalize prefixes by source, map names, and verify before importing. |
| `MGET` on Cluster reports `CROSSSLOT`. | Keys belong to different hash slots. | Check slots, consider hash tags, or split operations. |
| Scanning one Cluster node misses keys. | Node-local `SCAN` does not cover all primaries. | Scan across all slot-owning primaries using a suitable strategy. |
| Java app reads wrong data after returning connection to pool. | A connection's DB was altered via `SELECT`. | Pin DB per pool, never switch DB per request, inspect connection factory config. |

## 11. Practice Lab

**Context:** a Java service currently runs on standalone Redis with DB 0 holding product caches and DB 1 holding sessions. The team plans to adopt Redis Cluster for scalability.

### Part A — Observing Two Databases on Standalone

Run in test Redis (avoid touching existing application keys):

```redis
SELECT 0
SET lab:item:101 "cache-value"
DBSIZE
SELECT 1
GET lab:item:101
SET lab:item:101 "session-value" EX 60
TTL lab:item:101
SELECT 0
GET lab:item:101
```

Explain why `GET` in DB 1 initially returns `nil` even though DB 0 already holds the key, why the key's TTL in DB 1 can differ from DB 0, and why `DBSIZE` is not the total key count of the entire Redis instance. If the server has only DB 0, adjust your standalone practice setup before running this lab.

### Part B — Designing for Cluster

Map the two data groups to distinct names in DB 0:

```text
DB 0, lab:item:101  ->  store:cache:item:101
DB 1, lab:item:101  ->  store:session:item:101
```

Answer:

1. Why would migrating both sources to the same name `lab:item:101` be wrong?
2. If you need to read multiple keys of the same shopping cart via one `MGET` in Cluster, what hash tag structure puts them in the same slot? What problem arises from putting all carts under one hash tag?
3. What TTL and data type details must be preserved during migration?
4. In Java, how must the connection factory configuration and Cluster awareness change?
5. Why shouldn't DB 0 be used for production and DB 1 for staging on a single Redis instance as an "isolated" setup?

### Part C — Design Choice Self-Assessment

| Scenario | Typically Suitable Choice | Rationale |
| --- | --- | --- |
| Simple key-group separation on a small standalone setup | Prefixes; optionally logical DBs if connection config is explicit. | Simple, but shared instance constraints must still be managed. |
| Plans to use Redis Cluster | DB 0 + namespaces inside key names. | Compatible with a single keyspace split across 16,384 slots. |
| Need multi-key operations within one slot | Hash tag scoped to entity/business context. | Satisfies routing constraints of multi-key commands; avoids piling load onto one global slot. |
| Need resource or permission isolation between critical systems | Dedicated Redis deployments and explicit access policies. | Logical databases do not provide independent resource or security boundaries. |

## 12. Key Takeaways

**Logical databases** partition the keyspace inside a single standalone Redis instance. **`SELECT`** chooses the database per connection; other connections retain their own selections. All databases on an instance still share resources and many operational impacts.

**Redis Cluster uses DB 0 exclusively** and distributes keys by hash slot. Therefore, when designing keys with scalability in mind, prioritize clear namespaces in key names, appropriate TTLs, controlled hash tag grouping, and deployment-appropriate Java client configuration. When migrating from multi-DB standalone setups to Cluster, define collision-free mappings, preserve data/TTLs, and audit multi-key constraints beforehand.
