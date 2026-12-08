# SETBIT, GETBIT, and BITCOUNT in Redis Bitmaps

## 1. Problem Statement and Objectives

Suppose an online learning platform needs to record **which users completed a lesson on a given day**. One option is storing user IDs in a Redis Set and counting them with `SCARD`. However, if every user already has a **contiguous, non-negative, and stable integer ID**, you can allocate **one bit per user**: bit `1` means completed, and bit `0` means not marked yet. Each bit takes only one-eighth of a byte, making this approach especially attractive when the ID space is wide, not overly sparse, and only requires a yes/no state.

Redis supports bit operations directly on **String** values without introducing a separate Bitmap data type. The three core commands in this lesson are:

- `SETBIT`: sets a bit at a given position and returns the **previous value** of that bit.
- `GETBIT`: reads a bit at a specified position.
- `BITCOUNT`: counts the number of bits equal to `1` across the entire String or within a range.

Within the Redis module, these complement Strings, Sets, Sorted Sets, TTL, key design, and Java clients. Bitmaps can be useful for feature flags, daily active tracking, completion status, indexed ID sets, and fast counts; however, they **do not automatically replace** Redis Sets, HyperLogLog, databases, or analytical systems when requirements differ.

After this lesson, you will be able to:

1. Explain how a **bit offset** maps to a byte index and a bit position within that byte.
2. Write `SETBIT`, `GETBIT`, and `BITCOUNT` commands accurately, and understand responses on new keys, missing keys, and wrong-type keys.
3. Read **BYTE** and **BIT** ranges, inclusive boundaries, and negative offset handling correctly.
4. Design collision-free user ID → offset mappings while controlling size and TTL.
5. Distinguish atomic bit operations from business transactions, idempotency, and durability.
6. Use Java/Jedis to mark and count bits while recognizing memory and latency risks.

## 2. A Redis Bitmap Is Actually a String

A bitmap in Redis is a **Redis String containing a sequence of bytes**, where the application interprets each bit of that byte sequence as a Boolean flag. Consequently:

- `TYPE bitmap-key` returns `string`, **not `bitmap`**.
- `STRLEN bitmap-key` returns the number of **bytes** currently stored.
- `GETBIT` and `SETBIT` operate on the bits of the String.
- `BITCOUNT` counts the `1` bits inside the String's bytes.
- `GET` may return binary bytes containing non-printable characters; avoid inspecting a bitmap in a terminal as ordinary text.

One byte holds 8 bits, so `N` contiguous bits require roughly `ceil(N/8)` bytes of raw payload, excluding Redis metadata and allocator overhead. For instance, one million flags require about **125,000 bytes**, roughly **122 KiB** of payload when offsets 0 through 999,999 are used.

This is the **theoretical payload size**, not the exact RAM reported by `MEMORY USAGE`. Redis also tracks keys, objects, allocator blocks, and other internal structures.

### 2.1. Bit Numbering Inside a Byte

Redis numbers offsets from **0**, starting at the **most significant bit (MSB) of the first byte**. After offset 7 comes the most significant bit of the second byte, which is offset 8.

| Offset | Byte index | Bit within byte | Hex mask |
|---:|---:|---|---|
| 0 | 0 | Bit 7 (MSB) | `0x80` |
| 1 | 0 | Bit 6 | `0x40` |
| 2 | 0 | Bit 5 | `0x20` |
| 3 | 0 | Bit 4 | `0x10` |
| 4 | 0 | Bit 3 | `0x08` |
| 5 | 0 | Bit 2 | `0x04` |
| 6 | 0 | Bit 1 | `0x02` |
| 7 | 0 | Bit 0 (LSB) | `0x01` |
| 8 | 1 | Bit 7 (MSB) | `0x80` |
| 15 | 1 | Bit 0 (LSB) | `0x01` |

Programmatic formulas:

~~~text
byteIndex = floor(offset / 8)
bitIndexInByte = 7 - (offset % 8)
bitMask = 1 << bitIndexInByte
~~~

For example, when bits at offsets `0`, `7`, and `8` are 1, the byte sequence is:

~~~text
                     byte 0                  byte 1
Offset:        0 1 2 3 4 5 6 7         8 9 10 11 12 13 14 15
Bits:          1 0 0 0 0 0 0 1         1 0  0  0  0  0  0  0
Hex:                 0x81                        0x80
~~~

This detail matters when Java needs to inspect raw bytes directly, exchange bitmaps with another system, or use `BITFIELD`. Never assume offset 0 is the least significant bit of the first byte.

### 2.2. Diagram of a Bitmap Operation

~~~mermaid
flowchart LR
    A["Application has integer ID"] --> B["Validate ID domain and offset"]
    B --> C["SETBIT key offset 1"]
    C --> D[("Redis String holding bitmap")]
    E["GETBIT key offset"] --> D
    F["BITCOUNT key"] --> D
    D --> G["Bit state and count of 1 bits"]
~~~

Redis stores bytes, **not the business mapping** from offset 42 to user `u42`. Key names, offset ranges, time units, and decoding rules must be agreed upon by producers and consumers.

## 3. SETBIT — Setting a Bit and Receiving the Old Value

### 3.1. Syntax

~~~redis
SETBIT key offset value
~~~

Where:

- `key`: name of the Redis String used as a bitmap.
- `offset`: non-negative bit position, starting at 0.
- `value`: only accepts `0` or `1`.
- Return value: the **value prior to modification** of the bit at that offset, either `0` or `1`.

If the key does not exist yet, Redis treats the initial bit region as all `0`s. The first `SETBIT` creates a String long enough to hold the specified offset, zero-filling the bits in between.

### 3.2. Practicing the First Three Bits

On a dedicated learning Redis instance, run:

~~~redis
DEL app:lab:bitmap:flags
SETBIT app:lab:bitmap:flags 0 1
SETBIT app:lab:bitmap:flags 7 1
SETBIT app:lab:bitmap:flags 8 1
GETBIT app:lab:bitmap:flags 0
GETBIT app:lab:bitmap:flags 7
GETBIT app:lab:bitmap:flags 8
STRLEN app:lab:bitmap:flags
BITCOUNT app:lab:bitmap:flags
TYPE app:lab:bitmap:flags
~~~

Expected output when starting from a nonexistent key:

| Command | Typical return | Explanation |
|---|---|---|
| `SETBIT ... 0 1` | `0` | Old bit at offset 0 was 0 |
| `SETBIT ... 7 1` | `0` | Old bit at offset 7 was 0 |
| `SETBIT ... 8 1` | `0` | Old bit at offset 8 was 0 |
| `GETBIT ... 0` | `1` | Bit is set |
| `GETBIT ... 7` | `1` | Bit is set |
| `GETBIT ... 8` | `1` | Bit is set |
| `STRLEN` | `2` | Offset 8 requires two bytes |
| `BITCOUNT` | `3` | Three bits are equal to 1 |
| `TYPE` | `string` | Bitmap resides in a Redis String |

The `DEL` output may be 0 or 1 depending on whether the key existed before the experiment.

### 3.3. SETBIT Returns the Old Bit, Not "Succeeded"

Try running again:

~~~redis
SETBIT app:lab:bitmap:flags 0 1
GETBIT app:lab:bitmap:flags 0
BITCOUNT app:lab:bitmap:flags
~~~

`SETBIT ... 0 1` returns **1** because that bit was already 1 before the call; `BITCOUNT` stays 3. Redis does not create another "completion record" when setting the same bit again.

If you clear a bit:

~~~redis
SETBIT app:lab:bitmap:flags 7 0
GETBIT app:lab:bitmap:flags 7
BITCOUNT app:lab:bitmap:flags
~~~

`SETBIT ... 7 0` returns **1** (the old value), `GETBIT` returns 0, and the number of set bits drops to 2. Setting the same offset to 0 again will return the old value 0.

**Distinguish clearly:** with `SADD`, the return value reflects the number of newly added members; with `SETBIT`, the return value reflects the **old bit**. A return value of 0 does not mean the command failed.

### 3.4. SETBIT Zero-Fills Gaps

Suppose the key does not exist:

~~~redis
DEL app:lab:bitmap:sparse
SETBIT app:lab:bitmap:sparse 80 1
STRLEN app:lab:bitmap:sparse
BITCOUNT app:lab:bitmap:sparse
GETBIT app:lab:bitmap:sparse 79
~~~

Offset 80 lies in byte index 10, so the String has **11 bytes**. Only one bit is set, so `BITCOUNT` is 1; the bits before offset 80 default to 0.

This exact behavior creates a design trap: Redis Bitmaps are **not automatically sparse structures**. If an application directly uses a huge ID as an offset, Redis must expand the String to cover from offset 0 up to that ID, even when only a single flag is turned on.

## 4. GETBIT — Checking a Flag at an Offset

### 4.1. Syntax and Missing Keys

~~~redis
GETBIT key offset
~~~

`GETBIT` returns `0` or `1` at the offset without mutating data. If the key **does not exist**, or the offset exceeds the stored String length, Redis returns `0`.

~~~redis
GETBIT app:lab:bitmap:flags 0
GETBIT app:lab:bitmap:flags 1
GETBIT app:lab:bitmap:flags 1000
GETBIT app:lab:bitmap:key-does-not-exist 0
~~~

Given the state after Section 3.3, the expected values are `1`, `0`, `0`, and `0` respectively. Reading offset 1000 does not lengthen the String.

### 4.2. GETBIT = 0 Does Not Guarantee "Entity Has Status False"

If `GETBIT key 42` returns 0, it could mean:

1. The key has never been created.
2. The key exists, but bit 42 has not been set.
3. Bit 42 was once 1, then reset to 0.
4. The bitmap key expired via TTL or was deleted.
5. The application is reading the wrong namespace, date, or offset.

If business logic must distinguish "no data yet" from "confirmed incomplete", **a single Boolean bit cannot represent three states**. You may need a metadata key, a separate state in your database, or multiple bits representing states under an explicit contract.

For example, a user without an account must not be treated as "existing and incomplete" simply because `GETBIT` returns 0. Verify user existence from an authoritative data source.

### 4.3. GETBIT and Byte Order

Suppose a Redis String stores the ASCII character `A`, which has hex value `0x41` and binary `01000001`. Running on this String key:

~~~redis
SET app:lab:bitmap:ascii A
GETBIT app:lab:bitmap:ascii 0
GETBIT app:lab:bitmap:ascii 1
GETBIT app:lab:bitmap:ascii 7
BITCOUNT app:lab:bitmap:ascii
~~~

The results are `0`, `1`, `1`, and `2` respectively. This example proves that bit commands operate on the **raw bytes of a Redis String**, even when that String holds text.

Even though Redis permits this, **do not mix purposes**: a key used as a bitmap must not simultaneously store JSON or regular text. Overwriting it with `SET key "hello"` wipes out all previous membership bits.

## 5. BITCOUNT — Counting Bits Equal to 1

### 5.1. Counting the Entire String

Simplest syntax:

~~~redis
BITCOUNT key
~~~

This counts the total number of bits equal to `1` across the bytes of the String. If the key does not exist, it returns `0`. If the key exists with no `1` bits, it also returns `0`.

Example:

~~~redis
DEL app:lab:bitmap:count
SETBIT app:lab:bitmap:count 0 1
SETBIT app:lab:bitmap:count 7 1
SETBIT app:lab:bitmap:count 8 1
BITCOUNT app:lab:bitmap:count
~~~

The result is `3`. `BITCOUNT` does not count how many `SETBIT` calls occurred, nor does it count bytes; it counts **how many bits are turned on**.

If you want to know how many payload bytes a key uses, use `STRLEN`; if you want Redis's estimated RAM usage for the key, use `MEMORY USAGE`.

### 5.2. Counting Over a Byte Range (Default)

Common syntax:

~~~redis
BITCOUNT key start end
~~~

By default, `start` and `end` specify **BYTE positions**, 0-based and **inclusive at both ends**. The range `0 0` means **the first byte only**, not the first bit only.

With the key from Section 5.1:

~~~text
Byte 0: 10000001 = 0x81  → 2 bits equal to 1
Byte 1: 10000000 = 0x80  → 1 bit equal to 1
~~~

Commands:

~~~redis
BITCOUNT app:lab:bitmap:count 0 0
BITCOUNT app:lab:bitmap:count 1 1
BITCOUNT app:lab:bitmap:count 0 1
BITCOUNT app:lab:bitmap:count 0 -1
~~~

The results are **2**, **1**, **3**, and **3** respectively. In BYTE mode, `-1` refers to the last byte; thus `0 -1` spans the entire current String value.

This is the most common pitfall: calling `BITCOUNT key 0 7` intending to count **the first eight bits**, when the command in default mode actually counts **the first eight bytes**. Always verify the offset unit.

### 5.3. Counting Over a Bit Range on Redis Supporting BIT Mode

Since Redis **7.0**, `BITCOUNT` syntax supports choosing the `BYTE` or `BIT` unit:

~~~redis
BITCOUNT key start end BYTE
BITCOUNT key start end BIT
~~~

`BYTE` behaves like the default; `BIT` interprets `start` and `end` as **bit offsets**, still 0-based and inclusive at both ends.

With the data from Section 5.1:

~~~redis
BITCOUNT app:lab:bitmap:count 0 7 BIT
BITCOUNT app:lab:bitmap:count 8 15 BIT
BITCOUNT app:lab:bitmap:count 7 8 BIT
BITCOUNT app:lab:bitmap:count 0 0 BIT
~~~

Results:

| Bit range | Result | Explanation |
|---|---:|---|
| `0 7 BIT` | 2 | The entire first byte has two 1 bits |
| `8 15 BIT` | 1 | The second byte has one 1 bit |
| `7 8 BIT` | 2 | The two bits at the end of byte 0 and start of byte 1 are both 1 |
| `0 0 BIT` | 1 | Only the very first bit |

If your Redis server runs an older version **without BIT unit support**, do not call `BITCOUNT ... BIT` assuming the server understands it. Instead, use byte ranges to count whole bytes and handle boundary bits in the application; always verify against the deployed version.

### 5.4. Negative Offsets, Out-of-Bounds Ranges, and Boundaries

In BYTE mode, negative offsets count from the **end of the String**: `-1` is the last byte, `-2` is the second-to-last byte. In BIT mode, the unit is **bits**. Clearly distinguish the two units before writing time-window logic.

With a 2-byte bitmap:

~~~redis
BITCOUNT app:lab:bitmap:count -1 -1 BYTE
BITCOUNT app:lab:bitmap:count -1 -1 BIT
~~~

- The first command counts the last byte, returning **1**.
- The second counts only the very last bit at offset 15, which is 0, returning **0**.

Ranges falling completely outside the actual bit/byte bounds return 0; ranges partially overlapping the String count only the existing portion. When designing an API "from position A to B", explicitly **validate `A ≤ B`, range bounds, and units** so invalid input is not confused with absent data.

Do not pass negative offsets to `SETBIT` or `GETBIT`: those two commands require **non-negative offsets**. Negative offsets here are a feature of range-selection parameters in `BITCOUNT`.

### 5.5. BITCOUNT on Arbitrary String Data

`BITCOUNT` can count 1 bits in any Redis String. For ASCII `A` (`0x41`), `BITCOUNT` returns 2, not "the number of `'1'` characters". If the value is JSON text, the 1-bit count returned by `BITCOUNT` carries no business meaning unless your application explicitly defines one.

**BITCOUNT does not count words, Unicode characters, Set members, or written bytes.**

## 6. Comparison Table of the Three Commands

| Command | Target | Returns | When key does not exist | Typical complexity |
|---|---|---|---|---|
| `SETBIT key offset 0/1` | One bit | **Old bit** (0/1) | Treats old value as 0; may create new key | O(1) without large expansion; expansion allocation has cost |
| `GETBIT key offset` | One bit | Current bit (0/1) | 0; does not create key | O(1) |
| `BITCOUNT key` | Entire String | Count of 1 bits | 0 | O(N) by number of bytes inspected |
| `BITCOUNT key start end` | **Byte** range | Count of 1 bits in range | 0 | O(N) over the range |
| `BITCOUNT key start end BIT` | **Bit** range (Redis 7.0+) | Count of 1 bits in range | 0 | Depends on bytes covering the range |

In the table, `N` is the number of bytes in the scanned range; actual cost also depends on version, environment, network overhead, and other concurrent work.

### 6.1. Do Not Confuse BITCOUNT with BITPOS

`BITCOUNT` counts 1 bits. If you need to find **the first position of a 0 or 1 bit** within a range, Redis provides `BITPOS` with its own syntax and boundary rules. If you need to combine multiple bitmaps with AND/OR/XOR/NOT, Redis provides `BITOP`. These are related commands, but they solve different problems from the three commands in this lesson.

### 6.2. Bitmaps vs. BITFIELD

`BITFIELD` and `BITFIELD_RO` read and write integer fields made of **multiple consecutive bits** using formats like `u8` and `i16`, rather than using a single bit as a Boolean. Bitmaps with `SETBIT`/`GETBIT` are the simpler choice when each slot only holds 0/1. Do not mix both models on the same key without a clear bit-allocation map and data versioning.

## 7. Designing Offset Mappings: The Key to Correctness

### 7.1. Each User Must Map Stably to One Offset

Suppose each account has a `numericUserId` contiguous from 0:

~~~text
key    = "activity:2026-11-29"
offset = numericUserId
bit 1  = user was active on that day
bit 0  = user has not been marked active
~~~

Upon successful login, the application calls:

~~~redis
SETBIT app:lab:activity:day-1 42 1
GETBIT app:lab:activity:day-1 42
BITCOUNT app:lab:activity:day-1
~~~

`BITCOUNT` equals the number of **distinct IDs with bit 1** in that day's bitmap, provided **every user ID maps one-to-one to an offset**, offsets are not reused for other users, and data has not been erroneously deleted or reset.

Do not use phone numbers, emails, UUIDs, or arbitrary hashed IDs directly as offsets. If you compute `hash(UUID) modulo N`, **two users can collide on the same bit**, making membership and counts inaccurate. To use an exact bitmap with UUIDs, you need a collision-free, stable UUID → integer mapping layer whose lifecycle you protect.

### 7.2. Large Offsets Inflate Memory Even with Few 1 Bits

An uncompressed bitmap has an approximate payload size of:

\[
\text{bytes} = \left\lfloor \frac{\text{maxOffset}}{8} \right\rfloor + 1
\]

where `maxOffset` is the highest offset ever **written** via `SETBIT`, assuming offset ≥ 0.

| Highest written offset | Minimum bytes required | Notes |
|---:|---:|---|
| 7 | 1 | First eight flags |
| 999 | 125 | One thousand flags |
| 999,999 | 125,000 | About 122 KiB payload |
| 99,999,999 | 12,500,000 | About 11.9 MiB payload |
| 999,999,999 | 125,000,000 | About 119.2 MiB payload |

Even if you set **a single bit** at offset 999,999,999, Redis still has to store roughly 125 MB of String bytes if the operation is allowed. This differs from a Redis Set holding one member, which does not allocate a contiguous region reaching up to that large ID.

**Never pass unvalidated user-supplied offsets** into `SETBIT`. Validate that offsets are non-negative, fall inside the valid ID domain, and stay within the key's resource budget.

### 7.3. Offset Limits and String Size

In common Redis versions, String-backed Bitmaps have a maximum size typically described as **512 MiB** per String, corresponding to the traditional maximum bit offset of `2^32 - 1`. Actual limits can also depend on version, configuration, and server resources. Do not design right up to the theoretical ceiling.

A single `SETBIT` at a very large offset on a small key can force Redis to **allocate and zero-initialize many bytes**. That cost can spike latency and impact other clients, even though the command's nominal complexity is near O(1) once the String is already large enough.

If the ID space is huge and sparse, consider a Redis Set, a dedicated sparse structure, partitioning bitmaps into segments by ID range, or a database index. If partitioning a bitmap into segments, define clearly:

~~~text
segment = floor(userId / segmentSize)
offset  = userId % segmentSize
key     = "activity:<day>:segment:<segment>"
~~~

This is an **application-designed convention**; `BITCOUNT` on one segment does not give the total across all segments. You must manage key count, TTLs, aggregation, and Redis Cluster boundaries.

## 8. Atomicity and the Unique User Counting Problem

### 8.1. SETBIT Is Atomic on a Single Bit

A `SETBIT key offset 1` call updates the bit and returns the **previous bit** in the same Redis command. When two clients concurrently try to set **the same unset bit**, one command sees the old value `0` and the later command sees the old value `1` (according to the order Redis executes them).

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: SETBIT activity 42 1
    R-->>A: 0 (old bit)
    B->>R: SETBIT activity 42 1
    R-->>B: 1 (old bit)
    Note over R: Bit 42 is 1 despite two requests
~~~

If the execution order reverses, which client gets 0 or 1 swaps accordingly; what is guaranteed is that **there are never two bit 42s** and each command observes one consistent state before updating.

This can be used to detect "first activity of the day": `oldBit == 0` means that before this call, the bit was not set in the current bitmap. It does not prove the user has **never** been active if the key was previously deleted or expired.

### 8.2. Idempotency of Bitmap State Does Not Equal Exactly-Once

Sending `SETBIT key 42 1` multiple times still leaves bit 42 at 1. Thus, updating the **bit state** to on is idempotent.

However, if the application executes:

~~~text
SETBIT activity 42 1
If oldBit == 0:
    send +1 reward email
~~~

and the client times out after Redis updated the bit but before the application received the response, a retry will see `oldBit == 1`. The reward action could be **missed**; or in a different design, processed twice. An atomic bit does not create a distributed transaction across Redis and email, databases, payments, or event systems.

For events requiring guaranteed processing and auditability, use event IDs, an authoritative data store, outbox/inbox patterns, or proper deduplication. A Redis Bitmap can serve as an **index or cache**, not a replacement for business transaction workflows.

### 8.3. GETBIT Followed by SETBIT Is Not Atomic as a Transaction

If code runs:

~~~text
if GETBIT(key, id) == 0:
    SETBIT(key, id, 1)
    incrementCountInAnotherKey()
~~~

two clients can both see `GETBIT == 0` and both increment the counter unintentionally. When you only need to mark first occurrence, **using the return value of `SETBIT` directly** eliminates the read-then-write race on that bit.

However, if you want to both set a bit and update **another counter key** within a single Redis transaction, you need a short Lua script or properly structured transaction; Redis Cluster requires the involved keys to share the same hash slot. Running `BITCOUNT` after every write can also be expensive on long bitmaps.

## 9. TTL, Persistence, and Daily Data

### 9.1. TTL Is Per Key, Not Per Bit

~~~redis
DEL app:lab:bitmap:temporary
SETBIT app:lab:bitmap:temporary 10 1
EXPIRE app:lab:bitmap:temporary 300
TTL app:lab:bitmap:temporary
SETBIT app:lab:bitmap:temporary 11 1
TTL app:lab:bitmap:temporary
~~~

On an existing bitmap String with an expiration, `SETBIT` modifies the bit **without clearing or extending the key's TTL**. When the key expires, the entire bitmap disappears; individual bits do not expire independently.

If the application calls `SETBIT` again after expiration, Redis creates a brand-new String **with no TTL**. You must ensure TTL assignment rules on fresh key creation.

### 9.2. Two Commands SETBIT + EXPIRE Have a Failure Window

~~~redis
SETBIT app:lab:bitmap:temporary 10 1
EXPIRE app:lab:bitmap:temporary 300
~~~

Running these as two separate commands leaves a window where Redis processes `SETBIT` and the client dies before `EXPIRE`, leaving the key alive indefinitely. Pipelining two commands close together **does not make them an atomic transaction**.

If your requirement mandates "create/mark and set expiration together", use a script or transaction to set the TTL atomically. Decide explicitly between a **fixed TTL** (not refreshed on every mark) and a **sliding TTL** (intentionally extended).

Example Lua script illustrating only the logic of **setting a TTL on a new key that has no expiration yet**:

~~~lua
-- KEYS[1] = bitmap key name
-- ARGV[1] = offset (non-negative integer already validated by application)
-- ARGV[2] = time-to-live in seconds, e.g. 86400
local old = redis.call('SETBIT', KEYS[1], tonumber(ARGV[1]), 1)
if redis.call('TTL', KEYS[1]) == -1 then
  redis.call('EXPIRE', KEYS[1], tonumber(ARGV[2]))
end
return old
~~~

This script shows how to combine Redis operations into one atomic execution, **not a one-size-fits-all TTL policy**. If the key already has a TTL, the script does not refresh it. If the key is recreated after expiration, the deadline starts from recreation time, which may extend past the business's intended end-of-day cutoff. For daily data, compute an **absolute expiration timestamp** from a trusted clock with a clear retention policy, rather than blindly adding 86,400 seconds on every request.

### 9.3. Daily Bitmaps Must Define a Timezone

A key such as `activity:2026-11-29` does not specify its timezone. If a user accesses the system at 23:59 UTC while another service uses Vietnam time, the two producers may write to **different daily keys**.

Define explicitly:

- Is the day determined by **UTC**, a company timezone, or each user's local timezone?
- When does a day start and end? How is daylight saving time handled if applicable?
- How long is retention after that day, and are late writes permitted?
- If a late event arrives after TTL expiration, may the system recreate the key, or must it route to the source data store?

If daily active user numbers need auditing or recomputation, store raw events in an appropriate system; the Redis Bitmap serves as a fast-query result or marker set.

### 9.4. Persistence and Replication Do Not Guarantee Zero Data Loss

Redis supports RDB, AOF, replication, and failover according to configuration. Because a bitmap is a String, it participates in those mechanisms like any other String key. Still, a successful `SETBIT` response does not guarantee permanent durability across every failure mode.

If bitmap data is an unrecoverable source of truth, design durability, backups, access control, and recovery for actual requirements. For caches, wiping and rebuilding after an outage may be acceptable; for auditable metrics, retain the source events.

## 10. Java/Jedis: Setting, Reading, and Counting Bits

Example using Jedis and a learning Redis instance at `127.0.0.1:6379`. API signatures may vary across library versions; the snippet below shows typical Jedis overloads.

~~~java
import redis.clients.jedis.Jedis;

public class BitmapAttendanceDemo {
    private static final String KEY = "app:lab:bitmap:java-attendance";
    private static final long MAX_OFFSET = 1_000_000L;

    static long checkedOffset(long numericUserId) {
        if (numericUserId < 0 || numericUserId > MAX_OFFSET) {
            throw new IllegalArgumentException("User ID outside bitmap domain");
        }
        return numericUserId;
    }

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.del(KEY); // Clean up test key only.

            long userA = checkedOffset(42);
            long userB = checkedOffset(99);

            Boolean previousA = jedis.setbit(KEY, userA, true);
            Boolean previousB = jedis.setbit(KEY, userB, true);
            Boolean previousAgain = jedis.setbit(KEY, userA, true);

            Boolean isAActive = jedis.getbit(KEY, userA);
            Boolean isMissing = jedis.getbit(KEY, checkedOffset(100));
            Long activeCount = jedis.bitcount(KEY);

            System.out.println("A before write: " + previousA);         // false
            System.out.println("B before write: " + previousB);         // false
            System.out.println("A on repeat write: " + previousAgain);  // true
            System.out.println("A current: " + isAActive);              // true
            System.out.println("User 100: " + isMissing);               // false
            System.out.println("Count of 1 bits: " + activeCount);      // 2

            jedis.del(KEY);
        }
    }
}
~~~

Key takeaways:

1. `setbit` typically returns a `Boolean` representing the **old bit**, not a "request succeeded" flag. Other client versions may use different return types; check your API docs.
2. `getbit` only reads the flag and neither creates the key nor extends the String.
3. `bitcount` counts all 1 bits in the String and does not automatically exclude IDs deleted from the database.
4. Before passing an offset from a request, authorize the user, map the ID, and **enforce valid offset bounds**.
5. In production, use connection pooling, timeouts, ACL/TLS, and well-designed retries; unauthenticated loopback Redis is only for permitted local/lab environments.

### 10.1. Mapping String IDs to Offsets: Avoid Arbitrary Modulo Hashing

Suppose a service has `userId = "550e8400-e29b-41d4-a716-446655440000"`. Do not do this:

~~~java
long offset = Math.abs(userId.hashCode()) % 1_000_000L;
~~~

and treat the result as a unique mapping. Two users can land on the same offset, sharing a bit and causing false marks or undercounting. `Math.abs` on the minimum negative integer also has a well-known edge case if mishandled.

Instead, use a unique system-managed **dense ID** that is never reused during the bitmap's lifecycle, or choose a Redis Set if no stable mapping exists. For sensitive identity data, keep key/offset exposure minimal and enforce data access policies.

### 10.2. Counting by Byte vs. by Bit in Java

If Java needs to count **only a specific bit range**, `BITCOUNT key start end BIT` is an option when Redis supports the `BIT` unit (Redis 7.0+). Check the overloads in your Jedis version or invoke via the appropriate command API. Never assume `bitcount(key, start, end)` uses bit units; many legacy APIs use **byte offsets**.

For example, with bits set at 0, 7, and 8:

~~~text
BITCOUNT key 0 0       -> 2 (first byte)
BITCOUNT key 0 7 BIT   -> 2 (first 8 bits)
BITCOUNT key 7 8 BIT   -> 2 (two bits across byte boundary)
~~~

To avoid cross-language confusion, name variables `startBit`/`endBit` or `startByte`/`endByte` rather than generic `start`/`end`.

## 11. Comparing Bitmap, Set, Sorted Set, and HyperLogLog

| Requirement | Bitmap | Redis Set | Sorted Set | HyperLogLog |
|---|---|---|---|---|
| Exact ID membership | Yes if offset mapping is **collision-free** | Yes by member bytes | Yes by member | Does not support exact membership checks |
| Count distinct marked IDs | `BITCOUNT` | `SCARD` | `ZCARD` | `PFCOUNT`, **approximate** |
| IDs are random UUIDs | Needs mapping layer to offsets | Native | Native | Suitable if only approximate cardinality is needed |
| Ordering or score | No | No | Yes | No |
| Per-element expiration | Not directly | Not directly | Can store expiry in score and clean up | No |
| Wide, sparse ID space | Can waste massive RAM | Usually better suited | Good if scores are needed | Useful for approximate counting |
| Compact, dense ID space | Potentially very memory-efficient | Easy to use, but per-member overhead | Score/ordering overhead | Memory-efficient if list retrieval isn't needed |
| Retrieve list of IDs | Must scan 1 bits per design | `SMEMBERS`/`SSCAN` | `ZRANGE`/`ZSCAN` | No |

**Choose Bitmap when** the offset domain is bounded, setting/checking single bits is the primary operation, and `BITCOUNT` scaling with bitmap length is acceptable.

**Choose Set when** IDs do not map cleanly to compact integers, exact member sets are needed, or set intersections/unions/differences by ID are required.

**Choose Sorted Set when** you need scores, ordering, activity timestamps, deadlines, or range queries.

**Choose HyperLogLog when** you only need to estimate distinct ID counts on large streams, tolerate minor error, and do not need exact member lookups.

## 12. Performance Monitoring and Common Pitfalls

### 12.1. Cost of BITCOUNT

`GETBIT` and `SETBIT` touch a single offset. By contrast, `BITCOUNT` inspects all bytes in the counted range. On a bitmap of hundreds of MB, calling `BITCOUNT` repeatedly on the request path can increase CPU load and latency for other clients, even though the response is just a single integer.

To optimize:

- Do not call `BITCOUNT` after **every** `SETBIT` merely to update a UI counter.
- Aggregate or sync totals in batches when eventual consistency is acceptable.
- If real-time exact counts across concurrent writers are required, design **atomic** updates to the bitmap and companion counter, accounting for retries and Redis Cluster.
- Bound bitmap size and measure p95/p99 latency under realistic load.
- Partition bitmaps into segments to shorten scan ranges, weighing the extra aggregation and multi-key overhead.

### 12.2. Inspection Commands

~~~redis
TYPE app:lab:bitmap:flags
STRLEN app:lab:bitmap:flags
BITCOUNT app:lab:bitmap:flags
TTL app:lab:bitmap:flags
MEMORY USAGE app:lab:bitmap:flags
INFO memory
INFO commandstats
SLOWLOG GET 10
~~~

- `TYPE` verifies whether the key is a String.
- `STRLEN` returns byte length; `MEMORY USAGE` estimates the RAM Redis allocates for the key.
- `BITCOUNT` returns the count of 1 bits, not event count.
- `INFO`/`SLOWLOG` assist load investigation when operators have appropriate ACL permissions.
- `SLOWLOG` records server-side command execution time, excluding pool wait time or network latency in the Java client.

### 12.3. Common Pitfalls Table

| Symptom | Possible cause | How to check |
|---|---|---|
| `GETBIT` returns 0 though user "was active" | Wrong daily key, wrong offset, expired TTL, bit reset | Check namespace, timezone, ID mapping, and key existence |
| `BITCOUNT` is smaller than actual user count | ID collision, lost data, reused offset, unrecorded events | Cross-check mapping and source of truth |
| `BITCOUNT` is larger than expected | Writes at invalid offsets, stale data, key reused for wrong purpose | Check prefix, offsets, reset procedure |
| `SETBIT` returns 1 and app treats as failure | Misinterpreting return value as success flag | `1` is the **old bit**; inspect with `GETBIT` |
| `BITCOUNT key 0 0` returns 2 instead of 1 | Counting **bytes**, not bits | Use `BIT` unit if server version supports it |
| `BITCOUNT ... BIT` throws syntax error | Redis too old or lacks `BIT` unit support | Check server version and available syntax |
| `WRONGTYPE` | Key holds Hash, Set, or another non-String type | `TYPE key` and verify data contract |
| `SETBIT` at high offset causes spike in latency/RAM | String expanded and zero-filled | Reject out-of-range offsets; check `STRLEN`/`MEMORY USAGE` |
| Bitmap expires via TTL and reappears without TTL | `SETBIT` recreated the key without expiration | Enforce atomic key creation + TTL rules |
| Client reading String sees garbled bytes | Bitmap is not UTF-8 text | Use `GETBIT` or binary API; avoid printing raw binary |
| Two requests process the same event | Business flow lacks idempotency/transactions | Use event IDs and an authoritative write source |

## 13. Practice Exercises

Run on a learning Redis instance using the `app:lab:bitmap:` prefix, and delete your exercise keys when done. Never send large user-supplied offsets to production Redis for testing.

### Exercise 1 — Confirming MSB Position and Byte Size

~~~redis
DEL app:lab:bitmap:exercise-a
SETBIT app:lab:bitmap:exercise-a 0 1
SETBIT app:lab:bitmap:exercise-a 7 1
SETBIT app:lab:bitmap:exercise-a 8 1
GETBIT app:lab:bitmap:exercise-a 0
GETBIT app:lab:bitmap:exercise-a 7
GETBIT app:lab:bitmap:exercise-a 8
STRLEN app:lab:bitmap:exercise-a
BITCOUNT app:lab:bitmap:exercise-a
~~~

**Task:** write the first two bytes in binary and hex; explain why `STRLEN` returns 2 while `BITCOUNT` returns 3. Sketch positions 0, 7, and 8 across the two bytes.

### Exercise 2 — Distinguishing Old Bit vs. New Bit

~~~redis
SETBIT app:lab:bitmap:exercise-a 0 1
SETBIT app:lab:bitmap:exercise-a 7 0
GETBIT app:lab:bitmap:exercise-a 7
BITCOUNT app:lab:bitmap:exercise-a
~~~

**Task:** explain what `SETBIT ... 0 1` returns when the bit is already set, what `SETBIT ... 7 0` returns when the old bit is 1, and why neither is an error code.

### Exercise 3 — Testing BYTE and BIT Counting Ranges

Prepare initial data with bits 0, 7, and 8 equal to 1, then run:

~~~redis
BITCOUNT app:lab:bitmap:exercise-a 0 0
BITCOUNT app:lab:bitmap:exercise-a 1 1
BITCOUNT app:lab:bitmap:exercise-a 0 -1
BITCOUNT app:lab:bitmap:exercise-a 0 7 BIT
BITCOUNT app:lab:bitmap:exercise-a 7 8 BIT
~~~

**Task:** compare the results, especially `0 0` in BYTE mode vs. `0 7 BIT`. Remember to reset the key or re-enable bit 7 if you already ran Exercise 2. If your Redis version is older and does not support `BIT`, note the version limitation.

### Exercise 4 — Designing Daily Active Users

Suppose a system has user IDs 0 to 500,000 and needs unique active user counts in UTC:

- Define a key naming pattern with date and a TTL policy.
- Write commands to set user 42's bit, read user 42's state, and count active users.
- Explain why retrying the same `SETBIT ... 42 1` does not increase `BITCOUNT`.
- Describe how to prevent bugs when different services use different timezones or day boundaries.
- Calculate the maximum payload size if writes can reach offset 500,000.

### Exercise 5 — When Is a Bitmap Unsuitable?

Users have random UUIDs, and only about 10,000 are active per day with no mapping from UUID to compact integers. Compare Bitmap, Redis Set, and HyperLogLog across: exact membership checks, approximate unique counts only, memory usage, and ability to retrieve the list of IDs.

**Task:** explain why using `hash(uuid) % 1_000_000` cannot guarantee exact membership.

### Exercise 6 — Race Condition in a Reward Points System

Two concurrent requests mark a user as having completed a lesson and want to grant a one-time reward:

~~~text
Request A: GETBIT == 0
Request B: GETBIT == 0
Request A: SETBIT = 1, grant reward
Request B: SETBIT = 1, grant reward
~~~

Analyze this read-then-write bug. Try replacing it with `SETBIT` and checking the returned old bit; then explain why you still need a separate transaction/idempotency process for crediting balances or granting permissions outside Redis.

## 14. Self-Check Questions

1. Is a Redis Bitmap an independent Redis type or bit manipulation on a String?
2. Which bits in the first byte correspond to offset 0 and offset 7?
3. What do return values 0 and 1 mean for `SETBIT key 42 1`?
4. When a key does not exist, what does `GETBIT key 100` return and does it create a new String?
5. How does `BITCOUNT key` differ from `STRLEN key` in what it measures?
6. Does `BITCOUNT key 0 0` count one bit or one byte by default?
7. What syntax counts **only** the bits from offset 7 to 8 on Redis versions supporting `BIT` mode?
8. Do `BITCOUNT key -1 -1 BYTE` and `BITCOUNT key -1 -1 BIT` mean the same thing?
9. Why can setting a bit at a very large offset cause a sudden spike in RAM?
10. When can `BITCOUNT` be considered an exact unique user count, and how does a colliding ID mapping break that assumption?
11. Why can `SETBIT` be state-idempotent yet insufficient to guarantee "reward exactly once"?
12. How does a key-level TTL on a Bitmap affect all bits inside it?
13. Why can `BITCOUNT` on a huge bitmap add latency for other clients?
14. When IDs are sparse UUIDs, what advantages do Redis Set or HyperLogLog have over a Bitmap?

**Key takeaway:** `SETBIT` **sets a bit and returns the old bit**, `GETBIT` **reads a bit**, and `BITCOUNT` **counts 1 bits**. Bitmaps are effective when you have a stable, collision-free, and size-bounded offset mapping. Always distinguish **bits from bytes**, **unset flags from nonexistent data**, **single-command atomicity from business transactions**, and **key-level TTL from individual entity lifecycles**.
