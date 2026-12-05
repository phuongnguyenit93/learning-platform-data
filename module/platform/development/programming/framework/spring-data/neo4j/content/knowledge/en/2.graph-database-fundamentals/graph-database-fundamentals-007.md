# Comparing JOINs with Relationship Traversal Through a Movie–Actor Example

When building a movie management application, we often need to answer questions such as: which actors appear in a movie, which movies an actor has appeared in, or how many movies two actors have co-starred in. Both relational databases and graph databases can store this data, yet they represent and query relationships differently.

In a relational database, the link between movies and actors is typically represented via foreign keys or a junction table and combined using `JOIN`. In Neo4j, movies and actors are nodes; appearing in a movie is a directed relationship that can carry properties such as the character name. Cypher expresses queries by directly matching and traversing that graph pattern. Spring Data Neo4j (SDN) maps nodes, relationships, and Cypher results into Java objects.

After this lesson, you will be able to:

- Represent the same movie–actor domain using relational tables and using a graph.
- Read and compare SQL queries using `JOIN` with Cypher queries using relationship patterns.
- Model nodes and property-bearing relationships with Spring Data Neo4j.
- Write repository queries, place transaction boundaries, and recognize key optimization points when traversing graphs.

## 1. The problem and the relational model

Suppose the application handles three kinds of data:

- `Movie`: movies, including movie ID, title, and release year.
- `Person`: people involved in production—in this example, focusing on actors.
- `Casting`: a record of an actor's appearance in a movie, including movie ID, person ID, character name, and billing order.

In a relational model, the structure can be organized as follows:

| Table | Typical columns | Role |
|---|---|---|
| `Movie` | `id`, `title`, `release_year` | Stores movie information |
| `Person` | `id`, `name` | Stores actor information |
| `Casting` | `movie_id`, `person_id`, `character_name`, `billing_order` | Links movies to actors and stores role details |

`Casting.movie_id` references `Movie.id`; `Casting.person_id` references `Person.id`. A junction table is necessary because a movie has many actors and an actor can appear in many movies. Attributes such as character name belong to the appearance itself, so they are placed on `Casting` rather than directly on `Movie` or `Person`.

To find the actors and characters in a movie, SQL must join all three tables:

```sql
SELECT p.name, c.character_name
FROM Movie AS m
JOIN Casting AS c ON c.movie_id = m.id
JOIN Person AS p ON p.id = c.person_id
WHERE m.title = :title
ORDER BY p.name;
```

The `JOIN` conditions match rows sharing corresponding keys. The database uses its query optimizer to choose join order, index access paths, and join algorithms. With indexes on `Movie.title`, `Casting.movie_id`, and `Person.id`, the query can locate the movie first and then look up the casting rows and person details.

This model is clean, familiar, and well suited to tabular data. However, when a question spans multiple relationship types, the SQL query must spell out each table join. That does not mean `JOIN` is always slow: relational engines are heavily optimized for joins, filtering, aggregations, and analytical operations on tabular data.

## 2. Representing the same data as a Neo4j graph

In Neo4j, we represent movies and actors as nodes, and appearing in a movie as a relationship:

```text
(Person)-[:ACTED_IN {character, billingOrder}]->(Movie)
```

For example, an actor node can connect to many movie nodes. A movie node can likewise receive `ACTED_IN` relationships from many actors. `character` and `billingOrder` are properties of the relationship because they describe a person's role in a specific movie.

The relationship direction is chosen from `Person` to `Movie`: an actor `ACTED_IN` a movie. This direction carries domain meaning and keeps graph patterns consistent to read. When we need to go the opposite way, Cypher can use a reversed arrow without creating a second relationship.

Cypher query to find the actors in a movie:

```cypher
MATCH (m:Movie {title: $title})<-[r:ACTED_IN]-(p:Person)
RETURN p.name AS actor,
       r.character AS character
ORDER BY actor;
```

Reading the query step by step:

1. `MATCH` specifies the graph pattern to match.
2. `(m:Movie {title: $title})` locates the movie node by the `Movie` label and `title` property.
3. `<-[r:ACTED_IN]-` traverses from the movie node backward along `ACTED_IN` relationships to actors; `r` binds the relationship so its properties can be read.
4. `(p:Person)` requires the node at the other end to carry the `Person` label.
5. `RETURN` selects only the actor name and character name needed for display.

`$title` is a query parameter. Passing values via parameters enables query reuse and avoids concatenating input strings into Cypher statements.

To find an actor's movies, we reverse the pattern's direction:

```cypher
MATCH (p:Person {id: $personId})-[:ACTED_IN]->(m:Movie)
RETURN m.title AS movie,
       m.releaseYear AS releaseYear
ORDER BY releaseYear DESC;
```

No extra junction table or reverse relationship is needed. Cypher simply expresses the traversal direction suited to the question.

## 3. Comparing JOINs and relationship traversal

| Aspect | Relational database | Neo4j and Cypher |
|---|---|---|
| Representing movie–actor links | Three tables `Movie`, `Person`, `Casting` linked by keys | Two node types `Movie`, `Person` connected by `ACTED_IN` |
| Appearance details | Columns on rows of the `Casting` table | Properties on the `ACTED_IN` relationship |
| Querying the cast | `JOIN` movie, casting table, and person | Match movie then traverse relationships to actors |
| Multi-hop queries | Add `JOIN` clauses per relationship | Chain path segments in the graph pattern |
| Optimization focus | Indexes, join order, filters, intermediate row count | Starting point, indexes, path width and depth, intermediate results |
| Typical strengths | Tabular transactions, aggregations, reporting, and stable-schema relations | Queries centered on connections, paths, and multi-hop relationships |

The core difference lies in how connections are modeled and expressed. SQL describes combining row sets via key predicates. Cypher describes a node–relationship pattern to match and a traversal direction across those connections. Both still rely on a query optimizer and appropriate indexes.

### Multi-hop example: finding an actor's co-stars

Suppose we need to find actors who have appeared in the same movie as an actor with ID `$personId`, while counting how many movies they appeared in together.

In SQL, the query must join the `Casting` table twice through the same `Movie` table, then join to two `Person` rows:

```sql
SELECT co.name, COUNT(DISTINCT m.id) AS shared_movies
FROM Person AS actor
JOIN Casting AS actor_cast ON actor_cast.person_id = actor.id
JOIN Movie AS m ON m.id = actor_cast.movie_id
JOIN Casting AS co_cast ON co_cast.movie_id = m.id
JOIN Person AS co ON co.id = co_cast.person_id
WHERE actor.id = :person_id
  AND co.id <> actor.id
GROUP BY co.id, co.name
ORDER BY shared_movies DESC, co.name;
```

In Cypher, the path is expressed directly: the starting actor goes to a movie, and from that movie goes to another actor.

```cypher
MATCH (actor:Person {id: $personId})-[:ACTED_IN]->(m:Movie)
      <-[:ACTED_IN]-(coActor:Person)
WHERE coActor <> actor
RETURN coActor.name AS actor,
       count(DISTINCT m) AS sharedMovies
ORDER BY sharedMovies DESC, actor;
```

Reading the pattern from left to right: `actor` acted in `m`, and `coActor` also acted in the same `m`. The condition `coActor <> actor` excludes the target actor from the results. `count(DISTINCT m)` counts shared movies, avoiding double-counting a movie if multiple matching paths exist in the data.

When a path spans multiple relationship types or variable lengths, a Cypher pattern expression can be easier to read than a long chain of joins. Even so, if the question is primarily numerical aggregation across columns, SQL can be more natural and efficient. Choose the model based on your critical business queries, not merely the shape of the data.

## 4. Mapping nodes and relationships with Spring Data Neo4j

Spring Data Neo4j provides annotations to map the Java model to the graph. The example below models a movie with a set of acting credits. Each acting credit points to a `Person` and stores the role details.

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

import java.util.HashSet;
import java.util.Set;

@Node("Movie")
public class Movie {
    @Id
    private String id;

    private String title;
    private Integer releaseYear;

    @Relationship(
        type = "ACTED_IN",
        direction = Relationship.Direction.INCOMING
    )
    private Set<ActingCredit> cast = new HashSet<>();

    // Constructors, getters, and setters omitted.
}

@Node("Person")
public class Person {
    @Id
    private String id;

    private String name;

    // Constructors, getters, and setters omitted.
}

@RelationshipProperties
public class ActingCredit {
    @RelationshipId
    private Long id;

    private String character;
    private Integer billingOrder;

    @TargetNode
    private Person actor;

    // Constructors, getters, and setters omitted.
}
```

Each annotation serves a distinct role:

- `@Node("Movie")` and `@Node("Person")` declare the corresponding node labels.
- `@Id` marks the entity identifier. The example uses an application-assigned `String`; ensure values are stable and unique.
- `@Relationship` declares the relationship type and its direction. Because `ACTED_IN` runs from `Person` into `Movie`, the `cast` field on `Movie` uses `INCOMING`.
- `@RelationshipProperties` turns `ActingCredit` into a property-bearing relationship model.
- `@TargetNode` identifies the node at the other end of the relationship—in this example, the actor.
- `@RelationshipId` is the internal identifier SDN uses to recognize a mapped relationship. It is not a business key for the casting credit.

Separating `ActingCredit` into its own class is very useful. If `character` were placed on `Person`, we could not accurately represent the same actor playing different roles in different movies. If it were placed on `Movie`, we could not tie each character name to the right actor either. Properties that belong to the relationship between two nodes should live on the relationship.

In this example, `id` on `Movie` and `Person` are application-managed codes. When writing data, the application must assign unique codes and the database should have matching uniqueness constraints. Example Cypher to create the constraints:

```cypher
CREATE CONSTRAINT movie_id_unique IF NOT EXISTS
FOR (m:Movie) REQUIRE m.id IS UNIQUE;

CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person) REQUIRE p.id IS UNIQUE;
```

Constraints protect uniqueness at the data layer, even when multiple threads or multiple applications write concurrently.

## 5. Repositories and Cypher queries in Spring Data Neo4j

For basic operations, a repository can extend `Neo4jRepository`:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;

import java.util.List;
import java.util.Optional;

public interface MovieRepository
        extends Neo4jRepository<Movie, String> {

    Optional<Movie> findOneByTitle(String title);

    @Query("""
        MATCH (m:Movie {title: $title})<-[r:ACTED_IN]-(p:Person)
        RETURN p.name AS actor,
               r.character AS character
        ORDER BY actor
        """)
    List<ActorCreditView> findCastByTitle(String title);
}

public interface ActorCreditView {
    String getActor();
    String getCharacter();
}
```

`Neo4jRepository<Movie, String>` provides CRUD operations for the `Movie` entity with a `String` identifier type. The `findOneByTitle` method illustrates a query derived from the method name. For questions requiring a specific graph pattern, `@Query` lets you write explicit Cypher.

`ActorCreditView` is a projection containing only the two fields needed for display. The aliases `actor` and `character` in `RETURN` match the projection's getters. This avoids transferring entire entities and unnecessary relationships when a screen only needs a list of actors and their character names.

A service can establish the transaction boundary for a business operation:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
public class MovieCatalogService {
    private final MovieRepository movieRepository;

    public MovieCatalogService(MovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    @Transactional(readOnly = true)
    public List<ActorCreditView> getCast(String title) {
        return movieRepository.findCastByTitle(title);
    }
}
```

Repository methods have their own transaction mechanism for data operations. Placing `@Transactional` on the service is useful when an operation requires multiple reads or writes that must belong to the same unit of work. For flows writing both nodes and relationships, a transaction ensures all changes commit or roll back together on failure. `readOnly = true` expresses the read intent of the flow; it does not replace designing queries that fetch only the needed data.

When saving a `Movie` along with a set of `ActingCredit` items, ensure the target `Person` instances already have valid identifiers and are managed properly according to entity lifecycle rules. Verify aggregate saving behavior in your SDN version, especially when updating a large set of relationships or when target entities already exist. For complex relationship updates, a dedicated Cypher statement can express `MATCH`, `MERGE`, and `SET` operations more clearly than assembling a large object graph in memory.

## 6. Optimizing graph queries

Relationship traversal shines when a query starts from a node that can be located quickly and then follows relevant relationships. It does not make every query automatically faster. If the starting point requires scanning all nodes, or if a node has a huge number of relationships, the query can still be expensive.

Practical guidelines:

1. **Find selective starting points.** Use an identifier or an indexed property to locate the starting node. For instance, create an index on movie title if the domain frequently searches by title:

   ```cypher
   CREATE INDEX movie_title_index IF NOT EXISTS
   FOR (m:Movie) ON (m.title);
   ```

   If `title` must be unique by business rule, consider a uniqueness constraint instead of a regular index. Do not assume movie titles are always unique if the dataset spans multiple versions or markets.

2. **Bound the portion of the graph traversed.** Push filter conditions into `MATCH` or `WHERE` as early as possible when they shrink intermediate results. For variable-length relationships, bound path length where the domain allows; avoid unbounded traversal patterns on large graphs.

3. **Return only the data you need.** Use projections or `RETURN` specific properties instead of returning entire nodes and relationships when the UI only needs a few fields. This reduces data transferred to the application and entity-mapping overhead.

4. **Avoid loading the whole graph and filtering in Java.** Let Neo4j handle filtering, counting, and sorting in Cypher. For instance, the co-star query above runs `count(DISTINCT m)` directly in the database.

5. **Measure execution plans.** Use `EXPLAIN` to view the plan without running the query and `PROFILE` to execute the query and measure actual steps. Inspect operators, row counts passing through each step, and `DB Hits`, then adjust indexes, starting points, or traversal patterns based on the numbers.

6. **Keep queries reusable.** Pass data through parameters like `$title` and `$personId`. Avoid concatenating input values into Cypher strings.

In Spring Data Neo4j, weigh returning entities against projections. Entities fit when business logic works with mapped aggregates and relationships. Projections fit read queries serving a screen or report that needs only a subset of data. Choosing the right return type bounds how much data must be mapped.

## 7. Choosing the right approach

With the movie–actor example, a graph model becomes natural when the product frequently asks about connections: which actors co-starred, what collaboration chain connects two people, or related movies across multiple relationship hops. Relationships can carry business data such as role name, credit order, or participation dates.

A relational model remains appropriate when most business operations are CRUD on structured records, column-oriented aggregate reporting, or data tightly integrated with an existing relational system. Having multiple `JOIN`s is not by itself sufficient reason to switch to Neo4j; evaluate query patterns, frequency, data scale, and operational cost.

When using Spring Data Neo4j, start from your key business questions, identify the corresponding nodes and relationships, and verify that entities and repositories accurately express that model. Use Cypher for traversal patterns you want to control, place transactions at business boundaries, and measure queries with `PROFILE` before concluding one modeling approach outperforms another.

## 8. Self-check

1. Why should `character` be a property on `ACTED_IN` rather than a property on `Person`?
2. In the Cypher query finding a movie's actors, what traversal direction does `<-[r:ACTED_IN]-` express?
3. When finding actors who have co-starred in movies, why is it necessary to exclude `coActor` matching `actor`?
4. How do `@RelationshipProperties` and `@TargetNode` work together in the `ActingCredit` model?
5. When a screen only needs actor names and character names, why might a projection fit better than returning full `Movie` entities?
6. Use `PROFILE` to inspect the query finding actors by movie title. Which metrics or operators would you examine to evaluate the starting point and the number of relationships traversed?
