# Alert Routing, Escalation, and Alert Noise Reduction

> **Chapter:** System Observability  
> **Module:** CLOUD_PROVIDERS_ALIBABA – building, operating, and optimizing applications on Alibaba Cloud with ECS, VPC, OSS, databases, containers, serverless, and event services.  
> **Focus:** Designing the flow from monitoring signals to the right responders, escalation paths when alerts go unacknowledged, and eliminating duplicate, repetitive, or non-actionable notifications while preserving critical alerts.
>
> Thresholds, recipients, sample services, and durations in this lesson are **illustrative examples for practice**; adapt them to your actual SLOs, risk profile, on-call schedules, regions, and Alibaba Cloud account capabilities.

An observability system can collect thousands of metrics and logs every second and still fail to catch incidents in time if alerts route to the wrong team, repeat incessantly, or land in an unmonitored mailbox. The goal is not generating lots of alerts, but **delivering accurate signals to the right responder in time and driving clear action**.

For applications on Alibaba Cloud, signals can originate from ECS/ACK, Application Load Balancer (ALB), RDS, OSS, Simple Log Service (SLS), Application Real-Time Monitoring Service (ARMS), or CloudMonitor. They have distinct event schemas and configuration models. Notification architecture should standardize incident identity, ownership rules, and priority first, before selecting delivery channels such as SMS, phone calls, email, chat bots, or webhooks.

## 1. Learning Objectives and Scenario

After this lesson, learners will be able to:

1. Explain the differences between **alert rule**, **alert event**, **grouped issue/incident**, **notification**, and **response action**.
2. Design alert labels sufficient to route by environment, service, owning team, and impact level.
3. Build notification policies and on-call escalation by priority, shift schedule, ACK timeout, and recovery state.
4. Use grouping, deduplication, silences, suppression/inhibition, hysteresis, and composite/SLO alerts to reduce noise.
5. Map the design onto Cloud Monitor 2.0, SLS Alert Management, CloudMonitor 1.0, and ARMS without confusing each product's policy semantics.
6. Test end-to-end from simulated alert through handoff and incident closure; measure effectiveness via MTTD, MTTA, precision, and notifications per incident.

**Sample scenario:** Service `orders-api` runs on ACK behind ALB, using ApsaraDB RDS and OSS. During peak traffic, `orders-api`'s connection pool exhausts because RDS responds slowly. The system may simultaneously emit 200 events: Pod CPU, DB timeouts, HTTP 5xx, ALB unhealthy backends, elevated request latency, and Pod restarts. Sending an SMS per event to every team overwhelms responders and obscures the root incident. A good design produces **one assigned primary incident**, groups related symptoms for diagnosis, and enforces an escalation path if the owner fails to acknowledge.

## 2. Distinguishing Layers of an Alerting System

| Concept | Role | Example |
| --- | --- | --- |
| Telemetry | Raw metrics, logs, traces, and system events | `http_5xx_rate`, DB timeout error, ECS instance restart |
| Alert rule | Rule defining a meaningful abnormal condition | Error rate exceeds threshold over a sufficiently long window |
| Alert event | A firing/recovery state transition or an event emitted by a monitoring source | `orders-api-high-error-rate` starts firing |
| Grouped issue/incident | Operational unit aggregating related events with a lifecycle | `INC-20261129-042` – checkout degraded |
| Notification | Message delivered to a target person, group, or system | Phone call to on-call SRE, DingTalk to orders team |
| Acknowledgement (ACK) | Responder confirms receipt and ownership | SRE claims issue at 13:08 |
| Escalation | Transfers or copies alerts to the next tier on timeout/state conditions | After 5 minutes with no ACK, call secondary |
| Resolution/recovery | Technical signal recovered and incident closure workflow | 5xx drops below threshold; smoke test passes |

**ACK does not equal recovery.** A responder may acknowledge within 2 minutes yet take 30 minutes to remediate. Measure time-to-acknowledge and time-to-recovery separately. Depending on the tool, escalation triggers on *unacknowledged*, *unresolved*, or both; check configuration semantics and test real state transitions.

### 2.1. Processing Flow Architecture

~~~mermaid
flowchart TD
    A["CloudMonitor / ARMS / SLS / ECS / ACK / ALB / RDS"] --> B["Alert rules / Event sources"]
    B --> C["Normalize: severity, service, env, owner"]
    C --> D["Scoped, time-bounded silence"]
    D --> E["Dedup + grouping + correlation"]
    E --> F["Routing policy"]
    F --> G["Primary on-call / owning team"]
    G --> H{"ACKed on time?"}
    H -- "No" --> I["Escalate: backup → incident commander"]
    H -- "Yes" --> J["Investigate + runbook"]
    I --> J
    J --> K["Recovery signal + verification"]
    K --> L["Resolve, postmortem, tune alerts"]
~~~

This is a **logical flow** and does not imply every product executes steps in one rigid sequence. For instance, Cloud Monitor 2.0 evaluates **silence policies before notification policies**; SLS Alert Management uses alert policies for noise reduction and action policies for delivery. When implementing, consult your exact console version and verify ordering with test events.

### 2.2. Valuable Alerts Must Answer Four Questions

Before creating a new alert rule, clarify:

- **Who owns it?** Which team has permission to inspect and fix the system; are primary and backup on-call clear?
- **What is the impact?** Which users, SLOs, or critical resources are degraded, and to what extent?
- **What do responders do on receipt?** Which dashboard to open, which log query to run, what first action to take, and when to coordinate?
- **How urgent is it?** If it waits until the next business morning, will damage exceed acceptable limits?

A rising metric with no concrete action belongs on a dashboard or in a ticket rather than waking someone up at night.

## 3. Standardizing Severity, Priority, and Routing Metadata

### 3.1. Severity and Priority Are Distinct Concepts

**Severity** describes the technical/user impact of an event; **priority** governs response speed and channels. Not every `Critical` metric alert is a P0 incident. A 95% CPU alert in staging does not carry the same urgency as total failure of production payments.

| Internal priority | Example impact | First channel | Illustrative ACK target | Tracking |
| --- | --- | --- | --- | --- |
| **P0 – Emergency** | Complete loss of checkout path, active data loss, severe data breach | Phone call/emergency line and war room | 5 minutes | Engage incident commander; frequent updates |
| **P1 – High** | Widespread production SLO breach; most customers cannot place orders | Call primary on-call + team channel | 10 minutes | Scheduled secondary/escalation |
| **P2 – Medium** | Localized performance dip; one replica failing with spare capacity | Team channel, ticket; call if impact grows | 30 minutes during duty hours | Investigate per runbook |
| **P3 – Low** | Storage filling up in several days; warning without immediate impact | Ticket or business-hours digest | Per work SLA | Track trend and schedule maintenance |

This table is a **team-proposed convention**, not a default CloudMonitor mapping. Alibaba Cloud products emit labels such as `Critical`, `Error`, `Warning`, and `Normal`; organizations should define consistent translation rules to P0–P3 across Cloud Monitor, ARMS, SLS, and incident systems.

Never allow every rule to mark itself P0 unchecked: if everything wakes the whole organization, true P0 emergencies get ignored.

### 3.2. Minimum Label Set

A standardized event contract should include:

~~~json
{
  "event_id": "evt-orders-20261129-00042",
  "event_status": "firing",
  "alert_name": "OrdersHigh5xxRate",
  "severity": "critical",
  "priority": "P1",
  "service": "orders-api",
  "owner_team": "payments-platform",
  "environment": "production",
  "region": "ap-southeast-1",
  "resource_type": "ack",
  "cluster": "orders-prod",
  "namespace": "orders",
  "source": "arms-prometheus",
  "started_at": "2026-11-29T06:08:00Z",
  "summary": "5xx rate exceeded the agreed SLO threshold",
  "dashboard_url": "https://monitoring.example.invalid/orders",
  "runbook_url": "https://runbooks.example.invalid/orders-5xx",
  "correlation_key": "production/orders-api/availability"
}
~~~

This is an **illustrative logical schema** for design purposes, **not an official payload** for direct import into Alibaba Cloud APIs. `example.invalid` domains are non-functional placeholders.

Follow these field rules:

1. Keep `service`, `environment`, `region`, `owner_team`, and `priority` stable for routing.
2. Use `event_id` for auditing individual events; use `correlation_key` to link events sharing symptoms or expected root cause.
3. Never use request IDs, per-Pod IPs, or customer IDs as primary grouping keys across alerts, or groups will explode.
4. Standardize spellings like `prod`/`production`, region IDs, and team IDs against a shared catalog.
5. For services missing an owner, route to a **catch-all SRE** queue and file a task to assign ownership; never drop unowned events silently.
6. Avoid embedding API keys, access tokens, user PII, order payloads, or webhook secrets in messages.

## 4. Alert Routing: Right Person, Right Channel, Right Time

**Alert routing** maps incident attributes to recipients, delivery channels, and effective schedules. Good designs route primarily to the **service-owning team** by impact, rather than dumping every event into one shared channel.

### 4.1. Routing Matrix

| Condition | Primary owner | Channels and hours | Backup |
| --- | --- | --- | --- |
| `production` + `orders-api` + P0/P1 | Orders primary on-call | Phone/SMS per region support, 24/7 on-call channel | Secondary + SRE incident commander |
| `production` + RDS failure + P1 | Database on-call | Call/message per duty hours | SRE and affected service owners |
| `production` + ALB/ACK availability P1 | Platform SRE | Call on-call, infra incident channel | Platform lead |
| `staging` + any P2/P3 | Deploying team | Business-hours chat/ticket | Daily digest |
| Production capacity 7 days remaining + P3 | Capacity owner | Ticket or email | Never wake overnight |
| Event missing `owner_team` | Central SRE | Catch-all + ownership-assignment ticket | Post-release review |

An incident may require two teams to collaborate, yet one **coordinator holds final accountability**. Separate technical owners from coordinators. When an RDS fault causes `orders-api` 5xxs, database engineers fix DB health, orders owners protect user experience and shed load, and SRE coordinates recovery.

### 4.2. Tool-Agnostic Policy Template

The configuration below is an **intent specification** to translate into Cloud Monitor 2.0 or SLS forms/APIs, not an Alibaba Cloud YAML schema:

~~~yaml
policy_id: prod-alert-routing-v3
subscribe:
  environment: production

group_by:
  - service
  - environment
  - priority
  - alert_name

routes:
  - match: { priority: P0 }
    target: sre-incident-commander
    channels: [phone, sms, chat]
    effective: "24x7"
  - match: { owner_team: payments-platform, priority: P1 }
    target: orders-primary-oncall
    channels: [phone, chat]
    effective: "24x7"
  - match: { owner_team: database, priority: P1 }
    target: database-primary-oncall
    channels: [phone, chat]
    effective: "24x7"
  - match: { priority: P2 }
    target: service-owner-oncall
    channels: [chat, ticket]
    effective: "business-hours"
  - match: {}
    target: central-sre
    channels: [chat, ticket]
    effective: "24x7"

lifecycle:
  recovery_notification: true
  repeat_unresolved_every: 30m
  escalation_policy: prod-p0-p1-escalation
~~~

This example routes P0 directly to the incident commander; in practice, P0 can notify primary and commander together per rehearsed procedures. If an engine **evaluates multiple matching rules**, test duplicate prevention. If an engine **stops at the first match**, verify coverage and keep a catch-all at the end. Never assume pseudo-YAML semantics match every product verbatim.

### 4.3. Configuration Workflow on Cloud Monitor 2.0

In the Cloud Monitor 2.0 interface documented in 2026:

1. Open the target **workspace**, go to **Alert Center → Notification Management → Notification Objects**; create contacts/contact groups, on-call schedules, and delivery targets. Verify real contact details, backups, and timezones.
2. Go to **Notification Policies → Create Notification Policy**. Name policies by purpose, e.g., `prod-orders-p0p1`, rather than creating one policy per metric.
3. Configure **Event Subscription**: match `environment=production`, service/team, and priority/severity per source-supported labels. When a source lacks desired labels, normalize at the rule or integration first.
4. Configure **Grouping and Deduplication**, selecting fields that merge related events without mixing independent incidents; then configure **Routing Rules** by team/schedule/window and **Notification Templates**.
5. Configure **Repeat, Escalation and Recovery**: enable recovery notices for key incidents, bound repeat intervals, and attach an escalation policy.
6. If automation is needed, configure **Action Integration** (webhooks, Function Compute, HTTP callbacks, or ITSM), restricting permissions and testing against infinite loops.
7. Bind the policy from **alert rule configurations** and emit a test event to verify recipients, channels, and states; watch delivery paths carefully whenever editing shared policies.

**Two easy-to-miss behaviors:**

- Cloud Monitor 2.0 **does not automatically sync or migrate ARMS notification policies**. Existing ARMS policies must be reviewed and reconfigured when moving sources to Cloud Monitor 2.0.
- Multi-route matching behavior in Cloud Monitor 2.0 must be verified against your active UI/version. Write explicit match conditions with a catch-all, then send a test event matching multiple rules to confirm there are neither duplicates nor dropped notifications.

### 4.4. Where Do CloudMonitor 1.0, SLS, and ARMS Fit?

- **CloudMonitor 1.0:** offers **Alert Contacts/Groups**, direct rules, and **Event Subscription** to filter system/metric events, merge/denoise, escalate, and deliver via contact groups or integrations. Legacy menus often live under `Event Center → Event Subscription`; behavior can differ from Cloud Monitor 2.0.
- **SLS Alerting:** alert monitoring rules emit events; **Alert Policies** apply fingerprinting/dedup, grouping, and silences; **Action Policies** route to users, user groups, or on-duty groups across channels with optional escalation. SLS also provides notification templates and calendars.
- **ARMS:** monitors APM/tracing/Prometheus alerts with its own notification policies in older flows. When consolidating into Cloud Monitor 2.0, verify source mappings and recreate policies in the target management plane.
- **EventBridge/Function Compute:** useful for automated remediation branches or external integration; these are event-processing hooks, not substitutes for ACK/escalation and incident lifecycle tools.

Document **which notification plane** each alert rule uses. If the same signal is configured to send directly from SLS, CloudMonitor 1.0, and also subscribed in Cloud Monitor 2.0, on-call teams can receive **three notifications for one fault**. Standardize on a single primary path and verify where deduplication/correlation actually runs.

## 5. Escalation: Ensuring Incidents Are Picked Up

Escalation is an **accountability workflow**, not merely sending a pricier message. Every tier must know who responds, within what deadline, and when coordination authority transfers.

### 5.1. Designing On-Call Schedules

An on-call rotation can include:

- **Primary:** first responder on schedule, responsible for ACK and triage.
- **Secondary:** backup responder for the shift, stepping in if primary misses or needs help.
- **Team lead / Incident commander:** coordinates P0/P1 incidents, prioritizes recovery, makes cross-team decisions, and drives status updates.
- **Service owner:** team owning app code and runbooks, paged in when domain expertise is required.
- **Communications owner:** updates customers and stakeholders at an agreed cadence.

Schedules must explicitly define timezones (e.g., `Asia/Ho_Chi_Minh`), handoff times, shift swaps, holidays, backup contacts, and working boundaries. Never embed personal phone numbers in source code or public templates; manage them via contact/on-call objects.

### 5.2. Example P1 Timeline

Suppose an `orders-api` P1 alert fires at **13:00**:

| Time | Condition | Action |
| --- | --- | --- |
| 13:00 | Incident created, firing | Notify primary on-call via primary channel with dashboard/runbook |
| 13:05 | Unacknowledged | Escalate to secondary; remind primary per policy |
| 13:10 | Still unacknowledged | Escalate to team lead or SRE commander |
| 13:15 | Still unclaimed | Emergency line and direct coordination protocol |
| Once ACKed | Owner assigned | Record assignee/incident ID; continue triage and periodic updates |
| On recovery signal | Telemetry restored | Verify smoke test/SLOs, send recovery notice, close incident per process |

**Timings are internal assumptions, not Alibaba Cloud defaults.** If severity turns out worse than expected, responders raise priority manually without waiting for timers. Even after ACK, if resolution stalls, teams still need progress updates and impact-based escalation rather than relying solely on "unacknowledged" timers.

### 5.3. Using Cloud Monitor 2.0 Escalation Policies

Per Cloud Monitor 2.0 docs, go to **Alert Center → Notification Management → Escalation Policies** to define stages. Each stage specifies the unacknowledged/unresolved timeout, target notification object, effective schedule, and repeat behavior. Reference that escalation policy inside your notification policy.

Recommendations:

1. Send a test event and **do not ACK** to verify stages 2 and 3 fire.
2. Retest and **ACK before deadline** to confirm ACK-based escalation stops as intended.
3. Trigger event **recovery** to verify repeats/escalation cease and recovery notices reach the right group.
4. Separate P0/P1 policies from P2/P3; never put tight minute-level repeats on business-hours tickets.
5. Maintain at least two independent channels or an out-of-band backup for P0s; never depend solely on one chat platform bot.

**Distinguish repeat vs. escalation:** Repeat re-notifies the current recipient periodically; escalation adds or transfers responsibility to the next tier. Both can coexist, provided counts and volumes are capped to avoid a secondary alert storm.

### 5.4. Notification Payload Template

A useful notification provides enough context to act without opening five pages just to understand what broke:

~~~text
[P1][PROD] orders-api: HTTP 5xx rate elevated
Started: 2026-11-29 13:00 +07
Impact: checkout error rate 4.2% / 10 min
Owner: payments-platform (primary on-call)
Source: Cloud Monitor / ARMS
Incident: INC-20261129-042
Dashboard: <authorized internal link>
Runbook: <authorized internal link>
First action: check ALB 5xx, application error logs, and RDS latency
ACK: open incident and claim ownership per procedure
~~~

Compact SMS/phone templates should contain **priority + service + impact summary + incident ID + controlled short link**, never raw logs or user data.

## 6. Layered Alert Noise Reduction

**Alert noise** includes duplicate messages, non-actionable alerts, oscillating (*flapping*) alerts, alerts from non-paged environments, and floods of downstream symptoms from one root outage. Each requires a different technique.

| Problem | Technique | Example | Risk if misapplied |
| --- | --- | --- | --- |
| Duplicate copies of the same event | **Deduplication** by fingerprint | Same rule + service + region firing every minute | Missing a key dimension merges independent incidents |
| Many related events | **Grouping/merging** | 20 Pod timeouts grouped under `orders-api` | Grouping too broadly mixes P0 with P3 |
| Alerts with a clear common cause | **Correlation/inhibition** | RDS outage triggers many app timeouts | Masks real app failures if root-cause link is wrong |
| Planned maintenance | Scoped, TTL-bound **silence** | One staging cluster under maintenance 01:00–02:00 | Silencing all of production hides urgent outages |
| Metric oscillating around threshold | **Hysteresis/debounce** | Brief 1-minute CPU spike drops back; require sustained window | Too long a window delays detection |
| Instantaneous metric with no impact | **Severity tuning / digest** | Seasonal OSS storage growth | Downgrading everything to P3 hides real failures |
| Same alert sent by multiple products | **Single notification path** | Both SLS rule and Cloud Monitor notify on same error | Single path failure creates a blind spot without delivery monitoring |
| Skewed metric from missing data | **No-data policy** | Agent/collector stops shipping metrics | Treating "no data" as healthy misses outages |

### 6.1. Deduplication and Fingerprinting

A fingerprint is a key representing a distinct alert, usually derived from rule identity and labels. Internal design example:

~~~text
fingerprint = hash(
    environment + service + region + alert_name + severity
)
~~~

This is a logical illustration; SLS builds fingerprints from its own attributes such as Alibaba Cloud account, Project, rule ID, and labels. Cloud Monitor 2.0 groups by fields such as `_cms_rule_id`, `resource.entity.entity_id`, `service_name`, and `cluster_name`. Aligning two sources requires explicit normalization and testing—never assume a sample hash matches built-in fingerprints.

Key-selection rules:

- Keep **environment**, **service**, and **alert identity** so staging and production never merge.
- Include **instance/pod ID** only when per-host distinction is needed; if a Deployment has 200 Pods failing together, keying by Pod spawns 200 alerts.
- Keep **severity/priority** distinct so a P0 cannot get buried inside a P3 group.
- Never include timestamps, request IDs, or volatile values in fingerprints.

Deduplication must not destroy raw data: raw events, counts, and timelines should remain accessible for investigation.

### 6.2. Grouping with Wait Windows

SLS Alert Management distinguishes these intervals:

- **Group wait / initial wait:** brief pause before the first notification to batch simultaneous events.
- **Change/group interval:** minimum delay before sending the next update when group members/states change.
- **Repeat interval:** reminder cadence while the group stays unresolved.

For example, `group_wait = 15s`, `group_interval = 5m`, `repeat_interval = 2h` for P2 alerts; use **shorter waits for P0** to preserve response speed. For urgent P0s, set `group_wait` to 0 or a few seconds if supported and aligned with your SLO.

SLS docs note that grouping also depends on action policies and timing settings; two similar-looking alerts tied to different action policies may not merge into the same group. Always inspect **actual delivered notifications** when tuning, not just the firing alert list.

### 6.3. Time-Bounded, Accountable Silences

Silences fit planned maintenance, load tests, or isolated resources. A silence record should state:

~~~yaml
# Internal specification, NOT a Cloud Monitor import format.
match:
  environment: staging
  service: orders-api
  cluster: orders-staging
start: "2026-11-30T01:00:00+07:00"
end: "2026-11-30T02:00:00+07:00"
reason: "Test runtime upgrade and traffic drain"
owner: "platform-oncall"
change_id: "CHG-20261130-15"
exceptions:
  - security-severity-critical
  - production-availability
~~~

**The `exceptions` section represents an internal policy goal**, not a guaranteed built-in field in Alibaba Cloud's silence UI. To preserve exceptions, narrow silence matchers so critical security/production alerts do not match, or route them through independent monitoring paths. In Cloud Monitor 2.0, **silences evaluate before notification policies**: matching events never enter notification delivery. That makes narrow scoping and automatic expiration essential.

Before enabling a silence: record owner, reason, start/end times, covered resources, out-of-band watch channels if needed, and automatic expiration. Avoid wildcard silences like `environment=*` for minor work. After maintenance, confirm notifications resume cleanly.

### 6.4. Inhibition and Root-Cause Outages

**Inhibition** suppresses downstream symptom alerts when a confirmed root-cause alert is firing—for instance, suppressing hundreds of "DB connection timeout" alerts when "RDS cluster unavailable" is already firing. Not every product provides Alertmanager-style inhibition; where unavailable, use routing/merging or external correlation while keeping raw events searchable.

Safe inhibition prerequisites:

1. Proven dependency mapping (service-to-database relationship).
2. Suppress only enumerated symptom types within matching region/environment.
3. Never suppress data loss, security breaches, or critical transaction endpoints unverified.
4. Once the root alert clears, any still-firing symptoms must resurface immediately.
5. Periodically re-verify dependency assumptions as architecture evolves.

### 6.5. Hysteresis, Debouncing, and SLO-Driven Thresholds

One Pod crossing 85% CPU for 15 seconds is rarely an incident; burning error budget rapidly across the service is.

Useful techniques:

- **Evaluation windows:** require sustained violation for 5 minutes before firing (system-dependent).
- **Hysteresis:** fire when CPU exceeds 90% for 5 minutes, recover only when it drops below 75% for 10 minutes, preventing flapping around 90%.
- **Dynamic/baseline thresholds:** for seasonal traffic, compare against reliable baselines while retaining hard guardrails for dangerous resource exhaustion.
- **Composite alerts:** page only when both 5xx spikes and meaningful traffic/user impact occur; treat standalone CPU alerts as diagnostic evidence.
- **Multi-window burn rates:** detect fast error-budget burn using paired short/long windows instead of transient spikes.

Hysteresis and composite rules are **rule-design concepts**; exact syntax support varies across Cloud Monitor 2.0, ARMS Prometheus, and SLS SQL alerts. Never assume every UI supports identical operators.

## 7. SLI/SLO-Aligned Alerts Keep Focus on Users

Suppose the order service defines an availability SLO of **99.9% of eligible requests succeeding over 30 days**, giving an error budget of **0.1% of eligible requests** in that window. Under uneven traffic, never rigidly convert a **request-based** rule into "43 minutes of downtime."

Let:

\[
r_\mathrm{error} =
\frac{\text{failed eligible requests}}{\text{total eligible requests}}
\]

\[
\text{burn rate} =
\frac{r_\mathrm{error}}{1-\mathrm{SLO}}
\]

With SLO = 99.9% and observed error rate = 2%, burn rate = 20. Over that interval, the service is burning error budget 20 times faster than its sustainable average.

Illustrative PromQL rule when ARMS Prometheus metrics/config match:

~~~promql
(
  sum(rate(http_requests_total{service="orders-api",env="production",status=~"5.."}[5m]))
  /
  clamp_min(sum(rate(http_requests_total{service="orders-api",env="production"}[5m])), 1e-9)
) > 0.0144
and
(
  sum(rate(http_requests_total{service="orders-api",env="production",status=~"5.."}[1h]))
  /
  clamp_min(sum(rate(http_requests_total{service="orders-api",env="production"}[1h])), 1e-9)
) > 0.0144
~~~

This is an **illustrative expression** and does not mean `http_requests_total` already exists or works verbatim in every UI. `service`/`env`/`status` labels must match your real schema; exclude malformed client errors, health checks, and non-SLO traffic. For a 99.9% SLO, `0.0144` corresponds to a **14.4** burn rate. Requiring both 5-minute and 1-hour windows suppresses brief spikes while slightly increasing detection lag; validate against historical logs.

Combine with a **minimum request volume** or sample guard so 1 failure out of 3 requests does not trigger a P0 page. Never reuse a single static 5xx threshold across wildly different traffic tiers; for low-traffic systems, synthetic checks and absolute error counts work better.

### 7.1. "No Data" Alerts Must Be an Explicit Decision

Missing metrics can mean three things: zero incoming traffic, dead agents, or broken telemetry transport. When data stops arriving:

- Cross-check ALB request counts and external synthetic checks outside the VPC.
- Add a dedicated rule monitoring heartbeats, collectors/exporters, or last-sample timestamps.
- Never equate "no data" with recovery, yet avoid paging every service team if a single shared collector fails.
- For low-traffic systems, define acceptable idle gaps and rely on independent signals where needed.

## 8. Sample Setup on Alibaba Cloud

### 8.1. Integration Diagram for the Orders System

~~~mermaid
flowchart LR
    subgraph App["Application domain"]
        O["ACK orders-api"]
        D["ApsaraDB RDS"]
        L["ALB"]
        S["OSS"]
    end
    O --> M["ARMS / Managed Prometheus"]
    D --> C["CloudMonitor metrics/events"]
    L --> C
    S --> C
    O --> G["Simple Log Service logs"]
    M --> A["Alert Center / selected policy"]
    C --> A
    G --> B["SLS alert rules"]
    B --> A
    A --> N["Contacts / on-call / escalation"]
    N --> P["Responders / incident management"]
~~~

This diagram shows a deployable architecture and **does not imply** merging ARMS, SLS, and CloudMonitor events into one platform performs full automatic deduplication. Configure sources, notification policies, and verify whether any direct legacy channels remain active.

### 8.2. Building a Cloud Monitor 2.0 Notification Policy

Illustrative setup steps for `orders-api`:

1. **Assign ownership:** standardize service name, environment, region/namespace, and alert level at sources; assign team `payments-platform`.
2. **Create notification objects:** configure contacts, contact groups, and on-call schedules. Verify channel support by region/account and active hours; test phone/chat delivery.
3. **Create escalation policies:** define primary, secondary, and commander tiers with ACK timeouts and schedules for P0/P1.
4. **Create notification policy:** under `Alert Center → Notification Management → Notification Policies`, filter `orders-api` and production; group by `service_name + alert_name + severity` (or matching available fields); configure routing by owner/priority and add a catch-all.
5. **Enable recovery:** when sources emit recovery states, prefer real recovery events. Timed auto-recovery makes sense only for sources that do not emit resolution events, such as one-shot webhooks.
6. **Bind policy:** attach the notification policy in alert rules and validate via test events or controlled fault injection in staging.
7. **Review after 1–2 weeks:** measure alerts/incident, ACK rate, and false positives; tune grouping, thresholds, and schedules from real data.

**Change management note:** multiple rules can share one notification policy. Editing a shared policy affects all bound rules simultaneously. Track configuration history, record change IDs, and test before broad rollouts.

### 8.3. Using SLS Alert Management

In SLS, the standard path is:

1. Create or verify an alert monitoring rule over log queries or metrics.
2. Select an **Alert Policy** defining route-and-merge rules, grouping baselines, dedup/silences, and `group wait`, `group interval`, and `repeat interval`.
3. Create an **Action Policy** under `Project → Alerts → Alert Center → Notification Management → Action Policy` to conditionally route notifications to users, user groups, or on-duty groups over permitted channels.
4. Configure notification templates and calendars/on-duty schedules; check channel quotas and regional restrictions.
5. Trigger repeated alerts with the same fingerprint and alerts with different fingerprints on the same service to verify **dedup** vs. **grouping**.
6. Inspect notification delivery error logs if an event fires without reaching recipients.

Logical example: over 5 minutes, `orders-api` logs 80 `db_timeout` entries across three Pods. The SLS alert rule fires once count exceeds threshold. The Alert Policy groups by `environment + service + rule`, and the Action Policy notifies `orders` owners without sending 80 SMS messages. If RDS is also firing alerts, your orchestration layer can link both into one incident through explicit correlation design.

### 8.4. Receiving Alerts from CloudMonitor 1.0

In environments still running CloudMonitor 1.0, configure `Event Center → Event Subscription` to capture **system events** and **threshold-triggered metric events**, enabling merge/noise reduction and notification/escalation. API-level resource configuration changes fall outside this subscription scope; to detect Security Group or IAM/RAM policy edits, use an audit/event source like **ActionTrail** with dedicated rules.

When migrating to Cloud Monitor 2.0, inventory existing rules, contact groups, event subscriptions, and policies; test forwarding, prevent double routing, and never assume matching policy names sync automatically.

## 9. Runbooks for Alert Storms and Escalation Failures

### 9.1. "Many Alerts Firing Simultaneously" Runbook

**Scenario:** at 13:00, RDS latency, orders 5xx, ALB unhealthy backends, and Pod restarts all fire at once.

1. **Confirm impact:** check synthetic checkout, ALB 5xx, order failure rate, and RDS charts to determine real user impact. Record start time and affected regions/services.
2. **Create one coordinating incident:** assign priority by impact, designate an incident commander and technical owners, link related alerts, and preserve all raw events and timelines.
3. **Check common causes:** align DB latency, pool exhaustion, retry storms, network issues, and recent deployments. Never blame RDS prematurely without evidence.
4. **Control noise safely:** group Pod alerts sharing the same symptom; apply scoped, TTL-bounded inhibition/silences with explicit owners where justified. Keep data-loss, security, and synthetic checkout alerts independent.
5. **Remediate:** follow the primary runbook (shed load, curb retry amplification, scale sensibly, roll back bad releases, or remediate RDS). Log who executes every step.
6. **Confirm recovery:** verify ALB/checkout success, RDS latency, request queues, and error budget; never close simply because CPU dropped.
7. **Postmortem:** how many notifications fired? How many duplicates? Were critical alerts suppressed? Tune rules, grouping, and ownership mapping from verified findings.

### 9.2. "Alert Firing but Nobody Received It" Runbook

- Confirm the event **actually fired at the source** rather than failing silently on empty queries/metrics.
- Verify the rule binds the right notification policy and matches Event Subscription conditions and labels.
- Check active silences; in Cloud Monitor 2.0, silences block notifications before notification policies run.
- Check grouping/repeat intervals: the event might be waiting in a group window or deduplicated as an ongoing repeat.
- Inspect on-call schedules, timezones, contact details, shift overrides, and channel permissions; verify country-code SMS/voice support.
- Check webhook/IM bot endpoints, quotas, delivery logs, secret signatures, and HTTP response codes.
- If the primary channel is down, execute **out-of-band escalation** immediately so accountable responders are alerted.
- After restoring delivery, fire a low-risk **canary alert** and record firing-to-delivered and ACK times.

### 9.3. "Alert Flapping" Runbook

Record the firing↔recovery timeline, flip count, and underlying metric values. Inspect sampling intervals, windows, thresholds, seasonal traffic, Pod autoscaling, and intermittent connectivity. Add hysteresis or `for` durations where suitable, separate recovery thresholds from firing thresholds, or aggregate signals to the service level rather than per-Pod. Validate against historical metric replay if supported; never raise thresholds blindly just to silence real outages.

## 10. Measuring Alerting System Quality

Do not evaluate an alerting setup merely by counting rules or configured channels. Maintain a **notification and response effectiveness** dashboard:

| Metric | Interpretation | What to inspect |
| --- | --- | --- |
| **MTTD** – Mean Time To Detect | Average time from incident onset to system detection | Requires trustworthy incident onset times; do not confuse with notification delivery time |
| **MTTA** – Mean Time To Acknowledge | Average time from alert firing to first ACK | p90/p95 distribution matters more than averages alone |
| **MTTR** – Mean Time To Recover/Resolve | Average time from onset to recovery | Define Recover vs. Resolve consistently for comparisons |
| **Alert-to-incident ratio** | Alert events or notifications per real incident | Lower is not always better: aggressive suppression can hide faults |
| **Actionability rate** | Fraction of alerts leading to meaningful action | Must be classified by responders, excluding busywork actions |
| **False positive / non-actionable rate** | Fraction of pages needing no action | Break down by rule, time window, and environment |
| **Notification delivery success** | Delivered / attempted notifications | Watch webhook errors, quotas, channels, and providers |
| **Escalation effectiveness** | % P0/P1 ACKed on time, % reaching tier 2/3 | Audit on-call schedules and shift quality |
| **Missed-incident rate** | Real incidents lacking useful alerts | Cross-reference postmortems, tickets, and customer support |

For example, one week saw **500 notifications** for **20 incidents**, of which 12 were genuine P1/P2s, 120 notifications were excessive duplicates, and 35 events lacked owners. After tuning, aim to shrink notifications per incident and boost on-time ACK% **without increasing the missed-incident rate**.

Conduct periodic reviews: examine top noisy alerts, top non-actionable alerts, unowned groups, unexpired silences, delivery failures, and user-discovered incidents. After every postmortem, ask: "Which alert should have fired earlier? Which only added noise? Who actually received it?"

## 11. End-to-End Policy Testing

Run these tests in staging or with synthetic events to avoid disrupting production:

| Test case | Input | Expected outcome |
| --- | --- | --- |
| Route to right owner | P1, production, `service=orders-api` | Orders primary on-call receives on right channel |
| Catch-all | P2 production missing owner | Central SRE receives and files ownership task |
| Do not page staging | P3, staging, overnight | Primary production not woken; goes to ticket/digest |
| Dedup | 20 events with same fingerprint in 1 minute | One incident group; no 20x repeated messages |
| Grouping | 5 Pods failing in same service | One grouped issue holding 5 components/evidence items |
| Multi-rule match | P0 `orders` event matching global and service rules | Neither dropped nor unintentionally duplicated |
| Scoped silence | Staging `orders` maintenance 01:00–02:00 | Only approved staging events muted; production still pages |
| Escalate on no ACK | P1 unacknowledged after 5 minutes | Secondary notified per schedule |
| Stop escalation on ACK | Primary ACKs before timeout | Unacknowledged escalation halts; tracking continues |
| Recovery | Rule emits resolved event | Incident transitions to recovered with proper recovery notice |
| Channel failure | Webhook/IM bot rejects delivery | Delivery failure telemetry appears and backup path engages |
| No data | Collector stops while app still serves traffic | Telemetry gap detected rather than assuming healthy |

Record **expected vs. actual timing**, recipients, incident IDs, notification counts, ACK/resolve outcomes, and anomalies. Consider routing/escalation complete only once test events travel end-to-end from source to responder.

## 12. Security, Access Control, and Cost

1. **Permissions:** rule authors, notification policy admins, contact/on-call editors, and Function Compute triggers need distinct scoped RAM permissions. Avoid root accounts for routine work.
2. **Webhook secrets:** treat webhook URLs, chatbot tokens, HMAC keys, and channel credentials as secrets; store in secret managers, rotate periodically, and monitor delivery failures.
3. **Sensitive data:** notifications must never include order payloads, PII, SQL connection strings, AccessKeys, tokens, or full stack traces. Provide links to access-controlled dashboards/logs.
4. **Auto-remediation:** action integrations require idempotency keys, rate limits, timeouts, audit logs, and safety guards. Never let a flapping alert trigger endless scaling or restarts.
5. **Channel limits:** SMS/voice quotas, regional availability, messaging fees, and country regulations vary by product; test against real recipient numbers before relying on them for P0s.
6. **Alerting availability:** monitoring systems themselves can fail. Check rule/delivery heartbeats and maintain independent backup paths for critical systems.
7. **Retention and cost:** keep incident histories, event logs, and audit trails long enough for RCA and reviews without infinite retention. Account for SLS ingestion/storage, CloudMonitor/ARMS, SMS/voice, and downstream integration costs.
8. **Controlled changes:** review major policy edits, document owners and expected behavior, version configs via IaC/APIs where supported, and rehearse before production rollout.

## 13. Capstone Lab: Building an Order Alerting System

**Assignment:** an `orders-api` app runs on ACK with RDS for transactions, ALB for ingress, SLS for app logs, and ARMS/CloudMonitor for metrics. Design an alert routing + escalation + noise-reduction system using corresponding Alibaba Cloud resources.

### Steps

1. **Build an ownership map:** identify owners for orders, database, and platform; configure contacts/backups and production on-call schedules.
2. **Choose SLIs/SLOs:** create availability rules based on 5xx/checkout success, p95 latency, and synthetic checkout; keep CPU/memory as evidence/capacity alerts without direct user-impact paging.
3. **Create 3–5 alert rules:** e.g., `OrdersHigh5xxRate`, `CheckoutSyntheticFailure`, `RDSConnectionsExhausted`, `ALBHealthyBackendLow`, `TelemetryMissing`. Attach full labels and runbook links.
4. **Configure notification policies:** route by `environment + owner_team + priority`, set grouping, repeat intervals, and a catch-all for unowned rules; separate emergency channels from tickets.
5. **Configure escalation:** build primary/secondary/incident-commander stages with timelines and schedules; test ACK, no-ACK, and recovery.
6. **Configure TTL-bound silences:** mute selected staging alerts during maintenance while keeping production P0/P1 on an independent path.
7. **Simulate an incident:** emit multiple Pod timeout events concurrently with an RDS error, measure notification volume, and verify grouping, root-cause correlation, and raw-event lookup.
8. **Rehearse channel failure:** force a test webhook failure or isolated test channel error; verify fallback does not depend on the failing system itself.
9. **Write the report:** include architecture, policy logic, test matrix, incident timeline, MTTA, duplicates suppressed, and critical alerts preserved.

### Acceptance Criteria

- Every P0/P1 has clear **primary, backup, ACK procedure, and escalation**.
- Valid production events reach the right owner within agreed deadlines; unowned events hit catch-all.
- Firing 20 duplicate events reduces notifications while preserving evidence and independent incidents.
- Silences affect only approved resources, windows, and severities, expiring automatically.
- No-ACK tests actually escalate; ACK and recovery advance incident lifecycles as designed.
- Observability includes a dashboard tracking **delivery failures**, noisy alerts, MTTA, and missed incidents.
- Notifications contain zero credentials, API keys, or sensitive order data.

## 14. Alibaba Cloud Reference Documentation

The pages below describe capabilities at the time of writing; when operating, verify region, permissions, CloudMonitor version, and active product features:

- [Cloud Monitor 2.0 – Notification policy](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/cms-2-0-notification-policy): event subscriptions, grouping/dedup, routing, repeats, escalation, recovery, and action integrations.
- [Cloud Monitor 2.0 – Notification policy best practices](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/notification-strategy-best-practices): organizing policies by priority/domain/time, catch-all, ownership, and noise reduction.
- [Cloud Monitor 2.0 – Escalation and silence policies](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/upgrade-silence-policy): configuring escalation stages and scoped, time-bounded silences.
- [Cloud Monitor 2.0 – Notification objects](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/notification-object/): contacts, contact groups, on-call schedules, and delivery channels.
- [CloudMonitor 1.0 – Manage event subscriptions](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/manage-notification-policies): system/metric events, merging/denoising, and escalation.
- [SLS – Alert management](https://www.alibabacloud.com/help/en/sls/alert-management/): alert policies, grouping, silences, dedup, and alert lifecycles.
- [SLS – Alert grouping and merging](https://www.alibabacloud.com/help/en/sls/deduplicate-alerts): grouping baselines and notification wait intervals.
- [SLS – Action policies](https://www.alibabacloud.com/help/en/sls/create-an-action-policy/): routing recipients, channels, on-duty groups, and escalation.
- [SLS – Notification policy](https://www.alibabacloud.com/help/en/sls/notification-management/): relationships among alert policies, action policies, templates, and schedules.
