# BITFIELD_RO and Read-Only Bitfield Queries in Redis

## 1. Lesson Objectives

Redis has a **String** data type that stores a sequence of bytes. Bitmap commands such as `SETBIT`, `GETBIT`, and `BITCOUNT` treat that byte sequence as a bit array. When an application needs multiple small numeric values packed into contiguous bit slices, `BITFIELD` lets you read or update **bit fields** of application-defined widths.

In the **Bitmaps and Bitfields** chapter, **`BITFIELD_RO`** addresses a specific need: **reading one or more bit fields from a Redis String without any ability to mutate data**. It is the read-only variant of `BITFIELD`, useful for status query services, read-only APIs, restricted-privilege clients, and certain reads from Redis replicas.

After this lesson, you will be able to:

1. Distinguish a single **bit** from a **multi-bit field**, and understand Redis bit ordering.
2. Write `BITFIELD_RO key GET encoding offset` accurately, reading multiple fields in a single call.
3. Distinguish `iN` from `uN`, and absolute bit offsets from `#index` field-width offsets.
4. Explain results on nonexistent keys, reads past String length, and wrong-type keys.
5. Understand the boundaries of "read-only": it does not mutate data, yet does not automatically guarantee latest data, security, or cross-key snapshots.
6. Apply it in Java, design clear bit layouts, and verify invariants through hands-on exercises.

> `BITFIELD_RO` requires Redis **6.0 or higher**. If your Redis server or client does not recognize the command, check version and command permissions before deploying; never automatically fall back to an operation with broader write privileges.

## 2. How Are Bitfields Actually Stored?

Redis has no distinct key type called "Bitfield". Data still resides in a **Redis String**; the application defines what each slice of the byte sequence represents.

Suppose a String contains two bytes:

```text
Key: demo:bitfield:header          TYPE = string

                Byte 0                  Byte 1
Bit offset   0 1 2 3 4 5 6 7       8 9 10 11 12 13 14 15
             +---------------+     +----------------------+
Bits         0 0 0 1 0 0 1 0       0 0 1 1 0 1 0 0
             +---------------+     +----------------------+
Hex                0x12                    0x34
Decimal             18                      52

GET u8 0      -> 18       (bits 0..7)
GET u8 8      -> 52       (bits 8..15)
GET u16 0     -> 4660     (0x1234)
GET u12 4     -> 564      (0x234)
```

**Key rules:**

- Bit offsets start at **0**.
- Redis numbers bits from the **most significant bit (MSB)** of the first byte. Thus bit offset 0 is the leftmost bit of the first byte.
- A `u8` field is 8 bits long, `u16` is 16 bits, `i8` is 8 bits, and so on.
- A field may start at a position **not divisible by 8**, meaning it can span across a byte boundary.
- The application can interpret the same bytes as multiple different fields. Redis **stores no field schema** in the value; types and offsets must be agreed upon by both sides.

### 2.1. Do Not Confuse Keys, Bytes, and Bits

| Concept | Example | Meaning |
| --- | --- | --- |
| Redis key | `demo:bitfield:header` | Key name storing the entire byte sequence |
| Redis type | `string` | Key data type; not `hash` or a separate `bitfield` type |
| Byte offset | Byte 0, byte 1 | Position counted in 8-bit bytes |
| Bit offset | `0`, `8`, `12` | Absolute position counted in **bits** from the start of the value |
| Field width | `u3`, `i8`, `u16` | Number of bits and numeric interpretation |
| Read value | `18`, `52`, `4660` | Result after decoding the bits under the requested encoding |

`STRLEN key` measures String length in **bytes**; it does not count bit fields. Two bytes hold 16 bits, which can be interpreted as one `u16`, two `u8`s, four `u4`s, or overlapping fields.

### 2.2. Why Use Bitfields?

Suppose each device has three small attributes: a 3-bit protocol version, a 5-bit status code, and an 8-bit quality index. Storing three separate Redis keys per device can introduce considerable key count and overhead at scale. Bitfields pack the data into **two bytes** of a single String (before key overhead).

In return, bitfields require a **strict layout contract**: each field's offset, width, signedness, schema version, and out-of-range policy. Do not pick bitfields just to shave a few bytes if readability, extensibility, or per-field updates matter more.

## 3. Syntax and Read-Only Semantics of BITFIELD_RO

### 3.1. Syntax

```redis
BITFIELD_RO key GET encoding offset [GET encoding offset ...]
```

Each `GET encoding offset` triple specifies **one field** to read:

- `key`: Redis String holding the bit data.
- `GET`: directive to read a field.
- `encoding`: signed or unsigned numeric type and bit width, e.g., `u8`, `i16`.
- `offset`: starting position of the field, in bits or written as `#index`.
- Multiple `GET ...` triples can be chained to read multiple fields **in a single command**.

Example:

```redis
BITFIELD_RO demo:bitfield:header GET u8 0 GET u8 8 GET u16 0
```

With the two-byte value `0x12 0x34`, the result is an array of integers:

```text
1) (integer) 18
2) (integer) 52
3) (integer) 4660
```

Results are returned in the **exact order of the GET queries**. The command returns integers (in a RESP array), **not** strings of `'0'` and `'1'` characters.

### 3.2. BITFIELD_RO Only Supports GET

The general `BITFIELD` command supports:

```redis
BITFIELD key GET encoding offset
BITFIELD key SET encoding offset value
BITFIELD key INCRBY encoding offset increment
```

`BITFIELD_RO` intentionally **permits only `GET`**. You cannot use:

```redis
BITFIELD_RO demo:bitfield:header SET u8 0 255
BITFIELD_RO demo:bitfield:header INCRBY u8 0 1
BITFIELD_RO demo:bitfield:header OVERFLOW SAT GET u8 0
```

All three above are **invalid syntax** for `BITFIELD_RO`. `OVERFLOW` controls overflow behavior for mutating operations in `BITFIELD`; it is unnecessary when only reading bit fields.

**Important distinction:** `BITFIELD key GET ...` might not mutate data when it contains only `GET`, yet **`BITFIELD` remains a general command capable of writing**. `BITFIELD_RO` is classified separately as a read-only command, better suited for read-only permissions and Redis replicas serving read queries.

### 3.3. When Is a Multi-GET Command Beneficial?

Suppose you need three fields from the same String. Three separate Redis calls:

```redis
BITFIELD_RO demo:bitfield:state GET u3 0
BITFIELD_RO demo:bitfield:state GET u5 3
BITFIELD_RO demo:bitfield:state GET u8 8
```

could have another client update the data between reads. A single command:

```redis
BITFIELD_RO demo:bitfield:state GET u3 0 GET u5 3 GET u8 8
```

reads all three fields while Redis executes **one atomic command**, with no intervening writes between its internal `GET` subcommands. It also cuts network round trips. Still, the result is only a snapshot **of one key at read time**, not a transaction across multiple Redis keys or external databases.

## 4. Encodings: Unsigned uN and Signed iN

In `GET` syntax, the encoding specifies **field width** and **how to interpret the bits as an integer**:

| Encoding | Width | Value range | Example usage |
| --- | --- | --- | --- |
| `u1` | 1 bit, unsigned | 0 to 1 | On/off flag |
| `u3` | 3 bits, unsigned | 0 to 7 | Small status code |
| `u8` | 8 bits, unsigned | 0 to 255 | Single byte |
| `u16` | 16 bits, unsigned | 0 to 65,535 | Small integer |
| `u63` | 63 bits, unsigned | 0 to \(2^{63}-1\) | Largest supported unsigned field |
| `i8` | 8 bits, signed | -128 to 127 | Potentially negative delta |
| `i16` | 16 bits, signed | -32,768 to 32,767 | Signed integer |
| `i64` | 64 bits, signed | \(-2^{63}\) to \(2^{63}-1\) | Largest supported signed field |

For unsigned data, Redis supports widths from **`u1` to `u63`**. For signed data, Redis supports **`i1` to `i64`**. `u64` **is not a valid encoding** for `BITFIELD`/`BITFIELD_RO`: return values are represented using Redis's signed 64-bit integer type.

Formulas for N bits:

\[
\begin{aligned}
\text{unsigned }uN &: 0 \le x \le 2^N-1, \\
\text{signed }iN &: -2^{N-1} \le x \le 2^{N-1}-1.
\end{aligned}
\]

### 4.1. Same Byte, Two Interpretations

A byte with bits `11111110` corresponds to:

- `u8`: **254**.
- `i8`: **-2**, in **two's complement** representation.

In a learning environment, create data with `BITFIELD` using write access:

```redis
DEL demo:bitfield:signed
BITFIELD demo:bitfield:signed SET i8 0 -2
BITFIELD_RO demo:bitfield:signed GET i8 0 GET u8 0 GET u4 0 GET u4 4
```

`BITFIELD_RO` output in order:

```text
-2
254
15
14
```

The two `u4` queries read `1111` and `1110` respectively. The read-only command does not alter the underlying bytes, regardless of how many encodings you decode them with.

**Avoid numeric-type ambiguity in business logic:** if a field stores a non-negative status from 0 to 255, use `u8`. If a field can go negative, use the matching `iN` encoding. Two clients reading the same byte sequence under different encodings will receive **two different numbers with no Redis error**.

## 5. Absolute Offsets vs. #index Offsets

### 5.1. Bit-Based Offsets

`GET u8 8` reads 8 bits starting at **bit 8**, which is the second byte. `GET u16 8` reads 16 bits starting at bit 8, spanning two bytes from that position.

Example:

```redis
BITFIELD_RO demo:bitfield:header GET u4 0 GET u4 4 GET u8 8
```

For bytes `0x12 0x34`, the results are `1`, `2`, and `52`.

### 5.2. Prefixed # Field-Index Offsets

`#index` computes offset = **index × encoding width**:

```text
GET u8 #0   -> offset 0  bits
GET u8 #1   -> offset 8  bits
GET u8 #2   -> offset 16 bits

GET u4 #0   -> offset 0  bits
GET u4 #1   -> offset 4  bits
GET u4 #2   -> offset 8  bits

GET u16 #1  -> offset 16 bits
```

Common pitfall: `#2` **does not always mean** "byte 2". For `u4`, `#2` starts at bit 8; for `u16`, `#2` starts at bit 32.

Example of two equivalent queries:

```redis
BITFIELD_RO demo:bitfield:header GET u8 8
BITFIELD_RO demo:bitfield:header GET u8 #1
```

Both read one byte at offset 8 and return the same value when no writes happen in between.

### 5.3. No Requirement to Align on Byte Boundaries

Suppose a String contains bytes `0x12 0x34`. A 12-bit field starting at bit 4 reads:

```text
Byte 0        Byte 1
0001 | 0010  0011 0100
       \___________/
        12 bits: 0010 0011 0100
               = 0x234 = 564
```

```redis
BITFIELD_RO demo:bitfield:header GET u12 4
```

The command returns **564**. Redis supports bit fields crossing multiple bytes; the application must track layout accurately rather than assuming every field starts on a new byte.

### 5.4. Overlapping Fields

There is no automatic barrier stopping two `GET`s from reading overlapping bit regions:

```redis
BITFIELD_RO demo:bitfield:header GET u16 0 GET u8 0 GET u8 8
```

Here `u16 0` reads both bytes, while the two `u8` queries read each byte individually. All results are valid. If your business layout requires independent fields, **document offsets and widths** so updating one field never unintentionally alters another.

## 6. Full Example: Packing Three Fields into Two Bytes

Suppose a device stores a header containing:

| Field | Encoding | Start bit | Allowed range | Sample value |
| --- | --- | --- | --- | --- |
| `protocolVersion` | `u3` | 0 | 0 to 7 | 5 |
| `statusCode` | `u5` | 3 | 0 to 31 | 17 |
| `qualityIndex` | `u8` | 8 | 0 to 255 | 200 |

Total width = 3 + 5 + 8 = **16 bits = 2 bytes**. On Redis CLI, create the demo data:

```redis
DEL demo:bitfield:device:header
BITFIELD demo:bitfield:device:header SET u3 0 5 SET u5 3 17 SET u8 #1 200
TYPE demo:bitfield:device:header
STRLEN demo:bitfield:device:header
```

Here `BITFIELD` is used solely to **prepare test data**; the lesson's primary read command remains `BITFIELD_RO`. Afterward, `TYPE` returns `string` and `STRLEN` returns `2` (two bytes).

Resulting bit stream:

```text
protocolVersion     statusCode         qualityIndex
u3 = 5              u5 = 17            u8 = 200
101                  10001             11001000
  \____________________/                 |
       10110001                         11001000
        0xB1                              0xC8

2 bytes: B1 C8
GET u16 0 -> 0xB1C8 = 45512
```

Read in a single command:

```redis
BITFIELD_RO demo:bitfield:device:header GET u3 0 GET u5 3 GET u8 #1 GET u16 0
```

Output:

```text
1) (integer) 5
2) (integer) 17
3) (integer) 200
4) (integer) 45512
```

This single read both fetches the three separate fields and reads all 16 bits together to verify layout. `GET u8 #1` here is equivalent to `GET u8 8`.

### 6.1. Checking with GETBIT

You can inspect individual bits with:

```redis
GETBIT demo:bitfield:device:header 0
GETBIT demo:bitfield:device:header 7
GETBIT demo:bitfield:device:header 8
GETBIT demo:bitfield:device:header 15
```

For bytes `0xB1 0xC8`, the results are **1, 1, 1, 0** respectively. `GETBIT` reads one bit at a time; `BITFIELD_RO` decodes one or more **multi-bit fields** into integers.

### 6.2. Does Reading Modify the Value?

```redis
STRLEN demo:bitfield:device:header
BITFIELD_RO demo:bitfield:device:header GET u3 0 GET u5 3 GET u8 #1
STRLEN demo:bitfield:device:header
```

`STRLEN` before and after stays **2**, because `BITFIELD_RO` never modifies the value. That is why the command suits services that should inspect device status without being able to alter it.

## 7. Missing Keys, Reading Past Length, and Type Errors

### 7.1. Nonexistent Keys

`BITFIELD_RO` **does not create a key** when reading a nonexistent key. Unstored bits evaluate to 0 on read:

```redis
DEL demo:bitfield:missing
BITFIELD_RO demo:bitfield:missing GET u8 0 GET i16 16
EXISTS demo:bitfield:missing
TYPE demo:bitfield:missing
```

The read fields return **0, 0**; `EXISTS` returns `0` and `TYPE` returns `none`. This differs from write commands like `SETBIT` or `BITFIELD ... SET`, which create keys.

**Business importance:** reading `0` **does not prove** the key was initialized and the field was actually stored as 0. To distinguish "no data yet" from "valid value 0", add existence checks such as `EXISTS`, metadata/version fields, or an explicit data contract. When running `EXISTS` and `BITFIELD_RO` as two separate commands, another client can still modify the key in between.

### 7.2. Reading Past String Length

```redis
DEL demo:bitfield:short
BITFIELD demo:bitfield:short SET u8 0 18
STRLEN demo:bitfield:short
BITFIELD_RO demo:bitfield:short GET u8 0 GET u8 8 GET u16 0
STRLEN demo:bitfield:short
```

Here the value has only **one byte `0x12`**. Redis treats unstored trailing bits as **0** when reading:

- `GET u8 0` returns `18`.
- `GET u8 8` returns `0`.
- `GET u16 0` returns `4608`, reading `0x12 0x00` (`0x1200`).
- `STRLEN` before and after remains `1`.

Thus, a `GET` past the end of the String never expands the stored value. Conversely, **write operations** at huge offsets can force Redis to allocate many bytes. Therefore, always validate offsets in bitfield update APIs.

### 7.3. Existing Key with Wrong Type

```redis
SET demo:bitfield:valid-string "abc"
TYPE demo:bitfield:valid-string
BITFIELD_RO demo:bitfield:valid-string GET u8 0
```

Because the Redis type is `string`, the bitfield read **succeeds**: the first byte of ASCII `a` is 97, so `GET u8 0` returns 97. The command does not know the data is actually text.

By contrast:

```redis
HSET demo:bitfield:wrongtype field "value"
TYPE demo:bitfield:wrongtype
BITFIELD_RO demo:bitfield:wrongtype GET u8 0
```

`TYPE` returns `hash` and `BITFIELD_RO` returns `WRONGTYPE`. A wrong-type key differs from a missing key. Upon encountering `WRONGTYPE`, investigate the writer or namespace convention rather than blindly deleting data of unknown ownership.

### 7.4. Invalid Encoding or Offset Syntax

The following commands illustrate **errors**, not valid operations:

```redis
BITFIELD_RO demo:bitfield:short GET u64 0
BITFIELD_RO demo:bitfield:short SET u8 0 12
BITFIELD_RO demo:bitfield:short GET u8 invalid-offset
```

`u64` is not a permitted encoding, `SET` is not part of the read-only subcommand set, and `invalid-offset` is not a valid offset. If offsets originate from user requests, validate non-negative integers, bounds, and layout rules **before sending the command**.

## 8. Comparing BITFIELD_RO with GETBIT, GETRANGE, and BITFIELD

| Command | Data granularity | Read-only? | Return shape | When to use |
| --- | --- | --- | --- | --- |
| `GETBIT key offset` | Single bit | Yes | `0` or `1` | Checking a single Boolean flag |
| `GETRANGE key start end` | Byte range | Yes | Byte string | Reading a blob/byte slice for client-side decoding |
| `BITFIELD key GET ...` | One/many bit fields | Read-only subcommand, but general command can write | Array of integers | Only when permissions/connections allow `BITFIELD` |
| `BITFIELD_RO key GET ...` | One/many bit fields | **Yes, at command level** | Array of integers | Reading multiple fields with read-only privileges |
| `BITFIELD key SET/INCRBY ...` | One/many bit fields | No | Array of operation results | Updating fields by business rules |

### 8.1. When Is GETBIT Enough?

If you only need to check "is the device error flag enabled?" and each flag has its own offset, `GETBIT key offset` is concise and clear. With three multi-bit fields of varying widths, `BITFIELD_RO` is usually cleaner and reduces round trips.

### 8.2. When Is GETRANGE Better?

If the application uses a custom binary codec and needs an intact payload segment, `GETRANGE` fetches by **byte** for decoding in Java. `BITFIELD_RO` is the better choice when the format consists of **fixed-width integer fields** and you want Redis to unpack the bits.

### 8.3. Do Not Use Bitmap Commands as a Substitute for a Data Schema

`BITFIELD_RO` does not understand field names like `protocolVersion` or `statusCode`. In a packed schema, the application must pass the exact `u3 0` or `u5 3`; if the layout changes while old clients still query old offsets, Redis may return **a valid integer with the wrong meaning** without raising an error.

Therefore, if headers can evolve in format, store a schema version at an agreed position or in separate metadata to select the matching parser.

## 9. Read-Only Queries on Redis Replicas and Guarantee Boundaries

Redis offers replication, clustering, and ACL configurations to separate read and write paths. `BITFIELD_RO` helps because it is classified as a **read-only command**, whereas `BITFIELD` is a general command capable of writing.

### 9.1. Read-Only Privileges

Applications that only analyze or display status should receive read-only command permissions rather than full byte-mutation privileges. `BITFIELD_RO` aligns with **least privilege**: a bitfield-reading API does not need a command that also includes `SET` and `INCRBY`.

However, merely switching command names does not create a security policy. Configure **Redis ACLs**, secure connections, restrict accessible namespaces/keys, and enforce user authorization in the application. If keys hold sensitive data, read access itself must be protected.

### 9.2. Reads from Replicas Can Be Stale

A Redis replica configured to serve reads can handle `BITFIELD_RO`, yet replication is normally **asynchronous**. If the primary just updated bits that have not reached the replica yet, a client reading the replica can observe stale state.

Example:

```text
Primary:  SET device state = 5
Replica:  update not received yet, still sees state = 4
Client:   BITFIELD_RO on replica -> 4
```

**Read-only does not guarantee immediate consistency.** If business logic requires read-your-writes or drives financial/security decisions, evaluate consistency models, routing to the primary, or appropriate state validation.

### 9.3. One Key Is One Distribution Unit in Cluster

Each Redis String containing bitfields is **one key in one hash slot** in Redis Cluster. Because `BITFIELD_RO` uses a single key, it does not encounter cross-slot issues inside the command. However, if one huge bitfield key is hammered by thousands of clients continuously, it can become a **hot key** on that shard. Redis provides no automatic mechanism to split fields inside one String across multiple slots.

## 10. Designing a Maintainable Bitfield Layout

Before implementation, your team should define a **bit-layout contract**. Example:

| Field name | Encoding | Offset | Bit count | Rules |
| --- | --- | --- | --- | --- |
| `protocolVersion` | `u3` | 0 | 3 | Values 0..7; bump version when layout changes |
| `statusCode` | `u5` | 3 | 5 | Values 0..31; maps to status code enum |
| `qualityIndex` | `u8` | 8 | 8 | Values 0..255; unsigned |
| `reserved` | (none in 2-byte layout) | — | — | Future extensions must reserve positions upfront |

Core principles:

1. **Declare offset units as bits**, never mixing them with bytes.
2. **Keep signedness consistent:** a `u8` field cannot convey negative numbers on its own; if negatives are needed, use `i8` with a new schema or proper conversion.
3. **Avoid overlapping mutable fields** unless intentionally designed.
4. **Follow Redis bit ordering:** bit 0 is the MSB of the first byte; clients must not flip bits assuming little-endian arbitrarily.
5. **Bound widths and offsets** so a write at a huge position never triggers sudden memory growth.
6. **Define schema versioning** and migration paths from older layouts. Never change `u5` to `u8` at the same offset while ignoring trailing fields.
7. **Do not treat bit-packing as security encryption.** Bytes remain readable via `GET` or other commands if ACLs allow.
8. **Handle missing-key state:** `BITFIELD_RO` returns 0 for absent bits; if "no data" differs from "0", track separate presence metadata.

### 10.1. Key Naming

Example device namespace:

```text
prod:shop:devices:dev-42:state:v1
prod:shop:devices:dev-43:state:v1
```

The `v1` suffix is an example **data-format version**, not a Redis requirement. Prefixes organize capabilities and environments, though they do not enforce authorization by themselves. Never embed secret tokens, emails, or sensitive personal data in key names.

## 11. Java: Calling BITFIELD_RO via Spring Data Redis

Java Redis libraries differ in high-level APIs across versions. If your client exposes a direct `BITFIELD_RO` method, use that official API. When you need to send a Redis command by name and arguments, **Spring Data Redis** lets you execute commands at the connection level.

The example below demonstrates a reader component for the three fields in Section 6. It assumes your Java project configures `StringRedisTemplate` against a Redis server supporting `BITFIELD_RO`. Verify exact API behavior and reply decoding against your Spring Data Redis version and driver (Lettuce/Jedis).

```java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class DeviceStateReader {
    private final StringRedisTemplate redis;

    public DeviceStateReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    /**
     * Returns [protocolVersion, statusCode, qualityIndex].
     * Expects a Redis String encoded according to schema v1.
     */
    public List<Long> readV1(String redisKey) {
        Object reply = redis.execute((RedisCallback<Object>) connection ->
            connection.execute("BITFIELD_RO",
                utf8(redisKey),
                utf8("GET"), utf8("u3"), utf8("0"),
                utf8("GET"), utf8("u5"), utf8("3"),
                utf8("GET"), utf8("u8"), utf8("#1")
            )
        );

        if (!(reply instanceof List<?>)) {
            throw new IllegalStateException("Unexpected BITFIELD_RO reply");
        }

        List<?> raw = (List<?>) reply;
        if (raw.size() != 3) {
            throw new IllegalStateException("Expected three bitfield values");
        }

        List<Long> values = new ArrayList<>(3);
        for (Object value : raw) {
            if (!(value instanceof Number)) {
                throw new IllegalStateException("Expected integer reply");
            }
            values.add(((Number) value).longValue());
        }
        return values;
    }
}
```

In this implementation:

- `connection.execute("BITFIELD_RO", ...)` sends the read-only command directly to Redis.
- Arguments are encoded as UTF-8 bytes; `GET`, `u3`, and `#1` are **command tokens**, not Redis values.
- The result is a list of numbers ordered as `protocolVersion`, `statusCode`, `qualityIndex`.
- This sample class assumes the driver returns integer replies as `Number`. If another library version or serializer returns a different wrapper type, adapt the decoder and run integration tests rather than casting blindly.

Reading after creating the demo data `5, 17, 200`:

```java
DeviceStateReader reader = new DeviceStateReader(stringRedisTemplate);
List<Long> fields = reader.readV1("demo:bitfield:device:header");

long protocolVersion = fields.get(0); // 5
long statusCode = fields.get(1);      // 17
long qualityIndex = fields.get(2);    // 200
```

This snippet assumes `stringRedisTemplate` is a Spring-managed bean or variable already wired in your application; it is not a standalone runnable program.

### 11.1. Why Use long in Java?

Redis returns bitfield results as integer replies. With `i64`, values can exceed the 32-bit `int` range, so `long` is appropriate. `u63` also fits within the positive range of `long`. If forwarding values to JavaScript `Number`, watch out for JavaScript's exact integer precision limit (never convert large values to floating-point carelessly).

### 11.2. Designing a DTO Instead of Returning Raw List<Long>

In production code, map the numeric array into a named data type:

```java
public final class DeviceStateV1 {
    public final int protocolVersion;
    public final int statusCode;
    public final int qualityIndex;

    public DeviceStateV1(List<Long> values) {
        if (values.size() != 3) {
            throw new IllegalArgumentException("Invalid bitfield reply size");
        }
        this.protocolVersion = Math.toIntExact(values.get(0));
        this.statusCode = Math.toIntExact(values.get(1));
        this.qualityIndex = Math.toIntExact(values.get(2));
    }
}
```

After decoding, the application should verify whether `protocolVersion` is supported and `statusCode` is a valid code. `BITFIELD_RO` only returns numbers; **it does not validate enums or business semantics**.

## 12. TTL, Atomicity, and Concurrent Data

### 12.1. BITFIELD_RO Does Not Extend TTL

On a String key with an expiration:

```redis
DEL demo:bitfield:ttl
BITFIELD demo:bitfield:ttl SET u8 0 42
EXPIRE demo:bitfield:ttl 120
TTL demo:bitfield:ttl
BITFIELD_RO demo:bitfield:ttl GET u8 0
TTL demo:bitfield:ttl
```

`BITFIELD_RO` returns **42**. The remaining TTL continues counting down; read operations **do not refresh** the key's expiration. Once the key expires, its bits vanish and queries return 0.

Do not infer that a `0` result proves the key never existed or never held data: the key may have been deleted, expired, or its field bits may genuinely be 0.

### 12.2. A Multi-GET Command Is Point-in-Time Consistent

All `GET`s inside one `BITFIELD_RO` run within a single Redis command, preventing torn reads across two writes interleaved mid-command. However, if a **writer** updates two fields in two separate commands, a read can still land between the first write and the second write.

```text
Writer: BITFIELD key SET u3 0 6
Reader: BITFIELD_RO key GET u3 0 GET u5 3
Writer: BITFIELD key SET u5 3 20
```

The reader may observe `protocolVersion = 6` alongside the old `statusCode`, because only one of the two fields had been updated at read time. When multiple fields represent **one state that must transition together**, the writer should bundle those writes into one `BITFIELD` command or an equivalent atomic mechanism:

```redis
BITFIELD demo:bitfield:device:header SET u3 0 6 SET u5 3 20
```

This write illustrates writer-side atomicity requirements, **not** a use of `BITFIELD_RO`. In practice, also account for contention and schema versioning.

### 12.3. No Cross-Key Snapshots

`BITFIELD_RO keyA ...` and `BITFIELD_RO keyB ...` are separate commands. Redis does not tie them into a system-wide snapshot. To inspect coordinated state across multiple objects, use transactions/scripts or an architecture with a clearly defined consistency model (observing hash-slot rules on Cluster for multi-key access).

## 13. Performance and Operational Safety

### 13.1. Cost of Reading Many Fields

With `BITFIELD_RO`, each `GET` incurs a relatively small field-access cost; execution time scales with **the number of GET subcommands**. Batching a few related fields into one command reduces network round trips, though public APIs must never allow callers to request tens of thousands of fields in one call.

When designing endpoints:

- Bound the number of fields read per request.
- Use fixed layouts instead of letting clients specify arbitrary widths and offsets.
- Measure latency, response sizes, and hot-key access frequency.
- Use separate keys per device or appropriate partitions rather than packing every device into one giant String.
- Distinguish bitfield-value reads from fetching an entire blob via `GET` when payloads are large and unnecessary.

### 13.2. Never Allocate Large Data Just for Reading

`BITFIELD_RO` does not allocate extra bytes in the String when reading past bounds. By contrast, `BITFIELD ... SET` or `SETBIT` at a distant offset can bloat the String with zero-filled gaps. Redis Strings have size limits by version and config; distant writes can fail or spike memory consumption.

Similarly, avoid storing a global bitmap indexed directly by huge user IDs without designing a bounded mapping.

### 13.3. Appropriate Monitoring

Useful inspection commands in development environments:

```redis
TYPE demo:bitfield:device:header
STRLEN demo:bitfield:device:header
BITFIELD_RO demo:bitfield:device:header GET u3 0 GET u5 3 GET u8 #1
TTL demo:bitfield:device:header
MEMORY USAGE demo:bitfield:device:header
```

`TYPE` confirms the key is `string`; `STRLEN` shows byte count; `TTL` distinguishes expiring from persistent keys; `MEMORY USAGE` inspects estimated memory footprint if server permissions allow. Never log sensitive values extracted from bitfields merely for diagnostics.

## 14. Common Mistakes

| Misconception | Consequence | Fix |
| --- | --- | --- |
| Thinking Redis has a `bitfield` key type | Wrong commands or type checks | Bitfields are stored in Redis `string` |
| Using `BITFIELD` instead of `BITFIELD_RO` on read-only connections | May be rejected as a potentially mutating command | Use `BITFIELD_RO` and proper read permissions |
| Using `SET` or `INCRBY` inside `BITFIELD_RO` | Syntax error | `BITFIELD_RO` accepts `GET` only |
| Assuming offsets are in bytes | Reads wrong data slice | Offsets are in **bits**; `u8 8` is the second byte |
| Thinking `#2` is always byte 2 | Shifts position depending on encoding | `#index` multiplies index by field **width** |
| Reading `u8` when data was written as `i8` | Negatives become large positives, or vice versa | Standardize signedness in the schema |
| Using `u64` | Invalid encoding | Use up to `u63` or `i64` as needed |
| Assuming reading past String increases `STRLEN` | Misunderstands memory usage | Unstored bits read as 0 without expanding the key |
| Treating a 0 result as proof data exists | Confuses missing key with field value 0 | Track presence metadata or initialization state |
| Slicing a 12-bit field by bytes via `GETRANGE` and decoding ad hoc | Wrong endianness/offset | Use `BITFIELD_RO GET u12 offset` or a tested codec |
| Issuing multiple GET calls expecting a consistent snapshot | Updates may interleave | Bundle `GET`s on the same key into one `BITFIELD_RO` |
| Assuming replica reads are always up to date | May read stale state | Route reads according to consistency requirements |
| Relying on `BITFIELD_RO` as data security | Raw bytes remain readable by permitted commands | Use ACLs, auth/authz, and encryption where needed |
| Changing layout without bumping version | Old clients read valid integers with wrong meaning | Maintain versioned schema contracts and migrations |

## 15. Redis CLI Practice Exercises

Run on a learning Redis instance using the `demo:bitfield:lab:` prefix. `BITFIELD ... SET` commands serve only to **prepare test data**; the queried operations in the exercises use `BITFIELD_RO`.

### Exercise 1. Reading Two Bytes and One 16-Bit Field

```redis
DEL demo:bitfield:lab:header
BITFIELD demo:bitfield:lab:header SET u8 0 18 SET u8 8 52
BITFIELD_RO demo:bitfield:lab:header GET u8 0 GET u8 #1 GET u16 0
STRLEN demo:bitfield:lab:header
```

**Expected:** array `[18, 52, 4660]`; `STRLEN = 2`.

### Exercise 2. Non-Byte-Aligned Offsets

```redis
BITFIELD_RO demo:bitfield:lab:header GET u4 0 GET u4 4 GET u12 4
```

**Expected:** `[1, 2, 564]`. Explain why `GET u12 4` is allowed to span across two bytes.

### Exercise 3. Signed vs. Unsigned

```redis
DEL demo:bitfield:lab:signed
BITFIELD demo:bitfield:lab:signed SET i8 0 -2
BITFIELD_RO demo:bitfield:lab:signed GET i8 0 GET u8 0 GET u4 0 GET u4 4
```

**Expected:** `[-2, 254, 15, 14]`. Explain how one bit pattern yields different integers.

### Exercise 4. Reading a Nonexistent Key

```redis
DEL demo:bitfield:lab:missing
BITFIELD_RO demo:bitfield:lab:missing GET u8 0 GET u8 #10
EXISTS demo:bitfield:lab:missing
```

**Expected:** two 0 values; the key **is not created**; `EXISTS = 0`.

### Exercise 5. Reading Past Length

```redis
DEL demo:bitfield:lab:short
BITFIELD demo:bitfield:lab:short SET u8 0 18
BITFIELD_RO demo:bitfield:lab:short GET u8 8 GET u16 0
STRLEN demo:bitfield:lab:short
```

**Expected:** `[0, 4608]`, `STRLEN = 1`. No new bytes are allocated by `BITFIELD_RO`.

### Exercise 6. Comparing Bit Fields and Single Bits

```redis
DEL demo:bitfield:lab:device
BITFIELD demo:bitfield:lab:device SET u3 0 5 SET u5 3 17 SET u8 #1 200
BITFIELD_RO demo:bitfield:lab:device GET u3 0 GET u5 3 GET u8 #1
GETBIT demo:bitfield:lab:device 0
GETBIT demo:bitfield:lab:device 15
```

**Expected:** three fields are `[5, 17, 200]`; bit 0 is `1`, bit 15 is `0`.

### Exercise 7. TTL and Read-Only Privileges

```redis
DEL demo:bitfield:lab:ttl
BITFIELD demo:bitfield:lab:ttl SET u8 0 42
EXPIRE demo:bitfield:lab:ttl 120
TTL demo:bitfield:lab:ttl
BITFIELD_RO demo:bitfield:lab:ttl GET u8 0
TTL demo:bitfield:lab:ttl
```

**Expected:** `BITFIELD_RO` returns 42 and does not reset TTL to 120. Remaining seconds may decrease between checks as time passes.

To test permissions, an administrator can configure a demo Redis user granted read-only access and `BITFIELD_RO` on the exact test prefix per system policy; **never** alter ACL permissions on production Redis just to run an exercise.

## 16. Design Scenario: Reading Status Across Many Devices

A `shop` service tracks terminal device status. Each key:

```text
prod:shop:devices:<deviceId>:state:v1
```

holds three fields matching Section 6's layout: `protocolVersion` (`u3`), `statusCode` (`u5`), and `qualityIndex` (`u8`). The display API must not be permitted to mutate data.

**Query choice:**

```redis
BITFIELD_RO prod:shop:devices:dev-42:state:v1 GET u3 0 GET u5 3 GET u8 8
```

For each device, a single read command retrieves all three fields. The Java layer maps the three integers into a named DTO and then enforces value validation and tenant authorization.

**Decisions to clarify:**

1. If the key does not exist, is `[0, 0, 0]` a valid initial state or must it be treated as missing data?
2. When writers upgrade the layout to v2, how will v1 clients select keys and decode them? Is a compatibility window needed?
3. Does the API read from the primary or replicas? What replication lag is acceptable?
4. If all three fields must change together, do writers bundle them into an atomic write?
5. With millions of devices, is one key per device or grouping devices into a shared String better for memory, hot keys, and access control?
6. If `statusCode` is an enumerated lookup code, how will the app reject unmapped schema codes instead of displaying misleading status?

In production systems, Redis may act as a cache or ephemeral state store; persistence, replication, failover, and eviction policies must be evaluated separately. `BITFIELD_RO` only guarantees **how bit fields are read** on one key, not that application state always remains present.

## 17. Pre-Deployment Checklist

1. **Is the key a Redis String?** Bitfields live in `string`; Hash/Set/List keys raise `WRONGTYPE`.
2. **Is the layout documented?** Specify field names, signedness, widths, offsets, and schema version.
3. **Are bytes distinguished from bits?** Raw offsets are in bits; `#index` multiplies by encoding width.
4. **Is only `GET` used?** `BITFIELD_RO` supports only `GET`, never `SET`/`INCRBY`/`OVERFLOW`.
5. **Are widths valid?** `u1`..`u63`, `i1`..`i64`; never use `u64`.
6. **Need a single-key snapshot?** Group related `GET`s into one `BITFIELD_RO` call.
7. **Is missing-key state handled?** Queries can return 0 without creating a key; guard "uninitialized" state explicitly.
8. **Is signedness consistent?** Verify `uN`/`iN` matches how writers encode values.
9. **Are read permissions scoped?** Enforce Redis ACLs, namespaces, and app authorization rather than relying solely on command choice.
10. **Are replicas fresh enough?** Read-only queries on replicas can observe stale snapshots under replication lag.
11. **Is the Java client tested?** Confirm command support, reply types, and numeric types on your exact Jedis/Lettuce/Spring Data Redis version.
12. **Is operational telemetry enabled?** Track hot keys, String sizes, TTLs, offset bounds, and query latency.

**Conclusion:** `BITFIELD_RO` reads **bit-packed integer fields** from a Redis String in a single non-mutating command. Accurate reads require aligning encoding, offsets, bit order, and schema version; safe operations require handling missing keys, concurrency, read permissions, and replica lag. Paired with a clear layout contract, it lets Java applications query bitmaps and bitfields cleanly without granting unnecessary write capabilities.
