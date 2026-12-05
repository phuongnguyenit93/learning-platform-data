# Metrics, Traces, and Correlated Logging Without Exposing Raw Identifiers

Spring Session stores session state in a shared store such as Redis or JDBC so multiple instances can serve the same user. When an incident happens, operations teams need to know which requests read or wrote a session, which repository was slow, which node threw errors, and whether sessions expired or were revoked. This observability must be achieved without placing raw session IDs, cookies, tokens, user IDs, or identifying data into metrics, traces, or logs.

A session ID is a bearer credential: anyone holding a valid ID can try to hijack the session. Therefore, logging raw IDs for quick search creates a session hijacking risk. Putting IDs into metric tags also blows up cardinality, inflating metrics memory and making aggregation difficult. Trace attributes and baggage can likewise be copied across many services, exporters, and storage backends.

This lesson builds a Spring Session observability approach using three complementary signals: metrics to measure trends and latency, traces to follow a request's path, and structured logs to capture essential context. The focus is on low-cardinality labels, trace IDs/request IDs for correlation, redacting sensitive data, and using controlled pseudonymized identifiers only when genuinely needed for investigations.

## 1. The three observability signals play different roles

Metrics, traces, and logs answer different questions:

| Signal | Primary question | Spring Session example |
|---|---|---|
| Metric | What is rising, falling, or breaching thresholds? | Repository timeout rate, save latency, serialization error counts |
| Trace | Which components did a request traverse and where did it slow down? | HTTP request → WebSession → Redis GET → handler → Redis write |
| Log | What happened in a specific case? | Repository save failed due to timeout on node version V2 |
| Event | Is there a lifecycle change to react to? | Session expired, deleted, or created |

Do not use logs as a substitute for metrics on long-term trends. Do not use metrics to store individual session IDs. Do not create trace spans for every tiny step if overhead outweighs diagnostic value.

A sound design uses metrics to detect problems, traces to pinpoint slow segments, and logs to explain specific events. All three share a trace ID or request ID whenever possible, without ever needing to share a session ID.

## 2. Identifiers that must never be recorded raw

Treat the following fields as sensitive in telemetry:

- Session IDs, cookie values, and headers carrying session IDs.
- Authorization headers, access tokens, refresh tokens, and CSRF tokens.
- User IDs, emails, phone numbers, or usernames when unnecessary.
- Principals, `SecurityContext`, and full authorities.
- Session attribute contents such as carts, profiles, preferences, or business state.
- Query strings that may contain tokens, auth codes, or personal data.
- Request/response payloads containing login credentials or user data.

In particular, never log raw request/response headers when `Cookie` or `Authorization` is present. Never dump whole `HttpServletRequest`, `ServerWebExchange`, `WebSession`, or `SecurityContext` objects via uncontrolled `toString()` calls.

Dangerous logging examples:

~~~java
log.debug("Session loaded: {}", session);
log.info("Incoming Cookie header: {}", request.getHeader("Cookie"));
log.info("Authenticated principal: {}", authentication);
~~~

These lines can write session IDs, attributes, principals, or authentication data into logs depending on the implementation. Instead, log operation, repository, outcome, duration, application version, and request correlation ID.

## 3. Use low-cardinality metric labels

Metric backends like Prometheus create one time series per combination of metric name and label values. Adding session ID, user ID, or request ID as a label can spawn a new series for every session/request. Series count explodes, putting pressure on memory, CPU, storage, and queries.

Good labels usually come from small, stable value sets:

| Label | Example valid values |
|---|---|
| repository | redis, jdbc |
| operation | create, find, save, delete |
| outcome | success, not_found, timeout, unavailable, error, cancelled |
| application_version | v1, v2, or a fixed release |
| region | ap-southeast-1, eu-west-1 |
| node_pool | web-a, web-b |
| error_category | timeout, connection, serialization, unknown |

Never use as labels:

- sessionId
- userId
- email
- username
- requestId
- traceId
- raw URL or query string
- exception message
- attribute values
- full IP address without an operational justification and dedicated policy

Exception class names can also have high cardinality if an application uses dynamic or proxy-generated classes. Prefer mapping to a fixed `error_category` set.

Reasonable metric examples:

~~~text
spring_session_repository_operations_total{
  repository="redis",
  operation="find",
  outcome="success"
}

spring_session_repository_operation_seconds_bucket{
  repository="redis",
  operation="save",
  outcome="success",
  le="0.1"
}
~~~

Unsafe, unscalable examples:

~~~text
spring_session_save_total{session_id="a7f..."}
http_requests_total{user_id="user-93821"}
~~~

A practical rule: if a label can take a new value per user or per request, it is unsuitable as a metric dimension.

## 4. Choosing key metrics for Spring Session

You do not need hundreds of metrics. Start with operations that directly impact reliability and latency:

| Metric | Type | Purpose |
|---|---|---|
| repository operations | Counter or Timer count | Count create/find/save/delete |
| repository operation duration | Timer/Histogram | Track p50, p95, p99 |
| repository errors | Counter | Count timeout, unavailable, serialization |
| session expired/deleted | Counter | Observe lifecycle and cleanup |
| session created | Counter | Track session creation rate |
| active session estimate | Gauge | Monitor overall scale if an efficient source exists |
| storage connection pool | Gauge | Monitor pool exhaustion or waiting connections |
| Redis command latency | Timer | Separate repository slowness from Redis slowness |
| JDBC query latency | Timer | Separate repository slowness from database slowness |
| session serialization size | Distribution summary | Detect oversized payloads without recording contents |

A Timer already provides count and total time; avoid creating a separate counter for the exact same operation unless clearly justified. Configure histogram buckets and percentiles per SLA rather than enabling every bucket on every metric.

### Measurements to keep separate

- `find` hit vs. `find` miss: a miss is a normal business outcome, not necessarily an error.
- `save` success, `save` failure, and `save` timeout.
- `delete` success and `delete` not found if needed.
- Serialization failures vs. storage connection failures.
- Session expired events vs. session deleted events.
- Connection pool wait time vs. command execution time.

Do not treat `not_found` as a system error. An unusual spike in miss rate can indicate missing cookies, deleted sessions, namespace mismatch, or overly short TTLs, which should be cross-checked with traces and logs.

## 5. Configuring Actuator and Micrometer

Spring Boot Actuator integrates Micrometer to expose metrics to observability backends. Exact dependencies and endpoints depend on your stack; example Prometheus configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: when_authorized
  metrics:
    tags:
      application: spring-session-service
~~~

If using the Prometheus registry, add the registry dependency matching your project's Spring Boot version. Never expose metrics endpoints publicly without network/authentication controls. Endpoints can reveal system structure, pool names, versions, and operational status.

Micrometer provides `MeterRegistry` for creating `Counter`, `Timer`, `Gauge`, and `DistributionSummary`. Follow consistent naming conventions and standard time units supported by Micrometer.

Never inject dynamic per-request tags into `management.metrics.tags`. Global tags should be bounded values like application, environment, or region.

## 6. Timing synchronous repository operations

For synchronous Servlet `SessionRepository`, you can wrap the repository with a decorator to measure operations. The example below illustrates timing and outcome classification; adjust generic types/imports for your Spring Session version.

~~~java
final class TimedSessionRepository<S extends Session>
        implements SessionRepository<S> {

    private final SessionRepository<S> delegate;
    private final MeterRegistry registry;
    private final String repositoryName;
    private final Function<RuntimeException, String> classifier;

    TimedSessionRepository(
            SessionRepository<S> delegate,
            MeterRegistry registry,
            String repositoryName,
            Function<RuntimeException, String> classifier) {
        this.delegate = delegate;
        this.registry = registry;
        this.repositoryName = repositoryName;
        this.classifier = classifier;
    }

    private <T> T record(
            String operation,
            Supplier<T> action) {

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            T result = action.get();
            if ("find".equals(operation) && result == null) {
                outcome = "not_found";
            }
            return result;
        } catch (RuntimeException error) {
            outcome = classifier.apply(error);
            throw error;
        } finally {
            sample.stop(Timer.builder(
                    "spring.session.repository.operation")
                .tag("repository", repositoryName)
                .tag("operation", operation)
                .tag("outcome", outcome)
                .register(registry));
        }
    }

    private void recordVoid(String operation, Runnable action) {
        record(operation, () -> {
            action.run();
            return Boolean.TRUE;
        });
    }

    @Override
    public S createSession() {
        return record("create", delegate::createSession);
    }

    @Override
    public void save(S session) {
        recordVoid("save", () -> delegate.save(session));
    }

    @Override
    public S findById(String id) {
        return record("find", () -> delegate.findById(id));
    }

    @Override
    public void deleteById(String id) {
        recordVoid("delete", () -> delegate.deleteById(id));
    }
}
~~~

This illustrative snippet requires the corresponding imports such as `Session`, `SessionRepository`, `MeterRegistry`, `Timer`, `Supplier`, and `Function`. The classifier function should map Redis/JDBC exceptions to a small, fixed set of outcomes—such as `timeout`, `unavailable`, `serialization`, or `error`. Never use exception messages or dynamic class names as tags.

Notes:

- Do not pass `id` into `record()`, tags, or logs.
- Do not catch exceptions and return fake results; the decorator must rethrow errors.
- Do not create a separate Timer per session.
- Register the decorator properly so you do not create a cycle where the delegate points back to the decorator itself.
- Avoid duplicate instrumentation if the driver or framework already emits the same measurement.
- If `save` is called very frequently, measure instrumentation overhead too.

For implementations with checked exceptions, adjust the functional interface to preserve signatures without losing the root cause.

## 7. Measuring reactive publishers without losing cancellation

For `ReactiveSessionRepository`, do not measure duration by starting a Timer when constructing a `Mono` and stopping it immediately. I/O executes only upon subscription. Place instrumentation inside `Mono.defer` and finalize it when the publisher emits complete, error, or cancel.

Example for a `find` operation:

~~~java
Mono<Session> findTimed(String id) {
    return Mono.defer(() -> {
        Timer.Sample sample = Timer.start(registry);
        AtomicReference<String> outcome =
                new AtomicReference<>("success");

        return delegate.findById(id)
            .doOnSuccess(session -> {
                if (session == null) {
                    outcome.set("not_found");
                }
            })
            .doOnError(error ->
                outcome.set(classify(error)))
            .doFinally(signal -> {
                if (signal == SignalType.CANCEL) {
                    outcome.set("cancelled");
                }

                sample.stop(Timer.builder(
                        "spring.session.repository.operation")
                    .tag("repository", "redis")
                    .tag("operation", "find")
                    .tag("outcome", outcome.get())
                    .register(registry));
            });
    });
}
~~~

This example assumes fields `registry` and `delegate` are declared. For `Mono<S>`, `doOnSuccess` receives `null` when the publisher completes empty; that is why it can be classified as `not_found`. For `save`'s `Mono<Void>`, `null` is normal completion and must not be classified as a miss.

Cancellation only indicates the subscriber canceled the publisher. It does not prove Redis/the database did not write. The `cancelled` outcome is a telemetry signal, not a conclusion about durable state.

## 8. Distinguishing miss, expired, and error

From an observability standpoint, classify these three cases differently:

| Outcome | Meaning | Metric/error policy |
|---|---|---|
| success | Repository returned a session | Success |
| not_found | ID absent or already expired | Normal miss |
| expired | Repository determined the session expired | Separate event/counter if distinguishable |
| timeout | Result not received in time | Infrastructure error |
| unavailable | Redis/JDBC unreachable | Infrastructure error |
| serialization | Failed to read/write payload | Data or compatibility error |
| cancelled | Publisher canceled | Record cancellation; do not infer rollback |
| error | Other error | Classify by exception category |

A simple repository may return `null`/empty for both nonexistent and expired sessions. If the implementation provides no separate reason, do not pretend you can accurately measure `expired`. You can use backend expiration events or cleanup metrics, documenting the source and limitations of those numbers.

## 9. Tracking session lifecycle events

Spring Session provides events such as session created, deleted, and expired depending on the repository and event-publishing mechanism. Listeners can increment counters or emit structured logs.

Example:

~~~java
@Component
class SessionLifecycleMetrics {

    private final Counter created;
    private final Counter deleted;
    private final Counter expired;

    SessionLifecycleMetrics(MeterRegistry registry) {
        this.created = registry.counter("spring.session.lifecycle",
                "event", "created");
        this.deleted = registry.counter("spring.session.lifecycle",
                "event", "deleted");
        this.expired = registry.counter("spring.session.lifecycle",
                "event", "expired");
    }

    @EventListener
    void onCreated(SessionCreatedEvent event) {
        created.increment();
    }

    @EventListener
    void onDeleted(SessionDeletedEvent event) {
        deleted.increment();
    }

    @EventListener
    void onExpired(SessionExpiredEvent event) {
        expired.increment();
    }
}
~~~

Event/package names and emission capability depend on the Spring Session module/version. Check the actual event classes in your dependencies. Some repositories require keyspace notifications, a listener container, or extra configuration to receive expiration events. JDBC cleanup does not necessarily emit events identically to Redis expiration.

Events may be duplicated or dropped in certain distributed scenarios. Never use the event stream as the sole source of truth for whether a session still exists. Repository lookups and persisted store state remain the authority for session validity.

Never log the raw event object if it contains the session ID or attribute data. Listeners should only increment counters by event type, repository, and node pool.

## 10. Tracing requests and repository operations

Traces follow a single request across components. A trace may look like:

~~~mermaid
flowchart TD
    A[HTTP server span] --> B[WebSession lookup span]
    B --> C[Redis GET / JDBC SELECT span]
    A --> D[Application handler span]
    D --> E[Session save span]
    E --> F[Redis write / JDBC UPDATE span]
~~~

Traces should help answer:

- Which node/version handled the request?
- Was time spent in the handler, repository, or storage driver?
- Were there retries or timeouts?
- Did save complete before response commit?
- Did the error happen in find, serialize, save, or delete?
- Did the trace pass through a gateway or another service?

Use Micrometer Observation/Micrometer Tracing or OpenTelemetry instrumentation compatible with Spring Boot. When auto-instrumentation already exists for HTTP, Redis, or JDBC, inspect existing traces before adding manual spans. Duplicate spans add noise and overhead.

Spans should describe the operation and repository type, such as `spring.session.find` or `spring.session.save`. Never place session IDs, user IDs, cookies, or raw URLs in span attributes.

## 11. Trace IDs and span IDs for correlation

A trace ID identifies a trace; a span ID identifies one unit of work within that trace. These values are generated for telemetry and are not session credentials. They can appear in logs to link log lines to the trace backend.

As requests traverse services, trace context is typically propagated via W3C Trace Context headers such as `traceparent`. Let the tracing library manage propagation and validate headers per standard.

Do not confuse:

- `traceId`: identifies an observability trace.
- `spanId`: identifies a span within a trace.
- `requestId`: identifies a request within a system or gateway scope.
- `sessionId`: identifies a session, which is a sensitive credential.

A trace ID can have wide scope and be persisted in many systems. Even though it is not a credential, still restrict sensitive details inside trace attributes and baggage. Never stuff a session ID into baggage to make traces easier to search.

## 12. Using Observation for custom session operations

If you need spans/observations for a custom repository, use Micrometer Observation. Example for a synchronous operation:

~~~java
Observation observation = Observation
    .createNotStarted("spring.session.repository.find", observationRegistry)
    .lowCardinalityKeyValue("repository", "redis")
    .lowCardinalityKeyValue("operation", "find");

return observation.observe(() -> delegate.findById(id));
~~~

The example does not add IDs to the observation. Low-cardinality keys must hold bounded values. If adding an exception category, use a normalized value set and avoid exception messages.

Observations can be exported as both metrics and traces depending on configured handlers. Therefore, tags attached to an observation must obey the same cardinality and privacy rules as metrics/spans.

For reactive publishers, never create an observation and close it immediately before the publisher executes. Use a reactive observation operator or place the observation inside `Mono.defer` and close it when the publisher terminates. Ensure cancellation is recorded as well. Never leave an Observation open after a request has ended.

## 13. Structured logging and correlation fields

Structured logs allow querying by field rather than parsing free-form strings. Useful fields:

- timestamp
- level
- service
- environment
- applicationVersion
- instance or nodePool
- operation
- repository
- outcome
- durationMs
- traceId
- spanId
- requestId
- errorCategory

Never log session IDs, cookies, tokens, principals, or attributes. Never log raw URLs containing unsanitized query strings.

Safe JSON log example:

~~~json
{
  "timestamp": "2026-11-26T09:15:30Z",
  "level": "WARN",
  "service": "spring-session-service",
  "applicationVersion": "v2",
  "nodePool": "web-a",
  "operation": "session.save",
  "repository": "redis",
  "outcome": "timeout",
  "durationMs": 2000,
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "requestId": "req-7a12",
  "errorCategory": "timeout"
}
~~~

Values in the example are fictitious. Never add `sessionId` or `cookie` fields to the JSON. If `requestId` is client-supplied, validate its length/characters and never use it for authentication or authorization. Gateways may generate a fresh internal request ID to prevent log injection.

## 14. MDC in Servlet and Reactor Context in WebFlux

In Servlet MVC, a request typically executes on one thread during processing. MDC (Mapped Diagnostic Context) can hold `traceId`/`spanId`/`requestId` so the logger attaches them to every log line. Clear MDC after the request to prevent context leakage when threads are reused.

In WebFlux, execution can hop threads between operators. `ThreadLocal`/MDC does not automatically follow the reactive chain. Do not set MDC in one operator and assume downstream operators will always see it.

Safe approaches:

- Use Micrometer Tracing/Observation with built-in context propagation.
- Use Reactor Context for correlation data inside reactive pipelines.
- Enable context propagation per the guide for your Spring Boot/Reactor version.
- Never pass session IDs inside Reactor Context.
- Test logging across thread switches, retries, and async callbacks.
- Avoid hand-rolling a `ThreadLocal` bridge without understanding cleanup lifecycles.

Reading trace context from Reactor Context depends on specific tracing APIs; prefer letting logging/tracing integrations populate `traceId`/`spanId` automatically. If a custom `requestId` is needed, place it in Reactor Context with compatible context propagation rather than a static mutable field.

## 15. Correlating requests without session IDs

You can use request IDs or trace IDs to connect logs, traces, and metric events:

1. Gateway generates or validates a request ID.
2. Tracing library establishes trace/span context.
3. Application logs record `requestId`, `traceId`, and `spanId`.
4. Repository spans are children of the request span.
5. Metrics aggregate by operation/outcome, never by request ID.
6. During investigations, locate `traceId` in the trace backend and open logs sharing that `traceId`.

A single request may access multiple sessions in admin or batch scenarios; session ID is not an appropriate correlation key for all logs anyway. A request ID describes one execution, while a trace ID describes the observed path.

If an investigation requires linking multiple requests belonging to the same session, do not write raw session IDs into logs. Consider an HMAC-based pseudonymized fingerprint with bounded retention, as described next.

## 16. Pseudonymization with HMAC when genuinely necessary

In certain incidents, operations teams need to recognize multiple events belonging to the same session without recording the original ID. You can compute a fingerprint using HMAC-SHA-256 with a separately managed secret key:

~~~java
byte[] mac(byte[] key, byte[] sessionIdBytes) {
    Mac hmac = Mac.getInstance("HmacSHA256");
    hmac.init(new SecretKeySpec(key, "HmacSHA256"));
    return hmac.doFinal(sessionIdBytes);
}
~~~

The output can be truncated for display in logs, subject to precautions:

- Use keyed HMAC, never plain `SHA-256(sessionId)`.
- Never store or log the HMAC key.
- Manage key rotation and key versions.
- Bound retention time for logs containing fingerprints.
- Never use fingerprints as metric labels.
- Restrict access to logs containing fingerprints.
- Never place fingerprints in trace baggage.
- Never treat fingerprints as anonymous data; they still enable event linkability.

If the goal is merely debugging a single request, `traceId`/`requestId` is usually enough. Generate session fingerprints only for an approved investigative use case with explicit retention/access policies.

## 17. Redaction must happen at every layer

Redacting only in the application logger is insufficient. Session IDs can be captured in:

- Reverse proxy access logs.
- API gateways and WAFs.
- Servlet container access logs.
- Application loggers.
- HTTP client/server wire logs.
- Redis command tracing.
- JDBC bind parameter logging.
- APM agents.
- OpenTelemetry collectors/exporters.
- Error reporting and crash dumps.
- CI test reports or screenshots.

Design redaction with an allowlist: emit only explicitly approved fields. Pure denylists easily miss new headers or fields.

Fields to mask or strip:
- `Cookie` and `Set-Cookie`.
- `Authorization`.
- `X-Session-Id` or custom session headers.
- Query parameters containing tokens/credentials.
- Login request/response bodies.
- Session attributes.
- Principal and `SecurityContext`.
- Redis keys if keys embed the session ID.

In particular, some Redis repositories embed the session ID in key names. Do not enable command logging or trace capture at raw-key granularity if the exporter persists keys to an observability backend.

## 18. Logging errors without leaking data

When serialization or repository errors occur, logs should record error category and operation:

~~~java
log.warn(
    "Session repository operation failed: repository={}, operation={}, "
        + "outcome={}, traceId={}",
    "redis",
    "save",
    "timeout",
    traceId
);
~~~

Never log:
- Exception messages if they may contain keys or session IDs.
- Whole exception objects unchecked when driver/stack messages include sensitive queries or keys.
- Session objects or attributes.
- Cookie headers.
- Raw request URLs containing query strings.

Stack traces can be valuable, though library messages must be audited. You may log the classified exception category and redacted stack traces, or send stack traces to an access-restricted sink. Do not strip away so much error detail that diagnosis becomes impossible; normalize and mask only the sensitive parts.

## 19. Rate- and latency-based alerting

Metrics should tie to SLOs. Useful alert signals:

| Signal | What to detect |
|---|---|
| p95/p99 `find` latency climbs | Slow Redis/JDBC or congested pools |
| `save` timeout rate climbs | Session persistence at risk of failing |
| `repository unavailable` climbs | Session store disconnected |
| `serialization` errors climb | Incompatible payload/class/serializer |
| `find` miss rate spikes suddenly | Misconfigured cookies, namespace, TTL, or deployment |
| Abnormal `delete`/`expire` events | Session churn or broken cleanup |
| Active session estimate grows rapidly | Incorrect TTL or cleanup |
| Connection pool pending count climbs | Insufficient connections or slow queries |

Alert on rates over time windows and baselines rather than firing on a single isolated error. Alerts need runbooks: inspect Redis/JDBC health, connection pools, latency, deployment version, serializer, cookie configuration, and error categories.

Never send session IDs in alert messages. If an example request is needed, attach a safely generated `traceId`/`requestId`.

## 20. Testing against identifier leaks

Telemetry must be tested as part of integration testing:

- Send requests with a session cookie holding a synthetic marker value.
- Create new sessions and update attributes.
- Intentionally trigger repository errors.
- Capture logs via a test appender.
- Verify metrics exposition contains no session IDs or user IDs.
- Verify span attributes contain no cookies or IDs.
- Verify trace baggage contains no raw identifiers.
- Verify proxy/access logs and APM configuration in staging.

Example log output check:

~~~java
String logOutput = testAppender.getLogs();

assertThat(logOutput).doesNotContain("test-session-secret");
assertThat(logOutput).doesNotContain("Cookie:");
assertThat(logOutput).doesNotContain("Set-Cookie:");
~~~

The string `test-session-secret` is a synthetic marker. Never use real IDs. Ensure the test appender captures logs from filters, security, repositories, and client drivers—not only controller loggers.

Metric tests should inspect `MeterRegistry` and verify tag keys/values contain no marker. Trace tests should collect spans via an in-memory exporter and inspect all attributes, events, links, and baggage.

## 21. Testing metric cardinality

To catch invalid metric labels:

1. Send many requests with different session IDs.
2. Execute the same operation/outcome.
3. Verify meter/time-series counts do not grow with session count.
4. Confirm tag keys are strictly `operation`, `repository`, `outcome`, and `version`.
5. Confirm `requestId`, `traceId`, and `userId` do not appear in labels.
6. Confirm exception messages are never used as tags.

If 10,000 sessions create 10,000 new series, the metric design is flawed. Series count should scale only with bounded dimension combinations, never with traffic volume or user count.

## 22. Trace sampling and cost

Tracing every request can consume heavy storage and bandwidth. Sampling policies should balance cost against investigative power:

- Head sampling decides early at trace start; simple and reduces cost.
- Tail sampling keeps error/slow traces after observing outcomes, though requires collector support and careful tuning.
- Keep sampling rates stable to compare latency accurately.
- Prefer keeping errors, timeouts, or latency-threshold breaches when policy allows.
- Never sample by session ID or user ID.
- Never place raw identifiers in sampling attributes.

When a trace is sampled out, logs may still show a `requestId` without a corresponding record in the trace backend. Runbooks should distinguish "trace omitted by sampling" from "trace context failed to propagate."

## 23. Data protection rules in telemetry

Apply data minimization:

1. Collect only the data needed for diagnosis.
2. Favor operation/outcome over user identifiers.
3. Use `traceId`/`spanId`/`requestId` to link a single execution.
4. Never place session IDs, cookies, or tokens in metrics, traces, baggage, or logs.
5. Use HMAC fingerprints only for an explicit investigative use case.
6. Never use pseudonymized identifiers as metric labels.
7. Redact at the gateway, application, driver instrumentation, and exporter.
8. Restrict log/trace read permissions and retention windows.
9. Encrypt telemetry in transit and at rest per organizational policy.
10. Test redaction with synthetic markers before every release.

Metrics reveal trends, traces reveal request paths, and logs explain specific events. For Spring Session, measure repository operations using low-cardinality labels, create spans for `find`/`save`/`delete`, and emit structured logs with `traceId`/`spanId`/`requestId`. Never expose raw session IDs, cookies, tokens, or user identifiers in any signal. If linking multiple events of the same session is genuinely required, use a tightly key-managed and retention-bounded HMAC fingerprint—never as a metric label. Redaction must be tested end-to-end from proxy to exporter, because redacting only inside the application is not enough to prevent leaks.

## References

- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Metrics Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/)
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Spring Session — Session Events](https://docs.spring.io/spring-session/reference/api.html)
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
