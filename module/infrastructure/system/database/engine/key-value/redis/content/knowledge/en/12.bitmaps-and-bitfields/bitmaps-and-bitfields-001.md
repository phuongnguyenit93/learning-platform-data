# Bitmaps on Strings and Choosing Bit Indexes in Redis

## 1. Why Does Redis Have Bitmaps Without a Separate `bitmap` Data Type?

Redis is a key-value database that supports Strings, Hashes, Sets, Sorted Sets, Streams, and many specialized operations. When an application needs to record a set of **yes/no** states—such as whether a user checked in today, whether an error occurred in a given minute of the day, or whether a feature is enabled for an identifier—storing a full String or a Set for each state sometimes creates unnecessary memory overhead.

**A Bitmap in Redis is a way of interpreting a Redis String as a sequence of bits.** Each bit has two states: `0` and `1`. Redis provides commands such as `SETBIT`, `GETBIT`, `BITCOUNT`, `BITPOS`, and `BITOP` to operate directly on the bits of a String value. There is no standalone Redis type named `bitmap`; `TYPE` on a bitmap key still returns `string`.

For example, instead of storing 1,000,000 Boolean values as separate keys, a bitmap with 1,000,000 bit positions requires a minimum of around **125,000 bytes of payload** (about 122 KiB) if indexed contiguously starting from 0. The actual memory used also depends on key names, metadata, memory allocation, and Redis configuration. When bit indexes are sparse or too large, the memory advantage can disappear.

**Learning objectives**

- Understand that Bitmaps are stored on Strings, 0-based offset indexing, and bit ordering within a byte.
- Operate accurately with `SETBIT`, `GETBIT`, `BITCOUNT`, `BITPOS`, and `BITOP`.
- Design a mapping from business identifiers to **stable, sufficiently small, and collision-free bit indexes**.
- Calculate size from the highest offset, and recognize allocation risks when writing a bit very far out.
- Design key namespaces by day/tenant/shard, TTL, access control, and Redis Cluster considerations.
- Distinguish single-bit bitmaps from multi-bit `BITFIELD`, and choose the appropriate data structure for Java applications.

## 2. Bitmaps Are Binary Strings: Different from Character Strings of `0` and `1`

A Redis String can hold binary data, not only UTF-8 text. With a bitmap, each physical byte holds **8 states**.

```text
One byte in a Redis String:

Bit offset:      0   1   2   3   4   5   6   7
Bit value:       1   0   0   0   0   0   0   1
                 └──────── 0x81 ─────────────┘

Next byte:
Bit offset:      8   9  10  11  12  13  14  15
Bit value:       1   0   0   0   0   0   0   0
                 └──────── 0x80 ─────────────┘
```

Redis indexes offsets starting from **0**. Within a byte, lower offsets correspond to the most significant bits first (*most significant bit first*): offset `0` is the highest bit of the first byte; offset `7` is the lowest bit; offset `8` starts at the highest bit of the second byte.

**Hands-on example:**

```redis
SETBIT lab:bitmap:layout 0 1
SETBIT lab:bitmap:layout 7 1
SETBIT lab:bitmap:layout 8 1
GETBIT lab:bitmap:layout 0
GETBIT lab:bitmap:layout 1
GETBIT lab:bitmap:layout 7
GETBIT lab:bitmap:layout 8
STRLEN lab:bitmap:layout
BITCOUNT lab:bitmap:layout
TYPE lab:bitmap:layout
```

If the key does not exist yet and there are no concurrent modifications, three bits are set at positions 0, 7, and 8. The first two bytes have binary values `10000001 10000000`; `STRLEN` returns **2 bytes**, `BITCOUNT` returns **3 bits set to 1**, and `TYPE` returns `string`.

Do not run `GET lab:bitmap:layout` and expect to read the text `1000000110000000`. `GET` returns **two binary bytes**, not 16 `0`/`1` characters. Those bytes may be non-printable or displayed as garbled characters by client tools. To inspect bits, prefer `GETBIT`, `BITCOUNT`, or an appropriate byte decoder.

### Formula for Mapping an Offset to a Byte

For a non-negative integer offset `i`:

```text
byteIndex = floor(i / 8)
bitIndexWithinByte = i % 8
bitMask = 1 << (7 - bitIndexWithinByte)
```

For example, with `i = 13`: `byteIndex = 1`, `bitIndexWithinByte = 5`, and the mask is `00000100` (`0x04`). That means offset 13 is in the second byte, not the thirteenth byte. This formula helps you cross-check when implementing bit encoding in Java, though in applications you should let Redis commands handle positioning.

## 3. `SETBIT` and `GETBIT`: Two Foundational Operations

### Setting a Bit

```redis
SETBIT key offset value
```

- `offset`: non-negative integer measured in **bits**, starting from `0`.
- `value`: only accepts `0` or `1`.
- Return value: the **previous value** of the bit at that offset, not a Boolean "write succeeded" result.

```redis
SETBIT lab:bitmap:flag 5 1
SETBIT lab:bitmap:flag 5 1
SETBIT lab:bitmap:flag 5 0
GETBIT lab:bitmap:flag 5
```

When the key is initially empty, the two `SETBIT ... 1` commands return `0` and then `1`; the command writing `0` returns `1` because that was the **old bit**. The final `GETBIT` returns `0`.

This is especially useful when recording first-time participation in an activity: a `SETBIT key userIndex 1` result of `0` indicates that immediately before the command, that position was not yet set. However, if the key never existed, it is also treated as bit `0`; the application must determine the meaning of "no data yet" on its own.

### Reading a Bit

```redis
GETBIT key offset
```

`GETBIT` returns `0` or `1`. If the key does not exist, or the offset lies beyond the allocated String, Redis treats that position as `0`. Therefore:

```redis
GETBIT lab:bitmap:not-created 500
EXISTS lab:bitmap:not-created
```

`GETBIT` can return `0` while `EXISTS` also returns `0`. **You cannot use `GETBIT = 0` to conclude that the key exists with that bit unset.** If you need to distinguish "absent data" from "false", you must design an additional state or initialization convention.

### One Atomic Command, Not a Business Transaction

Each `SETBIT` command executes atomically on the Redis server for the target key. Two clients concurrently setting bit `1` will not corrupt the byte containing that bit; the old return value can help tell which client transitioned `0 -> 1` first. However, writing to a bitmap **and** writing to SQL, emitting an event, checking permissions, or setting a TTL with another command does not automatically form an atomic transaction. If multiple steps are involved or retries could corrupt state, you must add an appropriate mechanism.

## 4. Size Calculation: Highest Offset Matters More Than Number of Set Bits

A bitmap on a String is stored according to the **byte length of the String**, not the number of positions equal to `1`. When writing a bit at a very distant offset, Redis must expand the String to reach that position; the bytes in between default to `0`.

For a new bitmap whose highest written bit is at offset `p`, the payload requires at least:

```text
lengthBytes = ceil((p + 1) / 8)
            = floor(p / 8) + 1
```

| Highest bit ever written | Minimum payload | Interpretation |
| ---: | ---: | --- |
| `7` | 1 byte | Eight positions 0–7. |
| `8` | 2 bytes | First position of the second byte. |
| `999` | 125 bytes | One thousand bit positions. |
| `999999` | 125,000 bytes (~122 KiB) | One million bit positions. |
| `999999999` | 125,000,000 bytes (~119 MiB) | One billion bit positions. |

This is the theoretical payload. `MEMORY USAGE key` may report more because Redis also has metadata and allocator overhead. **Writing `0` at a very distant new offset can still force Redis to expand the String**, even if you do not turn on any new bits. When setting a bit from `1` back to `0`, Redis also does not automatically shrink the String to reclaim trailing bytes.

Example:

```redis
SETBIT lab:bitmap:size 0 1
STRLEN lab:bitmap:size
SETBIT lab:bitmap:size 1000 0
STRLEN lab:bitmap:size
BITCOUNT lab:bitmap:size
```

Initially `STRLEN` is `1`. After writing bit 0 at offset `1000`, the String becomes **126 bytes** long while `BITCOUNT` remains `1`, because only offset 0 is set. `BITCOUNT` does not measure size or how many offsets have been written; it counts bits currently equal to 1.

### Offset Limits Do Not Equal Business Data Limits

In many common Redis versions, Strings have a default size limit of about **512 MiB**, corresponding to at most `2^32` bit positions and a maximum offset of `2^32 - 1`. Actual capabilities, error messages, and configuration limits should be verified for the specific Redis version and service in use. Even when an offset is within command limits, creating bitmaps of hundreds of MiB can trigger sudden allocations, spike latency, and affect replication, persistence, and eviction.

**Do not use large IDs directly as offsets** simply because the ID is numeric. For example, Snowflake IDs or millisecond timestamps can be in the trillions: they are not sensible bit indexes and may far exceed what the server accepts. A very sparse bitmap is not like a sparse set whose memory is proportional to member count.

## 5. Choosing the Bit Index: The Most Important Modeling Problem

A bitmap only knows **bit positions**; it does not inherently know which user or object corresponds to them. Your business model must supply a mapping function:

```text
businessEntity -> stableDenseBitIndex
```

A good design typically satisfies all of these properties simultaneously:

1. **Uniquely deterministic:** two different entities must not accidentally share the same offset within the same bitmap scope.
2. **Stable:** the same entity must receive the same offset across every bitmap that needs to be compared.
3. **Non-negative:** the offset is a non-negative integer; never use negative values or raw strings directly as offsets.
4. **Sufficiently small:** the maximum offset fits within your memory budget, not merely below Redis's technical maximum limit.
5. **Clearly scoped:** index `42` in tenant A's bitmap does not automatically mean the same person as index `42` in tenant B's bitmap.
6. **No unsafe reuse:** if an ID is reassigned to someone else in historical data, old bitmaps may be misinterpreted.

### Strategy A — Sequential IDs That Are Already Small Enough

If the system assigns `userIndex` in the range 0 to 999,999, you can use that value directly:

```redis
SETBIT attendance:2026-11-29 42 1
GETBIT attendance:2026-11-29 42
BITCOUNT attendance:2026-11-29
```

When userIndex `42` is stably assigned to one person, bit 42 represents that person's attendance status for the day. `BITCOUNT` counts the number of people with bit 1 **if the one-person/one-offset rule holds**. Writing bit 1 again does not inflate the count of people.

**Note:** taking an ID from a SQL database does not guarantee the ID starts at 0 or is small enough. If IDs have grown to 2 billion due to historical allocation, a bitmap may need around 250 MB even if only a few hundred thousand users are still active.

### Strategy B — Mapping Table from Business ID to Dense Index

When external identifiers are UUIDs, string codes, or very large numbers:

```text
externalUserId                  bitmapIndex
------------------------------------------------
"a8d3-..."                       0
"user-XYZ-001"                   1
"snowflake:..."                  2
...
```

The application manages a stable mapping in an appropriate data store, such as the primary database or a dedicated mapping table with clear allocation and recovery policies. Recording attendance must **look up the index** first, then send `SETBIT`. If the mapping is lost or mutated, the same bitmap can no longer be interpreted correctly.

Do not take `hash(userId) % N` as a "collision-free" transformation without a collision-resolution mechanism: **two different IDs can map to the same offset**. If you accept a probability of false positives, that is a probabilistic model like a Bloom filter, no longer an exact membership bitmap.

### Strategy C — Indexes for a Fixed Time Domain

If each bit represents one minute in a **UTC** day, you can choose:

```text
minuteOfDay = hourUTC * 60 + minuteUTC
0 <= minuteOfDay <= 1439
```

For example, 09:30 UTC corresponds to offset `9 * 60 + 30 = 570`:

```redis
SETBIT monitor:errors:2026-11-29 570 1
GETBIT monitor:errors:2026-11-29 570
```

A 1,440-bit bitmap requires **180 bytes of payload**. Using UTC avoids daylight saving time ambiguities in certain time zones. If the business defines a day by local time, you must normalize the date, timezone, and number of minutes per day according to local rules; do not assume every local calendar day worldwide has exactly 1,440 minutes.

## 6. Key Design and Data Lifecycle

When choosing bit indexes, you must define the **scope of the key**. A common pattern is:

```text
<application>:<domain>:<tenant-or-shard>:<period>
```

Examples:

```text
learning:attendance:tenant42:2026-11-29
monitor:error-minutes:serviceA:2026-11-29
campaign:seen:segment7:2026-w48
```

When working with multi-day data, you can use **one key per day**, with every key using the same userIndex mapping. As a result:

- `SETBIT key index 1`: records activity for the day.
- `GETBIT key index`: checks activity for the day.
- `BITCOUNT key`: counts how many indexes are set on that day.
- `BITOP AND` or `OR` across days: finds intersections/unions **if both bitmaps share the same index mapping**.
- `EXPIRE key seconds`: expires the entire day's bitmap, not individual bits.

### TTL Belongs to the Entire String, Not Individual Bits

```redis
SETBIT lab:attendance:2026-11-29 42 1
EXPIRE lab:attendance:2026-11-29 172800
TTL lab:attendance:2026-11-29
```

The TTL of 172,800 seconds here is only a **48-hour illustration**. In practice, choose retention according to business needs, reporting cutoffs, and data policy. If you need expiration at a fixed point after the end of a day, you can set an absolute deadline with `EXPIREAT`/`PEXPIREAT` on the key, computed in the right timezone.

`SETBIT` on an existing key does not automatically refresh its TTL on every write. You must design how the TTL is set when the key is created and how the deadline is maintained. Two separate commands `SETBIT` followed by `EXPIRE` also do not automatically form an atomic operation; if a failure happens between commands, the key may end up without an expiration. In production systems, consider atomic creation and TTL attachment via a transaction or script when required, or a clear key-initialization workflow. `EXPIRE key seconds NX` sets a TTL only if none exists on Redis versions supporting the `NX` option, but you still need to evaluate the atomicity of the **entire** operation sequence.

When long history is needed, do not pack all days into a single unbounded bitmap where time offsets grow forever; periodic keys bound String length and make retention policies easy to enforce.

## 7. Counting Bits and Finding Positions: `BITCOUNT` and `BITPOS`

### `BITCOUNT` Counts Bits Equal to 1

```redis
SETBIT lab:bitmap:count 0 1
SETBIT lab:bitmap:count 7 1
SETBIT lab:bitmap:count 8 1
BITCOUNT lab:bitmap:count
```

The result is `3`. `BITCOUNT` does not count how many times `SETBIT` was called; repeating `SETBIT` at an already-set offset does not increase the count of 1 bits.

You can request a count over a range:

```redis
BITCOUNT lab:bitmap:count 0 1
```

Without a unit option, `BITCOUNT`'s `start` and `end` are **byte indexes**, inclusive at both ends. In the example, byte 0 and byte 1 contain all three bits, so the result is still `3`. Since Redis 7.0, the syntax allows specifying `BYTE` or `BIT` as the unit:

```redis
BITCOUNT lab:bitmap:count 0 7 BIT
BITCOUNT lab:bitmap:count 0 15 BIT
```

The first command counts within the **first 8 bits**, returning `2`; the second counts the first 16 bits, returning `3`. Do not blindly use `BIT` on older Redis versions that do not support it; use an appropriate byte range or another tested calculation mechanism.

**Cost:** counting bits on a large string requires scanning data over the requested range. `BITCOUNT key` on a large bitmap is not always `O(1)`. Avoid counting an entire bitmap of hundreds of MB on every request just to update a displayed stat counter.

### `BITPOS` Finds the First Bit with a Desired Value

```redis
BITPOS lab:bitmap:count 1
BITPOS lab:bitmap:count 0
```

With the bitmap above having offsets 0, 7, and 8 set, the first 1 bit is at offset `0`; the first 0 bit is at offset `1`. `BITPOS` performs a linear scan over the scanned region, not a direct lookup of a known offset like `GETBIT`.

The result of `BITPOS` for bit `0` and `start`/`end` boundaries has **special handling for implicit 0-bit padding beyond the String length**. Therefore, if you use this command to find a free slot in a finite window, you must define the query boundaries and test against your Redis version instead of assuming an unbounded `BITPOS 0` always returns a free position inside your business domain.

## 8. Combining Bitmaps with `BITOP`

When keys use **the same indexing scheme**, you can perform logical operations across the entire bit sequences.

| Command | Meaning | Business example |
| --- | --- | --- |
| `BITOP AND dest a b` | Bit is 1 if set in both sources. | Users active on **both days**. |
| `BITOP OR dest a b` | Bit is 1 if set in at least one source. | Users active on **at least one day**. |
| `BITOP XOR dest a b` | Bit is 1 if states differ. | Users active on **exactly one** of the two days. |
| `BITOP NOT dest source` | Inverts bits across the source's byte range. | Finding inverted state within a clearly bounded bit domain. |

Example:

```redis
SETBIT lab:day1 2 1
SETBIT lab:day1 5 1
SETBIT lab:day2 5 1
SETBIT lab:day2 8 1

BITOP AND lab:both-days lab:day1 lab:day2
BITCOUNT lab:both-days
GETBIT lab:both-days 5

BITOP OR lab:either-day lab:day1 lab:day2
BITCOUNT lab:either-day
```

Result: the intersection has exactly **1 bit** (offset 5), while the union has **3 bits** (2, 5, and 8). The destination keys are **new/overwritten Strings** that consume additional memory and need their own TTL/cleanup policy. `BITOP` returns the **length of the resulting String in bytes**, not the total number of 1 bits.

For the result to be meaningful, offset `5` must represent **the same entity** in both `lab:day1` and `lab:day2`. If the two keys use different mapping tables, `AND` still produces valid bit-level data that is **business-wise wrong**.

When sources have different lengths, Redis treats the missing portion of shorter sources as 0 bits during the operation. Be careful with `NOT`: it also flips unused 0 bits in existing bytes, which can produce 1 bits at offsets that **have no corresponding entity** if the valid domain is smaller than 8 times the byte length.

`BITOP` processes data proportional to the byte length of the sources, so its cost typically scales with bitmap size; avoid running operations over hundreds of MB on low-latency request paths.

## 9. How Do Bitmaps Differ from `BITFIELD`?

A bitmap typically assigns **one bit to one Boolean state**. `BITFIELD` is a family of operations that interprets bit slices of a **String** as **signed or unsigned integers** of specified widths, and reads, writes, or increments/decrements them.

Example using the first byte as two 4-bit unsigned integers:

```redis
BITFIELD lab:packed SET u4 0 9 SET u4 4 3
BITFIELD lab:packed GET u4 0 GET u4 4
GETBIT lab:packed 0
STRLEN lab:packed
```

Within one byte, the two 4-bit groups represent the numbers `9` (`1001`) and `3` (`0011`). `BITFIELD ... GET u4 0 GET u4 4` returns 9 and 3 respectively. `GETBIT` only inspects **a single bit** at the requested offset; it does not interpret the group as 9 or 3.

`BITFIELD` supports `GET`, `SET`, and `INCRBY` along with `OVERFLOW` options where appropriate; on supported servers, `BITFIELD_RO` provides read-only access. It does not turn a String into a self-describing schema type: the application must still store or know in advance the **offset, bit width, and numeric type** for each field.

Do not overuse `BITFIELD` merely to represent Boolean flags: `SETBIT`/`GETBIT` are simpler and clearer. Conversely, if you need to store many small counters (such as 2–4 bit states) in the same memory region, `BITFIELD` can be considered with clear rules for overflow and concurrency.

## 10. Performance, Redis Cluster, and Operational Safety

### Complexity by Operation Type

| Operation | Performance characteristics | Points to watch |
| --- | --- | --- |
| `GETBIT key offset` | Single-bit lookup, typically `O(1)`. | Offset beyond string returns 0. |
| `SETBIT key offset value` | Single-bit access, typically `O(1)` if byte already exists. | Expanding String to a distant offset can incur substantial allocation and zero-fill cost. |
| `STRLEN key` | Gets byte count, typically `O(1)`. | Does not equal number of 1 bits. |
| `BITCOUNT key` | Scans byte/bit range, proportional to counted data. | Avoid counting entire large bitmaps too frequently. |
| `BITPOS key bit` | Scans until target bit is found. | Distant or missing bit can be costly. |
| `BITOP` | Processes each byte of sources, proportional to combined bitmaps. | Writes/overwrites a destination key. |

To inspect behavior, you can use `STRLEN`, `BITCOUNT`, and `MEMORY USAGE` on test keys; tools such as `INFO memory` and `INFO commandstats` help monitor server-level resources. Do not repeatedly run `BITCOUNT` on a huge key just for inspection, as measuring also creates load.

### Redis Cluster Partitions Only by Key

All bits of **one String key** belong to **one hash slot** handled by one primary. Redis Cluster **does not automatically split** a very large bitmap across multiple primaries. To mitigate hot keys, you can partition by tenant, day, or shard, in which case:

- `BITCOUNT` across shards must be aggregated if you need a system-wide total.
- Multi-key `BITOP` on Cluster may require **all source and destination keys to share the same hash slot**, per multi-key command constraints.
- Putting every key under a single hash tag just so `BITOP` runs easily creates a hot slot and defeats load distribution.

Example of keys intentionally grouped into the same slot for a specific operation:

```text
attendance:{tenant42-shard0}:2026-11-28
attendance:{tenant42-shard0}:2026-11-29
attendance:{tenant42-shard0}:both
```

An identical hash tag places those keys in the same slot, but should only be used for groups that require direct multi-key operations while still balancing load distribution.

### Input Validation to Prevent Unwanted Allocations

In a Java application, **never** pass a client-supplied number straight into a bit offset without validation. An overly large offset can force Redis to allocate a large amount of memory, hurt latency, or fail. You should validate:

- Tenant/group ownership and permission to access the corresponding bitmap.
- That the offset has been allocated by your mapping system and lies within the valid range.
- Offset bounds against your **application's** memory budget, which is usually far lower than Redis's maximum technical limit.
- Keys constructed from normalized components with length limits; never let untrusted input pick the namespace or target key.

Redis ACLs can restrict key patterns, but they do not natively enforce a business user's access to **individual bits** inside a String. Per-tenant or per-user authorization must be designed at the application layer.

## 11. Java Lettuce: Recording State with Bit Indexes

Example using Lettuce with a test Redis instance, where a stable integer `userIndex` is allocated per user and the key represents a given day:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public class DailyAttendanceBitmapExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();

            String key = "lab:attendance:2026-11-29";
            long userIndex = 42L; // Dense, stable, validly allocated index.
            long maxAllowedIndex = 999_999L;

            if (userIndex < 0 || userIndex > maxAllowedIndex) {
                throw new IllegalArgumentException("Invalid bitmap index");
            }

            Long previousBit = redis.setbit(key, userIndex, 1);
            Long currentBit = redis.getbit(key, userIndex);
            Long uniqueUsers = redis.bitcount(key);
            Long allocatedBytes = redis.strlen(key);

            System.out.println("previous=" + previousBit);
            System.out.println("current=" + currentBit);
            System.out.println("count=" + uniqueUsers);
            System.out.println("bytes=" + allocatedBytes);
        } finally {
            client.shutdown();
        }
    }
}
```

In the example above:

- The first `setbit` may return `0`; if userIndex 42 was already set to `1`, it returns `1`.
- `getbit` returns the state after the write completes on that connection.
- `bitcount` counts the number of offsets currently set in the key, not the number of requests or writes.
- `strlen` measures bytes of the String, including allocated 0 bits.

This example demonstrates Lettuce's synchronous API, not a production configuration. Real applications must handle authentication/TLS, timeouts, retries, memory limits, connection lifecycle, and TTL policies. Key initialization and TTL assignment, if consistency is required, must be properly coordinated in the write flow. When using Redis Cluster, you must use a cluster-aware client capable of hash slot routing.

### Avoiding Byte Pitfalls in Java

When Java reads a bitmap via `GET` as a text string, UTF-8 decoding can turn invalid byte sequences into replacement characters. If you need to process a bitmap as a byte array, use an appropriate binary codec and manipulate bits following Redis's MSB-first ordering; do not use `String.length()` as the byte count. In most cases where you only need to check status, **`GETBIT` is the less error-prone choice**.

## 12. Bitmap, Set, Sorted Set, or HyperLogLog?

Not every membership or counting problem suits a Bitmap.

| Requirement | Bitmap on String | Alternative |
| --- | --- | --- |
| Exact yes/no membership for an entity with a dense ID index | Very suitable. | Set if IDs are arbitrary strings and you do not want to manage a mapping. |
| Counting enabled entities | `BITCOUNT` counts exact number of 1 bits. | `SCARD` for Set; `PFCOUNT` for HyperLogLog is **approximate** and cannot list members. |
| Querying a list of UUID string IDs | Bitmap requires a bidirectional mapping table. | Redis Set is more convenient. |
| Ranking, time-based queries, or scores | Bits only store 0/1, no score ordering. | Sorted Set for scores or Streams for event logs. |
| Per-entity individual TTL | Bitmap only has key-level TTL. | Separate keys or another model with suitable expiration policies. |
| Very sparse IDs, only a few elements set | Size grows with the **highest offset**, easily wasteful. | Set uses memory proportional to existing members. |
| Need many small counters in one String | A single bit cannot represent values greater than 1. | `BITFIELD` with a well-defined bit width. |
| Only need approximate distinct count with small error tolerance | Bitmap gives exact counts if mapping is exact. | HyperLogLog uses small fixed memory but only provides an estimate. |

If the task requires checking "have we seen user X?" with a dense userIndex, a bitmap fits well. If users are independent UUIDs and only a few thousand are active out of a massive ID space, a Set is usually simpler and avoids the cost of maintaining a mapping.

## 13. Common Errors and Troubleshooting

| Symptom | Common cause | How to check / fix |
| --- | --- | --- |
| `TYPE` returns `string` instead of `bitmap`. | Redis Bitmaps operate on Strings. | This is expected behavior; inspect with `GETBIT`. |
| `GET` displays garbled characters. | Value contains raw binary bytes, not a `0`/`1` string. | Use `GETBIT`, a binary codec, or a hex viewer. |
| Bit offset 0 affects the leftmost bit of the byte. | Redis indexes bits MSB-first. | Use `byteIndex=floor(i/8)`, mask `1 << (7-i%8)`. |
| `GETBIT` returns 0, unclear if key exists. | Reading past length or on a missing key both return 0. | Use `EXISTS` or separate presence metadata if needed. |
| `STRLEN` jumps sharply after writing a 0. | Writing at a distant offset expands and zero-fills the String. | Reject large offsets, use dense mapping, or shard. |
| `BITCOUNT` is smaller than number of `SETBIT` calls. | Multiple writes of 1 to the same offset; writing 0 clears state. | Remember count is the number of currently set bits. |
| `BITCOUNT ... start end` covers an unexpected range. | Default `start/end` are byte offsets, not bit offsets. | Use `BIT` unit on supported Redis versions, or convert to byte range. |
| Comparing two days with `BITOP AND` yields wrong result. | userId-to-index mapping is inconsistent across keys. | Use a shared mapping and verify consistency. |
| `BITOP NOT` produces many unexpected 1 bits. | Inverts padding 0 bits in existing bytes too. | Define and mask the valid offset domain when interpreting results. |
| Key still consumes large memory after resetting high bit to 0. | Strings do not auto-shrink on `SETBIT ... 0`. | Redesign partitioning or perform controlled rebuild when appropriate. |
| Redis Cluster returns `CROSSSLOT` on `BITOP`. | Source and destination keys reside in different slots. | Use intentional hash tags or aggregate off-server. |
| Entire day's bitmap disappears after TTL. | `EXPIRE` applies to the **entire key**, not individual bits. | Design periodic retention and expiration deadlines. |

## 14. Verifiable Hands-On Exercises

Run the following examples only on a test Redis instance, using keys prefixed with `lab:`. Do not use huge random IDs just to test how much memory the server can allocate.

### Exercise A — Observing Bit Order, Bytes, and Return Values

```redis
SETBIT lab:exercise:bits 0 1
SETBIT lab:exercise:bits 7 1
SETBIT lab:exercise:bits 8 1
GETBIT lab:exercise:bits 0
GETBIT lab:exercise:bits 6
BITCOUNT lab:exercise:bits
STRLEN lab:exercise:bits
SETBIT lab:exercise:bits 7 0
BITCOUNT lab:exercise:bits
```

Predict which bit changes after the last command, why `STRLEN` does not decrease, and how `BITCOUNT` changes.

### Exercise B — Dense Indexes vs. Sparse Indexes

Create two bitmaps: one with bits 0, 1, 2 set, and the other with only offset 100,000 set:

```redis
SETBIT lab:exercise:dense 0 1
SETBIT lab:exercise:dense 1 1
SETBIT lab:exercise:dense 2 1
SETBIT lab:exercise:sparse 100000 1
BITCOUNT lab:exercise:dense
BITCOUNT lab:exercise:sparse
STRLEN lab:exercise:dense
STRLEN lab:exercise:sparse
```

Compare the number of 1 bits and byte lengths. Why is the sparse bitmap's `BITCOUNT` only 1 while its `STRLEN` is large? Using the formula, confirm the predicted `STRLEN` of the sparse bitmap is **12,501 bytes**.

### Exercise C — Intersection and Union of Two Days

```redis
SETBIT lab:exercise:day1 2 1
SETBIT lab:exercise:day1 5 1
SETBIT lab:exercise:day2 5 1
SETBIT lab:exercise:day2 8 1
BITOP AND lab:exercise:both lab:exercise:day1 lab:exercise:day2
BITCOUNT lab:exercise:both
BITOP OR lab:exercise:either lab:exercise:day1 lab:exercise:day2
BITCOUNT lab:exercise:either
```

List the offsets in the intersection and union, and explain why those two operations can only measure multi-day active users **when the offset mapping is consistent**.

### Exercise D — Real-World System Design

A system has 4 million UUID accounts, with about 300,000 daily active users. It needs daily active user counts and the count of users active on both of two consecutive days, with 30-day retention.

Answer the following:

1. Should UUIDs be used directly as offsets? If not, how do you allocate a stable index mapping?
2. Approximately how large is the payload if indexes are densely allocated from 0 to 3,999,999? (Formula answer: **500,000 bytes for one day**.)
3. What key pattern distinguishes dates and tenants, and what TTL policy deletes each key according to retention?
4. When do you use `BITCOUNT`, and when `BITOP AND`? Why does `GETBIT = 0` not tell you whether an account was never initialized?
5. If bitmaps must be partitioned across Redis Cluster, how should hash slots and multi-key operations be coordinated?
6. If only 300,000 accounts still need tracking while historical indexes have reached 200 million, does a bitmap still retain a memory advantage over a Set? What should you measure?

## 15. Conclusion

**A Redis Bitmap is a bit array stored inside a String**, not an independent data type. Offsets start at 0, running from the highest bit to the lowest bit within each byte; `SETBIT` returns the old bit, `GETBIT` reads the bit at a position, `BITCOUNT` counts 1 bits, and `BITOP` combines bitmaps.

In cache design, activity analytics, and Java applications, effectiveness depends not only on bit-operation speed but on **how you choose indexes**: they must be unique, stable, sufficiently dense, and bounded. Size grows with the **highest offset ever written**, not the count of set bits; TTL belongs to the entire key; and Redis Cluster distributes by **key**, not by individual bits. Always verify mapping, memory cost, concurrency, and retention policies before adopting Bitmaps in large-scale systems.
