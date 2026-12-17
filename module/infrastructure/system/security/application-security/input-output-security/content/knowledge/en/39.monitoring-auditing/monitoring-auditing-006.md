# Alerting on Increases in Reject Rates or 5xx Errors

Within the SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY module, rejected requests and server errors are critical signals that data controls are experiencing issues. A rising reject rate can indicate clients sending contract-violating payloads, bots probing endpoints, an input exploitation campaign, or validation regressions after a deployment. A rising HTTP 5xx rate can reflect code bugs, unstable dependencies, resource exhaustion, or overload triggered by malicious requests.

An actionable alert must answer three questions: which signal is rising, whether the increase exceeds baseline/SLO severely enough to matter, and what the recipient should do immediately. Alerts based purely on absolute error counts trigger false positives during traffic growth; alerts based purely on percentages miss incidents at low traffic. You must combine ratios, minimum sample sizes, persistence duration, impact severity, and deployment context.

This lesson explains how to define reject and 5xx metrics, select proper denominators, configure windows and thresholds, reduce noise, protect telemetry data, link alerts to dashboards/runbooks, and test rules. The goal is early detection of both operational failures and signs of attack without turning monitoring into a collection point for sensitive payloads.

## 1. Distinguishing Rejects, Client Errors, and Server Errors

Never lump every unsuccessful response into a single metric.

- **Reject:** a request actively denied by policy, such as schema validation failure, disallowed file type, request exceeding size limits, or rate limiting.
- **Client error 4xx:** a request not processed per contract, including malformed requests, authentication/authorization failures, not found, conflicts, and rate limits. Not every 4xx is a security reject.
- **Server error 5xx:** the server cannot fulfill the request due to internal errors or dependency failures, such as 500, 502, 503, and 504.
- **Transport failure:** a request terminated before the server builds a response; requires a separate metric if ingress/proxy telemetry captures it.
- **Business rejection:** business logic rejects a protocol-valid operation, such as exhausted quota or invalid state transitions. This is not necessarily a security issue or a 4xx.

A validation failure typically returns 400 or 422 per API contract. An unauthorized request may return 403 or 404 per policy. Rate limiting may return 429. These cases must be categorized clearly so alerts fire only on signals the operations team genuinely needs to act on.

Do not treat every 4xx as an attack. Users submit forms missing fields, mistype inputs, outdated mobile apps call APIs, or crawlers hit non-existent routes. Distinguish expected rejections, policy rejections, and abuse indicators.

## 2. Defining Metrics Before Setting Alerts

Metrics must use consistent names, units, labels, and semantics across services, gateways, and dashboards. If multiple layers count the same request repeatedly, alerts can exaggerate an incident.

Reference metric set:

| Metric | Type | Meaning |
|---|---|---|
| http_server_requests_total | Counter | Total requests processed by the server, broken down by route/method/status |
| input_rejections_total | Counter | Total requests rejected by validation or input policy |
| security_policy_rejections_total | Counter | Total times security policies rejected a request |
| http_server_request_duration_seconds | Histogram | Request latency |
| CPU utilization | Gauge | CPU pressure |
| Memory/heap utilization | Gauge | Memory pressure |
| http_server_active_requests | Gauge | Currently in-flight requests |
| dependency_requests_total | Counter | Dependency call outcomes |

Choose metrics based on available observability. There is no need to invent new metrics if the framework already provides sufficient detail and distinguishes routes and statuses cleanly.

Counters increase monotonically over a process lifetime; when a process restarts, the metrics system handles resets during rate calculations. Never use a gauge to count cumulative errors. For histograms, choose buckets aligned with latency/SLO targets rather than relying solely on averages.

Every metric must clearly define:

- Where it is counted: ingress, application handler, or domain policy.
- Whether it counts once per request or once per attempt.
- Whether health checks, synthetic requests, or internal calls are included.
- How mid-flight cancelled requests are classified.
- How gateway/client retries affect sample counts.
- Whether status comes from the final response or per attempt.

Document semantics in dashboards and runbooks so teams never compare metrics with mismatched denominators.

## 3. Reject Rate and Denominator

Reject rate is typically calculated as:

\[
\text{reject rate} =
\frac{\text{rejected requests in window}}
{\text{total eligible requests in the same window}}
\times 100\%
\]

The denominator must match the measurement target. To measure the proportion of requests rejected by input validation, use total requests to the endpoints enforcing that validation. Never use total system-wide traffic as the denominator if unrelated endpoints dominate volume.

For example, if an upload endpoint group receives 10,000 requests in 5 minutes and 400 are rejected by file policy, the reject rate is 4%. If there are only 100 requests and 20 are rejected, that is 20%; the percentage is high, yet the low count may not warrant paging.

Track all of the following:

- Reject rate.
- Absolute reject count within the window.
- Total eligible requests.
- Affected actors/IPs/tenants at an aggregate level if policy permits.
- Breakdown by route template and reason code.
- Reject rate by version/deployment where distinguishable.

Do not use raw URLs or user identifiers as labels to analyze sources. Use route templates, services, methods, status classes, and reason codes with bounded value sets. Detailed actor/IP analysis belongs in access-controlled logs or security analytics, not metric labels.

## 4. 5xx Rate and Measurement Scope

The 5xx rate is typically calculated as:

\[
\text{5xx rate} =
\frac{\text{5xx responses in window}}
{\text{total counted responses in window}}
\times 100\%
\]

It can be measured at the application or gateway, provided the source of truth is agreed upon. Application metrics classify exceptions and routes accurately; gateway metrics also capture failures connecting to the application. The two perspectives complement each other.

Distinguish clearly:

- 500: application error or unhandled exception.
- 502: gateway received an invalid response from upstream.
- 503: service unavailable, overloaded, or in maintenance.
- 504: upstream exceeded timeout.
- Proxy-generated 5xx responses when the application crashes before emitting metrics.

Measuring solely inside the application misses requests that never reach it. Measuring solely at the gateway makes it hard to tell whether failures stem from controllers, databases, or dependencies. Dashboards should display both layers and explicitly designate metric ownership.

Never include 4xx responses in the 5xx numerator. Health checks can be excluded from user traffic, but do not exclude synthetic checks actively used to detect outages. Explicitly define which probes count toward SLOs and alerts.

## 5. Classifying Rejects by Reason Code

A useful reject counter needs reason codes with a bounded value set and stable meaning.

| Reason Code | Meaning | Signals Potentially Worth Tracking |
|---|---|---|
| SCHEMA_INVALID | Request failed schema/type/range checks | Client drift, validation bugs, or anomalous payloads |
| UNKNOWN_FIELD | Contains fields outside the contract | Client version mismatch or over-posting attempts |
| FILE_POLICY_REJECTED | File type/size/status failed policy | Upload misuse or client changes |
| PATH_POLICY_REJECTED | Resource/path failed policy | Traversal probing or faulty metadata |
| RATE_LIMITED | Exceeded quota/rate policy | Traffic burst or automation |
| AUTH_REQUIRED | Missing/invalid credentials | Session expiry or credential abuse |
| ACCESS_DENIED | Not permitted to perform operation | Permission drift or enumeration/probing |

Reason codes must be generated by the server from known handling branches. Never use field names, request values, exception messages, or client-supplied strings as reason labels. Those values have unbounded cardinality and can contain sensitive data.

Do not collapse every reject into VALIDATION_FAILED if operations needs to distinguish uploads, paths, schemas, and authorization. Conversely, do not create hundreds of near-identical reason codes; keep the taxonomy compact enough to operate and assign clear owners.

## 6. Metric Instrumentation in the Application

Instrument at the exact decision point so each request is counted strictly according to defined semantics. For example, the validation layer increments the counter when rejecting a schema; the file service increments when file policy rejects; the authorization layer emits a security event per policy.

Pseudocode:

```java
public final class InputPolicyMetrics {
    private final Counter schemaRejected;
    private final Counter fileRejected;

    public InputPolicyMetrics(MeterRegistry registry) {
        this.schemaRejected = Counter.builder("input_rejections_total")
            .tag("reason", "SCHEMA_INVALID")
            .register(registry);

        this.fileRejected = Counter.builder("input_rejections_total")
            .tag("reason", "FILE_POLICY_REJECTED")
            .register(registry);
    }

    public void recordSchemaRejected() {
        schemaRejected.increment();
    }

    public void recordFileRejected() {
        fileRejected.increment();
    }
}
```

This is an illustrative Micrometer example; tag and registry configuration must follow your observability standards. You can add route template or service tags if the value set is small and controlled. Never add tags for email, userId, fileName, rawPath, query, payload, or exception messages.

Do not increment the same counter at the controller, exception handler, and gateway for a single event and then sum them as three independent requests. Establish a single canonical counting point. If you want to measure policy rejections at multiple layers, define separate metrics named after each layer.

## 7. Distinguishing Attack-Driven Reject Spikes from Normal Changes

Reject spikes happen for many reasons:

- A client release introduces a new field or wrong data type.
- The API contract just tightened an enum, max length, or required field.
- Upload workflows changed MIME types or file sizes.
- Bots probe endpoints, try path traversal, or send malformed payloads.
- A partner integration retries stale requests.
- A parser/decoder bug causes valid requests to be rejected.
- A gateway changes how headers or paths are normalized.
- Traffic grows during a campaign or seasonal peak.

Do not conclude an attack from a single spike. Cross-check:

- Timing of recent deploys and config/policy changes.
- Which routes, methods, and reason codes spiked.
- Client/app versions if bounded labels exist.
- Reject ratio against total traffic alongside absolute counts.
- Source concentration inside access-controlled security analytics.
- User-visible impact and subsequent request success rates.
- WAF/gateway signals and related security events.

A spike in UNKNOWN_FIELD right after a client release points to a compatibility bug. A spike in PATH_POLICY_REJECTED across many routes alongside malformed requests and rate-limit events warrants investigation as scanning activity. Alerts surface the signal; runbooks guide root-cause determination.

## 8. Baselines and Dynamic Thresholds

A static threshold may suit a steady service, yet fail across varied endpoints. For example, a 2% reject rate may be normal on a search endpoint with strict validation, yet anomalous on a checkout endpoint.

Three threshold types can be combined:

1. **Absolute threshold:** minimum error count within a window.
2. **Relative threshold:** rate increase compared to the same timeframe baseline.
3. **SLO/error budget threshold:** error budget burn rate.

Illustrative policy example:

- Warning when reject rate exceeds 3% over 10 minutes with at least 100 requests.
- Critical when reject rate exceeds 10% over 5 minutes with at least 200 requests.
- Warning when 5xx rate exceeds 1% over 5 minutes with at least 100 requests.
- Critical when 5xx rate exceeds 5% over 5 minutes or burn rate exceeds the chosen SLO threshold.

These numbers merely illustrate how to combine rates, sample floors, and durations. Production thresholds must reflect real baselines, traffic patterns, endpoint criticality, and SLOs. Never copy these numbers verbatim to another system.

Baselines should compare against the same hour/day when traffic is cyclical. Use bounded rolling windows or seasonal baselines; do not let an anomalous spike pull the baseline up too quickly and mask an ongoing incident. When policies change, annotate the timestamp and version so alerts can account for deploy effects.

## 9. Minimum Samples and Low-Traffic Endpoints

Percentages over tiny request counts swing wildly. One failure out of two requests yields 50%, yet is insufficient evidence to page an engineer.

Use minimum samples:

- Do not evaluate percentage alerts when the denominator is too small.
- Use absolute counts or longer windows for low-traffic endpoints.
- Group routes sharing the same policy and SLO when sensible.
- Monitor critical endpoints separately if even a single failure carries high impact.
- Maintain synthetic transactions for critical flows without replacing real traffic.
- Avoid merging routes with different semantics just to meet a sample floor.

For rare yet sensitive endpoints, alert on specific event counts or repeated behavior by a single principal in security analytics. One rejected request can be normal behavior; consult the threat model to decide whether immediate event alerting is warranted.

## 10. Time Windows, Persistence, and Hysteresis

Alerts should avoid firing on brief spikes or oscillating around a threshold. Choose appropriate evaluation windows and persistence durations.

- Short windows detect fast, yet are noisy.
- Long windows are steadier, yet increase detection latency.
- The `for` duration requires the condition to persist before firing.
- Recovery thresholds/hysteresis prevent alerts from flapping open and closed near a threshold.
- Cooldowns and grouping cut duplicate notifications.

For instance, warnings may require the reject rate to stay above threshold for 10 consecutive minutes; critical 5xx alerts may use shorter windows due to high user impact. Hysteresis can require the rate to drop below a lower recovery threshold before resolving.

Do not set persistence durations so long that severe incidents are detected late. For security events posing immediate risk, use dedicated event rules rather than waiting for a long rate-based window.

## 11. SLO and Error Budget Alerting

For services with availability SLOs, 5xx errors or SLO-defined failed requests consume error budget. Burn rate measures how fast error budget is consumed relative to the allowed pace.

Illustrative example for a 99.9% 30-day SLO: the error budget is 0.1% of counted requests. If the error rate in a short window vastly exceeds the target, burn rate rises and paging may be needed.

Multi-window, multi-burn-rate alerts detect incidents both rapidly and reliably. A common configuration uses simultaneous short and long windows; thresholds like 14.4x or 6x are merely starting references requiring tuning for your SLOs, traffic, and on-call workflows.

Validation rejects do not necessarily consume availability SLO if the contract counts only valid requests in the denominator. However, if a deployment causes valid clients to be rejected, that impact can represent an availability or quality failure. Define the SLI unambiguously: valid requests, eligible requests, or all requests reaching the service.

Do not mechanically exclude all 4xx responses from SLOs. If a 4xx reflects a server bug producing an incorrect response for a valid request, it can constitute a service failure per product definition. Conversely, user typos or missing credentials are generally not availability failures. Align semantics before writing queries.

## 12. Sample Prometheus Alert Rule

The example below illustrates a 5xx rate alert with a sample floor and persistence duration. Metric and label names must be adapted to your actual instrumentation.

```yaml
groups:
  - name: api-error-rates
    rules:
      - alert: Api5xxRateHigh
        expr: |
          (
            sum by (service, route) (
              rate(http_server_requests_total{status=~"5.."}[5m])
            )
            /
            clamp_min(
              sum by (service, route) (
                rate(http_server_requests_total[5m])
              ),
              0.001
            )
          ) > 0.05
          and on (service, route)
          sum by (service, route) (
            increase(http_server_requests_total[5m])
          ) > 100
        for: 5m
        labels:
          severity: critical
          team: api-platform
        annotations:
          summary: "5xx rate increased for {{ $labels.service }}"
          description: "Check service dashboard and runbook for route {{ $labels.route }}."
```

Items to review before using this sample rule in production:

- `status` must exist as a label on your actual metric; some systems use different status codes or status class labels.
- `route` should be a route template such as `/api/files/{id}`, never a raw URL containing IDs.
- `clamp_min` prevents division by zero, yet does not replace a minimum traffic check.
- The 5% threshold, sample floor of 100, and `for: 5m` are examples, not universal standards.
- Verify the query behaves cleanly when metrics have not appeared yet or when series reset.
- If the metric already carries a `service` label from the registry, avoid duplicating it or altering its semantics.
- Health checks and synthetic traffic must be included/excluded per your SLO definition.
- Alerts need annotations pointing to dashboards/runbooks and specific owners.

In real PromQL, test queries against historical data and confirm numerators and denominators share the exact same grouping. A flawed query can trigger alerts on low-traffic routes or hide errors due to mismatched grouping.

## 13. Alerting on Reject Rate

Sample reject rate rule:

```yaml
- alert: InputRejectRateHigh
  expr: |
    (
      sum by (service, route, reason) (
        rate(input_rejections_total[10m])
      )
      /
      clamp_min(
        sum by (service, route) (
          rate(http_server_requests_total[10m])
        ),
        0.001
      )
    ) > 0.03
    and on (service, route)
    sum by (service, route) (
      increase(http_server_requests_total[10m])
    ) > 100
  for: 10m
  labels:
    severity: warning
    team: application-security
  annotations:
    summary: "Input rejection rate increased"
    description: "Review reason {{ $labels.reason }} for route {{ $labels.route }}."
```

This query is valid only if `input_rejections_total` increments once per rejected request and the numerator and denominator share the same route/service scope. If the counter increments only for specific request types, restrict the denominator to those eligible requests. If the metric lacks a `route` label, never assume you can group by route.

An alert aggregated by route/service is usually best for paging; detailed per-reason breakdowns can drive separate alerts or dashboards. Do not fire a separate notification for every reason/route/client during a multi-series spike.

## 14. Alert Routing, Severity, and Ownership

Alerts must reach the people empowered to act.

| Severity | Meaning | Action |
|---|---|---|
| Page/Critical | Major user impact, fast SLO burn, or active security threat | On-call responds immediately per incident process |
| Warning | Abnormal signal with limited current impact | Owner team investigates within defined SLA |
| Info | Notable change requiring no immediate action | Dashboard/event feed |

Every alert rule needs:

- Owner team and escalation path.
- Severity, service, environment, and route template.
- Concise summary stating the signal.
- Description stating threshold/window and query/dashboard.
- Runbook link or initial triage steps.
- Resolution condition and recovery verification steps.
- Grouping, deduplication, and inhibition policies.

Do not route every reject alert to security on-call when it is a routine form error. A sharp rise in PATH_POLICY_REJECTED may need security review; a spike in SCHEMA_INVALID after a client deploy belongs to the API owner. Base severity on impact, exploitability, and urgency—not merely on the metric name.

## 15. Grouping and Deduplication

A single incident can fire hundreds of alert series across routes, reasons, pods, or instances. Sending each series individually overwhelms on-call responders.

Group by actionable labels such as:

- Environment.
- Service.
- Team/owner.
- Severity.
- Alert name.
- Optionally route group or reason family if genuinely needed.

Do not group notifications by pod/instance when the issue affects the whole service and instances belong to a single incident. Keep instance labels in dashboards for diagnostics while excluding them from notification grouping keys.

Use stable deduplication keys. Inhibit warnings when a critical alert for the same cause is already firing if your alert manager supports inhibition. Never suppress independent alerts signaling separate risks just because they share a service.

## 16. Dashboards for Investigating Rejects and 5xx Errors

Dashboards should quickly show when the issue began, which endpoint and reason, whether a deploy occurred nearby, user impact, and whether resources are saturated.

Useful panels:

1. Request rate by service/route.
2. Reject count and reject rate by reason.
3. Separated 4xx and 5xx rates.
4. 5xx status breakdown: 500/502/503/504.
5. p50/p95/p99 latency.
6. Active requests and queue depth.
7. CPU, memory, GC, file descriptors, and connection pools.
8. Dependency latency and error rates.
9. Deploy/config change markers.
10. Aggregated rate-limit and security-policy events.

Support drill-down by route template, service version, region, and reason code as long as cardinality stays controlled. Never display payloads, emails, user IDs, or filenames in dashboard metrics. Use an access-controlled log explorer for deep investigation when truly needed.

Dashboards should default to a time window covering both before and after the alert fired. Display the traffic denominator alongside percentages to avoid misreading ratios on small samples.

## 17. Protecting Telemetry from Data Leaks

Monitoring is an output channel. Metric labels, log fields, trace attributes, alert annotations, and dashboards can all leak data.

Never place into metric labels:

- Raw request paths/queries containing resource IDs or secrets.
- Emails, usernames, full IPs, or tenant IDs without explicit policy.
- Filenames, storage keys, or user-supplied field names.
- Raw exception messages, rejected values, or payloads.
- Tokens, cookies, authorization headers, or signed URLs.

Prefer bounded-cardinality labels such as service, environment, route template, HTTP method, status class, reason code, and allowlisted client versions. High cardinality exhausts memory/CPU in the metrics backend, crippling monitoring right when an incident strikes.

Detailed logs require redaction, access control, retention, and access audits. When investigating request sources, use security analytics with minimal data, proper permissions, and approved retention. Never paste raw payloads into alert annotations; notifications spread across many channels and often outlive source logs.

## 18. Distinguishing Deploys, Dependencies, and Abuse

When an alert fires, correlate signals over time:

| Observation | Likely Causes to Check |
|---|---|
| 5xx rises immediately after deploy on one version | Regression, config error, or schema mismatch |
| 5xx rises across multiple services sharing a database | Dependency outage or connection exhaustion |
| 503 rises alongside CPU/memory/queue depth | Saturation or overload |
| 504 rises alongside dependency latency | Slow upstream or mismatched timeouts |
| Rejects rise on one route after a client release | Client/server contract drift |
| Unknown-field rejects rise across routes from one client version group | Client incompatibility or over-posting |
| Path/file policy rejects spike alongside rate-limit signals | Possible probing or upload abuse |

These are investigative hypotheses, not automatic conclusions. Verify using redacted logs/traces, deploy timelines, gateway/WAF events, and application metrics.

Never automatically disable validation or loosen allowlists just to bring reject rates down. Doing so turns a warning signal into a vulnerability. If a new deploy causes false rejections, roll back or fix the contract through change management.

## 19. Runbook for Rising Reject Rates

When a reject rate alert fires:

1. Confirm metrics have adequate sample size and matching numerator/denominator scopes.
2. Identify the spiking service, route template, and reason code.
3. Compare against baselines for the same time window and traffic volume.
4. Inspect recent deploys, configs, schemas, and WAF/rate-limit policy changes around onset.
5. Inspect client/app versions and integration partners in aggregate.
6. Query access-controlled security logs/analytics for abuse patterns if needed.
7. Verify whether valid requests are falsely rejected using test fixtures or safe reproduction.
8. If client drift is confirmed, coordinate with the API owner on versioning/compatibility.
9. If abuse indicators appear, apply rate limiting/blocking per process and preserve redacted evidence.
10. Document root cause, blast radius, and resolution criteria.

Never paste raw payloads from anomalous requests into public chats or tickets. If forensic samples are required, store them under security procedures with access controls and retention limits.

## 20. Runbook for Rising 5xx Errors

When a 5xx alert fires:

1. Check user impact, request rate, error rate, and SLO burn.
2. Inspect the status breakdown and affected routes/service versions.
3. Compare application metrics with ingress/gateway metrics.
4. Check recent deploys/config changes and dependency health.
5. Inspect latency, queues, CPU, memory, GC, connection pools, and file descriptors.
6. Read internal logs by correlation ID; ensure log access scopes are not widened.
7. Check timeouts, retries, and circuit breakers to prevent retry storms.
8. Execute approved mitigations such as rollback, scaling, or failover.
9. Confirm error rate and latency return to baseline over a sustained period.
10. Record the incident timeline, root cause, and action items.

Never disable error handlers or return 200 to suppress 5xx metrics. Never retry endlessly or increase concurrency against an already saturated dependency. Mitigations must address root causes while preserving response semantics.

## 21. Alert Fatigue and Threshold Governance

Overly sensitive alerts condition on-call staff to ignore them; overly slow alerts prolong user impact. Alert governance is an ongoing operational discipline.

- Measure precision: what share of alerts required real action.
- Measure detection latency: time from incident start to alert firing.
- Track false positives and missed incidents.
- Review alerts after every incident/postmortem.
- Remove duplicate or unowned rules.
- Tune `for` durations, windows, thresholds, and grouping based on evidence.
- Separate warnings from pages based on impact.
- Test alerts under both low-traffic and burst-traffic conditions.
- Schedule reviews whenever SLOs, routes, or architectures change.

Never raise thresholds simply because an alert is noisy without identifying the noise source. Fixing the denominator, sample floor, route grouping, or reason taxonomy is often better than masking a real signal.

## 22. Testing Alert Rules

Alert rules should be tested like code.

### Unit/Rule Tests

- Rates compute accurately across requests, rejects, and 5xx errors.
- Zero denominators or missing series do not yield unexpected NaN or false firing.
- Sample floors hold at low traffic.
- Counter resets after process restarts do not produce artificial spikes.
- Route/reason labels group properly.
- `for` and recovery thresholds behave as designed.
- Health checks/synthetic traffic follow SLO policy.
- Expected 4xx responses do not trigger 5xx alerts.

### Scenario Tests

- Deployment causes schema mismatch and rising rejects.
- Bot sends malformed requests raising rejects without raising 5xx.
- Dependency timeout increases both 5xx and latency.
- Normal traffic burst raises counts while rates remain steady.
- Low traffic with a few errors does not page.
- Missing metrics or downed exporters are detected independently.
- An error across multiple pods produces one grouped notification.

### Privacy/Cardinality Tests

- No labels contain raw user inputs, resource IDs, tokens, or emails.
- Routes use templates instead of raw paths.
- Reason codes belong strictly to the enum.
- Alert annotations contain no request payloads or secrets.
- Cardinality stays within expected bounds.

Use Prometheus/Alertmanager rule testing tools or an equivalent harness. Store test fixtures alongside rules so threshold or label changes are reviewed in CI.

## 23. Safe Policy Changes and Deployments

Validation rules, file policies, and request schemas can substantially shift reject rates. Every change should include:

- Change record and owner.
- Pre-deployment metric baseline.
- Dashboard panels broken down by service version.
- Updated alert thresholds or annotations if semantics change.
- Canary/gradual rollout where appropriate.
- Tests covering valid and invalid requests.
- Rollback plan.
- Post-deploy monitoring of reject rates, 5xx errors, latency, and success rates.

If a new policy intentionally rejects inputs previously accepted, client notifications and migration windows may be necessary. Do not automatically treat rising rejects as a regression; sometimes it proves a new control is working properly. Still, verify that rejected inputs genuinely fall outside the contract.

Never tweak allowlists, validation, or sanitization solely to make a dashboard green. Changes to input controls require security review and corresponding tests.

## 24. Common Design Mistakes

- Alerting on absolute error counts without accounting for traffic.
- Alerting on percentages without a minimum sample floor.
- Using a system-wide denominator for a numerator covering a subset of endpoints.
- Collapsing 4xx, rejects, business rejections, and 5xx into one metric.
- Treating every validation reject as an attack.
- Ignoring 5xx errors generated at the gateway/proxy.
- Using raw URLs, user IDs, filenames, or exception messages as metric labels.
- Sending payloads or secrets inside alert annotations.
- Lacking owners, runbooks, or concrete response actions.
- Firing per-pod/per-reason alerts causing notification storms.
- Using a single short window that makes alerts flap.
- Excluding all 4xx from SLOs without defining eligible requests.
- Disabling validation or returning 200 to silence alerts.
- Skipping tests for counter resets, low traffic, missing series, and traffic bursts.
- Failing to review thresholds after deploys, incidents, or SLO changes.

## 25. Implementation Checklist

- [ ] Rejects, 4xx, 5xx, transport failures, and business rejections have distinct semantics.
- [ ] Metric counters sit at canonical counting points without double counting across layers.
- [ ] Reject numerators and denominators share the same route/service/request eligibility scope.
- [ ] Rates, absolute counts, and minimum samples are all evaluated.
- [ ] 5xx errors are observed at both the application and ingress/gateway as appropriate.
- [ ] Reason codes form a bounded enum; raw inputs are never used as labels.
- [ ] Thresholds are grounded in baselines/SLOs and clearly separated into warning vs. critical.
- [ ] Appropriate windows, `for` durations, hysteresis, grouping, and deduplication are configured.
- [ ] Alerts specify owners, severity, dashboards, runbooks, and escalation paths.
- [ ] Dashboards display denominators, routes, reasons, latency, saturation, and deploy markers.
- [ ] Logs, traces, metrics, and annotations exclude unnecessary payloads, tokens, cookies, and PII.
- [ ] Cardinality and retention are bounded and controlled.
- [ ] Runbooks distinguish deploy regressions, dependency failures, overload, and abuse.
- [ ] Mitigations never disable validation or distort response semantics to beautify metrics.
- [ ] Rule tests cover low traffic, counter resets, bursts, missing data, and privacy labels.
- [ ] Thresholds are reviewed after incidents, SLO changes, and policy/deploy updates.

Alerting on rising reject rates or 5xx errors relies on metrics with clear semantics, accurate denominators, sufficient samples, and appropriate time windows. Classify rejects by reason code to separate client drift, policy enforcement, and abuse; monitor 5xx errors across both applications and gateways for full error visibility. Combine baselines with SLOs, grouping, and runbooks so alerts have clear owners and concrete actions. Keep telemetry aggregated, bounded-cardinality, and redacted so monitoring reveals incidents without becoming a data-leakage channel.
