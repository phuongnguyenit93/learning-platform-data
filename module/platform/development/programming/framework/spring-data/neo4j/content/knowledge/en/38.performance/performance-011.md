# Measuring Neo4j, Driver, and Object Mapping Costs Separately

When a read operation via Spring Data Neo4j (SDN) is slow, the time a user waits is not limited to Neo4j executing Cypher. Total latency can include acquiring a connection, routing to a server, sending the query over Bolt, executing and reading the graph, streaming records back to the JVM, mapping records into entities or projections, running business logic, and building the response.

To optimize the right layer, measure each layer with the appropriate tool. Use application timers for end-to-end duration, Neo4j Java Driver summaries to observe server timings, `EXPLAIN`/`PROFILE` to examine query plans and DB hits, and compare entity mapping against a projection with the exact same query shape to estimate mapping cost. A single number from a log is never enough to blame the database for all latency.

## 1. Breaking Down a Read Operation's Time

~~~mermaid
flowchart LR
    A[HTTP request] --> B[Service / repository]
    B --> C[Driver: connection and Bolt]
    C --> D[Neo4j: planning and Cypher execution]
    D --> E[Returning records]
    E --> F[SDN mapping]
    F --> G[Business logic and response]
    G --> H[HTTP response]
~~~

| Layer | Work Performed | Suitable Measurement Tools |
|---|---|---|
| Application | Time for service or repository call to finish | Micrometer `Timer`, tracing |
| Driver and network | Session/connection, routing, round trips, receiving records | Driver summary, driver logs, tracing |
| Neo4j server | Planning, index/page cache, graph traversal, operator execution | `EXPLAIN`, `PROFILE`, query log, server metrics |
| SDN mapping | Converting records into entities, relationships, collections, and projections | Comparing identical queries across mappings, JFR/profiler |
| Application processing | Business logic, collecting results, JSON serialization | Timers around boundaries, HTTP metrics |

Layers can overlap. A timer around a repository includes waiting for results, transferring records, and entity mapping. Consequently, you cannot subtract `resultAvailableAfter` from a repository timer and call the difference "mapping time." That remainder can also contain connection acquisition, network transit, result streaming, transactions, and thread scheduling.

## 2. Measuring End-to-End at the Application Layer

Place timers around the exact boundary you want to observe. A timer around a service captures the whole use case; a timer around a repository narrows down to the persistence operation.

Imperative example with Micrometer:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class PersonQueryService {

    private final PersonRepository people;
    private final Timer repositoryTimer;

    public PersonQueryService(PersonRepository people, MeterRegistry registry) {
        this.people = people;
        this.repositoryTimer = Timer.builder("app.neo4j.repository")
            .description("Time spent waiting for an SDN repository operation")
            .tag("operation", "find-by-person-key")
            .register(registry);
    }

    public Person findByPersonKey(String personKey) {
        return repositoryTimer.record(
            () -> people.findByPersonKey(personKey).orElse(null)
        );
    }
}
~~~

This timer measures the entire repository call, including SDN receiving and mapping results. It does not measure only server-side Cypher execution.

With reactive repositories, the timer must start when the publisher is subscribed to and stop when the publisher terminates. Do not create a single shared `Timer.Sample` outside the publisher since multiple subscriptions can run at different times:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class ReactivePersonQueryService {

    private final ReactivePersonRepository people;
    private final MeterRegistry registry;
    private final Timer repositoryTimer;

    public ReactivePersonQueryService(
            ReactivePersonRepository people, MeterRegistry registry) {
        this.people = people;
        this.registry = registry;
        this.repositoryTimer = Timer.builder("app.neo4j.repository")
            .tag("operation", "find-by-region")
            .register(registry);
    }

    public Flux<Person> findByRegion(String region) {
        return Flux.defer(() -> {
            Timer.Sample sample = Timer.start(registry);
            return people.findByRegion(region)
                .doFinally(signal -> sample.stop(repositoryTimer));
        });
    }
}
~~~

The reactive timer stops when the publisher completes, errors, or cancels. If downstream requests items slowly, backpressure can extend completion time; clearly document the boundary being measured and avoid comparing it directly with server-only timers.

Track call counts, throughput, median, p95/p99, error rates, timeouts, cancellations, and returned record counts. Never build metric tags from `personKey`, email, query text, or request IDs, as high cardinality explodes time-series counts and risks leaking data. Use traces/spans to carry per-request identifiers.

## 3. Reading Server Timing from the Driver's ResultSummary

The Neo4j Java Driver returns `ResultSummary` once all records are consumed. Two key timing fields are:

- `resultAvailableAfter`: time the server needed to make results ready for the client to start consuming.
- `resultConsumedAfter`: time the server needed to finish consuming the results.

Both values are reported by the server. They are helpful for observing queries, but they are not JVM end-to-end durations and exclude SDN's entity mapping cost.

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.ResultSummary;
import org.neo4j.driver.SessionConfig;

public class DriverQueryMeasurement {

    public Measurement readPeople(Driver driver, String database) {
        try (var session = driver.session(
                SessionConfig.builder().withDatabase(database).build())) {
            return session.executeRead(tx -> {
                var result = tx.run("""
                    MATCH (p:Person)
                    WHERE p.region = $region
                    RETURN p.personKey AS personKey, p.name AS name
                    """, Map.of("region", "North"));

                List<Record> records = result.list();
                ResultSummary summary = result.consume();
                return new Measurement(
                    records.size(),
                    summary.resultAvailableAfter(TimeUnit.MILLISECONDS),
                    summary.resultConsumedAfter(TimeUnit.MILLISECONDS)
                );
            });
        }
    }

    public record Measurement(
        int recordCount,
        long resultAvailableAfterMs,
        long resultConsumedAfterMs
    ) {}
}
~~~

This example uses the Driver directly to inspect server summaries and record counts; it bypasses SDN's entity mapper. `result.list()` consumes records into the JVM, while `consume()` retrieves the summary afterward. For large results, `list()` retains all records in memory; do not use this pattern as a streaming benchmark for huge datasets.

If you only want the server summary without reading record contents, call `consume()` directly. To measure per-record client processing costs, stream records via the cursor and wrap the transformation step in its own timer.

## 4. Distinguishing Server Time from Client Wall-Clock Time

A query can report a low `resultAvailableAfter` while the application timer is high. Common reasons include:

- The Driver had to wait for an available connection from the pool.
- The Driver had to refresh the routing table or open a new connection.
- High network latency between the application and Neo4j.
- A result stream carrying many records or a large payload.
- The JVM spending time decoding Bolt values and allocating objects.
- SDN mapping nodes, relationships, properties, and collections.
- Application logic processing results before the publisher or method finishes.

Conversely, high server time alongside high application time usually signals that you should inspect query plans, indexes, cardinality, page cache, or server load.

| Observation | Hypothesis to Check |
|---|---|
| High server time, high client time | Cypher, indexes, DB hits, lock contention, server resources |
| Low server time, high client time | Network, pool wait, routing, streaming, mapping, or application logic |
| Low `resultAvailableAfter` yet high `resultConsumedAfter` | Large result or server spends time generating/streaming remaining rows |
| Repository entity slower than custom projection for same query | Entity mapping overhead or oversized hydrated object graph |
| Slow on first run, fast afterward | JVM warm-up, connection setup, page cache, or query plan cache |

These are starting hypotheses, not automatic conclusions. Repeat measurements and inspect neighboring layers.

## 5. Using EXPLAIN and PROFILE to Measure Cypher Work

`EXPLAIN` asks Neo4j to produce an execution plan without running the query. It reports estimated row counts and planned operators.

`PROFILE` executes the query and returns the execution plan with actual runtime statistics:

- `Rows`: actual rows passing through an operator.
- `DB Hits`: storage engine access operations.
- `Memory (Bytes)`: peak memory used by an operator.
- `Page Cache Hits/Misses`: page cache stats when supported by edition and runtime.
- `Time (ms)`: pipeline/operator time in runtimes that support it.
- `Indexes Used`: indexes actually utilized by the query.

Example:

~~~cypher
PROFILE
MATCH (p:Person {personKey: $personKey})
OPTIONAL MATCH (p)-[:MEMBER_OF]->(team:Team)
RETURN p.personKey, p.name, collect(team.name) AS teams;
~~~

When reading a plan:

1. Check whether the first operator uses an index seek or scans many nodes.
2. Compare `Estimated Rows` against actual `Rows` to detect inaccurate cardinality estimates.
3. Locate operators with high DB hits or large intermediate row counts.
4. Inspect `Expand(All)`, `CartesianProduct`, `Sort`, `EagerAggregation`, and memory-heavy operators.
5. Verify the query still returns the exact record count and business data after optimization.

`PROFILE` actually executes the statement. If the query contains `CREATE`, `MERGE`, `SET`, or `DELETE`, it can mutate data. Only profile on test data or safe read queries; never inject `PROFILE` into production request paths. Profiling also adds runtime overhead, so use it strictly during investigation.

Official documentation: [Understanding query plans](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/).

## 6. Separating Entity Mapping Cost from Query Cost

A timer around a repository measures query execution, data transfer, and mapping combined. To examine the mapping portion, keep the exact same query and result shape, then compare:

- SDN repository returning full entities.
- `Neo4jClient` returning a minimal projection/DTO.
- An in-memory mapping function running over pre-fetched records if you want to isolate pure object-conversion cost.

Custom projection example with `Neo4jClient`:

~~~java
import java.util.List;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonReadProjection {

    private final Neo4jClient client;

    public PersonReadProjection(Neo4jClient client) {
        this.client = client;
    }

    public List<PersonView> findByRegion(String region) {
        return client.query("""
                MATCH (p:Person)
                WHERE p.region = $region
                RETURN p.personKey AS personKey, p.name AS name
                """)
            .bind(region).to("region")
            .fetchAs(PersonView.class)
            .mappedBy((typeSystem, record) ->
                new PersonView(
                    record.get("personKey").asString(),
                    record.get("name").asString()
                )
            )
            .all();
    }

    public record PersonView(String personKey, String name) {}
}
~~~

When comparing against a repository, keep filters, parameters, database, record counts, returned properties, and cache state identical. If the repository also loads relationships while the projection returns only two scalar properties, the measurement reflects data-volume differences too, not just mapper overhead.

`Neo4jClient` still uses the Driver and incurs network/record-decoding costs. This comparison evaluates mapping-path overhead in a realistic scenario; it is not a pure CPU measurement of the mapper.

## 7. Microbenchmarking the Mapping Function in Memory

When you want to measure object-creation cost in isolation, take a representative set of records and benchmark the mapping function without hitting the database inside the measurement loop. JMH fits CPU and allocation microbenchmarks well:

~~~java
import java.util.List;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class PersonMappingBenchmark {

    private List<PersonRow> rows;

    @Setup
    public void setUp() {
        rows = java.util.stream.IntStream.range(0, 1_000)
            .mapToObj(i -> new PersonRow("person-" + i, "Person " + i))
            .toList();
    }

    @Benchmark
    public List<PersonView> mapRows() {
        return rows.stream()
            .map(row -> new PersonView(row.personKey(), row.name()))
            .toList();
    }

    public record PersonRow(String personKey, String name) {}
    public record PersonView(String personKey, String name) {}
}
~~~

This snippet shows benchmark structure; a benchmark project needs JMH dependencies and proper runner configuration. Use a dataset large enough and shaped like real data. Run JMH outside production with proper JVM settings and warm-up iterations.

This benchmark measures only constructing DTOs from objects already in memory. It does not measure SDN metadata lookups, driver decoding, relationship mapping, transactions, or Neo4j. To inspect allocations and CPU in a running application, use Java Flight Recorder or an equivalent profiler.

## 8. Factors That Increase Mapping Cost

Mapping cost typically scales with result size and object graph complexity:

- Number of returned records.
- Number of properties per node/relationship.
- Number of relationships to map.
- Relationship fan-out and number of distinct entities instantiated.
- Data types requiring conversion, such as temporal, spatial, or collection types.
- Constructors, converters, and custom mapping functions.
- Intermediate object churn and allocation/GC pressure.

A query returning 100 `Person` nodes with a few scalar properties behaves very differently from one returning 100 `Person` nodes each linked to hundreds of `Order` nodes with relationship properties.

Return only the data the use case needs. For list views, small projections are generally better than hydrating entire aggregates. For business operations that mutate the graph, loading full entities may be the right choice despite higher mapping cost.

## 9. Avoiding Misleading Measurements from Result Size and Relationship Fan-Out

Two queries with similar server durations can still impose very different client costs if one returns more records or a larger payload.

For example, a query using `collect()` may return few records while each record holds a huge list. A query without `collect()` may return many small records. Record:

- Top-level record count.
- Size of collections returned inside each record.
- Number of materialized nodes/relationships.
- Approximate payload size.
- Objects allocated and heap impact after processing.

Do not judge mapping cost from returned row count alone. A single record carrying thousands of relationships can still instantiate a massive object graph.

## 10. Inspecting Spring Data Neo4j Logging

Starting in Spring Data Neo4j 7.1.5, SDN provides the `org.springframework.data.neo4j.cypher` logger for executed statements and server notifications. Sub-loggers categorize notifications:

- `org.springframework.data.neo4j.cypher.performance`
- `org.springframework.data.neo4j.cypher.hint`
- `org.springframework.data.neo4j.cypher.unrecognized`
- `org.springframework.data.neo4j.cypher.unsupported`
- `org.springframework.data.neo4j.cypher.deprecation`
- `org.springframework.data.neo4j.cypher.generic`
- `org.springframework.data.neo4j.cypher.security`
- `org.springframework.data.neo4j.cypher.topology`

You can enable logging selectively in development or staging environments:

~~~yaml
logging:
  level:
    org.springframework.data.neo4j.cypher: INFO
    org.springframework.data.neo4j.cypher.performance: WARN
    org.springframework.data.neo4j.cypher.deprecation: WARN
~~~

Adjust levels for your logging backend and SDN version. Avoid leaving detailed logging enabled long-term in production without evaluating log volume, performance impact, and risk of exposing sensitive queries/parameters.

Documentation: [Spring Data Neo4j – Logging](https://docs.spring.io/spring-data/neo4j/reference/appendix/logging.html).

## 11. Monitoring the Neo4j Server Side

When application timers and driver summaries point to the server as the slow part, inspect Neo4j server resources:

- Server CPU and memory.
- Heap, garbage collection, and thread counts.
- Bolt connections and request load.
- Page cache hits/misses and evictions.
- Active transactions, lock waits, and deadlocks.
- Database operation metrics.
- Query log and long-running queries.

The Neo4j Operations Manual covers metrics for Bolt, page cache, GC, threads, database operations, web server, and JVM. Metric export and availability of certain metric groups depend on edition and configuration. Align server metrics with timestamps and application request traces so you never compare mismatched time windows.

Documentation: [Neo4j Operations Manual – Metrics](https://neo4j.com/docs/operations-manual/current/monitoring/metrics/).

## 12. Designing Fair Benchmarks

To compare two SDN access strategies, hold these variables constant:

1. Same Neo4j instance, database, user, and topology.
2. Same dataset, indexes, constraints, and page cache state.
3. Same Cypher logic, parameters, and output record counts.
4. Same concurrent request count and connection pool limits.
5. Warm up the JVM and query plan cache before recording steady-state metrics.
6. Run enough iterations to compute median, p95, and p99.
7. Separate cold-start measurements from warm steady-state measurements.
8. Measure allocations/GC if mapping object churn is suspected.
9. Save query plans, server summaries, and application timers from the same test run.
10. Verify identical returned data before comparing speed.

Never compare the first run of one approach against the tenth run of another. A first run can include connection setup, page cache loading, JIT compilation, or query plan compilation.

## 13. Interpreting Results and Picking the Next Optimization Step

| Symptom | Next Investigation Step |
|---|---|
| `PROFILE` shows large scans or high DB hits | Check label/property predicates, indexes, relationship patterns, and cardinality |
| Estimated Rows diverges sharply from actual Rows | Check statistics, indexes, and query shape |
| Server time is healthy yet repository is slow | Measure connection/pool waits, result transfer, entity mapping, and business logic |
| Entity mapping is noticeably slower than projection | Inspect hydrated properties/relationships and custom converters |
| High heap allocation/GC during graph reads | Shrink result size, projections, collection fan-out, or batch sizes |
| p95 climbs as concurrency rises | Inspect connection pool, server saturation, lock contention, and backpressure |
| Slow first run, fast subsequent runs | Separate cold start, page cache, query plan cache, and JVM warm-up |

Optimize a layer only after measurements prove that layer is the bottleneck. If the query plan shows Neo4j scanning millions of nodes, switching to a custom DTO mapper will not fix the primary cause. If the server query is super fast yet constructs a massive object graph in the JVM, adding an index will not bring dramatic improvement.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating repository time as Cypher time | Wrongly blames Neo4j for driver and mapping overhead | Cross-check application timer with Driver summary and `PROFILE` |
| Treating `resultAvailableAfter` as total request time | Ignores result streaming, mapping, and application work | Measure wall-clock time separately in the application |
| Comparing two queries returning different property counts | Cannot isolate mapper cost | Keep query shapes and result sizes comparable |
| Measuring only once | Skewed by cache, JIT, and connection setup | Warm up and measure many iterations |
| Running `PROFILE` on write queries in production | Can alter data and add load | Profile in test environments on safe data |
| Materializing huge results via `list()` | Increases heap and GC, risking OOM | Use streaming/backpressure or bounded batches |
| Leaving detailed Cypher logging enabled long-term | Bloats logs and risks exposing sensitive info | Enable selectively during investigation |
| Tagging metrics with IDs or query text | Cardinality explodes | Use bounded-cardinality operation names |
| Assuming DTOs are always faster than entities | May overlook business needs or differing query shapes | Measure with identical data and output requirements |
| Tuning the mapper while server queries do huge scans | Misses the main bottleneck | Optimize query plans and indexes first |

## 15. Performance Measurement and Investigation Workflow

1. Place timers at service and repository boundaries to capture end-to-end duration.
2. Record record counts, payload sizes, throughput, median, and p95/p99.
3. Capture `ResultSummary` from the Driver on representative queries to inspect `resultAvailableAfter` and `resultConsumedAfter`.
4. Run `EXPLAIN` to view estimated plans; run controlled `PROFILE` to measure rows, DB hits, memory, and index usage.
5. Enable SDN Cypher notification logging selectively in appropriate environments.
6. Compare entity mapping against `Neo4jClient` projections on the same query and result shape.
7. To isolate mapper CPU, microbenchmark the mapper in memory with JMH or profile with JFR/profiler.
8. Cross-reference Neo4j server metrics, Bolt connections, page cache, CPU, and GC.
9. Change one factor at a time, re-run the exact same workload, and verify business outputs.
10. Save baselines, query plans, and configurations for post-upgrade comparisons.

## 16. Self-Check

1. Why does repository call duration not equal Neo4j Cypher execution time?
2. What do `resultAvailableAfter` and `resultConsumedAfter` measure?
3. Why must all records be consumed before reading `ResultSummary`?
4. How do `EXPLAIN` and `PROFILE` differ in executing the query?
5. Why can `PROFILE` modify data?
6. How do you fairly compare entity mapping cost against a custom projection?
7. Why is record count alone insufficient to estimate object graph size?
8. When should you use JMH versus an integration benchmark?
9. What signs suggest the bottleneck lies in the driver/network rather than the Neo4j server?
10. Why compare medians and percentiles instead of relying solely on averages?

Effective SDN performance measurement separates three perspectives: application end-to-end duration, Neo4j server timings and query plans, and the cost of receiving records and mapping objects in the JVM. Keep queries, data, and execution conditions identical when comparing; optimize only the layer verified by measurements to be the bottleneck.

References:

- [Spring Data Neo4j – Logging](https://docs.spring.io/spring-data/neo4j/reference/appendix/logging.html)
- [Spring Data Neo4j – Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Neo4j Java Driver – Explore the query execution summary](https://neo4j.com/docs/java-manual/current/result-summary/)
- [Neo4j Java Driver API – ResultSummary](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/summary/ResultSummary.html)
- [Neo4j Cypher Manual – Understanding query plans](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/)
- [Spring Framework – Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html)
- [Neo4j Operations Manual – Metrics](https://neo4j.com/docs/operations-manual/current/monitoring/metrics/)
