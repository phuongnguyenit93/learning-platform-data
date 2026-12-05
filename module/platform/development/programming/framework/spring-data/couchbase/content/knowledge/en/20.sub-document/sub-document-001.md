# Reading or Modifying Part of a Document Instead of Transferring the Entire JSON

## 1. Why Are Sub-document Operations Needed?

In the **SPRING_DATA_COUCHBASE** module, an application builds its Couchbase data access layer using Spring Data: mapping entities to JSON documents, using repositories or `CouchbaseTemplate`, querying with SQL++, designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. The familiar way to modify a property is:

1. Read the entire document into an entity.
2. Change a field in Java.
3. Write back the entire document using `save` or `replace`.

That is a reasonable approach when you need to inspect, modify, or validate the **entire aggregate**. However, with a large JSON document, sometimes the application only needs to read `profile.display_name`, increment `stats.views`, or append a label to `tags`. Transferring the entire body for a small change can waste bandwidth, serialization, and memory allocation, and increase the risk of overwriting out-of-scope fields if concurrency is not managed properly.

Couchbase provides the **Sub-document API** over Key-Value (KV) to read or mutate **one or more paths inside a document**:

- `lookupIn`: reads specific values/paths without requesting the entire body to be returned.
- `mutateIn`: performs add, replace, remove, counter increment, or array modification operations at specified paths.

Sub-document does not create an independent "child document"; all paths still belong to the **same document key** within a collection.

### Objectives

After this lesson, you will be able to:

1. Distinguish full-document `get/replace` from path-based `lookupIn/mutateIn`.
2. Use the Couchbase Java SDK to read/write part of a JSON document without transferring the entire body again.
3. Understand `get`, `exists`, `count`, and `insert`, `upsert`, `replace`, `remove`, array operations, and counters.
4. Evaluate atomicity within **one document**, limitations across multiple documents, and CAS conditions.
5. Understand the effects of TTL, durability, Spring Data annotations, `@Version`, `@Field`, and custom conversions.
6. Choose appropriately between SDK sub-document, repository/template, and SQL++.
7. Design error handling, migrations, testing, and performance observability for real-world deployments.

## 2. Sample Document Used Throughout

Suppose the collection `shop`.`app`.`users` has document key `user::42`. Body:

```json
{
  "_class": "com.example.UserDocument",
  "profile": {
    "display_name": "Lan",
    "city": "Da Nang",
    "email": "lan@example.test"
  },
  "stats": {
    "views": 17,
    "likes": 3
  },
  "tags": ["new", "member"],
  "preferences": {
    "locale": "vi-VN",
    "notifications": true
  },
  "schema_version": 1
}
```

If you only want to read the display name, increment views, and add the `"vip"` tag, you do not need to load all of `profile`, `preferences`, and the other fields just to adjust one value.

### 2.1. Comparing Operation Flows

```mermaid
flowchart TD
    A["Need to update stats.views"] --> B{"Need to inspect/update the whole aggregate?"}
    B -->|"Yes"| C["Repository/template: read entity, check invariants, save"]
    B -->|"No, only a few JSON paths"| D["KV sub-document"]
    D --> E["lookupIn: read only the needed paths"]
    D --> F["mutateIn: update the specified paths"]
    C --> G["Couchbase document"]
    E --> G
    F --> G
```

Do not interpret the diagram as "sub-document is always faster." The benefit depends on document size, number of fields accessed, network load, operation complexity, and the number of KV round trips. An operation handling multiple complex invariants may be better suited to reading the full entity and writing with CAS.

## 3. How Does Sub-document Differ from the Full-Document API?

| Criterion | Full-document `get`/`replace` | `lookupIn`/`mutateIn` |
| --- | --- | --- |
| Data returned on read | Full body | Only requested paths |
| Payload on write | Usually sends the full new body | Sends a list of operations/paths/values |
| Java modeling | Can map entities via Spring Data | Operates directly on JSON paths via SDK |
| Multi-field control | Whole body, easy to run domain validators | Declared paths/specs, must guard invariants manually |
| Atomicity | A full-document mutation is atomic | A single `mutateIn` with multiple specs applies atomically on the **same** document |
| CAS | Can write with a CAS condition | Can use CAS in `MutateInOptions` |
| TTL | Must be designed per mutation type and options | Also must specify the appropriate expiry/preserve expiry policy |
| SQL++ indexes | GSI reflects data after mutation | GSI still must be updated for related fields/indexes |
| Multi-document transactions | Not guaranteed just by using `replace` | Not guaranteed just by using `mutateIn` |

Sub-document belongs to **Key-Value access**. It is not a SQL++ `SELECT`/`UPDATE` query and is usually not an automatic method on `CouchbaseRepository`. Spring Data repositories handle Java entity mapping very well, but to use the specific operations of the Sub-document API, applications typically call the **Couchbase Java SDK Collection**.

### 3.1. What Sub-document Does Not Do Automatically

- Does not automatically run `MappingCouchbaseConverter` for the entire entity.
- Does not automatically understand `@Field` or invoke `CouchbaseCustomConversions` converters when you pass raw JSON paths/values.
- Does not automatically validate domain invariants of the object containing the modified field.
- Does not automatically apply the `@Version` policy on a previously read entity if you do not pass CAS.
- Does not automatically split a mutation into a transaction across multiple keys.
- Does not automatically create indexes, guarantee SQL++ read-after-write, or emit application-layer audit events.
- Does not automatically extend/preserve TTL according to business intent; expiry policy must be explicitly configured/verified.

## 4. Preparing the Couchbase Java SDK `Collection`

The Java examples below assume the application has already initialized a `Cluster` from a secure configuration (for example, a Spring bean connected to Couchbase). Do not hard-code credentials in code.

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;

// cluster is a bean/client whose lifecycle has already been created and managed.
Collection users = cluster
    .bucket("shop")
    .scope("app")
    .collection("users");

String id = "user::42";
```

- `shop` is the bucket.
- `app` is the scope.
- `users` is the collection.
- `user::42` is the document key.

If the application uses the default scope/collection, the way to obtain the collection may differ. Even so, **the document key remains the direct entry point for KV**; an arbitrary SQL++ condition across all documents is not a key lookup.

In Spring Data Couchbase, you can use the same connection configuration and managed collection, but you must verify the exact scope/collection selection mechanism used by the application. Do not assume that a repository operates on `shop.app.users` merely because SDK code selected that collection.

## 5. Partial Reads with `lookupIn`

The Java SDK provides specs to request parts of the body. Three commonly used operations:

- `LookupInSpec.get(path)`: retrieves the value at the path.
- `LookupInSpec.exists(path)`: checks whether the path exists.
- `LookupInSpec.count(path)`: counts elements in an array or object depending on API capabilities and data type.

### 5.1. Reading Multiple Paths in a Single Call

```java
import java.util.List;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;

LookupInResult result = users.lookupIn(
    "user::42",
    List.of(
        LookupInSpec.get("profile.display_name"),
        LookupInSpec.exists("profile.phone"),
        LookupInSpec.get("stats.views"),
        LookupInSpec.count("tags")
    )
);

String displayName = result.contentAs(0, String.class);
boolean phoneExists = result.exists(1);
long views = result.contentAs(2, Long.class);
int tagCount = result.contentAs(3, Integer.class);
```

**Result indexes follow the exact position of the spec in the list**, starting from 0. If you reorder specs and forget to update the `contentAs` index, the code may read the wrong field or fail with a type error. Encapsulate indexes as constants or separate parsing logic clearly in production code.

`exists` returns path-existence information, not a replacement for business validation rules. You need to distinguish a non-existent path from a path that exists but holds JSON `null` in domains where that distinction matters.

### 5.2. Reading Only One Path

```java
LookupInResult result = users.lookupIn(
    "user::42",
    List.of(LookupInSpec.get("preferences.locale"))
);

String locale = result.contentAs(0, String.class);
```

This is a reasonable approach if you only need `locale` while the body contains many unrelated fields. However, each KV call still has network overhead; if the same request needs ten fields, consider **combining multiple specs in a single `lookupIn`** rather than making ten network round trips.

### 5.3. What If the Path Does Not Exist?

If `LookupInSpec.get("profile.phone")` encounters a path that does not exist yet, the SDK may throw a path error or return a non-success spec status depending on the operation type and result API. Do not write code assuming every `get` on a missing path returns `null`.

For optional fields, use `exists` or the appropriate error/spec-status checking mechanism; for required fields, translate the error into a contextual domain result. Test separately:

- Document key does not exist.
- Document exists, but the `profile` object does not exist.
- `profile` exists, but `phone` is missing.
- `profile.phone` is JSON null.
- `profile.phone` is an object when Java expects a string.

## 6. Partial Updates with `mutateIn`

`MutateInSpec` defines each operation on a path. Common operations:

| Spec | Meaning | Things to Watch Out For |
| --- | --- | --- |
| `insert(path,value)` | Adds a new field/path if absent | An already-existing path may fail; the document must exist unless corresponding store semantics are set. |
| `upsert(path,value)` | Creates or replaces the value at the path | Different from **full-document** upsert; a missing parent path may require `createPath()`. |
| `replace(path,value)` | Replaces an existing path | Fails if the path is missing; suitable when you do not want to create fields accidentally. |
| `remove(path)` | Deletes a field/path | If the path does not exist, handle as an error instead of treating it as a successful update. |
| `arrayAppend(path,value)` | Appends an element to the end of an array | May create duplicate elements; requires a policy for duplicates. |
| `arrayPrepend(path,value)` | Prepends an element to the start of an array | Shifts the indexes of all other elements. |
| `arrayInsert(path,value)` | Inserts at a specified array position | Prone to races if multiple writers modify positions. |
| `arrayAddUnique(path,value)` | Adds to an array under supported uniqueness rules | Does not replace business uniqueness checks for complex JSON types. |
| `increment/decrement(path,delta)` | Updates an integer counter | Does not automatically enforce invariants on balances or monetary amounts. |

Each spec has a contract regarding path existence and JSON type; one invalid spec can cause the entire mutation request to fail. Avoid running multiple operations and assuming earlier specs were committed if the request fails.

### 6.1. Updating Display Name and Incrementing Views in One Request

```java
import java.util.List;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;

MutateInResult changed = users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.replace(
            "profile.display_name", "Lan Nguyen"),
        MutateInSpec.increment(
            "stats.views", 1)
    )
);

long newCas = changed.cas();
```

Both changes are within document `user::42`. If the entire request succeeds, they are applied together at the document level. If one spec is invalid, the application must handle the error instead of reporting that the name was changed or views were incremented.

**Important distinction:** `increment` on an integer field has different semantics from `get`, adding in Java, and `upsert`. Server-side increment avoids the race of a naive read-modify-write; however, it does not enforce full business workflows such as balance limits or state transition conditions.

### 6.2. `upsert` on a Field Is Not `upsert` of a New Document

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.upsert(
            "preferences.locale", "en-US")
    )
);
```

The `upsert` spec here applies to the **JSON path**; by default, document key `user::42` must still exist. If you want to create the document when the key is absent, the SDK provides store semantics options for mutate-in on supported versions. When using that option, consider type hints, required fields, and the entity contract, because a document containing only `preferences.locale` may be invalid for the repository.

### 6.3. Parent Path Does Not Exist Yet

Suppose the document does not have `preferences` yet. Upserting `preferences.locale` may fail because the parent path does not exist. With an SDK supporting the option to create intermediate paths:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.upsert(
            "preferences.locale", "vi-VN")
            .createPath()
    )
);
```

`createPath()` helps create intermediate objects when needed. It **does not safely turn a parent of the wrong type** (for example, `preferences` currently being a string) into an object; before relying on this feature, decide your policy for legacy/invalid schemas.

### 6.4. Removing an Optional Field

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.remove("profile.email")
    )
);
```

Removing a field is different from setting it to JSON `null`. In SQL++, `profile.email IS MISSING` and `profile.email IS NULL` are two different conditions. If the Spring Data model uses a record with a required email, removing it directly via the SDK may cause the next `repository.findById` call to fail or return an entity with missing data.

## 7. JSON Paths: Actual Names, Nesting, and Array Indexes

Sub-document paths are based on the **stored JSON field names**, not Java property names or getter names. For example:

```java
@Field("display_name")
private String displayName;
```

Spring Data maps Java `displayName` to JSON `display_name`. SDK subdoc code accessing the same field must use path `profile.display_name`, not `profile.displayName`.

### 7.1. Nested Paths

| JSON | Path |
| --- | --- |
| `{"profile":{"display_name":"Lan"}}` | `profile.display_name` |
| `{"stats":{"views":17}}` | `stats.views` |
| `{"preferences":{"notifications":true}}` | `preferences.notifications` |
| `{"items":[{"sku":"A","qty":2}]}` | `items[0].qty` |

Array indexes address the **current position**, not a stable element ID. When multiple writers append/remove/insert in an array, indexes can shift right before the mutation is applied. For lists whose elements carry a business ID, do not use array position as a durable identity.

### 7.2. Field Names Containing Dots or Special Characters

If a JSON key is literally named `"billing.address"`, it is **a single field name**, different from the nested object `{"billing":{"address":...}}`. Sub-document paths have escaping/quoting syntax for field names containing dots or special characters. Avoid concatenating raw user input directly into a path; use the escaping rules documented by the SDK and whitelist editable paths.

A good rule is to standardize easy-to-use JSON field names like `billing_address`, or `billing.address` only when a nested object is intentionally desired. Do not rely on the SDK "guessing" whether a dot is a separator or part of a key.

### 7.3. The Document Key Is Not a Sub-document Path

`META().id` is the document key in server metadata; there does not have to be an `id` field inside the JSON body. Do not use `MutateInSpec.upsert("id", ...)` to change a document key. If you need to change a key, that is an identity/storage migration with implications for uniqueness, references, and concurrency.

## 8. Array Operations: When Are They Safe and When Are They Error-Prone?

Given the document:

```json
{
  "tags": ["new", "member"]
}
```

Appending a tag at the end:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.arrayAppend("tags", "vip")
    )
);
```

Upon success, the array may become `["new","member","vip"]`. `arrayAppend` does not automatically guarantee uniqueness; two concurrent requests appending `"vip"` can create two entries. If you need deduplication for primitive JSON values, evaluate `arrayAddUnique` and its limitations; if tags are complex structures or uniqueness depends on multiple fields, design for that explicitly.

### 8.1. Positional Insertion Carries Concurrency Risks

`arrayInsert` at `items[0]` shifts every element's position. If another request updates `items[1]` based on the old array, the logical target element may have changed. You can combine CAS if you must ensure the array did not change between read and write, or use separate document IDs per item when the domain requires independent updates.

### 8.2. Do Not Use an Array as an Unbounded Ledger

Sub-document makes appending an event easy, but documents still have size limits and can become write hotspots. For unbounded event logs, audits, or transaction histories, consider **one document per event** or a bucketed/sharded model instead of appending everything into one huge array.

## 9. Counters: Atomic Increment Does Not Mean Invariant Validation

Incrementing `stats.views` is a form of counter:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.increment("stats.views", 1)
    )
);
```

Multiple requests incrementing a counter can be processed by the server without the application doing `get` → `views + 1` → `replace` on the full body. This is a good fit for subdoc counters.

However, if the field represents `balance_minor`, the problem is completely different:

- `decrement(balance_minor, amount)` does not automatically verify a non-negative balance.
- It does not automatically write a corresponding ledger event in another document at the same time.
- It does not automatically guarantee idempotency when the client retries after a timeout.
- It does not automatically detect if currency/scale has changed.
- It does not automatically enforce business constraints across accounts.

For monetary operations, you need transactions/conditional updates/ledgers, CAS, and idempotency tailored to the model. Do not use subdoc counters as a default substitute for payment logic.

## 10. Atomicity of `mutateIn`

A single mutation request can contain multiple specs on the **same document**:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.replace("profile.city", "Ha Noi"),
        MutateInSpec.upsert(
            "preferences.notifications", false),
        MutateInSpec.increment("stats.views", 1)
    )
);
```

When the request succeeds, the specs are applied as one atomic mutation at the document level. If one spec fails, you should not assume other specs in the same request were committed individually.

This differs from **three independent `mutateIn` requests**: between separate requests, another writer may modify the document, one request may succeed while a later one fails, and the application must design its own retry/rollback logic.

### 10.1. Limits of a Single Request

The Sub-document API has limits on the number of specs/paths and request size depending on server/SDK version. Do not arbitrarily pack hundreds of edits into one `mutateIn` expecting the SDK to split them while preserving atomicity. Check the official limits for your Couchbase version and design batches/transactions if exceeded.

### 10.2. Atomicity Does Not Automatically Span Two Keys

Suppose you need to update:

- `user::42`: increment view count.
- `userStats::42`: update aggregate statistics.

Two mutations on two different keys **do not become atomic simply because they are in the same Java method**. If you need consistency guarantees or compensation across multiple documents, evaluate Couchbase transactions or an eventual consistency/idempotency and reconciliation model as required.

## 11. CAS: Conditional Updates When Logic Depends on a Read Value

CAS (Compare-And-Swap) is mutation version metadata managed by Couchbase. When a client reads a document, it receives the CAS; when writing with that CAS condition, the server only accepts the write if the document has not been modified by another mutation.

With subdoc, you can perform a partial read with CAS and then a conditional mutation:

```java
import java.util.List;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.MutateInOptions;

LookupInResult current = users.lookupIn(
    "user::42",
    List.of(LookupInSpec.get("profile.city"))
);

String city = current.contentAs(0, String.class);
long expectedCas = current.cas();

if ("Da Nang".equals(city)) {
    users.mutateIn(
        "user::42",
        List.of(
            MutateInSpec.replace(
                "profile.city", "Ha Noi")
        ),
        MutateInOptions.mutateInOptions()
            .cas(expectedCas)
    );
}
```

If another writer modified the document after `lookupIn`, the CAS mutation will be rejected. When handling a conflict:

1. Re-read the new value and CAS.
2. Re-evaluate the business condition.
3. Retry with bounded attempts and backoff if appropriate.
4. Return a conflict if the user needs to decide, avoiding blind overwrites.

**CAS is not `schema_version`**: schema version is a business field that may live in the body; CAS is changed by the server on every mutation and protects concurrency.

### 11.1. Why Can `@Version` on a Spring Data Entity Matter?

When a repository uses `@Version` and optimistic locking, an older entity holds the CAS/version it read earlier. A subdoc mutation via the SDK changes the document's CAS. The next `save` on that stale entity **can encounter a conflict** — that is a concurrency-protection signal, not a conversion bug.

Conversely, if a repository writes the full body **without proper CAS/optimistic locking checks**, it can overwrite recent subdoc changes even when the code only tried to update an unrelated property. In a system mixing repositories and SDK sub-document calls, you must establish a unified CAS/version strategy.

## 12. TTL/Expiry: Not Losing Document Lifecycle

TTL is document metadata. Some mutations or APIs support expiry/preserve-expiry options; default behavior and exact options must be verified against your SDK/server version.

If the requirement is "change the display name without altering when the session expires," explicitly specify the expiry-preservation policy when supported by the API:

```java
import com.couchbase.client.java.kv.MutateInOptions;

users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.replace(
            "profile.display_name", "Lan Nguyen")
    ),
    MutateInOptions.mutateInOptions()
        .preserveExpiry(true)
);
```

When the API/version supports `preserveExpiry(true)`, this option expresses the intent not to reset an existing expiry. However, you must **verify it in an integration test**: do not assume every mutation type or version shares the exact same default TTL behavior.

Another case: an access event might **extend an active session**. In that case, the expiry policy may intentionally change, but with a clear business reason and explicit tests. Using subdoc instead of full-document does not automatically determine sliding-expiration policy.

### 12.1. Durability

A KV mutation can support durability options suited to your requirements; higher durability typically adds latency. Distinguish between:

- **Atomicity within one document:** specs inside the same `mutateIn` are applied together.
- **Durability:** the level of guarantee that the mutation has been persisted/replicated per policy.
- **SQL++ query consistency:** when GSI sees the mutation.

These three concepts do not substitute for one another. An atomic mutation can still fail to appear immediately in a SQL++ query using a low scan consistency level.

## 13. Spring Data Path vs. Raw SDK Path: A Critical Boundary

A Spring Data entity might be declared as:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class UserDocument {
    @Id
    private String id;

    @Field("profile")
    private Profile profile;

    @Field("stats")
    private UserStats stats;

    @Version
    private Long version;

    // Constructors and accessors are defined in the application.
}
```

In a repository, `@Id`, `@Field`, `@Version` metadata and custom converters are applied along the Spring Data mapping pipeline.

In SDK subdoc:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.replace(
            "profile.display_name", "Lan Nguyen")
    )
);
```

The SDK takes **document key + JSON path + JSON value**, not a `UserDocument` entity. It does not automatically run setters, Java Bean Validation, entity callbacks, auditing listeners, or Spring Data converters like `SkuCode → String`.

### 13.1. If a Field Has `@Field` Different from the Java Name

Suppose `Profile` has:

```java
@Field("display_name")
private String displayName;
```

The SDK path must use `profile.display_name`. If code refactors the annotation to `@Field("name")` while the SDK still modifies `profile.display_name`, the application may end up with two fields or "code-valid but schema-wrong" updates. Every field-mapping change should go through contract tests covering SDK subdoc and SQL++.

### 13.2. If a Field Has a Custom Converter

Suppose `Money` is written as `{"amountMinor":1999,"currency":"USD"}` via mapping. If SDK subdoc updates `order.total`, it must send **JSON in the exact expected format**:

```json
{
  "amountMinor": 1999,
  "currency": "USD"
}
```

The SDK does not automatically invoke Spring Data's `CouchbaseCustomConversions` to produce the right JSON. If a new custom converter changes the format to a string while the SDK still sends an object, the same collection will end up with mixed schemas. Share a single mapper/contract, or prefer the repository path when updates require complex domain logic.

### 13.3. Auditing, Callbacks, and Validation

If repository `save` triggers callbacks or auditing such as `modifiedAt`, a direct SDK `mutateIn` **does not automatically apply those Spring Data rules**. When auditing is needed:

- Add the timestamp update path inside the **same** mutation if the contract allows.
- Or call a unified service that validates and records events.
- For complex constraints, use the entity aggregate and a purpose-built persistence adapter.

Do not look only at whether the JSON value updated properly while overlooking auditing, authorization, and business invariants.

## 14. Sub-document vs. SQL++ UPDATE

Both the Sub-document API and SQL++ can update part of a document, but their mechanisms differ.

### 14.1. KV Sub-document: When the Document Key Is Known

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.upsert("profile.city", "Ha Noi")
    )
);
```

Usually appropriate when:

- The key `user::42` is already known.
- Only a few paths in that document are needed.
- Low KV latency is desired and no query across multiple documents is needed.
- You want to atomically update multiple paths on **one** document.

### 14.2. SQL++ UPDATE: When a Predicate Over a Set of Documents Is Needed

```sql
UPDATE `shop`.`app`.`users` AS u
SET u.profile.city = "Ha Noi"
WHERE META(u).id = "user::42"
RETURNING META(u).id AS userId, u.profile.city;
```

SQL++ is appropriate when you need to identify documents via a predicate/query or operate conditionally across many records. However, it uses the Query service, with its own execution plans, indexes, and semantics. When the key is already known, KV sub-document is usually the more natural path for simple updates.

**Do not equate** SQL++ UPDATE with a multi-document transaction. A single statement can affect multiple documents, yet ensuring multi-document invariants still requires evaluating transactions and consistency requirements for the business domain. Likewise, a SQL++ query immediately after a KV mutation may not yet see the update in GSI due to scan consistency.

### 14.3. Combining Repository, Subdoc, and SQL++

| Need | Starting Choice |
| --- | --- |
| Read/modify full aggregate, complex validation | Repository or `CouchbaseTemplate` and entity mapper |
| Read a few fields by document key | `lookupIn` |
| Modify a few fields by document key | `mutateIn` |
| Atomically increment a simple counter in one document | Subdoc increment or appropriate counter API |
| Find/modify documents by condition without knowing keys | SQL++ SELECT/UPDATE |
| Modify multiple documents under a strong invariant | Transactions / appropriate consistency design |
| Data requiring complex converter processing | Domain mapper/repository or schema-consistent dedicated adapter |

## 15. LookupIn and MutateIn Have Their Own Limits and Errors

Common error categories:

| Category | Example | How to Handle |
| --- | --- | --- |
| Document key does not exist | `user::404` | Distinguish not found from missing path; return domain 404 if appropriate. |
| Path does not exist | `profile.phone` not yet written | Use `exists`, `upsert`, or a compatible reader per contract. |
| Path already exists | `insert("profile.city", ...)` when city already exists | Use `replace` when updating a field, `upsert` if both create and update are allowed. |
| Wrong parent type | `profile` is a string while modifying `profile.city` | Audit schema; do not overwrite existing data just to force an object. |
| Wrong array type | `tags` is an object while calling `arrayAppend` | Validate/migrate, return a clear error. |
| Wrong counter type | `stats.views` is a string | Do not guess-convert when historical data has the wrong format. |
| Array index shifted | Another writer inserted/deleted elements | Use CAS or model keyed documents for independent items. |
| CAS mismatch | Document modified by another writer | Re-read, re-evaluate business rules, bounded retry. |
| Timeout/network | Unknown whether mutation was applied | Check state/idempotency before retrying side effects. |
| Unauthorized | Role lacks KV permission on the collection | Check RBAC; do not retry indefinitely. |
| Too many specs | Exceeds SDK/server limits | Split workflow without violating atomicity requirements. |
| Unsupported JSON value | Arbitrary Java object | Normalize to a JSON-compatible value with a verified serializer/mapper. |

Do not catch every exception and blindly call `upsert` to "fix the error." That can hide schema drift, bypass validation, or produce invalid data.

### 15.1. Distinguishing `insert`, `replace`, and `upsert`

- **insert**: requires the field not to exist yet. Suitable for initial creation when you want to detect duplicate writes.
- **replace**: requires the field to already exist. Suitable for updating a required field when you want to fail if the schema differs from expectations.
- **upsert**: more flexible, but can also mask a field that is unexpectedly missing.

Choose the spec based on the **data contract**, not just whichever method throws the fewest exceptions.

## 16. Enforcing Business Invariants Before Editing a Field

Even a small Sub-document mutation can break domain logic. Example order document:

```json
{
  "status": "SHIPPED",
  "amount_minor": 1999,
  "currency": "USD",
  "lines": [
    { "sku": "BOOK-01", "qty": 1 }
  ]
}
```

If the SDK allows changing `amount_minor` to `1` without updating lines, the total no longer matches. If `status` is changed from `SHIPPED` back to `CREATED` without a state machine, the business workflow is broken.

There are three approaches:

1. **KV subdoc with validation logic and CAS:** read the necessary fields via `lookupIn`; validate in the service; write with CAS; re-evaluate on conflict.
2. **Repository with full aggregate:** fetch the entity, invoke domain methods, save with optimistic locking.
3. **Transaction/ledger/event:** when invariants span multiple documents or external operations.

Subdoc is suitable when few fields are involved and logic can be clearly enforced; do not use it to bypass domain rules simply because the payload is small.

## 17. A Controlled Sub-document Service Pattern

You can build a dedicated persistence adapter for updating the display name. The Java pseudocode below illustrates the sequence without full dependency injection or retry logic:

```java
import java.util.List;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.MutateInOptions;

public final class UserProfilePatchStore {
    private final Collection users;

    public UserProfilePatchStore(Collection users) {
        this.users = users;
    }

    public void changeNameIfCurrent(
            String id, String expectedName, String newName) {

        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }

        LookupInResult before = users.lookupIn(
            id,
            List.of(LookupInSpec.get("profile.display_name"))
        );
        String actual = before.contentAs(0, String.class);

        if (!expectedName.equals(actual)) {
            throw new IllegalStateException("Name changed");
        }

        users.mutateIn(
            id,
            List.of(MutateInSpec.replace(
                "profile.display_name", newName)),
            MutateInOptions.mutateInOptions()
                .cas(before.cas())
                .preserveExpiry(true)
        );
    }
}
```

This method demonstrates:

- Validating the value before writing.
- Reading only the needed field.
- Using CAS from `lookupIn`.
- Modifying only the allowed path.
- Preserving expiry as intended when supported.

In a real application, map CAS conflicts to clear domain errors/responses, enforce authorization, decide retry policy, audit changes, and test against your SDK version. If a transaction involves multiple business actions, this pattern alone is not enough.

## 18. Reactive Sub-document Operations

When an application uses WebFlux/reactive repositories, the Couchbase Java SDK also provides reactive APIs for KV/subdoc. The goal remains avoiding loading the full body when only a few paths are needed.

Example using the reactive SDK API (assuming `users` is an initialized `Collection`):

```java
import java.util.List;
import reactor.core.publisher.Mono;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;

Mono<LookupInResult> resultMono =
    users.reactive().lookupIn(
        "user::42",
        List.of(
            LookupInSpec.get("profile.display_name")
        )
    );

Mono<String> nameMono = resultMono.map(
    result -> result.contentAs(0, String.class)
);
```

A publisher typically executes only when subscribed. In tests, use `StepVerifier` or an equivalent test mechanism to verify values and completion/error signals; do not treat constructing a `Mono` as a completed KV read.

### 18.1. Avoid Blocking Inside Reactive Pipelines

Do not call blocking `users.lookupIn(...)` directly on an event-loop thread just to fetch one field. When an appropriate reactive API is available, use it and preserve the reactive flow. Mixing blocking and non-blocking calls in the wrong place can degrade throughput even if the subdocument payload is small.

### 18.2. Even When Reactive, Conversions Still Do Not Run Automatically

`users.reactive().mutateIn(...)` uses raw SDK JSON paths, not the Spring Data reactive repository entity pipeline. To update a domain value object, convert the value to compatible JSON and ensure the field path is correct. Changing the publisher type alone does not bring `@Field`, `@TypeAlias`, or validation into an SDK call.

## 19. GSI, SQL++ Queries, and Post-Mutation Observability

Subdoc `mutateIn` modifies the KV document. SQL++ indexes covering modified fields are maintained by Couchbase's indexing mechanism, but whether a `SELECT` immediately after a mutation sees the update depends on query consistency.

For example:

```sql
SELECT META(u).id AS userId,
       u.profile.city
FROM `shop`.`app`.`users` AS u
WHERE u.profile.city = "Ha Noi";
```

If you just changed `city` via KV, a query using a secondary index may not see the mutation immediately under some consistency levels. To verify correctness, compare:

1. Direct `lookupIn` by key `user::42`.
2. `SELECT` with appropriate query consistency when read-after-write is required.
3. `EXPLAIN` for the query to see which index serves the predicate.

### 19.1. Subdoc Does Not Reduce Index Maintenance Cost to Zero

If you update `profile.city` and GSI has an index on `profile.city`, the server still must update the affected index entries. The benefit of a smaller payload **does not eliminate index maintenance cost**.

An example index:

```sql
CREATE INDEX ix_users_city
ON `shop`.`app`.`users`(profile.city);
```

If the mapping renames the path to `profile.city_name`, then `mutateIn`, `SELECT`, and the index expression must all be updated together. Do not use Java property names in place of JSON paths.

### 19.2. Do Not Benchmark from a Single Request

When benchmarking subdoc vs. full document:

- Compare documents of equivalent size, covering both small and large payloads.
- Measure p50/p95/p99 latency, not only averages.
- Check CAS conflict rates, retries, and request/response sizes.
- Measure the impact of GSI, durability, and expiry policies.
- Count round trips: one `lookupIn` + one `mutateIn` can cost more than one `replace` in certain workloads.
- Evaluate CPU/GC from entity materialization, serialization, and request concurrency.
- Check document size limits and hot-key contention.

Choose the API based on **access patterns and invariants**, without assuming subdoc is always the absolute optimum.

## 20. Schema Evolution and Working with Historical Paths

Suppose V1 stored:

```json
{
  "profile": {
    "displayName": "Lan"
  }
}
```

V2 stores:

```json
{
  "profile": {
    "display_name": "Lan"
  },
  "schema_version": 2
}
```

If SDK subdoc only uses `profile.display_name`, V1 documents may not contain that path. An `upsert` will create the new field while leaving the old `profile.displayName` intact unless a migration step removes it, causing both values to coexist and different readers to observe different results.

Strategy:

1. Inventory V1/V2 JSON via SQL++ or raw KV sampling.
2. Standardize the target field names and version.
3. Deploy a compatible reader/adapter supporting both old and new paths during the transition window.
4. When migrating, move the old path to the new one using CAS and update `schema_version` in the same mutation if appropriate.
5. Verify both paths after migration; do not keep conflicting data.
6. Update Spring Data `@Field`, repository queries, SQL++ indexes, and SDK code together per the rollout plan.
7. Remove V1 support only after all producers/consumers have transitioned.

`createPath()` does not replace migration: it creates missing structure, but it does not know which old field must be moved or deleted, convert enums, or enforce domain validation.

### 20.1. Null, MISSING, and JSON Types

`{"profile":{"city":null}}` differs from `{"profile":{}}`. When querying:

```sql
SELECT META(u).id AS userId,
       u.profile.city
FROM `shop`.`app`.`users` AS u
WHERE u.profile.city IS NULL
   OR u.profile.city IS MISSING;
```

Use `lookupIn` to distinguish path existence from a null value according to SDK/operation semantics; test especially around required fields. If the parent `profile` does not exist or is currently a scalar, nested path reads/writes must follow an explicit error/migration policy rather than forcing it into a JSON object.

## 21. Sub-document and XATTR: An Advanced Capability

Couchbase also supports Sub-document operations on **extended attributes (XATTRs)** with the appropriate options/flags. XATTRs have their own purpose and constraints; not every path in the JSON body is equivalent to server metadata or an XATTR.

For this lesson, examples focus on the **JSON body**. When working with XATTRs, use the proper API, permissions, and system policies; do not assume a body spec like `upsert("meta.key", ...)` writes into XATTRs. CAS, expiry, ID, and Spring Data's type mapper do not automatically become body fields through subdoc.

## 22. Security: Never Accept Arbitrary JSON Paths from Clients

An endpoint like `PATCH /users/{id}` can easily be written carelessly as:

```java
// Unsafe if the path is taken directly from arbitrary client input:
users.mutateIn(
    id,
    List.of(MutateInSpec.upsert(
        userSuppliedPath, userSuppliedValue))
);
```

If clients can choose unrestricted paths, they can modify `_class`, `schema_version`, `roles`, `balance_minor`, or other sensitive fields. Even if Couchbase RBAC grants access only to the collection, **business-layer authorization must still govern which fields a user may modify**.

A safer strategy:

- Expose typed APIs such as `changeDisplayName(id,newName)` instead of accepting free-form paths.
- Whitelist editable paths.
- Validate value, length, JSON type, and cross-field relationships.
- Verify the caller is authorized for that document key and business entity.
- Do not accept arbitrary Java class/type hints from input.
- Audit who modified which field, while avoiding logging secrets/PII in plaintext.
- Reject operations that violate domain model invariants.

Security and validation do not come for free just because the Sub-document API operates on a single path.

## 23. Thorough Testing: From Paths to Persistence Contracts

### 23.1. Unit Tests for the Adapter

You can test spec/path construction and validation with a mock/fake adapter, though unit tests do not prove the SDK/server accepts the path. Verify:

- Paths use exact JSON names, not Java names.
- Unwhitelisted input paths are rejected.
- Sent values are supported JSON types.
- `insert`/`replace`/`upsert` selection matches the contract.
- CAS mismatch and path errors map to meaningful business errors.
- No unbounded retries on timeout or conflict.

### 23.2. Integration Tests on an Isolated Collection

Create test data via the SDK with dedicated keys:

```java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.json.JsonArray;

JsonObject initial = JsonObject.create()
    .put("profile", JsonObject.create()
        .put("display_name", "Lan")
        .put("city", "Da Nang"))
    .put("stats", JsonObject.create()
        .put("views", 17))
    .put("tags", JsonArray.from("new", "member"));

users.insert("user::subdoc::test-1", initial);
```

Verify reads and writes:

```java
String testId = "user::subdoc::test-1";

LookupInResult read = users.lookupIn(
    testId,
    List.of(
        LookupInSpec.get("profile.display_name"),
        LookupInSpec.get("stats.views")
    )
);

assert "Lan".equals(read.contentAs(0, String.class));

users.mutateIn(
    testId,
    List.of(
        MutateInSpec.replace(
            "profile.display_name", "Lan Nguyen"),
        MutateInSpec.increment("stats.views", 1),
        MutateInSpec.arrayAppend("tags", "vip")
    )
);

LookupInResult after = users.lookupIn(
    testId,
    List.of(
        LookupInSpec.get("profile.display_name"),
        LookupInSpec.get("stats.views"),
        LookupInSpec.count("tags")
    )
);

assert "Lan Nguyen".equals(
    after.contentAs(0, String.class));
assert after.contentAs(1, Long.class) == 18L;
assert after.contentAs(2, Integer.class) == 3;
```

The snippets above assume all classes from earlier sections are imported, the test collection already exists, and the key does not exist before `insert`. Clean up test documents afterward using your application's test lifecycle; do not run experiments on production documents. Also check the raw body before/after to confirm **out-of-scope fields remain intact**.

### 23.3. Key Testing Matrix

| Group | Scenario | Expected Outcome |
| --- | --- | --- |
| Lookup | Read an existing path | Correct value and JSON type. |
| Lookup | Read multiple paths | Result indexes match spec order. |
| Lookup | Optional path does not exist | Clear exists/error policy. |
| Mutation | `replace` existing field | Only that path changes; other fields stay intact. |
| Mutation | `insert` duplicate field | Fails with error; does not silently overwrite. |
| Mutation | `upsert` new field | Creates the field per contract. |
| Parent path | Missing parent or scalar parent | Verifies `createPath` and mismatch errors. |
| Array | Append/prepend/insert | Correct order/elements; duplicate policy verified. |
| Counter | Concurrent increments | Accurate value; no lost updates. |
| CAS | Another writer modifies between read and mutate | Conflict is detected. |
| Atomicity | One spec in a multi-spec mutation fails | No partial-update state violating the contract. |
| TTL | Mutation preserves/changes expiry | Matches policy and does not lose session expiry. |
| Schema V1/V2 | `displayName` vs `display_name` | Reader/migration does not create two sources of truth. |
| Mapping | SDK mutateIn then repository read | Entity loads cleanly with accurate fields/`@Version`. |
| Query | SQL++ right after KV mutation | Appropriate consistency; distinguishes index lag. |
| Reactive | Publisher completes or errors | Subscribed in test and signals verified. |
| Authorization | Client tries to modify `roles`/`balance_minor` | Blocked before SDK mutation. |

### 23.4. Testing Concurrency with Two Clients

Simulate:

1. Client A calls `lookupIn` and receives CAS `A`.
2. Client B calls `mutateIn` to update a path; the document CAS changes.
3. Client A calls `mutateIn` with CAS `A`.
4. Confirm Client A hits a conflict and does not overwrite Client B's data.
5. Client A re-reads, re-evaluates business logic, and decides to retry or return an error.

This test is especially important when repository `save` and SDK `mutateIn` both modify the same document. If A's logic only increments an independent counter without depending on previously read state, a server-side increment may be more suitable than read-with-CAS-then-write.

## 24. Checklist for Choosing the Sub-document API in Production Systems

Before using `lookupIn` or `mutateIn`, answer:

1. Are the exact **document key and collection** known?
2. Do you only need to read/write a few JSON paths rather than the entire aggregate?
3. Will any validators, domain methods, or audit callbacks be bypassed?
4. Is the JSON path aligned with `@Field` and the current schema version?
5. Could you encounter V1 documents, MISSING paths, NULL values, or wrong types?
6. Does the mutation need to be **conditional on a previously read value** using CAS?
7. Do multiple specs need atomicity on **one** document or across multiple documents?
8. Is the TTL goal to preserve, extend, or change expiry?
9. Are special durability guarantees or query read-after-write consistency required?
10. Are any modified fields indexed by GSI and in need of `EXPLAIN`/benchmarking?
11. Is a reactive pipeline accidentally making blocking calls on an event-loop thread?
12. If a request times out, is the operation idempotent or backed by reconciliation?
13. Does an API boundary whitelist allowed paths and enforce authorization?
14. Do tests verify the raw body, repository readback, and unchanged fields?

If several answers require understanding the entire aggregate or spanning multiple documents, consider repository/template + CAS or transactions/domain design rather than forcing everything into subdoc path operations.

## 25. Hands-on Exercises

### Exercise 1 — Reducing Data Read Over the Network

Create a document containing `profile`, `stats`, `preferences`, and a long array. Compare `collection.get(id)` with `lookupIn` fetching only `profile.display_name`. Measure response size, p50/p95 latency, CPU, and KV call count; explain when subdoc provides a clear benefit.

### Exercise 2 — Atomic Multi-Spec Mutation

Use a single `mutateIn` to change the display name, increment views, and append a tag. Intentionally add a `replace` spec on a non-existent path. Observe the error and verify the document does not end up half-updated. Repeat by splitting into separate mutate-in requests and explain the difference in atomicity.

### Exercise 3 — CAS and Stale Spring Data Entities

Read a `UserDocument` entity via a repository with `@Version`. Update `profile.city` using SDK subdoc. Attempt to `save` the stale entity. Observe optimistic locking, then implement a refresh/retry policy. Explain the risk of lost updates if CAS is omitted.

### Exercise 4 — TTL and Query Consistency

Create a document with a short expiry in a test collection. Call `mutateIn` with and without the preserve-expiry option for your SDK version, and check the actual TTL. Then query by `profile.city` immediately after the mutation, comparing KV get and SQL++ across different scan consistency levels.

### Exercise 5 — Schema Migration and Custom Conversion

V1 stores `profile.displayName`; V2 stores `profile.display_name`. Use `lookupIn` to detect which path exists, write a CAS-guarded migration removing the old path and setting `schema_version` in an appropriate mutation. Afterward, read the document through the Spring Data repository to verify `@Field` matches the new name.

### Exercise 6 — Security and Reactive

Design an endpoint that only permits editing `profile.display_name` and `preferences.locale`, rejecting changes to `roles` or `_class`. Test whitelisting and validation, then write a reactive version using the reactive SDK API and verify the publisher emits the expected results/errors.

### Self-Check Questions

1. Why does `lookupIn` typically transfer less data than a full-document `get`?
2. How does `mutateIn` differ from a full-body `replace`?
3. Does `upsert` on a path automatically create a document key that does not exist yet?
4. What does `createPath()` solve, and what does it not solve?
5. Why does `contentAs(index, type)` depend on spec order?
6. When should you use `exists` instead of `get` for an optional field?
7. How do `insert`, `replace`, and `upsert` differ regarding path existence?
8. Why does `arrayAppend` not guarantee a duplicate-free list?
9. Why can updating `items[0]` fail logically when multiple writers modify the array?
10. Is a multi-spec `mutateIn` atomic across multiple document keys?
11. How does CAS help when update logic depends on a previously read value?
12. Why can `@Version` on an entity conflict after an SDK subdoc mutation?
13. Does subdoc automatically apply `@Field` and `CouchbaseCustomConversions`?
14. Why should you verify expiry after a `mutateIn` operation?
15. How do TTL, durability, and SQL++ query consistency differ?
16. How does a SQL++ `UPDATE` differ from KV `mutateIn` in access pattern?
17. Why might a GSI query fail to see a KV mutation that just succeeded?
18. Why should counter increments not be used carelessly for monetary balances?
19. When is one request with multiple specs better than multiple independent requests?
20. Why must clients be prevented from choosing arbitrary JSON paths?
21. When refactoring `@Field`, which access paths need to be checked?
22. When should you use a repository/template instead of sub-document operations?

## References

- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `lookupIn`, `mutateIn`, path specs, and options.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): get/insert/upsert/replace/remove and CAS.
- [Couchbase Java SDK — Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html): concurrency and CAS in KV.
- [Couchbase Java SDK — Durability](https://docs.couchbase.com/java-sdk/current/howtos/durability.html): mutation durability levels.
- [Couchbase Java SDK — Reactive API](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-async-apis.html): asynchronous/reactive APIs and request lifecycle.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Field`, `@Version`, and mapping rules.
- [Spring Data Couchbase — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html): the boundary between mapped values and raw SDK access.
- [Couchbase Server — SQL++ UPDATE](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/update.html): modifying documents via query.
- [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): GSI and expression indexes.

> **Conclusion:** Sub-document is a KV tool for **reading or modifying specific JSON paths** without resending the entire body. `lookupIn` and `mutateIn` are especially useful when the document key is known and changes are small, yet you must still manage **schema, CAS, TTL, atomicity, validation, query consistency, and the Spring Data mapping boundary**. Choose your approach based on business invariants and real data, not merely on smaller payloads.
