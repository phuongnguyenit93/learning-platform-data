# JSONPath Expressions and Element Selection in Redis

A JSON object can contain multiple layers of data: course metadata, instructor name, lesson list, publication status, and tag arrays. If the entire content is stored as an ordinary Redis String, the application usually has to `GET`, decode JSON, pick the needed parts, and rewrite the entire string on updates. When Redis has **RedisJSON** capability, `JSON.GET`, `JSON.TYPE`, `JSON.SET`, and related commands can access data **by path inside the document**.

The most important topic is **JSONPath**: how to express “get the `title` attribute of the first lesson”, “get all lesson titles”, “select every attribute with the same name at any depth”, or “fetch elements matching a condition”. Mastering JSONPath helps you write clear queries and avoid confusing **a single value**, **an array of results**, and **no value found**.

This lesson belongs to the **JSON** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. The knowledge connects to key design, String/Hash/Set/Sorted Set/Streams, TTL, Java clients, caching, concurrency safety, and performance monitoring. Exercises use mock course data and do not require real business data.

## 1. Distinguishing RedisJSON from a String Containing JSON Text

**JSON is not always a built-in data type on every Redis server.** An older Redis Open Source installation with only core components can accept `SET key '{"id":42}'` but **will not accept** `JSON.GET`. To use `JSON.*` commands, the server must have RedisJSON capability, such as via Redis Stack or a Redis release/service distributed with JSON support.

| Storage approach | Example | How to read a nested property |
| --- | --- | --- |
| Redis String containing JSON | `SET course:42 '{"id":42,"title":"Redis"}'` | `GET` the entire string and parse on the client |
| RedisJSON document | `JSON.SET course:42 $ '{"id":42,"title":"Redis"}'` | `JSON.GET course:42 $.title` |
| Redis Hash | `HSET course:42 id 42 title Redis` | `HGET course:42 title` |

Each of the three has different strengths. RedisJSON is convenient for nested objects, arrays, and multiple JSON value types; Hash works well when primarily reading/writing flat fields; String is simple when the application only stores/fetches a whole DTO.

Check the **actual server** before running examples:

```redis
PING
INFO server
COMMAND INFO JSON.GET
COMMAND INFO JSON.SET
```

If `JSON.GET` does not exist, `COMMAND INFO` may return nil/null and `JSON.GET` will return an unknown command error. `INFO server` shows the Redis **server** version, though looking at the version number alone is not enough to guarantee every distribution enables JSON. RedisJSON/Redis Stack, packaging, and APIs may change across versions; verify the exact instance, ACLs, and documentation for the version in use.

In the Docker example at the end of this lesson, we use the **Redis Stack Server** image rather than defaulting to an older core Redis image and expecting JSON commands to appear automatically.

## 2. Creating a Sample Document to Query

Let's standardize on a multi-level JSON document containing a lesson array. Run on a **dedicated practice Redis instance**:

```redis
DEL lab:json:course:42
JSON.SET lab:json:course:42 $ '{"id":42,"title":"Redis nhập môn","display name":"Redis Course","status":"published","metadata":{"level":"beginner","language":"vi","owner":{"id":7,"name":"An"}},"lessons":[{"id":101,"title":"String","duration":15,"published":true,"tags":["redis","basic"]},{"id":102,"title":"Hash","duration":25,"published":false,"tags":["redis","data"]},{"id":103,"title":"Streams","duration":35,"published":true,"tags":["redis","events"]}],"rating":{"average":4.7,"count":12}}'
JSON.GET lab:json:course:42 $
JSON.TYPE lab:json:course:42 $
```

Formatted for readability:

```json
{
  "id": 42,
  "title": "Redis nhập môn",
  "display name": "Redis Course",
  "status": "published",
  "metadata": {
    "level": "beginner",
    "language": "vi",
    "owner": {"id": 7, "name": "An"}
  },
  "lessons": [
    {"id": 101, "title": "String",  "duration": 15, "published": true,  "tags": ["redis", "basic"]},
    {"id": 102, "title": "Hash",    "duration": 25, "published": false, "tags": ["redis", "data"]},
    {"id": 103, "title": "Streams", "duration": 35, "published": true,  "tags": ["redis", "events"]}
  ],
  "rating": {"average": 4.7, "count": 12}
}
```

`JSON.SET key $ document` creates or replaces a JSON document at the **root path `$`**. Valid JSON text must be passed: strings enclosed in double quotes, booleans written as `true`/`false`, and numbers written directly. The outer single quotes wrapping the whole JSON in the example are **`redis-cli` argument quoting**, not part of the JSON data.

**Important:** rewriting the root with `JSON.SET` can replace the entire document. For production applications, establish the primary data source and synchronization policy before treating a Redis document as an authoritative system of record.

## 3. Core JSONPath Syntax

A **JSONPath** starts from the root and specifies navigation steps into objects, arrays, or multiple elements. RedisJSON supports extended JSONPath syntax (paths starting with `$`) while maintaining a **legacy path** style starting with `.` for compatibility with older APIs.

| Expression | Purpose | Example on sample document |
| --- | --- | --- |
| `$` | Entire document, i.e., root | Root object |
| `$.title` | Direct property of root | `"Redis nhập môn"` |
| `$.metadata.level` | Nested property | `"beginner"` |
| `$.metadata.owner.name` | Multi-level path | `"An"` |
| `$.lessons` | Entire lessons array | Array of 3 objects |
| `$.lessons[0]` | First array element | The `String` lesson |
| `$.lessons[0].title` | Property of first element | `"String"` |
| `$.lessons[*].title` | Property of all array elements | `"String"`, `"Hash"`, `"Streams"` |
| `$..title` | `title` property at any depth | Course title and lesson titles |
| `$['display name']` | Property with spaces in its name | `"Redis Course"` |

**Distinguishing the symbols:**

- Dot `.` follows normal property names: `$.metadata.level`.
- Square brackets `[index]` select an array element: `$.lessons[1]`.
- `[*]` selects multiple elements; result count depends on data.
- `..` searches recursively across nested levels, not just one direct layer.
- The leading `$` in JSONPath is **not** a Redis key placeholder: the key remains its own command argument.

A query command has two distinct parts:

```text
JSON.GET lab:json:course:42 $.lessons[1].title
         └── Redis key ───┘ └── JSONPath ──┘
```

JSONPath is not a SQL query and does not automatically join data across multiple Redis keys. `JSON.GET` on a document searches only inside the document of the **specified key**.

## 4. Root, Fields, and Differences Between JSONPath and Legacy Paths

Reading a property via JSONPath:

```redis
JSON.GET lab:json:course:42 $.title
JSON.GET lab:json:course:42 $.metadata.owner.name
JSON.GET lab:json:course:42 $.rating.average
```

In RedisJSON, paths starting with `$` usually return an **array of matching values** as serialized JSON. Illustrative results, respectively:

```json
["Redis nhập môn"]
```

```json
["An"]
```

```json
[4.7]
```

Even if only **one** property matches, the result is wrapped in an array because a JSONPath expression can match multiple nodes.

Compare with legacy path syntax:

```redis
JSON.GET lab:json:course:42 .title
JSON.GET lab:json:course:42 .metadata.owner.name
JSON.GET lab:json:course:42 .
```

Legacy path `.title` tends to return **the JSON value itself** at that path, such as `"Redis nhập môn"`, rather than wrapping it in an array `["Redis nhập môn"]`. Legacy `.` returns the entire root as a single object value. This difference directly affects how Java deserializes responses.

| Query | Expected result shape |
| --- | --- |
| `JSON.GET key $.title` | `["Redis nhập môn"]` |
| `JSON.GET key .title` | `"Redis nhập môn"` |
| `JSON.GET key $` | Array containing **one root object** |
| `JSON.GET key .` | **Root object** |

In new code, consistently use `$` and handle multi-match results explicitly. Do not mix both path styles without tests, especially when upgrading RedisJSON clients or changing response formats.

## 5. Reading Arrays: Indexing, Last Element, and Slices

The `lessons` array holds three objects. Array indexes start at **0**:

```redis
JSON.GET lab:json:course:42 $.lessons[0].title
JSON.GET lab:json:course:42 $.lessons[1].title
JSON.GET lab:json:course:42 $.lessons[2].title
JSON.GET lab:json:course:42 $.lessons[-1].title
JSON.ARRLEN lab:json:course:42 $.lessons
```

Illustrative results:

| Path | `JSON.GET` result | Explanation |
| --- | --- | --- |
| `$.lessons[0].title` | `["String"]` | First element |
| `$.lessons[1].title` | `["Hash"]` | Second element |
| `$.lessons[2].title` | `["Streams"]` | Third element |
| `$.lessons[-1].title` | `["Streams"]` | Last element using negative index |
| `JSON.ARRLEN ... $.lessons` | `[3]` | Result array of lengths for matched arrays |

### Slice: selecting a range of positions

Many RedisJSON versions support slice syntax in the form `[start:end]`, where **end is exclusive**:

```redis
JSON.GET lab:json:course:42 $.lessons[0:2].title
JSON.GET lab:json:course:42 $.lessons[1:3].id
```

On the sample document, the first query selects **String, Hash**; the second query selects IDs **102, 103**. This syntax **differs from Redis `ZRANGE`**, where the stop rank argument is inclusive. When reasoning about slices, note the exact semantics of the command in use rather than applying a single rule to all Redis structures.

In systems with older RedisJSON versions or SDKs that restrict path syntax, test supported JSONPath features directly; do not assume every slice/filter utility in a Java JSONPath library is understood by the Redis server.

### Selecting all elements of an array

```redis
JSON.GET lab:json:course:42 $.lessons[*].title
JSON.GET lab:json:course:42 $.lessons[*].duration
JSON.GET lab:json:course:42 $.lessons[*].tags[*]
```

Results are, respectively, the three lesson titles, three durations, and all elements of the tag arrays. For example, `$.lessons[*].tags[*]` can return duplicate labels like `"redis"` **three times**: JSONPath selects nodes, it **does not deduplicate** like a Redis Set.

## 6. Wildcards, Recursive Queries, and Special Field Names

### Wildcards on objects and arrays

`*` can select multiple members at the current level:

```redis
JSON.GET lab:json:course:42 $.metadata.*
JSON.GET lab:json:course:42 $.lessons[*].published
```

`$.metadata.*` selects the values of direct properties inside the `metadata` object, including the `owner` object. `$.lessons[*].published` selects the three booleans **true, false, true**. Do not assume the traversal order of **object properties** is a long-term business contract: when mapping to specific fields, query by field name or return an object with named keys.

### Finding property names across multiple levels

`$..title` uses **recursive descent**:

```redis
JSON.GET lab:json:course:42 $..title
```

The sample document has `title` at the root and in each object inside `lessons`. Thus there are **four matching values**: the course title plus the three lesson titles. The drawback of `..` is that evolving the schema with additional `title` properties at other levels will **change the result set**, even though an API meant to read lesson titles did not change. When the target is known, `$.lessons[*].title` is more accurate and controllable.

### Properties with spaces, hyphens, or special characters

The name `"display name"` does not fit standard dot notation. Use bracket notation:

```redis
JSON.GET lab:json:course:42 '$["display name"]'
```

The result is `["Redis Course"]`. In `redis-cli`, single quotes around the path simply pass the argument containing double quotes and a space intact. The same principle applies to any field names awkward to write after a dot. When paths are constructed in Java, escape properly according to JSONPath and **never concatenate arbitrary user input directly into a path**.

## 7. Filters: Selecting Elements by Condition

In RedisJSON versions supporting **filter expressions**, JSONPath can select array elements by field value without returning the entire array to the client. A common syntax form:

```text
$.lessons[?(@.duration>=25)]
```

Where `@` is the element currently being evaluated; `?()` holds the predicate:

```redis
JSON.GET lab:json:course:42 '$.lessons[?(@.duration>=25)].title'
JSON.GET lab:json:course:42 '$.lessons[?(@.published==true)].id'
```

On the sample data, the two queries aim to:

- Select titles of lessons with duration **at least 25 minutes**: `Hash` and `Streams`.
- Select IDs of published lessons: **101** and **103**.

**Compatibility note:** not every RedisJSON version or client library supports the exact same set of filter/JSONPath operators. Verify the **connected server's** capability and test queries on lab data. If the server reports an invalid path, use a supported selector and filter in Java, or change the data/index model if this is a critical production query.

Filters do not turn RedisJSON into a general-purpose SQL engine for arbitrary predicates. If the application needs fast searches across **many Redis keys** by various fields, full-text search, sorting/paginating across many documents, or complex queries, consider **Redis Query Engine/Search** when available, or an appropriate database/search engine rather than scanning/reading all documents and filtering client-side.

## 8. Result Shapes: Single Match, Multiple Matches, and Not Found

The most error-prone part of Java integration is **not knowing the returned data shape**. Distinguish three cases:

```redis
JSON.GET lab:json:course:42 $.metadata.owner.name
JSON.GET lab:json:course:42 $.lessons[*].title
JSON.GET lab:json:course:42 $.not_found
JSON.GET lab:json:no-such-key $.title
```

| State | Typical result |
| --- | --- |
| Key exists, JSONPath matches one value | JSON array with one value, e.g., `["An"]` |
| Key exists, JSONPath matches multiple values | JSON array with multiple values |
| Key exists, JSONPath matches no elements | Empty JSON array `[]` in JSONPath mode |
| **Redis key does not exist** | Redis **nil/null** reply, not JSON string `[]` |
| Path matches a field whose value is JSON null | Array containing `null`, e.g., `[null]` if the document actually has a null field |

**Three concepts to separate:** *missing key*, *non-matching path*, and *actual JSON null value*. Collapsing all of them into `Optional.empty()` can hide data bugs or schema drift.

The `EXISTS` command checks a **Redis key**; `JSON.TYPE` checks the value type at a path:

```redis
EXISTS lab:json:course:42
JSON.TYPE lab:json:course:42 $
JSON.TYPE lab:json:course:42 $.lessons
JSON.TYPE lab:json:course:42 $.lessons[0].duration
JSON.TYPE lab:json:course:42 $.metadata.owner
```

The corresponding types are **object**, **array**, **integer**, and **object** inside the JSONPath result array. JSON values like String, boolean, null, and float have their own corresponding types; you cannot treat every `JSON.GET` result as a String at the data layer.

## 9. JSON.GET, JSON.TYPE, and JSON.ARRLEN: Picking the Right Command

`JSON.GET` returns the selected **values**, while other commands can return more specific metadata:

| Question | Appropriate command | Note |
| --- | --- | --- |
| Get course title | `JSON.GET key $.title` | A match array with one String |
| Get all lesson titles | `JSON.GET key $.lessons[*].title` | A match array with multiple Strings |
| Check type of a path | `JSON.TYPE key $.lessons` | Result shows `array` |
| Count elements in `lessons` array | `JSON.ARRLEN key $.lessons` | Returns `[3]` if one array matches |
| Count fields in `metadata` object | `JSON.OBJLEN key $.metadata` | Counts properties on matched object |
| List field names in `metadata` | `JSON.OBJKEYS key $.metadata` | Returns keys in the RedisJSON response structure |

Example:

```redis
JSON.ARRLEN lab:json:course:42 $.lessons
JSON.OBJLEN lab:json:course:42 $.metadata
JSON.OBJKEYS lab:json:course:42 $.metadata
```

The sample document has **3** lessons, and `metadata` has **3** direct properties: `level`, `language`, `owner`. `JSON.OBJLEN` counts only fields on the selected object level, not nested properties inside `owner`.

Do not confuse `JSON.ARRLEN` with `XLEN` on a Stream or `SCARD` on a Set. A JSON array preserves order and may contain duplicates; a Set has no guaranteed order and rejects duplicate members. When you only need membership lookups across millions of IDs, a Redis Set may make more sense than maintaining a huge JSON array.

## 10. JSONPath When Writing Data: Targeting the Right Node to Update

JSONPath is not only for reading. Several RedisJSON commands accept a path to **modify part of a document**:

```redis
JSON.SET lab:json:course:42 $.metadata.level '"intermediate"'
JSON.GET lab:json:course:42 $.metadata.level

JSON.NUMINCRBY lab:json:course:42 $.rating.count 1
JSON.GET lab:json:course:42 $.rating.count

JSON.SET lab:json:course:42 $.lessons[1].published true
JSON.GET lab:json:course:42 $.lessons[*].published
```

After `JSON.SET ... $.metadata.level`, the `level` field changes from `"beginner"` to `"intermediate"`. `JSON.NUMINCRBY` increments `rating.count` from 12 to 13 server-side. `JSON.SET ... $.lessons[1].published true` updates the second lesson without replacing the whole list.

**Separate JSON value from path:** the argument after the path in `JSON.SET` is a **valid JSON value**:

| Purpose | Value argument for `JSON.SET` |
| --- | --- |
| String `new` | `'"new"'` in `redis-cli` to pass `"new"` |
| Integer `10` | `10` |
| Boolean true | `true` |
| JSON null value | `null` |
| Array of two numbers | `'[1,2]'` |
| Object | `'{"a":1}'` |

Writing `JSON.SET key $.metadata.level intermediate` without JSON double quotes is **not** a valid JSON String and the server may return a parse error.

### Nonexistent nodes and nonexistent parents

RedisJSON does not automatically create every nested level when you set an arbitrary path. Creating a new field can succeed when **the parent object already exists**, but fail or make no change if an entire chain of missing parents would need to be created. For instance, if the document has `metadata` without `metadata.remark`:

```redis
JSON.SET lab:json:course:42 $.metadata.remark '"Đã rà soát"'
JSON.GET lab:json:course:42 $.metadata.remark
```

When designing schemas, decide explicitly whether optional fields should be absent, hold `null`, or be pre-initialized. Those three states mean different things when the Java API reads the data.

### Paths matching multiple nodes: bulk updates carry risk

Some RedisJSON operations can apply to **multiple matched positions** when a path contains `[*]` or recursive descent, depending on the command and version. Do not use a broad path like `$..status` to change an important field unless you are certain **every matched node** should change.

For targeted business updates, prefer an explicit path like `$.lessons[1].published` or a mechanism that resolves the exact lesson ID before writing. **Array position** is not an immutable ID: when elements are added, deleted, or reordered, `[1]` can point to a different lesson.

## 11. JSON Arrays: Additions/Deletions and Index-Shift Hazards

`JSON.ARRAPPEND` can append new elements to a JSON array:

```redis
JSON.ARRAPPEND lab:json:course:42 $.lessons '{"id":104,"title":"TTL","duration":20,"published":false,"tags":["redis","expiry"]}'
JSON.ARRLEN lab:json:course:42 $.lessons
JSON.GET lab:json:course:42 $.lessons[-1].title
```

After appending successfully, the `lessons` array has **4** objects, and the last element is the `TTL` lesson. If an element is removed via `JSON.DEL` at its path, indexes of the remaining elements shift:

```redis
JSON.DEL lab:json:course:42 $.lessons[1]
JSON.GET lab:json:course:42 $.lessons[1].title
JSON.ARRLEN lab:json:course:42 $.lessons
```

At this point, the `Hash` lesson (formerly at index 1) has been deleted; `Streams` moves to index 1, and the array has **3** elements left. Therefore, never persist a long-lived assumption that “lesson 102 = index 1”. When updates need immutable IDs, consider:

- One key document per lesson (`course:42:lesson:102`) if access patterns are primarily by ID.
- Switching from an array to an ID-keyed object if schema and update requirements permit.
- Maintaining an external index if multi-criteria queries are needed.

**Watch out for concurrency:** one Java thread might read the array at index 1 while another deletes the first element and shifts indexes; the subsequent update risks modifying the wrong record. Enforce IDs, versions, transactions/conditional logic, or change the data model when concurrent updates are a primary requirement.

## 12. Impact on TTL, Caching, and Atomicity

A JSON document is a **Redis key**, so **standard TTL is still set at the key level**:

```redis
EXPIRE lab:json:course:42 300
TTL lab:json:course:42
JSON.GET lab:json:course:42 $.title
JSON.SET lab:json:course:42 $.rating.average 4.8
TTL lab:json:course:42
```

JSONPath read commands do not automatically extend TTL. Operations modifying nodes inside an existing document such as `JSON.SET` on a subpath typically **preserve the key's existing expiration**; they do not reset TTL back to 300 seconds. If the key expires, **the entire JSON document** disappears, not just the field that was read.

If a temporary field needs its own expiration, `EXPIRE` on the document is not enough. You can move the temporary field to its own key with its own TTL, store a deadline inside the JSON and check it in application code, or choose another suitable Redis structure. Do not assume “every field has its own TTL” just because JSONPath selects individual fields.

### Single-command atomicity is not a business-wide transaction

A single `JSON.SET key $.rating.average 4.8` command is processed atomically at the command level by Redis. However, the sequence:

```text
JSON.GET key $.rating.average
Compute new average in Java
JSON.SET key $.rating.average <new value>
```

consists of **multiple separate steps**: two Java instances can read the same old value and overwrite each other's result. If the goal is incrementing a stored number, `JSON.NUMINCRBY` avoids the read–modify–write loop for the increment itself. If conditional updates or multi-field updates are needed simultaneously, consider `WATCH`/`MULTI`/`EXEC`, scripts/Redis Functions where supported and compatible with Redis Cluster requirements, or an appropriate transactional data store.

Redis persistence/replication protects data per operational configuration, **and does not replace** idempotency, database consistency controls, or recovery plans. A JSON cache can still be evicted before TTL if memory policy permits.

## 13. JSONPath Query Costs and Data Structure Choices

JSONPath reduces the data transferred back to the client when only part of a document is needed, but that does not make every query an O(1) indexed lookup. Redis may still have to **traverse the document structure** to find matching paths; a wildcard/recursive/filter query can inspect many nodes.

| Query pattern | Performance consideration |
| --- | --- |
| `$.metadata.owner.name` | Explicit path, few nodes, easy to measure |
| `$.lessons[0].title` | Selects a specific index; beware shifting indexes |
| `$.lessons[*].title` | Output scales with array length |
| `$..title` | Can traverse many layers; match set grows as schema evolves |
| `$.lessons[?(@.duration>=25)]` | May need to evaluate many array objects |
| `JSON.GET key $` | Returns whole document; large response if JSON is large |
| Same predicate across **many keys** | Single-key JSONPath does not create a database-wide search index |

In Redis Cluster, a JSON document belongs to **one Redis key and one hash slot**. Running multiple Java instances does not automatically shard a huge document across multiple shards. For frequently updated documents or documents with independent branches, splitting keys per entity can distribute load, though it complicates aggregation and multi-key transactions.

When choosing a structure:

| Need | Suggestion |
| --- | --- |
| Read/write a nested DTO by key | RedisJSON |
| Read a few flat attributes by field name | Redis Hash |
| Store an opaque JSON purely for whole-object caching | Redis String with `SET ... EX` |
| Check yes/no membership | Redis Set or Bitmap depending on mapping |
| Rank or time-order by score | Redis Sorted Set |
| Store event streams with IDs and consumers | Redis Streams |
| Filter/paginate many documents by multiple criteria | Indexed search/query engine or primary database |

Monitor p95/p99 latency in the Java client, document sizes, match counts, and RAM. `MEMORY USAGE key` estimates key memory, while `INFO memory` reflects the whole server. Never call `KEYS *` on a large Redis instance to locate JSON documents; use key conventions and `SCAN`/an appropriate indexing tool.

## 14. Java Integration: Parsing Correct Types and Protecting Paths

A Java application may use Jedis, Lettuce, or Spring Data Redis with a compatible RedisJSON API, or use a command-dispatch interface depending on library versions. Because library signatures vary, the snippet below shows **pseudocode** illustrating the handling flow rather than a verbatim compilable program:

```java
String key = "edu:v1:tenant:acme:course:42";
String path = "$.lessons[*].title";

// Client must support RedisJSON and send JSON.GET with path "$".
String rawJsonReply = redisJsonClient.jsonGet(key, path);

// With JSONPath, the response is a JSON array of matches.
List<String> titles = objectMapper.readValue(
    rawJsonReply,
    new com.fasterxml.jackson.core.type.TypeReference<List<String>>() {}
);

// Do not confuse a missing key (nil) with an empty match ("[]").
// Check for nil/null and missing-key conditions before parsing.
```

To select a lesson by index:

```java
int index = 1;
if (index < 0 || index > 1000) {
    throw new IllegalArgumentException("index out of allowed range");
}
String path = "$.lessons[" + index + "].title";
```

This only demonstrates **input bounds validation**, not proof that the index currently exists. If the index comes from a client, always validate bounds, business meaning, and authorization; better yet, design the API to accept an **immutable lesson ID** when business logic requires stable references.

**Protecting dynamic paths:** never accept an arbitrary JSONPath and concatenate it directly into Redis commands under broad permissions. A user could supply `$..*` or other wildcards to read extra fields, including data that should never be exposed via the API. Even though RedisJSON provides powerful JSONPath expressions, field/tenant authorization is **the responsibility of the application and Redis access controls**, not something derived from path syntax. For public APIs, whitelist allowed fields and query patterns.

Depending on the client version, `JSON.GET` results may already be deserialized into `Object`/`List` instead of returning a raw JSON String; do not cast blindly. Test all four cases: missing key, non-matching path, null field, and multi-element path match.

## 15. Hands-On Lab with Redis Stack Server

Run only on a **dedicated practice environment**; do not delete real documents. One way to spin up a JSON-capable server is Docker Redis Stack Server:

```bash
docker pull redis/redis-stack-server:latest
docker run --name redis-jsonpath-lab --rm -d redis/redis-stack-server:latest
docker exec redis-jsonpath-lab redis-cli PING
docker exec -it redis-jsonpath-lab redis-cli
```

The `latest` tag is convenient for a lab but can change over time; for reproducible setups or production deployments, **pin a verified version/image digest**. The example does not publish the Redis port to the host or mount shared volumes. After the last command, enter the `redis` blocks in the interactive `redis-cli` session.

### Exercise A — Check capability and create fixture

```redis
COMMAND INFO JSON.GET
DEL lab:json:exercise:42
JSON.SET lab:json:exercise:42 $ '{"id":42,"title":"Redis Course","meta":{"level":"beginner","owner":{"name":"An"}},"lessons":[{"id":101,"title":"String","minutes":15,"published":true},{"id":102,"title":"Hash","minutes":25,"published":false},{"id":103,"title":"Streams","minutes":35,"published":true}]}'
JSON.TYPE lab:json:exercise:42 $
JSON.ARRLEN lab:json:exercise:42 $.lessons
```

**Expected:** `JSON.GET` is supported; root has type `object`, and the `lessons` array has 3 elements.

### Exercise B — Root, nested fields, and array indexing

```redis
JSON.GET lab:json:exercise:42 $
JSON.GET lab:json:exercise:42 $.title
JSON.GET lab:json:exercise:42 $.meta.owner.name
JSON.GET lab:json:exercise:42 $.lessons[0].title
JSON.GET lab:json:exercise:42 $.lessons[-1].title
JSON.GET lab:json:exercise:42 .title
```

**Expected:** JSONPath `$.title` returns `["Redis Course"]`; nested path returns `["An"]`; first index is `String`, last index is `Streams`. Legacy `.title` returns the JSON String value not wrapped in a match array. Compare result shapes before writing Java deserializers.

### Exercise C — Wildcard, slice, and non-matching paths

```redis
JSON.GET lab:json:exercise:42 $.lessons[*].title
JSON.GET lab:json:exercise:42 $.lessons[0:2].id
JSON.GET lab:json:exercise:42 $..title
JSON.GET lab:json:exercise:42 $.missing
JSON.GET lab:json:does-not-exist $.title
```

**Expected:** wildcard returns three lesson titles; slice returns `[101,102]`; recursive returns the root title plus three lesson titles; non-matching path returns `[]`; **missing Redis key** returns nil. If server versions differ on slice syntax, check path capability before using in production.

### Exercise D — Test filters if supported by server

```redis
JSON.GET lab:json:exercise:42 '$.lessons[?(@.minutes>=25)].title'
JSON.GET lab:json:exercise:42 '$.lessons[?(@.published==true)].id'
```

If your RedisJSON version supports filters with this syntax, expected results are titles **Hash, Streams** and IDs **101, 103**, respectively. If the server reports an unsupported path error, note the version limitation rather than treating it as a source-data error.

### Exercise E — Update a property and append an array element

```redis
JSON.SET lab:json:exercise:42 $.meta.level '"intermediate"'
JSON.ARRAPPEND lab:json:exercise:42 $.lessons '{"id":104,"title":"TTL","minutes":20,"published":false}'
JSON.GET lab:json:exercise:42 $.meta.level
JSON.GET lab:json:exercise:42 $.lessons[-1].title
JSON.ARRLEN lab:json:exercise:42 $.lessons
```

**Expected:** `level` is `["intermediate"]`, last lesson title is `["TTL"]`, array has **4** elements.

### Exercise F — Key-level TTL and cleaning up lab data

```redis
EXPIRE lab:json:exercise:42 120
TTL lab:json:exercise:42
JSON.GET lab:json:exercise:42 $.lessons[0].title
TTL lab:json:exercise:42
```

TTL counts down and does not automatically renew due to `JSON.GET`. Finally, clean up only the keys used in this lesson:

```redis
UNLINK lab:json:course:42 lab:json:exercise:42 lab:json:does-not-exist
```

`UNLINK` returns the number of keys actually removed. Do not run `FLUSHDB`/`FLUSHALL` on a shared Redis instance. Type `exit` to leave the CLI; if you created a container, run `docker stop redis-jsonpath-lab` from the host terminal.

## 16. Troubleshooting and Knowledge Check

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `ERR unknown command 'JSON.GET'` | Server lacks RedisJSON/JSON capability | Check `COMMAND INFO`; use an appropriate Redis distribution |
| `JSON.GET key $.title` returns an array while Java expects String | `$` JSONPath has multi-match semantics | Deserialize as a list or adjust API consistently |
| `JSON.GET key .title` differs from `$.title` | Legacy path and JSONPath have different result shapes | Standardize path usage; add client tests |
| `JSON.GET` returns nil | Redis key does not exist | `EXISTS`, check key/tenant/TTL |
| `JSON.GET` returns `[]` | No node matched the path | Check schema, field names, indexes, and data |
| `JSON.SET` reports invalid JSON | String value is not quoted as JSON | Pass `'"new"'`, `true`, `10`, or a valid JSON object |
| Query `$.lessons[1]` points to wrong lesson | Array elements were added/deleted/reordered | Use immutable IDs, check version, or change model |
| `$..title` returns too many results | Recursive descent matches fields at multiple levels | Use an explicit path instead of unbounded recursion |
| Filter returns syntax error | Different RedisJSON version or unsupported filter | Test on lab; provide safe fallback |
| JSON key loses data after TTL | TTL applies to the whole document | Check `TTL`, cache policy, and rebuild source |
| RAM or latency rises | Large documents, multi-match wildcards, loading entire root | `MEMORY USAGE`, p95/p99 metrics, reduce payload or split keys |
| RedisJSON does not search across multiple documents | JSONPath navigates **inside** a single key | Use an index/query engine or primary database |

Self-test questions:

1. How do a Redis String containing JSON and a RedisJSON document differ when fetching a nested property?
2. Why does `JSON.GET key $.title` return an array even when there is only one `title` property?
3. How do `$.lessons[0]`, `$.lessons[-1]`, and `$.lessons[*]` differ?
4. In JSONPath slice `[0:2]`, is the element at index 2 selected? Is this rule the same as `ZRANGE 0 2`?
5. What additional values might `$..title` return as a schema evolves? Why can an explicit path be safer?
6. How do you access a property named `"display name"`? Why can't untrusted input be arbitrarily concatenated into a path?
7. Distinguish **nonexistent Redis key**, **non-matching path**, and **field containing JSON null**.
8. When deleting `lessons[1]`, do the remaining indexes shift? If business logic updates by lesson ID, how should you redesign it?
9. When is `JSON.NUMINCRBY` safer than `JSON.GET`, adding in Java, and calling `JSON.SET`?
10. A large JSON document contains one million lessons. Should every request always run `$.lessons[*].title`? Consider performance and data partitioning.
11. How does the TTL of a RedisJSON document differ from per-field TTL? Do JSONPath read commands renew TTL?
12. On a Redis server with only `GET`/`SET` commands, what must you check before using `JSON.GET` in Java code?

**Key takeaway:** JSONPath is a **node-selection path inside a JSON document** at a single Redis key. Use `$` for root, `.` for properties, `[index]` and `[start:end]` for arrays, `[*]` for multiple elements, `..` for recursive search, and bracket notation for special field names. `$` paths have **multi-match** semantics so `JSON.GET` typically returns an array; distinguish `[]` from Redis nil and JSON null. RedisJSON requires server support for `JSON.*`, while data modeling, TTL, performance, concurrency, and access permissions still require explicit design before production use.
