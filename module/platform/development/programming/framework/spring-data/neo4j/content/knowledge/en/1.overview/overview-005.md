# Comparing the Graph Model with Relational and Document Models

## Objectives

After this lesson, you will be able to:

- Describe how the graph model, relational model, and document model represent the same business domain.
- Explain the differences between table joins, relationship traversal, and nested document queries.
- Recognize when highly connected data makes the graph model an appropriate choice.
- Understand how Spring Data Neo4j maps nodes and relationships to Java objects.

Spring Data Neo4j is the support layer for working with Neo4j in Spring applications. To use it effectively, you first need to understand how Neo4j's property graph model differs from two other common ways of organizing data: the relational model and the document model.

## 1. One Business Domain, Three Representations

Suppose a movie management application needs to store actors, movies, and roles. An actor can appear in many movies; a movie can have many actors; each appearance can have a different role name. We want to answer questions such as:

- Which movies has actor An appeared in?
- Which actors have acted in a movie together with An?
- Can you reach Binh from An through one or more movies?

All three models can store this data, but their storage structures and query patterns will differ.

### Relational Model

The relational model organizes data into tables. Each table describes an entity type or a business relationship; rows represent records and columns represent attributes. Primary keys identify records, while foreign keys link tables together.

For example, the movie domain can be represented by three tables:

| Table | Sample Columns | Meaning |
|---|---|---|
| `person` | `id`, `name` | Actor information |
| `movie` | `id`, `title` | Movie information |
| `acted_in` | `person_id`, `movie_id`, `role` | Actor-in-movie participation and role |

`acted_in.person_id` references `person.id`, and `acted_in.movie_id` references `movie.id`. A many-to-many relationship is represented via a join table. To find a given actor's movies, the database combines tables using `JOIN` operations:

~~~sql
SELECT m.title
FROM person p
JOIN acted_in a ON a.person_id = p.id
JOIN movie m ON m.id = a.movie_id
WHERE p.name = 'An'
ORDER BY m.title;
~~~

The relational model works well when data has a clear structure, integrity rules need to be strictly enforced via keys and constraints, and the application frequently queries sets of records or aggregates across multiple tables. SQL offers a rich ecosystem for reporting, analytics, and transactions.

When a question requires traversing multiple layers of links, queries often have to join additional tables. This does not mean `JOIN` is always slow; relational database engines can optimize joins very well. However, queries and table schemas can become hard to read and evolve as traversal paths become more varied or change in depth.

### Document Model

The document model stores each object as a document, typically with a JSON-like structure. Fields can hold scalar values, arrays, or nested subdocuments. Rather than normalizing every part into separate tables, you can group data frequently read together into a single document.

For example, an actor document might embed a list of roles:

~~~json
{
  "_id": "person-42",
  "name": "An",
  "actingCredits": [
    {
      "movieId": "movie-7",
      "movieTitle": "The Matrix",
      "role": "Neo"
    },
    {
      "movieId": "movie-8",
      "movieTitle": "John Wick",
      "role": "John Wick"
    }
  ]
}
~~~

If an actor profile screen usually displays all acting roles, embedding `actingCredits` inside the `person` document can allow reading the data in a single query. However, if movie information is duplicated across many actor documents, changing a movie's title requires updating many places. You can replace the embedded data with a `movieId` referencing the movie document, but fetching complete movie details then requires an extra lookup or join operation supported by the document database.

Therefore, the document model tends to shine when data is accessed by relatively independent aggregates or documents, attribute structures can vary, and nested fields are usually read and written together. Deciding between embedding and referencing should be based on application access patterns, document size, and update requirements.

### Graph Model

Neo4j uses the property graph model. This model has three core components:

- **Node** represents an entity, such as `Person` or `Movie`.
- **Relationship** represents a directed, typed link between two nodes, such as `ACTED_IN`.
- **Property** consists of name-value pairs attached to a node or relationship.

The same sample data above can be represented as follows:

~~~text
(An:Person)-[:ACTED_IN {role: "Neo"}]->(TheMatrix:Movie)
(An:Person)-[:ACTED_IN {role: "John Wick"}]->(JohnWick:Movie)
~~~

`ACTED_IN` is an actual relationship in the graph, not a column holding a reference ID. It has a type, a direction, and can carry properties such as `role`. If Binh also acted in `The Matrix`, we add a relationship from Binh's node to the movie node. Two actors can be identified as having collaborated by finding paths through shared movie nodes.

A Cypher query to find An's movies can be written concisely following the graph pattern:

~~~cypher
MATCH (p:Person {name: 'An'})-[:ACTED_IN]->(m:Movie)
RETURN m.title AS title
ORDER BY title
~~~

Cypher describes the pattern of nodes and relationships to match. When we need to find co-actors who worked with An, we continue traversing through the movie node:

~~~cypher
MATCH (an:Person {name: 'An'})-[:ACTED_IN]->(m:Movie)<-[:ACTED_IN]-(colleague:Person)
WHERE colleague <> an
RETURN DISTINCT colleague.name AS name
ORDER BY name
~~~

The path in the query directly reflects the business meaning: An acted in a movie, and another actor also acted in that movie. When the number of relationship hops varies, Cypher can express multi-hop traversal using appropriate path patterns.

## 2. Core Differences Across the Three Models

| Aspect | Relational | Document | Graph |
|---|---|---|---|
| Primary storage unit | Row in a table | Document | Node and relationship |
| Link representation | Foreign keys and join tables | Embedded subdocuments or stored references | Typed and directed relationships |
| Querying links | `JOIN` across tables | Reading nested fields, lookups, or document joins | Pattern matching and path traversal |
| Data structure | Usually explicit schema | Flexible per document | Labels, relationship types, and properties |
| Typical best-fit use cases | Structured transactions, reporting, aggregations | Independent aggregates, nested data, evolving schemas | Dense relationships, multi-hop queries, connectivity analysis |

The most important difference of a graph database is that relationships are stored and processed as first-class citizens. In the relational model, links are expressed indirectly through key values and joins. In the document model, links are typically expressed via embedded structures or references. In the graph model, connections between entities are a direct part of the data structure.

That does not make graphs automatically faster in every situation. A simple filter query on a single table can be very natural in a relational database; reading a pre-assembled document can be very efficient in a document database. The graph advantage typically appears when business questions focus on exploring relationships and paths across multiple entities.

## 3. Choosing a Model Based on How the Application Uses Data

Do not choose a database merely because the data structure looks like a diagram. Start from the most critical read operations, write operations, and business rules.

**Choose the relational model when** data has a stable structure, relationships and constraints need strict enforcement, many update operations require consistent transactions, or the system frequently runs reports and aggregations across dimensions. Typical examples are invoicing, payments, inventory, and accounting workflows.

**Choose the document model when** the application routinely loads or updates an object along with its child data; structure can vary across objects; and queries focus mostly within the boundary of a single document or aggregate. Examples include configuration profiles, article content, or product catalog data whose attributes vary by category.

**Choose the graph model when** relationships between entities are central to the business, and the application frequently asks about direct connections, indirect connections, paths, or clusters of links. Examples include social networks, recommendations based on behavior and relationships, supply network management, fraud detection across connected accounts, or service dependency management.

Several questions help identify whether a problem is graph-oriented:

1. Do users frequently ask “Who/what is A connected to?” rather than only “What value does record A have?”
2. Does a result depend on multiple hops of links, and does the number of hops vary by request?
3. Do relationships carry their own business meaning, with properties, types, or directions that need to be queried?
4. Do critical queries frequently look for shared entities, paths, or connected clusters?

If most answers are yes, the graph model is worth evaluating. If relationships are only a few simple foreign keys and queries mainly read individual entities, the relational model may be cleaner. If data is typically read as standalone documents, the document model may be a better fit.

## 4. Spring Data Neo4j Maps the Graph Model to Java

Once Neo4j is chosen, Spring Data Neo4j (SDN) helps map nodes and relationships to Java classes while providing repositories and Cypher execution capabilities. SDN does not turn the graph into relational tables; annotations describe how Java objects correspond to the graph structure.

For example, an actor can appear in many movies. We represent `Person` and `Movie` as nodes, while `ActingCredit` is a class describing the `ACTED_IN` relationship with an added `role` property:

~~~java
@Node("Person")
public class Person {
    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.OUTGOING)
    private List<ActingCredit> actingCredits = new ArrayList<>();
}

@Node("Movie")
public class Movie {
    @Id
    @GeneratedValue
    private Long id;

    private String title;
}

@RelationshipProperties
public class ActingCredit {
    @RelationshipId
    private Long id;

    private String role;

    @TargetNode
    private Movie movie;
}
~~~

The main annotations mean:

- `@Node` marks a class mapped to a node; the value in the annotation is the node label.
- `@Id` identifies the entity's identifier field; `@GeneratedValue` instructs SDN to generate identifier values using the configured mechanism.
- `@Relationship` declares the relationship type and direction mapped to a field on the node.
- `@RelationshipProperties` marks a class describing a relationship that carries its own properties.
- `@TargetNode` points to the node at the target end of the described relationship.
- `@RelationshipId` is the internal identifier SDN uses to recognize the relationship entity.

The example above focuses on illustrating mapping structure; in real applications, add constructors, getters/setters, or accessors matching your codebase conventions. For identifiers that must remain stable across multiple systems or data exports/imports, consider using application-managed business identifiers rather than relying on database internal identifiers.

Repositories allow performing common operations and declaring Cypher queries when explicit graph path descriptions are needed:

~~~java
public interface PersonRepository extends Neo4jRepository<Person, Long> {
    Optional<Person> findOneByName(String name);

    @Query("""
        MATCH (p:Person {name: $name})-[:ACTED_IN]->(m:Movie)
        RETURN m
        ORDER BY m.title
        """)
    List<Movie> findMoviesByActorName(String name);
}
~~~

Derived methods such as `findOneByName` work well for simple property queries. `@Query` is useful when a query depends on a specific relationship pattern, requires multiple traversal hops, or needs control over the result shape. The `$name` parameter is passed from the repository method, keeping input data separate from the query string.

At the service layer, multiple read/write operations requiring consistency can be grouped into a Spring transaction:

~~~java
@Service
public class FilmographyService {
    private final PersonRepository people;

    public FilmographyService(PersonRepository people) {
        this.people = people;
    }

    @Transactional(readOnly = true)
    public List<Movie> moviesOf(String actorName) {
        return people.findMoviesByActorName(actorName);
    }
}
~~~

`@Transactional` lets Spring manage transaction boundaries according to the application's Neo4j configuration. When a business flow comprises multiple operations that must succeed or fail together, place the transaction boundary at the service layer to capture the full business operation. For read-only queries, `readOnly = true` can be specified when consistent with the configuration and intent of the operation.

## 5. Performance and Consistency Considerations

The graph model makes paths natural to express, yet performance still depends on how the model and queries are designed. Several practical guidelines:

- **Identify starting points efficiently.** Create indexes or constraints for properties frequently used to look up start nodes, such as actor codes or emails. Once start nodes are found, Neo4j can traverse related relationships.
- **Limit traversal scope.** Match only the relationship types, labels, and depths needed. Avoid unbounded path queries on large graphs unless the business logic requires them.
- **Watch out for supernodes with very high degree.** A node with millions of relationships can cause a query to expand too many branches. Consider filters, relationship directions, depth limits, and breaking queries into smaller steps.
- **Load only needed data.** Mapping an entity along with many relationships can build a large object graph. For screens or APIs that only need a few fields, consider projections or Cypher queries returning just the required data.
- **Inspect execution plans.** Use `EXPLAIN` to view the plan and `PROFILE` to measure actual operations on representative data. Evaluate based on the number of nodes/relationships traversed and execution time, not just how short the Cypher query looks.
- **Place integrity rules in the right layer.** Use Neo4j constraints for requirements such as business code uniqueness; validate multi-entity rules or complex rules in the business layer when constraints cannot express them.

In real systems, multiple models can coexist. One service might use a relational database for financial transactions, a document database for flexible content, and Neo4j for multi-hop relationship queries. This combination increases data synchronization and operational overhead, so it should only be adopted when the querying or domain-modeling benefits are sufficiently clear.

## 6. Conclusion

The relational model organizes data around tables and keys; the document model organizes data around documents or aggregates; the graph model organizes data around nodes and relationships. Each model excels at solving a distinct group of access patterns.

With Spring Data Neo4j, begin by identifying which entities are nodes, which connections should become relationships, and which attributes belong on nodes versus relationships. Then choose repositories for simple operations, use Cypher for explicit path queries, manage transactions at the service layer, and measure execution plans on realistic data. This approach ensures the graph model accurately reflects the business domain rather than simply copying a table or document structure verbatim into Neo4j.
