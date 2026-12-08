# Per-Field Expiration: Checking Support and Distinguishing Key TTL

A **Redis Hash** stores multiple *field–value* pairs under a single key. For example, key `user:7:state` may contain fields `name`, `last_seen`, and `temporary_code`. When each field needs a different lifecycle, calling `EXPIRE user:7:state 60` is too coarse: that command sets an expiration on **the entire key**, meaning when time runs out, every field disappears together.

Starting in **Redis Open Source 7.4**, Redis supports **Hash Field Expiration (HFE)**: setting and tracking expirations per field using commands like `HEXPIRE`, `HTTL`, and `HPERSIST`. Since **Redis 8.0**, `HSETEX` and `HGETEX` were added to combine writing/reading fields with expiration control in one command. Still, you cannot assume every Redis server or Java client supports these commands; **verify the exact server you connect to** before using them.

This lesson belongs to the **Hash** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`. After this lesson, you should be able to distinguish key TTL from field TTL; check server support, syntax, and return codes; understand what happens when fields are updated, expire, or when the key expires first; and design approaches for caches, sessions, counters, Java clients, and Redis replication/Cluster setups.

## 1. Two Distinct Expiration Layers

In Redis 7.4 and later, a Hash can simultaneously carry:

- **Key-level TTL (key TTL):** set by `EXPIRE`, `PEXPIRE`, `EXPIREAT`, or `PEXPIREAT`. When the key expires, **the entire Hash and all its fields** cease to exist.
- **Field-level TTL (field TTL):** set by `HEXPIRE`, `HPEXPIRE`, `HEXPIREAT`, or `HPEXPIREAT` for **specified fields**. Expired fields disappear from the Hash while remaining fields can continue existing.

```mermaid
flowchart TD
    H["Hash: user:7:state"] --> K{"Key-level TTL?"}
    K -->|"EXPIRE key 120"| KH["All fields deleted when key expires"]
    K -->|"No key TTL"| F["Each field has its own lifecycle"]
    F --> A["name: An / no TTL"]
    F --> B["last_seen: 1700000000 / HEXPIRE 60"]
    F --> C["temporary_code: 123456 / HEXPIRE 30"]
    B -->|"60 seconds"| BE["Only field last_seen expires"]
    C -->|"30 seconds"| CE["Only field temporary_code expires"]
```

The diagram illustrates **two independent mechanisms**. When deadlines are set on both the key and individual fields, **whichever deadline occurs first governs field accessibility**. For example:

| State | Expected outcome |
| --- | --- |
| Key has no TTL, field `otp` has 30s left | Only `otp` expires after 30s; other fields remain |
| Key has 20s left, field `otp` has 90s left | After 20s, the key expires so `otp` vanishes too |
| Key has 90s left, field `otp` has 20s left | `otp` vanishes after 20s; key can retain other fields up to 90s |
| Key has no TTL, no fields have TTL | Hash does not expire over time, barring deletion or eviction |
| Last field is deleted or expires | Redis does not retain an empty Hash; the key disappears too |

**Do not confuse "field lives 90 seconds" with "field is guaranteed to exist for 90 seconds."** It can still vanish sooner if the key is deleted with `DEL`, the key expires, data is evicted, overwritten, or the server crashes. TTL does not replace persistence, replication, or backups.

## 2. Checking Whether Redis Supports Per-Field TTL

### 2.1. Check Server Version, Not Just redis-cli Version

Run against **the exact server** your application will use:

```redis
PING
INFO server
COMMAND INFO HEXPIRE
COMMAND INFO HTTL
COMMAND INFO HPERSIST
COMMAND INFO HSETEX
COMMAND INFO HGETEX
```

`INFO server` includes `redis_version` for the **server**, whereas `redis-cli --version` only shows the CLI tool version on the caller machine. `COMMAND INFO` indicates whether a command exists on the server; unsupported commands typically yield `nil`/null at their corresponding slot. Some Redis ACL users restrict `COMMAND INFO`; in that case verify permissions or use an authorized lab account—**never arbitrarily widen production admin permissions**.

| Redis Open Source Server | Key-level TTL | Field-level TTL with `HEXPIRE`/`HTTL` | `HGETEX`/`HSETEX` |
| --- | --- | --- | --- |
| 7.2 or older | Yes | **No** | **No** |
| 7.4.x | Yes | **Yes** | **No** |
| 8.0 or later | Yes | **Yes** | **Yes** |

These milestones apply to **Redis Open Source**; for Redis Cloud, Redis Software, packaged distributions, or managed services, verify the real version and enabled permissions. The Java client must also support the commands or provide raw command execution. Upgrading the server to 8.x does not automatically upgrade the Jedis/Lettuce APIs inside your application.

### 2.2. Verify with a Non-Destructive Probe

On an isolated lab Redis instance:

```redis
HSET lab:hfe:probe field "value"
HEXPIRE lab:hfe:probe 60 FIELDS 1 field
HTTL lab:hfe:probe FIELDS 1 field
DEL lab:hfe:probe
```

If supported, `HEXPIRE` returns an array containing `1` upon successfully setting the expiration; `HTTL` returns the field's TTL in an array. If Redis returns `ERR unknown command 'HEXPIRE'`, HFE is absent on this instance: you need a compatible version or an alternative data layout. Do not rely on "call and catch error" on every request; check capabilities at startup/deployment and branch cleanly.

## 3. Per-Field Expiration Command Suite Since Redis 7.4

HFE commands require a Hash key name and a field list paired with `FIELDS numfields`; **`numfields` is the number of listed field names**, not the total field count inside the Hash.

| Command | Unit / purpose | Compact syntax |
| --- | --- | --- |
| `HEXPIRE` | Set relative TTL, seconds | `HEXPIRE key seconds [NX\|XX\|GT\|LT] FIELDS n f1 ... fn` |
| `HPEXPIRE` | Set relative TTL, milliseconds | `HPEXPIRE key milliseconds [NX\|XX\|GT\|LT] FIELDS n f1 ... fn` |
| `HEXPIREAT` | Set absolute expiration, Unix timestamp seconds | `HEXPIREAT key timestamp [NX\|XX\|GT\|LT] FIELDS n f1 ... fn` |
| `HPEXPIREAT` | Set absolute expiration, Unix timestamp milliseconds | `HPEXPIREAT key timestamp [NX\|XX\|GT\|LT] FIELDS n f1 ... fn` |
| `HTTL` | Get remaining seconds | `HTTL key FIELDS n f1 ... fn` |
| `HPTTL` | Get remaining milliseconds | `HPTTL key FIELDS n f1 ... fn` |
| `HEXPIRETIME` | Get expiration timestamp, seconds | `HEXPIRETIME key FIELDS n f1 ... fn` |
| `HPEXPIRETIME` | Get expiration timestamp, milliseconds | `HPEXPIRETIME key FIELDS n f1 ... fn` |
| `HPERSIST` | Remove field expiration, keep field | `HPERSIST key FIELDS n f1 ... fn` |

`[NX|XX|GT|LT]` in the table means **choose at most one option**, not literal brackets to type into the CLI. All examples below invoke concrete commands.

### Example: Three Fields, Only Two Have Expirations

```redis
DEL lab:hfe:course:42
HSET lab:hfe:course:42 title "Redis" progress "50" otp "123456"
HEXPIRE lab:hfe:course:42 120 FIELDS 2 progress otp
HTTL lab:hfe:course:42 FIELDS 4 title progress otp unknown
TTL lab:hfe:course:42
```

Understanding the results:

- `HEXPIRE` returns two `1` codes when setting expiration on `progress` and `otp` succeeds.
- `HTTL` returns four elements in **exact field order**: `-1` for `title` (no field TTL), numbers near 120 for `progress` and `otp`, and `-2` for `unknown` (field does not exist).
- `TTL lab:hfe:course:42` returns `-1` because **the key itself has no TTL**, even though two of its fields are expiring.
- `HGET lab:hfe:course:42 title` returns `Redis`. Once `otp` expires, `HGET ... otp` returns nil/null while `title` stays intact.

TTL numbers represent **remaining time**, so they may already tick down after the command executes; never assert an exact 120 in tests under all conditions. `HPEXPIRE`/`HPTTL` fit millisecond needs, though they do not guarantee absolute wall-clock precision against network latency and scheduling delays.

## 4. Reading Command Results and Distinguishing Missing Cases

Multi-field expiration commands normally return **an array of per-field results**. Distinguish status codes when setting deadlines from TTL values when reading them.

| Command | Per-field value | Meaning |
| --- | --- | --- |
| `HEXPIRE` / `HPEXPIRE` / timestamp variants | `1` | Expiration set or updated for the field |
| Same deadline-setting commands above | `0` | Condition `NX`/`XX`/`GT`/`LT` not satisfied |
| Same deadline-setting commands above | `-2` | Field does not exist (or Hash key does not exist per reply semantics) |
| Same deadline-setting commands above | `2` | Field deleted immediately due to 0 TTL or past timestamp |
| `HTTL` / `HPTTL` | `-1` | Field exists with **no field TTL** |
| `HTTL` / `HPTTL` | `-2` | Field does not exist |
| `HTTL` / `HPTTL` | Non-negative number | Remaining time in seconds/milliseconds |
| `HPERSIST` | `1` | Removed expiration from the field |
| `HPERSIST` | `-1` | Field exists with no TTL to remove |
| `HPERSIST` | `-2` | Field does not exist |

When **the Hash key is completely absent**, certain commands, versions, or SDKs may represent the reply as null/nil or per-field codes instead of a standard array. Thus, when handling absent keys, check the Redis version/client contract and use `EXISTS`, `TYPE`, and `HEXISTS`/`HGET` to separate scenarios; do not treat `-2` as proof that "the field was never created."

Status `-2` can also mean **the field already expired or was deleted before reading**. TTL does not record event history: a single read reply cannot tell whether a field disappeared due to expiration or because another client called `HDEL`.

## 5. Key-Level TTL Can Wipe Out All Fields Early

Create fresh data to observe both TTL layers active together. Run the steps back-to-back to observe everything before the key expires:

```redis
DEL lab:hfe:dual
HSET lab:hfe:dual stable "always" temp "temporary"
HEXPIRE lab:hfe:dual 300 FIELDS 1 temp
EXPIRE lab:hfe:dual 30
TTL lab:hfe:dual
HTTL lab:hfe:dual FIELDS 2 stable temp
HGETALL lab:hfe:dual
```

When run promptly:

- `TTL lab:hfe:dual` is near **30 seconds**: this is the **whole-key** expiration.
- `HTTL ... stable temp` returns `-1` for `stable` and near **300 seconds** for `temp`: this is the **field TTL**, independent of the key deadline.
- After roughly 30 seconds, when the key expires, **both `stable` and `temp` vanish**, even though `temp` had ~270 seconds left on its own deadline.

If you remove the key TTL with `PERSIST` before it expires, `temp`'s own expiration remains active:

```redis
PERSIST lab:hfe:dual
TTL lab:hfe:dual
HTTL lab:hfe:dual FIELDS 2 stable temp
```

`TTL` becomes `-1`, yet `HTTL` still shows `temp` counting down. **`PERSIST key` differs from `HPERSIST key FIELDS ...`**: the former removes only the **key** expiration, while the latter removes only the **selected fields'** expiration.

### Modeling Effective Lifetime

When both layers carry deadlines, you can think of it as:

```text
time a field ceases to be accessible
  = earlier of:
    1) Hash key expiration;
    2) field's own expiration.

If either layer has no TTL, treat that layer's limit as unbounded.
```

This is a model for **design and testing**, not a guarantee a key survives until that exact instant: `DEL`/`HDEL`, eviction, failover, or overwrites can still remove data earlier.

## 6. What Happens When the Last Field Expires?

Redis does not keep an empty Hash. An expired field is treated as non-existent; if it was the last remaining field, the Hash key itself is removed.

```redis
DEL lab:hfe:single
HSET lab:hfe:single otp "999999"
HEXPIRE lab:hfe:single 2 FIELDS 1 otp
HTTL lab:hfe:single FIELDS 1 otp
```

After waiting more than 2 seconds:

```redis
HGET lab:hfe:single otp
HEXISTS lab:hfe:single otp
HLEN lab:hfe:single
EXISTS lab:hfe:single
TTL lab:hfe:single
```

Expected results: `HGET` nil, `HEXISTS` = 0, `HLEN` = 0, `EXISTS` = 0, `TTL` = `-2`. At this point it is not just a "missing field"—**no Hash key exists**.

Commands like `HGETALL`, `HLEN`, and `HSCAN` generally observe only live fields. Because expiration happens continuously during operation, tests should not assert rigid field counts while short TTLs are ticking.

## 7. NX, XX, GT, LT Conditions at the Field Level

Like key-level `EXPIRE`, `HEXPIRE` supports conditional options applied **per field**:

| Option | Meaning when setting field TTL |
| --- | --- |
| `NX` | Set expiration only if the field **currently has no** expiration |
| `XX` | Set expiration only if the field **already has** an expiration |
| `GT` | Set only if the new expiration is **later than** the current one |
| `LT` | Set only if the new expiration is **earlier than** the current one |

Specify at most **one** condition per command. A field with no expiration is treated as having **infinite** expiration when evaluating `GT`/`LT`: hence `GT` will not set a finite TTL on a permanent field, whereas `LT` can.

```redis
DEL lab:hfe:conditional
HSET lab:hfe:conditional a "A" b "B"
HEXPIRE lab:hfe:conditional 90 NX FIELDS 1 a
HEXPIRE lab:hfe:conditional 120 NX FIELDS 1 a
HEXPIRE lab:hfe:conditional 120 GT FIELDS 1 a
HEXPIRE lab:hfe:conditional 30 LT FIELDS 1 a
HEXPIRE lab:hfe:conditional 30 GT FIELDS 1 b
HTTL lab:hfe:conditional FIELDS 2 a b
```

Run promptly, the deadline commands return `[1]`, `[0]`, `[1]`, `[1]`, `[0]` respectively. Field `a` has about 30 seconds left; field `b` still has no expiration (`-1`). This demonstrates that unsatisfied conditions **leave existing TTL unchanged**.

Calling `HEXPIRE key 0 FIELDS 1 field` on an existing field deletes the field immediately and returns `[2]`. Likewise, `HEXPIREAT` with a past timestamp triggers immediate deletion; there is no observable "negative TTL." Avoid mixing clock units: Unix timestamps in **seconds** differ from timestamps in **milliseconds**.

## 8. Which Hash Operations Preserve or Clear Field TTL?

A common design mistake is overlooking that **updating a field can clear its field TTL**, while **key TTL** stays intact. Distinguish carefully:

| Operation | Typical effect on **field TTL** | Effect on **key TTL** |
| --- | --- | --- |
| `HGET`, `HMGET`, `HGETALL`, `HEXISTS` | Read-only, does not renew field TTL | Does not renew key TTL |
| `HSET` overwriting an existing field | **Clears field TTL of the overwritten field** | Preserves existing key TTL |
| `HDEL` field | Removes field and its expiration | If other fields remain, key TTL is not reset |
| `HINCRBY`/`HINCRBYFLOAT` updating field value | In-place mutation, typically **preserves existing field TTL** | Preserves key TTL |
| `HEXPIRE` | Sets/updates expiration of specified fields | Does not set or extend key TTL |
| `HPERSIST` | **Removes field TTL** of specified fields | Does not remove key TTL |
| `EXPIRE` key | Does not set per-field expirations | Sets/updates whole-key TTL |
| `PERSIST` key | Does not remove per-field TTLs | **Removes whole-key TTL** |
| `DEL`/`UNLINK` key | Removes all fields and metadata | Deletes key |

**Verifying the HSET overwrite case:**

```redis
DEL lab:hfe:overwrite
HSET lab:hfe:overwrite otp "111111" attempts "0"
HEXPIRE lab:hfe:overwrite 120 FIELDS 2 otp attempts
HTTL lab:hfe:overwrite FIELDS 2 otp attempts
HSET lab:hfe:overwrite otp "222222"
HINCRBY lab:hfe:overwrite attempts 1
HTTL lab:hfe:overwrite FIELDS 2 otp attempts
```

Final expectation: `otp` had its value replaced by `HSET` so it **no longer has a field TTL** (`-1`); `attempts` retains its ~120s expiration after `HINCRBY`. This is why you must never assume "once a TTL is set, all later updates preserve it."

In Redis 8.0+, use `HSETEX ... KEEPTTL` when you need to **overwrite a field while preserving its existing expiration**, or `HSETEX ... EX seconds` to attach a fresh expiration atomically in the same command. Redis 7.4 lacks `HSETEX`, so design atomic writes carefully rather than blindly issuing `HSET` followed by `HEXPIRE` under contention.

## 9. Redis 8.0: HGETEX and HSETEX Combine Operations

Redis 8.0 introduced two very handy commands when applications need to **read or write while adjusting field TTLs**.

### 9.1. HSETEX — Write Fields and Set Expirations Together

```text
HSETEX key [FNX | FXX]
  [EX seconds | PX milliseconds | EXAT timestamp | PXAT timestamp | KEEPTTL]
  FIELDS numfields field value [field value ...]
```

Example:

```redis
DEL lab:hfe:v8:set
HSETEX lab:hfe:v8:set EX 60 FIELDS 2 code "123456" state "pending"
HTTL lab:hfe:v8:set FIELDS 2 code state
HSETEX lab:hfe:v8:set KEEPTTL FIELDS 1 code "654321"
HTTL lab:hfe:v8:set FIELDS 1 code
```

The first command writes two fields with TTLs near 60 seconds. The second updates `code` using `KEEPTTL` to keep the remaining expiration. `FNX` writes only if **none** of the specified fields exist; `FXX` writes only if **all** specified fields already exist. `FNX` and `FXX` are mutually exclusive. `EX`, `PX`, `EXAT`, `PXAT`, and `KEEPTTL` are also mutually exclusive.

`HSETEX` returns `1` if the entire field group was written, or `0` if skipped due to conditions. **Do not confuse this with the count of newly added fields** returned by standard `HSET`.

### 9.2. HGETEX — Read Fields and Refresh/Clear Per-Field Expiration

```text
HGETEX key [EX seconds | PX milliseconds | EXAT timestamp | PXAT timestamp | PERSIST]
  FIELDS numfields field [field ...]
```

Example:

```redis
HSETEX lab:hfe:v8:session EX 120 FIELDS 2 access "allowed" last_action "view"
HGETEX lab:hfe:v8:session EX 120 FIELDS 1 access
HTTL lab:hfe:v8:session FIELDS 2 access last_action
HGETEX lab:hfe:v8:session PERSIST FIELDS 1 last_action
HTTL lab:hfe:v8:session FIELDS 2 access last_action
```

`HGETEX ... EX 120` reads the value and **refreshes the expiration of the read field** in one command; `PERSIST` removes expiration from the specified field. The `PERSIST` option here is **inside HGETEX**, distinct from the top-level `PERSIST key` command. Unmentioned fields are not extended by commands touching other fields.

**Business boundary note:** sliding expiration fits active sessions, yet should not extend indefinitely when policy also demands an absolute maximum lifetime. For caches, frequent reads do not mean stale data can live forever. And if the key itself has a shorter TTL, `HGETEX` extending a field will not stop the whole key from expiring.

## 10. Designing Applications Without Hash Field Expiration

Redis 7.2 and older **only have key-level TTL** for Hashes. Running `HSET user:7 a x b y` and `EXPIRE user:7 60` does not give each field its own TTL; after 60 seconds, **the whole Hash disappears**.

If you must support a server without HFE, consider three approaches:

| Design | Approach | Pros | Trade-offs |
| --- | --- | --- | --- |
| **Split into String keys** | `SET user:7:otp 123456 EX 60`, `SET user:7:name An` | Independent TTLs, broad version compatibility | More keys, RAM overhead, multi-key access |
| **Hash + timestamp in value** | `HSET user:7 otp "123456" otp_expire_at "..."` | Data grouped under one key | Application must check expiry and clean up; risk of races or reading expired values |
| **Hash + cleanup index** | Track deadlines in Sorted Set / cleanup job | Supports batch/retention control | Extra infrastructure, requires reconciliation and error handling |

Splitting into String keys is straightforward when **explicit, independent lifetimes** are needed and field counts are modest:

```redis
SET lab:legacy:user:7:otp "123456" EX 60
SET lab:legacy:user:7:name "An"
TTL lab:legacy:user:7:otp
TTL lab:legacy:user:7:name
```

Result: OTP has a ticking TTL, while name has no TTL (`-1`), though they are **two separate keys**. In Redis Cluster, these keys may land in different slots, preventing arbitrary multi-key transactions; if atomic multi-key updates are required, adjust the data model or use appropriate hash tags.

**Do not simulate HFE by simply calling `EXPIRE` on the Hash**: that deletes the entire Hash at expiration, not one field. Likewise, even when Redis 7.4 provides HFE, adopting it requires a migration plan and client compatibility verification before altering production layouts.

## 11. Java Integration: Checking Capabilities and Handling Replies

When building Java APIs with **Jedis**, **Lettuce**, or **Spring Data Redis**, check all three layers:

1. Which commands the server supports (`INFO server`, `COMMAND INFO`).
2. Whether the client version exposes typed methods or requires a raw command interface.
3. Whether the Redis user has ACL permission for those operations.

Illustrative **Jedis** example with HFE support (the library version must provide the methods below):

```java
import redis.clients.jedis.JedisPooled;
import java.util.List;
import java.util.Map;

public class HashFieldExpiryDemo {
    public static void main(String[] args) {
        String key = "lab:hfe:java:7";
        try (JedisPooled redis = new JedisPooled("127.0.0.1", 6379)) {
            redis.del(key);
            redis.hset(key, Map.of("nickname", "An", "otp", "123456"));

            // Redis >= 7.4; Jedis client must support these APIs.
            List<Long> changed = redis.hexpire(key, 60, "otp");
            List<Long> fieldTtl = redis.httl(key, "nickname", "otp");

            System.out.println(changed);  // typically [1]
            System.out.println(fieldTtl); // [-1, x] with x around 60
            System.out.println(redis.ttl(key)); // -1: key has no TTL
            redis.del(key);
        }
    }
}
```

This runs when compatible dependencies and a Redis server at `127.0.0.1:6379` are present; it **does not install Jedis or start Redis automatically**. Method signatures or return types may vary across Java/SDK versions; `Map.of` also requires Java 9+. With Lettuce, sync or async APIs can be used as needed. If the server does not support `HEXPIRE`, **upgrading the client alone will not make it work**.

When integrating into services:

- Do not let stray `HSET` calls wipe out field TTLs that the design relies on. Use an explicit write API, or `HSETEX ... KEEPTTL` on Redis 8.0+.
- Process result arrays by **exact field position**, distinguishing `-1`/`-2` and unmet-condition codes.
- Do not run separate `HSET` → `HEXPIRE` calls assuming there are no races when multiple Java instances write concurrently.
- Test behavior across replica/failover, timeouts, disconnects, and cache misses; field TTL does not replace data recovery processes.
- Avoid storing plaintext unprotected verification codes or secret tokens on shared Redis instances; enforce ACLs, network isolation, and TLS per security policy.

## 12. Isolated Lab: Field-Level and Key-Level Operations

The commands below are **exercises for learners to run**, not actions executed while authoring documentation. Use only a dedicated practice Redis instance. With Docker, you can run a Redis 8.0 container without exposing ports to the host:

```bash
docker pull redis:8.0
docker run --name redis-hfe-lab --rm -d redis:8.0
docker exec redis-hfe-lab redis-cli PING
docker exec -it redis-hfe-lab redis-cli
```

After the last command, you are inside interactive `redis-cli` in the container. The container uses `--rm` and mounts no shared volumes; never connect directly to production Redis. If that container name already exists, verify ownership before stopping it; never remove someone else's container.

### Lab A — Distinguishing Key-Level and Field-Level TTL

```redis
DEL lab:hfe:lab:two-level
HSET lab:hfe:lab:two-level name "An" code "135790" login_count "4"
HEXPIRE lab:hfe:lab:two-level 120 FIELDS 1 code
TTL lab:hfe:lab:two-level
HTTL lab:hfe:lab:two-level FIELDS 3 name code login_count
EXPIRE lab:hfe:lab:two-level 30
TTL lab:hfe:lab:two-level
HTTL lab:hfe:lab:two-level FIELDS 1 code
```

Explain why the first `TTL` is `-1`, `HTTL code` starts near 120, and after `EXPIRE` the whole key only has ~30 seconds left. **Do not wait for the key to expire expecting `code` to survive another 90 seconds.**

### Lab B — HPERSIST and PERSIST Are Different

```redis
HPERSIST lab:hfe:lab:two-level FIELDS 1 code
HTTL lab:hfe:lab:two-level FIELDS 1 code
TTL lab:hfe:lab:two-level
PERSIST lab:hfe:lab:two-level
TTL lab:hfe:lab:two-level
```

Continue **before the key's 30 seconds elapse**. `HPERSIST` removes `code`'s TTL without removing the key's TTL; `PERSIST` removes the key's TTL without modifying individual field TTL states. Because we already removed the field TTL earlier, `HTTL code` here is `-1`. To demonstrate independence in the opposite direction, re-apply a field TTL **after** `HPERSIST`, then run `PERSIST` and `HTTL`.

### Lab C — Overwriting Fields and Keeping TTL with HSETEX

```redis
DEL lab:hfe:lab:overwrite
HSET lab:hfe:lab:overwrite code "111111" retries "0"
HEXPIRE lab:hfe:lab:overwrite 120 FIELDS 2 code retries
HSET lab:hfe:lab:overwrite code "222222"
HINCRBY lab:hfe:lab:overwrite retries 1
HTTL lab:hfe:lab:overwrite FIELDS 2 code retries
HSETEX lab:hfe:lab:overwrite EX 60 FIELDS 1 code "333333"
HSETEX lab:hfe:lab:overwrite KEEPTTL FIELDS 1 code "444444"
HTTL lab:hfe:lab:overwrite FIELDS 2 code retries
```

Observe that `code` loses its expiration after `HSET`, whereas `retries` keeps its expiration after `HINCRBY`. Next, `HSETEX EX 60` sets a new expiration and `HSETEX KEEPTTL` preserves `code`'s remaining expiration. The last two commands require **Redis 8.0+**.

### Lab D — Cleaning Up Only Lab Keys

```redis
UNLINK lab:hfe:probe lab:hfe:course:42 lab:hfe:dual lab:hfe:single lab:hfe:conditional lab:hfe:overwrite lab:hfe:v8:set lab:hfe:v8:session lab:hfe:lab:two-level lab:hfe:lab:overwrite lab:hfe:java:7 lab:legacy:user:7:otp lab:legacy:user:7:name
```

`UNLINK` deletes only the named keys. Never use `FLUSHDB`/`FLUSHALL` on a shared Redis instance. Exit `redis-cli` with `exit`, and stop the lab container with `docker stop redis-hfe-lab` on the host terminal.

## 13. Performance, Consistency, and Troubleshooting

### 13.1. Why HFE Is Not a Free Optimization

Every expiring field requires Redis to store additional timing metadata and manage expired-field eviction. HFE can reduce the number of **separate keys** needed, yet it does not always consume less RAM or run faster than alternative models. Most multi-field expiration commands have cost proportional to the number of specified fields; large Hashes, rapidly churning field counts, and frequent `HGETALL` calls can increase CPU, bandwidth, and latency.

Redis handles expired fields internally, yet **never rely on the exact instant physical RAM is reclaimed** as a business timer. When counting active fields, rely on Redis query behavior and test on your deployed version. For high-reliability data, evaluate persistence/backups and recovery requirements rather than assuming TTL protects data.

### 13.2. Common Errors

| Symptom | Common cause | Diagnosis |
| --- | --- | --- |
| `ERR unknown command 'HEXPIRE'` | Server older than 7.4 or unsupported product | Check `INFO server` and `COMMAND INFO HEXPIRE` |
| Redis 7.4 fails `HSETEX` | `HSETEX` was added in 8.0 | Upgrade both server/client or coordinate `HSET` + `HEXPIRE` appropriately |
| `TTL key` returns `-1` while `HTTL field` is positive | Key has no expiry, field has expiry | Expected behavior, not a bug |
| `HTTL field` returns `-1` after write | `HSET` overwrote and cleared field TTL, or field never had one | Inspect write paths; use `HSETEX` where appropriate |
| `HTTL field` returns `-2` | Field missing, expired, or deleted | Check `HEXISTS`, `HGET`, key state |
| Many fields disappear simultaneously | **Key-level** TTL expired or key was deleted | Inspect `TTL key`, `EXPIRE`, `DEL` paths |
| Only one field disappeared | Field expired or was removed via `HDEL` | Check HFE settings and write/delete operations |
| `HEXPIRE` returns `[0]` | Condition `NX`/`XX`/`GT`/`LT` not satisfied | Check `HTTL` before and after; verify deadline |
| Hash command reports `WRONGTYPE` | Key currently holds a non-Hash type | Run `TYPE key`; fix key-naming design |
| Java SDK lacks `httl` method | Client lacks API support or is an older version | Check dependencies, compatibility, or raw commands if supported |
| Fields lost after server crash | Persistence/replication/recovery misaligned with requirements | Check RDB/AOF, failover, backups; TTL is not durability |

### 13.3. Metrics Worth Monitoring

For Hashes using field expiration, monitor **live field count**, key memory usage, read/write latency, cache hit/miss ratios, abnormal field TTL changes, and load spikes when many keys/fields expire together. Useful lab inspection commands:

```redis
TYPE lab:hfe:lab:two-level
HLEN lab:hfe:lab:two-level
HGETALL lab:hfe:lab:two-level
MEMORY USAGE lab:hfe:lab:two-level
INFO memory
INFO stats
```

`MEMORY USAGE` estimates the memory of one key, not total server overhead. `HGETALL` returns every field, so exercise caution on very large Hashes; `HSCAN` traverses incrementally instead of pulling everything into one reply. `SLOWLOG` excludes network transfer time, and Redis Cluster still partitions **by key**: all fields of a Hash share the same key/slot, so a hot Hash concentrates load on a single shard.

## 14. Comprehension Self-Check

1. How do Redis 7.2 and 7.4 differ regarding **Hash field** TTL? Which commands tell you whether the connected server supports it?
2. Given Hash `user:7` where `name` has no TTL and `otp` has a 120s field TTL: does `TTL user:7` returning `-1` contradict `HTTL user:7 FIELDS 1 otp`?
3. If the key has 20s left and field `otp` has 100s left, will the field still exist after 20s? Why or why not?
4. At what levels do `HPERSIST hash FIELDS 1 otp` and `PERSIST hash` differ?
5. When the last field of a Hash expires, what values will `EXISTS hash` and `HLEN hash` have?
6. What does `HEXPIRE hash 30 NX FIELDS 1 field` returning `[0]` indicate? How do `-2` and `2` differ?
7. Why can `HSET` strip a field's TTL, whereas `HINCRBY` typically preserves it?
8. In Redis 8.0, how does `HSETEX ... KEEPTTL` differ from `HSETEX ... EX 60`?
9. Why is calling `EXPIRE user:7 60` not a substitute for HFE on Redis 7.2?
10. What should a Java service do if the server supports `HEXPIRE` but the current SDK version lacks a typed method for it?

**Takeaway:** **Hash key** TTL and **individual Hash field** TTL are two separate layers. `EXPIRE`/`TTL`/`PERSIST` operate at the **key level**; `HEXPIRE`/`HTTL`/`HPERSIST` (Redis 7.4+) operate at the **field level**; `HSETEX`/`HGETEX` (Redis 8.0+) combine values with field-TTL management. When a key expires, **all fields vanish with it** regardless of how much time remained on individual fields. Always verify server/client versions, understand overwrite behavior, plan recovery strategies, and measure operational costs before adopting HFE in production.

### Official References

- [Redis hashes — Field expiration](https://redis.io/docs/latest/data-types/hashes/): command catalog, supported versions, and per-field TTL examples.
- [HEXPIRE](https://redis.io/docs/latest/commands/hexpire/), [HTTL](https://redis.io/docs/latest/commands/httl/), [HPERSIST](https://redis.io/docs/latest/commands/hpersist/): syntax, return codes, and conditional options.
- [HSETEX](https://redis.io/docs/latest/commands/hsetex/) and [HGETEX](https://redis.io/docs/latest/commands/hgetex/): additions introduced in Redis 8.0.
