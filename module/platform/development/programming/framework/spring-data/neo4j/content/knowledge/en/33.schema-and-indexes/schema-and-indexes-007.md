# Checking Index and Constraint Status Before Serving Application Traffic

A Spring Data Neo4j application can start up successfully while indexes are still being built, constraints are missing, or the actual schema differs from what the application version expects. Once traffic arrives, queries may run slowly because indexes are not yet `ONLINE`, writes may fail due to duplicate data, or the application may rely on a uniqueness constraint that was never deployed.

Before marking the application ready, verify the schema directly against Neo4j: confirm that indexes are `ONLINE`, check whether any are `FAILED` or still `POPULATING`, verify that required constraints exist on the right labels/properties, and ensure indexes have the right types and definitions. `SHOW INDEXES`, `SHOW CONSTRAINTS`, and `db.awaitIndexes()` are essential tools for this verification step.

## 1. Why Check the Schema Before Receiving Traffic?

Indexes and constraints affect both performance and data correctness:

- **Indexes** help Neo4j find nodes or relationships by label/type and property without scanning the entire matching dataset.
- **Uniqueness constraints** prevent multiple nodes or relationships from sharing the same property value within the constrained scope.
- **Existence/type constraints** can guarantee that required properties exist or match an expected type, depending on the constraint kind and Neo4j edition/version.
- **Constraint-backed indexes** are indexes managed by Neo4j to enforce constraints; they should not be treated as standalone indexes that can be dropped arbitrarily.

When creating a new index, Neo4j usually needs population time to read existing data and build the index structure. During that period, the index may be in the `POPULATING` state; once ready for use, its state transitions to `ONLINE`. If population fails, the index enters the `FAILED` state along with a failure message.

The application should not treat a `CREATE INDEX` or `CREATE CONSTRAINT` statement returning success as proof that all indexes are ready to serve queries. Status must be verified after migrations complete.

## 2. Viewing All Indexes with SHOW INDEXES

Neo4j provides the `SHOW INDEXES` administrative command to inspect existing indexes in the selected database:

```cypher
SHOW INDEXES;
```

The output includes fields such as name, index type, entity type, labels or relationship types, property list, population state, completion percentage, and failure details.

To display the key columns for readiness verification:

```cypher
SHOW INDEXES
YIELD name, type, entityType, labelsOrTypes, properties,
      state, populationPercent, owningConstraint, failureMessage
RETURN name, type, entityType, labelsOrTypes, properties,
       state, populationPercent, owningConstraint, failureMessage
ORDER BY name;
```

Fields to pay attention to:

| Field | Meaning |
|---|---|
| `name` | Index name in the database |
| `type` | Index type, such as `RANGE`, `TEXT`, `POINT`, `FULLTEXT`, `LOOKUP`, or `VECTOR` |
| `entityType` | Whether the index applies to `NODE` or `RELATIONSHIP` |
| `labelsOrTypes` | Indexed node labels or relationship types |
| `properties` | Properties included in the index, in exact declared order for composite indexes |
| `state` | Population state such as `POPULATING`, `ONLINE`, or `FAILED` |
| `populationPercent` | Population progress while the index is being built |
| `owningConstraint` | Constraint owning the index, if this is a constraint-backed index |
| `failureMessage` | Error details if index creation did not succeed |

Names and certain columns may vary across Neo4j versions. Check the output of `SHOW INDEXES` on your deployed server version when writing administrative scripts.

### Filtering Indexes That Are Not Ready

```cypher
SHOW INDEXES
YIELD name, type, state, populationPercent, failureMessage
WHERE state <> 'ONLINE'
RETURN name, type, state, populationPercent, failureMessage
ORDER BY name;
```

Results should be categorized:

- `POPULATING`: the index is still being built; wait for completion and check again.
- `FAILED`: population failed; read `failureMessage`, identify the root cause, and resolve it before serving traffic that depends on the index.
- `ONLINE`: the index is ready for queries.

A database can have one index `ONLINE` while another is `POPULATING`. Do not merely check that at least one index is online; verify every required index against the expected schema.

## 3. Waiting for Index Population to Finish

Neo4j provides the `db.awaitIndexes()` procedure to wait for populating indexes to become ready, accepting a timeout in seconds:

```cypher
CALL db.awaitIndexes(300);
```

This command waits up to 300 seconds. After the procedure completes, still run `SHOW INDEXES` to confirm that expected indexes are actually `ONLINE` and none are `FAILED`.

You can wait for a specific index using `db.awaitIndex()`:

```cypher
CALL db.awaitIndex('person_email_index', 300);
```

Awaiting indexes is useful during migrations or deployment preparation steps. Never call `db.awaitIndexes()` inside regular business requests; it is an administrative operation that may block for a long time. If it times out, the deployment must report not-ready and log which indexes have not finished.

## 4. Checking Constraints with SHOW CONSTRAINTS

Indexes accelerate queries; constraints protect data invariants. Use `SHOW CONSTRAINTS` to inspect existing constraints:

```cypher
SHOW CONSTRAINTS;
```

To focus on key columns:

```cypher
SHOW CONSTRAINTS
YIELD name, type, entityType, labelsOrTypes, properties, ownedIndex
RETURN name, type, entityType, labelsOrTypes, properties, ownedIndex
ORDER BY name;
```

Verify both names and definitions:

- `type`: constraint type, such as `UNIQUENESS`, `NODE_KEY`, or existence/type constraints depending on edition and version.
- `entityType`: `NODE` or `RELATIONSHIP`.
- `labelsOrTypes`: constrained label or relationship type.
- `properties`: property or set of properties covered by the constraint.
- `ownedIndex`: backing index managed by the constraint, if any.

A uniqueness constraint on `Person.email` differs from a regular index on `Person.email`: an index assists lookups, whereas a constraint prevents `Person` nodes from sharing the same email. If the application relies on email as a unique identifier, a regular index alone is not enough.

### Checking Data Before Creating a Uniqueness Constraint

Before adding a uniqueness constraint, check whether existing data contains duplicate values:

```cypher
MATCH (p:Person)
WHERE p.email IS NOT NULL
WITH p.email AS email, count(*) AS occurrences
WHERE occurrences > 1
RETURN email, occurrences
ORDER BY occurrences DESC;
```

If the query returns rows, clean up or merge duplicate records before creating the constraint. Neo4j cannot create a uniqueness constraint successfully if existing data violates the condition.

Note: a uniqueness constraint does not require every node to have the property. Nodes missing `email` do not violate uniqueness. If business rules require the property to always be present, add an existence constraint where supported by your edition/version or enforce validation in the application layer.

## 5. Distinguishing Standalone Indexes from Constraint-Owned Indexes

Neo4j creates backing indexes to enforce uniqueness/key constraints. The `owningConstraint` column in `SHOW INDEXES` indicates an index owned by a constraint. Correspondingly, `SHOW CONSTRAINTS` can display `ownedIndex`.

Example of creating a uniqueness constraint:

```cypher
CREATE CONSTRAINT person_email_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email IS UNIQUE;
```

Neo4j creates and manages the index needed for this constraint. Do not drop the backing index directly with `DROP INDEX`; if you need to alter the constraint, act on the owning constraint via `DROP CONSTRAINT` and recreate the updated definition after checking data.

Standalone indexes can be created separately to accelerate queries:

```cypher
CREATE RANGE INDEX person_name_index IF NOT EXISTS
FOR (p:Person)
ON (p.name);
```

When auditing, distinguish these two cases to avoid accidentally dropping an index supporting a data invariant.

## 6. Comparing Actual Definitions Against the Expected Schema

Checking only the name of an index or constraint is insufficient. An index named `person_email_index` might exist yet apply to a different property, different label, or an inappropriate index type.

Example expected schema:

| Object | Expected definition |
|---|---|
| `person_email_unique` | Uniqueness constraint on `Person` node, `email` property |
| `person_name_index` | Range index on `Person` node, `name` property |
| `order_created_at_index` | Range index on `Order` node, `createdAt` property |

During deployment, compare the `type`, `entityType`, `labelsOrTypes`, and `properties` columns from the output against the definitions versioned in your migrations. If the name matches but the definition differs, treat it as schema drift and halt the rollout to investigate.

`IF NOT EXISTS` makes schema creation statements repeatable without throwing errors when a matching structure already exists. It is not a migration mechanism to repair an old index/constraint with the wrong definition. Do not edit already-executed migrations; create a new migration to apply controlled schema changes.

## 7. Verifying Index Usage in Query Plans

An `ONLINE` index does not mean every query uses it. Queries must have patterns and predicates compatible with the index.

Example query finding a person by email:

```cypher
EXPLAIN
MATCH (p:Person {email: $email})
RETURN p;
```

In the plan, look for appropriate operators such as `NodeUniqueIndexSeek` when backed by a uniqueness constraint or `NodeIndexSeek` when using a range index. Exact operator names depend on index type, Neo4j version, and query phrasing.

`EXPLAIN` builds the plan without executing the query. `PROFILE` executes the query and reports actual metrics such as rows, db hits, and timing/operators:

```cypher
PROFILE
MATCH (p:Person)
WHERE p.email = $email
RETURN p;
```

Only use `PROFILE` in test environments or when you fully understand the query's effects; for write queries, `PROFILE` still executes the mutations. Do not run `PROFILE` carelessly on production write statements.

## 8. Readiness Checks Before Opening Traffic

A deployment workflow can be broken into stages:

```mermaid
flowchart TD
    A[Deploy schema migration] --> B[Create or update indexes and constraints]
    B --> C[Wait for index population]
    C --> D[SHOW INDEXES and SHOW CONSTRAINTS]
    D --> E{Definitions correct and required indexes ONLINE?}
    E -->|No| F[Stop rollout and report schema failure]
    E -->|Yes| G[Run representative EXPLAIN checks]
    G --> H[Mark application Ready]
```

Suggested workflow:

1. Run schema migrations in a deployment step with appropriate privileges.
2. Wait for required indexes to finish populating.
3. Verify that indexes and constraints exist with the exact expected definitions.
4. Confirm no required index is in `POPULATING` or `FAILED` state.
5. Run representative query plan checks if query performance is a release gate.
6. Only after all conditions pass, mark the application ready to receive traffic.

In multi-replica systems, avoid letting all instances execute DDL migrations simultaneously at startup. Use a single migration job or leader coordination mechanism; application instances should only verify schema and readiness. This reduces DDL contention and yields consistent rollout outcomes.

Readiness probes should reflect the ability to serve traffic, while liveness probes only verify whether the process is alive. An unready schema should typically fail readiness, not trigger continuous process restarts.

## 9. Deploying Controlled Schema Migrations

In development environments, indexes and constraints might be created manually via Cypher. For production, store DDL in versioned migrations, review them alongside code, and apply them in order.

Example migration:

```cypher
// V004__person_schema.cypher
CREATE CONSTRAINT person_email_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email IS UNIQUE;

CREATE RANGE INDEX person_name_index IF NOT EXISTS
FOR (p:Person)
ON (p.name);
```

Migrations should be tested on production-like data because creating a uniqueness constraint can fail when legacy data has duplicates. For large indexes, population can take time and consume resources. Schedule migrations appropriately, monitor progress, and do not open index-dependent traffic before verifying `ONLINE`.

Do not rely on SDN or the application auto-creating schemas at startup to manage production. Mapping annotations describe how Java maps the graph; versioned migrations are where schema changes, rollback strategies, and deployment history are controlled.

## 10. Access Privileges When Inspecting Schemas

`SHOW INDEXES`, `SHOW CONSTRAINTS`, schema creation/deletion, and certain administrative procedures require corresponding privileges. Runtime application accounts normally only need read/write privileges on business data; do not grant schema admin privileges to every application instance just so it can inspect or modify schemas.

You can separate roles:

- **Migration identity:** authorized to create, alter, and drop indexes/constraints during deployment.
- **Application identity:** authorized to access business data and read required schema metadata if policy permits.
- **Operations identity:** used to investigate index states, failure messages, and query plans.

If the application lacks privileges to run `SHOW` or administrative procedures, run verification steps inside the migration/operations job rather than skipping checks or over-privileging the runtime account.

## 11. Common Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Seeing `CREATE INDEX` succeed and opening traffic immediately | The index may still be `POPULATING` | Wait and verify `ONLINE` via `SHOW INDEXES` |
| Not checking for `FAILED` indexes | Queries may lack the expected index | Read `failureMessage`, fix the root cause, and re-run the migration |
| Checking only index names | May use the wrong label, property, or index type | Verify the full definition |
| Confusing regular indexes with uniqueness constraints | Duplicate data can still be written | Check `SHOW CONSTRAINTS` and create needed constraints |
| Dropping a constraint's backing index | Constraint may be affected or operation rejected | Manage the owning constraint instead |
| Using `IF NOT EXISTS` expecting to fix old definitions | Schema drift remains | Create a new migration to drop/recreate cleanly |
| Creating a uniqueness constraint while data has duplicates | Migration fails | Run duplicate detection queries and clean up first |
| Letting every replica run DDL on startup | Increases contention and makes rollouts unpredictable | Use a single migration job |
| Running `PROFILE` on production write queries | The query actually executes and mutates data | Use `EXPLAIN` or test in an isolated environment |
| Treating readiness and liveness identically | An unready schema can cause endless container restarts | Use readiness to gate traffic and liveness for process health |

## 12. Hands-on Exercise

Suppose an application has `Person` nodes with `email`, `name` and `Order` nodes with `createdAt`.

1. Create a uniqueness constraint `person_email_unique` on `Person.email`.
2. Create a range index `person_name_index` on `Person.name`.
3. Run `SHOW INDEXES` and record `type`, `labelsOrTypes`, `properties`, `state`, and `populationPercent`.
4. Run `CALL db.awaitIndexes(300)` and then re-check whether required indexes are `ONLINE`.
5. Run `SHOW CONSTRAINTS` and confirm the email constraint matches the right label/property.
6. Insert duplicate email data in a test environment, run a duplicate-detection query, and observe constraint creation failing until the data is cleaned.
7. Use `EXPLAIN` on a query looking up a `Person` by email and check the seek operator.
8. Intentionally alter an index definition in a test environment to simulate schema drift; explain why `IF NOT EXISTS` does not automatically fix the old definition.
9. Design a readiness gate: the application only accepts traffic once required constraints exist and required indexes are `ONLINE`.

After completing the exercise, make sure you can explain the difference between indexes and constraints, population states, backing indexes, schema drift, and why migrations must be separated from individual application replica startup.

## Conclusion

Before serving traffic, verify indexes and constraints directly in Neo4j instead of relying solely on schema creation statements having executed. `SHOW INDEXES` reports definitions and population states; `db.awaitIndexes()` waits for indexes to finish populating; `SHOW CONSTRAINTS` confirms data invariants. Compare names, types, labels/types, and properties against the expected schema, check representative query plans, and only mark the application ready once all required components are ready. Managing DDL with versioned migrations executed once keeps deployments safe, verifiable, and traceable.

## References

- [Neo4j Cypher Manual – SHOW INDEXES](https://neo4j.com/docs/cypher-manual/current/indexes/search-performance-indexes/list-indexes/)
- [Neo4j Cypher Manual – SHOW CONSTRAINTS](https://neo4j.com/docs/cypher-manual/current/constraints/managing-constraints/)
- [Neo4j Operations Manual – Indexes](https://neo4j.com/docs/operations-manual/current/performance/index-configuration/)
- [Neo4j Cypher Manual – EXPLAIN and PROFILE](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/)
