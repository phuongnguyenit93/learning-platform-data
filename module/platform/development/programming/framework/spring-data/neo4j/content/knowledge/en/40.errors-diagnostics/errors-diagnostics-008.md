# Save Creating Duplicate Nodes or Unexpectedly Deleting Links

In Spring Data Neo4j (SDN), `save(entity)` persists an entity along with the subgraph modeled via its relationships. It is not always an isolated patch of a few properties. SDN must determine whether a node is new or existing, and then synchronize the relationships declared on the object with the graph.

Two common failure categories stem from two different decisions:

- **Duplicate nodes created:** SDN does not recognize the object as an existing entity, typically because identity declaration or management is wrong.
- **Relationships deleted:** The object passed to save holds only a subset of existing relationships, so the object's state is treated as the complete state to write to the graph.

To diagnose accurately, check both node identity and the completeness of the graph mapped into the object.

## 1. Understanding SDN's Save Operation

A managed node needs an identity so SDN can link the Java instance to a node in Neo4j. For an existing entity, SDN updates properties and processes the relationships declared in the domain model.

For a managed relationship, the save process essentially follows these steps:

1. Determine whether the root node is new or already exists.
2. If the node exists, remove existing relationships of the managed type at that point to resynchronize.
3. Save or resolve referenced target nodes.
4. Recreate the relationships represented on the object.
5. Continue processing relationships declared on related entities in the saved graph.

For example, a `Movie` entity declares an `ACTED_IN` relationship to `Actor` nodes. When saving an existing `Movie`, SDN may delete the movie node's existing `ACTED_IN` relationships and recreate the relationships present in the object's `actors` collection.

```mermaid
flowchart TD
    A["movieRepository.save(movie)"] --> B["SDN determines identity"]
    B --> C["Entity already exists?"]
    C -->|No| D["Create node"]
    C -->|Yes| E["Update node"]
    D --> F["Process declared relationships"]
    E --> G["Synchronize relationships from object"]
    G --> H["Delete relationships of managed type"]
    H --> I["Recreate relationships present in object"]
    F --> J["Graph after save"]
    I --> J
```

This is why SDN recommends avoiding loading, modifying, and saving incomplete subgraphs: relationships absent from the object can be removed from the graph.

`save` does not mean deleting target nodes. In this situation, SDN typically deletes relationships and recreates modeled relationships; `Actor` nodes can still exist independently in the graph.

## 2. Causes of Duplicate Node Creation

### 2.1. Assigning a Business ID Without Declaring @Version

A business ID is usually assigned right when constructing the object:

```java
@Node("Movie")
public class Movie {

    @Id
    private String externalId;

    private String title;

    public Movie(String externalId, String title) {
        this.externalId = externalId;
        this.title = title;
    }
}
```

The problem is that `externalId` already has a value before SDN processes the entity. Looking solely at this ID, SDN cannot tell whether the object was just instantiated in the application or loaded from the database. Per SDN guidance, with a pre-assigned business ID, SDN treats the entity as new if there is no `@Version` field to distinguish state.

Therefore, each call to `save` with a new object carrying the same `externalId` can create another node:

```java
movieRepository.save(new Movie("movie-42", "Graph Journey"));
movieRepository.save(new Movie("movie-42", "Graph Journey - Updated"));
```

This is not an upsert by business ID as the application might assume by default. Identity detection must be configured to match the ID strategy in use.

### 2.2. Using @Version for Business IDs

With an application-assigned business ID, add a `@Version` field:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    private String externalId;

    @Version
    private Long version;

    private String title;

    public Movie(String externalId, String title) {
        this.externalId = externalId;
        this.title = title;
    }

    public String getExternalId() {
        return externalId;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }
}
```

`@Version` lets SDN distinguish new entities from previously saved entities while also enabling optimistic locking:

- On creation, SDN initializes version.
- On successful update, version increments automatically.
- If a stale object attempts to update an entity already modified by another transaction, SDN may throw `OptimisticLockingFailureException`.

Do not manually assign or increment `version`. When an optimistic locking failure occurs, reload the entity with its current version, reapply business changes on top of the fresh data, and retry according to application policy.

### 2.3. Using Auto-Generated IDs

If a business ID is not needed as entity identity, you can use an SDN-generated ID:

```java
@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    public Movie(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }
}
```

With `Long` and `@GeneratedValue`, SDN maps Neo4j's internal ID. A new object has an unassigned ID; after save, the returned entity carries the ID so subsequent updates recognize the right node.

Retain the instance returned by `save`, especially when domain objects are immutable or IDs are populated during mapping:

```java
Movie movie = new Movie("Graph Journey");
movie = movieRepository.save(movie);

// Keep the saved movie with its identity.
movie.setTitle("Graph Journey - Updated");
movieRepository.save(movie);
```

If the application discards the save result and keeps creating new objects with empty IDs, SDN has no prior identity to update. Each new object can create another node.

`@GeneratedValue` also supports custom generators, such as a UUID string generator. Do not manually populate a value into a field configured as a generated ID.

### 2.4. Checking Identity Field Mistakes

The following cases can prevent SDN from identifying the right node:

- The identifier field lacks `@Id`.
- `@Id` is mistakenly placed on a mutable property like display name.
- A pre-assigned business ID field lacks `@Version`.
- The application creates new objects after each read/update without carrying over the persisted identity.
- `@GeneratedValue` is combined with manually assigned IDs.
- Multiple entity types share a label with inconsistent ID strategies.

Check actual labels and IDs using Cypher:

```cypher
MATCH (m:Movie {externalId: $externalId})
RETURN count(m) AS matches,
       collect(elementId(m)) AS nodeIds;
```

If `matches` is greater than one, the data already has multiple nodes sharing the same business ID. Clean up duplicate data and add a uniqueness constraint to prevent recurrence.

### 2.5. Protecting Business IDs with Uniqueness Constraints

`@Id` in mapping does not replace constraint management in the database. For business IDs, create a uniqueness constraint:

```cypher
CREATE CONSTRAINT movie_external_id_unique IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.externalId IS UNIQUE;
```

Constraints act as a data safeguard when multiple requests or instances attempt to create the same business ID concurrently. They do not replace `@Version`: constraints prevent two nodes with duplicate keys, while `@Version` helps SDN distinguish new/existing entities and detect concurrent updates.

Before creating a constraint on existing data, find and resolve nodes with duplicate keys; if violating data remains, Neo4j will reject constraint creation.

## 3. Causes of Unexpected Relationship Deletion

### 3.1. Saving an Object Containing Only Partial Relationships

Suppose the graph contains:

```text
(Movie)-[:ACTED_IN]->(Actor A)
(Movie)-[:ACTED_IN]->(Actor B)
(Movie)-[:ACTED_IN]->(Actor C)
```

Domain model:

```java
@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.OUTGOING)
    private List<Actor> actors = new ArrayList<>();
}
```

If the application loads a `Movie` with only Actor A and B, or constructs an object containing only A and B, and then calls `save`, SDN may treat that list as the complete relationship state to persist. The relationship to Actor C is absent from the object and can be deleted.

A common case is building/updating an entity from an API request:

```java
// Mapper creates a new Movie from a payload containing only currently displayed actors.
Movie movie = movieRepository
        .findByExternalId(request.movieId())
        .orElseThrow();

movie.setTitle(request.title());
movie.setActors(request.actorsFromRequest());
movieRepository.save(movie);
```

This example assumes the entity has the corresponding setters. Even when the entity was loaded completely from the database, `setActors` replaces the existing collection with the list from the request. If the request only sent actors currently displayed on screen, the new collection no longer reflects all relationships in the database, and saving can wipe out the remaining links.

### 3.2. A Null or Empty Collection Does Not Mean "Do Not Update"

In a newly constructed object from a request:

- `actors == null` might mean the field was not submitted.
- `actors.isEmpty()` might mean the user intentionally cleared all actors.

These two business meanings differ, but do not assume SDN automatically treats `null` as "skip field". When an entity is saved with an empty or missing relationship collection, managed relationships may be removed during synchronization.

Explicitly distinguish three states at the API/service layer:

| Input state | Business meaning | Handling |
|---|---|---|
| Field not supplied | No relationship changes requested | Omit this field from the save operation |
| Intentionally empty collection | Remove all relationships of that type | Execute an explicit delete operation |
| Collection has elements | Replace or update to the specified list | Load necessary state then apply changes |

Do not use an empty collection to represent both "unknown/omitted data" and "delete all links".

### 3.3. Loading an Incomplete Subgraph and Saving It Back

SDN builds queries based on the graph declared in the domain model. Custom queries or projections may return only a subset of properties/relationships. Taking that result, treating it as an entity, and saving it as if it were the complete aggregate can cause unloaded relationships to be interpreted as removed.

For example, a custom query returning only the node:

```java
@Query("""
    MATCH (m:Movie {externalId: $id})
    RETURN m
    """)
Optional<Movie> findNodeOnly(String id);
```

If the query does not return the relationships declared on the entity, do not assume the resulting object has complete `actors`. Do not use this entity as the source for a full-graph save if business rules require preserving unloaded links.

Similarly, do not save an entity assembled from multiple sources or DTOs without clearly establishing which properties/relationships are complete and permitted to change.

### 3.4. Bidirectional Relationships Loading a Broader Graph Than Intended

If the same relationship is declared on both entity ends, SDN may query deeper: from `Movie` to `Actor`, and from `Actor` to other `Movie` nodes. This widens the loaded graph and means saving one object can affect more relationships than expected.

Declare relationships only on the aggregate side that truly owns writes whenever the use case allows. If you need to query from the opposite end, use a dedicated query or projection rather than making every relationship bidirectional just for read convenience.

## 4. Safe Update Patterns When Relationships Must Be Preserved

### 4.1. Load the Full Aggregate, Modify, and Save

This fits when the business operation legitimately updates the entity alongside the relationships it manages:

```java
@Service
public class MovieService {

    private final MovieRepository movieRepository;

    public MovieService(MovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    @Transactional
    public Movie renameMovie(String externalId, String newTitle) {
        Movie movie = movieRepository.findByExternalId(externalId)
                .orElseThrow();

        movie.setTitle(newTitle);

        return movieRepository.save(movie);
    }
}
```

The repository loads the entity in a way that lets SDN hydrate the modeled graph. The service only updates `title`; the `actors` collection stays intact from the loaded object.

A key condition is that the read query must return all relationships that the subsequent save will manage. If using a custom query, verify the returned graph contains every association that must be preserved.

### 4.2. Using @ReadOnlyProperty for Read-Only Relationships

If a relationship must be hydrated for display or calculation but never written through that entity, annotate it with `@ReadOnlyProperty`:

```java
import org.springframework.data.annotation.ReadOnlyProperty;

@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @ReadOnlyProperty
    @Relationship(type = "ACTED_IN")
    private List<Actor> actors;
}
```

`@ReadOnlyProperty` allows reading/hydrating the field while excluding it from the mapping framework's write operations. When placed on a relationship, note that entities in that collection will not be persisted via this field unless linked elsewhere.

This works well for relationships managed by another workflow or used strictly for reading. Do not use this annotation if the service needs to add/remove actors via `movieRepository.save(movie)`.

### 4.3. Using Projections as a Save Mask

If you only want to update specific properties or relationships, SDN supports projections to scope save operations. For example, a projection permitting only `title` writes:

```java
interface MovieTitleProjection {
    String getTitle();
}
```

Then use `Neo4jTemplate`:

```java
MovieTitleProjection saved =
        neo4jTemplate.saveAs(movie, MovieTitleProjection.class);
```

Only fields declared on the projection participate in the save operation. Projections can constrain both properties and relationships.

If the projection includes a relationship, ensure at least all data required to write that relationship has been loaded. Projections do not infer missing associations from the object.

Do not continue using the object returned from a scoped save as if it were a fully hydrated entity if it was never fully loaded. If further aggregate operations are needed, reload it via the appropriate repository/query.

### 4.4. Using Narrow Cypher Updates for a Single Property

If a use case only modifies one property, direct Cypher avoids synchronizing the whole object graph:

```java
public void updateMovieTitle(String externalId, String title) {
    neo4jClient.query("""
            MATCH (m:Movie {externalId: $externalId})
            SET m.title = $title
            """)
            .bind(externalId).to("externalId")
            .bind(title).to("title")
            .run();
}
```

This statement changes only the `title` property; it does not require SDN to synchronize relationship collections inside a partially hydrated entity.

When using direct Cypher:

- Bind parameters rather than concatenating values into query strings.
- Place the operation inside an appropriate transaction if combining with other changes.
- If the entity uses `@Version`, manage optimistic locking consistently. A custom Cypher statement does not automatically enforce all `save` version rules.
- Do not mix a stale in-memory entity instance with a newly executed Cypher update and then call `save` without reloading; stale data can overwrite the fresh change.

## 5. Relationships with Properties Need Their Own Identity

When a relationship carries business properties such as role, joined timestamp, or status, model it with `@RelationshipProperties`:

```java
@RelationshipProperties
public class ActingCredit {

    @RelationshipId
    private Long id;

    private String role;

    @TargetNode
    private Actor actor;

    public ActingCredit(Actor actor, String role) {
        this.actor = actor;
        this.role = role;
    }
}
```

Inside the entity:

```java
@Relationship(type = "ACTED_IN")
private List<ActingCredit> credits = new ArrayList<>();
```

The `@RelationshipId` field holds the internal identity of the relationship. SDN uses this identity to know which existing relationship can be safely updated, avoiding overwriting properties of another relationship by mistake.

If a `@RelationshipProperties` class is missing a relationship ID, SDN may fail to initialize mapping. In older SDN versions, documentation used `@Id @GeneratedValue` for internal relationship IDs; follow the exact API of your project's version.

Relationship IDs do not replace start/end node identity, nor do they allow saving an incomplete relationship collection. You still must pass the complete graph the business operation intends to persist.

## 6. Diagnostic Workflow for Duplicate Nodes

### Step 1: Count Nodes by Business Key

```cypher
MATCH (m:Movie {externalId: $externalId})
RETURN count(m) AS nodeCount,
       collect(elementId(m)) AS elementIds;
```

If `nodeCount` exceeds one, duplicate nodes exist for the business key.

### Step 2: Inspect Identity Mapping

Verify:

- Does the class have the proper `@Node` and label?
- Is `@Id` on the right identifier property?
- If using `@GeneratedValue`, does the application retain the saved instance and returned identity?
- If using a business ID, is `@Version` declared?
- Is any code creating new objects with the same business ID on every update?

### Step 3: Check Uniqueness Constraints

```cypher
SHOW CONSTRAINTS
YIELD name, type, labelsOrTypes, properties
RETURN name, type, labelsOrTypes, properties
ORDER BY name;
```

Confirm the constraint protects the right label and business ID property.

### Step 4: Check Version

For entities with `@Version`, read the version from the database and compare it with the object being saved. If the object is stale, handle `OptimisticLockingFailureException` by reloading and reapplying changes.

## 7. Diagnostic Workflow for Deleted Relationships

### Step 1: Count Relationships Before and After Save

```cypher
MATCH (m:Movie {externalId: $externalId})
OPTIONAL MATCH (m)-[r:ACTED_IN]->(a:Actor)
RETURN count(r) AS actingCredits,
       collect(a.externalId) AS actorIds;
```

Run the query before and after saving to see which relationships disappeared.

### Step 2: Inspect the Object Immediately Before Save

Log or debug:

- Does the root entity have the right ID?
- Is the relationship collection `null`, empty, or populated?
- Does the collection contain all relationships that must be preserved?
- Was the entity built from a request DTO or a custom query that returned only a partial graph?
- Is any code replacing the collection with a list containing only currently displayed items?

### Step 3: Check Domain Mapping

Cross-check:

- `@Relationship` type and direction.
- Whether the relationship is declared on one side or both sides.
- Whether `@ReadOnlyProperty` is used.
- Whether the relationship has properties and `@RelationshipId`.
- Whether a projection or custom save restricts which fields are written.

### Step 4: Inspect Executed Cypher

When needed, enable query logging appropriate for your Neo4j Driver/SDN version or inspect database query logs. Look for `DELETE` relationship statements by type and relationship recreation statements.

Do not inspect only the `DELETE` statement: look at the starting node, relationship type, direction, and match conditions to determine the actual scope.

## 8. Testing to Prevent Regressions

An integration test should verify both identity and relationships:

```java
@DataNeo4jTest
class MovieSaveTest {

    @Autowired
    MovieRepository movieRepository;

    @Autowired
    Neo4jClient neo4jClient;

    @Test
    void updatingMovieDoesNotCreateAnotherNodeOrRemoveActors() {
        Movie movie = movieRepository
                .findByExternalId("movie-42")
                .orElseThrow();

        int actorCountBefore = countActors("movie-42");

        movie.setTitle("Updated title");
        movieRepository.save(movie);

        assertThat(countMovies("movie-42")).isEqualTo(1);
        assertThat(countActors("movie-42")).isEqualTo(actorCountBefore);
    }

    private long countMovies(String externalId) {
        return neo4jClient.query("""
                MATCH (m:Movie {externalId: $externalId})
                RETURN count(m) AS total
                """)
                .bind(externalId).to("externalId")
                .fetchAs(Long.class)
                .one()
                .orElseThrow();
    }

    private long countActors(String externalId) {
        return neo4jClient.query("""
                MATCH (m:Movie {externalId: $externalId})
                OPTIONAL MATCH (m)-[:ACTED_IN]->(a:Actor)
                RETURN count(a) AS total
                """)
                .bind(externalId).to("externalId")
                .fetchAs(Long.class)
                .one()
                .orElseThrow();
    }
}
```

The test assumes a fixture has already created a movie with `externalId` and related actors. Your project's repository and entity must provide the corresponding finder, setter, and mapping.

Additional cases to cover:

1. Save a new entity for the first time and verify assigned ID/version.
2. Re-save a loaded entity and confirm node count does not grow.
3. Update a property while keeping relationship count unchanged.
4. Intentionally update the relationship list and verify the exact links added/removed.
5. Submit a request omitting the relationship field and verify the service does not turn it into an empty collection and save.
6. Run two concurrent transactions updating the same entity and verify optimistic locking is handled properly.
7. Save a relationship with properties and verify relationship properties remain intact after updates.

Use real Neo4j or Testcontainers for these tests. Mocking repositories cannot verify how SDN generates Cypher and synchronizes the graph.

## 9. Error and Resolution Table

| Symptom | Possible cause | Resolution |
|---|---|---|
| Every save creates another node with the same business ID | Pre-assigned business ID lacks `@Version` | Add `@Version` and check identity detection |
| Every request creates a new object with an empty ID | Not retaining identity of saved entity | Use generated IDs properly and retain save return value |
| Duplicate-key nodes appear under concurrent requests | Missing uniqueness constraint | Create constraint on business key and handle conflicts |
| Saving a movie drops actors omitted from request | Relationship collection contains partial data | Load full aggregate or use narrow updates |
| Saving entity with empty collection deletes all links | Empty collection treated as target state | Distinguish "do not update" from "delete all" |
| Custom query loads node without relationships | Resulting entity is not a complete aggregate | Do not re-save full entity; use projections or Cypher |
| Saving DTO converted to entity loses links | DTO does not carry full graph state | Load entity in service then apply allowed fields |
| Relationship with properties is lost or overwritten | Missing identity on relationship properties or incomplete collection | Declare `@RelationshipId` and load full relationships |
| Update throws `OptimisticLockingFailureException` | Saved object has stale version | Reload, reapply changes, and retry |
| Saving one entity alters multiple graph branches | Bidirectional relationships or deep cascade | Design aggregate boundaries and intentional queries/projections |
| Read-only display relationship gets rewritten | Read/write fields not separated | Consider `@ReadOnlyProperty` |

## 10. Pre-Save Checklist

1. Does `@Id` represent an internal/generated ID or a business ID?
2. If the business ID is pre-assigned, does the entity have `@Version`?
3. Is the business ID guarded by a uniqueness constraint?
4. For generated IDs, does the application retain the entity returned by `save`?
5. Is the entity being saved a complete object loaded from the database?
6. Does every SDN-managed relationship collection hold all data that must be preserved?
7. Are `null`, empty collections, and "do not update" distinguished at the business layer?
8. Can `@ReadOnlyProperty`, projections, or narrow Cypher replace a full-graph save?
9. Do relationships with properties have `@RelationshipId` matching the SDN version?
10. Are there tests verifying node counts, relationship counts, and optimistic locking?

## 11. Self-Check

1. Why should `save(entity)` in SDN not be treated like a partial-property patch command?
2. Why can a pre-assigned business ID cause SDN to treat an entity as new when `@Version` is missing?
3. How does `@Version` support both identity detection and concurrent update protection?
4. Why should you retain the instance returned by `repository.save()` when using generated IDs?
5. How does SDN handle existing relationships vs. relationships present on the object when saving an entity?
6. Why must an empty collection and an omitted API field carry distinct business meanings?
7. When should a relationship be annotated with `@ReadOnlyProperty`?
8. How can projections constrain the scope of a save?
9. Why is `@RelationshipId` important for `@RelationshipProperties`?
10. When should you use Cypher to update a single property instead of `save(entity)`?

When identity is properly declared and the saved object accurately reflects the managed graph, SDN updates nodes and relationships predictably. If a use case only modifies a slice of data, explicitly bound the write scope using projections, `@ReadOnlyProperty`, or Cypher instead of passing an incomplete subgraph into a full-entity save.

## References

- [Spring Data Neo4j — Query creation and save behavior](https://docs.spring.io/spring-data/neo4j/reference/7.5/appendix/query-creation.html)
- [Spring Data Neo4j — Metadata-based Mapping](https://docs.spring.io/spring-data/neo4j/reference/8.0/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j — Handling and provisioning of unique IDs](https://docs.spring.io/spring-data/neo4j/reference/8.2/object-mapping/mapping-ids.html)
- [Spring Data Neo4j — Projections and persistence boundaries](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Commons — Entity State Detection Strategies](https://docs.spring.io/spring-data/commons/reference/is-new-state-detection.html)
