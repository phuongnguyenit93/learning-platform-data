# Detecting Failures Occurring Only in One Route, Region, or Customer Cohort

In the **DEVOPS_ALERTING_STRATEGY** module, operational alerts must reflect service health, SLOs, and user impact. A service can still meet aggregate metrics while one API route, one deployment region, or one customer cohort is suffering severe failures. This lesson explains how to segment signals, set reliable alert conditions, and deliver localized alerts to the right on-call team.

## 1. Why Failures Must Be Detected by Slice

Aggregate metrics are usually averages or ratios across all traffic. When most traffic behaves normally, failures concentrated in a small part of the system can be hidden. Affected users still experience timeouts, 5xx errors, or failed business actions even while the overall dashboard stays green.

Slices that commonly need monitoring include:

- **API routes:** HTTP method and route template such as `POST /checkout`, `GET /orders/{orderId}`, or `PUT /profiles/{profileId}`.
- **Deployment units/locations:** region, availability zone, cell, cluster, or backend pool serving requests.
- **Customer cohorts:** service plan tier, rollout cohort, app version, client platform, or enabled feature group.
- **Dependency paths:** routes calling a specific database, cache, payment provider, or internal service.

Do not create every possible combination of slices. Start with dimensions that have operational meaning and lead to concrete action.

## 2. An Example Showing Failures Masked by Aggregates

Suppose the checkout API receives 50,000 requests in 5 minutes:

| Scope | Request Count | 5xx Rate | Estimated Errors |
|---|---:|---:|---:|
| `POST /checkout` in `ap-southeast-1` | 3,000 | 12% | 360 |
| All other routes and regions | 47,000 | 0.1% | 47 |
| Entire service | 50,000 | 0.814% | 407 |

The checkout slice in `ap-southeast-1` represents only 6% of traffic yet has a 12% error rate. The service-wide rate is about 0.814%, so an overall alert firing only above 1% will miss this incident completely. Users in the failing slice still experience major impact.

This is why both views must be maintained: service-wide health to catch broad outages, and per-slice health to catch localized incidents.

## 3. Choosing Segmentation Dimensions and Designing Labels

### API Routes

Label using normalized route templates, HTTP method, and service. Never use raw URLs containing resource IDs. For example, `/orders/8347291` must be normalized to `/orders/{orderId}`. Using raw URLs grows label series with traffic, consuming excessive metrics memory, slowing queries, and making alert grouping difficult.

### Regions and Deployment Units

Attach `region`, and only add `zone`, `cell`, or `cluster` when operators can investigate or shift traffic along that dimension. Verify labels are applied consistently across every instance; an instance missing `region` splits signals into incomplete series.

### Customer Cohorts

Prefer bounded groups with product meaning, such as `plan_tier`, `platform`, `client_version`, or `rollout_cohort`. Track a specific `tenant_id` only when there is a clear operational requirement, tenant count is bounded, and data policies allow it. Never place emails, names, phone numbers, user IDs, or personal data in metric labels.

### A Pragmatic Label Set

A practical label set can start with `service`, `environment`, `route`, `method`, `region`, `status_class`, and a few bounded customer dimensions. Not every metric needs every label. Only attach dimensions required for aggregation or alert routing.

## 4. Building Per-Slice SLIs

For each critical slice, clearly define the numerator, denominator, and time window. For example, the 5xx error ratio of a route in a region is:

\[
\text{Error ratio}_{route,region} =
\frac{\text{5xx requests for the route in the region}}{\text{total requests for the route in the region}}
\]

Useful signals typically include:

- **Error ratio:** failed requests divided by total valid requests in the same slice.
- **Latency:** histograms to calculate p50, p95, or p99; do not use mean latency to represent the distribution tail.
- **Traffic:** request or business event count so you know how many samples back the ratio.
- **Saturation:** utilization of connection pools, workers, CPU, memory, or queues by region or backend.
- **Business outcome:** success ratio of order creation, payment, or login; an HTTP 200 response does not guarantee the user action succeeded.
- **Synthetic checks:** proactive checks from representative locations or regions, useful when a route has low traffic.

Keep denominators consistent. If certain request types are excluded from the numerator, state clearly whether they are also excluded from the denominator. Distinguish client errors, expected auth rejections, and service-side failures to avoid misdirected alerts.

### Prometheus Query Example

The following query calculates the 5xx response ratio by route and region over 5 minutes. Metric and label names should match the service's actual instrumentation:

```promql
sum by (route, region) (
  rate(http_requests_total{service="checkout-api", status=~"5.."}[5m])
)
/
sum by (route, region) (
  rate(http_requests_total{service="checkout-api"}[5m])
)
```

Do not alert on ratios alone when the denominator is too small. Combine with a minimum traffic condition:

```promql
(
  sum by (route, region) (
    rate(http_requests_total{service="checkout-api", status=~"5.."}[5m])
  )
  /
  sum by (route, region) (
    rate(http_requests_total{service="checkout-api"}[5m])
  )
) > 0.05
and on (route, region)
sum by (route, region) (
  increase(http_requests_total{service="checkout-api"}[5m])
) >= 200
```

This condition is only a starting point: 5xx rate above 5% with at least 200 requests in a 5-minute window. An alert rule can also require a `for` duration before paging. For low-traffic routes, use synthetic checks, longer windows, or absolute error count thresholds; never lower the minimum denominator so far that a single error repeatedly triggers a page.

## 5. Setting Thresholds by Impact

No single threshold fits every route, region, and customer cohort. A low-priority read endpoint can tolerate higher latency than a payment endpoint. A low-traffic region may need synthetic signals rather than raw request ratios.

When designing conditions, weigh together:

1. **Deviation magnitude:** how far error rate, latency, or business failure rate exceeds the threshold.
2. **Sample size:** whether there are enough requests or events to conclude a real trend.
3. **Impact level:** how many users, transactions, or regions are affected; whether the route is a critical business flow.
4. **Duration:** whether errors persist across multiple evaluations or represent a brief spike.
5. **SLO error budget:** whether the burn rate indicates the SLO target is at risk.

For services with SLOs, combine burn-rate alerts across short and long windows. Short windows detect sudden incidents quickly; long windows confirm error-budget burn is significant. Service-wide SLOs remain necessary, while guardrails can supplement critical routes, regions, or customer journeys. Only create separate SLOs when there are clear targets and owners.

To reduce false alerts, compare the slice against historical baselines and peer slices. Even so, do not rely solely on baselines: a route might already have an elevated baseline error rate that still violates user commitments. Combining absolute thresholds, relative changes, and SLOs is more reliable.

## 6. Grouping, Inhibiting, and Routing Alerts

When a slice breaches conditions, the alert should carry enough labels for the responder to see the scope: `service`, `environment`, `route`, `region`, `severity`, and `alert_scope`. Descriptions should include the current rate, sample traffic, measurement window, dashboard link, and runbook.

### Grouping

Grouping bundles alerts from the same incident into one actionable notification. You can group by `alertname`, `service`, `region`, and `route`. Grouping only by `service` can merge errors from two different regions or routes and obscure the scope. Grouping by every highly variable label floods responders with notifications. Pick dimensions that separate incidents requiring genuinely distinct responder actions.

### Inhibition

Inhibition can temporarily suppress child alerts when a parent alert already explains the same root cause. For instance, when an entire region of a service loses availability and a region-level alert fires, route-level alerts in that same region can be inhibited to avoid a flood of duplicate pages.

Only configure inhibition when the source scope covers the target scope and matching labels are sufficiently strict—for example, identical `service` and `region`. Never inhibit a customer-cohort alert just because global metrics look normal; that cohort may be the exact incident you need to detect. Likewise, never let generic aggregate alerts suppress independent failures in another route or cohort.

### Routing

Route according to ownership and actionability. A failure on one service route can go to the API owning team; simultaneous failures across a region can go to the platform or regional infrastructure team; failures isolated to one client version may require coordinating with the client app team. Alerts should only page when an on-call engineer must respond immediately. Lower-urgency signals can create tickets or appear on dashboards per team workflow.

## 7. Investigation Workflow for Localized Alerts

1. **Confirm the signal:** verify start time, measurement window, denominator, absolute error count, and metric freshness.
2. **Identify the slice:** read the affected route, region, cohort, or version; determine traffic share and affected user journeys.
3. **Compare scopes:** cross-check the same route in other regions, other routes in the same region, and customers outside the affected cohort.
4. **Look for recent changes:** check rollouts, configs, feature flags, routing changes, certificates, DNS, and dependency changes.
5. **Follow traces and logs:** filter by route, region, version, and time window; use trace IDs or request IDs inside logging/tracing tools to trace requests. Never turn those IDs into metric labels.
6. **Check dependencies:** verify whether a database, cache, queue, gateway, or external provider is degraded in only one region or request group.
7. **Mitigate impact:** consider rolling back the cohort, disabling a feature flag, shifting traffic away from the broken region, shedding load, or applying runbook-approved mitigations.
8. **Verify recovery:** monitor the SLI of the exact failed slice and check business outcomes; do not close the incident solely because global metrics returned to normal.

| Symptom | First Investigation Direction |
|---|---|
| One route failing in all regions | Release, route logic, config, or endpoint-specific dependency |
| Multiple routes failing in one region | Gateway, DNS, network, cell, resources, or regional dependency |
| Only one cohort or client version failing | Rollout, feature flag, API compatibility, config, or cohort-specific data |
| High error rate but very low request count | Check denominator, synthetic checks, and longer windows before paging |
| Requests succeed but business transactions fail | Reconcile business events, callbacks, and asynchronous state |

## 8. Testing the Entire Alerting Pipeline

Testing must prove that a localized failure travels from signal to the right on-call responder and runbook. In staging or a controlled test environment:

- Intentionally inject errors on one route in one region, or on one test cohort, keeping other slices healthy.
- Generate enough traffic to pass the minimum sample condition and verify the alert carries only the matching `route`/`region`/`cohort` labels.
- Test low-traffic scenarios to confirm anomalous ratios do not trigger false pages.
- Simulate region-level alongside route-level failures to confirm grouping and inhibition work within the intended scope.
- Confirm notifications reach the right policy, on-call team, priority, and runbook.
- Restore the test environment, confirm the alert resolves, and record detection time, notification time, and test results.

Add tests for missing labels, unnormalized route templates, stale metrics, and alert config changes. An alert that fails to fire because data vanished can be as dangerous as a false alert; maintain dedicated signals for telemetry outages.

## 9. Common Design Mistakes

- **Looking only at service-wide rates:** errors concentrated in one route or region get averaged out.
- **Ignoring the denominator:** a few failing requests produce a 100% rate and unnecessary pages.
- **Using high-cardinality labels:** user IDs, request IDs, or URLs containing IDs bloat metrics.
- **Using one threshold across all dimensions:** ignores varying criticality among routes and customer cohorts.
- **Relying solely on anomaly detection:** normal fluctuations can be treated as incidents, while sustained SLO breaches still require explicit alerts.
- **Grouping too broadly or too narrowly:** notifications either hide scope or flood responders with pages.
- **Under-constrained inhibition:** unrelated parent alerts suppress child alerts.
- **Missing actions and runbooks:** responders know something is broken but do not know how to verify or mitigate impact.

## 10. Pre-Production Checklist

- [ ] Selected slices represent meaningful user journeys or scopes.
- [ ] Routes are normalized; regions and cohorts have controlled value sets.
- [ ] Numerator, denominator, time window, and telemetry source are clearly defined.
- [ ] Minimum traffic guard or alternative signal exists for low-traffic slices.
- [ ] Thresholds reflect the impact and SLO target of the slice.
- [ ] Alerts include scope labels, severity, dashboard, and runbook.
- [ ] Grouping keeps incidents needing independent action separate.
- [ ] Inhibition applies only when the parent alert truly covers the child alert.
- [ ] Notification routes point to the correct owning team and on-call schedule.
- [ ] Triggering, non-triggering, resolution, and telemetry-loss scenarios have been tested.

## Conclusion

Detecting localized failures requires measuring service health at the exact scope users experience. Combine SLIs across meaningful routes, regions, and cohorts; check sample traffic; weigh against SLOs and impact; then group, inhibit, and route alerts by cause and ownership. A good alert helps the on-call team rapidly see who is affected, which part is failing, and what action can restore the service.
