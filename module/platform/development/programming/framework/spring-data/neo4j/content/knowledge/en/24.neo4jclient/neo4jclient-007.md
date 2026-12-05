# run, ResultSummary, and Modified Node/Relationship Counts

When using `Neo4jClient` to execute write-only Cypher statements, the application usually does not need a list of records. Instead, call `run()` to execute the statement and obtain a `ResultSummary`. This summary reports how many nodes were created or deleted, how many relationships were created or deleted, how many properties were set, and what schema changes occurred.

In the `SPRING_DATA_NEO4J` module, these metrics are useful for returning write operation results, logging operational telemetry, verifying the impact of maintenance scripts, and distinguishing the number of matched entities from the number of graph elements actually modified. `ResultSummary` belongs to the Neo4j Java Driver and is returned by `Neo4jClient` after the statement finishes; it is neither an entity nor a query result to be mapped with `@Node`.

## 1. When to Use run()?

The imperative `Neo4jClient` API terminates a query in one of two ways:

- Use `fetch()` when you need to read records, such as `.one()`, `.first()`, or `.all()`.
- Use `run()` when no records are expected and you only need to execute the statement and inspect its summary.

For example, `CREATE`, `SET`, and `DELETE` statements without `RETURN` fit `run()`:

```java
import org.neo4j.driver.summary.ResultSummary;
import org.springframework.data.neo4j.core.Neo4jClient;

// neo4jClient is injected via the service constructor.
ResultSummary summary = neo4jClient.query("""
        CREATE (:Person {id: $id, name: $name})
        """)
    .bind(personId).to("id")
    .bind(personName).to("name")
    .run();
```

`run()` executes the imperative query immediately on invocation and returns a `ResultSummary`. If the query needs to return nodes, relationships, or scalars for the application to process, use `fetch()` instead of `run()`.

A statement with `RETURN` is typically written as:

```java
import java.util.List;
import org.springframework.data.neo4j.core.Neo4jClient;

List<String> names = neo4jClient.query("""
        MATCH (p:Person)
        RETURN p.name AS name
        """)
    .fetchAs(String.class)
    .mappedBy((typeSystem, record) -> record.get("name").asString())
    .all();
```

That query needs data from records, so it terminates with `.all()`. Do not choose `run()` simply because a statement contains `MATCH`; base the choice on whether the use case needs to read returned records.

## 2. What Is ResultSummary?

`ResultSummary` resides in the `org.neo4j.driver.summary` package. It is metadata returned by Neo4j after executing and consuming the results of a query. It provides details about the query, database/server, query type, processing times, counters, and query plan/profile if available.

Commonly used information:

| API | Meaning |
|---|---|
| `summary.counters()` | Retrieves change counters produced by the query |
| `summary.query()` | The executed query |
| `summary.queryType()` | Query type classified by the server |
| `summary.database()` | Information about the database that executed the query |
| `summary.server()` | Information about the server that processed the query |
| `summary.resultAvailableAfter(unit)` | Time taken by the server until results became available |
| `summary.resultConsumedAfter(unit)` | Time taken by the server to consume all results |
| `summary.queryPlan()` | Plan if the query was run with `EXPLAIN` and a plan is available |
| `summary.queryProfile()` | Profile if the query was run with `PROFILE` and a profile is available |

For write statements that return no records, `run()` is the direct way to retrieve the summary. With low-level driver APIs, `ResultSummary` is only available once the result has been consumed; when using `Neo4jClient.run()`, the framework handles the necessary consumption and returns the summary to the application.

`resultAvailableAfter` and `resultConsumedAfter` measure server-side times, not total end-to-end HTTP request latency. Application latency can also include networking, connection pooling, mapping, transactions, and business processing.

## 3. Important Counters

`summary.counters()` returns a `SummaryCounters` instance. The most important counters for tracking graph modifications are:

| Method | What is counted |
|---|---|
| `nodesCreated()` | Nodes created |
| `nodesDeleted()` | Nodes deleted |
| `relationshipsCreated()` | Relationships created |
| `relationshipsDeleted()` | Relationships deleted |
| `propertiesSet()` | Properties set on nodes or relationships |
| `labelsAdded()` | Labels added to nodes |
| `labelsRemoved()` | Labels removed from nodes |
| `indexesAdded()` / `indexesRemoved()` | Indexes added or removed |
| `constraintsAdded()` / `constraintsRemoved()` | Constraints added or removed |
| `containsUpdates()` | Whether the query made any data/schema changes |
| `containsSystemUpdates()` | Whether the query modified the system graph |

The count methods return integers. `containsUpdates()` and `containsSystemUpdates()` are general flags useful when you do not need to inspect individual counters.

Example retrieving created node and relationship counts:

```java
import org.neo4j.driver.summary.ResultSummary;
import org.neo4j.driver.summary.SummaryCounters;
import org.springframework.data.neo4j.core.Neo4jClient;

// neo4jClient is injected via the service constructor.
ResultSummary summary = neo4jClient.query("""
        CREATE (a:Person {name: $name})
        CREATE (b:Person {name: $friendName})
        CREATE (a)-[:KNOWS]->(b)
        """)
    .bind("An").to("name")
    .bind("Binh").to("friendName")
    .run();

SummaryCounters counters = summary.counters();

int nodesCreated = counters.nodesCreated();
int relationshipsCreated = counters.relationshipsCreated();
```

If no initial data exists, the example above creates two nodes and one relationship. Actual numbers depend on the statement and existing database state.

## 4. Wrapping Summary into a Business Result

You do not have to expose the entire `ResultSummary` object to a controller. A service can convert the needed counters into a stable application DTO:

```java
public record GraphWriteReport(
    int nodesCreated,
    int nodesDeleted,
    int relationshipsCreated,
    int relationshipsDeleted,
    int propertiesSet,
    boolean containsUpdates
) {
}
```

Service using `Neo4jClient`:

```java
import org.neo4j.driver.summary.ResultSummary;
import org.neo4j.driver.summary.SummaryCounters;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;

@Service
public class PersonGraphCommandService {

    private final Neo4jClient neo4jClient;

    public PersonGraphCommandService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public GraphWriteReport createConnection(
        String personId,
        String personName,
        String friendId,
        String friendName
    ) {
        ResultSummary summary = neo4jClient.query("""
                CREATE (p:Person {id: $personId, name: $personName})
                CREATE (f:Person {id: $friendId, name: $friendName})
                CREATE (p)-[:KNOWS]->(f)
                """)
            .bind(personId).to("personId")
            .bind(personName).to("personName")
            .bind(friendId).to("friendId")
            .bind(friendName).to("friendName")
            .run();

        SummaryCounters counters = summary.counters();
        return new GraphWriteReport(
            counters.nodesCreated(),
            counters.nodesDeleted(),
            counters.relationshipsCreated(),
            counters.relationshipsDeleted(),
            counters.propertiesSet(),
            counters.containsUpdates()
        );
    }
}
```

The DTO retains only the data needed by the application layer. If you want logging or metrics, you can also read `resultAvailableAfter()` and `resultConsumedAfter()` with an appropriate time unit.

## 5. Reading Counters When Creating and Updating the Graph

### CREATE and MERGE

`CREATE` creates new elements every time the pattern executes. `MERGE` looks for a matching element and only creates it if it does not already exist. Therefore, `MERGE` counters depend on current data state:

```java
import org.neo4j.driver.summary.ResultSummary;
import org.neo4j.driver.summary.SummaryCounters;
import org.springframework.data.neo4j.core.Neo4jClient;

// neo4jClient is injected via the service constructor.
ResultSummary summary = neo4jClient.query("""
        MERGE (p:Person {id: $id})
        ON CREATE SET p.name = $name
        ON MATCH SET p.lastSeen = datetime()
        """)
    .bind(personId).to("id")
    .bind(personName).to("name")
    .run();

SummaryCounters counters = summary.counters();
```

If the node did not exist, `nodesCreated()` can increase. If the node already existed, no new node is created; `propertiesSet()` can increase because `lastSeen` was updated. Do not infer the number of matched rows from `nodesCreated()`.

### SET Properties and Labels

```java
import org.neo4j.driver.summary.ResultSummary;
import org.neo4j.driver.summary.SummaryCounters;
import org.springframework.data.neo4j.core.Neo4jClient;

// neo4jClient is injected via the service constructor.
ResultSummary summary = neo4jClient.query("""
        MATCH (p:Person {id: $id})
        SET p.name = $name,
            p.active = true
        SET p:VerifiedPerson
        """)
    .bind(personId).to("id")
    .bind(personName).to("name")
    .run();

SummaryCounters counters = summary.counters();
int propertiesSet = counters.propertiesSet();
int labelsAdded = counters.labelsAdded();
```

`propertiesSet()` reflects the number of property assignments across both nodes and relationships. `labelsAdded()` counts labels added to nodes. If the node does not exist so `MATCH` produces zero rows, the corresponding change counters will be `0`.

## 6. Reading Counters When Deleting Relationships and Nodes

### Deleting Only a Relationship

If the goal is to remove the `KNOWS` edge while keeping both nodes:

```java
import org.neo4j.driver.summary.ResultSummary;
import org.springframework.data.neo4j.core.Neo4jClient;

// neo4jClient is injected via the service constructor.
ResultSummary summary = neo4jClient.query("""
        MATCH (p:Person {id: $personId})-[r:KNOWS]->(f:Person {id: $friendId})
        DELETE r
        """)
    .bind(personId).to("personId")
    .bind(friendId).to("friendId")
    .run();

int relationshipsDeleted = summary.counters().relationshipsDeleted();
```

If a matching relationship exists, `relationshipsDeleted()` increases accordingly. `nodesDeleted()` stays `0` because the statement only deletes the edge.

### Deleting a Node Along with Its Adjacent Relationships

```java
import org.neo4j.driver.summary.ResultSummary;
import org.neo4j.driver.summary.SummaryCounters;
import org.springframework.data.neo4j.core.Neo4jClient;

// neo4jClient is injected via the service constructor.
ResultSummary summary = neo4jClient.query("""
        MATCH (p:Person {id: $personId})
        DETACH DELETE p
        """)
    .bind(personId).to("personId")
    .run();

SummaryCounters counters = summary.counters();
int nodesDeleted = counters.nodesDeleted();
int relationshipsDeleted = counters.relationshipsDeleted();
```

`DETACH DELETE` deletes the matched node together with all relationships connected to it. Thus, deleting one node can simultaneously increment both `nodesDeleted()` and `relationshipsDeleted()`. Using `DELETE p` while the node still has relationships causes Neo4j to reject the deletion; use `DETACH DELETE` only when the business logic genuinely permits removing all adjacent edges.

## 7. Counters Are Not the Number of Returned Records or Matched Entities

A query may match many records without creating any new nodes. Conversely, a single query execution can create multiple nodes or relationships via `UNWIND` or multi-element patterns.

Example:

```cypher
UNWIND $names AS name
CREATE (:Person {name: name})
```

If `$names` has four elements, one query execution can create four nodes. `nodesCreated()` returns the number of created nodes, not the number of records returned to the client.

Distinguish the different metrics:

| Metric | Question answered |
|---|---|
| `records.size()` | How many records did the query return? |
| `nodesCreated()` | How many nodes did the query create? |
| `nodesDeleted()` | How many nodes did the query delete? |
| `relationshipsCreated()` | How many relationships did the query create? |
| `relationshipsDeleted()` | How many relationships did the query delete? |
| `propertiesSet()` | How many properties did the query set? |

Do not use returned record counts to report how many nodes or relationships were modified. When you need both, either use a query returning records via `fetch()` with appropriate aggregations, or run a write query without returning records and inspect counters from `ResultSummary`.

## 8. Transactions and What the Summary Means

`ResultSummary` describes the execution result of the statement. Inside a service with an enclosing transaction, a query can succeed and return counters before the service transaction commits:

```java
import org.neo4j.driver.summary.ResultSummary;
import org.neo4j.driver.summary.SummaryCounters;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonImportService {

    private final Neo4jClient neo4jClient;

    public PersonImportService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public GraphWriteReport importPerson(String id, String name) {
        ResultSummary summary = neo4jClient.query("""
                CREATE (:Person {id: $id, name: $name})
                """)
            .bind(id).to("id")
            .bind(name).to("name")
            .run();

        SummaryCounters counters = summary.counters();
        return new GraphWriteReport(
            counters.nodesCreated(),
            counters.nodesDeleted(),
            counters.relationshipsCreated(),
            counters.relationshipsDeleted(),
            counters.propertiesSet(),
            counters.containsUpdates()
        );
    }
}
```

If a subsequent operation causes the transaction to roll back, changes inside the transaction are not committed even though the earlier statement returned a summary. Therefore, counters reflect the query's effect inside the transaction at execution time, not a final commit receipt. When you need to announce durable persistence, publish events or emit confirmation only after the transaction boundary completes successfully.

Do not catch an exception and return a report as if the query succeeded. If the query fails, `run()` throws an exception and there is no valid `ResultSummary` to inspect. Let exceptions propagate across the transaction boundary or translate them into business errors according to application policy.

## 9. Reactive Neo4jClient

With the reactive client, the signature of `run()` differs from the imperative client:

```java
import reactor.core.publisher.Mono;
import org.neo4j.driver.summary.ResultSummary;
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;

// reactiveNeo4jClient is injected via the service constructor.
Mono<ResultSummary> summaryPublisher = reactiveNeo4jClient
    .query("CREATE (:Person {id: $id, name: $name})")
    .bind(personId).to("id")
    .bind(personName).to("name")
    .run();
```

`run()` returns `Mono<ResultSummary>`. The query executes only when the publisher is subscribed to or composed into a subscribed pipeline. Do not call `block()` inside a reactive flow to wait for the result; transform the summary into a DTO directly within the pipeline:

```java
Mono<GraphWriteReport> report = reactiveNeo4jClient
    .query("CREATE (:Person {id: $id, name: $name})")
    .bind(personId).to("id")
    .bind(personName).to("name")
    .run()
    .map(ResultSummary::counters)
    .map(counters -> new GraphWriteReport(
        counters.nodesCreated(),
        counters.nodesDeleted(),
        counters.relationshipsCreated(),
        counters.relationshipsDeleted(),
        counters.propertiesSet(),
        counters.containsUpdates()
    ));
```

The reactive API executes on subscription; merely creating a `Mono` and discarding it will not run the query. Keep the pipeline non-blocking so reactive transactions and backpressure work properly.

## 10. Timing, Plan, and Profile in ResultSummary

Beyond counters, the summary provides diagnostic details:

```java
import java.util.concurrent.TimeUnit;

long availableMs = summary.resultAvailableAfter(TimeUnit.MILLISECONDS);
long consumedMs = summary.resultConsumedAfter(TimeUnit.MILLISECONDS);
```

`resultAvailableAfter` measures server-side time until results are ready; `resultConsumedAfter` measures server-side time to consume all results. For write queries returning no records, these two metrics help observe server processing time, though they do not replace overall application metrics.

To inspect the plan Neo4j intends to use, run `EXPLAIN` and check `summary.queryPlan()`. To inspect actual execution profile metrics, run `PROFILE` in an appropriate environment and check `summary.queryProfile()`. Both APIs return `Optional`, so not every summary includes a plan or profile.

Avoid running `PROFILE` indiscriminately on production write operations: `PROFILE` actually executes the query. For write statements, profile only against controlled data and environments.

## 11. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Cannot retrieve records after `run()` | `run()` is intended for queries not expecting record results | Use `fetch().one()`, `first()`, or `all()` when reading records |
| No `ResultSummary` available | Query threw an exception before completing | Handle exceptions and inspect Cypher, parameters, and constraints |
| `nodesCreated()` is 0 even though query ran | Query only updates properties, `MATCH` found no nodes, or `MERGE` matched an existing node | Inspect all counters and pre-existing data |
| `relationshipsDeleted()` increases when deleting a node | `DETACH DELETE` also deletes adjacent edges | Interpret `nodesDeleted()` and `relationshipsDeleted()` together |
| `nodesDeleted()` is 0 without an error | No node matched the `MATCH` pattern | Check conditions and supplied IDs |
| `propertiesSet()` is larger than the node count | Each node or relationship can have multiple properties set | Interpret each counter by change type rather than assuming it counts nodes |
| `containsUpdates()` is false | Query made no data or schema changes | Verify the query actually writes or matches target data |
| Reactive query does not run | `Mono<ResultSummary>` was not subscribed to or composed | Return the publisher to the caller or wire it into a reactive pipeline |
| Report claims success yet data is missing | Enclosing transaction rolled back after the summary was produced | Confirm durable writes only after the transaction boundary commits |

## 12. Self-Check

1. When should you terminate a `Neo4jClient` query with `run()` instead of `fetch()`?
2. Which package does `ResultSummary` belong to, and when is it returned?
3. Distinguish `nodesCreated()` from the number of records returned by a query.
4. When deleting a relationship while keeping both nodes, which counter should you check?
5. Why can `DETACH DELETE` increment both `nodesDeleted()` and `relationshipsDeleted()`?
6. Does `propertiesSet()` represent the number of updated nodes? Why or why not?
7. What type does reactive `run()` return, and when does the query execute?
8. Why are counters not proof that an enclosing transaction has committed?

`run()` is the choice for statements that do not need records and returns `ResultSummary` to inspect query effects. Use `SummaryCounters` to read created/deleted nodes, relationships, properties, and schema changes; clearly distinguish counters from record counts or matched entity counts. With the reactive client, process `Mono<ResultSummary>` in the pipeline; with enclosing transactions, confirm committed data only after the transaction completes.

## References

- [Spring Data Neo4j — Neo4jClient: retrieving result summaries](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Neo4j Java Driver — ResultSummary API](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/summary/ResultSummary.html)
- [Neo4j Java Driver — SummaryCounters API](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/summary/SummaryCounters.html)
- [Neo4j Java Driver Manual — Explore the query execution summary](https://neo4j.com/docs/java-manual/current/result-summary/)