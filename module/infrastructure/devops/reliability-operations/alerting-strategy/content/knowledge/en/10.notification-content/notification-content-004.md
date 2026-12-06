# Linking Directly to Relevant Dashboards and Queries

When receiving an alert, the on-call engineer needs to quickly open the exact dashboard and query that generated the signal. If a notification only says “high error rate” without clear links or guidance, the recipient has to manually look up the service, pick the environment, find the region, adjust the time range, and rebuild the query. These small steps prolong investigation time, especially when multiple services or multiple alerts fire at once.

In `DEVOPS_ALERTING_STRATEGY`, notification content must guide the on-call engineer from the signal to verifiable evidence. A good link opens the right dashboard, service, and impact scope, with a time range wide enough to see the behavior before and after the alert began. A good query link makes it possible to verify the SLI calculation or alerting metric without rewriting it from scratch.

## 1. Purpose of Links in an Alert

Links in a notification should help recipients quickly answer these questions:

- Which service is having an issue and in which environment?
- Which region, cluster, or cohort is the incident occurring in?
- Which metric crossed the threshold, what is its current value, and since when has it changed?
- Which dashboard shows the trend and impact scope?
- Which query generated the alert and how can its components be inspected?
- Which runbook guides verification, investigation, and mitigation steps?

Do not attach just a link to the monitoring system's homepage. If the on-call engineer has to find the needed dashboard or query themselves, the link has failed its purpose. Equally, do not include too many unrelated URLs in one notification; each link should be clearly named and answer a specific investigation need.

A useful notification typically has three types of links:

| Link | Purpose | What it should open |
| --- | --- | --- |
| Dashboard | See the overview and determine scope | Service dashboard filtered by environment, region, and appropriate time range |
| Query | Verify evidence and calculation | Specific query used in the alert rule or a breakdown query for investigation |
| Runbook | Know the next handling steps | Instructions to verify impact, investigate causes, mitigate, and verify recovery |

The dashboard answers “what is happening”; the query answers “what data was this number calculated from”; the runbook answers “what should be done next”. These three links complement one another and do not replace one another.

## 2. Selecting Dashboards by Operational Goal

Linked dashboards should focus on the service and SLI that the alert protects. For example:

- A checkout error rate alert should open a checkout dashboard with success rate, error rate, traffic, latency, and breakdown by region.
- A latency alert should open a dashboard with p50/p95/p99, throughput, sample count, and key dependencies.
- A queue backlog alert should open a worker dashboard with queue depth, oldest message age, throughput, retries, and dead-letter queues.
- A burn rate alert should open an SLO dashboard with remaining error budget, multi-window burn rates, and violation history.

A service-level dashboard should help the on-call engineer move from overview to detail. Rows can be arranged in order: SLI/SLO and user impact; traffic and errors; latency; region or cohort; dependencies; resources and recent deployments. You do not need to put every system metric onto an alert dashboard if it does not help determine cause or action.

Dashboards also need filter variables consistent with alert labels, such as `service`, `environment`, `region`, `cluster`, and `cohort`. If a dashboard uses the variable `var-env` while the alert builds a URL with `var-environment`, filtering may fail. Check actual variable names rather than assuming they match label names.

## 3. Passing Context into Dashboard URLs

In Grafana, a dashboard URL typically looks like:

```text
https://grafana.example/d/<dashboard-uid>/<dashboard-slug>
  ?orgId=1
  &var-service=checkout
  &var-environment=production
  &var-region=ap-southeast-1
  &from=now-1h
  &to=now
```

This is an illustrative URL; `<dashboard-uid>` and variables must be replaced with actual system values. Dashboard UIDs are generally more stable than display titles, because titles or slugs can change when editing dashboards. Use managed UIDs and verify access permissions for the on-call group.

Key components:

- `var-service`, `var-environment`, `var-region`: select the data scope matching the alert.
- `from` and `to`: set the display time range. `from=now-1h&to=now` is a convenient default, though long-running or late-detected incidents may need a wider window.
- `orgId`: select the Grafana organization if the system has multiple organizations.
- Additional variables such as `var-cluster` or `var-cohort`: add only when the dashboard defines those variables.

The time range should include a portion before the alert fired so the on-call engineer can see the baseline and when degradation began. If the alert start time can be passed, set `from` reasonably earlier than that timestamp. For repeating alerts or multi-alert groups, provide a default window wide enough to show trends while allowing the on-call engineer to adjust it.

Do not embed `pod`, `request_id`, or `user_id` into service-level dashboard URLs unless the dashboard is specifically designed for instance or transaction investigation. Such values can make URLs long, create high cardinality, or leak data that should not appear in notifications.

## 4. Putting Dashboards and Queries into Prometheus Alert Annotations

Prometheus allows declaring annotations in alerting rules. Annotations can use template variables such as `$labels` and `$value` to inject context into content. Example:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          (
            sum by (service, environment, region) (
              rate(http_requests_total{
                service="checkout",
                environment="production",
                region="ap-southeast-1",
                outcome="error"
              }[5m])
            )
            /
            sum by (service, environment, region) (
              rate(http_requests_total{
                service="checkout",
                environment="production",
                region="ap-southeast-1"
              }[5m])
            )
          ) > 0.05
        for: 5m
        labels:
          service: checkout
          environment: production
          region: ap-southeast-1
          team: payments
          severity: page
        annotations:
          summary: "Checkout error rate high in {{ $labels.region }}"
          description: "Error rate exceeds 5%; current value: {{ $value }}"
          dashboard_url: "https://grafana.example/d/checkout-main/checkout?var-service={{ $labels.service }}&var-environment={{ $labels.environment }}&var-region={{ $labels.region }}&from=now-1h&to=now"
          query_url: "https://prometheus.example/graph?g0.expr=sum%20by%20(service%2C%20environment%2C%20region)%20(rate(http_requests_total%7Bservice%3D%22checkout%22%2Cenvironment%3D%22production%22%2Cregion%3D%22ap-southeast-1%22%2Coutcome%3D%22error%22%7D%5B5m%5D))%20%2F%20sum%20by%20(service%2C%20environment%2C%20region)%20(rate(http_requests_total%7Bservice%3D%22checkout%22%2Cenvironment%3D%22production%22%2Cregion%3D%22ap-southeast-1%22%7D%5B5m%5D))"
          runbook_url: "https://runbooks.example/checkout/high-error-rate"
```

This example assumes the metric, labels, dashboard, and endpoints exist. The query URL is an illustrative URL-encoded error query; in a real system, the link should point to the exact query used to evaluate the alert or a saved, tested investigation query. Avoid letting the query URL in the annotation diverge from the `expr` expression after a rule is updated.

Fields like `dashboard_url`, `query_url`, and `runbook_url` are team-defined annotations. Prometheus does not automatically verify whether the URL exists or whether the on-call engineer has access. Test these links in a real environment and update them when dashboards, queries, or runbooks move.

If using Grafana-managed alert rules instead of Prometheus-managed rules, template syntax and how labels/values are accessed may differ. Use syntax supported by the specific alerting engine; do not copy `$labels` examples verbatim to a system with a different template engine without testing.

## 5. Creating Verifiable Query Links

Related queries should help the on-call engineer reproduce the calculation or break down the signal. You can provide:

1. **Primary query:** the expression generating the alert, such as error ratio or burn rate.
2. **Numerator query:** number of failed requests or bad events.
3. **Denominator query:** total eligible requests or events.
4. **Breakdown query:** the same metric grouped by region, cohort, status code, or dependency to pinpoint the impact scope.

Example for checkout error rate:

```promql
# Numerator: failed request rate
sum by (service, environment, region) (
  rate(http_requests_total{
    service="checkout",
    outcome="error"
  }[5m])
)

# Denominator: rate of all valid requests
sum by (service, environment, region) (
  rate(http_requests_total{service="checkout"}[5m])
)

# Error ratio: sum of numerator divided by sum of denominator
sum by (service, environment, region) (
  rate(http_requests_total{
    service="checkout",
    outcome="error"
  }[5m])
)
/
sum by (service, environment, region) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Numerator and denominator must share the same window and the same label scope. Even if a query URL only opens one combined query, the dashboard should still have panels for the on-call engineer to view the two components separately. This helps detect whether a high ratio is caused by rising errors or a sharp drop in traffic.

### URL Encoding

PromQL contains characters such as `{`, `}`, `[`, `]`, quotes, commas, spaces, and operators. When embedding an expression into a query string, URL-encode the parameter value, such as in `g0.expr`. Do not concatenate raw expressions directly into a URL because `&`, `#`, or `=` can be misinterpreted by browsers as separate URL components.

Use your tool's link-generation feature or a tested helper to encode query strings. Avoid writing ad-hoc encoding logic that only replaces a few characters manually; PromQL can change and label selectors may contain characters requiring escaping. If a query is complex or needs reuse, prefer a dashboard panel or saved query with a stable UID/identifier and link to that resource.

## 6. Keeping Links Accurate When Alerts Have Multiple Labels or Are Grouped

When Alertmanager groups multiple alerts into one notification, not every label shares a single value. Notification templates typically provide `CommonLabels` and a list of individual alerts. If a group contains multiple regions, `.CommonLabels.region` may not exist because regions differ across alerts.

There are two ways to handle this:

- If each region needs its own dashboard and separate on-call handling, include `region` in `group_by` so notifications only group alerts from the same region.
- If you want one notification covering multiple regions, create an overview link without a region filter and display individual links per alert inside the `.Alerts` list.

Condensed Alertmanager template example:

```gotemplate
{{ range .Alerts }}
Alert: {{ .Labels.alertname }}
Service: {{ .Labels.service }}
Environment: {{ .Labels.environment }}
Region: {{ .Labels.region }}
Dashboard: {{ .Annotations.dashboard_url }}
Query: {{ .Annotations.query_url }}
Runbook: {{ .Annotations.runbook_url }}
{{ end }}
```

This template iterates over each alert to use that specific alert's labels and annotations. This is safer than using a single `CommonLabels.region` for a multi-region group. Final template syntax must match the receiver configuration and Alertmanager version in use.

## 7. Links Must Preserve Time Context

A dashboard opening the right service with the wrong time range can still cause the on-call engineer to miss the root cause. Determine:

- Time the alert started firing.
- Metric window used in the expression, e.g. `[5m]` or `[30m]`.
- `for` duration before the alert fired.
- Data interval before the alert started for baseline comparison.
- Period after firing to see whether the issue is ongoing or has recovered.

For example, an alert using `rate(...[5m])` and `for: 10m` may need a dashboard displaying at least 30–60 minutes so the on-call engineer sees the trend before the condition remained true for 10 minutes. This is only a starting point; slowly accumulating incidents or long-cycle batch jobs may require windows of hours or days.

For SLO dashboards, display both the long-term SLO window and the short windows used for burn-rate alerts. Do not let a link open a dashboard at a 5-minute window and cause the on-call engineer to mistake it for the full 30-day SLO window.

## 8. Ensuring Recipients Have Access

Direct links are only useful if recipients can open them. Before including them in notifications, check:

- On-call engineers have permission to view the corresponding dashboard, datasource, and folder.
- The query URL does not require higher privileges than necessary.
- Dashboard UIDs and paths remain stable across export/import or deployments.
- Links work within the network or VPN used by the on-call team.
- Credentials are not embedded in the URL.
- URLs do not contain tokens, passwords, API keys, or sensitive user data.
- Recipients on phones or chat tools can still open links and sign in via normal workflows.

Never use URLs with query parameters containing secrets. URLs are frequently recorded in browser history, proxy logs, chat systems, and tracking tools. If a dashboard requires authorization, rely on platform authentication and grant permissions to the on-call group.

For multi-tenant dashboards, ensure tenant or cohort filters are passed properly and recipients cannot view data outside authorized scopes. Do not put user IDs or personal data into alert URLs just to open a specific dashboard.

## 9. Writing Notification Content So On-Call Knows Which Link to Open

Do not display raw URLs alone. Label links by action:

```text
ALERT: CheckoutHighErrorRate
Severity: PAGE
Service: checkout
Environment: production
Region: ap-southeast-1
Status: firing
Current value: 7.2% error ratio
Threshold: 5% over 5 minutes
Started: 10:15 UTC

Impact:
Checkout request failure rate is exceeding threshold in ap-southeast-1.

Open dashboard: https://grafana.example/d/checkout-main/checkout?... 
Open alert query: https://prometheus.example/graph?g0.expr=...
Open runbook: https://runbooks.example/checkout/high-error-rate
Owning team: payments-oncall
```

This is an illustrative content template. Actual notifications must use values rendered from alert labels/annotations and formatted appropriately for the receiving channel. The `Impact` line should describe evidence-backed scope and consequences; do not speculate on affected user counts or revenue if the metric does not provide that information.

Link order should reflect needs at alert time: dashboard to confirm state, query to check calculation, runbook to perform the next step. For alerts with very clear handling instructions, the runbook can be placed first.

## 10. Testing Links and Maintaining Them

A URL can be syntactically valid and still lead to a 404 page, a dashboard lacking the corresponding variable, or a query returning no data. Test links as part of testing alert rules:

1. **Check URL:** verify valid HTTPS scheme, hostname, dashboard UID, path, and query string.
2. **Check variables:** match every `var-*` against actual dashboard variables; confirm service/environment/region values filter properly.
3. **Check timing:** confirm `from` and `to` cover the query window, `for` duration, and baseline period.
4. **Check query:** open the query URL and confirm the PromQL is valid and returns the same scope as the alert rule.
5. **Check permissions:** open links with an on-call account or group permissions, not only an admin account.
6. **Check grouping:** test notifications with one alert and multiple alerts across regions to ensure links do not misuse common labels.
7. **Check receiver:** send test alerts through chat, email, or pager and confirm links display, are clickable, and are not truncated.
8. **Check after changes:** when changing dashboard UIDs, variables, queries, or runbooks, update annotations and retest.

You can add automated checks in the configuration pipeline to catch missing `dashboard_url`, `query_url`, or `runbook_url` annotations for required alerts. Automated checks can verify URL format and allowed hostnames; verifying that dashboards show the right content and on-call has access still requires integration testing.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Linking only to Grafana homepage | On-call must hunt for the dashboard | Link to dashboard UID and pass service/environment/region variables |
| Omitting filters | Dashboard opens data across multiple services or regions | Pass the exact `var-*` supported by the dashboard |
| Using dashboard name instead of UID | Links break when slugs/titles change | Use stable UIDs and check after migrations |
| Time range too short | Baseline or start time is invisible | Choose `from`/`to` suited to alert window and `for` duration |
| Unencoded query URL | Browser splits the query string incorrectly | Use a URL builder or tested encoder |
| Using `CommonLabels.region` for multi-region groups | Link filters wrong or omits region | Group by region or generate per-alert links |
| Link points to a query different from the alert rule | On-call cannot reproduce the signal | Keep query URL synced with actual expression or use saved queries |
| Embedding tokens or secrets in URL | Credentials can leak via logs/chat/history | Use platform login and RBAC |
| Not testing on-call permissions | Link works for admins but fails for on-call | Test with real on-call group permissions |

## 12. End-to-End Example: From Page to Checkout Investigation

Suppose `CheckoutHighErrorRate` fires in `production`, region `ap-southeast-1`. The notification provides:

1. The checkout dashboard filtered by service, environment, and region, opened to the last hour.
2. A Prometheus query reproducing the error ratio over the 5-minute window, with the same label scope as the rule.
3. Supplementary queries for numerator and denominator to determine whether the ratio rose due to more errors or lower traffic.
4. A runbook guiding checks on recent deployments, payment dependencies, errors by status code, and mitigation steps.

The on-call engineer opens the dashboard and sees the error ratio rose after a release. They open the query to confirm the numerator increased while the denominator stayed normal, then inspect the error breakdown by dependency. The runbook guides verifying scope, coordinating with the owner, and executing an approved rollback procedure. After mitigation, the dashboard continues to be used to confirm SLI recovery and declining burn rate.

Throughout the entire process, the links maintain the same service, environment, and region context. The on-call engineer does not have to rebuild queries or guess which dashboard to inspect. That is the goal of actionable notification content.

## 13. Principles to Remember

- Every critical alert should link directly to a dashboard, relevant query, and runbook.
- Pass service, environment, region, and time range context into the dashboard URL using the exact variables the dashboard supports.
- Use stable dashboard UIDs; verify access permissions for on-call engineers.
- Keep query URLs synchronized with alert expressions and properly URL-encode query strings.
- Distinguish dashboards, queries, and runbooks because each supports a different investigation step.
- For grouped notifications, use common labels only when alerts truly share the same value; if regions differ, create per-alert links or adjust `group_by`.
- Never embed secrets, tokens, user IDs, or sensitive data in URLs.
- Test links through the actual receiver and with on-call permissions, including multi-alert notifications.
- Maintain links whenever dashboards, queries, datasources, or runbooks change.
