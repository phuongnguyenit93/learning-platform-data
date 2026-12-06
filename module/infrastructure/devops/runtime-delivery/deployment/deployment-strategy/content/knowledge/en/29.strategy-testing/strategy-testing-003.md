# Running Load Tests to Verify Capacity During Instance Reduction or Replacement

> **Chapter:** Strategy Testing  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary across downtime, resources, and risk; practicing traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or the cloud.

A service may handle normal load when all instances are active yet degrade immediately once a group of instances is drained for deployment. Load testing under instance reduction or replacement verifies whether the remaining capacity can handle live traffic, dependency load, and retry bursts. The test must accurately reproduce operational behavior: stopping new requests, draining in-flight requests, starting replacement instances, warming caches, checking readiness, and returning instances to the pool.

The objective is not merely finding peak throughput. You must determine the load level at which the system still meets its SLOs with partial capacity lost, establish safe batch sizes, detect bottlenecks shifting to dependencies, and set pause/rollback thresholds before a rollout impacts users. Measurements must reflect real workloads, traffic distributions, and infrastructure convergence times.

After this lesson, learners can:

- Build hypotheses and test matrices for draining, replacing, or losing instances.
- Distinguish offered load, achieved throughput, concurrency, latency, and queue depth.
- Choose an open-loop or closed-loop model suited to the workload.
- Calculate remaining capacity and utilization after reducing instances.
- Test N+1/N-1, failure domains, heterogeneous instances, and traffic skew.
- Design controlled ramp, step, spike, stress, and soak tests.
- Monitor SLIs/SLOs, instance resources, load balancers, and dependencies.
- Detect retry amplification, cache cold starts, connection churn, and queue buildup.
- Establish quality gates to proceed, pause, or abort a rollout.
- Interpret results and translate them into batch sizes, capacity plans, and deployment runbooks.

## 1. Questions the Load Test Must Answer

Before running a load test, identify the operational decisions the results will inform. A good test answers quantitative questions:

1. When draining one instance, can the remaining instances absorb the traffic while still meeting SLOs?
2. How many instances can be drained simultaneously within a zone or across the entire fleet?
3. When a new instance starts, how long until it is genuinely Ready and serving traffic?
4. Does shifted load overload the database, cache, broker, or external APIs?
5. Does the load balancer distribute traffic predictably?
6. Do retries, reconnects, cache misses, or session affinity amplify effective load?
7. If another instance fails mid-rollout, does the fleet still have sufficient capacity?
8. How long should we wait after each batch to confirm stability?
9. Which thresholds trigger a rollout pause or rollback?
10. How much temporary surge capacity is needed and what does it cost?

### 1.1. Test Hypothesis

Write a measurable hypothesis, for example:

> With 8 instances handling 2,400 requests/second, draining one instance will keep p99 under 300 ms, error rate under 0.5%, and database connection utilization under 70%. Draining two instances simultaneously may breach latency thresholds; therefore production batches must not exceed one instance until additional capacity is added.

The hypothesis should specify:

- The workload and load window used.
- Initial healthy instance count and drained instance count.
- Target SLOs/thresholds.
- Dependencies to observe.
- Ramp, drain, warmup, and bake window durations.
- Abort criteria and decision authority.

Never use vague criteria like "the system handles high load," as it specifies neither load level, duration, nor service quality.

## 2. Distinguishing Load Metrics

Load tests are easily misinterpreted when conflating client request submission rate, server completion rate, and queued requests.

| Metric | Meaning | Usage |
|---|---|---|
| Offered load / arrival rate | Requests or jobs clients attempt to send per second | Represents incoming demand |
| Achieved throughput | Requests/jobs completed per second | Shows how much the system actually processes |
| Concurrency / in-flight | Requests currently being processed simultaneously | Reveals pressure on threads, connections, and memory |
| Response time | Time from sending request to receiving response | Evaluates per-request experience |
| Queue depth | Pending requests/jobs waiting | Detects backlog |
| Queue age | Age of the oldest pending request/job | Detects backlog causing business delays |
| Utilization | Resource usage relative to measured capability | Identifies headroom and saturation |
| Error/timeout rate | Share of unsuccessful requests | Evaluates reliability |

Offered load can exceed achieved throughput when the system saturates. Looking solely at completed requests can make a system rejecting or timing out many requests look as if load has dropped.

### 2.1. Latency Requires Percentiles

Means can mask a tail of very slow requests. Track at least p50, p95, and p99; sensitive systems may require p99.9. Tag latency by endpoint, request class, zone, and release cohort.

Never add percentiles across multiple services to estimate end-to-end percentiles. To measure total latency, measure directly at the system entry point or use distributed traces to break down spans.

### 2.2. Little's Law

In steady state, Little's Law relates concurrency, throughput, and time spent in the system:

\[
N = \lambda W
\]

Where:

- \(N\): average number of requests in the system.
- \(\lambda\): average throughput, requests/second.
- \(W\): average response time, seconds.

For example, if an instance serves 100 req/s with an average response time of 0.1 seconds, average in-flight requests are roughly 10. If response time rises to 0.3 seconds at the same 100 req/s throughput, average concurrency climbs to about 30. Thread pools, memory, or connection pools can exhaust before CPU hits 100%.

## 3. Open-Loop vs. Closed-Loop Load Models

### 3.1. Closed-Loop

In a closed-loop model, a virtual user sends the next request only after the previous request completes. When the server slows down, the request rate automatically drops.

Advantages:

- Simulates users waiting for a response before taking the next action.
- Easy to control virtual user/concurrency count.
- Fits sequential interactive flows.

Limitations:

- When the system slows down, offered load drops; tests may fail to apply enough pressure to reveal true saturation.
- Risks masking overload because clients throttle themselves.

### 3.2. Open-Loop

In an open-loop model, clients issue requests at a fixed arrival rate without waiting for prior requests to finish before scheduling the next.

Advantages:

- Keeps offered load steady even when the server begins to slow down.
- Models traffic arriving from independent users, event streams, or upstream services.
- Identifies the exact point where achieved throughput falls behind offered load.

Limitations:

- Without concurrency caps, the test generator can accumulate an unbounded backlog.
- Requires managing request timeouts, client queues, and generator resources.

### 3.3. Choosing a Model by Objective

| Workload | Suggested Model | Key Considerations |
|---|---|---|
| API serving independent requests | Open-loop arrival rate | Keeps offered load steady as latency rises |
| Sequential web journey | Closed-loop or user journey model | Think time and action ratios |
| Queue consumer | Fixed producer rate + measure consumer throughput | Queue age, lag, and backpressure |
| gRPC/WebSocket | Connection/concurrency model | Connection lifetime and drain behavior |
| Batch job | Fixed input volume and concurrency cap | Processing time, retries, and idempotency |
| Mixed workload | Combine arrival rate and user/session models | Preserve request class weights |

No single model fits every test. Explicitly document whether the test holds arrival rate, concurrency, or user count fixed so readers interpret results accurately.

## 4. Establishing Baseline Capacity

Baseline is measured when the fleet is in normal state before draining or replacing instances. Never take peak throughput from a short benchmark as operational capacity.

### 4.1. Sustainable Capacity at SLO

For each instance or homogeneous instance group, measure the highest throughput that still maintains:

- p95/p99 latency within SLO.
- Error and timeout rates below threshold.
- No sustained saturation of CPU, memory, network, or disk.
- Headroom in connection pools.
- Queues not growing unboundedly.
- Dependencies within target quotas and latencies.

That is sustainable capacity \(C\) for rollout planning. Peak throughput achieved while violating latency SLOs is not safe capacity.

### 4.2. Baseline Measurements to Record

- Healthy instance count and instance type/size.
- Offered load, achieved throughput, and request mix.
- Per-instance traffic, utilization, and capacity.
- p50/p95/p99 latency and error rates.
- CPU, memory/GC, network, disk, and file descriptors.
- Active connections, thread pools, and connection pools.
- Database QPS/connections/locks, cache hit ratio, broker lag, and external API quotas.
- Load balancer target health, weights, and routing mode.
- Application version, config revision, feature flags, and schema version.
- Timestamp, zone/region, and autoscaler state.

### 4.3. Repeat Measurements

Run baselines multiple times across representative load windows. Record variance by hour/day, tenant, endpoint, and zone. If baseline varies widely, investigate the root cause before relying on a single number to size batches.

## 5. Calculating Capacity During Instance Reduction

For a homogeneous fleet, let:

- \(N\): healthy instances before draining.
- \(b\): instances drained in the batch.
- \(L\): total offered load.
- \(C\): sustainable capacity of one instance at SLO.
- \(u_0 = L / (NC)\): initial utilization.
- \(u_{target}\): maximum target utilization after draining.

With evenly distributed load, post-drain utilization is approximately:

\[
u_1 = u_0\frac{N}{N-b}
\]

Theoretical batch limit to stay within \(u_{target}\):

\[
b \leq N\left(1-\frac{u_0}{u_{target}}\right)
\]

If the fleet must tolerate one additional unexpected instance failure during the drain:

\[
u_{failure} = u_0\frac{N}{N-b-1}
\]

This is an idealized model. Results must be verified against per-instance load, routing weights, dependencies, and failure domains.

### 5.1. Homogeneous Fleet Example

Suppose 8 instances each have a sustainable capacity of 600 req/s at SLO. Total offered load is 2,400 req/s:

\[
u_0 = \frac{2400}{8 \times 600} = 50\%
\]

| Drained Instances \(b\) | Remaining Instances | Load per Instance | Utilization |
|---:|---:|---:|---:|
| 0 | 8 | 300 req/s | 50.0% |
| 1 | 7 | 342.9 req/s | 57.1% |
| 2 | 6 | 400 req/s | 66.7% |
| 3 | 5 | 480 req/s | 80.0% |

If target utilization is 75%, a batch of 2 satisfies the ideal model while a batch of 3 exceeds the threshold.

If an additional unexpected failure must be tolerated:

- Batch of 1: \(50\% \times 8/6 = 66.7\%\).
- Batch of 2: \(50\% \times 8/5 = 80\%\).

With a 75% target and single-failure reserve, a batch size of 1 is safer.

### 5.2. Heterogeneous Fleet

For instance \(i\), let \(c_i\) be its capacity at SLO and \(l_i\) be its current load. When draining a set \(B\), total load leaving the pool is:

\[
R_B = \sum_{j \in B} l_j
\]

If remaining instance \(i\) receives weight \(w_i\) of the shifted load:

\[
l'_i = l_i + w_i R_B
\]

\[
u'_i = \frac{l'_i}{c_i}
\]

Where the weights \(w_i\) sum to 1. Check every instance individually, not just fleet average utilization.

For example, a large instance might absorb 40% of shifted traffic while two smaller instances each receive 30%. If real routing uses sticky sessions or least-connections, \(w_i\) must come from metrics/traffic logs rather than assumptions.

### 5.3. Checking by Zone and Failure Domain

Calculate capacity separately per zone, rack, shard, or group sharing dependencies. Sufficient region-wide capacity does not guarantee a remaining zone can handle traffic when another zone drains. Check:

- Does the load balancer perform cross-zone routing?
- Are there cross-zone bandwidth or egress limits?
- Do databases/caches/brokers have zone-local replicas?
- Is there a quorum or minimum replica count to preserve?
- Can the autoscaler add capacity in remaining zones?

## 6. Designing the Test Scenario Matrix

Verifying a rollout requires multiple scenarios rather than merely blasting high load at a full fleet.

| Scenario | Capacity Change | Purpose |
|---|---|---|
| Baseline | No change | Establish the reference curve |
| Drain 1 instance | Remove one target | Verify smallest batch |
| Drain planned batch | Reduce by production batch | Validate release procedure |
| Drain maximum batch | Reduce capacity to planned limit | Find safety boundary |
| Replace/cold start | Stop old, create new, warm up | Measure capacity recovery time |
| Unexpected instance failure | Lose an extra target | Verify N+1/N-1 |
| Zone/failure-domain loss | Lose targets in one domain | Verify failover capability |
| Retry/reconnect spike | Controlled increase in retries/reconnects | Detect retry amplification |
| Cold cache | Flush cache or slow warmup | Measure downstream load |
| Rollback | Revert to prior artifact/config | Measure recovery and compatibility |
| Post-rollout soak | Hold steady load after replacement | Catch leaks, backlog, and drift |

You do not need to run all scenarios simultaneously. Prioritize baseline, planned batch, maximum batch, replacement/cold start, and additional failure. Zone loss or stateful failover tests require appropriately designed environments.

### 6.1. Isolate Variables to Identify Causes

Do not simultaneously change image, config, instance count, database version, and routing in one test when hunting capacity limits. Changing too many variables obscures root causes. Test individual factors first, then run an integrated release-like scenario.

### 6.2. Control Group and Candidate

When testing Canary or cohort-based replacement, retain a stable group under identical workload and environment conditions for comparison. Record release IDs, instance types, zones, and routing weights. Ensure the candidate group is large enough and receives enough requests for meaningful conclusions.

## 7. Load Test Profiles

### 7.1. Ramp Test

Gradually step up offered load from low to high. Used to identify where latency/errors begin climbing rapidly and determine sustainable capacity.

Ramps must be slow enough for the system to stabilize at each step. Ramping too fast produces results reflecting startup transients rather than steady state.

### 7.2. Step Test

Hold load at one level, then step up or down. Suitable for comparing:

- Full fleet.
- One target drained.
- Two targets drained.
- Fleet after replacement instances become Ready.

Maintain identical request mixes and observation windows across steps.

### 7.3. Spike Test

Rapidly increase load briefly to inspect burst handling, autoscalers, queues, and rate limiters. Spike tests do not replace soak tests; they verify responses to sudden surges.

### 7.4. Stress Test

Push load past expected limits to locate saturation points and observe graceful or ungraceful degradation. Run only in environments with bounded blast radius, test data, and controlled dependencies.

### 7.5. Soak Test

Sustain steady load over an extended duration to catch memory leaks, connection leaks, queue accumulation, log/disk growth, token expirations, and slow-developing issues.

### 7.6. Replacement/Cold-Start Test

Measure from the moment an old target stops receiving traffic until the new target completes:

1. Instance/VM/Pod creation.
2. OS/container startup.
3. Agent registration and config retrieval.
4. Image/package pull and process boot.
5. Readiness passing.
6. Cache warming.
7. Load balancer re-adding target to pool.
8. Traffic reaching steady state.

Separate provisioning, boot, startup, readiness, and warmup times. Measuring only when an instance enters `Running` underestimates how long it takes for real capacity to return.

## 8. Safety During Load Testing

Load tests incur costs, exhaust quotas, and can impact shared systems. Before running:

- Prefer staging/load-test environments matching production topology and quotas.
- Use test accounts, test tenants, and synthetic data.
- Confirm test authorization, time windows, and on-call awareness.
- Cap arrival rate, concurrency, duration, and generator count.
- Define hard stops if errors, latency, or dependencies breach thresholds.
- Never trigger real emails, payments, SMS, or external side effects without sandboxes.
- Never delete production data, reset databases, or revoke credentials to simulate conditions.
- Check autoscaler, cloud quota, IP pool, registry, and database limits.
- Ensure a fast mechanism to stop generators and drain test traffic.

If testing in production is unavoidable, secure a dedicated approved plan constraining traffic, targets, timing, and blast radius. Never assume a load-test command is safe simply because it does not modify source code.

### 8.1. Monitoring the Load Generator

Generators themselves can become bottlenecks. Monitor CPU, memory, network, open file descriptors, socket limits, and achieved arrival rate on generators. Scale out generators if necessary, sync clocks, and avoid sending all traffic from a single network vantage point unlike real users.

If the generator fails to sustain the intended offered load, the test cannot validly conclude server capacity.

### 8.2. Avoiding Coordinated Omission

If a generator sends the next request only after the previous response finishes, slowing down alongside a sluggish server skips intervals where real users would keep generating requests. This is coordinated omission. Use open-loop models or tools that measure latency relative to intended send schedules so tail latency is not underestimated.

## 9. Instrumentation and Telemetry

To explain why a test passed or failed, collect time-synchronized telemetry keyed by release cohort.

### 9.1. Client/Load Generator

- Scheduled/offered requests.
- Started/completed requests.
- Achieved RPS and dropped/queued requests.
- p50/p95/p99 latency.
- HTTP/gRPC status codes, timeouts, and connection resets.
- Retry counts, request IDs, and workload classes.
- Generator CPU/network and event loop lag.

### 9.2. Instance/Host/Container

- CPU usage, throttling, run queue.
- Memory working set, RSS, GC pauses, OOM/restarts.
- Network throughput, packet drops, retransmits, and conntrack.
- Disk IOPS, throughput, latency, and queue depth.
- Open file descriptors, threads, sockets, and connection pools.
- Per-instance RPS, active requests, errors, and latency.
- Boot/startup/readiness/warmup timestamps.

### 9.3. Load Balancer and Routing

- Target health and draining state.
- Request/connection counts per target.
- Routing weights and zones.
- Connection drain duration.
- Sticky session distribution.
- Resets, retries, and target deregistration delays.
- Stable/candidate traffic shares.

### 9.4. Dependencies

- Database connections, QPS, lock waits, CPU, IOPS, and replication lag.
- Cache hit ratio, evictions, misses, and reconnects.
- Broker connections, consumer lag, rebalances, and DLQ.
- External API quotas, rate limits, and latency.
- DNS, service discovery, TLS handshakes, and certificate errors.

### 9.5. Application/SLO

- Request success/error rates.
- p95/p99 end-to-end latency.
- Business transaction success.
- Duplicate, rejected, or abandoned operations.
- Queue age and completion time.
- SLIs by release ID, zone, and instance cohort.

Avoid high-cardinality metric labels by hostname across huge fleets if monitoring cannot sustain it. Use aggregate metrics on dashboards and logs/traces/inventories to inspect specific targets.

## 10. k6 Testing Example

The example below uses an open-loop arrival rate to keep request pressure constant while the server may slow down. Endpoints and thresholds are illustrative; replace them with real staging APIs, SLOs, and request mixes.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    steady_load: {
      executor: 'constant-arrival-rate',
      rate: 300,
      timeUnit: '1s',
      duration: '10m',
      preAllocatedVUs: 100,
      maxVUs: 400,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.005'],
    http_req_duration: ['p(95)<250', 'p(99)<400'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const response = http.get(__ENV.BASE_URL + '/api/catalog', {
    tags: { workload: 'catalog-read' },
  });

  check(response, {
    'status is 200': (r) => r.status === 200,
  });
}
~~~

This is a skeleton load test for a read-oriented business endpoint; replace the path with a representative read-only staging endpoint. A single endpoint does not fully represent production request mixes. Create multiple scenarios weighted across read/write/search/checkout/job paths using suitable test data.

### 10.1. Running the Profile Across States

~~~bash
k6 run -e BASE_URL=https://staging.example.test load-test.js
~~~

Run the exact same profile across states:

- Full fleet.
- One target drained.
- Planned batch drained.
- Replacement instance created with cold cache.
- New instance Ready and serving traffic.

Save results separately per scenario; never overwrite previous run outputs.

### 10.2. Separating Application Errors from Generator Errors

If k6 reports dropped iterations, check VU allocations and generator resources before concluding the server lacks capacity. If HTTP timeouts climb while generator CPU saturates, results are unreliable. Scale generators or lower the profile and re-run.

### 10.3. Adding Request Mixes

For business APIs, use pre-built data files or fixtures; do not generate real users or payments. Tag by operation and cohort for comparison. Ensure tests do not accidentally call non-idempotent write endpoints or leave uncleaned side effects.

## 11. Step-by-Step Drain/Replace Testing Procedure

### 11.1. Preparation

1. Select the service and test environment.
2. Determine baseline capacity and SLOs.
3. Identify instances/zones to drain.
4. Verify load balancer, session, and connection draining settings.
5. Check dependency quotas, autoscalers, and test data.
6. Set up dashboards, alerts, hard stops, and observers.
7. Sync releases/configs/feature flags between tests and inventory.

### 11.2. Baseline

1. Warm up long enough for caches and connections to stabilize.
2. Ramp offered load to the target level.
3. Hold steady-state load.
4. Record throughput, latency, errors, per-instance utilization, and dependencies.
5. Confirm the generator holds the intended arrival rate.

### 11.3. Drain One Instance

1. Mark the target draining or lower its routing weight to 0.
2. Stop new connections/requests.
3. Allow in-flight requests to drain within limits.
4. Observe actual load shifting to remaining instances.
5. Record latency, errors, CPU, connection pools, and dependencies.
6. Hold load long enough to observe steady state after handoff.

### 11.4. Replace Instance

1. Create a replacement instance/Pod using the release candidate.
2. Measure provisioning, boot, agent registration, and application startup.
3. Verify release ID, config revision, and secret references.
4. Wait for readiness and warmup.
5. Introduce the target into the pool with low weight or per policy.
6. Increase traffic if health gates pass.
7. Measure load and SLOs once the fleet returns to full capacity.

### 11.5. Controlled Batch Expansion

Test the next batch size only when:

- The prior batch completed and new targets were verified.
- Metrics remained stable throughout the bake window.
- Post-next-batch capacity still satisfies targets.
- Dependencies retain headroom.
- Policy failure reserves remain met.
- There are no telemetry gaps or unknown targets.

Never increase batch size merely because the prior test saw zero HTTP 500s. Latency, timeouts, queue age, and business success must also pass.

## 12. Testing by Deployment Strategy

### 12.1. Recreate

Recreate stops old instances before starting new ones. Tests must determine:

- Duration with zero serving capacity.
- Whether a maintenance window or fallback path exists.
- Provisioning and startup speed across all new instances simultaneously.
- Whether dependencies survive simultaneous reconnections.
- How cold caches and lost sessions affect latency/availability.
- How fast the old group can be restored if new instances fail readiness.

Do not assume downtime equals boot time alone. Account for drain, stop, provisioning, startup, readiness, warmup, and routing convergence.

### 12.2. Rolling Update

Rolling Update replaces instances in batches. Tests focus on:

- Load shifted onto remaining instances during each batch.
- Maximum batch size given capacity and failure reserves.
- Ready/Available instance counts during rollout.
- Whether new Pods/VMs schedule/provision promptly.
- How long old instances drain and whether they hold resources.
- Mixed-version compatibility and dependency connections.

### 12.3. Blue-Green

Blue-Green runs two environments side by side and switches traffic. Verify:

- Whether Green has sufficient capacity for 100% traffic at cutover.
- Whether Blue can resume serving if Green fails.
- Whether database, session, cache, and message contracts are compatible across colors.
- How long cutover/rollback routing takes.
- Whether active connections, DNS TTLs, and client caches keep hitting Blue.
- Cost of running dual fleets and dependencies during overlap.

### 12.4. Canary

Canary sends a fraction of traffic to the candidate. Verify:

- Does the candidate receive the intended traffic share?
- Is the candidate's traffic mix representative of stable?
- What are per-candidate capacity and dependency loads?
- Do metrics collect enough samples to evaluate errors/latency?
- Does weighted routing operate per request or per connection?
- On pause/abort, does traffic return to stable and does the candidate drain safely?

Replica ratio does not equal request ratio. Use actual request shares from the load balancer/gateway to assess exposure.

## 13. Quality Gates and Go/No-Go Decisions

Design gates prior to testing to avoid choosing thresholds after seeing results.

### 13.1. Gate Layers

| Layer | Example Condition | Action on Failure |
|---|---|---|
| Generator | Offered rate met, dropped iterations == 0 | Fix generator and re-run |
| Capacity | Per-instance utilization below target | Reduce batch or pre-scale |
| Latency | p95/p99 within SLO | Pause, investigate bottleneck |
| Reliability | Errors/timeouts below threshold | Pause or abort per severity |
| Dependency | DB/cache/broker/external quotas retain headroom | Lower concurrency or tune dependency |
| Queue | Queue age/lag not growing continuously | Reduce producer/drain rate |
| Health | New targets Ready with verified runtime release | Hold traffic increase |
| Business | Transaction success and invariants pass | Abort/rollback per runbook |

### 13.2. Warning, Pause, and Abort

- **Warning:** metrics approach thresholds while remaining within SLO. Slow down, extend bake windows, and heighten observation.
- **Pause/Hold:** insufficient headroom, incomplete telemetry, unknown targets, growing queues, or dependencies near quota. Do not start the next batch.
- **Abort/Rollback:** hard SLO/business invariants violated with evidence linking candidate/release. Shift traffic or roll back per compatibility plan.

Never apply one blanket CPU threshold to all services. Thresholds must derive from baselines, load tests, and error budgets.

### 13.3. Decision Record Template

~~~yaml
release_gate:
  release_id: checkout-v18
  environment: staging
  batch:
    targets: 1
    healthy_before: 8
    healthy_after: 7
  workload:
    offered_rps: 2400
    achieved_rps: 2398
  slis:
    p95_ms: 180
    p99_ms: 260
    error_rate: 0.001
    business_success_rate: 0.998
  capacity:
    max_instance_utilization: 0.68
    target_utilization: 0.75
  dependencies:
    database_connection_utilization: 0.62
    queue_age_seconds: 1.8
  decision: PROMOTE
  owner: release-owner
  evidence_ref: test-run-2026-11-30-01
~~~

These numbers are examples. Real gates need measurement timestamps, statistical windows, sample counts, and links to dashboards/raw outputs. Mean values alone are insufficient to evaluate tail latency or small samples.

## 14. Interpreting Results and Finding Bottlenecks

### 14.1. Offered Load Steady While Throughput Drops

Indicates the system is falling behind demand. Inspect queues, timeouts, dropped requests, thread pools, CPU throttling, and dependencies. Never interpret lower throughput as "server load decreased."

### 14.2. CPU Low While Latency Climbs

Likely bottlenecks include:

- Database locks/connection pools.
- External API rate limits.
- Network retransmits or DNS.
- Exhausted thread/worker pools.
- Disk I/O or synchronous logging.
- Queue waits or distributed locks.

Cross-reference traces and wait-time metrics rather than looking only at CPU.

### 14.3. High CPU After Draining

Compare per-instance loads and request mixes. If one target receives more traffic than its intended weight, check sticky sessions, connection balancing, target health, and load-balancer algorithms. Consider smaller batches or additional capacity.

### 14.4. Cache Misses and Database Load Climb

New instances start with cold caches, or requests shift to different shards/zones. Measure hit ratios, warmup requests, DB QPS, and query latency. Pre-warm caches before increasing traffic, capping warmup concurrency to avoid spikes.

### 14.5. Errors Rise After New Instances Join the Pool

Check:

- Image/package digests and startup logs.
- Config/secret revisions.
- Whether readiness probes cover essential dependencies.
- TLS/certificates/clocks.
- Database/schema compatibility.
- Runtime versions and feature flags.
- Whether routing sends requests before warmup finishes.

## 15. Calculating Test Duration and Cost

### 15.1. Capacity Recovery Time

Break duration into components:

\[
T_{restore} = T_{provision} + T_{boot} + T_{agent} + T_{startup} + T_{ready} + T_{warm} + T_{route}
\]

Steps may overlap, making this an analytical framework rather than a rigid sum. Measure actual step timestamps and locate the critical path.

### 15.2. Test and Surge Costs

Incremental cost can be estimated as:

\[
Cost_{extra} = Instances_{extra} \times Duration_{hours} \times Price_{per\ instance-hour}
\]

Add disk, IPs, load balancers, data transfer, load generators, monitoring, licenses, and dependency costs. When running multiple profiles or long soak tests, include test environment expenses.

### 15.3. Small vs. Large Batches

Small batches:

- Lower shifted load and blast radius.
- Provide more bake/verification checkpoints.
- Can prolong dual-version operation and operator time.

Large batches:

- May reduce total rollout rounds.
- Concentrate load onto remaining instances and dependencies.
- Increase the risk of rolling back many targets simultaneously.

Choose batch size based on expected impact and SLOs, not just VM-hour cost.

## 16. Release Load-Testing Runbook

1. **Define objectives:** record hypothesis, workload, SLOs, and supported decisions.
2. **Lock scope:** service, environment, zones, target list, release/config revisions.
3. **Verify safety:** test data, quotas, dependencies, hard stops, and on-call owner.
4. **Measure baseline:** offered/achieved load, per-instance capacity, SLIs, and dependencies.
5. **Size batches:** apply homogeneous, heterogeneous, and failure-reserve models.
6. **Prepare generators:** verify offered rates, clocks, networking, and resources.
7. **Run baseline profile:** ramp to target load and hold steady state.
8. **Drain batch:** remove targets from traffic, monitor in-flight requests and routing.
9. **Measure degraded state:** hold identical offered load and mix; observe SLIs/resources/dependencies.
10. **Replace targets:** measure provision/boot/startup/ready/warm/route.
11. **Verify recovery:** confirm runtime release and application health.
12. **Test failure reserve:** simulate one extra target failure if policy requires.
13. **Evaluate gates:** PROMOTE/HOLD/PAUSE/ABORT based on evidence.
14. **Archive results:** raw data, dashboards, test profiles, release ID, target list, and decision.
15. **Update plans:** batch sizes, pre-scaling, thresholds, runbooks, and capacity forecasts.

## 17. Lab Exercise: Verifying Capacity During Instance Reduction or Replacement

Execute in staging or a bounded load-test environment. Never drain production just to complete an exercise.

1. **Select a service.** Use a stateless API with at least 6 instances or an equivalent simulation.
2. **Define SLOs.** Set p95/p99 latency, error rate, and business success thresholds.
3. **Measure baseline.** Run a load test with a fixed request mix; record offered/achieved RPS and per-instance utilization.
4. **Estimate capacity.** Determine sustainable capacity at SLO rather than peak benchmarks.
5. **Calculate batch size.** Compute utilization when draining 1, 2, and 3 instances; include an unexpected single-instance failure.
6. **Run baseline profile.** Ramp to target load and hold steady state.
7. **Drain one instance.** Stop new traffic, watch connection draining and load shifting to remaining targets.
8. **Maintain offered load.** Confirm the generator does not slow down if the server slows.
9. **Measure degraded state.** Compare latency, errors, CPU, memory, DB connections, cache hits, and queue age against baseline.
10. **Replace instance.** Create a new target, measure provisioning/startup/readiness/warmup, and verify release/config.
11. **Restore traffic.** Step up routing weights and observe metrics.
12. **Test second batch.** Proceed only if the first batch gate passes; otherwise pause and document causes.
13. **Test failure reserve.** In a safe environment, simulate one additional target losing serving capability.
14. **Soak test.** Sustain load once the fleet stabilizes to catch queue/leak/connection issues.
15. **Report.** Compare predictions against actuals, pick maximum batch size, and propose capacity/runbook updates.

### 17.1. Results Table

| Metric | Baseline | Drain 1 | Drain Batch | Replace/Warm | Post-Recovery |
|---|---:|---:|---:|---:|---:|
| Healthy instances | … | … | … | … | … |
| Offered RPS | … | … | … | … | … |
| Achieved RPS | … | … | … | … | … |
| p95 latency | … | … | … | … | … |
| p99 latency | … | … | … | … | … |
| Error/timeout rate | … | … | … | … | … |
| Max per-instance utilization | … | … | … | … | … |
| CPU throttling | … | … | … | … | … |
| Memory/GC/OOM | … | … | … | … | … |
| DB connections/QPS | … | … | … | … | … |
| Cache hit ratio | … | … | … | … | … |
| Queue depth/oldest age | … | … | … | … | … |
| Retry/reconnect rate | … | … | … | … | … |
| Target health | … | … | … | … | … |
| Release/config verified | … | … | … | … | … |
| Gate decision | … | … | … | … | … |

### 17.2. Completion Criteria

- Learners identify sustainable capacity at SLO.
- Correctly compute utilization when draining batches and under an extra instance failure.
- Maintain offered load strictly per profile throughout testing.
- Distinguish dropping throughput from dropping offered load.
- Measure time from instance replacement to stable traffic serving.
- Identify at least one instance or dependency bottleneck.
- Propose batch sizes and quality gates backed by measurements.
- Archive results sufficiently for peer reproduction and review.

## 18. Pre-Rollout Load-Testing Approval Checklist

- [ ] Objectives, hypotheses, workload mix, and SLOs documented.
- [ ] Baseline measured over representative windows and repeated sufficiently.
- [ ] Sustainable capacity determined at SLO.
- [ ] Open-loop/closed-loop model matched and documented.
- [ ] Generators sustain offered rate without saturation.
- [ ] Coordinated omission and dropped iterations checked.
- [ ] Drain, replace, cold start, and failure-reserve scenarios executed.
- [ ] Per-instance traffic/capacity and routing weights observed.
- [ ] Capacity per zone/failure domain remains sufficient post-batch.
- [ ] Database, cache, broker, and external APIs retain headroom.
- [ ] Connection draining, sticky sessions, retries, and cache warmup verified.
- [ ] p95/p99, errors, business success, and queue age pass gates.
- [ ] New instances verified for release/config/secret revisions prior to receiving traffic.
- [ ] Warning/pause/abort thresholds assigned owners and runbooks.
- [ ] Production batch size does not exceed tested limits with safety margin.
- [ ] Test data, quotas, blast radius, and hard stops controlled.
- [ ] Raw results, dashboards, release IDs, and target lists archived.

**Operational principle:** load tests have value only when accurately simulating offered load, traffic distribution, and post-drain/replace capacity states. Measure both instances and dependencies, anchor criteria on SLOs and business outcomes, and choose batch sizes leaving headroom for variance and failure reserves. Never continue a rollout merely because a deploy command succeeded; wait until capacity, health, and release identity are verified by data.
