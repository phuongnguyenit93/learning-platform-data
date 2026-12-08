# Reading Real Requirements and Explaining Operator Choices, Lifecycle, and Load Limits

A good reactive pipeline starts from business and operational requirements. Given the same `Flux` source, we might choose `concatMap`, `flatMap`, or `flatMapSequential`; each choice produces different behavior for ordering, concurrency, memory, and cancellation. Choosing an operator out of habit can cause out-of-order processing, excessive concurrent requests, or continued work after a client disconnects.

This exercise places you in the role of designing an order-import service. You will read requirements, translate them into testable contracts, select operators, define transaction boundaries, describe subscription lifecycles, and set load limits. Then you will verify those decisions using `StepVerifier`.

## 1. Problem Statement: Streaming Order-Import Service

A partner sends a stream of order rows to a WebFlux endpoint. Each row must be validated, enriched by looking up product details from an HTTP service, and persisted to a database using R2DBC. The endpoint returns a stream of `ImportResult` items corresponding to each row.

The product and operations teams specify the following requirements:

| Category | Requirement |
| --- | --- |
| Input | Read rows as a stream; one job has at most 20,000 rows and a maximum request body of 10 MB |
| Cardinality | Each row produces exactly one result: `SAVED`, `REJECTED`, or `LOOKUP_TIMEOUT` |
| Ordering | Returned results must follow the input row order |
| Concurrent I/O | At most 8 active product lookups per job |
| Timing | Each product lookup has a 2-second timeout |
| Validation | Invalid rows are rejected without calling the product service |
| Database | Each valid row is saved in its own reactive transaction |
| Infrastructure errors | Database errors or HTTP service errors not classified as timeouts must fail the job and propagate to the caller |
| Slow consumer | Do not collect all 20,000 results into a `List`; respect downstream demand |
| Cancellation | When the client cancels the subscription, stop accepting new rows, cancel active I/O if supported by adapters, and release resources |
| Re-runnability | A job can be resumed or safely resubmitted; do not create duplicate records when an earlier request had an ambiguous outcome |

This is the direct contract for the exercise. Do not drop the ordering requirement or turn infrastructure errors into success results merely to keep the pipeline running.

Each row yields one result when it reaches a business branch. If an infrastructure error terminates the job, the stream may emit results only for the processed portion and then terminate with `onError`; do not fabricate dummy results for unprocessed rows.

## 2. Translating Requirements into Technical Decisions

Before writing code, complete the decision table below. The final column explains the rationale to include in your submission:

| Question | Decision to make |
| --- | --- |
| How many results does one row produce? | Choose `Mono<ImportResult>` or `Flux<ImportResult>` for the per-row processing function |
| How many results does one job produce? | Choose the return type of the overall pipeline |
| How is order preserved when I/O finishes at different speeds? | Choose among `concatMap`, `flatMap`, and `flatMapSequential` |
| Where is concurrent HTTP call volume bounded? | Choose appropriate concurrency and prefetch settings |
| What scope does the timeout cover? | Only the HTTP lookup or the entire job |
| Which errors become business results? | Distinguish validation, timeout, and infrastructure errors |
| What does the transaction wrap? | Choose transaction start/end boundaries |
| What happens when the client cancels? | Describe cancellation, in-flight I/O, and already-committed records |
| How is system-wide load bounded? | Distinguish per-job limits from application-wide bulkheads/rate limits |

State your assumptions explicitly. For example, `ImportResult` is one value per row even when rejected; thus the per-row publisher must emit exactly one result across expected business cases.

## 3. Determining Cardinality and Return Types

One input row is processed into one result:

~~~java
Mono<ImportResult> processOne(ImportRow row);
~~~

An entire job may contain many rows and therefore returns:

~~~java
Flux<ImportResult> importRows(Flux<ImportRow> rows);
~~~

`Mono` fits per-row processing because it emits at most one result. `Flux` fits the entire job because it emits multiple results sequentially over time. Do not call `collectList()` at the end of the pipeline to turn the whole job into `Mono<List<ImportResult>>`: doing so forces the application to hold every result until the job finishes and breaks slow-consumer streaming.

A row failing validation still needs an `ImportResult` with status `REJECTED`, rather than `Mono.empty()`. Returning empty prevents consumers from distinguishing a rejected row from a row missing in the stream.

## 4. Choosing Operators for Ordering and Concurrency

Three common options have different semantics:

| Operator | Concurrency | Output order | Best suited when |
| --- | --- | --- | --- |
| `concatMap` | One inner publisher at a time | Preserves source order | Sequential processing or dependent operations are required |
| `flatMap` | Can run concurrently up to configured limit | Order in which inner publishers emit results | Order does not matter and throughput is prioritized |
| `flatMapSequential` | Subscribes to inner publishers concurrently up to limit | Preserves source order | Concurrency is needed while responses must follow input order |

For this problem, rows are processed independently, yet results must match source order. Using `flatMapSequential` across the entire job alone could buffer many completed results behind a single slow row. To also bound buffered items, divide the source into pages of up to 64 rows, process one page at a time, and run up to 8 rows concurrently within each page:

~~~java
import java.time.Duration;

private static final int PAGE_SIZE = 64;
private static final int MAX_IN_FLIGHT_LOOKUPS = 8;
private static final int INNER_PREFETCH = 1;
private static final Duration MAX_PAGE_WAIT =
    Duration.ofMillis(100);

Flux<ImportResult> importRows(Flux<ImportRow> rows) {
    return rows
        .bufferTimeout(PAGE_SIZE, MAX_PAGE_WAIT)
        .concatMap(page ->
            Flux.fromIterable(page)
                .flatMapSequential(
                    this::processOne,
                    MAX_IN_FLIGHT_LOOKUPS,
                    INNER_PREFETCH
                ),
            1
        );
}
~~~

`bufferTimeout` creates pages of up to 64 rows and flushes after 100 ms if a page is not yet full. `concatMap(..., 1)` processes one page at a time and sets page prefetch to 1. Inside a page, `flatMapSequential` runs up to 8 rows concurrently, preserves ordering, and uses prefetch 1 for each inner publisher. Each `processOne` returns a `Mono` with at most one result.

`flatMapSequential` may buffer results of rows that complete early while an earlier row is still slow. For example, rows 2 through 8 finish while row 1 is still performing its lookup; later results must wait to preserve order. A maximum page size of 64 caps how many results can wait inside the current page; `concatMap` does not advance to the next page until the current page finishes.

If product requirements drop ordering, you could consider `flatMap(processOne, 8, 1)` within each page to emit results immediately on completion. If operations had to execute strictly one by one, replace the inner operator with `concatMap`. Explain trade-offs rather than merely naming an operator.

## 5. Data Model and Dependencies

The types below suffice to build the service:

~~~java
import java.math.BigDecimal;

record ImportRow(
    long rowNumber,
    String sku,
    int quantity
) {}

record Product(String sku, BigDecimal unitPrice) {}

record EnrichedImport(
    long rowNumber,
    String sku,
    int quantity,
    BigDecimal unitPrice
) {}

enum ImportStatus {
    SAVED,
    REJECTED,
    LOOKUP_TIMEOUT
}

record ImportResult(
    long rowNumber,
    ImportStatus status,
    String detail
) {}

interface CatalogClient {
    // Emits one Product or an error; it must not silently complete empty.
    Mono<Product> findProduct(String sku);
}

interface ImportRepository {
    Mono<Void> save(EnrichedImport value);
}

interface ImportValidator {
    ValidationResult validate(ImportRow row);
}

record ValidationResult(boolean valid, String reason) {}
~~~

`ImportValidator` must perform pure, fast validation. Do not place blocking calls or network access inside it. `CatalogClient` and `ImportRepository` must return reactive publishers and never call `block()` inside adapters.

## 6. Building processOne with Classified Errors

Business rules of the specification:

- Validation failure: emit `REJECTED`, without calling HTTP or the database.
- Product lookup timeout: emit `LOOKUP_TIMEOUT`.
- Lookup succeeds: save to the database in its own transaction, then emit `SAVED`.
- Non-timeout HTTP errors or database errors: propagate outward so the job fails.

You can represent the lookup outcome with a dedicated type:

~~~java
sealed interface LookupOutcome
    permits ProductFound, ProductLookupTimedOut {}

record ProductFound(Product product) implements LookupOutcome {}

record ProductLookupTimedOut() implements LookupOutcome {}
~~~

Service processing a single row:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

class ImportService {
    private static final Duration LOOKUP_TIMEOUT =
        Duration.ofSeconds(2);

    private final ImportValidator validator;
    private final CatalogClient catalogClient;
    private final ImportRepository repository;
    private final TransactionalOperator transactionalOperator;

    ImportService(
            ImportValidator validator,
            CatalogClient catalogClient,
            ImportRepository repository,
            TransactionalOperator transactionalOperator) {
        this.validator = validator;
        this.catalogClient = catalogClient;
        this.repository = repository;
        this.transactionalOperator = transactionalOperator;
    }

    Mono<ImportResult> processOne(ImportRow row) {
        ValidationResult validation = validator.validate(row);

        if (!validation.valid()) {
            return Mono.just(new ImportResult(
                row.rowNumber(),
                ImportStatus.REJECTED,
                validation.reason()
            ));
        }

        Mono<LookupOutcome> lookup = catalogClient
            .findProduct(row.sku())
            .timeout(LOOKUP_TIMEOUT)
            .<LookupOutcome>map(ProductFound::new)
            .onErrorResume(
                TimeoutException.class,
                error -> Mono.just(new ProductLookupTimedOut())
            );

        return lookup.flatMap(outcome -> {
            if (outcome instanceof ProductLookupTimedOut) {
                return Mono.just(new ImportResult(
                    row.rowNumber(),
                    ImportStatus.LOOKUP_TIMEOUT,
                    "Product lookup exceeded 2 seconds"
                ));
            }

            Product product = ((ProductFound) outcome).product();
            EnrichedImport value = new EnrichedImport(
                row.rowNumber(),
                row.sku(),
                row.quantity(),
                product.unitPrice()
            );

            return repository.save(value)
                .thenReturn(new ImportResult(
                    row.rowNumber(),
                    ImportStatus.SAVED,
                    "Stored"
                ))
                .as(transactionalOperator::transactional);
        });
    }
}
~~~

Note that `timeout` and timeout recovery wrap only the product-lookup publisher. Database errors are not converted into `LOOKUP_TIMEOUT`. The transaction wraps only the database save operation; the application does not hold a database connection or transaction while waiting on HTTP.

In this specification, `CatalogClient` must emit one `Product` or a typed error; it must not complete empty. If a real adapter might return empty when a SKU is missing, add a business branch such as `PRODUCT_NOT_FOUND` (or map to `REJECTED`) before entering the save step so that row's result is never lost. Never silently treat empty as `SAVED`.

In production code, if `validator.validate` can throw an exception, explicitly decide whether that is a data error to map to `REJECTED` or a programming bug that should fail the job. Do not use a catch-all `onErrorResume` for all exceptions.

## 7. Building the Job Pipeline

Add the overall pipeline:

~~~java
import java.time.Duration;

private static final int MAX_IN_FLIGHT_LOOKUPS = 8;
private static final int INNER_PREFETCH = 1;
private static final int PAGE_SIZE = 64;
private static final Duration MAX_PAGE_WAIT =
    Duration.ofMillis(100);

Flux<ImportResult> importRows(Flux<ImportRow> rows) {
    return rows
        .bufferTimeout(PAGE_SIZE, MAX_PAGE_WAIT)
        .concatMap(page ->
            Flux.fromIterable(page)
                .flatMapSequential(
                    this::processOne,
                    MAX_IN_FLIGHT_LOOKUPS,
                    INNER_PREFETCH
                ),
            1
        )
        .checkpoint("partner-import.process-rows");
}
~~~

The pipeline does not subscribe internally. The controller or orchestrating component owns the subscription and returns `Flux<ImportResult>` to WebFlux. Thus, job lifecycle remains tied to the real consumer; cancellation propagates back to the source and inner publishers.

Do not call `subscribe()` inside `importRows`. If the service subscribes internally and returns another publisher, the application creates two decoupled lifecycles: the caller might receive a response before processing completes, errors detach from the request, and client cancellation no longer controls the work.

## 8. Placing Load Limits at the Right Layers

A per-job concurrency limit is not an application-wide limit. If 50 jobs run simultaneously and each allows 8 lookups, the system can generate up to 400 concurrent HTTP requests.

| Layer | Recommended limit | Purpose |
| --- | --- | --- |
| Ingress | Max 10 MB body | Reject oversized requests before parsing |
| Parser | Max 20,000 rows per job | Protect CPU, memory, and processing time |
| Per-job pipeline | 64-row pages; `concatMap(..., 1)` and `flatMapSequential(..., 8, 1)` within pages | At most 8 concurrent rows; waiting results bounded within current page |
| HTTP client | Bounded connection pool | Cap open sockets and connections |
| Application-wide | Bulkhead/semaphore or admission control | Cap total concurrent jobs and requests |
| Downstream service | Rate limiter matching quota | Limit requests per second, distinct from concurrency |
| Database | Connection pool and short transactions | Avoid holding connections too long |

Do not use `take(20_000)` to enforce input limits: `take` completes after 20,000 elements and would silently truncate excess rows. The parser or ingress layer must emit an explicit error if the request exceeds the limit. For large files, the parser should emit rows incrementally on demand rather than loading the entire file into memory.

`limitRate(n)` can throttle upstream requests into batches, but it does not bound total row count, replace parser limits, replace connection pools, or act as a rate limiter. Add it only when you need to shape the source's request window and understand how it interacts with the next operator. In the paged design above, page size, `concatMap` prefetch, and in-page concurrency already express the primary limits; do not add `limitRate` merely to duplicate the same cap.

## 9. Transactions and Per-Row Lifecycle

The specification chooses a separate transaction per valid row. Consequently:

- A successfully saved row has a committed transaction.
- The next row gets its own transaction.
- If a later row fails, previously committed rows remain persisted.
- If cancellation occurs during a save, the reactive transaction manager handles cancellation according to rollback and cleanup semantics.

Do not wrap an entire `Flux<ImportRow>` inside a single multi-minute transaction. Doing so holds connections, locks, and snapshots for too long and makes full-job rollback expensive.

If business rules require all-or-nothing across an entire file, re-evaluate the architecture: bound file size, use staging tables, track job state, and perform a final publish/commit step. Do not assume one giant database transaction is appropriate for an unbounded stream.

Cancellation also cannot undo already-committed transactions. If a job must continue after a client disconnects, transfer job ownership to a durable worker, persist progress, and expose a status query API. A regular streaming request does not automatically become a durable background job.

## 10. Distinguishing Business Errors, Timeouts, and Infrastructure Errors

Place error recovery at the right spot:

| Case | Expected behavior | Reason |
| --- | --- | --- |
| Row missing SKU or invalid quantity | Emit `REJECTED` | Data error belonging to that row alone |
| Product lookup exceeds 2 seconds | Emit `LOOKUP_TIMEOUT` | Result state defined in the contract |
| HTTP 5xx or non-timeout connection error | Terminate job with error | Infrastructure is unreliable; do not disguise as a business outcome |
| Database save fails | Roll back row transaction and terminate job | Never emit `SAVED` without commit |
| Client cancels | Propagate cancellation and clean up | Caller is no longer receiving results |

Do not put `onErrorResume(error -> Mono.empty())` at the end of the entire pipeline. Doing so can turn database errors or programming bugs into normal completion, leaving the caller unaware the job stopped midway.

If lookups or saves require retries, retry only classified transient errors with bounded attempts and backoff. Save operations must be idempotent by `jobId + rowNumber` or an equivalent business key. When a timeout occurs, the server may have completed the operation while the response was lost; retrying without idempotency risks duplicate records.

## 11. Cancellation and Cleanup

Lifecycle of a streaming job:

~~~mermaid
stateDiagram-v2
    [*] --> NotSubscribed
    NotSubscribed --> Running: subscribe
    Running --> Running: onNext / request
    Running --> Completed: onComplete
    Running --> Failed: onError
    Running --> Cancelled: cancel
    Completed --> [*]
    Failed --> [*]
    Cancelled --> Cleanup
    Cleanup --> [*]
~~~

When downstream cancels:

1. Cancellation propagates upstream across operators.
2. The source is instructed to stop emitting data.
3. Active inner publishers receive cancellation.
4. HTTP clients or database drivers attempt to cancel in-flight I/O if supported.
5. In-flight transactions are rolled back/cleaned up by the reactive transaction manager per configuration.
6. Previously committed transactions retain their data.

You can observe termination signals to record metrics:

~~~java
return rows
    .bufferTimeout(PAGE_SIZE, MAX_PAGE_WAIT)
    .concatMap(page ->
        Flux.fromIterable(page)
            .flatMapSequential(this::processOne, 8, 1),
        1
    )
    .doFinally(signalType ->
        jobMetrics.recordTermination(signalType)
    );
~~~

The `doFinally` callback runs on complete, error, or cancel. Keep this callback short and non-blocking; it is not the place for asynchronous cleanup that must be awaited. When managing an asynchronous resource requiring a cleanup publisher, consider `usingWhen`.

Do not assume `cancel()` guarantees the remote HTTP server has stopped processing. For an already-sent request, the server may have already written data. Idempotency and reconciliation remain necessary.

## 12. Testing Ordering and Concurrency with StepVerifier

Ordering tests must create inner publishers that finish at different times. For instance, the first row takes 300 ms while subsequent rows take only 50 ms:

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class OrderingTest {
    @Test
    void keepsInputOrderWhileProcessingConcurrently() {
        StepVerifier.withVirtualTime(() ->
            Flux.just(1, 2, 3)
                .buffer(3)
                .concatMap(page ->
                    Flux.fromIterable(page)
                        .flatMapSequential(
                            row -> Mono.delay(
                                    Duration.ofMillis(row == 1 ? 300 : 50)
                                )
                                .thenReturn(row),
                            3,
                            1
                        ),
                    1
                )
        )
            .thenAwait(Duration.ofMillis(300))
            .expectNext(1, 2, 3)
            .verifyComplete();
    }
}
~~~

If switched to `flatMap`, the output could be `2, 3, 1`, since inner publishers emit in completion order. Tests must reflect the chosen contract rather than relying on an accidental real-scheduler ordering.

Concurrency test:

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertTrue;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ConcurrencyTest {
    @Test
    void neverExceedsConfiguredConcurrency() {
        AtomicInteger inFlight = new AtomicInteger();
        AtomicInteger maxInFlight = new AtomicInteger();

        StepVerifier.withVirtualTime(() ->
            Flux.range(1, 20)
                .buffer(8)
                .concatMap(page ->
                    Flux.fromIterable(page)
                        .flatMapSequential(
                            value -> Mono.defer(() -> {
                                int active = inFlight.incrementAndGet();
                                maxInFlight.accumulateAndGet(active, Math::max);

                                return Mono.delay(Duration.ofMillis(100))
                                    .thenReturn(value)
                                    .doFinally(signal ->
                                        inFlight.decrementAndGet()
                                    );
                            }),
                            4,
                            1
                        ),
                    1
                )
        )
            .thenAwait(Duration.ofMillis(500))
            .expectNextCount(20)
            .verifyComplete();

        assertTrue(maxInFlight.get() <= 4);
        assertTrue(maxInFlight.get() > 1);
        assertTrue(inFlight.get() == 0);
    }
}
~~~

This test verifies the concurrency cap via an active counter. With virtual time, timers complete without `Thread.sleep`. When testing the real service, replace clients with stubs returning timing-controlled publishers; separate integration tests verify connection pools and drivers.

### Testing the Timeout Branch

Lookup timeouts must become a business result, while other errors propagate out:

~~~java
import java.util.concurrent.TimeoutException;

StepVerifier.withVirtualTime(() ->
        Mono.<Product>never()
            .timeout(Duration.ofSeconds(2))
            .<LookupOutcome>map(ProductFound::new)
            .onErrorResume(
                TimeoutException.class,
                error -> Mono.just(new ProductLookupTimedOut())
            )
    )
    .thenAwait(Duration.ofSeconds(2))
    .expectNext(new ProductLookupTimedOut())
    .verifyComplete();
~~~

This isolates the lookup portion of `processOne` for testing. Add another test with `Mono.error(new IllegalStateException("catalog unavailable"))` to verify infrastructure errors are not converted into `ProductLookupTimedOut`.

### Testing That Validation Does Not Call I/O

For a row with an invalid quantity, verify the service emits `REJECTED` without calling the catalog or repository. With Mockito, stub the validator to return `new ValidationResult(false, "quantity must be positive")`, then:

~~~java
StepVerifier.create(service.processOne(invalidRow))
    .expectNextMatches(result ->
        result.status() == ImportStatus.REJECTED
            && result.rowNumber() == invalidRow.rowNumber()
    )
    .verifyComplete();

verifyNoInteractions(catalogClient, repository);
~~~

This test guarantees validation stops processing before any I/O occurs.

## 13. Testing Demand and Cancellation

A slow consumer may request only one result at a time. `StepVerifier` allows controlling demand:

~~~java
StepVerifier.create(importService.importRows(rows), 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNextMatches(result -> result.rowNumber() == 1)
    .thenRequest(1)
    .expectNextMatches(result -> result.rowNumber() == 2)
    .thenCancel()
    .verify();
~~~

The test verifies the consumer receives results one request at a time and cancels after two results. To verify cancellation reaches the client, use a fake client with `doOnCancel` or a controllable publisher:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger cancelledLookups = new AtomicInteger();

Mono<Product> lookup = Mono.<Product>never()
    .doOnCancel(cancelledLookups::incrementAndGet);
~~~

After cancelling the subscription containing the lookup, verify the counter increments. With real HTTP clients or R2DBC drivers, integration tests are needed to verify adapters propagate cancellation to I/O as expected.

## 14. Submission and Evaluation Criteria

Complete the following items:

1. **Requirement map:** fill out the table in Section 2 with choices and justifications for every requirement.
2. **Operator decision:** explain why `flatMapSequential` with concurrency 8 and prefetch 1 was chosen; state what changes if `concatMap` or `flatMap` is used instead.
3. **Pipeline:** implement `processOne` and `importRows` matching the cardinality and error contracts.
4. **Lifecycle:** describe complete, error, and cancellation; specify which transactions commit and which roll back.
5. **Load limits:** state limits at ingress, parser, per-job, application-wide, HTTP client, and database layers.
6. **Tests:** write tests for ordering, concurrency, timeout, validation rejection, demand, and cancellation.
7. **Recovery:** explain how to resume a job after failure or client disconnect without creating duplicate records.

Passing criteria:

- Each row produces exactly one `ImportResult` for defined business outcomes.
- Results are emitted in input order.
- Concurrent lookups per job never exceed 8.
- Validation rejections make zero HTTP or database calls.
- Lookup timeouts produce `LOOKUP_TIMEOUT`; infrastructure errors propagate outward.
- Transactions wrap only the database save of a valid row.
- The entire job is never collected into an in-memory collection.
- Cancellation propagates to the source and inner publishers; adapter limitations are documented.
- Per-job and global limits are clearly distinguished.
- Tests use `StepVerifier` and virtual time for timers; no `Thread.sleep`.

## 15. Design Pitfalls to Avoid

- **Choosing `flatMap` when ordering is required:** results can emit in completion order.
- **Choosing `concatMap` everywhere:** unnecessarily hurts throughput when operations are independent.
- **Using unbounded `flatMapSequential`:** high concurrency can overwhelm the HTTP client and database.
- **Collecting the whole job with `collectList()`:** memory grows with input size.
- **Using `take(20_000)` for limit enforcement:** excess rows are silently truncated without error.
- **Wrapping HTTP lookups inside database transactions:** holds connections and transactions during network waits.
- **Swallowing all errors with `onErrorResume`:** callers never learn the job failed midway.
- **Retrying non-idempotent writes:** risks duplicate records when an earlier response was lost.
- **Assuming cancellation rolls back all data:** already-committed transactions cannot be automatically undone.
- **Limiting only per-job concurrency:** multiple concurrent jobs can still exceed total system capacity.
- **Confusing concurrency with rate limits:** capping in-flight requests is not the same as capping requests per second.
- **Assuming cancel always stops the remote server:** adapters and target systems may already have accepted the work.

## 16. Exercise Conclusion

Read requirements before picking operators. Cardinality determines `Mono` vs. `Flux`; ordering and concurrency determine `concatMap`, `flatMap`, or `flatMapSequential`; timeouts and error recovery must sit at the proper boundaries; transactions should remain short and scoped to database writes; cancellation must propagate through subscriptions; load limits must exist at both per-job and application-wide levels. When each decision is written as a testable contract, reactive pipelines become easier to explain, operate, and keep predictable when sources outpace consumers or requests terminate mid-flight.
