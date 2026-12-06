# Linking Alerts to Dashboards and Runbooks

An alert is truly useful only when its recipient knows what is impacted, can open the data needed to verify it, and has safe remediation instructions. Notifications like "CPU high" or "queue lag" without a service owner, properly scoped dashboard, and matching runbook force on-call engineers to waste time searching. Meanwhile, user impact continues to grow.

Linking alerts to dashboards and runbooks creates a clear path from detection to action: the alert states which condition needs attention; the dashboard reveals blast radius, trends, and evidence; the runbook guides investigation, decisions, and recovery verification. All three components must share service identifiers, operations, dependencies, severity, and environment context so on-call moves from notification to action without guessing.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, this linkage is part of preparing alerts, runbooks, ownership, and incident response ahead of production. The module assesses ownership, SLIs/SLOs, system capacity, alerting, and operational handoff; therefore, every critical alert needs a recipient, a queryable dashboard, an actionable guide, and clear closing criteria. Operational Readiness Reviews (ORR) must confirm that on-call engineers have tested this path end-to-end.

## 1. The alert → dashboard → runbook model

Three components answer three distinct questions:

| Component | Primary question | Required content |
|---|---|---|
| Alert | What is happening and why does it need attention? | Name, severity, service/scope, observed value, threshold, timestamp, owner, and links |
| Dashboard | What are the current status, blast radius, and trends? | SLIs, related metrics, breakdowns, dependencies, events, and drill-downs |
| Runbook | What should on-call do next? | Verification, diagnosis, safe actions, escalation, rollback/mitigation, and recovery checks |

```mermaid
flowchart TD
    A[Telemetry and SLI] --> B[Alert rule evaluates condition]
    B --> C[Alert notification]
    C --> D[Owner acknowledges]
    D --> E[Open linked dashboard]
    E --> F[Confirm scope and impact]
    F --> G[Follow linked runbook]
    G --> H[Mitigate or escalate]
    H --> I[Verify SLI and recovery]
    I --> J[Resolve and record evidence]
```

Linking means more than pasting two URLs into an alert description. The alert must pass the right context so the dashboard opens directly to the affected service, environment, time range, and dimensions. The runbook must reference the corresponding dashboard or queries, step transitions, and severity-appropriate actions.

### 1.1. What fields should a critical alert include?

An alert can use the following fields:

| Field | Purpose |
|---|---|
| `alert_name` / `alert_id` | Stable identifier to locate the rule and its history |
| `service` | Accountable service |
| `operation` / `dependency` | Affected flow or component |
| `environment` / `region` | Scope where the issue occurs |
| `severity` | Urgency and expected response |
| `summary` | Short description of the active condition |
| `description` | Observed values, thresholds, windows, and potential impact |
| `owner` / `team` | Team responsible for triage |
| `dashboard_url` | Dashboard pre-filtered with the right scope and time range |
| `runbook_url` | Remediation guide tailored to the alert type |
| `source_query` | Query or rule version for checking the condition |
| `started_at` | Timestamp when firing began |
| `fingerprint` / `group_key` | Identifying and grouping shared-cause alerts |
| `release_id` / `config_revision` | Context on recent changes around onset, if available |

Not every alerting tool supports these exact field names. Map them to labels, annotations, or payload fields accordingly. What matters is a standardized schema where essential fields are always populated.

## 2. Designing alerts so recipients understand the problem

### 2.1. Alert names should describe the symptom and target

Alert names should be specific, stable, and searchable in a catalog. Examples:

- `OrderApiHighErrorRate`
- `PaymentProviderLatencyHigh`
- `DatabasePoolAcquireTimeout`
- `NotificationQueueOldestMessageTooOld`
- `OrderReconciliationMismatchDetected`

Avoid generic names like `Warning1`, `SystemProblem`, or `HighMetric`. Alert names must not embed dynamic values like request IDs or timestamps, which generate distinct alert names every time.

### 2.2. Summary and description

`summary` should concisely state which component is degraded and what the primary symptom is. `description` supplies enough details to verify:

- Metric or condition currently firing.
- Current value, threshold, units, and evaluation window.
- Service, operation, environment, region, or dependency.
- Potential impact on SLIs/SLOs or business workflows.
- Dashboard and runbook links.

Do not state a root-cause conclusion when the alert measures only a symptom. For example, `DatabasePoolAcquireTimeout` shows the application failed to acquire a connection on time; it does not prove the database lacks capacity. The runbook will guide distinguishing an undersized pool, long-running queries holding connections, DB saturation, or a connection leak.

### 2.3. Severity must map to action

A reference convention:

| Severity | Meaning | Response |
|---|---|---|
| Critical / P1 | Severe impact, critical flow down, correctness/security at risk | Wake on-call, acknowledge quickly, trigger incident process |
| High / P2 | Major degradation or imminent risk of SLO breach | On-call investigates and mitigates within SLA |
| Medium / P3 | Bounded degradation with workaround or remaining headroom | Handle during shift hours or operations queue per policy |
| Low / Info | Signal to watch, no urgent action required | Dashboard, ticket, or periodic digest |

Severity labels and response SLAs must follow organizational policy. Never mark every alert Critical just to guarantee attention; doing so fuels alert fatigue and erodes trust in priority tiers.

### 2.4. Symptom alerts vs. cause alerts

Symptom alerts reflect user impact, such as falling checkout success rates. Cause alerts reflect underlying components, such as rising DB lock waits or provider timeouts. Prioritize symptom alerts to gauge impact severity, then use cause alerts to diagnose.

When multiple cause alerts fire during one incident, grouping and dependency context keep on-call from treating every notice as an unrelated incident. Do not suppress symptom alerts solely because a cause alert is firing; symptoms still indicate real user impact.

## 3. Contextual dashboard links

A good dashboard link opens straight to the relevant data when on-call clicks the alert. If a link lands on a generic overview without filters, on-call wastes minutes selecting the service, region, and time window manually.

### 3.1. What must the dashboard answer?

A linked dashboard should help confirm:

1. Is the alert condition still occurring?
2. When did it start, and is it worsening or improving?
3. How many requests, users, tenants, or workflows are affected?
4. Is the issue isolated to a canary/new version or affecting the stable cohort too?
5. Are SLIs/SLOs or business deadlines threatened?
6. Which dependencies, pools, queues, or resources show correlated signals?
7. Did any releases, config changes, failovers, or events coincide with onset?

### 3.2. Investigation dashboard layout

A structured layout from top to bottom:

| Position | Content | Purpose |
|---|---|---|
| Top header | Service, environment, region, alert state, owner | Confirm exact scope |
| Top row | SLI success/errors, latency, completion/freshness | Assess user impact |
| Next row | Traffic, throughput, queue age, saturation | Inspect load and capacity |
| Dependencies | DB, broker, providers, network, identity | Isolate dependencies |
| Runtime | CPU, memory, GC, threads, connection pools | Spot resource constraints |
| Timeline | Deploys, config changes, failovers, incident events | Correlate changes |
| Drill-downs | Logs, traces, raw queries, and runbook link | Deep investigation |

Avoid cramming every metric onto one screen. Dashboards should prioritize decision-making signals; deeper diagnostics can live on secondary dashboards via clear drill-down links.

### 3.3. Passing filters from alert to dashboard

Useful dimensions to pass:

- `service` and `operation`.
- `environment` and `region`.
- `service_version` or `release_id`.
- `dependency` or `consumer_group`.
- `severity` and `alert_name`.
- `tenant_tier` or workload class where cardinality and privacy allow.

Links can pass query parameters to pre-populate dashboard filters. Use route/operation templates instead of raw URLs with IDs, and never embed user IDs, tokens, emails, or sensitive data in URLs. If a dashboard lacks support for a filter, document how to select it manually in the runbook.

### 3.4. Choosing a sensible time range

Dashboards should open covering:

- A buffer before `started_at` to show the pre-incident baseline.
- The full alert evaluation window.
- Time after firing up to the present to display latest trends.

Where relative time ranges are supported, open from shortly before alert onset through now. For long-running incidents or repeated notifications, avoid overly short windows that hide early onset context. Dashboards should standardize on a single time zone or label time zones explicitly.

### 3.5. Verifying access permissions

Alert recipients must hold permissions to view linked dashboards. If RBAC blocks access, the link exists on paper yet fails during incidents. ORR must verify permissions for primary on-call, backup on-call, and escalation teams in production.

Never embed credentials or tokens inside dashboard URLs to bypass login. Rely on platform SSO/RBAC and audited access provisioning.

## 4. Linking runbooks matched to alert type

A runbook is an operational guide for a specific scenario. It must help on-call verify the problem, understand risks, take safe action, and confirm recovery.

### 4.1. Runbooks are not just command lists

A runbook listing bare commands like `kubectl restart` or `kill process` risks data loss or wider outages. Every action needs preconditions, required permissions, expected impact, and verification checks.

### 4.2. Recommended runbook structure

| Section | Content |
|---|---|
| Purpose | What this alert detects and why it matters |
| Owner/escalation | Service owner, dependency owner, on-call, and incident commander |
| Severity/impact | Blast radius and priority level |
| Preconditions | Permissions, tools, environment, and safety checks before acting |
| Confirm | How to verify the alert is genuine and rule out false positives |
| Diagnose | Dashboards, queries, logs, traces, and check order |
| Mitigate | Safe actions, guardrails, and required approvals |
| Escalate | When to hand off ownership or declare an incident |
| Verify recovery | SLIs, metrics, and behaviors proving recovery post-mitigation |
| Close | Closure criteria for alert/incident and evidence recording |
| References | Architecture, dependency maps, change processes, related docs |

Runbooks need versions, owners, review dates, and stable links. If commands depend on namespaces, clusters, or cloud accounts, instruct operators how to confirm context before running them.

### 4.3. Every step needs an expected outcome

Instead of writing "check the database," specify:

- Open the DB connection pool dashboard filtered to the alerted service and region.
- Compare active, idle, pending connections, and acquisition timeouts.
- Check query latency, lock waits, and active sessions on the database.
- If pending rises while DB headroom remains, investigate connection leaks or pool settings.
- If DB CPU/locks are saturated, do not grow the pool; shed load per guidance and escalate to the DBA.
- Confirm API p95/p99 and error rate recover before closing the alert.

Explicit conditions and expected results enable a new on-call engineer to follow along without guessing the author's intent.

## 5. Binding alerts, dashboards, and runbooks with stable IDs

Links must survive deployments, dashboard refactors, and alerting-tool migrations.

### 5.1. Use IDs rather than display names alone

Assign a stable alert ID in your catalog, such as `DB-POOL-001`. From that ID, look up:

- Alert rule and query version.
- Investigation dashboard or panel.
- Corresponding runbook.
- Service owner and escalation route.
- Test cases or ORR evidence.

Display names can evolve for clarity; stable IDs keep links intact across renames. When alert semantics change, track versions or migration notes so responders do not follow outdated instructions.

### 5.2. One alert may involve multiple dashboards

An alert may connect to both overview and deep-dive dashboards. For instance, `QueueOldestMessageAgeHigh` might link to:

- Service dashboard for completion SLIs.
- Broker/consumer dashboard for partition lag and processing rates.
- Dependency dashboard for DB/provider saturation.

Pick the single best default dashboard as the primary link and list secondary dashboards inside the runbook. Avoid dumping an unexplained list of URLs directly into notifications.

### 5.3. One runbook may serve multiple related alerts

Alerts sharing a failure mode can point to one runbook, provided it branches clearly by symptom. For instance, `DBConnectionAcquireTimeout`, `DBPoolSaturation`, and `DBConnectionCreationFailure` can share a database-connectivity runbook whose first step isolates pool sizing, networking, authentication, or database capacity.

## 6. Routing alerts to the right responders

Dashboard and runbook links are useless if alerts fail to reach accountable responders.

### 6.1. Ownership metadata

Every critical alert must specify:

- Service owner.
- Primary on-call and backup/escalation groups.
- Dependency owner if the alert belongs outside the team.
- Business/domain owner for correctness or workflow alerts.
- Target notification channels and active shift schedules.
- Incident commander path for high severities.

Do not route solely to volatile individual names. Use team/service ownership or managed on-call rotations.

### 6.2. Routing by severity and service

Policy example:

| Condition | Recipient group | Expectation |
|---|---|---|
| Production Critical | Primary on-call, backup, and incident channel per policy | Fast acknowledgement, incident process |
| Production High | Service on-call | Investigate and post status updates |
| Medium/Low | Team queue or ticket | Handle during business hours/internal SLA |
| Dependency-owned alert | Dependency on-call, plus notify impacted service | Cross-owner coordination |
| Data correctness alert | Service owner and domain/data owner | Preserve evidence, inspect data before modifying |

Routing must avoid leaking sensitive details into unrestricted channels. Notifications can carry secure authenticated links rather than full payloads.

### 6.3. Acknowledgement, escalation, and timeouts

Define explicitly:

- Maximum time to acknowledge per severity.
- When to escalate to backup on-call.
- When to escalate to service/dependency owners or an incident commander.
- What happens if an alert remains unacknowledged.
- Who updates stakeholders and incident status.

Never treat notification delivery as completed handoff. Require explicit acknowledgement or escalation confirming someone took ownership.

## 7. Grouping, deduplication, inhibition, and silences

One incident can trigger hundreds of related alerts. Good notification control lets on-call focus on core problems without losing vital signals.

### 7.1. Grouping and deduplication

Group alerts by service, cluster, region, dependency, or incident fingerprint. Use stable labels so you do not emit a fresh alert per pod or per request. Never group issues with distinct owners or actions into an indistinguishable notice.

### 7.2. Inhibition

Inhibition temporarily suppresses secondary alerts when a higher-level root-cause alert fires. For example, during a full region connectivity loss, per-service alerts are likely consequences. Inhibition must retain user-impact symptoms or representative alerts and provide visibility into inhibited alerts.

### 7.3. Silences and maintenance windows

Use silences only with explicit reason, scope, owner, and duration. Attach ticket/change references and automatic expiration times. Never casually silence correctness, security, or data-loss alerts. After maintenance, verify alerting resumes.

## 8. Example alert config with dashboard and runbook links

The Prometheus alerting rule below illustrates attaching labels and annotations. Metric names, labels, dashboard URLs, and runbook URLs are placeholders; replace them with real environment details.

```yaml
groups:
  - name: order-api-alerts
    rules:
      - alert: OrderApiHighErrorRate
        expr: |
          sum by (environment, region) (
            rate(http_server_requests_total{
              service="order-api",
              status=~"5.."
            }[5m])
          )
          /
          clamp_min(
            sum by (environment, region) (
              rate(http_server_requests_total{
                service="order-api"
              }[5m])
            ),
            0.001
          ) > 0.02
        for: 5m
        labels:
          severity: high
          service: order-api
          alert_id: ORD-API-001
          team: order-platform
        annotations:
          summary: "Order API error rate is above the release guardrail"
          description: >-
            5xx rate is above 2% for 5 minutes in
            {{ $labels.environment }} / {{ $labels.region }}.
            Confirm user impact and compare with the stable cohort.
          dashboard_url: "https://observability.example.invalid/d/order-api?var-region={{ $labels.region }}"
          runbook_url: "https://runbooks.example.invalid/order-api/high-error-rate"
```

This illustrates context attachment only. In real deployments, verify metric labels, PromQL expressions, low-traffic handling, `clamp_min`, routing, and URL encoding. Test alert rules against realistic data before production rollout.

### 8.1. Example standardized alert payload

```json
{
  "alert_id": "ORD-API-001",
  "alert_name": "OrderApiHighErrorRate",
  "status": "firing",
  "severity": "high",
  "service": "order-api",
  "environment": "production",
  "region": "region-a",
  "observed_value": "2.8%",
  "threshold": "2.0% for 5m",
  "started_at": "[UTC timestamp]",
  "owner": "order-platform-oncall",
  "dashboard_url": "[scoped dashboard link]",
  "runbook_url": "[specific runbook link]",
  "release_id": "[release identifier]"
}
```

Never place raw requests, user IDs, tokens, or sensitive business payloads into notifications. Payloads need enough context to route and open the right docs; detailed data stays behind RBAC.

## 9. Example runbook: database connection pool exhaustion

### 9.1. Purpose and impact

Alert `DB-POOL-001` detects applications waiting for connections or rising acquisition timeouts. If prolonged, requests time out, threads block, and availability/latency SLIs degrade.

### 9.2. Verification

1. Open the dashboard linked from the alert and verify service, region, and time range.
2. Inspect active, idle, total, and pending connections alongside acquisition latency.
3. Compare against API p95/p99, error rate, and request rate.
4. Check database active sessions, CPU, I/O, lock waits, and query latency.
5. Identify long-held connections, slow transactions, or batch/worker jobs sharing the pool.
6. Inspect deployments or config changes near alert onset.

### 9.3. Actions

- If the DB is saturated or lock waits are high, do not enlarge the pool. Shed batch/consumer load under approved limits and escalate to the DBA.
- If a connection leak exists, capture thread/connection evidence per procedure, identify the offending release or code path, and apply tested mitigations.
- If the pool is undersized while DB headroom exists, adjust only within capacity budgets via change control.
- If only one replica is affected, inspect its config/endpoints before restarting.
- Never restart all instances simultaneously if doing so risks a connection storm.

### 9.4. Recovery verification

Close the alert only once pending connections and acquire timeouts normalize, API SLIs recover, database headroom returns, and no secondary backlog or errors rise. Record actions, config revisions, and verification timestamps in the incident log.

## 10. Example runbook: queue oldest message age exceeds deadline

Alert `QUEUE-AGE-002` detects when the oldest queued message has waited beyond the business deadline.

Dashboards must show arrival rate, processing rate, queue depth, oldest message age, consumer concurrency, retries, DLQ, partition lag, and dependency latency.

Handling sequence:

1. Identify affected consumer group, partition, tenant/workload class, and message age.
2. Compare arrival rate vs. completion/processing rate to see if backlog is still growing.
3. Inspect consumer health, deployment version, retries, and poison messages.
4. Check whether downstream DBs/providers have headroom.
5. If downstream has headroom, scale concurrency within tested bounds.
6. If downstream is saturated, throttle producers or cap consumers; never scale workers blindly.
7. Triage DLQ and expired messages prior to replay.
8. Verify oldest age drops, completion SLIs meet deadlines again, and DLQ stops climbing abnormally.

Do not close the alert merely because queue depth drops if the oldest message remains past deadline or critical workflows are incomplete.

## 11. Keeping runbooks safe and up to date

### 11.1. Separate read-only steps from state-changing steps

Clearly label read-only checks vs. actions with side effects. Viewing dashboards, querying metrics, or tailing logs are read-only; restarting, scaling, replaying, editing data, changing firewalls, or rolling back require explicit permissions and approvals.

Before any state-changing step, list:

- Conditions permitting execution.
- Blast radius.
- Required permissions and approver if needed.
- Expected outcome.
- How to abort/roll back.
- How to verify afterward.

### 11.2. Versioning and ownership

Every runbook requires an owner, reviewer, version, last-reviewed date, and next-review date. Alert links should point to stable URLs or managed redirects; avoid personal pages or local files inaccessible to on-call.

When modifying alert semantics, thresholds, dashboard queries, or runbook actions, review all linked artifacts together. An alert may still fire accurately while an outdated runbook prescribes unsafe steps.

### 11.3. Automated or periodic link verification

Verify:

- Dashboard and runbook URLs resolve to valid pages.
- On-call group members hold view permissions.
- Dashboards open with the intended filters/time range.
- Runbooks reference matching alert IDs or names.
- Owner/escalation groups still exist.
- Links contain no tokens or secrets.
- Alerts do not point to archived runbooks.

HTTP 200 alone does not prove usability; verify permissions and actual content accuracy.

## 12. Alert lifecycle and triage workflow

Alerts typically progress through these states:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Firing: condition holds
    Pending --> Resolved: condition clears
    Firing --> Acknowledged: on-call accepts
    Acknowledged --> Investigating
    Investigating --> Mitigating
    Mitigating --> Verifying
    Verifying --> Resolved: recovery criteria pass
    Verifying --> Investigating: issue remains
    Firing --> Escalated: no acknowledgement or impact grows
    Acknowledged --> Escalated: owner/authority needed
    Escalated --> Investigating
    Resolved --> [*]
```

State names vary by platform. Distinguish rule states (`pending`, `firing`, `resolved`) from incident states (`acknowledged`, `investigating`, `mitigating`, `closed`). A resolved alert does not automatically mean the incident is over or all action items are complete.

### 12.1. Acknowledgement and ownership transfer

Whoever acknowledges assumes responsibility to investigate or execute a confirmed handoff. When transferring to another team, document reason, gathered evidence, actions taken, and receiving owner. Never forward a bare notification without handoff context.

### 12.2. Closing criteria

Close an alert/incident when:

- Firing conditions have cleared over an appropriate evaluation window.
- SLIs/SLOs and business behavior have recovered.
- No backlogs or overdue failures remain.
- Mitigations introduced no side effects.
- Evidence and timelines are recorded.
- Owners confirm remaining action items have accountable assignees.

For periodic or trend alerts, notifications may close once conditions clear while follow-up tasks stay open. Separate technical alert state from work-item tracking.

## 13. Grouping and dependency context during incidents

When a dependency breaks, multiple services fire simultaneously. Incident dashboards should display a service map or dependency graph alongside a timeline of symptom and cause alerts.

For example, payment provider timeouts can cause:

- Checkout success rate drop.
- Payment request latency spike.
- Circuit breakers opening.
- Retry queue growth.
- Worker backlog growth.

On-call needs to recognize a shared failure domain. Still, correctness or duplicate-payment alerts must remain visible because they demand distinct remediation even when the provider outage is the root cause.

## 14. Measuring alert-dashboard-runbook linkage quality

Do not merely count how many alerts contain URLs. Measure whether the path helps on-call respond faster and safely.

Track:

- Percentage of Critical/High alerts with valid owners, dashboards, and runbooks.
- Percentage of links opening with accurate service/environment/filters.
- Percentage of on-call engineers with verified access permissions.
- Time from notification to opening dashboard and acknowledging.
- Time from acknowledgement to isolating blast radius.
- Percentage of runbooks exercised and completed during drills.
- Count of alerts lacking clear actions or owners.
- False positive rate, duplicate notifications, and alert fatigue indicators.
- Count of broken links or overdue runbook reviews.

Do not optimize link-open speed mechanically. The goal is cutting time to understand impact and pick safe actions—not rushing responders past verification steps.

## 15. Testing links before production

Test from the alert recipient's perspective, not from the admin account that built the dashboard.

Checks:

1. Trigger a test alert or test rule in an appropriate environment.
2. Verify notification reaches the right team, severity, and on-call schedule.
3. Open dashboard links using an on-call account.
4. Confirm service, environment, region, version, and time range populate properly.
5. Verify panels query the same source and semantics as the alert.
6. Open the runbook and verify alert ID, symptoms, owner, and steps align.
7. Run a tabletop or game day with an on-call responder who did not write the runbook.
8. Test acknowledgement, escalation, and handoffs.
9. Verify recovery criteria and alert closure.
10. Log broken links, missing permissions, ambiguous steps, and assign remediation owners.

For risky procedures, rehearse only in approved scopes/environments. Never deliberately take down production dependencies solely to test notifications.

## 16. Example alert linkage catalog

A catalog helps govern relationships among rules, dashboards, runbooks, and owners.

```yaml
alert_catalog:
  - id: DB-POOL-001
    name: DatabasePoolAcquireTimeout
    service: order-api
    severity: high
    owner: order-platform-oncall
    condition: "DB connection acquire timeout exceeds approved threshold"
    dashboard:
      url: "[database pool dashboard]"
      default_scope:
        environment: production
        service: order-api
        region: from_alert_labels
    runbook:
      url: "[database pool runbook]"
      version: "[reviewed version]"
    escalation:
      primary: order-platform-oncall
      secondary: database-oncall
    recovery:
      signals:
        - db_pool_pending_returns_to_baseline
        - api_sli_recovers
      close_owner: service-oncall

  - id: QUEUE-AGE-002
    name: NotificationOldestMessageAgeHigh
    service: notification-worker
    severity: high
    owner: messaging-oncall
    condition: "Oldest message age exceeds business deadline"
    dashboard:
      url: "[consumer backlog dashboard]"
      default_scope:
        environment: production
        consumer_group: from_alert_labels
    runbook:
      url: "[queue recovery runbook]"
      version: "[reviewed version]"
    escalation:
      primary: messaging-oncall
      secondary: notification-service-owner
    recovery:
      signals:
        - oldest_message_age_within_target
        - completion_sli_recovers
      close_owner: messaging-oncall
```

This illustrates catalog structure rather than a required platform schema. Real catalogs must verify URLs, owners, versions, and access rights. Avoid storing secrets or rapidly changing personal contact lists inside the catalog.

## 17. ORR checklist

Reviewers must verify:

1. Critical alerts have stable IDs/names, clear summaries, descriptions, severities, and scopes.
2. Every alert has a valid owner/team and active escalation route.
3. Dashboard links open straight to the right service, environment, region, cohort, and time range.
4. Dashboards display SLIs/SLOs, blast radius, and relevant diagnostic signals.
5. On-call holds permissions to view dashboards, logs, and traces.
6. Runbooks match the alert type and carry versions, owners, and review dates.
7. Runbooks cover confirm, diagnose, mitigate, escalate, and verify recovery.
8. Side-effect actions specify preconditions, permissions, approvals, and rollbacks.
9. Grouping/inhibition never hides symptoms or correctness/security signals.
10. Silences carry owners, reasons, scopes, and expirations.
11. Acknowledgement, escalation, handoffs, and incident closure are defined.
12. Links and access rights have been tested using on-call accounts.
13. Alert-dashboard-runbook paths have been drilled end-to-end.
14. Metrics or periodic checks catch broken links, stale owners, and outdated runbooks.

Release-blocking gaps include: Critical/High alerts lacking owners; dashboards unreachable by on-call; runbooks missing safe actions or recovery criteria; alerts missing escalation paths; or vital signals suppressed without controls. Exceptions require properly authorized risk acceptance, mitigations, and due dates.

## 18. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Alert shows only a metric name | Recipients cannot tell impact | Summary/description state service, scope, value, and threshold |
| Dashboard link points to a generic home page | On-call hunts manually for filters | Pass service, environment, region, and safe time range |
| Dashboard lacks SLIs | Unclear whether users are impacted | Place symptom SLIs at top, diagnostics below |
| Runbook is bare commands | Missteps or unintended side effects | Add preconditions, expected outcomes, approvals, and rollbacks |
| Alert lacks an owner | Nobody accepts responsibility | Route via service/team ownership and on-call schedules |
| Per-incident alerts fire individually | Notification floods and alert fatigue | Controlled grouping, deduplication, and inhibition |
| Silences lack expiration | Blindness continues post-maintenance | Enforce owner, reason, ticket, and auto-expiry |
| Valid link yet missing permissions | On-call cannot investigate | Test RBAC with on-call accounts |
| Runbook drifts out of sync with alert | Outdated and unsafe guidance | Version and review alongside alert rules |
| Closing incident when rule clears | Ongoing impact or backlog forgotten | Separate alert state from incident state and verify recovery |

## 19. Maintaining links across the service lifecycle

Linkage must be treated as part of every system change:

- When adding an alert, require its dashboard, runbook, owner, and link tests prior to merge.
- When changing metrics/queries, confirm dashboards and runbooks still match semantics.
- When changing service owners or shifts, update routing and escalations.
- When reorganizing dashboards, keep URLs stable or update catalog and alert annotations.
- When updating runbook procedures, review permissions, risks, and rollbacks.
- When deprecating an alert, archive its catalog entry and redirect links if needed.
- Periodically drill critical alerts and review runbooks post-incident.

CI or scheduled jobs can validate catalogs automatically: required fields non-empty, valid URL formats, unique alert IDs, existing owners, valid runbook versions, and link reachability in test environments. Checking HTTP status never replaces testing permissions and content quality.

## 20. Completion criteria

Alert-dashboard-runbook linkage is ORR-ready when:

1. Alerts state conditions, scopes, severities, and impact to verify.
2. Alert IDs and metadata are standardized with service/team owners.
3. Dashboard links open pre-filtered to the right time range, showing SLIs plus diagnostics.
4. Matching runbooks detail confirm, diagnose, mitigate, escalate, and verify steps.
5. State-changing steps are flagged with preconditions/approvals/rollbacks.
6. Routing, acknowledgement, escalation, and handoffs are verified.
7. Grouping/inhibition/silences preserve critical signals.
8. On-call holds verified access to dashboards, logs, traces, and runbooks.
9. End-to-end tests prove alerts reach the right responders with working links.
10. Owners and schedules exist to maintain catalogs, dashboards, rules, and runbooks.

When alerts lead straight into contextual dashboards and executable runbooks, on-call rapidly verifies impact, investigates with evidence, and applies safe mitigations. That is essential for reliable detection, response, and operational handoff before entering production.
