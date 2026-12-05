# Inserting, Replacing, Removing Fields, and Creating Paths When Needed

## 1. A Small Operation Can Change the Meaning of an Entire Document

In the **SPRING_DATA_COUCHBASE** module, applications build their Couchbase access layer using Spring Data: mapping documents to Java entities, using repositories, `CouchbaseTemplate`, SQL++ queries, bucket/scope/collection selection, indexes, TTL, CAS, transactions, and reactive APIs.

When you only need to add a phone number, change a display language, or delete an obsolete field, reading the whole JSON document and writing back the entire body may be unnecessary. Couchbase provides the **Sub-document KV API** to modify only the specified JSON paths.

However, these operations **are not interchangeable**:

- `insert(path, value)`: creates a new field and throws an error if the path already exists.
- `replace(path, value)`: updates an existing field and throws an error if the path is missing.
- `upsert(path, value)`: creates the field if missing, or replaces it if already present.
- `remove(path)`: deletes an existing field/path, making it **MISSING**, not JSON `null`.
- `createPath()`: an option on certain mutation specs allowing missing parent objects to be created when valid; not a mode to "fix any broken JSON structure."

A seemingly minor mistake such as using `upsert` instead of `insert` can turn a "first-time insert" requirement into a silent overwrite. Conversely, using `replace` instead of `upsert` can break optional-field updates on older document versions. You must therefore choose operations according to **the data contract**, not simply whichever statement happens to run without throwing.

### Objectives

After this lesson, you will be able to:

1. Accurately distinguish the success and failure conditions of `insert`, `replace`, `upsert`, and `remove`.
2. Read and write nested object paths, detecting missing or wrong-type parent paths.
3. Use `createPath()` intentionally, without creating bad structures from typos or incomplete migrations.
4. Distinguish a **MISSING** field, a JSON `null` field, and a field holding a valid value.
5. Write atomic multi-spec `mutateIn` calls on a document, adding CAS when avoiding stale-snapshot overwrites.
6. Understand boundaries with Spring Data `CouchbaseTemplate`, repositories, `@Field`, and custom converters.
7. Test impacts on TTL, SQL++/indexes, concurrency, reactive flows, and multi-version data.

## 2. Sample JSON Used Throughout

Suppose bucket `shop`, scope `app`, collection `customers` stores document key `customer::42`:

```json
{
  "_class": "customer-document",
  "schema_version": 2,
  "profile": {
    "display_name": "Lan",
    "email": "lan@example.test",
    "address": {
      "city": "Da Nang",
      "postal_code": "550000"
    }
  },
  "preferences": {
    "locale": "vi-VN",
    "notifications": true
  },
  "stats": {
    "visits": 12
  },
  "tags": ["member", "online"]
}
```

Different requirements:

| Requirement | JSON Path | Appropriate Operation |
| --- | --- | --- |
| Add phone number for the first time without overwriting | `profile.phone` | `insert` |
| Update existing display name | `profile.display_name` | `replace` |
| Create or update optional `timezone` field | `preferences.timezone` | `upsert` |
| Remove email under an authorized policy | `profile.email` | `remove` |
| Add `profile.contacts.mobile` when `contacts` object does not exist yet | `profile.contacts.mobile` | `insert` or `upsert` with `createPath()` |
| Replace the entire `profile.address` object | `profile.address` | `replace`, while guarding against losing child fields |
| Create/update locale when V1 data may lack `preferences` | `preferences.locale` | Consider `upsert(...).createPath()` **after** verifying schema |

Document key `customer::42` sits outside the JSON body. `_class` is an illustrative type hint; users should never be allowed to modify this metadata field arbitrarily. CAS and TTL are also document metadata, not JSON paths created by `MutateInSpec`.

## 3. Basic Syntax of a Path-Based Mutation

Couchbase Java SDK 3.x uses `Collection.mutateIn(id, List<MutateInSpec>)`. Example:

```java
import java.util.List;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;

// cluster is managed by application configuration; do not create per request.
Collection customers = cluster.bucket("shop")
    .scope("app")
    .collection("customers");

MutateInResult result = customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.replace(
            "profile.display_name", "Lan Nguyen")
    )
);

long casAfter = result.cas();
```

With the SDK:

- The first argument is the **document ID** in the selected collection.
- Each `MutateInSpec` specifies an operation, a JSON path, and a value if required.
- Paths such as `profile.display_name` must match **stored JSON field names**, not Java getter names.
- `result.cas()` returns the document's CAS after a successful mutation.
- A single request can contain multiple specs and is atomic at the **single-document** level.

### 3.1. Do Not Confuse Paths with SQL++

`profile.address.city` addresses nested object keys. `tags[0]` addresses the first array element. A path has no arbitrary `WHERE` filter like "update tags whose name is X"; sub-document works by **key + path**, not by querying across an entire collection.

When you do not know the key and must filter by email or city, SQL++ or repository queries fit better. When you know the key and need to edit a few fields, sub-document is worth considering.

## 4. Decision Table: The Four Core Operations

Assume the path's parent object exists and has the right JSON type.

| Target Field State | `insert` | `replace` | `upsert` | `remove` |
| --- | --- | --- | --- | --- |
| Field does not exist | Creates field | Fails | Creates field | Fails |
| Field already exists | Fails | Writes new value | Writes new value | Deletes field |
| Field exists with JSON `null` | Fails because path exists | Replaces `null` with new value | Replaces with new value | Deletes, becoming MISSING |
| Parent object missing | Typically `PathNotFound` | Fails | Typically `PathNotFound` | Fails |
| Parent has wrong type, e.g. string | Path/type mismatch error | Path/type mismatch error | Path/type mismatch error | Path/type mismatch error |
| After operation succeeds | Field holds new value | Field holds new value | Field holds new value | Field is gone |

`createPath()` changes the **missing parent** case for specs that support it, yet does not alter `insert`'s "target must not exist" or `replace`'s "target must exist" semantics.

### 4.1. Quick Selection Rules

- **Must never overwrite an existing value:** choose `insert`.
- **Must never auto-create a field when schema is missing:** choose `replace`.
- **Both creation and update are allowed:** choose `upsert`.
- **Must remove the field from JSON:** choose `remove`.
- **Need to create a missing parent object:** consider `createPath()`, while verifying the contract.
- **Need to update multiple fields together:** use **one** `mutateIn` with multiple specs, adding CAS when depending on read values.

## 5. `insert`: Adding a Field Only When Absent

Suppose `profile` exists and `phone` does not:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.insert(
            "profile.phone", "+84-901-234-567")
    )
);
```

After success, the body gains:

```json
{
  "profile": {
    "display_name": "Lan",
    "email": "lan@example.test",
    "phone": "+84-901-234-567"
  }
}
```

Other fields in `profile` stay intact; the JSON snippet above is abbreviated for illustration, not the entire new body.

### 5.1. What If the Field Already Exists?

Calling again:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.insert(
            "profile.phone", "+84-999-999-999")
    )
);
```

The server rejects it because `profile.phone` already exists (for instance, the SDK throws `PathExistsException` or a mutation error with that cause). The old value is not overwritten by the new number.

**This is a field-level existence check**, not a collection-wide unique constraint across documents. If a rule says "one phone number belongs to at most one customer," `insert` on `profile.phone` **does not enforce** cross-document uniqueness.

### 5.2. Why Is `insert` Better Than `upsert` in Some Use Cases?

When recording an initial verification token or a previously assigned transaction code, silent overwrites can destroy data. `insert` detects that a value is already present, forcing the service to decide:

- Keep the existing value?
- Return a conflict?
- Compare an idempotency key?
- Route through a dedicated update flow with authorization and auditing?

Never catch `PathExistsException` and immediately `upsert` the same field when the business goal is "create only once."

### 5.3. `insert` Does Not Create a New Document Key by Default

An API named `MutateInSpec.insert(...)` applies strictly to the **JSON path**. If outer document `customer::404` does not exist, `customers.mutateIn("customer::404", List.of(insert(...)))` does not behave like `customers.insert("customer::404", fullBody)`.

Creating the outer document is a separate decision via `MutateInOptions.storeSemantics(...)` on supported SDKs, or by inserting a complete valid entity/document via repository/SDK. Never create a document missing required fields merely because a path insert can create it.

## 6. `replace`: Updating an Existing Field

To change the display name on an existing document:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.replace(
            "profile.display_name", "Lan Nguyen")
    )
);
```

If `profile.display_name` exists, the server updates the value at that path. If the field is missing, `replace` fails instead of silently creating it.

### 6.1. Failing Fast on Required Schema Fields

If every V2 customer document must have `profile.display_name`, a `replace` failure is a useful signal: a V1 record or another producer omitted a required field.

Switching to `upsert` just to "make it pass" hides a schema defect needing migration. For mandatory fields, choosing `replace` catches drift early and routes affected records into remediation.

### 6.2. Changing a Leaf vs. Replacing an Entire Object

These two mutations are **different**:

```java
// Only replace the city:
MutateInSpec.replace(
    "profile.address.city", "Ha Noi");
```

```java
// Replace the entire address object:
MutateInSpec.replace(
    "profile.address",
    com.couchbase.client.java.json.JsonObject.create()
        .put("city", "Ha Noi"));
```

In the second snippet, the new `profile.address` object **lacks `postal_code`**. Replacing the whole object erases child fields unless you include all of them in the replacement JSON.

When editing a small attribute, target the **leaf path**. Replace a parent object only when business logic intentionally replaces the entire object, provides complete data, and guards concurrent writes with CAS if needed.

### 6.3. Replacing the Root Path Is a Different Capability

SDK Javadoc permits certain operations to use empty path `""` to replace the full document body. However, that is no longer a sub-field patch. When the goal is simply updating `profile.display_name`, avoid root replacement so out-of-scope fields are never lost. This lesson focuses on JSON fields inside the document.

## 7. `upsert`: Add If Missing, Replace If Present

Suppose `preferences.timezone` is an optional field introduced in V2:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.upsert(
            "preferences.timezone", "Asia/Ho_Chi_Minh")
    )
);
```

If the field is absent, it is created; if present, its value is replaced. Parent `preferences` must exist as an object unless a valid parent-creation option is used.

### 7.1. Appropriate Scenarios

- An optional field updated repeatedly.
- Migrations with an explicit policy covering both present and absent states.
- A preference whose new value is authoritative.
- A cached or derived field overwritten as needed, when business rules permit.

### 7.2. Scenarios to Avoid

- The field must only be created once (`insert`).
- Schema requires the field to exist and its absence indicates an error (`replace`).
- You must ensure no one modified the field between read and write (use CAS).
- The value depends on unvalidated state elsewhere (enforce domain invariants first).
- Retries after timeouts trigger external side effects (upserting the same JSON value alone does not guarantee an exactly-once workflow).

### 7.3. Path Upsert vs. Document Upsert

`MutateInSpec.upsert("preferences.timezone", "...")` modifies only that path. By contrast:

```java
// This is a full-document KV upsert, not a sub-document patch.
customers.upsert("customer::42", fullJsonBody);
```

`fullJsonBody` is a JSON body constructed by the application. A full `upsert` replaces the entire document and can overwrite out-of-scope fields if the body is incomplete; sub-document `upsert` does not carry those semantics.

## 8. `remove`: Deleting a Path from the JSON Body

When the application is authorized to delete an email address:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.remove("profile.email")
    )
);
```

Afterward, `profile.email` **no longer exists** in the JSON. This differs from:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.upsert(
            "profile.email", null)
    )
);
```

The second snippet writes JSON `null` at the path rather than **deleting the path**. Test your SDK version's serializer and null handling to confirm the actual stored JSON when passing Java `null`, rather than guessing from parameter types.

### 8.1. SQL++ Distinguishes MISSING from NULL

These two JSON payloads:

```json
{"profile": {}}
```

```json
{"profile": {"email": null}}
```

behave differently in queries:

```sql
SELECT META(c).id AS customerId
FROM `shop`.`app`.`customers` AS c
WHERE c.profile.email IS MISSING;
```

matches only documents lacking the field, whereas:

```sql
SELECT META(c).id AS customerId
FROM `shop`.`app`.`customers` AS c
WHERE c.profile.email IS NULL;
```

matches fields explicitly stored as JSON null. Never lump the two groups together, especially during migrations and required-field audits.

### 8.2. Removing a Non-Existent Field

`MutateInSpec.remove("profile.unknown")` normally fails when the path does not exist; do not assume "idempotent delete" like SQL `DELETE IF EXISTS` in some other engines.

If business logic only wants to guarantee the field is absent afterward, you can:

1. Call `lookupIn` with `exists` to check whether removal is needed.
2. To avoid races, capture CAS and issue a conditional `mutateIn`.
3. Treat `PathNotFoundException` as a clearly defined business outcome **only** when appropriate.
4. Re-read to reconcile after timeouts or concurrent writes.

Running `exists` first and then `remove` is not atomic across those two requests without CAS; another writer can modify the document in between.

### 8.3. Removing an Entire Nested Object Has Broad Impact

`remove("profile.address")` deletes `city`, `postal_code`, and every child field. If you only want to remove an optional field inside address, delete only `profile.address.postal_code`. If a Spring Data entity still expects the object, subsequent reads may fail or construct an invalid object.

Never let clients supply arbitrary JSON paths to `remove`: they could delete `_class`, `schema_version`, `roles`, or audit metadata.

## 9. Why Does a Missing Parent Path Cause a Mutation to Fail?

Suppose a new document lacks `profile.contacts`:

```json
{
  "profile": {
    "display_name": "Lan"
  }
}
```

You want to add `profile.contacts.mobile`.

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.insert(
            "profile.contacts.mobile", "+84-901-234-567")
    )
);
```

The leaf `mobile` does not exist yet, and **parent `profile.contacts` does not exist either**. Without a path-creation option, the server cannot infer what structure to create and typically throws `PathNotFoundException` or an equivalent error.

Distinguish these cases:

- **Target field missing**, parent present: `insert` succeeds.
- **Parent missing**, target field missing: may need `createPath()`.
- **Parent exists as a wrong-type scalar**: cannot be traversed as an object.
- **Document key missing**: creating parent paths does not automatically create the outer document.

### 9.1. Path Resolution Flow

```mermaid
flowchart TD
    A["Does customer::42 exist?"] -->|No| Z["Document not found / storeSemantics decision needed"]
    A -->|Yes| B["Is profile an object?"]
    B -->|No| X["PathMismatch / schema conflict"]
    B -->|Yes| C["Does contacts exist?"]
    C -->|Yes, object| D["Operate on contacts.mobile"]
    C -->|No| E{"Does spec have createPath?"}
    E -->|No| F["PathNotFound"]
    E -->|Yes| G["Create contacts object then mutate mobile"]
    C -->|Yes, scalar| X
```

Never enable `createPath()` to mask wrong-type data. It allows creating missing parent objects **when valid**, not force-converting JSON types.

## 10. `createPath()`: Creating Parent Objects When Needed

To allow adding a nested field when the parent is absent, call `createPath()` on a supporting spec such as `insert`:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.insert(
            "profile.contacts.mobile", "+84-901-234-567")
            .createPath()
    )
);
```

Or with `upsert`:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.upsert(
            "profile.contacts.mobile", "+84-901-234-567")
            .createPath()
    )
);
```

If `profile` is already an object and `contacts` is missing, the server creates the `contacts` object and inserts `mobile`:

```json
{
  "profile": {
    "display_name": "Lan",
    "contacts": {
      "mobile": "+84-901-234-567"
    }
  }
}
```

### 10.1. This Option Belongs to the Spec, Not the Whole Request

Writing:

```java
List.of(
    MutateInSpec.insert("profile.contacts.mobile", value)
        .createPath(),
    MutateInSpec.replace("profile.display_name", newName)
)
```

enables parent creation only for **the `insert` spec**. Do not assume every spec in the same `mutateIn` automatically creates missing parents; each spec keeps its own rules.

### 10.2. Not Every Spec Supports `createPath()`

Per Java SDK Javadoc, `MutateInSpec.insert(...)` and `MutateInSpec.upsert(...)` return types exposing fluent `createPath()`. Some array/counter operations also support path creation depending on type/version. Never assume `MutateInSpec.replace(...).createPath()` or `MutateInSpec.remove(...).createPath()` exists or makes sense: `replace` and `remove` inherently require an existing path.

Check the **API of your actual dependency**, rather than guessing methods from a different Java SDK version's example.

### 10.3. `createPath()` Does Not Fix Wrong-Type Data

If the body is:

```json
{
  "profile": {
    "contacts": "mobile-only"
  }
}
```

adding `profile.contacts.mobile` tries to treat `contacts` as an object while JSON currently holds a string. This is a **schema conflict**. Never replace a string with an object and discard existing data. Flag invalid/legacy records and migrate per business contract.

### 10.4. `createPath()` Is Not a Migration Engine

Suppose V1 stores:

```json
{"phone": "+84-901-234-567"}
```

V2 wants:

```json
{"profile": {"contacts": {"mobile": "+84-901-234-567"}}}
```

Calling `upsert("profile.contacts.mobile", value).createPath()` creates the new field **without deleting the old `phone`**, verifying both values match, or updating `schema_version`. To run a safe V1 → V2 migration, read from the right source, remove the old field, and update metadata in a single CAS-guarded mutation when appropriate.

## 11. Watch Out for Typos When Creating Paths

Suppose a programmer types:

```java
MutateInSpec.upsert(
    "profile.contcats.mobile", "+84-901-234-567")
    .createPath()
```

`contcats` is misspelled. If `profile` is a valid object, the server silently creates a **wrong JSON branch without throwing an error**:

```json
{
  "profile": {
    "contacts": {
      "mobile": "+84-999-888-777"
    },
    "contcats": {
      "mobile": "+84-901-234-567"
    }
  }
}
```

This bug is easy to miss because `mutateIn` succeeds.

Mitigations:

1. Never accept arbitrary raw JSON paths from HTTP/API clients.
2. Keep path constants or typed methods inside the persistence adapter.
3. Write integration tests asserting raw JSON after mutations.
4. Audit for legacy or typo fields after migrations.
5. Define strict schema contracts and scan for unknown fields when possible.
6. When updating an existing mandatory field, prefer `replace` to fail fast rather than `upsert(...).createPath()`.

## 12. Nested Objects and Array Paths Are Not the Same

Given JSON:

```json
{
  "profile": {
    "addresses": [
      {"city": "Da Nang", "kind": "HOME"},
      {"city": "Hue", "kind": "WORK"}
    ]
  }
}
```

Paths:

- `profile.addresses[0].city`: the `city` field of the first element.
- `profile.addresses[1]`: the second object.
- `profile.addresses`: the entire array.

To update an existing field:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.replace(
            "profile.addresses[0].city", "Ha Noi")
    )
);
```

However, do not call `insert("profile.addresses[100].city", value).createPath()` expecting dozens of array elements to be generated automatically. Object-field `insert` and array insertion have different semantics. For arrays, the SDK offers `arrayAppend`, `arrayPrepend`, `arrayInsert`, and `arrayAddUnique` tailored to array paths/indexes/shapes.

### 12.1. Array Indexes Are Not Business IDs

If Writer B inserts a new element at the front of the array between Writer A's read and write, `addresses[1]` shifts to point at a different element. When updating an address by `address_id`, read the array and CAS and verify the index before mutating—or use a keyed-object / document-per-address model.

### 12.2. Writing a Field Inside an Array Element

If the array element already exists and is an object:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.upsert(
            "profile.addresses[0].postal_code", "100000")
    )
);
```

This adds or updates `postal_code` **on the object at index 0**, without adding a new array element. It does not guarantee that element is still the `"HOME"` address after concurrent inserts/removes. CAS is needed whenever the path relies on a previously read position.

### 12.3. Never Delete by Index from a Stale Snapshot

`remove("profile.addresses[1]")` deletes an element from the array, shifting every subsequent index. For an operation like "delete WORK address," never cache `[1]` from an old read and treat it as a durable business identity.

## 13. Special Field Names and Escaping

A literal JSON key may contain a dot:

```json
{
  "settings": {
    "display.name": "Lan"
  }
}
```

A regular path `settings.display.name` points into object `settings.display` and then field `name`; it does **not** address the literal key `"display.name"`.

Sub-document paths support backtick quoting per the path grammar. For example:

```text
settings.`display.name`
```

In Java, the string contains literal backtick characters:

```java
String path = "settings.`display.name`";
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.replace(path, "Lan Nguyen")
    )
);
```

Path quoting differs from Java string-literal escaping and HTTP JSON escaping. When keys contain backticks, backslashes, or other special characters, consult the official path grammar and test on your real SDK version.

**Security:** never interpolate a client-supplied field name into a path and allow `remove` or `upsert` on documents containing roles, statuses, amounts, or type hints.

## 14. Multiple Changes in One `mutateIn`: Atomic on One Document

Suppose you want simultaneously to:

- Insert `preferences.timezone` if absent.
- Replace existing `preferences.locale`.
- Remove `profile.email` per a valid customer request.

```java
MutateInResult changed = customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.insert(
            "preferences.timezone", "Asia/Ho_Chi_Minh"),
        MutateInSpec.replace(
            "preferences.locale", "en-US"),
        MutateInSpec.remove(
            "profile.email")
    )
);
```

If the whole request succeeds, all changes apply **together** to document `customer::42`. If `preferences.timezone` already exists and `insert` fails, you will never end up with "locale changed but email not removed" from partial commits within the same request.

### 14.1. Comparison with Three Separate Requests

```java
customers.mutateIn(
    id, List.of(MutateInSpec.insert(
        "preferences.timezone", "Asia/Ho_Chi_Minh")));
customers.mutateIn(
    id, List.of(MutateInSpec.replace(
        "preferences.locale", "en-US")));
customers.mutateIn(
    id, List.of(MutateInSpec.remove(
        "profile.email")));
```

Those three calls are **three separate mutations**. If the third call fails, the first two have already committed. This is unsuitable when business rules demand an all-or-nothing action on the document.

### 14.2. Spec Count Limit

Per the Sub-document API described in Java SDK 3.x, a single `mutateIn` can contain at most **16 specs**. Never split a 20-spec request into two requests and claim they remain jointly atomic. If you need to edit too many paths, revisit the schema or choose a stronger atomicity strategy.

### 14.3. Avoid Conflicting Parent and Child Operations

Example:

```java
List.of(
    MutateInSpec.remove("profile.address"),
    MutateInSpec.replace(
        "profile.address.city", "Ha Noi")
)
```

These specs contradict each other: the second relies on a parent being deleted. In a single request that both deletes a parent and modifies a child, never assume ordering causes the server to "recreate" the object. Design clean updates, avoid unnecessary path overlap, and verify semantics with integration tests.

## 15. Can You `insert` When a Field Is Already `null`?

Suppose:

```json
{
  "profile": {
    "phone": null
  }
}
```

The `phone` field **exists** in JSON, even though its value is `null`. Therefore:

- `insert("profile.phone", "...")` is not treated as a "new field"; the path already exists.
- `replace("profile.phone", "...")` replaces the null value with the string.
- `upsert("profile.phone", "...")` also updates the value.
- `remove("profile.phone")` removes the field completely from JSON.

### 15.1. Lookup to Check Field Existence

```java
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;

LookupInResult r = customers.lookupIn(
    "customer::42",
    List.of(
        LookupInSpec.exists("profile.phone")
    )
);

boolean hasPhoneField = r.exists(0);
```

This answers **whether the path exists**, not "whether the value is a valid phone number." JSON null, empty strings, and malformed phone numbers still require separate validation.

### 15.2. Auditing NULL vs. MISSING with SQL++

To separate documents lacking the field from documents storing JSON `null`, write two separate counts:

```sql
SELECT COUNT(1) AS missingCount
FROM `shop`.`app`.`customers` AS c
WHERE c.profile.phone IS MISSING;
```

looks only for missing fields, whereas:

```sql
SELECT COUNT(1) AS nullCount
FROM `shop`.`app`.`customers` AS c
WHERE c.profile.phone IS NULL;
```

looks for fields stored with JSON null. Never merge these two populations in reports, especially during migrations and mandatory-field checks.

## 16. Why Does Creating Missing Paths Not Fix a Broken Schema?

Suppose a V1 document stores `profile.address` as a string:

```json
{
  "profile": {
    "address": "Da Nang"
  }
}
```

V2 expects:

```json
{
  "profile": {
    "address": {
      "city": "Da Nang",
      "postal_code": "550000"
    }
  }
}
```

This command:

```java
customers.mutateIn(
    id,
    List.of(
        MutateInSpec.upsert(
            "profile.address.city", "Ha Noi")
            .createPath()
    )
);
```

should not be expected to convert a string address into an object automatically. Parent path `profile.address` already exists with **the wrong JSON type**. That requires an intentional schema migration:

1. Identify which V1 strings are valid addresses.
2. Parse and normalize them under explicit rules.
3. Build the complete V2 object (city, postal code if present).
4. Write conditionally with CAS to protect against concurrent writers.
5. Update `schema_version`.
6. Read back raw JSON and verify repository/SQL++ compatibility.

Never swallow `PathMismatch` and force an `upsert` to declare a migration successful.

## 17. CAS: Avoiding Overwrites When Conditions Depend on Read Values

`insert` and `replace` check path existence at mutation time. Yet business logic may need a **stronger condition** such as:

> Only change the email if the current email still matches the value the customer confirmed.

`lookupIn` returns both content and document CAS:

```java
LookupInResult before = customers.lookupIn(
    "customer::42",
    List.of(
        LookupInSpec.get("profile.email")
    )
);

String oldEmail = before.contentAs(0, String.class);
long expectedCas = before.cas();

if (!"lan@example.test".equals(oldEmail)) {
    throw new IllegalStateException(
        "Email has changed");
}
```

Write conditionally with CAS:

```java
import com.couchbase.client.java.kv.MutateInOptions;

customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.replace(
            "profile.email", "lan.new@example.test")
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
);
```

If another writer modifies the document between `lookupIn` and `mutateIn`, CAS mismatch rejects the mutation. **CAS protects the version of the entire document**, not just the email field. Even a mutation to `stats.visits` changes CAS.

### 17.1. CAS Is Not `schema_version`

- `schema_version` is an application-defined Java/JSON field.
- CAS is a mutation version token managed by Couchbase Server.
- `MutateInResult.cas()` is the CAS after a successful write.
- Spring Data `@Version` can tie optimistic locking to CAS; raw SDK calls do not read `@Version` from entities automatically.

### 17.2. Retrying After a CAS Conflict

Never call `replace` again with the same value and the new CAS while skipping state checks. On conflict:

1. Re-read the relevant business fields.
2. Verify whether the precondition still holds.
3. Decide whether to write again or return a conflict.
4. Bound retries and backoff to prevent infinite loops.
5. Reconcile external side effects if the workflow produces any.

Especially when `remove` relies on user confirmation, a document modified while waiting must be re-evaluated before deletion.

## 18. Timeouts: Success or Failure May Be Unknown

Suppose a client sends `upsert("preferences.timezone",...)`, the server executes it, and the response is lost. The client sees a timeout and does not know whether the mutation committed.

Retrying `upsert` with the same value may leave identical JSON, yet **does not mean** the application achieved an exactly-once workflow: CAS, audits, timestamps, or external events may still change. With `insert`, a retry can throw `PathExistsException` because the first call succeeded; never blindly treat that as a fresh failure.

For `remove`, retrying after a successful deletion can throw path-not-found. If a service wants "ensure field is absent" semantics, verify final state before deciding success rather than failing on a contextless exception.

### 18.1. Idempotency Table

| Operation | Re-sending Same Input | Things to Watch Out For |
| --- | --- | --- |
| `insert` | Second call fails because field now exists | Check whether the existing value matches the prior request. |
| `replace` | Usually preserves the same JSON value | Still a new mutation; CAS, audit, and TTL can change. |
| `upsert` | Usually preserves the same JSON value | Does not guarantee other side effects ran only once. |
| `remove` | Second call fails with missing path | Decide between "delete once" and "ensure absent." |
| `increment` | Can increment twice | Not idempotent; needs operation ID/reconciliation. |
| `arrayAppend` | Can append two elements | Not idempotent; needs business-layer deduplication. |

On timeout, never conclude "the server definitely did not write." Use readback, CAS, or operation IDs proportional to business criticality. Never put unbounded retries inside `catch (Exception)`.

## 19. CAS and Multiple Specs: Applying a Group Atomically

You can add a phone number, set its verified status, and remove a legacy field in one mutation:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.insert(
            "profile.phone", "+84-901-234-567"),
        MutateInSpec.upsert(
            "profile.phone_verified", false),
        MutateInSpec.remove(
            "profile.legacy_phone")
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
);
```

**Precondition:** in the matching test document, `profile.phone` does not exist yet, `profile.legacy_phone` currently exists, and parent paths are valid. If any spec violates its condition, **the entire request fails** and never leaves `phone` written without `legacy_phone` deleted.

On CAS mismatch, none of the request's specs commit. Still, CAS does not validate phone number formats or field edit permissions: the application must still enforce authorization and validation.

### 19.1. What Happens When One Spec Fails?

Couchbase Sub-document `mutateIn` executes an atomic mutation on a single document. If one spec hits `PathExists`, `PathNotFound`, or `PathMismatch`, the mutation request commits nothing partially.

Test steps:

1. Write the initial fixture.
2. Send a multi-spec mutation with one duplicate `insert`.
3. Catch the exception.
4. Re-read all targeted fields.
5. Assert **no field changed**.
6. Check metadata/TTL per test contract if applicable.

Never test only for the exception without reading back the body.

## 20. Outer Document: `StoreSemantics` Is Not Field-Level `upsert`

In SDK 3.x, `MutateInOptions.storeSemantics(...)` controls whether the outer document itself may be created, separate from individual mutation specs.

Conceptual example creating a new document:

```java
import com.couchbase.client.java.kv.StoreSemantics;

customers.mutateIn(
    "customer::new-100",
    List.of(
        MutateInSpec.insert(
            "profile.display_name", "Mai")
            .createPath()
    ),
    MutateInOptions.mutateInOptions()
        .storeSemantics(StoreSemantics.INSERT)
);
```

Here:

- `StoreSemantics.INSERT` requires the outer document not to exist yet.
- `MutateInSpec.insert` requires the target field not to exist yet.
- `createPath()` allows creating parent JSON objects per SDK/server support.
- These are **three separate decisions**.

Other values like `StoreSemantics.UPSERT` or `REPLACE` apply at the **document level**. If you need to create a customer document containing required fields, schema version, and Spring Data metadata, prefer entities/repositories or a validated full JSON body instead of creating a document holding only a display name.

Never use an SDK mutation to create documents that violate contracts and break subsequent repository reads.

## 21. Setting and Preserving Expiry/TTL

Expiry is document-level metadata. Modifying `profile.email` with `mutateIn` is not the same as editing a JSON `expires_at` field or automatically choosing a TTL policy.

To preserve expiration time:

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.replace(
            "preferences.locale", "en-US")
    ),
    MutateInOptions.mutateInOptions()
        .preserveExpiry(true)
);
```

If business logic wants to set a new expiry, use `expiry(Duration)` per your API version:

```java
import java.time.Duration;

customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.upsert(
            "preferences.locale", "en-US")
    ),
    MutateInOptions.mutateInOptions()
        .expiry(Duration.ofMinutes(30))
);
```

**Never apply short TTLs to long-lived customer profile records** by copying a session/cache example. In tests, verify actual expiry with appropriate SDK metadata/APIs, noting that bucket/collection max TTL and server version can affect behavior.

### 21.1. Durability

A mutation can specify durability when required:

```java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.replace(
            "preferences.locale", "en-US")
    ),
    MutateInOptions.mutateInOptions()
        .durability(DurabilityLevel.MAJORITY)
);
```

Durability differs from atomicity and CAS:

- **Atomicity:** specs within the same `mutateIn` commit or abort together.
- **CAS:** request is rejected if the document changed from the expected version.
- **Durability:** how strongly the mutation is persisted/replicated before confirmation.
- **Query consistency:** when SQL++/GSI observes the mutation.

Do not raise durability unconditionally when the workload does not need it, as it increases latency and requires a suitable cluster topology.

## 22. What Operations Does Spring Data `CouchbaseTemplate` Offer?

Depending on **Spring Data Couchbase version**, `CouchbaseTemplate` offers fluent sub-document mutations. Starting in Spring Data Couchbase 5.1, the reference guide describes `mutateInById` and four path operations:

- `withInsertPaths(...)`
- `withUpsertPaths(...)`
- `withReplacePaths(...)`
- `withRemovePaths(...)`

Example entity `CustomerDocument`:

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

    // Constructors and getters/setters belong to the application.
}
```

Template mutation:

```java
CustomerDocument patch = new CustomerDocument();
patch.setId("customer::42");
patch.setProfile(profileWithNewDisplayName);

couchbaseTemplate.mutateInById(CustomerDocument.class)
    .withReplacePaths("profile.displayName")
    .one(patch);
```

This illustrates using a **property path** as described for Template; `profileWithNewDisplayName` is a previously constructed and validated Java domain variable. If the entity maps `displayName` to `display_name` via `@Field`, verify the actual Spring Data mapping and stored JSON field name in an integration test rather than assuming every custom converter handles field-level patches identically.

### 22.1. Important Boundary: Template Is Not Raw SDK

- `mutateInById` is a Spring Data entity/type-driven API and is version-dependent.
- `Collection.mutateIn` takes a document key and raw `MutateInSpec`s.
- SDK paths use **actual JSON names** like `profile.display_name`.
- Template paths follow the entity's property mapping for your version.
- Raw SDK calls do not invoke `CouchbaseCustomConversions`, auditing callbacks, `@Version`, or Spring Data domain methods.

If Template does not expose a per-spec `createPath()` option in your version, never invent a `withCreatePath(...)` method. Use the SDK with an explicit mapper, or adjust schemas / initialize objects through a valid entity path.

### 22.2. CAS on Template

Template documentation describes `withCasProvided()` when passing CAS from an entity's `@Version` field:

```java
patch.setVersion(previousCas);

couchbaseTemplate.mutateInById(CustomerDocument.class)
    .withReplacePaths("profile.displayName")
    .withCasProvided()
    .one(patch);
```

`previousCas` must come from a prior read of the document. When using raw SDK calls, pass CAS in `MutateInOptions.cas(...)`; never expect the SDK to extract it from a Java entity.

### 22.3. Reactive Template

With `ReactiveCouchbaseTemplate` in versions supporting `mutateInById`:

```java
import reactor.core.publisher.Mono;

Mono<CustomerDocument> updated =
    reactiveCouchbaseTemplate
        .mutateInById(CustomerDocument.class)
        .withReplacePaths("profile.displayName")
        .one(patch);
```

The publisher executes only upon subscription. Never assume `ReactiveCouchbaseTemplate` exposes every SDK `MutateInSpec`. When capabilities beyond Template are needed, use `Collection.reactive().mutateIn(...)` with explicit JSON paths.

## 23. Custom Conversions and Type Hints Can Make Paths Differ from Expectations

Suppose a Java entity declares:

```java
@Field("display_name")
private String displayName;
```

Spring Data stores the JSON field as `display_name`. A raw SDK `MutateInSpec.replace("profile.displayName",...)` will fail or create a separate field via upsert because JSON has no such property.

Or a custom converter writes Java `Money` as string `"1999|USD"` instead of an object. Then `MutateInSpec.replace("price.amountMinor",...)` no longer points to a valid nested field.

### 23.1. Read/Write Paths Must Share One Contract

A mixed application often includes:

1. Repositories creating full entities.
2. `CouchbaseTemplate` running patches by entity property path.
3. SDK `mutateIn` creating nested paths with `createPath`.
4. SQL++ reading reports by JSON paths.
5. A Node.js/Go service writing documents directly.

Publish a single **storage contract**: field names, JSON types, optional/required rules, null/missing semantics, array shapes, schema versions, type hints, and expiry policies. Never test Java round-trips alone.

### 23.2. Arbitrary Removal of `_class`/Metadata Breaks Mapping

Never allow users to delete or overwrite `_class`/type aliases, `schema_version`, or discriminator fields relied on by domain readers. The Sub-document API only sees JSON paths and has no idea which fields are mandatory Spring Data metadata.

## 24. Schema Migration: From Flat Fields to Nested Paths

Suppose V1 is:

```json
{
  "displayName": "Lan",
  "phone": "+84-901-234-567",
  "schema_version": 1
}
```

V2 is:

```json
{
  "profile": {
    "display_name": "Lan",
    "contacts": {
      "mobile": "+84-901-234-567"
    }
  },
  "schema_version": 2
}
```

Migration requires several decisions:

- Do all V1 documents contain `phone`?
- If both V1 and V2 fields already exist, which is authoritative?
- If `profile` is a string, how should it be handled?
- If `phone` is null, should `contacts.mobile` be created as null?
- Are older readers/writers still running on V1?
- Do historical fields need retention for rollback?
- Will CAS guard against losing concurrent updates?

### 24.1. A V1 → V2 Migration After Reading and Validating Data

Assume `lookupIn` already retrieved `oldDisplayName`, `oldPhone`, and `expectedCas`; the document has `schema_version`, both V1 fields exist, `profile` does not exist yet, and all values are valid.

```java
customers.mutateIn(
    "customer::42",
    List.of(
        MutateInSpec.insert(
            "profile.display_name", oldDisplayName)
            .createPath(),
        MutateInSpec.insert(
            "profile.contacts.mobile", oldPhone)
            .createPath(),
        MutateInSpec.remove("displayName"),
        MutateInSpec.remove("phone"),
        MutateInSpec.replace("schema_version", 2)
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
);
```

These specs illustrate a valid V1 JSON document. Creating multiple parent paths in **the same** request must be integration-tested on your running server/SDK version, especially when paths share a newly created parent. Never assume every order or V1 shape behaves identically.

If one V1 field is missing, `remove` fails the entire mutation. If `profile` exists with the wrong type, `createPath()` cannot migrate it automatically. Classify fixtures first rather than blindly applying one multi-spec list to uninspected documents.

### 24.2. Migrations Should Re-Read Documents and Query Audits

After each batch:

1. Read raw JSON by ID to verify V2 has the expected fields.
2. Confirm V1 fields were deleted so two sources of truth do not linger.
3. Read back through repository/`CouchbaseTemplate` to verify mapping.
4. Use SQL++ to audit V1/V2 counts with proper indexes and query consistency.
5. Monitor CAS conflicts, TTL retention, serializer errors, and unmigrated counts.
6. Remove V1 reader support only after every producer/consumer supports V2 or all data is migrated.

`schema_version` is an application field that does not magically convert the whole collection to V2; each document migrates individually, so design for the mixed-schema transition window.

## 25. SQL++/GSI After Inserting, Replacing, or Removing Fields

Sub-document KV writes directly to the body by key; it does not use Global Secondary Indexes to **locate** the document. Yet whenever an indexed field changes, Couchbase maintains the associated indexes under its indexing pipeline.

Example query by city:

```sql
SELECT META(c).id AS customerId,
       c.profile.address.city
FROM `shop`.`app`.`customers` AS c
WHERE c.profile.address.city = "Ha Noi";
```

Illustrative index:

```sql
CREATE INDEX ix_customers_city
ON `shop`.`app`.`customers`(
    profile.address.city
);
```

If `mutateIn` adds `profile.address.city` using `createPath()`, queries/indexes will see the new JSON field once GSI catches up. If the path is removed, predicates on that path will stop matching that document.

### 25.1. Read-After-Write via KV vs. Read-After-Write via SQL++

`lookupIn` by key reads the body from the KV service; a SQL++ query through a secondary index may not observe the mutation immediately unless consistency requires it. When debugging:

- KV `lookupIn` returns the new field → the KV mutation succeeded.
- SQL++ does not return the record yet → inspect query consistency, index state, paths, and predicates.
- Query filters `profile.address.city` while the SDK wrote `profile.city` → that is a schema/path mismatch, not index lag.

You can set an appropriate query scan consistency such as `REQUEST_PLUS` when tests require read-after-write, while evaluating the latency cost.

### 25.2. Removing a Field Can Change Index Coverage

A simple index on `profile.email` follows specific indexing rules regarding documents missing that field, especially when the leading key is MISSING. Never assume `remove` only shrinks payload size without affecting query coverage or selectivity. Test counts and `EXPLAIN` whenever business queries depend on field presence or absence.

## 26. Common Errors for Each Operation

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| `insert` fails when adding a new field | Target field already exists (including JSON null) | Inspect raw JSON; decide whether overwrite is permitted. |
| `replace` fails during update | Path missing or parent differs from schema | For required fields, report corrupt data; do not blindly upsert. |
| `upsert` fails on nested path | Parent object does not exist | Consider `createPath()` if schema permits. |
| `createPath()` does not help | Parent is a wrong-type scalar/array | Migrate; never force-convert and lose data. |
| Second `remove` fails | Path was already deleted | Define idempotency/readback policy. |
| `remove` breaks entity reads | Deleted a required field or type hint | Restore/migrate per storage contract. |
| Upsert creates typo field | `createPath()` enabled on misspelled path | Use whitelisted constants and integration tests. |
| Deleting address wipes multiple fields | `remove("profile.address")` instead of leaf | Check path scope before mutating. |
| Changing city drops postal code | Replaced entire parent object | Replace only `profile.address.city`. |
| Two writers overwrite each other | Missing CAS for snapshot-dependent logic | `lookupIn` + CAS and conditional retry. |
| Cannot add field when document ID is missing | Confused path insert with outer doc insert | Check `StoreSemantics` or full document creation. |
| SQL++ misses newly created field | GSI consistency / index lag | KV lookup, query consistency, `EXPLAIN`. |
| Template and SDK edit different names | Java property path ≠ JSON field path | Align `@Field`, converters, and raw JSON contract. |
| Reactive update “never runs” | Publisher never subscribed | Verify completion/error signals. |
| Timeout + retry causes duplicates | Did not check outcome/idempotency | Readback, operation ID, CAS. |

SDK errors surface as `PathNotFoundException`, `PathExistsException`, `PathMismatchException`, or context-carrying multi-mutation errors depending on version. Document-level errors such as not found, unauthorized, timeout, or CAS mismatch must be distinguished from JSON path errors.

## 27. A Typed Persistence Adapter Instead of Arbitrary Paths

Never design an endpoint like:

```java
// Anti-pattern: client-supplied path passed straight to the SDK.
customers.mutateIn(
    customerId,
    List.of(MutateInSpec.upsert(
        userSuppliedPath, userSuppliedValue).createPath())
);
```

A client could modify `roles`, `_class`, `schema_version`, `balance_minor`, or cross-tenant data if the service lacks strict controls.

Better design:

```java
public interface CustomerProfilePatchPort {
    void addPhoneIfAbsent(
        String customerId, String phone);

    void changeDisplayName(
        String customerId, String newName);

    void removeEmail(
        String customerId);
}
```

Implement the adapter with constant paths:

```java
import java.util.List;
import java.util.Objects;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.MutateInSpec;

public final class CustomerProfilePatchStore {
    private static final String DISPLAY_NAME =
        "profile.display_name";
    private static final String PHONE =
        "profile.phone";
    private static final String EMAIL =
        "profile.email";

    private final Collection customers;

    public CustomerProfilePatchStore(Collection customers) {
        this.customers = Objects.requireNonNull(customers);
    }

    public void addPhoneIfAbsent(
            String id, String phone) {
        if (phone == null || phone.isBlank()) {
            throw new IllegalArgumentException(
                "Phone is required");
        }

        customers.mutateIn(
            id,
            List.of(MutateInSpec.insert(PHONE, phone))
        );
    }

    public void changeDisplayName(
            String id, String displayName) {
        if (displayName == null ||
            displayName.isBlank()) {
            throw new IllegalArgumentException(
                "Display name is required");
        }

        customers.mutateIn(
            id,
            List.of(MutateInSpec.replace(
                DISPLAY_NAME, displayName))
        );
    }

    public void removeEmail(String id) {
        customers.mutateIn(
            id,
            List.of(MutateInSpec.remove(EMAIL))
        );
    }
}
```

This pattern illustrates a path whitelist and basic validation; real applications must add **user/tenant authorization**, CAS when needed, auditing, data retention/consent, error classification, and retry policies. Never assume `removeEmail` alone satisfies every legal requirement for erasing data from indexes, backups, or external systems.

## 28. Reactive API: Same Semantics, Different I/O Scheduling

The Couchbase SDK provides `Collection.reactive().mutateIn(...)`, returning a Project Reactor `Mono<MutateInResult>`:

```java
import reactor.core.publisher.Mono;

Mono<MutateInResult> mutation =
    customers.reactive().mutateIn(
        "customer::42",
        List.of(
            MutateInSpec.upsert(
                "preferences.timezone", "Asia/Ho_Chi_Minh")
        )
    );
```

The publisher executes only when subscribed/verified along the reactive lifecycle. It does not automatically handle concurrency or Java domain mapping.

### 28.1. Testing with `StepVerifier`

```java
import reactor.test.StepVerifier;

StepVerifier.create(mutation)
    .assertNext(result -> {
        assert result.cas() != 0;
    })
    .verifyComplete();
```

For negative tests, `expectErrorSatisfies` lets you inspect the error type. After the mutation completes, read raw JSON to verify the storage contract rather than only verifying `Mono` completion.

### 28.2. Reactive Does Not Merge Two Requests Into One Atomic Mutation

`customers.reactive().lookupIn(...).flatMap(before -> customers.reactive().mutateIn(...))` is still **two requests**. If the write depends on read state, pass CAS from `before.cas()`. And running two `mutateIn` calls on two document keys inside `Mono.then` does not create a distributed transaction.

## 29. Integration Tests: Setup on a Dedicated Collection

Use a dedicated fixture key such as `customer::subdoc::test-006`:

```java
import com.couchbase.client.java.json.JsonObject;

String testId = "customer::subdoc::test-006";

JsonObject initial = JsonObject.create()
    .put("profile", JsonObject.create()
        .put("display_name", "Lan")
        .put("email", "lan@example.test"))
    .put("preferences", JsonObject.create()
        .put("locale", "vi-VN"))
    .put("schema_version", 2);

customers.insert(testId, initial);
```

The key must not exist before `insert`; use an isolated test collection or per-test key and clean up afterward. **Never run tests against a production collection.**

### 29.1. Testing `insert` Only Adds a New Field

```java
customers.mutateIn(
    testId,
    List.of(MutateInSpec.insert(
        "profile.phone", "+84-901-234-567"))
);

LookupInResult found = customers.lookupIn(
    testId,
    List.of(
        LookupInSpec.get("profile.phone"),
        LookupInSpec.get("profile.display_name"))
);

assert "+84-901-234-567".equals(
    found.contentAs(0, String.class));
assert "Lan".equals(
    found.contentAs(1, String.class));
```

Negative test: repeat `insert("profile.phone", "another")`, expect a path-exists error and confirm the original phone stays intact.

### 29.2. Testing `replace` Does Not Create New Fields

```java
customers.mutateIn(
    testId,
    List.of(MutateInSpec.replace(
        "profile.display_name", "Lan Nguyen"))
);
```

Re-read `profile.display_name` via KV; confirm email/phone stayed untouched. Negative test `replace("profile.age", 20)` when `age` is missing and assert failure.

### 29.3. Testing `upsert` Creates or Replaces an Optional Field

```java
customers.mutateIn(
    testId,
    List.of(MutateInSpec.upsert(
        "preferences.timezone", "Asia/Ho_Chi_Minh"))
);

customers.mutateIn(
    testId,
    List.of(MutateInSpec.upsert(
        "preferences.timezone", "UTC"))
);
```

After these two separate mutations, the final timezone is `UTC` (assuming no other writer); this test only illustrates upsert in both states, not atomicity across two calls.

### 29.4. Testing `remove` Produces MISSING, Not NULL

```java
customers.mutateIn(
    testId,
    List.of(MutateInSpec.remove(
        "profile.email"))
);

LookupInResult result = customers.lookupIn(
    testId,
    List.of(
        LookupInSpec.exists("profile.email"))
);

assert !result.exists(0);
```

Read the raw body `customers.get(testId).contentAsObject()` to confirm key `email` is absent. Repeat `remove` and verify your `PathNotFound` handling policy.

### 29.5. Testing `createPath()` with a Missing Parent

```java
customers.mutateIn(
    testId,
    List.of(
        MutateInSpec.insert(
            "profile.contacts.mobile", "+84-901-234-567")
            .createPath()
    )
);

LookupInResult after = customers.lookupIn(
    testId,
    List.of(
        LookupInSpec.get("profile.contacts.mobile"))
);

assert "+84-901-234-567".equals(
    after.contentAs(0, String.class));
```

Negative test with `profile.contacts` as a string in a **separate fixture**; confirm it is not arbitrarily converted into an object.

### 29.6. Testing Multiple Specs and Rollback

Create a fixture having `profile.email` and `preferences.locale`, and intentionally call `insert` on `preferences.locale` (already present):

```java
customers.mutateIn(
    testId,
    List.of(
        MutateInSpec.replace(
            "profile.display_name", "WouldChange"),
        MutateInSpec.insert(
            "preferences.locale", "en-US"),
        MutateInSpec.remove("profile.email")
    )
);
```

Expect the whole request to fail; after catching the exception, confirm display name, locale, and email remain in the state **immediately prior to the test**. Do not reuse a fixture whose email was deleted in `29.4` without resetting it and then expect email to exist. Each test must be isolated or re-seeded.

### 29.7. Testing CAS Conflict with Two Writers

1. Client A calls `lookupIn`, capturing value and CAS.
2. Client B uses `mutateIn` to update `stats.visits` or another field.
3. Client A attempts `replace` on email with the stale CAS.
4. Expect a CAS conflict.
5. Re-read and re-evaluate preconditions before retrying.

CAS belongs to the entire document, so Writer B editing any field makes Client A's CAS stale.

## 30. Mandatory Test Matrix for the JSON Contract

| Test Case | Prior State | Expected Result |
| --- | --- | --- |
| Insert absent field | Valid parent object | Field created. |
| Insert existing field | String/number/object value | Path-exists error; no overwrite. |
| Insert on JSON null | Path holds null | Fails because path already exists. |
| Replace existing field | Valid field | Value replaced; siblings intact. |
| Replace missing field | Parent present, field absent | Path-not-found error. |
| Upsert new field | Parent present | Field created. |
| Upsert existing field | Parent present | Field replaced. |
| Remove existing field | Valid field | Path becomes MISSING. |
| Remove missing field | Field absent | Error handled per policy. |
| createPath missing parent | Valid ancestor types | Creates parent objects and target field. |
| createPath wrong-type parent | Parent is incompatible string/array | Schema error; existing value preserved. |
| createPath typo | Misspelled path | Test catches stray field even if SDK succeeded. |
| Nested array element | Valid index, object element | Updates target field while index holds. |
| Stale array index | Another writer inserted/removed | CAS conflict or index re-resolution. |
| Multi-spec success | All specs valid | All fields update together. |
| Multi-spec failure | One spec invalid | No partial commit. |
| Stale CAS | Document modified since read | Mutation rejected. |
| Timeout | Server may have committed | Readback; no blind retry. |
| TTL preserve | Document has expiry | Expiry preserved per policy and SDK. |
| Durability | Requested level | Outcome/latency matches cluster. |
| Java mapping | `@Field`/converter differs from Java name | SDK path matches raw JSON; entity reads cleanly. |
| SQL++ index | Field added/removed | Queries, `EXPLAIN`, and consistency accurate. |
| Reactive | `Mono` success/error | Publisher subscribed and verified. |
| Security | Client tries to remove `roles`/`_class` | Blocked at the application layer. |

## 31. API Selection Flow for a Use Case

```mermaid
flowchart TD
    A["Need to update a field"] --> B{"Document key known?"}
    B -->|No| C["Query by predicate with SQL++ / repository"]
    B -->|Yes| D{"Domain need?"}
    D -->|"Full aggregate / callbacks / complex validation"| E["Repository or CouchbaseTemplate + CAS"]
    D -->|"Just a few JSON paths"| F{"Does target field exist?"}
    F -->|"Must be absent"| G["insert"]
    F -->|"Must already exist"| H["replace"]
    F -->|"May or may not exist"| I["upsert"]
    F -->|"Must delete completely"| J["remove"]
    G --> K{"Parent missing?"}
    I --> K
    K -->|Yes| L["Consider createPath + schema validation"]
    K -->|No| M["mutateIn with exact key/path"]
    H --> M
    J --> M
    L --> M
    M --> N["Add CAS if snapshot-dependent; verify TTL/idempotency"]
```

Remember that this flowchart is only a selection aid. With MISSING/NULL fields or mixed V1/V2 records, inspect real data before choosing an operation. When updates span multiple fields of one aggregate, combine specs in a single `mutateIn`; when spanning multiple document keys, evaluate transactions or another consistency architecture.

## 32. Hands-on Exercises

### Exercise 1 — Insert and PathExists

Seed a customer lacking `profile.phone`. Insert the phone, read back raw JSON, then insert the same field again. Explain why the second call fails and why falling back to `upsert` to "fix the error" is a business decision rather than a default catch handler.

### Exercise 2 — Replace and Optional Fields

Try replacing `profile.display_name` (required) and `preferences.timezone` (optional and absent). Compare the results. Use `upsert` for timezone and explain why the right operation differs.

### Exercise 3 — Remove vs. Null

Prepare three fixtures: `email` MISSING, `email` JSON null, and `email` valid string. Try `remove`; run SQL++ with `IS MISSING` and `IS NULL`, compare counts, and explain why a Java null setter does not mean the field was deleted from JSON.

### Exercise 4 — Creating Nested Paths

Create a fixture lacking `profile.contacts` and use `insert(...).createPath()`. Try the same call without `createPath()`, and also on a fixture where `contacts` is a scalar. Record the error types and before/after JSON.

### Exercise 5 — Catching Typos and Protecting Paths

Intentionally use `profile.contcats.mobile` with `createPath()`. Inspect the unexpected field created in the document. Design a typed adapter exposing only business operations rather than accepting raw client paths.

### Exercise 6 — CAS and Concurrent Writers

Client A reads email + CAS; Client B changes locale. Client A attempts to replace email with the stale CAS and verifies rejection. Implement a retry that re-reads and re-validates, and explain the trade-off of document-wide CAS.

### Exercise 7 — Atomic Multi-Spec

Combine inserting timezone, replacing display name, and removing email in one mutate-in. Seed a fixture where timezone already exists so `insert` fails. Confirm no partial commit occurred. Repeat cleanly on a valid fixture.

### Exercise 8 — Spring Data Template and SDK Interoperability

Define `CustomerDocument` with `@Field("display_name")`. Save via repository, update a property via `CouchbaseTemplate.mutateInById` on a supporting version, then edit raw JSON via the SDK. Compare path names, type hints, CAS, and entity readback.

### Exercise 9 — Schema Evolution

V1 stores `phone` at root; V2 stores `profile.contacts.mobile`. Write a CAS-guarded migration using `createPath()`, root `remove`, and `replace("schema_version",2)` in one mutation. Test on complete V1, V1 missing phone, wrong-type parent, CAS conflict, and mixed schemas.

### Exercise 10 — Reactive and Read-After-Write

Use `customers.reactive().mutateIn` to upsert timezone; verify completion with `StepVerifier`, then run `lookupIn` by key. Execute a SQL++ query by timezone with appropriate consistency and explain why GSI may not reflect the mutation instantaneously.

### Self-Check Questions

1. What is the core difference among `insert`, `replace`, `upsert`, and `remove`?
2. Can `insert` overwrite an existing field?
3. Is a field holding JSON null treated as MISSING by `insert`?
4. When does `replace` help catch schema drift?
5. How does path-level `upsert` differ from full-document `Collection.upsert`?
6. Why is `remove` not equivalent to writing JSON null?
7. What happens when you `remove` a path that does not exist?
8. Why can a missing parent object cause `insert` or `upsert` to fail?
9. What can `createPath()` create, and what can it not fix automatically?
10. Why can enabling `createPath()` unconditionally produce bad JSON?
11. Does every `MutateInSpec` support `createPath()`?
12. What can be lost if you replace the entire `profile.address` object?
13. How does `replace("tags[0]",...)` differ in goal from `arrayInsert("tags[0]",...)`?
14. Why should an array index never be treated as a stable business ID?
15. Can multiple specs in one `mutateIn` commit partially when one spec fails?
16. Why can a CAS guard conflict even if another writer only updated stats?
17. How do CAS and `schema_version` differ?
18. Why can retrying `insert` after a timeout throw path-exists even though the first call succeeded?
19. At what level does `StoreSemantics.INSERT` differ from `MutateInSpec.insert`?
20. Which two TTL policies do `preserveExpiry` and `expiry` serve?
21. Does durability make SQL++ queries see mutations immediately?
22. Does raw SDK access automatically apply Spring Data `@Field`?
23. Why must you check custom conversions before patching nested JSON paths?
24. Is `CouchbaseTemplate.mutateInById` independent of framework version?
25. Does a reactive `Mono` guarantee I/O ran before subscription?
26. If you need to remove a field across two document keys, is one mutate-in enough?
27. Why is path-level authorization needed in addition to collection RBAC?
28. Which tests distinguish path errors from query/index consistency?
29. Which operations can a V1 → V2 migration combine in a single request?
30. When should you prefer a full-entity repository over path-based patching?

## 33. References

- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `insert`, `replace`, `upsert`, `remove`, `createPath`, atomicity, and error handling.
- [Couchbase Java SDK — MutateInSpec Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInSpec.html): signatures and preconditions of each mutation spec.
- [Couchbase Java SDK — Insert Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/Insert.html): `insert` and fluent `createPath()`.
- [Couchbase Java SDK — Upsert Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/Upsert.html): `upsert` and fluent `createPath()`.
- [Couchbase Java SDK — MutateInOptions Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInOptions.html): CAS, store semantics, expiry, and durability.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): outer document operations and CAS.
- [Couchbase Java SDK — Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html): optimistic concurrency and CAS.
- [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `mutateInById` and the four version-dependent mutation operations.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Field`, `@Version`, type hints.
- [Spring Data Commons — Custom Conversions](https://docs.spring.io/spring-data/commons/reference/custom-conversions.html): boundary between Spring Data conversions and raw SDK values.
- [Couchbase Server — SQL++ Data Types](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/datatypes.html): `MISSING`, `NULL`, and JSON types.
- [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): indexes on JSON paths and impact of added/removed fields.

> **Conclusion:** Choose `insert` for "add only if absent," `replace` for "update only if already present," `upsert` when either is allowed, and `remove` when a field must be deleted from JSON. `createPath()` is solely a tool for **creating missing parent paths in valid cases**, not a cure-all for broken schemas. With Spring Data Couchbase, wrap these operations inside **JSON contracts, business authorization, CAS, TTL, migration strategies, and raw-document tests** so small edits never cause data loss or misdirected updates.
