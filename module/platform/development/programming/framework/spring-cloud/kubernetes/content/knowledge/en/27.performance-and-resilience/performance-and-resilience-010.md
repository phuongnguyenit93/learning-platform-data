# Measuring Load Capacity Before Scaling Up the Cluster

In the **Performance and Resilience** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson guides measuring the serving capacity of a Spring application on Kubernetes before deciding to add replicas or add nodes. Measurements must cover the business processing path alongside the cost of DiscoveryClient, Spring Cloud LoadBalancer, ConfigMap, Secret, and Configuration Watcher currently in use.

A useful conclusion must answer: **for which workload, versions, and configuration can the system serve how many valid requests within defined latency, error, and resource bounds?** Peak RPS or average cluster CPU alone does not answer that question completely.

After this lesson, you can:

- Design a test with explicit input load, SLOs, and stop conditions.
- Separate limits of the load generator, application, dependencies, worker nodes, and Kubernetes API.
- Measure configuration update and discovery cost as replica count grows.
- Use empirical results to decide between optimization, scaling replicas, or adding nodes.

## 1. Define "Can Handle the Load" Before Running

For this lab, define **SLO-compliant capacity** as the highest verified load over a steady measurement interval that simultaneously satisfies:

1. The load generator actually produces the target load.
2. Business-valid responses meet the required rate.
3. Latency percentiles stay within thresholds.
4. Queues and memory usage do not grow unboundedly.
5. The system still observes, updates configuration, and replaces instances within the chosen budget.

This capacity depends on workload and test conditions. "250 RPS" must accompany API path, data distribution, replica count, dependencies, measurement duration, and pass criteria. A test reading only hot cached data does not represent transactional writes or cold data queries.

Distinguish these quantities:

| Quantity | Meaning in this lesson |
| --- | --- |
| Target load | Intended business iterations started per second |
| Offered load | Iterations actually started at the load generator |
| Completed throughput | Iterations finished per second, including errors |
| Goodput | Business-valid completions per second |
| SLO-compliant capacity | Verified load meeting all criteria |
| Operational headroom | Unallocated capacity reserved for variance or incidents |

Example constructed for this lesson: 200 requests/s completing with 20 requests/s returning errors yields only 180 valid requests/s. If latency of those valid requests exceeds the SLO, you cannot report 180 requests/s as SLO-compliant capacity.

## 2. Look at Both the Business Path and the Control Path

Suppose the test system has `orders` calling `catalog` to compute quotes:

```mermaid
flowchart LR
    G[Load generator] --> I[Ingress or Service]
    I --> O[orders application]
    O --> L[Spring Cloud LoadBalancer]
    L --> C[catalog application]
    C --> D[Data store]

    O -. discovery or cache .-> K[Kubernetes API]
    W[Configuration Watcher] -. watches sources .-> K
    W -. refresh notification .-> O
    K -. instance info .-> L
```

Dashed edges represent logical relationships; they do not mean every business request calls the Kubernetes API, or that LoadBalancer always receives events directly from the API server. Actual paths depend on client, supplier, caches, and configuration.

In this module, separate two load categories:

- **Business load:** HTTP requests, database queries, serialization, queues, connection pools, and Java processing.
- **Kubernetes integration load:** reading or watching resources, cache initialization, discovery, handling instance changes, and configuration notifications.

If adding replicas sharply raises Kubernetes API load, adding worker nodes may not fix the active bottleneck. Conversely, if the application does not use API-based discovery and calls Services via DNS, do not blame every latency issue on Spring Cloud Kubernetes.

Spring Cloud Kubernetes supports LoadBalancer in `POD` and `SERVICE` modes; their target selection paths differ. Record the active mode in the test profile and check it against the exact release before comparing. [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

## 3. Lock Down the Workload and Test Profile

Use a profile detailed enough for someone else to reproduce the measurement:

```text
Application: orders calling catalog
Entry point: test URL through the same ingress type as the target environment
Initial workload: GET /api/quote?sku=SKU-001&qty=1
Semantics: compute quote, no order creation or payment side effects
Expected result: HTTP 200 and JSON containing valid sku and total

Versions: image digest, Java, Spring Boot, Spring Cloud, Kubernetes client
Resources: requests/limits, heap, replicas, node type, Pod placement
Dependencies: versions, dataset, connection limits, retry policy
Kubernetes: watched namespaces, selectors, resource types, LoadBalancer mode
Configuration: ConfigMap/Secret sources, loading mode, refresh mechanism
Telemetry: dashboards, scrape intervals, clocks, and start/end timestamps
```

This is an illustrative application contract, not a built-in Spring endpoint. For a real system, substitute one or more business flows with prepared datasets.

A fixed SKU works well initially to reduce variables. Afterward, run a representative data-distribution test: multiple keys, realistic cache hit/miss ratios, payload sizes, and dependency call rates. If multiple APIs have different SLOs, measure per group; a very fast endpoint can mask a slow one in aggregate numbers.

The configuration profile should capture only details needed for reproduction; never copy Secret contents, tokens, or credentials into reports.

## 4. Set SLOs and Stop Conditions

The table below shows **illustrative lab targets**, not default Spring or Kubernetes SLAs.

| Criterion | Example threshold |
| --- | --- |
| Client-side single quote latency | p95 < 300 ms, p99 < 800 ms |
| Business error rate | < 0.1% of offered iterations |
| Intended iterations dropped before starting | 0 in a capacity-certification run |
| Sustained load duration | At least 10 minutes at each candidate level |
| Test configuration convergence | All target replicas apply final version within 30 seconds |
| Stale instance eviction from new selections | Within defined budget, e.g., 10 seconds from observed endpoint change |
| Resource usage | No OOMs, no abnormal restarts, no continuously growing backlog |

Both convergence budgets must be defined with measurable timestamps. For example, config convergence starts when ConfigMap write succeeds until every replica reports applying it. For instances, distinguish new request target selection from long-lived or in-flight connections.

Define explicit early-stop conditions: sustained errors, backlog exceeding budget, dependency nearing exhaustion, or test impact spilling outside scope. A single tool-level aggregate threshold does not replace operational monitoring and manual stop procedures.

Ten minutes alone does not guarantee statistical confidence. Record sample counts and repeat measurements near boundaries; p99 from too few samples or a single error-free run does not prove rare errors are absent.

## 5. Hold the Baseline Steady Before Scaling

During the first measurement round, keep constant:

- Replica counts and the node pool dedicated to testing.
- Images, JVM flags, requests/limits, and connection pools.
- Network path, workload, dataset, and retry policy.
- Discovery mechanism, caching, and config update strategy.
- Background workloads that could cause resource contention.

In a dedicated test environment, coordinate so HPA, node autoscalers, GitOps, or rollouts do not alter these factors mid-baseline. Do not use manual replica scaling as evidence if another controller immediately reconciles the replica count back.

After a fixed baseline, run a separate round to evaluate autoscaling. The two rounds answer different questions: capacity under fixed configuration vs. ability to add capacity fast enough.

Example container resource configuration in a test:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "768Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

These numbers are illustrative starting points. Account for heap, metaspace, direct buffers, thread stacks, and off-heap memory of the Java process when setting limits.

The scheduler uses resource requests to place Pods. On Linux, CPU limits can cause throttling, while memory pressure exceeding limits can cause OOM kills. Therefore, idle CPU on a node does not rule out container-level throttling. [Manage Resources for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

## 6. Design Test Rounds by Hypothesis

| Round | Held constant | Varied | Question to answer |
| --- | --- | --- | --- |
| Warmup | Application config | Moderate load | Have JVM, pools, and caches stabilized? |
| Step load | Replicas, nodes, dependencies | Load increased in steps | At which level do SLOs begin failing? |
| Soak | One candidate load level | Extended duration | Do memory, queues, or latency drift over time? |
| Scale replicas | Same workload and available nodes | Replicas of one tier | How much goodput does adding replicas yield? |
| Change integration | Same workload, resources | One discovery/cache option | Where does cost drop, and how does freshness change? |
| Controlled churn | One verified passing load | Rollout or config update | Are SLOs maintained and convergence budgets met? |
| Autoscaling | Locked scaling config | Sudden load spike | Does new capacity arrive in time? |

Step load example: 40, 80, 120, then 160 requests/s. Near the limit, narrow step sizes and reconfirm. You do not need to crash the system to locate the violation threshold.

Run warmup separately; never mix it into the capacity-certification window. A ramp stepping through five levels summarized as one aggregate hides whether the final level truly passed.

In the churn round, update a ConfigMap or roll out one Deployment at a time before combining them. If you simultaneously add nodes, tune pools, and change LoadBalancer modes, it becomes nearly impossible to tell which factor drove the result.

## 7. Generating Controlled Load with k6

When testing a specific arrival rate, an open load model prevents new iterations from slowing down just because prior iterations took longer. In a closed model with fixed virtual users, a slow system automatically reduces offered load; remember that when interpreting results. [k6 Open and Closed Models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/).

The example below is the contents of a `capacity.js` script for learners to create in the test environment. Each iteration performs one GET with no script-side retries and no redirects followed, keeping iteration rate close to actual business requests sent.

```javascript
import http from 'k6/http';
import { check } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const baseUrl = (__ENV.BASE_URL || '').replace(/\/$/, '');
const rate = Number(__ENV.RATE || '40');
const preAllocatedVUs = Number(__ENV.PRE_VUS || '50');
const maxVUs = Number(__ENV.MAX_VUS || '200');

if (!baseUrl || !Number.isInteger(rate) || rate <= 0) {
  throw new Error('BASE_URL and a positive integer RATE are required');
}
if (!Number.isInteger(preAllocatedVUs) || preAllocatedVUs <= 0
    || !Number.isInteger(maxVUs) || maxVUs < preAllocatedVUs) {
  throw new Error('Require integer values with 0 < PRE_VUS <= MAX_VUS');
}

const businessFailed = new Rate('business_failed');
const logicalDuration = new Trend('logical_duration_ms', true);

export const options = {
  scenarios: {
    quote: {
      executor: 'constant-arrival-rate',
      rate,
      timeUnit: '1s',
      duration: __ENV.DURATION || '10m',
      preAllocatedVUs,
      maxVUs,
      gracefulStop: '10s',
    },
  },
  thresholds: {
    business_failed: ['rate<0.001'],
    logical_duration_ms: ['p(95)<300', 'p(99)<800'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const startedAt = Date.now();

  const response = http.get(
    baseUrl + '/api/quote?sku=SKU-001&qty=1',
    {
      timeout: '2s',
      redirects: 0,
      tags: { name: 'GET /api/quote' },
    }
  );

  let validBody = false;
  if (response.status === 200) {
    try {
      const body = response.json();
      validBody = body.sku === 'SKU-001'
        && typeof body.total === 'number'
        && Number.isFinite(body.total)
        && body.total >= 0;
    } catch (_) {
      validBody = false;
    }
  }

  const ok = response.status === 200 && validBody;
  check(response, { 'quote returned valid result': () => ok });
  businessFailed.add(!ok);
  logicalDuration.add(Date.now() - startedAt);
}
```

`constant-arrival-rate` schedules iteration starts at the configured rate whenever a virtual user is available. Do not append `sleep()` at the end of an iteration just to pace RPS, as the executor handles pacing. [constant-arrival-rate Executor](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/).

The script measures duration from before the HTTP call until after body validation, including completed error iterations. This is client-observed business iteration latency; it excludes iterations dropped before starting.

Body validation in the example checks only basic payload shape. With a prepared dataset, add exact price and business rule checks. An HTTP 200 with the wrong quote is not a valid success.

Thresholds are the k6 run's pass/fail criteria. With this script, failing any of the three groups fails the run. Aggregate thresholds do not excuse a brief error burst that violates an operational budget. [k6 Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/).

## 8. Running a Session and Verifying the Load Generator

Before running, you need the test application, dataset, contract-compliant endpoint, and k6 installed. `BASE_URL` must be a real URL of the test environment reachable by the load generator. Do not use `kubectl port-forward` as a primary benchmark path and extrapolate results to production ingress.

PowerShell example running a single load level:

```powershell
$env:BASE_URL = 'https://orders.perf.test'
$env:RATE = '80'
$env:DURATION = '10m'
$env:PRE_VUS = '50'
$env:MAX_VUS = '200'

k6 run capacity.js
$runExitCode = $LASTEXITCODE
$runExitCode
```

The domain above is illustrative; substitute the configured URL in your lab environment. Save exit codes and run summaries. Run warmup separately beforehand, then repeat the command for each chosen load level; stop stepping up once criteria fail.

Monitor the load generator machine too: CPU, memory, sockets, bandwidth, DNS resolution time, and active virtual users. If the generator shares a node with the application, its resource usage becomes part of the test and can skew measurements.

With an arrival-rate executor, `dropped_iterations` rises when no free VU is available to start a new iteration. Causes can be too few VUs allocated or a slow application holding VUs too long; do not automatically blame every dropped iteration on application bugs. [Dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/).

If you target 200 requests/s yet only ~150 requests/s are actually sent, that run does not prove the system handles 200 requests/s. Identify the bottleneck, size the generator appropriately, and retest. Raising VUs also requires checking generator capacity, not just bumping a numeric cap.

Distinguish k6 timings: `http_req_duration` covers HTTP sending, waiting, and receiving, excluding initial connection setup time. It can differ from `logical_duration_ms` in the script and from server-side timers. Never merge these percentiles into one number. [k6 Built-in Metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/).

## 9. Collecting Metrics Across Every Layer

`kubectl top` or a single aggregate CPU graph alone cannot pinpoint bottlenecks. Align the exact same time window across layers:

| Layer | Data to collect | Signs to investigate |
| --- | --- | --- |
| Load generator | Target vs. offered load, business errors, percentiles, dropped iterations | Unable to sustain target load or client saturated |
| Ingress and network | RPS, errors, upstream latency, connections, bandwidth | Connection limits or queuing at the edge |
| Spring/JVM | CPU, throttling, heap/non-heap, GC, threads, queues | CPU throttled, long GC pauses, saturated pools, or growing memory |
| HTTP client and database | Active/pending connections, timeouts, calls per business iteration | Dependency or connection pool saturation |
| Pod and node | Restarts, OOM, Pending, node pressure, Pod placement | Resource scarcity or scheduling constraints |
| Kubernetes integration | API reads, LIST latency, watches/reconnects, convergence lag | Discovery or recovery load scaling with replicas |
| Refresh path | Target count, notification count, errors, apply duration | Excessive fan-out or replicas failing to apply config |

Quick observation commands in the lab environment:

```powershell
kubectl -n perf-lab get deployment orders catalog
kubectl -n perf-lab get pods -o wide
kubectl -n perf-lab top pods --containers
kubectl top nodes
kubectl -n perf-lab get hpa
kubectl -n perf-lab get events --sort-by=.metadata.creationTimestamp
```

The `top` commands require an active Metrics API. They provide only snapshots; to catch brief throttling or GC pauses, use time-series data at adequate resolution.

When authorized, collect API server metrics or equivalent platform telemetry. Exact metric names, labels, and access depend on version and managed environment. Never widen the application ServiceAccount's permissions solely to run benchmarks. [Kubernetes System Component Metrics](https://kubernetes.io/docs/concepts/cluster-administration/system-metrics/).

For the API server, separate WATCH stream openings from event counts flowing through streams; those two quantities are not equivalent. Also separate short request latency like LIST from long-lived WATCH hold duration. Comparing unsegmented aggregate latencies leads to wrong conclusions.

## 10. Reading Histograms and Error Rates Properly

The examples below assume the application exports classic histograms `http_server_requests_seconds_bucket`, counter `http_server_requests_seconds_count`, common tag `application="orders"`, and URI template `/api/quote`. Verify exact metric names and labels before using; buckets do not appear automatically just because a timer exists.

Server-observed RPS:

```promql
sum(
  rate(http_server_requests_seconds_count{
    application="orders",
    uri="/api/quote"
  }[2m])
)
```

Server-side p95 in seconds:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      application="orders",
      uri="/api/quote"
    }[2m])
  )
)
```

Server-side HTTP 5xx rate:

```promql
sum(
  rate(http_server_requests_seconds_count{
    application="orders",
    uri="/api/quote",
    status=~"5.."
  }[2m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    application="orders",
    uri="/api/quote"
  }[2m])
)
```

Never average per-Pod p95 values to produce a system-wide p95. With classic histograms, sum compatible bucket rates first and then compute the quantile; the result still depends on bucket boundaries and remains an estimate. [Prometheus Histograms and Summaries](https://prometheus.io/docs/practices/histograms/).

The 5xx rate excludes business errors inside 200 responses, HTTP 429s, or requests failing before reaching the server. Thus it is a diagnostic signal, not a replacement for client-side `business_failed`. Use identical measurement windows when comparing; never treat a one-minute p95 and a full-session p95 as interchangeable.

Bound metric label cardinality. Use URI templates or stable flow names; never add individual SKUs, request IDs, UIDs, or Secret values as labels.

## 11. Measuring Spring Cloud Kubernetes Overhead Separately

### 11.1. Discovery and Instance List Caching

For each configuration, measure requests to the Kubernetes API or DiscoveryServer per unit of goodput, while also verifying instance list freshness.

Checklist of questions to answer:

- Does `DiscoveryClient.getInstances()` read from local cache or perform I/O on the active code path?
- How many cache layers sit in the supplier chain?
- Are more namespaces or Services being watched than necessary?
- When an instance leaves the endpoint set, how quickly do new requests stop selecting it?
- When the client hits errors, do retries multiply discovery lookups or downstream calls?

Spring Cloud LoadBalancer has caching settings, including `spring.cloud.loadbalancer.cache.ttl` and `spring.cloud.loadbalancer.cache.enabled`. Inspect what caching DiscoveryClient already performs before adding or removing another cache layer. [Spring Cloud LoadBalancer Caching](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html#spring-cloud-loadbalancer-caching).

Never raise TTL just to make RPS look nicer while ignoring stale instance selection. A passing configuration must satisfy both performance and convergence budgets.

DiscoveryClient docs provide namespace selection and Service filtering; catalog watch also has its own heartbeat mechanism. Measure the exact deployed implementation rather than treating every "watch" as an identical Kubernetes stream. [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

### 11.2. ConfigMap, Secret, and Configuration Watcher

Introduce a non-sensitive test config change while the system runs at a verified load level. Attach a business version such as `demo.version=v2`, then measure when each replica confirms it has applied it. Never use Secret contents to generate load-test logs or charts.

For the test, define:

```text
T_apply(replica) = timestamp when replica confirms new version active
                  - timestamp when config source write succeeded
```

Report the slowest replica and any un-updated replicas, not just the average. If the config change causes applications to reinitialize pools, also measure latency and errors during that window.

Configuration Watcher can notify via HTTP refresh or Spring Cloud Bus; different transports carry different costs. If sources are volume-mounted files, include file propagation delay and application reload time. [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

### 11.3. Amplified Load When Scaling Replicas

The expressions below are **this lesson's estimation model**, valid only under the stated assumptions:

```text
Assume each process holds a separate watch
per resource type and per namespace:

stream count ≈ process count × resource type count × namespace count

Assume each update requires one notification
to every target replica:

expected notifications/second
    ≈ updates/second × target replica count
```

Hypothetical example: 20 processes, 3 resource types, and 2 namespaces produce roughly 120 streams if the implementation is actually structured that way. An informer using a different scope or a centralized watcher changes the result; inspect actual open connections.

Every initialization or relist also incurs cost proportional to object counts and payload sizes. Therefore, test both rollouts and a controlled reconnect wave; steady-state overhead does not represent simultaneous cache construction by many clients.

### 11.4. Choose Features Based on Need

Design a comparison around a clear hypothesis: narrow namespaces, remove unused config sources, tune one cache layer, or change target selection to match architecture. Hold all other factors constant.

If testing Service DNS calls instead of a discovery path, document the network path, balancing behavior, and metadata requirements that changed. Comparing RPS alone is insufficient to declare two options equivalent.

Similarly, polling is not inherently cheaper than watching. Frequency, source count, process count, response size, and change rate determine actual cost.

## 12. Reading an Illustrative Results Table

The table below uses **hypothetical figures to practice reasoning**, not product benchmarks. `catalog`, dataset, and nodes stay constant. Each row records the highest confirmed passing load; the next tested step violated at least one criterion.

Configuration A performs frequent network reads on the discovery path. Configuration B changes only instance-list caching at the identified supplier; the freshness budget was re-verified.

| Config | orders replicas | Achieved load, req/s | Client p95 | Client p99 | Business errors | Short API reads/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 1 | 85 | 190 ms | 520 ms | 0.02% | 86 |
| A | 2 | 160 | 240 ms | 680 ms | 0.03% | 162 |
| A | 3 | 210 | 285 ms | 790 ms | 0.04% | 215 |
| B | 3 | 270 | 260 ms | 730 ms | 0.03% | 7 |

Assume every row delivered full target load, passed its soak test, and showed no growing backlog. For B specifically, instance eviction time was verified at 7.2 seconds and slowest config apply at 18 seconds, both within example budgets.

Conclusions permitted from this table:

- Under A, adding replicas improves capacity, though sub-linearly.
- Under B, the same replica count and node pool verified higher capacity.
- The sharp drop in API reads supports the hypothesis about the discovery path.
- Results still apply only to the tested workload and configuration profile.

There is not enough evidence to claim 270 req/s is an absolute ceiling, or that all workloads improve by the same ratio. If tested levels were 270 and 300, the exact threshold lies somewhere between them and needs finer measurement.

Replica scaling efficiency within the same configuration A can be estimated as:

```text
E(n) = Q(n) / (n × Q(1))

E(2) = 160 / (2 × 85) ≈ 94%
E(3) = 210 / (3 × 85) ≈ 82%
```

This is a ratio of measured SLO-compliant capacity, not CPU utilization. Do not use A's single-replica baseline to state B's scaling efficiency; B needs its own baseline to use this formula.

At each critical level, run repeated trials and record variance. You can conservatively use the lowest verified passing run for planning, without calling it a statistical confidence interval unless proper statistical analysis was performed.

## 13. Turning Results into a Serving Budget

Suppose after verification rounds, you adopt `Q_verified = 270` req/s for configuration B. The team chooses 75% utilization for normal capacity planning:

```text
Q_plan = Q_verified × U
       = 270 × 0.75
       = 202.5 req/s
```

`U = 0.75` is an illustrative policy to tune based on traffic volatility, scale-out time, and service criticality. If forecasted demand is 180 req/s, configuration B suffices for normal planning under this assumption; A at 210 req/s yields a plan level of only 157.5 req/s.

That still does not prove tolerance for losing a Pod or a node. Re-measure with reduced capacity or during a rollout, and verify remaining capacity still meets SLOs. Normal headroom and failure tolerance are two separate conditions that must be proven individually.

You can sanity-check concurrency using Little's Law:

```text
L ≈ λ × W

If steady system throughput is 180 req/s
and average time inside the measured scope is 0.15 s:
L ≈ 27 concurrent requests inside that scope
```

Use the exact same system boundary and steady-state window for `λ` and `W`. Never substitute p95 for the mean and treat the product as optimal connection pool size. Pool sizing also depends on dependency call ratios, connection hold times, queuing, and sharing.

Also track downstream calls per business request. If one iteration makes two `catalog` calls and each retries, raising ingress RPS can drive far more downstream load than ingress RPS alone suggests.

## 14. Distinguishing Replica Scaling, HPA, and Node Scaling

HPA adjusts replica count from configured metrics. With CPU utilization, the denominator relates to the workload's CPU requests; it is not whole-node CPU percentage. For example, a 500m request with a 60% target corresponds to ~300m in the relevant container utilization calculation, though actual scaling decisions depend on metric aggregation and controller behavior. [Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/).

Node autoscaling addresses Pod placement demand according to scheduling constraints and autoscaler configuration. Unschedulable Pods are a signal to investigate; read the exact reason before assuming adding nodes will fix it. [Node autoscaling](https://kubernetes.io/docs/concepts/cluster-administration/node-autoscaling/).

Decision table for the test:

| Evidence | Next direction |
| --- | --- |
| Container throttled while node has spare resources | Inspect requests/limits and app CPU path; re-measure before adding nodes |
| One Pod saturated, adding replicas proven to help, nodes have space | Scale replicas or tune HPA appropriately |
| Needed replicas unschedulable due to lack of fitting resources | Plan adding or changing node types and re-verify |
| Pending due to affinity, taints, quotas, or storage constraints | Fix the specific constraint; arbitrary new nodes may not help |
| Database pool full, total connections scale with replicas | Address dependency and pool budgets first |
| API LIST/reads surge, app waits on discovery | Measure and optimize discovery/cache/scope path |
| Low CPU while HTTP client queues grow | Investigate I/O, pools, and dependencies |
| Generator drops many iterations | Verify generator capacity and why VUs are held |
| New config fails to reach all replicas | Investigate refresh path, RBAC, and config sources; do not judge capacity from RPS alone |

One side calculation required before scaling replicas:

```text
Total potential database connections
    = replica count × pool limit per replica

8 replicas × 20 connections = 160 connections
```

If the database budget permits only 100 connections from this application, adding replicas can shift or worsen the bottleneck. Also include other applications, surge Pods during rollouts, and administrative connections.

For nodes, summing requests is only step one, not proof of schedulability. From `node.status.allocatable`, subtract DaemonSet and other workload requests, then preserve chosen headroom. Do not subtract system reservations already excluded from `allocatable` a second time.

Hypothetical example: each node has 2.5 CPU and 5 GiB remaining for the test group; six Pods each requesting 0.5 CPU and 0.75 GiB need 3 CPU and 4.5 GiB total. Aggregate math suggests at least two nodes of that type. Yet if a hard constraint allows only one Pod from this group per node, six matching nodes are required. Total CPU/RAM alone does not capture topology, IPs, volumes, or max Pod limits.

## 15. Measure When New Capacity Actually Becomes Usable

Once you have a baseline, run an autoscaling test with locked caps and scope. Record these timestamps:

```text
t0: demand rises past the configured threshold
t1: controller raises desired replica count
t2: Pod is scheduled
t3: application passes readiness
t4: new requests are actually distributed to the new capacity
t5: latency and errors return within budget
```

Measure `t4 - t0` and `t5 - t0` to learn capacity wait time and impact duration. Phases can overlap; do not mechanically sum individual durations and call that real elapsed time.

In a Spring application, JVM startup, loading ConfigMaps/Secrets, building discovery caches, opening connection pools, and updating instance lists can all sit on the critical path to usable capacity. A Pod just turning `Ready` does not automatically prove traffic is balanced evenly or caches are warm.

If load spikes faster than scaling time, you need reserve headroom, pre-scaling, or appropriate load shedding. Adding nodes after violating SLOs does not erase the earlier error window.

Re-measure with a controlled config update or rollout at expected load. Confirm health probes do not trigger cascading restarts and refreshes do not leave replicas unable to serve for too long.

## 16. Verifiable Test Report

A test report can follow this structure:

```text
Session ID and timestamp:
Image/JVM/Spring/Kubernetes client versions:
Workload, dataset, network path:
Replicas, nodes, requests/limits, Pod placement:
Dependencies and connection budgets:
Discovery, cache, scope, config sources:
SLOs, stop conditions, warmup/measurement durations:

Target / offered / goodput load:
Client p95 / p99 and sample count:
Business errors, timeouts, HTTP 429/5xx:
Dropped iterations and generator status:
CPU, throttling, memory, GC, pools, backlogs:
API reads, watch/reconnects, LIST durations:
Instance and config convergence times:

Highest verified level and next failing level:
Repeatability runs and variance:
Results during rollout or partial capacity loss:
Bottleneck hypothesis and evidence:
Selected change and scope limits of conclusion:
Post-change verification plan:
```

From the illustrative table, a sound conclusion is: "Configuration B with three replicas achieved 270 req/s on the quote flow under test conditions; a normal operating budget of 202.5 req/s covers the forecasted 180 req/s demand. No additional nodes are needed for the measured normal conditions; failure capacity loss and representative workloads still require verification before finalizing deployment."

Never turn such a conditional conclusion into "the cluster handles all workloads at 270 RPS." Evidence must stay bounded to the exact scope measured in the test.

Self-check questions:

- If p95 is low yet the generator dropped 10% of iterations, can you declare the system met target load?
- If node CPU is low while containers are throttled, what should you inspect before adding nodes?
- Why can adding replicas overload the Kubernetes API or database?
- Instance list caching improves RPS, yet stale Pod eviction exceeds budget: does that configuration pass?
- Does a steady run with all replicas healthy prove tolerance for losing a node?
- Which timestamps tell you autoscaling added usable capacity in time, rather than merely seeing Pod counts rise?
