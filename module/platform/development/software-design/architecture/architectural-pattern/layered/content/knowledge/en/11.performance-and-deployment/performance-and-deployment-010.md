# Evaluating Layer Shortcuts Using Metrics and Explicit Architectural Exceptions

In the **Performance and Deployment** chapter, this lesson guides you through evaluating shortcuts across application layers using real measurements and deciding whether an architectural exception should be permitted. In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, the goal is organizing software with layered architecture: presentation, application, domain, and data access each have distinct responsibilities, while maintainability must be balanced with runtime performance.

When an endpoint is slow, a tempting quick fix is bypassing a layer: a controller calling a repository directly, an application service invoking `JdbcTemplate`, or one module reading another module's tables directly. A shorter path may skip a few steps, yet it can also bypass authorization checks, business rules, transactions, auditing, caching, or data contracts. Moreover, in-process method calls between classes are usually tiny compared to database queries, network calls, serialization, or lock waits. Therefore, you cannot blame a layer for slowness merely by counting classes.

A sound decision answers three questions: **what is actually slow, which solution improves the metrics, and which exception may exist within explicit boundaries?** An exception can be justified for specialized read paths, provided it has evidence, narrow scope, an owner, protective tests, and a scheduled review date.

After this lesson, you will be able to:

- Distinguish a genuine layer shortcut from optimizations inside a layer.
- Measure bottlenecks using appropriate metrics, traces, profilers, and benchmarks.
- Weigh performance gains against business-rule, security, transaction, and maintenance costs.
- Prioritize query optimization, projections, batching, or caching before bypassing a boundary.
- Define criteria for permitting architectural exceptions and document auditable decisions.
- Use architecture tests and post-deployment measurements to keep exceptions from spreading.

## 1. What is a shortcut across layers?

In a layered architecture, a standard path might look like:

~~~mermaid
flowchart TD
    C[Presentation: Controller] --> A[Application: Use case]
    A --> D[Domain: Business rules]
    A --> P[Data access port]
    P --> R[Persistence adapter]
    R --> DB[(Database)]
~~~

A shortcut occurs when a caller bypasses a layer's responsibility or contract. For example, a controller calls a JPA repository directly to fetch an entity and decides on its own how to update order status. Or an application service opens a JDBC connection directly to execute SQL without going through the designed data adapter.

Not every direct call is a bad shortcut. A service calling a repository is normal in many layered architectures. A query adapter using SQL projections instead of ORM entities is also a valid optimization inside the data access layer. Distinguish between:

- **Optimization inside a boundary:** changing SQL, adding indexes, using projections, batching, or caching while consumers keep using the same contract.
- **Changing contracts or layer flow:** skipping a layer, calling components in another layer directly, or exposing internal data types.
- **Intentional exception:** allowing a specific flow to take an alternate path with clear evidence and guardrails.

Layers are logical boundaries; they can run in the same process. Do not assume every layer traversal creates a network hop. Organizing layers into packages, modules, or processes are separate decisions, and costs should be measured according to the real deployment model.

## 2. Why you should not optimize on gut feeling

Suppose `GET /orders/{id}` has a p95 latency of 900 ms. The team notices the request passes through controller, service, mapper, repository, and adapter, and proposes removing the service so the controller calls the repository directly. Yet the 900 ms may mostly come from:

- An ORM query loading lazy relationships and triggering N+1 queries.
- The database doing a full table scan due to a missing index.
- The endpoint calling an external service sequentially.
- The response carrying excessive data or serializing a huge entity graph.
- Exhausted connection pools, waiting threads, or transactions holding locks too long.
- Frequent cache misses or a poorly designed cache key.

If executing the service method takes only 0.2 ms, removing it cannot fix most of the latency. Worse, if the service performs authorization checks or manages transactions, bypassing it can introduce functional and security bugs.

Counting lines of code, packages, or method calls cannot replace measurement. Measure along real user flows, see where time is spent, and find verifiable root causes.

## 3. Establish a baseline before changing anything

A baseline is a representative set of measurements collected before optimizing. Clearly specify:

1. **Scenario:** which endpoint or use case, with what data and operations?
2. **Load:** how many concurrent requests, arrival rate, data volume, and read/write ratio?
3. **Environment:** which app version, JVM flags, database, network, cache, and hardware?
4. **Metrics:** latency, throughput, error rate, CPU, memory, GC, connection pools, query count, and database time.
5. **Percentiles:** p50, p95, p99, and max where relevant; never look only at the mean.

Example baseline table:

| Metric | Before optimization | Illustrative target |
|---|---:|---:|
| Throughput | 120 requests/sec | At least 150 requests/sec |
| Latency p50 | 110 ms | No significant increase |
| Latency p95 | 900 ms | Under 400 ms |
| Latency p99 | 1,800 ms | Under 800 ms |
| Error rate | 0.3% | No increase |
| Avg queries/request | 38 | Under 5 for this scenario |

These figures are purely illustrative examples of target setting. Real targets must stem from SLOs, user experience, and system load. Do not pick targets merely to make a change look successful.

### Measure percentiles instead of averages alone

Averages can conceal a slow subset of requests. If most requests finish in 100 ms while a small fraction take 2 seconds, p50 can look fine while p99 degrades experience. For critical endpoints, monitor p95/p99 by route or use case and track trends over time.

When comparing before and after, keep load generation, data distribution, and environment equivalent. Record error rates and resource usage too; a tweak that lowers p95 while doubling CPU or causing errors under high load may not be an improvement.

## 4. Use traces and profilers to locate the real bottleneck

### Distributed tracing and per-layer spans

Tracing visualizes a request's timeline across components. With proper instrumentation, you can observe spans for controllers, use cases, repositories, SQL queries, and external service calls.

~~~mermaid
flowchart LR
    A[Controller and mapping<br/>8 ms] --> B[Application use case<br/>18 ms]
    B --> C[Database query<br/>620 ms]
    C --> D[External service<br/>180 ms]
    D --> E[Serialization and response<br/>24 ms]
~~~

In this example, most time sits in the database and external service. Shaving a couple of method calls between controller and service will not make a major difference. Instead, inspect SQL execution plans, indexes, connection pools, or how the external service is called.

Across processes, propagate correlation/trace context to link spans. For async work, messages, or schedulers, pass context via metadata or appropriate instrumentation; do not assume request thread-locals automatically follow to worker threads.

### Profiling the JVM

Profilers pinpoint where CPU, memory, or wait time goes. For Java, Java Flight Recorder (JFR) and Java Mission Control help inspect:

- Hot methods and CPU utilization.
- Allocation rates, long-lived objects, and garbage collection pressure.
- Thread contention, monitor locks, and wait times.
- Socket/file I/O and runtime events.

If CPU is high, inspect hot methods or costly algorithms. If CPU is low while latency is high, inspect I/O, connection pools, locks, and downstream dependencies. If GC runs frequently, analyze allocations, object graphs, and heap size before changing layer structures.

Profilers differ in overhead and collection modes. Choose suitable settings, profile in a production-like environment, and compare against baseline. Do not extrapolate from a brief profiler snapshot or an unrepresentative run.

### Measure the database separately

Inspect SQL query counts, per-query durations, rows scanned/written, execution plans, and lock waits. Tools like `EXPLAIN` or `EXPLAIN ANALYZE` (depending on the DBMS) show whether queries use indexes or scan tables. Be cautious with analysis commands that execute real queries or add heavy load in production.

A slow query can often be fixed with indexes, adjusted joins, projections, pagination, or fewer calls. Verify that the application layer call path is truly the bottleneck before bypassing a layer.

## 5. Compare optimization options by cost and risk

Once the bottleneck is known, compare options from least invasive to most invasive:

| Option | Example | Boundary impact | Risks to verify |
|---|---|---|---|
| Query tuning inside adapter | Add index, fix join, eliminate N+1 | Preserves layer contracts | Indexes add write cost; query plans vary by data |
| Projection/read model | Select only screen-needed columns | Keeps read port, cuts ORM overhead | Keep mappings and data permissions aligned |
| Batching | Group multiple writes or reads into chunks | Keeps use case while changing execution | Large transactions, partial failures, memory, retries |
| Caching | Cache read results by key | Can preserve API | Stale data, invalidation, access scope, stampedes |
| Async processing | Offload long work to a queue | Changes response-time contract | Eventual consistency, retries, idempotency |
| Changing layer flow | Bypass use case or call adapter directly | Visible architectural impact | Skipping checks, transactions, audit, caching, validation |

Less invasive options are not always better; some cases warrant larger changes. Pick the solution offering measurable gains at an acceptable total cost, including future operational and maintenance costs.

## 6. Example: optimizing queries while preserving layer contracts

Suppose an order list screen needs only order ID, creation timestamp, and total amount. Currently the repository loads full entities with unneeded relationships, causing many queries and serializing a large graph.

Instead of letting the controller access `JpaRepository` directly, keep the read use case and optimize the adapter using a projection:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public record OrderSummary(
        UUID id,
        Instant createdAt,
        BigDecimal total
) {}

public interface OrderSummaryReader {
    List<OrderSummary> findRecent(int limit);
}

public interface FindRecentOrders {
    List<OrderSummary> execute(int limit);
}
~~~

The orchestrating use case validates the limit and invokes the read port:

~~~java
import org.springframework.stereotype.Service;

@Service
class FindRecentOrdersService implements FindRecentOrders {
    private final OrderSummaryReader reader;

    FindRecentOrdersService(OrderSummaryReader reader) {
        this.reader = reader;
    }

    @Override
    public List<OrderSummary> execute(int limit) {
        if (limit < 1 || limit > 200) {
            throw new IllegalArgumentException("Invalid limit");
        }
        return reader.findRecent(limit);
    }
}
~~~

The JDBC adapter selects only required columns:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import java.util.List;

@Repository
class JdbcOrderSummaryReader implements OrderSummaryReader {
    private final JdbcTemplate jdbc;

    JdbcOrderSummaryReader(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public List<OrderSummary> findRecent(int limit) {
        return jdbc.query("""
                select id, created_at, total
                from orders
                order by created_at desc
                limit ?
                """, (rs, rowNum) -> new OrderSummary(
                rs.getObject("id", java.util.UUID.class),
                rs.getTimestamp("created_at").toInstant(),
                rs.getBigDecimal("total")), limit);
    }
}
~~~

The controller continues calling the use-case contract:

~~~java
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderQueryController {
    private final FindRecentOrders findRecentOrders;

    OrderQueryController(FindRecentOrders findRecentOrders) {
        this.findRecentOrders = findRecentOrders;
    }

    @GetMapping
    List<OrderSummary> recent(
            @RequestParam(defaultValue = "50") int limit) {
        return findRecentOrders.execute(limit);
    }
}
~~~

This example assumes the database supports `LIMIT ?`; pagination syntax and UUID/timestamp mapping must fit your DBMS. Imports, types, and APIs may also need adjustments for your project's Java/Spring versions. What matters is that the consumer still calls the application contract, the adapter optimizes the query, and no JPA entity leaks into presentation.

After implementing, re-measure query count, SQL duration, p95/p99, allocations, and database load. If the projection drops query count from 38 to 2 and sharply lowers p95 without changing contracts, there is no need to create a layer-bypassing exception.

## 7. When can a shortcut be acceptable?

An exception may be considered when all of the following conditions hold simultaneously:

1. Repeated measurements prove the current path adds significant cost against a concrete SLO or performance requirement.
2. Boundary-preserving optimizations such as SQL tuning, projections, batching, caching, or smaller payloads were evaluated; if rejected, reasons are documented.
3. The shortcut is narrowly scoped, serves a single clear purpose, and creates no hidden dependencies for other flows.
4. Business rules, access control, tenant isolation, auditing, and consistency remain enforced where responsible.
5. An owner, protective tests, and review triggers exist when the system or load changes.

An example worth considering is a very high-traffic public product-card listing endpoint. It reads a single projection, performs no state transitions, coordinates no multiple sources, and enforces auth/policy checks cleanly at the boundary. A specialized query adapter might be allowed to serve the controller directly through a published read-only contract. This exception must be restricted to that specific endpoint and data type; never grant controllers open access to all repositories or entities.

Do not accept a shortcut if it skips authorization or critical domain rules, enables inconsistent writes, exposes internal entities, breaks transactions, drops auditing, or couples modules to one another's private schemas. Faster execution cannot compensate for corrupt data or security flaws.

## 8. Example of a controlled read exception

Suppose a public catalog endpoint only needs a list of display cards. A dedicated query port can return an immutable projection:

~~~java
import java.util.List;
import java.util.UUID;

public record CatalogCard(UUID id, String title, String thumbnailUrl) {}

public interface FeaturedCatalogReader {
    List<CatalogCard> findVisibleCards(int limit);
}
~~~

The controller uses the query port directly under an approved exception:

~~~java
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/catalog")
class FeaturedCatalogController {
    private final FeaturedCatalogReader reader;

    FeaturedCatalogController(FeaturedCatalogReader reader) {
        this.reader = reader;
    }

    @GetMapping("/featured")
    List<CatalogCard> featured(
            @RequestParam(defaultValue = "20") int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid limit");
        }
        return reader.findVisibleCards(limit);
    }
}
~~~

This is a short path from presentation to a read-only query port, skipping a generic application orchestration layer. The adapter still sits behind a small contract, returns only a projection, stays read-only, and never exposes entities or `JdbcTemplate`. Before adopting this pattern, clarify who enforces permissions, visibility rules, tenant filtering, and result limits. If those checks involve nontrivial application logic, put a query use case back in place to coordinate them.

This exception does not permit using the same path to update the catalog, change prices, or run business mutations. Writes continue going through use cases responsible for permissions and invariants. If later the endpoint needs multi-source coordination, complex policies, or actor-scoped caching, revisit the exception.

## 9. Documenting architectural exceptions

An exception should not live merely in verbal agreements or scattered comments. Record it in an Architecture Decision Record (ADR) or equivalent decision log. Minimum fields:

| Field | What to record |
|---|---|
| Context | Which flow is slow, who is impacted, and which SLO is missed? |
| Evidence | Baseline, traces, profiles, query plans, load tests, and measurement timestamps. |
| Options considered | Boundary-preserving optimizations evaluated and why chosen/rejected. |
| Decision | Exact shortcut, allowed callers/modules, and contract used. |
| Guardrails | Permissions, validation, transactions, audit, tenant isolation, data caps, and tests. |
| Owner | Team or person responsible for maintaining the exception. |
| Exit criteria | Metrics or changes requiring removal or redesign of the exception. |
| Review date | Scheduled re-evaluation date or trigger event. |

Example decision record:

~~~text
ADR: Allow FeaturedCatalogController to call FeaturedCatalogReader directly

Context:
- /catalog/featured endpoint has p95 of 420 ms at target load.
- Traces show 70% of overhead sits in unnecessary query orchestration steps.
- Endpoint reads only a public projection.

Decision:
- Permit this controller to call FeaturedCatalogReader.
- Return CatalogCard only; do not expose entities or general repositories.
- Cap limit at 100; keep visibility status and tenant filters per policy.

Guardrails:
- Permission and data-filtering tests.
- Architecture test allowlists only this specific dependency.
- Monitor p95, error rate, and query duration post-deployment.

Review:
- Re-evaluate in 90 days or when the endpoint adds business logic or new data sources.
~~~

Numbers and durations above are examples only. Real ADRs must reference actual measurements and named owners. Never record sensitive information, secrets, or customer data in decision records.

## 10. Using architecture tests to keep exceptions contained

Architecture tests catch unauthorized dependencies as code evolves. For example, a default rule can forbid controllers from depending on persistence packages, while allowing one documented dependency:

~~~java
// Illustrative pseudocode for the rule; package names and APIs depend on the project.
noClasses()
    .that().resideInAPackage("..presentation..")
    .should().dependOnClassesThat()
    .resideInAPackage("..persistence..")
    .allowDependency(
        "..presentation.catalog.FeaturedCatalogController",
        "..persistence.catalog.FeaturedCatalogReader");
~~~

The snippet above is pseudocode, not runnable ArchUnit syntax verbatim. In Java projects, use ArchUnit or an equivalent tool to express rules and exact allowlists. Scope exceptions to specific classes and interfaces; never allowlist entire `presentation` or `persistence` packages, or exceptions will spread rapidly.

Alongside dependency checks, write behavioral tests confirming the shortcut skips nothing essential:

- Access permissions and tenant isolation.
- Filtering rules for visible records.
- Pagination bounds and result size caps.
- Error handling, timeouts, and database unavailability.
- Consistency when data changes during reads.

An architecture test only verifies that the dependency path is permitted; it does not prove the endpoint is functionally right or secure. Combine unit tests, integration tests, and performance checks.

## 11. Re-measuring after optimization and monitoring in production

After making the change, rerun the exact baseline scenario and compare the same metrics. Never judge from a single request. Check:

- Steady-state and peak load close to production.
- p50/p95/p99 latency, throughput, and error rate.
- CPU, memory, allocations/GC, threads, and connection pools.
- Query count, query time, cache hit rate, and database resources.
- Behavior when dependencies slow down or disconnect.

If p95 drops while p99 spikes, investigate rare outliers or resource contention. If throughput increases while errors climb, the change fails the goal. If latency drops via caching yet serves stale data or leaks permissions, it is not a success.

Deployments can use canaries or phased rollouts to observe behavior before full expansion. Set rollback or halt thresholds tied to SLOs and error budgets. If the exception yields less gain than expected or creates heavy maintenance burden, revert to a design with cleaner boundaries.

## 12. Microbenchmarks vs. system benchmarks

JMH is helpful for measuring small Java snippets, such as comparing two object-mapping techniques or in-memory algorithms. It requires warm-up, multiple iterations, proper forks, and dead-code avoidance. A microbenchmark cannot represent end-to-end latency involving databases, networks, thread pools, and concurrent load.

For endpoints or use cases, run load tests and observe in a production-like environment. Benchmarks need representative datasets, explicit cache states, JVM warm-up, and load generators that do not themselves bottleneck. Record code version, config, dataset, and tooling for repeatability.

Do not use a single local run as sole justification for bypassing a layer. If results vary wildly, diagnose the source of variance before making architectural changes.

## 13. When should an exception be removed?

Revisit an exception when:

- SLOs are met after optimizing elsewhere or when traffic patterns shift.
- The endpoint acquires additional business rules, permission checks, or side effects.
- Other consumers start using the shortcut and creating new dependencies.
- The read-only contract becomes insufficient, requiring entities or extra internal data.
- Maintenance, testing, or incident cost outweighs the performance benefit.
- Storage technology or deployment topology changes, invalidating the original rationale.

Removing an exception is itself engineering work: migrate consumers back to standard contracts, delete the allowlist entry, update the ADR, and re-measure to confirm targets still hold. Never treat an exception as permanent merely because it once solved a bottleneck.

## 14. Self-review before allowing a shortcut

1. Do measurements prove the bypassed layer or call is a significant bottleneck?
2. Have traces, profiles, query plans, and external dependencies been checked?
3. Could boundary-preserving optimizations, projections, batching, or caching meet the goal?
4. Which responsibilities would the shortcut skip: permissions, validation, transactions, audit, cache, or invariants?
5. Who owns the new contract and adapter? Which consumers are allowed to use it?
6. Is there an ADR recording evidence, decision, guardrails, and review criteria?
7. Do architecture tests enforce a narrow allowlist and do behavioral tests protect rules?
8. Have p95/p99, throughput, errors, and resources been re-measured after the change?
9. Are rollback or exception-removal criteria defined if gains fall short?

## Conclusion

Shortcuts across layers should only be considered after measurements reveal a real bottleneck and contract-preserving optimizations cannot meet targets. Use traces, profiles, benchmarks, and realistic load to diagnose causes, then pick a solution with clear gains and acceptable risk. When an exception is needed, confine it to a specific flow, uphold business and security guarantees, document the decision with an owner and review criteria, and protect it with architecture tests and post-deployment telemetry. In this way, performance improves while layered structure remains understandable, testable, and maintainable.
