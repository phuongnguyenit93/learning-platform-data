# Mapping Labels to Notification Policies and Contact Points

An alert only becomes a useful operational signal when it reaches the right person, on the right channel, with enough context for the recipient to act. In Grafana Alerting, labels on an alert instance can be matched against the Notification policies tree; policies decide which contact point receives the notification, how alerts are grouped, and when they are sent. If labels are missing, misnamed, or carry inconsistent values, alerts may fall into the default receiver, get grouped poorly, or fail to reach the owning team.

This lesson belongs to the **Grafana and Cloud** chapter of the `DEVOPS_ALERTING_STRATEGY` module—designing actionable operational alerts grounded in service health signals, SLOs, and user impact. The focus is on designing a stable label set, mapping labels to Notification policies and Contact points, managing testable configurations, and verifying the notification delivery path in Grafana Cloud.

After this lesson, you will be able to:

- Distinguish labels used for routing from annotations used to explain alerts.
- Build label conventions for service, team, environment, severity, and impact scope.
- Design a hierarchical Notification policies tree with a default route and clear matching rules.
- Create Contact points tied to the appropriate on-call teams and notification channels.
- Use grouping, mute timings, and notification templates to reduce noise while retaining essential context.
- Manage policies and contact points via provisioning or Terraform, and test them before rollout.

## 1. Understanding the Relationship Between Alerts, Labels, Policies, and Contact Points

The notification flow in Grafana Alerting follows this sequence:

1. An alert rule is evaluated and produces one or more alert instances.
2. Each alert instance carries labels describing the target, environment, severity, and owner; annotations contain explanations and links.
3. The Notification policy tree matches labels against child policies in configured order and selects the appropriate contact point.
4. The contact point dispatches notifications through one or more integrations such as email, Slack, webhook, PagerDuty, or other supported services.
5. Grouping, notification timings, mute timings, and templates determine how notifications are batched, delayed, repeated, and formatted.

```mermaid
flowchart LR
  A[Alert rule] --> B[Alert instances]
  B --> C[Labels and annotations]
  C --> D[Notification policy tree]
  D --> E[Contact point]
  E --> F[Email / Slack / Webhook / PagerDuty]
  F --> G[On-call team]
```

Distinguish three concepts that are frequently confused:

| Component | Answers the Question | Example |
|---|---|---|
| Label | What kind of alert is this, who owns it, and where is it? | `team=payments`, `severity=critical`, `environment=production` |
| Annotation | What does the recipient need to know to investigate? | Summary, condition description, dashboard URL, runbook URL |
| Contact point | Where should the notification be sent? | `payments-oncall`, team on-call email, or PagerDuty integration |

Labels are machine-matchable metadata. Annotations are human-readable content. Contact points are the actual delivery destinations. Putting `team=payments` inside an annotation will not let policies identify the Payments team; it must be set as a label on the alert instance.

## 2. Designing a Standard Label Set

A label set should be small, stable, well-defined, and clearly owned. For example:

| Label | Meaning | Sample Values | Used For |
|---|---|---|---|
| `team` | Responsible team | `payments`, `platform`, `data` | Selecting contact point and escalation |
| `severity` | Response level | `critical`, `warning`, `info` | Choosing notification urgency and response SLA |
| `environment` | Environment | `production`, `staging`, `dev` | Separating notifications and grouping by environment |
| `service` | Business service | `checkout`, `identity`, `ledger` | Locating dashboards, runbooks, and owners |
| `region` | Deployment or affected region | `ap-southeast-1` | Scoping incidents and regional routing |
| `category` | Signal group | `availability`, `latency`, `capacity`, `data-freshness` | Grouping and shared policies |
| `slo` | Related service objective | `checkout-availability` | Differentiating policies and SLO reporting |

Not every alert needs every label. However, mandatory routing labels must be validated in CI or during rule creation. If `team` is missing, the alert must have a clear, observable fallback path.

### Value Conventions

- Use lowercase, hyphens, or a uniform convention; avoid variants like `Prod`, `prod`, `production`.
- Enforce a controlled vocabulary, e.g., `severity` accepts only `critical`, `warning`, or `info`.
- Each alert should have one primary `team` owner; if multiple teams are involved, designate a coordinating team and establish clear escalation.
- `service` must be the canonical service name, not a pod or instance name.
- `region` should mean either deployment region or impact region by explicit definition; do not overload the same label with two meanings.
- Do not put continuously changing values into labels such as `request_id`, `trace_id`, `user_id`, email, full URL, or exception message.

Dynamic values inflate alert instance counts and degrade grouping effectiveness. Request-level details belong in logs or traces; alerts should retain only the dimensions needed for routing and service-level investigation.

## 3. Placing Labels in the Right Place in Grafana

Grafana-managed alert rules can receive labels from query results as well as labels declared in the rule configuration. Decide explicitly which labels come from data and which operational metadata is attached on the rule.

For example, a rule can produce alert instances across necessary data dimensions from metric results, then attach static metadata `team`, `severity`, `environment`, `category`, and `service` on the rule:

```yaml
labels:
  team: payments
  severity: critical
  environment: production
  category: availability
  service: checkout
annotations:
  summary: "Checkout is missing its availability SLO"
  description: "Successful request ratio fell below threshold within the evaluation window."
  runbook_url: "https://docs.example.com/runbooks/checkout-availability"
```

This is an illustrative configuration snippet; exact declaration depends on the alert rule type and provisioning method. If query results already contain a label with the same name as a label added on the rule, check precedence rules and the resulting alert instance in your Grafana version. Avoid reusing the same key for two different meanings.

Annotations should be concise and actionable. `summary` describes the problem; `description` states the condition or scope; `runbook_url` and `dashboard_url` point to where to investigate. Do not include secrets or personal data in labels or annotations.

### Inspecting Actual Labels

After saving a rule, open the Alert rules or Alert instances page and inspect a firing instance. Confirm:

- `team`, `severity`, `environment`, and `service` are present per the routing contract.
- Label values are spelled correctly and match the right environment.
- Query-supplied labels did not accidentally overwrite owner or severity metadata.
- Annotations render cleanly and URLs open with on-call permissions.
- No labels contain IDs or unnecessary dynamic values.

Do not infer routing solely from source YAML. Notification policies match against the labels of the evaluated alert instance; inspect that actual object.

## 4. Building the Notification Policies Tree

Notification policies form a routing tree. The root/default policy catches any alert not handled by a child policy. Child policies match labels and choose specific contact points; policies can be nested to split by environment, team, or severity.

A clear structure:

```text
Default policy -> platform-triage
  environment = production
    severity = critical -> production-primary-oncall
      team = payments -> payments-oncall
      team = identity  -> identity-oncall
    severity = warning -> production-ops-triage
  environment = staging -> staging-test-channel
  environment = dev     -> dev-alerts
```

Design from fallback down to specific routes:

1. Choose a default contact point that is actively monitored, never an unattended address.
2. Separate production from non-production so test alerts do not disturb real on-call responders.
3. Inside production, branch by severity and team to deliver pages to the right team.
4. Add region or service branches only when they change the recipient or required action.
5. Define behavior when an alert is missing labels or carries an unrecognized value.

### Matchers and Policy Ordering

Grafana policies support label matching with equality, inequality, regex, and negative regex operators. For example:

- `environment = production`: matches only production alerts.
- `severity = critical`: matches only critical alerts.
- `team =~ payments|checkout`: matches any value matching the regular expression.
- `team != platform`: excludes the `platform` team from that branch.

Sibling policies are evaluated in tree order; a child policy is evaluated only if the alert already matched the parent policy. Thus, child matchers further narrow the parent's conditions. The option to continue matching subsequent sibling nodes determines whether an alert keeps traversing same-level policies after matching one. If disabled, a matching policy stops evaluation of remaining siblings. Enable it only when intentionally sending the same alert to multiple branches; otherwise, notifications can be duplicated.

For instance, an alert might need to notify both the Payments team and a shared incident channel. You can use a dedicated policy with continue-matching enabled or a contact point containing multiple integrations, depending on organizational conventions. Choose intentionally and verify the result using Preview routing or the policy testing tool available in your Grafana version.

### Example Matcher by Team and Severity

```text
Parent policy: environment = production
  Child policy: severity = critical
    Child policy: team = payments
      Contact point: payments-oncall
    Child policy: team = identity
      Contact point: identity-oncall
  Child policy: severity = warning
    Contact point: production-ops-triage
```

If `team=payments` is present but `severity` is missing, the alert will not match the critical branch. It falls back to the contact point of the nearest matching parent policy, or the root default if no more specific parent matched. Therefore, validating mandatory labels and fallback routes is part of core design, not an afterthought.

## 5. Creating Contact Points and Choosing Integrations

A contact point defines one or more notification integrations. For example, `payments-oncall` can notify PagerDuty for paging and Slack for incident coordination; `production-ops-triage` can send email or create tickets.

| Contact Point | Suitable Integration | Purpose |
|---|---|---|
| `payments-oncall` | PagerDuty or equivalent paging channel | Wake on-call responders when transactions are impacted |
| `platform-oncall` | PagerDuty, voice, or SMS | Platform incidents affecting multiple services |
| `production-ops-triage` | Slack, email, or ticketing | Investigate warning alerts during operating hours |
| `staging-test-channel` | Slack or test webhook | Validate releases and configurations |
| `dev-alerts` | Dedicated dev channel | Feedback during development |

Contact point names should reflect the team or purpose, not hardcode an individual's name when on-call schedules rotate. Use on-call schedules in your paging system to manage shift recipients; contact points only hold integrations and routing.

A single contact point can contain multiple integrations. This helps when the same page needs to reach both a paging system and an incident channel. However, if each integration requires different urgency or retry policies, consider splitting contact points for clearer control.

### Protecting Credentials

- Store tokens and webhook URLs in secure settings or secret mechanisms supported by Grafana.
- Never commit plaintext tokens into provisioning YAML, Terraform variable files, or Git history.
- Separate credentials by environment; dev must never use production tokens.
- Scope token permissions strictly to sending notifications and rotate them periodically.
- Monitor integration health, delivery errors, rate limits, and certificates.
- Use Test contact point or send a test notification to a safe channel before wiring to production policies.

When managing via provisioning, use `secureSettings` per the format supported by your Grafana version. With Terraform, supply secrets via a secret manager or sensitive pipeline variables; never enable debug logging that prints secret values.

## 6. Grouping and Notification Timings

Grouping batches multiple alert instances into a single notification so responders recognize a shared incident. For API services, you might group by `environment`, `service`, `alertname`, and `severity`. For regional incidents, include `region` when each region requires independent action.

Example:

```text
group_by:
  - environment
  - service
  - alertname
  - severity
```

Do not group by `pod`, `instance`, `request_id`, or `trace_id` unless you genuinely want a separate notification per object. Overly granular grouping floods responders with notifications; overly broad grouping can merge two independent incidents into one batch.

Key notification timings:

- **Group wait:** brief delay to collect related alerts from the same incident before sending the initial notification.
- **Group interval:** wait duration before sending updates for an existing group when new or changed alerts arrive.
- **Repeat interval:** interval before re-notifying if alerts remain firing.

For example, paging alerts may use a short group wait to avoid delaying response; warnings may use a longer group wait to absorb brief fluctuations. Weigh detection latency, alert volume, and how the on-call team consumes notifications. Specific values should be tested; do not blindly copy the same timings across every severity.

Grouping does not replace inhibition. Grouping batches alerts into one notification; inhibition suppresses target alerts while a source alert in the same scope is firing. If a core dependency fails and multiple downstream services report timeouts, inhibition can reduce symptom noise, while keeping independent actionable alerts intact.

## 7. Using Mute Timings and Silences Appropriately

Mute timings define time intervals during which a policy does not send notifications—for example, outside business hours for non-urgent warnings or during scheduled maintenance windows. Silences are temporary rules matching specific labels, typically used to suppress an alert for a justified period.

Never use mute timings to hide production pages if 24/7 response is still required. If a team is not on call after hours, route warnings to a queue or ticket; user-impacting pages must go to an appropriate on-call rotation.

When creating a silence:

- Choose narrow matchers such as `service=checkout` and `environment=staging`.
- Record the reason, creator, and expiration time.
- Never use broad matchers like `severity=critical` across an entire environment.
- Confirm the silence does not mask alerts for unrelated failures or security incidents.
- Review active silences during operational reviews.

Mute timings and silences affect notifications, not alert rule evaluation. Dashboards and alert history must still be monitored so prolonged issues are not overlooked.

## 8. Standardizing Notification Content with Templates

Notifications should include enough context that responders do not need to open multiple pages just to understand what happened. A content template can include:

```text
{{ .Status | toUpper }}: {{ .CommonLabels.alertname }}

Environment: {{ .CommonLabels.environment }}
Service: {{ .CommonLabels.service }}
Team: {{ .CommonLabels.team }}
Severity: {{ .CommonLabels.severity }}
Region: {{ .CommonLabels.region }}

Summary: {{ .CommonAnnotations.summary }}
Details: {{ .CommonAnnotations.description }}
Runbook: {{ .CommonAnnotations.runbook_url }}
Dashboard: {{ .CommonAnnotations.dashboard_url }}
```

This is a template syntax example based on notification data; available fields and access patterns depend on the Grafana version and template context. Verify with Test notification or a preview using a sample alert. When a group holds multiple alerts with differing label values, `.CommonLabels` contains only the shared labels; iterate over the alert list in context to display individual services or regions if needed.

Keep `summary` brief with a clear verb or status. `description` should state the condition, evaluation window, and impact scope. Runbook and dashboard URLs should come from annotations or fields referenced by the template; never construct URLs from uncontrolled label values.

Do not dump raw logs, payloads, tokens, or personal data into notifications. When specific traces are needed, provide a controlled link to the log/trace system rather than copying sensitive content into chat channels.

## 9. Managing Contact Points and Policies as Code

In Grafana Cloud, alerting resources can be managed via provisioning, the Terraform provider, or organization-supported GitOps workflows. The goal is for policies, contact points, and rules to be reviewable, reproducible, and checked for drift.

An illustrative HCL example using the Grafana Terraform provider:

```hcl
resource "grafana_contact_point" "platform_default" {
  name = "platform-default"

  email {
    addresses = ["platform-triage@example.com"]
  }
}

resource "grafana_contact_point" "payments_oncall" {
  name = "payments-oncall"

  email {
    addresses = ["payments-oncall@example.com"]
  }
}

resource "grafana_notification_policy" "root" {
  contact_point = grafana_contact_point.platform_default.name
  group_by      = ["environment", "service", "alertname", "severity"]

  policy {
    matcher {
      label = "environment"
      match = "="
      value = "production"
    }

    matcher {
      label = "team"
      match = "="
      value = "payments"
    }

    matcher {
      label = "severity"
      match = "="
      value = "critical"
    }

    contact_point = grafana_contact_point.payments_oncall.name
  }
}
```

This is a structural example; resource schemas and matcher syntax may vary across Grafana provider versions. Pin the provider version, consult the matching version's documentation, and run `terraform validate` before applying. The email integration shown does not represent a production paging setup; replace it with the on-call team's paging integration and test acknowledgment/escalation.

A provisioning workflow should manage:

- Contact points and approved integrations.
- Notification policy tree, default receiver, and child policy ordering.
- Grouping and notification timings.
- Mute timings and required templates.
- Alert rules along with mandatory label sets.
- Secret references and access permissions, never plaintext secrets.

Before applying, generate a diff against current state. Changes to the root policy can impact every alert; changes to a contact point can cut off notifications for multiple teams. Review high-impact changes such as altering production routing or deleting receivers.

## 10. Testing Label-to-Contact-Point Mapping

Testing individual components in isolation is not enough. You must verify the path from alert instance to recipient.

A minimum test matrix:

| Sample Alert | Key Labels | Expected Contact Point |
|---|---|---|
| Critical production payment failure | `environment=production`, `team=payments`, `severity=critical` | `payments-oncall` |
| Critical production identity failure | `environment=production`, `team=identity`, `severity=critical` | `identity-oncall` |
| Platform production warning | `environment=production`, `team=platform`, `severity=warning` | `production-ops-triage` |
| Staging alert | `environment=staging` | `staging-test-channel` |
| Dev alert | `environment=dev` | `dev-alerts` |
| Alert missing `team` | `environment=production`, `severity=critical` | Defined fallback plus metadata quality alert |
| Invalid severity value | `severity=urgent` | Fallback or controlled policy, not silently dropped into an unmonitored channel |

Testing steps:

1. Create a test alert or rule in a test folder/environment with the sample label set.
2. Use Preview routing or the corresponding policy check tool to verify which policy matches and which contact point is selected.
3. Send a Test notification to a safe contact point and confirm the integration receives it.
4. Test grouping with multiple alerts from the same service and across different services.
5. Test continue-matching, default policy, mute timings, and silences.
6. Verify notification templates when common labels are absent or groups contain mixed values.
7. Confirm real recipients, on-call schedules, and escalations during a controlled drill.

After editing labels or policies, re-run the relevant test cases. Store test results alongside the commit or configuration version so routing changes remain traceable.

## 11. Observing Failures in the Notification Path Itself

A matching policy still fails to produce useful notifications if the integration breaks. Monitor:

- Notification send errors or failed responses from integrations.
- Contact points deleted, renamed, or no longer referenced by policies.
- Expired tokens, revoked webhooks, or TLS/DNS failures.
- Notification provider rate limits or rejected payloads.
- Test/canary alerts failing to reach the receiver within the expected SLA.
- Out-of-band UI policy edits or drift between desired configuration and Grafana Cloud.

Establish a canary alert with fixed labels sent through the default route or a dedicated test route to a monitored channel. Verify from rule firing to notification receipt; if the canary is missed, an independent detector should alert on the notification path. Never send synthetic canaries into production on-call rotations without a formal drill process.

## 12. Common Design Mistakes

- **Using annotations for routing:** policies cannot match annotations like labels. Put `team`, `severity`, and `environment` in labels.
- **Inconsistent labels:** `prod`, `production`, and `prd` create hard-to-maintain policy branches. Use a canonical vocabulary and validate it.
- **Missing default contact point:** unmatched alerts may never reach anyone. Configure a fallback and test alerts with missing labels.
- **Misordered child policies or incorrect continue settings:** alerts are misrouted or delivered multiple times. Inspect the policy tree and use preview.
- **One contact point for all severities:** pages and warnings receive identical handling. Separate receivers by response level when needed.
- **Grouping by high-cardinality labels:** one incident floods channels with notifications. Group only by dimensions that help responders act.
- **Overly broad inhibition or mute rules:** independent alerts get hidden. Scope tightly by service, environment, and incident boundary.
- **Secrets in provisioning files or Terraform state:** credentials can leak. Use secure settings and secret managers, and protect state.
- **Testing only the contact point:** the integration works, yet policies may select the wrong receiver. Test end-to-end from alert instances.
- **No canary monitoring:** notification paths can break silently. Verify delivery periodically through an independent path.

## 13. Pre-Rollout Routing Checklist

- [ ] Standard label conventions exist for `team`, `severity`, `environment`, `service`, and `region`.
- [ ] Labels are attached to alert instances; annotations hold only human-readable content and links.
- [ ] No dynamic labels or personal data inflate cardinality.
- [ ] Root/default policy routes to an actively monitored contact point.
- [ ] Child policies are ordered and use clear matchers.
- [ ] Continue matching is enabled only when intentionally routing to multiple branches.
- [ ] Contact points have valid integrations, owners, credentials, and escalations.
- [ ] Grouping batches alerts from the same incident without merging unrelated incidents.
- [ ] Mute timings and silences have clear scope, justification, and expiration.
- [ ] Templates render common labels, annotations, and runbook links cleanly.
- [ ] Configuration is managed via provisioning/Terraform with drift detection.
- [ ] Test cases cover each team, severity, environment, fallback, and policy overlap.
- [ ] Canary verifies the delivery path from alert rule to recipient.
- [ ] Integration, credential, and notification delivery failures are monitored.

Proper label mapping lets Grafana turn alerts into notifications with clear ownership. When labels are consistent, Notification policies route with a safe fallback, Contact points represent real teams and channels, and the delivery path is tested end-to-end, every alert reaches the right place with enough context to act.
