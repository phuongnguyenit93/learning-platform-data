# Changing `@TypeAlias`, Type Information, and Java Class Names in Spring Data Couchbase

## 1. Why Can Renaming a Java Class Break Stored Data?

A Spring Data Couchbase application initially uses an entity:

```java
package com.acme.learning.domain;

@Document
public class LearnerDocument {
    // ...
}
```

After refactoring, the class moves to a new package:

```java
package com.acme.learning.persistence.document;

@Document
public class LearnerProfileDocument {
    // ...
}
```

The source code may compile cleanly, yet **documents in Couchbase do not change just because a class or package name changed**. If the converter stores type metadata using the fully qualified Java class name, older documents may contain:

```json
{
  "_class": "com.acme.learning.domain.LearnerDocument",
  "tenantId": "acme",
  "learnerId": "learner-17",
  "displayName": "Minh Anh",
  "active": true
}
```

When the new app declares `@TypeAlias("learner")`, newly written documents may carry:

```json
{
  "_class": "learner",
  "tenantId": "acme",
  "learnerId": "learner-17",
  "displayName": "Minh Anh",
  "active": true
}
```

The name `_class` is **illustrative of the type discriminator in a typical Spring Data Couchbase configuration**; the type key can be customized via mapping configuration. Always verify the actual JSON/type mapper configuration before writing a migration.

Risks:

1. Converters fail to resolve metadata pointing to a deleted old Java class.
2. Repository queries filtering by the new type alias **fail to select documents still carrying the old FQCN**.
3. Nested polymorphic values still hold legacy FQCNs even after the root changes.
4. SDK raw JSON writers may overwrite or drop type metadata because they do not know Spring Data conventions.
5. Old and new binaries writing concurrently flip the stored type value back and forth.
6. A migration job not using CAS can overwrite concurrent business updates.

**Changing `@TypeAlias`, a class name, or a package is a storage-contract change, not merely a Java refactor.**

This lesson belongs to the **Evolution and Migration** chapter of the `SPRING_DATA_COUCHBASE` module: building Couchbase access layers with Spring Data document mapping, Repositories, `CouchbaseTemplate`, SQL++, buckets/scopes/collections, indexes, TTL, CAS, transactions, and Reactive APIs.

### 1.1. Objectives

After this lesson, learners can distinguish type metadata from `schemaVersion`/CAS/document IDs, explain `@TypeAlias` and mapping contexts, assess impacts on Repository queries and nested types, design durable aliases, coordinate multi-binary rollouts, write CAS-safe migrations, and test SDK/Template/reactive paths.

## 2. Identifiers That Must Never Be Mixed Up

```text
Bucket/scope/collection : learning.training.learners
Document ID             : learner::acme::learner-17
Business documentType   : learner
Stored type metadata    : _class = "learner"
Schema version          : schemaVersion = 2
CAS                     : opaque token managed by Couchbase
Java class              : com.acme.learning.persistence.LearnerDocument
```

| Value | Role | Auto-updates on Java class rename? |
| --- | --- | --- |
| Bucket/scope/collection | Physical document location | No |
| `@Id` / document key | Document identifier within collection | No |
| `documentType` | Business object kind | No |
| Stored type metadata, e.g. `_class` | Helps converter resolve Java type | Existing docs do not change |
| `schemaVersion` | Business JSON structural version | No |
| CAS/`@Version` | Protects mutations from stale writes | Changes only on mutation |
| Java FQCN | Class identity in the JVM | Yes when refactored |

**An alias is not `schemaVersion`.** A learner can keep `_class="learner"` across `schemaVersion` 1 → 2 → 3. Conversely, converting an FQCN into an alias may leave `schemaVersion` unchanged when business fields stay the same.

**An alias is not CAS.** CAS is managed by Couchbase for conditional writes; it is not a timestamp, schema version, or counter. Spring Data maps CAS via `@Version` when routed through supporting mapping paths.

**An alias is not authorization.** A query filtering the right type still must authenticate tenant/caller and verify read/write permissions.

## 3. `@TypeAlias` and Decoupling Stored Types From Java Names

Spring Data Commons provides:

```java
import org.springframework.data.annotation.TypeAlias;

@TypeAlias("learner")
public class LearnerDocument {
}
```

With a supporting converter/type mapper, the alias `"learner"` can be stored instead of an FQCN like `"com.acme.learning.persistence.document.LearnerDocument"`.

Illustrative entity:

```java
package com.acme.learning.persistence.document;

import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
@TypeAlias("learner")
public class LearnerDocument {

    @Id
    private String id;

    @Version
    private Long casVersion;

    private Integer schemaVersion;
    private String documentType;
    private String tenantId;
    private String learnerId;
    private String displayName;
    private boolean active;
    private Instant updatedAt;

    protected LearnerDocument() {
        // For Spring Data mapping.
    }

    public LearnerDocument(
            String id, String tenantId, String learnerId,
            String displayName) {
        if (id == null || id.isBlank() ||
            displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("Invalid ID or name");
        }

        this.id = id;
        this.schemaVersion = 2;
        this.documentType = "learner";
        this.tenantId = tenantId;
        this.learnerId = learnerId;
        this.displayName = displayName;
        this.active = true;
        this.updatedAt = Instant.now();
    }

    public String getId() { return id; }
    public Long getCasVersion() { return casVersion; }
    public Integer getSchemaVersion() { return schemaVersion; }
    public String getTenantId() { return tenantId; }
    public String getDisplayName() { return displayName; }

    public void rename(String nextName) {
        if (nextName == null || nextName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        displayName = nextName;
        updatedAt = Instant.now();
    }
}
```

The annotations separate responsibilities:

- `@Document`: Spring Data Couchbase entity.
- `@TypeAlias("learner")`: stored type identity when supported by the type mapper.
- `@Version`: CAS metadata for optimistic locking.
- `@Id`: document key, independent of the alias.
- `schemaVersion`: business JSON field; must never be used as `@Version`.

### 3.1. Refactoring a Class While Keeping Its Alias

Old version:

```java
package com.acme.learning.domain;

@Document
@TypeAlias("learner")
public class LearnerEntity {
}
```

New version:

```java
package com.acme.learning.persistence;

@Document
@TypeAlias("learner")
public class LearnerDocument {
}
```

Because the stored identity remains `"learner"`, changing the class or package may not require rewriting every JSON document. However, verify that the mapping context **registers the new class** and reads documents carrying the existing alias.

Putting an annotation on an unscanned class absent from the mapping context does not guarantee the converter will resolve the alias.

### 3.2. Choosing Stable Aliases

Use aliases with durable domain meaning, such as `learner`, `enrollment`, `course-capacity`. Avoid:

- Sharing the same alias across non-equivalent mapped types.
- Embedding Java packages, release years, or tenant names in aliases.
- Reusing an old alias for a type with completely different semantics.
- Changing an alias value merely because a Java class was renamed.
- Letting SDKs/clients pass arbitrary class names to instantiate types dynamically.

An alias must be managed as a **data contract**, with a registry and compatibility tests across applications sharing the collection.

## 4. Stored Type Key: `_class` Is Only One Configuration

In the example:

```json
{
  "_class": "learner",
  "schemaVersion": 2,
  "documentType": "learner",
  "tenantId": "acme"
}
```

- `_class` is a JSON field recognized by the mapping framework when configured that way.
- CAS is external metadata outside the JSON body, not `_class`.
- `META(d).id` in SQL++ is the document ID, not the stored type.
- `schemaVersion` describes the JSON layout; the alias identifies the Java type.
- `documentType` is business-managed; it may match the alias string, yet serves a different role.

If a project renames the type key from `_class` to `kind` via a custom mapper, queries/migrations hardcoding `_class` will break. **Renaming the type key and changing alias values are two separate migrations**; avoid combining them unnecessarily.

### 4.1. Adding an Annotation Does Not Rewrite Legacy Documents

```java
@TypeAlias("learner")
```

executes no mutation against Couchbase. Documents already storing an FQCN keep that value until a writer or migration deliberately rewrites them.

## 5. Mapping Context and Type Resolution

When reading an alias, the converter must know which Java type corresponds to it. Entities must be discovered by the mapping context via entity scanning configuration, initial entity sets, repository domain types, or whatever mechanism matches your dependency version.

Suppose:

```text
learning-service:
  @TypeAlias("learner") LearnerDocument is registered.

analytics-service:
  Uses only LearnerSummary DTO.
  Does not register the LearnerDocument subtype in its context.
```

You cannot assume `analytics-service` will deserialize a nested object with alias `"learner"` the same way `learning-service` does simply because both use Spring Data.

### 5.1. Reflection Does Not Replace Integration Tests

```java
TypeAlias typeAlias =
    LearnerDocument.class.getAnnotation(TypeAlias.class);
```

only proves the annotation is present on the class. You need integration tests that:

1. Boot the actual Spring Data Couchbase context.
2. Save the entity.
3. Call SDK GET on the raw body to inspect stored keys/values.
4. Read it back via Repository and Template.
5. Query by business fields to verify type filtering.
6. Read nested subtypes when polymorphic fields exist.

## 6. Repository Queries and Type Filters

Spring Data Couchbase provides entity-selection and type-filtering mechanisms in supporting versions, commonly written as:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface LearnerRepository
        extends CouchbaseRepository<LearnerDocument, String> {

    @Query(
        "#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
        "AND tenantId = $1")
    List<LearnerDocument> findByTenantId(String tenantId);
}
```

This snippet illustrates the intent of using framework-supported SpEL entity selection/type filtering; verify exact syntax and generated SQL++ against your deployed dependency.

If the resulting query is equivalent to:

```sql
SELECT META(d).id AS documentId,
       d.learnerId, d.tenantId
FROM `learning`.`training`.`learners` AS d
WHERE d._class = "learner"
  AND d.tenantId = $tenantId;
```

then a document carrying `_class="com.acme.learning.domain.LearnerDocument"` **does not match the filter**, even though the document exists.

The SQL++ above **illustrates the phenomenon**, not exact SQL++ promised by the framework. Actual metadata SELECT aliases, type filters, and keyspace names depend on your mapping configuration and version.

### 6.1. Two Distinct Failures: Materialization vs. Query Selection

- **Mapping failure:** the reader finds K, but the converter cannot resolve the stored type.
- **Query filtering failure:** the SQL++ query omits K because it filters by the new type alias.

Therefore, test both `findById` and derived/custom queries. Direct KV GET may see a body while a repository query returns zero rows; conversely, raw SQL++ may return a row that the Java converter fails to materialize.

### 6.2. Indexes Can Also Depend on the Discriminator

```sql
CREATE INDEX idx_learner_type_tenant
ON `learning`.`training`.`learners`(_class, tenantId);
```

Existing indexes or partial indexes may only target the legacy FQCN. During rollout, inspect `EXPLAIN` plans and latency for both old and new aliases; never drop legacy indexes while readers or jobs still depend on them.

## 7. Refactoring Risk Matrix

| Change | Stored metadata | Risk | Mitigation |
| --- | --- | --- | --- |
| Rename package/class, keep stable alias | `learner` | Mapping context/type registration | Test read/write; rewrite not required |
| Rename class when no alias existed | Old FQCN | Cannot resolve old class | Bridge reader + migration |
| Add `@TypeAlias` after years | FQCN and alias coexist | Mixed stored identities | Expand–migrate–contract |
| Change alias value | Old alias remains in database | Queries/mapping miss or fail | Metadata migration |
| Change type key | Two metadata keys across eras | Converter inspects wrong key | Custom mapper/reader |
| Rename nested subtype class | Old nested type metadata | Root reads ok, child fails | Inventory nested paths and test |
| Merge/split entity types | Multiple aliases/collections | Ambiguity or data loss | Transform + transaction/workflow |
| Change scope/collection | Different keyspace | Accessing wrong document | Separate copy/cutover |

Do not change alias, `schemaVersion`, document ID, and collection in the same release without a complete migration and rollback plan.

## 8. Polymorphism: A Valid Root Type Can Still Fail on Nested Types

An enrollment document may contain a property declared via an interface or abstract class:

```java
public interface NotificationChannel {
}

@TypeAlias("channel-email")
public record EmailChannel(String address)
        implements NotificationChannel {
}

@TypeAlias("channel-sms")
public record SmsChannel(String phone)
        implements NotificationChannel {
}
```

This illustrates the Java structure; converter requirements for registering mapped types, nested polymorphism, and constructors depend on your entity model and Spring Data version. Not every nested object requires a discriminator when the declared type is unambiguous.

Inside an object graph, you might encounter:

```json
{
  "_class": "enrollment",
  "enrollmentId": "reg-91",
  "notificationChannel": {
    "_class": "com.acme.learning.notify.EmailChannel",
    "address": "masked@example.org"
  }
}
```

If you only convert the root alias to `"enrollment"` while refactoring `EmailChannel`, the converter can still fail on the nested property. Inventory and test type metadata at every nested path that carries discriminators, including lists/maps, abstract/interface properties, and subclasses.

**Never** blindly search-and-replace every FQCN-like string in JSON: some fields store class names for logging or configuration rather than converter type discriminators.

### 8.1. Never Instantiate Arbitrary Classes From Data

Avoid passing untrusted type strings from JSON to `Class.forName(rawTypeFromJson)` to instantiate objects dynamically. Restrict resolution to mapper-registered types and an application allowlist. Unknown aliases must be flagged/quarantined intentionally.

## 9. When Do You Actually Need to Change an Alias?

If a class already has a stable alias, **keeping the existing alias** when renaming the Java class is usually the lowest-risk choice.

Consider changing an alias only for clear data-driven reasons, such as:

- The old alias collides across multiple mapped types.
- The alias is misleading or was overloaded for two distinct document types.
- Standardizing an alias registry across services sharing data.
- The business domain type genuinely changed with a corresponding migration.

| Scenario | Preferred direction |
| --- | --- |
| Rename class, old alias is stable | Keep alias; test new mapping context |
| Rename class while storing FQCN | Bridge reader + metadata backfill |
| Add alias for the first time on multi-year data | Retain FQCN read support until migrated |
| Change alias purely for naming taste | Consider keeping it unchanged |
| Change mapper type key | Separate migration; do not conflate with changing alias value |
| Split one type into multiple entities | Converter/data transform + transactions if needed |
| Move collections | Copy/cutover, not just editing the type key |

## 10. Case Study: From Legacy FQCN to a Stable Alias

Legacy document:

```json
{
  "_class": "com.acme.learning.domain.LearnerEntity",
  "documentType": "learner",
  "schemaVersion": 1,
  "tenantId": "acme",
  "learnerId": "learner-17",
  "displayName": "Minh Anh"
}
```

Target document:

```json
{
  "_class": "learner",
  "documentType": "learner",
  "schemaVersion": 1,
  "tenantId": "acme",
  "learnerId": "learner-17",
  "displayName": "Minh Anh"
}
```

**`schemaVersion` stays 1**, because this example only updates stored type metadata. If business layout also changes (e.g., flat name to nested profile), run a separate schema migration with its own validation and tests.

Convention:

```text
LEGACY  : _class = "com.acme.learning.domain.LearnerEntity"
CURRENT : _class = "learner"
UNKNOWN : _class MISSING, NULL, or not in allowlist
```

Rollout goals:

1. Bridge readers understand both LEGACY and CURRENT.
2. New writers emit only CURRENT after all required readers are compatible.
3. Backfill LEGACY → CURRENT with CAS.
4. Quarantine/investigate UNKNOWN values without guessing.
5. Contract only after zero legacy remains and a safe rollback target exists.

### 10.1. One Annotation Does Not Automatically Create Multi-Alias Mapping

Do not assume `@TypeAlias("learner")` automatically maps **multiple historical FQCNs/aliases** onto one Java class. Depending on version and requirements, you can:

- Temporarily retain legacy classes/mappings.
- Implement a custom type mapper or reading converter.
- Use an SDK raw JSON adapter with a type allowlist.
- Use SQL++ projections for inventory and read-only views.
- Copy to a new collection when structural changes are large.

Custom converters must be tested with ID/CAS, subtypes, discriminators, mistyped fields, and write paths. A read-only DTO is not a complete persistence entity ready for save.

## 11. Expand–Migrate–Contract for Stored Type Metadata

```mermaid
flowchart TD
    A["Inventory stored aliases/FQCNs and consumers"] --> B["Expand: reader understands legacy + current"]
    B --> C["Test Repository queries, mapping, subtypes"]
    C --> D["Switch writers to canonical alias"]
    D --> E["Backfill type metadata with CAS"]
    E --> F{"Remaining legacy docs or old writers?"}
    F -->|Yes| G["Scan/reconcile, continue batches"]
    G --> E
    F -->|No| H["Contract: drop legacy mappings/queries/indexes"]
    H --> I["Keep rollback target able to read new alias"]
```

### 11.1. Expand: Inventory and Deploy Readers First

Before writing new type metadata:

1. Confirm the actual type key in JSON, including custom mappers.
2. Count FQCNs/aliases at root and across nested polymorphic paths.
3. Inventory Repository, Template, SDK, SQL++, and reactive readers/writers.
4. Inventory queries with `#{#n1ql.filter}`, hardcoded aliases, or partial indexes.
5. Stop SDK writers from freely upserting old document bodies.
6. Audit background jobs, consumers, offline clients, and rollback binaries.
7. Deploy bridge readers to every service that may read new documents.
8. Run integration tests over legacy, current, and unknown type data.

Only when all running readers understand CURRENT (or within a controlled cutover window) should you turn on canonical-alias writes.

### 11.2. Migrate: Protect Data When Updating Metadata

```text
SQL++ query finds legacy IDs
        |
        v
KV GET latest raw JSON and CAS
        |
        v
Verify old type, documentType, tenant, keyspace
        |
        v
Update only stored type metadata on full JSON
        |
        v
KV REPLACE with CAS and TTL preservation policy
        |
        +-- success: checkpoint
        +-- CAS mismatch: fresh GET, revalidate, bounded retry
        +-- timeout: reconcile
        +-- not found: lifecycle policy
```

If both application writers and migration honor CAS, the job cannot silently overwrite newer bodies from stale snapshots. However, if an unguarded SDK writer still performs unconditional upserts, it can downgrade the alias after migration.

### 11.3. Contract: Required Evidence

- Zero legacy documents remain after verified index/plan scans and reconciliation.
- No writers remain that recreate legacy values.
- Nested subtype metadata has been inventoried.
- New queries/indexes work and no consumers depend on the old type.
- Permitted rollback binaries still understand the canonical alias.
- A runbook exists for any unknown metadata appearing after cutover.

Never conclude `COUNT=0` is enough if the query uses an index that skips MISSING values or if an old writer can still recreate legacy documents afterward.

## 12. Using SQL++ for Inventory Rather Than Masking Legacy Data

Query to summarize stored values:

```sql
SELECT d._class AS storedType,
       COUNT(*) AS documentCount
FROM `learning`.`training`.`learners` AS d
WHERE d.documentType = "learner"
GROUP BY d._class;
```

Inspect MISSING/NULL type keys and other document types if sharing the collection. The query above is accurate only when `_class` is the real type key and the `documentType` filter covers all legacy data.

Query to find candidate IDs:

```sql
SELECT RAW META(d).id
FROM `learning`.`training`.`learners` AS d
WHERE d._class = $legacyType
  AND d.documentType = "learner";
```

Bind `$legacyType` to the verified legacy FQCN; never concatenate user input into the statement. Keep bucket/scope/collection names fixed via configuration/allowlists.

**Queries return candidate IDs without locking documents.** Before mutating, re-fetch body + CAS via KV GET and verify the stored type.

### 12.1. MISSING and NULL Can Be Missed

A query `WHERE d._class = "learner"` finds only CURRENT; it does not tell you how many documents have:

- Different legacy FQCNs.
- `_class IS MISSING`.
- `_class IS NULL`.
- Mistyped type metadata.
- Legacy nested subtype FQCNs.
- Other document types in the same collection.

Index definitions can omit documents missing the indexed field. Inspect `EXPLAIN`, index definitions, and real sample documents.

### 12.2. Be Careful With OFFSET

Backfills shrink the legacy set as they run:

```sql
SELECT RAW META(d).id
FROM `learning`.`training`.`learners` AS d
WHERE d._class = $legacyType
LIMIT 100 OFFSET 100;
```

Once the first page flips to CURRENT, applying OFFSET on the shrinking legacy set can **skip documents**. Prefer keyset pagination / ID partitioning with checkpoints, or repeat scans until legacy writers stop.

Illustrative keyset example (requires a matching index and query plan):

```sql
SELECT RAW META(d).id
FROM `learning`.`training`.`learners` AS d
WHERE d._class = $legacyType
  AND META(d).id > $lastId
ORDER BY META(d).id
LIMIT $batchSize;
```

If an older writer creates a legacy document with an ID smaller than the cursor, that pass may miss it; schedule a final reconciliation sweep.

### 12.3. Query Consistency Is Not CAS

Scan consistency controls index visibility per API contract, yet another writer can modify a document immediately after SELECT. Only a final CAS-guarded mutation protects the job from overwriting a stale snapshot.

## 13. Single-Document SDK Migration With CAS

Java SDK example assuming the confirmed type key is `_class`:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class LearnerAliasMigration {

    private static final String LEGACY =
        "com.acme.learning.domain.LearnerEntity";
    private static final String CURRENT = "learner";

    private final Collection learners;

    public LearnerAliasMigration(Collection learners) {
        this.learners = learners;
    }

    public boolean migrateOnce(String documentId) {
        GetResult observed = learners.get(documentId);
        JsonObject body = observed.contentAsObject();

        Object storedType = body.get("_class");

        if (CURRENT.equals(storedType)) {
            return false;
        }
        if (!LEGACY.equals(storedType)) {
            throw new IllegalArgumentException(
                "Stored type is not in allowlist");
        }

        if (!"learner".equals(body.getString("documentType"))) {
            throw new IllegalArgumentException("Not a learner");
        }
        if (!documentId.startsWith("learner::")) {
            throw new IllegalArgumentException(
                "ID is outside migration namespace");
        }

        // Preserve business fields and schemaVersion; update only type.
        body.put("_class", CURRENT);

        learners.replace(
            documentId,
            body,
            replaceOptions()
                .cas(observed.cas())
                .preserveExpiry(true));

        return true;
    }
}
```

Policies:

- Keyspaces come from trusted configuration; an ID prefix alone is not complete authorization.
- Convert only LEGACY to CURRENT; never guess unknown aliases.
- Preserve the full body and unknown fields instead of building partial JSON.
- Do not bump `schemaVersion=2` if the business layout did not change.
- Take CAS from the exact GET that read the body.
- Preserve expiry when required by business rules and supported by the SDK/version; always test TTL.
- On CAS mismatch, re-read rather than fetching a new CAS for the old body.

### 13.1. Bounded Retries and Revalidation

```java
import com.couchbase.client.core.error.CasMismatchException;

public boolean migrateWithRetry(String id) {
    final int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return migrateOnce(id);
        } catch (CasMismatchException conflict) {
            if (attempt == maxAttempts) {
                throw conflict;
            }
            // Production: backoff, jitter, overall deadline.
        }
    }

    throw new IllegalStateException("Unreachable branch");
}
```

This example method belongs to the same class as `migrateOnce`. Each attempt re-fetches via GET, re-checks type/ID/tenant, and replaces with CAS. Commit-ambiguous timeouts or deleted documents must be handled differently from CAS conflicts.

### 13.2. Timeline When an App Writer Interleaves

```mermaid
sequenceDiagram
    participant M as Migration
    participant A as Application Writer
    participant C as Couchbase
    M->>C: GET K, legacy type
    C-->>M: body v0, CAS c0
    A->>C: SAVE K, CAS c0
    C-->>A: OK, CAS c1
    M->>C: REPLACE type=current, body v0, CAS c0
    C-->>M: CasMismatchException
    M->>C: Fresh GET
    C-->>M: body v1, CAS c1
```

Because CAS does not match, migration never overwrites A's update. However, if another SDK writer runs an unconditional upsert after migration, it can still downgrade the alias; enforce the concurrency contract across **all writers**.

## 14. Sub-Document Mutations: Patch Only the Metadata Path, Keep CAS

When the goal is purely changing one type field in JSON, sub-document operations can avoid rewriting the whole body. Still, if migration ran GET to verify `documentType`, schema, and stored type, the final mutation must protect **that same snapshot**.

SDK example (assumes a class holding `learners`, `LEGACY`, `CURRENT`):

```java
import java.util.List;
import com.couchbase.client.java.kv.MutateInSpec;

import static com.couchbase.client.java.kv.MutateInOptions.mutateInOptions;

var observed = learners.get(documentId);
var body = observed.contentAsObject();

if (!LEGACY.equals(body.getString("_class"))) {
    throw new IllegalStateException("Not legacy type");
}
if (!"learner".equals(body.getString("documentType"))) {
    throw new IllegalStateException("Not a learner");
}

learners.mutateIn(
    documentId,
    List.of(MutateInSpec.replace("_class", CURRENT)),
    mutateInOptions().cas(observed.cas()));
```

The snippet above is not a standalone Java file: `learners`, `documentId`, and constants must exist in scope. Verify appropriate expiry-preservation and durability options when using `mutateIn`.

Without CAS:

```java
learners.mutateIn(
    documentId,
    List.of(MutateInSpec.upsert("_class", CURRENT)));
```

represents a **different** contract: it can flip the type after a reader observed an older version, or mutate a document that another app already changed to an unrelated kind. Do not drop CAS merely for a smaller payload.

### 14.1. Multi-Spec on a Single Document

If type metadata appears at two verified paths inside the same document, a multi-spec `mutateIn` can update those paths atomically at the document level. However, if a path is missing/mistyped or belongs to a nested property unrelated to Spring Data metadata, handle mutations according to your exact schema/mapper rules.

**Sub-document operations do not form a transaction across two different documents**, nor do they resolve retried migration commands after timeouts.

### 14.2. Do Nested Types Also Need Migration?

Only when nested metadata actually holds a legacy value used by converters. Updating root `_class` and nested `notificationChannel._class` may need distinct rules per object type; never run a blind script rewriting every property named `_class` without verifying meaning.

## 15. Multiple Writers on One Document: Repository, Template, and SDK

When a Repository saves an entity with `@Version`, each save updates CAS. An SDK migration also updates CAS even if it only touches type metadata.

```mermaid
sequenceDiagram
    participant R as Repository
    participant M as SDK Migration
    participant C as Couchbase
    R->>C: GET learner K
    C-->>R: body v0, CAS c0
    M->>C: GET learner K
    C-->>M: legacy type, CAS c0
    M->>C: REPLACE type=learner, CAS c0
    C-->>M: OK, CAS c1
    R->>C: SAVE loaded entity, @Version c0
    C-->>R: Optimistic conflict
    Note over R,C: Stale Repository does not overwrite new type metadata
```

A Repository holding an entity loaded before migration may hit an optimistic locking conflict after the job updates `_class`. That protection is intentional. When retrying the command, reload the entire entity and rerun business validation; **never clear `@Version` or switch to upsert to force a save**.

### 15.1. Unconditional SDK Upserts Can Break Migration

Another interleaving:

```text
T0 Old SDK writer GET K, type=FQCN, CAS c0
T1 Migration REPLACE type=learner, CAS c0 -> c1
T2 Old SDK writer UPSERT old body without CAS -> c2, type reverts to FQCN
```

Migration reports success, yet the alias is downgraded moments later. Increasing migration retries cannot fix this; retire or update old writers so every writer honors the storage contract.

### 15.2. Template Entity Save Does Not Cover Every API

`CouchbaseTemplate.save(entity)` can use Spring Data mapping and optimistic locking on versioned entities, whereas custom/fluent updates, direct SDK calls, or application-written SQL++ UPDATEs can have different semantics.

Every write path must answer:

| Question | Why? |
| --- | --- |
| Does it target the exact bucket/scope/collection and key? | Same ID in another collection is a different document |
| Does the read path materialize both old and new aliases? | Prevents type-mapper failures |
| Does the entity hold CAS in `@Version`? | Prevents stale updates |
| Does the final mutation pass CAS? | Prevents time-of-check/time-of-use races |
| Does it serialize the full body? | Prevents dropping unknown fields/type metadata |
| Can the writer downgrade the alias? | Prevents regressions after backfill |
| Does it honor TTL and durability? | Prevents unintended lifecycle changes |
| Do queries filter by alias? | Prevents documents from “disappearing” in search |

Never assume “we use Spring Data” implies native SQL++ statements or SDK mutations automatically enforce `@Version`.

## 16. Bridge Reader: Accept Only Stored Types in an Allowlist

A compatibility reader can inspect raw JSON via the SDK when Spring Data converters can no longer resolve old FQCNs. It checks type metadata before building a canonical **read model**.

```java
import com.couchbase.client.java.json.JsonObject;

public record LearnerView(
    String tenantId,
    String learnerId,
    String displayName,
    boolean legacyStoredType
) {}

public final class LearnerTypeCompatibilityReader {

    private static final String LEGACY =
        "com.acme.learning.domain.LearnerEntity";
    private static final String CURRENT = "learner";

    private LearnerTypeCompatibilityReader() {}

    public static LearnerView from(JsonObject body) {
        Object type = body.get("_class");
        boolean legacy = LEGACY.equals(type);
        boolean current = CURRENT.equals(type);

        if (!legacy && !current) {
            throw new IllegalArgumentException(
                "Unsupported stored type");
        }

        if (!"learner".equals(body.getString("documentType"))) {
            throw new IllegalArgumentException("Not a learner");
        }

        String tenant = body.getString("tenantId");
        String id = body.getString("learnerId");
        String name = body.getString("displayName");

        if (tenant == null || tenant.isBlank() ||
            id == null || id.isBlank() ||
            name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                "Missing required learner field");
        }

        return new LearnerView(tenant, id, name, legacy);
    }
}
```

This example handles **type identity**, not full `schemaVersion` v1/v2 conversion. If the business schema changed at the same time, add `schemaVersion`-aware normalization with explicit validation. Readers must never assume an old class shares the exact same field layout as the new class if real data differs.

### 16.1. Never Save `LearnerView` as an Entity

```text
SDK GET -> LearnerView for display only
                |
                v
         build partial entity and save   [WRONG]
```

The view lacks full fields, CAS, type metadata, and expiry. If the service needs to mutate the document, read the full body/metadata and write via a CAS-safe adapter or verified Spring Data entity mapping.

### 16.2. Compatibility Layers Must Enforce Tenant Isolation

```java
LearnerView view =
    LearnerTypeCompatibilityReader.from(rawBody);

if (!trustedTenantId.equals(view.tenantId())) {
    throw new SecurityException("Wrong tenant");
}
```

Having type `"learner"` grants no caller privileges. When keys derive from requests, enforce tenant checks on both key construction and document body/canonical ID policy.

### 16.3. Unknown Types Must Never Be Downcast

If a reader encounters `_class="learner-v3"` or an unexpected FQCN, never treat it as `learner` and re-serialize the body. It may be a future version or an unrelated document; treat it as unsupported, quarantined, or read-only per contract.

## 17. Reactive SDK: Non-Blocking Metadata Updates With CAS

Reactive migrations follow the same read–validate–write discipline. Reactive Couchbase Java SDK example:

```java
import java.time.Duration;

import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class ReactiveLearnerAliasMigration {
    private static final String LEGACY =
        "com.acme.learning.domain.LearnerEntity";
    private static final String CURRENT = "learner";

    private final Collection learners;

    public ReactiveLearnerAliasMigration(Collection learners) {
        this.learners = learners;
    }

    public Mono<Boolean> migrate(String id) {
        return Mono.defer(() ->
                learners.reactive().get(id)
                    .flatMap(observed -> {
                        JsonObject body = observed.contentAsObject();
                        Object type = body.get("_class");

                        if (CURRENT.equals(type)) {
                            return Mono.just(false);
                        }
                        if (!LEGACY.equals(type) ||
                            !"learner".equals(
                                body.getString("documentType"))) {
                            return Mono.error(
                                new IllegalArgumentException(
                                    "Unsupported stored type"));
                        }

                        body.put("_class", CURRENT);

                        return learners.reactive().replace(
                                id, body,
                                replaceOptions()
                                    .cas(observed.cas())
                                    .preserveExpiry(true))
                            .thenReturn(true);
                    }))
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(30))
                    .filter(CasMismatchException.class::isInstance)
                    .onRetryExhaustedThrow(
                        (spec, signal) -> signal.failure()));
    }
}
```

This pipeline executes **at most two retries after the initial attempt** and does not yet include batch concurrency bounds or an overall request deadline. It intentionally retries only `CasMismatchException` and re-runs the full GET → validate → replace cycle.

When processing thousands of IDs with `Flux.flatMap`, bound concurrency and batch sizes. Never run unbounded Reactive retries against a hot key, and never place email, payment, or non-database side effects inside a block that can resubscribe.

### 17.1. Never Swallow Errors as Legacy Aliases

Wrong:

```java
return migration.migrate(id)
    .onErrorReturn(true);
```

This turns authorization failures, malformed JSON, wrong types, not-found errors, and timeouts into fake migration successes. Classify errors properly and emit metrics or route to a dead-letter/review queue.

## 18. TTL, Durability, and Expired Documents

Replacing type metadata is still a mutation. If SDK calls or options alter expiry, documents with TTLs can have their lifetimes unintentionally extended or shortened.

Therefore:

- Verify SDK documentation and version behavior for `preserveExpiry(true)` on `replace` or equivalent options on `mutateIn`.
- Test documents with short TTLs, long TTLs, and no TTL.
- Never “resurrect” an expired document by falling back to upsert.
- Evaluate bucket/scope/collection max-TTL policies and retention rules.
- Ensure migration never violates deletion requests or tombstone lifecycles.

```text
T0 Migration GET K -> old body, CAS c0
T1 K expires via TTL / is deleted
T2 REPLACE K with CAS c0 -> not-found or API error
```

This is not necessarily a CAS mismatch. Never clear `@Version` to null to recreate a document when the operation is update-only.

### 18.1. CAS Does Not Replace Durability

CAS prevents stale writes; durability specifies persistence/replication guarantees per SLA and API. A successful CAS metadata update does not by itself mean every replica holds that state at your required durability level.

## 19. Error Handling and Ambiguous Outcomes

| Error | Semantics | Handling |
| --- | --- | --- |
| `CasMismatchException` | Read version changed | Fresh GET, revalidate, bounded retry |
| Spring `OptimisticLockingFailureException` | Entity stale per mapping | Never save stale body; reload/merge or report conflict |
| `DocumentNotFoundException` | Document vanished, TTL/deleted/wrong keyspace | Follow lifecycle policy; do not auto-insert |
| Unknown alias / wrong type key | Stored type unrecognized | Quarantine / compatibility rule |
| Nested subtype mapping error | Child type metadata cannot decode | Inspect object graph/converters |
| SQL++ query misses row | Type filter/index/visibility issue | Compare raw KV against SQL++ predicates |
| Permission/authorization | Caller not allowed | Never retry like CAS |
| Timeout/ambiguous outcome | Mutation may have committed | Reconcile instead of assuming failure |
| Schema validation error | Data contract mismatch | Supervised repair/quarantine |

### 19.1. Do Not Treat Ambiguous Timeouts Like CAS Mismatches

Suppose a migration replace succeeded on the server, yet the response was lost on the network:

```text
T0 GET K legacy CAS c0
T1 REPLACE K type=current CAS c0
T2 Server may have committed, CAS c1
T3 Client timeout
```

Re-read the document:

1. If the stored type is now CURRENT and the body is valid → metadata migration goal achieved.
2. If still LEGACY → consider retrying after validation.
3. If UNKNOWN or deleted → investigate per policy.
4. If old writers can still downgrade the type, do not declare completion from a single check.

An **idempotent target state** makes jobs re-runnable, yet does not eliminate the need for post-timeout reconciliation while multiple writers are active.

## 20. Rolling Deployment and Binary–Metadata Matrix

| Binary | Read legacy FQCN | Read new alias | Write FQCN | Write alias |
| --- | --- | --- | --- | --- |
| A1 legacy | Yes | Not guaranteed | Yes | No |
| A2 bridge | Yes | Yes | Only if transition contract allows | Yes |
| A3 alias-only | Not guaranteed | Yes | No | Yes |

Recommended sequence:

1. Deploy A2 bridge readers everywhere reads happen.
2. Confirm A1 writers have stopped or are blocked from downgrading.
3. Switch writers to the target alias.
4. Backfill legacy documents with CAS while monitoring unknown values.
5. Once all docs and writers are current, consider deploying A3.
6. Remove compatibility code only when rollback targets can still read the new alias.

**Compatible reads do not equal compatible writes.** An A2 instance can read both shapes while an A1 writer still upserts old FQCN bodies onto migrated documents.

### 20.1. Code Rollback Differs From Data Rollback

Once `_class="learner"` has been written, rolling back to A1 (which only knows the FQCN) can render data unreadable. Safe rollback requires:

- A rollback binary that still supports the new alias; or
- A proven, CAS-guarded, lossless down-migration plan; or
- Temporary traffic routing to avoid incompatible readers.

Never assume flipping the alias back is harmless when Java classes or business schemas have also changed. Exact inverse conversions may not exist if entities were split or merged.

### 20.2. Post-Deploy Contingency Plan

Maintain feature flags to disable write-new-alias and pause backfill, dashboards tracking document counts by type value, read-only inventory scripts, runbooks for unknown aliases, and tested backups/snapshots with recovery procedures.

Never attempt a “hotfix” by deleting `_class` from JSON so Repositories can read again unless that mapping contract has been thoroughly tested.

## 21. Multi-Document Migrations or Collection Moves

When only updating type metadata in a single document, CAS or CAS-guarded sub-document mutations suffice. Yet when refactoring splits a learner into profile and preferences:

```text
learner::acme::learner-17
    ↓
learner-profile::acme::learner-17
learner-preferences::acme::learner-17
```

CAS on the original document does not ensure both inserts in the new collections commit together. Distinguish:

- **Single document:** CAS / `mutateIn` with business guards.
- **Multiple documents within one transaction boundary:** Couchbase distributed ACID transactions where supported.
- **Multiple systems beyond Couchbase:** sagas, outbox, reconciliation, and downstream idempotency.

Never assume a raw SDK KV call outside the transaction context joins the transaction just because it lives in the same Java method; use supported transaction-aware APIs.

### 21.1. Transaction Callbacks Can Re-Run

Never send emails, invoke payment gateways, or generate new operation IDs inside a retryable callback. Keep a stable ID for the logical migration/operation, and write to an outbox within the transaction when events must fire after commit.

## 22. Impact on APIs and Caches

A public API should not expose raw `_class` or Java FQCNs to clients merely for front-end convenience unless it is a deliberately designed contract. Exposing persistence type metadata couples public APIs to internal classes and complicates future refactoring.

Caches and read models may hold data serialized from old entity types. After renaming:

- Cache codecs may still depend on the Java class name.
- Message/event serializers may embed separate type discriminators.
- Offline clients may send older payloads.
- Search indexes or ETL pipelines may also store FQCNs.

These are **distinct contracts** from the Couchbase type mapper. Never conflate them; inventory every boundary and migrate each systematically.

## 23. Security and Boundaries of Type Metadata

Type metadata never replaces authorization checks, schema validation, or data retention:

- Never accept arbitrary Java class names from clients as valid aliases.
- Never infer tenant permissions from class names.
- Never log raw JSON containing PII when converters fail.
- Never allow migrations to cross into wrong collections just because a document carries an unfamiliar type field.
- Never automatically recreate deleted or TTL-expired documents.
- Never use an alias as an idempotency key; every logical operation still needs a proper operation ID.

A safe adapter combines a type allowlist, business identity checks, tenant verification, and CAS on updating mutations.

## 24. Integration Tests: Proving Spring Data Writes and Reads the Right Alias

Unit tests inspecting annotations alone cannot prove stored types, converters, or repository queries work properly. Test against a real Couchbase instance with the exact dependencies and type-mapper configuration used by the application.

### 24.1. Test A — Writing a New Entity With the Canonical Alias

Illustrative JUnit 5 skeleton:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class LearnerAliasIntegrationTest {

    // Real test fixtures must inject the repository and SDK Collection
    // pointing to the same bucket/scope/collection, with test cleanup.
    private LearnerRepository repository;
    private com.couchbase.client.java.Collection sdkCollection;

    @Test
    void newEntityUsesStableAlias() {
        String id = "learner::test::alias-001";

        repository.save(
            new LearnerDocument(
                id, "test", "alias-001", "Minh Anh"));

        var observed = sdkCollection.get(id);
        var raw = observed.contentAsObject();

        // Assertion below applies when the type key is configured as "_class".
        assertEquals("learner", raw.getString("_class"));

        var loaded = repository.findById(id).orElseThrow();
        assertEquals(id, loaded.getId());
        assertNotNull(loaded.getCasVersion());
    }
}
```

This is an **integration skeleton** without Spring bootstrapping, index setup, or cleanup. Adjust the `_class` assertion if your project configures a different type key. Verify not just annotations, but the **actual stored JSON after saving**.

### 24.2. Test B — How Can Legacy Documents Be Read?

Setup steps:

1. Use the SDK to insert raw learner JSON with stored type = old FQCN.
2. Run Repository `findById`.
3. Run derived/custom Repository queries by `tenantId`.
4. Run raw SQL++ / SDK GET to verify the document truly exists.
5. Classify clearly whether failures are **mapping failures** or **query-filter failures**.
6. After adding the bridge reader, repeat and assert against the contract.

Never assume `findById` and queries behave identically; they follow different read paths.

If Repository queries do not yet support the FQCN, tests can **intentionally prove legacy rows are skipped** prior to migration, then re-test after adding compatibility or backfilling. A test asserting only `0` rows returned is never proof that the document was deleted.

### 24.3. Test C — Renaming a Java Class Without Changing the Alias

When you can retain a fixture document with `_class="learner"` produced by the previous binary:

1. Load the fixture with the new binary/class.
2. Assert business data fields match.
3. Assert `@Version`/CAS was populated.
4. Save a valid edit via the Repository.
5. Call SDK GET again and verify the canonical alias and unknown fields remain intact per contract.
6. Repeat using filtered/type-discriminated queries on a live collection.

Run this test in CI especially on pull requests that move packages/classes or upgrade Spring Data Couchbase versions.

## 25. Migration Integration Tests: CAS Must Not Drop Concurrent Updates

A deterministic test flow:

1. SDK inserts raw legacy learner JSON.
2. Migration GETs snapshot c0 without writing yet.
3. Another writer GET/replaces the document with CAS c0, updates `displayName`, producing c1.
4. Migration attempts REPLACE of the old body with the updated alias using CAS c0.
5. Expect `CasMismatchException`.
6. Migration re-reads c1 and retries.
7. Final GET: canonical alias, **the new writer's `displayName` is intact**, and `schemaVersion` did not change unintentionally.

Illustrative code testing the stale mutation guard:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import org.junit.jupiter.api.Test;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

class AliasCasRaceIntegrationTest {
    private Collection sdkCollection;

    @Test
    void staleAliasMigrationCannotOverwriteBusinessUpdate() {
        String id = "learner::test::alias-race-001";

        JsonObject legacy = JsonObject.create()
            .put("_class",
                "com.acme.learning.domain.LearnerEntity")
            .put("documentType", "learner")
            .put("schemaVersion", 1)
            .put("tenantId", "test")
            .put("learnerId", "alias-race-001")
            .put("displayName", "Minh Anh");

        sdkCollection.insert(id, legacy);

        var migrationRead = sdkCollection.get(id);
        var businessRead = sdkCollection.get(id);

        var businessBody = businessRead.contentAsObject();
        businessBody.put("displayName", "Minh Anh B");
        sdkCollection.replace(
            id, businessBody,
            replaceOptions().cas(businessRead.cas()));

        var staleMigrationBody =
            migrationRead.contentAsObject();
        staleMigrationBody.put("_class", "learner");

        assertThrows(
            CasMismatchException.class,
            () -> sdkCollection.replace(
                id,
                staleMigrationBody,
                replaceOptions().cas(migrationRead.cas())));

        var latest = sdkCollection.get(id).contentAsObject();
        assertEquals(
            "Minh Anh B", latest.getString("displayName"));
        assertEquals(
            "com.acme.learning.domain.LearnerEntity",
            latest.getString("_class"));
    }
}
```

This test verifies **the stale attempt is blocked**; the subsequent retry migrating the alias to canonical is a separate test case. Fixtures must generate isolated keys, clean up afterward, and run only in test environments. Never use CAS-less `upsert` in the final mutation of a race test, as that defeats what is being tested.

### 25.1. Test D — Nested Type Metadata

Create an `enrollment` document with a legacy nested channel. Test at least:

- Canonical root alias paired with an old nested class name.
- Bridge reader or custom converter reading the subtype properly where supported.
- Once nested migration completes, new converters materialize `EmailChannel`/`SmsChannel` cleanly.
- Unknown nested subtypes are rejected/metered rather than mapped to a random class.
- Lists containing multiple subtypes lose no elements on write.
- Converter tests check more than just root `_class`.

### 25.2. Test E — Alias Collision

In mapping-context tests, intentionally declare two mapped types sharing the same alias to verify the ambiguous mapping fails or is caught. Never test this against production. The goal is enforcing **alias uniqueness** via configuration checks and code review rather than developer memory.

### 25.3. Test F — Same ID in a Different Collection

Create a learner with ID K in collection A and another document with ID K in collection B. Verify a migration job targeting A modifies only A. A “successful” update on the wrong collection is far worse than an ordinary CAS mismatch.

### 25.4. Test G — TTL

Create a legacy document with an expiry:

- Run CAS migration with preserve-expiry enabled.
- Verify expiration remains within test tolerance.
- Let the document expire between GET and REPLACE, confirming update-only logic does not resurrect it.
- Never treat correcting `schemaVersion`/alias as justification to extend retention.

### 25.5. Regression Matrix

| Case | What to verify |
| --- | --- |
| Save entity with `@TypeAlias` | Exact raw stored type value |
| Read canonical alias | Materializes expected class |
| Read legacy FQCN | Bridge handles or errors per explicit policy |
| Derived queries with old/new types | No documents skipped during support window |
| Custom `@Query` with `#{#n1ql.filter}` | Matching type filter and index |
| FQCN class moves packages | Stable stored alias still loads cleanly |
| Change alias from `learner` to another alias | Full migration plan, not just source edits |
| Unknown root type | Never blindly downcast |
| Legacy nested subtype | Mapping/conversion verified |
| Two classes with same alias | Collision detected |
| SDK JSON missing type metadata | Not overwritten by wrong entity |
| Raw SDK writer upserts stale body | Control test for lost updates/downgrades |
| CAS conflict during migration | Business updates preserved |
| Commit-ambiguous timeout | Reconciled via GET / current state |
| Expired TTL | Never re-inserted automatically |
| Wrong tenant or collection | Out-of-scope docs never mutated |
| Bridge reader rollback | Reads canonical alias when reverted to bridge binary |
| Reactive pipeline retry | Fresh GET, no duplicated side effects |
| Move/split document | Atomicity/workflow verified |
| Index query sees only one alias | Diagnose filter/plan rather than assuming data loss |

**Do not assert exceptions alone.** Inspect the final stored body and confirm untouched fields remain intact.

## 26. Operations, Telemetry, and Migration Completion Criteria

Dashboards should track:

- Document counts by stored type value, `documentType`, and collection.
- Ratio of legacy FQCNs to canonical aliases.
- Counts of MISSING/NULL/unknown type metadata.
- Legacy nested subtypes discovered during inventory.
- Mapper/class resolution error rates and custom converter failures.
- Repository query count mismatches against raw KV/inventory scans.
- Job CAS conflicts and bounded retries.
- Timeouts, ambiguous outcomes, and reconciliations.
- Backfill throughput, checkpoint/cursor progress, batch successes/failures.
- Traffic impact: KV latency, SQL++ latency, index lag.
- TTL/lifecycle anomalies and document not-found rates.
- Legacy writers still active after cutover.
- Alias downgrade occurrences after migration.
- Requests on rollback binaries hitting compatibility branches.

Log example:

```text
event=type_alias_migration
migrationId=learner-fqcn-to-alias
sourceType=legacy-learner-fqcn
targetType=learner
outcome=CAS_CONFLICT
attempt=2
requestId=<correlation-id>
```

Avoid logging raw FQCNs if class names reveal sensitive architecture details, and never log JSON/PII such as names, phone numbers, or emails. Use correlation IDs and approved categories.

### 26.1. When Must Backfill Be Stopped?

- Converter error rates climb in reading services.
- Legacy writers keep emitting FQCNs after cutover.
- Type-filtered queries return incomplete results without a safe workaround.
- CAS conflicts degrade latency on critical user requests.
- TTLs are altered outside policy.
- Nested mappings reveal uninventoried class names.
- Signs of dropped unknown fields or `schemaVersion` downgrades appear.
- Timeouts/quarantines exceed reconcilable thresholds.

Migration jobs must support **pause/resume**, retry budgets, and a recovery runbook—never an unstoppable script that runs blindly to completion.

### 26.2. Rollback After Writing the New Alias

Rolling back to older source code that understands only FQCNs can render data unreadable. Retain a **bridge version** as the rollback target, or maintain a verified safe down-migration plan. If entities were also merged/split and schemas changed, down-migration may no longer be lossless.

Never claim a code rollback equals a data rollback; they are separate procedures.

## 27. Case Study: Renaming Learner in a Live System

A project stores 2 million learner documents. Several hundred thousand still have:

```text
_class="com.acme.learning.domain.LearnerEntity"
```

Newer documents write:

```text
_class="learner"
```

Three services are running:

- Old A1 uses Repository and understands only the FQCN.
- New A2 uses `@TypeAlias("learner")`.
- An SDK worker calls `upsert` using JSON bodies read several seconds earlier.

Additionally, some enrollments store legacy full Java class names for nested channel types.

**Questions:**

1. Why is renaming the Java class alone insufficient?
2. How does `@TypeAlias` differ from `schemaVersion` and `@Version`?
3. Why can `findById` behave differently from a query filtered by tenant?
4. If a query includes `#{#n1ql.filter}`, what can the type filter do to legacy FQCN documents?
5. Why must you verify the mapping context and class registration?
6. Should you change `"learner"` to `"learner-profile"` merely because the new class is named `LearnerProfileDocument`?
7. If the SDK upserts a stale body after migration succeeds, how can metadata get downgraded?
8. Why must migration re-GET the body and CAS before mutating?
9. Should you increment `schemaVersion` when only updating the type alias?
10. Why does a valid root alias not prove nested subtypes can be read?
11. When scanning legacy IDs, what can OFFSET skip?
12. Why shouldn't you delete the type field from every document and let converters guess?
13. How do you choose a rollback binary once canonical aliases have been written?
14. Name the mandatory integration tests before enabling write-new-alias.

**Hints:** keep aliases stable across refactors, inventory stored values, deploy bridge readers before new writers, transition all writers to a CAS concurrency contract, migrate document by document, and test queries, mappings, and nested types. Never substitute `schemaVersion` or CAS for an alias. Never roll back to an FQCN-only binary once new data exists.

## 28. Production Checklist

1. Have you confirmed that `menuLevel2` changes stored type/Java class identity rather than merely editing a business field?
2. Did you verify the actual type key rather than assuming every cluster uses `_class`?
3. Have all stored FQCNs/aliases and document types in the collection been inventoried?
4. Are alias, schemaVersion, CAS, key, and tenant kept distinct?
5. Will the target alias stay stable across future class/package renames?
6. Does any other class in the mapping context reuse the same alias?
7. Have all necessary readers registered mappings for the canonical alias?
8. Were Repository `findById` and field-based queries tested separately?
9. Were custom `@Query` methods with type filters tested against both old and new data?
10. Do SQL++ queries and indexes cover MISSING/NULL/legacy documents?
11. Have nested polymorphic object graphs been inventoried and tested?
12. Does the bridge reader enforce an allowlist and handle unknown types safely?
13. Is untrusted data blocked from instantiating arbitrary Java classes via reflection?
14. Is type metadata prevented from serving as authorization or business schemaVersion?
15. Do new writers emit the canonical alias only after readers are compatible?
16. Have old writers upserting stale bodies been fixed or blocked from downgrading?
17. Does the migration job target the right bucket/scope/collection and IDs?
18. Does migration update only the necessary type fields/paths while preserving unknown fields?
19. Does the job pass the CAS from the exact GET body on the final mutation?
20. Do CAS mismatches trigger a fresh GET, revalidation, and a retry budget?
21. Do commit-ambiguous timeouts reconcile rather than blindly declaring success or failure?
22. Are TTL and durability policies/tests aligned with your API and SDK version?
23. Are expired/deleted documents prevented from being resurrected by migration?
24. Do multi-document changes use transactions or consistent workflows when atomicity is needed?
25. Do reactive retries avoid duplicating external side effects outside Couchbase?
26. Does pagination/checkpointing avoid skipping items as the legacy set shrinks?
27. Do tests cover wrong tenant, wrong collection, legacy nested subtypes, and alias collisions?
28. Are there integration tests inspecting raw JSON after Spring Data saves?
29. Are there integration tests proving stale CAS cannot overwrite newer updates?
30. Are dashboards tracking type distribution, mapping failures, query mismatches, and downgrades?
31. Are feature flags and safe batch pause/resume controls implemented?
32. Can the rollback target still read the newly written alias?
33. Are runbooks ready for quarantining unknown types and verifying data retention?
34. Are legacy compatibility paths and indexes removed only after proving zero remaining dependencies?

## References

- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): entity mapping, type metadata, Repositories, Templates, optimistic locking, and Reactive APIs.
- [Spring Data Couchbase — Object Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity-mapping.html): mapping mechanisms from documents to Java objects.
- [Spring Data Couchbase — Repository Queries](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository-queries.html): custom queries and entity/type selection expressions.
- [Spring Data Commons — TypeAlias](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): type aliases and entity mapping contexts.
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): GET, CAS, replace, expiry, and KV errors.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): path updates and CAS conditions.
- [Couchbase SQL++ Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): metadata, WHERE/GROUP BY, and index/query semantics.
- [Couchbase Java SDK — Distributed Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): multi-document transactions when changing collections or models.
- [Project Reactor Reference](https://projectreactor.io/docs/core/release/reference/): publishers, error signals, and retries.

## Conclusion

**`@TypeAlias` stabilizes Spring Data Couchbase type information when Java class or package names change, yet it does not automatically repair stored data.** Legacy documents containing FQCNs may still be missed by new queries or fail to materialize after refactoring; those failures must be tested **separately**. When changing aliases, type keys, or Java models, distinguish stored type metadata from `schemaVersion` and CAS, ensure mapped types are registered, verify both root and nested polymorphism, deploy bridge readers before new writers, and migrate in batches with CAS and TTL policies. Never let stale SDK upserts downgrade metadata, never use queries or indexes as write locks, and never roll back to a binary unable to read the new alias. **A safe type-metadata change is one where every Repository, Template, SDK, SQL++, and Reactive path continues reading, finding, and updating the right documents without data loss.**
