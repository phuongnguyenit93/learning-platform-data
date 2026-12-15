# Dashboards, Alert Recipients, and Incident Response Workflows

## Objectives and Scope

A dashboard can spot an outage clearly while on-call engineers do not know who owns it. An alert can reach the right channel yet nobody picks it up. A change can turn graphs green again while one tenant's users still cannot log in. System observability only becomes operational capability when connecting **signal → accountable owner → action → recovery verification**.

With Keycloak, impact spans multiple layers: local authentication, MFA, federation, OIDC/SAML, tokens/refresh, sessions, and authorization. Response workflows must therefore reflect actual identity scope rather than treating every incident as an unhealthy pod.

After this lesson, you can:

- Organize dashboards around service impact and investigation paths.
- Define owners, first responders, and escalation mechanisms.
- Distinguish firing alerts, delivered notifications, acknowledgements, and resolved incidents.
- Design bounded grouping, routing, silences, and inhibitions.
- Write runbooks with input evidence, actions, and stop criteria.
- Run drills from simulated faults through notification, coordination, and recovery verification.

This content belongs to the **Observability and Events** chapter, applying to Keycloak as a centralized identity platform with realms, clients, users, roles/groups, OIDC/SAML, MFA, federation, sessions, and multiple tenants. Content is independent of application language/framework, not tied to Java or Spring.

## 1. Building a Closed-Loop Response Cycle

```mermaid
flowchart LR
    S[Quality signals] --> D[Dashboards and detectors]
    D --> R[Routing to accountable owners]
    R --> A[Acknowledge and triage]
    A --> I[Investigate and choose action]
    I --> V[Verify function and permissions]
    V --> L[Monitor, close, and improve]
    L --> S
```

Every arrow can break: metrics stop being scraped, routes fail to match labels, receivers break, on-call schedules are wrong, or runbooks require logging in through the very Keycloak instance that is down.

Therefore, verify both observability capability and human response capability. “Rule is firing” only proves a condition evaluated true in the rules engine; it does not prove on-call staff saw it and are acting.

### 1.1. States to Keep Separate

| State | Meaning |
|---|---|
| Symptom present | Service or observed data shows an anomaly |
| Alert firing | Rule condition met per configured logic and window |
| Notification sent | Notification delivery system executed send step |
| Responder acknowledged | Someone confirmed ownership and next steps |
| Impact mitigated | Partial or full functionality restored for users |
| Resolved | Recovery criteria met and related security/data tasks handled |
| Incident closed | Timeline, decisions, evidence, and follow-ups documented |

An alert resolving does not automatically prove the incident is resolved. A query may simply lose data, or users may give up and drop traffic.

## 2. Start from Identity Services That Must Be Protected

### 2.1. Flow and Owner Inventory

Before picking panels, list the flows the organization commits to operate:

| Flow | Scope to know | Owner to designate |
|---|---|---|
| Local login and MFA | Realms, clients, policies, user groups | IAM/identity platform |
| OIDC authorization/token/refresh | Clients, flow types, session policies | IAM and application owners |
| SAML login/logout | SP/IdP, metadata, and trust | IAM and integration owners |
| Federation/broker | LDAP/IdPs, mappings, account linking | IAM and identity-source owners |
| Admin/provisioning | APIs/automation and granted permissions | IAM and automation owners |
| Sessions/failover | Topology, database/cache, downtime targets | Platform and infrastructure owners |

Not every customer needs to see the exact same dashboard. Yet platform owners must know which flow groups lack coverage from current signals.

### 2.2. Separate Impact from Cause

For example, “valid logins via IdP A failing in realm R” is an impact. “TLS error to IdP A” is a hypothesis or confirmed cause. “Low CPU” is context data, not refutation of that impact.

Keycloak provides documentation on Service Level Indicators and guides on using metrics when service targets are missed; see [Monitoring performance with Service Level Indicators](https://www.keycloak.org/observability/keycloak-service-level-indicators) and [Troubleshooting using metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting).

When picking indicators, name them after what they actually measure. HTTP 5xx ratio differs from login failure ratio; server HTTP processing time differs from completing an entire login including redirects and MFA.

## 3. Designing Dashboards Along the Investigation Path

### 3.1. Overview Layer: What Impact Are Users Experiencing?

The landing screen should help on-call engineers quickly answer:

- Which environment/cluster and time range are currently viewed?
- Is data fresh and are all targets present?
- Are representative valid flows succeeding?
- Are errors/latency concentrated in a specific realm, client, IdP, or node per available data?
- Were there recent deployments, config changes, secret rotations, or cert changes?

Do not pack hundreds of equal-priority technical panels onto the opening screen. Responders need impact scope before drilling into individual resources.

### 3.2. Analysis Layer: Load, Latency, Errors, and Dependencies

| Panel group | Suggested contents | Next question |
|---|---|---|
| Data quality | Scraped targets, sample freshness, ingest/parser errors | Can current conclusions be trusted? |
| Experience/flows | Representative probes and outcomes per committed flows | Which user group is affected? |
| Load | HTTP RPS, active requests, login/refresh rates | Did load shift or did work hold time rise? |
| Latency | Distribution by route/flow, ratio under threshold | Where are slow requests concentrated? |
| Errors | HTTP statuses and error events by scope | Legitimate rejections or broken valid flows? |
| Dependencies | Database, cache, LDAP/IdP, related network | Where is deeper evidence needed? |
| Capacity and changes | CPU/memory/limits/restarts, deploy markers | Any correlation with changes? |

Keycloak provides sample dashboards and activity visualization guides in [Visualizing activities in dashboards](https://www.keycloak.org/observability/grafana-dashboards). Treat them as starting points; align them with your organization's release, metrics, labels, topology, and actual data sources.

### 3.3. Detail Layer: Links to Evidence

From panels, provide links to queries for events/logs/traces or relevant configuration docs preserving the same time window and scope. Responders should not have to re-enter every filter when switching tools.

Links must never carry access tokens, client secrets, or unnecessary personal data. Detailed sources must still enforce permissions; permission to view an aggregated chart does not grant permission to read admin event representations.

For tenant-scoped dashboards, tenant filters do not replace source access controls. Prevent viewers from editing URL/query variables to inspect out-of-scope data.

### 3.4. Definition for Every Panel

Each key panel should include a short description:

```text
Purpose and measured flow
Source, metric/event name, and unit
Filters, labels, and window
Multi-instance aggregation method
Meaning of 0, no traffic, and insufficient data
Measurement limitations
Link to runbook/owner
```

Do not default empty queries to green. A panel without data must look distinct from having data with zero errors.

### 3.5. Health Is an Instance Signal, Not Full User Experience

Keycloak distinguishes startup, liveness, and readiness across health endpoints. Readiness supports deciding whether an instance receives requests; liveness supports checking process health; see [Tracking instance status with health checks](https://www.keycloak.org/observability/health).

Never treat failed readiness as a command to restart the whole cluster regardless of cause. If a shared dependency is down, restarts will not restore it and will worsen disruption.

Green health checks also do not replace OIDC/SAML, MFA, or tenant-specific tests. A misconfigured client redirect or broken IdP may never flip health checks.

## 4. Defining Recipients and Accountable Owners

### 4.1. One Coordinator per Incident

An incident may require multiple teams, yet someone must own coordination. Avoid situations where everyone assumes another team picked it up.

Illustrative matrix:

| Symptom group | Initial recipient owner | Coordinating teams |
|---|---|---|
| Widespread login/token failures | Identity platform on-call | Infrastructure, database, application owners |
| Single client fails after deploy | Identity or app lead per agreement | Client owners and IAM |
| Specific IdP/LDAP fails | IAM lead | Identity-source owners and networking |
| Anomalous authorization/tenant isolation | Designated security/IAM lead | Application owners and operations |
| Suspected brute force/replay | Scoped security team | IAM, proxy/WAF, client owners |
| Broken collection/alerting | Observability platform owner | IAM and infrastructure |

The table does not mandate a universal org chart. What matters is named owners, verified contact paths, and backups.

### 4.2. What Must the First Responder Do?

The recipient does not necessarily fix every dependency alone. They must:

1. Acknowledge receipt and initial ownership.
2. Verify data quality, impact severity, and scope.
3. Classify and escalate appropriately.
4. Record next steps and next update time.
5. Maintain coordination until another person explicitly accepts handoff.

Forwarding a notification into another channel is not handoff. Explicit confirmation from the receiving person/team is required.

### 4.3. On-Call Rotations, Backup Channels, and Login Dependencies

Verify schedules, timezones, shift swaps, and holidays against organizational reality. An active group address does not prove someone monitors it after hours.

Maintain an access path for coordination/docs when Keycloak itself is failing. If dashboards, runbooks, and paging systems all authenticate exclusively through the broken realm, the workflow has a circular dependency.

Prepare independent emergency access per policy, bounded and audited. Do not resolve incidents by opening temporary weak admin doors without proper design.

## 5. Alert Severity and Escalation

### 5.1. Classify by Impact and Urgency

| Illustrative level | Conditions an organization might use | Action expectation |
|---|---|---|
| Critical / Urgent | Critical identity flows broadly down, severe permission risk, or active compromise requiring immediate action | Page on-call and coordinate incident |
| Act soon | Subset of clients/tenants failing persistently or capacity near limits with clear impact | Pick up within committed SLA |
| Monitor / Improve | Trends or issues not demanding immediate intervention | Create tracked work with owner and due date |

Specific labels like P1/P2, critical/warning, or response SLAs must follow internal conventions. Do not mark every login failure critical; equally, do not downgrade a severe authorization breach simply because few users were affected.

### 5.2. Escalate on Explicit Conditions

Example conditions to document in runbooks:

```text
Nobody acknowledged within target time
Affected client/tenant scope expands
No testable hypothesis after bounded triage time
Privilege boundary hit or dependency owner intervention needed
Signs of compromise or cross-tenant access appear
Remaining recovery budget running low per prepared plan
```

Timelines should be agreed and drilled. When escalating, pass scope, evidence gathered, and specific help needed rather than forwarding a lone screenshot.

### 5.3. Do Not Equate Repeats with Escalation

A tool resending the same notification after an hour merely repeats; it does not know whether anyone took ownership or whether another tier needs paging. Acknowledgement and escalation may live in a dedicated incident/on-call system or separate organizational process.

Verify actual integration end-to-end. A receiver existing in a config file is not proof that backup paging works.

## 6. Routing and Controlled Noise Reduction

### 6.1. Stable Labels for Routing

Labels such as `service`, `environment`, `cluster`, `realm`, `category`, `severity`, and `team` work well. Pick values from controlled configs rather than inserting untrusted request strings into routing labels.

Put volatile values like current error counts or long descriptions in notification bodies, not in alert identity keys that change on every evaluation. Never put users/sessions/tokens into alert labels.

Alertmanager provides grouping, deduplication, routing, silences, and inhibition; see [Alertmanager concepts](https://prometheus.io/docs/alerting/latest/alertmanager/). These mechanisms manage notifications; human procedures and recovery verification remain essential.

### 6.2. Example Routing Tree

The snippet below illustrates routing only, not a complete configuration. Receivers are logical names that must be declared, wired to real channels, secured with credentials, and tested in an appropriate environment before use.

```yaml
route:
  receiver: identity-fallback
  group_by: [alertname, environment, cluster, realm]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 2h
  routes:
    - receiver: security-oncall
      matchers:
        - 'service="keycloak"'
        - 'category="security"'
      continue: true

    - receiver: identity-page
      matchers:
        - 'service="keycloak"'
        - 'severity="critical"'

    - receiver: identity-queue
      matchers:
        - 'service="keycloak"'
        - 'severity="warning"'
```

Example intent: security alerts route to security on-call and continue evaluating subsequent routes; critical Keycloak alerts can simultaneously page identity on-call. Unmatched alerts still need a monitored fallback receiver.

In Alertmanager, child routes stop evaluating sibling branches after a match unless `continue` is set. Group/repeat intervals control notification batching and reminders, not human acknowledgement deadlines. See [Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/).

Durations and labels in the example must match internal targets; it does not set on-call schedules, escalation, or receiver verification.

### 6.3. Grouping, Inhibition, and Silences Differ

| Mechanism | Purpose | Limitation to remember |
|---|---|---|
| Grouping | Bundle related alerts into actionable messages | Do not group too broadly and hide affected clients/tenants |
| Deduplication | Reduce duplicate sends per deployment | Verify labels/sources are stable |
| Inhibition | Suppress secondary notices while a prerequisite alert fires | Never mask independent security risks due to an availability incident |
| Silence | Temporarily mute notices by scope and time | Does not fix root cause or delete underlying data |

Give silences owners, reasons, matchers, and expirations. Never silence an entire platform long-term because one rule is noisy. During maintenance, preserve signals needed to spot unexpected breakage outside planned scope.

## 7. Notification Content Must Aid the First Step

### 7.1. Notification Template

```text
Service: Keycloak / identity platform
Severity and status: <per-convention>
Scope: <environment, cluster, realm, client/IdP if any>
Observation: <failing-metric/flow and window>
Observed since: <timestamp and timezone>
Confirmed impact: <known-scope>
Undetermined: <missing-evidence-points>
Initial owner: <on-call-team>
Dashboard/Runbook: <access-controlled-references>
First step: <verify-data-and-representative-flow>
```

Never state “100% of users affected” when only one probe failed. State what was measured and its coverage.

### 7.2. Restrict Sensitive Data

Alert channels usually have broader readership than audit stores. Never put access/refresh tokens, OTPs, secrets, private keys, or representation payloads into notifications.

Usernames, IPs, and user IDs can also be sensitive. Link to access-controlled investigative sources when details are needed; do not broadcast personal data for incident convenience.

Dashboard screenshots showing tenant filters or internal client names also require appropriate sharing boundaries.

## 8. Runbooks for Identity Platforms

### 8.1. Minimum Structure

Runbooks should map to a symptom group and include:

1. Objective, scope, and entry conditions.
2. Data sources to check and their limitations.
3. Required permissions/access, owners, and escalation path.
4. Triage steps, hypotheses, and verification tests.
5. Mitigation actions with stop/rollback conditions.
6. Recovery criteria and post-change monitoring.
7. Evidence to preserve and record updates.

“Restart Keycloak” is not a complete runbook. Impactful steps must specify why they apply, which nodes/scope, preconditions, and pass/fail indicators.

### 8.2. Common Initial Checks

| Question | Sources to inspect |
|---|---|
| Is data complete and fresh? | Target inventory, scrape/ingest, parsers, timestamps |
| Which flows are affected? | Probes, HTTP/user events, verified reports |
| Isolated to a client/tenant or broad? | Filters backed by real data and integration inventory |
| Any recent changes? | Deploy/config revisions, admin events, secret/cert lifecycle |
| Are dependencies slow/failing? | Database/cache, LDAP/IdP, network/TLS/DNS |
| Any security indicators? | Lockouts, permission changes, anomalous replay/sources, related audits |

Read-only checks reduce uncertainty before intervening. Never change multiple settings simultaneously without knowing which one had effect.

### 8.3. Document Prohibited or Bounded Actions Explicitly

The following reactions require proper justification and scope:

- Adding replicas or enlarging DB pools while dependencies are overloaded.
- Stretching timeouts/sessions merely to cut refresh failure counts.
- Disabling MFA, rotation, TLS, or protocol checks to get flows passing again.
- Granting broad admin rights when automation gets denied.
- Deleting events/lockouts just to clean up charts.
- Rolling back images after database migrations without a compatible data plan.

Runbooks should guide verifying causes and choosing supported actions. Urgency does not make unsafe shortcuts appropriate.

## 9. Incident Response Workflow

### 9.1. Acknowledge and Scope

On-call confirms ownership, notes timestamps, and checks data quality. Identify affected realms/clients/IdPs/flows, severity, and unknowns.

Open a timeline/decision log per organizational workflow. Record sources and consistent timezones when comparing metrics, events, and external systems.

### 9.2. Investigate with Testable Hypotheses

For example, “IdP A failing after secret rotation” must be tested via change timestamp, errors at the relevant step, and current registration/credentials. Two nearby events form a hypothesis, not proof of causality.

Designate a coordinator and task executors. Avoid multiple responders editing the same client or retrying migrations unaware of each other.

### 9.3. Mitigate Impact and Govern Decisions

Before each impactful action, record:

```text
Hypothesis or intent
Resource/user scope
Executor and authorization basis
Specific change
Signals to watch post-change
Stop/rollback criteria
Remaining time budget and dependencies
```

If compromise indicators appear, engage security incident response, preserve evidence, and handle permissions/keys accordingly. Do not merely restore login speed while leaving unauthorized access active.

### 9.4. Stakeholder Updates

Brief updates cover confirmed impact, progress, active steps, and next agreed update time. When cause remains unknown, state it is unconfirmed rather than blaming a dependency prematurely.

Shield investigators from answering duplicate questions across multiple channels. Coordination roles should let specialists focus on assigned tasks.

### 9.5. Verify Recovery

| Area | Checks if in scope |
|---|---|
| Collection | Metrics/events/probes continue delivering valid data |
| Functionality | Representative login, MFA, token/refresh, OIDC/SAML, or broker passes |
| Authorization | Legitimate access succeeds; insufficient and cross-tenant access are denied |
| Dependencies | Latency/errors return to acceptable levels, not just momentary green health |
| Clients | Retry storms stopped; storage/session/trust drift resolved |
| Changes | No disabled protections or overly broad emergency grants remain |
| Data/security | Resulting impacts addressed or tracked with clear follow-ups |

Allow an observation period matching failure cadence after changes. A long-cycle refresh failure may not be fully verified by a single immediate login right after a fix.

## 10. Example: Broker Failure After Credential Change

A platform has three realms. At 09:00, IdP A's credentials rotate. At 09:05, alerts report rising broker errors in the workforce realm, while overall HTTP and the other two realms stay steady.

| Step | Grounded decision |
|---|---|
| Acknowledge | IAM on-call acknowledges, logs scope as workforce/IdP A |
| Verify | Checks all targets present, per-step events, and synthetic flow via IdP A |
| Classify | Confirms scoped broker impact; does not declare full Keycloak outage |
| Coordinate | Engages IdP owner and rotation owner to inspect registration/secret references |
| Investigate | Cross-checks admin events/revisions and token-retrieval step errors |
| Remediate | Updates current credential/reference per procedure |
| Verify | Tests broker login, first login if applicable, MFA/trust, and affected clients |
| Monitor | Confirms complete data and no recurring periodic errors |

If the old credential was revoked, restoring it from backups is not a solution. If alert grouping is too broad, two healthy realms can skew shared averages/ratios and hide workforce impact; dashboards must allow narrowing down based on actual data.

Post-incident, examine why credential rollout lacked sufficient verification, which dashboards/routes helped or slowed triage, and who owns follow-up actions.

## 11. Drilling Both People and Tooling

### 11.1. Scenarios to Exercise

| Controlled test scenario | What to prove |
|---|---|
| Valid route/client fails | Dashboard and alert isolate scope accurately |
| Test IdP fails | Right recipient pages and dependency owner coordinates |
| One node loses scraping | Not misread as zero load or zero errors |
| Multiple alerts from one cause | Grouping reduces noise while still showing affected components |
| Security alert alongside availability failure | Inhibition does not hide security response paths |
| Primary on-call fails to acknowledge | Escalation actually reaches backup responder |
| Keycloak/SSO disrupted | Runbooks and coordination remain accessible per plan |
| Receiver or notification integration fails | Failure is detected with appropriate fallback path |
| Recovery and shift handoff | Clear handoff of owner, status, and open items |

Drills use permitted test environments/identities/channels and avoid hitting real users. The goal is testing the full response loop, not merely turning a rule to firing.

### 11.2. Measure Meaningful Timings

Track time from symptom to detection, to responder acknowledgement, to mitigation, and to verified recovery. Define start/end markers consistently.

Webhook delivery time differs from a human taking ownership. Alert resolution time differs from completing permission or data remediation.

Log alerts missing runbooks, lacking owners, misrouted, noisy, or requiring permissions responders lacked. Fix these as concrete operational defects.

### 11.3. Versioning and Re-Verification

Dashboards, rules, routes, owner lists, and runbooks need revisions, owners, and review workflows. Whenever Keycloak releases, topologies, features, clients, or teams change, review affected pieces.

Never tune thresholds during an incident and forget why. Record temporary adjustments, review dates, and criteria to keep or revert once data stabilizes.

## 12. Practice Exercise

You inherit a system whose dashboard has many panels lacking unit descriptions; all alerts go to one chat room; a realm-wide silence has persisted long-term; runbooks say only “restart”; and dashboards and docs authenticate solely through that same realm.

**Task:** propose a set of changes to establish a complete response loop.

**Analysis guide:**

1. Inventory critical identity flows, owners, and observability gaps.
2. Structure impact screens, analysis layers, and links to protected evidence.
3. Document units, windows, filters, aggregation methods, and insufficient-data states for key panels.
4. Define initial receivers, primary/backup rotations, acknowledgement, and escalation.
5. Replace broad silences with root-cause/rule fixes and time-bounded narrow silences when needed.
6. Write runbooks with data checks, triage, grounded actions, and recovery criteria.
7. Establish policy-compliant emergency coordination access when SSO fails, then drill it.
8. Verify end-to-end from signal to responder, action, and post-recovery login/authorization flows.

Deliverables should include a dashboard map, owner/recipient matrix, routing logic, and a drilled runbook. These assets must enable another responder to understand status, take ownership, and verify the identity service returned to proper function—even when the original author is unavailable.