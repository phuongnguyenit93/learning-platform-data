# Receiving the ID on the Returned Object After save

When saving an entity with Spring Data Neo4j (SDN), the `save` method returns the persisted entity. If the ID is generated during the save operation, read the ID from the returned object itself:

```java
Movie savedMovie = movieRepository.save(new Movie("The Graph Journey"));
Long movieId = savedMovie.getId();
```

This is an essential practice when working with immutable entities: SDN may construct a new instance containing the ID instead of mutating the input instance. Therefore, do not assume the variable passed into `save` is always updated. Keep the `save` result and use that result for subsequent operations.

## 1. What Happens When Calling save?

A new entity might not have an ID yet. When `save` writes the entity to Neo4j, SDN performs entity mapping, sends the write operation, and receives the necessary identifier information. The repository returns an object representing the persisted state.

```mermaid
flowchart TD
    A["Create new entity"] --> B["Call repository.save(entity)"]
    B --> C["SDN maps entity and writes to Neo4j"]
    C --> D["Receive generated ID or keep assigned ID"]
    D --> E["Return saved entity"]
    E --> F["Read savedEntity.getId()"]
    F --> G["Use ID to query or return result"]
```

For imperative repositories, the general signature of `save` has the form:

```java
<S extends T> S save(S entity);
```

Where `T` is the entity type managed by the repository. The return value is still an entity of the same concrete type `S`, not a standalone ID value. The application invokes the getter or accessor on the returned entity to obtain the ID.

## 2. Declaring an Entity with a Generated ID

The example below uses a Neo4j internal ID of type `Long`:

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

    public String getTitle() {
        return title;
    }
}
```

`@Id` marks the entity's identifier property. `@GeneratedValue` instructs SDN to use the default ID generation mechanism. With type `Long`, the default mechanism uses Neo4j's internal ID. Use the wrapper type `Long` instead of `long` so a `null` value clearly indicates the entity does not yet have an ID.

The repository declares the matching ID type:

```java
public interface MovieRepository extends Neo4jRepository<Movie, Long> {
}
```

Save a new entity and read the ID from the result:

```java
Movie newMovie = new Movie("The Graph Journey");

Movie savedMovie = movieRepository.save(newMovie);
Long generatedId = savedMovie.getId();

System.out.println("Movie ID: " + generatedId);
```

`generatedId` is the ID returned by SDN on the persisted entity. You can use that ID to read the entity back:

```java
Optional<Movie> loadedMovie = movieRepository.findById(generatedId);
```

Do not rely on whether `newMovie.getId()` gets updated. With mutable entities, SDN can assign the ID onto the instance via a setter or reflection. With immutable entities, SDN must create another instance to carry the new ID. Both cases are handled consistently when the application uses `savedMovie`.

## 3. Mutable Entities and Immutable Entities

### Mutable Entities

Mutable entities allow the ID value to be assigned after object creation. A setter can be provided:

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

    public void setId(Long id) {
        this.id = id;
    }
}
```

SDN can use the setter if present, or reflection to assign the value to the field. Even so, code calling the repository should still obtain the ID from the `save` result so it does not depend on mapping implementation details.

### Immutable Entities

For immutable entities, the ID field can be `final`. Because the field cannot be modified after the object is constructed, provide a *wither* method that creates a new instance with the updated ID:

```java
@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private final Long id;

    private final String title;

    public Movie(String title) {
        this(null, title);
    }

    @PersistenceCreator
    private Movie(Long id, String title) {
        this.id = id;
        this.title = title;
    }

    public Movie withId(Long id) {
        if (Objects.equals(this.id, id)) {
            return this;
        }
        return new Movie(id, this.title);
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

`withId` returns `this` if the ID is unchanged, or returns a new object if the ID was just generated. `@PersistenceCreator` marks the constructor that Spring Data uses to instantiate the entity when reading data. Imports are omitted in the example; `Objects` belongs to `java.util`, and `PersistenceCreator` belongs to Spring Data Commons.

When saving an immutable entity, always keep the returned instance:

```java
Movie input = new Movie("The Graph Journey");
Movie saved = movieRepository.save(input);

Long id = saved.getId();
// input may still have id == null
```

If you keep passing `input` instead of `saved` into another operation, the application can lose the newly generated ID and cause SDN to treat the object as a new entity. Pass the saved object or use the ID retrieved from that object.

## 4. Choosing the Right ID Type

SDN supports multiple identity strategies. Choose the strategy based on how the ID will be used, because Neo4j internal IDs and application IDs have different lifecycles.

| Strategy | Typical Declaration | Characteristics |
|---|---|---|
| Neo4j internal ID | `@Id @GeneratedValue private Long id;` | Easy to use for identifying entities inside the database; should not be used as a long-lived public code |
| SDN-generated UUID | `@Id @GeneratedValue(UUIDStringGenerator.class) private String id;` | Generates a String code on the application side, suitable as a more stable identifier across environments |
| Application-assigned business key | `@Id private String id;` | Application must assign the ID before calling `save`; must ensure uniqueness and stability |

### SDN-Generated UUIDs

If the ID needs to be used in APIs, URLs, or cross-system communication, you can use `UUIDStringGenerator`:

```java
@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue(UUIDStringGenerator.class)
    private String id;

    private String title;

    public Movie(String title) {
        this.title = title;
    }

    public String getId() {
        return id;
    }
}
```

The repository then uses `String` as the ID type:

```java
public interface MovieRepository extends Neo4jRepository<Movie, String> {
}
```

And retrieving the ID follows the exact same principle:

```java
Movie saved = movieRepository.save(new Movie("The Graph Journey"));
String publicId = saved.getId();
```

The UUID is stored as an identifier property on the node. Create a unique constraint so Neo4j enforces uniqueness at the data layer:

```cypher
CREATE CONSTRAINT movie_id IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.id IS UNIQUE;
```

UUIDs have a very low probability of collision, but a constraint remains an important safeguard when the application runs multiple instances or has multiple write sources.

### Notes on Internal IDs and Element IDs

In modern SDN versions using Neo4j 5, the default mechanism maps `Long` to Neo4j's internal ID and `String` to `elementId`. Both are technical identifiers, not node properties. Check the documentation for your project's exact SDN version if upgrading from an older version. These identifiers serve node identification inside the database; they are not application-controlled business keys and should not be treated as stable codes for long-term storage in external systems.

In particular, do not rely on internal IDs to reference entities across dump/restore, import, or data migration operations. If durable identity across environments is required, use a UUID or a stable business key. When using a UUID or business key stored as a property, create a unique constraint for that property.

## 5. Application-Assigned IDs Before save

Some domains already have natural identifiers or system-issued codes. In that case, use only `@Id` and assign the value before saving:

```java
@Node("Movie")
public class Movie {

    @Id
    private String id;

    private String title;

    public Movie(String id, String title) {
        this.id = id;
        this.title = title;
    }

    public String getId() {
        return id;
    }
}
```

```java
Movie movie = new Movie("movie-2026-0042", "The Graph Journey");
Movie saved = movieRepository.save(movie);

String id = saved.getId();
```

In this case, `save` returns the entity with the pre-assigned ID; the application does not need to wait for Neo4j to generate one. A business key must be unique, stable, and not changed arbitrarily. Movie titles or user emails are usually poor choices if they can collide or change.

When using a business ID, Spring Data Neo4j cannot rely solely on the ID value to reliably tell a new entity apart from an existing entity. Therefore, models using business IDs require a `@Version` field; SDN uses this field to determine entity state and control optimistic locking:

```java
@Node("Movie")
public class Movie {

    @Id
    private String id;

    @Version
    private Long version;

    private String title;
}
```

`version` is managed, initialized, and incremented automatically by SDN; do not manually increment or assign this value in business code. When two transactions concurrently update an entity based on the same version, one update may fail with an optimistic locking error. The application should reload the latest data before deciding to retry or report a conflict.

## 6. Using the Returned ID in Services and APIs

A service often needs to return the ID so the controller can build a response or provide a link to read the entity back. Do this after calling `save`:

```java
@Service
public class MovieService {

    private final MovieRepository movieRepository;

    public MovieService(MovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    @Transactional
    public Long createMovie(String title) {
        Movie input = new Movie(title);
        Movie saved = movieRepository.save(input);
        return saved.getId();
    }
}
```

The example uses a `Long` ID. If the entity uses a `String` UUID, return `saved.getId()` directly with no conversion needed. The controller can use that ID to construct the response:

```java
@PostMapping("/movies")
public ResponseEntity<MovieResponse> create(@RequestBody CreateMovieRequest request) {
    Long id = movieService.createMovie(request.title());
    return ResponseEntity.status(HttpStatus.CREATED)
            .body(new MovieResponse(id));
}
```

The controller snippet illustrates a DTO; the service return type must align with the entity's ID strategy. If the entity uses a `String` UUID, change the service return type and DTO to `String`, and return `saved.getId()` directly. Do not convert IDs to strings arbitrarily if the API contract requires a numeric type. Choose `Long` or `String` up front in the service/DTO contract and keep it consistent.

If the service method has `@Transactional`, Spring completes the transaction before the result is returned to callers outside the proxy. If the commit fails, the call does not complete normally. Even so, an ID assigned in memory prior to a rollback does not prove the node was durably saved. Consider the creation successful only after the entire transaction completes.

## 7. Reactive Repository Case

With reactive SDN, `save` returns a publisher, typically `Mono<T>`. The ID is read from the emitted entity when the publisher executes:

```java
public Mono<String> createMovie(String title) {
    Movie movie = new Movie(title);

    return reactiveMovieRepository.save(movie)
            .map(Movie::getId);
}
```

The publisher is returned to the caller so the reactive framework can subscribe and coordinate execution. Do not call `.block()` or manually `subscribe()` inside a normal reactive service just to extract the ID, because doing so breaks the non-blocking pipeline and can cause errors when running on an event loop.

If you need to return both the saved entity and the ID, map to a DTO within the same pipeline:

```java
public Mono<MovieResponse> createMovie(String title) {
    return reactiveMovieRepository.save(new Movie(title))
            .map(saved -> new MovieResponse(saved.getId(), saved.getTitle()));
}
```

For reactive transactions, use `ReactiveNeo4jTransactionManager` and Reactor's transaction context. Do not mix imperative repositories/transactions with reactive flows without an intentional conversion boundary.

## 8. Common Mistakes When Retrieving the ID After save

| Practice | Problem | Fix |
|---|---|---|
| Calling `save(movie)` while ignoring the return value | Immutable entities may not receive the ID on the input instance | Assign `Movie saved = save(movie)` and read `saved.getId()` |
| Using `movie.getId()` right after save | May be reading the old instance | Read the ID from the returned entity |
| Declaring `@Id` without assigning an ID and without `@GeneratedValue` | SDN has no identifier value to save a new entity | Assign a business ID or configure an ID generation mechanism |
| Using primitive `long` for a generated ID | Default value `0` does not clearly represent an unassigned ID state | Use the `Long` wrapper |
| Using an internal ID as a long-lived public ID | The ID is tied to the database and storage lifecycle | Use a UUID or business key |
| Calling `save` and returning the ID before the transaction completes | Could return a success result even if final commit fails under poor handling | Let the transaction complete before emitting a success response |
| Calling `.block()` in a reactive flow to get the ID | Blocks the reactive execution thread | Use `.map(saved -> saved.getId())` |

## 9. Verifying the ID After Saving

An integration test can verify that the ID is generated and the entity can be retrieved by that ID:

```java
@Test
void saveReturnsEntityWithGeneratedId() {
    Movie input = new Movie("The Graph Journey");

    Movie saved = movieRepository.save(input);

    assertThat(saved.getId()).isNotNull();
    assertThat(movieRepository.findById(saved.getId()))
            .isPresent()
            .get()
            .extracting(Movie::getTitle)
            .isEqualTo("The Graph Journey");
}
```

This test requires a Neo4j test instance or Testcontainers configured for the repository. For entities using UUIDs, verify `getId()` is non-blank and confirm the unique constraint is applied. For immutable entities, include a check demonstrating that the code uses the returned instance and does not rely on the input instance being mutated.

## 10. Self-Check

1. Does `save` return an ID or return an entity? How do you retrieve the ID from that result?
2. Why should you use `savedMovie.getId()` instead of assuming `newMovie.getId()` works?
3. What are the differences between a Neo4j internal ID, a UUID, and a business key?
4. Why does an immutable entity need a wither to receive a generated ID?
5. When should you create a unique constraint for an ID property?
6. What does `@Version` support when an entity uses a business key?
7. With a reactive repository, why should you use `map` to extract the ID from the emitted entity?
8. Why is having an ID in an object after writing not sufficient on its own to guarantee the transaction committed successfully?

Once you understand how `save` returns the entity, you can retrieve the right ID across mutable, immutable, and reactive models, while choosing an identity strategy suited to your Spring Data Neo4j application's data lifecycle and API contract.

## References

- [Spring Data Neo4j: Handling and provisioning of unique IDs](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/mapping-ids.html)
- [Spring Data Neo4j: Metadata-based mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
