# Providing Dashboards Tailored to Development Team Needs

A developer creates the `billing-api` service from the Internal Developer Platform (IDP) **“HTTP API” golden path**. The default dashboard shows CPU, RAM, pod count, and a few aggregate charts. When customers report slow payments, the developer still does not know **whether the error rate is rising, which endpoint is slow, since when, after which deploy, or where to open related traces and logs**. Meanwhile, a team operating a background worker uses the same HTTP dashboard and cannot see **message age in the queue, job retry counts, or task completion duration**.

A dashboard is only genuinely useful when it serves a **specific question and decision** for its user. In the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module, the IDP is **an internal product** helping developers self-serve service creation, resource provisioning, and deployment through paved paths, backed by a service catalog, templates, self-service APIs, and guardrails. Dashboards must be part of that experience: **provisioned upon service creation, selected by workload type, scoped to the right environment, tied to the right owner, linked to investigation evidence, and safely customizable**.

This lesson in the **Application Observability** chapter explains how to design dashboards around real development team needs, turn logs/metrics/distributed traces into actionable views, automate dashboard-as-code in golden paths, manage permissions and costs, test effectively, and measure usability. Metric names, paths, commands, and configurations below are **illustrative examples**, not the default API or schema of an existing platform.

## 1. A Dashboard Is a Decision Interface, Not a Chart Collection

A good dashboard walks the viewer through a chain of questions:

1. **Is there an incident or quality degradation?** Service status, SLI/SLO, error rate, latency, and trends.
2. **What is the scope of impact?** Affected environment, API route, traffic slice, queue, dependency, or version.
3. **What changed?** Releases, configuration, resources, rollouts, and dependencies around the incident start time.
4. **Where should I investigate?** Logs and traces filtered by service/environment/time; runbooks and owner.
5. **Who needs to act?** Service owner/on-call, authorized operators, and escalation paths.

If a dashboard only answers “CPU is at 80%” without helping distinguish **cause from effect**, developers end up hopping across multiple tools to assemble context manually.

### 1.1. Three Dashboard Tiers That Should Stay Separate

| Tier | Primary Users | Core Question | Examples |
|---|---|---|---|
| **Service health** | Developers, on-call engineers | Are users being impacted? | Rate, errors, duration, SLO |
| **Diagnostic / dependency** | Debuggers, component developers | Where is the bottleneck? | Database latency, thread pool, queue backlog, pod restarts |
| **Platform / fleet** | Platform Team, golden-path owners | Which services lack observability or violate standards? | Collector drops, dashboard coverage, ingest cost, metadata drift |

Do not cram every tier onto one screen. A developer opening a service page needs **health first, explanation next, and deep details on demand**. The Platform Team needs a fleet view to catch template bugs, but not everything the platform team tracks belongs on a developer's service dashboard.

### 1.2. “Dashboard Exists” Differs from “Dashboard Is Usable”

A golden path that generates a dashboard link still falls short if:

- The link opens a blank page because metric names do not match the running exporter.
- Filtering for `billing-api` mixes `staging` and `production`.
- A developer who just created the service lacks permission to view logs/traces.
- Request duration charts label milliseconds as seconds.
- Routes containing user IDs generate tens of thousands of series, making queries unusable.
- Panels report “No Data” without distinguishing zero traffic from a broken pipeline.
- Alerts notify an old team after service ownership changed.

**The IDP's bar is post-deploy self-diagnosis**, not merely succeeding at importing a dashboard JSON file.

## 2. Start from Users and Their “Jobs to Be Done”

Not every development team has the same workflow. When choosing default dashboards, identify the **persona, moment of use, and next action**.

| Persona | When Opening the Dashboard | First Thing Needed | Next Action |
|---|---|---|---|
| **Developer who just deployed** | Verifying service behavior | Real/synthetic requests, errors, current release | Open traces/logs for the new version |
| **Service on-call** | Responding to alert/incident | SLO burn, error rate, latency, impact scope | Triage and follow runbook |
| **Developer investigating regression** | Comparing before/after deploy | p95/p99 latency, dependencies, release markers | Inspect slow traces and config diffs |
| **Backend engineer on worker** | Jobs slow/backlogged | Queue age, depth, processing duration, retries/failures | Distinguish worker shortage from dependency failure |
| **Tech lead/service owner** | Weekly quality review | SLOs, incidents, error budget, growth trends | Prioritize engineering work and capacity |
| **Platform engineer** | Improving golden paths | % services with telemetry, Collector health | Fix shared templates/pipelines |
| **Preview environment developer** | Testing a PR branch | Service/preview instance, post-deploy errors | Debug before merging |

### 2.1. Use Real Questions as Design Input

A short pilot-team survey might ask:

- When a deployment fails, what do you need to know in the **first 30 seconds**?
- During your last on-call shift, how many tools did you switch between to find the cause?
- Do you want to inspect traffic for the entire service or a specific route/worker/queue?
- Who is authorized to view production errors, sensitive logs, and cross-service traces?
- Do you need to compare today with yesterday or before/after a release?
- Which charts do you actually use to make decisions, and which have you never opened?

The platform team should start with a **minimal dashboard covering most tasks**, then let application teams extend it via profiles. Avoid packing dozens of panels just because the metrics backend can return them.

## 3. Classify Workloads Before Choosing Panel Sets

HTTP APIs, asynchronous workers, batch processes, message consumers, and preview environments have different **definitions of “healthy.”**

| Workload Type | Key Signals | What Not to Apply by Default |
|---|---|---|
| **HTTP/gRPC API** | Request rate, error rate, duration, availability/SLI, dependencies | Queue metrics if the service has no queue |
| **Background worker** | Jobs/s, failures/retries, processing time, backlog, queue age | HTTP success rate as primary SLO |
| **Event consumer** | Consumer lag, throughput, age of oldest event, handling errors | Treating messages received as tasks completed |
| **Scheduled batch** | Last run, success/failure, duration, freshness, schedule delay | Treating “no traffic” as a default failure |
| **Data pipeline** | Input/output volume, freshness, lag, validation failures, completeness | CPU/memory alone does not reflect data correctness |
| **Preview/sandbox** | Provisioning success, PR errors, resource TTL, traffic presence | Production on-call paging and strict production SLOs |
| **Database dependency** | Query duration/errors, connection saturation, locks per authz | Full query text or credentials on dashboards |

You can offer **dashboard profiles** such as `http-service-v2`, `worker-v1`, `scheduled-job-v1`, and `preview-v1`. A service with both an HTTP API and a worker may need **two workload dashboards** under the same catalog service page.

### 3.1. HTTP API: User Perspective First, Infrastructure Second

For HTTP APIs, the **RED** model works well:

- **Rate:** requests over time, by route pattern and environment.
- **Errors:** failure ratio per the service's quality definition—not all 4xx responses are system errors.
- **Duration:** latency distribution (p50/p95/p99), not just averages.

Follow-up panels can cover saturation (CPU, memory, connection pools), dependency latency, throttling, GC, or pod restarts. Do not make CPU the “primary health indicator,” because CPU can be high while every request meets its SLO, or low because an error stops traffic from reaching the app.

### 3.2. Workers and Message Consumers: Backlog Needs Wait Time

A queue with 1,000 messages is not necessarily bad if throughput is 10,000 messages/s; a queue with 100 messages whose oldest item is 30 minutes old could be a severe incident. Display both:

- **Queue depth** and **age of oldest unprocessed message**.
- Jobs consumed/completed/failed per time window.
- Retry counts, retry reasons, and dead-letter queues.
- Processing duration and active/available workers.
- Time from event creation to user-visible result (*end-to-end completion latency*).
- Dependency latency/throttling if causing backlog growth.

**Do not conflate “message received” with “business task completed”**: a job may retry, be canceled, or leave resources partially created.

### 3.3. Batch and Scheduled Jobs: Freshness Matters More Than Throughput

A nightly job should show:

- **Last run** outcome and start/end timestamps.
- **Next expected run** or schedule delay indicator.
- Execution duration against baseline and deadline.
- Records processed, data quality, freshness, and retryable errors.
- Job/run ID to query logs/traces.
- Trigger/source, version, and schedule owner.

Reporting “service down” simply because a scheduled job receives no HTTP requests is semantically wrong.

## 4. Structure Dashboard Layout Around Investigation Flow

An intentional design flows from **overview → breakdown → evidence → action**.

~~~mermaid
flowchart TD
    A["Service catalog: select service and environment"] --> B["Service overview: health + SLI/SLO"]
    B --> C{"Symptoms present?"}
    C -->|Errors rising| D["Filter route / status class / release"]
    C -->|Latency rising| E["Histogram, dependencies, queues"]
    C -->|No data| F["Check traffic and telemetry pipeline"]
    D --> G["Deep link to logs / traces for same time range"]
    E --> G
    F --> H["Collector/SDK/metadata troubleshooting"]
    G --> I["Runbook + owner + remediation actions"]
    H --> I
~~~

### 4.1. Regions on an HTTP Service Page

| Region | Panels / Metadata | Purpose |
|---|---|---|
| **Header** | Service, owner, on-call, environment, version, time range, catalog link | Confirm you are looking at the right target |
| **Health** | Availability/SLI, error rate, request rate, latency | Determine impact severity |
| **Changes** | Deployment markers, rollback/feature flag events | Correlate anomalies with changes |
| **Breakdown** | Top failing/slow routes, status classes, versions | Narrow down scope |
| **Dependencies** | Database/HTTP client errors/latency, queue state | Locate root bottleneck |
| **Runtime** | Pod restarts, saturation, connection pools | Investigate capacity |
| **Evidence** | Log/trace links, exemplars, correlation, recent incidents | Gather proof |
| **Actions** | Runbook, status page, escalation, authorized operations | Decide next steps |

For workers, the **Health** region swaps in throughput/lag/failures and completion SLIs; the remaining regions can keep a similar layout.

### 4.2. Right-Size the Detail

- Never **mix environments** by default; production should have clear visual distinction to prevent mistakes.
- Avoid **dozens of default filters**; start with service, environment, time range, and optionally route/component.
- When a user changes the time range, every panel and deep link must update to the same window.
- Use consistent units across panels, clearly stating denominators and which requests are counted.
- On percentile panels, display request volume alongside to avoid drawing conclusions from tiny samples.
- For errors, distinguish **system failures** from **expected business rejections**, per the SLI contract.
- Never allow a “No Data” panel to be implicitly read as “0 errors.”

## 5. Data and Identity Must Be Accurate Before Making Charts Pretty

A dashboard is only trustworthy when logs, metrics, and traces share accurate **service identity and environment**.

| Field | Purpose | Suggested Authoritative Source |
|---|---|---|
| `catalogEntityId` | Durable service ID | Service catalog |
| `service.name` / `service.namespace` | Telemetry grouping | Golden-path/deployment metadata |
| `deployment.environment.name` | Dev/staging/production/preview | Platform-issued deployment target |
| `service.version` | Before/after release comparison | Build artifact/deployment |
| `component` | API/worker/consumer | Registered runtime profile |
| `clusterId` and workload metadata | Runtime drill-down | Orchestrator/Collector enrichment |
| `ownerTeamId` and `onCallPolicyRef` | Escalation routing | Catalog/on-call resolver |
| `telemetryProfileVersion` | Metrics and dashboard contract | Platform registry |

`catalogEntityId`, `ownerTeamId`, and `component` may be internal custom attributes and should not be assumed to be standard OpenTelemetry properties. **Self-reported owners from app telemetry are not proof of authorization**; view permissions and alert routing must use trusted catalog/IAM sources.

### 5.1. Service Name Is Not a Global Key

Two teams can both name a service `api`. The same `billing-api` exists in `staging` and `production`. Therefore, queries must scope at least by **tenant/catalog identity/environment**, not just a `service.name` label.

In real deployments, the observability backend must verify tenant and object-level read permissions. A URL parameter `service=billing-api` does not replace authorization.

### 5.2. Renames, Ownership Transfers, and Version Changes

- Keep a **stable catalog ID** across service renames, maintaining aliases/query mappings for older telemetry.
- Dashboards fetch the **current owner/on-call** for action; historical reports can reference the owner at event time.
- Display deployed versions as context rather than creating a new dashboard per release when service-level continuity is needed.
- If metadata is missing or mismatched, surface an **identity mismatch/no telemetry** state instead of silently merging data into a similarly named service.

## 6. Design SLIs/SLOs Before Building Alert Panels

A **Service Level Indicator (SLI)** measures quality, such as the ratio of valid requests served successfully. A **Service Level Objective (SLO)** sets the target for that SLI over a time window, such as a minimum success rate over 28 days.

Dashboards help interpret SLOs, but **SLIs must reflect user experience**, not simply CPU or ready pod counts.

### 6.1. Choosing SLIs by Workload

| Workload | Suggested SLI | Must Explicitly Define |
|---|---|---|
| HTTP API | Ratio of valid requests not failing due to server | Valid requests, which statuses count as errors, excluded routes |
| HTTP API latency | Ratio of requests meeting latency threshold | Routes, threshold, population, time window |
| Worker | Ratio of jobs completing before deadline | Start/end boundaries, retries/cancellations |
| Event consumer | Ratio of events processed within deadline | Age/freshness, success conditions |
| Data pipeline | Ratio of accurate data arriving on time | Data source, completeness, validation |
| Preview environment | Ratio of environments created and ready on time | Provisioning lifecycle, TTL, teardown |

**Do not mechanically use “HTTP 2xx / all requests.”** Expected 3xx or 4xx responses can represent correct behavior; some 429 throttling responses may impact SLOs depending on the contract.

### 6.2. SLOs and Error Budgets on Dashboards

For a 99.9% availability SLO over a chosen window, the **error budget** is 0.1% of valid requests in that window under a request-based SLI model. Application teams can monitor error budget burn rate rather than staring only at instantaneous error rates.

| Panel | Actionable Value |
|---|---|
| Current SLI vs. objective | Is the service meeting its target? |
| Error budget remaining | How much risk margin is left? |
| Burn rate (across multiple windows) | Is degradation severe enough to page immediately? |
| SLI volume/denominator | Are there enough samples to conclude? |
| Recent SLO-impacting incidents | Are issues recurring? |

Targets and alert thresholds must be agreed upon with the service owner based on user impact. **Never apply a blanket 99.9% across previews, batch jobs, and production APIs** just so dashboards share the same number.

### 6.3. Dashboards Differ from Alerts

Dashboards support **exploration and diagnosis**; alerts require **an accountable person to take action**. A panel showing 90% CPU may not merit a page; severe SLO burn may merit a page even when CPU looks normal.

Alerts need: meaningful conditions, severity, owner/on-call, dashboard link scoped to the same time range, runbook, and noise suppression. Dashboards should surface alert context, but **not every panel needs an alert**.

## 7. Example Metric Contract and PromQL for an HTTP Service

This example uses a **standardized Prometheus-compatible schema specific to the IDP**, avoiding the assumption that every OpenTelemetry exporter emits identical metric names. Suppose the platform publishes:

~~~text
idp_http_requests_total{
  catalog_entity_id, environment, route, method, status_class
}

idp_http_server_request_duration_seconds_bucket{
  catalog_entity_id, environment, route, method, le
}

idp_http_server_request_duration_seconds_count{
  catalog_entity_id, environment, route, method
}
~~~

Metric names, units, and labels form an **illustrative contract**. In practice, OTel HTTP semantic conventions and backend histogram/counter mappings may differ; dashboard-as-code must pin metric mappings/versions and run contract tests.

### 7.1. 5-Minute Request Rate

~~~promql
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }[5m])
)
~~~

Rates sum across routes/methods/status classes to show requests/s; if metrics carry tenant scope, **the backend must still enforce queries by trusted identity/tenant**. Never rely on browser-supplied filters as the sole tenant boundary.

### 7.2. 5-Minute 5xx Error Ratio

~~~promql
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production",
    status_class="5xx"
  }[5m])
)
/
clamp_min(
  sum(
    rate(idp_http_requests_total{
      catalog_entity_id="svc_billing_01",
      environment="production"
    }[5m])
  ),
  0.000001
)
~~~

This computes `5xx / all requests`, which is **not necessarily the official SLI**: an SLI might exclude health checks, synthetic tests, or client-canceled requests. When sample counts are tiny or the denominator is 0, dashboards should show an appropriate state (“insufficient data”) rather than asserting good/bad quality.

### 7.3. p95 Latency from a Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(idp_http_server_request_duration_seconds_bucket{
      catalog_entity_id="svc_billing_01",
      environment="production"
    }[5m])
  )
)
~~~

With **classic histograms**, this approximates p95 based on bucket boundaries. It is not the “exact measured value of every request,” nor does it transfer verbatim to native histograms or exporters that rename metrics.

To break down p95 by (standardized) route, retain `route` in the grouping clause:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(idp_http_server_request_duration_seconds_bucket{
      catalog_entity_id="svc_billing_01",
      environment="production"
    }[5m])
  )
)
~~~

**Never compute service-wide p95 by averaging per-pod or per-route p95s.** Aggregate valid buckets before estimating percentiles. The `route` label must be a route template such as `/invoices/{invoiceId}/pay`, never a full URL with per-item IDs.

### 7.4. Pair with Traffic Volume

If request rates approach zero, p95 latency can be noisy or absent. Dashboards should place latency beside request volume and flag **low sample size** appropriately. Equal intervals before and after a deployment can be compared, without treating deploy correlation as proof of causation.

## 8. Worker Dashboards: Do Not Just Rename Charts

A worker contract might define:

~~~text
idp_worker_jobs_total{
  catalog_entity_id, environment, job_type, outcome
}

idp_worker_job_duration_seconds_bucket{
  catalog_entity_id, environment, job_type, le
}

idp_worker_queue_oldest_message_age_seconds{
  catalog_entity_id, environment, queue_name
}

idp_worker_queue_depth{
  catalog_entity_id, environment, queue_name
}
~~~

`job_type` and `queue_name` must have bounded values; never use `jobId` as a default metric label.

### 8.1. Essential Panels

| Panel | Meaning | Next Investigation |
|---|---|---|
| Job completions/s | Actual completion rate | Compare against incoming rate |
| Failure/retry rate | Transient vs. persistent errors | Open logs by error code, attempt |
| Queue age/lag | How long users wait | Compare against concurrency, downstream |
| Processing duration p95 | Where workers spend time | Open execution trace |
| In-flight jobs | Running jobs | Check worker saturation |
| Dead-letter queue count | Messages needing intervention | Runbook and replay policy |
| Last successful completion | Has the worker stopped producing results? | Check schedule/health |
| Cancellation/cleanup backlog | Resources left partially provisioned? | Open request workflow |

**Choose the right denominator:** failures per attempted job differs from failures per completed job. A job retried three times should not count as three user requests if the dashboard measures final user-request failure rates. Show **attempt failure rate** and **final request outcome rate** on separate panels.

### 8.2. Example Job Failure Rate

~~~promql
sum(
  rate(idp_worker_jobs_total{
    catalog_entity_id="svc_worker_01",
    environment="production",
    outcome="failed"
  }[10m])
)
~~~

This is **failure throughput**, not failure ratio. To get a ratio, divide by the corresponding job/attempt denominator in your schema. Dashboards must display accurate labels and units rather than calling every error metric an “error rate.”

## 9. Linking Dashboards to Logs and Distributed Traces

Dashboards should never be an investigation dead end. From an error spike, developers must be able to jump to **filtered log search** and **trace search** for the exact service, environment, and time range.

~~~mermaid
flowchart LR
    A["Dashboard: 5xx rising on billing-api / prod"] --> B["Filter: route, status class, release, time"]
    B --> C["Structured logs: error.code + trace_id"]
    B --> D["Trace search/exemplar: slow/error requests"]
    D --> E["Spans for database, auth, downstream"]
    C --> F["Request/job/correlation reference"]
    E --> G["Runbook / recent deploy / owner"]
    F --> G
~~~

### 9.1. Deep Links Must Carry Accurate Context

When clicking a panel, links should pass/preserve:

- Verified **service/catalog ID** and environment.
- **Start/end time** matching the observed spike.
- Standardized route/status/error code, when present.
- Trace ID or exemplar reference when supported by the backend.
- Tenant/access control context from the authenticated session, **never tokens embedded in the URL**.

A URL containing `service=billing-api` **is not permission to read logs**. Logs and traces can be more sensitive than metrics; the backend must authorize object, tenant, environment, and data class before returning results.

### 9.2. Combining Three Signals Without Cramming Everything into Metric Labels

| Data | Where It Belongs | Why |
|---|---|---|
| `traceId`, `requestId`, `jobId` | Logs/traces and policy-governed audits | High cardinality; used for individual investigation |
| Templated `http.route` | Metrics, traces, and logs | Controlled cardinality |
| `service.name`, environment, version | OTel resource metadata/metric selectors | Connects data to the catalog |
| Standardized error code | Logs and metrics (if finite set) | Explains root cause |
| Full URL, raw SQL, payload, token | **Exclude** from default telemetry | PII/secret exposure and cost |

**Trace sampling** can omit traces for specific requests. Dashboards must never imply “nothing happened” simply because no trace was found. Metrics and logs provide complementary evidence; exemplars are used only when supported by the pipeline and permitted for the viewer.

### 9.3. Alerts and Traces Spanning Multiple Teams

A trace can cross two tenants or multiple services. Trace visibility must be enforced by backend policy. Never expose all spans simply because someone knows a trace ID from a shared service; partial views, redaction, or access denial may be required.

## 10. Connecting Dashboards to the Service Catalog and Owners

The service catalog is the **default entry point** for developers locating dashboards after scaffolding from a template.

### 10.1. Catalog Metadata for Dashboards

~~~yaml
# Illustrative catalog data fragment, not a specific tool's schema.
service:
  id: svc_billing_01
  name: billing-api
  namespace: payments
  ownerTeamId: team-payments
  runtimeProfiles:
    - workload: http-api
      environment: production
      cluster: cluster-east-1
      dashboardProfile: http-service-v2
    - workload: worker
      environment: production
      cluster: cluster-east-1
      dashboardProfile: worker-v1
  observability:
    dashboards:
      - dashboardRef: dashboard://svc_billing_01/production/http
      - dashboardRef: dashboard://svc_billing_01/production/worker
    logsRef: logs://svc_billing_01/production
    tracesRef: traces://svc_billing_01/production
    runbookRef: docs://services/billing-api/operations
    onCallPolicyRef: oncall://teams/payments-primary
~~~

These `Ref` values are logical identifiers, **not secret URLs or standard APIs**. The Portal resolves them into deep links matching the backend and current permissions. Never embed tokens, credentials, or raw queries containing sensitive details in URLs.

### 10.2. Which Owner Receives Alerts?

A service may have a product owner, budget owner, data owner, and operations owner. Production latency alerts should reach the **operationally accountable on-call**, not automatically notify every approver from resource provisioning requests.

When ownership changes:

1. The catalog updates the record and preserves history per policy.
2. Alert routing looks up the **current owner/on-call** using the stable service ID.
3. Dashboards do not need to be recreated just because a team changed.
4. Authorized historical viewers can still see the previous owner.
5. If an owner is unresolved, expose a transparent **triage fallback** and metadata drift alert rather than silently making the Platform Team the real owner.

### 10.3. Dashboards Should Surface Dependencies and Deployments

From the service page, link to:

- Catalog resources: PostgreSQL, queues, namespaces, clusters.
- Deployments/releases, image versions, and feature flag changes where valid data exists.
- Related runbooks and incidents.
- Current owner/on-call and appropriate incident support channels.

Do not assume a dependency with rising latency is the **sole root cause**; treat it as a hypothesis for further investigation.

## 11. Dashboard-as-Code: Versioned and Testable Product Artifacts

If every developer has to hand-craft dozens of panels, the IDP is not yet providing dashboards by default. **Dashboard-as-code** lets the Platform Team author, upgrade, and test reusable profiles.

A conceptual configuration:

~~~yaml
# Pseudoconfiguration, not standard Grafana/Prometheus syntax.
dashboardProfile:
  id: http-service-v2
  version: 2
  intendedFor:
    - http-api
    - grpc-api
  owner: platform-observability
  requires:
    - verifiedCatalogEntityId
    - environment
    - metricContractVersion
    - serviceOwner
  variables:
    catalogEntityId:
      source: serviceCatalog
      immutableInViewerScope: true
    environment:
      source: authorizedDeploymentEnvironments
    timeRange:
      default: last-1h
    route:
      source: observedRouteTemplates
      optional: true
  panels:
    - id: service-health
      title: Service health and SLO
      metricContract: idp-http-v2
    - id: request-rate
      title: Requests per second
      unit: requests_per_second
    - id: error-rate
      title: Server error ratio
      unit: ratio
    - id: latency-p95
      title: p95 server request latency
      unit: seconds
    - id: route-breakdown
      title: Slow and failing routes
    - id: dependency
      title: Dependency duration and failures
    - id: runtime
      title: Pod restarts and saturation
  links:
    - logs
    - traces
    - runbook
    - serviceCatalog
  access:
    enforceAtObservabilityBackend: true
  checks:
    - metricQueriesValid
    - requiredVariablesBound
    - noHighCardinalityLabels
    - linksAuthorized
    - unitsCorrect
~~~

**Note:** `immutableInViewerScope` and `metricQueriesValid` are conceptual constraints. Writing them into YAML **does not automatically enforce authorization or validation**. You need an actual generator/controller/backend to implement, test, and manage their lifecycle.

### 11.1. Separate Standard Templates from Custom Extensions

A clean pattern:

- **Base dashboard** owned by the Platform Team, aligned with the standard telemetry profile.
- **Extensions** managed by service teams for business metrics, custom dependencies, or runbooks.
- **Generated links** created from catalog and deployment mappings.
- **Ownership/routing** resolved from governance sources, uneditable by viewers to widen data access.
- **Version pinning** so services on older templates still view compatible dashboards.

Do not let users directly edit generated base dashboards in ways that block future upgrades. Allow “forking” or adding extensions with clear boundaries and merge workflows.

### 11.2. Dashboard Versions and Metric Contracts Must Evolve Together

When upgrading OTel semantic conventions or exporters, metric names, histogram shapes, and label names may change. If dashboard `http-service-v2` expects old metric names while the service emits new ones, panels go blank.

You need:

1. `telemetryProfileVersion` and `dashboardProfileVersion` recorded in the catalog.
2. Pipeline contract tests for names, units, labels, and histogram semantics.
3. Compatibility/migration windows for recording rules and queries when needed.
4. Tracking of service upgrade adoption and panels lacking data.
5. Rollback/recovery paths if profile upgrades break visibility.

## 12. Provisioning Dashboards via Self-Service Workflows

A service-creation action should emit the dashboard as a **golden-path postcondition** or a service-type-dependent step with clear status reporting.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant Portal as IDP Portal / API
    participant Catalog as Service catalog
    participant Deploy as Deployment pipeline
    participant Obs as Observability platform

    Dev->>Portal: Create service from template
    Portal->>Catalog: Register service, owner, workload profile
    Portal->>Deploy: Create repo/build/deploy with telemetry defaults
    Deploy->>Obs: Register dashboard profile, query scope, links
    Obs-->>Catalog: Dashboard reference created
    Deploy->>Obs: Synthetic telemetry verifies ingest
    Obs-->>Deploy: Validate metrics/logs/traces against profile
    Deploy-->>Portal: Deployment result + dashboard status
    Portal-->>Dev: Open service catalog and dashboard
~~~

### 12.1. Do Not Report False Success When Dashboards Are Empty

Define the **action contract**:

- For simple experimental services, a dashboard without ingested data yet can surface a **warning** with retry/troubleshooting paths.
- For production golden paths requiring observability before serving traffic, treat the dashboard/telemetry smoke test as a **mandatory postcondition** before transitioning to ready.
- Either way, distinguish **dashboard created**, **user authorized to open**, and **data actively flowing**.

Do not block a request forever just because a sample trace was dropped by sampling. Smoke tests must account for sampling profiles and include independent collector/ingest verification signals.

### 12.2. Illustrative Request/Result Contract

~~~http
POST /v1/actions/service.http.create/requests
Authorization: Bearer <access-token>
Idempotency-Key: 0fdc3910-7a62-4b38-9077-ace6c599c0c7
Content-Type: application/json

{
  "serviceName": "billing-api",
  "ownerTeamId": "team-payments",
  "environment": "staging",
  "observabilityProfile": "http-service-v2"
}
~~~

`ownerTeamId` here is a **validated selection that the server must cross-check against catalog/IAM**, not proof of client authority. Upon completion, the API can return metadata:

~~~json
{
  "requestId": "req_service_42",
  "status": "SUCCEEDED",
  "result": {
    "catalogEntityId": "svc_billing_01",
    "environment": "staging",
    "observability": {
      "dashboardRef": "dashboard://svc_billing_01/staging/http",
      "logsRef": "logs://svc_billing_01/staging",
      "tracesRef": "traces://svc_billing_01/staging",
      "dashboardCreated": true,
      "telemetrySmokeTest": "PASSED"
    }
  }
}
~~~

This output is an **illustrative schema**, and permissions for each view must still be verified by the observability backend. `dashboardCreated=true` does not imply every actor is allowed to view the data.

## 13. Team Customization While Preserving Platform Guardrails

Development teams often need business dashboards: successful payments, rejected order rates, invoicing SLAs, or workflow error budgets.

Clarify responsibilities:

| Area | Platform Provides | Service Team Customizes |
|---|---|---|
| Service identity, tenant, environment | Mandatory from trusted sources | Cannot be spoofed |
| Common RED/USE metrics and log/trace links | Base dashboard + query conventions | Optional additional breakdowns |
| Business metrics | Libraries, examples, label policies | Meaning and ownership |
| SLI/SLO | Framework and templates | Objectives/windows based on impact |
| Alert routing | Resolver + escalation policy | Runbook actions, appropriate severity |
| Dashboard layout | Standard profiles | Extensions, additional panels |
| Secrets/PII/RBAC | Enforced by platform | Cannot be relaxed via dashboard JSON |
| Telemetry cost budget | Infrastructure controls | Prioritizing high-value signals |

### 13.1. Business Metrics Need Clear Contracts

Suppose `billing-api` wants to track `invoice_finalization_total`. The development team must define:

- At what exact point is an invoice considered “finalized”?
- Do retries increment the counter again?
- What finite values can `status` take?
- Should it be a counter or gauge, and what unit?
- Should invoice/customer IDs appear in labels? **No**.
- What alerts/actions can this metric trigger, and who owns them?

If a dashboard claims “Successful invoices” while the counter increments on every retry, viewers get misleading business numbers.

### 13.2. Self-Service Customization Requires Safe Workflows

Offer an “Add panel / Add SLO” mechanism via manifest or form with review/validation:

- Queries can only access tenants/services the user is authorized to view.
- Cap panel counts, query cost, lookback windows, and refresh intervals.
- Validate labels/cardinality, explicit units, and metric contracts.
- Prohibit secrets or tokens in queries/URLs.
- Support previews, diffs, versioning, and rollbacks for dashboard configs.
- Reject queries capable of reading out-of-scope data even if the UI hides those options.

## 14. Environment-Specific Dashboards, Especially Previews

Do not assume every environment shares the same SLOs, alerts, and retention.

| Environment | Display Priority | Typical Policy |
|---|---|---|
| **Local/dev** | Debugging, request/trace samples, active logger | Few alerts, bounded retention/volume |
| **Staging** | Regressions, release comparisons, integration failures | Synthetic traffic and test profiles |
| **Production** | User impact, SLO/error budget, dependencies | Strict RBAC, alerts with owners/runbooks, policy-based retention |
| **Preview** | Specific PR/instance, new feature errors, lifespan | Short-lived dashboards, no production paging by default |

### 14.1. Multi-Instance Preview Environments

If each PR spins up a preview, use:

- The logical service's `catalogEntityId`, if previews belong to the same service.
- `environment=preview` as a stable environment group.
- `previewInstanceId` or deployment ref to differentiate during drill-down.
- PR/commit context for investigation, without turning dynamic IDs into **metric labels across all series** to prevent cardinality growth.

A preview may only need a lightweight dashboard showing HTTP errors, deployment status, logs/traces, and TTL. If every preview spawns full permanent dashboard copies, the IDP accumulates clutter and unnecessary cost.

### 14.2. Preview Teardown Does Not Mean Immediate Telemetry Deletion

When a preview expires after its TTL:

1. Stop/reclaim the workload per lifecycle rules.
2. Archive or expire the dashboard instance per policy, preserving needed history.
3. Log/trace retention continues under its own rules and access controls.
4. Update the catalog so links do not point confusingly to deleted resources.
5. Never delete production telemetry for the logical service just because one preview expired.

## 15. View Permissions, Query Performance, and Cost

Dashboards consolidate rich data into one place; the more convenient they are, the more critical **authorization and load limits** become.

### 15.1. RBAC/ABAC by Service, Environment, and Signal Type

- Authenticate users when opening dashboards or backend APIs.
- Check permissions against **catalog entity/tenant/environment**, not just URLs.
- Logs containing PII or traces with request attributes may need stricter permissions than aggregated metrics.
- Platform operators allowed to edit templates do not automatically get permission to inspect sensitive production data.
- Alert links direct viewers to authenticated sessions; never embed access tokens in query strings.
- Dashboard query variables coming from the browser are **untrusted input**; the backend must enforce tenant scope.
- When owners or services transfer, update permissions and alert routing instead of relying on stale role copies.

### 15.2. Dashboard Performance Is UX

A page that stalls because 40 panels scan 90 days of high-resolution data will be abandoned during an incident. Provide:

- Sensible default time ranges, such as 1 hour for triage.
- Bounded refresh intervals; avoid sub-second polling.
- Recording rules/pre-aggregations for frequently queried SLIs.
- Low-cardinality labels, especially avoiding raw route/user/trace IDs.
- Section/tier-based lazy loading if supported by the backend.
- Separate query permissions/quotas from ingest quotas.
- Clear distinction between query timeouts or backend errors and “0 requests.”
- Visible data refresh timestamps so users do not rely on stale charts.

### 15.3. Expensive Queries Must Be Bounded

A p95 histogram query broken down by every pod, route, version, HTTP method, and status is very expensive. **Pick dimensions matching the question**, cap to top-N, or drill down rather than plotting every series on the overview. For long-term trends, use recording rules and rollup retention.

## 16. Handling “No Data” on Dashboards

“No Data” means **insufficient evidence**, not that the service is healthy or broken.

| Scenario | Possible Cause | What to Check |
|---|---|---|
| New service with no traffic yet | No requests received | Synthetic requests, readiness, deploy state |
| API healthy but metrics blank | Exporter/collector/backend error | Telemetry pipeline health and metric contract |
| HTTP metrics present, no logs | Missing stdout agent or OTLP logs pipeline | Log routing, RBAC, parsing |
| Logs/metrics present, no traces | Sampling/propagation/exporter | Sampling profile and collector spans |
| Only staging is blank | Wrong environment mapping/query | OTel resource attributes, deployment target |
| All panels blank after upgrade | Metric rename/schema drift | Dashboard profile vs. metric contract version |
| Viewer sees blank, operator sees data | RBAC or differing query scope | Access decision, tenant isolation |
| One route has no data | No traffic or route label changed | Route templating/traffic |
| Worker runs only once daily | Selected time range too short | Last run, next expected run |
| Preview expired past TTL | Workload cleanly deleted | Lifecycle and retention |

Include a **“Check telemetry status”** panel or link: when data is missing, users can see whether the service deployed, when telemetry last arrived, whether the collector is dropping records, and who owns the pipeline. Never label a view “No incidents” when an SLI lacks a denominator.

## 17. Testing Dashboards After Deployment, Not Just Validating JSON

A syntactically valid dashboard-as-code file can be completely useless if metrics do not exist, read permissions are wrong, or versions drifted.

### 17.1. Quality Test Matrix

| Scenario | Expected Outcome | Verification Method |
|---|---|---|
| Create HTTP service from golden path | Correct dashboard profile, catalog link | Check request result/catalog |
| Deploy staging and send synthetic request | Rate/latency panels show data | Query backend after ingest |
| Return intentional 5xx | Error rate adjusts accurately | Compare against test request counts |
| Route contains dynamic ID | Metrics use route template | No full URLs emitted as labels |
| Deploy new version | Valid deployment markers and version | Compare metadata |
| SLO view during zero traffic | Displays no-data/insufficient samples | Never fake 100% availability |
| Worker has backlog | Queue age/depth/processing panels update | Synthetic jobs and metrics |
| Worker retries multiple times | Attempts and final outcomes remain distinct | Verify calculation |
| Scheduled job idle in time window | Dashboard avoids false “down” status | Last run and expected schedule |
| Trace sampling active | Links work for kept traces; missing traces explained | Test sampling profile |
| Log contains fake secret | Not exposed in logs/traces/dashboard URLs | Pipeline/query leak test |
| Non-team member has dashboard URL | Denied per policy | Test tenant/role |
| Shared dashboard cache | No data leaked across actors | Cache authz and keys |
| Service changes owner | Alerts route to new owner | Test catalog resolver |
| Service renamed | Historical links remain usable | Aliases/mapping |
| Metric name changes in exporter upgrade | Contract test catches breakage | Test queries and migration |
| Collector disabled | Shows “telemetry unavailable” alert | Never treat no-data as healthy |
| Dashboard query exceeds quota | Overview loads or clear error shown | Query timeouts, fallbacks |
| Preview deleted after TTL | Link shows clear lifecycle state | Production dashboard untouched |
| Catalog service has both API and worker | Two workload dashboards selectable | Profile mapping and ownership |

### 17.2. Testing with Real Users

Beyond contract tests, test a realistic scenario: “After a deployment, p95 latency spikes and a dependency times out. A new team developer opens the service catalog, finds the right environment dashboard, identifies the affected route, opens logs/traces, and knows which runbook to follow.”

Measure **task completion time**, tool switches, Platform Team support questions, and accuracy rate. A dashboard that loads fast technically but leads users to the wrong environment or misinterprets errors still fails.

## 18. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| One CPU/RAM dashboard for all workloads | Fails to reflect user experience | Workload-specific dashboard profiles |
| 50 panels with no guiding questions | Hard to triage | Overview → breakdown → evidence → action |
| Filtering solely by `service.name` | Mixes tenants/envs/colliding names | Stable catalog identity and scope |
| Unversioned dashboard profiles | Metric upgrades blank out panels | Contract/version/migration tests |
| Treating dashboard link creation as telemetry proof | Actual data never arrives | Post-deploy ingest smoke tests |
| Raw URL/user ID in metric labels | High cardinality, possible data leaks | Route templates and allowlists |
| Averaging per-pod p95 values | Inaccurate percentiles | Aggregate histogram buckets properly |
| Treating all 4xx as service failures | Skewed error SLI | Define valid requests and failures |
| Confusing failure throughput with failure ratio | Wrong decisions on workers | Clear units/denominators |
| Reading “No Data” as “0 errors” | Misses telemetry outages | Data quality/pipeline health panels |
| Putting tokens in log/trace links | Leaks access | Backend AuthN/AuthZ, no URL secrets |
| Owner changes while alerts hit old team | Incidents go unhandled | Catalog owner/on-call resolver |
| Using logs/traces as guaranteed audit records | Sampling/retention drops evidence | Separate audit trail for sensitive actions |
| No deployment markers on charts | Hard to pinpoint regressions | Verified release markers |
| Paging on every panel | Alert fatigue | SLO/action-based alerts and runbooks |
| Preview dashboards never cleaned up | Config clutter and cost | Dashboard instance lifecycle |
| Letting teams arbitrarily edit base dashboards | Unupgradeable drift | Base + extensions and versioning |
| Not checking view permissions after link generation | Developers hit 403 or leak data | E2E RBAC tests |
| Unbounded expensive queries during incidents | Dashboards time out | Aggregation, time ranges, and quotas |
| Designing without developer testing | Misaligned with real tasks | Task-based UX testing |

## 19. Measuring Dashboard Success as a Product

Do not measure only “how many dashboards were created.” A dashboard can exist and remain unusable.

| Metric | Question |
|---|---|
| % active services with profile-matched dashboards | Do golden paths cover workloads? |
| % dashboards showing accurate data post-deploy | Does provisioning deliver real value? |
| % catalog deep links opening successfully under authz | Can users access what they need? |
| Time-to-first-dashboard after service creation | Is self-service fast? |
| Time from alert to identifying failing route/dependency | Do dashboards speed up triage? |
| Tool switches or support tickets asking for monitoring links | Is cognitive load decreasing? |
| % SLOs with owner and runbook | Are objectives actionable? |
| Query error/timeout rate and p95 load time | Are dashboards usable under high load? |
| % panels showing No Data due to metric/collector errors | Is data quality reliable? |
| Query/ingest cost by service and profile | Are defaults sustainable? |
| % services adding reviewed business panels | Is extensibility healthy? |
| Developer satisfaction with self-diagnosis | Do dashboards solve real needs? |

Collect dashboard usage analytics moderately; do not turn individual engineers' troubleshooting behavior into unnecessary personal surveillance. The goal is **reducing incident resolution time and repetitive toil**, not chasing chart view counts.

## 20. Pre-Release Checklist for Dashboard Profiles

Before publishing `http-service-v2`, `worker-v1`, or a new profile, verify:

1. **Persona and use case:** who are the primary users, what questions do they answer, and what action follows?
2. **Workload:** HTTP, worker, batch, or preview; under what semantics are health and SLIs defined?
3. **Identity:** from which trusted sources are service ID, environment, component, and version derived?
4. **Data:** do required metrics/logs/traces exist with correct units/labels and arrive after deploy?
5. **Layout:** does the overview surface status and impact scope before deep details?
6. **SLOs/alerts:** are objectives, denominators, time windows, and owners/runbooks published?
7. **Links:** do deep links to logs, traces, deploys, and the catalog preserve matching time ranges and scopes?
8. **Permissions:** does the backend enforce tenant/object/field-level authorization independently of URLs/variables?
9. **Cost:** are queries, refreshes, cardinality, retention, and panel counts within budget?
10. **Lifecycle:** are dashboard/metric contract versions, renames, owner transfers, upgrades, and rollbacks planned?
11. **Validation:** are No Data, synthetic telemetry, sampling, permissions, stale data, and workload variants tested?
12. **DX:** can a newly onboarded developer identify symptoms and investigate within the target time?

### Hands-On Exercise: Designing Dashboards for a Preview Golden Path

The IDP provides a **“Create preview environment for pull request”** action. Each environment includes an HTTP API, background worker, and queue using fake data with a 48-hour TTL. Developers need to spot PR-introduced bugs and grab logs/traces during review; the platform team wants to cap telemetry costs.

Address these scenarios:

**A — Preview API 5xx errors:** the dashboard must highlight request rate, error ratio, affected routes, version/commit, and authorized log/trace links without mixing with production.

**B — Queue backlog grows:** display queue depth **and** oldest message age, plus throughput/retries/failures. Never declare “slow” solely from message count without processing capacity context.

**C — Preview created and then hits TTL:** dashboards carry lifecycle status and avoid broken links to deleted workloads; log/trace history follows independent retention.

**D — Non-team member holds a deep link:** the backend denies unauthorized data access even if the user knows the URL and catalog entity ID.

**E — Exporter failure:** panels never equate “No Data” with “zero errors”; include a telemetry health view and troubleshooting path.

Propose two dashboard profiles (`preview-http` and `preview-worker`) with at most eight primary panels each, write the metric/label contract, describe log/trace deep links, define ownership and retention, and write at least ten E2E tests against real ingested data. Then have a developer outside the design team run through an “API slow after deploy” scenario and note anywhere they still have to ask the Platform Team.

**Dashboards tailored to development team needs are verifiable self-service interfaces, not decorative chart galleries.** When an IDP aligns profiles to workloads, unifies service identity, connects metrics to logs/traces, embeds dashboards in the catalog, and measures triage journeys, developers can detect and investigate issues from day one while the Platform Team reduces manual support and maintains security, performance, and cost guardrails.
