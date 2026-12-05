# Limitations with Direct Writes, Bulk Updates, or Driver Access

## 1. Callbacks Only Protect Write Paths That Actually Pass Through Them

Suppose an application normalizes display names using a `BeforeConvertCallback`: `" Lan "` becomes `"Lan"`. The same application has a bulk update job using `$set`. If the job does not pass each entity through the corresponding checkpoint, the normalization callback does not automatically run on every modified record in the database.

This lesson belongs to the **Lifecycle and Callbacks** chapter of the **SPRING_DATA_COMMONS** module. The goal is to recognize the boundaries of the shared callback abstraction, understand impacts on auditing, metadata, conversion, and business rules, and choose write paths suited to each store's capabilities.

A registered callback is not a database trigger. It is invoked by a Spring Data component at a specific checkpoint along a specific processing path. Another application, a direct SQL statement, or a native driver can modify data without calling that component.

Therefore, the question to ask is: **does this operation take an input entity and pass through the mapper and corresponding callback checkpoint, or does it merely send a data-modification command to the store?**

## 2. Separating Three Layers of Responsibility

```mermaid
flowchart TD
    A[Application flow] --> B[Read or receive entity and save via callback-enabled pipeline]
    A --> C[Build query and partial update command]
    A --> D[Invoke driver or native statement]
    B --> E[Module-supported checkpoints, mapping, and callbacks]
    E --> F[Driver]
    C --> G[Map query and update if API supports it]
    G --> F
    D --> F
    F --> H[Database and actually configured constraints]
```

The three layers do not share the same scope:

| Layer | Example Responsibilities | What Cannot Be Automatically Assumed |
| --- | --- | --- |
| Application and domain | Normalization, access permissions, state transitions | Every write path calls the exact same service |
| Spring Data | Mapping, callbacks, auditing at supported checkpoints | Every write API goes through the same callback chain |
| Database | Unique indexes, constraints, schema validation, or triggers if any | The database knows every invariant living in Java |

Commons provides the callback mechanism; modules determine checkpoint interfaces, arguments, and invocation points in the processing flow. Synchronous and reactive callbacks also belong to their respective integration paths. [Spring Data Commons: Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html).

If a requirement must hold across all writers, identify how that requirement is enforced at each layer. Placing a rule solely in a callback does not prove external writers are constrained.

## 3. Do Not Equate All Write Approaches

The table below uses MongoDB as the primary example. Rows describe API paths to inspect, not a universal contract across all stores or all versions.

| Write Path | Primary Input | How to View Callbacks |
| --- | --- | --- |
| Repository `save(entity)` | Entity | Follows the module's save flow; callbacks must be properly registered |
| Template `insert(entity)` or `save(entity)` | Entity | Can be a standard callback-enabled path; calling template does not mean bypassing callbacks |
| Repository `saveAll(entities)` | Collection of entities | Check module implementation; not identical to native bulk updates |
| Template `updateFirst` or `updateMulti` with `Query` and `Update` | Criteria and update command | Does not load each target entity to run save callbacks per record |
| `BulkOperations.insert(entity)` | Entity or entity collection | Must check callback behavior for that operation type and specific version |
| `BulkOperations.updateOne/updateMulti` | Query and update definition | Not a read-modify-save loop over individual entities |
| Driver `MongoCollection.updateMany` | BSON filter and BSON update | Does not automatically invoke Spring Data's entity callback dispatcher |
| Scripts or database admin tools | Store commands | Outside the Java pipeline unless a custom coordination mechanism is designed |

MongoDB documents lifecycle hooks around entity operations such as template insert and save. Therefore, do not use an oversimplified rule like "repositories have callbacks, templates do not". [Spring Data MongoDB: Lifecycle Events](https://docs.spring.io/spring-data/mongodb/reference/mongodb/lifecycle-events.html).

Conversely, a method on a repository can still execute a direct modifying query. The calling class or interface name is not enough to conclude; look at the operation actually executed.

## 4. Example: Normalization Rule Bypassed by an Update Command

### 4.1. Domain and a Shared Policy

The examples use Java 17 and Spring Data MongoDB with compatible Spring dependencies. Each `public` type goes in its own Java file in practice.

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("profiles")
public record MemberProfile(
        @Id String id,
        String tenantId,
        String displayName,
        String status,
        @LastModifiedDate Instant modifiedAt,
        @LastModifiedBy String modifiedBy,
        @Version Long version) {
}
```

Auditing annotations only take effect when auditing infrastructure is enabled and configured properly. They do not automatically turn the corresponding fields into values always updated by the database.

```java
public final class DisplayNamePolicy {

    private DisplayNamePolicy() {
    }

    public static String normalize(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Display name is required");
        }

        String normalized = raw.strip();
        if (normalized.isEmpty() || normalized.length() > 100) {
            throw new IllegalArgumentException("Invalid display name");
        }
        return normalized;
    }
}
```

The length limit here is an illustrative application policy measured by `String.length()`. If a product defines length by visible characters or other Unicode rules, a more specific contract is needed.

### 4.2. Callback for the Entity Save Path

```java
import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
public final class NormalizeProfileCallback
        implements BeforeConvertCallback<MemberProfile> {

    @Override
    public MemberProfile onBeforeConvert(
            MemberProfile entity, String collection) {
        return new MemberProfile(
                entity.id(),
                entity.tenantId(),
                DisplayNamePolicy.normalize(entity.displayName()),
                entity.status(),
                entity.modifiedAt(),
                entity.modifiedBy(),
                entity.version());
    }
}
```

When an entity save path actually invokes this callback, the new result is used for the next step. The callback preserves tenant, status, audit, and version instead of accidentally dropping them when creating the new record.

### 4.3. An Update Command Without an In-Memory Target Entity

```java
import static org.springframework.data.mongodb.core.query.Criteria.where;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

var query = Query.query(where("tenantId").is("tenant-a")
        .and("id").is("profile-1"));
var update = new Update().set("displayName", " Lan ");

template.updateFirst(query, update, MemberProfile.class);
```

This snippet assumes `template` is a configured `MongoOperations`. It sends a condition and assignment without reading `MemberProfile` to pass through the normalizer for each matching record. There is no basis to expect `" Lan "` to automatically become `"Lan"` solely because a callback bean exists.

Passing `MemberProfile.class` still matters for mapping metadata, such as the `id` property and collection name. **Yet mapping does not equate to running the full entity save callback chain.**

## 5. Writing Update Commands with Explicit Contracts

When choosing partial updates to avoid reading and rewriting the whole entity, put the required responsibilities into the command. The example below explicitly handles normalization, tenant filtering, status, auditing, and version checking for a single record.

```java
import static org.springframework.data.mongodb.core.query.Criteria.where;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.MongoOperations;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

public final class ProfileWriteService {
    private final MongoOperations template;
    private final Clock clock;

    public ProfileWriteService(MongoOperations template, Clock clock) {
        this.template = Objects.requireNonNull(template);
        this.clock = Objects.requireNonNull(clock);
    }

    public void renameActiveProfile(
            String id,
            String tenantId,
            long expectedVersion,
            String rawDisplayName,
            String actor) {
        requireText(id, "id");
        requireText(tenantId, "tenantId");
        requireText(actor, "actor");
        if (expectedVersion < 0) {
            throw new IllegalArgumentException("Invalid version");
        }

        String name = DisplayNamePolicy.normalize(rawDisplayName);
        Instant now = clock.instant();

        Query query = Query.query(where("id").is(id)
                .and("tenantId").is(tenantId)
                .and("status").is("ACTIVE")
                .and("version").is(expectedVersion));

        Update update = new Update()
                .set("displayName", name)
                .set("modifiedAt", now)
                .set("modifiedBy", actor)
                .inc("version", 1L);

        UpdateResult result = template.updateFirst(
                query, update, MemberProfile.class);

        if (!result.wasAcknowledged()) {
            throw new IllegalStateException("Acknowledged write concern required");
        }
        if (result.getMatchedCount() != 1) {
            throw new IllegalStateException(
                    "No profile matched tenant, status, and version");
        }
    }

    public UpdateResult archiveActiveProfiles(String tenantId, String actor) {
        requireText(tenantId, "tenantId");
        requireText(actor, "actor");

        Query query = Query.query(where("tenantId").is(tenantId)
                .and("status").is("ACTIVE"));

        Update update = new Update()
                .set("status", "ARCHIVED")
                .set("modifiedAt", clock.instant())
                .set("modifiedBy", actor)
                .inc("version", 1L);

        UpdateResult result = template.updateMulti(
                query, update, MemberProfile.class);
        if (!result.wasAcknowledged()) {
            throw new IllegalStateException("Acknowledged write concern required");
        }
        return result;
    }

    private static void requireText(String value, String label) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(label + " is required");
        }
    }
}
```

`tenantId` and `actor` here must come from an application layer that has verified identity and authorization for the operation. Non-empty validation is not authorization checking. Commands must not let users claim an arbitrary tenant simply by supplying a parameter.

Property names are used alongside the domain type so the template applies appropriate mapping. With APIs that only accept a collection name and lack domain metadata, support for field names, ID types, or versions may differ. [MongoOperations API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/MongoOperations.html).

This is an explicitly designed command, not a manual call to the normalizer and auditing callback to simulate the entire `save` pipeline. The pure `DisplayNamePolicy` is reused by both the callback and the command to reduce the risk of two write paths normalizing differently.

## 6. Incrementing Version Does Not Mean Full Optimistic Locking

Some typed updates in MongoTemplate can automatically increment the `@Version` property when the update does not declare it. That support belongs to the module's update API and metadata, and does not prove callbacks ran. [Spring Data MongoDB: Updating Documents](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-crud-operations.html).

Distinguish two contracts:

| Behavior | What It Guarantees |
| --- | --- |
| Incrementing version after update | Record holds a new version number |
| Including expected version in criteria and checking matched count | Basis to detect a command built on a stale version |

`renameActiveProfile` performs both the version predicate and the version increment. If there is no match, the method rejects instead of reporting success. However, a matched count of zero can result from a non-existent ID, wrong tenant, invalid status, or changed version. The example does not try to distinguish those causes in a single write.

Conversely, `archiveActiveProfiles` deliberately targets all ACTIVE profiles of the tenant at execution time. It increments version without comparing against a per-profile expected version set. Do not call this per-entity optimistic locking for records a user previously read.

If business requirements demand a distinct expected version per record, design corresponding conditional commands and result-reconciliation logic. Simply adding `.inc("version", 1)` to a bulk update is insufficient.

## 7. Bulk Insert, Bulk Replace, and Bulk Update Do Not Share One Path

### 7.1. Do Not Use the Rule "All Bulk Operations Skip Callbacks"

In the `DefaultBulkOperations` implementation on the referenced source branch, insert and replace have source entities, invoke before-convert, and build write models; inserts/replaces also have paths invoking save-related callbacks. Updates via query and update definition build update models along a different path without loading target entities. [DefaultBulkOperations Source](https://raw.githubusercontent.com/spring-projects/spring-data-mongodb/main/spring-data-mongodb/src/main/java/org/springframework/data/mongodb/core/DefaultBulkOperations.java).

This is evidence about a concrete implementation, not a guarantee that every deployed version of Spring Data MongoDB behaves identically. When a project's version is unspecified, verify the exact version and operation type instead of attaching a blanket conclusion to the word "bulk".

Example of a batch mixing multiple operation types:

```java
import org.springframework.data.mongodb.core.BulkOperations;

var bulk = template.bulkOps(BulkOperations.BulkMode.ORDERED, MemberProfile.class);
bulk.insert(newProfile);
bulk.updateMulti(activeProfilesQuery, archiveUpdate);
var result = bulk.execute();
```

`newProfile`, `activeProfilesQuery`, and `archiveUpdate` must be prepared per the application contract. The fact that insert in the same batch may invoke entity callbacks does not give `updateMulti` per-record entity callbacks on target records.

### 7.2. Bulk Results and Versions Also Need Separate Contracts

The `BulkOperations` API notes that operations requiring per-operation results, such as optimistic locking via `@Version`, are not supported via the same mechanism as regular entity saves. [BulkOperations API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/BulkOperations.html).

If you manually add version predicates to update models, you must still solve how to detect which operation failed to match. A total matched-records count does not itself identify which ID failed inside a multi-command batch.

Bulk mode `ORDERED` refers to the execution mode of operations inside the batch, not an enclosing transaction and not callback `@Order`. A batch failing partway through must be reconciled against the executed portion rather than assuming all succeeded or all were rolled back.

## 8. Native Driver: No Automatic Spring Data Entity Pipeline

The MongoDB Java driver accepts filter and update documents on `MongoCollection`; `updateOne` and `updateMany` apply modifications to matching documents. [MongoDB Java Driver: Update Documents](https://www.mongodb.com/docs/drivers/java/sync/current/crud/update-documents/).

The following example is a driver snippet assuming:

- `profiles` is an already-supplied `MongoCollection<Document>`.
- The schema stores `_id` as a String, `version` as a number, and fields use the exact names below.
- `id`, `tenantId`, `actor`, and `expectedVersion` have already been validated; `rawDisplayName` is the input to normalize and `now` is the command's `Instant`.

```java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

import java.util.Date;
import com.mongodb.client.result.UpdateResult;

UpdateResult result = profiles.updateOne(
        and(eq("_id", id),
                eq("tenantId", tenantId),
                eq("status", "ACTIVE"),
                eq("version", expectedVersion)),
        combine(
                set("displayName", DisplayNamePolicy.normalize(rawDisplayName)),
                set("modifiedAt", Date.from(now)),
                set("modifiedBy", actor),
                inc("version", 1L)));

if (!result.wasAcknowledged() || result.getMatchedCount() != 1) {
    throw new IllegalStateException("Driver command failed to confirm update");
}
```

This snippet performs its own normalization and writes metadata itself; none of that behavior occurs automatically just because the Java domain type has annotations. `Date.from(now)` is used to represent the timestamp as a BSON date per the example schema, rather than assuming raw-document driver calls use all Spring Data converters.

When calling the raw driver, `@Field` aliases, custom conversions, ID representations, and Spring Data enum mappings do not automatically apply to hand-built BSON. The driver has its own codecs; whether a codec is configured to perform a specific conversion is a separate contract.

A driver command obtained via a template collection is still a driver command at execution time. Obtaining the collection from a Spring bean does not automatically send every `updateOne` through the mapper's normalizers, auditing, or callback dispatcher.

## 9. Auditing, Validation, and Events Must Be Evaluated Separately

### 9.1. Auditing Fields Are Not Automatically Populated on Every Update

`@LastModifiedDate` and `@LastModifiedBy` describe metadata serving the corresponding auditing infrastructure. When a write path does not invoke that auditing component, update commands must write the necessary fields themselves or use another application-designed mechanism.

Keep time sources and actor sources consistent across write paths. Using `Clock` aids timestamp testing; actor should reflect the user or system task actually executing the command.

With upserts, the insert branch also requires creation data and mandatory fields of a new entity. Update-only metadata may not suffice for an inserted record. When using `$setOnInsert`, explicitly design which fields are set only on creation, which change on every update, and constraints preventing duplicates.

### 9.2. Skipping Entity Validators Does Not Mean Abandoning All Constraints

Direct commands do not automatically run Bean Validation or validators inside callbacks unless the API integrates them. Conversely, unique indexes, constraints, or schema validation actually configured in the database remain independent mechanisms.

For example, display-name normalization is a Java rule in this lesson. The database only knows to reject certain shapes of data if configured accordingly; it does not read `DisplayNamePolicy` to infer limits.

If an invariant depends on current state, a Java check prior to writing can race with concurrent updates. Put appropriate conditions into the command itself, or use read, locking, version, and transaction mechanisms supported by the store.

### 9.3. Callbacks, Domain Events, and Change Streams Differ

A database being modified does not automatically make Spring Data publish in-memory aggregate domain events. A callback running also does not mean every other event mechanism was invoked.

If the application updates projections, invalidates caches, or sends notifications via the entity save path, verify whether bulk jobs and driver commands fulfill the corresponding responsibilities. Change streams or CDC can be a separate design, yet they are not automatic replicas of Java callbacks.

A post-write callback also does not prove the transaction committed. If external actions must tie to transactions, choose an after-commit mechanism or event-storage model matching application requirements.

## 10. Multi-Record Updates Are Not Automatically Atomic Across the Whole Set

MongoDB guarantees atomicity at the single-document level for corresponding writes; updating multiple documents does not automatically become one atomic operation across the entire set. Documentation also recommends putting expected current values into filters to control concurrent updates. [MongoDB: Atomicity and Transactions](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/).

With `archiveActiveProfiles`, each selected record must still be ACTIVE per the filter when the operation applies. This bounds state transitions, yet does not create a fixed snapshot containing every profile at job start.

If an error occurs or the connection drops, do not assume no records changed. Reconcile results, API errors, and actual state before deciding to retry.

A `$set status=ARCHIVED` command with filter `status=ACTIVE` is generally easier to make safely retryable than an unconditional counter increment without idempotency conditions. Even so, check the meaning of audit fields, versions, and newly appearing matching records between runs.

If business logic requires the entire group to succeed or fail together, design transactions matching the store and deployment constraints. Bulk mode, callback order, and the method name `saveAll` do not themselves provide identical transaction guarantees.

## 11. Similar Limitations in JDBC and JPA, with Store-Specific Mechanisms

### 11.1. Spring Data JDBC Modifying Queries

JDBC documentation notes that modifying queries execute directly against the database without invoking events or callbacks; audit fields must be updated in the query if you want them changed. [Spring Data JDBC: Modifying Queries](https://docs.spring.io/spring-data/relational/reference/jdbc/query-methods.html).

This shows that even methods declared on a repository can have a different contract from aggregate saves. Direct SQL statements must include tenant, status, version, and metadata conditions as required by the application.

### 11.2. JPA Bulk Operations and Entity Lifecycle

JPA has a lifecycle managed by the persistence provider; do not equate it with Commons' `EntityCallback` interface. Spring Data JPA documentation distinguishes derived deletes that load entities and delete each entity from JPQL bulk deletes that execute directly without invoking per-instance lifecycle callbacks in that way. [Spring Data JPA: Derived Delete Queries](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html).

When using modifying queries, you must also handle persistence-context state. Already-loaded entities may not immediately reflect data modified directly. Evaluate flush, clear, or refresh policies for the actual flow; do not add clear arbitrarily if unflushed changes exist.

JDBC `@Modifying`, JPA `@Modifying`, and MongoDB update operations are module-specific APIs. Do not transfer annotations, callback interfaces, or transaction mechanisms verbatim from one module to another merely because all belong to Spring Data.

## 12. Choosing Where to Place Rules Based on Write-Path Requirements

| Requirement | Potentially Suitable Arrangement |
| --- | --- |
| Normalize an input value | Pure policy shared by both callbacks and commands |
| Validate state before business transition | Domain/application service and appropriate write conditions |
| Name or key must be unique across all writers | Database constraint or unique index, combined with data-creation policy |
| Auditing on entity save path | Module auditing infrastructure enabled and verified |
| Auditing on bulk updates or driver calls | Command or data mechanism explicitly writing metadata |
| Write conflicts on a single entity | Optimistic locking or compare-and-set per active API |
| Updating millions of records | Chunked job and commands able to track results, retries, and progress |
| Emitting events bound to committed data | Corresponding transaction design and event mechanism |

There is no need to force every large job to load full entities just to trigger callbacks. When a rule can be expressed accurately through conditional data commands and explicit commands, that may be the better choice.

Conversely, when a decision requires complex domain logic per aggregate, a read-modify-save path with concurrency control may fit better than direct updates. Balance read cost, memory, command count, and the difficulty of upholding invariants.

Increasing `@Order` or manually invoking a single callback before a raw write does not recreate the full pipeline. It can miss other callbacks, checkpoint arguments, returned entities, mapping, auditing, and post-write handling.

## 13. Verifying by Data State and Execution Path

A test confirming only "the callback was not invoked" is not enough to prove a direct command is correct. You must verify that the responsibilities to preserve were fulfilled by other means.

| Verification Scenario | What to Observe |
| --- | --- |
| Save entity via callback-enabled repository/template | Normalized value, returned entity, audit, and version per config |
| Direct update without policy applied | Confirm it does not auto-normalize via entity-save callbacks |
| `renameActiveProfile` command | Name normalized, tenant and version checked, metadata written |
| Mismatched tenant or version | Out-of-condition records untouched; result handled as failure |
| Bulk update | Only permitted subset modified; matched/modified counts fit data |
| Bulk insert vs. bulk update | Track callbacks and state separately per operation type and exact version |
| Raw driver | Actual BSON, field names, ID type, timestamps, version, and audit |
| Mid-job failure or retry | Identify written subset, retryability, and cache/event responsibilities |

Always read data back after operations in integration tests. A `modifiedCount` value does not describe full data semantics; a callback having been invoked also does not prove fields persisted under the right schema.

With reactive code, publishers must be executed in tests to observe outcomes and errors. A test that merely builds a publisher does not prove the operation ran.

For paged jobs, avoid offset designs that skip records when updates cause them to leave the filter set. Use stable keyset markers or another batch-selection strategy suited to the store while recording progress per the job contract.

## 14. Practice Exercise

1. Create demo data with names containing whitespace, two tenants, two statuses, and known versions.
2. Compare saving an entity with callbacks against a direct update via `$set`; read back native values and explain the difference.
3. Apply an explicit normalizing command, test both valid and stale versions, and confirm records in other tenants are untouched.
4. Run tenant-scoped archiving in the demo environment; reconcile matched count, modified count, audit, and versions per data group.
5. For the exact module version in use, compare callbacks of bulk entity inserts vs. bulk update definitions instead of generalizing from one operation to another.
6. Execute a driver update against the same schema, explicitly using matching field names and data types, and verify that auditing and normalization requirements were preserved by the command.
7. Design how to handle job retries, partial failures, and cache or event responsibilities that the fast write path does not perform automatically.

When choosing a write path, state the concrete API, which parts of the pipeline remain active, which responsibilities must be handled explicitly, and how data is verified after writing. That is the basis for using lifecycle callbacks within their proper scope while still leveraging bulk updates and native drivers when needed.