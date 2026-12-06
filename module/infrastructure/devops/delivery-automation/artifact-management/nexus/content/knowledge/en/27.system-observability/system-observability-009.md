# Building Alerts and Investigation Guides by Pipeline Impact

> **Chapter:** System Observability  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Scope:** Design observability and alerting for Sonatype Nexus Repository by impact on build/release pipelines; combining health/status APIs, Prometheus metrics, request/outbound/audit/task logs, OS signals, SLIs/SLOs, alert routing, runbooks, and incident investigation.

## 1. Learning Objectives

After this lesson, learners can:

1. Identify critical pipelines and their degree of dependency on Nexus.
2. Distinguish between health checks, metrics, logs, and audit events.
3. Use status APIs and Prometheus endpoints appropriate to the Nexus version.
4. Monitor request latency, error rate, throughput, tasks, proxies, database, JVM, disk, and blob stores.
5. Translate technical signals into SLIs/SLOs reflecting resolve, publish, and release capability.
6. Build alerts with appropriate severity, thresholds, sustained durations, and owners.
7. Distinguish Nexus errors from runner, DNS/TLS, credential, upstream, and CI configuration errors.
8. Investigate by timestamp, repository, principal, endpoint, and pipeline run.
9. Author runbooks covering triage, blast radius determination, containment, recovery, and escalation.
10. Validate alerts via fault injection/labs and reduce false positives and alert fatigue.

**Principle:** alerts must answer which pipelines are impacted, which actions are failing, what scope is affected, and what the on-call engineer should do next. High CPU or a single HTTP 500 is a signal to investigate; on its own, it does not prove release pipelines are down.

## 2. Start From Critical Pipelines and Services

Do not start by enabling every metric and creating an alert for every indicator. Map the workloads using Nexus and define operational objectives first.

### 2.1. Classifying pipelines

| Workload | Action against Nexus | Impact when failing |
|---|---|---|
| Dependency pulls in CI | Resolve Maven/npm/PyPI/NuGet from group/proxy | New builds may fail or slow down |
| Base image pulls | Docker/OCI manifest and layer downloads | Image builds/deploys are blocked |
| Snapshot/candidate publishing | Upload to hosted candidate | CI can still test, but cannot produce candidates |
| Release publishing | Upload to hosted release | Releases are blocked; may impact deadlines |
| Production deployment | Resolve approved packages/images/charts | Deployments/rollbacks are impacted |
| Developer workstations | Download dependencies/packages | Developer productivity drops |
| Repository administration | Configuration, cleanup, security REST APIs | Operational or policy changes may fail |

Build a minimal service catalog:
- Which repository/group endpoints each pipeline uses.
- Application owner and on-call platform team.
- Workload type: read, write, proxy fetch, promotion.
- Criticality and release hours.
- Recovery targets and approved fallbacks.
- Alert channels and escalation paths.

### 2.2. Determining blast radius

When a group or hosted repository fails, determine:
1. Is only one format failing or all formats?
2. Is only one repository/namespace affected or the entire instance?
3. Are only remote proxies failing to fetch new artifacts, or are cached artifacts also failing to download?
4. Do reads work while writes/publishes are frozen or out of capacity?
5. Is one node failing or all nodes?
6. Which pipelines are currently running or waiting to release?
7. Are rollbacks or production deployments impacted?

Alerts should include useful labels such as `environment`, `nexus_instance`, `repository`, `format`, `operation`, `severity`, and `owner`. Avoid high-cardinality labels like full request URLs, asset paths, or user IDs unless your metric backend is designed for them; those details belong in logs/traces.

## 3. Observing Health, Metrics, Logs, and Audits

Four data types answer different questions:

| Data type | Question | Examples |
|---|---|---|
| Health/status | Is the service ready to serve reads/writes? | `status`, `writable`, `status/check` |
| Metrics | How are usage, latency, errors, or resources changing? | Prometheus scrapes, JVM, request metrics |
| Logs | Which specific request or activity caused an error? | `request.log`, `nexus.log`, `outbound-request.log`, task logs |
| Audit | Who changed security/repositories/policies and when? | `audit.log`, configuration events |

Do not substitute one signal for all others. A 503 readiness status signals state, but does not identify which component caused a Maven job to fail. Error rate metrics show trends, but request logs/pipeline runs are needed to find the root cause. Audit logs help identify changes near the incident timestamp.

## 4. Status API and Health Checks

Nexus Repository 3 provides status endpoints with distinct meanings. According to Sonatype documentation:

| Endpoint | Meaning | Authentication and response |
|---|---|---|
| `/service/rest/v1/status` | Ready for read operations? | No auth required; 200 success, 503 failure |
| `/service/rest/v1/status/writable` | Ready for write operations? E.g., instance not frozen | No auth required; 200 success, 503 failure |
| `/service/rest/v1/status/check` | Executes system status checks | Requires admin or `nx-metrics-all`; may return 200 even if one or more checks fail |

For `status/check`, you must parse the response body and each individual check result. Checking only HTTP 200 can miss internal failures. `/service/metrics/healthcheck` is a legacy API deprecated since 3.29.0; Sonatype documentation points to `/service/rest/v1/status/check` as its replacement. [Sonatype — System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository)

### 4.1. Distinguishing readiness and liveness

- **Liveness:** is the process/HTTP connector still responding?
- **Read readiness:** can the instance serve read operations?
- **Write readiness:** can the instance accept write operations?
- **System checks:** what do internal health check components report?

If CI only downloads artifacts, read readiness matters most. If release jobs upload, write readiness also matters. An instance may serve the UI while writes are locked; simple health checks do not prove publishing works.

### 4.2. Status check example

```bash
NEXUS_URL="https://nexus.example.com"

curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/v1/status"

curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/v1/status/writable"
```

These two status endpoints do not require authentication per Sonatype documentation. Do not assume the same for `status/check`; that endpoint requires an identity with metrics privileges. Behind reverse proxies/load balancers, check both the public endpoint and direct backends during investigations to distinguish edge errors from node errors.

### 4.3. Do not equate health endpoints with user journeys

Even when a health endpoint returns 200, problems can still exist:
- Specific repository paths return 401/403 due to credentials/privileges.
- Proxy upstreams fail while cached content still serves.
- Uploads are blocked by write policies or lack of disk space.
- Docker registry paths are wrong or manifests are missing.
- TLS certificates fail on a specific hostname.
- One repository or format is broken while the instance stays up.

Therefore, implement controlled synthetic checks for each critical flow—such as downloading a known canary artifact or publishing to a test repository using a limited monitor account. Synthetic writes must clean up afterward and never use release credentials.

## 5. Prometheus Metrics

Nexus Repository can export metrics in Prometheus format. Prometheus scrapes the endpoint and sends data to Grafana or compatible observability systems.

**Version differences:**
- Before Nexus 3.81: `/service/metrics/prometheus`.
- Nexus 3.81 and later: `/service/rest/metrics/prometheus`.
- The endpoint requires authentication with the `nx-metrics-all` privilege (or administrator per documentation).

Verify your instance version before configuring scrapes. [Sonatype — Prometheus](https://help.sonatype.com/en/prometheus.html)

### 5.1. Sample Prometheus scrape

Illustrative configuration example for Nexus 3.81+:

```yaml
scrape_configs:
  - job_name: nexus-repository
    scheme: https
    metrics_path: /service/rest/metrics/prometheus
    scrape_interval: 30s
    scrape_timeout: 10s
    basic_auth:
      username: prometheus-scraper
      password_file: /etc/prometheus/secrets/nexus-password
    static_configs:
      - targets:
          - nexus.example.com
        labels:
          environment: production
          service: artifact-repository
```

Ensure:
- Scraping uses HTTPS and verifies certificates.
- The scrape account holds only the required metrics permissions.
- Credentials live in a secret file/secret manager, never committed in YAML.
- The scrape account is never granted publish, delete, or repository administration rights.
- Prometheus target health is monitored; scrape failures have their own alert.
- In HA, determine how to scrape each node/cluster endpoint matching your architecture.

Do not copy HTTP-scheme or admin-credential examples into production. Exact configuration depends on TLS topology and Prometheus version.

### 5.2. Which metrics should be monitored?

Exact metric names and metric sets vary by Nexus version, edition, and runtime. Inspect live metrics from the endpoint before writing PromQL; never invent metric names. Signal groups to evaluate:

| Group | What to monitor | Pipeline tie-in |
|---|---|---|
| JVM/process | Heap usage, GC pauses/time, thread count, process uptime | Slow requests, timeouts, process restarts |
| HTTP/request | Request rate, response statuses, latency if exposed | Slow or failing downloads/uploads |
| Repository | Activity/errors by repository/format if exposed | Single format/group failing |
| Proxy/upstream | Outbound failures, remote latency, cache behavior if in metrics/logs | New dependencies fail to resolve |
| Database | Connections, query/pool pressure if observable | Slow search, publish, or UI |
| Blob store/disk | Capacity, free bytes, I/O, growth rate | Failed uploads, degraded reads/downloads |
| Tasks | Task duration/failures/backlog | Cleanup, reindex, or maintenance incomplete |
| Scrape pipeline | Target up, scrape duration, sample availability | Dashboards losing data while Nexus stays up |

### 5.3. Setting thresholds by baseline

Do not apply one CPU/heap/latency number to every Nexus instance. Determine:
- Off-peak baselines vs. peak CI/release hours.
- Concurrent pipeline counts and artifact sizes.
- P95/P99 latency per read/write operation where data exists.
- Request error rates and number of impacted pipeline jobs.
- Disk growth rates, Blob Store capacity, and estimated time remaining.
- Task runtimes and schedules overlapping build hours.
- Alert windows long enough to filter short spikes yet fast enough to protect releases.

Thresholds in examples are lab starting points and must be tuned using SLOs and real operational data.

## 6. Key Logs in Nexus

Logs typically reside under `$data-dir/log/`. According to Sonatype:

| File | Useful contents | Investigation question |
|---|---|---|
| `nexus.log` | Startup/shutdown, activity, warnings/errors, and debug | What internal exception or dependency error did Nexus hit? |
| `request.log` | Timestamp, client IP, authenticated user ID, user-agent, status, bytes sent, response time | Which pipeline called which endpoint and what error did it get? |
| `outbound-request.log` | Requests from Nexus to remotes: user, method, URL, status, bytes, response time | Which proxy/upstream is failing or slow? |
| `jvm.log` | JVM stdout/stderr, thread dumps when captured | Are threads/GC/process showing abnormal signs? |
| `log/audit/audit.log` | Logins, privilege/config changes, sensitive actions | Who changed a repository/security/policy? |
| `tasks/*.log` | Detailed output of each task | At which step did a cleanup/reindex/maintenance task fail? |

Sonatype states request and outbound logs rotate daily; outbound-request logs retain 90 days by default; task logs rotate/compress by default and keep 90 days of history. Verify actual retention and ship logs to a centralized platform if longer retention is needed. [Sonatype — Logging](https://help.sonatype.com/en/logging.html)

### 6.1. Correlating pipelines with request logs

An incident rarely shares a single request ID across SCM, runner, reverse proxy, and Nexus. Create correlation keys in CI:
- Pipeline/job run ID.
- Commit SHA or release version.
- Repository URL/format.
- Artifact coordinates/path/digest.
- Job start/end timestamp and timezone.
- Runner identity and source IP.
- Nexus principal/service account (never log tokens).

Write these values into job summaries. During investigations, filter `request.log`/`outbound-request.log` by timestamp and endpoint, and compare with runner logs and `nexus.log` over the same timeframe.

### 6.2. When is the audit log useful?

The audit log helps investigate:
- Role/privilege changes.
- Repository or cleanup policy creation/edits/deletions.
- User/realm/certificate changes.
- Component/asset additions/deletions.
- Task creation, scheduling, starting, finishing, or failing when audited.

Sonatype places the audit log at `$data-dir/log/audit/audit.log`, formatted as one JSON event per line, rotating daily and retaining up to 90 days by default. Do not replace `request.log` with `audit.log`: audit records audited changes/actions, whereas request logs record HTTP requests and responses. [Sonatype — Auditing](https://help.sonatype.com/en/auditing.html)

### 6.3. Log Viewer and HA

In standard deployments, administrators can view logs via Settings → Logs/Log Viewer. Sonatype states Log Viewer requires the `nx-all` privilege; in HA deployments, Log Viewer is absent from the UI and logs are stored per node. When investigating HA, gather logs from the node receiving requests or generating errors; never assume checking one node reveals every event. [Sonatype — Logging](https://help.sonatype.com/en/logging.html)

Do not leave global DEBUG/TRACE enabled long-term. Verbose logging rapidly inflates log size and hurts performance; raise levels selectively during investigations, document changes, and revert afterward. Note that audit events log at INFO; if the ROOT logger is set to WARN/ERROR, audit events may fail to be recorded as expected.

## 7. Designing SLIs/SLOs by Pipeline

Define SLIs around actions users/pipelines must complete, not solely around server internals.

### 7.1. Recommended SLIs

| SLI | Formula/measurement | Scope |
|---|---|---|
| Read availability | Successful canary downloads / total canary download attempts | Critical group repositories |
| Write availability | Successful canary uploads / total canary upload attempts | Candidate/test hosted |
| Resolve latency | Time from client request to successful artifact download | Maven/npm/Docker/Helm |
| Publish latency | Time to upload and verify/read back successfully | Release pipelines |
| Proxy fetch success | Upstream fetch success rate when uncached content is needed | Per proxy/remote |
| Pipeline dependency success | Jobs resolving dependencies successfully / total jobs with resolve steps | By team/project |
| Release publish success | Successful release publishes/promotions / total valid release attempts | Production |
| Repository capacity headroom | Free capacity or estimated days to full | Blob Store/disk |

Exclude client-side wrong credentials, wrong paths, or broken source builds from SLIs if the goal is measuring Nexus availability. However, track 401/403s and pipeline config issues separately; they still disrupt delivery even though they are not service outages.

### 7.2. Example SLOs

Hypothetical examples for team discussion:
- Read canary availability: 99.9% monthly for groups serving production builds.
- Write canary availability: 99.5% monthly for candidate/release workflows.
- Resolve P95: under 2 seconds for small canary artifacts under baselined conditions.
- Zero disks/blob stores exceeding agreed critical thresholds.
- Zero critical releases lost to retention/cleanup policies.

Targets must be measured and approved per organizational needs. Do not apply identical SLOs to public upstream proxies, internal release hosted repositories, and sandbox repositories.

### 7.3. Error budgets and alerts

When SLO error budgets are healthy, handle issues through normal backlog workflows. When burn rate spikes or release pipelines are broadly blocked, page on-call and prioritize recovery. For brief glitches or isolated jobs, file tickets/notifications instead of paging the whole team.

An effective alert includes severity and owner; condition/threshold; window and sustained duration; affected repository/format/environment; runbook link; related dashboard/query; and safe first action.

## 8. Alert Matrix by Pipeline Impact

| Alert | Illustrative condition | Severity | Impact |
|---|---|---|---|
| Nexus read unavailable | Continuous readiness 503 or canary read fails across repos | Critical | CI/CD cannot resolve dependencies |
| Nexus write unavailable | Writable status fails or canary upload fails | Critical during release windows | Candidate/release publishing blocked |
| Elevated 5xx | 5xx rate rises vs. baseline for 5–10m with pipeline failures | High | Many jobs fail/time out |
| Dependency latency | Resolve P95 exceeds SLO for 10m | High/Warning | Builds lengthen, queues grow |
| Proxy upstream failure | Outbound 5xx/timeouts rise and cache misses cause resolve failures | High per critical remote | New dependencies cannot download |
| Disk/blob capacity | Low headroom or projected full before next check | Critical/High | Upload failures or service instability |
| Database/connection pressure | Pool near exhaustion or DB latency exceeds baseline | High | Slow search/publish/requests |
| JVM pressure | Sustained high heap/GC alongside rising latency/errors | High | Timeouts, 5xx, or restarts |
| Task failure | Repeated cleanup/rebuild/index task failures | Warning/High by task | Incorrect capacity/index/maintenance state |
| Scrape target down | Prometheus fails to scrape for multiple cycles | Warning/High if blind | Loss of observability, not necessarily Nexus down |
| Audit/security change | Admin roles, realms, repositories, or certs changed outside change window | High/Security | Trust boundary may be altered |

Thresholds like 5–10 minutes are starting calibration points, not Sonatype-mandated standards. Release windows or disk forecasts may warrant faster alerts; minor maintenance tasks may warrant tickets after multiple failures.

### 8.1. Aligning severity with impact

- **Critical/Page:** multiple critical pipelines cannot resolve/publish; production deployments/rollbacks blocked; Nexus not read/write ready; capacity nearly exhausted.
- **High/Page or urgent ticket:** one critical format/repository failing, essential proxy upstream unable to fetch new artifacts, sustained P95 SLO breach.
- **Warning/Ticket:** maintenance task failed without immediate consumer impact; capacity still has headroom; minor latency drift from baseline.
- **Info:** planned deployments/restarts, task completions, approved changes.

Do not page solely on rising CPU while all pipelines remain healthy. Pair user-facing symptom metrics with cause metrics to avoid purely resource-driven paging.

## 9. Example Prometheus Alert Rules

Below is illustrative PromQL using a hypothetical metric `nexus_canary_request_success` generated by an internal blackbox/synthetic exporter; this is not a built-in Nexus metric. Build your organization's canary exporter/job and substitute actual metric names/labels.

```yaml
groups:
  - name: nexus-pipeline-alerts
    rules:
      - alert: NexusReadCanaryFailing
        expr: |
          min_over_time(
            nexus_canary_request_success{
              operation="read",
              environment="production"
            }[5m]
          ) == 0
        for: 2m
        labels:
          severity: critical
          owner: platform
        annotations:
          summary: "Nexus read path is failing"
          description: "Check affected repository, runner path, status API and request logs."

      - alert: NexusWriteCanaryFailing
        expr: |
          min_over_time(
            nexus_canary_request_success{
              operation="write",
              environment="production"
            }[5m]
          ) == 0
        for: 2m
        labels:
          severity: high
          owner: platform
        annotations:
          summary: "Nexus write path is failing"
          description: "Check writable status, hosted repository permissions and capacity."
```

For Nexus-exported metrics, inspect your exact instance endpoint to see available metric names. Never copy queries relying on unverified metric names. Some metrics appear as JVM/system data; pipeline-level synthetic checks typically require dedicated exporter/CI event metrics.

### 9.1. Do not alert on non-existent metrics

Before writing a rule:
1. Scrape the metrics endpoint.
2. Inspect the live series list.
3. Confirm types: counter, gauge, histogram/summary.
4. Check labels and cardinality.
5. Test queries on a dashboard.
6. Cross-check results with logs and pipeline data.
7. Validate the alert in a lab scenario.
8. Store rules under version control with review.

For counters, use `rate()`/`increase()` properly across resets; never compare cumulative counters directly against instantaneous thresholds. For histograms, use buckets and quantiles per exposition format. If Nexus does not expose a desired metric, add synthetic monitors or log-based metrics rather than assuming the metric exists.

## 10. Investigating by Pipeline Symptom

### 10.1. CI cannot resolve dependencies

**Symptom:** Maven/npm/Docker/Helm jobs time out, hit 5xx, or fail to download artifacts.

Sequence:
1. Determine whether one job or multiple projects are failing.
2. Capture repository URL, format, coordinates/tag/digest, timestamp, and runner IP.
3. Test the public/group endpoint from that exact runner.
4. Query the read status API and run a read canary.
5. Inspect `request.log` by timestamp, client, user-agent, path, and response code.
6. If routed to a proxy, check `outbound-request.log` for remote URL, response, latency, and bytes.
7. Check proxy repository remote URL, auto-block status, and cache.
8. Distinguish DNS/TLS/proxy/auth errors from Nexus server errors.
9. When remote upstream fails while cached artifacts still work, communicate the scope: uncached versions may fail, cache-hit artifacts still serve.
10. Document affected repositories/namespaces/consumers and update the incident channel.

Do not flush the entire cache or change remote URLs without evidence. Such changes can widen the blast radius or destroy investigation clues.

### 10.2. CI publish hits 401/403/409

**Symptom:** downloads succeed while deploys fail.

Check:
- 401: missing/wrong/expired credentials, realms, or client auth config.
- 403: valid principal lacking add/edit privileges, content selectors, or blocked by policy.
- 409: redeploy/version conflict or disallowed component state.
- Is the repository URL pointing to the right hosted release/candidate repo?
- Is the pipeline using a reader token instead of a publisher token?
- Were credentials rotated while the runner still uses old secrets?
- Does the version/redeploy policy forbid overwrites?
- Did TLS succeed or fail prior to HTTP authorization?

Use `audit.log` to check role/permission changes or publisher events; use `request.log` to inspect statuses/paths/principals. Never solve every 403 by granting admin.

### 10.3. Uploads are very slow or time out

Split the upload path:
- Runner → reverse proxy/load balancer.
- Reverse proxy → Nexus HTTP connector.
- Nexus → blob store.
- Nexus → database metadata.

Check:
1. Request latency/bytes sent in `request.log`.
2. 413/502/504 at the reverse proxy.
3. Write/timeout exceptions in `nexus.log`.
4. Free disk, I/O latency, and blob store health.
5. Database pool/latency and concurrent running tasks.
6. Are only large artifacts slow or all uploads?
7. One node or all nodes?
8. Are GC pauses/thread saturation occurring simultaneously?

Do not raise timeouts indefinitely before finding the slow layer. Longer timeouts hold connections open longer and worsen backlogs.

### 10.4. Proxy fails to download new dependencies

Check:
- Remote URL/DNS/TLS/credentials.
- `outbound-request.log` to distinguish 401/403/404/429/5xx responses.
- HTTP proxy and TLS inspection CA.
- Proxy auto-block state.
- Format-specific negative cache/metadata cache.
- Does the package/version exist upstream?
- Is the component cached while metadata/manifests fail to refresh?
- Network egress from the Nexus host itself.

Cached artifacts and cold cache are two different scenarios. A pipeline relying only on older dependencies can stay green while new dependencies fail to fetch; synthetic tests should include a cold-cache canary or a safely chosen remote artifact.

### 10.5. Pipelines fail after cleanup/retention

Check:
- Which cleanup policies are attached to the repository?
- Which tasks ran, and when did they start/finish/fail?
- Preview criteria and when preview was run.
- Was a component deleted or a single asset?
- Are release/rollback inventories referencing that version?
- Is there a Trash entitlement/restore window for that deletion type?
- Do cleanup-driven deletions go to Trash? Do not assume they do.
- Do replicas/consumer caches still hold the bytes?

Inspect `tasks/*.log`, `audit.log`, `nexus.log`, and release manifests. If artifacts were deleted by mistake, prioritize restoring/republishing from authoritative sources per policy; never manipulate the database/blob store directly.

### 10.6. Dashboards lose metrics

Distinguish:
- Nexus target is down.
- Scrape account revoked/401.
- Wrong metrics path for `<` or `>=` 3.81.
- TLS CA/hostname failure from Prometheus.
- Network policy/firewall blocking the scraper.
- Prometheus scrape timeout.
- Metric series renamed after upgrade.

Check Prometheus target status before declaring a Nexus outage. `/status` and canary requests can remain healthy while scrapes fail.

## 11. Runbook: From Alert to Recovery

A runbook should let on-call engineers begin acting within minutes without memorizing the entire architecture.

### 11.1. Runbook header

- Service: Nexus Repository.
- Environment/instance/node.
- Service owner and on-call contacts.
- Critical repositories/formats.
- Dependent CI projects/workflows.
- Dashboard, alert, and log search links.
- Version-appropriate health/metrics endpoints.
- Change/incident channels.
- Backup/restore/recovery runbooks.
- Escalation: network, database, storage, SCM/CI, security.

### 11.2. First 10 minutes of triage

1. Confirm whether the alert is real or a monitoring path failure.
2. Check `/status` and `/status/writable`.
3. Determine whether reads or writes are failing.
4. Run safe read/write canaries.
5. Identify affected projects/repositories/formats and failing pipeline counts.
6. Check 5xx/latency in request logs/dashboards.
7. Check outbound errors if proxy-related.
8. Check disk/blob/database/JVM and task failures.
9. Check recent changes/audits around the start time.
10. Document blast radius, mitigation, and required escalation.

Never run write canaries against production release repositories. Use a dedicated test hosted repository, unique time/run-based object/version IDs, and an appropriate cleanup policy.

### 11.3. Decision tree

```mermaid
flowchart TD
  A["Alert: pipeline delivery degraded"] --> B{"Nexus read status OK?"}
  B -->|No| C["Check process, network, DB, storage, node"]
  B -->|Yes| D{"Nexus writable status OK?"}
  D -->|No| E["Check frozen state, disk, DB and write path"]
  D -->|Yes| F{"Canary pipeline operation OK?"}
  F -->|No| G{"Only proxy/cold cache?"}
  G -->|Yes| H["Check remote URL, TLS, credentials, outbound logs"]
  G -->|No| I["Check repository permissions, request logs, blob and DB"]
  F -->|Yes| J["Check runner, DNS, TLS, credentials and CI config"]
  C --> K["Contain, recover, verify"]
  E --> K
  H --> K
  I --> K
  J --> K
  K --> L["Replay safe canary and confirm pipeline recovery"]
```

### 11.4. Recovery verification

Do not close an incident merely because an alert turns green:
- Run a read canary from a representative runner/region.
- Run a write canary in test hosted if the write path was impacted.
- Run a real pipeline or safely replay a job.
- Read back the newly published artifact and compare digests/checksums.
- Verify proxy cold-cache and warm-cache paths if upstream was impacted.
- Confirm backlogs/retries do not create duplicate publishes.
- Monitor error rates/latency during the post-recovery window.
- Record root cause, changes, evidence, and follow-up actions.

## 12. Dashboards You Should Have

### 12.1. Executive/Operations dashboard

- Readiness/status per instance/node.
- Prometheus target up.
- Request rate, response codes, and latency.
- Synthetic read/write canaries for critical groups/repositories.
- P50/P95/P99 per operation if supported by logs/metrics.
- Pipeline failure counts and queue/wait times.
- Top repositories/formats by volume and errors.
- Blob Store/disk capacity and growth forecasts.

### 12.2. Investigation dashboard

- Outbound remote response codes/latency.
- 401/403/409/429/5xx by endpoint.
- Task successes/failures/durations.
- Database connections/latency.
- JVM heap, GC pauses, threads.
- Audit changes over time.
- Node-level differences in HA.
- Release/publish events by principal/repository.
- Retention/cleanup task timelines.

Operational dashboards should include owners, clear legends, explicit units (ms, bytes, percent, req/s), and sensible default time ranges. Avoid cramming every metric onto a single dashboard.

## 13. HA, Nodes, and Log Aggregation

In HA or multi-node environments:
- Scrape each node if metrics are node-local; add a cluster/service view if a shared endpoint exists.
- Preserve `node`/`instance` labels to spot a drifting node.
- Collect logs from all nodes and keep timestamps/timezones aligned.
- Correlate `nodeId` in audit events.
- Monitor load balancer health and backend pools.
- Monitor traffic distribution.
- Do not assume the Log Viewer UI aggregates logs across all nodes; Sonatype states HA logs live separately on each node and Log Viewer is unavailable in the UI.
- Monitor shared databases and blob stores, as a single backend can affect multiple nodes.

Monitoring only the load balancer lets healthy nodes mask a failing node. Monitoring only individual nodes can trigger noisy alerts even when the overall service meets SLO; combine node-level checks with user-path synthetics.

## 14. Operating Alerts Without Alert Fatigue

### 14.1. Grouping and deduplication

Group alerts by `instance` + `environment` + `repository`/`format`. If an outage breaks hundreds of pipelines at once, emit one parent incident listing affected jobs rather than paging once per request.

Deduplicate by shared root cause:
- Reverse proxy outage.
- Nexus instance not ready.
- Shared database failure.
- Blob store/disk full.
- Upstream registry down.

### 14.2. Maintenance and suppression

- Silence alerts during approved, time-bounded maintenance windows.
- Never silence critical security/audit alerts simply because a deployment is underway.
- Suppress downstream symptoms while a root-cause alert is active, while keeping dashboards visible.
- Automatically expire silences when the window closes.
- Record change IDs in annotations.

### 14.3. Alert reviews

Monthly or after incidents:
- Which alerts led to no action?
- Which false positives keep recurring?
- Which alerts fired too late?
- Were there pipeline failures with no alert?
- Are SLOs/error budgets still appropriate?
- Are runbook steps outdated after upgrades?
- Do thresholds/canaries need adjustment?
- Are owners/on-call contacts accurate?

## 15. Lab: Creating Alerts Tied to Pipeline Canaries

**Scenario:** a Nexus lab serves a Maven group, a Docker group, a Maven release hosted repository, and a Raw test hosted repository. Prometheus scrapes metrics; synthetic jobs verify reads/writes.

### Part A — preparation

1. Record Nexus version/edition and topology.
2. Check status/readiness endpoints.
3. Identify the version-appropriate Prometheus metrics path.
4. Create a scrape account with only `nx-metrics-all`.
5. Configure Prometheus HTTPS scraping and confirm the target is UP.
6. Collect baselines during idle and CI hours.
7. Identify configured log paths and retention.

### Part B — read/write canaries

1. Choose a small, stable artifact for the read canary.
2. Write a synthetic download job using a read-only identity.
3. Create a dedicated test hosted repository for the write canary.
4. Publish an object with a unique timestamp/run-ID identifier.
5. Read back and compare SHA-256.
6. Clean up objects with a restricted test role; do not use release hosted.

### Part C — alerts

1. Create a sustained read canary failure alert.
2. Create a write canary failure alert.
3. Create an alert for Prometheus scrape target down.
4. Add dashboard panels for status, latency, 5xx, tasks, disk, and pipeline failures.
5. Write a runbook with owner and escalation.
6. Send a test alert to the lab channel and verify deduplication.

### Part D — controlled fault injection

In the lab:
1. Block network access from the synthetic runner to Nexus to test the read alert.
2. Use wrong test credentials to verify monitoring classifies 401/403.
3. Disable outbound access to a mock upstream to observe proxy/cold-cache symptoms.
4. Constrain disk in the lab if a safe sandbox exists; never touch production hosts.
5. Trigger a controlled lab task failure to test task log alerts.
6. Restore each dependency and verify canaries/pipelines turn green again.

### Lab Results Sheet

```text
Nexus version / edition: _________________________________
Topology / nodes: ________________________________________
Read status endpoint result: _____________________________
Write status endpoint result: ____________________________
Prometheus endpoint: _____________________________________
Scrape identity privilege: ________________________________
Scrape target status: ____________________________________
Read canary repository / artifact: _______________________
Write canary hosted repository: __________________________
Baseline P95 resolve latency: ____________________________
Read alert condition / duration: __________________________
Write alert condition / duration: _________________________
Disk/blob capacity alert: _________________________________
Outbound proxy alert: _____________________________________
Log sources collected: ___________________________________
Pipeline run correlated: __________________________________
Fault injection result: __________________________________
Runbook owner / escalation: ______________________________
Recovery verification: ___________________________________
```

## 16. Self-Check Questions

1. Why should alerting start from pipeline impact?
2. How does readiness differ from liveness and write readiness?
3. Why can `/status/check` return HTTP 200 while having failed checks?
4. How did the Prometheus endpoint change in Nexus 3.81?
5. Why should the scrape account only have metrics privileges?
6. How does `request.log` differ from `outbound-request.log`?
7. In what scenarios is the audit log useful?
8. Why can high CPU not serve as the sole proxy for pipeline outages?
9. How should the read availability SLI be measured?
10. Why does a read canary not replace a write canary?
11. When Maven resolution fails, how do you distinguish cached vs. cold-cache cases?
12. What investigation paths do 401, 403, 409, and 5xx suggest?
13. Why should you not grant admin to fix every publish error?
14. In HA, why are per-node logs/metrics needed?
15. How can failed cleanup tasks affect capacity?
16. Why should missing previews or missing metrics not be treated as "no problem"?
17. What information does a good runbook need before an incident?
18. What conditions must be met before closing an incident?

## 17. Official References

1. [Sonatype — Prometheus](https://help.sonatype.com/en/prometheus.html) — metrics endpoints, path changes in Nexus 3.81, and the `nx-metrics-all` privilege.
2. [Sonatype Support — System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository) — status, writable, checks, metrics, and version availability.
3. [Sonatype — Logging](https://help.sonatype.com/en/logging.html) — `nexus.log`, `request.log`, `outbound-request.log`, audit/task logs, rotation, and Log Viewer.
4. [Sonatype — Auditing](https://help.sonatype.com/en/auditing.html) — audit events, attributes, event types, and retention.
5. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html) — task lifecycle and task logs.
6. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — scrape jobs, authentication, labels, and alerting.
7. [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — rule expressions, duration, labels, and annotations.
8. [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) — golden signals and monitoring by user impact.

> **Completion criteria:** learners can monitor read/write readiness, Prometheus, and Nexus logs for their exact version; define SLIs/SLOs tied to resolve/publish pipelines; create alerts with severity, owners, runbooks, and blast radius; correlate pipeline runs with request/outbound/audit/task logs; investigate from symptoms to dependency root causes; and verify recovery via safe canaries/readbacks/pipeline replays.
