# Limitations with Nested Conditions, Collections, and Relationship Queries

Query by Example (QBE) helps generate queries from a sample object (*probe*) without writing Cypher for simple conditions. However, a probe is not a complete descriptor for every graph expression. When conditions traverse deeply across multiple relationships, inspect elements inside collections, or require complex `AND`/`OR` logic grouping, QBE has clear limitations that must be understood.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer via node entities, relationships, repositories, and Cypher. The examples use `Person`, `Movie`, the list property `genres`, and the `ACTED_IN` relationship to distinguish nested properties, collections stored on a node, and collections of linked nodes in the graph.

## 1. What Does QBE Express?

QBE has four main components:

- **Probe:** the sample object containing the values to use as criteria.
- **ExampleMatcher:** defines how matching works, null handling, ignored properties, and per-property configuration.
- **Example:** combines the probe with the matcher to create a search request.
- **Fluent query:** lets you add sort, limit, projection, page, or slice during execution.

With an SDN repository, you can use `findAll(Example)` or `findBy(Example, queryFunction)` when the repository supports `QueryByExampleExecutor`.

Simple example:

```java
Person probe = new Person();
probe.setName("Keanu Reeves");

Example<Person> example = Example.of(probe);
List<Person> people = personRepository.findAll(example);
```

Here, the probe has one property set, `name`; other reference properties remain `null` and are ignored by default. QBE generates conditions based on the probe's values and the store's default rules.

## 2. Default Rules Affecting Probes

By default, QBE only includes properties that have values in the condition. `null` properties are usually ignored. Primitive types like `int`, `long`, or `boolean` always have default values (`0`, `false`), so they may accidentally become conditions if not explicitly ignored.

| Value in probe | Typical default behavior |
|---|---|
| `name = "Keanu"` | Includes name matching condition in the query |
| `born = null` with `Integer` | Ignores `born` property |
| `born = 1964` | Exact numeric match |
| `active = false` with `boolean` | Primitive value is still treated as a condition |
| `tags = null` | Ignores `tags` property |

For optional search fields, use wrappers such as `Integer`, `Long`, or `Boolean` instead of primitives so you can represent the "do not filter on this field" state. If an entity has fields that do not belong to the search criteria, such as ID or relationship collections, exclude them with `withIgnorePaths(...)`.

Example:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
    .withIgnorePaths("id", "actedIn");

Example<Person> example = Example.of(probe, matcher);
```

This keeps the probe focused on the scalar properties being searched, avoiding accidentally pulling IDs or relationships into the condition.

## 3. Nested Properties and Nested Logic Conditions Are Two Different Things

QBE documentation allows configuring a matcher by property path, such as `address.city`, if the model and store support that property path. This means you can specify how a child property is matched.

```java
ExampleMatcher matcher = ExampleMatcher.matching()
    .withMatcher("address.city", match -> match.startsWith().ignoreCase());
```

However, being able to specify a matcher for a property path does not mean QBE supports all nested condition structures. QBE does not provide a general builder for logic expressions such as:

```text
name = 'Keanu'
OR (born = 1964 AND status = 'ACTIVE')
```

`matching()` combines declared conditions with AND; `matchingAny()` combines conditions with OR at the same level. QBE does not directly express arbitrary parenthesized groups such as `(A OR B) AND (C OR D)`, or a subgroup `A OR (B AND C)`.

Therefore, distinguish between:

- **Property path:** a path to a mapped property, such as `address.city`, when supported.
- **Logic grouping:** combining multiple predicates with arbitrary parentheses, AND, and OR. This is where QBE is limited.

In SDN, a `@Relationship` field pointing to another node is a graph relationship. Do not assume it is equivalent to a nested value object like `address.city`; queries traversing relationships should be tested separately and are usually best expressed with Cypher when explicit control is needed.

## 4. matching() and matchingAny() Cannot Create Arbitrary Parenthesized Groups

`ExampleMatcher.matching()` is the default mode: populated properties in the probe must all match together. Example:

```java
Person probe = new Person();
probe.setName("Keanu Reeves");
probe.setBorn(1964);

Example<Person> example = Example.of(
    probe,
    ExampleMatcher.matching()
);
```

Roughly equivalent meaning:

```cypher
MATCH (p:Person)
WHERE p.name = 'Keanu Reeves'
  AND p.born = 1964
RETURN p;
```

`matchingAny()` requires matching at least one of the conditions present in the probe:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAny();
Example<Person> example = Example.of(probe, matcher);
```

Roughly equivalent meaning:

```cypher
MATCH (p:Person)
WHERE p.name = 'Keanu Reeves'
   OR p.born = 1964
RETURN p;
```

You cannot use a single probe to accurately express `name = ? OR (born = ? AND status = ?)` because the matcher only picks a single overall combination mode for the conditions and does not allow defining independent subgroups.

When business requirements involve nested logic groups, switch to `@Query` with explicit Cypher or build dynamic queries with `Neo4jClient`.

## 5. Collection Properties on a Node Differ from Relationship Collections

In the Neo4j model, distinguish between two kinds of collections:

1. **Collection property:** an array property on a node, such as `genres: ["Sci-Fi", "Action"]` or `tags: ["award-winning", "classic"]`.
2. **Relationship collection:** a list of nodes linked via relationships, such as `Person.actedIn` holding multiple `Movie` instances via `ACTED_IN`.

These two kinds of collections have different storage semantics. QBE is not a general-purpose tool for expressing arbitrary element checks, quantifiers, or traversals over collections.

| Case | Example | Question to express |
|---|---|---|
| Scalar property | `Movie.title` | Does the title equal or contain a string? |
| Collection property | `Movie.genres` | Does the list equal the sample or contain an element? |
| Relationship collection | `Person.actedIn` | Is the person linked to which movies? |
| Relationship properties | `ACTED_IN.roles` | Does the edge have specific roles? |

QBE can fit simple property conditions. When you need to ask "does the collection contain element X?", "is there at least one relationship satisfying a condition?", or "do all elements satisfy a condition?", Cypher expresses it more clearly and avoids confusing exact matching with membership checks.

## 6. Collection Properties: Do Not Confuse Whole-Collection Matching with Element Containment

Suppose `Movie` has a list property `genres`:

```java
@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;
    private List<String> genres;
}
```

A probe with `genres = List.of("Sci-Fi")` should not be assumed by default to mean "find all movies containing genre Sci-Fi". Those are two different requirements:

- **Collection matching:** comparing the collection value according to the mapping capabilities and store rules.
- **Membership check:** finding nodes where an element inside the collection equals the target value.

To find movies containing a genre, Cypher expresses it directly:

```cypher
MATCH (m:Movie)
WHERE $genre IN m.genres
RETURN m
ORDER BY m.title;
```

To require a movie to have both genres:

```cypher
MATCH (m:Movie)
WHERE 'Sci-Fi' IN m.genres
  AND 'Action' IN m.genres
RETURN m;
```

To require at least one of the two genres:

```cypher
MATCH (m:Movie)
WHERE 'Sci-Fi' IN m.genres
   OR 'Action' IN m.genres
RETURN m;
```

The `IN`, AND, and OR operations above clearly show collection semantics. If you need exact whole-property matching on a collection using QBE, verify your SDN version's behavior and the specific property type; do not use it in place of a membership query.

## 7. Relationship Collections: A Probe Is Not a General Traversal Query

Consider a `Person` entity with many acted-in movies:

```java
@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;
    private Integer born;

    @Relationship(type = "ACTED_IN", direction = Direction.OUTGOING)
    private List<Movie> actedIn = new ArrayList<>();
}
```

`actedIn` is not a string array property on the `Person` node; it represents relationships to `Movie` nodes. When creating a probe:

```java
Person probe = new Person();
probe.setName("Keanu Reeves");
```

QBE fits searching by scalar properties like `name` and `born`. If you want to express "Person who acted in a Movie whose title contains Matrix", that is a traversal condition across `ACTED_IN`, not a simple scalar match on the root node.

When the probe only searches by person information, ignore the relationship collection:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
    .withIgnorePaths("id", "actedIn");

Example<Person> example = Example.of(probe, matcher);
List<Person> people = personRepository.findAll(example);
```

Do not put a sample `Movie` into `actedIn` and assume QBE will automatically generate a `(:Person)-[:ACTED_IN]->(:Movie)` pattern with arbitrary conditions on the target node. The general QBE contract does not provide a graph traversal, cardinality, and quantifier builder for relationship collections.

## 8. Querying Relationships with Cypher When Precision Is Needed

If the requirement is to find people who acted in a movie whose title contains an input string, write the pattern explicitly:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE toLower(m.title) CONTAINS toLower($titlePart)
RETURN DISTINCT p
ORDER BY p.name;
```

`DISTINCT p` is important because one person can match multiple movies and appear on multiple intermediate rows. The query returns each person once.

You can declare it in the repository:

```java
public interface PersonRepository extends Neo4jRepository<Person, Long> {

    @Query("""
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        WHERE toLower(m.title) CONTAINS toLower($titlePart)
        RETURN DISTINCT p
        ORDER BY p.name
        """)
    List<Person> findActorsForMovieTitle(String titlePart);
}
```

This is a dedicated query for relationships. If the `Person` entity needs to materialize additional relationships, check the returned data and SDN mapping requirements; custom queries must return a structure matching the result type declared by the repository.

## 9. Combining Multiple Dynamic Conditions on Nodes and Relationships

A search screen may have optional fields: person name, birth year, movie title, and role. This condition is more complex than a simple QBE probe because it spans multiple data sources and may need `EXISTS` logic.

Example Cypher with optional parameters:

```cypher
MATCH (p:Person)
WHERE ($namePart IS NULL
       OR toLower(p.name) CONTAINS toLower($namePart))
  AND ($born IS NULL OR p.born = $born)
  AND ($moviePart IS NULL OR EXISTS {
      MATCH (p)-[credit:ACTED_IN]->(m:Movie)
      WHERE toLower(m.title) CONTAINS toLower($moviePart)
  })
  AND ($role IS NULL OR EXISTS {
      MATCH (p)-[credit:ACTED_IN]->(:Movie)
      WHERE $role IN credit.roles
  })
RETURN p
ORDER BY p.name, p.personId;
```

The query above:

- Skips the name condition if `namePart` is `null`.
- Skips the birth year condition if `born` is `null`.
- Uses `EXISTS` to check whether there is at least one `ACTED_IN` relationship leading to a matching movie.
- Uses a second `EXISTS` to check whether there is at least one credit containing the target role.
- Returns each `Person` node once because each root node appears only once from `MATCH (p:Person)`; relationships are checked inside `EXISTS`.

This example illustrates how to express dynamic conditions in Cypher; in a real repository, declare the corresponding parameters and validate input values in the service. If `credit.roles` can be `null`, the expression `$role IN credit.roles` does not match when the property has no value.

## 10. Nested Property Path Cases

QBE and `ExampleMatcher` can accept a property path such as `address.city` to configure how a child property is matched in a model with corresponding mapping:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
    .withMatcher("address.city", match -> match.contains().ignoreCase());
```

This does not mean every nested object or every graph relationship is automatically supported. You need to determine what kind of property `address` is mapped as by SDN in the Java model:

- If it is a property structure supported by the mapping, the property path may work depending on the version and data type.
- If `address` is a linked node via `@Relationship`, the condition `address.city` actually requires traversing a relationship.
- If multiple relationship steps, multiple branches, or conditions on edge properties are needed, use explicit Cypher.

Do not look at `address.city` syntax in ExampleMatcher and conclude that QBE supports every nested graph query.

## 11. When Does QBE Fit, and When Should You Switch to Cypher?

| Requirement | QBE | Cypher / @Query |
|---|---|---|
| Find `Person` by exact name | Suitable | Usable, though usually unnecessary |
| Search strings starting with/ending with/containing | Suitable if supported by matcher and store | Use when explicit function and collation control is needed |
| Combine scalar properties with AND | Suitable | Usable |
| Combine scalar properties with same-level OR | `matchingAny()` | Usable |
| Expression `(A OR B) AND C` | Not directly expressible | Suitable |
| Check if an element is inside an array property | No general membership operator via probe | Suitable with `IN` |
| Search across `ACTED_IN` to `Movie` | Should not rely on probe collections | Suitable with `MATCH` or `EXISTS` |
| Check relationship properties | Not a simple QBE use case | Suitable with relationship variables in Cypher |
| Multi-step traversals and aggregations | Not suitable | Suitable |

A practical rule: use QBE when conditions are primarily simple properties of the root entity and the combination is same-level AND/OR. Use Cypher when the question starts talking about "at least one", "all", "none", "on which relationship", or parenthesized condition groups.

## 12. Controlling QBE with the Fluent API

After creating an `Example`, the fluent API lets you sort, limit, paginate, or project results:

```java
Example<Person> example = Example.of(
    probe,
    ExampleMatcher.matching()
        .withIgnorePaths("id", "actedIn")
        .withMatcher("name", match -> match.contains().ignoreCase())
);

Page<PersonSummary> page = personRepository.findBy(
    example,
    query -> query
        .as(PersonSummary.class)
        .page(PageRequest.of(0, 20, Sort.by("name").ascending()))
);
```

The fluent API helps shape QBE results, but does not extend predicate expressiveness. `page`, `sortBy`, `limit`, `as`, and `project` control how results are fetched/returned; they do not turn QBE into a general-purpose Cypher query builder for nested groups or graph traversals.

## 13. Common Errors

| Error | Consequence | Resolution |
|---|---|---|
| Using primitives for optional search fields | Default values like `0` or `false` become conditions | Use wrappers or explicitly ignore the path |
| Forgetting to ignore ID or relationship collections | Probe accidentally constrains unwanted properties | Use `withIgnorePaths(...)` |
| Treating `matchingAny()` as arbitrary OR grouping | Cannot build parenthesized logic expressions | Use Cypher for complex condition groups |
| Using `address.city` assuming all relationships are traversed | Confusing property paths with graph traversals | Check mapping; use `MATCH` if it is a relationship |
| Putting `List<String>` in a probe to search for one element | May become whole-collection matching instead of membership | Use Cypher `$value IN n.listProperty` |
| Putting `List<Movie>` in a probe to find related movies | Expecting traversal/any/all semantics not guaranteed by QBE | Use `EXISTS { MATCH ... }` |
| Omitting `DISTINCT` when matching across relationships | A root entity can appear multiple times | Use `RETURN DISTINCT root` or `EXISTS` |
| Using QBE for relationship property conditions | Cannot clearly express edge properties and edge direction | Use a Cypher pattern with a relationship variable |
| Assuming the fluent API overcomes predicate limits | Query remains limited to QBE expressions | Switch to `@Query` or `Neo4jClient` |

## 14. Checklist Before Choosing QBE

- Determine whether conditions lie on root node properties or on related nodes/relationships.
- Use wrappers for optional filters; avoid primitives with unwanted default values.
- Determine same-level AND or OR; if parenthesized grouping is needed, switch to Cypher.
- Distinguish nested property paths from traversals across `@Relationship`.
- Distinguish array-style collection properties from relationship collections.
- Do not assume QBE has contains-element, any/all, or relationship-existence operators.
- Ignore ID and relationship fields from the probe if they are not search criteria.
- Verify string matcher behavior per SDN version and store.
- Use `DISTINCT` or `EXISTS` when graph queries risk duplicating root nodes.
- Test with entities having no relationships, empty/null collections, and multiple matching relationships.

## 15. Practice Exercise

1. Create a `Person` probe with only `name`; find people using `Example.of(probe)`.
2. Add `born` of type `Integer`, use `matching()`, and explain why results must satisfy both name and birth year.
3. Use `matchingAny()` and compare it with `matching()`.
4. Add an `actedIn` field of type `List<Movie>`; use `withIgnorePaths("actedIn")` to search only by person properties.
5. Create `Movie.genres` of type `List<String>`; write Cypher to find movies containing a genre using the `IN` operator.
6. Write a query finding `Person` nodes with at least one `ACTED_IN` relationship to a movie whose title contains an input string using `EXISTS`.
7. Write the expression `(name CONTAINS ? OR born = ?) AND status = 'ACTIVE'`; explain why QBE cannot describe this parenthesized group with a single matcher.
8. Rewrite the requirement above using `@Query` and named parameters.
9. Compare `RETURN p` with `RETURN DISTINCT p` when a person acts in multiple movies.
10. Use the Fluent API to paginate a scalar Example and identify which part of the query is controlled by the fluent API.

Upon completion, you should be able to distinguish nested properties from nested logic groups, collection properties from relationship collections, and scalar conditions from graph traversals. QBE helps quickly build simple queries from probes; when business logic requires checking elements inside collections or conditions on relationships, Cypher lets you precisely describe the nodes, edges, directions, and logic needed.

## References

- [Spring Data Neo4j — Query by Example](https://docs.spring.io/spring-data/neo4j/reference/query-by-example.html)
- [Spring Data Neo4j — Custom queries and relationships](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Commons — Query by Example](https://docs.spring.io/spring-data/commons/reference/repositories/query-by-example.html)
