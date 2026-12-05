# Avoiding block(), Manual subscribe(), and Mixing Synchronous APIs in Reactive Chains

Spring Data Neo4j (SDN) supports reactive Neo4j access through Reactor, reactive repositories, `ReactiveNeo4jTemplate`, and `ReactiveNeo4jClient`. These APIs return `Mono` or `Flux`, enabling applications to describe asynchronous operation flows without blocking threads waiting for results.

To preserve those benefits, the entire flow must be chained together and returned to the framework for management. Calling `block()`, calling `subscribe()` manually inside a service, or invoking a synchronous repository inside a reactive operator can block the event loop, lose the transaction context, and make errors or execution lifecycles hard to control.

This lesson focuses on three common pitfalls: blocking threads with `block()`, detaching flows via manual `subscribe()`, and mixing imperative APIs into reactive pipelines.

## 1. How Does Reactive Access Work?

In the imperative model, a repository call typically waits for the database to return results before returning `Movie` or `List<Movie>`. In the reactive model, the method returns a publisher describing work to be performed when subscribed to.

| Reactor Type | Meaning | Example in SDN |
|---|---|---|
| Mono<T> | Zero or one element of type T | Finding one movie, saving an entity |
| Flux<T> | Zero, one, or many elements of type T | Finding many movies, streaming a result list |
| Mono<Void> | Signals completion or error only, emits no data | Deleting an entity, write operation needing no result |

Calling a reactive repository or client normally only builds a publisher. The query executes when a subscriber requests data. Therefore, if a method creates a `Mono<Movie>` without returning it to the caller or having anything subscribe, the database operation may never happen.

```mermaid
sequenceDiagram
    participant C as WebFlux Controller
    participant S as Service
    participant R as Reactive Repository
    participant N as Neo4j
    C->>S: call method returning Mono/Flux
    S->>R: create publisher from repository
    R-->>S: return publisher
    S-->>C: return publisher
    Note over C: Framework subscribes while handling request
    C->>R: request data
    R->>N: execute Cypher via reactive driver
    N-->>R: emit records
    R-->>C: emit entities or complete
```

Reactive does not mean every Java operation automatically becomes asynchronous. Only APIs designed to be reactive perform I/O that way. A synchronous call placed inside `map` still blocks the thread running the pipeline.

## 2. Use ReactiveNeo4jRepository Instead of Synchronous Repositories

Declare a reactive repository using `ReactiveNeo4jRepository`:

```java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface MovieRepository
        extends ReactiveNeo4jRepository<Movie, String> {

    Flux<Movie> findByStatus(String status);

    Mono<Movie> findOneByTitle(String title);
}
```

Methods looking up a single entity return `Mono<Movie>`, while methods that may return multiple entities return `Flux<Movie>`. CRUD operations also use reactive types: `findById` returns `Mono<Movie>`, `save` returns `Mono<Movie>`, and `deleteById` returns `Mono<Void>`.

A service simply forwards the publisher:

```java
@Service
public class MovieQueryService {

    private final MovieRepository movieRepository;

    public MovieQueryService(MovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    public Mono<Movie> findById(String id) {
        return movieRepository.findById(id);
    }

    public Flux<Movie> findPublishedMovies() {
        return movieRepository.findByStatus("PUBLISHED");
    }
}
```

The service does not need to subscribe itself or wait for results. The caller decides how to compose the publisher; WebFlux can accept `Mono` or `Flux` directly from controllers.

## 3. Do Not Call block() Inside a Reactive Pipeline

`block()` registers a subscriber and waits synchronously for the result. When called on a reactive processing thread, that thread is held until the publisher finishes or times out. If the blocked thread is a WebFlux event-loop thread, other requests sharing that event loop may be delayed.

Incorrect example:

```java
public Movie findMovie(String id) {
    return movieRepository.findById(id).block();
}
```

This method turns a reactive operation into a synchronous one. It also forces the caller to receive `Movie` immediately, losing the ability to compose the stream with other asynchronous operations.

Correct version:

```java
public Mono<Movie> findMovie(String id) {
    return movieRepository.findById(id);
}
```

If you need to transform the entity:

```java
public Mono<MovieDetails> findDetails(String id) {
    return movieRepository.findById(id)
            .map(movie -> new MovieDetails(
                    movie.getId(),
                    movie.getTitle(),
                    movie.getStatus()));
}
```

`map` performs a synchronous transformation on the emitted element. There is no need to block a thread to unwrap the entity before constructing the DTO.

The following calls also block or wait synchronously and should be avoided on the event loop:

- `block()`, `blockOptional()`, `blockFirst()`, and `blockLast()`.
- `Future.get()` or `join()` on an incomplete task.
- `Thread.sleep(...)`.
- Calling JDBC, blocking file I/O, or synchronous HTTP client APIs inside `map`/`flatMap`.
- Converting a publisher to a collection via a synchronous blocking wait.

Do not use `Mono.just(repository.findById(id))` to turn a synchronous repository call into a reactive one. The synchronous call already executed before `Mono.just` was constructed; at that point the publisher merely wraps an already-computed value.

## 4. Do Not Manually Call subscribe() Inside a Service

`subscribe()` starts a processing flow detached from the flow managed by the caller. When a service subscribes on its own, the caller no longer receives a publisher representing the entire unit of work.

Incorrect example:

```java
public void publish(String movieId) {
    movieRepository.findById(movieId)
            .flatMap(movie -> {
                movie.publish();
                return movieRepository.save(movie);
            })
            .subscribe();
}
```

The code above has several issues:

- The method returns immediately without letting the caller know whether the database save finished.
- Errors occurring after `subscribe()` do not propagate along the error signal of the active request.
- A transaction opened in an outer calling service may finish before the inner detached publisher completes.
- The caller cannot compose this operation with subsequent steps in a controlled way.

Return the publisher instead:

```java
public Mono<Movie> publish(String movieId) {
    return movieRepository.findById(movieId)
            .switchIfEmpty(Mono.error(
                    new IllegalArgumentException("Movie not found")))
            .flatMap(movie -> {
                movie.publish();
                return movieRepository.save(movie);
            });
}
```

The returned publisher represents the entire find, mutate, and save chain. The caller can attach an audit step, return an HTTP response, or handle errors without losing completion signals.

`subscribe()` still has a place at application boundaries, such as a standalone program managing its own lifecycle or an explicitly designed event consumer. In typical WebFlux controllers, services, and repositories, let the framework subscribe.

## 5. Let WebFlux Manage Subscriptions at the HTTP Boundary

A reactive controller returns `Mono` or `Flux` directly:

```java
@RestController
@RequestMapping("/movies")
public class MovieController {

    private final MovieQueryService movieQueryService;

    public MovieController(MovieQueryService movieQueryService) {
        this.movieQueryService = movieQueryService;
    }

    @GetMapping("/{id}")
    public Mono<Movie> getMovie(@PathVariable String id) {
        return movieQueryService.findById(id);
    }

    @GetMapping
    public Flux<Movie> getPublishedMovies() {
        return movieQueryService.findPublishedMovies();
    }
}
```

WebFlux manages the subscription and writes data to the response according to the publisher. If a `Mono` is empty, it can be mapped to HTTP 404 using an error handler or `switchIfEmpty` as appropriate. Do not call `subscribe()` in the controller and return `void`, because then the framework has no publisher left to track outcomes.

In synchronous Spring MVC applications, return types and request lifecycles differ from WebFlux. Do not take an MVC controller and tack `block()` onto reactive repositories just to make signatures look synchronous. Pick a data access model consistent with your application's web stack.

## 6. Distinguishing map, flatMap, and Chaining Operators

A common mistake is using `map` when the inner function returns a publisher. The result becomes `Mono<Mono<T>>` or `Flux<Mono<T>>`, instead of a flattened stream.

**Use `map` for synchronous transformations:**

```java
Mono<MovieSummary> summary =
        movieRepository.findById(movieId)
                .map(movie -> new MovieSummary(
                        movie.getId(),
                        movie.getTitle()));
```

**Use `flatMap` when the next step returns a `Mono`:**

```java
Mono<MovieDetails> details =
        movieRepository.findById(movieId)
                .flatMap(movie ->
                        reviewRepository.findAverageScore(movieId)
                                .map(score -> new MovieDetails(
                                        movie.getId(),
                                        movie.getTitle(),
                                        score)));
```

**Use `flatMapMany` to transition from a `Mono` to a `Flux`:**

```java
Flux<Review> reviews =
        movieRepository.findById(movieId)
                .flatMapMany(movie ->
                        reviewRepository.findByMovieId(movie.getId()));
```

**Use `then` when waiting for the previous operation to complete before running the next:**

```java
Mono<Void> removeMovie(String movieId) {
    return reviewRepository.deleteByMovieId(movieId)
            .then(movieRepository.deleteById(movieId));
}
```

`then` ignores elements from the preceding publisher and only continues after that publisher completes. This expresses a clear ordering dependency.

**Use `concatMap` when each element must be processed sequentially:**

```java
Flux<Movie> saved =
        Flux.fromIterable(movies)
                .concatMap(movieRepository::save);
```

`flatMap` can allow multiple inner publishers to run concurrently; `concatMap` preserves sequential one-by-one processing order. When operations depend on one another or require deterministic write ordering, `concatMap` is usually easier to reason about.

## 7. Combining Independent Queries Without Blocking

If two queries are independent, combine their results using `Mono.zip`:

```java
public Mono<MovieDashboard> loadDashboard(String movieId) {
    Mono<Movie> movie = movieRepository.findById(movieId);
    Mono<Long> reviewCount = reviewRepository.countByMovieId(movieId);

    return Mono.zip(movie, reviewCount)
            .map(tuple -> new MovieDashboard(
                    tuple.getT1().getId(),
                    tuple.getT1().getTitle(),
                    tuple.getT2()));
}
```

`zip` waits for both publishers to emit results and forms a tuple. If either source completes empty or errors, decide the expected behavior explicitly: return empty, supply a default value, or propagate the error. Do not use `zip` when one step depends on the previous step's result; use `flatMap` for that.

Within a write transaction, avoid issuing multiple concurrent writes on the same transaction when ordering or dependencies matter. Use `then`, `concatMap`, or `flatMap` following the dependency chain to express order.

## 8. ReactiveNeo4jTemplate and ReactiveNeo4jClient

When you do not need a dedicated repository per entity, `ReactiveNeo4jTemplate` provides CRUD and entity mapping operations as publishers:

```java
public Mono<Movie> findMovie(String id) {
    return reactiveNeo4jTemplate.findById(id, Movie.class);
}

public Flux<Movie> findAllMovies() {
    return reactiveNeo4jTemplate.findAll(Movie.class);
}

public Mono<Movie> saveMovie(Movie movie) {
    return reactiveNeo4jTemplate.save(movie);
}
```

These methods return `Mono` or `Flux`, so they can be chained directly into reactive services.

For custom Cypher queries or DTO projections, use `ReactiveNeo4jClient`:

```java
public record MovieCard(String id, String title) {
}

public Flux<MovieCard> findMovieCards(String status) {
    return reactiveNeo4jClient.query("""
            MATCH (m:Movie {status: $status})
            RETURN m.id AS id, m.title AS title
            ORDER BY m.title
            """)
            .bind(status).to("status")
            .fetchAs(MovieCard.class)
            .mappedBy((typeSystem, record) -> new MovieCard(
                    record.get("id").asString(),
                    record.get("title").asString()))
            .all();
}
```

`all()` returns `Flux<MovieCard>`. For a single result, use `one()` to obtain `Mono<T>`; for operations needing no records, use `run()` and retain the resulting publisher. The reactive client only executes the query when the publisher is subscribed to.

Do not substitute `Neo4jClient` for `ReactiveNeo4jClient` inside a reactive pipeline. The two APIs look similar syntactically but differ in execution model and return types.

## 9. Do Not Mix Synchronous Repositories into Reactive Streams

Suppose an application has both repositories:

```java
interface MovieRepository
        extends ReactiveNeo4jRepository<Movie, String> {
}

interface LegacyMovieRepository
        extends Neo4jRepository<Movie, String> {
}
```

Calling a synchronous repository inside a reactive operator is still a synchronous blocking operation:

```java
public Mono<Movie> findMovie(String id) {
    return reactiveMovieRepository.findById(id)
            .map(movie -> legacyMovieRepository.findById(id)
                    .orElse(movie));
}
```

`legacyMovieRepository.findById(id)` blocks the thread right inside `map`. It also uses the imperative transaction manager if a transaction is active, and does not automatically join the reactive transaction propagated through the Reactor Context.

Within a single business flow, choose one consistent access model:

| Component | Imperative | Reactive |
|---|---|---|
| Repository | Neo4jRepository | ReactiveNeo4jRepository |
| Template | Neo4jTemplate | ReactiveNeo4jTemplate |
| Client | Neo4jClient | ReactiveNeo4jClient |
| Result | Entity, Optional, List | Mono, Flux |
| Transaction manager | Neo4jTransactionManager | ReactiveNeo4jTransactionManager |

If an application still has a synchronous legacy component, place it behind a separate boundary and define coordination explicitly. Do not put it inside a reactive transaction expecting the two transaction managers to synchronize automatically.

## 10. Isolating Blocking APIs When They Cannot Be Replaced Yet

Occasionally an application must call an older library lacking an asynchronous API. You can isolate the blocking call with `Mono.fromCallable` and run it on `Schedulers.boundedElastic()`:

```java
public Mono<LegacyProfile> loadLegacyProfile(String userId) {
    return Mono.fromCallable(() -> legacyProfileClient.load(userId))
            .subscribeOn(Schedulers.boundedElastic());
}
```

`fromCallable` defers invocation until subscription; `boundedElastic` shifts the blocking work onto a scheduler intended for blocking tasks. This avoids blocking the event loop, though the underlying operation remains blocking and still consumes a thread.

Only use this pattern at legacy integration boundaries where no non-blocking option exists. Do not use it to wrap synchronous Neo4j repositories inside a reactive flow requiring a unified Neo4j transaction. Instead, switch to reactive repositories, template, or client.

Note: `Mono.just(legacyClient.load(id))` does not defer the call; `load(id)` executes eagerly when constructing the `Mono`. `Mono.fromCallable(...)` is what defers invocation until subscription.

## 11. Reactive Transactions Must Stay in the Same Publisher Chain

Spring's reactive transactions propagate via the Reactor Context rather than thread-locals as in traditional imperative transactions. Therefore, database operations that must share a transaction must remain in the Spring-managed publisher chain.

Example business operation publishing a movie and writing an audit log:

```java
@Service
public class MovieService {

    private final MovieRepository movieRepository;
    private final AuditRepository auditRepository;

    public MovieService(
            MovieRepository movieRepository,
            AuditRepository auditRepository) {
        this.movieRepository = movieRepository;
        this.auditRepository = auditRepository;
    }

    @Transactional
    public Mono<Movie> publish(String movieId) {
        return movieRepository.findById(movieId)
                .switchIfEmpty(Mono.error(
                        new IllegalArgumentException("Movie not found")))
                .flatMap(movie -> {
                    movie.publish();
                    return movieRepository.save(movie);
                })
                .flatMap(saved -> auditRepository
                        .recordChange(movieId, "PUBLISHED")
                        .thenReturn(saved));
    }
}
```

The method is annotated with `@Transactional` and returns `Mono<Movie>`. Spring's reactive transaction interceptor keeps the transaction open across the publisher lifecycle. If the audit step emits an error causing the transaction to roll back, the movie update in the same transaction is also reverted.

Do not write:

```java
@Transactional
public void publish(String movieId) {
    movieRepository.findById(movieId)
            .flatMap(movieRepository::save)
            .subscribe();
}
```

The `void` method returns before the publisher completes; the manual subscription is outside the reactive lifecycle managed by the interceptor. Nor should you call `subscribe()` mid-way through a transactional method expecting subsequent steps to reuse that transaction.

For transactions to work, the application needs `ReactiveNeo4jTransactionManager`. When configuring SDN without Spring Boot, reactive infrastructure can be set up via `AbstractReactiveNeo4jConfig` together with `@EnableReactiveNeo4jRepositories` and transaction management. With Spring Boot, verify actual beans and configuration for your version; do not assume an imperative `Neo4jTransactionManager` can substitute for the reactive manager.

If manually creating `ReactiveNeo4jClient` and the transaction manager, use the same `Driver` instance so the client participates in Spring-managed transactions.

## 12. Backpressure and Processing Large Lists

`Flux` supports backpressure: the subscriber can request the number of elements it is ready to handle. Keep data as a stream when callers can process elements incrementally:

```java
public Flux<MovieSummary> streamSummaries() {
    return movieRepository.findAll()
            .map(movie -> new MovieSummary(
                    movie.getId(),
                    movie.getTitle()));
}
```

Do not convert a large result set into a `List` just to reuse an operator:

```java
// Only use collectList when the entire result set is genuinely needed in memory.
public Mono<List<Movie>> loadAllMovies() {
    return movieRepository.findAll().collectList();
}
```

`collectList()` waits for the entire `Flux` to finish and holds every element in memory. For large graphs, paginate or batch, limit results in Cypher, and only collect into a list when the size is bounded.

Backpressure does not replace good query design. Select only needed properties, use appropriate indexes, avoid loading oversized entity graphs, and avoid writing unbounded queries when callers do not need all nodes.

## 13. Handling Empty and Error Cases via Reactive Signals

Reactive pipelines express three distinct states:

- Element present: the publisher emits data.
- No element: `Mono` completes without emitting data.
- Error occurred: the publisher emits an error signal.

Use `switchIfEmpty` to handle missing entities:

```java
public Mono<Movie> requireMovie(String id) {
    return movieRepository.findById(id)
            .switchIfEmpty(Mono.error(
                    new MovieNotFoundException(id)));
}
```

Use `onErrorMap` to translate errors at boundaries:

```java
public Mono<Movie> save(Movie movie) {
    return movieRepository.save(movie)
            .onErrorMap(
                    DataAccessException.class,
                    MoviePersistenceException::new);
}
```

Use `onErrorResume` when a genuine fallback exists:

```java
public Mono<MovieCard> loadCard(String id) {
    return movieRepository.findById(id)
            .map(this::toCard)
            .onErrorResume(
                    MovieNotAvailableException.class,
                    error -> Mono.empty());
}
```

Do not use a blanket `onErrorResume` to swallow all errors and return `Mono.empty()`. Doing so can turn connection failures, mapping errors, or data errors into "not found" outcomes and hide operational issues.

## 14. Testing Reactive Pipelines with StepVerifier

You do not need to call `block()` to test reactive results. Project Reactor provides `StepVerifier` to subscribe, request data, and assert emitted signals.

Example testing a service returning an entity:

```java
@Test
void publishReturnsSavedMovie() {
    StepVerifier.create(movieService.publish("movie-42"))
            .assertNext(movie -> {
                assertThat(movie.getId()).isEqualTo("movie-42");
                assertThat(movie.getStatus()).isEqualTo("PUBLISHED");
            })
            .verifyComplete();
}
```

Testing a not-found case:

```java
@Test
void publishFailsWhenMovieDoesNotExist() {
    StepVerifier.create(movieService.publish("missing"))
            .expectError(IllegalArgumentException.class)
            .verify();
}
```

Testing a publisher that emits no values:

```java
@Test
void deleteCompletesWithoutValue() {
    StepVerifier.create(movieService.delete("movie-42"))
            .verifyComplete();
}
```

For integration tests, use a real Neo4j instance or Testcontainers to verify the reactive driver, mapping, and transactions. Do not merely mock every repository and conclude reactive transactions work properly; transaction rollback must be verified against the database.

## 15. Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Calling `block()` in a WebFlux service/controller | Blocks the event loop, reduces concurrent capacity | Return `Mono` or `Flux` |
| Calling `subscribe()` inside a service | Detaches work from caller, hard to track errors and completion | Return the publisher to the caller |
| Using `Mono.just(blockingCall())` | Blocking call runs eagerly when creating the publisher | Use reactive APIs or isolate legacy calls with `fromCallable` |
| Calling a synchronous repository inside `map` | Blocks the thread and skips reactive transactions | Use reactive repository/template/client |
| Using `map` for a publisher-returning function | Produces nested publishers | Use `flatMap` or `flatMapMany` |
| Using `flatMap` when sequential write order is needed | Inner operations can run concurrently | Use `concatMap` or `then` |
| Using an imperative transaction manager for a reactive chain | Transaction context is not propagated properly | Configure `ReactiveNeo4jTransactionManager` |
| Placing `@Transactional` on a `void` method and subscribing manually | Interceptor does not manage inner publisher lifecycle | Return `Mono`/`Flux` from transactional methods |
| Calling `collectList()` on very large results | Increases memory usage and waits for the entire stream | Stream or process in batches |
| Swallowing all errors with `onErrorResume` | Loses distinction between business and infrastructure errors | Handle specific error types only |
| Testing with `block()` everywhere | Tests do not clearly verify reactive signals and backpressure | Use `StepVerifier` |

## 16. Checklist Before Deploying Reactive Code to Production

1. Do repositories extend `ReactiveNeo4jRepository` when the use case requires reactive access?
2. Do services return `Mono` or `Flux` instead of blocking to extract results?
3. Do WebFlux controllers return publishers for the framework to handle?
4. Are there any `block()`, `subscribe()`, `Future.get()`, or synchronous I/O calls inside the pipeline?
5. Do all Neo4j queries in the flow use reactive repositories, template, or client?
6. Are dependent steps using `flatMap`, `then`, or `concatMap` appropriately?
7. Is the reactive transaction manager configured when transactions are needed?
8. Do transactional methods return publishers and get invoked through Spring proxies?
9. Do large streams preserve backpressure and avoid unnecessary `collectList()` calls?
10. Are error and empty signals clearly distinguished?
11. Are flows tested with `StepVerifier` and transaction integration tests?

## 17. Self-Check

1. How do `Mono<T>` and `Flux<T>` differ?
2. Why might a reactive repository not execute a query immediately when its method is called?
3. How does `block()` affect the event loop?
4. Why does calling `subscribe()` manually inside a service make transactions and errors hard for callers to control?
5. When should you use `map`, `flatMap`, `flatMapMany`, `then`, and `concatMap`?
6. Why should you avoid calling an imperative `Neo4jRepository` inside a `ReactiveNeo4jRepository` pipeline?
7. Through what mechanism are reactive transactions propagated, and why must operations stay in the same publisher chain?
8. When is it appropriate to isolate a blocking API using `Mono.fromCallable` and `boundedElastic`?
9. What impact does `collectList()` have when a `Flux` contains many results?
10. How does `StepVerifier` help test reactive pipelines without calling `block()`?

Keeping all operations in a single reactive pipeline lets WebFlux manage subscriptions, lets SDN manage reactive transactions, and lets Reactor propagate data, errors, and completion signals across the entire flow. This helps applications avoid blocking the event loop, maintain proper business ordering, and leverage reactive Neo4j access consistently.

## References

- [Spring Data Neo4j — FAQ: reactive repositories and reactive transaction configuration](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j API — ReactiveNeo4jTemplate](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/ReactiveNeo4jTemplate.html)
- [Spring Data Neo4j API — ReactiveNeo4jClient](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveNeo4jClient.html)
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/)
- [Spring Framework — Reactive Transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-decl-explained.html)
