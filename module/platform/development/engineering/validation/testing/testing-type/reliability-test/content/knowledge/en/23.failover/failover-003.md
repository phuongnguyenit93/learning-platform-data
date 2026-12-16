# Failure Detection and Traffic Switchover Timing

Failover protects a service only when the system accurately recognizes that a component or fault domain has lost serving capability, makes an appropriate transition decision, and directs traffic to a healthy target within an acceptable time. Detection that is too slow prolongs outages; detection that is too sensitive can evict a still-healthy node, cause continuous switching, or unnecessarily reduce capacity. Even after a fault is accurately detected, users may continue sending requests to the old target because health state has not yet propagated to load balancers, DNS caches, service discovery, or open connections.

This lesson belongs to module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, focusing on SLI/SLO, long-running soak testing, fault injection, failover, and post-incident recovery. The emphasis is on separating detection, decision, and traffic-shift milestones; understanding how health checks and failure detectors operate; measuring the time from fault occurrence to user recovery; and designing tests to verify that traffic shifting does not cause data loss, split-brain, or overload of remaining capacity.

## 1. Failover Consists of Multiple Stages

Failover is not a single event. In a distributed system, multiple components participate in detection and redirection. A generalized sequence includes:

1. **Failure occurrence:** the component begins failing or stops fulfilling its function.
2. **Failure observation:** probes, clients, other nodes, or the control plane observe abnormal signals.
3. **Failure confirmation:** the system evaluates signals as reliable enough to classify the target as unhealthy or unavailable.
4. **Failover decision:** the orchestrator decides to evict the failed target, promote a replica, or shift traffic.
5. **Traffic propagation:** the new state is propagated to load balancers, routers, service discovery, DNS, or clients.
6. **Traffic convergence:** new requests actually reach appropriate targets; old connections are drained, closed, or expired per policy.
7. **User-visible recovery:** users can complete functionality according to SLI/SLO criteria.

Stages may overlap or be executed by multiple components. For example, a load balancer marks a backend unhealthy on its own and stops sending new requests without needing a central control plane. For a database primary, the system may need quorum leader election, old-node fencing, and replica promotion before allowing applications to write to the new node.

Therefore, measure each key milestone rather than simply recording "failover took 20 seconds." A single total number does not reveal whether time was spent on detection, decision, configuration propagation, or handling old connections.

## 2. Failure Detection

Failure detection is the process of collecting signals and determining whether a component still meets requirements. In a distributed environment, an unresponsive component may have crashed, or it may simply be slow due to load, packet loss, GC pauses, CPU saturation, or a faulty observation path.

No simple measurement always distinguishes perfectly between a dead node and one merely temporarily unreachable. Consequently, failure detection typically relies on timeouts, consecutive check counts, latency thresholds, quorum, or a combination of signals.

### 2.1. Health Checks and State Types

Systems typically have multiple types of health checks, each answering a different question:

- **Liveness:** is the process alive and able to continue running? If liveness fails, the platform may restart the process.
- **Readiness:** is the instance ready to accept new requests? If readiness fails, the router should stop sending new traffic to that instance.
- **Startup check:** has the application finished initialization and can liveness/readiness checks begin?
- **Synthetic/user-facing probe:** does an external user journey or request complete properly?
- **Dependency health:** do required dependencies meet minimum conditions for the function under consideration?

Do not collapse these states into a single `healthy` boolean. An application may be alive yet unready because it is warming caches. An instance may be ready to serve reads while unable to write because the database primary is failing over. A secondary dependency may fail without warranting removing the entire instance from the load balancer if core functionality still works.

| Check | Purpose | Common action on failure |
|---|---|---|
| Startup | Avoid checking too early before initialization finishes | Wait for startup completion before applying other probes |
| Liveness | Detect wedged processes or inability to make progress | Restart per policy, bounded to avoid restart loops |
| Readiness | Determine whether an instance can take new traffic | Remove instance from endpoint/backend pool |
| Synthetic | Verify functionality from the user perspective | Alert or trigger failover workflow per design |
| Dependency | Determine whether a specific dependency responds | Retry, fallback, circuit breaker, or limit dependent functions |

### 2.2. Overly Shallow and Overly Deep Health Checks

A health endpoint returning only `200 OK` may miss database, queue, or business flow failures. Conversely, if readiness synchronously calls every secondary dependency, an outage in a reporting service can remove all API instances from traffic even while login or lookup flows still work.

Probe design must match its function and the decision being made:

- Liveness probes should check whether the process can continue making progress, avoiding external dependencies that easily trigger cascading restarts.
- Readiness probes should check the minimum conditions for the instance to handle the request types routed to it.
- End-to-end business probes should measure user experience and correctness, not necessarily serve as instance restart signals.
- Dependency health should be classified by criticality, availability of fallbacks, and scope of affected functionality.

If an application has multiple endpoint groups with different dependencies, per-capability readiness or appropriate routing policies may be needed. Do not mark an entire application unhealthy solely because a secondary feature is unavailable.

## 3. Timeouts, Thresholds, and Failure Detector Sensitivity

Timeouts determine how long a check waits before being considered unresponsive. Systems typically require multiple consecutive failures before marking unhealthy to reduce false positives. Common parameters include:

- **Probe interval:** time between checks.
- **Timeout:** maximum wait time for one probe.
- **Failure threshold:** consecutive failures before changing state.
- **Success threshold:** consecutive successes required to mark healthy again.
- **Detection window:** time window over which signals are accumulated or evaluated.
- **Cooldown/stabilization:** stabilization period before allowing a subsequent decision.

Suppose a probe runs every 2 seconds with a 1-second timeout and requires 3 consecutive failures. Detection time is not always simply 3 seconds: it depends on when the fault occurs relative to the next probe, actual timeout behavior, and how the controller handles in-flight checks. If probes run sequentially and each waits for timeout, total time can be significantly longer than parallel or fixed-schedule probes.

Therefore, do not infer detection time solely from configuration. Measure timestamps of fault injection, each probe attempt, state transitions, and corresponding control events.

### 3.1. False Positives and False Negatives

- **False positive:** a component can still serve yet is marked unhealthy. Consequences include mistakenly evicting backends, reducing capacity, adding load to remaining nodes, or triggering unnecessary failovers.
- **False negative:** a component is broken or non-compliant yet remains marked healthy. Traffic continues going to the failed target, prolonging user errors.

Overly sensitive thresholds can turn a brief latency spike into a failover. Overly loose thresholds leave requests timing out repeatedly for extended periods. Choose thresholds based on normal latency distributions, function criticality, remaining capacity resilience, and RTO targets.

### 3.2. Hysteresis and Anti-Flapping

A node oscillating between healthy and unhealthy can cause traffic to shift back and forth continuously. This is called flapping. Hysteresis uses different conditions for transitioning to unhealthy versus returning to healthy—for instance, requiring 3 failed probes to evict a node but 5 successful probes plus a stabilization window before re-admitting traffic.

Measures to reduce flapping:

- Use appropriate failure and success thresholds.
- Enforce a cooldown or stabilization window before rejoining the backend pool.
- Avoid probes that depend on a resource overloaded by the probes themselves.
- Distinguish transient errors from sustained failures across multiple observation windows.
- Record state transition events to investigate nodes repeatedly evicted and re-added.

Hysteresis adds some detection or recovery time. Evaluate the trade-off through testing and SLOs rather than picking thresholds solely to minimize transition counts.

## 4. Failure Detection Signal Sources

### 4.1. Active Health Checks

An active checker sends periodic probes to backends. It may test TCP connect, HTTP endpoints, gRPC health services, or lightweight business operations.

The advantage is continuous signal availability even without user requests. The limitation is that probes may not traverse the same network path, identity, or data as real traffic; test endpoints may stay healthy while actual functionality fails.

### 4.2. Passive Health Checks

Passive health checks infer status from live traffic—such as timeout rates, connection resets, 5xx errors, or latency exceeding thresholds. They reflect actual usage paths but may require sufficient request volume to detect issues. Low-traffic endpoints may lack enough signal for timely evaluation.

### 4.3. Client-Side Failure Detection

Clients may observe timeouts, connection resets, or name resolution failures before the control plane updates backend state. Retries, endpoint caches, or client-side load balancing may keep sending requests to the old address. Inspect retry and discovery policies across clients, especially for long-lived connections.

### 4.4. Quorum and Heartbeats

In leader-based or clustered systems, heartbeats and quorum determine whether a node can still participate in the group. Missing heartbeats do not always mean a node has crashed; it could be a network partition. Leader election needs proper fencing or leases to prevent two nodes from both believing they are primary.

### 4.5. External Signals and Synthetic Monitoring

External probes can detect DNS, gateway, TLS, routing, or user-experience failures missed by internal health checks. Multiple vantage points help distinguish local faults from widespread outages. However, probes and telemetry pipelines themselves can fail; monitor the health of the observability system.

## 5. Failover Decisions and Preconditions Before Traffic Shifting

Detecting a failed backend does not always mean shifting all traffic immediately. The system must decide on an action suited to the component type, role, data, and remaining capacity.

Key questions:

- Is the current target truly unable to serve or merely temporarily slow?
- Are replacement backends ready with sufficient capacity?
- Are data replicas synchronized to an acceptable level?
- Is node promotion or leader election required before shifting traffic?
- Can the old node continue writing; how must fencing or write revocation be applied?
- Is the traffic shift scope an instance, zone, region, or specific capability?
- Should partial traffic be shifted first to verify the new target?
- What conditions allow failback and who owns that decision?

For stateless applications, removing the failed backend from the pool and routing new requests to healthy instances may suffice. For databases or stateful services, failover must handle data ownership, replication lag, quorum, fencing, and consistency before opening writes.

## 6. Traffic Switchover Timing and Routing Mechanisms

Even after the controller decides, traffic does not necessarily switch immediately. The routing mechanism governs how fast new state propagates and how existing requests are handled.

### 6.1. Load Balancers and Backend Pools

A load balancer can actively probe backends and stop routing new requests to unhealthy nodes. Measure:

- Timestamp of the first failed probe.
- Timestamp the backend is marked unhealthy.
- Timestamp the backend is removed from the pool or weights updated.
- Timestamp of the last new request sent to the failed backend.
- Timestamp of the first request successfully handled by the replacement backend.

Some load balancers apply health state only on the next configuration reload. Others retain connection pools or connection reuse to old backends. Testing must determine actual behavior rather than assuming all requests switch targets the moment health checks fail.

### 6.2. DNS Failover and TTL

DNS failover alters name resolution answers so clients connect to new addresses. Convergence time depends on TTL, intermediate resolver caches, application caches, OS/browser caches, and how clients reuse connections.

Low TTLs can shorten cache lifetimes but increase DNS queries and do not guarantee immediate client updates. Clients may retain existing TCP/TLS connections even after DNS records change. Some resolvers enforce minimum TTLs or serve stale answers per their own policies.

When testing DNS failover, measure separately:

- When the record or routing policy is updated.
- When authoritative DNS serves the new answer.
- When resolvers observe the new answer.
- When clients actually resolve the new address.
- When the first request completes via the new target.

Do not equate configured TTL with actual failover time. Test caches and connections on representative clients.

### 6.3. Service Discovery and Service Mesh

Service discovery updates endpoint lists for clients or proxies. Service mesh sidecars can enforce health states, retries, outlier detection, and connection draining. Switchover time depends on endpoint update intervals, config propagation delay, and proxy state.

Test both running proxies and newly started proxies. If the control plane is disrupted, proxies may continue using stale config for a period. Clarify whether the system prioritizes keeping cached endpoints or halting routing when fresh configuration is unavailable.

### 6.4. Orchestrators and Instance Self-Healing

Orchestrators can mark pods/instances unready, restart processes, or schedule replacements. Milestones to separate include detection, restart decision, scheduling time, image pull, startup, readiness, and when the load balancer adds the new instance to the pool.

A running process is not necessarily ready. Accepting traffic before warm-up completes can cause additional errors. Conversely, overly strict readiness keeps instances out of the pool longer than needed.

## 7. Connection Draining and In-Flight Requests

Traffic shifting typically applies to new requests. Open connections, WebSockets, streaming, gRPC, or long-running requests may continue hitting the old backend. When removing a backend from the pool, a drain policy is needed:

- Stop accepting new connections.
- Allow in-flight requests to finish within a grace period.
- Send appropriate shutdown signals to the application.
- Close remaining connections when the deadline expires.
- Ensure clients can reconnect and safely continue operations.

Closing connections too early can cause clients to retry an operation already committed by the server, creating duplicate side effects if idempotency is missing. Draining too long keeps traffic tied to a degraded backend or delays maintenance.

For WebSockets or stateful sessions, define where clients reconnect, where session state is stored, and whether sessions are shared or recovered. Do not assume a load balancer can migrate an established connection to another backend without affecting session state.

## 8. Measuring Detection and Traffic-Shift Milestones

To analyze failover, agree on timestamps and definitions before running tests. One usable model:

- \(t_0\): time the fault starts according to the controller or chosen incident marker.
- \(t_o\): time the first abnormal signal is observed.
- \(t_d\): time the failure detector confirms unhealthy status.
- \(t_a\): time the failover controller makes the decision.
- \(t_p\): time routing changes are applied or begin propagating.
- \(t_s\): time new traffic actually reaches the replacement target.
- \(t_u\): time users successfully complete operations again per SLI criteria.
- \(t_c\): time backlogs and related data converge as required.

Useful intervals:

\[
T_{observation} = t_o - t_0
\]

\[
T_{detection} = t_d - t_0
\]

\[
T_{decision} = t_a - t_d
\]

\[
T_{propagation} = t_s - t_p
\]

\[
T_{traffic\_switch} = t_s - t_0
\]

\[
T_{user\_recovery} = t_u - t_0
\]

Not every system can observe every milestone. Without timestamps for routing updates or actual traffic, do not guess propagation time from decision logs. State which milestones are directly measured, which are estimated, and clock uncertainty.

### 8.1. RTO Is More Than Route Switch Time

RTO is the service recovery time objective as defined by business requirements and continuity plans. For a user flow, recovery time may need to reflect valid operations completing accurately and stably, not merely when traffic was rerouted.

For example, routing switches to the standby region in 8 seconds, but the database replica needs 20 more seconds to open write authority and reconcile state. Users can only create orders successfully after 28 seconds. If RTO is defined by completing the order creation flow, the result must use the 28-second milestone.

RPO relates to the recoverable data point and acceptable data loss. Fast traffic shifting does not prove RPO is met. Reconcile transaction markers, replication lag, and post-switch data.

## 9. Active-Passive and Active-Active

### 9.1. Active-passive

A primary node or region serves traffic; the standby node/region waits to take over. Once failure is confirmed, the system promotes or activates the standby and shifts traffic.

Factors affecting timing:

- Whether standby is cold, warm, or hot.
- Compute provisioning and application startup time.
- Data synchronization, database promotion, and old-primary fencing time.
- DNS, load balancer, or service discovery update time.
- Capacity and warm-up after receiving traffic.

Cold standby saves resources but requires long startup times. Hot standby switches faster but requires continuous data sync, capacity, and write-authority checks.

### 9.2. Active-active

Multiple regions or clusters serve traffic concurrently. When one region fails, traffic redistributes to remaining regions. Switchover time can be shorter since targets are already serving, yet capacity, routing, sessions, consistency, and write conflicts must still be verified.

Risks to evaluate:

- Do remaining regions have enough capacity when absorbing extra traffic?
- Does routing redistribute traffic according to appropriate ratios or weights?
- Does multi-region data have an explicit consistency model?
- Can two regions receive write authority for the same entity and cause conflicts?
- When a region returns, is traffic redistributed back too early?

Active-active is not automatically faster or safer than active-passive. Architecture and data objectives dictate the trade-off.

## 10. Risks in Detection and Traffic Shifting

### 10.1. Shifting Traffic Too Early

A temporarily slow node may be marked unhealthy, shifting traffic onto other nodes. If remaining nodes lack capacity, failures cascade. Test both short and sustained latency spikes to verify hysteresis, thresholds, and anti-flapping behavior.

### 10.2. Shifting Traffic Too Late

If timeouts are too long or too many consecutive failures are required, requests keep hitting the failed node. Measure failed requests between \(t_0\) and \(t_s\), not solely how long the detector takes to report unhealthy.

### 10.3. Post-Switch Thundering Herd

When many clients retry or switch simultaneously to a new backend, traffic can spike abruptly. The replacement node gets overloaded right as it takes over. Verify backoff, jitter, rate limits, connection pools, and capacity headroom.

### 10.4. Split-Brain and Dual Write Authority

In stateful systems, the old node may stay alive and accept requests after the new node is promoted. If both write, data can diverge or lose consistency. Enforce fencing, leases/quorum, or other mechanisms ensuring only one primary holds valid write authority.

### 10.5. Routing Changed While Clients Still Hit the Old Target

DNS caches, keep-alive, connection pools, service discovery caches, and session affinity can keep traffic on the old backend. Testing must include new-connection clients, clients with open connections, and clients with long-lived caches.

### 10.6. Replacement Target Not Ready

A backend may be added to the pool before loading data, caches, keys, certificates, or dependencies. Verify actual readiness, warm-up, and sample business requests before putting the target into full service.

## 11. Designing Failure Detection and Traffic Switchover Tests

Each scenario needs a clear hypothesis, baseline state, injected fault, measurement points, and exit criteria. Start with a single fault before combining multiple faults.

### 11.1. Scenario Matrix

| Scenario | What to verify | Key evidence |
|---|---|---|
| Stop one backend | Health detector and load balancer remove failed backend | Probe timeline, unhealthy timestamp, last request to failed node, first request to replacement |
| Brief latency spike | Thresholds avoid false positives | Probe failure count, backend state, flapping, and traffic shift |
| Sustained latency increase | Detection time and traffic shift meet targets | \(t_0\), \(t_d\), \(t_s\), user-facing error rate |
| Disconnect between node and control plane | How the system separates node failure from control-path loss | Heartbeats, quorum, routing state, and failover decision |
| DNS record change | How long clients and resolvers take to converge | TTL, caches, DNS answers, and actual request destinations |
| Backend with long-lived connections | Proper drain and reconnect | Connection count, active requests, resets, reconnects, and duplicate operations |
| Database primary failure | Replica promotion and single write authority | Quorum, fencing, promotion, replication lag, transaction markers |
| Zone loss | Remaining region capacity and routing | Traffic share, latency, saturation, availability per zone |
| Node recovery | Re-adding node to pool at the right time | Readiness, warm-up, replication catch-up, traffic ramp-up |

### 11.2. Measuring Requests in the Failover Window

Create logical operations with unique IDs and record attempt IDs for each send. Between fault injection and completion of traffic shift, classify:

- Requests completing properly on the old backend before the fault took effect.
- Requests failing due to the failed backend.
- Requests timing out whose operation may have committed.
- Requests retried and completing on the new backend.
- Requests rejected cleanly in a controlled manner.
- Operations remaining pending or unresolved after failover.

Reconcile data to detect lost or duplicate side effects. Do not treat every timeout in the failover window as a final failed transaction.

### 11.3. Confirming Traffic Actually Shifted

Do not rely solely on reading load balancer configuration. Obtain evidence from live requests, such as backend IDs or zone IDs returned in test responses, gateway logs, trace spans, or access logs. For DNS, record resolution answers at the client and actual connection destinations.

One usable criterion: after \(t_s\), no new requests from the test cohort go to the removed backend, except connections draining within the defined grace period. Criteria must align with the system's connection-retention policy.

## 12. Example: Cross-Zone Failover of an Ordering Service

Suppose an ordering service runs active-passive. Zone A serves traffic; zone B holds standby applications and a database replica. A global load balancer shifts traffic when zone A stops responding. An illustrative objective is restoring order creation within 60 seconds without losing confirmed transactions per business-approved RPO.

The team prepares:

- Continuous synthetic probes from multiple vantage points executing the order creation flow with a test tenant.
- Every logical operation carries an idempotency key and transaction marker.
- Dashboards track health probes, backend states, traffic share, database lag, queue depth, and SLIs.
- Clocks are synchronized; every event has a run ID and correlation ID.
- Zone B is verified for sufficient capacity and has a promotion/fencing runbook.

The scenario cuts connectivity to zone A in the test environment. Suppose the observed milestones are:

| Milestone | Relative time | Interpretation |
|---|---:|---|
| Fault starts \(t_0\) | 0 seconds | Zone A connectivity lost per scenario |
| First probe sees error \(t_o\) | 2 seconds | Synthetic probe times out |
| Detector confirms unhealthy \(t_d\) | 8 seconds | Failure threshold reached |
| Controller decides failover \(t_a\) | 10 seconds | Eligible to promote zone B |
| Routing update begins \(t_p\) | 12 seconds | Traffic policy updated |
| New requests reach B \(t_s\) | 19 seconds | Traffic shifted at observation point |
| Order creation succeeds stably \(t_u\) | 27 seconds | User-facing SLI returns to criteria |

The milestones above are illustrative. The results show traffic switching took 19 seconds, while users needed 27 seconds to complete operations stably again. The team continues reconciling transaction markers and replica lag to evaluate RPO. If an order confirmed in zone A is missing in zone B, the test fails correctness even though user recovery time is under 60 seconds.

Next, the team tests zone A returning. Do not re-add zone A to the pool as soon as network connectivity recovers. First verify old-node fencing, data sync, no dual write authority, readiness, and gradual traffic ramp per policy. Failback is measured as a separate event.

## 13. Metrics to Observe

| Group | Metrics | Meaning |
|---|---|---|
| Detection | Probe interval, timeout, failure threshold, detection time | How fast and stably does the system detect faults? |
| Routing | Backend unhealthy time, config propagation, traffic share, destination ID | When do new requests shift to the replacement target? |
| Client | Request success, timeout, retry, connection reset, latency p95/p99 | How long and severely are users impacted? |
| Capacity | CPU, memory, pools, queues, network, saturation | Does the new target have capacity to absorb traffic? |
| Data | Replica lag, transaction markers, duplicate/missing records, quorum | Is post-failover data accurate? |
| Recovery | User recovery time, RTO, RPO, drain time, failback time | Have service and data recovered per targets? |
| Stability | Flapping count, false positives, false negatives, repeated failovers | Is the detection mechanism stable? |

Break down by endpoint, zone, backend, client type, and user group as needed. Do not use high-cardinality labels like request ID or user ID in metrics; use logs/traces for detailed tracing.

## 14. Evaluation and Reporting Procedure

1. **Select flow and objectives:** define functions to protect, SLI/SLO, RTO/RPO, and fault scope.
2. **Describe failover architecture:** active-passive/active-active, detectors, controllers, routing, data replication, and fencing.
3. **Define milestones:** fault start, observation, detection, decision, routing update, traffic switch, and user recovery.
4. **Prepare baseline:** verify dependencies, replicas, quorum, queues, capacity, probes, and data.
5. **Configure instrumentation:** run IDs, timestamps, backend/zone IDs, operation markers, logs, metrics, traces, and probes.
6. **Inject controlled fault:** start with a single fault, recording exact target and start time.
7. **Observe traffic:** measure the last request to the failed target and first request to the replacement target; monitor connection draining.
8. **Reconcile data:** inspect transactions, retries, duplicates, missing records, replication lag, and backlogs.
9. **Recover and fail back:** verify the old node is safe before taking traffic again; measure convergence time separately.
10. **Conclude:** compare against SLO/RTO/RPO, note discrepancies, false detections, limitations, and remediation actions.

General flow:

```mermaid
flowchart TD
    A[Select flow and SLO/RTO/RPO] --> B[Design detector and routing]
    B --> C[Define timeline milestones]
    C --> D[Measure baseline and verify replicas]
    D --> E[Inject fault]
    E --> F[Observe detection and failover decision]
    F --> G[Measure traffic propagation and user recovery]
    G --> H[Reconcile data and backlogs]
    H --> I[Test failback and report]
```

## 15. Common Mistakes

- **Equating green health checks with good user experience:** probe endpoints can be healthy while user transactions fail.
- **Using one probe for every decision:** liveness, readiness, dependencies, and user-facing SLIs have distinct goals.
- **Choosing timeouts without real latency data:** overly tight thresholds cause false positives; overly loose ones delay failover.
- **Failing to prevent flapping:** backends repeatedly leave and rejoin, oscillating routing and capacity.
- **Measuring only up to controller decision:** traffic can keep going to the old target due to propagation, DNS cache, or connection reuse.
- **Treating DNS TTL as convergence time:** clients and resolvers can retain caches or connections longer.
- **Ignoring long-lived connections:** in-flight requests may be reset or continue hitting the failed backend.
- **Promoting a database without fencing the old primary:** risks split-brain and dual writes.
- **Shifting full traffic to an under-provisioned zone:** failover creates a secondary overload.
- **Re-adding a node to the pool as soon as its process runs:** the node may lack synced data or cache warm-up.
- **Testing only availability:** misses lost/duplicate data and RPO breaches.
- **Merging failover and failback:** the two processes have different conditions and risks and must be measured separately.

## 16. Completion Criteria

A failure detection and traffic switchover timing test should conclude only when:

1. Probe types and their roles are clearly defined.
2. Timeouts, thresholds, hysteresis, and unhealthy/healthy transitions are explainable and measurable.
3. Detection, decision, routing propagation, traffic switch, and user recovery milestones are recorded.
4. Real traffic evidence shows new requests go to the appropriate target post-failover.
5. Connection draining, retries, and session reconnects cause no erroneous side effects.
6. The replacement target has sufficient capacity and data meets consistency/RPO requirements.
7. RTO is evaluated against agreed recovery criteria, not merely route-change timing.
8. Failback is executed only after the old node is safe, data is synced, and write authority is controlled.
9. False positives, false negatives, flapping, and telemetry limitations are documented.
10. Run IDs, timestamps, configs, logs/metrics/traces, transaction markers, and remediation actions are retained for review.

Failure detection and traffic shifting are two consecutive yet distinct parts of failover. By separately measuring when abnormal signals appear, when the detector confirms, when the controller decides, when routing converges, and when users complete operations stably again, the team can pinpoint exactly where latency resides. Combining live traffic evidence with capacity, consistency, and RTO/RPO proves that failover restored business functionality rather than merely flipping infrastructure state.