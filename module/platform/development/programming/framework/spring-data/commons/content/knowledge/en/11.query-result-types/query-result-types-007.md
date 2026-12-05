# CompletableFuture with @Async Within Supported Scope

A repository query can take time waiting on the storage system. If the module supports asynchronous queries, a method can return `CompletableFuture<T>` and use `@Async` to offload the work to a Spring executor.

The critical thing is understanding the result accurately: the caller receives a future to track completion, while the query work runs elsewhere. For queries using JDBC/JPA, the worker thread can still block while waiting on the database. This is not an automatic switch to reactive data access.

Within Spring Data Commons, `CompletableFuture` is a result wrapper type that must be placed within the contract of the specific module. Not every repository, store, return-type combination, or method supports it identically.

After this lesson, you should be able to:

- Distinguish the result wrapper type, the `@Async` mechanism, and the store's execution capabilities.
- Configure a bounded executor for supported queries.
- Compose future processing steps without blocking unnecessarily.
- Handle errors, timeouts, and task rejections properly.
- Identify which thread holds transactions, JPA data, and contexts.
- Choose service-layer async wrapping when the module does not directly support the repository return type.

## 1. Three Components Doing Three Different Jobs

| Component | Responsibility | Does not guarantee on its own |
|---|---|---|
| `CompletableFuture<T>` | Represents a result that will complete; allows composing processing steps | That work already ran on another thread |
| `@Async` and Spring infrastructure | Intercepts calls via proxy, submits tasks to an executor | That the store uses non-blocking I/O |
| Spring Data module | Creates the query, binds parameters, executes, and maps results | That every wrapper type is supported |

Merely changing the return type from `List<Customer>` to `CompletableFuture<List<Customer>>` is not enough to create a contract-compliant asynchronous query.

Conversely, placing `@Async` on a regular method while invoking it directly on an object without going through a proxy also does not trigger the executor.

### 1.1. Conditions to Verify

Before using directly on a repository, determine:

1. Whether the module and version support asynchronous query methods.
2. Whether the specific return type is supported.
3. Whether `@Async` processing infrastructure is enabled.
4. Whether calls go through a Spring-managed bean/proxy.
5. Whether an appropriate executor has been chosen and configured.
6. Whether the query signature, mapping, and store conditions remain valid.

A future cannot fix a mis-derived method name, an unmappable projection, or a query not implemented by the module.

## 2. Asynchronous Differs from Reactive

For a JPA repository using blocking queries, the flow can be pictured as follows:

```text
Caller thread:
  call repository proxy
      → submit task
      → receive CompletableFuture
      → continue doing other work

Executor worker thread:
  pick up task
      → invoke JPA/JDBC query
      → wait for database
      → map results
      → complete future
```

The caller is freed from waiting directly, yet the system still occupies a thread for the blocking query work.

A reactive repository using `Mono` or `Flux` has a different execution contract, signaling mechanism, and demand-control (backpressure) mechanism. Do not add `@Async` to a reactive repository and treat it as the standard way to "enable reactive".

| Characteristic | Async with blocking queries | Appropriate reactive repository |
|---|---|---|
| Typical result type | `CompletableFuture<T>` | `Mono<T>`, `Flux<T>` |
| Primary mechanism | Offload task to executor | Reactive signal chain and appropriate driver |
| Query waiting thread | Worker can still block | Per non-blocking mechanism of corresponding infrastructure |
| Demand regulation | Future provides no per-element backpressure | Has associated reactive contract |
| Multi-element data | One future may hold an entire list | Can emit multiple elements over the stream |

`CompletableFuture<List<T>>` is a list result completed as a single value. It does not emit individual records on demand from the receiver.

## 3. Enabling @Async and Choosing a Bounded Executor

The example below illustrates Spring configuration for an executor dedicated to query tasks. The numbers are only for learning the mechanism, not an optimal configuration for every application.

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncQueryConfiguration {

    @Bean("repositoryQueryExecutor")
    public ThreadPoolTaskExecutor repositoryQueryExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("repository-query-");

        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );

        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);

        return executor;
    }
}
```

The `ThreadPoolTaskExecutor` bean's lifecycle is managed by Spring; there is no need to call `initialize()` manually in this configuration method.

### 3.1. Meaning of the Limits

- `corePoolSize`: core thread count per the pool's mechanics.
- `maxPoolSize`: maximum level the pool can scale up to.
- `queueCapacity`: number of tasks waiting in the bounded queue.
- `threadNamePrefix`: helps identify threads when observing.
- Rejection policy: defines what happens when no more tasks can be accepted.
- Shutdown settings: support graceful termination with a bounded wait time.

With `ThreadPoolExecutor` mechanics, tasks can be queued once core threads are busy; the pool does not necessarily scale immediately to maximum threads. Looking at `maxPoolSize` alone is insufficient to infer actual concurrency.

Shutdown wait duration is not a query timeout. The two settings solve two different problems.

### 3.2. Why Name the Executor?

```java
@Async("repositoryQueryExecutor")
```

This name explicitly states where the task goes. If an application has multiple executors, do not rely on guessing the default executor.

An executor for blocking queries must also be sized together with the connection pool and database limits. Adding more workers does not give the database extra processing capacity.

## 4. Repository Example in a Supporting JPA Context

The following example is placed in Spring Data JPA with supported asynchronous query methods. Suppose entity `Customer` has properties `id`, `tenantId`, `email`, and `active`; connections, mapping, and repository scanning are already configured.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.scheduling.annotation.Async;

public interface AsyncCustomerRepository
        extends JpaRepository<Customer, Long> {

    @Async("repositoryQueryExecutor")
    CompletableFuture<List<Customer>> findByTenantIdAndActiveTrue(
        String tenantId
    );
}
```

Call from another bean via the injected repository:

```java
CompletableFuture<List<Customer>> pending =
    repository.findByTenantIdAndActiveTrue(tenantId);

// Caller can continue independent work here.
```

Points to read accurately:

- `findByTenantIdAndActiveTrue` must still derive a valid query.
- `tenantId` is still a business criterion that must be passed correctly.
- `@Async` selects the executor.
- `CompletableFuture` wraps the result and completion status.
- `List<Customer>` is the query's result data shape, not a reactive stream.

Do not copy this signature verbatim to another module simply because that module also extends `Repository`.

### 4.1. Cardinality and Empty Values Still Require a Contract

With a supported list result type, having no matching elements is normally represented by an empty list per the repository collection contract.

For a single-result method such as `CompletableFuture<Customer>`, check the repository's rules for no results, more than one result, and nullability. A future does not add `Optional` semantics on its own, nor does it turn a multiple-result error into a valid choice.

Nested wrapper combinations like `CompletableFuture<Optional<Customer>>` must be verified against the specific module and version before use. Do not assume any wrapper types can be nested arbitrarily.

## 5. Composing Results Without Waiting Immediately at the Caller

A future is useful when the caller can hand it to an async-capable layer or compose subsequent steps.

```java
CompletableFuture<List<Customer>> pending =
    repository.findByTenantIdAndActiveTrue(tenantId);

CompletableFuture<Integer> resultSize =
    pending.thenApply(List::size);
```

This example only illustrates transforming the future's result type. If business logic only needs a count, use an appropriate count query instead of loading every entity just to take the list size.

### 5.1. Commonly Used Operators

| API | When it runs | Role |
|---|---|---|
| `thenApply` | When the previous step succeeds | Transforms value `T` into `U` |
| `thenCompose` | When the previous step succeeds | Chains a step that itself returns a future, avoiding nested futures |
| `thenCombine` | When two required results both succeed | Combines two values |
| `whenComplete` | On success or failure | Observes result/error |
| `exceptionally` | On failure | Converts error to a fallback value or throws another error |
| `handle` | On success or failure | Transforms both outcomes into a new result |

Every call that creates or returns a stage must be used properly. Do not assume an error inside a callback will be handled just because you hold a reference to the original future.

For example, if `thenApply` throws an error during transformation, the resulting future from `thenApply` fails; the preceding query future may have completed normally.

### 5.2. `thenApply` Does Not Pin the Callback Thread

A callback without the `Async` suffix may run on the thread completing the future, or on the thread registering the callback if the result is already available. Do not write logic assuming it always runs on an HTTP thread or always on a specific worker.

For `thenApplyAsync` variants, distinguish:

- No executor passed: uses `CompletableFuture`'s default executor, usually `ForkJoinPool.commonPool()`.
- Executor passed: uses the specified executor for that step.

The `@Async` executor bean does not automatically become the executor for every callback with an `Async` suffix.

If CPU-heavy report formatting is needed after fetching DTOs, you can choose an appropriate executor for the formatting step. Do not let a callback access a lazy association expecting it to still be inside the query transaction.

### 5.3. Waiting on a Group of Futures Does Not Create a Concurrency Limit

Suppose `first` and `second` are two `CompletableFuture<List<CustomerSummary>>` instances already created for two independent tasks:

```java
CompletableFuture<Integer> totalSize =
    CompletableFuture.allOf(first, second)
        .thenApply(ignored ->
            first.join().size() + second.join().size()
        );
```

Inside this callback, `join()` only reads results that have already completed normally, because `thenApply` runs after `allOf` succeeds.

However:

- `allOf` does not collect values into a list by itself.
- One failing child future can cause the group future to complete exceptionally.
- It does not automatically cancel other queries when one query fails.
- It does not limit how many tasks have been submitted.
- Running two queries concurrently does not create a shared transaction or shared snapshot.

Submitting thousands of queries and calling `allOf` is not a load-throttling mechanism.

## 6. `get` and `join`: Where the Caller Begins Blocking

```java
List<Customer> rows = pending.join();
```

This call blocks the current thread until the future completes. If performed immediately after calling the repository, the caller still waits while another worker executes the query.

| Call | Waiting behavior | Notable errors |
|---|---|---|
| `get()` | Waits for result | `InterruptedException`, `ExecutionException` |
| `get(timeout, unit)` | Bounded wait | Adds `TimeoutException` |
| `join()` | Waits for result | Usually wraps errors in `CompletionException` |
| Cancelled future | No normal result | May receive `CancellationException` |

`join()` is not a non-blocking version of `get()`. The key differences are how exceptions are represented and the API contract.

If a thread catches `InterruptedException` without rethrowing it, handle interruption policy appropriately, typically including restoring the interrupt flag. Do not turn every wait error into an empty list.

Waiting can make sense at a boundary that must be synchronous. Still, clarify the benefit of offloading the query to an executor if the caller immediately stands waiting anyway.

## 7. Errors Can Occur Before and After Receiving the Future

### 7.1. Errors Before the Task Is Accepted

A bounded executor can reject tasks. When configured to reject via exception, the call through the proxy can throw immediately at submission time, such as `TaskRejectedException`.

In that case, you cannot assume you already have a future to attach `exceptionally` to.

Similarly, a configuration error or query-creation error can be detected during repository initialization or before work reaches a worker.

### 7.2. Errors Inside Asynchronous Work

If the task has started and the query fails, the future can complete exceptionally. Data errors, connection errors, driver-level timeouts, or result-mapping errors can all take this path.

When reading via `get()` or `join()`, inspect the underlying cause inside the wrapper rather than only recording the name `ExecutionException` or `CompletionException`.

### 7.3. Observation Differs from Recovery

`whenComplete` can be used to observe results and errors. An observation callback must also be written carefully: if it throws an exception, the returned stage can be affected.

`exceptionally` and `handle` have the ability to turn a failure into a success with an alternate value. That must fit business logic.

Example to avoid unless intentional:

```java
CompletableFuture<List<Customer>> recovered =
    pending.exceptionally(error -> List.of());
```

This snippet can turn "database is failing" into "no matching customers". The two situations do not share the same meaning.

A fallback value from a cache can be valid if the API defines it clearly, yet fallback data must be distinguished from normal query results.

For `@Async` methods returning a future, task errors must be observed through the future. Do not expect the exception handling mechanism for `void @Async` methods to replace observing the future.

## 8. Timeout Does Not Mean Canceling the Database Query

Three operations that are easily confused:

| API | What changes | What must not be inferred |
|---|---|---|
| `get(2, SECONDS)` | Waiting thread stops waiting when expired | That the future failed or the query stopped |
| `orTimeout(2, SECONDS)` | Future completes exceptionally if unfinished when expired | That the JDBC statement was canceled |
| `completeOnTimeout(fallback, 2, SECONDS)` | Future completes normally with the fallback value when expired | That the source task stopped or no data actually existed |

For example, on Java versions supporting this API:

```java
import java.util.concurrent.TimeUnit;

CompletableFuture<List<Customer>> pending =
    repository.findByTenantIdAndActiveTrue(tenantId);

pending.orTimeout(2, TimeUnit.SECONDS);
```

`orTimeout` mutates that future itself and returns it; it is not merely a timed wait by one caller. Upon expiration, the underlying query work may continue occupying a worker and a connection.

Time spent waiting in the queue also counts toward the deadline the caller is tracking. Distinguish:

- Time waiting for the task to start.
- Time acquiring a connection.
- Query execution time.
- Mapping and subsequent processing time.
- Overall deadline of the business call.

To bound work at the data layer, examine query timeouts, transaction timeouts, driver timeouts, or cancellation mechanisms supported by the specific infrastructure.

### 8.1. `cancel(true)` Is Not Proof That SQL Stopped

```java
pending.cancel(true);
```

For `CompletableFuture`, do not treat the `true` argument as a guarantee that the worker will be interrupted and the running query canceled. The cancelled state of the future and the state of the query task are two separate things to verify.

If you retry immediately after a timeout while the old query is still running, actual load can increase further. For write operations, you must also consider indeterminate outcomes and idempotency; a caller-side timeout does not prove the transaction rolled back.

## 9. Transactions Do Not Automatically Follow a Future to Another Thread

In Spring's standard synchronous transaction model, transaction resources are bound to the executing thread. A caller currently holding `@Transactional` does not automatically propagate that transaction to an `@Async` worker.

```text
Caller thread:
  transaction A is active
      → call async repository
      → continue or end transaction A

Worker thread:
  execute query under the transaction boundary of that task itself
```

Do not think of a future as a "handle" that keeps the caller's transaction alive until the result arrives.

### 9.1. JPA Entity Lifecycles Are Not Extended Either

A completed future containing entities does not mean the persistence context remains open. After the query/transaction boundary ends, a callback accessing lazy associations can fail or trigger unexpected behavior.

Even if the callback happens to run on the same worker that ran the query, the transaction may have already ended before the callback runs.

If results need to cross thread boundaries or application boundaries, design appropriate DTOs/projections. When associations must be read, fetch the data and convert within a defined read boundary.

### 9.2. Two Async Queries Do Not Form a Shared Transaction

Running two queries in parallel and using `thenCombine` does not provide:

- The same persistence context.
- The same JDBC connection.
- The same data snapshot.
- Atomicity if one operation succeeds and the other fails.

If business logic requires unit-level consistency, design transaction boundaries per requirements instead of merely combining futures.

## 10. Wrapping Asynchrony in a Service with Clear Boundaries

When a module does not directly support a repository signature returning `CompletableFuture`, or when transaction and DTO conversion control is needed, you can keep the repository synchronous and offload the service work to an executor.

This is an application-layer design, not a way to add asynchronous query method support to the module.

The following example remains in a JPA context. Types are shown as standalone snippets; a real project needs appropriate packages, entities, and configuration. Parts using `record` and `Stream.toList()` assume Java 17 or higher.

### 10.1. Synchronous Repository

```java
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerReadRepository
        extends JpaRepository<Customer, Long> {

    List<Customer> findByTenantIdAndActiveTrue(String tenantId);
}
```

### 10.2. DTO Holding Data to Return

```java
public record CustomerSummary(Long id, String email) {
}
```

### 10.3. Bean Reading Data Inside a Transaction

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerReadService {

    private final CustomerReadRepository repository;

    public CustomerReadService(CustomerReadRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<CustomerSummary> loadActive(String tenantId) {
        return repository.findByTenantIdAndActiveTrue(tenantId)
            .stream()
            .map(customer -> new CustomerSummary(
                customer.getId(),
                customer.getEmail()
            ))
            .toList();
    }
}
```

### 10.4. Bean Offloading Work to an Executor

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class AsyncCustomerFacade {

    private final CustomerReadService readService;

    public AsyncCustomerFacade(CustomerReadService readService) {
        this.readService = readService;
    }

    @Async("repositoryQueryExecutor")
    public CompletableFuture<List<CustomerSummary>> loadActive(
        String tenantId
    ) {
        List<CustomerSummary> summaries =
            readService.loadActive(tenantId);

        return CompletableFuture.completedFuture(summaries);
    }
}
```

A caller in another bean invokes the injected `AsyncCustomerFacade` bean:

```java
CompletableFuture<List<CustomerSummary>> result =
    asyncCustomerFacade.loadActive(tenantId);
```

Flow:

```text
Caller
  → AsyncCustomerFacade proxy submits task
      → worker runs loadActive
          → CustomerReadService proxy starts read transaction
              → synchronous repository queries
              → constructs DTOs
          → transaction ends
      → completes future with DTOs
```

Two beans clarify two boundaries: thread handoff and transaction. DTOs are constructed before leaving the data-reading boundary.

`CompletableFuture.completedFuture(...)` does not spawn threads. In the example, `@Async` through the proxy is what offloads work to the executor; the inner method returns an already-completed future so the async infrastructure fulfills the contract.

Do not use another `@Async` repository inside this facade and call `join()` on it. The design here deliberately calls a synchronous repository from the worker.

## 11. Proxies and Context: Calls Must Follow the Right Path

### 11.1. Self-Invocation Does Not Trigger the Default @Async Proxy

If inside the same object you have:

```java
this.loadActive(tenantId);
```

a direct call does not go through the async proxy in the default proxy model. Having the annotation on the method is insufficient to offload work to a worker in that case.

Similarly, manually creating an object with `new` and calling a method bypasses Spring-managed bean proxy infrastructure.

Designing a facade invoked from another bean makes proxy traversal explicit. Transaction boundaries likewise require calls through the corresponding infrastructure; do not just add annotations and ignore how the bean is called.

### 11.2. ThreadLocal Does Not Automatically Become Context for Every Task

The following data must be considered when switching threads:

- Tenant or access-scope information.
- Security context.
- Correlation IDs and logging MDC.
- Locale or request-specific values.
- Thread-bound transaction resources.

Do not assume every `ThreadLocal` on the caller automatically appears in the executor. You can pass needed data as parameters or use an appropriate propagation mechanism, such as a task decorator for the relevant context.

Do not pass an `EntityManager`, active connection, or entity being modified concurrently into multiple tasks as though they were thread-safe data. Passing identifiers or independent input values is usually much easier to control.

When passing `tenantId`, the value source must match the authorization context of the call. Offloading to a worker must not lose data-scoping conditions.

## 12. Bounding Load and Avoiding Self-Deadlocking the Executor

### 12.1. Workers, Queues, and Connection Pools Must Be Considered Together

If many workers are simultaneously waiting for connections, more threads will not make queries faster. It can increase hanging tasks, memory, and latency.

A queue does not create extra processing capacity either. A very long queue can cause callers to time out before work even starts, while older work keeps consuming resources.

When designing, examine:

- Active running queries and connection wait time.
- Busy worker count, queue depth, and rejected task count.
- Query execution latency and total latency.
- Number of tasks spawned per request or per job.
- Database limits and load from other threads.

There is no per-element backpressure from `CompletableFuture`. The application must define concurrency limits and overload behavior itself.

### 12.2. Waiting on Child Tasks in the Same Pool Can Deadlock

Suppose a pool has four workers. All four are running outer tasks. Each task submits an async query into that very same pool and calls `join()`.

```text
4 workers:
  all waiting on child futures

Queue:
  holds child queries waiting for a worker

Result:
  no workers remain to run the work the workers are waiting on
```

This is a work-allocation problem, not a query syntax bug. Increasing timeouts does not fix the root cause.

It can be avoided by having only one async boundary for blocking work, like the facade calling a synchronous repository, or by composing futures without holding a worker blocked on child tasks.

### 12.3. `commonPool` Does Not Automatically Know Application Query Limits

Using `CompletableFuture.supplyAsync(...)` without passing an executor picks Java's default executor mechanism. It does not use the configured `repositoryQueryExecutor` bean and does not propagate the caller's transaction.

If you intentionally choose this approach, design the executor, context, transactions, and error tracking yourself. Do not use it as an equivalent replacement for calls through Spring's `@Async`.

## 13. Choosing an Async Boundary Based on Requirements

| Situation | Option to consider |
|---|---|
| Module supports async query methods and matching signature | Use `@Async` with a future type supported by the module |
| Only synchronous repository exists or transaction/DTO control is needed | Wrap work in an async service calling a clearly bounded synchronous read |
| Data access infrastructure is already reactive | Keep the appropriate reactive contract; avoid wrapping arbitrarily with async |
| Caller must wait immediately and has no independent work | Consider a synchronous query with a simpler contract |
| Multiple queries need one consistent transaction | Design one transaction unit before deciding to run in parallel |
| Query is too slow or returns too much data | Optimize query, projection, indexes, and data limits alongside executor design |

Asynchronous query methods are a capability to verify per module and version. Seeing `CompletableFuture` in general documentation is insufficient proof that a module supports every CRUD method, query, projection, or nested wrapper.

A future is also in-process application state, not a durable job record. If the requirement is a job that must survive process restarts, a separate job-management design is needed.

## 14. Diagnosing and Verifying in Real Projects

### 14.1. Observe the Right Execution Points

When verifying, identify:

- The thread invoking the proxy.
- The thread running the query/work body.
- Which executor received the task.
- Where the transaction starts and ends.
- Where the result-handling callback runs.

A callback running on the caller thread does not prove `@Async` is broken: if the future completed before the callback was registered, a callback without the `Async` suffix can run immediately on the registering thread.

Similarly, do not write tests asserting `future.isDone()` must be `false` immediately after the call. Very fast work can complete before the caller checks status.

### 14.2. Distinguishing Errors by Symptom

| Symptom | What to check |
|---|---|
| Work runs directly on caller | `@EnableAsync`, managed bean, self-invocation, and proxy |
| Query is not created | Module, future signature, query name, and mapping |
| No future received due to immediate call exception | Executor rejection or pre-submission error |
| Future completes exceptionally | Query cause, connection, conversion, or callback |
| Database stays busy after timeout | Future timeout differs from data-layer timeout/cancellation |
| Lazy loading error in callback | Transaction/persistence context already ended |
| Workers waiting with no progress | Child tasks in the same pool blocked on `join/get` |
| Tenant or logging context missing | Parameter passing and context propagation |
| Works under low load, latency spikes under high load | Queue, workers, connection pool, and concurrency limits |

### 14.3. Verify the Contract Instead of Just Type Names

A useful scenario suite in real projects:

1. Successful query and empty-result query.
2. Failed query, ensuring errors are not turned into empty results.
3. Overloaded executor, observing how calls are rejected.
4. Caller timeout, inspecting future status and underlying source work.
5. DTO built inside the read boundary without depending on lazy loading in callbacks.
6. Multiple independent calls, checking resource limits and properly scoped data.
7. Application shutdown while tasks remain, verifying wait policy and handling of unfinished work.

A mock repository returning pre-built `CompletableFuture.completedFuture(...)` is useful for testing composition logic, yet it does not prove `@Async` proxies, transactions, or the store's query creator work correctly.

## 15. Practice Exercises

### Exercise 1: Does the Return Type Spawn a Thread?

A method returns:

```java
return CompletableFuture.completedFuture(loadSynchronously());
```

There is no `@Async`, and no executor is used in the call. Does `loadSynchronously()` automatically run on another thread?

**Solution Hint:** No. Java must evaluate the argument `loadSynchronously()` before creating the completed future. Offloading work requires an actual async execution mechanism; in this lesson's service example, that is a call through an `@Async` proxy.

### Exercise 2: Calling `join` Immediately After the Query

The caller invokes an async repository and immediately calls `join()`. What happens?

**Solution Hint:** The caller blocks while the worker executes the query. The return type is still a future, yet the caller gains no benefit from continuing other work or returning asynchronously to a supporting layer. Adding workers does not make the query faster.

### Exercise 3: Caller's Transaction

A `@Transactional` service modifies data and then calls an async repository before the caller's transaction commits. Is the worker guaranteed to read the uncommitted changes?

**Solution Hint:** No. A synchronous transaction bound to the caller's thread does not propagate to the worker. Data visibility depends on commits, isolation levels, and separate query boundaries; a future does not provide a shared-transaction read guarantee.

### Exercise 4: Two-Second Timeout

The caller sets `orTimeout(2, SECONDS)`. After two seconds the future reports a timeout, yet the database continues running the query for several more seconds. Is this a contradiction?

**Solution Hint:** No. The future was completed exceptionally on deadline, whereas canceling data work is a separate mechanism. Configure and verify timeouts at the appropriate query/driver layer; do not infer from future state that resources were released.

### Exercise 5: Four Workers Waiting on Four Child Tasks

A fixed pool of four workers has four running tasks. Each task submits a child query into the same pool and calls `join()`. Why can the system hang?

**Solution Hint:** All workers are waiting; the child queries in the queue have no available worker to run them. Remove nested waiting or keep only a single async boundary for blocking work.

### Exercise 6: Module Without Future Support on Repositories

A module only provides synchronous query methods. Can you claim the module supports asynchronous query methods by wrapping it in an `@Async` service?

**Solution Hint:** No. That is application-layer asynchrony. It can be an appropriate design, yet the repository still executes under a synchronous contract; the service takes responsibility for the executor, transaction, context, and future.

## 16. Key Takeaways

- `CompletableFuture` wraps status/result; it does not create asynchronous work on its own.
- `@Async` requires enabled infrastructure and calls passing through an appropriate proxy.
- Async repository signatures must actually be supported by the module and version in use.
- Offloading JPA/JDBC queries to a worker can still involve blocking I/O, bounded by workers and connections.
- `join/get` blocks the caller; callbacks and executors must be designed deliberately.
- Future timeout/cancel does not prove the query was canceled or the transaction rolled back.
- Caller transactions and contexts do not automatically transfer to workers.
- When boundary control is needed, an async service can invoke a transactional synchronous read and return DTOs.
