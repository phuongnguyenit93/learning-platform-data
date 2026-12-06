# Testing Network Outages, Region Loss, and Notification Provider Outages

An alerting system only delivers value when signals traverse the entire path from incident detection to the person responsible for acting. Prometheus may evaluate alerts accurately yet fail to reach Alertmanager; Alertmanager peers may lose contact with one another; a region may go down; or a notification provider may reject or drop messages. If testing stops at checking firing rules on dashboards, these flaws stay hidden until a real incident strikes.

In **DEVOPS_ALERTING_STRATEGY**, alert pipeline reliability tests must demonstrate that the system still detects, forwards, fails over, and recovers when a failure domain is isolated. This lesson focuses on three scenario groups: network disruptions, region loss, and notification provider outages. Every exercise requires defined scope, hypotheses, pass criteria, stop conditions, observers, and measurable evidence. Never assume Alertmanager or providers guarantee exactly-once delivery or unbounded queuing; verify actual behavior on your deployed versions and architecture.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the full alert path from rule evaluation to notification and human acknowledgement.
2. Identify failure domains across Prometheus, Alertmanager, networking, regions, and providers.
3. Design controlled connectivity-loss tests without impacting production beyond approved scope.
4. Test Alertmanager HA behavior during peer network partitions.
5. Test detection and failover to independent regional alerting paths when a region goes down.
6. Test notification provider outages, timeouts, DNS/TLS failures, and rate limits.
7. Distinguish provider acceptance, device delivery, and responder acknowledgement.
8. Measure latency, failure rates, backlogs, duplicates, and failover duration.
9. Restore systems, reconcile missing notifications, and archive test evidence.

## 1. Scope of the Alert Pipeline

A common alerting path comprises these components:

~~~mermaid
flowchart LR
    A[Application and exporters] --> B[Prometheus scrape]
    B --> C[Rule evaluation]
    C --> D[Alertmanager]
    D --> E[Grouping, inhibition, routing]
    E --> F[Notification gateway or queue]
    F --> G[Primary provider]
    F --> H[Fallback provider]
    G --> I[Responder device / app]
    H --> I
    I --> J[Acknowledgement]
~~~

Not every deployment includes a separate notification gateway or durable queue; some send straight from Alertmanager to providers. Map your actual architecture, marking stateful components, where alert state resides, where retries execute, and where failover to an alternate provider can occur.

Distinguish these milestones:

| Milestone | Meaning | What Cannot Be Concluded Yet |
|---|---|---|
| Alert condition firing | Rule evaluation finds the condition true | Whether the alert left Prometheus |
| Alertmanager received | Alertmanager ingested the alert | Whether notifications were built or sent |
| Notification attempted | Sender initiated delivery to receiver | Whether the provider accepted it |
| Provider accepted | API/provider confirmed acceptance per contract | Whether the responder saw it |
| Device delivered | Push/SMS/voice platform reports delivery to device/endpoint | Whether the responder read it |
| Acknowledged | Responder claimed ownership in the on-call platform | Whether the incident is resolved |
| Resolved | Alert condition cleared or incident closed per policy | Whether stale device notices were cleared |

An HTTP 2xx from a webhook usually proves only that the endpoint accepted the request—not that the responder read or ACKed it. Measure SLIs per milestone so gaps between providers and humans never go unnoticed.

## 2. Failure Domains to Test

Decompose the pipeline across links and services capable of failing independently:

| Failure Domain | Example Fault | Potential Impact |
|---|---|---|
| Exporter & Prometheus scrape | Unreachable target, scrape timeout | Missing data or target-down alerts |
| Prometheus to Alertmanager | Packet loss, blocked route, DNS failure | Firing alerts never reach Alertmanager |
| Alertmanager peer network | Gossip/cluster traffic partitioned | Peers desync notification logs; duplicate risk |
| Alertmanager process/host | Pod crash, node loss, full disk | One replica cannot route or notify |
| Egress from Alertmanager | NAT, firewall, proxy, or DNS outage | Unable to reach external services |
| Region | Region hosting monitoring or gateway fails | Simultaneous loss across shared domain |
| Notification provider | API outage, 5xx, timeout, 429, revoked credentials | Provider rejects notifications |
| Provider to user | Push gateway, carrier, or device failure | Provider accepts yet responder gets nothing |
| Secret distribution | Secret store, identity, or mount failure | Sender lacks valid credentials |
| Notification gateway/queue | Full queue, dead workers, storage unavailable | Delayed or lost notifications per contract |

Never test a single component and claim whole-pipeline resilience. For example, dropping Alertmanager-to-Slack leaves Prometheus-to-Alertmanager untested; losing an app region where monitoring is co-located can destroy detection itself.

## 3. Defining Objectives and Pass Criteria Before Testing

Before injecting faults, specify what must keep functioning and for how long.

Common metrics to define:

- **Detection latency:** fault start to rule or synthetic check detection.
- **Dispatch latency:** alert firing to start of notification attempt.
- **Provider acceptance latency:** send start to provider acceptance.
- **Human acknowledgement latency:** page creation to responder ACK.
- **Notification loss:** eligible alerts failing to reach any valid receiver.
- **Duplicate rate:** redundant notifications/incidents for the same test event.
- **Failover time:** primary failure to active backup delivery.
- **Recovery time:** fault removal to normal pipeline and queue state.

An example target for critical pages might require acceptance by primary or backup provider within 60 seconds; if neither accepts in time, an independent path detects and alerts; responder ACK follows separate on-call targets. Tailor figures to your organization's SLOs and capabilities rather than copying defaults blindly.

Separate provider acceptance SLOs from human acknowledgement SLOs. Watching HTTP successes alone paints green dashboards while responders receive no pages; watching ACK alone blurs Alertmanager faults with schedule or device issues.

## 4. Safety Principles for Fault Injection

Cutting networks, isolating regions, or blocking providers can drop live alerts. Manage tests like formal operational changes with explicit blast radius limits.

Before executing:

1. Hold an approved change request or game day with defined start/end windows.
2. Pinpoint exact test namespaces, pods, network policies, endpoints, and regions.
3. Use test alerts carrying distinct labels like `test_run_id`, `environment=staging`, and sandbox receivers.
4. Maintain out-of-band communication outside the system under test.
5. Assign an operator, observer, and someone authorized to abort.
6. Capture pre-fault baselines: firing counts, notification rates, delivery latency, backlogs, and SLIs.
7. Pre-verify rollback commands and procedures.
8. Confirm no active production incident needs uninterrupted notification paths.

Agree on stop conditions upfront—for example, impact leaking beyond the test namespace, live production alerts failing to reach backups, unbounded backlog growth, real-service SLI degradation, or inability to restore connectivity on time. When triggered, remove the fault immediately and prioritize incident handling.

Never partition production networks or shut down live providers just to see what happens. Any production resilience exercise requires approved chaos-engineering plans, strict blast-radius containment, live supervision, and independent communications.

## 5. Preparing Traceable Test Alerts

Test alerts need stable identity without looking like real incidents:

~~~yaml
groups:
  - name: alert-pipeline-test
    rules:
      - alert: AlertPipelineDeliveryTest
        expr: vector(1)
        for: 0m
        labels:
          severity: test
          service: alert-pipeline
          environment: staging
          test_run_id: "game-day-2026-01"
        annotations:
          summary: "Testing alert delivery path"
          description: "Test event used to measure detection, dispatch, and delivery."
          runbook_url: "https://runbooks.example.invalid/alert-pipeline-test"
~~~

This rule is illustrative for test environments; do not drop it directly into production. Use dedicated test receivers and routes, or a test harness emitting events with known fingerprints/dedup keys. Never keep unbounded random labels on long-lived metrics; restrict `test_run_id` to test scope so monitoring cardinality stays bounded.

Log timestamps on one synchronized clock, preferably UTC:

- `t0`: fault injected.
- `t1`: Prometheus marks alert firing.
- `t2`: Alertmanager receives alert.
- `t3`: notification attempt begins.
- `t4`: provider accepts or errors.
- `t5`: device receives notification (if provider emits delivery receipts).
- `t6`: test responder ACKs.
- `t7`: fault removed.
- `t8`: pipeline and backlog return to normal.

Never write tokens, webhook URLs, or authorization headers into test logs. Log test run IDs, sanitized alert fingerprints, receiver names, and non-sensitive provider request IDs.

## 6. Testing Network Disruption Between Prometheus and Alertmanager

This fault breaks delivery of evaluated alerts to the routing layer. In a test environment, inject packet loss, latency, or partitions between a test Prometheus instance and test Alertmanager endpoints.

Variants:

| Test | Fault | What to Observe |
|---|---|---|
| Latency | Elevated round-trip time | Dispatch latency and timeouts |
| Packet loss | Percentage packet drop | Retries, connection errors, and recovery lag |
| Connection refused | Closed listening port | How Prometheus surfaces send failures |
| DNS failure | Unresolvable Alertmanager hostname | DNS errors, retries, and recovery time |
| Full partition | Unreachable Alertmanager route | Alert state in Prometheus and behavior upon reconnect |

Verify expectations against your Prometheus version:

- Rule evaluations keep running while the Prometheus process and input data stay healthy.
- Send errors surface in Prometheus logs/metrics.
- Once connectivity returns, still-firing alerts forward per current sender/retry mechanics.
- Alerts that resolved during the partition behave cleanly without firing lingering stale pages.
- Never assume events queue durably forever—measure actual queue, retry, resend, and buffer limits.

When an alert fires and resolves completely during an outage, behavior depends on alert state and reconnect sync mechanics. Test explicitly with clear timings: one alert still firing at reconnect, and one resolved prior to reconnect.

## 7. Testing Network Partitions Between Alertmanager Peers

Alertmanager HA runs multiple replicas exchanging state via cluster gossip. Testing verifies partition behavior rather than assuming strict once-only delivery.

In staging:

1. Confirm peers are healthy with matching cluster membership.
2. Emit a test alert with a stable group key.
3. Briefly block peer-to-peer traffic isolating one replica from the rest.
4. Dispatch the same alert to replicas following production topology.
5. Observe notification counts, notification log/cluster health, and receivers.
6. Restore peer traffic.
7. Observe state convergence and check for post-heal duplicates.

Record:

- Notifications emitted per replica/receiver.
- Any duplicate pages or duplicate incidents.
- Time for peers to detect partition and time to reconverge.
- Gossip/cluster communication error logs.
- Any lost or delayed alerts after peers reconnect.

During certain partitions, replicas cannot share notification logs fast enough and may emit duplicates. Provider/gateway deduplication using group identities or idempotency keys mitigates impact, provided integration semantics support it. Never claim exactly-once delivery unless architecture and evidence prove it.

## 8. Testing Loss of an Alertmanager Replica or Node

Losing a replica differs from peer partitioning. Stop a test pod, drain a test node, or fail a replica's health check in staging.

Verify:

- Does Prometheus still have healthy Alertmanager endpoints?
- Does service discovery remove unhealthy endpoints?
- Do surviving replicas continue receiving and dispatching notifications?
- Do duplicates occur when the replica returns?
- Do replacement pods mount valid secrets and configs?
- Do readiness probes accurately reflect notification-sending readiness?
- Does the Alertmanager cluster reconverge once the new pod joins?

Do not stop at pod status `Running`. A running pod can still lack DNS, secret mounts, or provider reachability. Readiness checks and synthetic tests should verify prerequisites without paging live humans.

## 9. Testing Region Loss

Region outages carry wide blast radius across Prometheus, Alertmanager, secret agents, NATs, DNS resolvers, notification gateways, and applications alike. Co-locating all monitoring in the same region as monitored services risks total blindness during regional failures.

Resilient architectures must answer:

- Which monitoring runs outside the monitored region?
- Does a second Prometheus/Alertmanager or external monitor exist elsewhere?
- Does the backup region hold needed data, rules, and routes?
- Are notification providers and secret stores reachable from the backup region?
- Do DNS, identity, KMS, and egress depend on the failed region?
- Who gets alerted when both service owners and regional monitoring go dark?

### Test Scenario

| Step | Action | Verification |
|---|---|---|
| 1 | Baseline with both regions healthy | Test alert travels over primary path |
| 2 | Isolate region A monitoring or workloads in staging | Region B still observes region A signals |
| 3 | Trigger test alert in region A or external synthetic check | Alert detected from independent failure domain |
| 4 | Make region A's provider/egress unavailable | Delivery from region B succeeds |
| 5 | Restore region A | No notification storm as regions resync |
| 6 | Reconcile firing/resolved alerts and incidents | Zero missed critical events; duplicates quantified |

Distinguish two patterns:

- **Regional monitoring:** each region monitors locally and exports/notifies outward.
- **External/global monitoring:** an independent system probes endpoints and catches unresponsive regions.

High-criticality services benefit from both. Keep external monitoring outside the failure domains of the service, DNS, egress, and providers under test.

## 10. Testing Notification Provider Outages

Providers fail in many ways beyond HTTP 500:

| Failure Type | Example | What to Test |
|---|---|---|
| Timeout | Unresponsive API | Request timeouts, retries, and backlogs |
| 5xx | Server errors | Backoff, retry caps, and failover |
| 429 | Rate limit/quota exceeded | `Retry-After` compliance, throttling, page priority |
| DNS | Provider hostname unresolvable | Detection, independent resolver, recovery |
| TLS | Expired cert or handshake failure | Cert/transport alert without infinite retries |
| Authentication | Expired or revoked token | 401/403 classification and owner alerting |
| Provider outage | API/service down | Whether backup path is genuinely independent |
| Downstream delivery | Provider accepts yet push/voice misses device | Delivery receipts and fallback channels |

Test each failure mode using a test provider or fault-injecting proxy with test credentials and sandbox receivers. Never revoke production tokens or block live provider endpoints without approved changes/game days.

Document exact sender behavior: immediate retry, exponential backoff, pause, provider failover, or queuing. Verify retry caps and retention windows—never assume external provider APIs buffer durably or retry infinitely.

## 11. Designing Truly Independent Fallback Paths

A second provider helps only if it avoids the primary provider's failure domain.

Assess independence across:

- Distinct vendor/provider.
- Distinct network egress or gateway.
- Distinct region and DNS dependencies.
- Accessible secret stores/identity paths during primary region outages.
- Distinct delivery channels to responders (e.g., push/app vs. voice/SMS).
- Owned escalation schedules.

A common pattern routes Alertmanager into an internal notification gateway equipped with queues, circuit breakers, and failover policies to Provider B. The gateway needs health checks, durable storage where required, idempotency, and per-provider metrics.

**Never assume Alertmanager fails over to a second receiver automatically when the first errors.** Multi-receiver routes or `continue=true` typically fan out notifications to multiple receivers rather than conditional failover on delivery error. When conditional "send to B only if A fails" behavior is required, implement it in a notification gateway or an on-call platform with explicit failover support, and test the semantics.

Reference diagram:

~~~mermaid
flowchart TD
    A[Alertmanager HA] --> B[Notification gateway]
    B --> C{Provider A healthy?}
    C -- Yes --> D[Provider A]
    C -- No --> E[Provider B]
    D --> F[Delivery receipt / on-call]
    E --> F
    B --> G[Durable queue if required]
    B --> H[Secret-free metrics and audit]
~~~

Without a gateway, critical pages can fan out concurrently across two channels, accepting duplicates to be deduplicated/correlated at the incident layer. Choose deliberately between active-active fan-out and active-passive failover rather than conflating them.

## 12. Retries, Backoff, Queues, and Duplicates

During transient provider outages, retries allow delivery once services recover—yet overly aggressive retries worsen outages or trigger alert storms.

Retry policies should specify:

- Per-request timeout.
- Retryable errors: timeouts, 5xx, 429, or transient network errors.
- Non-retryable errors needing intervention: 401/403, invalid payloads, bad endpoints.
- Exponential backoff with jitter to desynchronize retries.
- Retry limits and retention duration.
- Priority ordering separating critical pages from informational notices.
- Dead-letter queues or undeliverable event stores where required.
- Post-recovery replay and deduplication mechanics.

Never retry bad credentials or invalid payloads infinitely. Never drop critical pages simply because queues fill up—enforce capacity alerts and lane priority. Measure both queue depth and oldest queued message age, as a shallow queue holding one stalled message still signals trouble.

Because retries typically yield at-least-once delivery, test duplicates explicitly. Pass stable idempotency keys tied to alert group/incident when gateways or providers support them. Never generate a fresh test run ID on every retry, which turns each retry into a brand-new incident.

## 13. Checking DNS, TLS, Egress, and Secret Dependencies

A provider can stay healthy while senders fail to reach it due to underlying plumbing:

- Regional DNS resolver fails or serves stale records.
- Egress firewall/NAT/proxy blocks endpoints.
- Invalid TLS trust bundles or certificates.
- Secret manager stops issuing tokens to new workloads.
- Workload identity federation breaks in backup regions.
- Clock skew causes valid tokens or certs to look expired.
- Network policies block egress from the monitoring namespace.

Test each dependency in staging. Record exact error classes rather than vague "provider unavailable" notes—DNS failures differ from HTTP 503, and TLS errors differ from 401 token errors, each demanding its own owner and runbook.

Check identical dependencies along fallback paths. If Provider B uses the same DNS resolver, egress gateway, or secret store as Provider A, one infrastructure failure kills both.

## 14. Metrics and PromQL for Observing Reliability

These metrics illustrate instrumentation conventions; not all exist natively in Alertmanager. Emit them from notification gateways or integration wrappers:

- `alert_delivery_attempts_total{provider,result}`: delivery attempts by provider and outcome.
- `alert_delivery_failures_total{provider,error_class}`: failed delivery count.
- `alert_delivery_latency_seconds{provider}`: latency to provider acceptance.
- `alert_delivery_queue_depth{queue}`: waiting messages if queued.
- `alert_delivery_oldest_age_seconds{queue}`: age of oldest queued message.
- `alert_pipeline_heartbeat_timestamp_seconds{pipeline}`: latest heartbeat timestamp.
- `alert_notification_failover_total{from_provider,to_provider}`: provider failover count.
- `alert_notification_duplicates_total{provider}`: detected duplicate count.

5-minute delivery failure ratio:

~~~promql
sum by (provider) (
  rate(alert_delivery_attempts_total{result="failed"}[5m])
)
/
clamp_min(
  sum by (provider) (
    rate(alert_delivery_attempts_total[5m])
  ),
  1
)
~~~

Age of oldest queued notification:

~~~promql
max by (queue) (
  alert_delivery_oldest_age_seconds
)
~~~

Detecting stalled pipeline heartbeats:

~~~promql
time() - max by (pipeline) (
  alert_pipeline_heartbeat_timestamp_seconds
)
~~~

Failover count over one hour:

~~~promql
sum by (from_provider, to_provider) (
  increase(alert_notification_failover_total[1h])
)
~~~

Adapt queries to actual metrics and labels. For failure ratios, clamping the denominator prevents division by zero during zero-traffic intervals yet does not replace dedicated absence/no-traffic alerts. Never put secret values, webhook URLs, or tokens into labels; keep labels low-cardinality (`provider`, `environment`, `region`, `result`, `error_class`).

## 15. Sequence for Running a Fault Test

A complete exercise follows nine phases:

1. **Plan:** state hypothesis, failure domain, test run ID, operator, observer, and stop criteria.
2. **Preflight:** verify test receivers, test alerts, baselines, permissions, and rollback.
3. **Baseline:** send a normal test alert and record per-hop timestamps.
4. **Inject:** introduce a single chosen fault within approved scope.
5. **Observe:** watch alert states, logs, metrics, queues, provider receipts, and ACKs.
6. **Evaluate:** compare against detection, dispatch, acceptance, and ACK targets.
7. **Restore:** remove the fault and confirm links/replicas/providers return healthy.
8. **Reconcile:** account for firing/resolved alerts, backlogs, duplicates, and open test incidents.
9. **Close:** archive evidence, document deviations, and assign remediation with owners/deadlines.

Do not inject multiple faults simultaneously on the first pass. Once individual failure modes are understood, run controlled compound tests—such as region loss combined with primary provider outage—to prove genuine fallback independence.

## 16. Isolated Fault Injection Examples

Use platform-appropriate tools:

- `tc netem` inside isolated network namespaces or test pods to inject latency/packet loss.
- Toxiproxy to simulate latency, timeouts, and connection resets.
- Chaos Mesh or LitmusChaos for Kubernetes network partitions and pod failures.
- Cloud provider fault-injection services for instance, zone, or network faults.
- Mock HTTP servers/proxies to return 429, 5xx, or timeouts.

Example `tc netem` inside an isolated test network namespace:

~~~bash
# Run ONLY inside an isolated, approved test network namespace or pod.
tc qdisc add dev eth0 root netem delay 200ms 50ms loss 10%

# Remove fault after test completion.
tc qdisc del dev eth0 root
~~~

Exact interface names and capabilities depend on environment. This affects the targeted interface—never run on shared production hosts or interfaces. Verify fault-removal commands work before injecting and keep an observer online.

For mock providers, configure proxies to toggle cleanly between success, timeout, 429, 500, and TLS errors, ensuring request headers and secrets are excluded from proxy access logs.

## 17. Recommended Test Matrix

| ID | Fault | Component Tested | Expected Outcome |
|---|---|---|---|
| NET-01 | 10% packet loss Prometheus -> Alertmanager | Network path | Send errors logged; still-firing alerts deliver post-heal per measured semantics |
| NET-02 | Full partition Prometheus -> Alertmanager | Network path | Rule evaluation continues; dispatch-loss alert fires |
| NET-03 | Alertmanager peer partition | HA cluster | Partition detected; duplicates measured; cluster reconverges post-heal |
| NET-04 | Loss of one Alertmanager pod | Compute/replica | Surviving replica keeps receiving and sending |
| REG-01 | Isolate region A monitoring | Region | Region B / external monitor detects and alerts |
| REG-02 | Loss of region A egress | NAT/firewall | Notifications from independent region still deliver |
| REG-03 | Region A recovery | Recovery | Alert states converge; backlogs/duplicates stay within policy |
| PROV-01 | Provider returns 500 | Provider API | Retry/backoff and failover operate per policy |
| PROV-02 | Provider timeout | Provider API | Timeouts measured; queues/fallbacks do not hang endlessly |
| PROV-03 | Provider returns 429 | Rate limit | Honors `Retry-After` if present; no retry storm |
| PROV-04 | DNS/TLS failure | Network/security | Errors classified and routed to owners |
| PROV-05 | Staging credential revoked | Authentication | Auth failure detected; zero secrets logged |
| PROV-06 | Primary provider outage | External service | Backup provider delivers pages within objective |
| REC-01 | Primary provider recovers | Recovery | Traffic returns per policy; duplicates deduped/measured |
| REC-02 | Queue backlog replay | Gateway/queue | Ordering, message age, and idempotency verified |

Expand the matrix across every region, provider, and critical alert class. Not all alerts share priority; test critical pages separately from warnings and informational notices.

## 18. Verifying Failover Without Misunderstanding Routes

In Alertmanager, routes choose receivers from labels and the route tree. A route can dispatch to multiple receivers by config, yet falling back to receiver B when receiver A fails does not happen automatically just because B appears further down the route tree.

Valid failover patterns:

1. **Notification gateway:** gateway inspects Provider A outcomes and switches to B on defined errors.
2. **On-call provider with built-in multi-channel redundancy:** platform manages channels and verifies delivery/ACK per policy.
3. **Active-active fan-out:** sends concurrently to two providers for critical pages, deduplicating at the incident layer.
4. **External dead-man monitoring:** independent system spots missing heartbeats or test notifications.

Document your exact model. Tests must prove Provider B actually activates when A breaks—not merely that A and B both work independently under sunny skies.

If failover relies on gateway timeouts, confirm timeouts are tuned cleanly rather than overly long. When providers return 429 or 401, gateways must classify errors rather than looping useless retries. Once the primary recovers, failback policies should avoid flapping back and forth.

## 19. Verifying Recovery and Reconciling Notifications

After removing faults, do not close tests merely because health checks turn green.

Verify:

- Prometheus sends alerts to all required Alertmanager endpoints.
- Alertmanager peers are connected and synchronized.
- Notification gateway/queue backlogs have drained below thresholds.
- Primary and backup providers hold expected policy states.
- Firing/resolved alerts processed accurately with zero lingering stale notices.
- Test incidents were ACKed, resolved, and closed.
- Duplicates and retries reconciled via test run IDs or provider request IDs.
- Zero leftover network rules, proxy faults, silences, or maintenance overrides remain.
- Temporary secrets, test receivers, and test credentials revoked per plan.
- Pipeline monitoring dashboards and alerts returned to baseline.

Decide whether delayed outage notifications warrant replay based on severity and age. Still-active critical pages may need resending; stale resolved warnings may need only audit logging. Avoid dumping entire queues un-triaged, which creates post-recovery alert storms.

## 20. Test Evidence and Post-Exercise Reporting

Save a concise, comparable report after every test:

| Field | Contents |
|---|---|
| Test ID | Unique game-day identifier |
| Hypothesis | What was expected to survive the fault |
| Scope | Affected namespace, service, region, peer, or provider |
| Start/end | UTC timestamps of fault window |
| Injection | Tooling and fault parameters |
| Detection | Timestamp alerts/synthetic checks fired |
| Dispatch | Timestamp Alertmanager/gateway initiated send |
| Provider result | Accepted, timeout, 429, 5xx, or auth failure |
| Human ack | Timestamp test responder acknowledged |
| Duplicate/loss | Duplicate count and events failing valid receivers |
| Recovery | Timestamp network/region/provider and queues stabilized |
| Deviations | Outcomes differing from objectives |
| Remediation | Owner, deadline, and verification method |

Exclude secrets, raw authorization headers, and credentialed webhook URLs from reports; use provider request IDs and secret references for traceability.

## 21. Design Flaws Commonly Exposed by Fault Tests

| Flaw | Consequence | Fix |
|---|---|---|
| Monitoring hosted solely in monitored region | Region outage destroys detection too | External/global or independent monitoring |
| Two providers sharing egress/DNS | One network fault breaks both paths | Separate failure domains and test real paths |
| Assuming a second route acts as fallback | Backup receiver stays idle when primary fails | Gateway/on-call failover with explicit conditions |
| Not separating provider acceptance and human ACK | Green dashboards hide silent responder misses | Milestone-specific SLIs |
| Skipping peer-partition tests | Duplicate bursts during HA splits | Peer-isolation game days and deduplication |
| Assuming queues are durable | Alerts drop during prolonged sender/provider outages | Verify delivery contracts, buffers, and retention |
| Retries without backoff | Amplifies provider outages | Exponential backoff, jitter, retry caps |
| Missing no-data/heartbeat alerts | Silent pipeline deaths go unnoticed | Independent dead-man monitoring |
| Replaying whole backlogs post-outage | Post-recovery notification storms | Filter by severity, TTL, and deduplication |
| Targeting live on-call schedules in drills | Wakes uninvolved responders | Sandbox schedules, test channels, notified participants |

## 22. Game-Day Sign-Off Checklist

- [ ] Fault scope and failure domains approved.
- [ ] Test receivers, test alerts, test run IDs, and independent communications ready.
- [ ] Baseline detection, dispatch, provider acceptance, and ACK metrics recorded.
- [ ] Stop conditions and tested rollbacks documented.
- [ ] Prometheus -> Alertmanager network tests completed.
- [ ] Alertmanager peer partition and replica-loss tests completed.
- [ ] Region-loss test executed from an independent failure domain.
- [ ] Provider timeout, 5xx, 429, DNS/TLS, and auth-failure tests completed.
- [ ] Fallback activation verified when primary provider breaks.
- [ ] Duplicates, notification loss, queue depth/age, and failover duration measured.
- [ ] Networking, regions, peers, providers, and secret access restored.
- [ ] Firing/resolved states, replays, duplicates, and test incidents reconciled.
- [ ] All faults, silences, proxy rules, and temporary credentials cleaned up.
- [ ] Remediation owners and deadlines assigned for every deviation.

## Conclusion

Alert pipeline reliability is proven only when systems continue detecting and routing alerts across independent failure domains under network outages, region loss, and notification provider failures. Test each stage individually, distinguish provider acceptance from human acknowledgement, measure duplicates and losses, and prove fallbacks actually engage. Enforce explicit scope, stop criteria, rollbacks, and observers during fault injection. Post-recovery, reconcile queues and alert states to prevent missed pages or notification storms. Evidence-backed game days with clear remediation turn HA assumptions into verified operational capability.
