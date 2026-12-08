# RESP2, RESP3, and Request–Response Representation in Redis

A Java application calls `GET`, `SET`, `HGETALL`, or `XADD` through a Redis client, but underneath is an exchange of bytes between the client and the Redis server. The protocol used for that exchange is **RESP (REdis Serialization Protocol)**. Redis supports **RESP2** and **RESP3**: both describe how commands, values, errors, and replies are framed over a connection; RESP3 adds more data types to represent results with clearer semantics.

In the **Protocols and Connections** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, understanding RESP is the foundation for reading Redis traffic, explaining Java client behavior, diagnosing protocol errors, pipelining, and Pub/Sub. RESP does not specify how keys are stored in RAM or how RDB/AOF writes data to disk.

**After this lesson, you should be able to:**

1. Distinguish between RESP2 and RESP3 and identify the meaning of the data type marker bytes.
2. Read `GET` and `SET` messages as well as replies containing values, empty values, `null`, or errors on your own.
3. Explain the difference between the byte stream transmitted over TCP and how `redis-cli` or a Java library displays results.
4. Understand that choosing which RESP version to use happens **per connection**, along with its impact on pipelining and server-initiated push messages.

## 1. Where does RESP sit in Redis architecture?

Redis keeps String, Hash, Set, Sorted Set, and Streams structures in memory to execute commands quickly. The client must send the command name and arguments to the server; Redis needs to return data or an error message. RESP solves this **message formatting** part.

```mermaid
sequenceDiagram
    participant App as Java Application
    participant Lib as Redis client
    participant Net as TCP/TLS
    participant Redis as Redis server
    App->>Lib: get("product:42")
    Lib->>Net: Encode GET product:42 in RESP
    Net->>Redis: Transmit byte stream
    Redis->>Redis: Execute GET on keyspace
    Redis-->>Net: RESP reply
    Net-->>Lib: Reply byte stream
    Lib-->>App: Java value / null / exception
```

From this diagram, there are three things worth remembering:

- **TCP is a byte stream** and does not preserve boundaries between Redis commands. One RESP frame may arrive across multiple socket reads; multiple frames may also arrive in a single read.
- **RESP is a data representation protocol**, not a persistence protocol. Enabling AOF, RDB, TTL, or replication does not change the basic structure of a `GET` command on the wire.
- **The Redis client is an encoder/decoder**. A Java library can convert a Redis map, integer, or error reply into Java data types, so the user does not see the raw RESP bytes directly.

Redis can accept simple *inline* commands in certain interactive situations, but the standard format for clients to send commands safely with data containing spaces, newlines, or binary bytes is an **array of length-prefixed strings**.

## 2. General rules: first byte, length, and CRLF

In RESP, the leading byte of an element indicates its **data type**. Many elements are followed by their content and the line terminator pair **CRLF**:

- `\r` is carriage return, byte `0x0D`.
- `\n` is line feed, byte `0x0A`.
- The `\r\n` combination is **two line-ending bytes**, not a single newline character `\n`.

In all wire-format illustration blocks in this lesson, the string `\r\n` is **written as a human-readable notation for the actual two bytes**. Each line in the illustration blocks is separated only for readability; the line breaks displayed between lines **are not extra bytes** of the message. When constructing packets, the client must send the bytes `0x0D 0x0A`; do not send the literal four characters backslash, `r`, backslash, `n`.

For a length-prefixed string:

```text
$5\r\n
hello\r\n
```

This is **one** Bulk String value with the content `hello`, 5 bytes long:

1. `$` indicates a length-prefixed string.
2. `5\r\n` informs the server/client to read exactly 5 bytes of data.
3. `hello` is the payload.
4. `\r\n` terminates the string's data section.

You must not read a Bulk String by "finding the first CRLF in the content": the data can **itself contain CR, LF, the byte `0x00`, or any binary byte**. The decoder must rely on the length number.

**The length is the number of bytes, not the number of Unicode characters.** For example, the word `cà` in UTF-8 normally occupies 3 bytes (the letter `c` is one byte, `à` is two bytes), so if sent as a UTF-8 Bulk String, the length is `$3`.

## 3. RESP2: the five basic types

RESP2 uses five data types with the following marker bytes:

| First byte | Type name | Example on-the-wire representation | Meaning |
| --- | --- | --- | --- |
| `+` | Simple String | `+OK\r\n` | Short string, containing no internal CR/LF |
| `-` | Simple Error | `-ERR invalid argument\r\n` | Redis error reply |
| `:` | Integer | `:42\r\n` | Signed integer, represented in ASCII |
| `$` | Bulk String | `$3\r\nhey\r\n` | Byte string with a specified length |
| `*` | Array | `*2\r\n...` | Sequence of multiple RESP elements, which can be nested |

Note: the `+` sign in `+OK` is only the leading byte of a Simple String; it is **not** a string concatenation operator. The `-` sign opens an error frame, while signed integers use `:` (for example `:-1\r\n`).

### 3.1. Simple String, Error, and Integer

Three illustrative replies:

```text
+PONG\r\n
-WRONGTYPE Operation against a key holding the wrong kind of value\r\n
:3\r\n
```

- `PING` typically returns the Simple String `PONG`.
- Using the wrong data type can yield an Error carrying the `WRONGTYPE` code.
- `INCR` returns an Integer containing the new value.

**A RESP error is a structured reply**, not a default indication that the TCP connection has been closed. Clients typically convert it into an exception or an error result. The exact name, content, and wording of error messages may vary by command or Redis version.

### 3.2. Bulk String and three easily confused cases

```text
$3\r\n
Lan\r\n

$0\r\n
\r\n

$-1\r\n
```

These are, respectively:

1. A string containing the three bytes `Lan`.
2. An **empty string** of 0 bytes; it still has a CRLF terminating the content section.
3. A **Null Bulk String**, commonly used for a nonexistent key or field.

`$-1\r\n` is completely different from `$0\r\n\r\n`. With `GET`, a key holding an empty string value and a nonexistent key are not the same state.

### 3.3. Array, empty array, and null array

```text
*2\r\n
$3\r\n
GET\r\n
$7\r\n
user:42\r\n
```

This Array has two elements: `GET` and `user:42`. A RESP array can contain other RESP types, including nested arrays in **replies**.

```text
*0\r\n
*-1\r\n
```

`*0` is an **array with 0 elements**; `*-1` is a **null array** in RESP2. Do not assume they are the same value.

## 4. How are Redis requests encoded?

For common clients, commands are sent in the form:

```text
*<argument_count_including_command_name>\r\n
$<command_name_length>\r\n
<command_name>\r\n
$<argument_1_length>\r\n
<argument_1>\r\n
...
```

This is an **Array of Bulk Strings**. The command name is the first element. This encoding works well when values are binary data and does not depend on whitespace splitting.

### 4.1. Example `SET cart:42 ok`

Command at the CLI interface:

```redis
SET cart:42 ok
```

RESP message (showing CRLF notation):

```text
*3\r\n
$3\r\n
SET\r\n
$7\r\n
cart:42\r\n
$2\r\n
ok\r\n
```

The array has **3 elements**: `SET` (3 bytes), `cart:42` (7 bytes), and `ok` (2 bytes). On success, the reply is typically:

```text
+OK\r\n
```

### 4.2. Example `GET cart:42`

```text
*2\r\n
$3\r\n
GET\r\n
$7\r\n
cart:42\r\n
```

If the key holds `ok`, the reply is:

```text
$2\r\n
ok\r\n
```

If the key does not exist, RESP2 typically returns:

```text
$-1\r\n
```

If the key exists but is not a String type compatible with `GET`, Redis returns the corresponding Error frame, for example `-WRONGTYPE ...\r\n`.

### 4.3. Example of integers and multiple results

Sending `INCR views:42`:

```text
*2\r\n
$4\r\n
INCR\r\n
$8\r\n
views:42\r\n
```

`views:42` is 8 bytes long. If the incremented result is 12, the server returns:

```text
:12\r\n
```

With `MGET`, Redis returns an array that can contain both values and nulls:

```text
*3\r\n
$1\r\n
A\r\n
$-1\r\n
$0\r\n
\r\n
```

The Array above represents three results in order: `"A"`, `null`, and an empty string. Looking only at the element count is not enough to know the value of each element; you must read the **type byte** at each position.

## 5. RESP3 expands the data type system

RESP3 was introduced so the server can express concepts that RESP2 had to simulate using arrays or per-command conventions. Familiar RESP2 types such as Simple String, Error, Integer, Bulk String, and Array continue to be used in RESP3.

| RESP3 leading byte | Type | Short example | Meaning |
| --- | --- | --- | --- |
| `_` | Null | `_\r\n` | Dedicated null value |
| `#` | Boolean | `#t\r\n`, `#f\r\n` | True or false |
| `,` | Double | `,3.14\r\n` | Floating-point number |
| `(` | Big Number | `(349289032840923850932485\r\n` | Integer that may exceed the 64-bit integer range |
| `%` | Map | `%2\r\n...` | Collection of key–value pairs |
| `~` | Set | `~2\r\n...` | Set of elements |
| `>` | Push | `>3\r\n...` | Server-initiated push message |
| `\|` | Attribute | `\|1\r\n...` | Metadata attached to the following reply |
| `!` | Blob Error | `!<len>\r\n...\r\n` | Length-prefixed error message |
| `=` | Verbatim String | `=<len>\r\nfmt:...\r\n` | String accompanied by a format indicator, such as `txt:` |

RESP3 also specifies **chunked/streamed strings** and **streamed aggregates** for data whose total length or element count is not declared upfront. This is a mechanism in the RESP3 specification and does not mean that all regular Redis commands emit streaming formats.

### 5.1. Null, Boolean, and Double

```text
_\r\n
#t\r\n
#f\r\n
,3.14\r\n
```

In RESP2, a nonexistent result may use `$-1\r\n` or `*-1\r\n` depending on context. RESP3 has a dedicated Null type `_\r\n`. However, **the type returned by a specific command is still defined by that command**: a server does not automatically return a RESP3 Boolean just because a result has a true/false meaning; for example, `EXISTS` still typically returns an Integer counting existing keys.

### 5.2. Map: the clearest difference when reading a Hash

Suppose Hash `user:42` has two fields:

```redis
HSET user:42 name Lan age 29
HGETALL user:42
```

RESP2 represents the `HGETALL` result as a flat array of field/value pairs:

```text
*4\r\n
$4\r\n
name\r\n
$3\r\n
Lan\r\n
$3\r\n
age\r\n
$2\r\n
29\r\n
```

RESP3 can represent the same content using a **Map**, clearly expressing the key–value relationship:

```text
%2\r\n
$4\r\n
name\r\n
$3\r\n
Lan\r\n
$3\r\n
age\r\n
$2\r\n
29\r\n
```

`%2` means **2 key–value pairs**, meaning there are 4 child elements to decode. With RESP2 `*4`, the client must know from `HGETALL` semantics that even-indexed elements are fields and odd-indexed elements are values. You should not assume all RESP2 arrays contain pairs.

### 5.3. Set and Push

A two-element set represented in RESP3 looks like:

```text
~2\r\n
$1\r\n
x\r\n
$1\r\n
y\r\n
```

In appropriate commands, RESP3 can use a Set instead of an Array to express a set of elements. The element order of a set is not a data contract that applications should depend on.

**Push** differs from a normal reply: the server can send unsolicited messages, such as when a client receives a Pub/Sub event, without directly corresponding to a newly sent command waiting for a single answer. A RESP3 decoder must recognize the `>` byte and dispatch that message to the appropriate subscriber or listener.

### 5.4. Attribute, Verbatim String, and Blob Error

The additional types serve cases that require passing metadata, format-tagged data, or length-prefixed error contents:

```text
|1\r\n
+source\r\n
+cache\r\n
+OK\r\n
```

This illustrative example has an **Attribute** containing the metadata `source=cache`, followed by a Simple String reply `OK`. An Attribute supplements information for the reply that follows it; it is not an independent complete reply separate from the next data item. You should not expect every Redis command to include attributes.

```text
=9\r\n
txt:hello\r\n
```

`=` is a Verbatim String, where `txt:` is the format prefix; the 9-byte length includes `txt:`.

```text
!21\r\n
SYNTAX invalid option\r\n
```

`!` is a Blob Error. The illustrative content is 21 bytes long. These types may not appear in typical `GET`/`SET` scenarios, but they are important for a complete RESP3 decoder.

## 6. Comparing requests and replies between RESP2 and RESP3

| Aspect | RESP2 | RESP3 |
| --- | --- | --- |
| Common command encoding from client | Array of Bulk Strings | Still commonly uses Array of Bulk Strings |
| String values | Simple/Bulk String | Continues to support Simple/Bulk String |
| Absent value | Usually Null Bulk/Null Array | Has dedicated Null `_` |
| Hash returned from `HGETALL` | Flat array of fields/values | Map directly representing field/value pairs |
| Set returned from certain commands | Usually uses Array | Has Set type |
| Floating-point, Boolean, very large integers | Usually represented using other types or inferred from command semantics | Has dedicated Double, Boolean, Big Number |
| Server-initiated messages | Dedicated Pub/Sub handling, usually Array format | Has explicit Push frame |
| Metadata attached to replies | No general Attribute type | Has Attribute |
| Library/client support | Broad, long-standing ubiquity | Requires supporting client/version and corresponding negotiation |

**What stays the same:** RESP3 does not inherently make `GET` faster or change how String/Hash/Stream structures are stored inside Redis. The main difference is **how data is represented and decoded**, which can reduce the need to infer types based on command semantics.

## 7. Selecting the RESP version with HELLO

A Redis connection typically starts in **RESP2** for compatibility. A client can request switching to RESP3 using the command:

```redis
HELLO 3
```

This command can also be sent as a RESP array of Bulk Strings:

```text
*2\r\n
$5\r\n
HELLO\r\n
$1\r\n
3\r\n
```

If the server supports it and the request succeeds, the connection switches to RESP3; `HELLO` returns information about the server and protocol version, in Map format in RESP3. You can request RESP2 with `HELLO 2`. The `HELLO` command also supports authentication and client-naming options according to Redis syntax.

**Negotiation is per connection.** Running `HELLO 3` on connection A does not switch connection B to RESP3. When a client reconnects or a pool creates a new connection, the library needs to perform the handshake again in the way it supports. Therefore:

- Running a standalone `redis-cli HELLO 3` command **does not** make the next `redis-cli` invocation automatically use RESP3.
- The Redis server does not switch the entire cluster to RESP3 just because one client called `HELLO 3`.
- A Java library may negotiate the protocol automatically or use its own default; check the configuration and version of the client you are using.

### 7.1. Practicing with redis-cli

```bash
# Test a RESP2 connection, execute commands, and display results
redis-cli -2 PING
redis-cli -2 HGETALL user:42

# Open a new connection using RESP3
redis-cli -3 PING
redis-cli -3 HGETALL user:42

# Open an interactive session; HELLO 3 and subsequent commands share the connection
redis-cli
```

In the interactive session above, enter sequentially:

```redis
HELLO 3
HSET user:42 name Lan age 29
HGETALL user:42
HELLO 2
HGETALL user:42
```

The output displayed by `redis-cli` depends on the output format mode, CLI version, and protocol; `HGETALL` items may look identical once formatted by the CLI. **The difference on the wire** lies in the leading byte `*` or `%` of the reply, which is not necessarily exposed on screen.

The `--raw` option tells the CLI to display values more simply, but precisely because it strips type labels in presentation, it is **not a reliable tool for distinguishing every RESP type**. To verify exact wire formats, inspect or decode the protocol using an appropriate tool in a test environment.

## 8. Pipelining and reply ordering

RESP allows a client to send multiple consecutive commands without waiting for each individual reply. This is **pipelining**: reducing RTT wait cycles and making better use of a single TCP connection.

For example, a client sends consecutively:

```redis
SET k:1 first
INCR counter
GET k:1
```

On a standard sequential connection, the server returns the corresponding replies in the order the commands were processed:

```text
+OK\r\n
:1\r\n
$5\r\n
first\r\n
```

To read them properly, the client must know that `+OK` belongs to `SET`, `:1` belongs to `INCR`, and the Bulk String `first` belongs to `GET`. This illustration assumes `counter` did not previously exist and no other writer is updating it.

**Pipelining differs from `MULTI`/`EXEC` transactions**:

- Pipelining optimizes sending and receiving commands; it **does not automatically turn multiple commands into a transaction**.
- `MULTI`/`EXEC` has Redis execution-grouping semantics; when used, multiple commands are queued and the results appear inside the array returned by `EXEC`.
- Pipelining over RESP3 must also handle **Push frames** that may arrive outside the "one command corresponds to the exact next frame" rule.

For a general example, a successful `EXEC` can return an array containing the results of the queued commands. A parser cannot simply split data by `\n` lines; it must read the full nested structure before concluding a reply is complete.

### 8.1. TCP can split or coalesce data frames

Suppose the server sends `$5\r\nhello\r\n`. In one socket read, the application might receive only `$5\r\nhe`, and then receive `llo\r\n` on another read. It is also possible for one read to receive two consecutive replies `+OK\r\n:1\r\n`.

A proper parser needs to maintain a **buffer and decoding state**:

1. Read the marker byte and metadata up to CRLF.
2. For Bulk String, read the exact declared number of bytes and the trailing two CRLF bytes.
3. For Array/Map/Set, continue reading the full number of elements or pairs.
4. Keep any remaining bytes in the buffer to decode the next frame.
5. When encountering a Push (RESP3), route it to the server-initiated message handler channel.

Do not make a single `read()` or `readLine()` call and assume you already have a complete reply.

## 9. Pub/Sub, server-initiated messages, and long-lived connections

When a client `SUBSCRIBE`s to a channel, Redis needs to push messages to the client **when a publisher sends them**, rather than just answering a `GET` command. This makes a Pub/Sub connection different from a simple request–response channel.

| Case | RESP2 | RESP3 |
| --- | --- | --- |
| Reply to normal command | Typically one reply in command order | Reply per command, with richer types |
| Receiving Pub/Sub events | Messages usually represented as Arrays; subscribed connections restrict which commands are allowed | Has Push frames, unambiguous to the client |
| Client handling frames not belonging to a pending request | Requires special handling for Pub/Sub mode | Must separate Push frames from command replies |

On a RESP2 connection that has entered subscribed mode, Redis restricts which normal commands are permitted. With RESP3, a client can send normal commands while still receiving Push messages on the subscribed connection, provided the library implements proper multiplexing and dispatching.

That **does not mean Pub/Sub persists messages**. A disconnected subscriber normally does not receive messages published while it was offline. If you need history retention, consumer groups, and reprocessing, evaluate **Redis Streams** with its dedicated retention and persistence characteristics.

## 10. From RESP to data types in Java

Java Redis clients such as Lettuce or Jedis let applications call high-level APIs. The library typically performs:

1. Connecting via TCP or TLS, authenticating, and selecting the protocol version if supported.
2. Encoding the command name and arguments into RESP bytes.
3. Sending commands and matching replies to the corresponding request/promise.
4. Decoding RESP into `String`, `byte[]`, `Long`, `List`, `Map`, another result, or an exception depending on the API.
5. Managing timeouts, reconnects, pipelines, and Pub/Sub/Push.

**Approximate mapping table** (not a Java type contract across all APIs):

| Value on the wire | Java type commonly returned by clients | Things to watch out for |
| --- | --- | --- |
| RESP Bulk String | `String` or `byte[]` | Depends on codec and encoding |
| RESP Integer | `Long` or numeric type per API | Does not automatically become a Java `boolean` |
| RESP Null | `null` or Optional/specialized state | Distinguish from an empty string |
| RESP Array | `List`, array, or specialized type | Arrays can be nested |
| RESP3 Map | `Map` or domain object | Keys/values may be binary |
| RESP3 Set | `Set` or corresponding collection | Do not depend on element ordering |
| RESP Error | Exception / API error | Should not be treated as a normal String value |
| RESP3 Push | Callback, listener, event stream | Do not match into the command response queue |

### 10.1. Illustrative RESP command encoder in Java

The Java example below only illustrates **encoding a command as an Array of Bulk Strings** from UTF-8 arguments. It is not a replacement for a full Redis client:

```java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;

public final class RespCommandEncoder {
    private static void writeAscii(ByteArrayOutputStream out, String text) {
        byte[] bytes = text.getBytes(StandardCharsets.US_ASCII);
        out.write(bytes, 0, bytes.length);
    }

    public static byte[] encode(String... args) {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        writeAscii(out, "*" + args.length + "\r\n");

        for (String arg : args) {
            byte[] bytes = arg.getBytes(StandardCharsets.UTF_8);
            writeAscii(out, "$" + bytes.length + "\r\n");
            out.write(bytes, 0, bytes.length);
            writeAscii(out, "\r\n");
        }
        return out.toByteArray();
    }

    public static void main(String[] args) {
        byte[] request = encode("GET", "user:42");
        System.out.println(new String(request, StandardCharsets.UTF_8));
    }
}
```

The key point is `bytes.length`, **not** `arg.length()`. In Java, `String.length()` counts UTF-16 code units, which can differ from the UTF-8 byte count. To support arbitrary binary values, a full encoder must accept `byte[]` instead of forcing all data through `String`.

The sample above does not connect a socket, decode replies, handle partial bytes, RESP3, timeouts, Pub/Sub, or protocol errors. In real Java/Spring applications, use a tested Redis client rather than writing your own parser, unless the goal is learning or building a protocol library.

## 11. Common protocol errors and how to diagnose them

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Parser reports incomplete data | TCP delivered only part of a frame, or fewer bytes than declared were received | Inspect buffer and exact-length reading rules |
| Results become misaligned after a command | Miscounted UTF-8 bytes, missing CRLF, or wrong Array length | Compare actual bytes sent against RESP metadata |
| `GET` returns `null` but app expects empty string | Not distinguishing `$-1`/`_` from `$0` | Check the key's value and null parser handling |
| Client expects Array but receives Map | Server/client negotiated RESP3; commands like `HGETALL` return the new type | Check `HELLO` and client RESP3 support |
| Parser reports invalid `>` byte | RESP3 Push is unsupported while the connection receives Pub/Sub/messages | Update parser or handle Push separately |
| `-NOAUTH`, `-NOPERM`, or `-WRONGTYPE` errors | Redis returned a valid protocol-level error frame | Check ACL/auth and command/data type; do not "fix" RESP |
| Slow even though the parser works properly | RTT, multiple round trips, large replies, heavy commands, or client blocking | Measure p95/p99, payload size, pipelining, `SLOWLOG`, and network |
| Reply type changes after reconnect | New connection has not negotiated the same RESP version | Check handshake on each connection/pool |

In particular, Redis data is often a byte string, yet clients may **automatically decode it as UTF-8**. If an application stores images, protobufs, or compressed data in values, use a binary-safe codec; you cannot assume every valid payload is text.

## 12. Practice reading and analyzing RESP frames

### Practice A — Counting bytes

Examine the message:

```text
*3\r\n
$3\r\n
SET\r\n
$4\r\n
name\r\n
$3\r\n
cà\r\n
```

Assume UTF-8. `cà` has two Unicode characters but three bytes. Therefore `$3` is correct; if you wrote `$2`, the parser would read one byte short and encounter invalid data at the CRLF section, causing a frame desynchronization error.

### Practice B — Reading a result array

```text
*4\r\n
:7\r\n
$0\r\n
\r\n
$-1\r\n
+OK\r\n
```

List each value along with its type: Integer 7, empty Bulk String, Null Bulk String, Simple String `OK`. This is an example of a mixed-type Array, commonly seen in aggregate or nested replies.

### Practice C — Switching from RESP2 to RESP3

A user runs `HGETALL` and receives a 4-element array in RESP2. When switching the connection to RESP3, they may receive a 2-pair Map. Explain why **the Redis data did not change at all**, yet the library's parser and return type need to support Map.

### Self-check questions

1. Why is Bulk String safer than splitting arguments by whitespace when transmitting binary values to Redis?
2. How do `$-1\r\n`, `$0\r\n\r\n`, and `_\r\n` differ?
3. When sending `GET user:42`, why does the Array start with `*2` and why must the length of `user:42` be `$7`?
4. What limitation of RESP2 `HGETALL` replies does RESP3 Map solve?
5. Why doesn't a new connection automatically use RESP3 just because another connection ran `HELLO 3`?
6. Does pipelining make `SET`/`INCR`/`GET` commands an atomic transaction?
7. How does a parser handling RESP3 Push differ from a parser that simply pairs each reply with one sent command?
8. Why might a single read from a TCP socket not be enough to completely decode a RESP Bulk String?

**Takeaway:** RESP is the byte-exchange language between a Redis client and server. RESP2 has five basic types; RESP3 preserves familiar representations and adds Null, Boolean, Double, Map, Set, Push, and other types. Clients typically send commands as an Array of Bulk Strings; the server returns a frame matching the result. Understanding marker bytes, CRLF, byte length, and per-connection protocol selection helps you implement Java clients, pipelining, and Pub/Sub properly, while diagnosing issues without confusing protocol errors with data or persistence errors.
