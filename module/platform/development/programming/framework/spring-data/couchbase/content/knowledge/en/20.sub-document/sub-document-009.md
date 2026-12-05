# Missing Fields, Type Mismatches, and Path Errors

## 1. Why Can One Small JSON Path Break a Business Flow?

In the **SPRING_DATA_COUCHBASE** module, applications build their Couchbase data access layer with Spring Data: document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs. When you only need to read or edit a few fields of a JSON document, the **Sub-document KV API** from the Couchbase Java SDK uses `lookupIn` and `mutateIn` to avoid transferring the full body.

Yet path-based operations require a clear grasp of **current document state and data types**. The exact same request:

```java
MutateInSpec.upsert("profile.contact.phone", "+84-901-234-567")
```

can succeed on one document and fail on another because:

- `profile.contact` does not exist yet;
- `profile.contact` is a string instead of an object;
- the application misspelled `contact` as `contcat`;
- the document key does not exist;
- the JSON body holds an older schema;
- the JSON field has a different name due to Spring Data `@Field` or a custom converter.

These are **distinct root causes** and cannot be solved with a catch-all block that enables `createPath()` or turns everything into `upsert`.

> **Rule:** Reading a document does not mean every path is valid; a non-existent path is not JSON null; a JSON type mismatch is not invalid path syntax; and a single failing spec inside `mutateIn` makes **the entire mutation on that document fail**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **missing document**, **missing path**, **JSON null**, **type mismatch**, **already exists**, and **invalid path**.
2. Use `LookupInSpec.get`, `exists`, `count`, and `LookupInResult` under per-spec error semantics.
3. Explain `PathNotFoundException`, `PathExistsException`, `PathMismatchException`, `PathInvalidException`, and path depth/length errors.
4. Select `insert`, `replace`, `upsert`, `remove`, and `createPath()` according to the data contract.
5. Know when schema fixes or migrations are required instead of retrying or creating parents.
6. Handle atomic multi-spec `mutateIn`, keeping JSON unchanged when one spec fails.
7. Combine CAS and error classification when multiple writers operate concurrently.
8. Check differences among Java property names, JSON paths, mapping converters, and SQL++ `MISSING`/`NULL`.
9. Design typed adapters, logging/metrics, reactive error handling, and integration tests.

## 2. Sample Document: One Key, Many Edge Cases

Suppose bucket `shop`, scope `app`, collection `customers` stores key `customer::42`. JSON body:

```json
{
  "_class": "customer-document",
  "schema_version": 2,
  "profile": {
    "display_name": "Lan Nguyen",
    "email": null,
    "contact": {
      "phone": "+84-901-234-567"
    },
    "address": {
      "city": "Da Nang",
      "postal_code": "550000"
    }
  },
  "preferences": {
    "locale": "vi-VN",
    "notifications": false
  },
  "stats": {
    "visits": 41
  },
  "tags": ["member", "online"],
  "orders": [
    {
      "order_id": "order::1",
      "status": "PAID"
    },
    {
      "order_id": "order::2",
      "status": "SHIPPED"
    }
  ],
  "settings": {
    "display.name": "Display Name"
  }
}
```

Note these states:

| Path | State | Easy to Confuse With |
| --- | --- | --- |
| `profile.display_name` | Exists, string | Java property name may be `displayName`. |
| `profile.email` | Exists, JSON `null` | Not MISSING. |
| `profile.contact.phone` | Exists, string | Parent `profile.contact` is an object. |
| `profile.contact.mobile` | **MISSING** | Not JSON null. |
| `profile.contacts.mobile` | **MISSING** because parent `contacts` is absent | Do not conflate with a missing leaf when parent exists. |
| `preferences.notifications` | Exists, boolean `false` | Not a missing field. |
| `stats.visits` | Exists, number `41` | Not string `"41"`. |
| `tags` | Exists, array | Not a JSON object. |
| `orders[1].status` | Exists, string | Index 1 can shift when the array is modified. |
| Literal key `display.name` inside `settings` | Exists, key contains literal dot | Not nested `settings.display.name`. |

Key `customer::42` **is not inside the body**. CAS, expiry/TTL, and other server metadata also live outside the JSON body; never attempt to access them with guessed paths.

### 2.1. Three Questions Before Any Sub-document Operation

1. **Does the outer document exist in the right bucket/scope/collection and key?**
2. **Is the JSON path syntactically valid per grammar and compatible with the actual JSON tree?**
3. **Does the operation require the path to exist or be absent, and is the stored value the right type?**

A `false` answer to question 1, 2, or 3 leads to a different error class and recovery strategy.

## 3. Three-Layer Error Model

```mermaid
flowchart TD
    A["Sub-document request"] --> B{"Valid keyspace and key?"}
    B -->|"No"| C["DocumentNotFound / collection-routing error"]
    B -->|"Yes"| D{"Does body support JSON subdoc?"}
    D -->|"No"| E["DocumentNotJson"]
    D -->|"Yes"| F{"Is path syntactically valid?"}
    F -->|"No"| G["PathInvalid / PathTooDeep / path limits"]
    F -->|"Yes"| H{"Are JSON tree and operation compatible?"}
    H -->|"Missing path/parent"| I["PathNotFound"]
    H -->|"Wrong parent / target type"| J["PathMismatch"]
    H -->|"Insert over path or unique duplicate"| K["PathExists"]
    H -->|"Yes"| L["Execute operation"]
```

This diagram illustrates typical error groups, **not** Couchbase Server's fixed internal check order. A request may also be stopped by CAS mismatch, timeout, RBAC, durability, or serializers before reaching JSON path evaluation.

### 3.1. Quick Diagnostic Table

| Error Group | Trigger Example | Never Handle By |
| --- | --- | --- |
| Document not found | Key `customer::404` absent | Creating a field path and assuming the document is valid. |
| `PathNotFound` | `get("profile.unknown")`; `replace` on missing field; `upsert` with missing parent | Infinite retries or blaming the network. |
| `PathExists` | `insert("profile.display_name", ...)` when field already exists | Blindly overwriting via upsert if business rules allow create-once. |
| `PathMismatch` | `arrayAppend("profile", ...)` when `profile` is an object | Using `createPath()` to turn an object into an array. |
| `PathInvalid` | `arrayInsert("tags", List.of("x"))` missing target index | Editing JSON data when the bug is path syntax. |
| `DocumentNotJson` | Sub-doc access on a binary/non-JSON document | Changing the path repeatedly. |
| Too deep / too big | JSON path too deep or too long | Raising retry counts and ignoring protocol limits. |
| Decoder error | `contentAsObject` on a string field | Assuming it was a server `PathMismatch`. |
| CAS mismatch | Document changed between lookup and mutate | Retrying the same business decision without re-reading. |
| Ambiguous timeout | Server may have written, response lost | Immediately resending `increment`/`arrayAppend`. |

Note: exact top-level and cause exception names depend on Java SDK version and where the error occurs. This lesson classifies **by semantics**, not message strings.

## 4. Distinguishing **MISSING**, **NULL**, and "Empty" Values

The four JSON documents below **are not equivalent**:

```json
{"profile": {}}
```

```json
{"profile": {"email": null}}
```

```json
{"profile": {"email": ""}}
```

```json
{"profile": {"email": false}}
```

In order:

1. No `email` key → `MISSING`.
2. `email` key exists with JSON `null`.
3. `email` key exists with empty string.
4. `email` key exists with boolean `false`.

Likewise, `0`, `[]`, and `{}` are real existing values. Never check Java `if (value == null)` to conclude a JSON path is MISSING: converters, nullable fields, and deserializers can collapse several states at the application layer.

### 4.1. Impact on Write Operations

| `profile.email` State | `insert` | `replace` | `upsert` | `remove` |
| --- | --- | --- | --- | --- |
| MISSING, `profile` parent exists | Creates field | Fails | Creates field | Fails |
| JSON null | Path **already exists**; insert fails | Replaces | Replaces | Deletes to MISSING |
| Empty string | Path already exists | Replaces | Replaces | Deletes |
| Boolean false | Path already exists | Replaceable in JSON | Replaceable in JSON | Deletes |

Being **replaceable** in KV does not mean the entity contract or business logic allows it. Replacing a boolean with a string can break Spring Data deserialization.

### 4.2. Why Not Use `upsert` Everywhere?

`upsert` allows both creation and overwriting, which can mask missing data caused by migrations or buggy producers. For mandatory V2 fields, `replace` catches anomalies early. For create-**once** fields, `insert` catches duplicate requests and races.

Choose API semantics based on **business intent**, not whichever operation throws fewest errors.

## 5. `LookupInSpec.exists`: Checking Whether a Path Exists

When you only need to know if a field is present:

```java
import java.util.List;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.LookupInResult;

LookupInResult result = customers.lookupIn(
    "customer::42",
    List.of(
        LookupInSpec.exists("profile.email"),
        LookupInSpec.exists("profile.contact.mobile"),
        LookupInSpec.exists("preferences.notifications")
    )
);

boolean hasEmail = result.exists(0);  // true: JSON null
boolean hasMobile = result.exists(1); // false: MISSING
boolean hasNotifications = result.exists(2); // true: false value
```

In `LookupInResult`, indexes `0`, `1`, and `2` are **spec positions in the request**, not JSON array indexes.

**Meaning:** `exists(0) == true` does not guarantee `email` holds a valid string; it only confirms the path is present. From `exists` alone you cannot infer the value, JSON type, or whether the email was verified.

### 5.1. Path Existence vs. Document Existence

```java
// SDK KV document existence:
boolean docExists =
    customers.exists("customer::42").exists();
```

differs from:

```java
// SDK Sub-document path existence:
boolean fieldExists = customers.lookupIn(
    "customer::42",
    List.of(LookupInSpec.exists("profile.email"))
).exists(0);
```

The first asks whether a key has a document; the second asks whether a field exists inside **an already found** document. If the outer document does not exist, `lookupIn` does not return a `LookupInResult` with all `exists=false`; you must handle the document-level error.

## 6. `LookupInSpec.get` and Missing-Path Errors

Reading an existing field:

```java
LookupInResult r = customers.lookupIn(
    "customer::42",
    List.of(
        LookupInSpec.get("profile.display_name")
    )
);

String name = r.contentAs(0, String.class);
```

If you request:

```java
LookupInResult r = customers.lookupIn(
    "customer::42",
    List.of(
        LookupInSpec.get("profile.contact.mobile")
    )
);

String mobile = r.contentAs(0, String.class);
```

`mobile` does not exist in the fixture, so `contentAs(...)` throws `PathNotFoundException`. Java SDK documentation highlights that this error surfaces when **reading content from `LookupInResult`**; do not assume `lookupIn` itself always throws immediately on a missing path.

### 6.1. Use `exists` When Optional Fields May Be Absent

```java
LookupInResult r = customers.lookupIn(
    "customer::42",
    List.of(
        LookupInSpec.exists("profile.contact.mobile")
    )
);

if (!r.exists(0)) {
    // Per domain policy: no mobile present.
} else {
    // If value is needed, run get or build an appropriate read spec.
}
```

`exists` avoids treating MISSING as an exception for **optional fields**. However, running `exists` first and `get` in a second request introduces a race: another writer may add or remove the field in between. When checking a condition before updating from a snapshot, use CAS from the read result and re-verify on conflict.

### 6.2. Never Catch `PathNotFound` and Return Blind Defaults

If `profile.contact.phone` is required in V2, catching the error and returning `""` or `"unknown"` hides data corruption. A read API should distinguish:

- Document key does not exist.
- Document exists, optional field missing.
- Document exists, required field missing.
- Field exists with the wrong JSON type.
- Field holds valid or invalid JSON null.

Fallback policies belong in the domain service, not every generic DAO.

## 7. Multiple Lookup Specs: One Request, **Per-Spec** Independent Errors

This is a critical difference from `mutateIn`:

- `LookupInSpec`s in a single `lookupIn` execute **against the same document version**.
- One lookup spec missing its path **does not invalidate** other successful lookup specs in the same response.
- In Java, reading a failed spec via `contentAs` throws that spec's error.
- `LookupInResult.exists(index)` returns a boolean reflecting existence for that path/spec.

Example:

```java
LookupInResult r = customers.lookupIn(
    "customer::42",
    List.of(
        LookupInSpec.get("profile.display_name"), // index 0: present
        LookupInSpec.get("profile.contact.mobile"), // index 1: MISSING
        LookupInSpec.exists("profile.email")       // index 2: true
    )
);

String name = r.contentAs(0, String.class);
boolean emailPathExists = r.exists(2);

// Read the missing path only inside try so other results are not hidden.
try {
    r.contentAs(1, String.class);
} catch (com.couchbase.client.core.error.subdoc.PathNotFoundException ex) {
    // Optional mobile field is absent.
}
```

Inline fully qualified `catch` blocks are verbose; in real projects import `PathNotFoundException` directly. Test your active SDK version's exact behavior, as per-spec status handling is easy to confuse with top-level errors.

### 7.1. Avoiding Misconceptions

"Independent lookup specs" does **not** mean the three reads happened at three separate times. They read the same document version for that request. Yet once the response reaches the client, another writer can still change the document; `LookupInResult.cas()` can guard a follow-up conditional mutate.

### 7.2. `LookupInSpec.count` Is Not for Checking String Fields

```java
LookupInResult r = customers.lookupIn(
    "customer::42",
    List.of(
        LookupInSpec.count("tags")
    )
);

int count = r.contentAs(0, Integer.class);
```

`count` counts elements in an array or object per SDK semantics. Calling `count` on a scalar/string instead of a valid container returns a type/path error; do not treat it like an empty array with count 0.

## 8. `PathNotFound` Has **Multiple Contexts**, Not Just One

Examples on fixture `customer::42`:

| Request | Reason Path Is Missing |
| --- | --- |
| `get("profile.no_such_field")` | Lookup target does not exist. |
| `replace("profile.contact.mobile", "...")` | Replace target has not been created yet. |
| `remove("profile.contact.mobile")` | Remove target does not exist. |
| `upsert("profile.contacts.mobile", "...")` | Parent `profile.contacts` does not exist. |
| `insert("profile.contacts.mobile", "...")` | Parent missing even though leaf to insert is new. |
| `get("orders[999].status")` | Array element at that index does not exist (operation-specific error). |
| `lookupIn` on nonexistent key | **Different**: document-level not found, not path-level. |

The same `PathNotFound` can drive two opposite domain decisions:

- Missing optional field: normal state, e.g., customer has not added a secondary phone.
- Missing required field: producer/schema bug requiring metrics and migration.

### 8.1. Target Path Missing, Parent Present

JSON:

```json
{"profile": {"contact": {}}}
```

`MutateInSpec.insert("profile.contact.phone", "123")` succeeds. `replace` and `remove` on that field fail because the field does not exist.

### 8.2. Parent Missing

JSON:

```json
{"profile": {}}
```

`insert("profile.contact.phone", "123")` and `upsert("profile.contact.phone", "123")` fail because `contact` is absent and the spec **does not** enable parent creation. Consider `createPath()` if the schema permits creating `contact`.

### 8.3. Never Create Paths "to Fix" a Missing Document

`createPath()` creates **parent JSON paths** inside a document; it does not create new document keys by default. Outer document creation uses `Collection.insert`/`upsert` or `MutateInOptions.storeSemantics(...)` per SDK contract.

Never create a new customer holding only `contact.phone` if the domain requires ID, status, type hint, schema version, and other mandatory fields.

## 9. `createPath()` Is a Conditional Option, Not a Cure-All

The Java SDK supports `createPath()` on specs like `insert`, `upsert`, and compatible array/counter operations.

Creating `profile.contacts.mobile` when `contacts` is absent:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.upsert(
            "profile.contacts.mobile", "+84-902-222-333")
            .createPath()
    )
);
```

The server creates the parent `contacts` object and writes `mobile`, provided all ancestors exist with valid types.

### 9.1. Do Not Turn a Scalar Into an Object with `createPath()`

If JSON is:

```json
{
  "profile": {
    "contacts": "only-phone"
  }
}
```

`contacts` **already exists** as a string. `upsert("profile.contacts.mobile", value).createPath()` cannot convert a string into an object without losing data. This is a `PathMismatch` / schema conflict needing explicit migration.

### 9.2. Do Not Let Typos Spawn New JSON Branches

```java
// "contcats" is a typo for "contacts".
MutateInSpec.upsert(
    "profile.contcats.mobile", "+84-901-111-111")
    .createPath();
```

Enabling `createPath()` turns the typo into **a brand-new valid field** and the request succeeds. That is worse than `PathNotFound` because developers lose the fail-fast signal.

Prevention:

- Use constant JSON paths or typed adapters, never query parameters.
- Assert exact raw JSON in tests, not only repository round-trips.
- Audit unknown fields, key naming, and `schema_version` during migrations.
- Use `replace` for required fields that must already exist.
- Do not enable `createPath()` across every update indiscriminately.

### 9.3. Not Every Spec Supports Path Creation

`replace` and `remove` inherently require an existing path; never assume they offer `createPath()` like `upsert`. `arrayInsert` has a special restriction: current Javadoc warns the server does not support `createPath` for `ArrayInsert` even though a deprecated method may exist.

Verify signatures against your **resolved** Java SDK before chaining fluent calls.

## 10. `PathExists`: Path Already Exists or Duplicate Unique Value

A field holding JSON null still **exists**. Thus:

```json
{"profile":{"email":null}}
```

and:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.insert(
            "profile.email", "lan@example.test")
    )
);
```

fail with `PathExists`: `email` already exists, even though its value is null.

### 10.1. Distinguishing Insert, Upsert, and Replace

| Path State | `insert` | `upsert` | `replace` |
| --- | --- | --- | --- |
| Field MISSING, parent exists | Creates | Creates | Fails |
| Field exists as null | Fails exists | Replaces null | Replaces null |
| Field exists as string/int/object | Fails exists | Replaces value | Replaces value |
| Parent missing | Fails unless `createPath` applies | Fails unless `createPath` applies | Fails |
| Parent wrong type | Fails mismatch | Fails mismatch | Fails mismatch |

**Never** catch `PathExists` and blindly switch to `upsert` everywhere. When business rules require create-once (verification tokens, immutable links), overwriting is a security or data bug.

### 10.2. `arrayAddUnique` Can Return `PathExists`

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.arrayAddUnique(
            "tags", "member")
    )
);
```

`"member"` is already inside `tags`, returning `PathExists` under add-unique semantics. That indicates a **duplicate value**, not that a JSON object field `tags.member` exists.

`arrayAddUnique` is not a unique constraint on an object property. It also has limits on arrays containing JSON objects, floats/arrays, and ordering; never use it to enforce unique `order_id`s in an array of objects.

## 11. `PathMismatch`: The JSON Tree Does Not Match the Path

`PathMismatch` does not mean a path string had bad dots; it means **the path expects one container type while stored JSON holds another**, or the operation requires a number/array incompatible with the field.

### 11.1. Object Treated as Array

Fixture:

```json
{"profile":{"display_name":"Lan"}}
```

Command:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.arrayAppend(
            "profile", List.of("new"))
    )
);
```

fails because `profile` is an object, not an array. `createPath()` cannot fix **an existing parent of the wrong type**.

### 11.2. Array Treated as Object

Fixture:

```json
{"tags":["member","online"]}
```

Path `tags.member` tries to access field `member` inside an object, yet `tags` is an array. This is a mismatch (Couchbase docs use a similar example for `PathMismatch`).

To read an array element, use bracket indexing: `tags[0]`. To check membership, use `arrayAddUnique` within its limits or SQL++ `ANY` for value queries; never write `tags.member`.

### 11.3. Scalar Treated as Object

Fixture:

```json
{"profile":{"contact":"123"}}
```

`replace("profile.contact.phone","456")` cannot traverse into a string as an object. Fix the **schema representation** or path, not by adding retries.

### 11.4. Counter Type Mismatch

Fixture:

```json
{"stats":{"visits":"41"}}
```

`increment("stats.visits",1)` does not parse string `"41"` into an integer. This is a type conflict requiring producer fixes or migration to an actual JSON number.

### 11.5. JSON Null Is Incompatible with Deeper Traversal

If `profile.contact = null`, path `profile.contact.phone` expects `contact` to be an object while its current value is null. Do not treat it like a MISSING parent to auto-create an object. Distinguish via raw JSON readback and a migration policy.

## 12. `PathInvalid`: Invalid Syntax or Wrong Path Shape for the Operation

`PathInvalidException` relates to **path grammar or shape required by an operation**, even when the JSON body is completely valid.

Array insert with wrong path shape:

```java
// Wrong: arrayInsert requires the path to end with an array index.
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.arrayInsert(
            "tags", List.of("vip"))
    )
);
```

Valid form inserting before index 1 of an existing array:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.arrayInsert(
            "tags[1]", List.of("vip"))
    )
);
```

Conversely, `MutateInSpec.insert("profile.contact.phone", value)` targets an **object field**, not array element insertion. For append/prepend, pick the corresponding array API.

### 12.1. Out-of-Bounds Index Differs from Invalid Grammar

A path like `tags[999]` is **syntactically valid**, yet the index exceeds array length. The actual error is path/index not found or an operation-specific subdoc status depending on SDK version. Do not label every out-of-range index `PathInvalid`.

### 12.2. Path Length and Depth Limits

Current Sub-document path documentation highlights these limits:

- Maximum path length around **1,024 characters** per documented protocol limits.
- Path depth around **32 levels**.
- Overly deep JSON bodies can trigger `DocumentTooDeepException`.
- Field names with special characters must use valid path and JSON-string escaping.
- Do not exceed the **16-spec** limit per request.

Check exact server/SDK limits in your environment, and avoid deeply nested paths or paths built dynamically from untrusted input.

### 12.3. Empty Root Path Is a Special Case

In certain specs, `""` represents the **root body**, not an empty/missing field name. It is an API feature for specific use cases, not a fix for leaf `PathNotFound`.

Never call `replace("", partialObject)` when you only intend to update one field; that replaces the entire body and discards out-of-scope fields.

## 13. Escaping: Keys Containing Dots, Brackets, or Backticks

In JSON:

```json
{
  "settings": {
    "display.name": "Display Name",
    "theme[old]": true
  }
}
```

Keys `display.name` and `theme[old]` are **literal object property names**. The path:

```text
settings.display.name
```

does not address literal key `display.name`. The dot is parsed as a separator between two object levels.

Couchbase Sub-document paths support **backtick** quoting for components, e.g.:

```text
settings.`display.name`
settings.`theme[old]`
```

Java example:

```java
String path = "settings.`display.name`";

LookupInResult r = customers.lookupIn(
    "customer::42",
    List.of(LookupInSpec.get(path))
);

String value = r.contentAs(0, String.class);
```

Backticks inside Java string literals need no escaping like quotes, yet if a field name contains quotes, backslashes, or backticks **inside the key**, apply both JSON-string escaping and path grammar rules. In path grammar, literal backticks use double-backtick escaping.

### 13.1. Special-Character Key Errors Masquerade as Missing Paths

If code sends `settings.display.name` instead of backtick-quoting literal key `display.name` inside `settings`, the server reports `PathNotFound` because `settings.display` does not exist. The document is not missing the field; **the code used the wrong path**.

Never treat that error as a cue to create `settings.display` with `createPath()`; doing so creates **a second field** alongside the existing literal key.

### 13.2. Avoid Building Paths from User Input

Never do this:

```java
String path = "profile." + userFieldName;

customers.mutateIn(
    customerId,
    List.of(
        MutateInSpec.upsert(path, userValue)
            .createPath()
    )
);
```

Clients can pick wrong keys, bypass permissions, inject arbitrary fields, or target `roles`/`schema_version`. Use typed methods and domain-whitelisted paths.

## 14. `DocumentNotJson` and Document-Level Errors

The Sub-document API operates on JSON bodies. If a key stores a **binary document** or non-JSON content, path access throws `DocumentNotJsonException`.

This is not `PathNotFound`. The document **exists**, yet its body is not JSON parseable by the Sub-document engine.

Similarly:

- `DocumentNotFoundException`: outer key does not exist.
- `CollectionNotFoundException` / scope-bucket errors: wrong routing or configuration.
- Permission/authentication error: SDK user lacks required permissions.
- CAS mismatch: version changed between read and write.
- Timeout: infrastructure failure or unknown outcome.
- Durability error: cluster/replicas cannot satisfy write durability.

Never call `createPath()` to handle a binary document, and never "recreate" a missing key when the service was routed to the wrong collection.

### 14.1. Verify Keyspace Before Modifying Data

If repository `findById` returns an entity yet SDK `lookupIn` reports document missing, verify:

1. Are the buckets identical?
2. Are the scope and collection identical?
3. Does the entity key generator prepend a prefix or tenant ID?
4. Are dev/staging/prod environments mixed?
5. Does the SDK account have permissions on the collection?
6. Did TTL expire the document between reads?

Confirm the routing contract before retrying or creating documents.

## 15. Client Encoding/Decoding Errors vs. Server JSON Path Mismatches

Suppose `profile.display_name` is a valid string:

```java
LookupInResult r = customers.lookupIn(
    "customer::42",
    List.of(
        LookupInSpec.get("profile.display_name")
    )
);

String name = r.contentAs(0, String.class);
```

Reading with an incompatible Java target type:

```java
// Invalid: JSON is a string, not a JSON object.
var asObject = r.contentAsObject(0);
```

causes a client-side decoding/mapping failure, not necessarily a server `PathMismatchException`. The server found the path and returned the raw JSON string, yet the application asked to decode it into the wrong Java type.

### 15.1. Three Layers to Distinguish

| Layer | Example | What to Fix |
| --- | --- | --- |
| Server path traversal | `profile.contact.phone` when `contact` is a string | Schema / path. |
| Server operation/value validation | `arrayAppend` on object; counter on string | Operation / type contract. |
| Client decoding/mapping | `contentAsObject` on JSON string | Target Java type / serializer. |

Spring Data converters can also fail when entity field types disagree with stored JSON; that failure belongs to **the mapping pipeline**, even if the root cause was a raw SDK mutation writing the wrong path or type.

### 15.2. Do Not Use Java Types to Test Path Existence

`contentAs(0,String.class)` failing **does not prove** the field is missing. First check whether the error is `PathNotFound`, `PathMismatch`, or a decoding error, then inspect raw JSON via `contentAsBytes`/`contentAsObject` or `get` per policy.

## 16. Multi-Spec `mutateIn`: **One** Error Aborts the Whole Mutation

Couchbase supports multiple `MutateInSpec`s per request, up to **16 specs** per current docs. They apply **atomically on the same document**: if any spec is invalid, no other edits commit partially.

Example intentionally triggering an error:

```java
import com.couchbase.client.java.kv.MutateInSpec;

customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.replace(
            "profile.display_name", "WouldChange"),
        MutateInSpec.insert(
            "profile.email", "new@example.test"),
        MutateInSpec.increment(
            "stats.visits", 1)
    )
);
```

In our fixture, `profile.email` **already holds JSON null**, so `insert` fails (path exists). Expected outcome:

- `profile.display_name` does **not** become `WouldChange`.
- `profile.email` stays JSON null.
- `stats.visits` keeps its original value.

This demonstrates **atomic failure**; never assert only the exception—**read back raw JSON** to verify no partial commit occurred.

### 16.1. Multi-Spec `lookupIn` vs. Multi-Spec `mutateIn`

| API | One Spec Fails | Key Result |
| --- | --- | --- |
| Multi-spec `lookupIn` | Remaining lookup specs still return results from the same snapshot | Handle status **per** spec. |
| Multi-spec `mutateIn` | **No** partial mutation commits | Receive top-level failure/error context; read back to verify. |
| Two sequential `mutateIn` calls | Request 1 can succeed while Request 2 fails | **No** joint atomicity across the two requests. |

Never interpret "lookup missing path" as a transactional read rollback; lookups do not mutate data. Likewise, never assume "atomic mutation" spans workflows across multiple document keys.

## 17. When `mutateIn` Throws `MultiMutationException`

Java SDK documentation describes how a failing subdoc mutation spec may be reported via a **top-level** error such as `MultiMutationException`, rather than only a bare `PathNotFoundException` or `PathExistsException`.

Implications:

- Never catch only `PathExistsException` on a multi-spec request assuming every case is covered.
- Inspect SDK version, cause, and `ErrorContext` to classify the failure.
- Knowing **the index of the first failing spec** helps debugging, yet APIs exposing that detail can differ between SDK 2.x and 3.x.
- **Do not rely** on Java SDK 2.x's `firstFailureIndex()` without verifying it exists in your 3.x dependency.
- Server-confirmed path/validation errors should not be retried; CAS conflicts and ambiguous timeouts follow totally different strategies.

### 17.1. Numbering Specs Explicitly

```java
List<MutateInSpec> specs = List.of(
    MutateInSpec.replace(
        "profile.display_name", "Lan New"),    // index 0
    MutateInSpec.remove(
        "profile.email"),                     // index 1
    MutateInSpec.increment(
        "stats.visits", 1)                    // index 2
);

customers.mutateIn("customer::42", specs);
```

Log business names/whitelisted paths by spec index (without logging sensitive values). When inspecting an error context, match the index against the list rather than guessing, since spec order can shift after refactoring.

### 17.2. Never Parse Exception Messages to Drive Business Logic

```java
// Anti-pattern, do not use:
if (ex.getMessage().contains("path not found")) {
    // create the field and retry
}
```

Messages, error-context formatting, and status strings can change across SDK/server versions. Classify using **documented exception types/statuses** and explicit adapter mappings. For unknown errors, fail closed and emit telemetry instead of overwriting documents.

## 18. CAS When Checking Path Presence Before Writing

A seemingly reasonable flow:

1. `lookupIn` checks whether `profile.contact.mobile` exists.
2. If absent, `insert` the field.
3. If present, `replace` the field.

Yet between steps 1 and 2, another writer can create the field; between steps 1 and 3, another writer can delete it. The result is `PathExists`/`PathNotFound` or an unintended application overwrite.

CAS protects the snapshot:

```java
import com.couchbase.client.java.kv.MutateInOptions;

LookupInResult before = customers.lookupIn(
    "customer::42",
    List.of(
        LookupInSpec.exists("profile.contact.mobile")
    )
);

boolean present = before.exists(0);
long expectedCas = before.cas();

MutateInSpec spec = present
    ? MutateInSpec.replace(
        "profile.contact.mobile", "+84-902-222-333")
    : MutateInSpec.insert(
        "profile.contact.mobile", "+84-902-222-333");

customers.mutateIn(
    "customer::42",
    List.of(spec),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
);
```

If the document changes between lookup and mutate, the server returns `CasMismatchException`. Never swap CAS blindly; **re-read** and determine whether business rules still permit the operation.

### 18.1. CAS Belongs to the Entire Document

Another writer merely incrementing `stats.views` changes CAS, causing a mobile update to conflict even though contact fields never changed. That is the trade-off of document-level optimistic locking.

When you simply want to add a field if absent, a single `insert` already checks path existence **atomically on the server at execution time**. You do not always need lookup + CAS when the sole invariant is "do not overwrite an existing field." CAS shines when conditions span multiple fields or depend on a read snapshot.

### 18.2. Do Not Misdiagnose CAS Mismatch as Path Not Found

CAS mismatch happens even when JSON paths are valid and untouched. It is a **version conflict**, not a path or network error. Retries must re-read and re-validate; never add `createPath()` to work around conflicts.

## 19. Retry Policy: Deterministic Errors vs. Ambiguous Timeouts

| Error Type | Retry Identical Request? | Policy |
| --- | --- | --- |
| PathNotFound on required field | **No** | Fix schema/migration or report contract violation. |
| PathExists on duplicate insert | **Not** automatically | If idempotent workflow, verify value/operation ID. |
| PathMismatch | **No** | Fix type/schema or path in code. |
| PathInvalid | **No** | Fix path/operation logic. |
| DocumentNotJson | **No** | Verify storage model and producer. |
| DocumentNotFound | Domain-dependent | Could be wrong key, expired TTL, or uncreated doc; never blindly upsert. |
| CAS mismatch | Allowed **after readback** | Re-evaluate business rules; bounded retry. |
| Ambiguous timeout | Never retry blindly | Reconcile state/operation ID; handle idempotency. |
| Durability unavailable | Never silently downgrade | Check bucket topology/SLA. |
| Serializer/decoder failure | **No** | Fix target type/representation. |

`increment` and `arrayAppend` are **not idempotent** when successfully sent twice. A timeout can occur after the server committed the mutation and lost the response; blindly retrying the identical request can increment twice or create duplicate events.

### 19.1. Do Not Treat Every PathExists as a Safe Retry

If a `createPhoneNumber` command is resent and `insert` throws path-exists, you can treat it as "already completed" only when **the stored value or operation ID** proves it came from that exact command. If the path holds a different phone number written by another actor, it is a conflict needing resolution.

## 20. Array Paths: Errors Often Happen at the End of the Path

Suppose:

```json
{"tags":["member","online"]}
```

Different APIs:

```java
// Replace an existing element:
MutateInSpec.replace("tags[0]", "vip");

// Remove an element by position:
MutateInSpec.remove("tags[1]");

// Append to the array:
MutateInSpec.arrayAppend(
    "tags", List.of("featured"));

// Insert before the element at index 1:
MutateInSpec.arrayInsert(
    "tags[1]", List.of("preferred"));
```

Typical errors:

- `arrayAppend("tags[0]", ...)`: path points to a string element, not an array.
- `arrayInsert("tags", ...)`: path does not end with an array index.
- `replace("tags[99]", ...)`: index does not exist.
- `replace("tags[0].name", ...)`: element is a string, not an object.
- `remove("tags[0]")`: valid, yet **shifts indexes** of remaining elements.
- `arrayAddUnique` on arrays containing JSON objects/floats/arrays: unsupported types per SDK semantics, not a custom unique constraint.

### 20.1. Array Indexes Are Not Business Identifiers

If `orders[1].status` currently belongs to `order::2` and another client prepends an order, `orders[1]` points to a different order. A `replace` can succeed **on the wrong element** without throwing `PathNotFound` or `PathMismatch`.

When updating by `order_id`:

1. Read the array alongside CAS.
2. Locate the index by business ID.
3. Send a conditional mutate with CAS.
4. On conflict, re-read and re-resolve the index.
5. Or switch to a keyed-object / document-per-item model if this pattern is common.

**Not every logic bug throws an SDK exception.** That is why contract tests must check item identity, not just request success.

## 21. Numeric Paths: Counter Type and Range Errors

Sub-document `increment`/`decrement` operate on **integer-compatible** numeric fields, unlike Java reading a string and parsing it. Current Couchbase Java SDK docs bound subdoc counters to signed 64-bit integers and fail on overflow/underflow.

Valid JSON:

```json
{"stats":{"visits":41}}
```

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.increment(
            "stats.visits", 1)
    )
);
```

Wrong-type JSON:

```json
{"stats":{"visits":"41"}}
```

`increment("stats.visits",1)` does not parse strings. It raises a mismatch or numeric error depending on SDK/server; this is a **schema bug**, not a transient failure.

### 21.1. Missing Counter Path vs. Missing Parent

Per Java SDK Sub-document counter semantics, a MISSING numeric leaf field is created with value `delta`. If parent `stats` is absent, consider `createPath()` per API support and schema contract.

If V2 documents require `stats.visits`, silent field creation can mask corrupted records; add tests and emit metrics whenever a required counter is unexpectedly missing.

### 21.2. Overflow and Invalid Values

- Counters on strings, objects, or null are never valid integers.
- Out-of-range numbers or invalid deltas trigger number/delta errors.
- Never catch `PathMismatch` generically and force-reset the value to 0.
- For money/stock with non-negative floors, enforce domain validation + CAS/transactions; `decrement` never enforces business lower bounds automatically.

## 22. Separating Path Errors from SQL++ `MISSING`/`NULL`

SQL++ has explicit predicates for absent vs. null fields:

```sql
SELECT META(c).id AS customerId
FROM `shop`.`app`.`customers` AS c
WHERE c.profile.email IS MISSING;
```

```sql
SELECT META(c).id AS customerId
FROM `shop`.`app`.`customers` AS c
WHERE c.profile.email IS NULL;
```

The first query finds documents **without** an email path. The second finds documents holding JSON null. Java `Optional.empty()` or a getter returning null is **not** enough to tell which group a record belongs to.

### 22.1. Appropriate Indexes and Query Consistency

`lookupIn` by ID uses the KV service; SQL++ over a collection via the Query service may rely on GSI and require matching indexes. Right after `mutateIn` adds or deletes a field, an immediate query may not see the change unless scan consistency demands read-after-write.

Illustrative index for email reporting:

```sql
CREATE INDEX ix_customers_email
ON `shop`.`app`.`customers`(
    profile.email
);
```

Index design must consider `MISSING` leading keys, predicates, row counts, `EXPLAIN`, and index coverage. A query missing a record **does not prove** the mutation threw `PathNotFound`; check raw JSON by key via KV first, then inspect consistency and index plans.

### 22.2. Error Taxonomy Differs from SQL++ Syntax

A SQL++ syntax error is not KV Sub-document's `PathInvalidException`. SQL++ has its own parser, path expressions, query planner, and errors. Never lump every error mentioning "path" or "field" under one error code.

## 23. Spring Data `@Field` vs. Raw JSON Paths: A Common Source of Bugs

Java entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class CustomerDocument {
    @Id
    private String id;

    @Field("profile")
    private Profile profile;

    @Version
    private Long version;

    // Application constructors/getters/setters.
}

public class Profile {
    @Field("display_name")
    private String displayName;

    // Application getters/setters.
}
```

Storage JSON:

```json
{
  "profile": {
    "display_name": "Lan"
  }
}
```

With the raw SDK, the right path is:

```java
MutateInSpec.replace(
    "profile.display_name", "Lan Nguyen");
```

If you send `profile.displayName`, `replace` fails with `PathNotFound` because JSON has no such field. If you use `upsert`, you risk creating **a second misnamed field**, leaving entity readers reading the stale value.

### 23.1. Template Property Paths Are Not Raw JSON Paths

In Spring Data Couchbase versions supporting `mutateInById` (from 5.1 onward per Javadoc), Template takes entity types and property paths:

```java
couchbaseTemplate.mutateInById(CustomerDocument.class)
    .withReplacePaths("profile.displayName")
    .one(patch);
```

`patch` is an entity carrying an ID and validated `profile.displayName`. Mapping behavior for nested paths and custom converters must be verified via **integration tests against the JSON body** on your framework version.

Raw SDK calls do not apply `@Field` or `CouchbaseCustomConversions`, and Template does not expose every array/counter/lookup SDK API. Never assume `couchbaseTemplate.lookupInById(...)` exists if absent from Javadoc.

### 23.2. Custom Converters Can Change Field Structure Completely

If a converter serializes Java `Money` as string `"1999|USD"` instead of `{"amount_minor":1999,"currency":"USD"}`, path `price.amount_minor` **does not exist in stored raw JSON**. A `replace` hits `PathMismatch` or `PathNotFound` depending on shape.

Whenever DTO/domain JSON representation changes, update:

- Repository mapping.
- Template property-path usage.
- Raw SDK JSON paths and serializers.
- SQL++ queries and indexes.
- Tests for both V1 and V2 documents.

Never try to patch with `createPath()` when the parent value is a converter-encoded scalar.

## 24. `@Version`, CAS, and Path Errors in the Same Workflow

Spring Data entities with `@Version` tie into CAS to detect stale updates. Raw SDK `mutateIn` does not read `@Version` from Java objects automatically: pass `MutateInOptions.cas(expectedCas)` whenever logic depends on a snapshot.

With Template, documentation describes `withCasProvided()` to send CAS from `@Version`:

```java
couchbaseTemplate.mutateInById(CustomerDocument.class)
    .withReplacePaths("profile.displayName")
    .withCasProvided()
    .one(patch);
```

By default, Template mutations may omit CAS depending on the API contract. When you must enforce "required field still exists and document did not change," supply CAS explicitly.

### 24.1. Never Misclassify a CAS Conflict as a Schema Error

Suppose A reads a document containing `profile.contact.phone`, B deletes the field, and A submits `replace` with the old CAS. The first error may be a CAS mismatch or a path error depending on request/server semantics; on conflict, re-read state instead of assuming `phone` was always missing from one exception type.

However, **after a clear CAS mismatch**, never immediately issue a blind `upsert`, which could undo Writer B's intentional deletion.

## 25. Async `CompletableFuture` and Reactive `Mono`: Errors Surface in Signals

The Java SDK provides these variants:

- Blocking `customers.lookupIn(...)` / `customers.mutateIn(...)`.
- Async `customers.async().lookupIn(...)` / `mutateIn(...)` returning `CompletableFuture`.
- Reactive `customers.reactive().lookupIn(...)` / `mutateIn(...)` returning Reactor `Mono`.

Path error semantics stay identical, while **where and how exceptions are wrapped** differs.

### 25.1. Async Lookup

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<LookupInResult> future =
    customers.async().lookupIn(
        "customer::42",
        List.of(
            LookupInSpec.get("profile.display_name"),
            LookupInSpec.exists("profile.contact.mobile")
        )
    );

CompletableFuture<String> nameFuture =
    future.thenApply(
        r -> r.contentAs(0, String.class)
    );
```

If `contentAs(0,...)` throws a decoding or path exception inside the callback, the future completes exceptionally. When calling `join()`/`get()`, unwrap `CompletionException`/`ExecutionException` causes rather than classifying based only on the wrapper.

### 25.2. Reactive Lookup

```java
import reactor.core.publisher.Mono;

Mono<String> nameMono = customers.reactive()
    .lookupIn(
        "customer::42",
        List.of(
            LookupInSpec.get("profile.display_name")
        )
    )
    .map(r -> r.contentAs(0, String.class));
```

A missing path or decoding error emits an `onError` signal. Never attach `onErrorResume(ex -> Mono.just(""))` across all errors: that turns `DocumentNotFound`, permission failures, timeouts, and schema violations into "successful" empty strings.

### 25.3. Reactive Optional Field Allowed to Be Absent

```java
Mono<Boolean> mobilePresent =
    customers.reactive()
        .lookupIn(
            "customer::42",
            List.of(
                LookupInSpec.exists(
                    "profile.contact.mobile")
            )
        )
        .map(r -> r.exists(0));
```

If the document key does not exist, the publisher still errors; `exists(0)==false` only reports a missing path on a valid document response. Never turn an outer-key error into `false` when the domain must distinguish "customer does not exist" from "customer has no mobile yet."

### 25.4. Reactive Multi-Spec Mutation Failure

```java
Mono<?> mutation = customers.reactive()
    .mutateIn(
        "customer::42",
        List.of(
            MutateInSpec.replace(
                "profile.display_name", "Lan New"),
            MutateInSpec.insert(
                "profile.email", "new@example.test")
        )
    );
```

If the `insert` spec fails, the publisher emits an error instead of completing. In tests, verify the error with `StepVerifier` and **re-read raw JSON** to confirm no partial commit occurred.

Never attach unconditional `retry(3)` to mutations containing `increment` or `arrayAppend`; timeouts leave commit state ambiguous.

## 26. Data Migration: From Flat Fields to Nested Fields

Schema V1:

```json
{
  "phone": "+84-901-234-567",
  "displayName": "Lan",
  "schema_version": 1
}
```

Schema V2:

```json
{
  "profile": {
    "contact": {
      "phone": "+84-901-234-567"
    },
    "display_name": "Lan"
  },
  "schema_version": 2
}
```

A single `upsert("profile.contact.phone", oldPhone).createPath()` creates the V2 nested path yet **does not automatically**:

- Delete the V1 `phone` field.
- Replace `displayName` with `profile.display_name`.
- Check whether V1 values are null or wrong-type.
- Detect when V1 and V2 coexist with conflicting values.
- Bump `schema_version`.
- Protect against concurrent writers.

### 26.1. CAS-Guarded Multi-Spec Migration

Assume `oldPhone`, `oldDisplayName`, and `expectedCas` have been read and validated; V1 fields and `schema_version` exist, and `profile` can be created per contract:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.upsert(
            "profile.contact.phone", oldPhone)
            .createPath(),
        MutateInSpec.upsert(
            "profile.display_name", oldDisplayName)
            .createPath(),
        MutateInSpec.remove("phone"),
        MutateInSpec.remove("displayName"),
        MutateInSpec.replace("schema_version", 2)
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
);
```

**Warning:** this example assumes a valid V1 document; creating multiple nested paths sharing a newly created parent in one mutation must be tested on your actual SDK/server. If any V1 field is MISSING, `remove` fails **the whole request**. If `profile` is already a scalar, `createPath` cannot change its type. Always classify fixtures and validate raw documents before migrating.

### 26.2. Separate Migration Failures from Client Retry Errors

When a malformed V1 document needs manual remediation, **never retry the same multi-spec list hundreds of times**. Record its failure category (missing field, incompatible parent, conflict) and route it to a remediation queue or verified migration script. For exercises, use a test collection only.

## 27. Security: Path Errors Are Not an Authorization Mechanism

Sub-document understands JSON paths and the SDK user's database privileges, **not which fields a business actor is permitted to modify**.

Dangerous endpoint example:

```java
// Do not ship to production: path and value from client.
customers.mutateIn(
    customerId,
    List.of(
        MutateInSpec.upsert(
            userSuppliedPath, userSuppliedValue)
            .createPath()
    )
);
```

A client can target `roles`, `schema_version`, `_class`, `balance_minor`, `tenant_id`, or permission fields. Even when the path exists and the mutation succeeds cleanly, the business impact can be severe.

### 27.1. Intent-Typed Adapters

```java
public interface CustomerContactPort {
    boolean hasMobile(String customerId);

    void addMobileIfAbsent(
        String customerId, String mobile);

    void replaceMobile(
        String customerId, String mobile);
}
```

Implement with explicit constant paths and domain validation. Never pass raw JSON paths controlled by a controller.

### 27.2. Never Log Sensitive Data

When debugging path errors, log:

- Correlation/operation ID.
- **Normalized** bucket/scope/collection, and document key per policy.
- **Whitelisted** path name, never raw untrusted expressions.
- Error type/status, spec index, SDK version, and `schema_version`.
- CAS conflict/latency when relevant.

Never log raw phone numbers, emails, tracking tokens, or balances; none of those are needed to distinguish `PathNotFound` from `PathMismatch`.

## 28. Sample Java Adapter: Optional Lookup and Conditional Insert

The example below illustrates a clean boundary between missing optional fields and required fields.

```java
import java.util.List;
import java.util.Objects;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.MutateInSpec;

public final class CustomerContactGateway {

    private static final String MOBILE =
        "profile.contact.mobile";

    private final Collection customers;

    public CustomerContactGateway(Collection customers) {
        this.customers = Objects.requireNonNull(customers);
    }

    public boolean hasMobile(String customerId) {
        LookupInResult result = customers.lookupIn(
            customerId,
            List.of(LookupInSpec.exists(MOBILE))
        );
        return result.exists(0);
    }

    public void addMobileIfAbsent(
            String customerId, String mobile) {

        if (mobile == null || mobile.isBlank()) {
            throw new IllegalArgumentException(
                "Mobile is required");
        }

        // insert is conditional-on-absence on the server.
        customers.mutateIn(
            customerId,
            List.of(
                MutateInSpec.insert(MOBILE, mobile)
            )
        );
    }

    public void replaceMobile(
            String customerId, String mobile) {

        if (mobile == null || mobile.isBlank()) {
            throw new IllegalArgumentException(
                "Mobile is required");
        }

        customers.mutateIn(
            customerId,
            List.of(
                MutateInSpec.replace(MOBILE, mobile)
            )
        );
    }
}
```

This sample omits business authorization, rate limits, idempotency, CAS for multi-field state dependencies, error translation, and retention. It isolates **three distinct behaviors**: checking presence, creating only when absent, and updating only when present.

### 28.1. Why Not Call `hasMobile` Before `addMobileIfAbsent`?

When the only invariant is "do not overwrite an existing field," a single `insert` enforces that condition on the server, saving a round trip and avoiding races between check and insert. You can call `hasMobile` for UI display, yet never rely on that boolean as locking or authorization for a subsequent mutation.

### 28.2. Why Not Auto-Upsert in `replaceMobile`?

If a required field suddenly becomes MISSING, letting `replace` fail flags producer or schema bugs. Auto-upserting could mask gaps from a V1 migration or an intentional deletion by another writer.

## 29. Error-Handling Flowchart for a Persistence Gateway

```mermaid
flowchart TD
    A["SDK Sub-document request failed"] --> B{"Document/keyspace error?"}
    B -->|"Yes"| C["Check key, TTL, routing, RBAC; apply 404/conflict policy"]
    B -->|"No"| D{"Path syntax/shape error?"}
    D -->|"Invalid/too deep"| E["Fix code/path grammar; do not retry"]
    D -->|"Missing/exists/mismatch"| F{"Expected by domain?"}
    F -->|"Yes, optional"| G["Return typed absence/conflict after checking context"]
    F -->|"No"| H["Schema contract alert / migration"]
    D -->|"No"| I{"CAS mismatch?"}
    I -->|"Yes"| J["Reload and revalidate; bounded retry"]
    I -->|"No"| K{"Ambiguous timeout?"}
    K -->|"Yes"| L["Readback + operation ID; no blind retry"]
    K -->|"No"| M["Classify durability/network/mapping and alert"]
```

Never map every error into HTTP 404 or HTTP 500. A missing optional field may not be an HTTP error at all, an insert conflict may map to a domain conflict, and data corruption on a required field needs dedicated observability.

## 30. Integration Tests: Fixtures Must Be Isolated

To verify these failures, use a Couchbase Server version compatible with your SDK and a dedicated test collection. Never run intentional schema-error cases in production.

Create fixture `customer::subdoc::test-009`:

```java
import com.couchbase.client.java.json.JsonObject;

String testId = "customer::subdoc::test-009";

JsonObject initial = JsonObject.fromJson(
    "{"
  + "  \"schema_version\": 2,"
  + "  \"profile\": {"
  + "    \"display_name\": \"Lan\","
  + "    \"email\": null,"
  + "    \"contact\": {\"phone\": \"123\"}"
  + "  },"
  + "  \"preferences\": {\"notifications\": false},"
  + "  \"stats\": {\"visits\": 41},"
  + "  \"tags\": [\"member\", \"online\"]"
  + "}"
);

customers.insert(testId, initial);
```

In test suites, use unique per-test keys or reset fixtures between cases. `customers.insert` fails if the test key already exists; clean up via your test environment lifecycle.

### 30.1. Testing JSON Null **Still Exists**

```java
LookupInResult r = customers.lookupIn(
    testId,
    List.of(
        LookupInSpec.exists("profile.email")
    )
);

assert r.exists(0);
```

Negative mutation:

```java
customers.mutateIn(
    testId,
    List.of(
        MutateInSpec.insert(
            "profile.email", "lan@example.test")
    )
);
```

Catch the exception returned by your SDK version, then read back raw JSON and confirm `email` remains JSON null. Never expect `insert` to replace `null`.

### 30.2. Testing MISSING Optional Fields

```java
LookupInResult r = customers.lookupIn(
    testId,
    List.of(
        LookupInSpec.exists(
            "profile.contact.mobile")
    )
);

assert !r.exists(0);
```

Next, call `get` on the missing path and assert `contentAs` throws `PathNotFound` under your Java SDK path. Also test a multi-spec lookup: `display_name` remains readable even though `mobile` is missing.

### 30.3. Testing `PathMismatch` with a Scalar Parent

Seed a separate fixture:

```json
{
  "profile": {
    "contact": "123"
  }
}
```

Send `MutateInSpec.upsert("profile.contact.mobile","456").createPath()` and verify the error: `createPath` does not convert the string into an object. Readback must confirm `contact` remains the original string.

### 30.4. Testing `PathInvalid` with Array Insert

```java
customers.mutateIn(
    testId,
    List.of(
        MutateInSpec.arrayInsert(
            "tags", List.of("vip"))
    )
);
```

The path lacks a trailing array index. Assert an invalid-path error per SDK version and confirm the raw body stayed untouched. Contrast with a positive test using `tags[1]` and verify the element landed at the right position.

### 30.5. Testing Atomic Multi-Spec Failure

On a fresh fixture with `profile.email = null`:

```java
customers.mutateIn(
    testId,
    List.of(
        MutateInSpec.replace(
            "profile.display_name", "WouldChange"),
        MutateInSpec.insert(
            "profile.email", "new@example.test"),
        MutateInSpec.increment(
            "stats.visits", 1)
    )
);
```

The request is expected to fail because `insert` hits an existing path. After catching the exception:

- Display name stays `Lan`.
- Email stays JSON null.
- Visits stays `41`.

Asserting the exception alone is not enough: **read back the body** to prove atomic rollback.

### 30.6. Testing `createPath` Creates Only Valid Missing Parents

On a fixture having the `profile` object but lacking `profile.contacts`:

```java
customers.mutateIn(
    testId,
    List.of(
        MutateInSpec.insert(
            "profile.contacts.mobile", "456")
            .createPath()
    )
);
```

Read back to confirm `contacts` was created without altering existing `profile.contact.phone`. Also test typo `contcats` to demonstrate how "succeeds yet violates the data contract" happens.

### 30.7. Testing Stale CAS vs. Path Errors

1. A looks up name and CAS.
2. B mutates `stats.visits`.
3. A replaces name using stale CAS.
4. Expect a clear CAS mismatch.
5. Verify A does not overwrite B and does not silently fall back to `upsert`/`createPath`.
6. A re-reads and evaluates domain rules before retrying.

### 30.8. Testing SQL++ MISSING/NULL and Indexing

Create three separate fixtures: email MISSING, email JSON null, and email string. Run both SQL++ queries `IS MISSING`/`IS NULL` with appropriate query consistency and indexes. Compare against KV `lookupIn` by ID, separating GSI lag from KV path failures.

### 30.9. Testing Async/Reactive Error Signals

```java
import reactor.test.StepVerifier;

var mono = customers.reactive().lookupIn(
    testId,
    List.of(
        LookupInSpec.get("profile.contact.mobile")
    )
).map(r -> r.contentAs(0, String.class));

StepVerifier.create(mono)
    .expectErrorSatisfies(ex -> {
        // Assert the exact PathNotFound category
        // per your resolved SDK's exception chain.
    })
    .verify();
```

This is a test skeleton: add real assertions inside the callback before marking the test passing, and avoid relying solely on message strings.

## 31. Minimum Test Matrix

| Case | Input / Fixture | Expectation |
| --- | --- | --- |
| Outer document missing | Nonexistent key | Document-level not found; not `exists=false` like a missing field. |
| Optional field missing | `profile.contact.mobile` absent | `exists=false`; `get` throws corresponding error. |
| Required field missing | `profile.display_name` absent | Reports schema/contract violation. |
| JSON null | `profile.email=null` | Path exists; `insert` does not overwrite. |
| Empty string | `profile.email=""` | Path exists with empty value. |
| Boolean false | `notifications=false` | Path exists; false is not treated as missing. |
| Parent missing | `profile.contacts` absent | `upsert`/`insert` fails unless creating parent. |
| Parent createPath | Parent missing, valid ancestors | Creates parent object and target field. |
| Scalar parent | `contacts="123"` | Mismatch; `createPath` does not coerce types. |
| Array treated as object | `tags.member` | Mismatch. |
| Object treated as array | `arrayAppend("profile",...)` | Mismatch. |
| Invalid path syntax | `arrayInsert("tags",...)` | Invalid path. |
| Out-of-range index | `tags[999]` | Path/index error; body untouched. |
| Literal dotted field | Key `display.name` inside `settings` | Readable only with proper quoting. |
| Path too deep/long | Exceeds supported limits | Limit error; no blind retry. |
| Binary document | Non-JSON body | `DocumentNotJson`. |
| Duplicate insert | Field already present | `PathExists`; no overwrite. |
| Duplicate add-unique | Primitive tag already present | Duplicate error per semantics. |
| Wrong-type counter | String `"41"` | Type/numeric error; never reset to zero. |
| Counter overflow | Near signed bounds | Fails without silent wraparound. |
| Multi-spec lookup | One path missing, others present | Other lookup results remain readable. |
| Multi-spec mutate success | Multiple valid specs | Atomic success. |
| Multi-spec mutate failure | One failing spec | No partial commit. |
| Stale CAS | Another writer modified document | Conflict; re-read. |
| Ambiguous timeout | Response lost after mutate | Readback/idempotency; no blind retry. |
| SDK/Template mapping | `@Field` renames JSON key | Raw SDK uses storage name; Template tests mapping. |
| Schema V1/V2 | MISSING/NULL/scalar parent | Migration classifies before writing. |
| SQL++ vs. KV | Query misses mutation | Check GSI consistency and index plan. |
| Security | Client selects sensitive raw path | Adapter rejects before SDK. |

## 32. Production Troubleshooting Checklist

When logs report "sub-document path failed," resist fixing it immediately with `upsert`. Check in order:

1. **Which operation and SDK version?** `get`, `exists`, `insert`, `replace`, `arrayInsert`, or counter?
2. **Are bucket, scope, collection, and key routed properly?**
3. **Does the document exist**, or did TTL expire / someone delete it?
4. Is the body **JSON or binary**?
5. Is the path **syntactically valid** and matched to the operation's trailing requirement?
6. Is the name a storage field name or a Java property? Any `@Field` or converter?
7. Is the field **MISSING or NULL**? Does the parent exist?
8. Is the parent an **object/array** or a scalar?
9. Is the array index still valid against the current snapshot?
10. Did one spec in a multi-spec mutation fail, or was it request-level CAS/timeout/durability?
11. Is there an **error context/cause** identifying the spec index? Do logs leak sensitive data?
12. Could retrying cause a **double increment or array append**?
13. Is CAS stale? Which business preconditions must be re-read?
14. Do V1 and V2 schemas coexist? Is a controlled migration needed?
15. Is a SQL++ query missing data due to **GSI consistency** or the wrong actual JSON path?
16. Is there a regression test for that exact fixture and error category?

Never conclude that adding `createPath()` solves every error. Distinct root causes demand **distinct policies**.

## 33. Hands-on Exercises

### Exercise 1 — MISSING, NULL, Empty, and False

Create four JSON fixtures: missing field, null field, empty string, and boolean false. Run `LookupInSpec.exists` and `get`; record Java and SQL++ results and explain why a getter returning null cannot classify all four cases.

### Exercise 2 — Distinguishing Outer Document from Field

On a missing key, call `Collection.exists` and `lookupIn`. On an existing key missing `mobile`, call `LookupInSpec.exists("profile.contact.mobile")`. Design an API contract representing both distinct cases.

### Exercise 3 — PathNotFound Due to Missing Parent

Create `profile={}` and call `insert("profile.contact.phone","123")` without `createPath`. Retry after creating a valid parent. Explain the difference between a missing leaf and a missing parent.

### Exercise 4 — Creating Parents Safely

Enable `createPath()` for a nested field. On another fixture, set the parent to a string and observe the mismatch. Intentionally introduce a path typo to observe a schema-wrong success; design path constants/adapters to prevent it.

### Exercise 5 — Insert, Replace, Upsert, Remove

Across present, absent, and null field fixtures, run all four operations on isolated fixtures. Build a truth table and explain when `PathExists`/`PathNotFound` should be surfaced as domain conflicts.

### Exercise 6 — PathMismatch with Arrays

Create `tags=["member"]` and try `tags.member`; create `profile={}` and call `arrayAppend("profile",...)`. Distinguish type mismatch from invalid syntax.

### Exercise 7 — Escaping Keys Containing Dots

Write JSON `{"settings":{"display.name":"x"}}`. Test an unquoted path versus a backtick-quoted path wrapping literal key `display.name` (as in Section 13); compare the raw body and lookup results. Explain why `createPath` must **never** be used to paper over quoting mistakes.

### Exercise 8 — Multi-Spec Atomic Failure

In one `mutateIn`, send a display-name replace, an insert on an existing email, and a visits increment. Catch the failure, read back the entire body, and prove no partial commit occurred.

### Exercise 9 — CAS on Concurrent Field Modification

A reads an optional field + CAS, B deletes its parent, and A sends a patch with the stale CAS. Observe the conflict; write a retry that re-reads and checks business state before deciding whether to recreate the field.

### Exercise 10 — Counter Type Mismatch and Overflow

Test `increment` on an integer, string, JSON null, and near-limit value. Inspect error types and tighten schema validation and business rules. Never use a catch-all to overwrite with zero.

### Exercise 11 — Spring Data Interoperability

Create an entity with `@Field("display_name")` and `@Version`. Save via repository, mutate via raw SDK, and read back. Intentionally pass raw JSON path `displayName` to contrast a failed `replace` with an unintended extra field created by `upsert`.

### Exercise 12 — Reactive Error Mapping

Use `customers.reactive().lookupIn` for one optional path and one required path. Use `StepVerifier` to assert result and error signals without turning every error into an empty string via `onErrorResume`. Record your SDK version and exception wrapper types.

### Exercise 13 — SQL++ MISSING/NULL

In a test collection, store three fixtures: email missing, null, and string; create an index, run `IS MISSING`/`IS NULL`, and inspect `EXPLAIN` and scan consistency. Compare with raw KV lookup.

### Exercise 14 — Faulty V1 → V2 Migration

Create V1 fixtures: complete fields, missing phone, null phone, wrong-type existing `profile`, and conflicting V1/V2 values. Write a CAS/multi-spec migration that classifies errors rather than blindly retrying or overwriting.

### Self-Check Questions

1. Why is `PathNotFound` not equivalent to `DocumentNotFound`?
2. Is JSON null treated as an existing path?
3. What does `LookupInSpec.exists` answer, and what does it not answer?
4. Why can `get` on a missing field throw when calling `contentAs`?
5. In a multi-spec lookup, does one missing path discard the other lookup results?
6. Are multi-spec lookups executed on the same document version?
7. If a `mutateIn` has three specs and the second fails, does the first commit?
8. How do `insert` and `upsert` differ when a field already exists?
9. Why is `replace` helpful for catching missing required fields?
10. When can `createPath()` handle a missing parent?
11. Why does `createPath()` not convert a string parent into an object?
12. How can enabling `createPath()` make typos dangerous?
13. How does `PathMismatch` differ from `PathInvalid`?
14. Why is `tags.member` invalid for a JSON array `tags`?
15. What path shape does `arrayInsert` require?
16. Why is an array index not a stable business ID?
17. How should a key containing a literal dot in its name be quoted?
18. How does `PathExists` from `insert` differ from `PathExists` from `arrayAddUnique`?
19. Will a counter increment automatically parse and increment string `"41"`?
20. When does a client decoding error differ from a server path mismatch?
21. Why must exception message strings never drive retry policies?
22. Does CAS protect a single path or the entire document?
23. When can you call `insert` directly without checking `exists` first?
24. Why must a timeout after `increment` never be blindly retried?
25. Does `MutateInSpec.upsert` automatically create a missing outer document key?
26. Which scope does `StoreSemantics` control compared to `createPath`?
27. How does `@Field` affect SDK path names?
28. Why can a custom converter cause a nested path to stop existing?
29. Does raw SDK access automatically apply Spring Data `@Version`?
30. Why does SQL++ `IS MISSING` differ from `IS NULL`?
31. If a KV lookup succeeds yet SQL++ does not see the row immediately, what could be happening?
32. Why must raw paths from HTTP requests never be exposed to clients?
33. If a document is binary, will retrying JSON paths ever succeed?
34. What details should error contexts log, and what must they avoid logging?
35. What test proves `mutateIn` atomicity when a spec fails?
36. During a V1/V2 migration, when must you stop instead of auto-creating paths?
37. How does async `CompletionException` differ from the underlying SDK cause?
38. How should reactive `Mono.onError` distinguish optional missing fields from schema errors?

## 34. References

- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): path semantics, `get`, `exists`, mutation specs, parent creation, atomicity, and errors.
- [Couchbase Java SDK — LookupInSpec Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/LookupInSpec.html): `get`, `exists`, `count`.
- [Couchbase Java SDK — LookupInResult Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/LookupInResult.html): `contentAs`, `exists(index)`, `cas`, and per-spec output.
- [Couchbase Java SDK — MutateInSpec Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInSpec.html): `insert`, `replace`, `upsert`, `remove`, array/counter operations.
- [Couchbase JVM Core IO — Subdocument Errors](https://docs.couchbase.com/sdk-api/couchbase-core-io/com/couchbase/client/core/error/subdoc/package-summary.html): `PathNotFoundException`, `PathExistsException`, `PathMismatchException`, `PathInvalidException`, and limits.
- [Couchbase JVM Core IO — SubDocumentOpResponseStatus](https://docs.couchbase.com/sdk-api/couchbase-core-io/com/couchbase/client/core/msg/kv/SubDocumentOpResponseStatus.html): KV Subdocument response statuses.
- [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): `ErrorContext` and retry/timeout classification.
- [Couchbase Java SDK — Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html): CAS and optimistic concurrency.
- [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `mutateInById`, fluent paths, CAS, and exception translation.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Field`, `@Version`, and type mapping.
- [Couchbase Server — SQL++ Operators](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/comparisonops.html): `IS MISSING`, `IS NULL`, and expressions.
- [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): GSI, index keys, and query options.

> **Conclusion:** When accessing Sub-documents, clearly separate **MISSING, JSON null, invalid path syntax, missing path, wrong-type parent, and missing outer document**. `lookupIn` can return per-spec results on the same snapshot, whereas a multi-spec `mutateIn` **never commits partially** when a spec fails. Use `createPath` only when the schema permits it, use CAS when decisions depend on a snapshot, never blindly retry deterministic errors or ambiguous timeouts, and always verify **the raw JSON contract** when Spring Data mapping, SQL++, and the SDK share a collection.
