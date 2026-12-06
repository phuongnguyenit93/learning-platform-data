# Monitoring Service Status and Readiness Endpoints

> **Chapter:** System Observability  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts in the build and release pipeline; including hosted/proxy/group repositories, Maven, npm, Docker registry, retention policies, access control, CI/CD, backup, and troubleshooting.

## Learning Objectives

After this lesson, you can:
1. Distinguish between process/port liveness, read readiness, write readiness, and internal health check status in Nexus.
2. Select the right status endpoint for the Nexus Repository version being run.
3. Write endpoint probe checks with timeouts, HTTP status classification, and minimal unnecessary load.
4. Distinguish internal Nexus status from host, filesystem, database, reverse proxy, and upstream health.
5. Combine status endpoints, Prometheus metrics, logs, and synthetic package requests.
6. Design monitoring/alerting to detect read-only/frozen mode, repository errors, and service degradation.
7. Protect metrics/status endpoints, prevent information leakage, and avoid health check false positives/false negatives.

## 1. Three Different Questions When Checking Health

An HTTP `200 OK` from Nexus does not answer every question about its ability to serve artifacts. You should separate at least three layers:

| Check layer | Question | Example |
| --- | --- | --- |
| Liveness | Is the process/HTTP connector still responding? | Open port, metrics ping |
| Read readiness | Can Nexus serve read requests? | `/service/rest/v1/status` |
| Write readiness | Can Nexus serve both reads and writes, and is it not in read-only/frozen state? | `/service/rest/v1/status/writable` |
| Internal health checks | Are the registered internal status checks healthy? | `/service/rest/v1/status/check` |
| End-to-end availability | Can a real consumer resolve/download an artifact via the published endpoint? | Synthetic Maven/npm/Docker download |

Do not use a single endpoint to replace every probe. An instance may be read-ready while not write-ready; the HTTP connector may be alive while a repository fails to serve; internal Nexus checks may be healthy while the consumer's reverse proxy or DNS is failing.

~~~mermaid
flowchart TD
    A["Monitoring system"] --> B["Liveness / connector probe"]
    A --> C["Read readiness probe"]
    A --> D["Write readiness probe"]
    A --> E["Internal status checks"]
    A --> F["Synthetic consumer request"]
    A --> G["Host / storage / network monitoring"]
    B --> H["Service state model"]
    C --> H
    D --> H
    E --> H
    F --> H
    G --> H
~~~

## 2. Nexus Repository Status Endpoints

For Nexus Repository 3, common status endpoints include:

| Endpoint | Meaning | Authentication | HTTP response |
| --- | --- | --- | --- |
| `GET /service/rest/v1/status` | Ready to serve read requests | Not required per endpoint documentation | `200` when read-ready; `503` otherwise |
| `GET /service/rest/v1/status/writable` | Ready to serve reads and writes, not in read-only state | Not required per endpoint documentation | `200` when writable; `503` otherwise |
| `GET /service/rest/v1/status/check` | Returns results of registered system status checks | Requires appropriate permission; typically admin or documented metrics/status privilege | Read body to evaluate each check; do not rely solely on status code |

Examples:

~~~bash
curl --fail --silent --show-error \
  --max-time 5 \
  https://nexus.example.com/service/rest/v1/status

curl --fail --silent --show-error \
  --max-time 5 \
  https://nexus.example.com/service/rest/v1/status/writable
~~~

The base URL may contain a context path or reverse proxy prefix depending on deployment. Use the hostname that consumers actually call when running end-to-end checks; internal health probes may use direct endpoints per approved architecture.

## 3. Reading the Exact Meaning of Status Codes

### 3.1. Read status

`/service/rest/v1/status` checks whether Nexus can respond to read requests. `200` indicates the instance is read-ready according to this check; `503` indicates it is not ready.

This endpoint is suitable for determining whether an instance can continue serving read traffic. However, it does not prove that every repository, package format, or upstream proxy is working.

### 3.2. Writable status

`/service/rest/v1/status/writable` checks readiness to serve reads and writes, including confirming the instance is not frozen/read-only. An instance may still allow downloads while rejecting publishes.

For systems with release pipelines, configure separate alerts when:
- Read status remains `200` while writable status is `503`.
- Publisher jobs fail while consumer downloads still succeed.
- The instance is intentionally placed into read-only mode for maintenance.

Do not send a generic "Nexus down" alert for every read-only event if operations is performing planned maintenance. Use maintenance states and routing policies to classify properly.

### 3.3. Status check

`/service/rest/v1/status/check` returns a list of internal health check results, typically including `healthy`, `message`, `error`, `details`, `duration`, or timestamps depending on the check/version.

This endpoint requires authentication. A successful HTTP response may still contain one or more checks with `healthy: false`; monitoring must parse the JSON body and evaluate each check per policy. Do not treat HTTP `200` as meaning all checks passed.

Example authenticated query (retrieve credentials from a secret store, do not hardcode):

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_METRICS_USER:$NEXUS_METRICS_PASSWORD" \
  --max-time 10 \
  https://nexus.example.com/service/rest/v1/status/check
~~~

On current versions/configurations, the required permission may be admin or a metrics/status privilege specified by Sonatype. Grant least privilege according to the instance's own API reference; do not use an admin account in routine monitoring if a metrics reader role can be used.

## 4. Status Checks Do Not Replace Infrastructure Health Monitoring

Status endpoints report the state Nexus can observe internally. According to Sonatype documentation, status checks are not hardware checks and do not verify the full state of external databases, filesystem/disk access, or every external dependency. Those components require separate monitoring.

Therefore, also monitor:

| Component | Metrics/checks needed | Why |
| --- | --- | --- |
| Host/VM/container | CPU, memory, process, restarts, file descriptors | Detect resource exhaustion and crash loops |
| Filesystem/blob store | Free bytes/inodes, I/O latency, quota, object storage errors | Full disk or slow storage can cause upload/download failures |
| Database | Connections, latency, availability, pool saturation | Internal status does not replace independent DB monitoring |
| Network/DNS | DNS resolution, TCP/TLS connect, packet loss | Consumers may be unable to reach Nexus |
| Reverse proxy/load balancer | 4xx/5xx, upstream latency, connection resets | Public endpoint may fail even when direct Nexus is healthy |
| Upstream repositories | Proxy connections/errors, response time | Proxy repositories may fail to fetch new dependencies |
| Backup/restore | Job result, age of last successful backup, restore test | Availability does not equal recoverability |

## 5. Checking Connectors and Metrics Endpoints

Nexus provides metrics endpoints for deeper monitoring. Starting in Nexus Repository 3.81.0, metrics endpoints use the `/service/rest/metrics/` prefix; prior to 3.81.0, the historical prefix was `/service/metrics/`.

| Purpose | Nexus 3.81.0 and later | Before 3.81.0 |
| --- | --- | --- |
| JSON metric data | `/service/rest/metrics/data` | `/service/metrics/data` |
| HTTP connector ping | `/service/rest/metrics/ping` | `/service/metrics/ping` |
| Thread dump | `/service/rest/metrics/threads` | `/service/metrics/threads` |
| Prometheus exposition | `/service/rest/metrics/prometheus` | `/service/metrics/prometheus` |

Metrics endpoints require authentication and the appropriate metrics privilege, typically documented by Sonatype as `nx-metrics-all` on Prometheus/API docs or the corresponding metrics permission per version. Verify privileges on the instance; do not expose metrics endpoints publicly.

**Thread dumps** may contain sensitive information about requests, threads, and application state. Collect only during investigations, restrict permissions, protect files, and do not scrape periodically.

## 6. Prometheus Integration

In Nexus 3.81.0 and later, the new Prometheus scrape path is `/service/rest/metrics/prometheus`; earlier versions use `/service/metrics/prometheus`.

Basic configuration example:

~~~yaml
scrape_configs:
  - job_name: nexus
    scheme: https
    metrics_path: /service/rest/metrics/prometheus
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - nexus.example.com
    basic_auth:
      username: prometheus-reader
      password_file: /etc/prometheus/secrets/nexus-password
~~~

This is an example configuration; verify syntax for your Prometheus version and Prometheus CA trust. If Prometheus sits across a different network boundary, ensure the metrics endpoint is accessible only from the monitoring network.

### 6.1. Symptom-based alerting

Design alerts tied to consumer impact:

- Repeated read status failures exceeding threshold → Nexus cannot serve downloads.
- Writable status failure outside a maintenance window → release/publish is disrupted.
- Prolonged unhealthy internal status check → inspect check name/message and corresponding runbook.
- Metrics scrape fails while read probe stays healthy → check auth/privilege/network/metrics endpoint.
- Low storage free space or quota nearly full → warn before uploads fail.
- Rising upstream proxy errors → new dependencies may fail to resolve.
- Latency/error rate rising by repository format → investigate route/format/storage.

Do not alert on a single probe timeout. Use thresholds, consecutive failures, duration, and maintenance windows to reduce false positives.

## 7. Liveness, Readiness, and Kubernetes Probes

When Nexus runs in Kubernetes or container platforms, do not use the same probe for every behavior:

| Probe | Objective | Considerations |
| --- | --- | --- |
| Startup probe | Allow Nexus sufficient time to start | Nexus may need time to recover indexes/database/storage |
| Liveness probe | Detect unresponsive process/HTTP connector | Do not restart solely because a dependency check temporarily fails |
| Readiness probe | Stop sending read traffic to an instance not yet read-ready | Can use the read status endpoint |
| Write readiness | Inform publisher routing decisions | Does not necessarily need to mark the pod unready for all read traffic |

Illustrative Kubernetes example:

~~~yaml
startupProbe:
  httpGet:
    path: /service/rest/v1/status
    port: 8081
  periodSeconds: 10
  failureThreshold: 60

readinessProbe:
  httpGet:
    path: /service/rest/v1/status
    port: 8081
  periodSeconds: 10
  timeoutSeconds: 5
  failureThreshold: 3

livenessProbe:
  tcpSocket:
    port: 8081
  periodSeconds: 20
  timeoutSeconds: 5
  failureThreshold: 3
~~~

This is only an illustrative configuration; adjust port/context path, startup duration, and deployment mode. TCP liveness only proves the port accepts connections, not that Nexus can process requests. Conversely, using a heavy status check or database-dependent check as liveness can trigger a restart loop when a dependency slows down.

### 7.1. Do not mechanically put write checks into general readiness

If an instance is read-only during maintenance, read consumers can still download artifacts. If general readiness uses `/status/writable`, the load balancer may remove the instance from all read traffic even though reads are working.

Choose semantics by workload:
- Read-serving pool: readiness based on read status.
- Publisher routing: check writable status separately or use maintenance state.
- Liveness: check that the process/connector responds without depending on every backend.

## 8. Synthetic Transactions: Testing with Real Package Clients

Status endpoints do not test individual repositories. A synthetic test should use a test package and a read-only identity to verify the consumer path.

Maven example:

~~~bash
mvn -B -U dependency:get \
  -Dartifact=org.example:health-probe-lib:1.0.0 \
  -DremoteRepositories=nexus::default::https://nexus.example.com/repository/maven-public/
~~~

npm example:

~~~bash
npm view @example/health-probe version \
  --registry=https://nexus.example.com/repository/npm-all/
~~~

Raw example:

~~~bash
curl --fail --silent --show-error --max-time 10 \
  https://nexus.example.com/repository/health-probes/nexus-probe.txt
~~~

Use only a small package/artifact owned by the organization. Pin the version/path and digest; synthetic requests should not publish, delete, or modify artifacts.

## 9. Monitoring Individual Repositories and Upstreams

Green instance status does not guarantee every repository can serve requests:

- Hosted repositories may have permission errors, blob store errors, or missing assets.
- Proxy repositories may fail upstream even though the Nexus read endpoint is normal.
- Group repositories may have missing members or wrong member order.
- A format may have its own connector, token challenge, or metadata endpoint.
- Clients may hit TLS/auth/path issues at the reverse proxy even though the local status endpoint returns `200`.

Design monitors around critical repositories:

| Repository role | Synthetic check |
| --- | --- |
| Maven group | Resolve a pinned dependency |
| npm group | Read metadata and a small tarball |
| Docker registry/group | `/v2/` challenge and pull an image by digest |
| NuGet group | Restore a test package |
| PyPI group | Fetch metadata/download a test wheel |
| Raw releases | Download a versioned file and verify hash |

For proxies, you can add an upstream check using a selected package/version. Do not continuously force cache misses that generate heavy traffic; choose a moderate probe interval and monitor request overhead.

## 10. Protecting Status and Metrics Endpoints

Some read/writable status endpoints are designed to serve probes without authentication. That does not mean every status and metrics API can be broadly exposed.

Controls:
1. Open only the necessary status endpoints to load balancers/orchestrators and the monitoring network.
2. Require authentication for status check/metrics endpoints per version documentation.
3. Create a least-privilege metrics reader identity/role; do not use the default `nx-admin`.
4. Block public access to the thread dump endpoint and collect only via incident procedure.
5. Do not log passwords, Basic Authorization headers, or tokens.
6. Use HTTPS and verify certificates between the monitoring system and Nexus.
7. Limit scrape rate/concurrency and protect credentials in a secret store.

Status check messages/details can disclose configuration information or internal errors. Restrict read access and protect monitoring dashboards/logs at the same sensitivity level.

## 11. Distinguishing Nexus Status from Repository Health Check

Do not confuse **System Status Checks** with **Repository Health Check (RHC)**:

| Feature | Purpose |
| --- | --- |
| System status endpoints | Inspect instance and internal health checks |
| Prometheus metrics | Observe instance operational/resource metrics |
| Repository Health Check | Analyze components in proxy repositories for vulnerabilities and license warnings per product capabilities |

RHC is an open-source component risk analysis feature, not a liveness/readiness endpoint. RHC results help assess dependency risk but do not replace Nexus availability monitoring.

## 12. Troubleshooting and Runbooks

| Symptom | Possibility | Investigation steps |
| --- | --- | --- |
| `/status` returns 503 | Nexus is not read-ready or is starting/recovering | Check status checks, server log, database/storage/network |
| `/status` 200 but downloads fail | Repository, auth, proxy, or consumer path error | Format-specific synthetic test and check reverse proxy |
| `/status` 200 but `/writable` 503 | Read-only/frozen state or write path not ready | Check maintenance/freeze state, storage, and publisher errors |
| `/status/check` HTTP 200 but `healthy=false` | One or more internal checks unhealthy | Parse each check; inspect message/error and match runbook |
| Prometheus scrape 401/403 | Missing credentials or metrics privilege | Check reader role and endpoint version |
| Prometheus scrape 404 | Using old/new metrics path mismatched with version | Check whether Nexus is before or after 3.81.0 |
| Prometheus scrape timeout | Nexus/metrics endpoint overloaded or slow network/proxy | Check scrape interval, timeout, and instance metrics |
| Metrics ping alive but repository unavailable | Ping only checks the HTTP connector | Use read status and synthetic consumer tests |
| Kubernetes restart loop | Liveness probe too aggressive or using heavy dependency check | Separate startup/liveness/readiness and raise thresholds appropriately |
| Status green but disk full | Status checks are not comprehensive hardware/storage monitors | Monitor filesystem/blob store quota and I/O separately |

### 12.1. Investigation sequence

1. Determine scope: whole instance, read-only, write-only, a single repository, a single format, or a single network zone.
2. Query `/status` and `/status/writable` from both the internal network and the consumer network where applicable.
3. Read `/status/check` with an authorized identity; inspect each `healthy` entry and message.
4. Check metrics scrapes and host/storage/database/reverse proxy dashboards.
5. Run synthetic requests using the exact package manager and published endpoint.
6. Correlate Nexus logs, reverse proxy logs, and upstream errors by timestamp/correlation.
7. Check maintenance/frozen state before restarting or changing routing.
8. After remediation, verify read, write, and consumer transactions separately.

Do not restart Nexus solely because an internal check fails before identifying the cause; restarting can prolong an outage or destroy investigation evidence.

## 13. Hands-On Exercise: Building a Probe Suite for Nexus

**Scenario:** A Nexus instance provides Maven group and npm group repositories. Monitoring currently checks only port 8081, so the dashboard stays green even when Maven consumers cannot download dependencies.

### Task A — status probes
1. Query `/service/rest/v1/status` and record HTTP status/latency.
2. Query `/service/rest/v1/status/writable` and record the result separately.
3. Query `/service/rest/v1/status/check` using a metrics reader identity.
4. Parse the JSON and record each check name, `healthy`, message, and duration.
5. Simulate a read-only state in the lab and observe the difference between read and writable.

### Task B — metrics
1. Identify the Nexus version.
2. Choose the correct Prometheus path: before 3.81.0 use `/service/metrics/prometheus`; 3.81.0+ use `/service/rest/metrics/prometheus`.
3. Create a metrics reader with least privilege.
4. Configure scraping with TLS, authentication, interval, and timeout.
5. Confirm the target is UP and the dashboard receives metrics.

### Task C — synthetic consumer checks
1. Create a small pinned Maven package in hosted and expose it through the group.
2. Create a similar npm probe package/version.
3. Attempt to resolve metadata and download artifacts using the exact CLIs.
4. Compute hash/download verification for the probe artifacts.
5. Simulate group membership, token, proxy upstream, and TLS failures in the lab.

### Task D — alerts and runbook
1. Create separate alerts for read status, writable status, internal check failure, and metrics scrape failure.
2. Add a maintenance window to avoid paging during intentional read-only periods.
3. Monitor storage/database/reverse proxy with separate monitors.
4. Write a runbook classifying liveness, readiness, writable, and synthetic failures.
5. Verify notifications contain enough information to act without leaking secrets.

### Acceptance Record

| Field | Data to record |
| --- | --- |
| Nexus version/edition | Actual version |
| Base URL | Host/context path and network zone |
| Read probe | Endpoint, interval, timeout, status |
| Write probe | Endpoint, maintenance handling, status |
| Status checks | Auth identity, privilege, unhealthy check list |
| Metrics | Version-appropriate path, scrape result |
| Synthetic checks | Format, repository, package/version, digest |
| Infra monitoring | Host, disk/blob store, DB, proxy, DNS |
| Alerts | Threshold, duration, suppression/maintenance |
| Security | Credential scope, TLS, log redaction |
| Runbook | Owner, escalation, and recovery steps |

### Self-Assessment Questions
1. How does liveness differ from read readiness?
2. Why can read status be 200 while writable status is 503?
3. Why must `/status/check` parse JSON rather than just checking the HTTP code?
4. Which endpoints require no authentication and which require credentials?
5. Why do status checks not replace filesystem/database monitoring?
6. How did the Prometheus metrics path change starting in Nexus 3.81.0?
7. Why should thread dumps not be scraped periodically?
8. How does a readiness probe differ from write readiness?
9. Why does a TCP port check not prove Maven/npm downloads work?
10. How should synthetic checks pin versions/digests and limit frequency?
11. How do System Status Checks differ from Repository Health Check?
12. When status is green but consumers fail, where should the investigation start?

## 14. Key Takeaways

- Separate **liveness**, **read readiness**, **write readiness**, **internal status checks**, and **end-to-end consumer availability**.
- `/service/rest/v1/status` checks read readiness; `/status/writable` checks read/write readiness; `200` is ready and `503` is not ready per these endpoints.
- `/service/rest/v1/status/check` returns individual check results and requires authentication; HTTP success does not mean every check is healthy.
- Status checks are not hardware checks and do not replace monitoring databases, filesystems, blob stores, DNS, reverse proxies, or upstreams.
- Nexus 3.81.0+ uses `/service/rest/metrics/prometheus`; earlier versions use `/service/metrics/prometheus`. Metrics endpoints require appropriate privileges/auth.
- Use read readiness for read traffic, writable status for publisher routing, and lightweight liveness probes to avoid restart loops.
- Add synthetic Maven/npm/Docker/NuGet requests using the real clients; pin artifacts and limit frequency.
- Protect metrics/status details, thread dumps, and credentials; configure alerts with thresholds, maintenance windows, and runbooks.

## References

- [Sonatype — Status API](https://help.sonatype.com/en/status-api.html)
- [Sonatype — Prometheus](https://help.sonatype.com/en/prometheus.html)
- [Sonatype — Service Metrics Data API](https://help.sonatype.com/en/service-metrics-data-api.html)
- [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html)
- [Sonatype — Repository Health Check](https://help.sonatype.com/en/repository-health-check.html)
- [Sonatype — Validating Your HA Deployment](https://help.sonatype.com/en/validating-your-ha-deployment.html)
