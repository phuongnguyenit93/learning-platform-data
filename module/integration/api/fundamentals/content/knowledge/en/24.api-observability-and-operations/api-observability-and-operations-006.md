# Controlling Metric Label Cardinality When Using Resource and Caller Identifiers

When operating an API, development teams often want to know which endpoint is slow, what the error rate is for each caller type, and whether an integration partner is experiencing an issue. Metrics answer aggregate questions well, such as requests per second, error rate, and latency. However, if `order_id`, `user_id`, `client_id`, an API key, or an actual URL is placed directly into a metric label (label/attribute), each new value can create an additional time series. The observability system can then consume more memory, storage, and processing resources than the actual operational signal that needs to be monitored.

This lesson focuses on how to design metric labels **with a bounded, predictable set of values** when an API interacts with many resources and callers. The goal is to still measure reliability, performance, and API contract quality without turning the metric platform into a store for tracking individual requests or individual business entities.

## 1. Number of Labels vs. Number of Time Series

In Prometheus, a *time series* is identified by a metric name and a unique set of `label_name="label_value"` pairs. Other metric systems have a similar concept of an attribute set that identifies a series. The number of **label names** may be small, yet the number of **distinct values** per label can be very large; this phenomenon is called *high cardinality*.

For example, the following two requests differ only by order ID:

```http
GET /orders/80142
GET /orders/80143
```

If recorded as metrics using the actual URL, they create two different label combinations:

```text
api_requests_total{method="GET",path="/orders/80142",status_class="2xx"} 1
api_requests_total{method="GET",path="/orders/80143",status_class="2xx"} 1
```

Meanwhile, both requests are executing the same **endpoint contract** `GET /orders/{orderId}`. Using the route template from the router groups them together:

```text
api_requests_total{method="GET",route="/orders/{orderId}",status_class="2xx"} 2
```

Similarly, if an API is called by tens of thousands of applications or accounts, a `client_id` label can grow with the number of callers. Adding `resource_id` at the same time creates even more combinations. Even if each ID appears only once, new time series still have to be ingested, indexed, lifecycle-managed, and can cause *series churn* (new series continuously being created and then becoming inactive).

With labels having $n_1,n_2,\ldots,n_k$ values respectively, the **theoretical maximum** number of combinations for a metric is:

\[
N_{\text{combinations}} \leq \prod_{i=1}^{k} n_i
\]

The actual number of series depends on which combinations have appeared, the metric type, the implementation, and the observation window. The product formula helps estimate risk before adding a label; this product should not be treated as the guaranteed number of series actually generated.

## 2. Classifying Labels by Operational Purpose

A sound metric label must help answer an aggregatable operational question and must have a controllable bound on values.

| Data available when handling a request | Should it be used as a label? | Appropriate representation |
| --- | --- | --- |
| Service name, deployment environment | Yes, if the list is managed | `service="order-api"`, `environment="prod"` |
| HTTP method | Yes, from a small standardized set | `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `OTHER` |
| Matched route in the router | Yes, after normalization | `/orders/{orderId}` instead of `/orders/80142` |
| HTTP status code | Often usable if detail is needed; consider grouping | `status_class="2xx"`, `"4xx"`, `"5xx"` |
| Caller type or service tier | Yes, if values belong to a fixed list | `caller_tier="free|standard|enterprise|unknown"` (each request selects **one** value) |
| Order, document, transaction, tenant, user, or client ID | Do not use directly | Query logs/traces or an analytics warehouse by ID when authorized |
| Actual URL, query string, search string | No | Use the route template; do not use caller-supplied URLs |
| `request_id`, `trace_id`, token, API key, email, IP | No | Correlation IDs in traces/logs if permitted; secrets must never be placed in labels |
| Error message containing variable data | No | Use `error_category` from a defined enum, e.g., `validation`, `timeout`, `dependency`, `internal` |

Labels such as `service`, `environment`, `route`, `method`, `status_class`, and `caller_tier` also need to be evaluated **when combined**, because each additional dimension multiplies the possible combinations. Not every metric needs to carry every label. For example, a dependency connection health metric might only need `dependency` and `outcome`, without `route`.

**Two key principles:**

1. Labels reflect **stable behavioral groups**, not **entity identities that can grow without bound**.
2. Label values must be validated against an allowlist; values outside the set are mapped to `other` or `unknown` instead of dynamically creating a new label value.

Hashing (`hash`) an ID, truncating an ID, or replacing an ID with a sequence number does not by itself solve the problem: if each entity still has a distinct value, the number of time series remains large. Hashing also does not inherently make data safe for public exposure.

## 3. Normalizing Resource Identifiers with Route Templates

APIs often have URI structures containing dynamic parameters. To measure the quality of an API contract, requests should be grouped by the **route template recognized by the routing system**:

| Actual request | `route` label |
| --- | --- |
| `GET /orders/80142` | `/orders/{orderId}` |
| `GET /orders/80143?include=items` | `/orders/{orderId}` |
| `POST /orders` | `/orders` |
| `GET /customers/72/orders/80142` | `/customers/{customerId}/orders/{orderId}` |
| `GET /random/path/never-seen` (unmatched route) | `unmatched` |

Obtain the route template **after the routing step**, from framework metadata or a route table declared in the application. Do not manually replace numeric URL segments with `{id}`, because resources may use UUIDs, slugs, mixed codes, or complex route structures. Manually parsing URL strings is both error-prone and can leak caller-controlled data.

For `404`, if the router does not recognize the endpoint, use a fixed label such as `unmatched`. If the application has too many auto-generated routes or plugins creating dynamic routes, limit the catalog of routes exported to metrics; map unknown routes to `other`, while logging appropriately for investigation. This keeps the series count bounded, though the `other`/`unmatched` rate should also be monitored, as an increase may indicate a configuration error or an unrecorded API change.

For versioned APIs, use the normalized route and an `api_version` label **only when** versions belong to a small, managed catalog (e.g., `v1`, `v2`). Avoid turning the entire URI into a label just to distinguish versions.

## 4. Grouping Callers Instead of Attaching Caller Identifiers

In integration systems, callers may be internal applications, partners, customers using an SDK, or third-party services. These callers are usually authenticated via API keys, OAuth clients, or tokens; the associated identifiers can be numerous and change over time.

Instead of using:

```text
api_requests_total{client_id="client-49813",tenant_id="tenant-9135",route="/orders"}
```

choose **one or a few clearly meaningful classification attributes**:

```text
api_requests_total{caller_type="partner",caller_tier="enterprise",route="/orders"}
```

For example, `caller_type` belongs to the set `{internal, partner, public, unknown}`; `caller_tier` belongs to `{free, standard, enterprise, unknown}`. The application must map from authentication information to the governed groups, validate the mapped value, and apply a fallback. Do not place raw partner company names, hostnames, user-entered application names, or arbitrary JWT claims into labels.

If a tracking panel for **individual strategic partners** is needed, you may consider a `partner_group` with a very small allowlist, explicit ownership, and defined limits; any partner not in the list goes into `other`. This must be re-evaluated when the list grows or changes. This is a controlled exception, not a reason to add a `client_id` label for every caller.

When needing to answer "when did customer X's request fail?", query **structured logs or traces** by correlation identifier, within appropriate access permissions and retention windows. When needing reports across thousands of customers, use an event analytics system or data warehouse with ID-based querying. Metrics are for low-cardinality aggregate dimensions, while logs/traces and analytics warehouses serve deep dives into specific entities. API keys, access tokens, and secrets must never be written to these channels.

## 5. Example of Implementing a Safe Label Set

Suppose the Order API service needs to measure total request count and processing duration. The Python example below uses the `prometheus_client` library; the `matched_route_template` attribute represents an adapter retrieved by the application from the framework **after the router has matched**, not a built-in field available in every framework.

```python
from prometheus_client import Counter, Histogram

ALLOWED_ROUTES = {
    "/orders",
    "/orders/{orderId}",
    "/customers/{customerId}/orders/{orderId}",
}
ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
ALLOWED_TIERS = {"free", "standard", "enterprise"}

LABELS = ("route", "method", "status_class", "caller_tier")

REQUESTS = Counter(
    "api_requests_total",
    "Number of API HTTP requests",
    LABELS,
)

DURATION = Histogram(
    "api_request_duration_seconds",
    "HTTP request processing duration in seconds",
    LABELS,
    buckets=(0.05, 0.1, 0.2, 0.5, 1, 2, 5),
)


def metric_labels(request, response):
    # Value comes from the router, do not read request.path or query string.
    matched = request.matched_route_template
    route = matched if matched in ALLOWED_ROUTES else "unmatched"

    method = request.method.upper()
    method = method if method in ALLOWED_METHODS else "OTHER"

    # Valid HTTP responses belong to classes 1xx through 5xx.
    status_class = f"{response.status_code // 100}xx"

    # Tier has been mapped earlier by the authentication/authorization system.
    tier = request.authenticated_caller_tier
    tier = tier if tier in ALLOWED_TIERS else "unknown"

    return {
        "route": route,
        "method": method,
        "status_class": status_class,
        "caller_tier": tier,
    }


def record_response(request, response, duration_seconds):
    labels = metric_labels(request, response)
    REQUESTS.labels(**labels).inc()
    DURATION.labels(**labels).observe(duration_seconds)
```

Actual integration must wrap the request lifecycle with middleware/interceptors, measure time with a monotonic clock, obtain the route properly from the framework, handle failed requests as well, and ensure each request is recorded once. If the API uses `HEAD`, `OPTIONS`, or other methods, they can be added to the agreed list, or grouped into `OTHER` depending on analytical needs. For unauthenticated requests, `authenticated_caller_tier` should return an empty value to map to `unknown`.

**The decision point** is that variable data is normalized *before calling* `labels(...)`. Do not pass high-cardinality labels into the metric library and hope downstream aggregation queries will eliminate the cost already incurred.

## 6. Estimating a Series Budget Before Deployment

Suppose a service has 20 normalized routes, 4 commonly used methods, 5 HTTP status groups (`1xx` through `5xx`), and 3 caller tiers. With these label sets, the theoretical number of combinations for one counter is:

\[
20 \times 4 \times 5 \times 3 = 1{,}200
\]

Suppose the same labels are used for a **classic histogram** with 7 finite bucket boundaries. Each label combination has 8 `_bucket` series (7 boundaries plus `+Inf`) along with `_sum` and `_count`, totaling 10 series. Therefore:

| Metric | Potential series under assumptions |
| --- | ---: |
| Counter `api_requests_total` | `1,200` |
| Classic histogram `api_request_duration_seconds` | `1,200 × 10 = 12,000` |
| **Total** | **13,200** |

If a `client_id` label with 10,000 values is added to **both metrics**, the theoretical combination ceiling rises to **132 million series** (13,200 × 10,000). In practice, not every client calls every route or produces every status; this number illustrates the multiplicative growth, not an actual storage forecast. Even if active series are much lower, continuous churn of `client_id` or `resource_id` can still create heavy load as new series are generated.

When budgeting, calculate for each metric: the label set, maximum values per label, likely appearing combinations, actual series measured under load testing, rate of new series creation, and histogram cost. Native histograms (if supported by the system) are stored differently from classic histograms; do not apply the bucket-counting formula above verbatim to every histogram type.

There is no single cardinality threshold suitable for every organization. Limits must be based on collector capacity, TSDB/backend capacity, scrape interval, retention period, and resource budget. Actual measurements in the observability system are the basis for adjustment.

## 7. Still Monitoring the API Using Bounded-Label Metrics

After removing IDs from metrics, the operations team can still measure throughput, error rate, and latency by endpoint contract.

**Request rate by route and status group:**

```promql
sum by (route, status_class) (
  rate(api_requests_total[5m])
)
```

**5xx error rate across the entire service** (when there are requests in the measurement window):

```promql
sum(rate(api_requests_total{status_class="5xx"}[5m]))
/
sum(rate(api_requests_total[5m]))
```

**P95 processing latency by route** with a classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(api_request_duration_seconds_bucket[5m])
  )
)
```

Allowed queries aggregate bounded-label series into service-level, route-level, or caller-type signals. You can add the filter `caller_tier="enterprise"` for tier-based analysis. For latency metrics, ensure the window size contains enough samples for percentiles to be meaningful, and remember that histogram results are estimates based on buckets.

## 8. Blocking High Cardinality in the Right Place and Monitoring in Operations

The most effective control starts with **instrumentation design**: code only creates labels from route templates, enums, and allowlists. Some SDKs/OpenTelemetry implementations support Views or attribute filtering mechanisms that cap cardinality at aggregation time; these can be used as an additional safeguard, depending on the specific capabilities of the deployed version.

Late-stage mitigations have clear limitations:

- **`sum by` queries or recording rules** only aggregate query results or create derived series; if the raw series have already been written to the backend, their ingestion and storage costs still remain.
- **Dropping labels at scrape/export** can help reduce downstream data, but does not necessarily reduce the cost of series creation in the SDK/application. If multiple raw series have labels dropped so they end up with the same name and label set, duplicate data can occur or values may not be aggregated correctly. Simply dropping a label is not a substitute for semantically adding/merging series.
- **Ingestion quotas at the backend** can protect infrastructure during spikes, but risk dropping metrics. This is a last resort, accompanied by alerting and recovery mechanisms.

A useful governance workflow consists of the following steps:

1. **Review labels before adding:** document the operational question to be answered, the allowlist of values, the value cap, and the owner. Check the multiplication with existing labels as well.
2. **Load test with diverse IDs:** send many requests to the same route while varying thousands of simulated `order_id`/`client_id` values. The series count of the request metric should hardly grow with the number of IDs, apart from newly appearing bounded label combinations.
3. **Monitor ingested data:** observe active series, series creation rate, samples per scrape, collector/TSDB resources, and storage cost. For example, Prometheus has `prometheus_tsdb_head_series` for the number of series in the server's head block; attributing this to an individual service requires additional appropriate statistics from the target or backend. Internal metric names depend on the deployed system.
4. **Alert when over budget:** set thresholds for abnormal growth or series count exceeding agreed limits; correlate with instrumentation changes, new routes, new client types, and corresponding releases.
5. **Respond when an explosion occurs:** identify the metric/label causing growth, remove dynamic values at the source, and deploy the fix; when needed to protect the service, temporarily pause exporting the offending metric. Re-verify dashboards, alerts, and data loss after remediation.

If the team needs finer-grained analysis for an emergency, use trace exemplars or a path from metrics to logs/traces (when permitted by the backend and data policy). Never expand a `request_id` label onto a general metric just for one investigation.

## 9. Real-World Scenario: A New Partner Integration Wave

The Order API team releases `GET /orders/{orderId}` for partners. Initially, the dashboard displays error rates by route and `caller_tier`. During an integration wave, an engineer wants to know which partner has the most errors and adds `api_key_id` to `api_requests_total` and the latency histogram. As the number of API keys and orders grows, the series count and rate of new series creation grow with it; dashboards risk slowing down and the metric backend consumes excessive resources.

The fix has three parts:

1. Remove `api_key_id` from the metrics; keep `route`, `status_class`, and `caller_tier` within managed value lists.
2. Record an internal `client_id` or approved correlation identifier in access-controlled logs/traces to trace specific partners; never log secret API key values.
3. When partner-level error reporting is needed at scale, analyze event data by `client_id` in an appropriate data warehouse, then use aggregated results for reporting instead of creating a time series per client in the real-time metric system.

After the fix, the operations team can still see "which route is failing?" and "is the enterprise tier slow?" via metrics. The question "which request from partner A failed?" is routed to logs/traces capable of querying by correlation identifier.

## 10. Design Self-Check

Before releasing a new API metric, ask yourself:

- Does each label have a clear maximum value set? Does any label contain URLs, entity IDs, free-form input, or secrets?
- Is the `route` label obtained from the router after route matching, and does it have a fallback for unmatched requests?
- Does the caller classification label come from a managed enum or allowlist? Is there a way to trace a specific caller via logs/traces when genuinely needed?
- Have the label combinations and the additional series count from histograms been budgeted?
- Has it been load-tested with many distinct IDs, with active series/series churn monitored and alert thresholds in place?

**Key takeaway:** For APIs, metrics should describe *endpoint types, outcome types, and caller groups*. Resource identifiers, accounts, or individual requests belong in controlled tracing and detailed analysis tools. This separation keeps observability signals stable as the number of resources and customers grows.
