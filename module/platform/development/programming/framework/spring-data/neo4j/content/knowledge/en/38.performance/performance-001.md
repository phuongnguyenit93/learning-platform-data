# Measuring Query Time, Record Count, Payload Size, and Round Trips

Evaluating Neo4j access performance requires looking at multiple metrics together. Client-side duration tells you how long the user has to wait; `ResultSummary` shows how long the server took to make results available and consume them; record count shows how much data the application actually reads; payload size shows how much data must be mapped or forwarded; and the number of communication round trips helps detect when a use case is split into too many queries or fetched in many batches. No single metric represents the entire cost.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer via node entities, relationships, repositories, and Cypher. We use `Person`, `Movie`, and `ACTED_IN` to measure time with the Java Driver, read `ResultSummary`, count records while consuming a cursor, estimate payload size, analyze `PROFILE` and the query log, and reduce query round trips through proper query design.

## 1. Four Layers to Measure

A database access typically passes through multiple layers:

```mermaid
flowchart TD
    A[HTTP request or service call] --> B[Spring Data Neo4j]
    B --> C[Neo4j Java Driver]
    C --> D[Bolt protocol / network]
    D --> E[Neo4j server]
    E --> F[Cypher planner and runtime]
    F --> G[Records and ResultSummary]
    G --> D
    D --> C
    C --> B
    B --> A
```

| Layer | What to Measure | Suggested Metrics |
|---|---|---|
| Application | Total use-case duration, time to first record, mapping/serialization time | Client elapsed time, p50/p95/p99 |
| Driver | Time until server reports results available, time until server finishes consuming result, number of records read | `resultAvailableAfter`, `resultConsumedAfter`, record count |
| Neo4j server | Planning, CPU, lock wait, memory, page cache, DB hits | Query log, `PROFILE`, query counters |
| Network/protocol | Transferred bytes, fetch/round-trip count, number of queries in a use case | Network telemetry, driver/protocol tracing, query count |

Do not sum these metrics mechanically. For example, client elapsed time includes overlapping components; `resultConsumedAfter` is when the server finishes providing the result, not when the HTTP response finishes.

## 2. Distinguishing Timing Milestones

When measuring a query, distinguish at least four milestones:

- **Client elapsed:** time from when the application starts the operation until it finishes reading the results and completes related work.
- **Time to first record:** time from invoking the query until the application receives the first record.
- **`resultAvailableAfter`:** time the server needs to make the results available for the client to consume.
- **`resultConsumedAfter`:** time the server needs to consume the entire query result.

`ResultSummary` provides the two server milestones `resultAvailableAfter(...)` and `resultConsumedAfter(...)`. They are only available after the result has been completely consumed. These are server-reported timings, not end-to-end application measurements.

Illustrative example:

| Metric | Example Value | How to Read It |
|---|---:|---|
| Client elapsed | 85 ms | Application finishes the operation after 85 ms |
| Time to first record | 31 ms | First record reaches the application after 31 ms |
| `resultAvailableAfter` | 18 ms | Server prepares the results in 18 ms |
| `resultConsumedAfter` | 49 ms | Server finishes providing the result after 49 ms |

These values are only to illustrate how to tell them apart; they are not a formula for deriving network latency by subtraction. The difference may include acquiring a connection, starting a transaction, transmitting data, buffer waiting, processing records, mapping, and committing.

## 3. Measuring Client Elapsed Time with System.nanoTime()

To measure elapsed duration, use `System.nanoTime()` instead of `System.currentTimeMillis()`. `nanoTime()` is suitable for durations because it does not depend on system clock adjustments.

```java
long startedAt = System.nanoTime();

List<PersonView> people = personRepository.findByBornBetween(1960, 1980)
    .stream()
    .map(PersonView::from)
    .toList();

long elapsedNanos = System.nanoTime() - startedAt;
long elapsedMillis = elapsedNanos / 1_000_000;

log.info("Loaded {} people in {} ms", people.size(), elapsedMillis);
```

This snippet measures the repository call, mapping, and list creation combined. If you need to separate query time from post-query processing time, place timing markers around each section. For reactive methods, use `doOnSubscribe`, `doOnNext`, `doFinally`, or appropriate instrumentation; do not call `.block()` just to measure time.

Do not use `currentTimeMillis()` to subtract two short timestamps because the system clock can shift due to NTP or manual clock adjustments. Convert `nanoTime()` to milliseconds only when recording the metric.

## 4. Reading ResultSummary from the Neo4j Java Driver

`ResultSummary` provides information about the executed query, database/server, query type, counters, notifications, query plan/profile, and the two server timing milestones. Example with the Driver API:

```java
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.summary.ResultSummary;

public void inspectQuery(Driver driver, String title) {
    try (var session = driver.session(
            SessionConfig.builder().withDatabase("neo4j").build())) {

        ResultSummary summary = session.executeRead(tx -> {
            var result = tx.run("""
                MATCH (m:Movie)
                WHERE m.title CONTAINS $title
                RETURN m.movieId AS movieId, m.title AS title
                ORDER BY m.title
                """, Map.of("title", title));

            while (result.hasNext()) {
                var record = result.next();
                // Process the record; do not retain the entire result if unnecessary.
                log.debug("Movie {}", record.get("movieId").asString());
            }

            return result.consume();
        });

        log.info("Query available after {} ms, consumed after {} ms",
            summary.resultAvailableAfter(TimeUnit.MILLISECONDS),
            summary.resultConsumedAfter(TimeUnit.MILLISECONDS));

        log.info("Query type {}, database {}, server {}",
            summary.queryType(),
            summary.database().name(),
            summary.server().address());
    }
}
```

`result.consume()` completes cursor consumption and returns the summary. If you request the summary while unread records remain, the Driver consumes the rest; those records are no longer available for the application to iterate over. Therefore, read and process records first before retrieving the summary.

`ResultSummary` is only available after the entire result is consumed. If a query returns a very large number of records, consider streaming processing instead of using `list()` to avoid holding the entire result in the heap.

## 5. Counting Records Actually Received by the Application

The record count does not necessarily equal the number of nodes in the graph. A `MATCH` across relationships can produce multiple rows for the same node. Count records by incrementing a counter while iterating the cursor:

```java
long recordCount = 0;

while (result.hasNext()) {
    var record = result.next();
    recordCount++;
    process(record);
}

ResultSummary summary = result.consume();
```

If you only need the total number of distinct nodes, write an appropriate `count(DISTINCT p)` query. If you want to know how many rows the application received, count the cursor. The two measurements answer different questions.

For example, a person may act in multiple movies:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN p, m;
```

This query may return multiple records for the same `Person`. If the goal is a list of unique people:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(:Movie)
RETURN DISTINCT p;
```

Fewer records generally reduce mapping and payload size, but do not guarantee a faster query if the server-side traversal still has to inspect many relationships. Use `PROFILE` to see the actual amount of work.

## 6. Counting Records Without Materializing the Entire Result

`Result.list()` or `list(mapFunction)` is convenient, but collects all remaining records into memory. For large results, use the cursor:

```java
long count = 0;

while (result.hasNext()) {
    var record = result.next();
    count++;
    process(record);
}
```

If you only need the count and do not need to read each row, write an aggregate query:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(:Movie)
RETURN count(DISTINCT p) AS peopleCount;
```

An aggregate query returns a single record containing the count, reducing data transferred to the client. However, the server still has to perform the necessary traversal/aggregation; inspect `PROFILE` to evaluate that cost.

## 7. Measuring Payload Bytes at the Application Layer

The Neo4j Java Driver does not provide a field in `ResultSummary` reporting the exact number of Bolt bytes transferred for a result. If you want to estimate the size of data the application receives or forwards, measure after mapping to a DTO and serializing into the format the application uses.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

long payloadBytes = 0;
long recordCount = 0;

while (result.hasNext()) {
    var record = result.next();
    PersonView view = new PersonView(
        record.get("personId").asString(),
        record.get("name").asString()
    );

    try {
        byte[] json = objectMapper.writeValueAsBytes(view);
        payloadBytes += json.length;
    } catch (JsonProcessingException ex) {
        throw new IllegalStateException("Cannot serialize PersonView", ex);
    }
    recordCount++;

    process(view);
}
```

`PersonView` is a DTO with two properties, `personId` and `name`; `objectMapper` is an injected `ObjectMapper`. `process(view)` represents the application's subsequent processing of the DTO. If measuring HTTP payload, measure the final body after the framework serializes the entire collection/envelope.

This is the sum of JSON bytes of each individual DTO. It does not include array brackets, commas, API envelopes, HTTP headers, compression, or Bolt/TLS framing. To measure the exact HTTP response body, instrument at the web layer after serializing the response. To measure bytes on the wire, network telemetry or socket/protocol-level tooling is required.

Do not use `record.toString().getBytes(UTF_8).length` as wire bytes. The debug string can differ from actual serialization, excludes framing, and can change across Driver versions.

## 8. Distinguishing allocatedBytes from Bytes Transferred Over the Network

The Neo4j query log may record a size field such as `allocatedBytes` or a byte field in text logs. This is the amount of heap memory allocated by the query during execution, not the size of the result transferred over Bolt.

Metrics to distinguish:

| Metric | What Does It Measure? | Source |
|---|---|---|
| DTO JSON bytes | Data size after mapping/serialization in the application | `ObjectMapper.writeValueAsBytes()` |
| HTTP response bytes | Actual response body size | Web server/filter/metrics |
| Bolt wire bytes | Bytes exchanged between the Driver and Neo4j | Network/protocol instrumentation |
| `allocatedBytes` | Heap memory allocated by the query during execution | Neo4j query log |
| `Memory (Bytes)` in PROFILE | Peak memory per operator; query total has separate info in footer | Query profile |

Do not use `allocatedBytes` to conclude that a query sent 10 KB or 10 MB over the network. One query can allocate a lot of heap while returning few records; another can return a large payload with relatively low server-side allocation.

## 9. Measuring Query Time and Records in a Single Run

The following example combines client timing, record count, JSON payload, and `ResultSummary`. Mapping and serialization are measured while consuming the result:

```java
import java.util.Map;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.summary.ResultSummary;

public QueryMeasurement measurePeople(
        Driver driver,
        ObjectMapper objectMapper,
        String fragment) {

    long requestStarted = System.nanoTime();
    QueryMeasurement queryMeasurement;

    try (var session = driver.session(
            SessionConfig.builder().withDatabase("neo4j").build())) {

        queryMeasurement = session.executeRead(tx -> {
            long queryStarted = System.nanoTime();
            long firstRecordAt = 0;
            long records = 0;
            long jsonBytes = 0;

            var result = tx.run("""
                MATCH (p:Person)
                WHERE p.name CONTAINS $fragment
                RETURN p.personId AS personId, p.name AS name
                ORDER BY p.name, p.personId
                """, Map.of("fragment", fragment));

            while (result.hasNext()) {
                var record = result.next();
                if (records == 0) {
                    firstRecordAt = System.nanoTime();
                }

                var view = new PersonView(
                    record.get("personId").asString(),
                    record.get("name").asString()
                );

                try {
                    jsonBytes += objectMapper.writeValueAsBytes(view).length;
                } catch (JsonProcessingException ex) {
                    throw new IllegalStateException("Cannot serialize PersonView", ex);
                }

                records++;
            }

            ResultSummary summary = result.consume();
            Long firstRecordMillis = firstRecordAt == 0
                ? null
                : TimeUnit.NANOSECONDS.toMillis(firstRecordAt - queryStarted);

            return new QueryMeasurement(
                records,
                jsonBytes,
                firstRecordMillis,
                summary.resultAvailableAfter(TimeUnit.MILLISECONDS),
                summary.resultConsumedAfter(TimeUnit.MILLISECONDS),
                0
            );
        });
    }

    long clientElapsedMillis = TimeUnit.NANOSECONDS.toMillis(
        System.nanoTime() - requestStarted
    );

    return queryMeasurement.withClientElapsedMillis(clientElapsedMillis);
}
```

`QueryMeasurement` is an application-defined DTO, which can be a Java record:

```java
public record QueryMeasurement(
        long recordCount,
        long jsonPayloadBytes,
        Long clientTimeToFirstRecordMillis,
        long serverResultAvailableAfterMillis,
        long serverResultConsumedAfterMillis,
        long clientElapsedMillis) {

    public QueryMeasurement withClientElapsedMillis(long elapsed) {
        return new QueryMeasurement(
            recordCount,
            jsonPayloadBytes,
            clientTimeToFirstRecordMillis,
            serverResultAvailableAfterMillis,
            serverResultConsumedAfterMillis,
            elapsed
        );
    }
}
```

This example measures a query executed inside a managed read transaction. `clientElapsedMillis` includes acquiring a session, opening/completing the transaction, and closing the session. `clientTimeToFirstRecordMillis` begins measuring inside the callback right before `tx.run()`. When the callback is retried by the Driver, the measurements inside the callback reflect the final successful execution attempt; the outer client elapsed reflects the total time the caller waited, including retries.

For applications using SDN repositories or `Neo4jClient`, the same measurement approach can be applied at the service layer with a timer around the publisher/call and counting records upon receipt. Do not open an extra standalone `Driver` session just to measure a query that is already running inside an SDN-managed transaction.

## 10. Measuring in Spring Data Neo4j

At the SDN layer, you can time the entire repository/service call:

```java
import java.util.concurrent.TimeUnit;

long started = System.nanoTime();

List<Person> people = personRepository.findByNameContaining(fragment);

long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(
    System.nanoTime() - started
);

log.info("findByNameContaining returned {} rows in {} ms",
    people.size(), elapsedMillis);
```

If using the imperative `Neo4jClient` and you need a summary for a custom query, you can use `run()` after binding parameters:

```java
import java.util.concurrent.TimeUnit;

ResultSummary summary = neo4jClient.query("""
        MATCH (p:Person)
        WHERE p.name CONTAINS $fragment
        RETURN p.personId AS personId
        """)
    .bind(fragment).to("fragment")
    .run();

log.info("Server consumed query in {} ms",
    summary.resultConsumedAfter(TimeUnit.MILLISECONDS));
```

When using `run()`, the application does not fetch result rows; the client only receives the summary. If you need to count returned rows, use a fetch operation and count while reading. If the query only needs an aggregate count, let Cypher return `count(...)` rather than loading individual nodes into the application.

## 11. Reactive: Measuring Until the Publisher Completes

With reactive repositories or `ReactiveNeo4jClient`, publishers are lazy. Creating a `Flux`/`Mono` without subscribing does not execute the query. Timing must cover subscription and completion:

```java
import java.util.concurrent.atomic.AtomicLong;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.Flux;

public Flux<PersonView> findPeople(String fragment) {
    return Flux.defer(() -> {
        Timer.Sample sample = Timer.start(meterRegistry);
        AtomicLong recordCount = new AtomicLong();

        return reactiveNeo4jClient.query("""
                MATCH (p:Person)
                WHERE p.name CONTAINS $fragment
                RETURN p.personId AS personId, p.name AS name
                ORDER BY p.name, p.personId
                """)
            .bind(fragment).to("fragment")
            .fetchAs(PersonView.class)
            .mappedBy((typeSystem, record) -> new PersonView(
                record.get("personId").asString(),
                record.get("name").asString()
            ))
            .all()
            .doOnNext(person -> recordCount.incrementAndGet())
            .doFinally(signal -> {
                sample.stop(Timer.builder("neo4j.query.duration")
                    .tag("query", "people.search")
                    .tag("signal", signal.name())
                    .register(meterRegistry));
                meterRegistry.counter("neo4j.query.records", "query", "people.search")
                    .increment(recordCount.get());
            });
    });
}
```

`reactiveNeo4jClient` and `meterRegistry` are beans injected into the service. `Flux.defer(...)` creates a dedicated timer and counter for each subscription; `doFinally` records completion, errors, and cancellations alike. Keep tags low-cardinality, such as a fixed use-case name; do not put `personId`, query parameters, or usernames into metric tags.

Do not call `.block()` to measure a reactive publisher. Do not call `.subscribe()` inside a service because doing so takes control of execution timing, error handling, and cancellation away from the caller.

## 12. Reading PROFILE to See How Much Work the Server Did

`ResultSummary` can contain a query plan or profiled plan. In Cypher, `EXPLAIN` plans the query without executing it; `PROFILE` executes the query and collects actual runtime metrics.

```cypher
PROFILE
MATCH (p:Person {personId: $personId})-[:ACTED_IN]->(m:Movie)
RETURN m.title AS title
ORDER BY title;
```

Key metrics to watch:

| Metric | Meaning | How to Use |
|---|---|---|
| Rows | Number of rows actually produced by an operator | Detect fan-out or excessive intermediate rows |
| DB Hits | Low-level data access operations such as reading an entity/property/index entry | Compare storage work between two queries |
| Memory (Bytes) | Peak memory per operator | Detect aggregations/sorts/paths processing lots of data |
| Page Cache Hits/Misses | Number of times a page was found/not found in the cache | Distinguish warm-cache vs. cold-cache workloads |
| Operator | How the planner accesses the graph | Look for `NodeByLabelScan`, `NodeIndexSeek`, expand, sort, aggregation |

`DB Hits` is neither the number of records nor the number of network round trips. One record can require many DB hits; a query can execute many operators yet return a single record.

`Memory (Bytes)` in a profile is the peak per operator, not something you sum across all operators to derive total heap. The query profile may provide total allocated memory in the footer. Page cache stats may depend on edition and environment.

`PROFILE` actually runs the query. For write queries or expensive queries, run them against a test database or recoverable data; do not casually add `PROFILE` to `DELETE`/`SET` commands in production.

## 13. Reading ResultSummary Counters and Notifications

For write queries, `summary.counters()` reports the number of nodes/relationships/properties created, deleted, or updated. Counters help confirm that a query made the expected amount of changes:

```java
var counters = summary.counters();

log.info("Created nodes={}, relationships={}, properties={}",
    counters.nodesCreated(),
    counters.relationshipsCreated(),
    counters.propertiesSet());
```

For read queries, counters typically show no graph modifications. `summary.gqlStatusObjects()` may contain notices or warnings from the server, such as suboptimal query structures or deprecated syntax. Log notifications in development/observability environments to catch issues early.

Do not use `nodesCreated()` as the number of returned records. It is the count of nodes created by the query, not directly related to the number of rows in the result.

## 14. Measuring the Number of Queries in a Use Case

A service use case might call multiple repository methods:

```java
Person person = personRepository.findByPersonId(personId).orElseThrow();
List<Movie> movies = movieRepository.findByActorsPersonId(personId);
List<Review> reviews = reviewRepository.findByPersonId(personId);
```

This is three repository calls and may issue three database queries. If each query incurs fixed network latency, total duration can be high even when each individual query is fast.

Count queries at the application layer via instrumentation around repository/client calls or via the query log. Attach metadata such as `app`, `useCase`, or a correlation ID to the transaction/query if the version and API allow, so server logs can be correlated with application traces.

If all three kinds of data can be retrieved in one Cypher query without causing a row explosion, they can be combined:

```cypher
MATCH (p:Person {personId: $personId})
OPTIONAL MATCH (p)-[:ACTED_IN]->(m:Movie)
WITH p, collect(DISTINCT m) AS movies
OPTIONAL MATCH (p)-[:WROTE]->(r:Review)
RETURN p,
       movies,
       collect(DISTINCT r) AS reviews;
```

This query reduces the number of database calls but can make the result more complex. Inspect the mapping and profile; combining queries is not always faster if relationship branches multiply rows or build huge collections.

## 15. Round Trips Do Not Equal Record Count or Query Count

A round trip is one request/response exchange between client and server at the protocol level. A single logical query can require multiple Bolt messages over its lifecycle:

- Opening a transaction or running an auto-commit query.
- Sending `RUN` and requesting data with `PULL`.
- Receiving multiple batches of records.
- Consuming the result and completing/committing the transaction.

The Driver reads results in a streaming fashion and buffers records. The client only requests more data when the buffer runs low; a single fetch from the server can contain many records. Therefore:

- 100 records do not mean 100 round trips.
- 3 queries do not necessarily correspond to exactly 3 round trips.
- A query returning many batches may require more data exchanges than a small query.
- One network packet is not equivalent to one Bolt round trip; TCP/TLS may coalesce or split packets.

`ResultSummary` does not expose a public counter for the total number of Bolt round trips per query. Measuring it accurately requires protocol/network-level instrumentation or appropriate tracing tools. At the application level, measure logical query count, record count, first-record/consume times, and payload bytes to spot trends before diving into detailed protocol measurements.

## 16. Estimating Round Trips and Reducing Chatty Access

In most applications, the practical goal is reducing unnecessary database calls rather than counting individual TCP packets. Signs of chatty access include:

- Calling `findById()` in a loop for each node.
- N+1 queries when loading a list of entities and then fetching relationships for each entity one by one.
- Issuing a separate count query even when the UI does not need a total count.
- Opening a separate transaction or session for every small operation.
- Running multiple sequential queries that could be combined into a single Cypher pattern.

N+1 example:

```java
List<Person> people = personRepository.findAll();

for (Person person : people) {
    List<Movie> movies = movieRepository
        .findByActorsPersonId(person.getPersonId());
    // Process movies.
}
```

If there are 100 people, this code can produce one query to fetch the list plus 100 more queries to fetch movies. A single traversal query can retrieve the same data:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:ACTED_IN]->(m:Movie)
RETURN p.personId AS personId,
       p.name AS name,
       collect(DISTINCT m) AS movies
ORDER BY name, personId;
```

The grouped result can be large; consider paginating `Person` before collecting relationships to bound the payload. Sometimes two well-targeted queries are better than one complex query that builds huge collections.

## 17. Neo4j Server-Side Query Log

Neo4j Enterprise provides a query log to observe long-running queries. You can choose `INFO` to log only queries exceeding a threshold:

```properties
db.logs.query.enabled=INFO
db.logs.query.threshold=100ms
```

`INFO` logs a query upon completion if its duration exceeds the threshold. `VERBOSE` logs start/end events for every query and can produce heavy log volume; weigh log storage and observability overhead before enabling it in production.

The query log can include useful fields such as elapsed time, planning, CPU, waiting, allocated bytes, page hits, and page faults. Some detailed fields depend on the Neo4j version and log format. The query log can also provide connection ID, transaction ID, database, client address, driver version, and query text.

Do not enable parameter logging indiscriminately in production. Parameters may contain emails, access tokens, personal data, or sensitive business information. Disable parameter logging if unnecessary and enable appropriate obfuscation for query literals/errors per your Neo4j version's security policy.

## 18. Analyzing Planning, CPU, and Waiting

The query log breaks down timing components to help pinpoint root causes:

| Field | Interpretation | What to Check |
|---|---|---|
| Elapsed | Server time spent on the query per log definition | Compare against client elapsed and sub-timings |
| Planning | Time spent building the query plan | Constantly changing query shapes, plan cache, statistics |
| CPU | CPU execution time | Broad traversals, aggregations, sorts, or CPU-heavy expressions |
| Waiting | Time spent waiting on locks or other resources | Long transactions, contention, concurrent write queries |
| Allocated bytes | Heap memory allocated by the query | Large collections, sorts, aggregations, materialization |
| Page hits/faults | Interaction with page cache and storage | Warm/cold cache, working set, memory sizing |

Do not assume `elapsed = planning + CPU` in all cases. The server may also wait for an execution thread, wait on locks, or be affected by slow client result consumption. Some CPU values may be summed across multiple workers in parallel runtimes.

If `waiting` is high, optimizing Cypher may not solve the root cause; inspect which transaction holds the lock. If planning is high for repeated queries, check query shapes and parameterization to leverage the plan cache.

## 19. Fair Benchmarking

When comparing two ways to write a query, control the conditions:

1. Use the same dataset, indexes, constraints, and Neo4j version.
2. Use the same parameters and produce the same business result.
3. Run warm-up iterations before measuring; separate cold-cache and warm-cache into two scenarios.
4. Run enough iterations and record p50, p95, and p99 instead of a single run.
5. Measure both client elapsed and server timings.
6. Record the record count and payload bytes to confirm both queries return the same amount of data.
7. Record the number of queries per use case and concurrency.
8. Run `PROFILE` separately to analyze operators; do not use `PROFILE` results as the sole production latency benchmark.

Do not compare a query returning 10 records with one returning 10,000 records and conclude the first is more optimal if they do not satisfy the same requirement. Likewise, do not compare a warm-cache run with a cold-cache run.

## 20. A Sample Measurement Table

When testing two ways of fetching movie lists, you might record:

| Metric | Approach A: N+1 | Approach B: Single Traversal |
|---|---:|---:|
| Logical queries/use case | 101 | 1 |
| Records received at app layer | 1,100 | 100 |
| JSON payload | 420 KB | 185 KB |
| Client elapsed p50 | 240 ms | 58 ms |
| Server consumed p50 | 160 ms total | 34 ms |
| DB hits | Measure from PROFILE/log | Measure from PROFILE/log |

These numbers only illustrate how to structure the table; in practice, measure against your application's dataset and workload. Approach B may return fewer records because it collects movies into a collection per row; verify that it still returns all the data the use case needs.

## 21. Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Measuring only server time | Misses pool wait, network, mapping, and serialization | Also measure client elapsed |
| Using `currentTimeMillis()` for short durations | System clock can be adjusted | Use `System.nanoTime()` |
| Treating `resultAvailableAfter` as total request time | Ignores fetching, consuming, and client processing | Measure end-to-end separately |
| Reading `ResultSummary` before processing records | Result is fully consumed | Iterate records first, then consume summary |
| Using `list()` for millions of records | Increases heap and GC pressure | Stream via cursor or bound with `LIMIT` |
| Confusing record count with node count | A single node can appear across multiple rows | Use `DISTINCT` or aggregate according to your goal |
| Confusing `allocatedBytes` with network bytes | Wrong conclusions about payload size | Measure serialization/network at the proper layer |
| Confusing DB Hits with round-trip count | Misjudges communication cost | Use network/protocol tracing if counting round trips |
| Running `PROFILE` on write queries in production | Query actually mutates data | Profile on test/staging or use `EXPLAIN` |
| Measuring only once | Results skewed by cache/JIT/system load | Warm up, repeat many times, and inspect percentiles |
| Combining every query into one giant query | Result fan-out and memory spike | Inspect query shape, bound collections, and paginate |
| Logging all parameters | Can leak sensitive data | Disable parameter logging or obfuscate appropriately |

## 22. Performance Measurement Checklist

- Measure client elapsed time with `System.nanoTime()`.
- Measure time to first record and total result consumption time.
- Read `resultAvailableAfter` and `resultConsumedAfter` from `ResultSummary`.
- Count records while consuming the cursor.
- Measure payload after mapping/serialization if you need application-level byte counts.
- Do not confuse allocated heap bytes with bytes transferred over the network.
- Use `PROFILE` to inspect Rows, DB Hits, Memory, and page cache.
- Use the query log to inspect planning, CPU, waiting, allocation, and query duration.
- Count logical queries within a use case to spot N+1/chatty access.
- Do not infer round-trip count from record count or query count.
- Benchmark with warm-up, identical datasets, multiple runs, and percentiles.
- Protect parameters and query logs from sensitive data exposure.

## 23. Hands-On Exercises

1. Use `System.nanoTime()` to measure client elapsed time for `PersonRepository.findAll()`.
2. Use the Java Driver cursor to count records and read `ResultSummary` after consuming the entire result.
3. Compare `resultAvailableAfter` with `resultConsumedAfter` when a query returns 10, 1,000, and 100,000 records.
4. Write a `MATCH Person-[:ACTED_IN]->Movie` query and compare its record count with `count(DISTINCT p)`.
5. Serialize DTOs to JSON and measure payload bytes; explain why this does not equal Bolt wire bytes.
6. Run `PROFILE` for a query by `personId`; record operators, Rows, and DB Hits.
7. Write a query with `ORDER BY` and aggregation; observe Memory (Bytes) and sort operators.
8. Enable the query log threshold in a test environment; compare elapsed, planning, CPU, and waiting.
9. Implement a use case with an N+1 query; measure logical query count and client elapsed time.
10. Rewrite it as a single Cypher traversal using `collect(DISTINCT ...)`; compare records, payload, and latency.
11. Benchmark two queries after 50 warm-up runs; record p50, p95, and p99.
12. Find a query with high DB Hits but few records; explain why record count does not reflect total server work.

Upon completion, you should be able to interpret measurements across the client, Driver, and Neo4j server. `ResultSummary` clarifies server timings and counters; the cursor counts actual received records; serialization estimates payload size; `PROFILE` and the query log identify expensive operations. For communication overhead, measure logical queries and use protocol-level tracing when exact round-trip numbers are needed.

## References

- [Neo4j Java Driver Manual — Explore the query execution summary](https://neo4j.com/docs/java-manual/current/result-summary/)
- [Neo4j Java Driver API — ResultSummary](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/summary/ResultSummary.html)
- [Neo4j Java Driver Manual — Process query results](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver Manual — Query the database](https://neo4j.com/docs/java-manual/current/query-simple/)
- [Neo4j Cypher Manual — Understanding query plans](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/)
- [Neo4j Operations Manual — Query logging](https://neo4j.com/docs/operations-manual/current/monitoring/logging/)
- [Neo4j Operations Manual — Enable metrics logging](https://neo4j.com/docs/operations-manual/current/monitoring/metrics/enable/)
