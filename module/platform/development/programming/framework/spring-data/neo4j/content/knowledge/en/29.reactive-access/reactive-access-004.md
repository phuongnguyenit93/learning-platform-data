# Declaring ReactiveNeo4jRepository and Choosing Appropriate Result Types

## Lesson Objectives

After this lesson, you can:

- Declare a reactive repository using `ReactiveNeo4jRepository<T, ID>`.
- Understand the repository interfaces that `ReactiveNeo4jRepository` extends and the groups of operations provided.
- Choose `Mono<T>`, `Flux<T>`, `Mono<Boolean>`, `Mono<Long>`, and `Mono<Void>` based on result cardinality.
- Declare derived queries and custom Cypher queries with reactive return types.
- Use `Sort`, limit results, and build reactive-friendly pagination queries.
- Avoid turning reactive flows into synchronous operations with `block()` or calling `subscribe()` inside the repository/service layer.

## 1. Reactive Repositories in Spring Data Neo4j

Spring Data Neo4j (SDN) supports two data access models: imperative and reactive. The reactive model is built on Reactive Streams and Project Reactor, representing database results as publishers instead of returning synchronous objects or collections.

SDN's dedicated reactive repository is:

```java
org.springframework.data.neo4j.repository.ReactiveNeo4jRepository
```

This interface is parameterized by:

- `T`: the entity type managed by the repository.
- `ID`: the type of the entity's `@Id` field.

For example, if a `Movie` entity has a `String` ID, the repository is declared as `ReactiveNeo4jRepository<Movie, String>`.

Reactive repositories do not change how nodes and relationships are modeled. Entities still use annotations such as `@Node`, `@Id`, `@Relationship`, and `@RelationshipProperties`. The difference lies in the access API: read and write operations return `Mono` or `Flux`.

## 2. Preparing the Reactive Infrastructure

Reactive access requires Spring's reactive infrastructure and Neo4j reactive driver support. SDN contains both imperative and reactive programming models in the same library; the application must include the appropriate reactive dependencies, typically Reactor and Spring WebFlux.

With Spring Boot, common dependencies are:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-neo4j</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
```

Neo4j connection settings still use the `spring.neo4j` namespace:

```properties
spring.neo4j.uri=bolt://localhost:7687
spring.neo4j.authentication.username=neo4j
spring.neo4j.authentication.password=secret
```

The reactive model requires Neo4j server version 4 or higher and the Spring reactive stack. When using the Spring Boot starter, repositories are usually enabled automatically via auto-configuration. You do not need to declare the repository-enabling annotation manually if the default configuration already scans the right packages.

If the application configures repositories manually, you can use `@EnableReactiveNeo4jRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableReactiveNeo4jRepositories;

@Configuration
@EnableReactiveNeo4jRepositories(
    basePackages = "com.example.graph.repository"
)
public class ReactiveNeo4jConfiguration {
}
```

This annotation lets you specify the repository packages to scan as well as corresponding reactive components such as `ReactiveNeo4jTemplate` or `ReactiveNeo4jTransactionManager` when the application defines custom beans.

Do not arbitrarily mix imperative and reactive database access within the same business flow. Even though SDN supports both models in the same binary, mixing them makes transaction boundaries and execution behavior harder to predict.

## 3. Example Entity

Suppose an application manages movies. The entity is declared as a standard node:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    private String id;

    private String title;

    private Integer released;

    private String imdbId;

    protected Movie() {
    }

    public Movie(
            String id,
            String title,
            Integer released,
            String imdbId) {
        this.id = id;
        this.title = title;
        this.released = released;
        this.imdbId = imdbId;
    }

    public String getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public Integer getReleased() {
        return released;
    }

    public String getImdbId() {
        return imdbId;
    }
}
```

The entity remains a data model mapped by SDN to the `Movie` node. A reactive repository does not require entities to extend a special base class or wrap individual fields in `Mono`/`Flux`.

## 4. Declaring ReactiveNeo4jRepository

A repository simply extends `ReactiveNeo4jRepository` and declares the domain type and ID type:

```java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface MovieRepository
        extends ReactiveNeo4jRepository<Movie, String> {
}
```

`ReactiveNeo4jRepository` extends the following interfaces:

| Parent Interface | Purpose |
| --- | --- |
| `ReactiveCrudRepository<T, ID>` | Reactive CRUD operations |
| `ReactiveSortingRepository<T, ID>` | Sorted query operations |
| `ReactiveQueryByExampleExecutor<T>` | Query-by-Example in the reactive model |
| `Repository<T, ID>` | Spring Data repository marker interface |

Thus, the repository comes with operations such as finding by ID, finding all, saving, deleting, checking existence, and counting data. You do not need to write implementations for these basic CRUD operations.

## 5. Key Reactive Result Types

In Project Reactor, SDN primarily uses two publisher types:

- `Mono<T>`: emits zero or one element.
- `Flux<T>`: emits zero, one, or many elements.

Choose the return type based on how many results the method is expected to produce:

| Return Type | Meaning | Example |
| --- | --- | --- |
| `Mono<Movie>` | No Movie or at most one Movie | Finding by a unique code |
| `Flux<Movie>` | Zero, one, or many Movies | Finding movies by release year |
| `Mono<Boolean>` | True/false check result | Checking if a node exists |
| `Mono<Long>` | A count value | Counting nodes |
| `Mono<Void>` | Only cares about operation completion | Deleting an entity |

### 5.1. Mono<T> for Single Results

`Mono<T>` fits when a query condition is expected to return at most one entity, such as looking up by a unique business identifier:

```java
import reactor.core.publisher.Mono;

public interface MovieRepository
        extends ReactiveNeo4jRepository<Movie, String> {

    Mono<Movie> findByImdbId(String imdbId);
}
```

Behavior:

- One matching node: `Mono` emits the `Movie`.
- No matching node: `Mono.empty()`.
- Multiple matching nodes: a query method expecting a single result may throw `IncorrectResultSizeDataAccessException`.

Therefore, if using `Mono<Movie>` for `findByImdbId`, the data should ensure `imdbId` is unique via a unique constraint or corresponding business rule.

Do not use `Optional<Movie>` as a reactive return type. `Mono<Movie>` already represents the presence or absence of a value without wrapping in `Optional`.

### 5.2. Flux<T> for Multiple Results

When a query can return multiple nodes, use `Flux<T>`:

```java
import reactor.core.publisher.Flux;

public interface MovieRepository
        extends ReactiveNeo4jRepository<Movie, String> {

    Flux<Movie> findByReleasedGreaterThanEqual(Integer year);
}
```

If the query finds movies released from 2020 onward, `Flux<Movie>` emits each matching result sequentially. If there are no matches, the publisher completes without emitting any elements.

`Flux` suits variable-sized results. You do not need to know upfront how many movies will be returned when declaring the method.

### 5.3. Return Types from Inherited CRUD Methods

CRUD methods also use reactive return types:

| Method | Common Return Type | Meaning |
| --- | --- | --- |
| `findById(id)` | `Mono<T>` | Find one entity by ID |
| `findAll()` | `Flux<T>` | Read multiple entities |
| `findAllById(ids)` | `Flux<T>` | Read entities by multiple IDs |
| `save(entity)` | `Mono<S>` | Save one entity and emit the saved entity |
| `saveAll(entities)` | `Flux<S>` | Save multiple entities |
| `existsById(id)` | `Mono<Boolean>` | Check existence |
| `count()` | `Mono<Long>` | Count entities |
| `deleteById(id)` | `Mono<Void>` | Delete by ID |

Usage example:

```java
Mono<Movie> saved = movieRepository.save(
    new Movie("m-101", "Example Film", 2024, "tt1234567")
);

Mono<Movie> found = movieRepository.findById("m-101");

Mono<Boolean> exists = movieRepository.existsById("m-101");

Mono<Long> total = movieRepository.count();

Mono<Void> deleted = movieRepository.deleteById("m-101");
```

The variables above only hold publishers describing operations. They have not necessarily executed any queries at the moment they are created.

## 6. Combining Derived Queries with Mono and Flux

Derived query naming rules are still based on entity properties. The difference is that the return type is chosen according to result cardinality:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import org.springframework.data.domain.Sort;
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface MovieRepository
        extends ReactiveNeo4jRepository<Movie, String> {

    Mono<Movie> findByImdbId(String imdbId);

    Flux<Movie> findByReleasedGreaterThanEqual(Integer year);

    Flux<Movie> findByTitleContainingIgnoreCase(
        String keyword,
        Sort sort
    );

    Flux<Movie> findTop10ByReleasedGreaterThanEqualOrderByReleasedDesc(
        Integer year
    );
}
```

Invocation example:

```java
Flux<Movie> recentMovies =
    movieRepository.findByReleasedGreaterThanEqual(2020);

Flux<Movie> sortedMovies =
    movieRepository.findByTitleContainingIgnoreCase(
        "star",
        Sort.by(Sort.Order.asc("title"), Sort.Order.desc("released"))
    );

Flux<Movie> topMovies =
    movieRepository.findTop10ByReleasedGreaterThanEqualOrderByReleasedDesc(
        2015
    );
```

Notes:

- `Sort` uses entity property names, such as `title` or `released`.
- `Top10` limits the number of returned results.
- For multi-element results, use `Flux` even when the query has a count limit.
- For single-result queries, ensure the condition truly matches at most one record.

## 7. Custom Cypher Also Returns Mono or Flux

Methods annotated with `@Query` can return the publisher matching the Cypher output:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface MovieRepository
        extends ReactiveNeo4jRepository<Movie, String> {

    @Query("""
        MATCH (m:Movie)
        WHERE m.released >= $year
        RETURN m
        ORDER BY m.released DESC, m.title ASC
        """)
    Flux<Movie> findReleasedSince(@Param("year") Integer year);

    @Query("""
        MATCH (m:Movie {imdbId: $imdbId})
        RETURN m
        """)
    Mono<Movie> findOneByImdbId(@Param("imdbId") String imdbId);
}
```

Choose the result type based on how many records the Cypher query can return, not merely whether the query uses `MATCH`.

- `Flux<Movie>` when there may be multiple nodes.
- `Mono<Movie>` when the query must return at most one node.
- If a custom query returns multiple records while declared as `Mono<Movie>`, multiple results will trigger a cardinality error instead of picking one node arbitrarily.

With custom Cypher, ensure the `RETURN` clause produces a structure suitable for the entity SDN needs to map.

## 8. Pagination, Limiting, and Sorting in Reactive Repositories

`ReactiveNeo4jRepository` extends `ReactiveSortingRepository`, so it includes the `Sort` sorting API. Derived queries can also accept `Sort` when dynamic ordering is needed.

Reactive repositories target `Flux` and `Mono` publishers; `Page<T>` is a synchronous wrapper carrying total page metadata and is therefore not an appropriate reactive result type. If you need to return data in slices, you can choose one of these approaches:

- Use `Flux<T>` with `Sort` to order results.
- Use `First` or `Top` keywords to limit the result count.
- With custom Cypher, bind `SKIP` and `LIMIT` and return `Flux<T>`.
- If you need the total record count, execute a separate count query returning `Mono<Long>` and combine both publishers into a result DTO.

Example custom query with explicit offset and limit:

```java
@Query("""
    MATCH (m:Movie)
    WHERE m.released >= $year
    RETURN m
    ORDER BY m.released DESC, m.id ASC
    SKIP $skip
    LIMIT $limit
    """)
Flux<Movie> findMovieWindow(
    @Param("year") Integer year,
    @Param("skip") long skip,
    @Param("limit") long limit
);
```

You can declare a separate count query:

```java
@Query("""
    MATCH (m:Movie)
    WHERE m.released >= $year
    RETURN count(m)
    """)
Mono<Long> countMoviesReleasedSince(@Param("year") Integer year);
```

In custom queries, the application is responsible for ensuring `ORDER BY`, `SKIP`, and `LIMIT` are placed in the right order. Use a deterministic ordering, such as adding ID as a tie-breaker when multiple nodes share the same release year.

## 9. Publishers Are Lazy: Queries Run Upon Subscription

An important trait of Reactor is that publishers are usually lazy. When calling a repository, the application receives a description of an operation; the query is executed when a subscriber consumes the publisher.

Example:

```java
Mono<Movie> moviePublisher =
    movieRepository.findByImdbId("tt1234567");
```

The code above creates a publisher. Without a subscriber, no result is consumed and the operation may not have executed.

In the service layer, return the publisher to the next calling layer:

```java
import reactor.core.publisher.Flux;
import org.springframework.stereotype.Service;

@Service
public class MovieService {

    private final MovieRepository movieRepository;

    public MovieService(MovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    public Flux<Movie> findRecentMovies(Integer fromYear) {
        return movieRepository.findByReleasedGreaterThanEqual(fromYear);
    }
}
```

In Spring WebFlux, controllers can return `Flux` or `Mono` directly; the framework subscribes and writes the results to the HTTP response.

Do not call `subscribe()` inside a repository or service just to trigger the query. Doing so detaches the operation from the caller's pipeline and makes error handling, cancellation, transactions, and results difficult to control.

Also do not call `block()` in normal reactive flows. `block()` turns the operation synchronous, can block the event loop, and defeats the benefits of reactive execution.

## 10. Combining Multiple Publishers Without Blocking

Reactor provides operators for combining publishers. For example, needing to return a list of movies together with the total matching count:

```java
import reactor.core.publisher.Mono;

public record MovieSearchResult(
    java.util.List<Movie> movies,
    long total
) {
}
```

The service can combine `Flux<Movie>` and `Mono<Long>`:

```java
public Mono<MovieSearchResult> searchMovies(
        Integer year,
        long skip,
        long limit) {

    Mono<java.util.List<Movie>> movies =
        movieRepository.findMovieWindow(year, skip, limit)
            .collectList();

    Mono<Long> total =
        movieRepository.countMoviesReleasedSince(year);

    return Mono.zip(movies, total)
        .map(tuple -> new MovieSearchResult(
            tuple.getT1(),
            tuple.getT2()
        ));
}
```

`collectList()` gathers the elements of a `Flux` into a `List` and only completes when the `Flux` ends. This is suitable when the page size is already bounded. Do not collect an unbounded `Flux` into memory merely for JSON convenience.

`Mono.zip()` combines two independent results. If one publisher emits no value (for instance, a `Mono.empty()`), `zip` can complete without constructing the DTO; in the example, the count query should return a numeric value even when no nodes match.

## 11. Testing Reactive Result Types

Do not test reactive repositories by calling `block()` in every test. Project Reactor provides `StepVerifier` to verify the signals emitted by a publisher.

Example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import reactor.test.StepVerifier;

@SpringBootTest
class MovieRepositoryTest {

    @Autowired
    MovieRepository movieRepository;

    @Test
    void findsMovieByImdbId() {
        StepVerifier.create(movieRepository.findByImdbId("tt1234567"))
            .assertNext(movie ->
                assertThat(movie.getTitle()).isEqualTo("Example Film")
            )
            .verifyComplete();
    }

    @Test
    void returnsEmptyWhenMovieDoesNotExist() {
        StepVerifier.create(movieRepository.findByImdbId("missing"))
            .verifyComplete();
    }
}
```

`StepVerifier` subscribes to the publisher, asserts emitted elements, and verifies terminal signals. It can also verify errors, such as when a `Mono` receives more results than expected.

In the example, `@SpringBootTest` initializes the application context and injects the repository. The test environment must configure a Neo4j test database with sample data before asserting. Tests should verify cases with data, without data, and when cardinality mismatches the return type.

## 12. Common Pitfalls

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Repository extends `Neo4jRepository` while method returns `Mono` | Mixes imperative repository with reactive return type | Use `ReactiveNeo4jRepository` |
| Using `Optional<T>` for reactive methods | Cannot participate in a reactive pipeline | Use `Mono<T>` |
| Using `Mono<T>` for a query that can return multiple nodes | Throws an error if more than one result exists | Use `Flux<T>` or explicitly limit the query |
| Using `Flux<T>` for a unique result without needing multiple | Overly broad method contract, harder to catch duplicate data | Use `Mono<T>` when constrained to at most one result |
| Expecting `Mono.empty()` to be an error | Mishandles not-found cases | Use `switchIfEmpty`, `defaultIfEmpty`, or handle in controller |
| Returning `Page<T>` from a reactive repository | Uses synchronous wrapper in a reactive API | Use `Flux<T>` and `Mono<Long>` for data and total count |
| Calling `block()` in a reactive service | Blocks reactive processing thread | Chain publishers using Reactor operators |
| Calling `subscribe()` inside a service | Detaches query from caller's pipeline | Return the publisher to controller or calling layer |
| Calling `collectList()` on a very large `Flux` | Loads entire result set into memory | Process element-by-element or limit results |
| Missing reactive infrastructure | Repository cannot execute in reactive mode | Add Reactor, reactive Spring, and compatible driver |
| Mixing imperative and reactive access in the same flow | Unpredictable transactions and execution | Choose one consistent model for the business flow |

## 13. Self-Check Questions

1. Which interfaces does `ReactiveNeo4jRepository<T, ID>` extend?
2. What do the type parameters `T` and `ID` represent?
3. When should you declare `Mono<Movie>`?
4. What does `Mono.empty()` mean when a query finds no matching node?
5. What happens if a query method returns `Mono<T>` but Cypher finds multiple nodes?
6. When should you use `Flux<Movie>`?
7. What are the reactive return types of `count()`, `existsById()`, and `deleteById()`?
8. What capability does `ReactiveSortingRepository` provide?
9. Why is `Page<T>` unsuitable as a reactive result type?
10. How can you limit custom Cypher results while still returning `Flux<T>`?
11. When does a publisher actually execute the query?
12. Why should you avoid calling `block()` or `subscribe()` inside a service?
13. How does `StepVerifier` assist in testing publishers?

## References

- [Spring Data Neo4j – Getting started and reactive repositories](https://docs.spring.io/spring-data/neo4j/reference/getting-started.html)
- [ReactiveNeo4jRepository API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/ReactiveNeo4jRepository.html)
- [EnableReactiveNeo4jRepositories API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/config/EnableReactiveNeo4jRepositories.html)
- [Spring Data Neo4j – Repository query return types](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-return-types-reference.html)
- [Project Reactor – Reference Guide](https://projectreactor.io/docs/core/release/reference/)

## Conclusion

`ReactiveNeo4jRepository<T, ID>` is the dedicated repository for reactive Neo4j access. It inherits reactive CRUD, sorting, and query-by-example capabilities while providing repository operations via publishers instead of synchronous results.

Choose `Mono<T>` when a query has at most one result and `Flux<T>` when multiple results are possible. Existence checks, counts, and deletions can be expressed with `Mono<Boolean>`, `Mono<Long>`, and `Mono<Void>` respectively. For large result sets, use `Flux` and process through pipelines; when limiting, sorting, or pagination is needed, use `Sort`, `Top`/`First`, or custom Cypher with `SKIP`/`LIMIT` and a separate count query when required.

Reactive repositories only deliver their benefits when publishers are composed into pipelines and subscribed to at the execution boundary. Pass `Mono` or `Flux` through service and controller layers, avoid blocking threads with `block()`, and verify behavior using `StepVerifier`.
