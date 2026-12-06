# Designing Alert Pipelines That Keep Working During Primary Region Outages

When a deployment region suffers a broad outage, monitoring components hosted inside that same region can fail alongside the application: collectors stop scraping, Prometheus stops evaluating rules, Alertmanager cannot send notifications, or network routing becomes unreachable. If the entire alerting pipeline depends on the primary region, on-call teams may not know the region is down until users report failures.

This lesson belongs to the **Multi-Region and Dependencies** chapter of the `DEVOPS_ALERTING_STRATEGY` module — designing actionable operational alerts grounded in service health, SLOs, and user impact. Its goal is to design an alerting path that still detects and delivers information when the primary region loses connectivity, while keeping signal provenance clear so responders can distinguish service faults, cross-region faults, and monitoring system faults.

After this lesson, you will be able to:

- Identify monitoring components and dependencies that can fail together when the primary region goes down.
- Separate local fault detection from external detection of region unreachability.
- Design redundant collectors, rule evaluators, Alertmanagers, and notification channels across failure domains.
- Route, group, and deduplicate alerts from multiple regions without hiding independent incidents.
- Build region-failover runbooks and test alerting paths under region loss, network loss, and telemetry loss.

## 1. Identifying what must remain operational

First, trace the path from signal emission to the on-call responder and mark where a regional outage can break each link. An alerting pipeline typically comprises:

1. Applications, gateways, databases, queues, and dependencies emitting metrics, logs, or traces.
2. Collectors or exporters gathering signals in each region.
3. Storage and rule evaluators computing state, SLIs/SLOs, and alert conditions.
4. Alertmanager grouping alerts, applying inhibition, and selecting receivers.
5. Notification relays or integrations delivering to incident platforms, email, SMS, voice, or on-call channels.
6. On-call responders receiving alerts, opening dashboards/runbooks, and taking action.

If every component from collector to notification lives inside the primary region, losing that region eliminates both evidence and alarm delivery. Two independent capabilities are therefore required:

- **In-region detection:** recognizing component faults while the region operates, even if links to central hubs break.
- **Out-of-region detection:** recognizing the region stopped responding or sending heartbeats, even if all local monitoring has vanished.

No single internal metric proves an entire region is healthy. A health endpoint may respond while the payment flow is broken; a collector may keep running while the gateway is unreachable. Combine heartbeats, synthetic probes from multiple vantage points, dependency state, and user signals.

## 2. Multi-region alerting pipeline model

A practical design places local collection and rule evaluation in every region, paired with an independent observation layer in a backup region or external control plane. Example:

```mermaid
flowchart TB
  subgraph P["Primary Region"]
    PS["Services and exporters"] --> PC["Local Collector / Prometheus"]
    PC --> PA["Local HA Alertmanager"]
  end
  subgraph S["Secondary Region"]
    SS["Services and exporters"] --> SC["Local Collector / Prometheus"]
    SC --> SA["Local HA Alertmanager"]
    SP["External synthetic probes"] --> SR["Regional / global rules"]
    SR --> SA
  end
  PA --> N["Multi-region notification relay"]
  SA --> N
  N --> I["Incident platform / on-call channels"]
  P -. "remote write / federation" .-> G["Central observability store"]
  S -. "remote write / federation" .-> G
```

Design principles:

- Each region can collect and evaluate critical local alerts without needing the central metric store.
- Local Alertmanagers deliver alerts over egress paths independent of the primary region's application services.
- Checks in another region or external location continuously probe public endpoints, critical APIs, and primary-region heartbeats.
- The central observability store aids investigation and comparison, yet does not sit on the critical path for detection or paging.
- Notification relays and incident platforms are region-fault tolerant or have tested backup channels.

Remote write or federation helps centralize data, but must never be a prerequisite for local rule evaluation. When cross-region links sever, the region must still detect local faults, and the backup region must detect that the primary stopped reporting.

## 3. Dividing responsibility between local and remote detection

The two monitoring layers address different failure classes.

| Layer | Where it runs | Key signals | When useful |
|---|---|---|---|
| Local | Inside each region | Error rate, latency, saturation, queue lag, dependency state, application errors | A service or dependency fails while the region remains reachable |
| Remote | Another region or independent provider | Synthetic probes, region heartbeats, DNS/TLS/HTTP, public API status | Primary region loses networking, control plane, or internal monitoring |
| Global | Backup region or independent control plane | Cross-region availability, failover readiness, replication lag, simultaneous errors | Need to decide traffic shifts or coordinate multi-region incidents |

Synthetic probes should run from multiple independent locations. A single probe failure may stem from that vantage point's network path; simultaneous failures from multiple networks or regions provide far stronger evidence. For critical APIs, test a representative authenticated flow with safe read/write actions where possible; checking only a TCP port or `/health` rarely reflects real user experience.

Region heartbeats should be emitted periodically by a representative component and sent to an observability system outside the region. Heartbeats must carry timestamp, region name, and minimal component status. If a heartbeat disappears, the cause may be region disconnection, a dead exporter, expired credentials, or broken telemetry transport. Combine heartbeats with external probes and collector health checks to isolate the cause.

Do not use `up == 0` alone as the signal for primary region disruption. `up` reflects scraping a specific target; it does not tell whether all services in the region are reachable. Conversely, `up == 1` only confirms scraping succeeded, not that user transactions work.

## 4. Placing components across independent failure domains

Map the alerting pipeline's dependencies and identify what can fail together:

| Component | Risk if placed only in primary region | Redundant design |
|---|---|---|
| Collector / rule evaluator | Cannot collect or evaluate when region is lost | Local evaluator in each region; remote evaluator tracking heartbeats and probes |
| Alertmanager | Cannot fire alerts if primary instance or network fails | HA pair in each region; independent instance in backup region for global alerts |
| Metric store | Cannot view history when region fails | Remote write/federation to out-of-region store; keep local alert path |
| DNS and service discovery | Cannot resolve endpoints or receivers if regional control plane fails | Independent DNS, backup endpoints, caching, and per-region resolution tests |
| Secrets, certificates, and identity | Alertmanager cannot authenticate to receivers | Backup credentials managed securely out-of-region; monitor cert expiry and access |
| Notification provider | Notification channel lost with region | Multi-region relay or provider with backup endpoints; independent SMS/voice channel |
| Dashboards and runbooks | On-call cannot open docs when primary region fails | Store documentation out-of-region, emergency access copies, and break-glass permissions |

Treat the notification path as a production service. It has its own dependencies: DNS, egress, firewalls, proxies, secrets, TLS, API rate limits, and vendors. Do not deploy a notification relay in a backup region that still relies on private DNS, an identity provider, or a secret manager hosted solely in the primary region.

Backup credentials must be provisioned and rotated under security policies, follow least privilege, and have assigned owners. Never hardcode tokens, webhook secrets, or passwords in alert YAML, annotations, logs, or public runbooks. Monitor certificates ahead of expiration and ensure responders have emergency access if the primary identity system is impacted.

## 5. Designing backup alert delivery paths

A deployment model might include:

1. Each region runs a Prometheus/collector pair and an HA Alertmanager pair in appropriate failure domains.
2. Prometheus sends alerts to Alertmanager peers in its own region's HA cluster. Configure peers and gossip per your version's documentation.
3. A Prometheus or rule evaluator in the backup region gathers synthetic probes and heartbeats from all regions, sending regional alerts to its local Alertmanager.
4. Regional Alertmanagers send notifications to a multi-region fault-tolerant notification relay or incident platform.
5. The primary paging channel has at least one independent backup path, such as SMS/voice or an alternate vendor, with rehearsed escalation procedures.

Do not by default mesh all Alertmanagers across regions into one wide-area gossip cluster over WAN. Latency, network partitions, and cross-region instability can make cluster state unpredictable. Per-region HA pairs are typically simpler to operate; global alerts evaluate in the backup region. If an organization chooses a multi-region Alertmanager cluster, explicitly design quorum, peer reachability, partition behavior, and failover tests.

Example Prometheus configuration sending alerts to two Alertmanager peers in a local HA cluster:

```yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-a.monitoring.svc:9093
            - alertmanager-b.monitoring.svc:9093
```

This illustrates two peers in the same cluster. Do not place two independent Alertmanagers from different regions into this list assuming they automatically deduplicate; if they do not share HA state, they can send duplicate pages. Across independent delivery paths, rely on stable fingerprints and deduplication in the incident platform or notification relay.

Notification relays should use durable queues if delivery must survive temporary disconnections. Define retry durations, queue limits, expiration policies, behavior under provider rate limits, and handling of stale notifications once a region recovers. If no durable queue exists, document notification-loss bounds when relay processes or regions stop.

## 6. Detecting primary region outages with independent signals

### Region heartbeat

Suppose each region sends a timestamp metric `region_heartbeat_timestamp_seconds{region="primary"}` to Prometheus in the backup region. If the exporter is still scraped yet only holds an old heartbeat timestamp, check timestamp age:

```promql
time() - max_over_time(
  region_heartbeat_timestamp_seconds{region="primary"}[3m]
) > 180
```

This expression catches a heartbeat timestamp older than three minutes while samples still exist in the window. If the series disappears completely, pair it with an absence check:

```promql
absent_over_time(
  region_heartbeat_timestamp_seconds{region="primary"}[3m]
)
```

Illustrative rule:

```yaml
groups:
  - name: regional-connectivity
    rules:
      - alert: PrimaryRegionHeartbeatMissing
        expr: |
          absent_over_time(
            region_heartbeat_timestamp_seconds{region="primary"}[3m]
          )
        for: 1m
        labels:
          severity: page
          category: regional-outage
          affected_region: primary
          team: platform-oncall
        annotations:
          summary: "No heartbeat received from primary region"
          description: "Heartbeat absent for at least 3 minutes. Cross-check synthetic probes and telemetry transport before concluding region loss."
          runbook_url: "https://docs.example.com/runbooks/primary-region-outage"
```

`absent_over_time` indicates the series did not appear during the window, though it cannot by itself separate complete region loss from a broken telemetry path. Keep a separate alert for collectors/exporters and cross-check probes from multiple vantage points. Tune windows to match heartbeat frequency, scrape interval, and acceptable disruption duration.

### Synthetic probes from another region

Suppose a blackbox exporter in the backup region probes a critical primary-region endpoint and emits `probe_success` with labels `target` and `probe_location`:

```promql
max_over_time(
  probe_success{
    target="primary-critical-api",
    probe_location="secondary"
  }[2m]
) == 0
```

This rule catches continuous probe failure within the observation window from one location. With multiple vantage points, evaluate results from multiple independent networks and set an appropriate threshold—for instance, requiring at least two locations to fail before paging. Also alert if probe series disappear:

```promql
absent_over_time(
  probe_success{target="primary-critical-api"}[3m]
)
```

If only one probe location loses data, it may be a probe or network fault at that location. If primary heartbeats still arrive while all remote probes fail, the public endpoint or ingress path may be broken. If both heartbeats and all probes disappear, a regional or broad connectivity outage is more likely. Runbooks should guide responders through comparing these signal combinations.

### Do not mistake missing telemetry for a healthy service

A system can stop sending metrics because a collector died, remote write backed up, credentials expired, or a firewall blocked traffic. Alert on:

- Critical scrape targets missing or `up == 0`.
- Remote write queue growth, retries, or failed sample deliveries.
- Collector or evaluator heartbeats failing to update.
- Missing canary test alerts at receivers within committed intervals.
- Notification relay delivery failures or provider rejections.

A canary signal should traverse the exact rule, Alertmanager, relay, and receiver path used by real paging alerts. If the canary fails to arrive, an alert must fire from a separate independent monitoring path; otherwise, notification path failures can stay silent too.

## 7. Grouping, deduplication, and inhibition across regions

When a primary region loses connectivity, multiple alerts can fire simultaneously: API unreachable, heartbeat lost, probes failing, database replica lag rising, and downstream timeouts. Consolidate symptoms of the same incident while preserving origin and blast radius.

Useful labels typically include:

- `alertname`: incident type.
- `affected_region`: impacted region.
- `alert_origin_region`: region or system that detected the alert.
- `service` or `dependency`: involved component.
- `severity`, `team`, and `environment`: response level, owner, and environment.
- `incident_scope`: `regional`, `service`, or `global` if organizationally standardized.

Never place timestamps, request IDs, probe run IDs, or continuously changing values in fingerprints. If multiple regions detect the same incident, alerts can share a stable incident key like `affected_region`, `service`, `category`, and `severity` so the incident platform deduplicates them. Still keep `alert_origin_region` in the payload to show who detected it and which path still works.

Example Alertmanager grouping:

```yaml
route:
  receiver: incident-fallback
  group_by: [environment, affected_region, category, severity]
  group_wait: 15s
  group_interval: 2m
  repeat_interval: 30m
  routes:
    - matchers:
        - category="regional-outage"
        - severity="page"
      receiver: regional-incident-bridge
      continue: true
    - matchers:
        - severity="page"
      receiver: primary-oncall
```

With `continue: true`, alerts continue evaluating subsequent routes; without it, the first matching child route normally ends route selection. Confirm exact behavior against your organization's Alertmanager config and version. Keep the default receiver configured so unmatched alerts are never dropped.

Inhibition can cut secondary alerts once a primary-region outage alert fires:

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="PrimaryRegionUnavailable"
      - severity="page"
    target_matchers:
      - category="primary-region-symptom"
      - severity="warning"
    equal: [environment, affected_region]
```

This rule is illustrative. Apply `category="primary-region-symptom"` only to symptom alerts confirmed dependent on the same incident. Never inhibit independent alerts such as lost replication quorum, split-brain risk, backup failures, or backup-region faults. Those may require immediate action even after primary-region loss is confirmed.

Grouping merges notifications; dedup identifies the same alert or incident across sources; inhibition hides target alerts when source conditions match. These three mechanisms serve distinct purposes and must be tested separately.

## 8. Routing and escalation when the primary region is unreachable

Primary-region page alerts must have a delivery path to responders that does not depend on the failing service. Define:

1. Primary and backup on-call teams when the primary receiver or schedule is unavailable.
2. A secondary notification channel, such as SMS/voice or an alternate vendor.
3. Acknowledgement timeouts and escalation rules.
4. Who holds authority to shift traffic or trigger disaster recovery.
5. How to communicate if primary SSO, chat, or the incident platform is also affected.

Do not send all notifications through a single webhook hosted in the primary region. Receiver endpoints, DNS, TLS, egress, and credentials must all be tested from the backup region. A backup channel is useless if it shares a dependency that fails with the region.

Page notifications should state the affected region, start time, failing independent signals, detecting region, involved services/user flows, failover status, and runbook link. State clearly what is confirmed versus suspected; avoid declaring "entire region down" from a single failing probe.

## 9. Runbook for handling primary region outages

Runbooks must help responders confirm the incident and protect data before shifting traffic. Use this sequence:

1. **Confirm independent signals:** check primary-region heartbeats, synthetic probes from at least two vantage points, DNS/TLS, and key business endpoints. Inspect collectors, remote write, and notification canaries to separate region loss from telemetry loss.
2. **Determine scope:** identify affected services, regions, dependencies, availability zones, and user cohorts. Compare client-side errors against internal signals.
3. **Evaluate backup region state:** confirm capacity, health, versions, secrets, dependency connectivity, and readiness to absorb traffic. Do not shift load merely because the backup endpoint returns HTTP 200.
4. **Check data:** verify replication lag, commit status, RPO/RTO, consistency, and write authority. Confirm which region holds write rights to avoid split-brain.
5. **Decide failover:** per disaster recovery policy, authorized decision-makers confirm traffic-shift criteria, fence the old region if required, and execute incrementally under control. Alerts only provide signals; never auto-promote databases or alter routing without clear procedures and guardrails.
6. **Verify post-shift:** run synthetic transactions, monitor error rates, latencies, queues, replication, and fresh data. Watch capacity and saturation as traffic surges.
7. **Maintain communication and logs:** update the incident timeline, blast radius, decisions, actors, and criteria for returning to primary.
8. **Controlled failback:** shift back only when the primary region stabilizes, data is synchronized, write authority is unambiguous, and the failback plan is approved.

If the primary region disappears completely, responders still need access to dashboards and runbooks from another region. Emergency docs should detail break-glass access, where to check replication state, who authorizes failover, and how to confirm the old region is fenced.

## 10. Testing alerting paths during region loss

Do not assume a redundant design works simply because every Alertmanager reports `UP`. Rehearse the entire failure path in controlled environments.

| Scenario | Outcome to verify |
|---|---|
| Loss of one collector in primary region | Scrape/collector alert appears from active system; do not misclassify as total region loss |
| Remote write link lost while apps stay healthy | Local rules keep evaluating; telemetry backlog alert arrives over independent path |
| Complete primary region loss | Backup-region evaluator catches missing heartbeat/probes and pages on-call |
| Only one vantage point unreachable | Probe-location alert fires; do not auto-declare primary region outage |
| Primary notification relay stops | Backup relay or vendor delivers page; canary confirms alternate path |
| Receiver DNS, TLS, or credentials fail | Checks catch delivery error and recovery/backup path works |
| Cross-region network partitioned | Local alerts keep evaluating and delivering over working paths; no unintended WAN gossip dependency |
| Multiple regions detect one incident | Incident deduplicates/groups cleanly while retaining origin and independent faults |
| Backup region lacks capacity or has high replication lag | Runbook blocks blind failover; alerts surface unready conditions |
| Recovery and failback | Alerts resolve cleanly under explicit criteria; data and write authority verified before returning |

Exercises should record timestamps from fault injection to probe detection, rule firing, receiver receipt, and on-call acknowledgement. Compare timings against detection and response targets. Also test delayed notifications arriving after network recovery to avoid generating a storm of stale pages.

After every change to routes, DNS, secrets, certificates, Alertmanager, receivers, or on-call schedules, re-run end-to-end canaries from each region. Region-loss drills require defined scope, coordinator, stop criteria, and approved recovery plans.

## 11. Common design mistakes

- **Monitoring co-located with workloads:** losing the region kills both detector and notifier. Place a remote detection layer outside the failure domain.
- **Centralizing metrics into one hub only:** when inter-region links break, local alerting stops. Evaluate critical rules locally in each region.
- **Using a single probe as sole proof:** probe network faults cause false positives. Use multiple vantage points and independent heartbeats.
- **Treating `up == 1` as region health:** successful scraping does not prove business flows work. Add synthetic transactions and user SLIs.
- **Backup Alertmanager still depends on primary region:** DNS, secrets, identity, or webhooks become unreachable. Inventory and test every delivery dependency.
- **Meshing Alertmanager over WAN without partition tests:** peer state and notifications turn unpredictable. Pick clear failure domains and test disconnects.
- **Duplicating alerts without dedup:** multiple regions page for the same incident. Use stable fingerprints and appropriate grouping keys.
- **Overly broad inhibition:** hides replication errors or independent faults in the backup region. Suppress only confirmed symptoms of the same cause.
- **Auto-failover from a single alert:** probe false positives trigger shifts or split-brain. Enforce guardrails, fencing, and explicit decision workflows.
- **Skipping notification canaries:** alerting pipelines fail silently. Monitor canaries through the real pipeline and have an independent detector for missing canaries.
- **No out-of-region documentation:** responders cannot reach runbooks when needed most. Maintain independent documentation copies and emergency access.

## 12. Pre-production operational checklist

- [ ] Signal path diagram exists from each region to on-call with failure domains marked.
- [ ] Every region can evaluate critical local alerts if the central observability store is lost.
- [ ] A backup region or external system checks primary-region heartbeats and synthetic probes.
- [ ] Probes run from multiple vantage points; dedicated alerts fire when probes or exporters vanish.
- [ ] Alertmanager HA is deployed and tested matching the chosen cluster model.
- [ ] Notification relays, DNS, egress, secrets, TLS, and receivers do not depend solely on the primary region.
- [ ] Backup paging channels and escalation exist when primary incident platforms or chat fail.
- [ ] Grouping and dedup preserve detecting origin; inhibition hides only symptoms of the same incident.
- [ ] Alerts specify affected region, origin region, impact level, owner, and runbook.
- [ ] Dashboards, runbooks, and break-glass access are reachable from another region.
- [ ] Failover gates verify capacity, replication, RPO/RTO, and fencing.
- [ ] Collector loss, remote write loss, full region loss, notification failures, partitions, and failback have been rehearsed.
- [ ] End-to-end canaries run and track detection, delivery, and acknowledgement latency.

A region-resilient alerting pipeline must keep answering four questions when the primary region vanishes: **which region lost serving capability, which independent signals confirm it, which channels can still deliver notifications, and who holds authority to execute the next recovery step**. When local detection, remote detection, and notification paths sit across tested failure domains, a regional outage no longer silences the alerting system.
