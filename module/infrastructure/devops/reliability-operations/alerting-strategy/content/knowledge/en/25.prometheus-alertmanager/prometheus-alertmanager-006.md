# Designing Routes, Receivers, and Default Routes in Alertmanager

Prometheus Alertmanager receives firing or resolved alerts, groups them into notifications, and delivers them to appropriate target systems. An alert can originate from many services, environments, and owning teams; if the route tree or receivers are poorly designed, alerts can go to the wrong team, arrive as duplicates, or fall into an unmonitored channel.

In **DEVOPS_ALERTING_STRATEGY**, routing must turn service health signals, SLOs, and user impact into notifications with clear human accountability. This lesson covers building a route tree, declaring receivers, designing the default fallback route, combining matchers, grouping and timing settings, handling alerts that do not match specialized routes, and testing the full path from alert to recipient.

## 1. Alertmanager's Role in the Alerting Path

Prometheus evaluates alerting rules and creates alert instances when expressions match. Alertmanager receives those alerts, handles grouping, deduplication, inhibition, silences, and routing, and dispatches notifications through one or more integrations.

Basic flow:

~~~mermaid
flowchart TD
    A[Prometheus alert rules] --> B[Alert instances]
    B --> C[Alertmanager]
    C --> D[Silence and inhibition]
    D --> E[Route tree]
    E --> F[Notification grouping]
    F --> G[Receiver]
    G --> H[Pager or on-call]
    G --> I[Ticket queue]
    G --> J[Webhook or email]
~~~

Different components carry distinct responsibilities:

| Component | Responsibility |
|---|---|
| Alert rule | Detect symptoms and attach labels/annotations |
| Alertmanager | Receive alerts, apply silences/inhibition, route, and group |
| Route | Select processing branch based on labels and inherited settings |
| Receiver | Define one or more target integrations |
| Integration | Deliver to PagerDuty, webhook, email, or other systems |
| On-call platform | Determine active responder, handle acknowledgement and escalation |
| Ticketing system | Track work that needs action without immediate paging |

Alertmanager cannot infer the owning team from a service name if the alert lacks the appropriate labels. Labels such as `service`, `team`, `environment`, and `severity` must be standardized at the source or enriched via a controlled pipeline.

## 2. Understanding the Route Tree and Root Route

Every alert enters the root route. The root route defines the default receiver along with baseline grouping and notification timing policies. Child routes split alerts into more specific branches.

Simple example structure:

~~~yaml
route:
  receiver: central-triage
  group_by: [alertname, service, environment, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: payments-oncall
      matchers:
        - team="payments"
        - severity="page"
    - receiver: payments-ticket
      matchers:
        - team="payments"
        - severity="ticket"
~~~

In this example, the root route accepts all alerts and sets `central-triage` as the default receiver. `payments` alerts with `severity="page"` go to `payments-oncall`; `ticket` alerts for the same team go to `payments-ticket`. Alerts matching no child route use the root route's receiver.

The root route must act as the single entry point of the tree and must not use matchers to narrow itself. Child routes are evaluated only within the scope of a matched parent route. A child route can itself nest deeper child routes to split further by service, region, or response tier.

## 3. The Default Route as a Safety Net

The root receiver must never be an abandoned target, stale address, or unmonitored channel. It is where alerts go when they match no child route, such as:

- Alerts missing `team` or `severity`.
- Newly onboarded teams without a dedicated route yet.
- Newly launched services whose routing rules were not updated.
- A label carrying an unexpected value outside the defined catalog.
- Uncategorized alerts.

A useful fallback needs an owner, an on-call/monitoring schedule, and a runbook for fixing metadata or routing. For example, `central-triage` might route to a platform operations or reliability queue where responders identify the owner and forward the alert.

Do not route unmatched alerts into an unchecked mailbox. If the fallback is unmonitored, routing bugs stay hidden and critical alerts can be missed.

Monitor:
- Number of alerts landing on the root receiver.
- Percentage of alerts missing `team`, `service`, or `severity`.
- Top label values failing to match specialized routes.
- Time from fallback notification until an owner claims the alert.
- Receiver delivery failures and retries.

A sudden spike in the fallback rate usually signals version drift between alert metadata and route configuration.

## 4. Distinguishing Routes, Receivers, and Integrations

These three concepts are often conflated:

- **Route:** decides which alerts follow which processing policy.
- **Receiver:** a logical destination name referenced by a route.
- **Integration:** a delivery mechanism declared inside a receiver.

A single receiver can contain multiple integrations. For example, a team receiver can dispatch a page to a paging platform while also posting a copy to an incident channel. Each integration can have its own settings such as endpoint, credentials, templates, and `send_resolved` behavior.

Example receiver declarations:

~~~yaml
receivers:
  - name: central-triage
    webhook_configs:
      - url: https://notify.example.internal/alertmanager/triage

  - name: payments-oncall
    pagerduty_configs:
      - routing_key_file: /etc/alertmanager/secrets/payments-routing-key

  - name: payments-ticket
    webhook_configs:
      - url: https://tickets.example.internal/hooks/payments

  - name: platform-oncall
    pagerduty_configs:
      - routing_key_file: /etc/alertmanager/secrets/platform-routing-key
~~~

URLs and secret file paths in these examples are illustrative. Receiver names referenced by routes must match declarations in the `receivers` list exactly. Never place routing keys, tokens, passwords, or webhook secrets directly in public repositories or alert labels.

If a receiver combines paging and chat integrations, clarify which integration is the primary system of action. A chat message does not replace a page when policy requires acknowledgement and escalation.

## 5. Designing Labels as Inputs for Routing

Routes typically match on alert labels. Alert rules therefore need stable, consistent, operationally meaningful labels.

Common label schema:

| Label | Meaning | Example |
|---|---|---|
| `alertname` | Symptom name | `HighErrorRate` |
| `service` | Affected service | `checkout-api` |
| `team` | Owning team | `payments` |
| `environment` | Environment | `production` |
| `severity` | Response tier | `page`, `ticket`, `info` |
| `region` | Geographic scope | `ap-southeast-1` |
| `cluster` | Infrastructure cluster | `prod-blue` |

Example alert rule:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRate
        expr: service_error_ratio{service="checkout-api"} > 0.03
        for: 5m
        labels:
          service: checkout-api
          team: payments
          environment: production
          severity: page
        annotations:
          summary: "Checkout error ratio is elevated"
          description: "Check checkout SLIs, request volume, and dependencies."
          runbook_url: "https://runbooks.example/checkout"
~~~

Do not use individual responder names, personal emails, or request IDs as routing labels. Labels should represent ownership and service scope rather than per-request details. Granular labels like `pod`, `instance`, or trace IDs can remain on the alert for investigation, but usually should not enter the group key if the team operates at the service level.

A service catalog can serve as the source of truth for `service`/`team` mappings. Deployment or rule-generation pipelines should verify that the `team` exists and has a matching receiver before publishing changes.

## 6. How Matchers Combine Within a Route

A route can specify multiple matchers. All matchers on the same route must evaluate to true for the route to match; they combine with logical AND.

Example:

~~~yaml
- receiver: payments-production-page
  matchers:
    - team="payments"
    - environment="production"
    - severity="page"
~~~

An alert matches only when it simultaneously has `team="payments"`, `environment="production"`, and `severity="page"`.

Common matcher operators:

| Operator | Meaning | Example |
|---|---|---|
| `=` | Exact match | `severity="page"` |
| `!=` | Not equal | `environment!="staging"` |
| `=~` | Regex match | `severity=~"page|ticket"` |
| `!~` | Negative regex match | `team!~"legacy|unknown"` |

Regex matchers are anchored to the full string. For example, `team=~"pay|catalog"` matches `"pay"` or `"catalog"`. If complex OR logic is needed, use regex or declare separate routes.

Watch out for negative matchers when labels are absent. In Alertmanager, a missing label is treated as an empty string during matcher evaluation. Thus, `team!="payments"` will also match alerts missing the `team` label entirely. If you only want non-empty team values, add `team=~".+"` or place a dedicated route earlier for missing metadata.

## 7. Ordering Specific Routes Before General Ones

Alertmanager evaluates sibling child routes in declaration order. Once a route matches, subsequent sibling routes are skipped by default unless `continue: true` is set on the matched route.

Error-prone ordering example:

~~~yaml
routes:
  - receiver: all-production
    matchers:
      - environment="production"

  - receiver: payments-oncall
    matchers:
      - team="payments"
      - severity="page"
~~~

A `payments` production page alert matches `all-production` first. Because `continue` defaults to `false`, the `payments-oncall` route below it is never evaluated.

Reordered properly:

~~~yaml
routes:
  - receiver: payments-oncall
    matchers:
      - team="payments"
      - severity="page"

  - receiver: all-production
    matchers:
      - environment="production"
~~~

Specific routes go before general routes. Never expect Alertmanager to pick the "most specific" matcher automatically; configuration order determines the match.

## 8. Using `continue` for Intentional Fan-Out

`continue: true` tells Alertmanager to keep evaluating subsequent sibling routes after the current route matches. This enables fan-out when one alert must go to multiple destinations for distinct purposes.

For example, sending every production alert to an audit channel while still routing to the owning team:

~~~yaml
routes:
  - receiver: production-audit
    matchers:
      - environment="production"
    continue: true

  - receiver: payments-oncall
    matchers:
      - team="payments"
      - severity="page"
~~~

A `payments` production page alert matches `production-audit` and then continues to `payments-oncall`. Without `continue: true` on the audit route, `payments-oncall` would never be reached.

Enable `continue` only when fan-out is an explicit requirement. If multiple routes deliver to the same responder or paging service, responders will receive duplicate notifications. Verify delivery counts and each integration's purpose in tests.

## 9. Parent Routes, Child Routes, and Inheritance

A child route is evaluated only if the alert matches its parent route. Both parent and child matchers must hold. Attributes omitted on a child route—such as `receiver`, `group_by`, and timing settings—are inherited from its parent.

Example:

~~~yaml
route:
  receiver: central-triage
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: production-triage
      matchers:
        - environment="production"
      routes:
        - receiver: payments-oncall
          matchers:
            - team="payments"
            - severity="page"
        - receiver: catalog-oncall
          matchers:
            - team="catalog"
            - severity="page"
~~~

Alerts must match `environment="production"` to enter the production subtree. `payments` pages go to `payments-oncall`. Other production alerts matching no child route inherit the parent's `production-triage` receiver. Staging alerts never enter the production branch and fall back to the root receiver or a dedicated staging branch if defined.

Changing `receiver` or `group_by` on a parent route can cascade to child routes via inheritance. Always review the entire path from root to leaf route rather than inspecting a single YAML block in isolation.

## 10. Example Route Tree with Clear Fallbacks

The example below catches missing metadata first, then specialized routes, and leaves the root receiver as the final safety net:

~~~yaml
route:
  receiver: central-triage
  group_by: [alertname, service, environment, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: metadata-triage
      matchers:
        - team=""
      continue: false

    - receiver: payments-oncall
      matchers:
        - team="payments"
        - severity="page"

    - receiver: payments-ticket
      matchers:
        - team="payments"
        - severity="ticket"

    - receiver: platform-oncall
      matchers:
        - severity="page"

    - receiver: platform-ticket
      matchers:
        - severity="ticket"
~~~

Expected behavior:

- Alerts missing `team` go to `metadata-triage`.
- `payments` pages go to `payments-oncall`.
- `payments` tickets go to `payments-ticket`.
- Pages for other teams go to `platform-oncall`.
- Tickets for other teams go to `platform-ticket`.
- Alerts with unsupported or missing `severity` match no child route and land in `central-triage`.

The root receiver is not a "low-priority" route. It catches uncategorized alerts and must be monitored like a live operational queue.

## 11. Declaring Receivers for Different Response Types

Systems typically require several receiver types:

| Receiver | Purpose | Example target |
|---|---|---|
| `central-triage` | Fallback and uncategorized metadata | Platform triage team webhook |
| `team-oncall` | Urgent pages | Paging service |
| `team-ticket` | Time-bounded work items | Ticket queue |
| `audit` | Log or observe production alerts | Incident/audit channel |
| `non-production` | Test/staging notifications | Chat channel or digest |

One receiver can hold multiple integrations—for example, paging the on-call service while posting a summary to an incident channel. Clarify which integration owns acknowledgement and escalation.

Do not page every member of a team directly if your paging platform can target the primary on-call responder. Schedules, escalations, and acknowledgements belong in a dedicated paging system.

## 12. Grouping and Notification Timing

Routing selects the receiver; grouping decides which alerts merge into a single notification group. Common timing parameters:

| Parameter | Role |
|---|---|
| `group_by` | Labels defining a notification group |
| `group_wait` | Wait before sending the first notification of a new group |
| `group_interval` | Wait between update notifications for an existing group |
| `repeat_interval` | Reminder interval while alerts remain firing |

Example:

~~~yaml
route:
  receiver: central-triage
  group_by: [alertname, service, environment, cluster, team]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Values are illustrative. Critical pages may need a short `group_wait`; tickets can wait longer to gather context. `repeat_interval` should align with `group_interval` and your deployed Alertmanager version.

Never put `request_id`, `trace_id`, or `container_id` into `group_by`, as they fragment alerts into tiny single-alert groups. Keep `instance` labels inside each alert for triage, but group by operational unit such as `service`, `cluster`, `region`, or `team`.

## 13. Distinguishing Routing from Inhibition and Silences

All three mechanisms relate to notifications, yet solve distinct problems:

- **Routing:** selects the receiver and notification policy.
- **Inhibition:** suppresses notifications for target alerts when a matching-scope source alert is firing.
- **Silence:** temporarily mutes notifications for alerts matching specific matchers over a set window.

For instance, `DatabaseDown` can inhibit `HighApiLatency` for the same `service` and `region`, while `DatabaseDown` itself still routes to the database owner. Silencing a service during a maintenance window does not alter its receiver; it only mutes notifications within that scope and time window.

Do not use silences to paper over broken routing. If alerts reach the wrong team, fix the labels or route. Do not use inhibition to hide an independent alert merely because it often fires alongside another alert.

## 14. Protecting Routes and Receivers Against Misconfiguration

A route can fail to match due to:

- Missing labels or inconsistent label values.
- A team slug changing without updating routes.
- `severity` values outside the allowed schema.
- A new service missing a route entry.
- Parent route failing to match, preventing child evaluation.
- General route ordered ahead of a specific route.
- Typo in a receiver name or undeclared receiver.

Validate at two levels:

1. **Config validation:** every referenced receiver is declared; YAML syntax and matchers are valid.
2. **Behavioral validation:** representative label sets resolve to the expected receivers, and unmatched alerts land on the root receiver.

The root receiver catches unmatched alerts in production, whereas misspelled receiver names are validation errors that should be caught before deployment.

For new teams, routes and receivers can be generated from a service catalog through a configuration pipeline. If using dynamic dispatchers, enforce endpoint validation, authentication, retries, and idempotency; never turn an arbitrary alert label into an unrestricted outbound URL.

## 15. Testing Configuration and Route Matching

Before deploying, validate configuration using an `amtool` version matching your running Alertmanager.

Example:

~~~bash
amtool check-config alertmanager.yml
~~~

Versions supporting route testing can run `amtool` route-test commands. Check `--help` on your installed version to confirm syntax and flags. Do not check only whether YAML parses; verify receiver references, matchers, and the route tree.

Sample label set:

~~~text
alertname=HighErrorRate
service=checkout-api
team=payments
environment=production
severity=page
region=ap-southeast-1
~~~

Test matrix:

| Label set / scenario | Expected receiver |
|---|---|
| `payments` + `production` + `page` | `payments-oncall` |
| `payments` + `production` + `ticket` | `payments-ticket` |
| `catalog` + `production` + `page` | `platform-oncall` if no dedicated `catalog` route exists |
| Missing `team` + `page` | `metadata-triage` |
| Unknown `team` + `page` | `platform-oncall` via severity fallback |
| Missing `severity` | `central-triage` |
| Invalid `severity` | `central-triage` |
| `staging` + `team=payments` + `page` | `payments-oncall` unless team route restricts environment; add `environment` matcher if separation is needed |
| Production page requiring audit fan-out | Both `production-audit` and owner receiver when audit route sets `continue: true` |

Clarify explicitly whether team routes restrict `environment`. If `payments-oncall` is strictly for production, add `environment="production"` and define a separate staging route or let staging fall back.

## 16. Testing End-to-End Delivery

Route tests prove only receiver selection logic. They do not prove that integrations can deliver notifications, credentials are valid, or the paging platform has an active responder.

An end-to-end test should verify:

1. A test alert is sent to Alertmanager.
2. The expected route matches.
3. The notification group forms properly.
4. The receiver triggers the right integration.
5. The destination endpoint receives the payload.
6. The paging platform creates an incident/page or the ticketing system creates a ticket.
7. A test responder can acknowledge.
8. Resolved notifications are processed as configured.
9. Delivery failures are logged and covered by retry/fallback policies.

Test in staging or use a test receiver to avoid waking production on-call unexpectedly. For webhooks, verify HTTP status codes, timeouts, retries, and duplicate handling. For paging integrations, verify service/routing keys, schedules, escalation policies, and test users.

## 17. Runbook When Alerts Go to the Wrong Place or Never Arrive

When notifications fail to reach the expected receiver:

1. Capture the alert payload and record all labels.
2. Check whether Alertmanager received the alert.
3. Check whether any silence or inhibition applies.
4. Walk the route tree from root, noting the matching parent and first matching child route.
5. Inspect sibling route ordering and `continue` flags.
6. Verify the selected receiver name is spelled correctly and declared.
7. Inspect receiver integration settings, credentials, endpoints, and delivery logs.
8. Check whether the fallback root receiver caught the alert.
9. If it hit the fallback, inspect `team`/`service`/`severity` labels and fix metadata or routes.
10. Run config validation and route tests after making corrections.
11. Send a test alert end-to-end and confirm acknowledgement.
12. Document the root cause and add a regression test.

If critical pages fail to deliver, activate your organization's backup incident/escalation channel immediately rather than waiting for the next alert to verify the fix.

## 18. Common Design Mistakes

| Mistake | Impact | Improvement |
|---|---|---|
| Root receiver is an unmonitored mailbox | Unmatched alerts are silently dropped | Use an owned central triage queue and track fallback rate |
| General route ordered before specific route | Alerts hit the wrong receiver | Order specific routes first |
| Route references an undeclared receiver | Config validation fails | Validate receiver names in CI pipelines |
| Unstandardized `team`/`severity` labels | Matchers fail to match | Enforce a service catalog and label schema |
| Unintentional `continue: true` | Duplicate notifications sent | Enable only for designed fan-out |
| `group_by` includes dynamic labels | Too many fragmented groups | Group by `service`/`cluster`/`team` |
| Using silences to mask routing bugs | Alerts misroute again once maintenance ends | Fix routes or alert labels |
| Testing routes without testing integrations | Valid config fails to notify humans | Run end-to-end delivery tests |
| Ignoring fallback volume | Broken routes persist unnoticed | Dashboard and alert on fallback rate |

## 19. Checklist Before Deploying Routes and Receivers

- [ ] Root route defines a default receiver with active operational ownership.
- [ ] Every referenced receiver is declared with an exact name match.
- [ ] Every receiver has securely managed integrations, endpoints, and credentials.
- [ ] Alert labels `service`, `team`, `environment`, and `severity` are standardized.
- [ ] Route matchers accurately reflect ownership and response tiers.
- [ ] Specific routes appear before general routes.
- [ ] `continue` is enabled only for explicit fan-out requirements.
- [ ] Parent/child route hierarchies and inherited settings have been reviewed.
- [ ] Alerts with missing or invalid labels have a working fallback.
- [ ] Grouping and notification timings match urgency levels.
- [ ] Root fallback rate and delivery failures are monitored.
- [ ] Config validation and route matching tests pass.
- [ ] Receiver delivery, acknowledgement, and resolved notifications are tested.
- [ ] Runbooks exist for misrouted alerts and receiver failures.

Reliable Alertmanager routing starts with clean labels, an ordered route tree, and properly declared receivers. The root receiver acts as a safety net for uncategorized alerts; specialized routes deliver pages and tickets to the right teams; and end-to-end testing proves notifications actually reach accountable responders.
