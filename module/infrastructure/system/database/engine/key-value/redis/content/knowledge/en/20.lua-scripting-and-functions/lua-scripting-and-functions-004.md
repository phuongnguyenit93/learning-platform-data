# Return Data Types Between Lua and RESP in Redis

When using `EVAL`, `EVALSHA`, or **Redis Functions** (`FCALL`), an application sends a Lua program to Redis. That program invokes Redis commands like `GET`, `HGETALL`, `SMEMBERS`, or `INCR`, processes results in Lua, and returns a value to the client. There are at least **two type conversions** along the path, and they do not necessarily use the same protocol version.

This is the root of very real bugs: a missing field becomes `false` rather than `nil` in Lua; `0` evaluates as **truthy**; a decimal number returned directly gets truncated; a Lua table with named fields does not automatically become a JSON object; an array containing a `nil` hole gets truncated; or the same script is interpreted differently by a Java client under RESP2 vs. RESP3.

This lesson belongs to the **Lua and Functions** chapter of the Redis module, supporting atomic transaction design, access control, caching, concurrency, Redis Cluster, and Java applications. The focus is the **output data contract** between Redis commands, the Lua runtime, RESP, and the client, rather than Lua syntax alone.

> **Version scope:** The core rules apply to Redis Lua scripting. RESP3 and `redis.setresp(3)` were introduced in Redis 6.0; certain advanced reply types such as big numbers and verbatim strings are supported in Lua starting in Redis 7.0. Redis Functions (`FUNCTION LOAD`/`FCALL`) appeared in Redis 7.0. Always check your project's actual Redis version and Java driver before using advanced examples.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Diagram the flow **Redis command → RESP → Lua → RESP → Java/CLI**, pinpointing each type-conversion boundary.
2. Distinguish **RESP2** and **RESP3**, as well as the separate roles of `redis.setresp(3)` and `HELLO 3`/`redis-cli -3`.
3. Read the exact Lua types returned by `redis.call()`/`redis.pcall()`: number, string, table, false/nil, status, and error.
4. Predict outcomes when Lua returns decimal numbers, booleans, array tables, keyed tables, or tables containing `nil`.
5. Return **status**, **error**, **array**, **map**, **set**, **double**, and **JSON string** replies purposefully.
6. Avoid pitfalls such as `if redis.call('EXISTS', key) then` or treating Lua tables as JSON objects.
7. Know when to call `redis.setresp(3)` to receive RESP3 maps/sets/doubles **inside Lua**, and when the client must use RESP3 to preserve outbound reply types.
8. Design stable response contracts for Lua/Functions invoked from Java Lettuce/Jedis.
9. Recognize atomicity boundaries, runtime errors, Redis Cluster rules, performance overhead, and scenarios requiring benchmarks/integration tests.

## 2. What Is RESP, and Where Does Type Conversion Happen?

**Redis Serialization Protocol (RESP)** is the protocol Redis uses to encode commands and replies over a network connection. RESP2 has integers, bulk strings, simple statuses, errors, arrays, and nulls. RESP3 adds Booleans, Doubles, Maps, Sets, Big Numbers, Verbatim Strings, and other reply types.

In a normal command:

```text
Java client  -- GET key -->  Redis
Java client  <-- RESP reply -- Redis
```

Inside a Lua script:

```mermaid
flowchart LR
    Client["Java / redis-cli<br/>EVAL or FCALL"] --> Redis["Redis runtime"]
    Redis --> Internal["redis.call(command)"]
    Internal --> R1["Redis command reply<br/>RESP2 default; optional RESP3"]
    R1 --> Lua["Converted to Lua value"]
    Lua --> Ret["return value<br/>Lua → Redis reply"]
    Ret --> R2["RESP2 or RESP3<br/>per client connection"]
    R2 --> Client
```

**There are two distinct conversion directions:**

1. **Redis reply → Lua:** a command invoked with `redis.call()` or `redis.pcall()` returns a Lua value. Lua scripts default to **RESP2 rules** for internal replies, which can be switched with `redis.setresp(3)`.
2. **Lua return → client reply:** when the script executes `return`, Redis encodes the value into RESP according to **the protocol version used by the client connection** (RESP2 or RESP3). Calling `redis.setresp(3)` inside a script does not switch the client connection to RESP3.

These two version choices are conceptually independent. A RESP3 client can still call a script whose internal command replies use default RESP2.

### 2.1. Identifying Wire Types

| Reply type | RESP2 | RESP3 | Example meaning |
| --- | --- | --- | --- |
| Integer | Yes | Yes | `INCR` returns an integer |
| Bulk string | Yes | Yes | `GET` returns a string |
| Simple status | Yes | Yes | `SET` returns `OK` status |
| Error | Yes | Yes, plus more error kinds | `WRONGTYPE` |
| Array | Yes | Yes | `LRANGE` |
| Null | Bulk/array null forms | Dedicated null type | Key does not exist |
| Boolean | No dedicated boolean type | Yes | `true`/`false` |
| Double | No dedicated double type | Yes | Typed floating-point number |
| Map | No dedicated map type | Yes | `HGETALL` in RESP3 |
| Set | No dedicated set type | Yes | `SMEMBERS` in RESP3 |
| Big number/verbatim | No dedicated types | Yes | Specialized replies |

Raw wire syntax uses prefix characters like `:` for integer, `$` for bulk string, `*` for array, `%` for map, and `~` for set. In labs, **you never need to assemble RESP bytes manually**: `redis-cli` and client libraries handle encoding/decoding.

## 3. Redis Command → Lua: Default RESP2 Rules

When a script does not call `redis.setresp(3)`, Lua receives Redis command replies under RESP2 rules.

| Command reply in RESP2 | Lua type received | Example |
| --- | --- | --- |
| Integer | `number` | `INCR`, `EXISTS`, `SISMEMBER` |
| Bulk string | `string` | `GET`, `HGET`, `ZSCORE` |
| Array | Sequential `table` | `LRANGE`, `SMEMBERS`, `HGETALL` |
| Status | `table` with `ok` field | `SET` → `{ok='OK'}` |
| Error via `redis.pcall` | `table` with `err` field | `{err='WRONGTYPE ...'}` |
| Null bulk/array | Lua Boolean `false` | `GET` on a missing key |

**Critical note:** RESP2 null entering **Lua** becomes `false`, **not `nil`**. A Lua variable can be `false` because Redis `GET` returned null, whereas `nil` in Lua signifies an unset variable or missing table slot.

### 3.1. GET for a Missing Key

```bash
redis-cli -2 EVAL "local v=redis.call('GET',KEYS[1]); return {type(v), v == false and 1 or 0}" 1 demo:lua:missing:12345
```

Assuming this lab key does not exist, the output contains:

```text
1) "boolean"
2) (integer) 1
```

`type(v)` is `boolean`, `v == false` is true, and the ternary expression picks `1`. Therefore, in default mode, checking:

```lua
local v = redis.call('GET', KEYS[1])

if v == false then
    return {err = 'missing key'}
end

return v
```

is the right interpretation **for `GET` null under RESP2**. If the script calls `redis.setresp(3)`, the rule changes: RESP3 null becomes Lua `nil`.

### 3.2. SET Returns a Status Table, Not a Lua String

```bash
redis-cli -2 EVAL "local r=redis.call('SET',KEYS[1],ARGV[1]); return {type(r),r.ok}" 1 demo:lua:status hello
```

Logical result:

```text
1) "table"
2) "OK"
```

`r` is a table of the form `{ok='OK'}`. If Lua writes `if r == 'OK' then`, that comparison evaluates to **false** even when `SET` succeeded. To inspect status, check `r.ok`; to return status to the client, you can directly `return redis.call('SET',...)` or use `redis.status_reply('OK')` after handling business logic.

### 3.3. HGETALL Under RESP2 Is a Flat Array

Setup:

```bash
redis-cli HSET demo:lua:profile username linh level 7
redis-cli -2 EVAL "local a=redis.call('HGETALL',KEYS[1]); return {type(a),#a}" 1 demo:lua:profile
```

When a Hash has two fields, `HGETALL` in RESP2 becomes a Lua table with **four elements**: field name, value, field name, value. Pair order is not a guaranteed business ordering.

Thus:

```lua
local flat = redis.call('HGETALL', KEYS[1])

for i = 1, #flat, 2 do
    local field = flat[i]
    local value = flat[i + 1]
    -- process field and value
end
```

`flat.username` does not work automatically because the returned table **is not a map** in RESP2.

## 4. Lua → RESP2: Conversion Table on Return

When the client uses RESP2 (e.g., `redis-cli -2`), Redis encodes Lua return values as follows:

| Lua return value | RESP2 reply client receives | Note |
| --- | --- | --- |
| `return 10` | Integer 10 | Not a String |
| `return 3.75` | Integer 3 | **Fractional part is truncated** |
| `return 'hello'` | Bulk string | Client can decode to String |
| `return {1, 'x', 3}` | Array | Order preserved by Lua indices |
| `return true` | Integer 1 | RESP2 has no separate Boolean |
| `return false` | Null | Not Integer 0 |
| `return nil` | Null | Absent value |
| `return {ok='READY'}` | Status reply | Not a regular map |
| `return {err='INVALID_INPUT'}` | Error reply | Client may throw an exception |
| `return {name='Linh', score=10}` | Empty array | Ordinary string-key fields **are not automatically serialized** |

Important rules:

- Lua uses the `number` type for numbers, but **plain Lua numbers convert to integer replies**, stripping the fractional part under default conversion.
- A sequence-style table converts only for **contiguous elements** starting at index 1.
- Named keys like `name`, `score` do not automatically appear in a RESP2 array.
- Special single-field tables `{ok=...}` or `{err=...}` signify status/error replies, unlike ordinary object tables.

### 4.1. Testing Numbers, Strings, Booleans, and Null

```bash
redis-cli -2 EVAL "return 10" 0
redis-cli -2 EVAL "return 3.75" 0
redis-cli -2 EVAL "return '3.75'" 0
redis-cli -2 EVAL "return true" 0
redis-cli -2 EVAL "return false" 0
redis-cli -2 EVAL "return nil" 0
```

Expected typed results:

```text
10        -> (integer) 10
3.75      -> (integer) 3
'3.75'    -> "3.75"
true      -> (integer) 1
false     -> (nil)
nil       -> (nil)
```

Notice that both `false` and `nil` show up as null on a RESP2 client, even though **they are two distinct Lua values**. Redis drivers may convert null to Java `null`, an empty `Optional`, or another representation depending on the API.

### 4.2. Returning Status/Error Intentionally

```bash
redis-cli -2 EVAL "return {ok='READY'}" 0
redis-cli -2 EVAL "return {err='INVALID_INPUT'}" 0
```

Equivalent helpers can be used:

```lua
return redis.status_reply('READY')
-- or, in an error branch:
-- return redis.error_reply('INVALID_INPUT')
```

Both `{ok=...}`/`{err=...}` and these helpers serve **the status/error contract**; never use them to represent a JSON object having an `ok`/`err` field. Error replies are typically handled by Java drivers via **the exception/error path**, unlike a normal String.

## 5. Lua Arrays: 1-Based Indices, nil Holes, and Named Keys

A Lua table can hold both array elements (`t[1]`, `t[2]`) and named keys (`t.name`). However, when converting an array-like table to RESP2, Redis essentially walks **the index sequence from 1 up to the first `nil`**.

### 5.1. A nil Element Truncates the Array

```bash
redis-cli -2 EVAL "return {10,'A',nil,'C'}" 0
```

Result contains only:

```text
1) (integer) 10
2) "A"
```

Because slot 3 is `nil`, Redis stops converting the sequence. `'C'` at the subsequent position **does not cross** into the RESP array, even though the Lua table may hold it. Never use `nil` as a "placeholder" inside a returned array.

If the client needs a middle placeholder:

```bash
redis-cli -2 EVAL "return {10,'A',false,'C'}" 0
```

All four positions are returned under RESP2 semantics, with the third element as **null**. This shows how a `false` slot **differs from `nil` in table storage**, even though both may map to null over RESP2.

### 5.2. Lua Maps Are Not Automatically Serialized

```bash
redis-cli -2 EVAL "return {name='linh',active=true,score=7}" 0
```

The result is an **empty array** under standard RESP2 return rules, because the table lacks contiguous integer indices `1,2,...`. Redis does not treat arbitrary string-keyed Lua tables as JSON objects.

**Three deliberate ways to represent an object:**

1. **Positional array with fixed schema**: `{'linh', true, 7}` — compact, though Java must know the slot order.
2. **JSON string**: `cjson.encode({name='linh',active=true,score=7})` — client receives a String and parses JSON.
3. **RESP3 map**: `{map={name='linh',active=true,score=7}}` — requires checking how RESP2/RESP3 clients receive the reply and nested value types.

### 5.3. Array Ordering Is an API Contract

```lua
return {
    'FOUND',
    'order-1001',
    3
}
```

The client must know:

- element 1 is status,
- element 2 is order ID,
- element 3 is count.

If a field is later inserted at position 2, older Java callers may silently misread values without throwing an error. For long-lived contracts, version the schema or return a JSON string/RESP3 map with named fields, then test the driver under the chosen protocol version.

## 6. Two Conditional Traps: Lua Treats `0` as True and RESP2 Null Becomes False

Lua differs from many languages in a crucial rule: **only `false` and `nil` are falsy**. All of the following are **truthy**:

- Number `0`.
- Empty string `''`.
- Empty table `{}`.

### 6.1. Wrong: Using EXISTS Directly as a Condition

```lua
if redis.call('EXISTS', KEYS[1]) then
    return 'EXISTS'
end
return 'MISSING'
```

`EXISTS` returns **0 or 1** as a Lua number under RESP2. Both `0` and `1` are truthy, so this code **always returns `EXISTS`** whenever the command succeeds.

Correct way:

```lua
if redis.call('EXISTS', KEYS[1]) == 1 then
    return 'EXISTS'
end
return 'MISSING'
```

### 6.2. Similar Mistake with SISMEMBER

```lua
local isMember = redis.call('SISMEMBER', KEYS[1], ARGV[1])

-- Wrong: 0 is still truthy in Lua!
if isMember then
    return 'YES'
end
```

Correct way:

```lua
if isMember == 1 then
    return 'YES'
end

return 'NO'
```

### 6.3. Reading GET When a Key May Be Present or Absent

```lua
local value = redis.call('GET', KEYS[1])

if not value then
    return 'MISSING'
end

return value
```

With default RESP2, `GET` on a missing key yields Lua `false`, so `if not value` works correctly. If the script uses RESP3 internally, null becomes `nil`, and `if not value` **still works**.

However, if you need to distinguish `nil` from `false` accurately in a multi-source API, check types/values and the RESP version explicitly rather than treating them as equivalent in every case.

## 7. Floating-Point Numbers: `3.75` Becomes `3`, While `ZSCORE` Is Typically a String

Suppose Redis stores a decimal score as a String:

```bash
redis-cli SET demo:lua:amount 3.75
redis-cli -2 EVAL "local v=redis.call('GET',KEYS[1]); return tonumber(v)" 1 demo:lua:amount
redis-cli -2 EVAL "return redis.call('GET',KEYS[1])" 1 demo:lua:amount
```

Results:

- `tonumber('3.75')` is the Lua number 3.75, which on default return over RESP2 becomes **integer 3**.
- `return redis.call('GET',...)` preserves the value as **bulk string `'3.75'`**.

Similarly, many Redis commands with decimal data like `ZSCORE` return text representing the number rather than a typed double in RESP2.

### 7.1. Preserving Decimals as Strings

```lua
local n = 3.75
return tostring(n)
```

The reply is a bulk string. The Java client parses it into `BigDecimal`/`Double` as needed semantically. `tostring` is illustrative; for money or exact decimal values, use decimal/string representations and explicit rounding rules rather than relying on binary floating point.

### 7.2. Returning a Typed Double via RESP3

When the client uses RESP3:

```bash
redis-cli -3 EVAL "return {double=3.75}" 0
```

The special Lua table `{double=...}` represents a RESP3 Double. The exact Java type seen by the client depends on the driver, but differs on the wire from a bulk string.

**If the client uses RESP2**, Redis must convert a typed RESP3 Double into a RESP2-supported representation. Do not rely on that display behavior to assume all clients receive the same floating-point object.

### 7.3. Rule for Large Integers

RESP2 integers have protocol integer-range limits, while Lua typically uses binary floating-point `number` values. Integer identifiers exceeding exact floating-point representation risk being rounded **inside Lua**.

To preserve large IDs, versions, or exact numeric codes:

- Pass/keep them as **strings** whenever possible.
- Do not coerce an ID with `tonumber` just because it consists of digits.
- If you truly need RESP3 Big Numbers, check your Redis version and wrapper support instead of relying on Lua floats.

## 8. `redis.call()`, `redis.pcall()`, and Error Replies

Both functions invoke Redis commands inside a script/Function:

- `redis.call(...)`: when the command errors, the error propagates to the script/client and can halt execution per Redis rules.
- `redis.pcall(...)`: when the command errors, the error is returned **to Lua** as a table with an `err` field so the script can handle it.

### 8.1. Testing with a Wrong-Type Key

```bash
redis-cli SET demo:lua:not-list text
redis-cli -2 EVAL "return redis.call('LPUSH',KEYS[1],'x')" 1 demo:lua:not-list
```

`LPUSH` fails with `WRONGTYPE` because the key is a String. With `redis.call`, the script cannot continue processing the error as a normal value without error-catching mechanisms.

Meanwhile:

```bash
redis-cli -2 EVAL "local r=redis.pcall('LPUSH',KEYS[1],'x'); if r.err then return {'FAILED',r.err} end; return {'OK',r}" 1 demo:lua:not-list
```

Returns an array with status and error text. This is **a normal data reply** if you choose to return a String array, unlike `return r` directly which emits a Redis **error reply**.

### 8.2. Returning an Error Reply When the Client Should Take the Error Path

```lua
local result = redis.pcall('LPUSH', KEYS[1], ARGV[1])

if result.err then
    return redis.error_reply('APP_WRITE_FAILED: ' .. result.err)
end

return redis.status_reply('OK')
```

In a Java application, an error reply is typically converted by the driver into an exception. Do not use `return {err='...'}` for an error branch and then try to parse it in Java as a JSON object or success array.

### 8.3. No Automatic Rollback on Runtime Errors

Lua scripts/Functions execute atomically with respect to commands from other clients while running, **yet Redis does not roll back earlier mutations if the script errors later**.

```lua
redis.call('INCR', KEYS[1])
redis.call('LPUSH', KEYS[2], 'event')  -- may fail with WRONGTYPE
return 'DONE'
```

If `INCR` succeeds and `LPUSH` errors, `INCR`'s mutation has already occurred. Therefore:

1. Validate inputs and data types **before writing** whenever possible.
2. Use `redis.pcall` deliberately for error handling, without mistaking it for rollback.
3. Design business effects to be retryable/idempotent.
4. In Cluster, declare keys via `KEYS` and respect slot constraints.

## 9. RESP3 in the Redis → Lua Direction: `redis.setresp(3)`

Lua scripts receive Redis command replies in RESP2 by default, even when the client connects over RESP3. To make `redis.call()`/`redis.pcall()` **inside the script** receive RESP3 mappings, call:

```lua
redis.setresp(3)
```

Afterward, commands returning RESP3 Maps, Sets, Doubles, Booleans, or Nulls produce the corresponding Lua mappings.

| RESP3 command reply | Lua receives |
| --- | --- |
| Integer | `number` |
| String | `string` |
| Array | Array-style table |
| Map | `{map = {...}}` |
| Set | `{set = {...}}`, where each Set member is represented as a **table key** with value `true` |
| Null | `nil` |
| Boolean true/false | Lua `true`/`false` |
| Double | `{double = number}` |
| Big Number | `{big_number = string}` |
| Verbatim String | `{verbatim_string = {string=..., format=...}}` |

The Big Number and Verbatim String Lua mappings require Redis 7+; check version compatibility before using them. Other RESP3 features such as attributes or streamed aggregates **are not necessarily supported by the Redis Lua API**.

### 9.1. HGETALL: RESP2 Array vs. RESP3 Map

```bash
redis-cli -3 EVAL "redis.setresp(3); local r=redis.call('HGETALL',KEYS[1]); return {type(r),type(r.map),r.map.username}" 1 demo:lua:profile
```

With the Hash created in Section 3, the returned values are:

```text
"table"
"table"
"linh"
```

Reason: in RESP3, `HGETALL` returns a Map; Lua receives a special wrapper table with a `map` field mapping field names → values. Now `r.map.username` works, whereas `r.username` is still invalid on this wrapper.

### 9.2. SMEMBERS: RESP2 Array vs. RESP3 Set

Setup:

```bash
redis-cli SADD demo:lua:roles editor reviewer
redis-cli -3 EVAL "redis.setresp(3); local r=redis.call('SMEMBERS',KEYS[1]); return {type(r),type(r.set),r.set.editor == true}" 1 demo:lua:roles
```

Returned content:

```text
"table"
"table"
true   (RESP3 Boolean in a RESP3 client)
```

With `redis.setresp(3)`, Set members become **keys in table `r.set`** mapped to Boolean `true`. Do not use `#r.set` to count that Set: Lua's length operator `#` works on sequences, not keyed map fields.

Use:

```lua
local reply = redis.call('SMEMBERS', KEYS[1])
local memberCount = 0

for _ in pairs(reply.set) do
    memberCount = memberCount + 1
end

return memberCount
```

Or better yet, if you only need the cardinality of a Set, call `SCARD`; if you only need membership check, call `SISMEMBER`.

### 9.3. RESP3 Null Enters Lua as `nil`

```bash
redis-cli -3 EVAL "redis.setresp(3); local v=redis.call('GET',KEYS[1]); return type(v)" 1 demo:lua:missing:12345
```

When the key does not exist, the result is the String `"nil"` because `type(v)` returns the Lua type name. Compared to Section 3.1: **default RESP2 → Lua false**, whereas **`redis.setresp(3)` → Lua nil**.

This difference breaks code written as `if value == false`. To support both, `if not value` works if you know a valid reply from the command cannot be a meaningful business boolean `false`.

## 10. Lua → RESP3: Boolean, Map, Set, Double, and Null

The **Lua return → client** direction depends on **the caller's connection protocol**. To test RESP3 from the CLI, use `redis-cli -3` (where supported by the CLI); simply calling `redis.setresp(3)` in a script does not switch the caller's protocol.

| Lua return | RESP3 client receives | Notes |
| --- | --- | --- |
| `true` / `false` | Boolean true / false | Differs from RESP2: 1 / null |
| `nil` | Null | Absent value |
| `{double = 3.75}` | Double 3.75 | Not an object table |
| `{map = {name='linh', level='7'}}` | Map | Values must be serializable and type-appropriate |
| `{set = {editor=true, reviewer=true}}` | Set | Uses table keys as Set members |
| `{1, 2, 3}` | Array | Order preserved by index |
| `{ok='DONE'}` | Status | Does not become a map just because it has field `ok` |
| `{err='INVALID'}` | Error | Client handles via error path |

### 10.1. Comparing Booleans in RESP2 and RESP3

```bash
redis-cli -2 EVAL "return {true,false}" 0
redis-cli -3 EVAL "return {true,false}" 0
```

Replies by value:

```text
RESP2: [integer 1, null]
RESP3: [Boolean true, Boolean false]
```

This is why you should not design a Java decoder assuming **every element in an array is a String**. RESP3 Booleans can decode to Java booleans; RESP2 `false` often becomes `null` at that slot.

### 10.2. Maps with Named Fields Under RESP3

```bash
redis-cli -3 EVAL "return {map={name='linh',count=2,active=true}}" 0
```

The reply is a RESP3 Map. Redis does not guarantee the client prints Map fields in the order written in Lua, because string-keyed Lua tables have no sequential ordering like arrays.

If the caller is using RESP2:

```bash
redis-cli -2 EVAL "return {map={name='linh',count=2,active=true}}" 0
```

Redis may flatten the Map reply into **an alternating key/value array** to fit RESP2. A driver expecting a real `Map<String,Object>` might receive a paired collection, so test against the chosen protocol.

### 10.3. Returning a RESP3 Set

```bash
redis-cli -3 EVAL "return {set={apple=true,orange=true}}" 0
```

A RESP3 client receives a two-element Set; ordering is not guaranteed. Lua values of keys inside `set` may be ignored during Set encoding; **the keys themselves** represent members.

If Java expects a **deterministically ordered list**, do not return a Set and assume order. Return a sorted array or JSON with an explicit order.

### 10.4. `redis.setresp(3)` Does Not Switch the Client Version

Compare these two test commands:

```bash
redis-cli -2 EVAL "redis.setresp(3); return true" 0
redis-cli -3 EVAL "return true" 0
```

- Command 1: **the script receives command replies in RESP3**, yet returning Boolean `true` goes to a **RESP2 client** ⇒ integer 1.
- Command 2: the script does not call `redis.setresp(3)`, yet **the client uses RESP3** ⇒ Boolean `true`.

Thus the concise rule is: **`redis.setresp` controls what Lua receives; `HELLO`/client protocol controls what the caller receives**.

## 11. Typed RESP vs. JSON Strings

Redis scripting includes a built-in JSON library via `cjson`. When you need to return a self-describing object and the client supports JSON parsing, you can encode to a String:

```bash
redis-cli -2 EVAL "return cjson.encode({name='linh',count=2,active=true})" 0
```

The result is a **bulk string containing JSON text**, such as:

```json
{"active":true,"count":2,"name":"linh"}
```

Field order may vary; JSON objects **do not guarantee field ordering**. The client receives a **String** and parses JSON itself; Redis does not emit a RESP3 Map simply because a String looks like JSON.

### 11.1. Do Not Confuse `cjson.null` with Lua nil/false

In Lua `cjson`, JSON `null` can be represented by a **dedicated sentinel value** `cjson.null` when decoding. It does not behave identically to Lua `nil` or `false` in all comparisons. To preserve a JSON null field:

```lua
local document = {
    id = 'order-1001',
    location = cjson.null,
    active = false
}

return cjson.encode(document)
```

The output is JSON text containing `location: null` and `active: false`, instead of dropping the field as Lua `nil` would.

### 11.2. Avoid Using `cjson.encode` to Mask API Design Issues

Converting every reply to a JSON String carries costs:

- Extra serialization in Redis and parsing in Java.
- Byte overhead (field names, braces, and escape characters).
- Loss of protocol-level typed RESP3 Map/Set/Double semantics.
- Having to version the JSON schema and null/number rules.

On the other hand, JSON Strings integrate easily with String-oriented clients. Pick **one stable contract** and measure real payload costs rather than switching formats back and forth to dodge type handling.

## 12. Redis Functions Follow the Same Lua/RESP Rules

Since Redis 7.0, **Redis Functions** let you register Lua functions inside server-managed libraries. Instead of sending code every time via `EVAL`, clients invoke functions by name using `FCALL` or `FCALL_RO` where appropriate.

**Important:** Sharing the Lua/Redis API runtime means sharing the same RESP2/RESP3 conversion rules. `FCALL` does not turn Lua tables into JSON automatically, nor preserve float precision if you return a plain Lua number.

### 12.1. Simple Function Library Example

Library code (illustrating a `.lua` file's contents without writing a separate file):

```lua
#!lua name=lesson_reply_types

redis.register_function('read_profile', function(keys, args)
    -- Redis 6+/Functions Redis 7+: receive HGETALL as a RESP3 map.
    redis.setresp(3)

    local reply = redis.call('HGETALL', keys[1])
    return reply
end)

redis.register_function('check_key', function(keys, args)
    if redis.call('EXISTS', keys[1]) == 1 then
        return true
    end
    return false
end)
```

Once loaded into Redis 7+ via `FUNCTION LOAD`, you can call:

```bash
redis-cli -3 FCALL read_profile 1 demo:lua:profile
redis-cli -3 FCALL check_key 1 demo:lua:profile
```

`read_profile` returns a Map on a RESP3 client when the Hash has fields; `check_key` returns a Boolean. **On a RESP2 client**, advanced types are downgraded according to protocol rules, potentially differing from what the app expects.

### 12.2. Loading Functions in a Lab

Given a library file `lesson_reply_types.lua` containing the code above, in a Bash shell you can load it from stdin:

```bash
redis-cli -x FUNCTION LOAD < lesson_reply_types.lua
```

This is deployment guidance **if the learner creates a lab file in their own environment**; no files outside the current lesson need modification. In shared environments, loading function libraries affects namespaces and permissions; verify library names, ACLs, and update plans using `FUNCTION LOAD REPLACE` if authorized.

### 12.3. `redis.setresp(3)` Applies to Both EVAL and Functions

Switching internal command reply parsing works inside both scripts and Functions. However, **the caller still controls RESP2/RESP3 on its connection**, so the same Function called by a legacy RESP2 Java app and a newer RESP3 Java app can produce different client-side types.

Maintain **contract tests** for both protocol versions when migrating drivers.

## 13. Passing `KEYS`, `ARGV`, and Returning a Stable Array

A Lua script normally receives:

```text
EVAL script numkeys key1 key2 ... arg1 arg2 ...
```

- `KEYS[1]`, `KEYS[2]` are caller-declared key names.
- `ARGV[1]`, `ARGV[2]` are non-key arguments.
- Values passed over the Redis protocol normally arrive in Lua as **strings**, even when callers view them as numbers.

### 13.1. Controlled Numeric Conversion of Inputs

```lua
local amount = tonumber(ARGV[1])

if not amount or amount < 1 or amount ~= math.floor(amount) then
    return redis.error_reply('INVALID_AMOUNT')
end

local nextValue = redis.call('INCRBY', KEYS[1], amount)

-- Return an array contract with a clear positional schema.
return {'OK', tostring(nextValue)}
```

Because `tonumber` can return `nil`, validate **before calling `INCRBY`**. Here `tostring(nextValue)` ensures the second element is always a String, matching a Java consumer expecting two Strings.

This is a response-schema choice, **not mandatory**: if the client has a reliable typed decoder, you can return `{'OK', nextValue}` and treat element 2 as an Integer.

### 13.2. Do Not Hide Keys Inside ARGV

In Redis Cluster, scripts/Functions must be called with properly declared keys residing in permitted slots. Never synthesize dynamic key names from `ARGV` to bypass routing rules. When a script accesses multiple keys needing the same hash slot, design explicit tags:

```text
cache:{user42}:value
cache:{user42}:lock
cache:{user42}:metadata
```

This constraint is independent of whether Lua returns a String, Array, or Map: **response type does not alter key distribution rules**.

## 14. Java Lettuce: Picking the Right `ScriptOutputType` Contract

When Java invokes Lua via Lettuce, the library must know the expected reply shape to decode it. Lettuce versions provide `ScriptOutputType` choices such as `INTEGER`, `VALUE`, `MULTI`, `STATUS`, and `BOOLEAN` depending on the API.

It is vital to **match the output type to what the script actually returns**. If Lua returns an array while the Java decoder expects an Integer, the result may be mistyped or throw an exception.

### 14.1. Example Returning Two Strings to Avoid RESP2/RESP3 Ambiguity

Java 17/Lettuce synchronous API example:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.List;

public final class LuaReplyTypesExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "demo:lua:java:counter";
            redis.set(key, "5");

            String lua = """
                    local raw = redis.call('GET', KEYS[1])
                    if not raw then
                        return {'MISSING', '0'}
                    end
                    return {'FOUND', raw}
                    """;

            // Lua returns an array of two bulk strings, matching MULTI.
            List<Object> reply = redis.eval(
                    lua, ScriptOutputType.MULTI, new String[]{key}
            );

            if (reply == null || reply.size() != 2) {
                throw new IllegalStateException("Unexpected Lua reply");
            }

            String status = String.valueOf(reply.get(0));
            String value = String.valueOf(reply.get(1));

            System.out.println(status + ": " + value);
        } finally {
            client.shutdown();
        }
    }
}
```

**Core idea:** Lua returns a positional array `['FOUND','5']`; Java checks size, order, and element types. This is a **String-codec** example; in apps with binary codecs, replies may decode to `byte[]` or other types depending on the client API.

### 14.2. Result Contracts Must Specify Types and Null Cases

| Lua/script return | Reply shape | What Java must prepare for |
| --- | --- | --- |
| `return 42` | Integer | `Long`/`Integer` per decoder API |
| `return '42'` | Bulk string | `String` |
| `return {42,'ok'}` | Array | `List`/collection with mixed element types |
| `return false` in RESP2 | Null | Null check |
| `return true` in RESP3 | Boolean | Boolean decoder |
| `return {ok='DONE'}` | Status | Status String or client wrapper |
| `return {err='INVALID'}` | Error | Exception/error handling |
| `return {map={...}}` in RESP3 | Map | Map decoder, field/value types |
| `return cjson.encode({...})` | JSON bulk string | Parse via Jackson/Gson |
| `return {double=3.75}` in RESP3 | Double | Decoder supporting Double type |

Do not infer Java types from `redis-cli` text output and hardcode Java casts. RESP2/RESP3, codecs, and client versions all affect Java object representation.

### 14.3. Consistency Testing with Java Servers/APIs

When changing protocol versions or Redis clients:

1. Test `EVAL` returning scalar String/Integer.
2. Test mixed-type arrays (Integer, String, null).
3. Test status and error replies through the driver.
4. Test map/set/double if using RESP3.
5. Test null vs. false when keys are missing.
6. Test Lua error after a Redis write: do not assume rollback.
7. Test timeouts, retries, and lost replies.
8. Test Vietnamese Unicode and binary payloads.
9. Test `FCALL` as well if the app uses Functions.
10. Test execution on Redis Cluster when declaring multiple keys.

## 15. Data-Type Bugs in Lua and How to Avoid Them

| Symptom | Cause | Fix |
| --- | --- | --- |
| `GET` missing key yet `value == nil` is false | RESP2 null → Lua Boolean `false` | Use `if not value` or handle RESP rules explicitly |
| `EXISTS` returns 0 yet `if ... then` enters true branch | `0` is truthy in Lua | Compare `== 1` or `== 0` |
| `return 3.75` yet client gets 3 | Lua number → integer reply | Return String or RESP3 `{double=...}` |
| `return {x=1,y=2}` becomes empty array | Associative table is not auto-mapped in RESP2 | Use JSON string or RESP3 map wrapper |
| Array `{1,nil,3}` returns only 1 | Lua sequence stops at first `nil` | Use placeholder `false` or different schema |
| `SMEMBERS` returns table yet `#result.set` is 0 | RESP3 Set uses table keys | Check membership, `pairs`, or `SCARD` |
| `HGETALL` lacks `result.username` | RESP2 is a flat array; RESP3 is `result.map.username` | Use the right protocol and access shape |
| `SET` returns `{ok='OK'}` so String equality fails | Status reply → Lua table with `ok` field | Read `result.ok` |
| `redis.pcall` returns error yet script proceeds as success | Missing `result.err` check | Inspect error table, return error/branch clearly |
| Java receives nil as null and dereferences | RESP null mapped to Java null | Null-check and version contract |
| Java expects RESP3 map while caller is on RESP2 | Caller protocol is still RESP2 | Enable RESP3 properly and test, or use JSON |
| `redis.setresp(3)` fails to give client a Map | It only changes **command replies inside script** | Configure caller protocol via driver/`HELLO` |
| RESP2 array holds mixed element types | Script returns mixed-type sequence | Define schema and matching Java decoder |
| JSON encoding empty table gives unexpected type | Empty Lua table is ambiguous between array/object | Avoid relying on inference; test `cjson` and schema |
| Large IDs lose precision | Coercing huge integers into Lua number | Keep as String, bound ranges |
| Script errors after `INCR` leaving counter incremented | Scripts do not rollback prior side effects | Validate before writing and use idempotency |
| Same Function returns different types to two clients | One caller RESP2, another RESP3 | Contract tests and versioning |
| Lua returns huge payload slowing server | Building large array/JSON consumes RAM and network | Limit response/pagination, measure latency |

## 16. Operations: Reply Size and Conversion Overhead

Even though Lua lets you return arrays, maps, or JSON strings, Redis must:

1. Execute commands inside the script.
2. Convert command results into Lua per the internal protocol.
3. Construct any tables/Strings the script builds.
4. Convert the `return` value into RESP for the caller.
5. Transmit the payload over the network; the Java client decodes objects.
6. Free or reuse intermediate runtime memory.

A script returning **hundreds of thousands of members** can spike CPU, latency, output buffers, and Java heap. Do not try to fix this by turning a huge array into one giant JSON string: total bytes and serialize/parse cost remain high.

### 16.1. Observing in Redis

```bash
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli INFO memory
redis-cli INFO clients
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

Depending on configuration, `SLOWLOG` helps identify slow script commands; network/parse latency in Java must be measured client-side. Redis scripts run atomically and can block other client commands while running; avoid complex loops and unbounded bulk returns.

### 16.2. Bound Returned Data to the Actual Goal

Instead of:

```lua
return redis.call('SMEMBERS', KEYS[1])
```

on a Set with millions of members, if the API only needs the count, use:

```lua
return redis.call('SCARD', KEYS[1])
```

If the API only checks membership, use `SISMEMBER` and convert to a stable Boolean/Integer contract. If pagination/iteration is needed, use cursor-based commands like `SSCAN` rather than returning a massive dump in one shot.

### 16.3. Guarding Against Parse and Runtime Errors

- Validate `ARGV` numbers and sizes; never pass `nil` from `tonumber` unchecked.
- Bound the number of elements in returned tables.
- Distinguish error replies from data values representing business rejections.
- Do not put sensitive info into error Strings or full payload logs.
- Design idempotency before auto-retrying scripts after timeouts.
- Never assume Lua returning an error means Redis rolled back side effects.
- In Cluster, declare keys properly in `KEYS` and respect hash slots.

## 17. Synthesis Lab: A Table of Predictable Outcomes

The following commands are independent; run them on a lab Redis instance. This table verifies semantics without guessing based on one driver's display formatting.

### Lab A — RESP2 and Lua Scalar Types

```bash
redis-cli -2 EVAL "return 5" 0
redis-cli -2 EVAL "return 5.9" 0
redis-cli -2 EVAL "return '5.9'" 0
redis-cli -2 EVAL "return true" 0
redis-cli -2 EVAL "return false" 0
```

| Lua value | Expected RESP2 reply |
| --- | --- |
| `5` | Integer 5 |
| `5.9` | Integer 5 |
| `'5.9'` | Bulk string "5.9" |
| `true` | Integer 1 |
| `false` | Null |

### Lab B — Contiguous Indices and Named Keys

```bash
redis-cli -2 EVAL "return {'a','b',nil,'d'}" 0
redis-cli -2 EVAL "return {name='linh'}" 0
redis-cli -2 EVAL "return {'a','b','c'}" 0
```

**Expected:** first array contains only `a, b`; second table becomes an empty array; third array contains `a, b, c`.

### Lab C — Null Entering Lua

```bash
redis-cli -2 EVAL "local v=redis.call('GET',KEYS[1]); return type(v)" 1 demo:lua:missing:12345
redis-cli -3 EVAL "redis.setresp(3); local v=redis.call('GET',KEYS[1]); return type(v)" 1 demo:lua:missing:12345
```

**Expected:** first command returns String `"boolean"`, second command returns String `"nil"`, assuming the key does not exist.

### Lab D — RESP3 Boolean, Double, and Map

```bash
redis-cli -3 EVAL "return true" 0
redis-cli -3 EVAL "return {double=3.75}" 0
redis-cli -3 EVAL "return {map={id='order-1001',status='READY'}}" 0
```

**Expected:** typed Boolean, typed Double, and typed Map respectively. Switching to `redis-cli -2` forces Redis to convert Map/Double/Boolean into RESP2-compatible types.

### Lab E — Internal RESP3 for HGETALL

```bash
redis-cli HSET demo:lua:profile username linh level 7

redis-cli -2 EVAL "local r=redis.call('HGETALL',KEYS[1]); return #r" 1 demo:lua:profile

redis-cli -3 EVAL "redis.setresp(3); local r=redis.call('HGETALL',KEYS[1]); return r.map.username" 1 demo:lua:profile
```

**Expected:** first command returns integer 4 (2 field/value pairs); second returns bulk string `"linh"`. With `redis.setresp(3)`, Lua accesses `r.map.username`, not `r.username`.

### Lab F — Status and Error

```bash
redis-cli -2 EVAL "return {ok='READY'}" 0
redis-cli -2 EVAL "return {err='INVALID_INPUT'}" 0
```

The first emits a status reply; the second emits an error reply, not a JSON object. In Java, do not parse errors as successful outcomes.

## 18. Applied Questions with Answers

**Q1.** Under default RESP2, does `redis.call('GET', keyMissing)` return Lua `nil` or `false`?

**Answer:** `false`. RESP2 null bulk/array replies convert to Lua Boolean `false`. After `redis.setresp(3)`, RESP3 null converts to Lua `nil`.

**Q2.** Is `if redis.call('EXISTS', KEYS[1]) then` correct?

**Answer:** No. `EXISTS` returns `0` or `1`, and **`0` is truthy** in Lua. Use `== 1`.

**Q3.** Why does `return 3.14` yield integer 3 on a RESP2 client?

**Answer:** Redis converts plain Lua numbers to integer replies, truncating the fractional part. Return String `'3.14'` or RESP3 typed Double `{double=3.14}` when the contract requires decimals.

**Q4.** Does `return {a=1,b=2}` automatically produce a Map in RESP2?

**Answer:** No. String-keyed Lua tables do not become Maps; in RESP2 they usually become an empty array. Use a JSON string or the RESP3 `{map={...}}` wrapper.

**Q5.** Why does `return {'a',nil,'c'}` fail to return all three elements?

**Answer:** `nil` creates a hole in the sequence; Redis stops array conversion at the first `nil`. Use a non-nil placeholder or a different schema.

**Q6.** With `redis.setresp(3)`, what Lua type does `HGETALL` return?

**Answer:** Wrapper table `{map={field=value,...}}`. To read `username`, use `reply.map.username`.

**Q7.** The client still uses RESP2 while the script calls `redis.setresp(3)`. Will the client automatically receive a real Map?

**Answer:** No. `redis.setresp(3)` governs **what Redis commands return into Lua**, while the client's RESP2/RESP3 connection governs **what the script returns outward**. Maps must be converted to a suitable RESP2 representation.

**Q8.** Does `redis.call('SET',key,value)` inside Lua return the String `'OK'`?

**Answer:** Not under default RESP2 mapping; status replies become a table with an `ok` field, e.g., `{ok='OK'}`.

**Q9.** If `redis.pcall` hits `WRONGTYPE`, does it roll back an earlier `INCR`?

**Answer:** No. `pcall` lets Lua handle the error reply; Redis never auto-rolls back writes executed before a runtime error.

**Q10.** A Lua script returns `cjson.encode({count=2})`. Does Java receive a Map or a String?

**Answer:** A String containing JSON text. Java must parse JSON to get an object; do not treat it as a RESP3 Map.

**Q11.** Why should you avoid building key names from `ARGV` inside Redis Cluster?

**Answer:** Keys used by a script must be properly declared so Redis can route and verify slots; multi-key calls must satisfy same-hash-slot constraints. `ARGV` is for non-key arguments.

**Q12.** A script returns 100,000 members; should we wrap them in `cjson.encode` to make it "lighter"?

**Answer:** You cannot conclude it is lighter. JSON stringification adds serialize/parse work while still transmitting a huge payload. Limit results or pick a command/structure matching the actual need.

## 19. Checklist and Key Takeaways

Before using Lua/`EVAL`/`FCALL` in a Java application:

1. **Is the caller RESP2 or RESP3?** Verify via client configuration or CLI `-2`/`-3` during testing.
2. **Does the script call `redis.setresp(3)`?** That changes the Lua types returned by `redis.call`.
3. **How is null interpreted?** RESP2 null → `false`; RESP3 null → `nil`.
4. **Are numeric types handled properly?** Plain Lua numbers truncate to integers; floats need Strings or RESP3 Double wrappers.
5. **Are there `nil` holes in arrays?** If so, RESP array encoding will truncate them.
6. **Do named-key tables have an explicit schema?** Use positional arrays, JSON text, or RESP3 Map wrappers.
7. **Are statuses and errors handled distinctly?** `{ok=...}`/`{err=...}` are not ordinary objects.
8. **Did you account for Lua 0/1 truthiness?** `0` is not `false`.
9. **Does the Java decoder match the reply type?** Align `ScriptOutputType`/codec/RESP version in contracts and tests.
10. **Do Functions and `EVAL` share the contract?** Both use Lua/RESP rules, though client versions may differ.
11. **Are retries safe?** Scripts with runtime errors do not roll back, and timeouts leave execution status unknown.
12. **Are `KEYS` declared properly?** Required for Redis Cluster rules.
13. **Is reply size bounded?** Avoid huge tables/JSON payloads; measure p95/p99 and memory.
14. **Are edge cases tested?** Missing keys, `false`/`nil`, `0`/`1`, floats, maps/sets, errors, Unicode, and mixed arrays.

### End-of-Lesson Summary

- **Default RESP2 when Redis commands return to Lua**: integer → number; string → string; array → table; status/error → `{ok}`/`{err}`; null → `false`.
- **Lua returns over RESP2**: number → integer (fractional part lost); `true` → 1; `false`/`nil` → null; sequence table → array; string-keyed table is not serialized by default.
- **RESP3 adds** Boolean, Double, Map, Set, Null, Big Number, and more. The Redis Lua API uses dedicated wrappers like `{map=...}`, `{set=...}`, `{double=...}`.
- **`redis.setresp(3)` switches Redis command → Lua; the client's protocol switches Lua → caller**.
- **`redis.pcall` enables intentional error handling**, without guaranteeing rollback.
- **Lettuce/Jedis require matching decoders**, formally tested against RESP2/RESP3 and the target Redis version.

Understanding both conversion directions lets you build Lua scripts and Redis Functions with predictable outputs, fewer Java casting bugs, preserved null/boolean/numeric semantics, and stable contracts across Redis or client upgrades.

### Official References

- [Redis Lua API: Data type conversion](https://redis.io/docs/latest/develop/programmability/lua-api/)
- [Redis Serialization Protocol specification](https://redis.io/docs/latest/develop/reference/protocol-spec/)
- [Redis Functions overview](https://redis.io/docs/latest/develop/programmability/functions-intro/)
