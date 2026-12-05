# SpEL and Expression Extensions Supported by SDN

Spring Data Neo4j (SDN) lets you use Spring Expression Language (SpEL) inside custom Cypher queries declared with `@Query`. SpEL helps compute parameter values, insert certain structural elements that Cypher does not allow binding as parameters, generate `ORDER BY` clauses from `Sort` or `Pageable`, and reuse labels declared on an entity.

These expressions extend query authoring capabilities, though each serves a distinct role. Data values such as names, IDs, and dates should still be passed using standard Cypher parameters. Extensions such as `literal`, `allOf`, and `anyOf` handle structural parts of the query; they must be strictly controlled. This article focuses on repository `@Query` in SDN native mapping.

## 1. Distinguishing Cypher Parameters from SpEL

In Cypher, standard parameters take the form `$name`, `$id`, or `$0`. This is the default choice when you only need to substitute data values:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("MATCH (p:Person) WHERE p.name = $name RETURN p")
    Optional<Person> findByName(@Param("name") String name);
}
```

SpEL is placed inside `:#{...}` when an expression needs to be evaluated into a parameter value. For example, normalizing an input string before passing it to Cypher:

```java
@Query("""
    MATCH (p:Person)
    WHERE p.normalizedName = :#{#name.trim().toLowerCase()}
    RETURN p
    """)
Optional<Person> findByNormalizedName(@Param("name") String name);
```

SDN evaluates the expression `#name.trim().toLowerCase()` and passes the result to Neo4j as a parameter. The expression does not turn the value into arbitrary Cypher fragments. This is an important distinction between parameter expressions and literal extensions.

In SpEL:

- `#name` references the method parameter named `name`.
- `#pt1 + #pt2` can combine two parameters into a single value.
- `:#{...}` marks an expression evaluated at a query parameter position.
- Parameter names can be resolved via `-parameters`; otherwise, use `@Param` to declare names explicitly.

Example combining two parameters:

```java
@Query("""
    MATCH (p:Person)
    WHERE p.displayName = :#{#firstName + ' ' + #lastName}
    RETURN p
    """)
Optional<Person> findByFullName(
    @Param("firstName") String firstName,
    @Param("lastName") String lastName
);
```

If an expression simply forwards a bindable input value, use `$parameter` directly when no extra processing is needed. That style is simpler and immediately shows readers where input data enters the query.

## 2. Why Some Positions Require the Literal Extension

Cypher allows parameter binding in value positions, for example:

```cypher
MATCH (p:Person)
WHERE p.name = $name
RETURN p
```

However, structural elements such as labels or relationship types cannot be replaced with standard Cypher parameters. The following is not a valid way to choose a dynamic label:

```cypher
MATCH (n:$label)
RETURN n
```

SDN provides `literal(...)` to insert an evaluated value as a literal in the query string. For example:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("MATCH (n:`:#{literal(#label)}`) RETURN n")
List<BaseNode> findByLabel(@Param("label") String label);
```

In this example, `BaseNode` represents a mapped domain type that nodes bearing the matched label can map to.

If the method receives `label = "ArchivedDocument"`, the generated query takes the form:

```cypher
MATCH (n:`ArchivedDocument`)
RETURN n
```

In the example, backticks are written explicitly in the query string to quote the label; SDN does not add backticks automatically. `literal` still inserts a structural element into the query rather than acting as a data-binding mechanism. Only allow labels predefined by the application:

```java
import java.util.Set;

private static final Set<String> ALLOWED_LABELS =
    Set.of("Person", "Company", "ArchivedDocument");

public List<BaseNode> searchByLabel(String requestedLabel) {
    if (!ALLOWED_LABELS.contains(requestedLabel)) {
        throw new IllegalArgumentException("Unsupported label");
    }
    return repository.findByLabel(requestedLabel);
}
```

Apply the same rule when using `literal` for relationship types. Never take labels, relationship types, or query fragments directly from user-submitted content.

## 3. `allOf` and `anyOf`: Building Label Expressions from Lists

When filtering nodes by multiple labels, SDN provides two list extensions:

- `allOf(...)` joins labels with the `&` operator, meaning the node must have every label in the list.
- `anyOf(...)` joins labels with the `|` operator, meaning the node has at least one label in the list.

Example matching nodes that have all of the `Bike`, `Gravel`, and `Electric` labels:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("MATCH (n:`:#{allOf(#labels)}`) RETURN n")
List<BikeNode> findWithAllLabels(@Param("labels") List<String> labels);
```

The generated label expression corresponds to `Bike&Gravel&Electric`.

If a node only needs to have one of the selected labels:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("MATCH (n:`:#{anyOf(#labels)}`) RETURN n")
List<BikeNode> findWithAnyLabel(@Param("labels") List<String> labels);
```

The generated label expression corresponds to `Bike|Gravel|Electric`.

These extensions are meant for label expressions in Cypher. Validate the input list, restrict allowed labels, and handle empty collections according to the application's API contract. If the list is client-supplied data, never assume every value is a valid label.

## 4. `#{#staticLabels}`: Reusing Entity Labels

An entity can declare a primary label and additional static labels:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node(primaryLabel = "Bike", labels = {"Gravel", "Easy Trail"})
public class BikeNode {

    @Id
    private String id;

    private String name;
}
```

When writing a custom query, instead of repeating all labels, you can use `#{#staticLabels}`:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface BikeRepository extends Neo4jRepository<BikeNode, String> {

    @Query("""
        MATCH (n:#{#staticLabels})
        WHERE n.id = $id
        RETURN n
        """)
    Optional<BikeNode> findByIdUsingStaticLabels(@Param("id") String id);
}
```

SDN replaces the expression with the domain type's static labels, equivalent to:

```cypher
MATCH (n:`Bike`:`Gravel`:`Easy Trail`)
WHERE n.id = $id
RETURN n
```

Note the syntax: `#{#staticLabels}` does not have a colon inside the expression. The `:` before the expression is Cypher's label separator. This is also a query-structure-generating expression, not a data parameter.

`staticLabels` keeps the query tied to entity metadata. When static labels change in the annotation, queries using this expression pick up the new metadata without updating repeated label strings in every method.

## 5. `orderBy(...)`: Using Sort and Pageable in Custom Queries

SDN provides the `orderBy(...)` extension to convert a Spring Data `Sort` or `Pageable` object into a Cypher `ORDER BY` clause. Inside the SpEL context, these objects have fixed names:

- `#sort` is the `Sort` parameter.
- `#pageable` is the `Pageable` parameter.

Example of dynamic sorting via `Sort`:

```java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

@Query("""
    MATCH (p:Person)
    WHERE p.city = $city
    RETURN p
    :#{orderBy(#sort)}
    """)
List<Person> findByCity(
    @Param("city") String city,
    Sort sort
);
}
```

Calling the repository:

```java
List<Person> people = repository.findByCity(
    "Da Nang",
    Sort.by(Sort.Order.asc("name"), Sort.Order.desc("createdAt"))
);
```

SDN generates the `ORDER BY` clause according to the properties and sort directions in `Sort`.

For paginated queries returning `Slice`, you can use `Pageable`:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

@Query("""
    MATCH (p:Person)
    WHERE p.city = $city
    RETURN p
    :#{orderBy(#pageable)}
    SKIP $skip LIMIT $limit
    """)
Slice<Person> findSliceByCity(
    @Param("city") String city,
    Pageable pageable
);
}
```

`Pageable` is always exposed in the SpEL context by SDN under the name `pageable`; `Sort` uses the name `sort`. When a custom query uses `Pageable`, the Cypher statement must include appropriate sorting and limit clauses. For `Slice`, the example above uses `SKIP $skip LIMIT $limit` to apply page offset and size.

Do not concatenate `ORDER BY` strings from user parameters. Use `Sort`/`Pageable`, and only permit sorting by valid properties in your application's API. Verify how SDN maps properties inside `Sort` for your exact project version.

## 6. Property Placeholders `${...}` in Custom Queries

Beyond SpEL, Spring can resolve property placeholders from `Environment` inside `@Query` strings. For example, suppose the application configures:

```properties
app.neo4j.person-status=ACTIVE
```

You can place the placeholder in the query:

```java
@Query("""
    MATCH (p:Person)
    WHERE p.status = '${app.neo4j.person-status:ACTIVE}'
    RETURN p
    """)
List<Person> findConfiguredActivePeople();
```

`${app.neo4j.person-status:ACTIVE}` is replaced with the configured value; `ACTIVE` is the default value if the property is not set. This is query string substitution from Spring configuration, not Cypher parameter binding. Only use it for trusted, environment-stable configuration. For data that varies per call, continue using `$status` or `:#{...}`.

## 7. Choosing the Right Expression for Each Need

| Need | Approach | Example |
| --- | --- | --- |
| Passing data values | Cypher parameter | `$name` |
| Computing a parameter value from method arguments | SpEL parameter expression | `:#{#name.trim()}` |
| Selecting a dynamic label or relationship type | Literal extension | `` `:#{literal(#label)}` `` |
| Node must have all labels in a list | `allOf` list extension | `` `:#{allOf(#labels)}` `` |
| Node has at least one label in a list | `anyOf` list extension | `` `:#{anyOf(#labels)}` `` |
| Using static entity labels | Static labels expression | `:#{#staticLabels}` |
| Sorting from `Sort` | `orderBy(#sort)` | `:#{orderBy(#sort)}` |
| Sorting and pagination from `Pageable` | `orderBy(#pageable)` | `:#{orderBy(#pageable)}` |
| Substituting configuration values into queries | Property placeholder | `${app.neo4j.person-status}` |

A helpful rule of thumb: **Cypher parameters carry data; SpEL computes values or invokes extensions; literal and label expressions generate structural elements; property placeholders read configuration values from Spring Environment.**

## 8. Security and Performance Considerations

**Never evaluate user-supplied SpEL.** SpEL expressions can access properties, methods, and components in the evaluation context. Only use expressions statically declared in annotations or configuration controlled by the development team. Never accept raw `#{...}` strings from requests and feed them into an evaluator.

**Prefer parameter binding for data.** Use `$name`, `$id`, `$status`, or `:#{...}` when values need computation. Avoid concatenating user data into Cypher strings.

**Restrict literal and list extensions with an allow-list.** `literal`, `allOf`, and `anyOf` alter label/type structure in the query. If identifiers need quoting, place backticks explicitly in the query template; SDN does not add them automatically. The application still needs to validate values against permitted labels or relationship types.

**Use static labels when queries are tied to an entity.** `#{#staticLabels}` reduces duplicated label strings and keeps queries synchronized with domain type metadata. Do not use it if the query targets a different schema from the current entity.

**Do not overuse expressions.** Expressions are evaluated during query processing and add complexity and overhead compared to standard parameters. If you only need to pass a value, `$parameter` is easier to read. If a query has many dynamic branches or heavy structural logic, consider a custom repository fragment or Cypher-DSL instead of creating an unmaintainable annotation.

**Test queries after expression substitution.** Verify that label expressions, relationship types, `ORDER BY`, `SKIP`, and `LIMIT` are generated accurately; also test empty inputs, invalid labels, and missing configuration properties.

## 9. Version Scope

The extensions documented by SDN can vary across version lines. SDN 6.2.2 documentation already described SpEL `:#{...}`, `literal`, `orderBy`, and `#{#staticLabels}`. Current stable SDN 8.2.0 documentation also describes the `allOf` and `anyOf` list extensions.

Therefore, before using an extension in a project, check the documentation for the exact version of `spring-data-neo4j` being resolved, especially if the project uses SDN 6.x or 7.x. Do not assume newer extensions exist in every version simply because basic SpEL syntax is supported.

## Conclusion

SpEL in `@Query` lets SDN handle Cypher queries more flexibly: `:#{...}` computes parameter values; `literal(...)` inserts structural elements like labels; `allOf(...)` and `anyOf(...)` construct label expressions from lists; `#{#staticLabels}` pulls static entity labels; `orderBy(...)` integrates `Sort` and `Pageable`; and `${...}` substitutes configuration values from Spring Environment. Choose each extension for its intended position, prefer parameter binding for data, constrain structural components with allow-lists, and check the documentation for your exact SDN version.

## References

- [Spring Data Neo4j 8.2.0 — Custom queries, SpEL, and extensions](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j 6.2.2 — Spring Expression Language in custom queries](https://docs.spring.io/spring-data/neo4j/docs/6.2.2/reference/html/)
- [Spring Data Commons — Value Expressions Fundamentals](https://docs.spring.io/spring-data/commons/reference/value-expressions.html)
