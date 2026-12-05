# Collecting Nodes and Relationships with COLLECT

In Cypher, `collect()` gathers values from multiple result rows into a list. For a Neo4j graph, the collected values can be properties, nodes, relationships, paths, or maps constructed by the query. This is a useful way to produce an aggregated result for a root node, such as an author profile together with a list of written books and received awards.

When using Spring Data Neo4j (SDN), note that `collect()` changes the shape of the result: instead of one row per relationship, the query can return a single row containing lists. If you need to map that list to a DTO or a custom read structure, `Neo4jClient` lets you convert each element in the record. If you want SDN to map an entity graph, return the exact nodes and relationships that the mapping expects; do not assume every list column produced by `collect()` will automatically become an `@Relationship` property on an entity.

## 1. collect() Aggregates Data by Group

Suppose an author wrote multiple books:

~~~text
(Author)-[:WROTE]->(Book)
~~~

Basic query:

~~~cypher
MATCH (author:Author)-[:WROTE]->(book:Book)
RETURN author.id AS authorId,
       collect(book.title) AS bookTitles
~~~

Cypher returns one row per `authorId`, where `bookTitles` is the list of book titles for that author. Expressions outside aggregate functions, such as `author.id`, become grouping keys. If the query returns only `collect(book.title)` with no other regular expressions, all matching rows are gathered into a single list.

`collect(expression)` ignores `null` values. If there are no values to collect in an aggregation group, the resulting list is empty. This behavior is helpful when you want to return an empty list instead of a null element.

## 2. Collecting Nodes and Relationships Separately

You can collect target nodes and relationships into two separate lists:

~~~cypher
MATCH (author:Author {id: $authorId})-[written:WROTE]->(book:Book)
RETURN author,
       collect(book) AS books,
       collect(written) AS writingRelationships
~~~

In the result:

- `author` is the root node.
- `books` is the list of `Book` nodes at the target end.
- `writingRelationships` is the list of `WROTE` relationships, including properties on the relationships if present.

If multiple relationships of the same type can exist between the same pair of nodes, `collect(book)` may include the same node multiple times because each row is produced by a relationship. When you only need each node once, use `collect(DISTINCT book)`. For relationships, use `DISTINCT` only when you want to remove duplicate relationships by graph identity; two distinct relationships with identical properties are still two separate relationships.

Example:

~~~cypher
MATCH (author:Author {id: $authorId})-[written:WROTE]->(book:Book)
RETURN collect(DISTINCT book) AS distinctBooks,
       collect(written) AS allWritingRelationships
~~~

This query clearly distinguishes two concepts: the number of distinct book nodes and the actual number of writing relationships. They are not necessarily equal.

## 3. Collecting Paths When Preserving Traversal Structure

If you need to preserve the sequence of nodes and relationships in order along a traversal, you can collect paths:

~~~cypher
MATCH path = (author:Author {id: $authorId})-[:WROTE]->(book:Book)
RETURN collect(path) AS writingPaths
~~~

Each element in `writingPaths` is a path containing nodes and relationships in sequence. Paths are useful when the result must preserve the structure of the traversal rather than just separate lists of nodes or relationships.

Paths can contain more data than a summary DTO needs. If the UI only requires book IDs and titles, return `collect({id: book.id, title: book.title})` or an equivalent projection instead of collecting full paths.

## 4. Collecting Maps to Build a DTO for a Use Case

A common pattern is collecting maps that contain only the required fields. For example, an author profile needs a list of books along with each role from the relationship:

~~~cypher
MATCH (author:Author {id: $authorId})-[written:WROTE]->(book:Book)
RETURN author.id AS authorId,
       author.name AS authorName,
       collect({
           bookId: book.id,
           title: book.title,
           role: written.role
       }) AS works
~~~

Each element of `works` is a map constructed in the query result. The map does not become a nested property on the `Author` node; it is simply the return structure of the Cypher query.

You can use `Neo4jClient` to map this list of maps into a strongly typed DTO:

~~~java
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jClient;

public record WorkView(String bookId, String title, String role) {}

public record AuthorWorksView(
    String authorId,
    String authorName,
    List<WorkView> works
) {}

public class AuthorReadService {
    private final Neo4jClient neo4jClient;

    public AuthorReadService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Optional<AuthorWorksView> findWorks(String authorId) {
        return neo4jClient.query("""
                MATCH (author:Author {id: $authorId})-[written:WROTE]->(book:Book)
                RETURN author.id AS authorId,
                       author.name AS authorName,
                       collect({
                           bookId: book.id,
                           title: book.title,
                           role: written.role
                       }) AS works
                """)
            .bind(authorId).to("authorId")
            .fetchAs(AuthorWorksView.class)
            .mappedBy((typeSystem, record) -> new AuthorWorksView(
                record.get("authorId").asString(),
                record.get("authorName").asString(),
                record.get("works").asList(value -> new WorkView(
                    value.get("bookId").asString(),
                    value.get("title").asString(),
                    value.get("role").asString()
                ))
            ))
            .one();
    }
}
~~~

`asList(...)` converts each element of the Cypher list into a `WorkView`. The aliases in `RETURN` must match the fields read by the mapper. This example assumes `authorId`, `authorName`, `bookId`, `title`, and `role` always have values; if any property can be absent, check for null before calling `asString()` or `asLong()`.

If you need multiple authors, you can adjust the query to return multiple rows and use `.all()` instead of `.one()`, while changing the return type to `List<AuthorWorksView>`. If an author has no books and you still want a profile with an empty `works` list, design the query to preserve the root node.

## 5. Using OPTIONAL MATCH to Keep a Root Node Without Relationships

With a regular `MATCH`, an author without any `WROTE` relationships will not appear in the result. If you want to return the author profile with an empty book list, use `OPTIONAL MATCH`:

~~~cypher
MATCH (author:Author {id: $authorId})
OPTIONAL MATCH (author)-[written:WROTE]->(book:Book)
RETURN author.id AS authorId,
       author.name AS authorName,
       collect({
           bookId: book.id,
           title: book.title
       }) AS books
~~~

`OPTIONAL MATCH` keeps the author row and sets `written` and `book` to null when no relationship exists. `collect()` skips null expressions, but a map literal whose fields are null is still a non-null map. Therefore, the example above can produce a list containing one map where both `bookId` and `title` are null.

To avoid that dummy element, filter inside the collected expression or filter the list after collecting. A clear way is:

~~~cypher
MATCH (author:Author {id: $authorId})
OPTIONAL MATCH (author)-[written:WROTE]->(book:Book)
WITH author,
     [item IN collect(CASE
         WHEN book IS NOT NULL THEN {
             bookId: book.id,
             title: book.title,
             role: written.role
         }
     END) WHERE item IS NOT NULL] AS works
RETURN author.id AS authorId,
       author.name AS authorName,
       works
~~~

`CASE` returns null when there is no book; `collect()` ignores null, so `works` is an empty list. This approach ensures a consistent result shape even when the root node has no relationships.

## 6. Avoiding Cross Multiplication When Collecting Multiple Relationship Types

A common mistake is matching multiple relationship branches in the same `MATCH`. For example, an author has three books and two awards:

~~~cypher
MATCH (author:Author {id: $authorId})-[:WROTE]->(book:Book)
MATCH (author)-[:WON]->(award:Award)
RETURN collect(book) AS books,
       collect(award) AS awards
~~~

Matching both branches simultaneously produces up to six rows (3 books × 2 awards). As a result, `books` may repeat each book twice and `awards` may repeat each award three times. `collect(DISTINCT ...)` can eliminate duplicates if you only need distinct nodes, but it does not solve every case when parallel relationships carry their own meaning.

Splitting each branch into a subquery lets each list be aggregated independently:

~~~cypher
MATCH (author:Author {id: $authorId})
CALL {
    WITH author
    MATCH (author)-[written:WROTE]->(book:Book)
    RETURN collect({
        bookId: book.id,
        title: book.title,
        role: written.role
    }) AS works
}
CALL {
    WITH author
    MATCH (author)-[:WON]->(award:Award)
    RETURN collect({
        awardId: award.id,
        name: award.name
    }) AS awards
}
RETURN author.id AS authorId,
       author.name AS authorName,
       works,
       awards
~~~

Each subquery aggregates one branch and returns one row for the author. Thus, `works` and `awards` do not cross-multiply each other. The subqueries using `MATCH` inside still return an empty list when there are no matches because the aggregation has no grouping key; if a subquery also returns non-aggregated expressions, review the grouping so you do not drop the author row.

## 7. Sorting Elements Before Collecting

The order of a collected list should be clearly defined. If ordering has business meaning, sort rows before the `collect()` step:

~~~cypher
MATCH (author:Author {id: $authorId})-[written:WROTE]->(book:Book)
WITH author, book, written
ORDER BY written.position, book.title
WITH author,
     collect({
         bookId: book.id,
         title: book.title,
         position: written.position
     }) AS works
RETURN author.id AS authorId, works
~~~

`ORDER BY` on `WITH` sorts the input rows for the next aggregation step. As a result, the list is collected in order of position and then title. Do not rely on arbitrary Neo4j result ordering if the list must remain deterministic across runs.

If `position` can collide, add a stable tie-breaker such as `book.id` so the order is deterministic.

## 8. Collecting Nodes and Relationships via Neo4jClient

When you need to preserve the raw graph elements rather than turning them into scalar maps, you can use `Neo4jClient` and read each list element using Neo4j Driver types:

~~~java
import java.util.List;
import java.util.Optional;

import org.neo4j.driver.types.Node;
import org.neo4j.driver.types.Relationship;
import org.springframework.data.neo4j.core.Neo4jClient;

public record AuthorGraphParts(
    List<Node> books,
    List<Relationship> writingRelationships
) {}

public Optional<AuthorGraphParts> loadGraphParts(String authorId) {
    return neo4jClient.query("""
            MATCH (author:Author {id: $authorId})-[written:WROTE]->(book:Book)
            RETURN collect(DISTINCT book) AS books,
                   collect(written) AS writingRelationships
            """)
        .bind(authorId).to("authorId")
        .fetchAs(AuthorGraphParts.class)
        .mappedBy((typeSystem, record) -> new AuthorGraphParts(
            record.get("books").asList(value -> value.asNode()),
            record.get("writingRelationships").asList(value -> value.asRelationship())
        ))
        .one();
}
~~~

This snippet returns Driver graph types (`Node`, `Relationship`), not SDN entities `Book` or `Author`. It is well suited for adapter layers or analysis tools that need direct access to graph data. If the business service needs domain objects, map the required properties into a DTO or use SDN's mapping mechanism with a compatible result shape.

## 9. When Should You Avoid collect()?

`collect()` gathers every element of each group into memory to build a list. For nodes with tens of thousands of relationships, a large list can increase memory usage, query latency, and response size.

Consider the following:

- Use `count()` if you only need the count.
- Use `collect(DISTINCT ...)` when you genuinely need unique values.
- Filter nodes and relationships before collecting.
- Limit the number of rows before aggregation if the use case only needs top-N, and specify an explicit `ORDER BY`.
- Paginate large lists with a separate query instead of returning the entire collection inside one profile.
- Split relationship branches using subqueries to avoid cross multiplication and duplicate data.

Example returning only the five newest books by publication year:

~~~cypher
MATCH (author:Author {id: $authorId})-[:WROTE]->(book:Book)
WITH book
ORDER BY book.publishedYear DESC, book.id
LIMIT 5
RETURN collect({
    id: book.id,
    title: book.title,
    publishedYear: book.publishedYear
}) AS latestBooks
~~~

This list is the top five according to the sort criteria, not all of the author's books. Do not use it as the complete state for synchronizing an entity's relationship collection.

## 10. Self-Check Exercises

1. How do `collect(book)` and `collect(book.title)` differ in data type and purpose?
2. Why can `collect(DISTINCT book)` have fewer elements than `collect(book)`?
3. When using `OPTIONAL MATCH`, why can `collect({id: book.id})` produce a map containing nulls instead of an empty list?
4. How can two relationship branches in the same `MATCH` cross-multiply results?
5. How can you preserve element ordering in a collected list?
6. When should you use `Neo4jClient` to map lists of nodes/relationships to a DTO instead of trying to map them directly to an entity?

After completing this lesson, you should know how to collect nodes, relationships, paths, or maps using `collect()`, understand grouping and null/duplicate handling, and choose the right result mapping approach for SDN. This helps produce clean aggregated graph results while keeping data size and query cost under control.
