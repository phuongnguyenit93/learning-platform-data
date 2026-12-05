# Property Arrays and Collections: Element Types and Storage Limits

In Neo4j, node and relationship properties can hold a single value or an array of values of the same type. This allows small value sets such as tag lists, aliases, category codes, or scores to be stored directly on the graph element. However, collection properties have stricter rules than Java collections: elements must belong to a data type supported by Neo4j, and you cannot arbitrarily nest collections or mix multiple data types.

With `SPRING_DATA_NEO4J`, you must distinguish a value collection like `List<String>` from an entity collection like `Set<Author>`. The former can be mapped to a node property; the latter represents relationships connecting nodes. Understanding the difference helps you choose the right storage structure, avoid conversion errors, and prevent putting massive amounts of data into a single property.

## 1. Scalar Properties and Array Properties

A node can store scalar properties such as strings, numbers, booleans, temporal values, or coordinates. When multiple values of the same type are needed, you can store them as a list/array:

```cypher
CREATE (a:Article {
    id: 'article-101',
    title: 'Graph modeling',
    tags: ['neo4j', 'spring-data', 'cypher'],
    scores: [5, 4, 5, 3],
    aliases: ['graph-modeling', 'neo4j-basics']
})
RETURN a;
```

Here:

- `title` is a scalar string property.
- `tags` and `aliases` are lists of strings.
- `scores` is a list of integers.

Neo4j stores a list property as a property value on the node. A list does not create extra nodes or relationships for each element. If each tag needs its own properties, needs to be shared across multiple articles, or needs to connect to other nodes, consider modeling tags as nodes.

Relationships can also hold array properties:

```cypher
MATCH (u:User {id: $userId})
MATCH (p:Product {id: $productId})
MERGE (u)-[r:RATED]->(p)
SET r.reasons = ['quality', 'delivery'],
    r.scoreHistory = [3, 4, 5]
RETURN r;
```

The rules regarding element types and list structure apply to both node and relationship properties.

## 2. Storable Element Types

Neo4j supports the following basic property groups. A list property must contain values compatible with the same supported data type.

| Group | Scalar Value Example | List/Array Example |
|---|---|---|
| String | `'neo4j'` | `['neo4j', 'cypher']` |
| Boolean | `true` | `[true, false, true]` |
| Integer | `42` | `[1, 2, 3]` |
| Floating-point | `4.5` | `[3.5, 4.0, 4.5]` |
| Date and time | `date('2026-11-26')` | `[date('2026-11-26'), date('2026-11-27')]` |
| Timezone-aware or local datetime | `datetime()` / `localdatetime()` | List of values of the same temporal type |
| Duration | `duration('P2D')` | List of duration values |
| Spatial point | `point({longitude: 106.7, latitude: 10.8})` | List of compatible points |
| Byte array | Binary value | `byte[]` in Java is a specialized binary array type |

Neo4j has distinct integer and floating-point types in its property model. In Java, types such as `Integer`, `Long`, `Float`, and `Double` are converted through driver and Spring Data Neo4j mapping. When creating lists, use a uniform element type; do not rely on a Cypher expression being able to compute or cast some values to design a property containing mixed Java types.

Structurally valid example:

```cypher
CREATE (n:Metric {
    counts: [10, 20, 30],
    ratios: [0.25, 0.5, 0.75],
    enabledFlags: [true, false, true]
});
```

Examples unsuitable for storing as a property list:

```cypher
// Mixing strings and numbers in the same list property
CREATE (n:Record {values: ['one', 2, 'three']});

// Nested lists
CREATE (n:Record {matrix: [[1, 2], [3, 4]]});
```

Cypher can create and manipulate lists flexibly in expressions, but not every list valid in memory can be stored as a property. A list property requires elements of the same supported type; nested lists and maps nested inside lists are not native property forms.

## 3. Structural Limits: Lists Are Not Arbitrary Java Collections

A list property has important limitations:

1. **Homogeneous element types:** do not store lists mixing strings, numbers, nodes, maps, or incompatible types.
2. **No `null` elements:** Neo4j does not store `null` as a property value. If a collection element is `null`, remove or transform it before writing.
3. **No nested collections:** lists of lists and multi-level structures are not native properties.
4. **No direct storage of arbitrary Java objects:** a POJO, entity, or map does not automatically become a simple property.
5. **No individual identity for elements:** a string inside `tags` is not a node; it cannot have its own relationships or properties.

`null` at the property level has a special meaning:

```cypher
MATCH (a:Article {id: $articleId})
SET a.summary = null
RETURN a;
```

The statement above removes the `summary` property; Neo4j does not store a `null` value for that property. The same care is needed when passing collections from Java: do not use `null` as an element representing "no data yet". Clearly define the business meaning of an empty collection, a missing property, and a non-existent element.

A list in Cypher can be used temporarily for computation, filtering, or constructing results without storing it on a node. For instance, a list with heterogeneous elements can be useful in a return expression; the limitation arises when trying to write that list as a property.

## 4. Mapping Arrays and Collections in Spring Data Neo4j

Spring Data Neo4j uses metadata and conversions to map Java properties to Neo4j properties. For collections containing scalar values, the element type must be convertible to a Neo4j-supported property type.

Article entity example:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

@Node("Article")
public class Article {

    @Id
    private String id;

    private String title;

    // Scalar value collections: mapped to list properties.
    private List<String> tags = new ArrayList<>();
    private List<Long> scores = new ArrayList<>();
    private String[] aliases;

    // Entity collection: mapped to relationships.
    @Relationship(type = "AUTHORED_BY")
    private Set<Author> authors = new HashSet<>();
}
```

Reading the example in two groups:

- `tags`, `scores`, and `aliases` are collections of scalar values. Spring Data Neo4j converts them into corresponding list/array properties.
- `authors` holds `Author` entities and is annotated with `@Relationship`. Each element corresponds to a target node connected by an `AUTHORED_BY` relationship.

A Java collection does not turn into nodes or relationships simply because it is a `List` or `Set`. The element type and mapping annotations determine its semantics. A `List<String>` is a list of values; a `Set<Author>` with `@Relationship` is a set of related nodes.

### Choosing List, Set, or Array?

Neo4j stores collection properties as ordered lists/arrays and has no separate `Set` property type. Therefore:

- Use `List<T>` when element order is meaningful or display order must be preserved.
- Use an array like `String[]` when the size and data type are simple and fixed in the Java model.
- Use `Set<T>` when you want deduplication at the Java layer; do not treat this as a uniqueness constraint enforced by Neo4j for elements inside the property.
- If the iteration order of a `Set` is undefined, do not use element position as business data.

A list property does not replace a uniqueness constraint on nodes. If each element requires global uniqueness control or needs to be queried independently, consider modeling the elements as nodes and applying appropriate constraints.

## 5. Writing, Reading, and Querying Lists in Cypher

### Writing the Entire List

Pass the collection as a parameter to update the property:

```cypher
MATCH (a:Article {id: $articleId})
SET a.tags = $tags
RETURN a.tags AS tags;
```

In Spring Data Neo4j, the `$tags` parameter is passed from a repository method. The application should validate element types and remove `null` values before calling the repository.

Repository example accepting a `List<String>` parameter:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface ArticleRepository extends Neo4jRepository<Article, String> {

    @Query("""
        MATCH (a:Article {id: $articleId})
        SET a.tags = $tags
        RETURN a
        """)
    Article replaceTags(
        @Param("articleId") String articleId,
        @Param("tags") List<String> tags
    );
}
```

Here, the `List<String>` type expresses the data contract right at the repository API. If business logic needs to accept a more general collection, still normalize and validate elements before sending them to Neo4j.

### Reading Elements by Position

Cypher uses `0`-based indexing:

```cypher
MATCH (a:Article {id: $articleId})
RETURN a.tags[0] AS firstTag,
       a.tags[-1] AS lastTag,
       size(a.tags) AS tagCount;
```

Negative indices can be used to access elements from the end of the list. If the property does not exist or the index is out of bounds, the result may be `null`; handle this case at the application layer.

### Checking Whether an Element Is in a List

```cypher
MATCH (a:Article)
WHERE $tag IN a.tags
RETURN a.id, a.title;
```

The `IN` condition checks membership. If membership queries are a hot access path on a large dataset, measure the execution plan using `EXPLAIN`/`PROFILE`. Do not assume a property index works like a dedicated inverted index for every element in a list.

### Expanding Lists into Rows with UNWIND

`UNWIND` turns each element in a list into a result row:

```cypher
MATCH (a:Article {id: $articleId})
UNWIND a.tags AS tag
RETURN a.id AS articleId, tag
ORDER BY tag;
```

This is a useful way to process individual values, count, or aggregate data. `UNWIND` does not create nodes for elements and does not alter the stored structure of the list property.

### Adding or Removing Values

Appending a tag to a list:

```cypher
MATCH (a:Article {id: $articleId})
SET a.tags = coalesce(a.tags, []) + $tag
RETURN a.tags;
```

Removing a value from a list:

```cypher
MATCH (a:Article {id: $articleId})
SET a.tags = [tag IN a.tags WHERE tag <> $removedTag]
RETURN a.tags;
```

The expressions above construct a new list and reassign the property. They do not mutate an element like an independent node. If you need to record who added a tag, when it was added, or change history, use nodes/relationships or an event model instead of just updating a list.

## 6. Large Collections and Practical Storage Limits

A list property suits a small, bounded set of values that are typically read together with their owning node. Do not use it as storage for an unboundedly growing collection.

Limits to consider:

- **Type and structural limits:** list properties must use compatible elements; arbitrary nested lists, maps, or Java objects are not supported.
- **Value size:** large properties increase storage size, data transferred over the driver, and memory needed for reading/mapping. Exact physical limits depend on the Neo4j version, driver, and deployment environment; do not apply a single maximum number across all systems.
- **Update cost:** modifying a list generally creates a new property value. Adding a single element to a very large list may still require processing and rewriting the entire collection value.
- **Query cost:** returning a node with a large list pulls the entire property into the result if the query returns that node. Use projections or return only needed elements when the full list is unnecessary.
- **Searchability:** list membership queries should be benchmarked on representative data. If frequent per-element filtering, pagination, or joining is needed, a node/relationship model is usually more flexible.

There is no single element-count threshold suitable for every application. Bound collections according to business rules and measure payload size, write latency, read latency, transaction memory, and actual result counts. A list of a few dozen category codes may be appropriate; a continuously accumulating event log generally should not live in a single property.

### When Should a Collection Be Turned into Nodes?

Consider separate nodes when elements in the collection:

1. Have their own IDs, properties, or lifecycles.
2. Need to link to other nodes.
3. Need to be searched, filtered, or paginated independently.
4. Have a large count or grow continuously.
5. Need to store history, creator, timestamp, or status per element.

For example, instead of storing all article views in `viewedAt: [datetime, ...]`, each view can be modeled as a `ViewEvent` node connected to `Article` and `User`. Then you can query by time range, user, paginate, and aggregate without reading the entire history in a single property.

```mermaid
flowchart LR
    U[User] -->|GENERATED| V[ViewEvent\nviewedAt, source]
    V -->|FOR_ARTICLE| A[Article]
```

### Comparing the Two Storage Approaches

| Criterion | Collection Property | Nodes and Relationships |
|---|---|---|
| Suited for | Small, simple values tied to one node | Elements with identity or needing independent management |
| Access | Read together with the owning node | Can MATCH directly by label/ID |
| Querying individual elements | Using list expressions, `IN`, `UNWIND` | Using patterns, filters, indexes, and traversals |
| Extending element attributes | Limited | Easy to add properties to nodes |
| Linking to other entities | No | Yes |
| Unbounded growth | Unsuitable | Easier to paginate and manage per node |

## 7. Custom Data Type Conversion

Neo4j only stores supported property types. If an application has a value object such as `Money`, `Coordinate`, `StatusDetail`, or a custom domain type, that Java object cannot by default be written directly as a native property.

There are three common design approaches:

- **Convert to simple types:** represent enums as strings or numbers, instants as temporal types, complex codes as stable strings.
- **Use custom converters:** configure reading/writing converters to translate the domain type to a Neo4j-supported type and back. Converters must be consistent in both directions.
- **Model as nodes or multiple properties:** choose this when data is structured, needs per-field querying, or relates to other entities.

For example, a monetary value can be stored as two properties `amount` and `currency`, rather than serializing the whole object into a hard-to-query string:

```cypher
CREATE (p:Product {
    id: $productId,
    priceAmount: $amount,
    priceCurrency: $currency
});
```

If you choose a JSON string to store a complex structure, Neo4j treats it as a plain string. Cypher does not automatically treat fields inside JSON as independent properties; filtering or updating individual fields must be handled at the application layer or by changing the storage model.

## 8. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Writing a list is rejected | Elements mix multiple types or contain unsupported types | Normalize the collection to a single Neo4j-supported type before saving |
| Error when collection contains `null` | Neo4j does not store `null` as a list property element | Filter or transform `null` values before writing |
| Attempting to store nested lists | Neo4j's property structure does not support arbitrary nested lists | Flatten data, use an intentional JSON string, or model as nodes |
| `List<Author>` is not saved as expected | Entity collection is not mapped as a relationship | Declare `@Relationship` and specify the target node |
| `Set<String>` returns unexpected order | Neo4j properties are ordered lists; Java Set does not guarantee order | Use `List` if order matters |
| Reading an Article is too slow | Property collection is too large or query returns the full node | Use projections, bound data, or extract the collection into nodes |
| Membership queries are slow | Relying on a list property as an element lookup index | Inspect execution plan; consider node/tag relationships and appropriate indexes |
| Historical data is hard to paginate | Entire history resides in a single list property | Model each event as a separate node |

When investigating issues, check the Java element type, actual values passed to the repository, Neo4j property type, and returned result structure. If a collection grows over time, revisit the data model before merely increasing memory or payload limits at the application layer.

## 9. Self-Check

1. Why can `List<String>` be stored as a property while `List<List<String>>` is not an appropriate native property?
2. What is the element type requirement for a list property in Neo4j?
3. When a Java collection contains `null`, how must it be handled before saving?
4. Why does `Set<String>` not produce a dedicated Set property type in Neo4j?
5. Distinguish `List<String> tags` from `Set<Author> authors` annotated with `@Relationship` in Spring Data Neo4j.
6. When should a large list property be converted into separate nodes and relationships?
7. Why should the query `$tag IN a.tags` be measured on realistic data rather than assuming index-lookup performance?

Collection properties are a concise way to store a small, uniformly typed, size-bounded set of simple values. When elements need identity, relationships, history, or independent querying, switch to nodes and relationships. In Spring Data Neo4j, this decision is expressed directly through Java element types and mapping annotations, so both the graph model and entity model should be designed together.
