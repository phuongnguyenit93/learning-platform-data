# Distinguishing Instance Ratio from Actual Traffic Ratio

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, Canary is the strategy of exposing a new version to a small portion of traffic before expanding to all users. When configuring Canary, teams often see two numbers: the number of instances or Pods running the new version, and the percentage of traffic sent to the new version. These two numbers are related, but they are not synonymous.

For example, if there are two canary Pods and eight stable Pods, the canary instance ratio is 20%. That does not guarantee that exactly 20% of actual requests go to canary. Each Pod may handle a different request volume; connections may be long-lived; sessions may be pinned to a backend; and the distribution mechanisms of a Service, ingress, or service mesh may select backends at different layers. To bound release risk by user or request percentage, you must understand the routing mechanism and measure actual ratios at the exact layer you need to control.

This lesson helps learners distinguish instance ratio, connection ratio, request ratio, and byte ratio; calculate expected ratios under various conditions; identify factors that skew distribution; configure weighted routing on Kubernetes or cloud; and verify Canary via metrics rather than Pod counts alone.

Among the four strategies in this module, Recreate replaces versions by stopping then recreating, Rolling Update replaces groups of instances, Blue-Green switches traffic between two environments, and Canary limits exposure to the new version to a portion of traffic or a user group. With Canary, understanding how instance ratio differs from traffic ratio is essential for controlling risk, downtime, and resources while gradually expanding release scope.

## 1. Four different ratios to distinguish

When saying "10% Canary", first specify 10% of which quantity. The following metrics are not interchangeable:

| Quantity | Calculation | Question answered |
|---|---|---|
| Instance ratio | Canary instances / total instances | How many Pods or VMs run the new version? |
| Connection ratio | Connections assigned to canary / total connections | How many connections are established to the new version? |
| Request ratio | Requests to canary / total requests | How many requests are processed by the new version? |
| Byte ratio | Ingress/egress bytes via canary / total bytes | How much network data passes through the new version? |

For example, two canary Pods might account for only 20% of total Pods yet receive 45% of requests if each canary Pod processes more requests than a stable Pod. Conversely, two canary Pods might receive only 5% of requests if their load is much lower. The byte ratio can also diverge from the request ratio: a handful of large file-download requests can consume most of the bandwidth.

Therefore, when writing a release plan, do not simply write "10% canary" without defining whether that means 10% of Pods, new connections, requests, users, or bytes. To limit user impact, request ratio or user ratio is usually more useful than instance ratio; to protect bandwidth, also monitor bytes and throughput.

## 2. Instance ratio only reflects capacity placement

The instance ratio is calculated as:

\[
R_{instance}=\frac{N_{canary}}{N_{stable}+N_{canary}}\times 100\%
\]

Where `N_canary` is the number of Pods or instances running the new version, and `N_stable` is the number of instances running the stable version.

For example, with two canary Pods and eight stable Pods:

\[
R_{instance}=\frac{2}{2+8}\times 100\%=20\%
\]

The 20% figure states that one-fifth of the instances are running the new version. It is useful for estimating resources, replica counts, capacity, and workload allocation. However, it does not tell you exactly how requests are distributed.

The instance ratio approaches the request ratio only when multiple conditions hold simultaneously: Pods have equivalent capacity, load is distributed fairly evenly, each Pod handles a similar request rate per unit time, there is no significant session affinity, and the routing mechanism picks backends sufficiently independently between requests. In real systems, these assumptions rarely hold completely.

## 3. Request ratio depends on per-instance load

If Pods process differing numbers of requests, the request ratio no longer equals the Pod ratio. It can be estimated by group throughput:

\[
R_{request}=\frac{N_{canary}\times \lambda_{canary}}
{N_{canary}\times \lambda_{canary}+N_{stable}\times \lambda_{stable}}\times 100\%
\]

Where `λ` is the average number of requests each instance handles over the same time interval. This formula assumes instances within each group have comparable throughput; when individual Pod loads vary widely, sum the measured requests of each Pod rather than relying on averages.

**Example 1 — low canary Pod share but high request share.** There are eight stable Pods, each handling 100 requests/second; two canary Pods, each handling 300 requests/second.

- Stable: \(8\times100=800\) requests/second.
- Canary: \(2\times300=600\) requests/second.
- Total: 1,400 requests/second.
- Canary request ratio: \(600/1,400\approx42.9\%\).

The instance ratio is only 20%, yet the actual request ratio in this example is roughly 42.9%. If the team assumes "two out of ten Pods means 20% traffic", they will underestimate user exposure to the new version.

**Example 2 — instance ratio higher than request ratio.** There are eight stable Pods, each handling 100 requests/second; two canary Pods handle only 20 requests/second each.

- Stable: 800 requests/second.
- Canary: 40 requests/second.
- Canary request ratio: \(40/840\approx4.8\%\).

In this case, 20% of instances receive only about 4.8% of requests. Causes may include canary receiving fewer connections, uneven load, Pods warming up, or requests being rejected/timing out before being counted as successful.

These examples show that replica ratio is not an accurate tool for controlling user scope. It mainly describes deployed capacity; routing and telemetry reveal where traffic is actually going.

## 4. How do backend distribution mechanisms affect ratios?

### 4.1. Kubernetes Service and EndpointSlice

A Kubernetes Service selects Pods via a label selector. EndpointSlice stores the corresponding endpoint details. When stable and canary are both selected by one Service, the cluster dataplane distributes connections across eligible serving endpoints.

A standard Service has no request weight field like `stable: 90`, `canary: 10`. Grouping both Pod sets under the same selector generally gives the group with more endpoints a higher selection probability at the connection/backend layer, but this is no guarantee that the same ratio holds for HTTP requests or users.

Example Service configuration selecting both groups:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
spec:
  selector:
    app: checkout
  ports:
    - port: 80
      targetPort: 8080
```

If both stable and canary Pods carry `app: checkout`, both groups become endpoints. Endpoint count then influences connection distribution. However, if a single HTTP keep-alive connection sends hundreds of requests, all requests on that connection may continue going to the same backend. Thus, request ratio can diverge from endpoint ratio.

To measure accurately, inspect actual endpoints and request metrics tagged by version. Do not mechanically infer traffic ratio from Pod counts or endpoint counts.

### 4.2. L4 and L7 routing

The difference between L4 and L7 is critical:

- **L4 (transport):** load balancers usually pick a backend based on TCP/UDP flows or connections. Once a connection is bound to a backend, multiple HTTP requests over that connection may keep hitting that backend.
- **L7 (application):** proxies understand HTTP or application protocols and can select backends per request, route, header, cookie, or weight. Exact enforcement still depends on connection pools, retries, and product features.

L7 weighted routing is usually better suited when distributing by request ratio. Still, verify the algorithm of your ingress controller or service mesh: some policies pick backends per request, some use sticky sessions, and some apply weights at the upstream connection level. Read the documentation of your deployed implementation and measure empirically before trusting configured numbers.

### 4.3. Weighted routing

With weighted routing, the team assigns weights to each backend. For instance, stable gets weight 90 and canary gets weight 10. Total weight is 100, giving canary an expected selection share of 10% provided routing operates by weight and request volume is sufficient.

Example using Kubernetes Gateway API `HTTPRoute`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout
spec:
  parentRefs:
    - name: public-gateway
  rules:
    - backendRefs:
        - name: checkout-stable
          port: 80
          weight: 90
        - name: checkout-canary
          port: 80
          weight: 10
```

The two Services `checkout-stable` and `checkout-canary` point to separate Pod sets. The Gateway receives requests and picks a backend by weight. Exact capabilities and behavior depend on the Gateway implementation; verify controller support for the Gateway API version, route status, and runtime behavior.

A 90/10 weight represents an expected probability or distribution ratio under the routing mechanism, not a guarantee that every one-minute window will have exactly 90% and 10% of requests. With low request volume, random variance is high; with session affinity or connection reuse, observed figures can drift further.

## 5. Why do configured ratios and actual ratios diverge?

Many factors cause actual request or user ratios to differ from instance ratios or configured weights:

| Factor | Impact | How to check or mitigate skew |
|---|---|---|
| Uneven load across Pods | Some Pods receive or process more requests | Measure requests/second, concurrency, and latency per Pod/version |
| Keep-alive / connection pooling | Multiple requests reuse one connection to the same backend | Track both new connections and requests; check timeouts and pools |
| Sticky session / session affinity | A user or session is pinned to one version | Measure by user/session; verify cookie scope or affinity timeout |
| Long-lived requests or streaming | One connection holds resources long and creates skewed load | Track active connections, request duration, streams, and bytes |
| Retries | One logical request creates multiple upstream attempts; retries may hit another backend | Distinguish logical requests from upstream attempts and retry counts |
| Timeouts / early errors | Failed requests may be counted differently by client, proxy, and server | Compare metrics across ingress, application, and client; align denominators |
| Autoscaling | Stable/canary Pod counts change with load | Record replicas over time rather than concluding from one snapshot |
| Readiness and rollout | Non-Ready Pods get no traffic; endpoints change mid-window | Track EndpointSlices and Pod Available timestamps |
| Locality / zone routing | Traffic may prefer same-zone or same-node endpoints | Analyze by zone, topology, and locality policy |
| Heterogeneous traffic | One user group generates more requests or heavier load than another | Analyze by user cohort, route, and business flow |

Sticky sessions are a common example. If 10% of sessions are assigned to canary, the request ratio may exceed 10% if those sessions are more active, or fall below 10% if they are quieter. User ratio, session ratio, and request ratio are three separate metrics.

Retries must also be interpreted carefully. A user request might fail on canary and be retried by the proxy onto stable. If dashboards only count successful responses at the backend, canary's share looks lower; if they count upstream attempts, canary's share may look higher due to retries. Clearly define whether you are measuring logical requests, attempts, successful requests, or total traffic.

## 6. Choosing the right denominator for your Canary goal

No single ratio answers every question. Choose metrics based on what you need to control:

| Goal | Ratio to monitor | Why |
|---|---|---|
| Limit users exposed to new version | Ratio of users or sessions assigned to canary | One user can send many requests; request ratio does not directly reflect affected headcount |
| Limit requests hitting new version | Ratio of logical requests per backend/version | Reflects the portion of application requests processed by new code |
| Control connections to backends | New connection and active connection ratios | Useful for long-lived protocols or streaming workloads |
| Protect bandwidth | Ingress/egress byte ratio | A few large requests can dominate network capacity |
| Protect processing capacity | Requests/second, concurrency, CPU, memory, and queue lag | Shows real load and pressure on canary |
| Evaluate release quality | Error rate, latency, and business metrics per version | Indicates whether canary degrades quality |

For instance, if the goal is testing a feature with at most 5% of users, assign stable cohorts by user ID or session ID, then measure the actual ratio of unique users receiving the new version. If the goal is testing request-handling capacity, measure requests/second and concurrency per backend. Setting a 5% weight on the load balancer does not necessarily cap unique users at 5%, since one person can open multiple connections or rotate sessions.

## 7. Measuring and verifying actual ratios

A reliable measurement process requires version identifiers and consistent measurement points.

### 7.1. Tagging versions

Each response or metric should carry labels like `service`, `version`, `environment`, `route`, and `zone`. Avoid high-cardinality values such as user ID as labels in aggregated metrics systems; use logs or traces to inspect specific cohorts.

Example application metrics distinguishing request counts by version:

```text
http_requests_total{service="checkout",version="stable",status="200"} 92000
http_requests_total{service="checkout",version="canary",status="200"} 8000
```

Looking only at those two successful-response groups over the same window, canary accounts for 8% of 100,000 successful requests. However, if there are errors, retries, or canceled requests, include them in the measurement as appropriate for your goal. This example does not represent all logical requests if the metric only increments on success.

### 7.2. Calculating the observed ratio

With version-tagged request counters over the same time window:

\[
R_{canary}=\frac{Requests_{canary}}
{Requests_{canary}+Requests_{stable}}\times100\%
\]

Suppose over five minutes there are 8,000 requests to canary and 92,000 requests to stable:

\[
R_{canary}=\frac{8,000}{8,000+92,000}\times100\%=8\%
\]

If weighted routing is configured for 90/10 yet you observe 8%, check whether sample size is large enough, whether session affinity or connection reuse is active, whether other routes share the same metric, and whether the denominator omits errors or retries. Do not immediately conclude the controller is broken from a single short window.

### 7.3. Comparing across multiple measurement points

Cross-check at least three points:

1. **Gateway/Ingress:** which backend requests were routed to, plus weights and retries.
2. **Application:** which version actually processed the request, what status was returned, and how long it took.
3. **Client or business layer:** whether the logical request succeeded or failed, and which users/sessions were affected.

If numbers diverge across the three layers, investigate retries, timeouts, canceled requests, caches, internal routes, and metric naming. A single dashboard may not capture the entire request lifecycle.

## 8. Canary ramp-up workflow

An illustrative progression might start at 1%, then step through 5%, 10%, 25%, 50%, and 100%. These are example milestones, not mandatory standards. Each step requires an observation period long enough to gather adequate samples and check key indicators.

Before increasing the percentage:

- Verify the actual request or user ratio is close to the target.
- Ensure sample count is large enough to evaluate; 10 requests cannot prove a 1% error rate.
- Compare error rate, p95/p99 latency, saturation, and business metrics between canary and stable.
- Check that canary is not overloaded despite handling a small request share.
- Confirm data, messages, and side effects remain compatible with stable while both versions run concurrently.

If a metric breaches its threshold, stop ramping, shift traffic back to stable per the runbook, and investigate. For severe errors such as data corruption, data leaks, or faulty transactions, do not wait for the observation window to finish before stopping.

```mermaid
flowchart TD
    A[Deploy canary at small ratio] --> B[Measure instances, requests, users, and bytes]
    B --> C{Actual ratio matches target?}
    C -- Not yet --> D[Check routing, affinity, retries, and metrics]
    D --> B
    C -- Yes --> E[Compare errors, latency, and business metrics]
    E --> F{Thresholds met?}
    F -- No --> G[Halt ramp, shift traffic to stable]
    F -- Yes --> H[Increase share per checkpoint]
    H --> B
```

## 9. Practice example: two canary Pods do not equal 20% of requests

Suppose the `checkout` service has eight stable Pods and two canary Pods. A single Service selects all ten Pods. The operator sees a 20% canary instance ratio and predicts a 20% request ratio.

After deployment, five-minute metrics show:

| Metric | Stable | Canary | Total |
|---|---:|---:|---:|
| Pod count | 8 | 2 | 10 |
| Pod ratio | 80% | 20% | 100% |
| Successful requests | 72,000 | 28,000 | 100,000 |
| Successful request ratio | 72% | 28% | 100% |

Canary makes up only 20% of instances yet receives 28% of successful requests. The team must check whether canary Pods have higher processing throughput, whether stable holds many long-lived keep-alive connections, or whether endpoint distribution is skewed by session affinity. If canary receives unexpectedly high load, it may overload and test results will no longer reflect the planned 20% level.

The team switches to two separate Services and configures 90/10 weighted routing at the Gateway. After sufficient samples, gateway metrics record 10.1% of requests sent to canary; application metrics record 9.8% of requests processed at canary. The small discrepancy can stem from retries, timeouts, or canceled requests. The team verifies metric definitions and accepts variance within pre-set tolerances.

If the actual requirement is capping user exposure to the new version at 10%, the team must also assign stable cohorts by user/session and measure unique user counts. 90/10 weighted request routing does not guarantee exactly 10% of unique users.

## 10. Checklist before claiming "10% Canary"

- [ ] Specified whether 10% refers to instance, connection, request, user/session, or byte ratio.
- [ ] Identified the routing point: Service, L4 load balancer, ingress, Gateway API, or service mesh.
- [ ] Verified whether weights apply per connection or per request and whether sticky sessions are enabled.
- [ ] Separated stable and canary Services/backends when explicit weighted routing is needed.
- [ ] Version-tagged metrics using consistent time windows and denominators.
- [ ] Able to distinguish logical requests, upstream attempts, retries, errors, and successful requests.
- [ ] Measured actual ratios at both gateway and application; measured user ratio separately if limiting user exposure.
- [ ] Checked for uneven load, connection reuse, long-lived requests, locality, and autoscaling.
- [ ] Gathered enough samples and observation time before increasing the ratio.
- [ ] Defined stop thresholds, traffic-revert actions, and rollback owner.

Instance ratio indicates how much capacity the team deployed for the new version. Traffic ratio indicates how many requests, connections, or bytes the system actually sends to it. Safe Canary releases require defining the exact quantity to bound, controlling it at the right routing layer, and verifying with real measurements before every ramp-up step.
