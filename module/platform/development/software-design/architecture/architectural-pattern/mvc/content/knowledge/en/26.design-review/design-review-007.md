# Evaluating Performance and Diagnosability

A sound MVC design must answer two questions: can the application handle the expected workload within acceptable latency, and when a request is slow or fails, does the team have enough evidence to pinpoint the root cause? These two questions are tightly linked. An endpoint may return correct results in development yet crawl on large datasets; a system may have logs and dashboards yet lack the traces or metrics needed to distinguish a database bottleneck from thread-pool saturation.

Evaluating performance and diagnosability is not an optimization phase tacked onto the end of a project. It is an integral part of architecture and use-case design review. Reviewers must understand the request path, realistic workloads, synchronous dependencies, query patterns, resource management, and operational signals emitted at each boundary.

This lesson uses a book management MVC application as its example. A book search page may need to read from the database, apply filters, paginate, map into a View Model, and render HTML. When the page slows down, the culprit could be SQL, query count, ORM relation loading, template rendering, response size, or request queueing. The goal of review is to identify causes through measured evidence and pick targeted fixes.

## 1. Objectives

After this lesson, you can:

- Explain why performance and diagnosability are properties of the entire request path.
- Define workloads, latency budgets, and SLOs suitable for an MVC use case.
- Interpret latency percentiles, throughput, error rate, and saturation metrics.
- Review database queries, N+1, indexes, pagination, transactions, and connection pools.
- Evaluate caching, payloads, rendering, executors, and external service calls.
- Distinguish logs, metrics, traces, and health checks.
- Design instrumentation with bounded cardinality.
- Build a diagnostic workflow from symptoms to root cause.
- Review performance using safe load testing, profiling, and production telemetry.
- Deliver design feedback backed by evidence, impact, and concrete fixes.

## 2. Performance and diagnosability are design requirements

Performance is not just the speed of one statement or one Java class. Users experience the total time from sending a request to receiving the response. Along that path, requests may pass through many components:

- Network, reverse proxy, and load balancer.
- TLS, authentication, and authorization filters.
- DispatcherServlet and binding/validation.
- Controller and Application Service.
- Domain Model and Repository.
- Database, cache, or external services.
- DTO/View Model mapping.
- Template rendering or JSON serialization.
- Network delivery of the response back to the client.

Every individual layer can look fast in isolation while the overall flow stalls waiting on a dependency, queuing, or transferring excessive data.

Diagnosability is how easily you can determine what happened, where, for which request, under what conditions, and why. Diagnosable systems usually feature:

- Stable event names and log fields.
- Metrics capturing latency, throughput, errors, and resource utilization.
- Traces linking spans across components.
- Request/trace IDs correlating telemetry.
- Meaningful error codes and messages.
- Health/readiness statuses accurately reflecting serving ability.
- Repeatable dashboards and investigation workflows.

Without these signals, teams often resort to guessing reproductions, turning on verbose logging, or inspecting production directly. That lengthens recovery times and increases operational risk.

## 3. Starting reviews from workloads and user journeys

You cannot judge whether an endpoint is fast or slow without knowing how it is used. Before suggesting caches, indexes, or more threads, describe the workload.

For a book management app, journeys may include:

| Journey | Characteristics | What to observe |
|---|---|---|
| Search book list | Frequent reads with filters and pagination | p95 latency, query count, rows scanned |
| View book details | Read one aggregate and related data | DB round trips, response size |
| Intake stock | Writes requiring state and stock checks | transaction duration, lock conflicts |
| Update metadata | Small writes, possibly with validation | error rate, commit latency |
| Export report | Heavy reads, potentially long-running | queue time, memory, timeouts |

You need to know frequencies, concurrent users, data sizes, peak periods, and request distributions. A page opened 10 times an hour does not need the same optimization as an endpoint called thousands of times a minute.

### 3.1. Describing workloads quantitatively

A workload profile should record:

- Average and peak request rates.
- Concurrent request counts.
- Read/write ratio.
- Record counts and data growth rate.
- Request/response payload sizes.
- Expected cache hit rate, if caching is used.
- Dependency error and retry rates.
- Concurrent background jobs.
- Seasonal or campaign traffic spikes.

Never use a single requests-per-second figure to represent the whole system. Search, login, and stock-intake endpoints have different costs and limits.

### 3.2. Defining SLOs and latency budgets

An SLO (Service Level Objective) defines service quality targets over a time window. Illustrative example:

| Metric | Hypothetical target |
|---|---|
| Book search | p95 under 500 ms |
| View details | p95 under 300 ms |
| Stock intake | p95 under 700 ms |
| Server error rate | Under 0.1% |
| Read API availability | 99.9% over a monthly window |

These numbers are examples only. Real targets must come from user expectations, infrastructure cost, workloads, and product commitments.

Latency budgets allocate time across segments of a request. If the search page's p95 target is 500 ms, the team can budget time for network/edge, application processing, database, and rendering. Never sum individual component p95s to derive an end-to-end p95 because distribution percentiles do not add linearly. Use traces and end-to-end measurements to verify.

### 3.3. Never use averages to hide slow tails

Averages can look healthy even while a fraction of users wait a long time. Inspect:

- p50: experience of requests at the median of the distribution.
- p90/p95: slower than the vast majority of traffic.
- p99: tail latency, useful for spotting spikes or contention.
- Max: helps spot outliers, though sensitive to single samples.

When reviewing dashboards, check whether metrics are aggregated via histograms or another method. Never compute overall percentiles by averaging per-instance percentiles without proper distribution data.

## 4. Tracing the entire MVC request path

A book search request can travel through these stages:

~~~mermaid
flowchart TD
    Client["Browser / API Client"]
    Edge["Proxy / Load Balancer"]
    Filter["Security and Servlet Filters"]
    Dispatcher["DispatcherServlet"]
    Controller["BookController"]
    App["SearchBooks Use Case"]
    Query["Book Query / Repository"]
    DB[("Database")]
    Mapper["View Model Mapper"]
    View["Template Rendering"]
    Response["HTTP Response"]

    Client --> Edge --> Filter --> Dispatcher
    Dispatcher --> Controller --> App --> Query --> DB
    DB --> Mapper --> View --> Response
    Response --> Client
~~~

When a page is slow, reviewers should break down duration per segment instead of looking at a single total duration.

A conceptual decomposition:

- **Queue time:** request waiting to be picked up.
- **Application time:** binding, validation, mapping, and logic.
- **Dependency time:** waiting on databases, caches, HTTP services, or messaging.
- **Rendering/serialization time:** generating HTML/JSON.
- **Network time:** transferring data between components.

Intervals can overlap if the application uses asynchronous processing. Breakdowns must rest on actual instrumentation rather than subtracting numbers from mismatched scopes.

### 4.1. Measuring at meaningful boundaries

Measure end-to-end request duration plus spans or timers around key dependencies. Do not instrument every getter or line of code. Overly fine-grained instrumentation adds overhead and noise.

Useful measurement points:

- HTTP server request duration.
- Application use case duration.
- Database query duration and query count.
- External dependency duration.
- Cache hit/miss.
- Template rendering duration if bottlenecks appear.
- Queue wait time and executor active/queued tasks.

Operation names must be stable. Use route templates like /books/{bookId}, not raw URLs containing concrete IDs as metric labels.

## 5. Reviewing Controllers and Application Services

Controllers should handle protocol tasks: binding, validation, calling use cases, and selecting responses. A Controller that parses requests, queries multiple repositories, calls external services, computes reports, and builds HTML is difficult to measure and optimize.

Example of an overloaded Controller:

~~~java
@GetMapping("/books")
public String search(
        @RequestParam String keyword,
        Model model) {

    List<BookJpaEntity> books =
        repository.findByTitleContaining(keyword);

    for (BookJpaEntity book : books) {
        book.setAuthorNames(
            authorRepository.findNamesByBookId(book.getId())
        );
    }

    model.addAttribute("books", books);
    model.addAttribute("total", books.size());
    return "books/list";
}
~~~

This snippet issues one query for the list plus one query per book to fetch authors. The Controller also knows JPA Entity details and relationship loading mechanics.

A clearer design:

~~~java
@GetMapping("/books")
public String search(
        @Valid @ModelAttribute BookSearchRequest request,
        Model model) {

    BookSearchView result = searchBooks.handle(
        new BookSearchQuery(
            request.keyword(),
            request.page(),
            request.size()
        )
    );

    model.addAttribute("result", result);
    return "books/list";
}
~~~

The query service takes responsibility for fetching display data via a projection or controlled query count. The Controller does not need to know how SQL is optimized.

BookSearchRequest, BookSearchQuery, and BookSearchView are illustrative contract types; their declarations are omitted to focus on the Controller–use case boundary.

### 5.1. Avoid heavy work on request threads

Tasks like exporting large reports, file processing, or syncing thousands of records can tie up request threads too long. Consider background jobs returning a job ID for status polling when business requirements permit.

Do not offload everything to async just to make endpoints respond quickly. Async still consumes CPU, memory, connections, and executor capacity; it only shifts how request threads are held. Timeouts, queue bounds, error handling, and job observability are still required.

## 6. Reviewing database queries

The database is often a primary latency source in MVC apps. Reviewers should inspect query counts, query plans, indexes, rows scanned, locks, and connection hold times.

### 6.1. Detecting N+1 queries

N+1 occurs when an application fetches a list with one query and then emits one extra query per item when reading lazy relations.

Example:

~~~java
List<BookJpaEntity> books = repository.findAll(pageable);

for (BookJpaEntity book : books) {
    String publisherName = book.getPublisher().getName();
    // render or map data
}
~~~

If there are 50 books and each fetches its publisher separately, the request can emit 51 queries. If it also loads authors, categories, or stock movements, query counts escalate faster.

Solutions depend on the use case:

- Projections fetching only required columns.
- Bounded fetch joins compatible with pagination.
- Entity graphs for needed associations.
- Batch fetching where appropriate.
- Separate batch queries fetching related data by ID set.
- Separating a read/query model from write aggregates when screens only display data.

Do not blindly add fetch joins for all relationships on every query. Joining multiple collections can produce Cartesian products, duplicate rows, bloated memory, and broken or expensive pagination.

### 6.2. Fetching exact data with projections

Spring Data interface projection example:

~~~java
public interface BookListProjection {
    UUID getId();
    String getTitle();
    String getIsbn();
    String getPublisherName();
    Integer getStockQuantity();
}
~~~

Repository:

~~~java
public interface SpringDataBookRepository
        extends JpaRepository<BookJpaEntity, UUID> {

    @Query("""
        select b.id as id,
               b.title as title,
               b.isbn as isbn,
               p.name as publisherName,
               b.stockQuantity as stockQuantity
        from BookJpaEntity b
        join b.publisher p
        where b.status = :status
        """)
    Page<BookListProjection> findListByStatus(
        @Param("status") BookStatus status,
        Pageable pageable
    );
}
~~~

Projections avoid loading full aggregates and unneeded relations for list views. The illustrative query assumes publisher is a many-to-one relation and JPQL supports text blocks in the target Java version; select aliases must match projection getters. If mappings differ, adjust joins or use native queries/dedicated query services.

### 6.3. Indexes must match real queries

Whether an index helps depends on filter predicates, sort order, selectivity, and workload. For example, a search page often filters by status and sorts by title or createdAt. A composite index may help, though indexes are not free: they increase write cost and storage.

Reviews should ask:

- Does the query use an index or a full table scan?
- Does the index column order match predicates and ORDER BY clauses?
- Are there redundant duplicate indexes?
- Does the query plan degrade as the table grows?
- Are database statistics up to date?
- Does leading-wildcard search negate B-tree index usage?

Never add an index simply because a column appears in a WHERE clause. Run EXPLAIN/EXPLAIN ANALYZE against representative data and assess write-workload impact.

### 6.4. Pagination is part of the performance contract

Never return an entire book catalog in one response. Pagination bounds row counts, payloads, and rendering cost.

Simple offset pagination:

~~~sql
SELECT id, isbn, title, stock_quantity
FROM books
WHERE status = 'ACTIVE'
ORDER BY title, id
LIMIT :page_size OFFSET :offset;
~~~

At large offsets, the database may scan and discard many rows before returning results. Sort order must be deterministic with a tie-breaker such as id to avoid rows jumping across pages.

Keyset pagination fits large lists or infinite scrolling:

~~~sql
SELECT id, isbn, title, stock_quantity
FROM books
WHERE status = 'ACTIVE'
  AND (title, id) > (:last_title, :last_id)
ORDER BY title, id
LIMIT :page_size;
~~~

Tuple comparison syntax depends on the database. Keyset pagination requires cursors aligned with sort order and consistent handling of null values. It does not easily support jumping directly to arbitrary page numbers.

### 6.5. Avoid holding transactions open too long

Transactions should wrap the read/write work needing consistency. Never hold database transactions open while waiting for user input, sending emails, or calling slow external APIs without clear justification.

A problematic flow:

~~~java
@Transactional
public void confirmOrder(OrderId id) {
    Order order = orders.findById(id).orElseThrow();
    paymentClient.capture(order.paymentId());
    order.confirm();
    orders.save(order);
}
~~~

If the payment service stalls, the transaction and database connection stay pinned for a long time. Proper structuring depends on payment semantics: for example, recording a pending state, calling the dependency outside the transaction, and confirming inside a separate transaction with idempotency and failure handling. Never remove transaction annotations without re-evaluating consistency.

### 6.6. Locks and contention

A query that is fast in isolation can stall under load when multiple transactions contend for the same row or dataset.

Monitor:

- Lock wait time.
- Deadlock count.
- Optimistic locking conflicts.
- Transaction duration.
- Active and pending connection counts.
- Hot rows updated frequently.

If a book's stock is decremented concurrently by many requests, protect updates with optimistic locking, pessimistic locking, or conditional updates. Choose according to contention and business rules, then test under realistic concurrency.

## 7. Reviewing caching

Caching reduces latency and database load, but works correctly only when keys, data scope, TTL, and invalidation are cleanly designed.

### 7.1. Cache stable, read-heavy data

Category catalogs or infrequently changing metadata can be good cache candidates. Rapidly changing stock counts or strict-freshness data require different policies.

Before adding a cache, confirm via metrics that the database or dependency is actually the bottleneck. Caching does not durably fix broken queries, N+1 issues, or missing indexes.

### 7.2. Cache keys must capture full context

If data varies by tenant, locale, permissions, or filters, cache keys must include every factor affecting output. Using a shared key can leak one tenant's data to another.

Illustrative Spring Cache example:

~~~java
@Cacheable(
    cacheNames = "book-details",
    key = "#tenantId + ':' + #bookId"
)
public BookDetailView getBook(
        String tenantId,
        UUID bookId) {
    return queryBookDetail(tenantId, bookId);
}
~~~

If results depend on per-actor permissions, tenant ID alone may still be insufficient. Identify every attribute that alters output and avoid caching sensitive personal data outside policy.

### 7.3. Invalidation and stale data

When updating a book, detail caches may require eviction or refresh. Long TTLs reduce load but extend staleness; short TTLs increase origin queries.

Review questions:

- When is the cache refreshed?
- Is stale data acceptable, and for how long?
- What happens if a write succeeds but eviction fails?
- Can cache stampedes occur when many requests miss simultaneously?
- Are size limits and eviction policies configured?
- Are caches isolated by tenant and environment?

Cache-aside is common: check cache first, load from origin on miss and populate cache. On writes, update the database and invalidate caches in an intentional order. In multi-instance deployments, understand cache scope and invalidation synchronization.

### 7.4. Do not cache everything

Caching adds complexity, state, and staleness risks. Do not cache cheap queries just because an annotation is easy to attach. Measure hit rates, miss latency, evictions, and database impact before and after changes.

## 8. Reviewing payloads and serialization

Large responses consume serialization time, memory, bandwidth, and client parsing time.

Check:

- Is an entire ORM object graph returned?
- Are unused fields included for the client?
- Can results be paginated or element counts capped?
- Is data duplicated across rows?
- Can a slimmer projection or DTO be used?
- Is response compression needed?
- Are large files streamed synchronously through Controllers?

DTOs are not solely security boundaries; they also control payload size. For list APIs, return only list-relevant fields. Detail screens can call a dedicated endpoint for extended fields.

Gzip or Brotli compression saves bandwidth at the cost of CPU and depends on proxy/server/client settings. Measure pre- and post-compression sizes, especially for already-compressed or incompressible payloads.

## 9. Reviewing template rendering and Views

In server-side MVC, template rendering time is part of request latency. A template looping over thousands of rows, traversing entity getters, or calling helpers performing I/O can incur major overhead.

Reviewers should check:

- Does the View receive prepared DTOs or entity graphs?
- Does the template have large or deeply nested loops?
- Do helpers hit the database or network?
- Are heavy formatting operations repeated per element?
- Is too much unseen content rendered?
- Can UI sections be paginated, lazy-loaded, or trimmed?

Never put database queries inside templates. Views should present data already prepared by the application/query layer.

In REST MVC, JSON serialization carries similar costs. Measure serialization time and payload size when traces show Controller/application steps are fast yet responses remain slow.

## 10. Reviewing threads, executors, and connection pools

Spring MVC typically handles requests synchronously on servlet threads. Each request waiting on I/O occupies a thread for its duration. When traffic climbs and dependencies slow down, requests queue up, increasing latency even when CPU is not saturated.

### 10.1. Thread pools are not an infinite fix

Raising Tomcat max threads allows more concurrent requests, but can also increase concurrent database queries and overwhelm downstream dependencies. Thread pools, connection pools, and dependency capacity must be balanced.

Monitor:

- Busy/active servlet threads.
- Request queues or waiting request counts.
- Executor active counts and queue depth.
- Active/idle/pending database connections.
- CPU, heap, garbage collection, and thread counts.
- Timeouts and rejected tasks.

If the servlet container has 200 threads while the database pool has only 20 connections, threads pile up waiting on connections. Adding more threads simply lengthens the queue instead of increasing throughput.

### 10.2. Set timeouts at every I/O boundary

HTTP clients, databases, caches, and message clients need proper timeouts. An untimed call can pin a request thread or worker indefinitely.

Base timeouts on latency budgets and retry room. Never configure a single dependency timeout longer than the request's overall SLO when downstream steps still need time to finish.

### 10.3. Bounded and intentional retries

Retries help survive transient faults, but synchronized retry storms amplify load on overloaded systems. Use capped attempt counts, backoff with jitter, and retry only safe-to-repeat operations.

For writes such as stock intake or payments, use idempotency keys or duplicate detection. Never retry a non-idempotent POST blindly just because the client timed out waiting for a response.

### 10.4. Bulkheads and backpressure

Isolating executors for background tasks or specific dependencies prevents one slow area from exhausting all threads. Queues must be bounded. When full, the system must reject or shed load per an explicit policy instead of queueing infinitely until out-of-memory.

Backpressure is not exclusive to reactive systems. Every queued system needs admission limits aligned with processing capacity.

## 11. Evaluating asynchronous processing

Async MVC frees servlet threads while tasks continue executing, but does not eliminate the work. Tasks still consume executor threads, memory, connections, and may keep running after clients time out.

When reviewing async flows:

- Do executors cap threads and queue sizes?
- Are authentication context, request IDs, and trace context propagated properly?
- How are async request timeouts handled?
- Does client disconnection cancel work or not?
- How do worker exceptions map to responses?
- Is there any risk of double responses or writing after client abandonment?
- Should the work be a durable background job rather than an in-memory task?

If work must survive restarts or needs retries/auditing, use durable jobs/messages. Never treat Callable or CompletableFuture as a durable job queue.

## 12. Diagnosability: choosing the right signals

Logs, metrics, and traces complement each other:

| Signal | Question answered | Example |
|---|---|---|
| Logs | What happened during a specific event? | ISBN rejected, payment timeout |
| Metrics | How often is it happening and what is the trend? | p95 rising, error rate climbing |
| Traces | Where did a request go and which span took time? | Waiting on database 420 ms |
| Health checks | Is the instance alive and ready for traffic? | Liveness, readiness |

No single signal replaces the others. Logs hold rich detail but are awkward for latency percentiles; metrics aggregate trends well but lack single-request context; traces follow paths across spans but may be sampled.

### 12.1. Structured logs

Logs should include event name, severity, service, timestamp, and relevant fields. Useful fields for MVC requests include:

- request.id or trace.id.
- http.request.method and route template.
- status code.
- duration.
- use case or event name.
- error code/type on failure.
- necessary business IDs permitted for logging.

Never log passwords, tokens, cookies, authorization headers, or full request bodies. Keep high-cardinality IDs out of metric labels; logs may record approved IDs per data privacy policies.

Example completed-request log event:

~~~json
{
  "@timestamp": "2026-11-19T10:21:03.412Z",
  "level": "INFO",
  "event.name": "http.request.completed",
  "request.id": "req-8f1c",
  "trace.id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "http.request.method": "GET",
  "http.route": "/books",
  "http.response.status_code": 200,
  "duration_ms": 184
}
~~~

Routes should be templates, not full URLs with query strings or sensitive values.

### 12.2. Low-cardinality metrics

Key metrics for MVC:

- Request count by route template, method, and status class.
- Request duration histograms.
- Error rate by error category.
- Database query duration and connection pool utilization.
- Cache hit/miss ratio.
- Executor active threads and queue depth.
- JVM CPU, heap, GC pauses, and thread count.
- External dependency duration/error rates.

Labels should have bounded sets of values such as route template, method, status class, or dependency name. Never use user IDs, ISBNs, book IDs, order IDs, or raw URLs as metric labels because unbounded unique strings can overload the metrics backend.

A helpful dashboard places latency percentiles, throughput, error rate, and saturation side by side. When p95 spikes alongside rising DB pool pending counts, investigation differs from when p95 spikes while the database is idle and rendering CPU is pegged.

For measuring a specific use case, a Micrometer Timer can record duration and outcome using bounded tags:

~~~java
public class SearchBooksService {
    private final MeterRegistry registry;
    private final BookSearchQueryHandler handler;

    public SearchBooksService(
            MeterRegistry registry,
            BookSearchQueryHandler handler) {
        this.registry = registry;
        this.handler = handler;
    }

    public BookSearchView handle(BookSearchQuery query) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return handler.handle(query);
        } catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        } finally {
            sample.stop(
                Timer.builder("mvc.usecase.duration")
                    .tag("usecase", "book.search")
                    .tag("outcome", outcome)
                    .register(registry)
            );
        }
    }
}
~~~

This example assumes MeterRegistry, Timer, and query/view types are configured in the application. The usecase and outcome tags have finite values; do not attach search keywords, book IDs, or user IDs as tags. When Spring Boot already records HTTP server metrics automatically, this timer adds use-case timing at a distinct boundary rather than replacing or duplicating HTTP metrics.

Timers track count and total time; querying percentiles or histograms in the backend requires configuring appropriate distribution settings in the Micrometer registry/exporter. Never average per-instance local percentiles to represent fleet-wide percentiles.

### 12.3. Distributed tracing

Traces model a request across spans. A trace for the search page might contain:

~~~mermaid
flowchart LR
    HTTP["HTTP server span"]
    MVC["MVC controller span"]
    USECASE["SearchBooks use case"]
    DB["Database query span"]
    MAP["View mapping span"]
    RENDER["Template render span"]

    HTTP --> MVC --> USECASE --> DB
    USECASE --> MAP --> RENDER
~~~

Propagate trace context using standards like W3C Trace Context. Across gateways or external services, spans should share or semantically link to the same trace.

Do not invent custom trace IDs separate from your tracing SDK. When sampling drops traces, metrics and request IDs must still suffice to detect and narrow down issues.

### 12.4. Semantic error codes

Avoid collapsing all failures into one generic Internal Server Error in logs and responses. Distinguish:

- Validation errors: malformed request data.
- Business rule violations: action invalid in current state.
- Not found: resource missing or invisible within permission scope.
- Conflicts: data modified concurrently or uniqueness violated.
- Dependency failures: database or external service errors.
- Unexpected failures: unanticipated bugs requiring investigation.

Stable error codes let dashboards, clients, and support classify incidents. Never include stack traces or internal details in public responses.

## 13. Health checks and readiness

Health checks let the orchestration platform decide whether an instance is alive and ready for traffic. Two common concepts:

- **Liveness:** process is functioning; repeated failures trigger instance restarts.
- **Readiness:** instance is ready to serve requests; failures pause routing traffic to that instance.

Do not wire every dependency into liveness. If the database drops briefly and liveness fails, the orchestrator may continuously restart all instances without resolving the outage. Readiness can reflect critical dependencies per system policy.

Health endpoints should expose just enough status for operations. Never expose internal hostnames, credentials, connection strings, or sensitive config details to public Internet users.

In Spring Boot, Actuator provides health and metrics endpoints. Configure access controls, exposure settings, and probes appropriately for the deployment environment; never expose all actuator endpoints publicly by default.

## 14. Designing errors for easy investigation

An operationally sound error carries three layers of information:

1. **User message:** brief, actionable, and free of internal details.
2. **Error code:** stable for client/support categorization.
3. **Diagnostic context:** request/trace ID, event, exception, and involved dependency recorded internally.

Example:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(BookNotFoundException.class)
    ResponseEntity<ApiError> handleNotFound(
            BookNotFoundException exception) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(new ApiError(
                "BOOK_NOT_FOUND",
                "Requested book could not be found"
            ));
    }

    @ExceptionHandler(BookRuleViolation.class)
    ResponseEntity<ApiError> handleRuleViolation(
            BookRuleViolation exception) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError(
                "BOOK_STATE_CONFLICT",
                exception.getMessage()
            ));
    }
}

public record ApiError(String code, String message) {}
~~~

This example should be tailored to API policy. For validation errors, return 400 with field-level errors. For business errors, exception messages should contain only approved public text. Exception handlers should avoid logging duplicate stack traces if errors are already logged at a clearly designated owner boundary.

### 14.1. Preserving root causes

When wrapping technical exceptions into application exceptions, preserve the cause for investigation:

~~~java
try {
    paymentGateway.capture(paymentId);
} catch (PaymentGatewayException exception) {
    throw new PaymentCaptureFailedException(
        "Payment capture failed",
        exception
    );
}
~~~

Never discard the original exception by constructing a new RuntimeException with only a message. Also avoid logging the same stack trace at every layer. Pick one boundary with enough context to log once.

## 15. Workflow for diagnosing a slow request

Suppose staff report the book search page takes 3 seconds, whereas previously it took a few hundred milliseconds.

A repeatable investigation workflow:

### Step 1: Scope the symptom

- One route or the entire system?
- One tenant or user segment?
- Only long-keyword searches or also the default landing page?
- When did it start?
- Were there deployments, data changes, or traffic spikes around then?

Use timestamps, route templates, and request IDs to pick representative samples.

### Step 2: Check overview dashboards

Inspect p50/p95/p99, throughput, error rate, CPU, heap, GC, thread pools, and DB connection pools. Identify which saturation correlates with rising latency.

### Step 3: Open representative traces

Find the slowest span. If the database span takes 2.4 seconds, focus on query plans and locks. If the database takes 80 ms while template rendering takes 1.8 seconds, check row counts and View logic.

### Step 4: Check logs by request/trace ID

Inspect filters, validation, dependency timeouts, retries, exceptions, and outcomes. You do not need to scan system-wide logs once you isolate a specific request.

### Step 5: Inspect data and query plans

Reproduce against realistically sized data. Measure query counts, rows scanned, index usage, lock waits, and connection acquisition time. Never use a tiny dev dataset to conclude a query will stay fast in production.

### Step 6: Propose a hypothesis-driven change

Example: "The list page emits 1 book query plus 50 author queries due to lazy loading. Using a projection fetching title and author names via an appropriate joined query will cut round trips."

A good review finding states evidence, impact, and how to verify post-fix.

### Step 7: Re-measure

Re-run the same workload, dataset, and concurrency conditions. Compare p95/p99, query counts, CPU, DB load, and response sizes. Confirm the fix does not regress write latency or spike memory.

## 16. Review example: book search page

Suppose the dashboard reports:

| Metric | Before investigation |
|---|---:|
| Request rate | 35 requests/sec |
| p50 latency | 220 ms |
| p95 latency | 2.8 s |
| p99 latency | 4.1 s |
| Error rate | 0.2% |
| DB pool active | Near limit |
| DB pool pending | Climbing during peak hours |

Traces show the request fetches the book list in 120 ms, then emits dozens of queries loading authors and publishers. Template rendering also iterates over all 500 rows because the endpoint does not cap page size.

Design issues:

1. Query model returns entity graphs instead of list-ready data.
2. Lazy relations trigger N+1 queries.
3. Page size is unbounded.
4. View renders too many rows.
5. DB connections are held longer than necessary.

Proposed changes:

- Cap page size and use deterministic pagination.
- Build a list projection with ID, title, authors text, publisher name, and stock.
- Use an appropriate query to load related display data cleanly.
- Keep full aggregates for write use cases; do not mutate state using projections.
- Re-measure query count and p95 under matching workload.

Illustrative post-change results (hypothetical):

| Metric | Before | After |
|---|---:|---:|
| p50 latency | 220 ms | 95 ms |
| p95 latency | 2.8 s | 310 ms |
| Query count/request | 52 | 2 |
| DB pool pending | Climbing at peak | Near 0 in test |
| Rows rendered/request | 500 | 25 |

These figures illustrate how to present evidence, not guaranteed performance for any specific implementation. Real benchmarks must record environment, dataset, concurrency, cache state, and run duration.

## 17. Testing and measuring performance

### 17.1. Unit tests do not replace load tests

Unit tests verify logic and invariants. They do not tell you how many concurrent requests the system handles or whether the DB pool saturates.

Testing types:

| Test type | Objective |
|---|---|
| Unit test | Pure logic and invariants |
| Integration test | Mapping, queries, transactions, and dependencies |
| Load test | Performance at expected traffic |
| Stress test | Find the breaking point where degradation starts |
| Spike test | Reaction to sudden traffic surges |
| Soak test | Memory leaks, queue growth, or degradation over time |
| Profiling | Locate CPU hot paths, allocations, and lock contention |

### 17.2. Designing meaningful load tests

Load tests should simulate:

- Realistic read/write ratios.
- Representative dataset sizes.
- Varied filters and page sizes.
- Concurrent users and ramp-up.
- Warm/cold cache scenarios as appropriate.
- Concurrent background tasks.
- Warm-up intervals and steady-state measurement windows.

Never loop a single request against a warm cache to represent all traffic. Never run destructive load tests against production without explicit planning and safeguards.

### 17.3. Profiling before optimizing

Profilers show where CPU goes, which allocations drive GC, which threads block, and which locks contend. Use flame graphs or sampling profilers to locate hot paths before rewriting code.

Avoid intuition-driven optimization. Tuning a tiny loop barely matters if 90% of time is spent waiting on the database. Conversely, a mapper allocating millions of objects can trigger GC pauses during large report runs.

### 17.4. Setting regression guards

Once baselines exist, add checks in pipelines or performance test environments:

- p95 stays below agreed thresholds.
- Query counts for critical use cases do not regress unexpectedly.
- Response sizes stay within limits.
- No N+1 regressions appear.
- Error rates and timeouts do not climb.
- Memory and CPU stay within expected bounds.

Do not fail builds over noisy single-run microbenchmarks. Use stable environments, multiple runs, and threshold margins.

## 18. Performance review checklist

When reviewing an MVC use case, check:

- Have workload and p95/p99 targets been defined?
- Was measurement end-to-end rather than a single method benchmark?
- Is it clear which layer requests wait in?
- Do queries use appropriate indexes?
- Are there N+1 queries or unnecessary entity graphs?
- Are pagination and bounded page sizes enforced?
- Do transactions hold connections during external service calls?
- Is caching genuinely needed, with clear invalidation?
- Are responses oversized or serializing entity graphs?
- Do templates contain large loops or data-fetching logic?
- Are thread pools, executors, and DB pools balanced?
- Are timeouts, retries, queue limits, and backpressure defined?
- Do load tests use representative data and workloads?
- Is there a baseline for before/after comparison?

## 19. Diagnosability review checklist

- Do requests carry a request ID/trace ID end-to-end?
- Do logs have stable event names and fields?
- Are route templates and status codes captured?
- Do metrics include request rates, latency percentiles, error rates, and saturation?
- Are metric labels kept low-cardinality?
- Do traces capture spans for database and critical dependencies?
- Are error codes stable, distinguishing business from technical failures?
- Are stack traces logged at one appropriate boundary?
- Do health and readiness accurately reflect serving capability?
- Do logs avoid tokens, PII, and sensitive request bodies?
- Are dashboards and alerts set up for key SLOs?
- Is there a repeatable path from symptoms to traces, logs, query plans, and post-fix verification?

## 20. Common mistakes

### Measuring duration only at the Controller

Total timers do not reveal which segment is slow. Add trace spans or timers around key dependencies to decompose latency.

### Looking only at average latency

Averages hide tail latency. Track histograms and percentiles with accurate aggregation.

### Raising thread pools to fix every problem

More threads can increase DB connection contention and overload dependencies. Measure queues and saturation before tuning pool sizes.

### Adding caches before measuring

Caches can mask bad queries temporarily while introducing stale data, invalidation bugs, and cache stampedes. Locate bottlenecks first, then choose strategies.

### Optimizing a query without inspecting transactions

Fast queries can still block on locks or wait on connection pools. Evaluate transaction duration, locking, and concurrency.

### Benchmarking on tiny datasets

Indexes, pagination, and query plans behave completely differently on millions of rows. Use representative datasets.

### Logging excessively instead of using metrics/traces

Logging every query or loop iteration creates log storms and high costs. Use metrics for trends, traces for paths, and logs for discrete events.

### Using unbounded IDs as metric labels

User IDs, book IDs, and raw URLs explode metric cardinality. Put IDs in logs/traces where appropriate; keep metric labels to route templates and bounded enums.

### Tying liveness to every dependency

A brief downstream outage can cause continuous instance restarts. Separate liveness from readiness and choose critical dependencies carefully.

### Unbounded retries

Retries amplify load and can duplicate side effects. Use timeouts, retry caps, backoff/jitter, and idempotency.

### Load testing only at the end of a project

Flawed pool, query, and payload designs require invasive changes when caught late. Establish baselines for key use cases early in development.

## 21. Review comment template

Actionable feedback should have four parts:

1. **Observation:** what in the design or telemetry raises concern?
2. **Impact:** how will users or systems be affected?
3. **Evidence:** which traces, query counts, metrics, code paths, or workloads confirm it?
4. **Recommendation and verification:** what changes to make and how to re-measure?

Example:

~~~text
Finding: High - Search endpoint has an unbounded page size and loads
publisher/author relations lazily while rendering the list.

Impact: Large requests can create hundreds of database round trips,
hold connections longer and increase p95 latency during peak traffic.

Evidence: A representative trace shows 1 list query followed by
N author/publisher queries. The request renders up to 500 rows.

Recommendation: Cap page size, use a list projection and fetch the
required author/publisher data in a bounded query. Keep the full
aggregate for write use cases.

Verification: Run the same load profile and compare p95/p99,
query count, DB pool pending and response size.
~~~

Priority should weigh probability, impact, exposure, and remediation effort. A security flaw or data-loss risk may take precedence over minor latency gains.

## 22. Evaluation workflow from design to production

1. **Before implementation:** define workloads, key use cases, SLOs, and latency budgets.
2. **During design review:** trace the request path, queries, transactions, caching, pools, and error boundaries.
3. **During implementation:** add instrumentation at meaningful boundaries; keep metric labels low-cardinality.
4. **During testing:** test query counts, integrations, load, and stress on representative datasets.
5. **Before release:** confirm dashboards, alerts, health/readiness, timeouts, and rollback plans.
6. **After release:** compare against baselines, track SLOs, and inspect representative traces/logs.
7. **Post-incident:** document root causes, missing signals, and improvements to speed up future diagnosis.

Performance and diagnosability must be revisited whenever workloads, schemas, dependencies, or deployment topologies change. A design that fit earlier scale may outgrow itself as data volume and traffic increase.

## 23. Conclusion

Evaluating performance and diagnosability in MVC must span the full request path: from filters, Controller, Application Service, Domain, and Repository to databases, dependencies, mapping, and rendering. Reviewers must start from workloads and SLOs, measure latency percentiles, throughput, error rates, and saturation, then examine queries, transactions, caching, payloads, thread pools, and resource bounds.

Diagnosability relies on clear semantic logs, metrics, traces, error codes, and health checks. When a request slows down, the team must be able to trace from symptoms to the bottlenecking span, query, resource, or layer, and verify improvements under matching workloads. A quality design review does not merely say "needs optimization"—it delivers evidence, impact, recommendations, and verification criteria so changes can be proven.
