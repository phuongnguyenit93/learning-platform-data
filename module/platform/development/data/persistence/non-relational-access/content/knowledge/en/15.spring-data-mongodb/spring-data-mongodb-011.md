# Distinguishing save, insert, and Partial Updates to Prevent Unintended Overwrites

## 1. The Problem: Saving a Record Can Erase Someone Else's Changes

Spring Data MongoDB offers `MongoRepository`, `MongoTemplate`, and several convenient write methods. Names such as `save`, `insert`, `updateFirst`, and `upsert` look similar at a glance, yet their **write semantics, existence conditions, and concurrent-data protection differ vastly**.

Suppose MongoDB stores a product document:

```javascript
{
  _id: "P-101",
  name: "Áo xanh",
  priceVnd: NumberLong("100000"),
  stock: 12,
  description: "Cotton",
  version: NumberLong("7")
}
```

Two requests read version 7 concurrently:

```text
T0  A reads entire product: name="Áo xanh", stock=12
T1  B reads entire product: name="Áo xanh", stock=12
T2  A changes name="Áo navy", saves loaded entity
T3  B changes stock=11, saves loaded entity with name="Áo xanh"
T4  Without version control: name can revert to "Áo xanh"
```

Request B only intended to decrement stock, yet re-saving the full stale state accidentally **overwrote the name** A had just changed. In practice, missing fields in DTOs or confusion between `null` and missing fields can also delete or alter unrelated fields unexpectedly.

This lesson belongs to the **Spring Data MongoDB** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module explores Java access to MongoDB, Redis, Cassandra, and Neo4j alongside querying, indexing, consistency, transactions, scaling, and error handling. Here we focus on **choosing the MongoDB write operation matching your exact intent** before synchronizing changes out to other stores.

After this lesson, you will be able to:

1. Distinguish `save`, `insert`, `updateFirst`, `findAndModify`, `upsert`, and full-document replacement.
2. Recognize when re-saving an entity modifies fields the request **never meant to touch**.
3. Use `Update.set`, `unset`, `inc`, and conditional queries to modify only target fields.
4. Apply `@Version` and compare-and-set to prevent lost updates.
5. Design PATCH APIs handling three states: **field omitted / explicit null / value provided**.
6. Handle duplicates, zero matches, conflicts, unknown-commit timeouts, and integration tests.

## 2. Choose Operations by Intent, Not Familiar Names

| Business Intent | Usually Appropriate Choice | What to Avoid |
| --- | --- | --- |
| Create new object; ID must not exist yet | `insert` | `save` may update/replace an existing object with that ID |
| Persist a complete entity under replacement contract | `save` or controlled replace | Thinking it acts as a PATCH updating only changed fields |
| Change only the product name | `updateFirst` with `$set` on that field | Reading the entire document and calling `save` on a stale object |
| Remove a field's value while keeping the document | `Update.unset` | Calling `save` with a DTO having null fields and unclear mapping policy |
| Atomically increment a quantity/counter on one document | `Update.inc` | Reading number → adding in Java → unconditional `save` |
| Version-conditioned edit | Filter `_id + version` and atomic update | Checking version in Java then issuing an unguarded write |
| Update and return the post-update document | `findAndModify` + `returnNew(true)` | Re-reading via a separate query assuming the same snapshot |
| Update if present, create if absent | `upsert` | Using when required fields are missing or unique index is absent |
| All-or-nothing across multiple documents | Configured MongoDB transaction | Believing `saveAll` or bulk ops create transactions automatically |

**Principle:** the chosen method must reflect **whether you intend to create, replace, or patch a subset of attributes**. Never pick `save` just because it takes fewer lines of code.

### 2.1. Is the Atomicity Boundary One Document or Many?

MongoDB provides atomic semantics for a single write operation on **one document**. Therefore, `updateFirst` combining filters and update operators in one command protects invariants within that document.

If business rules require modifying **two separate documents** or writing an outbox record atomically alongside the source, use a properly configured MongoDB transaction. Calling `save` twice inside an ordinary Java method does not automatically create a transaction.

## 3. Illustrative Entity Model for This Lesson

Use a dedicated persistence class to illustrate how Spring Data maps documents:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import org.springframework.data.mongodb.core.mapping.FieldType;
import org.springframework.data.mongodb.core.mapping.MongoId;

@Document("products")
public class ProductDocument {

    @MongoId(FieldType.STRING)
    private String id;

    private String name;

    @Field("price_vnd")
    private Long priceVnd;

    private Integer stock;

    private String description;

    @Version
    private Long version;

    // Constructors, getters, and setters per project convention.
}
```

Key decisions:

- `@Document("products")` identifies the collection.
- `@MongoId(FieldType.STRING)` illustrates preserving `_id` as **BSON String** for product codes like `P-101`. If the schema uses ObjectId, design conversions accordingly.
- `@Field("price_vnd")` maps Java property `priceVnd` to BSON field `price_vnd`.
- `@Version` marks the field used for **optimistic locking** in supported Spring Data operations.
- Using `Long` for version distinguishes new entities lacking a version in Java. Initial version values and entity-newness detection depend on Spring Data's is-new mechanism and property type; never let controllers set arbitrary versions.

Examples assume a Spring Data MongoDB setup compatible with the annotations and APIs shown. Imports for `MongoTemplate`, `Query`, `Criteria`, and `Update` appear as needed per snippet.

### 3.1. Entities Differ from API DTOs

Never accept a raw `ProductDocument` directly from every POST/PATCH and save it straight away. Client DTOs often omit database fields, lack versions, or include attributes customers are forbidden to alter.

A cleaner flow:

```text
HTTP DTO
   -> validation + authorization
Application command
   -> repository port / operation intent
Spring Data MongoDB adapter
   -> MongoTemplate / MongoRepository
MongoDB collection
```

The adapter decides **which fields are written**, rather than relying on blindly copying DTO fields onto an entity.

## 4. `insert`: Create New Without Silently Overwriting Existing Documents

Spring Data MongoDB provides:

```java
public interface ProductRepository
        extends MongoRepository<ProductDocument, String> {
}
```

Creating a new product:

```java
ProductDocument product = new ProductDocument();
product.setId("P-101");
product.setName("Áo xanh");
product.setPriceVnd(100_000L);
product.setStock(12);

ProductDocument created = productRepository.insert(product);
```

`insert` expresses **insert-only creation**. If `_id = "P-101"` already exists under the unique index protecting identity, insertion is not turned into an update. MongoDB raises a duplicate key error, typically translated by Spring Data into `DuplicateKeyException` or a matching exception.

### 4.1. When Is an ID Generated?

If an entity lacks `id`, depending on ID type and mapping, Spring Data/driver may generate an ID on insert. Never assume an entity with `String id = null` will auto-generate **a business code like `P-101`**. If the application requires rule-based business IDs, generate them at the proper boundary and enforce uniqueness in the database.

For collections using ObjectId `_id`, define a clear ID policy. Automatic conversion of 24-hex Strings to ObjectId in other mappings can cause type mismatches; `@MongoId(FieldType.STRING)` here avoids **ambiguity** for this collection.

### 4.2. Checking Existence Before Insert Does Not Prevent Races

Unsafe:

```java
if (!productRepository.existsById(id)) {
    productRepository.insert(newProduct);
}
```

Two requests can concurrently see "not found" and both call insert. A **unique index** remains the final line of defense. Handle duplicates in adapters/services as concurrency or duplicate-intent cases instead of relying on pre-checks.

### 4.3. Duplicate Key Does Not Automatically Mean Successful Retry

If a client times out after insert while the server committed, retrying with the same ID triggers a duplicate key error. However, a duplicate key can also mean **someone else** created a document with that ID.

To prove identical intent, track `operationId`, payload hashes, or operation records with an atomic mechanism. Never map every duplicate key to "previously succeeded" without proof.

## 5. `save`: Creates When Considered New, Persists Entity State When ID Exists

`MongoRepository.save(entity)` and `MongoTemplate.save(entity)` are convenient for saving an object. However, `save` **is not a surgical patch of only the fields you just mutated**.

Guided by Spring Data's metadata and is-new policy, new entities take an insert path, while existing entities persist their mapped entity state. For entities **without a version** or certain mappings, `save` can behave as upsert/replace for existing IDs; with **`@Version`**, Spring Data applies optimistic locking and rejects saves if the version mismatches or the target disappeared.

Therefore, there is no blanket rule like "`save` always INSERTS when ID is missing" or "`save` always UPDATES one field". Always verify **entity newness, mapping, version, and exact API behavior**.

### 5.1. Saving Back a Previously Loaded Entity

```java
ProductDocument product = productRepository.findById("P-101")
    .orElseThrow(ProductNotFoundException::new);

product.setName("Áo navy");
productRepository.save(product);
```

This persists **entity state**. If the entity was loaded earlier and `description`, `stock`, or other fields changed since, saving the full state can overwrite fresher values unless versioning catches the conflict.

When only renaming, `Update.set("name", ...)` with an appropriate filter avoids dragging unrelated fields into the write.

### 5.2. `save` on POJOs Has No JPA-Style Dirty Tracking by Default

Do not assume that because you only called `setName()`, Spring Data MongoDB automatically diffs "only name is dirty" and emits `$set` for that field alone like a JPA persistence context.

Spring Data MongoDB persistence relies on the **mapped entity state** and `save` execution path, not a universal dirty-checking/field-level patch guarantee. Even when `@Version` alters the underlying update command details compared to unversioned saves, **its purpose remains saving mapped entity state**, not surgical PATCH semantics.

### 5.3. Documents Containing Unmapped Fields

Suppose BSON holds:

```javascript
{
  _id: "P-101",
  name: "Áo xanh",
  stock: 12,
  extraMetadata: { source: "legacy" }
}
```

If the Spring Data entity lacks `extraMetadata`, a **document replacement** save path can drop that field. With versioned writes and custom mappings, handling of unmapped/null fields depends on how the update document is built.

**Never assume "unmapped fields definitely survive" or "definitely vanish" across all versions/configs.** To preserve unmapped fields, use targeted updates and integration tests inspecting raw BSON after writes.

## 6. Lost-Update Experiment with Two Entity Copies

Temporarily assume an entity **without `@Version`**, or a writer bypassing optimistic locking:

```java
ProductDocument a = productRepository.findById("P-101")
    .orElseThrow();

ProductDocument b = productRepository.findById("P-101")
    .orElseThrow();

a.setName("Áo navy");
productRepository.save(a);

b.setStock(11);
productRepository.save(b);
```

This illustrates the classic overwrite hazard: `b` still holds `name="Áo xanh"`, so saving `b` can overwrite `a`'s name change.

**Caution:** if the entity has `@Version` and every writer uses optimistic-locking-aware paths, `save(b)` with the stale version is rejected instead of silently overwriting. When testing this issue, separate the **without-OCC** scenario from the **with-OCC** scenario.

### 6.1. Why `synchronized` in a Service Is Insufficient

`synchronized` only locks threads sharing a monitor inside **one JVM**. Across multiple pods or separate worker/consumer jobs, JVM locks do not protect MongoDB.

Lost-update protection must be enforced **at the database operation** via versions/CAS, atomic update operators, or transactions/locks as required.

### 6.2. Re-Reading After `save` Does Not Fix Anything

Re-reading only shows the state at a moment **after the write**; it did not prevent the stale save from overwriting earlier changes. To prevent lost updates, **reject invalid writes before/at commit time**, not after the damage is done.

## 7. `@Version`: Optimistic Locking for Spring Data Persisted Entities

`@Version` lets Spring Data MongoDB include the version in supported operations to detect whether an entity changed since it was read.

```java
@Document("products")
public class ProductDocument {
    @MongoId(FieldType.STRING)
    private String id;

    private String name;

    @Version
    private Long version;

    // ...
}
```

Example:

```text
A reads version=7
B reads version=7
A saves -> version advances per Spring Data mechanism
B saves -> stale version mismatches -> optimistic locking conflict
```

When updating a versioned entity via supported `save` paths, Spring Data throws `OptimisticLockingFailureException` if the document was already modified by someone else. Conflict detection relies on **acknowledged writes** and compatible Spring Data/driver versions; `w:0` is unsuitable when conflict detection is needed.

### 7.1. Service-Layer Error Handling

```java
try {
    productRepository.save(product);
} catch (OptimisticLockingFailureException ex) {
    throw new ProductVersionConflictException(
        "Product changed since last read", ex
    );
}
```

`ProductVersionConflictException` is an application-defined exception. REST APIs can return `409 Conflict`, or `412 Precondition Failed` when honoring HTTP `If-Match`, per contract.

**Never** catch the exception, silently read the latest version, and re-save the stale entity if doing so overwrites the other request's intent.

### 7.2. Version Does Not Protect Write Paths That Omit the Guard

If a job uses the raw MongoDB driver:

```java
productsRaw.updateOne(
    Filters.eq("_id", "P-101"),
    Updates.set("name", "Áo đen")
);
```

MongoDB Server has no knowledge of the `@Version` annotation on the Java entity. It only works through **mapping/write paths that enforce version checks**.

Similarly, calling `MongoTemplate.updateFirst` with a query filtering only by ID will not automatically reject concurrent version updates. For CAS, put **expectedVersion** directly in the filter.

### 7.3. Never Allow Uncontrolled Manual Version Assignment

Never let clients submit version `"999999"` and save the entity expecting Spring Data to protect business invariants. Version is a concurrency token, not a free-form user-editable field.

Carry `expectedVersion` in commands, validate ranges, and ensure current versions are managed solely by the persistence source.

## 8. `MongoTemplate.updateFirst`: Modifying Only Target Fields

Unlike `save`, `updateFirst` takes:

- `Query`: criteria locating the document.
- `Update`: operators such as `$set`, `$unset`, `$inc`.
- Entity class or collection name to apply mapping depending on the overload.

Example renaming only the product name:

```java
Query query = Query.query(
    Criteria.where("_id").is("P-101")
);

Update update = new Update()
    .set("name", "Áo navy");

UpdateResult result = mongoTemplate.updateFirst(
    query, update, ProductDocument.class
);
```

Equivalent MongoDB command:

```javascript
db.products.updateOne(
  { _id: "P-101" },
  { $set: { name: "Áo navy" } }
)
```

Selective updates avoid touching `stock`, `description`, or `price_vnd` just because they sit on an old entity copy.

### 8.1. Distinguishing No-Match from Unchanged Value

```java
if (!result.wasAcknowledged()) {
    throw new IllegalStateException(
        "Write was not acknowledged"
    );
}

long matched = result.getMatchedCount();
long modified = result.getModifiedCount();
```

- `matched=0`: no document satisfied the filter at update time.
- `matched=1, modified=0`: matched, yet the target value equaled what was already stored, or the update produced no BSON change per MongoDB semantics.
- `modified=1`: the document changed per acknowledged result.

Never interpret `modified=0` as "product not found"; inspect `matchedCount` and query filters.

### 8.2. Note on the Version Field

For entities with `@Version`, Spring Data MongoDB can **auto-increment version on certain updates that omit version** depending on `Update` behavior and release version. Still, **incrementing version is not the same as checking expectedVersion**.

To prevent lost updates, you **must put expectedVersion in the query filter**, rather than relying on post-write auto-incrementing. When calling `Update.inc("version", 1L)` explicitly, avoid triggering a second framework bump without verifying how the mapper inspects updates.

## 9. CAS with `updateFirst`: Blocking Overwrites via `expectedVersion`

A safer rename implementation:

```java
static UpdateResult renameIfCurrent(
    MongoTemplate mongoTemplate,
    String id,
    long expectedVersion,
    String newName
) {
    if (expectedVersion < 0) {
        throw new IllegalArgumentException("Invalid version");
    }

    Query query = Query.query(
        Criteria.where("_id").is(id)
            .and("version").is(expectedVersion)
    );

    Update update = new Update()
        .set("name", newName)
        .inc("version", 1L);

    return mongoTemplate.updateFirst(
        query, update, ProductDocument.class
    );
}
```

Here `version` appears **in both the filter condition and the increment operation**. Both run in one atomic document update, so two requests carrying the same `expectedVersion` cannot both update that version as long as writers follow the contract.

When mixing `@Version` with custom updates, adopt **one clear increment convention**: here `inc` is explicit, avoiding accidental double increments.

### 9.1. Zero Matches Do Not Distinguish NOT_FOUND from CONFLICT

When `matched=0`, two possibilities exist:

- The product does not exist or was deleted.
- The product exists, yet version no longer equals `expectedVersion`.

You can re-read by ID to classify **as of the re-read**. Remember data may change again between the two commands, so the re-read is not an atomic snapshot of the moment CAS failed.

```java
if (result.getMatchedCount() == 0) {
    boolean exists = mongoTemplate.exists(
        Query.query(Criteria.where("_id").is(id)),
        ProductDocument.class
    );
    // exists == false: absent at re-check
    // exists == true: likely a version conflict.
}
```

If an API must confirm the exact outcome of an intent after a network failure, store an operation ID/operation record; re-reading current state alone may not suffice.

### 9.2. Do Not Create Transactions for Single-Document CAS Unless Needed

A single update combining a version filter and update operators on **one document** already has the right atomicity boundary. Multi-document transactions make sense when updating stock and a separate ledger document together, not just to rename one document safely.

## 10. `findAndModify`: Updating and Returning the New Document Atomically

When a service needs the exact state **right after that update**, use `findAndModify` with `returnNew(true)`.

```java
Query query = Query.query(
    Criteria.where("_id").is(productId)
        .and("version").is(expectedVersion)
);

Update update = new Update()
    .set("name", newName)
    .inc("version", 1L);

FindAndModifyOptions options =
    FindAndModifyOptions.options().returnNew(true);

ProductDocument updated = mongoTemplate.findAndModify(
    query,
    update,
    options,
    ProductDocument.class
);

if (updated == null) {
    // No document matched; handle NOT_FOUND/CONFLICT.
} else {
    // updated reflects the post-operation document.
}
```

Advantages over `updateFirst` followed by `findById`:

- Returns post-update state within the same single-document operation.
- Avoids a separate read seeing changes from a subsequent concurrent request.
- Suits CAS flows needing the incremented version or server-updated values back immediately.

**Limitations:** on zero match, returning `null` does not separate missing ID from conflict. And if the client times out after sending, commit status remains unknown; `findAndModify` does not eliminate network uncertainty.

### 10.1. `returnNew` Differs from `upsert`

`returnNew(true)` only selects **pre-update vs. post-update document return**. It **does not** create a new document when nothing matches. To create on miss, enable `upsert(true)` explicitly; for strict CAS updates, keep upsert disabled.

### 10.2. Returned Data Depends on Projection/Mapping

If a query uses field mapping, converters, or custom projections, the returned object might exclude certain BSON fields. Never treat that object as proof that omitted fields don't exist in the database.

## 11. Three-State PATCH: Omitted, Null, and Value

A profile update request might be:

```json
{}
```

Meaning **leave nickname untouched**.

```json
{"nickname": null}
```

Which the API contract may define as **remove nickname**.

```json
{"nickname": "Minh"}
```

Meaning **set a new nickname**.

MongoDB distinguishes:

- `$set: {nickname: null}`: field **exists** with BSON Null.
- `$unset: {nickname: ""}`: field **no longer exists**.
- No operator on `nickname`: existing field stays unchanged.

**JSON PATCH semantics must be defined at the API layer.** Never assume every JSON null maps to `$unset`; JSON Merge Patch, JSON Patch, and custom PATCH contracts define different rules.

### 11.1. Using `JsonNode` to Preserve Field Presence

Example with Jackson:

```java
static Update buildNicknamePatch(JsonNode payload) {
    Update update = new Update();

    if (!payload.has("nickname")) {
        return update; // Leave nickname untouched.
    }

    JsonNode node = payload.get("nickname");
    if (node.isNull()) {
        update.unset("nickname");
    } else if (node.isTextual()) {
        String nickname = node.asText();
        if (nickname.isBlank()) {
            throw new IllegalArgumentException(
                "Nickname cannot be blank"
            );
        }
        update.set("nickname", nickname);
    } else {
        throw new IllegalArgumentException(
            "Nickname must be string or null"
        );
    }

    return update;
}
```

This helper only builds `Update`; **it does not execute a command**. If the payload has no fields to change, return "no changes" rather than sending an empty update to the database. Also reject or explicitly handle unsupported fields.

### 11.2. Why Nullable DTOs Break PATCH Semantics

```java
public record ProfilePatch(String nickname) {}
```

When Jackson deserializes into this record, `nickname == null` can come from **an omitted field** or an explicit JSON null. Without tracking presence, the service cannot tell whether to keep or delete.

Use `JsonNode`, a custom tri-state wrapper, or a verified presence-tracking library; never rely on bare `Optional` assuming it cleanly handles all three states out of the box.

### 11.3. Update Only Permitted Fields

Never let clients send:

```json
{"_id":"P-101","version":999,"isAdmin":true}
```

and blindly turn every property into `Update.set(name, value)`. That creates a **mass assignment vulnerability** or breaks invariants.

Allowlist patchable fields, verify entity/tenant permissions, validate types, and issue conditional updates where required.

## 12. `Update.set`, `unset`, `inc`, and Other Operators

Spring Data MongoDB `Update` models MongoDB update operators.

| Spring Operation | MongoDB Equivalent | Use Case |
| --- | --- | --- |
| `new Update().set("name", "X")` | `$set` | Assign a field |
| `new Update().unset("nickname")` | `$unset` | Remove a field |
| `new Update().inc("stock", -1)` | `$inc` | Adjust integer/counter |
| `new Update().setOnInsert("createdAt", date)` | `$setOnInsert` | Assign only when upsert creates |
| `new Update().push("tags", tag)` | `$push` | Append element to array |
| `new Update().addToSet("tags", tag)` | `$addToSet` | Add if equivalent element absent |
| `new Update().pull("tags", tag)` | `$pull` | Remove matching elements from array |
| `new Update().rename("oldName", "newName")` | `$rename` | Rename field during migrations |

These operators have distinct semantics and cannot be substituted by a blind `save` without addressing concurrency and mapping.

### 12.1. Updating Stock: Never Read-Then-Save

Risky:

```java
ProductDocument product = repository.findById(id)
    .orElseThrow();

product.setStock(product.getStock() - 1);
repository.save(product);
```

Two requests can both read stock=12 and both save stock=11 without OCC.

Atomic update operator approach:

```java
Query query = Query.query(
    Criteria.where("_id").is(id)
        .and("stock").gt(0)
);

Update update = new Update()
    .inc("stock", -1);

UpdateResult result = mongoTemplate.updateFirst(
    query, update, ProductDocument.class
);
```

Putting `stock > 0` and `$inc` in the same update protects the invariant **stock never drops below 0 on this write path**, assuming other writers respect the rule and stock is a valid number.

### 12.2. Do Not Treat `matched=0` as a Network Failure

If no document matches `_id` and `stock > 0`, possible causes are:

- Missing ID.
- Stock is 0.
- Stock field missing or wrong type.
- A concurrent modification invalidated the condition.

Classify results per business semantics; never blindly retry "because the update failed" when the database rightfully rejected the precondition.

### 12.3. `$inc` Does Not Make Business Intent Idempotent

If the client times out after `$inc("stock",-1)` executed on the server, retrying the entire use case deducts **twice**. Binding one deduction to one order requires stable IDs, conditions, and/or an operation ledger.

## 13. Updating Nested Fields and Arrays: One Wrong Path Replaces the Whole Object

Document:

```javascript
{
  _id: "P-101",
  profile: {
    displayName: "Áo xanh",
    language: "vi",
    theme: "light"
  }
}
```

To change only `displayName`:

```java
new Update()
    .set("profile.displayName", "Áo navy");
```

targets that specific nested field.

Whereas:

```java
new Update()
    .set("profile", Map.of("displayName", "Áo navy"));
```

replaces the **entire `profile` object** with the serialized map, erasing `language` and `theme`.

### 13.1. Dotted Paths Do Not Solve Every Case

If `profile` is currently a String or non-object type, dotted-path updates can fail. For arrays with multiple elements needing predicate matching, positional operators or array filters may be needed; never call `set("addresses", partialList)` when updating one address.

### 13.2. Array Operators vs. Saving Stale Lists

Suppose two requests concurrently add tags:

```text
A reads tags = ["basic"]
B reads tags = ["basic"]
A adds "summer" and saves -> ["basic","summer"]
B adds "sale" and saves -> ["basic","sale"]
```

A tag disappears when re-saving the full stale list.

When adding unique elements:

```java
mongoTemplate.updateFirst(
    Query.query(Criteria.where("_id").is(id)),
    new Update().addToSet("tags", "summer"),
    ProductDocument.class
);
```

Use `$push` when duplicates and insertion order matter. For removals, `pull` is safer than overwriting the entire list. Never treat MongoDB arrays as full business sets solely from `addToSet`: verify object equality semantics, ordering, and legacy elements.

## 14. `upsert`: Update If Matched, Create If Unmatched

`MongoTemplate.upsert(query, update, EntityClass.class)` **creates a document when none matches**. It differs from `insert` and default `updateFirst`.

```java
Query query = Query.query(
    Criteria.where("_id").is("P-101")
);

Update update = new Update()
    .set("name", "Áo navy")
    .setOnInsert("createdAt", new Date())
    .setOnInsert("stock", 0);

UpdateResult result = mongoTemplate.upsert(
    query, update, ProductDocument.class
);
```

- If a document matches: applies the update to that document.
- If none matches: MongoDB inserts a new document from query conditions and update operators per upsert semantics.
- `setOnInsert` applies only in the creation branch.
- `getUpsertedId()` returns the generated ID if creation occurred under acknowledged writes.

### 14.1. Caution: Version Conditions Can Misdirect Upserts

Never switch a CAS update:

```java
Query.query(
    Criteria.where("_id").is(id)
        .and("version").is(expectedVersion)
)
```

to `upsert` just to "avoid no-match responses". When the ID exists at a different version, the query misses; the upsert branch tries to **create a new document with the same `_id`**, triggering duplicate-key errors or unintended behavior.

**CAS intended to "update only if version matches" must use `updateFirst`/`findAndModify` with upsert disabled**, never auto-creation.

### 14.2. Upserts Need Uniqueness to Prevent Races

Two concurrent requests finding no document can race to create one. A unique index on `_id` or the business key is still required to protect identity. Never treat `upsert` as a multi-document atomic transaction or "always-only-once" guarantee.

### 14.3. Never Use Upsert to Create Documents Missing Required Fields

If the entity requires `sku`, `currency`, `createdAt`, and `ownerId` while `Update` sets only `name`, the insert branch produces an incomplete document or fails schema validation.

Keep commands separate:

- **Create command:** validate all fields, call `insert`.
- **Update-existing command:** `updateFirst`/CAS with upsert false.
- **True create-or-update:** `upsert` with `setOnInsert` and matching validation/unique indexes.

## 15. `save`, `insert`, and `upsert` When Documents Exist or Are Absent

| Input State | `insert` | `save` | `updateFirst` | `upsert` |
| --- | --- | --- | --- | --- |
| ID does not exist | Inserts when valid | May insert per is-new/version/mapping | Default 0 matched, no insert | Inserts per query/update |
| ID already exists | Duplicate key/unique conflict | Persists entity state, OCC if versioned | Modifies specified fields if filter matches | Modifies when matched |
| ID exists with different version | Rejects duplicate ID | With `@Version`: optimistic locking failure | CAS query: 0 matched | May erroneously branch to insert |
| Payload has only one field | Insufficient for create schema with required fields | Risks erasing/changing omitted fields | Ideal with selective `$set` | Must populate full required fields on insert branch |
| Need the new document returned | Returns inserted entity | Returns saved entity per API | Returns UpdateResult only | Upsert ID or UpdateResult |
| Update then return post-update state | Not its primary role | Not a PATCH returning post-update state | Separate read has a race | Use `findAndModify` when appropriate |

This table summarizes **intent and selection guidance**, not a complete spec for every Spring Data version. When using `@Version`, custom converters, or transactions, verify exact behavior with integration tests.

## 16. `saveAll` Is Neither a Transaction Nor a Bulk PATCH

A familiar method:

```java
List<ProductDocument> saved =
    productRepository.saveAll(products);
```

It does not promise:

- All documents commit or roll back together.
- All documents are written in one single command.
- Global ordering across errors/distributed conditions.
- Automatic field-level merging per entity.
- Granular per-item conflict reporting.

Depending on Spring Data version and entity is-new status, `saveAll` may optimize batches for new entities or persist item by item. Never rely on internal batch optimizations as a business contract.

### 16.1. `BulkOperations` and Per-Item Results

For large data loads, `MongoTemplate.bulkOps` batches operations:

```java
BulkOperations bulk = mongoTemplate.bulkOps(
    BulkOperations.BulkMode.UNORDERED,
    ProductDocument.class
);

bulk.updateOne(
    Query.query(Criteria.where("_id").is("P-101")),
    new Update().set("name", "Áo navy")
);

BulkWriteResult result = bulk.execute();
```

This is a **bulk update**, not a collection of repository `save` calls with full entity lifecycles. In Spring Data MongoDB, bulk paths have limitations regarding **entity callbacks, auditing, and versioning** compared to standard entity operations; never assume `@Version` and all mapping callbacks run identically to `save`. Check your exact release and specify `expectedVersion` explicitly inside each CAS filter.

### 16.2. Returning Per-Item Results Is Harder Than Aggregate Counts

Bulk results typically expose total matched/modified/inserted counts. When you must know **exactly which product hit a version conflict**, aggregate matched counts fall short. Issue individual conditional updates with per-item results, bound concurrency, or design an auditable operation ledger.

## 17. Field Mapping: Java Properties Do Not Always Match BSON Fields

In an entity:

```java
@Field("price_vnd")
private Long priceVnd;
```

When running Spring Data queries/updates with the entity class, the mapping context translates **property paths** into storage field names:

```java
Update update = new Update()
    .set("priceVnd", 120_000L);

mongoTemplate.updateFirst(
    Query.query(Criteria.where("_id").is("P-101")),
    update,
    ProductDocument.class
);
```

Because `ProductDocument.class` is supplied, Spring Data applies entity mapping metadata to the property path. Conversely, with the **raw MongoDB Java Driver** or collection-only APIs lacking entity metadata, field names must match actual BSON names.

### 17.1. Never Mix Naming Conventions Arbitrarily

If a developer passes `"priceVnd"` in a raw `Document` update directly to MongoDB when stored documents use `"price_vnd"`, MongoDB creates **two separate fields**. Subsequent queries read the stale price from the mapped field.

Best practices:

- Consistently use **Java property names** in entity-mapped Spring Data APIs.
- Consistently use **actual BSON names** in raw driver calls or unmapped aggregations.
- Write integration tests inspecting real documents to catch duplicate/mismatched fields.

### 17.2. Updating Legacy Data Paths

When renaming BSON fields or evolving data models, selective updates contain blast radius while migrations proceed. Never rely on `save` from a new entity to "auto-fix" legacy documents without checking whether legacy fields must be retained or migrated.

## 18. Nulls, Missing Fields, and Unmapped Data

A frequent DTO hazard:

```text
MongoDB:
{
  _id: "P-101",
  name: "Áo xanh",
  description: "Cotton",
  promotion: { campaignId: "SUMMER" }
}

PATCH DTO:
{ "name": "Áo navy" }
```

If the service constructs a new entity containing only `id` and `name` and calls `save`, `description` and `promotion` are missing from that object. Depending on schema, converters, version, and write path, unrepresented fields **may be erased or fail to preserve per contract**.

**Never write:**

```java
ProductDocument p = new ProductDocument();
p.setId(request.id());
p.setName(request.name());

repository.save(p); // Not a PATCH.
```

**Express the exact intent:**

```java
mongoTemplate.updateFirst(
    Query.query(
        Criteria.where("_id").is(request.id())
    ),
    new Update().set("name", request.name()),
    ProductDocument.class
);
```

### 18.1. What If Full-Document Replacement Is Actually Needed?

Full replacement is valid when intended—for instance, a PUT API receiving a **full representation** meant to drop fields no longer permitted. Then you must:

- Validate all required fields on the payload.
- Enforce version/ETag and concurrency controls.
- Define null/missing/unmapped-field policies.
- Handle audit fields, metadata, and system-owned attributes.
- Prevent clients from altering `_id` or version arbitrarily.

There is no rule saying "always use partial updates"; the choice is **updating specific fields for PATCH vs. replacing state for PUT**.

### 18.2. Null Conversion Is Part of the Contract

Spring Data MongoDB converters, annotations, configuration, and versions handle Java `null` differently—storing BSON Null or omitting the field depending on serialization rules.

Hence this lesson emphasizes **testing on real documents**: how is a null Java property stored in your entity? Does `save` remove the field? Do `$set(null)` and `$unset` behave as intended?

## 19. Meaningful POST / PUT / PATCH API Semantics

REST endpoints map naturally:

| Illustrative Endpoint | Intent | Write Approach |
| --- | --- | --- |
| `POST /products` | Create new product | `insert`, unique ID |
| `PUT /products/{id}` | Replace defined state | Versioned `save`/replace, full representation validation |
| `PATCH /products/{id}` | Modify subset of fields | `updateFirst`/`findAndModify` with `$set/$unset` |
| `POST /products/{id}/reserve` | Execute conditional business action | Atomic update with filter + operation ID |
| `POST /imports` | Import many independent products | Bulk/queue with batch ID and per-item outcomes |

Systems aren't forced to adopt this exact HTTP mapping, yet choices must be **consistent and documented**. Whether PUT on a missing target creates or returns 404 is an HTTP/business contract decision, not something left to default `save` behavior.

### 19.1. ETag and `If-Match`

Server returns:

```http
HTTP/1.1 200 OK
ETag: "product-P-101-v7"
Content-Type: application/json

{"id":"P-101","name":"Áo xanh","version":7}
```

Client sends:

```http
PATCH /products/P-101
If-Match: "product-P-101-v7"
Content-Type: application/json

{"name":"Áo navy"}
```

The controller parses ETag into `expectedVersion=7` and the adapter runs a **CAS query**. When preconditions fail, `412 Precondition Failed` matches HTTP semantics; APIs passing version inside command bodies without HTTP preconditions often return `409 Conflict`.

Checking version via `findById` in the controller and then calling an unguarded `updateFirst` **still suffers from race conditions**.

## 20. Transactions: When One Change Spans Multiple Documents

Example stock reservation:

1. Decrement stock in the product document if sufficient stock exists.
2. Insert a reservation with a unique `reservationId`.
3. Write an outbox event to update Redis cache or Neo4j projection.

When these MongoDB changes must commit atomically, use `@Transactional` with a configured **MongoTransactionManager** on a MongoDB deployment supporting transactions.

```java
@Service
public class ReservationService {

    private final MongoTemplate template;
    private final ReservationRepository reservations;

    public ReservationService(
        MongoTemplate template,
        ReservationRepository reservations
    ) {
        this.template = template;
        this.reservations = reservations;
    }

    @Transactional
    public void reserve(String productId, String reservationId) {
        Query query = Query.query(
            Criteria.where("_id").is(productId)
                .and("stock").gt(0)
        );

        UpdateResult stockUpdate = template.updateFirst(
            query,
            new Update().inc("stock", -1),
            ProductDocument.class
        );

        if (stockUpdate.getMatchedCount() != 1L) {
            throw new InsufficientStockException();
        }

        reservations.insert(
            new ReservationDocument(reservationId, productId)
        );

        // Outbox event can be inserted in the same transaction
        // when collections/transactions meet requirements.
    }
}
```

`ReservationDocument` and `InsufficientStockException` are project-defined classes. This snippet illustrates a business transaction; configure the transaction manager, constructors/imports, and duplicate/reservation idempotency in real code.

### 20.1. Annotations Alone Do Not Create Transactions

`@Transactional` in Spring works only when:

- An appropriate transaction manager exists.
- The call passes through a Spring proxy or matching weaving mechanism.
- The MongoDB topology supports transactions.
- Operations run on the session/transaction bound by infrastructure.

Self-invoking `this.reserve(...)` typically bypasses AOP proxies. Never assume transactions work from annotations without testing on a real deployment.

### 20.2. MongoDB Transactions Do Not Span Redis/Neo4j/Cassandra

After MongoDB commits, invalidating Redis caches, updating Neo4j graphs, and writing to Cassandra happen in **separate systems**. Never execute external side effects inside a transaction expecting cross-driver rollbacks.

With asynchronous propagation, persist **source + outbox** inside the MongoDB transaction, publish via relay, and make consumers idempotent by `eventId` and version so projections never apply stale updates backward.

## 21. Audit Fields, Entity Callbacks, and Bulk Writes

An entity can declare auditing fields:

```java
@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant updatedAt;
```

Normally you enable auditing and supporting config, e.g., `@EnableMongoAuditing` plus auditor/time infrastructure as needed.

However, **never assume `updateFirst`, `bulkOps`, raw driver calls, or aggregation updates run entity lifecycle callbacks like `repository.save`**.

### 21.1. When PATCH Needs to Update `updatedAt`

Set the timestamp in the same operation:

```java
Update update = new Update()
    .set("name", newName)
    .set("updatedAt", clock.instant())
    .inc("version", 1L);
```

This illustrates one policy; if server time is canonical, use MongoDB's server-date operator instead of the Java clock. **Never let two mechanisms contend over updating the same audit field unexpectedly**; pick a single source of truth per write path.

### 21.2. Post-Save Events Do Not Replace Durable Outbox

An event listener/callback firing after `save` does not guarantee durable broker publishing if the process crashes between MongoDB commit and broker send. When event delivery must not be lost, use a transactional outbox or equivalent durable mechanism.

## 22. Common Failures and Adapter Classification

| Situation | Suggested Business Outcome | What Not to Do |
| --- | --- | --- |
| `insert` hits duplicate `_id` | `ALREADY_EXISTS`/`CONFLICT` | Switch to `save` and silently overwrite |
| `save` with stale version | `VERSION_CONFLICT` | Catch and re-save full stale state |
| `updateFirst` matched=0 | `NOT_FOUND`/`CONFLICT`/`PRECONDITION_FAILED` | Treat as infrastructure write exception |
| `updateFirst` matched=1, modified=0 | Matched conditions, likely no-op | Treat as error automatically |
| PATCH JSON omits field | Leave field untouched | Automatically `set(null)` |
| PATCH JSON null | Per contract: `unset` or explicit null | Conflate with missing field |
| `upsert` on version mismatch | May trigger wrong insert branch | Use upsert for update-existing CAS |
| Mapped field differs from BSON name | Risks writing duplicate shadow field | Mix raw paths and Java property paths |
| Timeout after sending write | `UNKNOWN` if commit unconfirmed | Claim not written and blindly retry |
| MongoDB validation failure | `REJECTED`/data error | Retry as transient network error |
| Bulk write partial failure | Per-item/chunk outcome with proof | Claim whole batch rolled back |

### 22.1. `DuplicateKeyException` Differs from `OptimisticLockingFailureException`

One signals a **uniqueness violation** (typically on insert/upsert). The other signals **optimistic concurrency control failure** on a Spring Data versioned entity. Both may map to HTTP 409, yet require different handling and user messages.

### 22.2. Never Hide Every Exception Behind `Optional.empty()`

`Optional.empty()` means a **successful read found nothing**. On query timeout, deserialization errors, or cluster unavailability, returning empty tricks the application into believing the product doesn't exist.

The same holds for writes: returning `false` for duplicates, conflicts, and network timeouts leaves callers unable to tell whether to retry or reconcile.

## 23. Timeouts, Retries, and Idempotency of Write Operations

A `save`, `insert`, or `updateFirst` may reach the server and apply while the response is lost. Spring Data/driver throws a timeout; Java cannot immediately tell if the commit happened.

### 23.1. Never Blindly Retry Whole Service Methods

```java
@Retryable(maxAttempts = 3)
public void createProduct(CreateProductCommand command) {
    ProductDocument p = toEntity(command);
    p.setId(UUID.randomUUID().toString());
    productRepository.insert(p);
    emailService.sendCreatedEmail(command);
}
```

This is an **anti-pattern**: if the first insert/email finished and a later step timed out, retrying generates a brand-new ID and sends a duplicate email.

Generate a stable `operationId` at the API boundary, enforce unique IDs, maintain an operation/idempotency ledger, and use outbox for external side effects.

### 23.2. Driver Retries Differ from Full-Workflow Retries

The MongoDB Driver supports retryable reads/writes for eligible operations per deployment/config. Spring Retry, Resilience4j, or API gateways can layer additional retries on top.

Before adding `@Retryable`, inventory:

- Which operations does the driver already retry?
- Would a Spring retry replay the entire use case?
- Would retries regenerate IDs, `updatedAt`, or event IDs?
- Are total timeout, backoff, and retry budgets bounded?
- On `UNKNOWN` results, is there an operation ID lookup path?

### 23.3. `$inc` Is Not Intent-Idempotent

`Update.inc("stock",-1)` is atomic on one document, yet **running it twice** deducts two units. Command atomicity and retry idempotency are **two distinct concepts**.

For orders, a stable reservation ID inside a transaction/operation ledger prevents the same intent from deducting stock twice.

## 24. Security: Preventing Mass Assignment and Cross-Tenant Updates

Convenient JSON-to-entity binding in Spring Data can let developers accidentally expose unauthorized fields to edits.

Checklist:

1. Never let clients overwrite `_id`, `version`, `ownerId`, `createdAt`, `isAdmin`, or internal fields without privilege.
2. **Allowlist patchable fields**; never construct `Update.set(path, value)` directly from user-supplied field names.
3. Put `tenantId` inside filters for multi-tenant models.
4. Authorize **before writing**, and standardize whether unauthorized/missing documents return 404 or 403 to avoid information disclosure.
5. For permission/scope-conditioned updates, push conditions into the **atomic filter** to prevent time-of-check/time-of-use races.
6. Never return raw MongoDB error messages or stack traces with sensitive data.
7. Bound string lengths, array sizes, and numeric ranges to prevent oversized documents/writes.

Tenant-scoped update example:

```java
Query query = Query.query(
    Criteria.where("_id").is(productId)
        .and("tenantId").is(tenantId)
        .and("version").is(expectedVersion)
);

Update update = new Update()
    .set("name", validatedName)
    .inc("version", 1L);
```

Putting the tenant predicate inside the filter guarantees another tenant's document is never modified even under concurrent requests.

## 25. Performance and Indexes for Conditional Updates

Even a clean update API slows down if the query lacks a supporting index.

### 25.1. Common Filters

| Filter | Index / Impact |
| --- | --- |
| `_id = ?` | Default unique `_id` index targets one document |
| `_id = ? AND version = ?` | Usually starts from unique ID; check plans for complex queries |
| `tenantId = ? AND sku = ?` | Needs unique/compound index matching identity model |
| `status = PENDING` across many documents | Index effectiveness depends on count, selectivity, and update pattern |
| `stock > 0` with `_id = ?` | Look up by ID then check document condition |
| Bulk updates across many IDs | Proper batching/chunking and per-error handling |

Avoid creating compound indexes for every combination of filter fields: indexes add write overhead, RAM, and storage. Use query `explain`/metrics and real access plans to decide.

### 25.2. `updateFirst` Queries Have No Sort

When multiple documents match a non-unique filter, `updateFirst` updates **one document** per server plan; it will not pick the "newest document" merely because your code hopes so. To target one exact record, filter by a unique key/predicate. To select in a defined order, use `findAndModify` with sorting and a supporting index.

### 25.3. Never Use `updateMulti` for Single-Entity Changes

`updateMulti`/`updateMany` updates multiple documents, suited for intentional bulk policies. A loose filter can widen blast radius dramatically. Always verify cardinality and authorization; for single-product edits, target a unique ID with a single-document operation.

## 26. Testing: Verify Real Documents, Not Just Mocked Repositories

A unit test asserting `repository.save` was called on a mock **does not prove** MongoDB keeps unrelated fields intact.

Write integration tests against a MongoDB compatible with your Spring Data version, configuring mappings, indexes, validators, and transactions close to production.

### 26.1. Minimum Test Matrix

| Scenario | What to Prove |
| --- | --- |
| `insert` new ID | Creates document matching schema |
| `insert` existing ID | Duplicate error, no overwrite |
| `save` stale unversioned entity | Exposes lost-update / field-loss risk |
| `save` versioned entity with stale `@Version` | Raises optimistic conflict per Spring Data path |
| PATCH changing only name | Stock/description/metadata unchanged |
| PATCH omitting nickname | Nickname remains intact |
| PATCH nickname=null under unset contract | Field absent in BSON |
| PATCH nickname="X" | Field updated accurately |
| `updateFirst` with matching version | Matched=1; version increments once |
| `updateFirst` with stale version | Matched=0; data untouched |
| `findAndModify` returnNew | Returns document produced by that update |
| `upsert` on missing target | Creation branch populates required fields |
| `upsert` with stale-version filter | Does not mistakenly trigger insert branch |
| Nested `set("profile.displayName",...)` | Sibling fields preserved |
| `addToSet` on tags | Concurrent requests don't lose tags |
| `Update.inc` with `stock>0` | Stock never goes negative on this path |
| Field mapping `priceVnd/price_vnd` | No shadow duplicate field created |
| Post-commit timeout | Retrying intent does not execute twice |
| `saveAll`/bulk failure | Does not assume all-or-nothing |
| Properly configured transaction | Rolls back all MongoDB changes in scope |
| Multi-tenant shared IDs/keys | Cannot update wrong tenant |

### 26.2. JUnit: PATCH Preserves Other Fields

Assuming a real `MongoTemplate mongoTemplate` injected with matching collection and mapping:

```java
@Test
void partialUpdatePreservesUnrelatedFields() {
    mongoTemplate.insert(
        new Document("_id", "P-TEST")
            .append("name", "Tên cũ")
            .append("stock", 12)
            .append("description", "Cotton"),
        "products"
    );

    mongoTemplate.updateFirst(
        Query.query(Criteria.where("_id").is("P-TEST")),
        new Update().set("name", "Tên mới"),
        "products"
    );

    Document actual = mongoTemplate.getCollection("products")
        .find(new Document("_id", "P-TEST"))
        .first();

    assertNotNull(actual);
    assertEquals("Tên mới", actual.getString("name"));
    assertEquals(12, actual.getInteger("stock"));
    assertEquals("Cotton", actual.getString("description"));
}
```

This snippet uses the **collection-name** overload to demonstrate raw field updates in a test collection without constructing `ProductDocument`. In real projects, add cleanup/test isolation so identical IDs don't collide across runs.

### 26.3. JUnit: Two CAS Attempts with Same Version

```java
@Test
void conditionalUpdateRejectsStaleVersion() {
    mongoTemplate.insert(
        new Document("_id", "P-CAS")
            .append("name", "Gốc")
            .append("version", 7L),
        "products"
    );

    Query expectedSeven = Query.query(
        Criteria.where("_id").is("P-CAS")
            .and("version").is(7L)
    );

    UpdateResult first = mongoTemplate.updateFirst(
        expectedSeven,
        new Update().set("name", "A").inc("version", 1L),
        "products"
    );

    UpdateResult second = mongoTemplate.updateFirst(
        Query.query(
            Criteria.where("_id").is("P-CAS")
                .and("version").is(7L)
        ),
        new Update().set("name", "B").inc("version", 1L),
        "products"
    );

    assertEquals(1L, first.getMatchedCount());
    assertEquals(0L, second.getMatchedCount());
}
```

This test simulates a stale-version second request sequentially. For true concurrency testing, run two threads/clients concurrently with the same `expectedVersion` against test MongoDB and assert **both cannot match version 7**. Under timeouts/failovers, reconcile instead of drawing conclusions purely from exception counts.

### 26.4. Testing `@Version` with Real Entities

An additional test should:

1. Insert a versioned entity via the repository.
2. Read **two independent entity copies**, both holding the same version.
3. Save copy A via repository and confirm version increments per mapping.
4. Save copy B with the stale version and verify optimistic locking failure.
5. Verify the final document was not overwritten by B.
6. Run under acknowledged write concern.
7. Verify `MongoTemplate.updateFirst` and bulk paths are not mistakenly assumed to use identical mechanics.

**Never replace this with mocked `repository.save` tests**: version behavior depends on MongoDB + Spring Data integration.

## 27. When to Choose Repository vs. Template?

| Task | `MongoRepository` | `MongoTemplate` |
| --- | --- | --- |
| Simple entity CRUD | Very convenient with `save`, `insert`, `findById` | Works, usually more verbose |
| Create new with unique ID | `insert` | `insert` |
| PATCH with optional fields | Needs custom methods/adapters | `Update` clearly specifies operators and filters |
| CAS update without returning document | Custom code | `updateFirst` with expectedVersion |
| CAS returning post-update state | Custom code | `findAndModify` |
| Conditional upsert | Custom repository/adapter | `upsert` |
| Batching independent operations | `saveAll` convenient, lacks granular semantics | `bulkOps` flexible, handle partial failures |
| Multi-document transactions | Participates when configured | Participates in same transaction |
| Advanced queries/mapped updates | Limited with derived methods alone | Full control over queries, updates, aggregations |

Choose based on **how much control over write semantics you need**. A project can use both: repositories for routine creates/reads, templates for conditional and partial updates.

## 28. Practical Exercises

### Exercise A: `save` Dropping Fields

Existing document:

```javascript
{
  _id: "P-1",
  name: "Áo xanh",
  stock: 10,
  promotion: "SUMMER"
}
```

Client sends PATCH:

```json
{"name":"Áo navy"}
```

A developer creates a new `ProductDocument` with only `id` and `name`, then calls `save`.

**Question:** What can happen to `stock` and `promotion`? How do you fix it?

**Hint:** saving state from a partial DTO can drop or overwrite omitted fields depending on mapping and write path. Build an update with only `$set name`; enforce version if guarding concurrent overwrites; inspect raw BSON afterward.

### Exercise B: Choosing `insert` vs. `save`

A request creates `P-2`, which already exists from an earlier request.

**Question:** What risk does `save` introduce? Which option expresses create-only?

**Hint:** use `insert` with a unique `_id`, handling duplicate keys as conflicts or known-intent retries; never let a create request overwrite an existing product.

### Exercise C: Null vs. Missing Field

A PATCH API specifies omitting `nickname` leaves it untouched, while JSON null deletes the field.

**Task:** classify these three payloads and choose the MongoDB operators.

```json
{}
```

```json
{"nickname":null}
```

```json
{"nickname":"Lan"}
```

**Hint:** do not update nickname; `$unset`; `$set("nickname","Lan")`. Never map both of the first two to `Update.set(null)`.

### Exercise D: Version Conflict on Price Change

A and B both read version 4. A updates the price and bumps to 5; B submits an update with `expectedVersion=4`.

**Question:** What do B's `Query` and `Update` need? Expected result?

**Hint:** filter `_id` and `version=4`; update price and `inc(version,1)`. B gets `matched=0`; do not write, return conflict or re-check NOT_FOUND. Never silently reload version 5 and overwrite A's price.

### Exercise E: Nested Profile

Document contains:

```javascript
profile: {
  displayName: "A",
  language: "vi",
  theme: "dark"
}
```

**Question:** How does `set("profile", Map.of("displayName","B"))` differ from `set("profile.displayName","B")`?

**Hint:** setting the whole object can wipe siblings `language` and `theme`; the dotted path updates only one field inside the nested document.

### Exercise F: Misusing `upsert` in CAS

An application wants "rename product P-3 only if currently at version 7", yet calls `mongoTemplate.upsert(Query(_id=P-3, version=7), Update.set(name,...))`.

**Question:** If P-3 exists at version 8, what happens / what is the risk?

**Hint:** the query fails to match despite ID existing, so the upsert branch tries to create a new document and hits duplicate-key errors or violates intent. Update-existing CAS must use `updateFirst`/`findAndModify` with upsert disabled and explicit version predicates.

### Exercise G: Timeout After Decrement

A reservation request deducts stock via `$inc(-1)`; the server committed, yet the ACK was lost. Spring Retry reruns the whole method.

**Task:** state the risk and redesign it.

**Hint:** stock may be deducted twice. Attach a stable reservation/operation ID, guard uniqueness/ledger and stock update inside an appropriate transaction, and check intent state after timeouts instead of resending raw decrements blindly.

## 29. Spring Data MongoDB Write-Path PR Review Checklist

Before merging MongoDB write code, verify:

1. **Is the intent create, replace, or partial update?** Does the chosen method match?
2. **Is `save` called from an incomplete PATCH DTO?** Any risk of erasing/overwriting fields?
3. **Does the entity have `@Version`?** Do all important writers obey versioning?
4. **Does `updateFirst` filter `expectedVersion` when needed?** Incrementing version alone is not CAS.
5. **Is `insert` used for create-only?** Are unique indexes and duplicates handled?
6. **Is `upsert` intentional?** Does the insert branch populate required fields and have unique-index protection?
7. **Does PATCH separate missing/null/value?** `set(null)` differs from `unset`.
8. **Are update fields allowlisted and tenant/permissions checked?**
9. **Do nested/array updates use proper operators?** Never overwrite entire stale objects/lists.
10. **Does entity field mapping match BSON?** Check `@Field`, `@MongoId`, and raw driver paths.
11. **Is `matchedCount` distinguished from `modifiedCount`?**
12. **Are per-item outcomes never guessed from `saveAll`/bulk summaries?**
13. **Are transaction manager/topology and `@Transactional` proxy rules verified?**
14. **Are differences in callbacks/auditing/versioning across repository, template, and bulk understood?**
15. **Could timeouts have committed?** Are operation IDs and reconciliation designed?
16. **Could multi-layer retries cause duplicate writes or regressions?**
17. **Are migrations/schema validation/indexes aligned with current writers?**
18. **Do integration tests inspect real BSON after save/insert/PATCH?**
19. **Are update paths instrumented for matched/modified/conflict/unknown counts and latency?**
20. **Do Redis/Cassandra/Neo4j projections enforce versioning/idempotency to avoid applying stale source updates?**

## 30. Key Takeaways

- **`insert` expresses create-only:** if an ID/unique key exists, it must never silently update.
- **`save` persists mapped entity state, not a diffing PATCH of changed fields.** Use `save` for complete entities under contract and consider OCC.
- **`updateFirst` with `Update` modifies only specified fields**, suited for PATCHes, counters, and single-document conditional transitions.
- **`findAndModify` updates and returns the post-write document atomically**, though zero matches still require classification.
- **`upsert` is only for cases genuinely allowing creation on miss**; never use upsert to mask version conflicts.
- **`@Version` supports optimistic locking on appropriate Spring Data paths**, yet raw drivers and unguarded template queries bypass CAS expectations.
- **`$set: null` and `$unset` differ;** HTTP PATCH must preserve omitted, null, and present field states.
- **Dotted paths, array operators, and atomic increments** are usually far safer than reading stale objects/lists and calling `save`.
- **`saveAll`, bulk ops, and multiple `save` calls are not automatically a transaction.** Configure MongoDB transactions when multi-document atomicity is required.
- **Post-send timeouts do not prove writes aborted.** Operation IDs/idempotency, bounded retries, and reconciliation belong to the write contract.
- **Test on real MongoDB** covering save/insert/update behavior, field preservation, version conflicts, uniqueness, mapping, and transactions—not mocks alone.
