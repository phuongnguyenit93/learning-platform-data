# Timeouts, Authentication Errors, Network Errors, and Server Queues

Continuous inspection relies on multiple cooperating components: CI runners, scanners, analysis services, authentication systems, networks, processing queues, databases, and report storage. When any component fails, pipelines can slow down, fail, or receive no results. Misdiagnosis leads teams to mistake infrastructure failures for code quality issues, retry indefinitely, loosen quality gates unnecessarily, or bypass mandatory checks.

At least four incident categories must be distinguished:

- **Timeouts:** a step fails to finish within its time budget, whether due to connection, processing, queuing, or upload/download.
- **Authentication and authorization errors:** invalid, expired, under-scoped, or unauthorized credentials or identities.
- **Network errors:** disrupted DNS, routing, proxies, firewalls, TLS, or connections between runner and service.
- **Server queues:** requests reached the service yet await workers, exceed quotas, or are delayed by capacity/backpressure.

A single error message rarely pinpoints the cause. Trace requests from CI to the server, gathering timestamps, request IDs, analysis IDs, commit SHAs, job states, and logs at each layer. This lesson provides an ordered diagnostic workflow, guidance on reading error codes, timeout/retry handling, and keeping quality gates trustworthy when inspection services experience trouble.

## 1. Understanding the Processing Flow Before Diagnosing

A typical inspection flow includes:

~~~mermaid
flowchart LR
    A[Git event / PR] --> B[CI runner]
    B --> C[Checkout and build]
    C --> D[Scanner]
    D --> E[Network / proxy]
    E --> F[Authentication]
    F --> G[Analysis API]
    G --> H[Server queue]
    H --> I[Analysis workers]
    I --> J[Report storage]
    J --> K[Quality gate]
    K --> L[Commit / PR status]
~~~

Depending on the product, the scanner may upload sources or only reports; analysis may run on the runner or the server. Breaking the flow into stages remains helpful regardless.

### 1.1. Layers to Distinguish

| Layer | Responsibility | Failure signs |
|---|---|---|
| Git/CI trigger | Start job and select commit | Job does not run, wrong SHA |
| Runner/workspace | Check out, build, generate reports | Missing files, missing tools, runner out of resources |
| Scanner | Read source, build payload, call API | Scanner exceptions, configuration errors |
| Network | DNS, routing, proxy, TLS | Unresolved host, connection refused, handshake fail |
| Authentication | Verify token/identity | 401, invalid credential |
| Authorization | Check resource permissions | 403, missing scope |
| API/ingestion | Accept requests and reports | 4xx/5xx, rejected upload |
| Queue | Schedule analysis | Queue wait rising, 429, prolonged pending |
| Worker | Execute analysis | Execution timeout, worker crash |
| Storage/database | Persist reports and state | Persistence errors, slow queries |
| Gate/status publisher | Return result to PR | Status not updated or attached to wrong SHA |

### 1.2. Determining How Far the Request Traveled

An essential principle is finding the last point with proof of success:
- If DNS fails to resolve, the request never reached the API.
- If TLS handshake fails, the application server likely never received the request.
- If the server returns 401/403, network and endpoint worked well enough to deliver a response.
- If the server returns an analysis ID yet status stays pending, the request likely entered the queue.
- If the worker finishes yet PR status stays unchanged, the fault may lie in callback/status publishing.

This prevents investigating the wrong layer.

## 2. Starting an Incident with Correlatable Data

Before retrying or editing configurations, capture details of the failing run.

### 2.1. Minimum Evidence

- Repository/project key.
- Branch or PR ID.
- Commit SHA or merge SHA.
- CI provider, workflow, and run ID.
- Job name and runner identity.
- Start/end timestamps in UTC.
- Scanner and analyzer versions.
- Endpoint/region called, without recording credentials.
- Request ID, trace ID, or correlation ID.
- Analysis ID if issued.
- HTTP status and error code.
- Connect, upload, queue, and execution durations if available.
- Retry counts and outcomes of each attempt.
- Final quality gate status.

### 2.2. Keeping Logs Safe

Logs may contain tokens, Authorization headers, sensitive query parameters, source snippets, or internal data. Before sharing:
- Mask tokens, passwords, cookies, and private keys.
- Never paste full environment variable dumps.
- Never put secrets in tickets or chat.
- Keep request IDs, timestamps, and error codes intact.
- Share only relevant log excerpts.
- Follow organizational retention and access policies.

Never enable debug modes that could log credentials without verifying secret redaction first.

### 2.3. Recording a Timeline

A brief timeline reveals where latency occurred:

| Milestone | Timestamp | Evidence |
|---|---|---|
| CI job started | 09:00:00Z | Run ID |
| Scanner launched | 09:04:12Z | Scanner log |
| Request sent | 09:04:15Z | Request ID |
| API received request | 09:04:16Z | Server access log |
| Analysis queued | 09:04:18Z | Analysis ID |
| Worker started | 09:11:40Z | Queue/worker event |
| Analysis completed | 09:13:02Z | Analysis result |
| PR status updated | 09:13:10Z | Status event |

This example shows most time was spent in queue wait rather than scanner execution. Actual timelines must come from each system's logs.

## 3. Classifying Timeouts

A timeout is not a single error type. It simply indicates an operation did not finish within its allotted window.

### 3.1. Connect Timeout

Client could not establish a TCP connection to the endpoint within the limit:
- DNS resolves slowly or returns wrong IP.
- Route unreachable.
- Blocked by firewall/security group.
- Proxy unresponsive.
- Server not listening or overloaded at connection layer.

### 3.2. TLS Handshake Timeout

TCP connected, yet TLS negotiation failed to finish:
- Proxy TLS interception.
- Invalid certificate chain.
- Client/server protocol or cipher mismatch.
- Overloaded inspection gateway.
- System clock skew causing certificates to appear not yet valid or expired.

### 3.3. Read/Response Timeout

Client sent the request yet received no response within the limit:
- Server processing slowly.
- Request waiting in queue.
- Stalled worker.
- Slow database or storage.
- Response dropped in transit.
- Proxy closed connection before server replied.

### 3.4. Upload/Download Timeout

Large payloads or slow links can cause:
- Incomplete source/report uploads.
- Interrupted artifact downloads.
- Proxy body-size limits.
- Server receiving partial payload and rejecting it.
- Client timing out before receiving confirmation.

### 3.5. Overall Job Timeout

CI jobs enforce total duration caps. A job can be killed even when no individual request timed out. Distinguish:
- Scanner timeout.
- HTTP client timeout.
- Reverse proxy timeout.
- Server worker timeout.
- Overall CI job timeout.

Raising the job timeout will not cure a connect timeout caused by a firewall or queue saturation.

## 4. Reading Auth Errors: 401 and 403

HTTP statuses guide direction, yet require combining with response bodies and server logs.

### 4.1. HTTP 401 Unauthorized

Usually indicates the request lacked valid authentication:
- Missing or wrong token.
- Expired token.
- Revoked credential.
- Wrong issuer/audience for workload identity.
- Invalid signature or token format.
- Clock skew rendering token premature or expired.
- Scanner reading the wrong secret variable.

Inspect identity and credential provisioning. Do not retry the same token endlessly, as it will not self-heal.

### 4.2. HTTP 403 Forbidden

Usually indicates identity was recognized yet lacks permission for the action:
- Token missing scope.
- Service account lacks project/repository permissions.
- App installation not granted to the repository.
- Branch/project blocked by policy.
- Role cannot upload reports or publish statuses.
- Tenant/organization policy denied the operation.

403 usually requires fixing permissions or scopes, not swapping tokens blindly.

### 4.3. Distinguishing 401 and 403

| Code | First thing to check | Typical action |
|---|---|---|
| 401 | Credentials, expiry, issuer, audience, clock | Issue valid credential or fix identity |
| 403 | Scope, role, project access, policy | Grant least-privilege permissions or fix mapping |
| 404 | Endpoint/project key/resource ID | Verify URL, project, and resource-hiding permissions |
| 407 | Proxy authentication | Verify proxy credentials |
| 429 | Quota/rate limit/concurrency | Reduce load, honor Retry-After |
| 5xx | Upstream server/proxy | Check server health, bounded retries |

Proxies or gateways can rewrite HTTP status codes. Always inspect sanitized response headers/bodies and cross-check server logs when available.

## 5. Safely Inspecting Credentials and Identities

When hitting 401/403, verify in order:
1. Does CI supply the right secret variable to the job?
2. Was the secret renamed, rotated, or revoked recently?
3. Is the token unexpired with matching issuer/audience?
4. Is the service account assigned to the right project/repository?
5. Are scopes sufficient for the exact operation—e.g., uploading reports vs. publishing statuses?
6. Is the job running from a fork or branch deprived of secrets?
7. Is the runner using an old cached credential from workspace/cache?

### 5.1. Function-Scoped Tokens

Separate:
- Tokens running scanners/uploading reports.
- Tokens updating PR statuses.
- Policy administration tokens.
- Dashboard reading or export tokens.

Scanners rarely need quality profile or user administration rights. Least privilege limits blast radius if a token leaks.

### 5.2. Rotation and Revocation

When a token is exposed or suspected compromised:
- Revoke the credential via admin procedures.
- Issue a new token with least-privilege scopes.
- Update secret manager/CI secrets.
- Check which jobs still reference the old token.
- Review audit logs for anomalous actions.
- Never write new tokens to source code or logs.
- Verify pipelines with a controlled run.

### 5.3. Forks and Untrusted Pull Requests

Some CI systems withhold secrets from fork PRs. Scanners may fail for lack of credentials even though internal branch pipelines work normally.

Do not expose secrets to untrusted code just to turn scans green. Instead:
- Run builds/tests without secrets in untrusted jobs.
- Run credentialed analysis inside a trusted context.
- Require maintainer approval to trigger privileged workflows after review.
- Use read-only or narrowly scoped tokens where supported by the product.
- Surface clearly that analysis could not run yet.

## 6. Diagnosing DNS and Network Connectivity

Network failures require identifying hostnames, ports, and paths between runner and endpoint.

### 6.1. DNS

Symptoms:
- Name resolution failed.
- Host not found.
- Intermittent connections across differing resolvers.
- Runner resolving to an IP in the wrong region.

Check:
- Hostname in scanner configuration.
- Runner DNS resolver.
- Split-horizon DNS on private networks.
- DNS caches.
- Recent record or endpoint changes.
- Differences between local runners and hosted runners.

Reference command in an appropriate environment:

~~~bash
nslookup inspection.example.internal
~~~

Do not hardcode IPs to bypass DNS if endpoints sit behind load balancers or rotate IPs. Fix DNS or routing per approved architecture.

### 6.2. TCP and Ports

If DNS resolves yet connections fail:
- Check ports/services.
- Check outbound firewalls.
- Check routing/VPNs.
- Check proxy requirements.
- Check server listeners and load balancer health.

PowerShell example:

~~~powershell
Test-NetConnection inspection.example.internal -Port 443
~~~

This only proves TCP reachability at test time; it does not prove API, TLS, or access permissions work.

### 6.3. Connection Refused and Connection Reset

- **Connection refused:** destination or intermediary actively rejected connection; inspect listeners, ports, load balancers, and firewall reject rules.
- **Connection reset:** connection closed unexpectedly; inspect proxies, gateways, server restarts, idle timeouts, and network paths.

If only one runner fails, compare its network configuration and egress path with a healthy runner.

## 7. TLS, Certificates, and Proxies

### 7.1. Certificate Validation

Common failures:
- Expired certificate.
- Hostname does not match SAN.
- Missing intermediate certificate.
- Internal root CA not installed on runner.
- TLS inspection proxy using an untrusted CA.
- Certificate chain changed after rotation.

Never disable certificate validation or pass TLS-skip flags to force a pipeline green. That breaks endpoint verification and risks exposing sources/tokens.

Install the right CA via organizational procedures and verify hostnames/chains.

### 7.2. Proxies

Check:
- HTTP_PROXY/HTTPS_PROXY/NO_PROXY per approved configuration.
- Whether the proxy requires authentication.
- Whether internal endpoints are properly listed in NO_PROXY.
- Whether the proxy caps request body sizes or upload durations.
- Whether the proxy's idle timeout is shorter than the scanner's timeout.
- Whether the proxy returns 407 or 502/504.

Never print full proxy environment variables to logs, since proxy URLs can embed credentials. Log only sanitized hostnames/ports and configured/unconfigured flags.

### 7.3. Distinguishing Proxy Errors from Server Errors

If server access logs show no incoming request while the runner logs 502/504, the gateway/proxy may be the failure point. Use request IDs and timestamps to correlate:
- Runner logs.
- Proxy access/error logs.
- Load balancer logs.
- Server API logs.

## 8. HTTP 429 and Rate Limiting

429 Too Many Requests indicates the client or tenant exceeded request, concurrency, or quota limits.

Causes:
- Many PRs submitting analyses simultaneously.
- Pipelines retrying too aggressively.
- One job uploading reports multiple times.
- Per-minute/daily quotas exhausted.
- Tenant sharing capacity with other workloads.
- An integration polling status too frequently.

### 8.1. Actions to Take

- Honor Retry-After if supplied by the server.
- Reduce concurrency per quota.
- Use exponential backoff with jitter.
- Avoid parallel retries across multiple layers.
- Poll status at reasonable intervals.
- Check quota and usage dashboards.
- Distinguish limits by user, token, project, or tenant.

Never increase retry counts indefinitely. Retry storms overload queues and servers further.

## 9. HTTP 5xx and Server Errors

### 9.1. 500 Internal Server Error

May stem from API exceptions, database errors, configuration errors, or dependencies. Need request IDs and server logs to find stack traces.

### 9.2. 502 Bad Gateway

Gateway/proxy received an invalid response from upstream. Inspect upstream health, load balancers, service discovery, and gateway-to-server networking.

### 9.3. 503 Service Unavailable

Service may be in maintenance, overloaded, or temporarily rejecting requests. Check service status, capacity, and Retry-After.

### 9.4. 504 Gateway Timeout

Gateway waited too long on upstream. Determine whether upstream is:
- Waiting in queue.
- Running slow analyses.
- Waiting on database/storage.
- Deadlocked or starved of workers.

Raising gateway timeouts without understanding processing times holds connections longer and increases load.

### 9.5. Conditional Retries

Transient errors such as 429, 502, 503, or 504 may be retried per policy. For 400, 401, 403, or persistent configuration failures, fix the root cause instead of blindly retrying.

## 10. Server Queues and Backpressure

A request can be accepted by the server yet not immediately processed by a worker. This differs from a network timeout.

### 10.1. Common States

- **Accepted/Submitted:** API received the request.
- **Queued/Pending:** waiting for a worker.
- **Running:** worker analyzing.
- **Completed:** analysis finished.
- **Failed:** analysis failed.
- **Canceled/Expired:** cancelled or expired per policy.

Exact state names depend on the product. Use actual platform states.

### 10.2. Queue Wait and Execution Duration

Total analysis time breaks down as:

\[
T_{total} = T_{connect} + T_{upload} + T_{queue} + T_{execution} + T_{persist}
\]

Where:
- T_connect: establishing connection and authenticating.
- T_upload: sending payload.
- T_queue: waiting for a worker.
- T_execution: analyzer running.
- T_persist: storing report and updating state.

If T_queue climbs sharply while T_execution holds steady, the bottleneck likely lies in capacity or scheduling.

### 10.3. Signs of Queue Saturation

- Many analyses stuck in pending.
- Queue depth climbing continuously.
- P95 queue wait rising.
- Worker utilization near maximum.
- New requests hitting 429 or 503.
- Old analyses finish while new ones go unpicked.
- Multiple tenants impacted together.

### 10.4. Possible Causes

- Workers starved of CPU/memory.
- Concurrent jobs exceed capacity.
- Large analyses monopolizing workers for long durations.
- Slow database or object storage.
- Workers crashing/restarting.
- Queue broker issues.
- Unfair scheduling across tenants.
- Ongoing maintenance or deployment.

CI users typically lack access to worker internals. Provide queue timestamps, analysis IDs, and request IDs to platform owners/vendor support.

## 11. Reading Server and Client Metrics

A useful operational dashboard separates:
- Request rate.
- Error rate by status code.
- Queue depth.
- P50/P95 queue wait.
- Worker utilization.
- Analysis execution duration.
- Upload/download duration.
- API latency.
- Database latency.
- Storage errors.
- Retry rate.
- Analysis completion rate.

### 11.1. Client-Side Metrics

From CI/scanners, collect:
- DNS lookup duration.
- Connect duration.
- TLS handshake duration.
- Upload duration.
- HTTP response duration.
- Retry count.
- Local scanner processing duration.
- Total job duration.

### 11.2. Correlation

Use request IDs, trace IDs, or analysis IDs to link client events to server events. Without correlation IDs, record UTC timestamps, endpoints, project keys, and CI run IDs so platform teams can search logs.

Never send only dashboard screenshots lacking timestamps and scope. A tenant-wide queue depth chart does not prove a specific request waited in that queue.

## 12. Designing Sensible Timeouts

Timeouts must match operation types and workloads rather than using one number for every request.

### 12.1. Timeout Budget

Include:
- DNS/connect timeout.
- TLS handshake timeout.
- Upload timeout.
- API response timeout.
- Poll interval and polling deadline.
- Analysis completion deadline.
- Overall CI job timeout.

Total budget must cover mandatory steps while still bounding resource hold times.

### 12.2. Measure Before Increasing Timeouts

Before raising timeouts, check:
- Normal P50/P95 durations.
- Queue wait times.
- Analyzer durations.
- Payload sizes.
- Proxy/load balancer timeouts.
- CI job timeouts.
- Frequency and blast radius of timeouts.

If server queues are saturated, raising client timeouts just makes more jobs wait longer without improving throughput.

### 12.3. Workload-Aware Timeouts

Large repositories or full scans may require different budgets than incremental PR scans. Differences must reflect actual workloads and be documented. Never grant a project an unlimited timeout simply because it routinely runs slowly.

## 13. Retries, Exponential Backoff, and Idempotency

Retries help with transient errors, yet must be bounded and avoid duplicate requests.

### 13.1. Exponential Backoff

A basic strategy grows wait times after each retry:

~~~text
delay = min(max_delay, base_delay * 2^attempt) + jitter
~~~

Jitter prevents many jobs from retrying in lockstep. If the server supplies Retry-After, clients should respect it per policy.

### 13.2. Retry Budgets

Define:
- Maximum retry attempts.
- Total retry time budget.
- Retryable error types.
- Backoff and jitter.
- Stop conditions.
- Behavior upon exhausting retry budget.

Never retry 401/403 or configuration errors indefinitely. Bounded retries fit 429/5xx.

### 13.3. Idempotency and Duplicate Analyses

If a client times out after the server accepted the request, the client may not know whether the analysis was created. Resubmitting can spawn duplicate analyses if the API lacks idempotency.

Mitigations:
- Idempotency keys if supported by the API.
- Unique client request IDs.
- Querying existing analysis IDs or request statuses before resubmitting.
- Avoiding redundant report uploads.
- Deduplicating by commit/run per product features.

Never assume an API is idempotent. Verify documentation or confirmed behavior.

### 13.4. Retry at a Single Layer

If scanner, HTTP library, and CI wrapper all retry independently, request counts multiply. Pick one layer responsible for retries or coordinate budgets across layers.

## 14. Distinguishing Infrastructure Failures from Quality Gate Failures

This distinction is vital in continuous inspection.

| Status | Meaning | How to handle |
|---|---|---|
| Quality Gate Failed | Analysis completed and policy conditions failed | Review findings/metrics and fix code or policy per workflow |
| Analysis Error | Analyzer or server did not complete | Investigate tool/infrastructure failures |
| Authentication Failed | Could not authenticate | Fix credentials/identity |
| Authorization Failed | Insufficient permissions | Fix scopes/roles |
| Network Unavailable | Could not connect | Investigate DNS/TLS/proxy/firewall |
| Queued/Delayed | Accepted yet unprocessed | Monitor queue and deadlines |
| Report Missing/Stale | No fresh, commit-matched evidence | Rerun or fix pipeline |
| Canceled/Timed Out | No trustworthy final result | Investigate timeout and decide retry |

Never turn Analysis Error into Quality Gate Passed. Nor should you display Analysis Error as if source code violated the quality gate.

### 14.1. Fail Closed or Fail Open?

For required checks, organizations must explicitly decide what happens when inspection is unavailable:
- **Fail closed:** block merging when mandatory results are absent.
- **Controlled fail open:** permit bypasses in approved situations with audit trails, scope, and expiration.

Fail open must never occur automatically just on timeout. It requires authorized approval and follow-up scans once services recover.

### 14.2. Intermediate States Must Be Explicit

Pending, unavailable, error, and stale must remain distinct. Indeterminate states must never be interpreted as pass.

## 15. Ordered Diagnostic Process

A consistent sequence cuts down guesswork.

1. **Determine scope:** one job, one repository, one region, or multiple tenants?
2. **Capture identifiers:** CI run, commit SHA, request ID, analysis ID.
3. **Identify last successful layer:** runner, DNS, TCP, TLS, API, queue, or worker.
4. **Classify error:** timeout, 401/403, network, 429/5xx, queue delay.
5. **Compare against healthy runs:** runner, token, endpoint, payload, and tool versions.
6. **Check recent changes:** token rotation, firewall, proxy, deployments, quotas, analyzer upgrades.
7. **Gather correlated logs:** client, proxy, API, queue, and worker where accessible.
8. **Apply low-risk actions:** fix configs, throttle concurrency, or perform bounded retries.
9. **Verify on the same commit:** rerun and compare reports/statuses.
10. **Document root cause and prevention:** update runbooks, alerts, or capacity plans.

Avoid changing multiple components simultaneously unless necessary, as doing so obscures the true root cause.

## 16. Symptom and Investigation Table

| Symptom | Suspected layer | Evidence to capture | Remediation direction |
|---|---|---|---|
| DNS lookup failed | DNS/runner | Resolver, hostname, timestamp | Fix DNS or runner network |
| Connection refused | Port/firewall/service | TCP check, listener, LB logs | Check ports, routes, services |
| TLS handshake failed | Certificate/proxy | Certificate chain, TLS logs | Update CA/proxy config |
| HTTP 401 | Authentication | Token expiry, issuer/audience | Issue valid credentials |
| HTTP 403 | Authorization | Role, scope, project access | Grant right least privilege |
| HTTP 407 | Proxy auth | Proxy response, proxy identity | Fix proxy credentials |
| HTTP 429 | Rate limit | Retry-After, quota, concurrency | Reduce load and back off |
| HTTP 502/503/504 | Gateway/server | Request ID, upstream health | Inspect server/gateway |
| Analysis pending long | Queue | Analysis ID, queue wait | Inspect capacity/scheduler |
| Analysis running long | Worker/analyzer | Execution duration, worker logs | Inspect workload/resources |
| Report upload succeeded yet status missing | Callback/status publisher | Analysis ID, SHA, status API logs | Check permissions/callbacks |
| Gate passed on old commit | Status mapping | Commit SHA and run ID | Fix check association |

## 17. Example: 401 After Token Rotation

Previously, the pipeline succeeded. After the security team rotates tokens, the scanner returns HTTP 401.

Investigation:
1. Confirm failure timing coincides with token rotation.
2. Check whether CI secrets updated in the right environment.
3. Check whether the job reads the new secret or an older variable.
4. Verify token is unexpired with matching audience.
5. Check whether the token was truncated due to special characters or newlines.
6. Run a verification job with secrets masked from output.
7. Revoke the old token after confirming the integration works.

Never print tokens to logs to compare them. Inspect fingerprints or safe metadata if supported by the system.

## 18. Example: 403 Occurring Only on Fork Pull Requests

Internal PRs analyze cleanly, yet fork PRs return 403 or lack credentials.

Possibilities:
- CI withholds secrets from forks.
- Git App is not installed on the source repository.
- Token lacks permission to write statuses on forks.
- Workflow runs inside an untrusted context.

How to handle:
- Inspect CI secret policies.
- Keep fork jobs without write privileges.
- Run credentialed checks in a trusted workflow after approval.
- Never grant admin tokens to fork code.
- Surface an explicit "unable to analyze yet" status for maintainers to handle.

## 19. Example: 504 Due to Slow Queue

Many PRs submit simultaneously to the analyzer. Scanner uploads complete and the server issues analysis IDs, yet polling repeatedly gets 504 or prolonged pending statuses.

Investigation:
- Compare queue depth and P95 queue wait.
- Inspect worker utilization.
- Inspect database/storage latency.
- Check whether large analyses are monopolizing workers.
- Check ongoing deployments or maintenance.
- Compare affected regions/tenants.

Handling:
- Lower CI concurrency per quota.
- Honor Retry-After and apply backoff.
- Reduce polling frequency.
- Request platform owners increase capacity or clear queues.
- Retain analysis IDs to check submitted results without spawning duplicates.

Do not poll continuously or resubmit identical payloads every time a poll times out.

## 20. Incident Runbook

A concise runbook for when inspection pipelines encounter incidents.

### 20.1. Initial Triage

- Determine impact scope: one PR, one project, or system-wide.
- Capture run ID, commit SHA, request ID, and analysis ID.
- Record HTTP status/error code.
- Check service status and maintenance notices.
- Identify recent credential, network, or policy changes.
- Classify error and assign an owner.

### 20.2. Mitigating Impact

- Stop retry storms.
- Throttle concurrency if queues are saturated.
- Avoid creating duplicate analyses.
- Never disable TLS validation.
- Never over-expand token scopes.
- Never automatically bypass required checks.
- Use approved emergency waiver procedures if required.

### 20.3. Recovery

- Verify DNS/TLS/API.
- Fix credentials or permissions as needed.
- Confirm queues are draining.
- Check analysis completion.
- Verify reports belong to the right commit SHA.
- Confirm quality gate results.
- Update PR statuses.
- Rerun missing analyses.

### 20.4. Post-Incident

- Document root cause and contributing factors.
- Measure time to detect and time to recover.
- Check whether retries generated duplicate requests.
- Review PRs that used waivers.
- Rescan merged revisions where needed.
- Update alerts, capacity plans, timeout budgets, or runbooks.

## 21. Escalation and Information for Platform Teams/Vendors

A helpful support ticket gives operators enough data to trace logs.

Send:
- UTC timestamps and time window.
- Project/repository key.
- CI provider, workflow, and run ID.
- Commit SHA.
- Scanner/analyzer version.
- Endpoint/region.
- Request ID/trace ID/analysis ID.
- HTTP status and error code.
- Queue state and wait duration if available.
- Retry count.
- Impact scope.
- Steps attempted and results.

Never send:
- Tokens or passwords.
- Private keys.
- Full environment dumps.
- Unnecessary source code.
- Unsanitized logs containing sensitive data.

### 21.1. Determining Priority

Categorize by impact:
- One PR delayed, safe workaround available.
- One repository unable to scan.
- Multiple repositories/regions affected together.
- Required security inspection disrupted.
- Wrong gate result or status attached to wrong commit.

Priority should reflect impact and internal policy, not just HTTP status codes.

## 22. Preventing Recurring Timeouts and Failures

After resolving an incident, improve early detection.

### 22.1. Health Checks

Monitor:
- API availability.
- Authentication service health.
- Queue depth and wait times.
- Worker heartbeats.
- Analysis completion.
- Storage/database health.
- Status callback delivery.

Health checks must cover critical paths. An API returning 200 does not guarantee worker queues or report persistence are healthy.

### 22.2. Alerts

Useful alerts trigger when:
- P95 queue wait exceeds target.
- 401/403 spikes abruptly.
- 429 rises per tenant.
- 5xx rate exceeds threshold.
- Scan completion drops.
- Report freshness drops.
- Worker utilization stays high over sustained periods.
- Pending analyses exceed deadlines.

Alerts should have owners, severities, runbooks, and closure criteria.

### 22.3. Capacity Planning

Forecast:
- PRs/commits per hour.
- Scan concurrency.
- Repository sizes.
- Full scans vs. incremental scans.
- Pre-release peaks.
- Tenant/project counts.
- Worker throughput.
- Target queue wait.

Plan capacity beyond worker counts alone. Databases, storage, networks, and license quotas can also bottleneck.

## 23. Common Operational Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Infinite retries on 401/403 | Wastes time and creates noisy logs | Fix credentials/permissions |
| Raising timeouts for every error | Masks causes and ties up jobs | Classify timeouts by layer |
| Retrying simultaneously across layers | Retry storm | Single coordinated retry budget |
| Polling queues too aggressively | Increases API load | Reasonable poll intervals and backoff |
| Disabling TLS verification | Loses endpoint authentication | Install CA and fix certificate chain |
| Granting admin tokens to scanners | Huge blast radius | Least-privilege token scopes |
| Printing tokens in debug logs | Credential leak | Redact secrets |
| Treating 5xx as quality gate failure | Confuses infra failure with code errors | Dedicated Analysis Error status |
| Treating timeouts as pass | Merging without evidence | Keep pending/error or controlled waiver |
| Raising concurrency during queue congestion | Worsens saturation | Shed load and check capacity |
| Resubmitting before checking prior request | Duplicate analyses | Use request/analysis IDs |
| Reading only client logs | Misses queue/server root causes | Correlate client and server logs |
| Omitting commit SHA | Hard to verify reports | Bind SHA, run ID, and analysis ID |

## 24. Diagnostic Checklist for Timeouts, Auth, Network, and Queues

- [ ] Recorded CI run ID, commit SHA, request ID, and analysis ID.
- [ ] Identified last successful layer in the processing flow.
- [ ] Distinguished connect, TLS, read, upload, and job timeouts.
- [ ] Recorded UTC timestamps and timeline.
- [ ] Classified 401, 403, 407, 429, and 5xx.
- [ ] Verified credentials without printing secrets to logs.
- [ ] Verified service account scopes/roles.
- [ ] Fork/untrusted PRs not granted over-privileged secrets.
- [ ] Inspected DNS, TCP, TLS, proxies, and firewalls in order.
- [ ] Certificate validation remains enabled.
- [ ] Retries are bounded with backoff, jitter, and respect Retry-After.
- [ ] Checked idempotency before resubmitting.
- [ ] Distinguished queue wait from execution duration.
- [ ] Gathered queue depth/worker health evidence for server-side issues.
- [ ] Separated Quality Gate Failed from Analysis Error/Unavailable.
- [ ] Missing or stale reports not treated as Passed.
- [ ] Bypasses follow approved procedures with audit trails.
- [ ] Final report matches commit SHA and analysis ID.
- [ ] Incident records root cause, owner, and preventive follow-ups.
- [ ] Shared logs scrubbed of secrets and sensitive data.

Diagnosing continuous inspection incidents requires moving from evidence to the exact failing layer rather than blindly raising timeouts or retrying until pipelines turn green. 401/403 usually require checking identity and permissions; DNS/TLS/proxy errors require checking network paths; 429 and high queue waits require load management; 5xx require correlating gateway, API, workers, and storage. With request IDs, analysis IDs, commit SHAs, timelines, and per-stage metrics, teams isolate root causes faster. Most importantly, infrastructure failures must surface as a lack of trustworthy results—kept separate from quality gate failures or passes—so every merge decision rests on accurate evidence for the commit under test.