# Gathering Version, Failing Request, and Log Details for Reproduction

When Nexus Repository throws an error, a bare message like `401`, `502`, `Connection reset`, or `Blob not found` is not enough to identify the root cause. The same symptom can arise from repository configuration, permissions, clients, network proxies, databases, or Nexus node state. To troubleshoot on solid evidence, record the running version and environment, describe the exact failing request, and correlate component logs across the same time window.

This article guides you through assembling an incident bundle thorough enough for another engineer to understand the context and attempt reproduction. Its scope covers operating Sonatype Nexus Repository to store, proxy, and distribute artifacts across build, test, and release pipelines.

## Collection Objectives

A reproducible incident report must answer five questions:

1. **Which system is failing?** Nexus version, deployment method, runtime, OS, node topology, and intermediary components.
2. **Which request failed?** Which client sent it, what operation, to which repository, and for which artifact or path.
3. **When and at what scope did it occur?** Timestamp with timezone, frequency, and how many repositories, users, or pipelines are affected.
4. **What did the system record?** HTTP status, processing duration, request logs, application logs, and relevant proxy or client logs.
5. **How can the error be repeated?** Preconditions, commands or steps, expected result, and actual result.

Collect information on a sufficient-detail basis with unified timestamps while protecting secrets. Never send passwords, tokens, cookies, private keys, credentialed config files, or internal artifacts over unauthorized channels.

## 1. Record Context and Blast Radius

Before diving into logs, draft a brief incident record. Use ISO 8601 timestamps with timezone, ideally also converted to UTC for cross-referencing across Nexus, clients, and other servers.

| Field | Information to Record |
|---|---|
| Incident ID | Ticket ID or internal reference code |
| Environment | Development, staging, production, or equivalent |
| Timestamps | First seen, last seen, and recurrence window; state timezone explicitly |
| Scope | Single user, single client, single repository, single format, or system-wide |
| Impact | Disrupted uploads, downloads, dependency resolution, Docker pull/push, background tasks, or releases |
| Reproducibility | Always, intermittent, load-dependent, or only after a change |
| Recent changes | Nexus upgrade, permission change, cert renewal, proxy update, DNS, storage, or pipeline changes |

Describe symptoms using observable facts. For example: "Pipeline `release-api` receives HTTP 502 downloading `com.example:api:2.4.1` from the Maven group repository; errors started at 09:15 UTC after a reverse proxy configuration change." This is far more actionable than "Nexus is slow" because it pinpoints operation, target, and timeline.

Note the count of affected objects. If one repository fails, state its exact name and type. If multiple repositories fail together, check whether they share a blob store, proxy remote, group repository, node, or network path.

## 2. Gather Version and Environment Configuration

Version is mandatory because behavior, UI, REST APIs, plugins, and logging layout change between Nexus Repository releases. Never write just "Nexus 3"; capture the exact version and build number.

| Category | Details to Record | Suggested Verification |
|---|---|---|
| Nexus Repository | Full version, build, edition, or license tier if relevant | System Information/Support page in admin UI if provided by version; check startup banner or deployment package info |
| Deployment method | Direct install, package, container, Kubernetes, or other platform | Record deployed manifest/deployment, image tag, and image digest; redact secrets |
| Java runtime | Vendor, Java version, and relevant JVM flags | Verify the actual runtime used by the Nexus process; shell `java -version` only counts if that is the binary the process runs |
| Operating system | Distro, version, kernel, or Windows build | Collect from host/container per deployment architecture |
| Database | Type, version, connection state, and error signs if using external DB | Check deployment config and DB logs; do not infer DB type solely from Nexus version |
| System topology | Standalone or multi-node, node count, load balancer, reverse proxy, ingress | Map request path and exact node handling the failing request |
| Plugins | Relevant plugin names and versions | Capture list from UI or version-appropriate admin tools |
| Storage | Blob store type, free space, mount state, and data paths | Inspect at operational level; never copy raw blob data or secret configs into reports |

For containers, record the running image tag and digest rather than only reading a tag in config files. For Kubernetes, record namespace, deployment/stateful workload, relevant pod or node, and pod restart timestamps. In multi-node clusters, record each node's version and ID; a stale node still sitting behind a load balancer can cause per-request failures.

Beyond platform versions, record configuration directly tied to the request path:

- Repository name, format, and hosted/proxy/group type; online/offline state.
- Blob store used by the repository and its capacity status.
- For proxy repositories: remote hostname, connection status, cache policy, and last check time. Never include usernames, passwords, or tokens.
- For group repositories: member order and which repository the client targets.
- Relevant authentication and authorization: anonymous access, roles, privileges, or content selectors. Record only role/privilege names and anonymized identities; never record credentials.
- Routing rules, cleanup, retention policies, or background tasks if relevant to the incident window.
- Diagnostic TLS details such as subject, issuer, SAN, validity dates, and public certificate fingerprint. Never send private keys.

Do not paste the entire Nexus configuration into a ticket. Extract only relevant sections, redact secrets, and record source and collection timestamp.

## 3. Describe the Failing Request

A request must be specified clearly enough to reproduce the exact processing path. Record these fields when available:

| Field | Example or Guidance |
|---|---|
| Timestamp | `2026-11-30T03:15:22Z` |
| Client | Maven, npm, Docker, curl, CI runner, or other tool |
| Client version | e.g., output of `mvn -version`, `npm --version`, or `docker version` |
| Operation | Resolve, download, upload/deploy, Docker pull/push, delete, or task execution |
| Repository | Repository name and hosted/proxy/group type |
| Artifact | Maven coordinates, package name/version, image name/tag, or exact path |
| HTTP | Method, status code, response duration, and request/correlation ID if present |
| Result | Verbatim error message with secrets removed |
| Client scope | Single machine, single runner, single network, or all clients |

For Maven, record the exact command run, Maven and JDK versions, and relevant `pom.xml` or repository settings sanitized of secrets. If collecting debug output like `mvn -X`, capture it only for a controlled reproduction and review before sharing because output can reveal internal URLs, paths, or sensitive data.

For npm, record Node.js/npm versions, exact command, and registry URL without credentials. Never attach a raw `.npmrc` file; it can contain tokens. For Docker, record client version, image name/tag, registry hostname, and pull/push action; never attach Docker auth configs.

If capturing HTTP requests, include only approved diagnostic headers such as `User-Agent`, `Content-Type`, `Accept`, or request IDs. Always strip `Authorization`, `Cookie`, tokens, API keys, and internal headers that may hold secrets. In URLs, strip userinfo, sensitive query parameters, and signed URLs before adding them to reports.

Record **expected result** and **actual result** separately. Example: "Expected: client downloads artifact `2.4.1` with HTTP 200. Actual: receives HTTP 401 in 1.2s; same client downloads public artifacts from another repository fine." This comparison helps isolate authentication, authorization, or repository configuration.

## 4. Collect Nexus and Related Component Logs

For Nexus Repository 3, the log directory usually resides under the Nexus data directory at `$data-dir/log`. In container deployments, the data directory is typically mounted at `/nexus-data`, though you must verify your environment's actual volume. Log paths and filenames can vary by version or installation method.

Two files commonly examined are:

| Log | Role in Investigation |
|---|---|
| `nexus.log` | Application-side events and errors, exceptions, stack traces, background jobs, and operational messages logged by Nexus |
| `request.log` | HTTP request trace including path, method, response code, and request fields per your version's logging configuration |

Verify which files actually exist in your environment. Do not assume every version uses the exact same log set or format. Some logs may go to standard output or be forwarded to a centralized logging platform.

### Log Collection Workflow

1. Record the error's start and end timestamps with timezone. Convert timestamps to UTC for cross-system correlation.
2. Identify the Nexus node that handled the request. With a load balancer or multiple nodes, use request ID, timestamp, path, and permitted network metadata to pinpoint the right node.
3. Extract `request.log` around the failure timestamp to verify request, status code, and duration if logged.
4. Search the same time window in `nexus.log` for corresponding exceptions or internal errors. Retain buffer lines before and after the error to capture leading causes.
5. If requests pass through a reverse proxy, ingress, load balancer, or API gateway, collect matching access/error logs. Compare status codes per hop to determine which component generated the error response.
6. If the issue involves a proxy repository, also inspect remote reachability, DNS, TLS, and proxy/network logs as permitted.
7. If the issue involves storage or database, collect logs and health metrics for that component over the same window.
8. Record filename, source node, time window, timezone, collection timestamp, and collector. Store unredacted originals in access-controlled locations.

Linux example to list logs and search for error lines:

```bash
# Replace path with the actual Nexus data directory.
NEXUS_DATA=/nexus-data

ls -lah "$NEXUS_DATA/log"
grep -n -E 'ERROR|WARN|Exception|Caused by' "$NEXUS_DATA/log/nexus.log"
```

Example collecting recent logs from a Docker container:

```bash
# Replace nexus with the actual container name.
docker logs --since 15m --timestamps nexus > nexus-container.log 2>&1
```

In PowerShell, inspect files and tail the log as follows:

```powershell
$NexusData = 'D:\nexus-data'
Get-ChildItem (Join-Path $NexusData 'log')
Get-Content (Join-Path $NexusData 'log\nexus.log') -Tail 500
```

These commands only aid initial discovery and collection. They do not replace filtering by exact timestamp, node, and specific request. Before sharing logs, scrub tokens, cookies, credentials, user data, and sensitive paths per organizational policy. Never alter original files; create a separate redacted copy and note the redaction in a manifest.

### When Standard Logs Are Insufficient

For hangs, timeouts, or abnormal performance, you may also need thread dumps, CPU/RAM figures, GC pauses, connection counts, disk space, or database metrics. Capture dumps only under approved operational procedures because diagnostic collection can add load or expose in-memory secrets. Heap dumps can be huge and contain sensitive data; generate them only with specific justification, store them in restricted locations, and follow retention policies.

Do not restart Nexus, clear caches, run cleanup, or alter permissions before capturing initial evidence, unless emergency action is required to restore service. If emergency changes were already taken, record exact actions and timestamps because they can alter the error trail.

## 5. Write Repeatable Reproduction Steps

A solid reproduction description lets another engineer rerun the same steps in a controlled environment and compare results. Order steps sequentially:

1. **Preconditions:** environment, Nexus/client versions, repository state, test identity or role, sample artifact, and network conditions.
2. **Starting point:** repository URL or name, working directory, and cache state if relevant.
3. **Actions:** list each CLI command or UI step, including options affecting behavior. Replace secrets with placeholders like `<REDACTED_TOKEN>`; never include real secrets in documentation.
4. **Expected result:** status code, successful artifact download/upload, checksum, or expected task state.
5. **Actual result:** error message, status code, duration, request ID, and matching log excerpt.
6. **Frequency:** attempt count, failure count, and conditions causing the error to appear or disappear.
7. **Control test:** repeat the same operation against a different permitted repository/client/network to isolate differences.

Change only one variable per test. For example, when investigating a Maven deploy failure, first confirm the client targets the right hosted repository, then verify the role has deploy permission on that repository. Changing role, URL, and proxy configuration simultaneously makes it impossible to tell which factor caused the change.

Prefer reproducing with non-sensitive test artifacts in staging or a test repository. Never repeat uploads/deletes or edit settings in production if those actions could affect live data.

## 6. Example: Maven Deploy Receiving HTTP 401

Suppose a pipeline publishing a library to a Maven hosted repository gets HTTP 401. The evidence package should include:

- Exact Nexus version, handling node, deployment method, and runner Maven/JDK versions.
- Target hosted repository name, Maven coordinates, sanitized URL, and deploy timestamp.
- Deploy command or pipeline step executed, relevant repository block in `pom.xml`, and corresponding server block in `settings.xml` with passwords/tokens redacted.
- HTTP method, status code, request ID if present, and sanitized verbatim error message.
- Matching entry in `request.log`, concurrent events or exceptions in `nexus.log`, and reverse proxy access/error logs if applicable.
- Anonymized service identity, relevant roles/privileges, and confirmation of deploy permission on that exact repository.
- Control results: whether the same identity reaches other endpoints; whether a properly privileged test account reproduces the failure; whether artifact reads succeed while deploy fails.

HTTP 401 typically points to authentication issues; HTTP 403 typically indicates rejection due to permissions or policies. However, always inspect actual logs and configs because reverse proxies or intermediaries can also originate or translate status codes. Never deduce root cause from status code alone.

## 7. Packaging Evidence and Protecting Data

Create a clearly structured incident directory, for example:

```text
incident-2026-11-30/
  incident-summary.md
  environment.txt
  reproduction-steps.md
  logs/
    nexus-node-1-nexus.log.redacted
    nexus-node-1-request.log.redacted
    reverse-proxy-error.log.redacted
  client/
    maven-output.redacted.txt
  manifest.txt
```

`manifest.txt` should list filenames, source/node, time windows, timezone, sizes, collection timestamps, and redaction status. If file integrity verification is needed, generate checksums for the archive:

```bash
sha256sum logs/* client/* > checksums.sha256
```

On Windows:

```powershell
Get-FileHash .\logs\nexus-node-1-nexus.log.redacted -Algorithm SHA256
```

Share the evidence bundle only through organizationally approved systems with restricted recipients and retention limits. Never upload production logs, credentialed configs, database dumps, heap dumps, or internal artifacts to public services for analysis. When external support is required, produce a sanitized bundle and obtain sharing approval beforehand.

## 8. Incident Report Template

Use this template for tickets or shift handoffs:

```text
Incident ID:
Environment:
Start/end timestamps (ISO 8601, timezone):
Blast radius:
Recent changes:

Nexus Repository version/build:
Edition/license (if relevant):
Deployment method and image/package digest:
Java runtime / OS:
Topology and handling node:
Repository name / format / type:
Related storage or remote proxy:
Client and version:

Failing operation:
Artifact or path:
HTTP method / status / duration:
Request ID or correlation ID:
Expected result:
Actual result:
Frequency and reproduction steps:

Collected logs (filename, node, time window):
Intermediary components checked:
Redacted items:
Checksums and evidence storage location:
Actions/mitigations applied after collection:
```

Before handing off the ticket, verify that the recipient can identify the exact version and node, knows precisely which request failed, can match the request to logs at the same timestamp, and can rerun reproduction steps in an appropriate environment. If any data point is missing, explicitly document what was not collected and why so the next responder knows the boundaries of prior findings.

## Pre-Handoff Checklist

- [ ] Recorded full Nexus version, build, and deployment method.
- [ ] Recorded runtime, OS, topology, and request-handling node.
- [ ] Identified repository, format, repository type, and relevant artifact.
- [ ] Recorded client, version, operation, timestamp, and timezone.
- [ ] Separated expected result from actual result.
- [ ] Collected `request.log`, `nexus.log`, and appropriate intermediary logs.
- [ ] Correlated the failing request with logs in the same time window.
- [ ] Written reproduction steps and recorded control test outcomes.
- [ ] Redacted secrets/sensitive data and restricted storage location and access.
- [ ] Created manifest; generated checksums where integrity verification is needed.

Version details, failing request specifics, and logs are most valuable when they describe the exact same failure instance. Keeping unified timestamps, pinpointing the right node, and safeguarding sensitive data help operations teams shorten isolation, reproduction, and resolution times for Nexus Repository incidents.
