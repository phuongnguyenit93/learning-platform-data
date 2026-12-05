# Avoiding Re-persisting Projections or Incomplete Entities with Full Save

In Spring Data Neo4j (SDN), projections and DTOs help query the exact subset of data a screen or use case needs. However, a projection containing only a few properties does not represent the entire entity in the graph. If you convert a projection into an entity missing fields or relationships and call `repository.save(...)`, the application may overwrite newer data, delete properties, or lose relationships it never loaded.

Treat projections as the read model, and persisted entities as the domain state that write operations are responsible for managing. For partial updates, use Cypher that modifies only the specific properties or relationships to change. If business logic genuinely requires saving the entire entity graph, reload the full aggregate to be managed, apply the changes, and save that entity within an appropriate transaction.

## 1. Projections and entities serve two different purposes

Suppose a `Movie` node has properties `id`, `title`, `releaseYear`, `status`, `description`, `posterUrl`, and multiple relationships to `Actor`, `Genre`, and `Review`.

A movie list page only needs the title, release year, and poster image. Querying all properties and relationships of `Movie` loads unnecessary data. A projection lets you return just those three fields:

```mermaid
flowchart LR
    DB["Neo4j Movie node<br/>properties + relationships"] --> Q["Query selects title,<br/>releaseYear, posterUrl"]
    Q --> DTO["MovieCard DTO<br/>title, releaseYear,<br/>posterUrl"]
    DTO --> UI["Movie list screen"]
    DB --> FULL["Movie entity<br/>full per mapping"]
    FULL --> SAVE["repository.save(entity)"]
```

| Concept | Purpose | Typical contents |
|---|---|---|
| `Movie` entity | Represents the node and graph portion mapped by SDN for read/write | ID, properties, relationships |
| `MovieCard` projection | Describes a small dataset serving a query or screen | A few selected fields |
| `UpdateMovieTitle` command DTO | Carries input data for an update operation | ID and fields to modify |
| Summary projection | Returns aggregated or computed data | Query aliases such as `actorCount`, `averageRating` |

A projection is not a trimmed-down entity that can be saved back as if it held the full node state. A command DTO should also not be treated as an entity simply because it has `id` and `title` fields.

## 2. Why can a full save lose data?

`repository.save(entity)` performs a save operation according to the entity's mapping. SDN uses the object's state and mapped fields to write properties and relationships belonging to the entity graph. If the object was built from a result containing only partial data, fields absent from the result may hold `null`, default values, or empty collections.

For example, the node in the database currently has:

```cypher
(:Movie {
    id: 'movie-42',
    title: 'Graph Stories',
    releaseYear: 2024,
    status: 'PUBLISHED',
    description: 'A story about connected worlds',
    posterUrl: '/posters/graph-stories.png'
})
```

Suppose a query fetches only `id` and `title`, and then code instantiates an entity like this:

```java
Movie partial = new Movie("movie-42", "New title");
movieRepository.save(partial);
```

If the constructor does not receive `releaseYear`, `status`, `description`, `posterUrl`, and the relationships, the object cannot fully represent the state currently stored in Neo4j. When saved, missing values may be written as defaults or removed from the graph depending on how SDN synchronizes entities and relationships. As a result, the application may unintentionally delete `description`, `posterUrl`, or alter links that an operation meant only to rename the title never intended to touch.

This bug is especially prone to occur when:

- Mapping a `RETURN` result containing only a few properties into an entity class.
- Using a constructor to build a new entity from a DTO with fewer fields.
- Loading an entity with a subset of relationships and treating that collection as the full list.
- Reusing a stale object after another application or transaction has updated the node.
- Using `null` to mean both "this field was not loaded" and "delete this property".

Not every save of an incomplete entity deletes all remaining fields in the same way; exact behavior depends on mapping, generated Cypher, and the portion of the graph managed by SDN. However, `save` is not an automatic patch API. If you only want to change a part, use an update operation with an explicit scope.

## 3. Using dedicated DTOs for read-only queries

Create a DTO containing only the fields needed for the screen:

```java
public record MovieCard(
        String title,
        Integer releaseYear,
        String posterUrl) {
}
```

With `Neo4jClient`, you can select properties in Cypher and map the result explicitly:

```java
public List<MovieCard> findMovieCards(String status) {
    return neo4jClient.query("""
            MATCH (m:Movie {status: $status})
            RETURN m.title AS title,
                   m.releaseYear AS releaseYear,
                   m.posterUrl AS posterUrl
            ORDER BY m.title
            """)
            .bind(status).to("status")
            .fetchAs(MovieCard.class)
            .mappedBy((typeSystem, record) -> new MovieCard(
                    record.get("title").asString(),
                    record.get("releaseYear").isNull()
                            ? null
                            : record.get("releaseYear").asInt(),
                    record.get("posterUrl").isNull()
                            ? null
                            : record.get("posterUrl").asString()))
            .all();
}
```

`MovieCard` is a read result, not the entity type of `MovieRepository`. Aliases in `RETURN` are mapped directly into the DTO constructor. Checking for null before type conversion avoids errors when a property is absent on the node.

A DTO can also contain computed data:

```java
public record MovieSummary(
        String title,
        Long actorCount,
        Double averageRating) {
}
```

```java
public MovieSummary getMovieSummary(String movieId) {
    return neo4jClient.query("""
            MATCH (m:Movie {id: $id})
            OPTIONAL MATCH (m)<-[:ACTED_IN]-(a:Actor)
            OPTIONAL MATCH (m)<-[:REVIEWED]-(r:Review)
            RETURN m.title AS title,
                   count(DISTINCT a) AS actorCount,
                   avg(r.score) AS averageRating
            """)
            .bind(movieId).to("id")
            .fetchAs(MovieSummary.class)
            .mappedBy((typeSystem, record) -> new MovieSummary(
                    record.get("title").asString(),
                    record.get("actorCount").asLong(),
                    record.get("averageRating").isNull()
                            ? null
                            : record.get("averageRating").asDouble()))
            .one()
            .orElseThrow(() -> new IllegalArgumentException("Movie not found"));
}
```

This example illustrates mapping aggregated results; in real queries, if two `OPTIONAL MATCH` clauses create a Cartesian product of rows, non-distinct counts like `count(r)` can be multiplied. Aggregate each branch independently or use appropriate patterns/subqueries; `count(DISTINCT a)` in the example deduplicates actors. The key point is that the DTO receives selected read data and is never passed back into `save` as an entity.

If using interface-based projections or DTO projections through a repository, check the support and mapping rules of your SDN version. Regardless of mapping mechanism, keeping result types separate from entities helps both the compiler and code reviewers recognize read-only intent.

## 4. Do not map partial results into an entity and save it back

Avoid designing a repository method returning the `Movie` entity when Cypher returns only a few properties such as:

```cypher
MATCH (m:Movie {id: $id})
RETURN m.id AS id, m.title AS title;
```

This result does not describe all the properties and relationships the entity may manage. If you need to display the title, return a `MovieTitleView` DTO. If you need to update the title, use a `SET` statement that changes only the title.

Do not use projections as a way to construct a "lightweight entity" to save queries and then persist it back. If a use case needs to change the entity graph, take one of two approaches:

1. Read the full portion of the aggregate owned by the write operation, modify that object, and call `save`.
2. Write a dedicated Cypher statement to update the exact properties or relationships, without constructing an incomplete entity.

The choice depends on the scope of change. Editing a single simple property usually fits dedicated Cypher. Updating an aggregate with many domain rules and relationships to synchronize may fit loading the full entity.

## 5. Updating a single property with narrowly scoped Cypher

Example updating only the movie title with `Neo4jClient`:

```java
public boolean updateMovieTitle(String movieId, String newTitle) {
    long updated = neo4jClient.query("""
            MATCH (m:Movie {id: $id})
            SET m.title = $title
            RETURN count(m) AS updated
            """)
            .bind(movieId).to("id")
            .bind(newTitle).to("title")
            .fetchAs(Long.class)
            .mappedBy((typeSystem, record) -> record.get("updated").asLong())
            .one()
            .orElse(0L);

    return updated == 1;
}
```

The query updates only `m.title`. Other properties and unmentioned relationships are left untouched by this statement. The return value indicates whether a matching node ID was found; if IDs are not unique in data, a unique constraint is required to ensure the updated node count is accurate.

Place the operation inside a service transaction when it is part of a larger business workflow:

```java
@Transactional
public void renameMovie(String movieId, String title) {
    if (!movieRepository.updateMovieTitle(movieId, title)) {
        throw new IllegalArgumentException("Movie not found");
    }
    auditRepository.recordTitleChanged(movieId);
}
```

The example omits repository and DTO declarations. The update statement and audit write can participate in the same Spring transaction when using the same transaction manager.

## 6. Updating multiple optional properties with a map

When an API receives a patch containing multiple optional fields, you can use `SET n += $patch` to update only keys present in the map:

```cypher
MATCH (m:Movie {id: $id})
SET m += $patch
RETURN count(m) AS updated;
```

With `SET m += $patch`:

- Keys absent from the map leave the corresponding properties unchanged.
- Keys with values add or replace property values.
- Keys with `null` values remove those properties in Neo4j.

This is useful for patches, but the application must distinguish "field not sent" from "field explicitly sent as null to delete". A DTO using only `String title` cannot always represent all three states: omitted, value provided, and null provided. You can use wrappers/field-presence flags or build the patch map manually after parsing the request.

Example building the map in a service:

```java
Map<String, Object> patch = new HashMap<>();

if (request.titleWasProvided()) {
    patch.put("title", request.title());
}

if (request.descriptionWasProvided()) {
    patch.put("description", request.description());
}

neo4jClient.query("""
        MATCH (m:Movie {id: $id})
        SET m += $patch
        RETURN count(m) AS updated
        """)
    .bind(movieId).to("id")
    .bind(patch).to("patch")
    .run();
```

`titleWasProvided()` and `descriptionWasProvided()` are illustrative accessors for a DTO tracking field presence. Put only allowed-to-update keys into the map. Never pass an arbitrary map straight from a request as a node's property map; use an allowlist to prevent clients from modifying fields such as `id`, `version`, `createdAt`, or properties owned by other parts of the application.

If a property needs to be deleted, either include the key with value `null` per `SET +=` semantics or use `REMOVE m.description` explicitly. Thoroughly test both omitted fields and explicit property deletion requests.

## 7. Updating a relationship without re-saving the entire node

A `Movie` projection may not load the `Actor` list or `ACTED_IN` relationship properties. If you only need to change `billingOrder` on one credit, do not create a `Movie` missing its collections and call `movieRepository.save(movie)`.

Use Cypher to update the exact relationship:

```cypher
MATCH (a:Actor {id: $actorId})
      -[credit:ACTED_IN {creditCode: $creditCode}]->
      (m:Movie {id: $movieId})
SET credit.billingOrder = $billingOrder
RETURN count(credit) AS updated;
```

`creditCode` is an illustrative business key managed by the application. If the model lacks a business key, define another criterion that uniquely selects the right relationship, especially when multiple relationships of the same type can exist between the same two nodes. Do not use a relationship's internal ID as a long-lived public identifier.

If you need to add or remove a relationship, write a dedicated Cypher query explicitly specifying endpoints and conditions. Only use `save` on the source entity when the relationship collection has been loaded in full for the aggregate scope and the operation intentionally synchronizes that collection.

## 8. When should you reload the full entity and save?

Some business operations must enforce domain rules across multiple fields or relationships. In those cases, saving the full entity makes sense, provided you read all data the operation is responsible for managing.

```java
@Transactional
public Movie changeMovieDetails(String movieId, MovieChange command) {
    Movie movie = movieRepository.findForEditing(movieId)
            .orElseThrow(() -> new IllegalArgumentException("Movie not found"));

    movie.rename(command.title());
    movie.changeReleaseYear(command.releaseYear());

    return movieRepository.save(movie);
}
```

`findForEditing` is a read query designed to load all properties and relationships needed for editing rules. This name is just an example; implement a query appropriate for the actual entity graph. Do not assume `findById` always loads the entire reachable graph. SDN only maps data returned by the query according to current configuration and mapping.

Before calling `save`, verify that:

- The entity was built from complete data for the update scope.
- Relationship collections used for synchronization were loaded as required.
- No field is `null` simply because the query omitted it.
- No stale entity is reused after a long delay or after another writer has updated it.
- A transaction spans reading, domain rule checks, and saving when cross-step consistency is needed.

If only one or two independent properties change, a dedicated Cypher statement is usually simpler and safer than loading and saving the entire entity.

## 9. Stale entities and optimistic locking

Even a fully loaded entity can become stale before saving. For example:

1. Transaction A reads `Movie.status = DRAFT` and `version = 3`.
2. Transaction B changes status to `PUBLISHED` and commits `version = 4`.
3. Transaction A changes the title on its stale object and calls `save`.

Without conflict detection, A's stale data can overwrite newer changes depending on how the update runs. SDN supports optimistic locking with `@Version`:

```java
@Node("Movie")
public class Movie {

    @Id
    private String id;

    @Version
    private Long version;

    private String title;

    private String status;
}
```

SDN uses `version` to check whether the entity has been updated since it was read. If the version no longer matches, the save operation can fail with an optimistic locking error. The application must reload the latest state, merge changes according to business rules, and retry or return a conflict.

For manual Cypher updates, `@Version` does not automatically add checks to custom queries. To enforce the same rule, check and increment the version in Cypher:

```cypher
MATCH (m:Movie {id: $id, version: $expectedVersion})
SET m.title = $title,
    m.version = $expectedVersion + 1
RETURN count(m) AS updated;
```

If `updated` is 0, the node may not exist or the version has already changed. The application should re-read to distinguish the two cases and decide how to proceed. Every writer modifying the node must honor the version protocol; an external writer ignoring `version` can defeat optimistic locking protection.

## 10. Testing to catch data loss

A useful integration test creates a node with multiple properties and relationships, performs a read-only or partial update operation, and verifies that unrelated data remains preserved.

Example scenario:

1. Create a movie with `title`, `description`, `posterUrl`, and relationships to `Actor`.
2. Read `MovieCard` containing only `title` and `posterUrl`.
3. Update the title using dedicated Cypher.
4. Re-read the node and relationships with a verification query.
5. Verify that `description`, `posterUrl`, and actor relationships still exist.

Example verifying preserved data:

```java
@Test
void narrowUpdatePreservesUnrelatedPropertiesAndRelationships() {
    movieService.updateMovieTitle("movie-42", "Updated title");

    MovieState state = movieReadRepository.findState("movie-42").orElseThrow();

    assertThat(state.title()).isEqualTo("Updated title");
    assertThat(state.description()).isEqualTo("Original description");
    assertThat(state.posterUrl()).isEqualTo("/posters/original.png");
    assertThat(state.actorCount()).isEqualTo(2);
}
```

`MovieState` is a read-only verification DTO; `findState` returns values via a separate check query. Tests need a real Neo4j database or Testcontainers to verify actual mapping and Cypher behavior.

Additional test cases should cover:

- Patch DTO omits `description`: existing property must be preserved.
- Patch DTO sends `description = null` intending deletion: property must be intentionally removed.
- An entity missing relationships is never used for a full save.
- Two transactions concurrently updating an entity with `@Version`: one stale operation must be detected.
- Cypher updating a relationship selects the exact single link when multiple relationships of the same type exist between two nodes.

## 11. Rules for choosing a write approach

| Scenario | Suitable approach | Reason |
|---|---|---|
| List page needs only a few properties | Read-only projection/DTO | Avoids loading excess entity graph |
| Report needs `count`, `avg`, or aggregated data | DTO/projection from query | Result is not entity state to save |
| Updating an independent property | Narrowly scoped Cypher `SET` | Does not touch other fields or relationships |
| Patch updating multiple optional fields | `SET n += $patch` with validated map | Modifies only submitted keys |
| Updating one specific relationship | Cypher matching the exact relationship then `SET` | Avoids re-saving the entire source node |
| Changing multiple fields and relationships under domain rules | Read full aggregate then `save` in transaction | SDN has complete state to synchronize the managed graph |
| Entity read long ago or modified by multiple writers | `@Version` and conflict handling | Detects updates based on stale state |

## 12. Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Mapping partial results into an entity and calling `save` | Missing fields may be written as defaults or deleted | Use DTOs/projections for read results |
| Creating a new entity from a patch request and calling `save` | Properties absent from the request may be affected | Use a Cypher patch or read the full aggregate before editing |
| Treating an empty relationship collection as complete | May unlink relationships that were never loaded | Synchronize only collections loaded for the right scope |
| Using `null` for both "not sent" and "delete" | Unintended data deletion | Use field-presence/tri-state for patches |
| Saving an aggregated projection as an entity | Wrong model and insufficient data for persistence | Keep DTOs in the read flow |
| Saving a stale entity without version checks | Overwrites another transaction's changes | Use `@Version` and handle optimistic locks |
| Using partial-update Cypher but returning an incomplete entity | Callers may continue saving an object missing data | Return row counts, IDs, or an appropriate DTO |
| Applying a patch map directly from the request | Clients may modify disallowed properties | Build the map using an allowlist in the service |

## 13. Pre-write checklist

1. Is the current object a full entity, a projection, or a command DTO?
2. Did the query load all properties and relationships that the save operation will manage?
3. Are there `null` fields or empty collections caused by unloaded data?
4. Does the use case only edit a subset? If so, can `SET` or `SET +=` restrict the update?
5. Does the patch distinguish omitted fields from fields requested for deletion?
6. Is the patch map restricted by an allowlist?
7. Is the relationship being updated uniquely identified?
8. Could the entity be stale? Is `@Version` or a version check in Cypher needed?
9. Do tests verify that unrelated properties and relationships remain preserved?

## 14. Self-check

1. Why should a projection containing only `title` and `posterUrl` not be treated as a full `Movie` entity?
2. Which values can appear in unloaded fields when constructing an entity from partial results?
3. Why is `save` not equivalent to a PATCH operation?
4. Which Cypher query is appropriate when you only want to change `Movie.title`?
5. With `SET n += $patch`, what do an omitted key and a key with `null` value mean?
6. Why must field-presence be tracked in a patch DTO?
7. When should you reload the full aggregate before calling `save`?
8. How does `@Version` protect stale entities, and why must manual Cypher queries handle versions separately?
9. How do you test that updating one property does not lose unloaded relationships?

By clearly distinguishing projections, command DTOs, and persistable entities, learners will avoid overwriting unloaded state, choose appropriately scoped Cypher updates, and call `save` only when the object truly represents the portion of the entity graph the application is responsible for managing.
