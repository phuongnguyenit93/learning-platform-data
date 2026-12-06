# Mapping Dependencies Across Collection, Evaluation, Routing, and Delivery

An alert is only useful when the entire path from the initial signal to the recipient works properly. An application may emit metrics, yet the collector fails to scrape them; data may enter the time-series database, yet the query engine times out; a rule may transition to firing, yet Alertmanager does not receive it; a notification may be generated, yet the receiver uses an expired credential; the provider may accept the request, yet the on-call engineer never receives the page. If you only monitor application health, operations teams will not know when the alerting system itself has lost the ability to observe or deliver messages.

In **DEVOPS_ALERTING_STRATEGY**, the alert pipeline must be treated as a production service with its own dependencies, failure domains, owners, SLIs, and runbooks. A dependency map must depict signal sources, collection, ingestion/storage, querying, rule evaluation, state management, routing, provider delivery, and recipient acknowledgement. This lesson guides how to diagram the data path and control path, document contracts between components, identify single points of failure, design independent monitoring, and test both individual hops and end-to-end journeys.

## 1. Scope of the Alert Pipeline

The alert pipeline is the chain of components and configurations that turns observability data into actionable notifications. A common implementation includes the following layers:

1. **Signal producers:** applications, services, exporters, agents, cloud providers, log shippers, synthetic probes.
2. **Collection:** Prometheus scrape, OpenTelemetry Collector, log/metric agents, event subscriptions, or webhook receivers.
3. **Ingestion and storage:** remote write, metrics/logs/traces backends, queues, or event buses.
4. **Query and evaluation:** data sources, query engines, recording rules, alert rule evaluators, and schedulers.
5. **Alert state management:** pending/firing/resolved state, fingerprints, labels, annotations, and deduplication.
6. **Routing and noise control:** route trees, receiver selection, grouping, inhibition, silences, mute timings, and escalation policies.
7. **Notification delivery:** notifiers, integration adapters, queues, retry workers, email/chat/push/SMS/paging providers, or webhooks.
8. **Human/system response:** receiving devices or endpoints, on-call responder acknowledgement, incident system updates, and runbook execution.

Exact boundaries depend on architecture. For example, Prometheus may scrape, store data, and evaluate rules within the same process; Grafana may query data sources and evaluate rules in Unified Alerting; Alertmanager may receive alerts from multiple Prometheus instances and handle grouping/routing. The diagram must reflect the actual running system rather than forcing every platform into a single product model.

## 2. End-to-End Diagram from Signal to Recipient

The diagram below illustrates a reference model adaptable to Prometheus, Grafana, Alertmanager, Loki, cloud event buses, and on-call platforms:

```mermaid
flowchart LR
    subgraph Sources["Signal Sources"]
      A[Application metrics]
      B[Logs and events]
      C[Exporters / agents]
      D[Cloud and synthetic events]
    end
    subgraph Collect["Collection and Ingestion"]
      E[Scrape / OTel Collector / receivers]
      F[Queue / remote write / event bus]
    end
    subgraph Store["Storage and Querying"]
      G[Metrics / logs / event stores]
      H[Query engine / data sources]
    end
    subgraph Eval["Evaluation and State"]
      I[Rule scheduler and evaluator]
      J[Alert state and fingerprint]
    end
    subgraph Route["Routing and Noise Reduction"]
      K[Alertmanager / Grafana policies]
      L[Grouping / inhibition / silence]
      M[Receiver selection / escalation]
    end
    subgraph Deliver["Delivery and Receipt"]
      N[Notifier / delivery queue]
      O[Email / chat / push / SMS / webhook]
      P[On-call device / incident system]
      Q[ACK and responder action]
    end
    A --> E
    B --> E
    C --> E
    D --> F
    E --> F
    F --> G
    G --> H
    H --> I
    I --> J
    J --> K
    K --> L
    L --> M
    M --> N
    N --> O
    O --> P
    P --> Q
```

This diagram represents the logical data path. In practice, some steps may be combined, repeated, or distributed; clearly mark where queues live, where retries occur, and where state is persisted durably.

## 3. Distinguishing the Data Path from the Control Path

Two dependency flows need to be mapped separately:

- **Data path** carries telemetry and alert state: samples, log records, cloud events, query results, and firing/resolved notifications.
- **Control path** governs how the data path operates: scrape configurations, rule definitions, data source credentials, routing trees, receiver secrets, silence policies, deployments, service discovery, and permissions.

A control plane can fail while the current data path continues running with older configuration. For example, the Grafana admin API or provisioning system may be unreachable while the evaluator and Alertmanager continue sending notifications. Conversely, an incorrectly applied routing change can send all alerts to the wrong receiver even though metrics and evaluation remain healthy.

Therefore, the map must also show:

1. Where configuration is stored and its authoritative source of truth (Git, config store, UI, or API).
2. How configuration is validated, deployed, reloaded, and rolled back.
3. Which components receive the configuration and when it takes effect.
4. Which identities/credentials are used between components.
5. Mechanisms to detect misconfiguration or stale configuration.

Do not collapse "Grafana is up" into a single status. Grafana UI, data source queries, alert evaluator, notification policies, and contact points can have distinct dependencies and failure modes.

## 4. Inventorying Components and Ownership Boundaries

Before drawing arrows, build an inventory of the components actually in the path:

| Layer | Example Components | Ownership Questions |
|---|---|---|
| Producer | Application instrumentation, exporter, cloud event source | Which team is responsible for accurate and complete metrics/events? |
| Collector | Prometheus, OTel Collector, Fluent Bit, Alloy, webhook receiver | Who operates scraping, buffering, pipelines, and credentials? |
| Transport | Remote write, Kafka/Pub/Sub, internal queue | Who owns backlog, durability, and inter-service delivery? |
| Storage | Prometheus TSDB, Mimir, Loki, cloud monitoring backend | Who manages retention, availability, capacity, and tenant scope? |
| Query | PromQL/LogQL engine, data source proxy | Who handles latency, timeouts, query cost, and permissions? |
| Evaluator | Prometheus rule manager, Grafana alert evaluator | Who manages intervals, rule loading, scheduler, and evaluation errors? |
| Alert state/router | Alertmanager, Grafana notification policies | Who owns labels, routes, grouping, inhibition, and silences? |
| Delivery adapter | Webhook integration, email gateway, chat bot, paging connector | Who manages APIs, quotas, retries, credentials, and fallbacks? |
| Destination | On-call platform, incident system, device, team channel | Who ensures recipient coverage, ACK, and escalation? |

Each component should have a stable name, environment, region/zone, owner team, criticality, service ID, endpoint, upstream/downstream dependencies, and runbook. If a component has no owner, route ownership assignment to the platform/observability team rather than leaving an "unknown" node in the diagram.

## 5. Describing Dependencies as Contracts Between Two Components

An arrow is only meaningful when you know what is transmitted, how, and what constitutes success. For each dependency edge, document:

- **Producer and consumer:** which component sends and which receives.
- **Protocol/interface:** HTTP scrape, remote write, OTLP, Kafka, API, webhook, SMTP, provider SDK, etc.
- **Payload:** metric samples, log batches, events, alert objects, notification requests.
- **Identity:** mTLS certificate, workload identity, API token, service account, or IAM role.
- **Network path:** DNS, proxy, firewall, private link, endpoint, and region.
- **Timeout/retry:** deadline, retry policy, backoff, idempotency key, and attempt limit.
- **Success contract:** HTTP response, queue acknowledgment, persisted write, provider acceptance, delivery receipt, or human ACK.
- **Capacity:** throughput, concurrency, payload size, quota, and queue limit.
- **Failure behavior:** drop, buffer, retry, dead-letter, fail-open, or fail-closed.
- **Owner/monitoring:** responsible team, health metrics, alerts, and runbook.

For example: "Prometheus remote write -> metrics backend" must specify endpoint, TLS/auth, queue capacity, retry/backoff, WAL behavior, rejected samples, ingestion latency, and confirmation metrics. "Notifier -> paging provider" must specify API credentials, rate limits, timeouts, retries, dedupe keys, provider acceptance, and how on-call ACK is confirmed.

## 6. Identifying Hard and Optional Dependencies

Not every component carries the same weight for alert delivery:

- **Hard dependency:** if lost, an essential function of the alert pipeline cannot continue. For example, the evaluator cannot read its data source, or the notifier has no route to a recipient.
- **Degraded dependency:** the function still operates but slowly, with missing data, or with reduced reliability. For example, remote write lag increases while scraping and local evaluation continue.
- **Optional/enrichment dependency:** losing it does not block core alert delivery, though it reduces context. For example, an enrichment service that adds owner/team metadata to annotations.
- **Fallback dependency:** a backup component used when the primary path fails. A fallback is only useful if it is sufficiently independent and tested.

Classify dependencies per specific function. DNS may be a hard dependency for a webhook receiver yet have no effect on another direct SMS delivery path. A dashboard UI may be optional for sending pages if the evaluator and notifier continue operating.

## 7. Collection Dependencies

Collection can use pull, push, or event subscriptions:

| Model | Flow | Dependencies to Document |
|---|---|---|
| Pull/scrape | Prometheus calls exporter endpoints | Service discovery, DNS, network, TLS, auth, scrape interval, timeout |
| Push/remote write | Agent/Prometheus sends samples to backend | WAL/buffer, network, endpoint, credentials, queue, retry, and quota |
| OTLP | App/agent sends telemetry to OTel Collector | SDK, receiver, processor, exporter, memory limiter, queue, and downstream exporter |
| Log shipping | Shipper reads files/stdout and sends logs | File access, parser, buffer, backpressure, event timestamps, and log backend |
| Cloud events | Provider sends events via bus/webhook | Subscription, IAM, event filter, delivery retry, DLQ, and consumer |
| Synthetic probe | Probe agent calls endpoints from test locations | Probe location, DNS, network egress, credentials, and result ingestion |

Common failures include vanishing target discovery, expired scrape certificates, unresponsive exporters, full collector buffers, remote-write rejected samples, dropped log parser records, or disabled event subscriptions. Monitor both target/collector health and freshness of data reaching the backend.

An `up` metric equal to `1` only shows that scraping succeeded for targets Prometheus knows about. It does not detect targets that vanished from service discovery unless a separate inventory or expected-target check exists. Likewise, a running collector process does not prove every batch is reaching storage.

## 8. Ingestion and Storage Dependencies

After collection, data must reach a store where the query engine can read it. The diagram should show:

- Buffer/WAL or queue prior to write.
- Remote write receiver and acknowledgment mechanism.
- Distributor/ingester or ingestion service if the backend is distributed.
- Replication/quorum or durability model.
- Object storage/block storage, caches, and index services.
- Retention, compaction, downsampling, and query availability.
- Tenant routing and quota limits.

Key failure modes:

- Growing ingestion backlog causes rules to evaluate stale data.
- Samples/logs rejected due to out-of-order timestamps, invalid labels, quotas, or payload size.
- Storage writes are not durable or replica counts are insufficient.
- Query frontend is healthy while backend stores are slow.
- Retention or compaction causes historical queries to time out.
- Tenant quotas or cardinality limits drop part of the telemetry.

Measure ingestion lag, accepted/rejected samples, queue age, write errors, store availability, and freshness by service/tenant. Distinguish among data not arriving, data being rejected, and data stored yet unreadable by queries.

## 9. Query and Rule Evaluation Dependencies

A rule evaluator typically depends on:

1. Query API/data source endpoint.
2. Data source credentials and read permissions.
3. Query engine capacity, caches, indexes, and storage.
4. Scheduler and workers/concurrency.
5. Rule definitions, recording rules, and config reloads.
6. Clock/time synchronization and evaluation interval.
7. Rule state storage if state must be durable or shared across replicas.

A query that succeeds while reading stale data can still drive wrong decisions. A query timeout can transition a rule to Error/No Data depending on configuration, rather than Firing. Therefore, the diagram should document both data sources and Error/No Data semantics.

For recording rules, draw dependencies between upstream recording rules and downstream alert rules. If a recording rule stops updating, downstream alert queries may read stale values or missing series. Interdependent rules require clear owners and evaluation ordering.

## 10. Alert State Management Dependencies

When a condition is met, the evaluator creates or updates an alert instance. Attributes that affect downstream steps include:

- Fingerprint/identity to track an alert instance across evaluations.
- Labels used for classification, grouping, and routing.
- Annotations containing summary, description, and runbook/dashboard links.
- State transitions: pending, firing, resolved, or error/no-data depending on the engine.
- `startsAt`, `endsAt`, `generatorURL`, and related timestamps.
- External labels, tenant, cluster, or replica identity.

If labels change continuously, fingerprints can churn and emit repeated new alerts. If `service`/`team` labels are missing, routes may fall back to the default receiver. If alert identity is inconsistent across replicas, HA deduplication may not work as expected.

Identify where state is stored, where deduplication occurs, and how replicas synchronize. For Prometheus HA, Alertmanager typically requires stable external labels and appropriate deduplication settings; details must match the actual deployment model.

## 11. Routing and Noise Control Dependencies

Routing commonly depends on:

- Labels such as `service`, `team`, `severity`, `urgency`, `environment`, and `region`.
- Route tree or notification policies and matcher order.
- Default receiver when no specific route matches.
- Grouping labels and group timings.
- Inhibition rules and source/target conditions.
- Silences/mute timings, expiration, and owners.
- Escalation policies and on-call schedules if supported by the platform.
- Receiver configurations and credentials.

A route can be syntactically valid yet logically broken: a matcher never matches, alerts fall into the default receiver, child routes fail to continue, group labels are overly broad, or inhibition blocks unrelated alerts. Test routing using sample alerts for each severity/service/region and verify the final receiver.

Silences or inhibitions can suppress notifications even while an alert is firing. Therefore, investigating "page not received" must check alert state, route matching, group wait, inhibition, silences, and notification logs—not just the rule query.

## 12. Notification Delivery Dependencies

The delivery path can span multiple components:

```text
Alertmanager / Grafana notifier
  -> contact point / integration adapter
  -> internal delivery queue
  -> DNS / network / proxy / TLS
  -> provider API or SMTP relay
  -> provider processing and recipient endpoint
  -> device/app/email/chat client
  -> on-call acknowledgement
```

Each step provides a different level of confirmation:

| Evidence | What It Proves | What It Does Not Prove |
|---|---|---|
| Notification created | Router decided to send | Request left the notifier |
| HTTP 2xx / provider accepted | Provider accepted request per API contract | Device received it or human read it |
| Message ID / queue ack | Provider/queue recorded message | On-call responder took ownership |
| Delivery receipt | Channel reports endpoint delivery per its semantics | Recipient understood or acknowledged the incident |
| Human ACK | A person accepted ownership per on-call workflow | Incident is resolved or service has recovered |

Dependencies include API quotas, provider rate limits, sender credentials, TLS certificates, email relays, chat bot permissions, phone carriers, push gateways, device connectivity, on-call schedules, and escalation integrations. Document the primary channel, fallback channel, and how true fallback independence is verified.

## 13. Drawing a Directed Dependency Graph with Edge Types

Each node is a component or service; each edge is a directed dependency. Use clear visual conventions:

- **Data edge:** carries metrics/logs/events/alerts/notifications.
- **Control edge:** carries configuration, identity, secrets, or routing policy.
- **Hard edge:** losing the dependency halts an essential function.
- **Soft edge:** losing the dependency degrades service while another path remains.
- **Fallback edge:** backup path used only when trigger conditions are met.

Simple example:

```mermaid
flowchart TB
    subgraph Primary["Primary Path"]
      S[Service metrics] --> C[Collector]
      C --> T[Metrics store]
      T --> Q[Query engine]
      Q --> R[Rule evaluator]
      R --> A[Alert router]
      A --> N[Notifier]
      N --> P[Primary paging provider]
      P --> H[On-call responder]
    end
    subgraph Fallback["Fallback Path"]
      N -. retry/fallback .-> W[Independent webhook or SMS gateway]
      W --> X[Secondary on-call destination]
    end
    I[Config and identity control plane] -. config .-> C
    I -. config .-> R
    I -. policy/credentials .-> A
    I -. credentials .-> N
```

An example diagram does not prove a fallback actually exists. If primary and fallback share the same DNS resolver, identity provider, cloud region, or API quota, they can fail together. Annotate shared dependencies alongside the graph to avoid mistaking two arrows for two independent paths.

## 14. Identifying Single Points of Failure and Shared Dependencies

A single point of failure (SPOF) is a component or dependency whose failure breaks an essential function without a substitute meeting operational objectives. Frequently overlooked points include:

- A single collector ingesting all telemetry.
- A single remote-write endpoint or single storage region.
- A shared query frontend or shared expired credential.
- An evaluator lacking capacity or backup replicas.
- A single Alertmanager without HA or with partitioned peer networking.
- A misconfigured default route sending all alerts to an unmonitored mailbox.
- A webhook receiver without a queue/buffer that drops messages on restart.
- A single provider backing all notification channels.
- An on-call schedule with no secondary or backup responder.
- Shared DNS, identity, or secret manager serving both primary and fallback paths.

Perform a failure-domain review across node, zone, region, account, network, provider, and identity. "Having two replicas" does not equal HA if both sit on one node, in one zone, or behind one control plane.

## 15. Assigning Ownership and Escalation per Node

Every node on the diagram should include:

| Attribute | Example |
|---|---|
| Component ID | `metrics-collector-prod-a` |
| Function | Collect metrics from production services |
| Owner team | Observability Platform |
| On-call | Responsible primary/secondary or queue |
| Criticality | Critical, high, normal, or informational |
| SLO/SLI | Scrape success, ingestion freshness, evaluation latency |
| Dependencies | DNS, service discovery, workload identity, remote store |
| Runbook | Specific recovery instructions |
| Fallback | Backup collector/region/receiver if any |
| Last reviewed | Map review date and approver |

When a node fails, the first responder must know who owns the node and who owns impacted services. If a shared dependency is managed by the platform team, routing must notify the platform owner and affected service owners according to impact.

## 16. Attaching Monitoring Signals to Every Edge

Do not monitor only the process/container of each node. Measure the contract between adjacent nodes:

| Edge | Suggested SLIs | Question |
|---|---|---|
| App -> collector | Scrape success, scrape duration, target freshness | Is the collector fetching fresh data? |
| Collector -> backend | Accepted/rejected samples, queue age, remote-write latency | Is data ingested completely and on time? |
| Backend -> query engine | Query success, p95 latency, timeout, stale result | Can rules read required data? |
| Query engine -> evaluator | Evaluation success, duration, missed iterations | Are rules evaluated on schedule? |
| Evaluator -> router | Alert propagation latency, accepted alert count | Do firing/resolved states reach the router? |
| Router -> notifier | Notification attempts, queue depth, route match | Are alerts matched to the right receiver and queued? |
| Notifier -> provider | API success, 429/5xx, timeout, retry count | Does the provider accept requests per contract? |
| Provider -> destination | Delivery receipt, bounce, device/app status | Do messages reach the endpoint? |
| Destination -> responder | ACK latency, unacknowledged page count | Does someone take ownership on time? |

Exact metric names depend on the platform. Use internal metrics verified from the running version and specify units, labels, denominators, evaluation windows, and missing-data conditions.

## 17. Monitoring the Alert Pipeline via an Independent Path

If every alert about the alert pipeline depends on that same pipeline, the system may fail silently when broken. You need a sufficiently independent watchdog:

- External synthetic probes checking critical endpoints/receivers.
- Periodic heartbeat or canary alerts traversing the pipeline like real alerts.
- A watchdog in another system verifying heartbeats and alerting if missing.
- A fallback channel independent of the primary provider/region/credentials.
- Scheduled test recipient/ACK checks.

Independence must be evaluated by failure domain. A heartbeat routed through the same collector, evaluator, router, and provider cannot detect shared failures across those components. The watchdog should sit outside a substantial portion of the dependency chain and have its own owner and runbook.

## 18. Distinguishing Node Health from Path Health

A `Running` process or HTTP health endpoint returning 200 proves only partial functionality. For example:

- Collector is running, yet the remote-write queue is full.
- Query engine answers `/health`, yet production queries time out.
- Evaluator process is healthy, yet critical rule groups failed to load.
- Alertmanager endpoint is reachable, yet the default route points to the wrong receiver.
- Webhook endpoint returns 200, yet downstream provider requests land in a dead-letter queue.
- Provider accepted the request, yet the recipient device is offline.

Therefore, every node needs a component health check and every critical edge needs a transaction/flow check. Component checks answer "is the service alive"; flow checks answer "does end-to-end function complete."

## 19. Investigation Example: Alert Not Reaching On-Call

Suppose the checkout error ratio breaches SLO, yet the primary on-call engineer receives no page:

1. **Source:** verify application metrics are emitted and freshly scraped.
2. **Ingest:** confirm samples reached the backend without rejection or lag.
3. **Query:** re-run the expression and verify series/labels match service, environment, and region.
4. **Evaluation:** check rule firing state, last evaluation time, error/no-data status, and evaluation duration.
5. **State propagation:** verify the alert instance with fingerprint/labels reached Alertmanager or Grafana alerting state.
6. **Routing:** inspect matchers, route order, default receiver, group wait, inhibition, and silences.
7. **Notifier:** confirm notification attempts, queues, retries, and integration responses.
8. **Provider:** check HTTP status, message ID, quota, credentials, and provider status.
9. **Destination:** verify push/email/chat arrived at the endpoint and the responder can access it.
10. **ACK:** check on-call schedule, primary/secondary assignments, acknowledgement events, and escalations.

Each step requires timestamped evidence. Do not jump straight to "the provider is down" simply because the responder saw no page; the notification may never have left the evaluator or router.

## 20. Failure Mode and Action Matrix

| Component/Edge | Failure Mode | Impact | Detection Signal | First Action |
|---|---|---|---|---|
| Producer | Missing instrumentation or wrong metric | No signal or wrong SLI | Missing series, expected target mismatch | Inspect app/exporter and deployment |
| Collector | Scrape failure / queue full | Missing or delayed data | Scrape errors, queue age, dropped records | Check discovery, network, buffer, and capacity |
| Ingest | Remote write rejected / lag | Evaluator reads stale data | Rejected samples, ingest latency | Check quota, payload, receiver, and WAL |
| Storage | Backend unavailable / partial outage | Queries return no data or time out | Store health, read/write errors | Identify shard/tenant/region and failover policy |
| Query | Timeout / cardinality explosion | Rules fail to evaluate on time | Query errors/duration | Narrow query scope, check cardinality and storage |
| Evaluator | Scheduler lag / missed rules | Delayed firing or stale alert state | Last evaluation age, missed iterations | Prioritize critical rules, check worker capacity |
| Alert state | Churning fingerprint/labels | Duplicate alerts or broken state links | Alert churn, abnormal state transitions | Standardize labels/external labels |
| Router | Misrouted / overly broad inhibition | Wrong recipient paged or alerts blocked | Route test, silence/inhibit state | Inspect matchers, default route, and policy |
| Notifier | Queue backlog / credential failure | Delayed or failed notifications | Queue depth, retries, auth/HTTP errors | Restore credential/receiver, activate fallback |
| Provider | Rate limit / outage | Unable to deliver to channel | 429/5xx/timeouts, provider status | Backoff, quota policy, and alternate channel |
| Destination | Device/client offline | Message not received | Delivery receipt/bounce/device state | Use backup channel, page secondary |
| On-call | Schedule gap / no ACK | Nobody takes ownership | Unacknowledged pages, schedule gap | Escalate to secondary/manager per policy |

## 21. Prioritizing When Multiple Dependencies Fail Simultaneously

When several components degrade together, you do not always fix the first node in the graph first. Prioritize by:

1. Which alerts are currently losing detection or critical paging capability?
2. Which failure domain affects the most services or regions?
3. Which component is a shared dependency across multiple stages?
4. Is there a healthy fallback path that can be used safely?
5. Which action restores observability fastest without risking data corruption?
6. Can an independent canary/heartbeat temporarily maintain verification?

For example, remote-write storage fails while local Prometheus still holds data and Alertmanager still receives alerts from local rules. If critical rules run in local Prometheus, you can keep that path active temporarily while repairing the remote store. If all evaluators depend on the failed remote store, switch to a tested backup plan or notify via the independent watchdog.

## 22. Change Management and Keeping the Dependency Map Current

A diagram quickly goes stale unless tied to the change process. Changes requiring a map update include:

- Adding/removing collectors, exporters, data sources, or storage backends.
- Changing regions, clusters, network routes, or DNS endpoints.
- Modifying rule evaluators, Alertmanager topology, or Grafana notification policies.
- Changing providers, contact points, webhook URLs, API credentials, or on-call platforms.
- Adjusting quotas, rate limits, timeouts, retries, or queue capacities.
- Updating ownership, rosters, escalations, or fallback channels.
- Introducing shared dependencies or migrating from local to global services.

Store the dependency map in an owned repository or CMDB and review map updates alongside code/config changes. Even for maps generated from automated discovery, owners must still verify logical edges, fallbacks, and failure domains because discovery observes connections without full operational contracts.

## 23. Process for Building a Dependency Map

A repeatable workflow for each service:

1. Define scope: service, environment, region, and alert classes to protect.
2. Identify signal sources and final destinations: on-call responders, incident systems, or automation.
3. List every node in both the data path and control path.
4. Draw directed edges recording protocol, payload, identity, timeout, retry, and success contract.
5. Tag hard, soft, optional, and fallback dependencies.
6. Document owner, criticality, SLIs, runbook, and escalation for each node.
7. Mark shared failure domains: node, zone, region, account, DNS, identity, provider.
8. Identify SPOFs and validate genuine independence of fallback paths.
9. Add component health checks, edge flow checks, and an independent watchdog.
10. Rehearse single-hop and selected combined failures; confirm alerts travel over surviving paths.
11. Store the diagram with version, review date, and approver.
12. Update the map whenever topology, credentials, routing, or ownership changes.

## 24. Testing the Dependency Map and Alert Pipeline

Tests should prove the map matches reality:

1. **Producer down:** stop a test exporter; verify missing-target/collection alerts fire.
2. **Collector buffer full:** induce backpressure in a test environment; verify queue age/drop metrics and fallback behavior.
3. **Remote-write failure:** have the backend reject requests; verify retries, WAL/queue behavior, and ingest freshness monitoring.
4. **Storage/query failure:** force query timeouts; verify evaluator error/no-data handling is distinguished.
5. **Rule group missing:** disable or unload a test group; verify inventory/last-evaluation alerts detect it.
6. **Evaluator overload:** increase query cost in staging; verify duration and missed iterations are alerted.
7. **Router misconfiguration:** send a test alert matching no specific route; verify default receiver and route tests catch the error.
8. **Inhibition/silence:** generate source/target alerts; verify only the intended scope is inhibited and silences carry expirations.
9. **Notifier credential failure:** revoke a test credential; verify auth failure detection, retry limits, and fallback.
10. **Provider rate limit:** simulate 429s; verify backoff/`Retry-After` handling and bounded queues.
11. **Provider outage:** force test endpoint timeouts; verify an independent alternate channel receives the alert.
12. **Destination unavailable:** take a test device/client offline; verify delivery failure or no-ACK escalation.
13. **Control plane unavailable:** temporarily break the config API/provisioning; verify active data path behavior and change-ability are distinguished.
14. **Shared dependency failure:** break a test DNS/identity dependency; verify primary and fallback do not collapse together if designed independently.
15. **End-to-end canary:** emit a uniquely identified alert; verify it traverses every node, reaches the receiver, and is ACKed within deadline.

Exercises must define scope, approver, time window, stop conditions, and rollback. Do not break live providers, drop production regions, or revoke active credentials without an approved plan. After testing, verify all configurations, silences, test receivers, and fault injections are cleaned up.

## 25. Dependency Register Template

```text
Alert pipeline / service:
Environment / region / criticality:
Node ID / component name:
Function and version:
Owner team / on-call:
Upstream dependencies:
Downstream dependencies:
Edge type: data / control / hard / soft / optional / fallback
Protocol / endpoint / payload:
Identity / credential reference (no secrets):
Network / DNS / TLS dependency:
Timeout / retry / idempotency:
Success contract / evidence:
Capacity / quota / concurrency:
Failure mode / blast radius:
Health metrics / SLI / alert:
Fallback / independence assessment:
Runbook / escalation:
Last tested / test evidence:
Last reviewed / approver:
```

## 26. End-to-End Reliability Check Template

```text
Canary alert ID:
Source and timestamp:
Collector received at:
Ingest/storage confirmed at:
Query/rule evaluation started and finished:
Alert state transitioned to firing at:
Router selected route/receiver:
Any grouping/inhibition/silence applied:
Notifier created request at:
Provider acceptance/message ID:
Delivery receipt or endpoint outcome:
On-call received and ACKed at:
Was escalation/fallback triggered:
Dependencies/failure domains traversed:
Per-hop latency:
PASS/FAIL result and evidence:
Failure remediation owner / follow-up:
```

A strong dependency map enables responders to trace evidence from signal source to recipient, see which node owns each function, spot which edge is lagging, and know which backup path remains operational. Keep the data path and control path separate yet linked; document contracts, owners, failure domains, and SLIs for every edge; monitor the pipeline with an independent watchdog; and rehearse end-to-end tests regularly. When the diagram accurately reflects how the system runs, teams can pinpoint exactly where an alert was lost and restore detection before a service incident goes unnoticed.
