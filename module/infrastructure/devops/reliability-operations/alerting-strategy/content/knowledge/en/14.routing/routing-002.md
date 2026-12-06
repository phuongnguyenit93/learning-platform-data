# Mapping Owners from the Service Catalog to Receiving Channels

An alert only reaches the right person when the system knows which service is having trouble, which team is responsible, and which channel can receive that type of notification. If owner information is declared piecemeal inside individual alert rules, configurations easily go stale when a service changes teams, renames, or moves environments. A service catalog can serve as the canonical source of truth for the relationship between services and owning teams; the alerting system uses that information to attach labels and route to the appropriate receiver.

In **DEVOPS_ALERTING_STRATEGY**, routing needs to tie into service health, SLOs, and user impact. This lesson covers how to map owners from the service catalog to alert labels, translate those labels into receiving channels in Alertmanager or a paging system, handle missing/stale owners, and test the entire path.

## 1. Flow from Service Catalog to Recipient

The service catalog stores governed metadata about each service. A service record typically has a canonical identifier, display name, owner team, criticality, supported environments, documentation links, and lifecycle information. The alerting system uses part of this metadata to determine the recipient.

Overall flow:

~~~mermaid
flowchart TD
    A[Service catalog] --> B[Validate service ownership]
    B --> C[Normalize service and team identifiers]
    C --> D[Publish metadata to deployment/rule labels]
    D --> E[Alert rule evaluates service signals]
    E --> F[Alert labels: service, team, severity, environment]
    F --> G[Alertmanager route tree]
    G --> H[Static receiver for owning team]
    H --> I[Paging or ticket platform]
    I --> J[On-call schedule and escalation]
    J --> K[Person acknowledges and acts]
    B --> L[Ownership validation alert]
    G --> M[Fallback triage receiver]
~~~

Different components carry distinct responsibilities:

| Component | Responsibility |
|---|---|
| Service catalog | Define canonical service ID, owner team, and service lifecycle status |
| Metadata validation | Verify the service has a valid owner, the team exists, and data follows conventions |
| Deployment/instrumentation | Propagate service identity and required metadata into metrics or alert labels |
| Alert rule | Detect symptoms, assign severity, and preserve routing labels |
| Alertmanager | Match labels against routes, group alerts, and send to receivers |
| Receiver | Deliver notifications to a pager, ticket queue, chat, or intake system |
| Paging/on-call platform | Select the person currently on call, handle acknowledgement, escalate, and manage schedules |
| Fallback triage | Catch alerts missing an owner or unmatched by routes so none are dropped |

The service catalog is the source of truth for ownership; Alertmanager is where notification delivery policies are enforced. Do not expect Alertmanager to query the service catalog directly and dynamically construct receivers from a label value. In standard route configurations, receivers are declared statically. You can generate route configurations from the catalog or forward alerts through a dedicated dispatcher if the list of teams changes frequently.

## 2. Define Ownership Data in the Service Catalog

Before mapping, agree on which fields are authoritative and how they are represented. Example of a condensed record:

~~~yaml
service_id: checkout-api
display_name: Checkout API
lifecycle: production
owner_team: commerce-platform
support_tier: 24x7
criticality: critical
runbook_url: https://runbooks.example/checkout
service_dashboard: https://monitoring.example/d/checkout
~~~

This is an illustrative structure. Actual field names and values should follow your organization's catalog schema. Important fields for routing:

- **service_id:** stable, unique identifier of the service; should match the `service` label used in telemetry.
- **owner_team:** canonical owning team code, such as `commerce-platform`; do not use individual names or personal emails.
- **lifecycle:** indicates whether the service is active, deprecated, retired, or in another state.
- **support_tier:** describes the support coverage window, such as `24x7` or `business-hours`; does not replace severity.
- **criticality:** importance level of the service to inform response policies; keep separate from the severity of an individual incident.
- **runbook_url:** remediation guide maintained by the owner.
- **service_dashboard:** where the on-call engineer inspects service health.

Not every catalog field needs to become an alert label. Only put information needed for identity, routing, grouping, or analysis into labels. Dashboard and runbook links are usually better suited as annotations or display metadata; support tier and criticality can be used during rule generation or policy decisions without needing to be attached to every alert.

### Distinguish Owner, Support Tier, and Severity

These three fields answer three different questions:

| Field | Question | Example |
|---|---|---|
| Owner team | Which team is responsible for the service? | commerce-platform |
| Support tier | Under what schedule is the service supported? | 24x7 |
| Severity | How severe is the current incident? | page, ticket, info |

A critical service does not mean every alert from it is a page. A service with only business-hours support may still need an emergency paging mechanism if SLOs or user impact cross defined criteria. The catalog provides context and owner; the alert rule evaluates symptoms and severity; the on-call schedule determines who can receive a page at that moment.

## 3. Standardize Service and Team Identifiers

Routing depends on components using the exact same code. If the catalog says `commerce-platform`, metrics say `commerce_platform`, and Alertmanager routes match `commerce-team`, alerts may fail to match the intended receiver.

Establish clear conventions:

| Identifier | Rule | Example |
|---|---|---|
| Service ID | Lowercase, stable, unique, independent of display name | checkout-api |
| Team slug | Stable team code, containing no personal names | commerce-platform |
| Environment | Standardized value set | production, staging |
| Severity | Value set recognized by policy | page, ticket, info |
| Region/cluster | Aligned with infrastructure inventory | ap-southeast-1, prod-blue |

Do not use display names as keys if they can change or be written multiple ways. When a team renames, keep the team slug stable or maintain an alias during a transition period so existing routes do not break.

### Verify Metadata Integrity

Before publishing metadata for alerting, verify that:

- The service ID exists in the catalog and is in a monitored state.
- The owner team exists in the team directory and has a corresponding receiver.
- The team slug is spelled accurately with the right casing.
- Every service has a single primary owner or clear primary/secondary owner rules.
- Runbook and dashboard URLs are accessible to on-call responders.
- Retired services do not keep generating routine pages once intentionally decommissioned.
- Ownership changes are recorded with an effective date.

Do not infer an owner from the repository name, namespace, or most recent committer. If the catalog is missing an owner, route it into a missing-metadata workflow instead of guessing.

## 4. Propagate the Owner Team into Alert Labels

An alert needs `service` and `team` labels so Alertmanager can route it. The `team` label should come from validated service catalog metadata via deployment configuration, recording rules, or an alert rule generation pipeline.

The following example alert rule uses a `team` label synced from ownership metadata:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          (
            sum by (service, environment, region) (
              rate(http_requests_total{
                service="checkout-api",
                code=~"5..",
                environment="production"
              }[5m])
            )
            /
            sum by (service, environment, region) (
              rate(http_requests_total{
                service="checkout-api",
                environment="production"
              }[5m])
            )
          ) > 0.05
        for: 5m
        labels:
          service: checkout-api
          team: commerce-platform
          severity: page
        annotations:
          summary: "High error rate on {{ $labels.service }}"
          description: "5xx error rate exceeded 5% in {{ $labels.region }}."
          runbook_url: "https://runbooks.example/checkout"
~~~

In this example, `service` and `team` are validated values from metadata. When ownership changes, the synchronization process must update the labels or relevant rule configurations. Avoid letting individual engineers fill in `team` ad hoc across many rules, as that creates hard-to-control variations.

You can use recording rules or a configuration pipeline to normalize labels before alert rules evaluate. Whichever approach you choose, verify that:

- The `service` label in metrics matches the catalog's service ID.
- The `team` label reflects the current owner, not a previous owner.
- The `severity` label is set by alert logic, not mechanically copied from criticality.
- The `environment`/`region` labels accurately reflect scope.
- No dynamic labels like request ID or user ID alter alert identity.

## 5. Map the Team Label to a Receiver

In Alertmanager, routes match alert labels and select a receiver declared in the configuration. A receiver represents an integration target, such as a paging service, ticket queue, or internal webhook.

Example route configuration:

~~~yaml
route:
  receiver: platform-triage
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="commerce-platform"
        - severity="page"
      receiver: commerce-platform-oncall

    - matchers:
        - team="commerce-platform"
        - severity="ticket"
      receiver: commerce-platform-ticket

    - matchers:
        - team="catalog-platform"
        - severity="page"
      receiver: catalog-platform-oncall

    - matchers:
        - team="catalog-platform"
        - severity="ticket"
      receiver: catalog-platform-ticket

    - matchers:
        - severity="page"
      receiver: central-critical-triage

    - matchers:
        - severity="ticket"
      receiver: central-ticket-triage
~~~

Receivers such as `commerce-platform-oncall` and `commerce-platform-ticket` must be declared under the `receivers` section of the Alertmanager configuration. This example illustrates how `team` and `severity` are mapped; actual endpoints are managed separately.

Team-specific routes are placed before severity-based fallback routes. With default route behavior that stops checking sibling routes after a match, an alert matching a team receiver will not proceed to the general fallback. Verify route order and the `continue` option if your actual setup requires sending one alert to multiple receivers.

### Receivers Are Static Configuration

Do not assume you can write a receiver as an expression interpolated directly from a label, such as `receiver: "{{ $labels.team }}-oncall"`. Standard Alertmanager configurations require specifically declared receiver names.

When there are many teams, there are two approaches:

1. **Generate route/receiver configuration:** a pipeline reads the approved catalog, renders an Alertmanager configuration with static routes and receivers, validates syntax, and deploys it.
2. **Use an intermediate dispatcher:** all alerts go to a shared webhook/receiver; the dispatcher reads the `team` label, looks up a controlled mapping table, and forwards to the corresponding system.

With the dispatcher approach, you need fallbacks, request authentication, authorization controls, retries, idempotency, and delivery error observability. Never let an arbitrary label value become an open URL or callable endpoint.

## 6. Keep Endpoints and Sensitive Information Out of the Service Catalog

The service catalog should store owners and operational metadata, not necessarily each channel's tokens or webhook secrets. Secret endpoints and credentials need to be managed in a secret manager or configuration system with appropriate access controls.

A practical boundary of responsibilities:

| Data | Appropriate management location |
|---|---|
| service ID, owner team, criticality, support tier | Service catalog |
| Team slug to receiver name | Routing configuration or managed mapping table |
| Pager integration key, webhook token, API secret | Secret manager or secure configuration |
| Primary/secondary on-call schedules | Paging/on-call platform |
| Runbooks and dashboards | Permissioned documentation/observability system |
| Severity and firing conditions | Alert rule/policy |

Do not put personal email addresses, phone numbers, or tokens into alert labels. Such data can be copied into logs, notifications, dashboards, or APIs. Alerts only need the team slug; the paging platform is responsible for looking up who is on call from the schedule.

## 7. Handle Missing, Invalid, or Stale Owners

One of the riskiest failures is an alert without an owner or with a `team` label that matches no route. Without a fallback, notifications can fall into an unmonitored default receiver or reach no one.

Cases that must be handled:

| Case | Possible cause | Expected behavior |
|---|---|---|
| Missing `team` label | Rule has not synced metadata or metric lacks `service` | Route to central triage and emit a metadata quality signal |
| Non-existent team slug | Catalog and routing config are out of sync | Fall back by severity and report a mapping error |
| Owner left or team retired | Catalog lifecycle not updated | Do not route to old receiver; send to admin owner/fallback |
| New service has no catalog record | Onboarding incomplete | Block production page release or use an approved temporary owner |
| Multiple owners without clear primary | Overlapping responsibilities | Require a designated primary owner and coordination rules |
| Broken route or receiver | Misconfiguration, expired secret, endpoint outage | Detect delivery failure and trigger fallback/escalation |

The root receiver should be a triage destination with someone accountable for monitoring it, not a blank address. The example above uses `platform-triage` as the default receiver. Page alerts that miss team-specific routes can still go to `central-critical-triage`; unmatched ticket alerts go to `central-ticket-triage`.

Fallbacks must be tested periodically. If the fallback receiver itself fails, there must be separate monitoring for notification delivery and an independent backup channel.

## 8. Map by Severity and Support Tier

Owner team determines the owning group; severity determines the response level; support tier provides schedule context. All three can be combined to select the receiver and policy.

Example:

| Owner team | Severity | Support tier | Receiver/policy |
|---|---|---|---|
| commerce-platform | page | 24x7 | commerce-platform-oncall |
| commerce-platform | ticket | 24x7 | commerce-platform-ticket |
| analytics-platform | page | business-hours | central-critical-triage or approved exception mechanism |
| analytics-platform | ticket | business-hours | analytics-platform-ticket |
| owner missing | page | any | central-critical-triage |
| owner missing | ticket | any | central-ticket-triage |

Support tier must not be used to automatically downgrade severity. If a business-hours service experiences an after-hours incident with severe impact, policy must define the exception: who gets called, response time, and how to trigger it. If no one is on call for that service, the organization must accept and document the risk or design an alternative support mechanism.

You can store support tier in the catalog and use a policy pipeline to generate routes or paging schedule configurations. Do not try to express complex on-call schedules with fragmented route matchers if the paging platform already provides dedicated schedules and escalation.

## 9. Handle Owner Changes and Service Lifecycles

Ownership changes when teams reorganize, services move groups, get split/merged, or are retired. These changes need a traceable process.

A safe workflow:

1. Current owner and new owner confirm the handoff time.
2. Update `owner_team` in the service catalog.
3. Verify the new team slug exists in the team directory and has a receiver.
4. Generate or update the route configuration/mapping table.
5. Validate the new configuration with a validator.
6. Deploy the routing configuration through controlled change management.
7. Trigger a test alert with the new service/team and confirm the right receiver.
8. Monitor live alerts after the transition.
9. Decommission the old receiver or alias only after no valid alerts use it.

During the transition period, you can keep an old team alias or send in parallel to both the new owner and the handing-off team if policy requires. If using `continue` or multiple receivers, avoid unintended duplicate notifications. Changing the `team` label can also change alert identity; anticipate firing/resolved states and deduplication effects.

For retired services, the catalog must mark the lifecycle clearly. Alerts from a decommissioned service can follow an archive or triage policy, but do not delete routes before confirming no alerts or dependencies remain to be monitored.

## 10. Grouping and Routing by Owner

Grouping should bundle alerts that the same team can handle as one problem. Labels such as `service`, `environment`, `region`, and `team` are usually meaningful when defining a notification group's scope.

Example:

~~~yaml
route:
  receiver: platform-triage
  group_by: [alertname, service, environment, region, team]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Do not group solely by `team` if that merges unrelated services and incidents into a single notification. Conversely, adding `pod` or `request ID` to `group_by` can spawn too many tiny groups. Pick group keys around the unit of action: things the team can address together, while still distinguishing `service`/`region` if actions differ.

Routing and grouping serve different roles:

- Routing selects the receiver.
- Grouping decides which alerts appear together in one notification.
- Deduplication suppresses repeated sends for the same state/group.
- Inhibition suppresses secondary notifications while a source alert in the same scope is firing.

Do not use grouping to fix an ownership bug. If alerts from two teams land in the same group but need different receivers, fix the routes or ownership labels.

## 11. Quality Controls for Ownership Mapping

Service-to-team-to-receiver mappings should be verified automatically. Checks that can run in the config pipeline or onboarding workflow include:

- Every production service has a valid owner team.
- Every active team slug has corresponding receivers for supported severities.
- Every route references a declared receiver.
- No two service records share the same service ID.
- No retired team routes are newly generated.
- Receivers have valid credentials and are monitored.
- The root fallback has an accountable owner and a review schedule.
- Service runbooks/dashboards are accessible to the receiving team.

Operational metrics to track:

| Metric | Meaning |
|---|---|
| Unowned alert count | Number of alerts missing an owner or having an invalid team |
| Fallback route rate | Share of alerts going to central triage instead of an owner route |
| Delivery success rate | Share of notifications accepted by receivers |
| Notification delivery latency | Time from Alertmanager send to receiver receipt |
| Acknowledgement time | Time from page to responder acknowledgement |
| Stale ownership count | Number of services whose owner or receiver mapping has not been verified in period |
| Route configuration age | Age of route config since the last catalog sync |

A sudden spike in the fallback route rate can indicate a broken catalog sync, dropped `team` labels, or an undeployed route config. Unowned alerts should not just be counted; there must be an owner and SLA to fix the missing metadata.

## 12. Runbook When an Alert Reaches the Wrong Team or Has No Recipient

When an alert is found going to the wrong receiver, the on-call engineer or triage team should:

1. Confirm `alertname`, `service`, `environment`, `region`, `team`, and `severity` in the payload.
2. Look up the service ID in the catalog to identify the current owner.
3. Compare the alert's `team` label against `owner_team` in the catalog.
4. Check whether route matchers match `team`/`severity`/`environment`.
5. Check whether the receiver is declared, credentials are valid, and the endpoint accepts requests.
6. Determine whether the alert went to fallback or suffered a delivery failure.
7. Hand off the incident to the right owner via a controlled process; document why routing failed.
8. Update the catalog or routing config through the change process—do not patch labels ad hoc on a running alert.
9. Send a test alert to verify the mapping after the fix.
10. Monitor delivery, acknowledgement, and escalation to ensure the new recipient has taken over.

If a page alert has no recipient, use critical fallback triage per policy and open work to fix the metadata/routing. Do not wait for the next incident to fix the route.

## 13. Test Scenarios for Mapping from Catalog to Receiver

Testing must verify both the happy path and metadata error cases.

| Scenario | Expected result | Required evidence |
|---|---|---|
| Service with valid owner team, severity page | Reaches the team's on-call receiver | Alert payload, route match, and receiver delivery |
| Service with valid owner team, severity ticket | Reaches the team's ticket queue | Ticket ID or receiver confirmation |
| Service missing `team` label, severity page | Reaches central critical triage | Fallback notification received |
| Non-existent team slug | Falls back by severity and raises mapping error | Validator logs and notification |
| Owner team changes | New alerts reach the new owner's receiver | Catalog change, route version, and test alert |
| Receiver endpoint fails | Delivery failure detected and forwarded to fallback/escalation | Error logs and fallback event |
| Retired service | Does not generate routine pages outside lifecycle policy | Catalog status and test result |
| Team with multiple services | Alerts grouped properly by service/region | Notification group and member alert list |
| Overlapping route matchers | Correct receiver per designed order/`continue` | Route test and actual received payload |
| Fallback receiver fails | Monitoring signal on fallback path and backup channel | Delivery monitor or game-day drill |
| Broken runbook URL | Metadata check flags invalid link | Link check output and catalog quality alert |

Validate the Alertmanager configuration before deploying, for example using the `amtool` version matching your deployment. Then send test alerts through the real intake path or a test receiver. A correct route match in a config file does not prove the endpoint, credentials, on-call schedule, and acknowledgement mechanism all work.

## 14. Checklist Before Putting Ownership Mapping into Production

- [ ] Service catalog is the canonical source for service ID and owner team.
- [ ] Service ID, team slug, environment, and severity are standardized.
- [ ] Every production service has a valid owner or is routed into a fallback process.
- [ ] `team` labels are synced from validated metadata.
- [ ] Alert rules do not hard-code arbitrary owners or override critical metadata.
- [ ] Route matchers map `team` and `severity` to declared receivers.
- [ ] Receiver endpoints and credentials are managed securely.
- [ ] On-call schedules, acknowledgement, and escalation are managed by an appropriate system.
- [ ] Root receiver and critical/ticket fallbacks are actively monitored.
- [ ] Missing owners, unknown teams, and receiver errors all have fallback behavior.
- [ ] Workflows for owner changes, team renames, and service retirement are defined.
- [ ] Grouping retains necessary `service`/`region`/`team` without creating too many tiny groups.
- [ ] Page, ticket, fallback, delivery failure, and owner handoff paths have been tested.
- [ ] Metrics track unowned alerts, fallback rate, and delivery success.

Reliable ownership mapping starts from an accurate service catalog, propagates the owner team into alert labels consistently, and routes those labels to controlled receivers. With fallbacks for missing metadata, clear on-call schedules, and end-to-end testing from service catalog to recipient, alerts reach the right team even as the organization or services evolve.
