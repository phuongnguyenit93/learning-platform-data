# Changing Labels, Properties, or Relationship Types in Phases

Renaming a label, property, or relationship type in Neo4j is a data-structure change that multiple application versions may interact with simultaneously. If you update the mapping in code and immediately delete the old structure, running application instances or background jobs that have not yet been upgraded may fail to read the graph. The safe approach is to roll out the migration in phases: expand with the new structure, synchronize data, switch the application to the new structure, verify, and only then remove the old structure.

In the `SPRING_DATA_NEO4J` module, mappings are declared via `@Node`, `@Property`, and `@Relationship`. These annotations describe how SDN reads and writes the graph; they do not automatically alter data already stored in the database. Therefore, migrations must coordinate Cypher scripts, application versions, repositories/queries, and a rollback plan.

## 1. Why Must Migrations Run in Phases?

Suppose the system currently has:

- Label `LegacyPerson`, to be renamed to `Person`.
- Property `name`, to be renamed to `fullName`.
- Relationship type `FRIEND_OF`, to be renamed to `KNOWS`.

These are three distinct graph changes:

| Element | Old Structure | New Structure | Transformation Approach |
|---|---|---|---|
| Label | `:LegacyPerson` | `:Person` | Add the new label, then remove the old label |
| Property | `name` | `fullName` | Copy values to the new property, then remove the old property |
| Relationship type | `:FRIEND_OF` | `:KNOWS` | Create a new relationship with the same endpoints/properties, then delete the old relationship |

Neo4j does not provide a single generic rename operation for properties or relationship types. Changing mapping annotations in Java also does not automatically move data. You must run migrations on the graph and maintain compatibility while application instances are rolled out gradually.

A direct one-shot migration can cause errors such as:

1. The old application still queries `:LegacyPerson`.
2. The migration deletes the `LegacyPerson` label before all instances are upgraded.
3. Requests routed to old instances can no longer find nodes.

For properties and relationship types, the consequences are similar: old code reads `name` or `FRIEND_OF`, while the migration has already deleted them. Use the *expand–migrate–contract* strategy to avoid an incompatibility window between the graph and the code.

## 2. The Expand–Migrate–Contract Strategy

A typical workflow consists of six phases:

```mermaid
flowchart TD
    A[0. Audit structures and consumers] --> B[1. Expand: add new label/property/relationship]
    B --> C[2. Deploy compatible app: dual-read, dual-write]
    C --> D[3. Backfill legacy data in batches]
    D --> E[4. Validate data and switch read path to new form]
    E --> F[5. Stop writing old form, wait for old versions to drain]
    F --> G[6. Contract: remove old label/property/relationship]
```

| Phase | Goal | Gate to Proceed |
|---|---|---|
| Audit | Find every reader, writer, query, index, constraint, and job using the old structure | Have a consumer inventory and verification criteria |
| Expand | Allow the graph to hold both old and new structures simultaneously | Old code still continues to work |
| Compatibility release | Read both forms and dual-write during the transition | All active writers have been upgraded |
| Backfill | Migrate existing data | Re-runnable without creating drift or duplicates |
| Cutover | Read and write using the new structure | Data validation passes, no old writers remain |
| Contract | Delete old structures and clean up migration metadata | Appropriate observation/rollback window has passed and zero old consumers remain |

Do not start the contract phase just because a backfill run reported success. Check applications, background workers, reports, operational scripts, external integrations, and ETL jobs that may still use the old structure.

## 3. Preparing Mappings in Spring Data Neo4j

SDN uses annotations to map domain types to the graph. Example before migration:

```java
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("LegacyPerson")
public class Person {

    @Id
    private String id;

    private String name;

    @Relationship(type = "FRIEND_OF")
    private List<Person> friends;
}
```

After moving to the new structure, the target mapping might be:

```java
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String id;

    @Property("fullName")
    private String name;

    @Relationship(type = "KNOWS")
    private List<Person> friends;
}
```

`@Property("fullName")` maps the Java field `name` to the graph property `fullName`; it does not copy the old `name` to `fullName`. Likewise, `@Node("Person")` and `@Relationship(type = "KNOWS")` describe the new mapping; they do not automatically add the new label or convert existing relationships.

During the compatibility phase, a single field mapping does not automatically dual-read/dual-write two property names or two relationship types. Use custom Cypher, a DTO/read model, or a transition layer in the service to support both structures. Once the migration completes, switch entity mappings to the target annotations and remove the compatibility code.

## 4. The Expand Phase for Labels

Labels can be added to nodes without removing old labels. For example, adding `Person` to every node that currently has `LegacyPerson`:

```cypher
MATCH (p:LegacyPerson)
WHERE NOT p:Person
SET p:Person;
```

This operation is idempotent: re-running does not add a duplicate label because labels form a set on a node. For large graphs, execute in batches:

```cypher
MATCH (p:LegacyPerson)
WHERE NOT p:Person
CALL {
    WITH p
    SET p:Person
} IN TRANSACTIONS OF 1000 ROWS;
```

`CALL { ... } IN TRANSACTIONS` splits the work into small transactions to reduce data volume and locking in each transaction. This style of query must run outside any enclosing explicit transaction; do not wrap it inside a `@Transactional` method sharing the same transaction. You can execute it via an autocommit session/command or handle batching at the application layer.

During the transition, nodes carry both labels:

```cypher
(:LegacyPerson:Person {id: 'P-100', name: 'An'})
```

Old application versions can still find `LegacyPerson`; new application versions can find `Person`. When new instances create nodes during the compatibility phase, ensure the nodes also receive the old label if old consumers still need to read them. You can dual-write the label with a Cypher statement after node creation:

```cypher
MATCH (p:Person {id: $id})
SET p:LegacyPerson;
```

Stop adding the old label only after all old instances and consumers have been upgraded. Before switching the primary mapping to `@Node("Person")`, verify that existing nodes already carry the new label.

### Compatible Reads During the Transition

If there are both new nodes and unbackfilled old nodes, a query can read both labels:

```cypher
MATCH (p)
WHERE p:LegacyPerson OR p:Person
RETURN p;
```

When both labels exist on the same node, the `OR` predicate still returns only one row for that node in this pattern. However, avoid writing two `MATCH` branches joined by `UNION ALL` without deduplication, because a node carrying both labels would appear twice.

## 5. The Expand and Backfill Phase for Properties

Renaming property `name` to `fullName` requires preserving old values while the new application starts using the new name.

### Copying Legacy Data

For small graphs, you can backfill directly:

```cypher
MATCH (p:Person)
WHERE p.name IS NOT NULL
  AND p.fullName IS NULL
SET p.fullName = p.name;
```

The `p.fullName IS NULL` condition allows the migration to be re-run without overwriting new values already written via application dual-writes. If the two properties follow different normalization rules, transform values according to the agreed domain rules instead of copying blindly.

For large graphs, backfill in batches:

```cypher
MATCH (p:Person)
WHERE p.name IS NOT NULL
  AND p.fullName IS NULL
CALL {
    WITH p
    SET p.fullName = p.name
} IN TRANSACTIONS OF 1000 ROWS;
```

### Dual-Write in the Application Release

In the compatibility release, all writers must simultaneously write both the old and new properties. For example, a Cypher statement updating a profile:

```cypher
MATCH (p:Person {id: $id})
SET p.name = $name,
    p.fullName = $name;
```

Readers can prefer the new value and fall back to the old one:

```cypher
MATCH (p:Person {id: $id})
RETURN coalesce(p.fullName, p.name) AS displayName;
```

`coalesce()` returns the first non-`null` value. This is a compatible read pattern during the backfill phase; after verifying that all nodes have `fullName`, switch the read path to the new property.

### Final Mapping in the Entity

Once all writers write the new property and legacy data has been migrated, the entity can use:

```java
@Property("fullName")
private String name;
```

The Java field remains `name`, while SDN reads/writes the `fullName` property. If the Java API also needs to rename the field to `fullName`, you can rename the field and accessors separately within the same release; the graph migration remains an independent concern.

## 6. The Expand and Backfill Phase for Relationship Types

Unlike labels and properties, a relationship type cannot be changed directly on an existing relationship. You need to create a new relationship with the same direction and endpoints and copy the properties to preserve.

Suppose the graph has:

```cypher
(a:Person)-[r:FRIEND_OF {since: date('2020-01-01')}]->(b:Person)
```

and you want to migrate it to:

```cypher
(a:Person)-[r:KNOWS {since: date('2020-01-01')}]->(b:Person)
```

### Preserving Parallel Relationships

If multiple relationships of the same type can exist between two nodes, do not rely on a plain `MERGE (a)-[:KNOWS]->(b)` to identify the old relationship. Doing so would collapse edges that represent distinct events. Every relationship needs a stable key so the migration can identify the corresponding edge accurately.

Prefer using an existing business key on the relationship. If none exists, while the old relationships are still present you can assign a temporary migration key derived from `elementId(r)`:

```cypher
MATCH ()-[r:FRIEND_OF]->()
WHERE r._migrationKey IS NULL
SET r._migrationKey = elementId(r);
```

This key is used solely to pair relationships during the migration, not as a business ID or permanent identifier. Keep the old relationships until the new copies have been verified.

### Creating New Relationships in Batches

```cypher
MATCH (a:Person)-[old:FRIEND_OF]->(b:Person)
CALL {
    WITH a, old, b
    MERGE (a)-[new:KNOWS {_migrationKey: old._migrationKey}]->(b)
    SET new = properties(old)
} IN TRANSACTIONS OF 1000 ROWS;
```

`MERGE` uses the endpoints, new type, and `_migrationKey` to locate or create the exact copy. `SET new = properties(old)` copies properties from the old relationship to the new one. Because the old relationship still exists, the migration can be re-run; the same migration key matches the already-created copy instead of creating an extra edge.

If the relationship has its own business key, use that key instead of `_migrationKey`. If the domain allows multiple identical relationships between the same endpoints without a key, add a migration identifier before copying; comparing only endpoint pairs is not enough to preserve edge multiplicity.

### Dual-Write and Dual-Read for Relationships

During the compatibility release, writers must create both `FRIEND_OF` and `KNOWS` with the same endpoints, keys, and business properties. Readers can accept both types:

```cypher
MATCH (a:Person)-[r:FRIEND_OF|KNOWS]->(b:Person)
WHERE a.id = $personId
RETURN a, r, b;
```

Do not use `UNION ALL` between two queries without deduplication; the same logical relationship may exist under both types during the dual-write phase. If using SDN entity mapping with `@Relationship(type = "KNOWS")`, that mapping describes only the new type. To read both types during the transition, use custom Cypher/read models or a deliberately designed compatibility mapping.

## 7. Switching the Application to the New Structure

Once backfilling is complete and all writers have been upgraded, switch the read path to the new structure. In the current example:

- Label: new queries and mappings use `Person`.
- Property: read `fullName`, write `fullName`.
- Relationship: read and write `KNOWS`.

Before contracting, deploy a release that stops writing the old label/property/relationship without deleting the old data yet. Maintain an observation period to detect any queries or consumers still reading the old structure.

Do not simultaneously change all mappings and delete old data in a single big-bang release if the system has multiple instances or multiple consumers. Separating cutover from contract gives you a window to roll back the application while the old data still exists.

### Indexes and Constraints for the New Structure

If new queries filter on the new label/property, create the necessary indexes or constraints before shifting traffic:

```cypher
CREATE RANGE INDEX person_full_name_idx IF NOT EXISTS
FOR (p:Person)
ON (p.fullName);
```

If `id` is the business key, create a uniqueness constraint on the new label after verifying the data contains no duplicates:

```cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.id IS UNIQUE;
```

New indexes/constraints must be ready before cutover. Inspect them with `SHOW INDEXES` and `SHOW CONSTRAINTS`; use `PROFILE` with representative queries to confirm the query planner uses the appropriate index.

## 8. Validating Data Before Contracting

Do not just verify that the migration statement ran without errors. Verify the data for each type of change.

### Verify the New Label Covers All Old Nodes

```cypher
MATCH (p:LegacyPerson)
WHERE NOT p:Person
RETURN count(p) AS missingNewLabel;
```

The result must be `0` before removing the old label. If there are new nodes carrying only `Person`, they do not affect this query because it only checks nodes still carrying the old label.

### Verify Properties Are Backfilled and Consistent

```cypher
MATCH (p:Person)
WHERE p.name IS NOT NULL
  AND p.fullName IS NULL
RETURN count(p) AS missingFullName;
```

Check for differing values:

```cypher
MATCH (p:Person)
WHERE p.name IS NOT NULL
  AND p.fullName IS NOT NULL
  AND p.name <> p.fullName
RETURN count(p) AS mismatchedNames;
```

If the migration normalized data, compare using the same normalization rule rather than requiring the raw strings to be identical.

### Verify Relationships Were Copied

```cypher
MATCH ()-[old:FRIEND_OF]->()
WHERE NOT EXISTS {
    MATCH ()-[new:KNOWS {_migrationKey: old._migrationKey}]->()
}
RETURN count(old) AS missingNewRelationships;
```

The result must be `0`. You can also cross-check total counts by type:

```cypher
MATCH ()-[r:FRIEND_OF]->()
RETURN count(r) AS oldCount;

MATCH ()-[r:KNOWS]->()
RETURN count(r) AS newCount;
```

Equal totals are a useful signal, though insufficient on their own to prove corresponding edges match in endpoints and properties. Verify by migration key, direction, source/target, and critical business properties.

## 9. The Contract Phase: Removing Old Structures

Contract only after:

- All application instances and background workers use the new structure.
- No readers/writers or integrations remain dependent on the old structure.
- Backfill and validation pass all criteria.
- New indexes/constraints are ready.
- The observation and rollback window defined by the operations plan has elapsed.

### Removing Old Properties

```cypher
MATCH (p:Person)
WHERE p.name IS NOT NULL
REMOVE p.name;
```

### Removing Old Labels

```cypher
MATCH (p:LegacyPerson)
REMOVE p:LegacyPerson;
```

### Deleting Old Relationship Types

```cypher
MATCH ()-[r:FRIEND_OF]->()
DELETE r;
```

For large graphs, run contract operations in batches using `CALL { ... } IN TRANSACTIONS OF 1000 ROWS`, just like the backfill phase. Do not delete old relationships before confirming the new relationships have complete endpoints and properties.

After removing the old structures, you can remove the temporary `_migrationKey` on the new relationships if the application does not need it:

```cypher
MATCH ()-[r:KNOWS]->()
WHERE r._migrationKey IS NOT NULL
REMOVE r._migrationKey;
```

Keep migration metadata if it serves auditing or reconciliation; if deleting it, record verification results before cleaning up.

## 10. Batch Migrations, Checkpoints, and Re-Runnability

Migrations on large graphs must be able to resume after a timeout or mid-run failure. A batch should have these characteristics:

1. Processes a bounded number of nodes/relationships.
2. Selects only un-migrated data.
3. Records processed counts and error counts.
4. Can be re-run without creating duplicates or overwriting newer data.
5. Has verification queries after each batch or phase.

The property backfill example checks `fullName IS NULL`, making it re-runnable. The relationship copy example uses `_migrationKey` inside `MERGE`, so subsequent runs match the already-created relationship. For more complex migrations, you can store checkpoints by ID or on a migration metadata node, provided checkpoints and data batches are updated consistently.

`IN TRANSACTIONS` only works in implicit transactions. If calling a migration through a service annotated with `@Transactional`, remove the enclosing transaction for that query or split batches into separate calls, each running in an independent transaction. Never create one giant transaction for the entire graph simply to simplify the code.

## 11. Rollback and Backward Compatibility

Before the contract phase, rollback usually means reverting the application to the previous version because both old and new data still exist. However, if the new version wrote different values to the two properties or relationship types, simply rolling back the application binary will not guarantee old data reflects new updates accurately.

Therefore, during the compatibility window:

- Dual-writes must keep both representations synchronized.
- If asynchronous processing is involved, implement retries and sync status checks.
- Do not allow two versions to write conflicting values without a conflict-resolution rule.
- Retain old data until the rollback window closes.
- Log checkpoints, counts, and validation results so you can resume or reverse in a controlled manner.

After the contract phase, rollback may require a reverse migration to reconstruct the old property, label, or relationship from the new structure. Do not assume `git revert` will restore deleted graph data.

## 12. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Old instances cannot find nodes after deployment | Old label was removed too early | Keep the old label during the compatibility window |
| New property is null | Only `@Property` changed, data was not backfilled | Copy properties with batched Cypher |
| New values overwritten by legacy data | Backfill did not check target property or old writers are still active | Dual-write before backfill and only backfill when the new property is missing |
| Relationships duplicated | Migration used `CREATE` without a migration key | Use a business key or temporary key for idempotent `MERGE` |
| Lost parallel relationships | Merged solely on endpoints and type | Use a per-relationship key to preserve multiplicity |
| New relationships missing properties | Copied only endpoints, omitted `properties(old)` | Copy and verify business properties |
| SDN queries fail to read new relationships | `@Relationship(type = ...)` still uses the old type | Update mappings and compatible queries in phases |
| Batch migration fails inside `@Transactional` | `IN TRANSACTIONS` cannot be nested inside an explicit transaction | Run in an implicit transaction or batch from the application |
| Index unused after cutover | Index is not `ONLINE` yet or query does not match index | Check `SHOW INDEXES`, `PROFILE`, and predicates |
| Cannot roll back application after contract | Old structures were already deleted | Contract only after the observation window; prepare reverse migrations if needed |

## 13. Self-Check

1. Why does changing `@Node`, `@Property`, or `@Relationship` not automatically migrate an existing graph?
2. How do the three phases—expand, migrate, and contract—differ?
3. Why should dual-writing happen before or during legacy data backfill?
4. How can a new label be added so old instances can still read the nodes?
5. Why does the `newProperty IS NULL` condition help make property backfills safe to re-run?
6. How do relationship types differ from properties such that migrations must create new edges?
7. Why is a migration key needed when copying parallel relationships?
8. Can `CALL { ... } IN TRANSACTIONS` run inside an explicit `@Transactional`?
9. What must be verified before deleting old labels, properties, or relationship types?
10. Why might rolling back after the contract phase require a reverse data migration?

Treat changing a label, property, or relationship type as a data contract change between the graph and all its consumers. Expand the graph first, deploy compatible read/write code, backfill in re-runnable batches, validate data and indexes, fully switch to the new mapping, and only then remove old structures. This approach lets Spring Data Neo4j and the Neo4j graph evolve under control while the system continues serving live requests.

## References

- [Neo4j Cypher Manual — SET labels and properties](https://neo4j.com/docs/cypher-manual/current/clauses/set/)
- [Neo4j Cypher Manual — REMOVE labels and properties](https://neo4j.com/docs/cypher-manual/current/clauses/remove/)
- [Neo4j Cypher Manual — CREATE and MERGE relationships](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Neo4j Cypher Manual — CALL subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/)
- [Spring Data Neo4j — Object mapping and relationship metadata](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
