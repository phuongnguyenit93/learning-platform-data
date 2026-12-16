# Verifying That a Recovered Process Actually Serves Correctly

A process restarting successfully does not prove the service has recovered. A process may open a port without connecting to the database, readiness may flip to true too early, the load balancer may still route to old instances, connection pools may hold broken sockets, or workers may be running without processing messages. Even a health check returning HTTP 200 does not prove business transactions finish accurately and data is neither lost nor duplicated.

Reliability testing must verify that post-restart processes genuinely serve the functions users and dependent systems require. Verification must travel the real access path, execute representative requests or operations, inspect business results, observe dependencies, and confirm SLIs return to target. Distinguish process alive, startup complete, ready to receive traffic, serving correctly, and steady state.

This lesson guides designing post-restart recovery criteria: identifying capabilities to restore, checking readiness and routing, restoring dependency connections, handling in-flight queues and transactions, verifying data, running smoke/synthetic requests, measuring SLIs, and collecting evidence. The objective is to avoid declaring recovery based solely on process status or internal probes.

## 1. What Genuine Recovery Means

Genuine recovery is the state in which a service performs its committed functions accurately, along the path callers actually use, with valid data and quality within limits. Depending on the service, this may cover reads, writes, asynchronous processing, authentication, state updates, and returning reconcilable results.

A verification procedure should answer:

- Has the new process started and finished initialization?
- Is the instance permitted to receive traffic?
- Have routers or load balancers updated endpoints?
- Do real requests reach the right instance and traverse required dependencies?
- Do dependencies return correct answers, not just fast ones?
- Do operations commit and allow reading back results?
- Do queues/workers resume processing waiting work?
- Are there any duplicate side effects or transactions in unknown states?
- Do SLIs meet targets across a verification window?

Not every system needs every capability before receiving traffic. Runbooks and test plans must explicitly define critical capabilities, permitted degraded capabilities, and background work that can recover later.

## 2. Distinguishing Process Alive, Ready, and Serving Correctly

These states answer different questions:

| State | Meaning | Appropriate Evidence |
|---|---|---|
| Process alive | Process has not exited or completely hung | Process status, runtime heartbeat |
| Startup complete | Mandatory initialization steps finished | Startup events and initialization checks |
| Ready | Instance qualifies to receive a defined traffic class | Readiness results and endpoint registration |
| Serving correctly | Representative requests traverse the real path and produce accurate outcomes | End-to-end operations, assertions, and data checks |
| Steady state | Service maintains stable quality under representative workload | SLIs, queues, dependencies, and resource metrics over a window |

A process can be alive yet unready. An instance can be ready yet requests still fail due to routing or dependencies. A single request can succeed while queues keep growing or p99 latency breaches SLO. Measure each state separately and never substitute one state for another.

## 3. Identifying Capabilities Requiring Recovery

Before restarting or injecting faults, list the capabilities to verify:

- Reading primary data.
- Writing or updating data.
- Authentication and authorization.
- Creating or querying operations.
- Sending and receiving messages.
- Processing background jobs.
- Reaching critical dependencies.
- Serving critical routes and degraded routes.
- Reconciling post-operation state.

For each capability, define:

1. Representative caller or access path.
2. Valid inputs and fixture data.
3. Expected outcomes.
4. Mandatory dependencies.
5. Permitted side effects.
6. How to verify data after the operation.
7. Associated SLIs or deadlines.

Do not pick a generic health endpoint to represent all capabilities if that endpoint neither exercises nor validates critical dependencies.

## 4. Stages of Post-Restart Recovery

A recovery progression can be split into:

| Stage | Objective | Verification Condition |
|---|---|---|
| Process start | Runtime and process running | Valid process ID/container state |
| Initialization | Config, secrets loaded and clients created | Zero remaining mandatory initialization errors |
| Dependency recovery | Connect dependencies and pools | Connections, auth, queries, or pings pass |
| Registration | Register endpoints and consumers | Service discovery/control plane updated |
| Readiness | Permit receiving traffic | Per-capability readiness passes |
| Functional smoke | Execute representative requests | Correct responses and side effects |
| Backlog recovery | Resume pending work | Completion, age, and retries within limits |
| Steady state | Serve target workload stably | SLIs and resource gates pass consecutively |

Stages may overlap, yet dependency ordering must remain clear. For instance, do not run functional write tests before the database pool is ready; do not mark workers recovered before consumers receive partitions.

~~~mermaid
flowchart TD
    A[Process starts] --> B[Initialization complete]
    B --> C[Dependencies connected]
    C --> D[Endpoint and worker registration]
    D --> E[Readiness gate]
    E --> F[End-to-end smoke operations]
    F --> G[Data and queue reconciliation]
    G --> H[Steady-state verification]
    H --> I[Recovery confirmed]
    F -->|Fail| J[Keep instance out of traffic]
    G -->|Fail| K[Reconcile or escalate]
~~~

## 5. Designing Startup, Readiness, and Liveness Probes

Probes need distinct semantics:

- Startup probe confirms the process completed initialization within time limits.
- Readiness probe confirms the instance can receive the class of traffic routed to it.
- Liveness probe confirms the process remains active and capable of continuing execution.

Never lump all dependencies into liveness. If the database temporarily fails and liveness fails on every instance, the orchestrator may restart them repeatedly and hit the database with extra startup load. If a dependency is mandatory for one capability, readiness can reflect that specific capability is unready.

### 5.1. Readiness Should Not Check Only an Open Port

An open port only shows the process is listening. Readiness may need to verify loaded configs, reachable critical dependencies, schema compatibility, pool capacity to issue connections, and finished worker assignments.

Avoid running heavy queries or hitting every dependency on high-frequency probe ticks. Probes themselves can generate load. Use internal state maintained by health monitors or lightweight checks with short timeouts.

### 5.2. Capability-Based Readiness

If a service exposes multiple routes with differing dependency requirements, a single ready flag may be too coarse. Capabilities can be represented as:

| Capability | Dependency | State |
|---|---|---|
| Read catalog | Cache or catalog database | Ready |
| Create order | Inventory and order database | Not ready |
| View order status | Order database | Ready |
| Send notification | Notification provider | Degraded |

Gateways or routers may rely on capability states only if the routing platform supports them and the contract is tested. Never assume a load balancer understands granular states if it consumes only a single readiness boolean.

### 5.3. Stable Readiness, Avoiding Flapping

Probes can oscillate while a dependency recovers. Use hold thresholds, hysteresis, or consecutive success/failure counts to keep instances from flapping in and out of endpoint pools. Thresholds must align with SLOs and recovery speed without delaying eviction of genuinely failing instances.

## 6. Verifying Routing and Endpoint Registration

After restart, service discovery, DNS, ingress, or load balancers may still hold stale endpoints. A new instance may be locally ready while callers keep hitting old addresses.

Check:

- Is the new endpoint registered with the right service identity?
- Have old endpoints been removed or expired past TTL?
- Does control-plane health state match process state?
- Are caller-side DNS caches and connection pools holding stale addresses?
- Does the load balancer actually send traffic to the new instance?
- Are any requests routed to unready instances?
- Does routing distribute across zones/regions and obey policies?

### 6.1. Testing From Multiple Call Points

Issue requests along the same network path as real callers, not merely `curl localhost` inside the container. Test from gateways, calling services, and synthetic clients across zones. A working internal endpoint does not prove public or inter-service paths work.

### 6.2. Checking Old Endpoints

After a rolling restart, old endpoints may linger in caches or pools. Verify requests to drained endpoints are rejected/closed as planned and callers reconnect to new endpoints.

### 6.3. DNS and Connection Reuse

DNS records may update while keep-alive connections still reuse old sockets. Testing should cover client reconnects, DNS refresh, and connection max-lifetime expiry. Never declare routing recovered solely because a DNS lookup returns the new address.

## 7. Restoring Connection Pools and Dependency Clients

Process restarts create fresh clients, yet some dependencies or sidecars hold separate state. During recovery, verify:

- Can connection pools open connections and authenticate?
- Do pools hold stale connections or half-open sockets?
- Have DNS, TLS certificates, and tokens refreshed?
- Does the database accept the combined connection count from new instances?
- Are client timeouts and retries appropriate?
- Do circuit breakers exit open state per policy?
- Are connection leaks or blocked threads from prior runs gone?

### 7.1. Testing Real Queries

A successful TCP connect does not prove the database serves properly. Run a lightweight query through the exact client pool used by live requests, then execute a reconcilable test operation.

### 7.2. Token and Credential Refresh

A process may start with expired tokens, stale secret caches, or invalid certificates. Verify credential validity, permissions, and refresh behavior. Never log raw secrets; record versions or key IDs.

### 7.3. Degraded Dependencies

If optional dependencies have not recovered, verify the service operates within its degraded contract. For example, notifications can be queued for later delivery while order creation completes.

## 8. Caches and Ephemeral State After Restart

Restarts can wipe local caches, in-memory sessions, deduplication state, or worker checkpoints. Classify:

- Caches reconstructible from sources.
- Ephemeral state recoverable from durable stores.
- State that must never be lost because it enforces invariants.
- State that may be lost provided callers are notified or re-authenticated.

Verify cache warm-up is bounded, uses valid source versions, and creates no stampede. For idempotency, reservations, or workflow state, verify durable records persist across restarts.

If a cache holds stale copies relative to the source, do not mark sensitive capabilities ready simply because the cache is populated. Enforce corresponding freshness or consistency gates.

## 9. Recovering Workers and Queue Consumers

A worker process may come back alive without actually processing work. Consumer groups may be rebalancing, partitions unassigned, offsets unrestored, or messages stuck in-flight.

Verify:

- Has the consumer joined the right group?
- Have partition assignments stabilized?
- Are offsets/checkpoints valid?
- Are pre-restart in-flight messages acked, retried, or redelivered properly?
- Are handlers idempotent under message redelivery?
- Do retry queues and dead-letter queues function?
- Does completion rate exceed ingress when draining backlogs?
- Is oldest message age dropping within limits?

### 9.1. Do Not Watch Consumer Count Alone

Consumer count > 0 does not prove messages are processed. A worker may be wedged on a dependency or hold partitions without committing offsets. Use uniquely identified test messages, verify side effects, and monitor completions.

### 9.2. Testing Redelivery

Place a message in processing, then restart the process at a reproducible point. After restart, verify the message redelivers or resumes per broker semantics without duplicating side effects outside contract.

## 10. In-Flight Transactions and Requests

Restarts can happen after requests reach the service before callers receive responses. Never infer transaction failure solely from a client timeout or old process exit.

Verify:

- Did the transaction commit, roll back, or land in an unknown state?
- Do caller retries with the same idempotency key receive the same result?
- Were zero side effects executed twice?
- Do outboxes/events emit once per semantics?
- Can operation status be queried after restart?
- Are pending reconciliation transactions processed?

### 10.1. Request Lifecycle

A request may span receiving, validating, database writing, event publishing, and responding. Restarting between steps creates diverse partial states. Tests should inject restarts at boundaries and confirm transactions/outboxes protect correctness.

### 10.2. Unknown Outcomes

If responses are lost after commit, operation status must be queryable. Never tell callers an operation failed simply because the response vanished; nor create a brand-new operation before looking up prior outcomes.

## 11. Smoke Tests and Synthetic Transactions

Post-restart smoke tests must validate representative functionality along real access paths. A good smoke test includes:

- Unique inputs per run.
- Appropriate permissions and tenant scope.
- Assertions on responses.
- Verification of side effects or read-after-write.
- Cleanup or isolated retention for test data.
- Clear timeouts.
- Correlation IDs and experiment IDs.

Example flow:

1. Send a request creating a test record.
2. Receive the operation ID.
3. Query status via the read endpoint.
4. Verify the record carries expected version and content.
5. Check that events/messages emitted the expected number of times.
6. Clean up fixtures if policy allows.

Never rely on a GET health check as a synthetic transaction if the goal is proving write paths, database commits, or queue processing.

### 11.1. Smoke Tests Must Not Create Heavy Load

Post-restart dependencies may have limited headroom. Use small operation volumes with dedicated quotas and isolated data. Smoke tests confirm functionality, not start a fresh load test.

### 11.2. Distinguishing Smoke Tests and Soaks

Smoke tests confirm core capabilities function. Soak or steady-state tests sustain workload long enough to expose queue growth, memory drift, retry accumulation, and resource leaks. Passing a smoke test does not replace steady-state verification.

## 12. Checking SLIs and Service Quality

After restart, measure:

- Success rate per route/capability.
- Error and timeout rates.
- p50/p95/p99 latencies.
- Offered, accepted, and completed request rates.
- Retry attempts per logical operation.
- Connection pool wait and dependency latency.
- Queue depth, oldest age, and completion rate.
- CPU, memory, GC, disk, and network.
- Replication lag and pending transactions.

Compare against baselines at equivalent workload. If post-restart traffic is significantly lower, clean latencies do not prove the system handles target load.

### 12.1. Setting Recovery Gates Before Execution

Predefine gates:

- Error rate below threshold.
- Latency percentiles within SLO.
- Throughput reaching target levels.
- Queues not accumulating and oldest age within bounds.
- Dependencies and pools stable.
- Data integrity passing.
- Telemetry fresh with sufficient sample size.

Require conditions to hold across multiple consecutive windows. One good sample or one successful request is insufficient.

### 12.2. Tracking Error Budgets

Restarts can cause brief yet significant error windows. Calculate error budget burn against defined SLIs. Do not report only when the service first returns 200; report the full window during which SLIs were degraded.

## 13. Partial Recovery and Graceful Degradation

A distributed system can recover capability by capability. For example, reading catalogs recovers first, creating orders depends on another database so stays unready, and notifications are degraded yet queueable.

State classification:

| State | Meaning | Behavior |
|---|---|---|
| Healthy | Target capabilities satisfy SLIs | Serve fully |
| Partially recovered | Subset of capabilities works | Route only ready capabilities |
| Degraded | Optional features or auxiliary dependencies failing | Serve per degraded contract |
| Unavailable | Critical path cannot serve accurately | Reject unsafe operations |
| Recovery unknown | Missing evidence or indeterminate transactions | Keep constrained, investigate, and reconcile |

Never advertise the whole service healthy when only one route works. If the platform supports only a single overall readiness signal, choose criteria protecting the critical path and expose per-capability degraded states via telemetry or status endpoints.

## 14. Testing Restart Loops and Crash Recovery

Restart loops can worsen incidents:

- Process crashes due to config or dependency errors.
- Orchestrator restarts it.
- Startup bursts grow.
- Probes fail before initialization finishes.
- Process crashes or gets restarted again.

Track restart counts, exit reasons, startup durations, probe failures, and dependency errors. Orchestrator backoff lowers restart frequency without fixing root causes. Runbooks must define when to pause rollouts, keep instances out of traffic, or escalate for intervention.

### 14.1. Intentional Restarts

In tests, restart processes at targeted points: after receiving requests, before commits, after commits before responses, mid-consumer processing, or while pools hold connections. Every point needs explicit expectations for retries, replays, and data states.

### 14.2. Single-Instance vs. Cluster-Wide Restarts

Single-instance restarts verify node replacement. Cluster-wide restarts test cold starts and startup storms. Both tests have different blast radii and criteria; run each in appropriate environments.

## 15. Designing Post-Restart End-to-End Tests

A scenario should specify:

1. Baseline and workload.
2. Process state prior to restart.
3. Restart or crash injection point.
4. Caller behavior and retry policy.
5. Expected transaction/queue states.
6. Readiness and routing criteria.
7. Post-restart synthetic operations.
8. Reconciliation.
9. Steady-state window.
10. Stop conditions and evidence.

| Scenario | Restart Point | What to Verify |
|---|---|---|
| Restart before traffic admission | After process start | Readiness does not turn true prematurely |
| Restart during request processing | Before commit | Retries create no corrupt side effects |
| Restart after commit before response | After commit | Idempotency returns stored results |
| Restart during consumer processing | Before ack/offset commit | Safe redelivery |
| Restart with cold cache | After process start | Bounded warm-up and proper data freshness |
| Restart with slow dependency | During reconnect | No restart loops or retry storms |
| Restart after config rotation | Refreshing secrets/certs | New clients use valid credentials |
| Restart after failover | After primary switch | Pools and routing target the right dependency |
| Cluster-wide restart | Multiple instances lost together | Startup load remains bounded |

## 16. Example: Verifying an API After Process Restart

Suppose the order API restarts after a node failure. The load balancer may briefly keep stale endpoints; the database primary failed over; local caches were lost.

Verification flow:

1. Confirm the new process runs the expected build and config.
2. Verify the database client builds pools and passes check queries.
3. Confirm new endpoints register and old endpoints drain.
4. Call the read-order API through the gateway.
5. Submit a test create-order with a unique idempotency key.
6. Read the order back by operation ID.
7. Verify reservations and events were not duplicated.
8. Check that queue consumers process events and oldest age drops.
9. Sustain target workload across a steady-state window.

Declare full recovery only when gateway, database, queues, and data all pass. If reads work while the write path remains unready, report partial recovery.

## 17. Example: Verifying a Worker After Restart

A worker processes asynchronous payment jobs. The process restarts while a message is in flight.

Steps:

1. Send a message with distinct message ID and operation ID.
2. Wait for the worker to pick up the message and begin processing.
3. Restart the worker at a defined point prior to ack.
4. Observe broker redelivery or resume mechanics.
5. Inspect the operation store and provider transactions.
6. Verify exactly one logical side effect.
7. Check offsets/acks and queue age.
8. Continue workload to verify steady completion rates.

A live worker process or connected consumer does not prove jobs processed. Inspect side effects, operation state, and message acknowledgements.

## 18. Observability and Recovery Evidence

Every restart/recovery run should carry an experiment ID, restart event ID, and correlation ID. Collect:

- Process start/stop timestamps and exit reasons.
- Build, image digest, and config versions.
- Startup, readiness, and liveness transitions.
- Endpoint registrations and routing updates.
- Dependency connect/auth/query results.
- Connection pool active, idle, wait, and error counts.
- Cache warm-up, hit/miss, and source versions.
- Queue assignments, lag, in-flight, retries, and completions.
- Request success/error/timeout and latency percentiles.
- Operation IDs, transaction states, and reconciliation.
- Resource metrics and telemetry freshness.

Never log secrets, tokens, or sensitive payloads. Use IDs, versions, timestamps, and sanitized outputs.

### 18.1. Multi-Layer Evidence

| Layer | Evidence |
|---|---|
| Process | Startup events, runtime health, restart count |
| Control plane | Ready endpoints, route tables, registrations |
| Network | Requests reaching new instances, no routing to old instances |
| Application | Synthetic transactions and response assertions |
| Data | Read-after-write, versions, invariants, and transaction states |
| Async | Messages processed, offsets/acks, backlog drain |
| SLI | Success rate, latency, error budgets, and steady-state windows |

A single evidence source can be incomplete or misleading. Cross-check layers to prove real requests take the right path and produce accurate final results.

## 19. Measuring Recovery Time

Define milestones before running:

| Milestone | Meaning |
|---|---|
| T_restart | Process restart begins |
| T_startup | New process finishes startup |
| T_ready | Instance marked ready |
| T_routed | Traffic genuinely routed to new instance |
| T_first_success | First successful request |
| T_functional | Synthetic operations complete accurately |
| T_data | Data and side effects reconciled |
| T_backlog | Backlogs within limits |
| T_steady | SLIs and resources stable across window |

Multiple durations can be reported:

\[
T_{\text{ready}} = T_{\text{ready}} - T_{\text{restart}}
\]

\[
T_{\text{functional recovery}} = T_{\text{functional}} - T_{\text{restart}}
\]

\[
T_{\text{full recovery}} = T_{\text{steady}} - T_{\text{restart}}
\]

Never treat T_first_success as full recovery time. When services expose multiple capabilities, report recovery times per capability and explicitly specify which milestone defines the RTO target.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating running process as recovered | Real requests may still fail | Verify end-to-end |
| Probes checking only open port | Instances admit traffic prematurely | Capability-based readiness |
| Liveness depending on all dependencies | Restart loops on transient backend errors | Separate process health from dependency readiness |
| Calling only localhost | Misses routing and DNS issues | Test over real caller path |
| Running only GET health checks | Leaves writes, transactions, and queues untested | Synthetic operations with assertions |
| Watching consumer count only | Workers may fail to process messages | Verify messages and side effects |
| Ignoring in-flight requests | Duplicates or unknown transactions | Idempotency and reconciliation |
| Measuring only first success | Misses backlogs and degraded SLIs | Measure functional recovery and steady state |
| Ignoring stale connections | Callers keep hitting old endpoints | Verify DNS, keep-alive, and draining |
| Not checking data versions | Stale caches/replicas treated as fresh | Version and freshness gates |
| Heavy-load smoke tests | Overloads recovering dependencies | Cap synthetic traffic |
| Losing telemetry across restarts | Breaks required timeline | Independent collectors and event correlation |

## 21. Pre-Conclusion Checklist

- [ ] Capabilities requiring recovery are explicitly defined.
- [ ] Process alive, startup complete, ready, serving, and steady state are distinguished.
- [ ] Startup/readiness/liveness have appropriate semantics.
- [ ] New endpoints registered and routing genuinely directs traffic to right instances.
- [ ] Old endpoints and stale connections handled.
- [ ] Dependency clients, pools, tokens, and certificates operate properly.
- [ ] Caches and ephemeral state restored per freshness/consistency policies.
- [ ] Workers/consumers receive partitions and process messages accurately.
- [ ] In-flight requests and unknown transactions reconciled.
- [ ] Synthetic read/write operations traverse real caller paths with assertions.
- [ ] No duplicate side effects; data upholds invariants.
- [ ] SLIs pass under representative load across a verification window.
- [ ] Queues, retries, and resources show no upward accumulation trend.
- [ ] RTO calculated against functional recovery or defined milestones.
- [ ] Evidence across process, control plane, network, application, data, and SLIs correlated.

Process recovery is just one step toward service recovery. To prove a service genuinely serves correctly, trace from startup and readiness through routing, dependencies, business requests, data, queues, and SLIs. One early successful request or a green probe is not enough while transactions remain unknown, workers stall on messages, or backlogs keep rising. Defining capabilities, recovery gates, and evidence upfront allows teams to measure recovery times accurately, spot partial recoveries, and declare completion only after functionality and data are verified along real access paths.
