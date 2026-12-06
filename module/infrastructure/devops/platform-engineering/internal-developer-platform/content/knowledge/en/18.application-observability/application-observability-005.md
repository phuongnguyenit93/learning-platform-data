# Correlating Alerts and Contextual Incident Runbooks

A developer creates the `billing-api` service using a golden path in the **Internal Developer Platform (IDP)**. When production slows down, the on-call engineer's phone buzzes with: **“High latency — critical.”** The notification omits the service, environment, accountable team, timeframe, recently deployed version, or how to open the matching logs and traces. The on-call has to ask teammates and open multiple dashboards one by one before discovering the slowdown is on `POST /invoices/{invoiceId}/pay` and its PostgreSQL dependency.

Such an alert **detects the symptom accurately yet fails to turn information into action**. By contrast, a useful alert states what is happening, who is affected, how urgently to respond, why this recipient was paged, where to inspect evidence, and the safest first diagnostic step. It links directly to a **runbook (incident response guide)** tailored to that exact service, environment, failure mode, and the on-call's permissions.

In `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, the IDP is an **internal product** enabling developers to create services, provision resources, and deploy via **golden paths**; the service catalog manages identity and ownership, templates standardize observability, self-service APIs guard actions, and the platform operates shared services. In the **Application Observability** chapter, the goal is: **from an anomaly signal, deliver the right context and trustworthy remediation guidance to the right person, over the right channel, with proper guardrails**.

This lesson covers alert data contracts, catalog and on-call integration, SLO-based thresholds, routing and deduplication, safe deep links, decision-driven and verifiable runbook design, self-service workflow integration, end-to-end testing, and measuring developer experience. Illustrative APIs, YAML, metrics, URLs, and sample payloads **are not production configurations to copy verbatim**; verify against your actual tools, versions, and organizational policies.

## 1. A Good Alert Answers “Who Needs to Do What Next?”

**Telemetry** shows how the system is behaving; an **alert rule** detects an actionable condition; a **notification** delivers context to recipients; a **runbook** guides decisions and safe steps; and an **incident workflow** coordinates response until impact is resolved.

| Concept | Role | Example for `billing-api` |
|---|---|---|
| **Metric/log/trace** | Technical or business evidence | Failing request ratio, database timeout trace |
| **Alert rule** | Defines condition requiring response | Error budget burn exceeds published threshold |
| **Alert instance** | One rule applied to a specific target | `HighErrorBudgetBurn` on `billing-api/production` |
| **Alert group** | Bundles related instances to cut noise | Group multiple failing pods into one service group |
| **Notification** | Delivers context over an ops channel | On-call message with severity, impact, dashboard |
| **Runbook** | Steps to verify, diagnose, mitigate, escalate | Check dependencies, traffic, releases, rollback safety |
| **Incident** | Lifecycle coordinating impact resolution | `INC-1042` with owner, timeline, status |
| **Post-incident review** | Learn from incidents and improve systems | Tune alerts, instrument queue age, update runbooks |

Not every alert warrants creating an incident or waking an on-call engineer. Rising CPU in staging may belong in a backlog; production payment errors affecting users for several minutes may require immediate action.

### 1.1. From Detection to Verified Resolution

~~~mermaid
flowchart LR
    A["Telemetry: SLI, logs, traces, resource health"] --> B["Alert evaluation"]
    B --> C["Enrich service, env, owner, runbook"]
    C --> D["Group / deduplicate / prioritize"]
    D --> E["Notify current on-call"]
    E --> F["Triage using context + runbook"]
    F --> G["Mitigate via authorized action"]
    G --> H["Verify user-facing recovery"]
    H --> I["Resolve + capture learning"]
~~~

The final question in the chain is not “did the alert turn off?”, but **has user impact been resolved, and what evidence confirms it?** An alert clearing because metrics disappeared could be lost telemetry, not a healthy service.

## 2. Four Principles of Contextual Alerting

1. **Actionable:** recipients understand the symptom, impact, priority, and sensible first step.
2. **Right owner:** alerts use verified service identity and environment to resolve the current owner/on-call rather than trusting arbitrary team strings inside telemetry.
3. **Accessible evidence:** dashboards, logs, traces, deployments, and runbooks link to matching time ranges, services, and viewer permissions.
4. **Secure by design:** opening an alert grants no extra permissions; every remediation action still validates IAM, policies, state, and postconditions server-side.

| Context-Poor Alert | Context-Rich Alert |
|---|---|
| “CPU > 90%” | “High HTTP latency SLO burn in production, CPU throttling rising on workload X; check pools and recent deploys” |
| “Something failed” | “`FAILED` job rate rising on action `database.provision`, affecting 12 pending requests” |
| “Critical” with no reason | “SEV-2: Payment request error rate exceeded threshold across two windows; runbook `billing-payment-errors`” |
| Link to monitoring homepage | Deep links scoped by service, environment, time range, and route |
| Sent to general team chat | Routed to valid on-call with fallback escalation |
| States “Run restart now” | Guides pre/post checks; remediation runs via authorized, audited workflows |

**Context does not mean stuffing entire logs and traces into messages.** Notifications should stay concise, carrying **shareable metadata** and links to authenticated interfaces for sensitive details.

## 3. Using the Service Catalog as the Correlation Hub

An alert may originate from an HTTP service, Kubernetes, a database, a Collector, or an external synthetic probe. To route accurately, the IDP must map each to a service catalog entity.

### 3.1. Identifiers Should Be Stable

| Logical Field | Example | Authoritative Source | Used For |
|---|---|---|---|
| `catalogEntityId` | `svc_billing_01` | Service catalog | Durable correlation of data and owners |
| `service.name` | `billing-api` | Verified template/deployment | Search and identification |
| `service.namespace` | `payments` | Catalog/deployment | Disambiguating identical names |
| `deployment.environment.name` | `production` | Deployment target | Impact classification |
| `component` | `http-api` or `invoice-worker` | Workload registry | Selecting the right runbook |
| `tenantId` | `org-retail-01` | Trusted admission/identity | Permission and data isolation |
| `clusterId` | `cluster-east-1` | Orchestrator | Resource drill-down |
| `ownerTeamId` | `team-payments` | Current catalog | Routing and escalation |
| `onCallPolicyRef` | `oncall://payments-primary` | Catalog/on-call service | Resolving active responder |
| `runbookRef` | `docs://billing/latency` | Catalog/alert registry | Failure-specific guidance |

`catalogEntityId`, `tenantId`, `ownerTeamId`, and `component` may be **internal custom attributes** and must not be labeled standard OpenTelemetry semantic conventions. Self-reported owner fields emitted by apps **cannot serve as authorization proof or tenant selectors**.

### 3.2. Notification Target Differs from Ownership Identity

A service may have a product owner, budget owner, data owner, and **operational owner**. Production incident alerts must go to operational on-call rather than spamming everyone who approved resource spend.

For instance, a self-service database creation step runs via Platform Team workers, while the provisioned database belongs to `team-payments`. Failures during provisioning may route to **Platform provisioning on-call**, whereas slow queries on the running database route to the **service/database operations owner**, per the RACI published in the catalog.

### 3.3. Handling Ownership Changes

When `billing-api` transfers from `team-payments` to `team-revenue`:

- Keep `catalogEntityId` unchanged so metric/trace history stays intact.
- Route **new alerts** via the current owner/on-call.
- Preserve ownership history for investigating incidents prior to transfer.
- Do not rewrite historical alert events to the new owner.
- If the resolver finds no owner, route to **fallback triage** with `OWNER_UNRESOLVED` and raise a governance finding; never silently drop alerts.

## 4. Architecture from Telemetry to Contextual Runbooks

~~~mermaid
flowchart TD
    A["Application / edge / worker / database / collector"] --> B["Metrics + logs + traces backends"]
    B --> C["Alert evaluator: rules / SLO / synthetic"]
    C --> D["Alert normalizer + dedup"]
    E["Catalog: service ID, environment, owner"] --> F["Context resolver"]
    G["IAM + runbook registry + on-call schedule"] --> F
    D --> F
    F --> H["Routing / escalation / notification"]
    H --> I["Portal / CLI / on-call tool"]
    I --> J["Runbook view + scoped dashboard/log/trace links"]
    J --> K["Optional self-service remediation API"]
    K --> L["Authorization + policy + approval + audit"]
    L --> M["Worker executes safe action"]
    M --> N["Verify SLI + incident state"]
    N --> O["Post-incident feedback to catalog/runbooks"]
~~~

The diagram separates three planes:

- **Data plane:** generates and stores telemetry.
- **Control plane:** catalog, IAM, on-call schedules, runbook registry, and policies.
- **Operation plane:** alert evaluation, grouping, notification, triage, remediation, and incident lifecycle.

Avoid calling the service catalog on the **hot path of every HTTP request** just to look up owners. The context resolver can use versioned, TTL-bounded caches/read models combined with live re-validation before sensitive actions.

### 4.1. Information-Loss Boundaries to Prevent

| Boundary | Common Failure | Safeguard |
|---|---|---|
| Instrumentation → backend | Missing service/env, bad labels | Telemetry contracts and post-deploy validation |
| Backend → alert evaluator | Wrong metric name, No Data | Contract tests and missing-data semantics |
| Evaluator → normalizer | Duplicates/replays/out-of-order | Fingerprints, event IDs, versions/sequences |
| Normalizer → catalog resolver | Renamed service, stale owner | Durable catalog ID, ownership history |
| Resolver → notification | Secret-leaking links, wrong recipient | Scoped links and RBAC, minimal payloads |
| Notification → runbook | Runbook mismatches error/version | Runbook registry keyed by alert type/profile |
| Runbook → remediation | Dangerous commands run unchecked | Self-service APIs with IAM, guardrails, audits |
| Remediation → incident close | Alert clears while users still fail | Verify SLI/synthetic/business outcomes |

## 5. Selecting Alerts: Prioritize Impact and Actionability

Not every metric deserves a paging alert. Categorize signals by **impact, urgency, and practical action**.

| Category | Scenario | Handling |
|---|---|---|
| **User-facing SLO** | Error budget burn, latency/freshness breaching target | Page when rapid response is truly needed |
| **Business critical** | Transactions failing, data corrupted, missed deadlines | Page/ticket based on business impact |
| **Dependency** | Database pool exhausted, rising queue age | Investigate or early warning; severity by impact |
| **Resource capacity** | Disk filling, sustained CPU throttling | Capacity action based on runway, not blind paging |
| **Platform infrastructure** | Telemetry gateway or control plane unavailable | Route to platform operations team |
| **Security/guardrail** | IAM/admission anomalies, out-of-scope workloads | Route to security or platform workflows |
| **Telemetry missing** | Metric/trace/log pipeline broken | Declare observability loss; never assume service health |
| **Development/staging** | Synthetic test or deployment regression | Notify change author; no production paging by default |

### 5.1. Separating “Page,” “Ticket,” and “Informational”

- **Page:** requires an authorized responder immediately to curb major impact or imminent risk.
- **Ticket:** requires planned work without waking someone up off-hours.
- **Informational:** provides context—deploys, owner transfers, recoveries; often needs no separate notification.

Every paging alert must answer: **If the recipient wakes up right now, what valid, helpful action can they take?** If none, revisit the rule, severity, or runbook.

### 5.2. Severity Needs Shared Semantics

A system might use `SEV-1` through `SEV-4` or another scale. Example conceptual model:

| Level | Characteristics | Action |
|---|---|---|
| **SEV-1** | Widespread impact or severe risk to core functionality | Emergency incident, multi-team coordination |
| **SEV-2** | Significant degradation in production or key flows | Page on-call, targeted triage |
| **SEV-3** | Limited impact or risk needing timely attention | Ticket/on-call per policy |
| **SEV-4** | Informational anomaly, no immediate action | Dashboard/backlog, no page |

This is not a universal standard; **thresholds must be defined by organizational impact and urgency**, never inferred solely from `environment=production` or a CPU number.

## 6. SLOs and Error Budgets: Turning “Red Lines” into Wake-Worthy Signals

A rule like “HTTP 5xx > 1% for 1 minute” fires constantly during low traffic while missing critical issues confined to a smaller subset of requests. With **Service Level Indicators (SLIs)** and **Service Level Objectives (SLOs)**, alerts can track **error budget consumption**.

### 6.1. Define the SLI First

Example for production `billing-api`:

~~~text
Eligible request:
  HTTP requests to user-facing routes,
  excluding test/health-check traffic per published policy.

Good request:
  Eligible request completing per contract,
  without system failures and within latency threshold when measuring latency SLI.

Availability SLI:
  good eligible requests / all eligible requests

SLO:
  99.9% availability over a 28-day window (illustrative).
Error budget:
  0.1% of eligible requests may fail to meet the bar within the window.
~~~

If errors hit 1% against a hypothetical 99.9% SLO, budget burn runs **10x** faster than uniform consumption across the same population. That is the core idea of **burn rate**. Not every 4xx is an error, and `202 Accepted` does not equal business completion for an async workflow.

### 6.2. Multiple Windows Reduce Noise

| Observation | Sensible Decision |
|---|---|
| Very brief error spike on low traffic | Monitor/notify; probably do not page |
| Sustained high errors across short and long windows | Page based on SLO burn |
| Latency rises while request volume is low | Check sample size and synthetic probes |
| High CPU while SLI holds | Capacity warning rather than page |
| Zero traffic while black-box probe fails | Investigate edge, DNS, gateway |
| Metrics vanish post-deploy | Telemetry outage; never turn into “0 errors” |

**Multi-window burn-rate alerts** combine short and long durations to cut noise, yet thresholds must align with SLOs, traffic, and response goals. Never copy burn-rate constants across services without validating request counts and impact.

## 7. Example Rules and PromQL: Keeping Schemas Controlled

Suppose the IDP exports an illustrative counter:

~~~text
idp_http_requests_total{
  catalog_entity_id,
  environment,
  eligible,
  outcome
}
~~~

`eligible` takes `true/false` and `outcome` takes `good/bad` per the defined SLI. This is a **hypothetical internal metrics contract**, not fixed OpenTelemetry/Prometheus names. Production setups require aligned instrumentation, exporter mappings, retention, and query permissions.

### 7.1. 5-Minute Error Ratio

~~~promql
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production",
    eligible="true",
    outcome="bad"
  }[5m])
)
/
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production",
    eligible="true"
  }[5m])
)
~~~

Key caveats:

- `outcome=bad` represents a defined **subset** of eligible requests, not all HTTP 4xxs.
- A denominator of 0 or missing data makes division **undefined**; never auto-convert to 0% errors.
- Account for **sample volume**, tenant/scope labels, and whether the service actually receives traffic.
- Low-traffic services may need longer windows or supplemental synthetic/business SLIs.
- Alert rules must be tested for vanishing series, exporter renames, and sampling/aggregation changes.

### 7.2. Sketching a Multi-Window Burn Alert

With error budget fraction `0.001` for a 99.9% SLO, a conceptual rule might require **both** 5-minute and 1-hour burn rates to exceed a chosen threshold:

~~~text
burn_5m = error_ratio_5m / 0.001
burn_1h = error_ratio_1h / 0.001

IF burn_5m > selected_fast_burn_threshold
AND burn_1h > selected_fast_burn_threshold
AND eligible_request_volume_is_meaningful
THEN enter PENDING, evaluate for configured hold time
ELSE remain healthy or show INSUFFICIENT_DATA
~~~

A real implementation must specify exact `hold time`, recording rules, evaluation intervals, missing-data states, grouping, and SLI type rather than dropping pseudocode straight into production.

### 7.3. Alert Rules by Workload Type

| Profile | Primary Alerts | Matching Runbooks |
|---|---|---|
| `http-service` | Availability/latency burn, synthetic fail | `http-errors`, `http-latency`, `edge-outage` |
| `background-worker` | Terminal job failures, queue age past deadline | `job-failures`, `queue-backlog` |
| `scheduled-job` | Missed schedule, stale data | `batch-freshness` |
| `provisioning-workflow` | Provisioning failures or stuck past SLA | `provisioning-failure`, `stuck-request` |
| `telemetry-pipeline` | Collector drops/export failures/no data | `otel-pipeline-degraded` |
| `database-dependency` | Pool wait, query errors, storage saturation | `db-connection-saturation` |

Never apply an “HTTP requests == 0” alert to a batch service that only runs at night. **The workload profile defines normal behavior**, including how absent data is interpreted.

## 8. Metadata Contract for an Actionable Alert

An alert must carry enough data to identify **target, symptom, impact, timing, evidence, and guidance**.

| Group | Illustrative Fields | Role |
|---|---|---|
| **Identity** | `alertRuleId`, `alertInstanceId`, `fingerprint` | Identify rule and deduplicate instances |
| **Scope** | `tenantId`, `catalogEntityId`, `environment`, `component` | Route to right service/workload |
| **Time** | `startsAt`, `observedAt`, `lastEvaluatedAt`, `endsAt` | Incident window and freshness |
| **Severity/impact** | `severity`, `symptom`, `sloRef`, `burnRate` | Explain why response is needed |
| **Metric context** | `window`, `threshold`, `observedValue`, `sampleCount` | Show sufficient evidence |
| **Ownership** | `ownerResolutionRef`, `onCallPolicyRef` | Reach current responder |
| **Evidence** | `dashboardRef`, `logsRef`, `traceSearchRef`, `deployRef` | Bridge from alert to diagnosis |
| **Guidance** | `runbookRef`, `runbookVersion`, `firstSafeStep` | Point to right procedure |
| **History** | `incidentId`, `relatedAlertRefs`, `correlationId` | Correlate incidents and coordinate |

### 8.1. Illustrative JSON Envelope

~~~json
{
  "alertRuleId": "http.high-error-budget-burn.v2",
  "alertInstanceId": "alrt_2042_1",
  "fingerprint": "fp_billing_prod_highburn",
  "state": "FIRING",
  "severity": "SEV-2",
  "scope": {
    "tenantId": "org-retail-01",
    "catalogEntityId": "svc_billing_01",
    "serviceName": "billing-api",
    "environment": "production",
    "component": "http-api"
  },
  "condition": {
    "reasonCode": "AVAILABILITY_BURN_RATE",
    "sloRef": "slo://svc_billing_01/prod/availability",
    "evaluationWindow": "1h",
    "observedValue": 13.4,
    "unit": "burn_rate_multiplier",
    "threshold": 10,
    "sampleCount": 34000
  },
  "times": {
    "startsAt": "2026-12-01T09:00:00Z",
    "lastEvaluatedAt": "2026-12-01T09:06:00Z"
  },
  "guidance": {
    "runbookRef": "runbook://http/high-error-budget-burn/v2",
    "firstSafeStep": "Inspect route/region breakdown and latest deployment."
  },
  "links": {
    "dashboardRef": "dashboard://svc_billing_01/prod",
    "logsRef": "logs://svc_billing_01/prod",
    "tracesRef": "traces://svc_billing_01/prod"
  },
  "ownerResolutionRef": "oncall://service/svc_billing_01/prod"
}
~~~

This is a **conceptual schema**. `observedValue` and `threshold` illustrate a burn-rate value, not a backend's exact statistical formula. Fields such as incident priority may be confirmed after triage rather than dictated solely by the alert.

### 8.2. Labels vs. Annotations

In Prometheus-compatible ecosystems, configs distinguish **labels** (used for identity/grouping/routing) from **annotations** (holding descriptions/links). Practical rules:

- Labels must have bounded, stable, meaningful values such as `service_id`, `environment`, `severity`, and `rule_id`.
- Never use `trace_id`, `request_id`, raw error text, dynamic timestamps, or dynamic URLs as labels.
- Filtered dashboard links, runbook refs, symptom summaries, descriptions, and reason codes fit in annotations/notification payloads.
- **Never put secrets or raw log contents in annotations**; downstream systems may log and broadcast them.

The `fingerprint` computed from stable labels must be deterministic: churning dynamic labels fractures a single incident into dozens of alert instances.

## 9. Routing and Escalation: Right Person, Right Time

Routing should rely on **catalog service ID, environment, alert category, severity, and current owner/on-call**. Telemetry emitters must never be allowed to set `sendTo=team-admin` to divert alerts to another tenant.

### 9.1. Illustrative Routing Matrix

| Alert | Environment | Accountable Team | Channel |
|---|---|---|---|
| HTTP SLO burn on `billing-api` | Production | `billing-api` service on-call | Page when criteria met |
| HTTP regression | Staging | Owner/deployer | Chat/ticket |
| Provisioning worker stuck | Platform control plane | Platform provisioning on-call | Page/ticket by impact |
| Collector export errors | Shared observability | Platform observability on-call | Page on broad loss |
| Managed DB storage pressure | Production | DB operations/service owner per RACI | Early warning and escalation |
| Preview TTL expiring | Preview | Requester/owner per policy | Informational, no page |
| Unresolved owner | Any | Accountable fallback triage | Ticket/metadata governance alert |

### 9.2. Fallbacks and Handovers

- No on-call found → route to the **published fallback triage** and emit an `ONCALL_RESOLUTION_FAILED` finding.
- On-call unresponsive within SLA → escalate along the schedule/chain without broadcasting endlessly.
- Multi-team alert → assign an **incident coordinator** instead of two teams running conflicting mitigations.
- Service changes owner → new alerts route via current ownership; open incidents follow clear handover procedures.
- On-call system temporarily unavailable → bounded notification retries, fallback channels, and delivery auditing.

Never rely on actors knowing secret URLs or personal emails to read alerts. View access to dashboards/logs/traces is still checked upon opening.

## 10. Grouping, Deduplication, and Preventing Alert Storms

A database outage can cause 40 pods across 12 services to emit timeouts simultaneously. Firing 480 separate messages does not help pinpoint the root cause.

### 10.1. Choose Semantically Meaningful Grouping Keys

| Grouping Key | Suitable For | Risk |
|---|---|---|
| `serviceId + environment + ruleId` | Triaging one symptom on one service | Multiple services may share a broken dependency |
| `sharedDependencyId + region + incidentCategory` | Shared infrastructure incidents | Requires trustworthy dependency evidence |
| `deploymentId + anomalyType` | Rollout regressions | Rapidly changing deploy IDs split groups easily |
| `tenant + environment + severity` | Coordination summaries | Can over-group and hide actionable detail |

Store **alert instances** and **notification groups** separately. One incident can encompass multiple alert groups, while temporal proximity alone never proves a shared root cause.

### 10.2. Deduplication and State Transitions

- **Stable fingerprint:** same rule, service, environment, and fixed label set map to the same instance per contract.
- **Event ID:** prevents duplicate processing on queue/webhook retries.
- **States:** distinguish `PENDING`, `FIRING`, `ACKNOWLEDGED`, and `RESOLVED` per your tool's model; `ACKNOWLEDGED` typically lives in incident/on-call workflows rather than Prometheus alert states.
- **Notification grouping:** batch or silence safely during active investigation without deleting new alert evidence.
- **Repeat interval:** re-notify purposefully when unacknowledged or worsening—never spam.
- **Auto-resolution:** must account for missing data, SLI health, or synthetic checks; vanishing metrics never imply recovery.

### 10.3. Correlation Must Not Blur Accountability

If 10 services fail when a shared database goes down, the root cause may belong to the Database Platform. Still, each service team retains **responsibility for confirming user impact and safe workarounds**. Incident correlation should display affected services, shared dependencies, and respective owners without dumping everything onto one team based on an unproven guess.

## 11. Runbooks Must Address a Concrete Scenario

A runbook should never be a wiki stub saying “Check logs and restart if needed.” A **contextual response guide** should contain:

1. **Trigger conditions:** which alerts/rules/profiles and environments apply.
2. **Impact:** which users or business flows may be affected.
3. **Permissions and roles:** who can view evidence and who can run mitigations.
4. **Initial safety checks:** confirm service, environment, time window, and freshness.
5. **Decision tree:** if symptom A, inspect B; if C, take branch D.
6. **Mitigation actions:** valid steps with preconditions, impact, rollback, or compensation.
7. **Postcondition verification:** SLI, synthetic transactions, terminal job status, resource health.
8. **Escalation:** whom to contact if permissions are missing, data is absent, or deadlines pass.
9. **Recorded evidence:** correlation/incident ID, attempted changes, results, timeline.
10. **Owner and review date:** versioned document tested and reviewed after changes.

### 11.1. Recommended Runbook Structure

| Section | Required Content |
|---|---|
| **Summary** | Why the alert fired, impact, trigger criteria |
| **Applicability** | Service profile, environment, rule ID, versions |
| **Access requirements** | Required roles and safe permission request path |
| **Fast triage** | First 3–5 minutes of checks |
| **Decision tree** | Evidence-driven hypothesis branches |
| **Mitigation options** | Authorized actions, risks, constraints |
| **Verification** | User/SLI and resource postconditions |
| **Escalation** | Owner, shared dependency team, incident commander |
| **Recovery/cleanup** | Confirm clean state and residual impacts |
| **Post-incident** | Alert/runbook updates and long-term fixes |

### 11.2. A Decision-Tree Runbook

~~~mermaid
flowchart TD
    A["Alert: HTTP availability burn in production"] --> B{"Fresh telemetry + eligible traffic?"}
    B -->|No| C["Check ingest / synthetic / gateway"]
    B -->|Yes| D["Filter route, region, version, and time"]
    D --> E{"Errors began right after deploy?"}
    E -->|Yes| F["Inspect release; evaluate controlled rollback"]
    E -->|No or unclear| G["Open traces/logs, inspect dependencies"]
    G --> H{"Pool/DB/queue saturation?"}
    H -->|Yes| I["Coordinate with dependency owner; reduce load safely"]
    H -->|No| J["Investigate logic, DNS/edge, auth, and data"]
    F --> K["Verify SLI/synthetic recovery"]
    I --> K
    J --> K
    C --> L["Separate telemetry outage from service outage"]
    L --> K
    K --> M{"User impact resolved?"}
    M -->|Yes| N["Resolve + record evidence"]
    M -->|No| O["Escalate / incident coordination"]
~~~

Decision trees help responders **form hypotheses and gather evidence**, rather than pretending to auto-diagnose root causes. When data is uncertain, runbooks must explicitly allow *unknown* instead of pushing responders down risky branches.

## 12. Versioned Runbook Metadata

For portals and CLIs to select the right guide, runbooks need machine-readable metadata alongside readable Markdown.

~~~yaml
# Conceptual front matter, not a universal schema for all runbook registries.
runbook:
  id: http-high-error-budget-burn
  version: 2
  title: "Handle HTTP error rate burning error budget"
  ownerTeamId: team-platform-observability
  appliesTo:
    alertRuleIds:
      - http.high-error-budget-burn.v2
    workloadProfiles:
      - http-service
    environments:
      - staging
      - production
  parameters:
    - catalogEntityId
    - environment
    - startsAt
    - dashboardRef
    - logsRef
    - traceSearchRef
  access:
    readPolicy: service-observability-reader
    executeRemediationSeparately: true
  guidance:
    firstSafeStep: "Verify user impact and sample volume."
    onMissingData: "Open telemetry pipeline health."
    onUnknownOwner: "Escalate platform triage."
  review:
    reviewedAt: "2026-11-15"
    owner: platform-observability
    changePolicy: reviewed-pull-request
~~~

Bind runbooks to **rule IDs, workload profiles, and failure categories**, not just service names. An HTTP service can share a standard 5xx runbook while domain specifics like payment correctness live in service-team extensions.

### 12.1. Avoid Hard-Coding Responders in Runbooks

Do not write “Call Bob at 555-0199” as the sole contact. On-call rotations shift constantly; runbooks should reference a **dynamic on-call policy ref** with escalation fallbacks. Keep document ownership separate from the active on-call responder.

### 12.2. Documentation Must Be Tested

- Dashboard/log/trace links open with the right scope without exposing unauthorized data.
- Sample commands match current runtime/tool versions.
- Impactful steps clearly flag risks/permissions and support dry runs where possible.
- Runbooks link to sample alerts/incidents and owners.
- When releases, templates, or metric names change, contract tests catch broken links/queries.
- After incidents, update failure modes and confirm the runbook remained helpful.

## 13. Safe Deep Links: Preserving Context Without Implicit Authorization

A useful notification typically carries **three links**: service dashboard, log search, and trace search—all matching the alert's scope and timeframe.

### 13.1. Parameters Safe to Pass

| Parameter | Source | Notes |
|---|---|---|
| `catalogEntityId` | Trusted catalog mapping | Never use as an access token |
| `environment` | Verified deployment/alert scope | Prevents mixing staging and production |
| `startsAt`, `endsAt` | Alert evaluation/time window | Add buffer before/after event for triage |
| `routeTemplate` | Bounded contract label | Never pass raw URLs containing user IDs |
| `errorCode` | Standardized code | Never pass exception payloads |
| `traceId` | Format-validated trace ID from trusted telemetry | Still requires view authorization |
| `deploymentId` | Verified deployment record | Opens release diff when helpful |

### 13.2. Scoped Links Without Embedded Credentials

Example internal link:

~~~text
https://idp.example.internal/services/svc_billing_01/observability
  ?environment=production
  &from=2026-12-01T08%3A55%3A00Z
  &to=2026-12-01T09%3A15%3A00Z
  &view=errors
~~~

This URL is illustrative; production systems need proper encoding, controlled domains, and parameter validation.

**Never place access tokens, API keys, cookies, or secrets in URLs.** Viewers must authenticate; the backend checks permissions for the service/tenant/environment/logs/traces. Even someone authorized to view aggregate metrics may need a separate role for logs or traces containing sensitive fields.

### 13.3. Preventing Leaks Through Notifications/Chat

- Notifications carry **summary, severity, service/environment, owner, timestamps, and links**—not raw request bodies or secret-laden stack traces.
- If chat/email includes broader audiences, send only permitted metadata; details stay behind IDP authentication.
- Never let a chat system authorize approvals or trigger remediation simply because someone clicked a button.
- Guard URLs against open redirects to attacker-chosen domains.
- Validate alert payloads and sanitize/escape rendered annotations to prevent injection.

### 13.4. When the On-Call Lacks Permissions

Notifications should guide responders to **request permissions per policy or escalate to an authorized operator**, never suggest sharing admin accounts. Temporary time-bounded access can be offered if supported and audited under a proper approval workflow.

## 14. Interactive Runbooks and Self-Service APIs: Guardrailed Actions

Runbooks may propose **restarting workloads**, **rolling back releases**, **throttling concurrency**, **shifting traffic**, **increasing quotas**, or **cleaning up half-provisioned resources**. These are impactful operations, not passive reading, and require dedicated controls.

### 14.1. Never Turn a “Remediate” Link into Direct Execution Authority

| Step | Requirement |
|---|---|
| **Action selection** | Runbooks list only catalog/Platform-approved actions |
| **Target identification** | Service/resource ID from trusted sources; exact environment |
| **Actor authentication** | Valid human/workload identity and session |
| **Authorization** | Permissions checked per action, service, environment, and time |
| **Policy/admission** | Guardrails, quotas, approvals if required, blast radius |
| **Preview/dry-run** | Expected impact and safety preconditions where supported |
| **Execution** | Job ID, idempotency, timeouts, safe cancellation/compensation |
| **Verification** | Technical postconditions and user-facing SLIs |
| **Audit** | Actor, reason, incident ID, approval, executor, and resource |

Permission to **read a runbook** does not grant permission to **roll back production**. Nor should the alert processor hold admin credentials capable of running arbitrary remedial scripts.

### 14.2. Example Guardrailed Remediation API

~~~http
POST /v1/actions/deployment.rollback/requests
Authorization: Bearer <operator-access-token>
Idempotency-Key: d7c1c84e-cb91-47c8-90f5-9b3e84b29937
Content-Type: application/json

{
  "serviceId": "svc_billing_01",
  "environment": "production",
  "deploymentId": "deploy_2042",
  "targetVersion": "2.4.0",
  "incidentId": "inc_1042",
  "reasonCode": "MITIGATE_HTTP_ERROR_BURN"
}
~~~

The server must **verify** that `targetVersion` is safe to roll back to, the actor is authorized, blast radius is acceptable, and production policies pass. If approval is required, return `PENDING_APPROVAL`; never equate HTTP `202 Accepted` with a completed rollback.

~~~json
{
  "requestId": "req_remediate_2042",
  "status": "PENDING_APPROVAL",
  "incidentId": "inc_1042",
  "actionId": "deployment.rollback",
  "statusUrl": "/v1/requests/req_remediate_2042"
}
~~~

Not every rule needs auto-remediation. For many failures, **gathering evidence and handing off to an authorized human** is the safest path, especially when data loss or shared dependencies are at risk.

### 14.3. Conditional Automation

Actions **proven safe, narrowly scoped, and reversible** may be automated, provided they enforce:

- Preconditions evaluated against live state and policy.
- Rate limits, concurrency guards, and maximum execution caps.
- Idempotency and postcondition verification.
- Circuit breakers to prevent “alert → auto-fix → alert” loops.
- Automatic halt/escalation when conditions turn uncertain.
- Auditing of actors, executors, and automation policies.

**Never automate broad deletions, data rollbacks, or permission revocations** purely because an alert entered `FIRING`.

## 15. Incident Lifecycle: From Receiving an Alert to Verifying Recovery

Alerts and incidents are related yet distinct objects. One incident can absorb multiple alerts, and an alert can clear before root causes are resolved.

~~~mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> ACKNOWLEDGED: On-call accepts
    DETECTED --> ESCALATED: Ack timeout / no owner
    ACKNOWLEDGED --> TRIAGING: Evidence reviewed
    ESCALATED --> TRIAGING: Incident coordinator assigned
    TRIAGING --> MITIGATING: Safe plan selected
    TRIAGING --> ESCALATED: Scope/authority insufficient
    MITIGATING --> VERIFYING: Action finished or effect stabilized
    VERIFYING --> MITIGATING: SLI not recovered
    VERIFYING --> RESOLVED: User-facing recovery verified
    RESOLVED --> REVIEWING: Post-incident work
    REVIEWING --> CLOSED: Findings and follow-up recorded
    CLOSED --> [*]
~~~

**Illustrative state machine**; real systems may include `MONITORING`, `REOPENED`, and severity-specific workflows.

### 15.1. Who Is the Actor at Each Step?

| Event | Actor or Source | Evidence |
|---|---|---|
| Alert fired | Alert evaluator | Rule/version, measured data, time window |
| Notification sent | Routing service | Recipient policy, delivery result |
| Alert acknowledged | Authenticated on-call user | Actor, timestamp, on-call team |
| Incident assigned/escalated | Incident manager/authorized role | Owner, severity, reason |
| Remediation requested | Operator or automation identity | Request ID, actor, target, policy |
| Remediation executed | Worker/cloud principal | Job/step, provider operation ID |
| User impact recovered | SLI/synthetic/business checks | Verification window, telemetry status |
| Incident resolved | Authorized incident owner | Decision, outcome, remaining follow-ups |

Never rewrite alert history to swap “acknowledged” for “resolved” or claim a requester directly called cloud APIs when a worker executed the job. Audits must connect requester, approver (if any), and executor.

### 15.2. Avoid Closing Incidents Because Metrics Disappeared

If an exporter breaks, error ratios can flip to `No Data`; alerts might clear because evaluation fails, yet **there is no proof the service recovered**. Runbooks must verify:

1. Is telemetry fresh and trustworthy?
2. Are eligible traffic and probes still running?
3. Has the user-facing SLI returned to target for an appropriate window?
4. Have business outcomes and user impact normalized?
5. Are any cleanup tasks pending with clear owners?

## 16. End-to-End Example: HTTP Latency Spikes While CPU Stays Green

Suppose at **09:00 UTC**, production users hit slowness on `billing-api`. Pods remain `4/4 Ready` and CPU sits near 24%, while p95 latency jumps to 1.8 seconds and errors climb. Several traces reveal heavy wait times on the PostgreSQL connection pool.

### 16.1. Contextual Notification

~~~text
SEV-2 | HTTP availability/latency impact
Service: billing-api (svc_billing_01)
Environment: production
Owner: Payments on-call (resolved from catalog)
Started: 2026-12-01 09:00 UTC
Symptom: SLO burn elevated; POST /invoices/{invoiceId}/pay is affected
Evidence: elevated DB connection-pool wait; app CPU not saturated
Change context: deployment deploy_2042 at 08:55 UTC
Runbook: http-high-error-budget-burn/v2
Links: service dashboard | filtered logs | trace search | recent deployments
First safe step: verify eligible traffic and route/region breakdown
Incident: inc_1042
~~~

Payload values are hypothetical to show structure; evidence such as `DB connection-pool wait` should be framed as an **investigation hypothesis**, not a confirmed root cause.

### 16.2. Sensible Response Timeline

| Time | Action | Evidence / Decision |
|---|---|---|
| 09:01 | On-call receives alert and opens dashboard | Confirmed service/env, time range, rule, SLO |
| 09:02 | Inspects request volume/route/version | Errors concentrated on payment route and new release |
| 09:03 | Opens correlated traces/logs | Pool acquisition wait elevated; no secrets in logs |
| 09:04 | Cross-checks DB connections and deploy diff | Identifies suspected pool configuration change |
| 09:05 | Evaluates rollback or concurrency reduction with service owner | Checks permissions, blast radius, data, preconditions |
| 09:06 | Submits guardrailed remediation request via API | Receives request/job ID, tracks progress |
| 09:08 | Verifies SLI/synthetic/queue age | Impact subsides with no new regression |
| 09:12 | Moves incident to review | Records evidence, actions, follow-ups |
| Post-incident | Improves config tests and runbook | Prevents recurrence and speeds future triage |

### 16.3. Reverse Case: High CPU While SLIs Hold

If CPU hits 90% during batch traffic while error ratios and latency stay within SLO, the runbook steers toward **capacity assessment** instead of paging a payment outage. Initial checks examine throttling, headroom, queue backlog, time to deadline, scaling plans, and cross-tenant impact. Poor resource health is **evidence of risk**, not automatically a customer outage.

## 17. Alerts and Runbooks for IDP Self-Service Workflows

An IDP does not only run developer applications; the platform itself runs **request workflows** like namespace creation, database provisioning, repo scaffolding, and deployments.

A call to `POST /v1/actions/database.provision/requests` may return HTTP `202 Accepted`, while the post-approval job runs asynchronously and can fail. Therefore, alerts differ from the intake API's HTTP SLO.

| Symptom | SLI / Metric | Runbook / Owner |
|---|---|---|
| Request awaits approval past SLA | `approvalDueAt`, pending age | Approval workflow/responsible team |
| Queued too long without worker pickup | Oldest queue age, executor capacity | Platform workflow on-call |
| Provider returns quota/rate limit | Provider error codes/attempts | Platform capacity/provider triage |
| Resource provisioned but catalog out of sync | Reconciliation mismatch | Catalog provisioning runbook |
| Compensation failed, orphan resource left | `cleanupStatus=NEEDS_ATTENTION` | Platform cleanup operator |
| Approval evidence missing/policy changed | Admission revalidation denied | IAM/policy owner |
| Users cannot check progress | Status API/portal outage | IDP API on-call |

### 17.1. Runbooks Should Link to Request IDs and True State

A `provisioning-job-stuck` alert needs `requestId` and `jobId` in **authorized audits/logs/traces or investigation metadata**, **without putting request IDs into high-cardinality metric labels**. Group notifications can show affected request counts and filtered dashboard/query links without dumping all resource IDs into wide chat rooms.

Never convert `FAILED` into `CANCELLED` or declare cleanup finished while provider resources remain; runbooks must distinguish **job cancellation, compensation, and deprovisioning** per the request workflow contract.

## 18. Consistent Portal, CLI, API, and Notification Experience

One developer may receive an alert in chat and open the portal; an on-call may use the CLI; an incident manager uses the API. All interfaces must reflect the **same business truth and authorization policy**, regardless of presentation.

### 18.1. Role-Scoped Alert Query API

~~~http
GET /v1/alerts/alrt_2042_1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~json
{
  "alertId": "alrt_2042_1",
  "state": "FIRING",
  "severity": "SEV-2",
  "catalogEntityId": "svc_billing_01",
  "environment": "production",
  "symptom": "AVAILABILITY_BURN_RATE",
  "startsAt": "2026-12-01T09:00:00Z",
  "runbookRef": "runbook://http/high-error-budget-burn/v2",
  "links": {
    "dashboard": "/services/svc_billing_01/observability?environment=production",
    "history": "/v1/alerts/alrt_2042_1/events"
  }
}
~~~

This illustrative API returns an **actor-scoped projection**. Viewing an alert summary requires different permissions from reading raw logs/traces, incident notes, or remediation history. Clients cannot pass `role=platform-admin` in queries to escalate privileges.

### 18.2. CLI or Portal Triage Support

~~~text
$ idp alert get alrt_2042_1
Status: FIRING
Service: billing-api / production
Severity: SEV-2
Owner: Payments on-call
Runbook: http-high-error-budget-burn/v2
Evidence: https://idp.example.internal/services/svc_billing_01/observability

$ idp incident get inc_1042
Status: TRIAGING
Related alerts: alrt_2042_1
Next safe step: inspect route and dependency latency
~~~

Commands only illustrate UX, **not a claim of an existing implemented CLI**. Both Portal and CLI must fetch data from authorized APIs rather than making local cache decisions on ownership or remediation authority.

### 18.3. Acknowledge Is a State-Changing Command

~~~http
POST /v1/incidents/inc_1042/acknowledge
Authorization: Bearer <oncall-access-token>
Idempotency-Key: 4b6341da-54ea-442c-8c5c-4f0348072547
Content-Type: application/json

{
  "expectedVersion": 5,
  "note": "Acknowledged, investigating database dependency."
}
~~~

The backend authenticates the actor/on-call, validates status/version, and records an audit entry. If two responders acknowledge concurrently, use compare-and-swap or equivalent optimistic concurrency control. Retries with the same idempotency key should not trigger duplicate notifications.

## 19. Protecting Sensitive Data and Trust Boundaries

Alerts traverse multiple systems: metrics backends, alert managers, chat/email, incident tools, portals, and mobile push notifications. This forms a **high-risk data propagation chain**.

### 19.1. What Belongs in Notifications

**Usually helpful:** scoped service/tenant, environment, severity, rule ID, timestamps, symptom, aggregate impact level, owner, and authorized links.

**Never send directly:** tokens, secrets, raw log bodies, data-laden stack traces, unnecessary user/customer names, PII-bearing query strings, connection strings, or sensitive business payloads.

Even **internal resource IDs or paths** can be sensitive in multi-tenant organizations; apply projections tailored to each channel and audience.

### 19.2. Label Trustworthiness

- Routing tenant/service identities must come from trusted admission/deployment mappings, not self-reported OTel resource attributes alone.
- Alerts from unregistered workloads must route to **quarantine/triage**, never picking another service's on-call.
- `traceparent` headers or correlation IDs are never proof of caller permissions.
- Webhooks must verify origin, signatures/credentials, replay protection, and rate limits.
- Queue events can arrive duplicated or out of order; incident states need version guards.
- User-entered annotations must be escaped/sanitized on render to prevent injection.

### 19.3. Links Are Not Authorization

Knowing an `alertId`, `incidentId`, or `runbookRef` grants no permission to read logs or run actions. Every query validates object/tenant/role and environment; sharing links in chat only **points to a location**, never grants privilege.

## 20. Runbook-as-Code and Alert-as-Code Lifecycles

If a template scaffolds 100 services but requires hand-crafting alerts and runbooks for each, the IDP lacks sustainable self-service.

### 20.1. Telemetry Profiles Binding Default Rules and Runbooks

~~~yaml
# Conceptual platform registry pseudoconfiguration.
observabilityProfile:
  id: http-service-v2
  version: 2
  identity:
    source: verified-service-catalog
    required: [catalogEntityId, environment, workload]
  slo:
    owner: service-team
    objective: service-owned
    denominator: explicitly-defined-eligible-requests
  alerts:
    - ruleId: http.high-error-budget-burn.v2
      classification: user-impact
      runbookRef: runbook://http/high-error-budget-burn/v2
      routeBy: [catalogEntityId, environment, currentOnCall]
    - ruleId: http.telemetry-missing.v1
      classification: observability-quality
      runbookRef: runbook://otel/missing-telemetry/v1
      routeBy: [catalogEntityId, environment, platformTriage]
  links:
    dashboard: generated
    logs: generated
    traces: generated
  validation:
    - alertRuleQueriesExist
    - severityPolicyKnown
    - runbookLinkAccessible
    - onCallResolvable
    - noSecretInNotification
    - syntheticAlertAndDeliveryTest
~~~

This YAML is a **contract outline**, not validated Grafana, Alertmanager, or Prometheus configuration. Concrete tooling must define schemas, controllers/generators, write permissions, error messages, and migrations.

### 20.2. Rule and Runbook Release Pipeline

1. **Code review:** alert purpose, SLI, risks, runbook, owner, severity, and labels.
2. **Static validation:** schemas, rule syntax, metric names, label budgets, links, policies.
3. **Synthetic alert evaluation:** feed known traffic/error fixtures to test firing and resolution.
4. **Routing preview:** show who would receive alerts per current catalog/on-call without paging accidentally.
5. **Staging test:** verify notifications and runbooks against test workloads.
6. **Progressive rollout:** enable by service profile/cluster while monitoring noise and delivery.
7. **Feedback:** track false positives, missed incidents, runbook failures, and responder effort.
8. **Versioning/rollback:** preserve fallback to prior rule/runbook versions during metric mapping changes.

### 20.3. Prevent Uncontrolled Manual Sprawl

Teams may add domain-specific alerts via reviewed, budgeted extensions. Prevent “300 alerts per service” from copy-pasting templates or writing ad-hoc queries without clear actions. A good rule of thumb: **every paging alert needs an owner and a working runbook**.

## 21. Running Drills and Testing Actionability

A carefully written runbook can still fail due to outdated commands, 403 links, stale owners, or renamed metrics. Testing must **traverse the full journey: alert → recipient → guidance → evidence → decision**.

### 21.1. Alert-to-Runbook Correlation Test Matrix

| Scenario | Expected Outcome | What to Verify |
|---|---|---|
| Genuine error budget burn exceeds threshold | Rule fires over configured windows | Accurate SLI numerator/denominator |
| High CPU with stable user-facing SLI | No unwarranted user-impact page | Separate capacity policy |
| Async job `FAILED` after HTTP `202` | Provisioning alert fires on terminal outcome | Never equate API 202 with completion |
| Synthetic check fails before ingress | Routes to right edge/service owner | App 5xx metrics may stay flat |
| Collector loses data | Telemetry-degraded alert fires; incident does not auto-resolve | No Data semantics |
| App renames metric | Contract test catches breakage | Rules do not silently go mute |
| Production and staging share service name | Alerts stay isolated by environment | Routing and query scopes |
| Two tenants share `service.name` | No mixed alerts or data | Verified catalog ID/tenant |
| Service changes owner | New alerts route to current on-call | Owner resolution/history |
| No owner/on-call exists | Fallback triage receives alert + finding | Never drop alerts |
| Multiple pods of one service fail | Alerts group sensibly | No per-pod spam |
| Shared DB failure hits multiple services | Correlation and coordinator active while preserving per-service impact | Avoid unproven root-cause claims |
| Duplicate alert webhook delivery | Single incident update/notification per dedup policy | Fingerprint/eventId |
| Stale notification arrives post-resolution | Does not reopen resolved incident erroneously | Version/guards, event timestamps |
| Runbook URL changes | Link check fails or redirects/migrates cleanly | No dead links |
| Paged responder lacks log/trace access | Safe permission request/escalation path shown | No data leaked via notifications |
| Outsider knows alert ID | Backend denies out-of-scope query | Object-level authorization |
| Runbook proposes prod rollback | API checks authz/policy and target | Link never bypasses guardrails |
| Remediation request retried | Single workflow with same request ID | Idempotency |
| SLI appears green because telemetry died | Incident does not close on No Data | Independent checks |
| Concurrent incident acknowledgement | Exactly one valid transition succeeds | CAS/versioning and audit |
| Runbook relies on a sampled-out trace | Offers fallback via logs/metrics | Never treat missing trace as zero error |
| Alert involves sensitive request ID | Notification sends filtered summary only | Zero PII/secret leakage |
| Preview expires past TTL | No production paging; lifecycle-aware runbook | Workload and env classification |

### 21.2. Task-Based Developer Drills

A useful drill format:

~~~text
Scenario: a new deploy raises p95 latency,
request-error budget burn crosses threshold, CPU stays normal.

Participants receive only the standard notification.
They are not told the root cause upfront.

Observe:
  - Did they find the right service/environment?
  - Did they understand why they received the alert?
  - Could they open dashboards/logs/traces/runbooks?
  - Did they distinguish SLO impact from CPU capacity?
  - Did they form an evidence-backed hypothesis?
  - Did they know which actions need approval or escalation?
  - Did they verify SLI recovery after remediation?
~~~

The platform team should log **time to first evidence, navigation steps, 403 blockers, support questions asked, and wrong turns**. Use findings to improve alerts and runbooks—never as out-of-context individual performance scores.

## 22. Quality Metrics: Cut Time to Action, Not Just Alert Counts

Chasing “as few alerts as possible” tempts teams to disable vital signals. Measure **accuracy of detection, routing, and response**.

| Metric | Question |
|---|---|
| % paging alerts with valid service ID, env, owner, and runbook | Do notifications carry sufficient context? |
| % runbook links opening cleanly under recipient authz | Can responders actually use the guide? |
| % alerts routed to active on-call at fire time | Is catalog resolution accurate? |
| Time-to-acknowledge p50/p95 | Are recipients reached promptly? |
| Time-to-first-useful-diagnosis | How fast do responders reach an evidence-backed hypothesis? |
| Time-to-mitigation / user-impact recovery | When do users recover? |
| % alerts escalated due to missing permissions/owners | Are access boundaries causing bottlenecks? |
| Duplicate notifications per incident | Are grouping/dedup effective? |
| No-data or false-positive alert ratio | Are thresholds and data quality sound? |
| % major incidents lacking alerts before user reports | Are there detection blind spots? |
| % remediation actions with audits, outcomes, and verification | Are actions safe and traceable? |
| Unreviewed runbooks or broken links count | Is documentation decaying? |
| Developer/on-call satisfaction with notifications | Does it genuinely lower cognitive load? |
| Alert volume per service/profile and query cost | Are defaults sustainable? |

Evaluate metrics relative to service risk and profile; a quiet low-traffic service cannot be compared naively with a high-traffic gateway. Never turn on-call metrics into personal surveillance divorced from operational improvement.

## 23. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Alert says “critical” without service/env | Nowhere to start investigating | Mandatory metadata contract |
| Sending all alerts to one shared channel | Alert fatigue and diffused ownership | Catalog owner/on-call routing |
| Trusting app-sent owner labels for permissions | Spoofing/cross-tenant leakage | Trusted identity mappings |
| One CPU threshold paging every service | Constant non-user-impact pages | SLO/impact-based rules |
| Undefined SLI denominator | Invalid burn rates | Document eligible requests |
| Reporting 0 traffic as 0% error | Masks pre-app outages | No Data states and synthetic checks |
| Merging all services into one incident purely by timestamp | Obscures blast radius and real root cause | Evidence-based correlation |
| Adding trace ID to alert labels | Alert fingerprints churn constantly | Stable labels; trace links in annotations |
| Runbook instructs “restart immediately” | Can worsen outages | Triage, preconditions, guardrails, verification |
| Runbook links return 403 to responder | Slows mitigation | E2E role-based link testing |
| Chat notifications contain raw logs/credentials | Secret leaks | Minimal summaries, authenticated links |
| Treating acknowledgement as resolution | Impact persists | Separate ack, mitigation, and recovery |
| Auto-resolving alerts when metrics disappear | Masks telemetry outages | Data-quality alerts and validation |
| Auto-rolling back solely on rule firing | Uncontrolled production impact | IAM/approval/target guards |
| Owner changed while alerts go to old team | Unanswered incidents | Current owner resolver |
| Unversioned/unreviewed runbooks | Stale commands, broken queries | Runbook-as-code and contract tests |
| Treating 202 from provisioning API as done | Hides failed/stuck jobs | Terminal outcomes/time-to-ready |
| Not saving incident/remediation context | Unauditable, hard to improve | Event IDs, audits, job/request refs |
| Dashboards and alerts scoped to different environments | Misleading triage | Unified service/environment contract |
| Judging quality solely by alert volume | Encourages muting vital alerts | Measure detection, diagnosis, recovery, UX |

## 24. Checklist Before Releasing New Alerts and Runbooks

For a new IDP action or golden path, verify:

1. **Purpose:** does the alert drive a concrete action or decision?
2. **SLI/condition:** are data source, unit, denominator, time window, and No Data semantics defined?
3. **Urgency:** does page, ticket, or informational match impact and urgency?
4. **Identity:** are catalog entity, tenant, environment, and component sourced reliably?
5. **Owner:** who receives it, which rotation, fallback on resolver failure, and escalation on missed ack?
6. **Metadata:** does the alert carry symptom, `startsAt`, observed value, threshold, severity, and basic links?
7. **Grouping:** are fingerprints/labels stable, and are retries and alert storms handled?
8. **Runbook:** does it include fast triage, decision tree, safety checks, postconditions, escalation, and review date?
9. **Links:** do dashboard/log/trace/deploy links match the time range, scope, and access checks?
10. **Security:** are secrets, PII, and unnecessary internal data stripped from payloads/chat/webhooks?
11. **Remediation:** which actions run via self-service APIs; are IAM/policy/approval/compensation controls complete?
12. **Incident lifecycle:** is ack distinct from resolved, with user-facing recovery verification and audits?
13. **Operations:** are alert engine/on-call/chat outages, duplicate notifications, and ownership transfers tested?
14. **Maintainability:** are rule/runbook versions, metric mappings, ownership, and migrations managed as code?
15. **Developer experience:** can a newcomer understand the alert and reach a sensible first step without asking the Platform Team?

### Hands-On Exercise: From Alert to Action Across Preview and Production

The IDP provides golden paths for **“Create HTTP service,”** **“Create background worker,”** and **“Create preview environment.”** One logical service `billing-api` has a production API, an invoice worker, and two pull-request previews. All components use OpenTelemetry yet carry distinct SLOs and owners.

Address five scenarios:

**A — Production payment errors:** error budget burn spikes on `/invoices/{invoiceId}/pay`. Design an SLI-based alert, service/env/route scope, severity, on-call owner, log/trace deep links, and a runbook with the safest first check.

**B — Worker queue grows:** queue depth rises while age stays below deadline and job completion remains healthy. Distinguish a capacity warning from a paging alert, and define escalation criteria if end-to-end completion SLIs drop.

**C — Preview hits TTL:** a preview cleans up cleanly per policy, yet a “pod disappeared” alert fires. Propose workload-aware conditions and informational routing without paging production.

**D — Owner transfers while an alert is firing:** from `team-payments` to `team-revenue`. Design owner resolution, live incident handover, and historical audit preservation without rewriting past events.

**E — Notification recipient lacks log permissions:** keep sensitive details out of chat; provide authenticated permission-request or escalation links without suggesting shared admin tokens.

Deliverables should include: an **alert contract** covering identity, scope, symptom, severity, owner, time, evidence, and runbook; a **decision tree** for HTTP errors; a **routing matrix** for production/staging/preview; a guardrailed remediation API; and at least ten tests covering retries, stale owners, No Data, label spoofing, trace sampling, and unauthorized access.

**Correlating alerts with contextual response guides bridges “knowing something broke” and “knowing who can do what based on which evidence.”** When an IDP combines alert rules, service catalog, on-call resolvers, runbook-as-code, authorized deep links, and controlled self-service remediation, teams get the exact context to respond rapidly while the Platform Team cuts noise without sacrificing safety or auditability.
