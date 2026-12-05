# Post-Conversion Callbacks and Version Support Scope

When Spring Data Neo4j (SDN) reads a record from Neo4j and maps it into a Java entity, an application sometimes needs to finalize the object after mapping finishes. For example, a `Movie` may need to compute the number of actors from a loaded relationship list, or generate a display-only value without storing it in the graph.

SDN provides `AfterConvertCallback<T>` for this extension point. The callback is invoked after the record has been converted into an entity and its associations have been processed. This API has been stable since SDN 6.3.0; there is no separate reactive interface, yet the same callback can be used in both imperative and reactive flows.

It is important to distinguish the post-conversion callback from pre-write callbacks, post-save application events, and the Neo4j-OGM lifecycle API in older versions. They run at different times and do not replace one another.

## 1. Entity conversion lifecycle

When a repository or template reads data, SDN fetches records from Neo4j, instantiates the entity, maps properties, and processes the relationships provided by the query result. Once the entity has been fully hydrated from that result, `AfterConvertCallback` can modify the instance and return the object to be used onward in the application.

```mermaid
flowchart TD
    A["Repository / Neo4jTemplate reads data"] --> B["Neo4j returns record"]
    B --> C["SDN instantiates Java entity"]
    C --> D["Map properties"]
    D --> E["Map associations returned by query"]
    E --> F["AfterConvertCallback"]
    F --> G["Entity returned to caller"]
```

This callback runs after the conversion step. It is not a pre-save hook, nor does it mean the entity was just written to the database. A read query can trigger the callback even when no write operation occurs.

For example, a query loads a `Movie` along with its list of related `Actor` entities. The callback can compute `castSize` from the mapped actor list. This value serves a response or in-memory logic; if you do not want it stored as a Neo4j property, mark the field with `@Transient`.

Note: "all associations processed" means that the associations belonging to the graph converted by SDN for that result have been processed. It does not guarantee that the entire graph reachable from the root node is loaded. Data scope depends on the query and how SDN builds the entity graph.

## 2. The AfterConvertCallback contract

The interface resides in the package:

```java
org.springframework.data.neo4j.core.mapping.callback.AfterConvertCallback
```

Callback signature:

```java
import org.neo4j.driver.types.MapAccessor;
import org.springframework.data.mapping.callback.EntityCallback;
import org.springframework.data.neo4j.core.mapping.Neo4jPersistentEntity;

public interface AfterConvertCallback<T> extends EntityCallback<T> {

    T onAfterConvert(
            T instance,
            Neo4jPersistentEntity<T> entity,
            MapAccessor source);
}
```

The three parameters serve different roles:

| Parameter | Content | When to use |
|---|---|---|
| `instance` | Entity just hydrated by SDN | Primary parameter for computing or finalizing the object |
| `entity` | Metadata describing the persistent entity | When mapping metadata or entity type details are needed |
| `source` | Source record via Neo4j Driver `MapAccessor` | When reading raw values from the record used for mapping |

The method returns `T`. The callback can modify a mutable instance and return it, or create a new instance if the domain model is immutable. The returned object is passed onward in the mapping flow.

`source` is neither a repository nor an API for querying the database. It is the source data already used for the current conversion. Only read from `source` when truly necessary; most callbacks only need the mapped entity.

## 3. Registering the callback as a Spring bean

Example `Movie` domain model with a list of actors and an in-memory computed field:

```java
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Movie")
public class Movie {

    @Id
    private String id;

    private String title;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.INCOMING)
    private List<Actor> actors;

    @Transient
    private int castSize;

    public List<Actor> getActors() {
        return actors;
    }

    public int getCastSize() {
        return castSize;
    }

    public void setCastSize(int castSize) {
        this.castSize = castSize;
    }
}
```

Registering the callback in configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.mapping.callback.AfterConvertCallback;

@Configuration(proxyBeanMethods = false)
class MovieCallbackConfiguration {

    @Bean
    AfterConvertCallback<Movie> calculateCastSize() {
        return (movie, persistentEntity, source) -> {
            int count = movie.getActors() == null
                    ? 0
                    : movie.getActors().size();

            movie.setCastSize(count);
            return movie;
        };
    }
}
```

No separate enabling annotation is required for `AfterConvertCallback`; SDN detects callbacks registered in the Spring application context. The callback applies only to the entity type matching the generic type `Movie`.

When the application reads a movie via the repository:

```java
Optional<Movie> result = movieRepository.findById(movieId);

result.ifPresent(movie -> {
    System.out.println(movie.getCastSize());
});
```

If the query returns a graph with two actors and SDN maps that association, `castSize` will have the value `2`. If the query returns no association or there are no actors, the example logic returns `0`.

## 4. A callback can return a new instance

Mutating the input object directly is not mandatory. For immutable entities, create a new instance preserving the hydrated values and adding the computed result:

```java
@Bean
AfterConvertCallback<Movie> immutableMovieCallback() {
    return (movie, persistentEntity, source) ->
            new Movie(
                    movie.getId(),
                    movie.getTitle(),
                    movie.getActors(),
                    movie.getActors() == null ? 0 : movie.getActors().size());
}
```

The example assumes `Movie` has an immutable constructor accepting those values. When using immutable entities, ensure the new instance preserves all necessary properties and remains of type `T`.

Do not return `null`. The callback must return the domain object that continues through the read flow.

## 5. When should AfterConvertCallback be used?

The post-conversion callback is suitable for work that depends on already-hydrated data:

- Computing counts or aggregate values from loaded associations.
- Creating an in-memory display property marked `@Transient`.
- Normalizing a derived value so all callers reading the entity receive consistent results.
- Finalizing an object after SDN has assembled all parts of the entity graph in the query result.

Another example: an application wants to build `displayName` from `firstName` and `lastName`. You can compute this value after the entity is hydrated and store it in a transient field, instead of repeating string concatenation across multiple controllers.

Do not use the callback to:

- Execute additional Neo4j queries per entity. That easily creates N+1 queries and prolongs mapping time.
- Make HTTP calls, send emails, write files, or perform blocking I/O.
- Send messages or trigger external side effects while merely reading an entity.
- Replace business validation that should return clear errors at the service boundary.
- Update the graph expecting the callback to persist those changes automatically.

`AfterConvertCallback` is invoked during mapping. Keep processing short, deterministic, and side-effect-free so entity reads remain predictable.

## 6. Are changes inside the callback saved to Neo4j automatically?

No. The callback modifies the instance in memory and returns it to the caller. This does not automatically trigger a `save` or `UPDATE` statement in Neo4j.

If the callback mutates a persistent property, the entity in memory now differs from the data just read. If the caller later saves the entity, that change may be written to the database as part of the subsequent save operation. This can easily cause unintended updates.

For read-only computed data:

1. Mark the field with `@Transient`.
2. Compute only from data already present on the entity.
3. Do not call `save` inside the callback.
4. Test to ensure the value does not appear as a property in Neo4j.

If the goal is to modify an entity before writing, choose a before-bind callback instead of a post-conversion callback.

## 7. Distinguishing AfterConvertCallback and BeforeBindCallback

The two callbacks run at two distinct points:

| Criterion | `AfterConvertCallback` | `BeforeBindCallback` |
|---|---|---|
| Timing | After the record is converted into an entity | Before the entity is bound into write data |
| Processing direction | Read and finalize the entity in memory | Prepare or modify the entity before saving |
| Primary data | Hydrated entity, metadata, and source record | Entity about to be persisted |
| Reactive variant | No separate reactive interface | Has `ReactiveBeforeBindCallback` |
| Example | Compute `castSize` from the loaded actor list | Normalize names or populate values before saving |

Pre-write callback example:

```java
@Bean
BeforeBindCallback<Movie> normalizeMovieTitle() {
    return movie -> {
        movie.setTitle(movie.getTitle().trim());
        return movie;
    };
}
```

If reactive persistence support is needed, use `ReactiveBeforeBindCallback<T>` for the reactive flow. Do not invent a `ReactiveAfterConvertCallback` interface: SDN does not provide one.

## 8. Do not confuse EntityCallback with Spring application events

SDN involves two different mechanisms:

- **Entity callbacks** are synchronous hooks at checkpoints in the mapping or persistence process. The callback returns the entity to be processed onward.
- **Spring application events** broadcast notifications to listeners in the application context. Listeners can be configured to run asynchronously.

For modifying an entity before persistence, use an entity callback. For notifying about an event in the application, an application event may be more suitable. However, asynchronous listeners are unsuitable if business rules require side effects to stay strictly within the same transaction.

If you need to publish domain events tied to aggregate changes transactionally, consider the `DomainEvents` mechanism on the aggregate root. Do not use `AfterConvertCallback` as a "post-save success" event: it is invoked after reading and converting an entity.

## 9. Support in reactive and imperative flows

`AfterConvertCallback<T>` has a synchronous method returning `T`; it does not return `Mono<T>` or `Flux<T>`. Nevertheless, SDN's API documentation states that this callback is safe to use for both imperative and reactive workloads.

Example reading via a reactive repository:

```java
public Mono<Movie> findMovie(String movieId) {
    return reactiveMovieRepository.findById(movieId);
}
```

When SDN hydrates a `Movie` for this reactive result, `AfterConvertCallback<Movie>` is still applied. You do not need to register an additional reactive callback.

This does not turn the callback body into an asynchronous task. Code inside the callback still executes synchronously at the conversion checkpoint. Therefore:

- Do not call `block()` or wait on a `Future` inside the callback.
- Do not invoke a reactive query and discard the publisher.
- Do not perform blocking I/O or long-running work.
- If you need data from another asynchronous source, chain that operation in the service using `flatMap` after the repository emits the entity.

## 10. Support scope by SDN version

API names and packages changed significantly between native SDN and Neo4j-OGM-based SDN. Check the actual `spring-data-neo4j` version before copying examples.

| Version | Post-conversion callback scope |
|---|---|
| SDN 5.x based on Neo4j-OGM | Uses the Neo4j-OGM lifecycle API, e.g., `@PostLoad` and `PRE_SAVE`/`POST_SAVE` events. This is a legacy API with different packages and mechanisms than native SDN. |
| SDN 6.0 to 6.2 | Has `BeforeBindCallback` and `ReactiveBeforeBindCallback`; the callback package did not yet include `AfterConvertCallback`. |
| SDN 6.3 and later | `AfterConvertCallback<T>` and SDN's `@PostLoad` annotation were introduced and marked stable as of 6.3.0. |
| SDN 7.x and 8.x | Continues to provide `AfterConvertCallback<T>`; the current API does not have `ReactiveAfterConvertCallback`. |

In SDN 6.3+, import the right packages:

```java
import org.springframework.data.neo4j.core.mapping.callback.AfterConvertCallback;
import org.springframework.data.neo4j.core.schema.PostLoad;
```

Do not confuse `org.springframework.data.neo4j.core.schema.PostLoad` with Neo4j-OGM's `@PostLoad` annotation in SDN 5.x applications. Having the same name does not mean the same implementation or the same lifecycle.

If a project uses SDN 6.0–6.2 and needs post-load behavior, you cannot simply add the `AfterConvertCallback` import. Upgrade to a version that includes this API within a compatible Spring Data release train, or design entity finalization in the service after the repository returns the result. Avoid calling internal mapping context APIs to simulate callbacks manually.

## 11. Choosing between AfterConvertCallback and @PostLoad

Since SDN 6.3.0, the `@PostLoad` annotation has also been available in the `org.springframework.data.neo4j.core.schema` package. The annotation marks an entity method to run when the object is loaded and fully hydrated.

Example:

```java
@Node("Movie")
public class Movie {

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.INCOMING)
    private List<Actor> actors;

    @Transient
    private int castSize;

    @PostLoad
    void calculateCastSize() {
        castSize = actors == null ? 0 : actors.size();
    }
}
```

The two approaches share a similar goal but differ in organization:

| Criterion | `AfterConvertCallback` | `@PostLoad` |
|---|---|---|
| Logic location | Spring bean outside the entity | Method inside the entity |
| Best suited for | Shared logic or needing Spring dependencies/configuration | Simple logic tightly coupled to the entity itself |
| Metadata/record parameters | Receives `Neo4jPersistentEntity` and `MapAccessor` | Method does not receive those callback parameters |
| Domain organization | Keeps the entity less dependent on infrastructure | Entity is aware of the SDN annotation |
| Minimum version | 6.3.0 | 6.3.0 |

You do not need to use both to perform the same calculation. Choose a single place to avoid running logic twice or producing hard-to-explain results.

## 12. Callback scope when using custom queries

Callbacks are tied to SDN's process of converting records into entities. If a repository or template returns an entity mapped by SDN, the callback can participate in that process.

If an application uses `Neo4jClient` or the Neo4j Java Driver to fetch a `Record` and then writes a custom mapper to build a DTO or Java object, do not expect `AfterConvertCallback` to run automatically. In this case, mapping is controlled by application code.

Example:

```java
public record MovieCard(String title, long reviewCount) {
}

public Mono<MovieCard> findMovieCard(String movieId) {
    return reactiveNeo4jClient.query("""
            MATCH (m:Movie {id: $id})
            OPTIONAL MATCH (m)<-[:REVIEWS]-(r:Review)
            RETURN m.title AS title, count(r) AS reviewCount
            """)
            .bind(movieId).to("id")
            .fetchAs(MovieCard.class)
            .mappedBy((typeSystem, record) -> new MovieCard(
                    record.get("title").asString(),
                    record.get("reviewCount").asLong()))
            .one();
}
```

`MovieCard` is constructed by a custom mapper. If post-processing is needed for this DTO type, perform it directly in the mapper or in the subsequent reactive service rather than relying on an SDN entity callback.

## 13. Testing the callback

Test callbacks using integration tests with a real Neo4j instance or Testcontainers. A test should verify both conditions:

1. The callback is invoked when the entity is hydrated.
2. The computed transient field is not written as a property in the graph.

Example testing via an imperative repository:

```java
@DataNeo4jTest
class MovieAfterConvertCallbackTest {

    @Autowired
    MovieRepository movieRepository;

    @Test
    void calculatesCastSizeAfterMovieWasHydrated() {
        Movie loaded = movieRepository.findById("movie-42")
                .orElseThrow();

        assertThat(loaded.getCastSize()).isEqualTo(2);
    }
}
```

The test assumes fixture data has two linked actors and the query returns that association. You can verify graph properties separately with `Neo4jClient` to ensure `castSize` is not persisted.

With a reactive repository, use `StepVerifier` to verify the callback runs in the reactive flow:

```java
StepVerifier.create(reactiveMovieRepository.findById("movie-42"))
        .assertNext(movie ->
                assertThat(movie.getCastSize()).isEqualTo(2))
        .verifyComplete();
```

In addition, check that:

- Entities without associations are still handled properly.
- The callback performs no extra queries or I/O.
- Immutable entities return the proper new instance.
- The callback applies only to the expected domain type.
- If multiple callbacks exist, ordering is explicitly declared and tested using Spring Data's ordering mechanism.
- Queries manually mapping DTOs via `Neo4jClient` are not mistakenly assumed to have executed entity callbacks.

## 14. Common errors

| Error | Consequence | Resolution |
|---|---|---|
| Thinking the callback runs after save | Attaching side effects at the wrong moment | Remember the callback runs after conversion on read |
| Using the callback to write additional data | Can cause N+1 queries and side effects during reads | Use a service or appropriate business mechanism |
| Expecting the callback to persist changes automatically | Database does not change just because the callback mutates an object | Call save explicitly in the business flow if truly needed |
| Not marking derived field as `@Transient` | Field may be mapped as a persistent property | Use `@Transient` for in-memory-only data |
| Looking for `ReactiveAfterConvertCallback` | Fails to compile because SDN does not provide this interface | Use `AfterConvertCallback` for both imperative and reactive |
| Using a before-bind callback for post-read processing | Logic runs on save, not on load | Choose `AfterConvertCallback` or `@PostLoad` |
| Using OGM `@PostLoad` in native SDN | Wrong package or wrong lifecycle mechanism | Use the SDN annotation from 6.3.0 if appropriate |
| Copying API into SDN 6.0–6.2 | Class or method not found | Check version and perform a controlled upgrade |
| Calling HTTP or `block()` inside callback | Increases latency, blocks reactive threads | Keep callbacks short, chain I/O in the service |
| Assuming all relationships were loaded | Calculations rely on graph parts absent from the result | Verify the query returns all required associations |
| Expecting callbacks to run when manually mapping DTOs via Driver | Callback is not triggered | Post-process in the mapper or service |

## 15. Implementation checklist

1. Does the use case require processing after the entity is hydrated or before the entity is saved?
2. Is the SDN version 6.3.0 or newer?
3. Is the logic better suited to an `AfterConvertCallback` bean or a `@PostLoad` method on the entity?
4. Does the query return the associations required by the callback?
5. Is the computed value transient, or must it be persisted in an explicit save flow?
6. Is the callback short, deterministic, and free of I/O?
7. Does the application use reactive access, and does the callback avoid blocking?
8. Does the read path go through SDN entity mapping or manually map records via Driver/client?
9. Are there integration tests for hydrated entities and for empty association cases?
10. Do package imports match the SDN version without confusing Neo4j-OGM APIs?

## 16. Self-check

1. At which stage of reading an entity is `AfterConvertCallback` invoked?
2. Why does the callback only see associations belonging to the graph converted for the query result?
3. What roles do the three parameters `instance`, `entity`, and `source` serve?
4. Can a callback return a new instance in the case of immutable entities?
5. Why are changes made in the callback not automatically written back to Neo4j?
6. When should `BeforeBindCallback` be chosen instead of `AfterConvertCallback`?
7. Why does SDN not need a separate `ReactiveAfterConvertCallback`?
8. What is the minimum version supporting `AfterConvertCallback` and SDN's `@PostLoad`?
9. What is the difference between Neo4j-OGM's lifecycle API and native SDN callbacks?
10. Why should callbacks not be expected to run when the application manually maps records to DTOs with `Neo4jClient`?

By understanding the timing and support scope of post-conversion callbacks, learners can finalize entities after SDN hydrates the graph, keep derived data outside the persistence model, and choose the right API based on version, imperative/reactive access type, and business goals.

## References

- [Spring Data Neo4j API — AfterConvertCallback](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/AfterConvertCallback.html)
- [Spring Data Neo4j API — PostLoad](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/schema/PostLoad.html)
- [Spring Data Neo4j — FAQ: auditing and entity callbacks](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j 6.2.7 API — callback package](https://docs.spring.io/spring-data/neo4j/docs/6.2.7/api/org/springframework/data/neo4j/core/mapping/callback/package-summary.html)
- [Spring Data Neo4j 7.5 API — callback package](https://docs.spring.io/spring-data/neo4j/reference/7.5/api/java/org/springframework/data/neo4j/core/mapping/callback/package-summary.html)
- [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html)
