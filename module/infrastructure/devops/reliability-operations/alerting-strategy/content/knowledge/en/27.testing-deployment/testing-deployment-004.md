# Testing the Routing Matrix and Automatic Escalation

In DEVOPS_ALERTING_STRATEGY, an alert only creates value when it reaches the right team, the right on-call responder, and at the right time. When a system spans multiple services, environments, severities, and on-call schedules, routing through a single default receiver or a few ad-hoc conditions can easily misroute alerts, miss the owning team, or unnecessarily page multiple teams at once.

A routing matrix defines how a normalized alert is forwarded to a receiving team and channel based on impact scope, severity, service, environment, and ownership. Automatic escalation defines what happens when the recipient fails to acknowledge within a deadline—such as paging a backup responder or an incident commander. The two mechanisms are related yet distinct: routing chooses the initial destination; escalation coordinates next steps when response falls short.

This lesson guides designing the matrix, defining precedence order, building fallbacks, configuring routes in Alertmanager/Grafana Alerting, integrating with an on-call platform, and testing both normal and exception cases prior to production rollout.

## 1. Distinguishing Routing, Notification, and Escalation

An alerting workflow typically consists of the following steps:

1. A rule evaluates signals and creates an alert instance.
2. Labels and annotations are normalized to identify the service, environment, severity, and owning team.
3. The routing policy selects the first receiver or contact point.
4. A notification is sent via a channel such as paging, chat, email, or a ticket.
5. An on-call responder acknowledges, or the system confirms delivery according to channel capabilities.
6. If no acknowledgement occurs within the deadline, the escalation policy routes to the next person or team.
7. Once the source confirms the condition has cleared, the alert transitions to resolved; the incident closes only when completion criteria are met.

| Concept | Question Answered | Example |
|---|---|---|
| Routing | Who receives this alert first? | Critical production checkout alert goes to Commerce on-call. |
| Notification | Which channel is used? | Paging for critical, chat/ticket for warning. |
| Acknowledgement | Has someone taken ownership? | On-call engineer acknowledges the incident and begins triage. |
| Escalation | If nobody responds, what is the next step? | After the deadline, page the backup responder, then the incident commander. |
| Resolution | Has the condition or incident ended? | Alert resolves and incident is confirmed complete. |

Do not treat an HTTP 2xx from a webhook or a "notification sent" status as a human acknowledgement. Successful delivery only proves the provider accepted the request per its contract. A separate acknowledgement signal from the on-call or incident management platform is required.

Alertmanager and Grafana Alerting can group, route, and dispatch notifications. They do not inherently provide full on-call schedules, human acknowledgements, and backup call chains across all setups. When acknowledgement-based or response-time-based escalation is needed, integrate with an appropriate on-call/incident platform or a dedicated automation with clear state and audit trails.

## 2. Normalizing Data Before Routing

A matrix is only reliable if every source uses the same meaning for labels. At minimum, normalize:

| Label | Purpose | Example Values |
|---|---|---|
| service | Affected service | checkout, identity, payments |
| team | Owning team | commerce, platform, security |
| environment | Environment | production, staging, development |
| severity | Required response level | critical, warning, info |
| region or cluster | Infrastructure scope | ap-southeast-1, prod-a |
| signal_type | Signal category | slo, availability, capacity, security |
| customer_impact | Identified user impact | broad, partial, none, unknown |

Not every alert requires every label. Use only dimensions meaningful for routing, grouping, or scoping. Values must come from controlled vocabularies; do not route based on free-form descriptions, request URLs, or arbitrary end-user-generated labels.

### 2.1. Separating Severity from Triage Priority

Severity describes the nature or seriousness of a condition. Priority describes the order of work the on-call team handles in a given context. A critical alert from a test environment does not necessarily page like production critical; conversely, a minor fault in a shared service may impact multiple products.

| Standard Severity | Operational Meaning | Default Action |
|---|---|---|
| critical | SLO is severely breached, service is unavailable, or broad user impact exists | Page production on-call; trigger escalation if unacknowledged. |
| warning | Degrading trend or risk to handle during shift, not yet requiring urgent response | Chat/ticket by ownership; page when additional impact conditions are met. |
| info | Operational information or state change | Dashboard, digest, or historical log. |

Severity must derive from user impact, SLO/error budget, scope, rate of degradation, and recoverability. Do not escalate every technical error into critical.

### 2.2. Rules for Determining the Owning Team

Prefer a managed service catalog or registry to map services to teams. Do not infer teams from Pod names, repository names, or free-form strings without explicit rules. For shared services, identify the platform operations team and relevant product teams; an alert may need a primary owner plus a collaborator, but there should be only one single coordinating point of ownership.

If team, service, or environment is missing, route the alert to an accountable fallback triage group and emit a metadata-quality signal. Never silently drop alerts or pick a team by guessing.

## 3. Designing the Routing Matrix

The matrix should specify key dimensions, initial receiver, delivery channel, acknowledgement deadline, and escalation target. The example below is a starting template; tailor it to internal team catalogs, on-call schedules, and SLOs.

| Environment | Severity / Condition | Initial Receiving Team | Channel | If Unacknowledged |
|---|---|---|---|---|
| Production | Critical, user impact or high SLO burn | Service-owning team | Page/on-call | Backup on-call, then incident commander |
| Production | Critical, shared infrastructure | Platform/SRE team | Page/on-call | Platform secondary, then incident commander |
| Production | Warning | Service-owning team | Chat or ticket | Remind per shift SLA; escalate if risk threshold breached |
| Staging | Critical or rollout fault that must block release | Service/release-owning team | Release chat/ticket | Release owner if inside a deployment window |
| Development | Warning/info | Development team or dashboard | Digest/chat | Do not page except under approved circumstances |
| Any | Missing metadata or unmatched route | Central triage group | Ticket and monitoring channel | Triage coordinator; alert on mapping error |

The matrix needs one primary receiver for each important combination. If multiple groups receive the alert, state their roles clearly: primary owner, supporting team, or informational copy only. Avoid creating duplicate paging paths that make two teams each assume the other is handling it.

### 3.1. Defining Precedence When Multiple Conditions Match

An alert may simultaneously match environment=production, severity=critical, team=commerce, and signal_type=slo. Rules must answer:

- Does a specific service/team route take precedence over a generic severity route?
- Should shared infrastructure alerts go to Platform first or the service team first?
- Should an alert go to multiple receivers or only the most specific one?
- When a label is missing, which fallback applies?
- Does sending a copy to a collaborator trigger an independent escalation?

Prefer specific routes over general routes. Avoid overlapping branches without explicitly specifying whether evaluation continues to subsequent branches. In Alertmanager, child route ordering and the `continue` attribute affect whether an alert can match multiple routes; in Grafana Notification Policies, verify policy tree semantics and continue-matching options in the version in use. Do not assume both products share identical syntax and behavior.

## 4. Example Routes in Alertmanager

The example below illustrates a route tree by environment, severity, and team:

~~~yaml
route:
  receiver: triage-default
  group_by:
    - alertname
    - environment
    - cluster
    - service
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - environment="production"
        - severity="critical"
        - team="commerce"
      receiver: commerce-primary-page
      group_wait: 10s
      repeat_interval: 30m

    - matchers:
        - environment="production"
        - severity="critical"
        - team="platform"
      receiver: platform-primary-page
      group_wait: 10s
      repeat_interval: 30m

    - matchers:
        - environment="production"
        - severity="warning"
      receiver: production-warning

    - matchers:
        - environment=~"staging|development"
      receiver: nonproduction-notifications
~~~

Receiver names are illustrative placeholders that must be declared under `receivers` in an actual config. The root route `triage-default` acts as a fallback for alerts matching no child branch. Verify child branches, ordering, matchers, and `continue` behavior on the Alertmanager version deployed. This example picks one specific receiver per branch; if copies to multiple destinations are needed, design intentionally and verify deduplication.

Alertmanager performs routing and notification grouping. `group_wait`, `group_interval`, and `repeat_interval` control notification cadence; they are not on-call acknowledgement timers and do not automatically page backups when there is no response.

## 5. Configuring Notification Policies in Grafana Alerting

In Grafana Alerting, a contact point defines the notification destination; a Notification Policy selects a contact point based on labels and the policy tree. The structure should mirror the ownership matrix:

| Policy Branch | Illustrative Matcher | Contact Point |
|---|---|---|
| Commerce production critical | environment=production, severity=critical, team=commerce | Commerce on-call integration |
| Platform production critical | environment=production, severity=critical, team=platform | Platform on-call integration |
| Production warning | environment=production, severity=warning | Production warning channel |
| Non-production | environment=staging or development | Engineering notifications |
| Fallback | No specific branch matched | Central triage contact point |

Create contact points per team or shared receiving channel rather than one contact point per alert rule. This lets you change receiving channels without editing individual rules. Use labels consistent with the service catalog and configure a monitored default/fallback route.

Grafana Alerting provides grouping, mute timings, and notification policies depending on configuration. These features govern where and when notifications are sent. To escalate based on human acknowledgement, integrate contact points with an on-call/incident platform supporting escalation or use a dedicated workflow with state, timeouts, retries, and auditing. Check the capabilities of your specific Grafana Cloud workspace and integration; do not assume escalation works simply because a contact point delivers webhooks successfully.

## 6. Designing an Automatic Escalation Chain

An escalation policy must clearly state triggers, deadlines, next recipients, and termination conditions. Example:

| Time from Initial Page | Condition | Action |
|---|---|---|
| T+0 | Critical alert is routed | Page primary on-call |
| T+5 minutes | No valid acknowledgement | Page secondary on-call |
| T+10 minutes | Still unacknowledged | Notify incident commander or engineering manager per policy |
| T+15 minutes | No owner has taken responsibility | Trigger major incident process and backup channel |
| After acknowledgement | Someone takes ownership | Stop unacknowledged escalation; continue monitoring state and handling SLA |
| When resolved and verified | Recovery criteria met | Close escalation, save timeline and outcome |

These timestamps are examples only. Define them based on severity, impact level, response SLAs, on-call schedules, and real contactability. Broad-impact critical incidents may need shorter wait times; warnings typically do not need the same paging chain.

### 6.1. Defining a Valid Acknowledgement

An acknowledgement must tie to a specific incident or alert group, the responder, and a timestamp. Clicking a link, an HTTP 200 from a chat bot, or a notification delivery receipt is not an acknowledgement if no responder has taken responsibility. The system must distinguish:

- **Delivered:** the receiving channel confirmed receipt of the notification.
- **Acknowledged:** an on-call responder has taken ownership.
- **In progress:** investigation or mitigation has begun.
- **Resolved:** the source condition has recovered.
- **Closed:** the incident is closed according to procedure.

If an alert is sent to multiple people, one person's acknowledgement may stop paging the primary group, but the system must record who acknowledged and ensure coordinators see the state. Do not let an acknowledgement accidentally delete the incident or make related alerts disappear.

### 6.2. Retries and Escalation Are Not the Same Thing

Retries resend a notification when an endpoint fails to receive or returns an error per the delivery contract. Escalation transfers responsibility to another person or team when there is no adequate response. A webhook can return 2xx yet nobody acknowledges; conversely, a delivery attempt can time out even though the responder received the page. Use separate delivery receipt and acknowledgement events, combined with idempotency to avoid creating new incidents on retries.

### 6.3. Preventing Infinite Escalation

- Cap the number of tiers and repeat cycles; specify a final destination such as the incident commander or major incident channel.
- Do not keep paging both primary and secondary on short infinite loops.
- Handle empty on-call schedules, invalid phone numbers/channels, or paging provider failures.
- If the escalation service is down, use an independent backup channel and alert the platform operations team.
- Retain a history of every escalation step, reason, recipient, and result.

## 7. On-Call Schedules, Business Hours, and Handoffs

The matrix must define when routing depends on business hours:

- Production critical alerts usually require continuous primary on-call coverage, including weekends and holidays.
- Warnings can route to the team during business hours and fall back to tickets/digests outside hours.
- Staging or release alerts can route to the release owner during a deployment window; outside that window, fall back to the owning team.
- Maintenance windows only mute approved scopes and durations; do not use mutes to ignore independent SLO alerts.

On-call schedules must have explicit timezones, holiday rules, shift swaps, and overrides. Test shift-handoff boundaries to ensure open alerts do not lose an accountable owner. If the on-call person changes mid-escalation, the system must follow a defined policy: keep the current incident owner, transfer to the incoming responder, or re-notify the new shift.

Do not infer the current on-call responder from chat room names. A contact point may post to a shared channel; the on-call system itself must resolve the responder from synced schedules.

## 8. Fallbacks, Metadata Errors, and Failures of the Routing System Itself

A sound matrix defines behavior when data is incomplete or routing components fail.

| Case | Desired Behavior |
|---|---|
| Missing team | Route to central triage; generate missing-metadata alert. |
| Service not yet in catalog | Route to service onboarding/triage group; do not guess the team. |
| Invalid severity | Apply an approved safe default and log a mapping error; do not auto-promote everything to page. |
| No specific route matches | Use a monitored default receiver. |
| Contact point fails | Retry with limits, report delivery failure, and use backup channel if configured. |
| On-call provider unresponsive | Escalate via backup path and alert the platform team. |
| Two routes match | Apply tested ordering/continue behavior; avoid unintended duplicate pages. |
| On-call schedule empty or expired | Route to duty manager/central triage and alert on schedule configuration. |

The routing system itself must be monitored independently. Track alerts without owners, alerts hitting fallback, route mismatches, notification failures, escalation timeouts, and time from firing to acknowledgement. If all alerts go through a single contact point, ensure you can detect when that contact point or gateway stops working.

## 9. Testing the Routing Matrix

Do not test branches only in isolation. Test label combinations, route ordering, fallbacks, and edge cases.

### 9.1. Basic Test Case Suite

| Test Case | Input | Expected Result |
|---|---|---|
| T01 | production + critical + commerce | Commerce primary on-call receives page. |
| T02 | production + critical + platform | Platform primary on-call receives page. |
| T03 | production + warning + commerce | Commerce warning channel/ticket; no default page. |
| T04 | staging + critical + commerce | Staging/release owner channel; does not route to production page. |
| T05 | development + info | Digest or dashboard. |
| T06 | production + critical but missing team | Central triage receives and missing metadata is detected. |
| T07 | team absent from catalog | Monitored fallback; alert is not dropped. |
| T08 | Two overlapping matchers | Receiver and continue-matching behavior match design. |
| T09 | Alert group containing multiple services | Grouping does not lose ownership or misroute the entire group. |
| T10 | Primary contact point fails | Retry/fallback activates and delivery failure event is recorded. |
| T11 | Primary does not acknowledge | Secondary receives escalation on deadline. |
| T12 | Primary acknowledges before timeout | Secondary is not paged for non-acknowledgement. |
| T13 | Acknowledge after escalation started | Subsequent tiers stop per policy while preserving audit timeline. |
| T14 | Alert resolves before timeout | Does not escalate a recovered incident; sends resolved to right target. |
| T15 | New firing after resolved | New incident/generation is routed and paged normally. |
| T16 | Shift handoff while incident is open | Handled by an owner without losing state or creating unnecessary duplicate pages. |
| T17 | Notification delivery succeeds without acknowledgement | Escalation still proceeds after timeout. |
| T18 | On-call provider unavailable | Backup channel activates and pipeline error is reported. |

### 9.2. Configuration Testing and Realistic Simulation

- For Alertmanager, use a version-compatible config checker such as `amtool check-config` and a route tester like `amtool config routes test` if supported by your version. Verify flags and matcher syntax using your installation's help output.
- For Grafana Alerting, create test rules/policies in staging or a test folder; send sample alerts with representative labels and inspect notification logs, contact points, and destinations.
- For the on-call platform, simulate primary non-response, boundary-time acknowledgements, empty schedules, shift handoffs, and provider timeouts.
- Test firing and resolved payloads, duplicate webhooks, retries, out-of-order delivery, and multi-instance alert groups.
- Use mock receivers or test channels to verify delivery paths before paging real phone numbers.
- Record expected receiver, actual receiver, send timestamp, delivery receipt, acknowledgement, and escalation events for each test case.

Do not treat valid syntax as proof that the matrix is right. Verify both actual routing and what the human recipient receives.

## 10. Testing Automatic Escalation

An escalation test should have a clear test clock and sequence of events:

1. Create a critical alert with a fixed fingerprint and confirm it routes to primary.
2. Leave primary unacknowledged; confirm secondary is paged at the exact timeout.
3. Send an acknowledgement from primary in a separate test; confirm escalation stops.
4. Test acknowledging after secondary has been paged; confirm policy handles it properly and the timeline preserves both events.
5. Resolve the alert before timeout; confirm no unnecessary escalation is created.
6. Trigger a new firing generation after resolution; confirm the new incident is not closed by old state.
7. Make the contact point fail or respond slowly; confirm delivery retries and non-acknowledgement escalation are distinguished.
8. Disable the test on-call endpoint; confirm fallback and pipeline alerting trigger.
9. Test schedule shift handoff while an incident remains open.
10. Verify audit records contain recipient, timestamp, outcome, and reason for every escalation step.

Use shorter timeouts in tests than in production if needed, while preserving state logic. Never send test notifications to real on-call responders or trigger pages outside an approved exercise schedule.

## 11. Operational Example: Checkout SLO Alert

A rule detects high error-budget burn for checkout in production. The alert has labels `service=checkout`, `team=commerce`, `environment=production`, `severity=critical`, `cluster=prod-a`. The notification policy routes to Commerce on-call. The paging system confirms delivery, yet after five minutes no responder has acknowledged.

The escalation policy pages secondary on-call. That responder acknowledges and takes ownership; an incident commander is added if impact continues exceeding thresholds or remediation time exceeds target. Dashboards display SLO burn, request error rate, latency, and dependencies. When the SLO returns to target, a resolved alert is sent to the same incident; the coordinator verifies recovery and closes the incident.

If primary had acknowledged at minute three, secondary is not paged simply because a delivery receipt arrived late. If the alert resolved at minute two, unstarted escalation is canceled per policy; history still records that the alert fired and recovered. If a new outage occurs afterward, the new generation is handled as a new incident.

## 12. Monitoring Routing and Escalation Quality

Measure metrics by severity, team, environment, and source:

| Metric | Meaning |
|---|---|
| Correct routing rate | Percentage of alerts reaching the right primary owner per the matrix. |
| Unrouted / fallback rate | Percentage of alerts missing metadata or matching no route. |
| Notification delivery success | Percentage of notifications confirmed accepted by the receiving channel. |
| Time to acknowledge | Time from initial page to valid acknowledgement. |
| Escalation rate | Percentage of incidents requiring escalation to the next tier. |
| Escalation timeout accuracy | Percentage of escalations occurring at the right timeout to the right person. |
| Duplicate page rate | Percentage of duplicate pages generating no new action. |
| Unowned incident duration | Time an incident remains without an accountable owner. |
| Route mismatch count | Number of cases where actual receiver differs from expected receiver. |

Analyze escalation rates by shift, service, and severity. High rates may stem from overly short timeouts, wrong schedules, notifications going to the wrong channel, or recipients lacking permissions to act. Do not optimize merely by lengthening timeouts; identify why acknowledgements are slow first.

## 13. Pre-Production Checklist for Routing and Escalation

- [ ] Sources have normalized service, team, environment, and severity.
- [ ] Service catalog lists primary and backup owners for critical services.
- [ ] Matrix specifies the initial receiver for key severity/environment/team combinations.
- [ ] Default route and fallback triage exist for missing metadata or unmatched routes.
- [ ] Matcher ordering, continue-matching behavior, and grouping are tested.
- [ ] Contact points and notification policies reflect actual teams and receiving channels.
- [ ] An on-call platform or dedicated workflow tracks acknowledgements and escalations.
- [ ] Delivery receipts are distinguished from human acknowledgements.
- [ ] Timeouts, tier counts, schedules, holidays, and final escalation targets are defined.
- [ ] Resolved, duplicate, retry, and re-firing events do not wrongly close or reopen incidents.
- [ ] Backup channels exist when contact points or the on-call provider fail.
- [ ] Matrix tests have been run comparing expected receivers against actual receivers.
- [ ] Dashboards exist for fallbacks, route mismatches, delivery, acknowledgements, and escalations.
- [ ] Audit trails and runbooks exist to investigate misrouting or escalation failures.

A solid routing matrix gets alerts to the right accountable owner from the start. Automatic escalation only works when built on meaningful acknowledgements, verified timeouts and schedules, reliable fallback paths, and complete audit history. Testing both route combinations and response chains gives operations teams confidence that critical alerts will never slip through the cracks across tools and on-call groups.
