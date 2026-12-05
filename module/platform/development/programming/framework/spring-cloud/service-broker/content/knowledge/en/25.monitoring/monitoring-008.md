# Alerting on Prolonged Failures, Failed Credential Rotation, and Resource Exhaustion

A service broker executes a chain of work from the moment the platform sends an OSB request until the backend creates, updates, deprovisions, or binds a resource. A request may be accepted quickly while the provider takes many minutes to complete; a credential may still work while rotation has already failed; a cluster may not be down yet while quotas, connection pools, or queues are nearly exhausted. Monitoring only HTTP status codes and CPU causes the broker to detect incidents late or miss critical risks.

In the **SPRING_CLOUD_SERVICE_BROKER** module, alerts should cover three categories: **prolonged failures**, **failed credential rotation**, and **resource exhaustion**. Alerts must reflect impact on service instances, bindings, and operations; use thresholds grounded in SLOs/capacity; fire only when clear operational actions exist; and link to runbooks so on-call engineers can verify, mitigate, and recover.

## 1. Three Risk Categories to Observe

| Category | Key Symptoms | Impact |
|---|---|---|
| Prolonged failures | Operations stuck `IN_PROGRESS` too long, rising error rates, continuous retries, or terminal failures | Platform does not receive resources on time; instances get stuck |
| Failed credential rotation | Failure to create/validate new credential, failure to switch traffic, old credential nearing expiry, or provider rejecting auth | Broker may lose permission to call the provider or use an expired credential |
| Resource exhaustion | Provider quota nearly depleted, growing queue backlog, connection pools/workers/disk/memory reaching limits | Slow provisioning, rejected requests, worker timeouts, or broker downtime |

These three categories can interact. Depleted provider quota can trigger prolonged provision failures; growing queue backlog pushes operations past deadlines; broken rotation causes provider requests to return 401/403. Alerts should carry component, provider, operation type, and environment so on-call engineers can connect symptoms to root causes.

Do not create a single generic `BROKER_ERROR` alert for all failures. Consumer validation errors from malformed parameters differ from a provider outage; a single successful retry differs from a stuck operation; a failed rotation retry while the old credential remains valid differs from both old and new credentials failing.

## 2. Observability Model for the Broker

Combine metrics, logs, traces, and operation events/state:

| Signal | Question Answered | Examples |
|---|---|---|
| Metrics | How often does the issue occur, how long has it lasted, and how much capacity remains? | Failure rate, oldest operation age, queue depth |
| Logs | Which processing step failed and why? | Provider timeout, token refresh rejected |
| Traces | Is latency in the broker, database, or provider? | Provision trace covering validate, persist, provider API |
| Domain events/state | Which stage are the operation, rotation, and resource in? | `IN_PROGRESS`, `VERIFYING_NEW_CREDENTIAL`, `SUCCEEDED` |
| Health/readiness | Can the component accept new work? | Database unavailable, provider client misconfigured |

Metrics can be emitted via Micrometer and Spring Boot Actuator. Prometheus scrapes the metrics endpoint; Alertmanager groups, routes, and dispatches alerts. OpenTelemetry adds distributed tracing and telemetry export depending on architecture.

Health indicators report whether a component is operational; they do not replace alerts based on business behavior. A broker can report health `UP` while thousands of operations are stuck or provider quota is at 2%. Conversely, a temporarily unreachable provider should not necessarily mark the entire broker's readiness `DOWN` if the broker can still serve the catalog and operations independent of that provider.

## 3. Defining Prolonged Operations and Failures

OSB allows the broker to process asynchronous operations. The broker can return HTTP 202 upon accepting work; the platform polls `last_operation` until reaching a terminal state. Therefore, track elapsed time from operation creation to final outcome.

Internal states may include:

- `ACCEPTED`: request has been authenticated and persisted.
- `QUEUED`: waiting for a worker.
- `IN_PROGRESS`: worker is executing.
- `RETRY_WAIT`: waiting for the next retry attempt.
- `SUCCEEDED`: completed successfully.
- `FAILED`: ended in failure.
- `CANCELLED`: cancelled via a supported workflow.
- `RECONCILIATION_REQUIRED`: provider outcome is uncertain and requires reconciliation.

Do not lump `RETRY_WAIT` into `FAILED` while the operation can still recover. Also do not leave `IN_PROGRESS` indefinitely when a worker has died. Use heartbeats or leases to detect orphaned in-flight operations.

### Setting Time Thresholds

Do not use one global timeout across all operations. Provisioning a database can take longer than binding credentials; deprovisioning may wait for the provider to delete resources; updates may require restarts or migrations.

Set thresholds by operation type, service/plan tier, provider/region, historical percentiles, SLOs, and retry policies. Illustrative starter thresholds:

| Operation | Warning | Critical |
|---|---:|---:|
| Bind credential | 2 minutes | 5 minutes |
| Provision service | 10 minutes | 25 minutes |
| Update service | 10 minutes | 30 minutes |
| Deprovision | 10 minutes | 30 minutes |
| Unbind | 2 minutes | 10 minutes |

These are not universal defaults for every broker. Calibrate using production data, plan SLAs, and provider commitments. An operation still within its time budget should not trigger alerts merely because one poll was slow.

### Distinguishing Terminal vs. Transient Errors

| Error Type | Examples | Handling |
|---|---|---|
| Validation/permanent | Plan does not support field, invalid region, malformed request | End as `FAILED`, do not auto-retry |
| Authorization/configuration | Provider returns 401/403 due to credentials or permissions | Alert on configuration/credentials, retry after remediation per policy |
| Capacity/quota | Provider reports quota or capacity exhausted | Try another target if policy permits; otherwise wait or fail cleanly |
| Transient | Timeout, 429, 5xx, connection reset | Retry with backoff, jitter, and retry limits |
| Unknown outcome | Timeout after sending create without receiving response | Reconcile before retrying create |

Alerts should evaluate final operation outcomes and current state rather than counting every retry attempt as an independent failure and firing hundreds of alerts for one instance.

## 4. Metrics for the Operation Lifecycle

A usable metric set:

| Metric | Type | Purpose |
|---|---|---|
| `broker_operations_total` | Counter | Total operations by type/result |
| `broker_operation_duration_seconds` | Timer/Histogram | Time to complete operations |
| `broker_operations_in_progress` | Gauge | Number of running operations |
| `broker_oldest_in_progress_operation_age_seconds` | Gauge | Age of oldest operation per group |
| `broker_operation_retries_total` | Counter | Total retries by type/reason |
| `broker_operation_reconciliation_total` | Counter | Count requiring reconciliation |
| `broker_worker_heartbeat_timestamp_seconds` | Gauge | Timestamp of latest heartbeat |
| `broker_worker_queue_depth` | Gauge | Number of queued jobs |
| `broker_last_operation_poll_total` | Counter | Polling traffic and outcomes |

Example metric exposition:

~~~text
broker_operations_total{operation_type="provision",result="failed",provider="provider-a"} 12
broker_operations_in_progress{operation_type="provision",provider="provider-a"} 4
broker_oldest_in_progress_operation_age_seconds{operation_type="provision",provider="provider-a"} 1280
broker_operation_retries_total{operation_type="provision",reason="timeout",provider="provider-a"} 37
~~~

Labels must have bounded value sets. `operation_type`, `result`, `provider`, `region`, and `plan_tier` can fit if catalogs are controlled. Do not put instance IDs, binding IDs, tenant IDs, operation IDs, emails, or raw error messages into labels because cardinality grows with resource count.

Identifying details belong in logs/traces with correlation IDs, properly secured and governed by retention policies. Metrics show which group is failing without creating a separate time series for each customer.

### Computing Operation Age

Workers or a metrics collector can export aggregate gauges such as oldest age by operation type/provider. When investigating a specific operation's age, query the state store or logs by operation ID; there is no need to turn every operation ID into a metric label.

When using heartbeats, store heartbeat timestamp and lease expiry. Consider an operation stale only when heartbeats are missing beyond the threshold plus a safety buffer. Brief worker restarts or short scheduler pauses should not immediately fire critical alerts.

## 5. Alerting on Failure Rates and Stuck Operations

Maintain two primary alert patterns:

1. **Failure rate:** the ratio of operations ending in `FAILED` rises over a time window.
2. **Long-running/stuck:** non-terminal operations exceed age thresholds or worker heartbeats go missing.

Example Prometheus rules:

~~~yaml
groups:
  - name: broker-operation-alerts
    rules:
      - alert: BrokerProvisionFailureRateHigh
        expr: |
          (
            sum by (provider) (
              rate(broker_operations_total{
                operation_type="provision",
                result="failed"
              }[10m])
            )
            /
            clamp_min(
              sum by (provider) (
                rate(broker_operations_total{
                  operation_type="provision"
                }[10m])
              ),
              0.001
            )
          ) > 0.05
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Provision failure rate is elevated"
          description: "Provision failures exceed 5% for provider {{ $labels.provider }}."
          runbook: "https://runbooks.example/broker/provision-failure"

      - alert: BrokerProvisionOperationTooOld
        expr: |
          broker_oldest_in_progress_operation_age_seconds{
            operation_type="provision"
          } > 1500
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Provision operation has exceeded its time budget"
          description: "The oldest provision operation is older than 25 minutes."
          runbook: "https://runbooks.example/broker/operation-stuck"
~~~

These are illustrative rules. The 5%, 10-minute, and 25-minute thresholds must be tuned to traffic volume and SLOs. At low traffic, a single error can push ratios above 100%; combine with a minimum request count or alert on absolute failure counts. Verify the actual metric names and labels exported by the application.

Oldest-age alerts work only if the gauge updates continuously. If operations vanish from the state store or the metrics exporter stops being scraped, configure separate alerts for missing heartbeats and missing telemetry.

### Do Not Alert on Every HTTP 202

HTTP 202 means the broker accepted asynchronous processing, not that the backend succeeded. Do not build success/failure alerts from the initial HTTP response. Track the state machine and terminal results in the operation store.

`last_operation` polling can spike due to frequent platform polling. This is expected traffic, not an error; separate poll counts from provider operation counts.

## 6. Detecting Dead Workers or Queue Backlogs

Stuck operations can stem from workers not picking up jobs, queues not draining, consumer crashes, or unrenewed leases.

Metrics should track queue depth, oldest message age, consumer count, processing rate, enqueue rate, retry queue/dead-letter queue depth, worker heartbeats, lease renewal failures, and jobs exceeding max attempts.

Queue depth alone is insufficient. If enqueue rate is low, a depth of 100 can be severe; if the system drains 10,000 jobs/minute, a depth of 100 is normal. Oldest message age and drain rate reflect impact much better.

Example:

~~~yaml
- alert: BrokerQueueBacklogGrowing
  expr: |
    broker_queue_oldest_message_age_seconds > 300
    and broker_queue_depth > 100
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Broker worker queue is not draining"
    description: "Oldest queued operation is older than five minutes."

- alert: BrokerWorkerHeartbeatMissing
  expr: |
    time() - broker_worker_heartbeat_timestamp_seconds > 120
  for: 3m
  labels:
    severity: critical
  annotations:
    summary: "Broker worker heartbeat is stale"
    description: "No worker heartbeat has been observed within the expected interval."
~~~

These thresholds are illustrative. With multiple workers, heartbeat metrics should carry bounded `worker_pool`/`region` labels; alerts should check healthy worker count or percentage of workers missing heartbeats rather than paging on a single worker undergoing maintenance.

## 7. Tracking the Credential Rotation Lifecycle

Provider credentials can be client secrets, API keys, certificates, service account tokens, or cloud account access credentials. Rotation must be treated as a stateful workflow, not a simple secret-overwrite action.

A safe rotation flow typically includes:

~~~mermaid
flowchart TD
    A["Rotation due / requested"] --> B["Create candidate credential"]
    B --> C["Validate candidate against provider"]
    C -->|Valid| D["Install candidate in broker secret store"]
    C -->|Invalid| X["Rotation failed"]
    D --> E["Switch new requests to candidate"]
    E --> F["Verify provider calls with candidate"]
    F -->|Success| G["Revoke old credential"]
    F -->|Failure| R["Rollback to old credential if valid"]
    R --> X
    G --> H["Confirm old credential revoked"]
    H --> I["Rotation succeeded"]
~~~

A rotation record should store a normalized provider/account reference, credential version or secret reference, start time and old credential expiry, current stage, candidate validation result, switch timestamp, post-switch verification result, old credential revocation result, rotation attempt ID, and policy version.

Never log credential values or expose them in metrics. The secret store holds the secret; the operation database stores only references/versions and workflow state.

### Separating Rotation Errors by Stage

| Stage | Possible Errors | Impact |
|---|---|---|
| Create candidate | Provider API fails to issue a new key | No new credential available |
| Validate candidate | Wrong scope, key not yet active, missing permissions | Cannot switch traffic |
| Install | Secret manager error or version not yet published | Other workers still use old secret |
| Switch | Cache/client pool does not reload | Requests use inconsistent credentials |
| Verify | Provider returns 401/403/5xx | New credential unverified |
| Revoke old | Provider fails to revoke old key | Lingering surplus credential risk |
| Confirm revoke | Cannot read old key status | Rotation incomplete from a control perspective |

Do not mark rotation `SUCCEEDED` merely because a new secret was created. Verify that clients actually use the new secret and that the old credential is revoked or covered by an approved retention decision.

## 8. Metrics and Alerts for Credential Rotation

Exportable metrics:

| Metric | Type | Meaning |
|---|---|---|
| `broker_credential_rotation_total` | Counter | Rotation count by provider/stage/result |
| `broker_credential_rotation_duration_seconds` | Histogram | Time to complete rotation |
| `broker_credential_rotation_in_progress` | Gauge | Active rotations |
| `broker_credential_expiry_timestamp_seconds` | Gauge | Unix expiry timestamp of active credential |
| `broker_provider_auth_failures_total` | Counter | Authentication failures calling provider |
| `broker_credential_last_successful_rotation_timestamp_seconds` | Gauge | Timestamp of latest successful rotation |
| `broker_credential_validation_total` | Counter | Candidate validation outcomes |

Example:

~~~text
broker_credential_rotation_total{provider="provider-a",stage="verify",result="failure"} 3
broker_credential_rotation_in_progress{provider="provider-a"} 1
broker_credential_expiry_timestamp_seconds{provider="provider-a",account="production"} 1790000000
broker_provider_auth_failures_total{provider="provider-a",reason="unauthorized"} 8
~~~

Use an `account` label only if account aliases belong to a small bounded set without sensitive account numbers or secrets. If account counts are large, put account identity in logs/events instead of metric labels.

Alerts when rotation fails:

~~~yaml
- alert: BrokerCredentialRotationFailed
  expr: |
    increase(broker_credential_rotation_total{
      result="failure"
    }[15m]) > 0
  for: 2m
  labels:
    severity: warning
  annotations:
    summary: "Provider credential rotation failed"
    description: "A credential rotation stage failed for provider {{ $labels.provider }}."

- alert: BrokerCredentialExpiresSoon
  expr: |
    broker_credential_expiry_timestamp_seconds - time() < 7 * 24 * 3600
  for: 15m
  labels:
    severity: warning
  annotations:
    summary: "Provider credential is approaching expiry"
    description: "The active provider credential expires within seven days."
~~~

Fire a critical alert if the active credential has already expired or provider auth failures surge broadly. If rotation failed while the old credential remains valid long enough, severity can be warning so operations can fix it before expiry. If the old credential has expired and the candidate is not working, that is an outage directly impacting provision/update/deprovision.

### Tracking Expiration with Timestamps

The expiry gauge should hold the Unix timestamp of the credential currently in use, not days remaining computed at process startup. Prometheus expressions use `time()` to calculate remaining lifetime.

If a provider does not provide expiry or credentials do not expire automatically, the metric may be absent; instead, track rotation age against internal policy. Never trigger expiry alerts on a 0 timestamp or unsynchronized data; use a dedicated missing telemetry/config alert to prevent false alarms.

## 9. Alerting on Provider Authentication Failures

Rotation may report success while the application still calls the provider using an old credential due to caches, secret mounts, or un-reloaded connection pools. Therefore, monitor actual authentication results on live provider requests.

Error classification:

- `401/unauthorized`: invalid credential, expired credential, or wrong audience.
- `403/forbidden`: credential recognized but lacks permissions.
- `TLS handshake/certificate error`: issue with certificate, trust chain, or certificate validity.
- `429`: rate limiting; do not automatically assume bad credentials.
- `5xx/timeout`: provider unavailable or network issue, distinct from auth failure.

Example alert:

~~~yaml
- alert: BrokerProviderAuthenticationFailures
  expr: |
    sum by (provider) (
      increase(broker_provider_auth_failures_total[10m])
    ) >= 5
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "Provider authentication failures are recurring"
    description: "Provider calls are repeatedly rejected; verify credential version and permissions."
~~~

Increment the auth failure metric only when the response is genuinely a classified authentication/authorization failure. Do not lump all HTTP 4xx errors into this metric.

If one provider account is shared across multiple services, a broken credential can affect multiple plans. Dashboards should display provider, account alias, credential version, and affected service operations so on-call engineers can determine blast radius.

## 10. Resource Exhaustion: Looking at Headroom and Saturation

Resource exhaustion is not just 100% CPU. A broker spans multiple resource layers:

| Layer | Resources | Exhaustion Signals |
|---|---|---|
| Provider | Instance quotas, vCPU, storage, IPs, DB connections, API quotas | Create rejected, quota responses, capacity unavailable |
| Worker | Worker slots, threads, CPU, memory | Queue backlog, falling processing rate |
| Queue | Message capacity, partitions, consumers | Rising oldest message age, growing DLQ |
| Broker database | Connection pool, storage, transactions/locks | Connection timeouts, disk nearly full, rising query latency |
| Runtime | Heap, direct memory, file descriptors | GC pauses, OOM, connection failures |
| Network | Egress, DNS, connection limits | Rising timeouts, retries, and latency |
| Kubernetes | Pod quotas, node capacity, PVCs, ephemeral storage | Pending pods, Pending PVCs, evictions |
| Tenant/service | Instance, binding, storage, or request-rate quotas | Tenant unable to provision further |

For each resource, track usage, limit, and remaining headroom. High usage is not necessarily a problem if ample capacity remains; low usage can still be dangerous if a limit was just lowered.

~~~text
capacity_utilization_ratio = used / limit
capacity_headroom_ratio = (limit - used) / limit
~~~

Alerts should evaluate headroom or saturation sustained over time, factoring in growth rate and expected demand.

## 11. Monitoring Provider Quotas and Capacity

Providers typically enforce quotas per account, region, or resource type. The broker must measure used quota, remaining quota, and in-flight reservations to prevent concurrent provisions from collectively breaching limits.

Example metrics:

~~~text
broker_provider_quota_used{provider="provider-a",region="ap-southeast-1",resource="database"} 82
broker_provider_quota_limit{provider="provider-a",region="ap-southeast-1",resource="database"} 100
broker_provider_quota_reserved{provider="provider-a",region="ap-southeast-1",resource="database"} 7
~~~

Effective headroom must account for incomplete reservations:

~~~text
available = limit - used - reserved
~~~

Alert when `available` drops below the buffer needed for normal demand:

~~~yaml
- alert: BrokerProviderQuotaHeadroomLow
  expr: |
    (
      broker_provider_quota_limit
      - broker_provider_quota_used
      - broker_provider_quota_reserved
    ) / clamp_min(broker_provider_quota_limit, 1) < 0.10
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Provider quota headroom is below 10%"
    description: "Review quota, reservations and placement options before provisioning is blocked."
~~~

If provider quotas can only be read via periodic API calls, the exporter should record the timestamp of the last successful scrape. Stale quota data must not be treated as accurate. Add a separate alert if quota telemetry goes stale.

Do not increase quotas automatically without policy and approval. Another target may be chosen only if tenant, data residency, encryption, and plan capability constraints remain satisfied; never shift workloads to an unapproved region solely to bypass quota.

## 12. Monitoring Queues, Connection Pools, and Database Capacity

### Queue

Monitor depth, oldest message age, consumer lag, processing rate, retry queues, and dead-letter queues. If backlog grows steadily while workers are healthy, worker throughput may be below enqueue rate or the provider may be throttling.

### Database Connection Pool

For HikariCP or an equivalent pool, monitor active, idle, pending threads, acquisition timeouts, and max connections. Alert when pending rises continuously and active approaches max; a brief spike does not necessarily mean an outage.

Conceptual metrics:

~~~text
broker_db_connections_active 28
broker_db_connections_max 30
broker_db_connections_pending 12
~~~

If active hits max and pending grows, requests wait on connections and time out. Investigate slow queries, transactions holding connections too long, pool sizing, or database connection limits before increasing pool size. Raising pool size excessively can overload the database further.

### Database Storage and Locks

Monitor disk usage, transaction logs/WAL, replication lag, lock waits, deadlocks, and query latency. A full disk can prevent the broker from persisting operation state, directly impacting idempotency and lifecycle integrity.

### Worker/Runtime

Monitor active workers, queue assignments, thread pool saturation, heap, GC pauses, direct memory, and file descriptors. Do not alert only on high CPU; deadlocks or exhausted pools can occur while CPU is low.

## 13. Monitoring Kubernetes Capacity When Running on Kubernetes

If the broker or provider adapters run in Kubernetes, monitor pod restarts and `CrashLoopBackOff`; `Pending` pods due to insufficient CPU/memory or quotas; container CPU throttling and memory working set; node allocatable headroom; `Pending` PVCs and filesystem usage; ephemeral storage pressure; HPA desired/current replicas; deployment available replicas; and network policy/DNS/service endpoint failures.

Example alerts:

~~~yaml
- alert: BrokerPodsUnavailable
  expr: |
    kube_deployment_status_replicas_available{
      deployment="service-broker"
    } < 2
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "Service broker has insufficient available replicas"
    description: "Check pod scheduling, readiness, node capacity and recent restarts."

- alert: BrokerContainerMemoryNearLimit
  expr: |
    container_memory_working_set_bytes{
      container="service-broker"
    }
    /
    container_spec_memory_limit_bytes{
      container="service-broker"
    } > 0.90
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Broker container memory is near its limit"
    description: "Review heap, direct memory, workload and pod limits."
~~~

Kubernetes metrics depend on `kube-state-metrics`/cAdvisor and scrape configuration. Filter accurately by namespace/pod/container; avoid queries matching empty container names or pause containers. Replica thresholds must match actual deployment settings and required availability.

## 14. Tracking Resources by Tenant and Plan Without Leaking Data

The broker needs per-tenant quotas, yet should not place tenant IDs into every metric label. Use two telemetry layers:

- Aggregate metrics by service, plan tier, region, or provider for infrastructure alerting.
- Controlled audits/logs to trace a specific tenant during investigations.
- Internal dashboards with tenant-scoped queries when viewers are authorized.
- A quota service storing exact usage/reservations in the database.

If tenant-level metrics are required for a small set of customers, use non-sensitive aliases with bounded cardinality and retention. For large tenant populations, export top-N or quota utilization buckets instead of unbounded time series.

Tenant quotas must include pending reservations, not only `ACTIVE` instances. When a provision is accepted, the broker should reserve capacity/quota atomically; when the operation fails or deprovision completes, release the reservation upon state transition. Alerts for near-full tenant quotas should carry service/plan scope and quota-increase procedures without exposing one tenant's data to another.

## 15. Tiering Severity and Impact

Not every alert needs to wake someone up after hours. Define severity based on impact and remaining time to respond.

| Severity | When to Use | Action |
|---|---|---|
| Critical / P1 | Widespread provision/deprovision disruption; active credential unusable; broker cannot persist state; capacity exhausted and service halted | Immediate on-call response, incident workflow |
| Warning / P2 | High failure rate in one provider/region; rotation failed while old credential remains valid; low quota headroom | Investigate during shift, schedule remediation |
| Info / ticket | Rotation due soon; rising quota trend; operation p95 latency rising while still within SLO | Create proactive task, no page needed |
| Resolved | Alert condition recovered for sufficient duration | Send recovery notice and close incident per procedure |

Severity must factor in blast radius. A provider-wide shared credential affects many tenants; quota on an experimental plan may affect only a small group. Do not assign identical severity just because metrics crossed the same percentage.

### Combining Symptom and Cause

Symptom alerts show user impact—for example, falling provision success rate. Cause alerts pinpoint why—for example, rising provider auth failures or low quota headroom. Alertmanager can group/inhibit to avoid multiple pages for one incident while keeping individual alerts visible on dashboards.

## 16. Consolidated Prometheus Rules for the Three Alert Categories

Condensed example configuration:

~~~yaml
groups:
  - name: broker-risk-alerts
    rules:
      - alert: BrokerOperationsFailing
        expr: |
          sum by (provider, operation_type) (
            increase(broker_operations_total{result="failed"}[10m])
          ) >= 5
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Broker operations are failing repeatedly"
          runbook: "https://runbooks.example/broker/operation-failures"

      - alert: BrokerCredentialRotationStalled
        expr: |
          broker_credential_rotation_in_progress > 0
          and broker_credential_rotation_oldest_age_seconds > 900
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Credential rotation is stalled"
          runbook: "https://runbooks.example/broker/credential-rotation"

      - alert: BrokerCredentialExpired
        expr: |
          broker_credential_expiry_timestamp_seconds < time()
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Active provider credential has expired"
          runbook: "https://runbooks.example/broker/credential-expiry"

      - alert: BrokerProviderCapacityCritical
        expr: |
          broker_provider_capacity_headroom_ratio < 0.05
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Provider capacity headroom is critically low"
          runbook: "https://runbooks.example/broker/provider-capacity"

      - alert: BrokerDatabasePoolSaturated
        expr: |
          broker_db_connections_pending > 0
          and broker_db_connections_active
              / clamp_min(broker_db_connections_max, 1) > 0.90
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Broker database connection pool is saturated"
          runbook: "https://runbooks.example/broker/database-pool"
~~~

Metrics in this example are custom application-defined metrics; they do not exist out of the box just by installing Spring Boot Actuator. Instrument and export the exact types and labels. For rotation age gauges, the exporter must compute from active rotation records. For headroom ratios, the exporter must handle zero limits or missing data.

Production rules should add firing durations, team/environment labels, and dashboard/runbook annotations. Test rules with `promtool` and sample data before deployment.

## 17. Designing Alertmanager to Reduce Noise

Alertmanager handles grouping, routing, silencing, and inhibition. Configuration should ensure:

- Grouping by environment, provider, region, service, or incident key.
- Routing critical to on-call; warning to the appropriate operations team; info to tickets.
- Inhibiting symptom alerts when the corresponding cause alert is firing, where causal relationships are clear.
- Deduplicating the same incident across multiple replicas.
- Setting repeat intervals aligned with response SLAs.
- Enforcing silence expiration times and assigned owners.
- Never silencing credential-expiry or quota-exhaustion alerts indefinitely.

Example routing structure:

~~~yaml
route:
  receiver: broker-operations
  group_by: ["alertname", "environment", "provider"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 2h
  routes:
    - matchers:
        - severity="critical"
      receiver: broker-oncall
    - matchers:
        - severity="warning"
      receiver: broker-operations

receivers:
  - name: broker-oncall
  - name: broker-operations
~~~

Receiver names are illustrative. Real configurations must integrate with your organization's incident system. Never send secrets, tokens, or raw provider responses in notifications.

## 18. Runbook for Prolonged Operation Failures

When an operation runs too long or failure rate spikes:

1. Identify provider, region, operation type, and start time.
2. Open the operation dashboard to inspect `ACCEPTED`, `QUEUED`, `IN_PROGRESS`, `RETRY_WAIT`, or `RECONCILIATION_REQUIRED`.
3. Check queue oldest age, worker heartbeats, active consumers, and DLQ.
4. Search logs/traces by correlation ID; distinguish validation, auth, quota, rate limit, timeout, and provider 5xx.
5. Check provider operation ID or correlation tags to determine whether the resource may already have been created.
6. If outcome is unknown, reconcile before retrying create.
7. If a worker died, verify leases and the state store before restarting consumers.
8. If errors have wide impact, enable circuit breakers or throttle incoming jobs per policy.
9. Update operation state and keep platform polling responses consistent.
10. Record incident timeline and root cause after recovery.

Never delete operation records just to silence alerts. Never manually rerun deprovision/provision without verifying idempotency and ownership.

## 19. Runbook for Failed Credential Rotation

When rotation fails:

1. Identify provider/account alias and the failing rotation stage.
2. Check the active credential version and expiry timestamp; do not print secret values to terminals or logs.
3. Verify whether the old credential is still valid and live provider requests are succeeding.
4. Check whether the candidate secret was created, validated, and published.
5. Check whether workers/client pools reloaded the new version or are still using the old version.
6. Verify candidate permissions using an appropriate read-only API call.
7. If the candidate is invalid, keep the valid old credential and roll back per procedure.
8. If the old credential has expired, follow approved recovery/break-glass procedures.
9. Revoke the old credential only after requests using the new credential are verified.
10. After rotation, verify provider auth failure rates and audit records.

Never paste secrets into chat, tickets, or alerts. Never revoke the old credential before confirming the candidate works when the provider supports overlap. If the provider does not support overlap, ensure a proper maintenance plan and rollback strategy.

## 20. Runbook for Resource Exhaustion

When quotas, queues, databases, or runtimes approach exhaustion:

1. Identify the resource and scope: provider/region, broker cluster, queue, database, or tenant quota.
2. Inspect usage, limit, reservations, headroom, and consumption rate.
3. Check backlog and processing rate to distinguish rising demand from falling worker throughput.
4. Inspect recent errors: quota exceeded, capacity unavailable, connection timeout, disk pressure, or OOM.
5. Temporarily rate-limit or shed requests per tenant/provider if needed to protect the broker.
6. Select an alternate target only if policy, region, security, and plan capabilities allow.
7. Release orphaned reservations after verifying terminal operations and backend state.
8. Scale workers/replicas or pools carefully; verify downstream dependencies can handle the load.
9. Request provider quota increases or expand capacity per procedure.
10. Monitor headroom and queue age until stable, then lift throttling.

Do not blindly increase thread pools, connection pools, or replicas. If the bottleneck is provider quota or database max connections, adding workers can worsen the outage.

## 21. Essential Operational Dashboards

A broker dashboard should include these sections:

### Operation Health

- Request rate by operation type.
- Success/failure rates.
- p50/p95/p99 durations.
- Oldest in-progress operation age.
- Retry and reconciliation counts.
- `IN_PROGRESS`/`RETRY_WAIT`/`FAILED` counts.
- `last_operation` polling latency.

### Credential Health

- Credential expiry countdown by provider/account alias.
- Rotation stage and duration.
- Last successful rotation.
- Rotation failure count.
- Provider 401/403 rate.
- Active and candidate credential versions as references/versions, never secrets.

### Capacity Health

- Provider quota used/reserved/limit/headroom.
- Queue depth and oldest message age.
- Worker count, throughput, and heartbeats.
- Database pool active/pending/max.
- Database disk/transaction log headroom.
- JVM heap, GC pauses, threads, and file descriptors.
- Kubernetes replicas, pending pods, memory/CPU throttling, and PVC usage where applicable.

Dashboards must link alerts to runbooks and log/trace queries. Per-tenant views must enforce authorization; internal operational dashboards can use aliases or groups instead of exposing sensitive IDs.

## 22. Testing Alerts and Telemetry

Do not deploy alerts and wait for a real outage to learn whether they fire. Test metric instrumentation, rule expressions, and notification routes.

| Test | How to Execute | Expected Result |
|---|---|---|
| Operation success | Run a successful operation fixture | Success counter increments, failure alert stays silent |
| Terminal failure | Make fake provider return permanent error | Failure counter increments, operation marked `FAILED` |
| Long-running operation | Keep operation `IN_PROGRESS` past threshold | Age alert fires after evaluation window |
| Transient retry | Fake provider returns 503 then succeeds | Retry metric increments, not counted as terminal failure |
| Worker loses heartbeat | Stop heartbeat in test | Stale heartbeat alert fires |
| Invalid rotation candidate | Fake provider rejects new credential | Rotation failure recorded by stage, old credential stays active per policy |
| Credential expiring soon | Set expiry timestamp near current time | Expiry warning fires |
| Expired credential | Set expiry in the past | Critical alert fires |
| Low quota | Reduce available headroom | Capacity alert fires |
| Queue backlog | Increase oldest message age and depth | Queue alert fires |
| Pool saturation | Push active near max and increase pending | Database pool alert fires |
| Missing telemetry | Stop scrape/exporter | Target-down or missing-metric alert fires |
| Alert recovery | Restore normal metrics | Alert resolves after stabilization window |
| Duplicate events | Send the same event multiple times | Metrics/state do not double-count side effects |
| Cardinality | Create many instances/tenants | No labels generated from resource IDs |

Use unit tests for Micrometer instrumentation, integration tests with fake providers/state stores, `promtool` unit tests for Prometheus rules, Alertmanager config validation, periodic synthetic operations, and controlled chaos/failure injection for timeouts, 401/403, 429, 5xx, and worker crashes.

Synthetic tests must use isolated test resources and tenants with cleanup, strict quotas, and no surprise costs.

## 23. Managing Alert Noise and Threshold Changes

Excessive alerts cause responders to ignore real incidents. Periodically review:

- Percentage of alerts confirmed actionable.
- Alerts that self-resolve before anyone acts.
- Duplicate alerts for the same incident.
- Time from firing to acknowledge/resolve.
- False positives caused by scrape gaps or deployments.
- Alerts lacking a runbook or owner.
- Thresholds outgrown by traffic growth.

Adjust thresholds using empirical data and SLOs. Time-of-day/day-of-week baselines can fit cyclical workloads, but never let adaptive thresholds mask prolonged degradation. Every rule change needs review, version control, and backtesting against historical data where available.

When deploying a new broker, start uncalibrated rules in observe mode or lower severity; enable paging after confirming low false-positive rates and proper coverage. Alerts for expiring credentials and auth loss must leave ample lead time rather than waiting until expiry to notify.

## 24. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Alerting only on HTTP 5xx | Misses operations stuck after HTTP 202 | Monitor operation state and age |
| Alerting on every retry | Noise and repeated alerts for one incident | Separate retry attempts from terminal operations |
| One timeout for all plans | False positives or late detection | Tune thresholds by operation/provider/plan and SLO |
| Marking rotation success upon secret creation | Live requests still use old secret or new secret lacks permissions | Validate, switch, verify, and revoke by stage |
| Revoking old credential too early | Provider call outage | Revoke only after candidate is verified |
| Logging secrets to debug rotation | Credential leakage | Log filtered versions/references and reason codes |
| Monitoring only CPU | Misses quotas, queues, pools, and disks | Track headroom/saturation per layer |
| Alerting on quota `used`, ignoring `reserved` | Accepts new requests past quota | Compute `used + reserved` |
| Queue depth without message age | Unknown whether backlog is stuck | Track oldest age and throughput |
| Scaling pools/workers unboundedly | Overloads downstream dependencies | Locate bottleneck and bound concurrency |
| Using resource IDs as metric labels | High cardinality and storage bloat | Put identifiers in logs/traces |
| Stale quota/expiry caches | Wrong capacity decisions | Monitor telemetry freshness |
| Missing runbooks | Responders waste time figuring out mitigation | Attach runbook, owner, and dashboard to every alert |
| Silencing alerts indefinitely | Real incidents go unnoticed | Require expiration, owner, and reason on silences |

## 25. Principles to Remember

Broker alerts must reflect real business state and capacity, not just HTTP server status. Prolonged operations are caught via age, heartbeats, queues, and terminal failures; credential rotation is tracked stage by stage while verifying the active credential in use; resource exhaustion is measured through headroom, reservations, and saturation across both providers and broker runtime.

When deploying **SPRING_CLOUD_SERVICE_BROKER**, apply these principles:

- Define SLOs and time budgets per operation type, service plan, and provider.
- Distinguish retryable failures, terminal failures, and unknown outcomes.
- Monitor operation state, oldest age, retries, reconciliation, and worker heartbeats.
- Never treat HTTP 202 as backend completion.
- Instrument credential rotation by stage, expiry, active version, and provider auth results.
- Never write secrets into metrics, logs, traces, or alert notifications.
- Track quota used, reserved, limit, and headroom.
- Monitor queue age, connection pools, database storage, runtime, and Kubernetes capacity.
- Use bounded-cardinality labels; look up specific resources in controlled logs/traces.
- Tier severity by blast radius and remaining response window.
- Attach runbooks, dashboards, owners, and routing to every alert.
- Test rules, notifications, recovery, and missing telemetry before enabling paging.

A well-designed alerting system lets operations detect incidents before platforms and users suffer broad impact, pinpoint the exact failing layer, and recover safely without creating duplicate resources, leaking credentials, or overloading the broker further.
