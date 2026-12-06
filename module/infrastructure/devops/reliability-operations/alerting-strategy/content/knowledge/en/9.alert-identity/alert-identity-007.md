# Controlling Label Value Cardinality and Alert Explosion Risk

Labels help classify metrics and identify individual time series. Thanks to labels, operations teams can inspect requests by service, route, region, or instance and isolate where an issue is occurring. However, every distinct label combination creates a separate time series. Putting continuously changing values—such as user IDs, request IDs, or URLs containing identifiers—into labels can cause time series counts to grow rapidly. When those labels are preserved in alerting expressions, a single rule can spawn thousands or millions of alert instances.

In the operational alerting strategy DEVOPS_ALERTING_STRATEGY, controlling label cardinality is essential to keep telemetry, Prometheus, and on-call operations stable. The goal is to retain enough detail to identify blast radius and required action while bounding series counts and alert identities to manageable levels. Grouping in Alertmanager bundles notifications, but it does not replace controlling cardinality in metrics and alert expressions.

After this lesson, you will be able to:

- Distinguish label cardinality, time-series cardinality, series churn, and alert cardinality.
- Explain why each label combination generates a separate series or alert instance.
- Recognize labels with unbounded or continuously changing value domains.
- Normalize routes, statuses, exceptions, and classification dimensions before emitting metrics.
- Aggregate data before alerting to limit alert instance counts.
- Design labels and annotations for stable alert identity.
- Use grouping, inhibition, and monitoring queries to keep notification volume under control.
- Test cardinality and alert fan-out before promoting rules to on-call shifts.

## 1. How Labels Identify Time Series

In Prometheus, a time series is identified by its metric name together with its complete set of labels and values. Example:

    http_requests_total{
      service="checkout",
      method="POST",
      route="/orders",
      code="500",
      region="ap-southeast-1"
    }

One series represents a counter for POST requests to route `/orders` returning status 500 in the specified region. Whenever any label value changes, Prometheus treats it as a different time series.

Suppose a metric has the following dimensions:

- 4 services.
- 3 environments.
- 5 regions.
- 20 routes.
- 4 methods.
- 6 status code groups.

The theoretical maximum number of combinations is:

\[
4 \times 3 \times 5 \times 20 \times 4 \times 6 = 28,800
\]

Not every combination necessarily appears, but multiplication illustrates how label dimensions rapidly increase series counts. Adding a `user_id` with 100,000 values raises potential combinations by several orders of magnitude.

### Concepts to Distinguish

| Concept | Meaning | Example |
|---|---|---|
| Label cardinality | Number of distinct values a single label can take | `route` has 20 values; `user_id` has hundreds of thousands of values |
| Time-series cardinality | Number of unique series formed by a metric and its label combinations | Each `service`, `route`, `method`, `code` forms a series |
| Series churn | Rate at which new series appear and old series disappear over time | New pods are continuously created with different names |
| Alert cardinality | Number of alert instances generated from the output label combinations of an alert expression | An alert per pod and route can produce thousands of instances |

High cardinality and high churn are related but not identical. A metric with millions of stably existing series has high cardinality. A metric with a moderate concurrent series count whose pod or container names continuously rotate can generate high churn. Both put pressure on Prometheus, though investigation and mitigation differ.

## 2. Why High Cardinality Poses Risks

Every series requires metadata, a label set, indexing, and sample data. As series counts rise, Prometheus uses more memory and storage, processes more samples per scrape, works harder during compaction, and evaluates heavier queries.

Common impacts include:

- **Higher memory usage:** more active series increase head block and index overhead.
- **Higher ingestion load:** more scraped series mean more samples to receive and write.
- **Slow queries:** expressions must scan and aggregate more series.
- **Long rule evaluation:** recording rules and alerting rules may fail to finish within their evaluation interval.
- **Series churn:** many short-lived series increase series creation and cleanup overhead.
- **Loss of observability:** Prometheus can hit resource limits, drop scrapes, or delay dashboards and alerts.
- **Higher cost:** telemetry storage and processing grow significantly with series count and retention duration.

Cardinality is not merely a performance issue. When a dynamic label enters an alert expression, it can generate excessive alert instances, flooding responders with notifications for a single root cause.

## 3. Identifying High-Cardinality Labels

Risky labels typically have large, unpredictable value domains or change per request. Examples to avoid in metrics generally include:

- `user_id`, `account_id`, or `customer_id`.
- `request_id`, `trace_id`, or `session_id`.
- Emails, phone numbers, or personal identifiers.
- Full URLs containing resource IDs.
- Query strings or user search terms.
- Exception text, error messages, or dynamic SQL.
- Client IP addresses if the client pool is large and unbounded.
- Filenames, object keys, or user-defined resource names.

Example of avoiding raw paths in metrics:

    http_requests_total{
      route="/orders/948231",
      status="500"
    }

Another request creates `route="/orders/948232"`, `route="/orders/948233"`, growing without bound. Instead, normalize routes into templates:

    http_requests_total{
      route="/orders/{order_id}",
      status="500"
    }

All requests to the order-detail endpoint then map to one route value. When you need the specific failing order ID, use logs or traces with appropriate access controls and retention; metrics are not the place to store every request identifier.

### Labels with Finite Value Domains

Some labels are usually suitable because their value domains are bounded:

- `method`: `GET`, `POST`, `PUT`, `DELETE`, and supported HTTP methods.
- `status class`: `2xx`, `3xx`, `4xx`, `5xx`.
- `environment`: `production`, `staging`, `development`.
- `region`: deployed regions.
- `service`: registered services.
- `result`: `success`, `failure`, `timeout`, or standardized outcome groups.

Finite does not automatically guarantee safety. A `region` label can grow if every tenant defines custom regions. A `service` label can become unbounded if derived straight from user input. Verify the source of values and enforce practical domain limits.

## 4. Designing Operationally Useful Labels

A label should help answer a concrete operational question. Before adding a label, determine who will use it and which actions it distinguishes.

For example, the following questions call for different dimensions:

| Question | Potentially Useful Label | Keep in Metrics? |
|---|---|---|
| Which service is failing? | `service` | Yes, if the service list is governed |
| Which region is affected? | `region` | Yes, if the region set is finite |
| Which endpoint is slow? | Normalized `route` | Yes, if route count is controlled |
| Which method has a high error rate? | `method` | Yes, small value domain |
| Which specific request failed? | `request_id` | No; use logs or traces |
| Which user hit an error? | `user_id` | No; use event systems or controlled logs |
| Which exception occurred? | Standardized `exception_class` | Possibly, if class list is bounded |
| What is the exact error text? | `error_message` | No; volatile text belongs in logs |

Labels should be attached at instrumentation boundaries where their semantics are known. For instance, web frameworks know route templates after routing; middleware can classify status codes; service registries can supply standardized `service` and `environment`.

### Normalizing Before Emitting Metrics

If an application only sees raw URLs, use the router or a normalizer to map them to route templates. Do not try to fix cardinality after metrics are emitted if you can prevent it at instrumentation.

Examples:

- `/orders/12345` → `/orders/{order_id}`
- `/users/abc-xyz/profile` → `/users/{user_id}/profile`
- `/search?q=some-term` → `/search`
- `/products/987/reviews?sort=recent` → `/products/{product_id}/reviews`

Query strings generally should not become labels. If you must analyze a parameter with a small, meaningful domain, convert it into a dedicated allowlisted classification label.

### Classifying Exceptions and Errors

Instead of attaching full error messages as labels, categorize errors into stable groups:

- `timeout`.
- `connection_refused`.
- `validation_error`.
- `dependency_unavailable`.
- `internal_error`.

If you need to distinguish exception classes, use only standardized classes and monitor actual value counts. Never use stack traces or full exception messages as labels.

## 5. Limiting Cardinality with Aggregation

A key way to cut series counts is aggregating to the exact dimensions needed. If a dashboard shows RPS by `service` and `route`, there is no need to retain `instance`, `pod`, `request_id`, or `user_id` in the output.

Example total request rate by `service` and `route`:

    sum by (service, route) (
      rate(http_requests_total[5m])
    )

This expression calculates `rate` on each source series first, then sums series sharing `service` and `route`. Other labels like `instance` or `pod` are omitted from the output.

If only service-wide traffic is needed:

    sum by (service) (
      rate(http_requests_total[5m])
    )

Broader aggregation usually yields fewer output series, though localization narrows accordingly. Choose aggregation granularity by purpose:

- Overview dashboards: `service`, `region`, or `environment`.
- Incident investigation: may need `instance` or `route`.
- Service-wide SLOs: typically aggregated by `service` and SLO window.
- Infrastructure alerts: may retain `instance` or `device` when on-call responders act on specific resources.

Do not strip all labels merely to reduce cardinality. If an alert must pinpoint the affected region or service, retain those dimensions. The goal is removing unnecessary or uncontrolled dimensions.

### Computing Ratios After Aggregating Numerator and Denominator

When calculating error ratios, aggregate error rates and request rates over the exact same label set before dividing:

    (
      sum by (service, route) (
        rate(http_requests_total{code=~"5.."}[5m])
      )
      /
      sum by (service, route) (
        rate(http_requests_total[5m])
      )
    )

Do not take a simple average of per-instance ratios when traffic differs across instances. That weights every instance equally and skews the overall ratio. Service-level ratios require total error rate divided by total request rate over the same scope.

## 6. Alert Cardinality and Alert Identity

An alerting rule does not simply return true or false for the whole system. Each time series in the expression result can produce a separate alert instance. The instance's label set defines its alert identity.

Example:

    - alert: HighErrorRatio
      expr: |
        sum by (service, route, pod) (
          rate(http_requests_total{code=~"5.."}[5m])
        )
        /
        sum by (service, route, pod) (
          rate(http_requests_total[5m])
        ) > 0.05
      for: 5m
      labels:
        severity: page

If a service has 30 pods and 20 routes, this rule can spawn up to 600 alert instances for a single service, depending on which combinations have data. Adding `user_id` or `request_id` can push instance counts beyond what the on-call system can absorb.

When an alert does not require separate handling per pod or route, aggregate first:

    - alert: HighServiceErrorRatio
      expr: |
        (
          sum by (service) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total[5m])
          )
        ) > 0.05
      for: 5m
      labels:
        severity: page
        team: checkout-oncall
      annotations:
        summary: Service error ratio is high
        description: Check service-level error ratio and affected routes.

This rule generates at most one alert instance per service with matching output series. On-call teams can open dashboards to break down routes and instances during investigation.

### When to Keep Instance or Route in Alerts

Keep granular labels when each target genuinely requires separate action. For example:

- A specific storage node has disk errors requiring routing to the infrastructure team.
- A region loses connectivity requiring network or regional team intervention.
- A dedicated queue exceeds its backlog limit and has a different owner.
- A payment route has a distinct SLO or remediation procedure.

If multiple alert instances all trigger the exact same action, aggregate at the service or resource-pool level and surface detailed breakdowns in dashboards, annotations, or investigation links.

## 7. Alert Labels: Identity vs. Context

In alerting rules, labels define alert identity and are used for routing, grouping, or inhibition. Annotations supply descriptive content and context for recipients.

Example stable labels:

    labels:
      severity: page
      service: checkout
      team: checkout-oncall
      environment: production

Example annotations:

    annotations:
      summary: Checkout error ratio is high
      description: Error ratio is above the service threshold.
      runbook_url: https://runbooks.example.invalid/checkout/high-error-ratio

Labels should remain stable throughout an alert's lifecycle. If a label changes continuously per request or metric value, the alert engine can treat each label set as a different alert instance. Pending timers, start times, grouping, and notifications can then churn continuously.

Place volatile content in annotations if responders need to see it without using it to identify the alert. For example, descriptions can display current values, normalized routes, or a dashboard link. Still, annotations should not hold sensitive data or huge blobs of text.

Do not put current measured values in labels just for display. For example, a label `value="97.3"` changes on every evaluation and creates a new alert identity. Keep values in annotations or linked charts.

### Stabilizing Labels to Prevent Flapping

If alerts are generated per pod and pod names change on every deployment, old alert instances resolve and new instances start. That may be desired when tracking individual pods, but is inappropriate for service-level alerting.

If the goal is service alerting, keep `service` stable and omit `pod` from the output aggregation. If the goal is node alerting, retain `instance` or `node` because that is the unit of action.

## 8. Alertmanager Grouping Reduces Notification Count

Grouping bundles alert instances sharing specific labels into one notification group. For example, multiple failing routes can be delivered in a single notification per service and cluster.

Illustrative config example:

    route:
      receiver: platform-oncall
      group_by:
        - alertname
        - service
        - cluster
      group_wait: 30s
      group_interval: 5m
      repeat_interval: 4h

    receivers:
      - name: platform-oncall
        webhook_configs:
          - url: https://alerts.example.invalid/webhook

Grouping cuts down the number of individual notifications sent to responders. One notification can include multiple member alert instances and allow responders to expand individual details.

**Grouping does not reduce time series counts or alert instance counts.** Prometheus still evaluates the expression and generates alerts per label set. Grouping only controls how Alertmanager bundles and delivers notifications. If cardinality is too high, fix instrumentation or PromQL aggregation; expanding `group_by` alone does not relieve series load or alert state overhead.

Select `group_by` to match the scope one recipient can handle together. Useful labels typically include `alertname`, `service`, `cluster`, `region`, or `team`. Do not group by high-cardinality labels if the goal is lowering notification volume.

## 9. Inhibition and Deduplication

Inhibition prevents sending notifications for lower-tier alerts when a higher-tier alert is firing and both share the same scope across designated labels. For example, when a cluster is confirmed offline, warning alerts for services in that cluster can be suppressed if they are merely downstream symptoms of the same root cause.

Inhibition reduces notification noise, but it does not delete alert instances. Inhibited alerts still exist and continue to be evaluated.

Deduplication prevents the routing layer from resending identical notifications across equivalent evaluation cycles or state updates. It is not a metric cardinality reduction mechanism. Distinguish:

- Aggregation in PromQL: cuts output series count by summing/aggregating.
- Grouping: bundles multiple alert instances into one notification.
- Inhibition: temporarily suppresses lower-tier notifications when a matching higher-tier alert fires.
- Deduplication: avoids resending identical notifications.
- Relabeling or metric relabeling: drops or normalizes labels before storing series; use intentionally.

Each technique operates at a different layer. Never use grouping or inhibition to mask an uncontrolled-cardinality metric design.

## 10. Measuring and Monitoring Cardinality

Track trends in series count, new series creation rate, and firing alert instance counts.

Useful internal Prometheus metrics often include:

- `prometheus_tsdb_head_series`: current number of series in the head block.
- `prometheus_tsdb_head_series_created_total`: total series created in the head over the metric's lifetime.
- `scrape_samples_post_metric_relabeling`: sample count after metric relabeling per scrape target.
- `prometheus_rule_evaluations_total`: number of rule evaluations.
- `prometheus_rule_evaluation_failures_total`: number of failed rule evaluations.
- `prometheus_rule_group_last_duration_seconds`: duration of the latest rule group evaluation.

Metric names and availability can depend on the Prometheus version. Inspect the `/metrics` endpoint of your running Prometheus instance before building dashboards or alerts.

You can check firing alert instance counts by `alertname` and `service`:

    count by (alertname, service) (
      ALERTS{alertstate="firing"}
    )

This query counts firing alert series by `alertname` and `service`, assuming alerts carry a `service` label. Use it to catch a rule unexpectedly spawning many instances. Set baseline-aware thresholds, such as alerting when firing instances for a rule spike abnormally.

To estimate series counts per metric name for a job:

    count by (__name__) (
      {job="checkout"}
    )

This query can be expensive over broad scopes. Restrict by `job` or metric and use Prometheus's built-in cardinality analysis tools for deeper investigation.

To count distinct `route` values for a metric:

    count(
      count by (route) (
        http_requests_total{job="checkout"}
      )
    )

This counts distinct `route` values appearing in the selected series set. Avoid running system-wide label cardinality queries routinely if they create heavy load; run them during scoped investigations and monitor query cost.

## 11. Process for Controlling Labels and Alert Identity

A label governance process can include:

1. **Define the operational question.** Which classification, routing, or action must the label support?
2. **Identify the value source.** Do values come from managed config, a router, a service registry, or user input?
3. **Estimate cardinality.** Count current values and project growth across services, regions, routes, and instances.
4. **Enforce allowlists or normalization.** Use enums and route templates; strip query strings, dynamic IDs, and free text.
5. **Choose alert aggregation level.** Retain only dimensions where each alert instance requires distinct handling.
6. **Separate labels and annotations.** Labels serve identity and routing; annotations carry explanatory content.
7. **Design grouping and inhibition.** Bundle notifications by the scope responders can handle.
8. **Measure post-deployment.** Monitor series count, churn, rule evaluation duration, and alert instance count.
9. **Set control thresholds.** Alert when cardinality or alert fan-out exceeds agreed baselines and limits.
10. **Review periodically.** Remove unused labels and update conventions as services, routes, or ownership evolve.

Treat a new label as a telemetry schema change. Review it before release, especially on ubiquitous metrics like requests, latency, or resource usage.

## 12. Testing Series and Alert Explosion Risks

Before releasing new metrics or rules to production, test:

| Scenario | How to Test | Expected Result |
|---|---|---|
| Dynamic routes | Send requests with many different IDs | All map to the route template |
| User/request IDs | Generate many requests with distinct IDs | IDs never appear in metric labels |
| Status labels | Generate various response codes | Values map to defined status classes |
| Pod churn | Replace pods in a test environment | Old and new series are bounded; service aggregation does not multiply alerts needlessly |
| Multiple failing routes | Trigger errors across several routes in one service | Alerts aggregate at the right level and notifications group properly |
| Alert label changes | Vary dynamic labels in test data | Detect unexpected alert identity shifts |
| Cardinality spike | Increase label value counts in staging | Cardinality dashboards and guard alerts catch the trend |
| Grouping | Trigger multiple alerts sharing group labels | One group notification contains the expected member instances |
| Inhibition | Trigger parent and child alerts | Child alerts are inhibited within scope; root alert remains active |
| Rule fan-out | Inspect expression output series count | Alert instance count stays within operational limits |
| Rule performance | Monitor group evaluation duration | Rules finish within the expected evaluation interval |

Compare series counts and alert instance counts before and after changes. Test both under normal load and when many routes or instances fail simultaneously, since fan-out often surfaces only during broad outages.

## 13. Common Mistakes

- **Using `request_id` or `user_id` as labels.** Value domains are practically unbounded and continuously create new series.
- **Using full URLs instead of route templates.** Resource IDs and query strings inflate cardinality.
- **Putting error messages in labels.** Text varies per request; classify into stable groups and keep details in logs.
- **Keeping too many dimensions in aggregations.** A service-level alert does not need `instance`, `pod`, and `request` labels.
- **Averaging per-instance error ratios.** Skews weighting; divide total error rate by total request rate instead.
- **Putting metric values in alert labels.** Every value change can create a new identity.
- **Confusing grouping with cardinality reduction.** Grouping cuts notification count, not series or alert instance count.
- **Using inhibition to hide poor design.** Inhibited alerts still exist and consume evaluation resources.
- **Ignoring series churn.** Concurrent series counts may look stable while huge volumes of new series are created continuously.
- **Adding labels without review.** A single new label on a high-volume metric can multiply cardinality exponentially.
- **Failing to test alert fan-out.** One outage can generate thousands of alert instances and overwhelm on-call responders.

## 14. Self-Check

1. How does label cardinality differ from time-series cardinality?
2. Why can adding a label with 100,000 values cause series counts to surge?
3. Distinguish high cardinality from high series churn.
4. Why are route templates safer than full URLs?
5. When should an `instance` label be kept in an alert?
6. Why can changing an alert label create a new alert identity?
7. At which layer do grouping and inhibition reduce noise? Do they reduce series counts?
8. How do you count firing alert instances per service?
9. When should data go into annotations instead of labels?
10. What should you test to catch alert fan-out before on-call shifts?

**Suggested Answers:** Label cardinality is the number of distinct values for one label; time-series cardinality is the number of series formed by a metric and its label combinations. A label with a large value domain multiplies potential combinations dramatically. High cardinality means many coexisting series, whereas high churn means series are continuously created and retired. Route templates collapse URLs containing IDs into one stable value. Keep `instance` when remediation must target that specific instance; for service-level alerts, aggregate first. Labels are part of alert identity, so changing a label can produce a new instance. Grouping and inhibition control notifications; they do not reduce series. You can run `count by (alertname, service)` on firing `ALERTS`. Annotations fit changing descriptive values that do not need to identify the alert. Test multiple routes, pod churn, dynamic labels, output series counts, grouping, inhibition, and rule evaluation duration.

Good labels help responders see the exact scope of an issue. Uncontrolled labels bloat telemetry and generate floods of hard-to-handle alert instances. By normalizing values, bounding aggregation dimensions, keeping alert identity stable, and applying grouping or inhibition at the right layer, an alerting system can scale while keeping signals clear, useful, and actionable.
