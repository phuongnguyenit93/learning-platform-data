# Distinguishing Portal Availability from Displayed System Health

## 1. Lesson Objectives

Backstage is a developer portal bringing together the Software Catalog, Software Templates, TechDocs, and DevOps integrations into a unified experience. When the portal loads, users can sign in, search for Components, and read documentation pages. However, that does not prove the displayed services are healthy, pipelines are working, or deployment platforms can accept requests.

Conversely, a service may continue serving users normally while Backstage or an integration plugin is failing. If dashboards collapse every status into a single green light, operations teams can misread the situation and make poor decisions.

This lesson establishes separate observability for:

- Availability of the Backstage portal itself.
- Health of the integrations called by the portal.
- Runtime health of services/APIs/resources displayed in the Catalog.
- Freshness and integrity of Catalog metadata.
- Scaffolder task status and TechDocs build/publish pipelines.

After this lesson, learners will be able to:

- Distinguish portal availability from target-system health.
- Define separate SLIs/SLOs for the portal and each integrated system.
- Design a status contract carrying source, timestamp, freshness, and `unknown` state.
- Combine synthetic monitoring, real-user telemetry, and signals from authoritative source systems.
- Display layered statuses without conflating Catalog metadata with runtime telemetry.
- Design graceful degradation when an integration fails to respond.
- Configure alerts, dashboards, and triage workflows aligned with blast radius.
- Practice scenarios where the portal is green while a service is red, and where a service is green while the portal is unreachable.

## 2. Four Different Questions When Viewing a Developer Portal

When a user opens the `payments-api` page in Backstage, four distinct questions must be answered separately:

1. **Can the portal serve users?** Are the frontend, backend, authentication, and internal APIs working?
2. **Can the portal fetch integration data?** Are monitoring, CI/CD, SCM, cloud, or deployment APIs responding?
3. **Is the target system healthy?** Is `payments-api` serving requests, meeting SLOs, and processing business traffic?
4. **Is the displayed information still fresh?** Were Catalog entities, ownership, TechDocs, and sync statuses updated recently?

These are independent observation planes. They can all be green, all red, or show mixed states.

| Plane | Measurement subject | Example signals | Cannot be inferred |
| --- | --- | --- | --- |
| Portal availability | Backstage frontend/backend | Page loads, API success, login, task API | Target service is healthy |
| Integration health | Connectivity from portal to external systems | SCM API, CI API, monitoring queries | Runtime service is definitely healthy |
| Target-system health | Actual service/API/resource | SLIs, error rate, latency, saturation | Backstage portal is reachable |
| Data freshness | Synchronized metadata and status | Catalog refresh age, last successful poll | Stale data is still accurate right now |

Never use a single check to represent all four planes.

## 3. Signal Architecture and Where Status Originates

Backstage is primarily a presentation and orchestration layer. Many statuses must come from the systems that own the data:

~~~mermaid
flowchart TD
    U[Developer] --> P[Backstage portal]
    P --> C[Catalog API]
    P --> S[Scaffolder API]
    P --> T[TechDocs]
    P --> I[Integration backend plugins]
    I --> SCM[Source control]
    I --> CI[CI/CD platform]
    I --> MON[Monitoring / APM]
    I --> CL[Cloud / Kubernetes APIs]
    SCM --> ST[Integration status]
    CI --> ST
    MON --> H[Target service health]
    CL --> H
    C --> F[Catalog metadata freshness]
    S --> Q[Task status]
    T --> D[Documentation build / freshness]
    ST --> V[Status aggregation and cache]
    H --> V
    F --> V
    Q --> V
    D --> V
    V --> UI[Portal status cards]
~~~

Some signals come directly from sources, some are computed in the backend, and some are metadata stored by the Catalog. When displaying them, explicitly show the source and measurement timestamp so users know what they are looking at.

### 3.1. The Portal Is Not the System of Record for All Statuses

For example:

- Git providers are the source of truth for repository availability and branch status.
- CI/CD platforms are the source of truth for pipeline/job status.
- Monitoring/APM systems are the source of truth for service error rates, latency, and alerts.
- Kubernetes/cloud control planes are the source of truth for workload/infrastructure conditions.
- Backstage Catalog is the source of truth for entity metadata and ownership relations.
- Scaffolder task APIs are the source of truth for resource-provisioning task status.
- TechDocs build pipelines/storage are the source of truth for documentation build and publish status.

Do not overwrite runtime status into Catalog entities just for display convenience. Catalog metadata updates on ingestion intervals; it is not a time-series store for health telemetry.

## 4. Defining Portal Availability

Portal availability measures users' ability to complete core journeys through Backstage.

### 4.1. Journeys to Track

| Journey | Minimum conditions |
| --- | --- |
| Open portal | Frontend loads and primary routes render |
| Sign in | Identity provider and Backstage auth complete |
| Search service | Catalog API returns entities and UI displays results |
| View entity | Entity page and essential sections load |
| Open TechDocs | Required docs load from published storage |
| Launch template | Scaffolder accepts request and creates task |
| Track task | Task details and logs are accessible |

Not all journeys share the same criticality. For example, a failing GitHub card may not stop users from finding a service; however, broken login or Catalog APIs can affect nearly all users.

### 4.2. Portal SLIs

SLIs may include:

- Frontend successful page load ratio.
- Login success ratio.
- Catalog API success ratio and latency.
- Scaffolder task creation success ratio.
- Task detail/log retrieval success ratio.
- TechDocs page availability.
- Portal synthetic journey success.

Define denominators explicitly. Exclude user-cancelled requests, internal health probes, or test traffic per published rules; never exclude real failures just to make SLIs look better.

### 4.3. SLO Examples

| SLI | Sample SLO | Window |
| --- | ---: | --- |
| Portal home availability | 99.9% | 30 days |
| Login success | 99.9% | 30 days |
| Catalog read API | 99.9% | 30 days |
| Scaffolder task create | 99.5% | 30 days |
| p95 entity page API latency | under 500 ms | 30 days |

These are illustrative targets for this lesson, not default Backstage guarantees. Set SLOs based on business criticality and actual operational capacity.

## 5. Defining Target-System Health

Target-system health describes the condition of the service/API/resource displayed by the portal. Signals should come from that system's own monitoring or health endpoints.

### 5.1. Signal Layers

| Layer | Signals | Question |
| --- | --- | --- |
| Availability | Successful request ratio, probe success | Can users use it? |
| Latency | p50/p95/p99 | Are requests slower than normal? |
| Errors | 4xx/5xx, exceptions, timeouts | Are errors exceeding thresholds? |
| Saturation | CPU, memory, connection pools, queues | Is the system nearing capacity? |
| Dependency | Databases, caches, downstream APIs | Are dependencies affecting business logic? |
| Business | Order success, payment completion, event lag | Are business flows completing properly? |

Pod Running or process alive does not prove a service is healthy. An application can return 200 on its health endpoint while business endpoints fail, databases lag, or queue backlogs grow.

### 5.2. Workload Health vs. Business Health

Display separately:

- Kubernetes workload conditions.
- Service-level SLIs/SLOs.
- Business transaction health.

For example: a Deployment has 5/5 replicas Available, yet payment success rate drops sharply. The portal should display workload healthy and business degraded, citing the monitoring source, rather than collapsing them into a single green badge.

### 5.3. Ownership and Health

Catalog ownership tells users which team is responsible when a service has issues. Ownership is not a health signal. Link status cards to the entity reference and owner relation, while pulling status from the designated monitoring/health source.

## 6. Integration Health: Can the Portal Fetch Data?

Integration health measures the path between Backstage and an external system. For example:

- SCM API is reachable and credentials remain valid.
- CI/CD API can return build status.
- Monitoring API can return service metrics.
- Kubernetes/cloud API can return workload status.
- Identity provider can authenticate users.

An integration can fail while the target system remains healthy. For example, the Monitoring API times out while `payments-api` continues serving normally.

### 6.1. Separating Connectivity Failures from Target-System Status

| Integration query | Target-system signal | How to display |
| --- | --- | --- |
| Succeeded, target healthy | Healthy | Fresh data, service healthy |
| Succeeded, target unhealthy | Unhealthy | Service has an issue |
| Failed, prior reading still fresh | Unknown/last known | Cannot confirm currently; show most recent reading |
| Failed, cached data expired | Stale/Unknown | Outdated signal, check source |
| Target has no monitor | Not configured | No health source integrated yet |

Never turn a query error into a red badge on the service without evidence that the target itself is failing. Nor should a green badge persist indefinitely from an old successful reading.

### 6.2. Integration Credentials and Permissions

Backend plugins can use service credentials to query external systems. Ensure:

- Credentials have read-only scope when only reading status.
- Secrets are stored in appropriate backend secret providers/configs.
- Tokens are never sent to the frontend or stored in Catalog annotations.
- 401/403 integration errors are distinguished from 5xx target errors.
- Request IDs and source statuses are logged without logging tokens.
- Timeouts, bounded retries, and circuit breakers are configured.

## 7. Catalog Freshness and Sync Status

The Catalog stores entity metadata such as name, owner, lifecycle, relations, annotations, and source location. This data is refreshed or ingested periodically by providers.

An entity may exist in the Catalog while its metadata is outdated:

- Repository changed owners, yet Catalog has not refreshed.
- Component was decommissioned, yet its entity remains.
- API contract changed, yet the descriptor is un-updated.
- Source location became unreachable.
- Group membership changed, yet the identity provider has not synced.

### 7.1. Freshness Indicators

- Last successful refresh time.
- Age of last successful ingestion.
- Processing error count.
- Source revision or commit SHA if provided by the provider.
- Owner reference resolution status.
- Time since entity metadata changed.

A successful Catalog refresh only confirms metadata was processed; it does not prove the runtime service is healthy.

### 7.2. Do Not Use Catalog as a Time-Series Database

Avoid writing error rates, CPU, latency, or heartbeats every few seconds into Catalog annotations. Doing so creates write churn, pollutes entity history, and is unsuited for time-series queries.

Reserve Catalog for durable metadata and relations. Keep health metrics in monitoring systems. Status cards should fetch monitoring data via backend integrations with short-lived caching.

## 8. Unified Status Model

To avoid misleading green/red indicators, standardize a status enum with consistent meanings:

| Status | Meaning | Suggested display |
| --- | --- | --- |
| Healthy | Fresh signal within guardrails | Green |
| Degraded | Errors or SLI degradation without total outage | Yellow |
| Unhealthy | Evidence the system fails critical functions | Red |
| Unknown | Insufficient reliable data to conclude | Gray |
| Stale | Data exceeded TTL and does not reflect current state | Gray/yellow |
| Maintenance | Confirmed maintenance window active | Blue |
| Not configured | No health integration configured for this subject | Gray |

`Unknown` does not mean `healthy`. Nor does `stale` mean `unhealthy`. `Maintenance` requires a valid source/owner and time window; never auto-mark `maintenance` merely because a service stops responding.

### 8.1. Status Contract

A status record should contain at minimum:

| Field | Purpose |
| --- | --- |
| entityRef | Linked Backstage entity |
| system | Source name: Prometheus, Datadog, Git provider... |
| subject | Measured service/cluster/pipeline |
| status | Standardized status enum |
| observedAt | Timestamp when source produced the observation |
| fetchedAt | Timestamp when portal retrieved the data |
| expiresAt | Timestamp when status expires |
| summary | Brief description containing no secrets |
| detailsUrl | Link to detailed source |
| signalType | workload, SLO, integration, catalog, or docs |

Always separate `observedAt` from `fetchedAt`. The portal having just fetched a stale cache does not mean the underlying signal was just updated.

### 8.2. Do Not Merge Multiple Planes into One Score

If the portal is healthy, CI integration is degraded, and the service is healthy, show those three results. A single rollup score can hide critical issues or mislead users into thinking a service is down.

If a summary is strictly required, use explicit rules and display detailed statuses right beside the summary. Never compute an arithmetic average across statuses.

## 9. Designing Status Aggregation

A status aggregator collects data from multiple sources, normalizes it, and returns results to the frontend. It must:

- Map entity references to monitoring service identifiers.
- Authorize query permissions.
- Call source APIs through the backend.
- Normalize statuses and timestamps.
- Enforce timeouts and TTLs.
- Cache results to avoid hitting APIs on every render.
- Preserve `unknown` state when evidence is insufficient.
- Return source links for deeper investigation.

### 9.1. TypeScript Status Model Example

~~~typescript
type HealthStatus =
  | 'healthy'
  | 'degraded'
  | 'unhealthy'
  | 'unknown'
  | 'stale'
  | 'maintenance'
  | 'not-configured';

type HealthSignal = {
  entityRef: string;
  signalType: 'portal' | 'integration' | 'workload' | 'slo' | 'catalog' | 'docs';
  system: string;
  subject: string;
  status: HealthStatus;
  observedAt?: string;
  fetchedAt: string;
  expiresAt?: string;
  summary: string;
  detailsUrl?: string;
};
~~~

### 9.2. Freshness Rules

~~~typescript
function applyFreshness(
  signal: HealthSignal,
  now: Date,
): HealthSignal {
  if (!signal.observedAt || !signal.expiresAt) {
    return {
      ...signal,
      status: 'unknown',
      summary: 'Source did not provide reliable timestamp/expiry',
    };
  }

  const expiresAt = new Date(signal.expiresAt);
  if (Number.isNaN(expiresAt.getTime()) || expiresAt <= now) {
    return {
      ...signal,
      status: 'stale',
      summary: 'Data has exceeded its validity window',
    };
  }

  return signal;
}
~~~

TTLs must match each source's update cadence. Pipeline status may update on events; workload metrics may sample over a few minutes; Catalog ingestion may run on a longer cycle. Do not apply a single TTL across all signal types.

### 9.3. Timeouts and Circuit Breakers

Never let a slow external API hang the entity page:

1. Enforce deadlines on each integration call.
2. Cache the last known result with its timestamp.
3. When a source fails, return `unknown`/`stale` alongside the distinct source error.
4. Use circuit breakers to throttle calls to failing dependencies.
5. Apply bounded retries with jitter; avoid synchronized retries across browser sessions.
6. Never promote expired cache entries as indefinitely healthy.

## 10. Health Endpoints, Readiness, and Liveness Do Not Replace SLOs

A service may expose endpoints such as:

- Liveness: the process is running and not deadlocked.
- Readiness: the instance can accept traffic given serving prerequisites.
- Startup: initialization has completed.
- Business health: representative business flows operate properly.

Readiness decides whether an instance receives traffic. It does not necessarily evaluate every dependency or business SLO. Liveness should avoid depending on non-essential external systems; if transient database hiccups fail liveness everywhere, Kubernetes may restart all instances simultaneously and worsen the outage.

### 10.1. Deployment Probes Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: api
          image: registry.example.test/payments-api:2.4.1
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
~~~

This is an illustrative configuration. Define each endpoint's semantics around how the application actually operates. The portal should show Kubernetes workload conditions and monitoring business SLIs as two distinct signals.

## 11. Synthetic Monitoring and Real-User Monitoring

### 11.1. Portal Synthetic Journeys

Synthetic probes emulate user journeys on a schedule:

1. Open portal home.
2. Complete login using a dedicated test identity.
3. Search for a test Component.
4. Open the entity page.
5. Open TechDocs.
6. Create a safe Scaffolder task or dry-run.
7. Read task status.

Never allow synthetic tests to create production repositories, deployments, or real resources. Use dedicated tenants, namespaces, test accounts, and cleanup policies.

### 11.2. Target Service Synthetic Checks

Call controlled test business endpoints or canary transactions to verify critical flows. These results belong to target-system health, not portal availability.

### 11.3. Real-User Monitoring

Collect:

- Page loads and route transitions.
- API latency and errors.
- Browser JS errors.
- Login failures.
- Scaffolder task journey completion.

Redact tokens, sensitive form inputs, and unnecessary personal data. RUM captures real user experience but varies with user devices/networks; pair it with synthetic and server-side telemetry.

## 12. Monitoring Capabilities in Backstage

| Capability | Portal/integration signal | Target/source signal |
| --- | --- | --- |
| Software Catalog | Catalog API success/latency | Provider refreshes, entity processing errors |
| Software Templates | Template list/form load, task create API | Task execution success, action dependencies |
| SCM plugin | Backend integration request success | SCM provider availability/repository status |
| CI/CD plugin | CI API latency/errors | Pipeline/job status from CI provider |
| Kubernetes plugin | Cluster API connection/status queries | Cluster/node/workload conditions |
| TechDocs | Docs route/page availability | Build/publish status, source revision, freshness |
| Authentication | Login/session success | Identity provider availability |

For example, a TechDocs page may serve published content cleanly while the current build pipeline is failing. Portal content availability can be `healthy` while documentation freshness is `degraded`. Display both signals separately.

## 13. Graceful Degradation When Integrations Fail

A failing integration should not bring down the entire Backstage portal if that capability is non-essential for the page being viewed.

### 13.1. Expected Behavior

- Serve cached Catalog metadata when still appropriate, clearly stating its timestamp.
- Keep entity pages and published docs operational when the CI API is unresponsive.
- Display "unable to retrieve CI status" rather than "pipeline failed" on query errors.
- Keep direct links to external sources so users can inspect systems directly.
- Never block independent journeys just because an auxiliary card failed.
- Enforce timeouts and call limits to prevent cascading failures.

### 13.2. When Must Systems Fail Closed?

If an action produces side effects or accesses sensitive resources requiring authorization/approval checks and the policy engine is unavailable, never assume the user is authorized. You may still allow viewing public metadata, while blocking sensitive actions until authorization is verified.

Graceful degradation never means bypassing security gates.

## 14. Multi-Plane Dashboard Design

Operational dashboards should separate sections clearly:

### 14.1. Portal Health

- Home/login synthetic success.
- Catalog/Scaffolder API success and latency.
- Frontend error rate.
- Backend availability, restarts, and saturation.
- Error budget burn for portal SLOs.

### 14.2. Integration Health

- SCM/CI/monitoring/cloud API availability.
- Request latency, 401/403/429/5xx.
- Credential expiry or permission failures.
- Cache age and last successful fetch.

### 14.3. Target-System Health

- Service SLIs/SLOs.
- Error rates, latency, saturation.
- Workload conditions.
- Dependency health and business KPIs.
- Active alerts/maintenance windows.

### 14.4. Data Freshness

- Catalog refresh age.
- Entity processing errors.
- Owner resolution.
- TechDocs last successful build/source revision.
- CI status last fetched timestamp.

Never average everything into a single availability percentage. The portal has its own SLOs; each target service has its own SLOs; integrations have their own operational objectives.

## 15. Alerting and Thresholds

Alerts should reflect impact and clear ownership:

| Alert | Sample condition | Receiving owner |
| --- | --- | --- |
| Portal journey failure | Consecutive synthetic journey failures | Portal platform team |
| Catalog API degraded | Error ratio/latency exceeds SLO | Backstage backend owner |
| Integration stale | No successful fetch past TTL | Integration owner |
| Target service unhealthy | Service SLO burn or business failure | Component owner |
| Catalog ingestion errors | Rising processing errors or overdue refreshes | Catalog/platform owner |
| TechDocs stale | Build/publish failures or overly old source revision | Documentation/entity owner |

Thresholds should be grounded in baselines and SLOs. Avoid firing on single transient 500s from external APIs; use rates, durations, impact, and deduplication.

Integration alerts must indicate that queries are failing. Target alerts must indicate that the service is breaching guardrails. The two alert classes require distinct runbooks.

## 16. Triage Workflows When Statuses Diverge

### Scenario A — Portal Green, Service Red

1. Check portal journey SLIs.
2. Open the target's status card and inspect `source`, `observedAt`, and `fetchedAt`.
3. Cross-check monitoring/APM and business SLIs.
4. Inspect workloads, dependencies, and active alerts.
5. Contact the Component owner via Catalog ownership.
6. Do not blame the portal if it is accurately reporting an unhealthy target.

### Scenario B — Portal Red, Service Green

1. Check synthetic portal journeys and backend APIs.
2. Check auth, Catalog, and frontend/backend deployments.
3. Check the service's status in independent monitoring.
4. If the target remains healthy, classify as a portal incident.
5. Use direct monitoring/service runbooks while the portal recovers.

### Scenario C — Integration Red, Target Unknown

1. Identify which integration API is failing and its status code.
2. Check credentials, quotas, DNS, TLS, and network from the backend.
3. Check the last successful observation and TTL.
4. Display target as `unknown`/`stale` when no fresh signal exists.
5. Check the target via independent monitoring if needed.

### Scenario D — Catalog Green, Owner or Metadata Stale

1. Check source location and last successful refresh.
2. Inspect provider/processor errors.
3. Compare source descriptor against identity provider.
4. Verify owner Group and relations.
5. Refresh per Catalog procedure and verify the entity post-ingestion.

## 17. Entity Page Status Card Example

A well-designed card presents layered status:

~~~text
Payments API

Portal
  Healthy — Entity page loaded 180 ms ago

Integration: Monitoring
  Healthy — Last query 25 seconds ago

Runtime
  Degraded — 5xx ratio 2.8%, threshold 1%
  Observed at 10:32:15 UTC

Catalog metadata
  Healthy — Last refresh 7 minutes ago

TechDocs
  Available — Published revision 8f2c1ab
  Latest source revision is 12 minutes newer

Owner
  group:default/payments-team
  On-call: payments-primary
~~~

In this example, the portal is working and fetching monitoring data, while the service runtime is degraded and TechDocs may be lagging behind source. Users do not have to guess from a single color badge.

### 17.1. UX Requirements

- Display source name and timestamps.
- Distinguish "no data" from "system unhealthy".
- Provide links to original dashboards/alerts.
- Display owner and escalation routes.
- Use consistent colors/labels for identical status semantics.
- Never let stale data appear identical to live data.
- Support loading, partial failure, and permission-denied states.

## 18. Security and Access Control for Health Data

Health data can reveal dependency names, topology, clusters, alerts, releases, or vulnerabilities. Classify and protect it:

- The frontend receives only data the user is authorized to view.
- Backend plugins hold credentials and execute queries.
- Integration APIs use read-only scopes when only reading.
- Never put secrets or raw error payloads into Catalog annotations.
- `detailsUrl` must respect source system permissions.
- Never let public status endpoints leak sensitive topology.
- Logs must be redacted with appropriate retention.

If a user lacks permission to view a source dashboard, the portal may display an authorized summary while hiding sensitive links/details. Never use a 403 error to conclude a target is unhealthy.

## 19. Testing Status Models and Failure Scenarios

Tests should verify not only healthy states, but also stale data and source errors:

| Scenario | Portal | Integration | Target | Expected outcome |
| --- | --- | --- | --- | --- |
| Normal | Healthy | Healthy | Healthy | Fresh signals displayed |
| Target degradation | Healthy | Healthy | Degraded | Portal stays usable, service warns |
| Monitoring API down | Healthy | Unhealthy | Unknown | Target not assumed unhealthy |
| Cached data expired | Healthy | Unhealthy | Stale/Unknown | Old timestamp and source error shown |
| Portal backend down | Unhealthy | Unknown | Healthy | Service may still operate outside portal |
| Catalog refresh failed | Healthy | Catalog stale | Runtime healthy | Metadata freshness warns separately |
| TechDocs build failed | Healthy | Docs pipeline failed | Runtime healthy | Published docs may still be readable |
| Permission denied | Healthy | Forbidden | Unknown | Missing permission shown, no false red |
| Maintenance declared | Healthy | Available | Maintenance | Window and confirming source shown |

### 19.1. Testing Freshness

1. Send a status with current `observedAt` and future `expiresAt`.
2. Verify the status renders.
3. Advance past `expiresAt`.
4. Verify the status transitions to `stale`.
5. Trigger a source timeout.
6. Verify the portal still renders and reports last known time.

### 19.2. Testing Partial Failures

Disable one sandbox integration. Verify Catalog entity pages and TechDocs still load if independent of that integration. Verify other cards do not hang alongside it.

### 19.3. Testing Independent Target Health

Keep Backstage and integration queries working while simulating business errors on the target. Verify the status card reflects target `degraded` even while the portal is `healthy`.

## 20. Lab: Building a Dashboard Separating Portal and Target Health

### Context

The developer portal manages 20 services and displays:

- Catalog ownership and lifecycle.
- CI pipeline status.
- Kubernetes workloads.
- Monitoring SLOs.
- TechDocs.

An incident occurs: Backstage home still loads, yet the Monitoring API is timing out. A live payment service is experiencing rising error rates, while its status card continues showing `healthy` from an expired cache.

### Part A — Design the Health Contract

1. Define the status enum: `healthy`, `degraded`, `unhealthy`, `unknown`, `stale`, `maintenance`, and `not-configured`.
2. Define `signalType` values for portal, integration, workload, SLO, Catalog, and docs.
3. Define `observedAt`, `fetchedAt`, and `expiresAt`.
4. Identify the source of truth and `detailsUrl` for each signal.
5. Select TTLs matching update frequencies.

**Deliverable:** health contract and status dictionary.

### Part B — Define SLIs/SLOs

1. Select 3 critical portal journeys.
2. Define SLIs for Catalog API, login, and Scaffolder task creation.
3. Pick one service as target health.
4. Define business SLIs, error rate, and latency guardrails.
5. Write separate SLOs for the portal and the service.

**Deliverable:** SLI/SLO specification.

### Part C — Build the Status Aggregator

1. Write an adapter fetching status from a mock Monitoring API.
2. Normalize responses into `HealthSignal`.
3. Add caching and timeouts.
4. Apply TTL and `unknown`/`stale` behavior.
5. Ensure one slow dependency never hangs the entire entity page.

**Deliverable:** adapter/aggregator and test cases.

### Part D — Display in Backstage

1. Create an entity card or plugin component.
2. Display portal, integration, runtime, Catalog, and TechDocs separately.
3. Show source and timestamps.
4. Link statuses to entity owners and monitoring dashboards.
5. Verify permissions and graceful degradation.

**Deliverable:** UI mock or implementation lab.

### Part E — Incident Drill

1. Keep the portal healthy.
2. Force the monitoring adapter to time out.
3. Raise the target service's error rate past threshold.
4. Verify the card switches to `unknown`/`stale` and target status is not assumed.
5. Restore the integration.
6. Verify fresh status updates and timestamps advance.

**Deliverable:** incident timeline, dashboard screenshots, and recovery notes.

## 21. Runbook Templates

### Portal Availability Degraded

1. Check frontend synthetics, auth, and Catalog/Scaffolder APIs.
2. Check Backstage backend replicas, restarts, CPU/memory, and database/task storage.
3. Check deployment revisions and recent config/plugin changes.
4. Determine scope: portal-wide or single route/plugin.
5. Recover the portal per backend/frontend runbooks.
6. Verify end-to-end journeys.

### Integration Health Degraded

1. Identify the integration, endpoint, and status code.
2. Check credentials, permissions, DNS, TLS, proxies, and quotas.
3. Check source API latency/errors.
4. Keep the portal in the appropriate degraded/unknown mode.
5. Use cached read-only status within TTL with explicit timestamps.
6. Never loosen permissions or bypass auth just to make a card green.

### Target-System Health Degraded

1. Open the independent monitoring source.
2. Check SLIs/SLOs, workloads, and dependencies.
3. Look up owner/on-call from the Catalog.
4. Execute the target service's incident response.
5. Verify business flows and SLOs post-recovery.
6. Reconcile status cards against the source once fresh data arrives.

### Catalog/TechDocs Freshness Degraded

1. Check source locations and provider refreshes.
2. Inspect processing errors and source revisions.
3. Check the TechDocs build/publish pipeline.
4. Verify entity owner and docs owner.
5. Refresh/build per procedure.
6. Confirm displayed revisions match source.

## 22. Observability Effectiveness Metrics

| Metric | Meaning |
| --- | --- |
| Portal journey success | Users complete core journeys |
| Target status freshness | Runtime signals stay within TTL |
| Unknown status ratio | Share of subjects lacking reliable data |
| Integration error rate | Stability of integration APIs |
| Stale cache duration | How long the portal relies on expired data |
| Detection delay | Lag from target degradation until cards/alerts reflect it |
| Misclassification rate | Ratio of integration failures mislabeled as target failures or vice versa |
| Ownership resolution | Ratio of alerts/entities with reachable owners |

The goal is to shorten detection and diagnosis times while reducing false statuses. Never optimize by turning `unknown` into `healthy`.

## 23. Evaluation Rubric

| Criterion | Points | Evidence |
| --- | ---: | --- |
| Distinguish portal, integration, target, and freshness | 15 | Model and diagram |
| Separate SLIs/SLOs for portal and target | 10 | SLO specification |
| Health contract with source and timestamps | 15 | Schema/status dictionary |
| Status aggregator with TTL/timeout/cache | 15 | Code or pseudocode and tests |
| UI handles partial failure accurately | 10 | Card/mock or screenshots |
| Graceful degradation and security | 10 | Permission/timeout tests |
| Alerts/runbooks and ownership | 10 | Runbook/alert mapping |
| Lab and incident verification | 15 | Timeline, evidence, recovery |
| **Total** | **100** | |

**Failure conditions:** concluding all services are healthy from a portal home 200; concluding a target service is unhealthy from a monitoring API failure; keeping a green badge after TTL expiry; or leaking integration secrets to the frontend.

## 24. Operational Checklist

### Portal

- [ ] Synthetic journeys cover login, Catalog, and Scaffolder.
- [ ] Separate SLIs/SLOs exist for frontend and backend APIs.
- [ ] Alerts follow user impact and error budgets.
- [ ] Dashboards track deployment revisions, restarts, and saturation.

### Integrations

- [ ] Every integration has a clear owner, source, and credential scope.
- [ ] API calls enforce timeouts, caching, and bounded retries.
- [ ] 401/403/429/5xx are properly distinguished.
- [ ] On query errors, target status transitions appropriately to `unknown`/`stale`.
- [ ] Secrets never traverse the frontend or logs.

### Target Systems

- [ ] Runtime status comes from trustworthy monitoring/health sources.
- [ ] Workload, SLO, and business health are separated.
- [ ] `observedAt`, `fetchedAt`, and `expiresAt` are recorded.
- [ ] Status cards link to owners and source dashboards.
- [ ] `maintenance` and `not-configured` states are supported.

### Catalog and Documentation

- [ ] Catalog freshness is monitored separately from runtime health.
- [ ] Processing errors and owner resolution have dashboards.
- [ ] TechDocs availability is distinct from TechDocs build freshness.
- [ ] Time-series telemetry is never stored in Catalog annotations.

### Recovery

- [ ] Separate runbooks exist for portal, integration, target, and Catalog/Docs.
- [ ] Partial failures and stale data are tested.
- [ ] Post-recovery status reconciliation procedures exist.
- [ ] Incidents are not closed until business SLIs recover.

**Key takeaway:** Backstage can be operating normally while a displayed service is failing; a service can be healthy while the portal or an integration is unreachable. Measure each plane using the right source, attach timestamps and TTLs to data, display `unknown` when evidence is lacking, and keep portal SLOs separate from target-system SLOs.
