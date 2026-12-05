# Checking Compatibility While Old and New Applications Run Concurrently

This lesson belongs to the **Data Migration** chapter of the **SPRING_DATA_NEO4J** module. When deploying a new version using rolling, blue-green, or canary deployments, old and new application instances may connect to the same Neo4j database concurrently for a period of time. Both versions may read and write to the same graph even though they interpret node structures, properties, and relationships differently.

Therefore, data migrations must keep the graph compatible with all still-running application versions. A seemingly simple change such as renaming a property, relationship type, or label can break the old version's ability to read new data, or cause the new version to miss data recently written by the old version.

The right strategy is **expand the structure first, migrate data while staying compatible, and only then remove the old structure**. This pattern is commonly called expand–migrate–contract or parallel change. It breaks a breaking change into multiple small steps that can be deployed and verified independently.

## 1. Why Must Old and New Applications Be Compatible?

Suppose application v1 stores a user's name in the `fullName` property:

```cypher
(:Person {id: 'p-42', fullName: 'Nguyen An'})
```

Version v2 wants to rename the property to `displayName`:

```cypher
(:Person {id: 'p-42', displayName: 'Nguyen An'})
```

If `fullName` is deleted as soon as v2 deploys, still-running v1 instances cannot read the name. If only `displayName` is written, v1 may create or update `fullName` in ways v2 cannot see. If backfilling finishes before v1 instances stop, a write from v1 can cause the two properties to diverge.

During the rollout, the graph may be accessed by:

- v1 instances that only know `fullName`.
- v2 instances that know both `fullName` and `displayName`.
- Migration jobs reading and updating legacy nodes.
- Other consumers or batch jobs still using legacy Cypher queries.

Compatibility is not only for web applications. Scheduled jobs, workers, import scripts, reports, integration services, and operational queries may also be graph writers or readers. Before contracting old schema, identify every client still using it.

## 2. Distinguishing Application Migrations from Neo4j DBMS Upgrades

This lesson focuses on **graph data model compatibility while multiple application versions run concurrently**. These are changes to labels, properties, relationships, constraints, indexes, and how the application maps entities.

Upgrading the Neo4j DBMS is a separate process. Moving between Neo4j major versions may require reviewing configuration, application code, and plugins. Official Neo4j guidance recommends testing upgrade/migration procedures and compatibility in a test environment before changing production. Do not treat a property migration in the graph as a substitute for a server upgrade procedure.

## 3. Compatibility Dimensions to Evaluate

A change may be compatible in one dimension while breaking another. Before writing a migration, evaluate at least these dimensions:

| Compatibility Dimension | Question to Answer |
|---|---|
| Reader compatibility | Can the old application still read the graph after expansion? Can the new application read unmigrated nodes? |
| Writer compatibility | Do writes from the old version cause the new version to miss or misread data? |
| Mapping compatibility | Can old and new SDN entities save to the same graph without unintentionally deleting or overwriting data? |
| Query compatibility | Do derived queries, `@Query`, Cypher-DSL, reports, and batch jobs still run? |
| Constraint/index compatibility | Does existing data satisfy requirements before adding a new constraint? Are indexes ready to serve queries? |
| API compatibility | Can old clients still understand DTOs, JSON fields, and messages sent to external systems? |
| Rollback compatibility | Can you revert to the previous version during the rollback window without losing new data? |

A change is considered safe only when all active readers and writers behave deterministically with the graph at each phase.

## 4. The Expand–Migrate–Contract Pattern

The overall workflow has three phases:

1. **Expand:** add new structures in a way that does not break the old application. Old properties or relationships remain; new fields may not yet be populated.
2. **Migrate:** update legacy data in batches while keeping readers/writers compatible. Verify record counts, missing data, and discrepancies between old and new structures.
3. **Contract:** after all old applications and jobs have stopped using the old structure, switch completely to the new structure and only then delete old properties, labels, or relationships.

```text
Initial graph
  fullName
      |
      v
EXPAND
  fullName + displayName
  v1 still reads/writes fullName
  v2 reads fullName, writes both
      |
      v
MIGRATE
  backfill displayName from fullName
  verify data and reconcile discrepancies
      |
      v
SWITCH READS
  v3 reads displayName, falls back to fullName
  v3 still writes both during rollback window
      |
      v
CONTRACT
  v4 only reads/writes displayName
  remove fullName only after rollback window expires
```

The contract phase is the breaking phase. Perform it only when no instances, workers, or consumers still require the old structure and the rollback window requiring compatibility has elapsed.

## 5. Example: Renaming a Property in Spring Data Neo4j

Suppose the v1 entity maps the `fullName` property:

```java
package com.example.graph.domain;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String fullName;

    // constructors, getters and setters
}
```

The new version wants to use `displayName`. Do not change the mapping and delete the old field in a single release. Instead, the first compatibility release maps both properties:

```java
package com.example.graph.domain;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("Person")
public class Person {

    @Id
    private String id;

    @Property("fullName")
    private String legacyFullName;

    private String displayName;

    public String getNameDuringCompatibility() {
        return legacyFullName;
    }

    public String getLegacyFullName() {
        return legacyFullName;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void rename(String name) {
        this.legacyFullName = name;
        this.displayName = name;
    }

    // constructors, getters and setters
}
```

In this compatibility release, `fullName` remains the canonical read source. Every rename operation must write both properties in the same save. That lets v1 continue reading `fullName`, while ensuring new writes from v2 also populate `displayName`.

Do not update only the entity. Audit all writers such as services, import jobs, custom repository fragments, and direct Cypher queries to ensure they adhere to the dual-write rule during this phase.

## 6. Rollout Sequence for a Property Rename

A safe sequence for the `fullName` to `displayName` example:

| Phase | Running Versions | Reader | Writer |
|---|---|---|---|
| Initial | v1 | v1 reads `fullName` | v1 writes `fullName` |
| Compatibility release | v1 + v2 | v1 reads `fullName`; v2 still reads `fullName` | v1 writes `fullName`; v2 writes both `fullName` and `displayName` |
| Backfill | v2 | v2 reads `fullName` | v2 writes both; migration syncs `displayName` from `fullName` |
| Read switch | v2 + v3 | v2 reads `fullName`; v3 reads `displayName`, falls back to `fullName` | Both continue writing both |
| New-only release | v4 | v4 reads `displayName` | v4 writes `displayName`; perform only after v1/v2 and rollbacks to `fullName`-only versions have expired |

Why v2 still reads `fullName` while v1 is running: v1 could update `fullName` after v2 wrote `displayName`. If v2 prioritized `displayName` too early, the new value could be staler than `fullName`. Keeping `fullName` as the canonical read source during the mixed-writer phase prevents reading an unsynchronized copy.

Run the final backfill only after all v1 instances, workers, and legacy jobs have stopped or upgraded. Then v3 can switch its read source to `displayName` while falling back to `fullName` to handle incomplete nodes. v3 still dual-writes so rolling back from v3 to v2 can still read `fullName`; before v4 stops writing the old property, the rollback window for v1/v2 must end. v3 can remain a supported rollback target because it reads `displayName` as its primary source.

## 7. Dual-Writes Must Be Atomic and Consistent

In the compatibility release, both properties should be updated in the same entity save or the same transaction. Suppose a service injects `PersonRepository` and updates a `Person` entity:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;

public void changeDisplayName(Person person, String newName) {
    person.rename(newName);
    personRepository.save(person);
}
```

If two properties are written in two independent requests, one request can succeed while the other fails. The graph then falls into a diverged state that readers cannot predict. Use a single `save` or one transaction encompassing both changes.

With custom Cypher, set both properties in the same statement:

```cypher
MATCH (p:Person {id: $id})
SET p.fullName = $displayName,
    p.displayName = $displayName
RETURN p
```

Keep parameter binding for input values. Never concatenate user-supplied data directly into Cypher strings.

If multiple writers update the same entity concurrently, define the authoritative data source and conflict-resolution rules. Dual-writing does not automatically solve lost updates; it only ensures one writer writes both fields with the same value in the same operation.

## 8. Idempotent Batched Backfills

Backfilling moves existing data to the new structure. A good migration can be re-run without creating duplicates or overwriting valid new values.

Once all v1 writers have stopped, you can run batches to synchronize the property:

```cypher
MATCH (p:Person)
WHERE p.fullName IS NOT NULL
  AND (p.displayName IS NULL OR p.displayName <> p.fullName)
WITH p
ORDER BY p.id
LIMIT $batchSize
SET p.displayName = p.fullName
RETURN count(p) AS migrated
```

The migration runner loops the statement with an appropriate `batchSize` until `migrated` equals 0. Each batch is a separate commit unit. Filtering by discrepancy makes re-runs safe: already-synchronized nodes no longer fall into the set needing updates.

If using `Neo4jClient` to execute batches, bind `batchSize` as a parameter and read `migrated` from the result. Do not run one giant transaction over millions of nodes when you can split it into small batches, because oversized transactions increase memory usage, lock duration, and long rollback risk.

For large graphs, use a cursor over a stable ID or a checkpoint tracking progress. The migration runner needs a mechanism to prevent two instances from running the same job concurrently if the operation is not designed for concurrent execution. If a job stops midway, it must resume from the checkpoint or re-run without corrupting data.

## 9. Backfilling While Old Writers Still Run

It is not always possible to stop all old writers before starting data migration. In that case, separate an initial backfill from a final reconciliation pass:

- While v1 and v2 run concurrently, v2 still reads `fullName`; v2 writes both properties. Backfilling can prepare legacy nodes, though `displayName` is not yet treated as authoritative.
- After v1 leaves the system, run a final full reconciliation pass to synchronize the last updates v1 wrote to `fullName`.
- Switch readers to `displayName` only when the final reconciliation pass shows zero discrepancies.

If an external writer outside the application cannot be upgraded immediately, keep compatibility rules for that writer or adjust the ingestion pipeline before switching readers. A backfill completed at a point in time does not guarantee data stays valid if a writer remains that updates only the old property.

## 10. Compatible Reads During the Transition

After backfilling and stopping v1, v3 can prefer the new property and fall back to the old one:

```java
import com.example.graph.domain.Person;

public String getEffectiveDisplayName(Person person) {
    if (person.getDisplayName() != null) {
        return person.getDisplayName();
    }
    return person.getLegacyFullName();
}
```

Fallback is useful for unmigrated data or records created by an un-upgraded ingestion stream. However, fallback should not become a permanent crutch hiding an incomplete migration. Track how many records still trigger fallback and define clear exit criteria before removing the old property.

If a new property can validly hold an empty value, clearly distinguish `null`, empty strings, and invalid values per business rules. Do not use a careless fallback operator that replaces valid new data with legacy values.

## 11. Changing Node Labels

Labels are also part of the graph schema. Suppose v1 queries `:Customer` while v2 wants to use `:Client`. If you swap the label immediately, v1 queries will stop finding nodes.

A compatible transition keeps both labels during the transition period:

```cypher
MATCH (c:Customer)
SET c:Client
RETURN count(c) AS updated
```

During this phase:

- v1 continues matching `:Customer`.
- v2 can match `:Client`.
- New writers must attach both labels to new nodes while v1 remains active.
- Once all old readers/writers have stopped and data is verified, a contract migration can remove the `Customer` label.

With Spring Data Neo4j, the `@Node` mapping determines the label the repository uses. If the new entity declares only the new label, confirm every node already carries that label before switching all queries. Custom Cypher, relationship traversals, indexes, and constraints attached to the old label must also be audited.

## 12. Changing Relationship Types or Edge Structure

Renaming a relationship type, such as `MEMBER_OF` to `PARTICIPATES_IN`, can also cause old readers to lose edges. During the transition, retain the old relationship and create the new relationship using a stable migration key to avoid duplication on re-runs.

Example assuming each old relationship has a unique, non-null `migrationKey` property:

```cypher
MATCH (p:Person)-[old:MEMBER_OF]->(g:Group)
WHERE old.migrationKey IS NOT NULL
MERGE (p)-[current:PARTICIPATES_IN {migrationKey: old.migrationKey}]->(g)
SET current += properties(old)
RETURN count(current) AS processed
```

`MERGE` with endpoints and a stable key allows the migration to be re-run without creating duplicate relationships. If old relationships lack a stable key, establish edge identity according to business rules before migrating; do not assume a pair of nodes has at most one relationship between them.

v2 readers can match both relationship types in Cypher queries:

```cypher
MATCH (p:Person)-[r:MEMBER_OF|PARTICIPATES_IN]->(g:Group)
RETURN DISTINCT p, g
```

If the SDN entity currently uses `@Relationship(type = "MEMBER_OF")`, that annotation maps only the declared type. To read both types during the transition, use custom Cypher or design an explicit temporary mapping. Avoid mapping the same logical edge twice into a collection without a deduplication rule.

Delete old relationships only after all queries, services, jobs, and application versions have switched to the new type. Check relationship properties, direction, and cardinality as well; migrating the type correctly while losing properties or reversing edge direction is still a broken migration.

## 13. Adding Mandatory Properties and New Constraints

An additive change like adding a `tenantId` property can still break the application if new code assumes the property always exists while legacy nodes have not been backfilled yet.

The sequence should be:

1. Add the property to the new mapping as nullable or with a fallback.
2. Deploy new writers so all newly created nodes include `tenantId`.
3. Backfill `tenantId` on existing nodes using deterministic business rules.
4. Verify no nodes remain missing or invalid.
5. Add constraints or switch code to require the new value.

Example checking for missing data:

```cypher
MATCH (p:Person)
WHERE p.tenantId IS NULL
RETURN count(p) AS missingTenantId
```

If `externalId` must be unique within the `Person` label, create the uniqueness constraint only after inspecting and cleaning duplicate data. In this example, `tenantId` is mandatory, though not necessarily unique:

```cypher
CREATE CONSTRAINT person_external_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.externalId IS UNIQUE
```

`IF NOT EXISTS` avoids errors when a matching constraint already exists, but it does not make violating data valid. Neo4j can reject constraint creation if the current graph contains duplicates or values violating the constraint. Therefore, run verification queries beforehand and observe the constraint creation outcome.

## 14. New Indexes Must Be Ready Before Switching Queries

If v2 shifts queries to a new property, create the corresponding index during the expand phase before enabling the new query in production:

```cypher
CREATE INDEX person_display_name IF NOT EXISTS
FOR (p:Person)
ON (p.displayName)
```

Indexes may need time for population. While an index is still in the `POPULATING` state, queries cannot use it yet. Check status:

```cypher
SHOW INDEXES
```

Shift traffic to index-dependent queries only after the index enters the `ONLINE` state. When creating a uniqueness constraint, Neo4j also creates a backing index; there is no need to create another duplicate range index on the same schema. Inspect `SHOW CONSTRAINTS` and `SHOW INDEXES` to confirm the actual state.

## 15. Migrations Must Be Re-Runnable and Observable

Migration jobs typically run longer than ordinary requests. Design them as operational jobs with clear state:

- **Idempotent:** re-runs do not create duplicate relationships, overwrite valid data, or lose newer updates.
- **Batched:** split into small chunks, each with a commit boundary and reasonable timeout.
- **Checkpointed:** persist progress or use filter predicates to identify unprocessed records.
- **Single owner or coordinated:** avoid multiple runners executing the same job simultaneously without a concurrency strategy.
- **Metrics:** log processed, missing, mismatched, and failed record counts along with per-batch durations.
- **Bounded retries:** retry transient errors, but never infinitely retry data or constraint errors.
- **Dry run:** allow counting and previewing change scope before writing to production.

Do not let every application instance run the same heavy migration automatically on startup. A separate deployment job or coordinated migration runner gives better control over ordering, write privileges, concurrency, and audit logs.

## 16. Monitoring Compatibility During Rollout

Do not advance to the next phase solely because a deployment succeeded. Monitor both application state and data state.

For a property rename, you can measure remaining missing or diverged nodes:

```cypher
MATCH (p:Person)
WHERE p.fullName IS NOT NULL
  AND (p.displayName IS NULL OR p.displayName <> p.fullName)
RETURN count(p) AS pendingMigration
```

Separately measure cases that lack the old value while having the new value, or nodes created after rollout. If the domain permits `fullName` to be null, do not invent a new value automatically; define explicit transformation rules.

Operational signals to monitor:

- Instance counts by version and requests still arriving from v1.
- Workers, cron jobs, and consumers still using old properties/relationships.
- Rate of reads falling back from the new property to the old property.
- Count of nodes missing the new property or holding differing values.
- Mapping errors, constraint errors, and query errors after switching readers.
- Query latency, index states, and query plans after changing properties or labels.

Switch readers only when data is reconciled and all old writers have stopped. Contract only when no old readers remain and the rollback window has ended.

## 17. Testing the Old/New Version Matrix

Before rolling out, build a test matrix simulating combinations that can occur in production:

| Reader | Writer | Graph State | Expected Result to Verify |
|---|---|---|---|
| v1 | v1 | Only old property | Existing behavior remains correct |
| v1 | v2 | Both old and new properties | v1 can still read data written by v2 |
| v2 | v1 | v1 only updates old property | v2 still reads the latest value from the canonical old source |
| v2 | v2 | Dual-write | Both properties updated with the same value |
| v3 | v2 | Backfilled | v3 reads new property; v2 still reads old property |
| v3 | v3 | Dual-write | Can roll back to v2 within the allowed window |
| v4 | v4 | Only new property | No dependency on old property after contract |

Integration tests should persist data with the v1 entity and read it with the v2 entity; then persist with the v2 entity and confirm v1 can still read the old property. Test custom Cypher, derived queries, and relationship mappings too, as they may not follow the same code path.

Test the migration job with partially migrated data, re-run multiple times, halt mid-batch, and resume. Verify total node/relationship counts, key properties, and uniqueness remain accurate. A test running migrations only from an empty graph cannot catch compatibility issues in legacy production data.

## 18. Rollback Plan

Rolling back is not just redeploying the old binary. The old version needs a graph state it understands.

During the rollback window:

- Retain the old property or relationship and keep dual-writing if the old version needs to read them.
- Do not remove labels or constraints that old queries still rely on.
- Do not change the semantics of the old field while still claiming it is compatible.
- Keep migration scripts re-runnable and provide a reverse reconciliation path if the domain permits.
- Define clearly when rollback is no longer supported; perform contract only after that milestone.

If v4 stops writing the old property, you cannot assume rolling back to v1/v2 is still safe: versions reading only `fullName` may see stale values. Therefore, the rollback window for those versions must close before deploying v4. v3 can remain a rollback target if it reads `displayName` first and uses `fullName` only as a fallback. After deleting the old property and removing legacy mappings, rolling back to a version dependent on that property is no longer supported without a reverse migration or a tested backup restore.

## 19. Changes That Commonly Break Compatibility

| Change | Risk While Old/New Coexist | Safe Transition |
|---|---|---|
| Renaming a property | Old code misses new field; new code misses old field | Add new property, dual-write, backfill, switch reads, then remove old field |
| Renaming a label | Queries on old label miss nodes | Attach both old and new labels, switch readers, then remove old label |
| Renaming a relationship type | Old traversals stop seeing edges | Create new type in parallel, keep a stable edge key, switch readers and writers |
| Adding a mandatory property | Existing nodes lack a value | Nullable/fallback, backfill, verify, then enforce |
| Changing a data type | Old parsers or mappings fail on the new type | Add a separate transition property, normalize data, and verify before switching |
| Reversing relationship direction | Old traversals cannot find relationships | Create new edges with the right direction, keep old edges during transition |
| Removing enum or changing status values | Old code does not recognize new values | Expand allowed values first, deploy compatible readers, then narrow |
| Removing old indexes/constraints | Slow queries or lost data protection | Create and verify new indexes/constraints before removing old ones |

## 20. Distinguishing Data Compatibility from API Compatibility

Applications often expose REST APIs, message events, or file exports at the same time. A safe graph migration does not automatically make the API safe.

If JSON v1 returns `fullName`, API v2 can add `displayName` while keeping `fullName` as long as old clients consume it. Similarly, when emitting events, a new producer should not drop fields old consumers still read. Use versioning or a schema registry if messaging systems need explicit contracts.

Decoupling API DTOs from SDN entities lets you change graph mappings without forcing response contracts to change simultaneously. An entity can hold both legacy and new properties during the migration, while DTOs decide which fields are exposed for each API version.

## 21. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| v1 cannot find nodes after deployment | Old property or label was deleted too early | Expand first and retain old structures until all old readers stop |
| v2 displays stale data | v1 wrote the old property after backfill | Keep the old field canonical during mixed-writer phase; reconcile after v1 stops |
| Running migration twice creates duplicate relationships | No stable migration key or non-idempotent operations | Use business keys and `MERGE` with explicit identity |
| Constraint creation fails | Graph contains duplicate or violating data | Inspect and clean data before creating the constraint |
| New queries remain slow | Index is still `POPULATING` or queries do not use the index | Check `SHOW INDEXES`, wait for `ONLINE`, and inspect query plan |
| Binary rollback succeeds but data is broken | Contract deleted old fields or stopped dual-writes | Keep old structures during rollback window and define clear contract milestones |
| New nodes are not backfilled | Migration scanned once while old writers were still active | Run a final reconciliation pass after old writers stop |
| Saving SDN entity causes unintended data loss | Mapping or relationship persistence has unexpected semantics | Inspect generated Cypher and run integration tests with old/new entities |
| Two migration runners edit the same dataset simultaneously | Lack of coordination or checkpointing | Use one coordinated runner or design migrations safe for concurrent execution |

## 22. Pre-Contract Checklist for Old Schema

Remove old properties, labels, or relationships only after confirming the following conditions:

- [ ] No old application instances remain running.
- [ ] No workers, cron jobs, imports, reports, or consumers still use the old structure.
- [ ] New writers have been populating the new structure completely for the required duration.
- [ ] Backfill and the final reconciliation pass are complete.
- [ ] No missing or mismatched records remain per business rules.
- [ ] New queries are tested and required indexes are `ONLINE`.
- [ ] New constraints are created and verified if required by the domain.
- [ ] Rollback window has ended or an approved recovery plan is in place.
- [ ] Dashboards and logs show no unexpected fallback or old-structure access.
- [ ] Contract migration can run safely and is recorded in deployment history.

## 23. Key Principles to Remember

- Treat the graph schema as a contract across all application versions, workers, and queries accessing Neo4j.
- Use expand–migrate–contract for breaking changes.
- Retain old properties/labels/relationships while old readers remain active.
- Dual-write old and new values in the same transaction or write operation.
- Maintain a clear canonical source while old and new writers coexist.
- Run idempotent batched backfills and a final reconciliation after old writers stop.
- Switch readers once new data is complete; contract once old readers and the rollback window end.
- Create new indexes/constraints before new queries or writers depend on them; check status and existing data.
- Test the version matrix, entity mappings, custom Cypher, migration jobs, and rollbacks.
- Separate graph data model migrations from Neo4j DBMS upgrade procedures.

When multiple Spring Data Neo4j versions operate concurrently, migration safety depends on deployment ordering and how each version reads and writes the graph. Retaining old structures during the transition, adding new structures compatibly, transforming data in a controlled manner, and contracting only when zero old consumers remain is the way to minimize data loss and service disruption.

## References

- [Neo4j Upgrade and Migration Guide – Introduction and preparation](https://neo4j.com/docs/upgrade-migration-guide/current/)
- [Neo4j Cypher Manual – Create indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/create-indexes/)
- [Neo4j Cypher Manual – Show indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/list-indexes/)
- [Neo4j Cypher Manual – Create constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/create-constraints/)
- [Spring Data Neo4j – Object mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping.html)
- [Spring Data Neo4j – Persisting entities](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
