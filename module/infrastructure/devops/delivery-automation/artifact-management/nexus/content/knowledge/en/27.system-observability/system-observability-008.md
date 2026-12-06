# Detecting Usage Beyond Limits or Abnormal Publishing Traffic

> **Chapter:** System Observability  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts in the build and release pipeline; including hosted/proxy/group repositories, Maven, npm, Docker registry, retention policies, access control, CI/CD, backup, and troubleshooting.

## Learning Objectives

After this lesson, you can:
1. Distinguish between request volume, component/asset count, transferred bytes, and publish counts.
2. Establish usage baselines by repository, format, client, identity, and time.
3. Detect download bursts, abnormal uploads, out-of-scope credential usage, and changes in publisher behavior.
4. Combine Usage Metrics, request logs, audit logs, Prometheus, and CI release records.
5. Design context-aware threshold alerts to avoid mistaking legitimate bursts for incidents.
6. Investigate abnormal publishing traffic, protect artifacts and credentials, and preserve evidence.
7. Apply controls in Nexus, CI, and the network/edge layer without assuming every edition provides identical built-in quotas/rate limits.

## 1. Defining What Is Abnormal

Nexus has multiple dimensions of usage, and they are not interchangeable:

| Signal | Unit of measure | Meaning |
| --- | --- | --- |
| Request volume | HTTP requests | Level of access to repository endpoints |
| Download traffic | Bytes sent to consumers | Volume of data served by Nexus |
| Upload/publish traffic | Bytes received, write requests, and newly created components/assets | Rate of repository content changes |
| Component count | Components | Number of logical packages stored |
| Asset count | Assets/files | Number of physical/logical assets per format |
| Request errors | HTTP status/error counts | Credential, permission, endpoint, or service failures |
| Publisher behavior | Identity, repository, coordinate, version, time | Who published what content and when |

A single package download can generate multiple HTTP requests—for example, metadata, checksums, POMs, and binaries. Therefore, request count does not equal component downloads or unique artifacts. Similarly, high request volume does not imply heavy publishing: consumers restoring via a group can generate massive GET traffic without altering repository contents.

**Abnormal traffic** is behavior that deviates significantly from baseline and cannot be explained by build/release schedules, consumer growth, cache misses, migrations, or approved events. Multiple signals and context must be combined before concluding abuse.

## 2. Building Usage Baselines

A baseline models normal operating patterns for comparison. Avoid using a single global threshold across the entire instance when repositories serve different roles.

Segment baselines by:
- Repository and format: Maven group, Maven hosted, npm proxy, Docker hosted, Raw releases.
- Activity type: read/download, publish/upload, delete/cleanup, metadata/API.
- Identity: developer, CI consumer, CI publisher, anonymous, or partner.
- Time: business hours, nights, weekends, release windows.
- Client/source: IP/NAT, user-agent, runner pool, network zone.
- Resources: requests, bytes, latency, errors, component/asset growth.

Simple baseline examples:

| Group | Normal behavior | Signals worth inspecting |
| --- | --- | --- |
| CI consumer reading Maven group | GET bursts aligned with build schedules, heavy metadata requests | Off-schedule spikes or one identity scraping unrelated packages |
| Release publisher writing Maven hosted | Controlled publishes per release pipeline | Uploads from personal accounts, odd repositories, or rapid version bursts |
| Docker consumer pulling images | Many manifest/layer requests, high bytes during node rollouts | Same identity pulling batches of images outside assigned namespaces |
| npm publisher | Publishing packages from approved release jobs | Publishing from PR jobs, unusual package/version names, or rapid repeats |
| Raw downloads | Large bundle downloads during rollout windows | Full-path scraping or continuous downloads from unfamiliar sources |

### 2.1. Choosing windows and statistics

Collect data over both short and long windows:

- 1–5 minutes: detect bursts, upload/download storms, and sudden errors.
- 15–60 minutes: compare against typical build/release phases.
- 24 hours: detect daily growth and scheduled job patterns.
- 7–30 days: uncover trends, seasonal patterns, and baseline shifts.

For volatile metrics, use medians and percentiles (p95/p99) rather than averages alone. Anomalies can be defined as crossing an absolute threshold or deviating from baseline by ratio/standard deviation, always enforcing a minimum volume to avoid alerting on a handful of requests.

Initial policy examples (must be calibrated with real data):

| Signal | Sample alert condition | How to reduce false positives |
| --- | --- | --- |
| Download burst | 5-minute requests or bytes multiples above p95 baseline | Suppress registered rollout/build windows |
| Publish burst | Publisher identity uploads to hosted outside release windows or exceeds expected package counts | Cross-check release manifests and CI run IDs |
| New publisher | Identity has never published to the repository before | Check onboarding/change records |
| Failed auth surge | Sharp rise in 401s from the same IP/identity | Separate expired credentials from brute-force/secret misuse |
| Write error surge | 403/409/5xx on hosted rising after deployment | Cross-check CI runs, permissions, and repository policies |
| Storage growth | Bytes/components growing faster than forecast | Check Docker layers, duplicate artifacts, and retries |

These multipliers/thresholds are starting examples, not default limits or SLAs enforced by Nexus.

## 3. Data Sources in Nexus

Reliable anomaly detection requires combining multiple data sources.

| Source | Useful data | Question answered |
| --- | --- | --- |
| Usage Metrics / Usage Center | Request totals, peak requests, component totals per edition/version | At what scale is the instance being used? |
| Metrics REST API / Prometheus | Metric time series, JVM/system/HTTP indicators, and exposed metrics | When did load spike and is the instance saturating? |
| `request.log` | Request time, IP, user, user-agent, method, path, status, bytes, duration | Who called which endpoint, how much was read/written, and with what outcome? |
| `audit.log` | Configuration changes, asset/component additions/deletions, security/task events by user/process | Did any configuration or write/delete changes occur? |
| `nexus.log` and task logs | Application warnings/errors, startup/shutdown, task failures | What errors occurred at the same time? |
| CI/CD release records | Pipeline ID, commit, package coordinate, version, publisher identity | Was the upload initiated by a valid release job? |
| Reverse proxy/WAF/network logs | True client IP, TLS route, rate, deny/allow, request size | Which network sent the traffic and how did edge controls handle it? |

Not every edition/version exposes the exact same metrics or UI. Check instance documentation and API access permissions before building dashboards.

## 4. Usage Metrics: Requests Are Not Components

Sonatype Usage Metrics count HTTP requests to repository endpoints (`/repository/*`). A single component download can generate multiple requests because clients may fetch metadata, artifacts, and related files.

Key points to remember:
- Usage Metrics only count requests to repository endpoints per documentation; they do not represent all API/admin requests.
- A high request count may reflect consumers downloading many packages rather than publishers creating many components.
- Component count and asset count measure stored content, not request volume.
- Display and update cadences differ by Nexus edition/version.
- Monthly request metrics are calculated in UTC; some metrics update hourly while others update daily.

Sonatype documentation notes that Usage Metrics appear in Usage Center for administrators and differ between Community and Pro. HA support for usage information was added in Nexus Repository 3.80.0. Verify your deployed edition/version before relying on a specific metric.

### 4.1. Service Metrics Data API

For Nexus 3.81.0 and later, the service metrics data endpoint uses:

~~~text
GET /service/rest/metrics/data
~~~

Prior to 3.81.0, the historical endpoint was `/service/metrics/data`. The API requires an appropriate metrics privilege (`nx-metrics-all` or the metrics privilege specified in your version's documentation).

Sonatype documents several fields related to Usage Center:

| Metric | JSON path | Meaning |
| --- | --- | --- |
| Total Components | `gauges."nexus.analytics.component_total_count".value` | Current total components |
| Requests per Day | `gauges."nexus.analytics.content_request_count".value.day` | Total repository requests for the day |
| Max Components (30 days) | Maximum component count over the time series | Peak component count in the monitoring window |

Metric names/paths and availability can vary across releases. Inspect the actual response and your instance's API documentation; do not hardcode paths across different versions.

## 5. Request Logs: Detecting Read and Write Behavior

`request.log` is a primary source for analyzing inbound repository traffic. According to Sonatype's logging documentation, fields include timestamp, client IP, authenticated user ID, user-agent, response status, bytes sent, and processing time; request data also reveals method and endpoint.

Group by dimensions:

- `repository`/path: which hosted, proxy, or group is receiving traffic.
- HTTP method: GET/HEAD usually relate to reads; PUT/POST/PATCH/DELETE may relate to writes or other operations depending on endpoint/format.
- Status: success, auth failure, forbidden, conflict, server error.
- Authenticated user and source IP: identify principal and origin.
- Bytes sent/received and response time: estimate download/upload load and latency.
- User-agent: distinguish Maven, npm, Docker, NuGet, automation, or unfamiliar clients.

Do not classify publishing by HTTP method alone. Docker uploads involve multiple protocol requests; some metadata endpoints also use POST; some formats use PUT for package uploads. Always cross-check path, format, identity, and audit/CI evidence.

### 5.1. Log query example

Assume request logs are shipped into a central logging system with standardized field parsing. The illustrative query below uses pseudo-syntax; adapt it to Elasticsearch/OpenSearch/Splunk/Loki as operated by your organization.

~~~text
Filter: repository = "maven-releases"
       AND method IN ("PUT", "POST")
       AND status >= 400

Group by: user, client_ip, path, status
Window: 15 minutes

Aggregate: count(), sum(bytes_received), p95(response_time)
~~~

For example, this detects a user making repeated write requests to hosted releases outside a release window. Next, correlate those paths with component/asset events in the audit log and release manifests.

### 5.2. Do not overlook NAT and user-agent

Multiple runners can share a single NAT IP; many requests from one IP do not prove a single user. User-agents can be spoofed or altered by client wrappers. Treat IP and user-agent as secondary signals alongside identity, repository scope, CI run ID, and audit events.

## 6. Audit Log: Detecting Repository Changes and Publishes

When the Audit capability is enabled, Nexus writes audit events to `$data-dir/log/audit/audit.log`. Sonatype documentation states the audit log records configuration changes, asset or component additions/deletions, and security/task events. Each line is JSON and the log rotates.

Useful event types/domains include:

| Domain/event | Used to detect |
| --- | --- |
| `repository.asset` created/deleted | Newly added or deleted assets |
| `repository.component` created/deleted | Newly created or removed components |
| `security.user` / `security.role` | Users/roles created, updated, or deleted |
| `security.user-role-mapping` | Membership/role mapping changes |
| `tasks` scheduled/started/failed | Abnormal operational or cleanup tasks |
| `blobstore` created/updated/deleted/started/stopped | Storage changes |
| `security.realm` changed | Authentication mechanism changes |

The audit log is not a complete access log of every package download. To see which GET request transferred how many bytes, use the request log; to see who created/deleted components, consult the audit log. Do not expect a `repository.component created` event to contain full pipeline context without linking it to request/release records.

### 6.1. Ensuring audit events are recorded

Sonatype notes that audit events are logged at the INFO level. If the ROOT logger is set higher, such as WARN/ERROR, audit events may not be written to `audit.log`. Check logging configuration and ensure the audit capability is enabled. Never raise all logging to DEBUG long-term just for investigations, as it increases disk usage and risks exposing sensitive data.

## 7. Detecting Abnormal Publishing Traffic

Publisher behavior should be evaluated across a matrix:

| Signal | Anomaly example | Evidence to cross-check |
| --- | --- | --- |
| Identity | Developer account begins publishing to release hosted | Role mappings, request log, audit log |
| Repository | CI publisher writes to an out-of-scope repository | CI config, privileges, deployment URL |
| Timing | Multiple uploads outside release windows | Pipeline schedule, approval/change records |
| Volume | Sudden jump in packages/assets or received bytes | Build output manifest, pipeline artifact list |
| Version | Re-publishing a stable version or many random versions | Release tag, immutability policy, digests |
| Format/path | Maven publisher writing to unrelated Raw/Docker repositories | Client/user-agent, repository path, identity scope |
| Result pattern | Multiple 401/403s followed by success with another credential | Secret rotation, login logs, client retries |
| Delete/change | Bulk asset/component deletions or repository policy changes | Audit log, task schedule, admin change tickets |

### 7.1. Distinguishing legitimate release bursts from incidents

A large release can produce a legitimate publish burst. Before escalating as an incident, check:

1. Is there a registered release window or change ticket?
2. Is the publisher identity an approved service account?
3. Is the target repository in the pipeline's allowlist?
4. Do coordinates/versions match the release manifest and Git tag?
5. Do asset counts and total bytes align with the build manifest?
6. Do post-publish digests match approved build outputs?
7. Are there concurrent strange deletes or configuration changes?

If the event is legitimate, record the updated baseline after the release completes. Never automatically raise baselines based on an unverified burst.

## 8. Detecting Usage Beyond Limits

"Beyond limits" can mean exceeding a license/plan quota, exceeding an internal usage budget, or crossing an organization-defined operational threshold. Distinguish clearly:

- **Usage allowance/plan metric:** figures governed by edition/license/contract and shown in Usage Center.
- **Operational threshold:** thresholds set by operations for request rates, bytes, storage growth, latency, or concurrency.
- **Security threshold:** thresholds triggering investigation when an identity/IP/repository behaves anomalously.

Do not treat Usage Metrics as a rate limiter. Measuring requests does not block requests. Do not assume every Nexus deployment includes built-in per-user quotas or per-repository hard limits. When rate or burst limiting is needed, apply appropriate controls in CI, reverse proxy/WAF/API gateway, or network layers per architecture; verify edition capabilities and avoid breaking package protocols.

### 8.1. Example operational thresholds

| Resource | Threshold to watch | Action |
| --- | --- | --- |
| Requests/minute | Exceeding baseline by repository/client | Investigate bursts, cache misses, or loops |
| Upload bytes/hour | Higher than release plan/forecast | Check publisher identity and manifest |
| Component growth/day | Rapid off-schedule growth | Check duplicate versions, automation loops, or malicious uploads |
| Disk/blob store | Low free space, high growth rate | Capacity alert and cleanup/retention review |
| 401/403 rate | Spikes from specific identities/IPs | Check credential misuse and roles |
| 5xx/latency | Rising alongside traffic | Check saturation, DB, storage, and upstream |

Set warning/critical thresholds against real capacity and SLOs. For instance, warn when storage is projected below 20% within 7 days or upload rates exceed p95 baseline for 10 minutes; calibrate numbers to your capacity model.

## 9. Dashboard and Alert Design

Dashboards should separate panels by operational question:

**Usage:** requests/day/month, bytes in/out, component/asset counts, and storage growth.

**Traffic:** top repositories/paths, top authenticated users, client IPs/networks, user-agents, methods, and statuses.

**Publishing:** components/assets created, publisher identities, hosted targets, release window matches, and upload bytes.

**Errors:** 401/403/409/5xx, timeouts, upload retries, and task failures.

**Capacity:** blob store free space, filesystem/inodes, database, JVM heap/GC, and request latency.

A good alert needs:
- Scope: instance/repository/format/identity.
- Window: 5 minutes, 1 hour, or 24 hours.
- Baseline/threshold and consecutive breach count.
- Time-bounded exclusions for approved maintenance/release windows.
- Owner and runbook link.
- Evidence: query, dashboard, and request/audit log references.

Never send generic alerts like "Nexus traffic high." Alerts must identify which repository, which identity, what traffic type, and how it deviates from baseline.

## 10. Risk Mitigation Controls

Once an anomaly is confirmed, respond proportionally to severity and evidence:

1. Verify whether the alert corresponds to a registered release/build/migration.
2. Identify the user/service account, source network, repository, path, and format.
3. If credential compromise is suspected, revoke/rotate credentials per incident procedures; do not wait for every request to be analyzed.
4. Narrow publisher privileges or pause affected pipelines under change/incident authority.
5. Apply edge controls (rate limits, IP allowlists, network segmentation) when needed, while testing package protocols and partner access.
6. If suspected malicious artifacts were published, quarantine/block promotion and identify digests and consumers that downloaded them.
7. Preserve request/audit/nexus/CI logs and release evidence before cleanup/rotation.
8. After remediation, verify reads/writes with valid identities and confirm traffic returns to baseline.

Do not automatically delete artifacts solely because upload rates spiked; it could be a legitimate release or evidence required for investigation. Do not block an entire NAT IP if legitimate consumers share the same egress.

## 11. Correlation: Connecting Requests, Audits, and CI

To investigate an abnormal publisher, link:

| Source | Correlation key |
| --- | --- |
| CI release record | Pipeline/run ID, commit SHA, tag, actor |
| Request log | Timestamp, authenticated user, client IP, method, path, user-agent, status |
| Audit log | Timestamp, initiator, event type, component/asset/repository context if present |
| Search API | Repository, component coordinate, asset ID, version, checksum |
| Storage metrics | Before-and-after blob store/repository usage |

Synchronize timezones across Nexus, CI, proxies, and SIEM. Nexus Usage Metrics may use UTC; logs may use local timezones/offsets. Preserve raw timestamps and normalize during analysis.

Example correlation flow:

~~~text
CI run release-4812
  -> publisher identity: ci-release-bot
  -> expected target: maven-releases
  -> expected coordinate: org.example:payments-api:2.8.1
  -> expected asset set: POM + JAR + sources JAR
  -> expected digest list: release manifest

request.log
  -> identity/path/method/status/bytes/time

audit.log
  -> component/asset created events

Search API + download
  -> verify final component and each asset digest
~~~

If an event lacks a matching pipeline run or coordinates/bytes/paths diverge from the manifest, escalate for investigation. A pipeline ID may not appear directly in `request.log`; link via identity, timestamp, endpoint, and release records.

## 12. Data Retention, Privacy, and Log Hygiene

Request logs and audit logs can contain usernames, IPs, paths, user-agents, and details of internal activity. Manage them as sensitive operational data:

- Ship logs to a SIEM/log store with proper access controls and retention.
- Synchronize clocks/NTP for accurate correlation.
- Never log Authorization headers, passwords, bearer tokens, or API keys.
- Restrict who can read audit/request logs and who can export them.
- Protect log integrity and backups per incident/audit policy.
- Retain logs long enough to investigate release/credential incidents; balance privacy and legal requirements.
- Consider masking IPs/identities in broadly shared dashboards.

Sonatype documentation describes request logs, audit logs, and log rotation; default retention days may differ by log type/version/edition or configuration. Verify actual policy before relying on logs as a sole evidence source.

## 13. Hands-On Exercise: Detecting an Abnormal Publisher

**Scenario:** `maven-releases` normally sees 1–3 release publishes per day from `ci-release-bot`. Suddenly, within 10 minutes, a surge of uploads arrives from a developer account with many unfamiliar component versions.

### Task A — build a baseline
1. Collect 30 days of request counts, bytes received/sent, statuses, and latencies.
2. Group by repository, user, method, path, and user-agent.
3. Cross-check `repository.component` and `repository.asset` audit events.
4. Gather release/CI schedules to mark legitimate peaks.
5. Compute p50/p95/p99 and determine warning/critical thresholds.

### Task B — investigate the alert
1. Identify the identity, source IP, client, and repository with abnormal uploads.
2. Check for a matching release ticket/pipeline run.
3. Search created components/assets by version and path.
4. Compare digests/asset lists against release manifests.
5. Check whether `security`/`user-role-mapping` events changed prior to the alert.
6. Classify: legitimate release, pipeline loop, credential misuse, or undetermined.

### Task C — respond
1. In the lab, simulate rotating/revoking the publisher credential.
2. Restrict the publisher role strictly to its assigned repository.
3. If using reverse proxy/WAF rate limiting, simulate a burst and verify legitimate clients still succeed.
4. Identify artifacts needing quarantine/hold and consumers that downloaded them.
5. Preserve logs/evidence before cleanup.

### Task D — improve alerts
1. Add separate alerts for request bursts and publish event bursts.
2. Add time-bounded exclusions for CI release windows.
3. Alert on new publisher identities or out-of-allowlist target repositories.
4. Add a correlation dashboard combining requests + audits + CI runs.
5. Test for false positives using an approved large release.

### Acceptance Record

| Field | Data to record |
| --- | --- |
| Nexus version/edition | Actual version and edition |
| Usage source | Usage Center, metrics API, Prometheus, logs |
| Baseline window | Time range and timezone |
| Repository/format | Monitored scope |
| Identity | Developer, CI consumer, publisher, anonymous |
| Traffic | Requests, bytes, method, status, latency |
| Publish evidence | Audit events, components/assets, CI run ID |
| Threshold | Warning/critical, duration, exclusions |
| Response | Credentials, roles, edge controls, quarantine |
| Evidence | Log references, queries, digests, owner |

### Self-Assessment Questions
1. Why is request count not equivalent to package downloads?
2. Which endpoint paths do Usage Metrics primarily count?
3. Why should component count and asset count be monitored separately?
4. What different questions do request logs and audit logs answer?
5. Which `request.log` fields help spot an abnormal publisher?
6. Why can you not rely solely on HTTP PUT/POST to identify publishing?
7. How should baselines be segmented by repository, identity, and time?
8. How do you distinguish a legitimate release burst from credential misuse?
9. Which Usage Center-related metrics can the Service Metrics Data API provide?
10. Why are usage metrics not a rate limiter?
11. When abnormal uploads are detected, how should evidence be preserved and risk mitigated?
12. How do you correlate requests, audit events, Search API, and CI runs?

## 14. Key Takeaways

- Distinguish requests, bytes, component counts, asset counts, and publish events; one download can create many HTTP requests.
- Build baselines by repository, format, operation, identity, client/network, and time window; combine p95/p99 with absolute thresholds.
- Usage Metrics focus on requests to `/repository/*`; display and update behavior vary by edition/version.
- Use `request.log` to analyze inbound traffic, method, path, identity, IP, user-agent, status, bytes, and duration.
- Use `audit.log` to track component/asset additions/deletions and security/configuration/task changes; the audit log is not a full access log.
- Correlate requests + audits + CI release records + Search API/digests to confirm whether an upload came from a valid pipeline.
- Usage Metrics measure activity; they do not block requests. Rate limits/quotas require edition-supported features or controls at CI/edge/network layers.
- Before blocking or deleting, rule out release windows, NAT/shared runners, and maintenance; preserve evidence and handle credentials/privileges and quarantine per incident process.

## References

- [Sonatype — Usage Metrics](https://help.sonatype.com/en/usage-metrics.html)
- [Sonatype — Auditing](https://help.sonatype.com/en/auditing.html)
- [Sonatype — Logging](https://help.sonatype.com/en/logging.html)
- [Sonatype — Service Metrics Data API](https://help.sonatype.com/en/service-metrics-data-api.html)
- [Sonatype — Prometheus](https://help.sonatype.com/en/prometheus.html)
- [Sonatype — Usage-Based Consumption Guide](https://help.sonatype.com/en/usage-based-consumption-guide-for-self-hosted.html)
