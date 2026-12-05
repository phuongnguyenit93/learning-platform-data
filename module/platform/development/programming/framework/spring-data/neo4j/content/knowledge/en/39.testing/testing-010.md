# Testing @Query, Record Mapping, Projections, and Pagination

In a Spring Data Neo4j (SDN) application, a custom query may execute valid Cypher yet still return the wrong type, miss relationships, map the wrong alias, or miscalculate total elements during pagination. Therefore, testing should not stop at verifying that a query does not throw an exception. You need to verify the input graph data, bound parameters, returned record shape, constructed objects/projections, and page metadata.

This lesson focuses on integration tests for repositories with `@Query`, mapping results from Neo4j Driver `Record` via `Neo4jClient`, interface projections and Java record DTOs, and `Page`/`Slice` pagination. The examples use an employee-and-department graph to illustrate how to verify both nodes and relationships.

## Objectives and Layers to Test

A custom query typically passes through the following layers:

~~~text
JUnit test
   |
   v
Repository method / Neo4jClient
   |
   | Cypher + parameters
   v
Neo4j query execution
   |
   | records, nodes, relationships, scalar values
   v
SDN mapping / custom Record mapper
   |
   | entity, projection, Java record DTO
   v
Assertions
   |
   +--> values and relationships
   +--> empty/single/multiple results
   +--> page content and count
~~~

Each layer has its own failure modes:

| Component | What to Verify |
|---|---|
| `@Query` | Valid Cypher, properly bound parameters, accurate predicates and relationship direction |
| Entity mapping | Properties, IDs, and relationships are mapped completely |
| Driver `Record` | Aliases, data types, nulls, and collections are read properly |
| Java record DTO | Constructor component order/types and field types match the result |
| Interface projection | Accessors match properties on the aggregate root |
| `Page` | Content, ordering, offset, total elements, and total pages |
| `Slice` | Content and `hasNext` flag |
| Test fixture | Independent data, edge cases covered, and no test order dependency |

Use a real Neo4j instance in integration tests. Mocking a repository only checks how a service invokes the repository; it does not test Cypher, the query planner, constraints, driver records, or real mapping.

## Preparing Sample Domain and Repository

The example domain has `Person` as the aggregate root and `Department` connected via a `WORKS_IN` relationship:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String employeeCode;

    private String fullName;

    private boolean active;

    @Relationship(type = "WORKS_IN")
    private Department department;

    protected Person() {
    }

    public Person(
            String employeeCode,
            String fullName,
            boolean active,
            Department department) {
        this.employeeCode = employeeCode;
        this.fullName = fullName;
        this.active = active;
        this.department = department;
    }

    public String getEmployeeCode() {
        return employeeCode;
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

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Department")
public class Department {

    @Id
    private String departmentCode;

    private String name;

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

Repository demonstrating custom queries:

~~~java
import java.util.List;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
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

    List<PersonSummary> findByActiveTrue();

    List<PersonCard> findAllByActiveTrue();

    Page<Person> findByActiveTrue(Pageable pageable);
}
~~~

The query returns both the `Person` and `Department` nodes so SDN has the data needed to map the relationship declared in the entity. In this simple example, the relationship has no properties of its own. If the domain uses `@RelationshipProperties`, the query must return both the relationship and related nodes so mapping has complete data.

If you return only `p`, SDN can map `Person` yet lacks sufficient information to populate `Department` in the resulting graph. A partially loaded entity can lose or overwrite data if later reused as a write object. For read-only custom queries, consider returning a projection or DTO instead of a partially populated aggregate.

## Using @DataNeo4jTest and Testcontainers

`@DataNeo4jTest` creates a Spring test slice focused on repositories, mapping, and SDN components. Pair it with Testcontainers to test against a real Neo4j DBMS, using a version close to your deployment environment.

Test configuration example:

~~~java
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.neo4j.Neo4jContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DataNeo4jTest
class PersonRepositoryIntegrationTest {

    @Container
    static final Neo4jContainer neo4j =
        new Neo4jContainer("neo4j:5")
            .withAdminPassword("test-password");

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username", () -> "neo4j");
        registry.add("spring.neo4j.authentication.password", neo4j::getAdminPassword);
    }

    @Autowired
    PersonRepository people;

    @Autowired
    Neo4jClient client;
}
~~~

Pin the image tag to the Neo4j version supported by your project instead of letting tests switch versions unexpectedly. Test dependencies need the Testcontainers Neo4j module, JUnit Jupiter integration, and Spring Boot test support matching your Spring Boot version.

With Testcontainers 2.x, module artifacts have the `testcontainers-` prefix; Maven dependencies example when versions are already managed by the Testcontainers BOM:

~~~xml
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
~~~

`@DataNeo4jTest` fits when verifying repositories and mapping. This test slice provides the transaction manager, client, template, and repositories; it also starts an implicit imperative transaction so changes made during a test roll back when the test finishes. That implicit transaction does not wrap reactive publishers automatically; when testing reactive repositories/services, use `TransactionalOperator` or the corresponding reactive transaction setup.

Use `@SpringBootTest` when tests need services, security, transaction orchestration, or full application configuration. With Testcontainers 2.x, the container class resides in `org.testcontainers.neo4j`; 1.x releases use the older `org.testcontainers.containers` package. Align imports and artifacts with your Testcontainers major version. If using the JUnit extension with a static container and Spring context caching across multiple test classes, mind the container lifecycle: the container may stop after the first class while the context gets reused. For large suites, consider managing the container alongside the Spring context lifecycle.

Do not mock the Driver in a test intended to prove that Cypher actually executes on the database.

### Preparing Repeatable Fixtures

Test fixtures should include enough data to distinguish right queries from wrong ones. For example:

- Department `D-PLATFORM` has three working Persons.
- Department `D-OPS` has two Persons.
- At least one Person is inactive.
- Distinct employee codes and names exist to verify ordering.
- You can create two Persons with the same name but different `employeeCode` values to catch queries that accidentally group or distinct by name.

Fixtures can be created via repositories and `Neo4jClient`. Cypher setup example:

~~~java
import java.util.List;
import java.util.Map;

void createFixture() {
    client.query("""
        CREATE (platform:Department {
            departmentCode: $platformCode,
            name: "Platform"
        })
        CREATE (ops:Department {
            departmentCode: $opsCode,
            name: "Operations"
        })
        WITH platform, ops
        UNWIND $people AS row
        MATCH (d:Department {departmentCode: row.departmentCode})
        CREATE (p:Person {
            employeeCode: row.employeeCode,
            fullName: row.fullName,
            active: row.active
        })-[:WORKS_IN]->(d)
        """)
        .bind("D-PLATFORM").to("platformCode")
        .bind("D-OPS").to("opsCode")
        .bind(List.of(
            Map.of("employeeCode", "E-001", "fullName", "Lan Nguyen",
                "active", true, "departmentCode", "D-PLATFORM"),
            Map.of("employeeCode", "E-002", "fullName", "Minh Tran",
                "active", true, "departmentCode", "D-PLATFORM"),
            Map.of("employeeCode", "E-003", "fullName", "An Pham",
                "active", false, "departmentCode", "D-PLATFORM"),
            Map.of("employeeCode", "E-004", "fullName", "Binh Le",
                "active", true, "departmentCode", "D-OPS"),
            Map.of("employeeCode", "E-005", "fullName", "Khanh Do",
                "active", true, "departmentCode", "D-OPS")
        )).to("people")
        .run();
}
~~~

Helper to create projects for mapper tests:

~~~java
void createProjectsFor(String employeeCode, int count) {
    client.query("""
        MATCH (p:Person {employeeCode: $employeeCode})
        UNWIND range(1, $count) AS sequence
        CREATE (p)-[:WORKS_ON]->(:Project {
            name: "Project " + toString(sequence)
        })
        """)
        .bind(employeeCode).to("employeeCode")
        .bind(count).to("count")
        .run();
}
~~~

Helper to create an extra relationship of the same type to verify queries do not double-count root nodes:

~~~java
void createDuplicateWorkRelationship(String employeeCode, String departmentCode) {
    client.query("""
        MATCH (p:Person {employeeCode: $employeeCode})
        MATCH (d:Department {departmentCode: $departmentCode})
        CREATE (p)-[:WORKS_IN]->(d)
        """)
        .bind(employeeCode).to("employeeCode")
        .bind(departmentCode).to("departmentCode")
        .run();
}
~~~

The setup uses parameters instead of concatenating Cypher strings. In real tests, invoke the fixture before each test or create data with UUIDs to prevent conflicts. If the test slice already manages transaction rollback per test, leverage that boundary; if tests run outside transactions or share a database, perform explicit cleanup and never delete data belonging to other tests.

Never let one test depend on data created by another test. Tests must run independently, be repeatable, and not depend on JUnit execution order.

## Testing Custom @Query and Parameter Binding

A test for a repository query should verify at least:

1. The query returns only Persons belonging to the specified Department.
2. Different parameter values yield corresponding results.
3. No matching Department returns an empty result.
4. Results maintain stable ordering if the query promises sorting.
5. Relationships on the entity are mapped properly.

Example:

~~~java
@Test
void customQueryReturnsPeopleAndTheirDepartment() {
    createFixture();

    List<Person> result = people.findPeopleInDepartment("D-PLATFORM");

    assertThat(result)
        .extracting(Person::getEmployeeCode)
        .containsExactly("E-001", "E-002", "E-003");

    assertThat(result)
        .allSatisfy(person -> {
            assertThat(person.getDepartment()).isNotNull();
            assertThat(person.getDepartment().getDepartmentCode())
                .isEqualTo("D-PLATFORM");
        });
}
~~~

Testing the empty-result case:

~~~java
@Test
void customQueryReturnsEmptyListWhenDepartmentDoesNotExist() {
    createFixture();

    assertThat(people.findPeopleInDepartment("D-MISSING"))
        .isEmpty();
}
~~~

### Checking Named Parameters

Use named parameters such as `$departmentCode` and bind names explicitly with `@Param`. This prevents queries from depending on whether the compiler preserves Java parameter names.

Tests should pass values containing quotes, hyphens, or Unicode characters to verify data is bound as a value rather than concatenated into the Cypher string:

~~~java
import java.util.UUID;

@Test
void queryBindsValueInsteadOfConcatenatingCypher() {
    String unusualCode = "D-'PLATFORM-Đ-" + UUID.randomUUID();
    String employeeCode = "E-" + UUID.randomUUID();

    client.query("""
            CREATE (d:Department {departmentCode: $code, name: "Test"})
            CREATE (p:Person {
                employeeCode: $employeeCode,
                fullName: "Test Person",
                active: true
            })-[:WORKS_IN]->(d)
            """)
        .bind(unusualCode).to("code")
        .bind(employeeCode).to("employeeCode")
        .run();

    List<Person> found = people.findPeopleInDepartment(unusualCode);
    assertThat(found)
        .extracting(Person::getEmployeeCode)
        .containsExactly(employeeCode);
}
~~~

Never concatenate input into Cypher strings. Named parameters preserve data types, avoid escaping errors, and mitigate Cypher injection risks.

### Checking Relationship Mapping

If a query returns a graph, verify both endpoints and relationships. Checking only the count of `Person` nodes can miss cases where the query returns the right nodes yet fails to hydrate `Department`.

Assertion example:

~~~java
Person person = result.get(0);

assertThat(person.getDepartment()).isNotNull();
assertThat(person.getDepartment().getDepartmentCode())
    .isEqualTo("D-PLATFORM");
assertThat(person.getDepartment().getName())
    .isEqualTo("Platform");
~~~

If the relationship carries properties such as `role` or `assignedAt`, add a `@RelationshipProperties` entity in the fixture and verify those properties after mapping. If a query returns only a partial graph, do not use that entity to update the aggregate unless partial-update semantics are explicitly designed.

## Testing Projections

Projections restrict the data read when a use case only needs a subset of properties. With interface projections, accessors must match properties on the aggregate root.

Projection example:

~~~java
public interface PersonSummary {

    String getEmployeeCode();

    String getFullName();
}
~~~

Add the query method:

~~~java
List<PersonSummary> findByActiveTrue();
~~~

Test verifying projection accessors return the expected data:

~~~java
@Test
void interfaceProjectionReturnsOnlyTheRequestedView() {
    createFixture();

    List<PersonSummary> result = people.findByActiveTrue();

    assertThat(result)
        .extracting(PersonSummary::getEmployeeCode)
        .containsExactlyInAnyOrder("E-001", "E-002", "E-004", "E-005");

    assertThat(result)
        .extracting(PersonSummary::getFullName)
        .contains("Lan Nguyen", "Minh Tran", "Binh Le", "Khanh Do");
}
~~~

An interface projection is a read proxy backed by the aggregate root. It is not an independent entity that can be mutated and saved like a full `Person`. Check accessors, property names, and nullability. When nested data is needed, create a nested projection for the relationship rather than returning the entire aggregate unnecessarily.

A projection whose accessors directly match aggregate root properties is called a closed projection; SDN can optimize the query because it knows exactly which properties to read. When using computed accessors with `@Value` (open projection), the framework cannot restrict fetched data the same way because the expression might access multiple properties. For nullable fields, you can use `Optional<String>` as the accessor return type and test the empty case as well.

### DTO Projections and Java Records

Class-based DTO projections fit well when an explicit, immutable return type is desired. Java records can serve as DTOs if constructor components match the data mapped by SDN.

Example:

~~~java
public record PersonCard(
    String employeeCode,
    String fullName
) {
}
~~~

The repository can declare a method returning the DTO projection:

~~~java
List<PersonCard> findAllByActiveTrue();
~~~

Test mapping the record components:

~~~java
@Test
void recordDtoProjectionMapsConstructorComponents() {
    createFixture();

    List<PersonCard> cards = people.findAllByActiveTrue();

    assertThat(cards)
        .extracting(PersonCard::employeeCode)
        .containsExactlyInAnyOrder("E-001", "E-002", "E-004", "E-005");
}
~~~

With DTO projections, verify component names, data types, and nullable fields. A mismatched component name or type can cause mapping to fail at query execution time. DTOs with extra custom fields must be supplied with the corresponding data by the query; do not assume every property in the record automatically exists on the entity.

For complex aggregated results, such as project counts per `Person`, using `Neo4jClient` with explicit `Record` mapping is often easier to control.

## Mapping a Neo4j Driver Record to a Java Record DTO

The Neo4j Driver returns each row as an `org.neo4j.driver.Record`. This is the Driver's data record, distinct from Java's `record` syntax used to declare DTOs.

`Neo4jClient` provides `fetchAs` and `mappedBy` to map each Driver `Record` into the target result type. The mapper receives `TypeSystem` and `Record`, allowing each column to be read by alias.

Example DTO:

~~~java
public record PersonProjectSummary(
    String employeeCode,
    String fullName,
    long projectCount
) {
}
~~~

Query method:

~~~java
import java.util.Optional;
import org.springframework.data.neo4j.core.Neo4jClient;

public class PersonReadQueries {

    private final Neo4jClient client;

    public PersonReadQueries(Neo4jClient client) {
        this.client = client;
    }

    public Optional<PersonProjectSummary> findProjectSummary(
            String employeeCode) {

        return client.query("""
                MATCH (p:Person {employeeCode: $employeeCode})
                OPTIONAL MATCH (p)-[:WORKS_ON]->(project:Project)
                RETURN p.employeeCode AS employeeCode,
                       p.fullName AS fullName,
                       count(project) AS projectCount
                """)
            .bind(employeeCode).to("employeeCode")
            .fetchAs(PersonProjectSummary.class)
            .mappedBy((typeSystem, record) ->
                new PersonProjectSummary(
                    record.get("employeeCode").asString(),
                    record.get("fullName").asString(),
                    record.get("projectCount").asLong()
                )
            )
            .one();
    }
}
~~~

The mapper must read the exact aliases returned by Cypher. For instance, if the query renames the alias to `code` while the mapper still reads `employeeCode`, the test will immediately catch the mapping failure.

Test:

~~~java
@Test
void recordMapperConvertsAliasesAndNumericValues() {
    createFixture();
    createProjectsFor("E-001", 2);

    Optional<PersonProjectSummary> result =
        new PersonReadQueries(client).findProjectSummary("E-001");

    assertThat(result).contains(
        new PersonProjectSummary("E-001", "Lan Nguyen", 2L)
    );
}
~~~

Testing the case where `OPTIONAL MATCH` finds no projects:

~~~java
@Test
void recordMapperReturnsZeroForPersonWithoutProjects() {
    createFixture();

    Optional<PersonProjectSummary> result =
        new PersonReadQueries(client).findProjectSummary("E-002");

    assertThat(result).contains(
        new PersonProjectSummary("E-002", "Minh Tran", 0L)
    );
}
~~~

### Handling Nulls and Collections in Records

When Cypher uses `OPTIONAL MATCH`, a column can be null. Do not call `asString()` directly on null if the domain permits absent values. Check `Value.isNull()` first:

~~~java
String nickname = record.get("nickname").isNull()
    ? null
    : record.get("nickname").asString();
~~~

For collections, convert each `Value` element:

~~~java
List<String> projectNames = record.get("projectNames")
    .asList(value -> value.asString());
~~~

If a column holds a temporal, point, node, or relationship, use the corresponding Driver accessor or SDN-provided mapping function. Do not convert every value to String and re-parse it when the Driver already provides type-safe conversions.

### Verifying Result Cardinality

Choose the API matching the number of rows the query is expected to return:

| API | Result | When to Use |
|---|---|---|
| `one()` | `Optional` for at most one result | Queries by business key or ID |
| `all()` | Collection of results | Queries returning multiple rows |

For queries using `one()`, test both the empty-result case and the case where a query accidentally returns multiple rows. If querying by ID or business key encounters duplicates, do not silently pick the first row; detect invalid data or missing predicates instead. If business logic genuinely wants one row out of many, define an explicit `ORDER BY` and limit in Cypher before calling a single-result API.

## Testing Pagination with Page and Slice

`Page<T>` provides content alongside metadata such as total elements, total pages, and page number. To compute the total, Spring Data may run an extra count query. `Slice<T>` only needs to know whether a next slice exists, so it does not require a separate count query.

With derived queries, SDN can apply `Pageable`:

~~~java
Page<Person> findByActiveTrue(Pageable pageable);
~~~

Test:

~~~java
@Test
void derivedQuerySupportsPageable() {
    createFixture();

    Page<Person> page = people.findByActiveTrue(
        PageRequest.of(0, 2, Sort.by("employeeCode").ascending())
    );

    assertThat(page.getContent()).hasSize(2);
    assertThat(page.getTotalElements()).isEqualTo(4);
    assertThat(page.getTotalPages()).isEqualTo(2);
    assertThat(page.getNumber()).isZero();
    assertThat(page.hasNext()).isTrue();
}
~~~

### Custom @Query Returning Slice

Add the following method to `PersonRepository` above. For custom queries, Cypher must accept `$skip` and `$limit`. Define a stable ordering inside the query; SDN does not automatically inject sorts from `Pageable` for this custom query pattern. Pass an unsorted `Pageable`:

~~~java
@Query("""
    MATCH (p:Person)-[:WORKS_IN]->(d:Department)
    WHERE d.departmentCode = $departmentCode
    RETURN DISTINCT p
    ORDER BY p.employeeCode
    SKIP $skip LIMIT $limit
    """)
Slice<Person> findSliceByDepartmentCode(
    @Param("departmentCode") String departmentCode,
    Pageable pageable
);
~~~

This `Slice` query returns only the root `Person` node to illustrate pagination. It does not hydrate `Department` in the entity; if relationships are needed in the read model, return the required graph or use a projection/DTO. Never use a partially loaded entity as an aggregate to write back.

Test checking content and `hasNext`:

~~~java
@Test
void customSliceUsesSkipLimitAndReportsNextSlice() {
    createFixture();

    Slice<Person> first = people.findSliceByDepartmentCode(
        "D-PLATFORM", PageRequest.of(0, 2)
    );

    assertThat(first.getContent())
        .extracting(Person::getEmployeeCode)
        .containsExactly("E-001", "E-002");
    assertThat(first.hasNext()).isTrue();

    Slice<Person> second = people.findSliceByDepartmentCode(
        "D-PLATFORM", PageRequest.of(1, 2)
    );

    assertThat(second.getContent())
        .extracting(Person::getEmployeeCode)
        .containsExactly("E-003");
    assertThat(second.hasNext()).isFalse();
}
~~~

For a custom query returning `Slice`, provide ordering in Cypher and pass an unsorted `Pageable`. If `$skip` or `$limit` is missing, SDN may log a warning and results will not respect the requested page size.

### Custom @Query Returning Page and countQuery

Add the following method to `PersonRepository` above. `Page` requires an accurate total element count. For custom queries, declare `countQuery`. The count query must use the exact same business predicates as the content query.

~~~java
@Query(
    value = """
        MATCH (p:Person)-[:WORKS_IN]->(d:Department)
        WHERE d.departmentCode = $departmentCode
        RETURN DISTINCT p
        ORDER BY p.employeeCode
        SKIP $skip LIMIT $limit
        """,
    countQuery = """
        MATCH (p:Person)-[:WORKS_IN]->(d:Department)
        WHERE d.departmentCode = $departmentCode
        RETURN count(DISTINCT p)
        """
)
Page<Person> findPageByDepartmentCode(
    @Param("departmentCode") String departmentCode,
    Pageable pageable
);
~~~

This `Page` query also returns only the `Person` root; the same partial-mapping caveat applies. The count query must count root entities under the exact same predicate.

In queries involving relationships, one `Person` may match multiple rows if the graph contains multiple relationships following the same pattern. Therefore, if the content query uses `DISTINCT p`, the count query must also compute `count(DISTINCT p)`. If content returns unique Persons while the count query counts relationship rows, `totalElements` will exceed the actual entity count.

Testing the pages:

~~~java
@Test
void customPageReturnsCorrectContentAndTotalCount() {
    createFixture();
    createDuplicateWorkRelationship("E-001", "D-PLATFORM");

    Page<Person> first = people.findPageByDepartmentCode(
        "D-PLATFORM", PageRequest.of(0, 2)
    );

    assertThat(first.getContent())
        .extracting(Person::getEmployeeCode)
        .containsExactly("E-001", "E-002");
    assertThat(first.getTotalElements()).isEqualTo(3);
    assertThat(first.getTotalPages()).isEqualTo(2);
    assertThat(first.hasNext()).isTrue();

    Page<Person> last = people.findPageByDepartmentCode(
        "D-PLATFORM", PageRequest.of(1, 2)
    );

    assertThat(last.getContent())
        .extracting(Person::getEmployeeCode)
        .containsExactly("E-003");
    assertThat(last.getTotalElements()).isEqualTo(3);
    assertThat(last.hasNext()).isFalse();
}
~~~

For custom `Page` queries, pass an unsorted `Pageable` when the query already defines `ORDER BY`. If dynamic sorting is needed, design the query to follow SDN's dynamic sorting support or use a derived query. Do not assume `Pageable` sorting will automatically replace a fixed `ORDER BY` in custom Cypher.

### Pagination Edge Cases

A thorough pagination test should verify:

- The first page contains a full page size when enough results exist.
- The last page contains fewer items than the page size.
- A page beyond the total page count returns empty content.
- No items are duplicated across consecutive pages.
- Stable ordering when multiple Persons share the same `fullName`.
- Total count matches the predicates and `DISTINCT` of the content query.
- Page size and offset are applied accurately.
- Empty result sets return `totalElements` equal to 0.

Always sort by a stable key, typically a unique business key. Ordering solely by `fullName` can be unstable if multiple Persons share a name; add `employeeCode` as a tie-breaker.

Offset pagination with large `SKIP` values can be slow because the database must skip over many rows. For very large or rapidly changing datasets, consider keyset pagination using a cursor and an indexed property. Keyset tests must verify that the previous page's cursor neither drops nor duplicates elements on the next page.

## Testing Custom Queries Not Returning Domain Entities

Not every Cypher result is a node entity. A query can return counts, relationship names, ranking scores, or combinations of multiple properties. Do not force those results into an entity just because a repository manages `Person`.

Example query returning a Person's name and relationship type:

~~~java
public record RelationshipSummary(
    String fullName,
    String relationshipType
) {
}
~~~

Use `Neo4jClient` for explicit mapping:

~~~java
import java.util.List;
import org.springframework.data.neo4j.core.Neo4jClient;

public class RelationshipQueries {

    private final Neo4jClient client;

    public RelationshipQueries(Neo4jClient client) {
        this.client = client;
    }

    public List<RelationshipSummary> findRelationshipSummary(String departmentCode) {
        return client.query("""
            MATCH (p:Person)-[r:WORKS_IN]->(d:Department)
            WHERE d.departmentCode = $departmentCode
            RETURN p.fullName AS fullName,
                   type(r) AS relationshipType
            ORDER BY p.fullName, p.employeeCode, relationshipType
            """)
            .bind(departmentCode).to("departmentCode")
            .fetchAs(RelationshipSummary.class)
            .mappedBy((typeSystem, record) ->
                new RelationshipSummary(
                    record.get("fullName").asString(),
                    record.get("relationshipType").asString()
                )
            )
            .all();
    }
}
~~~

Test verifying both values and count:

~~~java
@Test
void customRecordMappingReturnsRelationshipSummary() {
    createFixture();

    List<RelationshipSummary> result =
        new RelationshipQueries(client).findRelationshipSummary("D-PLATFORM");

    assertThat(result).hasSize(3);
    assertThat(result)
        .extracting(RelationshipSummary::relationshipType)
        .containsOnly("WORKS_IN");
}
~~~

If a query returns aggregations, test the case with no relationships. `count(project)` on an `OPTIONAL MATCH` returns 0 when no projects exist; `count(*)` in that case still counts the retained row. Missing properties on nodes or relationships can become null. Fixtures must include those cases so the mapper is tested thoroughly.

## Checking That Content Queries and Count Queries Do Not Drift

A common bug is having content queries and count queries use different predicates. For instance, content filters active Persons while the count query forgets the active condition. The first page looks reasonable, yet `totalElements` and `totalPages` are wrong.

To catch this:

1. Create fixtures with both active and inactive Persons.
2. Create multiple Departments so the query filters by code.
3. Create cases with multiple relationships to force `DISTINCT`.
4. Run `Page` and compare `totalElements` against an independent count query result.
5. Fetch the last page to check offset and limits.
6. Change the `departmentCode` parameter and confirm content and count change together.

You can check the count directly via `Neo4jClient`:

~~~java
long expectedCount = client.query("""
        MATCH (p:Person)-[:WORKS_IN]->(d:Department)
        WHERE d.departmentCode = $departmentCode
        RETURN count(DISTINCT p) AS total
        """)
    .bind("D-PLATFORM").to("departmentCode")
    .fetchAs(Long.class)
    .one()
    .orElseThrow();

assertThat(page.getTotalElements()).isEqualTo(expectedCount);
~~~

A count query should return a single numeric value. Never return nodes or multiple rows when the framework expects a scalar total.

## Common Testing Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Checking only that query throws no exception | Can return wrong nodes or miss relationships | Assert content, ordering, and graph mapping |
| Not using distinguishing fixture data | Faulty queries can still pass | Create multiple tenants/departments, statuses, and distinct names |
| Cypher alias differs from mapper name | Record mapping fails or reads wrong field | Use consistent aliases and test every field |
| Calling `asString`/`asLong` on null values | Runtime mapping exception | Check `isNull` before converting |
| Using a partial entity for writes | Can wipe relationships/properties not loaded by the query | Use projections/DTOs for read models or load the full aggregate |
| Using interface projection with misspelled accessor | Proxy fails to read property | Match accessors against domain type properties |
| Confusing Driver `Record` with Java `record` | Unclear mapper and DTO design | Distinguish Driver `Record` from Java `record` DTOs |
| Using `one()` on queries that can return multiple rows | Cardinality errors or unexpected results | Filter by unique ID/key or use `all()` |
| Using `first()` without `ORDER BY` | Selected row is non-deterministic | Define explicit ordering |
| Custom `Page` missing `countQuery` | Cannot compute total count accurately | Declare `countQuery` |
| Custom `Slice` missing `$skip` or `$limit` | Page size/offset not applied properly | Include both parameters in Cypher |
| Count query omits `DISTINCT` used in content | `totalElements` double-counted | Count root entities properly with `count(DISTINCT p)` |
| Passing `Pageable` sort when query has fixed `ORDER BY` | Passed sort has no effect as expected | Pass unsorted `Pageable` or design dynamic sorting |
| Using fixed IDs in test data | Parallel tests can collide | Use UUIDs or separate databases/containers |
| Order-dependent tests | Flaky results in CI | Independent fixtures and scoped cleanup |
| Mocking Neo4j when testing mapping | Does not test real Cypher or driver conversions | Use Testcontainers or Neo4j Test Harness |

## Workflow for Writing a Complete Integration Test

When adding a new repository query or projection, follow these steps:

1. Identify the return type: entity, projection, DTO, or scalar.
2. Write fixtures with valid data, missing data, and duplicates.
3. Run the query through the repository or `Neo4jClient` against a real test database.
4. Assert parameters, row counts, properties, and relationships.
5. For `Record` mappers, assert each alias and type conversion.
6. For projections, assert accessors and nullability.
7. For `Page`/`Slice`, assert content, ordering, `hasNext`, and counts.
8. Test with non-existent parameters and boundary data.
9. Verify cleanup or rollback leaves other tests unaffected.
10. Re-run the test both standalone and with the full suite to detect fixture dependencies.

Name tests after observable behaviors, such as `customQueryReturnsPeopleInDepartmentOrder`, `recordMapperHandlesNullableNickname`, or `pageCountMatchesDistinctPeople`. Clear names help distinguish Cypher, mapping, and pagination bugs when CI reports failures.

## Practice Exercises

Using the `Person`, `Department`, and `WORKS_IN` graph, implement:

1. Configure `@DataNeo4jTest` with Testcontainers Neo4j.
2. Create fixtures containing at least two Departments, five Persons, and one inactive Person.
3. Write a `@Query` finding Persons by `departmentCode`; verify named parameters and ordering.
4. Return `Person` along with `Department` from the query and verify relationship mapping.
5. Write a test for a missing Department and empty results.
6. Create an interface projection with only `employeeCode` and `fullName`; test the accessors.
7. Create a Java `record` DTO containing `employeeCode`, `fullName`, and `projectCount`.
8. Use `Neo4jClient` `fetchAs`/`mappedBy` to map Driver `Record` to the DTO.
9. Add an `OPTIONAL MATCH` to verify `projectCount` equals 0 and handle null properties.
10. Write a derived query returning `Page` and verify `totalElements`, `totalPages`, and `hasNext`.
11. Write a custom `@Query` returning `Slice` with `SKIP`/`LIMIT` and stable `ORDER BY`.
12. Write a custom `@Query` returning `Page` with a `countQuery` using `count(DISTINCT p)`.
13. Create data with multiple relationships to confirm the count does not double-count Persons.
14. Test the first page, last page, out-of-range page, and empty pages.
15. Run tests standalone and in parallel to verify fixtures do not conflict.

When testing SDN, verify the entire query contract: Cypher and parameters, returned graph, `Record`/projection mapping, and pagination metadata. Use Testcontainers to run against real Neo4j; use DTOs and explicit mappers for custom results; keep count queries aligned with content queries and use stable sorting so tests accurately reflect application behavior.

Official references:

- [Spring Data Neo4j - Reference Documentation](https://docs.spring.io/spring-data/neo4j/reference/)
- [Spring Data Neo4j - Testing with Spring Boot and @DataNeo4jTest](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Spring Data Neo4j - FAQ for custom Page and Slice queries](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j - Projections](https://docs.spring.io/spring-data/neo4j/reference/repositories/projections.html)
- [Testcontainers for Java - Neo4j module](https://java.testcontainers.org/modules/databases/neo4j/)
