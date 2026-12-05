# Extension Exercises: Movie Recommendations, Path Finding, and Full-Text Search

In a movie discovery application, users want movie recommendations based on what people with similar tastes have watched and rated, connection paths between two actors through movies they appeared in together, and keyword search across movie titles and overviews. These are three distinct graph problems: recommendations, path finding, and full-text search.

This capstone builds a movie graph with Spring Data Neo4j (SDN), then implements these three specialized queries in Cypher and maps results into DTOs. We will use `Person`, `Movie`, and `Genre` nodes; `ACTED_IN`, `RATED`, `DIRECTED`, and `IN_GENRE` relationships; relationship properties for acting roles and rating scores; and a full-text index for movie content.

## 1. Business Requirements

The application needs to support three features:

1. **Movie recommendations:** find movies a user has not yet rated, based on other users who share similar tastes and highly rated movies they both watched.
2. **Connection paths:** find the shortest path between two people through movies they acted in together.
3. **Specialized search:** find movies by words or phrases appearing in the title and overview, returning a relevance score for ranking.

Each feature returns its own read model. There is no need to load the entire movie graph into entities and process recommendations, paths, and search in Java. Cypher performs the graph traversal; SDN maps result columns into DTOs.

## 2. Movie Graph Design

The model consists of three node types:

| Node | Key properties | Role |
|---|---|---|
| `Person` | `personId`, `name`, `born` | Actor, director, or user rating movies |
| `Movie` | `movieId`, `title`, `overview`, `releaseYear` | Movie to search and recommend |
| `Genre` | `genreId`, `name` | Movie genre |

Relationships:

| Relationship | Direction | Properties | Meaning |
|---|---|---|---|
| `ACTED_IN` | Person → Movie | `roleName`, `billingOrder` | A person acted in a movie |
| `DIRECTED` | Person → Movie | — | A person directed a movie |
| `RATED` | Person → Movie | `score`, `ratedAt` | A person rated a movie |
| `IN_GENRE` | Movie → Genre | — | A movie belongs to a genre |

Overview diagram:

```text
(:Person)-[:ACTED_IN {roleName, billingOrder}]->(:Movie)
    |                                           |
    +--[:DIRECTED]------------------------------+
    |
    +--[:RATED {score, ratedAt}]--------------->(:Movie)

(:Movie)-[:IN_GENRE]->(:Genre)
```

`Person` is a shared node for both filmmakers and raters. In a real application, you can separate `User` and `Person` if user accounts and actor profiles have distinct lifecycles, security models, or attributes. In this capstone, sharing a single node keeps collaborative filtering queries easy to follow.

## 3. Deciding Whether Data Belongs on a Node or a Relationship

A movie has `title`, `overview`, and `releaseYear` independently of viewers, so those properties belong on the `Movie` node. Role name and billing order have meaning only within the relationship between an actor and a specific movie, so they go on `ACTED_IN`. Rating score and timestamp belong to the relationship between a user and a movie, so they go on `RATED`.

| Data | Where stored? | Reason |
|---|---|---|
| Actor name | `Person.name` | Belongs to that person |
| Movie title | `Movie.title` | Belongs to the movie |
| Character role | `ACTED_IN.roleName` | One person can play different roles in different movies |
| Credit order | `ACTED_IN.billingOrder` | Depends on the specific movie |
| Rating score | `RATED.score` | Each person can rate each movie differently |
| Rating timestamp | `RATED.ratedAt` | Belongs to a specific rating event |

In this capstone, each Person–Movie pair has at most one `RATED` relationship representing the current rating. If you need to store multi-rating history, rating sources, or standalone reviews, turn `Rating` into a node entity rather than creating multiple parallel edges.

## 4. Declaring the Person Entity

Create `Person.java`:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String personId;

    @Version
    private Long version;

    private String name;
    private Integer born;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.OUTGOING)
    private List<ActingCredit> actingCredits = new ArrayList<>();

    @Relationship(type = "RATED", direction = Relationship.Direction.OUTGOING)
    private List<MovieRating> ratings = new ArrayList<>();

    @Relationship(type = "DIRECTED", direction = Relationship.Direction.OUTGOING)
    private List<Movie> directedMovies = new ArrayList<>();

    protected Person() {
    }

    public Person(String personId, String name, Integer born) {
        this.personId = personId;
        this.name = name;
        this.born = born;
    }

    public String getPersonId() {
        return personId;
    }

    public String getName() {
        return name;
    }

    public Integer getBorn() {
        return born;
    }

    public Long getVersion() {
        return version;
    }

    public List<ActingCredit> getActingCredits() {
        return List.copyOf(actingCredits);
    }

    public List<MovieRating> getRatings() {
        return List.copyOf(ratings);
    }

    public void addActingCredit(Movie movie, String roleName, int billingOrder) {
        actingCredits.add(new ActingCredit(movie, roleName, billingOrder));
    }

    public void rate(Movie movie, double score, java.time.ZonedDateTime ratedAt) {
        if (score < 0.0 || score > 10.0) {
            throw new IllegalArgumentException("Rating score must be between 0 and 10");
        }

        ratings.stream()
            .filter(rating -> rating.getMovie().getMovieId().equals(movie.getMovieId()))
            .findFirst()
            .ifPresentOrElse(
                rating -> rating.update(score, ratedAt),
                () -> ratings.add(new MovieRating(movie, score, ratedAt))
            );
    }
}
```

`Person` uses business ID `personId` and `@Version Long` so SDN detects new entities and controls concurrent updates. For new entities, leave `version` as `null`; never increment it manually in business code.

Relationships are declared outgoing from `Person` to `Movie`. This serves simple write navigation. The recommendation, path, and search endpoints below use Cypher returning DTOs to avoid hydrating a person's entire filmography and ratings.

## 5. Declaring Movie and Genre Entities

Create `Movie.java`:

```java
import java.util.HashSet;
import java.util.Set;

import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Movie")
public class Movie {

    @Id
    private String movieId;

    @Version
    private Long version;

    private String title;
    private String overview;
    private Integer releaseYear;

    @Relationship(type = "IN_GENRE", direction = Relationship.Direction.OUTGOING)
    private Set<Genre> genres = new HashSet<>();

    protected Movie() {
    }

    public Movie(String movieId, String title, String overview, Integer releaseYear) {
        this.movieId = movieId;
        this.title = title;
        this.overview = overview;
        this.releaseYear = releaseYear;
    }

    public String getMovieId() {
        return movieId;
    }

    public String getTitle() {
        return title;
    }

    public String getOverview() {
        return overview;
    }

    public Integer getReleaseYear() {
        return releaseYear;
    }

    public Set<Genre> getGenres() {
        return Set.copyOf(genres);
    }
}
```

Create `Genre.java`:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Genre")
public class Genre {

    @Id
    private String genreId;

    @Version
    private Long version;

    private String name;

    protected Genre() {
    }

    public Genre(String genreId, String name) {
        this.genreId = genreId;
        this.name = name;
    }

    public String getGenreId() {
        return genreId;
    }

    public String getName() {
        return name;
    }
}
```

## 6. Mapping Relationship Properties for ACTED_IN and RATED

`ACTED_IN` holds acting role properties. Create `ActingCredit.java`:

```java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class ActingCredit {

    @RelationshipId
    private Long id;

    @TargetNode
    private Movie movie;

    private String roleName;
    private Integer billingOrder;

    protected ActingCredit() {
    }

    public ActingCredit(Movie movie, String roleName, Integer billingOrder) {
        this.movie = movie;
        this.roleName = roleName;
        this.billingOrder = billingOrder;
    }

    public Movie getMovie() {
        return movie;
    }

    public String getRoleName() {
        return roleName;
    }

    public Integer getBillingOrder() {
        return billingOrder;
    }
}
```

`RATED` holds rating score and timestamp. Create `MovieRating.java`:

```java
import java.time.ZonedDateTime;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class MovieRating {

    @RelationshipId
    private Long id;

    @TargetNode
    private Movie movie;

    private double score;
    private ZonedDateTime ratedAt;

    protected MovieRating() {
    }

    public MovieRating(Movie movie, double score, ZonedDateTime ratedAt) {
        this.movie = movie;
        this.score = score;
        this.ratedAt = ratedAt;
    }

    public Movie getMovie() {
        return movie;
    }

    public double getScore() {
        return score;
    }

    public ZonedDateTime getRatedAt() {
        return ratedAt;
    }

    public void update(double score, ZonedDateTime ratedAt) {
        this.score = score;
        this.ratedAt = ratedAt;
    }
}
```

`@RelationshipProperties` maps the class to relationship data; `@TargetNode` designates the opposite-end node; `@RelationshipId` is the internal identity enabling SDN to recognize existing relationships when syncing the graph. Do not expose internal relationship IDs as public IDs for ratings or credits.

## 7. Creating Schema Constraints for Node IDs

Run the schema Cypher via migrations or your project's schema deployment workflow:

```cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.personId IS UNIQUE;

CREATE CONSTRAINT movie_id_unique IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.movieId IS UNIQUE;

CREATE CONSTRAINT genre_id_unique IF NOT EXISTS
FOR (g:Genre)
REQUIRE g.genreId IS UNIQUE;
```

`@Id` in Java does not create uniqueness constraints automatically. Constraints protect business IDs at the database level against all write clients. The full-text index is created separately in section 15 once the data model is ready.

## 8. Creating Sample Data for Practice

You can use the following small dataset to test all three features. `MERGE` lets the seed script re-run without creating duplicate nodes for the same business ID:

```cypher
MERGE (alice:Person {personId: 'P-100'})
SET alice.name = 'Alice', alice.born = 1988
MERGE (bob:Person {personId: 'P-200'})
SET bob.name = 'Bob', bob.born = 1985
MERGE (carol:Person {personId: 'P-300'})
SET carol.name = 'Carol', carol.born = 1990

MERGE (m1:Movie {movieId: 'M-101'})
SET m1.title = 'Graph of Stars',
    m1.overview = 'A science fiction story about friendship and distant galaxies.',
    m1.releaseYear = 2022
MERGE (m2:Movie {movieId: 'M-102'})
SET m2.title = 'The Last Orbit',
    m2.overview = 'An astronaut searches for a lost station beyond the moon.',
    m2.releaseYear = 2023
MERGE (m3:Movie {movieId: 'M-103'})
SET m3.title = 'City of Echoes',
    m3.overview = 'A detective follows clues through a city full of secrets.',
    m3.releaseYear = 2021
MERGE (m4:Movie {movieId: 'M-104'})
SET m4.title = 'Beyond the Nebula',
    m4.overview = 'A crew travels through a nebula to discover a new world.',
    m4.releaseYear = 2024

MERGE (g1:Genre {genreId: 'G-SF'})
SET g1.name = 'Science Fiction'
MERGE (g2:Genre {genreId: 'G-MYSTERY'})
SET g2.name = 'Mystery'
MERGE (m1)-[:IN_GENRE]->(g1)
MERGE (m2)-[:IN_GENRE]->(g1)
MERGE (m3)-[:IN_GENRE]->(g2)
MERGE (m4)-[:IN_GENRE]->(g1)

MERGE (alice)-[a1:ACTED_IN]->(m1)
SET a1.roleName = 'Mira', a1.billingOrder = 1
MERGE (bob)-[b1:ACTED_IN]->(m1)
SET b1.roleName = 'Jon', b1.billingOrder = 2
MERGE (bob)-[b2:ACTED_IN]->(m2)
SET b2.roleName = 'Pilot', b2.billingOrder = 1
MERGE (carol)-[c1:ACTED_IN]->(m2)
SET c1.roleName = 'Dr. Lee', c1.billingOrder = 2
MERGE (alice)-[a2:ACTED_IN]->(m3)
SET a2.roleName = 'Detective Mai', a2.billingOrder = 1
MERGE (carol)-[:DIRECTED]->(m3)

MERGE (alice)-[ar1:RATED]->(m1)
SET ar1.score = 9.0, ar1.ratedAt = datetime('2026-10-01T10:00:00Z')
MERGE (alice)-[ar2:RATED]->(m3)
SET ar2.score = 8.0, ar2.ratedAt = datetime('2026-10-02T10:00:00Z')
MERGE (bob)-[br1:RATED]->(m1)
SET br1.score = 8.5, br1.ratedAt = datetime('2026-10-03T10:00:00Z')
MERGE (bob)-[br2:RATED]->(m2)
SET br2.score = 9.0, br2.ratedAt = datetime('2026-10-04T10:00:00Z')
MERGE (carol)-[cr1:RATED]->(m2)
SET cr1.score = 8.5, cr1.ratedAt = datetime('2026-10-05T10:00:00Z')
MERGE (carol)-[cr2:RATED]->(m4)
SET cr2.score = 9.5, cr2.ratedAt = datetime('2026-10-06T10:00:00Z');
```

Alice and Bob both rated `Graph of Stars` highly; Bob and Carol both rated `The Last Orbit` highly. Alice has not yet rated `The Last Orbit` or `Beyond the Nebula`, making them candidates for recommendation via similar users.

The shortest acting path between Alice and Carol passes through Bob and the two movies `Graph of Stars` and `The Last Orbit`:

```text
Alice --ACTED_IN--> Graph of Stars <--ACTED_IN-- Bob
Bob   --ACTED_IN--> The Last Orbit <--ACTED_IN-- Carol
```

## 9. Creating Repositories for Basic Entity Operations

Create `PersonRepository.java`:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
}
```

Create `MovieRepository.java`:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface MovieRepository extends Neo4jRepository<Movie, String> {
}
```

Repositories handle CRUD and standard aggregate operations. Recommendations, path finding, and full-text search are specialized read models; we will use `Neo4jClient` to return only the required columns.

A write service can load both endpoints, add or update relationship properties, and save the `Person` aggregate:

```java
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MovieRatingService {

    private final PersonRepository personRepository;
    private final MovieRepository movieRepository;

    public MovieRatingService(
            PersonRepository personRepository,
            MovieRepository movieRepository) {
        this.personRepository = personRepository;
        this.movieRepository = movieRepository;
    }

    @Transactional
    public Person rate(String personId, String movieId, double score) {
        Person person = personRepository.findById(personId)
            .orElseThrow(() -> new PersonNotFoundException(personId));
        Movie movie = movieRepository.findById(movieId)
            .orElseThrow(() -> new MovieNotFoundException(movieId));

        person.rate(movie, score, ZonedDateTime.now(ZoneOffset.UTC));
        return personRepository.save(person);
    }
}
```

`PersonNotFoundException` and `MovieNotFoundException` are application-defined business exceptions. Because `Person` declares `ACTED_IN`, `RATED`, and `DIRECTED`, repository operations can hydrate all mapped branches. For profiles with very many ratings or credits, consider a targeted Cypher `MERGE` updating the specific relationship or a smaller aggregate to avoid loading a huge graph just to change one score.

## 10. Movie Recommendations with Collaborative Filtering

Collaborative filtering builds on the behavior of other users. The simplified idea in this capstone:

1. Find movies that both the current user and another user rated at or above `minRating`.
2. Count distinct shared highly-rated movies to estimate taste overlap (`overlap`).
3. Keep only peers with at least `minOverlap` shared movies.
4. Fetch movies those peers rated highly that the current user has not yet rated.
5. Rank by total support, supporting peer count, and average score.

Cypher:

```cypher
MATCH (me:Person {personId: $personId})-[myRating:RATED]->(shared:Movie)
      <-[theirRating:RATED]-(neighbor:Person)
WHERE neighbor <> me
  AND myRating.score >= $minRating
  AND theirRating.score >= $minRating
WITH me, neighbor, count(DISTINCT shared) AS overlap
WHERE overlap >= $minOverlap
MATCH (neighbor)-[candidateRating:RATED]->(candidate:Movie)
WHERE candidateRating.score >= $minRating
  AND NOT EXISTS {
      MATCH (me)-[:RATED]->(candidate)
  }
WITH candidate,
     sum(overlap) AS support,
     count(DISTINCT neighbor) AS neighborCount,
     avg(candidateRating.score) AS averageScore
RETURN candidate.movieId AS movieId,
       candidate.title AS title,
       candidate.releaseYear AS releaseYear,
       support,
       neighborCount,
       averageScore
ORDER BY support DESC, averageScore DESC, title ASC
LIMIT $limit;
```

Explanation:

- `shared` represents movies rated highly by both the current user and the neighbor.
- `overlap` counts distinct shared movies, avoiding duplicate relationship counts.
- `NOT EXISTS` excludes movies the current user has already rated.
- `support` sums overlap weights across neighbors endorsing the candidate.
- `neighborCount` shows how many other users recommend the movie.
- `averageScore` is the average score given to the candidate by those neighbors.

This is an illustrative recommendation algorithm, not a trained machine learning model. In production, you can refine it with similarity weights, rating recency, popularity dampening, genres, and caps on hyper-active users' influence.

## 11. DTO for Recommendation Results

Do not return full `Movie` nodes along with all their relationships. Define a DTO:

```java
public record MovieRecommendation(
    String movieId,
    String title,
    Integer releaseYear,
    Long support,
    Long neighborCount,
    Double averageScore
) {}
```

Returned Cypher columns carry aliases matching the DTO component names. For `count()` in the Neo4j Driver, use `asLong()` to read integers. `avg()` returns a floating-point number, so use `asDouble()`.

## 12. Finding the Shortest Connection Path Between Two Actors

The path-finding problem here finds a chain of actors connected through movies they co-starred in. Each `ACTED_IN` hop links a person to a movie; a path looks like:

```text
Person -> Movie -> Person -> Movie -> Person
```

Use `shortestPath` bounded to at most 6 relationships:

```cypher
MATCH (source:Person {personId: $fromPersonId})
MATCH (target:Person {personId: $toPersonId})
MATCH path = shortestPath(
    (source)-[:ACTED_IN*1..6]-(target)
)
RETURN [n IN nodes(path) |
    CASE
        WHEN n:Person THEN {
            kind: 'PERSON',
            id: n.personId,
            label: n.name
        }
        ELSE {
            kind: 'MOVIE',
            id: n.movieId,
            label: n.title
        }
    END
] AS nodes,
[
    r IN relationships(path) |
    {
        type: type(r),
        roleName: r.roleName
    }
] AS edges,
length(path) AS hops;
```

`shortestPath` returns one unweighted shortest path by relationship count. `*1..6` bounds path length and prevents unbounded traversals. Because the pattern is undirected, Neo4j can traverse from Person to Movie and back from Movie to Person.

If no connection exists between the two people within the hop limit, the query returns no records. If `fromPersonId` and `toPersonId` are identical, the service can return a zero-hop path containing just that node without running the `*1..6` pattern.

Avoid unbounded `allShortestPaths` in public endpoints. A pair of nodes can have huge numbers of equal-length paths; when the product only needs one concise explanation, `shortestPath` is usually better.

## 13. Distinguishing Shortest Path from Weighted Path

By default, `shortestPath` minimizes relationship count (hop count). It does not automatically interpret `billingOrder`, popularity, or rating scores as edge costs.

If business logic requires a weighted path—for instance, preferring direct billing leads or paths through high-confidence movies—define an explicit cost function. You can:

- Use Cypher to compute a metric over a tightly bounded path set when the graph is small and traversal bounds are strict.
- Use Neo4j Graph Data Science (GDS) with Dijkstra or Yen's algorithm once the plugin is installed and an appropriate graph projection is created.

GDS is a separate library, not an automatic feature included simply by using Spring Data Neo4j. Verify edition, version, and plugin setup before building weighted path queries.

## 14. Path DTOs and Mapping with Neo4jClient

Define the records:

```java
import java.util.List;

public record PathNode(String kind, String id, String label) {}

public record PathEdge(String type, String roleName) {}

public record ConnectionPath(
    List<PathNode> nodes,
    List<PathEdge> edges,
    Integer hops
) {}
```

`Neo4jClient` can map the lists of maps returned by Cypher:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class MovieGraphQueries {

    private final Neo4jClient neo4jClient;

    public MovieGraphQueries(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Optional<ConnectionPath> findConnection(
            String fromPersonId,
            String toPersonId) {

        return neo4jClient.query("""
            MATCH (source:Person {personId: $fromPersonId})
            MATCH (target:Person {personId: $toPersonId})
            MATCH path = shortestPath(
                (source)-[:ACTED_IN*1..6]-(target)
            )
            RETURN [n IN nodes(path) |
                CASE
                    WHEN n:Person THEN {
                        kind: 'PERSON', id: n.personId, label: n.name
                    }
                    ELSE {
                        kind: 'MOVIE', id: n.movieId, label: n.title
                    }
                END
            ] AS nodes,
            [r IN relationships(path) |
                {type: type(r), roleName: r.roleName}
            ] AS edges,
            length(path) AS hops
            """)
            .bind(fromPersonId).to("fromPersonId")
            .bind(toPersonId).to("toPersonId")
            .fetchAs(ConnectionPath.class)
            .mappedBy((typeSystem, record) -> new ConnectionPath(
                record.get("nodes").asList(value -> new PathNode(
                    value.get("kind").asString(),
                    value.get("id").asString(),
                    value.get("label").asString()
                )),
                record.get("edges").asList(value -> new PathEdge(
                    value.get("type").asString(),
                    value.get("roleName").isNull()
                        ? null
                        : value.get("roleName").asString()
                )),
                record.get("hops").asInt()
            ))
            .one();
    }
}
```

`Optional.empty()` indicates either no path was found within the query limit or one of the two people does not exist. If the API needs to distinguish those two cases, verify both nodes exist first or return an explicit status inside the same transaction.

## 15. Creating a Full-Text Index for Movie

A full-text index lets you search terms across multiple text properties:

```cypher
CREATE FULLTEXT INDEX movieSearch IF NOT EXISTS
FOR (m:Movie)
ON EACH [m.title, m.overview];
```

The index must reach `ONLINE` state before querying. Full-text indexes use an analyzer to tokenize text; Neo4j's default analyzer is `standard-no-stop-words`. If the data is primarily Vietnamese, evaluate an appropriate analyzer and test tokenization against real content rather than blindly relying on an English-oriented analyzer.

Full-text indexes are not selected automatically by the Cypher planner like range indexes. Queries must invoke the index explicitly via `SEARCH` or the full-text procedure matching your Neo4j/Cypher version.

## 16. Searching Movies with SEARCH in Cypher 25

For Neo4j 2026.09+ and Cypher 25, use the `SEARCH` clause:

```cypher
MATCH (movie:Movie)
SEARCH movie IN (
    FULLTEXT INDEX movieSearch
    FOR $term
    LIMIT $limit
)
SCORE AS score
RETURN movie.movieId AS movieId,
       movie.title AS title,
       movie.releaseYear AS releaseYear,
       score
ORDER BY score DESC, title ASC;
```

`SCORE AS score` returns the Lucene relevance score. Higher scores generally indicate better relevance within the same query; they are not probabilities or similarity percentages. Never compare raw scores across different query strings or analyzers.

The `$term` parameter is a Lucene-syntax query string, not a Cypher literal. Parameter binding prevents input from injecting Cypher syntax, but users can still enter Lucene syntax such as phrases, `AND`, `OR`, or field prefixes. The API must decide whether to permit advanced Lucene syntax or sanitize for a simple search box.

## 17. Full-Text Procedure Compatibility on Older Versions

For Neo4j earlier than 2026.09 or applications using Cypher 5, you can use the procedure:

```cypher
CALL db.index.fulltext.queryNodes(
    'movieSearch',
    $term,
    {limit: $limit}
)
YIELD node, score
RETURN node.movieId AS movieId,
       node.title AS title,
       node.releaseYear AS releaseYear,
       score
ORDER BY score DESC, title ASC;
```

In Cypher 25, `db.index.fulltext.queryNodes()` was deprecated starting in Neo4j 2026.10 in favor of `SEARCH`. For new deployments on Cypher 25, prefer the `SEARCH` syntax; use the procedure only when compatibility with older servers or configurations is required.

## 18. DTO for Search Results

Define `MovieSearchHit.java`:

```java
public record MovieSearchHit(
    String movieId,
    String title,
    Integer releaseYear,
    Double score
) {}
```

The DAO can map `SEARCH` results using `Neo4jClient`:

```java
import java.util.List;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class MovieSearchDao {

    private final Neo4jClient neo4jClient;

    public MovieSearchDao(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public List<MovieSearchHit> search(String term, int limit) {
        return neo4jClient.query("""
            MATCH (movie:Movie)
            SEARCH movie IN (
                FULLTEXT INDEX movieSearch
                FOR $term
                LIMIT $limit
            )
            SCORE AS score
            RETURN movie.movieId AS movieId,
                   movie.title AS title,
                   movie.releaseYear AS releaseYear,
                   score
            ORDER BY score DESC, title ASC
            """)
            .bind(term).to("term")
            .bind(limit).to("limit")
            .fetchAs(MovieSearchHit.class)
            .mappedBy((typeSystem, record) -> new MovieSearchHit(
                record.get("movieId").asString(),
                record.get("title").asString(),
                record.get("releaseYear").isNull()
                    ? null
                    : record.get("releaseYear").asInt(),
                record.get("score").asDouble()
            ))
            .all()
            .stream()
            .toList();
    }
}
```

Keep Cypher aliases aligned with DTO components. `Neo4jClient` returns flat DTOs without hydrating the entire `Movie` entity graph.

## 19. Combining All Three Queries in a Service

Create a read-only service for the three use cases:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MovieDiscoveryService {

    private final MovieGraphQueries graphQueries;
    private final MovieSearchDao searchDao;
    private final MovieRecommendationDao recommendationDao;

    public MovieDiscoveryService(
            MovieGraphQueries graphQueries,
            MovieSearchDao searchDao,
            MovieRecommendationDao recommendationDao) {
        this.graphQueries = graphQueries;
        this.searchDao = searchDao;
        this.recommendationDao = recommendationDao;
    }

    @Transactional(readOnly = true)
    public List<MovieRecommendation> recommend(
            String personId,
            double minRating,
            int minOverlap,
            int limit) {
        return recommendationDao.recommend(personId, minRating, minOverlap, limit);
    }

    @Transactional(readOnly = true)
    public Optional<ConnectionPath> connection(String fromId, String toId) {
        return graphQueries.findConnection(fromId, toId);
    }

    @Transactional(readOnly = true)
    public List<MovieSearchHit> search(String term, int limit) {
        return searchDao.search(term, limit);
    }
}
```

The DAOs are injected as Spring beans; `MovieRecommendationDao` is implemented in section 20. For read-only queries, `readOnly = true` clearly expresses the transaction access mode and can support routing to read replicas when connected to a cluster via a routing URI.

## 20. DAO for Collaborative Recommendations

Create `MovieRecommendationDao.java`:

```java
import java.util.List;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class MovieRecommendationDao {

    private final Neo4jClient neo4jClient;

    public MovieRecommendationDao(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public List<MovieRecommendation> recommend(
            String personId,
            double minRating,
            int minOverlap,
            int limit) {

        return neo4jClient.query("""
            MATCH (me:Person {personId: $personId})-[myRating:RATED]->(shared:Movie)
                  <-[theirRating:RATED]-(neighbor:Person)
            WHERE neighbor <> me
              AND myRating.score >= $minRating
              AND theirRating.score >= $minRating
            WITH me, neighbor, count(DISTINCT shared) AS overlap
            WHERE overlap >= $minOverlap
            MATCH (neighbor)-[candidateRating:RATED]->(candidate:Movie)
            WHERE candidateRating.score >= $minRating
              AND NOT EXISTS {
                  MATCH (me)-[:RATED]->(candidate)
              }
            WITH candidate,
                 sum(overlap) AS support,
                 count(DISTINCT neighbor) AS neighborCount,
                 avg(candidateRating.score) AS averageScore
            RETURN candidate.movieId AS movieId,
                   candidate.title AS title,
                   candidate.releaseYear AS releaseYear,
                   support,
                   neighborCount,
                   averageScore
            ORDER BY support DESC, averageScore DESC, title ASC
            LIMIT $limit
            """)
            .bind(personId).to("personId")
            .bind(minRating).to("minRating")
            .bind(minOverlap).to("minOverlap")
            .bind(limit).to("limit")
            .fetchAs(MovieRecommendation.class)
            .mappedBy((typeSystem, record) -> new MovieRecommendation(
                record.get("movieId").asString(),
                record.get("title").asString(),
                record.get("releaseYear").isNull()
                    ? null
                    : record.get("releaseYear").asInt(),
                record.get("support").asLong(),
                record.get("neighborCount").asLong(),
                record.get("averageScore").asDouble()
            ))
            .all()
            .stream()
            .toList();
    }
}
```

In the service or controller, validate that `minRating` is between 0 and 10, `minOverlap >= 1`, and `limit` falls within a small configured cap. Never allow clients to request thousands of recommendations in a single call.

## 21. Reading Seed Results and Interpreting Recommendations

With the sample data:

- Alice and Bob both rated `Graph of Stars` at 8 or higher.
- Bob and Carol both rated `The Last Orbit` at 8 or higher.
- Bob rated `The Last Orbit` 9; Carol rated `Beyond the Nebula` 9.5.
- Alice has not rated either of those two movies.

When calling recommendations for Alice with `minRating = 8` and `minOverlap = 1`, the query can recommend `The Last Orbit` via Bob. `Beyond the Nebula` requires a neighbor with overlap with Alice who rated that movie; in the current seed, Carol has no direct overlap with Alice, so that movie is not recommended under this simple rule.

This illustrates how the algorithm depends on interaction density. New users or sparse rating graphs may yield zero recommendations. Production systems usually need fallbacks such as popular movies, new releases, shared genres, or similar content.

## 22. Limitations and Improvements to the Recommendation Algorithm

The capstone query prioritizes clarity over being a complete ranking algorithm. Potential improvements include:

| Improvement area | Approach |
|---|---|
| Similarity score | Use cosine similarity or Pearson correlation over shared rating vectors |
| Dampening hyper-active neighbors | Down-weight neighbors with too many ratings or apply inverse frequency weighting |
| Content-based fallback | Compare genres, keywords, or embeddings of movies the user liked |
| Recency | Up-weight recent ratings |
| Diversity | Limit movies from the same genre or franchise in top results |
| Cold start | Use popular movies, new releases, or onboarding preferences |
| Rating history | Promote `RATED` to a `Rating` node if multiple rating events are needed |

If a Person–Movie pair can have multiple `RATED` relationships, queries must identify the current rating or aggregate by explicit rules. Never allow duplicate relationships to inflate support artificially.

A simple content-based fallback can rely on the genres of movies the user rated highly:

```cypher
MATCH (me:Person {personId: $personId})-[rating:RATED]->(liked:Movie)
      -[:IN_GENRE]->(genre:Genre)<-[:IN_GENRE]-(candidate:Movie)
WHERE rating.score >= $minRating
  AND NOT EXISTS {
      MATCH (me)-[:RATED]->(candidate)
  }
WITH candidate, count(DISTINCT genre) AS sharedGenres
RETURN candidate.movieId AS movieId,
       candidate.title AS title,
       sharedGenres
ORDER BY sharedGenres DESC, title ASC
LIMIT $limit;
```

This query needs no peer ratings; it matches movies sharing genres with movies the user enjoyed. It works when new users lack sufficient overlap for collaborative filtering. In production, blend both sources via a clear ranking policy and avoid showing the same movie twice.

## 23. Protecting Queries and Limiting Resources

All three endpoints accept client input, so validate inputs carefully:

- Recommendations: `minRating` from 0 to 10, positive `minOverlap`, capped `limit`.
- Path: non-blank source/target IDs, fixed path bounds in Cypher, never allow clients to pass arbitrary relationship types.
- Full-text search: maximum query string length, small `limit`, explicit handling of permitted Lucene syntax.

Bind every value through parameters; never concatenate `personId`, keywords, or limits into Cypher strings. Labels, relationship types, and index names are query/schema structure and should stay fixed in code.

Set appropriate transaction/query timeouts, rate-limit heavy graph endpoints, and use DTOs to bound responses. Run `PROFILE` on production-like data to inspect cardinality, DB hits, and intermediate row counts. `LIMIT` caps returned rows, but it does not automatically guarantee the preceding traversal is cheap.

## 24. Testing All Three Features

Integration tests should run against a real Neo4j instance or a test environment compatible with the deployed Cypher syntax and indexes.

**Recommendations:**

1. Seed a user with one or more highly rated movies.
2. Create a neighbor with shared movies and a highly rated candidate movie.
3. Verify movies already rated by the current user do not appear.
4. Verify `support`, `neighborCount`, and `averageScore` are accurate and ordering is deterministic.
5. Verify a new user lacking sufficient overlap returns an empty list or uses a fallback.

**Path finding:**

1. Create two actors in the same movie and verify a path with two nodes and one edge.
2. Create a chain of three actors linked across two movies and verify hop count.
3. Create two disconnected people and verify `Optional.empty()`.
4. Test identical source/target and maximum path limits.
5. Verify the DTO returns only required node names, IDs, and relationship types/properties.

**Full-text search:**

1. Create the full-text index and wait for `ONLINE` status.
2. Search for terms present in `title` and terms present only in `overview`.
3. Test phrase searches and Lucene syntax if enabled.
4. Verify scores are numeric and results sort by descending score.
5. Test `limit` and zero-match searches.

Do not assert only result counts. Verify the exact nodes, paths, movies, DTO aliases, and ranking order.

## 25. Common Pitfalls

| Symptom | Possible cause | Fix |
|---|---|---|
| No recommendations returned | User has no shared movies or overlap threshold is too high | Check rating data, lower thresholds sensibly, or add a cold-start fallback |
| Already-rated movies still appear | Missing `NOT EXISTS` filter | Exclude candidates with an existing `RATED` edge from the current user |
| Abnormally high support | Duplicate `RATED` relationships between the same person/movie pair | Enforce single-current-rating invariant or promote rating history to nodes |
| No connection path found | No path within hop limit or missing `ACTED_IN` data | Check relationship direction/type and path length bounds |
| Path query consumes excessive resources | Unbounded traversal or `allShortestPaths` on a large graph | Cap hops and return one shortest path when sufficient |
| Full-text query finds no movies | Index not `ONLINE`, wrong index name, or property unindexed | Check `SHOW FULLTEXT INDEXES` and schema |
| `SEARCH` unsupported | Older Neo4j/Cypher version | Use Cypher 5-compatible full-text procedure or upgrade |
| DTO has null fields | Alias mismatches component or query omits column | Match `RETURN` aliases against the mapper |
| Score interpreted as percentage | Confusing relevance score with probability | Use score solely for relative ranking within the same query |
| Query slow despite small `LIMIT` | Many candidates scanned before limit | Bound traversal, filter early, index roots, and inspect `PROFILE` |

## 26. Capstone Completion Workflow

1. Create node models `Person`, `Movie`, and `Genre` with business IDs and `@Version`.
2. Create `ActingCredit` and `MovieRating` using `@RelationshipProperties`, `@TargetNode`, and `@RelationshipId`.
3. Create uniqueness constraints for `personId`, `movieId`, and `genreId`.
4. Create the `movieSearch` full-text index on `Movie.title` and `Movie.overview`.
5. Seed a small graph with people, movies, acting credits, and ratings for testing.
6. Create repositories for entity CRUD operations.
7. Write the collaborative filtering query and map `MovieRecommendation`.
8. Write the hop-bounded shortest path query and map `ConnectionPath`.
9. Write the full-text query for your Cypher version and map `MovieSearchHit`.
10. Group all three features in a read-only service and validate parameters at the API boundary.
11. Write integration tests verifying results, ranking, paths, index state, and empty cases.
12. Use `PROFILE` with larger datasets to evaluate query cost before deploying.

## 27. Key Takeaways

Recommendations, path finding, and full-text search are three distinct ways to leverage a graph. Collaborative filtering finds peers with shared ratings and recommends movies they liked that the current user hasn't seen. `shortestPath` finds a path with the fewest relationships within a hop bound; it is not a weighted path algorithm. Full-text indexes use Lucene to match tokens across text properties and return relevance scores for ranking.

In Spring Data Neo4j, use `@Node` for independent entities, `@RelationshipProperties` for edge data, and `@Version` for optimistic locking. For specialized queries, `Neo4jClient` lets you bind parameters, control Cypher, and map records into DTOs without hydrating the entire graph. Always manage constraints and indexes via schema migrations, bound queries, test against real Neo4j, and measure with `PROFILE` before shipping the capstone to production.

## References

- [Spring Data Neo4j – Object Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping.html)
- [Spring Data Neo4j – Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Neo4j Cypher Manual – Shortest paths](https://neo4j.com/docs/cypher-manual/current/patterns/shortest-paths/)
- [Neo4j Cypher Manual – Full-text indexes](https://neo4j.com/docs/cypher-manual/current/indexes/search-indexes/full-text-indexes/)
- [Neo4j Graph Data Science – Path finding](https://neo4j.com/docs/graph-data-science/current/algorithms/pathfinding/)
