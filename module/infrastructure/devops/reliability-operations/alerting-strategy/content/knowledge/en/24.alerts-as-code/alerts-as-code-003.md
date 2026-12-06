# Separating Shared Configuration from Environment Differences

An alerting suite may be deployed across development, staging, and production. Environments need a shared understanding of errors, consistent alert names, and identical SLI/SLO semantics so dashboards, runbooks, and on-call procedures remain unified. However, environments may differ in endpoints, clusters, traffic volume, minimum thresholds, receivers, and urgency levels. Copying full YAML files for each environment causes copies to drift over time: one copy gets a bug fix while another keeps an old expression; one gets a new runbook while another misses the link.

This lesson belongs to the **Alerts as Code** chapter of `DEVOPS_ALERTING_STRATEGY` — designing actionable operational alerts grounded in service health signals, SLOs, and user impact. The focus is layering configuration: a shared base describes alert policy and behavior, while environment overlays supply deliberate deployment values. Every combined configuration must be rendered, validated, tested, and reviewed as code.

After this lesson, you will be able to:

- Distinguish invariant parts of an alert from values that legitimately differ across environments.
- Organize base and overlay configurations to avoid duplicating full rules.
- Use Helm values or equivalent mechanisms to render deterministic configurations.
- Safely manage per-environment thresholds, labels, endpoints, receivers, and secrets.
- Validate rendered configurations and detect drift before deployment.
- Deploy alerting changes in a controlled, traceable, and rollback-ready manner.

## 1. Why separate configuration?

An alert typically combines several distinct types of information:

| Component | Examples | Appropriate management |
|---|---|---|
| Shared semantics | Error conditions, metrics, ratio formulas, alert meaning | Shared base |
| Stable metadata | Service name, owning team, incident category, runbook | Shared base or standardized metadata |
| Environment values | Cluster name, namespace, region, environment | Environment overlay |
| Operational thresholds | Error-rate threshold, minimum request volume, `for` duration | Overlay when justified by environment traffic/SLO |
| Notification targets | Receiver, incident integration, dashboard URL | Overlay or deployment configuration reference |
| Secrets | Webhook token, API key, credential | Secret manager or secrets mounted at deployment time |

Layering allows alert logic changes to propagate consistently while keeping deployment differences separately reviewable. It also clarifies intent: which thresholds represent product policy versus adjustments for low test traffic.

However, not every difference should become a parameter. If each environment uses a completely different PromQL expression, it becomes hard to tell whether they still measure the same SLI. Keep expressions and error definitions stable; parameterize only values with clear justification. If production requires a genuinely different business SLO, record it as an explicit policy difference approved by the owner rather than hiding it inside an obscure variable.

## 2. Defining the boundary between base and overlay

Before structuring directories, answer three questions for each field:

1. Does the value carry the same meaning across all environments?
2. If it differs, does the difference stem from real properties like traffic, SLO, topology, or on-call channel?
3. Who owns the value and how are changes tested?

A practical rule of thumb:

- **Base** holds expressions, alert names, descriptions, classification labels, common route structures, default grouping timers, and shared documentation links.
- **Overlay** holds `environment`, `cluster`, `region`, approved thresholds, minimum request floors, `for` durations, receivers, and environment-specific dashboard URLs.
- **Secret injection** supplies credentials at deploy time, never stored as plaintext in base or overlays.

For example, the alert name `ApiErrorRateHigh` and error definition `server_error|timeout` can stay identical everywhere. `min_requests` may be lower in development due to sparse traffic. Production receivers point to an on-call schedule, whereas development routes to a test channel. A shared runbook can use a single URL; dashboards often need cluster-specific filters or URLs.

Do not embed environment names arbitrarily into strings when the system can attach a consistent `environment` label. That label enables dashboard filtering, incident grouping, and alert separation. Stick to one spelling convention such as `dev`, `staging`, `production`; avoid mixing `prod`, `prd`, and `production` within the same system.

## 3. Organizing configuration directories

A Helm chart structure can separate shared templates from values files:

```text
alerts-as-code/
  Chart.yaml
  values.yaml                 # Shared defaults, no secrets
  values-dev.yaml             # Development overrides
  values-staging.yaml         # Staging overrides
  values-production.yaml      # Production overrides
  values.schema.json          # Validates types and required fields
  templates/
    prometheus-rules.yaml     # Shared rule templates
    alertmanager-config.yaml  # Shared routing templates
```

Another option is maintaining `base/` and `overlays/{dev,staging,production}/` with Kustomize, Jsonnet, or internal tooling. Specific tools may vary; the principle is having a single source of truth for shared logic and an explicit override layer per environment. Do not maintain parallel copies of equivalent configs across directories without deterministic rendering rules.

With Helm, values files are applied in order. Later files override earlier ones. Example:

```bash
helm template alerting ./alerts-as-code \
  --namespace monitoring \
  -f values.yaml \
  -f values-production.yaml
```

The rendered output is the concrete configuration that must be validated. Review both templates and rendered output, because a syntactically valid template can still emit broken YAML, missing receivers, or misapplied values when overlays merge.

## 4. Designing structured, validated values

Avoid dumping everything into a flat list of variables like `ENV`, `URL`, `THRESHOLD1`, `THRESHOLD2`. Group by function and name fields to indicate units and scope:

```yaml
environment:
  name: dev
  cluster: dev-asia-1
  region: ap-southeast-1

alerts:
  apiErrorRate:
    threshold: 0.05
    minRequests: 10
    for: 10m
    severity: warning

notification:
  pageReceiver: dev-test-channel
  warningReceiver: dev-ops-channel

links:
  dashboardBase: https://monitoring.dev.example.com
  runbookBase: https://docs.example.com/runbooks
```

The values above illustrate development. `threshold` is a decimal ratio, `minRequests` is the request count within the evaluation window, and `for` follows Prometheus duration syntax. In the schema, constrain thresholds to valid ranges, `minRequests` to positive integers, `for` to valid duration strings, and `environment.name` to supported environments.

Production overlay example:

```yaml
environment:
  name: production
  cluster: prod-asia-1
  region: ap-southeast-1

alerts:
  apiErrorRate:
    threshold: 0.01
    minRequests: 100
    for: 3m
    severity: page

notification:
  pageReceiver: production-oncall
  warningReceiver: production-triage

links:
  dashboardBase: https://monitoring.example.com
```

Do not treat numbers like `0.05`, `0.01`, `10`, or `100` as universal recommendations. Derive them from SLOs, traffic, detection capability, and responder lead times. If development lacks enough traffic to exercise ratios, use synthetic traffic or test datasets; never desensitize production rules just to share one threshold.

### Schemas prevent missing fields and type errors

A values schema should:

- Require `environment.name`, `environment.cluster`, and necessary thresholds.
- Allow only defined environment names.
- Validate thresholds are numbers in valid bounds and `minRequests` is a positive integer.
- Validate `for` matches project duration conventions.
- Require a `page` receiver in production and forbid test receivers in production overlays.
- Reject unsupported fields to catch silent typos such as `minRequest` instead of `minRequests`.

Schemas do not replace business reviews. A threshold of `0.9` may be type-valid while completely wrong for the SLO. Verify both technical constraints and owner-approved values.

## 5. Rendering shared rules with environment values

Helm template example for an API error rate alert:

```yaml
groups:
  - name: api-health
    rules:
      - alert: ApiErrorRateHigh
        expr: |
          (
            sum by (service, route) (
              rate(api_requests_total{
                result=~"server_error|timeout",
                slo_eligible="true"
              }[5m])
            )
            /
            clamp_min(
              sum by (service, route) (
                rate(api_requests_total{slo_eligible="true"}[5m])
              ),
              1e-9
            )
          ) > {{ .Values.alerts.apiErrorRate.threshold }}
          and on (service, route)
          sum by (service, route) (
            increase(api_requests_total{slo_eligible="true"}[5m])
          ) >= {{ .Values.alerts.apiErrorRate.minRequests }}
        for: {{ .Values.alerts.apiErrorRate.for | quote }}
        labels:
          environment: {{ .Values.environment.name | quote }}
          cluster: {{ .Values.environment.cluster | quote }}
          severity: {{ .Values.alerts.apiErrorRate.severity | quote }}
          team: payments
          category: api-error
        annotations:
          summary: "High API error rate: {{`{{ $labels.service }}`}} {{`{{ $labels.route }}`}}"
          description: "Server error/timeout ratio exceeded threshold over a 5m window. Check dashboard and runbook."
          dashboard_url: "{{ .Values.links.dashboardBase }}/d/api-health"
          runbook_url: "{{ .Values.links.runbookBase }}/api-error-rate"
```

In this template, Helm renders the threshold, minimum requests, duration, environment, cluster, and URLs. The error formula, grouping, alert name, team, and category remain shared. Nested `{{` syntax in annotations is escaped so Helm preserves Prometheus template variables instead of evaluating them during chart rendering.

When applying this, confirm `environment` and `cluster` labels appear on alerts delivered to Alertmanager. If Prometheus uses `external_labels`, understand that they are added when sending data/alerts to external systems; they do not automatically exist on time series in local TSDB for PromQL expressions. If rules need environment filtering in PromQL, attach labels via metric/scrape relabeling or use an appropriate deployment topology.

Do not create a separate production rule file solely to change thresholds. If expressions genuinely differ because environments run different workloads, split them into distinctly named rules with clear purposes, and verify SLI equivalence if compared in shared reporting.

## 6. Separating Alertmanager configuration by environment

The shared portion can hold grouping and retry policies while overlays supply actual receivers:

```yaml
route:
  receiver: {{ .Values.notification.warningReceiver | quote }}
  group_by: [environment, service, alertname, severity]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: {{ .Values.notification.pageReceiver | quote }}

receivers:
  - name: {{ .Values.notification.warningReceiver | quote }}
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/warning-webhook-url
        send_resolved: true
  - name: {{ .Values.notification.pageReceiver | quote }}
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/page-webhook-url
        send_resolved: true
```

This example uses webhook receivers and `url_file` so Alertmanager reads URLs from mounted secret files. When using Slack, PagerDuty, or other integrations, substitute the corresponding config and file-based secret fields supported by that integration. Avoid declaring duplicate receiver names or routes pointing to non-existent receivers. Verify the default route so alerts are not lost when `severity` or `team` labels are missing.

Development can route to a test channel; staging can route to release testers; production routes to the on-call schedule. Add tests proving a production page alert cannot accidentally route to a dev receiver, even if labels are missing or overlays are applied in the wrong order.

Grouping should stay consistent across environments while including `environment` so dev and production alerts never merge into one notification. Inhibition rules must also scope by `environment` inside `equal`; otherwise a staging page alert could accidentally suppress a production warning sharing the remaining labels.

## 7. Managing secrets and endpoints securely

Receiver URLs, webhook tokens, API keys, and credentials are not ordinary values. Never commit secret values into `values-production.yaml`, templates, annotations, or Git history. Use a secret manager, External Secrets, sealed secrets per organizational policy, or Kubernetes Secrets provisioned by a controlled pipeline.

Core principles to maintain:

- Repos store only secret reference names, mount paths, or key names—never plaintext credentials.
- Pipelines retrieve secrets from authorized stores at deploy time and never print values to logs.
- Alertmanager reads credentials from files or supported integrations; separate public URL config from secret tokens.
- Each environment uses distinct credentials and permissions; dev must never use production tokens.
- Maintain rotation schedules, expiry alerts, and revocation procedures if credentials leak.
- Test notifications against test receivers; never send synthetic pages to production on-call schedules in CI pipelines.

Dashboard, Alertmanager, and incident platform endpoints should also be validated per environment. Check HTTPS schemes, allowed hostnames, and ensure production overlays never point to test domains. Never allow arbitrary untrusted URLs into receiver configurations.

## 8. Post-render configuration validation workflow

Validating source templates alone is insufficient. CI pipelines should render all supported environments and validate the final artifacts:

1. **Schema check:** confirm values contain required fields, valid types, and no misspelled keys.
2. **Render each environment:** apply exact values ordering and pinned chart/tool versions.
3. **YAML check:** parse rendered files to catch indentation, type, or missing-field issues.
4. **Rule check:** run `promtool check rules` against rendered rule files.
5. **Logic tests:** run `promtool test rules` with sample data covering firing, non-firing, low traffic, retries, and environment cases.
6. **Alertmanager check:** run `amtool check-config` on rendered config; test the route tree and receivers with an appropriate test suite.
7. **Policy check:** verify production has a valid page receiver, dashboards match allowed domains, thresholds fall within approved bounds, and no plaintext secrets exist.
8. **Artifact diff:** generate a diff between currently running config and pending deployment config per environment.

Example CI commands:

```bash
helm lint ./alerts-as-code

helm template alerting ./alerts-as-code \
  -f values.yaml -f values-dev.yaml > rendered-dev-manifests.yaml
# CI extracts rule and Alertmanager payloads from rendered ConfigMaps/Secrets into artifacts/dev/.
promtool check rules ./artifacts/dev/rules/*.yaml
amtool check-config ./artifacts/dev/alertmanager.yaml

helm template alerting ./alerts-as-code \
  -f values.yaml -f values-production.yaml > rendered-production-manifests.yaml
# CI extracts rule and Alertmanager payloads from rendered ConfigMaps/Secrets into artifacts/production/.
promtool check rules ./artifacts/production/rules/*.yaml
amtool check-config ./artifacts/production/alertmanager.yaml
```

These commands are examples; payload extraction must match the ConfigMap/Secret names and keys generated by your chart. `promtool check rules` accepts only rule files, while `amtool check-config` accepts only Alertmanager configs. Do not feed a mixed rendered manifest into the wrong validator. Retain rendered outputs as controlled review artifacts, stripping secrets or storing only reference manifests without secret values.

### Environment testing matrix

| Check | Development | Staging | Production |
|---|---|---|---|
| Identical rule names and semantics | Required | Required | Required |
| Thresholds and traffic floor | Tuned for test traffic | Close to release conditions | Grounded in SLO and live traffic |
| Receiver | Test channel | Release testing group | Verified on-call schedule |
| Dashboard/cluster labels | Matches dev cluster | Matches staging cluster | Matches production cluster |
| Secrets | Separate, low-privilege credentials | Separate credentials | Securely provisioned production secrets |
| Notification testing | Test endpoint | Release drill | Controlled canary, no arbitrary fake pages |
| Rollback | Restore previous render | Release rollback plan | Designated owner and emergency rollback procedure |

Never validate only one environment and assume the remaining overlays are healthy. A typo in `values-production.yaml` will not surface in dev. Render and validate the entire environment matrix in the same pipeline.

## 9. Drift detection and controlled deployment

When alerting config is managed in Git, out-of-band edits create drift between desired and live states. For instance, an operator edits a threshold directly in the UI or ConfigMap during an incident and forgets to update the repo. The next deploy may overwrite that fix or reintroduce stale settings.

To control drift:

- Establish Git as the source of truth and restrict direct edit permissions in the UI/cluster.
- Collect and compare live configuration against artifacts rendered from the corresponding commit.
- Record emergency changes via commit or pull request immediately after mitigating an incident.
- Periodically audit receivers, thresholds, labels, and links to catch leftover manual overrides.
- Store chart version, tool version, and commit SHA alongside deployment metadata.

A deployment workflow should include these steps:

1. Open a pull request describing rationale, target environments, related SLOs, and expected impact.
2. CI renders and validates all environments; reviewers inspect both source diffs and rendered output diffs.
3. Deploy to dev or staging first, confirm no spurious firing, and verify canary delivery.
4. Roll out to production in waves or canary if supported; monitor alert counts, notification failures, and rule status.
5. On error, roll back to a known-good artifact/commit; verify old receivers and rules resume working.
6. Record the running version and update runbooks if response steps changed.

For threshold changes, observe old and new values in parallel or replay against historical data before deploying. Lowering thresholds can increase pages; raising thresholds can mask outages. Any change reducing production sensitivity should state its justification, approver, and review date if temporary.

## 10. Common design mistakes

- **Copying full rule suites per environment:** logic diverges over time. Use a single base and explicit overlays.
- **Over-parameterization:** expressions become unreadable and no longer guarantee measuring the same SLI. Parameterize only meaningful differences.
- **Setting production thresholds identical to dev for simplicity:** differing traffic and targets make alerts noisy or slow. Ground them in SLOs and data.
- **Relying on implicit defaults for critical fields:** missing receivers or thresholds still render seemingly valid config. Require fields and enforce schema validation.
- **Unchecked values ordering:** misordered overlays get overwritten by base values. Pin render commands and validate final output.
- **Assuming external labels exist in PromQL:** local rules may fail to match those labels. Attach labels at metric/scrape level or handle them at alert dispatch.
- **Putting secrets in values:** leaks credentials via Git, artifacts, or logs. Use secret injection and per-environment permissions.
- **Linting templates only:** misses post-render bugs. Validate YAML, Prometheus rules, and Alertmanager config after rendering.
- **Skipping production route tests:** alerts can hit wrong channels or lack receivers. Test routing and canaries against rendered configs.
- **Editing directly on the cluster:** creates drift that gets overwritten on the next deploy. Backport emergency changes to the source of truth.
- **Rolling back only source code:** live state may still run the faulty artifact. Roll back the rendered artifact and verify runtime state.

## 11. Pre-operational checklist for alerts-as-code

- [ ] A single source of truth exists for shared alert logic.
- [ ] Base and overlays have clear boundaries; every difference has a reason and owner.
- [ ] Environment, cluster, region, and severity names follow a unified convention.
- [ ] Thresholds and traffic floors are justified by SLOs, traffic, and response capacity.
- [ ] Schema checks required fields, data types, value bounds, and production receivers.
- [ ] Templates render across all environments with deterministic values ordering.
- [ ] Rendered YAML, Prometheus rules, and Alertmanager configs pass the appropriate validators.
- [ ] Rule test suites cover firing, non-firing, low traffic, and environment differences.
- [ ] Receivers and dashboards in every environment point to the right targets.
- [ ] Secrets never appear in Git, annotations, or logs; credentials are isolated per environment.
- [ ] CI stores artifacts/diffs securely and records deployed commits/versions.
- [ ] Drift controls, emergency change procedures, and rollback plans are in place.
- [ ] Production has canary notifications and owner approval for sensitivity-reducing changes.

Separating shared configuration from environment overrides keeps alerting policy consistent while tailoring deployments to where they run. When the base defines semantics, overlays capture justified differences, secrets are injected securely, and rendered artifacts are thoroughly tested, alerts become reviewable, traceable, and releasable like application code.
