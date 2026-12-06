# Evaluating Scalability and Steady Latency Under Increasing Load

A service may run smoothly at a few dozen requests per second yet start spiking in latency, returning errors, or queuing work when traffic multiplies. On Kubernetes, simply adding replicas does not automatically resolve every bottleneck: new Pods take time to start, the scheduler needs nodes with sufficient resources, images must be pulled, applications must pass readiness, and dependencies such as databases, caches, or message brokers must also withstand the added load.

Evaluating scalability requires measuring both application behavior and orchestration responsiveness. The question is not merely how many requests the system handles, but at what load latency begins climbing steeply, error rates breach thresholds, how fast autoscalers react, and whether the system returns to a steady state once load subsides.

In the **DevOps Orchestration Fundamentals** module, learners study how Kubernetes orchestrates workloads through desired state, scheduling, self-healing, autoscaling, and observability. This lesson focuses on evaluating scalability and steady latency under rising load to establish capacity, saturation knees, scale-out efficiency, and limits across workloads and infrastructure.

## Learning Objectives

After this lesson, learners can:

- Distinguish load tests, stress tests, spike tests, soak tests, and capacity tests.
- Build load models reflecting realistic user behavior and workload characteristics.
- Measure throughput, latency percentiles, error rates, concurrency, and saturation.
- Explain the relationship among concurrency, throughput, and response time.
- Evaluate scale-up durations across HPA, Pod startup, and Cluster Autoscaler.
- Analyze bottlenecks across applications, nodes, networking, storage, and dependencies.
- Determine maximum SLO-compliant load limits and required operational headroom.
- Produce repeatable test reports suited for operational decision-making.

## 1. What Are Scalability and Steady Latency?

**Scalability** is the ability to handle additional work as resources or instance counts increase. A well-scaling system increases throughput without pushing latency or error rates past defined limits.

**Steady latency** does not mean every request takes identical time. It means the latency distribution stays within SLO bounds at a given load, without drifting upward uncontrollably over time or building an ever-growing queue.

For example, an API has SLOs:

- 95% of requests complete under 300 ms.
- 99% of requests complete under 800 ms.
- Request error rate stays below 1%.

If all targets pass at 100 requests/second, yet at 160 requests/second p95 jumps to 900 ms and queue depth grows continuously, the system has exited its steady load region even if most requests still succeed.

### Three Scaling Dimensions

| Dimension | How Capacity Increases | Example |
|---|---|---|
| Vertical scaling | Increase CPU, memory, or I/O per instance | Raise requests/limits or change node instance type |
| Horizontal scaling | Increase instance/replica count | HPA scales Pods from 3 to 10 |
| Functional/partition scaling | Split workloads or data into independent processing units | Partition queues, shard data, or split worker pools |

Kubernetes orchestrates replicas and nodes, yet applications must still run safely across multiple instances. Stateful workloads, local sessions, distributed locks, connection pools, and shared data can constrain horizontal scaling efficiency.

### Throughput, Latency, and Concurrency

- **Throughput:** Completed work per unit time, typically requests/second or messages/second.
- **Latency:** Elapsed time from request start to result, measured at well-defined boundaries.
- **Concurrency:** Number of requests or tasks actively in progress simultaneously.
- **Queue depth:** Number of pending tasks waiting to be processed.
- **Saturation:** Utilization or contention level of a constraining resource such as CPU, memory, thread pools, connection pools, I/O, or queues.

Little's Law describes the relationship in a stable system:

\[
L = \lambda W
\]

Where \(L\) is the average number of items in the system, \(\lambda\) is average throughput, and \(W\) is average time a task spends in the system. If throughput stays constant while latency rises, concurrent in-flight requests and pending work increase. If arrival rate exceeds processing capacity over sustained periods, queues grow without bound.

For example, an API handling 120 requests/second on average with a 0.25-second mean response time holds roughly 30 concurrent requests under a simplified model. If mean latency rises to 1 second at unchanged throughput, average concurrency climbs to roughly 120—increasing memory usage, connections, and contention.

## 2. Types of Load Testing

No single test answers every question. Choose the test type matching your goal.

| Test Type | Objective | Load Pattern | Key Question |
|---|---|---|---|
| Load test | Evaluate expected production load | Ramp to forecast production traffic | Do SLOs hold at normal and peak loads? |
| Stress test | Find limits and degradation behavior | Push past expected capacity | Where do latency/errors breach bounds, and how does the system fail? |
| Spike test | Evaluate response to sudden bursts | Jump rapidly from low to high, then drop | Do autoscalers and queues absorb bursts cleanly? |
| Soak test | Uncover cumulative time-based issues | Hold steady load for hours | Are there memory leaks, connection leaks, or gradual degradation? |
| Capacity test | Estimate maximum SLO-compliant capacity | Step up load and record thresholds | What is the highest load still meeting SLOs? |
| Scalability test | Measure efficiency when adding resources | Step up replicas/nodes incrementally | Does throughput scale proportionally, or does another bottleneck appear? |
| Failover/resilience test | Test instance or node loss under load | Stop Pods, nodes, or dependencies in controlled fashion | How does the service recover and maintain SLOs? |

Load tests verify expected conditions. Stress tests map degradation zones. Spike tests evaluate burst responsiveness. Soak tests catch slow leaks. Capacity tests inform operating limits and scaling plans.

## 3. Building a Realistic Load Model

A test has value only if generated traffic mirrors real system behavior closely enough. Hitting a single lightweight endpoint repeatedly can distort capacity estimates for an application serving diverse request paths.

### Defining the Workload Mix

Gather data from access logs, metrics, traces, or product requirements:

- Read/write request ratio.
- Endpoint distribution and payload sizes.
- Cache hit/miss ratios.
- Database queries per request.
- Percentage of requests calling external dependencies.
- Ratio of authenticated vs. unauthenticated users.
- Messages or background jobs spawned per request.
- User think time and client retry behavior.

Example workload mix for a catalog API:

| Operation | Assumed Share | Characteristics |
|---|---:|---|
| List products | 55% | Caching may reduce database load |
| Read product details | 30% | Larger payload and may call recommendations |
| Search | 10% | May consume CPU or search backend |
| Update cart | 5% | Writes data and requires concurrency control |

Shares must come from observed data or owner-validated assumptions. Never feed sensitive production data directly into test environments; generate representative synthetic datasets with controlled access.

### Defining Target Load

Characterize load across multiple parameters:

- Arrival rate: new requests arriving per second.
- Virtual users (VUs): simulated concurrent users.
- Concurrency: number of active in-flight requests.
- Duration: hold time per load step.
- Payload size: request and response body sizes.
- Connection behavior: keep-alive, TLS handshakes, HTTP/2 multiplexing, or connection churn.
- Think time: pause intervals between user actions.

Avoid describing tests solely by VU count. In scenarios with think time, fixed VUs do not guarantee a constant arrival rate; when the system slows down, each VU sends fewer requests and offered load silently drops.

### Open Model vs. Closed Model

A **closed model** uses a fixed count of users or workers. Each user sends a request, waits for a response, pauses, and sends the next request. When the system slows down, the request emission rate drops as well. This fits workloads with genuinely fixed concurrent users, but can mask latency spikes at high load.

An **open model** sets arrival rates independently of response times. Requests continue arriving at the target rate even when responses lag. This fits public APIs with continuous external traffic or queue consumers fed by independent producers.

**Coordinated omission** happens when a load generator issues the next request only after the prior one finishes. While the system stalls, the generator sends fewer requests and skips intervals where real users would have kept arriving, yielding artificially optimistic latency numbers.

Pick the model matching real traffic arrivals. For public APIs facing external arrival rates, open models expose overload behavior clearly. For sequential user workflows with think time, closed models may fit better; document explicitly which model was used.

## 4. Metrics to Measure

### Latency Percentiles

Never rely solely on average latency. Averages hide severe slowdowns in a subset of requests. Track:

- p50: median latency.
- p90: 90% of requests complete at or below this value.
- p95: commonly used as an API SLI.
- p99: captures tail latency and the slowest user experiences.
- Max: useful for spotting outliers, though sensitive to sample size.

Percentiles must be computed from histograms or raw samples properly. Never average p95 across multiple Pods to estimate cluster-wide p95; aggregate histogram buckets first, then compute percentiles.

### Throughput and Errors

Measure:

- Request rate by endpoint and status code.
- Successful requests per second.
- Error rate by HTTP status, timeouts, and exceptions.
- Retry rate, rejected requests, and rate-limit responses.
- Queue enqueue/dequeue rates, processing rates, and backlog.

High throughput paired with high error rates is not successful scaling. Under overload, systems need protection such as bounded queues, timeouts, rate limiting, and load shedding to prevent cascading collapse.

### Saturation and Resources

Monitor resources across Pods, nodes, and dependencies:

| Component | Metrics |
|---|---|
| CPU | Usage, throttling, load, run queue |
| Memory | Working set, RSS, `OOMKilled`, GC pauses |
| Container | Restarts, CPU/memory requests and limits, ephemeral storage |
| Node | Allocatable capacity, pressure conditions, disk/inodes, network drops |
| Application | Thread pools, event-loop lag, connection pools, queue depth |
| Database | Active connections, lock waits, query latency, IOPS, CPU |
| Cache | Hit ratio, evictions, memory usage, operation latency |
| Message broker | Consumer lag, queue depth, publish/consume rates |

Low CPU utilization does not prove an app has spare capacity. A service can be bottlenecked on database connections, lock contention, external API rate limits, or a single-threaded event loop. Check saturation at the actual constraint.

### SLOs and Error Budgets

Set thresholds before running tests. Example:

| SLI | Assumed Threshold |
|---|---|
| HTTP success rate | At least 99% |
| p95 latency | Under 300 ms |
| p99 latency | Under 800 ms |
| Queue age | Oldest message under 30 seconds |
| Pod availability | Sufficient Available replicas throughout the test |

Numbers must match the service's agreements. A test passes only when primary SLIs hold across the full measurement window, not merely at the end.

### Example PromQL Queries

Assuming the app exports latency histograms and request counters. Exact metric and label names depend on the instrumentation library; inspect the metrics endpoint before querying:

~~~promql
# Request throughput
sum(rate(http_server_requests_total{service="catalog"}[5m]))

# p95 latency from histogram buckets
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{service="catalog"}[5m])
  )
)

# Error ratio (example uses status_code label)
sum(rate(http_server_requests_total{service="catalog",status_code=~"5.."}[5m]))
/
clamp_min(sum(rate(http_server_requests_total{service="catalog"}[5m])), 1)
~~~

When aggregating histograms across Pods, sum bucket rates by the `le` label before computing `histogram_quantile`. Never average per-Pod percentiles. Adapt metric names and labels to match your exported schema.

## 5. Preparing the Test Environment and Data

Before driving load, confirm:

1. The test environment matches production configuration and capacity across factors affecting performance.
2. Image digests, app configs, HPA settings, node autoscaler settings, CNI, CSI, and database versions are recorded.
3. Datasets are large enough to avoid distortion from hot caches or tiny tables.
4. Load generators have ample resources and do not become the bottleneck.
5. Metrics, logs, traces, and dashboards are working before starting.
6. Clocks across generators, cluster nodes, and dependencies are synchronized.
7. Request caps and abort triggers exist if error rates or saturation cross safety limits.
8. External dependencies are mocked or have explicit approval and quotas.

Never run arbitrary stress or spike tests against production. If production load testing is necessary, require an approved change window, bounded load, on-call monitoring, and an immediate stop switch.

### Avoiding Load Generator Bottlenecks

A load generator can exhaust CPU, network sockets, ephemeral ports, or file descriptors before the target app saturates. Monitor generator CPU/memory/network, dropped iterations, VU shortages, and connection errors. Run distributed generators and aggregate results if a single machine cannot sustain the target arrival rate.

## 6. Designing a Step-Load Test

A capacity test can be broken into stages:

| Stage | Goal | Action |
|---|---|---|
| Warm-up | Warm up JVM/runtime, caches, and connection pools | Low load for a few minutes |
| Baseline | Measure low-load steady state | Record latency, throughput, and saturation |
| Ramp-up | Increase load cleanly | Step up arrival rate incrementally |
| Steady-state | Measure stability per tier | Hold each step long enough for metrics to settle |
| Peak | Validate expected peak traffic | Sustain forecast peak load |
| Stress | Find SLO-breaching zone | Step further until clear limits emerge |
| Recovery | Observe post-peak stabilization | Drop load and watch queues/replicas |

Each step must last long enough for autoscalers and dependencies to stabilize. Holding a step for only 10 seconds prevents HPA from reacting and fails to capture steady state. Conversely, holding failure-inducing overload too long risks corrupting data or incurring excess cost.

### Example Load Schedule

Assuming a 200 RPS peak target:

| Window | Arrival Rate | Purpose |
|---|---:|---|
| 0–3 min | 20 RPS | Warm-up |
| 3–6 min | 50 RPS | Baseline |
| 6–10 min | 100 RPS | Mid tier |
| 10–15 min | 150 RPS | Near peak |
| 15–25 min | 200 RPS | Steady-state peak |
| 25–30 min | 250 RPS | Headroom probe |
| 30–35 min | 50 RPS | Recovery |

This schedule is illustrative. Real testing should repeat critical tiers and run dedicated soak tests when hunting long-term degradation.

## 7. Example Load Test Script with k6

k6 supports arrival-rate executors to schedule iterations per second. The script below illustrates ramping load, validating responses, and enforcing error-rate and latency thresholds.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    catalog_ramp: {
      executor: 'ramping-arrival-rate',
      startRate: 20,
      timeUnit: '1s',
      preAllocatedVUs: 50,
      maxVUs: 300,
      stages: [
        { target: 50, duration: '3m' },
        { target: 100, duration: '4m' },
        { target: 150, duration: '5m' },
        { target: 200, duration: '10m' },
        { target: 50, duration: '5m' }
      ]
    }
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<300', 'p(99)<800'],
    dropped_iterations: ['count==0']
  }
};

export default function () {
  const baseUrl = __ENV.BASE_URL;
  const response = http.get(baseUrl + '/api/catalog');

  check(response, {
    'status is 200': (r) => r.status === 200,
    'response has body': (r) => r.body && r.body.length > 0
  });
}
~~~

Run in the test environment:

~~~bash
k6 run -e BASE_URL=https://catalog.test.example.com catalog-load.js
~~~

In arrival-rate executors, iterations start at the configured target rate. Here each iteration makes one request, so iteration rate closely tracks request rate; if an iteration issues multiple requests, total request rate multiplies accordingly. Allocate enough `preAllocatedVUs`/`maxVUs`; otherwise k6 cannot launch scheduled iterations and logs `dropped_iterations`. That indicates the generator fell behind the load plan, not that the application hit its limit.

The snippet calls a single endpoint. For a realistic workload mix, add representative endpoints, payloads, authentication, test data, and user flows. Never log tokens or sensitive data inside scripts.

## 8. Evaluating HPA During Load Tests

Horizontal Pod Autoscaler scales replicas from observed metrics. For CPU utilization, HPA compares average Pod CPU usage against CPU requests. Without appropriate CPU requests, utilization metrics may be unavailable or misleading.

Example Deployment with CPU requests and HPA:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: test
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog
  namespace: test
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog
  minReplicas: 2
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

HPA requires Metrics Server for resource metrics or an appropriate adapter for custom/external metrics. The snippet illustrates CPU-based scaling; an API may bottleneck on request rate, queue depth, or latency before CPU ever hits 60%. In such cases, consider custom metrics like requests per second per Pod or queue backlog backed by a reliable metrics pipeline.

### What to Measure When HPA Scales

- Timestamp when load crosses the metric threshold.
- Timestamp when HPA observes the metric and updates `desiredReplicas`.
- Timestamp when the Deployment creates new Pods.
- Duration Pods stay `Pending` before scheduler node binding.
- Image pull and container startup durations.
- Timestamp when readiness succeeds and endpoints update.
- Timestamp when latency/error rate returns inside SLOs.
- Scale-down duration after load drops.

Observation commands:

~~~bash
kubectl get hpa -n test -w
kubectl describe hpa catalog -n test
kubectl get deployment catalog -n test -w
kubectl get pods -n test -l app=catalog -o wide -w
kubectl get events -n test --sort-by=.lastTimestamp
~~~

HPA never scales instantaneously. Metrics incur scrape/aggregation windows and controller reconcile cycles, followed by Pod creation, scheduling, image pulling, startup, and readiness. A slow-starting workload can breach latency SLOs during scale-up even though replica counts eventually catch up.

### Evaluate Scale-Up and Scale-Down Separately

Measure scale-up from load increase until new capacity actually serves traffic. For scale-down, check:

- Are Pods terminated too aggressively during fluctuating traffic?
- Does the stabilization window prevent rapid scale oscillation?
- Do connection draining and graceful shutdown complete cleanly?
- Do queue workers finish or hand off tasks before exiting?
- Does enough headroom remain if traffic surges again right after scale-down?

Inspecting `desiredReplicas` alone is insufficient. New Pods contribute capacity only once Ready and receiving traffic.

## 9. Distinguishing HPA from Cluster Autoscaler

HPA adjusts Pod counts; Cluster Autoscaler or a node autoscaler adjusts node counts when Pods fail to schedule due to capacity shortages and eligible scaling rules apply.

A combined scale-out chain proceeds roughly as follows:

1. Traffic climbs, raising application or CPU metrics.
2. HPA increases `desiredReplicas`.
3. The scheduler attempts to place new Pods on existing nodes.
4. Some Pods remain `Pending` due to insufficient CPU/memory or placement constraints.
5. Cluster Autoscaler detects unschedulable Pods and requests new nodes if the node group can expand.
6. The cloud provider provisions VMs/nodes; nodes boot and register with the cluster.
7. The scheduler binds Pods onto the new nodes.
8. Containers pull images, start up, pass readiness, and endpoints begin serving.

Node provisioning can take several minutes depending on cloud provider, images, bootstrap scripts, and machine types. If latency SLOs require sub-minute reaction, relying purely on node autoscaling may fail. Maintain headroom, set appropriate minimum node counts, or trim startup times.

HPA does not guarantee the node autoscaler can expand. Cloud quotas, node-group caps, subnet IPs, instance availability, taints, zones, and PVC topology can block new nodes from provisioning or accepting Pods.

### Observing Node Autoscaling

- Node counts by node group and zone.
- `Pending` Pods due to insufficient CPU/memory or scheduling constraints.
- Duration from scale-up trigger to node `Ready`.
- Node bootstrap failures and cloud quota errors.
- Subnet/CNI IP address capacity.
- Node scale-down delays and Pod draining behavior.
- Pod disruptions, PDBs, and non-evictable workloads.

## 10. Locating the Saturation Knee and Steady Load Region

As offered load rises, throughput initially scales roughly linearly in the low-load zone. Eventually a resource or dependency becomes the bottleneck; beyond that point, throughput flattens, latency climbs steeply, and error rates can surge.

Typical curve:

~~~text
Throughput
  ^
  |                         _________ capacity ceiling
  |                    ____/
  |               ____/
  |          ____/
  |     ____/
  |____/
  +----------------------------------> Offered load
                    ^
                    saturation knee
~~~

The **saturation knee** is the load region where adding offered load drives steep latency growth without proportional throughput gains. Production operations should stay comfortably below the knee, reserving headroom for traffic bursts and node failures.

### Bottleneck Indicators

| Observation | Likely Area to Inspect |
|---|---|
| CPU near limit, rising throttling, rising latency | CPU-bound workload or overly tight CPU limit |
| Low CPU yet high pending requests and latency | Locks, thread pools, connection pools, or slow dependencies |
| Steadily climbing memory over time | Memory leak, unbounded cache, or retained buffers |
| `OOMKilled` as concurrency rises | Working set exceeds memory limit |
| Database connections hit max | Oversized/exhausted connection pools or queries holding connections too long |
| Rising query latency and lock waits | Missing indexes, transactions, lock contention, or storage I/O |
| Continuously growing queue depth | Consumer throughput below arrival rate |
| Rising network retransmissions/drops | CNI, node NIC, MTU, conntrack, or upstream limits |
| Pods `Pending` despite low cluster CPU usage | Requests vs. allocatable, taints, affinity, quotas, or topology |
| HPA adds Pods yet throughput stays flat | Bottleneck sits in a shared dependency or app cannot scale horizontally |

Never diagnose from a single metric. Low CPU may mean the app is waiting on the database; high database CPU may come from queries issued by another service. Use distributed traces and dependency metrics to prove causality.

## 11. Estimating Capacity and Headroom

Capacity must be defined by SLO compliance, not the maximum request count right before a crash.

A practical approach:

1. Step up load to find the peak rate where latency and error rate still pass SLOs.
2. Sustain that rate long enough to confirm zero queue growth or degradation.
3. Repeat across different replica and node counts to measure scaling efficiency.
4. Inject single-Pod or single-node loss under load to validate fault tolerance.
5. Set operating capacity comfortably below the saturation knee.
6. Budget headroom for bursts, rollouts, node maintenance, and dependency slowdowns.

For example, if one replica sustainably handles 40 RPS within SLO and production peak is 240 RPS, simple division yields six replicas. Never set `minReplicas` to exactly six if you also must survive losing a replica, scale-up lag, rollout surge, or uneven load balancing. Size spare capacity explicitly and verify it by test.

### Preliminary Sizing Formula

If one Pod sustains \(C\) requests/second within SLO and peak load is \(P\):

\[
N_{base} = \left\lceil \frac{P}{C} \right\rceil
\]

To maintain a target utilization \(U\) (\(0 < U \le 1\)):

\[
N_{target} = \left\lceil \frac{P}{C \times U} \right\rceil
\]

Treat this strictly as a starting estimate. Per-Pod capacity rarely scales linearly with replica count due to shared databases, caches, networking, and locks. Measure with real replica counts.

Headroom must also account for node failures and rollouts. If the cluster must preserve capacity after losing one node, size against post-failure remaining capacity rather than nominal cluster totals.

## 12. Breaking Down Latency by Stage

End-to-end latency can include:

- Client/network transit to ingress or gateway.
- Gateway routing and TLS termination.
- Queueing before entering an application worker.
- In-application processing time.
- Calls to databases, caches, message brokers, or external APIs.
- Serialization and response transit back to the client.

Traces split timing across spans. If end-to-end p95 climbs while app processing stays flat, the bottleneck may lie at the gateway, network, or downstream dependencies. If pre-handler queueing climbs, worker threads or concurrency caps may be too small.

Record latency from at least two vantage points:

1. Client-side latency: includes network transit and full user-perceived path.
2. Server-side latency: processing time measured at the service boundary.

Never compare the two directly if they use different timeouts, retries, or sampling policies.

### Tail Latency

p99 can surge even while p50 barely moves. Causes often include lock contention, GC pauses, cold caches, retries, queueing, or slow dependency outliers. Tail latency hurts user experience and triggers client retries that amplify load.

When investigating p99:

- Slice metrics by endpoint, tenant, region, and status code.
- Inspect slow trace samples.
- Compare cache-hit vs. cache-miss requests.
- Inspect GC pauses, thread-pool queues, and connection waits.
- Look for retry amplification or timeout chains.
- Check whether specific Pods or nodes exhibit outlier latency.

## 13. Long-Term Stability via Soak Testing

Soak tests hold near-expected load for extended durations to expose issues missed by short runs:

- Memory leaks or unbounded caches.
- File descriptor, socket, or connection leaks.
- Thread leaks and goroutine growth.
- Logs or temporary files filling filesystems.
- Slowly accumulating queue backlogs.
- Expiring certificates/tokens or stale connection pools.
- Compaction, backups, cron jobs, or batch processes competing for resources.
- Continuous autoscaler scale-in/scale-out oscillation.

Track trends hour by hour rather than only final values. If memory climbs steadily under constant throughput and concurrency, investigate before shipping.

## 14. Testing Recovery After Load Drops

When arrival rates fall, the system must drain queues, release connections, and scale back down cleanly. Evaluate:

- How fast do queue age and backlog drain?
- Does latency return to baseline?
- Does HPA scale down too aggressively or oscillate?
- Do terminating Pods complete graceful shutdown cleanly?
- Does the node autoscaler drain nodes without disrupting traffic?
- Do cold caches after scale-in spike latency on the next traffic wave?

Recovery is integral to scalability. A system that survives a burst yet takes hours to clear backlogs or leaves idle nodes stranded fails operational and cost goals.

## 15. Test Result Reporting

A reusable report should document:

| Section | Details |
|---|---|
| Test identity | Date/time, operator, environment, commit, image digest |
| Workload | Endpoint mix, payloads, dataset, arrival model, think time |
| Load profile | Warm-up, ramp-up, steady-state, peak, stress, recovery |
| Platform | Kubernetes version, node types/counts, CNI/CSI, HPA, autoscaler |
| SLIs | p50/p95/p99, success rate, error rate, throughput |
| Saturation | CPU, throttling, memory, node pressure, queues, database connections |
| Scaling | HPA desired/current replicas, Pod startup time, node provisioning time |
| Result | Peak SLO-compliant load and saturation knee |
| Bottleneck | Limiting component backed by metric/trace/log evidence |
| Action | Optimizations, config changes, owners, and retest plan |

Charts should align offered load, achieved throughput, p95/p99 latency, error rate, replica count, node count, and queue depth on a shared timeline so you can tell whether latency rose before or after autoscaling adjusted capacity.

## 16. Common Load Testing Mistakes

**Relying solely on average latency.** Averages hide tail latency. Inspect p95/p99 and per-endpoint distributions.

**Increasing VUs without controlling arrival rate.** Closed models throttle themselves when the system slows down. Pick open or closed models matching real traffic and document explicitly.

**Running tests that are too short.** HPA, node autoscalers, caches, and connection pools may not stabilize. Hold tiers long enough and run separate soak tests.

**Failing to monitor load generators.** Generators can exhaust CPU or VUs before the app, causing artificially capped throughput.

**Measuring only Pod CPU.** Bottlenecks often sit in databases, networks, queues, storage, or connection pools.

**Ignoring startup time.** Unready replicas serve zero traffic. Measure the full interval from scale decision to usable endpoints.

**Testing only with HPA enabled.** Establish a fixed-replica baseline to evaluate scaling efficiency and isolate bottlenecks.

**Not controlling datasets and caches.** Tiny datasets or warm caches yield overly optimistic numbers; use representative test data.

**Skipping recovery checks.** Dropping traffic can leave backlogs, Pod churn, or stranded nodes. Measure time back to steady state.

**Treating peak throughput as production capacity.** Operating capacity must sit safely below the saturation knee with SLO compliance and headroom.

## 17. Recommended Practice Workflow

For a stateless API on Kubernetes:

1. Select a test environment matching production closely and record images/configs/versions.
2. Define latency SLOs, error rate bounds, and forecast peak traffic.
3. Build a representative workload mix of endpoints and datasets.
4. Run a fixed-replica baseline while collecting metrics, traces, and logs.
5. Step up load to locate the highest SLO-compliant tier.
6. Retest with HPA enabled to measure scale-up lag and latency impact.
7. Enable the node autoscaler in a dedicated run to measure node provisioning lag.
8. Run a spike test for burst behavior and a soak test for long-term degradation.
9. Inject single-Pod or single-node loss under controlled load to verify headroom.
10. Drop load and observe queue drain, scale-down, and recovery.
11. Compare results, pinpoint bottlenecks, and recommend capacity/guardrails.
12. Retest after optimizations to verify improvements.

Isolate one major variable per test run so results stay explainable. Changing CPU limits, HPA targets, node types, and database pools simultaneously obscures which change caused the difference.

## 18. Operational Principles

- **Set SLOs before testing:** Define latency percentiles, error rates, and minimum throughput upfront.
- **Model realistic traffic:** Match endpoint mixes, payloads, datasets, and arrival models.
- **Measure both offered load and achieved throughput:** Know both incoming demand and completed work.
- **Track tail latency:** p95/p99 expose degradation hidden by averages.
- **Measure saturation at every layer:** Pods, nodes, app pools, databases, networks, storage, and queues.
- **Measure scale-to-serve time:** From threshold breach until new Pods are Ready and taking traffic.
- **Preserve headroom:** Avoid running near the saturation knee; budget for rollouts and node failures.
- **Verify scale-in and recovery:** Prevent queue backlogs, Pod churn, and scale oscillation.
- **Repeat under controlled baselines:** Fix image, config, data, environment, and load schedule across comparisons.
- **Protect systems during tests:** Cap load, isolate dependencies, and enforce abort triggers.

Evaluating scalability is more than finding the highest possible request rate. The goal is mapping the load region where services keep meeting SLOs, understanding bottlenecks near the saturation knee, and measuring how fast Kubernetes adds capacity. With representative workload models, complete telemetry, and tests covering scale-up, scale-down, and recovery, results give teams solid footing for setting replicas, node headroom, HPA policies, and operational limits.
