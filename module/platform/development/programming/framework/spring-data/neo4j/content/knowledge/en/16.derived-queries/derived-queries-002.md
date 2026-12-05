# Querying by Direct Properties and Relationship Paths

Spring Data Neo4j lets you declare queries in a repository using method names. Instead of writing Cypher yourself for every filter, you name the method after entity properties and the conditions to apply. Spring Data parses that name, inspects the property path in the Java model, and generates the corresponding Cypher query.

A query can filter directly on a node's property, such as finding books by title. It can also traverse mapped relationships to filter on a property of a related node, such as finding books by author name. This keeps repositories concise and readable when query conditions closely follow the entity model. When you need arbitrary graph paths, complex relationship property filtering, or custom aggregations, use `@Query` with explicit Cypher.

## 1. How do derived queries work?

A derived query is a query inferred from a repository method name. The method name has two main parts:

- **Subject:** specifies the operation type and result, typically starting with `find`, `read`, `get`, `query`, `exists`, `count`, `delete`, or `remove`.
- **Predicate:** starts after the `By` keyword, describing the properties to filter and the operators combining conditions.

Example:

```java
List<Book> findByTitle(String title);
```

`find` is the subject; `ByTitle` indicates filtering on the `title` property. The argument passed into the parameter is bound to the query condition. Conceptually, the query finds `Book` nodes whose `title` equals the supplied value.

Some common subject forms:

| Subject | Meaning | Common result types |
|---|---|---|
| `find…By` | Find matching records | `Optional<T>`, `T`, `List<T>` |
| `exists…By` | Check if a matching record exists | `boolean` |
| `count…By` | Count matching records | `long` or an appropriate numeric type |
| `delete…By` / `remove…By` | Delete matching records | `void` or deleted count, depending on declaration and store support |

The first `By` acts as the boundary between the subject and the predicate. Words like `Distinct`, `Top`, or `First` can further constrain results in the subject. Exact capabilities depend on the Spring Data Neo4j version and supported query types.

## 2. Declaring the example model

We use two nodes, `Book` and `Author`. In this example, a book has one primary author. The relationship goes from `Book` to `Author` with type `WRITTEN_BY`.

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Author")
public class Author {
    @Id
    @GeneratedValue
    private Long id;

    private String name;

    protected Author() {
    }

    public Author(String name) {
        this.name = name;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Book")
public class Book {
    @Id
    @GeneratedValue
    private Long id;

    private String title;
    private Integer publishedYear;

    @Relationship(
        type = "WRITTEN_BY",
        direction = Relationship.Direction.OUTGOING
    )
    private Author author;

    protected Book() {
    }

    public Book(String title, Integer publishedYear, Author author) {
        this.title = title;
        this.publishedYear = publishedYear;
        this.author = author;
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public Integer getPublishedYear() { return publishedYear; }
    public Author getAuthor() { return author; }
}
```

The example classes can be placed in two separate Java files. `Book.author` is a property in the Java model annotated with `@Relationship`; `Author.name` is a property of the target node. When parsing a derived query, Spring Data relies on these Java property names. The relationship name in Neo4j (`WRITTEN_BY`) does not need to appear in the repository method name.

Corresponding model in Neo4j:

```text
(:Book {title, publishedYear})-[:WRITTEN_BY]->(:Author {name})
```

## 3. Querying by direct node properties

The repository declares methods to find books by direct properties of `Book`:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface BookRepository extends Neo4jRepository<Book, Long> {

    Optional<Book> findByTitle(String title);

    List<Book> findByPublishedYear(Integer publishedYear);

    List<Book> findByPublishedYearGreaterThanEqual(Integer year);

    List<Book> findByTitleContaining(String text);
}
```

Meaning of each method:

- `findByTitle`: equality check on the `title` property.
- `findByPublishedYear`: equality check on `publishedYear`.
- `findByPublishedYearGreaterThanEqual`: retrieves books with a publication year greater than or equal to the parameter.
- `findByTitleContaining`: finds titles containing the supplied string, if this operator is supported by the version/store in use.

Parameters are bound in the order the conditions appear in the method name. Parameter types should be compatible with the property types in the entity. If a method returns `Optional<Book>`, use it only when business rules guarantee at most one result; if multiple books can share a title, use `List<Book>` or an appropriate collection type.

Note on reserved names: `findById`, `existsById`, and `deleteById` are inherited from the base repository. They always operate on the property annotated with `@Id`, even if the entity has another property also named `id`. If you need to query a non-identifier `id` property, use a different descriptive name to avoid colliding with the signature, such as `findBookById`.

## 4. Traversing relationships to filter related node properties

Suppose you need to find all books written by an author with a given name. `Book` does not have an `authorName` property; it has an `author` property, and `author` has a `name` property.

The repository can declare:

```java
List<Book> findByAuthorName(String authorName);
```

Spring Data parses `AuthorName` into the property path:

```text
Book.author.name
```

This is property traversal through a mapped relationship. Conceptually, the query corresponds to the following Cypher pattern:

```cypher
MATCH (b:Book)-[:WRITTEN_BY]->(a:Author)
WHERE a.name = $authorName
RETURN b;
```

The actual Cypher generated by SDN may include map projections and metadata for entity mapping; the snippet above only illustrates the condition and path in the graph.

Example combining conditions on the root node and the related node:

```java
List<Book> findByAuthorNameAndPublishedYearGreaterThanEqual(
    String authorName,
    Integer year
);
```

This method filters on `Author.name` and `Book.publishedYear`. The first parameter binds to `author.name`, and the second binds to `publishedYear`.

Multi-level paths can be expressed if the Java model has the corresponding properties. For example, if `Author` has an `address` relationship to `Address`, you can declare a property path like `authorAddressCity` to traverse `Book.author.address.city`. Use this approach only when every segment is modeled and mapped in the domain model.

## 5. Using underscores to define path boundaries

Spring Data parses property names using camel case. The parser typically tries to match a whole property name first, and only then tries splitting it into smaller segments. This can cause ambiguity if an entity has both a direct property and a nested property with similar names.

For example, if `Book` has both properties:

```java
private String authorName;
private Author author;
```

Then `findByAuthorName(...)` may be interpreted as the direct property `Book.authorName`, rather than the path `Book.author.name`. To specify the split point explicitly, use an underscore:

```java
List<Book> findByAuthor_Name(String authorName);
```

This name forces the parser to traverse `author` and then `name`. The underscore is a reserved character for separating property paths; name Java fields in camel case and avoid underscores in regular property names.

| Method name | Target path |
|---|---|
| `findByTitle` | `Book.title` |
| `findByAuthorName` | Usually parsed as `Book.author.name` if there is no conflicting direct property |
| `findByAuthor_Name` | Explicit: `Book.author.name` |
| `findByAuthorAddressCity` | Can resolve to `Book.author.address.city` if those properties exist |

When a method name is hard to read or potentially ambiguous, use `_` to clarify boundaries instead of relying on parser heuristics.

## 6. Combining multiple conditions

Conditions can be joined with `And` and `Or`. For example:

```java
List<Book> findByAuthorNameAndPublishedYearGreaterThanEqual(
    String authorName,
    Integer year
);

List<Book> findByTitleOrPublishedYear(
    String title,
    Integer year
);
```

`And` requires both conditions to be satisfied; `Or` allows either condition to be satisfied. Order the method name to match the parameter order so readers can easily verify which condition receives which value.

When a boolean expression has multiple branches and requires explicit grouping, the method name can become hard to understand. Do not try to encode a long logical expression into a single method name. Using `@Query` and writing Cypher with `WHERE`, parentheses, and named parameters is much easier to maintain.

## 7. Common operators

Spring Data provides many keywords for predicates. Common keywords include equality, greater than/less than, ranges, string starts-with/ends-with/contains, `In`, `IsNull`, `IsNotNull`, `True`, `False`, `And`, `Or`, and `OrderBy` sorting. However, the exact supported list depends on the datastore and Spring Data Neo4j version; check the documentation for your version before designing repository APIs.

Naming examples:

| Keyword | Example method | Meaning |
|---|---|---|
| Equality | `findByTitle(String title)` | `title` equals parameter value |
| Greater than | `findByPublishedYearGreaterThan(Integer year)` | Year is greater than parameter |
| Greater than or equal | `findByPublishedYearGreaterThanEqual(Integer year)` | Year is greater than or equal to parameter |
| Less than | `findByPublishedYearLessThan(Integer year)` | Year is less than parameter |
| In set | `findByPublishedYearIn(Collection<Integer> years)` | Year belongs to the value set |
| Starts with | `findByTitleStartingWith(String prefix)` | Title starts with the string |
| Contains string | `findByTitleContaining(String text)` | Title contains the string |
| Not null | `findByTitleIsNotNull()` | Property has a value |
| Static sorting | `findByAuthorNameOrderByPublishedYearDesc(String name)` | Filter by author, sort by year descending |

Do not assume every Spring Data Commons keyword is supported in every SDN version. If a keyword is unsupported, the repository may fail at startup or the query may not have the intended semantics. Check the reference documentation and integration-test against your actual dependency version.

## 8. Sorting, limiting, and return types

You can request a fixed ordering in the method name:

```java
List<Book> findByAuthorNameOrderByPublishedYearDesc(String authorName);
```

Or accept `Sort` to choose ordering at call time:

```java
import org.springframework.data.domain.Sort;

List<Book> findByAuthorName(String authorName, Sort sort);
```

Invocation example:

```java
List<Book> books = bookRepository.findByAuthorName(
    "Nguyen Van An",
    Sort.by(Sort.Direction.DESC, "publishedYear")
);
```

If you need to limit the number of results, you can use subjects such as `findTop5By...` or `findFirstBy...` when supported:

```java
List<Book> findTop5ByAuthorNameOrderByPublishedYearDesc(String authorName);
```

Choose the return type based on cardinality:

- `Optional<Book>`: expects zero or at most one result.
- `Book`: expects one result; you need to define how missing results are handled.
- `List<Book>` or `Set<Book>`: may return multiple results.
- `boolean` for `exists…By` and a numeric type for `count…By`.

If results can be large, use pagination or appropriate limits rather than always loading everything. Return type and pagination parameter support should be confirmed for the SDN version you use.

For queries filtering by a property on a related node, consider indexing frequently queried properties. For example, if you frequently search books by author name:

```cypher
CREATE INDEX author_name_index IF NOT EXISTS
FOR (a:Author) ON (a.name);
```

An index does not guarantee every query will use it; the decision depends on the execution plan and condition selectivity. Use `EXPLAIN` to inspect the plan, or `PROFILE` to run the query and measure operators/DB hits. Inspect the Cypher generated by SDN in logs or with appropriate observability tools before optimizing.

## 9. Notes on optional relationships and property paths

Derived queries follow property paths declared in the domain model. With `Book.author`, if a book node has no relationship to an author, the `author.name` path has no target node to satisfy the author name condition; that record is not returned by a query filtering on `author.name`.

Property names in the method must match the entity's Java field names, not Neo4j labels or relationship names. For example:

```java
@Relationship(type = "WRITTEN_BY", direction = Relationship.Direction.OUTGOING)
private Author author;
```

Here the property path uses `author`, even though the relationship in the database is named `WRITTEN_BY`. If you rename the Java field from `author` to `primaryAuthor`, the derived query method name must also be updated to match the new property.

Property paths are suitable for mapped relationships and clearly structured path segments. They are not a syntax for expressing arbitrary Cypher traversals. You cannot simply name a method to request a variable-length path, find a shortest path, or filter across arbitrary graph branches.

## 10. When should you switch to @Query?

Derived queries are useful when query conditions are simple, stable, and clearly expressible through property paths. Use explicit Cypher when you need to:

- Traverse variable-length paths or multiple relationship types.
- Filter on relationship properties or on node/relationship combinations that are hard to express with property paths.
- Use `collect`, `count(DISTINCT ...)`, aggregations, subqueries, or Neo4j-specific Cypher expressions.
- Explicitly control `MATCH`, relationship direction, `OPTIONAL MATCH`, `WITH`, and `RETURN`.
- Return projections or result structures that do not map directly to the root entity.

For example, finding books and returning the author's name alongside their book count using Cypher:

```java
public interface AuthorBookSummary {
    String getAuthorName();
    Long getBookCount();
}
```

```java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (a:Author)<-[:WRITTEN_BY]-(b:Book)
    WHERE a.name = $authorName
    RETURN a.name AS authorName,
           count(b) AS bookCount
    """)
List<AuthorBookSummary> summarizeBooksByAuthor(
    @Param("authorName") String authorName
);
```

This is an aggregation query returning a projection, which is more appropriate than a derived query returning full `Book` entities. Parameters are bound via `$authorName`; do not concatenate input strings directly into Cypher.

## 11. Common errors and fixes

| Symptom | Possible cause | How to handle |
|---|---|---|
| Repository fails on startup | Method name points to a non-existent property or invalid path | Match each segment against fields in the entity and target entity |
| Query does not traverse the relationship as expected | Relationship type name used instead of Java property name | Use the field annotated with `@Relationship`, e.g., `author` |
| `findByAuthorName` picks the wrong property | Direct property `authorName` causes ambiguity | Use `findByAuthor_Name` to make the path explicit |
| Empty results even though root node exists | Node lacks the relationship or target node lacks the filtered property | Inspect relationships and properties with Cypher |
| Method name is too long and hard to read | Too many conditions or nested paths | Move the query to `@Query` and name it after the business use case |
| Too many results are loaded | Using unbounded `List` on large datasets | Use `Top`/`First`, `Sort`, pagination, or projections where appropriate |
| Cannot query a property on a relationship | Confusing target node properties with relationship model properties | Verify the mapping; use `@Query` if explicit Cypher conditions are needed |

## 12. Process for designing derived queries

When adding a repository method, proceed in order:

1. Identify the root entity managed by the repository.
2. Identify the direct properties or relationship segments to traverse.
3. Match the path against Java fields and mapping annotations.
4. Choose keywords matching the conditions and confirm SDN supports them.
5. Choose the return type according to the expected result count.
6. If the path might be ambiguous, use `_` to explicitly mark property boundaries.
7. Verify the query with integration tests using data with and without relationships.
8. Switch to `@Query` if the method name becomes overly complex or cannot express the desired graph traversal.

## 13. Self-check

1. In `findByTitle`, which part is the subject and which part is the predicate?
2. If `Book` has an `author` property pointing to `Author`, what property path does `findByAuthorName` represent?
3. Why is `findByAuthor_Name` useful when an entity has both `authorName` and `author.name`?
4. Does a derived query method name use Java field names or Neo4j relationship type names?
5. When should you use `Optional<Book>` vs `List<Book>`?
6. Why are derived queries unsuitable for variable-length Cypher paths or multi-branch aggregations?
7. If a repository does not return books that have no author, which nodes and relationships would you inspect in Neo4j?

## References

- [Spring Data Neo4j — Defining Query Methods](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html)
- [Spring Data Neo4j — Repository Query Keywords](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-keywords-reference.html)
- [Spring Data Neo4j — Custom Queries](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
