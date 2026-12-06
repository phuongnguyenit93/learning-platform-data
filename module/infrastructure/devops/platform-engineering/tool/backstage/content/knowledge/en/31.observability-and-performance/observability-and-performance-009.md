# Configuring Alerts and Runbooks for Each Platform Capability

> **Chapter:** Observability and Performance. **Module:** DEVOPS_BACKSTAGE — building a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience; developing plugins, integrating DevOps tools, managing identity, and deploying the portal securely. This lesson explains how to design actionable alerts and runbooks for each developer portal capability, from Software Catalog, Scaffolder, and TechDocs to plugins, SCM/CI/CD integrations, identity, and the Backstage backend/frontend itself.

## 1. Objectives and Operational Principles

A developer portal is a platform made of interdependent capabilities. The portal may still open while the Catalog stops updating, templates fail to create repositories, TechDocs fails to build, plugins fail to call APIs, or logins fail. An alert based solely on process status misses these failures.

Observability aims to detect impact on developer workflows early, pinpoint the failing component, and provide safe remediation steps. Every alert should answer:

- Which capability is impacted?
- Which users or workflows cannot complete?
- What is the severity and blast radius?
- Which signals prove the incident?
- Who is the owner and who must be notified?
- What is the first action to mitigate impact?
- How is recovery verified and what are the incident closure criteria?

After this lesson, learners will be able to:

1. Build a service map for the Backstage portal and its dependencies.
2. Select SLIs/SLOs aligned with user experience and platform capabilities.
3. Design alerts for Catalog, Scaffolder, TechDocs, plugins, SCM/CI/CD integrations, identity, and portal runtime.
4. Write rules based on error rate, latency, saturation, freshness, and workflow outcomes.
5. Configure severity, ownership, routing, deduplication, and escalation.
6. Write runbooks covering triggers, triage, mitigation, recovery, and verification.
7. Test alerts using synthetic probes and failure drills in a lab environment.
8. Reduce alert fatigue, protect telemetry data, and improve runbooks from real incidents.

**Principle:** alert on user impact and actionable symptoms; use dashboards for investigation; let runbooks guide action and verification. Do not create alerts merely because a metric moves if it carries no operational meaning.

## 2. Capability and Dependency Map

Before writing alerts, map what the developer portal provides and which systems it depends on.

| Capability | Typical Backstage components | External dependencies | Impact when failing |
|---|---|---|---|
| Portal UI | Frontend, backend proxy, routing | Browsers, ingress, DNS, TLS | Users cannot access or interact |
| Software Catalog | Catalog backend, providers, processors | SCM, database, identity source | Services/owners/relations stale or missing |
| Software Templates | Scaffolder backend, task workers, actions | SCM, CI/CD, cloud, secret manager | Unable to scaffold services or resources |
| TechDocs | TechDocs backend, generator/publisher | SCM, object storage, search | Documentation fails to build or render |
| Search | Search backend, collators, index | Catalog, TechDocs, search engine | Services/docs cannot be found |
| Plugins | Frontend extensions, backend plugins | Plugin APIs, internal services | Specific feature fails |
| SCM integration | Integration configs/providers | GitHub/GitLab/Bitbucket | Discovery, fetch, or scaffolding fails |
| CI/CD integration | Plugins/backend proxies | CI systems, webhooks/APIs | Pipeline status stops updating |
| Identity/permissions | Auth providers, permission framework | IdP, group/role sources | Broken logins or wrong access permissions |
| Runtime | Node.js processes, DB pools, caches | Kubernetes/VMs, network, database | Portal slow, crashing, or unavailable |

One capability can depend on multiple services. For example, Catalog discovery needs SCM credentials, a provider scheduler, GitHub API, Catalog processing, and the database. A "Catalog sync failed" alert should help identify which step failed rather than issuing a vague notice.

### 2.1. Mapping the Critical Path

Example service-creation journey:

~~~mermaid
flowchart LR
    A["Developer UI"] --> B["Scaffolder API"]
    B --> C["Task worker"]
    C --> D["SCM integration"]
    C --> E["CI/CD action"]
    C --> F["Secret / cloud API"]
    D --> G["New repository"]
    G --> H["Catalog descriptor"]
    H --> I["Catalog provider / processor"]
    I --> J["Software Catalog"]
    J --> K["Portal entity page"]
    K --> L["TechDocs"]
~~~

When a workflow fails, the runbook must identify the critical path and checkpoints. Do not blame the frontend if the request reached the backend and failed at the SCM API.

### 2.2. Identifying Service Owners

Every capability needs a technical owner and escalation path. The Catalog owner may differ from the identity provider or GitHub integration owner. Use Catalog ownership metadata to link services, while keeping fallback contacts outside the portal for when the Catalog itself is down.

## 3. Distinguishing Metrics, Logs, Traces, and Synthetic Checks

| Telemetry type | Answers | Examples |
|---|---|---|
| Metrics | How often, how long, and how large is the problem? | Request rate, error ratio, p95 latency, queue depth |
| Logs | Why did a specific request/task fail? | Provider errors, task step failures, API responses |
| Traces | Which services did a request traverse and where was it slow? | UI → backend → plugin proxy → SCM API |
| Synthetic checks | Do critical journeys actually complete? | Login, search entity, open TechDocs, run test template |
| Events/audit | Who changed what and when? | Permission updates, provider config changes, template runs |

Do not substitute one telemetry type for all others. Metrics detect quickly; logs/traces aid diagnosis; synthetic checks prove journeys; audit logs track operational changes.

### 3.1. Correlation Identifiers

Use request ID, trace ID, task ID, entity ref, and release/config revision to link signals. Detailed identifiers belong in logs/traces; never put high-cardinality user IDs, tokens, or request IDs into metric labels.

## 4. Defining SLIs and SLOs for the Portal

An SLI measures service quality; an SLO sets the target over a time window. Choose SLIs reflecting what users need to accomplish.

| SLI | How to measure | Illustrative SLO example |
|---|---|---|
| Portal availability | Valid UI/API requests receiving successful responses | 99.9% over 30 days |
| API latency | p95/p99 across critical routes | p95 under 500 ms for defined internal routes |
| Catalog freshness | Source-to-entity data age | 95% of critical entities updated within 60 minutes |
| Catalog query success | Successful entity query ratio | 99.5% |
| Scaffolder success | Ratio of eligible tasks completing validly | 98% of eligible tasks |
| TechDocs availability | Ratio of docs pages loading successfully | 99.5% |
| Search success | Queries returning relevant results per criteria | Per baseline and relevance reviews |
| Login success | Valid logins completing successfully | Aligned with the organization's identity SLO |

These numbers are starting examples. Pick targets from baselines, criticality, support hours, dependencies, and internal commitments. Do not treat sample thresholds as Backstage default SLOs.

### 4.1. Choosing Accurate Denominators

Availability should exclude client-aborted requests before reaching the backend if they do not reflect server faults. Scaffolder success should not count user-cancelled tasks as platform failures. Catalog freshness must specify which entities are in scope and which timestamps mark source updates and processing completion.

### 4.2. Per-Capability SLOs

The portal can meet overall availability while a critical plugin misses its SLO. Define SLOs for core capabilities alongside composite SLIs for a portal-wide view. Avoid creating so many granular SLOs that maintaining them becomes unmanageable.

## 5. Alerting on Symptoms and Error Budgets

Prioritize user-impacting symptoms:

- Rising request error ratio.
- Sustained latency above threshold.
- Critical journeys failing to complete.
- Catalog freshness exceeding limits.
- Rising Scaffolder task failures.
- TechDocs unable to publish or load.
- Widespread login/authorization failures.
- Dependency saturation causing loss of serving capacity.

An error budget represents allowable failures within an SLO window. When burn rate is high, prioritize reliability restoration and freeze risky changes. Fast burn-rate alerts can catch outages before the entire error budget is exhausted.

### 5.1. Burn Rate

Burn rate = actual error rate / error budget error rate for the same SLO. Combine multiple time windows to detect both sudden outages and slow leaks. Choose windows and thresholds based on traffic and policy; avoid firing on brief non-impactful spikes.

### 5.2. Alerts Do Not Equal Incidents

An alert signals something requiring investigation, whereas an incident requires assessing impact, severity, and a response owner. Alert rules should specify symptom, threshold, duration, and runbook link; on-call engineers confirm scope and open incidents per policy.

## 6. Designing Severity and Routing

A clear severity scheme tells responders how urgent the issue is.

| Severity | Impact | Examples | Response |
|---|---|---|---|
| SEV1 / Critical | Portal or critical capability broadly down, or severe security/data risk | Portal-wide login broken, permission bypass, Catalog data loss | Immediate page, incident commander, prioritize mitigation |
| SEV2 / High | Multiple teams blocked on critical workflows | Scaffolder broken for most service templates | Page/on-call per policy, stakeholder updates |
| SEV3 / Medium | Single capability degraded with workaround | Slow TechDocs builds, single provider sync delayed | Ticket/notification handled during support hours |
| SEV4 / Low | Minor issue without direct workflow impact | Single repository metadata warning | Track in backlog, fix on schedule |

Severity depends on blast radius, criticality, duration, workarounds, and risk. A bug affecting only one plugin that handles production-critical actions may warrant higher severity than a broad issue with negligible impact.

### 6.1. Routing

- Catalog alerts → Catalog/platform catalog owner.
- Scaffolder alerts → Developer experience/platform automation owner.
- TechDocs alerts → Documentation platform owner.
- SCM/CI/CD integration alerts → Integration owner and SCM/CI owner when the external dependency fails.
- Identity/permission alerts → Identity/security on-call.
- Runtime/database alerts → Platform infrastructure/SRE.
- Security/privacy alerts → Security incident process.

Every alert needs a fallback route if the primary owner does not respond. Never rely solely on Catalog owner links when the Catalog is unreachable; maintain contact maps/runbooks outside the portal.

### 6.2. Deduplication and Grouping

Group alerts by capability, provider, environment, or incident ID. Prevent one GitHub API outage from firing hundreds of identical per-repository alerts. Keep repository/entity specifics in annotations/logs while grouping alerts around the shared cause.

## 7. Standardizing Alert Payloads

Every alert should include:

- Name describing the symptom and capability.
- Severity and environment.
- Short summary without speculating on root cause.
- Description stating metric/query, threshold, duration, and impact.
- Owner/team and escalation route.
- Runbook URL or runbook ID.
- Dashboard and log/trace query links.
- Relevant entity/service/provider identifier.
- Resolve/clear condition.
- Link to related incident/change if any.

Example annotations:

~~~yaml
labels:
  severity: warning
  capability: catalog
  team: platform-catalog
annotations:
  summary: "Catalog source freshness is above target"
  description: "Critical catalog entities have not been refreshed within the configured freshness objective."
  runbook_url: "https://runbooks.example.internal/backstage/catalog-freshness"
  dashboard_url: "https://grafana.example.internal/d/backstage-catalog"
~~~

Label names, routing keys, and URLs are examples. Replace them with your organization's alerting conventions.

## 8. Software Catalog Alerts

The Catalog needs monitoring on both the query path and the data ingestion path.

### 8.1. Key Signals

| Signal | Detects |
|---|---|
| Entity query error ratio | Developers cannot search or open entities |
| Catalog API latency | Slow entity/list pages |
| Provider run failures | SCM discovery failures |
| Provider schedule lag | Providers not running on schedule |
| Catalog processing errors | Descriptors failing parse/validation |
| Entity freshness age | Metadata stale relative to source |
| Unresolved owner references | Broken ownership relations |
| Location count anomalies | Unexpected jumps or drops in catalog sources |
| Duplicate entity refs | Multiple sources declaring the same identity |
| Database pool saturation | Catalog queries/processing throttled |

### 8.2. Separating Discovery and Processing

Provider discovery locates repositories/locations. Catalog processing fetches descriptors, validates schemas, and resolves references. Both phases have separate schedules and states. If a new repository does not appear, inspect providers, credentials, filters, branches, and paths. If the location exists yet entity processing errors appear, inspect descriptors, processors, and owner/System references.

### 8.3. Runbook: Catalog Freshness Exceeding Threshold

**Trigger:** critical entities have not updated within target time or a provider has no recent successful run.

**Triage:**

1. Scope the issue: one entity, one provider, or the entire Catalog.
2. Check provider last-run, duration, schedule lag, and errors.
3. Check SCM status, credentials, rate limits, and network.
4. Verify repository, branch, descriptor path, and commit.
5. Inspect Catalog Locations and processing errors.
6. Confirm owner/System entities exist.
7. Check database pool, queue/backlog, and backend health.

**Mitigation:**

- If credentials expired, rotate per the SCM runbook and roll out the backend.
- If provider filters are wrong, fix config via review and deploy.
- If a descriptor is broken, fix the source YAML and refresh the location.
- If rate-limited, narrow scan scope/frequency and honor reset times.
- If backlogged, manage capacity/queues within safe bounds.

**Verification:**

- Provider run succeeds.
- Repository/location is discovered.
- Entity processing completes.
- Metadata matches the source commit.
- Owner/System relations resolve.
- Freshness age drops back within target.

Never delete entities/locations in bulk to force Catalog synchronization.

## 9. Software Templates and Scaffolder Alerts

Scaffolder is a multi-step workflow that can invoke SCM, CI/CD, cloud, secret managers, and custom actions. Watching only HTTP responses from the Scaffolder API is insufficient; observe the task lifecycle and individual steps.

### 9.1. Signals

- Task success/failure/cancel rates.
- Task duration p50/p95.
- Queue depth and oldest task age.
- Step failures by action ID.
- SCM repository creation failures.
- CI/CD bootstrap failures.
- Cloud provisioning failures.
- Secret lookup/permission errors.
- Retry counts and duplicate resource creation.
- Stuck tasks or missing heartbeats/progress.

Do not assume all these metrics exist out of the box. You may need to instrument task events, action wrappers, or log-based metrics depending on your Backstage version.

### 9.2. Runbook: Rising Scaffolder Task Failures

**Trigger:** task failure rate exceeds baseline or a critical action fails continuously.

**Triage:**

1. Identify template name/version, task ID, and failing step/action.
2. Separate user input validation errors from system errors.
3. Inspect Scaffolder backend logs and task event timelines.
4. Check SCM token/App permissions and repository naming/policies.
5. Check CI/CD APIs, cloud quotas, secret managers, and network.
6. Inspect recent template/action changes.
7. Check whether task retries created duplicate resources.

**Mitigation:**

- Pause failing templates/actions if they risk creating broken resources.
- Roll back template version or action package per release policy.
- Restore credentials/permissions via administrative procedures.
- Clean up partial tasks using task IDs and idempotency keys.
- Communicate a controlled workaround to developers.

**Verification:**

- A test task completes end-to-end.
- Repositories/resources are created exactly once.
- Catalog descriptor is valid and ownership resolves.
- Pipeline initializes and returns a valid link.
- No abnormal task backlog remains.

Never auto-retry all failed tasks if actions carry non-idempotent side effects.

## 10. TechDocs Alerts

TechDocs can fail during source fetching, docs building, artifact publishing, object storage persistence, indexing, or page rendering.

### 10.1. Signals

- Docs build failure rate.
- Build duration and queue age.
- Publish/upload failures.
- Missing artifacts or version mismatches.
- Object storage latency/errors.
- Search indexing lag.
- Docs page load errors/latency.
- Repository source fetch failures.

### 10.2. Runbook: TechDocs Build or Publish Failure

**Triage:**

1. Identify `entityRef`, repository, docs path, and commit.
2. Pinpoint whether the error occurred during fetch, generator, plugin, publish, or render.
3. Check `mkdocs.yml`, dependencies, and plugin versions.
4. Inspect the builder image/toolchain.
5. Check object storage permissions/quotas/network.
6. Check artifact paths and caches.
7. Inspect TechDocs backend logs and redacted build output.

**Mitigation:**

- Restore compatible dependency/plugin versions.
- Fix docs config via pull request.
- Restore storage permissions or quotas.
- Rebuild a single entity before triggering bulk runs.
- Retain the last valid docs version if policy permits.

**Verification:**

- Build completes on the expected commit.
- Artifact publishes and is readable.
- Entity link opens the right documentation.
- Search index updates per policy.
- Private content is not exposed in public docs.

If only one repository fails to build, do not page the whole platform team unless the error points to a shared builder regression.

## 11. Search and Discoverability Alerts

Search depends on collators, the index backend, Catalog/TechDocs data, and the query API.

Signals to monitor:

- Search request error ratio and latency.
- Indexing/collation job failures.
- Index freshness or lag.
- Abnormal document counts.
- Search zero-result rate by query class.
- Backend/search engine saturation.

### Runbook: Search Missing New Results

1. Identify the query and missing entity/document type.
2. Verify the entity exists in the Catalog.
3. Check the collator source and most recent run.
4. Check the indexer/search backend and queue.
5. Check filters, permissions, and document visibility.
6. Reindex a narrow scope before reindexing everything.
7. Confirm results do not leak private documents.

Zero results is not always an error. Distinguish valid empty queries from data missing from the index.

## 12. Plugin and DevOps Integration Alerts

Plugins can span frontend routes, backend plugins, proxies, and external APIs. One broken plugin should not bring down the entire portal.

### 12.1. Signals

- Plugin route/API error ratio.
- External dependency latency.
- Proxy timeouts and connection errors.
- Webhook delivery lag/failures.
- API quotas/rate limits.
- Data freshness of build/deployment status.
- Plugin-specific task/job failures.
- Frontend JavaScript errors by release/browser.

### 12.2. Runbook: Plugin Fails to Display CI/CD Status

1. Identify the plugin, entity/service, and CI project.
2. Check entity annotations/project mappings.
3. Check backend proxy routes and URL configs.
4. Check credentials, scopes, and external API status.
5. Check webhook delivery or polling schedules.
6. Check response schemas/API versions.
7. Determine if the failure affects one project or the whole integration.

Mitigations include restoring mappings, credentials, or API configs; reducing polling; or offering direct links to the CI system while the plugin recovers. Never fabricate successful build statuses when an integration cannot fetch data.

Verification must confirm the plugin displays the right pipeline/build ID and latest timestamp without exceeding user permissions.

## 13. Identity and Permission Alerts

Identity failures can affect the entire portal and introduce security risks. Separate login availability from authorization correctness.

### 13.1. Signals

- Login success/failure rates.
- OIDC/SAML callback errors.
- Token exchange/refresh failures.
- Group sync lag.
- Permission evaluation errors/latency.
- Unexpected deny spikes.
- Unexpected allow/policy bypass signals.
- Session/cookie validation errors.

### 13.2. Runbook: Rising Login Failures

1. Identify the IdP and affected user/tenant/region scope.
2. Check callback URLs, certificates, client config, and clocks.
3. Check IdP status, DNS/network, and token endpoints.
4. Inspect redacted backend auth logs.
5. Review recent auth provider/config changes.
6. Verify using an approved test account.
7. If needed, enable a security-approved fallback login method.

Never disable authentication or permission policies for quick recovery. Never log access tokens, refresh tokens, session cookies, or assertions.

### 13.3. Runbook: Incorrect Permissions

If users hit unexpected denials, inspect identity/group sync, policy conditions, resource references, and plugin permission integrations. If unauthorized access is detected, follow the security incident process, preserve audit evidence, and revoke sessions/credentials as directed.

## 14. Portal Runtime and Database Alerts

Monitor backend/frontend runtimes, containers/VMs, databases, and networks.

| Signal | Meaning |
|---|---|
| Process restarts/OOM | Runtime instability |
| CPU throttling | Requests slowed by CPU starvation |
| Heap/GC pressure | Node.js memory pressure and latency |
| Event loop lag | Backend unable to drain callbacks promptly |
| DB pool wait/exhaustion | Requests queuing for connections |
| DB query latency/errors | Slow or failing Catalog/task/queries |
| Cache hits/misses/evictions | Increased downstream dependency load |
| Network/DNS/TLS errors | Cannot reach SCM/IdP/storage |
| Disk/object storage saturation | Builds/publishing or logging impacted |

### 14.1. Runbook: Rising API Latency

1. Identify affected routes, percentiles, and environments.
2. Compare request rates, error rates, and latency across backend replicas.
3. Open traces to pinpoint slow spans.
4. Inspect event loop lag, CPU, heap/GC, and connection pools.
5. Inspect database queries, caches, and SCM/IdP/external APIs.
6. Cross-check recent deployments/config changes.
7. Scale or roll back based on evidence and capacity policy.

Do not scale the backend indefinitely when the database pool is the bottleneck; adding replicas can push total concurrent connections past database limits.

### 14.2. Readiness and Liveness

Probes must align with their purpose. Liveness decides when a process needs restarting; readiness decides when an instance can take traffic. Avoid wiring flaky external dependencies into liveness if doing so triggers Pod restart loops. Exact health endpoints and semantics depend on your Backstage app/deployment implementation; verify actual routes before configuring probes.

## 15. Example Prometheus Alert Rules

The following examples assume your system instruments matching metrics. Metric and label names are illustrative, not a guarantee that Backstage emits them out of the box.

~~~yaml
groups:
  - name: backstage-portal
    rules:
      - alert: BackstageApiHighErrorRate
        expr: |
          sum(rate(backstage_http_requests_total{status=~"5.."}[5m]))
          /
          clamp_min(sum(rate(backstage_http_requests_total[5m])), 1)
          > 0.05
        for: 10m
        labels:
          severity: page
          capability: portal
          team: platform
        annotations:
          summary: "Backstage API error rate is elevated"
          runbook_url: "https://runbooks.example.internal/backstage/api-errors"

      - alert: BackstageCatalogProviderFailing
        expr: |
          increase(backstage_catalog_provider_failures_total[30m]) > 0
        for: 5m
        labels:
          severity: ticket
          capability: catalog
          team: platform-catalog
        annotations:
          summary: "Catalog provider has failed"
          runbook_url: "https://runbooks.example.internal/backstage/catalog-provider"

      - alert: BackstageScaffolderFailureRatio
        expr: |
          sum(rate(backstage_scaffolder_tasks_total{result="failed"}[15m]))
          /
          clamp_min(sum(rate(backstage_scaffolder_tasks_total[15m])), 1)
          > 0.10
        for: 10m
        labels:
          severity: page
          capability: scaffolder
          team: developer-experience
        annotations:
          summary: "Scaffolder task failure ratio is high"
          runbook_url: "https://runbooks.example.internal/backstage/scaffolder"

      - alert: BackstageTechDocsBuildFailures
        expr: |
          increase(backstage_techdocs_build_failures_total[30m]) > 3
        for: 10m
        labels:
          severity: ticket
          capability: techdocs
          team: developer-experience
        annotations:
          summary: "TechDocs build failures increased"
          runbook_url: "https://runbooks.example.internal/backstage/techdocs"
~~~

### 15.1. Validating Rules Before Enabling Paging

- Are the metrics actually exported?
- Do labels and status codes match the instrumentation schema?
- Do counters handle process restarts cleanly?
- Can queries divide by zero or drop series?
- Does low traffic make ratios noisy?
- Does the alert fire or stay silent when data is missing?
- Does the rule run in the right environment and scrape interval?

Use `promtool` or your monitoring platform's validation tool to check syntax. Test queries against lab data before routing production pages.

### 15.2. Handling No Data

No data is not zero. If a metric disappears because an exporter crashed, queries may return empty sets and fail to fire as expected. Create dedicated alerts for target down, scrape failures, or telemetry pipeline outages.

## 16. Example Alertmanager Routing

Illustrative configuration for grouping and routing by capability/team:

~~~yaml
route:
  receiver: platform-default
  group_by:
    - alertname
    - environment
    - capability
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - capability="catalog"
      receiver: platform-catalog
    - matchers:
        - capability="scaffolder"
      receiver: developer-experience
    - matchers:
        - capability="identity"
      receiver: identity-oncall
    - matchers:
        - severity="page"
      receiver: platform-pager

receivers:
  - name: platform-default
  - name: platform-catalog
  - name: developer-experience
  - name: identity-oncall
  - name: platform-pager
~~~

This is a skeleton; add receiver integrations, inhibition, mute timings, and matcher syntax matching your Alertmanager version. Verify route ordering and `continue` behavior so alerts are not swallowed by an earlier route before reaching intended escalation routes.

### 16.1. Inhibition

If the entire Backstage backend is down, child alerts such as Catalog API, Scaffolder API, and TechDocs API may all fire at once. Use inhibition to suppress noise once a parent alert is active, without silencing security alerts or independent dependency issues.

## 17. Standard Runbook Structure for All Alerts

Runbooks should share a consistent structure so on-call responders do not have to guess during an incident.

### 17.1. Header

- Capability and alert name.
- Severity, service/environment.
- Primary owner and fallback contact.
- Dashboard, log, trace, and related links.
- Last updated date and reviewer.
- Required preconditions/permissions.

### 17.2. Trigger and Impact

State the exact alert condition, threshold, duration, and affected users. Separate observed symptoms from hypotheses about root cause.

### 17.3. Triage

1. Confirm the alert is still firing and telemetry is fresh.
2. Determine blast radius by user/team/region/capability.
3. Check dependencies and recent changes.
4. Gather request/task/entity IDs and traces.
5. Follow the matching diagnostic branch.
6. Log an incident timeline and decisions.

### 17.4. Mitigation

List safe actions that reduce impact, who is authorized to run them, prerequisites, and side effects—such as disabling a broken template, lowering provider concurrency, or directing users to the CI system directly.

Never place destructive commands or credentials in public runbooks. High-privilege actions require policy-mandated approval and auditing.

### 17.5. Recovery and Verification

- Conditions confirming dependencies have recovered.
- Synthetic tests to run.
- Which metrics must return within thresholds and for how long.
- How task/queue backlogs should be drained.
- How data consistency should be reconciled.
- RTO: record elapsed time from detection/response start until critical journeys truly recover; separate detection, triage, mitigation, and verification.
- RPO: record acceptable business data loss; for tasks or provisioning with side effects, reconcile by task ID/idempotency key before retrying.
- When the alert can resolve.
- Who signs off on closing the incident.

### 17.6. Follow-Up

Record root cause, contributing factors, detection gaps, detection/recovery times, alert quality, and action items with owners and deadlines. Update runbooks whenever remediation steps change.

## 18. Synthetic Monitoring for Developer Journeys

Metrics may stay green while user journeys fail due to configuration or permissions. Synthetic checks execute safe actions to verify outcomes.

| Journey | Synthetic check | Guardrail |
|---|---|---|
| Login | Test account completes auth flow | Use test accounts only, never log tokens |
| Catalog search | Search for a known test entity | Avoid heavy load or querying sensitive data |
| Entity detail | Open entity and check owner relation | Use stable fixtures |
| Scaffolder | Run a sandbox test template | Never create production resources |
| TechDocs | Open test docs page and verify content marker | Never access private docs without authorization |
| CI/CD plugin | Read test pipeline status | Read-only credentials |
| Permissions | Test allow/deny test cases | Never use real accounts to test bypasses |

Synthetic accounts require minimal permissions, isolated test data, and cleanup. Probe frequency should catch issues promptly without generating excessive load or duplicate resources.

## 19. Alert Fatigue and Alert Quality

Alert fatigue causes responders to ignore critical signals. Audit alerts periodically:

- Has this alert ever required action?
- Does it detect user impact or merely metric jitter?
- Does it duplicate another alert?
- Is the threshold too sensitive or too slow?
- Are the owner and runbook still accurate?
- Does it suffer from false positives or missing data?
- Should it be a dashboard/ticket instead of a page?

### 19.1. Choosing Channels by Urgency

- Page: requires immediate out-of-hours response.
- Chat/notification: awareness needed during support hours.
- Ticket: investigation or improvement tracked in the backlog.
- Dashboard only: informational signal requiring no immediate action.

Do not page on every successful provider retry or every repository missing a descriptor when that is a valid state.

### 19.2. Post-Incident Alert Review

After each incident, ask:

- Did the alert fire early enough?
- Did it pinpoint the right capability?
- Did the runbook route to the right owner?
- Were signals missing or overly noisy?
- Were mitigations safe and effective?
- What should be automated or covered by synthetic checks?

## 20. Security and Privacy in Observability

The portal handles internal metadata, service names, user identities, and integration details. Telemetry must follow data classification rules:

- Never log access/refresh tokens, session cookies, private keys, or passwords.
- Never log request bodies containing PII/secrets unnecessarily.
- Redact `Authorization`, cookies, and credential fields.
- Restrict log/trace access by role.
- Set retention matching investigative needs.
- Pseudonymize user identifiers in journey analytics.
- Avoid putting user IDs, unbounded entity IDs, or request IDs into metric labels if it drives high cardinality.
- Audit access to dashboards and alert destinations.
- Never send sensitive content to external chat channels outside approved scopes.

Runbooks must specify how to collect redacted evidence and where to store incident artifacts.

## 21. Capacity and Performance Signals

Alerts should not only report errors after they happen; warn on saturation before the portal loses availability.

Monitor:

- CPU usage/throttling per replica.
- Memory/heap/GC and OOM restarts.
- Event loop lag.
- Database connection pools and query latency.
- Cache hit rates/evictions.
- Request concurrency and queue depth.
- SCM/IdP/API latency, quotas, and timeouts.
- TechDocs build worker capacity.
- Scaffolder task queue age.
- Storage/network throughput.

### 21.1. Capacity Runbook

1. Identify the saturated component and when saturation started.
2. Inspect traffic growth and workload mix.
3. Locate downstream bottlenecks before scaling frontend/backend.
4. Check quotas, pool sizes, and concurrency limits.
5. Lower batch/concurrency if background jobs degrade interactive requests.
6. Scale according to your capacity model while watching dependencies.
7. Verify p95/p99 and workflow success after changes.

Scaling one tier can shift the bottleneck to the database or SCM API. Scale incrementally and watch the entire critical path.

## 22. Lab: Setting Up Alerts and Runbooks for Backstage

### Objectives

- Build a service map and define SLIs/SLOs.
- Set up alerts for platform capabilities.
- Route by owner/severity.
- Write executable runbooks.
- Run synthetic checks and failure drills.
- Evaluate alert noise and verify recovery.

### Lab Prerequisites

- Backstage sandbox with Catalog, Scaffolder, and TechDocs.
- Prometheus/Grafana or equivalent metrics stack.
- Alertmanager or alert routing platform.
- Log/trace backend if available.
- Test repositories/templates/docs.
- Test accounts and read-only credentials.
- Access-controlled runbook storage.
- Never inject faults into production or place real secrets in logs.

### Practice A — Build the Service Map

1. List frontend, backend, Catalog, Scaffolder, TechDocs, Search, and plugins.
2. List SCM, CI/CD, IdP, database, cache, and storage dependencies.
3. Assign owners and fallback contacts.
4. Mark critical journeys and failure modes.
5. Trace request and task paths.

### Practice B — Define SLIs/SLOs

1. Pick at least one SLI for availability/latency.
2. Pick one SLI for Catalog freshness.
3. Pick one SLI for Scaffolder task success.
4. Pick one SLI for TechDocs build/publish.
5. Define denominators, windows, and exclusions.
6. Pick SLOs from lab baselines and mark them as experimental targets.

### Practice C — Create Alert Rules

1. Instrument or verify available metrics.
2. Create alerts for API errors/latency.
3. Create alerts for Catalog provider failures/freshness.
4. Create alerts for Scaffolder task failures.
5. Create alerts for TechDocs build failures.
6. Create dedicated alerts for telemetry target down/no data.
7. Validate syntax and run test queries.

### Practice D — Routing and Runbooks

1. Attach severity and capability labels.
2. Route to team owners.
3. Configure grouping/deduplication.
4. Write a runbook for each alert.
5. Add dashboard/log/trace links.
6. Test escalation and fallback owners.
7. Review runbook access permissions.

### Practice E — Failure Drills

1. Break a test provider with invalid test credentials.
2. Trigger a failed Scaffolder task in the sandbox.
3. Break a test TechDocs build via invalid config.
4. Have synthetic checks catch a login/catalog test failure.
5. Confirm the right alerts fire and reach the right owners.
6. Execute mitigations per runbooks.
7. Re-run synthetic checks and verify alerts resolve.

### Practice F — Quality Review

1. Record which alerts were false positives or unactionable.
2. Check which alerts lacked no-data detection.
3. Verify dashboards slice by capability/environment.
4. Confirm logs contain no secrets.
5. Tune thresholds/windows from lab data.
6. Record action items and owners.

### Lab Log

| Item | Evidence | Status |
|---|---|---|
| Service map | Component/dependency/owner map | Complete/pending |
| SLI/SLO | Queries, denominators, windows, targets | Complete/pending |
| Alert rules | Rule files and validation output | Complete/pending |
| Routing | Severity/team/grouping | Complete/pending |
| Runbooks | Trigger, triage, mitigation, verification | Complete/pending |
| Synthetic checks | Journey results | Complete/pending |
| Failure drills | Alert events and incident timeline | Complete/pending |
| Security review | Redaction, access, retention | Complete/pending |

## 23. Deliverables and Acceptance Criteria

| Deliverable | Acceptance criteria |
|---|---|
| Service map | Includes capabilities, dependencies, owners, and critical paths |
| SLI/SLO catalog | Includes definitions, denominators, windows, targets, and sources |
| Alert rules | Valid queries with thresholds/durations/labels/annotations |
| Alert routing | Severity, team, grouping, fallback, and escalation |
| Catalog runbook | Covers discovery, processing, freshness, and owner resolution |
| Scaffolder runbook | Covers tasks/steps, side effects, retries, and verification |
| TechDocs runbook | Covers fetch/build/publish/render and storage |
| Identity/plugin runbook | Covers auth/permissions and external integrations |
| Synthetic suite | Verifies critical journeys with test identities |
| Failure drill report | Includes triggers, alerts, mitigations, and recovery evidence |
| Security review | Zero leaked secrets/PII, proper retention and access |
| Improvement backlog | Owners and deadlines for alert/runbook gaps |

### 23.1. Non-Negotiable Rules

- Never page when there is no clear action to take.
- Never treat no-data as zero errors.
- Never route every failure to a single owner.
- Never assume illustrative metric names are built-in defaults without instrumenting.
- Never log tokens, cookies, or private keys.
- Never auto-retry actions with non-idempotent side effects.
- Never close an incident solely because an alert resolved; verify the journey.

## 24. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Monitoring only process up/down | Misses broken Catalog/Scaffolder/TechDocs | Monitor workflow outcomes |
| Using only aggregate portal error rate | A broken capability is masked by remaining traffic | Segment by capability/route |
| Missing owners/runbooks | Alerts lead to no clear action | Require owners and runbook URLs |
| Paging on every warning | Alert fatigue | Classify severity and channels |
| Treating no-data as zero | False healthy state | Alert separately on scrape/telemetry loss |
| Ignoring freshness | Prolonged stale metadata | Measure source-to-entity age |
| Blindly retrying Scaffolder | Duplicate resources or repeated side effects | Idempotency and task-level recovery |
| Conflating discovery and processing | Investigating the wrong layer | Separate providers and entity processing |
| Ignoring external API quotas | Escalating retries and rate limits | Monitor quota/resets and concurrency |
| Scaling backend without checking DB | Further database overload | Monitor critical path and pools |
| Tying liveness to all external services | Restart loops | Separate liveness and readiness semantics |
| Writing purely theoretical runbooks | On-call cannot verify fixes | Include commands/queries, permissions, and expected results |
| Logging full requests | Leaks secrets/PII | Redaction and data minimization |
| Skipping post-incident alert reviews | Recurring noise and detection gaps | Conduct post-incident alert reviews |

## 25. Self-Check Questions

1. Why does a running process not prove the Backstage portal is healthy?
2. Distinguish metrics, logs, traces, and synthetic checks.
3. How does an SLI differ from an SLO?
4. Why does the Catalog need freshness metrics in addition to API availability?
5. Why does Scaffolder need task/step-level telemetry?
6. Which stages can cause TechDocs build/publish failures?
7. How do you distinguish a plugin bug from an external API failure?
8. Why must login success and authorization correctness be monitored separately?
9. Which factors should determine severity?
10. What information does an actionable alert require?
11. Why must no-data be handled separately?
12. When should inhibition and grouping be used?
13. Why shouldn't every Scaffolder task be retried automatically?
14. How do liveness and readiness probes differ in purpose?
15. Which data must never enter logs or metrics?
16. What evidence proves an incident has truly recovered?

**Answer key:** (1) The process may be alive while dependencies or workflows are failing. (2) Metrics quantify, logs record events, traces follow request paths, synthetic checks validate journeys. (3) An SLI is the measurement; an SLO is the target for that measurement. (4) Entity queries may succeed while metadata is stale. (5) Tasks span multiple steps with distinct external side effects. (6) Fetch, generator, plugins, publish, storage, indexing, and render. (7) Correlate route/proxy errors with external status/latency. (8) Successful login does not guarantee authorization policies grant the right permissions. (9) Blast radius, criticality, duration, workarounds, and security risk. (10) Symptom, threshold, duration, impact, owner, runbook, dashboard, and resolve condition. (11) Dead exporters/telemetry can yield empty query results. (12) Suppress duplicate child alerts when a parent alert covers them, without masking independent errors. (13) Actions with side effects can create duplicate resources. (14) Liveness governs process restarts; readiness governs traffic routing. (15) Tokens, cookies, private keys, passwords, unnecessary PII, and high-cardinality identifiers. (16) Passing synthetic journeys, recovered metrics, drained backlogs, and verified data integrity.

---

**Operational principle:** every platform capability needs an SLI reflecting user outcomes, plus alerts with specific owners and runbooks. Separate discovery from processing, tasks from individual actions, login from authorization, and portal runtime from dependencies. When an alert fires, verify user impact, mitigate safely, re-test journeys, and update runbooks after every incident.
