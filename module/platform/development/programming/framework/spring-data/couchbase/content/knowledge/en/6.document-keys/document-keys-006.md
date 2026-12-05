# `@IdPrefix`, `@IdSuffix`, and `@IdAttribute` for Key Assembly in Spring Data Couchbase

## 1. Purpose of the Key-Assembly Annotations

In Couchbase, every document has a **document ID** unique within the **collection** where it is stored. Spring Data Couchbase maps the document ID via the `@Id` property. When an entity does not yet have an ID, the framework can build one from declared attributes using `@GeneratedValue(strategy = GenerationStrategy.USE_ATTRIBUTES)`.

Three annotations serve to assemble identity components:

- **`@IdPrefix`:** places one or more components at the **start** of the document key, typically to classify the entity or establish a namespace.
- **`@IdAttribute`:** selects the **primary attributes** forming the document's identity.
- **`@IdSuffix`:** places one or more components at the **end** of the document key when a suffix is a durable part of identity.

For example, a multi-tenant learning platform has **exactly one current progress record** per `tenantId + learnerId + courseId`. The ID contract can be:

```text
progress::acme::learner-17::course-42::current
│        │     │           │          └─ suffix: stable record variant
│        │     │           └──────────── attribute: courseId
│        │     └──────────────────────── attribute: learnerId
│        └────────────────────────────── attribute: tenantId
└─────────────────────────────────────── prefix: document type
```

When the API already knows `tenantId`, `learnerId`, and `courseId`, the application can compute the exact key to read via KV without running SQL++ just to locate the document ID.

**Important distinction:** these annotations belong to **Spring Data Couchbase**, not JPA's composite-key annotations. They assemble **a single string document ID**; Couchbase does not create multi-column primary keys at the storage layer.

## 2. Activation Requirements: `@Id` and `@GeneratedValue`

To use key-assembly components, the entity must declare an `@Id` field with `@GeneratedValue` from the right package:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.id.GeneratedValue;
import org.springframework.data.couchbase.core.mapping.id.GenerationStrategy;
import org.springframework.data.couchbase.core.mapping.id.IdAttribute;
import org.springframework.data.couchbase.core.mapping.id.IdPrefix;
import org.springframework.data.couchbase.core.mapping.id.IdSuffix;

@Document
public class ExampleDocument {
    @Id
    @GeneratedValue(strategy = GenerationStrategy.USE_ATTRIBUTES,
                    delimiter = "::")
    private String id;

    // @IdPrefix, @IdAttribute, and @IdSuffix fields go here.
}
```

`@GeneratedValue` has two strategies provided by Spring Data Couchbase:

| Strategy | ID source | Relationship with the three annotations |
| --- | --- | --- |
| `USE_ATTRIBUTES` | Concatenates components annotated on the entity | **Strategy used** in this lesson |
| `UNIQUE` | Generates a UUID key | Does not use business fields as composite parts of the ID |

If `strategy` is omitted, the default is **`USE_ATTRIBUTES`**. If `delimiter` is omitted, the default is **a period `.`**. Specify both explicitly in multi-service systems so different services do not accidentally produce two different key formats.

**If `@Id` already has a value, the framework skips automatic key generation.** This supports updating existing entities, but it also means the annotations will not automatically fix an ID already assigned with the wrong convention. Write and read paths must agree on the ID contract from the start.

## 3. Role and Ordering of Each Annotation

### 3.1. `@IdPrefix`: Leading Classification and Namespace

Prefixes typically express **document type** or a stable identity domain:

```text
progress::acme::...
order::acme::...
customer::acme::...
```

Example:

```java
@IdPrefix(order = 0)
private String typePrefix = "progress";
```

The value `progress` is placed ahead of `@IdAttribute` values. When using multiple prefixes, specify distinct `order` values:

```java
@IdPrefix(order = 0)
private String applicationPrefix = "learning";

@IdPrefix(order = 1)
private String typePrefix = "progress";
```

These two fields produce a leading segment like `learning::progress` when `delimiter` is `::`.

According to the Spring Data Couchbase documentation, `order` defaults to **0** and **multiple prefixes without distinct orders can overwrite each other** during string construction. Therefore, never rely on Java field declaration order in place of `order`.

### 3.2. `@IdAttribute`: Attributes Identifying the Document

`@IdAttribute` marks business values or stable identifiers that make up the core of the key:

```java
@IdAttribute(order = 0)
private String tenantId;

@IdAttribute(order = 1)
private String learnerId;

@IdAttribute(order = 2)
private String courseId;
```

In this example, the deliberate order is `tenantId`, then `learnerId`, then `courseId`. This ordering does **not** create a composite index automatically or enable partial-key lookups via KV.

These fields remain meaningful data inside the entity body, allowing the application to filter by tenant, learner, or course when designing SQL++ queries. Using `@IdAttribute` to construct the document ID does not replace choosing indexes for queries.

### 3.3. `@IdSuffix`: Suffix for an Immutable Variant

A suffix is appropriate when the same set of identifying attributes has **distinct document kinds** that the application always knows at read time:

```java
@IdSuffix(order = 0)
private String recordVariant = "current";
```

Key examples:

```text
progress::acme::learner-17::course-42::current
progress::acme::learner-17::course-42::summary
```

Two keys are valid only if the domain genuinely stores **two distinct record types** with a stable rule for each variant. If `current` is a status that transitions to `completed` upon finishing, **do not** use `status` as a suffix. Changing status would force changing the document ID, even though the progress record is still the same entity.

With multiple suffixes, use `order = 0, 1, ...` and clearly document why each belongs to identity.

### 3.4. Ordering Across Groups

When using `USE_ATTRIBUTES`, the assembly contract follows the structure:

```text
(prefixes by order) + (IdAttributes by order) + (suffixes by order)
```

Values are joined with `@GeneratedValue`'s `delimiter`. Each group has its own order sequence; a prefix and an attribute both having `order = 0` does **not** mean they compete for the same slot. What you must avoid is components *within the same group* lacking uniquely defined orders.

| Annotation | Position in key | Example value | Order |
| --- | --- | --- | --- |
| `@IdPrefix(order=0)` | Start | `progress` | First prefix |
| `@IdAttribute(order=0)` | After prefix | `acme` | First attribute |
| `@IdAttribute(order=1)` | After `acme` | `learner-17` | Second attribute |
| `@IdAttribute(order=2)` | After `learner-17` | `course-42` | Third attribute |
| `@IdSuffix(order=0)` | End | `current` | First suffix |

## 4. End-to-End Example: Learning Progress by Tenant and Course

Assume the Spring Data Couchbase module is configured to write `CourseProgressDocument` to the proper bucket, scope, and collection. The entity has the following structure:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.id.GeneratedValue;
import org.springframework.data.couchbase.core.mapping.id.GenerationStrategy;
import org.springframework.data.couchbase.core.mapping.id.IdAttribute;
import org.springframework.data.couchbase.core.mapping.id.IdPrefix;
import org.springframework.data.couchbase.core.mapping.id.IdSuffix;

@Document
public class CourseProgressDocument {

    @Id
    @GeneratedValue(
        strategy = GenerationStrategy.USE_ATTRIBUTES,
        delimiter = "::"
    )
    private String id;

    @IdPrefix(order = 0)
    private String kind = "progress";

    @IdAttribute(order = 0)
    private String tenantId;

    @IdAttribute(order = 1)
    private String learnerId;

    @IdAttribute(order = 2)
    private String courseId;

    @IdSuffix(order = 0)
    private String variant = "current";

    // Separate body fields for querying and reporting.
    private String docType = "progress";
    private int completedPercent;
    private Instant updatedAt;

    @Version
    private Long version;

    protected CourseProgressDocument() {}

    public CourseProgressDocument(String tenantId,
                                  String learnerId,
                                  String courseId) {
        this.tenantId = tenantId;
        this.learnerId = learnerId;
        this.courseId = courseId;
        this.completedPercent = 0;
        this.updatedAt = Instant.now();
    }

    public String getId() {
        return id;
    }
}
```

When saving an entity with `id == null`, an expected ID under the contract above is:

```text
progress::acme::learner-17::course-42::current
```

The entity does not need to concatenate the ID string in its constructor. Spring Data's mapping mechanism handles assembly when generating the ID. However, **confirm the actual output with an integration test on your exact Spring Data Couchbase version** before treating that string as a shared contract across services.

### 4.1. Repository and Document Create/Read Operations

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CourseProgressRepository
    extends CouchbaseRepository<CourseProgressDocument, String> {
}
```

Saving a new entity:

```java
CourseProgressDocument draft =
    new CourseProgressDocument("acme", "learner-17", "course-42");

CourseProgressDocument saved = repository.save(draft);
String actualId = saved.getId();

System.out.println(actualId);
// Expected: progress::acme::learner-17::course-42::current
```

Reading by the exact returned ID:

```java
var result = repository.findById(actualId);
```

This illustrates mapping and retrieving the ID. `repository.save(...)` **should not be inferred to always carry create-only-when-key-absent semantics**. If business logic requires preventing overwrites on initial progress creation, use an existence-checked insert operation.

### 4.2. Read Paths That Have Components Without the ID Yet

An API typically receives `tenantId`, `learnerId`, and `courseId` and wants to read directly by key:

```text
GET /tenants/acme/learners/learner-17/courses/course-42/progress
```

Because `findById` takes **the complete ID**, not an entity to assemble from, the application needs a **consistent key-building contract**. For example, a deterministic builder matching the entity's convention:

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.regex.Pattern;

public final class ProgressKeys {
    private static final Pattern COMPONENT =
        Pattern.compile("[a-z0-9][a-z0-9-]{0,63}");

    private ProgressKeys() {}

    public static String current(String tenantId,
                                 String learnerId,
                                 String courseId) {
        String tenant = component(tenantId);
        String learner = component(learnerId);
        String course = component(courseId);

        String key = "progress::" + tenant + "::" + learner
                   + "::" + course + "::current";

        if (key.getBytes(StandardCharsets.UTF_8).length > 250) {
            throw new IllegalArgumentException(
                "Document ID exceeds 250 bytes");
        }
        return key;
    }

    private static String component(String value) {
        Objects.requireNonNull(value, "key component");
        if (!COMPONENT.matcher(value).matches()) {
            throw new IllegalArgumentException(
                "ID component is unnormalized or invalid");
        }
        return value;
    }
}
```

```java
String authorizedTenantId = "acme"; // Obtained from the authenticated context.
String key = ProgressKeys.current(
    authorizedTenantId, "learner-17", "course-42");

var progress = repository.findById(key);
```

**Risk to control:** if you later change the prefix, suffix, `@IdAttribute` ordering, or delimiter without updating `ProgressKeys`, reads will stop matching writes. Teams should use one shared, tested key contract or one key builder used consistently on both writes and reads. The key returned by `saved.getId()` is the authoritative source for verifying the mapping rule at runtime.

## 5. Are Prefixes and Suffixes Persisted in JSON?

According to the Spring Data Couchbase documentation, prefix/suffix values declared on an entity exist **to generate the ID** and are **not stored in the body merely because they are prefixes/suffixes**.

That is an important distinction:

| Information | In document ID | Needed in body for queries? |
| --- | --- | --- |
| `kind = "progress"` with `@IdPrefix` | Yes, if used in ID generation | Can store a separate `docType` field if type filtering is needed |
| `tenantId` with `@IdAttribute` | Yes | Store the mapped property to filter tenants in SQL++ |
| `learnerId` and `courseId` with `@IdAttribute` | Yes | Keep in body if reporting or indexing is needed |
| `variant = "current"` with `@IdSuffix` | Yes | Store a separate `recordVariant` if querying by variant |
| `id` with `@Id` | Is metadata ID | Not stored as a JSON `id` field in the body by default |

If you need to query:

```sql
SELECT META(p).id AS documentId,
       p.learnerId,
       p.courseId,
       p.completedPercent
FROM `learning`.`academy`.`progress` AS p
WHERE p.tenantId = $tenantId
  AND p.courseId = $courseId;
```

then the filter attributes must be present in the body alongside an appropriate SQL++ index. Having `acme` or `course-42` inside the ID string **does not create an index** on `tenantId` or `courseId`.

After reading an entity back, do not rely on prefix/suffix fields as data persisted by Couchbase either: if you need them as business attributes, declare and store separate fields for them.

## 6. `order` and `delimiter`: Subtle Bugs to Watch For

### 6.1. Omitting `order` on Multiple Fields in the Same Group

Mistake:

```java
@IdPrefix
private String application = "learning";

@IdPrefix
private String docType = "progress";
```

Because `order` defaults to `0`, the framework can overwrite prefix values when multiple fields share the same order. This can cause two document types that needed distinct prefixes to produce keys of the same shape.

Prefer:

```java
@IdPrefix(order = 0)
private String application = "learning";

@IdPrefix(order = 1)
private String docTypePrefix = "progress";
```

Likewise, with multiple `@IdAttribute` or `@IdSuffix` fields, assign explicit orders and verify the output ID rather than trusting source-code field order.

### 6.2. The Default Delimiter Is a Period

If you omit the `delimiter` parameter:

```java
@Id
@GeneratedValue(strategy = GenerationStrategy.USE_ATTRIBUTES)
private String id;
```

assembly uses the default delimiter **`.`**, not `::`. Having just one service use `.` while another builds IDs with `::` is enough to make `findById` fail to find existing documents.

**Changing the delimiter changes the ID contract** and requires a migration plan for existing data. Never change the delimiter as a "style-only" refactor.

### 6.3. Two Component Tuples Producing the Same String

Suppose input data is allowed to contain the delimiter itself:

```text
["acme::school", "learner-17"] -> acme::school::learner-17
["acme", "school::learner-17"] -> acme::school::learner-17
```

Two distinct business ID tuples map to **the exact same document ID**. Adding another `@IdPrefix` cannot fix this if components remain unnormalized.

Controls:

1. Define an allowed character set, ideally from normalized internal identifiers; disallow the delimiter.
2. When free-form data truly must be accepted, encode each component with an **unambiguous mapping shared** across all services.
3. Forbid truncating overly long IDs, because two distinct IDs can collapse to the same string after truncation.
4. Enforce the **250-byte** limit on the full document ID, not just Java character count.
5. Never silently lowercase if business codes are genuinely case-sensitive.

### 6.4. `null`, Empty, or Volatile Components

An unset `@IdAttribute` field can yield an incomplete ID, key-generation errors, or unintended behavior. Do not rely on the framework to validate business semantics automatically; the service should validate **all required components** before saving.

In particular, never put `status`, `updatedAt`, display name, shipping address, or CAS into `@IdAttribute`/`@IdSuffix` if they can change. A key should represent document **identity**, independent of current state.

## 7. Key Rules and Tenant Boundaries

In a multi-tenant system, if multiple tenants share a collection and both have a learner `learner-17`, a key containing only `learnerId + courseId` is insufficient to distinguish documents. `tenantId` must appear in the identity namespace, or data must be separated across collections per your chosen architecture.

Example:

```text
progress::acme::learner-17::course-42::current
progress::globex::learner-17::course-42::current
```

Even though learner and course values match, the two keys differ because the tenants differ.

**This does not grant access rights.** The tenant in the key must come from the authenticated/authorized context; never trust an arbitrary client-supplied tenant ID without verification. If a user belonging to tenant `acme` guesses a `globex` key, the service layer must still block unauthorized access.

In addition to the namespace in the key string, Couchbase has a real namespace: **bucket → scope → collection**. Document ID uniqueness is scoped to the collection. Two collections can hold the same key as two completely separate documents; repository/`CouchbaseTemplate` configuration must target the exact collection to read or write. A prefix in the ID does not switch collections automatically.

## 8. Concurrent Creation: Assembling the Same ID Is Not Enough

Suppose two requests concurrently create progress for the same `acme + learner-17 + course-42`. `@GeneratedValue(USE_ATTRIBUTES)` can produce **the same ID** for both. That is right for identity, yet you still need write rules to prevent overwrites:

```mermaid
flowchart TD
    A["Two requests with same tenant + learner + course"] --> B["Produce the same document ID"]
    B --> C{"Create only when key does not exist?"}
    C -->|Yes| D["KV insert-if-absent"]
    D --> E["One request succeeds"]
    D --> F["Other request: DocumentExistsException"]
    C -->|No| G["Update per business policy"]
    G --> H["Use CAS/@Version if lost updates must be prevented"]
```

To express create-only semantics clearly, the Couchbase Java SDK provides `Collection.insert(key, body)`:

```java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public void insertNewProgress(Collection collection, String key,
                              String tenantId, String learnerId,
                              String courseId) {
    JsonObject body = JsonObject.create()
        .put("docType", "progress")
        .put("tenantId", tenantId)
        .put("learnerId", learnerId)
        .put("courseId", courseId)
        .put("completedPercent", 0);

    try {
        collection.insert(key, body);
    } catch (DocumentExistsException exception) {
        throw new IllegalStateException(
            "Progress already exists", exception);
    }
}
```

This is a **standalone SDK example**. When using Spring Data mapping for the same entity, ensure the body/metadata remain compatible with how the repository reads documents; do not assume minimal JSON written via the SDK always deserializes into a full Spring Data entity.

Do not treat `existsById(key)` → `save(entity)` as a duplicate-creation guard: two requests can both observe absence at the same time. Nor should you infer that `save` always has *insert-if-absent* semantics across every entity state.

- For **create** operations, use an existence-checked insert and handle the already-exists case.
- For **update** operations, define an update policy; `@Version`/CAS detects concurrent modifications when used on the proper mapping path.
- For **retries** after timeouts, identify the same request via an idempotency key or saved state to avoid repeating business effects; a matching document key alone does not prove two requests are identical.
- With **TTL**, a document can expire and the same key can be created again; uniqueness at write time does not mean the key never existed historically.

## 9. SQL++ Queries Do Not Replace the Document Key Contract

A key like `progress::acme::learner-17::course-42::current` accesses **one document when all components are known**, but it does not create a KV command to list all progress records for a course.

For example, to fetch learners who have not completed `course-42`:

```sql
-- Bucket/scope/collection used for illustration.
CREATE INDEX ix_progress_tenant_course_completed
ON `learning`.`academy`.`progress`(
    tenantId, courseId, completedPercent
);
```

```sql
SELECT META(p).id AS documentId,
       p.learnerId,
       p.completedPercent
FROM `learning`.`academy`.`progress` AS p
WHERE p.tenantId = $tenantId
  AND p.courseId = $courseId
  AND p.completedPercent < 100;
```

In this example, `tenantId`, `courseId`, and `completedPercent` must be present in the body. Parameters must be bound via the query API. Check the `EXPLAIN` plan, index, and consistency level suited to the business flow; indexed SQL++ queries behave differently from direct KV reads by ID.

When assembling keys with `@IdAttribute`, **do not confuse `order` with index column order**. `@IdAttribute(order = 0)` only governs the order within the ID string; field order in an index must reflect actual query patterns.

Whether using `CouchbaseRepository`, `CouchbaseTemplate`, or `ReactiveCouchbaseRepository`, the same document must follow one ID convention. With reactive APIs that can retry/resubscribe, ID components must be fixed before creating the document; never generate new random components on each re-execution.

## 10. Migration When Changing Prefix, Suffix, or Attribute Order

Changing any of the following creates a **new ID** for the same input data:

- Changing `kind` from `progress` to `course-progress`.
- Adding `applicationPrefix` or `@IdSuffix`.
- Reordering `tenantId`, `learnerId`, and `courseId`.
- Switching `delimiter` from `.` to `::`.
- Changing casing rules or component encoding.

Spring Data Couchbase does not automatically rename old documents when you merely edit annotations in source code. A migration plan should include:

1. Defining the new ID format and adding regression tests.
2. Providing a way to read legacy data during the transition window if live data already exists.
3. Copying/migrating documents to the new keys and verifying TTL, body, CAS, links, or IDs stored elsewhere.
4. Coordinating active writers so two independent copies are not updated concurrently.
5. Cleaning up old documents only after verifying read paths, caches, events, and retry handling.

If only the body schema changes, consider a `schemaVersion` field instead of changing the document key; the identity namespace should outlive routine JSON structural changes.

## 11. Testing the Key-Assembly Contract

Maintain **unit tests for input normalization and expected key calculation** and **integration tests with your actual Spring Data Couchbase version** to verify the ID generated by the framework.

| Test | Expected result |
| --- | --- |
| New entity, empty `@Id`, all attributes present | Builds key matching prefix → attributes → suffix structure |
| Entity already has `@Id` | Does not regenerate ID |
| Two tenants with the same learner/course | Distinct keys |
| Same tenant/learner/course tuple | Deterministic, reproducible key |
| Changing `@IdAttribute(order=1)` to `order=2` | Test catches deviation from the old contract |
| Multiple prefixes/suffixes with default order | Configuration flagged by test or wrong output caught |
| Input containing `::` | Rejected by validation or safely encoded |
| Empty, null, or overly long input | Rejected before write |
| Changing `completedPercent` | Does not change the document ID |
| Two concurrent `insert` calls on the same key | One succeeds, the other reports key already exists |
| Reading back from the right collection | `findById` finds the document by key |
| Reading from a different collection even with matching key | Does not assume it is the same document |

Java/JUnit test idea example:

```java
import static org.junit.jupiter.api.Assertions.*;

String expected = ProgressKeys.current(
    "acme", "learner-17", "course-42");

assertEquals(
    "progress::acme::learner-17::course-42::current",
    expected);

String otherTenant = ProgressKeys.current(
    "globex", "learner-17", "course-42");

assertNotEquals(expected, otherTenant);

// Integration test: saved.getId() must match expected
// after the repository saves the entity with @GeneratedValue.
```

The first two assertions only test the manual key-building helper; they **do not confirm that the framework itself generates the right key**. Only an assertion comparing `saved.getId()` to `expected` in an integration test catches drift between Spring Data's ID generation and the application's read contract.

### Practice Exercise

An inventory platform has a `StockBalance` document: each tenant has multiple warehouses; each warehouse has exactly one current balance per SKU. The system also stores monthly balance snapshots.

**Tasks:**

1. Propose a key structure for **the current balance**.
2. Propose a key structure for **monthly snapshots**; specify which parts act as prefix, `@IdAttribute`, and suffix.
3. Explain why `quantity`, `updatedAt`, and CAS should not be put into the key.
4. Identify a query that requires SQL++ instead of KV.

**Hint:** the current balance can use `balance::<tenant>::<warehouseId>::<sku>::current`; monthly snapshots can use `balance::<tenant>::<warehouseId>::<sku>::<yyyymm>` when the month is an immutable identity component. You can place `@IdPrefix(order = 0)` on a field valued `"balance"` as in the earlier example, `@IdAttribute` on tenant/warehouse/SKU, `@IdSuffix` on variant or closing period, and `delimiter = "::"`. A query to "list all SKUs below threshold at a warehouse" needs attributes in the body and a corresponding SQL++ index; prefixes alone do not provide wildcard KV scans.

## 12. Pre-Deployment Checklist

1. Are `@GeneratedValue`, `@IdPrefix`, `@IdAttribute`, and `@IdSuffix` imported from the right Spring Data Couchbase package?
2. Is `@Id` a single document ID field with `USE_ATTRIBUTES` explicitly configured?
3. Are prefix, attributes, and suffix chosen from **immutable components**?
4. Does every multi-field group have explicit, non-overlapping `order` values?
5. Is `delimiter` locked into a contract and identical across all services?
6. Are key components validated or encoded to prevent delimiter ambiguity?
7. Does the total ID fit within the **250-byte UTF-8** limit?
8. Have you distinguished ID-building prefixes/suffixes from fields that must be stored for querying?
9. Is the tenant in the key authorization-checked and the collection configuration verified?
10. Does the create flow enforce non-overwriting write semantics and retry/idempotency handling?
11. Does the update flow use CAS/`@Version` where lost updates must be avoided?
12. Are SQL++ indexes designed separately for filtering, pagination, and reporting?
13. Is there an integration test comparing framework-generated keys with expected read-path keys?
14. Is there a migration plan if prefix, suffix, order, or delimiter must change on live data?

## References

- [Spring Data Couchbase Reference — Auto generating keys](https://docs.spring.io/spring-data/couchbase/reference/couchbase/autokeygeneration.html): rules for `@GeneratedValue`, `@IdPrefix`, `@IdSuffix`, `@IdAttribute`, `order`, and `delimiter`.
- [Spring Data Couchbase Javadoc — IdPrefix](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/mapping/id/IdPrefix.html): role and `order` attribute.
- [Spring Data Couchbase Javadoc — IdAttribute](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/mapping/id/IdAttribute.html): primary key-identifying attributes.
- [Spring Data Couchbase Javadoc — IdSuffix](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/mapping/id/IdSuffix.html): suffix role and `order` attribute.

## Conclusion

In Spring Data Couchbase, **`@IdPrefix`**, **`@IdAttribute`**, and **`@IdSuffix`** declare a document ID structure composed of prefixes, primary identifying components, and suffixes when paired with `@GeneratedValue(strategy = USE_ATTRIBUTES)`. An effective design requires **explicit `order` values**, a consistent delimiter, immutable key components, and collision-safe normalization. While the framework assists with string assembly, the application remains responsible for tenant namespaces, authorization, safe creation, CAS, TTL, idempotency, and SQL++ queries with appropriate indexes. A key contract tested end-to-end across writes and reads ensures repositories, templates, and reactive APIs consistently locate the exact same document.
