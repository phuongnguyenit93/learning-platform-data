# Reading Application, Access, and Audit Logs According to Support Capabilities

## Lesson Objectives

Nexus Repository is a central point in the build and release flow. When a developer cannot download a dependency, a pipeline gets a 403, a proxy repository returns a 502, a cleanup task accidentally deletes a component, or an account exhibits abnormal publish permissions, the operations team needs to know **what request occurred, who performed it, how Nexus handled it, and what changes were recorded**.

Nexus produces multiple log types for different purposes. The application log explains internal application activity; the request log records incoming HTTP requests; the outbound request log tracks connections Nexus makes to upstream; task logs isolate the output of each task; and the audit log records configuration, security, and repository content changes. Reading the right log and correlating them by timestamp, node, user, endpoint, and request context helps isolate incidents without enabling system-wide DEBUG.

This lesson belongs to the **System Observability** chapter in the Sonatype Nexus Repository operations module for managing and distributing artifacts in build/release. After this lesson, you can:

- Distinguish between application logs, request logs, outbound-request.log, task logs, and audit logs.
- Locate logs in the data directory and understand rotation, compression, and retention mechanisms.
- Read the request log to trace client IP, user, endpoint, status, bytes, and latency.
- Read nexus.log to find startup, warning, exception, repository, and storage failures.
- Use outbound-request.log to investigate proxy/upstream, redirects, timeouts, and responses.
- Find task execution logs and audit events by timestamp.
- Understand the audit capability, JSON line format, event domains, and limitations of audit logging.
- Configure loggers safely, use INFO/WARN/DEBUG appropriately, and avoid missing audit events.
- Locate logs in HA/Kubernetes where each node maintains its own logs.
- Differentiate Self-Hosted from the Log Management API of Nexus Repository Cloud.
- Protect logs from exposing tokens, passwords, personal information, and sensitive data.
- Build investigation workflows for 401/403/5xx, cleanup, repository changes, and suspected security incidents.

> **Scope:** Nexus Repository 3.x Self-Hosted/HA and some differences with Nexus Repository Cloud. Log paths, request-log implementation, retention, UI, REST API, and permissions depend on version/edition/deployment. Current Sonatype documentation describes logs in the data directory; with HA, Log Viewer is unavailable in the UI and logs must be collected separately from each node. Do not assume the logging configuration of one Nexus version applies intact to every version.

## 1. Why Are Multiple Log Types Needed?

Each log type answers a different question:

| Log | Main question | Usage example |
|---|---|---|
| **nexus.log** | How is the application operating? | Startup, shutdown, exceptions, database/blob store errors |
| **request.log** | Which client called which endpoint and what result did it receive? | Maven GET 403, slow npm download, client IP/user |
| **outbound-request.log** | How does Nexus call remote/upstream? | Proxy 407/502, redirect, timeout, remote latency |
| **audit.log** | Who or what process changed Nexus state? | User/role/repository/policy changes, component add/delete |
| **tasks/*.log** | What did a specific task do? | Cleanup, compact blob store, maintenance |
| **jvm.log** | What do JVM stdout/stderr or thread dumps show? | JVM startup output, dumps when investigating deadlocks/performance |

No single log provides the entire answer on its own. For example, request.log shows that a request returned 403, but it does not necessarily explain which privilege is missing. The audit log may show that a role was just changed, while nexus.log/authorization diagnostics help explain the runtime error. You need to correlate by timestamp, username, IP, URI, node ID, and task execution.

## 2. Log Locations and Access Methods

### 2.1. Data directory

According to Sonatype, Nexus Repository log files are located in the directory:

~~~text
$data-dir/log/
~~~

The data directory can be changed during installation, container execution, or Kubernetes deployment. Do not hardcode the default path into runbooks if the instance has mounted a different volume.

Example of a typical layout:

~~~text
nexus-data/
  log/
    nexus.log
    nexus-2026-11-29.log.gz
    request.log
    request-2026-11-29.log.gz
    outbound-request.log
    outbound-request-2026-11-29.log.gz
    jvm.log
    audit/
      audit.log
      audit-2026-11-29.log.gz
    tasks/
      repository-maven.cleanup-20261129120000.log
      blobstore.compact-20261129130000.log
~~~

Archive names are illustrative; actual patterns and rotation depend on version/configuration. Check the actual log list in the instance instead of guessing exact filenames.

### 2.2. Log Viewer in the UI

For deployments that support the UI Log Viewer:

1. Log in with an administrator account that has permission to view logs; current Sonatype documentation states the `nx-all` privilege.
2. Open **Settings → Logs**.
3. Select the log to view.
4. Select the refresh interval and content size.
5. Optionally add a marker to mark the starting point of an investigation.
6. Download the log when external analysis outside the UI is needed.

Log Viewer supports quickly reading active and historical logs without accessing the filesystem. However, in an HA environment, Log Viewer is unavailable in the UI; logs reside separately on each node. In that case, logs must be retrieved from each node/persistent volume or a centralized system. (Sonatype: https://help.sonatype.com/en/logging.html)

### 2.3. Filesystem access and permissions

- Use an operations account granted read permissions on the log/data volume.
- Do not grant broad log write/delete permissions to developers.
- Do not run editors or manual cleanup on log files currently being written to by Nexus.
- Do not delete archives to free disk space without verifying retention/legal hold.
- In containers/Kubernetes, retrieve logs from the right pod/node or persistent volume.
- Do not print the entire environment as it may expose secrets.

## 3. Application Log: nexus.log

### 3.1. Role

nexus.log is the primary application log. According to Sonatype documentation, it records startup/shutdown, application activity, warnings, errors, and debug details. The log is typically rotated and compressed daily.

Use nexus.log to find:

- Abnormal Nexus startup or shutdown.
- Database connection, migration, or query errors.
- Blob Store, filesystem/object storage errors.
- Repository configuration/load errors.
- Exceptions in requests or background processes.
- Task progress or messages not written to a task-specific log.
- Memory/worker/thread symptoms logged by the application.

### 3.2. Reading logs by timestamp and context

Hypothetical log example:

~~~text
2026-11-30 09:15:12,411+0700 INFO  [qtp123456-78] *SYSTEM org.sonatype.nexus... - Started repository service
2026-11-30 09:16:03,028+0700 WARN  [qtp123456-91] *UNKNOWN org.sonatype.nexus... - Remote request returned 503
2026-11-30 09:16:03,031+0700 ERROR [qtp123456-91] *UNKNOWN org.sonatype.nexus... - Failed to fetch component metadata
~~~

Do not assume every log line has the same format. During an investigation, record the timestamp with timezone, thread/context, logger/class, and exception cause. Stack traces usually have the root cause in the final lines; reading only the first line can miss the underlying error.

### 3.3. Distinguishing WARN and ERROR

- **WARN:** an abnormal situation, but the application continues operating. Evaluate frequency and impact.
- **ERROR:** an operation or function encountered an error; does not necessarily mean the entire server stopped.
- **INFO:** normal operational events.
- **DEBUG/TRACE:** deep diagnostic details; can be very voluminous and impact performance/storage.

A single ERROR does not prove a system-wide outage. Cross-check request status, repository availability, task state, cluster nodes, and duration.

## 4. Request Log: Tracing Inbound HTTP Access

### 4.1. What does request.log record?

request.log records HTTP requests entering Nexus. Current Sonatype documentation describes typical fields including timestamp, client IP, authenticated user ID if identified, User-Agent, HTTP status code, bytes sent, and total response time. Request logging helps answer which client downloaded an artifact, which endpoint was accessed, which requests returned 401/403/404/5xx, and how long the response took. (Sonatype: https://help.sonatype.com/en/logging.html)

### 4.2. Request reading examples

~~~text
192.0.2.21 - build-agent [30/Nov/2026:09:30:01 +0700] "GET /repository/maven-public/com/acme/lib/1.2/lib-1.2.jar HTTP/1.1" 200 184221 143
192.0.2.35 - release-bot [30/Nov/2026:09:31:42 +0700] "PUT /repository/maven-releases/com/acme/app/2.7/app-2.7.jar HTTP/1.1" 403 721 12
192.0.2.40 - developer [30/Nov/2026:09:33:07 +0700] "GET /repository/npm-public/@acme/ui HTTP/1.1" 404 391 18
~~~

Illustrative hypothetical lines:

- GET 200: the request succeeded at the HTTP layer; verify content if wrong data is suspected.
- PUT 403: the identity may have authenticated but lacks deploy permissions, or a policy blocked the request.
- GET 404: the package/path may not exist, the route/repository is wrong, or Nexus is hiding the resource; check the context.

### 4.3. Reading latency and bytes

Increased response time can be caused by Nexus processing, Blob Store, database, upstream proxy, or network. Correlate request.log with outbound-request.log to distinguish:

- Inbound request 5 seconds, outbound request also 4.8 seconds: likely waiting on upstream/proxy.
- Inbound request 5 seconds with no outbound request: possibly storage/database/metadata, cache, or queue.
- Fast inbound 403: usually check authentication/authorization/policy before increasing timeouts.
- Response bytes equal to 0: the request may have failed/returned no content or the endpoint does not return a body; do not conclude from bytes alone.

### 4.4. Client IP behind a reverse proxy

When Nexus sits behind a reverse proxy/load balancer, the client IP recorded by request.log may be the proxy hop if header forwarding is not configured/recognized properly. Do not treat that IP as the original user without verification.

Sonatype provides guidance on inspecting inbound headers via request.log. Starting in Nexus 3.84+, the request log pattern is controlled by the Jetty request-log configuration instead of the old Logback Access pattern. If you need to add headers, identify the version and the right configuration file before editing, then restart if required by the documentation. Never log Authorization, Cookie, or tokens just to identify clients. (https://support.sonatype.com/hc/en-us/articles/115009807628-Inspecting-Inbound-Request-Headers-in-Nexus-Repository-3)

## 5. Outbound Request Log: Nexus Calling Upstream

### 5.1. When is outbound-request.log needed?

A Nexus proxy repository makes requests to a remote repository when fetching artifacts/metadata or refreshing cache. outbound-request.log helps identify which URL Nexus called, with what method, at what time, and with what result.

According to Sonatype, outbound-request.log is rotated daily, archives are compressed, and it is retained for 90 days by default. It records timestamp, authenticated user ID, method, URL, status, bytes sent/received, and response time. (https://help.sonatype.com/en/logging.html)

### 5.2. Examples

~~~text
2026-11-30 09:40:01 GET https://repo.maven.apache.org/maven2/... 200 ...
2026-11-30 09:41:10 GET https://registry.npmjs.org/@acme%2fui 429 ...
2026-11-30 09:42:20 GET https://pypi.org/simple/sample/ 407 ...
~~~

Investigation indicators:

- **407:** outbound proxy requires authentication or credentials are wrong.
- **403:** proxy or upstream denied access by policy/identity.
- **429:** rate limit from upstream or proxy.
- **5xx:** upstream/gateway/proxy error.
- **3xx:** redirect; identify the next destination host.
- **Timeout/SSL exception:** check DNS, egress route, proxy CONNECT, CA trust, and latency.

The absence of an outbound request is not necessarily an error: the artifact may have been served from cache/hosted, the request was denied before reaching remote, or the endpoint does not need upstream.

### 5.3. Correlating inbound with outbound

1. Extract timestamp, URI, user, IP, and status from request.log.
2. Search the same time window in outbound-request.log.
3. Compare upstream URL, status, and response time.
4. Cross-check enterprise proxy/firewall access logs.
5. Check nexus.log for stack traces or repository state.
6. If configuration changes are involved, inspect audit.log.

Normalize to the same timezone during analysis. Clock skew between Nexus nodes, proxies, and CI runners can shift the timeline; synchronize NTP across all components.

## 6. Task Logs: Tracking Maintenance and Background Jobs

### 6.1. Where are task logs located?

Task logs are located in:

~~~text
$data-dir/log/tasks/
~~~

Each task execution has its own log, typically named with the task type/internal name and start timestamp. For example:

~~~text
repository-maven.purge-unused-snapshots-20261130120000.log
blobstore.compact-20261130130000.log
repository.cleanup-20261130140000.log
~~~

Sonatype documentation states that task output is written to a dedicated log and nexus.log; some tasks only write to nexus.log. Task logs are configured by default to be deleted after 30 days according to the Tasks page, whereas application/request/audit logs typically have different retention/archival settings. Verify in practice and do not assume all log types are kept for 90 days. (https://help.sonatype.com/en/tasks.html)

### 6.2. Investigating failed tasks

When a cleanup/compact task fails:

- Identify the task name, repository/blob store, node, and execution start time.
- Read the specific task log.
- Correlate with nexus.log around the same timestamp.
- Check task schedule, overlap, and cancellation.
- Check database/blob storage capacity and permissions.
- Verify whether the task partially completed or rolled back.
- Do not re-run repeatedly before understanding the state of the previous run.

For long-running tasks, Nexus may periodically write progress to nexus.log. The task log contains task-specific details; the main log may record overall status.

### 6.3. Task scheduling and auditing

Audit events can record task created/scheduled/started/finished/failed/canceled. Correlate audit events with task logs to see who created or modified a task schedule, when it ran, and its final outcome.

## 7. Audit Log: Who Changed What?

### 7.1. Audit capability

According to Sonatype, auditing is provided via the Audit capability; this capability is created and enabled by default in the documented configuration. When enabled, Nexus writes an audit item whenever a user or internal process modifies Nexus configuration or adds/deletes an asset/component. The log is located at:

~~~text
$data-dir/log/audit/audit.log
~~~

The audit log is rotated daily, and documentation describes retaining up to 90 days. Each line is an independent JSON message, convenient for line-by-line parsing and ingestion into a SIEM. (https://help.sonatype.com/en/auditing.html)

### 7.2. JSON event fields

An audit event may contain:

| Field | Meaning |
|---|---|
| timestamp | When the event occurred |
| nodeId | Node that generated the event, used for HA correlation |
| initiator | Initiating user/host or internal process |
| domain | Functional group generating the event |
| type | created, updated, deleted, purged, changed, or corresponding type |
| context/data | Additional information about the resource/action |

Fields may vary by event/domain/version; parsers must tolerate optional fields. Do not assume every event contains username, IP, repository name, or request URI.

### 7.3. Event groups to monitor

Some domains/events listed by Sonatype:

- **repository.asset / repository.component:** asset/component created, updated, deleted.
- **security.user / security.role / security.privilege:** identity, role, and permission changes.
- **security.user-role-mapping:** user/group role assignment changes.
- **security.realm / security.anonymous:** authentication realm or anonymous settings changed.
- **CleanupPolicy:** policy created, updated, deleted.
- **tasks:** scheduled, started, finished, failed, cancel-requested, canceled.
- **blobstore:** blob store created/updated/deleted/started/stopped.
- **httpclient / logging:** HTTP config or logging config changed.
- **security.sslcertificate:** CA/certificate added or removed.
- **replication / RoutingRule:** replication or routing settings changed.

The event catalog may expand across versions. Use the audit log as evidence of changes, but do not treat it as a complete access log for every GET/download. (https://help.sonatype.com/en/auditing.html)

### 7.4. Audit vs. request log

The audit log focuses on change/configuration events and certain security events. The request log records inbound HTTP requests. A successful Maven download may appear in request.log without creating a component-change audit event. A role update may appear in audit.log even if request.log does not specify the details of the change.

To investigate access, you need the request log. To investigate who changed permissions/repositories/policies, you need the audit log. Use both when a complete timeline is required.

## 8. Audit Logging Is at INFO Only: One Misconfiguration Can Lose Audit Data

This is a critical detail when adjusting loggers.

Sonatype documentation states that audit events are logged at the **INFO** level. If the ROOT logger or audit logger is set to WARN, ERROR, or OFF, audit events may not be written to audit.log. Setting ROOT to DEBUG is not a substitute for the audit pipeline; DEBUG only increases application logging and does not fix audit configuration. (https://help.sonatype.com/en/logging.html; https://help.sonatype.com/en/logging-configuration.html)

Safe practices:

- Keep the audit logger at INFO per supported configuration.
- Do not set ROOT to WARN/ERROR if doing so drops audit events.
- Before changing logging, identify the specific logger instead of modifying ROOT.
- After changes, trigger a test event in staging and verify an audit line is written.
- Alert if the audit file does not grow while permission/configuration changes are occurring.
- Monitor capacity and retention so audit logs do not fill the volume.

If you suspect audit events were lost due to logger config, check the logging UI, overrides file/HA database config, and change history. Adjust configuration only after confirming the deployment model and version.

## 9. Configuring Log Levels and Logback

### 9.1. Log levels

| Level | Detail level | When to use |
|---|---|---|
| TRACE | Highest | Following nearly every execution step for a very short duration |
| DEBUG | Very detailed | Investigating a specific package/class/request |
| INFO | Normal | Operational activity and configured auditing |
| WARN | Warning | Abnormal condition, but service continues |
| ERROR | Error | Function/operation encountered a failure |

Nexus uses Logback. Sonatype documentation describes:

- Default configuration file: installation directory, typically `$install-dir/etc/logback/logback.xml`.
- Override file: `$data-dir/etc/logback/logback-overrides.xml`, modifies loggers and persists across restarts/upgrades.
- HA deployments may store logger overrides in the `logging_overrides` database table for cluster-wide consistency.

Location and persistence depend on deployment/version. Do not edit the default `logback.xml` if only a supported override is needed. (https://help.sonatype.com/en/logging.html)

### 9.2. Adjusting loggers in the UI

In deployments with the Logging UI:

1. Open **Settings → Logging**.
2. Search for the logger by the package/class to diagnose.
3. Record the current level.
4. Select DEBUG/TRACE only for the specific logger if genuinely needed.
5. Monitor disk space and performance.
6. Once sufficient evidence is collected, revert the logger to its original level.
7. Use **Reset to Default Levels** only when you understand which configurations reset affects; manual override files might not be removed by a UI reset operation.

Do not set `ROOT=DEBUG` across all of production just to find a single request error. Sonatype warns that verbose loggers can generate huge logs and impact performance; only raise levels during diagnosis, then revert to defaults. (https://help.sonatype.com/en/logging.html)

### 9.3. Custom loggers and persistence

Before adding a new logger:

- Know the exact logger package.
- State the symptom being diagnosed.
- Define the duration.
- Estimate log volume.
- Identify where logs will be collected.
- Assign someone responsible for disabling/rolling back.
- Verify whether changes persist after upgrades and HA restarts.

Do not copy Logback files from another version as classes/appenders may have changed.

## 10. Request Log Patterns and Header Visibility

### 10.1. When headers need to be added

request.log records a useful set of fields by default. Sometimes you need to determine whether a reverse proxy is forwarding `Host`, `User-Agent`, or `X-Forwarded-For` properly. The request-log pattern can be adjusted per Sonatype guidance, though configuration varies by version.

### 10.2. Differences in Nexus 3.84+

Sonatype Support updated on 2026-01-29: request logging previously used a Logback Access pattern in the file:

~~~text
$install-dir/etc/logback/logback-access.xml
~~~

In newer Nexus versions, such as 3.84+, the request.log format is controlled by the Jetty request log config in:

~~~text
$install-dir/etc/jetty/jetty-requestlog.xml
~~~

Jetty patterns have their own tokens such as client address, Nexus user attribute, request URI, status, bytes, elapsed time, User-Agent, Host, and thread name. Do not apply an old Logback Access pattern to the new Jetty file or vice versa. After changes, restart per instructions and verify logs in staging. (https://support.sonatype.com/hc/en-us/articles/115009807628-Inspecting-Inbound-Request-Headers-in-Nexus-Repository-3)

### 10.3. Do not log sensitive secrets/headers

Do not add headers such as `Authorization`, `Cookie`, `proxy-authorization`, or custom tokens to the request log pattern. Headers may contain bearer/basic credentials or sessions. If you need to verify a reverse proxy, log only non-sensitive fields and use test data with secrets stripped.

## 11. HA, Kubernetes, and Log Aggregation

### 11.1. HA: each node has its own logs

In an HA deployment:

- Each node maintains its own log files.
- Log Viewer in the UI is unavailable per Sonatype documentation.
- Audit events can contain `nodeId` for correlation.
- Logging overrides can be stored in the database for cluster-wide consistency.
- Collect logs from every node before concluding the cluster did not record an event.

If a request enters node A while an internal task runs on node B, inspecting only one node can miss evidence. Use `nodeId`, timestamp, thread/context, and request correlation to piece them together.

### 11.2. Kubernetes

In Kubernetes, logs may reside on each pod's persistent volume mount; a common path mentioned by Sonatype Support is `/nexus-data/log`, though you should confirm the actual volume mount.

Procedure:

1. List pods/nodes and identify which pod received the request.
2. Inspect the log directory of each pod.
3. Collect `nexus.log`, `request.log`, `audit.log`, and task logs.
4. Record pod name, node, timestamp, and image/version.
5. Forward logs to a centralized system before a pod is replaced.
6. Monitor persistent volume capacity; logs can fill a dedicated volume even if Blob Store still has space.

Task logs do not necessarily have the same rotation as other application logs. Sonatype Support recommends measuring actual log size and sizing volumes based on growth rate, retention period, and buffer; do not rely on a single fixed number for every workload. (https://support.sonatype.com/hc/en-us/articles/33001487373715-How-to-resize-Persistent-Volumes-in-a-Nexus-Repository-HA-Kubernetes-Deployment)

### 11.3. Centralized logging

Shipping logs to SIEM/ELK/OpenSearch/Splunk or an organizational logging platform enables cross-node search, alerting on auth failures/5xx/task failures, retaining audit logs longer than local retention, correlating with CI/CD/reverse proxy/firewall/IdP, and protecting with RBAC/immutability.

The log shipping pipeline must handle multiline stack traces, compressed archives, JSON audit lines, and timezones. Do not parse every file with the same regex: audit is JSON lines, request log is an access pattern, and nexus.log has multiline stack traces.

### 11.4. S3 and cloud logging

Sonatype Logging documentation describes a custom log appender that pushes/rolls over logs to S3 as a Pro Feature. The Log Management API has a specific Nexus Repository Cloud/entitlement scope; do not assume this API is available for Self-Hosted. Verify license and version schema before designing around it. (https://help.sonatype.com/en/logging.html; https://help.sonatype.com/en/log-management-api.html)

## 12. Log Management API and Self-Hosted/Cloud Differences

Sonatype provides a Log Management API page with endpoints to query/download logs by hour, log type, and pagination. Current documentation states this API is for Nexus Repository Cloud and specified entitlements; endpoints use types `AUDIT` or `REQUESTS`, along with `nexus:logging:read`/`nx-logging-read` permissions.

Example endpoint per documentation:

~~~http
GET /service/rest/v1/logs/{type}/{year}/{month}/{day}/{hour}?page=1&size=50
~~~

Do not apply this example to every Self-Hosted Nexus instance. Self-Hosted typically reads files from the data directory/Log Viewer or integrates log shipping; Cloud has its own API/tenant storage. Check the API Reference and permissions for your exact tenant before automating. (Sonatype: https://help.sonatype.com/en/log-management-api.html)

## 13. Log Security, Privacy, and Retention

Logs are sensitive operational data. The request log may contain client IPs, usernames, URIs, User-Agents, and repository paths; the audit log may reveal who changed permissions, repositories, certificates, or assets; stack traces may inadvertently print URLs/parameters. Protect logs as a production data source.

### 13.1. Access permissions

- Only required platform/security/SRE personnel should read audit and request logs.
- The Log Viewer privilege can be very broad; restrict `nx-all` permissions.
- Use RBAC on the SIEM and audit query/export activities.
- Do not let developers download archives containing organization-wide logs unnecessarily.
- Encrypt logs at rest and in transit when shipping to external storage.
- Maintain a legal hold and export process for incidents.

### 13.2. Keep credentials out of logs

Do not log passwords, tokens, Authorization, Cookie, proxy credentials, signing keys, or secrets in query strings. Configure clients not to pass credentials via URLs. When sharing logs with support, redact usernames/emails, IPs, sensitive repository paths, headers/tokens/cookies, and internal hostnames if irrelevant.

Redaction must not strip timestamps/status/correlation fields needed for investigation.

### 13.3. Retention and capacity

Sonatype documentation describes application/request/audit logs as rotated/compressed daily and typically keeping 90 days of history in default configuration; task logs have separate retention, with the Tasks page stating 30 days. Verify logback overrides, deployment version, and actual retention.

Estimation formula:

~~~text
Estimated log volume =
  average daily log size
  x retained days
  x growth/burst factor
~~~

For example, with an average of 120 MB/day, 90 days retention, and a 1.5 buffer:

~~~text
120 MB x 90 x 1.5 = 16,200 MB
~~~

This is a rough estimate; peak workloads, DEBUG logging, and task output can make logs larger. Monitor filesystem/PV free space and alert before the volume fills up.

### 13.4. Retaining audit logs longer than local

If compliance requires retaining audit logs longer than default local retention:

1. Ship `audit.log` to a centralized system or approved archive.
2. Preserve raw JSON along with `timestamp`/`nodeId`.
3. Ensure the archive is immutable or has access auditing.
4. Configure retention/legal hold per policy.
5. Test retrieving a historical event.
6. Document the log archive source/version/tenant.

Do not increase local retention indefinitely if volume capacity is insufficient.

## 14. Scenario-Based Incident Investigation

### 14.1. Maven download returns 403

1. Locate the request in `request.log` by URI, user, IP, and time.
2. Identify whether the request is GET or PUT and the repository endpoint.
3. Check the user's roles/privileges and group membership.
4. Check `audit.log` for role/privilege/user changes near the failure time.
5. If the endpoint is a proxy, check `outbound-request.log` for upstream requests.
6. Check `nexus.log` for authorization/repository errors.
7. Retest with a consumer account after fixing permissions.

A 403 does not by itself prove missing read access; policies, routing, content selectors, or upstream restrictions can also be involved.

### 14.2. Proxy repository returns 502/504

1. Locate the inbound request in `request.log`.
2. Locate the outbound URL/status/latency in `outbound-request.log`.
3. Cross-check enterprise proxy access logs.
4. Check DNS, connect timeout, TLS/CA, and upstream health.
5. Check cache hit/miss to avoid testing a request that never went out to the network.
6. Check `nexus.log` and repository remote settings.
7. Retry with a reproducible test artifact/coordinate.

### 14.3. Repository deleted or configuration changed

1. Find audit events in the repository/blobstore/CleanupPolicy domain.
2. Read timestamp, `nodeId`, initiator, type, and data/context.
3. Identify the corresponding user/role mapping or service account.
4. Cross-check `request.log` for the action endpoint.
5. Check tasks logs if the change came from a scheduled task.
6. Check change tickets/CI runs.
7. If deleted by mistake, stop related tasks and follow the restore/recovery runbook.

### 14.4. Cleanup task runs but disk usage does not decrease

1. Read the task log to see whether components were soft-deleted.
2. Check the unused asset cleanup task if needed.
3. Check the compact blob store task per Blob Store.
4. Compare blob metrics with filesystem/object storage.
5. Check if the task failed/timed out/overlapped.
6. Do not conclude cleanup is not running just because disk bytes have not decreased immediately.

### 14.5. Suspected compromised account

1. Preserve `request.log` and `audit.log` across all nodes.
2. Search for login failure/success-related audit events available for your version.
3. Look for unusual requests: IP, User-Agent, endpoint, time of day, volume, and status.
4. Look for changes to users, roles, privileges, realms, anonymous settings, and SSL certificates.
5. Identify components/assets uploaded or deleted during the relevant window.
6. Coordinate credential revocation/rotation per the incident process.
7. Export evidence with checksums, timestamps, and chain of custody.
8. Do not alter original logs; analyze on controlled copies.

Audit events and request logs may not cover all authentication/GET events at the same level of detail. During an incident investigation, correlate with IdP, reverse proxy, firewall, CI logs, and endpoint protection.

## 15. Operational Alerts and Dashboards

A practical dashboard can include:

| Metric/Alert | Source | Signal to watch |
|---|---|---|
| HTTP 5xx rate | request.log/metrics | Nexus or upstream instability |
| 401/403 spike | request.log + audit/IdP | Credential or authorization issue |
| Request latency p95/p99 | request.log/metrics | Storage, DB, network, or upstream |
| Outbound 4xx/5xx/timeout | outbound-request.log | Proxy/upstream problems |
| Task failure | task logs + audit | Cleanup/compact/maintenance did not complete |
| Audit log stalled | audit.log | Audit capability/logger/volume issue |
| Nexus startup/restart | nexus.log | Crash loop, upgrade, or container restart |
| Log/PV disk usage | filesystem/PV metrics | Risk of volume filling up |
| Repository unavailable | health/status + request | Consumer impact |
| Blob Store growth | storage metrics | Capacity/retention pressure |

Do not alert on a single ERROR line without evaluating a baseline. Use rate, window, and severity. Alerting on missing audit log events should rely on synthetic change tests or periodic checks; repositories may legitimately have no changes during normal periods.

## 16. Hands-On Exercises

### Exercise 1 — Trace a Maven request

Perform a download from `maven-public` using a test user:

1. Record the URL, user, time, and client IP.
2. Locate the request in `request.log`.
3. Check status, bytes, and elapsed time.
4. Determine whether it was a cache hit or proxy outbound.
5. Locate `outbound-request.log` if present.
6. Write a one-line timeline for the request.

**Result:** identify client, endpoint, response, and presence/absence of remote fetch.

### Exercise 2 — Investigate 403 after role change

Create a test role, change privileges on staging, then try downloading with a consumer user. Find the `security.role`/`privilege`/`user-role-mapping` audit event, the 403 request log, and describe the cause. Restore the role after testing.

### Exercise 3 — Failed cleanup task

Run a cleanup task on a staging repository and simulate a controlled task failure. Read the task log, `nexus.log`, and audit events; distinguish whether the task was scheduled, started, failed, or canceled.

### Exercise 4 — Audit logger not writing events

In staging, verify the audit logger is at INFO. Try setting the ROOT level to WARN in a disposable environment and observe the effect; restore the configuration immediately. Write a checklist to prevent accidentally losing production audits.

### Exercise 5 — HA log correlation

Simulate requests to a load balancer and identify which node received each request. Collect request/audit logs from all nodes; correlate by timestamp, `nodeId`, and URI. Demonstrate that reading only one node can miss events.

### Exercise 6 — Log privacy

Create a test request with a dummy `Authorization` header. Verify that request logging does not record credentials. If pattern customization is needed to see `User-Agent`/`Host`, confirm sensitive headers are not logged and document a redaction policy.

### Exercise 7 — Capacity planning for log volume

Measure log size over a representative period; estimate 90 days plus buffer. Calculate required PV/disk, alert thresholds, and a plan to ship/archive logs outside Nexus.

## 17. Acceptance Checklist

- [ ] Identified data directory and log location for each node.
- [ ] Distinguished `nexus.log`, `request.log`, `outbound-request.log`, `audit.log`, task logs, and `jvm.log`.
- [ ] Log readers restricted by RBAC/need-to-know.
- [ ] Log Viewer works in supported deployments; HA has a per-node log collection procedure.
- [ ] Request log includes timestamp, client/user, URI, status, bytes, and latency as needed.
- [ ] Verified reverse proxy headers/client IP without guessing original IPs.
- [ ] Outbound requests correlated with proxy/upstream during investigations.
- [ ] Task logs retained long enough for maintenance/incident needs.
- [ ] Audit capability enabled and audit logger not set to WARN/ERROR/OFF.
- [ ] Audit JSON parser handles optional fields and `nodeId`.
- [ ] Periodic synthetic audit or change event verification in place.
- [ ] Logging levels raised only on specific loggers for a limited duration.
- [ ] Request log pattern matches version, especially Nexus 3.84+ differences.
- [ ] Authorization, Cookie, tokens, passwords, or secrets are not logged.
- [ ] HA/Kubernetes collects logs from every node/pod before replacement.
- [ ] Retention of application/audit/request/task logs verified separately.
- [ ] Log aggregation/SIEM, encryption, RBAC, and legal hold in place.
- [ ] Disk/PV usage has dashboards and alerts.
- [ ] Runbooks exist for 403, 5xx, proxy, task failure, cleanup, and account compromise.
- [ ] Evidence exports include timestamp, source, checksum, and chain of custody.
- [ ] Cloud Log Management API used only when entitlement/deployment supports it.

## Official References

1. [Sonatype — Logging](https://help.sonatype.com/en/logging.html): log files, data directory, Log Viewer, Logback, logger levels, HA, and S3 appender.
2. [Sonatype — Auditing](https://help.sonatype.com/en/auditing.html): Audit capability, audit.log, JSON attributes, and event types.
3. [Sonatype — Logging Configuration](https://help.sonatype.com/en/logging-configuration.html): audit level INFO, file/DB destination, and logger configuration.
4. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): task execution logs, location, and retention.
5. [Sonatype Support — Inspecting Inbound Request Headers](https://support.sonatype.com/hc/en-us/articles/115009807628-Inspecting-Inbound-Request-Headers-in-Nexus-Repository-3): request log pattern and Jetty differences in Nexus 3.84+.
6. [Sonatype — Log Management API](https://help.sonatype.com/en/log-management-api.html): Cloud log query/download, permissions, and pagination.
7. [Sonatype Support — Resize Persistent Volumes in Nexus Repository HA Kubernetes](https://support.sonatype.com/hc/en-us/articles/33001487373715-How-to-resize-Persistent-Volumes-in-a-Nexus-Repository-HA-Kubernetes-Deployment): log directory, per-pod PV, and log sizing.
