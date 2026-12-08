# Representing Strings, Numbers, and Binary Data with Redis Strings

## 1. What Is a String and Why Does Its Representation Matter?

In Redis, a **String** is a fundamental value type that can store **a sequence of bytes** under a key. The name "String" often leads beginners to assume the value can only hold text. In fact, the same Redis String type can represent:

- Text: display names, status codes, text-based cached content, or serialized JSON.
- Integers: view counts, login attempt counts, temporary inventory counts, or a counter.
- Decimal numbers: numeric string values processed by Redis floating-point commands in appropriate scenarios.
- Binary data: arbitrary byte values, including `0x00` bytes, compressed data, encrypted data, or a small blob.
- Bit flags/bitmaps: multiple on/off flags encoded into the bits of a single String value.

This is essential for the **Redis — Key–Value Data Engine** module: before designing caches, counters, TTLs, or communicating with a Java client, you need to know **what data Redis stores**, **which commands interpret data as numbers**, and **when the client must handle encoding or decoding itself**.

For example, the following three keys all have `TYPE` equal to `string`:

```redis
SET demo:string:message "Xin chào Redis"
SET demo:string:views "41"
SET demo:string:json "{\"id\":\"p104\",\"name\":\"Áo thun\"}"

TYPE demo:string:message
TYPE demo:string:views
TYPE demo:string:json
```

Redis **does not have a separate key type named "Integer" or "JSON"** within core Redis Strings. The content may look like a number or JSON, but its meaning and decoding depend on the application and the commands used to access it.

## 2. Data Model: Keys, Values, and Bytes

Every key in Redis has a data type. When a key has type String, its value is a **binary-safe byte sequence**. Redis does not require the content to be valid UTF-8, nor does it automatically append a C-style null terminator.

```text
Redis key                           Redis value (type = string)
---------------------------------   -----------------------------------
demo:string:greeting              ->  [58 69 6E 20 63 68 C3 A0 6F]
demo:string:counter               ->  [34 32]
demo:string:blob                  ->  [00 FF 41 7F]

                                  Values are bytes; interpretation is
                                  decided by Redis commands and clients.
```

In the diagram above, the character pairs represent **hexadecimal bytes**:

- `58 69 6E 20 63 68 C3 A0 6F` corresponds to the UTF-8 text `Xin chào`.
- `34 32` are the two bytes for the characters `4` and `2`, which can therefore be interpreted as the integer 42.
- `00 FF 41 7F` are four arbitrary bytes; they do not necessarily form valid UTF-8 text.

**Binary-safe** means Redis can store and return a `0x00` byte or non-printable bytes without truncating the data at a string terminator. It **does not mean** every program or terminal displaying the value can decode that data. The Redis client must choose the appropriate input/output data type.

### 2.1. Data and Interpretation Are Two Different Layers

A String key might hold `"42"`. When calling `GET`, Redis returns the string's bytes; when calling `INCR`, Redis attempts to **parse the same content** as a signed integer. If the data contains `"abc"`, `GET` still succeeds, whereas `INCR` returns an error.

Similarly, Redis does not validate JSON syntax when `SET`ting a JSON string, and `GET` does not deserialize JSON into a Java object. Serialization and deserialization are the responsibility of the client or another explicitly chosen data mechanism.

### 2.2. Limits and Memory Overhead

Under common Redis default limits, a single String value has a maximum size of about **512 MiB**; the actual limit depends on the server version and configuration. This is a **technical ceiling**, not a recommended payload size. For a cache with millions of keys, every key name, value, and management structure consumes memory; a large String also increases network transfer, read/write, and data replication costs.

Redis uses optimized **internal encodings** for certain String values such as `int`, `embstr`, or `raw`, which can be observed using `OBJECT ENCODING` in a learning environment. These encodings can vary across versions and depending on how Redis processes the value. The application contract remains **Redis type = string**; you should not rely on internal encodings to determine key naming or business logic.

## 3. Representing Text: UTF-8, Characters, and Bytes

### 3.1. Storing and Reading a String

```redis
SET demo:string:text "Xin chào"
GET demo:string:text
TYPE demo:string:text
STRLEN demo:string:text
```

If the terminal and client send text in **UTF-8**, `GET` displays `Xin chào`, `TYPE` returns `string`, and `STRLEN` returns **9**, even though the displayed string has **8 Unicode characters**. The reason: the character `à` takes 2 bytes in UTF-8, while the ASCII characters in the example take 1 byte each.

| Concept | Example `Xin chào` | What Is Measured |
| --- | --- | --- |
| Visible character sequence | `Xin chào` | Displayed text |
| Unicode code point count | 8 | Unicode code points in the example string |
| UTF-8 byte count | 9 | Byte size stored by Redis |
| `STRLEN key` | 9 | **Number of bytes** in the Redis String value |

With emojis, composed characters, or Unicode combining marks, the perceived character count can also differ from the number of code points. Redis Strings do not define slicing operations by "character" or "grapheme"; range commands operate by **byte position**.

### 3.2. GETRANGE Extracts Bytes, Not Unicode Characters

```redis
GETRANGE demo:string:text 0 2
```

The command above retrieves the first three bytes, corresponding to `Xin`. In Redis, `GETRANGE key start end` uses 0-based byte indices and **includes the `end` position**. The command supports negative indices counted from the end of the value.

For UTF-8 text containing multi-byte characters, slicing in the middle of a character can return a byte sequence that cannot be decoded as valid UTF-8. Do not use `GETRANGE` to "get the first 10 characters" of Vietnamese text. Instead, fetch the entire value and process Unicode in the application, or store the content in a structure suited to the query pattern.

### 3.3. Standardizing Text Data

For two clients—Java, JavaScript, or Python—to read the same String key consistently:

1. Agree on **UTF-8** for text values.
2. Agree on the content format: plain text, JSON, CSV, or another format.
3. Define rules for handling empty values, newline characters, and Unicode normalization if strings are compared or used as identifiers.
4. Never assume a value containing arbitrary bytes is valid text.
5. For JSON, define schema versioning and an update strategy because Redis does not inherently understand individual fields of JSON stored inside a String.

## 4. Representing Integers with Redis Strings

Redis Strings can store decimal string representations of integers. The commands `INCR`, `DECR`, `INCRBY`, and `DECRBY` turn a String into a convenient **atomic counter**.

### 4.1. Storing Numbers and Incrementing/Decrementing

```redis
SET demo:string:counter 41
GET demo:string:counter
TYPE demo:string:counter
INCR demo:string:counter
INCRBY demo:string:counter 8
DECR demo:string:counter
DECRBY demo:string:counter 10
GET demo:string:counter
```

Value progression:

| Operation | Value After Operation |
| --- | ---: |
| `SET ... 41` | 41 |
| `INCR` | 42 |
| `INCRBY ... 8` | 50 |
| `DECR` | 49 |
| `DECRBY ... 10` | 39 |

Throughout this sequence, `TYPE demo:string:counter` remains `string`. The return value of increment/decrement commands is the new integer value; when calling `GET`, the value continues to be transferred as the contents of a Redis String.

### 4.2. Value Range Limits and Type Conversion Errors

Integer increment/decrement operations require the existing value to be a **valid 64-bit signed integer**, within the range:

\[
-2^{63} \leq n \leq 2^{63}-1
\]

If the key does not exist, `INCR key` treats the initial value as 0 and creates a new key with value 1. If the key contains non-integer text, a fractional value, or if the result exceeds the 64-bit limit, Redis returns an error and does not complete the increment/decrement.

```redis
SET demo:string:not-number "hello"
INCR demo:string:not-number

SET demo:string:decimal "1.5"
INCR demo:string:decimal
```

Both `INCR` commands here must be treated as **intentional error cases**, not valid inputs. Do not use `INCR` for alphanumeric IDs, numbers with thousand separators, or floating-point numbers.

### 4.3. Atomicity of the INCR Command

Suppose two requests concurrently read the key `views` with value 10 and want to increment it to 11. If clients implement this as:

```text
Client A: GET views -> 10
Client B: GET views -> 10
Client A: SET views 11
Client B: SET views 11
```

The final result is 11, losing one increment. If both call `INCR views`, Redis executes each command atomically, so after two successful increments the value is 12.

```redis
SET demo:string:views 10
INCR demo:string:views
INCR demo:string:views
GET demo:string:views
```

The final result in this example is `12`.

**Limits of atomicity:** each `INCR` command is atomic on the single Redis instance executing it, but a multi-command workflow such as "INCR then EXPIRE" is not automatically atomic. If you need to update multiple keys simultaneously, check conditions, or attach a TTL without a race gap, you must design a transaction, Lua script, or other appropriate mechanism. `INCR` is also not inherently idempotent: retrying the same request after a network error can increment the counter a second time.

## 5. Representing Floating-Point Numbers and Currency

### 5.1. INCRBYFLOAT

Redis supports incrementing a floating-point value represented in a String using `INCRBYFLOAT`:

```redis
SET demo:string:measurement "1.5"
INCRBYFLOAT demo:string:measurement 0.25
GET demo:string:measurement
```

In this example, the result can be read as `1.75`. Unlike `INCR`, `INCRBYFLOAT` parses the input as a floating-point number; it does not create a separate "Redis Float type."

Floating-point arithmetic **is not suitable for problems requiring exact decimal precision**, especially accounting and currency, due to floating-point representation/rounding issues and how applications interpret results. Do not use Redis Strings with floating-point numbers as a substitute for a financial ledger or transaction system.

### 5.2. Storing Money as Integers in the Smallest Currency Unit

For simple calculations where floating-point fractions must be avoided, monetary amounts can be represented as **integers in the smallest unit defined by business rules**, such as Vietnamese dong or cents:

```redis
SET demo:string:cart:total-vnd 250000
INCRBY demo:string:cart:total-vnd 15000
GET demo:string:cart:total-vnd
```

The result is `265000`, meaning 265,000 VND if the data contract specifies the unit as dong. For multi-currency amounts, the currency and rounding rules must be explicitly included in the contract. Do not use this approach to replace consistency controls when handling refunds, simultaneous multi-account updates, or audit requirements.

## 6. Representing Binary Data

### 6.1. String Values Do Not Have to Be Text

A Redis String can hold bytes such as:

```text
00 FF 41 7F C0
```

These are 5 bytes, including `00` (*NUL*) and `FF`, which is not a valid standalone UTF-8 byte. Redis still stores, reads, and counts the length exactly as the input bytes were provided. However, if a client forces these bytes into a Java UTF-8 `String`, replacement characters may be inserted or the original bytes may become unrecoverable.

**Rule:** for text data, use a text codec with UTF-8; for binary data, use a **`byte[]` → `byte[]`** API or the corresponding binary codec in the Redis client. When binary data needs to be displayed in logs, it can be encoded as Base64 or hex for display; this is purely a representation for transmission/logging, not a Redis requirement.

### 6.2. STRLEN, GETRANGE, SETRANGE, and APPEND

Redis provides several byte-level operations on Strings:

| Command | Meaning | Notes |
| --- | --- | --- |
| `STRLEN key` | Length of the String value in **bytes** | Does not count Unicode characters |
| `GETRANGE key start end` | Reads a byte slice, inclusive at both ends | May split a multi-byte UTF-8 character |
| `SETRANGE key offset value` | Overwrites bytes starting at `offset` | May corrupt text/encoding structure |
| `APPEND key value` | Appends bytes to the end | Returns the new byte length |

Example with an ASCII-only value:

```redis
SET demo:string:bytes "ABCD"
STRLEN demo:string:bytes
GETRANGE demo:string:bytes 1 2
SETRANGE demo:string:bytes 2 "xy"
GET demo:string:bytes
APPEND demo:string:bytes "!"
GET demo:string:bytes
```

Progression:

1. `STRLEN` returns 4.
2. `GETRANGE ... 1 2` returns `BC`.
3. `SETRANGE ... 2 "xy"` changes the value to `ABxy`.
4. `APPEND ... "!"` changes the value to `ABxy!` and returns the new length 5.

If `SETRANGE` writes starting at an offset well beyond the current length, Redis pads the intervening bytes with zero bytes (`0x00`). A very large offset can unexpectedly create a huge value, consuming memory. Do not treat `SETRANGE` as a character-indexed string splicing API.

### 6.3. Bitmaps on Top of Redis Strings

Bit manipulation commands such as `SETBIT`, `GETBIT`, and `BITCOUNT` operate on the individual bits of a String value. This enables compact flag storage, such as tracking activity by a known index.

```redis
SETBIT demo:string:flags 0 1
SETBIT demo:string:flags 7 1
GETBIT demo:string:flags 0
GETBIT demo:string:flags 7
BITCOUNT demo:string:flags
STRLEN demo:string:flags
```

In this example:

- Bit offsets start at 0; bit 0 is the most significant bit of the first byte.
- Two bits are set, so `BITCOUNT` returns 2.
- Since both bits lie within the first byte, `STRLEN` returns 1.
- The String value now holds the byte `0x81`, **not** the 8-byte text `"10000001"`.

Bitmaps save space when indices fall within a well-defined range. However, setting a bit at a huge offset forces Redis to allocate all intervening bytes, causing a sudden memory spike. Bitmaps also do not automatically manage mappings from sparse user IDs to offsets; the application must design that mapping.

## 7. Key String Manipulation Commands

| Command | Purpose | Return Value / Characteristics |
| --- | --- | --- |
| `SET key value` | Creates or replaces the entire value | Typically returns `OK`; replaces content regardless of old data |
| `GET key` | Reads a String value | Value if present; nil if key is missing |
| `MSET key value [key value ...]` | Writes multiple key/value pairs | Each value is a String; subject to multi-key rules in Cluster |
| `MGET key [key ...]` | Reads multiple values | Returns a list in the order of requested keys |
| `STRLEN key` | Counts bytes | Returns length in bytes |
| `APPEND key value` | Appends content | Returns new length in bytes |
| `GETRANGE key start end` | Reads a byte range | `end` position is inclusive |
| `SETRANGE key offset value` | Overwrites bytes within a value | Can extend content with zero bytes |
| `INCR` / `DECR` | Increments/decrements by 1 | Only for valid integer representations |
| `INCRBY` / `DECRBY` | Increments/decrements by an integer amount | Atomic increment/decrement for a single key |
| `INCRBYFLOAT` | Increments a floating-point number | Use caution when exact decimal precision is required |
| `SETBIT` / `GETBIT` / `BITCOUNT` | Bit operations | Offsets denote bit positions within the String |
| `TYPE key` | Checks the Redis type of a key | Returns `string`, `hash`, `none`, etc. |

Commands like `GET`, `APPEND`, and byte-level commands expect the String type; if the key currently holds a Hash, List, or another type, Redis returns a `WRONGTYPE` error. `SET` can replace both the entire value and the key's previous type, so special care is needed when multiple parts of an application share key names.

**Redis Cluster note:** multi-key commands such as `MGET`/`MSET` must satisfy the cluster/version hash slot requirements. Do not assume all keys sharing a prefix land in the same slot; if multi-key operations are genuinely required, consider hash tags and load distribution. For standard request paths, designing keys per entity and accessing the specific key directly is usually clearer.

## 8. Writing Strings and Managing TTL

Strings are frequently used for caches or temporary values; therefore, how values are written directly affects data expiration.

```redis
SET demo:string:cache:p104 "cached-product" EX 300
TTL demo:string:cache:p104
```

`EX 300` sets a 300-second expiration **within the same `SET` command**, avoiding the scenario where the application writes the key and fails before calling `EXPIRE`. If milliseconds are needed, use `PX milliseconds`.

Useful variants:

```redis
SET demo:string:token:once "issued" NX EX 60
SET demo:string:cache:p104 "updated-product" KEEPTTL
```

| `SET` Option | Meaning |
| --- | --- |
| `EX seconds` | Sets a relative expiration in seconds |
| `PX milliseconds` | Sets a relative expiration in milliseconds |
| `NX` | Only writes if the key does not exist |
| `XX` | Only writes if the key already exists |
| `KEEPTTL` | Preserves the key's existing expiration when replacing the value |

A plain `SET key value` command **removes the existing TTL** of a key unless an option to set or preserve TTL is used. Conversely, `INCR`, `APPEND`, and `SETRANGE` modify the key's contents while normally **preserving the existing TTL**. For example:

```redis
SET demo:string:counter:ttl 0 EX 60
INCR demo:string:counter:ttl
TTL demo:string:counter:ttl
SET demo:string:counter:ttl 10
TTL demo:string:counter:ttl
```

`TTL` after `INCR` still shows the remaining seconds; after the final `SET`, because the key exists without an expiration attached, `TTL` returns `-1`. A value of `-2` means the key does not exist. These represent distinct states.

When counting events within a 60-second window, sending `INCR` and `EXPIRE` as two separate commands can leave a key with no TTL if the client fails in between. Choose a transaction/script or an atomic key-creation-and-TTL workflow aligned with business requirements. Do not assume every counter increment should renew the TTL, as doing so turns a fixed window into a sliding window.

## 9. Which Representation Fits Each Problem?

A String is a good fit when a value can be read/written as a whole or for a simple counter/bitmap. However, storing all information as a single JSON String can introduce unnecessary update overhead and contention.

| Problem | Viable String Representation | When to Consider Another Type/Structure? |
| --- | --- | --- |
| Product description cache | String holding serialized JSON | When individual fields need frequent updates, consider Hash or dedicated JSON capabilities |
| View count | String holding an integer, updated via `INCR` | When distributed aggregation/auditing is needed, supplement with an event stream or durable store |
| Feature toggle state | String `"on"` / `"off"` or `"1"` / `"0"` | Many flags indexed by ID may suit a bitmap |
| Small binary response payload | String holding `byte[]` | For large blobs, consider object storage and cache only metadata/identifiers |
| Profile with multiple independently updated fields | JSON String if always updated as a whole | Hash for individual fields, or a query-appropriate solution |
| Continuously changing event list | Could encode the whole list and `SET`, but inefficient | Stream/List is usually more appropriate |
| Set of IDs needing membership checks | Could serialize into a String, but requires full read/write | Set is more suitable for `SISMEMBER`/`SADD` |

### 9.1. JSON Inside a String Does Not Become a Queryable Structure

Example:

```redis
SET demo:string:product:p104 "{\"id\":\"p104\",\"price\":250000,\"stock\":7}"
GET demo:string:product:p104
```

Core Redis treats this as **a single byte value**. To change `stock`, the application typically has to read the JSON, parse it, modify the field, and write back the entire value. If two clients read and overwrite concurrently, one client's update can be lost. You can use concurrency controls such as `WATCH`/`MULTI`/`EXEC` or choose a Hash when independent fields are the primary access pattern. Do not confuse the "JSON String" pattern with specialized commands from the RedisJSON module unless that module is explicitly in use.

### 9.2. Choosing an Appropriate Size

Oversized String values increase the amount of data transferred in a single `GET` or `SET`, which can impact latency, client buffers, replication, and persistence operations. Because Redis primarily serves high-speed in-memory access, a blob of hundreds of megabytes is rarely a good cache design. Split the data, store only an ID/URL pointing to object storage, or choose an appropriate storage system when handling large files.

## 10. Java: Handling Text Strings, Numbers, and `byte[]` with Jedis

In Java, `String` represents Unicode text, whereas `byte[]` is a byte array. When storing binary data in a Redis String, use the proper overload in the Redis library so binary bytes are not converted through text encoding.

The example below uses **Jedis** with a local Redis instance in a practice environment. The project must include an appropriate Jedis dependency; when connecting to a real system, configure host address, authentication, TLS, and pooling according to the environment.

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import redis.clients.jedis.Jedis;

public class RedisStringExamples {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // 1. UTF-8 text
            String textKey = "demo:string:java:text";
            String greeting = "Xin chào Redis";
            jedis.set(textKey, greeting);

            String loaded = jedis.get(textKey);
            byte[] utf8 = greeting.getBytes(StandardCharsets.UTF_8);
            System.out.println(loaded);
            System.out.println("Java UTF-8 bytes = " + utf8.length);
            System.out.println("Redis byte length = " + jedis.strlen(textKey));

            // 2. Integer: Redis String interpreted as a counter
            String counterKey = "demo:string:java:counter";
            jedis.set(counterKey, "41");
            long next = jedis.incr(counterKey);
            System.out.println("Next = " + next); // 42

            // 3. Arbitrary bytes: preserve 0x00 and 0xFF bytes intact
            byte[] binaryKey =
                    "demo:string:java:binary".getBytes(StandardCharsets.UTF_8);
            byte[] payload = new byte[] {0x00, (byte) 0xFF, 0x41, 0x7F};

            jedis.set(binaryKey, payload);
            byte[] restored = jedis.get(binaryKey);
            if (!Arrays.equals(payload, restored)) {
                throw new IllegalStateException("Redis binary round trip failed");
            }
            System.out.println("Binary bytes = " + restored.length); // 4
        }
    }
}
```

In this example, `jedis.set(String, String)` and `jedis.get(String)` are suitable for text; `jedis.set(byte[], byte[])` and `jedis.get(byte[])` are suitable when original bytes must be preserved. Specific APIs may vary by Jedis version and codec configuration; consult the actual library version documentation when integrating.

### 10.1. Difference Between `String.length()` and Byte Length

```java
String message = "Xin chào";
System.out.println(message.length()); // 8 UTF-16 code units in this example
System.out.println(
    message.getBytes(StandardCharsets.UTF_8).length
); // 9 bytes
```

Java `String.length()` measures the number of **UTF-16 code units**, not the number of UTF-8 bytes. For an emoji outside the BMP, the UTF-16 code unit count is typically 2 even though it is a single Unicode code point. Do not use `String.length()` as the Redis payload size when comparing against `STRLEN`.

### 10.2. Why Not Force Binary Data Through UTF-8?

```java
byte[] raw = new byte[] {(byte) 0xFF, 0x00, 0x41};

// Avoid this conversion when the goal is preserving binary data:
String decoded = new String(raw, StandardCharsets.UTF_8);

// To store raw bytes, pass raw directly using the byte[] API.
```

A standalone `0xFF` byte is invalid in UTF-8. Java may replace invalid bytes with a replacement character during decoding; encoding back will not restore the `0xFF` byte intact. For binary data, use `byte[]` end-to-end or a reversible encoding such as Base64 if an intermediate system only accepts text.

## 11. Common Application Pitfalls

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Treating `STRLEN` as character count | Wrong length for accented text or emojis | Use the language's Unicode library to count characters; `STRLEN` only measures bytes |
| Using `GETRANGE` with Unicode character positions | Splits a multi-byte character, making data un-decodable | Slice strings on the client using proper Unicode rules |
| Sending binary data through a UTF-8 Java String | May corrupt/lose original bytes | Use `byte[]` APIs or a binary codec |
| Using `INCR` on `"1.5"` or `"abc"` | Redis returns a conversion error | Choose the appropriate command/data type |
| Using `GET` then `SET` to increment a counter | Lost updates under concurrent clients | Use `INCR` / `INCRBY` |
| Using `INCRBYFLOAT` for exact monetary calculations | Risk of discrepancy from floating-point representation | Store the smallest integer unit and design transaction controls |
| Calling `SET` for a new value without preserving TTL | Key lives longer than intended | Use `SET ... EX/PX` or `KEEPTTL` per policy |
| Storing a large structure as a JSON String with frequent updates | Requires full rewrites, prone to lost updates | Consider Hash, transactions, or another data model |
| Setting a bit at an enormous offset | Redis allocates a massive byte array | Validate index bounds and ID → offset mapping |
| Assuming String requires valid UTF-8 text | Misreading or misdisplaying binary data | Distinguish raw byte content from client codecs |
| Defining keys without namespaces or embedding sensitive info | Collisions, operational difficulty, and potential data exposure | Define service prefixes and never put secrets in key names |

**Security note:** binary-safe does not mean encrypted. If storing tokens, sessions, or sensitive payloads in Redis Strings, manage authentication/authorization, secure connections, data isolation, and appropriate lifecycles. Encrypting sensitive data at rest must be decided based on the threat model; merely encoding as Base64 does not protect secrets.

## 12. Hands-On Practice with Redis CLI

Run against a learning Redis instance using the `demo:string:lab:` prefix to separate from other data. Expected results assume no other clients overwrite these keys.

### Exercise 1: Comparing Bytes and Text

```redis
SET demo:string:lab:text "Xin chào"
GET demo:string:lab:text
STRLEN demo:string:lab:text
GETRANGE demo:string:lab:text 0 2
```

**Expected result:** `GET` displays `Xin chào` if the environment uses UTF-8; `STRLEN` returns 9; `GETRANGE` returns `Xin`. If the output differs, check the character encoding of the terminal and client.

### Exercise 2: Integers and Atomicity

```redis
SET demo:string:lab:counter 10
INCR demo:string:lab:counter
INCRBY demo:string:lab:counter 5
DECRBY demo:string:lab:counter 3
GET demo:string:lab:counter
TYPE demo:string:lab:counter
```

**Expected result:** the final value is `13`, and the type remains `string`. Explain why calling `GET` and `SET` between increment/decrement commands is unnecessary.

### Exercise 3: Distinguishing Numeric Strings and Text Strings

```redis
SET demo:string:lab:word "hello"
GET demo:string:lab:word
INCR demo:string:lab:word
```

**Expected result:** `GET` succeeds; `INCR` returns an error because `"hello"` cannot be parsed as a 64-bit integer. The original value is not overwritten by the failed increment.

### Exercise 4: Appending and Patching Bytes

```redis
SET demo:string:lab:ascii "ABCD"
GETRANGE demo:string:lab:ascii 1 2
SETRANGE demo:string:lab:ascii 2 "xy"
APPEND demo:string:lab:ascii "!"
GET demo:string:lab:ascii
STRLEN demo:string:lab:ascii
```

**Expected result:** `BC`, then `ABxy!`, with a length of 5 bytes. Try again with accented text on another key and explain the risk of choosing offsets by characters instead of bytes.

### Exercise 5: Bit Operations

```redis
SETBIT demo:string:lab:bitmap 0 1
SETBIT demo:string:lab:bitmap 7 1
BITCOUNT demo:string:lab:bitmap
STRLEN demo:string:lab:bitmap
GETBIT demo:string:lab:bitmap 3
```

**Expected result:** the number of set bits is 2, the value length is 1 byte, and bit 3 has value 0.

### Exercise 6: Impact of SET and INCR on TTL

```redis
SET demo:string:lab:ttl 0 EX 120
INCR demo:string:lab:ttl
TTL demo:string:lab:ttl
SET demo:string:lab:ttl 10
TTL demo:string:lab:ttl
```

**Expected result:** the first `TTL` is a positive number of seconds around 120; the second returns `-1` because a plain `SET` removes the expiration.

## 13. Scenario-Based Design Exercise

An e-commerce service needs to:

1. Cache a Vietnamese product name for 5 minutes.
2. Count views per product.
3. Store an order's total value in Vietnamese dong.
4. Store a 4-byte binary response code that may contain `0x00`.
5. Track two status flags for an object at bit indices 0 and 7.

**Proposed design:**

| Requirement | Key Pattern | Representation / Operation |
| --- | --- | --- |
| Product name cache | `prod:shop:catalog:product:p104:name` | UTF-8 text String, `SET ... EX 300` |
| View count | `prod:shop:metrics:product:p104:views` | Integer String, `INCR` |
| Order total | `prod:shop:order:o77:total-vnd` | Integer String in VND; updated under business rules |
| Binary data | `prod:shop:integration:response:r55:payload` | `byte[]` String, read/written with a binary codec |
| Status flags | `prod:shop:flags:object:o77` | Bitmap String, `SETBIT` and `GETBIT` |

For the cache, the TTL is clear; for the counter, order total, and payload, the development team must define whether a TTL is needed and what the durable source of truth is. Before using a bitmap, the mapping between bit indices and flag meanings must be specified. Never assume Redis Strings guarantee absolute durability: potential data loss depends on persistence configuration, replication, failover, and eviction policies.

### Solution Review

Answer these questions yourself:

- Why can the product name `"Áo thun"` have a `STRLEN` greater than the number of displayed characters?
- Why can a counter stored in a String still be incremented atomically?
- Why must a binary value containing a `0x00` byte be passed via a `byte[]` API instead of being coerced into UTF-8?
- If an order total increases from 250,000 to 265,000 VND, should you use integers or `INCRBYFLOAT`, and what business issues must be avoided?
- If updating a cached name with `SET` and forgetting `EX`, what happens to the TTL?
- Can a single `stock` field inside a JSON String be updated directly with `INCR`? Why or why not?

## 14. Pre-Production Checklist for Redis Strings

1. **Data interpretation:** is the value treated as UTF-8 text, integer, floating-point number, encoded JSON, or raw bytes?
2. **Units and bounds:** for counters, does the number stay within the 64-bit integer range? For money, is the unit dong, cents, or another internal unit?
3. **Client codec:** does Java code use the String or `byte[]` API? Could any decoding step lose bytes?
4. **Size:** are the payload size and key count appropriate for Redis memory, latency, and bandwidth?
5. **Concurrency:** can the operation be made atomic with a single command, or does it require a transaction/script?
6. **Lifecycle:** does the key have a TTL, and could overwriting it with `SET` unintentionally drop the TTL?
7. **Access pattern:** is the entire value always read/written together, or are Hash/Set/Stream needed for partial operations?
8. **Security and operations:** are keys properly namespaced, sensitive contents protected, and recovery strategies in place?

Redis String is a **flexible byte-storage type**, allowing the same interface to store text, numbers, and binary data. Choosing the right client-side representation, using atomic increment/decrement commands for numbers, avoiding byte slicing inside Unicode text, and managing TTL consistently will help Java systems leverage Redis effectively while keeping data clear and operationally safe.
