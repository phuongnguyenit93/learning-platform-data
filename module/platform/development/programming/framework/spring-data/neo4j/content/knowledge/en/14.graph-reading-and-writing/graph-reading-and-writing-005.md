# Risk of Losing Relationships When Saving a Partially Loaded Entity

In Spring Data Neo4j (SDN), an entity typically represents a node along with relationships declared via the `@Relationship` annotation. When calling `save(entity)`, SDN synchronizes the entity's state with the graph according to the declared mapping. Consequently, a partially loaded entity may lack all the relationships currently existing in Neo4j. If the application modifies a property and saves that object, relationships missing from the object risk being treated as no longer part of the desired state and removed from the graph.

This is a subtle bug because the save operation can succeed, the node still exists, and the modified property is updated properly. Only when querying related nodes does the application discover that previous edges have disappeared. This lesson explains why this occurs, how to tell whether an entity is sufficiently loaded, and how to update safely when you only want to change part of the graph.

## Entities Are State Models, Not Field-Level Patches

Suppose an author can write multiple books. The stored graph contains:

~~~cypher
CREATE (a:Author {id: "A-01", name: "Lan Nguyen"})
CREATE (b1:Book {id: "B-01", title: "Graph Basics"})
CREATE (b2:Book {id: "B-02", title: "Cypher in Practice"})
CREATE (a)-[:WROTE]->(b1)
CREATE (a)-[:WROTE]->(b2);
~~~

The Java model can declare the relationship as follows:

~~~java
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Author")
public class Author {

    @Id
    private String id;

    private String name;

    @Relationship(type = "WROTE")
    private Set<Book> books = new LinkedHashSet<>();

    protected Author() {
    }

    public Author(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Set<Book> getBooks() {
        return books;
    }
}
~~~

The **Book** entity referenced in the collection can be minimally declared as:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Book")
public class Book {

    @Id
    private String id;

    private String title;

    protected Book() {
    }
}
~~~

Suppose a query fetches only the `Author` node without fetching `WROTE` relationships. The resulting Java object may have the author's name while the `books` collection is empty because the field is initialized with a `LinkedHashSet`. This state only reflects the scope of data read; it does not prove the author has no books.

If the application changes the name and calls `save(author)`, SDN may synchronize the empty `books` collection as the desired relationship state. Depending on the mapping and SDN version, existing `WROTE` relationships not present in the collection may be deleted. The outcome can look like this:

**Before save**

~~~text
(Author A-01)
   ├──[:WROTE]──> (Book B-01)
   └──[:WROTE]──> (Book B-02)
~~~

**Partially loaded object in Java**

~~~text
Author {
  id = "A-01",
  name = "Lan Nguyen",
  books = []
}
~~~

**After save and synchronizing an empty relationship collection**

~~~text
(Author A-01)
  name = "Lan N."
  // No WROTE edges remain within the synchronized relationship scope
~~~

The key takeaway is that `save(entity)` should not be understood as a `PATCH` statement updating only the changed fields. For relationships managed by SDN through the entity, the object graph passed to `save` can be treated as the state to synchronize. When the object graph is missing data, the saved state may no longer reflect the full original graph.

## Why Can an Entity Be Partially Loaded?

An entity can be missing relationships for several reasons:

- A repository method or depth configuration only loads a certain number of relationship levels.
- A custom Cypher query returns only the root node without returning relationships or related nodes.
- A projection or read query retrieves only the fields needed for display.
- The application constructs an entity from a request DTO, filling only the ID and a few properties.
- A process reads the graph via `Neo4jClient` and manually maps it into an entity without populating relationships.
- The graph is deep or wide, so the application intentionally limits loaded data to reduce query cost.

For example, the following custom query returns only the `Author` node:

~~~java
import java.util.Optional;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface AuthorRepository extends Neo4jRepository<Author, String> {

    @Query("MATCH (a:Author {id: $id}) RETURN a")
    Optional<Author> findNodeOnly(@Param("id") String id);
}
~~~

The query returns node `a` without the accompanying `WROTE` edges or `Book` nodes. Do not assume SDN will automatically load additional relationships beyond what the custom query returns. Inspect which nodes, paths, and relationships the query returns, and how your project's SDN version maps that result.

Another source is read depth limits. SDN supports controlling relationship depth in eligible repository methods via **@Depth**. Add the following derived query to the **AuthorRepository** interface above to specify depth explicitly:

~~~java
import org.springframework.data.neo4j.repository.query.Depth;

Optional<Author> findOneById(String id, @Depth int depth);
~~~

Choose the depth based on the business operation. If the upcoming save operation needs to modify `WROTE` relationships, load all relationships within the scope that will be synchronized. Deeper loading also has a cost: large graphs can instantiate many nodes and relationships in memory. Do not apply a large depth to every screen or every operation.

## Distinguishing Three States: Populated, Empty, and Unloaded

For a collection-typed relationship field, understand what the Java state means:

| State in Object | Possible Meanings | Risk on Save |
|---|---|---|
| Collection with loaded elements | Relationships that have been read and mapped | Safer for synchronization if the load scope is complete |
| Empty collection | No links exist within the loaded scope, or the application wants to remove all links | May cause existing links belonging to the managed field to be deleted |
| Field is null or unassigned | No data yet, uninitialized, or mapping-dependent meaning | Do not rely on null as a partial-update contract |

An empty collection cannot tell on its own whether it is empty because the database has no relationships or because the query did not load them. A plain Java entity also does not carry reliable metadata indicating which fields were completely loaded.

In particular, initializing a collection with an empty `Set` prevents `NullPointerException` but does not solve the unloaded-data issue. If you use an object constructed from a request and populate only ID and name, the default empty collection can still be interpreted as the relationship state to synchronize on save.

Do not use tricks like setting a field to `null` to skip relationship updates unless that semantics is confirmed by your SDN version's documentation and covered by tests. `Null`, an empty collection, and an unloaded field may be handled differently depending on the mapping mechanism; they do not constitute a stable patch protocol.

## Safe Approaches When Updating Partial Data

Before choosing a write approach, identify which category your operation falls into:

1. Updating only a node property, such as renaming an author.
2. Adding or removing a specific relationship.
3. Replacing the entire set of relationships managed by an entity.
4. Modifying an aggregate consisting of the root node and related nodes that have been fully loaded.

Each category should use the appropriate write mechanism.

### Approach 1: Load the Full Aggregate Before Calling save

If the business operation requires updating the object graph, read the entity together with the relationships to be managed before making edits. Only then modify the object and save within the same transaction.

With **findOneById(String id, @Depth int depth)** added to **AuthorRepository**, the service can read at the appropriate depth and then rename:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuthorService {

    private final AuthorRepository authors;

    public AuthorService(AuthorRepository authors) {
        this.authors = authors;
    }

    @Transactional
    public Author rename(String id, String newName) {
        Author author = authors.findOneById(id, 1)
            .orElseThrow(() -> new IllegalArgumentException("Author not found"));

        author.setName(newName);
        return authors.save(author);
    }
}
~~~

This example assumes the `WROTE` relationship is mapped at the chosen depth and all links to be preserved fall within the loaded scope. Verify the actual query and mapping behavior with an integration test before using this approach in critical business logic. If the graph has many branches or unbounded depth, avoid loading the whole graph just to change a simple property.

### Approach 2: Update Properties with Targeted Cypher

If you only need to change a property, update that exact property with Cypher. This avoids creating an `Author` entity with an empty `books` collection and calling `save`.

You can use `Neo4jClient`:

~~~java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class AuthorWriter {

    private final Neo4jClient neo4jClient;

    public AuthorWriter(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public void rename(String id, String newName) {
        neo4jClient.query("""
            MATCH (a:Author {id: $id})
            SET a.name = $newName
            """)
            .bind(id).to("id")
            .bind(newName).to("newName")
            .run();
    }
}
~~~

The query modifies only the `name` property on the `Author` node with the matching ID. `WROTE` edges are outside the update statement and remain intact. Binding parameters separately avoids Cypher string concatenation and reduces injection risk.

If you need to confirm that the node exists, return a count or use the appropriate execution summary so the service can distinguish missing-node cases. Place the operation in a transaction with related business updates if atomicity is required.

### Approach 3: Add or Delete a Specific Relationship with Cypher

When you only want to add a `WROTE` link, `MATCH` both endpoints and `MERGE` the relationship:

~~~cypher
MATCH (a:Author {id: $authorId})
MATCH (b:Book {id: $bookId})
MERGE (a)-[:WROTE]->(b);
~~~

`MERGE` makes adding the link idempotent for this relationship pattern: if a matching edge already exists, no duplicate edge is created.

To delete a specific link between an author and a book:

~~~cypher
MATCH (a:Author {id: $authorId})-[r:WROTE]->(b:Book {id: $bookId})
DELETE r;
~~~

This statement deletes only the matched relationship between the two specified nodes; the `Author` node, `Book` node, and other relationships are untouched. If the model allows multiple `WROTE` relationships with different meanings between the same two nodes, add conditions on relationship properties or keys to delete only the intended business edge.

If the relationship carries properties such as role, start date, or origin, define the `MERGE` pattern and edge-identification conditions clearly. Do not collapse distinct relationships into a single edge merely because both nodes share endpoints.

### Approach 4: Use DTOs or Projections for Read-Only Flows

If a screen only needs an author's ID and name, there is no need to load the full entity. Return a DTO or projection to make clear this is read-only data:

~~~java
public record AuthorSummary(String id, String name) {
}
~~~

A repository query can return the needed fields:

~~~java
import java.util.List;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface AuthorReadRepository extends Neo4jRepository<Author, String> {

    @Query("""
        MATCH (a:Author)
        WHERE a.name CONTAINS $keyword
        RETURN a.id AS id, a.name AS name
        ORDER BY a.name
        """)
    List<AuthorSummary> searchSummary(@Param("keyword") String keyword);
}
~~~

Projections limit the read data and reduce the risk of accidentally passing an entity missing relationships into `save`. Read DTOs should not be converted back into entities simply by copying the ID and received fields. If the user submits an update request, the service should reload the appropriate state or execute a targeted update command.

## Safe Workflow for Entity Graphs

A simple workflow helps prevent lost links:

1. **Determine the scope of change.** Are you changing only a property, modifying one edge, or updating the entire aggregate?
2. **Check the data source.** Which repository, which query, and what depth loaded the entity? Are any relationship fields unloaded?
3. **Choose the write mechanism.** Use `save` when the object graph fully represents the managed state; use targeted Cypher when updating only a part.
4. **Set transaction boundaries.** Group changes that must succeed or roll back together into one transaction.
5. **Verify relationships after writing.** Re-query the edge count or list of related nodes that should remain intact.
6. **Test partial-loading scenarios.** Deliberately load an entity at low depth, update a property, and verify that relationships outside the loaded scope remain intact.

A verification query for an author's books:

~~~cypher
MATCH (a:Author {id: $authorId})-[:WROTE]->(b:Book)
RETURN b.id AS bookId, b.title AS title
ORDER BY b.title;
~~~

If the operation only changed the author's name, the set of `bookId` values before and after must match. If the operation added or removed a book, only the corresponding link should change.

## Transactions Do Not Automatically Restore Omitted Relationships

`@Transactional` guarantees that statements within the transaction commit or roll back together based on execution outcome. It does not know that the application wanted to keep a relationship missing from the Java object. If `save` synchronizes an empty collection and the transaction commits successfully, deleting those relationships is a valid outcome according to the object state submitted.

Thus, transactions solve atomicity, while completeness of read data is the responsibility of the application flow. When multiple requests modify a graph concurrently, update conflicts must also be considered. One request loads the relationship list, another adds a new edge, and then the first request saves the stale collection—overwriting the newly added change. Using a transaction does not automatically prevent every lost update.

Measures to consider:

- Perform relationship changes via targeted Cypher so unrelated edges are not overwritten.
- Restrict where a relationship type may be modified and centralize rules in the service layer.
- Use optimistic locking or concurrency mechanisms appropriate to your model and SDN/Neo4j version when concurrent updates must be detected.
- Design idempotent operations and verify state after writing.
- Avoid holding entity graphs in memory for long periods and saving them after underlying data may have changed.

## Testing the Risk of Lost Relationships

An integration test should simulate the exact failure mode: the database has two relationships, the application loads only the root node, modifies a property, and saves. Then assert the remaining relationship count. Tests must run against your project's actual SDN version, Neo4j version, and mappings, because synchronization details depend on how queries and relationship fields are mapped.

A test for a Cypher property update can verify that existing links remain intact:

~~~java
@Test
void renamingAuthorKeepsExistingBooks() {
    // Arrange: save Author A-01 and two Books, creating two WROTE edges.
    // Act: call authorWriter.rename("A-01", "Lan N.").
    // Assert: name has changed and exactly two Books remain connected to Author.
}
~~~

This is a test outline; setup and assertions should use your project's repositories, fixtures, or Testcontainers. Do not assert only that the name changed, because that misses the most critical failure. Assert both the count and the IDs of the related nodes.

You can verify with Cypher in the test:

~~~cypher
MATCH (a:Author {id: "A-01"})
OPTIONAL MATCH (a)-[:WROTE]->(b:Book)
RETURN a.name AS authorName,
       collect(b.id) AS bookIds;
~~~

The expected result is the new name and both original book IDs. When deleting a specific relationship, the test should confirm that edge is gone while all other edges remain.

## Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using an entity with only the root node loaded and calling save | Relationships absent from the object may be deleted during synchronization | Load the full required relationship scope or use targeted Cypher updates |
| Creating a new entity with only ID and a few properties and calling save | Default empty collections may be interpreted as having no remaining links | Do not use partial entities as patch payloads |
| Assuming an empty collection means the database has no relationships | May delete edges that were never read | Distinguish empty from not loaded |
| Returning only the root node in a custom query while expecting full relationships | Returned entity lacks related data | Return the needed graph or use a DTO for read-only flows |
| Loading the entire graph just to change one property | Wastes queries and memory and increases risk of overwriting other state | Update the property via targeted Cypher |
| Using save to add a single edge | May synchronize the whole collection and affect other edges | Use MERGE for the edge being added |
| Treating transactions as a lost-update prevention mechanism | Concurrent changes can still be overwritten by stale state | Use targeted updates and a concurrency strategy |
| Not verifying relationships after writing | Lost-link bugs are hard to spot | Check related node IDs and edge counts in integration tests |

## Practice Exercises

Build an `Author` and `Book` model with a `WROTE` relationship:

1. Create an author with ID `A-01` and two books `B-01`, `B-02`.
2. Create two `WROTE` relationships from the author to the two books.
3. Write a custom query returning only the `Author` node and observe the state of the `books` collection in the mapped entity.
4. Try renaming and saving the partially loaded entity against a test database; observe whether relationships are affected under your SDN version's mapping.
5. Write a rename operation using `Neo4jClient` that updates only the `name` property.
6. Write an operation to add a book using `MERGE` and remove an edge using a targeted `DELETE` on that specific relationship.
7. Write an integration test verifying that renaming preserves `B-01` and `B-02`.
8. Write another test where the entity is loaded with full relationships before saving, and explain why the load scope must match the synchronization scope.

When using Spring Data Neo4j, treat the saved entity as the graph state the application intends to synchronize within the mapping scope. Before calling `save`, confirm that relationships to be preserved are completely loaded. If you only want to modify part of the data, use DTOs for reading and targeted Cypher for writing to avoid losing links that the Java object never received.
