# Linking Alerts to Traces, Evaluation Data, and Remediation Guides

## 1. An Alert Must Lead On-Call Responders to Evidence

An alert reports that RAG factuality dropped below threshold. The on-call responder immediately needs answers to three questions:

1. Which scope is affected: route, prompt version, model, or release?
2. Which requests or evaluation cases generated that signal?
3. What steps confirm the root cause and restore service?

If a notification contains only an alert name and a metric value, the responder has to hunt down the dashboard, query logs, open the tracing backend, locate the evaluation run, and search for the runbook. That process is slow, prone to picking the wrong cohort, and increases incident resolution time.

A useful alert should include direct links to the right context:

- A dashboard showing the SLI, numerator/denominator, time window, and alerting cohort.
- Representative traces or exemplars to investigate concrete executions.
- An evaluation run/case search to inspect `PASS`/`FAIL`, evidence, and judge output.
- A runbook describing verification steps, actions, and recovery criteria.
- Release/deployment metadata to identify recent changes.

This lesson belongs to the **Dashboards and Alerting** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module covers evaluating Spring AI applications with datasets, relevance and fact-checking criteria, and testing RAG/tool calling; while measuring metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

1. Design alert labels and annotations to carry adequate operational context.
2. Link alerts cleanly to Grafana dashboards and stable runbooks.
3. Use Prometheus exemplars to jump from metrics to Tempo traces.
4. Connect traces with logs and metrics for end-to-end investigation.
5. Open the right evaluation run or case list matching the alerting cohort.
6. Write runbooks covering verification, mitigation, rollback, and recovery.
7. Validate links, access permissions, redaction, and maintainability.

## 2. Investigation Flow from Alert to Root Cause

An investigation workflow can be structured as follows:

~~~text
Prometheus rule detects SLI regression
  -> Alertmanager groups and routes notification
      -> Dashboard link
          -> Confirm cohort, numerator, denominator, time range
          -> Open exemplar
              -> Tempo trace
                  -> ChatClient / ChatModel / Advisor / Tool / VectorStore spans
                  -> Correlated logs
          -> Evaluation search link
              -> Evaluation run
                  -> Failed cases and judge evidence
      -> Runbook link
          -> Verify impact
          -> Mitigate or rollback
          -> Confirm recovery
~~~

Each link answers a different question:

| Link | Question Answered |
|---|---|
| Dashboard | Which metric breached threshold and which cohort is affected? |
| Trace | Which spans did a specific execution traverse? |
| Logs | Which exceptions, provider responses, and application events occurred? |
| Evaluation | Which cases failed, which rubric did the judge use, and what was the evidence? |
| Runbook | In what order should the responder verify and act? |
| Release details | Which prompt, model, index, or application version recently changed? |

Do not cram every piece of data into the notification itself. The notification should be a concise navigation hub; dashboards, the trace backend, the evaluation store, and runbooks hold the details.

## 3. Alerts with Labels and Annotations

In Prometheus alerting rules, `labels` define the identity and classification of an alert instance; `annotations` hold descriptive context such as summary, description, and runbook links.

Example:

~~~yaml
groups:
  - name: spring-ai-quality
    rules:
      - alert: AiRagFactualityPassRateLow
        expr: |
          (
            sum by (route, prompt_version, model_family) (
              increase(app_ai_eval_cases_total{
                criterion="factuality",
                source="online_sampled",
                outcome="pass"
              }[24h])
            )
            /
            sum by (route, prompt_version, model_family) (
              increase(app_ai_eval_cases_total{
                criterion="factuality",
                source="online_sampled",
                outcome=~"pass|fail"
              }[24h])
            )
          ) < 0.90
          and
          sum by (route, prompt_version, model_family) (
            increase(app_ai_eval_cases_total{
              criterion="factuality",
              source="online_sampled",
              outcome=~"pass|fail"
            }[24h])
          ) >= 200
        for: 20m
        labels:
          severity: warning
          team: ai-quality
          service: rag-assistant
          criterion: factuality
        annotations:
          summary: "Factuality is low for {{ $labels.route }}"
          description: "Prompt {{ $labels.prompt_version }} with model {{ $labels.model_family }} has pass rate {{ $value }}."
          dashboard_url: "https://grafana.example/d/ai-quality/quality?var-route={{ $labels.route }}&var-criterion=factuality&var-prompt={{ $labels.prompt_version }}&var-model={{ $labels.model_family }}&from=now-24h&to=now"
          runbook_url: "https://runbooks.example/ai/rag-factuality-low"
          evaluation_url: "https://eval.example/search?source=online_sampled&route={{ $labels.route }}&criterion=factuality&prompt_version={{ $labels.prompt_version }}&model_family={{ $labels.model_family }}&window=24h"
~~~

Example domains must be replaced with your organization's actual URLs. The illustrative rule assumes the metric carries `route`, `prompt_version`, and `model_family` labels with bounded value sets.

Labels must stay stable because they govern alert identity, deduplication, grouping, and routing. Annotations are suited for URLs and longer descriptions.

Documentation: [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).

## 4. Choosing Alert Labels Adequate for Routing and Grouping

An alert can use bounded-catalog labels:

| Label | Example | Purpose |
|---|---|---|
| `alertname` | `AiRagFactualityPassRateLow` | Rule name |
| `severity` | `page`, `ticket`, `warning` | Severity level |
| `team` | `ai-quality`, `platform` | Owning team |
| `service` | `rag-assistant` | Service name |
| `route` | `rag`, `chat`, `agent` | Cohort |
| `criterion` | `factuality`, `relevance` | Criterion |
| `prompt_version` | `prompt-v13` | Prompt version |
| `model_family` | `model-large` | Model group |
| `environment` | `production`, `staging` | Environment |

Do not add `trace_id`, `request_id`, `user_id`, `conversation_id`, `case_id`, or raw queries to labels. Those values change per event, fragmenting alert instances and inflating cardinality.

When an aggregate alert spans thousands of cases, no single `case_id` represents the alert. Link to an evaluation search pre-filtered by cohort and time range; from there, the responder can pick specific cases.

## 5. Using Annotations for Navigation Links

An annotation contract can include:

| Annotation | Purpose |
|---|---|
| `summary` | Short headline in notifications |
| `description` | Current value, threshold, and cohort |
| `dashboard_url` | Dashboard pre-filtered appropriately |
| `runbook_url` | Remediation guide |
| `evaluation_url` | Search page or run report |
| `release_url` | Deployment/change details if available |
| `owner_url` | Owner channel or contact page |

Prometheus does not enforce these annotation names; they are organizational conventions. Notification templates must read the exact agreed keys.

URLs should point to stable pages, not ephemeral browser tabs or URLs embedding login tokens. Use internal hostnames, DNS, and reverse proxies supported by your organization.

## 6. Linking to Cohort-Filtered Grafana Dashboards

A dashboard alert should open the right dashboard and pass the filters already present in alert labels.

Example annotation:

~~~yaml
dashboard_url: "https://grafana.example/d/ai-quality/quality?var-environment=production&var-route={{ $labels.route }}&var-criterion=factuality&var-prompt={{ $labels.prompt_version }}&var-model={{ $labels.model_family }}&from=now-24h&to=now"
~~~

The dashboard can expose variables:

- `environment`
- `service`
- `route`
- `prompt version`
- `model family`
- `criterion`

When opened from an alert, the dashboard automatically selects the matching cohort. Responders should still see total traffic, bad counts, numerator/denominator, time window, and comparison baseline.

If an alert lacks `prompt_version`, do not emit a URL with an empty parameter that breaks dashboard filtering. Either link to an overview dashboard without prompt filtering or create a dedicated alert rule for that cohort.

## 7. Using Grafana Data Links for Request and Evaluation Tables

Dashboards often include table panels querying a log store or evaluation database. Data links can open detailed records using fields from the selected row.

Example evaluation cases table:

| case reference | criterion | outcome | prompt | model | trace reference |
|---|---|---|---|---|---|
| eval-case-1042 | factuality | FAIL | prompt-v13 | model-large | trace reference |
| eval-case-1043 | factuality | PASS | prompt-v13 | model-large | trace reference |
| eval-case-1050 | factuality | ERROR | prompt-v13 | model-large | trace reference |

Configure links per row field:

- Evaluation detail: pass case reference as a path parameter.
- Trace detail: pass trace reference as a path parameter.
- Run detail: pass evaluation run reference.
- Logs: pass trace reference and time range.

These fields come from the event store or query backend. You do not need to promote `case_id` or `trace_id` into metric labels to build data links.

In Grafana, data links forward field or row values to target URLs. Exact configuration depends on the panel, datasource, and Grafana version. Test links on a real row before shipping to production.

Documentation: [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/).

## 8. Linking Metrics to Traces with Prometheus Exemplars

An aggregate metric shows a latency spike, yet does not reveal which request produced the observation. An exemplar attaches a representative trace reference—typically `trace_id`—to a measurement.

Conceptual example:

~~~text
app_ai_request_duration_seconds_bucket
  sample: 8.7 seconds
  exemplar:
    trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
~~~

In Grafana with an exemplar-enabled Prometheus datasource and a configured Tempo datasource, responders can:

1. Open a latency or error metric panel.
2. Click an exemplar marker on the chart.
3. Inspect the trace ID and click `Query with Tempo`.
4. Read the trace, span durations, statuses, and attributes.
5. Open correlated logs if trace/log correlation is configured.

An exemplar is not an ordinary metric label. It provides a bridge from an aggregate measurement to a concrete observation without creating a separate time series per trace.

Documentation: [Grafana — Introduction to exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/).

## 9. Configuring the Trace Datasource in Grafana

For exemplar links to work, you need these components:

- Application emitting trace context and spans.
- OpenTelemetry Collector or equivalent pipeline forwarding traces to the backend.
- Tempo or a tracing backend storing traces.
- Prometheus ingesting metrics and exemplars.
- Grafana connected to both Prometheus and Tempo.
- Prometheus datasource configured with the exemplar trace ID key and target Tempo datasource.

For self-managed Prometheus, exemplar storage may require enabling the `--enable-feature=exemplar-storage` flag. The application/metrics pipeline must export OpenMetrics with exemplars; plain Prometheus text exposition does not carry exemplars. In Grafana, use the Prometheus datasource, a Time series panel, and enable `Exemplars` display. The trace ID key name and Tempo datasource must match configuration.

The trace ID inside the exemplar must match the trace ID stored in the backend. If metrics emit `trace_id` while the datasource looks for `traceID` or another key, links may fail to appear.

Documentation: [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).

## 10. Verifying Whether Traces Are Actually Retained

An exemplar can point to a trace that was dropped by sampling or retention. In that case, the link appears, yet the trace backend returns not found.

Verification steps:

1. Confirm the trace ID is recorded properly in the exemplar.
2. Search for the trace ID directly in Tempo.
3. Check trace exporter and Collector export errors.
4. Review head/tail sampling policies.
5. Check trace retention and expiration timing.
6. Cross-check timestamps, tenant, and datasource.
7. Confirm the trace backend was not switched or purged.

With tail sampling, the metrics/exemplar pipeline may process observations before the tail sampler decides whether to keep a trace. Consequently, an exemplar does not guarantee the corresponding trace remains in storage. Design sampling policies to retain enough error/slow traces and understand pipeline stage ordering.

Documentation: [Grafana Cloud — Configure and use exemplars](https://grafana.com/docs/grafana-cloud/send-data/traces/configure/exemplars/).

## 11. Linking from Logs to Traces

When application logs include a trace ID, Grafana Loki can generate links from log lines directly to traces.

Example structured log:

~~~json
{
  "timestamp": "2026-11-27T10:15:30Z",
  "level": "ERROR",
  "service": "rag-assistant",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "error_class": "PROVIDER_TIMEOUT",
  "message": "ChatModel call timed out"
}
~~~

Configure the Loki datasource with `Derived fields` to extract the trace ID from log lines. Select the Tempo datasource as the internal link target. When responders open log details, Grafana can display a direct link to the matching trace.

Illustrative regex for JSON `trace_id`:

~~~regex
"trace_id":"(\w+)"
~~~

The pattern must match the actual log format precisely. If JSON contains whitespace or varying field order, use a JSON parser or an appropriate regex.

Documentation: [Grafana — Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/).

## 12. Linking from Traces to Logs and Metrics

The reverse direction matters just as much. Once a responder opens a trace and spots a slow `ChatModel` span, they need logs for that span and metrics for that dependency.

Grafana Tempo supports configuring:

- Trace to logs: jump from a span to matching logs in Loki.
- Trace to metrics: jump from a span to Prometheus queries.
- Trace correlations: link out to external systems or other datasources.

Correlation requires matching rules such as service name, span attributes, trace ID, and time range. Configure both sides when features span both the trace datasource and log datasource.

Documentation: [Grafana Tempo — Trace correlations](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/trace-correlations/).

## 13. Aggregate Alerts Must Not Embed an Arbitrary Trace ID

A cohort alert can represent thousands of requests. No single trace ID describes the entire cohort.

Avoid:

- Picking the first trace ID and attaching it to the alert.
- Putting trace ID into a metric label.
- Attaching a random failure's `case_id` to an aggregate alert.
- Treating an exemplar as statistical proof for all requests.

Do instead:

- Link to a dashboard filtered by route/model/prompt/time range.
- Use exemplars to inspect a few representative traces.
- Provide a table panel listing top slow/error requests from the log/event store.
- Sort by duration, error class, or impact.
- Keep trace/case IDs in the record store and link details from tables.

Only include a specific trace in a notification when the alert genuinely corresponds to a single request-level event with an explicit, authorized trace ID.

## 14. Linking Alerts to Evaluation Data

Quality alerts must open the right dataset/run/cases so responders can inspect:

- Dataset version and sampling policy.
- Criterion and rubric version.
- Generator model and prompt version.
- Judge model and evaluator version.
- Counts of `PASS`/`FAIL`/`ERROR`/`INVALID`/`SKIPPED`/`INCONCLUSIVE`.
- Responses, retrieved evidence, and judge rationale according to access permissions.
- Human review or adjudication if present.

An online aggregate alert should link to an evaluation search filtered by criterion, route, prompt/model version, and time window. Never hardcode a single `case_id` into an alert that covers many cases.

An offline release-gate alert can link to the specific evaluation run report. Pull the run ID from the release/evaluation orchestration system—it does not need to be a Prometheus label. Attach the run report link in release metadata or notifications emitted by the pipeline.

## 15. Example Evaluation Search URL

A search URL can pass cohort filters:

~~~text
https://eval.example/search
  ?source=online_sampled
  &criterion=factuality
  &route=rag
  &prompt_version=prompt-v13
  &model_family=model-large
  &from=2026-11-27T09:00:00Z
  &to=2026-11-27T10:00:00Z
~~~

This is an illustrative route. Your evaluation application must define its own API and filter contract.

The search page should:

1. Verify the user has permission to view the dataset/cases.
2. Show total eligible, selected, applicable, and evaluated cases.
3. Show `PASS`/`FAIL` and non-verdict terminal outcomes.
4. Allow opening individual case details.
5. Link to the trace if the trace still exists.
6. Display prompt, generator, judge, and rubric versions.
7. Enforce redaction and audit trails.

If the query returns many cases, support pagination and sorting by severity or timestamp.

## 16. Linking from an Evaluation Case to a Trace

An evaluation case should store a reference to the request/task and trace when available:

~~~json
{
  "evaluationRunId": "eval-run-2026-11-27-01",
  "caseId": "eval-case-1042",
  "taskReference": "task-771",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "criterion": "factuality",
  "outcome": "FAIL",
  "promptVersion": "prompt-v13",
  "generatorModel": "model-large",
  "judgeModel": "judge-model-v4",
  "rubricVersion": "factuality-v3"
}
~~~

This is a suggested application event-store schema, not a default Spring AI payload.

Traces can expire before evaluation records do. When that happens, case details must still display the validly stored verdict, evidence, and metadata while marking the trace link unavailable. Never use the trace backend as the sole store for evaluation results.

## 17. Linking from Alerts to Runbooks

Runbooks must be versioned operational documents with clear owners. Alert URLs should point to stable canonical pages, not drafts or personal files.

A good runbook covers:

1. Alert meaning: what condition fired and which SLI is impacted.
2. Impact: route, feature, cohort, and user impact.
3. Dashboards: which panels to open and default filters.
4. First checks: verify numerator, denominator, traffic, and time range.
5. Trace/log path: how to locate exemplars or request records.
6. Evaluation path: how to inspect failed cases and judge health.
7. Likely causes: provider, prompt, retrieval, tool, deployment, or instrumentation.
8. Mitigation: rollback, pause canary, fallback, throttle, or disable feature.
9. Recovery: criteria confirming the SLI has returned to normal.
10. Escalation: owner, contacts, and when to involve an incident commander.

Runbooks should list a last-reviewed date, owner, and links to related dashboards.

## 18. Example Runbook for a Factuality Regression

~~~markdown
# AiRagFactualityPassRateLow

## Meaning
Online factuality pass rate is below target on a prompt/model cohort.

## Impact
Check route, prompt version, model family, evaluated count, and coverage.

## First checks
1. Open the quality dashboard from the alert.
2. Confirm numerator, denominator, and 24h window.
3. Check completion coverage and judge attempt error rate.
4. Confirm rubric, judge model, and sampling policy did not change unexpectedly.

## Evidence
1. Open evaluation search filtered by criterion/route/prompt/model.
2. Review high-severity failed cases.
3. Open linked traces if available.
4. Inspect retrieval evidence and model/tool spans.

## Mitigation
1. Pause candidate rollout if the regression ties to a prompt/model release.
2. Route traffic back to the verified control version.
3. Never edit the rubric just to raise pass rates.

## Recovery
1. Re-run the fixed evaluation dataset.
2. Confirm quality gates and coverage pass.
3. Monitor the online cohort across a window with sufficient samples.
4. Document root cause and release decision.
~~~

Runbook procedures must match the responder's actual permissions. Never include destructive commands or unverified production mutations outside change-control processes.

## 19. Alertmanager Notification Templates

Prometheus detects alerts; Alertmanager handles grouping, routing, inhibition, silencing, and notifications. Notification templates should render the summary, description, and defined links.

Example Go template:

~~~gotemplate
{{ range .Alerts }}
Alert: {{ .Labels.alertname }}
Status: {{ .Status }}
Severity: {{ .Labels.severity }}
Service: {{ .Labels.service }}
Route: {{ .Labels.route }}

{{ .Annotations.summary }}
{{ .Annotations.description }}

{{ with .Annotations.dashboard_url }}Dashboard: {{ . }}{{ end }}
{{ with .Annotations.runbook_url }}Runbook: {{ . }}{{ end }}
{{ with .Annotations.evaluation_url }}Evaluation: {{ . }}{{ end }}
Source rule: {{ .GeneratorURL }}
---
{{ end }}
~~~

Templates must handle missing annotations gracefully, because not every alert carries `evaluation_url` or `route`. Notification channels may also cap message length; keep summaries concise and put details behind links.

When a notification group bundles multiple alert instances, render each alert inside the group instead of displaying only one shared annotation that may no longer apply to every instance.

Documentation: [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) and [Prometheus — Alerts API](https://prometheus.io/docs/alerting/latest/alerts_api/).

## 20. Distinguishing Generator URL from Runbook URL

Prometheus/Alertmanager can supply a `GeneratorURL` linking back to the rule/alert source. This URL helps inspect the alert expression and detection source.

A `Runbook URL` is declared by operations to guide remediation. A `Dashboard URL` opens metrics and cohorts. An `Evaluation URL` opens quality data. Trace links are usually opened from exemplars or record details.

These four link types do not replace one another:

| Link | Opens In | Role |
|---|---|---|
| `GeneratorURL` | Prometheus | View rule and alert source |
| `Dashboard URL` | Grafana | Confirm scope and trend |
| `Runbook URL` | Docs/wiki | Execute investigation and mitigation |
| `Evaluation/trace URL` | Evaluation store/Tempo | Inspect concrete evidence |

Do not call `GeneratorURL` a runbook. Responders need both the alert source and action guidance.

## 21. Designing Links for Spring AI Alert Types

| Alert | Dashboard | Evidence Link | Runbook |
|---|---|---|---|
| User request error ratio high | RED/request dashboard | Exemplars and error logs | Request availability incident |
| ChatModel latency high | Model latency dashboard | Tempo traces and provider logs | Provider latency |
| VectorStore retrieval slow | Retrieval dashboard | Trace spans and query metadata | Retrieval performance |
| Tool failure ratio high | Tool dashboard | Tool span/log records | Tool dependency failure |
| Factuality pass rate low | Quality dashboard | Evaluation search/cases | Factuality regression |
| Judge attempt error high | Evaluator dashboard | Judge attempts/traces | Evaluator provider incident |
| Evaluation coverage low | Evaluation queue dashboard | Pending/skipped/error case search | Evaluation backlog |
| Cost per task high | Cost dashboard | Cost ledger records | Cost investigation |

Each alert type should open a dashboard with matching filters. Do not send every alert to one generic overview dashboard and force responders to re-filter by hand.

## 22. Correlation IDs and Context Propagation

To connect requests, traces, evaluation cases, and cost records, the application needs a consistent correlation model.

Example:

~~~text
user_request_id
  -> task_id
      -> trace_id
          -> span_id
      -> model_operation_id
      -> evaluation_case_id
          -> evaluation_run_id
      -> cost_event_id
~~~

Not every ID belongs in metric labels. They belong in event stores, logs, and controlled trace attributes.

In asynchronous evaluation, the evaluator's trace may be a new root trace. Store the task reference and connect the producer trace with the evaluation trace via span links or correlation metadata per your tracing architecture. Never assume an async worker always sits under the same parent span after crossing a queue boundary.

Context propagation must be tested across executors, Reactor, messaging, and retry paths. Even if trace context drops at a queue boundary, the evaluation result must retain the task reference to trace back to the original request under proper access controls.

## 23. Protecting Data in Links and Notifications

URLs can be persisted in notification history, chat channels, tickets, browser history, and access logs. Never put sensitive data into query strings.

Avoid placing in links:

- Raw user prompts or completions.
- Retrieved document text.
- Personal identifiers.
- Access tokens, API keys, or long-lived signed URLs.
- Tool arguments containing customer data.
- Trace/case IDs if notification recipients lack permission to view them.

Prefer passing bounded cohort filters such as `route`, `criterion`, `model_family`, and `version`. The destination system authenticates the user and enforces record-level authorization.

If a deep link to a sensitive case is needed, use an opaque reference with a TTL and server-side authorization. Never treat an unguessable URL as an access control mechanism.

## 24. URL Encoding and Label Hygiene

Alert templates can interpolate label values into query parameters. Use only labels from bounded catalogs with controlled values.

Never interpolate free-form labels into URLs without proper encoding. Characters like spaces, `+`, `&`, `#`, or Unicode can corrupt queries or enable URL injection.

Recommendations:

- Use clean slugs for `route`, `model_family`, and `release`.
- Constrain allowed values of `prompt_version`.
- Never use raw user input as a label.
- Use a URL builder in an application notification service if complex dynamic parameters are required.
- Validate redirect destinations against an allowlist.
- Never concatenate URLs from untrusted data.

The URL examples in this lesson use simple label values for readability.

## 25. Access Permissions and Environments

A great link is still useless if recipients cannot open it or it points to the wrong environment.

Verify:

- Production alerts open production Grafana.
- Staging alerts open staging datasources.
- Tempo datasource targets the right tenant/region.
- Evaluation app users have access to the dataset/cases.
- Runbooks are shared with on-call teams.
- Notification URLs use internal hostnames reachable from operational networks.
- SSO/sessions do not break when opening links from notification clients.

Never embed credentials in URLs to bypass authentication errors. Rely on standard organizational SSO, service authorization, and access policies.

## 26. Links Must Outlive the Alert Lifecycle

Alerts can be resent, forwarded into tickets, or reviewed days later. Links need matching durability.

Dashboard URLs should use stable dashboard UIDs rather than ephemeral Explore session URLs. Runbook URLs should point to canonical pages with redirects if docs reorganize. Evaluation URLs must handle archived runs. Trace URLs should clearly inform users when a trace has passed retention.

If a resource has expired, the destination page should explain the status and guide users to alternative records if available. Never leave dead links with zero explanation.

## 27. Testing Links End-to-End

Before enabling production alerts, test from rule to notification:

1. Trigger a test alert in staging.
2. Confirm labels and annotations render cleanly.
3. Open the dashboard URL and verify variables are applied.
4. Confirm the time range covers the alert firing window.
5. Open an exemplar from a metric panel.
6. Verify the trace exists in Tempo.
7. Jump from trace to logs and logs to trace if bidirectional correlation is configured.
8. Open the evaluation search and verify cohort filters.
9. Open a case detail and its linked trace.
10. Open the runbook and verify steps remain accurate.
11. Test notifications across every supported channel.
12. Verify unauthorized users receive an appropriate access-denied response.

Test both firing and resolved notifications. An alert may resolve before a responder opens the link; dashboards must still show history from when the alert fired.

## 28. Troubleshooting Broken Links and Missing Data

| Symptom | Common Cause | Check |
|---|---|---|
| Dashboard opens with no data | Wrong variable or time range | Inspect label filters and timestamps |
| Empty dashboard filter | Alert missing label or annotation | Inspect rule output labels |
| Trace link 404 | Trace dropped or expired | Inspect sampling/export/storage |
| Missing exemplar markers | Instrumentation or datasource not enabled | Inspect exposition and Prometheus config |
| Log does not link to trace | Derived field regex mismatch | Inspect `trace_id` format |
| Trace does not link to logs | Trace-to-logs correlation unconfigured | Inspect Tempo and Loki datasources |
| Evaluation search returns zero cases | Wrong cohort, source, or timezone | Inspect filter contract |
| Runbook 403/404 | Permissions or moved URL | Inspect owner, SSO, and canonical URL |
| Truncated URL in notification | Channel character limit | Shorten links and keep titles brief |

When a link fails, distinguish navigation bugs from missing underlying data. For example, a trace 404 does not prove the request lacked a trace; retention may have purged it.

## 29. Observing Link Quality

You can even monitor the usability of your operational links:

- Proportion of dashboard links opening successfully.
- Proportion of runbook URLs returning HTTP 200/authorized.
- Proportion of exemplar traces still present in storage.
- Proportion of evaluation links returning valid results.
- Time from alert fire to first dashboard/trace open if incident tooling provides compliant data.
- Proportion of alerts missing required annotations.

Do not track individual link clicks by monitoring users outside privacy policy. Instead, validate links via periodic synthetic probes or integration tests.

Link-health metrics should use bounded labels such as `alertname`, `environment`, and `link_type`. Never put full URLs or tokens into labels.

## 30. Ownership and Maintenance

Every alert needs an owner responsible for keeping links accurate.

| Component | Recommended Owner |
|---|---|
| Prometheus alert rule | Service/platform owner |
| Dashboard UID and variables | Observability/dashboard owner |
| Tempo datasource and exemplar mapping | Observability platform |
| Evaluation search/case detail | Evaluation platform owner |
| Runbook | Service on-call owner |
| Release metadata link | Delivery/release owner |
| Access policy | Security/platform owner |

Whenever a dashboard UID, datasource name, evaluation route, or runbook path changes, update alert annotations and test notifications. Do not wait for on-call responders to discover broken links during a live incident.

Runbooks need review dates. Dashboards need owners and panel descriptions. Evaluation schemas need versioning so older links still resolve or redirect cleanly.

## 31. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sending only alert name and value | Responders must hunt for context | Add dashboard, runbook, and evidence links |
| Putting trace ID in a metric label | Cardinality explosion | Use exemplars |
| Letting one trace ID represent an aggregate alert | Misleads investigation to one request | Link to filtered dashboard and exemplar list |
| Putting case ID in an alert label | Fragments alert instances | Link to evaluation search |
| Dashboard URL without filters | Opens wrong cohort | Pass route/version/model variables |
| Omitting time range | Dashboard misses the incident window | Anchor range around alert window |
| Linking directly to Explore sessions | URLs expire easily | Use stable dashboard UIDs |
| Alertmanager template renders only `CommonAnnotations` | Drops links when alerts group | Render per alert instance |
| URL contains raw prompt or tokens | Data leakage | Use opaque references and server auth |
| Exemplar points to missing trace in storage | Links return 404 | Check sampling and retention |
| Runbook without an owner | Outdated instructions | Assign owner and review date |
| Not testing resolved notifications | Missing context in history | Test both firing and resolved paths |

## 32. Self-Check Exercises

### Exercise 1 — Aggregate Factuality Alert

An alert reports low factuality pass rate for `prompt-v13`/`model-large` across 2,000 cases. Should it link to one fixed case or to an evaluation search?

**Answer:** Link to an evaluation search filtered by criterion, prompt version, model family, and time range. From the search results, responders select specific failed cases.

### Exercise 2 — Trace ID in a Metric Label

A team wants to add `trace_id` to `app_ai_request_duration_seconds` to jump to traces faster. Should they do this?

**Answer:** No. Trace ID creates unbounded cardinality. Use Prometheus exemplars with Grafana Tempo integration instead.

### Exercise 3 — Exemplar Returns 404

Grafana displays an exemplar marker, yet Tempo cannot find the trace. What should you inspect?

**Answer:** Trace ID key mapping, exporter, Collector, sampling order, tail-sampling decisions, tenant, and retention. Exemplars do not guarantee traces are kept.

### Exercise 4 — Dashboard Opens the Wrong Prompt

The alert specifies `prompt-v13`, yet the dashboard displays all prompt versions. What needs fixing?

**Answer:** The `dashboard_url` annotation must pass the `prompt_version` label as a Grafana variable, and the dashboard queries must filter on that variable.

### Exercise 5 — Alert Group with Multiple Instances

A notification group bundles three routes, yet the template renders only `CommonAnnotations.dashboard_url`. Can links or context be lost?

**Answer:** Yes. Iterate over `Alerts` and render each item to preserve the exact annotations and labels for every alert instance.

### Exercise 6 — Runbook URL Returns 403

On-call receives an alert, yet the runbook returns 403. Should you embed an access token in the URL?

**Answer:** No. Fix SSO, group permissions, or access policies and verify permissions for the on-call role.

### Exercise 7 — Expired Evaluation Trace

A case detail still holds its verdict, yet the linked trace expired past retention. What should the evaluation UI do?

**Answer:** Preserve the valid verdict/evidence metadata, mark the trace as unavailable, and display the request/task reference or permitted log link.

### Exercise 8 — Alert Without a Prompt Label

An alert for provider-wide 429s has no `prompt_version` label. What should the `dashboard_url` do?

**Answer:** Open the provider/dependency overview dashboard without prompt filtering. Do not pass an empty variable that causes the dashboard to show no data.

## 33. Pre-Release Checklist for Alert Links

- [ ] Alert has a clear summary and description?
- [ ] Labels contain only bounded dimensions?
- [ ] Annotations include `dashboard_url` and `runbook_url`?
- [ ] Quality alerts include an appropriate `evaluation_url`?
- [ ] Dashboard links pass matching route/version/model/environment filters?
- [ ] Time range covers when the alert fired?
- [ ] Dashboard shows numerator, denominator, sample size, and baseline?
- [ ] Exemplars are enabled and point to the right trace datasource?
- [ ] Trace backend retains sufficient traces per sampling/retention policies?
- [ ] Logs include trace IDs and Derived fields are configured?
- [ ] Tempo trace-to-logs correlation works?
- [ ] Evaluation search has access controls and filters the right cohort?
- [ ] Case details link to traces while traces remain in retention?
- [ ] Runbooks include owner, review date, and recovery criteria?
- [ ] Alertmanager templates render each alert instance?
- [ ] Both firing and resolved notifications have been tested?
- [ ] URLs contain no secrets, raw prompts, or sensitive data?
- [ ] Links work in their respective production and staging environments?

## 34. References

1. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): labels, annotations, and template variables in alert rules.
2. [Prometheus — Alerts API](https://prometheus.io/docs/alerting/latest/alerts_api/): alert labels, annotations, and generator URLs.
3. [Grafana — Introduction to exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/): opening traces from metric exemplars.
4. [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): linking from panels/fields to target URLs.
5. [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/): tracing datasource and correlation with metrics/logs.
6. [Grafana — Trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/): bidirectional linking between Tempo and Loki.
7. [Grafana — Trace correlations](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/trace-correlations/): contextual links from spans to related systems.
8. [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): OpenMetrics and exemplar metadata in metric exposition.
9. [OpenTelemetry — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/#exemplars): exemplar data and linking measurements to trace context.
10. [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/): observations for ChatClient, ChatModel, tools, and VectorStore.
11. [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): Evaluator API and relevance/factuality evaluation.

*Hostnames, alert names, metric names, labels, and URLs in these examples are fictional. Replace them with your organization's actual endpoints, datasource UIDs, dashboard UIDs, and routes. Before releasing, test links from real notifications, verify access permissions, and ensure trace/evaluation records follow retention policies.*
