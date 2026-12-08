# Reading Multiple Paths and Handling Missing Results with Redis JSON

## 1. Lesson Objectives

In many Java applications, a business object is stored as a JSON document: user profile, shopping cart, product details, configuration, order state, or cached output from another service. An application may need only a few attributes instead of fetching the entire document. The challenge is that **an attribute may not exist**, may have been set to JSON `null`, or may hold an empty array.

With **Redis JSON** capabilities (RedisJSON on Redis deployments with the JSON module, or built-in JSON support on compatible Redis releases), `JSON.GET` reads one or more **JSONPath expressions** from the same key. When multiple paths are requested in one command, the output is structured so the client can identify each path and its matching values.

After this lesson, you will be able to:

1. Distinguish JSON stored **as an ordinary Redis String** from a **JSON-typed key** managed via `JSON.*` commands.
2. Use `JSON.GET key path1 path2 ...` to read multiple paths within **the same document**.
3. Explain the JSONPath response structure: a list of matched values, even when an expression matches multiple elements.
4. Distinguish **missing Redis key**, **non-matching JSONPath**, **JSON `null`**, **empty JSON array**, and **numeric `0` or empty string `""`**.
5. Write safe Java logic to process responses without dropping data due to bad casts or treating missing data as `null`.
6. Recognize limitations around atomicity, concurrent updates, deep structural queries, and performance.

> **Environment note:** `JSON.GET` and `JSON.SET` do not mean Redis natively interprets JSON inside a `string` key written with `SET`. To run these examples, the server must support the Redis JSON command group. In real applications, verify the Redis version, enabled capabilities, ACL permissions, and Java client compatibility.

## 2. Data Model: One JSON Key, Multiple Paths

Suppose a retail system stores a customer profile together with address and order history:

```json
{
  "id": "u42",
  "name": "An",
  "active": true,
  "profile": {
    "email": null,
    "city": "Đà Nẵng"
  },
  "tags": [],
  "orders": [
    {"id": "o101", "totalVnd": 120000},
    {"id": "o102", "totalVnd": 250000}
  ]
}
```

These fields live inside **a single document**. Several paths may be queried:

| JSONPath expression | Goal | Logical matched content |
| --- | --- | --- |
| `$.id` | Read customer ID | `"u42"` |
| `$.name` | Read name | `"An"` |
| `$.active` | Read boolean | `true` |
| `$.profile.email` | Read email set to JSON null | `null` |
| `$.profile.phone` | Read nonexistent attribute | **No matching value** |
| `$.tags` | Read the `tags` array itself | Empty JSON array `[]` |
| `$.orders[*].totalVnd` | Read total amount of each order | `120000` and `250000` |

Expressions starting with `$` use **modern JSONPath syntax**, with `$` as document root, dots to access properties, and `[*]` to select all array elements. This is the primary syntax across the lesson's examples to maintain a **consistent response shape**.

### 2.1. Redis JSON and JSON-as-String Are Different

These two storage methods are not equivalent:

```redis
SET demo:json:text "{\"id\":\"u42\",\"name\":\"An\"}"
JSON.SET demo:json:doc $ '{"id":"u42","name":"An"}'
```

- `SET` creates a Redis `string` key holding serialized JSON text. `GET` returns the full text, and Redis provides no built-in per-field access.
- `JSON.SET` creates or modifies a **JSON document** by path so `JSON.GET` and other JSON commands understand the structure.
- `JSON.GET demo:json:text $.name` is not a valid way to query JSON inside a regular Redis `string` key; decide the data model/key type up front.

Never reuse the same key name for both data types across different services. A wrong key type causes a data-type error rather than an “empty path” result.

## 3. Preparing Consistent Lab Data in Redis CLI

In a practice environment supporting Redis JSON, use the `demo:json:lab:` prefix to avoid colliding with other data.

```redis
DEL demo:json:lab:customer
JSON.SET demo:json:lab:customer $ '{"id":"u42","name":"An","active":true,"profile":{"email":null,"city":"Da Nang"},"tags":[],"orders":[{"id":"o101","totalVnd":120000},{"id":"o102","totalVnd":250000}]}'
JSON.TYPE demo:json:lab:customer $
JSON.GET demo:json:lab:customer $
```

After `JSON.SET` succeeds, the document resides at key `demo:json:lab:customer`. `JSON.TYPE ... $` shows the root node is an object. `JSON.GET ... $` returns **JSON text** representing an array of values matching JSONPath `$`; for an object root, this array contains **one object**.

Example logical content of the `JSON.GET ... $` response:

```json
[
  {
    "id": "u42",
    "name": "An",
    "active": true,
    "profile": {"email": null, "city": "Da Nang"},
    "tags": [],
    "orders": [
      {"id": "o101", "totalVnd": 120000},
      {"id": "o102", "totalVnd": 250000}
    ]
  }
]
```

This is the **JSON inside the return value** of `JSON.GET`, not multiple independent Redis replies. When using Redis CLI, the JSON string may show extra escape characters due to how the CLI renders bulk strings; a program should parse the JSON at the client layer.

## 4. JSON.GET: Single-Path and Multi-Path Syntax

### 4.1. Syntax

```redis
JSON.GET key [INDENT indent] [NEWLINE newline] [SPACE space] [path [path ...]]
```

Where:

- `key`: JSON-typed Redis key.
- `path`: path used to select nodes in the document. One command can accept **multiple paths**.
- `INDENT`, `NEWLINE`, `SPACE`: text formatting options for the output; they do not modify data in Redis.
- Omitting paths reads the entire document, though the **response shape** can differ from `$`-prefixed JSONPath.

### 4.2. Reading One JSONPath

```redis
JSON.GET demo:json:lab:customer $.name
```

With modern JSONPath, the returned JSON payload is:

```json
["An"]
```

Because JSONPath can match **multiple nodes**, Redis returns an array of matched values even when there is only one node. Do not assume the reply is immediately `"An"`; parse the array and extract the element if it matches the schema.

### 4.3. Reading Multiple Paths on the Same Key

```redis
JSON.GET demo:json:lab:customer $.id $.name $.active
```

The JSON portion of the result is an object mapping **path name → result array**:

```json
{
  "$.id": ["u42"],
  "$.name": ["An"],
  "$.active": [true]
}
```

**Important response-shape rules:**

1. This is still **one** Redis reply from `JSON.GET`, containing a single JSON text payload.
2. Each key in the response object is the **exact requested path expression**, not a normalized field name.
3. The value under each key is the **array of nodes matching** that JSONPath.
4. Never build application logic that relies on property order in the response JSON object.

Because JSONPath expressions contain characters like `$`, `.`, and `[*]`, the Java client must look up keys using the **full path string**, not silently convert `$.name` to `name` when parsing.

### 4.4. Reading Arrays and Elements Selected by Wildcard

```redis
JSON.GET demo:json:lab:customer $.orders $.orders[*].id $.orders[*].totalVnd
```

The returned JSON can be represented as:

```json
{
  "$.orders": [
    [
      {"id": "o101", "totalVnd": 120000},
      {"id": "o102", "totalVnd": 250000}
    ]
  ],
  "$.orders[*].id": ["o101", "o102"],
  "$.orders[*].totalVnd": [120000, 250000]
}
```

This is a critical distinction:

- `$.orders` matches **one node that is an array**, so the outer result array has **one element**, and that element is itself an array: `[[...]]`.
- `$.orders[*].id` matches **two string nodes**, so the result is `["o101","o102"]`.
- `$.orders[*].totalVnd` matches **two numeric nodes**, so the result is `[120000,250000]`.

Never automatically “flatten” all nested arrays. Flattening erases the distinction between one array node and multiple scalar nodes.

## 5. Four Easily Confused Situations: Missing Key, Missing Path, JSON Null, and Empty Array

This is the most important part of handling absent results.

### 5.1. Case A — Redis Key Does Not Exist at All

```redis
DEL demo:json:lab:not-exist
JSON.GET demo:json:lab:not-exist $.name $.profile.email
```

If the key does not exist, Redis returns **nil/null at the Redis protocol reply level**. This represents **no document**, not JSON text containing an object with two empty arrays.

In Java, depending on the client, this reply may be represented as `null`. Check for a **null reply before parsing JSON**.

### 5.2. Case B — Key Exists, but Path Does Not Match

```redis
JSON.GET demo:json:lab:customer $.profile.phone
```

Returned JSON payload:

```json
[]
```

With `$`-prefixed JSONPath, the result is an **empty array** when no node matches. This indicates “the query matched 0 nodes”, rather than proving solely that the field name is missing; the path could also fail to match because the document structure differs from expectations.

For example, a wildcard matching no elements can produce the same result:

```redis
JSON.GET demo:json:lab:customer $.orders[*].missingField
```

If none of the objects in `orders` have `missingField`, the result has zero matched nodes.

### 5.3. Case C — Path Exists and Value Is Explicitly JSON Null

```redis
JSON.GET demo:json:lab:customer $.profile.email
```

Returned JSON payload:

```json
[null]
```

`[null]` **differs from** `[]`:

- `[null]`: there is **one matched node**, whose value is JSON `null`.
- `[]`: **no node matched**.

If business logic defines “email cleared” differently from “email never provided”, collapsing both into Java `null` upfront destroys that information.

### 5.4. Case D — Path Exists and Value Is an Empty JSON Array

```redis
JSON.GET demo:json:lab:customer $.tags
```

Returned JSON payload:

```json
[[]]
```

`[[]]` has **one matched node whose value is an empty array**. Do not confuse it with `[]`, which means no node matched.

### 5.5. Visual Comparison

| State | Example command | Output portion to interpret |
| --- | --- | --- |
| Key does not exist | `JSON.GET missing $.x` | Nil at the **Redis level** |
| Key exists, path does not match | `JSON.GET customer $.profile.phone` | JSON text representing `[]` |
| Key exists, node has null value | `JSON.GET customer $.profile.email` | JSON text representing `[null]` |
| Key exists, node has empty array | `JSON.GET customer $.tags` | JSON text representing `[[]]` |
| Key exists, node holds boolean false | `JSON.GET customer $.active` if false | JSON text representing `[false]` |
| Key exists, node holds number 0 | `JSON.GET customer $.counter` if 0 | JSON text representing `[0]` |
| Key exists, node holds empty string | `JSON.GET customer $.name` if empty | JSON text representing `[""]` |

**Rule:** separate three layers: **Redis reply**, **JSON text inside the reply**, and **nodes selected by JSONPath**. Redis nil is not JSON `null`; JSON `null` is not “no node”.

## 6. One Command, Multiple Paths When Some Attributes Are Missing

`JSON.GET` is especially helpful when a UI needs multiple fields, some of which are optional.

```redis
JSON.GET demo:json:lab:customer $.id $.name $.profile.email $.profile.phone $.tags
```

Given the initialized data, the JSON response payload is:

```json
{
  "$.id": ["u42"],
  "$.name": ["An"],
  "$.profile.email": [null],
  "$.profile.phone": [],
  "$.tags": [[]]
}
```

Correct interpretation:

1. `$.id` has one string value.
2. `$.name` has one string value.
3. `$.profile.email` **matched a null node**; it is not a missing path.
4. `$.profile.phone` matched no node; it is an optional attribute currently absent from the sample document.
5. `$.tags` matched an array of length 0.

### 6.1. Schema-Driven Handling

A profile API might enforce these conventions:

| Field | Policy when unmatched | When JSON null | When valid type |
| --- | --- | --- | --- |
| `id` (required) | Report invalid data / cache miss | Report invalid data | Return ID string |
| `name` (required) | Do not silently substitute empty string | Handle per schema | Return string |
| `profile.email` (optional) | *Absent* state | *Explicit-null* state | Return validated email |
| `profile.phone` (optional) | No phone number | Node exists with null value | Return validated number |
| `tags` | Defined default or structural warning | Do not treat null as array | Return array, including empty array |

Avoid writing a blanket rule like “if nothing is there, substitute `[]`” for every field; doing so can mask critical schema errors.

### 6.2. Does Reading Multiple Paths Guarantee Consistency?

A single call `JSON.GET key path1 path2 ...` is **one Redis command**, so all paths are read from the document state at the moment that command executes, with no other writes interleaving between paths within that command.

If the client instead calls:

```redis
JSON.GET demo:json:lab:customer $.name
JSON.GET demo:json:lab:customer $.profile.email
```

another client can modify the document between the two reads. When multiple fields must correspond to **the same version of the same document**, reading in a single multi-path command is much easier to keep consistent.

Limitation: this does not create a snapshot across **multiple Redis keys**, multiple databases, or systems outside Redis.

## 7. Modern JSONPath Syntax vs. Legacy Path Syntax

Redis JSON supports `$`-prefixed paths per modern JSONPath, while also supporting **legacy path syntax** in many versions/deployments, such as `.profile.email`.

For `JSON.GET`, **the response shape depends on how the path is written**:

- Modern JSONPath starting with `$` is designed to allow matching multiple nodes, so results are expressed as an **array of matched values**.
- Legacy paths historically return a single node and behave differently on non-matches, particularly in variants not using modern JSONPath.
- When **mixing legacy paths and JSONPath in a single call**, responses become more complex and implementation-dependent. Do not mix them when designing a new parser.

**Lesson recommendation:** standardize all example commands and new APIs on `$`-prefixed paths, and test specifically against your running Redis JSON version. This keeps `[]`, `[null]`, `[[]]`, and multi-node results cleanly distinguishable.

### 7.1. Wildcards Can Return Many Values or None

```redis
JSON.GET demo:json:lab:customer $.orders[*].id
JSON.GET demo:json:lab:customer $.orders[*].discountCode
```

The first command may return:

```json
["o101", "o102"]
```

The second returns:

```json
[]
```

An unmatched wildcard query **does not mean** the `orders` array is completely empty. It may contain elements that simply lack the queried property. To distinguish these situations, read an additional appropriate path or rely on the application schema.

### 7.2. Multiple Paths Can Return Different Result Counts

```redis
JSON.GET demo:json:lab:customer $.orders[*].id $.orders[*].totalVnd $.orders[*].discountCode
```

With the sample data:

```json
{
  "$.orders[*].id": ["o101", "o102"],
  "$.orders[*].totalVnd": [120000, 250000],
  "$.orders[*].discountCode": []
}
```

Never assume result arrays from different JSONPaths **always have the same length**. If paths traverse non-uniform structures, some elements may fail to match. Zipping result arrays solely by index to build DTOs can misalign data.

If you need multiple attributes **from the same order**, select the whole object like `$.orders[*]` and parse each object rather than fetching individual fields and manually “zipping” the arrays.

## 8. Comparing Multi-Path JSON.GET and Multi-Key JSON.MGET

Two commands with similar names serve different query directions:

| Command | Use case | Scope |
| --- | --- | --- |
| `JSON.GET key path1 path2 ...` | Read **multiple paths in the same document** | One JSON Redis key |
| `JSON.MGET key1 key2 ... path` | Read **the same path** across multiple JSON documents | Multiple Redis keys |

Example creating two documents:

```redis
JSON.SET demo:json:lab:product:p101 $ '{"id":"p101","priceVnd":100000}'
JSON.SET demo:json:lab:product:p102 $ '{"id":"p102","priceVnd":200000}'
```

Read multiple fields on one product:

```redis
JSON.GET demo:json:lab:product:p101 $.id $.priceVnd
```

Read the same `priceVnd` field across two products:

```redis
JSON.MGET demo:json:lab:product:p101 demo:json:lab:product:p102 $.priceVnd
```

`JSON.MGET` returns one result **per key in the order requested**. With JSONPath, each result for an existing key represents the list of matched nodes; missing keys are represented by nil/null at that position according to client handling.

Do not confuse **multiple paths on one key** with **one path across multiple keys**. In Redis Cluster, multi-key commands are also subject to hash slot constraints depending on command/deployment; when reading multiple keys across a cluster, verify slot rules or coordinate requests client-side. `JSON.GET` touches only one key and therefore avoids multi-key slot issues.

## 9. Error Handling and Missing Key Scenarios

### 9.1. Distinguishing Valid Results From Redis Errors

| Case | Response type | Handling |
| --- | --- | --- |
| Key does not exist | Nil at Redis level | Return not found / cache miss per business logic |
| JSON key exists, path doesn't match | JSON text with `[]` or empty array in multi-path object | Mark *missing path* |
| Node present with JSON null | JSON text with `[null]` | Mark *explicit null* |
| Node present with wrong type | JSON text has node of unexpected type | Check schema; avoid silent coercion |
| Key is ordinary Redis String or non-JSON type | Data-type error | Investigate writer and key naming conventions; do not treat as cache miss |
| Client disconnected/timeout | Communication error | Retry/backoff per policy; do not infer path is absent |
| Redis server lacks `JSON.GET` | Unknown command error | Check Redis version and JSON capability |
| Malformed JSONPath expression | Path/query syntax error | Validate and restrict input expressions |

A query failing due to a Redis error **is not equivalent** to a successful query returning an empty list. If a system blindly converts every exception into `[]`, dashboards may show “no data” while Redis is actually failing.

### 9.2. Should You Call EXISTS Before JSON.GET?

`EXISTS key` checks whether the key exists at the moment it runs:

```redis
EXISTS demo:json:lab:customer
JSON.GET demo:json:lab:customer $.name
```

However, these are **two separate commands**. The key can be deleted or expire between `EXISTS` and `JSON.GET`. For read operations, it is usually better to call `JSON.GET` directly and distinguish Redis nil from JSON text for an existing key, avoiding an unnecessary round trip.

If **conditional read-and-update** is required, use transactions or scripts supported by your Redis JSON engine/server version rather than treating separate `EXISTS`/`JSON.GET` calls as an atomic lock.

### 9.3. JSON Null and Default Values

Choosing defaults must be an **explicit application schema policy**:

- `$.profile.phone` does not match: may mean the user has not registered a phone number.
- `$.profile.email` matches `null`: may mean the field exists with no value set.
- `$.active` matches `false`: this is a **valid value**, not “missing”.
- `$.counter` matches `0`: also a valid value, not a falsy value to ignore.

In Java/JavaScript, avoid logic relying purely on truthiness or `Optional.ofNullable` when you need to distinguish missing from JSON null.

## 10. Java: Reading Multiple JSONPaths with Spring Data Redis and Jackson

This example uses **Spring Data Redis** to dispatch a direct JSON command and **Jackson** to parse the JSON text. It assumes the project already has `StringRedisTemplate` and `ObjectMapper`, the server supports `JSON.GET`, and Redis permissions allow reading the key.

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisJsonMultiPathReader {
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;

    public RedisJsonMultiPathReader(
            StringRedisTemplate redis, ObjectMapper mapper) {
        this.redis = Objects.requireNonNull(redis);
        this.mapper = Objects.requireNonNull(mapper);
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public JsonNode read(String key) throws Exception {
        Object reply = redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "JSON.GET",
                utf8(key),
                utf8("$.id"),
                utf8("$.name"),
                utf8("$.profile.email"),
                utf8("$.profile.phone"),
                utf8("$.tags")
            )
        );

        // Redis nil: the entire document does not exist.
        if (reply == null) {
            return null;
        }

        // Depending on the driver, bulk strings may be returned as byte[].
        final String jsonText;
        if (reply instanceof byte[]) {
            jsonText = new String((byte[]) reply, StandardCharsets.UTF_8);
        } else if (reply instanceof String) {
            jsonText = (String) reply;
        } else {
            throw new IllegalStateException(
                "Unexpected JSON.GET reply type: " + reply.getClass()
            );
        }
        return mapper.readTree(jsonText);
    }
}
```

This code shows how to send **a single `JSON.GET` with multiple paths**. Raw command APIs and exact return shapes must be verified with integration tests against your Spring Data Redis/Lettuce/Jedis versions; libraries may also offer higher-level JSON APIs.

### 10.1. Interpreting Missing, Null, and Empty Arrays

Once you have the `JsonNode` from the multi-path reply, the application can handle it as follows:

```java
JsonNode result = reader.read("demo:json:lab:customer");

if (result == null) {
    System.out.println("Redis key does not exist");
} else {
    JsonNode phoneMatches = result.path("$.profile.phone");
    JsonNode emailMatches = result.path("$.profile.email");
    JsonNode tagsMatches = result.path("$.tags");

    // Each path result node must be an array.
    if (!phoneMatches.isArray() || !emailMatches.isArray()
            || !tagsMatches.isArray()) {
        throw new IllegalStateException("Unexpected JSON.GET result shape");
    }

    boolean phoneMissing = phoneMatches.size() == 0;
    boolean emailExplicitNull =
        emailMatches.size() == 1 && emailMatches.get(0).isNull();
    boolean tagsIsEmptyArray =
        tagsMatches.size() == 1
        && tagsMatches.get(0).isArray()
        && tagsMatches.get(0).size() == 0;

    System.out.println("phone missing = " + phoneMissing);
    System.out.println("email explicit null = " + emailExplicitNull);
    System.out.println("tags empty array = " + tagsIsEmptyArray);
}
```

With the sample data, all three boolean variables above evaluate to `true`. These are **three distinct states**, which cannot be collapsed into a single `null` comparison.

### 10.2. Defining Explicit Result Types in the Application

A domain model can distinguish:

```java
public enum JsonFieldState {
    MISSING,
    EXPLICIT_NULL,
    PRESENT_VALUE
}

public static JsonFieldState classify(JsonNode matches) {
    if (matches == null || !matches.isArray()) {
        throw new IllegalArgumentException("Expected JSONPath match array");
    }
    if (matches.isEmpty()) {
        return JsonFieldState.MISSING;
    }
    if (matches.size() == 1 && matches.get(0).isNull()) {
        return JsonFieldState.EXPLICIT_NULL;
    }
    return JsonFieldState.PRESENT_VALUE;
}
```

**Limitation of this helper:** when a wildcard JSONPath returns **multiple** values containing both `null` and non-null entries, the entire path cannot be classified with a single three-state enum without losing information. For paths that can match multiple nodes, keep the **list of results** and inspect each node individually.

### 10.3. Parsing the Returned Object by Path Name

Do not write code like:

```java
// Wrong: multi-path results are not a List<String> ordered by passed paths.
// List<String> fields = (List<String>) rawReply;
```

Instead, parse the JSON object and call `result.path("$.id")`, `result.path("$.name")`. If a Redis library already converts the result into a `Map`, still verify the **JSONPath array shape** and never assume every path has only one match.

## 11. Handling Multiple Paths Without Corrupting DTOs

### 11.1. Never Zip Multi-Path Arrays by Position When Structure Is Irregular

Suppose a document contains:

```json
{
  "orders": [
    {"id": "o1", "discountCode": "SUMMER"},
    {"id": "o2"},
    {"id": "o3", "discountCode": "VIP"}
  ]
}
```

If you query:

```redis
JSON.GET demo:json:lab:variable-orders $.orders[*].id $.orders[*].discountCode
```

the JSONPath response may contain:

```json
{
  "$.orders[*].id": ["o1", "o2", "o3"],
  "$.orders[*].discountCode": ["SUMMER", "VIP"]
}
```

The two arrays have **different lengths**. If the client pairs elements by index, it can mistakenly assign `VIP` to `o2` even though it belongs to `o3`.

Solution: to preserve field associations inside each element, read **the entire objects**:

```redis
JSON.GET demo:json:lab:variable-orders $.orders[*]
```

Then the client iterates through each object, determining which attributes are missing, which are null, and which have values without losing the link to `id`.

### 11.2. Creating Test Data for the Exercise Above

```redis
JSON.SET demo:json:lab:variable-orders $ '{"orders":[{"id":"o1","discountCode":"SUMMER"},{"id":"o2"},{"id":"o3","discountCode":"VIP"}]}'
JSON.GET demo:json:lab:variable-orders $.orders[*]
```

The client can parse an array of three objects. This is generally a safer pattern when an API returns a list of per-order DTOs.

### 11.3. Not Every Number Is a Java `int`

Redis JSON can hold large integers, floating-point numbers, and values requiring high precision. Jackson can read various numeric types. Never blindly call `asInt()` on every node, as large integers can overflow or floating-point values can truncate.

For currency, define units and precision/representation rules in the schema: e.g., `priceVnd` stored as an integer in Vietnamese dong or smallest currency unit. Redis JSON only stores data; it does not replace accounting transaction controls.

## 12. Performance and Consistency When Reading Multiple Paths

### 12.1. One Command Reduces Round Trips

If five attributes are needed from **the same key**, a single call:

```redis
JSON.GET demo:json:lab:customer $.id $.name $.active $.profile.city $.tags
```

reduces network round trips compared to five separate calls. That does not mean the operation is automatically five times faster. Redis still must evaluate each path expression, traverse matching structures, and serialize the output.

When performance matters, measure based on document size, path count, path depth, and matched node count. Wildcards can return thousands of nodes; large responses consume client bandwidth and RAM.

### 12.2. Reading Selected Fields Can Outperform Fetching the Full Document

For large JSON objects, fetching a few paths instead of the entire document reduces transferred bytes. However, if the API ultimately needs almost an entire object, requesting hundreds of individual paths can be more complex and expensive than reading the whole object at an appropriate path.

**Design around actual usage:**

- Profile summary API only needs `id`, `name`, `active`: request those paths.
- Order details API needs `orders[*]` objects: fetch the objects to preserve property relationships.
- Analytics API needs filtering/searching across many documents: consider a suitable index/search engine instead of manually looping `JSON.GET` across keys.

### 12.3. TTL Applies to the JSON Key

If a JSON key has a TTL:

```redis
EXPIRE demo:json:lab:customer 300
JSON.GET demo:json:lab:customer $.name $.profile.email
TTL demo:json:lab:customer
```

`JSON.GET` is a read operation and does not automatically renew TTL. Once the key expires prior to a query, `JSON.GET` returns nil at the Redis level, even though the paths existed in the prior cached entry.

Expiration on the **entire key** does not give child attributes independent TTLs. If fields require different lifetimes, design metadata or organize separate keys appropriately.

### 12.4. Reading From a Replica Can Return Stale Data

If an application reads from an asynchronous replica, a `JSON.GET` call can still receive an older JSON version not yet replicated from the primary. A single multi-path call ensures all paths come from the same read on the queried server, but it does not make replica data up to date.

If read-after-write consistency is required, route reads to the primary or apply a consistency strategy matching business requirements.

## 13. Security, Path Validation, and Integration Error Handling

### 13.1. Do Not Let Users Query Sensitive Paths Arbitrarily

A “multi-path read” API can inadvertently allow clients to request sensitive fields like internal tokens, permission flags, or payment info. Never accept arbitrary lists of JSONPaths directly from users and forward them straight to Redis without authorization controls.

Recommended practices:

1. Define a **path allowlist** per endpoint/role.
2. Check document access permissions by tenant and user identity.
3. Limit path count, wildcard complexity, and response size.
4. Do not write sensitive JSON payloads into error logs.
5. Use Redis ACLs, TLS, and proper access configurations; never treat key namespaces as an authorization mechanism.

### 13.2. Classifying Errors by Type

For example, a Java service can define explicit states:

| Application status | Detection source | Suggested action |
| --- | --- | --- |
| `DOCUMENT_NOT_FOUND` | Redis returns nil for key | Cache miss/not found or reload from source |
| `PATH_NOT_FOUND` | JSONPath matches 0 nodes | Check whether the field is optional |
| `EXPLICIT_NULL` | JSONPath matches JSON null | Follow schema policy |
| `SCHEMA_MISMATCH` | Wrong node type or required path unmatched | Alert on bad data; avoid silent coercion |
| `REDIS_WRONGTYPE` | Key is not Redis JSON | Investigate writers and key conventions |
| `REDIS_UNAVAILABLE` | Timeout/connection loss | Bounded retry, appropriate fallback |

Separating these statuses prevents observability systems from falsely reporting “customer not found” simply because Redis is down.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing JSON with `SET` then calling `JSON.GET` | Wrong key type; JSON commands don't parse Strings | Use `JSON.SET` or parse String from `GET` |
| Assuming `JSON.GET key $.name` returns plain `"An"` | Shape mismatch in parser | Modern JSONPath returns a result array |
| Assuming multiple paths return multiple Redis replies | Incorrect read/decoding | One JSON text object mapping path → array |
| Treating `[]` and `[null]` identically | Loses absent vs. explicit-null distinction | Check match count first, then node type |
| Treating `[[]]` as “missing path” | Loses distinction of empty array present | Distinguish outer match array from value array |
| Treating Redis nil as literal `"null"` text | Parse errors or fabricated data | Check nil reply before parsing |
| Mixing modern JSONPath and legacy paths carelessly | Unpredictable shapes, parser fragility | Standardize on `$` and test per version |
| Using `$.orders[*].fieldA` and `fieldB` and zipping by index | Misaligned attributes when fields are missing | Fetch whole objects via `$.orders[*]` |
| Reading 5 paths in 5 commands assuming one snapshot | Another client can mutate in between | Read in one `JSON.GET` when single-key consistency matters |
| Assuming `JSON.GET` extends TTL | Cache expires unexpectedly | Design key-level TTL policy separately |
| Catching all errors and returning `[]` | Masks connection failures and `WRONGTYPE` | Distinguish valid results from exceptions |
| Returning unvetted JSONPath results | Leaks sensitive fields | Allowlist paths and enforce document authorization |
| Assuming every numeric node fits Java `int` | Overflow or precision loss | Validate schema and numeric types |

## 15. Redis CLI Hands-On Exercises

Run on a JSON-capable Redis instance. Examples affect only `demo:json:lab:` keys. Never copy `DEL`/`JSON.SET` commands onto production data.

### Exercise 1. Reading two existing paths

```redis
JSON.GET demo:json:lab:customer $.id $.name
```

**Expected:** the result is a JSON object with two keys `$.id` and `$.name`; each maps to a single-element array containing `"u42"` and `"An"`, respectively.

### Exercise 2. Distinguishing missing path and JSON null

```redis
JSON.GET demo:json:lab:customer $.profile.email $.profile.phone
```

**Expected:** `$.profile.email` matches `[null]`, while `$.profile.phone` matches `[]`. Why shouldn't the client convert both into Java `null`?

### Exercise 3. Empty array

```redis
JSON.GET demo:json:lab:customer $.tags
```

**Expected:** the result is `[[]]`, because the path matches one node whose value is an empty array.

### Exercise 4. Wildcard returning multiple nodes

```redis
JSON.GET demo:json:lab:customer $.orders[*].id $.orders[*].totalVnd
```

**Expected:** results contain arrays `["o101","o102"]` and `[120000,250000]`. One path can match multiple nodes, not necessarily just one.

### Exercise 5. Nonexistent Redis key

```redis
DEL demo:json:lab:missing
JSON.GET demo:json:lab:missing $.id $.name
```

**Expected:** nil at the Redis reply level; not the object `{"$.id":[],"$.name":[]}`.

### Exercise 6. Nodes with values false, 0, and empty string

```redis
JSON.SET demo:json:lab:values $ '{"enabled":false,"count":0,"label":""}'
JSON.GET demo:json:lab:values $.enabled $.count $.label
```

**Expected:** three valid values `[false]`, `[0]`, and `[""]`, respectively. No path is missing.

### Exercise 7. JSON.MGET is not multi-path JSON.GET

```redis
JSON.SET demo:json:lab:product:p101 $ '{"id":"p101","priceVnd":100000}'
JSON.SET demo:json:lab:product:p102 $ '{"id":"p102","priceVnd":200000}'
JSON.MGET demo:json:lab:product:p101 demo:json:lab:product:p102 $.priceVnd
```

**Expected:** results contain entries corresponding to the two keys, showing prices at the same path. Compare with `JSON.GET key $.id $.priceVnd`: which reads multiple keys and which reads multiple paths?

### Exercise 8. Do not zip wildcard arrays of different lengths

```redis
JSON.SET demo:json:lab:variable-orders $ '{"orders":[{"id":"o1","discountCode":"SUMMER"},{"id":"o2"},{"id":"o3","discountCode":"VIP"}]}'
JSON.GET demo:json:lab:variable-orders $.orders[*].id $.orders[*].discountCode
JSON.GET demo:json:lab:variable-orders $.orders[*]
```

**Expected:** the first command yields three IDs but only two `discountCode` values. The second command returns three complete objects for per-order client processing.

### Exercise 9. TTL and disappearing keys

```redis
JSON.SET demo:json:lab:ttl $ '{"name":"An"}'
EXPIRE demo:json:lab:ttl 30
JSON.GET demo:json:lab:ttl $.name
TTL demo:json:lab:ttl
```

**Expected:** reading JSON does not renew TTL. After expiration, `JSON.GET` returns nil at the Redis level even though `$.name` previously existed.

## 16. Design Scenario: Customer Profile API

A `shop` service stores a JSON document at:

```text
prod:shop:customer:u42:profile
```

The frontend needs `id`, `name`, `profile.email`, `profile.phone`, and `tags`. Specifically:

- `id` and `name` are required.
- `profile.email` may be `null` when the user has not confirmed an email.
- `profile.phone` may not exist yet when no phone number is registered.
- `tags`, if present, must be an array, and an empty array is valid.

An appropriate Redis call:

```redis
JSON.GET prod:shop:customer:u42:profile $.id $.name $.profile.email $.profile.phone $.tags
```

### 16.1. API Handling Contract

1. If Redis returns nil: handle as **no cached document**, falling back to the primary data source or returning not found per contract.
2. If `$.id` or `$.name` returns `[]`: report missing/invalid schema rather than serving a response missing an identifier.
3. If `$.profile.email` returns `[null]`: preserve the explicit-null state per policy.
4. If `$.profile.phone` returns `[]`: preserve the absent state if business logic distinguishes it.
5. If `$.tags` returns `[[]]`: return an empty tags list; do not treat it as a missing path.
6. If another JSONPath unexpectedly returns multiple nodes for a scalar field: treat it as a schema error or follow an explicit contract.
7. If Redis fails: do not return “no data” as if the query succeeded; classify the error for alerting and proper fallback.

### 16.2. Architecture Questions

- Under concurrent profile updates, what does reading five paths in one `JSON.GET` guarantee? What remains unguaranteed when the primary database and Redis update independently?
- If `tags` is empty, why does `[[]]` differ from `[]`?
- If `orders[*].couponCode` matches fewer elements than `orders[*].id`, why can't the two lists be paired by index?
- When should you read whole objects instead of multiple subpaths?
- If the system runs a Redis server that does not support `JSON.GET`, should you store JSON in a String and parse in Java or deploy Redis JSON?
- Why shouldn't the frontend be allowed to send arbitrary JSONPaths to query a document containing sensitive data?

## 17. Pre-Production Checklist

1. **Correct data type:** keys are stored as Redis JSON, not plain JSON text inside Redis Strings.
2. **Version support:** the server supports `JSON.GET`; clients and ACLs support current calls.
3. **Standardized paths:** prefer `$`-prefixed JSONPath for consistent match-array semantics.
4. **Distinguish three layers:** Redis nil, JSON text, and selected JSON nodes.
5. **Handle all states:** unmatched path `[]`, null node `[null]`, empty array node `[[]]`.
6. **Do not drop falsy values:** `false`, `0`, and `""` can all be valid data.
7. **Do not mis-zip arrays:** multiple wildcards can return different match counts.
8. **Pick the right command:** `JSON.GET` for multiple paths on one key; `JSON.MGET` for one path across multiple keys.
9. **Use one command when a single-key snapshot is needed:** multiple JSONPaths in one `JSON.GET` instead of consecutive GETs.
10. **Bound queries:** control path counts, wildcards, result sizes, and Redis latency.
11. **Schema-validated DTO mapping:** verify match counts, types, and required fields before returning from the API.
12. **TTL policy:** reading JSON does not extend key lifetime; handle cache misses upon expiration.
13. **Security:** path allowlists, tenant/role checks, and no sensitive payloads in logs.
14. **Explicit error handling:** never turn type mismatches, timeouts, or unknown commands into empty arrays.
15. **Integration tests:** verify response shapes on your actual Redis JSON/RESP and Java driver versions, especially during server upgrades.

**Conclusion:** When multiple attributes are needed from **a single Redis JSON document**, `JSON.GET` with multiple JSONPaths reduces round trips and returns results keyed by path. The hard part is not the syntax, but distinguishing **missing keys**, **unmatched nodes**, **null-valued nodes**, and **empty-array nodes**. With clear schema contracts and a Java parser handling each layer properly, Redis applications can read JSON efficiently without losing data semantics.
