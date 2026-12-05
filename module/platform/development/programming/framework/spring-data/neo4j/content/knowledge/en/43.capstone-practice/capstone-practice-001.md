# Analyzing Business Questions on a Movie–Actor–Rating Graph

This capstone requires building a data slice for a movie discovery platform using Spring Data Neo4j (SDN). You will model movies, production crew members, genres, users, and ratings as a graph; then translate product questions into Cypher, map results to DTOs, and verify everything against a real Neo4j instance.

The focus is on how to reason from business requirements to graph patterns. The question "which movies has this actor appeared in?" requires a specific traversal; the question "which movies are highest-rated?" requires aggregation and a minimum rating count threshold; the question "recommend movies for a user" requires excluding movies they have already rated and avoiding double-counting similar users. SDN provides repositories, mapping, and transactions; Cypher determines what data is matched and aggregated.

## 1. Product Context and Objectives

A movie streaming service wants to help users discover content through the following questions:

1. Which movies has an actor appeared in, and in what roles?
2. Which movies are highest-rated within a given genre and year range, with a minimum number of ratings?
3. Which actors frequently appear together with another actor?
4. Which movies can be recommended to a user based on other users who highly rated the same movies they enjoyed?

The data includes movies, actors/directors, genres, users, and rating scores. The goal of the capstone is to create an extensible graph model, queries with clear semantics, and a testable persistence layer.

## 2. Graph Domain Design

Use the following nodes and relationships:

| Component | Label/type | Typical properties | Role |
| --- | --- | --- | --- |
| Movie | Movie | id, title, releaseYear, runtimeMinutes | Content to be discovered |
| Person | Person | id, name, birthYear | Actor, director, or filmmaker |
| User | User | id, displayName, createdAt | Person submitting ratings |
| Genre | Genre | id, name | Movie classification group |
| Acting | ACTED_IN | characterName, billingOrder | Person appearing in a movie in a role |
| Directing | DIRECTED | — | Person directing a movie |
| Classification | IN_GENRE | — | Movie belongs to a genre |
| Rating | RATED | score, ratedAt | User rates a movie |

General graph pattern:

~~~mermaid
flowchart LR
    P["Person"] -->|"ACTED_IN"| M["Movie"]
    D["Person"] -->|"DIRECTED"| M
    M -->|"IN_GENRE"| G["Genre"]
    U["User"] -->|"RATED: score, ratedAt"| M
~~~

A Person can be both an actor and a director. There is no need to create two node labels Actor and Director if they represent the same individual and share the same identity. Roles are expressed by relationship types.

The ACTED_IN relationship has properties characterName and billingOrder, so it needs to be modeled as relationship properties when mapped with SDN. The RATED relationship also has score and ratedAt; this is domain data on the edge, not a property of Movie or User.

### 2.1. Modeling Decisions to Document

Before writing entities, clearly establish:

- id is a stable identifier managed by the application.
- releaseYear is an integer; score is an integer from 1 to 5 for the exercise dataset.
- A Person can have multiple ACTED_IN relationships to multiple Movies.
- A Movie can have multiple Genres.
- A User has at most one current rating for a Movie in the exercise model.
- Updating a rating is an upsert operation on score and timestamp, without creating an additional RATED relationship.
- Movies with no ratings still exist and do not appear in the top-rated list that requires a minimum number of ratings.

If the system needs to store a history of rating score changes, a single current RATED relationship is not sufficient. In that case, model Rating as a node with its own ID and relationships from User to Rating and from Rating to Movie; each score change can create a historical event.

## 3. Initial Constraints and Indexes

Create uniqueness constraints for business IDs:

~~~cypher
CREATE CONSTRAINT movie_id_unique IF NOT EXISTS
FOR (movie:Movie)
REQUIRE movie.id IS UNIQUE;

CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (person:Person)
REQUIRE person.id IS UNIQUE;

CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (user:User)
REQUIRE user.id IS UNIQUE;

CREATE CONSTRAINT genre_id_unique IF NOT EXISTS
FOR (genre:Genre)
REQUIRE genre.id IS UNIQUE;

CREATE CONSTRAINT genre_name_unique IF NOT EXISTS
FOR (genre:Genre)
REQUIRE genre.name IS UNIQUE;
~~~

Constraints protect node identity and provide backing indexes for looking up nodes by ID. If the application frequently searches for movies by title, consider a range/text/full-text index based on the actual search pattern. Do not create an index for every property just because the property exists.

The constraint on Genre.name assumes genre names are canonical and unique. If the system supports multiple languages or duplicate display names, use a unique slug/normalizedName or query by Genre.id instead of forcing display names to be unique.

With the model of one current RATED relationship per User–Movie pair, write using MERGE on the two identified nodes:

~~~cypher
MATCH (user:User {id: $userId})
MATCH (movie:Movie {id: $movieId})
MERGE (user)-[rating:RATED]->(movie)
SET rating.score = $score,
    rating.ratedAt = datetime()
RETURN rating
~~~

MERGE ensures repeated upsert operations do not create a new relationship if the pair of nodes already has a matching edge. This is an application write convention; uniqueness constraints on User.id and Movie.id do not automatically enforce uniqueness for a relationship's endpoint pair. If stronger data-level guarantees are needed or multiple ratings must be stored, consider turning Rating into a node with a unique ratingId.

## 4. Idempotent Sample Data Loading

Use MERGE on stable keys so that seeding can be run multiple times without duplicating nodes:

~~~cypher
MERGE (actor:Person {id: $actorId})
SET actor.name = $actorName

MERGE (movie:Movie {id: $movieId})
SET movie.title = $title,
    movie.releaseYear = $releaseYear

MERGE (actor)-[credit:ACTED_IN]->(movie)
SET credit.characterName = $characterName,
    credit.billingOrder = $billingOrder
~~~

To add a director:

~~~cypher
MATCH (director:Person {id: $directorId})
MATCH (movie:Movie {id: $movieId})
MERGE (director)-[:DIRECTED]->(movie)
~~~

To add a genre:

~~~cypher
MATCH (movie:Movie {id: $movieId})
MERGE (genre:Genre {id: $genreId})
SET genre.name = $genreName
MERGE (movie)-[:IN_GENRE]->(genre)
~~~

To save a rating:

~~~cypher
MATCH (user:User {id: $userId})
MATCH (movie:Movie {id: $movieId})
MERGE (user)-[rating:RATED]->(movie)
SET rating.score = $score,
    rating.ratedAt = datetime()
~~~

In the application, validate that score is from 1 to 5 before writing. Endpoint nodes must be created or found beforehand; if MATCH does not find User or Movie, the query creates no relationship. Place write steps belonging to the same use case inside a transaction when atomicity is required.

## 5. Mapping Nodes and Relationships with SDN

Use application-assigned IDs to keep the examples readable. The entities below form the core of the mapping; add constructors, accessors, equals/hashCode, and validation according to project standards.

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    private String id;

    private String title;
    private Integer releaseYear;
    private Integer runtimeMinutes;

    protected Movie() {
    }

    public Movie(
            String id,
            String title,
            Integer releaseYear,
            Integer runtimeMinutes) {
        this.id = id;
        this.title = title;
        this.releaseYear = releaseYear;
        this.runtimeMinutes = runtimeMinutes;
    }

    public String getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public Integer getReleaseYear() {
        return releaseYear;
    }
}
~~~

Person owns outgoing acting credits pointing to Movie:

~~~java
import java.util.HashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;
    private Integer birthYear;

    @Relationship(
        type = "ACTED_IN",
        direction = Relationship.Direction.OUTGOING
    )
    private Set<ActingCredit> actingCredits = new HashSet<>();

    protected Person() {
    }

    public String getId() {
        return id;
    }

    public Set<ActingCredit> getActingCredits() {
        return actingCredits;
    }
}
~~~

Relationship properties store role details and the target Movie:

~~~java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class ActingCredit {

    @RelationshipId
    private Long id;

    private String characterName;
    private Integer billingOrder;

    @TargetNode
    private Movie movie;

    protected ActingCredit() {
    }

    public Movie getMovie() {
        return movie;
    }

    public String getCharacterName() {
        return characterName;
    }

    public Integer getBillingOrder() {
        return billingOrder;
    }
}
~~~

User can map the RATED relationship following the same principle:

~~~java
import java.util.HashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("User")
public class AppUser {

    @Id
    private String id;

    private String displayName;

    @Relationship(
        type = "RATED",
        direction = Relationship.Direction.OUTGOING
    )
    private Set<MovieRating> ratings = new HashSet<>();

    protected AppUser() {
    }
}
~~~

~~~java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class MovieRating {

    @RelationshipId
    private Long id;

    private Integer score;
    private java.time.Instant ratedAt;

    @TargetNode
    private Movie movie;

    protected MovieRating() {
    }
}
~~~

SDN uses @RelationshipId for the internal identity of relationship properties. Do not use this value as a business ID. For reporting queries, there is no need to hydrate the entire entity graph; DTOs are usually a cleaner and more economical choice.

## 6. Translating Business Questions into Query Contracts

Before writing Cypher, describe the input and output of each question:

| Use case | Input | Output | Rules |
| --- | --- | --- | --- |
| Filmography | personId | Movies, release year, character role | Sort newest movies first |
| Top-rated movies | genre, fromYear, toYear, minimumRatings, page | Average score, rating count | Include only movies meeting the rating threshold |
| Co-actors | personId, page | People who acted together and shared movie count | Count each movie once |
| Recommendations | userId, minimumLikedScore, minimumPeers, limit | Movies not yet rated by user, supporting peer count | Do not recommend movies already RATED by user |

The queries below use parameter binding. Do not concatenate input values directly into Cypher strings.

## 7. Use Case 1: Movies of an Actor

Question: "Which movies has the actor with the given ID appeared in, and what roles did they play?"

Cypher:

~~~cypher
MATCH (person:Person {id: $personId})
      -[credit:ACTED_IN]->
      (movie:Movie)
RETURN movie.id AS movieId,
       movie.title AS title,
       movie.releaseYear AS releaseYear,
       credit.characterName AS characterName,
       credit.billingOrder AS billingOrder
ORDER BY movie.releaseYear DESC, movie.title ASC
~~~

The query returns one record per acting credit. This is a per-movie DTO, not a Person entity with collections to hydrate.

Example DTO:

~~~java
public record FilmographyItem(
    String movieId,
    String title,
    Integer releaseYear,
    String characterName,
    Integer billingOrder
) {}
~~~

Results need a stable ordering. If the actor has no credits, the query returns an empty list. If a person appears in the same movie in multiple roles and the domain allows multiple credits, each credit can be a separate record; decide clearly whether to group by Movie.

## 8. Use Case 2: Highest-Rated Movies with Enough Ratings

Question: "Within the selected genre and year range, which movies have a high average score, counting only movies with at least N ratings?"

Cypher:

~~~cypher
MATCH (movie:Movie)-[:IN_GENRE]->(:Genre {name: $genre})
WHERE movie.releaseYear >= $fromYear
  AND movie.releaseYear <= $toYear
WITH DISTINCT movie
MATCH (:User)-[rating:RATED]->(movie)
WITH movie,
     avg(rating.score) AS averageScore,
     count(rating) AS ratingCount
WHERE ratingCount >= $minimumRatings
RETURN movie.id AS movieId,
       movie.title AS title,
       movie.releaseYear AS releaseYear,
       averageScore AS averageScore,
       ratingCount AS ratingCount
ORDER BY averageScore DESC,
         ratingCount DESC,
         title ASC
SKIP $skip
LIMIT $limit
~~~

The minimumRatings threshold reduces bias from movies with only a few ratings. Secondary sorting by ratingCount and title makes ordering more deterministic when average scores are tied.

DTO:

~~~java
public record TopRatedMovie(
    String movieId,
    String title,
    Integer releaseYear,
    Double averageScore,
    Long ratingCount
) {}
~~~

Business notes:

- Movies with no ratings must not be included in this result.
- count(rating) counts rating relationships; if the data contains duplicate RATED relationships due to a faulty import, clean them up or fix the upsert process.
- If a movie belongs to multiple genres and the query expands with additional patterns, check for the risk of duplicating ratings before calculating the average.
- If scores are stored as decimals, define rounding rules clearly at the DTO/API layer rather than rounding before sorting.

## 9. Use Case 3: Frequent Co-Actors

Question: "Who has acted alongside actor X the most?"

Cypher:

~~~cypher
MATCH (actor:Person {id: $personId})
      -[:ACTED_IN]->
      (movie:Movie)
      <-[:ACTED_IN]-
      (coActor:Person)
WHERE coActor.id <> actor.id
RETURN coActor.id AS personId,
       coActor.name AS name,
       count(DISTINCT movie) AS sharedMovieCount
ORDER BY sharedMovieCount DESC, name ASC
SKIP $skip
LIMIT $limit
~~~

count(DISTINCT movie) counts distinct shared movies, avoiding counting the same Movie multiple times if there are multiple paths or duplicate credits. If you want to count shared roles instead of shared movies, change the aggregation and document the semantics clearly.

Do not return the entire path if the client only needs the actor's name and shared movie count. DTO projection limits data transferred over Bolt and reduces graph mapping overhead.

## 10. Use Case 4: Movie Recommendations Based on Similar Users

The exercise uses a simple collaborative filtering approach:

1. Retrieve movies that the current user rated at or above minimumLikedScore.
2. Find peers who also rated at least one movie in that set highly.
3. Find other movies that those peers rated highly.
4. Exclude movies the current user has already rated.
5. Count distinct peers supporting each candidate and compute the average score from those peers.
6. Keep only candidates with at least minimumPeers peers.

Cypher:

~~~cypher
MATCH (user:User {id: $userId})
      -[myRating:RATED]->
      (liked:Movie)
WHERE myRating.score >= $minimumLikedScore

MATCH (peer:User)-[peerLike:RATED]->(liked)
WHERE peer.id <> user.id
  AND peerLike.score >= $minimumLikedScore

WITH DISTINCT user, peer

MATCH (peer)-[peerRating:RATED]->(candidate:Movie)
WHERE peerRating.score >= $minimumLikedScore
  AND NOT EXISTS {
      MATCH (user)-[:RATED]->(candidate)
  }

WITH DISTINCT candidate, peer, peerRating
WITH candidate,
     count(DISTINCT peer) AS peerCount,
     avg(peerRating.score) AS peerAverageScore
WHERE peerCount >= $minimumPeers
RETURN candidate.id AS movieId,
       candidate.title AS title,
       candidate.releaseYear AS releaseYear,
       peerCount AS peerCount,
       peerAverageScore AS peerAverageScore
ORDER BY peerCount DESC,
         peerAverageScore DESC,
         title ASC
LIMIT $limit
~~~

WITH DISTINCT user, peer removes duplicate paths that cause the same peer to be matched through multiple liked movies. WITH DISTINCT candidate, peer, peerRating ensures each peer-rating relationship contributes only once per candidate before aggregation.

The query assumes each User–Movie pair has only one current RATED relationship. The write path must use MERGE on the two identified endpoints; legacy data with multiple RATED edges for the same pair needs reconciliation. This is a basic recommendation approach, not a full-fledged recommendation algorithm: it does not yet account for weighted similarity, popularity, recency, genres, or cold-start.

If the user has no positive ratings yet, the query finds no peers and returns an empty list. Define a product fallback—such as top-rated movies in popular genres or a list of new releases—instead of silently returning ungrounded results.

## 11. Putting Queries into an SDN Repository

The queries above return scalar columns with aliases matching the component names in Java records. Declare DTOs for each use case:

~~~java
public record CoActorSummary(
    String personId,
    String name,
    Long sharedMovieCount
) {}

public record RecommendationItem(
    String movieId,
    String title,
    Integer releaseYear,
    Long peerCount,
    Double peerAverageScore
) {}
~~~

The repository can be declared as follows:

~~~java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface MovieInsightsRepository
        extends Neo4jRepository<Movie, String> {

    @Query("""
        MATCH (person:Person {id: $personId})
              -[credit:ACTED_IN]->
              (movie:Movie)
        RETURN movie.id AS movieId,
               movie.title AS title,
               movie.releaseYear AS releaseYear,
               credit.characterName AS characterName,
               credit.billingOrder AS billingOrder
        ORDER BY movie.releaseYear DESC, movie.title ASC
        """)
    List<FilmographyItem> findFilmography(
        @Param("personId") String personId
    );

    @Query("""
        MATCH (movie:Movie)-[:IN_GENRE]->(:Genre {name: $genre})
        WHERE movie.releaseYear >= $fromYear
          AND movie.releaseYear <= $toYear
        WITH DISTINCT movie
        MATCH (:User)-[rating:RATED]->(movie)
        WITH movie,
             avg(rating.score) AS averageScore,
             count(rating) AS ratingCount
        WHERE ratingCount >= $minimumRatings
        RETURN movie.id AS movieId,
               movie.title AS title,
               movie.releaseYear AS releaseYear,
               averageScore AS averageScore,
               ratingCount AS ratingCount
        ORDER BY averageScore DESC,
                 ratingCount DESC,
                 title ASC
        SKIP $skip
        LIMIT $limit
        """)
    List<TopRatedMovie> findTopRated(
        @Param("genre") String genre,
        @Param("fromYear") int fromYear,
        @Param("toYear") int toYear,
        @Param("minimumRatings") long minimumRatings,
        @Param("skip") long skip,
        @Param("limit") long limit
    );

    @Query("""
        MATCH (actor:Person {id: $personId})
              -[:ACTED_IN]->
              (movie:Movie)
              <-[:ACTED_IN]-
              (coActor:Person)
        WHERE coActor.id <> actor.id
        RETURN coActor.id AS personId,
               coActor.name AS name,
               count(DISTINCT movie) AS sharedMovieCount
        ORDER BY sharedMovieCount DESC, name ASC
        SKIP $skip
        LIMIT $limit
        """)
    List<CoActorSummary> findCoActors(
        @Param("personId") String personId,
        @Param("skip") long skip,
        @Param("limit") long limit
    );

    @Query("""
        MATCH (user:User {id: $userId})
              -[myRating:RATED]->
              (liked:Movie)
        WHERE myRating.score >= $minimumLikedScore
        MATCH (peer:User)-[peerLike:RATED]->(liked)
        WHERE peer.id <> user.id
          AND peerLike.score >= $minimumLikedScore
        WITH DISTINCT user, peer
        MATCH (peer)-[peerRating:RATED]->(candidate:Movie)
        WHERE peerRating.score >= $minimumLikedScore
          AND NOT EXISTS {
              MATCH (user)-[:RATED]->(candidate)
          }
        WITH DISTINCT candidate, peer, peerRating
        WITH candidate,
             count(DISTINCT peer) AS peerCount,
             avg(peerRating.score) AS peerAverageScore
        WHERE peerCount >= $minimumPeers
        RETURN candidate.id AS movieId,
               candidate.title AS title,
               candidate.releaseYear AS releaseYear,
               peerCount AS peerCount,
               peerAverageScore AS peerAverageScore
        ORDER BY peerCount DESC,
                 peerAverageScore DESC,
                 title ASC
        LIMIT $limit
        """)
    List<RecommendationItem> recommendForUser(
        @Param("userId") String userId,
        @Param("minimumLikedScore") int minimumLikedScore,
        @Param("minimumPeers") long minimumPeers,
        @Param("limit") long limit
    );
}
~~~

This is an illustrative repository; place the DTO records in a package accessible to the project and verify custom result mapping with integration tests. If your SDN version or project projection conventions require different constructors or annotations, adjust according to the API in use.

For queries returning DTOs, aliases form the contract between Cypher and the constructor. Changing an alias without updating the DTO can break mapping or produce missing values. Also test null handling and numeric types.

## 12. Service Layer and Input Validation

The service should validate inputs, invoke the repository, and enforce application rules such as page size limits:

~~~java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class MovieDiscoveryService {

    private final MovieInsightsRepository repository;

    public MovieDiscoveryService(MovieInsightsRepository repository) {
        this.repository = repository;
    }

    public List<TopRatedMovie> topRated(
            String genre,
            int fromYear,
            int toYear,
            long minimumRatings,
            long page,
            long size) {

        if (genre == null || genre.isBlank()) {
            throw new IllegalArgumentException("genre is required");
        }
        if (fromYear > toYear) {
            throw new IllegalArgumentException("invalid year range");
        }
        if (minimumRatings < 1) {
            throw new IllegalArgumentException("minimumRatings must be positive");
        }
        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException("invalid page request");
        }

        long skip = Math.multiplyExact(page, size);
        return repository.findTopRated(
            genre, fromYear, toYear, minimumRatings, skip, size
        );
    }
}
~~~

Math.multiplyExact catches overflow when page and size are too large. In a real API, translate validation errors into structured 400 responses; do not include raw Cypher or database connection details in error responses.

Read queries can be invoked through the service without holding a long transaction for the entire request if there is only a single read operation. If a use case requires multiple consistent operations, define a transaction boundary and keep it short.

Example service writing a rating using Neo4jClient inside a transaction:

~~~java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RatingCommandService {

    private final Neo4jClient neo4jClient;

    public RatingCommandService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public void rateMovie(String userId, String movieId, int score) {
        if (score < 1 || score > 5) {
            throw new IllegalArgumentException("score must be from 1 to 5");
        }

        neo4jClient.query("""
                MATCH (user:User {id: $userId})
                MATCH (movie:Movie {id: $movieId})
                MERGE (user)-[rating:RATED]->(movie)
                SET rating.score = $score,
                    rating.ratedAt = datetime()
                """)
            .bind(userId).to("userId")
            .bind(movieId).to("movieId")
            .bind(score).to("score")
            .run();
    }
}
~~~

The public method is invoked through the Spring bean so the transaction interceptor works. If User or Movie does not exist, the two MATCH clauses create no relationship and the query writes nothing; the API should check this case to return an appropriate domain error. If an audit event must also be recorded in the same use case, chain that operation within the same method/transaction.

## 13. Testing Against a Real Neo4j Instance

Use repository tests with a real Neo4j instance, such as Testcontainers, to verify Cypher and mapping. The minimum fixture should include:

- At least three Movies across different years.
- Two Persons with ACTED_IN credits on the same Movie.
- One Person with no credits.
- Two Genres to test genre filtering.
- Multiple Users rating Movies with different scores.
- One Movie with no ratings.
- One User with no ratings yet to test cold-start.

Key assertions:

| Use case | Fixture to verify | Assertion |
| --- | --- | --- |
| Filmography | Actor with multiple movies and roles | Correct Movie, characterName, and ordering |
| Top-rated | Movie with high score but few ratings; movie with enough ratings | Movies below threshold are excluded |
| Co-actors | Two actors appearing together in multiple movies | Counts distinct Movies, excludes the actor themselves |
| Recommendation | Two peers liking the same movie and rating a candidate | Candidate has accurate peerCount, excludes movies rated by user |
| Upsert rating | Submit same user/movie multiple times | Only one current rating remains per write convention |
| Empty case | Person/User with no relationships | Returns empty collection, no mapping error |

Example test for filmography:

~~~java
@Test
void returnsFilmographyWithActingCreditProperties() {
    List<FilmographyItem> result =
        repository.findFilmography("person-actor-1");

    assertEquals(2, result.size());
    assertEquals("movie-2024", result.get(0).movieId());
    assertEquals("Detective", result.get(0).characterName());
}
~~~

The top-rated test example should create one movie with a high average but only one rating and one movie with a lower average that meets minimumRatings. The assertion must prove the query prioritizes the average score within the qualifying set rather than picking the movie with a single highest vote.

Do not mock the repository in tests meant to prove Cypher correctness. Mocking remains appropriate for unit tests of service validation and error handling.

## 14. Verifying Performance and Aggregation Correctness

Run EXPLAIN first to see whether the planner expects to use indexes or scans. Run PROFILE on a sufficiently large test dataset to observe Rows, DB Hits, and traversal/aggregation operators.

Points to inspect:

- Are starting nodes Person, Movie, User, and Genre looked up through appropriate indexes?
- Does the co-actor query expand from the Person with the selective ID first?
- Does the top-rated query multiply rating counts when adding genre patterns or multiple collections?
- Does the recommendation query deduplicate peers before counting and computing averages?
- Do sort, aggregation, and pagination process too many intermediate rows?
- Are results still correct when the same actor/movie pair has duplicate credit data from an import?

Indexes do not fix incorrect semantics. If a query duplicates each rating across multiple patterns, averages and counts can be wrong even when the query runs fast. Ensure correct cardinality first, then optimize the execution plan.

Do not use PROFILE with write queries on shared data because PROFILE executes the query. Run it only on fixtures or safe environments.

## 15. Pagination and API Contract

Illustrative endpoints for the product:

| HTTP | Endpoint | Result |
| --- | --- | --- |
| GET | /api/people/{personId}/filmography | List of movies and roles |
| GET | /api/movies/top-rated | Movies by genre, year range, minimumRatings |
| GET | /api/people/{personId}/co-actors | Co-actors |
| GET | /api/users/{userId}/recommendations | Recommended movies for user |
| PUT | /api/users/{userId}/ratings/{movieId} | Create or update rating |

For paginated endpoints, cap page size in the service/API. Use deterministic ordering in Cypher to prevent results from shifting arbitrarily across calls. If data changes continuously, offset pagination can shift results between pages; for large datasets, consider keyset pagination on the sort fields.

Do not return the entire graph to the API simply because the database is a graph. Use per-use-case DTOs and avoid loading relationship branches that the screen does not use.

## 16. Security and Data Integrity

- Use parameter binding for all input values; do not concatenate input into Cypher strings.
- Authenticate users before writing ratings or querying personal data.
- Only allow users to update their own ratings, except for admin roles.
- Validate score, year range, page size, and IDs before calling the repository.
- Use uniqueness constraints for node IDs.
- Use MERGE on the User–Movie pair to upsert the current rating.
- Do not log tokens, passwords, or sensitive review content.
- Grant least-privilege Neo4j permissions to the application account; use separate credentials for migrations/admin tasks.
- Limit review size and result counts to prevent resource abuse.

## 17. Tasks to Complete

Complete the capstone in order:

1. Draw the graph model and document the semantics of each node/relationship.
2. Create uniqueness constraints and indexes genuinely needed by queries.
3. Write entities Movie, Person, User, and relationship properties for ACTED_IN/RATED.
4. Create seed data that can be run repeatedly without duplicating nodes/relationships.
5. Write DTOs for filmography, top-rated, co-actors, and recommendations.
6. Write repository custom Cypher for the four business questions.
7. Write service validation and page size rules.
8. Write an API or command-line adapter calling the service.
9. Write repository integration tests against a real Neo4j instance.
10. Verify empty cases, missing ratings, duplicate data, and cold-start scenarios.
11. Run EXPLAIN/PROFILE with a larger dataset and document observations.
12. Write instructions for running the application, loading fixtures, and invoking each use case.

## 18. Acceptance Criteria and Rubric

| Criterion | Weight | Evidence |
| --- | ---: | --- |
| Graph model | 15% | Nodes, relationship directions, and relationship properties match the domain |
| Schema and data | 10% | Constraints, idempotent seed, no unintended duplicates |
| Cypher correctness | 25% | Four questions return accurate result sets and aggregations |
| SDN mapping/repository | 15% | Entity mapping, DTO aliases, and repository methods work |
| Transactions and validation | 10% | Controlled rating upsert, valid inputs, clear boundaries |
| Integration testing | 15% | Real Neo4j, multi-case fixtures, meaningful assertions |
| Performance reasoning | 10% | Plan, index, and cardinality explanation based on metrics |

The capstone meets requirements when:

- All four use cases run with sample data.
- The top-rated query excludes movies without enough ratings.
- The co-actor query does not return the input actor themselves.
- Recommendations do not suggest movies the user already rated and do not double-count peers.
- Relationship properties of ACTED_IN are returned accurately.
- Repository tests run against a real Neo4j instance.
- All queries use parameter binding.
- Notes are included on indexes, execution plans, and limitations of the recommendation algorithm.

## 19. Post-Capstone Extensions

Once the core works, you can extend it with:

- Rating history using a Rating node instead of a single current RATED relationship.
- Weighted recommendations based on similarity, recency, and genre preference.
- Distinguishing lead/supporting actors via billingOrder.
- Finding connection paths between two people in the film industry.
- Full-text search on title, synopsis, and person name.
- Keyset pagination for filmography and co-actors.
- Caching popular aggregates and invalidation when ratings change.
- Measuring p95/p99 query latency on data with production-like degree and cardinality.

Each extension needs its own business question, query contract, fixtures, and acceptance criteria. Avoid adding graph traversals solely to make the model more complex when the product does not need that answer.

## 20. Self-Assessment Exercises

1. Why is Person suitable for representing both Actor and Director?
2. When should data live on a relationship rather than a node?
3. Why does ACTED_IN need relationship properties?
4. Why doesn't a uniqueness constraint on Movie.id automatically guarantee a single RATED relationship per User–Movie pair?
5. Why does top-rated need minimumRatings?
6. How does count(DISTINCT movie) differ from count(movie) in the co-actor query?
7. How does the recommendation query exclude candidates the user has already rated?
8. Why is it necessary to deduplicate peers before counting supporting users?
9. When should Rating be promoted from a relationship to a node?
10. Why are DTOs better suited than entity graphs for reporting queries?
11. Which fixtures are needed to test cold-start and empty relationships?
12. How do you verify query correctness before optimizing with indexes?

When finished, you have a Spring Data Neo4j application slice capable of answering product questions on a movie–actor–rating graph. More importantly, you have practiced the full workflow: analyzing business requirements, designing a graph, writing Cypher, mapping DTOs/entities, testing against a real Neo4j instance, and evaluating execution plans.

## References

- [Spring Data Neo4j – Object Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping.html)
- [Spring Data Neo4j – Repository query methods](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html)
- [Spring Data Neo4j – Custom queries](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Neo4j Cypher Manual – MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Neo4j Cypher Manual – Aggregating functions](https://neo4j.com/docs/cypher-manual/current/functions/aggregating/)
- [Neo4j Cypher Manual – EXISTS subqueries](https://neo4j.com/docs/cypher-manual/current/subqueries/existential/)
- [Neo4j Cypher Manual – Query tuning](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/)
