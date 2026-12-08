# Commands, Arguments, Return Values, and Error Categories

## 1. Why must you understand both commands and replies?

Redis is an in-memory key-value data system supporting String, Hash, List, Set, Sorted Set, Streams, TTL, persistence, replication, and clustering. When a Java application calls Redis to cache data, increment counters, read session state, or process queues, it does not just send a command name: each request consists of a **command**, **ordered arguments**, and receives **a typed reply or an error**.

In the **Protocols and Connections** chapter, the goal is to understand a Redis call from all three angles:

1. **Command semantics:** Which data does the command affect, which arguments are required, and which options alter its behavior?
2. **Reply semantics:** Is the return value a success status, data, a count, a result set, or an absent value? Which valid results carry a value of 0 or empty?
3. **Error semantics:** Is the error caused by syntax, data type, permissions, server state, topology, or network? Could the command have executed even though the client received a timeout?

Mastering these three angles helps prevent common mistakes such as treating 0 as a failed operation, confusing a nonexistent key with an empty string, retrying an **INCR** command after a timeout and incrementing twice, or interpreting **MOVED** as a data error instead of a signal to route to another node.

### Learning objectives

After this lesson, you will be able to:

- Read a Redis command's syntax and distinguish keys, values, options, integers, durations, cursors, and IDs.
- Explain how Redis uses **RESP2/RESP3** to encode requests and replies, without confusing `redis-cli` display output with data on the wire.
- Identify common reply types, especially **OK**, integers, strings, arrays/maps, null, and errors.
- Separate server errors from client-library/network errors; choose appropriate actions and bounded retries.
- Apply this knowledge to a Java Redis client and verify behavior with a lab that requires no server configuration changes.

## 2. Anatomy of a Redis command

A call usually takes the form:

~~~text
COMMAND key [argument ...] [OPTION ...]
~~~

However, exact syntax **depends on each command**. Not every command has a key, not all options sit at the end, and you should not infer an argument's type merely because a character string looks like a number or a key name.

Example:

~~~text
SET cart:42 "pending" EX 300 NX
    |          |       |   |
    |          |       |   +-- Set only if the key does not exist
    |          |       +------ 300-second TTL
    |          +-------------- String value to store
    +------------------------- Key
~~~

In this example:

| Component | Meaning | Notes |
| --- | --- | --- |
| **SET** | Redis command name | Command names and option keywords are typically case-insensitive |
| **cart:42** | Key name | Keys are byte strings; **Cart:42** and **cart:42** are two distinct keys |
| **pending** | String value | Redis stores bytes and does not automatically interpret this as a business enum |
| **EX 300** | Set a 300-second time-to-live | **PX** uses milliseconds; other options may exist depending on version |
| **NX** | Condition to write only if the key does not yet exist | When the condition is unmet, the reply may be null; that is a valid result |

Some other common syntax patterns:

~~~text
GET key
INCR key
HSET key field value [field value ...]
HGET key field
LPUSH key element [element ...]
SADD key member [member ...]
ZADD key score member [score member ...]
XADD key * field value [field value ...]
EXPIRE key seconds
SCAN cursor [MATCH pattern] [COUNT count]
~~~

A command can accept **variable-length arguments**: for example, HSET accepts multiple field/value pairs, XADD accepts multiple field/value pairs, and MGET accepts multiple keys. The order of each pair matters greatly. Administrative commands like **PING**, **INFO**, and **CLIENT LIST** have different forms from key-operating commands.

### 2.1. Argument groups to read accurately

| Group | Example | What to check |
| --- | --- | --- |
| Key | **session:42**, **order:{42}:status** | Naming conventions, case sensitivity; in Cluster, consider hash slots |
| Field | **email** in HGET profile:42 email | A field belongs to a Hash, not a standalone key |
| Member | Element of a Set/Sorted Set | An existing member can be added again; the returned count may be 0 |
| Value | **active**, JSON, binary payload | Redis does not validate JSON schemas or application object types |
| Integer / duration | **300** in EXPIRE, **1** in INCRBY | Must fit the value domain allowed by the command; errors occur if out of range |
| Float / score | **12.5** in ZADD | Sorted Set score type; returned values may use a string representation |
| Cursor / ID | **0** in SCAN, **0-0** in XREAD | Carries protocol or navigation meaning, not an arbitrary array offset |
| Option | **NX**, **XX**, **EX**, **COUNT**, **BLOCK** | May be mutually exclusive; syntax and Redis version govern valid combinations |

Redis data structures have different scopes and operations. For instance, the same key **user:42** cannot simultaneously be a Hash and a String. Calling **HGET user:42 name** while the key holds a String causes **WRONGTYPE**.

### 2.2. Pitfalls when writing commands in the terminal

In **redis-cli**, spaces usually separate arguments as interpreted by the shell/CLI; quotes let you send a string containing spaces as a single argument:

~~~bash
redis-cli -p 6379 SET greeting "Xin chao Redis"
redis-cli -p 6379 GET greeting
~~~

The arguments above **are not** actually split by spaces by the Redis server. The client library encodes them as elements of a RESP request; the quotes in the example are a terminal input rule, not part of the stored value. Special characters such as the asterisk **\*** when using XADD, curly braces in hash tags, or spaces in values must be quoted according to your shell.

For binary data, do not force bytes into strings with an arbitrary encoding; the application must choose an explicit codec/serializer. Redis treats keys/values as byte data, while Java clients usually provide convenience methods to encode Strings into UTF-8.

### 2.3. How to look up syntax instead of guessing

Redis lets you inspect command metadata:

~~~bash
redis-cli -p 6379 COMMAND INFO SET
redis-cli -p 6379 COMMAND INFO HSET
redis-cli -p 6379 COMMAND COUNT
~~~

On Redis versions supporting **COMMAND DOCS** (such as Redis 7.x versions), you can query further:

~~~bash
redis-cli -p 6379 COMMAND DOCS SET
~~~

The **COMMAND INFO** command provides metadata such as argument count, flags, and key position info per version. Do not treat a command's arity as complete syntax documentation: many commands have options and additional semantic constraints. When running across multiple Redis versions, verify the server version before using newer options.

## 3. From API to RESP: what does a request actually contain?

Redis uses **RESP (Redis Serialization Protocol)** to represent requests and replies. Typically, clients connect over TCP, possibly via TLS or a Unix-domain socket depending on configuration. RESP has self-describing message frames; the server does not rely on TCP packet boundaries to know when a command ends.

A standard request is typically an **array of strings**, where the first element is the command name and subsequent elements are the arguments. For example, an application calls:

~~~text
SET cart:42 pending
~~~

On the wire in RESP2, the request can be visualized as follows (**\r\n** represents the two CR and LF bytes; not four literal characters typed out):

~~~text
*3\r\n
$3\r\n
SET\r\n
$7\r\n
cart:42\r\n
$7\r\n
pending\r\n
~~~

Explanation: **\*3** is a three-element array; **\$3** is a 3-byte string holding the command name SET; **\$7** indicates the byte length of `cart:42` and `pending`. Values are delimited by **byte length**, so a value containing spaces or newlines can still be encoded accurately. With Unicode characters, the byte count does not necessarily equal the visible character count.

If SET succeeds, the simple reply is:

~~~text
+OK\r\n
~~~

A GET request:

~~~text
*2\r\n
$3\r\n
GET\r\n
$7\r\n
cart:42\r\n
~~~

If the value is `pending`, the server can send a String reply:

~~~text
$7\r\n
pending\r\n
~~~

If the key does not exist, RESP2 represents a **null bulk string** with:

~~~text
$-1\r\n
~~~

Important: the **(nil)** displayed in `redis-cli` is how the CLI renders a null value. On the wire, there is no literal **(nil)** text string in a GET reply for a missing key.

~~~mermaid
sequenceDiagram
    participant App as Java Application
    participant Codec as Redis client / RESP codec
    participant Redis as Redis server
    App->>Codec: get("cart:42")
    Codec->>Redis: RESP array [GET, cart:42]
    Redis-->>Codec: RESP bulk string or null
    Codec-->>App: Java String or null
~~~

### 3.1. Why can a request be delivered across multiple reads?

TCP is a byte stream and does not guarantee that one client `write` corresponds to one server `read`. Redis uses RESP lengths to determine when enough bytes have arrived for a command, even if the socket receives them across multiple packets or multiple commands are coalesced into one packet. With pipelining, a client sends multiple requests back-to-back without waiting for individual replies; the server returns results **in command order on the same connection**. RESP has no universal request ID for matching replies: the client must track the order of pending commands.

When a connection also uses push messages (especially in RESP3 or Pub/Sub modes), the client needs a compatible decoder/dispatcher to distinguish server-initiated push messages from replies to sent commands.

## 4. RESP2 and RESP3: how do reply types differ?

**RESP2** is widespread due to its simplicity: Simple String, Error, Integer, Bulk String, and Array are its core types. **RESP3**, available since Redis 6, adds richer representation types such as Null, Boolean, Double, Map, Set, Push, and others. Many commands have the **same semantics**, but the shape of the returned data changes according to the negotiated protocol.

| Meaning | RESP2 | RESP3 | Application example |
| --- | --- | --- | --- |
| Simple String | **+** | **+** | **+OK**, **+PONG** |
| Data string | Bulk String **\$** | Blob String **\$** | GET result |
| Integer | **:** | **:** | INCR, DEL, EXISTS |
| Element sequence | Array **\*** | Array **\*** | LRANGE, SCAN |
| Absent value | Null Bulk **\$-1** or Null Array **\*-1** depending on context | Null **_** | GET on nonexistent key |
| Server error | Simple Error **-** | Simple Error **-**, plus Blob Error **!** | WRONGTYPE, NOAUTH |
| Map | Usually uses an array per command convention | Map **%** | HGETALL |
| Set | Usually uses an array | Set **~** | SMEMBERS |
| Boolean, floating-point | Usually represented as numbers/strings per command | Boolean **#**, Double **,** | Some command replies/metadata |
| Push notification | Relies on dedicated rules, e.g., Pub/Sub | Push **>** | Pub/Sub, invalidation |

Beyond the types above, RESP3 also has Big Number, Verbatim String, and Attribute. Not every command uses every type; applications should not assume that upgrading the protocol automatically turns all numeric strings into Numbers or all arrays into Maps.

Clients can negotiate RESP3 with:

~~~bash
redis-cli -p 6379 HELLO 3
~~~

The **HELLO 3** command applies to **the current connection only**. If sent in separate `redis-cli` invocations, a subsequent command from a new `redis-cli` process does not inherit the old connection's protocol. Some versions of `redis-cli` support the **-3** flag to open a connection directly in RESP3:

~~~bash
redis-cli -3 -p 6379 HGETALL profile:42
~~~

Application code should use a client with explicit RESP3 support instead of manually parsing text output printed by `redis-cli`. **HGETALL** in RESP2 may be an array of alternating field/value elements, whereas in RESP3 it is a Map; a good Java client maps them to meaningful API types.

## 5. Do not equate "success" with a single return value

Redis replies according to **each command's semantics**; not every write returns Boolean true and not every read returns a String.

| Command | Example | Typical reply type / meaning |
| --- | --- | --- |
| **PING** | PING | Simple String **PONG** |
| **SET** | SET k value | Simple String **OK** on write success; with conditional options, may return null |
| **GET** | GET k | String containing the value, or null if the key does not exist |
| **INCR** | INCR counter | Integer: **new value** after incrementing |
| **HSET** | HSET h field value | Integer: **number of newly added fields**, not the number of updated fields |
| **HGET** | HGET h field | String or null if the field/key does not exist |
| **LPUSH** | LPUSH queue item | Integer: **new list length** |
| **LPOP** | LPOP queue | One element, or null when the list/key is empty |
| **SADD** | SADD tags redis | Integer: **number of newly added members** |
| **SMEMBERS** | SMEMBERS tags | Collection of members, possibly empty |
| **ZADD** | ZADD ranks 10 alice | Integer: number of newly added members by default |
| **ZSCORE** | ZSCORE ranks alice | Score value or null; score may be represented as a numeric string at the protocol/API level |
| **XADD** | XADD stream * type created | ID of the newly created entry, as a string |
| **XREAD** | XREAD COUNT 2 STREAMS stream 0-0 | Result set grouped by stream and entry, or null if BLOCK is used and wait expires |
| **DEL** | DEL k1 k2 | Integer: **number of keys actually deleted** |
| **EXISTS** | EXISTS k1 k2 | Integer: **number of keys found**, not necessarily just 0/1 |
| **EXPIRE** | EXPIRE k 60 | Integer **1** if TTL was set, **0** if it could not be applied |
| **TTL** | TTL k | Seconds remaining, **-1** if key exists without a TTL, **-2** if key does not exist |
| **SCAN** | SCAN 0 MATCH user:* | Result containing the **next cursor** and the list of keys from that scan iteration |
| **XACK** | XACK stream group id | Integer: number of entries successfully acknowledged |

The displayed Java/CLI type may differ from the raw protocol representation. Always read the documentation and test with the exact Redis version and client library you are running.

### 5.1. Same return value 0, different meanings

~~~bash
redis-cli -p 6379 DEL demo:missing
redis-cli -p 6379 EXISTS demo:missing
redis-cli -p 6379 EXPIRE demo:missing 60
~~~

In an environment without the key `demo:missing`, all three return Integer **0**. The commands were processed normally by the server:

- **DEL = 0:** no keys were deleted because the key did not exist.
- **EXISTS = 0:** the key was not found.
- **EXPIRE = 0:** TTL could not be applied because the key does not exist.

Thus **0 is not a Redis error**. Similarly, HSET returning 0 may simply mean an existing field was updated.

### 5.2. Distinguishing null, empty string, empty collection, and errors

~~~bash
redis-cli -p 6379 SET demo:empty ""
redis-cli -p 6379 GET demo:empty
redis-cli -p 6379 GET demo:missing
redis-cli -p 6379 LRANGE demo:missing 0 -1
redis-cli -p 6379 HGETALL demo:missing
~~~

The results have distinct meanings:

| Result | Meaning |
| --- | --- |
| **GET demo:empty → empty string** | Key exists, value is a 0-byte string |
| **GET demo:missing → null** | Key does not exist |
| **LRANGE demo:missing ... → empty list** | No elements to return |
| **HGETALL demo:missing → empty collection/map** | No fields in the Hash; not equivalent to an error |
| **GET on a key holding a Hash → WRONGTYPE** | Command cannot be applied to the current data type |

When designing a Java API, do not use a special string like **"null"** to simulate a missing key; if the application actually stores that four-character string, it is valid data. Use null/Optional or explicit driver result types instead.

## 6. Categories of errors returned by the Redis server

RESP represents errors as an **Error reply**, usually starting with an error code such as **ERR**, **WRONGTYPE**, **NOAUTH**, **NOPERM**, etc., followed by a message. Example of a RESP2/RESP3 simple error reply:

~~~text
-WRONGTYPE Operation against a key holding the wrong kind of value\r\n
~~~

In `redis-cli`, this line is usually displayed as **(error) WRONGTYPE ...**; Java libraries typically convert it into an exception. The error code matters more than the exact message text because detailed descriptions can change across versions.

### 6.1. Syntax, argument, and wrong data type category

| Code / symptom | Typical cause | Remediation |
| --- | --- | --- |
| **ERR wrong number of arguments** | Missing/extra arguments; e.g., GET without a key | Fix command-building code and check syntax |
| **ERR syntax error** | Wrong option, invalid argument order/combination | Check command documentation / Redis version |
| **ERR value is not an integer or out of range** | INCR on a String that is not a valid integer, or duration/integer out of bounds | Validate data and value range; avoid blind casting |
| **WRONGTYPE** | Calling a Hash command on a String or another type | Fix key/type design or use the matching command |
| **ERR unknown command** | Command name does not exist or was disabled/renamed via configuration | Check version, configuration, and command name |
| **CROSSSLOT** | Keys in an operation do not satisfy the same-slot requirement in Cluster | Design hash tags or split operations intentionally |

**Reproducible WRONGTYPE example:**

~~~bash
redis-cli -p 6379 SET demo:type "text"
redis-cli -p 6379 HGET demo:type name
~~~

The second command fails because `demo:type` is currently a String. Do not solve this with repeated retries: this is a data contract or calling-code bug.

### 6.2. Authentication and authorization category

| Error code | Main meaning | Action |
| --- | --- | --- |
| **NOAUTH** | Connection is not yet authenticated to run commands requiring permission | Check auth configuration and login flow |
| **WRONGPASS** | Invalid credentials or user cannot be used per configuration | Fix credentials, user/ACL state |
| **NOPERM** | User is connected but lacks permission for the command/key/channel | Review ACL policy and allowed key/channel scope |

Do not fix a `NOPERM` error by opening up all permissions for the application account. Instead, identify the commands, key patterns, and Pub/Sub channels the application truly needs. Do not log passwords, tokens, or print raw sensitive information to the command line or error logs.

### 6.3. Server state, resource, and script category

| Error code | Common cause | Reasonable action |
| --- | --- | --- |
| **LOADING** | Redis is reloading data from persistence and cannot yet serve regular commands | Check startup duration and recovery state; wait with a bounded limit |
| **OOM** | Redis reached its memory limit and current policy disallows operations needing more RAM | Check `maxmemory`, eviction policy, key sizes, memory, and load |
| **BUSY** | Redis is busy executing a long script, causing certain other commands to be rejected | Analyze the script, runtime, and operations; do not retry aggressively |
| **NOSCRIPT** | EVALSHA requested a SHA not present in the node's script cache | Ensure the script is loaded on the right node, or use a safe load/evaluate mechanism |
| **EXECABORT** | MULTI transaction aborted due to an error while queuing commands or corresponding state | Inspect the root error before EXEC; fix the transaction instead of blind retries |
| **READONLY** | Application is sending a write command to a read-only replica or an endpoint no longer acting as primary | Rediscover primary and check connection/topology configuration |

Do not assume every error containing OOM means the server host is out of physical RAM: Redis has its own memory limit settings, memory pools, and eviction policies. Similarly, LOADING is usually a **transient state**, but recovery duration must be monitored to avoid blocking application threads indefinitely.

**NOSCRIPT** can appear after a restart or failover when the target node's script cache differs from the old node's; the client can reload the script as needed. When a script has side effects, you must still consider timeout scenarios that leave execution state uncertain.

### 6.4. Topology and clustering category

| Error code / reply | Meaning | What should the client do? |
| --- | --- | --- |
| **MOVED** | The slot is currently owned by another node in the Cluster | Follow the redirect and refresh the slot mapping |
| **ASK** | Temporary redirect during slot migration | Send ASKING to the target node and execute the appropriate command; do not treat the mapping as permanently changed |
| **CROSSSLOT** | Command accesses keys that are not in the same slot as required | Fix key/hash-tag design or split logic; do not blindly repeat the same command |
| **TRYAGAIN** | Temporary cluster condition unable to process the command yet, e.g., during slot migration | Bounded retry with backoff and topology refresh where appropriate |
| **CLUSTERDOWN** | Cluster cannot serve part/all requests due to cluster state or slot coverage | Check nodes, quorum, slot coverage, and cluster health; alert on incident |
| **READONLY** | Write command sent to a replica | Rediscover primary/master and inspect driver |

For example, a node may return:

~~~text
-MOVED 12182 10.0.0.22:7002\r\n
~~~

This is a **RESP-syntax error reply**, but operationally it is a **routing directive**, not an indication that the key or value is wrong. Use a Redis Cluster-aware client. In a Sentinel setup, clients must discover the primary through Sentinel; Sentinel does not forward `GET`/`SET` commands on behalf of the application.

## 7. Redis-returned errors vs. network and client-library errors

This distinction is critical when designing retries.

~~~mermaid
flowchart TD
    A["Application invokes command"] --> B{"Received a Redis reply?"}
    B -- "Yes" --> C{"Error reply?"}
    C -- "No" --> D["Decode valid result: OK, number, string, null, collection"]
    C -- "Yes" --> E["Classify Redis error code"]
    B -- "No" --> F["Connection, timeout, TLS, DNS, client, or network error"]
    E --> G["Fix input/ACL/type or route/conditionally retry"]
    F --> H["Assess possibility command ran; handle idempotency"]
~~~

**Redis-returned errors:** the server received, parsed, or processed the request and returned a protocol error message. Examples: WRONGTYPE, ERR syntax error, NOPERM, MOVED.

**Client/network errors:** the application did not read a complete Redis reply. Examples:

- Unable to connect due to **connection refused**, DNS failure, or broken network route.
- **TLS handshake** failure, mismatched certificate or cipher configuration.
- **Connect timeout** before establishing the connection.
- **Command timeout** due to slow network, client waiting for a connection, stalled commands, or reply not arriving before the deadline.
- Socket closed while request/response was in flight; retries and reconnects managed by the connection pool/driver.
- Application itself cancels the request or encounters a serialization/deserialization error.

A timeout **does not prove** the server failed to execute the command. There are three possibilities:

1. The request never reached Redis; no side effects occurred.
2. The request arrived, yet the command has not/did not run; the application still does not know for certain.
3. The command executed, but the reply was delayed or lost on the way back.

For example, the client calls **INCR order:sequence**, Redis increments from 10 to 11, and the socket drops before Integer 11 is received. If the application automatically resends INCR, the value becomes 12. To avoid duplicate processing, use an **idempotency key**, record request IDs, use suitable transaction constraints, or verify state before deciding to retry; you cannot rely solely on whether an ACK/OK arrived.

### 7.1. Practical error-handling matrix

| Situation | Immediately retry raw command? | Reason |
| --- | --- | --- |
| **WRONGTYPE, ERR syntax error** | **No** | Input/schema/code is wrong; retrying does not fix the cause |
| **NOAUTH, NOPERM** | **No** | Permissions/authentication must be resolved |
| **CROSSSLOT** | **No** | Keys or operations must be redesigned |
| **MOVED, ASK** | **Via Cluster client** | Requires proper routing, topology refresh/ASKING |
| **READONLY** | **After selecting primary** | Resending to the current replica will still fail |
| **LOADING, TRYAGAIN** | **Conditionally** | Backoff, max attempts, and system health monitoring |
| **OOM, CLUSTERDOWN** | **Do not retry aggressively** | Resource/cluster issue must be addressed; limit retries per service policy |
| **NOSCRIPT** | **Can load script and retry** | Ensure correct script and consider idempotency |
| **Timeout on GET** | **Usually yes** | Re-reading causes no data mutation; still enforce a deadline |
| **Timeout on SET with fixed value** | **Depends on semantics** | May overwrite a newer value written by another client, or refresh TTL |
| **Timeout on INCR/LPUSH/XADD** | **Do not auto-retry blindly** | Can produce duplicate side effects |

Retry principle: determine whether **the command is business-idempotent**, enforce an overall deadline, cap max attempts, apply backoff with jitter, and prevent multiple clients from piling onto an overloaded server. Log the error code, command type, timing, and appropriate endpoint; do not log full sensitive values.

## 8. Pipelines, transactions, and multi-layered replies

### 8.1. Pipeline: each command still has its own reply

**Pipelining** sends multiple requests over one connection without waiting for individual replies, reducing network round trips. Example:

~~~text
Client sends:
  SET k1 a
  INCR cnt
  GET k1

Server replies in order:
  OK
  (integer) 1
  "a"
~~~

If the second command encounters a data type error, the second reply may be **WRONGTYPE** while the first and third commands still execute. A pipeline **does not** create an atomic transaction and **does not** auto-rollback. A pipelining client must consume replies in exact order and must not treat one successful result as proof for the whole batch.

### 8.2. MULTI/EXEC: distinguishing QUEUED, queueing errors, and runtime errors

With a transaction, Redis returns **QUEUED** when a command is accepted into the queue after MULTI. Only upon **EXEC** are the commands executed. When EXEC returns, the result may be an array containing values or **errors for individual commands**.

To try this on **a single connection**, open an interactive session:

~~~bash
redis-cli -p 6379
~~~

Then enter sequentially:

~~~text
SET demo:tx:count 5
MULTI
INCR demo:tx:count
LPUSH demo:tx:count value
EXEC
GET demo:tx:count
~~~

Meaningful reply flow:

| Command | Typical result | Explanation |
| --- | --- | --- |
| SET | OK | Key holds String "5" |
| MULTI | OK | Starts the transaction |
| INCR | QUEUED | Not executed yet, only queued |
| LPUSH | QUEUED | Still queued even though the key is actually a String |
| EXEC | An array: Integer 6, Error WRONGTYPE | INCR succeeded, LPUSH failed because the key is not a List |
| GET | String "6" | Value was incremented; transaction does not roll back succeeded operations |

**The atomicity of MULTI/EXEC means no commands from other clients interleave during execution of the queued commands**, not an SQL-style rollback mechanism. If a syntax/arity error is detected during queuing, the transaction may be aborted with EXECABORT. If a data-type error is only detected at EXEC time, other commands can still run and the result holds per-command errors.

With **WATCH**, if a watched key is modified before EXEC, the transaction can be aborted and EXEC returns a protocol-appropriate null result; this signals an optimistic concurrency failure, not necessarily a Redis error reply.

### 8.3. Pub/Sub and server-initiated messages

In Pub/Sub mode, server-pushed messages may not correspond to a specific GET/SET request. RESP2 has special rules for subscribed connections; RESP3 has the **Push** type to represent server-initiated messages. Client libraries need to distinguish server-pushed events from command replies so they do not misroute data into a Future or callback.

## 9. Handling replies properly in Java with Lettuce

The Java example below demonstrates how Redis data types map to Java types. Assume a Lettuce version compatible with your Redis server is installed and the test environment requires no extra TLS/auth:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisCommandExecutionException;
import io.lettuce.core.RedisCommandTimeoutException;
import io.lettuce.core.RedisConnectionException;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisReplyExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> commands = connection.sync();

            String status = commands.set("lab:reply:state", "ready"); // "OK"
            String value = commands.get("lab:reply:state");         // "ready"
            String absent = commands.get("lab:reply:missing");      // null
            Long added = commands.hset("lab:reply:user", "name", "An"); // 1 if new field
            Long ttl = commands.ttl("lab:reply:state");              // -1 if no TTL set
            Long deleted = commands.del("lab:reply:missing");        // 0 if key absent

            System.out.printf(
                "status=%s, value=%s, absent=%s, added=%d, ttl=%d, deleted=%d%n",
                status, value, absent, added, ttl, deleted
            );
        } catch (RedisCommandExecutionException e) {
            // Redis returned an error reply: classify and fix root cause by error code.
            System.err.println("Redis command rejected: " + e.getMessage());
        } catch (RedisCommandTimeoutException e) {
            // Command may have already run on server; consider idempotency before retrying.
            System.err.println("Redis command timed out: " + e.getMessage());
        } catch (RedisConnectionException e) {
            // Could not establish or maintain connection.
            System.err.println("Redis connection failed: " + e.getMessage());
        } finally {
            client.shutdown();
        }
    }
}
~~~

Key takeaways:

- **SET** can map to String **"OK"**; with NX/XX options it can return null.
- **GET** can return **null** if the key is absent, even though the call did not fail.
- **HSET**, **TTL**, and **DEL** typically return Long numbers per API; 0 and -1 carry valid meanings.
- **RedisCommandExecutionException** represents errors returned by Redis; **RedisCommandTimeoutException** differs in meaning and requires checking before retrying.
- **RedisConnectionException** reflects connection problems; in Sentinel/Cluster setups, the driver must automatically refresh the appropriate endpoint/topology.

In real projects, catching an exception just to print it and continue can mislead the application into thinking the command succeeded. Convert errors into explicit business outcomes, log with context, record metrics, and decide error propagation/retries at a layer with sufficient knowledge of the request.

### 9.1. Do not parse redis-cli output as an API

`redis-cli` is an interactive tool that interprets Integer, Array, nil, String, and Error into human-readable formats. **redis-cli --raw** alters output formatting, yet it does not turn every result into a simple data type that can be safely split by lines. For instance, a String can contain literal newlines, and a RESP3 map differs structurally from a RESP2 array.

In Java applications, use the Redis client's codecs and APIs to read typed values; if exchanging JSON, define serializers, schemas, and decode error handling separately from Redis server errors. Invalid JSON can trigger an application error after GET has already succeeded: that is **not WRONGTYPE** if Redis merely stored a String.

## 10. Practice: producing four result types and three error categories

This lab uses a local Redis instance on port 6379, creating only keys prefixed with **lab:reply:**. Adjust host/port for your learning environment. Do not run high-impact admin commands, and you do not need Sentinel or Cluster enabled.

### Step 1 — Success status and string data

~~~bash
redis-cli -p 6379 SET lab:reply:state "active" EX 120
redis-cli -p 6379 GET lab:reply:state
redis-cli -p 6379 GET lab:reply:unknown
~~~

Observe:

- **SET** returns **OK**, because the write succeeded.
- **GET state** returns the string **active**.
- **GET unknown** returns null/nil depending on `redis-cli` display mode.

### Step 2 — A result of 0 is still valid

~~~bash
redis-cli -p 6379 HSET lab:reply:profile name An
redis-cli -p 6379 HSET lab:reply:profile name Binh
redis-cli -p 6379 EXISTS lab:reply:unknown
redis-cli -p 6379 TTL lab:reply:unknown
redis-cli -p 6379 TTL lab:reply:profile
~~~

Explanation:

- The first HSET returns **1** because it adds a new field; the second typically returns **0** because it updates an existing field.
- EXISTS on a missing key returns **0**.
- TTL on a missing key returns **-2**.
- TTL on a key that exists without an expiration returns **-1**.

### Step 3 — WRONGTYPE error

~~~bash
redis-cli -p 6379 SET lab:reply:kind string-value
redis-cli -p 6379 HGET lab:reply:kind name
~~~

The second command returns WRONGTYPE; retrying the exact same command repeatedly will not turn a String into a Hash.

### Step 4 — Argument and value-domain errors

~~~bash
redis-cli -p 6379 GET
redis-cli -p 6379 SET lab:reply:count abc
redis-cli -p 6379 INCR lab:reply:count
~~~

GET without a key reports wrong number of arguments. INCR on the non-integer string **abc** reports a numeric data error rather than returning a valid Integer.

### Step 5 — An unmet write condition is not a server error

~~~bash
redis-cli -p 6379 SET lab:reply:once "first" NX
redis-cli -p 6379 SET lab:reply:once "second" NX
redis-cli -p 6379 GET lab:reply:once
~~~

The first SET NX returns **OK** if the key did not exist; the second returns null/nil because the NX condition was unmet, and the value remains **first**. Here, a null result means **the conditional operation made no modification**, not a Redis exception.

### Step 6 — Clean up lab data

~~~bash
redis-cli -p 6379 DEL lab:reply:state lab:reply:profile lab:reply:kind lab:reply:count lab:reply:once
~~~

The integer returned by DEL is the actual number of deleted keys. The lab intentionally uses keys unlikely to collide, yet should still be run on a dedicated learning Redis instance since SET/DEL affects matching keys.

## 11. Choosing the right reply handling for each business scenario

| Need | Applicable command / group | Required result handling |
| --- | --- | --- |
| Cache read | **GET** | Null → cache miss; empty string → valid empty value present; network error → do not conclude cache miss |
| Populate cache only if absent | **SET key value NX EX ...** | OK → newly created; null → already exists |
| View counter | **INCR** | Integer → incremented value; timeout → unknown whether incremented |
| Update user field | **HSET** | 1 → new field; 0 → existing field updated; WRONGTYPE → schema mismatch |
| Confirm deletion | **DEL** | 0 → no keys to delete; positive integer → count of deleted keys |
| Session expiration | **TTL** | -2 → no session; -1 → session has no TTL; non-negative → time remaining |
| Read messages from Stream | **XREAD/XREADGROUP** | Parse stream, entry ID, and fields/values; distinguish wait timeout from error |
| Scan keys in batches | **SCAN** | Loop by cursor until it returns 0; COUNT is a hint and empty batches can occur |
| Multi-operation transaction | **MULTI/EXEC** | QUEUED only means queued; inspect every individual result inside EXEC |
| Cluster access | **Cluster-aware client** | Handle MOVED/ASK, CROSSSLOT, and topology refresh |

With **SCAN**, do not exit the loop prematurely just because one batch returns zero keys: end of traversal is signaled by **cursor 0**. When the keyspace mutates during scanning, keys may appear repeatedly or be missed if transient per scan mechanics; application logic must tolerate duplicates where appropriate.

## 12. Verification and logging rules when handling commands

1. **Know the exact command syntax being called.** The same command name with NX, XX, GET, EX, or newer options can change both execution conditions and reply type.
2. **Distinguish valid data from errors.** Null, Integer 0, TTL -1/-2, and empty collections each carry specific semantics; do not collapse them into a single Boolean success flag.
3. **Read data types according to client/protocol.** When using RESP3, collections may be represented as Maps/Sets; never parse `redis-cli` text output directly.
4. **Handle exceptions by the layer causing the error.** Error replies carry Redis codes; timeouts and connection failures are transport/client errors where command execution status may be unknown.
5. **Retry based on business side effects.** GET is usually safe to retry; INCR, LPUSH, XADD, and write transactions carry duplication risk; enforce deadlines and idempotency.
6. **Let the driver manage topology.** Sentinel-aware clients discover the primary; Cluster-aware clients handle hash slots and MOVED/ASK. Never endlessly retry cross-slot commands or direct writes to replicas.
7. **Measure latency from both sides.** Metrics like SLOWLOG/INFO commandstats show server-side processing time; the client side also includes connection pool, DNS, TLS, network, and queue wait times.
8. **Keep logs safe and useful.** Record command type, error code, latency, endpoint, and trace ID; avoid logging raw values, passwords, session/tokens, or personal data.

## 13. Self-check questions

1. If **GET** returns null and **DEL** returns Integer 0, did both commands fail? Explain.
2. Why does **HSET** return 0 even though a field's value was just changed?
3. Can Redis return **OK** for a SET command before data is replicated or durably fsynced? How does that relate to failover?
4. When a Java client times out after **INCR**, should it resend INCR immediately? What mechanism prevents double incrementing?
5. What are the differences between **WRONGTYPE**, **NOAUTH**, **MOVED**, and a **connection refused** error?
6. Does **QUEUED** inside MULTI prove the command succeeded? Does EXEC roll back prior commands when a runtime error occurs?
7. If SCAN returns an empty list with a non-zero cursor, can you stop scanning?
8. How do RESP2 and RESP3 differ in representing Hashes/maps and null? Why use a Redis client library instead of parsing CLI output?

A consistent way to read any Redis command is to determine in order: **what inputs (command and arguments) are sent**, **what reply type the command produces**, and **whether the received reply represents a business result, a Redis error, or a lost connection**. Distinguishing these layers is the foundation for building reliable caches, transactions, Streams, Java clients, and recovery logic when Redis encounters issues.
