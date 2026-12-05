# Workflow for Reproducing Bugs with Minimal Queries, Parameters, and Integration Tests

When a Spring Data Neo4j (SDN) repository method returns wrong results or throws an exception, an effective diagnostic approach is to reproduce the same operation layer by layer: identify the input data and parameters, reduce Cypher to the smallest form that still reproduces the issue, run that query directly against Neo4j, and then run it again through `Neo4jClient` or the repository in an integration test. This workflow distinguishes Cypher syntax errors, data mismatches, parameter types, entity mapping, transactions, and connection environments.

In the `SPRING_DATA_NEO4J` module, repositories and the mapping context are responsible for converting between Java domain objects and the graph. Therefore, a Cypher query running in Neo4j Browser does not prove the repository will hydrate entities properly; conversely, a query returning empty is not necessarily a bug if test data does not satisfy predicates. Keep the query, parameters, Java types, database, and transaction context identical when reproducing.

## 1. Repeatable Diagnostic Workflow

A useful bug report lets someone else reproduce the exact same result without guessing data or reconstructing requests. Follow this sequence:

```mermaid
flowchart TD
    A[1. Record expected / actual / exception] --> B[2. Lock down versions, database, and transaction context]
    B --> C[3. Capture original query and typed parameters]
    C --> D[4. Build minimal fixture and expected result]
    D --> E[5. Reduce query incrementally]
    E --> F[6. Run Cypher directly with exact parameters]
    F --> G{Does direct Cypher reproduce the issue?}
    G -->|Yes| H[Investigate Cypher, data, privileges, or server]
    G -->|No| I[Run via Neo4jClient and repository]
    I --> J{Which layer alters the outcome?}
    J -->|Neo4jClient| K[Check parameter binding, database, transaction]
    J -->|Repository| L[Check mapping, projection, relationships, and conversions]
    H --> M[Write reproducing integration test]
    K --> M
    L --> M
    M --> N[Keep test as a regression test]
```

Do not change multiple factors in a single attempt. If you edit the query, change parameters, switch databases, and modify the entity at the same time, you will not know which change eliminated the bug.

## 2. Recording Symptoms and Context Before Editing

Before changing code, capture these minimal details:

| Information | What to record | Example |
|---|---|---|
| Expected result | A verifiable outcome | A person with email `an@example.test` belongs to group `engineering` |
| Actual result | Return value, record count, or side effect | `Optional.empty()`, missing relationship, or exception |
| Exception | Class, Neo4j error code, message, and cause chain | `Neo.ClientError.Statement.SyntaxError` |
| Query | Exact Cypher string at failure time | Query after SDN parameter binding, if obtainable |
| Parameters | Names, sanitized sample values, and Java types | `email: String`, `minimumAge: Long` |
| Database | Database name and environment type | `neo4j`, Testcontainers, or cluster |
| Versions | SDN, Spring Boot, Neo4j server, and Java Driver | Actual dependency versions in the application |
| Transaction | Whether `@Transactional` is active, read-only or write, commit/rollback | Two repository calls sharing one transaction |
| Timestamp | Request ID/correlation ID and timestamp | `traceId=...` |

Do not copy only the final message line. Keep the exception class, Neo4j error code, and full cause chain because connection errors, server errors, syntax errors, and conversion errors require different fixes. Messages may vary across versions; error codes offer a much more stable classification.

When sharing logs or fixtures, strip passwords, tokens, real emails, customer data, and sensitive details. Use synthetic data that preserves the exact type, length, nullability, and relationship structure triggering the bug. Never log full sensitive parameters in production logs just to aid debugging.

## 3. Creating a Minimal Graph Fixture and Baseline Result

Suppose a failure occurs when looking up a person belonging to a group. The minimal graph needs only two labels and one relationship:

```cypher
CREATE (p:Person {
    id: 'P-100',
    email: 'an@example.test',
    active: true
})
CREATE (g:Group {code: 'engineering'})
CREATE (p)-[:MEMBER_OF]->(g);
```

Minimal query:

```cypher
MATCH (p:Person {email: $email})-[:MEMBER_OF]->(g:Group)
RETURN p.id AS personId, g.code AS groupCode;
```

With parameter `email = 'an@example.test'`, the baseline result is exactly one record:

| personId | groupCode |
|---|---|
| `P-100` | `engineering` |

When reproducing, always specify the expected record count, expected columns, and expected side effects. A query returning zero records can be valid if no nodes match; it is only an error when the fixture and business rules confirm results must exist.

### Keeping Fixtures Independent

- Use synthetic, unique IDs/emails so tests do not depend on pre-existing data.
- Create required nodes and relationships explicitly.
- Do not rely on record ordering if the query has no `ORDER BY`.
- Include edge cases: nodes with no relationships, null properties, multiple relationships matching predicates, or missing data.
- Run against a dedicated test database; never run `MATCH (n) DETACH DELETE n` on a shared database.

If a fixture runs repeatedly, use a fresh database per test class or clean up only nodes carrying test keys. `MERGE` can make fixtures idempotent, provided it does not reuse a node from another test with conflicting properties.

## 4. Reducing Cypher Step by Step

Start from the real query, keep the same parameters, and gradually strip away unnecessary parts. Using the example above:

**Step 1 — Check whether the root node exists:**

```cypher
MATCH (p:Person {email: $email})
RETURN p.id, p.email, p.active;
```

If this query returns zero records, check labels, property names, exact values, data types, and the connected database.

**Step 2 — Add filter predicates incrementally:**

```cypher
MATCH (p:Person {email: $email})
WHERE p.active = $active
RETURN p.id, p.email, p.active;
```

If Step 1 returns results but Step 2 does not, the issue lies in the predicate or the value/type of `$active`.

**Step 3 — Add relationships:**

```cypher
MATCH (p:Person {email: $email})-[:MEMBER_OF]->(g:Group)
RETURN p.id, g.code;
```

If the root node exists yet this query returns nothing, check relationship type, direction, endpoint labels, and edge data. Flip `->` to `<-` only if the data model allows it and after verifying actual direction.

**Step 4 — Add projections and aggregations:**

```cypher
MATCH (p:Person {email: $email})
OPTIONAL MATCH (p)-[r:MEMBER_OF]->(g:Group)
RETURN p.id AS personId,
       collect(r) AS memberships,
       collect(g.code) AS groupCodes;
```

If the basic query works while the full query fails, reintroduce `OPTIONAL MATCH`, `WITH`, `UNWIND`, `collect`, `ORDER BY`, `SKIP`, or `LIMIT` one by one to find the clause altering row counts or result types.

Do not immediately delete a seemingly redundant condition. A predicate may enforce tenant isolation, access control, or business status. The goal is to pinpoint exactly which condition changes results and cross-check it against domain requirements.

## 5. Using Parameters and Data Types Properly

Cypher parameters separate input values from query structure. Using parameters avoids string concatenation, mitigates injection risks, and allows Neo4j to reuse query plans more effectively.

In Neo4j Browser or Cypher Shell, declare parameters:

```cypher
:param email => 'an@example.test';
:param active => true;

MATCH (p:Person {email: $email})
WHERE p.active = $active
RETURN p;
```

In the Java Driver, pass values separately from the query text:

```java
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.QueryConfig;

void reproduce(Driver driver) {
    var result = driver.executableQuery("""
            MATCH (p:Person {email: $email})
            WHERE p.active = $active
            RETURN p.id AS id
            """)
        .withParameters(Map.of(
            "email", "an@example.test",
            "active", true
        ))
        .withConfig(QueryConfig.builder().withDatabase("neo4j").build())
        .execute();

    System.out.println(result.records());
}
```

With Spring Data Neo4j, bind values using `Neo4jClient`:

```java
var rows = neo4jClient.query("""
        MATCH (p:Person {email: $email})
        WHERE p.active = $active
        RETURN p.id AS id
        """)
    .bind("an@example.test").to("email")
    .bind(true).to("active")
    .fetch()
    .all();
```

When reproducing errors, ensure values and Java types match the real request. For instance, `42L` is `Long` while `42` is `Integer`; both may map to Cypher Integer, yet you should still preserve the exact type sent by the application. For lists, maps, temporals, and points, use proper Driver-supported types instead of converting everything to Strings.

### Common Parameter Pitfalls

| Scenario | Symptom | How to check |
|---|---|---|
| Misspelled parameter name | Query reports missing parameter or unexpected null | Compare `$email` with bound name `email` character by character |
| Parameter omitted | Runtime error about missing parameter | Inspect every placeholder in the query |
| Wrong value type | Comparison mismatch or type conversion error | Log Java type and graph property type |
| Passing string instead of boolean | Predicate fails even though value looks similar | Bind boolean `true`/`false` |
| Passing temporal value as text | Temporal comparison or conversion fails | Use appropriate `LocalDate`, `LocalDateTime`, `ZonedDateTime` |
| Passing `null` via `Map.of` | Java throws `NullPointerException` before query runs | Use a null-tolerant map or represent null cases explicitly |
| Comparing property to null with `=` | Predicate evaluates to `null`, not `true` | Use `IS NULL` or `$value IS NULL` condition |
| Concatenating parameters into query string | Injection risk, constantly changing query text | Use `$parameter` and bind values |

In Cypher, missing properties and null values both behave as `null`. `p.nickname = $nickname` never evaluates to true when either side is null; write `p.nickname IS NULL` or `($nickname IS NULL OR p.nickname = $nickname)` depending on filter semantics. Do not replace null with the string `"null"` because that is a different String value.

Parameters only substitute values in positions supported by Cypher. You cannot use `$label` for a label or `$type` for a relationship type in standard static syntax. If a query needs dynamic identifiers, use dynamic label/type syntax supported by your Neo4j version or map choices via an application allowlist; never concatenate arbitrary user input.

## 6. Running the Same Query Directly on Neo4j

Once you have the exact query and parameters, run them in Neo4j Browser or Cypher Shell against the exact same database. If results differ from SDN, check in order:

1. Is Browser targeting the exact same database?
2. Does the fixture data exist in that database?
3. Do parameters have the same values and types as the Java request?
4. Is the query running in a different transaction or before/after a commit?
5. Is the application connecting to a different cluster member or database?
6. Are tenant/authorization filters added in the service or repository layer?

Do not copy the query and forget the parameters. A query with `WHERE p.email = $email` cannot reproduce the issue if run without declaring `$email`, or with a different email than the original request.

If the query writes data, run it in a dedicated test database or inside a transaction that rolls back. Do not run `PROFILE` on write queries against real data just to inspect a plan; `PROFILE` executes the query. `EXPLAIN` plans without executing the statement or modifying data.

## 7. Separating Cypher Errors, Connection Errors, and Mapping Errors

Results at each layer isolate the culprit:

| Direct Cypher | `Neo4jClient` | Repository | Where to investigate |
|---|---|---|---|
| Errors | No need to proceed yet | No need to proceed yet | Syntax, schema/query semantics, parameters, privileges, or server |
| Succeeds | Errors | Errors | Driver config, database selection, parameter binding, transaction, or authentication |
| Succeeds | Succeeds | Errors | Repository query, projection, entity mapping, relationship hydration, or converters |
| Returns empty | Returns empty | Returns empty | Fixture, predicate, database, or business expectations |
| Succeeds | Succeeds | Missing associations in result | Query does not return full root/relationship/related nodes for mapping |
| Succeeds yet data does not commit | Visible inside transaction, disappears afterward | Likely similar | Rollback, exception caught inside transaction, or transaction boundaries |

### When Neo4jClient Succeeds but Repository Fails

Check:

- Do `RETURN` column names match getters on the interface projection/DTO?
- Does the entity query return the root node with the proper alias plus required relationships/nodes to hydrate?
- Is one root entity split into multiple records due to joining relationship collections?
- Do Java field types match Neo4j property types?
- Are custom converters registered in `Neo4jConversions`?
- Does the repository method use the right `@Param` annotations and placeholder names?
- Does the method run in a different transaction or database selection than the manual query?

A query returning `p.id AS id` is a scalar projection; it is not equivalent to returning `p` for SDN to hydrate a full entity. When testing entity repositories, use the exact result shape the method expects to map.

## 8. Reproducing via @Query and Neo4jClient

Place the minimal query on a repository method with explicit parameters:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {email: $email})
        RETURN p
        """)
    Optional<Person> findPersonByEmail(@Param("email") String email);
}
```

Compare the same operation via `Neo4jClient`:

```java
import org.springframework.data.neo4j.core.Neo4jClient;

var result = neo4jClient.query("""
        MATCH (p:Person {email: $email})
        RETURN p.id AS id, p.email AS email
        """)
    .bind("an@example.test").to("email")
    .fetch()
    .all();
```

If both return results yet the entity is wrong, focus on entity mapping. If `Neo4jClient` returns results while the repository returns empty, compare the exact repository query, parameter annotations, and database context. Do not assume two snippets are equivalent just because they share a method name or business intent.

For projections, declare explicit aliases:

```java
import java.util.List;

public interface PersonMembershipView {
    String getPersonId();
    String getGroupCode();
}
```

```java
@Query("""
    MATCH (p:Person {email: $email})-[:MEMBER_OF]->(g:Group)
    RETURN p.id AS personId, g.code AS groupCode
    """)
List<PersonMembershipView> findMemberships(@Param("email") String email);
```

This projection returns scalar data. It does not hydrate `Person` or its entity relationship collections. If the goal is loading an entity graph, return the exact graph structure required by mapping.

## 9. Checking Transactions and Data State

A query may execute properly yet the application still observes stale data or misses changes due to transaction boundaries. When reproducing, verify:

- Are the write query and read query inside the same `@Transactional` method?
- Was an exception caught and not rethrown, leaving the transaction marked rollback-only?
- Was `save()` called and then read from another transaction before commit?
- Does the test start a default transaction that rolls back after each method?
- Is a reactive transaction mixing imperative APIs or detached subscriptions?
- Are there multiple service instances or a Neo4j cluster with read routing?

Example service keeping related operations in one transaction:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {

    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public Person createAndLoad(String email) {
        Person saved = people.save(new Person(email));
        return people.findById(saved.getId()).orElseThrow();
    }
}
```

When a write commits in transaction A and a subsequent read runs in transaction B, a cluster may require bookmarks to guarantee causal consistency. SDN manages bookmarks by default for transactions within the same managed flow; independent processes/services do not share bookmarks automatically. If an error only appears when requests span multiple instances, check bookmark propagation and read routing before concluding the query is wrong.

Do not use retries to hide rolled-back transactions or uncommitted data. First verify which transaction actually committed and which database is being read.

## 10. Reading Error Codes and Classifying Root Causes

Neo4j groups errors by origin. Inspecting the prefix or GQL classification guides initial triage:

| Group | Characteristics | Example | Handling |
|---|---|---|---|
| `Neo.ClientError` | Request, syntax, parameters, privileges, or data sent by client | `Neo.ClientError.Statement.SyntaxError` | Fix query, parameters, or privileges; retrying the same request rarely helps |
| `Neo.TransientError` | Temporary error that may succeed upon retry | `Neo.TransientError.General.DatabaseUnavailable`, `...DeadlockDetected` | Check temporary condition; bounded retry with backoff if operation is safe |
| `Neo.DatabaseError` | Server-side processing or database state error | Specific database/server error | Gather server logs, error codes, versions, and operational diagnostics |

The Java Driver exposes error codes via `Neo4jException.code()`:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.exceptions.Neo4jException;

void executeAndClassify(Driver driver) {
    try {
        driver.executableQuery("RETURN 1").execute();
    } catch (Neo4jException exception) {
        String code = exception.code();
        String message = exception.getMessage();

        // Log code and correlation ID; log only sanitized message/parameters.
        throw exception;
    }
}
```

Do not branch on message text when error codes are available. Messages can change across versions or locales; codes are a much better identifier for metrics, alerts, and handling logic.

Do not retry every exception. Syntax errors, invalid parameters, authentication failures, and constraint violations typically require fixing the request/data. Some transient errors such as database unavailable, leader switch, deadlock, or execution timeout can be retried after confirming the operation is safe to repeat.

## 11. Analyzing Query Plans for Performance-Related Failures

If the error is a slow query or timeout, inspect the execution plan once you have reproduced the query with representative data and parameters.

`EXPLAIN` produces an estimated execution plan without running the query:

```cypher
EXPLAIN
MATCH (p:Person {email: $email})-[:MEMBER_OF]->(g:Group)
RETURN p, g;
```

`PROFILE` executes the query and reports actual metrics such as rows, DB hits, memory, and operators:

```cypher
PROFILE
MATCH (p:Person {email: $email})-[:MEMBER_OF]->(g:Group)
RETURN p, g;
```

When reading a plan, watch for:

- `AllNodesScan` or `NodeByLabelScan`, which can indicate scanning many nodes.
- `NodeIndexSeek`/`NodeUniqueIndexSeek`, confirming indexes/constraints are used.
- Sharp `Rows` growth after `Expand`, indicating heavy relationship fan-out.
- `DB Hits`, which measures storage access volume rather than final record count.
- Large gaps between `Estimated Rows` and `Rows`, which can cause suboptimal planner choices.
- `PROFILE` incurs execution cost and performs writes; run it on test data or read-only queries as appropriate.

Do not draw performance conclusions solely from a run on an empty database. Use fixtures with cardinality and relationship distributions close to production, and distinguish cold cache from warm cache.

## 12. Inspecting Query Logs and Transactions

When a query works in tests yet fails in a deployed environment, use query logs and transaction metadata to correlate timing, database, query, and transaction.

Neo4j supports query logging via settings like `db.logs.query.enabled` and `db.logs.query.threshold`. In diagnostic environments, you can log queries exceeding a threshold to catch slow queries; logging every query in production can generate heavy log volume. Query logs may contain query text and sensitive details, so enforce access controls, retention, and redaction per operational policy.

With the Java Driver, transaction metadata can attach application or workflow identifiers visible in query logs and `SHOW TRANSACTIONS`. Attach only non-sensitive diagnostic info such as service name, operation, and trace ID; never attach access tokens or personal data.

When investigating a request, correlate:

1. Trace ID in application logs.
2. Timestamp and database in query logs.
3. Query/error code and execution duration.
4. Transaction ID or metadata if configured.
5. Cluster server member handling the request if clustered.

## 13. Writing an Integration Test That Reproduces the Bug

After finding the minimal query, keep it as a regression test so the bug cannot return. Use a real Neo4j server via Testcontainers and `@DataNeo4jTest` to verify both Cypher and Spring mapping.

Example test slice connected to Neo4j:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;

@DataNeo4jTest
@Testcontainers
class PersonQueryIntegrationTest {

    private static final String PASSWORD = "test-password";

    @Container
    static final Neo4jContainer<?> neo4j =
        new Neo4jContainer<>("neo4j:5.26")
            .withAdminPassword(PASSWORD);

    @Autowired
    Neo4jClient neo4jClient;

    @Autowired
    PersonRepository people;

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username", () -> "neo4j");
        registry.add("spring.neo4j.authentication.password", () -> PASSWORD);
    }
}
```

Inside the test method, seed the fixture and run the exact query:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

@Test
void minimalQueryFindsExpectedMembership() {
    neo4jClient.query("""
            CREATE (p:Person {
                id: 'P-100',
                email: 'an@example.test',
                active: true
            })
            CREATE (g:Group {code: 'engineering'})
            CREATE (p)-[:MEMBER_OF]->(g)
            """)
        .run();

    var rows = neo4jClient.query("""
            MATCH (p:Person {email: $email})-[:MEMBER_OF]->(g:Group)
            RETURN p.id AS personId, g.code AS groupCode
            """)
        .bind("an@example.test").to("email")
        .fetch()
        .all();

    assertThat(rows).hasSize(1);
    assertThat(rows.iterator().next())
        .containsEntry("personId", "P-100")
        .containsEntry("groupCode", "engineering");
}
```

After confirming direct Cypher, call the repository method and verify the entity or projection. Keep tests small, deterministic, and limited to required fixtures. `@DataNeo4jTest` runs tests in a transaction that rolls back after each method by default; this keeps test data from leaking across tests. If the bug depends on two separately committed transactions, design explicit transaction boundaries instead of accidentally running the entire test inside one transaction.

### When Reproducing Bugs with Specific Parameter Types

Create dedicated tests for each input type, for example:

```java
@Test
void filtersByLongParameter() {
    neo4jClient.query("CREATE (:Person {id: 'P-200', age: 42})").run();

    var rows = neo4jClient.query("""
            MATCH (p:Person)
            WHERE p.age >= $minimumAge
            RETURN p.id AS id
            """)
        .bind(42L).to("minimumAge")
        .fetch()
        .all();

    assertThat(rows).extracting(row -> row.get("id"))
        .containsExactly("P-200");
}
```

If the original bug involves `null`, temporals, lists, or maps, preserve that exact type in the test. Never replace a null parameter with an empty string just to make the test pass; that alters the input contract.

## 14. Testing Both Expected Results and Edge Cases

A regression test covering only the happy path can miss the true root cause. For the group-membership lookup query, include cases such as:

| Fixture | Expected result |
|---|---|
| Person exists with exactly one group | One membership |
| Person exists with no group | No membership with `MATCH`; person still returned with `OPTIONAL MATCH` |
| Email does not exist | Empty result |
| Duplicate email across multiple nodes | Multiple results or constraint error depending on domain invariants |
| Node has `active = false` | Excluded if query filters active |
| `active` property does not exist | Boolean predicate does not match |
| Relationship points in the opposite direction | Does not match if pattern requires outgoing direction |
| Two matching relationships exist | Two records or a two-element collection depending on query |

Tests must explicitly reflect the contract. For example, a repository returning `Optional<Person>` requires the query to produce at most one result; if duplicates are possible, add a uniqueness constraint or change the return type to a collection. Do not use `.single()` in tests when a query can legitimately return multiple records.

## 15. Retries, Timeouts, and Idempotency

The Neo4j Java Driver can automatically retry managed transactions on errors classified as transient. This does not mean every Spring `@Transactional` query is automatically retried the same way. For Spring-managed transactions, if retries are needed, place the retry policy outside the transaction boundary so each attempt opens a fresh transaction.

Retry only when the operation can safely repeat. A transaction callback may execute multiple times; do not put external side effects like sending emails, charging another system, or publishing non-idempotent events inside a retryable callback without safeguards. Use idempotency keys or an outbox when business logic coordinates with external systems.

For timeouts, distinguish:

- Connection timeout: application cannot establish a connection to the Bolt endpoint.
- Transaction timeout: server terminates a transaction exceeding the configured time limit.
- Lock acquisition timeout/deadlock: transaction cannot acquire a lock or is aborted by the database to break a deadlock.
- Query execution timeout: statement does not complete within the server limit.
- Bookmark timeout: server has not yet reached the state requested by a bookmark.

Increasing timeouts can let valid queries finish, but does not fix poor query plans or excessive graph fan-out. Before raising limits, measure the query plan, row counts, DB hits, and wait times at each layer.

## 16. Shareable Bug Report Template

When asking a colleague to investigate, use a report containing enough facts to rerun:

```text
Title:
  Person lookup returns no membership for an existing user

Environment:
  Spring Boot:
  Spring Data Neo4j:
  Neo4j Server:
  Java Driver:
  Java:
  Database:

Expected:
  One row: personId=P-100, groupCode=engineering

Actual:
  Zero rows

Exception:
  Class:
  Neo4j error code:
  Message/cause:

Cypher:
  MATCH (p:Person {email: $email})-[:MEMBER_OF]->(g:Group)
  RETURN p.id AS personId, g.code AS groupCode

Parameters:
  email: String = an@example.test

Minimal fixture:
  Person P-100, email an@example.test
  Group engineering
  (P-100)-[:MEMBER_OF]->(engineering)

Reproduction:
  1. Create fixture in isolated database.
  2. Run Cypher with parameter above.
  3. Run same query through Neo4jClient.
  4. Run repository method.

Observed at each layer:
  Neo4j Browser:
  Neo4jClient:
  Repository:

Transaction/routing:
  @Transactional:
  Read-only:
  Cluster/instance:

Regression test:
  Class/method:
```

Attach the query plan or sanitized logs when the bug relates to performance/server behavior. Do not send only a screenshot of an exception if the recipient needs to rerun the query.

## 17. Common Pitfalls When Reproducing Issues

| Symptom | Cause | Fix |
|---|---|---|
| Query works in Browser yet fails in app | Different database, parameters, user, or transaction | Compare URI/database/user and typed values |
| Query returns empty without throwing | No nodes/relationships satisfy predicates | Check fixture step by step, labels, properties, and relationship direction |
| Manual query works yet `Neo4jClient` fails | Wrong bound name/type, connection, or privileges | Reproduce exact query and bindings in an integration test |
| `Neo4jClient` works yet repository fails | Mapping/projection or repository query differs | Compare result columns, root entity, and `@Param` annotations |
| Repository returns missing relationships | Query omits required graph structure or splits associations across records | Return root with relationships/nodes, using `collect()` as needed |
| Test passes yet production fails | Different versions, database, data shape, or routing | Pin versions, build production-like fixtures, and check query logs |
| Bug appears only with null values | Predicate uses `= null` or test fails to pass actual null | Use `IS NULL` and explicitly test null cases |
| Bug appears only with a specific numeric type | Java `Integer`/`Long` or property type mismatch | Record input type, property type, and bind exact parameter type |
| Query is slow despite returning right data | Full scan, fan-out, sort/aggregation, or missing index | Use `EXPLAIN`/`PROFILE` and realistic cardinality fixtures |
| Retries generate duplicate data | Transaction is not idempotent | Use business key/`MERGE`, idempotency keys, and bounded retries |
| Read fails to see freshly committed write | Read on different transaction/instance or missing causal bookmark | Check commits, bookmarks, and cluster routing |
| Tests lack data isolation | Fixtures share keys or cleanup is overly broad | Use isolated database/container and unique test keys |

## 18. Checklist Before Concluding You Found the Root Cause

- [ ] Concrete expected and actual outcomes are documented.
- [ ] Exception class, error code, and cause chain are recorded if an error occurred.
- [ ] Versions of SDN, Neo4j, Driver, and Java are recorded.
- [ ] Correct database and database user are confirmed.
- [ ] Original query and parameters with Java types are captured.
- [ ] Small, independent, reproducible fixture exists.
- [ ] Query was executed incrementally to pinpoint the clause altering results.
- [ ] Exact same query was run directly on Neo4j with the exact same parameters.
- [ ] Results were compared across `Neo4jClient` and repository.
- [ ] Transactions, rollbacks, bookmarks, and routing were checked as relevant.
- [ ] `EXPLAIN`/`PROFILE` was used if performance is involved.
- [ ] Regression integration test was written for the confirmed root cause.
- [ ] Sensitive data was stripped from fixtures, logs, and reports.

## 19. Self-Check

1. Why is a query returning empty insufficient to conclude Neo4j or SDN has a bug?
2. What details must be recorded before modifying a query?
3. Why must parameter values and types be preserved when reproducing a bug?
4. How do you simplify a query while keeping the bug-triggering conditions intact?
5. If the root node exists yet a relationship query returns nothing, what should you check?
6. Why does a query working in Neo4j Browser not prove a repository hydrates entities properly?
7. When do you use `Neo4jClient` to separate query bugs from entity mapping bugs?
8. How do `Neo.ClientError` and `Neo.TransientError` differ in remediation approach?
9. Why should non-idempotent write operations not be retried?
10. When should you use `EXPLAIN` vs. `PROFILE`?
11. Which transaction/routing differences can make reads inconsistent across instances?
12. Which factors must a good regression integration test pin down?

An SDN bug is truly isolated only when someone else can rerun the exact same fixture, query, and parameters and observe the same result. Work from minimal data to minimal Cypher, run directly on Neo4j, compare via `Neo4jClient` and the repository, inspect transactions/mapping layer by layer, and preserve the scenario as an integration test. This workflow yields clear evidence to fix the real cause and prevent regressions.

## References

- [Spring Data Neo4j — Custom queries](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j — Testing with Spring Boot](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Neo4j Cypher Manual — Parameters](https://neo4j.com/docs/cypher-manual/current/syntax/parameters/)
- [Neo4j Cypher Manual — Execution plans](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/)
- [Neo4j Java Driver Manual — Query execution summary](https://neo4j.com/docs/java-manual/current/result-summary/)
- [Neo4j Java Driver Manual — Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Status Codes — Errors](https://neo4j.com/docs/status-codes/current/errors/)
- [Neo4j Operations Manual — Logging](https://neo4j.com/docs/operations-manual/current/monitoring/logging/)
