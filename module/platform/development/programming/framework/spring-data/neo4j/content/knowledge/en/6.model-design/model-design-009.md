# Modeling Movies, Actors, Roles, and Ratings

A movie application typically needs to answer questions such as: which movies feature a given actor, which character did the actor play, how are they billed in the cast list, who rated a movie, and what is the current average score? This problem fits Neo4j well because the data is highly connected and queries often traverse multiple object types.

With Spring Data Neo4j (SDN), we design the graph first, then map nodes to Java entities, map relationships to relationship fields or relationship-properties classes, and use repositories and Cypher to work with the data. This lesson builds a model with four main node types: `Movie`, `Actor`, `Viewer`, and `Rating`. An actor's role in a movie is represented by an `ACTED_IN` relationship with properties.

## 1. Defining requirements and data boundaries

Suppose the system needs to manage the following information:

- A movie has a title, release year, and original language.
- An actor can appear in many movies; a movie can feature many actors.
- An actor can play multiple roles in the same movie. Each credit has a character name, role type, and display order in the cast list.
- A viewer can submit ratings for many movies. A movie can receive many ratings.
- Each rating has a score, review text, submission timestamp, and moderation status.

Before creating entities, decide which data is an independent object and which data only describes a link. Title and release year describe the movie, so they belong on the `Movie` node. Character name and billing order only make sense when a specific actor appears in a specific movie, so they belong on the `ACTED_IN` relationship. A rating has its own author, target movie, timestamp, and status; it has its own lifecycle, so it is modeled as a `Rating` node.

## 2. Proposed graph diagram

*Each arrow represents the stored direction of the relationship in Neo4j.*

```mermaid
flowchart LR
    A["Actor"] -->|"ACTED_IN<br/>characterName<br/>billingOrder<br/>creditType"| M["Movie"]
    V["Viewer"] -->|SUBMITTED| R["Rating"]
    R -->|FOR_MOVIE| M
```

| Element | Kind | Typical data | Design rationale |
|---|---|---|---|
| `Movie` | Node, label `Movie` | `id`, `title`, `releaseYear`, `originalLanguage` | A movie has its own identity and attributes |
| `Actor` | Node, label `Actor` | `id`, `name` | An actor appears across many movies |
| `ACTED_IN` | Relationship from `Actor` to `Movie` | `characterName`, `billingOrder`, `creditType` | Describes the role and credit in a specific movie |
| `Viewer` | Node, label `Viewer` | `id`, `displayName` | A reviewer may participate in many other activities |
| `Rating` | Node, label `Rating` | `id`, `score`, `reviewText`, `createdAt`, `status` | A rating has its own status and lifecycle |
| `SUBMITTED` | Relationship from `Viewer` to `Rating` | Usually no properties needed | Identifies who submitted the rating |
| `FOR_MOVIE` | Relationship from `Rating` to `Movie` | Usually no properties needed | Identifies which movie was rated |

Separating `Rating` into a node makes it easy to store history, moderation, replies, or rating-related events without stuffing many attributes onto a single relationship. If the system only needs one current rating score per viewer and movie with no independent lifecycle, a `RATED` relationship with properties like `score` and `createdAt` can be used; this trade-off is compared later.

## 3. Designing the Movie and Actor nodes

### Movie

`Movie` represents a film work. `id` is a stable application-assigned code; `title` should not be used as the identifier because multiple films can share the same title, remakes, or regional release variants.

```java
@Node("Movie")
public class Movie {

    @Id
    private String id;

    private String title;

    private Integer releaseYear;

    private String originalLanguage;
}
```

With `@Node("Movie")`, SDN maps this entity to nodes with the `Movie` label. Regular fields such as `title` and `releaseYear` map to properties of the same name. Because the example uses a `String` business key, the application must assign `id` before saving and create the corresponding unique constraint in Neo4j.

### Actor

`Actor` represents an actor. Movie participation is declared on the actor side in the outgoing direction:

```java
@Node("Actor")
public class Actor {

    @Id
    private String id;

    private String name;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.OUTGOING)
    private List<ActingCredit> filmography = new ArrayList<>();
}
```

`filmography` is the list of movie appearances. Using `List` preserves multiple credits between the same actor and movie, such as an actor playing two characters in the same film. Each item holds relationship data along with the target movie node.

There is no need to declare a mirror collection on `Movie` solely to query the cast list. Cypher can traverse in reverse from `Movie` to `Actor`. Only add bidirectional mapping when a use case requires it and the team has clearly defined how SDN reads and updates those links.

## 4. Representing roles with relationship properties

In this example, a role is information about one instance of an actor appearing in a movie. Character name, credit type, and billing order vary per movie, so they belong to the `ACTED_IN` relationship rather than solely to `Actor` or `Movie`.

SDN uses `@RelationshipProperties` to map relationships with properties. The `@TargetNode` field references the node at the other end of the relationship:

```java
@RelationshipProperties
public class ActingCredit {

    @RelationshipId
    private Long id;

    private String characterName;

    private Integer billingOrder;

    private String creditType;

    @TargetNode
    private Movie movie;
}
```

`@RelationshipId` is a technical identifier used by SDN to recognize the relationship during mapping. Do not treat this value as a business credit code or expose it as a stable API ID. If the business requires a dedicated credit code, declare an application-managed property and define a uniqueness rule for it.

`@TargetNode` designates the target node of `ACTED_IN`. When SDN loads `Actor` with this relationship, `ActingCredit` provides both the relationship properties and the corresponding `Movie` entity.

### When should a role be its own node?

Relationship properties fit when a role is merely metadata for a single movie appearance. If a fictional character has an independent identity carried across multiple films, has a biography, factions, relationships with other characters, or needs to be queried as a distinct object, create a `Character` node.

Example extended model:

```mermaid
flowchart LR
    A["Actor"] -->|PORTRAYS| C["Character"]
    C -->|APPEARS_IN| M["Movie"]
```

In this model, `Character` describes the character in the fictional universe. If you need to distinguish a character's appearance in each movie, the `APPEARS_IN` relationship can carry properties such as `billingOrder` or `screenTime`. Choose the model based on the business questions the application must answer, avoiding creating nodes simply because a noun appears in the requirements.

## 5. Designing Rating and the reviewer

A rating usually carries more data than a single number: the author, the rated movie, review text, creation timestamp, and moderation status. Therefore, the example chooses `Rating` as an independent node.

### Viewer

```java
@Node("Viewer")
public class Viewer {

    @Id
    private String id;

    private String displayName;

    @Relationship(type = "SUBMITTED", direction = Relationship.Direction.OUTGOING)
    private List<Rating> ratings = new ArrayList<>();
}
```

### Rating

```java
@Node("Rating")
public class Rating {

    @Id
    private String id;

    private Integer score;

    private String reviewText;

    private LocalDateTime createdAt;

    private String status;

    @Relationship(type = "FOR_MOVIE", direction = Relationship.Direction.OUTGOING)
    private Movie movie;
}
```

The `Rating` node connects to its author via `SUBMITTED` and to the movie via `FOR_MOVIE`. Status can use values defined at the business layer, such as `PENDING`, `PUBLISHED`, or `REJECTED`. Only published ratings should participate in public average score calculations.

`score` should be validated at the business layer, for example accepting only integers from 1 to 10. Neo4j stores property values; domain rules such as score ranges, required text, or status transitions must be enforced in services and optionally validated at other appropriate layers.

### Comparing a Rating node vs. a RATED relationship

| Criterion | `Rating` as a node | `RATED` as a relationship with properties |
|---|---|---|
| Multiple ratings by the same viewer for the same movie | Represented naturally by multiple nodes | Multiple relationships are possible, but each instance needs lifecycle and identity management |
| Moderation, replies, edit history | Easy to attach additional nodes or relationships to `Rating` | Tends to bloat the relationship and is harder to extend |
| Simple lookup of score and timestamp | Requires traversing through the `Rating` node | Can read properties directly on `RATED` |
| Rating object has its own workflow | Fits well | Less suitable |

If the system only keeps one current rating per viewer-and-movie pair, a more compact model can be used:

```cypher
(viewer:Viewer)-[:RATED {
    score: 8,
    createdAt: datetime('2026-05-12T09:30:00')
}]->(movie:Movie)
```

In SDN, `RATED` can then be mapped with a `@RelationshipProperties` class similar to `ActingCredit`. Clearly define the rule of one current rating per viewer/movie pair and enforce that rule in write operations. Do not pick a model merely because it has fewer nodes if ratings will later need moderation or history tracking.

## 6. Assembling entities into the SDN model

The following classes illustrate the core structure of the model. To stay focused on relationships, imports, constructors, getters, setters, and input validation are omitted.

```java
@Node("Movie")
public class Movie {
    @Id
    private String id;
    private String title;
    private Integer releaseYear;
    private String originalLanguage;
}

@Node("Actor")
public class Actor {
    @Id
    private String id;
    private String name;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.OUTGOING)
    private List<ActingCredit> filmography = new ArrayList<>();
}

@RelationshipProperties
public class ActingCredit {
    @RelationshipId
    private Long id;
    private String characterName;
    private Integer billingOrder;
    private String creditType;

    @TargetNode
    private Movie movie;
}

@Node("Viewer")
public class Viewer {
    @Id
    private String id;
    private String displayName;

    @Relationship(type = "SUBMITTED", direction = Relationship.Direction.OUTGOING)
    private List<Rating> ratings = new ArrayList<>();
}

@Node("Rating")
public class Rating {
    @Id
    private String id;
    private Integer score;
    private String reviewText;
    private LocalDateTime createdAt;
    private String status;

    @Relationship(type = "FOR_MOVIE", direction = Relationship.Direction.OUTGOING)
    private Movie movie;
}
```

The `id` fields in the example are application-assigned business keys. Consequently, the service must generate the ID before calling `save`. If choosing an SDN ID generator, configure `@GeneratedValue` and an ID type matching that strategy; do not mix two strategies on the same entity.

## 7. Creating sample data with Cypher

Before inserting data, create unique constraints for the node IDs. This lets Neo4j enforce uniqueness even when multiple application instances write concurrently:

```cypher
CREATE CONSTRAINT movie_id IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.id IS UNIQUE;

CREATE CONSTRAINT actor_id IF NOT EXISTS
FOR (a:Actor)
REQUIRE a.id IS UNIQUE;

CREATE CONSTRAINT viewer_id IF NOT EXISTS
FOR (v:Viewer)
REQUIRE v.id IS UNIQUE;

CREATE CONSTRAINT rating_id IF NOT EXISTS
FOR (r:Rating)
REQUIRE r.id IS UNIQUE;
```

Then create a movie, an actor, a viewer, and a rating:

```cypher
CREATE (m:Movie {
    id: 'movie-001',
    title: 'The Graph Journey',
    releaseYear: 2025,
    originalLanguage: 'en'
})
CREATE (a:Actor {
    id: 'actor-017',
    name: 'Linh Tran'
})
CREATE (a)-[:ACTED_IN {
    characterName: 'Mira',
    billingOrder: 1,
    creditType: 'LEAD'
}]->(m)
CREATE (v:Viewer {
    id: 'viewer-203',
    displayName: 'Minh'
})
CREATE (r:Rating {
    id: 'rating-9001',
    score: 9,
    reviewText: 'A thoughtful story with a strong cast.',
    createdAt: datetime('2026-05-12T09:30:00'),
    status: 'PUBLISHED'
})
CREATE (v)-[:SUBMITTED]->(r)
CREATE (r)-[:FOR_MOVIE]->(m);
```

In this example, `ACTED_IN` stores role details. `Rating` is a separate node with two relationships identifying both the author and the rated movie. The sample IDs are solely for readability; a real application must generate unique IDs per system rules.

## 8. Querying business questions

### Listing movies and roles for an actor

```cypher
MATCH (a:Actor {id: $actorId})-[credit:ACTED_IN]->(m:Movie)
RETURN m.id AS movieId,
       m.title AS movieTitle,
       credit.characterName AS characterName,
       credit.creditType AS creditType,
       credit.billingOrder AS billingOrder
ORDER BY credit.billingOrder, m.releaseYear DESC;
```

The `$actorId` parameter makes the query reusable and avoids concatenating user input into Cypher strings. The properties `characterName`, `creditType`, and `billingOrder` live on the relationship, so they are read from the `credit` variable.

### Fetching the cast of a movie

```cypher
MATCH (m:Movie {id: $movieId})<-[credit:ACTED_IN]-(a:Actor)
RETURN a.id AS actorId,
       a.name AS actorName,
       credit.characterName AS characterName,
       credit.billingOrder AS billingOrder
ORDER BY credit.billingOrder;
```

The relationship is stored from `Actor` to `Movie`, so a query starting from the movie uses an incoming arrow into the movie node. Query traversal direction can differ from storage direction; that does not require creating an extra inverse relationship.

### Computing average score and published rating count

```cypher
MATCH (m:Movie {id: $movieId})
OPTIONAL MATCH (r:Rating {status: 'PUBLISHED'})-[:FOR_MOVIE]->(m)
RETURN m.title AS movieTitle,
       avg(r.score) AS averageScore,
       count(r) AS ratingCount;
```

`OPTIONAL MATCH` preserves the movie even if it has no published ratings yet. When there are no ratings, `averageScore` is `null` and `ratingCount` is `0`; the application layer can display an appropriate message instead of treating the average score as 0.

### Finding movies with an average score of 8 or higher

```cypher
MATCH (r:Rating {status: 'PUBLISHED'})-[:FOR_MOVIE]->(m:Movie)
WITH m, avg(r.score) AS averageScore, count(r) AS ratingCount
WHERE averageScore >= 8
RETURN m.id AS movieId,
       m.title AS title,
       averageScore,
       ratingCount
ORDER BY averageScore DESC, ratingCount DESC;
```

The query counts only ratings with status `PUBLISHED`. If product requirements change—for instance, displaying average scores by time period or by language—add the appropriate predicates and clearly define the grouping keys.

## 9. Repositories and projections for aggregated data

Repositories work well for entity-centric operations. A derived query method such as `findAllByTitleContainingIgnoreCase(String title)` can search movies by partial title. For aggregated data like average scores, you do not need to map results into a full `Movie` entity. You can use a projection to receive only the columns the screen needs:

```java
public interface MovieRatingSummary {
    String getMovieTitle();
    Double getAverageScore();
    Long getRatingCount();
}
```

```java
public interface MovieRepository extends Neo4jRepository<Movie, String> {

    List<Movie> findAllByTitleContainingIgnoreCase(String title);

    @Query("""
        MATCH (m:Movie {id: $movieId})
        OPTIONAL MATCH (r:Rating {status: 'PUBLISHED'})-[:FOR_MOVIE]->(m)
        RETURN m.title AS movieTitle,
               avg(r.score) AS averageScore,
               count(r) AS ratingCount
        """)
    MovieRatingSummary getRatingSummary(@Param("movieId") String movieId);
}
```

Aliases in `RETURN` must match the property names exposed by the projection. `@Query` lets you express Cypher directly when derived queries are not expressive enough or when aggregations are needed. Check the return types of Cypher functions against the Java types in the projection, especially for values that may be `null`.

## 10. Transactions and consistency rules

Submitting a rating can involve multiple steps: locating the viewer, locating the movie, creating the `Rating` node, and linking `SUBMITTED` and `FOR_MOVIE`. These steps belong to a single business action. If one step fails, the application must not leave behind an orphaned rating node or partial links.

Place the transaction boundary at the service layer so repository operations participate in a single Neo4j transaction:

```java
@Service
public class RatingService {

    private final ViewerRepository viewerRepository;
    private final MovieRepository movieRepository;
    private final RatingRepository ratingRepository;

    @Transactional
    public void submitRating(String viewerId, String movieId, Rating rating) {
        Viewer viewer = viewerRepository.findById(viewerId)
            .orElseThrow(() -> new IllegalArgumentException("Viewer not found"));

        Movie movie = movieRepository.findById(movieId)
            .orElseThrow(() -> new IllegalArgumentException("Movie not found"));

        rating.setMovie(movie);
        ratingRepository.save(rating);

        viewer.getRatings().add(rating);
        viewerRepository.save(viewer);
    }
}
```

This is an outline of the business flow; repositories and constructors are omitted. In real implementations, verify relationship mapping and entity save strategies to avoid writing the same change twice. Another option is using a parameterized Cypher statement in a repository or `Neo4jClient` to create the node and relationships in one operation.

Rules that should be clearly enforced at the business layer:

- Rating score falls within the valid range, such as 1 to 10.
- Only approved ratings appear in public statistics.
- If multiple ratings are allowed, define how history is displayed and how scores are calculated: all submissions or only the latest one.
- If only one current rating per viewer/movie pair is permitted, define an upsert rule and a deterministic identifier for that pair. A unique constraint on `Rating.id` can help when the ID is deterministically derived from the viewer/movie pair; the service must still handle concurrent updates.
- When a movie or viewer is deleted, define the policy for related ratings and credits: cascade delete, anonymize, or reject deletion.

## 11. Indexes, constraints, and query optimization

Example queries often start from `id`, so unique constraints on IDs both protect data and support identifier lookups. If the system frequently searches by movie title or actor name, create appropriate indexes:

```cypher
CREATE INDEX movie_title IF NOT EXISTS
FOR (m:Movie)
ON (m.title);

CREATE INDEX actor_name IF NOT EXISTS
FOR (a:Actor)
ON (a.name);
```

Regular indexes are useful for property equality and range filters. If full-text search is needed—such as searching movies by multiple words in titles or descriptions—consider a full-text index instead of expecting regular indexes to handle every search pattern.

When optimizing queries:

- Start from nodes with selective filters, typically nodes looked up by ID.
- `RETURN` only the nodes, relationships, and properties required by the use case.
- Use Cypher parameters instead of string concatenation so queries remain safe and reusable.
- Limit result counts with `LIMIT` and paginate when movie or actor lists are large.
- Avoid loading the entire `filmography` or all `ratings` when a screen only needs summary info.
- Use `EXPLAIN` to inspect the plan without executing the query; use `PROFILE` to observe actual row counts and work performed when testing on representative data.
- Measure on data scaled close to production; a query that runs fast on a few dozen nodes does not prove it will stay fast as the graph grows.

Avoid storing `averageScore` directly on the `Movie` node from the start if there is no proven need yet. This value can be computed from `Rating` at query time. If you precompute and store it to serve high traffic, design an update or recalculation mechanism whenever a rating is created, edited, approved, or deleted so numbers never go stale.

## 12. Design decisions to consider

| Question | Suitable choice | When to choose another approach? |
|---|---|---|
| Is a role a property or a node? | Property on `ACTED_IN` when a role only describes a single credit | Create a `Character` node when the character has its own identity and relationships |
| Is a rating a relationship or a node? | `Rating` node when moderation, history, or multiple attributes exist | `RATED` relationship when only a compact link with a few properties is needed |
| Are bidirectional relationships needed in entities? | Map only the side serving the primary use case | Add the other side when frequent access from both ends is needed and mapping is controlled |
| Should movie title be used as the movie ID? | Use a dedicated stable code for the movie | Title is only suitable as a search property, not guaranteed unique |
| Should average score be stored on `Movie`? | Compute from `Rating` nodes while scale permits | Store aggregated values when performance demands it and sync is reliable |

No single schema fits every movie application. A good model accurately reflects current business rules, supports critical queries, and can evolve when new requirements emerge without losing the meaning of stored data.

## 13. Design self-check

1. Why do `characterName` and `billingOrder` fit the `ACTED_IN` relationship better than properties on the `Actor` node?
2. When should `Character` be turned into an independent node?
3. Why does the example model use a `Rating` node instead of just storing `score` on a relationship between `Viewer` and `Movie`?
4. If an actor plays two characters in the same movie, how does `List<ActingCredit>` support this scenario?
5. Why does the query fetching a movie's cast start from `Movie` and use an incoming relationship into the movie node?
6. When should average score be calculated with Cypher, and what must be handled if average score is pre-stored on the `Movie` node?
7. Which operations in the rating submission flow should belong to the same transaction?

When you can answer these questions, you can explain why a node or relationship was chosen for each piece of data, map the model with SDN, and write Cypher to query cast lists, roles, and movie rating statistics.
