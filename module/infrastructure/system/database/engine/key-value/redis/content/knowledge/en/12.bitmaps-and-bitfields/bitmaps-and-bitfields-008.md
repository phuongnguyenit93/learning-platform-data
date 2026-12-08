# Activity Tracking, Feature Flags, and Daily Statistics with Redis Bitmaps and Bitfields

In a multi-user platform, we frequently need to answer: **How many accounts were active today?** Which users logged in? Is an experimental feature enabled for a given account? How many actions occurred of each type? Redis supports these workloads through **Bitmaps** and **Bitfields**, two ways of leveraging bits inside a String value instead of storing an independent record for every event.

This lesson belongs to the **Bitmaps and Bitfields** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`, connecting to key design, TTL, caching, Java clients, and Redis performance diagnostics. It focuses on three practical scenarios: **per-user activity tracking**, **feature-flag management**, and **daily aggregated statistics**. This is not a complete analytics warehouse; we will explicitly show both where Bitmaps excel and where Sets, Hashes, HyperLogLog, Streams, or another database are better choices.

**After this lesson, you should be able to:**

1. Explain that Bitmaps are bits inside a **Redis String**, while Bitfields read and write multi-bit groups of specified widths.
2. Design a stable, collision-free `userId → bit offset` mapping without unbounded memory allocation.
3. Use `SETBIT`/`GETBIT`/`BITCOUNT` to record activity and count **daily unique users**.
4. Use `BITOP` to find users active over one or multiple days and understand aggregation limits.
5. Use single bits or `BITFIELD` for feature flags and small counters, including overflow modes.
6. Configure retention TTLs, account for Redis Cluster, atomicity, security, and implement in Java.

## 1. What Are Bitmaps and Bitfields Actually?

Redis **does not have a standalone Bitmap data type** in the sense of `TYPE key` returning `bitmap`. A Bitmap is a way of interpreting **individual bits inside a Redis String**. Bitfields likewise operate on Strings, treating consecutive groups of bits as signed or unsigned integers.

```text
Redis key: activity:{tenant42}:2026-11-29
Redis type: string

Byte 0 (8 bits): 0 0 0 1 0 0 0 1
Bit offset:      0 1 2 3 4 5 6 7

Offset 3 = 1  -> account with index 3 was active
Offset 7 = 1  -> account with index 7 was active
Other offsets = 0
```

Bit positions are numbered starting at **0**, left to right in the first byte's bit representation: offset `0` is the **most significant bit** of the first byte, offset `7` is the lowest bit of the first byte, and offset `8` starts the next byte.

| Tool | Meaning | Result type |
| --- | --- | --- |
| `SETBIT key offset 0/1` | Write one bit, return **old** bit | Integer `0` or `1` |
| `GETBIT key offset` | Read bit at offset | Integer `0` or `1` |
| `BITCOUNT key` | Count bits equal to 1 in String | Integer |
| `BITOP AND/OR/XOR/NOT` | Bitwise ops across Strings, write destination key | Result **byte** count |
| `BITFIELD key ...` | Read/write/increment integers packed in bits | Array of results matching subcommand order |
| `STRLEN key` | String length in **bytes** | Integer |
| `TYPE key` | Actual Redis data type | `string` if key exists |

Two core properties:

- **Per-bit efficiency:** using N contiguous bit positions requires roughly `ceil(N/8)` bytes of bit payload, excluding key and Redis memory overhead.
- **No self-contained meaning:** bit at offset 42 is meaningful only if the application knows **who/what 42 maps to**. Redis stores neither user mappings nor flag names inside a Bitmap.

## 2. Mapping Entities to Bit Offsets

Suppose the application maintains an internal mapping table:

| Business ID | Stable bit index |
| --- | ---: |
| User A | 3 |
| User B | 7 |
| User C | 11 |

When a user is active on a day, the application sets the corresponding bit to 1. **The same user must keep the same index across days** for multi-day OR/AND operations to remain meaningful.

### 2.1. Never Use Modulo Hashing for Exact Counting

**Wrong** design for exact metrics:

```text
bitIndex = hash(userId) % 1000000
```

Two distinct users can produce the same `bitIndex`; the system then counts only one user instead of two. The Bitmap degrades into a **collision-prone** filter rather than an exact unique-user counter.

Safer approaches:

- If `userId` is already a non-negative, small, relatively contiguous integer, it can be used directly after bounding the valid range.
- If IDs are sparse, huge, or UUIDs, allocate a unique, stable **dense index** per tenant or cohort.
- If stable indexes cannot be maintained or data is overly sparse, consider a **Redis Set** storing actual user IDs, or **HyperLogLog** for approximate cardinality when per-user lookup is unnecessary.

Never **reuse the index** of a deleted account while historical Bitmaps remain active: if User A and User D share an offset on different days, multi-day intersections/unions will fabricate false correlations.

### 2.2. Scoping Keys and Avoiding Identifier Leaks

A solid key convention could be:

```text
activity:{tenant42}:2026-11-29
activity:{tenant42}:2026-11-30
features:tenant42:user:3
stats:tenant42:2026-11-29
```

Where:

- `activity` identifies the data domain; dates use ISO `YYYY-MM-DD` format.
- `tenant42` is an illustrative tenant code; the app must block cross-tenant access.
- `{tenant42}` is a **Redis Cluster hash tag**, allowing keys of the same tenant to run multi-key `BITOP` (at the risk of concentrating load on one slot).
- Date-partitioned keys follow **one consistent timezone**, such as UTC, unless business logic defines local business days.

A bitmap can reveal personal access history, so even though it contains only `0`s and `1`s, treat it as sensitive data. Apply ACLs, TTLs, restricted direct reads, and retention deletion policies.

## 3. SETBIT and GETBIT: Recording Activity Idempotently

Syntax:

```text
SETBIT key offset value
GETBIT key offset
```

`value` accepts only `0` or `1`; `offset` is a non-negative bit index. Example on lab Redis:

```bash
redis-cli DEL 'activity:{tenant42}:2026-11-29'

redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 3 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 7 1
redis-cli GETBIT 'activity:{tenant42}:2026-11-29' 3
redis-cli GETBIT 'activity:{tenant42}:2026-11-29' 7
redis-cli GETBIT 'activity:{tenant42}:2026-11-29' 11
```

Results:

1. First `SETBIT ... 3 1` returns `0` because the old bit was unset.
2. First `SETBIT ... 7 1` returns `0`.
3. Both `GETBIT` calls at offsets 3 and 7 return `1`.
4. Offset 11 was never set, so `GETBIT` returns `0`.

### 3.1. SETBIT Returns the Old Bit, Not the Set-Bit Count

If User A sends multiple events on the same day:

```bash
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 3 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 3 1
```

Both calls set bit 3 to `1`, yet both return **`1`** once the bit is already set. Thus:

- Returning `0` when writing 1 → user **did not have the activity bit set prior to the command**.
- Returning `1` when writing 1 → user **already had the activity bit set**.

Because `SETBIT` atomically reads the prior state and writes the new bit on Redis, two concurrent requests targeting the same offset will not both observe `oldBit == 0` on **the same primary and uninterrupted state sequence**, assuming no intervening reset to 0.

**Never measure total request volume with `BITCOUNT`.** When a user performs 20 actions in a day, their bit remains `1`. `BITCOUNT` counts only **enabled offsets** (unique users if the index mapping is one-to-one and collision-free).

### 3.2. Clearing Bits and the Meaning of Zero

```bash
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 7 0
redis-cli GETBIT 'activity:{tenant42}:2026-11-29' 7
```

Bit 7 becomes 0. However, bit `0` does not necessarily mean "user did not log in": it can mean **not recorded yet**, **no user assigned to that index**, or **data deleted**. The app needs an index registry and an explicit rule for missing data.

For daily tracking, normally you only **set bits to 1** on activity and drop the entire key at the end of retention; avoid clearing individual bits mid-day unless business logic explicitly requires retraction or deletion.

## 4. BITCOUNT: Counting Active Users in a Day

Basic syntax:

```text
BITCOUNT key
BITCOUNT key start end [BYTE | BIT]
```

Without a range, Redis counts **all 1 bits** in the String at `key`. On our daily key example:

```bash
redis-cli DEL 'activity:{tenant42}:2026-11-29'
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 3 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 7 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 11 1
redis-cli BITCOUNT 'activity:{tenant42}:2026-11-29'
redis-cli STRLEN 'activity:{tenant42}:2026-11-29'
```

`BITCOUNT` returns **3** (three enabled indexes), while `STRLEN` returns **2 bytes** because highest offset 11 sits in the second byte. Never confuse `STRLEN` (bytes) with `BITCOUNT` (1 bits).

### 4.1. Counting by Byte or Bit Range

By default, `start`/`end` in `BITCOUNT key start end` are **byte offsets**, not bit offsets. The `BIT` option available in Redis 7.0+ lets you specify bit ranges:

```bash
# Count 1 bits in the first byte (bit offsets 0..7)
redis-cli BITCOUNT 'activity:{tenant42}:2026-11-29' 0 0

# Redis 7+: count in bit offsets 0..7
redis-cli BITCOUNT 'activity:{tenant42}:2026-11-29' 0 7 BIT

# Count entire String
redis-cli BITCOUNT 'activity:{tenant42}:2026-11-29'
```

With bits set at offsets 3, 7, and 11: the first two ranged commands return **2**, while the full count returns **3**. Ranges are **inclusive**, and negative indexes (where supported by command rules) count from the end of the String/bits accordingly.

**Cost:** full-String `BITCOUNT` scales with the byte length of the String, not the number of 1 bits. Counting a 100 MB Bitmap with only a few `1` bits still traverses the full payload. While Redis uses fast population-count implementation optimizations, it is not O(1) across large Strings.

### 4.2. DAU Statistics: When Are They Exact?

**DAU (Daily Active Users)** is the count of unique users generating at least one qualifying action in a day.

```text
UTC Date: 2026-11-29
User A (index 3): 10 logins -> bit 3 = 1
User B (index 7):  1 login  -> bit 7 = 1
User C (index 11): 4 logins -> bit 11 = 1

BITCOUNT(activity:2026-11-29) = 3 DAU
Total logins                  = 15 (not obtained from BITCOUNT)
```

DAU is "exact" with respect to events ingested into Redis only when:

- Every user has **exactly one** stable, collision-free index.
- Successful bit writes were not dropped by system/persistence failures or unexpected rejections.
- Consistent "active" criteria, timezone, tenant isolation, and retention are enforced.
- Data is not being evicted/rewritten mid-snapshot, or the application accepts point-in-time reads.

Bitmap counting does not by itself prove event-pipeline completeness; if metrics are audited for financial or legal compliance, maintain raw source events and reconciliation.

## 5. Daily Key Partitioning and Timezone Boundaries

Each day gets a separate key:

```text
activity:{tenant42}:2026-11-27
activity:{tenant42}:2026-11-28
activity:{tenant42}:2026-11-29
```

Upon receiving an event, the app derives the date:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

Instant eventTime = Instant.now();
LocalDate dateUtc = eventTime.atZone(ZoneOffset.UTC).toLocalDate();
String redisKey = "activity:{tenant42}:" + dateUtc;
```

In this snippet, `LocalDate` uses **UTC**. If the product measures "Vietnam business day", explicitly use `ZoneId.of("Asia/Ho_Chi_Minh")`; never mix default JVM timezones in one service with UTC in another. Events minutes apart around midnight can fall into different keys depending on the date rule.

### 5.1. Never Mix Event Time with Processing Time

An event occurring late at night but processed after midnight will be written to the **wrong key** if the system uses the consumer's current clock instead of the event timestamp. When reporting by *occurrence day*, use the validated event timestamp, normalize timezone, and derive the key.

Also define rules for **late events**:

1. Are backfills allowed for recent days still inside retention?
2. Can closed reporting days still have their DAU adjusted?
3. Are events outside the retention window dropped or routed to long-term storage?

Bitmaps do not resolve these policy choices automatically.

## 6. BITOP: Multi-Day User Activity Analytics

When **the same index represents the same user across all days**, you can combine daily Bitmaps using `BITOP`.

```text
BITOP AND destination key [key ...]
BITOP OR  destination key [key ...]
BITOP XOR destination key [key ...]
BITOP NOT destination key
```

The command **writes the resulting String to destination** and returns **its byte length**. That number is **not a user count**; call `BITCOUNT` on `destination` to count set bits.

Suppose three days have these bits:

| User (bit index) | Day 27 | Day 28 | Day 29 |
| --- | ---: | ---: | ---: |
| A (3) | 1 | 1 | 1 |
| B (7) | 1 | 0 | 1 |
| C (11) | 0 | 1 | 1 |
| D (15) | 0 | 0 | 1 |

From the table:

- **OR** across three days → {A, B, C, D}: users active on **at least one day**.
- **AND** across three days → {A}: users active on **all three days**.
- **XOR** across three days → {A, D}: users active on an **odd number of days** (A has 3 days, D has 1 day).

**Never interpret three-day XOR as "active on only one day".** With three inputs, a user active on all three days also produces a 1 bit in XOR.

### 6.1. Hands-On Three-Day Setup

```bash
redis-cli DEL 'activity:{tenant42}:2026-11-27' 'activity:{tenant42}:2026-11-28' 'activity:{tenant42}:2026-11-29'

# Day 27: A, B
redis-cli SETBIT 'activity:{tenant42}:2026-11-27' 3 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-27' 7 1

# Day 28: A, C
redis-cli SETBIT 'activity:{tenant42}:2026-11-28' 3 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-28' 11 1

# Day 29: A, B, C, D
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 3 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 7 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 11 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 15 1
```

Compute OR (active on at least one of the three days):

```bash
redis-cli BITOP OR 'activity:{tenant42}:union3' 'activity:{tenant42}:2026-11-27' 'activity:{tenant42}:2026-11-28' 'activity:{tenant42}:2026-11-29'
redis-cli BITCOUNT 'activity:{tenant42}:union3'
```

`BITCOUNT` is expected to return **4**. Compute AND (active on all three days):

```bash
redis-cli BITOP AND 'activity:{tenant42}:all3' 'activity:{tenant42}:2026-11-27' 'activity:{tenant42}:2026-11-28' 'activity:{tenant42}:2026-11-29'
redis-cli BITCOUNT 'activity:{tenant42}:all3'
```

`BITCOUNT` is expected to return **1**. To find users whose activity state changed between **two days**, use XOR across two Bitmaps:

```bash
redis-cli BITOP XOR 'activity:{tenant42}:changed' 'activity:{tenant42}:2026-11-27' 'activity:{tenant42}:2026-11-28'
redis-cli BITCOUNT 'activity:{tenant42}:changed'
```

The result is **2** (B and C). XOR only shows bit difference between two days, not **direction of change** (active-to-inactive vs. inactive-to-active) without inspecting individual Bitmaps.

### 6.2. Risks When Bitmaps Have Different Lengths

Daily Bitmaps often differ in length because each day's highest active index differs. In `BITOP`, Redis treats missing bytes in shorter source Strings as **0 bits**. The resulting String matches the length of the longest source (for multi-source ops).

This works when "no bit at offset" means **inactive**, provided all days use the same index registry and tenant. If user indexes get reassigned, bitwise operations silently generate bad numbers even though Redis runs cleanly.

### 6.3. BITOP Is a Write Operation

`BITOP` **overwrites** the destination key; results do not auto-refresh when source Bitmaps change. Overwriting an existing destination key **drops its old TTL**. To expire temporary results, set a new TTL, grouping atomically if a failure gap is unacceptable:

```redis
MULTI
BITOP OR activity:{tenant42}:last3 activity:{tenant42}:2026-11-27 activity:{tenant42}:2026-11-28 activity:{tenant42}:2026-11-29
EXPIRE activity:{tenant42}:last3 300
EXEC
```

Redis transactions have no SQL-style rollback; this groups commands so no other client interleaves during execution, **not** as a durability guarantee across replicas.

## 7. Feature Flags Using One Bit Per Feature

Suppose each account has one String storing feature flags:

```text
Key: features:tenant42:user:3

Offset 0 = enable new UI
Offset 1 = enable CSV export
Offset 2 = enable dashboard beta
Offset 3 = enable schedule reminders
```

Writing and reading flags:

```bash
redis-cli DEL features:tenant42:user:3
redis-cli SETBIT features:tenant42:user:3 0 1
redis-cli SETBIT features:tenant42:user:3 2 1
redis-cli GETBIT features:tenant42:user:3 0
redis-cli GETBIT features:tenant42:user:3 1
redis-cli GETBIT features:tenant42:user:3 2
redis-cli GETBIT features:tenant42:user:3 3
```

The reads return `1`, `0`, `1`, `0` respectively. Per user, Redis uses only a few bits (plus key overhead) to hold many flags.

### 7.1. Maintain an Offset Registry

Never hardcode offsets arbitrarily across services:

```text
Service A: offset 2 = new dashboard
Service B: offset 2 = export CSV
```

This is a severe semantic bug: the same bit gets interpreted as two unrelated features. Maintain a **versioned** mapping registry:

| Bit offset | Flag name | Convention | Reusable? |
| ---: | --- | --- | --- |
| 0 | `new_ui` | 1 = enabled | No while legacy data exists |
| 1 | `csv_export` | 1 = enabled | No while legacy data exists |
| 2 | `dashboard_beta` | 1 = enabled | No while legacy data exists |
| 3 | `reminder` | 1 = enabled | No while legacy data exists |

Add new features at new offsets; when retiring an old flag, run a migration plan rather than silently reusing its index.

### 7.2. Flags Do Not Replace Security Authorization

Feature flags typically control **rollouts or UI toggles**. They **do not replace authorization**: a client discovering an endpoint must never bypass server-side permission checks just because a feature flag reads 1. Enforce access control from an authoritative server source, with auditing and revocation on permission changes.

If flags are often toggled in bulk for an entire tenant, decide whether per-user Bitmaps or a shared configuration key fits better. Design keys around your dominant query direction: "which features are enabled for user X?" differs from "which users have feature X enabled?".

## 8. BITFIELD: Packing Multi-Bit Values and Small Counters

`BITFIELD` treats bit slices of a Redis String as integers:

```text
BITFIELD key [GET encoding offset |
              SET encoding offset value |
              INCRBY encoding offset increment |
              OVERFLOW WRAP|SAT|FAIL] ...
```

Where:

- `encoding` sets signedness and bit width, e.g., `u4` = **4-bit unsigned integer**, `u16` = 16-bit unsigned, `i8` = 8-bit signed.
- `offset` is measured in **bits**, optionally written `#n` for **the nth field** of that encoding width.
- `GET` reads, `SET` writes and returns the prior value, `INCRBY` increments/decrements and returns the result per overflow policy.
- `OVERFLOW` governs subsequent `SET`/`INCRBY` operations per command semantics without affecting `GET`.

### 8.1. Packing Four Flags into One Nibble (4 Bits)

```bash
redis-cli DEL lab:bitfield:flags
redis-cli BITFIELD lab:bitfield:flags SET u4 0 9
redis-cli BITFIELD lab:bitfield:flags GET u4 0
redis-cli GETBIT lab:bitfield:flags 0
redis-cli GETBIT lab:bitfield:flags 1
redis-cli GETBIT lab:bitfield:flags 2
redis-cli GETBIT lab:bitfield:flags 3
```

Number 9 in 4-bit binary is `1001`. Hence bits at offsets `0..3` are **1, 0, 0, 1** respectively. `BITFIELD ... GET` returns **an array containing the read integer** (`9` here), whereas `GETBIT` reads individual bits.

Note: `BITFIELD SET u4 0 9` **overwrites all four bits**. If separate services manage independent flags, updating individual flags with `SETBIT` is safer; never have services read four bits and write back the whole nibble, risking lost updates.

### 8.2. Multiple Counters in One String

Example daily stats key with three small counters:

```text
Key: stats:tenant42:2026-11-29

Field #0 (u16): page opens,      bits  0..15
Field #1 (u16): button clicks,   bits 16..31
Field #2 (u16): form submits,    bits 32..47
```

Operations:

```bash
redis-cli DEL stats:tenant42:2026-11-29
redis-cli BITFIELD stats:tenant42:2026-11-29 INCRBY u16 '#0' 1
redis-cli BITFIELD stats:tenant42:2026-11-29 INCRBY u16 '#1' 1
redis-cli BITFIELD stats:tenant42:2026-11-29 INCRBY u16 '#1' 1
redis-cli BITFIELD stats:tenant42:2026-11-29 INCRBY u16 '#2' 1
redis-cli BITFIELD stats:tenant42:2026-11-29 GET u16 '#0' GET u16 '#1' GET u16 '#2'
```

Final read returns **1, 2, 1**. Single quotes around `'#0'` merely prevent the shell from treating `#` as a comment; to Redis it is the field-index offset syntax.

**Warning:** `u16` only holds **0 through 65,535**. Counters that can exceed this need wider widths, explicit overflow handling, or `INCR`/`HINCRBY` on Strings/Hashes instead of tight packing.

### 8.3. Overflow: WRAP, SAT, and FAIL

`BITFIELD` defaults to `WRAP`. On `u8`, incrementing 255 by 1 wraps back to 0, corrupting metrics if unnoticed.

```bash
redis-cli DEL lab:bitfield:overflow
redis-cli BITFIELD lab:bitfield:overflow SET u8 0 255

# Saturate: do not exceed max 255.
redis-cli BITFIELD lab:bitfield:overflow OVERFLOW SAT INCRBY u8 0 1
redis-cli BITFIELD lab:bitfield:overflow GET u8 0

# Signal that increment failed because it exceeded value range.
redis-cli BITFIELD lab:bitfield:overflow OVERFLOW FAIL INCRBY u8 0 1
redis-cli BITFIELD lab:bitfield:overflow GET u8 0
```

With `SAT`, the value stays **255**. With `FAIL`, the overflowing increment skips writing and returns `null` for that operation in the reply array. `WRAP` resets counters to 0. Pick the policy matching business semantics; never enable `SAT` and assume it still records exact event counts past the cap.

### 8.4. Comparing Bitmaps and Bitfields

| Goal | Bitmap | Bitfield |
| --- | --- | --- |
| "Was user active today?" | One `0/1` bit per user | Unnecessary |
| "Does user have feature X?" | `GETBIT`/`SETBIT` by feature offset | Can pack flags, but writes need coordination |
| "How many users were active?" | `BITCOUNT` | Not built for counting user presence bits automatically |
| "How many clicks today?" | Cannot be stored in a single bit | `BITFIELD INCRBY` or `INCR`/`HINCRBY` |
| "Total active across multiple days?" | `BITOP OR` + `BITCOUNT` | Does not operate across user sets directly |

## 9. Atomicity Under Concurrent Requests

A single `SETBIT` or `BITFIELD` is **one Redis operation**; no other commands interleave mid-execution on the primary. For instance:

```text
Request A: SETBIT activity:day 3 1 -> old = 0
Request B: SETBIT activity:day 3 1 -> old = 1
```

However, **multi-command sequences** are not automatically transactions:

```text
GETBIT key 3
(client decides)
SETBIT key 3 1
```

Two clients can both read 0 and both write 1. To detect a user's first activity, rely on **`SETBIT`'s old-bit return value** instead of `GETBIT` followed by `SETBIT`. When you must update multiple Bitmaps/Bitfields consistently together, consider `MULTI`/`EXEC`, Lua scripts, or Redis Functions respecting hash-slot constraints.

### 9.1. Do Not Confuse Atomicity with Exactly-Once

`SETBIT` is idempotent on bit state: writing 1 repeatedly keeps 1. Still, after a client timeout, whether Redis received the request may be ambiguous:

- Retrying the same offset/day leaves the final bit state accurate (assuming the key has not expired and mapping is unchanged).
- If also incrementing an event counter via `INCRBY`/`BITFIELD INCRBY`, blind retries can **double-count**.
- Failover or persistence behavior can lose or replay writes; keep a durable event log when auditability is required.

For daily analytics, separate **unique user presence** from **event counts**, and deduplicate by event ID when business rules need exactly-once semantics.

## 10. Configuring TTL and Daily Statistics Lifecycle

To keep a day's activity for 30 days, set an expiration on the **daily key**—Redis does not parse dates out of key names:

```bash
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 3 1
redis-cli EXPIRE 'activity:{tenant42}:2026-11-29' 2592000
redis-cli TTL 'activity:{tenant42}:2026-11-29'
```

`2592000` seconds = **30 × 24 hours**, yet calling `EXPIRE` after **every** user event creates a **sliding expiration**, rather than fixed retention anchored to the statistics date.

### 10.1. Choosing an Absolute Expiration Per Day

A more consistent pattern is:

```text
eventDate = UTC date of event
expiresAt = 00:00 UTC of day after retention ends
SETBIT activity:{tenant42}:eventDate userIndex 1
EXPIREAT activity:{tenant42}:eventDate expiresAtEpochSeconds
```

`EXPIREAT` takes a **Unix timestamp in seconds**. For daily keys, compute expiration from **the data's calendar date**, not the processing time of a late event. Filter out events past the retention window before creating keys; otherwise a key with a past deadline disappears immediately.

Separate `SETBIT` and `EXPIREAT` commands still leave a failure gap. To write the bit and attach the deadline **atomically**, use a Lua script (only on authorized keys):

```lua
-- KEYS[1]: daily Bitmap key
-- ARGV[1]: bitIndex (bounds-checked in application)
-- ARGV[2]: expiresAtEpochSeconds (future UTC deadline)
local oldBit = redis.call('SETBIT', KEYS[1], tonumber(ARGV[1]), 1)
local currentTtl = redis.call('TTL', KEYS[1])
if currentTtl == -1 then
    redis.call('EXPIREAT', KEYS[1], tonumber(ARGV[2]))
end
return oldBit
```

This script preserves any existing deadline and attaches a deadline if none is set. **It assumes** a missing TTL means the key is newly created or needs repair; if your app intentionally keeps non-expiring keys there, refine the design. The script does not handle out-of-window events, key-name collisions, or external rollbacks.

### 10.2. Should Feature Flags Have TTLs?

Not every flag should expire automatically. A rollout flag may stay until explicitly changed, whereas a temporary experiment flag needs an end deadline. Define clearly:

- Does the flag scope to **account** or **tenant**?
- When the key or bit is absent, does default mean `0` or must the authoritative store be queried?
- On rollout rollback, is `SETBIT ... 0` sufficient or must keys be deleted and rebuilt?
- Must old flag data be purged for privacy requests or account closure?

Do not pack **multiple flags with independent expiration times** into one key's TTL unless your application manages separate per-flag metadata or uses another structure.

## 11. Size, Sparsity, and Offset Bounds

Bitmaps shine when IDs map to a **relatively contiguous** index range. The payload bytes needed up to offset N are roughly:

\[
\operatorname{bytes} = \left\lfloor \frac{N}{8} \right\rfloor + 1
\]

Examples:

| Highest offset | Minimum String size | Notes |
| ---: | ---: | --- |
| 7 | 1 byte | First 8 bits |
| 11 | 2 bytes | 12 positions covered |
| 999 | 125 bytes | 1,000 positions |
| 999,999 | 125,000 bytes (~122 KiB) | ~1 million user indexes |
| 99,999,999 | 12,500,000 bytes (~11.9 MiB) | 100 million positions |

This covers **String payload** only, excluding key metadata, allocator, replication, persistence, and extra Bitmaps created by `BITOP`. Over 30 days, multiply by `tenants × days × daily size`.

### 11.1. One Huge Offset Can Allocate Massive Memory

```bash
# DO NOT run this illustrative line in production:
# SETBIT activity:key 4000000000 1
```

Setting a distant bit forces Redis to allocate a huge String, even for a single `1` bit. Maximum offsets are also constrained by Redis's String size limit. **Never pass unvalidated user IDs directly as offsets** and never let callers pick arbitrary offsets; this creates a memory-exhaustion risk.

`SETBIT` is typically fast at existing positions, while the first write expanding a String to a distant offset can consume substantial time and RAM. Do not assume constant-time execution under all conditions.

### 11.2. Bitmaps Do Not Magically Compress Inactive Users

Bitmaps are compact per slot **only when the index range is dense**. If only 100 users are active yet the highest index is 100 million, the String still allocates roughly 12.5 MB to reach that index. In that situation, a Redis Set of 100 IDs or a probabilistic sketch is far more economical.

Bitmap keys are also ordinary Redis Strings. Issuing standard `SET` on the same key overwrites all bit data and breaks metrics; keep bitmap namespaces isolated from text/JSON keys.

## 12. When to Pick Set, Hash, HyperLogLog, or Streams Over Bitmaps

| Problem | Bitmap / Bitfield | Alternative to consider |
| --- | --- | --- |
| Exact DAU with stable dense user indexes | Very suitable | Set when indexes are too sparse or hard to manage |
| Approximate unique user counts at massive scale | Works with mapping | HyperLogLog (`PFADD`/`PFCOUNT`) for estimation without membership lookup |
| Store logged-in IDs for direct listing | Bitmap does not retain original IDs | Redis Set (`SADD`/`SMEMBERS`/`SSCAN`) |
| Feature toggle check per account | `GETBIT`/`SETBIT` fits well | Hash if flag names, metadata, or versions are needed |
| Clicks, transactions, large counters | `BITFIELD` if bit width and overflow are bounded | `INCRBY`/`HINCRBY` is simpler |
| Time-ordered event log with replay/ack | Bitmap does not preserve per-event ordering | Redis Streams |
| Long-term analytics with complex queries | Bitmaps handle simple pre-aggregation | OLAP / data warehouse or analytical DB |
| Authorization, permission change auditing | Bitmap can act as a secondary cache | Versioned primary auth store with audit logs |

**HyperLogLog does not track exact individual users**; it estimates cardinality within a statistical error bound while needing no user → dense bit index mapping and using small, bounded memory. Use it only when estimation error is acceptable.

To compute **MAU** (Monthly Active Users), never sum 30 daily DAU values because the same user may be active on multiple days. With Bitmaps sharing the same mapping, `BITOP OR` across all days in the month followed by `BITCOUNT` gives unique users active on at least one day. Still weigh the cost of `OR` and materializing the result key.

## 13. Redis Cluster, Multi-Key BITOP, and Data Consistency

`SETBIT`, `GETBIT`, and `BITCOUNT` touch **one key**. `BITOP` reads multiple source keys and writes one destination. In Redis Cluster, all keys in a multi-key command must belong to **the same hash slot**.

```text
Valid with hash tag:
  activity:{tenant42}:2026-11-27
  activity:{tenant42}:2026-11-28
  activity:{tenant42}:2026-11-29
  activity:{tenant42}:last3

Not guaranteed same slot:
  activity:tenant42:2026-11-27
  activity:tenant42:2026-11-28
```

Hash tag `{tenant42}` enables running `BITOP` within a tenant, but also pins all keys/traffic for that tenant onto **one slot**, risking a hot slot for large tenants. Evaluate load distribution and consider aggregating in the application layer instead of forcing everything into one slot.

### 13.1. Multiple Commands Do Not Form an Automatic Snapshot

When computing a report with:

```text
BITCOUNT activity:day1
BITCOUNT activity:day2
BITCOUNT activity:day3
```

the three counts reflect **three different points in time**. While users remain active, they do not form a consistent period snapshot. A single `BITOP` reads its sources within one command execution, yet a **stored** result becomes stale as soon as sources receive further writes.

Define when a day "closes", whether late events are allowed, and how reports are refreshed after late source updates.

## 14. Java Application Example with Spring Data Redis

`StringRedisTemplate` exposes basic Redis bit operations. Example using UTC daily keys and system-allocated dense offsets:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

import org.springframework.data.redis.core.StringRedisTemplate;

public final class DailyActivityTracker {
    private final StringRedisTemplate redis;

    public DailyActivityTracker(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private String key(String tenantId, LocalDate day) {
        // tenantId must be authenticated/normalized first to prevent key injection
        // and prevent callers from accessing unauthorized tenants.
        return "activity:{" + tenantId + "}:" + day;
    }

    public boolean markActive(String tenantId, LocalDate day, long index) {
        if (index < 0 || index >= 100_000_000L) {
            throw new IllegalArgumentException("Invalid dense user index");
        }

        Boolean wasActive = redis.opsForValue().setBit(
            key(tenantId, day), index, true
        );
        // false = bit was previously unset; true = already set.
        return Boolean.FALSE.equals(wasActive);
    }

    public boolean isActive(String tenantId, LocalDate day, long index) {
        if (index < 0 || index >= 100_000_000L) {
            throw new IllegalArgumentException("Invalid dense user index");
        }
        return Boolean.TRUE.equals(
            redis.opsForValue().getBit(key(tenantId, day), index)
        );
    }

    public static LocalDate dayUtc(Instant eventTime) {
        return eventTime.atZone(ZoneOffset.UTC).toLocalDate();
    }
}
```

`markActive` returns `true` when **the old bit was 0**, indicating the first activity recorded today as of that call. Inside a Redis pipeline or transaction, some APIs return `null` because results arrive later; this pattern assumes regular synchronous calls.

**Note:** the snippet above does not attach a TTL yet. In production, pair it with retention management so failed TTL assignment never leaves new keys alive forever. Never scatter bare `setBit` calls everywhere assuming expirations configure themselves.

### 14.1. Counting Bits from Java

In Spring Data Redis versions providing `RedisStringCommands.bitCount`, invoke it via `RedisCallback`:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;

public Long countActive(String tenantId, LocalDate day) {
    byte[] rawKey = key(tenantId, day).getBytes(StandardCharsets.UTF_8);
    return redis.execute((RedisCallback<Long>) connection ->
        connection.stringCommands().bitCount(rawKey)
    );
}
```

This method belongs **inside the class with the `redis` field and `key` helper from the previous example**. Place it inside that class with the required `import`s to compile. `BITCOUNT` runs on the server and returns only the count, avoiding pulling the entire bitmap String into the JVM.

With Jedis or Lettuce, call the corresponding client methods; verify serializers, return types, and API versions instead of guessing from CLI command names.

### 14.2. Feature Flags from Java

```java
private static final long FEATURE_NEW_UI = 0;
private static final long FEATURE_CSV_EXPORT = 1;

public boolean isNewUiEnabled(long userIndex) {
    String flagsKey = "features:tenant42:user:" + userIndex;
    return Boolean.TRUE.equals(
        redis.opsForValue().getBit(flagsKey, FEATURE_NEW_UI)
    );
}

public void enableCsvExport(long userIndex) {
    String flagsKey = "features:tenant42:user:" + userIndex;
    redis.opsForValue().setBit(flagsKey, FEATURE_CSV_EXPORT, true);
}
```

These are likewise methods inside the class holding `redis`. In production, encapsulate offsets in a centralized enum/registry and protect flag-write APIs with authentication and admin authorization; never let clients pass arbitrary raw offsets.

## 15. Performance and Operations

| Command | General cost | What to monitor |
| --- | --- | --- |
| `GETBIT` | O(1) bit lookup | High request rate / hot keys, network RTT |
| `SETBIT` | O(1) within existing String; costly on large String expansion | Allocation spikes, p99 latency, distant offsets |
| `BITCOUNT` | O(N) by counted String length | Key size, CPU, polling frequency |
| `BITOP` | O(N) by longest String and source count | CPU, destination memory, slot bandwidth |
| `BITFIELD` | Proportional to subcommands and accessed/expanded bytes | Field widths, overflow, concurrent updates |

For live dashboards:

- Do not call full-String `BITCOUNT` **every time** a user loads a page if the Bitmap is huge; cache the metric briefly, compute incrementally with care, or batch updates.
- Never run `BITOP OR` across 365 large keys per HTTP request; precompute on a schedule and refresh/invalidate properly.
- Track memory of **both** daily keys and aggregated result keys; include replication, RDB/AOF, and allocator overhead.
- Bound key cardinality across `tenant × day × metric`; millions of tiny keys also incur notable metadata overhead.

Lab diagnostics:

```bash
redis-cli STRLEN 'activity:{tenant42}:2026-11-29'
redis-cli MEMORY USAGE 'activity:{tenant42}:2026-11-29'
redis-cli BITCOUNT 'activity:{tenant42}:2026-11-29'
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

`SLOWLOG` measures server-side execution time per Redis internals, excluding network and Java deserialization overhead. Combine end-to-end latency, throughput, memory, and per-command stats to diagnose root causes accurately.

## 16. Complete, Repeatable Practice Lab

The following commands use only keys prefixed with `lab:bitmap:08:` and should be run on a **dedicated test Redis instance**, never with real user data.

### Exercise A — Recording Activity and Counting DAU

```bash
redis-cli DEL lab:bitmap:08:day1
redis-cli SETBIT lab:bitmap:08:day1 2 1
redis-cli SETBIT lab:bitmap:08:day1 5 1
redis-cli SETBIT lab:bitmap:08:day1 5 1
redis-cli SETBIT lab:bitmap:08:day1 9 1
redis-cli BITCOUNT lab:bitmap:08:day1
redis-cli GETBIT lab:bitmap:08:day1 5
redis-cli STRLEN lab:bitmap:08:day1
```

Prediction: `BITCOUNT` equals **3**, `GETBIT 5` equals **1**, and `STRLEN` equals **2 bytes**. The second `SETBIT 5 1` returns old bit `1` and does not increase unique users.

### Exercise B — OR/AND/XOR Across Two Days

```bash
redis-cli DEL lab:bitmap:08:day2
redis-cli SETBIT lab:bitmap:08:day2 2 1
redis-cli SETBIT lab:bitmap:08:day2 9 1
redis-cli SETBIT lab:bitmap:08:day2 12 1

redis-cli BITOP OR lab:bitmap:08:any lab:bitmap:08:day1 lab:bitmap:08:day2
redis-cli BITCOUNT lab:bitmap:08:any

redis-cli BITOP AND lab:bitmap:08:both lab:bitmap:08:day1 lab:bitmap:08:day2
redis-cli BITCOUNT lab:bitmap:08:both

redis-cli BITOP XOR lab:bitmap:08:changed lab:bitmap:08:day1 lab:bitmap:08:day2
redis-cli BITCOUNT lab:bitmap:08:changed
```

Prediction:

- Day 1 = {2,5,9}; Day 2 = {2,9,12}.
- OR = {2,5,9,12} → **4**.
- AND = {2,9} → **2**.
- XOR = {5,12} → **2**.

Do not compare the `BITOP` return value directly to DAU: that reply is the destination **byte count**.

### Exercise C — Per-User Feature Flags

```bash
redis-cli DEL lab:bitmap:08:flags
redis-cli SETBIT lab:bitmap:08:flags 0 1
redis-cli SETBIT lab:bitmap:08:flags 1 0
redis-cli SETBIT lab:bitmap:08:flags 2 1
redis-cli GETBIT lab:bitmap:08:flags 0
redis-cli GETBIT lab:bitmap:08:flags 1
redis-cli GETBIT lab:bitmap:08:flags 2
redis-cli BITCOUNT lab:bitmap:08:flags
```

Prediction: flags are `1, 0, 1`, and `BITCOUNT` equals **2**. Here `BITCOUNT` counts enabled flags, **not** users.

### Exercise D — BITFIELD Counters and Overflow

```bash
redis-cli DEL lab:bitmap:08:counters
redis-cli BITFIELD lab:bitmap:08:counters INCRBY u8 '#0' 1 INCRBY u8 '#1' 3
redis-cli BITFIELD lab:bitmap:08:counters GET u8 '#0' GET u8 '#1'
redis-cli BITFIELD lab:bitmap:08:counters SET u8 '#0' 255
redis-cli BITFIELD lab:bitmap:08:counters OVERFLOW SAT INCRBY u8 '#0' 1
redis-cli BITFIELD lab:bitmap:08:counters GET u8 '#0'
```

The two counters initially read **1** and **3**; after setting counter 0 to 255 and incrementing under `SAT`, it stays **255**.

### Exercise E — TTL and Completed Days

```bash
redis-cli SETBIT lab:bitmap:08:expires 5 1
redis-cli EXPIRE lab:bitmap:08:expires 60
redis-cli TTL lab:bitmap:08:expires
redis-cli SETBIT lab:bitmap:08:expires 8 1
redis-cli TTL lab:bitmap:08:expires
```

TTL keeps counting down after `SETBIT` writes a new bit; it **is not cleared** as it would be by a full-String `SET` overwrite. Discuss why calling `EXPIRE` again on every request creates a different retention policy.

## 17. Common Misconceptions

| Misconception | Fact |
| --- | --- |
| "Bitmap is an independent Redis type." | Bitmaps and Bitfields operate on **Strings** |
| "Bit 0 is the lowest bit of the first byte." | Offset 0 is the **most significant bit** of the first byte |
| "SETBIT returns the count of enabled bits." | `SETBIT` returns the **old bit** at that offset |
| "Two visits by one user raise BITCOUNT by 2." | Only one bit is set; BITCOUNT rises by at most 1 per user |
| "Hashing `userId % N` always counts uniques accurately." | Collisions cause undercounting |
| "BITCOUNT key 0 7 always means the first 8 bits." | Default `0 7` uses **bytes**; use `BIT` on supported Redis |
| "BITOP returns the number of users." | It returns the **byte length** of the result String |
| "Sum of daily DAUs equals multi-day unique users." | Same user can be active across days; use `BITOP OR` then `BITCOUNT` |
| "Three-day XOR means active on exactly one day." | XOR marks **odd day counts**, including all three days |
| "A large bitmap key only allocates memory for 1 bits." | Distant offsets allocate the entire byte span up to the offset |
| "BITOP auto-updates results when sources change." | Result is a **snapshot at `BITOP` time** and must be recomputed |
| "EXPIRE after SETBIT never races." | Two separate commands have a failure gap unless grouped atomically |
| "BITFIELD u8 increments forever." | It overflows; default is `WRAP`, alongside `SAT` and `FAIL` |
| "SETBIT alone handles authorization." | Feature flags never replace permission checks |
| "A flag key gives each bit its own TTL." | TTL applies to the **entire String key** |
| "Using any timezone for daily keys gives the same DAU." | Different day boundaries produce different statistics |
| "Bitmaps suit arbitrary random UUIDs." | Sparse indexes or mapping overhead can bloat RAM |

## 18. Review Questions and Exercises

1. If bits at offsets 3 and 11 are set on a new String, what is the minimum `STRLEN` in bytes? What is `BITCOUNT`?
2. Why can casting random UUID `userId`s directly to huge offsets cause RAM pressure? Name two alternatives.
3. One user sends 100 events in a day. Do `SETBIT` and `BITCOUNT` measure unique users or total events?
4. Given Day A = {1,2,3} and Day B = {2,3,4}, compute OR, AND, and XOR; why must you not add Day A's DAU and Day B's DAU to get two-day unique users?
5. To compute 30-day MAU with dense indexes, which operation precedes `BITCOUNT`? What performance limits must be evaluated?
6. Distinguish the return value of `BITOP OR` from the return value of `BITCOUNT` on the destination.
7. Why does `GETBIT key 5` returning 0 not prove that account index 5 is registered yet did not log in?
8. When a feature flag is removed from the product, should its bit index be immediately reused for another feature?
9. A `u8` counter is 255. How do outcomes of incrementing by 1 differ under `WRAP`, `SAT`, and `FAIL`?
10. A reporting day must follow Vietnam time; how do you use `Instant` and `ZoneId` to derive the right date?
11. How do you set a fixed deadline on a daily Bitmap without sliding the TTL on every event? What mechanism makes `SETBIT` and TTL attachment atomic?
12. In Redis Cluster, why can `BITOP` across daily keys trigger `CROSSSLOT`? How do hash tags help and what load trade-off do they introduce?
13. Under what assumptions about user mapping, ingestion, persistence, and reporting timing is bit-based DAU considered "exact"?
14. If you need every button click with its timestamp for replay, why is a single bit per user/day insufficient? Which Redis structure should you evaluate?
15. Draft a brief rollout design: 4 bit flags per user, offset registry, read/write APIs, ACLs, rollback, and preventing confusion between feature flags and authorization.

**Key takeaway:** A Bitmap in Redis is **a String accessed bit by bit**. `SETBIT` writes a bit and returns the old state, `GETBIT` reads a bit, and `BITCOUNT` counts 1 bits; with a stable, collision-free `user → offset` mapping, one key per day accurately tracks **daily unique active users**. `BITOP OR/AND/XOR` combines multiple days into a destination key without preserving the destination's old TTL. `BITFIELD` excels at packing flags or small counters, provided widths and overflow modes are controlled. Always establish clear day boundaries, retention, Redis Cluster routing, offset bounds, and data reliability before relying on these metrics in production Java systems.
