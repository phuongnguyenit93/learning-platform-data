# Health checks

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events allow Spring Modulith modules to communicate through business events, reducing direct coupling and protecting module boundaries. A system may still return HTTP 200 while listeners fail to process events, publications pile up, or Kafka consumers fall hours behind. Therefore, health checks must observe both request-serving capability and the health of the event delivery flow.

**Health checking** is the evaluation of whether an application or component is in condition to continue accepting work. In an event-driven architecture, health should reflect publishers, listeners, the publication registry, brokers, consumers, databases, and related dependencies. Good health checks detect incidents early, help orchestrators decide whether to route traffic to or away from an instance, and provide clear signals for operations.

## 1. Which questions should health checks answer?

Do not lump every technical signal into a single UP/DOWN state without a clear purpose. Each health check should answer a specific question:

- Is the application alive and able to keep running?
- Has the instance finished initializing and is it ready to receive traffic or new messages?
- Is the database storing publications and business data reachable?
- Are listeners processing events successfully, or are publications piling up?
- Is the Kafka consumer assigned partitions and keeping up with producer throughput?
- Is any dependency failing severely enough that the instance should stop accepting new work?

Health endpoints serve operational decisions. Metrics and dashboards serve trend analysis; logs and traces serve per-execution investigation. Do not turn a health check into a heavy reporting query or dump the entire internal state of the system.

## 2. Distinguishing liveness, readiness, and startup

Spring Boot Actuator supports health groups designed for Kubernetes probes. The three concepts serve different purposes:

| Probe | Question | On failure |
| --- | --- | --- |
| Liveness | Is the process still alive and able to continue running? | Orchestrator may restart the container. |
| Readiness | Is the instance ready to accept traffic or new work? | Orchestrator temporarily stops routing traffic to the instance. |
| Startup | Has the application finished starting up? | Normal liveness/readiness polling is deferred until startup completes. |

Liveness should inspect conditions internal to the process. If the database or Kafka temporarily loses connectivity, do not default to marking liveness DOWN; repeated restarts can worsen dependency outages and cause crash loops.

Readiness can reflect that the application has initialized listeners, required connections, and capacity to accept work. However, not every degraded dependency should force readiness DOWN. If a consumer can still persist events into an inbox or durable buffer when an auxiliary system is unavailable, pulling the instance out of traffic may be unnecessary.

Startup probes are helpful when an application needs a long initialization period, such as creating schemas, recovering publications, or warming caches. While startup is incomplete, liveness should not conclude the process is hung merely because it is not ready yet.

## 3. Health layers of an event pipeline

An event pipeline passes through multiple components. Check by layer to identify precisely where an issue arises:

| Layer | Health signal | Example issue |
| --- | --- | --- |
| Publisher | Can the application record and publish events transactionally? | Database transaction failure or inability to create publication records. |
| Publication registry | Is the durable store reachable; are incomplete publications rising abnormally? | Registry database failure or listeners failing continuously. |
| Listener | Can handlers process events and complete transactions? | Rising exceptions, overly slow processing, or mapping errors. |
| Broker | Can Kafka/the broker connect and accept required operations? | Authentication failure, broker unavailable, or quota limits. |
| Consumer | Is the consumer active, assigned partitions, and committing offsets? | Consumer group rebalancing continuously or rising lag. |
| Persistence | Is the read model/inbox/outbox database operational? | Connection pool exhaustion or transaction timeouts. |
| Business dependency | Are external APIs meeting required SLAs? | Payment gateway or shipping service outage. |

Not every layer needs its own dedicated HealthIndicator. Pick signals that directly affect serving capability and event-processing continuity. Detailed indicators belong in metrics and dashboards.

## 4. Using Spring Boot Actuator

Spring Boot Actuator provides health endpoints and aggregates HealthIndicators. You can enable endpoints to inspect state:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      probes:
        enabled: true
      show-details: when_authorized
~~~

Expose only necessary endpoints. Health details can reveal dependency names, connection states, or operational details; restrict access via internal networks, authentication, and proper authorization. Do not expose full details publicly on the internet.

The /actuator/health endpoint aggregates configured indicators. Commonly used probe endpoints are /actuator/health/liveness, /actuator/health/readiness, and /actuator/health/startup when the startup group is configured. Exact paths may vary based on context path and management server configuration.

An aggregate health response might contain overall status and components:

~~~json
{
  "status": "UP",
  "components": {
    "db": { "status": "UP" },
    "diskSpace": { "status": "UP" },
    "eventDelivery": {
      "status": "UP",
      "details": {
        "incompletePublications": 2,
        "oldestIncompleteAgeSeconds": 14
      }
    }
  }
}
~~~

This JSON illustrates the response structure, not output from a specific application. Numbers in details must be computed from real data sources and shown only to authorized callers.

## 5. Writing a HealthIndicator for event delivery

With Spring Boot, you can implement HealthIndicator to add signals for the event pipeline. Separate reading metrics from deciding health status to make testing easier and avoid direct coupling to internal publication registry structures.

For example, EventDeliveryHealthSnapshot is an application-defined service reading statistics from the persistent publication repository or chosen metrics source:

~~~java
public record EventDeliveryHealthSnapshot(
    long incompletePublications,
    long oldestIncompleteAgeSeconds,
    boolean publicationStoreAvailable
) {}
~~~

~~~java
@Component
@RequiredArgsConstructor
class EventDeliveryHealthIndicator implements HealthIndicator {

    private final EventDeliveryHealthService healthService;

    @Override
    public Health health() {
        EventDeliveryHealthSnapshot snapshot =
            healthService.snapshot();

        if (!snapshot.publicationStoreAvailable()) {
            return Health.down()
                .withDetail("reason", "publication-store-unavailable")
                .build();
        }

        Health.Builder builder = Health.up()
            .withDetail(
                "incompletePublications",
                snapshot.incompletePublications()
            )
            .withDetail(
                "oldestIncompleteAgeSeconds",
                snapshot.oldestIncompleteAgeSeconds()
            );

        if (snapshot.oldestIncompleteAgeSeconds() > 900) {
            return Health.status("DEGRADED")
                .withDetails(builder.build().getDetails())
                .build();
        }

        return builder.build();
    }
}
~~~

This snippet illustrates how to build an indicator. EventDeliveryHealthService and snapshot() are application APIs, not default Spring Modulith APIs. Implement queries compatible with your library version and publication repository. Custom statuses such as DEGRADED must be mapped and handled consistently in the health aggregator; do not assume every orchestrator understands this status.

Health checks should use lightweight queries with timeouts and record limits. Avoid loading the entire publication history or running heavy aggregations every time kubelet calls a probe. You can update a snapshot periodically in the background and have HealthIndicator read the latest cached value.

## 6. Monitoring the Event Publication Registry

The Spring Modulith Event Publication Registry tracks publications to transactional listeners. Each publication is recorded and marked complete when the listener finishes successfully within its transaction. Incomplete publications can signal listener errors, process termination mid-execution, or unavailable dependencies.

Signals to observe:

- Current count of incomplete publications.
- Age of the oldest incomplete publication.
- Newly created publications over a time window.
- Rate of publications completed successfully.
- Recovery/resubmission counts and frequently failing listeners.
- Incomplete distribution by listener/module if supported by the data source.

Counting incomplete publications alone is insufficient. A system with two newly created incomplete publications over a few seconds may be normal; one publication lingering for hours warrants investigation. Combine count, age, and growth rate.

The registry is not an event store holding full business history, nor does it replace saga state, inbox state, or consumer offsets. Health indicators must reflect the registry's actual scope rather than inferring that every event has been processed by all external components.

## 7. Listener and handler health

A listener may remain registered in the application context yet fail to process events. Therefore, listener health should be evaluated via processing outcomes and event delivery capability, not merely bean presence.

Useful signals:

- Listener success/failure counts by event type.
- Processing latency p50/p95/p99.
- Currently running handlers and timed-out handlers.
- Exception rate by failure category.
- Incomplete publications by listener.
- Events moved to quarantine or dead-letter.

Do not test every handler inside a health endpoint by feeding it fake events. Doing so can trigger side effects, write data, send emails, or call external systems. Use metrics, the registry, and controlled synthetic checks when end-to-end verification is needed.

A listener may succeed on some event types while failing on another. If health checks must distinguish them, export metrics by event type or listener ID; avoid creating separate health endpoints for hundreds of event types.

## 8. Kafka consumer health

For Kafka consumers, checking broker connectivity is only part of the picture. A consumer can connect successfully yet fail to receive partition assignments, fail to commit offsets, or process slowly enough that lag climbs continuously.

Signals to monitor:

| Signal | Meaning |
| --- | --- |
| Broker connectivity | Client can connect and perform required operations. |
| Consumer group state | Whether the group has stable members and valid assignments. |
| Partition assignment | Whether the consumer is assigned the expected partitions. |
| Consumer lag | Gap between newest data and consumer progress. |
| Commit progress | Whether offsets commit at the pace of processing. |
| Rebalance rate | Whether the group is rebalancing abnormally frequently. |
| DLT volume | Number of failed records routed to dead-letter. |

Evaluate lag against growth rate and allowed business processing windows. Small lag during peak hours may be normal; continuously rising lag or record age exceeding SLA is an alert-worthy sign.

Do not mark readiness DOWN merely because lag is non-zero. If the consumer is actively processing and backlog stays within allowed bounds, the instance can still be healthy. When lag crosses severe thresholds, alert or throttle intake according to a dedicated policy.

## 9. Database, outbox, and inbox health

An event pipeline may rely on databases to store publications, outbox records, inbox records, or projections. Health checks should verify the ability to perform minimal required operations rather than checking only TCP connectivity.

Example signals:

- Database can open connections and execute lightweight queries.
- Publication repository can read/write under required transactions.
- Outbox publisher can still process pending records.
- Inbox/deduplication store can record event IDs.
- Projection database remains able to update data.
- Connection pool has spare capacity and no abnormal wait times.

Do not insert a test record into business tables every time the health endpoint is called. If you need to test the write path, use a dedicated health table or a synthetic transaction with cleanup and strict rate limits. Health queries must avoid locking large tables and must not disrupt real workloads.

## 10. Dependency health and avoiding cascade failures

A system may depend on many external services. If every dependency is placed in readiness and a single service going DOWN causes all instances to stop accepting traffic, an outage in a non-critical dependency can take down the entire system.

Classify dependencies:

| Dependency type | How to consider including in readiness |
| --- | --- |
| Required to accept new requests or events | May affect readiness if no safe persistence/buffering path exists. |
| Used only for an auxiliary use case | Keep readiness UP and return controlled errors for that use case. |
| Retryable via outbox or durable queue | Usually no need to drop the instance from traffic just for a transient dependency outage. |
| Observability/analytics dependency | Should not mark primary business liveness/readiness DOWN. |
| Dependency with open circuit breaker | Can report DEGRADED or emit metrics/alerts; base readiness on remaining serving capacity. |

Health checks must reflect the instance's true capacity. If events can be durably stored and processed once a dependency recovers, the instance can keep accepting work within backlog limits. If durability cannot be guaranteed, consider stopping new intake to prevent data loss.

## 11. Configuring health groups for probes

Spring Boot lets you organize health indicators into groups. Example configuration:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState,db,eventDelivery
~~~

This is an illustrative configuration. Include db or eventDelivery in readiness only if losing access to them genuinely prevents the instance from safely accepting work. Do not add Kafka, payment gateways, or every dependency to liveness by default.

If the eventDelivery indicator reflects a backlog crossing thresholds, consider using separate metrics/alerts instead of failing readiness immediately. When readiness goes DOWN, the orchestrator pulls the instance from traffic without fixing the backlog's cause; if all instances go DOWN together, recovery capacity can get even worse.

## 12. Designing thresholds and health statuses

Thresholds must reflect SLAs, processing capacity, and business consequences. No single number fits all systems.

Policy example:

| Signal | Normal | Warning | Action required |
| --- | --- | --- | --- |
| Oldest incomplete publication | Under a few minutes | Growing steadily or exceeding listener SLA | Investigate listener/dependency and recover |
| Consumer lag | Steady within bounds | Growing across multiple cycles | Scale consumers or resolve bottlenecked partition |
| DLT count | No abnormal growth | New records appear | Analyze error, fix root cause, and plan replay |
| Listener failure rate | Low, steady trend | Spikes by event type | Check deployments, schemas, and dependencies |
| Database pool wait | Near 0 or low | Prolonged elevation | Check queries, transactions, and pool capacity |

Spring Boot Health supports standard statuses such as UP, DOWN, OUT_OF_SERVICE, and UNKNOWN; additional statuses can be defined, but ordering and HTTP status mappings must be configured appropriately. If a custom status is not understood by the monitoring system, results may be misinterpreted. Choose explicit mappings and verify the endpoint's HTTP status codes.

Health checks should not flip DOWN from a single sample crossing a threshold. Use consecutive checks, time windows, or hysteresis to prevent flapping states. Alerting thresholds and traffic-drain thresholds can differ.

## 13. Securing health endpoints

Health endpoints are commonly polled by kubelets, load balancers, and monitoring systems. Expose only required paths and restrict access sources.

Principles:

- Allow internal probes to access only the minimum status needed.
- Require authorization for health details containing dependency names, listeners, or operational info.
- Never return credentials, connection strings, stack traces, or event payloads.
- Disallow external users from accessing administrative actuator endpoints.
- Separate management ports/networks if required by the environment.
- Audit administrative operations or endpoints containing sensitive data.

Do not put secrets into details just to aid debugging. A DOWN status with a safe error code is usually enough for probes; detailed diagnostics belong in access-controlled logs.

## 14. Synthetic health checks and end-to-end flows

Health indicators reading current state may miss a routing bug that only triggers when an event traverses the entire pipeline. When end-to-end verification is needed, use a dedicated synthetic event or canary flow.

A safe synthetic flow should:

1. Use a dedicated event type and test/tenant identity.
2. Carry a correlationId and marker distinguishing it from real business traffic.
3. Never trigger payments, emails, or irreversible side effects.
4. Traverse the publisher, broker, or listener under test.
5. Measure elapsed time from publish to acknowledgement.
6. Include timeouts, cleanup, and alerting when results are not received.

Do not emit synthetic events on every kubelet readiness check. Probe frequency can be very high and create unnecessary load or side effects. Run canaries on their own schedule with rate limits and a separate dashboard.

## 15. Testing health checks

Health indicators must be tested for both healthy and degraded states. Do not check only for an UP response; ensure failure conditions are classified properly and probes cause no side effects.

Cases to verify:

| Scenario | What to verify |
| --- | --- |
| Publication store operational | Indicator reports expected status and accurate metrics. |
| Publication store unreachable | Health reflects failure according to chosen policy. |
| Newly created incomplete publication | Does not immediately fail readiness while within threshold. |
| Overly aged incomplete publication | Metric/alert or degraded status triggers per policy. |
| Kafka broker disconnected | Broker health reflects failure accurately; liveness does not drop by default. |
| Consumer lag grows | Metrics and alerts reflect the trend; not evaluated solely on lag != 0. |
| Auxiliary dependency fails | Remaining use cases keep serving if safe fallback exists. |
| Health endpoint polled continuously | No business writes, fake events, or heavy queries occur. |
| Health details | No secrets, payloads, or sensitive info exposed. |
| Readiness/liveness groups | Each probe includes only indicators suited to its purpose. |
| Slow startup | Startup probe prevents premature restarts during valid initialization. |
| Synthetic flow fails | Canary reports failure independently without unintended side effects. |

You can mock the snapshot service to unit test threshold logic; integration tests should verify actual Actuator groups, security rules, and HTTP status codes. For Kafka or brokers, use a suitable test environment to verify connectivity and consumer groups.

## 16. Observability and runbooks when health degrades

When health transitions to DEGRADED or DOWN, operators need to know which component caused the state and which actions are safe.

Dashboards should display:

- Liveness/readiness/startup per instance.
- Incomplete publication count and oldest age per listener.
- Listener success/failure rates and latency.
- Consumer group lag, assignment, rebalances, and commit progress.
- Outbox/inbox backlogs and DLT counts.
- Database availability, pool utilization, and transaction latency.
- Dependency availability, circuit breaker state, and request latency.

Investigation runbooks can follow this sequence:

1. Identify which probe or health component is reporting an error.
2. Check dependency, database, broker, and credential errors.
3. Inspect the oldest incomplete publications, affected listeners, and exception categories.
4. For Kafka, check group state, partition assignments, lag, and offset commits.
5. Check backlogs/DLT and determine whether poison events or incompatible schemas exist.
6. Verify side effects and idempotency before resubmitting or replaying.
7. After remediation, monitor backlog draining and health stability across multiple cycles.

Do not delete incomplete publications or reset consumer offsets solely to force health back to UP. Those actions mask incidents or lose event processing guarantees. Recovery must be grounded in root cause, business state, and replay policies.

## 17. Health design checklist for event-driven applications

- Clearly separate liveness, readiness, and startup.
- Health checks reflect serving capability, not merely whether the process is running.
- The Event Publication Registry is observed via incomplete count, age, and listener.
- Listener health is based on processing outcomes, latency, and failure rates.
- Kafka health covers broker connectivity, group state, assignments, lag, and commit progress.
- Database/outbox/inbox checks are lightweight and have timeouts.
- Auxiliary dependencies do not automatically mark the entire application's readiness DOWN.
- Health endpoints do not emit fake events or cause side effects.
- Probe queries are lightweight, time-bounded, and never load full history.
- Statuses and thresholds are mapped clearly for orchestrators and monitoring.
- Health details are secured; never return secrets or sensitive payloads.
- Synthetic flows run separately with bounded frequency if end-to-end checks are needed.
- Tests cover dependency failures, backlogs, security, probe groups, and side effects.
- Dashboards and runbooks guide investigation, recovery, and post-recovery verification.

Health checks for an event pipeline must combine application status with event delivery and processing capability. When liveness/readiness are separated, the publication registry and consumers are tracked by backlog age, health checks stay lightweight and side-effect-free, and thresholds align with business SLAs, operations teams can detect incidents without adding load or triggering cascading restarts.
