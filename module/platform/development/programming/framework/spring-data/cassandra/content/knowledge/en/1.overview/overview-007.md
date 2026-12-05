# Synchronous, Asynchronous, and Reactive Models in Spring Data Cassandra

When accessing **Apache Cassandra** from a Spring application, we can execute the same CQL statement under three models: **synchronous/imperative**, **asynchronous**, and **reactive**. They differ mainly in how the calling code waits for results, how results are represented, and how execution flows are organized; all three must still adhere to query-driven table design, partition keys, paging, and Cassandra's consistency model.

This lesson uses **Spring Data Cassandra** to illustrate entity mapping, repositories, `CassandraTemplate`, `AsyncCassandraTemplate`, `ReactiveCassandraTemplate`, and integration with CQL. The goal is to know which model fits each workload type and avoid confusing "non-blocking threads" with "faster Cassandra queries".

## 1. Three Ways to Execute the Same Work

Suppose a service receives a request to read device state by `device_id`. The application must send a statement to Cassandra, wait for the Cassandra cluster to respond, map the row to a Java object, and return the result to the caller.

| Criterion | Synchronous | Asynchronous | Reactive |
|---|---|---|---|
| Typical return value | `DeviceState`, `Optional<DeviceState>`, `List<T>` | `CompletableFuture<T>` | `Mono<T>`, `Flux<T>` |
| Calling thread | Waits until operation completes | Receives a future and can do other work | Builds a pipeline, processes signals upon subscription |
| Spring Data Cassandra API | `CassandraTemplate`, `CassandraRepository` | `AsyncCassandraTemplate`, `AsyncCassandraOperations` | `ReactiveCassandraTemplate`, `ReactiveCassandraRepository` |
| Composing multiple operations | Sequential statements, `try/catch` | `thenApply`, `thenCompose`, `exceptionally` | `map`, `flatMap`, `onErrorResume` |
| Multi-row data | List, Iterator, or paging depending on API | Future of a single result/result set | `Flux` emitting items individually, combined with paging |
| Points to control | Request thread count and wait time | In-flight operations, callbacks, errors, and timeouts | Subscriptions, consumer demand, concurrency, and blocking tasks |

Visualizing the lifecycle of a request:

~~~text
Synchronous:  Request ──> call Cassandra ──[calling thread waits]──> result ──> return
Asynchronous: Request ──> start I/O ──> Future ──[I/O finishes]──> callback
Reactive:     Build Publisher ──> subscribe ──> query ──> onNext/onComplete
                                                          or onError
~~~

None of these models automatically fixes a query with a missing/wrong partition key, an oversized partition, cluster timeouts, or an inappropriate consistency level. The execution model addresses how **the application manages I/O and resources**, whereas the data model addresses how **Cassandra locates and returns data**.

## 2. Shared Data Setup for All Three Models

We have a table storing current state, with exactly one row per device:

~~~sql
CREATE TABLE device_state_by_device (
    device_id uuid PRIMARY KEY,
    status text,
    updated_at timestamp
);

-- Query directly supported by the table via its partition key:
SELECT device_id, status, updated_at
FROM device_state_by_device
WHERE device_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;
~~~

`device_id` is the **partition key**. Cassandra uses this key to locate replicas holding the data; querying by the exact key avoids unnecessary scans. If the requirement changes to "read the 100 newest events of a device", consider a **different table** such as `events_by_device` with partition key `device_id` and a time-based clustering column, rather than calling `findAll()` and filtering in Java.

Entity mapped to the table:

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("device_state_by_device")
public class DeviceState {
    @PrimaryKey("device_id")
    private UUID deviceId;

    @Column("status")
    private String status;

    @Column("updated_at")
    private Instant updatedAt;

    public DeviceState() {}

    public DeviceState(UUID deviceId, String status, Instant updatedAt) {
        this.deviceId = deviceId;
        this.status = status;
        this.updatedAt = updatedAt;
    }

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID deviceId) { this.deviceId = deviceId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Instant getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(Instant updatedAt) { this.updatedAt = updatedAt; }
}
~~~

The following examples assume a configured `CqlSession`, keyspace, and corresponding Spring Data Cassandra beans are already in place. These are **three implementation approaches to compare**, not a requirement that one application must use all three simultaneously. Service snippets omit routine imports to focus on data flow.

## 3. Synchronous: Call and Wait for the Result

With synchronous APIs, the data access method returns only after the driver completes the operation or throws an exception. The calling thread is blocked during that wait.

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.stereotype.Service;

interface DeviceStateRepository
        extends CassandraRepository<DeviceState, UUID> {
}

@Service
class SyncDeviceStateService {
    private final DeviceStateRepository repository;

    SyncDeviceStateService(DeviceStateRepository repository) {
        this.repository = repository;
    }

    public Optional<DeviceState> find(UUID deviceId) {
        return repository.findById(deviceId); // Waits for Cassandra read result.
    }
}
~~~

When template-level access is needed:

~~~java
// cassandraOperations is injected as CassandraOperations.
DeviceState state =
        cassandraOperations.selectOneById(deviceId, DeviceState.class);
// If no row exists, the result may be null.
~~~

`CassandraTemplate` implements `CassandraOperations` and handles mapping CQL rows to entities. Repositories fit CRUD and interface-defined queries; the template fits cases needing `Query`, `Criteria`, query options, or more flexible operations.

**When to choose:** traditional Spring MVC services, small batches, simple operations, moderate loads, or business code that is already sequential. The code is easy to read, straightforward to debug, and handles errors with `try/catch`.

**Trade-off:** each call waiting on I/O occupies the calling thread. If concurrent requests spike, the request thread pool can exhaust before CPU saturates. Growing thread counts indefinitely does not solve the issue and can worsen latency.

## 4. Asynchronous: Receive CompletableFuture and Process on Completion

`AsyncCassandraTemplate` implements `AsyncCassandraOperations`. Instead of returning an entity immediately, the API returns a `CompletableFuture` representing the result that will arrive later.

~~~java
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.data.cassandra.core.AsyncCassandraOperations;
import org.springframework.stereotype.Service;

@Service
class AsyncDeviceStateService {
    private final AsyncCassandraOperations operations;

    AsyncDeviceStateService(AsyncCassandraOperations operations) {
        this.operations = operations;
    }

    public CompletableFuture<Optional<DeviceState>> find(UUID deviceId) {
        return operations.selectOneById(deviceId, DeviceState.class)
                .thenApply(Optional::ofNullable);
    }
}
~~~

If the application has not yet declared a bean for the async interface, you can configure `AsyncCassandraTemplate` from the shared `CqlSession`:

~~~java
@Configuration
class AsyncCassandraConfig {
    @Bean
    AsyncCassandraOperations asyncCassandraOperations(CqlSession session) {
        return new AsyncCassandraTemplate(session);
    }
}
~~~

Import `org.springframework.context.annotation.Configuration`, `Bean`, `com.datastax.oss.driver.api.core.CqlSession`, and `AsyncCassandraOperations`, `AsyncCassandraTemplate` from `org.springframework.data.cassandra.core`. Only add this configuration if the application context does not already supply a matching bean.

Two common transformations:

~~~java
CompletableFuture<DeviceState> future =
        operations.selectOneById(deviceId, DeviceState.class);

// Process value after I/O finishes.
CompletableFuture<String> label = future.thenApply(
        state -> state == null ? "UNKNOWN" : state.getStatus());

// If the next step is also async, use thenCompose to avoid nested futures.
CompletableFuture<String> normalized = label.thenCompose(
        status -> CompletableFuture.completedFuture(status.toLowerCase()));
~~~

Here, `thenCompose` only illustrates the rule for chaining async steps; lowercasing does not genuinely need a new future. In practice, the second step might query another table or call another I/O service.

**Important notes:**

- `CompletableFuture` does not mean "spawn a new thread per query". The Cassandra driver uses asynchronous I/O; avoid heavy computation or blocking calls inside callbacks running on I/O threads.
- Calling `future.get()` or `future.join()` right after creating a future forces the calling thread to **wait again** and forfeits async benefits.
- Exceptions from the task surface when the future completes exceptionally; handle them with `handle`, `exceptionally`, or `whenComplete`, while maintaining proper logging and timeouts.
- Applying an application-level timeout to a future does not guarantee canceling the query already running in Cassandra. Coordinate with driver timeouts and retry management.

**When to choose:** when you want to overlap multiple independent I/O operations, compose steps via futures, or integrate into an application not structured end-to-end around Reactive Streams.

## 5. Reactive: Publishers and Demand-Controlled Streams

Spring Data Cassandra provides `ReactiveCassandraTemplate`/`ReactiveCassandraOperations` and `ReactiveCassandraRepository`, commonly used with Project Reactor:

- `Mono<T>`: emits **0 or 1** value and completes (such as finding an entity by key).
- `Flux<T>`: emits **0 to many** values (such as reading multiple rows from a query).
- `onError` and `onComplete`: represent failures and completion via signals rather than forcing the caller to retrieve results synchronously.

Repository and service example:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

interface ReactiveDeviceStateRepository
        extends ReactiveCassandraRepository<DeviceState, UUID> {
}

@Service
class ReactiveDeviceStateService {
    private final ReactiveDeviceStateRepository repository;

    ReactiveDeviceStateService(ReactiveDeviceStateRepository repository) {
        this.repository = repository;
    }

    public Mono<DeviceState> find(UUID deviceId) {
        return repository.findById(deviceId);
    }
}
~~~

Or using the template:

~~~java
// reactiveOperations is injected as ReactiveCassandraOperations.
Mono<DeviceState> result =
        reactiveOperations.selectOneById(deviceId, DeviceState.class);
// No data found: Mono.empty(), does not emit null.
~~~

A **Spring WebFlux** endpoint can maintain the pipeline from HTTP to Cassandra:

~~~java
@GetMapping("/devices/{id}")
public Mono<ResponseEntity<DeviceState>> find(@PathVariable UUID id) {
    return reactiveService.find(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
}
~~~

Here, the controller injects `ReactiveDeviceStateService reactiveService`; `GetMapping`, `PathVariable`, and `ResponseEntity` come from Spring Web. On the not-found branch, `Mono` completes empty and the endpoint returns HTTP 404.

### 5.1. Subscription and Laziness

For standard reactive read operations, creating a new `Mono` or `Flux` primarily **describes the work**. The query executes when a subscriber subscribes; in WebFlux, the framework handles subscribing to the publisher returned by the controller. Do not call `subscribe()` inside a service "just to trigger it": doing so detaches work from the request lifecycle and makes error propagation, cancellation, and load control difficult.

~~~java
Mono<DeviceState> pipeline =
        reactiveOperations.selectOneById(deviceId, DeviceState.class)
                .map(state -> state); // No value processed until subscribed.
~~~

Each subscription can re-trigger the data access operation. Therefore, do not treat `Mono` as a cached value, and do not blindly retry a write operation without confirming statement idempotency.

### 5.2. Backpressure and Paging Are Not the Same Thing

In Reactive Streams, downstream signals demand for items; upstream can pace emissions according to that demand. On the Cassandra side, the driver generally fetches data **in pages**. `Flux` can emit rows one by one and pull the next page when needed, yet **a `request(1)` signal does not mean a network query fetches only a single row**.

Backpressure helps regulate data consumption flow; it does not fix an overly broad CQL scan, a hot partition, or too many concurrent independent queries. Example:

~~~java
Flux<DeviceState> states = Flux.fromIterable(deviceIds)
        .flatMap(id -> reactiveRepository.findById(id), 8);
// At most 8 lookup queries inside this flatMap run concurrently.
~~~

For the snippet above to run, `deviceIds` is a list of `UUID`s and `reactiveRepository` is `ReactiveDeviceStateRepository`. The number `8` is merely an **illustrative concurrency limit**; measure real loads to choose a value. This issues 8 primary-key lookups, not a single CQL statement reading 8 devices.

**Common mistake:** calling `.block()` on a `Mono` inside a WebFlux request, or calling a blocking library inside `map/flatMap`, can stall the event loop. When integrating a blocking library is unavoidable, you can offload it to a bounded elastic scheduler; that isolates blocking work on separate threads, **it does not turn synchronous Cassandra calls into true non-blocking I/O**.

## 6. Comparing Under a Realistic Load Scenario

Suppose an API must handle 2,000 status reads in a short burst, each by `device_id`, against a cluster with noticeable network latency:

1. **Synchronous:** concise code, easy to reason about; requires enough request threads to hold waiting calls. If the thread pool is small, requests queue up.
2. **Asynchronous:** the application initiates I/O and reacts when `CompletableFuture` completes; can coordinate multiple queries without holding a calling thread blocked per call. Must bound in-flight requests.
3. **Reactive:** fits the WebFlux → service → reactive repository chain well, especially when streaming multiple rows and composing multiple I/O steps with `Mono/Flux`. Requires careful management of subscriptions, concurrency, and streaming.

The three approaches **do not automatically yield identical throughput and latency**: outcomes also depend on data shape, replication, consistency, partition sizes, connection count, timeouts, page size, GC, and cluster contention. Benchmark under realistic load instead of assuming "reactive is always fastest".

## 7. Things You Still Must Get Right in Cassandra

### 7.1. Query-Driven Table Design

Cassandra is not a relational database built for arbitrary queries. The `device_state_by_device` table above is optimized for "what is the state of one device?".

A query such as:

~~~sql
-- Not an efficient access path for the designed table:
SELECT * FROM device_state_by_device WHERE status = 'OFFLINE';
~~~

lacks a valid access path via the partition key. Do not add `ALLOW FILTERING` merely to "make it work" in production; design a separate table serving status queries (with sensible partitioning), or evaluate indexing options based on requirements and data characteristics.

### 7.2. Consistency Level Is Independent of the Execution Model

`LOCAL_ONE` and `LOCAL_QUORUM` define the replica acknowledgment level required for an operation within the local datacenter. They apply across all three models. Choose consistency based on product requirements and replication factor, not based on whether code returns `T`, `Future<T>`, or `Mono<T>`.

For example, Spring Data Cassandra supports declaring consistency on a query method with `@Consistency`:

~~~java
@Consistency(ConsistencyLevel.LOCAL_QUORUM)
Optional<DeviceState> findByDeviceId(UUID deviceId);
~~~

This is an **illustrative signature** in a `CassandraRepository`; import `org.springframework.data.cassandra.repository.Consistency` and `com.datastax.oss.driver.api.core.ConsistencyLevel`. For the sample table, `findById(deviceId)` already covers the lookup, and consistency can be configured at the statement/driver level where appropriate. Higher consistency levels can increase cost and latency; they do not turn arbitrary multi-statement sequences into ACID transactions.

### 7.3. Paging Moves Forward via Paging State

Cassandra uses **paging state** instead of arbitrary `OFFSET` pagination as in many relational databases. With a synchronous repository:

~~~java
Slice<DeviceState> first =
        repository.findAll(CassandraPageRequest.first(20));

if (first.hasNext()) {
    Slice<DeviceState> next =
            repository.findAll(first.nextPageable());
}
~~~

`CassandraPageRequest` belongs to `org.springframework.data.cassandra.core.query`, while `Slice` belongs to `org.springframework.data.domain`. This example only illustrates the `Slice` and paging-state API; **do not use `findAll` to scan an entire large table in a production API**. In real queries, scope by partition key and use `Slice`/paging state on that query. Reactive variants can return `Mono<Slice<T>>` for paginated queries.

### 7.4. Timeouts, Retries, Paging, and Operational Observability

- Set timeouts aligned with SLAs and Cassandra driver configuration; distinguish HTTP/request timeouts from statement timeouts.
- Retry only when an operation is confirmed safe/idempotent, avoiding query storms when the cluster is overloaded.
- Cap total concurrent operations. Asynchronous/reactive code can spike in-flight queries rapidly if left unbounded.
- Keep `fetch size` small enough to restrain memory growth, yet not so small as to inflate network round-trips; measure per query.
- Monitor **p50/p95/p99 latency**, timeouts, active operations, queues, thread utilization, and Cassandra metrics (read latency, tombstones, hot partitions). Compare under equivalent configuration and input load.

## 8. Choosing the API by Use Case

| Case | Suitable Starting Choice | Reason |
|---|---|---|
| Existing Spring MVC app, small linear queries | `CassandraRepository` or `CassandraTemplate` | Readable code, natural fit for blocking handlers |
| Service handling multiple independent I/O calls without Reactor | `AsyncCassandraTemplate` | Easy to compose `CompletableFuture`, avoids direct thread waiting |
| Non-blocking Spring WebFlux API end-to-end | `ReactiveCassandraRepository` or `ReactiveCassandraTemplate` | Keeps `Mono/Flux` flows across all layers |
| Custom CQL queries requiring statement and mapping control | Template or driver at the right level | Flexible statement/consistency/paging settings |
| Reading many rows from a well-designed partition | Paged API; consider `Flux` when streaming is needed | Controls memory footprint and consumption pace |

**Practical rule:** choose a model consistent with your application stack, and do not mix blocking calls into reactive pipelines without a clear reason. Measure latency, in-flight query counts, and resource usage before tuning concurrency or switching models.

## 9. Self-Check

1. A WebFlux endpoint uses `ReactiveCassandraRepository` but calls `.block()` before returning a response. What can happen when many requests arrive concurrently?
2. What type does `AsyncCassandraTemplate.selectOneById(...)` return, and why does calling `.join()` immediately afterward sacrifice much of its benefit?
3. If you need to "fetch the latest events by `device_id`", why does designing partition/clustering keys matter more than choosing `Flux` over `List`?
4. Does `Flux` backpressure alone guarantee a slow consumer cannot overload Cassandra? What about concurrency limits and fetch size?
5. When switching from synchronous to reactive, does Cassandra's read/write consistency level change automatically? Why or why not?

**Answer hints:** (1) blocking can stall the event loop; (2) `CompletableFuture<T>`, `.join()` blocks the thread; (3) keys determine data placement and access ordering; (4) no, you still need query limits and paging; (5) no, consistency is an operational property of the query/driver.

## References

- [Spring Data Cassandra – Persisting Entities (Template API)](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Spring Data Cassandra – Reactive Infrastructure](https://docs.spring.io/spring-data/cassandra/reference/cassandra/reactive-cassandra.html).
- [Spring Data Cassandra – Cassandra Repositories and paging](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html).
- [Spring Data Cassandra – Query Methods and consistency](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html).
- [Spring Data Cassandra – AsyncCassandraOperations API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/AsyncCassandraOperations.html).
