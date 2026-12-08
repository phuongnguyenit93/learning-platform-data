# APPEND, STRLEN, GETRANGE, and SETRANGE in Redis

Redis String is a foundational key–value data type that does not store text alone. A String value is a **binary-safe sequence of bytes**: it can hold UTF-8 characters, encoded payloads, `0x00` bytes, and integers represented as text. The four commands **`APPEND`, `STRLEN`, `GETRANGE`, and `SETRANGE`** append bytes, measure byte size, extract a slice, and overwrite a slice **by byte position** without fetching the entire value back to the application.

This lesson belongs to the **Strings and Counters** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. String operations form the foundation for key design, TTL/caching, concurrent access from multiple Java instances, and memory/performance diagnostics. The goal is to clearly understand **byte units, start/end bounds, TTL effects, and atomicity boundaries** before applying these commands to real data.

## 1. String Model and the Four Core Commands

A Redis key holds exactly one value type at a time. For a String, picture the bytes indexed from **0**:

```text
ASCII value:    "H e l l o   R e d i s"
Byte index:     0 1 2 3 4 5 6 7 8 9 10
Length:         11 bytes

GETRANGE 0 4  -> "Hello"
GETRANGE 6 10 -> "Redis"
GETRANGE -5 -1 -> "Redis"
SETRANGE 6 "World" -> "Hello World"
```

| Command | Syntax | Purpose | Return Value |
| --- | --- | --- | --- |
| `APPEND` | `APPEND key value` | Appends `value` bytes to the end of the String | New length **in bytes** |
| `STRLEN` | `STRLEN key` | Measures the byte count of the String | Length **in bytes** |
| `GETRANGE` | `GETRANGE key start end` | Reads bytes from `start` to `end`, **inclusive at both ends** | Extracted byte slice |
| `SETRANGE` | `SETRANGE key offset value` | Overwrites bytes starting at `offset`, extending the String if needed | New length **in bytes** |

These commands operate on Strings; if the key currently holds a Hash, List, Set, Sorted Set, or Stream, Redis returns a `WRONGTYPE` error. For nonexistent keys, each command defines specific behavior detailed below. Never use `APPEND` to increment a numeric counter: `APPEND` **concatenates digits**, whereas `INCR`/`INCRBY` perform arithmetic addition.

## 2. APPEND — Appending to the End of a String Value

### Syntax and Existing Key Case

```redis
SET lab:string:message "Hello"
APPEND lab:string:message " Redis"
GET lab:string:message
STRLEN lab:string:message
```

Expected results:

- `SET` returns `OK`.
- `APPEND` returns `11` because `Hello Redis` is 11 ASCII bytes long.
- `GET` returns `Hello Redis` and `STRLEN` returns `11`.

`APPEND` concatenates the exact bytes sent by the client, **without inserting spaces or newlines automatically**. If delimiters between segments are needed, the application must explicitly append separators or select a structure preserving entry boundaries such as List or Stream.

### When the Key Does Not Exist

```redis
DEL lab:string:new
APPEND lab:string:new "first"
GET lab:string:new
STRLEN lab:string:new
TTL lab:string:new
```

When the key does not exist, `APPEND` behaves like creating a new String containing `first`: the return value is `5`. `TTL` is `-1` because the command **does not assign an expiration**. The initial `DEL` may return 0 if the key did not yet exist; that is not an error.

### Distinguishing String Concatenation from Numeric Increment

```redis
SET lab:string:counter "9"
APPEND lab:string:counter "1"
GET lab:string:counter
INCR lab:string:counter
GET lab:string:counter
```

`APPEND` turns `9` into `"91"`, and `INCR` then increments `91` to `92`. When the goal is incrementing a counter from 9 to 10, use `INCR` from the start. For counters written concurrently by multiple users, a single `INCR` protects the increment safely unlike a `GET` → Java addition → `SET` cycle.

### Do Not Use an Unbounded Appended String as a Log Store

With every `APPEND`, the key grows and consumes more memory. Continuously appending logs or events into one String forces the application to manually manage offsets, record boundaries, size caps, retention, and concurrent readers. For events needing IDs, replay, and consumer groups, **Redis Streams** are usually a better fit; for ordered work queues, Lists may fit better. `APPEND` suits small, strictly bounded strings, not default production event logging.

## 3. STRLEN — Byte Count, Not Visible Character Count

### Measuring ASCII Strings

```redis
SET lab:string:ascii "Redis"
STRLEN lab:string:ascii
STRLEN lab:string:does-not-exist
```

`STRLEN lab:string:ascii` returns `5`. On a nonexistent key, `STRLEN` returns **0**; to tell an empty key apart from a missing key, also check `EXISTS` or `TYPE`.

```redis
SET lab:string:empty ""
STRLEN lab:string:empty
EXISTS lab:string:empty
EXISTS lab:string:does-not-exist
```

An empty string has length 0 yet **still exists as a key**: `EXISTS lab:string:empty` returns 1, while `EXISTS` on an uncreated key returns 0.

### Unicode and UTF-8: A Very Common Trap

When clients send text in **UTF-8**, a single character can occupy multiple bytes:

```text
Text:          A é B
Unicode:       U+0041 U+00E9 U+0042
UTF-8 bytes:   41 C3 A9 42
Byte index:     0  1  2  3

Unicode characters (code points): 3
Redis STRLEN:                     4 bytes
```

Thus:

```redis
SET lab:string:utf8 "AéB"
STRLEN lab:string:utf8
```

When the client genuinely transmits the string above in UTF-8, `STRLEN` returns **4**. If the OS or terminal uses a different encoding, transmitted bytes and the resulting length may vary; in Java applications, standardize on `UTF-8` at the encoding boundary.

**Note:** "perceived visible characters" can be even subtler than Unicode code points; a glyph can consist of multiple code points, combining marks, or emoji sequences. `STRLEN` counts neither visible characters nor valid UTF-8 sequences—it counts stored bytes.

### Why Is STRLEN Useful in Operations?

`STRLEN` checks String size without transferring the entire payload over the network. It is useful for:

- checking whether a payload exceeds an application threshold before processing;
- spotting cached Strings or buffers growing unexpectedly;
- verifying whether `APPEND`/`SETRANGE` extended the value as expected.

However, `STRLEN` measures only the **String payload bytes**, not key metadata or allocator overhead in Redis. When investigating RAM usage, combine `MEMORY USAGE key` and `INFO memory`.

## 4. GETRANGE — Extracting a Byte Slice by Index

Syntax:

```text
GETRANGE key start end
```

**Both `start` and `end` are 0-based byte positions, and `end` is inclusive in the returned slice.** This differs from many substring APIs whose end index is *exclusive*.

Assuming the current value is `Hello Redis` (11 ASCII bytes):

```redis
SET lab:string:range "Hello Redis"
GETRANGE lab:string:range 0 4
GETRANGE lab:string:range 6 10
GETRANGE lab:string:range -5 -1
GETRANGE lab:string:range 0 -1
GETRANGE lab:string:range 100 120
GETRANGE lab:string:range 5 4
```

| Range | Result | Explanation |
| --- | --- | --- |
| `0 4` | `Hello` | First five bytes |
| `6 10` | `Redis` | Starts at byte 6, ends at byte 10 |
| `-5 -1` | `Redis` | Counts backward from end: `-1` is the last byte |
| `0 -1` | `Hello Redis` | Reads from start to end |
| `100 120` | Empty string | Start exceeds string length |
| `5 4` | Empty string | Start position is past end position |

Negative indices count from the end of the string; out-of-range bounds are clamped safely without requiring the application to know the exact length in advance to read a suffix. For a **nonexistent** key, `GETRANGE` returns an empty string. An empty reply cannot distinguish "key missing" from "empty range"; check `EXISTS` if needed.

### GETRANGE Slices Bytes, Not Characters

For UTF-8 string `AéB`, the bytes are `41 C3 A9 42`:

- `GETRANGE key 0 0` returns byte `41`, the letter `A`.
- `GETRANGE key 1 2` returns two bytes `C3 A9`, decoding to `é`.
- `GETRANGE key 1 1` returns only byte `C3`, **not a complete UTF-8 character**.

A client decoding an incomplete byte sequence may display replacement characters or throw an error depending on decoder settings. When character slicing is needed, fetch the value and use the application's Unicode library, or call `GETRANGE` only on known byte boundaries. In particular, avoid slicing JSON or UTF-8 text at arbitrary byte offsets and treating the fragment as valid text.

### When Should You Use GETRANGE?

`GETRANGE` is helpful when the stored value uses a **known fixed byte layout** and the application needs only a small segment. For JSON or multi-attribute entities, `HGET`/`HMGET` is normally much clearer than manually calculating byte offsets. For large files or range-streamed media, consider object storage or a specialized system instead of storing huge blobs in Redis.

## 5. SETRANGE — Overwriting from an Offset, Not Inserting

Syntax:

```text
SETRANGE key offset value
```

`offset` is a **non-negative byte position** where writing starts. Redis overwrites bytes starting at that position with the bytes of `value`; it **does not insert** new bytes in the middle and shift trailing bytes right. The command returns the String's new byte length.

### Replacing a Slice Without Changing Length

```redis
SET lab:string:patch "Hello Redis"
SETRANGE lab:string:patch 6 "World"
GET lab:string:patch
STRLEN lab:string:patch
```

`Redis` is 5 ASCII bytes starting at byte 6. `SETRANGE` returns `11`; `GET` returns `Hello World`, still 11 bytes long. No automatic insertion or truncation of trailing data occurs.

### Writing Fewer Bytes Than the Old Segment: Trailing Bytes Remain

```redis
SET lab:string:patch "Hello Redis"
SETRANGE lab:string:patch 6 "Go"
GET lab:string:patch
```

The result is `Hello Godis`: the two bytes `Go` overwrite `Re`, while `dis` **remains intact**. If the goal is replacing the entire string with `Hello Go`, use `SET` or construct the new value explicitly; `SETRANGE` never truncates trailing bytes.

### Writing Exactly at the End: Extending the String

```redis
SET lab:string:patch "Hello"
SETRANGE lab:string:patch 5 " World"
GET lab:string:patch
STRLEN lab:string:patch
```

Because offset `5` equals the prior length, this appends ` World`, producing `Hello World` with length 11 bytes. Semantically, `APPEND` expresses "append to end" more clearly; `SETRANGE` fits when targeting an explicit offset.

### Writing Past the End: Gaps Are Zero-Padded

```redis
SET lab:string:gap "abc"
SETRANGE lab:string:gap 5 "Z"
STRLEN lab:string:gap
```

The resulting length is **6 bytes**:

```text
Index:          0    1    2     3     4    5
Byte:          'a'  'b'  'c'  0x00  0x00  'Z'
STRLEN: 6
```

Redis fills the two-byte gap between `abc` and `Z` with `0x00` bytes. A zero byte is **not** the character `'0'` and not a space; terminal output may escape or hide it. If the key does not exist yet, `SETRANGE` creates the String and pads bytes from offset 0 up to the write offset with `0x00`.

This has two consequences:

1. `SETRANGE` with a huge offset can allocate a massive String solely to zero-pad the gap, causing RAM spikes or out-of-memory errors.
2. A String containing `0x00` is not necessarily valid UTF-8/JSON for your app; never assume it can be printed or parsed as plain text.

**Never pass a negative offset** to `SETRANGE`. To compute an offset from the end, determine the length and convert to a non-negative offset; however, `STRLEN` followed by `SETRANGE` consists of **two separate commands**, risking concurrent modification by another client in between.

## 6. Putting It Together: Appending, Measuring, Slicing, and Patching Bytes

A linear example illustrating all four commands:

```redis
DEL lab:string:workflow
SET lab:string:workflow "Hello"
APPEND lab:string:workflow " Redis"
STRLEN lab:string:workflow
GETRANGE lab:string:workflow -5 -1
SETRANGE lab:string:workflow 6 "World"
GET lab:string:workflow
APPEND lab:string:workflow "!"
STRLEN lab:string:workflow
GETRANGE lab:string:workflow -6 -1
```

| Step | Value After Operation | Notable Return Value |
| --- | --- | --- |
| `SET` | `Hello` | `OK` |
| `APPEND ... " Redis"` | `Hello Redis` | `11` (new length) |
| `STRLEN` | Unchanged | `11` |
| `GETRANGE -5 -1` | Unchanged | `Redis` |
| `SETRANGE 6 "World"` | `Hello World` | `11` (new length) |
| `APPEND ... "!"` | `Hello World!` | `12` |
| `GETRANGE -6 -1` | Unchanged | `World!` |

This uses ASCII so every byte index aligns directly. When working with multi-byte UTF-8 or binary payloads, offsets must always be computed in **actual bytes**, not Java `String` character positions.

## 7. Effects on TTL, Key State, and Data Type

`APPEND` and `SETRANGE` modify the String **in place on an existing key**, so they normally **preserve the key's existing expiration**. They do not extend the TTL. `STRLEN` and `GETRANGE` are read-only and do not refresh expiration either. When `APPEND` or `SETRANGE` creates a brand-new key from an absent state, the new key **has no TTL** unless the application assigns one explicitly afterward.

```redis
SET lab:string:ttl "Hi" EX 120
TTL lab:string:ttl
APPEND lab:string:ttl "!"
TTL lab:string:ttl
SETRANGE lab:string:ttl 0 "Yo"
GET lab:string:ttl
TTL lab:string:ttl
STRLEN lab:string:ttl
GETRANGE lab:string:ttl 0 -1
TTL lab:string:ttl
```

After `SETRANGE`, the value is `Yo!` (3 bytes), and `TTL` continues counting down from the initial 120 seconds. It **does not reset to 120** on each read or write. If 120 seconds elapse and the key expires before an update runs, Redis treats the key as nonexistent at execution time.

Contrast with `SET`:

```redis
SET lab:string:ttl "updated"
TTL lab:string:ttl
SET lab:string:ttl "updated-again" EX 60
TTL lab:string:ttl
```

A plain `SET` replaces the String **and removes the old expiration**, so `TTL` becomes `-1`; `SET ... EX 60` sets a new ~60-second expiration. To replace the full value while keeping the existing deadline, use `SET ... KEEPTTL` (on supported Redis versions).

| Command | Nonexistent Key | Existing String TTL |
| --- | --- | --- |
| `APPEND` | Creates new String from appended bytes | Preserved |
| `STRLEN` | Returns 0 | Unchanged |
| `GETRANGE` | Returns empty string | Unchanged |
| `SETRANGE` | Creates String, zero-padding if `offset > 0` | Preserved |
| Plain `SET` | Creates new String | Clears old TTL on write |

If the key holds a **non-String type**, all four String commands return a `WRONGTYPE` error rather than converting the type. Do not "fix" this by deleting another feature's key; first inspect `TYPE key` and check for key-naming collisions.

## 8. Command-Level Atomicity and Concurrency Risks

On a Redis primary, a single `APPEND` or `SETRANGE` call executes as **one atomic command** relative to other commands. However, single-command atomicity does not make **a multi-command client sequence atomic**.

### Two Clients Calling APPEND Concurrently

If Client A sends `APPEND key "A"` and Client B sends `APPEND key "B"` nearly simultaneously, both appends succeed without a `GET`/`SET` lost update. However, the **order** in the final value can be either `AB` or `BA` depending on server execution order. When record ordering or per-entry IDs/timestamps are required, use Streams/Lists or an ordered write design.

### Two Clients Calling SETRANGE Concurrently

If A runs `SETRANGE key 0 "ABC"` and B runs `SETRANGE key 1 "xy"`, their byte ranges overlap. The outcome depends on execution order, and applications must not assume conflicting edits merge meaningfully. For conditional updates or "write only if unchanged," consider `WATCH` with `MULTI`/`EXEC`, a Redis script/Function, or redesigning the data structure.

### Pitfall: Reading Length Then Writing at the End

```text
Client A: STRLEN key -> 10
Client B: STRLEN key -> 10
Client A: SETRANGE key 10 "A"
Client B: SETRANGE key 10 "B"
```

Both clients observe offset 10 and overwrite the exact same byte position, losing one byte. **When the goal is simply appending at the end**, use `APPEND` instead of `STRLEN` → `SETRANGE`. If a maximum size cap must be enforced before appending, put both the check and the append inside one atomic operation (such as a Lua script) or use another concurrency mechanism.

Conceptual Lua script capping a String at `maxBytes` (runs on Redis, **not Java**):

```lua
-- KEYS[1]: String key
-- ARGV[1]: bytes to append
-- ARGV[2]: allowed byte cap
local current = redis.call('STRLEN', KEYS[1])
local incoming = string.len(ARGV[1])
local maxBytes = tonumber(ARGV[2])
if not maxBytes or maxBytes < 0 then
    return redis.error_reply('invalid maxBytes')
end
if current + incoming > maxBytes then
    return -1
end
return redis.call('APPEND', KEYS[1], ARGV[1])
```

Lua's `string.len` counts bytes. The script prevents other clients from interleaving between the size check and the append; `-1` here is an application-chosen sentinel meaning cap exceeded. The script **does not automatically set a TTL** on new keys. In Redis Cluster, keys accessed by the script must be declared via `KEYS` and multi-key scripts must obey hash slot rules.

## 9. Performance, Memory, and Choosing the Right Structure

All four commands operate on a single key, yet latency depends on **bytes transferred and bytes modified**, not merely command count:

| Command | Advantage | Limits to Watch |
| --- | --- | --- |
| `STRLEN` | Checks length without transferring payload to client | Does not report Unicode character count or Redis memory overhead |
| `GETRANGE` | Transfers only the requested byte slice | Huge slices still consume bandwidth; slicing mid-UTF-8/JSON breaks format |
| `APPEND` | Appends in one command, avoiding client read–modify–write | Growing values trigger reallocations and hot-key pressure |
| `SETRANGE` | Patches a known byte range in place | Large offsets zero-pad and waste RAM; overlapping writes contend |

Redis Strings commonly have a maximum size limit of **512 MiB** in standard configurations; never treat that technical ceiling as a target size for cache entries. Very large Strings strain memory allocation, network transfer times, persistence/replication, and tail latency.

Choose structures by data semantics:

- **Counters:** use `INCR`/`INCRBY`, not `APPEND` to concatenate digits.
- **Object attributes:** Hashes with `HGET`/`HSET` update fields by name without computing JSON byte offsets.
- **Delimited items:** Lists or Streams preserve individual entries instead of appending endlessly to one String.
- **Whole DTO caching:** `SET key json EX seconds` is usually far cleaner than patching JSON bytes with `SETRANGE`.
- **Fixed-offset binary blocks:** `GETRANGE`/`SETRANGE` can work well when the application strictly controls the binary protocol, lengths, and access.

For diagnostics, combine `STRLEN`, `MEMORY USAGE key`, `INFO memory`, and `SLOWLOG GET`; also track p95/p99 latency and request/response byte sizes in Java clients. `SLOWLOG` excludes network transfer time, and `STRLEN` excludes Redis memory overhead.

## 10. Java Examples Using All Four Commands

Java apps can use **Jedis**, **Lettuce**, or **Spring Data Redis**. The example below shows Jedis's String API using `JedisPooled`; add a Jedis dependency compatible with your JDK and build setup, with a test Redis running at `127.0.0.1:6379`:

```java
import redis.clients.jedis.JedisPooled;

public class RedisStringRangesDemo {
    public static void main(String[] args) {
        String key = "lab:string:java:demo";

        try (JedisPooled redis = new JedisPooled("127.0.0.1", 6379)) {
            redis.del(key);
            redis.set(key, "Hello");

            long newLength = redis.append(key, " Redis");
            long byteLength = redis.strlen(key);
            String firstWord = redis.getrange(key, 0, 4);

            long patchedLength = redis.setrange(key, 6, "World");
            String finalValue = redis.get(key);

            System.out.println("APPEND length: " + newLength);       // 11
            System.out.println("STRLEN: " + byteLength);             // 11
            System.out.println("GETRANGE: " + firstWord);            // Hello
            System.out.println("SETRANGE length: " + patchedLength); // 11
            System.out.println("Final: " + finalValue);              // Hello World

            redis.del(key);
        }
    }
}
```

For UTF-8 or binary payloads, `String`-based APIs can hide encode/decode behavior. For example, Java `String.length()` counts **UTF-16 code units**, not UTF-8 bytes and not necessarily visible characters. To inspect byte length before sending:

```java
import java.nio.charset.StandardCharsets;

byte[] bytes = "AéB".getBytes(StandardCharsets.UTF_8);
System.out.println(bytes.length);  // 4 UTF-8 bytes
```

When handling bytes that are not valid UTF-8, use the client's `byte[]` API and binary handling accordingly. In production services, manage client/pool lifecycles, set timeouts, cap payload sizes, and never blindly retry write commands like `APPEND`: if the connection drops after the server executed the command, a retry can **append duplicate data**.

## 11. Self-Check Lab with redis-cli

To avoid affecting real data, run these only on a dedicated practice Redis instance. Examples below use the `lab:string:` namespace. Deletion commands target only the keys created in this lab; never run `FLUSHALL` or `FLUSHDB` on shared Redis instances.

### Exercise A — Append Then Patch an ASCII String

```redis
DEL lab:string:exercise:a
APPEND lab:string:exercise:a "One"
APPEND lab:string:exercise:a "-Two"
STRLEN lab:string:exercise:a
GETRANGE lab:string:exercise:a 0 2
GETRANGE lab:string:exercise:a -3 -1
SETRANGE lab:string:exercise:a 4 "SIX"
GET lab:string:exercise:a
```

Expected results to predict: after both `APPEND`s, the data is `One-Two` (length **7** bytes); `GETRANGE 0 2` returns `One` and `GETRANGE -3 -1` returns `Two`. `SETRANGE 4 "SIX"` overwrites the three bytes `Two` with `SIX`, leaving `One-SIX`.

### Exercise B — Testing an Offset Past the End

```redis
SET lab:string:exercise:b "abc"
SETRANGE lab:string:exercise:b 5 "Z"
STRLEN lab:string:exercise:b
GETRANGE lab:string:exercise:b 0 2
GETRANGE lab:string:exercise:b 3 4
```

`STRLEN` returns **6**; `GETRANGE 0 2` is `abc`; range `3 4` contains **two `0x00` bytes**. Terminal output depends on `redis-cli` display mode, so do not rely on visual characters on screen to distinguish empty strings from zero bytes.

### Exercise C — Empty, Missing, and Wrong-Type Keys

```redis
DEL lab:string:exercise:missing
STRLEN lab:string:exercise:missing
GETRANGE lab:string:exercise:missing 0 -1
APPEND lab:string:exercise:missing "x"
TYPE lab:string:exercise:missing
STRLEN lab:string:exercise:missing

HSET lab:string:exercise:hash field value
TYPE lab:string:exercise:hash
```

Explain why `STRLEN` on a missing key returns 0 and `GETRANGE` returns an empty string, yet after `APPEND`, `TYPE` returns `string`. Try running `STRLEN` or `APPEND` on the Hash key **in the lab** to observe the `WRONGTYPE` error; do not delete the Hash solely to reuse the name for a String.

### Exercise D — TTL Preserved After Content Edits

```redis
SET lab:string:exercise:ttl "abc" EX 90
APPEND lab:string:exercise:ttl "d"
SETRANGE lab:string:exercise:ttl 0 "A"
GET lab:string:exercise:ttl
TTL lab:string:exercise:ttl
SET lab:string:exercise:ttl "new"
TTL lab:string:exercise:ttl
```

In a quick run, `GET` before the final `SET` returns `Abcd`, `TTL` before the final `SET` remains near 90 seconds (ticking down), while `TTL` after the final `SET` returns `-1`. Compare with `SET ... KEEPTTL` or `SET ... EX 90` to pick the appropriate policy.

### Clean Up Only the Keys Created

```redis
UNLINK lab:string:message lab:string:new lab:string:counter lab:string:ascii lab:string:does-not-exist lab:string:empty lab:string:utf8 lab:string:range lab:string:patch lab:string:gap lab:string:workflow lab:string:ttl lab:string:exercise:a lab:string:exercise:b lab:string:exercise:missing lab:string:exercise:hash lab:string:exercise:ttl
```

`UNLINK` returns the count of existing keys actually removed from the keyspace, which need not equal the number of names listed. All listed keys belong to the examples; if you created extra keys yourself, verify they are lab keys before deleting them.

## 12. Common Errors and Self-Check Questions

| Symptom | Cause | Fix |
| --- | --- | --- |
| `APPEND` returns a larger number than visible text length | UTF-8 uses multiple bytes per character | Measure length in bytes; standardize encoding |
| `GETRANGE` corrupts Vietnamese accented characters | Offset falls inside a multi-byte UTF-8 character | Slice at valid byte boundaries or decode Unicode on the client |
| `SETRANGE` creates hard-to-see zero bytes | Offset lies beyond current end of value | Check `STRLEN`, bound offsets, format data cleanly |
| `SETRANGE` replaces `Re` with `Go` leaving `dis` | Overwrites bytes instead of splicing/deleting | Use `SET` with full new value when replacing the whole string |
| "Counter" becomes `91` instead of `10` | Used `APPEND "1"` on `9` | Use `INCR` |
| Cache stops expiring after update | App used `SET` without TTL | Use `SET ... EX` or `KEEPTTL` per policy |
| Two clients overwrite the same position | `STRLEN` then `SETRANGE` is not atomic together | Use `APPEND` or coordinated atomic logic |
| RAM grows rapidly from one key | Unbounded appends or huge offset | Cap size, monitor `MEMORY USAGE`, consider another structure |
| Command returns `WRONGTYPE` | Key holds a non-String type | Check `TYPE` and fix key conventions or commands |

To test your understanding, answer:

1. What does `APPEND key "7"` on String `"12"` return and what is the new value? How would `INCR` behave differently?
2. For `"Hello Redis"`, why do `GETRANGE 6 10` and `GETRANGE -5 -1` both return `Redis`?
3. What is `STRLEN` of `"AéB"` when sent as UTF-8, and why does it differ from Java's `String.length()`?
4. How many bytes does `SETRANGE key 5 "Z"` on `"abc"` produce? What do indices 3 and 4 hold?
5. Which of the four commands can lengthen a String, and which are read-only?
6. Why do `APPEND` and `SETRANGE` leave existing TTLs intact without extending them, whereas a plain `SET` can drop the TTL?
7. If two Java instances both want to append to the end of a String, why is `STRLEN` then `SETRANGE` riskier than `APPEND`?
8. When data is multi-field JSON and one field needs updating, why are a Hash or full DTO rewrite usually better than `SETRANGE`?

**Key takeaway:** `APPEND` appends bytes to the end of a String; `STRLEN` counts **bytes**; `GETRANGE` slices bytes with an **inclusive end index** and supports negative indices; `SETRANGE` **overwrites** at a non-negative offset and zero-pads gaps with `0x00`. Commands that modify an existing String normally **preserve TTL** without extending it. In systems using Redis for caching, temporary state, counters, and Java clients, understanding the distinction between **bytes, characters, atomic commands, and multi-command sequences** is essential for safe design and accurate performance measurement.
