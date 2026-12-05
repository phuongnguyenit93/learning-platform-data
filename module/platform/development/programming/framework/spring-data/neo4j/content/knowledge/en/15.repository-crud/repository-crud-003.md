# save, saveAll, and the Meaning of the Returned Object

In Spring Data Neo4j (SDN), `save` and `saveAll` are the two basic repository operations for writing entities into Neo4j. `save` takes one entity and returns the saved entity; `saveAll` takes a collection of entities and returns the corresponding entities after saving. The return value is crucial because SDN may create a new instance, especially when an immutable entity needs to receive an automatically generated ID.

Therefore, always keep the result of `save` or `saveAll`. Do not assume the input object is always mutated in place, and do not interpret `saveAll` as a guarantee that all data is written in a single Cypher statement. To control atomicity, define transaction boundaries at the service layer; to optimize large batches, measure actual queries and choose an appropriate write strategy.

## 1. Repositories Provide save and saveAll

Imperative repositories typically extend `Neo4jRepository`:

```java
public interface MovieRepository extends Neo4jRepository<Movie, Long> {
}
```

`Neo4jRepository<Movie, Long>` declares a repository managing the `Movie` entity with ID type `Long`. Common write methods are inherited from Spring Data's repository interfaces:

```java
<S extends T> S save(S entity);

<S extends T> Iterable<S> saveAll(Iterable<S> entities);
```

With the repository above, `T` is `Movie`. `save` returns an entity of the same concrete type `S`; `saveAll` returns `Iterable<S>`. These are the entities after the save operation and may be different instances from the input objects.

| Method | Input | Result | Use case |
|---|---|---|---|
| `save(entity)` | A single entity | The saved entity | Creating or updating a single domain object |
| `saveAll(entities)` | An `Iterable` of entities | An `Iterable` of saved entities | Writing a group of entities of the same type |

These two methods are entity-based write APIs. They do not replace dedicated Cypher queries when you need to update a few properties, aggregate data, or write large volumes with a custom structure.

## 2. save: Keeping the Returned Entity

Example of an entity using an automatically generated Neo4j internal ID:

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

Writing a new entity:

```java
Movie input = new Movie("The Graph Journey");

Movie saved = movieRepository.save(input);
Long movieId = saved.getId();

System.out.println("Saved movie ID: " + movieId);
```

`@Id` marks the identifier property and `@GeneratedValue` instructs SDN to generate an ID value as configured. `saved` is the result to use for subsequent steps. For mutable entities, SDN may assign the ID on the input instance. For immutable entities, SDN may return a new instance containing the ID; `input.getId()` may still be `null` in that case.

You can use the ID from the returned entity to query it back:

```java
Movie loaded = movieRepository.findById(saved.getId())
        .orElseThrow(() -> new IllegalArgumentException("Movie not found"));
```

Do not write code that discards the result:

```java
movieRepository.save(input);
Long movieId = input.getId(); // Unsafe with immutable entities
```

Making it a habit to assign the result to a variable ensures your code works properly with both mutable and immutable entities, and clarifies that the ID and mapping state must be read from the saved object.

## 3. Does save Mean Create or Update?

The name `save` encompasses both creating a new entity and updating an existing entity. SDN must determine the entity's new/existing state before choosing how to write it.

When an ID is generated and has no value yet, the entity is typically recognized as new. After saving, the entity has an ID, and subsequent saves can be handled as update operations. If the application assigns the ID itself before saving, pay special attention to how Spring Data detects newness.

### Entity Using a Generated ID

```java
@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;
}
```

When `id` is absent, SDN can treat the entity as new and create a node. When the entity already has an ID, `save` writes the entity state according to SDN's mapping.

### Entity Using an Application-Assigned Business ID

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

If the ID is already assigned before calling `save`, looking at the ID alone is not enough to distinguish a new entity from an existing one. A nullable `@Version` field lets Spring Data detect newness through an uninitialized version; SDN manages assigning and incrementing the version. Do not assign or increment `version` yourself in business code.

Once the entity already exists, the version is used for optimistic locking. If another transaction updates the entity first, a save based on an outdated version can fail rather than silently overwriting newer data.

If you use a business ID, create a corresponding unique constraint in Neo4j:

```cypher
CREATE CONSTRAINT movie_id IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.id IS UNIQUE;
```

A unique constraint enforces uniqueness at the database layer. It does not replace SDN's mechanism for detecting whether an entity is new or existing.

## 4. Meaning of the Returned Object with Immutable Entities

An immutable entity does not allow field mutation after construction. When SDN generates an ID, it needs a way to create a new instance with the newly assigned ID. A class can provide a wither:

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
    public Movie(Long id, String title) {
        this.id = id;
        this.title = title;
    }

    public Movie withId(Long id) {
        return new Movie(id, title);
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

`withId` returns a new instance, preserving `title` and receiving the new ID. `@PersistenceCreator` explicitly specifies the constructor used to instantiate the entity from read data. When saving:

```java
Movie input = new Movie("The Graph Journey");
Movie saved = movieRepository.save(input);

Long id = saved.getId();
// input may still hold id == null
```

If you continue passing `input` into another operation, the application could lose the newly generated ID or cause SDN to treat the object as a new entity. Use `saved` or the ID obtained from `saved`.

With a Java record, the principle is the same, except accessors use component names:

```java
@Node("Movie")
public record Movie(
        @Id @GeneratedValue Long id,
        String title) {

    public Movie withId(Long id) {
        return new Movie(id, title);
    }
}
```

```java
Movie saved = movieRepository.save(new Movie(null, "The Graph Journey"));
Long id = saved.id();
```

The key point of `save` is not whether the input object is modified; it is that the repository returns the entity representing the save result. Always use the returned value so your code does not depend on how SDN instantiates objects.

## 5. saveAll: Writing a Group of Entities

When you have multiple movies to save, use `saveAll`:

```java
List<Movie> input = List.of(
        new Movie("The Graph Journey"),
        new Movie("Neo4j in Practice"),
        new Movie("Connected Worlds")
);

Iterable<Movie> savedMovies = movieRepository.saveAll(input);

for (Movie movie : savedMovies) {
    System.out.println(movie.getId() + " - " + movie.getTitle());
}
```

`saveAll` returns `Iterable<Movie>`, so you can iterate over the result to get IDs, log them, or build DTOs. Do not assume each returned element is always the exact same object reference as in the `input` list; the rule of using the returned entity applies to every element as well.

If you need a list for further processing, you can convert the result into a `List`:

```java
List<Movie> savedList = StreamSupport
        .stream(savedMovies.spliterator(), false)
        .toList();
```

This example uses Java's `StreamSupport` and `toList()` from Java versions that support it. On older Java versions, you can collect using `Collectors.toList()`.

### Checking Inputs and Results

- `entities` must be a valid `Iterable`; do not pass `null`.
- Do not include `null` elements in the iterable.
- An empty iterable has no entities to save; the application can handle an empty result as a valid case.
- The result is an `Iterable` of saved entities, not a list of IDs.
- If you need IDs, iterate over the returned entities and read the ID via the corresponding accessor or getter.

Example of building a list of IDs:

```java
Iterable<Movie> saved = movieRepository.saveAll(input);

List<Long> ids = StreamSupport.stream(saved.spliterator(), false)
        .map(Movie::getId)
        .toList();
```

If the entity uses a `String` UUID, change the list type to `List<String>` and use `Movie::getId` accordingly.

## 6. saveAll Does Not Mean a Single Bulk Cypher Statement

`saveAll` is a Spring Data abstraction for saving multiple entities. The method name does not promise that SDN will generate a single Cypher query, a single network round-trip, or a specific bulk insert mechanism. The implementation and statement count depend on the SDN version, entity structure, relationships to write, and driver.

Therefore, distinguish between:

| Concept | Meaning |
|---|---|
| Calling `saveAll` | Sending a group of entities through the repository API |
| Bulk query | A single Cypher query processing many rows of data, typically using `UNWIND` |
| Batch/chunk | Splitting large datasets into multiple controlled-size groups |
| Transaction | Defining the scope of operations that commit or roll back together |

If the dataset has a few dozen entities and needs relationship mapping according to the domain model, `saveAll` is usually an easy API to use. If you need to write hundreds of thousands or millions of rows, measure execution time, memory, round-trips, and transaction size on representative data. You can use `Neo4jClient` or the driver to execute `UNWIND`-based Cypher:

```cypher
UNWIND $rows AS row
MERGE (m:Movie {id: row.id})
SET m.title = row.title,
    m.releaseYear = row.releaseYear;
```

This query receives a list of maps via the `$rows` parameter and processes each map in a single Cypher execution. `MERGE` is chosen by business ID; a unique constraint on `Movie.id` is needed to protect uniqueness. This write style works well for flat data and offers direct control, but the application becomes responsible for mapping, validation, relationships, and update semantics itself.

Do not replace repositories with bulk Cypher merely to reduce method call count. Choose based on your needs: rich entity and relationship mapping, or direct control over a focused write operation.

## 7. Transactions When Using save and saveAll

Spring Data Neo4j CRUD operations run inside transactions managed by the transaction manager. When a business use case consists of multiple repository operations that must all succeed or all fail together, place `@Transactional` on the service to establish a clear business boundary.

```java
@Service
public class CatalogService {

    private final MovieRepository movieRepository;
    private final ActorRepository actorRepository;

    public CatalogService(
            MovieRepository movieRepository,
            ActorRepository actorRepository) {
        this.movieRepository = movieRepository;
        this.actorRepository = actorRepository;
    }

    @Transactional
    public List<Movie> importMovies(List<Movie> movies) {
        Iterable<Movie> saved = movieRepository.saveAll(movies);

        List<Movie> result = StreamSupport
                .stream(saved.spliterator(), false)
                .toList();

        // Subsequent repository operations in the service
        // can participate in the same transaction.
        return result;
    }
}
```

This example shows the transaction boundary at the service layer. If the same method also saves actors, repository operations using the same transaction manager can participate in that same transaction. When an error causes the transaction to roll back, changes within the transaction are also rolled back.

A single `saveAll` call can run under the transaction configured for the repository method. However, if a business operation involves multiple repository calls or updates other data as well, do not let each operation have an independent commit boundary. Place `@Transactional` on the service to clearly define the entire unit of work.

An ID assigned on an object before the transaction commits does not prove the data is durable. If the commit fails, the caller must not return a success response just because it read an ID from an in-memory object.

### Large Batches and Transaction Duration

An overly large transaction can hold resources for too long, increase the volume of data to roll back, and affect concurrent operations. For large imports, consider splitting into chunks:

```java
for (List<Movie> chunk : partition(movies, 500)) {
    catalogService.importMovieChunk(chunk);
}
```

`partition` is an illustrative helper that splits a list into groups of at most 500 elements; implement it using a library or an application utility. Each call to `importMovieChunk` can run as a separate transaction if `@Transactional` is placed on the service proxy. Choose chunk size based on benchmarks and resource limits rather than assuming 500 is optimal for every system.

## 8. saveAll and Relationships in the Entity Graph

SDN maps not only node properties but also relationships declared on the entity. When saving an entity with `@Relationship` fields, SDN processes the portion of the graph belonging to that entity's mapping according to the object's state.

Example of a `Movie` with a collection of actors:

```java
@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @Relationship(type = "FEATURES", direction = Relationship.Direction.OUTGOING)
    private Set<Actor> actors = new HashSet<>();
}
```

When saving multiple movies with `saveAll`, SDN must process the nodes and relationships modeled in each entity. That does not mean every reachable node across the entire graph is automatically loaded or written. The outcome depends on the entity mapping and the data present in the objects.

In particular, avoid fetching a projection or a partially loaded entity and then calling `save`/`saveAll` as if it were the complete aggregate. Missing relationships in the object can lead to unintended synchronization results. Use projections for read-only queries; when updating an aggregate, load the full portion of data the write operation needs to manage.

## 9. save and saveAll in Reactive SDN

Reactive repositories have signatures returning publishers instead of synchronous results. Common ones are:

```java
Mono<Movie> save(Movie entity);

<S extends Movie> Flux<S> saveAll(Iterable<S> entities);
```

Example of reading the ID from an entity after saving:

```java
public Mono<Long> createMovie(String title) {
    return reactiveMovieRepository.save(new Movie(title))
            .map(Movie::getId);
}
```

For multiple entities:

```java
public Flux<Long> createMovies(List<Movie> movies) {
    return reactiveMovieRepository.saveAll(movies)
            .map(Movie::getId);
}
```

Publishers only execute when subscribed to. Chain ID handling using `map`, `flatMap`, or another suitable reactive operator. Do not call `.block()` or manually `subscribe()` inside a standard reactive service just to extract an ID; doing so breaks the non-blocking chain and can cause errors on the event loop.

Reactive transactions use `ReactiveNeo4jTransactionManager` and Reactor's transaction context. Do not mix imperative repositories with reactive flows without clearly designing conversion and transaction boundaries.

## 10. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Calling `save` and ignoring the return value | Losing the ID or updated state of immutable entities | Assign and use the returned entity |
| Using the input object to read the ID | May read `null` with immutable entities | Read the ID from the `save` result |
| Assuming `save` only creates new records | Misunderstanding saves of existing entities | Understand newness detection and `@Version` |
| Assigning a business ID without designing newness | New entities may be treated as existing ones | Use nullable `@Version` and an appropriate unique constraint |
| Assuming `saveAll` returns a list of IDs | Wrong result type and ignoring saved entities | Iterate over the `Iterable` and extract the ID from each entity |
| Assuming `saveAll` is always a single bulk query | Performance expectations not guaranteed by the API contract | Measure in practice; use `UNWIND` when controlled bulk Cypher is needed |
| Saving a partially loaded aggregate | Can corrupt properties or relationships | Use projections for reads and load the full aggregate for writes |
| Splitting one business operation into independent transactions | One part may commit while another fails | Place `@Transactional` at the service layer |
| Calling `.block()` in a reactive service | Blocks execution threads | Use a `Mono`/`Flux` pipeline |

## 11. Checklist Before Using save or saveAll

1. Does the repository declare the correct entity type and ID type?
2. Does the entity use a generated ID or an application-assigned business ID?
3. If the entity is immutable, is there an appropriate wither and does the code retain the `save` result?
4. If using a business ID, does SDN have enough information to distinguish new vs. existing entities, such as a nullable `@Version`?
5. Does `saveAll` receive an iterable free of `null` elements, and is the result handled properly?
6. Does the business operation require multiple actions to commit or roll back together? If so, is the transaction placed on the service?
7. Does the entity graph contain all properties and relationships the write operation needs to manage?
8. For large batches, have you measured query count, execution time, memory, and transaction size?
9. If using a reactive repository, does result handling preserve the non-blocking pipeline?

## 12. Self-Check

1. Does `save` return the entity or the ID? Why should you keep the returned object?
2. What is the difference in obtaining the ID between mutable and immutable entities?
3. Why is `@Version` useful when an entity uses a pre-assigned business ID?
4. What input type does `saveAll` accept and what result type does it return?
5. Can you assume `saveAll` always executes a single Cypher query? Why or why not?
6. When should you place `@Transactional` on the service instead of relying solely on the repository transaction?
7. Why should you avoid saving an entity constructed from a partial read-only projection?
8. How does extracting IDs from a `saveAll` result in a reactive repository differ from an imperative repository?

Once you properly understand `save`, `saveAll`, and the meaning of the returned entity, you can write one or multiple nodes through repositories, reliably retrieve generated IDs, control transactions, and select write approaches suited to data scale in Spring Data Neo4j applications.
