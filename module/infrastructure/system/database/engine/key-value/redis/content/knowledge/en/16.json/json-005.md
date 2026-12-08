# Updating Strings, Numbers, Arrays, and Objects in RedisJSON

## 1. When Do You Need to Update Part of a JSON Document?

In an e-commerce system, a product's data might be represented as follows:

```json
{
  "id": "sku-42",
  "name": "Bình giữ nhiệt",
  "price": 249000,
  "stock": 12,
  "tags": ["gia-dung", "du-lich"],
  "details": {
    "color": "xanh",
    "warrantyMonths": 12
  }
}
```

One request only wants to decrement `stock` by one, append a `tag`, or change `details.color`. If the entire document is downloaded into Java, one field is modified, and the whole document is written back, the application can suffer **lost updates** when multiple instances modify different attributes concurrently. RedisJSON provides a family of commands to update directly on the server by **JSON path**, from scalar values to arrays and objects.

This lesson belongs to the **JSON** chapter in the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, where learners understand Redis as a key–value system using String/Hash/Set/Sorted Set/Streams, TTL, persistence, replication, clustering, Java clients, and performance analysis. RedisJSON extends Redis with the ability to store structured JSON documents rather than treating all JSON solely as text strings.

**Distinguish clearly:**

- Redis String `SET key '{"price":1}'` stores JSON text but **does not** create a RedisJSON document; `JSON.NUMINCRBY` cannot operate on it as a JSON number.
- `JSON.SET key $ '{"price":1}'` creates a RedisJSON document whose root is an object; `$.price` can be updated directly.
- `JSON.SET`, `JSON.STRAPPEND`, `JSON.NUMINCRBY`, `JSON.ARRAPPEND`, and `JSON.MERGE` are **commands with distinct semantics**; do not substitute them interchangeably.

### Objectives

After this lesson, you will be able to:

1. Distinguish JSON **string, number, array, object** types from external Redis data types.
2. Use `JSON.SET` to update/replace a value at a path, with `NX`/`XX` where appropriate.
3. Modify strings with `JSON.STRAPPEND`, numbers with `JSON.NUMINCRBY` and `JSON.NUMMULTBY`.
4. Update arrays with `JSON.ARRAPPEND`, `JSON.ARRINSERT`, `JSON.ARRPOP`, and `JSON.ARRTRIM`.
5. Modify objects with `JSON.SET`, `JSON.MERGE`, `JSON.DEL`, and understand why merge differs from replace.
6. Read and interpret results from **JSONPath (`$`)** and **legacy paths (`.`)**, especially when a path matches multiple locations.
7. Design atomic updates, prevent duplicate/lost data from retries or concurrency, and integrate safely from Java.

## 2. Environment Prerequisite: RedisJSON Is Not Redis String

Commands prefixed with `JSON.` require a Redis deployment **with RedisJSON capability**. Depending on version/distribution, the feature may be built in, provided in Redis Stack, or loaded as a module. Not every older Redis service comes with JSON commands.

Verify in a **lab environment**:

```bash
redis-cli PING
redis-cli COMMAND INFO JSON.SET
redis-cli COMMAND INFO JSON.GET
```

If Redis returns `unknown command` when calling `JSON.SET`, confirm that the version and distribution include RedisJSON; do not assume it failed because the JSON key has not been created yet. Also confirm the Redis user's ACL permissions, since a server may support the command while the account lacks permission to write or read JSON.

RedisJSON has nesting depth limits, document size limits, and capabilities/configurations that vary by version. The examples below mainly use standard syntax, though do not assume every older version supports the exact same feature set. In particular, **automatically creating deeply nested paths** may depend on newer configuration options; this lesson points out where parent structures should be created explicitly.

## 3. JSONPath and Legacy Paths: Foundation for Updating the Right Place

With RedisJSON, a path selects locations within the document. Two common styles:

| Style | Example | Meaning | Response shape |
|---|---|---|---|
| JSONPath starting with `$` | `$.details.color` | Queries one or more matching locations | Many commands return an **array/list of results** |
| Legacy path starting with `.` | `.details.color` | Older path style, usually targets one location | Many commands return a **single result** |
| Root JSONPath | `$` | Document root; may also return an array containing one root on GET | Command-dependent |
| Root legacy | `.` | Document root | Command-dependent |
| Array index | `$.tags[0]` | First element of array | A JSONPath |
| Wildcard | `$.items[*].price` | Every `price` across matching items | Potentially multiple matches |
| Recursive | `$..price` | `price` across nested levels | Potentially multiple matches |

Example creating a lab document:

```bash
redis-cli JSON.SET lab:json:order:1 '$' '{"id":"ord-1","customer":{"name":"Mai"},"total":100,"items":[{"sku":"A","qty":2,"price":20},{"sku":"B","qty":1,"price":60}],"note":"moi"}'
redis-cli JSON.GET lab:json:order:1 '$.customer.name'
redis-cli JSON.GET lab:json:order:1 '.customer.name'
redis-cli JSON.GET lab:json:order:1 '$.items[*].price'
```

**Logical results:**

- `JSON.GET ... '$.customer.name'` returns a JSON-encoded array containing one string, equivalent to `["Mai"]`.
- `JSON.GET ... '.customer.name'` returns a JSON string equivalent to `"Mai"`.
- `JSON.GET ... '$.items[*].price'` returns an array equivalent to `[20,60]`.

The CLI may add quotes/escapes due to wrapping the RESP bulk string; when parsing, separate the **JSON payload** from how the terminal prints it.

### 3.1. No Match Differs From JSON Null

Suppose:

```bash
redis-cli JSON.SET lab:json:state '$' '{"nickname":null,"active":false,"count":0,"tags":[]}'
redis-cli JSON.GET lab:json:state '$.nickname'
redis-cli JSON.GET lab:json:state '$.notDefined'
redis-cli JSON.TYPE lab:json:state '$.nickname'
redis-cli JSON.TYPE lab:json:state '$.notDefined'
```

`nickname` **exists** and has JSON value `null`, whereas `notDefined` **does not exist**. With JSONPath:

- A JSON null value can be returned as `[null]`.
- A non-matching path usually produces an empty array `[]` in `JSON.GET` / or the command's corresponding empty result.
- A nonexistent RedisJSON key is yet another distinct case.

Do not treat `"null"` (a four-character string), JSON `null` (null value), and missing key/path as the same state. When mapping to Java, preserve these semantics with appropriate types.

### 3.2. A Path Can Match Multiple Locations

```bash
redis-cli JSON.GET lab:json:order:1 '$.items[*].qty'
redis-cli JSON.NUMINCRBY lab:json:order:1 '$.items[*].qty' 1
redis-cli JSON.GET lab:json:order:1 '$.items[*].qty'
```

The increment above affects **every matching `qty`** in one command. The resulting array contains the updated quantities, e.g., `[3,2]`. Using wildcards in **write** commands can mutate multiple items at once, so use them only when explicitly intended.

Specifically, a multi-match operation's result can contain `null` for mismatched-type locations while other valid locations still change. Do not equate “one command” with “all matches succeeded” if data types are mixed.

## 4. JSON.SET: Creating, Replacing, and Updating a Path

Core syntax:

```text
JSON.SET key path value [NX | XX]
```

`value` is **a valid JSON value**: number, JSON-quoted string, boolean, null, array, or object. RedisJSON will not take raw text `hello` and treat it as a JSON string if the inner quotes are missing.

### 4.1. Creating a Document at Root

```bash
redis-cli DEL lab:json:product:42
redis-cli JSON.SET lab:json:product:42 '$' '{"id":"sku-42","name":"Binh nuoc","price":249000,"stock":12,"tags":["gia-dung"],"details":{"color":"xanh"}}'
redis-cli JSON.GET lab:json:product:42 '$'
```

Creating the document returns `OK`. On a nonexistent key, the **root creation path** `$` or `.` is the standard way to create a RedisJSON document. Trying to write directly to `$.stock` on a key without a root will not build the full document and usually returns an error.

### 4.2. Replacing an Existing Property

```bash
redis-cli JSON.SET lab:json:product:42 '$.price' 259000
redis-cli JSON.SET lab:json:product:42 '$.name' '"Binh giu nhiet"'
redis-cli JSON.GET lab:json:product:42 '$.price' '$.name'
```

For `price`, the argument `259000` is a JSON number. For `name`, the argument must be a **JSON string literal** containing double quotes, so in a POSIX shell you can use `'"Binh giu nhiet"'` to preserve the JSON quotes.

Do not confuse:

```text
259000               JSON number
"259000"             JSON string
true                 JSON boolean
"true"               JSON string
null                 JSON null
"null"               JSON string
```

### 4.3. Adding a New Field to an Existing Object

```bash
redis-cli JSON.SET lab:json:product:42 '$.details.material' '"steel"'
redis-cli JSON.GET lab:json:product:42 '$.details'
```

Field `material` is added to the existing `details` object. In standard environments, RedisJSON allows creating a **new field under an existing parent object**, but does not by default create missing intermediate objects. For example, if `shipping` does not exist yet, `JSON.SET key '$.shipping.address.city' '"HCM"'` may fail because the parent is missing.

**Version/configuration note:** some newer Redis releases include a configuration like `json-auto-create-deep-paths`, which may allow deeper creation under specific rules. Do not rely on it when designing applications across multiple versions; a predictable pattern is creating parent objects explicitly:

```bash
redis-cli JSON.SET lab:json:product:42 '$.shipping' '{"address":{}}'
redis-cli JSON.SET lab:json:product:42 '$.shipping.address.city' '"HCM"'
```

### 4.4. NX and XX Check Path Existence

`NX` means set only if the path does not match yet; `XX` means set only if the path already exists/matches:

```bash
redis-cli JSON.SET lab:json:product:42 '$.details.color' '"do"' NX
redis-cli JSON.SET lab:json:product:42 '$.details.color' '"do"' XX
redis-cli JSON.GET lab:json:product:42 '$.details.color'
```

If `details.color` initially has a value, the `NX` command does not write and may return nil; the `XX` command updates it and returns `OK`.

**Pitfall:** `NX/XX` in `JSON.SET` apply to **conditions at the JSON path**, unlike Redis String `SET key value NX` which checks the whole Redis key. Test carefully when paths contain wildcards or multiple matches; never treat it as a compare-and-swap on the previous value.

### 4.5. JSON.SET Replaces an Entire Array/Object When Targeting a Container

```bash
redis-cli JSON.SET lab:json:product:42 '$.tags' '["moi","uu-dai"]'
redis-cli JSON.GET lab:json:product:42 '$.tags'
```

This command **replaces the entire array**, rather than appending. Similarly, `JSON.SET ... '$.details' '{"color":"den"}'` replaces the `details` object and **removes old fields absent from the new object**. When only editing one field, target the exact subpath or use `JSON.MERGE` appropriately.

## 5. Updating JSON Strings with JSON.STRAPPEND

Syntax:

```text
JSON.STRAPPEND key [path] value
```

The command appends a **JSON string** to the end of an existing string at matching paths. The appended value must be passed as a **valid JSON string literal**, not raw unquoted text:

```bash
redis-cli JSON.SET lab:json:message '$' '{"text":"Xin chao","count":0}'
redis-cli JSON.STRAPPEND lab:json:message '$.text' '" Redis"'
redis-cli JSON.GET lab:json:message '$.text'
redis-cli JSON.STRLEN lab:json:message '$.text'
```

The resulting text is equivalent to `"Xin chao Redis"`; the length after appending is `14` ASCII characters in this example. With JSONPath `$.text`, the command returns a result list containing the length, e.g., `[14]`.

### 5.1. Distinguishing STRAPPEND and SET

| Command | Before | Effect | After |
|---|---|---|---|
| `JSON.SET $.text '"Moi"'` | `"Xin chao"` | Replaces value | `"Moi"` |
| `JSON.STRAPPEND $.text '" Redis"'` | `"Xin chao"` | Appends | `"Xin chao Redis"` |
| `JSON.SET $.text null` | `"Xin chao"` | Sets JSON null | `null` |
| `JSON.DEL $.text` | `"Xin chao"` | Deletes property | `text` key no longer in object |

### 5.2. No Implicit Coercion on Wrongly Typed Paths

```bash
redis-cli JSON.STRAPPEND lab:json:message '$.count' '"abc"'
```

`count` is a number, not a string. With JSONPath, mismatched-type targets may return null elements in the result list and remain unmodified. With legacy paths, the command may return a data-type error. Crucially, it **does not convert numbers into strings** to append.

`JSON.STRAPPEND` also **cannot create a nonexistent RedisJSON key**. When a path is absent, behavior depends on path style and the server's auto-create-path setting; applications should not rely on it building parent structures.

### 5.3. String Length and Unicode

Do not equate `JSON.STRLEN` output with UTF-8 byte count of an HTTP payload or the number of *grapheme clusters* rendered on screen. For Unicode data, combining characters, or emojis, counting and encoding can differ from Java's `String.length()` (which counts UTF-16 code units). When capping name/note lengths for UI, define measurement at one consistent layer and test with accented Vietnamese characters.

Appending strings in Redis does not validate business maximum note lengths. If users can submit large text chunks, enforce limits before writing to prevent bloated documents and hot keys.

## 6. Updating JSON Numbers: NUMINCRBY and NUMMULTBY

Two arithmetic commands:

```text
JSON.NUMINCRBY key path number
JSON.NUMMULTBY key path number
```

- `JSON.NUMINCRBY` adds a number (which may be negative) to a numeric value.
- `JSON.NUMMULTBY` multiplies a numeric value by a factor.
- Redis executes the operation directly on the document without requiring Java to read and rewrite the entire document.

Example:

```bash
redis-cli JSON.SET lab:json:stats '$' '{"views":10,"price":100,"quantity":3}'
redis-cli JSON.NUMINCRBY lab:json:stats '$.views' 5
redis-cli JSON.NUMINCRBY lab:json:stats '$.quantity' -1
redis-cli JSON.NUMMULTBY lab:json:stats '$.price' 1.1
redis-cli JSON.GET lab:json:stats '$'
```

Logical state after these commands: `views=15`, `quantity=2`, and `price=110` per the example arithmetic. Number formatting may be integer or floating-point depending on values and server representation; do not compare response text character-by-character when testing floats.

### 6.1. Each Arithmetic Command Is Atomic, Yet Does Not Enforce Business Invariants

If two workers concurrently run `JSON.NUMINCRBY key '$.views' 1`, Redis serializes both increments, preventing the lost update of:

```text
JSON.GET wholeDocument
parse Java object
views++
JSON.SET wholeDocument
```

However, `JSON.NUMINCRBY` **does not prevent** `stock` from going negative. If initial stock is 1, two workers subtracting 1 will yield 0 and then -1. To enforce “decrement only if enough stock exists”, combine the check and update into a suitably guaranteed operation or keep inventory in a primary transactional store.

### 6.2. Integers, Floating-Point Numbers, and Precision

RedisJSON supports JSON numeric values, including integers and numbers with fractional parts. Multiplying `price` by `1.1` involves floating-point representation; **do not use floating-point multiplication without rounding rules** for monetary calculations requiring exact currency precision.

For money, you can store **the smallest currency unit as an integer** and use checked operations, or apply decimal/integer arithmetic in the primary data store. Extremely large numeric values may be constrained by server/client representation limits and overflow checks.

**Do not confuse:** `JSON.NUMINCRBY` is not Redis String `INCRBY`, and `JSON.NUMMULTBY` does not replace database-confirmed transactional math.

### 6.3. Non-Numeric Paths, Multi-Match, and Return Values

```bash
redis-cli JSON.SET lab:json:mixed '$' '{"a":2,"b":{"a":5},"c":{"a":"khong-phai-so"}}'
redis-cli JSON.NUMINCRBY lab:json:mixed '$..a' 2
redis-cli JSON.GET lab:json:mixed '$'
```

When JSONPath `$..a` matches multiple positions, numeric values are incremented, while non-numeric matches may appear as null in the result array. Logical state: `a=4`, `b.a=7`, and `c.a` remains a string.

**Responses must be decoded according to RESP and JSONPath:**

- Under RESP2, `JSON.NUMINCRBY` with JSONPath may return a bulk string containing a **JSON-encoded array** such as `"[4,7,null]"`.
- Under RESP3, the protocol or client may represent multi-match results using an appropriate aggregate.
- With legacy paths, it is usually a single numeric text result or nil when not a number.

Do not hardcode a parser to extract a single number if the path uses `$` or wildcards. Separate null entries and no-match outcomes from a valid result of `0`.

## 7. Updating JSON Arrays: Append, Insert, Pop, and Trim

RedisJSON provides commands dedicated to JSON arrays. They mutate array structures **at a path**, completely distinct from Redis Lists at the Redis key level.

| Command | Effect | Key takeaway |
|---|---|---|
| `JSON.ARRAPPEND` | Appends elements to the end of an array | Can append multiple JSON values |
| `JSON.ARRINSERT` | Inserts before an index | Must compute valid indexes/bounds |
| `JSON.ARRPOP` | Removes and returns the element at an index | Defaults to the end of the array |
| `JSON.ARRTRIM` | Keeps slice from start..stop | Stop is **inclusive** |
| `JSON.ARRLEN` | Counts elements | Read-only |
| `JSON.ARRINDEX` | Finds index of a JSON value | Suitable for equality lookup, not a search engine |
| `JSON.SET` at `$.arr[i]` | Replaces an existing element | Does not append beyond length |

### 7.1. ARRAPPEND: Appending Multiple Value Types

```bash
redis-cli JSON.SET lab:json:cart '$' '{"items":["A"],"quantity":1}'
redis-cli JSON.ARRAPPEND lab:json:cart '$.items' '"B"' '"C"'
redis-cli JSON.GET lab:json:cart '$.items'
redis-cli JSON.ARRLEN lab:json:cart '$.items'
```

The resulting array is equivalent to `["A","B","C"]`, length `3`. If `$.items` matches one array, RESP2 typically displays `[3]` per JSONPath; do not mistake it for the total number of documents updated.

`JSON.ARRAPPEND` accepts **JSON values**, not arbitrary unformatted text. Example arguments:

```text
'"B"'                 JSON string "B"
7                   JSON number 7
true                JSON boolean true
null                JSON null
'{"sku":"A","qty":2}' JSON object
'[1,2]'             JSON array (one nested array element when appended)
```

**To append two numbers 1 and 2 as two separate elements**, pass `1 2`; passing `'[1,2]'` usually adds **one element that is itself a JSON array** into the target array.

### 7.2. ARRINSERT: Inserting Before a Position

```bash
redis-cli JSON.SET lab:json:insert '$' '{"tags":["red","blue"]}'
redis-cli JSON.ARRINSERT lab:json:insert '$.tags' 1 '"green"'
redis-cli JSON.GET lab:json:insert '$.tags'
```

After insertion, the array is `["red","green","blue"]`, because the new value is placed **before index 1**. Inserting at index 0 places at the start. Negative indexes count from the end per command semantics; out-of-range indexes can produce errors, so never use `ARRINSERT` to “assign at an arbitrary index” without checking array size.

`JSON.ARRINSERT` may need to shift many elements, so cost increases with array size and insertion position. For continuously growing data, do not assume it acts as an efficient queue like Redis List/Streams.

### 7.3. ARRPOP: Popping and Removing One Element

```bash
redis-cli JSON.ARRPOP lab:json:insert '$.tags'
redis-cli JSON.GET lab:json:insert '$.tags'
```

The default index is `-1`, so the command pops and removes the last element. If the array was `["red","green","blue"]`, the popped element is JSON string `"blue"` and the array becomes `["red","green"]`.

```bash
redis-cli JSON.ARRPOP lab:json:insert '$.tags' 0
```

This pops the first element (index 0). If the array is empty, `ARRPOP` returns null indicating “no element to pop”, **which is not the same** as a stored JSON null element. If an element genuinely holds JSON null, decode the exact response type and structure to avoid confusion.

Do not turn a JSON array into a critical job queue using `ARRPOP`: the element is removed from the JSON document before the worker executes side effects, with no built-in ACK/processing/reclaim semantics.

### 7.4. ARRTRIM: Keeping an Inclusive Range

```bash
redis-cli JSON.SET lab:json:trim '$' '{"events":[0,1,2,3,4]}'
redis-cli JSON.ARRTRIM lab:json:trim '$.events' 1 3
redis-cli JSON.GET lab:json:trim '$.events'
```

The array retains `[1,2,3]`. Both `start=1` and `stop=3` are **inclusive**. Negative indexes can specify positions from the end; out-of-bounds values are typically clamped per command rules rather than creating new elements. Do not rely on legacy/version edge cases without testing.

This command can be useful for keeping recent history, but it **deletes data outside the range**: do not use it on an array of events that must be retained in full unless another durable store exists.

### 7.5. ARRINDEX and ARRLEN

```bash
redis-cli JSON.ARRINDEX lab:json:trim '$.events' 2
redis-cli JSON.ARRLEN lab:json:trim '$.events'
```

For `[1,2,3]`, value `2` is at index 1 and the length is 3. These commands enable quick lookups/checks, **but do not replace multi-attribute search indexes**. If you must locate elements in a huge JSON array by an object field, consider separate keys or an appropriate indexing engine.

## 8. Updating JSON Objects: SET, MERGE, DEL, and CLEAR

Objects contain name–value properties; RedisJSON supports modifying subpaths or applying a merge patch. This is an area where applications frequently lose fields unintentionally if they misunderstand the operation.

### 8.1. JSON.SET Replaces an Object Completely

```bash
redis-cli JSON.SET lab:json:profile '$' '{"name":"An","contact":{"email":"a@example.test","phone":"0123"},"flags":{"verified":true}}'
redis-cli JSON.SET lab:json:profile '$.contact' '{"email":"new@example.test"}'
redis-cli JSON.GET lab:json:profile '$.contact'
```

After the second command, `contact` has only the **new email**, and `phone` is gone. Because `JSON.SET` replaces the entire value at the path, it does not merge properties from the previous object.

If you only want to change email while keeping phone:

```bash
redis-cli JSON.SET lab:json:profile '$.contact.email' '"newer@example.test"'
```

### 8.2. JSON.MERGE Follows JSON Merge Patch

`JSON.MERGE key path value` follows **RFC 7396 JSON Merge Patch** when merging objects:

```bash
redis-cli JSON.SET lab:json:merge '$' '{"name":"An","contact":{"email":"a@example.test","phone":"0123"},"tags":["vip","beta"]}'
redis-cli JSON.MERGE lab:json:merge '$' '{"contact":{"email":"b@example.test"},"active":true}'
redis-cli JSON.GET lab:json:merge '$'
```

Logical result:

```json
{
  "name": "An",
  "contact": {
    "email": "b@example.test",
    "phone": "0123"
  },
  "tags": ["vip", "beta"],
  "active": true
}
```

Difference from `JSON.SET` at `$.contact`: merge retains `phone` because the patch only modifies `email`.

### 8.3. JSON.MERGE With Null **Deletes the Property**

```bash
redis-cli JSON.MERGE lab:json:merge '$' '{"contact":{"phone":null}}'
redis-cli JSON.GET lab:json:merge '$.contact'
```

Under Merge Patch, `phone:null` means **delete the `phone` property** from `contact`, not set `phone` to JSON null.

To store an actual JSON null value:

```bash
redis-cli JSON.SET lab:json:merge '$.contact.phone' null
redis-cli JSON.GET lab:json:merge '$.contact'
```

When designing a PATCH API, define whether clients mean “remove field” or “set to null”. This distinction is critical for profile data, permissions/consent, or nullable fields.

### 8.4. Merging Arrays Does Not Append

```bash
redis-cli JSON.MERGE lab:json:merge '$' '{"tags":["new"]}'
redis-cli JSON.GET lab:json:merge '$.tags'
```

After the merge, `tags` is `["new"]`: **the old array is replaced**, not appended with `"new"`. If the goal is adding a tag to an existing array, use `JSON.ARRAPPEND`. If the goal is replacing the array entirely, `JSON.SET` or `JSON.MERGE` can fit.

### 8.5. JSON.DEL Differs From JSON.SET ... null

```bash
redis-cli JSON.SET lab:json:profile '$.flags' '{"verified":true,"trial":false}'
redis-cli JSON.DEL lab:json:profile '$.flags.trial'
redis-cli JSON.GET lab:json:profile '$.flags'
```

`JSON.DEL` removes the value at the path. When targeting an object property, the property is **removed from the object**, unlike `JSON.SET path null` which keeps the property name and sets its value to JSON null.

**Warning:** `JSON.DEL key '$'` deletes the whole JSON document and can delete the Redis key, rather than merely emptying an object. When deleting multiple paths with parent–child relationships, verify conditions and final state; never pass arbitrary wildcards or recursive paths in delete commands.

### 8.6. JSON.CLEAR and Object Size Commands

`JSON.CLEAR` clears container objects/arrays to `{}`/`[]`, or resets numeric values to 0 per command rules; it **differs** from `JSON.DEL` because the path/value usually still remains after clearing.

```bash
redis-cli JSON.SET lab:json:clear '$' '{"details":{"color":"xanh","size":"M"},"tags":["a","b"],"count":7}'
redis-cli JSON.CLEAR lab:json:clear '$.details'
redis-cli JSON.CLEAR lab:json:clear '$.tags'
redis-cli JSON.GET lab:json:clear '$'
```

The result is a document with `details:{}`, `tags:[]`, and `count:7`. To reset a number to 0, you can use `JSON.SET ... 0` or `JSON.CLEAR` on a numeric path where semantics fit.

Inspecting structure:

```bash
redis-cli JSON.OBJLEN lab:json:clear '$.details'
redis-cli JSON.OBJKEYS lab:json:clear '$'
redis-cli JSON.TYPE lab:json:clear '$.details'
```

`OBJLEN` counts properties, `OBJKEYS` returns property names, and `TYPE` distinguishes object/array/string/number/boolean/null. These commands help verify mutations; they do not enforce schemas or edit permissions.

## 9. Decision Table: Which Command Fits Which Data Type?

| Goal | Recommended command | Do not replace with |
|---|---|---|
| Set an entire new document | `JSON.SET key '$' json` | Redis `SET` if JSON operations are needed later |
| Replace one property | `JSON.SET key '$.x' value` | `JSON.MERGE` if full object replacement is wanted |
| Create only if path does not exist | `JSON.SET ... NX` | Separate read-then-write, prone to race |
| Update only existing path | `JSON.SET ... XX` | Blind write without checking |
| Append characters to a string | `JSON.STRAPPEND` | `JSON.SET` if you don't want full replacement |
| Add/subtract a number | `JSON.NUMINCRBY` | `GET` → add in Java → `SET` |
| Multiply a number | `JSON.NUMMULTBY` | `JSON.SET` if full replacement isn't needed |
| Append to end of array | `JSON.ARRAPPEND` | `JSON.SET oldArray+item` under concurrency |
| Insert into middle of array | `JSON.ARRINSERT` | `ARRAPPEND` since it doesn't preserve position |
| Pop and remove an array element | `JSON.ARRPOP` | Multi-command `JSON.GET` then `JSON.DEL` |
| Keep an array slice | `JSON.ARRTRIM` | Client-modified `JSON.SET` when atomicity is needed |
| Merge objects per RFC7396 | `JSON.MERGE` | `JSON.SET object` since SET replaces everything |
| Delete a property | `JSON.DEL path` or `JSON.MERGE` null patch | `JSON.SET path null` |
| Set null as the value | `JSON.SET path null` | `JSON.DEL` or `JSON.MERGE` with null |
| Empty an object/array | `JSON.CLEAR` or `JSON.SET` empty value | Deleting the Redis key unless removing the document |

In practice, command selection depends not only on JSON type, but also on **business invariants**, concurrency, TTL, retry safety, and large-document update cost.

## 10. Atomicity and Race Conditions When Modifying JSON

Redis processes **one command** on the primary in a consistent sequential order relative to other commands. Thus:

- Two clients concurrently sending `JSON.NUMINCRBY key '$.views' 1` do not suffer GET–SET style lost updates.
- `JSON.ARRAPPEND` appends all supplied values within one command, without another command interleaving between those values.
- `JSON.SET ... NX` checks the path condition and writes in the same command, avoiding the “GET saw missing → SET” race.

However, **multiple separate commands do not automatically form a transaction**, and an update command does not enforce every domain rule.

### 10.1. Lost Update From Rewriting the Whole Document

Suppose a document is:

```json
{"stock":10,"name":"Binh nuoc"}
```

Two services read the same version:

```text
Time        Service A                         Service B
t1          JSON.GET doc -> stock=10
t2                                            JSON.GET doc -> name="Binh nuoc"
t3          JSON.SET doc $ {"stock":9, ...}
t4                                            JSON.SET doc $ {"stock":10,"name":"Ten moi"}
```

Service B writes back the old `stock`, so A's result is **lost**. The fix when updating fields independently is:

```redis
JSON.NUMINCRBY lab:json:product:42 '$.stock' -1
JSON.SET lab:json:product:42 '$.name' '"Ten moi"'
```

However, if a single business transaction requires both fields to change together or checks a precondition first, design it explicitly (script/Function, transaction, or primary database).

### 10.2. “Subtract Stock Only If Sufficient” Cannot Rely on NUMINCRBY Alone

Suppose `stock=1`, and two users order one unit simultaneously. Both call `JSON.NUMINCRBY ... -1`; both subtractions succeed, leaving `-1`. Arithmetic commands do not enforce `stock >= 0`.

**Wrong due to race:**

```text
stock = JSON.GET key .stock
if stock >= amount:
    JSON.NUMINCRBY key .stock -amount
```

**An atomic single-key approach:** use a Lua script to check and then subtract. Illustrative example for **small integers within Lua number precision limits**:

```lua
-- KEYS[1]: RedisJSON document
-- ARGV[1]: amount to subtract, positive integer
local amount = tonumber(ARGV[1])
if not amount or amount < 1 or amount % 1 ~= 0
   or amount > 1000000 then
    return redis.error_reply('invalid amount')
end

local raw = redis.call('JSON.GET', KEYS[1], '.stock')
if not raw then
    return redis.error_reply('stock field missing')
end

local stock = tonumber(raw)
if not stock or stock % 1 ~= 0 then
    return redis.error_reply('stock must be an integer')
end
if stock < amount then
    return -1  -- Insufficient stock, application convention code.
end

return redis.call('JSON.NUMINCRBY', KEYS[1], '.stock', -amount)
```

Meaning: condition check and update run in **one script** on Redis, with no other client commands interleaving. The script calls `JSON.NUMINCRBY` only after all preconditions pass. In real systems, add permission checks, idempotency, timeout handling, very large integer safeguards, and primary-database inventory rules.

**Lua limitation:** Redis Lua uses a numeric type with precision limits; do not rely on `tonumber` for arbitrary 64-bit integers. If stock must be exact across huge ranges or involves financial transactions, use a model with appropriate guarantees.

### 10.3. Multiple Matched Paths and Partial Results

```bash
redis-cli JSON.SET lab:json:multi '$' '{"items":[{"qty":1},{"qty":"invalid"},{"qty":3}]}'
redis-cli JSON.NUMINCRBY lab:json:multi '$.items[*].qty' 1
redis-cli JSON.GET lab:json:multi '$.items[*].qty'
```

Numeric values are incremented; string values are not converted to numbers and may produce a null element in the response. This is a **partial update across matches**, not an all-or-nothing guarantee across arbitrary business rules.

If the requirement is “if any item has an invalid `qty` type, increment none”, **validate everything before writing**, pick a cleaner data model, or use a script/transaction with validation. Avoid wildcard writes on data with loose schemas.

### 10.4. Transactions and Redis Cluster

`MULTI/EXEC` can group commands on a single Redis instance, **but does not roll back earlier successful commands** if one command inside `EXEC` raises a runtime error. `WATCH` supports optimistic concurrency with bounded retries. Lua scripts/Redis Functions work well when conditional server-side checks and writes are needed.

In Redis Cluster, multi-key operations must follow hash slot rules; a script updating two RedisJSON keys on two primaries **does not automatically become a distributed transaction**. If one JSON document can hold fields updated together without becoming oversized/hot, keeping them in the same key simplifies atomicity.

## 11. Retries, Idempotency, and Ambiguous Outcomes After Timeout

Consider a request sending:

```redis
JSON.ARRAPPEND order:42 '$.events' '{"id":"event-A","type":"paid"}'
```

Redis appends the element, but the response is lost on the network. The client cannot know whether the command ran. If it blindly retries, `event-A` can appear twice.

| Update operation | Idempotent if the same command is repeated? | Why |
|---|---|---|
| `JSON.SET key '$.name' '"An"'` | Usually yes, if no other state interferes | Sets the same value |
| `JSON.SET key '$.profile' '{"x":1}'` | Tends to be idempotent, though can overwrite newer updates | Needs version/CAS under concurrency |
| `JSON.NUMINCRBY ... 1` | **No** | Adds again on every call |
| `JSON.NUMMULTBY ... 2` | **No** | Multiplies again every time |
| `JSON.STRAPPEND ... '"x"'` | **No** | Appends `x` every time |
| `JSON.ARRAPPEND ... value` | **No** | Adds a new element every time |
| `JSON.ARRPOP` | **No** | Pops and removes the next element |
| `JSON.ARRTRIM ... 0 9` | Usually same result without interleaved writes | Yet can delete newer data if order changes |
| `JSON.MERGE` with same patch object | Usually produces same state without interleaved writes | Patch may still delete/overwrite late-arriving data |

**Never assume “the server timed out” means “the command did not run”.** If an operation is not idempotent, use correlation/event IDs, deduplication, committed-state checks, or idempotency keys.

### 11.1. Using Event IDs to Prevent Duplicate ARRAPPEND

One pattern stores events keyed by ID inside a RedisJSON object:

```json
{
  "eventsById": {
    "event-A": {
      "type": "paid",
      "amount": 100
    }
  }
}
```

If business logic wants each event written at most once, you can use `JSON.SET key '$.eventsById.event-A' value NX` when the parent path already exists. Still, this **does not guarantee exactly-once side-effect processing across database and Redis**. For durable events, use a database/outbox and an end-to-end idempotency mechanism.

If an event ID contains dots, spaces, brackets, or special characters, never concatenate it directly into JSONPath dot notation. Use bracket syntax with proper escaping or switch to separate keys to prevent path injection.

## 12. TTL, Deletion, and JSON Document Lifecycle

Standard Redis TTL applies **to the Redis key holding the entire JSON document**, not individually to a property or array element:

```bash
redis-cli JSON.SET lab:json:ttl '$' '{"name":"An","views":10,"tags":["a"]}'
redis-cli EXPIRE lab:json:ttl 120
redis-cli TTL lab:json:ttl
redis-cli JSON.NUMINCRBY lab:json:ttl '$.views' 1
redis-cli TTL lab:json:ttl
```

Under normal RedisJSON update behavior, modifying document contents **does not clear existing key-level TTL**. TTL continues counting down over time; it does not reset to 120 seconds on every update.

If the key expires, the entire document vanishes, and calling `JSON.NUMINCRBY`/`JSON.STRAPPEND` on the missing key can return an error. Do not implicitly expect a missing number to default to 0 like Redis String `INCR`.

**If TTL is needed for part of a JSON document**, store an expiry timestamp property and check it in application code, or move independent-lifecycle data to its own key. Do not rely on `EXPIRE document` to expire individual array items.

### 12.1. Deleting Root, Paths, and Conditional Deletes

```bash
redis-cli JSON.SET lab:json:delete '$' '{"name":"An","settings":{"theme":"dark"}}'
redis-cli JSON.DEL lab:json:delete '$.settings.theme'
redis-cli JSON.GET lab:json:delete '$'
redis-cli JSON.DEL lab:json:delete '$'
redis-cli EXISTS lab:json:delete
```

After the first `JSON.DEL`, `settings` remains an empty object `{}`; after deleting root, the Redis key no longer exists. In caching flows, TTL expiration or eviction also makes paths unqueryable. Unlike JSON null, missing paths must not be decoded as “explicitly stored null”.

## 13. Java: Mapping JSON Types Accurately and Preserving Semantics

Java applications can use Lettuce/Jedis with version-appropriate RedisJSON support alongside a JSON library like Jackson. Since client RedisJSON APIs vary by version, the following uses a **project-defined adapter** to illustrate command contracts without fabricating client method names.

### 13.1. Building a Document From POJOs or Jackson JsonNode

Example with Jackson (dependencies must be configured in the application):

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

public final class ProductJsonBuilder {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static String createProductJson() throws Exception {
        ObjectNode root = MAPPER.createObjectNode();
        root.put("id", "sku-42");
        root.put("name", "Binh giu nhiet");
        root.put("price", 249000);
        root.put("stock", 12);
        root.putArray("tags").add("gia-dung").add("du-lich");
        ObjectNode details = root.putObject("details");
        details.put("color", "xanh");
        details.put("warrantyMonths", 12);
        return MAPPER.writeValueAsString(root);
    }

    public static void main(String[] args) throws Exception {
        String json = createProductJson();
        JsonNode decoded = MAPPER.readTree(json);
        System.out.println(decoded.get("stock").asInt()); // 12
    }
}
```

Pass the output of `createProductJson()` as the **JSON value** to `JSON.SET key '$' value`. Do not double-escape JSON: if a client helper already accepts a POJO and serializes it for you, passing an already-serialized JSON string as another JSON string may create a string-typed root instead of an object.

### 13.2. Illustrative Adapter API

```java
import java.math.BigDecimal;
import java.util.List;

interface JsonDocumentPort {
    void set(String key, String path, String jsonValue);
    String get(String key, String path);
    List<Long> appendToArray(String key, String path,
                             List<String> jsonValues);
    String incrementNumber(String key, String path, BigDecimal amount);
    void merge(String key, String path, String jsonMergePatch);
}
```

**Mandatory implementation contract:**

1. `set` passes valid JSON text to `JSON.SET` without treating every input as a string literal.
2. `appendToArray` calls `JSON.ARRAPPEND` and handles multiple results per JSONPath.
3. `incrementNumber` calls `JSON.NUMINCRBY`, returning results sufficient to distinguish no-match/type-mismatch from one or more numeric values.
4. `merge` applies RFC7396 semantics; explicitly handles `null` fields in patches.
5. Timeouts/ACL/WRONGTYPE/JSON syntax errors throw/propagate errors rather than silently turning into empty documents or `0`.

If choosing `BigDecimal` in the adapter, **do not promise RedisJSON will maintain decimal precision identical to `BigDecimal`** for all arithmetic. Confirm server-side conversion rules, numeric ranges, and rounding behavior.

### 13.3. Example Domain Service Avoiding GET–SET When Incrementing Counts

```java
public final class ProductViewService {
    private final JsonDocumentPort json;

    public ProductViewService(JsonDocumentPort json) {
        this.json = json;
    }

    public void registerView(String productId) {
        String key = "product:" + productId;
        // Adapter executes JSON.NUMINCRBY key $.views 1.
        // views must exist and have JSON number type.
        json.incrementNumber(key, "$.views", java.math.BigDecimal.ONE);
    }

    public void changeTitle(String productId, String newTitle)
            throws Exception {
        String key = "product:" + productId;
        // Must serialize into a JSON string with proper quotes/escaping.
        String serializedTitle =
            new com.fasterxml.jackson.databind.ObjectMapper()
                .writeValueAsString(newTitle);
        json.set(key, "$.name", serializedTitle);
    }
}
```

This snippet illustrates invoking the port and omits product ID validation, write permissions, timeouts, idempotency, pooling, and Redis Cluster handling. In real projects, never accept user-supplied keys directly without validating namespaces and length bounds.

### 13.4. Handling Multi-Path Responses and JSON Null

With Jackson:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class JsonPathResultReader {
    private final ObjectMapper mapper = new ObjectMapper();

    public void inspectGetResult(String rawJson) throws Exception {
        JsonNode result = mapper.readTree(rawJson);
        if (!result.isArray()) {
            throw new IllegalArgumentException("Expected JSONPath array");
        }
        if (result.isEmpty()) {
            System.out.println("No path match");
            return;
        }
        for (JsonNode node : result) {
            if (node.isNull()) {
                System.out.println("Matched JSON null");
            } else if (node.isNumber()) {
                System.out.println("Numeric value: " + node.numberValue());
            } else if (node.isTextual()) {
                System.out.println("String value: " + node.textValue());
            } else {
                System.out.println("Container or boolean: " + node);
            }
        }
    }
}
```

This method is intended for **raw JSON payloads returned by `JSON.GET` with `$`-prefixed paths**, not directly for RESP arrays returned by every JSON command. Some mutation commands return integers, null, or RESP arrays, while others return JSON-encoded strings; parse according to the **command, RESP version, and client**.

## 14. Schema, Validation, Indexing, and Type-Change Risks

RedisJSON does not enforce domain schemas on its own. One service might write:

```redis
JSON.SET product:42 '$.stock' '"12"'
```

Afterwards, `JSON.NUMINCRBY product:42 '$.stock' -1` cannot operate as a valid number because `"12"` is a **string**, not a number. Likewise, replacing a `tags` array with an object causes `JSON.ARRAPPEND` to fail due to type mismatch.

### 14.1. Checking Types Before Proceeding

```bash
redis-cli JSON.TYPE lab:json:product:42 '$.stock'
redis-cli JSON.TYPE lab:json:product:42 '$.tags'
redis-cli JSON.TYPE lab:json:product:42 '$.details'
redis-cli JSON.ARRLEN lab:json:product:42 '$.tags'
redis-cli JSON.OBJLEN lab:json:product:42 '$.details'
```

Note that checking type in one command and writing in another still has a race. To guarantee strict invariants, **check and update logic** must run inside the same transaction/script or be enforced in a data store with appropriate guarantees.

### 14.2. Schema Versioning

If v1 stores `details.color` as a string and v2 replaces it with an object `{"code":"BLUE","label":"Xanh"}`, legacy workers may keep calling `JSON.STRAPPEND $.details.color` and fail or corrupt data.

One design pattern:

```json
{
  "schemaVersion": 2,
  "id": "sku-42",
  "details": {
    "color": {"code": "BLUE", "label": "Xanh"}
  }
}
```

Applications read the version, run controlled migrations, and avoid mixing writers of two schemas. For rebuildable caches, it is often simpler to **change key namespaces per version** and reload from the database.

### 14.3. Do JSON Documents Have Built-In Search Indexes?

RedisJSON stores and updates documents, **but does not mean every property is automatically indexed for cross-document search**. To find all products where `stock>0` and `details.color="xanh"`, create an index using JSON-capable Redis Search/Query Engine or use an appropriate data store.

Updating a property can trigger external index maintenance costs and impact latency. Never treat single-key `JSON.GET` as equivalent to multi-document search queries.

## 15. Performance: When Are Path-Based Updates Actually Better?

Sending a JSON command with a small payload can save **network bytes** compared to downloading and rewriting the entire document. However, server-side cost still depends on document size, match count, update type, and how much arrays/objects must be restructured.

| Operation | Notable cost pattern | Recommendation |
|---|---|---|
| Large root `JSON.SET` | Replaces whole document, large parse/serialize | Write root only when truly necessary |
| Single-field `JSON.SET` | Small request payload, may still update internal structures | Choose explicit path |
| Single-number `JSON.NUMINCRBY` | Small operation on a single match | Suitable for simple counters |
| Long-text `JSON.STRAPPEND` | String can grow unbounded | Limit size and frequency |
| `JSON.ARRAPPEND` | Array grows over time | Enforce quotas/trim history where allowed |
| `JSON.ARRINSERT` mid-array | Must shift elements | Avoid using as a high-throughput queue |
| `JSON.ARRTRIM` | Deletes outside slice, array-dependent cost | Only trim disposable data |
| Large-object `JSON.MERGE` | Can recurse deeply, replace arrays, delete properties | Review patches and sizes |
| Wildcard/recursive JSONPath | Can match many nodes, wide scan | Restrict wildcards in writes |

### 15.1. Big Documents and Hot Keys

A JSON document with tens of thousands of items or an unbounded history array risks becoming a **big key**. If many concurrent requests mutate the same key, it also becomes a **hot key**, because one key belongs to one Redis Cluster primary.

Ways to reduce risk:

1. Move long event histories into Streams/Lists or paginated keys if managed separately.
2. Keep core product info in a small JSON document; high-churn counters like view counts can live in separate Redis String counters or keys.
3. Avoid recursive JSONPath writes on oversized documents.
4. Measure p95/p99 latency, memory, network, and actual key sizes.
5. Enforce bounds on text length, array element counts, and document depth.

### 15.2. Diagnostic Commands

```bash
redis-cli EXISTS lab:json:product:42
redis-cli JSON.GET lab:json:product:42 '$'
redis-cli JSON.TYPE lab:json:product:42 '$.stock'
redis-cli JSON.ARRLEN lab:json:product:42 '$.tags'
redis-cli JSON.OBJLEN lab:json:product:42 '$.details'
redis-cli MEMORY USAGE lab:json:product:42
redis-cli TTL lab:json:product:42
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

`MEMORY USAGE` estimates Redis key memory including implementation overhead; it is not the JSON text byte count transferred over the network. `SLOWLOG` does not reflect total network/Java parsing latency and does not automatically pinpoint which path is hot. Measure commands per request, payload sizes, type errors, and execution times at the API layer.

## 16. Redis Cluster, Persistence, and Access Control

### 16.1. Boundary of a Single Document

A RedisJSON document is **a single Redis key**, placed on a single hash slot and served by one primary. Path operations on the same document route to that primary. Redis Cluster does not automatically split one large document across multiple primaries by property.

When updating multiple JSON keys in a script/transaction, keys must satisfy same-slot constraints. Use hash tags deliberately when two keys must share a slot, but never dump all documents under one shared tag and create a hot shard.

### 16.2. Atomicity Differs From Durability

`JSON.NUMINCRBY` or `JSON.ARRAPPEND` may execute atomically on the primary, yet returning success **does not guarantee** the change is fsynced to disk or replicated. AOF/RDB, replication, failover, and backups govern RPO/RTO.

If data involves orders or payments that cannot be lost, RedisJSON should typically act as a cache or fast serving layer rather than replacing a transactional, durable store unless the architecture has thoroughly verified the required guarantees.

### 16.3. ACLs, Path Injection, and Input JSON

Redis ACLs generally authorize by command and key pattern; **they do not automatically act as domain-level per-JSON-property authorization**. An account granted `JSON.SET` on a key can modify paths beyond its business permissions if the application lets clients pick arbitrary paths.

Never accept raw JSONPaths from users and pass them straight to write commands without controls: wildcards like `$..price` can modify unintended locations. Define an allowlist of permitted paths or map business fields to internal paths.

For RedisJSON holding user data, apply TLS/ACL/secret management, retention, proper encryption, payload validation, and logging that avoids leaking PII. In particular, never log entire documents in error logs if they contain tokens, addresses, or payment details.

## 17. Hands-On Exercises with Guided Solutions

Run creation/deletion commands only on a JSON-capable lab Redis instance. Every exercise uses the `lab:json:` namespace to avoid touching real data.

### Exercise 1 — Updating Strings, Numbers, and JSON Null

```bash
redis-cli JSON.SET lab:json:ex1 '$' '{"title":"Hello","views":2,"note":null}'
redis-cli JSON.STRAPPEND lab:json:ex1 '$.title' '" Redis"'
redis-cli JSON.NUMINCRBY lab:json:ex1 '$.views' 3
redis-cli JSON.GET lab:json:ex1 '$'
redis-cli JSON.GET lab:json:ex1 '$.note'
redis-cli JSON.GET lab:json:ex1 '$.absent'
```

**Solution:** `title="Hello Redis"`, `views=5`, `note` still exists with JSON null; `absent` has no path match. Explain why `[null]` and `[]` differ.

### Exercise 2 — NX, XX, and Number Types

```bash
redis-cli JSON.SET lab:json:ex2 '$' '{"stock":5}'
redis-cli JSON.SET lab:json:ex2 '$.stock' 8 NX
redis-cli JSON.SET lab:json:ex2 '$.stock' 8 XX
redis-cli JSON.SET lab:json:ex2 '$.stock' '"8"'
redis-cli JSON.NUMINCRBY lab:json:ex2 '$.stock' -1
```

**Solution:** `NX` does not write because the field already exists; `XX` updates it to `8`. Next, `SET` writes string `"8"`, causing `NUMINCRBY` to have no valid numeric match. Never treat a string that looks like a number as a JSON number.

### Exercise 3 — Appending, Inserting, and Trimming Arrays

```bash
redis-cli JSON.SET lab:json:ex3 '$' '{"tags":["red","blue"]}'
redis-cli JSON.ARRAPPEND lab:json:ex3 '$.tags' '"green"'
redis-cli JSON.ARRINSERT lab:json:ex3 '$.tags' 1 '"yellow"'
redis-cli JSON.ARRTRIM lab:json:ex3 '$.tags' 1 2
redis-cli JSON.GET lab:json:ex3 '$.tags'
```

**Solution:** after append: `["red","blue","green"]`; after insert: `["red","yellow","blue","green"]`; after trim keeping indexes 1..2: `["yellow","blue"]`. The stop index in `ARRTRIM` is inclusive.

### Exercise 4 — ARRPOP and JSON Null Elements

```bash
redis-cli JSON.SET lab:json:ex4 '$' '{"values":[1,null,3]}'
redis-cli JSON.ARRPOP lab:json:ex4 '$.values' 1
redis-cli JSON.GET lab:json:ex4 '$.values'
redis-cli JSON.ARRPOP lab:json:ex4 '$.values'
```

**Task:** distinguish popping a JSON null element from popping an empty array with no items left; inspect exact RESP/JSON payloads before mapping to Java `null`. After popping index 1, the array holds `[1,3]`; the next default pop returns `3`.

### Exercise 5 — MERGE Differs From SET

```bash
redis-cli JSON.SET lab:json:ex5 '$' '{"contact":{"email":"a@test.local","phone":"123"},"tags":["a","b"]}'
redis-cli JSON.MERGE lab:json:ex5 '$' '{"contact":{"email":"b@test.local"},"tags":["c"]}'
redis-cli JSON.GET lab:json:ex5 '$'
redis-cli JSON.MERGE lab:json:ex5 '$' '{"contact":{"phone":null}}'
redis-cli JSON.GET lab:json:ex5 '$'
```

**Solution:** the first merge retains `contact.phone`, updates `email`, and **replaces** the `tags` array with `["c"]`. The second merge deletes the `phone` property. If an explicit `phone:null` is desired, use `JSON.SET '$.contact.phone' null`.

### Exercise 6 — Counting Multiple Locations via JSONPath

```bash
redis-cli JSON.SET lab:json:ex6 '$' '{"items":[{"qty":1},{"qty":3},{"qty":"unknown"}]}'
redis-cli JSON.NUMINCRBY lab:json:ex6 '$.items[*].qty' 2
redis-cli JSON.GET lab:json:ex6 '$.items[*].qty'
```

**Solution:** the two numeric `qty` values become 3 and 5; the string `"unknown"` remains unchanged. Analyze the multi-match result array and why you must not assume every entry is numeric.

### Exercise 7 — Lost Update Between Two Java Workers

Two workers both `JSON.GET` a document with `stock=10`; one worker decrements stock to 9 while the other changes `name`. Both write back the entire document at root.

**Task:** construct an execution schedule that loses `stock=9`; fix the design using `JSON.NUMINCRBY '$.stock' -1` and `JSON.SET '$.name' '"new"'`. Then explain why the new design is still **insufficient** if non-negative stock must be enforced.

### Exercise 8 — Designing a Schema-Backed PATCH API

Design an HTTP PATCH endpoint for products supporting three operations: rename, add tag, and update contact object. Rules:

- Allow only approved paths; never accept raw JSONPath from clients.
- `name` must be a non-empty JSON string within length bounds.
- `tags` has at most 20 elements; avoid duplicate appends if required by business rules.
- Patching `contact.phone:null` means **delete field** per RFC7396; if actual JSON null is needed, use a distinct operation.
- Every request has an idempotency key, validation, and a retry policy.

**Open problem:** if a tag must be appended only when absent and while the array is not full, what race condition exists in running `ARRINDEX` followed by `ARRAPPEND` as two commands? How should an atomic check-and-write be designed?

## 18. Self-Check Questions

1. How does a Redis String holding JSON text differ from a RedisJSON document?
2. Why can `JSON.SET key '$' value` create a document on a missing key while writing `$.x` usually cannot?
3. Does `JSON.SET ... NX` check the Redis key or the JSON path?
4. What is the difference between root `$` and `.` when used with `JSON.GET`?
5. Why does `JSON.STRAPPEND` require a valid JSON string literal as its argument?
6. How does appending `" Redis"` to `"Xin chao"` differ from using `JSON.SET` with the new string?
7. Why does `JSON.NUMINCRBY` prevent lost updates yet fail to prevent negative stock?
8. When JSONPath has multiple matches and one match is not a number, can the other matches still be updated?
9. How does `JSON.NUMMULTBY` differ from `JSON.NUMINCRBY`?
10. Why shouldn't floating-point multiplication be used directly for monetary accounting?
11. How does `JSON.ARRAPPEND '$.tags' '"x"'` differ from `JSON.ARRAPPEND '$.tags' '["x"]'`?
12. Does `JSON.ARRINSERT` insert before or after the given index?
13. By default, does `JSON.ARRPOP` remove the first or last element?
14. Is the stop index of `JSON.ARRTRIM` inclusive?
15. How does `JSON.SET '$.obj' '{"a":1}'` differ from `JSON.MERGE '$.obj' '{"a":1}'` regarding preserving old fields?
16. In JSON Merge Patch, what does a property with value `null` mean?
17. How does `JSON.DEL '$.x'` differ from `JSON.SET '$.x' null`?
18. What does `JSON.CLEAR` do on an object/array and how does it differ from deleting the whole document?
19. Why can retrying `JSON.NUMINCRBY` or `JSON.ARRAPPEND` after a socket timeout double-apply?
20. Does a JSON document's TTL automatically expire individual array items independently?
21. Can a single RedisJSON key spread its properties across multiple Redis Cluster primaries?
22. Why is letting clients pass raw JSONPath into write commands risky?
23. When should a large array be moved out to Streams or Lists?
24. Why is schema versioning needed when multiple Java services update JSON documents concurrently?

## 19. Pre-Deployment Checklist

| Item | Verification |
|---|---|
| **Redis server** | Has RedisJSON, right version, and ACL permissions |
| **Data type** | Key is a JSON document, not a String containing JSON text |
| **JSONPath** | Intentional use of `$` vs. legacy `.`; wildcard writes restricted |
| **Input** | Valid JSON, proper string quoting, numeric and Unicode validation |
| **Update command** | Proper semantics for SET/STRAPPEND/NUMINCRBY/NUMMULTBY/ARR*/MERGE |
| **Missing path** | Distinguishes JSON null, missing path, missing key, and type mismatch |
| **Merge patch** | Null deletes properties; arrays are replaced, not appended |
| **Atomicity** | Single-command atomicity vs. multi-command GET–SET; multi-field rules share conditions |
| **Retries** | Idempotency/dedup for arithmetic, append, pop |
| **TTL** | Document-level expiry; updates do not auto-reset TTL |
| **Performance** | Limits on arrays/strings/objects; avoid broad JSONPath/hot keys |
| **Java mapping** | Parses JSON-encoded strings vs. RESP arrays by command/client |
| **Cluster** | One document belongs to one slot; multi-key operations designed explicitly |
| **Operations** | Metrics for latency, memory, path/type errors, backup/replication |
| **Security** | ACL/TLS, path allowlist, schema validation, no PII in logs |

## 20. Summary

| Need | Command/approach | Key thing to remember |
|---|---|---|
| Replace whole or partial value | `JSON.SET` | Pick exact path; SET on object can drop old fields |
| Set only if path missing/present | `JSON.SET ... NX/XX` | Path-level condition, not value CAS |
| Append string | `JSON.STRAPPEND` | Argument must be a JSON string literal |
| Add/subtract number | `JSON.NUMINCRBY` | Does not enforce non-negative stock |
| Multiply number | `JSON.NUMMULTBY` | Watch floating-point precision and range |
| Append to array | `JSON.ARRAPPEND` | Appends JSON values, no auto-dedup |
| Insert into array | `JSON.ARRINSERT` | Inserts before index; element shifting cost |
| Pop and remove element | `JSON.ARRPOP` | Defaults to last element; no ACK |
| Trim array slice | `JSON.ARRTRIM` | Inclusive stop index; outside elements deleted |
| Merge objects | `JSON.MERGE` | RFC7396: null deletes property, arrays replaced |
| Delete field | `JSON.DEL` | Different from setting JSON null |
| Empty array/object | `JSON.CLEAR` | Different from deleting the document |
| Inspect type/size | `JSON.TYPE/ARRLEN/OBJLEN` | Does not replace schema and validation |

**Conclusion:** RedisJSON enables updating **strings, numbers, arrays, and objects** at targeted paths without downloading and rewriting the entire document. Effectiveness and correctness depend on choosing the right command, understanding JSONPath and response shapes, handling missing paths vs. JSON null, preventing duplicate retries, and preserving business invariants. In Java, wrap commands in a validating adapter, benchmark on realistic workloads, and offload critical durable data to a store with appropriate guarantees when required.

### Official References

- [RedisJSON data type](https://redis.io/docs/latest/develop/data-types/json/) — JSON model and access examples.
- [JSON.SET](https://redis.io/docs/latest/commands/json.set/) and [JSON.GET](https://redis.io/docs/latest/commands/json.get/) — creating, replacing, and reading by path.
- [JSON.STRAPPEND](https://redis.io/docs/latest/commands/json.strappend/) — appending JSON strings.
- [JSON.NUMINCRBY](https://redis.io/docs/latest/commands/json.numincrby/) and [JSON.NUMMULTBY](https://redis.io/docs/latest/commands/json.nummultby/) — arithmetic inside documents.
- [JSON.ARRAPPEND](https://redis.io/docs/latest/commands/json.arrappend/), [JSON.ARRINSERT](https://redis.io/docs/latest/commands/json.arrinsert/), [JSON.ARRPOP](https://redis.io/docs/latest/commands/json.arrpop/), and [JSON.ARRTRIM](https://redis.io/docs/latest/commands/json.arrtrim/) — array operations.
- [JSON.MERGE](https://redis.io/docs/latest/commands/json.merge/) — JSON Merge Patch per RFC7396.
- [JSON.DEL](https://redis.io/docs/latest/commands/json.del/), [JSON.CLEAR](https://redis.io/docs/latest/commands/json.clear/), [JSON.TYPE](https://redis.io/docs/latest/commands/json.type/) — deleting, clearing, and type checking.
- [RFC 7396](https://www.rfc-editor.org/rfc/rfc7396) — JSON Merge Patch semantics.
