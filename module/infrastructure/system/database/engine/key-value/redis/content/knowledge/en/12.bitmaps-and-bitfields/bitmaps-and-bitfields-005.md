# BITFIELD, Field Widths, and Signed Integers in Redis

## 1. What Problem Does BITFIELD Solve?

Redis is a key-value data store supporting Strings, Hashes, Sets, Sorted Sets, Streams, and bit-level operations. Within module `DATABASE_ENGINE_KEY_VALUE_REDIS`, these structures are used to design caches, counters, state data, TTL-managed systems, persistence, replication, clustering, and Java applications.

A Redis String does not only store text: it is a **sequence of bytes**. When an application needs to store many small numbers—such as statuses 0–3, retry attempts capped at 15, or sensor readings 0–255—each value can be placed into a **fixed-width bit field** inside the same String. The `BITFIELD` command lets you **read, write, and increment/decrement** such fields without fetching the whole String into Java and patching bits manually.

Example of one key holding two unsigned 8-bit counters:

```text
Redis key: device:42:metrics          TYPE = string

                  Byte 0           Byte 1
             +----------------+----------------+
Bit offset   | 0 .......... 7 | 8 ......... 15 |
             +----------------+----------------+
Field        | attempts (u8)  | failures (u8)  |
Value        |       12       |        3       |

Operations:
  GET u8 #0             -> 12
  GET u8 #1             -> 3
  INCRBY u8 #1 1        -> 4
```

This keeps multiple small fields in one String and updates them in a single Redis command. Still, saving payload bytes does not automatically mean lower system-wide cost: you must account for **key overhead**, schema complexity, value-range limits, and concurrent update costs.

### Lesson Objectives

After completing this lesson, you will be able to:

1. Explain `BITFIELD` syntax and the `GET`, `SET`, and `INCRBY` subcommands.
2. Distinguish `uN` (unsigned) from `iN` (signed) encodings and calculate valid ranges from bit width.
3. Understand 0-based **bit offsets** and `#index` field-width addressing.
4. Decode negative integers using **two's complement** and see how the same bit pattern differs under signed vs. unsigned reads.
5. Predict exact behavior of `WRAP`, `SAT`, and `FAIL` overflow modes—both return values and resulting state.
6. Use `BITFIELD_RO`, handle missing keys, overlapping fields, memory allocation, atomicity, and Redis Cluster.
7. Design packed-field schemas and integrate them safely in Java.

## 2. BITFIELD Operates on Redis Strings, Not a Separate Data Type

Redis stores `BITFIELD` data inside a **binary Redis String**. It does not create a distinct `bitfield` key type:

```redis
BITFIELD lab:bf:device SET u8 #0 12 SET u8 #1 3
TYPE lab:bf:device
STRLEN lab:bf:device
```

If the key did not exist yet, those two writes create a **2-byte** String. `TYPE` returns `string`, and `STRLEN` returns `2`, not the number of fields. Redis stores neither the names `attempts` and `failures` nor metadata stating byte 0 is `u8`: **the application is responsible for maintaining the schema and interpreting the bits**.

Related bit commands:

| Command | Operational scope | When to use |
|---|---|---|
| `GETBIT key offset` | Read **one bit** | Boolean flags, on/off states |
| `SETBIT key offset value` | Set **one bit** | Presence/flag bitmaps |
| `BITCOUNT key` | Count bits equal to 1 | Count enabled flags in a String |
| `BITFIELD key ...` | Read/write/increment **multi-bit fields** | Small counters, state fields, compact data |
| `BITFIELD_RO key GET ...` | Read-only multi-bit fields | Read-only app paths or replicas |

`BITFIELD` is not an automatic JSON compressor, does not parse integers out of text strings like `"123"`, and has no field-name directory like a Hash. It views the entire String as a raw bit array addressed by offset.

## 3. Syntax and Subcommands of BITFIELD

General syntax:

```text
BITFIELD key
  [GET encoding offset]
  [[OVERFLOW WRAP|SAT|FAIL]
     <SET encoding offset value | INCRBY encoding offset increment> ...]
  ...
```

Multiple subcommands can be combined in a single command:

```redis
BITFIELD lab:bf:counter
  SET u8 #0 10
  SET i8 #1 -2
  GET u8 #0
  GET i8 #1
  INCRBY u8 #0 5
```

Each line above is part of **one Redis command**; in `redis-cli`, put them all on one line or use an appropriate input mode:

```bash
redis-cli DEL lab:bf:counter
redis-cli BITFIELD lab:bf:counter SET u8 '#0' 10 SET i8 '#1' -2 GET u8 '#0' GET i8 '#1' INCRBY u8 '#0' 5
```

The logical array returned is:

```text
[0, 0, 10, -2, 15]
```

Meaning in order:

1. `SET u8 #0 10` returns the **old value** of the field, initially 0.
2. `SET i8 #1 -2` returns the old value of the second field, initially 0.
3. `GET u8 #0` reads back 10.
4. `GET i8 #1` reads back -2.
5. `INCRBY u8 #0 5` returns the **new value**, 15.

### 3.1. GET

```text
GET encoding offset
```

Reads a field of the specified bit width and numeric type **without modifying data**. The returned value is an integer in the corresponding element of the reply array.

### 3.2. SET

```text
SET encoding offset value
```

Writes `value` into the field of the specified bit width and **returns the field's old value** interpreted using that encoding. If the key does not exist yet, Redis creates a new String with unwritten bits zero-filled.

### 3.3. INCRBY

```text
INCRBY encoding offset increment
```

Reads the current integer, adds a signed increment, and writes it back **in the same operation**, then **returns the new value**. Negative increments can be used to decrement. Narrow fields reach limits quickly, so overflow modes must be chosen and understood carefully.

### 3.4. Subcommands Execute in the Order Written

All subcommands within one `BITFIELD` execute **sequentially in order of appearance**, and no other command can interleave between subcommands of the same command.

```redis
BITFIELD lab:bf:order SET u8 #0 10 GET u8 #0 INCRBY u8 #0 2 GET u8 #0
```

Assuming the key initially did not exist, the result array is `[0, 10, 12, 12]`. Swapping the order of `GET` and `SET` changes what `GET` returns. Do not merely count subcommands; match every reply element position to its exact subcommand.

Redis documentation describes individual subcommand cost as **O(1)** in the typical case. However, the cost of allocating a very large String when writing at a distant offset, or transferring large reply arrays, must still be accounted for separately.

## 4. Field Widths: uN and iN

The encoding specifies **how many bits to read** and **how to interpret those bits as an integer**:

- `uN`: *unsigned* integer of `N` bits.
- `iN`: *signed* integer of `N` bits using **two's complement**.

For general operations, Redis supports unsigned `u1` through `u63` and signed `i1` through `i64`. Unsigned 64-bit has command/return-value limits, so **do not assume `u64` behaves like `u8`** across operations. If you need unsigned integers larger than Redis Integer replies can represent, choose another design or check exact release support.

### 4.1. Representable Value Ranges

For bit width `N`:

\[
\text{uN}: 0 \le x \le 2^N-1
\]

\[
\text{iN}: -2^{N-1} \le x \le 2^{N-1}-1
\]

| Encoding | Bit count | Minimum value | Maximum value | Suitable examples |
|---|---:|---:|---:|---|
| `u1` | 1 | 0 | 1 | Boolean flag |
| `i1` | 1 | -1 | 0 | Rarely used; bit 1 means -1 |
| `u4` | 4 | 0 | 15 | Status code or counter 0–15 |
| `i4` | 4 | -8 | 7 | Small signed delta |
| `u8` | 8 | 0 | 255 | Counter 0–255, raw byte |
| `i8` | 8 | -128 | 127 | Signed byte value |
| `u16` | 16 | 0 | 65,535 | Medium unsigned integer |
| `i16` | 16 | -32,768 | 32,767 | Medium signed integer |
| `u63` | 63 | 0 | 9,223,372,036,854,775,807 | Largest unsigned field in signed 64-bit range |
| `i64` | 64 | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 | Signed 64-bit integer |

**You are not forced to pick standard machine byte widths.** With `BITFIELD` you can pick `u3`, `i5`, `u12`, `i13`, and so on to match your exact needs. However, tighter widths bring overflow bounds closer and make later schema changes harder.

### 4.2. Formula for Choosing Width

If a status has 6 distinct codes from 0 to 5, you need:

\[
\left\lceil\log_2(6)\right\rceil = 3 \text{ bits}
\]

That means `u3` covers 0–7 with two spare values. If a counter is expected to reach 1,000, `u10` only goes up to 1,023. If requirements might grow to 10,000 in the future, pick a wider encoding or plan a schema upgrade path upfront.

For signed data ranging from -20 to 20, `i5` only spans -16 to 15 and is insufficient; `i6` spans -32 to 31 and fits.

## 5. Signed Numbers and Two's Complement Representation

For signed encodings, Redis interprets bits using **two's complement**:

- The most significant bit in the field is the **sign bit**.
- If the sign bit is 0, the value is in the non-negative half of the range.
- If the sign bit is 1, the field represents a negative integer in two's complement.

Example with **4 bits**:

| Bit pattern | Read as `u4` | Read as `i4` |
|---|---:|---:|
| `0000` | 0 | 0 |
| `0001` | 1 | 1 |
| `0111` | 7 | 7 |
| `1000` | 8 | -8 |
| `1010` | 10 | -6 |
| `1101` | 13 | -3 |
| `1111` | 15 | -1 |

The same four bits `1101` can be read as 13 (unsigned) or -3 (signed). **The underlying bytes do not change**, only the interpretation changes.

### 5.1. Concrete Example with Two Ways of Reading

```bash
redis-cli DEL lab:bf:signed
redis-cli BITFIELD lab:bf:signed SET i4 0 -3
redis-cli BITFIELD_RO lab:bf:signed GET i4 0 GET u4 0 GET u8 0
```

First Redis writes `-3` into the first 4 bits as `1101`. Because a String must span whole bytes and trailing bits are zero-filled, the first byte becomes `11010000` (hex `D0`).

| Read | Result | Explanation |
|---|---:|---|
| `GET i4 0` | -3 | `1101` interpreted as signed 4-bit |
| `GET u4 0` | 13 | `1101` interpreted as unsigned 4-bit |
| `GET u8 0` | 208 | Full byte `11010000` = hex D0 |

If you change the reading encoding to `u4` without **rewriting**, Redis does not convert the stored content: it simply returns a different interpretation of the exact same bits.

### 5.2. Why i1 Is Unsuitable as a Boolean

```redis
SETBIT lab:bf:flag 0 1
BITFIELD_RO lab:bf:flag GET u1 0 GET i1 0
```

`u1` returns `1` whereas `i1` returns `-1`. For signed 1-bit, the domain only has -1 and 0, **with no +1**. Therefore, always use `u1` or `GETBIT`/`SETBIT` for binary flags.

### 5.3. Two's Complement Decoding Formula

For a bit pattern with unsigned value `r` and field width `N`:

\[
\operatorname{signed}(r,N)=
\begin{cases}
r, & r < 2^{N-1}\\
r-2^N, & r \ge 2^{N-1}
\end{cases}
\]

For example, with `r = 13` and `N = 4`, since `13 ≥ 8`, `signed = 13 - 16 = -3`.

This also explains why byte `FF` is `255` when read as `u8` and `-1` when read as `i8`. In Java, `byte` is signed by default; to interpret it as unsigned, use `value & 0xff`.

## 6. Offsets: Bit Positions Are Not Byte Positions

`BITFIELD` addresses by **bit**, starting at **0**:

```text
             Byte 0                         Byte 1
bit offset:  0  1  2  3  4  5  6  7        8  9 10 11 12 13 14 15
             |-- field A u4 ----|          |-- field C u8 -------|
                         |-- field B u4 ---|
```

Bit offset `0` is the **MSB** of the first byte. Offset `7` is the least significant bit of the first byte. Multi-bit fields are read left-to-right across the byte stream.

In `GET u8 8`, the `8` is a **bit offset**, meaning the second byte; it is not "byte number 8".

### 6.1. Explicit Offsets

```redis
BITFIELD lab:bf:packed SET u4 0 10 SET u4 4 5
BITFIELD_RO lab:bf:packed GET u4 0 GET u4 4 GET u8 0
```

Two non-overlapping fields:

```text
u4 offset 0: 1010   (10)
u4 offset 4: 0101   (5)
merged byte: 10100101 = 165 (0xA5)
```

The `GET` results in order are `[10, 5, 165]`, showing two `u4` integers packed into one byte.

### 6.2. The #index Syntax

`#index` specifies **a field index multiplied by the field's width** instead of a raw bit count:

\[
\text{bitOffset} = \text{index} \times N
\]

where `N` is the bit width of the current encoding.

| Expression | Actual bit offset | Meaning |
|---|---:|---|
| `u8 #0` | 0 | First 8-bit field |
| `u8 #1` | 8 | Second 8-bit field |
| `i16 #2` | 32 | Third 16-bit field |
| `u4 #3` | 12 | Fourth 4-bit field |
| `u3 #2` | 6 | Third 3-bit field |

Example:

```redis
BITFIELD lab:bf:three SET u8 #0 5 SET u8 #1 9 SET u8 #2 12
BITFIELD_RO lab:bf:three GET u8 #0 GET u8 #1 GET u8 #2
```

The read returns `[5, 9, 12]`.

**Warning:** `#index` multiplies by **the width of the encoding used in that specific subcommand**. Therefore `GET u8 #1` reads from bit 8, whereas `GET u16 #1` reads from bit 16. The same `#1` does not refer to the same position if the bit width changes.

### 6.3. Fields Can Cross Byte Boundaries

For example, a `u5` field starting at bit offset 6 spans bits 6–10: the last two bits of byte 0 and the first three bits of byte 1. Redis reads and writes this seamlessly because `BITFIELD` operates on a bit stream without byte-alignment restrictions.

Unaligned packing can save bytes, though debugging with `GET` or hex dumps becomes harder. Maintain a **layout diagram**, encode a schema version, and test encode/decode against shared test vectors.

## 7. Overlapping Fields: Writing One Field Can Alter Another

Redis **does not isolate** application-defined fields. If two operations address overlapping bit ranges, writing one alters the shared bits.

Example:

```bash
redis-cli DEL lab:bf:overlap
redis-cli BITFIELD lab:bf:overlap SET u8 0 0 SET u4 4 15 GET u8 0
```

Initially the byte is `00000000`. `SET u4 4 15` writes `1111` into the **lower half of the byte**, so `GET u8 0` returns `15`. Writing the 4-bit field changed the 8-bit field because their ranges overlap.

A safe layout should be documented in a table:

| Field | Encoding | Offset | Bits used | Rules |
|---|---|---:|---|---|
| `state` | `u3` | 0 | 0–2 | 0–5 used, 6–7 reserved |
| `attempts` | `u5` | 3 | 3–7 | Must not exceed 31 |
| `temperatureDelta` | `i8` | 8 | 8–15 | -128 to 127 |
| `flags` | `u8` | 16 | 16–23 | Each bit has its own meaning |

These ranges do not overlap. Total layout width is 24 bits = **3 bytes**. In production, keep an explicit schema version because widening a field from `u5` to `u6` shifts subsequent fields unless a migration plan exists.

## 8. OVERFLOW: WRAP, SAT, and FAIL

Fixed bit widths have finite bounds. Redis provides three policies when `SET` or `INCRBY` produces a value outside the encoding's range:

| Mode | Meaning | Example: `i4` at 7, increment by 1 |
|---|---|---|
| `WRAP` | Wraps around within the bit range (modulo `2^N`) | 7 → **-8** |
| `SAT` | Saturates (clamps) at the nearest boundary | 7 → **7** |
| `FAIL` | Rejects the overflowing operation without writing | Returns **null** for that operation; value stays **7** |

**The default is `WRAP`** if unspecified. `OVERFLOW` applies to subsequent `SET`/`INCRBY` subcommands **within the same `BITFIELD` command**, until another `OVERFLOW` appears; it is **not** persisted on the key. `GET` only reads data and is unaffected by overflow policies.

### 8.1. WRAP: Modulo Wrap-Around, Not an Error

```bash
redis-cli DEL lab:bf:wrap
redis-cli BITFIELD lab:bf:wrap SET i4 '#0' 7
redis-cli BITFIELD lab:bf:wrap OVERFLOW WRAP INCRBY i4 '#0' 1 GET i4 '#0'
```

The last command returns `[-8, -8]`: `INCRBY` returns the **new** value -8 and `GET` reads -8. Bit pattern `0111` (7) plus 1 becomes `1000`, which signed 4-bit interprets as -8.

Unsigned example:

```redis
BITFIELD lab:bf:unsigned SET u4 #0 15
BITFIELD lab:bf:unsigned OVERFLOW WRAP INCRBY u4 #0 1 GET u4 #0
```

The second command returns `[0, 0]`, since `u4` covers 0–15 and 15 + 1 wraps back to 0.

**Never use WRAP** for error counters or inventory if wrapping causes misinterpretation. For example, a `u8` wrapping from 255 to 0 can turn "limit exceeded" into "zero attempts so far".

### 8.2. SAT: Clamping at Safe Boundaries

```bash
redis-cli BITFIELD lab:bf:sat SET i4 '#0' 7
redis-cli BITFIELD lab:bf:sat OVERFLOW SAT INCRBY i4 '#0' 1 GET i4 '#0'
```

Result after increment is `[7, 7]`, since 7 is the maximum value of `i4`. Likewise, decrementing `i4` when it is -8 clamps at -8 under `SAT`.

`SAT` often works well for **approximate gauges, full indicators, or alert caps** where clamping is acceptable. However, it hides how many times the limit was exceeded: a counter at 255 incremented 100 more times still returns 255, so avoid `SAT` when you need the true unclipped total.

### 8.3. FAIL: Skipping the Overflowing Write

```bash
redis-cli BITFIELD lab:bf:fail SET i4 '#0' 7
redis-cli BITFIELD lab:bf:fail OVERFLOW FAIL INCRBY i4 '#0' 1 GET i4 '#0'
```

Logical result is `[null, 7]`: the increment was rejected and `GET` still reads 7. **Null here does not mean the key is missing**; it signals that the specific calculation **failed under FAIL mode**.

When Java receives a result list containing `null`, match **element positions** to subcommands. Never blindly replace `null` with 0 or retry endlessly when the field is already at its ceiling.

### 8.4. SET Is Also Subject to Overflow Policy

Overflow modes **do not apply only to INCRBY**:

```redis
BITFIELD lab:bf:set-overflow OVERFLOW SAT SET i4 #0 10 GET i4 #0
```

Assuming the key did not exist yet, `SET i4 ... 10` under `SAT` clamps and stores 7, returning `[0, 7]`.

```redis
BITFIELD lab:bf:set-overflow OVERFLOW FAIL SET i4 #0 10 GET i4 #0
```

Logical result is `[null, 7]`: the second `SET` is rejected because 10 does not fit in `i4`, leaving the prior value 7 intact.

### 8.5. FAIL Does Not Roll Back Other Operations in the Same BITFIELD

Consider a command with three operations:

```redis
BITFIELD lab:bf:partial OVERFLOW FAIL SET i4 #0 100 SET u4 #1 3 GET u4 #1
```

If the key initially does not exist, `SET i4 #0 100` fails under `FAIL`; Redis still **continues** to `SET u4 #1 3` and `GET u4 #1`. The logical response is `[null, 0, 3]`.

Therefore:

- **One `BITFIELD` command executes atomically relative to other commands**, but it does not automatically provide "all succeed or all fail" semantics across its subcommands.
- `OVERFLOW FAIL` only rejects the overflowing **subcommand**; remaining subcommands can still update data.
- If business logic requires **all-or-nothing** across multiple fields, validate all conditions upfront in a Lua script / Redis Function or pick a more suitable structure. Note that Redis scripts also do not roll back prior writes on a runtime error; structure logic so no error occurs after writes begin.

## 9. Missing Keys, Default 0 on GET, and Data Errors

For bit or bitfield reads, **nonexistent** regions are treated as 0 bits. Thus:

```bash
redis-cli DEL lab:bf:missing
redis-cli BITFIELD_RO lab:bf:missing GET u8 '#0' GET i4 '#1'
redis-cli EXISTS lab:bf:missing
```

The logical result of `BITFIELD_RO` is `[0, 0]` and `EXISTS` remains `0`. Read commands **do not create keys**. Consequently, reading 0 **does not prove** the field or key was initialized.

Compare with Hash:

- `HGET hash field` returns null if the field or Hash does not exist.
- `BITFIELD_RO key GET ...` reads a nonexistent bit range as 0. `BITFIELD` stores no metadata recording whether a field was ever written.

If your domain must distinguish "value is 0" from "uninitialized", add a **presence bit**, separate metadata (Hash/Set), schema version, or another source of truth. That presence bit must be updated consistently with the field value.

### 9.1. A Text String Can Still Be Read by BITFIELD as Bit Data

```redis
SET lab:bf:text "A"
BITFIELD_RO lab:bf:text GET u8 #0
```

The result is `65` because UTF-8 byte for `A` is hex `41`. Redis does not distinguish "text string" from "packed counters"; both are String keys. Calling `BITFIELD ... SET ...` on that key will **corrupt the text** without throwing `WRONGTYPE`.

Therefore, isolate keys by namespace and data contract, such as `bf:device:42:metrics:v1`. Never store JSON/text and bitfields in the same key.

### 9.2. Keys of Non-String Types

If a key is a Hash, List, Set, or Sorted Set, `BITFIELD`/`BITFIELD_RO` cannot treat it as a String and returns a type error, typically `WRONGTYPE`. Java applications must treat this as a **schema or command error**, never as a 0 value.

### 9.3. Distant-Offset Access: GET Is Memory-Cheaper Than SET

A Redis String is a **contiguous** byte array. Writing a field at a very high bit offset forces Redis to expand the String to include the highest written bit and **zero-fill** the gap.

For instance, in a lab environment with sufficient memory:

```bash
redis-cli DEL lab:bf:sparse
redis-cli BITFIELD_RO lab:bf:sparse GET u8 8000000
redis-cli EXISTS lab:bf:sparse
redis-cli BITFIELD lab:bf:sparse SET u8 8000000 1
redis-cli STRLEN lab:bf:sparse
```

Offset `8,000,000 bits` = `1,000,000 bytes` from the start. Writing an 8-bit field there expands the String to **1,000,001 bytes**, even though only one field is set to 1. Before the write, `GET` returned 0 and created no key.

**Risk:** if bit offsets derive directly from huge user IDs or unvalidated API input, a small operation can allocate megabytes or gigabytes and create a big key / hot key. Always validate offsets, field counts, widths, expected byte lengths, and quotas before writing.

Redis enforces maximum String size limits by version and config; never design assuming you can write at arbitrary offsets without hitting resource limits.

## 10. BITFIELD_RO: Reading Multiple Fields Safely

`BITFIELD_RO` is the **read-only** variant of `BITFIELD`, exclusively for `GET` operations:

```text
BITFIELD_RO key GET encoding offset [GET encoding offset ...]
```

Example:

```redis
BITFIELD_RO lab:bf:device GET u8 #0 GET u8 #1 GET i8 #2
```

Benefits:

- Expresses explicit **read-only** intent, preventing accidental `SET` or `INCRBY`.
- Reads multiple fields in **one command**, so all results come from the same point-in-time key state.
- Suitable for read-only connections and replicas as permitted by server and client configuration.

`BITFIELD_RO` is supported from Redis 6.0 onward; verify support on older deployments or managed services with command restrictions. It **forbids** `SET`, `INCRBY`, and `OVERFLOW`.

Using `BITFIELD key GET ...` for reads returns the same values when no writes are included; however, `BITFIELD_RO` cleanly separates read and write paths, especially with ACLs and replicas.

## 11. Atomicity, Concurrency, and Limitations

### 11.1. A Single BITFIELD Command with Multiple Subcommands Is Atomic in Execution Order

Suppose two Java workers increment two counters in the same String:

```redis
BITFIELD bf:metrics:42 INCRBY u8 #0 1 INCRBY u8 #1 1
```

Redis executes both subcommands sequentially within one command; no other client can interleave a command between them on the same primary. Thus, provided both values stay within bounds under an appropriate overflow policy, updates appear consistent as one command.

**Contrast this** with an application running:

```text
GET wholePackedString
decode fields 0 and 1 in Java
increment both
SET wholePackedString
```

Two instances can read the same old value and overwrite each other (*lost update*). Using `BITFIELD INCRBY` avoids this read-modify-write race on a single server.

### 11.2. Overlapping Fields Break Logical Independence

If `fieldA` occupies bits 0–7 and `fieldB` occupies bits 4–11, two operations have no concurrency bug yet still **corrupt each other's read values** because they share bits. This is a **layout design bug**, not a Redis execution race.

For packed Strings shared across services, write automated tests verifying non-overlapping bit ranges and round-trip encode/decode on every schema upgrade.

### 11.3. FAIL Overflow Produces Partial Results

Do not treat a `BITFIELD` with three `INCRBY` subcommands as an "increment all three or none" transaction under `OVERFLOW FAIL`. One overflowing operation can return null while the other two still mutate data, as shown in Section 8.5.

If domain invariants couple multiple fields—such as "increment attempts only if quota remains below max, and increment total as well"—use a script or transaction that performs full validation and handles overflow consistently.

### 11.4. Redis Cluster and Replication

One String belongs to **one hash slot** managed by one primary. Because `BITFIELD` operates on **one key**, it does not trigger `CROSSSLOT` within the command itself. However, if an application updates multiple packed Strings on different primaries, multiple commands do not form a cross-cluster atomic transaction.

Command execution atomicity **differs** from post-failure durability: AOF/RDB, replication, and failover determine what edits survive crashes. For critical data, rely on a primary source of truth, appropriate persistence, and rebuild capability.

## 12. Designing a Packed-Fields Schema to Fit Requirements

Example modeling a device with:

| Field | Meaning | Business range | Encoding | Offset |
|---|---|---|---|---|
| `state` | 0 = idle, 1 = active, 2 = error | 0–2 | `u2` | 0 |
| `flags` | Four independent flags | 0–15 | `u4` | 2 |
| `attempts` | Retry count | 0–63 | `u6` | 6 |
| `temperatureDelta` | Quantized temperature delta | -128 to 127 | `i8` | 12 |
| `errorCode` | Error code | 0–4,095 | `u12` | 20 |

Total width is `2 + 4 + 6 + 8 + 12 = 32 bits` = **4 bytes** of payload. The layout need not align on byte boundaries; fields do not overlap.

To try it out:

```bash
redis-cli DEL bf:device:42:v1
redis-cli BITFIELD bf:device:42:v1 SET u2 0 1 SET u4 2 5 SET u6 6 3 SET i8 12 -10 SET u12 20 1024
redis-cli BITFIELD_RO bf:device:42:v1 GET u2 0 GET u4 2 GET u6 6 GET i8 12 GET u12 20
redis-cli STRLEN bf:device:42:v1
```

The reads return `[1, 5, 3, -10, 1024]` and the String length is **4 bytes**.

### 12.1. Why Isn't BITFIELD Always Better Than Hash?

| Criterion | BITFIELD on String | Redis Hash / String counters |
|---|---|---|
| Payload size for many tiny fields | Very compact down to bits | Field/key overhead and value representation |
| Self-describing field names | No; app must track offsets/schema | Yes; explicit Hash field names |
| Increment/decrement a small number | `BITFIELD INCRBY` with overflow policies | `HINCRBY` or `INCRBY` in signed 64-bit range |
| Inserting a field mid-schema | Hard; may require layout migration | Relatively easy |
| Debugging via redis-cli | Requires knowing widths, offsets, signedness | `HGET`/`HGETALL` are directly readable |
| Updating multiple fields on one key | Single `BITFIELD` with multiple subcommands | Lua, `MULTI`/`EXEC`, or dedicated commands |
| TTL | Typically at String key level | Key-level TTL; some versions also support field TTL |
| Overflow risk | Tight bounds if fields are narrow; needs `WRAP`/`SAT`/`FAIL` | Wider integers, still finite |
| Partitioning on Redis Cluster | One packed String on one primary | Can split across multiple keys by entity/shard |

**Do not compare 4 bytes in isolation against "many bytes"**: Redis memory also includes per-key metadata and allocator overhead, while Java codecs and operational complexity carry real costs. Benchmark with realistic field counts, key counts, access patterns, and actual memory usage.

### 12.2. Choosing Overflow Policy Per Field

Different fields can require different policies:

- `attempts`: **SAT** if you only care that the cap of 63 was reached; **FAIL** if exceeding the limit must be flagged as an error.
- `state`: use **FAIL** when a code exceeds valid states rather than wrapping into another valid state code.
- `temperatureDelta`: **FAIL** or **SAT** depending on measurement semantics; never wrap from 127 to -128.
- `flags`: usually managed via `GETBIT`/`SETBIT` or checked bitmasks rather than arbitrarily incremented as a counter.

Within a single `BITFIELD` command, you can switch policies between operations:

```redis
BITFIELD bf:device:42:v1 OVERFLOW FAIL SET u2 0 2 OVERFLOW SAT INCRBY u6 6 1
```

This protects `state` and increments `attempts` under separate policies. The response returns the **old value** from `SET` and the **new value** from `INCRBY`.

## 13. Java: Modeling Field Width and Signedness

### 13.1. Limitations of Java Primitives

In Java:

- `byte` is signed 8-bit: -128 to 127.
- `short` is signed 16-bit.
- `int` is signed 32-bit.
- `long` is signed 64-bit.
- There are no `u8`/`u16`/`u32` primitives matching Redis encodings.

For example, reading byte `0xFF` in Java as a `byte` yields -1; to treat it as unsigned 8-bit, mask it:

```java
byte raw = (byte) 0xFF;

int asSigned8 = raw;        // -1
int asUnsigned8 = raw & 0xFF; // 255

System.out.println(asSigned8);
System.out.println(asUnsigned8);
```

This Java conversion illustrates why `GET i8` and `GET u8` on the **exact same bits** return different numbers. With Lettuce or Jedis, let the client decode RESP Integer replies into an appropriate integer type and validate against your field schema.

### 13.2. Java Helper to Test Two's Complement Decoding

To unit-test small bitfields without calling Redis, you can decode raw unsigned bits into a signed `long`:

```java
public final class BitFieldMath {
    private BitFieldMath() {}

    // width from 1 to 63. i64 is already represented directly by Java long.
    public static long asSigned(long raw, int width) {
        if (width < 1 || width > 63) {
            throw new IllegalArgumentException("width must be 1..63");
        }
        long mask = (1L << width) - 1L;
        long normalized = raw & mask;
        long sign = 1L << (width - 1);
        return (normalized ^ sign) - sign;
    }

    public static void main(String[] args) {
        System.out.println(asSigned(13, 4)); // -3 (1101)
        System.out.println(asSigned(15, 4)); // -1 (1111)
        System.out.println(asSigned(7, 4));  // 7  (0111)
    }
}
```

This helper is for **testing numeric representation**, not replacing byte reads from Redis or a client library's `BITFIELD` support. When reading `i64`, Java `long` already matches signed 64-bit range; never pass `width=64` to the shift formula above because Java shift behavior differs at width 64.

### 13.3. Integrating BITFIELD in Lettuce/Jedis

A Java application must align three pieces of information:

1. **Field specification:** encoding, offset, range, overflow policy, and schema version.
2. **Command:** order of `GET`/`SET`/`INCRBY`, sent via the client's `BITFIELD` API or command dispatcher.
3. **Result mapping:** each subcommand produces one reply element; `GET` returns current value, `SET` returns old value, `INCRBY` returns new value, and `FAIL` returns `null` for an overflowing operation.

Java pseudocode (`BitfieldAdapter` is a **project-defined** adapter, not a standard method on `RedisCommands`):

```java
// PSEUDOCODE: adapter sends exact BITFIELD to server, preserving reply order.
List<Long> values = bitfieldAdapter.execute(
    "bf:device:42:v1",
    "OVERFLOW", "SAT",
    "INCRBY", "u6", "6", "1",
    "GET", "i8", "12"
);

Long newAttempts = values.get(0); // New value or null on FAIL
Long temperatureDelta = values.get(1); // i8 value

if (newAttempts == null) {
    throw new IllegalStateException("Counter overflow");
}
```

Because the adapter uses `SAT` here, `INCRBY u6 ...` clamps at 63 and normally **never returns null for overflow**; the null check remains good defensive practice if the policy later changes to `FAIL` or the adapter contract changes.

Lettuce and Jedis may provide builders for `BITFIELD`, though **class names, enums, and return types vary across versions**. Never copy an unverified builder snippet blindly; check your exact Java client documentation. On read-only connections or replicas, prefer `BITFIELD_RO` for `GET`s.

### 13.4. Common Java Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Using `int` for `u32`/`u63` without checks | Overflow or truncation in Java | Use `long` and range checks |
| Using Java `byte` directly in `u8` logic without masking | `0xFF` becomes -1 | Apply `& 0xFF` |
| Ignoring `null` in `BITFIELD` reply list | `NullPointerException` or treating null as 0 | Map by position, handle `FAIL` explicitly |
| Incrementing via `GET` packed + `SET` packed | Lost updates under multiple workers | Use atomic `BITFIELD INCRBY` |
| Hardcoding offsets across services without a schema | Service A and B overwrite each other's bits | Share a versioned config/enum |
| Passing raw user input as a bit offset | Massive String allocation | Bound offsets and enforce memory quotas |
| Misreading `SET` return value | Treating old value as new value | Check each subcommand's contract |
| Switching `uN` to `iN` without migration | Unexpected negative numbers | Keep encoding consistent or run tested migration |

## 14. When to Choose BITFIELD vs. Another Data Type

### Suitable for BITFIELD

- A set of **small, fixed-width, known** fields.
- Multiple values updated together on **the same Redis key**.
- Bounded-range counters with explicit overflow semantics.
- Device/status flags with stable layouts and high key counts where payload compaction matters.
- Data decoded across services via a **versioned schema**.

### Consider Alternatives When

- **Only Booleans are needed:** `SETBIT`/`GETBIT` are usually clearer.
- **Standard 64-bit counters:** `INCR`/`DECR`/`INCRBY` or `HINCRBY` are simpler when packing is unnecessary.
- **Dynamic or growing field sets:** Hash is typically much easier.
- **Searching or filtering by individual field values:** RedisJSON/Search or a database fits better; `BITFIELD` provides no secondary indexing.
- **One very hot key needs load splitting:** a packed String lives on one primary; consider sharding by entity or bucket.
- **Multi-system transactional guarantees:** `BITFIELD` does not replace database ACID or side-effect idempotency.

## 15. Diagnostics and Operations

### 15.1. Lab Inspection Commands

```bash
redis-cli TYPE bf:device:42:v1
redis-cli STRLEN bf:device:42:v1
redis-cli MEMORY USAGE bf:device:42:v1
redis-cli BITFIELD_RO bf:device:42:v1 GET u2 0 GET u4 2 GET u6 6 GET i8 12 GET u12 20
redis-cli EXISTS bf:device:42:v1
redis-cli TTL bf:device:42:v1
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

`STRLEN` shows byte count; `MEMORY USAGE` estimates Redis's allocated memory for the key, including encoding and allocator overhead. `TTL` is at the **String key level**; Redis does not attach separate TTLs to individual bit fields. Once the key expires, reads return 0 as if never created; subsequent writes initialize a fresh String with no prior TTL.

`SLOWLOG` only reports server-side execution time, excluding network latency and hot-key queuing effects. A heavily accessed packed String can become a hot key even if each individual `BITFIELD` command executes quickly.

### 15.2. Production Readiness Checklist

| Verify | Reason |
|---|---|
| Encodings and offsets managed centrally | Avoid colliding, overlapping, or mis-signed reads |
| Input bounds and overflow policy per field | Prevent unintended wrapping or clamping |
| Never pass unvalidated user offsets | Prevent huge key allocations |
| Verify Redis version supports `BITFIELD_RO` if used | Avoid unknown-command errors in deployment |
| Separate read-only and write commands | Proper ACLs, replica routing, and least privilege |
| Handle `null` from `OVERFLOW FAIL` by index | Do not mistake overflow rejection for missing key or success |
| Versioned schema, migration plan, round-trip tests | Keep all services decoding bits identically |
| Cap String length and total key count | Avoid memory pressure |
| Appropriate TTL, persistence, and replication strategy | Prevent unexpected data loss or zero-reads |
| Monitor CPU, latency, hot keys, and Java client errors | Spot bottlenecks early |

## 16. Hands-On Exercises

Run the following create/delete commands only on a **lab** Redis instance; never use the `lab:bf:` prefix in production data.

### Exercise 1 — Packing Two u4 Fields into One Byte

```redis
DEL lab:bf:exercise-1
BITFIELD lab:bf:exercise-1 SET u4 #0 9 SET u4 #1 6
BITFIELD_RO lab:bf:exercise-1 GET u4 #0 GET u4 #1 GET u8 0
STRLEN lab:bf:exercise-1
```

**Prediction:** the two fields are `1001` and `0110`, forming byte `10010110` (hex `96`) and `u8 = 150`. The first two `SET`s return old value 0; the two `GET u4`s return 9 and 6; String length is 1 byte.

### Exercise 2 — Two's Complement with i4 vs. u4

```redis
DEL lab:bf:exercise-2
BITFIELD lab:bf:exercise-2 SET i4 #0 -5
BITFIELD_RO lab:bf:exercise-2 GET i4 #0 GET u4 #0
```

**Prediction:** `-5` in signed 4-bit two's complement is `1011` (`11` unsigned). Verify that `GET i4 #0` returns `-5` while `GET u4 #0` returns `11`.

### Exercise 3 — Comparing WRAP, SAT, and FAIL

```redis
DEL lab:bf:ex-wrap lab:bf:ex-sat lab:bf:ex-fail
BITFIELD lab:bf:ex-wrap SET i4 #0 7 OVERFLOW WRAP INCRBY i4 #0 1
BITFIELD lab:bf:ex-sat  SET i4 #0 7 OVERFLOW SAT  INCRBY i4 #0 1
BITFIELD lab:bf:ex-fail SET i4 #0 7 OVERFLOW FAIL INCRBY i4 #0 1
```

**Answer:** `WRAP` returns -8 and stores -8; `SAT` returns 7 and stores 7; `FAIL` returns null and keeps 7. Verify with `BITFIELD_RO ... GET i4 #0` on each key. Follow-up: when `i4 = -8` and you decrement by 1, what do the three modes return?

### Exercise 4 — #index with Different Widths

```redis
DEL lab:bf:exercise-4
BITFIELD lab:bf:exercise-4 SET u8 #0 10 SET u8 #1 20 SET u8 #2 30
BITFIELD_RO lab:bf:exercise-4 GET u8 #1 GET u16 #1
```

**Answer:** `GET u8 #1` reads bits 8–15, returning 20. `GET u16 #1` reads bits 16–31, starting at the third byte (holding 30) plus the following zero byte, yielding `30 × 256 = 7,680`. Explain why the same `#1` reads different regions in the two commands.

### Exercise 5 — GET on Missing Key vs. Allocation on Distant Write

```redis
DEL lab:bf:exercise-5
BITFIELD_RO lab:bf:exercise-5 GET u8 1000
EXISTS lab:bf:exercise-5
BITFIELD lab:bf:exercise-5 SET u8 1000 1
STRLEN lab:bf:exercise-5
```

**Answer:** `GET` returns 0 without creating the key, and `EXISTS` returns 0. Because offsets are in bits, `SET` at bit 1000 writes into the 126th byte (1-based: `1000/8 = 125`, plus 1), so the String is **126 bytes** long. Analyze what happens if an API accepts raw external offsets that can be enormous.

### Exercise 6 — Designing a 24-Bit Schema

Create a packed String for sensor telemetry:

- `mode`: 0–7, using `u3`.
- `errors`: 0–31, using `u5`; choose `SAT`.
- `delta`: -128 to 127, using `i8`.
- `flags`: 0–255, using `u8`.

**Task:** assign non-overlapping offsets, write a sample set of values, read them back with `BITFIELD_RO`, and prove total length is 24 bits = 3 bytes. Explain the impact if `errors` later needs widening from 5 to 8 bits without a migration.

**Guidance:** offsets are 0, 3, 8, and 16 respectively; writes should specify `OVERFLOW SAT` before incrementing `errors`. Widening a field shifts all subsequent fields under the same layout, requiring a new schema version or reserved padding.

### Exercise 7 — Partial Failure with Multiple FAIL Operations

```redis
DEL lab:bf:exercise-7
BITFIELD lab:bf:exercise-7 OVERFLOW FAIL SET u4 #0 100 SET u4 #1 3 GET u4 #1
BITFIELD_RO lab:bf:exercise-7 GET u4 #0 GET u4 #1
```

**Answer:** `SET u4 #0 100` returns null and does not write; `SET u4 #1 3` succeeds and returns old value 0; `GET u4 #1` returns 3. The final read returns `[0, 3]`. Thus this illustrates **an atomic command with partial results**, not an all-or-nothing rollback transaction.

## 17. Self-Check Questions

1. Why does `TYPE` on a key written with `BITFIELD` still return `string`?
2. Which byte does `BITFIELD GET u8 8` read from, and why?
3. What are the representable ranges of `u4` and `i4`?
4. For the same bit pattern `1101`, why does `GET u4` return 13 while `GET i4` returns -3?
5. Why does `i1` only have values -1 and 0 instead of 0 and 1?
6. How is `#2` converted to a bit offset for `u8` vs. `i16`?
7. What happens if two fields have overlapping bit ranges?
8. Does `SET` return the old or new value? Does `INCRBY` return the old or new value?
9. When `i4` is 7 and incremented by 1, what do `WRAP`, `SAT`, and `FAIL` return?
10. Does `OVERFLOW FAIL` roll back earlier or later `SET`s within the same `BITFIELD` command?
11. Why can `GET` on a missing key return 0 while `EXISTS key` is still 0?
12. Why is `BITFIELD_RO` better suited for read queries on replicas?
13. How does writing at a huge bit offset affect String length and RAM?
14. When should you pick `INCRBY` over `BITFIELD INCRBY`?
15. When changing encoding from `u8` to `i8`, do bytes change automatically? When is migration required?
16. Why is a multi-subcommand `BITFIELD` atomic in execution yet capable of partial updates under `FAIL`?
17. Can a single packed String automatically distribute its fields across multiple Redis Cluster primaries?
18. What value does a Java `byte` hold for `0xFF`? How do you interpret it as unsigned 255?

## 18. Summary

| Concept | Takeaway |
|---|---|
| **BITFIELD** | Performs `GET`/`SET`/`INCRBY` on multi-bit regions of a Redis String |
| **uN** | Unsigned N-bit integer: 0 to `2^N−1` |
| **iN** | Signed N-bit two's complement integer: `−2^(N−1)` to `2^(N−1)−1` |
| **Offset** | Measured in **bits**, 0-based, starting at the MSB |
| **#index** | Multiplies index by the width `N` of the current encoding |
| **GET** | Returns stored value; missing keys or unallocated bits read as 0 |
| **SET** | Writes field and returns **old value** |
| **INCRBY** | Adds integer to field and returns **new value** |
| **WRAP** | Wraps around modulo bit range; the default mode |
| **SAT** | Saturates at the boundary |
| **FAIL** | Skips overflowing operation and returns null in that reply slot |
| **BITFIELD_RO** | Read-only variant supporting multiple `GET`s |
| **Atomicity** | Subcommands in one command run sequentially without interleaving; `FAIL` does not roll back other subcommands |
| **Memory** | Writing at a distant offset expands the String and zero-fills intermediate bytes |

**Guiding principles:** choose field widths from **actual domain bounds**, distinguish **signed vs. unsigned** encodings, keep schema offsets **non-overlapping**, pick overflow policies per business rule, and **check every element of the subcommand reply**. `BITFIELD` belongs where bit-packing is an intentional design choice, not as a default replacement for every Redis counter or Hash.

### Official Redis Documentation

- [BITFIELD](https://redis.io/docs/latest/commands/bitfield/) — syntax, encodings, overflow, replies, and complexity.
- [BITFIELD_RO](https://redis.io/docs/latest/commands/bitfield_ro/) — reading bitfields without writes.
- [SETBIT](https://redis.io/docs/latest/commands/setbit/) and [GETBIT](https://redis.io/docs/latest/commands/getbit/) — single-bit operations.
- [BITCOUNT](https://redis.io/docs/latest/commands/bitcount/) — counting 1 bits.
- [Redis Bitmaps](https://redis.io/docs/latest/develop/data-types/bitmaps/) — bitmaps on Redis Strings and use cases.
- [Redis Strings](https://redis.io/docs/latest/develop/data-types/strings/) — byte-oriented String nature and operations.
