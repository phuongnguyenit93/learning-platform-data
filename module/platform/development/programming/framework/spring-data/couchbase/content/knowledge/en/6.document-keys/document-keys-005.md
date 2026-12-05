# `@GeneratedValue` and Choosing a Key Generation Strategy in Spring Data Couchbase

## 1. Why Should Key Generation Be Designed Upfront?

Couchbase uses a **document ID (document key)** to identify a document within a **collection**. Spring Data Couchbase maps this ID via the `@Id` property, enabling reads of a document with a known key using `CouchbaseRepository.findById(id)` or the corresponding KV operations on `CouchbaseTemplate` and the Couchbase Java SDK.

When creating a new document, the application must answer: **Who issues the ID, when is it issued, and how does reprocessing the same request reuse the exact same ID?**

Spring Data Couchbase provides the **`@GeneratedValue`** annotation to generate document IDs during entity mapping/saving. However, the application can also **construct IDs itself** from UUIDs or business attributes and assign them to `@Id`. Choosing between these depends on key predictability, identifier stability, multi-tenant data, duplicate prevention rules, and idempotency.

For example, a learning platform has two entities:

- **CourseProgress:** each tenant has exactly one aggregate progress record per `learnerId + courseId` pair. The key can be derived directly from immutable attributes.
- **Enrollment:** a learner can enroll in the same course multiple times. Each enrollment is a new entity, needs its own identifier, and should generally receive a UUID once when the request is accepted.

These two scenarios call for different key generation strategies even though both are persisted with Spring Data Couchbase.

## 2. Understanding Couchbase's `@GeneratedValue`

### 2.1. Annotations and the Two Built-in Strategies

In Spring Data Couchbase, the relevant imports are:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.id.GeneratedValue;
import org.springframework.data.couchbase.core.mapping.id.GenerationStrategy;
import org.springframework.data.couchbase.core.mapping.id.IdAttribute;
import org.springframework.data.couchbase.core.mapping.id.IdPrefix;
import org.springframework.data.couchbase.core.mapping.id.IdSuffix;
```

Note: `@GeneratedValue` here belongs to package **`org.springframework.data.couchbase.core.mapping.id`**, not JPA's `jakarta.persistence.GeneratedValue`. Those two annotations have different contracts.

In the Spring Data Couchbase API, the `GenerationStrategy` enum has two values:

| Strategy | How it works | Suitable use cases |
| --- | --- | --- |
| `USE_ATTRIBUTES` | Concatenates values annotated with `@IdAttribute` along with prefix/suffix declared on the entity | Business keys or composite keys with stable components |
| `UNIQUE` | Uses the framework's UUID generator | Examples and test data scaffolding; for production logic, consider explicit ID issuance |

**The default for `@GeneratedValue` is `USE_ATTRIBUTES`** and **the default delimiter is a period `.`**. You can change it via the `delimiter` attribute, for example:

```java
@Id
@GeneratedValue(strategy = GenerationStrategy.USE_ATTRIBUTES,
                delimiter = "::")
private String id;
```

The official documentation makes clear: **if an ID value is already present, the framework skips automatic ID generation**. This rule is critical when updating an existing entity or when the caller explicitly supplies a key.

### 2.2. Three Annotations That Build Key Components

- `@IdPrefix(order = n)`: marks a value contributing to the **prefix** segment.
- `@IdAttribute(order = n)`: marks an attribute contributing to the **primary identifier** segment.
- `@IdSuffix(order = n)`: marks a value contributing to the **suffix** segment.

The `order` parameter defines the assembly order of components. By default each annotation has `order = 0`. When using multiple prefixes or multiple components in the same group, specify **distinct** order values. According to the Spring Data Couchbase documentation, multiple prefixes without explicit distinct order values risk **overwriting earlier values** when building the key.

Prefix and suffix values used to construct the key are **not persisted as JSON data fields** merely because of their prefix/suffix role. If business logic needs to query by `tenantId`, `docType`, or data source, keep those fields in the document body using properly mapped properties rather than assuming having them in the ID string is enough.

### 2.3. Key Generation Flow

```mermaid
flowchart TD
    A["Service invokes entity save operation"] --> B{"Does @Id field already have a value?"}
    B -->|Yes| C["Use existing ID; skip auto-generation"]
    B -->|No| D{"Which strategy does @GeneratedValue select?"}
    D -->|USE_ATTRIBUTES| E["Assemble prefix, IdAttribute, and suffix by order and delimiter"]
    D -->|UNIQUE| F["Generate key with UUID"]
    E --> G["Obtain document ID"]
    F --> G
    C --> G
    G --> H["Proceed to save operation in collection"]
```

`@GeneratedValue` is a mechanism for determining the **document key**; it does not determine the collection, indexes, TTL, CAS, transactions, or authorization. Nor does it replace duplicate-key handling rules for concurrent create commands.

## 3. `USE_ATTRIBUTES`: Building Keys from Entity Attributes

Suppose the system defines one aggregate progress document per `tenantId + learnerId + courseId` triple. A key might look like:

```text
progress::acme::learner-17::course-42
```

With `USE_ATTRIBUTES`, you can declare these components directly on the entity:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.id.GeneratedValue;
import org.springframework.data.couchbase.core.mapping.id.GenerationStrategy;
import org.springframework.data.couchbase.core.mapping.id.IdAttribute;
import org.springframework.data.couchbase.core.mapping.id.IdPrefix;

@Document
public class CourseProgressDocument {

    @Id
    @GeneratedValue(strategy = GenerationStrategy.USE_ATTRIBUTES,
                    delimiter = "::")
    private String id;

    @IdPrefix(order = 0)
    private String kind = "progress";

    @IdAttribute(order = 0)
    private String tenantId;

    @IdAttribute(order = 1)
    private String learnerId;

    @IdAttribute(order = 2)
    private String courseId;

    private String docType = "progress";
    private int completedPercent;
    private Instant updatedAt = Instant.now();

    @Version
    private Long version;

    protected CourseProgressDocument() {}

    public CourseProgressDocument(String tenantId,
                                  String learnerId,
                                  String courseId) {
        this.tenantId = tenantId;
        this.learnerId = learnerId;
        this.courseId = courseId;
    }

    public String getId() { return id; }
}
```

In this example, when `id` is unset, the framework constructs the key from prefix `progress` and the three attributes in the declared order. The `docType` field is kept separate from the prefix for querying, classification, and indexing. The expected key under `delimiter = "::"` is:

```text
progress::acme::learner-17::course-42
```

**Required assumption:** `tenantId`, `learnerId`, and `courseId` are already normalized, do not contain `::`, and do not change over the identity lifecycle of the progress record. `@GeneratedValue` does not validate those business constraints on its own.

### 3.1. Repository and First Save

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CourseProgressRepository
        extends CouchbaseRepository<CourseProgressDocument, String> {
}
```

```java
CourseProgressDocument progress =
        new CourseProgressDocument("acme", "learner-17", "course-42");

CourseProgressDocument saved = progressRepository.save(progress);
String generatedKey = saved.getId();

// Subsequent reads use the exact generated ID.
var sameProgress = progressRepository.findById(generatedKey);
```

This example assumes `progressRepository` is configured for the right collection. `save` illustrates mapping and persistence, and **should not be treated as an insert-if-absent guarantee in all cases**. If a use case requires only one creation call to succeed, choose an existence-checked write operation and handle contention (Section 7).

### 3.2. When Does `@IdSuffix` Make Sense?

You can add a suffix if it genuinely belongs to the **immutable identity**. For instance, a document type has two independently managed variants, and the variant is known immediately at read time:

```java
@Id
@GeneratedValue(strategy = GenerationStrategy.USE_ATTRIBUTES,
                delimiter = "::")
private String id;

@IdPrefix(order = 0)
private String kind = "report";

@IdAttribute(order = 0)
private String tenantId;

@IdAttribute(order = 1)
private String reportId;

@IdSuffix(order = 0)
private String stableVariant;
```

Confirm whether the variant can ever change after creation. If `stableVariant` is `draft`/`published` or a mutable `status`, putting it in the document key will force an ID change on state transitions. For frequently changing data, store it in the body rather than the key.

### 3.3. Delimiters and Collisions

A delimiter only helps when it is unambiguous. For example, with `::`:

```text
["progress", "a::b", "c"] -> progress::a::b::c
["progress", "a", "b::c"] -> progress::a::b::c
```

Two different component tuples can yield the same string. Mitigations include:

1. Restricting internal identifiers to a fixed safe character set (for example, letters, digits, hyphens) and rejecting `:` when using `::`.
2. Or encoding each component with an unambiguous convention applied uniformly across every service.
3. Checking the **full ID length in UTF-8 bytes**; Couchbase has a **250-byte** limit.
4. Never truncating keys or automatically lowercasing case-sensitive codes to "fix" invalid input.

`USE_ATTRIBUTES` works best when components are available at read time, stable, normalizable, and uniquely identify a single document.

## 4. `UNIQUE`: Framework-Generated UUID Keys

The second strategy is:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.id.GeneratedValue;
import org.springframework.data.couchbase.core.mapping.id.GenerationStrategy;

@Document
public class DemoEnrollmentDocument {

    @Id
    @GeneratedValue(strategy = GenerationStrategy.UNIQUE)
    private String id;

    private String tenantId;
    private String learnerId;
    private String courseId;

    protected DemoEnrollmentDocument() {}

    public DemoEnrollmentDocument(String tenantId,
                                  String learnerId,
                                  String courseId) {
        this.tenantId = tenantId;
        this.learnerId = learnerId;
        this.courseId = courseId;
    }

    public String getId() { return id; }
}
```

When creating a new entity with `id == null` and saving via Spring Data, the framework can generate a UUID-based key. This is a low-configuration way to handle scenarios **with no natural key**.

**Important note:** the Spring Data Couchbase reference documentation describes `UNIQUE` and explicitly states that this mechanism is **only recommended for test scaffolding**. For production workflows involving retries, transactions, or cross-document references, consider issuing and persisting the ID explicitly before writing so callers and other services know the identifier from the start.

Do not assume `UNIQUE` is equivalent to:

- JPA's auto-increment sequence allocation or a `SEQUENCE` in Couchbase.
- A unique constraint on email, order code, or user code.
- An idempotency protocol: creating a new entity with a blank `id` each time can yield a different ID.
- Creating a SQL++ index for content searches.

A UUID reduces random collision probability, but does not replace overwrite-preventing writes or duplicate-request checks.

## 5. Comparing Both Strategies with Application-Issued IDs

Beyond the two `@GeneratedValue` options, an application can omit the annotation entirely and **assign the ID string directly** to the `@Id` field.

| Option | Document ID source | Advantages | Risks / trade-offs |
| --- | --- | --- | --- |
| `@GeneratedValue(USE_ATTRIBUTES)` | Entity attributes and prefix/suffix | No manual key concatenation in every service | Must normalize and ensure component stability |
| `@GeneratedValue(UNIQUE)` | Framework-generated UUID | Convenient for demos and test data | Harder to control IDs and retries; docs recommend for test scaffolding only |
| Manually assigned `@Id` from UUID | UUID issued once at use-case layer | Can return ID before writing, reuse across retries | Must explicitly manage ID lifecycle and idempotency |
| Manually assigned `@Id` from business code | Normalized immutable code | APIs with the code can compute key for KV lookup | Code changes or reuse weaken the identity contract |
| Manually assigned `@Id` from composite key | Multiple fixed components | Flexible with tenant namespaces and prefixes | Requires codec/escaping and collision tests |

**Choose based on access path:** a customer's current cart can use the deterministic key `cart::<tenantId>::<customerId>`; each payment or new enrollment needs its own ID. Do not pick `UNIQUE` just because it is "automatic" if the application needs to reconstruct the key from `tenantId + customerId` on reads.

### 5.1. Issuing UUIDs Explicitly in the Use Case

```java
import java.util.Objects;
import java.util.UUID;

public final class EnrollmentKeys {
    private EnrollmentKeys() {}

    public static String key(String tenantId, UUID enrollmentId) {
        Objects.requireNonNull(enrollmentId, "enrollmentId");
        if (tenantId == null ||
            !tenantId.matches("[a-z0-9][a-z0-9-]{0,39}")) {
            throw new IllegalArgumentException("Invalid tenantId");
        }
        return "enrollment::" + tenantId + "::" + enrollmentId;
    }
}
```

Entity when the application supplies the ID:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class EnrollmentDocument {
    @Id
    private String id; // @GeneratedValue not needed.

    private String tenantId;
    private String learnerId;
    private String courseId;

    protected EnrollmentDocument() {}

    public EnrollmentDocument(String id, String tenantId,
                              String learnerId, String courseId) {
        this.id = id;
        this.tenantId = tenantId;
        this.learnerId = learnerId;
        this.courseId = courseId;
    }

    public String getId() { return id; }
}
```

The service receives the UUID issued within a request context:

```java
public EnrollmentDocument newEnrollment(
        String authorizedTenantId,
        UUID enrollmentId,
        String learnerId,
        String courseId) {

    String key = EnrollmentKeys.key(authorizedTenantId, enrollmentId);

    return new EnrollmentDocument(
            key, authorizedTenantId, learnerId, courseId);
}
```

Advantage of this approach: when a request is retried after a timeout, the orchestration layer can **pass the exact same `enrollmentId` again**. If the server must generate the UUID itself, the server should bind that ID to a stable idempotency key before executing repeatable steps, rather than generating a fresh UUID on each retry.

### 5.2. Avoiding JPA Confusion

Do not use JPA annotations such as:

```java
// Example NOT applicable to generating Couchbase document IDs.
@jakarta.persistence.GeneratedValue(
        strategy = jakarta.persistence.GenerationType.IDENTITY)
```

Couchbase does not have relational tables with auto-incrementing columns like that. With Spring Data Couchbase, `GenerationStrategy` for `@GeneratedValue` is **Spring Data Couchbase's own enum**, consisting of `USE_ATTRIBUTES` and `UNIQUE`. If a project uses both JPA and Couchbase, verify the exact imports on every entity declaration.

## 6. Auto-Generated IDs and Updating Existing Entities

Suppose a document is loaded from a repository:

```java
CourseProgressDocument progress =
        progressRepository.findById(existingId).orElseThrow();

// Modify progress fields...
progressRepository.save(progress);
```

Under normal circumstances, the entity already has `@Id`; auto-generation does not need to create a new key. That is why **you must not set `id = null` when updating**. Saving an entity with a missing ID can be treated as creating another entity or cause mapping errors, depending on the strategy and situation.

When using `USE_ATTRIBUTES`, avoid mutating `tenantId`, `learnerId`, or `courseId` on an existing entity while keeping the old key: the metadata ID and body fields would no longer reflect the same rule. If business logic requires changing an identifying component, treat it as **migrating to a different ID** and handle references, caches, events, and related writes.

Similarly, `@Version` serves **CAS-based concurrent update control**. CAS is a version value that changes per write; never include it in the document ID. TTL governs document lifetime and should not be embedded in the key either unless that timestamp itself is defined as an immutable identity component.

## 7. Preventing Key Collisions and Creating Under Concurrency

Generating the right key is only part of consistency; **the write operation** determines whether an existing document can be overwritten.

Suppose two requests concurrently create progress for `acme + learner-17 + course-42`. `USE_ATTRIBUTES` makes both requests produce **the same ID**. That is desirable because they target the same entity, yet to let only one request create the new document, you need an **insert-if-absent** operation.

The Couchbase Java SDK provides `Collection.insert(key, value)`. If the key already exists, the SDK throws `DocumentExistsException`:

```java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public void insertProgressIfAbsent(Collection collection,
                                   String key,
                                   String tenantId,
                                   String learnerId,
                                   String courseId) {
    JsonObject body = JsonObject.create()
            .put("docType", "progress")
            .put("tenantId", tenantId)
            .put("learnerId", learnerId)
            .put("courseId", courseId)
            .put("completedPercent", 0);

    try {
        collection.insert(key, body);
    } catch (DocumentExistsException ex) {
        throw new IllegalStateException(
                "Progress already exists for this key", ex);
    }
}
```

This is a **standalone SDK example** illustrating insert semantics. When mixing direct SDK calls with Spring Data, keep JSON format, entity type metadata, and mapping consistent. Do not assume minimal bodies written via the SDK can be read by every repository.

**Do not use `existsById(key)` followed by `save(document)` as a uniqueness guarantee.** Two parallel requests can both observe "does not exist" before either writes. Nor should you treat `save` or `upsert` as the default when business logic requires **create-only, never overwrite**.

If the API supports idempotency, `DocumentExistsException` alone is not enough to conclude this is a valid retry. Compare `requestId` or the saved outcome record to distinguish:

- Same request retried after a timeout: return the appropriate stored result.
- Two distinct requests contending on the same identifier: return a business error or handle the conflict.
- Two different entities accidentally collapsing to the same key: revisit normalization, namespaces, and key structure.

If a document has a TTL and has expired, the same key can be created again; key uniqueness at write time does **not** mean the ID never existed in history.

## 8. Looking Up by Attributes When the Key Lacks Search Fields

The `UNIQUE` strategy or manually issued UUIDs produce keys that clients do not necessarily know beforehand. For example, an `Enrollment` document has a UUID ID, yet a screen needs to list all enrollments for a learner. In that case:

- Store `tenantId`, `learnerId`, `courseId`, and `createdAt` in the body.
- Create a SQL++ index matching common filter and sort predicates.
- Use a parameterized query to fetch the list and document IDs.

```sql
-- Bucket/scope/collection names are illustrative only.
CREATE INDEX ix_enrollment_tenant_learner_created
ON `learning`.`academy`.`enrollments`(
    tenantId, learnerId, createdAt DESC
);
```

```sql
SELECT META(e).id AS documentId,
       e.learnerId,
       e.courseId,
       e.createdAt
FROM `learning`.`academy`.`enrollments` AS e
WHERE e.tenantId = $tenantId
  AND e.learnerId = $learnerId
ORDER BY e.createdAt DESC
LIMIT 20;
```

In both SQL++ statements above, the ` around keyspace names are valid SQL++ backticks. Bind `$tenantId` and `$learnerId` through the query API rather than concatenating client-supplied strings directly. Real documents must contain `createdAt`, and the index should be verified with `EXPLAIN` against realistic data and load.

**There is no KV wildcard prefix query** just because keys look like `enrollment::acme::*`. In Couchbase, KV lookup is optimized for **one exact ID**; SQL++ and indexes handle lists, filters, and sorting.

For a newly written document, indexed queries and KV reads by ID can differ in consistency behavior; choose an appropriate scan consistency level if immediate SQL++ reads are needed. When the ID is already known, KV access is usually the simpler path.

## 9. Repository, `CouchbaseTemplate`, and Reactive: Choosing Where to Generate Keys

In Spring Data Couchbase, multiple API layers operate on documents:

| API layer | Primary role | What to remember about keys |
| --- | --- | --- |
| `CouchbaseRepository` | CRUD, lookup by ID, and query methods | `@Id` and `@GeneratedValue` belong to entity mapping |
| `CouchbaseTemplate` | More flexible data operations and queries | Ensure correct bucket/scope/collection and consistent ID generation contract |
| `ReactiveCouchbaseRepository` | CRUD and reactive asynchronous streams | Must keep IDs stable across retries/resubscriptions |
| Couchbase Java SDK KV | Direct collection access and `insert`, `replace`, `upsert` semantics | SDK operates directly on the supplied key without Spring Data annotation mapping |

**Do not generate a new UUID inside a branch re-executed by reactive retries.** For example, `Mono.defer(() -> createWithRandomUuid())` can generate a new ID on every subscription; if retry logic resubscribes after a timeout, the business flow risks creating duplicate entities. Establish idempotency and ID lifecycle at the use-case layer, then pass the same ID down every write path.

If using `USE_ATTRIBUTES`, both blocking and reactive repositories need one shared rule for normalizing key-building components. Changing the delimiter in one place while read paths elsewhere still assemble keys the old way will cause `findById` to miss existing documents.

In systems with multiple buckets/scopes/collections, IDs are only unique **within a single collection**. Two separate collections can both hold key `progress::acme::learner-17::course-42` without colliding. Repositories/Templates must be configured for the actual target collection; a prefix in the ID does not choose the collection automatically.

## 10. Common Mistakes and How to Avoid Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `@GeneratedValue` does not generate a new key | `@Id` already has a value | Auto-generation is skipped by contract; check what set the ID |
| Generated key breaks convention | Forgot `strategy`, defaulted to `USE_ATTRIBUTES`, or wrong `.` delimiter | Explicitly specify strategy and delimiter on the entity |
| Key missing expected prefix | Multiple `@IdPrefix` with `order=0`, or uninitialized prefix | Assign distinct orders, verify data before saving |
| Ambiguous keys | Components contain delimiter or inconsistent normalization | Validate inputs or apply unambiguous encoding |
| Two enrollments saved for one request | New UUID generated on every retry | Issue/retain UUID or stable idempotency record |
| Duplicate emails despite `UNIQUE` | UUID only creates distinct IDs, not email constraints | Dedicated email reservation mechanism or proper transaction |
| Lost updates | Multiple writers share the same ID without version control | CAS/`@Version` and conflict handling |
| Not found via `findById` | Wrong collection or key factory differs from write convention | Verify collection config and key construction |
| Slow searches by name/email | Missing index for search attributes | Design SQL++ queries and appropriate indexes |
| Used `GenerationType.IDENTITY` | Confused JPA annotation and enum | Import `org.springframework.data.couchbase.core.mapping.id.*` |

## 11. Strategy Selection Scenarios

Assume a multi-tenant learning platform has:

**A. Current learning progress:** each learner–course pair has only one aggregate progress document.

- `USE_ATTRIBUTES` can be used with `@IdPrefix` on a field valued `"progress"`, plus `@IdAttribute` for tenant, learner, and course.
- Choose an explicit delimiter and normalization so all services compute the exact same key.
- On initial creation, perform an existence-checked write if overwrites are disallowed.
- On updates, use `@Version`/CAS if multiple workers can modify the same progress record.

**B. Enrollment history:** each time a learner re-enrolls, a new record is created.

- Use a dedicated UUID per enrollment.
- `@GeneratedValue(strategy = UNIQUE)` is convenient for illustrations; for production use cases with retries, consider issuing the UUID explicitly, persisting `requestId -> enrollmentId`, and keeping the ID across the request lifecycle.
- To list all enrollments by learner, store attributes in the body and create the corresponding index.

**C. UI language catalog:** each language has a standard code, such as `vi`, `en`.

- You can use business keys `language::vi`, `language::en`.
- When IDs are this simple, explicit assignment is often easier to control than `@GeneratedValue`.
- Do not add UUIDs just because the repository supports key generation.

**D. Exam attempts (`ExamAttempt`):** a learner can take the same exam multiple times.

- Do not use a key containing only `learnerId + examId`, as attempts would overwrite or collide on ID.
- Each attempt must have its own `attemptId`, such as a UUID; retries for the same attempt must retain `attemptId`.
- Reports by exam or exam date require queries and indexes; the ID only serves direct lookup of an attempt.

### Self-Check Exercise

A service handles webhooks from a payment partner. Each webhook carries `partnerId` and `externalEventId`. The partner may resend the same event multiple times; two different partners may share the same `externalEventId`.

1. Should you use `UNIQUE` so each webhook arrival generates a new ID?
2. If using `USE_ATTRIBUTES`, which fields must go into the ID?
3. Why is calling `findById` followed by `save` insufficient to guarantee exactly-once processing?
4. If you need to look up events by time, what else must you add?

**Hint:** choose a deterministic ID such as `payment-event::<partnerId>::<externalEventId>` when external IDs are truly unique per partner and never reused; you can assemble it manually or use `USE_ATTRIBUTES`. Perform the initial write with insert-if-absent semantics; if the key already exists, check the processed outcome and decide how to respond. Store `createdAt`, `partnerId`, and `status` in the body, and create SQL++ indexes for reports. If the event and payment effects must remain consistent across multiple documents, use a transaction or an appropriate idempotent/compensation mechanism.

## 12. Checklist Before Finalizing the Design

1. Have you decided **who generates the ID**: the framework or the service?
2. Is `@GeneratedValue` imported from **Spring Data Couchbase** rather than confused with JPA?
3. If using `USE_ATTRIBUTES`: have you specified `@IdAttribute`, ordering, prefix/suffix, delimiter, normalization, and byte limits?
4. If using `UNIQUE`: have you accounted for the test-scaffolding recommendation, retaining IDs across retries, and external references?
5. When an ID already exists, do you understand that auto-generation is skipped and never intentionally set ID to null on updates?
6. Have you defined **collection-scoped uniqueness** along with tenant and document type?
7. Have you ensured no two distinct tuples can produce **the same key string**?
8. For concurrent creates, did you choose explicit `insert` semantics rather than inferring behavior from `save`?
9. Have you designed idempotency, duplicate handling, CAS, and TTL for your business requirements?
10. When searching by non-ID attributes, are fields stored in the body with SQL++ indexes and verified consistency levels?
11. Have you tested retry flows, long keys, bad delimiters, duplicate prefix orders, and changes to identifying attributes?
12. Have you verified bucket/scope/collection configuration when switching from repositories to `CouchbaseTemplate` or the KV SDK?

## References

- [Spring Data Couchbase — Auto generating keys](https://docs.spring.io/spring-data/couchbase/reference/couchbase/autokeygeneration.html): describes `USE_ATTRIBUTES`, `UNIQUE`, `delimiter`, `@IdPrefix`, `@IdAttribute`, `@IdSuffix`, and behavior when an ID is already present.
- [Javadoc `GeneratedValue`](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/id/GeneratedValue.html): `strategy` and `delimiter` attributes.
- [Javadoc `GenerationStrategy`](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/id/GenerationStrategy.html): the two enum values `USE_ATTRIBUTES` and `UNIQUE`.

## Conclusion

In Spring Data Couchbase, **`@GeneratedValue` is the framework's document ID generation mechanism**. `USE_ATTRIBUTES` fits when IDs can be built from immutable, normalized attributes; `UNIQUE` uses UUIDs and is recommended by the documentation primarily for test scaffolding. For business workflows needing safe retries, cross-service references, or idempotency control, **issuing IDs explicitly and retaining them across the request lifecycle** usually keeps the write path easier to reason about. Either way, `@Id` identifies the document within its collection, while conditional write semantics, CAS, TTL, SQL++ indexes, transactions, and access control must be designed separately.
