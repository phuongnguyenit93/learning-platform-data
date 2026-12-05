# Observing Logs, Metrics, and Traces Without Leaking Sensitive Data

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish the roles of logs, metrics, and traces when operating a Spring Data Neo4j (SDN) application.
- Design structured logs to diagnose repository, Cypher, transaction, and connection failures.
- Enable SDN and Neo4j Java Driver loggers purposefully and under control.
- Configure Neo4j's query log to observe slow queries without leaking sensitive parameters or literals.
- Collect application, repository, Driver, and Neo4j server metrics.
- Link trace IDs/span IDs with logs to follow a request across multiple layers.
- Use Micrometer Observation to add observability for graph business operations.
- Bound cardinality, sampling, retention, and access permissions for observability systems.

## 1. Why Does an SDN Application Need Observability?

A request in a Spring Boot application can pass through controllers, services, repositories, the SDN mapping layer, the Neo4j Java Driver, and the Neo4j DBMS. When a request is slow or fails, checking only the HTTP status is rarely enough to determine the root cause.

For example, a user search API returns 500 or takes 4 seconds. The cause could be:

- The repository generates suboptimal Cypher.
- The query expands too many relationships.
- Neo4j is waiting on locks or waiting for a connection from the pool.
- The Bolt connection encounters a timeout or TLS failure.
- Mapping a large graph into objects takes substantial time.
- Another dependency in the same request is slow.
- A transaction holds resources for too long.

Observability is typically built from three telemetry signals:

| Signal | Question Answered | Examples |
| --- | --- | --- |
| Logs | What happened and why? | Query rejected, connection timeout, transaction rollback |
| Metrics | At what level is the system operating? | Request rate, error rate, p95 latency, connection pool usage |
| Traces | Which steps did a request traverse and where was time spent? | HTTP request → service → repository → Neo4j operation |

The three signals complement each other. Metrics help detect trends or anomalies; traces locate the slow segment within a request; logs supply event details and root causes.

Observability does not mean recording every piece of data. A system can emit massive logs yet remain hard to diagnose while introducing data leakage risk. The goal is to collect just enough technical telemetry to explain system behavior, following the principle of data minimization.

## 2. Identifying Sensitive Data Before Enabling Logging

In graph applications, sensitive information can appear in many places:

- Node properties such as email, phone number, address, real name, date of birth.
- Relationship properties such as roles, user-to-user associations, or approval states.
- Cypher parameters.
- Literals written directly into queries.
- Tokens, passwords, connection URIs, or authentication credentials.
- Exception messages containing queries, parameters, or input payloads.
- Trace baggage, span attributes, or custom tags.
- Heap/thread dumps, support bundles, screenshots, and data sent to vendors.

Classify data before deploying:

| Data Category | Examples | How to Handle |
| --- | --- | --- |
| Internal technical metadata | Service name, version, environment | May be logged per operational policy |
| Low-sensitivity metadata | Repository name, method name, database alias | Log when needed, keep value set bounded |
| User-linkable identifiers | Email, account ID, tenant ID, node ID | Never place in metric tags; log only with justification and policy approval |
| Business payloads | Names, addresses, node contents, relationship properties | Never log full objects or parameter maps |
| Authentication secrets | Passwords, bearer tokens, private keys | Strictly never log |
| Query contents | Cypher literals, parameters, exception details | Parameterize, obfuscate, and govern query logging |

A random trace ID or technical correlation ID is usually sufficient to tie events together. There is no need to put user emails, phone numbers, or node IDs in logs just to locate a request.

## 3. Designing Structured Logs for an SDN Service

Application logs should describe events in a searchable, aggregatable format. A good log entry typically includes:

- Timestamp and log level.
- Service name, environment, and application version.
- Trace ID/span ID or correlation ID.
- Business operation name, e.g., `person.search` or `order.create`.
- Outcome such as `success`, `not-found`, `validation-error`, or `database-error`.
- Processing duration when needed for diagnostics.
- Error type or status code, without secrets or sensitive payloads.

Example of a safe log entry:

~~~text
2026-11-26T09:15:30.124Z INFO
service=people-api
operation=person.search
repository=PersonRepository
outcome=SUCCESS
duration_ms=42
traceId=8f3a...c912
spanId=2b71...aa09
~~~

This example shows which operation executed, which repository was involved, and how long it took. It does not record emails, usernames, or parameter values.

Avoid logging entries like:

~~~text
Searching person email=alice@example.com
Cypher params={email: "alice@example.com", token: "..."}
Entity saved: Person{id=..., name=..., phone=...}
~~~

Logs like these can push personal data or credentials into centralized log systems, where far more people and tools have access than in the primary database.

### 3.1. Logging Exceptions Without Exposing Contents

When catching errors in a service, log the error type and operation. Attach stack traces only when needed for diagnostics and after evaluating what the exception contents may include.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class PersonService {

    private static final Logger log =
        LoggerFactory.getLogger(PersonService.class);

    private final PersonRepository repository;

    public PersonService(PersonRepository repository) {
        this.repository = repository;
    }

    public Person findById(String id) {
        try {
            return repository.findById(id)
                .orElseThrow(() -> new PersonNotFoundException());
        } catch (PersonNotFoundException ex) {
            log.info("operation=person.find outcome=NOT_FOUND");
            throw ex;
        } catch (RuntimeException ex) {
            log.error(
                "operation=person.find outcome=ERROR errorType={}",
                ex.getClass().getSimpleName()
            );
            throw ex;
        }
    }
}
~~~

This example intentionally omits the `id` value and does not pass the full exception message into the log. In real systems, stack traces can be sent to a restricted-access logger after verifying that the message and cause chain do not contain sensitive data.

Do not log full `ex.getMessage()` by default with `log.error`. Error messages from databases, drivers, or the mapping layer sometimes embed queries, parameters, or input values.

## 4. Spring Data Neo4j Cypher Notification Logs

Since Spring Data Neo4j 7.1.5, SDN provides a logger group for Cypher notifications. The root logger:

**org.springframework.data.neo4j.cypher**

covers statements invoked by SDN and notifications returned from the Neo4j server. Sub-loggers separate notification categories:

| Logger | Contents |
| --- | --- |
| `org.springframework.data.neo4j.cypher.performance` | Performance-related warnings or notifications |
| `org.springframework.data.neo4j.cypher.hint` | Query hint notifications |
| `org.springframework.data.neo4j.cypher.unrecognized` | Unrecognized notifications |
| `org.springframework.data.neo4j.cypher.unsupported` | Unsupported feature notifications |
| `org.springframework.data.neo4j.cypher.deprecation` | Deprecated API or syntax warnings |
| `org.springframework.data.neo4j.cypher.generic` | Generic notifications |
| `org.springframework.data.neo4j.cypher.security` | Security-related notifications |
| `org.springframework.data.neo4j.cypher.topology` | Topology-related notifications |

You can configure these loggers in `application.yml`:

~~~yaml
logging:
  level:
    org.springframework.data.neo4j.cypher: INFO
    org.springframework.data.neo4j.cypher.performance: WARN
    org.springframework.data.neo4j.cypher.deprecation: WARN
~~~

When investigating a query in dev/test environments, you can temporarily elevate the SDN logger to `DEBUG` per the documentation of your running version. Do not leave verbose log levels enabled long-term in production without reviewing statement contents, retention, and log access controls.

This logger helps catch queries or notifications originating from repositories. It does not replace Neo4j server-side query logs and does not provide full runtime metrics like `PROFILE`.

### 4.1. Parameterize Queries from the Start

Use parameters instead of concatenating strings or embedding user input into Cypher literals:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (p:Person)
    WHERE p.email = $email
    RETURN p
    """)
Optional<Person> findByEmail(@Param("email") String email);
~~~

Parameterization keeps query shapes stable, mitigates injection risk, and supports server-side literal masking. However, parameterization alone does not guarantee parameter values stay out of query logs. You must configure Neo4j query logging appropriately.

## 5. Configuring Safe Query Logging on Neo4j

Neo4j provides query logs to record executed queries. Query logs are invaluable when tracking down slow queries, yet they can contain query text, parameters, and error details.

In current Neo4j versions, `db.logs.query.enabled` accepts:

- `OFF`: disables query logging.
- `INFO`: logs only queries exceeding `db.logs.query.threshold`.
- `VERBOSE`: logs both the start and end of every query.

The current default value is `VERBOSE`, so verify actual production configuration rather than assuming query logs only capture slow queries.

A conservative starting configuration for production:

~~~properties
db.logs.query.enabled=INFO
db.logs.query.threshold=500ms
db.logs.query.parameter_logging_enabled=false
db.logs.query.obfuscate_literals=true
db.logs.query.obfuscate_errors=true
~~~

Meaning:

- `INFO` paired with a 500 ms threshold logs only queries exceeding the threshold.
- `parameter_logging_enabled=false` prevents parameter values from appearing in query logs.
- `obfuscate_literals=true` masks literals in query text.
- `obfuscate_errors=true` masks sensitive information that may appear in error details; introduced in Neo4j 2026.01.

Remember: `obfuscate_literals` does not mask parameter values. Therefore, if parameters are not needed for investigation, disable parameter logging. If parameters must be viewed during a specific incident, enable them temporarily under an approved workflow with time bounds, restricted log access, and appropriate test data.

`obfuscate_errors` and `obfuscate_literals` also do not replace access controls, retention limits, and log sharing governance. Check which settings are supported by your exact Neo4j version before applying them.

### 5.1. Do Not Enable Raw Query Logging in Production

Neo4j has the `db.logs.query.early_raw_logging_enabled` setting. This logs query text and parameters early, before parsing can obfuscate passwords.

Do not enable this setting in production unless required for a specific investigation with strict access controls and clear data handling procedures.

When changing obfuscation policies, note that the query cache can prevent changes from taking effect immediately for already cached queries. Neo4j documentation describes clearing the query cache if new obfuscation rules must take effect immediately. Perform this action only after assessing its operational impact.

### 5.2. Query Logs Can Contain Information Beyond Query Text

Besides query text, logs can contain:

- Database name and username.
- Client address and connection details.
- Query parameters if enabled.
- Transaction metadata.
- Error details.
- Query plans if `db.logs.query.plan_description_enabled` is enabled.

Enable plan descriptions only during controlled performance analysis. This setting adds overhead and should not be enabled by default for all production queries.

## 6. Neo4j Java Driver Logs

The Neo4j Java Driver has dedicated loggers for diagnosing connectivity and Bolt communication. Common logger groups:

- `org.neo4j.driver`: Driver activity.
- `org.neo4j.bolt.connection`: Bolt communication and connections.

Current Drivers use Java's `System.Logger` by default. You can adjust log levels via JVM logging configuration or integrate with your application's logging backend depending on your Driver version.

Do not enable high verbosity in production. Driver documentation warns that `FINER` logs may contain sensitive data, such as database credentials. Protocol trace logs can also generate massive output and increase operational overhead.

When investigating connection issues:

1. Start with `INFO`/`WARN`/`ERROR` logs.
2. Record endpoints with credentials stripped.
3. Temporarily raise verbosity on a single instance or for a brief window.
4. Filter logs by timestamp and correlation ID.
5. Lower verbose log levels immediately after collecting sufficient data.
6. Review and redact before sending logs outside the organization.

Never attach unvetted Driver logs to support tickets or external chat channels. Treat verbose logs as sensitive operational data.

## 7. Distinguishing Neo4j Server Log Files

Depending on edition and configuration, Neo4j writes separate log files for different purposes:

| Log | Purpose |
| --- | --- |
| `neo4j.log` | General operational information |
| `debug.log` | Details for troubleshooting incidents and support |
| `query.log` | Executed queries, timings, and related context |
| `security.log` | Security events such as authentication, depending on edition/config |
| `gc.log` | JVM garbage collection activity |

Neo4j uses Log4j 2 to manage server logs. Configure rotation, retention, file permissions, and centralized log shipping according to operational policy.

Do not modify the default format of `debug.log` without a clear reason. Neo4j recommends preserving this format to assist incident diagnostics. If another format is needed, add a supplemental appender rather than altering the primary log.

`query.log` and `security.log` can contain sensitive information. File permissions, download access, backups, and retention must be protected as controlled operational data.

## 8. Metrics for Spring Boot and SDN Applications

Metrics are time-aggregated measurements. They reveal trends without storing every individual request record.

With Spring Boot, Actuator provides Micrometer infrastructure. Registries can export metrics to Prometheus, OTLP, or other monitoring backends.

Basic dependencies:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Dependency versions should be managed by your project's Spring Boot BOM/plugin.

Useful metric groups:

| Group | Metrics or Indicators to Monitor |
| --- | --- |
| HTTP | Request count, error rate, p50/p95/p99 latency |
| Repository | Invocation counts, success/error/cancel, duration |
| Neo4j connection | Connection acquisition timeouts, pool saturation, reconnects |
| Transaction | Transaction duration, rollbacks, retries, lock wait |
| JVM | Heap, garbage collection, thread count |
| Neo4j server | CPU, page cache, transactions, Bolt connections, checkpoints |
| Business operation | Success rate of graph search, relationship traversal, batch updates |

Metrics should use a bounded tag set. For example, `repository=PersonRepository`, `method=findByEmail`, and `outcome=SUCCESS` form a finite set of values.

Never use emails, account IDs, node IDs, tenant IDs, query text, or parameters as metric tags. Every distinct value creates a new time series, causing uncontrolled cardinality explosion and overloading the monitoring backend.

## 9. Spring Data Repository Metrics

Spring Boot can automatically instrument Spring Data Repository calls. The default metric is:

**spring.data.repository.invocations**

Default tags include:

- `repository`: repository class name.
- `method`: invoked method name.
- `state`: `SUCCESS`, `ERROR`, `CANCELED`, or `RUNNING`.
- `exception`: exception class name if applicable.

This is a useful data source for comparing which repositories are called most frequently, which methods fail often, and how processing times fluctuate.

If you do not want every repository invocation instrumented, disable auto-timing via:

~~~yaml
management:
  metrics:
    data:
      repository:
        autotime:
          enabled: false
~~~

Then instrument only selected methods with `@Timed` or the Observation API. Avoid stacking multiple instrumentation layers on the same method, which can produce duplicate metrics or spans.

## 10. Observing Neo4j Driver Activity

In Spring Boot 4.2, auto-configuration registers `MicrometerObservationProvider` for the auto-configured Neo4j Driver. This lets Driver operations participate in Micrometer Observation when observability is appropriately configured.

Integration capabilities vary across Spring Boot and Neo4j Java Driver lines. When upgrading or defining a custom `Driver` bean, consult the documentation for your exact version and ensure an observation provider is configured on the actual Driver.

Do not assume that simply adding Actuator gives every SDN query a detailed standalone trace span. Verify using real traces:

- Does the HTTP request have a span?
- Is the service operation represented?
- Do repository invocations emit matching metrics?
- Do Driver/Neo4j operations create child spans?
- Does the trace ID propagate across reactive pipelines?

If database-level spans are absent, add Observations at the service layer to measure business-level repository call timings. Avoid adding duplicate spans for every repository method if Spring Boot already auto-instruments them.

## 11. Creating Observations for Graph Operations

Micrometer Observation provides a unified API for both metrics and traces. Use `ObservationRegistry` to measure a meaningful business operation.

Example:

~~~java
import java.util.List;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class PersonSearchService {

    private final PersonRepository repository;
    private final ObservationRegistry observationRegistry;

    public PersonSearchService(
            PersonRepository repository,
            ObservationRegistry observationRegistry) {
        this.repository = repository;
        this.observationRegistry = observationRegistry;
    }

    public List<Person> searchByStatus(String status) {
        return Observation.createNotStarted(
                "neo4j.person.search",
                observationRegistry
            )
            .lowCardinalityKeyValue("db.system", "neo4j")
            .lowCardinalityKeyValue("operation", "person-search")
            .lowCardinalityKeyValue("result.type", "list")
            .observe(() -> repository.findAllByStatus(status));
    }
}
~~~

This example attaches only tags with finite value sets. Do not attach `status` if it is arbitrary user input, and never attach emails, `personId`, or entire parameter maps.

Low-cardinality tags work safely for both metrics and traces. High-cardinality values should appear in traces only with clear justification and must still comply with sensitive-data policies.

If a repository method is already auto-instrumented, service-layer Observations should describe the broader business operation rather than duplicating the exact same name and measurement scope.

## 12. Neo4j Server-Side Metrics

Application metrics reflect requests from the client's perspective. Server-side metrics reveal how the DBMS is utilizing resources.

With Neo4j Enterprise Edition, metrics can be collected via CSV, JMX, Neo4j Ops Manager, or external monitoring systems such as Prometheus.

Important metric groups:

- Bolt connections and network.
- Transaction count, active transactions, and transaction duration.
- Page cache hits/misses and evictions.
- Checkpoints and transaction logs.
- JVM heap, garbage collection, threads, and CPU.
- Store size and database operations.

Certain metrics can be enabled or filtered via `server.metrics.enabled` and `server.metrics.filter`. Enable only the groups you need to control overhead and data volume.

Server-side metrics and application-side metrics must be read together. For example:

- API latency rises while Neo4j CPU stays low: check the connection pool, network, or mapping time.
- API latency rises while Neo4j CPU is high: inspect query plans and database workload.
- Page cache misses spike: inspect working set size and memory configuration.
- Connection acquisition timeouts rise: check pool size, session lifecycle, and query duration.
- Transaction duration rises while query duration stays low: inspect how long transactions remain open after queries finish.

Neo4j server metrics have edition restrictions. If using Community Edition or Aura, check the monitoring tools provided for that deployment instead of assuming all Enterprise CSV/JMX/Prometheus configurations are available.

## 13. Tracing with Spring Boot and Micrometer

A trace follows a request's journey across components. A trace might consist of spans such as:

~~~text
HTTP GET /api/people
└── PersonSearchService.search
    └── PersonRepository.findAllByStatus
        └── Neo4j Driver operation
            └── Bolt request
~~~

Spring Boot supports Micrometer Tracing with bridges such as OpenTelemetry or Brave. Example using OpenTelemetry and OTLP:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
~~~

Configuring sampling:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1
~~~

Spring Boot samples roughly 10% of requests by default in standard tracing setups to limit emitted trace volume. A value of `1.0` exports every request and is usually suitable only for test environments or short-term investigations.

Configure the exporter to match your organization's collector/endpoint via `management.otlp.tracing.*` properties. An OpenTelemetry Collector or compatible trace backend is needed to ingest and store traces.

When Micrometer Tracing is enabled, Spring Boot can populate `traceId` and `spanId` into MDC so correlation IDs appear in default logs. That lets you locate logs belonging to the same request while viewing a trace in the backend.

## 14. Propagating Context Across Reactive Pipelines

With reactive SDN, execution can switch threads and schedulers. Log correlation and tracing depend on propagating the observation context properly across the Reactor pipeline.

Spring Boot uses Context Propagation to carry observation context across threads and reactive pipelines. If trace IDs vanish after `publishOn`, `subscribeOn`, or an async boundary, verify context propagation for your running version.

Automatic Reactor context propagation can be enabled with:

~~~yaml
spring:
  reactor:
    context-propagation: auto
~~~

For `@Async` and custom executors, verify propagation configuration separately. Never manually copy trace IDs into Cypher parameters or graph properties as a substitute for context propagation.

When testing, issue a multi-step reactive request and confirm the trace ID appears in both initial request logs and logs emitted after scheduler switches. Verify the trace backend shows one continuous trace rather than disconnected fragments.

## 15. Securing Actuator and Monitoring Endpoints

Actuator exposes endpoints to inspect health and metrics. Metric endpoints are not exposed over HTTP by default; configure them explicitly. Example:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  endpoint:
    health:
      show-details: when-authorized
~~~

To use `prometheus`, the corresponding Micrometer Prometheus registry must be present.

Never expose all Actuator endpoints to the public internet. In particular, endpoints like `env`, `configprops`, `heapdump`, `loggers`, or `threaddump` can reveal configuration, runtime internals, or sensitive data.

Deployment principles:

- Expose only required endpoints.
- Protect endpoints with authentication/authorization and network policies.
- Allow only the monitoring system to scrape metric endpoints.
- Restrict operator permissions by role.
- Never expose database details or stack traces to regular API callers.
- Separate management ports/networks when required by architecture.
- Re-verify endpoint exposure after every Spring Boot upgrade.

## 16. Correlation IDs and Transaction Metadata

Correlation IDs connect application logs to traces. `traceId` and `spanId` are typically managed automatically by Micrometer Tracing and MDC.

If you need extra metadata on transactions to find queries in Neo4j's query log, the Neo4j Driver supports transaction metadata. For example, an operation might attach:

~~~json
{
  "app": "people-api",
  "operation": "person-search",
  "traceId": "8f3a...c912"
}
~~~

Attach only necessary technical metadata. Never put emails, access tokens, raw request payloads, or node properties into transaction metadata, as metadata can appear in query logs and transaction administration tools.

If the operation runs through SDN's transaction manager, check the extension points or transaction configuration supported by your SDN version before assuming metadata can be attached directly like the Driver API. Do not manually open a separate transaction just to attach trace metadata if doing so alters repository transaction boundaries.

## 17. Workflow for Investigating a Slow Request

When an SDN-backed API is slow, follow this sequence:

1. Locate the request in logs using its trace ID or correlation ID.
2. Inspect the trace to identify which span consumes the most time.
3. If time is spent in the service prior to the repository, inspect business logic or other dependencies.
4. If time is spent in the repository/Driver, note the exact method and operation name.
5. Check the Neo4j query log for matching query timings and database names.
6. Inspect server metrics such as CPU, transactions, page cache, and Bolt connections.
7. If the query is slow, run `EXPLAIN` or `PROFILE` in an appropriate environment to inspect the execution plan.
8. If the query is fast yet the request is slow, inspect graph mapping, record counts, network, and serialization.
9. Apply one controlled change.
10. Compare before/after metrics and traces under comparable load.

Never rely on a single metric alone to diagnose the cause. For instance, low Neo4j CPU does not prove the database is uninvolved; the application may be waiting on connections, locks, or the network.

## 18. Retention, Sampling, and Log Access Governance

Logs, metrics, and traces have different lifecycles. You do not need to retain all detailed telemetry for the same duration.

| Telemetry | Policies to Define |
| --- | --- |
| Application logs | Retention, rotation, redaction, and read permissions |
| Query logs | Logging threshold, obfuscation, retention, and DBA access |
| Security logs | Retention aligned with security and forensic policy |
| Metrics | Resolution, retention window, and cardinality limits |
| Traces | Sampling rate, retention, access control, and redaction |
| Support bundles | Review and sanitize before sharing |

Trace sampling controls storage volume. However, severe error requests may benefit from tail-based sampling at the collector to retain failed or high-latency traces.

Never place sensitive data in trace baggage because baggage propagates across services and exporters. Include only essential, low-sensitivity metadata with a clear purpose.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Logging entire entities | Leaks personal properties and business data | Log only operation, outcome, and duration |
| Logging query parameters | Leaks emails, tokens, or search inputs | Disable parameter logging or mask per policy |
| Assuming `obfuscate_literals` hides parameters | Parameters can still appear in logs | Set `parameter_logging_enabled=false` |
| Leaving `VERBOSE` query logging on long-term | Logs every query, inflating volume and exposure | Use `INFO` with a suitable threshold |
| Enabling Driver `FINER`/`TRACE` in production | May expose credentials and protocol payloads | Enable only temporarily with strict access and redaction |
| Putting user IDs in metric tags | Unbounded cardinality growth | Use finite tags such as repository/operation/outcome |
| Putting raw Cypher in metric tags | Each query shape creates a distinct time series | Use fixed operation names |
| Setting 100% sampling in production | High storage and exporter cost | Choose appropriate sampling; use tail sampling if needed |
| Missing trace IDs in logs | Difficult to correlate logs across layers | Enable Micrometer Tracing and verify MDC |
| Broken reactive traces | Context lost across scheduler boundaries | Verify Reactor context propagation |
| Exposing all Actuator endpoints | Leaks configuration and runtime internals | Expose only needed endpoints and secure them |
| Confusing application metrics with server metrics | Fails to pinpoint bottlenecks | Analyze both sources together |
| Adding `@Observed` to auto-instrumented repositories | Duplicate metrics or spans | Check existing instrumentation first |
| Sharing unredacted support bundles | Queries or parameters may expose data | Obfuscate, review, and approve before sending |
| Using logs as an audit trail | Lacks completeness and immutability guarantees | Build a dedicated audit/event history when required by business rules |

## 20. Secure Observability Checklist for SDN

Before promoting an application to production, verify:

- [ ] Logs are structured with timestamp, service, environment, and operation.
- [ ] Logs include trace ID/correlation ID to link layers.
- [ ] Passwords, tokens, private keys, and full connection strings are never logged.
- [ ] Full entities, node properties, and relationship properties are never logged.
- [ ] Queries use parameters instead of string concatenation.
- [ ] Query logs have a clear threshold and parameter-logging policy.
- [ ] Literals and error details are obfuscated per Neo4j version support.
- [ ] Verbose Driver logs are enabled only when needed and time-boxed.
- [ ] Repository metrics use low-cardinality tags.
- [ ] Request rate, error rate, and latency percentile metrics are collected.
- [ ] Metrics or dashboards cover connections, transactions, and the Neo4j server.
- [ ] Tracing sampling fits production workload volume.
- [ ] Reactive context propagation is verified.
- [ ] Actuator endpoints are restricted and secured.
- [ ] Logs/metrics/traces have clear retention, rotation, and access controls.
- [ ] Support bundles are inspected before sharing.
- [ ] Logs are not used as a substitute for business audit trails.

## 21. Self-Check Questions

1. How do logs, metrics, and traces differ in the questions they answer?
2. Why does observability not mean logging all request data?
3. Which node and relationship properties might constitute sensitive data?
4. What information does the `org.springframework.data.neo4j.cypher` logger provide?
5. Why should Cypher be parameterized instead of built via string concatenation?
6. How does `VERBOSE` query logging differ from `INFO`?
7. Does `db.logs.query.obfuscate_literals` mask parameter values?
8. Why should `db.logs.query.parameter_logging_enabled` be disabled when parameters are not needed?
9. What risk does Driver `FINER` logging carry?
10. What does the `spring.data.repository.invocations` metric help monitor?
11. Why should emails, user IDs, or node IDs never be placed in metric tags?
12. How can Micrometer Observation supplement metrics and traces?
13. By what mechanism does Spring Boot link `traceId`/`spanId` into logs?
14. Why do reactive pipelines require context propagation?
15. How do Neo4j server metrics differ from application metrics?
16. Why should not all Actuator endpoints be exposed?
17. What must be checked before sharing a support bundle?
18. When a request is slow yet the query is fast, which additional layers must be inspected?

## References

- [Spring Data Neo4j – Logging](https://docs.spring.io/spring-data/neo4j/reference/appendix/logging.html)
- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Boot – Metrics and Spring Data Repository Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot – Tracing and Correlation IDs](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Spring Boot – Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Neo4j Operations Manual – Logging](https://neo4j.com/docs/operations-manual/current/monitoring/logging/)
- [Neo4j Operations Manual – Metrics](https://neo4j.com/docs/operations-manual/current/monitoring/metrics/)
- [Neo4j Java Driver – Advanced connection information and logging](https://neo4j.com/docs/java-manual/current/connect-advanced/)
- [Neo4j Java Driver API – ObservationProvider](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/observation/ObservationProvider.html)

## Conclusion

Observability for Spring Data Neo4j applications combines logs, metrics, and traces. Logs explain events; metrics reveal trends and load levels; traces follow a request across services, repositories, the Driver, and the database. Reading all three signals together enables operations teams to pinpoint slow queries, pool bottlenecks, long transactions, or mapping issues without logging full business payloads.

Data safety must be designed directly into configuration. Parameterize Cypher, govern SDN and Driver loggers, disable parameter logging when unnecessary, enable appropriate obfuscation, bound metric tags, and secure Actuator. With tracing, link logs via trace ID/span ID, pick sensible sampling rates, and ensure context propagates across reactive pipelines. Collecting the right technical telemetry while enforcing retention and access controls makes graph systems observable without turning logs, metrics, or traces into a new source of data leakage.
