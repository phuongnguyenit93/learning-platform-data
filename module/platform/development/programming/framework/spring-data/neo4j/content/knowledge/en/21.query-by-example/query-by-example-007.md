# Pagination, Sorting, and Version-Dependent Fluent Queries

Query by Example (QBE) in Spring Data Neo4j (SDN) lets you create search conditions from a sample entity (probe) and matching rules (ExampleMatcher). When results contain many nodes, the application often needs to sort, paginate, or fetch only a subset of data. Spring Data provides QBE overloads accepting Sort and Pageable; newer versions of Spring Data Commons also offer a fluent query API to combine sorting, limiting, pagination, and result type selection right at the repository call site.

You should check which Spring Data Commons version the project is actually running. Not every SDN version provides the same set of QBE methods. This lesson covers how to paginate and sort with QBE, how to use fluent queries when supported, how to pick compatible APIs, and the limitations to consider when probes involve graph relationships.

## Reviewing Query by Example Structure

A QBE query has three components:

- **Probe:** the sample entity containing the values to search for.
- **ExampleMatcher:** defines how each property is matched, such as exact, substring contains, or case-insensitive.
- **Example:** combines the probe and matcher into a query object.

Suppose an application manages employees:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String employeeCode;

    private String firstName;
    private String lastName;
    private String email;
    private Boolean active;
    private Integer age;

    protected Person() {
    }

    public String getEmployeeCode() { return employeeCode; }
    public String getFirstName() { return firstName; }
    public String getLastName() { return lastName; }
    public String getEmail() { return email; }
    public Boolean getActive() { return active; }
    public Integer getAge() { return age; }

    public void setEmployeeCode(String value) { employeeCode = value; }
    public void setFirstName(String value) { firstName = value; }
    public void setLastName(String value) { lastName = value; }
    public void setEmail(String value) { email = value; }
    public void setActive(Boolean value) { active = value; }
    public void setAge(Integer value) { age = value; }
}
~~~

The repository needs to extend Neo4jRepository:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
}
~~~

Creating the probe and matcher:

~~~java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Person probe = new Person();
probe.setLastName("nguyen");
probe.setActive(true);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withMatcher(
        "lastName",
        ExampleMatcher.GenericPropertyMatchers.contains().ignoreCase()
    );

Example<Person> example = Example.of(probe, matcher);
~~~

Other properties with null values are ignored by default. lastName is matched as a case-insensitive substring; active is matched exactly against true. matchingAll() requires all conditions present in the probe to match.

QBE fits filters formed from simple properties. It does not replace a general-purpose Cypher query builder: conditions with complex parenthesized groups, multi-branch traversals, aggregations, or rules across multiple relationships usually require @Query or Neo4jClient.

## Sorting Results with Sort

You can pass Sort into the findAll(Example, Sort) overload:

~~~java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.asc("lastName"),
    Sort.Order.asc("firstName"),
    Sort.Order.asc("employeeCode")
);

Iterable<Person> people = personRepository.findAll(example, sort);
~~~

The names in Sort.Order are the entity's Java properties, not label names, relationship names, or SQL column names. For instance, lastName and employeeCode must exist on Person.

You should add a unique criterion at the end of the sort order, such as employeeCode. If you only sort by lastName, multiple people sharing the same last name may change relative positions across queries. An ordering with a tie-breaking key makes pagination more stable.

You can choose descending order:

~~~java
Sort newestFirst = Sort.by(
    Sort.Order.desc("age"),
    Sort.Order.asc("employeeCode")
);
~~~

The example above sorts by age descending, then employeeCode ascending. For nullable properties, determine how missing values should be handled to match database behavior and UI requirements; do not assume every sort implementation handles nulls identically.

If you need to sort by a property nested in a relationship, verify support in your SDN version rather than assuming Sort can traverse arbitrary graph paths. When sorting depends on related nodes or a Cypher calculation, using a custom query expresses the pattern and ordering more clearly.

## Paginating with Pageable

QBE has an overload that accepts Pageable and returns a Page:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.asc("lastName"),
    Sort.Order.asc("employeeCode")
);

Pageable pageable = PageRequest.of(0, 20, sort);

Page<Person> firstPage = personRepository.findAll(example, pageable);
~~~

PageRequest.of(page, size, sort) uses a 0-based page index. For the first page with 20 elements, page is 0 and size is 20. The next page is PageRequest.of(1, 20, sort).

A Page<Person> provides both content and metadata:

~~~java
import java.util.List;

List<Person> content = firstPage.getContent();
long totalElements = firstPage.getTotalElements();
int totalPages = firstPage.getTotalPages();
boolean hasNext = firstPage.hasNext();
boolean hasPrevious = firstPage.hasPrevious();
~~~

| Method | Information |
|---|---|
| getContent() | Entities in the current page |
| getNumber() | Current page index, starting from 0 |
| getSize() | Requested page size |
| getNumberOfElements() | Actual number of elements in the page |
| getTotalElements() | Total number of matching results |
| getTotalPages() | Total number of pages |
| hasNext() | Whether there is a next page |
| hasPrevious() | Whether there is a previous page |

To build an API response, you can convert Page to a DTO instead of returning persistence entities directly:

~~~java
public record PersonPageResponse(
    List<PersonSummary> items,
    int page,
    int size,
    long totalElements,
    int totalPages,
    boolean hasNext
) {
}
~~~

Limit the page size at the application layer. Do not allow clients to send an excessively large size that causes the query to load too many nodes or relationships. For very deep pages, offset pagination can be expensive because the database must skip many results before returning the requested page.

### QBE Pagination Service Example

~~~java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class PersonSearchService {

    private static final int MAX_PAGE_SIZE = 100;
    private final PersonRepository people;

    public PersonSearchService(PersonRepository people) {
        this.people = people;
    }

    public Page<Person> search(
            String lastName,
            Boolean active,
            int page,
            int size) {

        if (page < 0) {
            throw new IllegalArgumentException("Page must be zero or greater");
        }
        if (size < 1 || size > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException("Page size is outside the allowed range");
        }

        Person probe = new Person();
        probe.setLastName(lastName);
        probe.setActive(active);

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
            .withIgnoreNullValues()
            .withMatcher(
                "lastName",
                ExampleMatcher.GenericPropertyMatchers.contains().ignoreCase()
            );

        Example<Person> example = Example.of(probe, matcher);
        Sort sort = Sort.by(
            Sort.Order.asc("lastName"),
            Sort.Order.asc("employeeCode")
        );

        return people.findAll(example, PageRequest.of(page, size, sort));
    }
}
~~~

The service validates page and size before calling the repository, then constructs the probe from the search parameters. Null values are ignored; if lastName has content, the matcher applies the substring contains rule. If active has a value, it is matched exactly.

MAX_PAGE_SIZE = 100 is an illustrative policy, not a fixed SDN limit. Choose the maximum based on entity size, number of relationships to load, query complexity, and database load.

## Fluent Query API for Query by Example

Newer Spring Data Commons versions provide the findBy(Example, Function) method in QueryByExampleExecutor. This API lets you configure results directly at the repository call site: sorting, limiting, pagination, or switching to a projection.

Example paginating with a fluent query:

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("employeeCode")
    )
);

Page<Person> page = personRepository.findBy(
    example,
    query -> query.page(pageable)
);
~~~

You can configure sorting right inside the fluent query:

~~~java
import java.util.List;

List<Person> firstTen = personRepository.findBy(
    example,
    query -> query
        .sortBy(Sort.by(
            Sort.Order.asc("lastName"),
            Sort.Order.asc("employeeCode")
        ))
        .limit(10)
        .all()
);
~~~

Fluent queries are useful when the same probe needs multiple ways of retrieving results without creating multiple repository methods. Common terminal operations include:

| Operation | Result |
|---|---|
| all() | All matching results |
| first() | First result or empty |
| one() | At most one result; error if more than one |
| page(pageable) | A page with total count metadata |
| slice(pageable) | A slice of results, usually without requiring total element count |
| stream() | Stream of results; must be closed after use |
| count() | Number of matching results |
| exists() | Whether at least one matching result exists |

Specific operations and return types depend on the fluent query API in the Spring Data Commons version managed by the project. When projections are needed, the API may also provide as(...) and project(...); check which projection types and mapping capabilities your SDN version supports.

Example limiting to a single result:

~~~java
import java.util.Optional;

Optional<Person> firstMatch = personRepository.findBy(
    example,
    query -> query
        .sortBy(Sort.by(Sort.Order.asc("employeeCode")))
        .first()
);
~~~

Example checking only whether a result exists:

~~~java
boolean hasMatch = personRepository.findBy(
    example,
    query -> query.exists()
);
~~~

The findBy callback must return the final result such as Page, List, Optional, or boolean. Do not retain the fluent query for use outside the callback; it is designed to be configured and executed within the scope of the findBy call.

## API Differences Across Spring Data Versions

Basic QBE and fluent queries were not introduced at the same time. When upgrading or maintaining an application, identify which APIs are present in the actual dependencies rather than relying solely on online examples.

| Capability | Spring Data Commons before 2.6 | Spring Data Commons 2.6 and later |
|---|---|---|
| Example, ExampleMatcher | Yes | Yes |
| findAll(example) | Yes | Yes |
| findAll(example, sort) | Yes | Yes |
| findAll(example, pageable) | Yes | Yes |
| findBy(example, queryFunction) fluent API | Not yet in standard QBE API | Yes |
| Configuring sort/page via fluent query | Unavailable through findBy | Yes, depending on terminal operation and module support |

Spring Data Commons 2.6 added the fluent query API for Query by Example. Newer Spring Data Commons releases continue to evolve this API. However, having a method in Commons does not automatically guarantee that every specialized projection or query behavior is supported identically in every SDN module. Check the compatible SDN version and the repository's actual API.

Spring Boot manages a coordinated set of Spring Data versions through dependency management. When using Spring Boot, prefer the SDN and Spring Data Commons versions managed by Boot's BOM; do not upgrade spring-data-commons independently to a different version without verifying compatibility. The Boot version is only a clue for looking up dependencies, not a substitute for checking the resolved versions.

You can inspect dependencies in your project with the following commands:

~~~bash
# Maven
mvn dependency:tree -Dincludes=org.springframework.data:spring-data-commons,org.springframework.data:spring-data-neo4j

# Gradle
./gradlew dependencyInsight --dependency spring-data-commons --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-data-neo4j --configuration runtimeClasspath
~~~

If the Commons version is below 2.6 or the repository lacks the findBy(Example, Function) method, use basic QBE overloads such as findAll(example, pageable) and findAll(example, sort). This approach is more broadly compatible and still handles pagination and sorting.

When upgrading, do not just fix compilation errors. Re-verify:

- Whether fluent query methods are available on the repository interface.
- Whether return types like Page, Slice, Optional, or projections are supported properly.
- Whether sorting by entity properties works as expected.
- Whether generated queries preserve QBE conditions and graph mapping correctly.
- That integration tests run against the exact Neo4j and SDN versions being deployed.

## Probes, Default Values, and Matching Limitations

QBE takes values from the probe to build conditions. Therefore, how Java types are declared directly affects search criteria.

### Null and Primitive Defaults

Null properties are normally ignored by default. However, primitives like boolean and int always have default values (false and 0), so they can become unintended conditions.

For example, if the probe has:

~~~java
private boolean active;
private int age;
~~~

A new probe can carry active = false and age = 0. QBE may treat these as values to match against, even if the user did not ask to filter on those two fields. For optional filters, wrapper types Boolean and Integer are usually better because they can remain null when no condition should be applied.

If you want to exclude a property from the probe, you can use withIgnorePaths("age"). Do not rely on instantiating an entity and hoping all default values will automatically be ignored.

### matchingAll and matchingAny

- matchingAll() requires all populated properties in the probe to match (AND logic).
- matchingAny() allows any one of the populated properties to match (OR logic).

Example:

~~~java
ExampleMatcher anyFieldMatches = ExampleMatcher.matchingAny()
    .withIgnorePaths("active", "age");
~~~

With a probe containing both firstName and lastName, this matcher finds entities matching at least one of the considered properties. This is an OR across selected conditions; it does not provide a way to express arbitrary logic groups such as (firstName = ? AND active = true) OR (lastName = ? AND age > ?). For complex grouped conditions, use explicit Cypher.

### Limitations with Relationships and Graph Structure

QBE is convenient for simple property conditions on a probe, but it is not a tool for describing arbitrary graph patterns. Queries requiring:

- Multi-level or multi-branch relationship traversals.
- Conditions on relationship properties.
- Aggregations, paths, or subqueries.
- OR/AND conditions with arbitrary parenthesized grouping.
- Sorting by a calculation or complex related nodes.

should be expressed with @Query or Neo4jClient. Do not assume that placing a relationship object inside a probe will automatically generate the exact traversal and graph conditions the business logic requires. Check the specific SDN version's support and write integration tests for relationship mapping.

## When to Use QBE, Fluent Query, or Cypher?

| Need | Approach |
|---|---|
| Searching by a few simple properties entered by the user | QBE with ExampleMatcher |
| Searching and sorting by entity properties | findAll(example, sort) |
| Paginating with total result count | findAll(example, pageable) |
| Flexible limiting, sorting, or pagination at the call site | Fluent query if supported by Commons/SDN |
| Needing only a single first result or existence check | findOne(example) or fluent first()/exists() |
| Filtering across multiple relationships or specialized Cypher conditions | @Query or Neo4jClient |
| Returning aggregated data for a UI screen | DTO/projection with an explicit query |

QBE reduces boilerplate when search criteria vary based on the fields a user enters. Fluent queries add call-site control over results, but do not alter the core limitations of QBE. Once a query requirement becomes a specific graph pattern, Cypher is usually easier to verify and optimize.

## Common Errors

| Error | Consequence | Resolution |
|---|---|---|
| Using fluent findBy with an older Spring Data Commons | Fails to compile or repository lacks the method | Check resolved dependencies; use findAll(example, pageable/sort) if unsupported |
| Upgrading Spring Data Commons independently | Version mismatch with SDN and Spring Boot | Prefer Spring Boot's dependency management |
| Sorting by label or relationship type name | Does not match an entity property | Use valid Java property names |
| Sorting only by a non-unique field | Order between pages may shift | Add an identifying property as a secondary sort key |
| Using primitives in probes for optional filters | Default false or 0 used as a condition | Use wrappers or withIgnorePaths |
| Putting relationships in a probe expecting arbitrary traversal | Graph conditions may not be expressed as intended | Use @Query or Neo4jClient |
| Using matchingAny() as a substitute for grouped logic expressions | Cannot accurately express complex AND/OR groups | Write Cypher with explicit parentheses |
| Returning Page when only checking if more data exists | Incurs total-count overhead | Consider Slice or fetching one extra element |
| Not capping page size | Loads too much data in one request | Validate and set a maximum page size |

## Practice Exercise

Using a Person entity with employeeCode, firstName, lastName, email, active, and age, perform the following:

1. Create a probe to find people whose last name contains the input string, case-insensitively.
2. Combine the condition active = true using matchingAll().
3. Use Sort to order by last name, first name, and employeeCode.
4. Use PageRequest.of(0, 20, sort) and read totalElements, totalPages, and hasNext.
5. Try replacing Boolean with boolean in the probe to observe the impact of default values.
6. Use matchingAny() with firstName and lastName, then explain the OR scope produced by the matcher.
7. Check the Spring Data Commons version in your dependencies and try fluent findBy(example, query -> query.page(pageable)) if the API is available.
8. Use a fluent query to fetch the first 10 results ordered by employeeCode.
9. Try a filter requiring traversal to Department; explain why QBE may be insufficient and rewrite it using @Query.
10. Write integration tests for the first page, last page, invalid page size, and no-results case.

When using Query by Example in Spring Data Neo4j, build probes and matchers explicitly, choose a Sort with stable ordering, and use Pageable when pagination metadata is needed. Only use fluent queries when your project's Spring Data Commons and SDN module versions support them; if the API is not yet available, the basic QBE overloads still provide the necessary pagination and sorting.
