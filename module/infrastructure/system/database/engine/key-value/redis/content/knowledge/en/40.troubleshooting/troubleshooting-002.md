# WRONGTYPE, Argument Errors, and Mismatched Serialized Data

## Objectives and Scope

In the **Troubleshooting** chapter, this lesson helps distinguish three common error groups when a Java application works with Redis:

1. A command does not match the Redis data type stored at the key.
2. Syntax, argument count, or argument values violate the command contract.
3. Data bytes can be stored/read normally by Redis but do not match the serializer or schema Java is using.

After this lesson, you can collect evidence by layer, reproduce errors on a test namespace, identify the party writing against the contract, and choose a fix without deleting data that must be kept.

Redis CLI examples are for a dedicated test environment. Spring examples use **Spring Data Redis 3.5.x and Java 17 or later** as the API baseline; cross-check the actual project's version/serializer stack when applying.

## 1. Three Data Contract Layers

```mermaid
flowchart TD
    A[Java key and Java object] --> B[Serializer/codec produces bytes]
    B --> C[Command and arguments sent to Redis]
    C --> D[Redis data type at key]
    D --> E[Result bytes]
    E --> F[Deserialize into Java type/schema]
```

| Layer | Contract example | Typical error |
|---|---|---|
| Redis type | `profile:data` is a Hash, `counter` is a String | WRONGTYPE when using the wrong command family |
| Command/arguments | HSET requires field/value pairs, INCR requires a valid integer | Wrong arity, syntax, number, range, or option |
| Serialization/schema | Redis String value holds Profile v2 JSON in UTF-8 | Parse error, missing class/type metadata, incompatible fields |

A Redis String is a byte sequence, not a guarantee of "UTF-8 text" or "Java String". JSON, Java serialization, and compressed data can all be stored inside a Redis String. TYPE only reports the Redis structural class; it does not validate the inner object format.

A `RedisTemplate<String, Profile>` with Java generics does not inform Redis about the Profile class. It is the serializer that produces and reads bytes; the application must uphold that contract.

## 2. Classify by Error Message and Timing

| Observation | Group to inspect first |
|---|---|
| `WRONGTYPE Operation against a key holding the wrong kind of value` | Command versus existing TYPE |
| `wrong number of arguments` | Actual arguments sent, empty collection/map, or incorrect flattening |
| `syntax error` | Option order/combination, command version |
| `value is not an integer or out of range` | Numeric content, format, and integer bounds |
| `invalid expire time` | Expiration value/unit and command semantics |
| `unknown command` | Server/version/module and actual command |
| `SerializationException` | Underlying cause chain, serializer, format, and class |
| JSON parse/type mismatch | Input bytes, double encoding, schema/type metadata |
| `InvalidClassException` | Java serialization/class compatibility contract |
| Reads `null` while CLI sees the key | Endpoint/database, key bytes/serializer, routing, and race |

Do not apply the same retry policy to every row. Repeating the same HGETALL on a String will not fix the data type. Retrying deserialization on the same invalid payload usually only increases load and logs.

With async/reactive or pipelining, errors may surface when the future completes, the subscription receives an error, or batch results are collected. The stack trace location is not always where the command was initially created. You must correlate the error with the corresponding command/key and request.

## 3. WRONGTYPE: Inspect the Redis Structure First

### 3.1. A Minimal Reproduction Example

On an unused test namespace:

```text
HSET demo:wrongtype:profile:42 name An locale vi
TYPE demo:wrongtype:profile:42
GET demo:wrongtype:profile:42
```

TYPE returns `hash`; GET expects a String and thus returns WRONGTYPE. A suitable command to read a known field is:

```text
HGET demo:wrongtype:profile:42 name
```

Reversing directions also causes issues:

```text
SET demo:wrongtype:profile-json:42 '{"id":"42","name":"An"}'
TYPE demo:wrongtype:profile-json:42
HGETALL demo:wrongtype:profile-json:42
```

The value contains JSON, yet TYPE is still `string`, so HGETALL is invalid. Redis does not automatically convert a JSON object inside a String into a Redis Hash. See [TYPE](https://redis.io/docs/latest/commands/type/), [GET](https://redis.io/docs/latest/commands/get/), and [HGETALL](https://redis.io/docs/latest/commands/hgetall/).

### 3.2. Common Sources of Type Mismatches

- Two services use the same key pattern, but one stores a JSON String while the other uses a Hash.
- Cache keys collide with domain, session, lock, or counter keys.
- A deployment changes the storage layout while still reading the old namespace with new code.
- Scripts, admin tools, or test seeds create data violating the contract.
- A key builder drops a prefix/tenant, causing two independent objects to share a key.
- A template is mistakenly injected into a different access path.

The read error is where the issue is detected, not necessarily where it was caused. You must find the writer and owner of the key.

### 3.3. SET Can Change the Type Without Reporting WRONGTYPE

SET can generally replace a key's value according to its semantics, even if the key previously held a different type. Therefore, all SET calls succeeding does not prove there is no type conflict.

For example, a writer issuing SET with JSON onto a Hash key can cause subsequent reader HGET calls to fail. SET also has TTL semantics to consider: without choosing an appropriate expiration or `KEEPTTL`, the old expiration may be cleared or altered. See [SET](https://redis.io/docs/latest/commands/set/).

Do not use SET as a "type-fixing" operation in production without determining the old data, ownership, and TTL.

### 3.4. TYPE Followed by an Operation Does Not Form a Transaction

In a system with competing writers:

```text
reader TYPE key -> hash
writer SET key -> string
reader HGET key -> WRONGTYPE
```

Running TYPE before a command is only a point-in-time diagnostic step, not a race guard. If an invariant must be protected, you must fix key ownership or use an atomic/coordinated update mechanism. Do not add TYPE before every GET and assume the root cause is handled.

## 4. Bounded Evidence Collection Workflow

### 4.1. Verify Exactly Where Reads Occur

Document clearly:

```text
environment and endpoint/factory
Redis logical database if topology supports it
relevant primary/replica and shard
key pattern along with actual key bytes per serializer
command, argument count, and option types
application/driver/server versions
error timestamp and most recent verifiable writer
```

Do not log passwords or URIs with secrets. Keys may contain sensitive information; apply appropriate masking/correlation rules while keeping actual keys distinguishable.

Having the same configured hostname does not guarantee hitting the same node after topology discovery. Having the same Java String key also does not guarantee the same key bytes if serializers differ.

### 4.2. Start with Small Metadata

Example on a known key permitted for inspection:

```text
TYPE app:profile:v1:42
PTTL app:profile:v1:42
```

Once the type is known, choose bounded observations:

| TYPE | Initial observation |
|---|---|
| string | STRLEN, then GETRANGE for a small slice if permitted |
| hash | HLEN and HGET for known fields; bounded HSCAN per procedure |
| list | LLEN, LRANGE for a short slice |
| set | SCARD, SSCAN scoped as needed |
| zset | ZCARD, ZRANGE for a small slice with scores when needed |
| stream | XLEN, bounded XRANGE or group info depending on goal |
| none | Check misses, expiry, routing, and races; there is no current data to infer format |

Do not fetch HGETALL of a large Hash or an entire Stream just for a quick look. STRLEN/HLEN help choose an appropriate read strategy; see [STRLEN](https://redis.io/docs/latest/commands/strlen/) and [HLEN](https://redis.io/docs/latest/commands/hlen/).

### 4.3. Collect Sample Bytes Only Within Needed Scope

```text
GETRANGE app:profile:v1:42 0 63
```

This is a 64-byte limit example for a String, not permission to dump payloads into logs. Even an initial slice can contain sensitive data. Only collect when authorized and store using tools that preserve raw bytes under access control.

`redis-cli` may display binary data escaped. Raw mode only changes display formatting; it does not turn old bytes into valid JSON. See [GETRANGE](https://redis.io/docs/latest/commands/getrange/).

### 4.4. Do Not Confuse Internal Encoding with Application Serialization

`OBJECT ENCODING` can return how Redis internally represents an object as an optimized encoding. It does not say whether the Java object uses Jackson or JDK serialization. See [OBJECT ENCODING](https://redis.io/docs/latest/commands/object-encoding/).

DUMP returns a Redis binary representation meant for its specific purpose, not the application's original JSON, and it does not automatically include expiration details. If backup/investigation workflows use DUMP, TTL and metadata must be preserved separately using designed tooling. See [DUMP](https://redis.io/docs/latest/commands/dump/).

## 5. Argument Errors: Inspect the Actual Command, Not Just the Java Method

### 5.1. Arity and Pair Structure

Error example on a test namespace:

```text
HSET demo:args:profile name An locale
```

HSET requires valid field/value pairs; the trailing pair is missing a value. In Java, a similar error can come from flattening a map/list incorrectly or passing an empty collection to an API lacking appropriate semantics.

Do not catch null/empty collections and automatically convert them into the string `"null"` just to satisfy argument counts. Input contracts must be decided at the application level.

### 5.2. Time Units Must Not Be Inferred from Strings

```text
EXPIRE demo:args:key 5m
```

The CLI argument for EXPIRE is a number in the command's unit, not a Spring-style Duration string. `5m` may be valid in a framework configuration property, yet invalid when sent verbatim to a command expecting a number.

Similarly, zero/negative values, seconds/milliseconds, and absolute timestamps must be checked per command. A Java timeout value is not automatically converted to Redis expiration in the right unit if code picks the wrong API.

### 5.3. Versions and Options

A command/option absent on the current server can report unknown command or syntax error. Verify the actual server, modules, protocol-compatible proxies, and client version.

Do not silently strip an option just to make a command run without evaluating the new semantics. If a code path requires EXPIRE conditions, GETEX, or a module command, explicitly declare and check that deployment prerequisite.

### 5.4. Pre-Dispatch Errors vs. Server Errors Differ

The client may reject null, type, or parameters before sending. The server may return an error after receiving. With scripts or batches of operations, an error can even occur after some prior writes have executed.

Preserve the original cause in the exception chain. Do not convert every error into "Redis unavailable": schema/argument errors require code or data fixes, not higher timeouts/retries.

## 6. TYPE Is String, Yet INCR Still Fails

### 6.1. Numeric Content Is a Separate Contract

```text
SET demo:number:count hello
TYPE demo:number:count
INCR demo:number:count
```

TYPE returns string, yet the content is not a valid integer for INCR. This is not a Redis structural WRONGTYPE.

Forms to check:

- Non-numeric text.
- Decimal numbers sent to an integer command.
- JSON objects or JSON string literals instead of the numeric representation the command requires.
- Java serialization bytes or compressed data.
- Values exceeding Redis's supported integer bounds for the command.

INCR has its own numeric and range rules; see [INCR](https://redis.io/docs/latest/commands/incr/).

### 6.2. Serializers Can Break Counters at the Contract Level

A writer storing a Java `Long` via an object serializer may produce bytes that are not the numeric text Redis expects. Another writer using `increment` expects a Redis String holding a valid number.

Do not pick a serializer solely based on the Java generic `Long`. Lock down the storage representation of the counter. If a counter needs numeric operations in Redis, use a compatible byte/command contract instead of serializing an object and expecting Redis to interpret it.

### 6.3. Do Not Reset Counters to 0 to Hide Errors

A counter may represent a quota, sequence number, or business state. Deleting or resetting to 0 can break invariants. Find the authoritative source, valid value, and offending writer before fixing.

If it is purely regenerable cache, the rebuild procedure still requires ownership, load limiting, and preventing the faulty writer from continuing to write new data.

## 7. Mismatched Serialization: Redis May Not Report an Error

### 7.1. Various Formats Can All Be Redis Strings

| Writer stores | Reader expects | Possible outcome |
|---|---|---|
| UTF-8 text | JDK serialization | Invalid stream/header |
| JDK serialization | JSON | Parse error or bytes incompatible with JSON |
| JSON object | A JSON string literal | Type mismatch |
| Generic JSON with class metadata | Typed DTO without matching contract | Incompatible field/type metadata |
| Typed JSON v2 | Incompatible v1 class | Missing fields, wrong field types, or wrong semantics |
| Compressed data | Uncompressed JSON | Parse error |
| UTF-8 bytes | Different charset codec | Corrupted characters or different key/value |

A CLI GET reading bytes does not prove Java can deserialize them. Redis only confirms that a String operation was valid at the server layer.

### 7.2. Java Generics Do Not Configure a Serializer

```java
RedisTemplate<String, Profile> template = new RedisTemplate<>();
```

This line does not automatically select Profile JSON for values or UTF-8 for keys. Defaults and template initialization further determine the actual bytes. The RedisTemplate 3.5 API describes default serializers and dedicated serializer roles; see [RedisTemplate](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/RedisTemplate.html).

There are four slots that typically must be inspected separately:

```text
key serializer
value serializer
hash key serializer
hash value serializer
```

Configuring the value serializer does not automatically set the contract for Hash fields. `StringRedisTemplate`, business templates, cache managers, session repositories, and repository mappings may also use different serializers/keyspaces.

### 7.3. Different Key Serialization Can Create Two Keys

The same Java string `profile:42` encoded by a String serializer and a JDK serializer can become two different byte sequences. A tool displaying escaped characters can make them look similar or hard to distinguish.

Do not conclude a key was lost solely from `GET profile:42` in the CLI if the application uses different key bytes. Check the actual key serializer, endpoint/database, and keyspace within authorized bounds.

Changing the key serializer in code while keeping existing data does not automatically rename existing keys.

## 8. Common Format Bugs in Java

### 8.1. JSON Double Encoding

Desired JSON object:

```json
{"id":"42","displayName":"An"}
```

However, if you call `writeValueAsString(profile)` and then pass that string into a JSON serializer as a String object, the stored bytes may become a JSON string literal:

```json
"{\"id\":\"42\",\"displayName\":\"An\"}"
```

Both can be valid JSON yet have different root types. A reader expecting a Profile object may fail upon receiving a string. Choose one layer responsible for serialization: store the object with an appropriate serializer, or store JSON text using a String template under an explicit contract.

### 8.2. Class Metadata and Classpath

A generic serializer may store type metadata. Renaming a package/class, missing the class on another app, or changing the type policy can cause deserialization to fail.

Do not fix this by allowing arbitrary subtypes without a trust boundary. For Redis data writable by other applications, deserialization choices and write permissions must be reviewed together.

### 8.3. JDK Serialization and Class Changes

`InvalidClassException` may relate to a class failing the serialization contract, including a differing `serialVersionUID`. `StreamCorruptedException` indicates inconsistent stream information according to the parser, such as the reader receiving a different format.

Do not change `serialVersionUID` just to bypass the error and assume the data is semantically compatible. You must test the schema and actual state. Refer to [InvalidClassException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/InvalidClassException.html) and [StreamCorruptedException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/StreamCorruptedException.html).

### 8.4. Successful JSON Parsing Does Not Mean Valid Data

A `price` field parsed as a number whose unit changed from VND to cents is still a contract failure. A newly ignored field may be valid or may drop mandatory information.

Verify `schemaVersion`, required fields, ranges, enums, IDs, and business invariants after deserialization. Do not merely assert that the mapper throws no exception.

## 9. Configure a Template with an Explicit Contract

This example is specifically for JSON Profile values in a Redis String, targeting Spring Data Redis 3.5. Templates for flat/String Hashes should be configured with their own contracts.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration(proxyBeanMethods = false)
public class ProfileRedisConfig {
    public record Profile(int schemaVersion, String id, String displayName) {}

    @Bean("profileJsonRedisTemplate")
    public RedisTemplate<String, Profile> profileJsonRedisTemplate(
            RedisConnectionFactory connectionFactory) {
        RedisTemplate<String, Profile> template = new RedisTemplate<>();
        template.setConnectionFactory(connectionFactory);
        template.setEnableDefaultSerializer(false);
        template.setKeySerializer(StringRedisSerializer.UTF_8);
        template.setValueSerializer(
            new Jackson2JsonRedisSerializer<>(Profile.class));
        return template;
    }
}
```

Spring manages initialization of this bean. Because the default serializer is disabled and the example declares no hash serializers, do not use it as a general-purpose template for arbitrary Hash/object operations. Narrow configuration avoids unintended defaults.

The consuming layer must inject the exact bean via qualifier when multiple templates exist:

```java
public ProfileStore(
        @Qualifier("profileJsonRedisTemplate")
        RedisTemplate<String, ProfileRedisConfig.Profile> redis) {
    this.redis = redis;
}
```

The `Qualifier`, `redis` field, and enclosing class types must be declared according to your project's service. Write example:

```java
redis.opsForValue().set(
    "app:profile:json:v2:42",
    new ProfileRedisConfig.Profile(2, "42", "An"),
    Duration.ofMinutes(5)
);
```

Using a new versioned namespace intentionally avoids accidentally reading bytes of the old format. That is not yet a complete migration plan and can cause a cold cache; design an appropriate transition.

Serializer API references: [Jackson2JsonRedisSerializer 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/serializer/Jackson2JsonRedisSerializer.html) and [StringRedisSerializer 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/serializer/StringRedisSerializer.html).

## 10. Fix Root Causes and Data by Level of Responsibility

### 10.1. Find the Right Writer Before Rebuilding

A reference workflow:

```text
identify key/namespace and owner
    -> identify desired type/format/schema contract
    -> locate active versions/writers
    -> prevent faulty writer from producing new data
    -> choose repair/rebuild/migrate per source of truth
    -> verify old/new readers and TTL
```

If you only delete the failing key while the faulty writer remains alive, the error may return immediately. If both writers are "correct" according to their own contracts, the issue is a namespace/ownership collision, not merely a corrupted payload.

### 10.2. Cache Data with a Source of Truth

You may choose to invalidate/rebuild once verified that the data is truly regenerable cache and holds no incomplete responsibilities. You must:

- Preserve necessary evidence before fixing.
- Rate-limit rebuilds to prevent stampedes on the source.
- Ensure the new writer uses the agreed format.
- Preserve proper TTL and freshness policies.
- Verify stale cache cannot overwrite new data due to races.

Do not extend this approach to sessions, locks, queues, counters, or business ledgers merely because they also live in Redis.

### 10.3. Data That Must Be Kept or Has Multiple Readers

Migration may require a new keyspace/schema, scoped cutover, and reconciliation. Questions that must be answered:

```text
Is there a source of truth to regenerate from?
How long will old readers/writers remain active?
Is there dual-read, and how are formats distinguished?
Which format do writers write during the transition phase?
Must old TTLs/deadlines be preserved?
If rolling back, what data can old code still read?
When may old data be deleted and who owns that operation?
```

A fallback like "if JSON parse fails, try JDK deserializing any bytes" can widen risks and mask contract violations. If dual-format is required, use controlled detection rules, restrict allowed types, and set a clear migration end plan.

### 10.4. Online Migration Must Account for Competing Writers

Reading an old value, transforming it, and calling SET again can overwrite a newer update occurring in between. Reading PTTL and passing the same milliseconds after several seconds of processing can extend expiration.

Use versioning/CAS, snapshots, or an atomic/coordinated migration mechanism suited to the data. On Redis 7+ when contracts use absolute deadlines, deadline info can help avoid resetting expiration, though expired keys and state modified mid-flight must still be handled.

Do not use a long-running script scanning/converting the entire keyspace as a quick fix; it can block other clients and introduces its own failure paths.

## 11. Transactions, Scripts, and Pipelines: An Error Does Not Always Mean Zero Writes

### 11.1. Transaction Runtime Errors

A WRONGTYPE during EXEC does not mean other commands in the transaction were rolled back. Some commands may have succeeded. Queuing errors and execution errors have different semantics; see [Redis transactions](https://redis.io/docs/latest/develop/using-commands/transactions/).

Therefore, upon receiving a transaction error, reconcile related invariants and check how the adapter surfaces results; do not reflexively resend the entire command batch.

### 11.2. Script Partial Side Effects

A script may have written key A and then failed when operating on key B due to a wrong type. Non-interleaving atomicity does not automatically roll back commands written before the error.

Validate types/inputs and design error paths before writing scripts. After an incident, do not conclude "the script errored so nothing changed".

### 11.3. Pipelines Hide Error Locations Unless Results Are Mapped

Pipeline commands may be sent before responses are collected. Errors reported during result collection do not automatically pinpoint which command failed if the application loses input-to-result mapping.

Retain batch order, command category, and safe key scope information for correlation. Do not log full sensitive payloads just to find the failing element. Pipelining does not turn a batch into all-or-nothing.

## 12. Post-Fix Verification and Recurrence Prevention

### 12.1. Contract Tests Between Writer and Reader

A meaningful test suite should include:

| Test case | What must be proven |
|---|---|
| Writer writes, reader reads with real serializers | Redis type and object/schema match |
| Old code writes, new code reads | Compatibility during rollout |
| New code writes, old code reads if still serving | Bidirectional compatibility per policy |
| Invalid format/schema payload | Error is classified, not masked as a miss |
| Wrong key type | Detected accurately without auto-deleting data |
| Empty string, null/miss, Unicode | Distinct states are not conflated |
| Counter with chosen serializer | INCR operates on a valid numeric representation |
| TTL after update/migration | Expiration is not accidentally dropped or extended beyond policy |
| Namespaces of two flows | No collision on keys or auxiliary metadata |

Round-trip tests using only the same serializer may be insufficient: production writers and readers can be different components/versions. Construct the actual pairs that must remain compatible.

### 12.2. Metrics and Logs Expose Patterns

Track errors by category, command, template/codec, schema version, and writer version where available. Do not use individual keys or payloads as high-cardinality metric labels.

Notable patterns:

```text
WRONGTYPE spikes right after a rollout -> check key/type changes or new writers
Parse errors only in app B -> check B's serializer/classpath/modules
Random errors on the same prefix -> check multiple writers and races
Misses after switching templates -> check key serializer and factory/database
Counter errors after switching to JSON -> check actual numeric format in Redis String
```

Do not assign causality solely from timestamp correlation; use a safe sample/key and actual write path to verify.

## 13. Troubleshooting Practice

On a dedicated test namespace:

1. Create a Hash then call GET to observe WRONGTYPE, confirming with TYPE.
2. Create a JSON String then call HGETALL, explaining why JSON does not automatically become a Redis Hash.
3. Create String `hello` and call INCR, distinguishing numeric content errors from type errors.
4. Create a command missing an argument or with wrong expiration units, identifying whether the error is client-side or server-side.
5. Use two incompatible serializers on test data, reading the cause chain rather than only the outermost exception.
6. Compare the key bytes of a String serializer versus an object key serializer in a test, explaining why CLI and Java see different keys.
7. Produce double-encoded JSON and fix serialization at exactly one layer.
8. Design a v1-to-v2 format transition preserving TTL, writer concurrency, and rollback.
9. Write a contract test for a real writer/reader pair, including an old/new rollout version if needed.

Investigation record checklist:

```text
Which command and key bytes were actually used?
At what endpoint and time were TYPE/TTL/size observed?
Which writer owns the key, and what is the format/schema contract?
Which key/value/hash serializers are in effect?
Syntax error, Redis type error, or deserialization error?
What side effects occurred prior to the error that need reconciliation?
How to fix, preserve data/TTL, and stop faulty writers?
Post-fix evidence and recurrence-prevention tests?
```

The goal is linking the error message to a violated contract. Once Redis structures, commands, and Java bytes/schemas are clearly separated, fixes can target the exact layer instead of deleting keys, swapping serializers, or increasing retries by guesswork.