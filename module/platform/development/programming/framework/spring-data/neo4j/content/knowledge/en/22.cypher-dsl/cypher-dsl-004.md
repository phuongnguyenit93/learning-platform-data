# Reusing Query Components, Projections, and Sort Order

## Lesson Objectives

After this lesson, you will be able to:

- Explain how Cypher-DSL represents Cypher queries as reusable components.
- Extract nodes, relationships, properties, and conditions into helper functions to compose queries.
- Use Cypher-DSL parameters to pass data safely and avoid query string concatenation.
- Combine Cypher-DSL with Spring Data Neo4j's `CypherdslConditionExecutor` and `CypherdslStatementExecutor`.
- Return entities or projections as needed, while applying sort order with `SortItem`, `Sort`, or `Pageable`.

## 1. Why Reuse Query Components?

When an application has multiple search screens, queries often share parts of their structure. For instance, directory, user administration, and activity report screens might all start from a `Person` node, filter by status, creation date, or department, and then sort by name or update timestamp.

If each query is written as a separate Cypher string, condition snippets and sorting rules are easily duplicated. When business rules change, developers must locate and update multiple places. String concatenation also makes controlling parameters, parentheses, and query structure harder.

Cypher-DSL is a Java library that provides a builder API to describe Cypher queries as objects. Instead of concatenating strings, the application constructs components such as nodes, relationships, properties, conditions, and sort items, ultimately building a `Statement`.

A query component can be extracted into a Java method and reused across multiple queries. For example, a helper creating a status filter condition can be combined with a department condition in one screen and a creation date condition in another.

Cypher-DSL produces an Abstract Syntax Tree (AST) and provides compile-time structural checks. It reduces syntax errors during query construction, though it does not automatically verify that labels, relationship types, or properties actually exist in Neo4j data.

## 2. Reusable Building Blocks

Common types in Cypher-DSL include:

| Component | Role | Example |
| --- | --- | --- |
| `Node` | Describes a node and label | `Cypher.node("Person").named("p")` |
| `Relationship` | Describes a link between nodes | `p.relationshipTo(d, "MEMBER_OF")` |
| `Property` | References a node or relationship property | `p.property("name")` |
| `Condition` | Represents a filter condition | `name.isEqualTo(...)` |
| `SortItem` | Represents a sort criterion | `name.ascending()` |
| `Statement` | Complete built query | `Cypher.match(p).returning(p).build()` |

Example creating a node, property, and query:

```java
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Property;
import org.neo4j.cypherdsl.core.Statement;

Node person = Cypher.node("Person").named("p");
Property name = person.property("name");

Statement statement = Cypher.match(person)
    .returning(name)
    .build();
```

The `person` variable is used in `MATCH`, and the `name` property is obtained from that same node for `RETURN`. There is no need to write separate Cypher strings for each part.

These components are objects describing query structure. They can be passed into helper functions, combined together, and built into a statement where execution occurs.

## 3. Extracting Conditions into Composable Functions

Suppose multiple screens need to find active people and filter by name. Each condition can be extracted into a function taking the root node:

```java
import org.neo4j.cypherdsl.core.Condition;
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;

public final class PersonConditions {

    private PersonConditions() {
    }

    public static Condition isActive(Node person) {
        return person.property("active")
            .isEqualTo(Cypher.literalOf(true));
    }

    public static Condition hasName(Node person, String name) {
        return person.property("name")
            .isEqualTo(Cypher.parameter("personName", name));
    }

    public static Condition belongsToDepartment(
            Node person,
            String departmentCode) {
        return person.property("departmentCode")
            .isEqualTo(Cypher.parameter("departmentCode", departmentCode));
    }
}
```

The methods return `Condition`, not an entire query. Therefore, conditions can be combined in many contexts:

```java
Node person = Cypher.node("Person").named("p");

Condition activePeople =
    PersonConditions.isActive(person);

Condition namedActivePeople =
    activePeople.and(PersonConditions.hasName(person, "An"));

Condition departmentPeople =
    activePeople.and(
        PersonConditions.belongsToDepartment(person, "ENG")
    );
```

`and()` and `or()` compose smaller conditions into larger expressions. The same `isActive` condition can be reused without repeating the property or comparison.

When conditions are optional, the service can append a condition only if the user provided a value:

```java
Condition condition = PersonConditions.isActive(person);

if (departmentCode != null && !departmentCode.isBlank()) {
    condition = condition.and(
        PersonConditions.belongsToDepartment(person, departmentCode)
    );
}

if (name != null && !name.isBlank()) {
    condition = condition.and(
        PersonConditions.hasName(person, name)
    );
}
```

This approach works well for search screens with many optional filters. Define clearly how empty strings, null values, and defaults are handled before building conditions.

## 4. Reusing Nodes, Relationships, and Properties

Not only filter conditions can be reused. Node and relationship patterns can also be created via helper functions.

For example, a person belonging to a department:

```java
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Relationship;

public final class PersonPatterns {

    private PersonPatterns() {
    }

    public static Node person(String variable) {
        return Cypher.node("Person").named(variable);
    }

    public static Node department(String variable) {
        return Cypher.node("Department").named(variable);
    }

    public static Relationship membership(
            Node person,
            Node department) {
        return person.relationshipTo(department, "MEMBER_OF");
    }
}
```

This pattern can be used in a query:

```java
Node person = PersonPatterns.person("p");
Node department = PersonPatterns.department("d");

var membership = PersonPatterns.membership(person, department);

var statement = Cypher.match(membership)
    .where(
        department.property("code")
            .isEqualTo(Cypher.parameter("code", "ENG"))
    )
    .returning(person, department)
    .build();
```

The `membership()` function only describes the relationship pattern. Conditions, return clauses, and sorting are decided by the calling query. This separates graph modeling responsibilities from individual business query responsibilities.

Create node instances with dedicated variables for each statement build. Avoid sharing a single node variable with a fixed alias across independent query branches if combining them might cause symbolic name collisions or make the query hard to read.

## 5. Passing Parameters Instead of Concatenating Values into Strings

Cypher-DSL supports named parameters and anonymous parameters:

```java
Cypher.parameter("personName", name)
Cypher.anonParameter(name)
```

Named parameters render as `$personName`. Anonymous parameters are automatically given suitable names by the DSL. Values attached to parameters are stored in the statement's catalog for the execution layer to use.

Example:

```java
Node person = Cypher.node("Person").named("p");

var statement = Cypher.match(person)
    .where(
        person.property("name")
            .isEqualTo(Cypher.parameter("name", "An"))
    )
    .returning(person)
    .build();
```

The generated Cypher looks like:

```cypher
MATCH (p:Person)
WHERE p.name = $name
RETURN p
```

The value `An` is bound to the `name` parameter; it is not concatenated directly into the query. This allows reusing the statement with different input data and reduces Cypher injection risk.

When using the same parameter name multiple times in one statement, make sure those occurrences hold the same value. If the same name is attached to conflicting values, Cypher-DSL may report an error when collecting parameters.

## 6. Using CypherdslConditionExecutor to Add Conditions to SDN Queries

If you only need to add dynamic conditions to queries generated by Spring Data Neo4j, you can extend your repository with `CypherdslConditionExecutor<T>`.

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.support.CypherdslConditionExecutor;

public interface PersonRepository
        extends Neo4jRepository<Person, Long>,
                CypherdslConditionExecutor<Person> {
}
```

Then build the condition with Cypher-DSL and pass it to the repository:

```java
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Property;

Node person = Cypher.node("Person").named("person");
Property firstName = person.property("firstName");
Property lastName = person.property("lastName");

var condition = firstName
    .isEqualTo(Cypher.anonParameter("Helge"))
    .or(lastName.isEqualTo(Cypher.parameter("lastName", "B.")));

var people = personRepository.findAll(
    condition,
    lastName.descending()
);
```

Here, SDN generates the query for the `Person` domain type, then appends the `Condition` supplied by the application. The `lastName.descending()` argument is a Cypher-DSL `SortItem` that determines the sort order.

`CypherdslConditionExecutor` also provides overloads accepting Spring Data's `Sort` or `Pageable`, along with `findOne`, `count`, and `exists` operations. Use it when the main query structure still follows SDN entity mapping and the varying parts are primarily filter conditions or ordering.

This executor returns the repository's domain type. If you need a fully custom query or a dedicated projection, consider `CypherdslStatementExecutor`.

## 7. Using CypherdslStatementExecutor for Custom Statements

When you need direct control over `MATCH` structure, relationships, `WHERE`, and `RETURN`, a repository can extend `CypherdslStatementExecutor<T>`:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.support.CypherdslStatementExecutor;

public interface PersonRepository
        extends Neo4jRepository<Person, Long>,
                CypherdslStatementExecutor<Person> {
}
```

This example is a standalone repository declaration. If the application needs both extension types, the same interface can extend both `CypherdslConditionExecutor<Person>` and `CypherdslStatementExecutor<Person>`.

This executor accepts a complete `Statement` and provides operations such as:

- `findOne(statement)`: maps at most one result to the domain type.
- `findAll(statement)`: maps multiple results to the domain type.
- `findOne(statement, projectionClass)`: maps one result to a projection type.
- `findAll(statement, projectionClass)`: maps multiple results to a projection type.

Example creating a statement in a dedicated method:

```java
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Statement;

public final class PersonQueries {

    private PersonQueries() {
    }

    public static Statement peopleByFirstName(String firstName) {
        Node person = Cypher.node("Person").named("p");

        return Cypher.match(person)
            .where(
                person.property("firstName")
                    .isEqualTo(Cypher.anonParameter(firstName))
            )
            .returning(person.getRequiredSymbolicName())
            .build();
    }
}
```

Calling from a service:

```java
import java.util.Collection;

Collection<Person> people =
    personRepository.findAll(
        PersonQueries.peopleByFirstName("Helge")
    );
```

Encapsulating the statement in `peopleByFirstName` lets you reuse the query across multiple services or use cases. If business conditions change, you can update one builder method instead of editing scattered Cypher strings.

## 8. Projections with Cypher-DSL

When a repository needs to return a narrower view than the domain entity, you can use overloads accepting `projectionClass`.

Example projection interface:

```java
public interface PersonNames {

    String getFirstName();

    String getLastName();
}
```

Using the statement executor:

```java
import java.util.Collection;

Collection<PersonNames> names =
    personRepository.findAll(
        PersonQueries.peopleByFirstName("Helge"),
        PersonNames.class
    );
```

`PersonNames.class` tells SDN which projection type to instantiate. Projections keep callers coupled only to exposed accessors rather than the entire `Person` entity API.

When designing a statement, return the nodes, relationships, and properties needed to map the result. If a projection requires properties from related nodes or relationship properties, the statement must include the corresponding data. Returning only a root node may not be enough for a projection that needs data from relationship branches.

Projections and statements have distinct responsibilities: the statement determines the graph and data queried; the projection determines the data type the application receives. Do not mistake a projection for a query that automatically restricts all graph branches if the statement still requests those elements.

## 9. Sorting with SortItem

Cypher-DSL represents ordering with `SortItem`. A `Property` can create an ascending or descending sort item:

```java
Node person = Cypher.node("Person").named("p");

var name = person.property("name");
var createdAt = person.property("createdAt");

var statement = Cypher.match(person)
    .returning(person)
    .orderBy(
        name.ascending(),
        createdAt.descending()
    )
    .build();
```

The corresponding query looks like:

```cypher
MATCH (p:Person)
RETURN p
ORDER BY p.name ASC, p.createdAt DESC
```

Ordering is applied in the order of the `SortItem` arguments passed in. In this example, Neo4j sorts by name ascending first, then uses creation time descending as a tie-breaker for records with the same name.

Sort criteria can be encapsulated into shared helpers:

```java
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.SortItem;

public final class PersonSorts {

    private PersonSorts() {
    }

    public static SortItem byNameAscending(Node person) {
        return person.property("name").ascending();
    }

    public static SortItem byCreatedAtDescending(Node person) {
        return person.property("createdAt").descending();
    }
}
```

When using them in a statement, pass the sort items in priority order. When paginating, add a unique key as a secondary sort criterion so results have a more deterministic order.

## 10. Sorting and Pagination with Pageable

With `CypherdslStatementExecutor`, SDN provides an overload accepting a partial statement at the reading/returning stage, a count statement, and a `Pageable`. The executor appends ordering, `SKIP`, and `LIMIT` from `Pageable` to the main query.

Example:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;

Node person = Cypher.node("Person").named("p");

var pageQuery = Cypher.match(person)
    .where(
        person.property("active")
            .isEqualTo(Cypher.literalOf(true))
    )
    .returning(person);

Node countPerson = Cypher.node("Person").named("p");

var countQuery = Cypher.match(countPerson)
    .where(
        countPerson.property("active")
            .isEqualTo(Cypher.literalOf(true))
    )
    .returning(Cypher.count(Cypher.asterisk()))
    .build();

Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by("name").ascending().and(Sort.by("id").ascending())
);

Page<PersonNames> page = personRepository.findAll(
    pageQuery,
    countQuery,
    pageable,
    PersonNames.class
);
```

In this example:

- `pageQuery` contains the `MATCH`, `WHERE`, and `RETURN` parts of the main query.
- `countQuery` counts the set of nodes matching the same condition.
- `Pageable` supplies the page number, page size, and sort order.
- `PersonNames.class` specifies the projection for each element.

The count query needs to reflect the same conditions as the main query so the total element count of `Page` is accurate. If a statement has multiple relationships causing one root node to appear across multiple rows, clearly determine whether you are paginating by row, relationship, or distinct node and adjust both the main query and count query accordingly.

With `CypherdslConditionExecutor`, you can pass `Pageable` directly to `findAll(condition, pageable)` when you want SDN to build the full domain query and append dynamic conditions. With `CypherdslStatementExecutor`, the application controls the statement and provides a separate count query for the paginated overload.

## 11. Static Metamodel to Reduce String-Based Property Names

In basic examples, labels, relationship types, and properties are declared as strings like `"Person"`, `"MEMBER_OF"`, or `"firstName"`. Cypher-DSL still checks the statement's syntactic structure, but cannot know on its own whether a misspelled property actually exists in the graph.

For better compile-time checking of property names, you can use the static metamodel. Cypher-DSL provides an annotation processor for Spring Data Neo4j entities annotated with `@Node` and `@RelationshipProperties`. The processor generates metamodel classes based on entity mappings, allowing queries to reference properties and relationships through the Java model.

The static metamodel is optional. For simple queries, using string names directly remains valid. For large projects with many queries and frequent entity refactoring, the metamodel can reduce typos and improve IDE navigation.

Configure the processor according to the documentation of the Cypher-DSL and SDN versions in use, typically on the annotation processor path rather than packaging the processor as a runtime dependency. Do not manually choose a processor version different from the Cypher-DSL dependency managed by the project.

## 12. Immutable AST and Organizing Helper Functions

Cypher-DSL constructs its AST and intermediate steps immutably. Builder operations return a new step rather than mutating the previous object in place. Therefore, always continue from the return value of a builder call.

Example:

```java
var query = Cypher.match(person)
    .where(condition)
    .returning(person);

var statement = query
    .orderBy(person.property("name").ascending())
    .build();
```

Do not call a builder method and discard its return value if subsequent steps need the updated result. Use intermediate variables or method chaining to clearly express the construction flow.

A maintainable code organization:

| Component | Responsibility |
| --- | --- |
| Pattern factory | Creates node and relationship patterns |
| Condition helper | Builds composable filter conditions |
| Sort helper | Defines shared sort orders |
| Query factory | Combines patterns, conditions, projections, and builds statements |
| Repository | Executes statements or conditions via SDN executors |
| Service | Selects filters per business logic and calls the repository |

Do not turn every Cypher snippet into a tiny helper function if it is used only once and carries no distinct meaning. Extract components when they are reusable, represent clear business rules, or make a long query easier to read.

## 13. Choosing the Right Executor

Spring Data Neo4j provides two Cypher-DSL mixins with different goals:

| Criterion | `CypherdslConditionExecutor` | `CypherdslStatementExecutor` |
| --- | --- | --- |
| Base query | Generated by SDN from the domain entity | Statement built by the application |
| Customizable parts | Conditions and ordering | Patterns, conditions, projections, and ordering |
| Result | Repository domain type | Domain type or projection class |
| Pagination | Overloads accepting `Pageable` | Overloads accepting statement, count query, and `Pageable` |
| Suitable when | Only dynamic filtering on entity mappings is needed | Full control over graph structure or projections is needed |

When using a reactive repository, extend `ReactiveCypherdslConditionExecutor` or `ReactiveCypherdslStatementExecutor` matching the query type. Do not use imperative executors on `ReactiveNeo4jRepository`.

A Cypher-DSL statement can also be passed directly to `Neo4jTemplate` or `ReactiveNeo4jTemplate` in supported SDN versions, if the application needs query control at the template layer instead of the repository layer.

## 14. Common Mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Concatenating strings to build Cypher conditions | Prone to syntax errors and hard to manage inputs | Build `Condition` objects and use parameters |
| Repeating the same condition across multiple queries | Hard to update when business rules change | Extract a helper function returning `Condition` |
| Sharing inappropriate node aliases across patterns | Symbolic names may collide or become unreadable | Create nodes per statement with clear aliases |
| Embedding values directly into Cypher strings | Increases injection risk | Use `Cypher.parameter` or `Cypher.anonParameter` |
| Using `ConditionExecutor` when a custom projection is needed | Executor only returns the domain type | Choose `CypherdslStatementExecutor` |
| Using `StatementExecutor` without returning needed nodes or relationships | SDN lacks data to hydrate the expected result | Return all elements required for mapping/projection |
| Sorting by a property absent from the domain | May produce invalid or unintended queries | Verify properties and consider the static metamodel |
| Paginating across a one-to-many relationship without handling duplicate rows | One root node can occupy multiple positions | Define the pagination unit and write a matching count query |
| Using an imperative mixin in a reactive repository | Mismatched execution model | Use the corresponding reactive executor |
| Ignoring the return value from a builder call | Final statement lacks the newly built step | Continue from the newly returned builder object |

## 15. Self-Check Questions

1. What data structure does Cypher-DSL use to represent queries?
2. What are the roles of `Node`, `Relationship`, `Property`, and `Condition`?
3. Why should conditions be extracted into functions returning `Condition`?
4. How does `Cypher.parameter()` differ from concatenating values directly into the query string?
5. When should you use `CypherdslConditionExecutor`?
6. When do you need `CypherdslStatementExecutor`?
7. What is the purpose of the projection class passed to `findAll(statement, projectionClass)`?
8. How is a `SortItem` created from a property?
9. What components does the paginated overload of `CypherdslStatementExecutor` require?
10. Why is the static metamodel helpful when an entity has many properties and queries?
11. Why must you continue from the return value of each builder step?
12. Which executor should you choose for a reactive repository?

## References

- [Spring Data Neo4j – Repository extensions and Cypher-DSL](https://docs.spring.io/spring-data/neo4j/reference/repositories/sdn-extension.html)
- [CypherdslConditionExecutor API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/support/CypherdslConditionExecutor.html)
- [CypherdslStatementExecutor API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/support/CypherdslStatementExecutor.html)
- [The Neo4j Cypher-DSL Manual](https://neo4j.github.io/cypher-dsl/2025.2.6/)

## Conclusion

Cypher-DSL enables building Neo4j queries from composable and reusable Java components. Extracting node patterns, relationships, properties, conditions, and sort items into helper functions reduces duplication, keeps queries readable, and ensures safe parameter passing.

In Spring Data Neo4j, `CypherdslConditionExecutor` fits when you want to add conditions to SDN-generated domain queries. `CypherdslStatementExecutor` fits when you need control over the entire statement, return projections, or paginate with a count query. Choose the executor based on customization needs, use proper sort items, return sufficient data for mapping, and organize immutable builders in a testable way.
