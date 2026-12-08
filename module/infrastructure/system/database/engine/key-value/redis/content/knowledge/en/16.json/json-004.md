# JSON.SET, JSON.GET, and JSON.DEL

## 1. Why Store JSON in Redis?

Redis is commonly known as a key–value system with String, Hash, List, Set, Sorted Set, and Streams. In Java applications, many business objects have a **nested** structure: user profiles with addresses, orders with item lists, UI configurations with option groups. Converting the whole object into a JSON String with `SET` is simple, but when modifying just one small field, the application typically must `GET` the entire string, parse the JSON, and then `SET` everything back.

When Redis has **RedisJSON** capabilities, data can be stored as a **structured JSON document**, supporting path-based operations:

- `JSON.SET`: create or update a JSON value at a specified path.
- `JSON.GET`: read the whole document or one/several parts by path.
- `JSON.DEL`: delete the document or delete elements/fields matching a path.

Example of a profile document:

~~~json
{
  "id": 42,
  "name": "An",
  "address": {
    "city": "Da Nang",
    "country": "VN"
  },
  "skills": ["java", "redis"],
  "visits": 10
}
~~~

The application can fetch only `address.city` or replace `visits` without having to transfer the entire JSON over the network for every operation.

**Important boundary:** `JSON.SET`, `JSON.GET`, and `JSON.DEL` **are not commands on ordinary core-Redis JSON Strings**. They require Redis to support the JSON document type, such as a Redis Stack/RedisJSON environment or a Redis release with compatible built-in JSON features. Never assume that every Redis server with `GET`/`SET` commands supports `JSON.*`.

In the Redis learning module, this lesson belongs to the **JSON** chapter and focuses on these three foundational commands; other commands such as `JSON.NUMINCRBY`, `JSON.ARRAPPEND`, and `JSON.MERGE` are introduced only where they help avoid misusing the three primary commands.

### Learning Objectives

After this lesson, learners can:

1. Distinguish a Redis String containing JSON text from a RedisJSON document queryable by path.
2. Create and update documents using `JSON.SET` with the `$` path and subpaths.
3. Read `JSON.GET` results accurately, especially the difference between JSONPath `$` and legacy `.` path syntax.
4. Safely delete a field, an array element, or the entire document using `JSON.DEL`.
5. Understand return values, nonexistent paths, `NX`/`XX`, type errors, and effects on TTL.
6. Design Java operations, concurrent update conditions, ACLs, and performance guardrails for JSON in Redis.

## 2. Confirming That Redis Supports JSON

Before running examples, connect to a **test instance** with JSON enabled:

~~~bash
redis-cli -h 127.0.0.1 -p 6379
~~~

In interactive mode:

~~~redis
PING
# PONG

COMMAND INFO JSON.SET
~~~

If the server supports it and the user has permission to inspect command metadata, Redis returns metadata for `JSON.SET`. If unsupported, the result may indicate the command does not exist, or running `JSON.SET` will produce an `unknown command` error. On Redis with traditional modules, `MODULE LIST` can help confirm the module is loaded; on Redis releases with built-in JSON, **do not rely solely on MODULE LIST** to determine whether the command is supported.

The `redis-cli` examples below assume:

- The server provides `JSON.SET`, `JSON.GET`, and `JSON.DEL`.
- The Redis user has permission to run these commands on `lab:json:*` keys.
- Test data uses the `lab:json:` prefix to avoid touching production keys.
- No credentials are needed in the examples; in real deployments, configure ACL/TLS appropriately.

### A Regular JSON String Is Not the Same as RedisJSON

~~~redis
SET lab:json:as-string "{\"id\":42,\"name\":\"An\"}"
GET lab:json:as-string
# "{\"id\":42,\"name\":\"An\"}" at the response string layer
~~~

This is still the **String** type:

~~~redis
TYPE lab:json:as-string
# string
~~~

Redis does not automatically turn this key into RedisJSON simply because the value starts with `{`. Attempting `JSON.GET lab:json:as-string` can return a type error, and running `GET` on a RedisJSON key is also not the proper way to read that document type. Use a dedicated namespace for JSON to avoid two application versions writing the same key name in two different formats.

## 3. JSON Paths: What Do `$` and `.` Mean?

The three commands in this lesson use a **path** to target a location within a JSON document. Distinguish two syntax families:

| Style | Example | Meaning |
|---|---|---|
| Modern JSONPath | `$` | Root JSON document |
| Modern JSONPath | `$.name` | Field `name` at root |
| Modern JSONPath | `$.address.city` | Field `city` inside `address` |
| Modern JSONPath | `$.skills[0]` | First element of the `skills` array |
| Modern JSONPath | `$.skills[*]` | Elements of the `skills` array |
| Legacy path | `.` | Root document |
| Legacy path | `.name` | Field `name` at root |
| Legacy path | `.address.city` | Subfield in legacy syntax |

**Recommendation:** for new applications, consistently use JSONPath starting with `$`. Certain capabilities and the **response shape** of `$`-prefixed paths differ from `.`-prefixed paths; this is especially important when parsing responses in Java.

### JSONPath Can Match Multiple Locations

Example document:

~~~json
{
  "items": [
    {"sku": "A", "price": 100},
    {"sku": "B", "price": 200}
  ]
}
~~~

The path `$.items[0].price` selects one price, whereas `$.items[*].price` can select multiple prices. When using wildcards, understand that a single call can read or affect **multiple locations** rather than just one field.

### Never Concatenate Untrusted Input Into Arbitrary Paths

A path containing wildcards, array indexes, or recursive descent has a vastly different scope from a plain field name. If an API accepts a path from users, do not let them freely submit `$` or `$..*` and perform writes/deletes on unauthorized data; **allowlist valid cases** or map input to application-controlled paths.

## 4. JSON.SET: Syntax and How to Create a Document

Syntax:

~~~text
JSON.SET key path value [NX | XX]
~~~

Where:

- `key`: Redis key holding the JSON document.
- `path`: location to create or update, typically `$` for the whole document.
- `value`: **valid JSON value** sent as a command argument.
- `NX` / `XX`: conditions to prevent unintended updates depending on the target location's existence.

Create a JSON document at root:

~~~redis
JSON.SET lab:json:profile:42 $ '{"id":42,"name":"An","visits":10,"active":true,"address":{"city":"Da Nang","country":"VN"},"skills":["java","redis"]}'
# OK
~~~

**Syntax note when using redis-cli:** the outer single quotes allow the CLI to pass the entire JSON object as **a single argument**; the JSON inside uses standard double quotes. When calling from Java, pass a valid JSON string through the client without including shell quotes as part of the data.

When `JSON.SET` successfully creates a new key at root, the key takes the JSON document type of the JSON-capable Redis environment. It does **not** become a String merely because the data can be serialized as JSON text.

### Several Valid JSON Forms

~~~redis
JSON.SET lab:json:scalar:number $ 42
JSON.SET lab:json:scalar:bool $ true
JSON.SET lab:json:scalar:null $ null
JSON.SET lab:json:array $ '[1,2,3]'
JSON.SET lab:json:object $ '{"status":"draft"}'
~~~

The JSON root **does not have to be an object**; RedisJSON can store a JSON number, boolean, null, String, array, or object. Pick a clear root schema so clients are not surprised when reading back or updating a subpath.

### JSON Strings Require JSON Quotes

To store the string `hello` as the root JSON value, the value argument must be a JSON string:

~~~redis
JSON.SET lab:json:scalar:text $ '"hello"'
~~~

Sending `hello` without JSON quotes is **not** a valid JSON value. Do not confuse shell quoting used to group an argument with the double quotes JSON requires to represent a String type.

## 5. JSON.SET Updates a Single Field Instead of the Whole Object

After creating `lab:json:profile:42`, update the name:

~~~redis
JSON.SET lab:json:profile:42 $.name '"Binh"'
# OK

JSON.GET lab:json:profile:42 $.name
# ["Binh"] (JSON serialized as a response string)
~~~

Change the city inside a nested object:

~~~redis
JSON.SET lab:json:profile:42 $.address.city '"Ha Noi"'
# OK
~~~

Set a numeric value:

~~~redis
JSON.SET lab:json:profile:42 $.visits 11
# OK
~~~

Set a boolean:

~~~redis
JSON.SET lab:json:profile:42 $.active false
# OK
~~~

Replace an existing field with a new object:

~~~redis
JSON.SET lab:json:profile:42 $.address '{"city":"Hue","country":"VN"}'
# OK
~~~

Writing via `JSON.SET` at a **subpath** lets Redis handle the JSON structure server-side; the Java client does not need to download and resend every unrelated field.

### Updating a Field Does Not Merge the Whole Document

~~~redis
JSON.SET lab:json:profile:42 $.address '{"city":"Hue"}'
~~~

The command above **replaces the entire value at `$.address`** with a new object containing only `city`. It **does not automatically keep** the previous `country` field. If you only want to change the city while keeping `country`, write specifically to `$.address.city` or use an appropriately defined merge mechanism.

This is a notable data bug: seeing a `JSON.SET` update on an object and assuming Redis will automatically merge old and new fields, whereas **set** means replacing the value at the path.

## 6. Creating New Fields and Parent Path Limitations

Suppose the `address` object already exists in the document. The application can add a new property under that object by path:

~~~redis
JSON.SET lab:json:profile:42 $.address.postalCode '"700000"'
# OK on servers supporting the corresponding path when the parent already exists
~~~

However, if the document does not yet have `settings`, sending:

~~~redis
JSON.SET lab:json:profile:42 $.settings.theme '"dark"'
~~~

does not mean Redis will automatically build the entire `settings` branch via implicit intermediate operations. In standard path operations, **the parent path must be valid and assignable**; otherwise, the command may not apply or may return an error depending on semantics/path/server.

A safe approach for an application-controlled document:

~~~redis
JSON.SET lab:json:profile:42 $.settings '{"theme":"dark"}'
JSON.SET lab:json:profile:42 $.settings.theme '"light"'
~~~

If multiple branches must be initialized while guaranteeing atomicity with other data, consider creating the entire object at root at once or wrapping operations with explicit policies inside a compatible transaction/script.

### New Fields Must Match Types

If `$.address` is currently a String instead of an object, `$.address.postalCode` is no longer a place where a child field can be assigned. RedisJSON will not replace every String with an object simply because a command tries to access deeper paths. Define schemas and handle data version transitions rather than attempting to “auto-fix” mistyped objects by deleting whole keys.

## 7. JSON.SET with NX and XX

Two options express **conditional value setting**:

- `NX`: write only if the selected location **does not exist** under the command/path rules.
- `XX`: write only if the selected location **already exists**.

Clearest example at root:

~~~redis
JSON.SET lab:json:nx-demo $ '{"state":"new"}' NX
# OK when key does not exist

JSON.SET lab:json:nx-demo $ '{"state":"overwritten"}' NX
# (nil) when root already exists so NX does not apply

JSON.SET lab:json:nx-demo $ '{"state":"updated"}' XX
# OK when root already exists
~~~

With a nonexistent key:

~~~redis
JSON.SET lab:json:xx-missing $ '{"state":"new"}' XX
# (nil) - no root exists to update
~~~

For subpaths, `NX`/`XX` must also be understood in terms of the existence of the selected location and current JSONPath semantics. Do not assume paths that can match multiple nodes are evaluated as a simple boolean. When business logic depends on detailed outcomes for wildcards or new fields, test directly on the target Redis version.

### Distinguishing JSON.SET NX from SET NX

~~~redis
SET cache:item:42 "value" NX EX 60
~~~

This is a Redis String command, which has an option to set expiration at the same time. `JSON.SET key $ value NX` operates on a **JSON document**; it **does not share the `EX/PX` option set** of `SET`. Do not append `EX 60` to `JSON.SET` expecting Redis to treat it as String TTL.

### NX/XX Do Not Replace Business Conditions

A key may exist while holding an old version:

~~~json
{"status":"pending","version":3}
~~~

`JSON.SET key $.status '"approved"' XX` only knows the `status` path exists; it **does not** verify that `version=3` or that the current status is `pending`. Conditional updates based on values require an atomic operation that checks and writes against the version/state.

## 8. JSON.GET: Reading the Whole Document

Basic syntax:

~~~text
JSON.GET key [path ...]
~~~

The command also has JSON formatting options like `INDENT`, `NEWLINE`, and `SPACE` in supported versions; when human-readable formatting is unnecessary, keep responses compact.

Read the newly created document:

~~~redis
JSON.GET lab:json:profile:42
~~~

The result is **a response value containing serialized JSON**, for example:

~~~json
{"id":42,"name":"Binh","visits":11,"active":false,"address":{"city":"Hue"},"skills":["java","redis"],"settings":{"theme":"light"}}
~~~

Formatting, field order, and how the CLI displays outer quotes should not be treated as a business contract. The Java client should **parse the JSON** to access attributes instead of comparing raw output strings.

### When the Key Does Not Exist

~~~redis
JSON.GET lab:json:does-not-exist
# (nil)
~~~

A nil reply for a **missing key** must be distinguished from a JSON document whose root value is **null**:

~~~redis
JSON.SET lab:json:root-null $ null
JSON.GET lab:json:root-null
# "null" as serialized JSON, not a missing key
~~~

In Java, “Redis returned no value” and “Redis returned JSON literal `null`” require two separate handling branches.

## 9. JSON.GET by Path: `$` Results Are Usually Arrays

Read a field with JSONPath:

~~~redis
JSON.GET lab:json:profile:42 $.name
# ["Binh"]

JSON.GET lab:json:profile:42 $.skills
# [["java","redis"]]

JSON.GET lab:json:profile:42 $.skills[0]
# ["java"]
~~~

The examples show **serialized JSON content**. The outer brackets illustrate an important JSONPath rule: **results of `$`-prefixed paths are an array of matching values**, even when only one location matches.

Suppose `skills` is the array `["java","redis"]`:

| Command | Meaning of result |
|---|---|
| `JSON.GET key` | Entire document as JSON |
| `JSON.GET key $` | JSON array containing the root document |
| `JSON.GET key $.skills` | Array with **one element**, where that element is the `skills` array |
| `JSON.GET key $.skills[0]` | Array with one element: the string `"java"` |
| `JSON.GET key $.skills[*]` | Array containing the values of each `skills` element |

For wildcards:

~~~redis
JSON.GET lab:json:profile:42 $.skills[*]
# ["java","redis"]
~~~

Never blindly grab `result[0]` for every path: wildcards or recursive queries can return **multiple matches**. The application must know whether a given path's contract returns one or multiple values.

## 10. Legacy `.` Paths and Result Shapes That Differ From JSONPath

On RedisJSON versions supporting legacy syntax:

~~~redis
JSON.GET lab:json:profile:42 .name
# "Binh" (serialized JSON scalar)

JSON.GET lab:json:profile:42 .skills
# ["java","redis"] (the actual skills array)
~~~

Compare:

~~~text
JSON.GET key .name    -> JSON scalar: "Binh"
JSON.GET key $.name   -> JSON array:  ["Binh"]
~~~

This is a common reason Java code reading `.name` breaks with deserialization errors when switched to `$.name`: the response is no longer a scalar, but **an array containing a scalar**.

**Implementation recommendation:** pick one path family consistently across the codebase, document response-shape rules in the data-access layer, add tests for root/field/array/missing paths, and avoid mixing both syntaxes unintentionally.

### JSON.GET Multiple Paths in the Same Command

~~~redis
JSON.GET lab:json:profile:42 $.name $.visits
~~~

With multiple paths, the response is a **JSON object mapping each path expression to that path's result** (typically match arrays when using JSONPath), structurally like:

~~~json
{
  "$.name": ["Binh"],
  "$.visits": [11]
}
~~~

Do not interpret this as two independent Redis replies; it is a single JSON value returned for the entire command. Limit the number of requested paths to reduce payload size and parsing complexity.

## 11. Distinguishing Missing Key vs. Missing Path in JSON.GET

Two cases:

~~~redis
JSON.GET lab:json:missing $.name
# (nil) if the key does not exist

JSON.GET lab:json:profile:42 $.notAField
# [] if the key exists but JSONPath matches no value
~~~

With **`$...` JSONPath**, no matches is typically represented by an **empty JSON array**. With **legacy paths**, how non-matching paths are reported may differ; the application should not treat these responses as equivalent using simple empty-string checks.

When building an API:

- A missing key may correspond to a **cache miss** or a resource absent from Redis.
- A missing field may be an **optional value**, a **schema error**, or a sign of unmigrated legacy data.
- A field containing JSON literal `null` may be a valid value distinct from a **nonexistent field**.
- A `[]` response from a wildcard JSONPath may mean no matching members were found, not necessarily that the underlying array is empty.

Do not over-infer from a response without knowing the selected path and schema.

## 12. JSON.DEL: Deleting Fields, Array Elements, or Root

Syntax:

~~~text
JSON.DEL key [path]
~~~

`path` is optional; if omitted, the command targets the **root** of the document. When a subpath is given, Redis deletes locations matching the specified expression.

Example deleting a small property:

~~~redis
JSON.SET lab:json:delete-demo $ '{"id":42,"profile":{"name":"An","nickname":"anna"},"skills":["java","redis","sql"]}'

JSON.DEL lab:json:delete-demo $.profile.nickname
# (integer) 1

JSON.GET lab:json:delete-demo $.profile
# [{"name":"An"}]
~~~

The document still exists; only the `nickname` field was deleted.

### Return Value

`JSON.DEL` returns the **number of locations deleted**, typically `1` for an existing specific field, `0` when the key/path does not match, or greater than one if a JSONPath expression matches multiple locations and those locations are deleted.

Example:

~~~redis
JSON.DEL lab:json:delete-demo $.profile.nickname
# (integer) 0 - field was already deleted previously

JSON.DEL lab:json:missing $.field
# (integer) 0 - missing key
~~~

**A `0` result is not enough to conclude the reason.** Either the key does not exist or the path did not match. If you must know for certain, observe `JSON.GET`/`JSON.TYPE` before or after, keeping in mind that separate commands do not form an atomic snapshot.

## 13. JSON.DEL on Arrays: Deleting an Element Shifts Indexes

Suppose:

~~~redis
JSON.GET lab:json:delete-demo $.skills
# [["java","redis","sql"]]
~~~

Delete the second element (0-based indexing):

~~~redis
JSON.DEL lab:json:delete-demo $.skills[1]
# (integer) 1

JSON.GET lab:json:delete-demo $.skills
# [["java","sql"]]
~~~

Deleting an element from an array causes subsequent elements to **shift indexes**. After deleting index 1, `"sql"` becomes the element at index 1.

### Risk When Two Clients Modify an Array Concurrently

~~~text
Client A reads: items = [A, B, C]
Client B inserts X at front: items = [X, A, B, C]
Client A deletes $.items[1] thinking it is B
Result: A is deleted instead of B
~~~

`JSON.DEL` itself is atomic for **the path it receives at execution time**, but it does not know that Client A meant to delete the element with **business ID equal to B**. When an application needs to update an element by stable identifier, consider:

- An object keyed by ID instead of an index-dependent array.
- A separate Hash/Set/Sorted Set representing the ID collection.
- Version-checking logic and atomic updates when multiple clients exist.
- Storing arrays in JSON only when ordering and indexes truly fit the model.

Deleting multiple locations via wildcards also requires understanding match counts and how Redis applies edits; never pass wildcards from unvalidated input against an important document.

## 14. JSON.DEL at Root Can Delete the Entire Redis Key

Delete root:

~~~redis
JSON.DEL lab:json:delete-demo $
# (integer) 1 if key existed

EXISTS lab:json:delete-demo
# (integer) 0
~~~

Dangerous pitfall: **omitting the path can also delete the entire document**:

~~~redis
JSON.DEL lab:json:some-document
~~~

In code, a null/empty `path` variable must never silently cause the application to send a pathless command when business logic only permits deleting a single field. Require an explicit path when executing a field-deletion API and reject values like `$` if the user lacks permission to delete the entire document.

### Comparing JSON.DEL and DEL

| Command | Effect |
|---|---|
| `JSON.DEL key $.profile.nickname` | Deletes a specific JSON field if present |
| `JSON.DEL key $.skills[0]` | Deletes an array element at its current position |
| `JSON.DEL key $` | Deletes the root JSON document, resulting in the key no longer existing |
| `JSON.DEL key` | Defaults to deleting the root JSON document |
| `DEL key` | Deletes the entire Redis key regardless of data type |
| `UNLINK key` | Removes the key name from the keyspace and can reclaim memory asynchronously |

`DEL` and `UNLINK` do not allow selecting paths inside JSON. They also apply to other Redis data types, so **do not use them in place of subpath `JSON.DEL`** when the goal is only deleting one property.

## 15. JSON.SET, JSON.GET, and JSON.DEL Across a Complete Lifecycle

Conceptual state diagram:

~~~mermaid
flowchart LR
    A["Key does not exist"] -->|"JSON.SET key $ object"| B["JSON document exists"]
    B -->|"JSON.SET key $.field value"| C["Field updated"]
    C -->|"JSON.GET key $.field"| C
    C -->|"JSON.DEL key $.field"| D["Document remains, field removed"]
    D -->|"JSON.DEL key $"| E["Key does not exist"]
    B -->|"JSON.DEL key $"| E
~~~

Repeatable practice on a lab key:

~~~redis
JSON.SET lab:json:lifecycle $ '{"id":101,"status":"draft","meta":{"source":"web"}}'
# OK

JSON.GET lab:json:lifecycle $.status
# ["draft"]

JSON.SET lab:json:lifecycle $.status '"published"'
# OK

JSON.GET lab:json:lifecycle $.status
# ["published"]

JSON.DEL lab:json:lifecycle $.meta.source
# (integer) 1

JSON.GET lab:json:lifecycle $.meta
# [{}]

JSON.DEL lab:json:lifecycle $
# (integer) 1

JSON.GET lab:json:lifecycle
# (nil)
~~~

The JSONPath examples in this lesson depict JSON content after serialization; `redis-cli` may display extra quotes/escapes at the Redis reply layer. When automating tests, parse the JSON rather than comparing CLI formatting decorations.

## 16. Result Table and Errors to Distinguish

| Operation | Normal case | Case requiring handling |
|---|---|---|
| `JSON.SET key $ value` | `OK` when root write succeeds | Invalid JSON, wrong key type, invalid path, or missing permission |
| `JSON.SET ... NX` | `OK` when condition holds | Nil when condition does not hold |
| `JSON.SET ... XX` | `OK` when condition holds | Nil when condition does not hold |
| `JSON.GET key` | Response string containing JSON | Nil if key does not exist |
| `JSON.GET key $.field` | Array of matching values | Typically `[]` if JSONPath does not match |
| `JSON.DEL key $.field` | Number of locations deleted, usually `1` | `0` if no match |
| `JSON.DEL key $` | `1` when deleting an existing root | `0` if no root existed to delete |

Distinguish **valid replies where a condition was not met** from **Redis errors**. For example, `JSON.SET ... NX` returning nil is not the same as a `NOPERM` error. Similarly, a non-matching JSON path differs from a JSON literal `null` value.

## 17. TTL of the Entire JSON Document

Redis manages expiration at the **key** level. When using RedisJSON:

~~~redis
JSON.SET lab:json:session:42 $ '{"userId":42,"state":"active"}'
EXPIRE lab:json:session:42 900
TTL lab:json:session:42
# Approximately 900 seconds
~~~

TTL applies to the **entire JSON key**, not individual fields like `userId` or `state`. When the key expires, the JSON document can no longer be read via `JSON.GET`.

### JSON.SET Does Not Have EX Like SET

With String:

~~~redis
SET cache:user:42 '{"id":42}' EX 300
~~~

the `SET` command can create the String and TTL in one shot. With JSON, do not write:

~~~text
JSON.SET cache:user:42 $ '{"id":42}' EX 300   <-- not valid JSON.SET syntax
~~~

Use `JSON.SET` followed by `EXPIRE`, or design a transaction/script when both must execute together as a unit.

~~~redis
MULTI
JSON.SET lab:json:cache:42 $ '{"id":42,"state":"cached"}'
EXPIRE lab:json:cache:42 300
EXEC
~~~

Note: a Redis transaction guarantees that commands inside `EXEC` run sequentially without interleaving, **but does not automatically roll back** prior changes if one command encounters an error during execution. Check the result of each command in the `EXEC` reply. In critical applications, validate payloads, data types, and parameters before updating.

### Does Modifying a Child JSON Value Lose TTL?

Updating a location within the same existing JSON document typically **does not automatically refresh or remove the expiration** of the existing key. Therefore:

~~~redis
JSON.SET lab:json:session:42 $.state '"idle"'
TTL lab:json:session:42
# Still the remaining TTL, if the key has not expired
~~~

If business requirements call for a **sliding session**, field updates and TTL renewal must be designed explicitly. If a key is deleted and recreated with a root `JSON.SET`, the new key does not automatically inherit the old TTL; the expiration policy must be applied again.

Do not assume “just editing a JSON field” means TTL automatically extends on every user action.

## 18. Atomicity and Lost-Update Risks

A single `JSON.SET` command is processed atomically on the server by Redis. However, a **JSON.GET → modify in Java → JSON.SET** sequence spanning multiple commands still has a race condition:

~~~text
Initial: {"visits":10,"name":"An"}

Client A: JSON.GET key -> visits 10, name An
Client B: JSON.SET key $.name '"Binh"'
Client A: JSON.SET key $ '{"visits":11,"name":"An"}'

Result: B's name change is lost
~~~

If you only want to update `visits`, do not overwrite the root using a stale snapshot. You can use the JSON numeric command:

~~~redis
JSON.NUMINCRBY lab:json:profile:42 $.visits 1
~~~

This command performs the path increment server-side in Redis instead of downloading and rewriting the entire object. However, it still does not automatically enforce business limits (e.g., visits not exceeding a quota) or update external systems outside Redis.

### Check-Then-Set Still Races

~~~text
Client A: JSON.GET key $.status -> ["pending"]
Client B: JSON.SET key $.status '"cancelled"'
Client A: JSON.SET key $.status '"approved"'
~~~

Client A can write `approved` after B already cancelled, even though A previously intended to approve only if the status was still `pending`. You need an **atomic conditional operation**: for instance, `WATCH` + `MULTI/EXEC` with retries, or a Lua script/Redis Function that checks the field and writes in one execution, depending on server version and constraints.

`JSON.SET ... XX` does not solve this case because the `status` field exists in both the `pending` and `cancelled` states.

## 19. When to Use JSON.SET vs. Specialized JSON Commands?

| Need | Appropriate command | Why |
|---|---|---|
| Create the entire document | `JSON.SET key $ value` | Sets the root |
| Replace a specific scalar | `JSON.SET key $.field value` | Avoids rewriting other fields |
| Replace a complete nested object | `JSON.SET key $.address object` | Replaces **the entire sub-object** |
| Read a single field | `JSON.GET key $.field` | Smaller response than the whole document |
| Delete a field | `JSON.DEL key $.field` | Does not delete the whole document |
| Delete the entire document | `JSON.DEL key $` or `DEL key` | Deletes the key |
| Increment a JSON number | `JSON.NUMINCRBY` | Avoids client-side read–modify–write |
| Append an element to an array | `JSON.ARRAPPEND` | Avoids `JSON.GET` + replacing root |
| Merge objects using merge rules | `JSON.MERGE` if supported | Differs from replacing the whole object with `JSON.SET` |
| Query JSON by index across keys | Search/index capability of an appropriate system | `JSON.GET` only reads a specified key |

Example adding a skill:

~~~redis
JSON.ARRAPPEND lab:json:profile:42 $.skills '"docker"'
~~~

This command manipulates the array directly. If there is no JSON array at the path or the schema is wrong, handle the error/mismatch per command semantics; do not arbitrarily convert another type into an array.

**Not every JSON command appears in every Redis release with JSON.** Verify version/client support when using advanced commands. This lesson focuses on the three assigned foundational commands; additional commands are noted only to help pick the right operation.

## 20. JSON Does Not Replace Application Schema Validation

RedisJSON enforces valid JSON syntax, but a payload being valid JSON **does not mean** it complies with the business schema.

Example:

~~~json
{"id": "42", "visits": -99, "active": "yes"}
~~~

This may be valid JSON, yet the application expects:

~~~json
{"id": 42, "visits": 0, "active": true}
~~~

Differences:

- `id` is a String instead of a number.
- `visits` is negative even though business logic rejects negative counts.
- `active` is a String instead of a boolean.

When writing documents:

1. Define the schema and schema version.
2. Validate required fields and JSON types.
3. Validate numeric bounds, string/array lengths, field counts, and total size.
4. Reject unexpected fields if they pose risks.
5. Plan migrations when renaming fields or changing nested structures.
6. Distinguish JSON literal `null`, missing fields, and missing keys.

You can include `schemaVersion` inside the object to support multiple client versions reading the data concurrently:

~~~redis
JSON.SET lab:json:versioned $ '{"schemaVersion":1,"id":42,"state":"active"}'
~~~

However, a `schemaVersion` field by itself does not stop legacy applications from overwriting newer-version data. You still need write-path controls, version conditions, or supervised migrations.

## 21. Performance: Path-Based JSON.GET Is Not Free

One reason to use RedisJSON is reading/updating **part of a document**. However, actual cost depends on:

- Size and depth of objects/arrays.
- Whether the chosen path is a specific path or wildcard/recursive.
- Number of nodes matching the path and total response bytes.
- Cost of serializing JSON in the response.
- Redis CPU/memory, network bandwidth, and the Java client.
- Update frequency and concurrent connections.

For example, if an order document is 2 MiB:

~~~redis
JSON.GET orders:42 $
~~~

returns the entire root inside a JSONPath array, so the response is still huge. If the application only needs the status:

~~~redis
JSON.GET orders:42 $.status
~~~

the response can be much smaller. **Do not call `JSON.GET key $` before every operation just to verify data exists**; when you know the schema and key, issue the needed operation and handle errors and cache misses.

### Recursive and Wildcard JSONPath

A path like `$..price` can match prices across many deeply nested objects. Redis must find all matching locations and return the list of results. For large documents or long arrays, this query can consume significant CPU and produce a large response.

Do not allow API clients to submit arbitrary complex JSONPath expressions from untrusted requests without quotas and cost controls.

### JSON Memory Differs From Serialized String Size

RedisJSON stores the document structure in its own internal representation. A JSON document in RedisJSON has different overhead than a String containing the same JSON text; never infer that “`JSON.GET` returns 2 KiB” means Redis uses exactly 2 KiB of RAM.

Observe:

~~~redis
MEMORY USAGE lab:json:profile:42
INFO memory
~~~

On supporting versions, `JSON.DEBUG MEMORY key` can provide memory details related to the JSON document; check support, syntax, and ACLs on the actual server.

## 22. When to Choose RedisJSON, String JSON, or Hash?

| Characteristic | RedisJSON | String containing JSON | Hash |
|---|---|---|---|
| Nested data | Natural, paths to objects/arrays | Natural when serialized, but hard to edit small parts | Must flatten or split fields |
| Read one field | `JSON.GET ... $.field` | Usually `GET` then parse whole string | `HGET` |
| Edit one field | `JSON.SET path` | Usually re-serialize entire object | `HSET` |
| Replace whole object | `JSON.SET key $ value` | `SET key value` | Multiple fields/overwrite |
| Counter | `JSON.NUMINCRBY` | `INCR` if String is numeric, not a JSON object | `HINCRBY` |
| Array access | JSONPath/`JSON.ARR*` | Deserialize whole array | Not a direct array structure |
| TTL | Key-level | Key-level | Key-level |
| Depends on additional feature | **Yes** | No | No |
| Memory overhead | Depends on JSON representation | Depends on string bytes | Depends on fields/encoding |

### Practical Decision Guide

- Choose **String JSON** if objects are small, rarely change, are usually read whole, and you want to avoid JSON capability dependencies.
- Choose **Hash** if data is mostly flat, consists of independent fields, and benefits from `HINCRBY`/`HGET`.
- Choose **RedisJSON** if data is genuinely nested, path-based reads/updates bring clear value, and the environment supports it.
- Choose a **database or object storage** as the primary store if documents are huge, require transactions/complex queries, or have durability requirements beyond Redis.

RedisJSON does not solve querying by arbitrary attributes across the entire keyspace; if secondary indexes and content-based search are needed, design the appropriate index/query engine and account for maintenance costs.

## 23. Redis Cluster and Atomicity Scope

`JSON.SET`, `JSON.GET`, and `JSON.DEL` on **a single key** are routed by Redis Cluster to the node owning that key's hash slot. A single-key update command is atomic on the handling node.

If business logic needs to update **two documents** together:

~~~text
JSON.SET order:42 $.status '"paid"'
JSON.SET inventory:sku-1 $.stock 9
~~~

two independent commands are not a transaction. In Redis Cluster, multi-key transactions/scripts also require **the same hash slot**.

Hash tag example:

~~~text
order:{checkout-42}:detail
order:{checkout-42}:payment
~~~

Two keys sharing the `{checkout-42}` tag map to the same slot, enabling certain multi-key operations within Redis Cluster constraints. However, putting too many hot keys under the same tag can create a **hot shard**. And even a Redis transaction does not commit atomically with a SQL database or an external payment service.

### Replication and Persistence

A Redis primary may acknowledge a JSON command before replicas have received the change. RDB/AOF persistence and failover have their own policies; **`OK` from `JSON.SET` does not prove the write has been fsynced on every node**.

If Redis is purely a cache, handle cache misses and data reconstruction. If RedisJSON is a primary data store, define backup/restore, replication, persistence, and acceptable data-loss tolerances.

## 24. ACL, Authentication, and Protecting JSON Data

A JSON document may contain emails, phone numbers, or sensitive metadata. If an API only needs the `status` field, avoid returning the entire root JSON to the application or writing it to logs.

Measures to consider:

- Use **ACLs** and key patterns to restrict which services can operate on JSON keys.
- Restrict write/delete commands; a read-only account does not need `JSON.SET` or `JSON.DEL`.
- Enforce path controls in the application layer; Redis ACL key patterns do not automatically provide per-**JSON-field** authorization.
- Use TLS, network controls, a secret manager, and least-privilege principles.
- Do not log sensitive JSON payloads in HTTP logs or error messages.
- Validate limits on size, depth, field count, array length, and query frequency.
- Verify ownership/tenant before constructing keys and calling `JSON.DEL`.

### Common Errors

| Symptom | Possible cause | Inspection step |
|---|---|---|
| `unknown command 'JSON.SET'` | Redis does not support JSON or feature is unavailable | Check server/version, `COMMAND INFO JSON.SET` |
| `NOAUTH` | Unauthenticated connection | Configure AUTH/HELLO and secrets |
| `NOPERM` | ACL lacks command or key permission | ACL user, key pattern, least privilege |
| `WRONGTYPE` | Same key stores String/Hash instead of JSON | `TYPE key`, migration, namespace |
| JSON parse error | `value` is not valid JSON | Serialize valid JSON; check escaping |
| `JSON.SET ... NX` returns nil | Target location already exists | Read state/path or handle idempotency |
| `JSON.GET ... $.field` returns `[]` | Path has no match | Check schema, path, data version |
| `JSON.DEL` returns `0` | No matching location to delete | Distinguish missing key from missing path |
| `JSON.DEL` deletes the entire key | Passed `$` or omitted path | Control delete API and path allowlist |
| JSON field wrong after update | Overwrote parent object or client race | Target exact path; control concurrency |

Never run `FLUSHDB` or arbitrarily delete keys to fix a `WRONGTYPE` error. If keys contain authoritative data, establish a clear migration or recovery plan.

## 25. Java Lettuce: Sending RedisJSON Commands via the Redis Protocol

In Java applications, you need a client library with JSON support or support for sending **module/custom commands**. Lettuce provides a custom command mechanism via `ProtocolKeyword` and `dispatch`. The example below demonstrates the three commands on a standalone test Redis instance using keys in the `lab:json:` namespace.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import io.lettuce.core.codec.StringCodec;
import io.lettuce.core.output.IntegerOutput;
import io.lettuce.core.output.StatusOutput;
import io.lettuce.core.output.ValueOutput;
import io.lettuce.core.protocol.CommandArgs;
import io.lettuce.core.protocol.ProtocolKeyword;
import java.nio.charset.StandardCharsets;

public class RedisJsonCommandsDemo {

    enum JsonCommand implements ProtocolKeyword {
        SET("JSON.SET"), GET("JSON.GET"), DEL("JSON.DEL");

        private final byte[] keyword;
        JsonCommand(String name) {
            this.keyword = name.getBytes(StandardCharsets.US_ASCII);
        }
        @Override
        public byte[] getBytes() {
            return keyword;
        }
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            StringCodec codec = StringCodec.UTF8;
            String key = "lab:json:java:profile:42";

            // JSON.SET key $ {"id":42,"name":"An","city":"Hue"}
            String created = redis.dispatch(
                JsonCommand.SET,
                new StatusOutput<>(codec),
                new CommandArgs<>(codec)
                    .addKey(key)
                    .add("$")
                    .add("{\"id\":42,\"name\":\"An\",\"city\":\"Hue\"}")
            );
            System.out.println("Created: " + created);

            // JSON.GET key $.name  -> ["An"] (JSON serialized)
            String nameJson = redis.dispatch(
                JsonCommand.GET,
                new ValueOutput<>(codec),
                new CommandArgs<>(codec).addKey(key).add("$.name")
            );
            System.out.println("Name JSON: " + nameJson);

            // JSON.DEL key $.city -> number of deleted locations
            Long deleted = redis.dispatch(
                JsonCommand.DEL,
                new IntegerOutput<>(codec),
                new CommandArgs<>(codec).addKey(key).add("$.city")
            );
            System.out.println("Deleted fields: " + deleted);
        } finally {
            client.shutdown();
        }
    }
}
~~~

The example illustrates Lettuce's standard custom-command interface; **verify exact APIs against your project's Lettuce version** and running Redis server. When using RedisJSON heavily, a library/extension with dedicated JSON APIs or a repository layer with a unified serializer/JSON mapper can reduce JSONPath handling mistakes.

### Safeguards Needed in Java

1. Do not build JSON via string concatenation from user input; use Jackson or a proper JSON library to serialize and validate.
2. Parse `JSON.GET key $.name` as a **JSON array**; do not treat the result directly as the string `An`.
3. Handle nil replies when the key is missing and `[]` when the path does not match.
4. Never pass unvalidated paths directly from requests into `JSON.DEL`.
5. Use ACL/TLS, timeouts, bounded retries, and never hard-code passwords.
6. With Redis Cluster, connect using cluster-aware topology; multi-key transactions/scripts must obey slot constraints.
7. Never blindly retry non-idempotent or complex conditional operations after a timeout; know the final state and business rules.

## 26. Case Study: User Interface Preferences

Suppose a Java service manages UI settings:

~~~json
{
  "userId": 42,
  "preferences": {
    "theme": "dark",
    "language": "vi",
    "notifications": {
      "email": true,
      "push": false
    }
  },
  "lastUpdated": "2026-11-29T08:00:00Z"
}
~~~

### Initial String-based design

~~~text
GET ui:42:preferences
parse JSON into Java object
preferences.theme = "light"
SET ui:42:preferences newJson
~~~

Two concurrent requests following this flow can overwrite each other, even when editing two different fields. Moreover, `SET` without expiry options can wipe out the cache's prior TTL.

### RedisJSON design

~~~redis
JSON.SET lab:json:ui:42 $ '{"userId":42,"preferences":{"theme":"dark","language":"vi","notifications":{"email":true,"push":false}},"lastUpdated":"2026-11-29T08:00:00Z"}'

JSON.GET lab:json:ui:42 $.preferences.theme
# ["dark"]

JSON.SET lab:json:ui:42 $.preferences.theme '"light"'

JSON.GET lab:json:ui:42 $.preferences.notifications.email
# [true]

JSON.DEL lab:json:ui:42 $.preferences.notifications.push
# (integer) 1
~~~

Advantages: changes only one path, avoiding rewriting the entire object on small field updates. However:

- If the client needs “change theme only if version is unchanged”, standard `JSON.SET` is not enough; use CAS/transactions/scripts.
- If settings are primary data, pick appropriate storage and durability; RedisJSON may serve as cache or primary store depending on architecture.
- If `preferences.notifications` gets replaced with a scalar due to a bug, subpaths will stop working.
- When deleting a field, the API must clearly understand “reset to default” vs. “field does not exist”.
- If the UI always needs the entire `preferences` object, `JSON.GET key $.preferences` may be simple and efficient enough without splitting into dozens of requests.

## 27. Exercise 1 — Creating and Reading the Whole JSON Document

On a JSON-enabled Redis, run:

~~~redis
JSON.SET lab:json:exercise:1 $ '{"id":1,"name":"Mai","active":true,"points":15}'
JSON.GET lab:json:exercise:1
JSON.GET lab:json:exercise:1 $
~~~

**Question:** why do the two `GET` commands not necessarily share the same outermost JSON structure?

**Suggested answer:** when no path is passed, Redis returns the entire JSON document; when JSONPath `$` is passed, Redis returns a **path result array**, typically containing one root document.

## 28. Exercise 2 — Distinguishing Scalar and JSONPath Array

~~~redis
JSON.SET lab:json:exercise:2 $ '{"name":"Lan","colors":["red","blue"]}'

JSON.GET lab:json:exercise:2 .name
JSON.GET lab:json:exercise:2 $.name
JSON.GET lab:json:exercise:2 $.colors
JSON.GET lab:json:exercise:2 $.colors[*]
~~~

**Expected:**

| Path | JSON content of response |
|---|---|
| `.name` | `"Lan"` |
| `$.name` | `["Lan"]` |
| `$.colors` | `[["red","blue"]]` |
| `$.colors[*]` | `["red","blue"]` |

**Open question:** if a Java mapper currently parses the response as `String` when using `.name`, how must parsing change when switching to `$.name`?

## 29. Exercise 3 — Updating Exactly One Field

~~~redis
JSON.SET lab:json:exercise:3 $ '{"name":"An","profile":{"city":"Hue","country":"VN"}}'
JSON.SET lab:json:exercise:3 $.profile.city '"Ha Noi"'
JSON.GET lab:json:exercise:3 $.profile
~~~

**Expected:** the `profile` object has `city = "Ha Noi"` and still keeps `country = "VN"`.

Try replacing the whole object:

~~~redis
JSON.SET lab:json:exercise:3 $.profile '{"city":"Da Lat"}'
JSON.GET lab:json:exercise:3 $.profile
~~~

**Expected:** `country` disappears because the `profile` object was replaced, not merged. Explain why small field edits should target the exact path rather than overwriting the parent object.

## 30. Exercise 4 — NX, XX, and Missing Key

~~~redis
JSON.SET lab:json:exercise:4 $ '{"mode":"new"}' NX
JSON.SET lab:json:exercise:4 $ '{"mode":"other"}' NX
JSON.SET lab:json:exercise:4 $ '{"mode":"updated"}' XX
JSON.GET lab:json:exercise:4 $.mode
~~~

**Expected when the key initially does not exist:** the first returns `OK`; the second `NX` returns nil; `XX` returns `OK`; final `mode` is `updated`.

Missing key case:

~~~redis
JSON.SET lab:json:exercise:4:missing $ '{"mode":"x"}' XX
~~~

**Expected:** returns nil. `XX` does not create a new root when the key does not exist.

## 31. Exercise 5 — Deleting Fields, Array Elements, and Root

~~~redis
JSON.SET lab:json:exercise:5 $ '{"name":"An","meta":{"source":"api"},"tags":["a","b","c"]}'
JSON.DEL lab:json:exercise:5 $.meta.source
JSON.GET lab:json:exercise:5 $.meta
JSON.DEL lab:json:exercise:5 $.tags[1]
JSON.GET lab:json:exercise:5 $.tags
JSON.DEL lab:json:exercise:5 $
EXISTS lab:json:exercise:5
~~~

**Expected:** deleting `source` turns `meta` into an empty object; deleting index 1 makes `tags` `["a","c"]`; finally deleting root causes the key to no longer exist.

**Question:** why must HTTP route `DELETE /profile/{id}/field` never pass an empty path down to `JSON.DEL key`? Because it can delete **the entire document** instead of the intended field.

## 32. Exercise 6 — Missing Key, Missing Field, and Null

~~~redis
JSON.SET lab:json:exercise:6 $ '{"nickname":null,"active":false}'
JSON.GET lab:json:exercise:6 $.nickname
JSON.GET lab:json:exercise:6 $.missingField
JSON.GET lab:json:exercise:6:missing $.nickname
~~~

**Expected:**

- The `nickname` field has JSON literal `null`, so JSONPath returns `[null]`.
- Field `missingField` has no match, so it returns `[]`.
- Key `lab:json:exercise:6:missing` does not exist, so Redis returns nil.

Write Java pseudocode distinguishing all three cases so data is never silently replaced with an incorrect default value.

## 33. Exercise 7 — TTL and Field Updates

~~~redis
JSON.SET lab:json:exercise:7 $ '{"value":1,"status":"active"}'
EXPIRE lab:json:exercise:7 120
TTL lab:json:exercise:7
JSON.SET lab:json:exercise:7 $.status '"idle"'
TTL lab:json:exercise:7
~~~

**Expected:** TTL decreases over time; updating a field does not automatically reset it to 120 seconds. Explain the difference between a **fixed-expiry cache** and a **sliding-expiration session**.

Try creating a new JSON key and using:

~~~redis
MULTI
JSON.SET lab:json:exercise:7b $ '{"value":1}'
EXPIRE lab:json:exercise:7b 60
EXEC
~~~

**Question:** why is a transaction used to combine the two commands, yet you must still check each command's error in the `EXEC` reply?

## 34. Exercise 8 — Detecting a Race Condition

Two workers update the same document concurrently:

~~~text
Initial: {"stock":10,"status":"available"}

Worker A:
  JSON.GET key -> stock=10

Worker B:
  JSON.SET key $.status '"disabled"'

Worker A:
  JSON.SET key $ '{"stock":9,"status":"available"}'
~~~

**Question:** which data is lost and how can this be fixed?

**Suggested answer:** A accidentally loses B's `status="disabled"` change by rewriting root from an old snapshot. You can update just the `stock` field using an appropriate numeric command, and for rules like “only decrement stock when available and status is available”, use an appropriate atomic check-and-update operation or a database source with business transactions.

## 35. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| “`SET` a key with a JSON string and you can immediately `JSON.GET` it.” | Redis String and RedisJSON document are different storage types. |
| “`JSON.SET` does not require server JSON support.” | Requires RedisJSON or a Redis build with compatible JSON features. |
| “`JSON.SET key $.address object` merges all fields.” | It **replaces the value at the path**; existing fields in the object can be lost. |
| “`JSON.SET` automatically creates all missing parent objects.” | An assignable parent path must exist; it does not build arbitrary nested trees automatically. |
| “`NX/XX` validate business state.” | They only check existence conditions at the selected location, not arbitrary versions or values. |
| “`JSON.GET key $.name` returns a single String.” | JSONPath `$` usually returns a **match array**, e.g., `["An"]`. |
| “Paths `.name` and `$.name` have identical responses.” | Legacy paths and JSONPath package results differently. |
| “`JSON.GET` missing path = key does not exist.” | Missing key is usually nil; non-matching JSONPath is usually `[]`. |
| “JSON null means Redis nil.” | Literal JSON `null` is distinct from an absent key. |
| “`JSON.DEL key` without a path does nothing.” | Omitting the path can **delete root and the entire key**. |
| “`JSON.DEL $.items[1]` deletes the item with ID=1.” | It deletes the element at **current array index 1**. |
| “`JSON.DEL` always deletes exactly one location.” | A path can match multiple locations; the return value is the count of deleted locations. |
| “`JSON.SET` accepts `EX 60` like `SET`.” | `JSON.SET` does not share Redis `SET` TTL options; manage expiration separately. |
| “Updating a JSON field automatically extends TTL.” | TTL belongs to the key and does not slide automatically on path edits. |
| “`JSON.GET` followed by `JSON.SET` prevents lost updates.” | Two separate commands race under multiple clients. |
| “RedisJSON automatically validates full business schemas.” | Valid JSON does not imply compliance with business schemas or values. |
| “`JSON.GET path` is guaranteed cheap on every document.” | Wildcards, deep objects, and large responses still cost CPU and bandwidth. |
| “With RedisJSON, Hash and String are never needed.” | Choose the structure based on operations, overhead, schema, and operational needs. |

## 36. Checklist for Safe JSON Usage in Applications

- [ ] Does the Redis server actually support `JSON.SET`/`JSON.GET`/`JSON.DEL`?
- [ ] Do namespaces clearly separate RedisJSON documents from Strings containing JSON?
- [ ] Have you consistently chosen JSONPath `$` or legacy `.`, with response-shape tests?
- [ ] Are payloads passed to `JSON.SET` serialized as valid JSON without ad-hoc string concatenation?
- [ ] Do fields/roots have schemas, versions, and size/depth limits?
- [ ] When updating parent objects, is it understood that the operation is **replace**, not auto-merge?
- [ ] Are missing key, missing field, and JSON literal null handled as three distinct cases?
- [ ] Are `OK`/nil replies from `NX`/`XX` and deleted-location counts from `JSON.DEL` handled properly?
- [ ] Does the field-deletion API block empty paths, `$`, or unauthorized wildcards?
- [ ] When deleting array elements, do you avoid relying on stale indexes across concurrent operations?
- [ ] If the application needs counters or array appends, have specialized JSON commands been considered?
- [ ] If state/version must be checked before writing, are the check and update combined into an atomic mechanism?
- [ ] Is the whole document's TTL set and maintained according to cache/session policy?
- [ ] Do Redis ACL/TLS and application authorization protect sensitive keys and paths?
- [ ] Is Redis Cluster routing handled properly, and do multi-key operations share a slot where required?
- [ ] Are RAM, response size, p95/p99 latency, error rates, and heavy query paths monitored?
- [ ] If Redis is the primary data store, are persistence, replication, backups, and recovery designed?
- [ ] If Redis is a cache, are fallback and rebuild flows in place when keys are evicted or expire?

## 37. Summary

`JSON.SET`, `JSON.GET`, and `JSON.DEL` enable Redis to manipulate **structured JSON documents**: creating or updating values by path, reading whole documents or parts, and deleting fields/elements/roots. The most critical technical points are distinguishing **RedisJSON from String JSON**, understanding how JSONPath `$` differs from legacy `.`, and remembering that a path can match **one or multiple values**.

In Java systems, JSONPath avoids downloading, editing, and rewriting an entire object when only one field changes, yet it does not automatically eliminate multi-command race conditions, validate business schemas, or extend TTL. Safe usage requires combining **controlled paths, proper serialization, atomic update conditions, expiry policies, ACL/TLS, performance measurement, and persistence/replication strategies**. Choose RedisJSON when nested data models genuinely benefit from path-based access; for flat data, counters, or small Strings, traditional Redis structures may still be the better fit.
