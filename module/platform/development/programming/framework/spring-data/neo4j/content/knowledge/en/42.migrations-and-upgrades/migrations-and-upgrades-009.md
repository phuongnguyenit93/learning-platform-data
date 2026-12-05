# Designing Pre-Upgrade Regression Tests for Data, Transactions, and Performance

A Spring Data Neo4j or Neo4j DBMS upgrade can alter how the application maps entities, executes Cypher, manages transactions, and uses indexes. An application starting up successfully does not prove that data remains accurate or that business flows behave as before. You need a regression suite running against a representative data copy and the exact target version combination planned for deployment.

Pre-upgrade regression testing has three goals:

1. **Preserve data:** nodes, relationships, properties, constraints, and indexes still satisfy business invariants.
2. **Preserve transaction behavior:** commits, rollbacks, concurrent updates, and read-after-write remain accurate.
3. **Preserve performance:** critical queries and business flows still meet agreed latency, throughput, and resource thresholds.

After this lesson, you will be able to:

- Build a compatibility matrix across Neo4j DBMS, Spring Boot, Spring Data Neo4j, Java Driver, and JDK.
- Create a staging rehearsal environment from a backup or dump of representative data.
- Write invariant checks for nodes, relationships, properties, and schemas.
- Test entity mapping, custom Cypher, and relationship properties data.
- Verify rollbacks, optimistic locking, retries, and read/write consistency.
- Measure a performance baseline using comparable workloads, data, and configurations.
- Analyze query plans using `EXPLAIN` and `PROFILE`.
- Define acceptance criteria, deployment plans, and recovery procedures.

## 1. Regression Testing Must Start with a Version Matrix

A Spring Data Neo4j application depends on more than the Neo4j server version. Behavior also depends on the Spring Boot version, Spring Data Neo4j (SDN), Neo4j Java Driver, JDK, plugins, and deployment configuration.

Before making changes, record at least the following components:

| Component | Information to Record |
|---|---|
| Neo4j DBMS | Full version, edition, standalone vs. cluster |
| Spring Boot | Version and dependency management in use |
| Spring Data Neo4j | SDN version and Spring Data release train |
| Neo4j Java Driver | Actual Driver version in the dependency tree |
| JDK | Runtime version and build version |
| Plugins/extensions | APOC, Graph Data Science, custom procedures, and their versions |
| Database | Database name, size, node/relationship counts, main label/type counts |
| Schema | Constraints, indexes, index states, and applied migrations |
| Runtime | Heap, page cache, CPU, RAM, disk, network, and connection pool settings |

Do not upgrade every component at once and run only a single aggregate test. When results change, it becomes very hard to tell whether the cause lies in the DBMS, Driver, SDN, Cypher, or JDK. If your support path allows, test incremental changes and retain results from each step.

### Building a Test Matrix

A minimal matrix may include:

| Neo4j DBMS | Application | Purpose |
|---|---|---|
| Current version | Current application | Baseline for comparison |
| Current version | Candidate application | Isolate impact of upgrading SDN, Driver, or JDK |
| Target version | Candidate application | Verify the exact combination to deploy |
| Target version | Current application | Run only if compatibility is required during rollout or application rollback |

Not every combination is vendor-supported. Only run combinations meaningful to your deployment strategy and confirmed compatible.

Neo4j Java Driver 6.x currently supports connecting to Neo4j 4.4.x, 5.x, 2025.x, and 2026.x; the Driver requires Java 17 or higher. That does not mean every SDN version supports all of these server combinations. Check the matrix and dependencies managed by the exact Spring Boot/SDN release, then verify the actual Driver version in your application.

Neo4j switched to calendar versioning starting with 2025.01. When an upgrade path crosses an LTS milestone, follow the checkpoints and upgrade path specified in that exact version's documentation. Do not assume you can jump directly between two versions just because the Driver can connect to both.

## 2. Preparing a Rehearsal Environment from Real Data

Tests against an empty graph rarely catch issues with cardinality, legacy data, missing properties, misdirected relationships, or slow queries on large graphs. The rehearsal environment should use a data copy whose size and distribution closely mirror production.

Preparation procedure:

1. Select a backup or dump from a clearly defined point in time.
2. Restore it into an isolated Neo4j DBMS running the matching source version.
3. Check the consistency of the database or backup.
4. Run the current application and regression suite to confirm the copy reflects the baseline state.
5. Create an additional copy for trial upgrades, migrations, and candidate testing.
6. Record the duration of restore, migration, startup, data verification, and recovery.

Never run write tests directly against the production database. If data contains sensitive information, mask or anonymize it according to policy before loading it into test environments; masking should preserve relationships and data distributions well enough for valid testing.

### Checking Consistency Before Upgrading

Neo4j provides the administrative command:

~~~bash
neo4j-admin database check neo4j
~~~

This command checks the consistency of a database, dump, or full backup. The database must be offline for this check; do not run it against a live running database. Options are available to check the graph, indexes, counts, and property ownership according to your verification needs.

After restoring, run the consistency check again before rehearsing the upgrade. If the source database already had structural corruption, post-upgrade regression results will obscure pre-existing errors versus issues introduced by the new version.

### Backup and Rollback Are Part of the Test

Neo4j does not support downgrading a database after an upgrade. If an upgrade or migration fails, the DBMS recovery path is restoring a backup taken before the change. Therefore, rehearsals must prove a backup can be restored successfully, not merely that a backup command produced a file.

Record:

- Timestamp and source version of the backup.
- Databases and schemas included in the backup.
- Neo4j versions eligible to restore that backup per documentation.
- Restore time and post-restore verification checks.
- How to repoint applications back to the restored endpoint/database.
- How to handle writes that occurred after the backup timestamp.

For application-only upgrades, rolling back the application may be simpler. If store formats changed or backward-incompatible migrations ran, do not assume redeploying the old binary alone is sufficient.

## 3. Defining Data Invariants to Preserve

A good data test suite states what must hold true about the graph after upgrading. Do not compare only total node counts, because identical node counts can hide missing relationships, altered properties, or wrong labels.

Choose invariants grounded in the domain:

| Data Group | Example Invariant |
|---|---|
| Nodes | Every `Order` has a business key; no duplicate order codes |
| Relationships | Each `Order` links to the proper `Customer` according to business rules |
| Relationship properties | Quantities, roles, or timestamps on relationships remain intact |
| Properties | Data types, null values, enums, and temporal values map accurately |
| Graph topology | Critical paths are not lost; no duplicate relationships are created |
| Schema | Constraints and indexes match expected labels/types, properties, and states |
| Business aggregates | Totals, statuses, daily order counts, and aggregates remain unchanged beyond expected deltas |

If a migration intentionally transforms data, explicitly write down the expected transformation. For instance, an old property is renamed, a relationship is split into two types, or data is normalized into new nodes. In that case, the criterion is not two identical snapshots, but equivalence under the transformation rules.

### Checking Node and Relationship Counts

Example checking order count:

~~~cypher
MATCH (o:Order)
RETURN count(o) AS orderCount
~~~

Checking order placement relationship count:

~~~cypher
MATCH (:Customer)-[r:PLACED]->(:Order)
RETURN count(r) AS placedRelationshipCount
~~~

Run the same queries before and after upgrading on the same snapshot. If designed data changes occurred, compare against expected counts calculated from the migration.

### Checking Business Keys and Required Properties

Find missing or duplicate order codes:

~~~cypher
MATCH (o:Order)
WITH o.orderCode AS code, count(*) AS total
WHERE code IS NULL OR total > 1
RETURN code, total
~~~

The query must return empty if every `Order` has a unique `orderCode`. If the system relies on a uniqueness constraint, verify constraint metadata and test writing duplicate data in a dedicated test environment to confirm the constraint is actually enforced.

### Checking Missing Relationships

For example, every `Order` must be placed by a `Customer`:

~~~cypher
MATCH (o:Order)
WHERE NOT EXISTS {
    MATCH (:Customer)-[:PLACED]->(o)
}
RETURN o.orderCode AS orderWithoutCustomer
~~~

This query detects `Order` nodes lacking an incoming `PLACED` relationship. If business rules allow orders without a `Customer` yet, narrow the predicate by status or specific rules instead of applying the invariant across all data.

### Comparing Snapshots by Business Key

For deeper comparison, fetch a deterministically ordered projection:

~~~cypher
MATCH (c:Customer)-[r:PLACED]->(o:Order)
RETURN
    c.customerCode AS customerCode,
    type(r) AS relationshipType,
    r.placedAt AS placedAt,
    o.orderCode AS orderCode,
    o.status AS status,
    o.totalAmount AS totalAmount
ORDER BY customerCode, orderCode
~~~

Export results before and after upgrading, then compare by business key and business properties. If computing checksums, normalize ordering, temporal formatting, decimal representation, and null values before hashing. Never use internal node IDs or internal relationship IDs as comparison keys because they are not durable business identifiers across migrations/restores.

## 4. Testing Spring Data Neo4j Schema and Mapping

Upgrading SDN or Neo4j can affect mapping metadata, converters, custom queries, and graph hydration. Regressions must read and write entities representing every key mapping pattern.

### Checking Constraints and Indexes

Capture schema metadata before upgrading:

~~~cypher
SHOW CONSTRAINTS
YIELD name, type, entityType, labelsOrTypes, properties
RETURN name, type, entityType, labelsOrTypes, properties
ORDER BY name
~~~

And indexes:

~~~cypher
SHOW INDEXES
YIELD name, type, entityType, labelsOrTypes, properties, state, owningConstraint
RETURN name, type, entityType, labelsOrTypes, properties, state, owningConstraint
ORDER BY name
~~~

After migrations run on the target version, compare the schema against the baseline or target schema. Indexes must be in the `ONLINE` state before benchmarking. A `POPULATING` index can drastically alter measurements and query plans.

### Testing Entity Mapping

Create tests for every property type used by the application:

- Strings, numbers, booleans, and enums.
- Optional properties that are null or absent.
- Temporal values, spatial values, and custom converters.
- Entities with business IDs or SDN-generated IDs.
- One-to-one, one-to-many, and many-to-many relationships.
- Relationship properties with `@RelationshipProperties`.
- Entities with `@Version` for optimistic locking.

For each important entity, test both directions: save an entity and read it back; and read pre-existing fixture data to verify the entity hydrates properly. Testing only `save` can miss read or graph-mapping bugs.

Do not assume relationship collections are ordered unless business rules mandate ordering. If ordering is required, store an explicit ordering property on the relationship or related entity and assert against that property.

### Testing Custom Cypher and Mapping Results

Custom queries can return multiple records for the same root node when expanding across relationships. SDN maps per record; if a query produces one record per relationship, the root entity may be duplicated or the graph may be hydrated incompletely.

Example query collecting related relationships and nodes into a single record:

~~~cypher
MATCH (c:Customer {customerCode: $customerCode})-[r:PLACED]->(o:Order)
RETURN c, collect(r) AS relationships, collect(o) AS orders
~~~

For every custom query, verify:

- Number of root entities returned.
- No unexpected duplicate root entities.
- Relationship directions and types are right.
- Relationship properties retain all values.
- Related entities are fully hydrated.
- Projections or DTOs preserve column names and types read by code.

Spring Data Neo4j has specific notes regarding custom queries and collecting relationships/nodes for mapping. During upgrades, re-run these queries on data with many relationships to catch Cartesian product or record duplication bugs.

## 5. Testing Data Migrations in a Repeatable Manner

A data migration should have explicit inputs, transformation rules, and output criteria. In the rehearsal environment, run the migration on a restored copy and verify results before applying it to production.

Example property migration:

~~~cypher
MATCH (o:Order)
WHERE o.legacyStatus IS NOT NULL
SET o.status = o.legacyStatus
REMOVE o.legacyStatus
RETURN count(o) AS migratedOrders
~~~

Do not run this example verbatim if your data follows different transformation rules. Clarify:

- Which nodes are within migration scope.
- How missing or malformed data is handled.
- Expected number of updated records.
- Whether the migration can be rerun safely.
- Whether checkpoints or batch sizes are needed for large graphs.
- How to check for remaining unmigrated data.

An idempotent migration can be rerun without corrupting data. Use predicates clearly distinguishing before/after states, business keys, and constraints to avoid creating duplicate nodes or relationships. If a migration is non-idempotent, record completion state and enforce safeguards against re-execution.

After migrating, re-run the invariant queries from the previous section. Do not check only the updated node count; verify new values, cleanup of old properties, relationships, and business aggregates.

## 6. Testing Transactions and Rollbacks

Transactions ensure changes within a unit of work commit together or roll back on failure. Regressions must verify the actual transaction boundaries used by services.

Example service creating an `Order` and relationship in the same transaction:

~~~java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orderRepository;
    private final Neo4jClient neo4jClient;

    public OrderService(
            OrderRepository orderRepository,
            Neo4jClient neo4jClient) {
        this.orderRepository = orderRepository;
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public void createOrderThenFail(Order order, String customerCode) {
        orderRepository.save(order);

        neo4jClient.query("""
                MATCH (c:Customer {customerCode: $customerCode})
                MATCH (o:Order {orderCode: $orderCode})
                CREATE (c)-[:PLACED]->(o)
                """)
            .bind(customerCode).to("customerCode")
            .bind(order.getOrderCode()).to("orderCode")
            .run();

        throw new IllegalStateException("Simulated failure");
    }
}
~~~

This example assumes `Order` uses `orderCode` as its business ID. With this identifier style, the entity should declare a `@Version Long` field as shown in the optimistic locking section below so SDN manages new/existing state and checks concurrent updates.

In an integration test, call the service from a test method without an outer wrapping transaction, assert the exception is thrown, then read in a fresh transaction to verify neither the `Order` nor the relationship exists. This proves both operations participated in the same Spring transaction.

Example test assertions:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Test
@Transactional(propagation = Propagation.NOT_SUPPORTED)
void rollsBackOrderAndRelationshipTogether() {
    Order order = new Order("ORD-ROLLBACK-01", "NEW");

    assertThatThrownBy(() ->
        orderService.createOrderThenFail(order, "CUS-01")
    ).isInstanceOf(IllegalStateException.class);

    assertThat(orderRepository.findById("ORD-ROLLBACK-01")).isEmpty();

    long relationshipCount = neo4jClient.query("""
            MATCH (:Customer {customerCode: $customerCode})
                  -[:PLACED]->
                  (:Order {orderCode: $orderCode})
            RETURN count(*) AS total
            """)
        .bind("CUS-01").to("customerCode")
        .bind("ORD-ROLLBACK-01").to("orderCode")
        .fetchAs(Long.class)
        .mappedBy((typeSystem, record) -> record.get("total").asLong())
        .one()
        .orElseThrow();

    assertThat(relationshipCount).isZero();
}
~~~

This is the test body; inject `orderService`, `orderRepository`, and `neo4jClient` from the Spring test context, and provide the matching constructor on `Order`. Use distinct business keys so the test can run repeatedly.

Use the SDN-configured `Neo4jClient` when joining Spring transactions is required. A manually opened Driver session outside the transaction manager does not automatically participate in the transaction managed by the service.

If the application catches exceptions inside a service and returns normally, the transaction may commit depending on the exception type and rollback configuration. Verify explicitly which exceptions must roll back; for checked exceptions, you may need `rollbackFor` per Spring rules.

## 7. Testing Concurrent Updates and Optimistic Locking

When two requests read the same entity and update it independently, the second request risks overwriting newer changes. SDN supports optimistic locking via `@Version` on a `Long` property. The version increments automatically on update; do not assign version values manually in business code.

Entity example:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Order")
public class Order {

    @Id
    private String orderCode;

    @Version
    private Long version;

    private String status;
}
~~~

When using a business ID, `@Version` is also necessary for SDN to distinguish a new entity from an already-persisted entity.

Stale update test:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Test
@Transactional(propagation = Propagation.NOT_SUPPORTED)
void rejectsUpdateBasedOnOldVersion() {
    Order first = orderRepository.findById("ORD-100").orElseThrow();
    Order stale = orderRepository.findById("ORD-100").orElseThrow();

    first.setStatus("PAID");
    orderRepository.save(first);

    stale.setStatus("CANCELLED");

    assertThatThrownBy(() -> orderRepository.save(stale))
        .isInstanceOf(OptimisticLockingFailureException.class);
}
~~~

The test runs repository calls in separate transactions so the first save commits before the stale save executes. In a real test suite, ensure `ORD-100` data is created prior to the test and cleaned up by fixtures. You can expand this into two threads or two independent requests to simulate production-like contention more closely.

After catching `OptimisticLockingFailureException`, business logic must reload the entity with the new version, inspect its state, and decide whether to retry or return a conflict. Never retry blindly with the stale entity because its version is already outdated.

## 8. Testing Retries, Idempotency, and Cluster Consistency

The Neo4j Java Driver may retry managed transactions when encountering errors classified as transient. Because callbacks can execute more than once, code inside callbacks must be safe under repeated execution.

Points to test:

- A request to create an `Order` does not create two `Order` nodes when a transaction retries.
- A relationship is not duplicated after a retry.
- Business keys and uniqueness constraints prevent duplicate writes.
- External side effects such as sending emails or publishing messages are not repeated when a callback reruns.
- If using an outbox or post-commit events, events are emitted only once the transaction commits successfully.

In a cluster, a transaction may commit on one member and subsequent reads need to observe that change. The Neo4j Driver manages causal consistency within the same session; across multiple sessions or parallel transactions, test bookmarks if business logic requires read-after-write on a different session.

Do not enable bookmarks for every scenario without measuring the impact. Bookmarks can force transactions to wait for data replication to catch up, increasing latency. Test the exact session model used by your application.

## 9. Testing Imperative and Reactive Separately

SDN provides imperative and reactive transaction managers:

- `Neo4jTransactionManager` for imperative flows.
- `ReactiveNeo4jTransactionManager` for reactive flows.

Do not use imperative test results to conclude that reactive pipelines still work properly. In reactive code, operations run only when the publisher is subscribed to. Tests must subscribe and await completion, for example using `StepVerifier`.

Cases to test:

- Reactive transaction commits when the publisher completes successfully.
- Reactive transaction rolls back when the publisher emits an error.
- Queries do not execute prior to subscription.
- The same publisher is not unintentionally subscribed to multiple times.
- No blocking repository/Driver calls are mixed into reactive pipelines.
- The reactive transaction manager and corresponding Driver configuration initialize cleanly in the application context.

If the application does not use reactive access, do not add reactive tests merely because Reactor is on the classpath. Focus on the actual access model.

## 10. Establishing a Comparable Performance Baseline

Post-upgrade performance numbers are meaningful only if test conditions closely match the baseline. Record configuration and data details alongside results; otherwise, a change in page cache, graph size, or hardware can be mistaken for a code regression.

### Fixing Benchmark Conditions

Keep consistent:

- Same data snapshot or identical data generation rules.
- Same node counts, relationship counts, label/type counts, and property distributions.
- Same constraints and indexes; wait until indexes are `ONLINE`.
- Same machine type, CPU, RAM, disk, network, and container limits.
- Same heap, page cache, connection pool, and Neo4j settings.
- Same JDK, workload, and query parameters.
- Same cache state when comparing: warm vs. warm or cold vs. cold.

If environments cannot match completely, document differences and avoid drawing conclusions from a single latency number.

### Selecting Representative Workloads

Choose flows affecting users or operations:

| Workload Group | Example |
|---|---|
| Point lookup | Find `Order` by `orderCode` |
| Filter and range | Find orders by `status`, `createdAt` |
| Traversal | Fetch `Customer` with related `Order` and `Product` nodes |
| Aggregation | Count orders by status or revenue by month |
| Write | Create `Order` and relationships, update status |
| Batch | Load or update many nodes/relationships |
| Concurrency | Multiple requests updating the same entity type |

Use parameters representing both typical cases and high-volume cases. A query running fast for a customer with few relationships does not prove it performs well for a customer with a very high degree.

### Metrics to Record

At the application layer:

- Throughput (requests or transactions per second).
- Latency p50, p95, and p99.
- Error, timeout, and retry rates.
- CPU, heap, garbage collection, and connection pool saturation.

At the Neo4j layer:

- Query execution time.
- Row counts and DB hits.
- Query memory usage and expensive operators.
- Indexes used.
- Page cache hits/misses if supported by edition and tooling; page cache columns in `PROFILE` are available only on Enterprise Edition.
- Transaction timeouts, lock waits, and deadlocks if workloads have concurrent writes.

Measure both end-to-end duration and query-only duration. End-to-end includes network, connection pool, entity mapping, and serialization; query-only isolates time spent inside the DBMS.

Do not apply one fixed percentage threshold to every application. Define budgets from each flow's SLO—for example, p95 below a business limit, throughput meeting peak load, and error rates within acceptable bounds.

Record results in a fixed comparison table to avoid cherry-picking favorable numbers across runs:

| Scenario | Baseline p95 | Candidate p95 | Baseline Throughput | Candidate Throughput | Threshold | Result |
|---|---:|---:|---:|---:|---|---|
| Find `Order` by business key |  |  |  |  | Per SLO |  |
| Fetch `Customer` with related graph |  |  |  |  | Per SLO |  |
| Create `Order` and relationships |  |  |  |  | Per SLO |  |
| Aggregate query |  |  |  |  | Per SLO |  |

Attach run counts, graph size, cache state, hardware configuration, and error rates. Use medians or percentiles across multiple runs rather than a single run.

## 11. Comparing Query Plans with EXPLAIN and PROFILE

`EXPLAIN` generates the expected execution plan without running the query. `PROFILE` executes the query and returns actual statistics such as rows, DB hits, memory, and page cache details where supported.

Example query finding orders by status and timestamp:

~~~cypher
EXPLAIN
MATCH (o:Order)
WHERE o.status = $status
  AND o.createdAt >= $from
RETURN o
ORDER BY o.createdAt
~~~

Then, on a test database with representative data, use `PROFILE`:

~~~cypher
PROFILE
MATCH (o:Order)
WHERE o.status = $status
  AND o.createdAt >= $from
RETURN o
ORDER BY o.createdAt
~~~

`PROFILE` executes the statement. If used on write queries, data will be mutated; run it only on a test copy or on verified-safe queries.

When comparing plans, pay attention to:

- Whether the query uses an appropriate index seek/scan or falls back to a label scan.
- Whether Estimated Rows diverges sharply from actual Rows.
- Whether DB hits increase abnormally.
- Whether expand or sort operators produce huge intermediate row counts.
- Whether memory allocations or page cache misses rise.
- Whether final results have the same cardinality and values as baseline.

Do not lock tests to exact operator names or plan trees. Planners can change across versions, statistics, indexes, and data distributions. Compare cost trends, results, and performance budgets. DB hits are an abstract unit of storage-engine work, not milliseconds of wall-clock time.

Do not compare page cache metrics between a cold-cache run and a warm-cache run. The first run may read heavily from disk; subsequent runs hit cache, producing different latencies and page cache misses.

## 12. Root-Cause Analysis When Regressions Occur

When tests fail, categorize before fixing:

| Symptom | Area to Inspect |
|---|---|
| Node or relationship count changed | Data migration, imports, constraints, and write queries |
| Business keys duplicated or missing | Migration logic, legacy data, and uniqueness constraints |
| Entities read with missing relationships | Mapping metadata, relationship direction, custom queries, and record aggregation |
| Save creates a new node instead of updating | ID mapping, business IDs, and `@Version` |
| Rollback does not undo all changes | Transaction boundaries, client/Driver not participating in Spring transactions |
| Unusual spike in optimistic locks | Concurrent update flows or stale entities |
| Query plan falls back to scan | Missing/non-ONLINE index, changed predicates, or statistics |
| DB hits rose while latency has not yet | Larger graph, different plan, or warm cache |
| Latency rose while DB hits stayed similar | Network, JVM, mapping, pool, disk, or contention |
| Read-after-write fails only in cluster tests | Session boundaries, bookmarks, and causal consistency |

Retain logs, query plans, configurations, and snapshots used for reproduction. A regression is considered resolved only once the original failing test passes again and related invariants remain satisfied.

## 13. End-to-End Upgrade Rehearsal Process

A rehearsal cycle can follow this sequence:

1. **Lock baseline:** record versions, configurations, schemas, data invariants, and performance metrics.
2. **Restore data:** create a copy from a backup/dump and run consistency checks.
3. **Run baseline tests:** confirm the current regression suite is green on the source version.
4. **Upgrade application:** test candidate Boot/SDN/Driver/JDK versions against the source DBMS if the combination is supported.
5. **Upgrade DBMS:** apply the exact upgrade path, LTS checkpoints, and required migrations.
6. **Verify schema:** verify constraints, indexes, plugins, and `ONLINE` status.
7. **Run data regression:** compare counts, business keys, relationships, properties, and graph snapshots.
8. **Run transaction regression:** rollbacks, concurrency, optimistic locking, retries, and read-after-write.
9. **Run performance suite:** warm-up, standard workloads, p50/p95/p99, throughput, errors, and query plans.
10. **Rehearse rollback:** restore the pre-upgrade backup, check consistency, and verify the old application reconnects.

Neo4j recommends rehearsing upgrade procedures and checking compatibility with external systems in a test environment before touching production. For clusters, rehearse according to topology and execute the checklist on every member.

### Deployment Approval Criteria

Approve only when:

- Every upgrade path is supported and rehearsed.
- Backups can be restored and consistency checks pass.
- Data invariants hold or deltas match approved migrations.
- Repositories, custom Cypher, and entity mappings return accurate data.
- Transaction commits/rollbacks and concurrency pass.
- Indexes/constraints match the schema and required indexes are `ONLINE`.
- Critical workloads fit within performance budgets.
- Plugins/extensions are compatible with the target DBMS version.
- Monitoring, rollback plans, and rollout owners are in place.

If performance targets fail, do not waive them merely because all functional tests pass. Analyze plans, metrics, and workloads, then decide whether to optimize or adjust deployment capacity before releasing.

## 14. Common Mistakes

**Testing only that the application starts.** Successful connection does not prove mapping, transactions, or queries are correct. Run regressions against a graph with representative data.

**Comparing only total node counts.** Counts may match while relationships or properties changed. Compare by business keys, relationships, and domain aggregates.

**Using internal IDs as snapshot keys.** Internal IDs are not business identifiers. Compare using stable business keys.

**Upgrading DBMS and SDN simultaneously without an intermediate baseline.** When errors arise, isolating the cause is difficult. Test using a version matrix and supported incremental changes.

**Ignoring plugins and extensions.** APOC or custom procedures may be incompatible with the target DBMS. Check versions and rerun queries depending on extensions.

**Skipping restore rehearsals.** Having a backup file does not guarantee restoring within time targets and on the right version. Perform a restore rehearsal.

**Assuming Neo4j can be downgraded after upgrading.** Neo4j does not support database downgrades. Prepare backups/restores before making changes.

**Testing rollback inside an outer test transaction.** An outer transaction can mask the service's actual transaction boundary. Use an independent transaction to verify whether data committed or rolled back.

**Not testing stale entities.** Two requests can overwrite each other. Test `@Version` and `OptimisticLockingFailureException` handling.

**Retryable callbacks causing repeated side effects.** Transaction functions can rerun on transient errors. Keep callbacks idempotent and emit external side effects only after commit.

**Measuring performance with mismatched cache states.** Comparing cold against warm produces false conclusions. Standardize cache states and record configurations.

**Running `PROFILE` on production data.** `PROFILE` executes the query and can mutate data. Use a test database or verified read-only queries.

**Asserting query plans must be identical.** Planners evolve. Compare actual cost, results, and performance budgets.

## 15. Self-Check

1. Why do you need a version matrix instead of checking only Neo4j DBMS?
2. Which Neo4j server version lines does Driver 6.x support, and why is that insufficient to conclude an SDN release is compatible?
3. Why must representative data be restored into an isolated environment before rehearsal?
4. Which `neo4j-admin` command checks consistency, and why must it run while the database is offline?
5. Why shouldn't you compare internal node IDs before and after migration?
6. Which invariants should be checked beyond node counts?
7. Why do SDN custom queries need attention to the number of records per root node?
8. How do you verify rollback when a service writes via both a repository and `Neo4jClient`?
9. How does `@Version` detect stale updates?
10. Why must transaction callbacks be idempotent when the Driver retries?
11. How does `EXPLAIN` differ from `PROFILE`?
12. Why shouldn't you compare page cache metrics between two runs with different cache states?
13. If a Neo4j upgrade fails, why must the rollback plan rely on restoring a backup?

**Practice Exercise:** Create a database copy containing `Customer`, `Order`, `Product` data and `PLACED`, `CONTAINS` relationships. Record a baseline including node/relationship counts, duplicate business keys, `Order` nodes without a `Customer`, schema metadata, and projection results ordered by business key. Run repository tests to check mapping, custom Cypher, and relationship properties. Write a rollback test for an order-creation service, an optimistic locking test using two entity instances with the same version, and a read-after-write test. Then run the same workloads on both the current DBMS/SDN versions and candidate versions; record p50, p95, throughput, error rate, DB hits, rows, and query plans. Finally, rehearse restoring the pre-upgrade backup and compile a PASS/FAIL report alongside any regressions to resolve.

## References

- [Neo4j Upgrade and Migration Guide — Introduction and preparation](https://neo4j.com/docs/upgrade-migration-guide/current/)
- [Neo4j Operations Manual — Backup and restore](https://neo4j.com/docs/operations-manual/current/backup-restore/)
- [Neo4j Operations Manual — Check database consistency](https://neo4j.com/docs/operations-manual/current/backup-restore/consistency-checker/)
- [Neo4j Java Driver Manual — Installation and server compatibility](https://neo4j.com/docs/java-manual/current/install/)
- [Neo4j Java Driver Manual — Run your own transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver Manual — Coordinate parallel transactions with bookmarks](https://neo4j.com/docs/java-manual/current/bookmarks/)
- [Neo4j Cypher Manual — Understanding query plans](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/)
- [Spring Data Neo4j — Supported versions and release documentation](https://docs.spring.io/spring-data/neo4j/reference/)
- [Spring Data Neo4j — Optimistic locking with @Version](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j — Custom queries and relationship mapping](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j — Neo4jClient and transaction integration](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
