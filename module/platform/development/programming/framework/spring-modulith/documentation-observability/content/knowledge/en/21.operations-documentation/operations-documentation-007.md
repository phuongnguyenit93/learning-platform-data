# Documenting dashboards, alerts, and runbooks for Spring Modulith

## 1. Why is operational documentation needed?

A Spring Boot application organized with **Spring Modulith** can run as a modular monolith: business modules such as `orders`, `inventory`, `payments`, and `notifications` are deployed together in one service while maintaining distinct boundaries and responsibilities. When the system is running, development teams need to understand which modules are active, which modules produce errors or latency, how events are published, and what to do when alerts fire.

Metrics, logs, and traces provide the data; **dashboards, alerts, and runbooks turn that data into a consistent way of working**:

- Dashboards help observe trends and isolate issues.
- Alerts notify when a symptom crosses an actionable threshold.
- Runbooks guide on-call engineers through verification, investigation, mitigation, and service recovery.

Documentation must accurately reflect the application's structure and runtime behavior. With Spring Modulith, this means using the exact same technical module identifier across the module graph, module entry spans, metrics, and log fields, while also clearly explaining the limits of each signal.

## 2. Three document types form one operational workflow

| Document | Primary question | Required content |
| --- | --- | --- |
| **Dashboard** | How is the system behaving? | SLI/SLO, traffic, errors, duration, event activity, saturation, filters, and links |
| **Alert** | When is attention or action needed? | Condition, threshold, evaluation window, pending duration, severity, recipients, and links |
| **Runbook** | What to do when the alert fires? | Verification, impact assessment, investigation steps, mitigation actions, escalation, and closure criteria |

A good alert links to the relevant dashboard and the appropriate runbook. Dashboards should also link to the trace backend, log search, and module metadata. That way, the on-call engineer can go from an aggregate signal to a concrete execution trace without guessing where to look.

```mermaid
flowchart TD
    A[Metrics, logs, traces, module metadata] --> B[Dashboard]
    A --> C[Alert rules]
    C --> D[Alert notification]
    D --> E[Runbook]
    E --> B
    E --> F[Trace and log investigation]
    F --> G[Mitigation and recovery]
    G --> H[Review and update documentation]
```

## 3. Standardize module identifiers before building dashboards

Spring Modulith can expose the module structure via the Actuator endpoint `/actuator/modulith` and instrument Spring components in a module's API to produce Micrometer spans. Module entry spans carry these tags:

| Tag | Meaning |
| --- | --- |
| `module.identifier` | Technical identifier of the module, e.g. `orders` |
| `module.name` | Display name of the module |
| `module.invocation-type` | Invocation type, e.g. `bean` or `event listener` |
| `module.method` | Method invoked on the module |

Use the technical identifier as the consistent key throughout documentation. For example, dashboards filter on `module.identifier=orders`, traces show `module.identifier=orders`, and runbooks also refer to that exact module as `orders`.

Do not use display names as keys if they might change for presentation purposes. Do not infer modules from package strings in dashboards. Cross-check module identifiers against the module metadata of the exact running application version.

Spring Modulith 2.2 provides the Insight starter to enable Actuator and observability support:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>
```

The application still needs an appropriate registry/exporter to send metrics to the monitoring system and a tracing backend to export spans. Manage versions using the Spring Modulith BOM compatible with the project's Spring Boot version.

## 4. Verify actual data before writing documentation

Do not write queries or alerts based on guessed metric names. Before creating dashboards, verify the actual data in the application:

```bash
# List available meters
curl -sS http://localhost:8080/actuator/metrics

# Inspect the module invocation meter by Micrometer name
curl -sS http://localhost:8080/actuator/metrics/module.invocations

# Filter by technical module identifier
curl -sS "http://localhost:8080/actuator/metrics/module.invocations?tag=module.identifier:orders"

# Inspect Prometheus exposition
curl -sS http://localhost:8080/actuator/prometheus | grep module_invocations
```

The default observation name of `ModulithContext` is `module.invocations`. Spring Boot automatically registers `DefaultMeterObservationHandler` on `ObservationRegistry`, creating metrics for completed observations. Therefore, in standard Spring Boot setups, the module invocation Timer can be used to build duration distributions. However, verify the actual registry and exposition: conventions can be customized, metrics can be filtered, or the registry might not be configured as expected.

With Prometheus, meter names are typically normalized—for example, Timer `module.invocations` may be exported as `module_invocations_seconds`, along with histogram series `_bucket`, `_count`, and `_sum`. Label names may also be normalized, such as `module.identifier` becoming `module_identifier`. Verify on the endpoint rather than assuming all naming conventions are identical.

If the Timer exists but lacks histograms or SLO buckets, configure them by meter ID in `application.yml`:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        module.invocations: true
      slo:
        module.invocations: 100ms,250ms,500ms,1s,2s
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus,modulith
```

This example assumes the Prometheus registry and Spring Modulith Insight are on the runtime classpath. Only expose administrative endpoints on controlled networks; the `500ms` bucket must appear in the exposition before using the SLO query below.

Spring Modulith also provides event counters such as `module.events.published` and per-module/event-type metrics. They measure event publication activity; they do not prove listeners processed successfully or completed. If you need to track consumer completion, backlog, or retries, add signals from the event publication registry, broker, or corresponding custom metrics.

## 5. Designing dashboards around operational questions

A good dashboard should answer concrete questions and guide the viewer from overview to detail. It can be organized into four tiers.

### 5.1. Service overview

Start with signals closest to user experience:

- **Rate:** requests/second and module invocations/second.
- **Errors:** request error rate, failed event publications, or listener failures if instrumented.
- **Duration:** p50/p95/p99 latency of HTTP requests and module invocations.
- **Saturation:** CPU, heap, GC, thread pools, connection pools, queues, and related resources.

This follows the RED (Rate, Errors, Duration) method, adding saturation to spot resources nearing capacity. The service-level dashboard needs to answer: are users affected, how severely, and when did the issue begin?

### 5.2. Module overview

A per-module summary table lets you compare modules across the system:

| Module | Invocation rate | p95 duration | Error / failure | Event activity |
| --- | --- | --- | --- | --- |
| `orders` | Invocations/second | Tail latency | Errors if corresponding metric exists | Published events |
| `inventory` | Invocations/second | Tail latency | Errors if corresponding metric exists | Published events |
| `payments` | Invocations/second | Tail latency | Errors if corresponding metric exists | Published events |
| `notifications` | Invocations/second | Tail latency | Errors if corresponding metric exists | Published events |

This table is a dashboard skeleton; only include a column when the corresponding metric actually exists. Do not infer module error rate from a duration Timer if the Timer lacks a reliable outcome tag.

### 5.3. Module detail

When selecting a module, display:

- Invocation rate over time.
- p50, p95, and p99 duration.
- Percentage of invocations meeting the SLO threshold.
- Invocation breakdown by `module.invocation-type` if that dimension is useful.
- Event publication rate by event type.
- Traces near the time of an anomaly.
- Relevant resource metrics and downstream dependencies.

Do not turn `traceId`, `spanId`, order ID, or user ID into metric labels. Those values belong in trace/log search; they cause very high cardinality if used in time series.

### 5.4. Dependency and event flow

Use the module graph to show static dependencies and use traces to view runtime interactions. The two views complement each other:

| Source | Used to answer |
| --- | --- |
| `/actuator/modulith` | Which modules exist and what dependencies are detected at runtime? |
| `ApplicationModules.verify()` | Does the module structure obey architectural rules? |
| Module entry spans | Which modules did an actual request pass through? |
| Event metrics | Which module published events and which event types appeared? |
| Traces | Which span/module/dependency holds the latency or error? |

Do not turn the entire graph into metric labels. The graph is structural data; dashboards should use it as a link or descriptive reference for navigation.

## 6. Documenting dashboard metadata and reading instructions

Every dashboard should have a header description or Text panel containing:

| Field | Example content |
| --- | --- |
| Name | Shop application — Module operations |
| Purpose | Monitor traffic, latency, and event activity per application module |
| Scope | One service, one environment, and instrumented modules |
| Owner | Team responsible for maintaining the dashboard |
| Data sources | Prometheus, trace backend, and log backend |
| Variables | `environment`, `service`, `module_identifier`, `instance` |
| Refresh | Aligned with scrape interval and investigative needs |
| SLO | Latency/error thresholds agreed by the team |
| Limitations | Low-traffic modules have noisy percentiles; async work has its own lifecycle |
| Links | Runbooks, alert list, trace search, and module metadata |

Each panel also needs a title, unit, query description, and threshold meaning. For example, a p95 panel should state clearly that it is p95 over a 5-minute window, in seconds, aggregated from histogram buckets across which instances.

Use template variables to reuse a dashboard across multiple environments or modules. Design drill-downs from service overview to module detail, then to traces/logs. Do not duplicate a separate dashboard copy for each module if only a filter variable differs.

## 7. Sample queries for module dashboards

The queries below assume Prometheus exposition has been verified to contain the corresponding series and `module_identifier` label. Adjust metric/label names based on actual exposition.

### 7.1. Invocation rate by module

```promql
sum by (module_identifier) (
  rate(module_invocations_seconds_count[5m])
)
```

This query returns invocations per second per module over a 5-minute window.

### 7.2. p95 duration by module

```promql
histogram_quantile(
  0.95,
  sum by (le, module_identifier) (
    rate(module_invocations_seconds_bucket[5m])
  )
)
```

Aggregate buckets by `le` and module before calling `histogram_quantile()`. Do not compute p95 per instance and then average those p95 values.

### 7.3. Fraction of invocations under 500 ms

If the histogram has the exact bucket `le="0.5"`:

```promql
sum by (module_identifier) (
  rate(module_invocations_seconds_bucket{le="0.5"}[5m])
)
/
sum by (module_identifier) (
  rate(module_invocations_seconds_count[5m])
)
```

This query returns the ratio of invocations completing in at most 500 ms. If this bucket does not exist yet, configure SLO buckets in Micrometer and verify the exposition before using the query.

### 7.4. Event publication rate

If the aggregate counter is exported as `module_events_published_total`:

```promql
sum by (module_identifier) (
  rate(module_events_published_total[5m])
)
```

Metric and label names depend on the registry's naming convention. The publication metric shows that events were published; do not use it as proof that consumers finished processing them.

## 8. Writing alerts around symptoms and actions

An alert should describe an operationally meaningful condition, have an owner, and point to a next action. Do not create an alert for every metric simply because a query can be written.

An alert definition should clearly specify:

| Field | Content |
| --- | --- |
| Alert name | Stable name, easy to find in rules and notifications |
| Symptom | What is affecting the system/users |
| Expression | PromQL or evaluation condition |
| Threshold | Threshold value and unit |
| Evaluation window | Data window used for computation |
| Pending duration | Duration the condition must hold continuously |
| Severity | Info, warning, or page according to policy |
| Labels | Service, environment, module identifier, team/severity |
| Annotations | Summary, description, dashboard URL, and runbook URL |
| Owner | Team responsible for responding |

For module duration, p95 exceeding 500 ms can be an investigative warning. However, a slow module span does not automatically mean an end-to-end request breached its SLO: spans can be nested, part of the work may run asynchronously, or a low-traffic module may have a small statistical sample. Alert on user-facing symptoms at the service/API tier; module alerts help isolate the cause and aid diagnostics.

### 8.1. Example alert rule for module duration

The example below assumes the Timer and histogram are verified, the module ID is exported as the `module_identifier` label, and 500 ms is the agreed warning threshold:

```yaml
groups:
  - name: spring-modulith-operations
    rules:
      - alert: ModulithModuleP95DurationHigh
        expr: |
          (
            histogram_quantile(
              0.95,
              sum by (le, module_identifier) (
                rate(module_invocations_seconds_bucket[5m])
              )
            ) > 0.5
          )
          and on (module_identifier)
          (
            sum by (module_identifier) (
              rate(module_invocations_seconds_count[5m])
            ) > 0.1
          )
        for: 10m
        labels:
          severity: warning
          service: shop-app
        annotations:
          summary: "Module {{ $labels.module_identifier }} has high p95 duration"
          description: "The p95 module invocation duration is above 500 ms for at least 10 minutes."
          dashboard_url: "https://grafana.example.internal/d/shop-modules"
          runbook_url: "https://docs.example.internal/runbooks/module-duration"
```

The URLs are placeholders to be replaced with real internal addresses. The rate condition acts as a volume guard to reduce alerts triggered by overly sparse samples; the 0.1 invocations/second threshold and `for: 10m` are examples only and must be tuned to each module's traffic/SLO. For low-traffic yet critical modules, design synthetic probes or separate alerts instead of letting a volume guard suppress incidents.

Prometheus supports `for` so a condition must persist continuously before the alert transitions to firing. Annotations can contain descriptions, current values, and runbook links. Alertmanager handles grouping, silences, inhibition, and sending notifications according to routing policies.

### 8.2. Distinguishing alerts, no data, and scrape failures

Having no module samples can mean several things:

- The module was not invoked during that window.
- Prometheus failed to scrape the application.
- The application did not export the metric.
- The metric name or label changed after deployment.
- Module observations were not produced because instrumentation is inactive.

Do not interpret all missing-data cases as zero latency or a healthy module. Create separate alerts for target scrape failures and inspect the telemetry pipeline. For rarely invoked modules, use scheduled checks or appropriate synthetic probes.

## 9. Writing runbooks so on-call engineers can act

A runbook is a guide to handling a specific situation, not general architecture documentation. The on-call engineer needs to know what the alert means, what the impact is, where to check, and when to escalate for help.

A runbook should follow this structure:

1. **Purpose and scope:** which alert triggers it, and which services/modules are involved.
2. **Potential impact:** which users or business flows may be affected.
3. **Trigger conditions:** threshold, window, severity, and signal limitations.
4. **Links:** dashboards, trace search, log search, deployments, and module metadata.
5. **Initial verification:** confirm the alert is still firing, latest data, and affected instance scope.
6. **Investigation:** ordered checks across metrics, traces, logs, dependencies, and infrastructure.
7. **Mitigation:** approved actions and conditions for applying them.
8. **Escalation:** teams or roles to contact when beyond scope.
9. **Recovery and incident closure:** criteria confirming stability.
10. **Follow-up:** evidence to archive, issues to file, and documentation to update.

Each step should include concrete commands or paths where needed, expected results, and what to do when results deviate. Never place secrets, tokens, or credentials directly inside a runbook.

## 10. Sample runbook: abnormal module duration increase

### Alert

`ModulithModuleP95DurationHigh` — a module's p95 duration exceeds the configured threshold continuously.

### Potential impact

- Requests calling the module synchronously may experience increased latency.
- Business flows depending on that module may slow down accordingly.
- Event listeners may take longer to process if the alert measures the consumer lifecycle.
- Users may not be impacted yet if the module invocation runs in the background or off the critical path.

### Verification

1. Open the notification and confirm the alert is still firing.
2. Open the dashboard filtered by `service`, `environment`, and `module_identifier`.
3. Check p95, invocation rate, instance count, and when the increase started.
4. Confirm Prometheus scraping is still active and histograms have fresh samples.
5. Compare overall HTTP latency to determine end-to-end impact.

### Investigation

1. Open traces during the alert window, filtered by module identifier.
2. Inspect the module entry span and its child spans.
3. Check relevant databases, HTTP clients, message brokers, connection pools, and executors.
4. Compare the start time against recent deployments/configuration changes.
5. Check CPU, heap, GC pauses, thread pool queues, and database connection saturation.
6. If it is an event listener, inspect event publication/processing states and backlogs using corresponding metrics or tools.
7. Cross-check module dependencies in `/actuator/modulith` to understand involved modules.

### Mitigation

- If strongly correlated with a recent deployment, execute the approved rollback procedure.
- If a downstream dependency is overloaded, coordinate with that dependency's owner before increasing concurrency or retries.
- If queues are growing, inspect consumer capacity and backpressure; do not scale workers unboundedly.
- If only one instance is anomalous, verify instance health and replace it per deployment procedures.
- Record timestamps and actions taken so other teams can continue investigating seamlessly.

### Recovery criteria

- The alert clears and does not re-fire within the agreed observation window.
- p95 and SLO compliance rate return to baseline.
- Error rates, queues, and resource saturation stabilize.
- End-to-end business flows have been verified successfully.
- Dashboards and traces show no new anomalies.

### Escalation

Escalate to the module or dependency owner when the root cause lies outside the service team's scope. For broad impact on request SLOs, page the incident commander/on-call lead per organizational policy.

## 11. Attaching dashboards and runbooks to alert notifications

Alert notifications should carry enough context for the on-call engineer to begin immediately:

- Alert name and severity.
- Service, environment, and module identifier.
- Current value, threshold, and evaluation window.
- Start timestamp.
- Dashboard link pre-filtered by service/module/time range if supported by the platform.
- Specific runbook link.
- Owner or routing group.

Example annotations:

```yaml
annotations:
  summary: "High duration in module {{ $labels.module_identifier }}"
  description: "p95={{ $value }} seconds. Check the module operations dashboard."
  dashboard_url: "https://grafana.example.internal/d/shop-modules"
  runbook_url: "https://docs.example.internal/runbooks/module-duration"
```

Use stable labels for Alertmanager grouping and routing. Do not put trace IDs, span IDs, order IDs, or dynamic request values into alert labels; they multiply alert instances and hinder deduplication. You can put a generic trace search link in the runbook and let the on-call engineer filter by time range and module.

## 12. Managing documentation as code

Dashboards, alert rules, and runbooks should be version-controlled alongside the application or in an operations repository with clear review processes. Example layout:

```text
observability/
  dashboards/
    shop-module-operations.json
  alerts/
    module-duration.rules.yml
    event-publication.rules.yml
  runbooks/
    module-duration.md
    event-processing.md
  README.md
```

Folder names are only suggestions; actual organization may follow platform team conventions or a separate repository.

Maintenance rules:

- Changes to metric names, tags, module identifiers, or SLOs must update dashboards/alerts/runbooks alongside code changes.
- Every alert rule must have an owner and a runbook URL.
- Dashboards need consistent titles, tags, descriptions, and variables.
- Do not leave experimental dashboards or orphaned copies without owners.
- Record version, last verified date, and compatible application scope.
- Periodically review queries, thresholds, links, and access permissions.
- Never commit credentials, tokens, or sensitive production data into dashboard JSON or runbooks.

Grafana supports provisioning/dashboard JSON so dashboards can be managed as code. Prometheus rule files are also YAML that can be validated with `promtool`. Operational documentation changes should be reviewed just like engineering changes.

## 13. Pre-publish quality checks

Operational documentation is only useful if links and queries actually work. Before promoting to production, check:

| Component | Check | Expected result |
| --- | --- | --- |
| Module identity | Compare identifier in dashboard, traces, and Actuator | Identical technical ID |
| Metric query | Run query in Prometheus against real data | Correct units and labels |
| Histogram | Verify buckets required for SLO | Target buckets exist |
| Dashboard variables | Select service/module/environment | Panels update accurately |
| Alert rule | Validate syntax and test against sample data | Valid rule, no unintended alerts |
| Alert links | Open dashboard/runbook from sample notification | Correct page and scope |
| Runbook | Have someone else follow it in staging | Clear steps, verifiable outcomes |
| Access control | Check permissions on dashboards/logs/traces | Authorized groups only |
| Ownership | Confirm owner and escalation path | Clear responsible party |

Validate Prometheus rule syntax:

```bash
promtool check rules observability/alerts/module-duration.rules.yml
```

If rule fixtures exist, use rule unit tests to verify pending/firing states and labels. For dashboards, test JSON/provisioning in a staging Grafana environment before release.

## 14. Common mistakes when writing operational documentation

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Dashboard has many panels but no clear goal | On-call engineers waste time hunting for key signals | Start from operational questions and order from overview to detail |
| Alert only has a name and threshold | Recipients do not know the impact or next step | Add summary, description, dashboard URL, and runbook URL |
| Runbook only describes architecture | Does not guide incident handling | Write verification, investigation, mitigation, and recovery steps |
| Guessing metric names | Queries return no data or miscalculate | Check Actuator and Prometheus exposition |
| Using trace ID as a label | Cardinality and alert instance counts explode | Use trace IDs in trace/log search |
| Treating event published as event completed | May draw wrong conclusions about consumers | Measure processing state/backlog separately |
| Treating module span duration as request latency | False alerts with async or nested spans | Cross-check HTTP SLIs and trace context |
| Missing volume guard or evaluation window | Alerts flap during low traffic | Tune window, `for`, and dedicated policies |
| Dashboard lacks owner/version | Queries and thresholds gradually go stale | Version-control, review, and assign ownership |
| Not checking links after deployment | Alerts point to nonexistent dashboards or runbooks | Verify links in CI/staging and release reviews |

## 15. Hands-on exercise: creating operational docs for `orders`

**Context:** the `shop-app` application has modules `orders`, `inventory`, `payments`, and `notifications`. The team wants to monitor module invocations, event publications, and traces to troubleshoot slow order placement flows.

| Step | Task | Completion criteria |
| --- | --- | --- |
| 1 | Verify Spring Modulith Insight and Micrometer registry | Module metadata and observation data are available |
| 2 | Inspect `module.invocations` meter and event counters | Names, tags, and units confirmed |
| 3 | Build service overview dashboard | Includes request rate, errors, duration, and saturation |
| 4 | Build module overview/detail | Filters by technical module ID and displays p95 duration |
| 5 | Add event activity panel | Shows event publications, explicitly noting it does not represent consumer completion |
| 6 | Write alert for chosen symptom | Includes expression, threshold, window, severity, and owner |
| 7 | Attach dashboard URL and runbook URL to annotations | Notifications link to the exact documents |
| 8 | Write module duration runbook | Includes verify, investigate, mitigation, escalation, and recovery |
| 9 | Test rules and dashboards in staging | Queries, links, and alerts work |
| 10 | Run a tabletop exercise with a teammate | On-call engineer locates the module and investigation steps without author explanation |

### 15.1. Self-check questions

1. **How do dashboards, alerts, and runbooks differ?** Dashboards observe, alerts notify on actionable conditions, and runbooks guide incident response.
2. **Why use technical module identifiers?** To keep a consistent key across the module graph, spans, metrics, and documentation.
3. **What does a module entry span tell you?** Invocation duration at the instrumented module entry point and module-identifying attributes.
4. **Does the event publication metric prove listeners completed?** No; separate processing/completion signals are required.
5. **Why do alerts need dashboard and runbook URLs?** So on-call engineers can move directly from a symptom to data and remediation steps.
6. **Should trace IDs be used as alert labels?** No; use them to search traces/logs to avoid high cardinality.
7. **Why inspect metric exposition before writing queries?** Metric names, labels, and histograms can vary by registry/convention/configuration.
8. **Who is responsible for updating documentation when module IDs or metrics change?** The service/module owner and observability asset owners per the agreed review process.

## 16. Key takeaways

Effective operational documentation connects **dashboard → alert → runbook → investigation → recovery**. Dashboards start from user experience and drill down to modules; alerts focus on actionable symptoms; runbooks provide verification, investigation, mitigation, escalation, and recovery criteria.

With Spring Modulith, use the technical module identifier as the unifying dimension, module entry spans to observe invocations, event counters to monitor publications, and `/actuator/modulith` to verify runtime structure. Verify actual metrics/labels before writing PromQL; never confuse published events with completed consumers or module duration with end-to-end request latency.

Put dashboards, alert rules, and runbooks under version control, assign owners, review them whenever code/metrics/SLOs change, and validate links before release. Operational documentation then becomes a testable, maintainable part of the modular system, helping on-call engineers understand what is happening and know what step to take next.

### References

- [Spring Modulith 2.2 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/2.2/production-ready.html): module Actuator, module entry spans, and event metrics.
- [Spring Modulith 2.2.0 API — ModulithContext](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/observability/ModulithContext.html): observation context and default convention name.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registry, Observation metrics, histograms, SLO buckets, and Prometheus endpoint.
- [Prometheus — Alerting practices](https://prometheus.io/docs/practices/alerting/): symptom-based alerting and reducing unactionable notifications.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expressions, `for`, labels, annotations, and Alertmanager.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing queries and validating rules with `promtool`.
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): RED/USE, dashboard variables, drill-down, documentation, and version control.
