# Why Does a Flexible Graph Still Need a Schema and Constraints?

Neo4j is often described as a flexible or schemaless graph database. One node can have different properties from another node with the same label; a relationship can carry its own properties; an application can add new labels or relationship types without having to alter table structures the way a relational database requires.

However, **flexibility does not mean no data rules are needed**. A real-world system still needs to define which nodes represent which entity types, which properties serve as business identifiers, which values are required, which relationships must remain consistent, and which queries must run efficiently as the graph grows. Schemas, constraints, and indexes address those different needs.

In Spring Data Neo4j (SDN), entity mapping describes how Java objects correspond to nodes and relationships. The Neo4j database still needs constraints to protect integrity and indexes to find data efficiently. Modern SDN does not automatically create indexes or constraints solely from entity annotations; schema objects must be managed with Cypher and a controlled migration workflow.

After this lesson, you will be able to:

- Distinguish the flexible schema of a property graph from application domain conventions.
- Explain the distinct roles of entity mapping, constraints, and indexes.
- Choose uniqueness, existence, type, or key constraints for each data rule.
- Create and verify indexes tailored to query patterns.
- Understand why SDN mapping annotations do not replace Neo4j's schema.
- Manage constraints and indexes through migrations, inspect existing data, and monitor index states.

## 1. What Does a Flexible Graph Mean?

Neo4j stores data as nodes, relationships, and properties:

~~~mermaid
flowchart LR
    P["(:Person)"] -->|"[:PLACED {at, channel}]"| O["(:Order)"]
    O -->|"[:CONTAINS {quantity, unitPrice}]"| I["(:Product)"]
    P --- N["name, email, city"]
    O --- D["orderCode, placedAt"]
    I --- S["sku, title, price"]
~~~

Some characteristics of the property graph model:

- A node can have one or more labels.
- A relationship has a type and direction; it connects two nodes and can carry properties.
- Properties are not required to appear on every node with the same label.
- Two nodes with the same label can have different sets of properties.
- The graph can be extended with new labels, relationship types, or properties without declaring a fixed set of columns in advance.

For example, two `Person` nodes can hold this data:

~~~cypher
CREATE
    (:Person {
        personCode: 'P-100',
        name: 'An',
        email: 'an@example.com'
    }),
    (:Person {
        personCode: 'P-200',
        name: 'Binh',
        city: 'Da Nang',
        phone: '0900000000'
    })
~~~

Neo4j allows both nodes to share the `Person` label even though the first node has no `city` and the second node has no `email`. This flexibility is useful when data arrives from multiple sources or when the domain model evolves over time.

However, if `personCode` is a business identifier, two `Person` nodes must not be allowed to have the same code. If the application always needs an email address to send notifications, missing emails must also be prevented. That is when constraints become necessary.

## 2. Four Layers of Rules That Are Often Confused

| Layer | Question to answer | Example |
|---|---|---|
| Domain model | What entity types and relationships does the application have? | Person, Order, Product, PLACED, CONTAINS |
| SDN entity mapping | How are Java objects mapped to nodes/relationships? | `@Node`, `@Relationship`, `@Property`, `@Id` |
| Neo4j constraints | What data is allowed to exist? | `Person.personCode` must be unique |
| Neo4j indexes | Which access paths are needed to find data? | Index on `Person.personCode` or `Product.sku` |

These layers complement one another. `@Node("Person")` tells SDN which label to map; it does not require every `Person` node to have an `email`. `@Id` identifies the persistence identity of an entity; it does not create a uniqueness constraint on a business code such as `personCode`.

A typical design includes:

- A Java model describing the properties and relationships the application uses.
- Constraints protecting critical rules right at the database level, even when data is written by Cypher, import jobs, or other applications.
- Indexes helping Cypher locate candidates faster when queries match.

## 3. Why Are Schemas and Constraints Still Needed?

### Protecting Identity and Preventing Duplicate Data

Suppose `personCode` is a person's unique code. If you only check in Java before creating a node, two concurrent requests can still both read that it does not exist yet and both create a node. A uniqueness constraint enforced at the database level prevents two transactions from writing the same value.

### Ensuring Required Data

An `Order` node needs `orderCode` and `createdAt` so other business operations can reference it. If a property is missing, an error might only surface later in a downstream query or report. An existence constraint catches the issue as soon as the data is written.

### Keeping Data Types Consistent

The `price` property is expected to be numeric. If one import pipeline accidentally writes the string `"100"` while another writes the number `100`, comparisons, calculations, and query planning can produce unpredictable results. A property type constraint can restrict the allowed data type.

### Creating a Contract Across Multiple Writers

A graph may be written to by multiple services, batch imports, admin tools, or direct Cypher scripts. Rules living inside only one service cannot protect the data from other writers. Constraints are enforced inside Neo4j and act as a shared contract.

### Supporting Performance as the Graph Grows

Without a suitable index, Neo4j may have to scan many nodes to find starting points for a query. As node counts grow, filtering costs can rise accordingly. Indexes help the planner find candidates faster; uniqueness constraints also have backing indexes to check for duplicates efficiently.

## 4. Constraint Types in Neo4j

Neo4j supports constraints for nodes by label and for relationships by type. Common constraints include:

| Constraint type | Guarantee | Notes |
|---|---|---|
| Property uniqueness | Property value or combination of properties is not duplicated | Does not require the property to exist |
| Property existence | Property must be present | Neo4j Enterprise Edition |
| Property type | Property must have the declared type | Neo4j Enterprise Edition |
| Key | Property must exist and its value must be unique | Neo4j Enterprise Edition |

Constraints apply to nodes that have the specified label or relationships that have the specified type. A `Person` constraint does not automatically apply to a node that only has the `Customer` label, unless that node also carries the `Person` label.

### Uniqueness Constraint

Example requiring every `Person` node to have a non-duplicate `personCode`:

~~~cypher
CREATE CONSTRAINT person_code_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.personCode IS UNIQUE
~~~

For relationships, you can guarantee a unique property per relationship type:

~~~cypher
CREATE CONSTRAINT membership_code_unique IF NOT EXISTS
FOR ()-[r:MEMBER_OF]-()
REQUIRE r.membershipCode IS UNIQUE
~~~

You can create a composite uniqueness constraint across multiple properties:

~~~cypher
CREATE CONSTRAINT person_tenant_code_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE (p.tenantId, p.personCode) IS UNIQUE
~~~

The rule above only requires the combination of `tenantId` and `personCode` to be unique among `Person` nodes that have all of those properties.

**Common pitfall:** a uniqueness constraint does not require every node to have the property. A `Person` node without `personCode` does not violate this uniqueness constraint. If the property must always be present, use an existence constraint or a key constraint when your edition supports it.

### Existence Constraint

An existence constraint ensures a property is always present on nodes or relationships of the chosen label/type:

~~~cypher
CREATE CONSTRAINT order_code_required IF NOT EXISTS
FOR (o:Order)
REQUIRE o.orderCode IS NOT NULL
~~~

Or require a `CONTAINS` relationship to have the `quantity` property:

~~~cypher
CREATE CONSTRAINT contains_quantity_required IF NOT EXISTS
FOR ()-[r:CONTAINS]-()
REQUIRE r.quantity IS NOT NULL
~~~

Property existence constraints are only available in Neo4j Enterprise Edition. If you are using Community Edition, you must validate and enforce this in the application layer or data-writing pipeline.

### Property Type Constraint

A type constraint restricts the property's data type:

~~~cypher
CREATE CONSTRAINT product_price_type IF NOT EXISTS
FOR (p:Product)
REQUIRE p.price IS :: FLOAT
~~~

The example above requires `price` to be a `FLOAT` value. Depending on your model, you can choose `INTEGER`, `STRING`, `DATE`, `LOCAL DATETIME`, `POINT`, and other Neo4j-supported types. Type constraints are also an Neo4j Enterprise Edition feature.

When working with currency, decide clearly how it will be represented. For example, storing prices as integers in the smallest currency unit (such as cents) avoids floating-point precision errors; in that case, the type constraint can be `INTEGER`.

### Key Constraint

A key constraint combines two conditions: the property must exist and its value must be unique:

~~~cypher
CREATE CONSTRAINT person_code_key IF NOT EXISTS
FOR (p:Person)
REQUIRE p.personCode IS NODE KEY
~~~

With a composite key:

~~~cypher
CREATE CONSTRAINT person_tenant_code_key IF NOT EXISTS
FOR (p:Person)
REQUIRE (p.tenantId, p.personCode) IS NODE KEY
~~~

A key constraint is appropriate when a property or combination of properties is both a business identifier and required. It is only available in Neo4j Enterprise Edition.

## 5. Constraints Do Not Replace Indexes, and Indexes Do Not Replace Constraints

Constraints and indexes serve different purposes:

- Constraints define what data is allowed to be written.
- Indexes provide access paths to look up data faster.
- Uniqueness and key constraints are backed by a range index. Dropping the constraint also drops its backing index.
- A regular index does not guarantee data uniqueness.

For example, if queries frequently look up products by `sku`, you can create a uniqueness constraint:

~~~cypher
CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.sku IS UNIQUE
~~~

This constraint both prevents duplicate `sku` values and provides a backing range index to support lookups. Do not create another identical range index on the same label and property; Neo4j does not allow creating an index that conflicts with a constraint's backing index.

If queries filter by `city` but `city` does not need to be unique, use an index:

~~~cypher
CREATE INDEX person_city IF NOT EXISTS
FOR (p:Person)
ON (p.city)
~~~

This index does not prevent two people from living in the same city; it simply helps matching queries locate nodes by `city` more efficiently.

## 6. Index Types and Use Cases

Neo4j divides indexes into two broad groups:

- **Performance indexes** are automatically considered by the Cypher planner when a query has matching predicates.
- **Search indexes** are invoked explicitly to search and rank results.

| Index | Typical use case | How it is used |
|---|---|---|
| Range | Equality, range, prefix, and many common predicates; supports composite | Automatically chosen by planner |
| Text | String predicates such as `CONTAINS`, `ENDS WITH`, `STARTS WITH` | Automatically chosen by planner when appropriate |
| Point | Spatial queries on `POINT` properties | Automatically chosen by planner when appropriate |
| Token lookup | Lookup by node label or relationship type | Usually pre-created in the database |
| Full-text | Keyword search through analyzers across multiple properties or labels/types | Explicitly call search index |
| Vector | Finding vectors similar in semantics or distance | Explicitly call vector index |

### Range Index for Lookups and Common Predicates

A range index is the default index type if no type is specified on creation:

~~~cypher
CREATE INDEX person_city_name IF NOT EXISTS
FOR (p:Person)
ON (p.city, p.name)
~~~

Composite range indexes can be useful when queries frequently filter on the same combination of properties. Property order in the index and predicate shape affect whether the planner can leverage the index. Always verify with `EXPLAIN` or `PROFILE` rather than creating indexes by guesswork.

### Text Index for String Search

Example:

~~~cypher
CREATE TEXT INDEX person_name_text IF NOT EXISTS
FOR (p:Person)
ON (p.name)
~~~

Text indexes support string predicates such as `STARTS WITH`, `ENDS WITH`, and `CONTAINS`. If a range index also exists on the same property, the planner can choose the text index for matching string predicates and the range index for other conditions.

### Point Index for Location Data

If `Place` nodes have a `location` property of type `POINT`, a point index can support spatial queries:

~~~cypher
CREATE POINT INDEX place_location IF NOT EXISTS
FOR (p:Place)
ON (p.location)
~~~

This is useful for searching places by distance or geographic bounding area. Make sure the application stores points using the appropriate coordinate reference system and units.

### Full-Text Index for Keyword Search

A full-text index is suitable when you need to search for words across multiple text properties:

~~~cypher
CREATE FULLTEXT INDEX person_text_search IF NOT EXISTS
FOR (p:Person)
ON EACH [p.name, p.bio]
~~~

Full-text indexes use analyzers to tokenize and process terms. Unlike range/text indexes, they are not automatically selected by the planner just because a query contains `WHERE p.bio CONTAINS ...`; the application must query the search index using the corresponding search mechanism.

### Vector Index for Similarity Search

If the application stores embeddings on `Article` nodes, a vector index can find content that is close in vector space:

~~~cypher
CREATE VECTOR INDEX article_embedding IF NOT EXISTS
FOR (a:Article)
ON (a.embedding)
OPTIONS {
    indexConfig: {
        `vector.dimensions`: 1536,
        `vector.similarity_function`: 'cosine'
    }
}
~~~

The vector dimensions must match the embedding model used by the application. A vector index is a search index; queries must invoke the index via the Cypher API appropriate for your Neo4j version. Vector index syntax and capabilities vary across versions, so check the Cypher Manual for your deployed version.

## 7. SDN Mapping Does Not Automatically Manage the Database Schema

SDN uses annotations to map Java objects:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String personCode;
    private String email;
    private String city;
}
~~~

In this example:

- `@Node("Person")` specifies the label used for mapping.
- `@Id` marks the identifier property that SDN uses to identify the entity.
- `@GeneratedValue` instructs SDN to use the configured ID generation strategy.
- `personCode`, `email`, and `city` are mapped properties.

These annotations do not automatically create uniqueness, existence, or type constraints in Neo4j. In particular, an internal ID managed by the database/SDN should not be used as a substitute for a stable business code. If `personCode` is the code referenced by other systems, create a constraint on that property.

### Legacy Index Annotations Have Been Removed

Older versions of SDN based on Neo4j-OGM used to provide `@Index`, `@CompositeIndex`, and `@Required` to declare indexes or constraints. Since SDN 6, those annotations have been removed and have no direct replacements.

The reason is that the database schema should be managed separately from object mapping. Automatic schema generation from entities can be hard to control when multiple application versions run concurrently, when the database contains legacy data, or when production requires phased changes.

Therefore, with modern SDN:

- Use `@Node`, `@Relationship`, `@Property`, and `@Id` to describe object mapping.
- Use Cypher DDL or a migration tool to create constraints and indexes.
- Store migrations in version control and deploy them through your pipeline.
- Inspect the actual schema in the database instead of assuming annotations created it.

## 8. Example Combining SDN Entity, Repository, and Constraints

Entity:

~~~java
@Node("Product")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    private String sku;
    private String title;
    private String category;
    private Long priceInCents;
}
~~~

Repository:

~~~java
public interface ProductRepository
        extends Neo4jRepository<Product, Long> {

    Optional<Product> findBySku(String sku);

    List<Product> findByCategory(String category);
}
~~~

Cypher migration:

~~~cypher
// Business key must not be duplicated.
CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.sku IS UNIQUE;

// Frequently searched by category.
CREATE INDEX product_category IF NOT EXISTS
FOR (p:Product)
ON (p.category);
~~~

`findBySku()` is supported by the uniqueness constraint and its backing range index. `findByCategory()` can leverage the range index when the predicate and query plan match. Repository methods do not automatically create these two schema objects.

If you are using Enterprise Edition and require every product to have `sku`, `title`, and `priceInCents`, you can add the appropriate existence/type constraints. If you are using Community Edition, you must perform validation in the service layer and control all write paths.

## 9. Managing Schema with Migrations

Schemas should be deployed with versioning, just like application structural changes. A safe workflow typically includes these steps:

1. Identify the business rules and the real queries that need optimization.
2. Inspect the current graph for duplicate, missing, or mistyped data.
3. Clean up existing data.
4. Create constraints and indexes using clearly named migrations.
5. Inspect the schema after migration and verify that indexes are in the `ONLINE` state.
6. Deploy application code that relies on the new rules.
7. Monitor constraint errors and query plans after release.

For example, before creating a uniqueness constraint on `Person.personCode`, search for duplicate values:

~~~cypher
MATCH (p:Person)
WHERE p.personCode IS NOT NULL
WITH p.personCode AS code, collect(p) AS people
WHERE size(people) > 1
RETURN code, size(people) AS occurrences
ORDER BY occurrences DESC
~~~

Find nodes missing the property:

~~~cypher
MATCH (p:Person)
WHERE p.personCode IS NULL
RETURN p
~~~

Only create the constraint after violating data has been resolved. Neo4j must check existing data when creating a constraint; the operation can fail if the graph already violates the rule.

### IF NOT EXISTS Does Not Replace Migration Verification

`IF NOT EXISTS` allows a statement to be re-run without throwing an error when the same constraint or index already exists. However, it does not automatically fix an incorrect constraint, clean up duplicate data, or resolve conflicts with other indexes or constraints. Migrations still need to be monitored and verified.

### Inspecting Constraints and Indexes

List constraints:

~~~cypher
SHOW CONSTRAINTS
~~~

List indexes:

~~~cypher
SHOW INDEXES
~~~

`SHOW INDEXES` reports `state` and `populationPercent`. A newly created index may be in the `POPULATING` state while the database builds the index data. An index can only be used once its state is `ONLINE`.

## 10. Choose Indexes by Queries, Not Mechanically per Property

Indexes have storage and update overhead. Every additional index requires the database to maintain extra data whenever nodes or relationships change. Creating too many indexes can increase write and maintenance costs.

Process for selecting indexes:

1. List critical queries by frequency and latency.
2. Identify the labels/relationship types and predicates commonly used to find starting points.
3. Review which properties are filtered, sorted, or combined.
4. Create indexes that match those query patterns.
5. Use `EXPLAIN` to inspect the plan without executing the query.
6. Use `PROFILE` on representative data to measure operators, row counts, and database hits.
7. Confirm that the planner uses the index and the query actually improves.

Indexes help find starting points; they do not make every traversal free. If a query starts from a low-selectivity node and expands across millions of relationships, review the data model, traversal depth, filters, and number of returned results.

## 11. A Schema Is More Than a Property List

A useful schema also expresses relationship rules and how the application uses the graph:

- Labels group nodes that share the same business meaning.
- Relationship types describe the kind of connection and its direction.
- Relationship properties store data belonging to the connection itself, such as `quantity`, `role`, or `since`.
- Constraints protect key properties on nodes and relationships.
- Indexes support queries by label/type and property.
- Naming conventions help teams understand the graph and write consistent Cypher.

Traditional Neo4j constraints focus on properties. They do not automatically describe full topology rules such as cardinality or every allowed node type at both ends of a relationship. Those rules may need to be validated in the business layer or through advanced schema features depending on your version and edition.

### Graph Types in Newer Neo4j Versions

Starting in Neo4j 2026.02, Cypher 25 on Enterprise Edition includes graph types to declare node structures, relationships, properties, and certain constraints within a unified schema definition. This is a broader approach than individual constraint statements. Availability depends on version and edition; projects on earlier versions can still manage schemas with `CREATE CONSTRAINT` and `CREATE INDEX` as shown in this lesson.

## 12. Common Mistakes

**Assuming schemaless means no rules are needed.** Graphs are flexible, yet they still need consistent identifiers, required fields, data types, and business rules.

**Confusing @Id with a uniqueness constraint for a business key.** `@Id` is SDN identity metadata. If the system requires `personCode` or `sku` to be unique, create a constraint on that business property.

**Using a uniqueness constraint to require a property.** Uniqueness only checks values on entities that have the property. Use an existence or key constraint if the property must always be present.

**Assuming an index guarantees unique data.** A regular index only speeds up lookups. To enforce uniqueness, you need a uniqueness or key constraint.

**Assuming SDN automatically creates indexes from @Index.** `@Index`, `@CompositeIndex`, and `@Required` belong to the legacy generation and were removed in SDN 6+. Manage schemas via Cypher migrations.

**Creating a constraint while legacy data still violates it.** Constraint creation can fail if the graph contains duplicate values or missing required properties. Audit and clean up first.

**Creating indexes without checking the query plan.** An index might not match the predicate or might not be chosen by the planner. Use `EXPLAIN`, `PROFILE`, and production-like data.

**Creating too many indexes.** Indexes speed up reads at the expense of writes and storage. Prioritize critical queries rather than indexing every property.

**Assuming full-text and vector indexes are picked automatically by the planner.** These are search indexes that must be invoked explicitly via their corresponding search mechanisms.

## 13. Self-Check

1. Why does a flexible property graph still need a schema and data rules?
2. How do SDN's `@Node` and `@Relationship` differ from database constraints?
3. Does `@Id` automatically create a uniqueness constraint on a business code?
4. How does a uniqueness constraint differ from a key constraint regarding property existence?
5. When should you use an existence constraint or a type constraint?
6. How does an index differ from a constraint in purpose?
7. What search patterns do range, text, point, full-text, and vector indexes serve?
8. Why does modern SDN manage schemas via migrations instead of `@Index` annotations?
9. Why should you clean up data before creating a constraint?
10. What do `SHOW INDEXES`, `EXPLAIN`, and `PROFILE` help verify?

**Hands-on exercise:** Design a graph for a sales application with `Person`, `Product`, `Order` and relationships `PLACED`, `CONTAINS`. Identify `personCode`, `sku`, and `orderCode` as business keys. Write a migration creating uniqueness constraints for those three codes, an index on `Product.category`, and a composite range index for queries filtering orders by `status` and `placedAt`. Check for duplicate and missing properties before creating constraints. Afterward, use `SHOW CONSTRAINTS`, `SHOW INDEXES`, `EXPLAIN`, and `PROFILE` to verify the schema and query plans. Finally, document which rules are enforced by the database and which topology rules still require service-layer validation.

Example composite index for order queries:

~~~cypher
CREATE INDEX order_status_placed_at IF NOT EXISTS
FOR (o:Order)
ON (o.status, o.placedAt)
~~~

## References

- [Neo4j Cypher Manual — Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/)
- [Neo4j Cypher Manual — Create constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/create-constraints/)
- [Neo4j Cypher Manual — Indexes](https://neo4j.com/docs/cypher-manual/current/indexes/)
- [Neo4j Cypher Manual — Create indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/create-indexes/)
- [Neo4j Cypher Manual — Show indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/list-indexes/)
- [Neo4j Cypher Manual — Graph types](https://neo4j.com/docs/cypher-manual/current/schema/graph-types/set-graph-types/)
- [Spring Data Neo4j — Automatic creation of constraints and indexes](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — Object mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/sdc-object-mapping.html)
