# Routing to Internal or External Dependency Owners

A multi-region service often depends on many components operated by different teams: shared APIs, databases, message brokers, identity platforms, DNS, networking, payment providers, or SaaS services. When a dependency degrades, multiple consuming services may fire alerts simultaneously. If every alert goes to each consumer's on-call team, responders receive a flood of duplicate notifications and have to hunt down the root-cause owner themselves. If alerts go only to the dependency provider team, consumer teams may remain unaware of the impact on their users.

This lesson belongs to the **Multi-Region and Dependencies** chapter of the **DEVOPS_ALERTING_STRATEGY** module — designing actionable operational alerts grounded in service health, SLOs, and user impact. Its focus is identifying the right responsible team for internal or external dependencies, routing by blast radius, coordinating owning and consuming teams, and maintaining clear escalation paths.

After this lesson, operators will be able to:

- Distinguish the dependency owning team, consuming teams, and incident coordinators.
- Build a dependency catalog with owners, criticality, deployment regions, and escalation procedures.
- Attach stable metadata to alerts to route to the right team.
- Build dedicated routes for internal dependencies, external vendor integrations, and multi-region incidents.
- Use grouping and inhibition to cut duplicate notifications while keeping user-impact signals.
- Write runbooks and test routes, fallbacks, and notification lifecycles.

## 1. Clarifying responsibilities when a dependency fails

A dependency has at least two responsibility perspectives:

- **Dependency owning team (provider/owner team):** responsible for operating the component, monitoring its health, restoring service, and communicating changes or incidents.
- **Consuming team (consumer team):** responsible for integrating the dependency into their product, setting appropriate timeouts/retries/fallbacks, tracking consumer SLOs, and mitigating user impact.
- **Incident commander or coordination team:** coordinates when an incident crosses team boundaries, affects multiple services, or spans regions; maintains the timeline, sets priorities, and issues updates.

The dependency owner and consumer do not replace each other's responsibilities. For instance, an internal identity platform may be operated by the Identity team, while the Checkout team owns checkout behavior and user experience. When Identity fails, Identity fixes the underlying platform cause; Checkout measures affected transactions, applies designed fallback behavior, and updates product status.

For external dependencies, the vendor is responsible for their service under contract and support SLAs. However, the internal team integrating that vendor remains accountable to the company's systems. Alerts must route to the internal integration team or service team capable of mitigating impact, opening a vendor support case, and coordinating recovery. Never assume an external vendor receives pages from internal alerting systems.

| Dependency type | Primary alert recipient | Coordinating teams | Handling responsibilities |
|---|---|---|---|
| Internal API or platform | API/platform owning team | Affected consumer teams | Owner restores dependency; consumers confirm impact and shed load |
| Shared database or message broker | Data/platform team owning the cluster | Consuming application teams | Owner handles cluster, replication, queues; consumers inspect queries, backlogs, and retries |
| SaaS service or external vendor API | Internal integration owning team | Vendor management, procurement, or IC if needed | Integration team verifies errors, opens vendor case, and protects user experience |
| External DNS, network, or cloud control plane | Internal network/cloud team | Affected service teams and incident commander | Internal owner coordinates vendor, checks failover, and bounds regional scope |
| Multi-region impacting dependency | Dependency owner and incident commander per policy | Consumers in affected regions | Assess blast radius, failover status, and recovery sequence |

## 2. Identifying owners before creating alerts

Reliable routing starts with accurate ownership data. Every critical dependency should have an entry in a service catalog or dependency registry. Rule authors should not rely on memory for team names, on-call channels, and runbook URLs.

A minimal entry should include:

| Field | Purpose | Example |
|---|---|---|
| `dependency_id` | Stable identifier linking metrics, alerts, and runbooks | `identity-api` |
| `dependency_type` | Distinguishes internal from external dependencies | `internal` / `external` |
| `owner_team` | Internal team responsible for operations or integration | `identity-platform` |
| `consumer_services` | Registered consuming services | `checkout`, `account` |
| `criticality` | Importance to business flows | `critical` / `high` / `standard` |
| `supported_regions` | Regions with supported instances or endpoints | `ap-southeast-1`, `eu-west-1` |
| `escalation_policy` | On-call policy and escalation chain | `identity-primary` |
| `runbook_url` | Guide for verification, mitigation, and recovery | Internal runbook URL |
| `support_path` | How to reach internal or vendor support | On-call, vendor portal |
| `reviewed_at` | Timestamp when the owner last confirmed accuracy | Most recent review date |

The catalog should also store dependency relationships: which service calls which dependency, in which region, for which business flow, and with what failover options. One shared dependency may have many consumers; one consumer may have many dependencies. These relationships help the incident commander determine blast radius when a root alert fires.

Standardize naming conventions for `dependency_id` and `owner_team`. IDs must remain stable across deployments, independent of pods, IPs, ephemeral hostnames, or release versions. Team names must match the on-call directory and ownership system. When ownership changes, update the registry and test routes in the same change.

Automate metadata quality checks:

- Every production dependency has a valid `owner_team` and active `escalation_policy`.
- Every critical dependency has a declared runbook and consumers.
- Owners confirm periodically, especially after team reorganizations or vendor changes.
- Dependencies lacking an owner trigger a configuration alert to the central platform team.
- Alerts referencing a `dependency_id` missing from the catalog enter a triage fallback queue rather than being dropped.

When many teams exist, use the service catalog as the source of truth and generate route configs from reviewed data. Avoid duplicating the same mapping across multiple rule files where copies easily drift.

## 3. Attaching routing labels to alerts

Alerts must carry enough metadata for the router to know who must act and why. Useful labels typically include:

- **`dependency_id`:** specific dependency having issues.
- **`dependency_type`:** `internal` or `external`.
- **`owner_team`:** internal team responsible for the dependency or integration.
- **`owner_status`:** ownership mapping status, such as `resolved` or `unresolved`.
- **`consumer_team`:** team owning the consuming service.
- **`consumer_service`:** affected service.
- **`region`:** region where the signal is measured or the failure occurs.
- **`impact_scope`:** `single-region`, `multi-region`, or `global`.
- **`severity`:** `warning`, `critical` per response policy.
- **`alert_family`:** signal group such as `dependency` or `consumer_symptom`.

Not every alert needs every label. Choose a consistent schema with clear values and low cardinality. Never use `request_id`, `user_id`, `trace_id`, session IDs, parameterized URLs, dynamic IP addresses, or transaction IDs as routing labels. Those create high time-series counts, break grouping, and increase storage costs. Detailed request context belongs in logs, traces, or appropriate annotations.

Example alert for an internal identity API:

~~~yaml
labels:
  alert_family: dependency
  dependency_id: identity-api
  dependency_type: internal
  owner_team: identity-platform
  owner_status: resolved
  consumer_team: checkout
  consumer_service: checkout-api
  region: ap-southeast-1
  impact_scope: single-region
  severity: critical
annotations:
  summary: "Identity API failing in ap-southeast-1"
  description: "Error rate exceeded threshold; check SLO and affected consumers."
  runbook_url: "REPLACE_WITH_IDENTITY_RUNBOOK"
~~~

Example alert for an external payment gateway:

~~~yaml
labels:
  alert_family: dependency
  dependency_id: payment-gateway
  dependency_type: external
  owner_team: checkout-integrations
  owner_status: resolved
  consumer_team: checkout
  consumer_service: checkout-api
  region: ap-southeast-1
  impact_scope: multi-region
  severity: critical
annotations:
  summary: "Payment gateway degraded across multiple regions"
  description: "checkout-integrations team verify errors, failover status, and open vendor support case."
  runbook_url: "REPLACE_WITH_PAYMENT_RUNBOOK"
~~~

In these examples, `owner_team` is always an internal team capable of taking action. For external dependencies, that is the integration team; vendor names and support case IDs can live in annotations or the catalog depending on security requirements. Never put contract terms, tokens, or credentials into labels.

Values for `region` and `impact_scope` must follow a consistent system-wide definition. `region` typically indicates the region represented by the measurement or alert; `impact_scope` indicates the user blast radius. An alert measured in one region can still have `impact_scope: global` if a shared dependency outage disrupts all regions.

## 4. Separating root alerts from symptom alerts

When a dependency degrades, two groups of alerts may appear:

1. **Dependency root alerts:** e.g., elevated error rate on `identity-api`, database replication lag exceeding threshold, or failing probes to a vendor.
2. **Consumer symptom alerts:** e.g., elevated latency on checkout API, failing logins, or backed-up transaction queues.

Root alerts normally route to the dependency owner. Symptom alerts help consumers understand the impact on their product. If a single incident triggers 20 alerts across 20 consumers, consolidate them and page only as policy dictates. Never suppress consumer signals completely if consumers have distinct SLOs, priorities, or fallbacks.

Combine multiple signals to determine severity:

- Dependency error rate or latency.
- Number of affected consumers and regions.
- Error budget burn rate of related SLOs.
- Failover state: not triggered, succeeded, degraded, or failed.
- Ability to keep serving core business flows.

Example policy:

| Scenario | Suggested level | Routing |
|---|---|---|
| Single probe fails, all other signals normal | Do not page yet; observe or warning | Owner dashboard/notification |
| Dependency shows sustained errors while consumers remain within SLO | Warning | Owner and consumer notification |
| One region loses dependency, failover succeeds but redundancy reduced | Warning or critical depending on criticality | Regional owner and consumer owner |
| Critical dependency fails across regions, burn rate rising fast | Critical | Dependency owner, key consumers, and incident commander |
| External dependency down, payment or login flows disrupted | Critical | Internal integration team, consumer on-call, and incident coordination |
| Owner metadata missing or invalid | Critical for key dependencies; warning for standard | Fallback owner and catalog governance group |

Do not elevate severity just because a dependency name includes the word "critical." Severity must tie to real impact, error budget burn speed, and mitigation options. Conversely, a low-traffic dependency can still be critical if it blocks an essential business flow.

## 5. Routing internal dependencies

For internal dependencies, root alerts should go to the team operating that component. Consumer owners need notification when their service suffers notable impact or must change operational behavior.

Examples:

- Checkout calls `identity-api`. Alerts on `identity-api` errors route to `identity-platform-oncall`; alerts on checkout impact route to `checkout-oncall` if checkout SLOs are breached.
- Multiple services share a message broker. Cluster or replication alerts belong to Messaging; backlog alerts for a specific consumer belong to that consumer's owning team.
- A shared database has lag on a replica in one region. Infrastructure alerts belong to Database; query or timeout alerts from one application stay with the application team if the cause lies in how that consumer queries the database.

Before routing, identify where the signal is measured. Provider-side metrics report component health; consumer-side metrics report the caller's experience. When both sides fire alerts, preserve `dependency_id` and the relevant region so incidents can be linked.

If many consumers share a dependency, do not page every consumer simply because one upstream probe failed. The dependency owner receives the primary page; consumers receive grouped notifications or separate pages when their own SLOs breach. For high-priority business flows, policy may notify consumers even when the dependency owner is already paged.

## 6. Routing external dependencies

External dependencies include payment APIs, email/SMS providers, SaaS services, DNS, CDNs, cloud databases, or network carriers. Internal teams do not directly control vendor remediation, yet they still control how the product responds to failures.

Alerts must route to the internal integration owning team. That team's runbook should specify:

- How to confirm the incident via multi-region probes and live consumer metrics.
- Official vendor status page or support channel.
- Contracted support tier, how to open a case, and required diagnostic details.
- Timeouts, retries, circuit breakers, queues, or fallbacks currently enabled.
- Criteria for shifting traffic to a backup vendor or endpoint.
- How to notify consumer teams and update the incident commander.
- Recovery verification criteria before moving traffic back to the primary path.

Never page an uncontrolled vendor email address or webhook directly. Internal systems should file tickets or send notices through approved integrations, while the integration team remains accountable for tracking responses and deciding next steps.

A single probe to a vendor status page does not prove product impact. Status pages can lag or reflect other regions. Cross-check against probes from your own regions, consumer-side error rates and latencies, and failover state. If only one region fails, route to the regional owner and integration team to check network paths or regional endpoints.

## 7. Configuring routes by owner and blast radius

In Alertmanager, routes form a tree. Child routes are evaluated sequentially. When a route matches and `continue` is disabled, sibling evaluation stops; when `continue: true` is enabled, Alertmanager keeps evaluating subsequent routes. This lets an alert route to the dependency owner while also reaching an incident commander or consumer owner per policy.

The example below illustrates fixed teams within an organization:

~~~yaml
route:
  receiver: central-platform-oncall
  group_by: ["alertname", "dependency_id", "region", "owner_team"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - dependency_type="internal"
        - owner_team="identity-platform"
        - severity="critical"
      receiver: identity-platform-oncall
      continue: true

    - matchers:
        - dependency_type="external"
        - owner_team="checkout-integrations"
        - severity="critical"
      receiver: checkout-integrations-oncall
      continue: true

    - matchers:
        - owner_status="unresolved"
        - severity="critical"
      receiver: central-platform-oncall
      continue: true

    - matchers:
        - impact_scope="multi-region"
        - severity="critical"
      receiver: incident-coordinator-oncall
      continue: true

    - matchers:
        - consumer_team="checkout"
        - severity="critical"
      receiver: checkout-oncall

    - matchers:
        - severity="warning"
      receiver: dependency-notifications

receivers:
  - name: central-platform-oncall
    # Declare platform on-call and fallback integration here.
  - name: identity-platform-oncall
    # Declare Identity team integration here.
  - name: checkout-integrations-oncall
    # Declare vendor integration team integration here.
  - name: incident-coordinator-oncall
    # Declare incident commander integration here.
  - name: checkout-oncall
    # Declare Checkout team integration here.
  - name: dependency-notifications
    # Declare warning notification channel here.
~~~

In this illustrative configuration:

- Critical alerts for `identity-api` go to the Identity team.
- Critical alerts for `payment-gateway` go to `checkout-integrations`.
- If the alert has multi-region scope, routing continues to the incident coordinator.
- Alerts with `consumer_team="checkout"` continue to the Checkout team.
- Critical alerts with `owner_status="unresolved"` route to `central-platform-oncall` as a fallback. The metadata enrichment pipeline must set this status when `owner_team` is empty or missing from the catalog; the root receiver serves as an extra safety net if an alert matches no child route.
- Warnings go to a notification channel rather than auto-paging.

Receiver names are placeholders; replace them with real integrations and verify syntax against your Alertmanager version. A fallback receiver at the root route ensures unmatched alerts still land somewhere. In production, add a dedicated route for unresolved owners and a dashboard tracking fallback alert volume.

Important note: Alertmanager receivers are static configuration. You cannot assume that setting `owner_team` to an arbitrary value will dynamically create a matching receiver. With few teams, declare routes explicitly as shown. With many teams or frequent ownership changes, use a pipeline generating config from the catalog or a routing gateway that looks up `owner_team`, enforces policy, and forwards to the corresponding integration. Any gateway must include fallbacks, audit logging, and mapping tests; never build dynamic routing by concatenating strings into undeclared receiver names.

## 8. Grouping and inhibition between provider and consumer

Grouping merges alerts sharing a dependency, region, and owner into one notification. For shared dependencies, grouping by `alertname`, `dependency_id`, `region`, and `owner_team` is typically useful. Grouping by pod or request ID produces per-instance notifications and blinds responders to the overall incident.

Choose grouping keys aligned with remediation goals:

- Group by `dependency_id` so the owner sees a single incident for a shared component.
- Preserve `region` when faults can be region-specific; do not collapse two regions needing separate recovery actions into one group.
- Retain `consumer_service` or `consumer_team` when consumer teams need visibility into product-specific impact.
- Do not group all external dependencies together; DNS and payment outages have different owners, runbooks, and actions.

Inhibition can temporarily suppress consumer symptom alerts when the dependency root alert is firing in the same scope. For example:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alert_family="dependency"
      - severity="critical"
      - dependency_id=~".+"
      - region=~".+"
    target_matchers:
      - alert_family="consumer_symptom"
      - dependency_id=~".+"
      - region=~".+"
    equal:
      - dependency_id
      - region
~~~

This rule requires both source and target alerts to have non-empty `dependency_id` and `region`; both labels must match for inhibition to apply. A critical `identity-api` root alert in one region can suppress consumer symptom alerts in that exact region. Consumer alerts in other regions remain active to catch independent issues or failed failovers.

Do not inhibit based solely on `severity` or `dependency_type`. Two alerts can share a severity while having different causes. Never use inhibition to hide alerts requiring independent action, such as a consumer queue still growing after the dependency recovers. Before enabling a rule, verify that symptom alerts actually carry the matching `dependency_id`; if metadata is incomplete, preserve notifications and route to manual triage.

Grouping consolidates notifications; inhibition suppresses notifications under defined relationships. Neither deletes alerts from observability data or replaces root-cause remediation.

## 9. Fallbacks and escalation when owners do not respond

A route is only reliable when an execution path exists if the owner is missing, wrong, or unresponsive. Fallback design should include:

1. **Unknown owner:** route alerts to the platform team or service catalog maintainers, preserving `dependency_id`, `region`, `severity`, and runbook.
2. **No on-call response:** escalate to secondary/on-call manager per policy; avoid infinite re-pages to the same channel.
3. **Owner engaged but scope exceeds team:** open a joint incident and invite relevant dependency/consumer owners.
4. **Vendor unresponsive:** integration team uses alternate contracted support channels, evaluates failover, and updates the coordinator.
5. **Dependency recovered:** verify metrics and consumer experience return to normal, then resolve alerts and document case/vendor references if any.

Every critical alert should have defined acknowledgement SLAs, escalation timeouts, and next responders. These intervals must match organizational on-call policy. Do not apply one fixed timer across every dependency if criticality and support contracts differ.

Track routing quality metrics separately:

- Percentage of alerts with a valid owner.
- Percentage of alerts reaching the right receiver on the first hop.
- Latency from firing to notification and acknowledgement.
- Count of alerts landing in fallback.
- Count of failed routes or receiver errors.
- Count of incidents misrouted or bounced across teams.

If fallback volume rises, fix the catalog, labels, or route generator. Never treat fallback as the normal destination for alerts.

## 10. Runbook for multi-region dependency incidents

Runbooks should clarify who does what and how owners, consumers, and the incident commander coordinate. Typical flow:

1. **Confirm alert:** inspect `dependency_id`, `dependency_type`, `owner_team`, `consumer_service`, `region`, `impact_scope`, and `severity`.
2. **Assess blast radius:** cross-check consumer list, failing regions, impacted request ratio, and SLO burn rates.
3. **Identify owner:** look up dependency registry; verify on-call team, escalation policy, runbook, and route status.
4. **Isolate source:** compare provider-side and consumer-side probes; determine whether the fault is in the dependency, network path, regional config, or consumer usage pattern.
5. **Verify failover:** confirm traffic shifted cleanly to backup region/endpoint, capacity suffices, and retries are not amplifying load.
6. **Mitigate impact:** apply tested timeouts, circuit breakers, queueing, rate limits, or fallbacks; roll back recent changes if evidence links them.
7. **Coordinate vendor:** for external dependencies, integration team opens a case, provides timestamps/regions/request correlation IDs, and tracks responses.
8. **Update status:** incident commander communicates affected regions, services, impact, ongoing actions, and next update time.
9. **Verify recovery:** inspect health probes, error ratios, latencies, backlogs, and SLOs per region before restoring normal traffic.
10. **Close incident:** resolve alerts, archive timeline, handling owners, vendor case IDs, and preventive follow-ups.

Runbooks should include provider and consumer dashboards, dependency maps, vendor status pages, escalation paths, verification commands/actions, and rollback criteria. Never store tokens, passwords, API keys, or personal data inside alert payloads or public runbooks.

## 11. Testing routing before production rollout

Testing must prove alerts reach the right owner and fallbacks work when metadata is missing. Checking YAML syntax alone is insufficient; test the full notification delivery path.

~~~mermaid
flowchart TD
  A["Metric / synthetic probe"] --> B["Alert rule generates signal"]
  B --> C["Enrich dependency metadata"]
  C --> D{"Valid owner?"}
  D -->|Yes| E["Route to dependency owner"]
  D -->|No| F["Fallback platform on-call"]
  E --> G["Grouping / inhibition"]
  F --> G
  G --> H{"Multi-region scope?"}
  H -->|Yes| I["Incident coordinator"]
  H -->|No| J["Consumer notification per impact"]
  I --> K["Acknowledge and runbook"]
  J --> K
~~~

Minimum test matrix:

| Test case | Input data | Expected outcome |
|---|---|---|
| Critical internal dependency | `dependency_type=internal`, valid `owner_team` | Pages exact owning team |
| Critical external dependency | `dependency_type=external`, `owner_team` is integration team | Pages internal integration team; includes vendor case step |
| Multi-region incident | `impact_scope=multi-region`, `severity=critical` | Owner paged and incident coordinator notified |
| Consumer affected | Valid `consumer_team` and `consumer_service` | Consumer team receives notification/page per its SLO |
| Missing owner | `owner_team` empty or absent from catalog | Alert hits fallback, never dropped |
| Two alerts same dependency and region | Same `dependency_id`, `region`, `alert_family` | Grouping consolidates notifications per policy |
| Symptom alert same dependency | Critical root alert and `consumer_symptom` sharing `dependency_id`/`region` | Inhibition applies strictly to that scope |
| Alert in another region | Same `dependency_id`, different `region` | Not falsely inhibited |
| Receiver failure | Notification integration returns error | Retries/escalation or delivery failure alert fires |
| Dependency recovers | Metrics return within normal thresholds | Alert resolves, notification lifecycle closes cleanly |

Use the system's config validation tools, such as `amtool check-config <file-alertmanager.yml>` and `promtool check rules <file-rules.yml>`. In staging, trigger test alerts carrying labels representing each dependency type and confirm delivery to registered receivers. Also test unmatched routes, owners removed from the catalog, downed receivers, and two regions in differing states.

Do not fire a production alert that causes live paging just to test routes. Use test receivers, staging environments, or isolated test labels. After updating the catalog or route config, re-run relevant test cases and store test results with the change.

## 12. Common routing mistakes

- **Routing only to consumers:** multiple consumer teams get paged despite a shared dependency root cause. Add routing to the dependency owner and group by `dependency_id`.
- **Routing only to providers:** consumers remain unaware their product SLOs are breached. Add consumer notifications or pages when impact crosses policy thresholds.
- **Assigning owners via pod or region names:** ownership shifts across deployments and creates brittle routing. Use `owner_team` from the catalog.
- **Treating an external vendor as internal owner:** no internal team takes charge of filing cases and mitigating impact. Assign `owner_team` to the internal integration team.
- **Using high-cardinality labels:** fragments grouping and overloads metric storage. Use only stable routing labels.
- **Overly broad inhibition:** suppresses independent issues in other regions or consumers. Match on `dependency_id` and `region`.
- **No fallback:** alerts missing metadata go somewhere unmonitored. Provide a fallback owner and catalog-quality alerts.
- **Misusing `continue`:** the first matching owner route blocks incident coordinator or consumer routes from evaluating, or enabling `continue` too broadly fans out one alert to unnecessary teams. Test route ordering and every path.
- **Trusting vendor status pages blindly:** public status may not reflect your specific region or integration. Cross-check with probes and consumer metrics.
- **Skipping resolved verification:** notifications fire on failure without communicating when the dependency recovers. Test the full alert lifecycle.

## 13. Operational checklist

- [ ] Every production dependency has a stable `dependency_id` and internal `owner_team`.
- [ ] Internal and external dependencies are clearly classified.
- [ ] Consumers, regions, criticality, escalation policies, and runbooks are declared.
- [ ] Alerts carry enough metadata to identify owner, consumer, and blast radius.
- [ ] Root alerts and symptom alerts are separated via `alert_family`.
- [ ] Critical alerts route to owners; multi-region incidents engage an incident coordinator.
- [ ] External dependencies route to internal integration teams with vendor contact procedures.
- [ ] Grouping retains dependency and region; inhibition applies only to matching dependency and region.
- [ ] Empty owners, unmatched routes, and failed receivers all have fallbacks.
- [ ] Owner, consumer, vendor, multi-region, grouping, inhibition, and resolved paths are tested.
- [ ] Dashboards track routing latency, acknowledgement, fallbacks, and route failures.
- [ ] Ownership catalog is reviewed periodically and after organizational changes.

Good routing delivers alerts to the people able to act while keeping consumers and incident commanders informed enough to protect users. When ownership is managed as controlled data, alerts carry stable metadata, and every route has a fallback and tests, internal or external dependency incidents can be handled seamlessly across teams and regions.
