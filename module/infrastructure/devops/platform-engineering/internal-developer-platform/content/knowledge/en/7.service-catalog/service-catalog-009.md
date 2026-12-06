# Linking Health, Alerts, and Compliance Without Creating Competing Sources of Truth

A useful **service catalog** does more than answer "which team owns this service?"—it also helps developers and on-call engineers quickly find **current deployment health, active alerts impacting the service, and compliance posture against technical/security standards**. However, pulling those signals into the catalog introduces a major risk: accidentally turning the catalog into a **second state system** whose results contradict monitoring, incident management, or the policy engine.

For instance, the catalog page shows `orders-api` as "Healthy" while observability already reports severe 5xx errors; or the catalog shows "Compliant" even though IAM policy checks just flagged excessive permissions. Users then have no idea what to trust. A directory designed to save lookup time creates extra reconciliation work and erodes confidence.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform (IDP) is built as an **internal product** enabling developers to create services, provision resources, deploy via golden paths, and operate under guardrails. From this perspective, the **service catalog is a discovery and contextual-linking hub**: it takes users from a service and owner to health, alert, control, and evidence data, yet **does not need to own the underlying measurements or decisions**.

Core principle:

> **The catalog provides a unified view; every critical attribute must have a clear authoritative source, observation timestamp, applicability scope, and access path to original evidence.**

This lesson explains how to link health, alerts, and compliance posture without creating competing "truths," covering data models, sync architectures, display rules, security, and practical rollout plans.

## 1. Distinguishing a Unified View from the Source of Truth

An **authoritative source** is the system designated by the organization to determine a specific attribute or state. A catalog may **hold references or cached snapshots for fast lookup**, without becoming the authority deciding those values.

In practice, **no single source governs an entire service**. Different questions require different authorities:

| Question | Common Authoritative Source | What Should the Catalog Do? |
| --- | --- | --- |
| Who owns the service? | Team/identity registry or org-designated metadata service. | Display owner, verify existence, link to team profile. |
| Which version is running in production? | GitOps controller, deployment API, or designated runtime. | Display version with environment and observation time; deep link. |
| Is the workload ready for traffic? | Runtime health/readiness and observability systems. | Link deployment; display summary status with provenance. |
| Are users experiencing errors? | Monitoring/SLI provider or real-user experience tracker. | Surface appropriate SLI/SLO signals; do not infer from pod health. |
| Are alerts firing? | Alert manager/monitoring provider per routing policy. | Display active alerts filtered to service/environment and origin link. |
| Is an incident open? | Incident management system. | Display incident and assignee; do not create a "second incident." |
| Does the service meet backup/IAM/scan standards? | Policy/assessment engine or corresponding control system. | Display evaluation result, rule version, timestamp, and evidence. |
| Which resources exist? | Cloud provider, IaC state/reconciler, or designated resource inventory. | Link resource ID, owner, environment, and observed state. |

**Note:** this list is a reference pattern. Each organization must **designate authoritative sources per attribute and scope** instead of assuming one popular tool is always right.

### "One Source of Truth" Does Not Mean "One Database"

For example, code in Git targets image version `2.4.0`, while runtime currently observes `2.3.9`. **Git is the authority for desired state**, while **runtime is the authority for observed state**. Both are accurate about what they describe. The catalog must show the difference rather than silently picking one value to label "current version."

Similarly, a policy config defines "encryption is required"; a policy engine evaluation reports whether a specific resource met the requirement at evaluation time. **Rules** and **compliance results** are two different kinds of data.

## 2. Three Signal Types to Keep Separate

Labels like "Healthy," "Alerting," and "Compliant" look similar in a UI yet describe distinct phenomena.

| Signal Type | What It Answers | What It Does Not Prove by Itself |
| --- | --- | --- |
| **Health/readiness/availability** | Did a workload or service satisfy defined health criteria at an instant/window? | Does not guarantee all business flows or all SLOs are met. |
| **Alert state** | Is an alert rule firing, pending, resolved, or suppressed per a given provider? | Not necessarily an impactful incident or guaranteed service outage. |
| **Compliance posture** | Was a set of policies/standards satisfied at a given assessment, with what evidence? | Does not guarantee healthy workloads, fresh runtime data, or zero risk. |

A service can be **healthy yet have a disk-capacity alert**, **healthy yet out of compliance on secret rotation**, or **unhealthy even when all compliance checks pass**. Render them as **independent dimensions**, never squashing them into one "Everything OK" badge.

### Scoped Statuses

One logical service may have deployments in staging and production. A staging failure does not imply production is down; a shared-database alert can impact multiple services. Thus every signal needs at least:

- **Subject:** service, deployment, workload, resource, or capability.
- **Environment:** staging/production or another scope; never infer solely from cluster names.
- **Source and measurement:** provider, rule, query, or status derivation method.
- **Time:** measurement timestamp and/or evaluation window.
- **Validity:** fresh, stale, unknown, or unauthorized.

Omitting these fields makes data look tidy while quietly comparing wrong environments, wrong entities, or wrong timestamps.

## 3. The Proper Role of the Service Catalog in an IDP

Ideally, the catalog serves as a **contextual navigation hub**, connecting developers to where actions occur and where trustworthy results live.

~~~mermaid
flowchart TB
    DEV["Developer / On-call / Service owner"]
    CAT["Service Catalog: entity + owner + references + summaries"]
    subgraph SOURCES["Authoritative sources by data type"]
      DEP["Deployment / Runtime"]
      MON["Monitoring / SLI / SLO"]
      ALERT["Alert manager"]
      INC["Incident management"]
      POL["Policy / Compliance evaluator"]
      META["Team identity / Service metadata"]
    end
    DEV --> CAT
    CAT -->|"read per contract"| DEP
    CAT -->|"query signals"| MON
    CAT -->|"fetch alert state"| ALERT
    CAT -->|"link incidents"| INC
    CAT -->|"fetch evaluations and evidence"| POL
    CAT -->|"resolve owner"| META
    CAT -. "deep link to origin source" .-> DEV
~~~

Bidirectional arrows are optional: some sources use direct query APIs, while others emit events or sync snapshots. Regardless of integration style, the catalog must clarify **which source determines which attribute** and when it was last updated.

### What Should the Catalog Own?

The catalog can be granted authority over **discovery identities and relationships** such as service ID, descriptions, owners, dependencies, and reference URLs **if the organization designates it as the primary source for those fields**. That is a valid architectural choice.

However, the catalog **must not invent health states**, **must not let users override policy results by editing labels**, and **must not spawn duplicate incident tickets merely because it displays an alert**.

One system need not control every attribute; you need **clear data ownership rules**.

## 4. Design Identifiers Before Designing Screens

To link signals accurately, you need mapping keys joining catalog entities and provider objects. Never rely solely on display names, which can collide, change, or vary across systems.

| Key / Attribute | Meaning | Illustrative Example |
| --- | --- | --- |
| **serviceId** | Stable logical identifier for the service. | `svc-orders-api` |
| **ownerTeamId** | Accountable team per chosen registry. | `team-checkout` |
| **environmentId** | Logical deployment context. | `production` |
| **deploymentId** | Deployment identifier from deployment source. | `dep-2048` |
| **providerResourceRef** | Specific runtime/cloud/monitoring identifier. | `cloud-project/runtime/workload-42` |
| **alertRuleRef** | Reference to alert rule or policy at origin. | `alerts/latency-high` |
| **sloRef** | Reference to SLO defined in monitoring. | `slos/orders-availability` |
| **controlId / policyRef** | Standard or control rule identifier. | `controls/required-owner` |
| **evidenceRef** | Path or ID of original assessment/evidence. | `assessments/run-673` |

In the catalog, every reference should specify **kind, source, scope, access permissions, and validation method**. For example, linking to a generic dashboard without a service/environment filter can mislead users into reading cluster-wide metrics.

### Avoid Ad-Hoc Name Matching

A rule like "find alerts containing `orders`" easily sweeps up `orders-worker`, `orders-api-test`, or legacy names. Better approaches:

1. Stable catalog IDs or governed labels attached to resources, deployments, and telemetry.
2. Verified mappings from `serviceId + environmentId` to provider object IDs.
3. Explicitly declared or synced dependencies for shared resources.
4. Reconciliation during renames, cluster moves, or monitoring provider changes.

A shared database alert may pertain to many services; never arbitrarily pin it to one service solely because that service created the database first.

## 5. Linking Health: Distinguishing Runtime Health from User Experience

Clearly define "service healthy" before surfacing it in the catalog.

| Signal | Common Source | What May Be Concluded |
| --- | --- | --- |
| **Process liveness** | Runtime/process supervisor. | Process is alive per the probe. |
| **Readiness** | Kubernetes/PaaS/health endpoint. | Workload meets defined readiness to accept traffic. |
| **Deployment rollout** | Deployment controller/CI-CD. | Deployment rollout met platform criteria. |
| **Availability SLI** | Monitoring computing success ratio over a window. | Service quality per the chosen SLI and window. |
| **Latency SLI** | Metrics/tracing or real-user monitoring. | Response times per SLI definition. |
| **Synthetic check** | Periodic end-to-end probes. | Simulated journey passed or failed criteria. |
| **Dependency health** | Monitoring of upstream/downstream resources. | Dependent resource shows symptoms; assess impact. |

### Do Not Over-Infer

Three `orders-api` pods passing readiness **do not prove** order logic is working. An HTTP 200 probe might skip database checks or business workflows. Conversely, a briefly degraded dependency does not automatically fail every `orders-api` request if caching or graceful degradation exists.

**Composite service health** can help, provided **aggregation rules are published**. For example:

> "Production service degraded" is derived from the 5-minute availability SLI, not pod counts; runtime readiness is shown on a separate row.

If no signals are configured, display **Unknown / Not configured**—never default to "Healthy."

### An SLO Is Not a Single Moment's Color

SLOs evaluate SLIs over a **window** such as 7 or 30 days. Even while an API succeeds on every request right now, it can remain out of SLO for the window due to an earlier outage. Therefore, separate:

- **Current operational signal** — near-real-time status.
- **SLO attainment** — target achievement over the defined window.
- **Error budget consumption** — portion of error budget spent.
- **Data freshness** — recency of measurements.

Never use a single green badge to imply all four are satisfied simultaneously.

## 6. Linking Alerts Without Turning the Catalog into a Second Alertmanager

An alert can have multiple states: pending, firing, acknowledged, silenced, resolved. Some states belong to the **alert provider**, while others belong to the **incident/ticket system** or on-call tooling.

| Concept | Authoritative System | What the Catalog Can Show |
| --- | --- | --- |
| **Alert rule definition** | Monitoring/alerting config. | Rule name, priority, link to definition. |
| **Firing alerts** | Alertmanager/monitoring provider. | Scoped active alert count, severity, update timestamp. |
| **Silence/mute** | Audited alerting system. | Muted status and link to reason/expiration. |
| **Acknowledgement** | Pager/on-call or org incident system. | Who acknowledged, action link if authorized. |
| **Created incident** | Incident management system. | Incident ID, severity, commander/owner, status. |
| **Runbook/escalation** | Designated doc repo or on-call system. | Guide link and contact person. |

**An alert does not equal an incident.** An alert can be triaged without declaring an incident. Conversely, an incident can be opened from customer reports even with zero alerts firing.

### How to Surface Alert Information in the Catalog

A compact card might show: "Production · 2 alerts firing · updated 09:31 UTC," alerts grouped by severity, and a button to open the alert origin. When users want to acknowledge or silence alerts, route them to the **authoritative system** or call its API with full authentication, authorization, and auditing.

Never give the catalog its own `alertResolved` boolean field detached from the alerting system. If the catalog supports direct actions, it acts as a **remote control UI** for the origin system, never an independent state store.

### Avoid Double Counting

One outage can trigger multiple alerts across different rules, replicas, or providers. Clearly state whether the catalog shows **alert instances**, **firing rules**, or **incidents**—never label all of them "incidents."

When aggregating, use consistent grouping keys/labels so staging and production alerts with identical names never merge. Alerts on shared infrastructure may need to appear as **dependency signals** rather than direct service alerts.

## 7. Compliance: Rules, Evaluations, and Evidence Are Three Distinct Objects

In a service catalog, "compliance" can span security, architecture, operations, resilience, or engineering standards. Separate:

1. **Policy/standard definition:** what is the standard, which version, which service types/environments does it cover, and who owns it?
2. **Assessment/evaluation:** which system checked it, when did it run, and did it return pass, fail, or unknown?
3. **Evidence:** proof from resources, IaC, CI/CD, IAM, scans, backups, or approved workflows.
4. **Exception/waiver:** is an approved exception active, what is its scope, and when does it expire?
5. **Remediation:** who is accountable for fixing it and where are the specific instructions?

| Check Item | Logical Source | Data to Display in Catalog |
| --- | --- | --- |
| Service has a valid owner? | Team registry + catalog metadata rule. | Rule ID, pass/fail, missing owner/metadata, last checked. |
| Production deployment uses compliant image scan? | CI/CD + vulnerability/policy engine. | Evaluation ID, artifact digest, rule version, evidence link. |
| Database has encryption/backup enabled? | Cloud config assessment or policy-as-code eval. | Resource ID, pass/fail, check timestamp, waiver status. |
| Workload uses least privilege? | IAM/access analysis or policy engine. | Check result, drift, remediation guidance. |
| Service has runbook/on-call? | Metadata rule and on-call/docs sources. | Completeness, link validity, owner update. |
| Resource within quota/budget? | Cloud billing/quota provider. | Relevant alert/compliance rule, scope, source figures. |

### Do Not Confuse Scorecards with Policy Enforcement

**Scorecards** help developers see standards attainment and identify gaps. They can be displayed or even computed by the catalog if the organization **explicitly assigns evaluation authority** to a versioned engine with clear evidence and owners. Yet a score **is not automatically a deployment gate**.

**Policy enforcement** is an authoritative decision at an execution point: API authorization, CI checks, IaC policies, cloud IAM, or admission control. Editing a score in the catalog must never turn an invalid workload into a valid deployment.

Example:

> The catalog shows "3/4 standards met; missing runbook" to guide improvement. For production rules requiring a valid owner and identity, the pipeline or platform API still checks directly at deployment time.

### An Active Waiver Differs from Compliance Pass

A resource that **fails a control** yet holds an **active waiver** must never silently flip to "pass." An honest display shows:

- **Control result:** Fail.
- **Exception:** Approved, scoped to production resource, expires on a specific date.
- **Effective governance decision:** Permitted to proceed under approved exception.

Once the waiver expires, the authoritative source must re-evaluate status. The catalog must never auto-extend waivers because a cache hasn't refreshed.

## 8. Integration Architecture: Reference First, Aggregate Later

Not every catalog needs to sync real-time telemetry into its own database. Usually it is better to start with **contextual deep links** and add **provenance-tagged summaries** as real needs arise.

~~~mermaid
flowchart LR
    SERVICE["Service entity"]
    REF["Stable references + context"]
    ADAPTER["Provider adapters / integration API"]
    CACHE["Bounded cache / indexed summary"]
    UI["Catalog views"]
    MON["Monitoring / Alert APIs"]
    POL["Compliance / Policy APIs"]
    DEP["Deployment APIs"]

    SERVICE --> REF
    REF --> ADAPTER
    ADAPTER --> MON
    ADAPTER --> POL
    ADAPTER --> DEP
    ADAPTER -->|"snapshot + observedAt"| CACHE
    CACHE --> UI
    REF -->|"deep links"| UI
    UI -. "open origin results" .-> MON
    UI -. "open origin evidence" .-> POL
~~~

### Common Integration Patterns

| Integration Style | Best Used When | Trade-offs and Caveats |
| --- | --- | --- |
| **Deep links** | Origin tools have good UIs and moderate system count. | Less inline visibility; requires accurate filters/context and permissions. |
| **Query-on-view / read-through** | Need fairly fresh data and origin APIs are fast and reliable. | Source latency/outages affect portal; needs request limits and timeouts. |
| **Periodic sync / materialized view** | Need search, lists, and stats across many services. | Data lags; requires freshness, TTL, and reconciliation. |
| **Event/webhook-driven updates** | Sources emit reliable events with valid IDs and versions. | Must handle duplicate, dropped, out-of-order events and periodic reconcile. |
| **Hybrid** | Need fast inline summaries plus real-time drill-downs. | Clarify snapshots are for UX; origin still governs state. |

**No single choice fits every signal.** Near-real-time health needs tighter freshness than documentation. Compliance assessments can run on schedules or resource-change events. The catalog can enforce different freshness policies per signal.

### Does Caching Create a Competing Source of Truth?

**A cache does not become a second authority** if it satisfies these rules:

- Written only by authoritative providers per contract.
- Carries `sourceRef`, `observedAt`, `ingestedAt`, and clear expiration bounds.
- Disallows manual user edits to provider-originated values.
- Transitions expired data to **Stale/Unknown** instead of asserting current validity.
- Allows opening origin data and verifying provenance.
- Runs reconciliation, orphan cleanup, and mapping error handling.

The danger lies not in "copying data," but in **hiding authority and freshness**.

## 9. Data Contract: Displaying Signals with Provenance

A displayed signal needs enough metadata to answer: **what signal is this, for which subject, from where, from when, and is it still reliable?**

Example routing metadata in the service catalog:

~~~yaml
# Illustrative schema for learning; not a standard Backstage or vendor spec.
serviceId: svc-orders-api
displayName: Orders API
ownerTeamId: team-checkout
links:
  - kind: dashboard
    environment: production
    provider: monitoring-primary
    providerObjectId: dashboards/orders-prod
    url: https://monitoring.example.org/d/orders-prod
  - kind: alert-group
    environment: production
    provider: alerting-primary
    providerObjectId: alert-groups/orders-prod
    url: https://alerts.example.org/groups/orders-prod
  - kind: slo
    environment: production
    provider: monitoring-primary
    providerObjectId: slos/orders-availability
    url: https://monitoring.example.org/slos/orders-availability
  - kind: compliance-assessment
    environment: production
    provider: policy-evaluator
    providerObjectId: scopes/orders-prod
    url: https://policy.example.org/scopes/orders-prod
~~~

This is **routing metadata** to original objects. It contains no user-editable `"health = green"` field.

An aggregation API might return a snapshot like:

~~~json
{
  "serviceId": "svc-orders-api",
  "environment": "production",
  "health": {
    "signal": "availability-sli",
    "state": "degraded",
    "window": "5m",
    "source": "monitoring-primary",
    "sourceObjectId": "slos/orders-availability",
    "observedAt": "2026-11-25T09:30:00Z",
    "ingestedAt": "2026-11-25T09:30:09Z",
    "freshness": "current",
    "sourceUrl": "https://monitoring.example.org/slos/orders-availability"
  },
  "alerts": {
    "firingCount": 2,
    "source": "alerting-primary",
    "observedAt": "2026-11-25T09:30:02Z",
    "freshness": "current",
    "sourceUrl": "https://alerts.example.org/groups/orders-prod"
  },
  "compliance": {
    "passed": 7,
    "failed": 1,
    "unknown": 1,
    "assessmentId": "assess-673",
    "policyVersion": "2026-11",
    "source": "policy-evaluator",
    "evaluatedAt": "2026-11-25T07:00:00Z",
    "sourceUrl": "https://policy.example.org/assessments/assess-673"
  }
}
~~~

All IDs, URLs, timestamps, and states are **illustrative only**, not real operational figures. Production contracts should be versioned, read-authorized, schema-validated, and state-documented.

### Fields to Distinguish

- **observedAt:** when the origin measured/observed state (can differ from API fetch time).
- **ingestedAt:** when the catalog/integration received the snapshot.
- **evaluatedAt:** when the policy evaluator produced its verdict.
- **sourceRef/sourceObjectId:** origin object for lookup and cross-checking.
- **scope:** service/deployment/resource + environment + tenant or region.
- **window:** calculation interval for SLIs or alert metrics where applicable.
- **freshness:** freshness verdict defined by the contract; does not replace original values.

**Never infer that a recent `ingestedAt` means `observedAt` is also fresh.** A webhook can replay old data or an adapter can repeatedly read the same expired snapshot.

## 10. Freshness Policy: Never Turn Stale into Healthy

Freshness has no single threshold across all sources. Deployment states can shift in seconds, while compliance checks may run daily. Define a **freshness budget per signal type and usage need**.

| Data Type | Freshness Requirement | Behavior When Expired |
| --- | --- | --- |
| Near-real-time runtime health | May require seconds/minutes depending on display SLO. | Show "Stale/Unknown"; deep link to monitoring. |
| Firing alerts | Usually needs high freshness for triage. | Never claim "0 active alerts"; state source hasn't updated. |
| 30-day SLO | Depends on monitoring window and calculation schedule. | Show "last evaluated" and source link; don't alter math. |
| Compliance assessment | Scheduled or resource-change driven. | Show "last checked" and count of unevaluated checks. |
| Owner and runbook | Can sync on metadata changes. | Warn on missing source, broken links, or confirmation needed. |

### A Clean Display State Model

~~~text
CURRENT        Source returned data within published freshness budget.
STALE          Snapshot exists, but exceeded threshold for this signal type.
UNKNOWN        No trustworthy data or result indeterminate.
UNAVAILABLE    Source unreachable right now.
FORBIDDEN      User lacks permission to view data.
NOT_CONFIGURED No mapping/assessment configured.
~~~

Keep these data-quality states separate from domain statuses like Healthy, Degraded, Firing, or Fail. For example, **Health = Degraded, Freshness = Stale** means something different from **Health = Healthy, Freshness = Current**.

Never treat **lost monitoring connectivity** as "service healthy," nor automatically as "service down." Display **indeterminate status** with the last time evidence arrived and a link to the origin system.

### TTL Is a Mechanism, Not Truth

Time-to-live prevents serving indefinitely old copies, yet proper TTLs must reflect **source cadence**, **delivery lag**, **measurement windows**, and **query cost**. Adapters must tolerate clock skew and out-of-order events, never letting a delayed webhook overwrite a newer record with stale data.

## 11. Resolving Conflicts Between Systems

Suppose Monitoring A reports `orders-api` "degraded," runtime reports 100% pods ready, and the incident system has an open incident. Are the three systems truly contradicting each other?

**Not necessarily.** They may measure different things: pod readiness, request error ratio, and incident response workflows.

Conflict analysis workflow:

1. **Verify identical subject and environment:** `serviceId`, deployment, tenant, region, production vs. staging.
2. **Verify identical timestamp/window:** current readiness differs from a 30-day SLO; an alert may have just resolved.
3. **Verify measurement semantics:** runtime healthy does not imply end-user healthy.
4. **Verify authoritative source per field:** org-designated provider, rule version, and ownership.
5. **Check freshness and connectivity:** is data stuck in stale cache, out of order, or unsynced?
6. **Surface genuine disagreements when present:** never silently "pick green" to avoid alarm.

### Do Not Use "Last Write Wins" Across Every Field

If a less reliable system syncs later, it does not automatically become authoritative. **Precedence must tie to attribute type and scope**, not timestamps alone.

Examples:

| Scenario | Display Decision |
| --- | --- |
| Git desired replicas = 3, runtime observed replicas = 2. | Show desired 3, observed 2, and non-convergence/drift state. |
| Monitoring health degraded, runtime readiness green. | Show both labeled signals; do not overwrite each other. |
| Alertmanager firing, incident resolved. | Show both accurately labeled; link to origins for triage. |
| Policy evaluator fail, active waiver present. | Show fail + approved exception; do not flip to pass. |
| One provider expired, another has data. | If a contract-approved fallback exists, name the used source; else Unknown/Stale. |

**Fallback** is valid only when two sources share identical semantics, identical scope, and explicit precedence policy. Never pull staging monitoring results to fill a production gap.

## 12. Security and Authorization When Surfacing Signals in the Catalog

A catalog often has broader read access than monitoring dashboards, incident records, or security scan results. Therefore **data aggregation must never erode access boundaries**.

Sensitive data categories:

- Logs containing PII, request payloads, or business data.
- Incidents detailing vulnerabilities, impact scope, or undisclosed mitigation plans.
- Policy violations revealing network layout, identities, or security details.
- Monitoring labels holding tenant IDs, accounts, or internal endpoints.
- Links containing embedded tokens or access parameters.

### Protection Principles

1. **Authenticate at both catalog and origin:** seeing a link does not grant access to the underlying data.
2. **Authorize by object/scope:** team, service, environment, tenant—not merely catalog page access.
3. **Minimize data copying:** show status summaries and references; avoid pulling raw logs, scan artifacts, or secrets into the catalog DB.
4. **Service identities for integrations:** adapters use least-privilege read access; audit queries and allowed scopes.
5. **Beware multi-tenant caches:** cache keys and auth checks must include tenant/scope, or cache only broadly permitted data.
6. **Keep secrets out of URLs:** deep links should rely on SSO/sessions; short-lived tokens, if unavoidable, must be tightly protected.
7. **Redaction and retention:** avoid storing excess sensitive details in catalog telemetry and audits; enforce deletion policies.

When a user lacks permission, return an appropriate **Forbidden/Restricted** state rather than displaying figures fetched via an admin service account.

### Supporting Actions Without Owning Decisions

If the catalog lets users acknowledge alerts, open incidents, or request waivers directly from the UI, route requests to **authoritative APIs** with actor identity, authorization checks, idempotency, and audit logging. Read back final state from the origin system; never mark "resolved" merely because the UI dispatched a request.

## 13. Compliance Scorecards Must Drive Fixes, Not Just Scores

An aggregate score can help leaders and developers track progress. Yet if scores ignore scope, rule versions, unevaluated items, and waivers, they foster a **false sense of security**.

Example scorecard with four controls:

| Control | Result | Evidence Source | Next Action |
| --- | --- | --- | --- |
| Valid owner | Pass | Team registry + catalog metadata check. | No action needed. |
| Production deployment passes image scan policy | Pass | CI/CD assessment by artifact digest. | Monitor on next release. |
| Database backup recently verified | Fail | Cloud backup assessment. | Open resource and run remediation. |
| Runbook exists and is reachable | Unknown | Documentation checker hasn't run. | Run assessment or verify link. |

Calling this "2/4 controls pass" must also call out **1 fail, 1 unknown**—never count Unknown as Fail or Pass without an explicit published rule. Thresholds like "at least 90 points to deploy" are meaningful only if rule sets, weights, waivers, and enforcement points are agreed upon.

### Scorecard Versioning

Last month's assessment may have used an older rule set. When adding a secret-rotation control, do not silently compare new scores against old scores as though the yardstick didn't change.

Store at minimum:

- **Policy set / version** and applicability scope.
- **Assessment ID/time** and evidence source.
- **Per-control results**, including Not Applicable and Unknown.
- **Scoring formula and thresholds**, if used.
- **Waivers** with authoritative decision, scope, and expiration date.
- **Remediation link**, owner, and how to re-evaluate.

For mandatory standards, aggregate scores aid visibility, while **enforcement must still occur at appropriate execution points**.

## 14. End-to-End Example: `orders-api` in Production

Suppose `orders-api` belongs to `team-checkout`, with deployments in staging and production. The catalog displays:

~~~text
Service: orders-api
Owner: team-checkout

PRODUCTION
  Runtime readiness: Healthy (runtime provider, observed 09:30)
  Availability SLI: Degraded (5m window, observed 09:30)
  Active alerts: 2 firing (alert provider, observed 09:30)
  Incident: INC-104, Investigating (incident provider)
  Compliance: 7 pass / 1 fail / 1 unknown (evaluated 07:00)

STAGING
  Runtime readiness: Healthy (runtime provider, observed 09:28)
  Active alerts: 0 firing (alert provider, observed 09:29)

View source: deployment | SLI | alerts | incident | assessment
~~~

**This is a hypothetical scenario.** The signals do not contradict each other: pods are ready yet order requests are failing; alerts are firing; on-call is working an incident; compliance fails on a backup control. Users do not have to open five tools just to **discover current posture**, yet can jump straight to origin sources to **diagnose and act**.

### Developer / On-Call Journey

~~~mermaid
sequenceDiagram
    actor User as Developer / On-call
    participant Cat as Service Catalog
    participant Mon as Monitoring + Alerting
    participant Inc as Incident system
    participant Pol as Compliance evaluator

    User->>Cat: Open orders-api / production
    Cat->>Mon: Query health and alert summary via mapping
    Mon-->>Cat: Status + observedAt + deep links
    Cat->>Inc: Find related incidents by service/context
    Inc-->>Cat: INC-104 / Investigating
    Cat->>Pol: Query latest scoped assessment
    Pol-->>Cat: 7 pass, 1 fail, 1 unknown + evidence ref
    Cat-->>User: Display separate dimensions with sources and timestamps
    User->>Mon: Open SLI/alerts to investigate
    User->>Inc: Update incident in authoritative system
    User->>Pol: View failure reason and remediation guide
~~~

If monitoring becomes temporarily unreachable, the catalog **must never show "0 alerts" from stale cache as a live fact**. Instead, show "Alert state unavailable; last observed 09:30" alongside source links and statuses of other data categories.

### What If Policy Fails While the App Is Healthy?

That does not make the failure trivial. The catalog should help users separate:

- **Operational impact:** are users hitting errors right now?
- **Governance risk:** which backup/IAM standard or regulation is unmet?
- **Action required:** who fixes it, what priority, is there a valid exception?

An app healthy today can still face catastrophic recovery risk if backups fail. Merging both into one badge hides the risk.

## 15. Data Flow from Service Creation to Decommissioning

The service catalog in an IDP connects to **service and resource lifecycles**, not just monitoring screens.

### When Creating a Service via a Golden Path

The service-creation workflow should supply or sync:

1. Service ID, owning team, and repository reference.
2. Target environments and deployment IDs once deployed.
3. References to configured observability profiles/dashboards.
4. Label conventions for traces, metrics, and alerts: `serviceId`, `environmentId`, and tenant/scope where relevant.
5. Compliance policy profile matching workload kind and environment.
6. Runbook links and support channels.

This reduces manual mapping from day one, though **it must never fabricate "pass" health/compliance values before sources evaluate them**.

### When Deployments Change

Runtime and CI/CD update version, rollout status, and artifact digests from origin sources. The catalog updates references and snapshots via events or polling. SLIs, alerts, and assessments remain evaluated by their respective providers.

### When Services Transfer Owners or Rename

Update mappings, links, and read permissions using stable IDs; avoid losing history for incidents, policy evaluations, or dashboards. Check aliases/redirects if old URLs or slugs are bookmarked elsewhere.

### When Decommissioning

Resources and data can persist after an application stops running. The catalog should reflect `retiring/retired` lifecycle per authority and update/retire links, alerts, and runbooks through workflows—never erasing audit history or required compliance evidence merely because the service entry is no longer active.

## 16. Operating Integrations: Planning for Source Failures

Linking multiple providers introduces dependencies. The IDP needs an **operational contract per integration** rather than assuming origin APIs are always up.

| Integration Failure | Symptom | Expected Response |
| --- | --- | --- |
| Monitoring API timeout | Health/alerts fail to load or turn stale. | Timeouts, bounded retries, circuit breakers, show Unavailable/Stale. |
| Dropped webhook events | Catalog keeps stale state. | Periodic reconciliation, lag tracking, ID cross-checks. |
| Duplicate/out-of-order events | Double-counted alerts or old snapshot overwrites new. | Deduplicate by event ID/version; check event time and source revision. |
| Expired adapter token | Cannot fetch updates. | Alert on auth errors, rotate tokens, notify integration owner. |
| Service rename/runtime move | Old mapping returns Not Found. | Preserve stable IDs; sync mappings and controlled aliases. |
| Monitoring provider schema change | Parser misreads statuses. | Adapter versioning, contract tests, schema-drift alerts. |
| Policy evaluator stops running | Scorecard shows old passes. | Display `last evaluated`, freshness, and Unknown per rules. |
| Missing permission for evidence | Some users see blank or error. | Show Restricted; never copy origin data bypassing ACLs. |

### Who Operates What?

- **Platform/catalog team:** service identities, mappings, adapters, caches, UI, freshness, and error UX.
- **Monitoring/alerting owner:** provider metrics, alert rules, and health queries.
- **Policy/compliance owner:** rules, assessment engines, evidence, and waiver decisions.
- **Application owner:** accurate labels/metadata, meaningful SLIs, runbooks, triage, and fixes.
- **Security/identity owner:** permission enforcement, data protection, and access/action audits.

Multiple roles may sit within one team, yet **data-source accountability** must be explicit to speed root-cause analysis when displays look wrong.

## 17. Integration Testing to Prevent "Two Truths"

Tests must verify **semantics and freshness** across realistic scenarios, not just HTTP 200 responses.

| Test Case | Expectation |
| --- | --- |
| Staging deployment failing, production healthy. | Environments shown separately; staging does not turn production red. |
| Runtime healthy, SLI degraded. | Both dimensions shown with source labels and windows. |
| Alert firing then resolved. | Status updates from provider; no "ghost" alerts post-reconciliation. |
| Old webhook arrives after newer record. | Stale data does not overwrite newer snapshot. |
| Monitoring unreachable. | Data shows Stale/Unavailable, never claims "0 alerts." |
| Policy fail with active waiver. | Fail + waiver shown; never faked as pass. |
| Waiver expires. | Effective decision re-evaluated at authoritative source. |
| User lacks security evidence access. | Restricted/Forbidden with zero detail leakage. |
| Service renames while preserving ID. | Mapping stays intact; old links handled. |
| Shared database alert. | Not wrongly pinned to one consumer or blindly double-counted. |

**Contract tests** between adapters and providers catch schema drift. **Data reconciliation tests** catch orphan services, broken links, and missing labels. **UX tests** verify whether developers understand the distinction between Health, Alerts, and Compliance.

## 18. Measuring Success of Linked Catalog Features

The goal is not cramming more widgets into the portal; the goal is **helping users make faster, more trustworthy decisions**.

| Objective | Suggested Metric | Interpretation |
| --- | --- | --- |
| **Fast discovery** | Time to find service owner, health dashboard, alert, or assessment. | Measure on real user tasks, not just page views. |
| **Accurate linking** | Share of services with valid monitoring/alert/compliance mappings. | Group by workload and environment. |
| **Fresh data** | Share of snapshots within freshness budget; P50/P90 lag. | By source type; never lump all signals under one TTL. |
| **Trustworthy state** | Origin reconciliation match rate; conflict and stale incident counts. | Verify both mappings and semantics. |
| **Compliance quality** | Share of assessments with policy version and complete evidence ref. | Do not conflate with pass rate. |
| **Security** | Unauthorized access incidents; share of least-privilege adapters. | Aggregation convenience must never trade away security. |
| **DX** | Task success, tool switches/questions asked, satisfaction. | Catalog should reduce coordination while linking origins when needed. |
| **Integration reliability** | Provider API errors, adapter failures, sync lag, MTTR. | Platform team can manage feature reliability. |

### Example Freshness Metric Definition

For a set of snapshots of a given type and scope:

\[
\text{Freshness coverage}
=
\frac{\text{snapshots meeting freshness budget}}{\text{total expected snapshots}}
\times 100\%
\]

Agree on **"expected snapshots"**: is a service without configured monitoring counted in the denominator or tracked separately as `Not Configured`? The two choices answer different questions; report both **configuration coverage** and **freshness within the configured set**.

### Scenario-Based UX Measurement

Example task: "When production `orders-api` error rate spikes, find the owner, 5-minute SLI, firing alerts, and related incident." Measure whether the user finishes accurately, how long it takes, whether they open origin sources when needed, and whether they avoid confusing staging with production.

If a catalog page loads instantaneously yet serves stale data, technical UX speed is not product success.

## 19. Iterative Rollout Roadmap

Build linked features for **one group of services and a focused set of useful signals** rather than connecting every provider at once.

### Iteration 1 — Identify User Questions

Shadow developers/on-call responders looking up health, alerts, and compliance. Pick common questions: "Is this service healthy in production?", "Who is handling the alert?", "Which control failed and where is the evidence?"

### Iteration 2 — Build the Data Ownership Matrix

Agree on authoritative sources for **owner, deployment, SLI/SLO, alert state, incident state, policy definition, and assessment**. Define scopes, identifiers, and sample deep links. Reject any opaque "overall status" table.

### Iteration 3 — Link First, Aggregate Later

Attach monitoring, alert, and assessment references to metadata for a few services. Verify links open the right service, environment, tenant, and permissions. When origin UIs are already strong, this alone delivers real value.

### Iteration 4 — Provenance-Tagged Summaries

Add read adapters carrying `sourceRef`, `observedAt`, `evaluatedAt`, `freshness`, and links. Start read-only; never build control/acknowledge actions until authorization and audits are understood.

### Iteration 5 — Test Failures and Drift

Test API timeouts, stale caches, resolved alerts, compliance waivers, denied access, service renames, shared resources, and out-of-order events. Add reconciliation jobs and mapping-error reporting channels.

### Iteration 6 — Measure, Then Expand

Measure coverage, freshness, mapping accuracy, task success, and triage time. Once value and operational ownership are solid, expand to more teams, providers, environments, and standards.

~~~mermaid
flowchart LR
    A["Identify needs and source owners"]
    B["Stable IDs + source references"]
    C["Correctly scoped deep links"]
    D["Read-only summaries with provenance"]
    E["Freshness + reconciliation + auth"]
    F["DX / reliability measurement"]
    A --> B --> C --> D --> E --> F
    F -. "feedback and expand" .-> A
~~~

Organizations do not have to follow every phase rigidly. The core rule is **never let integration complexity outpace your ability to operate and reconcile it**.

## 20. Anti-Patterns to Avoid

| Anti-Pattern | Why Dangerous | Proper Design |
| --- | --- | --- |
| **Hardcoding `health = green` in metadata.** | Doesn't reflect runtime; goes stale immediately. | Read from provider; show source/timestamp and freshness. |
| **Catalog maintains its own alert-state table.** | Ack/silence in two places diverges. | Treat provider API as authority; catalog is UI only via contract. |
| **One composite color for all signals.** | Hides healthy service failing compliance, or vice versa. | Separate Health, Alerts, SLO, and Compliance dimensions. |
| **Equating "no data" with pass/healthy.** | False security when integrations break. | Display Unknown/Not Configured/Unavailable. |
| **Matching alerts by service name only.** | Mixes staging, production, and similarly named services. | Stable IDs, scoped mappings, reconciliation. |
| **Caching latest snapshot without timestamps.** | Users trust stale data. | `observedAt`, `ingestedAt`, `evaluatedAt`, per-signal TTL. |
| **Last-write-wins regardless of source.** | Less reliable provider overwrites authority. | Per-attribute ownership, scope, explicit conflict rules. |
| **Scorecard points replacing enforcement.** | UI score edits mask real policy breaches. | Evidence-backed evals; enforce at API/CI/IAM/IaC. |
| **Waiver turning fail into pass.** | Loses visibility into risk vs. exception. | Show rule result and waiver decision separately. |
| **Copying full logs/scans into the catalog.** | Increases data exposure, cost, and ACL leaks. | Minimal summaries, deep links, proper auth. |
| **No owner for adapters.** | Mapping bugs linger with nobody to fix them. | Assign owner, runbook, telemetry, and versioning per integration. |
| **Conflating desired with observed.** | Catalog says deployed while runtime hasn't converged. | Display differences and origin links. |

## 21. Case Study: Catalog Shows Green During a Production Outage

Company A runs a catalog for 80 services. Every entry has an owner, repository, and three hourly-updated fields: `health`, `alertCount`, and `complianceScore`. Health comes from a pod-readiness script; `alertCount` syncs from Alertmanager; `complianceScore` is calculated by a pipeline from scan logs. Recently:

- Production `orders-api` suffered 5xx business errors while pods stayed ready.
- Alertmanager had two firing alerts; the catalog kept showing `alertCount = 0` because the adapter token expired.
- The policy evaluator updated its backup rule; the catalog kept showing "100% compliant" from an old assessment.
- A developer could edit `complianceScore` directly in the catalog admin UI.
- Clicking "View source" opened a global monitoring dashboard with no environment filter.

**Analysis Prompts:**

1. **Classify sources:** identify authoritative sources for readiness, availability SLI, alert state, incident state, policy rules, evaluations, and owner.
2. **Spot semantic errors:** why does green pod readiness not rule out 5xx business errors? Where does the stale `complianceScore` mislead?
3. **Design mappings:** define `serviceId`, `environmentId`, provider refs, and telemetry labels to prevent staging/production mix-ups.
4. **Design snapshots:** propose a minimum schema with `sourceRef`, `observedAt`/`evaluatedAt`, `ingestedAt`, `freshness`, state, and deep links.
5. **Restore reliability:** when the monitoring token expires, what should the UI show? How should adapter retries, rotation, and ops alerts work?
6. **Prevent competing truths:** which fields should be read-only? If alert acknowledgement is wanted in the catalog, how should the authoritative API and audit behave?
7. **Compliance:** how should new rule versions, unrun assessments, fails with waivers, and evidence be handled?
8. **Authorization:** how do you avoid leaking security incidents or IAM details to unauthorized users?
9. **Measure outcomes:** pick at least one metric each for mapping accuracy, freshness, security, and two for developer experience.

### A Reference Solution Approach

Split health into **two independent rows**: readiness from runtime and availability SLI from monitoring. When the alerting adapter fails, switch the alert summary to **Unavailable/Stale**, never `0`. Compliance retains **rule version, assessment timestamp, and per-control results**, disabling direct score edits if the evaluation engine owns the score. Every card links to the provider filtered by service/environment. All aggregated statuses are **read-only projections** from designated authorities.

You do not need to build a new incident system or policy evaluator to fix these issues; you need a **provenance-aware data model, integration contracts, and clear operational accountability**.

## 22. Key Takeaways

- **The service catalog is a discovery and linking hub**, never a competing authoritative copy of monitoring, alerting, incident management, or policy enforcement.
- **Sources of truth are scoped by attribute and context:** observed runtime, desired Git, monitoring SLIs, Alertmanager alerts, and policy evaluator assessments play distinct roles.
- **Health, alerts, and compliance are three independent dimensions**; each must carry clear semantics, source, environment, timestamp, and evidence.
- **Stable IDs, provider references, and properly scoped deep links** matter far more than fragile name-based matching.
- **Snapshots/caching are acceptable** when read-only and backed by provenance, freshness budgets, expiration rules, and reconciliation; stale must never default to healthy.
- **Scorecards reflect posture; policy enforcement protects systems** at authoritative points. Fail with a waiver does not equal pass.
- **Integrations must preserve access boundaries**: display minimal summaries, avoid copying sensitive logs/evidence, and never escalate privileges past origin ACLs.
- **Operate and measure outcomes** via mapping accuracy, freshness, adapter reliability, coverage, compliance evidence, and how fast developers find trustworthy information.

**Self-review question:** When the service catalog shows `orders-api` as "Healthy, 0 alerts, 100% compliant," **which sources, scopes, timestamps, evaluation rules, and evidence links** do you need to verify before trusting those claims? And if a provider goes temporarily unreachable, how must the catalog change its display?
