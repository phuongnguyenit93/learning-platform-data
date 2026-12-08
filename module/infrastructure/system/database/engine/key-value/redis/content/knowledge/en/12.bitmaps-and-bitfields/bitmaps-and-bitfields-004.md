# BITOP and Combining Multiple Bitmaps in Redis

A Bitmap in Redis is a way of using the **bits of a String value** to represent binary states. Instead of creating a separate key for each student and each day, a system can use a bit at a designated position to record "was active", "completed the lesson", or "belongs to the target group". When these state sets need to be combined, **`BITOP`** performs bitwise **AND, OR, XOR, and NOT** operations directly on Redis.

For example, an online learning platform wants to answer: "How many students both logged in **and** completed the lesson?", "How many students had **at least one** of the two activities?", or "Who appeared in **only one** set?". If the bitmaps use the same mapping from students to bit positions, those questions can be answered with `BITOP` followed by `BITCOUNT` without transferring the entire student list to Java.

This lesson belongs to the **Bitmaps and Bitfields** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`. It focuses on combining multiple bitmaps, understanding result length, missing data, TTL, performance, Redis Cluster, and architectural trade-offs. These operations write data to String keys; they **do not** automatically solve ID mapping, consistency between Redis and a database, persistence, replication, or cache invalidation.

## 1. Review: A Redis Bitmap Is a String Viewed as Bits

Redis has no standalone `bitmap` type. Bitmaps are stored inside **Strings**, and commands such as `SETBIT`, `GETBIT`, `BITCOUNT`, `BITFIELD`, and `BITOP` operate on the bytes of that String. Thus:

```redis
SETBIT lab:bitmap:intro 0 1
SETBIT lab:bitmap:intro 3 1
TYPE lab:bitmap:intro
STRLEN lab:bitmap:intro
BITCOUNT lab:bitmap:intro
GETBIT lab:bitmap:intro 0
GETBIT lab:bitmap:intro 3
```

Expected output:

- `TYPE` returns `string`, not `bitmap`.
- `STRLEN` returns **1 byte** because the highest used bit is offset 3, which fits inside the first byte.
- `BITCOUNT` returns **2** because exactly two bits equal 1.
- `GETBIT ... 0` and `GETBIT ... 3` both return `1`.

### Bit Offsets Are Not Byte Offsets

Redis numbers bits starting from **0**. Within each byte, the **highest-order** bit (most significant bit) is numbered first:

```text
Bit offset:     0 1 2 3 4 5 6 7 | 8 9 10 11 12 13 14 15
Byte index:     0 0 0 0 0 0 0 0 | 1 1  1  1  1  1  1  1

SETBIT key 0 1 -> first byte is 10000000 (0x80)
SETBIT key 7 1 -> first byte is 00000001 (0x01)
SETBIT key 8 1 -> second byte is 10000000
```

One byte holds 8 bits; the first 8 positions are offsets `0..7`, followed by `8..15`. If you run `SETBIT key 1000000 1`, Redis must create a String value long enough to cover that offset, even if most bits in between are 0. **Very large yet sparse student IDs can cause abnormal memory growth**; do not use database IDs directly as offsets without evaluating their distribution.

Across all bitmaps being combined, **the same offset must carry the same meaning**. If offset 7 in the activity bitmap represents student 42 while in the completion bitmap it represents student 99, the `AND` or `OR` result is still valid at the byte level yet **wrong at the business level**.

## 2. What Does BITOP Do and Return?

Syntax:

```text
BITOP AND destkey srckey [srckey ...]
BITOP OR  destkey srckey [srckey ...]
BITOP XOR destkey srckey [srckey ...]
BITOP NOT destkey srckey
```

| Operation | Rule at each bit position | Example need |
| --- | --- | --- |
| **AND** | Result is 1 **only when every source** has bit 1 | Students both online **and** completed |
| **OR** | Result is 1 when **at least one source** has bit 1 | Had online activity **or** completed |
| **XOR** | Result is 1 when the number of sources with bit 1 is **odd** | For two sets: belongs to **exactly one** set |
| **NOT** | Flips every bit 0 ↔ 1 of **a single source** | Build a complement mask within the source's byte range |

**`BITOP` does not return the count of 1 bits.** It writes the result to `destkey` and returns the **byte length of the resulting String**. To count matching members, call `BITCOUNT destkey`; to inspect a specific offset, call `GETBIT destkey offset`.

Additional properties:

1. Sources and destination are all **Redis Strings**. If a source key is a Hash, Set, List, or Sorted Set, the command returns `WRONGTYPE`.
2. `AND`, `OR`, and `XOR` accept one or more source keys; `NOT` requires **exactly one** source because it is a unary negation.
3. `BITOP` **overwrites** the previous value of the destination. Never pick an important source key or a key holding unrelated data as the destination without a replacement plan.
4. When sources have different lengths, Redis computes the result over the length of **the longest source**, treating missing bits of shorter sources as **0**. For `NOT`, the result length equals the length of the single source.
5. A **nonexistent** source is treated as having 0 bits during the operation. When combining multiple sources, your business logic must distinguish "missing data because uninitialized" from "every bit genuinely equal to 0".

In Redis Cluster, all source and destination keys of a multi-key `BITOP` must be routed to satisfy the **same hash slot** rule. Section 10 explains choosing hash tags and partitioning trade-offs.

## 3. Main Example: Two Bitmaps Sharing a Mapping Table

A classroom system can maintain a stable mapping table from bit index to student ID:

| Bit offset | Illustrative student ID |
| ---: | --- |
| 0 | `student:7` |
| 2 | `student:8` |
| 4 | `student:12` |
| 5 | `student:15` |
| 6 | `student:20` |

Other offsets in the first byte currently **have no assigned student**. This mapping table must be managed in a store with appropriate durability; Redis does not create or protect the "offset ↔ ID" relationship automatically.

Let:

- Bitmap **A = active**: offsets `0, 2, 4, 6` equal 1.
- Bitmap **B = completed**: offsets `2, 4, 5` equal 1.

Create both bitmap Strings via Redis CLI in a dedicated practice environment:

```redis
DEL lab:bitmap:active lab:bitmap:completed
SETBIT lab:bitmap:active 0 1
SETBIT lab:bitmap:active 2 1
SETBIT lab:bitmap:active 4 1
SETBIT lab:bitmap:active 6 1

SETBIT lab:bitmap:completed 2 1
SETBIT lab:bitmap:completed 4 1
SETBIT lab:bitmap:completed 5 1

BITCOUNT lab:bitmap:active
BITCOUNT lab:bitmap:completed
STRLEN lab:bitmap:active
STRLEN lab:bitmap:completed
```

`BITCOUNT` returns **4** and **3** respectively; each String is **1 byte** long. The bytes are:

```text
Offset             0 1 2 3 4 5 6 7
Active      (A)    1 0 1 0 1 0 1 0  = 10101010 = 0xAA = 170
Completed   (B)    0 0 1 0 1 1 0 0  = 00101100 = 0x2C =  44
```

You can inspect the integer value of the first byte with Bitfield:

```redis
BITFIELD lab:bitmap:active GET u8 0
BITFIELD lab:bitmap:completed GET u8 0
```

`BITFIELD ... GET u8 0` interprets the 8 bits at offset 0 as an unsigned integer; the results are **170** and **44**. When `GET` returns raw binary data, do not rely on terminal character rendering to guess bytes.

## 4. BITOP AND — Intersection of State Sets

If an API needs those who are **both active and completed**:

```redis
BITOP AND lab:bitmap:both lab:bitmap:active lab:bitmap:completed
BITCOUNT lab:bitmap:both
GETBIT lab:bitmap:both 2
GETBIT lab:bitmap:both 5
BITFIELD lab:bitmap:both GET u8 0
```

Result:

```text
A             10101010
B             00101100
A AND B       00101000 = 0x28 = 40
Offset = 1:         2, 4
```

`BITOP` returns **1** because the result String is 1 byte long; `BITCOUNT` returns **2** because only offsets **2 and 4** are 1 in both sources. `GETBIT ... 2` returns 1, while `GETBIT ... 5` returns 0. `BITFIELD` returns the integer **40**.

`AND` is especially useful when **multiple** condition groups share the same offset mapping—for example, learners who opened the lesson, passed the quiz, and hold access permission:

```text
BITOP AND result key:opened key:passed key:authorized
```

This is a syntax illustration, not a complete authorization design: critical permission data must be updated consistently from an authoritative source. **A stale cached bitmap does not by itself constitute safe authorization proof.**

## 5. BITOP OR — Union of Sets

To find those who performed **at least one** of the two actions:

```redis
BITOP OR lab:bitmap:either lab:bitmap:active lab:bitmap:completed
BITCOUNT lab:bitmap:either
BITFIELD lab:bitmap:either GET u8 0
GETBIT lab:bitmap:either 5
```

```text
A             10101010
B             00101100
A OR B        10101110 = 0xAE = 174
Offset = 1:   0, 2, 4, 5, 6
```

The `BITOP` result is **1 byte** long, `BITCOUNT` equals **5**, and `BITFIELD ... GET u8 0` equals **174**. This matches the set identity:

\[
|A \cup B| = |A| + |B| - |A \cap B| = 4 + 3 - 2 = 5
\]

An application can use `OR` to merge activity bitmaps across multiple days, provided time window, tenant, cohort, and mapping-table version are clearly defined. If bitmaps do not share the same ID set, the merged result is wrong even though bitwise arithmetic still runs.

## 6. BITOP XOR — Differing Positions

With **two** bitmaps, `XOR` represents elements present in **exactly one** set:

```redis
BITOP XOR lab:bitmap:only-one lab:bitmap:active lab:bitmap:completed
BITCOUNT lab:bitmap:only-one
BITFIELD lab:bitmap:only-one GET u8 0
```

```text
A             10101010
B             00101100
A XOR B       10000110 = 0x86 = 134
Offset = 1:   0, 5, 6
```

`BITCOUNT` returns **3**. Offsets 2 and 4 appear in both A and B, so they are excluded by `XOR`.

**Caution with three or more bitmaps:** `XOR` no longer means "belongs to exactly one set". With three sources, an offset equal to 1 in **all three** sets still evaluates to 1 (three is odd). With multiple sources, `XOR` is suited for checking **parity**, not "select users with only one activity type" in general.

To check "exactly one of three conditions", you must build appropriate logic—such as bounded combinations of intersections and complements, or counting conditions per offset. You cannot infer it directly from a multi-source `XOR`.

## 7. BITOP NOT — Bit Inversion and the Unused-Bit Trap

`NOT` performs bitwise inversion **across the bytes actually present** in a single source. It does **not** know how many valid IDs the bitmap represents.

```redis
BITOP NOT lab:bitmap:not-active lab:bitmap:active
BITCOUNT lab:bitmap:not-active
BITFIELD lab:bitmap:not-active GET u8 0
```

```text
A             10101010
NOT A         01010101 = 0x55 = 85
Offset = 1:   1, 3, 5, 7
```

The result is 1 byte long, and `BITCOUNT` = **4**. However, in Section 3's mapping table, offsets 1, 3, and 7 **do not even correspond to any student**. Reading "NOT active" as "four absent students" would count offsets **outside the valid student set**.

### Counting Inactive Users Requires a Universe Mask

Let **U** be the bitmap of valid student offsets within the target scope. To compute valid yet inactive users:

\[
U \setminus A = U \land \neg A
\]

If bitmaps U and A have the same length, you can take `NOT` on A and `AND` with U. However, if their lengths differ, that approach easily causes padding bugs. An alternative using intersection and `XOR`, which does not rely on inverting nonexistent bytes, is:

\[
U \setminus A = U \oplus (U \land A)
\]

```redis
BITOP AND lab:bitmap:intersect lab:bitmap:universe lab:bitmap:active
BITOP XOR lab:bitmap:universe-not-active lab:bitmap:universe lab:bitmap:intersect
BITCOUNT lab:bitmap:universe-not-active
```

These commands illustrate the **formula**; you must populate `lab:bitmap:universe` with the exact valid offsets first to get a meaningful business result. If a source is missing, Redis treats it as all 0 bits, which may yield unexpected results. Since these are two separate commands, concurrent writes between them can cause inconsistency; Section 10 explains how to handle this.

Do not mistake `NOT` for "inverting an entire 2³²-bit bitmap". It only flips bits in **the existing source byte string**, without expanding to every possible offset.

## 8. Different Lengths, Missing Keys, and Set Difference

### 8.1. How Does BITOP Handle Sources of Different Lengths?

Suppose:

```redis
DEL lab:bitmap:long lab:bitmap:short
SETBIT lab:bitmap:long 0 1
SETBIT lab:bitmap:long 15 1
SETBIT lab:bitmap:short 0 1
STRLEN lab:bitmap:long
STRLEN lab:bitmap:short
```

`long` is **2 bytes** (positions 0 and 15 equal 1), while `short` is **1 byte** (only position 0 equals 1).

```redis
BITOP AND lab:bitmap:long-and-short lab:bitmap:long lab:bitmap:short
STRLEN lab:bitmap:long-and-short
BITCOUNT lab:bitmap:long-and-short
GETBIT lab:bitmap:long-and-short 0
GETBIT lab:bitmap:long-and-short 15
```

`BITOP` returns **2** (result byte count), `STRLEN` returns **2**, `BITCOUNT` returns **1**, bit 0 is 1, and bit 15 is 0. Under `AND`, the second byte is treated as 0 from `short`, so bit 15 disappears.

Running `OR` on those two sources preserves bits 0 and 15 (count 2), whereas `XOR` leaves only bit 15 (count 1). **Result length does not reflect the number of 1 bits**; even a result filled entirely with zero bytes can span many bytes.

### 8.2. Nonexistent Sources

If a source key does not exist, Redis treats all its bits as 0:

```redis
DEL lab:bitmap:missing
BITOP AND lab:bitmap:and-missing lab:bitmap:active lab:bitmap:missing
BITCOUNT lab:bitmap:and-missing
BITOP OR lab:bitmap:or-missing lab:bitmap:active lab:bitmap:missing
BITCOUNT lab:bitmap:or-missing
```

`AND` gives `BITCOUNT` = **0**, while `OR` preserves the four bits of `active`, giving `BITCOUNT` = **4**. This is convenient when a daily bitmap has not been created yet, but it can **mask data-ingestion failures** if the system treats "no key" as "nobody was active".

### 8.3. Computing Difference A Minus B Without the NOT Length Trap

To find users who are **active but not completed**, we want:

\[
A \setminus B = A \land \neg B
\]

However, `NOT B` only flips **the existing bytes of B**. If A is 2 bytes long and B is 1 byte long, `NOT B` is still only 1 byte long. `AND A (NOT B)` treats the missing byte of the second operand as 0, accidentally dropping A's users beyond B's length.

A safer formula when two bitmaps may differ in length:

\[
A \setminus B = A \oplus (A \land B)
\]

```redis
BITOP AND lab:bitmap:common lab:bitmap:active lab:bitmap:completed
BITOP XOR lab:bitmap:active-only lab:bitmap:active lab:bitmap:common
BITCOUNT lab:bitmap:active-only
GETBIT lab:bitmap:active-only 0
GETBIT lab:bitmap:active-only 6
```

With Section 3's data, the result has offsets **0 and 6**; `BITCOUNT` returns **2**. The second `XOR` leaves A's bits not in B untouched while clearing shared bits. If you need a consistent snapshot while sources may be written concurrently, coordinate the two operations inside an appropriate transaction or script; do not assume **two** separate `BITOP` commands are atomic at the workflow level.

## 9. Key Scope, TTL, and Destination Data

### 9.1. BITOP Creates or Overwrites the Destination Key

`BITOP` does not merely "return a temporary bitmap". It **writes the result into the destination key**, a String readable via `GETBIT`, `BITCOUNT`, `STRLEN`, or usable in another `BITOP`:

```redis
BITOP AND lab:bitmap:report:both lab:bitmap:active lab:bitmap:completed
TYPE lab:bitmap:report:both
STRLEN lab:bitmap:report:both
BITCOUNT lab:bitmap:report:both
```

If the destination key already holds data, the command replaces its value. Old data is **not appended**; `BITOP` creates no live link between sources and destination. When sources are subsequently updated, the destination **does not update automatically**. The application must recompute the result bitmap when fresh data is needed.

### 9.2. TTL of Sources and Destination

`BITOP` reads source data at command execution time; it **does not refresh TTL** on sources. The destination key is overwritten as a fresh result: **do not expect the destination's previous TTL to be preserved**. If a result should only live temporarily, explicitly set a TTL after computing it:

```redis
BITOP OR lab:bitmap:report:any lab:bitmap:active lab:bitmap:completed
EXPIRE lab:bitmap:report:any 300
TTL lab:bitmap:report:any
```

This example sets a 300-second TTL on **the computed result**, without altering either source bitmap's TTL. `BITCOUNT` only reads the result and does not extend its TTL. When recomputing `BITOP` into the same destination key, apply a fresh expiration according to application policy, even if the key previously had a TTL.

**Beware of the time window between `BITOP` and `EXPIRE`**: these are two separate commands. If the client fails after the first command, the destination key may persist with no expiration. If this is a critical operational constraint, consider a Redis `MULTI`/`EXEC` transaction or script over **same-slot keys** in Redis Cluster; this still does not replace error handling and recovery.

### 9.3. Do Not Reuse a Source Key as the Destination If You Want to Keep the Source

`BITOP` allows naming one of the sources as the destination in supported Redis contexts, after which that source's value becomes **the result**. To simplify debugging and avoid losing original bitmaps, place derived keys in a separate namespace such as `lab:bitmap:report:*` or `lab:bitmap:tmp:*`, and clean them up after use.

## 10. Atomicity, Multiple Sources, and Redis Cluster

### 10.1. One BITOP Is One Atomic Command

On a Redis primary, the command:

```redis
BITOP AND lab:bitmap:both lab:bitmap:active lab:bitmap:completed
```

executes as **a single Redis command**, with no other client commands interleaved while Redis computes the result. However, if the application writes to two source bitmaps using two separate commands, there can be a window where A is updated while B is not yet updated. A `BITOP` running in that window reflects **the current state of the source keys**, not a guarantee that a business transaction finished on both sides.

```mermaid
sequenceDiagram
    participant J as Java service
    participant R as Redis
    J->>R: SETBIT active offset 1
    Note over J,R: completed has not been updated yet
    J->>R: BITOP AND result active completed
    R-->>J: Number of bytes written
    J->>R: SETBIT completed offset 1
    Note over J,R: old result does not auto-update
```

If you need a consistent snapshot across **multiple writes** belonging to one business action, design post-commit publishing, data versioning, transactions, or scripts as appropriate. `MULTI`/`EXEC` does not create a distributed transaction with PostgreSQL and does not roll back earlier succeeded commands if a later command fails during execution.

### 10.2. Cluster Requires Keys to Share the Same Hash Slot

Redis Cluster distributes keys across **hash slots**. Because `BITOP` reads multiple sources and writes one destination, all keys in the command must route to the **same slot**. With arbitrary key names, a cluster can return `CROSSSLOT Keys in request don't hash to the same slot`.

One way to co-locate related bitmaps is a shared **hash tag**:

```text
edu:v1:bitmap:{course42:20261129}:active
edu:v1:bitmap:{course42:20261129}:completed
edu:v1:bitmap:{course42:20261129}:both
```

Because the `{...}` substring is identical, all three keys land in the same hash slot. Example command:

```redis
BITOP AND edu:v1:bitmap:{course42:20261129}:both edu:v1:bitmap:{course42:20261129}:active edu:v1:bitmap:{course42:20261129}:completed
```

If you need to combine bitmaps across **multiple days**, keys tagged per day will live in different slots; design tags around the operational grouping or aggregate at the application layer. **Never force all data for every tenant and every day into one hash tag**: a single hot slot defeats load distribution across Redis Cluster.

## 11. Complexity, Memory, and Scalability

`BITOP` operates on raw byte arrays, not Set element counts. Execution time depends on the byte size of the largest bitmap and the number of source keys combined; Redis generally describes it as **O(N)** in the length of the longest source for a fixed number of sources. In practice, more sources mean more bytes read and processed.

| Issue | Impact | Risk mitigation |
| --- | --- | --- |
| Very large, sparse student offsets | String expands to cover offset, padded with 0 bits | Use dense internal IDs / stable mapping table, bound offsets |
| One abnormally long source | Result grows to longest source length even if few 1 bits exist | Monitor `STRLEN` and validate input bounds |
| Many sources or huge bitmaps | `BITOP` occupies CPU time and increases latency for other requests | Partition data, batch compute, benchmark under realistic load |
| Creating many result keys without TTL | RAM grows from uncollected intermediate reports | Naming policies, TTLs, and `UNLINK` on result keys |
| Reading back offsets one by one via `GETBIT` | Many network round trips | Use `BITCOUNT` for counts; aggregate/batch at appropriate layer |
| One bitmap accessed too frequently | Hot key on one primary/slot | Shard by day/cohort/tenant while weighing aggregation trade-offs |

A Redis String can reach **512 MiB** in many standard configurations, with bitmap offset limits matching the String bit space. Never treat that theoretical ceiling as a target size: a handful of huge bitmaps plus result keys can sharply increase RAM, AOF/RDB cost, replication traffic, network load, and failover time.

Useful diagnostic commands on lab bitmaps:

```redis
TYPE lab:bitmap:active
STRLEN lab:bitmap:active
BITCOUNT lab:bitmap:active
MEMORY USAGE lab:bitmap:active
INFO memory
INFO stats
```

`BITCOUNT` across an entire bitmap scans according to byte length, so avoid calling it continuously on very large keys without measurement and result caching. `MEMORY USAGE` estimates a single key's footprint; it does not reflect total system memory overhead. Also measure p95/p99 latency and bytes transferred between Redis and Java on the client side.

## 12. Choosing Bitmap/BITOP vs. Set, Sorted Set, and Database

Bitmaps are especially sensible when items map to **integer, stable, relatively dense offsets**, and the workload centers on yes/no states and union/intersection/XOR operations.

| Requirement | Suggested tool | Reason |
| --- | --- | --- |
| Count users meeting two conditions simultaneously | Bitmap + `BITOP AND` + `BITCOUNT` | Compact bitwise operations when ID mapping is valid |
| Count users belonging to at least one of several groups | Bitmap + `BITOP OR` | Avoids returning full ID lists to the application |
| Check whether one ID belongs to a group | `GETBIT` if offset is known, or `SISMEMBER` for String IDs | Weigh the cost of managing offset mappings |
| Non-contiguous ID lists with arbitrary additions/removals | Redis Set | Does not require small contiguous offset mapping |
| Ranking by score or timestamp | Redis Sorted Set | Supports scores and rank/score queries |
| Storing event logs with IDs and consumers | Redis Streams | Structured entries and consumer delivery |
| Complex reporting, multi-table joins, transactional source of truth | Appropriate database / search engine | Querying and constraints beyond bitmaps |

**BITOP does not automatically produce a list of IDs.** To resolve each 1 bit back to a student, you must scan the set offsets and look up the IDs in your mapping table. If element counts are small or ID lists are frequently returned, a Set is often far simpler.

If the bitmap is only a **fast read index** over enrollment/attendance stored in a database, define how to rebuild it after Redis data loss, expiration, or failover. A bitmap result can be bitwise-accurate yet still **stale relative to business state**.

## 13. Java Application Integration Example

Suppose an API needs to count users who are both active and completed on a given day. Java-side workflow:

```text
1. Identify course/day/tenant.
2. Use the shared stable studentId -> bitOffset mapping.
3. Read/write both bitmaps at the same offsets.
4. Run BITOP AND to write the destination key in the same slot (for Redis Cluster).
5. Run BITCOUNT on the destination key to get the count.
6. Attach a TTL to the destination key or delete the temporary key when done.
7. Record metrics and handle Redis errors.
```

**Pseudocode** for the Java layer (API names differ across Jedis, Lettuce, and Spring Data Redis):

```java
// Pseudocode: adapt method names to your Java Redis client.
String active = "edu:bitmap:{course42:day29}:active";
String completed = "edu:bitmap:{course42:day29}:completed";
String both = "edu:bitmap:{course42:day29}:both";

long studentOffset = offsetRegistry.lookup(7L); // stable mapping with bounds check
redis.setbit(active, studentOffset, true);

long outputBytes = redis.bitop(AND, both, active, completed);
long count = redis.bitcount(both);
redis.expire(both, 300);

// outputBytes is byte length; count is the number of 1 bits.
```

**Do not copy this pseudocode expecting a compilable Java program as-is.** Jedis, Lettuce, and Spring Data Redis differ in class names, enums, offset types, pipelining APIs, and `BITOP` method signatures across versions; consult the official docs for your exact client version. More importantly, `studentOffset` mapping must stay consistent across all Java instances and **all bitmaps being combined**. Never use String `hashCode()` or positions in a mutable list as business offsets.

Calling `SETBIT`, `BITOP`, and `EXPIRE` are separate steps; timeouts can happen after one step has already executed. On retries, account for intermediate state, cap temporary keys, and ensure reports can be recomputed without corrupting source data. `BITOP` can recompute from sources, though reports do not form a frozen snapshot while sources keep changing.

## 14. Self-Check Lab

Run only on a **dedicated practice Redis instance**. Example spinning up a Redis container with Docker (without exposing ports on the host):

```bash
docker pull redis:7.4
docker run --name redis-bitop-lab --rm -d redis:7.4
docker exec redis-bitop-lab redis-cli PING
docker exec -it redis-bitop-lab redis-cli
```

The `redis` blocks below are entered inside an interactive `redis-cli` session. Redis 7.4 supports `BITOP` and all basic commands in this lesson. If a container with that name already exists, confirm it is your lab before stopping or removing it. Never run against production Redis.

### Exercise A — Creating Two Sources and Measuring in Bytes

```redis
DEL lab:bitmap:exercise:a lab:bitmap:exercise:b
SETBIT lab:bitmap:exercise:a 0 1
SETBIT lab:bitmap:exercise:a 2 1
SETBIT lab:bitmap:exercise:a 4 1
SETBIT lab:bitmap:exercise:a 6 1
SETBIT lab:bitmap:exercise:b 2 1
SETBIT lab:bitmap:exercise:b 4 1
SETBIT lab:bitmap:exercise:b 5 1
BITFIELD lab:bitmap:exercise:a GET u8 0
BITFIELD lab:bitmap:exercise:b GET u8 0
```

Expected integers are **170** and **44** respectively.

### Exercise B — Computing Intersection, Union, XOR, and NOT

```redis
BITOP AND lab:bitmap:exercise:and lab:bitmap:exercise:a lab:bitmap:exercise:b
BITOP OR  lab:bitmap:exercise:or  lab:bitmap:exercise:a lab:bitmap:exercise:b
BITOP XOR lab:bitmap:exercise:xor lab:bitmap:exercise:a lab:bitmap:exercise:b
BITOP NOT lab:bitmap:exercise:not lab:bitmap:exercise:a
BITCOUNT lab:bitmap:exercise:and
BITCOUNT lab:bitmap:exercise:or
BITCOUNT lab:bitmap:exercise:xor
BITCOUNT lab:bitmap:exercise:not
```

Each `BITOP` returns **1 byte**. The four `BITCOUNT` commands return **2, 5, 3, and 4** respectively. Explain why the four `BITCOUNT` outputs differ while the resulting byte lengths are equal.

### Exercise C — Comparing Short and Long Sources

```redis
DEL lab:bitmap:exercise:long lab:bitmap:exercise:short
SETBIT lab:bitmap:exercise:long 0 1
SETBIT lab:bitmap:exercise:long 15 1
SETBIT lab:bitmap:exercise:short 0 1
BITOP AND lab:bitmap:exercise:mixed lab:bitmap:exercise:long lab:bitmap:exercise:short
STRLEN lab:bitmap:exercise:mixed
BITCOUNT lab:bitmap:exercise:mixed
GETBIT lab:bitmap:exercise:mixed 15
```

`STRLEN` is **2** (matching the longer source), `BITCOUNT` is **1**, and bit 15 is **0** because the shorter source lacks a second byte. Try `BITOP OR` and `BITOP XOR` on those same two sources to test your predictions before checking the output.

### Exercise D — Recomputing Reports When Sources Change

```redis
BITOP AND lab:bitmap:exercise:snapshot lab:bitmap:exercise:a lab:bitmap:exercise:b
BITCOUNT lab:bitmap:exercise:snapshot
SETBIT lab:bitmap:exercise:a 5 1
BITCOUNT lab:bitmap:exercise:snapshot
BITOP AND lab:bitmap:exercise:snapshot lab:bitmap:exercise:a lab:bitmap:exercise:b
BITCOUNT lab:bitmap:exercise:snapshot
```

Expected: the initial snapshot's `BITCOUNT` is **2**; right after A changes, the snapshot **is still 2**; after recomputing `BITOP`, the snapshot becomes **3** (offsets 2, 4, 5). This proves a `BITOP` result is **a materialized value at execution time**, not a dynamically syncing view.

### Cleaning Up Exactly the Created Data

```redis
UNLINK lab:bitmap:intro lab:bitmap:active lab:bitmap:completed lab:bitmap:both lab:bitmap:either lab:bitmap:only-one lab:bitmap:not-active lab:bitmap:universe lab:bitmap:intersect lab:bitmap:universe-not-active lab:bitmap:long lab:bitmap:short lab:bitmap:long-and-short lab:bitmap:missing lab:bitmap:and-missing lab:bitmap:or-missing lab:bitmap:common lab:bitmap:active-only lab:bitmap:report:both lab:bitmap:report:any lab:bitmap:exercise:a lab:bitmap:exercise:b lab:bitmap:exercise:and lab:bitmap:exercise:or lab:bitmap:exercise:xor lab:bitmap:exercise:not lab:bitmap:exercise:long lab:bitmap:exercise:short lab:bitmap:exercise:mixed lab:bitmap:exercise:snapshot
```

`UNLINK` deletes only the named keys; its return count may be lower than the number of names listed because some were illustrative or already nonexistent. Never run `FLUSHDB`/`FLUSHALL` on a shared Redis instance. Type `exit` to leave CLI, then run `docker stop redis-bitop-lab` on the host terminal if you started the lab container.

## 15. Common Pitfalls and Self-Check Questions

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| `BITOP AND` returns 1 while `BITCOUNT` returns 2 | Confusing bytes written with count of 1 bits | Check `STRLEN`, `BITCOUNT`, and bit diagram |
| `AND` yields too few users | One source missing, expired TTL, or mismatched offset mapping | Check `EXISTS`, `STRLEN`, `TTL`, and mapping table |
| `NOT` counts "nonexistent" IDs | Inverted 0 bits at unassigned offsets | Use a universe mask or controlled set difference |
| `AND NOT` on mismatched lengths yields wrong result | `NOT` produces only the negated source's byte length, missing higher bytes | Use `A XOR (A AND B)` or proper padding/masking |
| `BITOP` returns `CROSSSLOT` | Sources and destination reside in different slots | Use sensible hash tags for the co-computed key group |
| `WRONGTYPE` | Source or destination has unexpected type | Check `TYPE` and key naming conventions |
| Result key does not change when sources change | `BITOP` materializes a point-in-time snapshot | Re-run the operation or schedule report refreshes |
| Stale reports linger too long | Destination key lacks TTL or cleanup | Check `TTL dest` and `EXPIRE`/`UNLINK` workflow |
| Sudden memory spike | Huge offsets, many temporary bitmaps, unbalanced source sizes | Check `STRLEN`, `MEMORY USAGE`, and RAM metrics |
| Redis latency increases during aggregation | `BITOP` on very long Strings or many sources | Benchmark realistic data, partition workload, track p95/p99 |

Answer the following questions yourself:

1. What does `BITOP` return? If a source is 2 bytes long with only 1 bit set, how do `BITOP` and `BITCOUNT` results differ?
2. Given A = `10101010` and B = `00101100`, compute by hand A AND B, A OR B, A XOR B, and NOT A; find the number of 1 bits for each.
3. Why does `BITOP NOT` take **exactly one** source? Does it inherently know which offsets belong to valid students?
4. When A is two bytes and B is one byte, how does Redis treat B's missing bits? What advantage does `A XOR (A AND B)` offer for set difference?
5. If a source key does not exist, what do `AND` and `OR` yield? Can you conclude with certainty from that alone that "nobody was active"?
6. Why must the online bitmap and completed bitmap use **the exact same bit offset → student ID mapping**?
7. What hash-slot requirement applies to `BITOP` in Redis Cluster? Why should you avoid placing all bitmaps for every tenant in one slot?
8. Why does a `BITOP` result not update automatically after new `SETBIT` calls on a source? How should reporting workflows be designed?
9. If using `NOT active` to count absent students, how must the universe set be defined so unassigned offsets are excluded?
10. When a bitmap spans millions of bytes with only a few 1 bits, how should memory, latency, and switching to a Set be evaluated?

**Key takeaway:** `BITOP` combines **bitmap Strings** bitwise with `AND` (intersection), `OR` (union), `XOR` (parity difference), and `NOT` (inversion). Results are **written to a destination key**; `BITOP`'s return value is **byte length**, while `BITCOUNT` counts 1 bits. Missing sources are treated as 0 bits, shorter sources are 0-padded during operations, `NOT` only flips the source's bytes, and offsets are only valid when all bitmaps share **the same ID mapping**. Effective operation also requires managing TTL, memory, source consistency, and Redis Cluster hash-slot co-location.
