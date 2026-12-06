# Verifying Actual Traffic Using Versioned Metrics and Traces

**Chapter: Traffic Routing**

This lesson belongs to `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. In Rolling Update, Blue-Green, and Canary strategies, routing configuration describes where the system *intends* to send traffic. To know which version is actually serving users, operations teams must reconcile configuration against data-plane telemetry: access logs, metrics, traces, and endpoint states.

A Canary rule configured for 10% does not by itself prove 10% of requests reach the new version. Sticky sessions, retries, long-lived connections, header-based rules, health-check traffic, or upstream failures can cause actual ratios to diverge from configured weights. This lesson explains how to identify which version served a request, measure traffic share, diagnose skew, and trace a request across routing layers.

## 1. Desired Weight Differs from Observed Traffic Share

Distinguish two concepts:

- **Desired weight:** the ratio or rule an operator configures on a router, Ingress, service mesh, or cloud load balancer.
- **Observed traffic share:** the percentage of actual requests or attempts recorded at each version's backend within a time window.

For example, a 10% Canary configuration may sit as weight 10 at the gateway. Yet if a subset of users is cookie-pinned to Canary, their requests might generate 18% of total request volume. Conversely, if Canary errors out and the proxy retries to Stable, requests hitting Stable rise even though initial routing decisions stayed unchanged.

Therefore, observe both sides:

| Data Source | Question Answered |
| --- | --- |
| Route config / desired weight | How was the system instructed to distribute traffic? |
| Gateway access logs | Which requests did the gateway receive, which upstream did it pick, and did it retry? |
| Backend access logs | Which version actually received and processed the request? |
| Per-version request metrics | How are volume, errors, and latency distributed? |
| Distributed traces | Which services, routes, and versions did a request traverse? |
| EndpointSlice / target health | Which backends are eligible to accept traffic? |

Never rely solely on control-plane config to conclude traffic shifted correctly. Nor rely on an aggregated dashboard lacking version labels to sign off on a Canary.

## 2. Identifying Which Version Served a Request

Every request needs telemetry identifying the handling version. Signals can come from:

- Pod labels or metadata.
- Image digest or release ID attached to the workload.
- Version fields in application logs.
- OpenTelemetry resource attributes.
- Upstream cluster or target ID logged by the gateway.
- Diagnostic headers returned by backends in test environments.

Example access log record:

~~~json
{
  "timestamp": "2026-11-30T10:15:20.125Z",
  "request_id": "req-7f9a",
  "route": "catalog-read",
  "upstream_cluster": "catalog-green",
  "service_version": "3.2.0",
  "status_code": 200,
  "duration_ms": 42,
  "retry_count": 0,
  "region": "ap-southeast-1"
}
~~~

Essential fields:

| Field | Purpose |
| --- | --- |
| `timestamp` | Group events into matching time windows |
| `request_id` / `trace_id` | Correlate gateway logs with backend logs |
| `service_name` | Identify the service |
| `service_version` / `release_id` | Identify the release version |
| `route` / `http.route` | Distinguish business flows |
| `upstream_cluster` / `target` | Identify the backend chosen by the router |
| `status_code` | Assess request outcome |
| `duration` | Measure latency |
| `retry_count` / `response_flags` | Spot retries or routing failures |
| `region` / `zone` | Compare distribution across locations |

Use an immutable image digest or release ID as the authoritative identifier during incident investigations. Human-friendly version tags like `3.2.0` help readability, yet tags can be overwritten if a registry does not enforce immutability.

Headers such as `X-Service-Version` help during testing, but should not be your sole source of truth. Clients can forge headers, and gateways can strip or overwrite them. If used, have the gateway strip client-supplied values and let internal proxies or backends set verified values. Avoid exposing unnecessary internal details in production responses.

## 3. Measuring Traffic Share by Version

Before computing percentages, clarify what traffic type you are counting:

1. **Ingress requests:** requests entering the gateway.
2. **Routing decisions:** times the gateway selected an upstream.
3. **Backend attempts:** requests actually sent to a backend, including retries.
4. **Logical operations:** user transactions or actions after deduplicating retries.
5. **Unique users/sessions:** distinct users or sessions routed to each version.

These counts are not interchangeable. To verify a 10% routing split, measure routing decisions or backend attempts depending on retry policy. To measure user impact, measure user/session cohorts. To evaluate backend load, include retry attempts.

Request traffic-share formula:

```text
Traffic share of version i =
Requests recorded on version i
-------------------------------------- × 100%
Total valid requests in the same window
```

Example over 15 minutes:

| Version | Valid Requests | Traffic Share |
| --- | ---: | ---: |
| Stable 3.1.0 | 9,000 | 90% |
| Canary 3.2.0 | 1,000 | 10% |
| Total | 10,000 | 100% |

This matches a 10% desired weight when both versions are measured at the same routing point, across the same window, with identical filters.

Exclude health checks, synthetic monitoring, and shadow requests from the user-traffic denominator when measuring production split. Track them separately using labels like `traffic_type` or `request_source`.

## 4. Measuring Deviation Between Configured Weight and Actual Traffic

Simple formulas to quantify skew:

```text
Absolute deviation (percentage points) =
|Observed share - Desired weight|

Relative deviation (%) =
|Observed share - Desired weight|
---------------------------------- × 100%
          Desired weight
```

For example, with a 10% desired weight and a 12% observed share:

- Absolute deviation: 2 percentage points.
- Relative deviation: 20%.

Evaluate deviation over a sufficiently long window. On small samples, random variance naturally causes observed share to fluctuate around configured weight.

Assuming each request is assigned independently with Canary probability \(p\), the approximate standard error is:

```text
SE = √(p × (1 - p) / N)

Approximate 95% range:
p ± 1.96 × SE
```

Here \(N\) is total valid requests at the same measurement point. This binomial approximation breaks down if requests are strongly correlated due to sticky sessions, connection-level routing, or tenant bucketing.

For a 10% desired weight across 1,000 total requests:

- SE is roughly 0.95 percentage points.
- The 95% range is roughly 8.1% to 11.9%.
- Observing 12.4% warrants investigating skew and collecting more data; avoid jumping to conclusions from a tiny window.

With sticky sessions or per-user assignment, the independent unit may be the session or user rather than individual requests. One user sending 500 requests can still represent a single assignment decision. In that case, evaluate across independent sessions/users or adjust for correlation.

## 5. Per-Version Metrics

Metrics support continuous trend tracking and alerting. Every metric evaluating a release should carry a controlled-cardinality version or release ID label.

Recommended metric groups:

| Group | Suggested Metrics | Question |
| --- | --- | --- |
| Traffic | request rate, request count, upstream attempts | How many requests hit each version? |
| Routing | selected upstream, route weight, retry count | Is the router picking the right backend? |
| Reliability | 5xx rate, timeout rate, connection resets | Which version is producing errors? |
| Latency | p50, p95, p99 | Is the new version slower? |
| Capacity | CPU, memory, concurrency, queue depth | Does the backend have enough capacity? |
| Business | checkout success, login success, job completion | Are business flows affected? |

### 5.1. PromQL Query Examples

Metric and label names depend on instrumentation. These queries use illustrative names; substitute your system's actual metrics.

Request rate by version:

~~~promql
sum by (service_version) (
  rate(http_server_requests_total{
    service_name="catalog-api",
    traffic_type="user"
  }[5m])
)
~~~

Canary traffic share:

~~~promql
100 *
sum(rate(http_server_requests_total{
  service_name="catalog-api",
  service_version="3.2.0",
  traffic_type="user"
}[5m]))
/
sum(rate(http_server_requests_total{
  service_name="catalog-api",
  traffic_type="user"
}[5m]))
~~~

Error rate by version:

~~~promql
sum by (service_version) (
  rate(http_server_requests_total{
    service_name="catalog-api",
    status_code=~"5..",
    traffic_type="user"
  }[5m])
)
/
sum by (service_version) (
  rate(http_server_requests_total{
    service_name="catalog-api",
    traffic_type="user"
  }[5m])
)
~~~

p95 latency by version, using a histogram metric:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_version) (
    rate(http_server_request_duration_seconds_bucket{
      service_name="catalog-api",
      traffic_type="user"
    }[5m])
  )
)
~~~

Retry rate by upstream:

~~~promql
sum by (upstream_cluster) (
  rate(gateway_upstream_retry_total{
    route="catalog-read"
  }[5m])
)
~~~

Do not deploy these queries assuming every stack exports identical metric names. Before building dashboards, confirm the metrics exist, have the right counter/histogram types, and carry labels at the proper measurement point.

### 5.2. Controlling Cardinality

Never attach high-churn values such as request IDs, trace IDs, user IDs, emails, session IDs, or full URLs to Prometheus labels. They explode cardinality, spike storage costs, and can overload the metrics backend.

Use bounded-value labels:

- `service_name`
- `service_version`
- `environment`
- `region`
- `route` as a route template, never raw URLs containing IDs.
- `status_code` or status class.
- `traffic_type` such as `user`, `synthetic`, `shadow`.

Keep request IDs and trace IDs in logs and traces for per-request debugging.

## 6. Distributed Tracing: Following a Request Across Routing Layers

Metrics reveal overall trends; traces reveal exactly where an individual request traveled and which version processed it.

A trace can contain these spans:

~~~text
Client
  |
  v
Ingress / Gateway
  |-- route = catalog-read
  |-- selected upstream = catalog-green
  |
  v
catalog-api
  |-- service.version = 3.2.0
  |-- release.id = rel-2026-11-30-09
  |
  v
inventory-service
  |-- service.version = 5.1.2
  |
  v
Database
~~~

With OpenTelemetry, attach resource attributes:

- `service.name`: service name.
- `service.version`: running version.
- `deployment.environment.name`: deployment environment.
- `service.instance.id`: instance ID to distinguish Pods/processes.

Spans can include appropriate attributes like route template, upstream cluster, retry attempt, or release ID. Never put personal data, tokens, cookies, or sensitive request payloads into span attributes.

When inspecting traces:

1. Locate traces showing errors or high latency.
2. Check which upstream the gateway selected.
3. Verify the backend span carries the expected `service.version`.
4. Look for retries, timeouts, connection resets, or route fallbacks.
5. Cross-reference logs via trace ID / request ID.
6. Pinpoint whether the error occurred at the gateway, application, or dependency.

If the gateway routed to Green yet the backend span reports Stable's version, an intermediate proxy, Service selector, or endpoint discovery layer may be out of sync. Investigate the data plane.

## 7. Access Logs and Reconciling Gateway vs. Backend Counts

Gateway and backend access logs can report different counts because of retries, caching, edge rejections, or client cancellations.

| Scenario | Gateway Log | Backend Log | Interpretation |
| --- | --- | --- | --- |
| Normal request processing | 1 request, 1 upstream | 1 request | Standard distribution |
| Gateway retry | 1 ingress request, multiple upstream attempts | Potentially multiple backend attempts | Distinguish logical request from attempts |
| Gateway cache hit | Ingress request logged, no upstream call | No backend request | Exclude from backend traffic share |
| Gateway rejects request | Edge 4xx/5xx logged | No backend request | Failure not caused by backend version |
| Client disconnects early | May log canceled/reset | Backend may have begun processing | Correlate cancellations and in-flight work |
| Shadow request | Copy sent to Green | Green logs shadow request | Separate from user traffic |

To measure how often the router picks an upstream, use gateway logs or counters. To measure requests actually executed by backends, use backend telemetry. To measure user experience, use logical requests or edge transaction IDs.

Never add gateway counts and backend counts together; they measure two points along the same flow.

## 8. Verifying Traffic on Kubernetes

With a standard Kubernetes Service, selectors match Pods and EndpointSlice reflects managed endpoints. By default, a Service balances connections across endpoints; it does not provide general-purpose version-weighted routing.

Inspect endpoints with:

~~~bash
kubectl get service catalog-api -n production -o yaml
kubectl get endpointslice -n production   -l kubernetes.io/service-name=catalog-api -o wide
kubectl get pods -n production -l app=catalog-api   -L version,track --show-labels
~~~

These commands reveal Service selectors, endpoints, and Pod labels. They **do not** show how many requests actually hit each Pod. To verify traffic, inspect proxy or backend metrics and access logs.

When using two Services or Blue/Green workload groups, verify:

- Which track the primary Service selects.
- Whether the preview Service selects Green accurately.
- Whether EndpointSlice lists Ready endpoints for the right group.
- Whether Ingress or gateway routes to the right Service.
- Whether backend logs report the version matching the chosen route.

With a service mesh or weighted-routing Ingress Controller, compare the applied controller route config against upstream telemetry. Route config may look right while old connections linger; account for connection pooling and session affinity.

## 9. Analyzing Skew from Retries, Affinity, and Traffic Types

### 9.1. Retries and Fallback

Suppose a router picks Canary for 10% of ingress requests. If some Canary requests fail and the gateway retries them on Stable:

- Initial routing decisions may still show 10%.
- Canary backend attempts drop below initial decisions if requests fail before reaching the backend.
- Stable backend attempts increase by absorbing retries.
- Users may see successful Stable responses while Canary is actively failing.

Track separately:

- Ingress requests.
- Routing decisions.
- Upstream attempts per cluster.
- Retries and retry reasons.
- Final logical request success/failure counts.

Never let retries mask Canary failures. Looking solely at client-facing success rates can make the system look healthy while the new version fails consistently.

### 9.2. Sticky Sessions and Connection-Level Routing

If a router pins users to a version via cookies or consistent hashing, request share can diverge from desired weights. High-frequency users can heavily skew request share.

For HTTP/2, gRPC, or long-lived connections, routers may select an upstream at connection creation; many subsequent requests or streams keep hitting the same backend. Configured weights do not necessarily re-evaluate per request.

Verify:

- Whether routing decides per request, connection, session, cookie, or user.
- Cookie affinity TTL.
- Whether upstream connections are reused.
- Whether weight updates trigger draining and reconnects.
- Whether traffic share is measured per request or per session/user.

### 9.3. Separating User, Synthetic, and Shadow Traffic

Dashboards should distinguish:

| `traffic_type` | Purpose | Counted in User Traffic Share? |
| --- | --- | --- |
| `user` | Real end-user requests | Yes |
| `synthetic` | Health checks or active probes | No |
| `shadow` | Mirrored request copies for comparison | No |
| `internal` | Inter-service internal calls | Only when measuring service-to-service traffic |
| `load_test` | Synthetic load generation | Exclude from production user traffic |

Without separation, Canary can appear to handle more traffic than configured due to health checks or mirrored traffic.

## 10. Verification Procedure for a Traffic Shift

Follow this workflow for each weight increase or cutover step:

**Step 1 – Record Desired Configuration**

- Record release ID, stable version, canary version, and start time.
- Record desired weight and target route/host/path.
- Record allocation mechanism: random per request, cookie, header, user hash, or connection.
- Define which traffic sources enter the sample.

**Step 2 – Inspect Data Plane**

- Read the route config actually applied by the gateway/service mesh/load balancer.
- Confirm backend targets and health states.
- Check EndpointSlice/target groups on Kubernetes or cloud.
- Verify backend Pods actually run the intended image/release.

**Step 3 – Collect Telemetry**

- Collect gateway and backend access logs.
- Gather per-version request counts, error rates, latencies, and retry metrics.
- Enable enough trace sampling to debug failures; confirm traces carry version and release IDs.
- Separate user, synthetic, shadow, and internal traffic.

**Step 4 – Compute Observed Share**

- Use the exact same time window for both versions.
- Use the same valid-request definition and denominator.
- Compute request counts and observed share.
- Compute deviation against desired weight.
- Consider statistical variance and independent sample units.

**Step 5 – Investigate Skew**

- Inspect session affinity and connection reuse.
- Inspect retries, fallbacks, and cache hits.
- Inspect routes by header, path, region, or tenant.
- Reconcile gateway logs against backend logs.
- Verify metric labels and sampling do not drop one version.

**Step 6 – Decide**

- Increase weight if traffic matches policy, guardrails pass, and metrics are healthy.
- Hold steady if samples are too small or skew remains unexplained.
- Halt rollout or revert traffic to Stable if misrouting, rising errors, or business risks appear.
- Archive before/after evidence.

## 11. Example Dashboard and Alerts

A traffic-verification dashboard should include panels for:

1. Desired weight over time.
2. Observed request share by version.
3. Ingress requests vs. backend attempts.
4. Retry/fallback rate by upstream.
5. 4xx/5xx and timeouts by version.
6. p50/p95/p99 latency by version.
7. Request counts by route and region.
8. Active sessions/users assigned to each version when using affinity.
9. Endpoint health and Ready Pod counts.
10. Sample traces for errored or high-latency requests.

Example alert conditions:

- Observed share diverges from desired weight beyond threshold across consecutive windows with sufficient volume.
- Canary receives zero requests despite desired weight > 0 during active eligible traffic.
- Stable absorbs elevated retries from Canary.
- Canary error rate breaches threshold or p95/p99 latency degrades relative to Stable.
- Gateway routes to Green yet backend version does not match release ID.
- A route or region stops emitting versioned telemetry.

Set alert thresholds from SLOs, traffic volume, and routing mechanisms. Do not alert on tiny windows of a handful of requests; equally, do not wait for statistical significance if severe failures occur such as data corruption or unauthorized access.

## 12. Lab: Verifying a 10% Canary on Kubernetes or Cloud

Run in a lab or staging environment with two versions of a service, a gateway supporting weighted routing, and version-filterable telemetry.

**Step 1 – Prepare Two Versions**

- Deploy Stable and Canary with distinct image digests.
- Attach release ID and service version to resource attributes or logs.
- Confirm health checks, endpoints, and preview Service.
- Build a dashboard displaying per-version traffic.

**Step 2 – Configure Routing**

- Set Canary desired weight to 10%.
- Document whether the router splits by request, cookie, user, or connection.
- Confirm the gateway accepted the config.
- Send a batch of test requests carrying unique request IDs.

**Step 3 – Collect Data**

- Capture gateway access logs and backend access logs.
- Count requests by upstream and service version.
- Exclude synthetic requests from user traffic.
- Compute observed share across 5-minute, 15-minute, and 1-hour windows.

**Step 4 – Induce Controlled Skew**

- In the lab, turn on session affinity or retries to shift observed share.
- Compare routing decisions against backend attempts.
- Inspect logs and traces to identify the cause.
- Confirm dashboards do not hide Canary errors behind retries to Stable.

**Step 5 – Test Failure and Rollback**

- Inject a controlled error on Canary.
- Verify per-version error rates and retry metrics rise.
- Pause ramp-up or set desired weight back to 0%.
- Verify route configs, endpoints, and backend logs return to Stable.
- Check open requests and long-lived connections per drain policy.

### Verification Log

| Item | Result to Record |
| --- | --- |
| Release | Stable/Canary version, image digest, release ID |
| Desired routing | Weight, route, allocation mechanism |
| Observed share | Request count and share per version |
| Measurement point | Gateway decision, backend attempt, or logical operation |
| Retries/fallback | Count, cause, and final upstream |
| Sessions/connections | Affinity, connection reuse, and draining |
| Errors/latency | 4xx/5xx, timeouts, p95/p99 by version |
| Tracing | Trace ID, route, upstream, and version |
| Deviation | Absolute/relative difference and measurement window |
| Decision | Continue / Hold / Rollback and evidence |

## 13. Completion Criteria

A traffic shift is verified when operations can demonstrate:

- Desired weights and observed traffic shares are recorded separately.
- Every request identifies its route, upstream, and serving version.
- Gateway logs and backend telemetry correlate via request ID or trace ID.
- Request counts, error rates, latency, and retries are broken down by version.
- Synthetic, shadow, and internal traffic are excluded from user share calculations.
- Sticky sessions, connection reuse, retries, and fallbacks are accounted for.
- Deviations are evaluated over adequate windows considering sample independence.
- Kubernetes endpoints or cloud target health are checked alongside live traffic.
- Alerts cover misrouting, traffic anomalies, and missing telemetry.
- Decisions to ramp, hold, or roll back are backed by data-plane evidence.

Traffic routing is verified only when desired configuration matches observed behavior within defined bounds. Metrics show trends, logs reveal upstreams and per-request outcomes, and traces link execution across services. When all three carry version and release IDs, operations can verify which traffic each release receives, spot skew, and make safe rollout decisions.
