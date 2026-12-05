# Reconciling Java Collections with Actual Relationships

In Spring Data Neo4j (SDN), a collection field such as `Set<Book>` or `List<Enrollment>` is how Java represents relationships mapped from the graph. The collection is not a list-valued property stored as a single block on the node. Neo4j stores each relationship individually, with its own direction, relationship type, and potentially its own properties.

Therefore, the number of elements in a Java collection and the actual number of relationships match only when the data scope is fully loaded, the collection type can accurately represent the relationships, and the mapping does not drop duplicate elements due to `equals`/`hashCode` rules. This lesson shows how to reconcile both sides, choose between `Set` and `List`, handle relationship properties, and avoid updating the graph from an incomplete collection.

## 1. How Do Java Collections Represent Relationships?

Suppose an author writes multiple books. The graph looks like:

~~~text
(Author)-[:WROTE]->(Book)
~~~

An SDN entity can declare a collection of target nodes:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.LinkedHashSet;
import java.util.Set;

@Node("Author")
public class Author {
    @Id
    private String id;

    private String name;

    @Relationship(type = "WROTE", direction = Relationship.Direction.OUTGOING)
    private Set<Book> books = new LinkedHashSet<>();

    // Constructors, getters, and setters are omitted.
}
~~~

`books` is the collection of `Book` nodes connected from the current author via the `WROTE` relationship. SDN uses `@Relationship` metadata to determine the type and direction when reading or writing the entity.

For example, if the graph has three `WROTE` relationships going from the author to three different books, the `books` collection can hold three `Book` entities. However, the collection only reflects the relationships that the read operation brought into the object graph. If the query limits results, loads only part of the relationships, or returns a projection, the collection is not a complete inventory of every relationship in the database.

## 2. Reconciling Element Count with Relationship Count in Neo4j

Do not infer the number of relationships in the database simply by looking at `books.size()` on an arbitrary entity. Inspect the graph directly using Cypher:

~~~cypher
MATCH (author:Author {id: $authorId})-[r:WROTE]->(book:Book)
RETURN count(r) AS relationshipCount,
       count(DISTINCT book) AS distinctBookCount
~~~

The two metrics have different meanings:

- `relationshipCount` counts the actual `WROTE` relationships matching the query pattern.
- `distinctBookCount` counts the distinct book nodes at the target end.

If each author is allowed only one `WROTE` relationship to each book, the two numbers are usually equal. If the graph allows multiple relationships of the same type between the same pair of nodes, `relationshipCount` can be greater than `distinctBookCount`.

You can inspect individual relationships sharing the same target node:

~~~cypher
MATCH (author:Author {id: $authorId})-[r:WROTE]->(book:Book)
RETURN type(r) AS relationshipType,
       properties(r) AS relationshipProperties,
       book.id AS bookId,
       book.title AS title
ORDER BY title
~~~

This query helps detect relationships that share the same target node but have different properties. It also shows that a relationship is a distinct entity in the graph, not merely a node element inside a Java collection.

## 3. Choosing Set or List

`Set<TargetNode>` and `List<TargetNode>` have different Java semantics. Choose the collection based on business rules and the ability to represent relationships, not merely out of programming habit.

| Collection Type | Characteristics | When Appropriate |
| --- | --- | --- |
| `Set<Book>` | Does not retain duplicate elements per `equals`/`hashCode`; makes no order guarantee | A single logical relation to each book and a domain with suitable equality |
| `List<Book>` | Allows multiple equal elements and preserves in-memory order | Need to represent repeated items in the Java collection or process sequentially in the application |
| `Set<RelationshipProperties>` | Each element is an object carrying one relationship's data; still subject to Set equality rules | Relationships have properties and each relationship object has clear identity/equality |
| `List<RelationshipProperties>` | Each element describes one relationship, allowing multiple objects to point to the same target node | Multiple relationships can exist between the same two nodes, or each relationship must be handled individually |

### 3.1. Set can lose the representation of multiple relationships

Neo4j can store multiple relationships of the same type between the same pair of nodes. However, `Set<Book>` only stores Java elements according to `Book`'s equality. If `Book`'s `equals` and `hashCode` are based on ID, two distinct `WROTE` relationships pointing to the same `Book` cannot be represented as two separate elements in `Set<Book>`.

If the business allows multiple contributions from the same author to the same book—for example, a person who both wrote and edited—model each relationship with a relationship properties class containing a field describing the role. The collection then holds relationship objects rather than only target nodes.

### 3.2. List does not create storage order in the graph

`List` preserves order in Java objects, but Neo4j does not automatically assign an order to relationships. Query results also have no guaranteed order without `ORDER BY`. If order is part of the business domain, store a property such as `position` on the relationship or related node and query by that property.

Example:

~~~cypher
MATCH (author:Author {id: $authorId})-[r:WROTE]->(book:Book)
RETURN book, r.position AS position
ORDER BY position
~~~

Do not rely on the incidental element order returned from the database to represent chapter order, member order, or processing sequence.

## 4. Mapping Relationships with Their Own Properties

When each relationship carries data such as role, timestamp, or status, use `@RelationshipProperties`. The collection then contains objects describing each relationship:

~~~java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Contribution {
    @RelationshipId
    private Long id;

    private String role;

    private Integer position;

    @TargetNode
    private Book book;

    // Constructors, getters, and setters are omitted.
}
~~~

The `Author` side can declare:

~~~java
import java.util.ArrayList;
import java.util.List;

@Relationship(type = "CONTRIBUTED_TO", direction = Relationship.Direction.OUTGOING)
private List<Contribution> contributions = new ArrayList<>();
~~~

In this model, `contributions` replaces the `Set<Book> books` field from the earlier example because each element needs to represent a relationship with its own properties.

Each `Contribution` represents a `CONTRIBUTED_TO` relationship, with `book` as the target node and its own properties such as `role` or `position`. Two elements in the list can point to the same `Book` while describing two separate relationships.

`@RelationshipId` is an internal identifier used by SDN to recognize the relationship when mapping and saving. Do not treat this value as a stable business code to expose to other systems or assign it arbitrarily. If the business needs a stable relationship code, add a separate property such as `contributionKey` and define an appropriate uniqueness rule.

If using `Set<Contribution>`, design `equals`/`hashCode` so that two different relationships are not mistakenly merged. With multiple relationships sharing the same target node, `List<Contribution>` usually expresses each relationship's meaning more clearly, though ordering still requires an explicit property and query if storage order matters.

## 5. Adding and Removing Elements in a Collection

With an entity fully loaded across the relationship scope to be updated, you can modify the collection in the domain and save the entity via the repository. Example:

~~~java
public void addBook(Book book) {
    books.add(book);
}

public void removeBook(Book book) {
    books.remove(book);
}
~~~

~~~java
Author author = authorRepository.findById(authorId)
    .orElseThrow();
Book book = bookRepository.findById(bookId)
    .orElseThrow();

author.addBook(book);
authorRepository.save(author);
~~~

When saving the entity, SDN uses the object graph and mapped relationships to synchronize the corresponding data. Therefore, removing an element from the collection can mean deleting the corresponding relationship on save. Ensure the collection accurately reflects the relationship scope the use case intends to keep.

If an entity was read with an empty collection because the relationship was not loaded, that collection does not prove the database has no relationships. Do not use an incomplete object graph as the source to replace all existing relationships. For adding or deleting a single relationship on a large graph, a Cypher statement targeting the exact pair of nodes is usually easier to control than re-saving a broad collection.

Example of adding or removing a specific relationship via repository queries:

~~~java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (author:Author {id: $authorId})
    MATCH (book:Book {id: $bookId})
    MERGE (author)-[:WROTE]->(book)
    """)
void linkBook(@Param("authorId") String authorId,
              @Param("bookId") String bookId);

@Query("""
    MATCH (author:Author {id: $authorId})
          -[r:WROTE]->
          (book:Book {id: $bookId})
    DELETE r
    """)
void unlinkBook(@Param("authorId") String authorId,
                @Param("bookId") String bookId);
~~~

The delete query above deletes every `WROTE` relationship matching that author and book pair. If there are multiple relationships of the same type between the same two nodes and you only want to delete one specific relationship, add identifying criteria such as `contributionKey` or another business attribute.

## 6. A Loaded Collection May Not Be the Entire Graph

SDN maps data based on entity metadata, the query, and the requested relationship depth. A read operation might load the root node plus several relationship levels; a custom query might return only part of the graph. Therefore, an entity's collection must be understood in the context of the read operation that produced it.

Situations prone to producing an incomplete collection:

- Queries with `LIMIT` or filter conditions that reduce the number of relationships returned.
- Queries returning only the root node or part of the needed graph structure.
- Mapping depth that excludes deeper relationship levels.
- The application using a projection or DTO containing only partial relationship information.
- Objects held in memory for a long time after another transaction has added or deleted relationships.

When you need the actual total relationship count, use a count query. When displaying a paginated list, query the relationship or target node list separately with appropriate `ORDER BY`, `SKIP`, and `LIMIT`, instead of loading the entire collection into the entity.

## 7. Investigating Differences Between Collections and the Graph

You can follow a short checklist when discovering that the element count in Java does not match the relationship count in Neo4j:

1. Confirm the right root node by business ID and node label.
2. Verify the right relationship type and query direction.
3. Count relationships with `count(r)` and distinct target nodes with `count(DISTINCT target)`.
4. Check whether the Java collection is a `Set`, `List`, or a collection of relationship properties.
5. Inspect `equals`/`hashCode` on the entity and relationship wrapper if using `Set`.
6. Confirm the query and mapping depth loaded all relationships being compared.
7. Check for unsaved changes, other transactions, and stale object state.

Example Cypher listing relationship counts by type and direction from an author:

~~~cypher
MATCH (author:Author {id: $authorId})-[r]->(target)
RETURN type(r) AS relationshipType,
       count(r) AS relationshipCount,
       count(DISTINCT target) AS targetCount
ORDER BY relationshipType
~~~

This query only summarizes outgoing relationships from the author. If you need incoming relationships, change the pattern to `(author)<-[r]-(source)`. Keep the same label and direction criteria when comparing against Java data.

## 8. Transactions and Concurrent Updates

Modifying a collection in memory does not modify the graph until a write operation executes. Place the read, validation, and save steps inside an appropriate transaction when they require consistency:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuthorService {
    private final AuthorRepository authorRepository;
    private final BookRepository bookRepository;

    public AuthorService(AuthorRepository authorRepository,
                         BookRepository bookRepository) {
        this.authorRepository = authorRepository;
        this.bookRepository = bookRepository;
    }

    @Transactional
    public void addBook(String authorId, String bookId) {
        Author author = authorRepository.findById(authorId)
            .orElseThrow();
        Book book = bookRepository.findById(bookId)
            .orElseThrow();

        author.addBook(book);
        authorRepository.save(author);
    }
}
~~~

Transactions let persistence operations participate in a single unit of work. If multiple requests concurrently update a large collection, consider optimistic locking with `@Version` or using conditional Cypher to handle contention. A transaction does not automatically resolve every logical conflict between two copies of a collection loaded at different times.

## 9. Choosing a Representation by Business Need

| Domain Need | Representation to Consider |
| --- | --- |
| A target node has only one logical relation to the source node | `Set<TargetNode>` with appropriate equality |
| Multiple relationships can exist between the same two nodes | `@RelationshipProperties` collection |
| Relationships carry role, status, date, or order | `@RelationshipProperties` with dedicated properties |
| Business ordering is required | Store `position` or a timestamp and query with `ORDER BY` |
| Pagination or statistics over a large graph are required | Dedicated Cypher returning a projection or aggregated result |
| Updating only one relationship inside a large collection | Cypher targeting the exact node pair and relationship |

## 10. Self-Check Exercises

1. Why is `books.size()` not always equal to the number of `WROTE` relationships in Neo4j?
2. An author has two `WROTE` relationships to the same book. What happens if the entity uses `Set<Book>` and ID-based `equals`/`hashCode`?
3. When should `List<RelationshipProperties>` be used instead of `Set<TargetNode>`?
4. Does Neo4j guarantee relationship order when returning results? What should be done if the business needs ordering?
5. Why should you not save an entity with an incompletely loaded collection to replace all relationships?
6. Write Cypher to count the actual relationships and distinct target nodes for an author.

Upon completing this lesson, you should understand that a Java collection is how SDN represents the slice of relationships mapped onto an entity, know how to reconcile it against the actual graph, and choose a collection suited to the count, properties, and ordering of the relationships. That prevents save operations from accidentally dropping or miscreating relations in Neo4j.
