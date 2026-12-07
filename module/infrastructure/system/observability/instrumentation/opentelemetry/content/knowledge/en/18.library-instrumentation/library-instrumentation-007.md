# Measuring Database Access and Cache Operations

Database and cache accesses typically lie directly on the request path, so latency or failures in these two layers can immediately impact the response time of a Java/Spring Boot application. OpenTelemetry helps observe individual calls through traces and track overall trends through metrics. When both signals are combined properly, operations teams can pinpoint slow individual requests while also seeing whether the issue is widespread.

A key principle is to rely on automatic instrumentation when the running library and version are supported, and add manual instrumentation for business semantics or unsupported libraries. For databases, JDBC instrumentation usually creates a client span around query calls. For caches, some clients like Redis may be instrumented depending on the agent and library version; when automatic spans are absent, operations can be wrapped in the cache adapter/client. Metrics should measure call counts, latency, errors, and hit/miss outcomes using bounded attribute sets.

## What Should Be Observed?

Databases and caches have different characteristics, so measurements should align with operational questions:

| Component | Traces | Metrics |
| --- | --- | --- |
| Database | SELECT/INSERT/UPDATE operations, DB call duration, errors, and relationship to parent request. | Operation counts by type, latency distribution, error rate, connection pool state. |
| Cache | GET/SET/DEL commands or cache abstraction operations, remote cache call duration, and errors. | Operation count, hit/miss, latency, errors, evictions, and cache size if exposed by the client. |

A trace answers "which query was this request waiting on?"; a histogram answers "for what percentage of requests did query latency spike?". Hit/miss counters detect dropping cache hit ratios; a specific GET span shows whether the cache server itself responded slowly.

Never use metrics to store individual queries, cache keys, or request IDs. High-cardinality identifiers belong in traces or logs after reviewing security policies.

## Database Spans with OpenTelemetry Java Agent

When an application uses JDBC, the Java Agent can instrument supported JDBC calls and create `CLIENT` spans. The span is usually placed beneath the active request span or business span. Database attributes follow the Semantic Conventions of the instrumentation version, describing the database system, operation, namespace/database, and target server.

Example of a Spring MVC request calling a repository via `JdbcTemplate`:

```text
SERVER: POST /orders
└── INTERNAL: order.create
    └── CLIENT: SELECT orders
```

The agent-created JDBC span shows query duration inside the end-to-end trace. Exact span names and attributes depend on the driver, agent release, and capture configuration. Verify actual spans in the Collector/backend and consult the Semantic Conventions for your exact version.

Example repository using `JdbcTemplate`:

```java
@Repository
public class OrderRepository {
    private final JdbcTemplate jdbcTemplate;

    public OrderRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public Order findById(long orderId) {
        return jdbcTemplate.queryForObject(
                "select id, status from orders where id = ?",
                (rs, rowNum) -> new Order(
                        rs.getLong("id"),
                        rs.getString("status")),
                orderId);
    }
}
```

When the Java Agent supports the JDBC driver in use, do not add a manual span around the exact `queryForObject()` call merely to measure DB time. The agent span already represents the technical operation. If you need business semantics like `order.load-for-checkout`, you can create an `INTERNAL` span at the service/repository boundary with a clear purpose, without creating a second `CLIENT` span describing the same query.

## Semantic Attributes for Databases

Prefer attributes defined by the Database Semantic Conventions supported by your instrumentation version. Common attributes include:

- `db.system.name`: database management system, such as PostgreSQL or MySQL.
- `db.namespace`: database/schema accessed, when determinable by instrumentation.
- `db.operation.name`: operation type such as SELECT, INSERT, or UPDATE, when determinable.
- `server.address` and `server.port`: database server address and port when available.
- `error.type`: error type per instrumentation convention when an operation fails.

Semantic attribute names and stability statuses can change across Semantic Conventions versions. Do not add every attribute blindly to every span; inspect actual output and corresponding documentation. Never record passwords, connection strings with credentials, bind parameter values, or sensitive query results in attributes.

SQL statements can contain literals, emails, account numbers, or user data. If statement capture is needed for diagnostics, prefer normalized/sanitized statements and enable capture under an approved policy. Avoid capturing raw query text or bind parameters in production without evaluating security and cardinality impacts.

## Metrics for Database Operations

Database metrics should focus on aggregate quantities:

- Operation counts grouped by operation type (SELECT/INSERT/UPDATE/DELETE).
- Operation duration histograms.
- Failed operation counts grouped by bounded error categories.
- Connection pool metrics: active, idle, pending connections, and connection wait time if exposed by the pool library.

Some instrumentation or pool libraries emit their own metrics; availability and metric names depend on the agent/starter, Micrometer bridge, and library version. Do not assume enabling JDBC spans automatically provides connection pool metrics. With HikariCP in Spring Boot, you can use existing Micrometer instrumentation and configure a suitable bridge/exporter to send metrics to the OpenTelemetry backend; avoid exporting the same metric through two pipelines.

Example recording custom business-level metrics around a repository call when separate aggregates are needed:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import org.springframework.stereotype.Component;

@Component
public class DatabaseOperationMetrics {
    private static final AttributeKey<String> SYSTEM =
            AttributeKey.stringKey("db.system.name");
    private static final AttributeKey<String> OPERATION =
            AttributeKey.stringKey("db.operation.name");
    private static final AttributeKey<String> OUTCOME =
            AttributeKey.stringKey("app.db.outcome");

    private final LongCounter operations;
    private final DoubleHistogram duration;

    public DatabaseOperationMetrics(io.opentelemetry.api.metrics.Meter meter) {
        this.operations = meter.counterBuilder("app.db.operations")
                .setUnit("{operation}")
                .setDescription("Database operations performed by the application")
                .build();
        this.duration = meter.histogramBuilder("app.db.operation.duration")
                .setUnit("s")
                .setDescription("Duration of application database operations")
                .build();
    }

    public <T> T record(String operation, java.util.function.Supplier<T> action) {
        long started = System.nanoTime();
        String outcome = "success";
        try {
            return action.get();
        } catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        } finally {
            Attributes attributes = Attributes.of(
                    SYSTEM, "postgresql",
                    OPERATION, operation,
                    OUTCOME, outcome);
            operations.add(1, attributes);
            duration.record((System.nanoTime() - started) / 1_000_000_000.0,
                    attributes);
        }
    }
}
```

This example illustrates a custom business-layer metric; if instrumentation already emits an equivalent metric, do not create a duplicate. `app.db.outcome` is an application-specific attribute, while `db.system.name` and `db.operation.name` must align with the Semantic Conventions version deployed. If the system uses multiple databases, read the system value from normalized configuration rather than arbitrary input strings.

## Cache Spans: Hit, Miss, and Remote Operations

A cache can be in-memory or remote such as Redis. For a remote cache, a GET/SET command calls an external dependency and usually fits a `CLIENT` span when automatic instrumentation is absent. For a local cache, reads are internal work and generally do not need a span per read if overhead is very low; aggregate metrics may suffice.

A trace can depict a cache flow like this:

```text
SERVER: GET /products/{id}
└── INTERNAL: product.load
    ├── CLIENT: Redis GET
    └── CLIENT: PostgreSQL SELECT   (only on cache miss)
```

On a cache hit, the application returns data without querying the database. On a miss, the database span follows. Thus, traces distinguish whether a slow request came from Redis, the DB, or post-fetch processing logic.

## Instrumenting Redis Cache When Auto Instrumentation Is Missing

If the Redis client/version in use is not auto-instrumented or extra semantics are needed, you can wrap operations in the cache adapter. The example below uses `StringRedisTemplate` and creates a span for GET:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.context.Scope;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

@Component
public class RedisCacheAccess {
    private static final AttributeKey<String> SYSTEM =
            AttributeKey.stringKey("app.cache.system");
    private static final AttributeKey<String> OPERATION =
            AttributeKey.stringKey("app.cache.operation");
    private static final AttributeKey<String> RESULT =
            AttributeKey.stringKey("app.cache.result");

    private final StringRedisTemplate redis;
    private final Tracer tracer;
    private final LongCounter operations;
    private final DoubleHistogram duration;

    public RedisCacheAccess(StringRedisTemplate redis,
                            Tracer tracer,
                            io.opentelemetry.api.metrics.Meter meter) {
        this.redis = redis;
        this.tracer = tracer;
        this.operations = meter.counterBuilder("app.cache.operations")
                .setUnit("{operation}")
                .setDescription("Cache operations by outcome")
                .build();
        this.duration = meter.histogramBuilder("app.cache.operation.duration")
                .setUnit("s")
                .setDescription("Duration of cache operations")
                .build();
    }

    public String get(String key) {
        Span span = tracer.spanBuilder("cache.get")
                .setSpanKind(SpanKind.CLIENT)
                .startSpan();
        long started = System.nanoTime();
        String result = "error";

        try (Scope scope = span.makeCurrent()) {
            String value = redis.opsForValue().get(key);
            result = value == null ? "miss" : "hit";
            span.setAttribute("app.cache.result", result);
            return value;
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            Attributes attributes = Attributes.of(
                    SYSTEM, "redis",
                    OPERATION, "get",
                    RESULT, result);
            operations.add(1, attributes);
            duration.record((System.nanoTime() - started) / 1_000_000_000.0,
                    attributes);
            span.end();
        }
    }
}
```

This example creates one `CLIENT` span and two metrics per GET call. `result` has three bounded values—`hit`, `miss`, `error`—allowing outcome analysis without unbounded cardinality. `key` is omitted from spans and metrics because cache keys may contain sensitive data and differ per request.

In a real project, if the Java Agent already creates a Redis client span for the same GET command, do not keep a manual `cache.get` span wrapping the exact same technical operation. Instead, keep business metrics if needed, or create a `product.cache-lookup` span at the business layer with a clearly distinct purpose. Pick one span owner per boundary to avoid duplicates.

## Naming and Attributes for Cache

Not every cache library has identical Semantic Conventions support. Use standard conventions if provided by your current instrumentation version; otherwise, define an application-specific namespace and document its meaning.

Example custom attributes with bounded value domains:

| Attribute | Example | Notes |
| --- | --- | --- |
| `app.cache.system` | `redis`, `caffeine` | Standardized implementation name. |
| `app.cache.operation` | `get`, `put`, `evict` | Bounded operation name. |
| `app.cache.result` | `hit`, `miss`, `error` | Operation outcome. |
| `app.cache.region` | `product`, `session`, `catalog` | Preconfigured cache region name. |

Avoid attributes such as `cache.key`, `user.id`, `session.id`, or raw URLs in metrics. Even on spans, only record keys or business identifiers if there is a clear diagnostic need and security policy permits; usually avoid them altogether.

## Cache Hit Ratio and How to Calculate It

You can compute the hit ratio from counters sharing the same dimension set:

\[
\text{hit ratio} = \frac{\text{cache hits}}{\text{cache hits} + \text{cache misses}}
\]

Only count hits and misses for read operations that can be clearly classified. Do not lump connection errors into the hit/miss denominator as misses; track errors separately. Merging `error` into `miss` artificially depresses the hit ratio and makes it hard to distinguish empty cache entries from an unreachable cache.

Monitor concurrently:

- `app.cache.operations` by operation and result.
- `app.cache.operation.duration` to track p50/p95/p99 latency.
- Hit/miss ratio by bounded cache region.
- Connection errors, timeouts, and retries.
- Evictions or cache size if the client offers reliable gauges/counters.

A high hit ratio does not guarantee good cache health: the cache may still suffer high latency or rising errors. Conversely, a high miss ratio may be expected when workloads see many new keys. Always interpret hit ratio alongside latency, error rates, and business access patterns.

## Combining Traces, Metrics, and Connection Pools

Traces reveal an individual DB/cache call and its place in a request. Metrics reveal how frequently a problem occurs. Connection pool metrics add resource visibility before requests even reach the DB.

For example, when p95 request latency spikes:

1. Check `db` or `cache` duration metrics to see which dependency group got slower.
2. Open a representative trace to see which span took time and whether retries/exceptions occurred.
3. Inspect pool active/idle/pending counts to tell whether the app waited for a connection or waited on the DB executing the query.
4. Compare cache hit ratios to check if higher misses shifted extra load onto the DB.
5. Follow trace-correlated logs to inspect detailed error messages.

If Micrometer metrics come from HikariCP or a cache client, verify they are exported via only one pipeline. Configuring multiple registries/bridges can duplicate measurements under different names or units. Check units, Resource, and metric temporality before building dashboards.

## Cardinality and Sensitive Data

Metrics should use small, stable attribute domains. Dangerous attributes include:

- Database query text or SQL containing literals.
- Database connection strings, usernames, or uncontrolled dynamic schemas.
- Cache keys, user IDs, session IDs, order IDs.
- Request IDs, trace IDs, or URLs containing identifiers.
- Free-form exception messages.

These values can explode time series counts, increase storage costs, and expose sensitive data. Use `db.operation.name`, error categories, cache regions, and normalized operations. Trace IDs should link traces and logs, not serve as metric dimensions.

Head sampling or tail sampling for traces does not replace metrics. Aggregate metrics must still be recorded even when a trace is dropped by sampling. Therefore, never place counter/histogram recording logic inside a `span.isRecording()` check.

## Configuring the Collector to Receive Traces and Metrics

The OpenTelemetry Collector needs an OTLP receiver and pipelines for the signals emitted by the application. Example test configuration:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch: {}

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

The debug exporter works well locally/in tests to verify database/cache spans and metric data points. Do not use detailed output in production if attributes may contain sensitive information. In real environments, configure exporters to your backend along with TLS/authentication, retries, queues, and retention per operational requirements.

## Testing Database and Cache Instrumentation

A practical verification flow:

1. Start the application with the Java Agent or Spring Boot integration pointing its OTLP endpoint at a test Collector.
2. Send a request that triggers reading data through the cache.
3. Run first with a cache miss to observe the cache span/metric and the DB span.
4. Repeat with the same data to trigger a cache hit; verify the DB call disappears when the cache works properly.
5. Simulate a Redis timeout or failing DB query in test; verify span status, exception event, and metric outcome.
6. Check Resource, span parent-child hierarchy, operation names, latency, and normalized attributes.
7. Verify metric attributes contain no sensitive keys/IDs/queries and series combinations do not grow unexpectedly.
8. Verify there is only one span per technical call; if a manual span exists, verify it adds semantics distinct from auto instrumentation.

If database spans are missing, check whether the JDBC driver and agent version are supported, whether the call actually goes through JDBC, and whether instrumentation was disabled. If cache spans are missing, check cache client/version support, corresponding auto instrumentation, or whether the manual wrapper was invoked. If spans appear without metrics, check the meter/provider, reader/exporter, and Collector metrics pipeline.

## Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating manual JDBC spans duplicating the Java Agent | Trace has two spans for the same query. | Use automatic spans or manual instrumentation at a distinct business boundary. |
| Recording every cache key as an attribute | Cardinality explodes and data may leak. | Record only normalized cache region/operation/result. |
| Treating cache misses as errors | Inflates error rate falsely and obscures cache analysis. | Distinguish `miss` from `error`. |
| Monitoring only hit ratio | Misses latency, timeouts, and connection errors. | Track hit/miss alongside histograms and error counters. |
| Logging raw SQL/bind parameters verbatim | Sensitive data exposure and cardinality risk. | Normalize queries, restrict capture, and follow policy. |
| Enabling only traces and expecting connection pool metrics | Missing visibility into pool saturation. | Configure pool instrumentation/bridges separately. |
| Recording metrics only when span is recording | Metrics drop under sampling. | Record metrics independently of sampling decisions. |

## Implementation Principles for Java/Spring Boot

- Use the Java Agent or supported library instrumentation for JDBC and cache clients before writing manual spans.
- Verify exact driver/client versions against the deployed agent release.
- Use `CLIENT` spans for remote database/cache calls; local cache lookups may need only metrics or meaningful `INTERNAL` spans.
- Use Semantic Conventions for database attributes when supported by your instrumentation version; use a custom namespace for cache when standard conventions are not yet applicable.
- Record counters and histograms for operation counts, latency, errors, and hit/miss.
- Use bounded attributes; never put query text, cache keys, or individual IDs into metric dimensions.
- Monitor connection pools separately from DB client spans.
- Avoid duplicate instrumentation across Java Agent, starter, and manual code.
- Validate traces and metrics at the Collector/backend using cache hit, miss, and dependency error scenarios.

Effective database and cache observability requires both individual operation visibility and aggregate trend analysis. Auto instrumentation provides client spans for supported libraries; metrics supply counts, latency, errors, and hit/miss rates; manual instrumentation should only be added when it provides semantics not already captured. For Java/Spring Boot, standardize attributes, protect query/cache data, and verify both traces and metrics at the Collector to accurately isolate slow or failing dependencies.
