# Monitoring publications

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, a single application event can be delivered to multiple listeners belonging to different modules. When listeners run asynchronously, handle errors, or recover after an application restart, simply knowing that the publisher called `publishEvent` is not enough to conclude the event was processed. The Spring Modulith Event Publication Registry records publications and tracks delivery outcomes for each listener, providing the foundation to observe backlogs, detect stuck publications, and recover incomplete work.

Monitoring publications needs to answer three questions: which event is waiting on which listener, how long it has been waiting, and why it is not yet complete. From there, operations teams can distinguish normal traffic spikes from real errors, select the right publications to investigate or resubmit, and measure event delivery quality against business requirements.

## 1. What is a publication?

When an application event is published, Spring Modulith can create a publication record for each matching listener. If an event is delivered to three listeners, the registry tracks three separate publications. One listener completing does not mean the other two listeners have also completed.

For example, Orders publishes `OrderConfirmed`. The event is delivered to:

- Inventory to create a reservation.
- Notification to send a notification.
- Analytics to update a projection.

The registry tracks event delivery status for each individual listener. If Inventory succeeds while Notification fails, Inventory's publication may be complete while Notification's publication remains incomplete. Per-listener tracking helps pinpoint exactly which leg is experiencing trouble.

Distinguish these concepts:

| Concept | What is tracked |
|---|---|
| Application event | Business fact announced by the publisher |
| Event publication | Delivery of one specific event to one specific listener |
| Event Publication Registry | State and data supporting publication monitoring/recovery |
| Broker message | Message sent through RabbitMQ, Kafka, or another transport |
| Business process | Business workflow that may span multiple events, commands, and services |

A completed publication only confirms that the corresponding listener finished according to the registry's semantics. It does not prove the entire business process is over or that all external systems are synchronized.

## 2. What does the Event Publication Registry record?

The registry needs enough information to identify which publication was created, which listener receives it, and whether the publication is complete. Exact stored fields depend on the implementation and Spring Modulith version, though operationally equivalent information is generally needed:

- Timestamp when the publication was created.
- Identifier or descriptor of the target listener.
- Event type and data needed for redelivery.
- Completion timestamp if the listener succeeded.
- Information to distinguish pending publications from completed ones.

With a persistent registry, publication data is stored in durable storage rather than only in memory. Consequently, the application can locate incomplete publications after listener errors or process restarts, depending on configuration and the implementation's recovery capabilities.

Do not depend directly on internal table names, column names, or internal schemas of the registry to build dashboards or long-lived operational queries. Those details may change across versions or implementations. Prefer APIs, actuator integrations, and metrics supported by the Spring Modulith version in use.

## 3. Publication lifecycle

The publication lifecycle can be visualized through these steps:

1. The publisher emits an application event.
2. The registry records a publication for each matching listener.
3. The listener is invoked via the configured synchronous or asynchronous mechanism.
4. The listener processes successfully.
5. The registry marks the publication complete.
6. Completed publications are retained or cleaned up per retention policy.

If a listener throws an exception or the process stops before the registry records completion, the publication may remain incomplete and become a candidate for recovery.

Conceptual diagram:

~~~mermaid
flowchart TD
    A[Publisher emits event] --> B[Registry records publication per listener]
    B --> C[Listener receives event]
    C --> D{Processing succeeded?}
    D -- Yes --> E[Mark publication complete]
    D -- No --> F[Publication remains incomplete]
    F --> G[Observe and classify error]
    G --> H[Remediate and resubmit with control]
    H --> C
    E --> I[Retention and cleanup]
~~~

With asynchronous listeners, the time from when a publication is recorded until the listener completes can exceed actual processing time because the publication must wait on an executor or downstream resources. Therefore, measure both publication age and listener processing duration.

## 4. Publications created per listener

An event can have multiple listeners, each with different processing times and reliability requirements. Thus, do not only count published events.

Example:

| Event | Listener | Status |
|---|---|---|
| OrderConfirmed | InventoryListener | Complete |
| OrderConfirmed | NotificationListener | Incomplete |
| OrderConfirmed | AnalyticsListener | Complete |

In this example, the event was published and two listeners finished. NotificationListener still has a publication requiring attention. If a dashboard only shows "OrderConfirmed published", the operations team could miss stuck work.

Group publications by:

- Receiving listener or module.
- Event type.
- Complete/incomplete status.
- Publication age.
- Environment and originating instance.
- Correlation ID or business ID if metadata is designed for traceability.

Avoid using sensitive payloads as metric labels. Event type and listener identifier are usually sufficient for aggregation; business IDs can be used in logs or access-controlled lookup tools.

## 5. Monitoring incomplete publications

Incomplete publications are the primary signal for detecting slow or failing listeners. However, not every incomplete publication is an error. A newly created publication may simply be waiting on an executor or have a listener currently doing normal work.

Track at least:

- Total number of incomplete publications.
- Incomplete publications by listener.
- Age of the oldest publication.
- Age distribution across time buckets.
- Publication creation rate and completion rate.
- Number of publications sitting longer than the business latency budget.

Publication age should be measured from when the registry recorded the publication to the current time. Set separate thresholds per listener. An email-sending listener may tolerate more latency than an inventory reservation listener.

Illustrative threshold example:

| Listener | Warning | Critical |
|---|---:|---:|
| InventoryListener | 5 seconds | 30 seconds |
| NotificationListener | 1 minute | 10 minutes |
| AnalyticsListener | 2 minutes | 15 minutes |

These numbers only illustrate classification. Actual thresholds must be based on SLOs and business impact, never copied verbatim between systems.

## 6. Distinguishing normal backlog from stuck publications

A rising backlog does not automatically mean listeners are failing. During a sudden traffic spike, incomplete publications may climb and then drain once load returns to normal.

Combine multiple signals:

| Signal | Interpretation |
|---|---|
| Backlog grows while completion rate also grows | Consumers may be working through a burst of load |
| Backlog grows continuously, completion rate stays low | Listener or downstream may be bottlenecked |
| A single publication has a very high age | Possible isolated error, poison event, or hung listener |
| Multiple publications for the same listener age together | Possible issue in the listener or a shared dependency |
| New publications complete normally while an old cluster remains | Possible bad data or a specific execution branch |
| Retries climb alongside rising latency | Possible downstream outage or retry storm |

Do not alert on total backlog alone. Combining oldest publication age, completion rate, error ratio, and listener grouping reduces false alarms.

## 7. Measuring latency and throughput

To understand event delivery quality, measure time and throughput at each stage.

Useful timestamps:

- `publishedAt`: time when the event was published or the publication was recorded per the system's metric definition.
- `listenerStartedAt`: time when the listener starts processing.
- `listenerCompletedAt`: time when the listener finishes.
- `resubmittedAt`: time when the publication was resent, if applicable.
- `observedAt`: time when the metric or log was recorded.

Not all timestamps are stored directly by the registry. Additional instrumentation can be added at listeners or observation layers to capture missing intervals.

Metrics to maintain:

| Metric | Meaning |
|---|---|
| Publication created rate | New publications over time |
| Publication completion rate | Completed publications over time |
| Incomplete publication count | Current number of incomplete publications |
| Oldest incomplete publication age | Age of the oldest publication |
| Publication completion latency | Time from creation to completion |
| Listener processing duration | Time the listener spends actually processing |
| Resubmission count | Number of times publications were resent |
| Failure count/rate | Failed publications by listener/event type |

Track p50, p95, and p99 instead of averages alone. Averages can mask a small group of publications stuck for hours. For critical flows, oldest incomplete age and p99 usually carry high operational value.

## 8. Using the Event Publication Registry in Spring Modulith

Spring Modulith provides the Event Publication Registry to record and track publications to listeners. Applications should use an appropriate persistence implementation if recovery after restarts is needed or if backlogs must be observed across deployments.

Configuration points to verify for the version in use:

- The registry implementation is created and registered properly.
- Required database schemas are initialized or migrated.
- The registry and business logic use compatible transaction managers if publications must be recorded in the same transaction.
- Listeners have stable identifiers so publications map back to the right listener.
- Cleanup mechanisms for completed publications do not delete data still needed for operations or auditing.
- Read access to publication data is granted only to necessary operational components.

Spring Modulith provides APIs to query incomplete publications and utilities to recover publications. Method names, bean types, and actuator integrations may vary across versions. Use the API provided by your running dependency instead of querying internal schemas directly or copying examples from another version.

## 9. Recovering incomplete publications

When incomplete publications are discovered, classify the root cause before resubmitting. Bulk resubmission without understanding the error can amplify load or repeat side effects.

A recovery workflow:

1. Identify the affected listener, event type, and publication age.
2. Inspect logs/traces from the previous execution attempt.
3. Classify the error: transient, invalid data, business error, or configuration bug.
4. Fix the root cause.
5. Select matching publications by listener, time window, or business criteria.
6. Resubmit with throttling/limits and monitor the results.
7. Verify publications complete and business side effects were not duplicated.

Spring Modulith provides abstractions for resubmitting incomplete publications; depending on the version, this can be invoked via the corresponding recovery API or actuator integration. Verify exact semantics and filter scopes before operating.

Do not continuously auto-resubmit a publication whose payload cannot deserialize or whose listener always fails due to a business error. Those cases need isolation, data repair, or manual handling workflows.

## 10. Idempotency during resubmission

Resubmission can cause a listener to run again after part of its side effects already occurred. For example, a listener calls an external API successfully, then the process crashes before the registry records completion. When the publication is resent, the API could be called again.

Therefore:

- Listeners must be idempotent with respect to event ID or business operation ID.
- Database changes and inbox records should participate in the same transaction.
- External APIs should receive a stable idempotency key if supported.
- Do not generate a new event ID for a redelivery of the same publication.
- For irreversible side effects, maintain progress state and reconciliation.
- Resubmissions must preserve metadata needed for traceability.

The Publication Registry tracks delivery status to listeners; it does not replace the inbox pattern and does not guarantee exactly-once side effects on its own.

## 11. Observing via logs and traces

Metrics reveal overall trends; logs and traces help locate a specific publication. Connect stages using stable metadata.

Fields worth recording:

- Event ID.
- Event type.
- Listener identifier.
- Publication ID if exposed by the API/implementation.
- Correlation ID and causation ID.
- Aggregate/business ID when permitted.
- Start time, end time, and processing duration.
- Outcome: completed, failed, or resubmitted.
- Exception class and standardized error code.

Do not log full payloads by default. Payloads can contain personal data, payment details, or secrets. Use event ID and correlation ID to look up data through access-controlled tools.

Traces should include spans for event publication and listener execution if application instrumentation supports it. For asynchronous listeners, trace context must propagate across the executor or transport via the corresponding mechanism; do not assume thread-local context automatically survives thread switches or restarts.

## 12. Metrics, Actuator, and dashboards

Spring Boot Actuator and Micrometer can be used to expose health, metrics, and operational information. Spring Modulith provides observability integrations for event components in matching versions and configurations.

When enabling endpoints or metrics, verify:

- Relevant actuator/observability dependencies are added.
- Endpoints are exposed intentionally.
- Administrative endpoints are protected by authentication and authorization.
- Metrics are exported to the monitoring system.
- Tags have bounded cardinality.
- Sensitive event/payload information is not exposed on public endpoints.

Do not expose resubmission or publication management endpoints to the public internet. Even read-only endpoints can reveal event types, listeners, business identifiers, or internal processing state.

Dashboards should provide these views:

1. Overview of new, completed, and incomplete publications.
2. Backlog and oldest age by listener.
3. Completion latency p50/p95/p99 by event type.
4. Retry/resubmit counts and failure rates.
5. Top listeners with the oldest lingering publications.
6. Publications requiring manual intervention.
7. Registry database health and storage capacity.

## 13. Retention and cleanup of completed publications

Completed publications may still need to be retained for a period for investigation, auditing, or post-incident reconciliation. However, keeping them indefinitely can bloat registry tables, degrading indexes and queries.

Retention policies should define:

- How long completed publications are kept.
- Whether incomplete publications are kept indefinitely until handled or moved to quarantine after a threshold.
- Who is authorized to run cleanup.
- Whether cleanup runs in batches or on a schedule.
- How to guarantee cleanup does not delete publications currently being processed.
- Audit requirements and investigability after data is purged.

Do not delete incomplete publications just to reduce backlog. For completed publications, clean up only after the required retention window expires and recovery or traceability needs are satisfied by policy.

Do not write jobs that directly delete rows from internal registry tables if Spring Modulith provides a suitable cleanup abstraction. Internal schemas can change and direct deletion can corrupt framework-managed state.

## 14. Distinguishing publications from outbox and broker lag

In architectures with externalization, pending work can accumulate in multiple places:

| Component | What is waiting | Indicators to monitor |
|---|---|---|
| Event Publication Registry | Internal listener has not completed | Incomplete publication count, oldest age |
| Outbox | Message written but not yet sent by relay | Outbox backlog, oldest outbox age |
| RabbitMQ queue | Message not yet acknowledged by consumer | Ready/unacked, consumer count |
| Kafka consumer group | Consumer has not yet processed up to latest offset | Consumer lag |
| Projection store | Read data not yet updated to latest event/version | Projection watermark/freshness |

Do not merge these figures into a single "event pending" metric. A publication may be complete on the internal leg while the message broker is still waiting for consumers. Conversely, the outbox relay may have sent the message while the consumer has not updated the projection yet.

Create separate dashboards and SLOs for each boundary. Use event ID or correlation ID to tie the same flow together when investigating.

## 15. Handling long-lived publications

When publications cross age thresholds, follow a consistent runbook:

1. Identify the affected listener and event type.
2. Inspect the oldest publication and the cluster of publications from the same timeframe.
3. Check whether the listener is running, the executor has a backlog, or a dependency is failing.
4. Read standardized exceptions and related traces.
5. Verify the event has a valid payload and its schema is still supported.
6. Check whether the listener already executed partial side effects.
7. Fix the dependency or data issue before resubmitting.
8. Selectively resubmit a small batch.
9. Monitor completion rate and oldest age after recovery.
10. Log an audit trail of the resubmission decision, operator, and outcome.

If a publication fails repeatedly, move it to quarantine or manual review per system procedure. Do not let automatic resubmission trigger a retry storm.

## 16. Securing publication information

Registry data can contain serialized payloads or sensitive metadata. Apply least privilege:

- Only necessary services may read/write the registry.
- Separate resubmission and cleanup permissions from dashboard viewing permissions.
- Protect actuator endpoints.
- Keep sensitive payloads and excessively high-cardinality identifiers out of logs and metrics.
- Apply appropriate backups, encryption, and retention to the registry database.
- Operational tools should audit viewing, resubmitting, or deleting publications when data sensitivity requires it.

If payloads are stored longer than domain data, assess the risk of stale data lingering in the registry. Retention policies must account for both incomplete publications and backups.

## 17. Operational scenario example

Suppose Orders emits OrderConfirmed to three listeners. The dashboard shows:

| Listener | Incomplete | Oldest age | Completion rate |
|---|---:|---:|---:|
| InventoryListener | 0 | — | 120/s |
| NotificationListener | 42 | 8 minutes | 2/s |
| AnalyticsListener | 3 | 12 seconds | 35/s |

Inventory is operating normally. Notification has a large backlog and high publication age; Analytics only has a few recent publications waiting.

The runbook should focus on NotificationListener: inspect the email provider, rate limits, executor, and exceptions. Do not resubmit all publications across every listener. Once the provider recovers, selectively resubmit by listener in small batches and monitor the backlog draining.

If NotificationListener already sent an email but crashed before the registry recorded completion, resubmitting could send a duplicate email. The listener needs an inbox or a stable notification operation key to prevent duplicate sends. The registry shows the publication is incomplete; idempotency protects side effects.

## 18. Testing publication observability

Tests should verify not only that listeners are invoked, but also that the registry records accurate state.

Cases to cover:

- An event creates publications for the right set of listeners.
- When a listener completes, its corresponding publication is marked complete.
- When a listener errors, the publication remains identifiable as incomplete.
- Incomplete publications survive an application restart with a persistent registry.
- Resubmitting a specific publication invokes the listener again.
- Completed publications are not unintentionally resubmitted.
- One listener completing does not mark another listener's publication complete.
- Cleanup affects only eligible publications.
- Metrics reflect backlog and completion latency.
- Observation/resubmission endpoints are protected by authorization.
- Retries or resubmissions do not cause duplicate side effects.

Integration tests must use an appropriate persistence implementation and the application's real transaction manager. Mocking the registry can test API calls, but does not prove persistence, restart recovery, or transaction boundaries.

## 19. Implementation checklist

- [ ] A registry implementation matching recovery needs is configured.
- [ ] Publications are tracked independently per listener.
- [ ] Completed and incomplete states are defined per version semantics.
- [ ] Metrics exist for incomplete publication count and oldest publication age.
- [ ] Completion latency p50/p95/p99 and throughput are tracked.
- [ ] Dashboards group by listener and event type.
- [ ] Logs/traces include event ID, listener, and correlation ID.
- [ ] Alerts are based on SLOs, not total backlog alone.
- [ ] A runbook exists for investigating aged publications and selective resubmission.
- [ ] Listeners are idempotent against redelivery/resubmission.
- [ ] Clear retention and cleanup policies exist.
- [ ] Internal schemas are not queried/deleted in implementation-dependent ways.
- [ ] Actuator/management endpoints are secured.
- [ ] Metric tag cardinality is controlled.
- [ ] Listener failure, restart, resubmission, and cleanup are tested.

## 20. Publication monitoring principles

The Event Publication Registry makes it possible to observe application event delivery to each listener, detect incomplete publications, and support configured recovery. Monitor backlog, oldest publication age, completion latency, retries, and errors by listener; combine metrics with logs/traces to pinpoint the exact event and root cause.

A completed publication reflects only the outcome of its corresponding listener. If the system also uses an outbox, broker, and projections, monitor each stage separately and link them via event ID or correlation ID. Combining controlled retention, protected management endpoints, a resubmission runbook, and idempotent listeners enables operations teams to spot stuck publications early and recover without unintended side effects.
