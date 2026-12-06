# Monitoring Blocked Proxies, Upstream Errors, and Cache Hit Ratio

## 1. Operational Problem

An organization uses Sonatype Nexus Repository as a shared dependency access point for hundreds of pipelines. Developers and CI download Maven packages, npm modules, container images, and other artifacts through proxy/group repositories. One morning, builds begin slowing down and several jobs report dependency download failures. A repository still shows as Online, yet the upstream registry intermittently times out; another proxy transitions to `Remote Auto Blocked and Unavailable`. Meanwhile, outbound traffic surges because cache hits drop.

The operations team needs to answer:
- Which proxies are manually blocked, auto-blocked, or remote unavailable?
- Are upstream errors caused by DNS, TLS, timeouts, rate limits, or upstream 5xx responses?
- Is Nexus caching artifacts or sending every request to upstream?
- Do cache hits/misses fluctuate by hour or by repository?
- Why is the cache hit ratio low after adding a proxy node?
- Can the Status API prove that disk and database are both healthy?
- Which metrics endpoint matches the running Nexus version?
- How do you correlate Prometheus metrics with request logs and Nexus logs?
- Which alerts indicate real incidents without paging during new cache warm-ups?

This lesson focuses on three signals:
1. **Proxy state and health:** whether a repository is allowed to reach its remote or has been blocked/auto-blocked/remote unavailable.
2. **Upstream errors:** outbound requests encountering DNS, TLS, timeout, HTTP status, or rate-limit errors.
3. **Cache effectiveness:** proportion of requests served from cache versus requests going upstream, measured over a clearly defined window.

No single metric answers all three questions. You need to combine repository state, Prometheus metrics, request logs, nexus logs, and client-side checks.

This lesson belongs to the **System Observability** chapter in the Sonatype Nexus Repository operations module for managing, distributing, and controlling artifacts in build/release pipelines. The direct topic is **monitoring blocked proxies, upstream errors, and cache hit ratio**.

After this lesson, you can:
1. Distinguish proxy states: Online, Remote Available, Remote Unavailable, manually blocked, and auto-blocked.
2. Check health checks and upstream status via UI/API.
3. Identify the Prometheus metrics endpoint for your Nexus version.
4. Grant least-privilege metrics permissions so Prometheus scrapes safely.
5. Read request logs and nexus logs to find upstream errors.
6. Calculate proxy cache hit/miss ratios using clear definitions and time windows.
7. Design dashboards/alerts for blocked proxies, upstream errors, latency, and caching.
8. Distinguish Nexus status endpoints from infrastructure and external database monitoring.
9. Diagnose cache misses caused by cold caches, new workloads, new nodes, or upstream churn.
10. Troubleshoot by runbook without arbitrarily disabling auto-block or deleting caches.

> Endpoints, metric names, UI, and privileges depend on the Nexus Repository version/deployment. Starting in Nexus Repository 3.81.0, Prometheus and metrics data paths changed. Always inspect your instance's own Swagger/metrics endpoints before configuring. Repository names and alert thresholds in this lesson are examples, not Sonatype defaults.

## 2. Understanding Proxy Repository States

### 2.1. Repository type and remote dependencies

A proxy repository stores a remote URL configuration and caches components as consumers request them. The first request for an asset may require reaching upstream; subsequent requests can be served from cache if the content remains valid and policies do not require revalidation.

Examples:

~~~text
maven-central (proxy)
  remote: https://repo1.maven.org/maven2/

npmjs-proxy (proxy)
  remote: https://registry.npmjs.org/

docker-hub (proxy)
  remote: upstream registry endpoint
~~~

A group repository can contain multiple proxy and hosted repositories. When investigating consumer errors, determine whether requests hit a proxy directly or go through a group; a group's status does not fully reveal upstream causes on individual members.

### 2.2. Proxy states to distinguish

Repository Management in Nexus displays different states:

| State | Operational meaning | What to check |
| --- | --- | --- |
| Online - Uninitialized | New proxy, has not yet initialized remote activity | First request, remote URL, network/TLS |
| Online - Ready to Connect | Ready to connect to remote | Send a safe test request and check logs |
| Online - Remote Available | Proxy has completed successful requests to remote | Monitor ongoing errors/latency |
| Online - Remote Manually Blocked | Manual block setting prevents remote requests | Verify change/owner and reason for block |
| Online - Remote Auto Blocked and Unavailable | Auto-block prevents access because remote is unreachable | Verify upstream/network before unblocking |
| Online - Remote Unavailable | Remote unavailable, but repository is not configured to auto-block | Check request failures and auto-block settings |
| Offline - Repository Offline | Repository set Offline in settings | Check changes and repository state |

State presentation may vary slightly by version/UI. Do not assume Online means upstream is always healthy: `Online - Remote Auto Blocked and Unavailable` is still an online-configured repository whose remote requests are blocked.

Source: [Sonatype Repository Management](https://help.sonatype.com/en/repository-management.html).

### 2.3. Manual block vs. auto-block

**Manual block** is an intentional operational decision. An operator may block a remote during maintenance, when an upstream is suspect, or when outbound requests must be halted.

**Auto-block** is automatic proxy behavior when Nexus determines the remote is unavailable per configured conditions.

Therefore:
- Manually blocked states require a change record or owner confirmation before unblocking.
- Auto-block requires investigating why the remote is unavailable before re-enabling.
- Unblocking while upstream is still failing can increase timeouts and request failures.
- Do not switch manual block to auto-block (or vice versa) to hide symptoms.

### 2.4. Groups complicate observability

A group can contain multiple proxy members. An artifact may be found in a hosted member or another proxy member before reaching a failing upstream.

~~~text
maven-public (group)
  1. maven-releases (hosted)
  2. maven-central (proxy)
  3. vendor-proxy (proxy)
~~~

A successful request through a group does not prove every proxy member is healthy. A failing member might not impact a request if the artifact is found in another member.

Dashboards should observe per member repository, and logs should capture both the group endpoint and serving repository where data permits.

## 3. Proxy Health Checks

### 3.1. Repository health check

Nexus supports repository health checks for proxy repositories. The current API Reference lists:

~~~http
POST   /service/rest/v1/repositories/{repositoryName}/health-check
DELETE /service/rest/v1/repositories/{repositoryName}/health-check
~~~

`POST` enables health checks for a proxy; `DELETE` disables them. These are repository configuration operations requiring appropriate privileges. Check your instance's API Reference before automating.

Do not repeatedly call `POST`/`DELETE` as a simple liveness probe. Enabling health checks can trigger analysis activity and stored results; understand the impact, stored state, and UI display.

Source: [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html).

### 3.2. Health checks vs. test requests

Health checks evaluate repositories/remotes according to product capabilities. Client test requests can prove a specific URL resolves, but they do not comprehensively test every format/path or remote capability.

Use in combination:
- Repository health check status.
- Proxy repository state.
- Non-mutating test requests to a known artifact.
- Nexus request/nexus logs.
- Network checks from the same network zone as the Nexus node.

### 3.3. Checking upstream outside Nexus

When a remote fails, test layer by layer:
1. DNS resolution of the remote hostname from the Nexus node.
2. TCP connection to the remote port.
3. TLS handshake and CA chain/hostname validation.
4. Proxy/firewall/egress routing.
5. HTTP response code from upstream.
6. Remote authentication/tokens if configured.
7. Upstream rate limits/quotas or maintenance.
8. Latency and packet loss.

A `curl` from a developer laptop does not prove the Nexus server shares the same DNS, route, outbound proxy, or CA trust.

### 3.4. Do not disable TLS verification to fix upstream errors

If the TLS handshake fails, check expired certificates, hostname mismatches, intermediate CA chains, proxy TLS inspection, and trust stores. Do not disable certificate verification or accept insecure TLS just to turn a proxy green.

## 4. Metrics Endpoints by Nexus Version

### 4.1. Prometheus endpoint

Nexus Repository can export metrics in Prometheus format.

| Nexus version | Prometheus metrics path |
| --- | --- |
| Before 3.81.0 | `/service/metrics/prometheus` |
| 3.81.0 and later | `/service/rest/metrics/prometheus` |

The endpoint requires the `nx-metrics-all` privilege. Monitor configurations must use the version-appropriate endpoint; the old URL on newer versions may return 404.

Source: [Sonatype Prometheus](https://help.sonatype.com/en/prometheus.html).

### 4.2. Metrics data endpoint

| Nexus version | Metrics data path |
| --- | --- |
| Before 3.81.0 | `/service/metrics/data` |
| 3.81.0 and later | `/service/rest/metrics/data` |

From 3.81.0 onward, the endpoint requires `nexus:metrics:read`. Metrics data can also be inspected in `metrics.json` inside a Support ZIP per Sonatype documentation.

Source: [Nexus Repository Telemetry](https://help.sonatype.com/en/nexus-repository-telemetry.html).

### 4.3. Prometheus scrape configuration

Example for Nexus 3.81+:

~~~yaml
scrape_configs:
  - job_name: nexus-repository
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /service/rest/metrics/prometheus
    scheme: https
    basic_auth:
      username: prometheus-reader
      password_file: /etc/prometheus/secrets/nexus-metrics-password
    static_configs:
      - targets:
          - nexus.example.internal:443
~~~

Configuration checklist:
- Create a dedicated user/service identity.
- Grant `nx-metrics-all` per endpoint documentation.
- Store credentials outside version control.
- Verify the TLS CA.
- Restrict network access to the metrics endpoint.
- Do not grant `nx-admin` to Prometheus.
- Verify the Prometheus target is UP with no scrape errors.

For versions before 3.81, simply change `metrics_path` to the legacy endpoint; do not scrape both paths unnecessarily.

### 4.4. Checking scrape targets

In Prometheus, open the Targets page and verify state UP, recent last scrape, reasonable scrape duration, empty error field, collected samples, and unique `node`/`instance`/`environment` labels across Nexus instances.

If a target is DOWN, distinguish 401/403, 404, TLS, timeout, and TCP connection failures. Do not conclude Nexus is down solely from a metrics scrape failure.

### 4.5. Protecting metrics endpoints

Metrics can reveal throughput, request volume, JVM, thread pools, storage, and repository activity. Restrict read access, do not expose the endpoint to the public Internet, and avoid placing credentials into dashboard variables or URL queries.

## 5. Measuring Cache Hits and Cache Misses

### 5.1. Define before measuring

For a proxy repository, a consumer request may be served from cached content, require fetching/validating upstream, fail before content is obtained, or be served by another member in a group.

A simple ratio based on inbound/outbound requests can track proxy node trends:

~~~text
cache_hit_ratio = cache_hits / (cache_hits + cache_misses)
cache_miss_ratio = cache_misses / (cache_hits + cache_misses)
~~~

Sonatype's documentation on scaling with proxy nodes notes that cache hit/miss rates can be derived from metrics endpoint data by comparing inbound and outbound requests through a proxy node. The exact method must match the metrics available in your version and workload.

Source: [Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html).

### 5.2. Distinguish requests from artifact downloads

A single component download can produce multiple HTTP requests: metadata, checksums, manifests, assets, or retries. Therefore:
- HTTP requests do not equal component count.
- Inbound request count does not equal package download count.
- Outbound request count may include validation/metadata requests rather than only binary misses.
- Group requests may be served by another member.

Do not call a simple request ratio a byte cache ratio unless bytes were actually measured. Do not compare cache ratios across two systems if their numerators/denominators use different definitions.

### 5.3. Calculate over a time window

Ratios should be computed on counter deltas within the same window:

~~~text
hits_5m  = hit_counter(now) - hit_counter(5m_ago)
miss_5m  = miss_counter(now) - miss_counter(5m_ago)

hit_ratio_5m = hits_5m / (hits_5m + miss_5m)
~~~

If counters reset due to restarts, rolling updates, or scrape gaps, negative/invalid deltas must be handled. For Prometheus counters, use `rate`/`increase` functions on actual exported metrics rather than manually subtracting final gauge values as counters.

### 5.4. Numerical example

Suppose in 15 minutes 9,000 requests are served from cache and 1,000 requests are classified as cache misses:

~~~text
cache_hit_ratio = 9000 / (9000 + 1000) = 90%
cache_miss_ratio = 10%
~~~

90% is only meaningful under the chosen classification and request scope. It does not mean 90% of bytes were cached, 90% of unique artifacts are present, or the upstream is healthy.

### 5.5. Also track bytes and latency

To understand real-world effectiveness, observe inbound request rate, outbound request rate, inbound/response bytes, outbound bytes, upstream latency, consumer response latency, 4xx/5xx/timeouts, blob store reads/writes, and cache warm-up/node-local state if metrics exist.

A cache with a high hit count on small files may not meaningfully reduce outbound bandwidth if large artifacts consistently miss.

## 6. Request Logs and Nexus Application Logs

### 6.1. nexus.log

The Nexus application log records system events, application activity, warnings, errors, startup/shutdown, and debug details. Log files reside in the data directory under `log`; `nexus.log` is typically rotated and compressed daily.

Use `nexus.log` to find:
- Remote connection exceptions.
- DNS/TLS errors.
- Timeouts.
- Authentication failures with upstream.
- Auto-block transitions.
- Proxy repository exceptions.
- Repository/task errors.
- Startup/restart or thread/resource warnings.

Do not leave system-wide DEBUG enabled long-term without evaluating disk space and performance. Raise log levels selectively, for a bounded duration, per version guidance.

### 6.2. request.log

`request.log` records inbound HTTP requests. Fields described by Sonatype include timestamp, client IP, authenticated user ID, User-Agent, HTTP response status, bytes sent, and total response time.

This data helps answer:
- Which consumers are experiencing errors?
- Are errors concentrated in one runner/segment or affecting everyone?
- Which endpoints/repositories are impacted?
- When did response times begin rising?
- Are 403s caused by policy/auth or 5xx caused by the backend?
- Does byte volume rise alongside cache misses?

`request.log` covers inbound requests; it does not necessarily capture the full HTTP exchange to upstream. Combine it with `nexus.log` and metrics to pinpoint remote causes.

Source: [Sonatype Logging](https://help.sonatype.com/en/logging.html).

### 6.3. Log Viewer and HA

Nexus includes Log Viewer in the UI for administrators with appropriate privileges. In HA deployments, Log Viewer is absent from the UI per Sonatype documentation; logs are stored separately on each node.

When investigating:
- Identify which node received the request.
- Collect logs from every node.
- Use a central logging platform to aggregate.
- Synchronize clocks/NTP.
- Maintain correlation via timestamp, request path, client IP, and status.

Do not assume node A's logs contain errors that happened on node B.

### 6.4. Masking sensitive data

Request paths or user-agents may contain internal details. Do not paste raw logs containing Authorization headers, tokens, signed URLs, or query secrets into public chats/tickets. Redact credentials and private data while preserving timestamps/statuses/request IDs needed for troubleshooting.

## 7. Proxy Monitoring Dashboard

### 7.1. Recommended panel groups

| Dashboard panel | Data | Purpose |
| --- | --- | --- |
| Proxy repository states | Repository Management/API status | Identify unavailable/manual block/auto-block |
| Proxy upstream errors | Parsed `nexus.log` events, error counters if available | Detect remote errors |
| Upstream latency | Request/connection metrics and logs | Detect slow remotes |
| Cache hit/miss ratio | Proxy inbound/outbound request metrics | Track cache effectiveness |
| Request rate | Prometheus/request log | Detect spikes |
| 4xx/5xx rate | HTTP status in `request.log`/metrics | Distinguish auth/client/backend |
| Bytes in/out | Metrics and request log | Measure bandwidth |
| Repository health check | Health-check results | Assess remote health |
| JVM/threads/heap | Prometheus | Identify resource saturation |
| Blob store usage/quota | Blob store API/metrics | Detect storage pressure |

Not all versions export the exact same metric names. Before writing PromQL, collect real sample metrics from your instance and select existing names/labels.

### 7.2. Dashboards by repository and node

Dashboards should filter by environment, Nexus instance, node (if HA), repository name, format, upstream hostname, status class, and client/application/team where logs allow.

Especially in HA or proxy node pools, cluster aggregates can hide an unhealthy node. Display per-node and total views side by side.

### 7.3. Baseline before alerting

Collect data across representative workloads: peak/off-peak hours, CI release peaks, weekends/maintenance, post-deployment cache warm-ups, upstream maintenance windows, and large download jobs.

Set thresholds from baselines and SLOs rather than choosing an arbitrary percentage for all repositories.

## 8. Alerting for Proxies, Upstreams, and Cache

### 8.1. Blocked proxy alerts

Alert when:
- A proxy transitions to `Remote Auto Blocked and Unavailable`.
- A proxy stays Manually Blocked longer than planned.
- A proxy remains `Remote Unavailable` persistently.
- Consumer requests to the endpoint fail repeatedly.

Alert payloads should include repository, permitted remote URL/hostname, state, transition time, node, and owner.

Do not alert purely on Offline status if the repository is intentionally offline during a change window. Cross-check maintenance schedules or expected-state labels.

### 8.2. Upstream error alerts

Watch for timeout rates above baseline, TLS/DNS connection errors, upstream 5xx, 429/rate limits, connection refused, p95/p99 latency, and auto-block transitions.

Distinguish:
- 401/403 at Nexus may stem from identity/roles.
- 5xx/timeouts may stem from Nexus or upstream.
- `Remote Unavailable` state paired with connection error logs narrows the scope.

### 8.3. Low cache hit ratio alerts

Evaluate alongside request volume, cache warm-up time, newly created repositories, remote metadata revalidation, workloads pulling many new versions, new nodes, cache state, and upstream request volume/bytes.

Do not page the team if the ratio is low for 5 minutes after deploying a new node. Use durations, minimum request counts, and baselines.

### 8.4. Example alert logic conditions

~~~text
ALERT ProxyAutoBlocked
WHEN proxy_state == "Remote Auto Blocked and Unavailable"
FOR 2m
LABELS repository, instance, node
ANNOTATIONS owner, remote_host, runbook

ALERT UpstreamFailureRateHigh
WHEN upstream_error_rate > baseline_threshold
AND upstream_request_rate > minimum_volume
FOR 5m

ALERT ProxyCacheHitRatioLow
WHEN cache_hit_ratio < repository_baseline * tolerance
AND cache_request_count > minimum_sample
FOR 15m
~~~

These are pseudo-rules. Real implementations must use your instance's metrics/labels and valid Prometheus rule syntax.

### 8.5. Alerts must be actionable

Each alert should specify what happened, scope of impact, metric/log evidence, repository owner, runbook, whether to roll back or observe, who is authorized to change block state, and resolution criteria.

A generic "low cache ratio" alert is insufficient for on-call action without repository, workload, upstream, and baseline context.

## 9. Investigating Upstream Errors

### 9.1. From symptom to cause

When consumers report slow or failing downloads:
1. Record endpoint, repository, timestamp, client IP, and response status.
2. Determine if the request goes through a group or directly to a proxy.
3. Check the repository state.
4. Check for manual/auto blocks.
5. Check the same timeframe in `nexus.log`.
6. Inspect `request.log` for client impact/latency.
7. Test DNS/TCP/TLS from the Nexus node.
8. Query the upstream health endpoint if provided by the remote.
9. Check rate limits/maintenance.
10. Determine cache hit vs. miss and whether the artifact is already cached.

### 9.2. DNS and network

Symptoms include UnknownHost/name resolution errors, connect timeouts, connection refused, and no route to host. Test on the Nexus host/container/network namespace. A `curl` from a separate jumpbox does not prove Nexus has the same route. Check egress firewalls, NAT, DNS resolvers, and outbound proxies.

### 9.3. TLS/certificates

Symptoms include expired certificates, hostname mismatches, PKIX path building failed, unknown CA/intermediate, or remote certificate changes.

Fix certificate chains and trust configuration. Never disable TLS validation or import untrusted CAs just to clear errors.

### 9.4. HTTP 429 and 5xx

429s typically indicate rate limits/quotas; 5xx indicates remote or gateway errors. Check response headers/`Retry-After` if logged, remote status pages, and request volume. Use appropriate retries/backoff and avoid retry storms from hundreds of concurrent builds.

### 9.5. Auto-block

If a remote is auto-blocked:
- Determine when the state transition occurred.
- Inspect preceding connection failures.
- Verify upstream recovery from Nexus's network path.
- Do not rely on a single successful curl.
- Re-enable/unblock per version/configuration once evidence confirms recovery.
- Monitor initial requests after unblocking.

Do not change states in bulk across all proxies if only one upstream/credential failed.

## 10. Cache Misses and Proxy Performance

### 10.1. Cold cache after deployment

A new proxy node or new repository starts with an empty cache. During warm-up, cache misses are high, outbound requests rise, latency depends on upstream, and consumer performance may trail normal levels.

Sonatype notes that a new proxy node added to a pool has an empty cache; initial cache misses are often high until the cache warms up. This can temporarily degrade downstream performance. You can clone a warm-cache node via backup/restore or an appropriate snapshot, though cloud blob stores require separate buckets/storage references so two instances do not manipulate the same bucket outside supported design.

Source: [Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html).

### 10.2. Abnormally rising cache misses

Causes may include clients continuously requesting new versions, misconfigured cache TTL/metadata policies, changing upstream content, recent node restarts/replacements, workloads shifting to new groups/repositories, cache eviction/cleanup, inconsistent request paths, or consumers bypassing Nexus.

Inspect top request paths, remote hosts, version churn, and inbound/outbound metrics.

### 10.3. Good cache ratio does not mean upstream is completely fine

If most requests hit cache, upstream may be broken while consumers still download existing artifacts. When a new artifact requires upstream, requests will fail. Therefore, keep monitoring upstream health even when hit ratios are high.

### 10.4. Low cache ratio is not always an incident

Workloads with many ephemeral builds, snapshots/new versions, or new image tags naturally incur more cache misses. Evaluate by format, version stability, artifact reuse rate, TTL, asset size, revalidation frequency, and number of nodes sharing cache.

## 11. Status API and Health Signal Limits

### 11.1. Three Status endpoints

The REST API Reference provides:

~~~http
GET /service/rest/v1/status
GET /service/rest/v1/status/writable
GET /service/rest/v1/status/check
~~~

Meaning:
- `/status`: checks whether the server can handle read requests.
- `/status/writable`: checks whether the server can handle read and write requests, i.e., is not in read-only mode.
- `/status/check`: returns results of system status checks.

Sources: [Status API](https://help.sonatype.com/en/status-api.html), [API Reference](https://help.sonatype.com/en/api-reference.html).

### 11.2. Not a hardware/database health check

Sonatype explicitly states that Status endpoints only relay Nexus's internal status. They do not validate hardware, external database connectivity/reachability, or disk access.

Therefore:
- `/status` 200 does not prove the disk has enough free space.
- `/status` 200 does not prove an external database is healthy if the deployment uses an external DB.
- `/status/writable` 200 does not prove remote upstreams are healthy.
- `/status/check` requires inspecting each registered check, not just the overall HTTP status code.

Use separate monitoring for filesystems, JVM hosts, external databases, object storage, and networks.

### 11.3. Node-level status checks in HA

Current APIs include beta cluster/node health check endpoints. In HA, inspect each node and the overall cluster per version documentation. One node may have local errors while requests through the load balancer still succeed via other nodes.

Do not collapse everything into a single uptime boolean.

## 12. Usage Metrics Are Not Cache Hit Ratio

### 12.1. Usage Center

Usage Metrics in Usage Center provide information about deployment scale/usage. According to Sonatype documentation:
- Many usage metrics update within an hour of a change.
- Monthly requests update once per day.
- HA support was added in Nexus Repository 3.80.0.

Requests counted in usage analytics are HTTP requests to repository endpoints; a single component download can generate multiple requests.

Sources: [Usage Metrics](https://help.sonatype.com/en/usage-metrics.html), [Usage Center](https://help.sonatype.com/en/usage-center.html).

### 12.2. Do not use Usage Center in place of Prometheus

Usage Metrics helps track scale/quotas/usage. It is not a real-time cache hit ratio. To investigate proxies:
- Use Prometheus/metrics data.
- Correlate with request logs and `nexus.log`.
- Use repository status/health-checks.
- Use Usage Center for request/component usage on its update cadence.

## 13. Practical Dashboard: Prometheus and Grafana

### 13.1. Verify version and endpoint

1. Record the Nexus version.
2. If 3.81.0+, use `/service/rest/metrics/prometheus`.
3. If older, use `/service/metrics/prometheus`.
4. Verify `nx-metrics-all`.
5. Test scraping from the Prometheus host.
6. Verify TLS and HTTP status.

### 13.2. Ingest metrics into Prometheus

Use job names/labels to separate instances, environments, and nodes. Do not use the same target label for two different instances. Set scrape timeout shorter than interval and monitor scrape health.

### 13.3. Discover actual metrics

List metric names from the endpoint. Locate repository/proxy request groups, inbound/outbound request counters, HTTP server status/latency, JVM/memory/threads, blob store/storage, and database/cache metrics if supported.

Metric names change; do not copy PromQL from another version without verifying metric types, labels, and reset behavior.

### 13.4. Add logs

Collect `nexus.log` and `request.log` into a central logging platform:
- Parse timestamps/timezones.
- Tag instance/node.
- Extract status, duration, bytes, user-agent, and client IP per policy.
- Mask sensitive data.
- Retain logs per security/operational policy.

In HA, collect logs from every node.

### 13.5. Build the dashboard

Include at minimum:
1. Proxy state by repository.
2. Upstream error count/rate.
3. Inbound/outbound requests.
4. Cache hit/miss trend.
5. p50/p95/p99 response times.
6. Bytes in/out.
7. HTTP status distribution.
8. JVM/memory/threads.
9. Blob store usage/quota.
10. Node health.

### 13.6. Configure alerts and run a game day

Use a lab proxy:
- Make the remote unreachable in a controlled environment.
- Observe state transitions.
- Inspect error logs/metrics.
- Restore upstream.
- Verify unblock/recovery steps.
- Ensure alerts have owners/runbooks.
- Never induce outages on production upstreams.

## 14. Symptom-Based Troubleshooting

| Symptom | Possibility | How to check |
| --- | --- | --- |
| Proxy Remote Auto Blocked and Unavailable | Remote unreachable and auto-block enabled | State, `nexus.log`, DNS/TLS/network |
| Proxy Remote Unavailable | Remote failing but auto-block disabled | Request failures, remote status, settings |
| Proxy Manually Blocked | Operator/change placed a block | Change record, owner, repository configuration |
| Slow builds yet requests succeed | Upstream latency or high cache misses | p95/p99, outbound, bytes, logs |
| Cache hit ratio drops after scale-out | New node cold cache | Node age, per-node requests, warm-up |
| Cache hit ratio persistently low | Workload churn, TTL, bypassing Nexus | Paths, client config, remote requests |
| Prometheus target 404 | Wrong pre/post-3.81 endpoint | Nexus version and `metrics_path` |
| Prometheus target 401/403 | Missing credentials/privileges | `nx-metrics-all`, secrets, auth realm |
| Metrics data 403 | Missing `nexus:metrics:read` | Role/permissions |
| `/status` 200 yet users cannot download | Status only verifies general read response | Repository state, RBAC, upstream |
| `/status/writable` fails | Read-only mode or write path issue | Status checks and application logs |
| Disk full while `/status` 200 | Status API is not a disk check | OS/filesystem/blob store monitoring |
| One node fails, cluster still serves | HA load balancer routes to other nodes | Node-level status/logs |
| Upstream 429 | Rate limit/quota | Response headers, remote policy, retry/backoff |
| Upstream TLS error | CA/hostname/expiry/proxy inspection | TLS chain from Nexus node |
| Many 403s in `request.log` | Authorization or IP policy | User/role, IP allowlist, audit |
| Group still downloads when one proxy fails | Artifact exists in another member | Group order and per-member state |
| RHC reports violation while pull succeeds | RHC is analysis/reporting, enforcement is separate | Firewall capability/quarantine policy |

### 14.1. On-call runbook

1. Identify consumer, repository URL, format, and timestamp.
2. Determine if the request went through a group or direct proxy.
3. Check the state of each proxy member.
4. Determine manual block, auto-block, or remote unavailable.
5. Check Prometheus target and metric freshness.
6. Correlate `request.log` with `nexus.log`.
7. Test DNS/TCP/TLS/HTTP to upstream from the Nexus node.
8. Evaluate cache hits/misses and node warm-up.
9. If unblocking is needed, verify upstream recovery and change authorization.
10. Run a test request after recovery.
11. Update dashboards/alerts if missing signals are found.
12. Record incident timeline, impact, root cause, and actions.

### 14.2. When to escalate?

Escalate to the upstream provider when errors are confirmed outside Nexus (429/5xx/maintenance/TLS rollout on their side). Escalate to network/platform when DNS, egress, load balancers, disks, DB, or object storage are abnormal. Escalate to Nexus support when logs/APIs show internal errors, inconsistent states, or abnormal metrics/tasks after collecting support data.

## 15. Hands-On Exercise: Measuring Proxy State and Cache

### 15.1. Lab context

The Nexus lab has a Maven proxy to a public upstream, an npm proxy, a group containing proxies, Prometheus, and Grafana. Central logging or access to `nexus.log`/`request.log` is available.

Create a dedicated identity with `nx-metrics-all`; do not use an operator's admin credentials for Prometheus.

### 15.2. Part A — Metrics endpoint

1. Record the Nexus version.
2. Select the version-appropriate endpoint.
3. Verify the `nx-metrics-all` privilege.
4. Test scraping from the Prometheus host.
5. Confirm the Prometheus target is UP.
6. Save sample metric names and labels.

### 15.3. Part B — Proxy states

1. Record the remote URL and auto-block settings.
2. Check initial status/health-check.
3. Request a known artifact.
4. Correlate `request.log` and `nexus.log`.
5. In the lab, test manual blocking if permitted and confirm state/logs.
6. If an environment to simulate an unavailable upstream exists, observe auto-block behavior.
7. Restore and confirm remote available.

Never intentionally break production Nexus DNS/TLS.

### 15.4. Part C — Cache hits/misses

1. Pick an uncached test artifact.
2. Send the first request through the proxy.
3. Repeat the request to the same path.
4. Capture inbound/outbound metrics before and after.
5. Compare `request.log`, bytes, and latency.
6. Compute hit/miss using your published definition and measurement window.
7. Repeat across multiple artifacts and workloads.
8. Explicitly state whether this is a request ratio or byte ratio.

### 15.5. Part D — Alert test

Create lab alerts for auto-blocked proxy, rising upstream error rate, cache hit ratio dropping below baseline over a minimum window, and Prometheus scrape target down.

Verify notifications contain instance/repository/node, owner, timestamp, and runbook.

### 15.6. Part E — Dashboard and conclusions

At a minimum, the dashboard must show which proxy is blocked/unavailable, where upstream errors are rising, cache hit/miss trends, requests/bytes/latency, which node has issues, and whether metrics are fresh or scrapes are stale.

### 15.7. Evidence Sheet

~~~text
Nexus version/edition/deployment:
Instance/node:
Proxy repository:
Remote URL/host:
Auto-block setting:
Initial repository state:
Prometheus metrics path:
Metrics privilege:
Prometheus target status:
Metrics sample/time:
Request log reference:
Nexus log reference:
Test artifact:
First request status/latency/bytes:
Repeated request status/latency/bytes:
Inbound request delta:
Outbound request delta:
Cache hit ratio definition:
Cache hit ratio result/window:
Upstream error type/count:
Health check result:
Alert fired/cleared:
Recovery/unblock evidence:
Known gaps:
Reviewer/owner:
~~~

### 15.8. Acceptance Checklist

| Item | Passing evidence |
| --- | --- |
| Proxy state | Distinguish manual block, auto-block, remote unavailable |
| Upstream health | Health-check/test and network evidence collected |
| Metrics endpoint | Selected correctly per Nexus version |
| Metrics privilege | No admin credentials used |
| Prometheus | Target UP with fresh samples |
| Logs | `request.log` and `nexus.log` correlated |
| Cache ratio | Defined with window and minimum sample size |
| Bytes/latency | Monitored alongside request ratio |
| Group behavior | Aware failing member can be masked by another member |
| Alerts | Have owners, runbooks, and recovery conditions |
| Status API | Understand limitations with disk/database/upstream |
| HA | Monitored per node |
| Recovery | Unblocked after upstream verification |
| Audit | Timeline, log references, and incident evidence recorded |

## 16. Self-Assessment Questions

1. How does a proxy repository's role differ from a hosted repository?
2. What does `Remote Auto Blocked and Unavailable` mean?
3. How do manual block and auto-block differ?
4. Why does a successful group request not prove every proxy member is healthy?
5. In which Nexus version did the Prometheus endpoint path change?
6. Which privilege does the Prometheus endpoint require?
7. Which privilege does the metrics data endpoint require and when did its path change?
8. Why does `/status` 200 not prove an external database or disk is healthy?
9. How do `request.log` and `nexus.log` assist investigations differently?
10. How can cache hits/misses be calculated from inbound/outbound metrics?
11. Why does request hit ratio not equal byte hit ratio?
12. Why can high cache misses after adding a proxy node be normal?
13. What must be verified before clearing an auto-block?
14. Can Usage Center replace Prometheus cache metrics?
15. How do you verify consumers can download artifacts again after upstream recovery?

**Completion criteria:** learners can distinguish proxy states, identify upstream failure causes, configure the right metrics endpoints and privileges for their Nexus version, calculate cache hit/miss ratios with clear definitions, build dashboards/alerts from metrics and logs, and troubleshoot via runbooks without equating Nexus status to external infrastructure health.
