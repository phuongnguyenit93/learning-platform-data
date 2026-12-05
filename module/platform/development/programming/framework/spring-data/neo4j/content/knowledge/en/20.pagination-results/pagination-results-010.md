# Resource management when reading large or streaming results

A Neo4j query can return dozens of records or millions of records. If an application always uses `List<T>` and holds the entire result set in memory, heap usage grows with the number and size of mapped objects. When multiple requests run concurrently, loading too much data also increases response latency, occupied connections, and out-of-memory risk.

Spring Data Neo4j (SDN) provides multiple ways to read data according to your needs: `Page`, `Slice`, `List` with `Pageable`, `Stream`, `Flux`, and `Window` to scroll through chunks of results. Each option has a different cost and resource lifecycle. Choosing the right result type helps the application control how much data is loaded, how long cursors/transactions stay open, and how processing continues across large datasets.

## 1. Why can reading all results be resource-intensive?

Suppose an application needs to export the list of published movies. The repository has a method:

```java
List<Movie> findByStatus(String status);
```

When calling `findByStatus("PUBLISHED")`, SDN returns all results in a single collection. For small datasets, this is simple and convenient. For hundreds of thousands of movies, the application may have to hold hundreds of thousands of entities and mapped relationships in memory simultaneously.

Main costs include:

- **JVM heap:** every node, relationship, collection, and auxiliary object consumes memory.
- **Network:** many records and properties must be transferred from Neo4j to the application.
- **Object mapping:** SDN must convert records into entities or projections.
- **Connections and transactions:** cursor-based queries can hold resources until consumed or closed.
- **Resource contention:** many concurrent large queries can pressure the connection pool, database, and garbage collector.

Managing large results is not merely about reducing returned objects. You need to decide how to partition results, how long to hold resources, and how to process each chunk of data.

## 2. Choosing the right result type

SDN supports the following primary result types for reading multiple records:

| Return type | Data retrieval | Metadata | When to use |
|---|---|---|---|
| `List<T>` | Loads all results | No pagination info | Small result set with a clear bound |
| `Page<T>` | Loads one page by offset | Has total elements and page count; may require a count query | UI needs to display total page count |
| `Slice<T>` | Loads one slice of results, usually fetching one extra element to check for next page | Knows whether more data follows | UI only needs a Next button |
| `List<T>` + `Pageable` | Loads only the requested range | Does not build Page metadata and avoids the corresponding count query | Need a bounded chunk of results |
| `Stream<T>` | Reads sequentially via cursor or in batches depending on driver and consumption | No total page count | Single-pass sequential processing where stream can be closed |
| `Flux<T>` | Emits results as a reactive stream on downstream demand | No total page count | Application uses a reactive stack and needs backpressure |
| `Window<T>` | Fetches chunk by chunk and resumes with `ScrollPosition` | Has position to fetch the next chunk | Batch jobs or traversing large datasets window by window |

No single result type fits every case. For example, `Page` is convenient for UIs needing total pages, though count queries can be expensive. `Stream` enables sequential processing, though resource lifecycles must be managed. `Window` fits batch jobs that need to resume from a previous position.

## 3. Paginating with Pageable

Suppose a `Movie` entity has `code`, `title`, `releaseYear`, and `status`. The repository can declare queries by status:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {
    @Id
    private String code;

    private String title;
    private Integer releaseYear;
    private String status;

    protected Movie() {
    }
}
```

`code` is a stable, unique identifier assigned by the application. In Neo4j, protect this rule with a unique constraint:

```cypher
CREATE CONSTRAINT movie_code_unique IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.code IS UNIQUE;
```

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface MovieRepository extends Neo4jRepository<Movie, String> {
    // Choose a return type suited to the use case.
}
```

The `Page`, `Slice`, and `List` methods below are alternatives for the same query; Java does not allow declaring multiple methods differing only by return type. In an actual repository, choose one signature matching the use case.

### Page: when total element count is needed

Choose `Page<Movie>` if the UI needs to display total elements or total pages:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<Movie> findByStatus(String status, Pageable pageable);
```

Calling the repository:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
    0,
    50,
    Sort.by(
        Sort.Order.asc("releaseYear"),
        Sort.Order.asc("code")
    )
);

Page<Movie> page = movieRepository.findByStatus("PUBLISHED", pageable);

List<Movie> content = page.getContent();
long total = page.getTotalElements();
int totalPages = page.getTotalPages();
boolean hasNext = page.hasNext();
```

Page numbers start at `0`. `Page` provides the current page's content, total elements, and total pages. To compute the total, the infrastructure may execute an extra count query. With complex graph queries or large datasets, the count query can take significant time.

### Slice: when you only need to know if more data exists

If the UI only needs to know whether a next page exists, use `Slice<Movie>`:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

Slice<Movie> findByStatus(String status, Pageable pageable);
```

```java
Slice<Movie> slice = movieRepository.findByStatus("PUBLISHED", pageable);

List<Movie> content = slice.getContent();
boolean hasNext = slice.hasNext();
```

`Slice` does not need to know total elements. The infrastructure typically reads one extra element beyond page size to detect whether more data exists. This avoids running a count query just to render a Next button.

### List with Pageable: fetching a slice without metadata

If a service only needs a bounded batch of results, it can return `List<Movie>` with `Pageable`:

```java
import java.util.List;
import org.springframework.data.domain.Pageable;

List<Movie> findByStatus(String status, Pageable pageable);
```

The infrastructure fetches only the range requested by `Pageable`, without creating a `Page` object or running a corresponding count query. This fits a simple batch, though the application must track page numbers or offsets itself if it wants to continue fetching.

### Always sort deterministically

When paginating, specify an explicit order. If sorting only by `releaseYear`, multiple movies can share the same release year and their relative order is not uniquely defined. Moving from one page to the next can duplicate or skip data if ordering shifts.

Add a unique key as a secondary criterion, such as `code`:

```java
Sort sort = Sort.by(
    Sort.Order.asc("releaseYear"),
    Sort.Order.asc("code")
);
```

Deterministic ordering makes pagination more predictable. However, if data is added, deleted, or modified while users flip pages, results across calls can still shift. If you need to traverse large datasets under concurrent writes, consider keyset scrolling or an appropriate snapshot/checkpoint strategy.

## 4. Limiting results with Top, First, and Limit

If you only need a fixed maximum count, you can use `Top` or `First` in the method name:

```java
import java.util.List;
import java.util.Optional;

List<Movie> findTop20ByStatusOrderByReleaseYearDescCodeAsc(String status);

Optional<Movie> findFirstByStatusOrderByReleaseYearDescCodeAsc(String status);
```

In Spring Data versions supporting `Limit`, you can pass a dynamic limit:

```java
import org.springframework.data.domain.Limit;

List<Movie> findByStatus(String status, Limit limit);
```

Example:

```java
List<Movie> newest = movieRepository.findByStatus(
    "PUBLISHED",
    Limit.of(20)
);
```

`Top`/`First` fits when the limit is a fixed part of business logic; `Limit` fits when the count varies per call. Do not combine `Pageable` with `Sort` or `Limit` on the same method because `Pageable` already carries sorting and limit info. Exact support depends on your Spring Data Neo4j/Spring Data Commons version.

## 5. Scrolling with Window

Offset pagination is intuitive, but as pages go deeper, the database may have to skip many results before returning the requested chunk. Spring Data supports scrolling to iterate `Window<T>` chunks and use `ScrollPosition` to fetch the next chunk.

The repository declares a method returning a window of at most 100 movies:

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

Window<Movie> findFirst100ByStatusAndReleaseYearIsNotNullOrderByReleaseYearAscCodeAsc(
    String status,
    ScrollPosition position
);
```

Use `WindowIterator` to iterate sequentially:

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.support.WindowIterator;

WindowIterator<Movie> movies = WindowIterator
    .of(position -> movieRepository
        .findFirst100ByStatusAndReleaseYearIsNotNullOrderByReleaseYearAscCodeAsc(
            "PUBLISHED",
            position
        ))
    .startingAt(ScrollPosition.keyset());

while (movies.hasNext()) {
    Movie movie = movies.next();
    process(movie); // Process one movie in the current batch.
}
```

`WindowIterator` calls the repository automatically to fetch the next window when needed. Each window holds only one batch of results, so the application does not need to keep the entire movie set in memory.

### Offset scrolling

Offset scrolling uses numeric positions, similar to traditional pagination. Example:

```java
import org.springframework.data.domain.OffsetScrollPosition;
import org.springframework.data.domain.Window;

Window<Movie> findFirst100ByStatusOrderByCodeAsc(
    String status,
    OffsetScrollPosition position
);
```

Offset scrolling reduces the data transferred to the application per call, though the database may still have to materialize many results and skip those before the offset. When offsets grow very large, this cost increases.

### Keyset scrolling

Keyset scrolling records the sort field values of the last element in the current window. When fetching the next window, the query predicate extends to start after that key tuple. This avoids skipping a huge offset.

Key points for keyset scrolling:

- Properties used for sorting must be non-null. Null values can make comparison predicates indeterminate and cause skipped results.
- Create appropriate indexes for filter conditions and sort fields.
- Sort fields must be returned and mapped on the entity or projection so Spring Data can determine the resume position.
- Spring Data appends the primary key to the keyset to distinguish results with equal sort values.
- Use a deterministic order and avoid mutating sort fields while the job is running.

In the example above, `releaseYear` and `code` must be populated for every movie in the result set. If `releaseYear` can be null, choose a non-null field instead or normalize the data before using keyset scrolling.

## 6. Sequential reading with Stream

`Stream<T>` is suitable when results need to be processed one by one in a single pass, such as exporting data, computing aggregates, or forwarding records to another system. SDN can use cursor/driver streaming instead of building a `List` containing all results.

Repository:

```java
import java.util.stream.Stream;

Stream<Movie> findByStatus(String status);
```

Consuming the stream in a service:

```java
import java.util.stream.Stream;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MovieExportService {
    private final MovieRepository movieRepository;

    public MovieExportService(MovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    @Transactional(readOnly = true)
    public void exportPublishedMovies() {
        try (Stream<Movie> movies =
                 movieRepository.findByStatus("PUBLISHED")) {
            movies.forEach(this::writeRecord);
        }
    }

    private void writeRecord(Movie movie) {
        // Write each record to the export destination.
    }
}
```

Two mandatory rules:

1. **Close the stream:** a stream can hold open driver cursors and resources. Use `try-with-resources` to close it even if processing throws an exception.
2. **Consume inside an appropriate transaction:** keep the stream within a `@Transactional(readOnly = true)` service boundary so reading occurs within the same transaction. Never return a stream out of a service for a controller or another task to consume after the transaction has ended.

Do not hold a stream open while waiting on user input, making slow external service calls, or performing unrelated work. An open stream can hold transactions and connections longer than necessary. For long-running work, splitting into `Window`s or batches allows releasing resources between iterations.

Do not call `parallel()` on a repository-backed stream without thoroughly understanding cursor, transaction, and thread-bound context constraints. Consume sequentially inside the transaction; if parallel processing is needed, hand bounded batches off to a concurrency-limited processor after closing/releasing the corresponding read phase.

## 7. Reactive streaming with Flux

If the application uses a reactive stack, the repository can extend `ReactiveNeo4jRepository` and return `Flux<T>`:

```java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;
import reactor.core.publisher.Flux;

public interface ReactiveMovieRepository
        extends ReactiveNeo4jRepository<Movie, String> {

    Flux<Movie> findByStatus(String status);
}
```

`Flux` is a publisher emitting zero, one, or many results. Query execution and consumption occur when the publisher is subscribed to. Reactive Streams supports backpressure: downstream controls how many elements it requests, regulating pace between the data source and consumer.

Example processing batches of 200 movies, sequentially calling a reactive writer:

```java
import java.util.List;

import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveMovieExportService {
    private final ReactiveMovieRepository repository;
    private final MovieBatchWriter batchWriter;

    public ReactiveMovieExportService(
            ReactiveMovieRepository repository,
            MovieBatchWriter batchWriter) {
        this.repository = repository;
        this.batchWriter = batchWriter;
    }

    public Mono<Void> exportPublishedMovies() {
        return repository.findByStatus("PUBLISHED")
            .buffer(200)
            .concatMap(batchWriter::write)
            .then();
    }
}
```

In this example, `MovieBatchWriter.write(List<Movie>)` returns `Mono<Void>`; the interface can be declared as:

```java
import java.util.List;
import reactor.core.publisher.Mono;

public interface MovieBatchWriter {
    Mono<Void> write(List<Movie> batch);
}
```

`buffer(200)` holds at most a batch of 200 elements before forwarding; `concatMap` processes batches sequentially and moves to the next batch only after the current batch finishes. This bounds the number of objects buffered per batch.

Do not call `collectList()` on a potentially huge stream if the goal is saving memory, since that gathers all results into a single `List`. Avoid calling `subscribe()` arbitrarily inside services; return the publisher to WebFlux or an application-boundary component so it manages subscription, errors, and lifecycle.

Reactive repositories and imperative repositories use different infrastructure. Use `ReactiveNeo4jRepository`, `ReactiveNeo4jClient`, and the reactive transaction manager in reactive flows; do not simply change an imperative repository's return type from `List` to `Flux`.

If multiple Neo4j operations in the same pipeline require one transaction, use the reactive transaction manager and keep operations within the same Reactor chain so the transaction context propagates. Avoid calling `block()` or detaching publishers from the chain in WebFlux. For large jobs, consider per-batch transactions to avoid holding a single transaction and connection open for the entire job.

## 8. Neo4jClient: imperative and reactive

`Neo4jClient` is a lower-level query access layer suited when you need to write custom Cypher and map records manually. The two variants behave differently:

- Imperative `Neo4jClient`: `.fetch().all()` executes the query and returns a collection; thus it can still load all results into memory.
- `ReactiveNeo4jClient`: `.fetch().all()` returns a `Flux`; the query executes only when subscribed and results can be consumed on demand.

Reactive client example:

```java
import java.util.Map;

import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import reactor.core.publisher.Flux;

public class MovieQueryService {
    private final ReactiveNeo4jClient client;

    public MovieQueryService(ReactiveNeo4jClient client) {
        this.client = client;
    }

    public Flux<Map<String, Object>> findPublishedRows() {
        return client.query("""
                MATCH (m:Movie {status: $status})
                RETURN m.code AS code,
                       m.title AS title,
                       m.releaseYear AS releaseYear
                ORDER BY m.releaseYear, m.code
                """)
            .bind("PUBLISHED").to("status")
            .fetch()
            .all();
    }
}
```

The query returns only the needed fields instead of full nodes and neighboring graphs. This reduces payload size and mapping overhead. A reactive client publisher should only be subscribed to once per query lifecycle; if results are needed multiple times, create a new query/publisher appropriately.

## 9. Managing transactions, connections, and batches

Streaming read approaches typically hold resources longer than a query returning a materialized `List`. When designing large read jobs, consider:

1. **Bound processing time per chunk:** read a batch, process it, write a checkpoint or output, then continue.
2. **Do not hold connections while waiting:** avoid calling slow network services or waiting on interactive operations while a cursor is open.
3. **Limit concurrency:** many concurrent streams or Flux pipelines can exhaust the connection pool and overload Neo4j.
4. **Choose batch size from real measurements:** larger batches reduce round trips but increase heap; smaller batches lower memory but increase round trips.
5. **Separate reading and processing when needed:** if per-record processing is slow, read a small window, close the read, and process the batch separately.
6. **Scope transactions properly:** use read-only transactions for read-only flows; if each batch writes, consider per-batch transactions instead of one long-running transaction for the entire job.

No single batch size is optimal for every application. Measure query latency, heap usage, active connections, and per-batch processing time in a production-like environment.

## 10. Optimizing queries before increasing batch size

Pagination does not make an unselective graph query cheap. Before increasing page size or batch size, inspect the query:

- Filter on selective properties with appropriate indexes, such as `status` or `code`.
- Return only necessary properties; use projections when full entities are not required.
- Avoid loading deep relationships or unused branches.
- Sort by a deterministic set of fields that can leverage indexes.
- Use `EXPLAIN` to inspect the plan and `PROFILE` to measure operators, intermediate rows, and DB hits.
- For keyset scrolling, create indexes aligned with filter/sort fields and inspect the query plan.

Example creating an index for status and release year filters:

```cypher
CREATE INDEX movie_status_release_year_code IF NOT EXISTS
FOR (m:Movie) ON (m.status, m.releaseYear, m.code);
```

This index is only a starting point. Inspect execution plans on real data; an index does not guarantee every query will use it or every sort order will be served optimally.

## 11. Choosing a strategy by scenario

| Scenario | Suitable choice | Reason |
|---|---|---|
| List page needing total page count | `Page<T>` | Provides `totalElements` and `totalPages` |
| List page needing only a next button | `Slice<T>` | Avoids count query just to know if more data exists |
| Bounded batch without metadata | `List<T>` + `Pageable` | Fetches only the range to process |
| Sequential export with fast consumer | `Stream<T>` inside transaction and try-with-resources | Avoids collecting all results into a List |
| WebFlux or reactive pipeline | `Flux<T>` with backpressure | Regulates demand between source and consumer |
| Job scanning millions of records needing checkpoints | `Window<T>` with keyset scrolling | Splits into chunks and resumes from last keys |
| Custom query returning only a few columns | Projection or reactive `Neo4jClient` | Reduces payload and mapping cost |

For long-running tasks, keyset scrolling window by window is usually easier to batch, checkpoint, and retry than a stream holding a cursor open continuously. For UIs, `Page` or `Slice` is usually easier to integrate. For reactive pipelines, use `Flux` end-to-end rather than bridging back and forth between reactive and imperative code.

## 12. Common mistakes

| Symptom | Possible cause | Fix |
|---|---|---|
| JVM heap spikes during export | Using `List` or `collectList()` for all results | Use `Stream`, `Flux`, or `Window` incrementally |
| Connections held open too long | Stream not closed or consumer too slow | Use try-with-resources; shorten work while cursor is open |
| Deep page queries get slower | Large offsets must skip many results | Consider keyset scrolling with deterministic ordering and proper indexes |
| Count query slows down page response | `Page` requires total element count | Use `Slice` if total page count is not needed |
| Records duplicated or skipped across pages | Non-deterministic sorting or data changed during traversal | Add a unique secondary key and choose a snapshot/checkpoint strategy |
| Keyset scrolling misses data | Sort fields contain nulls or are not returned | Use non-null fields and ensure sort fields are mapped |
| Reactive pipeline retains too many objects | Using `collectList`, unbounded `flatMap` concurrency, or oversized buffers | Use backpressure, bounded batches, and `concatMap` for sequentiality |
| Reactive query does not execute | Publisher never subscribed | Return publisher to consumer or subscribe at application boundary |
| Transaction closes before stream finishes reading | Stream returned outside service transaction | Consume stream inside the transactional service method |

## 13. Process for implementing large data reads

1. Estimate record count, entity size, and number of relationships to map.
2. Determine whether the UI needs total count metadata or only whether more results follow.
3. Choose `Page`, `Slice`, `List + Pageable`, `Stream`, `Flux`, or `Window` based on consumption pattern.
4. Enforce deterministic ordering; for keyset, ensure sort fields are non-null and indexed.
5. Limit loaded properties and relationships via projections whenever possible.
6. Scope transactions, close streams, and bound concurrency properly.
7. Choose page/window/batch sizes based on measured metrics.
8. Monitor heap, connection pool, query latency, and `PROFILE` plans.
9. Test mid-stream consumer failures, concurrent data changes, and job resumption from checkpoints.

## 14. Self-check

1. Why can `List<Movie>` pressure the heap when a query returns hundreds of thousands of nodes?
2. What is the difference between `Page` and `Slice`? When does a count query run?
3. Why might `List<Movie>` with `Pageable` fit an internal batch better than `Page<Movie>`?
4. Why must `Stream<T>` be closed using try-with-resources?
5. Why should a stream be consumed inside a transaction rather than returned out of a service?
6. How does reactive `Flux` regulate data flow via backpressure?
7. Why can `collectList()` negate the memory-management benefits of reactive streaming?
8. What is the difference between offset scrolling and keyset scrolling?
9. What conditions must be guaranteed for keyset properties?
10. When should you use batched `Window`s instead of keeping a stream open for an entire job?

## References

- [Spring Data Neo4j — Paging, Iterating Large Results, Sorting & Limiting](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html)
- [Spring Data Neo4j — Scrolling](https://docs.spring.io/spring-data/neo4j/reference/repositories/scrolling.html)
- [Spring Data Neo4j — Repository Query Return Types](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-return-types-reference.html)
- [Spring Data Neo4j — Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
