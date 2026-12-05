# Preserving CAS in Query Results Used for Updates in Spring Data Couchbase

## 1. The Problem: A Query Finds the Document but Drops the Version Used for Writing

A training application stores course capacity documents:

```json
{
  "tenantId": "acme",
  "courseCode": "java-101",
  "status": "OPEN",
  "remainingSeats": 2,
  "published": true,
  "updatedBy": "admin-7"
}
```

Document ID:

```text
course-capacity::acme::java-101
```

The application uses SQL++ to find classes with open seats, lets an administrator pick one, and writes an update. A query fetching only display fields might return:

```json
{
  "courseCode": "java-101",
  "remainingSeats": 2
}
```

At first glance, this suffices to compute `remainingSeats - 1`. Yet it lacks the **actual document ID**, the remaining business fields, and the **CAS (Compare-And-Swap)** of the read version. If a developer builds an entity from that result and calls `save`, two failure modes arise:

1. **Lost CAS:** the persistence layer has no version token to detect that another writer changed the document.
2. **Data loss:** the result holds only a few fields, yet is written as a full-body replacement; unselected fields risk being wiped out or reset to defaults.

In Spring Data Couchbase, `@Version` maps CAS onto the entity when the read path carries full metadata. That turns an entity loaded via query into a **valid optimistic-locking snapshot** for subsequent updates.

> **Principle:** if you plan to use query results to update a document, confirm whether the result carries **the right ID, the right CAS, and all content that must be preserved**. Never assume that just because a SQL++ query returned a few document fields.

This article belongs to the **Optimistic Locking** chapter of `SPRING_DATA_COUCHBASE`, positioned within building a Couchbase data-access layer using Spring Data document mapping, repositories, `CouchbaseTemplate`, SQL++, TTL, CAS, transactions, and the Reactive API.

## 2. Distinguishing JSON Content, Document ID, and CAS Metadata

Couchbase stores each document under a **key** in a bucket/scope/collection alongside version metadata. Components relevant to updates:

| Component | Example | Role |
| --- | --- | --- |
| Document ID | `course-capacity::acme::java-101` | Selects target document |
| JSON body | `status`, `remainingSeats`, `published` | Business state |
| CAS | Server-managed 64-bit token | Verifies read version is still current at write time |
| Expiry / TTL | Expiration time | Controls document lifetime; does not replace CAS |
| Entity `@Version` | `Long version` field | Bridge between Couchbase CAS and Spring Data mapping |

CAS is an **opaque token**. Never assign `version++` or compare `casA > casB` to decide which document is "newer". When a document changes, the server assigns a new version; the application keeps the CAS of **the exact snapshot it read** and supplies it as the mutation condition.

### 2.1. KV GET Returns Body and CAS Together

Couchbase Java SDK example:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;

public final class CapacityKvReader {
    private final Collection collection;

    public CapacityKvReader(Collection collection) {
        this.collection = collection;
    }

    public void inspect(String key) {
        GetResult result = collection.get(key);
        JsonObject body = result.contentAsObject();
        long cas = result.cas();

        System.out.println(body.getInt("remainingSeats"));
        System.out.println(Long.toUnsignedString(cas));
    }
}
```

`GetResult` delivers **both the body and the CAS observed for that exact version**. Passing `replaceOptions().cas(result.cas())` instructs Couchbase to write only if the document has not changed.

### 2.2. SQL++ Is a Different Read Path

SQL++ returns **the fields requested by `SELECT`**. It does not automatically turn every SQL++ result into a full, CAS-backed updatable entity. Projections, `SELECT RAW`, DTOs, counts, aggregates, and custom rows can omit version metadata entirely.

Couchbase SQL++ provides `META(alias)` to access metadata, including ID and CAS where supported by document context:

```sql
SELECT
    META(c).id  AS documentId,
    META(c).cas AS cas,
    c.courseCode,
    c.remainingSeats
FROM `learning`.`training`.`course_capacity` AS c
WHERE c.tenantId = $tenantId
  AND c.status = "OPEN";
```

The query above **selects** CAS, yet returns a custom row; that does not make Spring Data automatically map the `cas` column into `@Version` on any entity. For proper entity mapping, follow **Spring Data Couchbase's metadata conventions** or let the framework generate the `SELECT` clause.

## 3. Three SQL++ Result Shapes and Update Readiness

| Read Shape | Example | Has Ready-to-Use CAS for Updates? | Risks |
| --- | --- | --- | --- |
| KV `get(key)` | `GetResult` | Yes, via `cas()` | Must pass CAS into mutation |
| Properly mapped Spring Data entity query | `@Query` with `#{#n1ql.selectEntity}` | Can map into `@Version` when using right contract | Requires integration testing per version |
| SQL++ row returning `META(c).cas` | `SELECT META(c).cas AS cas` | Metadata present in row, **handled manually** | Does not auto-bind to `@Version` |
| Partial projection | `SELECT c.courseCode, c.remainingSeats` | No, unless CAS is also selected | Body is incomplete |
| Summary DTO | `CourseSummary` | Depends on DTO definition | Must not be treated as a persistence entity |
| `SELECT RAW` | `SELECT RAW META(c).id` | ID only if that expression is selected | Must re-GET to fetch body + CAS |
| Aggregate | `COUNT(*)` | No single target document version | Cannot be saved as an entity |

**Consequence:** queries built for **display/search** and queries built for **read–modify–write** have different requirements.

A lightweight search DTO is great for list views. Do not copy that DTO into a persistence entity, assign an ID, and call `save` assuming all metadata and unselected fields are preserved.

## 4. A Spring Data Couchbase Entity with `@Version`

Sample entity:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class CourseCapacityDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String courseCode;
    private String status;
    private int remainingSeats;
    private boolean published;
    private String updatedBy;
    private Instant updatedAt;

    protected CourseCapacityDocument() {
        // For Spring Data mapping.
    }

    public CourseCapacityDocument(
            String id, String tenantId, String courseCode, int seats) {

        if (seats < 0) {
            throw new IllegalArgumentException("Initial seats must be >= 0");
        }
        this.id = id;
        this.tenantId = tenantId;
        this.courseCode = courseCode;
        this.status = "OPEN";
        this.remainingSeats = seats;
        this.published = true;
        this.updatedAt = Instant.now();
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getTenantId() { return tenantId; }
    public String getCourseCode() { return courseCode; }
    public String getStatus() { return status; }
    public int getRemainingSeats() { return remainingSeats; }
    public boolean isPublished() { return published; }
    public String getUpdatedBy() { return updatedBy; }

    public void reserve(int units, String actor) {
        if (units <= 0) {
            throw new IllegalArgumentException("units must be positive");
        }
        if (!"OPEN".equals(status) || !published) {
            throw new IllegalStateException("Course is not accepting registrations");
        }
        if (remainingSeats < units) {
            throw new IllegalStateException("Not enough seats");
        }

        remainingSeats -= units;
        updatedBy = actor;
        updatedAt = Instant.now();
    }
}
```

Notes:

- `@Id` uses `org.springframework.data.annotation.Id`; the key identifies the document in the configured collection.
- `@Version` uses **`org.springframework.data.annotation.Version`**, not JPA.
- `Long version` is where Spring Data Couchbase stores entity CAS on supported mapping paths.
- A new unsaved entity may have `version == null`; an entity loaded through proper mapping must receive the current CAS.
- There is no public setter for CAS; callers cannot edit version to force writes.
- The `reserve` domain method checks invariants on the held snapshot; after a conflict, preconditions must be rechecked.

### 4.1. CAS Is Metadata, Not a Required JSON Field

Do not write:

```json
{
  "id": "course-capacity::acme::java-101",
  "version": 42
}
```

expecting Couchbase to check the version on `upsert`. CAS lives in document metadata; a JSON field named `version` does not trigger atomic compare-and-swap.

With Spring Data, let `@Version` and mapping extract the token from reads. If both repositories and the SDK write to the same collection, remember **the direct SDK path does not read Spring Data annotations**.

## 5. Repository Queries Returning Entities: Prefer `#{#n1ql.selectEntity}`

Spring Data Couchbase provides N1QL/SQL++-specific SpEL expressions to build entity queries, among which `#{#n1ql.selectEntity}` selects the fields and metadata required for entity mapping.

Illustrative repository:

```java
import java.util.List;

import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface CourseCapacityRepository
        extends CouchbaseRepository<CourseCapacityDocument, String> {

    @Query(
        "#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
        "AND tenantId = $1 AND status = $2")
    List<CourseCapacityDocument> findByTenantAndStatus(
        String tenantId, String status);
}
```

This example aims for a **full entity query**, not a partial projection fetching only a few fields. In Spring Data Couchbase versions supporting these expressions, `selectEntity` generates a mapping-compliant `SELECT` clause (including essential metadata such as document ID and CAS per the version's convention), while `filter` applies mapping filters such as entity type discrimination when needed.

**Do not hardcode assumptions about SpEL expansion syntax across every release.** Whenever upgrading dependencies, run integration tests verifying `@Id` and `@Version` on returned entities and inspect the generated SQL++ if issues arise.

### 5.1. Mandatory Post-Query Sanity Check

```java
List<CourseCapacityDocument> rows =
    repository.findByTenantAndStatus("acme", "OPEN");

for (CourseCapacityDocument row : rows) {
    if (row.getId() == null || row.getId().isBlank()) {
        throw new IllegalStateException(
            "Query is missing document ID for entity update");
    }

    if (row.getVersion() == null ||
        row.getVersion().longValue() == 0L) {
        throw new IllegalStateException(
            "Query did not provide a valid CAS for update");
    }
}
```

This check **fails fast** if a query or converter returns an entity lacking metadata. In Couchbase entity lifecycles, `null`/`0` can be treated as unversioned, unsuitable as an update snapshot of an existing document.

This is a **runtime guard**, not a replacement for integration tests. Also never let clients pass an arbitrary `version` to satisfy this check.

### 5.2. Spring Data Queries and Metadata Aliases

Some versions and entity mapping conventions use internal metadata aliases, often resembling:

```sql
SELECT c.*,
       META(c).id  AS __id,
       META(c).cas AS __cas
FROM `learning`.`training`.`course_capacity` AS c
WHERE c.tenantId = $tenantId;
```

This is a **conceptual SQL++ example**, not a statement guaranteed compatible across every mapping version. Aliases, type discriminators, keyspace qualifiers, and the `SELECT` projection generated by Spring Data can differ. In repository code, prefer framework-provided entity-selection SpEL; if writing raw `SELECT` clauses manually, verify **the exact metadata alias names expected by your dependency's converter**.

Specifically, writing:

```sql
SELECT c.courseCode, c.remainingSeats
FROM `learning`.`training`.`course_capacity` AS c
WHERE c.status = "OPEN";
```

provides **no** CAS metadata and omits most of the body. It fits a list projection, **not** a persistence entity meant for `save`.

## 6. Workflow: Query Entities, Then Update with CAS

A service can call a repository query, pick the right course, and execute a command:

```java
import java.util.List;
import java.util.NoSuchElementException;

import org.springframework.dao.OptimisticLockingFailureException;

public final class CapacityRepositoryService {
    private final CourseCapacityRepository repository;

    public CapacityRepositoryService(CourseCapacityRepository repository) {
        this.repository = repository;
    }

    public CourseCapacityDocument reserveFromEntityQuery(
            String trustedTenantId,
            String courseCode,
            int units,
            String actor) {

        List<CourseCapacityDocument> candidates =
            repository.findByTenantAndStatus(trustedTenantId, "OPEN");

        CourseCapacityDocument selected = candidates.stream()
            .filter(item -> courseCode.equals(item.getCourseCode()))
            .findFirst()
            .orElseThrow(() ->
                new NoSuchElementException("No OPEN course found"));

        if (!trustedTenantId.equals(selected.getTenantId())) {
            throw new SecurityException("Wrong tenant");
        }

        if (selected.getId() == null ||
            selected.getVersion() == null ||
            selected.getVersion().longValue() == 0L) {
            throw new IllegalStateException(
                "Query did not fully map ID/CAS");
        }

        selected.reserve(units, actor);

        // save will use @Version/CAS when the mapping path supports it.
        return repository.save(selected);
    }
}
```

This illustrates the flow **entity query → ID/CAS check → domain method → `save`**. It intentionally highlights metadata validation so learners can spot query mapping defects. In production, do not load **every OPEN course for a tenant** and filter in Java; filter by `courseCode` in the query, paginate, or call `findById` directly when the ID is known. Later sections present a safer, more efficient pattern.

**There is no automatic retry** in the method above. If another writer alters the document after the query and before `save`, Spring Data can throw `OptimisticLockingFailureException`. That protection is intentional — not a reason to drop CAS or switch to `upsert`.

### 6.1. Timeline of Two Readers Fetching CAS via Query

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant Q as SQL++ Query
    participant K as Couchbase KV
    A->>Q: SELECT entity K
    Q-->>A: body v0, ID K, CAS c0
    B->>Q: SELECT entity K
    Q-->>B: body v0, ID K, CAS c0
    A->>K: save / replace(K, CAS=c0)
    K-->>A: OK, CAS c1
    B->>K: save / replace(K, CAS=c0)
    K-->>B: CAS mismatch
    Note over B,K: Query preserved CAS so the stale write is blocked
```

Assuming both queries return the same snapshot and mapping propagates CAS into the entities, B must re-read/resolve the conflict per business rules rather than setting `version` to `c1` while keeping the old body.

### 6.2. CAS Must Survive All the Way to the Write Step

```text
Query entity -> entity.id + entity.version + full body
             -> modify that entity
             -> repository.save(entity)
             -> KV write checks CAS c0
```

Simply **selecting CAS** is not enough: if version information gets dropped along the way through DTOs, mappers, JSON serializers, or builders, the final `save` still loses optimistic locking.

## 7. Dangerous Bug: Partial `SELECT` Followed by Full-Entity `save`

Suppose the original document is:

```json
{
  "tenantId": "acme",
  "courseCode": "java-101",
  "status": "OPEN",
  "remainingSeats": 2,
  "published": true,
  "updatedBy": "admin-7"
}
```

Yet the `SELECT` fetches only:

```sql
SELECT
    META(c).id  AS __id,
    META(c).cas AS __cas,
    c.courseCode,
    c.remainingSeats
FROM `learning`.`training`.`course_capacity` AS c
WHERE c.courseCode = $courseCode;
```

Suppose mapping populates `id` and `version` properly. The fields `tenantId`, `status`, `published`, and `updatedBy` **are absent from the row**. If the mapper fills them with `null`/`false`/defaults and the application calls `save` as a full-body replace:

```json
{
  "courseCode": "java-101",
  "remainingSeats": 1,
  "tenantId": null,
  "status": null,
  "published": false,
  "updatedBy": null
}
```

The document suffers silent data loss, **even though CAS matched and the write succeeded**.

### 7.1. CAS Does Not Guarantee Payload Completeness

CAS guarantees:

> Nobody changed the document version between when the snapshot was read and when the conditional mutation executed.

CAS does **not** guarantee:

- That the query selected every field.
- That the mapper distinguished unselected fields from actual `null` values.
- That Java field defaults are valid data to persist.
- That `save` sends a patch rather than replacing the full body.
- That cross-field merge rules are respected.

**Preserving CAS is necessary for optimistic updates, yet insufficient to protect a document queried with missing fields.**

### 7.2. When You Need a Projection, Return a DTO — Not an Entity for `save`

Example DTO strictly for list screens:

```java
public record CourseCapacitySummary(
    String documentId,
    String courseCode,
    int remainingSeats
) {}
```

Defining a DTO **does not** generate optimistic locking. A read API can display a summary, and when the user submits an update command, the service must:

1. Validate the document ID and authenticated tenant.
2. Re-read the full entity via repository or KV SDK.
3. Revalidate business rules on the current version.
4. Apply the intentional change.
5. Write with CAS.

If the API protects **the version the user saw earlier**, also store and validate a client version token; never silently read the latest version and pretend the client approved intervening changes.

### 7.3. Never Force a DTO into a Saved Entity

Anti-pattern:

```java
CourseCapacitySummary summary = getSummaryFromQuery();

// Conceptual mistake: building a new persistence entity solely from a projection.
CourseCapacityDocument detached = new CourseCapacityDocument(
    summary.documentId(),
    "acme",
    summary.courseCode(),
    summary.remainingSeats());

// detached.version is still null, and other fields may be wrong.
repository.save(detached);
```

In Spring Data Couchbase, a versioned entity with `@Version == null` may follow the **insert** branch rather than a CAS-checked update. Switching to an unconditional `upsert` API introduces clear lost-update risk.

Never "quick-fix" by attaching a fresh CAS onto an incomplete entity, because the fresh version does not prove omitted fields were loaded accurately.

## 8. Safe Pattern: Query Only for IDs, Then KV `get` Before Updating

In many systems, SQL++ is best suited to **finding candidate documents**, while KV `get` is better suited to **fetching the update snapshot**. Pattern:

```text
SQL++ query -> list of candidate document IDs
   |
   v
KV get(ID) -> full body + fresh CAS
   |
   v
Check tenant/preconditions on the NEW body
   |
   v
Compute changes from the new body
   |
   v
KV replace(ID, new body, newly read CAS)
```

Advantages:

- Queries return only IDs, shrinking row size and avoiding reliance on SQL++ CAS mapping.
- Partial projections are never turned into full entities.
- KV `get` provides the body and CAS from the exact same version.
- If search predicates changed after the query, the service catches it when **revalidating on the fresh body**.
- The final mutation still guards the race between GET and REPLACE.

### 8.1. Couchbase Java SDK Example: Finding IDs via SQL++

Assume bucket/scope/collection names are statically configured (never taken from client input). Inside a service holding `Cluster` and `Collection` for the right keyspace:

```java
import java.util.List;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public final class CapacitySearch {
    private final Cluster cluster;

    public CapacitySearch(Cluster cluster) {
        this.cluster = cluster;
    }

    public List<String> findOpenCourseIds(String trustedTenantId) {
        String statement = """
            SELECT RAW META(c).id
            FROM `learning`.`training`.`course_capacity` AS c
            WHERE c.tenantId = $tenant
              AND c.status = "OPEN"
              AND c.remainingSeats > 0
            """;

        QueryResult result = cluster.query(
            statement,
            queryOptions().parameters(
                JsonObject.create().put("tenant", trustedTenantId)));

        return result.rowsAs(String.class);
    }
}
```

`SELECT RAW META(c).id` selects IDs directly without pretending to return full entities or CAS. `rowsAs(String.class)` reads string rows from the SDK. Verify any query/mapping/version constraints in your environment with integration tests.

### 8.2. After Finding the ID, Update via KV with CAS

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class CapacityKvUpdater {
    private final Collection collection;

    public CapacityKvUpdater(Collection collection) {
        this.collection = collection;
    }

    public long reserveCandidate(
            String key, String trustedTenantId, int units) {

        if (units <= 0) {
            throw new IllegalArgumentException("units must be positive");
        }

        GetResult loaded = collection.get(key);
        JsonObject body = loaded.contentAsObject();

        // Do not trust that the candidate query result is still accurate.
        if (!trustedTenantId.equals(body.getString("tenantId"))) {
            throw new SecurityException("Wrong tenant");
        }
        if (!"OPEN".equals(body.getString("status"))) {
            throw new IllegalStateException("Class registration is closed");
        }

        int remaining = body.getInt("remainingSeats");
        if (remaining < units) {
            throw new IllegalStateException("Not enough seats");
        }

        body.put("remainingSeats", remaining - units);

        MutationResult written = collection.replace(
            key, body, replaceOptions().cas(loaded.cas()));

        return written.cas();
    }
}
```

On CAS mismatch, **do not switch to `upsert`**. If the command allows retries, reload the body/CAS and re-evaluate preconditions; if the API requires `If-Match` for a specific snapshot, return a conflict per contract.

### 8.3. Equivalent Spring Data Path: Query IDs, Then `findById`

Once `CourseCapacityRepository` returns a list of IDs via a valid projection, the service can do:

```java
public CourseCapacityDocument reserveByKnownId(
        String id, String trustedTenantId, int units, String actor) {

    CourseCapacityDocument fresh = repository
        .findById(id)
        .orElseThrow();

    if (!trustedTenantId.equals(fresh.getTenantId())) {
        throw new SecurityException("Wrong tenant");
    }
    if (fresh.getVersion() == null) {
        throw new IllegalStateException("Entity is missing CAS");
    }

    fresh.reserve(units, actor);
    return repository.save(fresh);
}
```

This illustrates a method inside a service holding `repository`. Even though the candidate query confirmed the course was `OPEN`, preconditions must still be rechecked inside `fresh.reserve(...)`.

**When you already know the ID, you rarely need SQL++ to look up that document again.** Key-based KV access is simpler, avoids index dependencies, and eliminates extra steps.

## 9. Where Can CAS Be Lost Even When SQL++ Selects Both ID and CAS?

A typical pipeline:

```mermaid
flowchart LR
    A["SQL++ SELECT"] --> B["QueryResult row"]
    B --> C["Converter / projection"]
    C --> D["Entity or DTO"]
    D --> E["Service domain method"]
    E --> F["save/replace"]
    B -. "May contain CAS metadata" .-> C
    C -. "Mapping dropped CAS?" .-> G["version=null/0"]
    G --> H["Accidental insert or lost update guard"]
```

There are at least four places where metadata gets lost:

1. **`SELECT` omits CAS:** the row never contained metadata.
2. **Wrong alias convention:** `META(c).cas AS cas` is selected, yet the mapper does not know which field holds `@Version` metadata.
3. **Projection/DTO drops version:** the query returned CAS, yet the returned object discards the token.
4. **Copy/serialization drops version:** the entity originally had CAS, yet was reconstructed via constructor/builder before `save`.

### 9.1. Arbitrary Aliases Are Not Equivalent to `@Version` Mapping

Example:

```sql
SELECT META(c).cas AS version,
       c.courseCode,
       c.remainingSeats
FROM `learning`.`training`.`course_capacity` AS c;
```

This produces a **SQL++ row with a `version` column**. Never assume Spring Data treats it as `CourseCapacityDocument`'s version metadata simply because the name matches the Java field.

Spring Data Couchbase's entity converter uses specific metadata conventions. In entity queries, prefer the `SELECT` generated by `#{#n1ql.selectEntity}`, or verify the exact metadata aliases expected by your dependency when writing custom queries.

### 9.2. If Handling SQL++ Rows with CAS Manually, Control Data Types

With the SDK you might write:

```sql
SELECT META(c).id  AS documentId,
       META(c).cas AS observedCas,
       c.remainingSeats
FROM `learning`.`training`.`course_capacity` AS c
WHERE c.courseCode = $courseCode;
```

When extracting `observedCas`, never pass it through a JSON number in a browser because 64 bits can exceed JavaScript's safe integer limit. In Java, when reading JSON query rows into `long`, verify the representation/decoder used by your SDK version and avoid `double`.

More importantly: **having CAS from a row does not make a partial row safe for full-document `replace`**. For updates, prefer KV `get` by ID for full body + CAS, or use an appropriate single-field API with proper conditions.

### 9.3. A Metadata Mapping Verification Procedure

Whenever adding a custom repository query returning entities:

1. Create a test document via SDK/repository.
2. `GET` the document with the SDK and save `GetResult.cas()` as the reference.
3. Run the entity query.
4. Assert `@Id` matches the key and `@Version` is non-null.
5. With no intervening writers, verify the entity's CAS bit-pattern matches the SDK read for the same version.
6. Modify the document via another writer.
7. Save the queried entity and assert the stale update is rejected.
8. Re-read the document to confirm the newer writer's update **was not lost**.

Comparing CAS in step 5 is meaningful only when the test ensures no mutation happened between the two reads.

## 10. Query Consistency Does Not Replace CAS

SQL++ uses indexes to locate matching documents. Depending on configuration and scan consistency, a query may not immediately reflect the latest mutation in the index.

For example:

```text
T0: Query index sees status=OPEN
T1: Another writer updates status=CLOSED
T2: Query filtering status=OPEN may observe unexpected visibility
T3: Service uses query result and tries to reserve
```

Handle these two concerns **independently**:

- **Query visibility / scan consistency:** does the query observe recent updates through the index?
- **Write concurrency / CAS:** is the document still at the read version at mutation time?

Even with stronger scan consistency, another writer can still update **after the query returns and before the service calls `save`**. CAS at write time remains mandatory.

### 10.1. What Does `REQUEST_PLUS` Solve?

In the Couchbase Java SDK, `QueryScanConsistency.REQUEST_PLUS` can be used on SQL++ queries when the index must catch up to mutations prior to the query according to that mode's semantics.

Example:

```java
import com.couchbase.client.java.query.QueryScanConsistency;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

var result = cluster.query(
    statement,
    queryOptions()
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        .parameters(params));
```

This assumes `cluster`, `statement`, and `params` are prepared in the service. Stronger scan consistency can increase query latency; use it only when read-after-write visibility is required and trade-offs are understood.

**Do not mistake `REQUEST_PLUS` for data locking or a transaction.** It does not freeze documents after the query returns, and it never replaces CAS.

### 10.2. Revalidating Business Predicates

When querying for "classes with open seats", the result is only a **candidate list at a point in time**. When reserving, re-GET and verify:

```text
tenantId valid?
status still OPEN?
published still true?
remainingSeats still >= requested?
CAS of this snapshot still matches at write time?
```

If any condition no longer holds, return a business error or pick another candidate per policy; never use a fresh CAS to push through a calculation made from an old row.

## 11. Query Results Flowing Through DTOs, Events, or HTTP: Preserving Version Semantics

A GET endpoint may return data for a user to edit:

```http
GET /api/courses/java-101

HTTP/1.1 200 OK
ETag: "opaque-cas-token"
Content-Type: application/json

{"courseCode":"java-101","remainingSeats":2}
```

On PUT/PATCH, the client sends:

```http
PATCH /api/courses/java-101
If-Match: "opaque-cas-token"
Content-Type: application/json

{"remainingSeats":1}
```

`"opaque-cas-token"` is a placeholder; the API must define safe CAS encoding/decoding. For JavaScript clients, keep the token as a string rather than a 64-bit JSON number.

Distinguish **two contracts**:

### 11.1. Commands Applied to the Latest State

For instance, a worker says "reserve one more seat if available". The service can `GET` the latest document, recheck preconditions, recompute, and `save` with CAS. On CAS mismatch, it may retry the full cycle with bounded attempts and idempotency.

Here the initial query result is used solely to **find candidates**; passing an old CAS through the client is not necessary.

### 11.2. Commands Modifying Only the Version the User Viewed

An admin form says "save only if the document is still identical to when I opened the page". The service must check the token the client received on GET:

1. Receive `If-Match` from the client.
2. Read the current entity and CAS.
3. Verify current CAS matches the client token.
4. Apply edits onto the newly read full entity.
5. Save with CAS to block writers intervening between check and write.
6. If tokens differ or `save` hits a CAS conflict, return a precondition error, typically `412 Precondition Failed`.

**Mistake:** ignoring the client's ETag, calling `findById` to grab the latest CAS, and saving the old form's payload. That CAS is technically current yet still overwrites changes the user never saw.

### 11.3. Does a Summary DTO Need CAS?

If the DTO is **display-only** and commands always recompute from the current snapshot, carrying CAS is unnecessary.

If the DTO backs **conditional editing**, expose an explicit version token (typically via `ETag`) and enforce matching. Even when a token is returned, **never** construct a persistence entity directly from the DTO and call `save`; load the full entity, verify the client token, and write with CAS.

## 12. Avoiding CAS Loss in Mappers, Builders, and Immutable Entities

Seemingly harmless code can strip `@Version`:

```java
// Read entity has version c0.
CourseCapacityDocument loaded =
    repository.findById(id).orElseThrow();

// Anti-pattern: building a new object from only a few fields.
CourseCapacityDocument copy = new CourseCapacityDocument(
    loaded.getId(),
    loaded.getTenantId(),
    loaded.getCourseCode(),
    loaded.getRemainingSeats());

// copy.getVersion() == null, no longer holds snapshot c0.
repository.save(copy);
```

For versioned entities, `save` may take the **insert** path when version is `null`/`0`, or fail because the document already exists. If another write path uses `upsert`, you risk lost updates and wiping out uncopied fields.

### 12.1. Control Mapping at Persistence Boundaries

| Transformation | Risk | Recommended Policy |
| --- | --- | --- |
| Entity → DTO → entity | Drops ID/CAS/fields absent from DTO | Never save DTOs as persistence entities |
| MapStruct mapping new object | Fails to copy `@Version` | Use controlled update-in-place |
| Lombok builder/copy | Drops version or resets to null | Test snapshot copying; use object returned by `save` |
| Java record / immutable copy | Omits CAS in copy constructor | Use only with verified mapping |
| JSON serialize then deserialize | Version metadata not inside JSON body | Do not treat JSON round-trips as persistence snapshots |
| Query projection interface | Holds only requested fields | Never treat a projection as a full entity |
| SDK JSON object from `SELECT` | Missing conditional-write metadata | Re-GET or handle CAS explicitly |

### 12.2. Invoke Domain Methods on the Loaded Entity

Prefer:

```java
CourseCapacityDocument current =
    repository.findById(id).orElseThrow();

current.reserve(1, "admin-7");

CourseCapacityDocument saved = repository.save(current);
```

If immutable entities are needed, preserve version as supported by Spring Data Couchbase and use **the returned instance** from `save`, since the framework may return a new instance carrying the fresh CAS. Never increment `version` manually.

## 13. Multi-Row Queries: Consistency Is Per Document, Not Set-Wide

A query may return 100 documents:

```sql
SELECT META(c).id AS documentId, c.courseCode
FROM `learning`.`training`.`course_capacity` AS c
WHERE c.tenantId = $tenantId
  AND c.status = "OPEN";
```

There is no single CAS guarding **all 100 documents together**. Each document has its own version token, and other writers can mutate individual documents after the query returns.

If the application loops through entities and calls `save`:

```text
Entity 1 -> updated successfully
Entity 2 -> updated successfully
Entity 3 -> CAS mismatch
Entity 4 ... 100 -> not yet processed
```

You cannot assume updates 1–2 automatically roll back when 3 fails. Independent batch loops need partial-success policies, per-item retries, and idempotency. When **all** changes must commit together, consider Couchbase distributed transactions via supported APIs.

### 13.1. CAS Does Not Enforce Query-Wide Global Invariants

Suppose the rule is "keep total allocated seats across all classes at or below 100". Two workers can query the entire set, each update a different document, and **every individual CAS check passes** — yet the global sum invariant breaks.

This is a cross-document anomaly like **write skew**. Enforcing it requires transactions, coordinating aggregates, or a different model — not per-row CAS alone.

### 13.2. Do Not Hold Query Snapshots for Too Long

A batch reading 10,000 rows and processing them sequentially can leave later rows' CAS tokens stale before the writer reaches them.

Ways to reduce contention:

- Paginate or process in small chunks.
- Shorten the window between `GET` and mutation.
- Query only IDs, then KV `GET` right before writing.
- Avoid unnecessary external API calls or heavy CPU work between read and write.
- Bound retries and measure conflict/hot-key rates.

**Shortening snapshot hold times does not replace CAS**, yet keeps conflict rates manageable.

## 14. `CouchbaseTemplate` and Native SQL++: Verify the Mapping Path

Repositories are only one style. Projects may use:

- `CouchbaseTemplate` or fluent entity operations.
- `@Query` on repositories.
- Native SQL++ via `Cluster.query(...)`.
- Couchbase Java SDK `Collection.get(...)`.
- Reactive repositories and the Reactive SDK.

Not every path handles metadata and `@Version` identically.

### 14.1. Questions Every Custom Query Must Answer

1. Does the row contain the actual document ID?
2. Does the row contain CAS metadata?
3. Does the converter load CAS into `@Version`, or only into a DTO property?
4. Does the row contain the full document or only a projection?
5. Is the type discriminator needed for proper class mapping present?
6. Which bucket/scope/collection does the query hit?
7. Does the entity write back to that exact collection?
8. Does `save` genuinely enforce optimistic locking or execute an unconditional write?
9. After a successful write, how does the new CAS propagate back to the service?
10. Do writers outside mapping (SDK, SQL++ `UPDATE`, jobs) honor the policy?

### 14.2. Contract Table to Keep in Your Test Suite

| Read Path | Write Path | What Must Be Verified |
| --- | --- | --- |
| Repository `findById` | Repository `save` | `@Version` is used for CAS |
| Repository `@Query(selectEntity)` | Repository `save` | Query returns valid ID and CAS |
| DTO query projection | KV `GET` then CAS `replace` | `GET` fetches full body/CAS; predicates rechecked |
| Native SQL++ row with `META().cas` | SDK `replace` with `cas(...)` | Accurate CAS conversion and no partial-body overwrite |
| `CouchbaseTemplate` entity query | Template entity write | Mapper and overload genuinely enforce optimistic locking |
| Reactive repository query | Reactive `save` | Version carried in publisher; retries re-read |
| Direct SQL++ `UPDATE` | Bypasses entity mapping | Needs its own concurrency policy |

Replacing `#{#n1ql.selectEntity}` with a custom query **must be treated as a change requiring tests**, never a harmless optimization.

## 15. Reactive Queries and Update Pipelines

In the Reactive API, CAS plays the exact same role. A publisher emits entities with `@Version`, and `save` enforces optimistic locking when mapping and write paths support it.

Reactive repository example:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveCapacityRepository
        extends ReactiveCouchbaseRepository<CourseCapacityDocument, String> {
}

public final class ReactiveCapacityService {
    private final ReactiveCapacityRepository repository;

    public ReactiveCapacityService(ReactiveCapacityRepository repository) {
        this.repository = repository;
    }

    public Mono<CourseCapacityDocument> reserveById(
            String documentId,
            String trustedTenantId,
            int units,
            String actor) {

        return repository.findById(documentId)
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Document does not exist")))
            .flatMap(entity -> {
                if (!trustedTenantId.equals(entity.getTenantId())) {
                    return Mono.error(
                        new SecurityException("Wrong tenant"));
                }
                if (entity.getVersion() == null) {
                    return Mono.error(
                        new IllegalStateException("Missing CAS"));
                }

                entity.reserve(units, actor);
                return repository.save(entity);
            });
    }
}
```

This pattern fetches by ID, making it easy to guarantee body and version come together in one entity. If a reactive query returns `Flux<CourseCapacityDocument>`, verify CAS metadata maps cleanly onto **every element**.

### 15.1. `retryWhen` Must Wrap a Fresh Read, Not Just the Stale Save

```java
import java.time.Duration;
import org.springframework.dao.OptimisticLockingFailureException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<CourseCapacityDocument> reserveWithRetry(
        String id, String tenant, int units, String actor) {

    return Mono.defer(() ->
            reserveById(id, tenant, units, actor))
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(20))
                .filter(OptimisticLockingFailureException.class::isInstance)
                .onRetryExhaustedThrow(
                    (spec, signal) -> signal.failure()));
}
```

This illustrates a method inside the service containing `reserveById` above. Resubscription re-runs the full GET–validate–modify–save cycle. Never wrap **only** `repository.save(staleEntity)` in a retry.

If the API uses client `If-Match`, **never accept a newer CAS to override the version the user saw**. For idempotency-sensitive requests, never blindly retry timeouts with unknown commit status.

### 15.2. Query Result Publishers Can Resubscribe

A reactive pipeline can re-run a SQL++ query and produce a different candidate set. Never generate a new operation ID, create an order, or send an email inside a resubscribable branch without idempotency.

A query result carrying CAS does not make subscriptions "exactly once"; it only guards a conditional mutation against the version read during that specific subscription.

## 16. Direct SQL++ `UPDATE` Does Not Automatically Inherit `@Version`

A SQL++ statement:

```sql
UPDATE `learning`.`training`.`course_capacity` AS c
SET c.remainingSeats = c.remainingSeats - 1
WHERE c.tenantId = $tenantId
  AND c.courseCode = $courseCode;
```

is a **separate mutation path**. A Java entity's `@Version` annotation in Spring Data **is not automatically injected** into arbitrary `UPDATE` queries.

Check carefully:

- Does the `UPDATE` check `remainingSeats >= 1` and `status = "OPEN"`?
- Does it guard against stale versions the client viewed?
- How many documents did it update?
- Does it prevent duplicate deductions when a request retries?
- Do query/index/transaction semantics match the consistency level required?

Never assume that just because SQL++ updates a single field directly, the business logic is automatically concurrency-safe.

### 16.1. When Conditional Mutation by CAS Is Needed, KV Is Usually Clearer

For a known document ID:

```java
GetResult observed = collection.get(key);
JsonObject body = observed.contentAsObject();

validateBusinessRules(body);

JsonObject updated = computeUpdatedBody(body);

collection.replace(
    key,
    updated,
    replaceOptions().cas(observed.cas()));
```

This pseudocode shows the KV flow, assuming the helper methods and variables exist. Passing the `CAS of the exact validated body` is far more straightforward than crafting complex conditional SQL++ `UPDATE` statements.

When query-based mutations are unavoidable, verify the exact query contract, metadata conditions, consistency, and write behavior of your Couchbase version with integration tests rather than guessing.

## 17. TTL, Delete/Recreate, and Stale Query Results

Documents can have TTLs. Between query return and service save:

```text
T0: SQL++ query returns K with CAS c0
T1: K expires via TTL or is deleted
T2: Service attempts to update K based on c0
```

A CAS-checked `replace` can report **document not found**, not necessarily just a CAS mismatch.

If a document is recreated under the same ID, that may be a **new business lifecycle**. Never force a stale query snapshot onto the new lifecycle by stripping CAS, nulling `version`, or upserting.

Likewise, a query might return the ID of a document moved across collections or migrations. Because CAS belongs to a document version in a specific keyspace, make sure readers and writers target the exact same bucket/scope/collection.

### 17.1. Version Does Not Replace Expiry

- CAS: checks whether the version is still current at write time.
- TTL: determines when the document expires.
- Durability: persistence/replication guarantees required for the mutation.

A CAS-valid `save`/`replace` **does not guarantee** expiry is preserved per business policy; check the appropriate preserve-expiry API/options in your SDK or mapping layer.

## 18. Integration Testing: Proving CAS Flows from SQL++ to `save`

To know whether a custom query genuinely preserves CAS, test against real Couchbase and your exact dependencies. Unit tests mocking `repository.find...` cannot prove the converter maps metadata properly.

### 18.1. Test 1 — Entity Queries Must Populate ID and CAS

JUnit 5 skeleton:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class CapacityQueryVersionIntegrationTest {

    // Real fixture injects repository into the test class.
    private CourseCapacityRepository repository;

    @Test
    void queryEntityMustContainIdAndCas() {
        String key = "course-capacity::test::query-cas-001";

        repository.save(
            new CourseCapacityDocument(
                key, "test", "query-cas-001", 2));

        CourseCapacityDocument item = repository
            .findByTenantAndStatus("test", "OPEN")
            .stream()
            .filter(c -> key.equals(c.getId()))
            .findFirst()
            .orElseThrow();

        assertEquals(key, item.getId());
        assertNotNull(item.getVersion());
        assertNotEquals(0L, item.getVersion().longValue());
    }
}
```

This is an **illustrative test skeleton**, not runnable standalone: configure Spring, collection, index, repository bean, and cleanup. When running SQL++ immediately after insert, control **scan consistency / index visibility**; never confuse "query hasn't indexed the document yet" with "CAS failed to map".

### 18.2. Test 2 — Stale Queried Entities Must Be Rejected on `save`

Steps:

1. Create `K`.
2. Query entity `K` and keep instance `A` with CAS `c0`.
3. Use another writer (KV or repository) to advance `K` to `c1`.
4. Invoke a domain method on stale `A`.
5. Call `save(A)` and assert optimistic locking failure.
6. `GET` again and verify body `c1` remains intact and unoverwritten by `A`.

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

class StaleQueryEntityIntegrationTest {
    private CourseCapacityRepository repository;

    @Test
    void staleEntityFromQueryMustNotOverwrite() {
        String id = "course-capacity::test::query-stale-001";

        repository.save(
            new CourseCapacityDocument(
                id, "test", "query-stale-001", 2));

        CourseCapacityDocument fromQuery = repository
            .findByTenantAndStatus("test", "OPEN")
            .stream()
            .filter(item -> id.equals(item.getId()))
            .findFirst()
            .orElseThrow();

        CourseCapacityDocument other =
            repository.findById(id).orElseThrow();

        other.reserve(1, "worker-B");
        repository.save(other); // New CAS, 1 seat remaining.

        fromQuery.reserve(1, "worker-A");

        assertThrows(
            OptimisticLockingFailureException.class,
            () -> repository.save(fromQuery));

        CourseCapacityDocument finalState =
            repository.findById(id).orElseThrow();

        assertEquals(1, finalState.getRemainingSeats());
        assertEquals("worker-B", finalState.getUpdatedBy());
    }
}
```

The test must query the entity **before** writer B saves. If A queries after B, A receives the new CAS and fails to reproduce a stale snapshot.

### 18.3. Test 3 — Projections Must Never Overwrite Full Bodies

1. Create a document with `status`, `published`, `updatedBy`, and required fields.
2. Run a partial query selecting only `courseCode` and `remainingSeats`.
3. Assert the DTO holds accurate display fields.
4. Have the update command `GET` the full entity/JSON body fresh — **never** save the DTO as an entity.
5. After the write, assert unmodified fields remain intact.
6. Add a concurrent writer and confirm no changes are lost.

### 18.4. Test 4 — Metadata Aliases and Converters

If the project writes `SELECT META(c).id AS __id, META(c).cas AS __cas, c.*` manually:

- Assert `@Id` and `@Version` are populated.
- Assert type discriminator/field mapping succeeds without errors.
- Assert CAS from the query matches KV CAS for the same version when uncontended.
- Assert a stale write is rejected.
- Retest compatibility after any Spring Data upgrade.

Never assert merely that "the query ran without error"; a query can return valid SQL rows while **the converter fails to capture CAS**.

### 18.5. Mandatory Test Matrix

| Case | Expected Result |
| --- | --- |
| `findById` on versioned entity | Valid ID and CAS |
| `@Query(selectEntity)` entity | Valid ID and CAS |
| Custom `SELECT` missing CAS | Fails fast or uses DTO; never saves |
| Custom `SELECT` with wrong alias | Test catches converter missing version |
| Partial projection into DTO | No direct DTO save path exists |
| Full entity query then another writer edits | Stale save is rejected |
| ID-only query → KV `GET` → CAS `replace` | Update is protected |
| Candidate's status changed after query | Revalidation blocks invalid command |
| Query index slightly behind | Visibility governed by explicit policy |
| 64-bit CAS over HTTP | No precision loss |
| Builder/copy strips version | Test catches it; no blind save |
| SQL++ `UPDATE` outside repository | Stale repository detects CAS mismatch |
| Document expires via TTL | Not-found handled explicitly |
| Multi-document batch | Partial success/transaction handled |
| Reactive publisher resubscribes | No duplicate side effects; fresh CAS on retry |
| Wrong tenant/collection | No cross-tenant or wrong-collection write |
| Ambiguous mutation timeout | Reconciled/idempotent; never guessed |

## 19. Observability and Operations

When records are discovered via SQL++ and written via repositories/KV, monitor both the query and write paths:

- **Query mapping failures:** entities missing ID or CAS after custom `SELECT`.
- **Optimistic conflict rate:** `OptimisticLockingFailureException` / `CasMismatchException` by use case.
- **Read-to-write latency:** how long query snapshots sit before `save`.
- **Query consistency latency:** delays introduced by scan consistency and indexing.
- **Index staleness symptoms:** rate of candidates returned by queries that fail revalidation on KV `GET`.
- **Retry counts:** retries with business revalidation and budget-exhaustion counts.
- **Partial projection writes:** audits flagging any code paths saving from DTOs.
- **Hot document keys:** frequency of multiple workers updating one key.
- **TTL/not-found:** documents vanishing after query.
- **Idempotency outcomes:** how duplicate requests or timeouts reconcile.
- **Data invariants:** zero negative seats, zero backward transitions, zero dropped required fields.

Example internal log event:

```text
event=query_entity_metadata_missing
operation=capacity.reserve
mapping=SpringDataCouchbaseEntity
hasDocumentId=true
hasCas=false
requestId=<correlation-id>
```

Never log sensitive raw payloads, internal tokens, or PII-containing IDs unless permitted by policy. Observability should cleanly separate **mapping bugs** from **legitimate concurrency conflicts**.

### 19.1. When Should You Change the Architecture?

If a query loads thousands of entities and holds CAS tokens for a long time before saving, high conflict rates signal a design change is needed:

- Query for IDs only, and KV `GET` right before mutating.
- Split processing into small batches.
- Avoid rewriting huge full documents when the sub-document API fits.
- Use atomic counters where invariants allow.
- Use transactions or right-sized aggregates when invariants span multiple documents.
- Use queues or per-key serialization for hot documents.

Never "solve" high conflicts by dropping CAS or overwriting stale data with a freshly fetched version.

## 20. Case Study Exercise: Listing Classes with Open Seats

An admin page displays classes:

```text
Course A: remainingSeats=2, status=OPEN
Course B: remainingSeats=1, status=OPEN
Course C: remainingSeats=0, status=CLOSED
```

The system currently runs a custom query:

```sql
SELECT c.courseCode, c.remainingSeats
FROM `learning`.`training`.`course_capacity` AS c
WHERE c.tenantId = $tenantId
  AND c.remainingSeats > 0;
```

After an admin picks A, the controller builds a new entity from that row and calls `repository.save`. Meanwhile, another worker books the last seats of A.

**Questions:**

1. Does the current query return document ID and CAS?
2. Why can the subsequent `save` still cause a lost update even though `remainingSeats=2` was accurate at query time?
3. If you add `META(c).cas AS cas`, does that guarantee Spring Data's `@Version` maps properly?
4. Since the row contains only two fields, what happens if you save it as a full entity?
5. If you switch to `#{#n1ql.selectEntity}`, what must integration tests verify before trusting the result for updates?
6. If you switch to `SELECT RAW META(c).id` followed by `findById`, which preconditions must be revalidated?
7. If the query uses `REQUEST_PLUS`, is CAS still required on the write step?
8. If a client carries a stale ETag, may the server fetch the latest CAS and save the stale payload?
9. If the document expires via TTL after the query, how does not-found differ from CAS mismatch?
10. If multiple classes must update in one batch, does each class's CAS create an all-or-nothing transaction?

**Hints:** the initial query lacks ID and CAS; partial projections are never full persistence entities. Adding CAS under an arbitrary alias does not guarantee converter metadata binding. Prefer supported entity-selection or ID-only queries followed by KV `GET`. Even stronger scan consistency leaves a post-read race window; CAS is still needed on mutations. `If-Match` APIs must honor the version the client saw. TTL and multi-document updates need separate policies.

## 21. Pre-Query-to-Update Checklist

1. Have you verified whether the query returns a **full entity** or just a projection/DTO?
2. Does the query return the real document ID from the right collection?
3. Does the query return CAS and does the Spring Data converter bind it to `@Version`?
4. Do you check `version != null` and non-zero for existing entities?
5. When writing raw SQL++, have you verified metadata aliases against your **exact dependency version**?
6. For repository `@Query`, have you considered `#{#n1ql.selectEntity}` and `#{#n1ql.filter}`?
7. Are type mapping/discriminators and keyspaces consistent with the entity?
8. Do you avoid passing partial DTOs directly into repository `save`?
9. Do mappers, builders, serialization, and copy helpers preserve CAS and full bodies when needed?
10. When queries only find candidates, do you perform a KV `GET` before writing and revalidate predicates?
11. Does the CAS passed to the mutation belong to the **exact same snapshot** as the validated body and conditions?
12. Do you avoid fetching the latest CAS to force-save a stale payload?
13. In the SDK, do you pass `replaceOptions().cas(observed.cas())`?
14. In Spring Data, does the entity use `@Version` and save along a supported mapping path?
15. Is query scan consistency chosen for read requirements rather than **confused with locking**?
16. Do edit APIs preserve the client's viewed version token with `If-Match` when required?
17. Are CAS conflicts distinguished from not-found, TTL, duplicate keys, and ambiguous-commit timeouts?
18. Do commands enforce idempotency when HTTP retries could repeat business effects?
19. Do multi-entity batches define partial-success policies or use transactions?
20. Do reactive retries re-read and revalidate rather than resaving stale entities?
21. Are there integration tests for queried entity ID/CAS and stale-update rejection?
22. Are there tests ensuring unmodified fields survive when going from projection to update?
23. Are metrics tracking query mapping failures, conflict rates, and read-to-write windows?
24. Do all SDK, SQL++, and repository write paths follow one consistent concurrency policy?

## References

- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): repositories, SQL++ queries, SpEL entity selection, metadata mapping, and optimistic locking.
- [Spring Data Couchbase — Querying](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository-queries.html): derived queries, `@Query`, and entity/projection results.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `CouchbaseTemplate`, entity operations, and mapping conventions.
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `GetResult` body/CAS and conditional mutations.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): query parameters, result rows, and scan consistency.
- [Couchbase SQL++ Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): `META()`, `SELECT`, `UPDATE`, and query semantics.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): atomicity when updates span multiple documents.

## Conclusion

**When using SQL++ query results to update Couchbase documents, preserve identity, CAS, and all fields that must not be lost.** A query returning only `courseCode` and `remainingSeats` may work for displaying a list, yet it is never a safe snapshot for `save`. In Spring Data Couchbase, `@Version` must be mapped from the entity query's CAS; for repository `@Query`, prefer entity selection such as `#{#n1ql.selectEntity}` and verify `@Id`/`@Version` are populated. When queries are used purely to find candidates, a cleaner pattern is **SQL++ for IDs → KV `GET` full body + CAS → revalidate business rules → conditional `replace`/`save`**. Scan consistency does not replace CAS; a valid token on a partial payload still drops fields; and conflicts, TTL, HTTP `If-Match`, retries, idempotency, and multi-document transactions each require dedicated policies. Above all, **prove with integration tests that CAS travels intact from the read right into the update mutation**.
