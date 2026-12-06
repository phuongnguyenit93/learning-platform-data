# Designing Redundancy and Avoiding Circular Dependencies on Monitored Systems

An alerting system is only useful when notifications still reach responsible people during a service outage. Yet alert pipelines frequently run on the very infrastructure they monitor: Prometheus scrapes metrics from a cluster, Alertmanager runs inside that cluster, the notification gateway relies on internal DNS and identity, and delivery channels may depend on a disrupted network or provider. If an underlying infrastructure fault breaks both detection and notification delivery simultaneously, operations teams go blind precisely when alerts matter most.

This lesson belongs to the **Alert Pipeline Reliability** chapter of **DEVOPS_ALERTING_STRATEGY**—designing actionable operational alerts grounded in service health signals, SLOs, and user impact. The focus is on designing redundancy by failure domain, preserving detection when the monitoring plane degrades, and eliminating circular dependencies that prevent an alerting system from reporting its own failures.

After completing this lesson, operators will be able to:

- Draw a dependency graph covering the entire detection, processing, and notification delivery path.
- Identify single points of failure and circular dependencies between the monitoring plane and workloads.
- Design out-of-band alerting channels and heartbeats to detect silent pipelines.
- Use buffers, durable queues, bounded retries, and idempotency to protect notifications.
- Build fallbacks aligned with severity and failure domains.
- Test loss of DNS, network, identity, queues, Alertmanager, providers, and deployment regions.
- Define SLIs/SLOs for the alert pipeline itself and author recovery runbooks.

## 1. Treating the Alert Pipeline as a Production Service

An alert pipeline shares the lifecycle of a business service: it ingests data, evaluates conditions, emits events, routes, delivers notifications, and tracks confirmations. A common path looks like:

~~~mermaid
flowchart LR
  A["Metrics / Events"] --> B["Prometheus / Rule evaluator"]
  B --> C["Alertmanager"]
  C --> D["Notification gateway"]
  D --> E["Durable queue"]
  E --> F["Delivery workers"]
  F --> G["Email / SMS / Paging provider"]
  G --> H["On-call acknowledgement"]
~~~

Each hop fails in distinct ways:

| Stage | Possible Failure | Consequence |
|---|---|---|
| Metric/event collection | Targets, exporters, or scrape paths disconnect | No data available for detection |
| Rule evaluation | Prometheus stops, rules fail to load, or data goes stale | Alerts never fire or fire late |
| Alertmanager | Process crashes, peer partition, misconfiguration | Alerts go unprocessed or notifications lag |
| Notification gateway | DNS, TLS, identity, or gateway failure | Delivery requests cannot be accepted |
| Queue/buffer | Full disk, lost quorum, disk failure | Events lost or rejected |
| Delivery worker | Network errors, rate limits, expired credentials | Notifications never reach providers |
| Provider | API outage or exhausted quota | Responders never receive notifications |
| Acknowledgement | Links, apps, or identity unreachable | Incidents cannot be ACKed or escalated |

Pipeline reliability is not equal to Prometheus or Alertmanager uptime alone. When multiple hops must work simultaneously, a single failure in any mandatory hop breaks the whole path. Therefore, you must identify which components lie on the critical path, which can retry, and which require independent backups.

Separate two objectives:

- **Detection reliability:** does the system catch incidents, keep data fresh, and evaluate rules on time?
- **Delivery reliability:** do generated alerts reach the right person on time with confirmation?

Green dashboards at the delivery layer do not prove detection works. Conversely, firing alerts in Prometheus do not prove notifications reached on-call responders.

## 2. Mapping Dependencies and Finding Circularities

Before adding replicas or backup receivers, graph every component the pipeline requires to operate—including direct and foundational dependencies:

- Monitoring: Prometheus, Alertmanager, rule storage, service discovery, and exporters.
- Compute/network: Kubernetes API, scheduler, nodes, network policies, load balancers, and DNS.
- Identity/security: IAM, service accounts, certificate authorities, secret managers, and token refreshers.
- Data/delivery: queues, databases, object storage, notification gateways, and providers.
- Human access: VPN, SSO, incident management, paging apps, and receiving devices.

A circular dependency occurs when A requires B to report B's failure, while B relies on A to function. Example:

~~~mermaid
flowchart TD
  A["Alertmanager"] --> B["Internal notification gateway"]
  B --> C["Internal DNS"]
  C --> D["Cluster control plane"]
  D --> A
  style A stroke:#dc6b4a,stroke-width:2px
  style D stroke:#dc6b4a,stroke-width:2px
~~~

If the cluster control plane or internal DNS breaks, the gateway cannot resolve endpoints, Alertmanager cannot send notifications, and the very system tasked with reporting the outage cannot deliver its alert. Adding extra replicas inside that same cluster fails to break the shared circularity.

Annotate each dependency with three properties:

1. **Failure domain:** shared process, node, cluster, region, cloud account, network, provider, or organization?
2. **Criticality:** is it mandatory for generating, sending, or acknowledging alerts?
3. **Fallback:** if lost, what alternate path still operates and does it share the same failure domain?

A backup path only helps when it avoids the causes that break the primary path. Two gateway pods sitting in the same node pool, sharing DNS, IAM, and network carrier, can fail together. Audit independence across compute, network, identity, storage, region, and provider.

You do not need to eliminate every shared dependency everywhere. Focus on isolating dependencies likely to fail alongside the very incidents you need to report—especially DNS, identity, control planes, queues, and notification channels.

## 3. Identifying Failure Domains and Designing Backups

Effective redundancy classifies failure scopes and selects matching mitigations:

| Failure Domain | Example | Redundancy Option |
|---|---|---|
| Process/container | Prometheus or gateway crashes | Replicas, restart policies, and health checks |
| Node/zone | Node pool or availability zone fails | Cross-node/zone placement and multi-zone endpoints |
| Cluster/control plane | Kubernetes API or cluster networking fails | Out-of-cluster monitoring stack or dedicated management cluster |
| Network/DNS | Internal DNS or network routes fail | Out-of-band endpoints, independent DNS/providers, controlled addressing |
| Identity/secrets | IAM, SSO, or secret manager fails | Policy-issued pre-provisioned credentials/workload identities and independent admin path |
| Storage/queue | Full disk, lost quorum, or write failures | Failure-domain-aware replication, bounded local buffers, capacity alerts |
| Notification provider | SMS, email, or paging API fails | Secondary provider or independent communication channel |
| Region/account | Cloud region or account becomes unreachable | Secondary region/account with tested permissions and networking |

### Redundancy Is More Than Replica Count

Two replicas in the same failure domain protect against single-process crashes, not shared-domain failures. When reviewing a backup design, ask:

- Are replicas scheduled on separate nodes and availability zones?
- Do both delivery paths share the same DNS resolver, NAT gateway, firewall, or proxy?
- Are credentials for both paths minted by the same fragile identity service?
- Does the backup queue live in the same cluster or storage account?
- Does the secondary provider ride on the same upstream carrier or API gateway?
- Can responders still receive alerts when SSO, VPN, or internal apps are down?

Critical alerts may require two distinct channel types—such as a primary paging provider plus backup SMS/voice—with separate recipient details, credentials, quotas, and test procedures. Avoid spraying every warning across all channels; that adds load, fuels fatigue, and erodes emergency-channel urgency.

### Primary and Fallback

Policy must specify explicit failover triggers:

- Notification gateway fails to accept requests or confirm durable persistence.
- Queue writes fail after bounded retries.
- Provider returns prolonged transient errors, rate limits, or auth errors.
- Critical notifications remain unacknowledged past the time threshold.
- Pipeline heartbeats fail to reach the independent monitor.

Do not apply identical triggers across all severities. Warnings tolerate delay and grouping; critical alerts require faster failover. Control fallbacks carefully so a single outage does not trigger notification storms across every provider.

## 4. Building an Out-of-Band Monitoring Channel

**Out-of-band monitoring** is an observation layer independent of the monitored system. It can run in a separate account, cluster, or provider, ingesting only minimal health signals from the monitoring plane.

An out-of-band system can verify:

- Whether Prometheus endpoints respond and rule evaluations advance.
- Whether Alertmanager APIs or health endpoints are reachable.
- Whether the notification gateway accepts test requests and writes to queues.
- Whether canary notifications reach a test receiver.
- Whether periodic heartbeats from the monitoring plane arrive externally.
- Whether queue age, delivery latency, or provider failures breach thresholds.

Do not duplicate the entire monitoring stack out-of-band and recreate a sprawling circular dependency. Start with a small set of vital signals and an independent reporting path. The out-of-band system needs its own DNS, identity, storage, and delivery path sufficient to announce primary pipeline loss.

### Heartbeats and Dead Man's Switches

A straightforward way to catch silent pipelines is sending periodic heartbeats to an external service. Prometheus keeps an alert perpetually firing whenever healthy:

~~~yaml
groups:
  - name: alert-pipeline-watchdog
    rules:
      - alert: AlertPipelineWatchdog
        expr: vector(1)
        labels:
          severity: none
          alert_family: watchdog
        annotations:
          summary: "Heartbeat confirming the alert pipeline is active"
          description: "This alert must be sent periodically to the external heartbeat service."
~~~

Alertmanager routes this watchdog alert through a dedicated receiver to the out-of-band heartbeat service. That service records arrival timestamps; if heartbeats miss their window, the external service itself alerts over an independent channel.

This pattern carries two strict prerequisites:

1. Heartbeats must traverse the exact Alertmanager and delivery path you want verified. Probing Prometheus directly skips downstream stages.
2. The system alerting on missing heartbeats must stay independent of the tested Alertmanager, gateway, DNS, and provider. Routing watchdog alerts back through the same pipeline leaves the circular dependency intact.

Heartbeats prove only that the canary path works to its test endpoint—not that every route, receiver, or on-call team works. Combine heartbeats with per-provider canaries and periodic acknowledgement tests in non-disruptive test environments.

Pick heartbeat intervals and timeouts around desired detection latency. Overly tight timeouts cause false alarms during brief network jitter; overly loose timeouts leave blind spots open for too long. Require consecutive misses or controlled grace windows before paging.

## 5. Buffering and Queuing Through Transient Outages

Notifications that cannot send immediately do not have to be dropped. Durable queues decouple alert ingestion from provider availability.

~~~mermaid
flowchart LR
  A["Alertmanager"] --> B["Gateway"]
  B --> C["Durable queue"]
  C --> D["Worker primary"]
  C --> E["Worker fallback"]
  D --> F["Provider A"]
  E --> G["Provider B"]
  D --> H["Delivery status"]
  E --> H
~~~

Queue design must address:

- **Durability:** acknowledged enqueues survive restarts or node loss per promised durability level.
- **Replication:** queue replicas span separate failure domains if zone or region resilience is required.
- **Capacity:** sized for expected outage windows with explicit caps and near-full alerts.
- **Retention/TTL:** old alerts expire after their usefulness ends; do not deliver stale alarms as if active now.
- **Ordering:** decide whether per-incident/group ordering is required; many alerts send cleanly in parallel.
- **Backpressure:** when providers slow down, workers throttle while queues grow safely instead of exhausting gateway or Alertmanager memory.
- **Acknowledgement:** mark complete only after receiving confirmation per provider or broker contract.

Never treat gateway HTTP 200 as proof a responder received the notification. Separate states: `accepted`, `persisted`, `dispatched`, `provider-accepted`, `delivered` (when evidenced), and `acknowledged by human`. Give each state clear, measurable meaning.

### Local Buffers and Data-Loss Limits

When gateways or agents buffer locally, define capacity, storage paths, and disk-full behavior. Local buffers absorb brief network blips yet fail when nodes or volumes die. Critical alerts should not rely solely on volatile in-memory queues.

Avoid building a single shared queue that acts as a SPOF across all providers. Use regionally replicated queues, multiple partitions, or backup intake gateways. Whatever architecture you choose, test quorum-loss behavior and never confirm `accepted` before writes meet durability guarantees.

## 6. Retries, Backoff, Circuit Breakers, and Idempotency

Retries bridge transient faults yet worsen outages if all workers retry simultaneously. Policies should specify:

- Exponential backoff widening intervals between attempts.
- Jitter scattering retry times to prevent synchronized load spikes.
- Caps on attempt count or total retry duration.
- Honoring `Retry-After` headers when providers throttle with guidance.
- Distinguishing transient errors from permanent errors.
- Circuit breakers halting calls to broken providers while permitting controlled probes.
- Concurrency limits tuned to provider quotas and capacity.

Illustrative retry policy:

~~~yaml
delivery:
  max_attempts: 8
  initial_backoff: 2s
  max_backoff: 5m
  jitter: true
  respect_retry_after: true
  circuit_breaker:
    failure_threshold: 5
    open_interval: 60s
    half_open_probe_limit: 1
~~~

This structure illustrates a custom delivery worker rather than standard Alertmanager configuration. Tune values to SLAs, quotas, and alert lifetimes. For critical alerts, retry windows must finish inside the team's required awareness deadline.

### At-Least-Once Delivery and Idempotency

When a worker dispatches a notification yet drops the response, it cannot tell whether the provider succeeded. Retrying can duplicate the message, meaning practical pipelines typically deliver at-least-once rather than exactly-once.

Supply a stable idempotency key so receivers or gateways recognize the same logical send—derived from alert fingerprint, group key, firing/resolved state, and incident window per policy. Never seed keys from per-retry timestamps, which turn every retry into a new event.

Retain idempotency state long enough to cover retries and outages. Duplicate arrivals should return the prior result or link to the earlier notification rather than spawning new tickets. If a provider lacks idempotency APIs, track send state in the gateway and document the narrow duplicate window.

### Dead-Letter Queues

Once retries exhaust or permanent errors hit, move events to a dead-letter queue (DLQ) recording reason, timestamp, provider, and attempt count. DLQs need owners, independent alerts, replay procedures, and expiry rules. Never blindly replay stale or resolved alerts; verify live incident state before resending.

## 7. Breaking Circular Dependencies on DNS, Identity, Secrets, and Control Planes

Foundational services touch multiple pipeline stages. Treat them as explicit dependencies rather than assuming perpetual uptime.

### DNS and Service Discovery

If gateways call internal hostnames and internal DNS fails, all notifications can fail even while external providers are healthy. Mitigations include pre-resolved managed endpoints, resolvers outside the failure domain, or controlled direct paths. Never hardcode static IPs long-term for dynamic provider endpoints without update automation and TLS certificate validation.

### Identity and Secrets

If gateways must query a failing IAM or secret manager to fetch credentials at send time, delivery stalls. Mitigate with pre-refreshed workload identities/tokens, policy-bounded short-lived credential caches, or separately managed least-privilege emergency credentials. Never bake long-lived secrets into container images, source code, or logs. Backup credentials must be rotated, audited, and tested—never left as unmonitored broad privileges.

### Control Plane and Orchestration

When Prometheus, Alertmanager, and notification gateways share one Kubernetes cluster, a control-plane, CNI, or node-pool outage breaks everything at once. An external monitoring layer should check health endpoints, node/cluster reachability, and primary pipeline heartbeats. A separate management cluster or external SaaS works, provided you evaluate that layer's own dependencies too.

### Time and Certificates

Clock skew invalidates tokens, TLS certificates, and alert timestamps. Monitor clock synchronization on critical nodes. Certificate renewal and secret rotation must remain operable even if the control plane or identity service degrades; never make renewal depend solely on the very endpoint currently broken.

## 8. Fallback Notifications Without Creating Loops

Fallback does not mean forwarding send failures to another receiver inside the same broken system. If the primary gateway and fallback receiver share DNS, cluster, IAM, or provider, they are not independent paths.

Strategy segmented by severity:

| Severity | Primary Path | Fallback | Action |
|---|---|---|---|
| Info | Dashboard or event log | No urgent delivery needed | Retain data and monitor |
| Warning | Primary email/chat provider | Queue and retry; digest post-recovery | Group notifications; avoid paging |
| Critical | Primary paging provider | SMS/voice or out-of-band channel/device | Switch channels when unacknowledged |
| Pipeline critical | Primary Alertmanager/gateway | Independent out-of-band watchdog | Report missing heartbeats via separate system |

Do not configure two receivers to blast every normal critical alert simultaneously if that creates double pages for routine events. Escalate based on missing acknowledgements or failed deliveries so fallback triggers only when needed.

Cap per-incident sends: attempt counts, reminder intervals, fallback channels, and stop times. Upon primary recovery, avoid flooding responders with stale backlogs. Prioritize active firing alerts, open incidents, and ongoing impact; drop or mark stale expired events per policy.

## 9. Measuring Pipeline SLIs and SLOs

Measure pipeline reliability like any critical service. Useful SLIs:

| SLI | Definition | What to Observe |
|---|---|---|
| Alert evaluation freshness | Data age plus lag from true condition to alert firing | Scrape lag, rule evaluation duration |
| Ingestion success | Ratio of valid alerts accepted and durably stored by gateway/queue | Accepted/persisted over valid requests |
| Notification delivery latency | Elapsed time from firing to provider-accepted or delivered | p50/p95/p99 by severity and provider |
| Delivery success rate | Ratio of notifications accepted by providers within deadline | Success/failure by error class |
| Acknowledgement latency | Elapsed time from notification to responder confirmation | Acknowledgement percentiles |
| Watchdog availability | Ratio of heartbeats received on time out-of-band | Missed heartbeats and blind duration |

An example SLO might mandate 99.9% of critical alerts accepted by providers within 60 seconds over a 30-day window. This is an example; distinguish `provider-accepted` from `human-acknowledged`, as they measure different events. Critical notifications can carry a separate acknowledgement SLO.

Never monitor only aggregate success rates. Segment by provider, severity, region, and alert class so healthy warnings do not mask a failing paging provider. Watch for missing alerts too: unusually long silence requires heartbeats and canaries to rule out a dead pipeline.

Alert separately on:

- Queue depth and oldest queued event age.
- Retry rates, DLQ growth, and provider errors by status code.
- Open circuit breakers and open duration.
- Alertmanager peer health and notification send failures.
- Late or missing heartbeats.
- Expiring credentials, DNS resolution failures, and expiring certificates.
- Fallback activations and dropped stale alerts.

Alerts covering these pipeline metrics require appropriately independent delivery paths. If they only travel through the failing gateway itself, back them up with an out-of-band watchdog.

## 10. Runbook When the Alert Pipeline Degrades

Runbooks must help responders isolate detection failures, ingestion failures, queue stalls, and provider outages:

1. **Scope the failure:** are alerts failing to generate, missing Alertmanager, rejected by gateway, stalled in queue, or failing at the provider?
2. **Check out-of-band heartbeats:** verify whether the monitoring plane is emitting canaries, check the latest heartbeat timestamp, and note which provider is tested.
3. **Check inputs:** verify scrape freshness, target health, rule evaluation, and firing states.
4. **Check Alertmanager:** inspect peer membership, route matches, notification logs, receiver config, and send errors.
5. **Check gateway/queue:** inspect health, disk/quorum, queue depth, oldest age, DLQ, worker concurrency, and backpressure.
6. **Check infrastructure:** inspect DNS, network routes, TLS, IAM, credentials, secret mounts, and clock sync.
7. **Fail over:** engage backup providers or out-of-band channels by severity; confirm a test notification reaches a controlled receiver.
8. **Drain backlog carefully:** separate firing, resolved, and stale items; verify idempotency; rate-limit replays while watching quotas.
9. **Verify recovery:** confirm heartbeats resume, canaries succeed, queues drain, providers accept traffic, and on-call teams acknowledge.
10. **Document postmortem:** record timeline, blind-window duration, delayed/lost/duplicate counts, root failure domain, and preventive actions.

Runbooks require controlled emergency access, provider contacts, test endpoints, out-of-band dashboards, and replay instructions. Never embed secrets or tokens directly in runbooks; reference where credentials reside and who holds access.

## 11. Testing Resilience

Redundancy tests must verify both detection and delivery. Run in staging or approved exercises with bounded blast radius and coordinators:

| Test Case | Expected Behavior | Evidence |
|---|---|---|
| Stop one Prometheus | Surviving replica continues evaluating rules | Firing alerts and heartbeats continue |
| Stop one Alertmanager | Surviving peer receives alerts | Notifications still reach receivers |
| Partition gossip network | Watchdog catches cluster anomaly; duplicates tracked | Peer health and notification logs |
| Break internal DNS | Out-of-band path still reports incident | Canary via independent resolver/provider |
| Secret manager unreachable | Pre-issued credentials remain valid within policy window or fallback triggers | Gateway auth results and audits |
| Queue unwritable | Gateway rejects or buffers per policy without false persistence acks | Queue errors, buffer utilization |
| Primary provider returns 429/5xx | Backoff, `Retry-After`, and conditional failover engage | Attempt logs, queue age, provider responses |
| Primary provider full outage | Backup channel delivers critical alerts | Delivery records and acknowledgements |
| DLQ growth | Pipeline alerts independently with assigned owner | DLQ depth, oldest age, replay records |
| Heartbeats stop | External service alerts via independent path | Missing-heartbeat timestamp and external notification |
| Post-outage backlog | Rate-limited replay, stale drops, zero duplicate incidents | Idempotency outcomes, backlog drain rate |

Do not stop at single-component failures. Test plausible compound failures—such as DNS outage combined with primary provider failure, or cluster control-plane outage during queue saturation. Every drill requires explicit stop criteria and rollback plans.

After each test, record:

- Time to detect pipeline failure.
- Time until backup notification arrives.
- Counts of delayed, lost, duplicate, or stale alerts.
- Newly discovered shared failure domains.
- Manual recovery steps required.
- Required updates to runbooks, topology, or quotas.

## 12. Common Design Mistakes

- **Running all monitoring inside the monitored cluster:** cluster outages erase both detection and alerting. Add out-of-cluster watchdogs or monitors.
- **Two providers sharing hidden dependencies:** common DNS, network, or gateways break both paths together. Separate failure domains and test independently.
- **Heartbeats traversing non-representative paths:** probing Prometheus directly skips Alertmanager and providers. Route canaries across the full protected pipeline.
- **Watchdogs using the primary pipeline:** primary outages silence the watchdog too. Use out-of-band heartbeat receivers and notifications.
- **Unbounded queues:** prolonged outages fill disks and trigger cascading crashes. Enforce capacity caps, TTLs, backpressure, and alerts.
- **Retries without jitter or caps:** provider recovery triggers retry storms. Apply backoff, jitter, quotas, and circuit breakers.
- **Mistaking HTTP 200 for responder receipt:** gateways may merely accept intake. Track `persisted`, `provider-accepted`, `delivered`, and `acknowledged` separately.
- **Replaying entire backlogs blindly:** stale alerts flood responders post-outage. Filter by incident state, TTL, and severity.
- **Untested backup credentials:** discovered expired or under-privileged during crises. Test regularly and audit rotation.
- **Self-referential fallback loops:** alerts about gateway failures route through that same gateway. Use independent out-of-band channels.
- **Missing idempotency:** timeouts cause retries to spawn duplicate tickets. Use stable keys and bounded state tracking.
- **Not measuring missing alerts:** silent pipelines look like calm systems. Maintain watchdogs, canaries, and freshness SLIs.

## 13. Pre-Production Checklist for Alert Pipelines

- [ ] Dependency graph maps metrics, rules, Alertmanager, gateways, queues, providers, and acknowledgements.
- [ ] Shared failure domains are flagged and mitigated.
- [ ] At least one out-of-band watchdog operates independently of the primary pipeline.
- [ ] Heartbeats traverse the live delivery path to an independent receiver.
- [ ] Fallback channels have independently tested providers, DNS, identity, and credentials.
- [ ] Queues enforce durability, replication, capacity caps, TTLs, backpressure, and DLQs.
- [ ] Retries apply caps, exponential backoff, jitter, and rate-limit compliance.
- [ ] Receivers support idempotency or duplicate-handling procedures.
- [ ] `accepted`, `persisted`, `provider-accepted`, `delivered`, and `acknowledged` are distinguished.
- [ ] SLIs/SLOs track freshness, delivery latency, success rates, and acknowledgements.
- [ ] Runbooks detail channel switching, backlog replay, stale pruning, and recovery checks.
- [ ] Exercises have tested loss of Prometheus, Alertmanager, DNS, identity, queues, providers, and network partitions.
- [ ] Compound failures and periodic checks of credentials, certificates, quotas, and queue capacity are in place.

A reliable alert pipeline must continue signaling even when parts of the monitoring plane or underlying infrastructure degrade. That demands understanding failure domains, maintaining out-of-band heartbeats, enforcing bounded buffers, controlling retries, ensuring idempotent receivers, and keeping clear recovery runbooks. Above all, the pipeline's self-monitoring must travel over an independent observation and notification path—otherwise, the worst pipeline failure is complete silence.
