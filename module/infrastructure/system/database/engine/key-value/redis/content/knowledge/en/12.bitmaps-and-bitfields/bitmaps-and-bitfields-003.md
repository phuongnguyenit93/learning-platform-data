# BITPOS and Finding Matching Bit Positions in Redis

> **Chapter:** Bitmaps and Bitfields  
> **Scope:** Redis Open Source, bitmaps stored in Strings; finding `0` or `1` bits with `BITPOS`, byte/bit ranges, edge cases, performance considerations, and Java Jedis usage. This lesson focuses on bit-position lookup and does not replace dedicated coverage of the full `BITFIELD` command.

In Redis, a set of true/false flags can be represented as a **bitmap**: each item maps to a bit position and holds `0` or `1`. When you need to know **the first present user in a bitmap**, **the first day an event occurred**, or **the first free slot in a bit pool**, scanning bit-by-bit with thousands of `GETBIT` calls wastes network round trips. The **`BITPOS`** command lets Redis locate the position of **the first 0 or 1 bit** in a String and return its bit index.

`BITPOS` is not a direct key lookup: it **scans bit contents** from left to right within the requested range. Understanding binary representation, byte boundaries, negative indexes, and the rule for implicit `0` bits beyond the end of the String prevents subtle bugs such as allocating past capacity or treating a nonexistent key as initialized data.

After this lesson, you will be able to:

- Explain how Redis Bitmaps are built on Strings and their bit-numbering convention.
- Write `BITPOS key 0`, `BITPOS key 1`, and variants with `start/end` and `BYTE`/`BIT`.
- Predict results for Strings containing `1` bits, all-`0` Strings, all-`1` Strings, nonexistent keys, and empty Strings.
- Distinguish finding a **position** from counting bits with `BITCOUNT` or reading a bit with `GETBIT`.
- Design valid index ranges for user bitmaps, activity days, or slot pools.
- Recognize the race condition between `BITPOS` and `SETBIT` and handle it with a Lua script or Redis Function.
- Estimate `O(N)` impact, memory, latency, key TTL, and Redis Cluster behavior.
- Practice with Redis CLI and Java Jedis using deterministic test cases.

## 1. What Is a Redis Bitmap Really?

Redis does not have a separate `bitmap` key type among its common core data types. Bitmap commands such as `SETBIT`, `GETBIT`, `BITCOUNT`, and `BITPOS` operate on the **byte sequence of a Redis String**.

Example mapping eight activity flags to eight bits:

```text
Redis key: flags:group:17  (String, 1 byte)

Bit position:  0 1 2 3 4 5 6 7
Bit value:     0 1 0 1 0 0 0 1
Binary byte:   0 1 0 1 0 0 0 1 = 0x51
```

If bit `1` means active and `0` means inactive, positions `1`, `3`, and `7` are marked. One byte holds eight flags; one million flags need roughly 125,000 bytes of raw data before key, allocator, and Redis overhead.

**No built-in bit interpretation:** Redis only stores values. The application must define what each offset means, for example:

```text
offset 0 → day 1 of the month
offset 1 → day 2 of the month
...
offset 30 → day 31 of the month
```

Or:

```text
offset 0 → slot #0
offset 1 → slot #1
...
offset 999 → slot #999
```

If the ID-to-offset mapping is unstable, `BITPOS` still finds the exact bit, but the business interpretation will be wrong.

### 1.1. Bit Numbering Rule: Most Significant Bit First

Redis bit positions are 0-based, starting from the **most significant bit** (MSB) of the first byte:

```text
Byte 0          Byte 1          Byte 2
bit: 0..7       bit: 8..15      bit: 16..23

0 1 0 0 0 0 0 1 | 1 1 1 1 0 0 0 0 | 0 0 0 0 0 0 0 0
  ^           ^   ^       ^
  1           7   8      12
```

Calculation:

```text
byteIndex = floor(bitPosition / 8)
indexInsideByte = bitPosition % 8   // 0 corresponds to the MSB of the byte
```

For bit position `12`, its byte has index `1`, and its position within that byte is `4` when counted from the MSB. **Do not apply least-significant-bit-first conventions from other libraries without converting.**

`GETBIT` and `SETBIT` share the exact same bit coordinate system as `BITPOS`. This lets you take an offset returned by `BITPOS` and inspect it directly with `GETBIT key offset`.

## 2. BITPOS Syntax and Return Values

Syntax:

```redis
BITPOS key bit [start [end [BYTE | BIT]]]
```

| Argument | Meaning | Required? |
| --- | --- | --- |
| `key` | Name of the Redis String holding the bits | Yes |
| `bit` | Target bit value: only `0` or `1` | Yes |
| `start` | Starting position to inspect; defaults to **byte** offset | No |
| `end` | Ending position, **inclusive** | No |
| `BYTE` or `BIT` | Unit for `start`/`end`; defaults to `BYTE` | No; added in Redis 7.0 |

Valid command examples:

```redis
BITPOS flags:group:17 1
BITPOS flags:group:17 0
BITPOS flags:group:17 1 2
BITPOS flags:group:17 1 2 5
BITPOS flags:group:17 1 2 5 BYTE
BITPOS flags:group:17 1 8 23 BIT
```

`BITPOS` returns **an integer representing the absolute bit position** starting from `0`. It does not return a whole byte, does not return a member string, and does not return `nil` for "not found". When no matching bit exists, it returns `-1` — subject to special exceptions when searching for bit `0` past the end of the string, covered in Section 5.

**Syntax note:** to specify the `BIT` unit, you must provide both `start` and `end` before it. For instance, `BITPOS key 1 8 23 BIT` is valid in Redis 7.0+, whereas `BITPOS key 1 8 BIT` is not an equivalent syntax.

### 2.1. BITPOS Exists Since Redis 2.8.7; BIT Unit Arrived in 7.0

- Basic `BITPOS` has existed since Redis 2.8.7.
- In versions older than 7.0, `BITPOS` `start/end` ranges always use **bytes**.
- Redis 7.0 added the `BYTE | BIT` modifier to search precisely within a bit-index range.

When deploying to managed Redis or mixed-version clusters, verify which syntax the server supports. Your Java driver must also be compatible with that Redis version.

## 3. Simple Example: Finding the First 1 Bit and First 0 Bit

You can test with an easily readable ASCII character:

```redis
SET lab:bitpos:003:ascii "A"
BITPOS lab:bitpos:003:ascii 1
BITPOS lab:bitpos:003:ascii 0
STRLEN lab:bitpos:003:ascii
```

ASCII `A` is byte `0x41`, binary `01000001`:

```text
Position: 0 1 2 3 4 5 6 7
Value:    0 1 0 0 0 0 0 1

BITPOS key 1 → 1
BITPOS key 0 → 0
STRLEN key   → 1 (byte)
```

Note: `BITPOS` searches for a **bit**, not the character `A`. If a String is multi-byte UTF-8, each byte is still read as eight bits; the returned position is not a Unicode character index.

### 3.1. Using SETBIT to Create Character-Independent Test Data

On a test Redis instance, delete the example key first so results do not depend on previous runs:

```redis
DEL lab:bitpos:003:flags
SETBIT lab:bitpos:003:flags 15 0
SETBIT lab:bitpos:003:flags 1 1
SETBIT lab:bitpos:003:flags 3 1
SETBIT lab:bitpos:003:flags 8 1
```

`SETBIT ... 15 0` creates a String of **two bytes** (16 bits), initially all `0`; the next three commands mark bits `1`, `3`, and `8`.

```text
Offset:  0 1 2 3 4 5 6 7 | 8 9 10 11 12 13 14 15
Bit:     0 1 0 1 0 0 0 0 | 1 0  0  0  0  0  0  0
Byte:          0x50       |         0x80
```

Read them back:

```redis
BITPOS lab:bitpos:003:flags 1
BITPOS lab:bitpos:003:flags 0
GETBIT lab:bitpos:003:flags 1
GETBIT lab:bitpos:003:flags 2
BITCOUNT lab:bitpos:003:flags
STRLEN lab:bitpos:003:flags
```

Expected output:

| Command | Returns | Why? |
| --- | --- | --- |
| `BITPOS ... 1` | `1` | First `1` bit is at offset 1 |
| `BITPOS ... 0` | `0` | First `0` bit is at offset 0 |
| `GETBIT ... 1` | `1` | Offset 1 is marked |
| `GETBIT ... 2` | `0` | Offset 2 is not marked |
| `BITCOUNT ...` | `3` | Three bits equal `1` |
| `STRLEN ...` | `2` | String has two bytes |

From this example: `BITPOS` returns the position of **the first matching bit**, while `BITCOUNT` counts **all 1 bits**. The two commands answer different questions.

## 4. Restricting the Search Range: BYTE or BIT?

Searching a large bitmap does not have to scan the entire String. Redis lets you pass `start` and `end` to search within a specific interval.

### 4.1. BYTE Is the Default

Without `BYTE`/`BIT`, Redis interprets `start/end` as **byte indexes**:

```redis
BITPOS key 1 1 2
```

This searches for bit `1` in the **second and third bytes**, corresponding to bit range `8..23`. `end` is **inclusive**, unlike half-open intervals such as Java's `subList(start, end)`.

Using `lab:bitpos:003:flags` from Section 3:

```redis
BITPOS lab:bitpos:003:flags 1 0 0
BITPOS lab:bitpos:003:flags 1 1 1
BITPOS lab:bitpos:003:flags 0 1 1
```

Results:

```text
1 0 0  → 1  (bit 1 in byte 0)
1 1 1  → 8  (bit 8 in byte 1)
0 1 1  → 9  (first 0 bit in byte 1 at offset 9)
```

**The returned index is still an absolute bit offset**, never relative to `start`. For `BITPOS key 1 1 1`, it returns `8`, not `0`.

### 4.2. BIT Specifies a Bit-Level Range (Redis 7.0+)

When you need to search within a window not aligned to byte boundaries, use the `BIT` modifier:

```redis
BITPOS lab:bitpos:003:flags 1 2 7 BIT
BITPOS lab:bitpos:003:flags 1 4 7 BIT
BITPOS lab:bitpos:003:flags 1 7 10 BIT
BITPOS lab:bitpos:003:flags 0 8 8 BIT
```

Based on the pattern above:

| Command | Returns | Interpretation |
| --- | --- | --- |
| `BITPOS ... 1 2 7 BIT` | `3` | Bit 3 is the first `1` bit in range 2..7 |
| `BITPOS ... 1 4 7 BIT` | `-1` | Range 4..7 is all `0` bits |
| `BITPOS ... 1 7 10 BIT` | `8` | Range 7..10 contains bit 8 set to `1` |
| `BITPOS ... 0 8 8 BIT` | `-1` | Only bit 8 is checked and its value is `1` |

This distinction is critical for "find an empty slot in `[start, end]`": if you use byte ranges, Redis inspects neighboring bits outside your business range whenever they share the same byte.

### 4.3. Negative Indexes

`start` and `end` may be negative to reference from the **end of the String**:

- With default `BYTE` unit: `-1` is the last byte, `-2` is the second-to-last byte.
- With `BIT`: `-1` is the last bit, `-2` is the second-to-last bit.

Example on the two-byte String from Section 3:

```redis
BITPOS lab:bitpos:003:flags 1 -1 -1 BYTE
BITPOS lab:bitpos:003:flags 1 -2 -2 BYTE
BITPOS lab:bitpos:003:flags 1 -8 -1 BIT
```

The results are `8`, `1`, and `8` respectively. Negative indexes specify **the search window**; a found bit never has a negative return value. A return value of `-1` has a dedicated meaning: not found under the command's rules.

## 5. Critical Edge Cases: Bit 0, Bit 1, Empty Keys

The easiest source of bugs in `BITPOS` is how Redis handles **`0` bits past the end of the String**.

### 5.1. Finding 1 in an All-Zero String

If the String contains only `0` bits:

```redis
SETBIT lab:bitpos:003:all-zero 15 0
BITPOS lab:bitpos:003:all-zero 1
BITPOS lab:bitpos:003:all-zero 0
```

Results:

```text
BITPOS key 1 → -1  (no 1 bits)
BITPOS key 0 →  0  (first 0 bit at offset 0)
```

This case is fairly intuitive.

### 5.2. Finding 0 in an All-One String: Position Past the End

Use Redis CLI to create one byte with eight `1` bits:

```redis
SET lab:bitpos:003:full "\xff"
STRLEN lab:bitpos:003:full
BITPOS lab:bitpos:003:full 0
BITPOS lab:bitpos:003:full 0 0
BITPOS lab:bitpos:003:full 0 0 0 BYTE
BITPOS lab:bitpos:003:full 0 0 7 BIT
```

In `redis-cli`, `"\xff"` represents a single `0xFF` byte, not four ASCII characters. Expected results:

| Command | Result | Reason |
| --- | --- | --- |
| `STRLEN ...:full` | `1` | One byte, eight bits |
| `BITPOS ... 0` | `8` | Redis treats the area past the right end as implicit `0` bits when range is unbounded |
| `BITPOS ... 0 0` | `8` | Passing only `start` still applies right-side zero padding |
| `BITPOS ... 0 0 0 BYTE` | `-1` | Only byte 0 is inspected, all `1` bits |
| `BITPOS ... 0 0 7 BIT` | `-1` | Only bits 0..7 are inspected, all `1` bits |

**Lesson:** `BITPOS bitmap 0` can return **a position equal to the String length in bits**, even if that position **is not a valid slot**. If your system has exactly eight slots 0..7, receiving `8` and immediately running `SETBIT bitmap 8 1` expands the bitmap beyond capacity.

For finite-capacity data, always enforce `position < capacity`. On Redis 7.0+, better yet use `BITPOS key 0 0 capacity-1 BIT` so `0` bits outside the domain are never treated as free slots.

### 5.3. Why Specifying start Without end Differs from an Explicit Range

These two commands are not equivalent when searching for bit `0` in an all-`1` String:

```redis
BITPOS lab:bitpos:003:full 0 0
BITPOS lab:bitpos:003:full 0 0 0
```

- `BITPOS key 0 0`: Redis still treats bytes past the end of the String as implicit `0` bits; returns `8`.
- `BITPOS key 0 0 0`: the range is bounded to byte 0 only, which has no `0`s; returns `-1`.

Therefore, choose the syntax based on business semantics, not just to "make the command shorter".

### 5.4. Nonexistent Key vs. Existing Empty String

Per current Redis documentation:

| Key state | `BITPOS key 1` | `BITPOS key 0` |
| --- | --- | --- |
| Key **does not exist** | `-1` | `0` |
| Key exists as **0-byte empty String** | `-1` | `-1` |
| Key exists with one `0x00` byte | `-1` | `0` |
| Key exists with one `0xFF` byte | `0` | `8` (when range is unbounded) |

Practice:

```redis
DEL lab:bitpos:003:absent
BITPOS lab:bitpos:003:absent 1
BITPOS lab:bitpos:003:absent 0
SET lab:bitpos:003:empty ""
STRLEN lab:bitpos:003:empty
BITPOS lab:bitpos:003:empty 0
BITPOS lab:bitpos:003:empty 1
```

**Never use `BITPOS key 0 == 0` to conclude a bitmap has been initialized.** On a nonexistent key, `0` is returned because of implicit 0-bit semantics, not as proof of a valid String. Distinguish them using `EXISTS`/`STRLEN` when needed; if multiple clients modify data concurrently, separate checks still have race conditions and require an atomic solution.

### 5.5. Wrong Key Type and Invalid Arguments

`BITPOS` only operates on Redis Strings. If `key` exists as a Hash, Set, List, or Sorted Set, the command typically returns `WRONGTYPE`. The bit argument only accepts `0` or `1`; values like `2` or misplaced `BIT` syntax produce errors.

```redis
HSET lab:bitpos:003:wrongtype name An
BITPOS lab:bitpos:003:wrongtype 1
```

A key used as a bitmap must have a distinct namespace so other writers do not accidentally store another data type under it.

## 6. How BITPOS, GETBIT, SETBIT, BITCOUNT, and BITFIELD Differ

| Command | Question / responsibility | Complexity / caveats |
| --- | --- | --- |
| `GETBIT key offset` | Is the bit at `offset` 0 or 1? | Single-offset lookup; past end of String treated as 0 |
| `SETBIT key offset value` | Set bit 0/1 at the given position | May expand String, especially at high offsets |
| `BITPOS key bit ...` | Where is the **first bit** with the desired value? | Scans range; `O(N)` by bytes inspected |
| `BITCOUNT key [range]` | How many `1` bits are in the range? | Does not return positions |
| `BITOP AND/OR/XOR/NOT ...` | Combine multiple bitmap Strings | Produces/overwrites destination String; multi-key Cluster constraints |
| `BITFIELD key ...` | Read/write/increment **multi-bit** integer fields | Not a tool for finding the first bit position |

Example:

```redis
GETBIT lab:bitpos:003:flags 3
BITPOS lab:bitpos:003:flags 1 4 15 BIT
BITCOUNT lab:bitpos:003:flags
```

Reading:
- `GETBIT` checks the state of **bit 3**.
- `BITPOS` finds the **first 1 bit in range 4..15**, expected at position `8`.
- `BITCOUNT` counts total 1 bits, expected `3`.

`BITFIELD` fits when each unit spans multiple bits (for example `u8`, `u16` score fields) and you need to read/write/increment bit-packed integers. `BITPOS` only compares individual bits against `0` or `1`. Do not use `BITPOS` to search for "the first 8-bit field equal to 5" in packed integer data.

## 7. O(N) Cost: BITPOS Is Not an O(1) Lookup

Redis documentation classifies `BITPOS` as **`O(N)`**, where `N` relates to the **length of the scanned region**. Redis can stop early upon hitting a matching bit, but in the worst case it inspects the entire range.

Examples:
- A one-million-bit bitmap ≈ 125,000 bytes; finding a `1` near the beginning can finish quickly.
- If leading bits are all `0` and the first `1` is near the end, Redis scans most of the string.
- Searching for a `1` that does not exist scans essentially the entire range.
- Running `BITPOS key 0` on an all-`1` string requires verifying no `0` exists in the string before returning the past-the-end position.

If an API calls `BITPOS` on the same huge bitmap thousands of times per second, CPU pressure and p95/p99 latency can climb, even though the reply is only a tiny integer.

### 7.1. Why Bounding the Range Helps Performance

If an application only cares about the current week (7 bits) or a page of 512 slots, a `BIT` range prevents Redis from scanning every byte of the whole bitmap.

```redis
BITPOS user:activity:2026 1 308 314 BIT
BITPOS pool:slots 0 0 511 BIT
```

These examples only illustrate range syntax; before applying them, compute offset mappings accurately from business dates or slots. When searching inside a finite region, returning `-1` must be treated as **no matching bit in the region**, not as "Redis failed".

**Do not loop `BITPOS key 1 start ...` thousands of times from near the beginning without advancing `start` properly.** If you need to enumerate all `1` bits, you can advance successive calls with `start = previousPosition + 1` (using `BIT` mode on Redis 7.0+), or choose a Set/Sorted Set depending on query requirements. For multi-step scans, evaluate total cumulative cost rather than a single call.

### 7.2. Risk of Very Large Offsets

`SETBIT` at a high offset can force Redis to allocate a String large enough to hold every bit from 0 up to that offset, even when most bits are 0. Systems with sparse numeric user IDs, such as `userId = 5_000_000_000`, should not blindly use the ID directly as a bit offset.

Choose a **dense, bounded** ID → offset mapping, such as sequential numbering within a cohort, tenant, or time window. For sparse IDs where very few appear, a Redis Set or another index structure may save RAM.

### 7.3. Do Not Confuse BITPOS O(N) with GETBIT Cost

`GETBIT` checks one known position; `BITPOS` searches for the first qualifying bit. If business logic already knows the ID/offset, `GETBIT key offset` is usually more suitable and has a much more predictable cost model than searching first and comparing offsets.

## 8. Use Case 1: Finding the First Active Bit in an Activity List

Suppose a group of devices is numbered sequentially 0..15, where bit `1` means active. The application runs:

```redis
SETBIT lab:bitpos:003:devices 15 0
SETBIT lab:bitpos:003:devices 2 1
SETBIT lab:bitpos:003:devices 5 1
SETBIT lab:bitpos:003:devices 12 1
BITPOS lab:bitpos:003:devices 1
```

Result `2`: the device with the smallest offset currently marked. It does not mean "most recently active" or "longest running" — a bitmap stores no timestamps.

If only interested in devices 8..15:

```redis
BITPOS lab:bitpos:003:devices 1 8 15 BIT
```

Result `12`. To verify device `12` specifically, use:

```redis
GETBIT lab:bitpos:003:devices 12
```

### 8.1. When Multiple Conditions Need Filtering

You can maintain separate bitmaps for conditions like `online`, `paid`, and `eligible`, combine them with `BITOP AND`, and then run `BITPOS result 1` to find the first position satisfying all conditions. However, `BITOP` is a **multi-key** command, writes a destination key, and scales with byte length; in Redis Cluster, all involved keys must satisfy hash slot constraints.

Never call `BITPOS online 1` and assume that position is also in `eligible`. If intersection is required, the bitwise operation or extra condition check must be part of your design.

## 9. Use Case 2: Finding a Free Slot in a Finite Pool

Suppose a resource has exactly **10 slots**, numbered `0..9`:
- `0`: slot is free.
- `1`: slot is allocated.

To find a free slot, the application can call:

```redis
BITPOS lab:bitpos:003:pool 0 0 9 BIT
```

On Redis 7.0+, the `BIT` range ensures only the 10 valid positions are inspected.

### 9.1. Initialize the Bitmap and Protect Capacity

Redis stores data in whole bytes; 10 bits require at least 2 bytes (16 bits). You can initialize **once**:

```redis
DEL lab:bitpos:003:pool
SETBIT lab:bitpos:003:pool 9 0
STRLEN lab:bitpos:003:pool
BITPOS lab:bitpos:003:pool 0 0 9 BIT
```

`STRLEN` returns `2` bytes; `BITPOS` returns `0` if no slot has been marked yet. Six bits 10..15 belong to the second byte but are **invalid** for a capacity of 10; hence searching `0..9 BIT` is safer than scanning the entire String.

If all 10 slots have bit `1`, searching within the bounded range returns `-1`. That signals the pool is full, not a new offset to allocate.

### 9.2. BITPOS Followed by Separate SETBIT Is a Race Condition

An incorrect implementation under multiple concurrent clients:

```text
Client A: BITPOS pool 0 0 9 BIT → 3
Client B: BITPOS pool 0 0 9 BIT → 3
Client A: SETBIT pool 3 1
Client B: SETBIT pool 3 1
```

Both clients believe they were granted slot 3. `BITPOS` is only a **read** command; it does not reserve the slot. `SETBIT` is atomic by itself, but the `BITPOS → SETBIT` pair is not an atomic transaction.

### 9.3. Atomic Solution: Find-and-Set Script

On Redis 7.0+, you can find a `0` bit and set it to `1` **inside a single Lua script** running on the server. The following example assumes the bitmap has already been initialized and Redis manages a bounded-capacity pool:

```lua
-- KEYS[1] = pre-initialized bitmap key
-- ARGV[1] = valid slot count, e.g. 10
local capacity = tonumber(ARGV[1])
if not capacity or capacity < 1 or capacity ~= math.floor(capacity) then
    return redis.error_reply('INVALID_CAPACITY')
end

-- Application-enforced cap to avoid overly large scans/allocations.
if capacity > 100000 then
    return redis.error_reply('CAPACITY_TOO_LARGE')
end

-- A new key must be initialized through a dedicated process.
if redis.call('EXISTS', KEYS[1]) == 0 then
    return redis.error_reply('BITMAP_NOT_INITIALIZED')
end

if redis.call('STRLEN', KEYS[1]) * 8 < capacity then
    return redis.error_reply('BITMAP_TOO_SHORT')
end

local position = redis.call('BITPOS', KEYS[1], 0, 0, capacity - 1, 'BIT')
if position == -1 then
    return -1  -- No free slot in valid range
end

redis.call('SETBIT', KEYS[1], position, 1)
return position
```

The script keeps **offset selection and bit setting** within a single atomic execution on the Redis node owning the key. Competing clients cannot observe the same `0` bit that an earlier script already claimed, assuming no out-of-band modifications bypass the workflow.

Distinguish what is guaranteed:

- Guaranteed: two concurrent allocation scripts on the same key will not receive the same free slot due to split select–mark steps.
- Not automatic: permanent slot ownership, automatic slot release when a worker crashes, guaranteed survival across failover, or transactional coupling with external systems.
- Not automatic: protection against another client arbitrarily calling `SETBIT pool position 0` or deleting the pool key.
- Must be designed separately: slot owner tracking, leases, usage TTLs, idempotency keys, conditional release operations, and auditing.

**Never call `SETBIT key capacity-1 0` on every allocation to "re-initialize".** If the last bit is currently allocated to a client, that command resets it to `0` and causes the last slot to be allocated again. Initialize only in a controlled separate step.

### 9.4. Redis 6.x Lacks the BIT Range Modifier

On servers older than Redis 7.0, `BITPOS` only supports byte ranges. You can use a byte range and **must verify the returned position lies within `0..capacity-1`** before `SETBIT`. However, atomic allocation scripts must be written specifically for your server version and capacity constraints; do not copy Lua using the `BIT` modifier expecting Redis 6.x to accept it.

An alternative design for small slot counts is a Redis Set holding available slot IDs: `SPOP` pops a member atomically, or a Sorted Set can be used when priority matters. Those structures have different memory trade-offs and reclamation logic than a bitmap.

## 10. Use Case 3: Finding the First Day a User Was Active

A user is tracked over a 31-day month. Convention:
- Offset `0` = day 1.
- Offset `1` = day 2.
- …
- Offset `30` = day 31.

Each day the user is active, the application marks:

```redis
SETBIT lab:bitpos:003:attendance 30 0
SETBIT lab:bitpos:003:attendance 4 1
SETBIT lab:bitpos:003:attendance 10 1
SETBIT lab:bitpos:003:attendance 17 1
BITPOS lab:bitpos:003:attendance 1 0 30 BIT
BITCOUNT lab:bitpos:003:attendance
```

Starting with a fresh key, the lookup returns `4`, which is **day 5** because `day = offset + 1`. `BITCOUNT` returns `3` since three days are marked.

Important notes:

1. Redis only knows bits, not timezones or calendar rules. The application determines dates using the business timezone and must handle month rollovers.
2. If a user is active multiple times on the same day, repeated `SETBIT` 1 keeps a single `1` bit; this suits tracking "was active on day", not counting activity frequency.
3. Different months should use separate keys/namespaces, such as `attendance:{user17}:2026-11`.
4. On a bitmap key without a TTL, `SETBIT` does not set a TTL automatically. Establish a periodic retention policy.
5. `BITPOS` returns the offset of the first marked day, not the exact timestamp of the first activity.

If the business needs exact timestamps, a Redis Sorted Set scored by timestamp or an event log structure may be more appropriate.

## 11. Key Design, TTL, and Memory Management

Example key names:

```text
activity:tenant42:user17:2026-11
device:tenant42:online-bitmap
allocator:{pool17}:occupied
flag:campaign2026:cohort7
```

Questions to settle before using bitmaps:

| Question | Design decision |
| --- | --- |
| What does an offset represent? | Compact user ID, day index, slot, or record position |
| What is the maximum bit length? | Fixed capacity or controlled growth rules |
| How are nonexistent positions interpreted? | Implicit `0` bit or invalid ID? |
| Why search for `0` bits? | Free slot, inactive day, unset flag |
| When does the key expire? | Whole-bitmap TTL per user/cohort/time window |
| Are there multiple tenants? | Isolated namespaces and appropriate ACLs |
| Are there concurrent writers? | Any read-modify-write must use an atomic mechanism |
| Do you need to enumerate all IDs? | `BITPOS` finds one position; consider Set if IDs are sparse |

### 11.1. TTL Applies to the Entire String

`EXPIRE key seconds` sets a TTL on the **entire bitmap String**. An in-place `SETBIT` on an existing key preserves its TTL; `BITPOS` is a read command and does not refresh TTL. When the key expires, all `1` bits disappear, and subsequent reads follow nonexistent-key semantics.

```redis
SETBIT lab:bitpos:003:ttl 7 1
EXPIRE lab:bitpos:003:ttl 120
TTL lab:bitpos:003:ttl
BITPOS lab:bitpos:003:ttl 1
TTL lab:bitpos:003:ttl
```

If an old key expires and a new `SETBIT` recreates it, the new key **does not inherit the old TTL**. For monthly/daily bitmaps or finite pools, design clear lifecycle and initialization steps rather than relying on Redis "remembering" an expired key's TTL configuration.

### 11.2. String Expansion, RAM, and Offset Bounds

`SETBIT` at a large offset can force Redis to expand the String and zero-fill intermediate bits. For instance, writing directly at offset several hundred million allocates a huge memory region even for a single `1` bit. Actual cost also depends on allocator, persistence, and replicas.

Never pass unvalidated user-supplied keys or offsets to `SETBIT`. Enforce capacity limits in the service, apply per-tenant quotas, and monitor `STRLEN`, `MEMORY USAGE`, and `INFO memory`.

### 11.3. Dense Bitmaps vs. Sparse Data

A bitmap has an approximate raw payload size of:

```text
bytes ≈ ceil((highestValidOffset + 1) / 8)
```

If one million users are numbered contiguously from 0 to 999,999, a one-million-bit bitmap takes around 125 KB before overhead. However, if there are only 100 users and the highest ID is 800 million, using raw IDs directly in a bitmap can consume around 100 MB. For sparse cases, a Redis Set of 100 IDs or a dense-index mapping is far more suitable.

## 12. Java Jedis: Finding Bit Positions via the Redis Client API

Jedis provides `bitpos(String key, boolean value)`, along with variants taking search range parameters depending on library version. The example below uses only basic APIs to minimize version coupling; exact `BIT` ranges can be invoked via `BitPosParams` in Jedis versions supporting Redis 7.0+.

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class BitPositionReader {
    private final JedisPool pool;

    public BitPositionReader(JedisPool pool) {
        this.pool = pool;
    }

    public long firstEnabledBit(String key) {
        try (Jedis jedis = pool.getResource()) {
            // true means search for bit 1.
            return jedis.bitpos(key, true);
        }
    }

    public long firstZeroWithinCapacity(String key, long capacity) {
        if (capacity <= 0 || capacity > 1_000_000L) {
            throw new IllegalArgumentException("Invalid capacity");
        }

        try (Jedis jedis = pool.getResource()) {
            // Unbounded search for 0 can return the offset
            // IMMEDIATELY AFTER an all-1 string. Use only for reading.
            long candidate = jedis.bitpos(key, false);

            // Do not treat an uninitialized key as a valid pool.
            boolean initialized = jedis.exists(key);
            if (!initialized || jedis.strlen(key) * 8L < capacity) {
                throw new IllegalStateException("Bitmap not initialized");
            }

            return candidate >= 0 && candidate < capacity ? candidate : -1L;
        }
    }
}
```

**Do not use `firstZeroWithinCapacity` above to allocate exclusive slots.** It demonstrates *reading* and capacity filtering; results across three separate Redis commands can be interleaved by another client. Exclusive slot allocation requires a script/Function like Section 9.3, along with idempotency/lease management if the business requires it.

Java implementation notes:

- Close borrowed Jedis instances with try-with-resources to return connections to the pool; the pool lives for the application lifetime.
- `bitpos(key, true)` returns `long`/`Long`; `-1` must be handled as not found, not a valid index.
- `bitpos(key, false)` can return an offset beyond capacity and must not be turned into an ID unchecked.
- Configure connection timeouts, command timeouts, ACL/TLS, and metrics appropriate for your environment.
- When using `BITPOS key bit start end BIT`, verify Redis 7.0+ and the exact `BitPosParams` signature in your Jedis version; do not assume `start/end` numbers in a Java API are bits unless the unit is specified.

### 12.1. When to Return OptionalLong?

If a service wants to avoid the magic number `-1`, you can convert at the application layer:

```java
import java.util.OptionalLong;

public final class BitPositions {
    public static OptionalLong asOptional(long redisPosition) {
        return redisPosition < 0
                ? OptionalLong.empty()
                : OptionalLong.of(redisPosition);
    }
}
```

However, for `BITPOS key 0`, a **non-negative** position is not necessarily a valid slot: validate capacity and key initialization before wrapping it in a business-meaningful `OptionalLong`.

## 13. Concurrency, Network Failures, Retries, and Correctness

A single `BITPOS` is a read command executed on the Redis node holding the key. However, the sequence:

```text
BITPOS -> decide -> SETBIT -> write database -> return HTTP response
```

does not automatically form an atomic transaction. Several risks:

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| Two clients find the same 0 bit and both run `SETBIT` | Same slot granted to two callers | Combine find-and-mark into a script/Function |
| Redis ran the allocation script, but the reply was lost | Retry may allocate **another** slot for the same request | Idempotency key and request → slot mapping within the same logic |
| Slot marked 1, but external database write fails | Slot state and business data diverge | Transaction/outbox, reconciliation, leases |
| Client releases a slot owned by someone else | Someone else may claim an in-use slot | Ownership/lease/fencing and conditional release |
| Bitmap key expires or is evicted | Lost 1-bit history and allocation state | Appropriate TTL or persist authoritative state in primary store |
| Failover between writes | Depending on persistence/replication, edits may be lost | Design durability and verify recovery requirements |
| Another writer changes key type to Hash | `WRONGTYPE` on BITPOS | Namespaces, write permissions, and data-type contracts |

Do not rely on an unadorned Redis bitmap to represent resources requiring strong **exclusivity, reclamation, auditing, and durability** without the necessary business mechanisms.

## 14. Redis Cluster, Access Control, and Deployment

`BITPOS` accesses only **one Redis key**, so by itself it does not trigger `CROSSSLOT` issues like multi-key commands. In Redis Cluster, a cluster-aware client routes the command to the node owning that bitmap's hash slot. If an application maintains many bitmaps per tenant/user/cohort, they can distribute across many slots.

```text
activity:{tenant42}:user17:2026-11
activity:{tenant43}:user17:2026-11
allocator:{pool17}:occupied
```

Hash tags help co-locate **multi-key** operations when required; there is no need to give every bitmap in the system the same hash tag. A massive bitmap with high `BITPOS` traffic still concentrates load on one node and can become a hot key.

### 14.1. When Intersecting Multiple Bitmaps

`BITOP AND destination source1 source2` can produce a destination bitmap, followed by `BITPOS destination 1` to find the first position with bit 1 in both sources. However:

- `BITOP` is a multi-key command; in standard Redis Cluster, all involved keys must share the same hash slot.
- It writes the result into a destination key with cost scaling by String length.
- Running `BITOP` followed by a separate `BITPOS` can observe intervening edits if another writer modifies the destination key.
- You must manage the destination key's lifecycle and avoid mistaking it for the source of truth.

If you only need to check whether a specific ID has two attributes, two `GETBIT` calls by key may be simpler; if you need the first position matching multiple conditions, weigh the trade-offs of bitwise operations versus other index structures.

## 15. Monitoring BITPOS in Production

Because `BITPOS` is an `O(N)` scanning command, monitor not only command rate but also **scanned region size** and call frequency.

| Metric / tool | What to observe | Limitations |
| --- | --- | --- |
| `STRLEN key` | Data-level byte length of the String | Excludes allocator overhead |
| `MEMORY USAGE key` | Estimated memory used by key | Depends on encoding and allocator |
| `BITCOUNT key` | Count of 1 bits | May require scanning; does not give positions |
| `INFO commandstats` | Call counts and server-side processing time per command | Excludes Java network latency |
| `SLOWLOG GET 10` | Slow commands on server | Excludes network I/O |
| `LATENCY DOCTOR` | Monitored latency events | Depends on latency monitor configuration |
| Java metrics | p50/p95/p99, pool wait, timeouts, RTT | Separates Redis from client delays |
| Business metrics | Capacity, used slots, allocation failures, retries/duplicates | Must be built in application layer |

Example read-only commands on test Redis:

```redis
STRLEN lab:bitpos:003:flags
BITCOUNT lab:bitpos:003:flags
MEMORY USAGE lab:bitpos:003:flags
INFO commandstats
SLOWLOG GET 10
```

If `SLOWLOG` flags `BITPOS` on very long Strings, consider narrowing the search range, changing data structures, sharding, caching results, or deriving counts from other tracked data. Adding more Redis connections does not parallelize scans over the same key infinitely.

### 15.1. "Puzzling" Result Cases

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `BITPOS key 0` returns exact bit length of String | String is all 1 bits; Redis checks implicit 0 bits past right end | `STRLEN`, use bounded `BIT` range |
| `BITPOS key 1` returns `-1` | No 1 bit in the range | Spot-check with `GETBIT` or `BITCOUNT` |
| `BITPOS key 0` returns `0` but key does not exist | Nonexistent key semantics for bit 0 | `EXISTS`, check initialization flow |
| Result is 16 even though `start=2` | `start` is byte 2; result is absolute bit index | Recompute `byte * 8` |
| `BITPOS key 1 2 5 BIT` fails on older Redis | Pre-7.0 Redis lacks `BIT` unit | Check server version, adjust calculation |
| Bit is set yet `BITPOS` does not find it | Wrong range, bytes used instead of bits, data overwritten | `GETBIT` offset, `STRLEN`, key name |
| `WRONGTYPE` | Key holds another data type | `TYPE key` and namespace convention |
| Pool assigns same slot to two clients | Read-then-write using two commands | Atomic find-and-mark script |
| Memory jumps after one `SETBIT` | Large offset expanded String | Bound offsets and inspect `MEMORY USAGE` |
| Activity data vanished | TTL/eviction or failover | Check `TTL`, memory config, and persistence |

## 16. Verifiable Practice Lab

**Prerequisites:** a dedicated learning Redis instance; Redis 7.0+ if using `BIT` syntax. All practice keys use the `lab:bitpos:003:` prefix. Do not run external scripts or touch production keys.

### 16.1. Create a Bitmap with 1 Bits at Offsets 1, 3, and 8

```redis
DEL lab:bitpos:003:lab
SETBIT lab:bitpos:003:lab 15 0
SETBIT lab:bitpos:003:lab 1 1
SETBIT lab:bitpos:003:lab 3 1
SETBIT lab:bitpos:003:lab 8 1
STRLEN lab:bitpos:003:lab
BITCOUNT lab:bitpos:003:lab
BITPOS lab:bitpos:003:lab 1
BITPOS lab:bitpos:003:lab 0
```

Expected results respectively:
- `STRLEN = 2` bytes.
- `BITCOUNT = 3`.
- `BITPOS ... 1 = 1`.
- `BITPOS ... 0 = 0`.

### 16.2. Selecting BYTE and BIT Ranges

```redis
BITPOS lab:bitpos:003:lab 1 1 1 BYTE
BITPOS lab:bitpos:003:lab 1 7 10 BIT
BITPOS lab:bitpos:003:lab 1 4 7 BIT
BITPOS lab:bitpos:003:lab 0 8 8 BIT
```

Expected: `8`, `8`, `-1`, `-1`. Explain why the first result is `8` even though `start = 1`.

### 16.3. All-1 Key and Bounded Ranges

```redis
SET lab:bitpos:003:lab-full "\xff"
STRLEN lab:bitpos:003:lab-full
BITPOS lab:bitpos:003:lab-full 0
BITPOS lab:bitpos:003:lab-full 0 0 0 BYTE
BITPOS lab:bitpos:003:lab-full 0 0 7 BIT
```

Expected: `1` byte, `8`, `-1`, `-1`. This is a key example showing that **implicit out-of-bounds 0 bits** are only considered in certain `BITPOS` invocations.

### 16.4. Nonexistent Key vs. Empty String

```redis
DEL lab:bitpos:003:lab-missing
BITPOS lab:bitpos:003:lab-missing 0
BITPOS lab:bitpos:003:lab-missing 1
SET lab:bitpos:003:lab-empty ""
BITPOS lab:bitpos:003:lab-empty 0
BITPOS lab:bitpos:003:lab-empty 1
```

Per current Redis documentation, the results are `0`, `-1`, `-1`, and `-1` respectively. Verify against your project's exact Redis version, especially if your stack uses a driver or cache layer with custom normalization.

### 16.5. Checking TTL and Data State

```redis
SETBIT lab:bitpos:003:lab-ttl 7 1
EXPIRE lab:bitpos:003:lab-ttl 120
TTL lab:bitpos:003:lab-ttl
BITPOS lab:bitpos:003:lab-ttl 1
TTL lab:bitpos:003:lab-ttl
```

The read command `BITPOS` does not refresh TTL; after a few seconds, the remaining TTL decreases with the clock.

### 16.6. Cleaning Up Only Study Keys

```redis
UNLINK lab:bitpos:003:ascii lab:bitpos:003:flags lab:bitpos:003:full
UNLINK lab:bitpos:003:all-zero lab:bitpos:003:absent lab:bitpos:003:empty
UNLINK lab:bitpos:003:wrongtype lab:bitpos:003:devices lab:bitpos:003:pool
UNLINK lab:bitpos:003:attendance lab:bitpos:003:ttl lab:bitpos:003:lab
UNLINK lab:bitpos:003:lab-full lab:bitpos:003:lab-missing
UNLINK lab:bitpos:003:lab-empty lab:bitpos:003:lab-ttl
```

Only remove keys created by this lesson on permitted instances. Do not run `FLUSHDB`, `FLUSHALL`, or wildcard deletions outside the exercise scope.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `start=2` in `BITPOS key 1 2` means bit 2 | Searches from the third byte, giving unexpected results | Use `BIT` with `start/end` on Redis 7.0+ |
| Assuming `BITPOS` returns a relative offset inside the range | Wrong ID/day mapping | Always treat the return value as an absolute bit offset |
| Using unbounded `BITPOS key 0` to find free slots | Can return an offset beyond capacity | Use a `BIT` range and validate capacity |
| Treating `BITPOS missing 0 = 0` as an initialized key | Uses an invalid/uninitialized bitmap | Check key length and initialization workflow |
| Treating `-1` as a network error | Misrouted exception handling | `-1` usually means not found; Redis/client errors arrive separately |
| Looping `BITPOS` over huge Strings on a hot path | CPU/p99 spikes | Bound ranges, redesign indexes, or shard data |
| Using `BITPOS` then `SETBIT` as an atomic slot allocation | Client race condition | Use an atomic find-and-mark script/Function |
| Using large, sparse IDs as offsets | String expands and wastes RAM | Dense-index mapping or Set |
| Forgetting TTL on daily/monthly bitmaps | Keys accumulate | Define retention and key-creation policy |
| Using `BITPOS` to determine event timestamp | Bitmaps only store bits, not timestamps | Store time data outside the bitmap |
| Using the `BIT` modifier on Redis 6.x | Syntax error | Check version or use byte range + offset filtering |
| Treating a `1` bit as a completed business transaction | Wrong after crashes/failover/retries | Use idempotency and an authoritative source of truth |

## 18. Self-Check Questions

**Question 1.** Is a Redis bitmap a separate key type from String? Does `BITPOS` number bits from the MSB or LSB of the first byte?

**Question 2.** A byte has binary value `00100000`. What position does `BITPOS key 1` return? What does `BITPOS key 0` return?

**Question 3.** On a two-byte bitmap with `1` bits at offsets `1` and `8`, what does `BITPOS key 1 1 1` return? What if changed to `BITPOS key 1 1 1 BIT`?

**Question 4.** Why can `BITPOS key 0` return `8` when a String contains a single byte of all `1` bits? What does `BITPOS key 0 0 0 BYTE` return?

**Question 5.** Distinguish a nonexistent key from an empty String key when searching for bit `0`. When must you check `EXISTS` or `STRLEN`?

**Question 6.** `BITPOS key 1 8 15 BIT` inspects positions 8 through 15. If a `1` bit is found at offset 12, does the command return 12 or 4? Why?

**Question 7.** How do `BITPOS` and `BITCOUNT` differ? When you only need the bit for a specific user ID, which command should you use?

**Question 8.** Two workers concurrently call `BITPOS pool 0` and then `SETBIT pool pos 1`. Are they guaranteed not to receive the same slot? Describe how to fix it.

**Question 9.** Why does `BITPOS` have `O(N)` complexity and potentially cause latency spikes on large bitmaps? What measures bound the work?

**Question 10.** A bitmap tracks daily activity. If `BITPOS key 1` returns `9`, which day is it when offset 0 represents day 1? Does it tell you the time of activity?

**Question 11.** A Redis bitmap key has 60 seconds left on its TTL. Does calling `BITPOS` extend the TTL? If the key expires and `SETBIT` recreates it, does the old TTL automatically return?

**Question 12.** In Redis Cluster, does `BITPOS` require multiple keys in the same hash slot? What about using `BITOP AND` across multiple sources to produce a result bitmap?

**Answer hints:** (1) Bitmaps are stored in Strings; the MSB of the first byte is offset 0. (2) First 1 bit at 2, first 0 bit at 0. (3) Byte 1 holds bit 8 so it returns 8; the single-bit range at offset 1 returns 1. (4) Implicit 0 bit immediately past the string; bounding to byte 0 returns -1. (5) Missing key searching for 0 can return 0; existing 0-length String returns -1, so verify initialization. (6) Returns absolute position 12. (7) BITPOS finds the first matching position, BITCOUNT counts 1 bits; use GETBIT for a known offset. (8) No; combine find-and-mark in a script/Function. (9) Must scan the region; bound with BYTE/BIT or redesign indexing. (10) Day 10, no timestamp. (11) No; new keys must have TTL set again. (12) BITPOS uses one key, whereas multi-key BITOP has hash-slot constraints in standard Redis Cluster.

## References

- [Redis BITPOS — syntax, complexity, BIT/BYTE, zero padding, and examples](https://redis.io/docs/latest/commands/bitpos/)
- [Redis GETBIT — read a single bit](https://redis.io/docs/latest/commands/getbit/)
- [Redis SETBIT — write a single bit and expand String](https://redis.io/docs/latest/commands/setbit/)
- [Redis BITCOUNT — count 1 bits](https://redis.io/docs/latest/commands/bitcount/)
- [Redis BITFIELD — manipulate multi-bit fields](https://redis.io/docs/latest/commands/bitfield/)
- [Redis BITOP — combine multiple bitmaps](https://redis.io/docs/latest/commands/bitop/)
- [Redis Bitmap data type — storage and access overview](https://redis.io/docs/latest/develop/data-types/bitmaps/)
- [Redis EXPIRE — key-level TTL](https://redis.io/docs/latest/commands/expire/)
- [Redis scripting — grouping operations atomically](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis Cluster specification — hash slots and multi-key commands](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Jedis — Java client](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis INFO — performance and memory monitoring](https://redis.io/docs/latest/commands/info/)

**Key takeaway:** `BITPOS` returns **the position of the first bit equal to 0 or 1**, not a list of all positions and not a bit count. You must understand **MSB ordering, BYTE/BIT ranges, absolute indexes, implicit 0 bits, and capacity bounds**. When the result is used to allocate resources, **reading the position and writing the bit** must be made **atomic**; when bitmaps are large or IDs are sparse, weigh scan costs and alternative data models.
