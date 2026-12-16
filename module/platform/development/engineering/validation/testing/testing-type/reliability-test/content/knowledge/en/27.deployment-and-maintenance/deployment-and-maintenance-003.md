# Readiness, Liveness, and Their Impact on Traffic Routing

## Objectives

In a distributed system, a running process is not necessarily ready to receive requests; nor does an unready instance necessarily need a restart. Readiness and liveness are two health checks with distinct purposes. Readiness indicates whether an instance should receive traffic. Liveness indicates whether a process is healthy enough to continue running or needs to be restarted. Many platforms also provide a startup probe to give applications time to initialize before applying the other two checks.

Misconfigured probes can cause two opposite failure modes. If readiness passes too easily, traffic reaches instances that have not finished initializing or whose dependencies are unready. If readiness is too strict, healthy instances may repeatedly get dropped from the load balancer, reducing capacity and shifting load onto remaining instances. If liveness checks external dependencies, a database outage can cause all application instances to restart simultaneously, creating a restart storm and amplifying the incident.

This lesson belongs to the **Deployment and Maintenance** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It explains the semantics of readiness, liveness, and startup probes; how they affect endpoints, load balancers, rollouts, and traffic routing; how to configure thresholds, timing, and check scope; and verification scenarios in reliability testing. The goal is to ensure traffic is routed only to eligible instances while self-healing mechanisms do not worsen failures.

## 1. Distinguishing Readiness, Liveness, and Startup Probes

The three probe types answer three different questions.

| Probe | Question | When Failing Typically Leads To | Should Not Be Used To |
|---|---|---|---|
| Readiness | Can the instance accept new traffic right now? | Mark instance unready and stop routing traffic to it | Request process restart merely because a dependency temporarily fails |
| Liveness | Is the process alive and able to continue on its own? | Restart container/process per platform policy | Check every dependency or every business transaction |
| Startup | Has the application finished its startup phase? | Defer readiness/liveness until startup probe succeeds | Replace readiness throughout the operational lifecycle |

### Readiness

Readiness reflects the capacity to accept additional work. An instance may be running yet not ready because:
- Required configuration or data has not loaded.
- Mandatory migrations or warm-up have not finished.
- It has not registered in service discovery.
- Worker pools or connection pools are uninitialized.
- It is draining for shutdown or maintenance.
- It has exceeded internal limits and temporarily cannot accept more requests.

When readiness fails, the orchestration platform typically marks the endpoint unready and stops sending new traffic to that instance. Exact behavior depends on the platform, service mesh, ingress, and load balancer; test the actual traffic path rather than assuming every component updates instantaneously.

Readiness failure does not necessarily mean the application is broken. An instance draining before a rollout may intentionally switch to not ready to stop receiving new requests while still completing in-flight requests.

### Liveness

Liveness reflects whether the process is still functioning in an internally recoverable way. For example:
- Event loop is deadlocked.
- Main worker stops making progress.
- Process is wedged and cannot process work.
- Internal watchdog detects an unrecoverable state.

When liveness fails enough consecutive times per configuration, the platform may restart the container or process. Restarts are costly: in-flight requests may break, caches are lost, connections must be re-established, and load shifts to other instances. Therefore, liveness must detect genuinely unrecoverable process states, not transient errors.

### Startup

Startup probes are for applications with long or variable startup times. While the startup probe has not succeeded, the platform can defer running readiness and liveness according to platform semantics. This prevents liveness from judging a process as hung simply because the application needs time to load data or initialize its runtime.

Startup must have a reasonable time limit. If the probe never succeeds, the system must emit a clear startup failure signal rather than keeping the instance in an indeterminate state forever.

## 2. How Does Readiness Impact Traffic Routing?

Readiness typically participates in the traffic orchestration chain:

~~~text
Application starts
       |
       v
Startup probe succeeds
       |
       v
Readiness probe checks
       |
   +---+---+
   |       |
Ready   Not ready
   |       |
   v       v
Endpoint  No new traffic received
published
   |
   v
Service discovery / load balancer / ingress
   |
   v
Requests routed to instance
~~~

When readiness transitions from success to failure:
1. Platform receives the probe result.
2. Endpoint status is updated.
3. Service discovery or endpoint controller propagates the change.
4. Proxy/load balancer updates the backend list.
5. New requests are routed to remaining eligible endpoints.

These steps can have latency. During convergence, some proxies may still hold stale endpoints. Thus, readiness failure does not guarantee all in-flight requests immediately stop. Timeouts, safe retries, graceful handling, and draining are needed to protect in-flight requests.

### Readiness Is Not an Instant Switch

Testing must measure the time from when the application returns a readiness failure until actual traffic stops reaching the instance. Latency may come from:
- Probe interval and timeout.
- Failure threshold.
- Endpoint update cycle.
- Service discovery cache.
- Synchronization time between control plane and data plane.
- Keep-alive connections or proxy connection pools.
- Requests already dispatched before the endpoint was removed.

Do not conclude routing has stopped just because a dashboard shows NotReady. Observe access logs, per-instance request counters, proxy endpoint state, and synthetic requests across the actual traffic path.

## 3. Readiness Does Not Mean Health of Every Dependency

An application may depend on databases, caches, brokers, identity providers, and external services. If readiness checks all dependencies on an "any single dependency failure means not ready" basis, a shared dependency outage can remove all instances from routing.

For example:
- Database becomes temporarily unavailable.
- All instances evaluate readiness against the database.
- All instances fail readiness.
- Load balancer has no backends left to receive traffic.
- New requests are rejected system-wide even though some cache-backed reads or fallback paths could still work.

Distinguish between:
- **Process readiness:** application is initialized and can accept requests.
- **Operation readiness:** a specific operation can be executed.
- **Dependency health:** status of a dependency.
- **Business readiness:** critical business journeys can complete.

A dependency may affect some operations without affecting the whole service. Instead of dropping the entire instance, use circuit breakers, fallbacks, per-route routing, admission control, or controlled errors for the affected operation.

### Choosing Which Dependencies Go Into Readiness

Include a dependency in readiness only when lacking it renders the instance unable to serve any traffic it is allowed to receive. If a dependency is only needed for an optional route, instance-wide readiness may be too broad.

Document:
- Which operations require the dependency.
- Whether a fallback exists.
- Whether the fallback meets SLOs.
- Whether dependency failure is transient or makes the process unrecoverable.
- Whether removing the instance dangerously reduces total system capacity.

Do not use liveness to restart all instances when a shared dependency fails. Restarts do not fix the root cause and can add reconnection load.

## 4. Designing Clear Probe Endpoints

Probe endpoints should have clear semantics, fast responses, safety, and minimal dependencies. Do not use a single endpoint returning "healthy" for everything if you cannot tell precisely what it verifies.

A design may include:

- A liveness endpoint verifying only that the process and processing loop are progressing.
- A readiness endpoint verifying internal conditions to accept new requests.
- A startup endpoint verifying mandatory initialization steps have completed.
- Dedicated dependency diagnostic endpoints for monitoring databases, brokers, or external providers.
- Dedicated synthetic transactions for verifying complete business journeys.

### What Probes Should Avoid

- Heavy queries or large data scans.
- Executing side-effecting transactions every few seconds.
- Calling long dependency chains that can cause cascading load.
- Waiting indefinitely on a lock or thread pool.
- Returning stale cached results without checking freshness.
- Using the same heavy endpoint for both liveness and readiness.
- Exposing secrets or sensitive infrastructure information in responses.

Probes need short timeouts and resource limits. If a probe hangs, the platform may treat it as a failure; if the probe endpoint consumes the entire thread pool, probing itself can make the application unserviceable.

### Response Contract

Specify clearly:
- HTTP status or equivalent result codes.
- Minimal payload if needed.
- Timeout and deadline.
- Representation of degraded, not ready, and unknown states.
- Correlation info for tracing.
- No credentials, tokens, or user data.

Do not rely on a body containing the word "healthy" if the platform only inspects status codes. Response evaluation behavior must match probe configuration.

## 5. Configuring Interval, Timeout, and Failure Threshold

A probe typically has parameters:
- **Period/interval:** time between checks.
- **Timeout:** maximum time to wait for one probe.
- **Failure threshold:** consecutive failures before changing state.
- **Success threshold:** consecutive successes needed to recover state on some platforms.
- **Initial delay/startup budget:** time reserved for initialization.
- **Probe path/port/command:** endpoint or command checked.

These parameters determine sensitivity and reaction speed.

For example, if readiness is checked every 5 seconds, timeout is 2 seconds, and 3 consecutive failures are required, endpoint removal time includes waiting for probe attempts plus routing update delay. You cannot just multiply 5 by 3 and treat it as exact; measure from the actual timeline.

### Balancing Fast Detection and Avoiding Oscillation

- Too short an interval increases probe traffic and sensitivity to brief spikes.
- Too long a timeout can tie up probe requests and threads.
- Too low a failure threshold can drop instances on a transient error.
- Too high a threshold can keep traffic flowing to a broken instance.
- Too low a success threshold can readmit an instance to routing prematurely.

Base thresholds on SLIs, normal latency, variance, and acceptable time to remove/restore endpoints. Test short spikes, prolonged failures, and flaky recovery.

## 6. Startup Probes and Slow-Starting Applications

Applications may need time to:
- Load configuration and secrets.
- Load models or reference data.
- Create connection pools.
- Complete migrations or schema checks.
- Initialize caches.
- Restore consumer offsets.
- Warm up runtime or JIT.
- Register services and complete handshakes.

If liveness starts too early, the process may be repeatedly restarted even while starting normally. Startup probes allocate a time budget for this phase.

### Startup Checks

- Measure cold and warm startup times.
- Identify mandatory steps vs. steps that can finish after accepting traffic.
- Verify the startup probe does not report success before the application can satisfy readiness.
- Verify startup failure when a mandatory step hangs.
- Verify the application is not caught in a restart loop due to too short a startup budget.
- Verify readiness/liveness begin at the proper time after startup.

Do not lengthen startup timeouts to mask an unrecoverable initialization error. If startup does not finish, logs and alerts must clearly distinguish configuration errors, dependency failures, and process deadlocks.

## 7. Faulty Liveness Can Cause Restart Storms

A restart storm occurs when many instances are simultaneously marked failed by liveness and restarted within a short time. It reduces capacity, creates startup, reconnection, and cache warm-up load, and pushes remaining instances into overload.

### Common Causes

- Liveness calls a failing shared dependency.
- Probe timeout is shorter than normal peak-hour latency.
- Liveness endpoint requires a saturated thread pool.
- Garbage collection or stop-the-world pauses cause probe timeouts.
- CPU throttling prevents probes from being scheduled on time.
- All instances share the same probe period and failure condition.
- Restarts lack jitter or occur simultaneously during rollout.

### Expected Behavior

Liveness should fail only when the process truly cannot recover itself. When an external dependency fails while the process remains alive, readiness or circuit breakers can reflect impact appropriately; do not restart all processes just to retry a dependency.

Testing should observe:
- Restart count and reasons.
- Ready instances over time.
- Remaining capacity throughout the incident.
- Reconnect and warm-up load.
- Failed requests due to dropped endpoints.
- Time for the system to return to sufficient capacity.

Where restart is a valid recovery action, apply restart limits, backoff, and alerts to avoid infinite loops.

## 8. Readiness, Graceful Shutdown, and Connection Draining

During rollout or maintenance, an instance must stop accepting new requests before the process exits. A safe shutdown flow typically includes:

1. Mark instance not ready.
2. Wait for routing and load balancer to stop sending new requests.
3. Drain or complete in-flight requests within deadline.
4. Stop pulling new work from queues/consumers.
5. Complete or cancel tasks per policy.
6. Close connections, workers, and resources.
7. Terminate process.

If the process exits immediately when readiness changes, in-flight requests may be reset. If readiness does not switch to not ready, new traffic may keep arriving at the shutting-down instance.

### Connection Draining

Load balancers may maintain open keep-alive or HTTP/2 connections. Even after an endpoint is removed from the backend list, existing connections may keep sending requests depending on policy. Verify:
- Drain duration.
- Behavior for new requests on existing connections.
- Graceful shutdown timeout.
- Streaming or upload requests in flight.
- Workers processing async tasks.
- Behavior when drain deadline expires.

Do not assume readiness failure automatically closes all existing connections. Application and proxy must coordinate graceful shutdown.

## 9. How Readiness Affects Rollouts and Autoscaling

In rolling deployments, readiness determines when a new version is eligible for traffic and when an old version can be replaced.

If readiness passes too easily:
- Traffic shifts to the new version before caches or dependencies are ready.
- Initialization errors appear under live load.
- Many old instances are replaced before new ones have sufficient capacity.

If readiness is too hard to pass:
- Rollout stalls.
- New capacity does not enter service.
- Autoscaler or deployment controller may hold many instances unready.
- Old instances carry load longer than expected.

### Rolling Update Checks

- New version receives no traffic before readiness passes.
- Old version drains only when the new version has sufficient capacity per rollout policy.
- Deployment does not exceed defined unavailable limits.
- One unready instance does not deprive the whole service of endpoints if capacity remains.
- Rollback engages when readiness fails within the timeout.
- Readiness of new instances is not falsely marked healthy via an unrepresentative dependency or stale cache.

### Autoscaling

Readiness and liveness also affect how capacity is observed. A running but unready pod contributes no serving capacity. Autoscalers may need different metrics to make scaling decisions; never assume Running replicas equal traffic-serving replicas.

Track separately:
- Desired replicas.
- Running replicas.
- Ready replicas.
- Published endpoints.
- Actual capacity and request rate.
- Pending/terminating replicas.
- Scale-up delay and readiness delay.

## 10. Partial Recovery and Shared Dependencies

A dependency may recover unevenly across nodes, zones, or operations. An instance-wide readiness probe can mask those differences.

For example:
- Read path works while write path is unready.
- One database replica is healthy while other replicas lag.
- Broker accepts connections while consumer group is still stabilizing.
- Identity provider returns health success while token issuance still fails.
- One region works while another has stale DNS.

Determine which operations the instance serves and whether routing can differentiate operations. If not, readiness must reflect minimum readiness for all traffic the instance might receive.

Do not make readiness overly broad if the system has fallbacks for some functions; nor claim ready when requests routed to the instance are guaranteed to fail.

### Probes and Circuit Breakers

Readiness typically signals instance traffic-acceptance ability; circuit breakers protect specific calls or dependencies. Both can complement each other:
- Circuit breaker opens to stop calling a failing dependency.
- Fallback continues serving some requests.
- Readiness stays successful if the instance can still serve permitted operations.
- If the dependency is mandatory for all operations, readiness may flip not ready.

Check to avoid feedback loops: dependency fails -> readiness fails -> all instances dropped -> traffic concentrates or no backends remain -> probes become even harder to pass. Also avoid mass liveness restarts while circuit breakers are open.

## 11. Designing a Readiness/Liveness Test Matrix

Each test case should specify initial state, fault, probe result, routing behavior, and recovery criteria.

| Scenario | Expected Probe | Routing/Recovery to Verify |
|---|---|---|
| Application starting up | Startup not yet passed; readiness/liveness deferred per design | Receives no premature traffic; no restarts during valid startup |
| Healthy instance | Readiness and liveness succeed | Instance present in endpoint set |
| Internally unready instance | Readiness fails | New traffic stops routing to instance |
| Process deadlock | Liveness fails after threshold | Process restarts per policy; remaining capacity suffices |
| Shared dependency fails | Dependency checks/alerts reflect error | No mass restarts if process remains alive |
| Single operation fails | Readiness matches design scope | Operation handled via breaker/fallback or appropriate routing |
| Probe endpoint hangs | Timeout recorded | Threads not held indefinitely; state changes per threshold |
| Probe returns stale success | Freshness check detects stale data | No misrouting to unready instance |
| Flaky recovery | Alternating success/failure | No excessive flapping |
| Rolling update | New instances Ready only after startup conditions | Traffic shifts gradually, capacity stays above threshold |
| Graceful shutdown | Readiness flips NotReady before stop | In-flight requests drain within deadline |
| Telemetry lost | No-data/unknown distinguished | Loss of observability not treated as healthy |

### Sample Test Case

**ID:** PROBE-ROUTING-01

**Objective:** verify an instance receives traffic only after readiness succeeds and is removed from routing when no longer ready.

**Preconditions:**
- At least two instances in the test environment.
- Access logs and request counters can distinguish each instance.
- Probe interval, timeout, and thresholds are recorded.
- Separate readiness and liveness endpoints exist.
- Load balancer/service discovery endpoint state is observable.

**Execution:**
1. Wait for both instances to pass startup and readiness.
2. Send synthetic requests and confirm traffic distributes across both instances.
3. Cause instance A to lose readiness while keeping the process alive.
4. Record the timestamp of readiness failure and the timestamp of the last request routed to A.
5. Continue sending requests via the load balancer and verify instance B receives traffic.
6. Restore instance A's readiness condition.
7. Measure time until A is re-added to the endpoint set and receives traffic.
8. Gracefully stop instance A and verify drain.
9. Remove faults, verify SLIs and final state.

**Pass Criteria:**
- Unready instance receives no new traffic after the defined convergence time.
- Liveness does not restart the instance solely due to readiness failure.
- Remaining healthy instance is not overloaded beyond thresholds.
- Instance A receives traffic again only after passing readiness per threshold.
- Shutdown drains in-flight requests within deadline.
- No requests or tasks lost outside policy.
- Probe, endpoint, and routing timeline has complete evidence.

## 12. Measuring Orchestration Latency and Impact on SLI/SLO

Probes must not only report accurate states but react fast enough. Measure these milestones:

- T0: condition making the instance unready starts.
- T1: first probe fails.
- T2: probe reaches failure threshold.
- T3: endpoint updated to not ready.
- T4: proxy/load balancer stops routing new requests.
- T5: instance recovers readiness condition.
- T6: probe reaches success threshold.
- T7: endpoint is republished.
- T8: live traffic returns to the instance.

From the timeline, measure:
- Detection delay: T2 - T0.
- Endpoint propagation delay: T3 - T2.
- Traffic drain delay: T4 - T3.
- Recovery detection delay: T6 - T5.
- Re-admission delay: T8 - T7.

Values must be measured on the real system. Probe intervals and thresholds only provide estimates; control plane, proxy, and connection reuse can alter actual timings.

### Impact on SLIs

While an instance is removed:
- Request success ratio must be sustained by remaining capacity.
- p95/p99 latency may rise as traffic concentrates on other instances.
- Queue age may increase if worker capacity drops.
- Error ratio may rise if routing still sends requests to the unready instance.
- Service recovery time may exceed the time probes take to report healthy.

A passing probe does not mean SLOs have recovered. Measure caller-facing SLIs and business journeys throughout endpoint removal, recovery, and traffic re-admission.

### Capacity Headroom

If a service has 4 instances and 1 is dropped, the remaining 3 must have enough capacity for current traffic. Otherwise, readiness may work properly while the overall system still degrades due to lack of headroom. Tests must measure both ready replica counts and saturation on the remaining pool.

## 13. Checking Alerts, Logs, and Operational Evidence

Probe state must be observable as part of reliability signals. Useful alerts may include:
- Prolonged unready instance.
- Startup exceeding budget.
- Abnormal spike in liveness failures or restarts.
- Ready replicas below minimum.
- Slow endpoint propagation.
- Readiness flapping.
- All instances unready simultaneously.
- Probe endpoint timeout or no-data.
- Rollout stalled by readiness.

Logs and metrics should provide:
- Instance/pod ID and version.
- Probe type and outcome.
- Categorized failure reason.
- Timestamp and duration.
- Threshold/interval config version.
- Endpoint membership before/after.
- Request count per instance.
- Restart count and termination reason.
- Caller SLIs in the same window.

Do not log secrets or personal data in probe responses/logs. Avoid noisy logging on every successful probe; use metrics and focus logs on state transitions or persistent failures.

## 14. Pass/Fail Criteria and Stop Conditions

A probe configuration passes when:
- Startup probe allows sufficient initialization time yet still detects startup failures.
- Readiness succeeds only when the instance can handle traffic routed to it.
- Readiness failure removes the endpoint within the defined convergence time.
- Liveness restarts processes only when truly unable to continue.
- Dependency failures do not trigger unintended restart storms.
- Probe timeouts and no-data are handled explicitly.
- Recovery requires enough consecutive successes without flapping.
- Rolling updates preserve minimum capacity.
- Graceful shutdown halts new traffic and drains in-flight requests within deadline.
- Caller SLIs meet targets during endpoint removal/readmission scenarios.

Stop or abort the experiment if:
- Ready instance count drops below safe thresholds.
- Request errors or latency exceed stop conditions.
- Probes impose significant load on dependencies.
- A restart storm emerges.
- Traffic routes to out-of-scope environments.
- Telemetry becomes insufficient to determine endpoint state.
- Rollback or cleanup mechanisms fail.

Stop conditions must be defined beforehand with an owner and explicit actions. Do not keep injecting faults just to reach sample size once the system exceeds safety bounds.

## 15. Common Pitfalls

**Using readiness and liveness as the same check.** An unready instance may only need to stop receiving traffic, not restart.

**Putting every dependency in liveness.** Shared dependency failures can restart all processes simultaneously. Liveness should focus on whether the process can continue running on its own.

**Too-shallow readiness.** Endpoint returns 200 as soon as the port opens even though workers or config are unready. Check conditions genuinely required for traffic.

**Too-broad readiness.** An optional dependency failure drops the entire instance. Scope operations and fallbacks.

**Too-short probe timeouts.** Latency spikes or CPU throttling cause flapping. Choose thresholds based on normal distributions and SLOs.

**Too-heavy probes.** Health checks execute heavy queries or load, degrading dependencies. Use lightweight checks within a budget.

**Treating NotReady as stopping in-flight requests.** Requests on existing connections may still proceed. Use graceful drain and deadlines.

**Treating Running as Ready.** A running process is not necessarily in the endpoint set or able to serve. Track ready replicas separately.

**Ending rollout when only one instance is ready.** The new version may lack capacity. Verify ready count and rollout policy.

**Not measuring propagation time.** Probe dashboards flip state while load balancers update slowly. Measure actual request routing.

**Not distinguishing no-data from success.** Lost collector data can make probes look healthy. Monitor freshness and collection health.

## 16. Readiness, Liveness, and Routing Verification Checklist

- [ ] Readiness, liveness, and startup have distinct purposes and documentation.
- [ ] Probe endpoints verify exact necessary conditions quickly and safely.
- [ ] Readiness does not overly depend on optional dependencies.
- [ ] Liveness does not restart processes just for transient shared dependency errors.
- [ ] Startup budget fits actual initialization times.
- [ ] Interval, timeout, and failure/success thresholds are grounded in SLIs and baselines.
- [ ] Probe no-data, stale results, and timeouts are distinguished.
- [ ] Endpoint membership and traffic routing are observed independently.
- [ ] Time from probe failure to traffic stopping at the instance is measured.
- [ ] Time from recovery to traffic returning to the instance is measured.
- [ ] Connection reuse and in-flight requests are tested during drain.
- [ ] Rolling updates preserve capacity and roll back properly on readiness failure.
- [ ] Autoscaling distinguishes Running, Ready, and actual capacity.
- [ ] Dependency failures do not trigger restart storms or readiness cascades.
- [ ] Graceful shutdown drains requests and tasks within deadline.
- [ ] Caller SLI/SLOs are verified throughout.
- [ ] Alerts, logs, metrics, and timelines are sufficient for traceability.
- [ ] Stop conditions, cleanup, and evidence are linked to an Experiment ID.

Readiness and liveness directly govern when instances enter or leave the traffic path. When probes accurately reflect serving capability, liveness handles only unrecoverable process states, startup has an adequate budget, and routing is verified with real requests, the system can deploy, replace, and recover instances without unnecessary outages or restart storms.
