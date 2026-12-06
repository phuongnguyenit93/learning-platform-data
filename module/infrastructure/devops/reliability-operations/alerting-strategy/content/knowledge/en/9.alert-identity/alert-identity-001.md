# Naming Rules by Service and Actionable Situation

When an alert arrives during an on-call shift, the responder needs to quickly understand which service the issue belongs to and what is happening. A name like `Alert1`, `HighMetric`, or `CriticalProblem` does not help determine scope or action. Conversely, a stable name like `CheckoutHighErrorRatio` indicates that the checkout service has a high error ratio; labels and descriptions provide additional environment, region, owning team, and remediation links.

Alert identity must be designed intentionally. The rule name helps humans recognize the situation; labels identify each alert instance and support routing, grouping, and deduplication; annotations provide context for investigation. Mixing these three roles means a small label change can create a new alert instance, disrupt the pending state, or split notifications into multiple groups.

## Learning Objectives

After this lesson, you will be able to:

- Name rules according to the service and operational symptom that needs handling.
- Distinguish `alertname`, labels, and annotations in an alert instance.
- Design stable labels for identity, routing, grouping, and deduplication.
- Choose an appropriate naming approach for multi-service shared rules versus single-service rules.
- Recognize changes that can generate a new fingerprint and affect the alert lifecycle.
- Review naming conventions, ownership, and alert content before promoting rules to production.

## 1. Three Layers of Information in an Alert

An alert in Prometheus/Alertmanager typically carries three groups of information:

| Component | Role | Example |
|---|---|---|
| Alert name (`alertname`) | Identifies the type of situation or rule | `CheckoutHighErrorRatio` |
| Labels | Identify the alert instance, route, and group alerts | `service="checkout"`, `environment="production"`, `severity="page"`, `team="payments"` |
| Annotations | Describe symptoms and action guidance for humans | `summary`, `description`, `runbook_url`, `dashboard_url` |

The alert name should be stable and describe the symptom. Labels should have bounded, consistent, and operationally meaningful values. Annotations can contain more detailed content, including measured values, timestamps, dashboard links, and runbook links.

An example alert instance can be read as follows:

```text
alertname = CheckoutHighErrorRatio
service = checkout
environment = production
region = ap-southeast-1
severity = page
team = payments

summary = Checkout error ratio is high
description = Error ratio is above the service threshold for 5 minutes.
runbook_url = https://runbooks.example.invalid/checkout/error-ratio
```

Here, `alertname` indicates the alert type; labels identify the production checkout instance in a specific region; annotations help the on-call responder know which documentation to open.

## 2. Naming by Symptom and Service

An alert name should answer the question: **which service or journey is experiencing what symptom?** Prioritize observable, actionable symptoms rather than speculating on unverified causes.

A readable naming pattern is:

```text
<Service><Symptom><Condition>
```

Examples:

- `CheckoutHighErrorRatio`: the error ratio of checkout is high.
- `PaymentProviderTimeoutRateHigh`: the timeout rate when calling the payment provider is increasing.
- `SearchLatencyP95High`: the p95 latency of the search service exceeds the threshold.
- `OrderQueueBacklogHigh`: the order processing queue is backed up.
- `IdentityLoginSuccessRateLow`: the login success rate is dropping.

If the organization uses snake_case for rule names, an equivalent pattern such as `checkout_high_error_ratio` can be applied. What matters is choosing one convention and using it consistently across the entire module.

### 2.1. State the Symptom, Do Not Guess the Cause

Suppose the HTTP 5xx ratio of checkout increases after a deployment. The name `CheckoutHighErrorRatio` reflects what the metric proves. The name `CheckoutDatabaseFailure` is only appropriate if there is a sufficiently strong signal confirming the database is the cause.

Avoid naming after unverified hypotheses:

| Name to Avoid | Clearer Name | Reason |
|---|---|---|
| `DatabaseBroken` | `CheckoutHighErrorRatio` | 5xx does not prove the database is broken |
| `ServerProblem` | `ApiLatencyP95High` | States the specific symptom and metric |
| `CriticalAlert1` | `PaymentProviderTimeoutRateHigh` | The old name does not indicate scope or issue |
| `CPUAlert` | `WorkerCpuUsageHigh` | Ties the signal to the workload that needs attention |
| `SomethingWrong` | `OrderQueueBacklogHigh` | States an investigable situation |

### 2.2. Do Not Stuff Every Attribute into the Name

Do not put environment, region, pod, owner, severity, or numeric thresholds into the name if they are already represented by labels or annotations. For example, `CheckoutProductionApSoutheast1PageErrorAbove2Percent` is long, hard to reuse, and easily becomes outdated when thresholds change.

Use a stable name like `CheckoutHighErrorRatio`, and add `environment`, `region`, `severity`, and measured values in labels/annotations. That way, one rule can apply across multiple regions without creating different names for each instance.

## 3. Choosing Between Shared Rules and Service-Specific Rules

There are two common organizational styles. Neither is right for every system; choose based on how your teams manage rules and routing.

### 3.1. Shared Rule Across Multiple Services

A rule can apply to multiple services and preserve the `service` label from the expression:

```yaml
groups:
  - name: service-sli-alerts
    rules:
      - alert: HighErrorRatio
        expr: |
          (
            sum by (service, environment, region) (
              rate(http_requests_total{code=~"5.."}[5m])
            )
            /
            sum by (service, environment, region) (
              rate(http_requests_total[5m])
            )
          ) > 0.02
        for: 5m
        labels:
          severity: page
          team: service-owners
        annotations:
          summary: "High error ratio for {{ $labels.service }}"
          description: "Error ratio is above 2% in {{ $labels.environment }}/{{ $labels.region }} for 5 minutes."
```

In this approach, `alertname` is `HighErrorRatio`; each service, environment, and region produces a separate instance thanks to the labels in the expression result. The team can be assigned from service metadata or external routing rules. If all services set `team: service-owners`, a mechanism is needed at the routing layer to resolve the actual owner.

### 3.2. Service-Specific Rule

If a rule applies only to checkout and has custom logic, the name can include the service:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (environment, region) (
              rate(http_requests_total{service="checkout", code=~"5.."}[5m])
            )
            /
            sum by (environment, region) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.02
        for: 5m
        labels:
          service: checkout
          severity: page
          team: payments
        annotations:
          summary: "Checkout error ratio is high"
          description: "Checkout error ratio is above 2% for 5 minutes."
```

Here, the service is fixed in the expression and label. The rule name clearly indicates this is a dedicated alert for checkout.

### 3.3. Avoid Inconsistently Mixing Both Styles

If a shared rule group uses `HighErrorRatio` while another group uses `CheckoutHighErrorRatio` for the same situation and scope, dashboards and documentation may end up with two different names for the same concept. Define clear guidelines:

- Multi-service shared rule: the name describes the symptom, and `service` is the label identifying the instance.
- Service-specific rule: the name can start with the service name, while the `service` label is still kept for routing, grouping, and querying.

Do not create a separate rule just to change the name if the condition, owner, and behavior are identical. Conversely, if SLOs, thresholds, runbooks, or remediation actions differ significantly, a separate rule can make management clearer.

## 4. Labels Determine Alert Instance Identity

In Prometheus, an alert instance is formed from the label set of the series meeting the condition, plus `alertname` and the labels declared in the rule. Alertmanager uses this label set to identify the alert's fingerprint. Therefore, changing a label can change the fingerprint and cause it to be treated as a different alert instance.

For example, the following two instances share the same `alertname` but are two separate alerts:

```text
{alertname="HighErrorRatio", service="checkout", region="ap-southeast-1"}
{alertname="HighErrorRatio", service="checkout", region="eu-west-1"}
```

Labels are not just for display. They affect:

- **Identity/fingerprint:** the label set that identifies an alert instance.
- **Routing:** Alertmanager can select a receiver by `team`, `service`, `severity`, or `environment`.
- **Grouping:** alerts can be grouped by a set of labels such as `alertname`, `cluster`, or `service`.
- **Inhibition:** one alert can suppress notifications for another alert when labels match a rule.
- **Deduplication:** repeated notifications for the same fingerprint are handled as the same alert instance throughout its lifecycle.

### 4.1. Labels Should Be Stable and Bounded

Commonly useful labels include:

| Label | Meaning | Example |
|---|---|---|
| `service` | Owning service or workload | `checkout`, `search`, `identity` |
| `team` | Responsible team | `payments`, `platform`, `identity` |
| `environment` | Environment | `production`, `staging` |
| `region` | Deployment region | `ap-southeast-1`, `eu-west-1` |
| `cluster` | Infrastructure cluster | `prod-aks-01` |
| `severity` | Response level by convention | `page`, `ticket`, `warning` |
| `slo` | Related service objective | `checkout-availability` |

Only keep labels truly needed for identity, routing, grouping, inhibition, or investigation. Standardize casing, hyphens, environment names, and team names. For example, `prod`, `production`, and `Production` should not coexist if they represent the same environment.

### 4.2. Avoid Continuously Changing Labels

Do not put per-event or continuously changing values into labels if they cause every evaluation to create a different identity:

- `request_id`, `trace_id`, `transaction_id`.
- `user_id`, `customer_id`, `order_id`.
- Timestamps, current metric values, or full error strings.
- URLs containing dynamic IDs or query strings.
- Ephemeral pod/container names when the alert target and action are at the service level.

These values can be placed in logs, traces, or annotations when needed for diagnosis. If a specific pod requires individual action, keep the pod label intentionally and understand that each pod can generate a separate alert instance.

## 5. Labels and Annotations Have Different Effects

Labels are part of identity and are commonly used for routing. Annotations add content for humans; changing an annotation does not change the alert fingerprint in Prometheus/Alertmanager.

| Need | Where to Place | Why |
|---|---|---|
| Service name | `service` label | Used for routing and grouping |
| Owning team | `team` label | Routes to the right receiver |
| Severity level | `severity` label | Selects the response policy |
| Environment/region | `environment`/`region` label | Distinguishes scope and alert groups |
| Current error ratio | `description` annotation | Changing values should not create new identities |
| Initial guidance | `summary`/`description` annotation | Helps responders understand the action |
| Runbook/dashboard URL | Annotation | Reference content does not need to participate in fingerprint |
| Request ID or trace ID | Logs/traces or controlled annotation | Avoids creating high-cardinality labels |

Example:

```yaml
labels:
  service: checkout
  team: payments
  environment: production
  severity: page
annotations:
  summary: "Checkout error ratio is high"
  description: "Current error ratio is {{ $value }}. Check recent deployments and payment dependencies."
  runbook_url: "https://runbooks.example.invalid/checkout/error-ratio"
```

Do not put `current_error_ratio: "{{ $value }}"` in labels. A metric value that changes on each evaluation can cause the alert instance to constantly change, destabilizing deduplication and pending/firing states.

## 6. Identity Affects Grouping and Deduplication

Alertmanager identifies alert instances by the fingerprint derived from their labels. The `group_by` configuration selects which labels are used to bundle multiple instances into one notification group; it does not replace the identity of each individual alert.

Configuration example:

```yaml
route:
  receiver: default
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall
    - matchers:
        - severity="ticket"
      receiver: service-ticket
```

In this example, instances sharing `alertname`, `service`, and `environment` can be sent together in one notification group. The instances still retain distinct fingerprints if other labels differ, such as different regions. Routing based on `severity` selects the corresponding receiver.

Consider the grouping scope carefully:

- Group by `alertname` to bundle instances of the same type of situation.
- Add `service` to avoid grouping unrelated services together.
- Add `cluster` or `region` if the on-call team needs to distinguish remediation scope.
- Do not group by `pod` if the goal is to bundle multiple pods affected by the same service-level incident; only add it when each pod requires independent action.

If `service` or `team` is missing, routing may fall through to the default receiver. If too many labels are added to `group_by`, a single incident can generate many small notifications. Choose the label set based on how the on-call team receives and handles incidents.

## 7. Changing Labels Can Create a New Alert Instance

Suppose an alert is firing with the following label set:

```text
alertname="CheckoutHighErrorRatio"
service="checkout"
team="payments"
severity="page"
```

If the `team` label changes from `payments` to `commerce` while the condition remains true, the new label set can generate a new fingerprint. The system may treat the old instance as ended and the new instance as started. Depending on deployment timing, this can trigger a new notification or make it harder for responders to connect alert history.

Changes must be managed carefully:

- Changing `alertname` changes the identity of the alert type.
- Changing `service`, `team`, `region`, `severity`, or another label changes the fingerprint.
- Changing labels dynamically with metric values can continuously create new instances.
- Changing annotations such as summary, description, or runbook URL does not change the fingerprint, although subsequent notification content will differ.

When a label convention needs to change, treat it as a change that can affect routing and alert history. Synchronize updates across Alertmanager configuration, dashboards, documentation, and on-call procedures. If continuity must be preserved, consider a transition period and monitor notifications during rollout.

## 8. Recommended Naming and Label Conventions

A pragmatic convention can be summarized in the following table:

| Component | Rule | Example |
|---|---|---|
| `alertname` | PascalCase, describing service (if specific rule) + symptom + condition | `CheckoutHighErrorRatio` |
| `service` | Standard service name from the catalog | `checkout` |
| `team` | Standardized team code or on-call group name | `payments` |
| `environment` | Standardized value, no arbitrary abbreviations | `production` |
| `region` | Region code aligned with the platform | `ap-southeast-1` |
| `severity` | A predefined set of values | `page`, `ticket`, `warning` |
| `summary` | One short sentence describing the symptom | `Checkout error ratio is high` |
| `description` | Value, scope, duration, and investigation direction | `Error ratio is {{ $value }}; inspect recent deployments.` |
| `runbook_url` | Link to the remediation procedure | Actual internal runbook URL |

Not every module is required to use these exact keys. If the organization already has conventions like `app`, `owner`, `env`, or `priority`, use them consistently and document the mapping. Do not create two differently named labels with the same meaning, such as `team` and `owner_team`, without a specific compatibility reason.

## 9. Complete Example: Checkout Alert with Stable Identity

```yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (environment, region) (
              rate(http_requests_total{service="checkout", code=~"5.."}[5m])
            )
            /
            sum by (environment, region) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.02
        for: 5m
        labels:
          service: checkout
          team: payments
          severity: page
        annotations:
          summary: "Checkout error ratio is high in {{ $labels.environment }}"
          description: "Error ratio is {{ $value }} in {{ $labels.region }}. Check the checkout dashboard, recent releases and payment dependencies."
          runbook_url: "https://runbooks.example.invalid/checkout/high-error-ratio"
          dashboard_url: "https://dashboards.example.invalid/checkout"
```

This example assumes the metric has labels `service`, `environment`, `region`, and `code`. The `environment` and `region` labels are preserved from the expression; `service`, `team`, and `severity` are added in the rule. The name `CheckoutHighErrorRatio` describes the situation. Measured values and investigation guidance live in annotations.

The `.invalid` URLs are placeholders for the example. Before enabling the rule, replace them with real internal URLs and verify that the `payments` receiver exists. If you want to reuse the rule across multiple services, switch to a generic name like `HighErrorRatio` and preserve `service` from the expression output instead of hardcoding `checkout`.

## 10. Common Identity Mistakes

- **Non-descriptive names:** `Alert1`, `SystemProblem`, or `CriticalIssue` force on-call responders to open dashboards just to find out what is wrong. Name by service and symptom.
- **Putting unverified causes in the name:** `DatabaseDown` can mislead responders if only the error ratio has increased. Use a name reflecting the measured signal.
- **Putting changing values in labels:** error ratio, latency, or timestamps create a new fingerprint whenever the value changes. Put these values in annotations.
- **Missing service or team:** alerts are hard to route and easily fall back to the default receiver. Standardize ownership before enabling the rule.
- **Inconsistent names across teams:** the same symptom gets multiple names, making search and aggregation difficult. Maintain a shared convention.
- **Grouping by too many labels:** one incident creates multiple notification groups. Keep only the labels needed for responders to distinguish actions.
- **Grouping too broadly:** alerts from unrelated services get bundled together. Add `service`, `cluster`, or `region` when operationally meaningful.
- **Using pod as identity at the service level:** rollouts create many short-lived instances and increase noise. Only keep the pod label when per-pod action is required.
- **Changing labels without considering the alert lifecycle:** fingerprints change, and old and new instances can appear simultaneously. Manage label changes as operational changes.

## 11. Pre-Production Checklist for Naming and Identity

- [ ] `alertname` describes the service or situation type and the observed symptom.
- [ ] The name does not contain unverified root-cause hypotheses.
- [ ] PascalCase or snake_case convention is applied consistently.
- [ ] `service`, `team`, `environment`, `severity`, and required dimensions have standardized values.
- [ ] No per-event IDs, timestamps, or fluctuating metric values are placed in labels.
- [ ] Summary, description, and runbook URL live in annotations.
- [ ] Shared vs. service-specific rule model has been decided.
- [ ] Grouping and routing rely on available labels, not annotations.
- [ ] Fingerprint impact of changing `alertname` or labels has been assessed.
- [ ] Scenarios with multiple services, multiple regions, owner changes, and alert resolution have been tested.

### Practice Exercise

A team has three rules:

```text
Alert1: checkout HTTP 5xx ratio exceeds 2% for 5 minutes.
DatabaseBroken: checkout p95 latency exceeds 800 ms; no evidence of database failure yet.
PaymentError: payment gateway timeout rate increases in one region.
```

Propose:

1. New names for the three rules based on observed symptoms.
2. Required labels for routing and grouping.
3. Which information should be moved to annotations?
4. If the `team` label changes from `payments` to `commerce`, what can happen to a currently firing alert instance?

**Suggested Answer:** You can use `CheckoutHighErrorRatio`, `CheckoutLatencyP95High`, and `PaymentProviderTimeoutRateHigh`. Labels include `service`, `team`, `environment`, `region`, and `severity` according to organizational standards. P95 value, error ratio, timing, symptom description, dashboard, and runbook should live in annotations. When `team` changes, the label set changes and the fingerprint may become a new instance; routing, notifications, and alert history must be reviewed during rollout.

## Conclusion

Clear alert identity starts with a name describing the service and observed symptom. Labels identify the alert instance and support routing, grouping, inhibition, and deduplication; annotations provide context and guidance for on-call responders. Keep labels stable, bounded, and governed by shared conventions so changes do not create unintended instances. Before enabling a rule, verify the name, owner, scope, fingerprint, and notification path to ensure alerts can be consistently recognized and handled.
