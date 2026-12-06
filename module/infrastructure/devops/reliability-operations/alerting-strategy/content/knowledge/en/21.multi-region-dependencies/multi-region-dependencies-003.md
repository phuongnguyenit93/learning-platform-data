# Identifying Shared Dependencies and Blast Radius Propagation

In **DEVOPS_ALERTING_STRATEGY**, running a service across multiple regions does not automatically mean every component is regionally independent. Regions may still share DNS, an identity provider, KMS, control planes, configuration systems, message brokers, data stores, network backbones, or SaaS providers. When a shared dependency fails, multiple services and multiple regions can degrade nearly simultaneously.

To design reliable alerts, you need to identify **shared dependencies**, understand which failure domain they belong to, map propagation paths to services and users, and place alerts at both the dependency level and the service/region level. The goal is to detect a common root cause without hiding region-specific impact, avoid generating a storm of duplicate pages, and avoid assuming that failover always eliminates risk.

## 1. What is a shared dependency?

A shared dependency is any component or capability used in common by multiple services, workloads, or regions. It can be shared in several ways:

- **Sharing a single instance:** multiple services call the same database, broker, identity endpoint, or cluster.
- **Sharing a control plane:** each region has its own data plane, but management, configuration distribution, credential issuance, or orchestration still depends on a single common control plane.
- **Sharing a provider:** multiple regions call the same SaaS, payment gateway, DNS provider, or external API.
- **Sharing a foundational layer:** regions may separate applications while sharing a network backbone, KMS root, certificate authority, artifact registry, or secrets system.
- **Sharing data or state:** regions share a replicated database, global cache, shared queue, or central data source.

A dependency does not need to reside on the same machine to pose a shared risk. Two regional endpoints may still depend on one control plane or one backend vendor behind the scenes. Conversely, sharing a product name does not imply a shared failure domain if each region has independent instances, credentials, networks, and operations.

### Common examples

| Dependency group | Examples | Services potentially affected |
|---|---|---|
| Identity and access | OIDC provider, LDAP, token introspection, authorization service | Login, API authentication, admin console, background jobs |
| DNS and traffic management | Authoritative DNS, global load balancer, service discovery | Many APIs and applications fail to resolve or route |
| Cryptography and secrets | KMS, HSM, secrets manager, certificate authority | Services unable to decrypt, sign tokens, fetch secrets, or renew certificates |
| Data and messaging | Global database, shared cache, Kafka/Pulsar, schema registry | Multiple read/write flows, event processing, and transactions |
| Platform/control plane | Kubernetes management plane, cloud API, deployment/config service | Provisioning, rollouts, autoscaling, infrastructure changes |
| External provider | Payment gateway, email/SMS, fraud detection, SaaS API | Payments, notifications, risk checks, or integrated workflows |
| Network and connectivity | WAN, transit gateway, private link, firewall policies | Inter-region connectivity and access to external dependencies |

## 2. Distinguishing shared dependencies from regional dependencies

To assess propagation scope, determine whether a dependency is genuinely shared or merely of the same type.

| Model | Characteristics | Primary risk |
|---|---|---|
| Single global dependency | Multiple regions call the same endpoint or backend | One fault can affect multiple regions simultaneously |
| Per-region dependency | Each region has its own instance and data, minimal cross-dependence | Faults usually stay within one region, though redundancy is lost if multiple regions fail |
| Active-active with shared state | Multiple regions serve traffic but write to a global datastore/broker or shared state | Data or dependency faults can propagate broadly and make failover difficult |
| Active-passive | One primary region, another waiting to take over | Faults in shared dependencies or replication can make both unavailable |
| Hybrid | Some dependencies global, some regional, some replicated | Blast radius depends on the specific request path and failover mode |

Do not infer topology from high-level application diagrams. Verify actual endpoints, DNS targets, connection strings, routing policies, credential scopes, replication topologies, and control-plane locations. A database labeled "regional" may still share global storage, KMS, or control planes.

## 3. Drawing dependency maps and failure domains

A dependency map describes which service calls which component, over which path, and who is affected when that component fails. A useful map should show:

- **Caller and callee:** calling service and called dependency.
- **Region/zone:** where callers, dependencies, and standby replicas are located.
- **Dependency type:** synchronous request, asynchronous event, read/write, control plane, or telemetry.
- **Criticality:** whether the dependency sits on a core transaction path and whether fallback is possible.
- **Ownership:** service owning team, dependency owning team, and on-call channels.
- **Failure behavior:** timeout, retry, cache, queue, failover, or fail-closed/fail-open.
- **Shared resources:** which endpoints, quotas, credentials, DNS, KMS, networks, storage, or control planes are shared.

Example of a multi-region system:

```mermaid
flowchart TB
    subgraph R1[Region A]
      A1[Checkout API A]
      I1[Identity client A]
      A1 --> I1
    end
    subgraph R2[Region B]
      A2[Checkout API B]
      I2[Identity client B]
      A2 --> I2
    end
    I1 --> IDP[Shared Identity Provider]
    I2 --> IDP
    A1 --> PAY[Shared Payment Gateway]
    A2 --> PAY
    A1 --> KMS[Global KMS]
    A2 --> KMS
```

In this diagram, the application is deployed in two regions, yet the Identity Provider, Payment Gateway, and KMS remain shared dependencies. If the Identity Provider fails, both regions may fail to authenticate new requests; if the Payment Gateway fails, payment functionality may degrade while other capabilities continue working.

Do not simply write "shared dependency." Record precisely which component is shared, which endpoint, which credentials/quotas, which failure modes, and which services traverse it. Those details determine alert scope and investigation steps.

## 4. Determining propagation scope (blast radius)

Blast radius is the set of services, regions, workloads, or users that may be impacted when a component fails. Assess across multiple dimensions:

1. **Number of callers:** how many services call this dependency?
2. **Geographic scope:** one zone, one region, or multiple regions?
3. **Flow criticality:** does the dependency sit on login, checkout, data writes, or only a secondary feature?
4. **Degree of dependence:** can requests complete when the dependency fails, or are they blocked outright?
5. **Fallback capability:** do caches, queues, degraded modes, or alternatives operate safely?
6. **Sharedness:** do quotas, accounts, credentials, network paths, or control planes share a single point of failure?
7. **Timing:** does impact appear immediately, or only after caches expire, tokens expire, or backlogs fill up?

A dependency may not trigger immediate errors upon disconnection. For example, a service using cached tokens can keep serving for a while; later, new requests needing introspection or token refresh begin failing. Similarly, a broker stopping ingestion may not break APIs immediately, while queue backlogs and message age climb until SLAs are breached.

### Blast radius assessment matrix

| Level | Scope | Example | Suggested response |
|---|---|---|---|
| Narrow | One workload or one zone, with alternatives available | One regional cache replica fails | Alert regional owner, monitor capacity and user SLIs |
| Moderate | One service or multiple workloads in one region | Regional DNS resolver or database replica degrades | Page service/platform team per impact, check failover |
| Broad | Multiple services or multiple regions share a dependency | Global identity provider or KMS unavailable | Joint incident, page dependency owner and affected service owners |
| System-wide | Foundational dependency impacting most traffic or operability | Global network/control plane or account-level quota fails | P1/major incident per impact, multi-team coordination and continuous updates |

Broad scope does not automatically equate to P1. Severity must still be based on actual impact, core functionality, duration, workaround availability, and data risk. However, a shared dependency with a large blast radius requires early alerting due to its high propagation potential.

## 5. Recognizing symptoms of a shared failure

A key signal is multiple callers or multiple regions showing similar symptoms within the same timeframe. For example:

- Login APIs in Region A and Region B show rising token introspection errors simultaneously.
- Multiple services experience TLS handshake failures toward the same endpoint.
- Workloads across regions simultaneously fail to fetch secrets or sign data via KMS.
- Multiple queue consumers hit schema registry or broker errors together.
- Business-unrelated services show increased DNS lookup latency simultaneously.
- Multiple regions receive HTTP 429 from a shared provider together.

Temporal and symptom correlation is an investigation signal, not absolute proof of root cause. A shared deployment, certificate issue, network policy change, or telemetry outage can produce similar patterns.

### Regional or global symptom?

| Observation | Hypothesis to verify |
|---|---|
| One service fails in only one region, other callers normal | Regional instance, network path, DNS resolver, or deployment in that region |
| Multiple services in one region fail together | Shared regional failure domain: network, DNS, ingress, storage, or control plane |
| Same dependency fails across multiple regions, other dependencies healthy | Shared endpoint/provider, credential, quota, policy, or dependency control plane |
| Multiple types of dependencies fail across multiple regions | Shared network backbone, DNS, identity, cloud account, or monitoring pipeline |
| Service SLI degrades while dependency metrics are normal | Application bug, data issue, configuration fault, or an uninstrumented dependency |

Compare signals from independent sources: user-facing synthetic checks, service SLIs, dependency client metrics, server-side health, and provider status where trustworthy.

## 6. Separating dependency faults from caller faults

When multiple services report errors, determine whether the fault lies in the dependency, client integration, or network path. Useful signals:

| Signal | May indicate | What to verify |
|---|---|---|
| Connection timeouts from multiple callers | Dependency not accepting connections or network congestion | Network path, DNS, firewall, endpoint health |
| Widespread TLS/certificate errors | Expired certificate, changed chain or trust store | Certificate, CA bundle, clock, and client configuration |
| HTTP 401/403 from multiple regions | Shared credential, token, permission, or policy | Token expiry, issuer, audience, scope, and permission changes |
| HTTP 429 from provider | Shared quota or rate limit | Account/key quotas, Retry-After, traffic shift |
| HTTP 5xx from dependency | Dependency or its upstream degraded | Server-side metrics, request IDs, provider incident |
| One caller fails, other callers remain healthy | Client config, connection pool, deployment, or caller-specific request pattern | Client version, payload, timeouts, and caller routing |
| DNS lookup failures across regions | Resolver, authoritative DNS, or record/policy | Specific queries, resolver paths, TTLs, and propagation |

Do not rely solely on HTTP status codes. An HTTP 200 can return invalid business results; an HTTP 503 may be emitted by a caller-side proxy rather than the origin dependency. Traces, server logs, and request correlation help distinguish them.

## 7. Accounting for failover and post-failover amplification

Failover can reduce the impact of a regional failure, yet it also increases load on remaining dependencies. Common failure modes include:

- **Traffic shift:** Region A loses service; traffic moves to Region B and pushes B past capacity.
- **Shared dependency overload:** both A and B call a global database/provider; retries and shifted traffic overload that dependency.
- **Quota concentration:** multiple regions share one API key/account; failover exhausts quota rapidly.
- **Replication lag:** the backup region takes traffic while data has not synchronized sufficiently.
- **Control-plane dependency:** the data plane still runs, yet routes, secrets, or policies cannot be updated while the control plane is down.
- **Split-brain/dual-write:** two regions both accept writes when fencing or leader election fails.
- **Recovery surge:** when the dependency recovers, synchronized retries, queue replays, and cache refreshes create a new load spike.

Do not declare failover successful merely because the backup region's health check returns healthy. Verify end-to-end SLIs, capacity, data consistency, queue age, and the capability of shared dependencies.

### Example: traffic shift overloading a shared provider

Suppose two regions share one Payment Gateway with a global quota. Region A experiences network errors and 70% of traffic is shifted to Region B. If Region B retries every failed request, call volume to the Gateway can exceed the quota, causing both regions to be rejected. What began as a Region A incident becomes a global payment outage.

Preventive measures:

- Monitor quotas and request rates at the provider/account level, not just per region.
- Maintain concurrency limits and retry budgets shared or allocated across regions.
- Avoid synchronized retry storms after failover; use backoff/jitter and rate-limit replays.
- Verify capacity in the receiving region before shifting all traffic.
- Provide a degraded mode or pause non-essential features if a core dependency is constrained.
- Alert on sudden shifts in traffic share, error rate, or quota utilization.

## 8. Designing dependency-level signals and alerts

Each critical dependency should have a signal set covering availability, latency, errors, saturation, and correctness:

- **Availability:** can endpoints accept connections and complete check operations?
- **Latency:** what are p50/p95/p99 per operation and region?
- **Errors:** timeouts, resets, 4xx/5xx, auth failures, throttling, and TLS errors.
- **Saturation:** connections, workers, queues, quotas, CPU/memory, and storage.
- **Correctness:** do requests return valid results, is data consistent, and are transactions committed properly?
- **Freshness/lag:** replication lag, message age, cache freshness, or token issuance duration.

Metric labels should have controlled cardinality, typically including `dependency`, `caller_service`, `region`, `environment`, `operation`, and `outcome`. Avoid placing user IDs, request IDs, tokens, or raw URLs in metric labels.

### Example: dependency call error ratio by region

Suppose client instrumentation emits `dependency_requests_total` with labels `dependency`, `caller_service`, `region`, `environment`, and `outcome`:

```promql
sum by (dependency, region) (
  rate(dependency_requests_total{
    environment="production",
    outcome="error"
  }[5m])
)
/
sum by (dependency, region) (
  rate(dependency_requests_total{
    environment="production"
  }[5m])
)
```

This expression shows the error ratio by dependency and region. In production, add a minimum request count condition, handle zero denominators, separate retryable from non-retryable errors, and keep a separate alert for missing telemetry. Metric/label names are illustrative and must match actual instrumentation.

### Example: detecting multiple regions failing on one dependency

You can create a recording rule or dashboard to count how many regions have an error ratio above threshold. Conceptual example:

```promql
count by (dependency) (
  (
    sum by (dependency, region) (
      rate(dependency_requests_total{outcome="error"}[5m])
    )
    /
    sum by (dependency, region) (
      rate(dependency_requests_total[5m])
    )
  ) > 0.10
) >= 2
```

The `>= 2` condition illustrates detecting two or more regions experiencing high error rates simultaneously. Do not use this condition alone as definitive proof that a global dependency is down: require minimum sample counts, verify regions have traffic, exclude no-data, and cross-check with server-side health.

## 9. Combining dependency alerts with service SLIs

Dependency alerts answer "which component is degrading"; service alerts answer "are users impacted." Keep both layers:

| Dependency signal | Service signal | Interpretation |
|---|---|---|
| Dependency failing, service SLI normal | Normal | Likely shielded by cache/fallback; alert dependency owner at appropriate level and monitor headroom |
| Dependency failing, one service SLI bad | One service impacted | Page service owner and dependency owner, link to same incident if evidenced |
| Dependency failing across regions, multiple service SLIs bad | Broad impact | Suspect shared failure; open joint incident and coordinate teams |
| Dependency metrics normal, service SLI bad | One service or flow failing | Investigate application, config, data, or uninstrumented dependencies |
| Dependency telemetry missing, service SLI normal | Dependency state unknown | Alert observability separately; do not conclude dependency is healthy |

Do not inhibit all service alerts simply because a shared dependency alert is firing. Service alerts provide evidence of user impact and reveal differences in severity across regions. To reduce notification volume, group by dependency/incident or inhibit only secondary alerts that are truly duplicate symptoms; retain service-level pages when SLOs are breached.

## 10. Correlation and grouping when multiple regions are affected

When a shared dependency fails, similar alerts may fire from multiple regions and callers. Choose grouping keys that reflect the shared component while preserving dimensions needed for investigation.

Examples:

- Group dependency alerts by `alertname`, `dependency`, and `environment` to create a unified incident.
- Retain `region` in notification payloads or alert lists so responders see which regions are affected.
- Group service impact by `service`, `region`, and `environment` so regional differences in impact are not hidden.
- If regions have separate on-call rotations, route by `region` or corresponding team while linking back to the common incident.

Do not drop `region` everywhere just to reduce page count. If Region B stays healthy while Region A fails, that fact is vital for determining the failure domain and making failover decisions. Conversely, do not create one page per pod/caller when they all reflect a single shared provider outage.

### Example conditional inhibition

If `SharedIdentityProviderUnavailable` is confirmed as the cause of introspection errors across multiple services, duplicate secondary alerts in the same environment and provider can be inhibited:

```yaml
inhibit_rules:
- source_matchers:
  - alertname="SharedIdentityProviderUnavailable"
  target_matchers:
  - alertname="IdentityIntrospectionErrors"
  equal: [environment, provider]
```

This is only an example of source/target relationships. Do not inhibit service-level SLO alerts if they require separate paging to reflect user impact. Alertmanager inhibition only suppresses notifications conditionally; it does not resolve alerts or replace investigating each service.

## 11. Runbook when suspecting a shared dependency failure

A good runbook helps responders determine scope before shifting traffic or failing over:

1. **Confirm symptoms:** which services are failing, which regions, start time, and which SLIs/SLOs are affected?
2. **Compare across regions:** is the same dependency failing in multiple regions? Is any region healthy as a control?
3. **Inspect topology:** which endpoints, DNS, credentials, quotas, and control planes do callers use? Are global components shared?
4. **Inspect the dependency:** availability, latency, error codes, saturation, quotas, provider status, and server-side telemetry.
5. **Check recent changes:** deployments, DNS records, certificate rotations, IAM policies, secrets, firewalls, routing, or quota changes.
6. **Assess blast radius:** list affected services/regions/user flows and services at next risk.
7. **Select mitigation:** rate limiting, reducing retries, circuit breaking, regional failover, fallback mode, or pausing non-essential features per runbook.
8. **Verify safety:** target region capacity, data consistency, replication lag, queue backlog, idempotency, and rollback readiness.
9. **Update the incident:** dependency owner, service owners, IC, affected users, actions taken, and next update time.
10. **Verify recovery:** check end-to-end synthetics, user SLIs in each region, and dependency status before resolving.

Do not shift traffic solely because a dependency alert is firing. If the backup region uses the same dependency, failover may not help and can even increase load. Verify independently before changing routing.

## 12. Example: shared identity provider failing across two regions

Suppose Checkout and Admin APIs in Region A and Region B both call a global Identity Provider for token introspection. Within minutes, introspection requests show rising timeouts and 5xx errors:

| Observation | Region A | Region B | Meaning |
|---|---|---|---|
| Identity request timeouts | Sharp increase | Sharp increase | Likely fault in shared dependency or shared path |
| Checkout 5xx | Rising | Slight increase | Impact differs due to cache and traffic profile |
| Admin API auth failures | Rising | Rising | Another flow also depends on Identity Provider |
| DNS lookup | Normal | Normal | Little evidence of DNS resolver fault |
| Synthetic login | Failing | Failing | Confirms end-to-end impact in both regions |

Response workflow:

- Open a joint incident for the shared Identity Provider and page the dependency owner.
- Page Checkout/Admin service owners based on actual SLIs; note impact levels per region.
- Inspect provider status, server-side errors, credentials, certificates, and quotas.
- Use existing token caches only within valid lifetime and security policies; do not bypass authentication or over-grant permissions.
- Reduce retries and engage circuit breakers if the dependency is overloaded.
- Do not shift all traffic to Region B since B uses the same provider.
- Once the provider recovers, ramp traffic back incrementally and verify login, token refresh, audit logs, and service SLIs in both regions.

This example shows that a single shared dependency can cause varying impacts across services and regions. Alerts should surface both the suspected root cause and each affected user journey.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming multi-region means complete independence | Overlooking shared DNS, KMS, identity, or control planes | Build dependency maps by actual endpoints and failure domains |
| Alerting only by region, without a dependency view | Failing to recognize multiple regions failing on the same provider | Track dependency metrics labeled with caller and region |
| Paging only the dependency, without measuring service impact | Not knowing which features and users are impacted | Combine dependency health with service SLIs/SLOs |
| Inhibiting all service alerts when a dependency fails | Masking regional differences and user impact severity | Preserve service-level pages; inhibit only duplicate secondary symptoms |
| Failing over to a region sharing the same provider | Increases load without escaping the failure domain | Check shared dependencies before shifting traffic |
| Unbounded retries during provider outages | Amplifies traffic and spreads errors | Retry budgets, backoff/jitter, timeouts, and circuit breakers |
| Grouping away `region` | Losing visibility into which regions are healthy or need protection | Keep `region` in payloads or group appropriately |
| Treating missing telemetry as healthy dependency | Losing ability to detect failures | Alert on no-data and run independent checks |
| Missing dependency owner metadata | Incidents bounce between teams | Attach owner, receiver, runbook, and fallback in metadata |

## 14. Checklist for building shared dependency alerts

Before going to production:

- [ ] Dependency map exists showing callers, callees, regions, endpoints, and owners.
- [ ] Global, regional, replicated, and shared control-plane dependencies are distinguished.
- [ ] Failure domains, blast radii, and dependent user flows are identified.
- [ ] Appropriate metrics exist for availability, latency, errors, saturation, and correctness.
- [ ] Metrics distinguish caller, dependency, and region without excessive cardinality.
- [ ] User-facing SLI/SLO alerts exist in each critical region.
- [ ] Logic detects multi-region failures on a dependency without treating correlation as certain root cause.
- [ ] No-data/telemetry alerts and independent synthetic checks exist.
- [ ] Grouping/inhibition reduces duplicate notifications while preserving service impact alerts.
- [ ] Routing targets dependency owners and service owners, with fallbacks and incident commander paths.
- [ ] Runbooks address shared quotas, credentials, DNS, KMS, control planes, and networking.
- [ ] Failover is tested for capacity, consistency, replication lag, and retry amplification.
- [ ] Recovery verification procedures exist per region prior to resolving incidents.

## 15. Testing and rehearsing propagation scope

Conduct in staging or under an approved chaos engineering plan:

1. Slow down a regional dependency endpoint and verify only the affected region alerts if topologies are truly isolated.
2. Fail a shared provider in a test environment and confirm affected callers/regions are identified together.
3. Simulate DNS, certificate, or credential faults to verify correlated symptoms across dependency clients.
4. Test traffic failover and observe capacity, quotas, retry ratios, queues, and SLIs in the receiving region.
5. Disable one telemetry source to verify the system reports no-data rather than assuming the dependency is healthy.
6. Test grouping/inhibition: secondary alerts consolidate properly while user-impact pages still fire.
7. Restore the dependency and verify gradual traffic ramp, safe backlog drainage, and stabilized SLIs across all regions.

Each exercise needs a defined scope, supervisor, stop criteria, and rollback plan. Never inject faults into production providers or shift live traffic without authorization and a recovery plan.

## 16. Measuring shared dependency detection quality

Track the following indicators to improve design:

- **Time to identify shared cause:** time from first symptom to identifying a potentially involved shared dependency.
- **Blast-radius accuracy:** alignment between predicted services/regions and actual post-incident scope.
- **Cross-region detection delay:** time to detect the same dependency failing across multiple regions.
- **Dependency-to-user impact correlation:** ability to link dependency errors with service SLIs and business outcomes.
- **Misrouted/unowned dependency alerts:** count of alerts lacking owners or routed to the wrong team.
- **Failover amplification:** increase in requests, retries, quota usage, and queues after shifting traffic.
- **No-data detection:** time to detect lost dependency telemetry.
- **Duplicate notification rate:** duplicate pages generated for the same shared incident.

If time to identify shared cause is high, add dependency metadata and cross-region comparison dashboards. If predicted blast radius is inaccurate, update topology and owner maps. If failover worsens incidents, review shared quotas, dependency placement, retry policies, and capacity planning.

Identifying shared dependencies lets operations teams see across regional and service boundaries. When dependency maps reflect actual failure domains, alerts combine component health with user impact, and runbooks verify both failover and load amplification, on-call teams can catch propagating incidents early and select safer mitigations.
