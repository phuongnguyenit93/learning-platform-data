# Entity Inheritance, Abstract Classes, and Polymorphic Mapping with Labels

In a content management application, books, videos, and podcasts may have distinct attributes while sharing information such as identifier, title, and publication date. If each content type is modeled completely independently, shared attributes and rules get duplicated. If everything is forced into a single class, the entity ends up carrying many fields that only make sense for a few data types.

Java solves this problem with inheritance and abstract classes. Spring Data Neo4j (SDN) maps that model to the graph using multiple labels on the same node. The base class label enables common querying; the concrete class label lets SDN identify which subtype to instantiate when reading data. As a result, a repository or relationship declared with the base class type can still return objects of concrete types such as `Book` or `Video`.

## 1. From Java Model to Neo4j Labels

Suppose the domain has these content types:

- `Content`: abstract base class containing `id`, `title`, and `publishedYear`.
- `Book`: book content adding `isbn` and `pageCount`.
- `Video`: video content adding `durationMinutes` and `resolution`.

In Java, `Book` and `Video` extend `Content`. In Neo4j, each instance is stored as a single node. A `Book` node carries labels `Content` and `Book`; a `Video` node carries labels `Content` and `Video`:

```text
(:Content:Book {title, isbn, pageCount})
(:Content:Video {title, durationMinutes, resolution})
```

This is a single node bearing multiple labels, not two separate connected nodes. Shared properties live on the same node alongside subtype-specific properties. This representation lets you query all content via the `Content` label, or query only books via the `Book` label.

| Java Type | Node Labels | Specific Data |
|---|---|---|
| `Content` (abstract) | Shared label `Content` | `title`, `publishedYear` |
| `Book extends Content` | `Content`, `Book` | `isbn`, `pageCount` |
| `Video extends Content` | `Content`, `Video` | `durationMinutes`, `resolution` |

## 2. Declaring the Abstract Base Class

SDN requires declaring `@Node` separately at each level of the mapped hierarchy. The `@Node` annotation is not automatically inherited from a superclass or interface. To support polymorphic mapping through a base class, that base class must be abstract and annotated with `@Node`.

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Content")
public abstract class Content {
    @Id
    @GeneratedValue
    private Long id;

    private String title;
    private Integer publishedYear;

    protected Content() {
    }

    protected Content(String title, Integer publishedYear) {
        this.title = title;
        this.publishedYear = publishedYear;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public Integer getPublishedYear() {
        return publishedYear;
    }
}
```

`Content` is abstract, so the application cannot instantiate `new Content(...)` directly. The class is still part of the mapping metadata: `@Node("Content")` defines the common label, while inherited fields are used when reading and writing subtypes.

The ID is declared on the base class so subclasses share the identifier mechanism. The example uses `Long` with `@GeneratedValue` to illustrate a Neo4j-managed ID. If your application uses a business key, apply ID and optimistic locking rules appropriate for SDN.

## 3. Declaring Concrete Subclasses

Each concrete class is annotated with `@Node` using its own label. The base class label is used by SDN as an additional label alongside the concrete class label.

```java
import org.springframework.data.neo4j.core.schema.Node;

@Node("Book")
public class Book extends Content {
    private String isbn;
    private Integer pageCount;

    protected Book() {
        super();
    }

    public Book(String title, Integer publishedYear,
                String isbn, Integer pageCount) {
        super(title, publishedYear);
        this.isbn = isbn;
        this.pageCount = pageCount;
    }

    public String getIsbn() {
        return isbn;
    }

    public Integer getPageCount() {
        return pageCount;
    }
}
```

```java
import org.springframework.data.neo4j.core.schema.Node;

@Node("Video")
public class Video extends Content {
    private Integer durationMinutes;
    private String resolution;

    protected Video() {
        super();
    }

    public Video(String title, Integer publishedYear,
                 Integer durationMinutes, String resolution) {
        super(title, publishedYear);
        this.durationMinutes = durationMinutes;
        this.resolution = resolution;
    }

    public Integer getDurationMinutes() {
        return durationMinutes;
    }

    public String getResolution() {
        return resolution;
    }
}
```

The classes above illustrate the three parts of an entity: shared fields in `Content`, specific fields in the subtype, and constructors calling `super(...)` to initialize inherited attributes. A `protected` no-arg constructor allows SDN to instantiate objects when needed; public constructors form the application's data creation API.

When SDN saves a `Book`, the node receives the concrete label `Book` together with the `Content` label from the abstract base. When saving a `Video`, the node receives the `Video` label together with `Content`. Concrete labels must distinguish actual types so SDN knows which Java class to instantiate when reading via `Content`.

In this setup, `Book` or `Video` is the primary label because it is the most specific type; `Content` is an additional label used to group subtypes. This is also why you should choose explicit domain-meaningful labels instead of relying on default Java class names.

## 4. Polymorphic Querying via the Base Class Repository

You can declare a repository whose domain type is the abstract base class:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ContentRepository
        extends Neo4jRepository<Content, Long> {
}
```

This repository operates on the `Content` domain. When saving subtypes, the `save` method still accepts concrete instances:

```java
Book book = contentRepository.save(
    new Book("Graph Databases", 2024, "978-0000000001", 320)
);

Video video = contentRepository.save(
    new Video("Cypher Basics", 2025, 42, "1080p")
);
```

When reading through the base class repository:

```java
List<Content> contents = contentRepository.findAll();

for (Content content : contents) {
    System.out.println(content.getTitle());

    if (content instanceof Book bookItem) {
        System.out.println(bookItem.getIsbn());
    } else if (content instanceof Video videoItem) {
        System.out.println(videoItem.getDurationMinutes());
    }
}
```

SDN uses the labels on each node to determine the concrete class and instantiate the corresponding object. The declared variable type is `Content`, yet the objects inside the list can be `Book` or `Video`. This is polymorphism at the object-mapping layer.

You can also declare a separate repository for a subtype when a use case works exclusively with that type:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface BookRepository extends Neo4jRepository<Book, Long> {
}

public interface VideoRepository extends Neo4jRepository<Video, Long> {
}
```

`BookRepository` queries by the concrete `Book` label; `ContentRepository` uses the base class to work across all mapped content types in the hierarchy.

## 5. Relationships Typed with the Base Class

A major benefit of polymorphic mapping is that another entity can reference the base class without knowing the concrete subtype. For example, a `Shelf` holds multiple types of content:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Shelf")
public class Shelf {
    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @Relationship(type = "CONTAINS")
    private List<Content> items = new ArrayList<>();

    protected Shelf() {
    }

    public Shelf(String name) {
        this.name = name;
    }

    public List<Content> getItems() {
        return items;
    }
}
```

The `items` collection has type `Content`, so it can contain both `Book` and `Video`. When SDN reads `Shelf`, the labels on each target node map it to the right subtype. The application can iterate over `items` and handle each item by its runtime type without declaring two separate relationship collections for each content type.

Corresponding repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ShelfRepository extends Neo4jRepository<Shelf, Long> {
}
```

Example creating a shelf and adding multiple subtypes:

```java
Shelf shelf = new Shelf("Recommended");
shelf.getItems().add(
    new Book("Graph Databases", 2024, "978-0000000001", 320)
);
shelf.getItems().add(
    new Video("Cypher Basics", 2025, 42, "1080p")
);

shelfRepository.save(shelf);
```

This example illustrates saving an aggregate containing different node types. In real applications, clearly decide whether `Shelf` owns the lifecycle of its content items or merely references existing nodes. If `Book` or `Video` is shared across multiple shelves, load the existing node by ID and attach the relationship instead of creating a new instance per shelf.

## 6. Inspecting Labels and Data with Cypher

After saving subtypes through SDN, use Neo4j Browser or Cypher Shell to verify labels:

```cypher
MATCH (c:Content)
RETURN c.title AS title,
       labels(c) AS labels,
       c.publishedYear AS publishedYear
ORDER BY title;
```

The query above retrieves all nodes carrying the `Content` label, including both `Book` and `Video`. Expected label results:

```text
Graph Databases  -> has labels Content and Book
Cypher Basics    -> has labels Content and Video
```

The display order of the label list may vary; what matters is verifying that each node has both the common label and its concrete label.

Find books only:

```cypher
MATCH (b:Book)
RETURN b.title, b.isbn, b.pageCount;
```

Find videos only:

```cypher
MATCH (v:Video)
RETURN v.title, v.durationMinutes, v.resolution;
```

Inspect relationships from a shelf to multiple content types:

```cypher
MATCH (s:Shelf)-[:CONTAINS]->(c:Content)
RETURN s.name AS shelf,
       c.title AS content,
       labels(c) AS contentType
ORDER BY shelf, content;
```

When using manual Cypher queries to create data that SDN will read, you must attach all labels required by the hierarchy. For example:

```cypher
CREATE (:Content:Book {
    title: 'Graph Databases',
    publishedYear: 2024,
    isbn: '978-0000000001',
    pageCount: 320
});
```

A node with only the `Book` label may not be found by queries on the `Content` base class because it lacks the common label. If migrating legacy data to a new hierarchy, you can add the base label idempotently:

```cypher
MATCH (b:Book)
SET b:Content;

MATCH (v:Video)
SET v:Content;
```

Verify existing data and mappings before running a migration in a live environment. Ensure each subtype label maps to an exact concrete class managed by SDN.

## 7. Multi-Level Inheritance

A hierarchy can have more than one abstract class. For example, videos and podcasts are both digital content, whereas print books are physical content:

```java
@Node("Content")
public abstract class Content {
    // ID and most commonly shared properties.
}

@Node("DigitalContent")
public abstract class DigitalContent extends Content {
    // Common properties for digital content.
}

@Node("Video")
public class Video extends DigitalContent {
    // Video-specific properties.
}
```

For a `Video` node, the hierarchy labels can be `Content`, `DigitalContent`, and `Video`. Querying by `Content` returns all content types; querying by `DigitalContent` returns digital content types; querying by `Video` returns only videos.

Every level in the hierarchy must be annotated with `@Node` if it participates in mapping. Choose labels that accurately reflect business groupings and avoid assigning the same concrete label to two different Java classes in the same mapping context.

## 8. Label and Subtype Design Rules

| Rule | Reason |
|---|---|
| Annotate the abstract base with `@Node` | SDN uses the base label as the common label to support polymorphic queries |
| Annotate each concrete class with its own `@Node` | `@Node` is not inherited automatically; subtypes need labels to identify runtime types |
| Use stable concrete labels | Labels are part of the graph schema; renaming a Java class should not accidentally alter the schema |
| Keep a clear subtype label per node | SDN needs to identify the concrete class when instantiating objects |
| Put shared properties on base, specific ones on subtype | Avoids duplicating fields and avoids irrelevant fields across all entity types |
| Use base-typed relationships only when subtypes share the same business role | Keeps relationship models clear and avoids unnecessary type casting |

Important notes:

- `@Node` is not inherited automatically. If you have an intermediate abstract class, annotate it with `@Node` and pick an appropriate label.
- Polymorphic mapping via an abstract base requires the base to be annotated with `@Node`; do not assume an arbitrary concrete superclass will automatically yield polymorphic results.
- When querying by the abstract base's label, a node needs both that common label and a mapped concrete label for SDN to recognize the subtype. Data created outside SDN must follow the same label convention.
- Labels do not replace business validation. If a node has the `Book` label, the application still needs to validate `isbn` or `pageCount` according to domain requirements.
- Do not create a subclass solely to attach an arbitrary label. If a label is metadata that changes independently of the Java type, consider dynamic label mechanisms such as `@DynamicLabels` and understand its write behavior.

## 9. Interfaces and Polymorphism

SDN also supports certain polymorphism scenarios through interfaces. However, an interface cannot declare an identifier field and therefore is not a valid domain type to serve as a repository's generic type. An interface-based model requires a common label convention for the interface and distinct labels for each implementation if there are multiple implementations.

For an entity hierarchy requiring a repository, an inherited ID, shared fields, and clear subtypes, an abstract base class is usually easier to express. Choose an interface when the primary goal is defining a behavioral contract or when the model needs independent implementations; in that case, design labels according to SDN's guidelines for interface mapping.

## 10. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `ContentRepository.findAll()` does not return a subtype | Node lacks the `Content` label or subtype label does not match mapping | Inspect `labels(node)` and migrate labels |
| SDN fails to recognize the concrete class | Subclass is missing `@Node` or subtypes share indistinguishable labels | Add `@Node` to each level and use unique concrete labels |
| Error mapping the abstract base | Base is not annotated with `@Node` or data lacks a matching concrete label | Annotate the abstract base and ensure every node has a registered subtype |
| Shared fields duplicated across multiple classes | Common properties have not been moved to the base class | Move shared fields and logic up to the abstract base |
| Relationship can hold only one content type | Relationship field is declared with a concrete class | Use the abstract base type if business rules permit multiple subtypes |
| Query by subtype returns unexpected data | Concrete label is shared or manually misassigned | Standardize labels and verify data created by external sources |

## 11. Self-Check

1. Why does a `Book` node need both the `Content` and `Book` labels in this hierarchy?
2. Why must `@Node` be declared separately on the abstract base and concrete classes?
3. What object types does polymorphic mapping allow `ContentRepository.findAll()` to return?
4. Why can a relationship declare its target type as `Content` even though the actual target node is `Book` or `Video`?
5. If data created via Cypher has only the `Book` label, what can happen when querying via the `Content` base class?
6. When a hierarchy has an intermediate abstract class `DigitalContent`, what labels should a `Video` node have?
7. When is an interface more suitable than an abstract base class in an SDN domain model?

## References

- [Spring Data Neo4j — Metadata-based Mapping, section “A note on class hierarchies”](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
