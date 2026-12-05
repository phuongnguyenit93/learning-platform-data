# Component Ordering, Delimiters, and Key Stability in Spring Data Couchbase

## 1. Why Can the Same Data Produce Two Different Document Keys?

In Couchbase, a **document key (document ID)** is a document's unique identifier **within a collection**. KV operations such as read, insert, replace, and delete use the exact ID to locate the document. In Spring Data Couchbase, the property annotated with `@Id` maps to this ID; `CouchbaseRepository.findById(id)` reads by a known ID.

A multi-tenant training management application needs to store **one current progress record** per learner–course pair. When the API is called, the system has:

```text
tenantId  = acme
learnerId = learner-17
courseId  = course-42
```

From the same three values, two services might construct two strings:

```text
progress::acme::learner-17::course-42
acme::progress::course-42::learner-17
```

They represent the same entity in business terms, yet they are **two completely different IDs** to Couchbase. A service that writes using the first pattern and reads using the second will get a not-found result even though the document exists. Likewise, merely changing `::` to `.` produces a different ID.

Therefore, key design must be a **stable identity contract** covering component ordering, delimiters, normalization rules, uniqueness scope, and future change policies.

After this lesson, you will be able to:

- Choose and document the ordering of document type, tenant, and business IDs.
- Identify collision bugs caused by inconsistent concatenation or normalization.
- Implement a deterministic key builder with length limits and input validation.
- Use `@Id` and Spring Data Couchbase's `@GeneratedValue(USE_ATTRIBUTES)` consistently with your read/write contract.
- Distinguish ID stability from CAS, TTL, transactions, and SQL++ queries.

## 2. Component Ordering: Defining a Single Grammar

### 2.1. What Does a Key Typically Contain?

A clear pattern for a collection storing multiple document types across multiple tenants:

```text
<entity-type>::<tenant-id>::<stable-id>
```

Examples:

```text
customer::acme::c-100
order::acme::8f242056-8b1d-498b-a20a-215b5fe2fa66
course-progress::acme::learner-17::course-42
cart::acme::c-100
```

Each component plays a distinct role:

| Component | Role | Requirement |
| --- | --- | --- |
| `entity-type` | Distinguishes customer, order, cart, progress | Fixed catalog in the application |
| `tenant-id` | Isolates tenant identity scope in a shared collection | Normalized internal value, authorization-checked |
| `stable-id` | Identifies the specific entity or immutable combination | Does not change over the identity lifecycle |
| `::` | Delimiter making structure recognizable | Must not be ambiguous with component data |

You can use `<tenant>::<type>::<id>` instead of `<type>::<tenant>::<id>`, as long as **every create, read, delete, and reference path** agrees. Neither order is automatically faster simply because Couchbase sees a shared prefix.

### 2.2. Why Is Changing the Order Changing Identity?

Compare:

```text
course-progress::acme::learner-17::course-42
course-progress::acme::course-42::learner-17
```

Although both keys carry the same set of values, Couchbase does not understand the meaning of `learnerId` or `courseId` inside the string. To KV, they are two distinct keys. Consequently:

1. Never reorder components casually when refactoring a Java class.
2. Never let services assemble IDs with differing conventions.
3. Never assume source-code field declaration order defines key assembly order.
4. Once a key is in use in live data, changing its structure requires a migration plan.

```mermaid
flowchart TD
    A["API receives tenantId, learnerId, courseId"] --> B["Normalize and validate inputs"]
    B --> C["Build key in published order"]
    C --> D["course-progress::tenant::learner::course"]
    D --> E{"Access pattern?"}
    E -->|Full ID known| F["KV: findById/get"]
    E -->|Filter or list| G["SQL++ + index"]
    F --> H["Document in the right collection"]
    G --> H
```

### 2.3. Ordering in the ID Is Not Ordering in an Index

The string `course-progress::acme::learner-17::course-42` does **not** create an index for all progress records of `learner-17`. Couchbase KV looks up by **exact full key** and does not offer wildcard KV APIs like `course-progress::acme::learner-17::*`.

To filter by tenant, learner, or creation date, store those fields in the JSON body and create a **SQL++ index** matching the query pattern. Field ordering in an index is a separate decision driven by filter predicates, sorting, and query execution plans.

## 3. Delimiters: Readable Yet Unambiguous

Common delimiters are `::`, `:`, `|`, `/`, or `.`. With Spring Data Couchbase, `@GeneratedValue`'s `delimiter` parameter sets the separator when assembling attribute-based keys; if omitted, **the default is a period `.`**.

For example, the same components produce:

```text
delimiter = "::"  -> progress::acme::learner-17::course-42
delimiter = "."   -> progress.acme.learner-17.course-42
```

These are two completely different IDs. The chosen delimiter must be **documented in the ID contract** and kept consistent across the key-building service, entity mapping, repository readers, background jobs, caches, and event payloads.

### 3.1. Collisions When Components Contain the Delimiter

If the system allows `::` inside dynamic components, two distinct tuples can produce the exact same key:

```text
["progress", "acme::school", "learner-17"]
    -> progress::acme::school::learner-17

["progress", "acme", "school::learner-17"]
    -> progress::acme::school::learner-17
```

This is a **component-encoding collision**, unrelated to random UUID collision probability. Adding a document-type prefix does not solve it if components can still contain the delimiter.

Three common approaches:

| Approach | How it works | When it fits |
| --- | --- | --- |
| **Restrict character set** | Allow only internal IDs of letters, digits, `-`, `_`; reject `:` | Suits `tenantId`/UUIDs/internal codes |
| **Encode each component** | URL-safe Base64 of UTF-8 or one-to-one encoding under a fixed rule | When source IDs contain Unicode or delimiters |
| **Length-prefixed format** | E.g., `4:acme`, `10:learner-17` with an explicit decoder | When arbitrary data must be supported and self-delimited |

Even simple concatenation like `a + b + c` **with no delimiter** can collide: `["ab", "c"]` and `["a", "bc"]` both yield `abc`. Switching to a different delimiter character only works when that character is **forbidden or escaped** in every component.

### 3.2. Normalization Must Preserve Uniqueness

Decide upfront:

- Are `ACME` and `acme` the same tenant?
- Do `SKU-1` and `sku-1` mean the same thing?
- Is leading/trailing whitespace on IDs accepted?
- Is Unicode normalized with NFC/NFKC, and how does that policy affect data?
- Should emails or phone numbers be permitted inside IDs?

If business codes are case-sensitive, automatically lowercasing them can cause **collisions**. If they are business-equivalent, apply **one canonical normalization step** before both writes and reads. Never "sanitize" a key by deleting invalid characters: doing so can turn `a-b` and `ab` into the same value.

For personal data such as emails and phone numbers, prefer a **surrogate identifier** in the key and store searchable attributes in the body. Document IDs frequently appear in URLs, logs, and operational tools.

### 3.3. The 250-Byte Document ID Limit

Couchbase caps document IDs at **250 bytes**, not 250 Unicode characters. A Java string with multi-byte characters can exceed the limit even when it looks short.

Check the full key in UTF-8:

```java
import java.nio.charset.StandardCharsets;

String key = "progress::acme::learner-17::course-42";
int bytes = key.getBytes(StandardCharsets.UTF_8).length;
if (bytes > 250) {
    throw new IllegalArgumentException("Document ID exceeds 250 bytes");
}
```

**Never truncate** long keys to fit the limit: two distinct keys can become identical after truncation. Bound inputs or choose short, stable identifiers; if using a digest, establish its length and collision-risk controls properly.

## 4. Key Stability Across the Document Lifecycle

A document key should be tied to **entity identity**, not to status or volatile details. For an order system:

```text
Prefer:
order::acme::8f242056-8b1d-498b-a20a-215b5fe2fa66

Avoid:
order::acme::pending::2026-11-25::8f242056-8b1d-498b-a20a-215b5fe2fa66
```

A `pending` status can transition to `paid`, `shipped`, or `cancelled`. If status lives in the key, every state transition changes the identifier, forcing the application to move the document or fix stale references.

| Component | Put in ID? | Reason |
| --- | --- | --- |
| UUID issued once for an order | Usually yes | Immutable, decoupled from business fields |
| Immutable tenant ID in shared-collection multi-tenancy | Possible | Separates uniqueness scope |
| Learner ID and course ID for **one current progress per pair** | Possible | Durable combination identifying one document |
| Email / display name | Usually no | Mutable and contains personal data |
| `status`, `updatedAt` | No | Changes frequently |
| CAS / `@Version` | No | Changes after every write |
| TTL duration | No | Retention policies can change |
| Calendar date | Only when it is an **immutable part of identity** | E.g., a fixed-period closing snapshot |

Note: using `tenantId`, `warehouseId`, or `courseId` in a key is only safe if those values are truly immutable in your model. If a document can **move between tenants or change `courseId` while remaining the same entity**, consider a surrogate ID instead of embedding those attributes.

### 4.1. Fixed ID, Changing Content: What Do CAS and TTL Handle?

- **CAS / `@Version`:** detects conflicts when two writers update the same document concurrently; it does not create a new ID.
- **TTL:** determines when a document expires. Once expired or deleted, **the same ID can be created again**; key stability does not mean "has existed forever."
- **Transactions:** useful when coordinating changes across multiple documents or between a main document and a reservation document, though the key itself does not create a transaction.
- **Authorization:** never rely on a tenant string appearing in the key to grant access; always verify permissions from the caller's security context.

### 4.2. Why Is Changing an ID Expensive?

Couchbase has no automatic "rename document ID" operation triggered merely because Java updates an `@Id` field. Changing an ID usually equates to **writing a document under the new ID** and managing deletion/cleanup of the old document.

Affected dependencies can include references in other documents, caches, asynchronous events, idempotency records, TTLs, legacy read paths, and concurrent write requests. Thus, a seemingly minor change to a delimiter or component order can turn into a **data migration**.

## 5. Spring Data Couchbase in Practice: Ordering in `@GeneratedValue`

Spring Data Couchbase supports `@GeneratedValue` together with `@IdPrefix`, `@IdAttribute`, and `@IdSuffix` when using `GenerationStrategy.USE_ATTRIBUTES`.

Example progress document:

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
        delimiter = "::")
    private String id;

    @IdPrefix(order = 0)
    private String kind = "course-progress";

    @IdAttribute(order = 0)
    private String tenantId;

    @IdAttribute(order = 1)
    private String learnerId;

    @IdAttribute(order = 2)
    private String courseId;

    @IdSuffix(order = 0)
    private String recordVariant = "current";

    private String docType = "course-progress";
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
        this.updatedAt = Instant.now();
    }

    public String getId() {
        return id;
    }
}
```

With `tenantId = "acme"`, `learnerId = "learner-17"`, `courseId = "course-42"`, and an empty ID on creation, the **expected** key structure is:

```text
course-progress::acme::learner-17::course-42::current
```

Key takeaways:

1. `@IdPrefix` forms the leading part, `@IdAttribute` forms the primary identifier, and `@IdSuffix` appends the trailing part.
2. `order` sorts **within each annotation group**; with multiple fields in the same group, assign explicit, distinct orders.
3. `delimiter = "::"` must match the rule services use for reading.
4. If `@Id` already has a value, automatic generation is skipped; annotations do not rewrite an existing ID.
5. Prefixes/suffixes used for ID generation should not be assumed to persist as JSON fields. If you need to query by document type or variant, map dedicated body fields.
6. Test against your **deployed Spring Data Couchbase version** to verify exact output and mapping metadata.

> Here `@GeneratedValue` must be imported from `org.springframework.data.couchbase.core.mapping.id`. Do not confuse it with JPA's `jakarta.persistence.GeneratedValue`; those key-generation mechanisms have different contracts.

### 5.1. Wrong `order`

Suppose these two annotations have an ordering different from the contract:

```java
@IdAttribute(order = 0)
private String courseId;

@IdAttribute(order = 1)
private String learnerId;
```

The generated document ID swaps `courseId` and `learnerId`. Legacy data written under the previous ordering still sits under the old keys; the framework does not automatically update existing documents.

**Never rely on field declaration order** in place of `order`. In particular, when multiple `@IdPrefix` fields share the default `order = 0`, assembly may not preserve every prefix as intended; declare `order` explicitly and check the output.

### 5.2. Wrong Delimiter

Suppose the entity uses:

```java
@GeneratedValue(strategy = GenerationStrategy.USE_ATTRIBUTES)
```

The default delimiter is `.`. Meanwhile, the reading service manually builds `course-progress::acme::...`. As a result, `findById` misses because the two IDs differ. Consequently, with existing data, changing the delimiter requires a migration just like changing the ID format.

## 6. A Deterministic KeyFactory for Every Access Path

Even when using annotations to auto-generate IDs on write, code reading via `findById` usually only receives the components from an API. A **shared key builder** helps:

- Express the ID contract explicitly.
- Validate inputs before creating or querying.
- Apply the exact same rule across repositories, templates, jobs, and events.
- Test quickly whenever ordering or delimiters are checked.

Example restricting components to lowercase ASCII letters, digits, `-`, and `_`, completely excluding `:` so `::` can never appear inside dynamic components:

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.regex.Pattern;

public final class ProgressKeys {
    private static final Pattern PART =
            Pattern.compile("[a-z0-9][a-z0-9_-]{0,63}");
    private static final int MAX_KEY_BYTES = 250;

    private ProgressKeys() {}

    public static String current(String tenantId,
                                 String learnerId,
                                 String courseId) {
        String tenant = validated(tenantId, "tenantId");
        String learner = validated(learnerId, "learnerId");
        String course = validated(courseId, "courseId");

        String key = "course-progress::" + tenant
                + "::" + learner + "::" + course + "::current";

        int bytes = key.getBytes(StandardCharsets.UTF_8).length;
        if (bytes > MAX_KEY_BYTES) {
            throw new IllegalArgumentException(
                    "Document key exceeds 250 bytes");
        }
        return key;
    }

    private static String validated(String value, String field) {
        Objects.requireNonNull(value, field);
        if (!PART.matcher(value).matches()) {
            throw new IllegalArgumentException(
                    field + " is unnormalized or invalid");
        }
        return value;
    }
}
```

This function is **pure**: given the same valid inputs, it always returns the exact same ID. It uses no `Instant.now()`, `UUID.randomUUID()`, or global state.

Example:

```java
String key = ProgressKeys.current(
        "acme", "learner-17", "course-42");

// course-progress::acme::learner-17::course-42::current
```

**Design note:** regexes only fit when the application defines internal IDs using that exact character set. If `learnerId` or `courseId` can contain Unicode or special characters, apply a **one-to-one** encoding/escaping under an explicit contract. Never replace validation by stripping characters outside the regex, as doing so can make two distinct IDs collide.

### 6.1. Repository Using the Complete Key

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CourseProgressRepository
        extends CouchbaseRepository<CourseProgressDocument, String> {
}
```

```java
import java.util.Optional;

public final class ProgressReader {
    private final CourseProgressRepository repository;

    public ProgressReader(CourseProgressRepository repository) {
        this.repository = repository;
    }

    public Optional<CourseProgressDocument> findCurrent(
            String authorizedTenantId,
            String learnerId,
            String courseId) {
        String key = ProgressKeys.current(
                authorizedTenantId, learnerId, courseId);
        return repository.findById(key);
    }
}
```

In the example, `authorizedTenantId` comes from the authenticated and authorized context. When reading via `CouchbaseTemplate` or the KV Java SDK, you must likewise use **the exact key** and **the exact collection**.

### 6.2. Aligning Framework Generation with Service Reads

If one service builds IDs with `@GeneratedValue(USE_ATTRIBUTES)` while another calls `ProgressKeys.current(...)`, you need an **integration test** verifying that both produce **the exact same string** for identical inputs. A theoretically matching helper is not enough to prove the deployed framework version generates the same output.

For applications spanning multiple teams and programming languages, consider publishing the key grammar as a versioned contract with test vectors. Do not force teams to copy Java code; the requirement is **same inputs → same byte string**.

## 7. Concurrent Writes, Retries, and Uniqueness

The same key can appear for two different reasons:

- **The same entity** is being created again due to a retry or two concurrent requests.
- **Two different entities** collide due to a missing tenant, swapped ordering, broken normalization, or ID truncation.

To create a new document without overwriting an existing one, the Couchbase Java SDK provides `Collection.insert(key, body)`. If the key already exists in the collection, the operation throws `DocumentExistsException`.

```java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public void insertNewProgress(
        Collection collection,
        String authorizedTenantId,
        String learnerId,
        String courseId) {
    String key = ProgressKeys.current(
            authorizedTenantId, learnerId, courseId);

    JsonObject body = JsonObject.create()
            .put("docType", "course-progress")
            .put("tenantId", authorizedTenantId)
            .put("learnerId", learnerId)
            .put("courseId", courseId)
            .put("completedPercent", 0);

    try {
        collection.insert(key, body);
    } catch (DocumentExistsException ex) {
        throw new IllegalStateException(
                "Progress already exists", ex);
    }
}
```

This SDK snippet is a **standalone** illustration of create-only semantics. When mixing direct SDK calls with Spring Data mapping, keep body and metadata compatible with the entity read by the repository. Do not assume a minimal JSON payload is automatically compatible with every Spring Data configuration.

`insert` guards against an already-existing key; it does not by itself prove two requests have the same payload or business intent. Safe retries require an idempotency key or comparing against the recorded request.

**Do not** use `existsById(key)` followed by `save(document)` to guard against duplicate creation under concurrency: two threads can both observe absence before either writes. When updating an existing document, use CAS/`@Version` and conflict handling if overwrites must be prevented.

### 7.1. What Happens If a Key Contains a Random UUID?

For entities such as a new course enrollment, a UUID is a sensible choice. However, the UUID must be issued **once per entity** and preserved across retries. Generating a fresh UUID each time a webhook/request is reprocessed can create two documents with different keys for the same business event.

```text
First attempt: order::acme::uuid-A
Retry:         order::acme::uuid-B   <- risks creating a second order
```

Use a stable business ID, an idempotency key, or a `requestId → UUID` mapping to preserve identity; never put a "retry timestamp" into the key.

## 8. SQL++ and Indexes: Key Ordering Does Not Replace Queries

Suppose you need to display all progress records for `course-42` in tenant `acme` that have completion below 100%. The key pattern is `course-progress::<tenant>::<learner>::<course>::current`, yet the API **does not know each document's `learnerId`**, so it cannot call `findById` for the list.

Design queries and indexes separately from the key contract:

```sql
-- The bucket/scope/collection below are examples only.
CREATE INDEX ix_progress_tenant_course_percent
ON `learning`.`academy`.`progress`(
    tenantId, courseId, completedPercent
);
```

```sql
SELECT META(p).id AS documentId,
       p.learnerId,
       p.courseId,
       p.completedPercent
FROM `learning`.`academy`.`progress` AS p
WHERE p.tenantId = $tenantId
  AND p.courseId = $courseId
  AND p.completedPercent < 100;
```

`$tenantId` and `$courseId` are **bound as parameters**, never concatenated from user input into SQL++. Attributes `tenantId`, `courseId`, and `completedPercent` must exist in the JSON body. When analyzing performance, inspect `EXPLAIN`, selectivity, and query consistency under realistic workloads.

A shared prefix `course-progress::acme::` does not ensure documents are co-located on the same partition; Couchbase distributes keys via hashing. You cannot infer physical storage order or SQL++ `ORDER BY` results from document key component order.

For reading a single just-written document when the ID is known, KV access is usually simpler than an indexed query. When SQL++ must see changes immediately, pick a scan consistency level matched to requirements and operational cost.

## 9. Migration When Changing Order, Delimiter, or Namespace

Suppose version 1 used:

```text
v1: progress.acme.learner-17.course-42
```

Later the team wants to switch to:

```text
v2: course-progress::acme::learner-17::course-42::current
```

Data already stored under v1 **does not automatically move to v2 IDs** when you edit annotations or helpers. A careful migration process:

1. **Publish the v2 contract** (type, order, delimiter, normalization, byte encoding) along with test vectors.
2. **Establish a write cutover** or coordinated dual-write mechanism; avoid two independent sources of truth diverging.
3. **Read old data and write under the new keys**, preserving required business fields; handle TTL, CAS, and links to other documents.
4. **Switch read paths**, optionally supporting temporary v1 fallback reads when compatibility is needed.
5. **Monitor outcomes**: migrated document count, ID conflicts, read errors, events, and caches referencing old keys.
6. **Remove old keys** only after verifying data, writer synchronization, and completeness of references.

If ID changes span multiple documents, consider transactions or a compensation and recovery workflow. Never simply change `@Id` on an existing entity, call `save`, and assume all references update automatically.

**Versioning principle:** if only the JSON body structure changes, use a `schemaVersion` field instead of changing the key. Only change the key convention when you genuinely need to change identity or namespaces.

## 10. Testing the Key Contract

Cases to test before deployment:

| Case | Expectation |
| --- | --- |
| Same `tenantId, learnerId, courseId` tuple | Same key across every call |
| Swapped `learnerId` and `courseId` | Different key; test catches unintended structural changes |
| Different tenant, same learner/course | Different key in a shared collection |
| Different entity type, same code | Different key thanks to prefix |
| Input containing `::` or disallowed characters | Rejected or encoded one-to-one |
| Empty/`null` input | Rejected |
| String exceeding byte limit | Rejected, never truncated |
| New entity with `@GeneratedValue` | Framework generates the exact expected key |
| Entity already has `@Id` | Does not automatically change key on update |
| Two `insert` calls with the same key | One succeeds, the other reports already exists |
| Updating `completedPercent` | ID remains unchanged |
| Reading via repository in a different collection | Does not treat the same ID as the same document |
| Querying by course | Backed by an appropriate index; does not rely on KV wildcards |

Unit test example for the helper:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ProgressKeysTest {
    @Test
    void keyUsesStableOrderAndDelimiter() {
        String actual = ProgressKeys.current(
                "acme", "learner-17", "course-42");

        assertEquals(
                "course-progress::acme::learner-17::course-42::current",
                actual);
        assertEquals(actual, ProgressKeys.current(
                "acme", "learner-17", "course-42"));
    }

    @Test
    void keyRejectsAmbiguousParts() {
        assertThrows(IllegalArgumentException.class,
                () -> ProgressKeys.current(
                        "acme::school", "learner-17", "course-42"));
    }

    @Test
    void tenantChangesKey() {
        assertNotEquals(
                ProgressKeys.current("acme", "learner-17", "course-42"),
                ProgressKeys.current("globex", "learner-17", "course-42"));
    }
}
```

The unit tests above only verify **the helper**; to confirm `@GeneratedValue(USE_ATTRIBUTES)` produces the exact same ID, write an integration test that saves the entity to Couchbase via the repository and compares `saved.getId()` with `ProgressKeys.current(...)`. Also verify reading by that ID against the configured collection.

## 11. Case Study Exercise: Term Grade Reports

An education platform stores `GradeReport` per learner, course, and academic term. Each learner has only **one finalized grade report** per `tenantId + learnerId + courseId + termId`. Scores may be adjusted and term display names may change, but the internal `termId` is immutable.

**Tasks:**

1. Propose the component ordering and delimiter for the document key.
2. Identify which fields belong in identity and which belong only in the body.
3. Explain what happens if `termId` is moved from last position to first position.
4. Propose how to look up all grade reports for a learner in a given academic year.
5. Explain how to handle two services creating the finalized grade report for the same tuple concurrently.

**Design suggestion:**

```text
grade-report::<tenantId>::<learnerId>::<courseId>::<termId>
```

Keep `score`, `grade`, `displayTermName`, and `updatedAt` in the body; do not put them in the key because they can change. With `@GeneratedValue(USE_ATTRIBUTES)`, place `@IdPrefix(order=0)` on `grade-report`, followed by `@IdAttribute(order=0..3)` in tenant, learner, course, term order and `delimiter="::"`.

Reordering `termId` changes the keys of all stored records; editing annotations alone will not migrate them. To find all grade reports in an academic year, store `year` or the required classification field in the body and use SQL++ with a suitable index. When two services create the same report concurrently, `insert-if-absent` prevents overwrites and the application must handle key conflicts or retries per business rules.

## 12. Pre-Production Design Checklist

1. Have you defined the **uniqueness scope** by collection, tenant, and entity type?
2. Have you written a fixed-order **key grammar**, such as `kind::tenant::stable-id`?
3. Have you specified the delimiter and policy forbidding/escaping it inside each component?
4. Do identical inputs produce the exact same **byte string** across all services and retries?
5. Are all components immutable over the entity lifecycle, free of status/time/CAS?
6. Have you avoided personal data, secrets, and mutable display names in keys?
7. Do you enforce the **250-byte UTF-8 limit**, rejecting oversized IDs rather than truncating?
8. Are explicit `order` values set on `@IdAttribute`/prefix/suffix annotations with the right `delimiter`?
9. Have you verified Spring Data auto-generated keys match the read-side key helper?
10. Do repositories, `CouchbaseTemplate`, and KV SDK calls target the same bucket/scope/collection?
11. Did you choose `insert` semantics for creates and CAS/`@Version` for updates where needed?
12. Are retries/idempotency handled so duplicate business records are not created?
13. Do filtering/listing needs have body fields and matching SQL++ indexes?
14. Is there a clear migration plan if order, prefix, suffix, delimiter, or canonicalization must change?

## References

- [Spring Data Couchbase Reference — Auto generating keys](https://docs.spring.io/spring-data/couchbase/reference/couchbase/autokeygeneration.html): `USE_ATTRIBUTES` strategy and using `@IdPrefix`, `@IdAttribute`, `@IdSuffix`, `order`, and `delimiter`.
- [Spring Data Couchbase Javadoc — GeneratedValue](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/id/GeneratedValue.html): declaring `strategy` and `delimiter`.
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): KV operations by document key, including `insert`, `get`, and CAS.

## Conclusion

In Spring Data Couchbase, **component ordering**, **delimiters**, and **key stability** must be designed as one unified identity contract. Even a minor change in ordering, delimiter, or normalization produces a brand-new document ID, causing writes and reads to diverge and forcing a data migration. Use immutable components, test for collisions and byte limits, configure `@GeneratedValue(USE_ATTRIBUTES)`/`order`/`delimiter` consistently or adopt a deterministic `KeyFactory`, and keep KV access separate from SQL++/indexes while explicitly addressing concurrency, CAS, TTL, idempotency, and tenant authorization.
