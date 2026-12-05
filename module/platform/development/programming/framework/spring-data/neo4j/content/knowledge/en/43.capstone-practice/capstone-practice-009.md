# Testing with Testcontainers and Profiling Queries with PROFILE

A Spring Data Neo4j (SDN) application can pass on a developer's machine and fail in deployment because Cypher queries, schema, Neo4j version, transactions, or graph mapping differ from a real environment. Testing against mocked databases misses many of these issues. A complete capstone must spin up a real Neo4j instance in Testcontainers, exercise repositories and mapping through SDN, and then measure execution plans with `PROFILE` on a sufficiently large dataset.

In this lab, you build an employee-and-department management slice. Each `Person` works in a `Department` via a `WORKS_IN` relationship. You will test custom repository queries, verify relationship mapping, generate controlled test data, compare plans before and after index creation, and document performance evidence.

The expected deliverables are an integration test suite running against a Neo4j container, a profiled query with measured metrics, and a short report explaining why the plan changed.

## Capstone Architecture

The business slice consists of three main components:

- `Person`: employee, with an employee code and email.
- `Department`: department, with a code and name.
- `WORKS_IN`: relationship from employee to department.

~~~mermaid
flowchart LR
    T["JUnit 5 test"] --> S["Spring Boot test slice"]
    S --> R["PersonRepository"]
    S --> C["Neo4jClient"]
    R --> N["Neo4j Driver"]
    C --> N
    N --> TC["Neo4j in Testcontainers"]
    TC --> G["Person - WORKS_IN - Department"]
    G --> P["Cypher PROFILE"]
~~~

The lab uses two distinct verification approaches:

| Check type | Tool | Purpose |
|---|---|---|
| Integration test | `@DataNeo4jTest` + Testcontainers | Verify queries, transactions, entities, and relationship mapping against real Neo4j |
| Query profiling | Cypher `PROFILE` via Neo4j Browser or Java Driver | Inspect operators, actual row counts, DB Hits, and query cost |

Testcontainers provisions a dedicated Neo4j DBMS for tests. Spring Boot connects to the dynamic Bolt endpoint exposed by the container. When tests finish, the container is stopped and removed according to the JUnit lifecycle.

## Preparing Dependencies

The application needs SDN dependencies in main scope, typically managed by Spring Boot:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-bom</artifactId>
            <version>2.0.5</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-neo4j</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-neo4j</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The example uses Testcontainers 2.x and its BOM to align versions across core, the Neo4j module, and JUnit Jupiter integration. If your project uses Testcontainers 1.x, follow the artifacts and packages for that major version; do not mix 1.x APIs with 2.x dependencies.

Containers require a Docker API-compatible runtime such as Docker Desktop, Docker Engine, or Testcontainers Cloud. CI must also provide a working container runtime. Never configure tests to connect to a Neo4j instance pre-installed on a developer's machine.

Pin the Neo4j image to a version compatible with your deployment environment. The example below uses `neo4j:5.26-community`; replace it with the exact server version your application supports. Avoid the `latest` tag because a fresh image pull can silently alter test behavior.

## Declaring the Domain Model

`Department` entity:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.annotation.Version;

@Node("Department")
public class Department {

    @Id
    private String departmentCode;

    private String name;

    @Version
    private Long version;

    protected Department() {
    }

    public Department(String departmentCode, String name) {
        this.departmentCode = departmentCode;
        this.name = name;
    }

    public String getDepartmentCode() {
        return departmentCode;
    }

    public String getName() {
        return name;
    }
}
~~~

`Person` entity with an outgoing relationship to department:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.annotation.Version;

@Node("Person")
public class Person {

    @Id
    private String employeeCode;

    private String email;

    private String fullName;

    private boolean active;

    @Version
    private Long version;

    @Relationship(type = "WORKS_IN")
    private Department department;

    protected Person() {
    }

    public String getEmployeeCode() {
        return employeeCode;
    }

    public String getEmail() {
        return email;
    }

    public String getFullName() {
        return fullName;
    }

    public boolean isActive() {
        return active;
    }

    public Department getDepartment() {
        return department;
    }
}
~~~

In this example, `employeeCode` and `departmentCode` are business IDs stored on nodes. Because these IDs are pre-assigned, both entities declare `@Version Long` so SDN distinguishes new entities from persisted ones and enforces optimistic locking on updates. The fixture sets `version: 0` for existing nodes. When using business IDs as `@Id`, the database needs corresponding uniqueness constraints. In the capstone, schemas can be pre-created via migrations:

~~~cypher
CREATE CONSTRAINT person_employee_code_unique
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.employeeCode IS UNIQUE;
~~~

~~~cypher
CREATE CONSTRAINT department_code_unique
IF NOT EXISTS
FOR (d:Department)
REQUIRE d.departmentCode IS UNIQUE;
~~~

Place each schema statement in its corresponding migration. Do not put multiple standalone statements in a single `Neo4jClient.query()` call if the client/server accepts only one statement per call.

In a real application, run the same migration suite on Testcontainers before testing so the test schema matches deployment. Note that the index measurement exercise below intentionally starts with a database lacking an index on `Person.email`; if migrations already create that index, the baseline must use a separate database/schema or skip the initial scan comparison.

## Writing a Repository Query That Returns the Full Graph

Repository finding employees belonging to a department:

~~~java
import java.util.List;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person)-[r:WORKS_IN]->(d:Department)
        WHERE d.departmentCode = $departmentCode
        RETURN p, r, d
        ORDER BY p.employeeCode
        """)
    List<Person> findPeopleInDepartment(
        @Param("departmentCode") String departmentCode
    );
}
~~~

The custom query returns `p`, `r`, and `d` so SDN has all nodes and relationships required to assemble the `Person` aggregate. Returning only `p` can leave `department` unhydrated in the resulting entity. An entity read with an incomplete graph may be unsuitable for saving back as an aggregate.

`ORDER BY p.employeeCode` guarantees deterministic result ordering and prevents tests from relying on default database order. Cypher makes no row-order guarantees without `ORDER BY`.

## Configuring the Neo4j Testcontainer

Create the integration test slice and connect Spring Boot to the container:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@DataNeo4jTest
class PersonRepositoryIntegrationTest {

    @Container
    static final Neo4jContainer neo4j =
        new Neo4jContainer(
            DockerImageName.parse("neo4j:5.26-community")
        ).withAdminPassword("test-password");

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add(
            "spring.neo4j.authentication.username",
            () -> "neo4j"
        );
        registry.add(
            "spring.neo4j.authentication.password",
            neo4j::getAdminPassword
        );
    }

    @Autowired
    PersonRepository people;

    @Autowired
    Neo4jClient client;
}
~~~

`@DynamicPropertySource` registers the URI and credentials after the container starts. Never hard-code the Bolt port because Testcontainers maps ports dynamically. `@DataNeo4jTest` supplies SDN repositories, transaction manager, client, and template; it does not start a database by itself, so the container must be configured explicitly.

`@DataNeo4jTest` also applies an implicit imperative `@Transactional` to each test. Data modifications in a test normally roll back on completion. For reactive tests, Spring test's implicit transaction does not automatically translate into a reactive transaction; use `TransactionalOperator` or a service with reactive transactions.

A container declared on a `static` field with `@Container` is shared across methods in the same test class. Testcontainers' JUnit Jupiter extension is tested for sequential execution; do not enable parallel execution for tests sharing this container and database without designing data isolation. When Spring contexts are cached across multiple test classes, manage container lifecycles properly so a cached context never points to a stopped container.

## Creating a Repeatable Fixture

Inside the same test class, add a fixture seeding helper:

~~~java
import java.util.List;
import java.util.Map;

private void createFixture() {
    client.query("""
        CREATE
            (:Department {
                departmentCode: "D-PLATFORM",
                name: "Platform",
                version: 0
            }),
            (:Department {
                departmentCode: "D-OPS",
                name: "Operations",
                version: 0
            })
        """)
        .run();

    client.query("""
        UNWIND $people AS row
        MATCH (d:Department {departmentCode: row.departmentCode})
        CREATE (p:Person {
            employeeCode: row.employeeCode,
            email: row.email,
            fullName: row.fullName,
            active: row.active,
            version: 0
        })-[:WORKS_IN]->(d)
        """)
        .bind(List.of(
            Map.of(
                "employeeCode", "E-001",
                "email", "lan@example.test",
                "fullName", "Lan Nguyen",
                "active", true,
                "departmentCode", "D-PLATFORM"
            ),
            Map.of(
                "employeeCode", "E-002",
                "email", "minh@example.test",
                "fullName", "Minh Tran",
                "active", true,
                "departmentCode", "D-PLATFORM"
            ),
            Map.of(
                "employeeCode", "E-003",
                "email", "an@example.test",
                "fullName", "An Pham",
                "active", false,
                "departmentCode", "D-PLATFORM"
            ),
            Map.of(
                "employeeCode", "E-004",
                "email", "binh@example.test",
                "fullName", "Binh Le",
                "active", true,
                "departmentCode", "D-OPS"
            )
        ))
        .to("people")
        .run();
}
~~~

The fixture has two departments, three employees in Platform, and one employee in Operations. It includes an inactive employee to test status predicates in later extensions.

Call `createFixture()` directly in each functional test. Because `@DataNeo4jTest` executes tests inside an imperative transaction, both the fixture and repository operations roll back after each test. There is no need to wipe the whole graph with `MATCH (n) DETACH DELETE n` at the start of each test when relying on rollback. Profiling tests marked `NOT_SUPPORTED` should seed and clean up their own data explicitly.

## Testing Repositories and Relationship Mapping

Test querying by department:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

@Test
void queryReturnsPeopleAndHydratesDepartment() {
    createFixture();

    List<Person> result =
        people.findPeopleInDepartment("D-PLATFORM");

    assertThat(result)
        .extracting(Person::getEmployeeCode)
        .containsExactly("E-001", "E-002", "E-003");

    assertThat(result)
        .allSatisfy(person -> {
            assertThat(person.getDepartment()).isNotNull();
            assertThat(person.getDepartment().getDepartmentCode())
                .isEqualTo("D-PLATFORM");
            assertThat(person.getDepartment().getName())
                .isEqualTo("Platform");
        });
}
~~~

Test non-matching parameter:

~~~java
@Test
void queryReturnsEmptyListForUnknownDepartment() {
    createFixture();

    assertThat(people.findPeopleInDepartment("D-MISSING"))
        .isEmpty();
}
~~~

Test result ordering since the query promises `ORDER BY p.employeeCode`:

~~~java
@Test
void queryUsesStableEmployeeCodeOrdering() {
    createFixture();

    List<Person> result =
        people.findPeopleInDepartment("D-PLATFORM");

    assertThat(result)
        .extracting(Person::getEmployeeCode)
        .containsExactly("E-001", "E-002", "E-003");
}
~~~

These assertions simultaneously verify Cypher, parameter binding, returned values, and relationship mapping. If the query returned only Person without the relationship, the first test would fail with a null or mismatched `department`.

Do not assert only result counts. Two queries can both return three Persons while one returns the wrong department or omits the relationship. Integration tests must verify both properties and the graph structure required by the use case.

## Separating Functional Tests from Profiling Tests

An integration test suite should contain two groups:

1. **Functional tests:** small fixtures, fast execution, verifying queries and mapping. These fit `@DataNeo4jTest` transaction rollback well.
2. **Profiling tests:** create a sufficiently large graph, create indexes, run `PROFILE`, and collect execution plans. These must manage transactions and data explicitly because `PROFILE` executes real queries.

Do not use results from a four-employee fixture to conclude whether an index improves performance on a large graph. Query plans are chosen based on schema, statistics, cardinality, and data distribution; tiny datasets can cause the planner to pick a scan even when an index exists.

## Generating a Large Dataset for Profiling

In the profiling test, use `Driver` to seed data via a dedicated session. For example, creating 100 departments and 10,000 employees:

~~~java
private void seedPerformanceDataset(Session session) {
    int departmentCount = 100;
    int personCount = 10_000;

    session.run("""
        UNWIND range(1, $departmentCount) AS i
        CREATE (:Department {
            departmentCode: "D-" + toString(i),
            name: "Department " + toString(i),
            version: 0
        })
        """, Map.of("departmentCount", departmentCount))
        .consume();

    session.run("""
        UNWIND range(1, $personCount) AS i
        MATCH (d:Department {
            departmentCode:
                "D-" + toString(((i - 1) % $departmentCount) + 1)
        })
        CREATE (p:Person {
            employeeCode: "E-" + toString(i),
            email: "person" + toString(i) + "@example.test",
            fullName: "Person " + toString(i),
            active: i % 5 <> 0,
            version: 0
        })-[:WORKS_IN]->(d)
        """, Map.of(
            "personCount", personCount,
            "departmentCount", departmentCount
        ))
        .consume();
}
~~~

`UNWIND` generates sequential records, and modulo distributes employees evenly across departments. Emails are unique, making it straightforward to measure looking up one employee by email.

For larger datasets, split seeding into smaller batches and commit per batch instead of opening one huge transaction. Use synthetic data whose distribution approximates production workloads: department size skew, active ratios, email/business-key uniqueness, and relationships per node all influence execution plans.

## Inspecting Query Plans with EXPLAIN and PROFILE

`EXPLAIN` builds an execution plan without executing the query. Its output shows operators and estimated row counts.

`PROFILE` executes the query and returns the execution plan alongside actual metrics such as Rows, DB Hits, and memory. `PROFILE` executes write operations if the Cypher query is a write query; run it only on test databases or queries verified to be safe.

Query to profile:

~~~cypher
MATCH (p:Person {email: $email})-[:WORKS_IN]->(d:Department)
RETURN p.employeeCode AS employeeCode,
       d.departmentCode AS departmentCode;
~~~

Before creating the index, run in Neo4j Browser or Cypher Shell:

~~~cypher
EXPLAIN
MATCH (p:Person {email: $email})-[:WORKS_IN]->(d:Department)
RETURN p.employeeCode AS employeeCode,
       d.departmentCode AS departmentCode;
~~~

Then measure actual execution:

~~~cypher
PROFILE
MATCH (p:Person {email: $email})-[:WORKS_IN]->(d:Department)
RETURN p.employeeCode AS employeeCode,
       d.departmentCode AS departmentCode;
~~~

In Neo4j Browser, bind the parameter before running:

~~~cypher
:param email => "person9000@example.test";
~~~

Never compare the timing of a cold run against a warm run. The first run may populate the page cache, whereas subsequent runs read heavily from cache. Run multiple times, document cache state, and compare DB Hits, Rows, and execution plan structure.

## Comparing Scan vs. Index Seek

On the capstone dataset, create a range index on email:

~~~cypher
CREATE RANGE INDEX person_email_range
IF NOT EXISTS
FOR (p:Person)
ON (p.email);
~~~

Wait for index population to finish before measuring:

~~~cypher
CALL db.awaitIndexes(60);
~~~

Re-run `EXPLAIN` and `PROFILE` with the exact same query and parameter.

The plan before indexing typically looks like:

~~~text
NodeByLabelScan
  -> Filter
  -> Expand
  -> ProduceResults
~~~

The plan after indexing may look like:

~~~text
NodeIndexSeek
  -> Expand
  -> ProduceResults
~~~

Operator names and plan layout can vary across Neo4j versions, runtimes, and statistics. What matters is observing whether the anchor uses an index seek, whether intermediate rows shrink, and whether DB Hits decrease.

| Metric | Before index | After index |
|---|---|---|
| Starting point | May scan the entire Person label | Looks up Person via email index |
| Rows at anchor | May inspect many nodes | Typically only matching nodes |
| DB Hits | Usually higher on large labels | Usually drops for selective predicates |
| Relationship expansion | Starts after filtering the scan | Starts from the sought node |
| Write overhead | No email index to maintain | Person writes must update the index |

Indexes do not speed up every query. When a predicate matches most nodes, a label scan can be cheaper than an index seek followed by record lookups. Always compare plans using representative data and parameters.

## Collecting PROFILE via the Neo4j Java Driver

You can automate plan capture in integration tests using the Driver. `ResultSummary.queryProfile()` returns profiling information once results are consumed.

Example helper running a query and extracting the plan representation:

~~~java
import java.util.Map;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.summary.QueryProfile;
import org.neo4j.driver.summary.ResultSummary;

private record ProfileSnapshot(
    String plan,
    long rows,
    long dbHits
) {
}

private ProfileSnapshot profileQuery(Session session, String email) {
    Result result = session.run("""
        PROFILE
        MATCH (p:Person {email: $email})-[:WORKS_IN]->(d:Department)
        RETURN p.employeeCode AS employeeCode,
               d.departmentCode AS departmentCode
        """, Map.of("email", email));

    var rows = result.list();
    ResultSummary summary = result.consume();
    QueryProfile profile = summary.queryProfile().orElseThrow();

    assertThat(rows).hasSize(1);

    return new ProfileSnapshot(
        profile.arguments().get("string-representation").asString(),
        rows.size(),
        totalDbHits(profile)
    );
}

private long totalDbHits(QueryProfile profile) {
    long ownHits = profile.dbHits().orElse(0L);
    long childHits = profile.children().stream()
        .mapToLong(this::totalDbHits)
        .sum();
    return ownHits + childHits;
}
~~~

`ResultSummary` becomes available only after the record stream is consumed. `list()` buffers records in memory; for queries returning many rows, consume without buffering if full rows are unneeded. Here, the unique email limits the query to one row.

The `totalDbHits` helper sums DB Hits across every operator in the plan tree. Neo4j prints the total DB Hits in the footer; summing recursively records that same total in automated reports:

~~~java
ProfileSnapshot snapshot = profileQuery(session, "person9000@example.test");
System.out.println(snapshot.plan());
System.out.println("Rows=" + snapshot.rows());
System.out.println("DB Hits=" + snapshot.dbHits());
~~~

With Java Driver 6.2 and later, use `queryProfile()` and `QueryProfile`. Legacy `profile()` and `ProfiledPlan` APIs have been superseded in the current Driver.

## Integrating Profiling Tests with Testcontainers

Inject `Driver` into the test class:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Result;
import org.neo4j.driver.summary.ResultSummary;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Autowired
Driver driver;
~~~

The profiling test needs independent transactions because it seeds data, creates an index, and executes multiple auto-commit statements via the Driver. Disable the imperative test transaction for this method:

~~~java
@Test
@Transactional(propagation = Propagation.NOT_SUPPORTED)
void profileLookupBeforeAndAfterIndex() {
    try (Session session = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .build())) {

        String email = "person9000@example.test";

        try {
            seedPerformanceDataset(session);

            ProfileSnapshot before = profileQuery(session, email);

            session.run("""
                CREATE RANGE INDEX person_email_range
                IF NOT EXISTS
                FOR (p:Person)
                ON (p.email)
                """)
                .consume();

            session.run("CALL db.awaitIndexes(60)").consume();

            ProfileSnapshot after = profileQuery(session, email);

            assertThat(before.plan()).contains("NodeByLabelScan");
            assertThat(after.plan()).contains("NodeIndexSeek");
            assertThat(before.rows()).isEqualTo(after.rows());
            assertThat(before.dbHits()).isGreaterThan(after.dbHits());
        } finally {
            session.run("MATCH (n) DETACH DELETE n").consume();
        }
    }
}
~~~

The test above assumes a fresh Neo4j container without an email index and a pinned server version emitting the corresponding operators. If the database was initialized by migrations that already created the index, baseline results will differ. Run the baseline before creating the index and ensure tests do not share a database carrying schema leftover from other tests.

In complete test code, putting cleanup in a `finally` block ensures the graph is wiped even if an assertion fails. The container is destroyed when the test class completes, yet cleanup keeps tests re-runnable if the container lifecycle is shared.

Do not let a profiling test depend on a `@BeforeEach` fixture running inside a rolled-back transaction while using an independent Driver session; two sessions do not automatically share a transaction. Seed the dataset directly through the session as shown, or keep all fixture operations in the same transaction mechanism used by the test.

## Reading PROFILE Metrics

A query plan consists of multiple operators. Read the plan from leaf/input operators to the result-producing operator and pinpoint which stage does the most work.

| Column/metric | Meaning | How to use |
|---|---|---|
| Estimated Rows | Planner's row estimate | Compare against Rows to spot estimation errors |
| Rows | Actual rows produced by the operator | Spot where row counts spike |
| DB Hits | Storage/index access work units reported by Neo4j | Evaluate database workload |
| Memory (Bytes) | Peak operator memory | Spot memory-heavy sorts/aggregations |
| Page Cache Hits/Misses | Page cache accesses | Assess warm vs. cold cache; may depend on edition |
| Time (ms) | Pipeline/operator runtime | Secondary signal, not the sole benchmark |

Common operators:

| Operator | Indication |
|---|---|
| `NodeByLabelScan` | Scans all nodes of a label |
| `AllNodesScan` | Scans every node in the database |
| `NodeIndexSeek` | Looks up nodes using an index |
| `NodeUniqueIndexSeek` | Looks up nodes via a unique index/constraint |
| `Filter` | Filters rows produced by the prior operator |
| `Expand(All)` | Expands relationships from input nodes |
| `Sort` | Sorts results |
| `EagerAggregation` | Materializes rows before aggregating |

DB Hits is neither the number of returned rows nor the count of SQL statements. It is Neo4j's unit of storage/index work. A query returning a single row can still incur high DB Hits if it scans many nodes or traverses many relationships.

Page cache statistics may not be reported in certain editions or configurations. Do not treat missing page cache metrics as a query error. Never compare page cache metrics between a cold run and a warm run.

## Improving Queries After Reading PROFILE

If the plan starts with `NodeByLabelScan` on a large label followed by `Filter` keeping one row, check whether the predicate can be indexed. For example, email is an exact-match lookup property with high selectivity, making a range index appropriate.

If the plan already uses `NodeIndexSeek` yet DB Hits remains high, inspect relationship traversal. One node can have a very high relationship degree; an index only accelerates finding the anchor, it does not make graph expansion free.

Common tuning steps:

1. Pick an anchor node with a selective predicate.
2. Create indexes for frequently filtered predicates.
3. Specify concrete relationship types and directions.
4. Bound traversal depth when business logic does not need unbounded paths.
5. Return only required properties instead of entire subgraphs.
6. Avoid unnecessary `DISTINCT`, `ORDER BY`, or aggregation over large row sets.
7. Re-compare the same query and parameters after each change.

Example selective query:

~~~cypher
MATCH (p:Person {email: $email})-[:WORKS_IN]->(d:Department)
RETURN p.employeeCode, d.departmentCode;
~~~

Example overly broad expansion query:

~~~cypher
MATCH (p:Person)-[*1..5]-(connected)
WHERE p.email = $email
RETURN DISTINCT connected;
~~~

If the use case only needs an employee's department, multi-hop traversal with untyped relationships is wasteful. Express the exact business graph path required.

## Conducting Fair Before-and-After Measurements

Performance reports must hold comparison conditions constant:

- Same Neo4j version, Java Driver version, and schema.
- Same node counts, relationship counts, and property distributions.
- Same query text and parameters.
- Same index population state.
- Same page cache state, or explicitly record warm vs. cold.
- Same concurrency level.
- Multiple runs with p50/p95 recorded when measuring application-level latency.

Never treat a single `PROFILE` run as a production benchmark. `PROFILE` adds instrumentation overhead; operator timings also vary by runtime and pipeline fusion. Use DB Hits, Rows, and plan structure to diagnose bottlenecks; use load tests or application metrics to measure real-world latency.

When a query runs frequently in production, also record end-to-end service latency, repository call counts, connection pool wait times, and graph mapping overhead. A query plan describes only the database execution portion.

## Capstone Completion Workflow

~~~mermaid
flowchart TD
    A["Declare entities and relationships"] --> B["Create PersonRepository @Query"]
    B --> C["Start Neo4j Testcontainer"]
    C --> D["Connect Spring via DynamicPropertySource"]
    D --> E["Seed small fixture and test mapping"]
    E --> F["Seed large graph for profiling"]
    F --> G["PROFILE before index"]
    G --> H["Create range index and awaitIndexes"]
    H --> I["PROFILE after index"]
    I --> J["Inspect Rows, DB Hits, and operators"]
    J --> K["Write report and conclusions"]
~~~

Required deliverables:

1. `Person` and `Department` entities with the `WORKS_IN` relationship.
2. Repository with a custom `@Query` returning the full graph.
3. Testcontainers configuration with a version-pinned Neo4j image.
4. Integration tests verifying parameters, results, ordering, and relationship mapping.
5. Profiling test seeding a sizable graph and running `PROFILE` before and after indexing.
6. Report documenting operators, Rows, DB Hits, and index usage.
7. Explanation of metric limitations and proposed next optimizations.

## Evaluation Checklist

| Criterion | Passing condition |
|---|---|
| Container lifecycle | Tests start and tear down the Neo4j container automatically |
| Version alignment | Neo4j image matches the deployment-supported server version |
| Dynamic connection | URI/credentials come from the container, no hard-coded ports |
| Test isolation | Fixtures are independent and order-agnostic |
| Query correctness | Results and relationships match the fixture |
| Mapping | SDN hydrates `Department` from the returned graph |
| Dataset | Large enough for the planner to choose index seek |
| Baseline | Plan captured before creating the index |
| Indexed plan | Verified index online and captured post-change plan |
| Metrics | Recorded Rows, DB Hits, memory, and page cache if available |
| Interpretation | Explained operators and expensive stages |
| Repeatability | Tests re-run cleanly in CI with a container runtime |

## Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Connecting tests to locally installed Neo4j | Results depend on local state and stale data | Use Testcontainers |
| Using the `latest` tag | Tests break silently when the image updates | Pin the Neo4j version |
| Hard-coding the Bolt port | Tests fail in CI or parallel runs | Use `getBoltUrl()` |
| Forgetting JUnit Jupiter integration | Container annotations are ignored | Add `testcontainers-junit-jupiter` |
| Sharing a container in parallel runs | Tests read or delete each other's data | Disable parallelism or isolate databases/fixtures |
| Asserting only result counts | Misses broken relationship mapping | Assert properties and endpoints |
| Query omits needed relationships/nodes | Aggregate is partially hydrated | Return the full subgraph in custom queries |
| Fixture too small | Planner chooses scan even with an index | Use a dedicated profiling dataset |
| Not waiting for index online | Query profiles before index is ready | Call `CALL db.awaitIndexes(...)` |
| Looking at a single run's timing | Conclusions skewed by cache and noise | Repeat runs and record measurement conditions |
| Assuming PROFILE is read-only | Write queries still mutate the graph | Profile only verified safe queries on test DBs |
| Treating DB Hits as record count | Misjudges actual database work | Read Rows and DB Hits separately |
| Mixing `@DataNeo4jTest` transaction with standalone Driver session | Fixture and profiled query do not see the same data | Share one transaction or use `Propagation.NOT_SUPPORTED` and manage the session explicitly |
| Wiping a shared graph during cleanup | Corrupts other tests' data | Clean up by scope or use dedicated containers/databases |
| Profiling only queries without app-layer metrics | Misses connection, mapping, and service overhead | Combine profiling with app metrics/load tests |

## Extension Exercises

After completing the core slice, continue with:

1. Create a composite index for queries filtering employees by `active` and `departmentCode`; compare against the email range index.
2. Add a `since` property to the `WORKS_IN` relationship and profile a query filtering by start date.
3. Add a paginated employee listing query and measure the impact of `ORDER BY` and large `SKIP` values.
4. Give one Department a much higher degree than others to observe `Expand(All)` cost.
5. Compare returning full entity graphs against a DTO containing only `employeeCode` and `departmentCode`.
6. Run profiling across parameters with varying selectivity/cardinality and explain why plans and Rows change.
7. Write a short proposal recommending indexes and query shapes tailored to your application's read/write workload.

Upon completing this capstone, you have verified both sides of the SDN data layer: repositories and mapping work accurately against real Neo4j, and query plans are measured on scaled data rather than guessed from single-run timings. Testcontainers enables repeatable testing on the exact database version; `PROFILE` supplies concrete evidence of operators and database work; together they guide choosing the right indexes, anchors, and graph traversals.

Official references:

- [Spring Data Neo4j - Testing with Spring Boot and @DataNeo4jTest](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Testcontainers for Java - Neo4j module](https://java.testcontainers.org/modules/databases/neo4j/)
- [Testcontainers for Java - JUnit Jupiter integration](https://java.testcontainers.org/test_framework_integration/junit_5/)
- [Testcontainers for Java - Docker runtime requirements](https://java.testcontainers.org/supported_docker_environment/)
- [Neo4j Cypher Manual - Understanding query plans and PROFILE](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/)
- [Neo4j Java Driver Manual - Query execution summary and QueryProfile](https://neo4j.com/docs/java-manual/current/result-summary/)
- [Neo4j Java Driver API - QueryProfile](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/summary/QueryProfile.html)
