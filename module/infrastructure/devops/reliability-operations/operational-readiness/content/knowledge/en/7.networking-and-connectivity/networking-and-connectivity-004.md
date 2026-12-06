# Evaluating Load Balancing, Routing, and Target Health Checks

Before promoting a service to production, the team must verify that traffic reaches the right destinations, is distributed appropriately for system capacity, and avoids targets unable to serve requests. Load balancing and routing directly affect availability, latency, blast radius, and resilience when instances, nodes, or deployment zones fail.

In an Operational Readiness Review (ORR), it is not enough to check that a load balancer exists or that a health check endpoint returns success. You must understand the request path from users to workloads, target selection policies, how target health is determined, removal and restoration timing, behavior when no healthy targets remain, and evidence showing these mechanisms work under failure conditions.

In **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, this topic helps teams evaluate network and connectivity architecture from an operational perspective: who owns each layer, how traffic is routed, whether health checks reflect real serving capability, and whether the on-call team can diagnose, mitigate, and recover when request paths break.

## 1. Distinguishing Load Balancing, Routing, and Health Checks

These three mechanisms work together while solving distinct problems:

- **Load balancing:** distributes requests or connections across a set of targets according to a configured policy to utilize resources, maintain availability, and avoid overloading a single target.
- **Routing:** decides which path a request takes and which service or target it reaches based on address, protocol, hostname, path, headers, version, region, or other policies.
- **Health checks:** collect signals to determine whether a target is eligible to receive traffic. Results typically drive removing targets from or returning them to the serving pool.

For example, an HTTPS request may traverse DNS, CDN, WAF, load balancer, ingress controller, service mesh, and finally a pod. DNS selects the service address; the load balancer selects a node or target; ingress picks a backend by hostname and path; the service mesh may select an endpoint inside the cluster. Health checks at each layer can inspect different aspects.

A target passing a health check does not guarantee it can fulfill business journeys. Conversely, a failing health check endpoint does not automatically prove the entire service is broken. Identify precisely what signal is measured and which decision depends on it.

## 2. Diagramming the Traffic Path Before Evaluating

Start with a real request flow from a user or API caller. At each hop, document component name, protocol, TLS termination point, routing policy, next destination, and operational owner.

Architecture example:

~~~mermaid
flowchart TD
    U["User / API client"] --> D["DNS"]
    D --> E["CDN / WAF / Edge"]
    E --> L["Load balancer"]
    L --> I["Ingress / API gateway"]
    I --> S["Service discovery / mesh"]
    S --> P1["Pod / instance A"]
    S --> P2["Pod / instance B"]
    S --> P3["Pod / instance C"]
    P1 --> DB["Database / dependency"]
    P2 --> DB
    P3 --> DB
    H["Health checker"] -. "Probe" .-> P1
    H -. "Probe" .-> P2
    H -. "Probe" .-> P3
~~~

Actual paths may differ. Some environments use a network load balancer before ingress; some use service mesh sidecars to load balance endpoints; some use DNS-based routing across regions. Never assume all layers exist. Base diagrams on production configuration and confirm both the request path and the health probe path.

For each hop, answer:

1. What component receives traffic and where is it deployed?
2. What information does it use to select targets?
3. How are protocols, ports, TLS, and timeouts configured?
4. Which component executes health checks, from which network, and to which endpoint?
5. If a hop or target fails, is traffic rerouted, retried, rejected, or queued?
6. Which team owns configuration, alerts, and recovery actions?

The diagram must show TLS termination points, network trust boundaries, deployment zones, and critical dependencies. This provides the foundation for spotting misconfigurations in routing, firewalls, security groups, certificates, DNS, or health checks.

## 3. Distinguishing Load Balancing Layers

### 3.1. Layer 4 Load Balancing

Layer 4 load balancing operates primarily at the transport layer, typically using IP addresses, ports, and TCP/UDP protocols. It distributes connections or packet flows without needing to inspect HTTP contents.

Characteristics:

- Can handle TCP/UDP traffic and non-HTTP protocols.
- Typically has low overhead and suits high-volume traffic.
- Target selection policies usually rely on connections, network tuples, or distribution algorithms.
- Cannot route by HTTP path or headers without an additional application layer.
- Requires understanding connection persistence, timeouts, NAT, and behavior toward existing connections when a target is removed.

For instance, a TCP load balancer distributes connections across service instances. When an instance becomes unhealthy, new connections go to remaining healthy targets. Already-open connections may be closed or allowed to continue depending on the product and settings; the team must verify actual behavior.

### 3.2. Layer 7 Load Balancing

Layer 7 load balancing understands application protocols, commonly HTTP/HTTPS. It can select backends by hostname, path, method, headers, cookies, or other request attributes.

Characteristics:

- Can route multiple services through a single entry point.
- Supports TLS termination, header rewrites, redirects, authentication integration, or application-layer policies depending on the product.
- Can observe status codes and HTTP attributes to evaluate targets.
- Requires managing timeouts, request bodies, keep-alive, HTTP/2, WebSockets, and request size limits.
- Misconfigured paths, headers, or rule priorities can send requests to the wrong backend.

Example:

~~~text
api.example.com/orders/*   -> Order API
api.example.com/payments/* -> Payment API
admin.example.com/*        -> Admin API
~~~

When using Layer 7, check rule ordering, default backends, behavior when no rule matches, header forwarding, and client IP preservation. Never let a default route accidentally forward sensitive requests to the wrong service.

### 3.3. DNS-Based and Global Traffic Routing

DNS or global traffic managers can distribute users across regions or locations by latency, geography, weights, region health, or failover policies.

Key considerations:

- DNS resolvers and clients may cache answers per TTL; record updates do not immediately shift all users.
- Global routing health checks may differ from regional load balancer health checks.
- Regional failover requires verifying data, dependencies, capacity, and ability to absorb extra load.
- Geo-routing can be skewed by resolver location or privacy policies and may not accurately reflect user location.
- A network-healthy region may still lack sufficient capacity or required data to serve requests.

Never treat DNS updates as instant failover. Measure the actual time from fault detection until the majority of clients shift to the backup region.

## 4. Choosing Traffic Distribution Policies

Load balancing algorithms affect latency, resource utilization, and isolation of problematic targets. Choose policies matching request and workload traits.

| Policy | How it works | Suitable when | What to check |
|---|---|---|---|
| Round robin | Distributes requests/connections sequentially across targets | Targets are relatively uniform with similar processing times | Varying long/short requests can skew actual load |
| Weighted round robin | Distributes by configured weights | Targets differ in capacity or during proportional rollouts | Weights must reflect capacity and update when scaling |
| Least connections | Prefers targets with fewest active connections | Connections have varying lifetimes | Connection count does not always reflect CPU or actual work |
| Least response time | Prefers targets with lowest measured response times per product logic | Latency varies across targets | Avoid overreacting to brief fluctuations |
| Random | Selects a target randomly | Uniform target pool needing a simple policy | Short-term distribution can be uneven |
| Consistent hashing | Maps keys/clients to relatively stable targets | Locality is needed or minimizing remapping when targets change | Skewed distribution, hot keys, and target disappearance handling |
| Source-IP affinity | Pins a client IP to one target | App requires temporary affinity and client model suits it | NAT can group many users behind one IP; does not replace shared state |

The algorithm is only part of the decision. Review:

- Whether targets share identical specs and capacity.
- Whether requests have uniform processing times or very long-running requests.
- Whether connections are reused long-term.
- Whether sticky sessions or locality are required.
- Whether newly added targets receive full load immediately or warm up first.
- How in-flight connections and requests behave when a target is removed.

If workloads involve long requests, least connections may work better than round robin, though it still may not reflect exact busyness. For stateless apps, generally avoid unnecessary affinity to retain flexible distribution and scaling.

## 5. Routing by Region, Version, and Rollout State

A service may run multiple versions or span multiple regions. Routing must specify which requests go where and how policies change during deployments.

### Version-Based Routing

Common patterns:

- **Blue/green:** two parallel environments exist; shift traffic from old to new after verification.
- **Canary:** send only a small fraction of traffic to the new version, monitor results, then ramp up gradually.
- **Weighted routing:** distribute by weight across multiple backends or versions.
- **Header/cookie routing:** select version by user group, request attribute, or cookie within test scopes.

For each strategy, define who may alter weights, criteria for increasing/decreasing traffic, rollback triggers, and total shift duration. Track both end-to-end metrics and per-version metrics; aggregate numbers can hide errors occurring only in canary.

### Cross-Region Routing

With multiple regions, define:

- Primary and backup regions for each user journey.
- Region selection mechanism: latency, geography, weights, or failover.
- Data replication direction and maximum lag.
- Whether the backup region holds enough capacity for shifted load.
- Whether shared dependencies or providers remain reachable from the backup region.
- Failback conditions to primary and how to prevent oscillation.

A region is not ready merely because a health check endpoint returns success. Confirm data, secrets, certificates, permissions, queues, connectivity, and capacity across the entire journey.

## 6. Health Checks: What to Check and at Which Layer?

Health checks are operational decision signals. Design endpoints and probes to reflect the exact state the orchestrator needs to know.

### 6.1. Liveness

Liveness answers: is the process still running in a way needed to keep operating? If liveness fails repeatedly, the platform may restart the container or process.

Liveness should detect hung processes or inability to make progress. It usually should not depend directly on every external service, because a briefly slow database could trigger cascading restarts across all instances and worsen an outage.

### 6.2. Readiness

Readiness answers: is the instance ready to accept new requests? If readiness fails, the orchestrator or load balancer can stop sending traffic to the instance while the process remains running.

Readiness may evaluate:

- Whether the application finished initialization and loaded required configuration.
- Whether listeners and key routes are ready.
- Whether connections to mandatory dependencies are healthy.
- Whether the instance is not shutting down or draining.
- Whether the workload has sufficient resources or capacity per policy.

Do not include optional dependencies in readiness. If an email service is unavailable while the API can still accept orders and queue emails, marking the entire API unready causes unnecessary downtime.

### 6.3. Startup Probe

Startup probes give slow-starting applications time to boot without premature liveness or readiness failures. In Kubernetes, a startup probe delays liveness and readiness checks until startup succeeds.

Configure thresholds and timeouts long enough to cover reasonable cold starts, yet short enough not to mask instances stuck failing to start.

### 6.4. Load Balancer Health Checks

Load balancer health checks usually decide whether a target receives traffic. Probes can be TCP connect, HTTP GET, HTTPS requests, or product-specific protocols.

A successful TCP check proves only that a TCP connection can open to that port; it does not prove the app is ready for requests. An HTTP 200 on a static endpoint does not prove databases or business workflows work. Match the probe type to the decision the load balancer makes.

### Comparing Health Check Types

| Type | Question | Typical associated action | Risk if poorly designed |
|---|---|---|---|
| Liveness | Is the process still functioning? | Restart process/container | Cascading restarts when external dependencies fail |
| Readiness | Can the instance take new requests? | Add to / remove from endpoint pool | Receiving load prematurely or overly broad removal |
| Startup | Has the application finished booting? | Gate other probes from starting | Waiting too long or evaluating too early |
| Load balancer target health | Should this layer send traffic to the target? | Route or stop routing requests/connections | Probe fails to represent real serving capability |
| Synthetic/end-to-end | Does a real journey succeed? | Alert, investigate, or reroute per policy | Probe generates excessive load or uncontrolled business data |

## 7. Designing Reliable Health Checks

A useful health check must have clear semantics, low cost, predictable response times, and no side effects.

### Endpoints and Response Content

Define clear endpoints, for example:

~~~text
/health/live
/health/ready
/health/startup
~~~

These paths are illustrative conventions. Organizations may use different paths or probe mechanisms. What matters is clearly documenting:

- Status codes for healthy, unready, and failed checks.
- Checked dependencies and whether each is mandatory.
- Timeout duration and call frequency.
- Assurance that sensitive data is never exposed in responses.
- Whether endpoints are protected from public access or abuse.

Health check responses should be concise and omit stack traces, connection strings, sensitive internal hostnames, or secrets. Provide operational details through controlled dashboards or administrative endpoints.

### Timeouts, Intervals, and Thresholds

Key parameters:

- **Interval:** time between probes.
- **Timeout:** maximum wait time for a single probe.
- **Healthy threshold:** consecutive successful probes needed before a target is marked healthy again.
- **Unhealthy threshold:** consecutive failed probes before a target is marked unhealthy.
- **Initial delay/grace period:** wait period before probing begins, if supported by the platform.
- **Deregistration/drain delay:** window allowing in-flight requests or connections to finish as a target leaves the pool.

Overly sensitive thresholds can eject targets on brief GC pauses or network jitter. Overly lax thresholds leave broken targets in the pool too long. Base settings on startup times, normal latency, acceptable failure-detection time, and required failover speed.

Illustrative example: probe every 10 seconds, 2-second timeout, 3 consecutive failures to eject, 2 consecutive successes to restore. This is not a universal default. Account for detection lag, product probe mechanics, and behavior with multiple health checkers.

### Preventing Cascading Effects from Health Checks

- Never run heavy queries or data writes inside every probe.
- Do not let health checks simultaneously open bursts of new connections to dependencies.
- Never restart all instances simply because a shared dependency is down.
- Avoid probing so frequently that small services spend noticeable resources checking themselves.
- Ensure health check endpoints are not blocked by regular user authentication if the load balancer cannot supply those credentials.
- Ensure probes traverse the same network paths and security policies that real traffic uses.

## 8. Ejecting Failed Targets, Recovery, and Draining

When a target is marked unhealthy, systems typically stop sending new requests to it. However, exact behavior for in-flight requests and existing connections must be understood.

### Deregistration and Connection Draining

When scaling down or deploying a new version, remove targets from the pool gracefully:

1. Stop accepting new requests or connections.
2. Mark the instance draining so readiness stops advertising traffic eligibility.
3. Let in-flight requests complete within a bounded timeout.
4. Handle long-lived connections, WebSockets, streaming, or stateful protocols per policy.
5. After the drain period, close remaining connections and terminate the instance.

Shutting down too early resets active requests mid-flight. Draining too long slows rollouts or scale-downs and wastes resources. Timeouts across load balancers, ingresses, application servers, and orchestrators must align.

### Returning Targets to Service

A newly recovered target should not receive full load immediately if it needs cache warm-up, data preloading, or connection pool initialization. Consider slow start or gradual weight increases if supported. Watch error rates and latency as the target re-enters service.

If health checks oscillate near thresholds, targets can repeatedly flap in and out of the pool. Use thresholds, hysteresis, cooldowns, or equivalent policies to avoid flapping. Investigate root causes such as overload, GC, dependency timeouts, or network instability.

## 9. Retries, Timeouts, and Circuit Breakers in the Request Path

Load balancing and routing often interact with retries and timeouts. Inconsistent configs can amplify load and prolong outages.

### Per-Hop Timeouts

A request may pass through client, edge, load balancer, gateway, service mesh, application, and dependencies. Each layer has its own timeout. If an outer layer times out before an inner layer finishes, the client abandons the request while the backend keeps working. If the outer layer waits far longer, users hang and resources remain tied up.

Design timeouts from an end-to-end time budget:

- Determine the maximum wait time acceptable to users or callers.
- Divide the budget across hops and dependencies.
- Ensure deadlines propagate downward or timeouts align cleanly.
- Reserve time for error responses, cleanup, or fallbacks.
- Never hold requests indefinitely when a dependency stalls.

### Controlled Retries

Retries help survive transient errors, yet can multiply load during overload. Ensure:

- Retry only likely transient errors and safely repeatable operations.
- Enforce retry limits, exponential backoff, and jitter.
- Respect the end-to-end deadline.
- Avoid concurrent retries at multiple layers that multiply attempt counts.
- Use idempotency keys or equivalents for state-changing transactions.
- Track retry counts and retry rates to spot failure loops.

### Circuit Breakers and Outlier Detection

Circuit breakers temporarily pause requests to consistently failing dependencies or targets, giving systems room to recover without piling on load. Outlier detection identifies endpoints with abnormal error rates or latency relative to peers.

These controls require clear thresholds, observation windows, open-circuit durations, probing rules, and recovery steps. Never configure them so a brief blip drops all targets, nor leave circuits open permanently without re-testing.

## 10. Network and Configuration Risks to Review

### DNS and Name Resolution

- Do records match intended hostnames, addresses, TTLs, and environments?
- Can resolvers reach required DNS servers?
- How long do record updates take to reach actual clients?
- Are there split-horizon DNS or private zones to verify?
- During region or endpoint failures, how long can caches hold stale DNS failover answers?

### TLS and Certificates

- Does TLS terminate at edge, load balancer, ingress, or application?
- Are hop-to-hop connections encrypted as required?
- Do certificates have valid hostnames, chains, and validity dates?
- Are renewal procedures and expiry alerts in place?
- Do HTTPS health checks validate certificates appropriately?
- During certificate rotation, how do existing and new connections transition?

### Firewalls, Security Groups, and Network Policies

- Are probe sources permitted to reach target ports?
- Do request paths and health check paths share required network policies?
- Do any rules accidentally permit broad access or block legitimate traffic?
- Are network policies applied consistently across replicas and regions?
- Are dedicated administrative paths and rule change audits in place?

### Headers and Client Identity

With proxies or load balancers, headers like `X-Forwarded-For`, `Forwarded`, and `X-Forwarded-Proto` must be handled properly. Trust these headers only from trusted proxies; accepting arbitrary client-supplied headers allows spoofing in logs, rate limits, or IP-based access controls.

### Connection Pools and Connection Limits

Even if a load balancer spreads requests evenly, individual targets can still exhaust database or dependency connections. Check:

- Maximum aggregate connections across all replicas combined.
- Keep-alive and idle timeouts across hops.
- Connection reuse, pool sizes, and pool wait times.
- Behavior when dependencies close or reset connections.
- File descriptor limits, ephemeral ports, and NAT connection tracking.

## 11. Failure Scenarios to Rehearse

A configuration is trustworthy only after testing under representative conditions. Select key scenarios:

| Scenario | Expected behavior | Evidence to collect |
|---|---|---|
| One target returns continuous errors | Target leaves pool within acceptable time; requests shift to healthy targets | Probe timeline, target health transitions, error rate |
| One target responds slowly | Outlier or timeout policy limits impact; does not stall whole pool | Per-target latency, timeouts, and retry counts |
| One target restarts | Readiness blocks early traffic; target rejoins after initialization | Probe status, startup logs, and request distribution |
| Scale-down during long requests | Target drains; active requests finish or close per policy | Active connections, termination logs, and client errors |
| Shared cache or dependency fails | Health checks avoid cascading restarts; fallback or alerts fire | Readiness/liveness, dependency metrics, and alerts |
| One region loses connectivity | Traffic shifts per policy; surviving region holds sufficient capacity and data | DNS/global routing, latency, capacity, and business outcomes |
| Canary exhibits high error rate | Weight stops increasing; rollback triggers per criteria | Per-version metrics, routing weights, and rollback records |
| Health check blocked by firewall | Alerts pinpoint probe/network failure without mistaking for app crash | Probe source, flow logs, firewall rules, and target logs |

Run exercises in controlled environments or under approved plans with clear stop criteria. Never inject faults into production just to test without an approved plan, coordinator, and recovery steps.

## 12. Observability and Alerting for Load Balancing

Operations teams need dashboards showing both traffic distribution and user impact.

| Signal group | Metrics/logs to inspect | Operational question |
|---|---|---|
| Traffic | Request rate, connection count, bytes in/out | Is traffic distributed properly and are there spikes? |
| Target distribution | Requests/connections per target, weights, active target count | Is any target overloaded or receiving zero traffic? |
| Target health | Healthy/unhealthy counts, probe latency, reason codes | Why was a target ejected or kept out? |
| Request quality | 4xx/5xx, timeouts, resets, retries, p50/p95/p99 latency | Are users experiencing errors or slowness? |
| Connections | TLS handshake errors, connection failures, pool waits, idle timeouts | Is the failure network, TLS, or application? |
| Routing | Route matches, backend selection, version/region split | Are requests hitting the right service, version, and region? |
| Resilience | Failover count, drain duration, target recovery time | How fast do failover and recovery occur? |
| Capacity | CPU, memory, queue depth, connection saturation per target | Do targets have headroom for additional load? |

Dashboards should support filtering by region, backend, version, hostname, or route. Service-wide aggregates can mask failures confined to one target group or region.

### Alerts Tied to Action

Example alerts:

- Healthy target count drops below minimum needed for current load.
- Probe failure rate rises or targets flap.
- End-to-end 5xx or timeouts exceed thresholds.
- One target receives skewed traffic or exhibits sustained high latency.
- All targets for a route or region become unhealthy.
- TLS certificates approach expiration or handshake errors rise.
- Connection pools or NAT ports approach limits.
- Failover occurred yet the backup region is nearing capacity limits.

Every alert needs an owner, severity, trigger condition, verification method, runbook, and escalation path. Do not alert on a single failed probe unless evidence or policy demands immediate action.

## 13. Example: Reviewing the Ingress Path of an Ordering Service

Suppose an ordering service runs three replicas in one region behind an HTTPS load balancer and ingress. The load balancer checks each target's readiness endpoint; ingress routes by path to Order API or Payment API.

The team must verify:

1. DNS points to the right production hostname with TTL matching the failover plan.
2. TLS certificates are valid, hostnames match, and renewal alerts exist.
3. The load balancer sends traffic only to registered, healthy targets.
4. Readiness succeeds only after the app loads config and opens required listeners.
5. Payment API failures do not mark Order API unhealthy if Order API can still save pending orders per design.
6. Ingress routes separate paths cleanly and do not accidentally expose admin APIs publicly.
7. When one replica fails, the remaining two handle full load and alerts reflect reduced target count.
8. During new version deploys, old targets drain; in-flight requests are not abruptly severed.
9. If the entire region becomes unavailable, global routing shifts to the backup region per verified policy with appropriate data and capacity.

During an exercise, the team intentionally forces one target to fail readiness. The load balancer stops sending new requests to that target; metrics show healthy target count dropping, while order completion rate stays on target via the remaining two targets. The runbook guides checking logs, probes, resources, and dependencies before replacing the target. Upon recovery, the target must pass the healthy threshold and warm up before taking full load.

If all three targets turn unhealthy because readiness probes a shared database that briefly lost connectivity, re-examine readiness semantics. If the service can still serve safe operations or queue work, ejecting all targets amplifies the outage. Decisions must stem from business requirements and actual behavior, not merely keeping probes "green."

## 14. Documentation and Evidence Required for ORR

The networking and connectivity section of service documentation should include:

| Artifact | Content |
|---|---|
| Traffic flow diagram | Request paths, hops, protocols, ports, TLS termination, and regions |
| Routing inventory | Hostnames, paths, rules, backends, weights, priorities, and owners |
| Load balancing policy | Algorithms, affinity, connection handling, timeouts, and slow start |
| Target inventory | List of targets, regions, ports, capacity, and registration/deregistration methods |
| Health check specification | Endpoints, probe types, intervals, timeouts, thresholds, and checked dependencies |
| Failover plan | Shift criteria, destination region, capacity, data, and failback |
| Network/security rules | Firewalls, security groups, network policies, and probe sources |
| TLS/DNS records | Certificates, expiries, renewals, hostnames, records, and TTLs |
| Observability | Dashboards, alerts, logs, probe results, and per-target/route metrics |
| Runbook | Diagnostics, target ejection, draining, rollback, failover, and recovery |
| Test evidence | Health check, load test, failover, draining, and fault-drill results |
| Ownership | Teams owning load balancers, DNS, ingress, network, application, and on-call rotations |

For each piece of evidence, record environment, config version, test date, verifier, and source links. A standalone dashboard screenshot is insufficient without timestamp, filters, and tested scenario.

## 15. Readiness Checklist

| Question | Acceptable condition |
|---|---|
| Is the production request path clear? | Diagram includes hops, zones, protocols, and owners |
| Do routing and load balancing layers have clear purpose? | Rules, backends, algorithms, weights, and default behaviors are known |
| Do targets have sufficient capacity and balanced distribution? | Load tested, minimum target counts known, single-target loss capacity verified |
| Do health checks reflect the exact state needed for decisions? | Liveness, readiness, startup, and target health have distinct semantics |
| Are timeouts and thresholds appropriate? | Justified by startup time, latency, and error-detection targets |
| Are targets drained safely? | Long requests, keep-alive, and shutdown behavior verified |
| Are retries and timeouts bounded? | No unbounded retries; non-idempotent operations protected |
| Are DNS, TLS, and network policies accurate? | Hostnames, certificates, firewalls, and probe paths confirmed |
| Is regional failover executable? | Data, capacity, runbooks, and test results exist |
| Can routing incidents be diagnosed? | Dashboards by target/route/region and owned alerts exist |
| Can the on-call team respond? | Runbooks, access permissions, and escalation paths exist |

Unmet items must be logged as blockers or tracked risks with owners, mitigations, and deadlines. If healthy targets cannot bear expected load, or if there is no way to detect an entire route becoming unserviceable, load balancing and routing cannot be considered ready.

## 16. Common Mistakes

**Checking only that the load balancer exists.** Verify paths, rules, targets, health checks, timeouts, and failure behaviors.

**Using TCP checks to conclude an app is healthy.** TCP connect proves neither HTTP routes nor business dependencies work. Choose probes matching the decision.

**Making liveness depend on every dependency.** A shared dependency outage can trigger simultaneous restarts across all instances. Separate process survival from request eligibility.

**Using one health endpoint for everything without clear semantics.** Liveness, readiness, startup, and target health govern different actions. Document what fails each probe.

**Ignoring drain duration.** Scale-downs or deploys can sever in-flight requests. Align timeouts across load balancers, gateways, applications, and orchestrators.

**Unbounded retries across multiple layers.** One request can multiply across client, gateway, and service retries. Enforce deadlines, retry caps, backoff, and idempotency.

**Using sticky sessions to hide local state.** Affinity reduces instance switching but does not protect against instance death. Store shared state externally when journeys require it.

**Assuming instant DNS failover.** Resolvers and clients cache records. Measure real failover duration and verify backup regions.

**Failing to test capacity after losing targets or regions.** Remaining capacity can saturate immediately post-failover. Load tests must include partial capacity loss.

**Green health checks while users still fail.** Infrastructure probes may bypass real user paths. Combine target health with synthetic checks and end-to-end SLIs.

## 17. Completion Criteria for Load Balancing and Routing Evaluation

The evaluation can be considered complete when:

- Traffic paths from clients to workloads and critical dependencies are documented.
- Load balancing and routing layers, rules, algorithms, backends, regions, and owners are clear.
- Distribution policies reflect target capacity, request types, and affinity needs.
- Liveness, readiness, startup, and load balancer health checks have defined semantics, timeouts, and thresholds.
- Behavior during target unhealthiness, recovery, draining, scaling, and rolling deployments is verified.
- Timeouts, retries, circuit breakers, and connection handling avoid retry storms or unintended request drops.
- DNS, TLS, firewalls, network policies, and probe paths are confirmed.
- Failover and failback have clear triggers, capacity, data readiness, and runbooks.
- Dashboards, alerts, logs, and metrics per target, route, version, and region support troubleshooting.
- On-call teams hold access permissions, documentation, and capability to execute needed actions.
- Test evidence is archived and residual risks have owners and closure criteria.

Only when the team can explain which layers requests traverse, why targets join or leave pools, how traffic reroutes under failure, and how to confirm users complete their journeys does load balancing and routing have sufficient evidence to pass ORR.
