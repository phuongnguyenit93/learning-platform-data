# Initial Version, New Entity Detection, and Version Updates

When multiple requests concurrently read and modify a Neo4j node, the later write request may be holding a stale copy of the entity. If that stale copy is saved as-is, a newer change from another request can be overwritten. Spring Data Neo4j (SDN) supports optimistic locking using the `@Version` annotation: each entity carries a version number, SDN checks the version on update, and increments the version after a successful write.

`@Version` also participates in determining whether an entity is new or already exists. This is especially important when the application uses a business ID assigned at object creation time: having a non-null ID does not prove the node already exists in the graph. With a `Long` version field, `null` indicates a new entity; after the first insert, SDN initializes the version to `0`. Subsequent updates increment the version to `1`, `2`, and so on.

## 1. What Problem Does `@Version` Solve?

Suppose two users simultaneously open a document at version `4`:

1. User A changes the title and saves successfully. The version in the database increases from `4` to `5`.
2. User B still holds the previously read object, in which the version is still `4`.
3. When B saves, SDN detects that version `4` is no longer the current version in the database and rejects the update.

Without version checking, B could overwrite A's newer data with a stale copy. With optimistic locking, the application detects the conflict and can prompt to reload the data before the user continues editing.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Neo4j
    A->>DB: Read Document, version = 4
    B->>DB: Read Document, version = 4
    A->>DB: Save with expected version = 4
    DB-->>A: Success, version = 5
    B->>DB: Save with expected version = 4
    DB-->>B: OptimisticLockingFailureException
    B->>DB: Re-read Document, version = 5
```

`@Version` does not lock the node while the user is editing. It verifies that the data is still at the version the entity read when the application submits the update operation.

## 2. Declaring the Version Field in an Entity

SDN uses `@Version` from Spring Data Commons. In SDN, this field should have type `Long` (wrapper), not primitive `long`:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Document")
public class Document {

    @Id
    private final String documentId;

    @Version
    private Long version;

    private String title;

    public Document(String documentId, String title) {
        this.documentId = documentId;
        this.title = title;
        // version left null before the first save
    }

    public String getDocumentId() {
        return documentId;
    }

    public Long getVersion() {
        return version;
    }

    public String getTitle() {
        return title;
    }

    public void rename(String title) {
        this.title = title;
    }
}
```

Points to remember:

- `@Id` defines the entity's identity; `@Version` defines the version of the data that was read.
- The two fields serve different purposes and do not replace each other.
- The `version` field should be `Long` so it can represent the `null` state before insert.
- Do not manually assign or increment the version in business logic. SDN manages this value.
- An entity needs a mapped `@Version` field for SDN to use optimistic locking and state detection.

## 3. Why Is the Initial Value `null`, and `0` After Insert?

With `Long`, Java initializes an unassigned instance field to `null`. SDN uses this value to detect a new entity when `@Version` is present:

| Point in Time | `version` Value in Entity | Meaning |
| --- | ---: | --- |
| Object just created in Java | `null` | New entity, not yet saved |
| After the first insert | `0` | Entity already exists in the graph |
| After the first successful update | `1` | Newer data version |
| After the next update | `2` | Even newer data version |

The version value is stored on the node as a property. You can inspect its state with Cypher:

```cypher
MATCH (d:Document {documentId: $documentId})
RETURN d.version AS version
```

Therefore, you should not declare `private Long version = 0L;` for a new entity if you want SDN to detect it via version. A non-`null` `Long` version value is treated as an existing state; when using a business ID, this can cause SDN to take the update path instead of insert.

Do not use primitive `long` for the version field. Primitives cannot represent `null`, whereas SDN needs an explicit uninitialized state; the SDN documentation requires the `@Version` field to be of type `Long`.

## 4. Detecting New Entities: `@Id` and `@Version`

Spring Data needs to know whether `save(entity)` should insert or update. If there is no version property, the default approach is usually to inspect the identifier: an unassigned ID (or `0` for certain primitive types) means the entity is considered new; an assigned ID means it is considered existing.

When `@Version` is present, Spring Data uses the version property to determine newness:

- `version == null` with type `Long`: new entity.
- `version` already has a value: the entity is considered existing.
- If there is no version property, state detection falls back to checking the ID.

This solves the scenario where a business ID is assigned by the application before saving:

```java
Document document = new Document("DOC-2026-001", "Draft");
// documentId already has a value, but version is still null.
Document saved = documentRepository.save(document);
```

Because `version` is `null`, SDN can recognize the object as new even though `documentId` is already populated. After insert, the version is initialized to `0` and the entity is marked as existing.

### Comparing the Two ID Strategies

| ID Type | Before Saving | How New Entities Are Detected |
| --- | --- | --- |
| Neo4j/SDN-generated ID (`@Id @GeneratedValue Long`) | ID is `null`, version is `null` | Unassigned ID already indicates a new entity; version adds optimistic locking |
| Application-assigned business ID (`@Id String`) | ID already has a value, version is `null` | `@Version` is required to distinguish a new object from one read from the database |

With business IDs, the SDN documentation explicitly states that `@Version` is mandatory so the framework knows whether the entity has already been persisted. If you only assign an ID and provide no version, SDN cannot infer whether an object with that ID is a new object or an existing entity; it may treat the object as new.

Business IDs still require uniqueness. `@Version` does not create a unique constraint and does not prevent two requests from simultaneously creating two nodes with the same business ID. Create a uniqueness constraint in Neo4j for the business key and handle creation conflicts according to your application's rules.

Example constraint for `Document`:

```cypher
CREATE CONSTRAINT document_id_unique IF NOT EXISTS
FOR (d:Document)
REQUIRE d.documentId IS UNIQUE
```

## 5. First Insert: SDN Initializes the Version

The repository can be declared normally:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface DocumentRepository
        extends Neo4jRepository<Document, String> {
}
```

The service creates a new entity and saves it:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DocumentService {

    private final DocumentRepository documentRepository;

    public DocumentService(DocumentRepository documentRepository) {
        this.documentRepository = documentRepository;
    }

    @Transactional
    public Document create(String documentId, String title) {
        Document document = new Document(documentId, title);

        if (document.getVersion() != null) {
            throw new IllegalStateException("New document must have null version");
        }

        return documentRepository.save(document);
    }
}
```

After a successful save, the object returned from `save` has an initial version of `0`. Use the returned object for subsequent operations, especially when the entity has immutable fields or withers; do not assume every entity type is updated in place.

The state flow can be visualized as follows:

```mermaid
flowchart TD
    A[Create Document, version = null] --> B[repository.save]
    B --> C[SDN detects new entity]
    C --> D[Insert node into Neo4j]
    D --> E[Initialize version = 0]
    E --> F[Entity is persisted]
```

The version value is technical metadata for controlling updates. Do not use it as an order number, business sequence number, or timestamp.

## 6. Updating an Entity: Checking the Old Version and Incrementing the New Version

When reading an entity from a repository, SDN loads the version value stored in the graph. When calling `save` on that entity, SDN uses the version in the object as the expected version:

1. Find the node by its identifier and the version held by the entity.
2. If the version matches, write the changes and increment the version.
3. If the version no longer matches, reject the update and throw `OptimisticLockingFailureException`.

Example:

```java
@Transactional
public Document rename(String documentId, String newTitle) {
    Document document = documentRepository.findById(documentId)
        .orElseThrow(() -> new IllegalArgumentException("Document not found"));

    document.rename(newTitle);

    return documentRepository.save(document);
}
```

If the version before saving is `0`, after a successful update the returned entity has version `1`. If the version is `7`, after a successful update the new version is `8`. The application does not need to manually increment the version field.

The version is incremented when SDN updates the entity through the `@Version`-aware persistence mechanism. Do not increment the version in getters, setters, or services before calling `save`, because doing so corrupts the value SDN needs to verify the read copy of the data.

## 7. Two Requests Updating the Same Entity

Suppose node `Document` currently has `version = 3`:

| Step | Request A | Request B | Version in Neo4j |
| --- | --- | --- | ---: |
| 1 | Read entity, version 3 | Read entity, version 3 | 3 |
| 2 | Edit title | Edit content | 3 |
| 3 | Save succeeds | Not saved yet | 4 |
| 4 | Done | Save with version 3 rejected | 4 |

Request B receives Spring Data's `OptimisticLockingFailureException`. This indicates that the entity has changed since B read it. The application should not ignore the error and continue using the stale object.

A common handling flow is:

1. End the transaction that encountered the optimistic locking failure.
2. Reload the entity to obtain the latest version.
3. Verify whether the user's change is still valid against the new data.
4. Reapply the business intent on the new object and save in a new transaction.
5. Bound the number of retries; if conflicts persist, return an appropriate error for the user to decide.

Do not retry by calling `save` repeatedly on the same stale object. That object's version is still stale, and the next write will continue to fail.

## 8. Bounded Retry Example

Retries are only appropriate when the business operation can safely re-read and reapply. For example, renaming a title can load the latest copy and try again:

```java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Service;

@Service
public class DocumentRenameService {

    private final DocumentRenameAttemptService attemptService;

    public DocumentRenameService(DocumentRenameAttemptService attemptService) {
        this.attemptService = attemptService;
    }

    public Document renameWithRetry(String id, String newTitle) {
        int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return attemptService.renameInNewTransaction(id, newTitle);
            } catch (OptimisticLockingFailureException ex) {
                if (attempt == maxAttempts) {
                    throw ex;
                }
            }
        }

        throw new IllegalStateException("Unreachable retry state");
    }

}
```

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DocumentRenameAttemptService {

    private final DocumentRepository documentRepository;

    public DocumentRenameAttemptService(DocumentRepository documentRepository) {
        this.documentRepository = documentRepository;
    }

    @Transactional
    public Document renameInNewTransaction(String id, String newTitle) {
        Document current = documentRepository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Document not found"));

        current.rename(newTitle);
        return documentRepository.save(current);
    }
}
```

In the example, the two classes are placed in separate Java files. `DocumentRenameService` invokes `DocumentRenameAttemptService` through an injected bean, so each attempt passes through the Spring proxy and gets its own transaction. Calling a `@Transactional` method via self-invocation inside the same object will not make the default proxy open a new transaction as intended.

This is only a mechanism example. If two users modify the same field with two different intentions, automatically reapplying the last change may be wrong for the business domain. In that case, return a conflict to the client or use explicit merge rules. Retries do not replace business decisions.

## 9. Version and Custom Cypher

`@Version` is applied by SDN within the entity persistence workflow. A hand-written Cypher query via `Neo4jClient`, `@Query`, or the Driver does not automatically receive optimistic locking just because the entity class has a `@Version` field.

If you write your own update statement, the query must check the expected version and increment the version atomically. Illustrative example:

```cypher
MATCH (d:Document {documentId: $documentId})
SET d._version_lock = true
REMOVE d._version_lock
WITH d
WHERE d.version = $expectedVersion
SET d.title = $title,
    d.version = d.version + 1
RETURN d.version AS newVersion
```

If no record is returned, either the entity does not exist or the version has changed. The application needs to distinguish the two cases if the business API requires it, for example by checking existence separately or returning an appropriate conflict error. Never omit `WHERE d.version = $expectedVersion` and only increment the version; doing so stops checking for stale reads.

Neo4j has no explicit Cypher syntax to request a write lock. The two `SET`/`REMOVE` lines above use a temporary property to acquire a write lock before reading the version; the lock is held until the transaction ends, while the temporary property is removed immediately in the query. This approach relies on the locking behavior described in the Operations Manual and should be tested on your target Neo4j version. Simply placing `WHERE d.version = ...` before a `SET` clause in the same query may not guarantee the check occurs after the lock is acquired.

## 10. Legacy Data Without a Version Property

If the application enables `@Version` for a pre-existing label, check whether existing nodes already have the version property. A node missing the `version` property is mapped as `null`; on an entity with `@Version`, `null` denotes a new entity. If you deploy new code without preparing legacy data, SDN may misclassify existing entities as new entities.

Plan a backfill before deploying the new mapping. For example, if all current `Document` nodes are existing data without a version yet:

```cypher
MATCH (d:Document)
WHERE d.version IS NULL
SET d.version = 0
RETURN count(d) AS initializedCount
```

Only run the migration after confirming the label scope and data semantics. If some nodes are genuinely new records or have custom version rules, adjust the condition instead of assigning in bulk. For large graphs, split the migration into appropriate batches and monitor the count of updated nodes.

## 11. Common Errors

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| New entity is treated as an existing entity | `Long version` was assigned a value before the first save | Leave version `null` before insert |
| Business ID is set, but entity does not insert | SDN uses non-null version to recognize existing entities | Do not initialize version manually; check entity state |
| Saving a stale entity fails | Another transaction incremented the version | Reload the entity and handle the conflict |
| Version does not increment as expected | Updates via custom Cypher do not manage version | Check expected version and increment it in the same query |
| Old entity is recognized as new after enabling `@Version` | Legacy nodes lack the version property | Backfill version before deploying |
| Version jumps or is wrong | Application modifies the version field manually | Let SDN manage this field |
| Two nodes share the same business ID | Missing uniqueness constraint or improper concurrent insert handling | Create a constraint and handle uniqueness violations |
| Continuous retries still fail | Retrying the stale object or continuous write contention | Re-fetch in a new transaction, bound retries, and return conflict when needed |

## 12. Checklist When Using `@Version`

1. The entity has one `@Version` field of type `Long`.
2. The version field is left `null` before the first insert.
3. Do not manually assign or increment the version in business code.
4. For pre-assigned business IDs, use version to distinguish new entities from persisted entities.
5. After `save`, use the returned entity carrying the current version.
6. On update, handle `OptimisticLockingFailureException` by reloading and evaluating the change.
7. Retry the entire use case in a new transaction; do not re-save the stale object.
8. For custom Cypher, add the expected-version predicate and atomic version increment yourself.
9. When enabling versioning on an existing graph, backfill the version property before using the new mapping.
10. Create a uniqueness constraint for business IDs; version does not replace identity constraints.

## Conclusion

In SDN, `@Version` both supports optimistic locking and participates in new entity detection. With a `Long` field, a `null` value before the first save indicates an unpersisted entity; after insert, SDN initializes the version to `0`, then increments it after each successful update. When two requests save the same version, the first can update; the subsequent request using the stale version receives `OptimisticLockingFailureException`. Let SDN manage the version, reload the entity before retrying, and implement version checks manually if using custom Cypher. With business IDs or legacy graphs, pay special attention to state detection and version property migration.

## References

- [Spring Data Neo4j 8.1.2 — Metadata-based Mapping: Optimistic locking `@Version`](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j 8.1.2 — Handling and provisioning of unique IDs](https://docs.spring.io/spring-data/neo4j/reference/8.1/object-mapping/mapping-ids.html)
- [Spring Data Commons — Entity State Detection Strategies](https://docs.spring.io/spring-data/commons/reference/is-new-state-detection.html)
- [Neo4j Operations Manual — Concurrent data access and write locks](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)
