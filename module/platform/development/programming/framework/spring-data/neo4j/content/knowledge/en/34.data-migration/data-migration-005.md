# Backfilling IDs, Versions, and New Properties

## Lesson Objectives

After this lesson, you will be able to:

- Plan backfills for legacy data when adding business IDs, `@Version` fields, or new properties to nodes and relationships.
- Distinguish business IDs from internal IDs/element IDs managed by Neo4j.
- Write conditional Cypher backfills that are safe to re-run.
- Split large datasets into batched transactions and resume after a batch failure.
- Initialize versions for legacy entities before enabling optimistic locking in Spring Data Neo4j (SDN).
- Compute default values or derived properties from existing data without overwriting valid values.
- Verify data after backfilling, create constraints, and roll out changes in phases.

## 1. Why Is Backfilling Needed?

Neo4j is a graph database with a flexible schema. Nodes and relationships can gain properties without pre-declaring column structures as in relational databases. Nevertheless, a Spring Data Neo4j application may still need data transformations when the domain model evolves.

For example, the initial version of the application has nodes like:

```cypher
(:Person {
    legacyId: 101,
    name: "An",
    email: "an@example.com"
})
```

The new version needs to add:

- `publicId`: a stable business ID used in APIs and inter-system integration.
- `version`: SDN's optimistic locking field.
- `normalizedEmail`: a normalized email for searching.
- `status`: a new business status.

If you only update the Java entity and deploy, existing nodes will still lack these properties. When SDN reads and writes data, the application may encounter unexpected nulls, misidentify new versus existing entities, or lack the version required to control concurrent updates.

Backfilling is the process of updating existing data to fit the new model. With Neo4j, most of this work is performed using Cypher on nodes and relationships.

## 2. Distinguishing Business IDs from Neo4j Internal IDs

Neo4j assigns internal IDs to nodes and relationships automatically. In SDN, `@Id` combined with `@GeneratedValue` can use the internal ID or `elementId` depending on the type and ID generation strategy. These IDs serve to locate graph elements during mapping.

Do not use `id()` or `elementId()` as long-lived business keys. Neo4j does not guarantee that internal IDs remain stably mapped to graph elements across all transactions; internal IDs may be reused after nodes or relationships are deleted. Neo4j recommends using application-generated IDs for business identifiers. <https://neo4j.com/docs/cypher-manual/current/functions/scalar/>

A business ID is typically a UUID or a system-controlled business code. It is stored as a node property, such as `publicId`.

When an entity uses an application-assigned business ID, SDN requires a `@Version` field to distinguish new entities from already-persisted ones. <https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html>

Example entity after switching to a business ID:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String publicId;

    @Version
    private Long version;

    private String name;

    private String email;

    private String normalizedEmail;

    private String status;

    protected Person() {
    }
}
```

Here `publicId` is the property stored on the node because `@Id` is not paired with `@GeneratedValue`. If the default `@GeneratedValue` were used, SDN could use the internal ID or `elementId`, rather than the newly backfilled business ID property.

If you only need to add a business ID without changing the repository identifier yet, you can keep the current `@Id` and add a separate `publicId` field. Switch `@Id` only after checking referencing relationships, APIs, repositories, and integrated systems.

### 2.1. Relationship IDs

Relationships can carry their own properties. SDN uses `@RelationshipId` to identify the internal relationship ID when mapping `@RelationshipProperties`. This value is a technical identifier managed by SDN/Neo4j, not a business ID.

If the domain needs a stable identifier for a relationship, add a dedicated property such as `membershipKey`:

```java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long relationshipId;

    private String membershipKey;

    private String role;

    @TargetNode
    private Department department;
}
```

Backfill `membershipKey` if a business identifier is needed for the relationship. Do not manually populate `@RelationshipId` with a UUID.

## 3. Preparing Before Backfilling

Before updating live data, you must know the exact subset of the graph affected.

A preparation checklist should include:

1. Identify the node labels and relationship types to update.
2. Count existing nodes/relationships.
3. Count elements missing the properties to backfill.
4. Inspect data sources used to generate IDs or compute new properties.
5. Find duplicate values before creating unique constraints.
6. Take a backup or verify recoverability according to operational procedures.
7. Identify which application versions are currently writing to the same graph.
8. Choose an appropriate migration runner and batch size.

Example counting `Person` nodes missing a business ID:

```cypher
MATCH (p:Person)
WHERE p.publicId IS NULL
RETURN count(p) AS missingPublicId
```

Check whether `legacyId` values contain duplicates:

```cypher
MATCH (p:Person)
WHERE p.legacyId IS NOT NULL
WITH p.legacyId AS legacyId, count(*) AS occurrences
WHERE occurrences > 1
RETURN legacyId, occurrences
ORDER BY occurrences DESC
```

Do not create unique constraints before understanding and resolving duplicate data. If multiple nodes share the same legacy ID, converting the legacy ID directly into the business ID will cause the migration to fail or yield unreliable identifiers.

## 4. Designing Re-Runnable Backfills

A good migration needs to be idempotent: re-running it does not alter records that were already processed successfully.

A key pattern is updating only elements that are still missing the property:

```cypher
MATCH (p:Person)
WHERE p.publicId IS NULL
SET p.publicId = randomUUID()
```

If the query is interrupted after some nodes have been updated, the next run selects only nodes still missing `publicId`. Already-generated UUIDs are not regenerated.

If a stable, unique legacy ID exists, you can prefer it:

```cypher
MATCH (p:Person)
WHERE p.publicId IS NULL
SET p.publicId = coalesce(
    toString(p.legacyId),
    randomUUID()
)
```

In this example:

- If `legacyId` has a value, convert it to a string.
- If `legacyId` is null, generate a new UUID.
- Only nodes missing `publicId` are updated.

Before using a legacy ID as a business ID, verify that it has no duplicates and does not change over time. If no reliable source key exists, a random UUID is the better choice.

Do not write an unconditional query that reassigns UUIDs to every node on every run. That would change IDs already referenced by APIs or other relationships.

## 5. Backfilling Large Data via Batched Transactions

A single statement updating the entire graph in one transaction can hold a large amount of transaction state in memory, run for a long time, and be hard to recover on failure. Neo4j supports `CALL { ... } IN TRANSACTIONS` to split input rows into independently committed sub-transactions.

Example backfilling business IDs in batches of 500 nodes:

```cypher
MATCH (p:Person)
WHERE p.publicId IS NULL
CALL {
    WITH p
    SET p.publicId = coalesce(
        toString(p.legacyId),
        randomUUID()
    )
} IN TRANSACTIONS OF 500 ROWS
```

Execution steps:

1. The outer `MATCH` and `WHERE` select nodes to process.
2. Each node is passed into the subquery.
3. The subquery assigns the ID to the node.
4. After every 500 rows, the sub-transaction commits.
5. Subsequent batches continue until no matching data remains.

If no batch size is specified, Neo4j defaults to grouping 1,000 rows per sub-transaction. Batch size should be tuned based on operations per row, transaction state size, lock contention, and processing time. <https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/>

### 5.1. Note on Implicit Transactions

`CALL { ... } IN TRANSACTIONS` is only allowed to run inside an implicit transaction. Do not run this query inside an explicit transaction, such as an SDN method wrapped in `@Transactional` or a transaction function like `executeWrite()`.

In Neo4j Browser, prepend `:auto` before the query:

```text
:auto
MATCH (p:Person)
WHERE p.publicId IS NULL
CALL {
    WITH p
    SET p.publicId = randomUUID()
} IN TRANSACTIONS OF 500 ROWS
```

With the Neo4j Java Driver, you can submit the query using `Session.run()` in auto-commit mode and consume the result:

```java
try (var session = driver.session()) {
    var result = session.run("""
        MATCH (p:Person)
        WHERE p.publicId IS NULL
        CALL {
            WITH p
            SET p.publicId = randomUUID()
        } IN TRANSACTIONS OF 500 ROWS
        """);

    result.consume();
}
```

Do not wrap this call inside an explicit transaction. If your migration runner automatically opens an explicit transaction for each script, separate out the batched backfill step and execute it through an appropriate auto-commit mechanism. Neo4j Migrations can manage, track, and apply Cypher migrations; check how the runner executes scripts before using it with statements containing `IN TRANSACTIONS`. <https://neo4j.com/labs/neo4j-migrations/>

## 6. Backfilling Versions for Legacy Entities

SDN supports optimistic locking via a `Long` field annotated with `@Version`. The initial value is 0, and SDN automatically increments the version upon successful updates. Do not increment the version manually in business logic. <https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html>

When adding `@Version` to an entity that already has data, legacy nodes need the version property. You can initialize nodes that do not yet have a version:

```cypher
MATCH (p:Person)
WHERE p.version IS NULL
CALL {
    WITH p
    SET p.version = 0
} IN TRANSACTIONS OF 500 ROWS
```

After backfilling, legacy entities have version 0. The next update through SDN will check the version and increment it automatically.

### 6.1. Why Must Backfilling Happen Before Enabling @Version?

If new code already maps `@Version` while legacy nodes still lack the property, SDN has no stored version to compare when persisting. Especially with business IDs, the version is also used to distinguish new entities from existing ones.

Therefore, writers must be coordinated during the transition:

- Ensure new-creation paths already write the version per the new policy.
- Pause old writers unaware of the version, or run a controlled compatibility phase.
- Backfill version across all existing nodes.
- Verify no nodes in the managed entity set are still missing a version.
- Only then deploy the `@Version` mapping to all writers.

Do not allow old application versions to keep overwriting entities in a way that ignores versions while the new version relies on optimistic locking.

### 6.2. Custom Cypher Must Also Respect Versions

SDN's optimistic locking applies during entity persistence operations that have `@Version`. Custom Cypher updating a node directly does not automatically execute repository version checks.

If a custom query needs to update a versioned entity, check the expected version and increment the version in the same statement:

```cypher
MATCH (p:Person {publicId: $publicId})
WHERE p.version = $expectedVersion
SET p.status = $status,
    p.version = p.version + 1
RETURN p
```

If no node matches the expected version, the application must distinguish a version conflict from a missing node. Never let one writer bypass versions while another uses optimistic locking.

## 7. Backfilling New Properties with Default Values

When adding a new property, first clarify the semantics of the default value. Do not assign a status like `ACTIVE` to every node if legacy data lacks sufficient evidence to conclude they are active.

For example, the application adds `status` and wants to mark unclassified legacy nodes:

```cypher
MATCH (p:Person)
WHERE p.status IS NULL
CALL {
    WITH p
    SET p.status = 'PENDING_REVIEW'
} IN TRANSACTIONS OF 500 ROWS
```

Only null properties are assigned values. Nodes that already have a status remain untouched.

If the domain genuinely dictates that all legacy nodes default to `ACTIVE`, you can replace the value in the query. However, confirm that rule with the data owner before executing.

## 8. Backfilling Derived Properties from Existing Data

New properties are sometimes computed from existing properties. For example, `normalizedEmail` is produced by trimming leading/trailing whitespace and lowercasing the email:

```cypher
MATCH (p:Person)
WHERE p.normalizedEmail IS NULL
  AND p.email IS NOT NULL
CALL {
    WITH p
    SET p.normalizedEmail = toLower(trim(p.email))
} IN TRANSACTIONS OF 500 ROWS
```

The query skips nodes without an email. This is intentional: missing source data should not be automatically turned into a synthetic value.

After backfilling, decide how to handle nodes without an email:

- Allow `normalizedEmail` to remain null.
- Prompt users to supply an email.
- Flag the node as needing review.
- Exclude the node from datasets requiring the new feature.

If you want to normalize all data, clearly define rules for nulls, empty strings, Unicode characters, and malformed data.

### 8.1. Backfilling Multiple Properties in the Same Batch

If multiple properties belong to the same node and share the same processing scope, you can update them in a single subquery:

```cypher
MATCH (p:Person)
WHERE p.publicId IS NULL
   OR p.version IS NULL
   OR p.status IS NULL
   OR (p.normalizedEmail IS NULL AND p.email IS NOT NULL)
CALL {
    WITH p
    SET p.publicId = coalesce(
            p.publicId,
            coalesce(toString(p.legacyId), randomUUID())
        ),
        p.version = coalesce(p.version, 0),
        p.status = coalesce(p.status, 'PENDING_REVIEW'),
        p.normalizedEmail = coalesce(
            p.normalizedEmail,
            toLower(trim(p.email))
        )
} IN TRANSACTIONS OF 500 ROWS
```

This reduces the number of node scans. The `coalesce()` expressions preserve existing values and only populate a property when it is still null.

If a derived property has complex computation rules or requires separate error handling, split it into a separate migration for easier testing and re-running.

## 9. Backfilling Properties on Relationships

Relationships can also lack properties after the domain model expands. For example, the application needs to add `membershipKey` to `MEMBER_OF` relationships:

```cypher
MATCH ()-[r:MEMBER_OF]-()
WHERE r.membershipKey IS NULL
CALL {
    WITH r
    SET r.membershipKey = randomUUID()
} IN TRANSACTIONS OF 500 ROWS
```

If the relationship gains a new property such as `roleStatus`, it can be backfilled according to business rules:

```cypher
MATCH ()-[r:MEMBER_OF]-()
WHERE r.roleStatus IS NULL
CALL {
    WITH r
    SET r.roleStatus = 'PENDING_REVIEW'
} IN TRANSACTIONS OF 500 ROWS
```

With SDN, these properties can be mapped in a `@RelationshipProperties` class. Distinguish business properties like `membershipKey` from `@RelationshipId`, which is the internal relationship identifier.

## 10. Verifying Data After Backfilling

Do not treat a query completing without errors as proof that the data is correct. Verify missing counts, duplicate counts, and derived values.

### 10.1. Verify Mandatory Properties Are Populated

```cypher
MATCH (p:Person)
WHERE p.publicId IS NULL
   OR p.version IS NULL
   OR p.status IS NULL
RETURN count(p) AS incompletePeople
```

If `normalizedEmail` is required for every node that has an email:

```cypher
MATCH (p:Person)
WHERE p.email IS NOT NULL
  AND p.normalizedEmail IS NULL
RETURN count(p) AS missingNormalizedEmail
```

### 10.2. Check for Duplicate Business IDs

```cypher
MATCH (p:Person)
WHERE p.publicId IS NOT NULL
WITH p.publicId AS publicId, count(*) AS occurrences
WHERE occurrences > 1
RETURN publicId, occurrences
ORDER BY occurrences DESC
```

If any rows are returned, resolve duplicates before creating a uniqueness constraint. Do not automatically reassign IDs of duplicate nodes without determining which relationships and external systems reference which ID.

### 10.3. Verify Derived Properties

```cypher
MATCH (p:Person)
WHERE p.email IS NOT NULL
  AND p.normalizedEmail <> toLower(trim(p.email))
RETURN p.publicId, p.email, p.normalizedEmail
LIMIT 50
```

This query helps catch values that do not match the agreed normalization rule.

### 10.4. Create Constraints Once Data Is Valid

After confirming IDs are non-null and duplicate-free, you can create the uniqueness constraint:

```cypher
CREATE CONSTRAINT person_public_id_unique
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.publicId IS UNIQUE
```

A uniqueness constraint ensures existing values do not duplicate one another; it does not require every node to carry the property. If both existence and uniqueness are needed, consider a node key constraint or existence constraint supported by your deployed Neo4j version and edition.

## 11. Idempotency and Resuming After Failures

With `CALL { ... } IN TRANSACTIONS`, each batch has its own transaction and commits independently. If a later batch fails, previously committed batches are preserved. This allows re-running the query if the backfill filter selects only remaining un-migrated data.

Example:

```cypher
MATCH (p:Person)
WHERE p.publicId IS NULL
CALL {
    WITH p
    SET p.publicId = randomUUID()
} IN TRANSACTIONS OF 500 ROWS
```

The first run might update 10,000 nodes and fail on the next batch. When re-run, nodes that already have `publicId` are no longer selected; the query continues processing the remaining nodes.

Idempotency must be ensured throughout the data logic:

- Select only unprocessed records.
- Do not regenerate IDs that already exist.
- Do not overwrite new properties that already hold valid values.
- Default values must have stable semantics.
- Do not create duplicate relationships or nodes with `CREATE` on re-runs.
- If the migration uses external data, have a stable source key to identify each row.

The Neo4j Data Ingestion Guide describes using batched transactions and processing state to determine how to resume after failures. <https://neo4j.com/docs/data-ingestion-guide/best-practices/resuming-failed-ingestions/>

## 12. Choosing Batch Size and Controlling Operational Impact

A batch size that is too large can bloat transaction state, hold locks too long, and exceed time or memory limits. Batches that are too small create many commits, increasing overhead and transaction log volume.

You can start with 500 or 1,000 nodes per batch, then measure in a staging environment with production-like data.

Monitor:

- Duration of each batch.
- Number of nodes/relationships updated.
- Transaction state and heap usage.
- Lock waits and deadlocks.
- Transaction log size.
- Database CPU and I/O load.
- Remaining missing record count after each run.

Do not enable `IN CONCURRENT TRANSACTIONS` right away. Backfilling relationships or highly connected nodes can cause multiple batches to contend for the same endpoint nodes and trigger deadlocks. Increase concurrency only when batches are genuinely independent or a data partitioning strategy is in place.

## 13. Rolling Out with Expand, Migrate, Contract

Data and application changes should be rolled out in phases to minimize the time the system spends in an incompatible state.

| Phase | Work |
| --- | --- |
| 1. Inventory | Count legacy data, check nulls, duplicates, and ID sources |
| 2. Expand | Add new mappings/properties compatibly; new writers start writing new properties |
| 3. Backfill | Run batched Cypher to populate IDs, versions, and new properties |
| 4. Validate | Check nulls, duplicates, derived values, and relationships |
| 5. Constrain | Create appropriate uniqueness/key/existence constraints |
| 6. Switch | Switch the application to read and write using the new model |
| 7. Contract | Remove old fields once no dependent application versions remain |

Specifically for `@Version`, ensure data already has versions before new code relies on optimistic locking. If old writers remain that neither write nor check versions, stop those writers during the backfill phase or deploy a controlled compatibility step.

Do not remove old fields immediately after backfilling. Keep them during the rollback window and verify consumers have switched to the new properties.

## 14. Managing Versioned Migrations

Migrations should be stored as versioned scripts and applied under control across local, test, staging, and production environments.

Neo4j Migrations is an option for tracking and applying schema/data changes via Cypher scripts or Java migrations. It integrates with Spring Boot and the Neo4j Java Driver. <https://neo4j.com/labs/neo4j-migrations/>

Split migrations into steps with clear responsibilities:

- Add constraints or indexes.
- Backfill business IDs.
- Backfill versions.
- Compute new properties.
- Verify and create final constraints.

For batch queries using `CALL ... IN TRANSACTIONS`, ensure the migration runner submits the query in an implicit transaction. If the runner wraps the entire script in an explicit transaction, the statement will be invalid; run batched backfills via separate auto-commit execution.

Each migration should document the affected node/relationship set, filter predicates, batch size, post-run verification checks, and how to resume on failure.

## 15. Common Mistakes

| Mistake | Cause | Resolution |
| --- | --- | --- |
| Using `elementId()` as a business ID | Internal element IDs have no stability guarantee across transactions | Backfill an application-generated ID |
| Assigning UUIDs to all nodes on every run | Query does not filter nodes missing IDs | Use `WHERE publicId IS NULL` |
| Using legacy IDs without checking for duplicates | Source data does not guarantee uniqueness | Check for duplicates before migrating |
| Adding `@Version` when legacy nodes lack versions | SDN has no stored version value to compare | Backfill version before enabling the new mapping |
| Incrementing version manually in services | Interferes with SDN's optimistic locking mechanism | Let SDN manage it; custom Cypher must explicitly check and increment version |
| Running large backfills in a single transaction | Large transaction state, difficult to resume on failure | Use `CALL ... IN TRANSACTIONS` |
| Wrapping `CALL ... IN TRANSACTIONS` in `@Transactional` | Statement only runs in an implicit transaction | Submit via auto-commit |
| Assigning defaults to every node | Overwrites values or creates semantically wrong data | Update only null properties and pick valid defaults |
| Creating a unique constraint while duplicates exist | Constraint cannot be created | Clean and verify data first |
| Only checking that the query succeeded | Misses remaining missing records or bad values | Run validation queries after migration |
| Backfilling relationships using `@RelationshipId` | Confuses internal ID with a business property | Create a separate property if the relationship needs a business key |
| Deleting old fields immediately after migration | Older application versions may still use them | Use expand-contract and preserve a rollback window |

## 16. Hands-On Workflow

Suppose you need to migrate `Person` nodes from `legacyId` to `publicId`, adding version, status, and normalized email.

**Step 1: Inspect existing data**

```cypher
MATCH (p:Person)
RETURN
    count(p) AS total,
    count(p.publicId) AS withPublicId,
    count(p.version) AS withVersion,
    count(p.status) AS withStatus,
    count(p.normalizedEmail) AS withNormalizedEmail
```

**Step 2: Check legacy IDs**

```cypher
MATCH (p:Person)
WHERE p.legacyId IS NOT NULL
WITH p.legacyId AS legacyId, count(*) AS occurrences
WHERE occurrences > 1
RETURN legacyId, occurrences
```

**Step 3: Backfill in batches**

```cypher
MATCH (p:Person)
WHERE p.publicId IS NULL
   OR p.version IS NULL
   OR p.status IS NULL
   OR (p.normalizedEmail IS NULL AND p.email IS NOT NULL)
CALL {
    WITH p
    SET p.publicId = coalesce(
            p.publicId,
            coalesce(toString(p.legacyId), randomUUID())
        ),
        p.version = coalesce(p.version, 0),
        p.status = coalesce(p.status, 'PENDING_REVIEW'),
        p.normalizedEmail = coalesce(
            p.normalizedEmail,
            toLower(trim(p.email))
        )
} IN TRANSACTIONS OF 500 ROWS
```

**Step 4: Verify data**

```cypher
MATCH (p:Person)
WHERE p.publicId IS NULL
   OR p.version IS NULL
   OR p.status IS NULL
RETURN count(p) AS incompletePeople
```

**Step 5: Find duplicate business IDs**

```cypher
MATCH (p:Person)
WHERE p.publicId IS NOT NULL
WITH p.publicId AS publicId, count(*) AS occurrences
WHERE occurrences > 1
RETURN publicId, occurrences
```

**Step 6: Create uniqueness constraint**

Run only after data is valid:

```cypher
CREATE CONSTRAINT person_public_id_unique
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.publicId IS UNIQUE
```

**Step 7: Switch the SDN mapping**

After confirming data is backfilled and writers are compatible, map the entity with `@Id`, `@Version`, and the new properties. Read existing legacy entities, create a new entity, and update an existing entity to verify the mapping.

## 17. Self-Check Questions

1. Why should internal IDs or `elementId()` not be used as long-term business IDs?
2. When should you backfill a separate ID property instead of changing the existing `@Id`?
3. Why does a business ID in SDN require a `@Version` field?
4. What is the initial value of `@Version Long`?
5. Why should version not be incremented manually in a service?
6. How does `WHERE p.publicId IS NULL` help make a migration idempotent?
7. Into what units does `CALL { ... } IN TRANSACTIONS OF 500 ROWS` split work?
8. Why cannot `CALL ... IN TRANSACTIONS` run inside `@Transactional`?
9. When a later batch fails, are previously committed batches rolled back?
10. Why is checking for duplicates necessary before creating a uniqueness constraint?
11. When backfilling derived properties, how should nodes missing source data be handled?
12. How does `@RelationshipId` differ from a relationship business property?
13. Why is checking old writers necessary before enabling `@Version`?
14. How does expand-migrate-contract reduce deployment risk?

## References

- [Neo4j Cypher Manual – CALL subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/)
- [Neo4j Data Ingestion Guide – Resuming a failed ingestion](https://neo4j.com/docs/data-ingestion-guide/best-practices/resuming-failed-ingestions/)
- [Neo4j Cypher Manual – Scalar functions: elementId() and randomUUID()](https://neo4j.com/docs/cypher-manual/current/functions/scalar/)
- [Spring Data Neo4j – Metadata-based Mapping and @Version](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Neo4j Migrations](https://neo4j.com/labs/neo4j-migrations/)

## Conclusion

Backfilling IDs, versions, and new properties is a data transformation step that must be planned before the application adopts the new domain model. With SDN, business IDs must be managed stably and entities using business IDs must have `@Version`; legacy data versions must be initialized before enabling optimistic locking.

Write conditional Cypher backfills that update only missing properties and split large datasets into batched transactions. After running, check nulls, duplicates, derived data, and constraints before switching the application to the new mapping. Combining versioned migrations, compatible writers, and the expand-migrate-contract workflow keeps graph data changes resumable after errors and easy to control during deployment.
